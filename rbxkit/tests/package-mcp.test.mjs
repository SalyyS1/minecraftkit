// rbx mcp: a small client of our own talks to the real server, in the old and in the new way of the protocol.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, symlinkSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { describe, test } from "node:test";
import { allCommands } from "../scripts/lib/core/commands.mjs";
import { fit, resultOf, start } from "../scripts/lib/mcp/call.mjs";
import { allow } from "../scripts/lib/mcp/folders.mjs";
import { argumentsOf, schemaOf, toolsFrom } from "../scripts/lib/mcp/tools.mjs";
import { savePng } from "../scripts/lib/look/files.mjs";
import { KIT, room } from "./package-lib.mjs";

const NEW = { "io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientInfo": { name: "test", version: "1" }, "io.modelcontextprotocol/clientCapabilities": {} };

// A client: ask(method, params) waits for the answer with the same id; raw(text) sends a line as it is.
function connect(t, folders, home) {
  const env = { ...process.env, HOME: home, USERPROFILE: home, RBXKIT_HOME: join(home, ".rbxkit") };
  const child = spawn(process.execPath, [join(KIT, "scripts/rbx.mjs"), "mcp", ...folders.flatMap((folder) => ["--folder", folder])], { env, stdio: ["pipe", "pipe", "pipe"] });
  const waiting = new Map(), others = [];
  let rest = "", err = "", number = 0;
  child.stderr.on("data", (part) => (err += part));
  child.stdout.setEncoding("utf8").on("data", (part) => {
    const lines = (rest + part).split("\n");
    rest = lines.pop();
    for (const line of lines) { const message = JSON.parse(line); (waiting.get(message.id) ?? ((one) => others.push(one)))(message); waiting.delete(message.id); } // anything that is not JSON breaks the test
  });
  const ended = new Promise((done) => child.on("close", (code) => done(code)));
  t.after(() => child.kill());
  const send = (message) => child.stdin.write(`${JSON.stringify(message)}\n`);
  const ask = (method, params, id = ++number) => new Promise((done) => { waiting.set(id, done); send({ jsonrpc: "2.0", id, method, params }); });
  return {
    child, others, ended, send, ask,
    raw: (text) => new Promise((done) => { waiting.set(undefined, done); child.stdin.write(text); }),
    tool: async (name, args = {}, meta = {}) => (await ask("tools/call", { name, arguments: args, _meta: { ...NEW, ...meta } })).result,
    err: () => err,
    async close() { child.stdin.end(); return ended; },
  };
}
const setting = (t) => { const base = room(t), games = join(base, "Trò chơi của An"), home = join(base, "home"); mkdirSync(games); mkdirSync(home); return { base, games, home }; };

