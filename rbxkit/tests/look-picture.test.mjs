// The renderer: things stand where they should, have their colours, throw shadows, let light through. No graphics card, small pictures.
import assert from "node:assert/strict";
import { test } from "node:test";
import { jpeg, png, readPicture, readPng } from "../scripts/lib/look/files.mjs";
import { lightOf, sunDirection, withMood } from "../scripts/lib/look/light.mjs";
import { MATERIALS, materialFacts, paintMaterial } from "../scripts/lib/look/materials.mjs";
import { gatherMeshes, meshKey, openMesh, packMesh, readyMesh } from "../scripts/lib/look/meshes.mjs";
import { bright, colourAt, ground, kindAt, NOON, part, scene, take, terrainBytes } from "./look-lib.mjs";

const front = { eye: [0, 2, 20], look: [0, 2, 0], fov: 60 };

test("a block covers exactly the points its size and distance give", async () => {
  const { picture: p } = await take(scene([part({ s: [6, 4, 2], rgb: [0.9, 0.1, 0.1], at: [2, 2, 0] })]), front, { w: 320, h: 180 }), k = 90 / Math.tan(Math.PI / 6), z = 19;
  let x0 = 320, x1 = 0, y0 = 180, y1 = 0; p.main.forEach((id, i) => { if (p.thing(id).kind !== "part") return; const x = i % 320, y = (i - x) / 320; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); });
  const want = [160 + (-1 / z) * k, 160 + (5 / z) * k, 90 - (2 / z) * k, 90 + (2 / z) * k];
  for (const [i, v] of [x0, x1 + 1, y0, y1 + 1].entries()) assert.ok(Math.abs(v - want[i]) <= 1.6, `edge ${i}: ${v}, wanted ${want[i].toFixed(1)}`);
  const [r, g, b] = colourAt(p, 0.6, 0.5); assert.ok(r > 2.2 * g && r > 2.2 * b, `red is red: ${[r, g, b]}`); assert.equal(kindAt(p, 0.05, 0.1).kind, "sky"); assert.equal(kindAt(p, 0.6, 0.5).face, 4, "one looks at its back side (+z)");
});

test("right is right: turned parts, wedges and balls show the side they should", async () => {
  const { picture: p } = await take(scene([part({ k: "wedge", s: [4, 4, 8], at: [-6, 2, 0], turn: 90 }), part({ k: "ball", s: [4, 4, 4], at: [6, 2, 0] })]), front, { w: 320, h: 180 });
  const high = (x) => { let n = 0; for (let y = 0; y < 180; y++) if (p.thing(p.main[y * 320 + x]).kind === "part") n++; return n; }, at = (x) => Math.round(160 + (x / 20) * 155.9);
  assert.ok(high(at(-3)) > high(at(-9)) * 2, `turned by 90 degrees the high end looks to the right (+x): ${high(at(-9))} and ${high(at(-3))}`); assert.ok(high(at(6)) > 26 && high(at(4.2)) < high(at(6)) * 0.6, "a ball is round");
});

test("light and shadow: the lit side is brighter, a roof darkens, night is darker, a lamp helps", async () => {
  const roof = part({ s: [16, 1, 16], at: [0, 9, 0] }), view = { eye: [0, 14, 34], look: [0, 0, 0], fov: 60 }, day = (await take(scene([ground(), roof]), view)).picture, under = bright(colourAt(day, 0.5, 0.53)), open = bright(colourAt(day, 0.12, 0.7));
  assert.ok(under < open * 0.8, `under the roof ${under}, beside it ${open}`);
  const dark = { ...NOON, time: 0, ambient: [0.05, 0.05, 0.05], outdoor: [0.08, 0.08, 0.1] }, night = (await take(scene([ground(), roof], { lighting: dark }), view)).picture, lamp = { k: "PointLight", part: 1, p: [0, 6, 0], rgb: [1, 0.8, 0.5], b: 3, r: 24, shadows: false }, lit = (await take(scene([ground(), roof], { lighting: dark, lights: [lamp] }), view)).picture;
  const a = bright(colourAt(night, 0.5, 0.53)), b = colourAt(lit, 0.5, 0.53); assert.ok(a < 0.2, `night ${a}`); assert.ok(bright(b) > a + 0.2 && b[0] > b[2] * 1.2, `a warm lamp: ${b}`);
});

test("a lamp in a closed box does not shine through its walls", async () => {
  const walls = [[-4, 3, 0, 1, 6, 9], [4, 3, 0, 1, 6, 9], [0, 3, -4, 9, 6, 1], [0, 3, 4, 9, 6, 1], [0, 6.5, 0, 9, 1, 9]].map(([x, y, z, a, b, c]) => part({ at: [x, y, z], s: [a, b, c] })), dark = { ...NOON, time: 0, ambient: [0.03, 0.03, 0.03], outdoor: [0.03, 0.03, 0.03] }, make = (shadows) => scene([ground(), ...walls], { lighting: dark, lights: [{ k: "PointLight", part: 0, p: [0, 3, 0], rgb: [1, 1, 1], b: 4, r: 30, shadows }] });
  const view = { eye: [0, 16, 30], look: [0, 0, 6], fov: 60 }, closed = bright(colourAt((await take(make(true), view, { quality: "normal" })).picture, 0.5, 0.75)), leaks = bright(colourAt((await take(make(false), view, { quality: "normal" })).picture, 0.5, 0.75)); assert.ok(leaks > closed + 0.12, `with shadows ${closed}, without ${leaks}`);
});

