// What one can stand on and bump into: the solid parts of a place and its terrain.
// Shared by the picture maker (cameras that do not stand in a wall) and the walk page (the player). No imports from Node.
//
//   const bodies = new Bodies(scene.parts, land)                     land: from readTerrain(), or null
//   bodies.ray([0, 5, 0], [10, 5, 0])                                { t (0 to 1), part, n (normal) } of the nearest hit, or null
//   bodies.floor(x, y, z, 1.5, 60)                                   { y, part, n } the highest floor under y + 1.5, not deeper than 60; or null
//   bodies.push(p, 1, hit)                                           moves the middle p of a ball of radius 1 out of everything solid
//   bodies.shift(i, x, y, z)                                         a platform has moved; i is a body, see bodies.part
//
// part is the place in scene.parts, or -1 for terrain. Parts that players run through (CanCollide off) are not in it.
// Meshes and unions count as their box, trusses too (climb tells which part they are).

const CELL = 8, BIG = 600; // studs a field of the grid; parts that cover more fields than BIG are asked every time
const KIND = { block: 0, wedge: 1, corner: 2, cylinder: 3, ball: 4, head: 0, truss: 0, mesh: 0 };
const N = [0, 0, 0], P = [0, 0, 0]; // results of the last question, in the frame of the part

export class Bodies {
  constructor(parts, land = null, want = (p) => p.collide !== false) {
    const list = [];
    parts.forEach((p, i) => { if (want(p) && p.s) list.push(i); });
    this.land = land; this.count = list.length; this.part = Int32Array.from(list); this.kind = new Uint8Array(list.length); this.place = new Float64Array(list.length * 3); this.turn = new Float64Array(list.length * 9); this.half = new Float64Array(list.length * 3);
    this.lo = new Float64Array(list.length * 3); this.hi = new Float64Array(list.length * 3); this.climb = new Uint8Array(list.length); this.grid = new Map(); this.big = []; this.seen = new Uint32Array(list.length); this.asked = 0;
    list.forEach((index, i) => {
      const p = parts[index], s = p.box ?? p.s;
      this.kind[i] = KIND[p.k] ?? 0; this.climb[i] = p.k === "truss" ? 1 : 0;
      for (let k = 0; k < 3; k++) { this.place[i * 3 + k] = p.c[k]; this.half[i * 3 + k] = s[k] / 2; }
      for (let k = 0; k < 9; k++) this.turn[i * 9 + k] = p.c[3 + k];
      this.put(i);
    });
  }
  put(i) { // box around the part, then into the fields it touches
    const { place, turn, half, lo, hi } = this;
    for (let k = 0; k < 3; k++) { const r = Math.abs(turn[i * 9 + k * 3]) * half[i * 3] + Math.abs(turn[i * 9 + k * 3 + 1]) * half[i * 3 + 1] + Math.abs(turn[i * 9 + k * 3 + 2]) * half[i * 3 + 2]; lo[i * 3 + k] = place[i * 3 + k] - r; hi[i * 3 + k] = place[i * 3 + k] + r; }
    const x0 = Math.floor(lo[i * 3] / CELL), x1 = Math.floor(hi[i * 3] / CELL), z0 = Math.floor(lo[i * 3 + 2] / CELL), z1 = Math.floor(hi[i * 3 + 2] / CELL);
    if ((x1 - x0 + 1) * (z1 - z0 + 1) > BIG) { this.big.push(i); return; }
    for (let x = x0; x <= x1; x++) for (let z = z0; z <= z1; z++) { const key = x * 65536 + z; const field = this.grid.get(key); if (field) field.push(i); else this.grid.set(key, [i]); }
  }
  // Gives a body a new place (platforms that move). It is asked for everywhere from then on.
  shift(i, x, y, z) {
    if (!this.loose) this.loose = new Set();
    if (!this.loose.has(i)) { this.loose.add(i); for (const field of this.grid.values()) { const at = field.indexOf(i); if (at >= 0) field.splice(at, 1); } if (!this.big.includes(i)) this.big.push(i); }
    const to = [x, y, z]; for (let k = 0; k < 3; k++) { const d = to[k] - this.place[i * 3 + k]; this.place[i * 3 + k] = to[k]; this.lo[i * 3 + k] += d; this.hi[i * 3 + k] += d; }
  }
  // Calls each(i) once for every body whose box touches the given one.
  near(x0, y0, z0, x1, y1, z1, each) {
    const { lo, hi, seen } = this, turn = ++this.asked, ask = (i) => { if (seen[i] === turn) return; seen[i] = turn; const a = i * 3; if (lo[a] <= x1 && hi[a] >= x0 && lo[a + 1] <= y1 && hi[a + 1] >= y0 && lo[a + 2] <= z1 && hi[a + 2] >= z0) each(i); };
    for (const i of this.big) ask(i);
    for (let x = Math.floor(x0 / CELL), xe = Math.floor(x1 / CELL); x <= xe; x++) for (let z = Math.floor(z0 / CELL), ze = Math.floor(z1 / CELL); z <= ze; z++) { const field = this.grid.get(x * 65536 + z); if (field) for (const i of field) ask(i); }
  }

