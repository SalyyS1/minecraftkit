import test from "node:test";
import assert from "node:assert/strict";
import net from "node:net";
import { faceYaw, fill, isLoopback, normalise, pick } from "../scenario-format.mjs";
import { SHAPES, assignTargets, detour, minSpacing, shapePoints } from "../shapes.mjs";
import { kickHint, kickText, main, parseArgs } from "../scenario-runner.mjs";
import { renderReport } from "../scenario-report.mjs";
import { openRcon } from "../rcon.mjs";

const names = ["Ann", "Bob", "Cid"];

test("every shape returns one distinct place per bot inside its size", () => {
  for (const shape of SHAPES) {
    const points = shapePoints({ shape, count: 20, size: 10, digit: 4 });
    assert.equal(points.length, 20, shape);
    assert.ok(minSpacing(points) > 0.45, `${shape}: ${minSpacing(points)}`);
    assert.ok(points.every(([x, z]) => Math.abs(x) <= 7 && Math.abs(z) <= 7), shape);
  }
});

test("a heart has its tip in the south and is symmetric", () => {
  const points = shapePoints({ shape: "heart", count: 20, size: 10 });
  const tip = points.reduce((a, b) => (b[1] > a[1] ? b : a));
  assert.ok(Math.abs(tip[0]) < 0.1);
  assert.ok(Math.abs(points.reduce((sum, p) => sum + p[0], 0)) < 0.5);
});

test("targets are given to the nearest bot, each once", () => {
  assert.deepEqual(assignTargets([[0, 0], [10, 0], [20, 0]], [[21, 0], [1, 0], [11, 0]]), [1, 2, 0]);
});

test("a detour leads around an obstacle on the short side", () => {
  assert.deepEqual(detour([10, 5], [10, -5], [0, 0, 8]), []);
  const path = [[0, 12], ...detour([0, 12], [1, -12], [0, 0, 8]), [1, -12]];
  assert.ok(path.length > 4 && path.every(([x]) => x > -0.1), JSON.stringify(path));
  for (let i = 1; i < path.length; i++) for (let t = 0; t <= 1; t += 0.1) {
    const at = [0, 1].map((k) => path[i - 1][k] + (path[i][k] - path[i - 1][k]) * t);
    assert.ok(Math.hypot(...at) >= 7.9, JSON.stringify(at));
  }
});

test("who selects by number, name, range and list", () => {
  assert.deepEqual(pick(undefined, names), [0, 1, 2]);
  assert.deepEqual(pick(2, names), [1]);
  assert.deepEqual(pick("Cid", names), [2]);
  assert.deepEqual(pick({ from: 2 }, names), [1, 2]);
  assert.deepEqual(pick(["Ann", 3], names), [0, 2]);
});

test("placeholders are filled and item data survives", () => {
  assert.equal(fill('give {name} {id:"x"} {petals}', { name: "Ann" }), 'give Ann {id:"x"} {petals}');
});

test("face directions use the yaw of the F3 screen", () => {
  assert.equal(faceYaw("south", [0, 0]), 0);
  assert.equal(Math.round(faceYaw("centre", [5, 0], [0, 0])), 90);
  assert.equal(Math.round(faceYaw("out", [5, 0], [0, 0])), -90);
});

test("a broken scenario names every mistake", () => {
  const { problems } = normalise({ cast: { count: 2, names: ["ok_name", "no spaces"] }, steps: [{ do: "fly" }, { do: "chat" }, { do: "expect", what: "chat", pattern: "(" }, { do: "form", shape: "star", center: [0, 0] }] });
  assert.equal(problems.length, 5, problems.join("\n"));
  assert.match(problems.join("\n"), /no spaces.*[\s\S]*unknown "do": "fly"[\s\S]*needs "say"[\s\S]*regular expression[\s\S]*Unknown shape/);
});

test("remote servers need a flag and console steps need a password", async () => {
  assert.ok(isLoopback("127.0.0.1") && isLoopback("localhost") && !isLoopback("play.example.org"));
  const file = new URL("./fixture-scenario.json", import.meta.url).pathname;
  await assert.rejects(main([file, "--host", "play.example.org"], {}), /--allow-remote/);
  await assert.rejects(main([file], {}), /MC_RCON_PASSWORD/);
  await assert.rejects(main([file, "--port", "1"], { MC_RCON_PASSWORD: "x" }), /No server at 127\.0\.0\.1:1/);
  assert.throws(() => parseArgs(["a.json", "--port"]), /needs a value/);
  assert.throws(() => parseArgs(["--speed"]), /Unknown option/);
});

test("kick reasons become readable text with advice", () => {
  assert.equal(kickText('{"translate":"multiplayer.disconnect.server_full"}'), "multiplayer.disconnect.server_full");
  assert.equal(kickText({ type: "compound", value: { text: { type: "string", value: "Connection throttled!" } } }), "Connection throttled!");
  assert.match(kickHint("Connection throttled! Please wait"), /connection-throttle/);
  assert.match(kickHint("multiplayer.disconnect.unverified_username"), /online-mode=false/);
});

test("the RCON client joins long replies and reports a wrong password", async () => {
  const packet = (id, type, body) => { const b = Buffer.alloc(body.length + 14); b.writeInt32LE(body.length + 10, 0); b.writeInt32LE(id, 4); b.writeInt32LE(type, 8); b.write(body, 12); return b; };
  const long = "x".repeat(4096);
  const server = net.createServer((c) => {
    c.on("error", () => {});
    c.on("data", (d) => {
      const [size, id, type] = [d.readInt32LE(0), d.readInt32LE(4), d.readInt32LE(8)];
      if (size !== d.length - 4) { c.destroy(); return; } // like Minecraft: one read, one packet
      const body = d.toString("utf8", 12, size + 2);
      if (type === 3) c.write(packet(body === "right" ? id : -1, 2, ""));
      else if (type !== 2) c.write(packet(id, 0, "Unknown request 64"));
      else if (body === "help") { c.write(packet(id, 0, long)); c.write(packet(id, 0, "the end")); } else c.write(packet(id, 0, `did ${body}`));
    });
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const { port } = server.address();
  const rcon = await openRcon({ port, password: "right" });
  assert.deepEqual(await Promise.all(["/list", "say hi", "help"].map(rcon.run)), ["did list", "did say hi", `${long}the end`]);
  rcon.close();
  await assert.rejects(openRcon({ port, password: "wrong" }), /password rejected/);
  server.close();
});

test("the HTML report escapes text from the server", () => {
  const html = renderReport({
    name: "<b>", description: "", ok: false, version: "1.21.11", server: "127.0.0.1:1", started: "2026-01-01T00:00:00Z", duration_ms: 5,
    summary: { bots: 1, steps: 1, failed_steps: 1, bots_with_errors: 1, process_rss_mb: 1 }, formations: [{ step: "Heart", placed: [{ name: "A", target: [0, 0], at: [0.1, 0], off: 0.1 }] }],
    steps: [{ phase: "steps", name: "x", do: "wait", ok: false, ms: 5, detail: "<script>" }], bots: [{ name: "A", joins: 1, join_ms: 5, walked_blocks: 0, lines_said: 0, errors: ["<img>"] }], chat: ["<i>"],
  });
  assert.doesNotMatch(html, /<script|<img>|<i>|<b><\/h1>/);
  assert.match(html, /<svg/);
});
