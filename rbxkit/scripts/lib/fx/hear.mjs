// Which effects, sounds, motions and moments does a game use, do they exist, and who hears the sounds?
//   feelRows(kitRoot, projectRoot)  ->  rows for out/report.json: { name, state: "ok" | "bad" | "look", say, file, line, do }
//   soundSources(kitRoot, projectRoot)  ->  [{ id, uses: ["src/.../Coins.luau:87"], from: "own" | "store" | "builtin" | "silent", ids }]
// rbx check and rbx sounds --check use it. It reads files only, no internet.
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join, relative } from "node:path";
import { listed, nearest, plural } from "../core/words.mjs";

const json = (file) => JSON.parse(readFileSync(file, "utf8").replace(/^\uFEFF/, ""));
export const OWN = "src/ReplicatedStorage/Shared/Config/Sounds.luau";

function scripts(folder, root = folder, found = []) {
  if (!existsSync(folder)) return found;
  for (const one of readdirSync(folder, { withFileTypes: true })) {
    const path = join(folder, one.name);
    if (one.isDirectory()) { if (one.name !== "Kit") scripts(path, root, found); } // files of the kit are checked by the kit
    else if (/\.luau?$/.test(one.name) && !/\.test\.luau$/.test(one.name)) found.push(path);
  }
  return found;
}
// Code without comments, lines stay where they are.
const bare = (code) => code.replace(/--\[(=*)\[[\s\S]*?\]\1\]/g, (all) => all.replace(/[^\n]/g, " ")).replace(/--[^\n]*/g, "");

// Upload numbers of the owner: { coin: ["1234"], roar: [...] } and the names of new sounds.
export function ownSounds(root) {
  const file = join(root, OWN), found = {};
  if (!existsSync(file)) return found;
  const code = bare(readFileSync(file, "utf8"));
  for (const [, quoted, plain, value] of code.matchAll(/(?:\[\s*"([\w-]+)"\s*\]|(\b[a-z]\w*))\s*=\s*(\{(?:[^{}]|\{[^{}]*\})*\}|\d+)/g)) { const name = quoted ?? plain; if (!["return", "ids", "group", "volume"].includes(name)) found[name] = [...value.replace(/(volume|far|near|speed)\s*=\s*[\d.]+/g, "").matchAll(/\b\d{5,}\b/g)].map(([id]) => id); }
  return found;
}

