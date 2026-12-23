// Loads the files of the package once, so that every rule can look at them.
//   change: { "path": "other text" | null }   what a test puts in the place of a file, or takes away, without touching the disk
//   base: the same kit, loaded before; files that are not changed come from there
import { existsSync, readFileSync } from "node:fs";
import { join, posix } from "node:path";
import { packageFiles } from "../lib/contents.mjs";

const TEXT = /\.(md|mjs|js|json|luau|lua|txt|toml|yml|css|html|svg)$|(^|\/)(LICENSE[\w-]*|gitignore|\.luaurc)$/;

export function loadKit(root, change = {}, base = null) {
  const had = new Map(), texts = new Map(), paths = new Set(base ? base.paths : packageFiles(root));
  for (const [path, text] of Object.entries(change)) text === null ? paths.delete(path) : paths.add(path);
  const data = (path) => {
    if (base && !(path in change)) return base.data(path);
    if (!had.has(path)) had.set(path, path in change ? (change[path] === null ? null : Buffer.from(change[path])) : existsSync(join(root, path)) ? readFileSync(join(root, path)) : null);
    return had.get(path);
  };
  const text = (path) => {
    if (base && !(path in change)) return base.text(path);
    if (!texts.has(path)) texts.set(path, TEXT.test(path) ? data(path)?.toString("utf8") ?? null : null);
    return texts.get(path);
  };
  const json = (path) => { try { return JSON.parse(text(path)); } catch { return null; } };
  const folders = new Set([...paths].flatMap((path) => { const all = []; for (let at = posix.dirname(path); at !== "."; at = posix.dirname(at)) all.push(at); return all; }));
  return {
    root, paths: [...paths].sort(), data, text, json,
    // Is it in the package? Is it at least in the repository?
    holds: (path) => paths.has(path) || folders.has(path.replace(/\/$/, "")),
    exists: (path) => paths.has(path) || folders.has(path.replace(/\/$/, "")) || (change[path] !== null && existsSync(join(root, path))),
    texts: (test) => [...paths].filter((path) => test.test(path) && TEXT.test(path)).map((path) => ({ path, text: text(path) })).filter((one) => one.text !== null),
  };
}

export const lineOf = (text, at) => text.slice(0, at).split("\n").length;

// Every place where a pattern stands in a text: [{ line, match }]
export const places = (text, pattern) => [...text.matchAll(pattern)].map((match) => ({ match, line: lineOf(text, match.index) }));

// "---\nname: x\n---\nbody" -> { name, description, body, lines } or null
export function head(text) {
  const found = /^---\r?\n([^]*?)\r?\n---\r?\n?([^]*)$/.exec(text);
  if (!found) return null;
  const value = (name) => { const line = new RegExp(`^${name}:\\s*(.*)$`, "m").exec(found[1])?.[1].trim(); return line === undefined ? undefined : /^"(.*)"$/.test(line) ? line.slice(1, -1).replace(/\\"/g, '"') : line.replace(/^'(.*)'$/, "$1"); };
  return { name: value("name"), description: value("description"), body: found[2], lines: text.split("\n").length };
}
