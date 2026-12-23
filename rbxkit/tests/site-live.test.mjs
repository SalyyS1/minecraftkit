// The live parts of the site without a browser: do the programs join and parse, does the island fit to what the page says, can one walk it?
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { Script } from "node:vm";
import { gunzipSync } from "node:zlib";
import { Bodies } from "../scripts/lib/look/bodies.mjs";
import { packMesh } from "../scripts/lib/look/meshes.mjs";
import { joinModules } from "../scripts/lib/look/page.mjs";
import { readTerrain } from "../scripts/lib/look/terrain.mjs";
import { Player } from "../scripts/lib/look/walk/player.mjs";
import { ownForms } from "../site/worlds/shapes.mjs";

const SITE = join(dirname(fileURLToPath(import.meta.url)), "..", "site"), ready = (...path) => readFileSync(join(SITE, "ready", ...path));
const island = JSON.parse(gunzipSync(ready("worlds", "island.world")).toString("utf8")), land = readTerrain(new Uint8Array(gunzipSync(ready("worlds", "island.land"))));

test("every program of the site can be joined and read", async () => {
  for (const name of ["home", "site", "world-page", "effects-page", "play-page", "shoot"]) { const code = await joinModules(join(SITE, "live", `${name}.mjs`)); assert.doesNotThrow(() => new Script(code, { filename: name }), name); }
});

test("what the sentences bring in is there, once and complete", () => {
  const facts = JSON.parse(ready("worlds", "island.json").toString("utf8"));
  for (const name of ["lighthouse", "noodles", "lanterns", "windmill", "cabin", "tree", "gumball", "shuttle", "knight"]) assert.equal(island.info.moving[name]?.length, facts.groups[name].parts, name);
  assert.equal(island.info.marks.coins.length, 10); assert.equal(facts.coins, 10);
});

test("a visitor can walk from the start along the dock and takes a coin", () => {
  const player = new Player({ bodies: new Bodies(island.scene.parts, land), land, start: island.info.start, settings: island.scene.settings, marks: island.info.marks }), seen = [];
  for (let i = 0; i < 260; i++) {
    const d = [5 - player.p[0], 21 - player.p[2]], l = Math.hypot(...d); if (l < 1) break;
    seen.push(...player.step(1 / 30, { x: d[0] / l, z: d[1] / l, any: true, side: 0, jump: false }).map((e) => e.kind));
  }
  assert.ok(player.p[2] < 40, `stands at ${player.p}`); assert.ok(player.p[1] > 3, "fell into the sea"); assert.ok(seen.includes("coin"), "no coin on the way");
});

test("the walk of the newcomer lies on the island and runs forward in time", () => {
  const visit = JSON.parse(ready("visit.json").toString("utf8")); assert.ok(visit.steps.length > 20);
  visit.steps.forEach((s, i) => { assert.ok(i === 0 || s.time >= visit.steps[i - 1].time); assert.ok(Math.abs(s.at[0]) < 160 && Math.abs(s.at[2]) < 160 && s.at[1] > -4 && s.at[1] < 60, JSON.stringify(s)); });
});

test("every form of the world kit has a shape of our own with exactly its size", () => {
  const { forms } = JSON.parse(readFileSync(join(SITE, "..", "world", "meshes.json"), "utf8")), own = ownForms(forms, packMesh);
  for (const [kind, form] of Object.entries(forms)) {
    assert.equal(own.forms[kind].shapes.length, form.shapes.length, kind);
    form.shapes.forEach(([, size], i) => { const bytes = own.files.get(own.forms[kind].shapes[i][0]), view = new DataView(bytes.buffer, bytes.byteOffset); for (let k = 0; k < 3; k++) assert.ok(Math.abs(view.getFloat32(28 + k * 4, true) - view.getFloat32(16 + k * 4, true) - size[k]) < 0.01, `${kind} ${i + 1}`); });
  }
});
