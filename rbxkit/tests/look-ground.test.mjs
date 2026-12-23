// Terrain, collision and the walk of the player: numbers that can be checked without any picture.
import assert from "node:assert/strict";
import { test } from "node:test";
import { Bodies } from "../scripts/lib/look/bodies.mjs";
import { readTerrain } from "../scripts/lib/look/terrain.mjs";
import { Follow, Player, moverShare } from "../scripts/lib/look/walk/player.mjs";
import { ground, part, terrainBytes, turned } from "./look-lib.mjs";

const near = (a, b, slack, what) => assert.ok(Math.abs(a - b) <= slack, `${what}: ${a} is not within ${slack} of ${b}`);
const hill = (x, z) => 9 + 6 * Math.sin(x / 22) + 4 * Math.cos(z / 30);

test("the ground lies where the height function put it", () => {
  const land = readTerrain(terrainBytes((x, z) => [hill(x, z), "Grass"], { water: 6 })), mesh = land.mesh();
  let worst = 0; for (let x = -100; x < 100; x += 7.3) for (let z = -100; z < 100; z += 9.1) worst = Math.max(worst, Math.abs(land.groundAt(x, z).y - hill(x, z)));
  assert.ok(worst < 0.15, `worst error ${worst}`);
  let off = 0; for (let i = 0; i < mesh.place.length; i += 3) { const [x, y, z] = mesh.place.subarray(i, i + 3); if (Math.abs(x) < 110 && Math.abs(z) < 110 && y > -20) off = Math.max(off, Math.abs(y - hill(x, z))); }
  assert.ok(off < 0.15, `worst corner of the net ${off}`);
  assert.equal(land.groundAt(0, 0).material, "Grass");
  assert.equal(land.waterAt(-36, 92), 6, "water stands at its level"); assert.equal(land.waterAt(30, 0), null, "no water on the hill");
  assert.ok(land.water().every((p) => p.y === 6));
});

test("flat ground is flat, and a cliff stands between its two columns", () => {
  const land = readTerrain(terrainBytes((x) => [x < 0 ? 20 : 4, "Rock"]));
  for (const x of [-60, -30.5, -8]) near(land.groundAt(x, 3).y, 20, 0.02, `high at ${x}`);
  for (const x of [8, 31, 77]) near(land.groundAt(x, 3).y, 4, 0.02, `low at ${x}`);
  const wall = new Bodies([], land).ray([40, 12, 0], [-40, 12, 0]); near(40 - wall.t * 80, 0, 1.6, "the cliff");
});

test("rays meet every kind of body where it really ends", () => {
  const list = [part({ k: "wedge", s: [4, 4, 8] }), part({ at: [20, 0, 0], k: "ball", s: [6, 6, 6] }), part({ at: [40, 0, 0], k: "cylinder", s: [10, 4, 4] }), part({ at: [60, 0, 0], k: "corner", s: [8, 8, 8] }), part({ at: [80, 0, 0], turn: 45, s: [4, 4, 4] })], bodies = new Bodies(list), down = (x, z) => bodies.floor(x, 20, z, 0, 60)?.y;
  near(down(0, 0), 0, 1e-6, "middle of the slope"); near(down(0, 3), 1.5, 1e-6, "high side"); near(down(0, -3), -1.5, 1e-6, "low side");
  near(down(20, 0), 3, 1e-6, "ball"); near(down(22, 0), Math.sqrt(5), 1e-6, "side of the ball"); near(down(40, 0), 2, 1e-6, "cylinder"); assert.equal(down(40, 2.5), undefined, "beside the cylinder");
  near(down(63, -3), 3, 1e-6, "the high corner stands right and in front"); near(down(57, -3), -3, 1e-6, "corner wedge left"); near(down(63, 3), -3, 1e-6, "corner wedge behind");
  const hit = bodies.ray([80, 0, 10], [80, 0, -10]); near(10 - hit.t * 20, 2 * Math.SQRT2, 1e-6, "a turned block"); assert.ok(bodies.ray([80, 0, 10], [80, 0, 4]) === null);
});

const walk = (parts, start, want, seconds, more = {}) => { const player = new Player({ bodies: new Bodies(parts), start: { p: start, dir: [0, 0, -1] }, ...more }), events = []; let top = -Infinity; for (let i = 0; i < seconds * 60; i++) { events.push(...player.step(1 / 60, typeof want === "function" ? want(i, player) : want)); top = Math.max(top, player.p[1]); } return { player, top, events: events.map((e) => e.kind), all: events }; };

test("the player walks 16 studs a second and jumps 7.2 high", () => {
  const run = walk([ground()], [0, 0, 60], { z: -1 }, 2), way = 60 - run.player.p[2]; assert.ok(way > 30 && way < 32.2, `${way} studs in two seconds`); near(run.player.p[1], 0, 1e-3, "stays on the floor");
  const jump = walk([ground()], [0, 0, 0], (i) => ({ jump: i > 5 }), 1); near(jump.top, 7.2, 0.06, "top of the jump"); assert.equal(jump.events.filter((e) => e === "jump").length, 1, "holding the key jumps once");
});