describe("rbx mcp", { concurrency: true }, () => {
  test("the old way: initialize, list, ping", async (t) => {
    const { games, home } = setting(t), client = connect(t, [games], home);
    const hello = await client.ask("initialize", { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "test", version: "1" } });
    assert.equal(hello.result.protocolVersion, "2025-06-18");
    assert.equal(hello.result.serverInfo.name, "rbxkit");
    client.send({ jsonrpc: "2.0", method: "notifications/initialized" });
    const { result } = await client.ask("tools/list", {});
    assert.ok(result.tools.some((tool) => tool.name === "rbx_new"));
    assert.ok(!("resultType" in result) && !("ttlMs" in result));
    assert.deepEqual((await client.ask("ping")).result, {});
    assert.equal((await client.ask("initialize", { protocolVersion: "1999-01-01" })).result.protocolVersion, "2025-11-25");
    assert.equal(await client.close(), 0);
    assert.deepEqual(client.others, []);
  });

  test("the new way: every request names its version; wrong ones are refused as written down", async (t) => {
    const { games, home } = setting(t), client = connect(t, [games], home);
    const { result } = await client.ask("server/discover", { _meta: NEW });
    assert.equal(result.resultType, "complete");
    assert.ok(result.supportedVersions.includes("2026-07-28"));
    assert.ok(result.ttlMs > 0 && result.cacheScope === "public" && result.capabilities.tools);
    assert.equal(result._meta["io.modelcontextprotocol/serverInfo"].name, "rbxkit");
    const code = async (method, params) => (await client.ask(method, params)).error.code;
    assert.equal(await code("tools/list", { _meta: { ...NEW, "io.modelcontextprotocol/protocolVersion": "1900-01-01" } }), -32022);
    assert.equal(await code("tools/list", { _meta: { "io.modelcontextprotocol/protocolVersion": "2026-07-28" } }), -32602);
    assert.equal(await code("server/discover", {}), -32602);
    assert.equal(await code("resources/list", { _meta: NEW }), -32601);
    assert.equal(await code("tools/call", { name: "rbx_nothing", _meta: NEW }), -32602);
    assert.equal(await code("tools/call", { name: "rbx_games", arguments: [], _meta: NEW }), -32602);
  });

  test("broken lines and forged messages are answered, and the server goes on", async (t) => {
    const { games, home } = setting(t), client = connect(t, [games], home);
    assert.equal((await client.raw("this is no JSON\n")).error.code, -32700);
    assert.equal((await client.raw('[{"jsonrpc":"2.0","id":1,"method":"ping"}]\n')).error.code, -32600);
    assert.equal((await client.raw('{"jsonrpc":"2.0","id":null,"method":"ping"}\n')).error.code, -32600);
    client.child.stdin.write('\n{"jsonrpc":"2.0","method":"notifications/unknown"}\n{"jsonrpc":"2.0","id":77,"result":{}}\n{"jsonrpc":"2.0","method":"notifications/cancelled","params":{"requestId":5}}\n');
    // A letter of three bytes, cut in the middle.
    const text = Buffer.from(`${JSON.stringify({ jsonrpc: "2.0", id: "ờ", method: "ping" })}\n`), cut = text.indexOf(Buffer.from("ờ")) + 1;
    const answer = new Promise((done) => client.child.stdout.once("data", (part) => done(String(part))));
    client.child.stdin.write(text.subarray(0, cut));
    await new Promise((done) => setTimeout(done, 30));
    client.child.stdin.write(text.subarray(cut));
    assert.match(await answer, /"id":"ờ","result":\{\}/);
    assert.deepEqual(client.others.filter((one) => one.id !== "ờ"), []);
  });

  test("a new game, its next step, a guide", async (t) => {
    const { games, home } = setting(t), client = connect(t, [games], home);
    const made = await client.tool("rbx_new", { words: ["Chợ Nổi"], style: "island" });
    assert.equal(made.isError, false, made.content[0].text);
    assert.ok(existsSync(join(games, "cho-noi", "rbxkit.json")));
    const status = await client.tool("rbx_status", { project: "cho-noi" });
    assert.equal(status.isError, false, status.content[0].text);
    assert.deepEqual(JSON.parse(status.content[0].text), status.structuredContent);
    const again = await client.tool("rbx_new", { words: ["Chợ Nổi"] });
    assert.equal(again.isError, true);
    assert.match(again.content[0].text, /exists already/);
    assert.match((await client.tool("rbx_guide")).content[0].text, /Guides for rbx_guide/);
    assert.equal((await client.tool("rbx_guide", { name: "../../package" })).isError, true);
  });

  test("only inside of the named folders", async (t) => {
    const { base, games, home } = setting(t), client = connect(t, [games], home);
    mkdirSync(join(base, "secret"));
    writeFileSync(join(base, "secret", "rbxkit.json"), '{ "name": "secret" }');
    const refused = async (name, args) => { const { isError, content } = await client.tool(name, args); assert.equal(isError, true, JSON.stringify(args)); assert.match(content[0].text, /folders this server may use/); };
    await refused("rbx_status", { project: join(base, "secret") });
    await refused("rbx_status", { project: "../secret" });
    await refused("rbx_new", { words: ["X"], folder: "../secret/x" });
    await refused("rbx_new", { words: ["X"], folder: join(base, "x") });
    await refused("rbx_check", { words: ["~/x.rbxm"] });
    try { symlinkSync(join(base, "secret"), join(games, "link"), "junction"); await refused("rbx_status", { project: "link" }); await refused("rbx_new", { words: ["X"], folder: "link/x" }); } catch (error) { if (error.code !== "EPERM") throw error; }
    assert.ok(!existsSync(join(base, "x")) && !existsSync(join(base, "secret", "x")));
    // A game that begins above of the allowed folder does not belong to it.
    writeFileSync(join(base, "rbxkit.json"), '{ "name": "above" }');
    await refused("rbx_status", {});
  });

  test("without a named folder nothing is touched, and the sentence says what to do", async (t) => {
    const { base, home } = setting(t), client = connect(t, [join(base, "missing")], home);
    const { isError, content } = await client.tool("rbx_new", { words: ["X"] });
    assert.equal(isError, true);
    assert.match(content[0].text, /No folder was named.*rbx mcp --folder.*Not found/);
    assert.equal((await client.tool("rbx_guide")).isError, false);
  });

  test("a home folder behind a link is allowed under both names", async (t) => {
    const { base, games, home } = setting(t);
    try { symlinkSync(games, join(base, "games"), "junction"); } catch (error) { if (error.code === "EPERM") return t.skip("this computer does not allow links"); throw error; }
    const client = connect(t, [join(base, "games")], home);
    assert.equal((await client.tool("rbx_new", { words: ["One"], folder: join(games, "one") })).isError, false);
    assert.equal((await client.tool("rbx_status", { project: join(base, "games", "one") })).isError, false);
  });
});

