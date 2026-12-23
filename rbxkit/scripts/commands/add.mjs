import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { readJson, walk, writeJson, writeWhole } from "../lib/core/files.mjs";
import { openHistory } from "../lib/core/history.mjs";
import { addToTable, readTable } from "../lib/core/insert.mjs";
import { fill } from "../lib/core/project.mjs";
import { PROJECT_PLACES, features, parts } from "../lib/core/shelf.mjs";
import { listed, nearest, plural } from "../lib/core/words.mjs";

// Where a feature is hung in: the file, the table in it, and how the entry is written.
const SPOTS = {
  server: { file: "src/ServerScriptService/Main.server.luau", table: /Start\.run\(\s*\{/, entry: (name) => `Services.${name}`, what: "the start order of the server" },
  client: { file: "src/ReplicatedStorage/Client/Main.client.luau", table: /local ORDER[^={]*=\s*\{/, entry: (name) => `"${name}"`, what: "the start order of the player's side" },
  messages: { file: "src/ReplicatedStorage/Shared/Messages.luau", table: /Net\.define\(\s*\{/, entry: (name, value) => `${name} = ${value}`, what: "the list of messages", named: true },
  data: { file: "src/ServerScriptService/Data/Template.luau", table: /^return\s*(?:table\.freeze\()?\{/m, entry: (name, value) => `${name} = ${value}`, what: "the save of a player", named: true },
  money: { file: "src/ServerScriptService/Services/Data.luau", table: /Wallet\.start\(\s*\{/, entry: (name, value) => `${name} = ${value}`, what: "the money the server knows", named: true },
  buttons: { file: "src/ReplicatedStorage/Client/Screens/Hud.luau", table: /local BUTTONS[^={]*=\s*\{/, entry: (name, value) => `{ name = "${name}", ${value} }`, what: "the buttons on the screen" },
};
// ["Shop"] or { "coins": "0" } or { "coins": ["0", "money of the game"] }: name, value, remark behind the line
const pairs = (value) => (Array.isArray(value) ? value.map((name) => [name, null, ""]) : Object.entries(value ?? {}).map(([name, one]) => (Array.isArray(one) ? [name, one[0], one[1] ?? ""] : [name, one, ""])));

export default {
  name: "add",
  summary: "puts a ready-made feature into the game: service, screen, numbers, content, test",
  help: `rbx add              the features that are ready
rbx add shop         puts one in: copies its files, hangs it into the start order, messages and save, and names every new file and line
rbx add shop --dry   only says what it would do
Nothing is overwritten: when a file, a message or a field of that name exists already, it stops before the first change.
rbx undo takes the whole step back.`,
  async run(args, ctx) {
    const { dry, rest } = ctx.options(args, { flags: ["dry"] }), list = features(ctx.kit.root);
    if (rest.length === 0) {
      const inside = ctx.hasProject ? ctx.project.config.features ?? [] : [];
      if (list.length === 0) ctx.say("There are no ready features in this version yet. rbx parts shows the modules a feature is made of.");
      else ctx.table(list.map((one) => [one.id, `${one.say}${inside.includes(one.id) ? " (is in this game)" : ""}`])), ctx.say("Put one in: rbx add ID");
      ctx.answer({ ok: true, features: list.map(({ id, title, say }) => ({ id, title, say, here: inside.includes(id) })) });
      return 0;
    }
    if (rest.length > 1) ctx.fail("One feature at a time, so that each can be tried.", `rbx add ${rest[0]}`);
    const id = rest[0].toLowerCase(), one = list.find((feature) => feature.id === id);
    if (!one) { const near = nearest(id, list.map((feature) => feature.id)); ctx.fail(`There is no feature "${rest[0]}".`, `${near ? `Did you mean ${near}? ` : ""}${list.length > 0 ? `There are: ${list.map((feature) => feature.id).join(", ")}. ` : ""}Something else is written by hand: rbx parts ${rest[0]} shows what helps.`); }
    const { root, config } = ctx.project, home = join(ctx.kit.root, "features", id, "files"), files = walk(home, { skip: new Set() });

    // Everything is looked at before anything is changed.
    const doubles = [], byHand = [], edits = new Map(), say = [];
    if ((config.features ?? []).includes(id)) ctx.fail(`${one.title} is already in this game.`, `Its numbers lie in ${files.filter((file) => file.includes("/Config/")).join(", ") || "Shared/Config"}. To have a second one, copy its files under another name.`);
    const known = new Set(parts(root, PROJECT_PLACES).map((part) => part.id)), missing = (one.needs ?? []).filter((need) => !known.has(need));
    if (missing.length > 0) ctx.fail(`${one.title} needs ${listed(missing)}, which this project does not have.`, "The project has an older kit: rbx renew, then try again.");
    for (const file of files) if (existsSync(join(root, file))) doubles.push(`the file ${file}`);
    for (const [kind, spot] of Object.entries(SPOTS)) {
      for (const [name, value, remark] of pairs(one[kind])) {
        const path = join(root, spot.file), text = edits.get(spot.file) ?? (existsSync(path) ? readFileSync(path, "utf8") : null), table = text === null ? null : readTable(text, spot.table);
        const entry = spot.entry(name, value);
        if (!table) { byHand.push({ file: spot.file, do: `Write ${entry} into ${spot.what}.` }); continue; }
        if (spot.named ? table.names.includes(name) : table.entries.some((one) => one === entry || one.startsWith(`{ name = "${name}"`))) {
          // Money and saved fields may be shared: two features that both use coins use the same coins.
          if (["data", "money"].includes(kind) && (one.shares ?? []).includes(name)) { const line = `uses the ${name} that are there already`; if (!say.includes(line)) say.push(line); continue; }
          doubles.push(`"${name}" in ${spot.what} (${spot.file})`);
          continue;
        }
        const made = addToTable(text, spot.table, entry, remark);
        edits.set(spot.file, made.text);
        say.push({ file: spot.file, line: made.line, text: entry });
      }
    }
    if (doubles.length > 0) ctx.fail(`${one.title} was not put in, because this exists already: ${listed(doubles)}. Nothing was changed.`, "Rename or remove what is there, or build this feature by hand from the files in the kit: " + `features/${id}/files`);

    const lines = say.filter((row) => typeof row === "object");
    if (!dry) {
      openHistory(root).keep("add");
      for (const file of files) {
        const data = readFileSync(join(home, file)), target = join(root, file);
        mkdirSync(dirname(target), { recursive: true });
        writeFileSync(target, /\.(luau|json|md)$/.test(file) ? fill(data.toString("utf8"), { title: config.title ?? config.name }, file) : data);
      }
      for (const [file, text] of edits) writeWhole(join(root, file), text);
      writeJson(join(root, "rbxkit.json"), { ...readJson(join(root, "rbxkit.json")), features: [...(config.features ?? []), id] });
    }
    ctx.say(dry ? `${one.title} would bring:` : `${one.title} is in the game. New files:`);
    ctx.table(files.map((file) => [file]));
    if (lines.length > 0) ctx.say(dry ? "and these lines:" : "New lines:"), ctx.table(lines.map((row) => [`${row.file}:${row.line}`, row.text]));
    for (const row of say) if (typeof row === "string") ctx.say(`It ${row}.`);
    const after = [...byHand.map((row) => `${row.file}: ${row.do}`), ...(one.after ?? [])];
    if (after.length > 0) ctx.say("Left for you:"), ctx.table(after.map((text, i) => [`${i + 1}.`, text]));
    const next = dry ? `rbx add ${id}` : after.length > 0 ? "do what is left, then rbx make and rbx check" : "rbx make, then rbx check";
    ctx.say(`Next: ${next}`);
    ctx.answer({ ok: true, dry: Boolean(dry), feature: id, files, lines, left: after, next, count: plural(files.length, "file") });
    return 0;
  },
};
