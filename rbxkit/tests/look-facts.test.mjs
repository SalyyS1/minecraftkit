// What rbx look says about a picture: each test plants one fault and asks whether it is found, and whether a good place stays quiet.
import assert from "node:assert/strict";
import { test } from "node:test";
import { facts } from "../scripts/lib/look/facts.mjs";
import { beforeAfter, contactSheet, nameMap, saveSheet } from "../scripts/lib/look/sheet.mjs";
import { Plan } from "../scripts/lib/look/views.mjs";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { FLAT, ground, NOON, part, scene, take, turned } from "./look-lib.mjs";

const AIR = { ...NOON, atmosphere: { density: 0.35, offset: 0, color: [0.8, 0.9, 1], decay: [0.5, 0.6, 0.7], glare: 0, haze: 1 } };
const spawn = (more = {}) => part({ n: "Start", path: "World/Marks/Start", cls: "SpawnLocation", s: [10, 1, 10], at: [0, -0.4, 60], t: 1, collide: false, sh: false, tags: ["Spawn"], ...more });
// A small good place: meadow with a way, a tower at its end, a shop beside it, a coin; hills all around.
function goodPlace(change = {}) {
  const tower = [part({ n: "Wall", path: "World/Buildings/Lighthouse/Wall", s: [14, 50, 14], at: [0, 25, -40], rgb: [0.95, 0.9, 0.82], g: 1 }), part({ n: "Top", path: "World/Buildings/Lighthouse/Top", s: [18, 8, 18], at: [0, 53, -40], rgb: [0.85, 0.2, 0.15], g: 1 }), part({ n: "Door", path: "World/Buildings/Lighthouse/Door", s: [5, 8, 1], at: [0, 4, -32.8], rgb: [0.45, 0.25, 0.12], g: 1 })];
  const hills = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11].map((i) => { const a = (i / 12) * Math.PI * 2; return part({ n: "Hill", path: "World/Ground/Hill", k: "ball", s: [150, 150, 150], at: [Math.cos(a) * 170, -30, Math.sin(a) * 170], rgb: [0.32, 0.46, 0.25], m: "Grass" }); });
  const parts = [ground({ s: [change.wide ?? 400, 1, change.wide ?? 400], rgb: [0.36, 0.52, 0.26], m: "Grass" }), part({ n: "Path", path: "World/Paths/Path", s: [12, 0.2, 100], at: [0, 0.05, 12], rgb: [0.72, 0.58, 0.4], m: "Ground" }), ...(change.noTower ? [] : tower), ...(change.noHills ? [] : hills), part({ n: "Counter", path: "World/Buildings/Stall/Counter", s: [8, 5, 4], at: [16, 2.5, 14], rgb: [0.6, 0.35, 0.2], g: 2 }), part({ n: "Roof", path: "World/Buildings/Stall/Roof", s: [10, 1, 7], at: [16, 9, 14], rgb: [0.85, 0.3, 0.2], g: 2 }), part({ n: "Coin", path: "World/Marks/Coin", k: "cylinder", s: [0.5, 3, 3], at: [-3, 3, 36], turn: 60, rgb: [1, 0.8, 0.2], tags: ["Coin"], attr: { Value: 1 } }), spawn(change.spawn)].filter((p) => !(change.noPath && p.n === "Path") && !(change.noGoals && ["Coin", "Counter", "Roof"].includes(p.n)));
  const groups = [...(change.noTower ? [] : [{ id: 1, n: "Lighthouse", path: "World/Buildings/Lighthouse", cls: "Model", tags: change.noTag ? undefined : ["Landmark"], attr: {}, parts: 3, lo: [-9, 0, -49], hi: [9, 57, -31], c: [0, 25, -40, ...FLAT] }]), ...(change.noGoals ? [] : [{ id: 2, n: "Stall", path: "World/Buildings/Stall", cls: "Model", tags: ["Shop"], attr: { Name: "Apple Stall" }, parts: 3, lo: [11, 0, 10], hi: [21, 9.5, 18], c: [16, 2.5, 14, ...FLAT] }])];
  return scene([...parts, ...(change.more ?? [])], { groups, lighting: change.lighting ?? AIR });
}
const judge = async (content, view = null, id = "first") => { const plan = new Plan(content), { picture } = await take(content, view ?? plan.first(), { w: 240, h: 135 }); return { ...facts(content, picture, { plan, id }), plan, picture }; }, states = (f) => Object.fromEntries(f.rows.map((r) => [r.name, r.state]));