test("glass shows what stands behind it, neon glows", async () => {
  const back = part({ s: [20, 20, 1], at: [0, 4, -8], rgb: [0.1, 0.8, 0.1] }), pane = part({ s: [6, 6, 0.4], at: [0, 2, 0], rgb: [0.9, 0.9, 1], m: "Glass", t: 0.8 }), tube = part({ s: [1, 6, 1], at: [7, 2, 0], rgb: [1, 0.3, 0.2], m: "Neon" }), { picture: p } = await take(scene([back, pane, tube]), front), through = colourAt(p, 0.5, 0.5), plain = colourAt(p, 0.2, 0.3), glow = colourAt(p, 0.5 + (7 / 20) * 0.487, 0.5, 1);
  assert.ok(through[1] > through[0] * 1.15, `green through the glass: ${through}`); assert.ok(Math.abs(through[1] - plain[1]) < 90); assert.ok(glow[0] > 240 && glow[1] < 200, `neon ${glow}`);
});

test("a sign can be read the right way round", async () => {
  const board = part({ s: [8, 4, 0.4], at: [0, 2, 0], rgb: [0.05, 0.05, 0.05] }), text = { k: "surface", path: "x", part: board.id, face: "Back", p: [0, 2, 0.2], u: [1, 0, 0], v: [0, 1, 0], size: [8, 4], px: [400, 200], top: false, glow: 1, say: "L", items: [{ k: "text", x: 0, y: 0, w: 200, h: 200, say: "L", rgb: [1, 1, 1], t: 0, font: "Arial", bold: true, px: 180, ax: "Center", ay: "Center", wrap: false }] };
  const { picture: p } = await take(scene([board], { text: [text] }), { ...front, eye: [0, 2, 10] }, { w: 320, h: 180 }), count = (x0, x1, y0, y1) => { let n = 0; for (let y = Math.round(y0 * 180); y < y1 * 180; y++) for (let x = Math.round(x0 * 320); x < x1 * 320; x++) if (kindAt(p, (x + 0.01) / 320, (y + 0.01) / 180).kind === "part" && p.rgb[(y * 320 + x) * 3] > 150) n++; return n; };
  const left = count(0.3, 0.4, 0.3, 0.7), foot = count(0.38, 0.5, 0.5, 0.7), head = count(0.38, 0.5, 0.3, 0.5), right = count(0.5, 0.72, 0.3, 0.7); assert.ok(left > 200, `the stem of the L: ${left}`); assert.ok(foot > 40 && foot > head * 3, `its foot lies below: ${foot} and ${head}`); assert.equal(right, 0, "nothing on the other half");
});

test("terrain, water and grass", async () => {
  const bytes = terrainBytes((x) => [x < 0 ? 12 : -20, "Grass"], { water: 4 }), content = scene([], { voxels: bytes, terrain: { file: "voxels.bin", colors: { Grass: [0.4, 0.6, 0.25] }, water: { rgb: [0.1, 0.45, 0.6], t: 0.3, reflect: 0.6, wave: 0.15, speed: 10 }, grass: false, grassLength: 0.7 } }), { picture: p } = await take(content, { eye: [0, 40, 60], look: [0, 4, 0], fov: 60 });
  assert.equal(kindAt(p, 0.2, 0.7).kind, "ground"); assert.equal(kindAt(p, 0.8, 0.7).kind, "water"); const land = colourAt(p, 0.2, 0.7), sea = colourAt(p, 0.8, 0.7); assert.ok(land[1] > land[2] * 1.2, `green ${land}`); assert.ok(sea[2] > sea[0] * 1.3, `blue ${sea}`);
});

test("the same picture with one thread and with three", async () => {
  const content = () => scene([ground(), part({ s: [4, 8, 4], at: [0, 4, 0], rgb: [0.7, 0.4, 0.2], m: "WoodPlanks" }), part({ k: "ball", s: [5, 5, 5], at: [6, 3, 2], m: "Marble" })]), view = { eye: [10, 10, 20], look: [0, 3, 0], fov: 60, figure: { p: [-5, 0, 3], turn: 0.4 } }, one = (await take(content(), view, { threads: 1 })).picture, three = (await take(content(), view, { threads: 3 })).picture; assert.deepEqual(Buffer.compare(Buffer.from(one.rgb), Buffer.from(three.rgb)), 0); assert.ok([...one.main].some((id) => one.thing(id).kind === "figure"));
});

