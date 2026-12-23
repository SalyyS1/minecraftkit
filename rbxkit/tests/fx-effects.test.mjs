// Effects without Roblox: the table keeps its limits, the checker finds planted faults, the sheet and the page show something.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";
import { checkEffect, readValues } from "../scripts/lib/fx/check.mjs";
import { View, draw } from "../scripts/lib/fx/draw.mjs";
import { atTime, bear, pieceAt, throwPieces } from "../scripts/lib/fx/fly.mjs";
import { momentsOf, palette, ready } from "../scripts/lib/fx/list.mjs";
import { bundle, page } from "../scripts/lib/fx/page.mjs";
import { cameras, drawCalls, prepare } from "../scripts/lib/fx/scene.mjs";
import { sheet } from "../scripts/lib/fx/sheet.mjs";
import { modules, writeModules } from "../scripts/lib/fx/to-luau.mjs";

const KIT = resolve(dirname(fileURLToPath(import.meta.url)), ".."), table = JSON.parse(readFileSync(join(KIT, "data", "effects.json"), "utf8")), { effects, limits } = table;
const get = (id) => structuredClone(effects.find((e) => e.id === id)), layer = (effect, name) => effect.layers.find((x) => x.name === name || x.class === name);
const dots = { id: "dots", name: "Dots", use: "test", see: "dots", kind: "small", radius: 3, time: 1, colors: { full: "#FFAA00" }, layers: [{ name: "dot", class: "ParticleEmitter", picture: "glow", Emit: 6, Lifetime: 0.6, Radius: 0.6, Speed: 6, Way: "all", Transparency: [[0, 0], [1, 1]] }] };

test("every effect keeps the rules and the limits that need no picture", () => {
  assert.ok(effects.length >= 60);
  assert.equal(new Set(effects.map((e) => e.id)).size, effects.length);
  for (const e of effects) {
    assert.deepEqual(readValues(e), [], e.id);
    assert.ok(drawCalls(e) <= limits.calls, `${e.id}: ${drawCalls(e)} draw calls`);
    assert.ok(drawCalls(e, true) >= 1 && drawCalls(e, true) <= drawCalls(e), `${e.id}: the light version`);
    assert.ok(["fight", "reward", "move", "work", "place"].includes(e.group), `${e.id}: group ${e.group}`);
    assert.ok(e.use.length > 8 && e.use.length < 140, `${e.id}: one short sentence for its use`);
  }
});

