// Loads the shapes and pictures that a place names by number, so that `rbx look` shows trees and not boxes.
// Only what Roblox hands to everybody without a login; the request holds the number and nothing else. What has come once stays in
// ~/.rbxkit/shapes (RBXKIT_HOME) and is never asked for again. Nothing of it goes into a project or into a package.
//
//   const told = await loadShapes(scene.parts, shapesFolder())       { came, closed, offline }: how many came, how many want a login
//   const { place, normal, uv, index } = readRobloxMesh(bytes)       the first level of detail of a mesh file, versions 2 to 5 and 6, 7 unpacked
import { existsSync, mkdirSync, renameSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { meshKey, packMesh } from "./meshes.mjs";

const ASK = "https://assetdelivery.roblox.com/v2/assets/batch", ROOM = 40, WAIT = 20_000;
export const shapesFolder = () => join(process.env.RBXKIT_HOME || join(homedir(), ".rbxkit"), "shapes");

export function readRobloxMesh(bytes) {
  const b = Buffer.from(bytes.buffer ?? bytes, bytes.byteOffset ?? 0, bytes.byteLength), end = b.indexOf(10), kind = /^version (\d)\.\d\d/.exec(b.toString("latin1", 0, 12));
  if (!kind) throw new Error("this is no mesh of Roblox");
  const v = Number(kind[1]); let p = end + 1, corners = 0, triangles = 0, size = 40, at = 0, list = 0, lods = [];
  if (v === 1) { // text: three groups of three numbers a corner
    const text = b.toString("latin1", p), n = parseInt(text, 10) * 3, all = [...text.slice(text.indexOf("[")).matchAll(/-?\d+(?:\.\d+)?(?:e[-+]?\d+)?/gi)].map(Number), half = b.toString("latin1", 8, 12) === "1.00" ? 0.5 : 1;
    const place = new Float32Array(n * 3), normal = new Float32Array(n * 3), uv = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) { const o = i * 9; for (let k = 0; k < 3; k++) { place[i * 3 + k] = all[o + k] * half; normal[i * 3 + k] = all[o + 3 + k]; } uv[i * 2] = all[o + 6]; uv[i * 2 + 1] = 1 - all[o + 7]; }
    return { place, normal, uv, index: Uint32Array.from({ length: n }, (_, i) => i) };
  }
  const steps = (from, n) => Array.from({ length: n }, (_, i) => b.readUInt32LE(from + i * 4));
  if (v === 2) { const head = b.readUInt16LE(p); size = b[p + 2]; corners = b.readUInt32LE(p + 4); triangles = b.readUInt32LE(p + 8); at = p + head; list = at + corners * size; }
  else if (v === 3) { const head = b.readUInt16LE(p), n = b.readUInt16LE(p + 6); size = b[p + 2]; corners = b.readUInt32LE(p + 8); triangles = b.readUInt32LE(p + 12); at = p + head; list = at + corners * size; lods = steps(list + triangles * 12, n); }
  else if (v === 4 || v === 5) { const head = b.readUInt16LE(p), n = b.readUInt16LE(p + 12), bones = b.readUInt16LE(p + 14); corners = b.readUInt32LE(p + 4); triangles = b.readUInt32LE(p + 8); at = p + head; list = at + corners * 40 + (bones ? corners * 8 : 0); lods = steps(list + triangles * 12, n); }
  else for (; p + 16 <= b.length; p += 16 + b.readUInt32LE(p + 12)) { // 6 and 7: named pieces
    const name = b.toString("latin1", p, p + 8).replace(/\0+$/, ""), q = p + 16;
    if (name === "COREMESH") { if (b.readUInt32LE(p + 8) !== 1) throw new Error("this mesh is packed in a way that is not read here"); corners = b.readUInt32LE(q); at = q + 4; list = at + corners * 40 + 4; triangles = b.readUInt32LE(list - 4); }
    else if (name === "LODS") lods = steps(q + 7, b.readUInt32LE(q + 3));
  }
  if (!corners || !triangles) throw new Error("this mesh is empty");
  const first = lods[0] ?? 0, last = lods.length > 1 && lods[1] > first ? lods[1] : triangles, place = new Float32Array(corners * 3), normal = new Float32Array(corners * 3), uv = new Float32Array(corners * 2), index = new Uint32Array((last - first) * 3);
  for (let i = 0; i < corners; i++) { const o = at + i * size; for (let k = 0; k < 3; k++) { place[i * 3 + k] = b.readFloatLE(o + k * 4); normal[i * 3 + k] = b.readFloatLE(o + 12 + k * 4); } uv[i * 2] = b.readFloatLE(o + 24); uv[i * 2 + 1] = b.readFloatLE(o + 28); }
  for (let i = 0; i < index.length; i++) index[i] = b.readUInt32LE(list + (first * 3 + i) * 4);
  return { place, normal, uv, index };
}

const keep = (file, bytes) => { writeFileSync(`${file}.new`, bytes); renameSync(`${file}.new`, file); };
const numbered = (id) => (/^rbxassetid:|[?&]id=\d+/i.test(id ?? "") && /^\d{4,}$/.test(meshKey(id)) ? meshKey(id) : null);

// Everything the parts name that lies in none of `have` (a test for file names) and has a number.
export function wantedShapes(parts, have) {
  const want = new Map();
  for (const p of parts) { if (p.k !== "mesh" || p.t > 0.98) continue; for (const [id, end] of [[p.mesh, "bin"], [p.tex, "png"]]) { const n = numbered(id); if (n && !want.has(n) && !have(`${n}.${end}`)) want.set(n, end); } }
  return want;
}

export async function loadShapes(want, folder, { ask = fetch } = {}) {
  const told = { came: 0, closed: 0, offline: false }, all = [...want].filter(([n]) => !existsSync(join(folder, `${n}.closed`)));
  told.closed = want.size - all.length;
  if (all.length) mkdirSync(folder, { recursive: true });
  for (let i = 0; i < all.length; i += ROOM) {
    const some = all.slice(i, i + ROOM); let places;
    try { const reply = await ask(ASK, { method: "POST", headers: { "content-type": "application/json", "user-agent": "rbxkit" }, body: JSON.stringify(some.map(([n]) => ({ requestId: n, assetId: Number(n) }))), signal: AbortSignal.timeout(WAIT) }); if (!reply.ok) throw new Error(`${reply.status}`); places = await reply.json(); } catch { told.offline = true; return told; }
    await Promise.all(some.map(async ([n, end]) => {
      const address = places.find((one) => String(one.requestId) === n)?.locations?.[0]?.location;
      if (!address) { told.closed++; keep(join(folder, `${n}.closed`), ""); return; } // it answers only to an account
      try {
        const reply = await ask(address, { signal: AbortSignal.timeout(WAIT) }); if (!reply.ok) throw new Error(`${reply.status}`);
        const bytes = Buffer.from(await reply.arrayBuffer()); keep(join(folder, `${n}.${end}`), end === "bin" ? packMesh(readRobloxMesh(bytes)) : bytes); told.came++;
      } catch { /* the next look asks again; until then the picture shows a box */ }
    }));
  }
  return told;
}