test("a step is climbed, a wall stops, a ramp carries", () => {
  const step = part({ s: [10, 1.5, 6], at: [0, 0.75, -10] }), wall = part({ s: [20, 10, 1], at: [0, 5, -30] });
  const run = walk([ground(), step, wall], [0, 0, 20], { z: -1 }, 5); near(run.top, 1.5, 1e-3, "height of the step"); near(run.player.p[2], -28.55, 0.02, "in front of the wall");
  const high = walk([ground(), part({ s: [10, 2.4, 6], at: [0, 1.2, -10] })], [0, 0, 10], { z: -1 }, 3); near(high.player.p[2], -6.07, 0.05, "2.4 studs are too high to walk up");
  const ramp = walk([ground(), part({ k: "wedge", s: [10, 8, 16], at: [0, 4, -16], turn: 180 })], [0, 0, 6], { z: -1 }, 1.7); assert.ok(ramp.player.p[1] > 5 && ramp.player.grounded, `on the ramp at ${ramp.player.p}`);
});

test("a wall seen from the side is a wall too, and nobody walks into terrain", () => {
  const slanted = walk([ground(), part({ s: [40, 10, 1], at: [0, 5, -10], turn: 30 })], [0, 0, 12], { z: -1 }, 4), { p } = slanted.player, gap = Math.cos(Math.PI / 6) * (p[2] + 10) + Math.sin(Math.PI / 6) * p[0]; assert.ok(gap > 1.3, `slides along the wall, ${gap} studs away`);
  const land = readTerrain(terrainBytes((x) => [x < 0 ? 24 : 4, "Rock"])), player = new Player({ bodies: new Bodies([], land), land, start: { p: [30, 4, 0], dir: [-1, 0, 0] } }); for (let i = 0; i < 240; i++) player.step(1 / 60, { x: -1 }); assert.ok(player.p[0] > 0.2 && player.p[1] < 8, `stopped at the cliff, ${player.p}`);
});

test("water carries, platforms carry, a pad throws", () => {
  const land = readTerrain(terrainBytes(() => [-30, "Sand"], { water: 10 })), swims = new Player({ bodies: new Bodies([], land), land, start: { p: [0, 12, 0], dir: [0, 0, -1] } }); for (let i = 0; i < 300; i++) swims.step(1 / 60, {}); assert.ok(swims.swims); near(swims.p[1], 10 - 3.4, 0.5, "the head stays over the water");
  const lift = part({ s: [8, 1, 8], at: [0, -0.5, 0], n: "Lift" }), mover = { part: 0, p: [0, -0.5, 0], to: [0, 0, 30], time: 2, wait: 0.5, parts: [0] }, ride = walk([lift], [0, 0.2, 0], {}, 1.4, { marks: { movers: [mover] } }); near(ride.player.p[2], 30 * moverShare(1.4, 2, 0.5), 0.3, "moved with the platform"); assert.ok(ride.player.grounded);
  assert.equal(moverShare(0, 2, 1), 0); assert.equal(moverShare(2.5, 2, 1), 1); near(moverShare(1, 2, 1), 0.5, 1e-9, "half way");
  const pad = walk([ground()], [0, 0, 0], {}, 0.8, { marks: { bounces: [{ p: [0, 0, 0], half: [2, 0.5, 2], power: 90 }] } }); assert.ok(pad.events.includes("bounce")); near(pad.top, (90 * 90) / 2 / 196.2, 0.6, "as high as the pad says");
});

test("coins, checkpoints and deadly parts do what their tags say", () => {
  const marks = { coins: [{ p: [0, 2, 10], value: 5, parts: [] }, { p: [60, 2, 10], value: 1, parts: [] }], checkpoints: [{ p: [0, 2, 0], half: [3, 2, 1], order: 1 }], kills: [{ p: [0, 0.5, -14], half: [6, 0.5, 2] }] }, run = walk([ground()], [0, 0, 20], { z: -1 }, 2.3, { marks });
  assert.deepEqual(run.events.filter((e) => e !== "land"), ["coin", "checkpoint", "kill"]); assert.equal(run.all.find((e) => e.kind === "coin").value, 5); assert.equal(run.player.home.p[2], 0, "comes back at the checkpoint"); assert.ok(run.player.p[2] > -12 && run.player.p[2] <= 0.5);
  const fall = walk([part({ s: [4, 1, 4], at: [0, -0.5, 0] })], [0, 0, 0], { x: 1 }, 6, { settings: { fallen: -40 } }); assert.ok(fall.events.includes("fall"), "whoever falls comes back");
});

test("the camera comes nearer when a wall stands behind the player", () => {
  const player = { p: [0, 0, 0], grounded: true, stride: 0 }, free = new Follow(new Bodies([ground()]), 0), wall = new Follow(new Bodies([ground(), part({ s: [30, 30, 1], at: [0, 15, 6] })]), 0); let a, b; for (let i = 0; i < 60; i++) { a = free.step(1 / 60, player, {}); b = wall.step(1 / 60, player, {}); }
  assert.ok(a.eye[2] > 11, `free ${a.eye}`); assert.ok(b.eye[2] < 5.5 && b.eye[2] > 1, `before the wall ${b.eye}`); void turned;
});
