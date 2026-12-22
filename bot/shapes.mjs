/**
 * Pure geometry for bot formations. Every function returns points as [x, z] offsets in blocks:
 * +x is east (right on screen), +z is south (down on screen) for a viewer who stands in the south and looks north.
 */

const TAU = Math.PI * 2;

function sampleStrokes(strokes, count) {
  const parts = [];
  let total = 0;
  for (const stroke of strokes) {
    for (let i = 1; i < stroke.length; i++) {
      const length = Math.hypot(stroke[i][0] - stroke[i - 1][0], stroke[i][1] - stroke[i - 1][1]);
      parts.push({ a: stroke[i - 1], b: stroke[i], from: total, length });
      total += length;
    }
  }
  const closed = strokes.length === 1 && samePoint(strokes[0][0], strokes[0].at(-1));
  const gap = count > 1 ? total / (closed ? count : count - 1) : 0;
  return Array.from({ length: count }, (_, k) => {
    const at = Math.min(k * gap, total - 1e-9);
    const p = parts.find((q) => at < q.from + q.length) || parts.at(-1);
    const t = p.length ? (at - p.from) / p.length : 0;
    return [p.a[0] + (p.b[0] - p.a[0]) * t, p.a[1] + (p.b[1] - p.a[1]) * t];
  });
}

/** Evenly spread points over strokes that touch or cross: k-means over a dense sampling, snapped back to the strokes. */
function spreadOverStrokes(strokes, count) {
  const dense = strokes.flatMap((stroke) => sampleStrokes([stroke], Math.max(2, Math.round(strokeLength(stroke) * 160))));
  const far = (p, q) => (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2;
  const nearest = (p, list) => list.reduce((best, q, i) => (far(p, q) < far(p, list[best]) ? i : best), 0);
  let picked = [strokes[0][0]];
  while (picked.length < count) {
    const gap = dense.map((p) => Math.min(...picked.map((q) => far(p, q))));
    picked.push(dense[gap.indexOf(Math.max(...gap))]);
  }
  for (let round = 0; round < 30; round++) {
    const sums = picked.map(() => [0, 0, 0]);
    for (const p of dense) {
      const s = sums[nearest(p, picked)];
      s[0] += p[0]; s[1] += p[1]; s[2] += 1;
    }
    picked = picked.map((p, i) => (sums[i][2] ? dense[nearest([sums[i][0] / sums[i][2], sums[i][1] / sums[i][2]], dense)] : p));
  }
  return picked;
}

const strokeLength = (stroke) => stroke.slice(1).reduce((sum, p, i) => sum + Math.hypot(p[0] - stroke[i][0], p[1] - stroke[i][1]), 0);

const samePoint = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-6;

function arc(cx, cy, r, from, to, steps = 24) {
  return Array.from({ length: steps + 1 }, (_, i) => {
    const a = ((from + ((to - from) * i) / steps) * Math.PI) / 180;
    return [cx + Math.cos(a) * r, cy + Math.sin(a) * r];
  });
}

// Digit strokes inside a box one unit high; y grows downwards.
const DIGITS = {
  1: [[[-0.18, -0.3], [0, -0.5], [0, 0.5]]],
  2: [[...arc(0, -0.22, 0.28, -170, 35), [-0.3, 0.5], [0.32, 0.5]]],
  3: [[...arc(0, -0.25, 0.25, -160, 90), ...arc(0, 0.25, 0.25, -90, 160)]],
  4: [[[0.14, 0.5], [0.14, -0.5], [-0.36, 0.2], [0.36, 0.2]]],
};

function heart(count) {
  const outline = Array.from({ length: 721 }, (_, i) => {
    const t = Math.PI + (i / 720) * TAU; // start at the lower tip so one bot always marks it
    return [16 * Math.sin(t) ** 3, -(13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t))];
  });
  const ys = outline.map((p) => p[1]);
  const [low, high] = [Math.min(...ys), Math.max(...ys)];
  const unit = outline.map(([x, y]) => [x / (high - low), (y - (low + high) / 2) / (high - low)]);
  return sampleStrokes([unit], count);
}

function snowflake(count) {
  const points = [[0, 0]];
  for (let k = 0; points.length < count; k++) {
    const ring = Math.floor(k / 6) + 1;
    const a = ((k % 6) * TAU) / 6 - Math.PI / 2;
    points.push([Math.cos(a) * ring, Math.sin(a) * ring]);
  }
  const rings = Math.max(1, Math.ceil((count - 1) / 6));
  return points.slice(0, count).map(([x, y]) => [x / (2 * rings), y / (2 * rings)]);
}

export const SHAPES = ["line", "rows", "circle", "heart", "snowflake", "digit"];

