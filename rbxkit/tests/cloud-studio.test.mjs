// The road with Studio, against a stand-in for its server: the talk, the one missing thing, open, play, pictures, and entries for assistants.
import assert from "node:assert/strict";
import { chmodSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { env } from "node:process";
import { test } from "node:test";
import { kit, rbx, smallProject } from "./cloud-lib.mjs";

const NAMES = ["RBXKIT_STUDIO_MCP", "RBXKIT_STUDIO_PATIENCE", "RBXKIT_PLATFORM", "RBXKIT_USER_HOME", "RBXKIT_USER_VARS", "RBXKIT_HOME", "RBXKIT_STUDIO_START"];

// A project and a person with an empty home folder. settings: what the stand-in shall do; null: no stand-in.
function start(t, settings, { platform = "linux", vars = {} } = {}) {
  const project = smallProject(t), person = join(project.base, "person"), old = NAMES.map((name) => [name, env[name]]), log = join(project.base, "talk.log");
  mkdirSync(person, { recursive: true });
  t.after(() => { for (const [name, value] of old) { if (value === undefined) delete env[name]; else env[name] = value; } });
  for (const name of NAMES) delete env[name];
  Object.assign(env, { RBXKIT_STUDIO_PATIENCE: "120", RBXKIT_PLATFORM: platform, RBXKIT_USER_HOME: person, RBXKIT_USER_VARS: JSON.stringify(vars), RBXKIT_HOME: project.home, RBXKIT_STUDIO_START: "3" });
  const use = (more) => { env.RBXKIT_STUDIO_MCP = JSON.stringify([process.execPath, join(kit, "tests", "studio-standin.mjs"), JSON.stringify({ log, state: join(project.base, "windows.json"), ...settings, ...more })]); };
  if (settings) use(settings);
  project.prove();
  const put = (file, data) => { mkdirSync(dirname(join(person, file)), { recursive: true }); writeFileSync(join(person, file), data); };
  return { project, person, put, use, windows: () => JSON.parse(readFileSync(join(project.base, "windows.json"), "utf8")), calls: () => (existsSync(log) ? readFileSync(log, "utf8").trim().split("\n").map((line) => JSON.parse(line)) : []) };
}
const used = (calls) => calls.filter((one) => one.method === "tools/call").map((one) => one.params.name);
const EMPTY = { id: "studio-1", name: "Start page", state: "Place is not open" };

test("on a computer without Studio the kit says so and names the other road", async (t) => {
  const { project } = start(t, null);
  const end = await rbx(project, "studio");
  assert.equal(end.code, 0);
  assert.match(end.said, /only for Windows and Mac[\s\S]*rbx cloud/);
  assert.match((await rbx(project, "studio", "play")).error, /does not run on this computer/);
  assert.match((await rbx(project, "studio", "live")).error, /needs Studio on this computer/);
});

test("each time exactly one thing is named that is missing", async (t) => {
  const { project, person, use } = start(t, null, { platform: "win32", vars: {} });
  assert.match((await rbx(project, "studio")).answer.missing, /Studio is missing: the person installs it/);
  const folder = join(person, "AppData", "Local", "Roblox", "Versions", "version-1");
  mkdirSync(folder, { recursive: true });
  writeFileSync(join(folder, "RobloxStudioBeta.exe"), "");
  const old = await rbx(project, "studio", "open");
  assert.match(old.error, /too old/);
  assert.match(old.advice, /let it update itself/);
  use({ studios: [] });
  assert.match((await rbx(project, "studio")).answer.missing, /door is locked or no place is open/);
  use({ dead: true });
  assert.match((await rbx(project, "studio")).said, /did not start.*port 13469 is in use/);
  use({ old: true });
  assert.match((await rbx(project, "studio", "tools")).error, /speaks another language/);
  use({ studios: [{ id: "studio-7", name: "Baseplate", mode: "Edit" }] });
  const good = await rbx(project, "studio");
  assert.equal(good.code, 0);
  assert.deepEqual(good.answer.studios.map((one) => one.id), ["studio-7"]);
});

test("the live list decides: every page is read, new and missing tools are named", async (t) => {
  const { project } = start(t, { studios: [{ id: "studio-1", name: "Baseplate", mode: "Edit" }], fresh: "make_coffee", gone: ["generate_scene"] });
  const { answer } = await rbx(project, "studio", "tools");
  const memory = JSON.parse(readFileSync(join(kit, "data", "studio-tools.json"), "utf8"));
  assert.equal(answer.tools.length, memory.tools.length);
  assert.deepEqual([answer.fresh, answer.gone, answer.live], [["make_coffee"], ["generate_scene"], true]);
});

test("a freshly started server that finds the windows late is asked again", async (t) => {
  const { project } = start(t, { studios: [{ id: "studio-1", name: "Baseplate", mode: "Edit" }], late: 250 });
  env.RBXKIT_STUDIO_PATIENCE = "900";
  assert.equal((await rbx(project, "studio")).code, 0);
});

test("open puts the place into Studio, closes its own older version, and never closes somebody else's place", async (t) => {
  const { project, windows, use, calls } = start(t, { studios: [EMPTY] });
  assert.equal((await rbx(project, "studio", "open")).code, 0);
  assert.equal(windows().studios[0].file, join(project.root, "out", "small-game.rbxl"));
  assert.equal((await rbx(project, "studio", "open")).code, 0); // again, now it has to be closed first
  assert.deepEqual(used(calls()).filter((name) => /place/.test(name)), ["open_place", "close_place", "open_place"]);
  writeFileSync(join(project.base, "windows.json"), JSON.stringify({ studios: [{ id: "studio-3", name: "My castle", placeId: 5, mode: "Edit" }], playing: false, next: 10 }));
  const other = await rbx(project, "studio", "open");
  assert.match(other.error, /shows something else: "My castle"/);
  assert.equal(windows().studios[0].placeId, 5);
  use({ dirty: true });
  assert.match((await rbx(project, "studio", "open", "--close")).error, /could not be closed/);
  use({});
  assert.equal((await rbx(project, "studio", "open", "--close")).code, 0);
  assert.ok(!calls().some((one) => one.wrong), JSON.stringify(calls().filter((one) => one.wrong)));
});

test("play starts, reads both sides, takes a picture and always stops", async (t) => {
  const { project, windows, calls } = start(t, { studios: [{ ...EMPTY, name: "small-game.rbxl", file: "C:\\games\\small-game.rbxl", mode: "Edit" }] });
  const end = await rbx(project, "studio", "play", "0.1");
  assert.equal(end.code, 0, end.all);
  assert.deepEqual(end.answer.rows.map((row) => row.state), ["ok", "ok", "ok", "ok"]);
  assert.ok(existsSync(end.answer.picture));
  assert.equal(windows().playing, false);
  assert.equal(project.json("out/report.json").studio.ok, true);
  assert.ok(!calls().some((one) => one.wrong), JSON.stringify(calls().filter((one) => one.wrong)));
});

test("play finds errors, a fall and a missing figure, and stops the test all the same", async (t) => {
  const { project, windows, use } = start(t, { studios: [{ id: "studio-1", name: "small-game.rbxl", mode: "Edit" }], errors: ["Main:3: attempt to index nil with 'Coins'"], fall: true });
  const end = await rbx(project, "studio", "play", "0.1");
  assert.equal(end.code, 1);
  assert.match(end.said, /BAD +the figure stays on the ground +it fell from 4 to -400/);
  assert.match(end.said, /BAD +no errors on the server +1 error: Main:3: attempt to index nil/);
  assert.equal(windows().playing, false);
  use({ nobody: true, dark: true });
  const empty = await rbx(project, "studio", "play", "0.1");
  assert.match(empty.said, /BAD +a figure stands in the world/);
  assert.match(empty.said, /No picture/);
  use({ start: "Start play hasn't finished yet" });
  assert.match((await rbx(project, "studio", "play", "0.1")).advice, /rbx studio stop/);
});

test("pictures: a named camera, all marked views, and a clear sentence when Studio is minimized", async (t) => {
  const { project, use, calls } = start(t, { studios: [{ id: "studio-1", name: "small-game.rbxl", mode: "Edit" }], views: [{ order: 1, text: "Start", from: [0, 5, 0], to: [0, 5, -40] }, { order: 2, text: "Tower", from: [9, 5, 0], to: [9, 5, -40] }] });
  assert.match((await rbx(project, "studio", "picture", "--from", "1,2,3")).error, /needs both/);
  assert.match((await rbx(project, "studio", "picture", "--from", "1,2", "--to", "0,0,0")).error, /three numbers/);
  const one = await rbx(project, "studio", "picture", "gate", "--from", "0,20,60", "--to", "0,8,0");
  assert.match(one.answer.pictures[0].file, /gate\.png$/);
  assert.deepEqual((await rbx(project, "studio", "picture", "--views")).answer.pictures.map((picture) => picture.text), ["Start", "Tower"]);
  const cameras = calls().filter((call) => call.params?.name === "screen_capture").map((call) => call.params.arguments.camera_position);
  assert.deepEqual(cameras, [[0, 20, 60], [0, 5, 0], [9, 5, 0]]);
  use({ dark: true });
  assert.match((await rbx(project, "studio", "picture")).said, /No picture/);
});

test("save never publishes, and says when the person has to do it", async (t) => {
  const { project, calls, use } = start(t, { studios: [{ id: "studio-1", name: "Baseplate", mode: "Edit" }] });
  const first = await rbx(project, "studio", "save");
  assert.equal(first.code, 1);
  assert.match(first.said, /always done by hand/);
  use({ busy: true });
  assert.match((await rbx(project, "studio", "save", "a", "note")).said, /rbx studio stop/);
  assert.ok(!used(calls()).some((name) => /publish/i.test(name)));
});

test("tools that can destroy or cost something wait for a yes, harmless ones do not", async (t) => {
  const { project, calls } = start(t, { studios: [{ id: "studio-1", name: "Baseplate", mode: "Edit" }] });
  assert.match((await rbx(project, "studio", "do", "search_game_tree", "{}")).error, /needs "/);
  assert.equal((await rbx(project, "studio", "do", "get_studio_state")).code, 0);
  const plan = await rbx(project, "studio", "do", "generate_mesh", '{"prompt":"a lamp"}');
  assert.ok(plan.code === 2 || /needs "/.test(plan.error), plan.all);
  const code = '{"code":"workspace:ClearAllChildren()","datamodel_type":"Edit"}', ask = await rbx(project, "studio", "do", "execute_luau", code);
  assert.equal(ask.code, 2);
  assert.ok(!used(calls()).includes("execute_luau"));
  assert.equal((await rbx(project, "studio", "do", "execute_luau", code, "--yes", ask.answer.word)).code, 0);
  assert.equal((await rbx(project, "studio", "do", "execute_luau", code.replace("Clear", "Klear"), "--yes", ask.answer.word)).code, 2);
  assert.equal((await rbx(project, "studio", "do", "unknown_tool", "{}")).code, 2);
});

test("two open windows: the kit asks which one, or takes the one with the place of this project", async (t) => {
  const two = [{ id: "a", name: "My castle", mode: "Edit", placeId: 5 }, { id: "b", name: "small-game.rbxl", mode: "Edit", file: "C:/games/small-game.rbxl" }];
  const { project, calls, use } = start(t, { studios: two });
  await rbx(project, "studio", "picture");
  assert.equal(calls().find((one) => one.params?.name === "screen_capture").params.arguments.studio_id, "b");
  writeFileSync(join(project.base, "windows.json"), JSON.stringify({ studios: [two[0], { id: "c", name: "Baseplate", mode: "Edit" }], playing: false, next: 1 }));
  use({});
  const which = await rbx(project, "studio", "picture");
  assert.match(which.error, /2 windows of Studio are open: "My castle" and "Baseplate"/);
  assert.equal((await rbx(project, "studio", "picture", "--studio", "castle")).code, 0);
});

// ---- entries for assistants

const connect = async (project, id) => { const plan = await rbx(project, "studio", "connect", "--assistant", id); return plan.answer?.word ? { plan, ...(await rbx(project, "studio", "connect", "--assistant", id, "--yes", plan.answer.word)) } : plan; };
const WINDOWS = { command: "cmd.exe", args: ["/c", "cd /d %LOCALAPPDATA%\\Roblox && .\\mcp.bat"] };

test("the entry is written after a yes, in the form of each assistant, and never twice", async (t) => {
  const { project, person } = start(t, null, { platform: "win32" });
  const read = (file) => JSON.parse(readFileSync(join(person, file), "utf8"));
  const plan = await rbx(project, "studio", "connect", "--assistant", "cursor");
  assert.equal(plan.code, 2);
  assert.ok(!existsSync(join(person, ".cursor")));
  for (const id of ["cursor", "gemini", "antigravity", "claude-desktop", "codex", "claude", "vscode"]) assert.equal((await connect(project, id)).code, 0, id);
  assert.deepEqual(read(".cursor/mcp.json"), { mcpServers: { Roblox_Studio: { type: "stdio", ...WINDOWS } } });
  assert.deepEqual(read(".gemini/settings.json"), { mcpServers: { Roblox_Studio: WINDOWS } });
  assert.deepEqual(read(".gemini/config/mcp_config.json"), { mcpServers: { Roblox_Studio: WINDOWS } });
  assert.deepEqual(read("AppData/Roaming/Claude/claude_desktop_config.json"), { mcpServers: { Roblox_Studio: WINDOWS } });
  assert.equal(readFileSync(join(person, ".codex/config.toml"), "utf8"), "[mcp_servers.Roblox_Studio]\ncommand = \"cmd.exe\"\nargs = [\"/c\", 'cd /d %LOCALAPPDATA%\\Roblox && .\\mcp.bat']\n");
  assert.deepEqual(project.json(".mcp.json"), { mcpServers: { Roblox_Studio: { type: "stdio", ...WINDOWS } } });
  assert.deepEqual(project.json(".vscode/mcp.json"), { servers: { Roblox_Studio: { type: "stdio", ...WINDOWS } } });
  for (const id of ["cursor", "codex", "claude", "vscode"]) { const again = await connect(project, id); assert.equal(again.code, 0); assert.match(again.said, /knows Studio already/, id); }
});

test("what stood in the files stays, a copy is kept, the archived server is replaced", async (t) => {
  const { project, person, put } = start(t, null, { platform: "win32" });
  put(".cursor/mcp.json", '{\n    "other": 1,\n    "mcpServers": {\n        "mine": { "command": "x" },\n        "Roblox Studio": { "command": "C:/tools/rbx-studio-mcp.exe", "args": ["--stdio"] }\n    }\n}\n');
  assert.equal((await connect(project, "cursor")).code, 0);
  const text = readFileSync(join(person, ".cursor/mcp.json"), "utf8"), data = JSON.parse(text);
  assert.deepEqual([data.other, Object.keys(data.mcpServers)], [1, ["mine", "Roblox_Studio"]]);
  assert.match(text, /\n {4}"other"/); // the same indentation as before
  assert.match(readFileSync(join(person, ".cursor/mcp.json.before-rbxkit"), "utf8"), /rbx-studio-mcp/);
  put(".codex/config.toml", 'model = "x" # my model\n\n[mcp_servers.other]\ncommand = "a"\n\n[mcp_servers."Roblox_Studio"]\ncommand = "rbx-studio-mcp"\n\n[mcp_servers.Roblox_Studio.env]\nA = "1"\n\n[tui]\ntheme = "dark"\n');
  assert.equal((await connect(project, "codex")).code, 0);
  assert.equal(readFileSync(join(person, ".codex/config.toml"), "utf8"), 'model = "x" # my model\n\n[mcp_servers.other]\ncommand = "a"\n\n[mcp_servers.Roblox_Studio]\ncommand = "cmd.exe"\nargs = ["/c", \'cd /d %LOCALAPPDATA%\\Roblox && .\\mcp.bat\']\n\n[mcp_servers.Roblox_Studio.env]\nA = "1"\n\n[tui]\ntheme = "dark"\n');
});

test("a file with comments or mistakes, or a foreign entry of the same name, is not touched", async (t) => {
  const { project, person, put } = start(t, null, { platform: "win32" });
  const broken = '{ // my servers\n "mcpServers": {} }';
  put(".cursor/mcp.json", broken);
  const end = await connect(project, "cursor");
  assert.match(end.error, /does not touch/);
  assert.match(end.advice, /Quick connect/);
  assert.equal(readFileSync(join(person, ".cursor/mcp.json"), "utf8"), broken);
  put(".gemini/settings.json", '{ "mcpServers": { "Roblox_Studio": { "command": "node", "args": ["mine.js"] } } }');
  assert.match((await connect(project, "gemini")).error, /points somewhere else/);
  put(".codex/config.toml", 'mcp_servers = { a = { command = "x" } }\n');
  assert.match((await connect(project, "codex")).error, /does not touch/);
});

test("a user name with a space or special letters gets the program itself; Claude Code writes its own settings", async (t) => {
  const { project, person } = start(t, null, { platform: "win32", vars: { LOCALAPPDATA: "" } });
  const local = join(person, "Nguyễn Văn", "Local"), folder = join(local, "Roblox", "Versions", "version-9");
  mkdirSync(folder, { recursive: true });
  for (const file of ["RobloxStudioBeta.exe", "StudioMCP.exe"]) writeFileSync(join(folder, file), "");
  env.RBXKIT_USER_VARS = JSON.stringify({ LOCALAPPDATA: local });
  const end = await connect(project, "cursor");
  assert.match(end.plan.said, /After an update of Studio it has to be written again/);
  assert.deepEqual(JSON.parse(readFileSync(join(person, ".cursor/mcp.json"), "utf8")).mcpServers.Roblox_Studio, { type: "stdio", command: join(folder, "StudioMCP.exe"), args: [] }.args.length ? null : { type: "stdio", command: join(folder, "StudioMCP.exe") });

  if (process.platform === "win32") return; // the small program below is a shell script
  const bin = join(project.base, "bin"), note = join(project.base, "note.txt");
  mkdirSync(bin, { recursive: true });
  writeFileSync(join(bin, "claude"), `#!/bin/sh\nfor one in "$@"; do echo "$one" >> "${note}"; done\n`), chmodSync(join(bin, "claude"), 0o755);
  Object.assign(env, { RBXKIT_PLATFORM: "darwin", RBXKIT_USER_VARS: JSON.stringify({ PATH: bin, CLAUDECODE: "1" }) });
  const own = await rbx(project, "studio", "connect"); // the running assistant is recognized
  assert.match(own.answer.ask, /Claude Code/);
  assert.equal((await rbx(project, "studio", "connect", "--yes", own.answer.word)).code, 0);
  assert.deepEqual(readFileSync(note, "utf8").trim().split("\n"), ["mcp", "add", "--scope", "user", "--transport", "stdio", "Roblox_Studio", "--", "/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP"]);
});

test("an assistant the kit does not know gets the usual entry to copy, a misspelled one a hint", async (t) => {
  const { project } = start(t, null, { platform: "win32" });
  const other = await rbx(project, "studio", "connect", "--assistant", "some-new-editor");
  assert.equal(other.code, 1);
  assert.deepEqual(other.answer.entry, { mcpServers: { Roblox_Studio: WINDOWS } });
  assert.match((await rbx(project, "studio", "connect", "--assistant", "cusor")).advice, /Did you mean cursor/);
});
