// Shapes that Roblox gives by number, cut-out leaves, tints, and the people at the marks. Without the internet: the answers are planted.
import assert from "node:assert/strict";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { addCast } from "../scripts/lib/look/cast.mjs";
import { gatherMeshes, openMesh, packMesh, smallMesh, wideMesh } from "../scripts/lib/look/meshes.mjs";
import { loadShapes, readRobloxMesh, wantedShapes } from "../scripts/lib/look/shapes.mjs";
import { colourAt, ground, kindAt, part, scene, take } from "./look-lib.mjs";

// A square card that looks along +z, as a mesh file of Roblox (version 4.01), with a second, coarser level behind the first
function card() {
  const corners = [[-1, -1, 0, 0, 1], [1, -1, 0, 1, 1], [1, 1, 0, 1, 0], [-1, 1, 0, 0, 0]], faces = [[0, 1, 2], [0, 2, 3], [0, 1, 3]], b = Buffer.alloc(24 + 4 * 40 + 36 + 12); let p = 0;
  b.writeUInt16LE(24, 0); b.writeUInt32LE(4, 4); b.writeUInt32LE(3, 8); b.writeUInt16LE(3, 12); p = 24;
  for (const [x, y, z, u, v] of corners) { [x, y, z, 0, 0, 1, u, v].forEach((n, i) => b.writeFloatLE(n, p + i * 4)); p += 40; }
  for (const n of faces.flat()) { b.writeUInt32LE(n, p); p += 4; } for (const n of [0, 2, 3]) { b.writeUInt32LE(n, p); p += 4; }
  return Buffer.concat([Buffer.from("version 4.01\n"), b]);
}
const half = { w: 8, h: 8, data: Uint8ClampedArray.from({ length: 256 }, (_, i) => (i % 4 === 3 ? ((i >> 2) % 8 < 4 ? 255 : 0) : 255)) }; // white, and only the left half of it is there

test("a mesh file of Roblox gives its first level of detail", () => {
  const mesh = readRobloxMesh(card()); assert.equal(mesh.place.length, 12); assert.deepEqual([...mesh.index], [0, 1, 2, 0, 2, 3]); assert.equal(mesh.uv[1], 1);
  assert.deepEqual(openMesh(packMesh(mesh)).lo, [-1, -1, 0]); assert.throws(() => readRobloxMesh(Buffer.from("<html>")), /no mesh/);
});

test("shapes are asked for once, by number, and what wants a login is not asked again", async () => {
  const folder = mkdtempSync(join(tmpdir(), "rbxkit-shapes-")), asked = []; try {
    const parts = [part({ k: "mesh", mesh: "rbxassetid://11111", tex: "rbxassetid://22222" }), part({ k: "mesh", mesh: "rbxassetid://33333" }), part({ k: "mesh", mesh: "rbxasset://meshes/own.mesh" })], want = () => wantedShapes(parts, (name) => existsSync(join(folder, name)));
    assert.deepEqual([...want().keys()], ["11111", "22222", "33333"]);
    const ask = async (url, how) => { if (how.method === "POST") { const ids = JSON.parse(how.body); asked.push(ids.length); assert.deepEqual(Object.keys(ids[0]).sort(), ["assetId", "requestId"], "nothing but the number leaves the computer"); return Response.json(ids.map(({ requestId }) => (requestId === "33333" ? { requestId, errors: [{}] } : { requestId, locations: [{ location: `https://x.test/${requestId}` }] }))); } return new Response(url.endsWith("11111") ? card() : Buffer.from("png")); };
    assert.deepEqual(await loadShapes(want(), folder, { ask }), { came: 2, closed: 1, offline: false }); assert.equal(openMesh(new Uint8Array(readFileSync(join(folder, "11111.bin")))).index.length, 6);
    await loadShapes(want(), folder, { ask }); assert.deepEqual(asked, [3]);
    assert.equal((await loadShapes(new Map([["44444", "bin"]]), folder, { ask: async () => { throw new Error("no net"); } })).offline, true);
  } finally { rmSync(folder, { recursive: true, force: true, maxRetries: 10 }); }
});