/** Points of a formation. size = height of the shape in blocks (width for a line, diameter for a circle). */
export function shapePoints({ shape, count, size = 8, digit = 1, rows = 2, rotate = 0 }) {
  let unit;
  if (shape === "line") unit = sampleStrokes([[[-0.5, 0], [0.5, 0]]], count);
  else if (shape === "rows") {
    const per = Math.ceil(count / rows);
    const step = per > 1 ? 1 / (per - 1) : 0;
    unit = Array.from({ length: count }, (_, i) => [(i % per) * step - 0.5, Math.floor(i / per) * Math.max(step, 1.5 / size)]);
  } else if (shape === "circle") {
    unit = Array.from({ length: count }, (_, i) => [Math.sin((i / count) * TAU) / 2, Math.cos((i / count) * TAU) / 2]);
  } else if (shape === "heart") unit = heart(count);
  else if (shape === "snowflake") unit = snowflake(count);
  else if (shape === "digit") {
    if (!DIGITS[digit]) throw new Error(`No strokes for digit "${digit}"; use 1, 2, 3 or 4.`);
    unit = spreadOverStrokes(DIGITS[digit], count);
  } else throw new Error(`Unknown shape "${shape}"; use one of ${SHAPES.join(", ")}.`);
  const [c, s] = [Math.cos((rotate * Math.PI) / 180), Math.sin((rotate * Math.PI) / 180)];
  return unit.map(([x, y]) => [round((x * c - y * s) * size), round((x * s + y * c) * size)]);
}

const round = (v) => Math.round(v * 100) / 100;

/** Smallest distance between two targets: below about 0.8 blocks players overlap and the shape turns to mush. */
export function minSpacing(points) {
  let best = Infinity;
  for (let i = 0; i < points.length; i++) {
    for (let j = 0; j < i; j++) best = Math.min(best, Math.hypot(points[i][0] - points[j][0], points[i][1] - points[j][1]));
  }
  return points.length > 1 ? round(best) : Infinity;
}

/** Give every walker one target: greedy nearest pairs, then swaps while a swap shortens the total walk. */
export function assignTargets(starts, targets) {
  const result = new Array(starts.length).fill(-1);
  const cost = (i, j) => (starts[i][0] - targets[j][0]) ** 2 + (starts[i][1] - targets[j][1]) ** 2;
  const pairs = starts.flatMap((_, i) => targets.map((__, j) => [cost(i, j), i, j])).sort((a, b) => a[0] - b[0]);
  const taken = new Set();
  for (const [, i, j] of pairs) {
    if (result[i] < 0 && !taken.has(j)) { result[i] = j; taken.add(j); }
  }
  for (let changed = true, rounds = 0; changed && rounds < 50; rounds++) {
    changed = false;
    for (let a = 0; a < result.length; a++) {
      for (let b = 0; b < a; b++) {
        if (cost(a, result[b]) + cost(b, result[a]) + 1e-9 < cost(a, result[a]) + cost(b, result[b])) {
          [result[a], result[b]] = [result[b], result[a]];
          changed = true;
        }
      }
    }
  }
  return result;
}

/** Way points around a round obstacle [x, z, radius] when the straight line would cross it; else none. */
export function detour(from, to, [x, z, radius]) {
  const [dx, dz] = [to[0] - from[0], to[1] - from[1]];
  const length = dx * dx + dz * dz || 1;
  const t = Math.max(0, Math.min(1, ((x - from[0]) * dx + (z - from[1]) * dz) / length));
  if (Math.hypot(from[0] + dx * t - x, from[1] + dz * t - z) >= radius) return [];
  const angle = (p) => Math.atan2(p[1] - z, p[0] - x);
  const turn = ((angle(to) - angle(from) + 3 * Math.PI) % TAU) - Math.PI; // the short way round
  const steps = Math.ceil(Math.abs(turn) / (Math.PI / 8));
  const lane = (radius + 0.5) / Math.cos(Math.PI / 16); // the chord between two points stays outside too
  return Array.from({ length: Math.max(0, steps - 1) }, (_, i) => {
    const a = angle(from) + (turn * (i + 1)) / steps;
    return [round(x + Math.cos(a) * lane), round(z + Math.sin(a) * lane)];
  });
}

/** Text picture of a formation, for --check. */
export function drawPoints(points, scale = 1) {
  const cells = points.map(([x, z]) => [Math.round(x * 2 * scale), Math.round(z * scale)]);
  const xs = cells.map((c) => c[0]);
  const zs = cells.map((c) => c[1]);
  const [x0, z0] = [Math.min(...xs), Math.min(...zs)];
  const grid = Array.from({ length: Math.max(...zs) - z0 + 1 }, () => new Array(Math.max(...xs) - x0 + 1).fill(" "));
  for (const [x, z] of cells) grid[z - z0][x - x0] = "o";
  return grid.map((row) => row.join("").trimEnd()).join("\n");
}
