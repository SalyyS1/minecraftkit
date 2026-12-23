// The basic bodies as triangles in a box from -1 to 1: block, wedge, corner wedge, cylinder, ball, head.
// Shared by the picture maker (Node) and the walk page (browser): no imports.
//
//   const { place, tri, face } = solid(3, 24)      a cylinder with 24 sides: corners (x y z), triangles, the face each belongs to
//
// Faces: 0 right (+x), 1 left, 2 top or slope, 3 bottom, 4 back (+z), 5 front, 6 second slope of the corner wedge, 7 round side.
// All triangles run against the clock when seen from outside. A wedge is high at the back; a cylinder lies along x.
const made = new Map();

export function solid(shape, sides = 0) {
  const key = shape * 256 + sides;
  if (made.has(key)) return made.get(key);
  const place = [], tri = [], face = [];
  const corner = (x, y, z) => place.push(x, y, z) / 3 - 1, flat = (f, ...c) => { for (let i = 2; i < c.length; i++) { tri.push(c[0], c[i - 1], c[i]); face.push(f); } };
  if (shape === 0) {
    const c = [];
    for (const x of [-1, 1]) for (const y of [-1, 1]) for (const z of [-1, 1]) c.push(corner(x, y, z)); // 0 --- 1 --+ 2 -+- 3 -++ 4 +-- 5 +-+ 6 ++- 7 +++
    flat(0, 4, 6, 7, 5); flat(1, 0, 1, 3, 2); flat(2, 2, 3, 7, 6); flat(3, 0, 4, 5, 1); flat(4, 1, 5, 7, 3); flat(5, 0, 2, 6, 4);
  } else if (shape === 1) {
    const a = corner(-1, -1, -1), b = corner(1, -1, -1), c = corner(1, -1, 1), d = corner(-1, -1, 1), e = corner(-1, 1, 1), f = corner(1, 1, 1);
    flat(3, a, b, c, d); flat(4, d, c, f, e); flat(0, b, f, c); flat(1, a, d, e); flat(2, a, e, f, b);
  } else if (shape === 2) { // the high corner stands right (+x) and in front (-z)
    const a = corner(-1, -1, -1), b = corner(1, -1, -1), c = corner(1, -1, 1), d = corner(-1, -1, 1), t = corner(1, 1, -1);
    flat(3, a, b, c, d); flat(0, b, t, c); flat(5, a, t, b); flat(2, d, c, t); flat(6, a, d, t);
  } else if (shape === 3) {
    const n = sides || 24, l = [], r = [];
    for (let i = 0; i < n; i++) { const a = (i / n) * Math.PI * 2, y = Math.cos(a), z = Math.sin(a); l.push(corner(-1, y, z)); r.push(corner(1, y, z)); }
    for (let i = 0; i < n; i++) { const j = (i + 1) % n; flat(7, l[i], l[j], r[j], r[i]); }
    flat(0, ...r); flat(1, ...l.slice().reverse());
  } else {
    // ball and head: a line from the south to the north pole turned about the y axis
    const n = sides || 24, rows = shape === 4 ? Math.max(4, n >> 1) : 10, rings = [];
    for (let j = 0; j <= rows; j++) {
      const t = (j / rows) * Math.PI - Math.PI / 2;
      let y = Math.sin(t), r = Math.cos(t);
      if (shape === 5) { const k = 0.42, s = [[0, -1], [1 - k, -1]]; for (let q = 1; q < 4; q++) { const a = ((q / 4) * Math.PI) / 2; s.push([1 - k + k * Math.sin(a), -1 + k - k * Math.cos(a)]); } const all = [...s, [1, -1 + k], ...[[1, -1 + k], ...s.slice().reverse()].slice(0).map(([a, b]) => [a, -b])]; const p = all[Math.round((j / rows) * (all.length - 1))]; [r, y] = p; }
      const ring = [];
      if (r < 1e-4) ring.push(corner(0, y, 0)); else for (let i = 0; i < n; i++) { const a = (i / n) * Math.PI * 2; ring.push(corner(Math.cos(a) * r, y, Math.sin(a) * r)); }
      rings.push(ring);
    }
    for (let j = 0; j < rows; j++) { const a = rings[j], b = rings[j + 1]; for (let i = 0; i < n; i++) { const k = (i + 1) % n; if (a.length === 1) flat(7, a[0], b[i], b[k]); else if (b.length === 1) flat(7, a[i], b[0], a[k]); else flat(7, a[i], b[i], b[k], a[k]); } }
  }
  const out = { place: new Float32Array(place), tri: new Uint16Array(tri), face: new Uint8Array(face) };
  made.set(key, out);
  return out;
}
// How many sides a round body needs when its radius covers so many pixels.
export const sidesFor = (pixels) => (pixels < 3 ? 6 : pixels < 8 ? 10 : pixels < 22 ? 16 : pixels < 60 ? 24 : pixels < 160 ? 36 : 56);
