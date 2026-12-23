// Turns the error texts of Lune, Rojo and Luau into one sentence with the file, the line and what to do.
//   explain(text, root) -> { say, file, line, do, from }      file is written from the project folder, "from" is the place that called it
import { readFileSync, realpathSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { readJson } from "./files.mjs";
import { nearest } from "./words.mjs";

const ENGINE = resolve(dirname(fileURLToPath(import.meta.url)), "../../../data/api/engine.json");
let engine;
const names = () => (engine ??= readJson(ENGINE, { classes: {}, enums: {} }));
function membersOf(name) {
  const list = [];
  for (let at = names().classes[name]; at; at = names().classes[at[0]]) list.push(...at[2].split("\n").map((line) => line.split("\t")[0]).filter(Boolean));
  return list;
}
// Lune names the thing by its own name ("House"), not by its class. Then the usual things of a world are searched.
const USUAL = ["Part", "MeshPart", "SpawnLocation", "Model", "PointLight", "SpotLight", "SurfaceLight", "ParticleEmitter", "Beam", "Attachment", "Decal", "SurfaceGui", "BillboardGui", "TextLabel", "ProximityPrompt", "Terrain"];
const membersNear = (name) => (names().classes[name] ? membersOf(name) : [...new Set(USUAL.flatMap(membersOf))]);
const itemsOf = (name) => (names().enums[name] ?? "").split(" ").map((item) => item.split("=")[0]).filter(Boolean);
const mean = (word, list) => { const near = nearest(word, list.filter((one) => one !== word)); return near ? ` Did you mean ${near}?` : ""; };

// "…/project/world/make" -> "world/make.luau"
function short(path, root) {
  const full = resolve(root, path.replace(/^\\\\\?\\/, ""));
  const real = [full, `${full}.luau`, `${full}.lua`, join(full, "init.luau"), join(full, "init.lua")].find((one) => { try { return statSync(one).isFile(); } catch { return false; } }) ?? full;
  // The same folder can have two names: /var is /private/var on macOS, /home a link on some Linux, and Windows writes C: and c:.
  const same = process.platform === "win32" ? (text) => text.toLowerCase() : (text) => text;
  const front = [resolve(root), realOf(root)].find((one) => same(real).startsWith(same(one)));
  return (front ? real.slice(front.length + 1) : real).replaceAll("\\", "/");
}
const realOf = (path) => { try { return realpathSync.native(path); } catch { return resolve(path); } };
const inKit = (file) => /(^|\/)(world\/kit|src\/ReplicatedStorage\/Kit|src\/ServerScriptService\/Kit)\//.test(file);

const KIND = { integer: "a number", number: "a number", double: "a number", Float32: "a number", Float64: "a number", Int32: "a number", Int64: "a number", Bool: "true or false", String: "a text", Color3uint8: "a Color3", string: "a text", boolean: "true or false", nil: "nothing (nil)", table: "a table", function: "a function" };
const kind = (name) => KIND[name] ?? `a ${name}`;

// Each rule: [pattern, (parts) => [what is wrong, what to do]]
const LUAU = [
  [/^(.+) is not a valid member of (.+)$/m, ([, name, type]) => [`${names().classes[type] ? type : `"${type}"`} has no property or function "${name}".${mean(name, membersNear(type))}`, "Write the right name. All names stand in data/api of the kit."]],
  [/'(.+?)' is not a valid class name/, ([, name]) => [`There is no class "${name}" in Roblox.${mean(name, Object.keys(names().classes))}`, "Write the right class name."]],
  [/The enum item '(.+?)' does not exist for enum '(.+?)'/, ([, item, type]) => [`Enum.${type} has no item "${item}".${mean(item, itemsOf(type))}`, `Items: ${itemsOf(type).slice(0, 12).join(", ") || "see data/api of the kit"}${itemsOf(type).length > 12 ? " ..." : ""}`]],
  [/The enum '(.+?)' does not exist/, ([, name]) => [`There is no Enum.${name}.${mean(name, Object.keys(names().enums))}`, "Write the right name."]],
  [/Failed to convert from '(.+?)' into '(.+?)'/, ([, from, to]) => [`${kind(from)[0].toUpperCase() + kind(from).slice(1)} stands where ${kind(to)} is needed.`, KIND[to] ? "Look at the line: write the right kind of value there." : `Give it a ${to}, for example ${{ Vector3: "Vector3.new(4, 1, 2)", Color3: 'Color3.fromHex("FFC21A")', CFrame: "CFrame.new(0, 5, 0)", UDim2: "UDim2.fromScale(1, 1)" }[to] ?? `${to}.new(...)`}.`]],
  [/attempt to index nil with '?(.+?)'?$/, ([, name]) => [`The thing before ".${name}" does not exist (it is nil) at this moment.`, "Look at the line: a misspelt name, a missing piece, or a value that is only sometimes there."]],
  [/attempt to index (\w+) with '?(.+?)'?$/, ([, type, name]) => [`".${name}" is read from ${kind(type)}, which has nothing inside.`, "Look at the line: another value was expected there."]],
  [/attempt to call missing method '(.+?)' of (.+)/, ([, name, type]) => [`${type === "table" ? "This object" : type} has no function "${name}".`, "Look for the right name in the head of the file it comes from."]],
  [/attempt to call a nil value/, () => ["A function is called that does not exist.", "Look at the line: a misspelt name, or a file that does not return this function."]],
  [/attempt to call a (\w+) value/, ([, type]) => [`${kind(type)[0].toUpperCase() + kind(type).slice(1)} is called like a function.`, "Remove the brackets, or use the function that was meant."]],
  [/attempt to perform arithmetic \((\w+)\) on (.+)/, ([, , types]) => [`A calculation got ${types.includes("nil") ? "a value that does not exist (nil)" : types.replace(" and ", " together with ")}.`, "Look at the line: one of the two sides is not a number."]],
  [/attempt to compare (.+)/, ([, types]) => [`Two values of different kinds are compared (${types}).`, "Look at the line: one of the two sides is not what was expected."]],
  [/attempt to concatenate (.+)/, ([, types]) => [`A text is put together with something that is no text (${types}).`, "Use tostring(value), or a text with backticks: `{value}`."]],
  [/invalid argument #(\d+) to '(.+?)' \((.+)\)/, ([, at, name, why]) => [`Value ${at} of ${name}() is wrong: ${why}.`, "Look at the line."]],
  [/error requiring module "(.+?)": could not resolve child component "(.+?)"/, ([, path]) => [`The file "${path}" does not exist.`, "Write the right path (without .luau), or make the file."]],
  [/error requiring module "(.+?)": (.+)/, ([, path, why]) => [`"${path}" cannot be loaded: ${why}.`, 'Paths look like require("./kit/World") or require("@game/ReplicatedStorage/Kit/Net").']],
  [/module must return a single value/i, () => ["This file gives nothing back.", "A module ends with a line like: return Module"]],
  [/cyclic|recursive require|circular/i, () => ["Two files load each other in a circle.", "Move what both need into a third file."]],
  [/not enough memory|out of memory/i, () => ["The memory of the computer is full.", "Make the world smaller, or close other programs."]],
  [/No such file or directory|cannot find the (file|path)/i, () => ["A file or folder that is read or written there does not exist.", "Paths start at the project folder."]],
];
// Mistakes in the writing itself. The sentence of Luau is good; what helps is where to look.
const SYNTAX = [
  [/Expected 'end' \(to close '(.+?)' at (?:line|column) (\d+)\)/, ([, what, line]) => [`An "end" is missing for the "${what}" of line ${line}.`, 'Add the "end".']],
  [/Expected ',' after table constructor element/, () => ["A comma is missing between two entries of a table.", "Look at the end of the line before."]],
  [/Expected identifier when parsing expression, got (.+)/, ([, got]) => [`A value is missing before ${got}.`, "Look at this line and the end of the line before."]],
  [/Malformed string|unfinished string/i, () => ["A text is not closed.", 'Close it with the same mark it was opened with (").']],
  [/Incomplete statement/, () => ["This line is not a complete instruction.", "Look for a word that is left over or an equals sign that is missing."]],
];

function translate(message, rules) {
  for (const [pattern, say] of rules) { const parts = pattern.exec(message); if (parts) return say(parts); }
  return null;
}

function luau(text, root) {
  const syntax = /syntax error: (.+?):(\d+): (.+)/.exec(text) ?? /^SYNTAX (.+?):(\d+): (.+)$/m.exec(text);
  if (syntax) {
    const [, path, line, message] = syntax, [say, todo] = translate(message, SYNTAX) ?? [`The code cannot be read: ${message}.`, "Look at this line and the one before."];
    return { say, do: todo, file: short(path, root), line: Number(line) };
  }
  const lines = text.split(/\r?\n/), begin = lines.findIndex((one) => one.startsWith("[Stack Begin]"));
  if (begin < 0) return null;
  let message = lines.slice(0, begin).join("\n").trim();
  const frames = [...text.matchAll(/Script '(.+?)', Line (\d+)/g)].map(([, path, line]) => ({ file: short(path, root), line: Number(line) })).filter((one) => /\.luau?$/.test(one.file));
  const own = /^(.+?):(\d+): (.+)$/s.exec(message.split("\n").at(-1));
  if (own && frames.some((one) => one.file === short(own[1], root))) message = message.slice(0, message.length - own[0].length) + own[3], frames.unshift({ file: short(own[1], root), line: Number(own[2]) });
  // The place to repair is the first one outside of the kit; the kit only noticed the mistake.
  const spot = frames.find((one) => !inKit(one.file)) ?? frames[0] ?? {}, first = frames[0];
  if (/^table: 0x/.test(message)) message = "The script stopped itself with error(...), but without a text.";
  const known = translate(message, LUAU), plain = message.replace(/\s+/g, " ").trim();
  return { say: known?.[0] ?? (/[.!?]$/.test(plain) ? plain : `${plain}.`), do: known?.[1] ?? "Repair this line.", file: spot.file, line: spot.line, ...(first && first !== spot && first.file !== spot.file ? { from: `${first.file}:${first.line}` } : {}) };
}

function rojo(text, root) {
  const clean = text.replace(/\u001b\[[\d;]*m/g, "");
  if (!/\[ERROR rojo\]|^error:|panicked at/m.test(clean)) return null;
  const head = /\[ERROR rojo\] ([\s\S]*?)(?:\n\s*\n|$)/.exec(clean)?.[1].trim() ?? clean.trim().split("\n")[0], cause = /Caused by:\s*([\s\S]*)/.exec(clean)?.[1].trim() ?? "";
  const path = /(?:path|file:|model:|meta file|UTF-8:|File is not a valid JSON model:)\s+(\S.*?\.(?:json|rbxmx?|luau?|txt|csv|toml))\b/.exec(clean)?.[1], file = path ? short(path, root) : undefined;
  const at = (search) => { try { const row = readFileSync(join(root, file), "utf8").split("\n").findIndex((one) => one.includes(search)); return row < 0 ? undefined : row + 1; } catch { return undefined; } };
  let hit;
  if ((hit = /Unknown property (\w+)\.(\w+)/.exec(cause))) return { say: `${hit[1]} has no property "${hit[2]}".${mean(hit[2], membersOf(hit[1]))}`, do: "Write the right name, or remove the line.", file, line: at(`"${hit[2]}"`) };
  if ((hit = /Invalid value for property (\w+)\.(\w+)\. Got (.+?) but expected a member of the (\w+) enum/.exec(cause))) return { say: `${hit[1]}.${hit[2]} cannot be "${hit[3]}".${mean(hit[3], itemsOf(hit[4]))}`, do: `Possible: ${itemsOf(hit[4]).slice(0, 12).join(", ")}.`, file, line: at(`"${hit[2]}"`) };
  if ((hit = /Wrong type of value for property (\w+)\.(\w+)\. Expected (\w+), got (.+)/.exec(cause))) return { say: `${hit[1]}.${hit[2]} got ${hit[4]}, but it needs a ${hit[3]}.`, do: { Color3: "A colour is written as three numbers from 0 to 1: [1, 0.8, 0.2].", Vector3: "Three numbers: [4, 1, 2].", CFrame: "Twelve numbers: place and turning." }[hit[3]] ?? "Write a value of the right kind.", file, line: at(`"${hit[2]}"`) };
  if ((hit = /Instance "(.+?)" is missing some required information/.exec(clean))) return { say: `The entry "${hit[1]}" does not say what it is.`, do: 'Give it "$className" (for example "Folder") or "$path".', file: file ?? "default.project.json", line: at(`"${hit[1]}"`) };
  if (/Malformed rbxm file/.test(head)) return { say: "This model file is broken.", do: file?.startsWith("gen/") ? "rbx make --all makes it again." : "Save it again from Studio.", file };
  if (/not a valid JSON model|JSONC? parse error/i.test(head)) return { say: `This file is not valid JSON${cause ? `: ${cause.split("\n")[0].toLowerCase()}` : ""}.`, do: "Look for a comma or a bracket too many or too few.", file, line: Number(/line (\d+)/.exec(cause)?.[1]) || undefined };
  if (/Error parsing Rojo project/.test(head)) return { say: 'This project file has no usable "name" or "tree".', do: "Compare it with template/default.project.json of the kit.", file };
  if (/not valid UTF-8/.test(head)) return { say: "This file is not saved as UTF-8 text.", do: "Save it again as UTF-8.", file };
  if (/failed to create file `(.+?)`/.test(head)) {
    const target = /`(.+?)`/.exec(head)[1], busy = /being used by another process|os error 32|os error 33|Permission denied|os error 5\b|os error 13\b/.test(cause);
    return busy ? { say: `${target} cannot be written, another program holds it.`, do: "Close the place in Studio, then run rbx make again.", file: target } : { say: `${target} cannot be written: ${cause.split("\n")[0]}.`, do: "Look whether the folder exists and may be written to.", file: target };
  }
  if (/panicked/.test(clean)) return { say: `Rojo itself has crashed: ${head.slice(0, 200)}.`, do: "Go back to the last good state (rbx undo), then make the change again in smaller steps." };
  return { say: `${[head.split("\n")[0], cause.split("\n")[0]].filter(Boolean).join(": ").replace(/\.?$/, ".")}`, do: "Repair the file named here.", file };
}

export function explain(text, root) {
  const found = luau(text, root) ?? rojo(text, root);
  if (found) return found;
  const line = text.trim().split(/\r?\n/).filter(Boolean)[0] ?? "";
  return { say: line ? (/[.!?]$/.test(line) ? line : `${line}.`).slice(0, 300) : "The program stopped without a word.", do: "Run the command again. When it stays, read the whole text with --json.", raw: text.slice(0, 2000) };
}

export const rowText = (row) => `${row.file ? `${row.file}${row.line ? `:${row.line}` : ""}  ` : ""}${row.say}${row.from ? ` (noticed in ${row.from})` : ""}${row.do ? ` ${row.do}` : ""}`;
