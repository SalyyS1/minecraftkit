// Helpers for the tests of cloud, publish, ship, numbers, find, assets and studio: a small project, the stand-in, commands without a new process.
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join, resolve } from "node:path";
import { env } from "node:process";
import { fileURLToPath } from "node:url";
import { loadCommand } from "../scripts/lib/core/commands.mjs";
import { makeContext, Stop } from "../scripts/lib/core/context.mjs";
import { hash, stateOf } from "../scripts/lib/core/files.mjs";
import { startStandin } from "./cloud-standin.mjs";

export const kit = resolve(dirname(fileURLToPath(import.meta.url)), "..");

const FILES = {
  "rbxkit.json": '{ "name": "small-game", "title": "Small Game", "kind": "obby", "kit": "1.0.0", "answers": {} }',
  "GAME.md": "# Small Game\nJump to the top of the lighthouse with a friend.\n",
  "CREDITS.md": "# Credits\n",
  "default.project.json": '{ "name": "small-game", "tree": { "$className": "DataModel" } }',
  "src/ServerScriptService/Main.server.luau": '--!strict\nprint("hello")\n',
  "src/ReplicatedStorage/Shared/Config/Coins.luau": "--!strict\nreturn { value = 1 }\n",
};

// A project folder that goes away after the test. The key and the home folder of the person are never touched.
export function smallProject(t, more = {}) {
  const base = mkdtempSync(join(env.RBXKIT_TEST_ROOM ?? tmpdir(), "rbxkit-cloud-")), root = join(base, "small game đẹp");
  t.after(() => rmSync(base, { recursive: true, force: true, maxRetries: 10 }));
  const put = (file, data) => { mkdirSync(dirname(join(root, file)), { recursive: true }); writeFileSync(join(root, file), data); };
  for (const [file, data] of [...Object.entries(FILES), ...Object.entries(more)]) put(file, data);
  return {
    base, root, put, home: join(base, "home"),
    get: (file) => (existsSync(join(root, file)) ? readFileSync(join(root, file), "utf8") : null),
    json: (file) => JSON.parse(readFileSync(join(root, file), "utf8")),
    // As if rbx make, check and play had just passed for the files as they are now.
    prove(text = "place one", states = { check: true, play: true }) {
      const data = Buffer.from(`<roblox!${text}`);
      put("out/small-game.rbxl", data);
      const state = stateOf(root), report = { make: { ok: true, state, sum: hash(data), at: new Date().toISOString() } };
      for (const [name, ok] of Object.entries(states)) report[name] = { ok, state, rows: ok ? [{ name, state: "ok", say: "fine" }] : [{ name: "doors", state: "bad", say: "the door leads nowhere", file: "src/Door.luau", line: 3 }] };
      put("out/report.json", JSON.stringify(report));
    },
  };
}

// The programs of this computer lie in the folder of tools, which the pretended home hides: they stay where they are and are named.
const PROGRAMS = (() => { const { tools } = makeContext({ folder: kit, quiet: true }); return ["lune", "rojo"].map((name) => tools.find(name)).filter(Boolean).map((path) => dirname(path)); })();
const NAMES = ["RBXKIT_TOOLS", "RBXKIT_CLOUD_BASE", "ROBLOX_API_KEY", "ROBLOX_API_KEY_FILE", "RBXKIT_CLOUD_STEP", "RBXKIT_CLOUD_PATIENCE", "RBXKIT_HOME", "RBXKIT_NO_WINDOWS"];

// Starts the stand-in and points the kit at it. The variables are put back after the test.
export async function withRoblox(t, project, settings = {}) {
  const roblox = await startStandin(settings), old = NAMES.map((name) => [name, env[name]]);
  for (const name of NAMES) delete env[name];
  Object.assign(env, { RBXKIT_TOOLS: PROGRAMS.join(delimiter), RBXKIT_CLOUD_BASE: roblox.url, ROBLOX_API_KEY: roblox.key, RBXKIT_CLOUD_STEP: "0.01", RBXKIT_HOME: project.home, RBXKIT_NO_WINDOWS: "1" });
  t.after(async () => { for (const [name, value] of old) { if (value === undefined) delete env[name]; else env[name] = value; } await roblox.close(); });
  return roblox;
}

// Runs a command in this process. -> { code, said, answer, error, advice, all }
export async function rbx(project, name, ...args) {
  const ctx = makeContext({ folder: project.root, quiet: true, json: true }), command = await loadCommand(name);
  try {
    const code = await command.run(args, ctx), said = ctx.said.join("\n");
    return { code: typeof code === "number" ? code : 0, said, answer: ctx.answered, all: said + JSON.stringify(ctx.answered) };
  } catch (error) {
    if (!(error instanceof Stop)) throw error;
    const said = ctx.said.join("\n");
    return { code: error.code || 1, said, error: error.message, advice: error.advice, answer: ctx.answered, all: `${said}\n${error.message}\n${error.advice}` };
  }
}

// Runs once, takes the word from the plan and runs again with it: what an assistant does after a yes.
export async function afterYes(project, name, ...args) {
  const plan = await rbx(project, name, ...args);
  if (!plan.answer?.word) throw new Error(`no question was asked: ${plan.all}`);
  return Object.assign({ plan }, await rbx(project, name, ...args, "--yes", plan.answer.word));
}
