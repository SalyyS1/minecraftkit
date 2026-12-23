// Makes a new project: template, kit, style and starter come together in a hidden folder, which gets its real name only when all
// of it is there. A break leaves nothing behind, and a folder that has something in it is never touched.
import { existsSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { copyTree, hashes, patient, readJson, walk, writeJson } from "./files.mjs";
import { openHistory } from "./history.mjs";
import { quote } from "./luau.mjs";

// The parts of a project that belong to the kit: from (in the kit) -> to (in the project). rbx renew replaces exactly these.
export const KIT_FOLDERS = [
  { from: "core/ReplicatedStorage/Kit", to: "src/ReplicatedStorage/Kit" },
  { from: "core/ServerScriptService/Kit", to: "src/ServerScriptService/Kit" },
  { from: "world", to: "world/kit" },
];
const LEAVE = /(^|\/)(demos|tests|docs|examples)\/|\.test\.luau$|(^|\/)README\.md$/;

// Copies the kit folders and gives { file: hash } of what was written, so that later changes by hand can be seen.
export function copyKit(kitRoot, root) {
  const files = [];
  for (const { from, to } of KIT_FOLDERS) {
    if (!existsSync(join(kitRoot, from))) continue;
    for (const file of copyTree(join(kitRoot, from), join(root, to), { skip: (one) => LEAVE.test(one) })) files.push(`${to}/${file}`);
  }
  // The world kit looks for the list of moods in its own folder.
  const moods = join(kitRoot, "data", "moods.json");
  if (existsSync(moods)) {
    mkdirSync(join(root, "world", "kit"), { recursive: true });
    writeFileSync(join(root, "world", "kit", "moods.json"), readFileSync(moods));
    if (!files.includes("world/kit/moods.json")) files.push("world/kit/moods.json");
  }
  return hashes(root, files.sort());
}
export const kitFilesPath = (root) => join(root, ".rbxkit", "kit.json");

export function useStyle(kitRoot, root, id) {
  const done = [];
  for (const [from, to] of [["world.json", "world/style.json"], ["ui.json", "world/ui.json"]]) {
    const path = join(kitRoot, "styles", id, from);
    if (!existsSync(path)) continue;
    mkdirSync(join(root, "world"), { recursive: true });
    writeFileSync(join(root, to), readFileSync(path));
    done.push(to);
  }
  return done;
}

// The plan of the world of the template (or of a starter) in this style: looks/STYLE.luau, in the project world/plan.luau.
export function lookOf(kitRoot, starter, style) {
  const path = join(kitRoot, starter && starter !== "template" ? join("games", starter) : "template", "looks", `${style}.luau`);
  return existsSync(path) ? path : null;
}

// {{title}} in a text file becomes the value, written the way this kind of file needs it. In Luau only the title is filled in:
// there two braces can also be part of a text with values, like `{{name}}`.
export function fill(text, values, file) {
  const luau = file.endsWith(".luau"), write = luau ? (value) => quote(value).slice(1, -1) : file.endsWith(".json") ? (value) => JSON.stringify(String(value)).slice(1, -1) : (value) => String(value);
  return text.replace(/\{\{([\w-]+)\}\}/g, (all, name) => (name in values && (!luau || name === "title") ? write(values[name]) : all));
}

const LIBRARIES = [
  ["ProfileStore.luau", "ProfileStore 1.0.3 (saving)", "loleris, Apache-2.0", "https://github.com/MadStudioRoblox/ProfileStore, commit 45c9847c"],
  ["Trove.luau", "Trove 1.8.0 (cleaning up)", "Stephen Leitnick, MIT", "https://github.com/Sleitnick/RbxUtil, commit 54377767"],
  ["Signal.luau", "Signal 2.0.3 (own events)", "Stephen Leitnick after stravant, MIT", "https://github.com/Sleitnick/RbxUtil, commit 54377767"],
  ["spr.luau", "spr 2.1.0 (springs)", "Fractality, MIT", "https://github.com/Fraktality/spr, commit 665be172"],
];
function creditLines(files) {
  const lines = [];
  for (const [name, what, who, from] of LIBRARIES) for (const file of files) if (file.endsWith(`/Libraries/${name}`)) lines.push(`| ${what} | ${who} | \`${file}\` | ${from} |\n`);
  return lines.join("");
}

// spec: { name, title, folder, style, mood, seed, kind, starter, texts, answers, audience, size }
export function createProject(ctx, spec) {
  const kitRoot = ctx.kit.root, target = spec.folder, draft = join(dirname(target), `.${spec.name}.new-${process.pid}`);
  const template = join(kitRoot, "template"), starter = spec.starter ? join(kitRoot, "games", spec.starter) : null;
  const own = readJson(join(template, "template.json"), {}).game ?? []; // files that belong only to the small game of the template
  const values = Object.assign({ title: spec.title, name: spec.name, style: spec.style, mood: spec.mood, seed: spec.seed, kit: ctx.kit.version, day: new Date().toISOString().slice(0, 10), size: spec.size ?? "normal" }, spec.texts);
  rmSync(draft, { recursive: true, force: true });
  mkdirSync(draft, { recursive: true });
  try {
    const kitFiles = copyKit(kitRoot, draft);
    values.credits = creditLines(Object.keys(kitFiles));
    const change = (data, file) => (/\.(md|json|luau)$/.test(file) ? fill(data.toString("utf8"), values, file) : data);
    const ofGame = (file) => own.some((one) => file === one || file.startsWith(`${one}/`));
    copyTree(template, draft, { change, skip: (file) => file === "template.json" || file.startsWith("looks/") || (starter !== null && ofGame(file)) });
    if (starter) copyTree(starter, draft, { change, skip: (file) => /^(game\.json|README\.md|rbxkit\.json)$|^(gen|out|pictures|looks|\.rbxkit)\//.test(file) });
    useStyle(kitRoot, draft, spec.style);
    const look = lookOf(kitRoot, spec.starter, spec.style);
    if (look) writeFileSync(join(draft, "world", "plan.luau"), readFileSync(look));
    // npm leaves a file with the real name out of its packages, so the template keeps it without the dot.
    if (existsSync(join(draft, "gitignore"))) renameSync(join(draft, "gitignore"), join(draft, ".gitignore"));
    writeJson(join(draft, "rbxkit.json"), { name: spec.name, title: spec.title, kind: spec.kind, starter: spec.starter ?? "template", style: spec.style, mood: spec.mood, seed: spec.seed, kit: ctx.kit.version, languages: ["en"], audience: spec.audience ?? "16+", answers: spec.answers ?? {} });
    writeJson(kitFilesPath(draft), { version: ctx.kit.version, files: kitFiles });
    openHistory(draft).keep("new");
    if (!existsSync(target)) patient(() => renameSync(draft, target));
    else { // an empty folder that somebody made for it, perhaps the one the window stands in: it stays the same folder
      for (const name of readdirSync(draft)) patient(() => renameSync(join(draft, name), join(target, name)));
      rmSync(draft, { recursive: true });
    }
  } catch (error) {
    rmSync(draft, { recursive: true, force: true });
    throw error;
  }
  return { files: walk(target).length };
}

export const isEmpty = (folder) => { try { return readdirSync(folder).every((name) => name === ".DS_Store"); } catch { return true; } };
