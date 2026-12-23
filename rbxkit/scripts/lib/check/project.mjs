// Collects what is to be checked: the files of a project, or the scripts inside a finished place or model.
// A unit is one script: { file, text, code, fault, side, cls, run, at, service, kit, foreign, tool }
//   side     server, client, shared (both may load it) or tool (a Lune script that makes the world, tests)
//   at       the way to it in the game: ["ServerScriptService", "Services", "Shop"]
//   foreign  a library of somebody else, copied unchanged     kit  a module of the kit, copied from core
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { hash } from "../core/files.mjs";
import { realPath } from "../core/paths.mjs";
import { know } from "./luau/know.mjs";
import { SyntaxFault } from "./luau/parse.mjs";

const SERVICES = new Set(["ReplicatedStorage", "ReplicatedFirst", "ServerScriptService", "ServerStorage", "StarterPlayer", "StarterGui", "StarterPack", "Workspace", "Lighting", "SoundService", "Teams", "TextChatService"]);
const SKIP = new Set(["node_modules", ".git", "gen", "out", "DevPackages", "ServerPackages", "_Index"]);
const FOREIGN = /(^|\/)(Libraries|Vendor|Dependencies|Packages|DevPackages|ServerPackages|_Index)(\/|$)/i;
const SERVER = new Set(["ServerScriptService", "ServerStorage"]);
const CLIENT = new Set(["StarterPlayer", "StarterGui", "StarterPack", "ReplicatedFirst"]);

export const slashes = (path) => path.split(sep).join("/");

// What a program calls a file, as the project calls it: src/A.luau. Programs answer with ./src/A.luau, with the whole way
// (on Windows with \ and a drive letter in either case) or with file:///c%3A/Games/...
export function inProject(root, path) {
  const windows = sep === "\\" || [root, path].some((one) => /^([a-z]:[\\/]|\\\\)/i.test(one));
  const plain = (text) => (windows ? text.replaceAll("\\", "/") : text);
  let file = path;
  if (/^file:\/\//i.test(file)) {
    file = file.slice(7);
    try { file = decodeURIComponent(file); } catch { /* a % in a name that nobody has written as %25 */ }
    if (/^\/[a-z]:/i.test(file)) file = file.slice(1);
  }
  file = plain(file);
  const same = windows ? (text) => text.toLowerCase() : (text) => text;
  // The folder of a project can have two names: /var is /private/var on macOS, NGUYEN~1 is Nguyễn An on Windows. A program answers with either.
  for (const name of [() => root, () => realPath(root) ?? root]) {
    const base = plain(name()).replace(/\/?$/, "/");
    if (same(file).startsWith(same(base))) return file.slice(base.length);
  }
  return file.startsWith("./") ? file.slice(2) : file;
}

export function filesBelow(root, folder, wanted = /\.luau?$/) {
  const list = [], start = join(root, folder);
  if (!existsSync(start)) return list;
  const walk = (at) => {
    for (const entry of readdirSync(at, { withFileTypes: true }).sort((a, b) => (a.name < b.name ? -1 : 1))) {
      if (entry.isDirectory()) SKIP.has(entry.name) || walk(join(at, entry.name));
      else if (entry.isFile() && wanted.test(entry.name)) list.push(slashes(relative(root, join(at, entry.name))));
    }
  };
  if (statSync(start).isDirectory()) walk(start);
  return list;
}

export function makeUnit(api, { file, text, at, cls = null, run = null, tool = false }) {
  // Windows PowerShell writes a mark before the first letter, or two bytes for each letter: Roblox reads neither
  const marked = text.charCodeAt(0) === 0xfeff, wide = !marked && text.slice(0, 400).includes("\0");
  if (marked) text = text.slice(1);
  const unit = { file, text, at, cls, run, tool, service: at?.[0] ?? null, letters: marked ? "mark" : wide ? "wide" : null };
  const ending = /\.(server|client|plugin|local|legacy)\.luau?$/.exec(file)?.[1] ?? null;
  unit.cls ??= ending === "server" || ending === "client" || ending === "legacy" || ending === "plugin" ? "Script" : ending === "local" ? "LocalScript" : "ModuleScript";
  unit.run ??= unit.cls === "Script" ? { server: "Server", client: "Client", legacy: "Legacy", plugin: "Plugin" }[ending] ?? "Legacy" : null;
  unit.foreign = FOREIGN.test(file);
  unit.kit = !unit.foreign && /(^|\/)Kit\//.test(file);
  const inside = at ?? [];
  if (tool) unit.side = "tool";
  else if (SERVER.has(unit.service) || unit.run === "Server") unit.side = "server";
  else if (unit.run === "Client" || unit.cls === "LocalScript" || CLIENT.has(unit.service) || inside.slice(1).some((name) => name === "Client" || name === "Controllers" || name === "Screens")) unit.side = "client";
  else if (unit.service === "Workspace" && unit.cls === "Script") unit.side = "server";
  else unit.side = "shared";
  // read into a tree only when a rule asks for it: the kit has a hundred modules, and most rules pass them by
  let read = null;
  const know1 = () => {
    if (read) return read;
    if (wide) return (read = { code: null, fault: { line: 1, message: "it is saved as UTF-16" } });
    try {
      return (read = { code: know(text, api), fault: null });
    } catch (error) {
      if (!(error instanceof SyntaxFault)) throw error;
      return (read = { code: null, fault: { line: error.line, message: error.message } });
    }
  };
  return Object.defineProperties(unit, { code: { get: () => know1().code, enumerable: true }, fault: { get: () => know1().fault, enumerable: true } });
}

