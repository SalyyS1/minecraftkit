// The small history of a project: every rbx make first keeps the text files as they are now, so "undo" always has something to go back to.
// It is not Git and does not need it. Store: .rbxkit/history/ with log.json (the states), states/ (which file had which content)
// and files/ (each content once, packed).
//   const history = openHistory(root)
//   history.keep("make")     -> the new state { id, at, why, parent, changes } or null when nothing changed since the last one
//   history.line()           -> states from now back to the beginning
//   history.goTo(id)         -> { state, written, removed }   brings the files back, deleted ones too
// Kept are text files up to 1 MB. Pictures and models are not kept; going back never touches them.
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { deflateSync, inflateSync } from "node:zlib";
import { WRITTEN, hash, isLink, isText, patient, readJson, stamp, walk, writeWhole } from "./files.mjs";

const LARGEST = 1_000_000;
const LIMITS = { bytes: 30_000_000, states: 400 };
const sorted = (list) => list.sort((a, b) => (a.file < b.file ? -1 : a.file > b.file ? 1 : 0));

// [{ file, how: "new" | "changed" | "gone" }]
export function changes(before, after) {
  const list = [];
  for (const file of new Set([...Object.keys(before), ...Object.keys(after)])) {
    if (before[file] !== after[file]) list.push({ file, how: !(file in before) ? "new" : !(file in after) ? "gone" : "changed" });
  }
  return sorted(list);
}

export function openHistory(root, limits = LIMITS) {
  const home = join(root, ".rbxkit", "history"), logPath = join(home, "log.json"), store = join(home, "files");
  const log = readJson(logPath, null) ?? { next: 1, now: 0, bytes: 0, states: [] };
  const pathOf = (sum) => join(store, sum.slice(0, 2), sum.slice(2)), manifest = (id) => join(home, "states", `${id}`);
  const find = (id) => log.states.find((state) => state.id === id);
  const filesOf = (id) => { try { return JSON.parse(inflateSync(readFileSync(manifest(id)))); } catch { return {}; } };
  const write = (path, data) => { mkdirSync(dirname(path), { recursive: true }); const packed = deflateSync(data); writeFileSync(path, packed); log.bytes += packed.length; };
  const save = () => writeWhole(logPath, JSON.stringify(log));

  // What lies in the project right now.
  function look() {
    const files = {}, data = {};
    for (const file of walk(root)) {
      const path = join(root, file);
      try {
        if (WRITTEN.has(file) || !isText(file) || statSync(path).size > LARGEST) continue;
        data[file] = readFileSync(path);
        files[file] = hash(data[file]);
      } catch { /* vanished meanwhile */ }
    }
    return { files, data };
  }

  // Old states go when there are too many or too much. The one we stand on always stays.
  function trim() {
    if (log.states.length <= limits.states && log.bytes <= limits.bytes) return;
    const sizes = new Map(), size = (path) => { if (!sizes.has(path)) sizes.set(path, existsSync(path) ? statSync(path).size : 0); return sizes.get(path); };
    const count = new Map(), needs = new Map(log.states.map((state) => [state.id, new Set(Object.values(filesOf(state.id)))]));
    for (const all of needs.values()) for (const sum of all) count.set(sum, (count.get(sum) ?? 0) + 1);
    let bytes = [...count.keys()].reduce((sum, one) => sum + size(pathOf(one)), 0) + log.states.reduce((sum, state) => sum + size(manifest(state.id)), 0);
    // Down to three quarters, so that this work is not done again at every step.
    while (log.states.length > 2 && (log.states.length > limits.states * 0.75 || bytes > limits.bytes * 0.75)) {
      const oldest = log.states.find((state) => state.id !== log.now);
      for (const sum of needs.get(oldest.id)) {
        count.set(sum, count.get(sum) - 1);
        if (count.get(sum) === 0) (bytes -= size(pathOf(sum))), rmSync(pathOf(sum), { force: true });
      }
      bytes -= size(manifest(oldest.id));
      rmSync(manifest(oldest.id), { force: true });
      log.states.splice(log.states.indexOf(oldest), 1);
      for (const state of log.states) if (state.parent === oldest.id) state.parent = 0;
    }
    log.bytes = bytes;
  }

  function keep(why) {
    const { files, data } = look(), last = find(log.now), sum = stamp(files);
    if (last?.sum === sum) return null;
    for (const [file, one] of Object.entries(files)) if (!existsSync(pathOf(one))) write(pathOf(one), data[file]);
    const state = { id: log.next++, at: new Date().toISOString(), why, parent: last ? last.id : 0, sum, count: Object.keys(files).length, changes: last ? changes(filesOf(last.id), files) : [] };
    write(manifest(state.id), JSON.stringify(files));
    log.states.push(state);
    log.now = state.id;
    trim();
    save();
    return state;
  }

  // From where we stand back to the beginning.
  function line() {
    const list = [];
    for (let state = find(log.now); state; state = find(state.parent)) list.push(state);
    return list;
  }

  function goTo(id) {
    const goal = find(id);
    if (!goal) return null;
    keep("undo"); // what is there now can be brought back too
    const { files } = look(), wanted = filesOf(goal.id), written = [], removed = [];
    const lost = Object.entries(wanted).filter(([file, sum]) => files[file] !== sum && !existsSync(pathOf(sum))).map(([file]) => file);
    if (lost.length > 0 || Object.keys(wanted).length === 0) return { state: goal, lost, written, removed };
    for (const [file, sum] of Object.entries(wanted)) {
      if (files[file] === sum || isLink(join(root, file))) continue;
      writeWhole(join(root, file), inflateSync(readFileSync(pathOf(sum))));
      written.push(file);
    }
    for (const file of Object.keys(files)) {
      if (file in wanted) continue;
      patient(() => rmSync(join(root, file), { force: true }));
      removed.push(file);
      for (let folder = dirname(file); folder !== "."; folder = dirname(folder)) { // folders that became empty
        try { if (readdirSync(join(root, folder)).length > 0) break; rmSync(join(root, folder), { recursive: true }); } catch { break; }
      }
    }
    log.now = goal.id;
    save();
    return { state: goal, lost, written, removed };
  }

  return { keep, line, goTo, look, find, filesOf, states: () => log.states, get now() { return log.now; }, get bytes() { return log.bytes; } };
}
