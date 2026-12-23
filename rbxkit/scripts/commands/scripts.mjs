import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { basename, dirname, extname, join, relative, resolve } from "node:path";
import { parse } from "../lib/check/luau/parse.mjs";
import { hash, readJson, writeJson, writeWhole } from "../lib/core/files.mjs";
import { inside } from "../lib/core/paths.mjs";
import { listed, plain, plural } from "../lib/core/words.mjs";

const LIST = "list.json", KINDS = /\.rbx[lm]x?$/i;

// "StarterGui/Shop/BuySword/Click" -> a name that every system can write; two of the same place get a number
function fileFor({ path, class: cls, context }, taken) {
  const words = path.map((word) => plain(word).replace(/[^\w .-]+/g, "_").replace(/^[ .]+|[ .]+$/g, "").slice(0, 40) || "_");
  const end = cls === "ModuleScript" ? ".luau" : cls === "LocalScript" || context === "Client" ? ".client.luau" : ".server.luau";
  for (let n = 1; ; n++) {
    const file = `${words.join("/")}${n > 1 ? `-${n}` : ""}${end}`, key = file.toLowerCase();
    if (!taken.has(key)) return taken.add(key), file;
  }
}

async function lune(ctx, args) {
  const out = await ctx.run(await ctx.tools.get("lune"), ["run", join(ctx.kit.root, "scripts", "luau", "place-scripts.luau"), ...args], { cwd: dirname(args[1]), timeout: 90_000 });
  try { return JSON.parse(out.out.trim().split("\n").at(-1)); } catch { return { fault: (out.err || out.out).trim().split("\n")[0].slice(0, 200) || "it is damaged" }; }
}

async function take(ctx, file, folder) {
  if (existsSync(join(folder, LIST))) {
    const { changed } = compare(ctx, folder);
    if (changed.length > 0) ctx.fail(`The folder ${relative(ctx.folder, folder)} holds changed scripts already (${listed(changed.slice(0, 3).map((one) => one.file))}).`, `Put them back first: rbx scripts put ${words(ctx, file)}. Or take the scripts out into another folder: --folder NAME`);
    rmSync(folder, { recursive: true, force: true });
  } else if (existsSync(folder)) ctx.fail(`The folder ${relative(ctx.folder, folder)} exists already and was not made by this command.`, "Choose another one: --folder NAME");
  const end = await lune(ctx, ["take", file]);
  if (end.fault) ctx.fail(`${basename(file)} cannot be read: ${end.fault}.`, "Save it again in Studio, as .rbxl.");
  const taken = new Set([LIST]), list = end.scripts.map(({ source, ...one }) => {
    const name = fileFor(one, taken), at = join(folder, name);
    mkdirSync(dirname(at), { recursive: true });
    writeFileSync(at, source);
    return { file: name, ...one, sum: hash(source) };
  });
  mkdirSync(folder, { recursive: true });
  writeJson(join(folder, LIST), { about: "Made by rbx scripts take. Leave this file as it is: it says where each script belongs.", place: basename(file), sum: hash(readFileSync(file)), things: end.things, scripts: list });
  return list;
}

// Which files are not as they were taken out? Windows line ends alone are no change.
function compare(ctx, folder) {
  const list = readJson(join(folder, LIST), null);
  if (!list?.scripts) ctx.fail(`The folder ${relative(ctx.folder, folder) || "."} holds no scripts that were taken out.`, "Take them out first: rbx scripts take FILE.rbxl");
  const changed = [], gone = [];
  for (const one of list.scripts) {
    const at = resolve(folder, one.file);
    if (!inside(at, folder)) ctx.fail("list.json names a file outside of its folder.", "Take the scripts out again.");
    if (!existsSync(at)) { gone.push(one); continue; }
    const source = readFileSync(at, "utf8").replace(/^\uFEFF/, "");
    if (hash(source) === one.sum) continue;
    const unix = source.replace(/\r\n/g, "\n");
    if (hash(unix) !== one.sum) changed.push({ ...one, source: unix });
  }
  return { list, changed, gone };
}

const words = (ctx, file) => { const name = relative(ctx.folder, file) || basename(file); return /\s/.test(name) ? `"${name}"` : name; };

