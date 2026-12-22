import assert from "node:assert/strict";
import { test } from "node:test";
import { readRssMb, startRamGuard, summarizePoolResults } from "../pool-runner.mjs";

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const fakeBots = (n) => {
  const killed = [];
  return { killed, bots: new Set(Array.from({ length: n }, (_, i) => ({ pid: i + 1, kill: () => killed.push(i + 1) }))) };
};

test("the guard stops every bot once when they pass the limit together", async () => {
  const { killed, bots } = fakeBots(3);
  const guard = startRamGuard(bots, 256, { intervalMs: 5, read: (pids) => pids.length * 100 });
  await wait(40);
  guard.stop();
  assert.equal(guard.tripped, true);
  assert.equal(guard.peak_mb, 300);
  assert.deepEqual(killed, [1, 2, 3]);
});

test("the guard leaves bots alone below the limit and when memory is unknown", async () => {
  for (const read of [() => 200, () => null]) {
    const { killed, bots } = fakeBots(2);
    const guard = startRamGuard(bots, 256, { intervalMs: 5, read });
    await wait(30);
    guard.stop();
    assert.equal(guard.tripped, false);
    assert.deepEqual(killed, []);
  }
});

test("memory of a real process can be read", { skip: process.platform === "win32" }, () => {
  assert.ok(readRssMb([process.pid]) > 10);
});

test("no memory report means no savings claim", () => {
  assert.equal(summarizePoolResults([{ code: 0, duration_ms: 5, rss_mb: null }]).ram_saved_vs_desktop_pct, null);
});