test("every command is offered, with the options it really has", async () => {
  const commands = [...(await allCommands()).values()].filter((command) => !command.hidden && command.name !== "mcp"), tools = await toolsFrom(commands);
  assert.deepEqual(tools.map(({ command }) => command).sort(), commands.map(({ name }) => name).sort());
  for (const { tool, spec } of tools) {
    assert.match(tool.name, /^[A-Za-z0-9_.-]{1,128}$/);
    assert.ok(tool.description.length > 20, tool.name);
    for (const option of [...(spec.flags ?? []), ...(spec.values ?? []), ...(spec.many ?? [])]) assert.ok(tool.inputSchema.properties[option]?.description, `${tool.name} ${option}`);
  }
  const { tool } = tools.find(({ command }) => command === "doctor");
  assert.equal(tool.inputSchema.properties.fix.type, "boolean");
  assert.match(tool.inputSchema.properties.fix.description, /loads the missing tools/);
  assert.equal(tool.inputSchema.properties.with.type, "array");
});

test("inputs become the words of a command line, and nothing can smuggle in an option", () => {
  const command = { name: "new", summary: "s", help: 'rbx new "My Game"      makes it\n      --style ID    the look' }, spec = { flags: ["fast"], values: ["style"], many: ["only"] };
  const one = { command: "new", spec, tool: { name: "rbx_new", inputSchema: schemaOf(command, spec) } };
  assert.equal(one.tool.inputSchema.properties.style.description, "the look");
  assert.deepEqual(argumentsOf(one, { words: ["My Game", 3], fast: true, style: "--json", only: ["a", "b"] }).args, ["new", "My Game", "3", "--fast", "--style=--json", "--only=a,b"]);
  assert.deepEqual(argumentsOf(one, { fast: false }).args, ["new"]);
  for (const bad of [{ words: ["--project"] }, { words: ["-h"] }, { fast: "yes" }, { style: ["a", "b"] }, { colour: "red" }, { words: [{}] }, { project: 5 }]) assert.ok(argumentsOf(one, bad).wrong, JSON.stringify(bad));
});