const CALLS = [
  ["effect", /\bEffects(?:Relay)?\s*\.\s*play\s*\(\s*"([^"]*)"/g], ["sound", /\bSounds\s*\.\s*(?:play|music|place)\s*\(\s*"([^"]*)"/g], ["moment", /\bFeel\s*\.\s*moment\s*\(\s*"([^"]*)"/g],
  ["figure", /\bFigures\s*\.\s*(?:pet|make)\s*\(\s*"([^"]*)"/g], ["motion", /\bMotion\s*\.\s*on\s*\([^()]*(?:\([^()]*\))*[^()]*\)\s*:\s*(?:play|hold)\s*\(\s*"([^"]*)"/g],
];
export function uses(root) {
  const list = [];
  for (const file of scripts(join(root, "src"), root)) {
    const code = bare(readFileSync(file, "utf8"));
    for (const [kind, pattern] of CALLS) for (const hit of code.matchAll(pattern)) list.push({ kind, name: hit[1], file: relative(root, file).replaceAll("\\", "/"), line: code.slice(0, hit.index).split("\n").length });
    if (/\bFootsteps\s*\.\s*start\s*\(/.test(code)) for (const ground of ["plain", "stone", "wood", "grass", "sand", "snow", "metal", "water"]) list.push({ kind: "sound", name: `step-${ground}`, file: relative(root, file).replaceAll("\\", "/"), line: 1 });
    for (const own of code.matchAll(/\bEffects\s*\.\s*start\s*\(\s*\{([\s\S]*?)\n\s*\}\s*\)/g)) for (const [, name] of own[1].matchAll(/^\s*\[?"?([a-z][\w-]*)"?\]?\s*=\s*\{/gm)) list.push({ kind: "own-effect", name });
  }
  return list;
}

export function soundSources(kit, root) {
  const table = new Map(json(join(kit, "data", "sounds.json")).sounds.map((s) => [s.id, s])), effects = new Map(json(join(kit, "data", "effects.json")).effects.map((e) => [e.id, e])), moments = new Map(json(join(kit, "data", "feel.json")).moments.map((m) => [m.id, m]));
  const own = ownSounds(root), wanted = new Map(), want = (name, where) => name && (wanted.get(name) ?? wanted.set(name, new Set()).get(name)).add(where);
  const fromEffect = (id, where) => { const e = effects.get(id); if (e) { want(e.sound, where); want(e.lands, where); } };
  for (const { kind, name, file, line } of uses(root)) {
    const where = `${file}:${line}`;
    if (kind === "sound") want(name, where);
    if (kind === "effect") fromEffect(name, where);
    if (kind === "moment") { const m = moments.get(name); if (m) { want(m.sound, where); if (!m.sound) fromEffect(m.effect, where); } }
  }
  const style = join(root, "world", "ui.json");
  if (existsSync(style)) try { for (const [moment, name] of Object.entries(json(style).sounds ?? {})) want(name, `world/ui.json (${moment})`); } catch { /* the check of the style says what is wrong there */ }
  return [...wanted].map(([id, where]) => {
    const s = table.get(id), mine = own[id] ?? [];
    return { id, uses: [...where], known: Boolean(s) || id in own, from: mine.length ? "own" : s?.store ? "store" : s?.builtin ? "builtin" : "silent", ids: mine.length ? mine : (s?.store ?? []).map(([number]) => String(number)) };
  }).sort((a, b) => a.id.localeCompare(b.id));
}

export function feelRows(kit, root) {
  const rows = [], lists = { effect: json(join(kit, "data", "effects.json")).effects, sound: json(join(kit, "data", "sounds.json")).sounds, moment: json(join(kit, "data", "feel.json")).moments, motion: json(join(kit, "data", "motions.json")).motions, figure: json(join(kit, "data", "figures.json")).figures };
  const names = Object.fromEntries(Object.entries(lists).map(([kind, list]) => [kind, new Set(list.map((one) => one.id))])), found = uses(root);
  for (const { kind, name } of found) if (kind === "own-effect") names.effect.add(name);
  for (const name of Object.keys(ownSounds(root))) names.sound.add(name);
  const SHOW = { effect: "rbx effects", sound: "rbx sounds", moment: "references/feel.md", motion: "rbx effects --page", figure: "rbx effects --page" };
  for (const { kind, name, file, line } of found) if (names[kind] && !names[kind].has(name)) {
    const near = nearest(name, [...names[kind]]);
    rows.push({ name: "feel-names", state: "bad", say: `There is no ${kind} "${name}".`, file, line, do: near ? `Did you mean "${near}"? All names: ${SHOW[kind]}` : `All names: ${SHOW[kind]}` });
  }
  const sounds = soundSources(kit, root).filter((s) => s.known), silent = sounds.filter((s) => s.from === "silent"), store = sounds.filter((s) => s.from === "store"), first = (s) => { const [file, line] = s.uses[0].split(":"); return { file, line: Number(line) || undefined }; };
  if (silent.length) rows.push({ name: "silent-sounds", state: "look", say: `${plural(silent.length, "sound")} of this game ${silent.length === 1 ? "is" : "are"} silent until a file is uploaded: ${listed(silent.map((s) => s.id))}.`, ...first(silent[0]), do: `rbx sounds --files writes them as files. Upload them in the Creator Dashboard and write their numbers into ${OWN}.` });
  if (store.length) rows.push({ name: "store-sounds", state: "look", say: `${plural(store.length, "sound")} come from free sounds of the Creator Store that nobody has listened to in this game yet.`, do: "Play the game once in Studio with the sound on. One that does not fit gets another number in " + OWN + "." });
  if (rows.length === 0) rows.push({ name: "feel-names", state: "ok", say: "Every effect, sound, motion and moment that the scripts ask for exists." });
  return rows;
}