  ray(from, to) {
    const dx = to[0] - from[0], dy = to[1] - from[1], dz = to[2] - from[2];
    let best = null;
    const test = (i) => {
      const t = this.rayPart(i, from[0], from[1], from[2], dx, dy, dz);
      if (t >= 0 && t <= 1 && (!best || t < best.t)) best = { t, part: this.part[i], body: i, n: this.outside(i) };
    };
    // long rays go field by field, short ones at once
    const long = Math.hypot(dx, dz), steps = Math.max(1, Math.ceil(long / 48));
    for (let s = 0; s < steps; s++) {
      const a = s / steps, b = (s + 1) / steps, xa = from[0] + dx * a, xb = from[0] + dx * b, ya = from[1] + dy * a, yb = from[1] + dy * b, za = from[2] + dz * a, zb = from[2] + dz * b;
      this.near(Math.min(xa, xb), Math.min(ya, yb), Math.min(za, zb), Math.max(xa, xb), Math.max(ya, yb), Math.max(za, zb), test);
      if (best && best.t <= b) break;
    }
    if (this.land) {
      const all = Math.hypot(dx, dy, dz), n = Math.min(400, Math.ceil(all / 1.5)), end = best ? best.t : 1;
      let last = this.land.solidAt(from[0], from[1], from[2]);
      for (let s = 1; s <= n; s++) {
        const t = s / n;
        if (t > end + 1 / n) break;
        const now = this.land.solidAt(from[0] + dx * t, from[1] + dy * t, from[2] + dz * t);
        if (now >= 0.5 && last < 0.5) { const at = t - ((now - 0.5) / (now - last)) / n; if (!best || at < best.t) best = { t: at, part: -1, body: -1, n: this.slope(from[0] + dx * at, from[1] + dy * at, from[2] + dz * at) }; break; }
        last = now;
      }
    }
    return best;
  }
  slope(x, y, z) { const { land } = this, e = 1.5, n = [land.solidAt(x - e, y, z) - land.solidAt(x + e, y, z), land.solidAt(x, y - e, z) - land.solidAt(x, y + e, z), land.solidAt(x, y, z - e) - land.solidAt(x, y, z + e)], l = Math.hypot(...n) || 1; return n.map((v) => v / l); }

  floor(x, y, z, up = 1.5, down = 60, land = true) { // land false: only parts
    const top = y + up;
    let best = null;
    this.near(x, y - down, z, x, top, z, (i) => {
      const t = this.rayPart(i, x, top, z, 0, -(up + down), 0);
      if (t < 0 || t > 1) return;
      const at = top - t * (up + down);
      if (!best || at > best.y) { const n = this.outside(i); if (n[1] > 0.3) best = { y: at, part: this.part[i], body: i, n }; }
    });
    if (land && this.land) {
      const g = this.land.groundBelow(x, top, z);
      if (g && g.y > y - down && g.y < top - 0.001 && (!best || g.y > best.y)) best = { y: g.y, part: -1, body: -1, n: null, material: g.material };
    }
    return best;
  }