test("planted faults are found", () => {
  const plant = (id, change) => { const e = id === "dots" ? structuredClone(dots) : get(id); change(e); return checkEffect(e, limits, { pictures: false }).bad.join(" | "); };
  const wants = [
    ["dots", (e) => (e.layers[0].picture = "sparks"), /no picture "sparks"/], ["dots", (e) => (e.layers[0].Radus = 2), /the word "Radus" is unknown/], ["dots", (e) => delete e.layers[0].Emit, /nothing is born/],
    ["dots", (e) => (e.layers[0].Transparency = [[0, 0], [0.9, 1]]), /must run from 0 to 1/], ["dots", (e) => (e.layers[0].Transparency = 0), /ends with a cut/], ["dots", (e) => (e.colors.full = "orange"), /not #RRGGBB/],
    ["dots", (e) => Object.assign(e.layers[0], { Orientation: "VelocityPerpendicular", Speed: 0 }), /at speed 0 Roblox draws nothing/], ["dots", (e) => Object.assign(e.layers[0], { Orientation: "VelocityParallel", Drag: 9 }), /vanishes suddenly/],
    ["dots", (e) => (e.layers[0] = { ...e.layers[0], Emit: undefined, Rate: 300, Duration: 0.5 }), /at most 100 per second/], ["dots", (e) => (e.kind = "boom"), /kind "boom" is unknown/], ["dots", (e) => (e.layers[0].class = "Sparkles"), /class "Sparkles" is unknown/],
    ["dots", (e) => (e.layers[0].LightEmission = 3), /from 0 to 1/], ["dots", (e) => (e.kind = "status"), /needs "holds"/], ["dots", (e) => (e.layers = Array.from({ length: 9 }, (_, i) => ({ ...e.layers[0], name: `dot${i}`, Lifetime: 0.2 + i * 0.1 }))), /9 draw calls, the limit is 8/],
    ["explosion", (e) => { for (const x of e.layers) if (x.class === "Ring") x.Radius = [[0, 1], [1, 3]]; }, /the ring ends at 3/], ["danger-zone", (e) => { for (const x of e.layers) x.extra = true; }, /must stay on weak phones/],
    ["explosion", (e) => (e.layers = e.layers.filter((x) => x.class !== "ParticleEmitter" || x.Lifetime?.[1] < 0.6).filter((x) => x.class !== "Pieces" && x.class !== "Cracks")), /nothing stays/],
  ];
  const missed = wants.filter(([id, change, want]) => !want.test(plant(id, change))).map(([id, change, want]) => `${want} in ${id}: ${plant(id, change)}`);
  assert.deepEqual(missed, []);
  assert.deepEqual(checkEffect(dots, limits, { pictures: false }).bad, []);
});

test("small pictures find what numbers do not show", () => {
  const blind = structuredClone(dots); blind.layers[0].Radius = 0.01;
  assert.match(checkEffect(blind, limits).bad.join(), /hardly anything can be seen/);
  const glare = structuredClone(dots); Object.assign(glare.layers[0], { Emit: 40, Radius: 6, Brightness: 12, LightEmission: 1, Color: "#FFFFFF" });
  assert.match(checkEffect(glare, limits).bad.join(), /burnt white|changed at once/);
  const coin = checkEffect(get("coin"), limits);
  assert.deepEqual(coin.bad, []);
  assert.ok(coin.cost.particles > 3 && coin.cost.changed > 0.1);
});

test("particles fly as in Roblox", () => {
  const still = { name: "x", class: "ParticleEmitter", picture: "glow", Emit: 1, Lifetime: 9, Speed: 10, Drag: 2, Radius: 1, SpreadAngle: [0, 0] }, one = bear(still, 1)[0];
  assert.ok(Math.abs(atTime(still, one, 0.5).speed - 5) < 1e-6, "speed halves every 1 / Drag seconds");
  assert.ok(Math.abs(atTime(still, one, 8.9).at[1] - (10 / (2 * Math.LN2))) < 0.01, "and it goes 1.44 x Speed / Drag studs");
  const fall = { ...still, Drag: 0, Speed: 0, Acceleration: [0, -10, 0] };
  assert.ok(Math.abs(atTime(fall, bear(fall, 1)[0], 2).at[1] + 20) < 1e-6);
  const ball = { ...still, Emit: 300, Shape: { type: "Sphere", style: "Surface", size: [4, 4, 4] }, Speed: 1 };
  for (const p of bear(ball, 3)) { assert.ok(Math.abs(Math.hypot(...p.at) - 2) < 1e-6); assert.ok(p.at[0] * p.velocity[0] + p.at[1] * p.velocity[1] + p.at[2] * p.velocity[2] > 0, "outwards"); }
  assert.deepEqual(bear(ball, 3), bear(ball, 3), "the same seed gives the same particles");
  const chips = { Count: 8, Piece: [0.4, 0.4], Out: [5, 9], Up: [14, 20], Lifetime: [2, 2] };
  for (const p of throwPieces(chips, 2)) { assert.ok(pieceAt(chips, p, 1.5, -2).at[1] >= -2 + 0.19, "chips lie on the ground, not in it"); assert.equal(pieceAt(chips, p, 2.1, -2), null); }
});

test("one colour colours the whole effect, a radius scales it, the times stay", () => {
  const e = get("explosion"), big = ready(e, { radius: e.radius * 2, color: "#3EC6FF" }), same = ready(e), ring = (x) => x.layers.find((l) => l.class === "Ring" || l.picture === "ring");
  assert.ok(Math.abs(JSON.stringify(ring(big).Radius).length) > 0);
  const last = (v) => (typeof v === "number" ? v : v.at(-1)[1]);
  assert.ok(Math.abs(last(ring(big).Radius) - 2 * last(ring(same).Radius)) < 1e-6);
  assert.equal(big.time, same.time);
  assert.deepEqual(big.roles.full.map(Math.round), [62, 198, 255]);
  assert.ok(palette("#3EC6FF").pale.every((v, i) => v >= palette("#3EC6FF").full[i]));
});

test("a sheet shows the effect by day and by night", () => {
  const e = get("coin"), day = sheet(e, { wide: 120, high: 76 }), night = sheet(e, { wide: 120, high: 76, day: false }), again = sheet(e, { wide: 120, high: 76 });
  assert.equal(day.wide, 120 * momentsOf(e).length);
  assert.deepEqual(Buffer.compare(Buffer.from(day.pixels), Buffer.from(again.pixels)), 0);
  const light = (p) => p.pixels.reduce((a, b) => a + b, 0) / p.pixels.length;
  assert.ok(light(day) > light(night) + 30);
  assert.equal(day.save().subarray(1, 4).toString(), "PNG");
  const one = ready(e), scene = prepare(one), view = new View(cameras(one.stage, 120, 76)[1]), t = momentsOf(one)[1], full = draw(scene, view, t).bytes, bare = draw(scene, view, t, { effect: false }).bytes;
  assert.ok(full.some((v, i) => Math.abs(v - bare[i]) > 40), "something of the coin is to be seen");
});

test("the page carries its modules and its worker draws the same picture", () => {
  const html = page(KIT);
  assert.ok(html.length < 700_000 && !/https?:\/\//.test(html.replace(/https:\/\/[\w./-]*(?=[^<]*")/g, "")), "one file, nothing from the internet");
  assert.doesNotThrow(() => new vm.Script(/<script>(const DATA[\s\S]*)<\/script>/.exec(html)[1]));
  const worker = /<script id="worker" type="text\/plain">([\s\S]*?)<\/script>/.exec(html)[1], said = [], box = vm.createContext({ postMessage: (m) => said.push(m), console, Math });
  vm.runInContext(worker, box);
  const send = (data) => { box.message = { data }; vm.runInContext("onmessage(message)", box); };
  const data = (name) => JSON.parse(readFileSync(join(KIT, "data", name), "utf8"));
  send({ data: { effects, sounds: data("sounds.json").sounds, motions: data("motions.json").motions, figures: data("figures.json").figures } });
  send({ job: 1, tab: "effects", id: "coin", t: 0.2, day: true, view: 1, wide: 80, high: 50, change: {} });
  const one = ready(get("coin")), here = draw(prepare(one), new View(cameras(one.stage, 80, 50)[1]), 0.2).bytes, there = said[0].pixels;
  assert.equal(here.length / 3, there.length / 4);
  for (let i = 0; i < here.length / 3; i++) for (let c = 0; c < 3; c++) assert.equal(there[i * 4 + c], here[i * 3 + c]);
  send({ job: 2, tab: "motions", id: "wave", t: 0.6, day: true, view: 0, wide: 80, high: 50, change: {} });
  send({ job: 3, tab: "pets", id: "cat", t: 0.1, day: false, view: 0, wide: 80, high: 50, change: { motion: "hop" } });
  send({ job: 4, sound: "coin", variant: 1 });
  assert.equal(said.length, 4);
  assert.ok(said[3].sound.left.length > 4000);
  assert.match(bundle(["numbers"]), /M\["numbers"\] = \{ lerp, clamp, chance/);
});

test("the Luau lists are made from the tables of today", () => {
  assert.deepEqual(writeModules(KIT, { check: true }), [], "run: rbx effects --write");
  assert.deepEqual(Object.keys(modules(KIT)).sort(), ["Creatures", "Effects", "Figures", "Moments", "Motions", "People", "Pictures", "Sounds"]);
});