describe("answers", { concurrency: true }, () => {
  const program = (t, text) => { const file = join(room(t), "stand-in.mjs"); writeFileSync(file, text); return file; };

  test("pictures come along, large ones smaller, foreign ones not at all", async (t) => {
    const folder = room(t), away = room(t), noise = (w, h) => { let n = 7; return { w, h, rgb: Uint8Array.from({ length: w * h * 3 }, () => (n = (n * 16807) % 2147483647) & 255) }; };
    savePng(join(folder, "small.png"), noise(40, 30));
    savePng(join(folder, "large.png"), noise(1100, 700));
    savePng(join(away, "foreign.png"), noise(10, 10));
    const answer = { ok: true, pictures: [{ file: "small.png" }, "large.png", join(away, "foreign.png"), "missing.png", "small.png"] };
    const result = await resultOf("look", folder, { code: 0, answer }, { may: allow([folder]).holds });
    const images = result.content.filter(({ type }) => type === "image");
    assert.deepEqual(images.map(({ mimeType }) => mimeType), ["image/png", "image/jpeg"]);
    assert.equal(Buffer.from(images[1].data, "base64").readUInt16BE(0), 0xffd8);
    assert.ok(JSON.stringify(result).length < 1_000_000, "Claude Desktop refuses more");
  });

  test("a command that stays open answers at once and is ended with everything it started", async (t) => {
    const file = program(t, 'import { spawn } from "node:child_process"; const child = spawn(process.execPath, ["-e", "setInterval(() => {}, 1000)"]); console.log(JSON.stringify({ ok: true, child: child.pid })); setInterval(() => {}, 1000);');
    const { child, done } = start(["walk"], room(t), { program: file, linger: 60 }), result = await done;
    assert.deepEqual([result.open, result.answer.ok], [true, true]);
    const { end } = await import("../scripts/lib/mcp/call.mjs");
    const closed = new Promise((ready) => child.on("close", ready));
    end(child);
    await closed;
    await new Promise((ready) => setTimeout(ready, 100));
    assert.throws(() => process.kill(result.answer.child, 0), { code: "ESRCH" });
  });

  test("no answer, a crash, a command without end", async (t) => {
    const quiet = await start(["x"], room(t), { program: program(t, 'process.stderr.write("something broke\\n"); process.exitCode = 3;') }).done;
    assert.match((await resultOf("x", ".", quiet)).content[0].text, /no answer \(exit code 3\)\.\nsomething broke/);
    const endless = start(["x"], room(t), { program: program(t, "setInterval(() => {}, 1000);"), most: 150 }), gone = new Promise((ready) => endless.child.on("close", ready)), late = await endless.done;
    assert.equal(late.late, true);
    assert.equal((await resultOf("x", ".", late)).isError, true);
    await gone; // Windows keeps the folder of a program until it has ended
  });

  test("a long answer is shortened and says so; a finding is no error, a stop is one", async () => {
    const rows = Array.from({ length: 5000 }, (_, i) => ({ name: `part ${i}`, say: "a sentence about this part" })), short = fit({ ok: false, rows }, 20_000);
    assert.ok(JSON.stringify(short).length <= 21_000 && short.rows.length >= 3);
    assert.match(short.shortened, /rows: only the first ones of 5000/);
    assert.equal((await resultOf("check", ".", { code: 1, answer: { ok: false, rows: [] } })).isError, false);
    assert.equal((await resultOf("check", ".", { code: 1, answer: { ok: false, error: "no project" } })).isError, true);
  });
});

test("cancelling stops the work, and nothing more is sent for it", async (t) => {
  const { games, home } = setting(t), client = connect(t, [games], home);
  await client.tool("rbx_new", { words: ["One"] });
  let answered = false;
  client.ask("tools/call", { name: "rbx_check", arguments: { project: "one" }, _meta: NEW }, "slow").then(() => (answered = true));
  client.send({ jsonrpc: "2.0", method: "notifications/cancelled", params: { requestId: "slow" } });
  // The next call waits for its turn in the same folder, so when it is answered the first one is over.
  assert.equal((await client.tool("rbx_status", { project: "one" })).isError, false);
  assert.equal(answered, false);
  assert.equal(await client.close(), 0);
});
