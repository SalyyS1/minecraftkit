// The six finished places of the world kit: made by the real program, fast, with nothing left to repair, each with its own look.
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { spawn } from "node:child_process";
import { describe, test } from "node:test";
import { fileURLToPath } from "node:url";
import { makeContext } from "../scripts/lib/core/context.mjs";

const KIT = resolve(dirname(fileURLToPath(import.meta.url)), ".."), lune = makeContext({ folder: KIT, quiet: true }).tools.find("lune");
const run = (args) => new Promise((done) => {
  const child = spawn(lune, args, { cwd: KIT, windowsHide: true });
  let text = "";
  child.stdout.on("data", (more) => (text += more)), child.stderr.on("data", (more) => (text += more));
  child.on("close", (code) => done({ code, text }));
});

describe("demo places", { concurrency: 3 }, () => {
  for (const style of ["sunny", "island", "hearth", "lantern", "neon", "orbit"]) {
    test(style, { skip: lune ? false : "Lune is not here" }, async (t) => {
      const out = mkdtempSync(join(tmpdir(), "rbxkit-demo-"));
      t.after(() => rmSync(out, { recursive: true, force: true, maxRetries: 10 }));
      const end = await run(["run", `world/demos/${style}`, out]);
      assert.equal(end.code, 0, end.text);
      const report = JSON.parse(readFileSync(join(out, "world-check.json"), "utf8")), light = JSON.parse(readFileSync(join(out, "light.json"), "utf8"));
      assert.deepEqual(report.rows.filter((row) => row.state === "bad").map((row) => row.say), []);
      assert.ok(report.parts > 1000 && report.parts < 7000, `${report.parts} parts`);
      assert.equal(report.style, style);
      assert.ok(light.mood && light.Lighting.$properties.TimeOfDay);
      assert.ok(statSync(join(out, "World.rbxm")).size > 20_000);
    });
  }
});