test("leaves are cut out where their picture is see-through, are seen from both sides, and take the tint", async () => {
  const leaf = { k: "mesh", cls: "MeshPart", mesh: "rbxassetid://11111", tex: "rbxassetid://22222", s: [8, 8, 0.1], at: [0, 4, 0], rgb: [1, 1, 1], cut: true, both: true, over: [0.1, 0.8, 0.1] };
  const look = async (one, eye) => { const s = scene([part(one), ground()]), { meshes } = gatherMeshes(s, (name) => (name === "11111.bin" ? packMesh(readRobloxMesh(card())) : name === "22222.png" ? new Uint8Array(1) : null), () => half); s.meshes = meshes; return (await take(s, { eye, look: [0, 4, 0] })).picture; };
  const front = await look(leaf, [0, 4, 14]), back = await look(leaf, [0, 4, -14]), solid = await look({ ...leaf, cut: false }, [0, 4, 14]);
  assert.equal(kindAt(front, 0.42, 0.45).kind, "part"); assert.equal(kindAt(front, 0.58, 0.45).kind, "sky"); assert.equal(kindAt(solid, 0.58, 0.45).kind, "part");
  assert.equal(kindAt(back, 0.58, 0.45).kind, "part", "the back shows the same leaf, on the other side"); assert.equal(kindAt(back, 0.42, 0.45).kind, "sky");
  const [r, g] = colourAt(front, 0.42, 0.45); assert.ok(g > r * 1.8, `the tint makes it green: ${r}, ${g}`);
});

test("the walk page gets the shapes small, with one colour a triangle", () => {
  const s = scene([part({ k: "mesh", mesh: "rbxassetid://11111", tex: "rbxassetid://22222" })]), { meshes } = gatherMeshes(s, (name) => (name.endsWith("bin") ? packMesh(readRobloxMesh(card())) : new Uint8Array(1)), () => half), wide = wideMesh(JSON.parse(JSON.stringify(smallMesh([...meshes.values()][0]))));
  assert.equal(wide.tri.length, 6); assert.ok(Math.abs(wide.place[0] + 1) < 0.001); assert.deepEqual([...wide.tone.slice(0, 3)], [63, 63, 63]);
});

test("people and creatures stand at their marks, dressed, and an Id nobody has is told", () => {
  const read = (name) => JSON.parse(readFileSync(new URL(`../data/${name}.json`, import.meta.url), "utf8")), people = read("people").people, creatures = read("creatures").creatures;
  const mark = (Id, x) => part({ n: "Npc", t: 1, s: [2, 5, 2], at: [x, 2.5, 0], tags: ["Npc"], attr: { Id } }), s = scene([mark("bram", 0), mark("postcat", 10), mark("mai", 20)]), told = addCast(s, { people, creatures }), more = s.parts.slice(3);
  assert.deepEqual(told, { stands: 2, unknown: ["mai"] }); assert.ok(more.length > 25 && more.every((p) => p.c.every(Number.isFinite) && !p.collide));
  const bram = more.filter((p) => p.n === "Bram Crumb"), low = Math.min(...bram.map((p) => p.c[1] - p.s[1] / 2)), high = Math.max(...bram.map((p) => p.c[1])); assert.ok(low > -0.4 && low < 0.4 && high > 4 && high < 6.5, `feet ${low}, head ${high}`);
  const outfits = new Set(); for (const who of people) { const one = scene([mark(who.id, 0)]); addCast(one, { people, creatures }); outfits.add(one.parts.slice(1).map((p) => p.rgb.map((v) => v.toFixed(2)).join()).join(" ")); } assert.equal(outfits.size, people.length, "no two wear the same");
});