  // One ray against one part. Gives the way to the entry (0 to 1), a negative number when it starts inside, 2 when it misses. The normal lies in N.
  rayPart(i, ox, oy, oz, dx, dy, dz) {
    const { place, turn, half } = this, a = i * 3, b = i * 9, R = turn, px = ox - place[a], py = oy - place[a + 1], pz = oz - place[a + 2];
    const x = R[b] * px + R[b + 3] * py + R[b + 6] * pz, y = R[b + 1] * px + R[b + 4] * py + R[b + 7] * pz, z = R[b + 2] * px + R[b + 5] * py + R[b + 8] * pz;
    const u = R[b] * dx + R[b + 3] * dy + R[b + 6] * dz, v = R[b + 1] * dx + R[b + 4] * dy + R[b + 7] * dz, w = R[b + 2] * dx + R[b + 5] * dy + R[b + 8] * dz, hx = half[a], hy = half[a + 1], hz = half[a + 2], kind = this.kind[i];
    let enter = -Infinity, leave = Infinity;
    if (kind === 4) {
      const r = hx * hx, A = u * u + v * v + w * w, B = x * u + y * v + z * w, C = x * x + y * y + z * z - r, D = B * B - A * C;
      if (D < 0) return 2;
      const t = (-B - Math.sqrt(D)) / A; if (t < 0) return C < 0 ? -1 : 2;
      N[0] = x + u * t; N[1] = y + v * t; N[2] = z + w * t; return t;
    }
    // all other bodies are the common inside of planes (nx, ny, nz) * p <= d; a cylinder has a round one as well
    const clip = (nx, ny, nz, d) => { const speed = nx * u + ny * v + nz * w, far = d - (nx * x + ny * y + nz * z); if (Math.abs(speed) < 1e-12) { if (far < 0) leave = -Infinity; return; } const t = far / speed; if (speed < 0) { if (t > enter) { enter = t; N[0] = nx; N[1] = ny; N[2] = nz; } } else if (t < leave) leave = t; };
    clip(1, 0, 0, hx); clip(-1, 0, 0, hx);
    if (kind === 3) {
      const A = v * v + w * w, B = y * v + z * w, C = y * y + z * z - hy * hy, D = B * B - A * C;
      if (A < 1e-12) { if (C > 0) return 2; } else { if (D < 0) return 2; const t = (-B - Math.sqrt(D)) / A; if (t > enter) { enter = t; N[0] = 0; N[1] = y + v * t; N[2] = z + w * t; } leave = Math.min(leave, (-B + Math.sqrt(D)) / A); }
    } else {
      clip(0, 1, 0, hy); clip(0, -1, 0, hy); clip(0, 0, 1, hz); clip(0, 0, -1, hz);
      if (kind === 1) { const l = Math.hypot(hy, hz); clip(0, hz / l, -hy / l, 0); }
      else if (kind === 2) { const l = Math.hypot(hy, hz), m = Math.hypot(hy, hx); clip(0, hz / l, hy / l, 0); clip(-hy / m, hx / m, 0, 0); }
    }
    return enter > leave || leave < 0 ? 2 : enter < 0 ? -1 : enter;
  }
  outside(i) { const R = this.turn, b = i * 9, l = Math.hypot(N[0], N[1], N[2]) || 1, x = N[0] / l, y = N[1] / l, z = N[2] / l; return [R[b] * x + R[b + 1] * y + R[b + 2] * z, R[b + 3] * x + R[b + 4] * y + R[b + 5] * z, R[b + 6] * x + R[b + 7] * y + R[b + 8] * z]; }

