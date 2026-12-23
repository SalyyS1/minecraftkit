// Shapes from files: the triangles of a MeshPart, for the pictures and the walk page. Roblox itself loads the shape by its id; here it
// lies as gen/meshes/KEY.bin (or assets/meshes/KEY.bin) in the project, its picture beside it as PNG. KEY is the last piece of the id:
// "rbxassetid://123" is 123.bin, "rbxasset://meshes/crate.mesh" is crate.bin. Without a file the picture shows the box of the part.
//
//   writeFileSync("gen/meshes/123.bin", packMesh({ place, index, normal, uv, tint }))
//        place  x y z of every corner, in the units of the mesh;  index  three corners a triangle, against the clock seen from outside
//        normal x y z of every corner [flat faces when missing];  uv  0 to 1, v runs down as in the picture;  tint  RGBA 0 to 255
//   const { place, index, normal, uv, tint, lo, hi } = openMesh(bytes)
//   const meshes = loadMeshes(scene, [folder, ...])       Map: KEY -> mesh with .picture, ready for makeWorld(scene, voxels, { meshes })
//
// The file, all little endian: "RKM1", u32 corners, u32 triangles, u32 flags (1 normal, 2 uv, 4 tint), f32 x6 the box lo and hi (hi - lo is
// MeshPart.InitialSize), then f32 place, f32 normal, f32 uv, u8 tint, u32 index, each only when its flag is set.

const MOST = 65535; // corners; Roblox itself takes at most 20,000 triangles in one mesh

export const meshKey = (id) => String(id ?? "").split(/[?#]/)[0].split(/[/\\=]/).pop().replace(/\.(mesh|fbx|obj|glb|gltf|png|jpe?g|tga|bin)$/i, "").trim();

export function packMesh({ place, index, normal = null, uv = null, tint = null }) {
  const corners = place.length / 3, triangles = index.length / 3, lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  if (!Number.isInteger(corners) || !Number.isInteger(triangles) || !triangles) throw new Error("a mesh needs x y z for every corner and three corners for every triangle");
  if (corners > MOST) throw new Error(`a mesh may have ${MOST} corners, this one has ${corners}: cut it into two`);
  for (let i = 0; i < place.length; i++) { const k = i % 3; if (place[i] < lo[k]) lo[k] = place[i]; if (place[i] > hi[k]) hi[k] = place[i]; }
  for (const i of index) if (!(i >= 0 && i < corners)) throw new Error(`a triangle names corner ${i}, there are only ${corners}`);
  const lists = [[place, 3, Float32Array], [normal, 3, Float32Array], [uv, 2, Float32Array], [tint, 4, Uint8Array], [index, 3, Uint32Array]].map(([list, n, Kind], i) => { if (!list) return null; if (i < 4 && list.length !== corners * n) throw new Error(`${["place", "normal", "uv", "tint"][i]} has ${list.length} numbers, ${corners * n} are needed`); return Kind.from(list); });
  const out = new Uint8Array(40 + lists.reduce((sum, l) => sum + (l?.byteLength ?? 0), 0)), view = new DataView(out.buffer); [82, 75, 77, 49].forEach((c, i) => { out[i] = c; });
  view.setUint32(4, corners, true); view.setUint32(8, triangles, true); view.setUint32(12, (normal ? 1 : 0) | (uv ? 2 : 0) | (tint ? 4 : 0), true); [...lo, ...hi].forEach((v, i) => view.setFloat32(16 + i * 4, v, true));
  let at = 40; for (const l of lists) if (l) { out.set(new Uint8Array(l.buffer, l.byteOffset, l.byteLength), at); at += l.byteLength; }
  return out;
}

export function openMesh(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength); if (bytes.byteLength < 40 || view.getUint32(0, false) !== 0x524b4d31) throw new Error("this is no mesh file of the kit (RKM1)");
  const corners = view.getUint32(4, true), triangles = view.getUint32(8, true), flags = view.getUint32(12, true), box = Array.from({ length: 6 }, (_, i) => view.getFloat32(16 + i * 4, true)); let at = 40;
  const need = 40 + corners * (12 + (flags & 1 ? 12 : 0) + (flags & 2 ? 8 : 0) + (flags & 4 ? 4 : 0)) + triangles * 12; if (bytes.byteLength < need) throw new Error("the mesh file ends too early");
  const read = (Kind, n) => { const size = n * Kind.BYTES_PER_ELEMENT, list = new Kind(bytes.slice(at, at + size).buffer); at += size; return list; };
  const place = read(Float32Array, corners * 3), normal = flags & 1 ? read(Float32Array, corners * 3) : null, uv = flags & 2 ? read(Float32Array, corners * 2) : null, tint = flags & 4 ? read(Uint8Array, corners * 4) : null, index = read(Uint32Array, triangles * 3);
  return { place, normal, uv, tint, index, lo: box.slice(0, 3), hi: box.slice(3) };
}

// The mesh as the renderers want it: corners from -1 to 1 in its box, normals for the size it was made in, flat faces when it has none.
// cut: where its picture is see-through the mesh has a hole (leaves on flat cards).
export function readyMesh(mesh, picture = null, cut = false) {
  let { place, normal, uv, tint, index, lo, hi } = mesh; const size = lo.map((v, k) => Math.max(1e-6, hi[k] - v)), out = new Float32Array(place.length);
  for (let i = 0; i < place.length; i++) out[i] = ((place[i] - lo[i % 3]) / size[i % 3]) * 2 - 1;
  let list = out;
  if (!normal) { // every triangle gets corners of its own, all looking the way the triangle does
    const n = Math.min(index.length, MOST - (MOST % 3)), P = new Float32Array(n * 3), N = new Float32Array(n * 3), U = uv ? new Float32Array(n * 2) : null, T = tint ? new Uint8Array(n * 4) : null;
    for (let t = 0; t < n; t += 3) {
      const [a, b, c] = [index[t] * 3, index[t + 1] * 3, index[t + 2] * 3], u = [0, 1, 2].map((k) => place[b + k] - place[a + k]), v = [0, 1, 2].map((k) => place[c + k] - place[a + k]), w = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], l = Math.hypot(...w) || 1;
      for (let k = 0; k < 3; k++) { const i = index[t + k]; for (let c2 = 0; c2 < 3; c2++) { P[(t + k) * 3 + c2] = out[i * 3 + c2]; N[(t + k) * 3 + c2] = w[c2] / l; } if (U) U.set(uv.subarray(i * 2, i * 2 + 2), (t + k) * 2); if (T) T.set(tint.subarray(i * 4, i * 4 + 4), (t + k) * 4); }
    }
    list = P; normal = N; uv = U; tint = T; index = Uint32Array.from({ length: n }, (_, i) => i);
  }
  return { place: list, normal, uv, tint, tri: index, size, picture, hole: cut && picture && uv ? holeOf(picture) : null };
}

