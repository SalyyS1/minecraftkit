// rbx play without the test engine: the clean game passes, and every fault that lies on the server is found by the stand-ins of Lune.
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
import { cpus } from "node:os";
import { test } from "node:test";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { playWithout } from "../scripts/lib/play/without.mjs";
import { PLANTED, missing, plantAll } from "./play-planted.mjs";

const PART = { start: "start", forge: "forger", again: "returner" };
const words = (rows) => rows.map((row) => `${row.state} ${row.name}: ${row.say}`).join("\n");

test("without the test engine", async (t) => {
  const own = makeContext({ folder: process.cwd(), quiet: true });
  if (!own.tools.find("lune") || !own.tools.find("rojo")) return t.skip("Lune or Rojo is not here");
  const list = PLANTED.filter((one) => one.lune), folders = plantAll(t, [{ id: "clean", plant: () => {} }, ...list]);
  // the parts stand in the made place, so every copy is put together first
  const jobs = [{ id: "clean", only: null }, ...list.map((one) => ({ id: one.id, only: [PART[one.runs]], one }))], done = new Map();
  await Promise.all(Array.from({ length: Math.max(2, Math.min(6, cpus().length - 2)) }, async () => {
    for (let job = jobs.shift(); job; job = jobs.shift()) {
      const ctx = makeContext({ folder: folders.get(job.id), quiet: true });
      mkdirSync(ctx.project.path("out"), { recursive: true });
      const made = await ctx.run(ctx.tools.find("rojo"), ["build", ctx.project.path("default.project.json"), "-o", ctx.project.place], { cwd: ctx.project.root });
      assert.equal(made.code, 0, made.err);
      done.set(job.id, (await playWithout(ctx, { only: job.only })).rows);
    }
  }));
  await t.test("the clean game passes", () => {
    const rows = done.get("clean");
    assert.deepEqual(rows.filter((row) => row.state === "bad"), []);
    for (const group of ["start", "forger", "returner"]) assert.ok(rows.some((row) => row.group === group && row.state === "ok"), `${group} was not tried:\n${words(rows)}`);
    assert.ok(rows.some((row) => row.state === "skipped" && /test engine/.test(row.say)), "it must say what was not played");
  });
  for (const one of list) await t.test(`finds: ${one.id}`, () => {
    const rows = done.get(one.id);
    assert.deepEqual(missing(rows, one.finds), [], words(rows));
    if (one.file) assert.ok(rows.some((row) => row.file === one.file && row.line > 0), `the place is not named:\n${JSON.stringify(rows, null, 1)}`);
  });
});
