// The time limit of the test engine is no fault of the game, and a loop that never ends is one, although both end with the same words.
import assert from "node:assert/strict";
import { test } from "node:test";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { ENOUGH, findEngine, job, read, runJobs } from "../scripts/lib/play/engine.mjs";
import { errorRows, startRows, visitRows } from "../scripts/lib/play/judge.mjs";
import { storyOf } from "../scripts/lib/play/story.mjs";
import { makeFolder, smallGame } from "./play-game.mjs";

const OVER = "Script timeout: exhausted allowed execution time", CAP = "after frame 4056: reached wall-clock cap (47.0 s)";
const fact = (time, row) => ({ time, kind: "message", message: `@rbx ${JSON.stringify(row)}` });
// what the engine answers for a visit that was cut off after `until` seconds; `frames` and `trace` say where
const answer = ({ until, frames = until * 30, trace = "ReplicatedStorage.Kit.Client.Clock:44\n", failed = true }) => ({
  status: failed ? "error" : "ok", failure: failed ? CAP : "", frames, duration: 82,
  output: [fact(1, { kind: "born", who: "Player", at: [0, 3, 0] }), fact(2, { kind: "moved", who: "Player" }), fact(until, { kind: "step", who: "Player", took: 1, did: "You walked.", why: "" }),
    ...(failed ? [{ time: until, side: "client", kind: "error", message: OVER, trace }, { time: until, side: "client", kind: "error", message: CAP }] : [{ time: until, kind: "message", message: `@rbx ${JSON.stringify({ kind: "end", who: "Player", why: "time" })}` }])],
});
// a stand-in for the engine: each call takes the next answer for a job, the last one stays
const engineOf = (t, answers) => {
  const ctx = makeContext({ folder: smallGame(makeFolder(t)), quiet: true }), asked = [];
  ctx.run = async (_, __, { input }) => {
    const results = JSON.parse(input).jobs.map(({ id }) => { asked.push(id); const list = answers[id], one = list.length > 1 ? list.shift() : list[0]; return { id, code: one.failed === false ? 0 : 124, wallSeconds: one.wall ?? 9, summary: answer(one) }; });
    return { code: 0, err: "", out: JSON.stringify({ results }) };
  };
  return { ctx, asked, play: (ids) => runJobs(ctx, { path: "engine" }, ids.map((id) => job(ctx.project, { id, what: "visit", seconds: 82 })), { limit: 12 }) };
};
const rowsOf = (results, seconds = 70) => { const stories = results.map((one, i) => ({ ...storyOf(one, { who: "Player", seconds }), seed: i })); return [...errorRows("/", results, "newcomer"), ...visitRows(stories, { seconds })]; };

test("a run that was cut off holds no fault, whatever script was at work", () => {
  const found = read(answer({ until: 60 }));
  assert.deepEqual(found.errors, []);
  assert.equal(found.stopped.length, 2);
});

test("a busy computer: visits that came far enough count, and the report says how far", async (t) => {
  const { play, asked } = engineOf(t, { a: [{ until: 58 }], b: [{ until: 61, trace: "ServerScriptService.Kit.Log:9\n" }], c: [{ until: 66, failed: false }] });
  const rows = rowsOf(await play(["a", "b", "c"]));
  assert.deepEqual(rows.filter((row) => row.state === "bad" && /timeout|wall-clock|stands still/.test(row.say)), []);
  assert.match(rows.find((row) => row.name === "visits cut short").say, /^2 of the visits ended after 57 of 70 seconds, because the computer was busy\. .*not proven/);
  assert.equal(rows.find((row) => row.name === "visits cut short").state, "skipped");
  assert.deepEqual(asked, ["a", "b", "c"], "nothing is played twice for it");
});

test("a very busy computer: nobody came far, so one gets a second chance alone", async (t) => {
  const { play, asked } = engineOf(t, { a: [{ until: 20 }], b: [{ until: 12, trace: "ServerScriptService.Kit.Log:9\n" }, { until: ENOUGH + 20, failed: false }], c: [{ until: 22, trace: "ServerScriptService.Kit.Log:30\n" }] });
  const results = await play(["a", "b", "c"]), rows = rowsOf(results);
  assert.deepEqual(asked, ["a", "b", "c", "b"]);
  assert.ok(rows.some((row) => row.name === "first movement" && row.state === "ok"), "the one visit counts");
  assert.match(rows.find((row) => row.name === "visits").say, /2 of 3 visits were not ready in time/);
  assert.deepEqual(rows.filter((row) => /stands still/.test(row.say)), []);
});

test("nothing was ready: everything is skipped with the reason, nothing is bad", async (t) => {
  const { play } = engineOf(t, { a: [{ until: 20 }, { until: 23, frames: 700 }] });
  const [result] = await play(["a"]);
  for (const rows of [rowsOf([result]), startRows("/", result, [])]) { assert.ok(rows.length > 0); for (const row of rows) { assert.equal(row.state, "skipped", row.say); assert.match(row.say, /computer was too busy/); } }
});

test("a queue: whoever comes later leaves nobody without time, and the whole ends in time", async (t) => {
  const ctx = makeContext({ folder: smallGame(makeFolder(t)), quiet: true }), caps = [], open = new Set();
  let most = 0;
  ctx.run = async (_, __, { input }) => {
    const [{ id, args }] = JSON.parse(input).jobs;
    caps.push(Number(args[args.indexOf("--max-wall-seconds") + 1]));
    open.add(id); most = Math.max(most, open.size);
    await new Promise((done) => setTimeout(done, 30));
    open.delete(id);
    return { code: 0, err: "", out: JSON.stringify({ results: [{ id, code: 0, wallSeconds: 0.1, summary: answer({ until: 66, failed: false }) }] }) };
  };
  const jobs = ["a", "b", "c", "d"].map((id) => job(ctx.project, { id, what: "visit", seconds: 82 }));
  await runJobs(ctx, { path: "engine" }, jobs, { limit: 11, side: 2, queue: true });
  assert.equal(most, 2, "two lanes");
  assert.deepEqual(caps.slice(0, 2).map((cap) => cap <= 6 && cap >= 4), [true, true], `the first two leave room for the others: ${caps}`);
  assert.ok(caps.slice(2).every((cap) => cap >= 7), `the last two may use what is left: ${caps}`);
});

test("the same picture and the same line twice: that is a loop", async (t) => {
  const { play } = engineOf(t, { a: [{ until: 6, frames: 174 }] });
  const [result] = await play(["a"]);
  assert.equal(result.late, false);
  assert.match(errorRows("/", [result])[0].say, /never lets go, and the whole game stands still/);
});

test("with the real engine: a loop is found with its line", async (t) => {
  const file = "src/ServerScriptService/Services/Shop.luau", folder = makeFolder(t);
  smallGame(folder, { change: (files) => { files[file] = files[file].replace("function Shop.start()\n", "function Shop.start()\n\ttask.delay(3, function()\n\t\tlocal n = 0\n\t\twhile true do\n\t\t\tn += 1\n\t\tend\n\tend)\n"); } });
  const ctx = makeContext({ folder, quiet: true }), engine = findEngine(ctx);
  if (!engine) return t.skip("r-engine is not here");
  const one = job(ctx.project, { id: "loop", what: "start", seconds: 8, timeLimit: 5 }), [result] = await runJobs(ctx, engine, [one], { limit: 12 });
  if (result.late) return t.skip("the computer was too busy");
  const [row] = errorRows(folder, [result]);
  assert.equal(row.file, file);
  assert.match(row.say, /never lets go/);
  assert.ok(row.line >= 11 && row.line <= 14, String(row.line));
  return undefined;
});