test("a shape from a file: its picture lies on it the right way, corners carry colours, a missing file is named", async () => {
  const quad = { place: [-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], index: [0, 1, 2, 0, 2, 3], uv: [0, 1, 1, 1, 1, 0, 0, 0] }, file = packMesh(quad), rgb = new Uint8Array(8 * 8 * 3); for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) rgb.set(y < 4 ? (x < 4 ? [250, 20, 20] : [20, 250, 20]) : [20, 20, 250], (y * 8 + x) * 3);
  const box = part({ k: "mesh", s: [10, 10, 0.01], at: [0, 2, 0], mesh: "rbxassetid://77", tex: "rbxassetid://78", rgb: [1, 1, 1] }), lost = part({ k: "mesh", s: [2, 2, 2], at: [40, 0, 0], mesh: "rbxassetid://99" }), content = scene([box, lost]), found = gatherMeshes(content, (name) => (name === "77.bin" ? file : name === "78.png" ? png({ w: 8, h: 8, rgb }) : null), (bytes) => readPicture(Buffer.from(bytes)));
  assert.deepEqual(found.missing, ["99"]); content.meshes = found.meshes; const { picture: p, maker } = await take(content, front, { w: 160, h: 90 }), a = colourAt(p, 0.42, 0.36), b = colourAt(p, 0.58, 0.36), c = colourAt(p, 0.5, 0.62);
  assert.ok(a[0] > a[1] * 1.5, `red above left: ${a}`); assert.ok(b[1] > b[0] * 1.5, `green above right: ${b}`); assert.ok(c[2] > c[0] * 1.5, `blue below: ${c}`); assert.equal(kindAt(p, 0.5, 0.5).part, 0); assert.equal(maker.unknown, 1);
  const again = openMesh(file); assert.deepEqual([...again.index], quad.index); assert.deepEqual(again.hi, [1, 1, 0]); assert.equal(readyMesh(again).normal[2], 1, "flat faces look out");
  assert.equal(meshKey("rbxassetid://123"), "123"); assert.equal(meshKey("https://www.roblox.com/asset/?id=55"), ""); assert.equal(meshKey("rbxasset://meshes/crate.mesh"), "crate"); assert.throws(() => packMesh({ place: [0, 0, 0], index: [0, 1, 2] }), /corner 1/); assert.throws(() => openMesh(file.slice(0, 60)), /too early/);
});

test("every material has its pattern at every size", () => {
  for (const size of [64, 128, 256]) for (const name of MATERIALS) { const { color } = paintMaterial(name, size), mean = [0, 0, 0], { mean: want } = materialFacts(name); for (let i = 0; i < color.length; i += 4) for (let c = 0; c < 3; c++) mean[c] += color[i + c] / 128 / (size * size); for (let c = 0; c < 3; c++) assert.ok(Math.abs(mean[c] - want[c]) < 0.06 + want[c] * 0.08, `${name} at ${size}: ${mean.map((v) => v.toFixed(2))}, wanted ${want}`); }
});

test("sun and moods", () => {
  const noon = sunDirection(12, 0), evening = sunDirection(18, 0); assert.ok(noon[1] > 0.9 && Math.abs(noon[0]) < 1e-6); assert.ok(Math.abs(evening[1]) < 1e-6 && evening[0] < -0.9, "the sun goes down in the west");
  const night = lightOf({ ...NOON, time: 0 }), day = lightOf(NOON); assert.equal(night.bySun, false); assert.ok(night.sun[0] < day.sun[0] * 0.3 && night.dir[1] > 0, "the moon stands above and is weak");
  const golden = withMood(NOON, { Lighting: { ClockTime: 16.5, Brightness: 2, OutdoorAmbient: [128, 128, 128] }, Atmosphere: { Density: 0.3, Haze: 1, Color: [255, 224, 188], Decay: [1, 2, 3], Glare: 0, Offset: 0 }, Color: { Contrast: 0.2, Saturation: 0.1, Brightness: 0, TintColor: [255, 255, 255] }, Bloom: { Intensity: 0.5, Size: 20, Threshold: 1.5 } });
  assert.equal(golden.time, 16.5); assert.ok(Math.abs(golden.outdoor[0] - 0.502) < 0.001); assert.equal(golden.atmosphere.haze, 1); assert.equal(golden.colors.length, 1, "Color of moods.json is the colour correction"); assert.equal(golden.bloom.size, 20); assert.equal(golden.rays, undefined, "what a mood does not name is off");
});

test("PNG and JPEG are files other programs can read", () => {
  const w = 37, h = 21, rgb = new Uint8Array(w * h * 3); for (let i = 0; i < rgb.length; i++) rgb[i] = (i * 7 + (i >> 5) * 13) & 255; const back = readPng(png({ w, h, rgb })); assert.equal(back.w, w); assert.equal(Buffer.compare(Buffer.from(back.rgb), Buffer.from(rgb)), 0);
  const data = jpeg({ w, h, rgb }, 80); assert.deepEqual([...data.subarray(0, 4)], [0xff, 0xd8, 0xff, 0xe0]); assert.deepEqual([...data.subarray(-2)], [0xff, 0xd9]); assert.ok(jpeg({ w, h, rgb }, 30).length < data.length);
});
