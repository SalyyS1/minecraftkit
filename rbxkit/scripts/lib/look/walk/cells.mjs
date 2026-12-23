// Which lamps reach which corner of the world: a net of cubes, each with the numbers of at most 16 lamps, the strongest first.
// The picture then asks only those, so a street with 200 lamps costs no more than one with ten. No imports, no browser.
//
//   const { data, lo, count, size } = lampCells(lamps)      data: 16 bytes a cube, number of the lamp + 1, 0 = none
export function lampCells(lamps, most = 60000) {
  if (!lamps.length) return { data: new Uint8Array(16), lo: [0, -1e6, 0], count: [1, 1, 1], size: 1 };
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (const l of lamps) for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], l.p[k] - l.range); hi[k] = Math.max(hi[k], l.p[k] + l.range); }
  let size = 8, count;
  for (;;) { count = lo.map((v, k) => Math.max(1, Math.ceil((hi[k] - v) / size))); if (count[0] * count[1] * count[2] <= most) break; size *= 1.25; }
  const cells = count[0] * count[1] * count[2], data = new Uint8Array(cells * 16), power = new Float32Array(cells * 16);
  lamps.forEach((l, n) => {
    if (n > 254) return;
    const from = lo.map((v, k) => Math.max(0, Math.floor((l.p[k] - l.range - v) / size))), to = lo.map((v, k) => Math.min(count[k] - 1, Math.floor((l.p[k] + l.range - v) / size))), strong = Math.max(...l.color);
    for (let y = from[1]; y <= to[1]; y++) for (let z = from[2]; z <= to[2]; z++) for (let x = from[0]; x <= to[0]; x++) {
      const cell = [x, y, z]; let d2 = 0;
      for (let k = 0; k < 3; k++) { const a = lo[k] + cell[k] * size, d = Math.max(a - l.p[k], 0, l.p[k] - a - size); d2 += d * d; }
      if (d2 >= l.range * l.range) continue;
      const w = strong * (1.02 - Math.sqrt(d2) / l.range), o = (x + count[0] * (z + count[2] * y)) * 16;
      for (let i = 0; i < 16; i++) if (w > power[o + i]) { data.copyWithin(o + i + 1, o + i, o + 15); power.copyWithin(o + i + 1, o + i, o + 15); data[o + i] = n + 1; power[o + i] = w; break; }
    }
  });
  return { data, lo, count, size };
}