async function put(ctx, file, folder, to) {
  const { list, changed, gone } = compare(ctx, folder);
  if (hash(readFileSync(file)) !== list.sum) ctx.fail(`${basename(file)} is not the file these scripts were taken from${list.place === basename(file) ? "; it was changed since then" : ` (that was ${list.place})`}.`, "Take the scripts out of this file into a new folder (--folder NAME) and change them there.");
  if (changed.length === 0) ctx.fail("No script was changed, so there is nothing to put back.", `The files lie in ${relative(ctx.folder, folder)}.`);
  const wrong = changed.map((one) => { try { parse(one.source); return null; } catch (error) { return `${one.file}${error.line ? `:${error.line}` : ""}: ${error.message}`; } }).filter(Boolean);
  if (wrong.length > 0) ctx.fail(`Roblox could not read ${plural(wrong.length, "changed script")}: ${wrong.slice(0, 3).join("; ")}`, "Repair this first. Nothing was written.");
  const end = extname(file), stem = join(dirname(file), basename(file, end));
  let target = to ? resolve(ctx.folder, to) : `${stem}-repaired${end}`;
  if (to && extname(target).toLowerCase() !== end.toLowerCase()) ctx.fail(`The copy has to end in ${end}, like the file it comes from.`, `For example: --to ${basename(stem)}-2${end}`);
  if (to && existsSync(target)) ctx.fail(`${basename(target)} exists already. Nothing is written over.`, "Give another name after --to.");
  for (let n = 2; !to && existsSync(target); n++) target = `${stem}-repaired-${n}${end}`;
  mkdirSync(dirname(target), { recursive: true });
  const changes = join(folder, "changes.json");
  writeWhole(changes, JSON.stringify(changed.map(({ number, path, source }) => ({ number, path, source }))));
  const done = await lune(ctx, ["put", file, folder, target]).finally(() => rmSync(changes, { force: true }));
  if (done.fault || done.wrong || done.lost) {
    rmSync(target, { force: true });
    ctx.fail(done.wrong ? `The script ${done.wrong} is not where it was.` : done.lost ? "The copy did not hold the same things as the original, so it was thrown away." : `The copy could not be written: ${done.fault}.`, `The original was not touched. Paste the changed scripts by hand in Studio; they lie in ${relative(ctx.folder, folder)}.`);
  }
  return { target, changed, gone, things: done.things };
}

export default {
  name: "scripts",
  summary: "takes the scripts of a finished .rbxl out as files, and puts the changed ones back into a copy",
  help: `rbx scripts take my-game.rbxl      every script as a file, into the folder my-game-scripts beside it
rbx scripts put my-game.rbxl       the changed ones back, into a new file my-game-repaired.rbxl
      --folder NAME                another folder for the scripts
      --to NAME.rbxl               another name for the copy
rbx scripts my-game.rbxl           only lists the scripts, with the number of lines
For a game that was made in Studio and not with the kit. The original is only read, never written; an existing file is never replaced.
Only the text of scripts that exist is changed. New scripts are made in Studio. Also for .rbxm, .rbxlx and .rbxmx.
Then: rbx check my-game-repaired.rbxl --mine`,
  async run(args, ctx) {
    const { folder: given, to, rest } = ctx.options(args, { values: ["folder", "to"] });
    const work = ["take", "put"].includes(rest[0]) ? rest.shift() : "list", name = rest[0];
    if (!name || rest.length > 1) ctx.fail(name ? "rbx scripts takes one file at a time." : "Which file?", "For example: rbx scripts take my-game.rbxl");
    const file = resolve(ctx.folder, name);
    if (!existsSync(file)) ctx.fail(`There is no file ${name}.`, "In Studio the menu File saves the game as a file.");
    if (!KINDS.test(file)) ctx.fail(`${basename(file)} is no place and no model.`, "It has to end in .rbxl, .rbxlx, .rbxm or .rbxmx.");
    const folder = given ? resolve(ctx.folder, given) : join(dirname(file), `${basename(file, extname(file))}-scripts`), shown = relative(ctx.folder, folder) || ".";
    if (work === "list") {
      const end = await lune(ctx, ["take", file]);
      if (end.fault) ctx.fail(`${basename(file)} cannot be read: ${end.fault}.`, "Save it again in Studio, as .rbxl.");
      ctx.table(end.scripts.map((one) => [one.class, one.path.join("/"), plural(one.source.split("\n").length, "line")]));
      ctx.say(end.scripts.length ? `${plural(end.scripts.length, "script")}. To change them: rbx scripts take ${words(ctx, file)}` : `${basename(file)} holds no script.`);
      ctx.answer({ ok: true, scripts: end.scripts.map(({ source, ...one }) => ({ ...one, lines: source.split("\n").length })) });
    } else if (work === "take") {
      const list = await take(ctx, file, folder);
      ctx.say(list.length ? `${plural(list.length, "script")} of ${basename(file)} ${list.length === 1 ? "lies" : "lie"} in ${shown}:` : `${basename(file)} holds no script.`);
      ctx.table(list.slice(0, 40).map((one) => [one.file]));
      if (list.length > 40) ctx.say(`  and ${list.length - 40} more, see ${join(shown, LIST)}`);
      if (list.length) ctx.say(`Change the text of these files, not their names. Then: rbx scripts put ${words(ctx, file)}`);
      ctx.answer({ ok: true, folder, scripts: list });
    } else {
      const { target, changed, gone } = await put(ctx, file, folder, to), copy = words(ctx, target);
      ctx.say(`${plural(changed.length, "script")} changed: ${listed(changed.map((one) => one.path.join("/")))}.`);
      if (gone.length) ctx.say(`${plural(gone.length, "file")} ${gone.length === 1 ? "is" : "are"} missing in ${shown}; those scripts stayed as they were in the game.`);
      ctx.say(`The copy is ${copy}. ${basename(file)} was not touched.`, );
      ctx.say(`Next: rbx check ${copy} --mine. Then the person opens the copy in Studio with a double click and plays it.`);
      ctx.answer({ ok: true, file: target, changed: changed.map(({ source: _source, ...one }) => one), missing: gone.map((one) => one.file) });
    }
    return 0;
  },
};
