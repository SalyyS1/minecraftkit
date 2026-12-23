// The stage of rbx screens calculates where things are. This test holds it against the places r-interface gave for the same
// screen (recorded in screens-layout.json; r-interface was measured against Roblox by its makers, down to parts of a pixel).
//   node tests/screens-stage.test.mjs --record       writes the places anew, needs r-interface
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { SIZES, drawAll } from "../scripts/lib/screens/draw.mjs";
import { calculate } from "../scripts/lib/screens/numbers.mjs";

const HERE = dirname(fileURLToPath(import.meta.url)), KEPT = join(HERE, "screens-layout.json"), SIZE = "tablet";
const subject = { story: join(HERE, "screens-layout.luau"), mounts: [] };
const listed = (nodes) => Object.fromEntries(nodes.filter((node) => node.shown && node.gui === "Cases").map((node) => [node.path, [node.x, node.y, node.w, node.h, ...(node.text ? [node.text.w, node.text.h] : [])].map((v) => Math.round(v * 100) / 100)]));

if (process.argv.includes("--record")) {
  const ctx = makeContext({ folder: HERE, quiet: true }), folder = process.env.RECORD_FOLDER ?? join(HERE, "../out/screens-record");
  const [shot] = await drawAll(ctx, await ctx.tools.get("r-interface"), [{ subject, screens: ["cases"], size: SIZE, folder }]);
  if (shot.fault) throw new Error(shot.fault);
  writeFileSync(KEPT, `{\n${Object.entries(listed(shot.nodes)).map(([path, place]) => ` ${JSON.stringify(path)}: ${JSON.stringify(place)}`).join(",\n")}\n}\n`);
  rmSync(`${folder}-0`, { recursive: true, force: true, maxRetries: 10 });
  console.log(`${shot.nodes.length} places written, ${SIZES[SIZE].say}`);
} else test("the stage puts everything where Roblox puts it", async (t) => {
  const ctx = makeContext({ folder: HERE, quiet: true });
  if (!ctx.tools.find("lune")) return t.skip("Lune is not here");
  const folder = mkdtempSync(join(tmpdir(), "rbxkit-stage-"));
  t.after(() => rmSync(folder, { recursive: true, force: true, maxRetries: 10 }));
  const [shot] = await calculate(ctx, subject, folder, [{ screen: "cases", size: SIZE }]);
  assert.equal(shot.fault, undefined);
  const mine = listed(shot.nodes), kept = JSON.parse(readFileSync(KEPT, "utf8")), wrong = [];
  for (const [path, place] of Object.entries(kept)) {
    const own = mine[path];
    if (!own) { wrong.push(`${path} is missing`); continue; }
    // words may be two percent off (no kerning), and so may be what stands beside them
    const far = place.map((v, i) => Math.abs(v - own[i])), room = /Case(3|9|10|11)\b/.test(path) ? Math.max(1.6, place[2] * 0.03) : 0.6;
    if (far.some((v) => v > room)) wrong.push(`${path}: ${own.join(" ")} in place of ${place.join(" ")}`);
  }
  assert.deepEqual(wrong, []);
  assert.ok(Object.keys(kept).length > 60);
});