// ReplicatedStorage/Client/Main.client.luau -> ["ReplicatedStorage", "Client", "Main"]
function pathOf(file, base) {
  const parts = (base ? file.slice(base.length + 1) : file).split("/");
  const last = parts.pop().replace(/(\.(server|client|plugin|local|legacy))?\.luau?$/, "");
  return last === "init" ? parts : [...parts, last];
}

// What rojo sourcemap says about each file: its place in the game and its class.
function fromMap(map) {
  const found = new Map();
  const walk = (node, at) => {
    const here = node.className === "DataModel" ? [] : [...at, node.name];
    for (const file of node.filePaths ?? []) if (/\.luau?$/.test(file)) found.set(slashes(file), { at: here, cls: node.className });
    for (const kid of node.children ?? []) walk(kid, here);
  };
  if (map) walk(map, []);
  return found;
}

// Name.meta.json beside a script can give it another RunContext than its ending says.
function besideRun(root, file) {
  const beside = join(root, file.replace(/(\.(server|client|legacy|plugin))?\.luau?$/, ".meta.json"));
  if (!/\.(server|client|legacy|plugin)\.luau?$/.test(file) || !existsSync(beside)) return null;
  try {
    const run = JSON.parse(readFileSync(beside, "utf8")).properties?.RunContext;
    return ["Server", "Client", "Legacy", "Plugin"].includes(run) ? run : null;
  } catch {
    return null;
  }
}

export function collect({ root, api, map = null, kitRoot = null }) {
  const units = [], places = fromMap(map);
  // rbx new and rbx renew write down what they copied; without that note the kit itself is compared
  let copied = null;
  try { copied = JSON.parse(readFileSync(join(root, ".rbxkit", "kit.json"), "utf8")).files ?? null; } catch { /* a project from elsewhere */ }
  const lines = (text) => text.replace(/\r\n/g, "\n"); // Git on Windows changes the ends of lines, and nothing else
  const origin = (file, text, inKit) => {
    if (copied?.[file]) return [text, lines(text), lines(text).replace(/\n/g, "\r\n")].some((one) => hash(one) === copied[file]) ? "same" : "changed";
    if (copied) return "own";
    return inKit && existsSync(inKit) ? (lines(readFileSync(inKit, "utf8")) === lines(text) ? "same" : "changed") : "unknown";
  };
  const inMap = [...places.keys()].filter((file) => existsSync(join(root, file)) && !file.startsWith("../"));
  const list = new Set([...filesBelow(root, "src"), ...inMap]);
  for (const file of [...list].sort()) {
    const known = places.get(file), text = readFileSync(join(root, file), "utf8");
    let at = known?.at ?? (file.startsWith("src/") ? pathOf(file, "src") : null);
    if (at && !SERVICES.has(at[0])) at = known ? at : null;
    if (/\.(spec|test)\.luau?$/.test(file)) continue;
    const unit = makeUnit(api, { file, text, at, cls: known?.cls === "LocalScript" ? "LocalScript" : null, run: besideRun(root, file) });
    if (unit.kit && at) unit.original = origin(file, text, kitRoot && join(kitRoot, "core", file.startsWith("src/") ? file.slice(4) : `${at.join("/")}.luau`));
    units.push(unit);
  }
  for (const folder of ["world", "tests"]) {
    for (const file of filesBelow(root, folder)) {
      if (list.has(file)) continue;
      const unit = makeUnit(api, { file, text: readFileSync(join(root, file), "utf8"), at: null, tool: true });
      unit.world = folder === "world";
      unit.test = folder === "tests";
      unit.kit ||= /^world\/kit\//.test(file);
      if (unit.kit && unit.world) unit.original = origin(file, unit.text, kitRoot && join(kitRoot, "world", file.slice("world/kit/".length)));
      units.push(unit);
    }
  }
  return units;
}


const RUN = { 0: "Legacy", 1: "Server", 2: "Client", 3: "Plugin" };

// The scripts inside a finished file, named by their way in the tree.
export function fromPlace(place, api) {
  const units = [];
  for (const thing of place.things) {
    if (!["Script", "LocalScript", "ModuleScript"].includes(thing.cls)) continue;
    const at = thing.path().split(".");
    const unit = makeUnit(api, { file: at.join("/"), text: String(thing.get("Source") ?? "").replace(/\r\n/g, "\n"), at, cls: thing.cls, run: thing.cls === "Script" ? RUN[thing.get("RunContext") ?? 0] : null });
    unit.thing = thing;
    units.push(unit);
  }
  return units;
}

// A word the person wrote behind a line to say: I know, and it is right so.     -- check: degrees is fine, the wheel counts in turns
export function accepted(unit) {
  if (!/check:/.test(unit.text) || !unit.code) return [];
  const list = [];
  for (const comment of unit.code.comments) {
    const found = /check:\s*([\w-]+)\s+is fine[,:;.]?\s*(.*)$/.exec(comment.v);
    if (!found) continue;
    const alone = unit.text.slice(unit.text.lastIndexOf("\n", comment.s - 1) + 1, comment.s).trim() === "";
    list.push({ rule: found[1], line: alone ? comment.line + 1 : comment.line, why: found[2].trim() });
  }
  return list;
}
