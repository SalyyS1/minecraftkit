// What every command gets: the project, the kit, the tools, and plain ways to talk.
//   ctx.project   { root, config, path(...parts), place }      stops with one sentence outside of a project; ctx.hasProject asks first
//   ctx.kit       { root, name, title, version, engine }
//   ctx.tools     await ctx.tools.get("rojo") -> path of the program, or a stop that says what to do
//   ctx.run(program, args, { cwd, vars, input, timeout, live }) -> { code, out, err, late, seconds }, never throws because of the exit code
//   ctx.say(text)  ctx.table(rows)  ctx.fail(what, whatToDo)  ctx.answer(object)      answer is the one JSON line of --json
//   ctx.options(args, { flags: ["quick"], values: ["style"] }) -> { quick: true, style: "neon", rest: [...] }
//   ctx.report(name, { ok, rows })   keeps the result of a command in out/report.json (section "report" of the contract)
//   ctx.command(name, args)          runs another command of the kit and gives its answer
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { basename, dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { loadCommand } from "./commands.mjs";
import { readJson } from "./files.mjs";
import { writeReport } from "./report.mjs";
import { makeTools } from "./tools.mjs";

export class Stop extends Error {
  constructor(message, advice = "", code = 1) {
    super(message);
    this.advice = advice;
    this.code = code;
  }
}

const WIDEST = 48; // letters a column of a table is filled up to; longer cells just run on
const KIT = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");

export function findProject(folder) {
  for (let at = resolve(folder); ; at = dirname(at)) {
    if (existsSync(join(at, "rbxkit.json"))) return at;
    if (at === dirname(at)) return null;
  }
}

// Runs a program and waits. Gives { code, out, err, seconds }; never throws because of the exit code.
export function run(program, args = [], options = {}) {
  const { cwd, vars = {}, input, timeout = 120_000, live = false } = options;
  return new Promise((done, broken) => {
    const started = Date.now();
    const child = spawn(program, args, { cwd, env: Object.assign({}, process.env, vars), stdio: [input === undefined ? "ignore" : "pipe", "pipe", "pipe"], windowsHide: true });
    const out = [], err = [];
    let late = false;
    const clock = setTimeout(() => ((late = true), child.kill("SIGKILL")), timeout);
    child.stdout.on("data", (part) => (out.push(part), live && process.stdout.write(part)));
    child.stderr.on("data", (part) => (err.push(part), live && process.stderr.write(part)));
    child.on("error", (error) => (clearTimeout(clock), broken(error)));
    child.on("close", (code) => (clearTimeout(clock), done({ code: late ? 124 : (code ?? 1), out: Buffer.concat(out).toString("utf8"), err: Buffer.concat(err).toString("utf8"), late, seconds: (Date.now() - started) / 1000 })));
    if (input !== undefined) child.stdin.on("error", () => {}), child.stdin.end(input);
  });
}

export function options(args, { flags = [], values = [], many = [] } = {}, fail) {
  const found = { rest: [] };
  const list = [...args];
  while (list.length > 0) {
    const word = list.shift();
    if (word === "--") { found.rest.push(...list); break; }
    if (!word.startsWith("--")) { found.rest.push(word); continue; }
    const [name, ...tail] = word.slice(2).split("=");
    const given = tail.length > 0 ? tail.join("=") : undefined;
    if (flags.includes(name)) { found[name] = given === undefined || !["no", "false", "0"].includes(given); continue; }
    if (values.includes(name) || many.includes(name)) {
      const value = given ?? (list.length > 0 && !list[0].startsWith("--") ? list.shift() : undefined);
      if (value === undefined) fail(`--${name} needs a value.`, `For example: --${name}=...`);
      if (many.includes(name)) (found[name] ??= []).push(...value.split(",").map((one) => one.trim()).filter(Boolean));
      else found[name] = value;
      continue;
    }
    const all = [...flags, ...values, ...many];
    fail(`There is no option --${name}.`, all.length > 0 ? `Options: ${all.map((one) => "--" + one).join(", ")}.` : "This command has no options.");
  }
  return found;
}

export function makeContext({ folder = process.cwd(), json = false, quiet = false, kitRoot = KIT, tools = {} } = {}) {
  const kit = { root: kitRoot, ...readJson(join(kitRoot, "kit.json")) };
  const root = findProject(folder);
  const said = [];
  const say = (text = "") => { said.push(text); if (!json && !quiet) process.stdout.write(text + "\n"); };
  const fail = (what, whatToDo = "", code = 1) => { throw new Stop(what, whatToDo, code); };
  const table = (rows) => {
    const wide = [];
    for (const row of rows) row.forEach((cell, i) => (wide[i] = Math.min(WIDEST, Math.max(wide[i] ?? 0, String(cell ?? "").length))));
    for (const row of rows) say("  " + row.map((cell, i) => (i === row.length - 1 ? String(cell ?? "") : String(cell ?? "").padEnd(wide[i] + 2))).join("").trimEnd());
  };
  // A program that the system does not let start (a virus scanner, a rule of the computer, a missing file) is no fault of the kit.
  const start = async (program, args, given) => {
    try { return await run(program, args, given); } catch (error) {
      if (!["ENOENT", "EACCES", "EPERM", "UNKNOWN", "ENOEXEC", "EBADARCH"].includes(error.code)) throw error;
      const name = basename(program).replace(/\.exe$/i, "");
      return fail(`${name} cannot be started on this computer (${error.code}).`, error.code === "ENOENT" ? "rbx doctor says whether it is installed." : `Probably a virus scanner or a rule of the computer holds it back. Allow this file there: ${program}. rbx doctor tries it again.`);
    }
  };
  const ctx = { kit, json, quiet, folder: resolve(folder), say, said, table, fail, run: start };
  ctx.options = (args, spec) => options(args, spec, fail);
  let project;
  Object.defineProperty(ctx, "project", {
    get() {
      if (project) return project;
      if (!root) fail("This folder is not an RBXKit project (no rbxkit.json here or above).", 'Go into the project folder, or make a new game: rbx new "My Game"');
      let config;
      try { config = readJson(join(root, "rbxkit.json")); } catch (error) { fail(`rbxkit.json cannot be read: it is not valid JSON${error.line ? ` (line ${error.line})` : ""}.`, "Repair the line, or bring back the last good state: rbx undo"); }
      if (typeof config?.name !== "string" || !/^[\w.-]+$/.test(config.name)) fail('rbxkit.json has no usable "name".', 'Write a name of small letters, digits and "-", for example "name": "my-game".');
      return (project = { root, config, path: (...parts) => join(root, ...parts), place: join(root, "out", `${config.name}.rbxl`) });
    },
  });
  ctx.hasProject = Boolean(root);
  ctx.answered = null;
  // The one JSON line of a command. It is printed at once, so a command that stays open (a page in the browser) can answer too.
  ctx.answer = (value) => {
    if (json && !quiet && ctx.answered === null) process.stdout.write(JSON.stringify(value) + "\n");
    ctx.answered = value;
  };
  ctx.report = (name, value) => writeReport(ctx.project.root, name, value);
  ctx.command = async (name, args = [], { folder: at = root ?? folder, quiet: still = true } = {}) => {
    const command = await loadCommand(name);
    if (!command) fail(`This version of RBXKit has no command "${name}".`);
    const other = makeContext({ folder: at, json, quiet: still, kitRoot, tools });
    const code = await command.run(args, other);
    return { code: typeof code === "number" ? code : 0, answer: other.answered, said: other.said };
  };
  ctx.tools = makeTools(ctx, { run, ...tools });
  return ctx;
}