test("a good first view gets no complaint", async () => {
  const f = await judge(goodPlace()), n = f.numbers, s = states(f); assert.deepEqual(f.rows.filter((r) => r.state !== "ok").map((r) => r.say), []); assert.equal(s.landmark, "ok"); assert.equal(s.path, "ok");
  assert.equal(n.landmark.name, "Lighthouse"); assert.ok(n.landmark.share > 0.02 && n.landmark.times > 3, `${n.landmark.share} ${n.landmark.times}`); assert.match(f.rows.find((r) => r.name === "path").say, /leads to the landmark/); assert.deepEqual(n.goals.map((g) => g.tag).sort(), ["Coin", "Shop"]); assert.match(f.say.join(" "), /Apple Stall/); assert.ok(n.edge < 0.02);
});
test("no landmark, a hidden one, one in the colours of its surroundings", async () => {
  const none = states(await judge(goodPlace({ noTower: true, noGoals: true }))); assert.equal(none["no-landmark"], "look");
  const behind = states(await judge(goodPlace({ spawn: { turn: 180 } }))); assert.equal(behind["landmark-hidden"], "bad", "the spawn looks the other way");
  const wall = states(await judge(goodPlace({ more: [part({ n: "Fence", path: "World/Props/Fence", s: [120, 40, 2], at: [0, 20, 30], rgb: [0.5, 0.4, 0.3] })] }))); assert.equal(wall["landmark-hidden"], "bad", "a wall stands before it");
});
test("no way, no goal, an open edge", async () => {
  assert.equal(states(await judge(goodPlace({ noPath: true })))["no-path"], "look"); assert.equal(states(await judge(goodPlace({ noGoals: true })))["no-goal"], "look");
  const open = await judge(goodPlace({ noHills: true, noTower: true, wide: 220 })); assert.equal(states(open)["open-edge"], "bad"); assert.ok(open.numbers.edge > 0.5);
});
test("black, white, grey, glowing and far too colourful pictures", async () => {
  const night = { ...NOON, time: 0, brightness: 0, ambient: [0, 0, 0], outdoor: [0, 0, 0], sky: { stars: 0, sun: 11, moon: 11, bodies: false } }, dark = states(await judge(goodPlace({ lighting: night }))); assert.equal(dark["black-holes"], "bad");
  const white = states(await judge(goodPlace({ lighting: { ...NOON, exposure: 6 } }))); assert.equal(white["burnt-white"], "bad");
  const pale = scene([ground(), spawn(), part({ s: [30, 20, 4], at: [0, 10, 20] })], { lighting: { ...NOON, colors: [{ brightness: 0, contrast: 0, saturation: -0.95, tint: [1, 1, 1] }] } }); assert.equal(states(await judge(pale)).grey, "look");
  const neon = scene([ground(), spawn(), part({ s: [40, 20, 2], at: [0, 10, 20], m: "Neon", rgb: [0.1, 0.9, 1] })]); assert.equal(states(await judge(neon))["too-much-glow"], "look");
  const wild = scene([ground(), spawn(), ...[[1, 0.1, 0.1], [1, 0.55, 0.05], [0.95, 0.95, 0.1], [0.35, 0.9, 0.1], [0.1, 0.85, 0.6], [0.1, 0.4, 1], [0.6, 0.15, 1], [1, 0.1, 0.6]].map((rgb, i) => part({ s: [9, 40, 2], at: [-31.5 + i * 9, 20, 34], rgb }))]), f = await judge(wild); assert.equal(states(f)["too-many-colours"], "look", `${f.numbers.hues} families`);
});
test("things far away without any haze are named", async () => { const clear = goodPlace({ lighting: NOON, more: [part({ n: "Mountain", path: "World/Ground/Mountain", s: [300, 260, 20], at: [0, 100, -420], rgb: [0.5, 0.45, 0.4] })], noTower: true }), f = await judge(clear); assert.equal(states(f)["no-depth"], "look"); assert.ok(f.numbers.haze < 0.01 && f.numbers.farthest > 220); });

