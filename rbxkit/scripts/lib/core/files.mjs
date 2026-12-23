// Files of a project: which ones belong to the person, writing in one piece, and one short name for the whole state.
import { createHash } from "node:crypto";
import { lstatSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, statSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";

// Made by rbx make or by other programs: never kept in the history, never counted as a change.
export const MADE = new Set(["gen", "out", ".rbxkit", ".git", ".github", ".svn", "node_modules", ".vscode", ".idea", "Packages"]);
// Also made by rbx make, but they have to lie beside the numbers of the game: from world/ui.json, assets.json and cards/.
export const WRITTEN = new Set(["src/ReplicatedStorage/Shared/Config/Style.luau", "src/ReplicatedStorage/Shared/Config/Assets.luau", "src/ReplicatedStorage/Shared/Config/Cards.luau"]);
const NOISE = /^(\.DS_Store|Thumbs\.db|desktop\.ini|.*\.(lock|tmp|swp|part)|~.*|.*~)$/i;
const TEXT = /\.(luau|lua|json|jsonc|md|txt|toml|csv|yml|yaml|xml|svg|rbxmx|rbxlx|css|html|js|mjs|ts|sh|bat)$|^\.(luaurc|gitignore|gitattributes|robloxrc)$/i;

export const isText = (name) => TEXT.test(name.slice(name.lastIndexOf("/") + 1));

// All files of the project except the made ones, as paths with "/", sorted. Links are not followed.
export function walk(root, { skip = MADE, below = "" } = {}) {
  const list = [];
  const go = (folder, front) => {
    let rows;
    try { rows = readdirSync(folder, { withFileTypes: true }); } catch { return; }
    for (const row of rows) {
      if (NOISE.test(row.name) || (front === "" && skip.has(row.name))) continue;
      if (row.isDirectory()) go(join(folder, row.name), front + row.name + "/");
      else if (row.isFile()) list.push(front + row.name);
    }
  };
  go(below ? join(root, below) : root, below ? below.replace(/\/?$/, "/") : "");
  return list.sort();
}

export const hash = (data) => createHash("sha256").update(data).digest("hex").slice(0, 32);

// { path: hash } of the given files; a file that vanishes meanwhile is left out.
export function hashes(root, files) {
  const list = {};
  for (const file of files) { try { list[file] = hash(readFileSync(join(root, file))); } catch { /* gone */ } }
  return list;
}

export const stamp = (list) => hash(Object.entries(list).map(([file, sum]) => `${file} ${sum}\n`).join("")).slice(0, 16);

// The files the game is made of. Notes such as GAME.md or PROGRESS.md do not change the game.
export const gameFiles = (root) => walk(root).filter((file) => !WRITTEN.has(file) && !/^[^/]*\.(md|txt)$|^\.gitignore$/i.test(file));

// One short text for the state of the game. Equal text, equal files.
export const stateOf = (root) => stamp(hashes(root, gameFiles(root)));

export function newest(root, files = gameFiles(root)) {
  let time = 0, name = "";
  for (const file of files) { try { const at = statSync(join(root, file)).mtimeMs; if (at > time) (time = at), (name = file); } catch { /* gone */ } }
  return { time, name };
}

const pause = (ms) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);

// Virus scanners and editors on Windows hold files for a moment. Trying again a few times is all it takes.
export function patient(fn) {
  for (let i = 0; ; i++) {
    try { return fn(); } catch (error) {
      if (i >= 12 || !["EPERM", "EBUSY", "EACCES", "ENOTEMPTY"].includes(error.code) || process.platform !== "win32") throw error;
      pause(40 * (i + 1));
    }
  }
}

// The file is either the old one or the whole new one, never half. Gives false when nothing had to change.
export function writeWhole(path, data) {
  try { if (Buffer.from(data).equals(readFileSync(path))) return false; } catch { /* new file */ }
  mkdirSync(dirname(path), { recursive: true });
  const part = `${path}.${process.pid}.tmp`;
  try {
    writeFileSync(part, data);
    patient(() => renameSync(part, path));
  } catch (error) { rmSync(part, { force: true }); throw error; }
  return true;
}

export const writeJson = (path, value) => writeWhole(path, JSON.stringify(value, null, 2) + "\n");

export function readJson(path, otherwise) {
  let text;
  try { text = readFileSync(path, "utf8"); } catch (error) { if (otherwise !== undefined) return otherwise; throw error; }
  try { return JSON.parse(text.replace(/^\uFEFF/, "")); } catch (error) {
    if (otherwise !== undefined) return otherwise;
    const at = Number(/position (\d+)/.exec(error.message)?.[1] ?? -1), line = at >= 0 ? text.slice(0, at).split("\n").length : (Number(/line (\d+)/.exec(error.message)?.[1]) || 0);
    throw Object.assign(new Error(`${path} is not valid JSON${line ? ` (line ${line})` : ""}.`), { file: path, line, code: "BADJSON" });
  }
}

export const isLink = (path) => { try { return lstatSync(path).isSymbolicLink(); } catch { return false; } };

// Copies a folder file by file. `to` may exist; files that are there are replaced. skip(path) leaves files out.
export function copyTree(from, to, { skip = () => false, change = (data) => data } = {}) {
  const list = walk(from, { skip: new Set() }).filter((file) => !skip(file));
  const folders = new Set();
  for (const file of list) {
    const target = join(to, file), folder = dirname(target);
    if (!folders.has(folder)) mkdirSync(folder, { recursive: true }), folders.add(folder);
    writeFileSync(target, change(readFileSync(join(from, file)), file));
  }
  return list;
}