// The alpha of a picture as one byte a point, at most 512 wide; null when nothing in it is see-through.
export function holeOf({ w, h, data }) {
  let k = 1; while (w / k > 512 || h / k > 512) k *= 2;
  const nw = Math.max(1, Math.floor(w / k)), nh = Math.max(1, Math.floor(h / k)), out = new Uint8Array(nw * nh); let open = false;
  for (let y = 0; y < nh; y++) for (let x = 0; x < nw; x++) { let sum = 0; for (let j = 0; j < k; j++) for (let i = 0; i < k; i++) sum += data[((y * k + j) * w + x * k + i) * 4 + 3]; out[y * nw + x] = sum / (k * k); if (out[y * nw + x] < 128) open = true; }
  return open ? { w: nw, h: nh, data: out } : null;
}
export const nameOf = (p) => `${meshKey(p.mesh)} ${p.tex ? meshKey(p.tex) : ""}${p.cut ? " cut" : ""}`;

// For the walk page: triangles without an index, corners as whole numbers (32767 = 1), and one colour a triangle taken out of its picture
// (three times 0 to 63, 0 = no picture). Cards with holes for leaves are not drawn there.
export function smallMesh(mesh) {
  const { place, uv, tri, picture } = mesh, n = tri.length, P = new Int16Array(n * 3), tone = picture && uv ? new Uint8Array(n) : null, wrap = (v) => v - Math.floor(v);
  for (let t = 0; t < n; t += 3) {
    for (let k = 0; k < 3; k++) for (let c = 0; c < 3; c++) P[(t + k) * 3 + c] = Math.round(place[tri[t + k] * 3 + c] * 32767);
    if (tone) { const u = wrap((uv[tri[t] * 2] + uv[tri[t + 1] * 2] + uv[tri[t + 2] * 2]) / 3), v = wrap((uv[tri[t] * 2 + 1] + uv[tri[t + 1] * 2 + 1] + uv[tri[t + 2] * 2 + 1]) / 3), o = (Math.min(picture.h - 1, (v * picture.h) | 0) * picture.w + Math.min(picture.w - 1, (u * picture.w) | 0)) * 4; for (let c = 0; c < 3; c++) tone[t + c] = picture.data[o + c] >> 2; }
  }
  const text = (list) => Buffer.from(list.buffer, list.byteOffset, list.byteLength).toString("base64");
  return { p: text(P), ...(tone ? { c: text(tone) } : {}) };
}
export function wideMesh({ p, c }) {
  const bytes = (text) => Uint8Array.from(atob(text), (v) => v.charCodeAt(0)), P = new Int16Array(bytes(p).buffer);
  return { place: Float32Array.from(P, (v) => v / 32767), tri: Uint32Array.from({ length: P.length / 3 }, (_, i) => i), tone: c ? bytes(c) : null, hole: null };
}

// Finds the files of all meshes of a scene. read(name) gives bytes or null, decode(bytes) an image { w, h, data } or null.
export function gatherMeshes(scene, read, decode) {
  const found = new Map(), missing = new Set(), pictures = new Map(); let triangles = 0;
  for (const p of scene.parts) {
    if (p.k !== "mesh" || !p.mesh) continue; const key = meshKey(p.mesh), tex = p.tex ? meshKey(p.tex) : "", both = nameOf(p); if (found.has(both) || missing.has(key)) continue;
    const bytes = key ? read(`${key}.bin`) : null; if (!bytes) { missing.add(key); continue; }
    if (tex && !pictures.has(tex)) { const image = read(`${tex}.png`); pictures.set(tex, image ? decode(image) : null); }
    try { const mesh = readyMesh(openMesh(bytes), pictures.get(tex) ?? null, p.cut); triangles += mesh.tri.length / 3; found.set(both, mesh); } catch (error) { missing.add(key); (scene.notes ??= []).push(`${key}.bin: ${error.message}`); }
  }
  return { meshes: found, missing: [...missing], triangles };
}
export const meshOf = (meshes, p) => (p.mesh ? meshes?.get(nameOf(p)) ?? null : null);
