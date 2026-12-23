#!/usr/bin/env node
// RBXKit: one command for a Roblox game made with an assistant.   node scripts/rbx.mjs COMMAND [--json] [--project FOLDER]
// Every file in scripts/commands is one command: export default { name, summary, help, async run(args, ctx) {} }
import { realpathSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { allCommands, commandNames, loadCommand } from "./lib/core/commands.mjs";
import { Stop, makeContext } from "./lib/core/context.mjs";
import { nearest } from "./lib/core/words.mjs";

// Words people and assistants try first, and the command that does it.
const OTHER = { build: "make", compile: "make", world: "make", rebuild: "make", create: "new", init: "new", start: "new", test: "check", lint: "check", verify: "check", screenshot: "look", picture: "look", render: "look", view: "look", run: "play", simulate: "play", restore: "undo", revert: "undo", history: "undo", redo: "undo", back: "undo", update: "renew", upgrade: "renew", install: "doctor", setup: "doctor", tools: "doctor", next: "status", progress: "status", list: "games", kinds: "games", feature: "add", features: "add", modules: "parts", pieces: "parts", release: "ship", deploy: "publish", upload: "publish", stats: "numbers", analytics: "numbers", search: "find", extract: "scripts", unpack: "scripts", code: "scripts" };

const ORDER = ["doctor", "new", "games", "styles", "parts", "add", "make", "check", "look", "screens", "walk", "play", "status", "undo", "studio", "cloud", "ship", "publish", "numbers", "find", "scripts", "renew", "mcp"];
async function help(ctx) {
  const place = (name) => (ORDER.indexOf(name) + 1 || 99);
  const list = [...(await allCommands()).values()].filter((command) => !command.hidden).sort((a, b) => place(a.name) - place(b.name) || (a.name < b.name ? -1 : 1));
  ctx.say(`${ctx.kit.title} ${ctx.kit.version}. Usage: rbx COMMAND, for example: rbx new "My Game"`);
  ctx.table(list.map((command) => [command.name, command.summary]));
  ctx.say("rbx COMMAND --help explains one command. --json gives the answer as one line of JSON. --project FOLDER works on another project.");
  ctx.answer({ version: ctx.kit.version, commands: list.map(({ name, summary }) => ({ name, summary })) });
}

export async function main(argv, settings = {}) {
  const end = argv.indexOf("--"), mine = end < 0 ? argv : argv.slice(0, end), after = end < 0 ? [] : argv.slice(end);
  const json = mine.includes("--json");
  const words = mine.filter((word) => word !== "--json");
  const at = words.indexOf("--project");
  const [, where] = at >= 0 ? words.splice(at, 2) : [];
  let ctx, name;
  const print = (value) => { if (!ctx || ctx.answered === null) process.stdout.write(JSON.stringify(value) + "\n"); };
  try {
    ctx = makeContext({ folder: where ?? process.cwd(), json, ...settings });
    if (at >= 0 && !where) ctx.fail("--project needs a folder.", "For example: --project ./my-game");
    let rest;
    [name, ...rest] = words;
    rest.push(...after);
    let code = 0;
    if (!name || ["help", "--help", "-h"].includes(name)) {
      if (name === "help" && rest[0]) [name, rest] = [rest[0], ["--help"]];
      else name = "";
    }
    if (["--version", "-v", "version"].includes(name)) ctx.say(ctx.kit.version), ctx.answer({ version: ctx.kit.version });
    else if (!name) await help(ctx);
    else {
      const command = await loadCommand(name);
      if (!command) {
        const known = commandNames(), guess = OTHER[name] ?? nearest(name, [...known, ...Object.keys(OTHER)]), near = known.includes(guess) ? guess : OTHER[guess];
        ctx.fail(`There is no command "${name}".`, near ? `Did you mean: rbx ${near}? rbx help lists all commands.` : "rbx help lists all commands.");
      }
      if ((rest.includes("--help") || rest.includes("-h")) && !command.ownHelp?.(rest)) ctx.say(command.help ?? command.summary), ctx.answer({ name: command.name, summary: command.summary, help: command.help ?? "" });
      else code = await command.run(rest, ctx);
    }
    code = typeof code === "number" ? code : 0;
    // A command that did not prepare an answer still gives valid JSON: the sentences it said.
    if (json) print({ ok: code === 0, say: ctx.said });
    return code;
  } catch (error) {
    if (error instanceof Stop) {
      if (json) print({ ok: false, error: error.message, do: error.advice });
      else process.stderr.write(error.message + (error.advice ? "\n" + error.advice : "") + "\n");
      return error.code;
    }
    // A mistake in the kit itself. Said plainly, so nobody looks for it in the game.
    const spot = /\(?(?:file:\/\/)?([^\s()]+\.mjs):(\d+):\d+\)?/.exec(error?.stack ?? "");
    const what = `RBXKit itself has a fault in "${name || "rbx"}": ${error?.message ?? error}`, tip = `${spot ? `Place: ${spot[1]} line ${spot[2]}. ` : ""}Your game is not the cause. Try the other commands, and report this text to the makers of RBXKit.`;
    if (json) print({ ok: false, error: what, do: tip, fault: true });
    else process.stderr.write(what + "\n" + tip + "\n" + (process.env.RBXKIT_DEBUG ? error.stack + "\n" : ""));
    return 70;
  }
}

const started = process.argv[1] && (() => { try { return realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url)); } catch { return false; } })();
// "rbx parts | head": the reader has seen enough and closes the line. That is no fault.
if (started) process.stdout.on("error", (error) => { if (error.code === "EPIPE") process.exit(0); throw error; });
if (started) process.exitCode = await main(process.argv.slice(2));