  // Moves a ball out of what it touches. hit(part, nx, ny, nz, body) is told every contact. walls: leave floors to the feet.
  push(p, radius, hit = null, walls = false) {
    let touched = false;
    this.near(p[0] - radius, p[1] - radius, p[2] - radius, p[0] + radius, p[1] + radius, p[2] + radius, (i) => {
      const depth = this.nearest(i, p[0], p[1], p[2], radius);
      if (depth <= 0) return;
      const n = this.outside(i);
      if (walls && n[1] > 0.7) return;
      touched = true;
      let push = depth;
      if (walls && Math.abs(n[1]) < 0.7) { const flat = Math.hypot(n[0], n[2]) || 1; push = depth / flat; p[0] += (n[0] / flat) * push * flat; p[2] += (n[2] / flat) * push * flat; } // a wall never lifts
      else { p[0] += n[0] * push; p[1] += n[1] * push; p[2] += n[2] * push; }
      if (hit) hit(this.part[i], n[0], n[1], n[2], i);
    });
    return touched;
  }
  // How deep a ball sticks in a part (0 or less: not at all); the way out lies in N.
  nearest(i, ox, oy, oz, radius) {
    const { place, turn, half } = this, a = i * 3, b = i * 9, R = turn, px = ox - place[a], py = oy - place[a + 1], pz = oz - place[a + 2], hx = half[a], hy = half[a + 1], hz = half[a + 2], kind = this.kind[i];
    const x = R[b] * px + R[b + 3] * py + R[b + 6] * pz, y = R[b + 1] * px + R[b + 4] * py + R[b + 7] * pz, z = R[b + 2] * px + R[b + 5] * py + R[b + 8] * pz;
    if (kind === 4) { const l = Math.hypot(x, y, z) || 1e-6; N[0] = x; N[1] = y; N[2] = z; return hx + radius - l; }
    if (kind === 3) {
      const r = Math.hypot(y, z) || 1e-6, cx = Math.max(-hx, Math.min(hx, x)), k = Math.min(1, hy / r);
      if (cx === x && k === 1) { const side = hy - r, end = hx - Math.abs(x); if (side < end) { N[0] = 0; N[1] = y; N[2] = z; return side + radius; } N[0] = Math.sign(x) || 1; N[1] = N[2] = 0; return end + radius; }
      N[0] = x - cx; N[1] = y - y * k; N[2] = z - z * k; return radius - Math.hypot(N[0], N[1], N[2]);
    }
    P[0] = Math.max(-hx, Math.min(hx, x)); P[1] = Math.max(-hy, Math.min(hy, y)); P[2] = Math.max(-hz, Math.min(hz, z));
    if (kind === 1 || kind === 2) {
      const l = Math.hypot(hy, hz), m = Math.hypot(hy, hx), planes = kind === 1 ? [[0, hz / l, -hy / l]] : [[0, hz / l, hy / l], [-hy / m, hx / m, 0]];
      let inside = P[0] === x && P[1] === y && P[2] === z, least = Infinity, way = null;
      for (let round = 0; round < 3; round++) for (const n of planes) { const d = P[0] * n[0] + P[1] * n[1] + P[2] * n[2]; if (d > 1e-9) { P[0] = Math.max(-hx, Math.min(hx, P[0] - n[0] * d)); P[1] = Math.max(-hy, Math.min(hy, P[1] - n[1] * d)); P[2] = Math.max(-hz, Math.min(hz, P[2] - n[2] * d)); inside = false; } else if (inside && -d < least) { least = -d; way = n; } }
      if (inside) { const boxes = [[hx - Math.abs(x), [Math.sign(x) || 1, 0, 0]], [hy + y, [0, -1, 0]], [hz - Math.abs(z), [0, 0, Math.sign(z) || 1]]]; for (const [d, n] of boxes) if (d < least) { least = d; way = n; } [N[0], N[1], N[2]] = way; return least + radius; }
    } else if (P[0] === x && P[1] === y && P[2] === z) { // the middle is inside: out through the nearest side
      const dx = hx - Math.abs(x), dy = hy - Math.abs(y), dz = hz - Math.abs(z); N[0] = N[1] = N[2] = 0;
      if (dx <= dy && dx <= dz) { N[0] = Math.sign(x) || 1; return dx + radius; }
      if (dy <= dz) { N[1] = Math.sign(y) || 1; return dy + radius; }
      N[2] = Math.sign(z) || 1; return dz + radius;
    }
    N[0] = x - P[0]; N[1] = y - P[1]; N[2] = z - P[2];
    return radius - Math.hypot(N[0], N[1], N[2]);
  }
}
