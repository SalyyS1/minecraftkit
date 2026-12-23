// Own pictures, sounds and models of a project: files in assets/ and one entry for each in assets.json.
//   { "assets": [ { "name": "crown", "file": "assets/crown.png", "id": 1234567890, "owner": "user 42", "author": "Lan", "licence": "own", "from": "" } ] }
// name: how the code calls it. id: the number Roblox gave it after the upload, null before. owner: the account or group that
// uploaded it. author, licence, from: who made it, what is allowed with it, and the page it comes from.
//   readAssets(root) -> { there, entries, rows }      rows: what is wrong, ready for rbx check (state, say, file, line, do)
//   assetsLuau(entries)                               Shared/Config/Assets.luau, so that code uses names instead of numbers
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { readJson, walk } from "./files.mjs";
import { toLuau } from "./luau.mjs";
import { listed, plural } from "./words.mjs";

const KINDS = /\.(png|jpe?g|bmp|tga|mp3|ogg|wav|flac|fbx|gltf|glb|obj|rbxmx?|mp4|mov)$/i;
const NAME = /^[a-z][a-z0-9_]*$/;
// What a licence allows in a game that earns money. Everything that is not known here is asked for.
const FREE = /^(own|self|cc0(-1\.0)?|public domain|pdm(-1\.0)?|unlicense|mit(-0)?|isc|bsd-[23]-clause|0bsd|ofl(-1\.1)?|apache-2\.0|zlib)$/i;
const NAMED = /^cc-by(-sa)?-(3\.0|4\.0)$/i; // allowed, when the author is named where players can read it
const ROBLOX = /^(roblox|creator store)$/i;
const CLOSED = /(\bnc\b|non-?commercial|\bnd\b|no-?deriv|personal|unknown|editorial|gpl|ripped|fan ?art)/i;

export function readAssets(root) {
  const path = join(root, "assets.json"), rows = [], add = (state, say, more = {}) => rows.push({ name: "assets", state, say, file: "assets.json", ...more });
  const lying = existsSync(join(root, "assets")) ? walk(root, { below: "assets", skip: new Set() }).filter((file) => KINDS.test(file)) : [];
  if (!existsSync(path)) {
    if (lying.length > 0) add("look", `${plural(lying.length, "file")} in assets/ and no assets.json: ${listed(lying.slice(0, 3))}${lying.length > 3 ? ", ..." : ""}.`, { file: lying[0], do: 'Write assets.json with one entry for each: name, file, id (null before the upload), author, licence. rbx make --help shows one.' });
    return { there: false, entries: [], rows };
  }
  const text = readFileSync(path, "utf8"), lineOf = (word) => { const at = text.split("\n").findIndex((line) => line.includes(`"${word}"`)); return at < 0 ? undefined : at + 1; };
  let data;
  try { data = readJson(path); } catch (error) {
    add("bad", "This file is not valid JSON.", { line: error.line || undefined, do: "Look for a comma or a bracket too many or too few." });
    return { there: true, entries: [], rows };
  }
  const list = Array.isArray(data) ? data : data?.assets;
  if (!Array.isArray(list)) { add("bad", 'It has no list "assets".', { do: 'Begin with { "assets": [ … ] }.' }); return { there: true, entries: [], rows }; }

  const credits = (() => { try { return readFileSync(join(root, "CREDITS.md"), "utf8").toLowerCase(); } catch { return ""; } })();
  const seen = new Set(), entries = [], waiting = [];
  list.forEach((one, i) => {
    const name = String(one?.name ?? ""), title = name || `entry ${i + 1}`, line = lineOf(name), licence = String(one?.licence ?? one?.license ?? "").trim(), file = one?.file ? String(one.file).replaceAll("\\", "/") : "";
    if (!NAME.test(name)) return add("bad", name ? `"${name}" cannot be used as a name in code.` : `Entry ${i + 1} has no name.`, { line, do: 'Small letters, digits and "_", for example "gold_crown".' });
    if (seen.has(name)) return add("bad", `"${name}" is there twice.`, { line, do: "Every name once." });
    seen.add(name);
    const id = one.id === null || one.id === undefined || one.id === "" ? null : Number(String(one.id).replace(/^rbxassetid:\/\//, ""));
    if (id !== null && !(Number.isSafeInteger(id) && id > 0)) return add("bad", `The id of "${title}" is no asset number: ${JSON.stringify(one.id)}.`, { line, do: "Write the number that stands in the address of the asset in Creator Hub, or null before the upload." });
    if (file && !existsSync(join(root, file))) add("bad", `"${title}" names a file that does not exist: ${file}.`, { line, do: "Write the right path, from the project folder." });
    if (!file && id === null) add("bad", `"${title}" has neither a file nor an id.`, { line, do: "One of the two is needed." });
    if (!licence) add("bad", `Nobody has written down under which licence "${title}" may be used.`, { line, do: 'Ask the person or look at the page it comes from. "own" for own work.' });
    else if (CLOSED.test(licence)) add("bad", `"${title}" may not be used in this game: ${licence}.`, { line, do: "Take another one, or make it yourself." });
    else if (!FREE.test(licence) && !NAMED.test(licence) && !ROBLOX.test(licence)) add("look", `The licence of "${title}" is not a common one: ${licence}.`, { line, do: "Read it and ask the person: may it be used in a game that earns money, and must the author be named?" });
    if (licence && !/^(own|self)$/i.test(licence) && !one.author) add("bad", `The author of "${title}" is missing.`, { line, do: "Write who made it, and the page it comes from." });
    if (NAMED.test(licence) && one.author && !credits.includes(String(one.author).toLowerCase())) add("bad", `${one.author} must be named for "${title}" (${licence}), but is not in CREDITS.md.`, { line, do: "Add the line to CREDITS.md, and name the author on the page of the game or in a window of the game too." });
    if (id !== null && !one.owner) add("look", `It is not written down which account "${title}" belongs to.`, { line, do: 'Add "owner": "user NUMBER" or "group NUMBER". Sounds, pictures and animations of another owner stay silent or empty in this game, unless he allows it.' });
    if (id === null && file) waiting.push(file);
    entries.push({ ...one, name, file, id, licence });
  });
  if (waiting.length > 0) add("look", `${plural(waiting.length, "file")} ${waiting.length === 1 ? "has" : "have"} no id yet, so the game cannot show ${waiting.length === 1 ? "it" : "them"}: ${listed(waiting.slice(0, 4))}${waiting.length > 4 ? ", ..." : ""}.`, { do: "Upload with the account that owns the game (Creator Hub, Development Items; free), then write the numbers into assets.json." });
  const known = new Set(entries.map((one) => one.file)), stray = lying.filter((file) => !known.has(file));
  if (stray.length > 0) add("look", `Not in assets.json: ${listed(stray.slice(0, 4))}${stray.length > 4 ? ", ..." : ""}.`, { do: "Give each an entry, or take the file away." });
  return { there: true, entries, rows };
}

export function assetsLuau(entries) {
  const ready = Object.fromEntries(entries.filter((one) => one.id !== null).sort((a, b) => (a.name < b.name ? -1 : 1)).map((one) => [one.name, `rbxassetid://${one.id}`]));
  return `--!strict\n-- Written by rbx make from assets.json. Change it there, not here.\n-- What is not uploaded yet is missing here, so ask first: if Assets.crown then … end\nreturn ${toLuau(ready)} :: { [string]: string }\n`;
}