test("cameras: marks in their order, the start, the map with the start below", async () => {
  const mark = (order, x) => part({ n: "View", path: "World/Marks/View", s: [1, 1, 1], at: [x, 10, 50], t: 1, collide: false, tags: ["View"], attr: { Order: order, Text: `View number ${order}` } }), content = goodPlace({ more: [mark(2, 20), mark(1, -20)] }), plan = new Plan(content), list = plan.marks(); assert.deepEqual(list.map((v) => v.id), ["view-1", "view-2"]); assert.deepEqual(list[0].eye, [-20, 10, 50]); assert.ok(list[0].look[2] < 50, "a mark looks along its front (-z)");
  const first = plan.first(); assert.ok(first.eye[2] > 70 && first.eye[1] > 6 && first.eye[1] < 9, `the camera stands behind the player: ${first.eye}`); const turnedStart = new Plan(goodPlace({ spawn: { turn: 90 } })).first(); assert.ok(turnedStart.eye[0] > 10, `turned to -x the camera stands at +x: ${turnedStart.eye}`);
  const { picture } = await take(content, plan.map(320, 180), { w: 320, h: 180 }), map = plan.map(320, 180); const project = (p) => { const c = picture.cam, v = p.map((q, k) => q - c.eye[k]), z = v[0] * c.f[0] + v[1] * c.f[1] + v[2] * c.f[2]; return [(c.mx + ((v[0] * c.r[0] + v[1] * c.r[1] + v[2] * c.r[2]) / z) * c.k) / 320, (c.my - ((v[0] * c.u[0] + v[1] * c.u[1] + v[2] * c.u[2]) / z) * c.k) / 180]; };
  const start = project([0, 0, 60]), tower = project([0, 50, -40]); for (const [x, y] of [start, tower]) assert.ok(x > 0 && x < 1 && y > 0 && y < 1); assert.ok(start[1] > tower[1] + 0.2, "the start lies lower than the landmark"); assert.deepEqual(map.labels.filter((l) => l.say).map((l) => l.say).sort(), ["Apple Stall", "Lighthouse", "START"]); const before = picture.rgb.slice(); nameMap(picture, map.labels); assert.notEqual(Buffer.compare(Buffer.from(before), Buffer.from(picture.rgb)), 0, "names are written on it");
  const close = new Plan(goodPlace({ more: [part({ s: [30, 30, 1], at: [0, 15, 65] })] })).first(); assert.ok(close.blocked && close.eye[2] < 65, "a wall behind the player keeps the camera in front of it"); void turned;
});

test("the sheet stays small enough to be read, before and after tell what has changed", async () => {
  const noise = (seed) => { const rgb = new Uint8Array(960 * 540 * 3); let s = seed; for (let i = 0; i < rgb.length; i++) { s = (s * 1103515245 + 12345) & 0x7fffffff; rgb[i] = 90 + (s >> 16) % 90; } return { w: 960, h: 540, rgb }; }, one = noise(5), folder = mkdtempSync(join(tmpdir(), "rbxkit look "));
  try {
    for (const count of [1, 2, 5, 9]) { const sheet = contactSheet(Array.from({ length: count }, (_, i) => ({ picture: one, title: `view-${i + 1}`, words: "A long sentence that must not run out of its place on the sheet, however long it may be" }))), bytes = saveSheet(join(folder, "sheet.jpg"), sheet); assert.ok(Math.max(sheet.w, sheet.h) <= 1400, `${count} pictures: ${sheet.w} x ${sheet.h}`); assert.ok(bytes <= 200_000 || count === 0, `${count} pictures: ${bytes} bytes`); assert.equal(readFileSync(join(folder, "sheet.jpg")).length, bytes); }
  } finally { rmSync(folder, { recursive: true, force: true, maxRetries: 10 }); }
  const same = beforeAfter(one, one); assert.equal(same.changed, 0); const other = { ...one, rgb: one.rgb.slice() }; other.rgb.fill(255, 0, 960 * 3 * 135); const half = beforeAfter(one, other); assert.ok(Math.abs(half.changed - 0.25) < 0.01, `a quarter has changed: ${half.changed}`);
});
