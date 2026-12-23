// How particles of Roblox are born and fly. Runs in Node and in the browser page.
// Rules (measured by others in Studio, written anew here): speed is halved every 1/Drag seconds, so a particle goes about
// 1.44 x Speed / Drag studs; SpreadAngle X turns inside the plane of the upper side and the right side, Y leans out of it;
// a Rate above 400 counts as 400. Sphere and Cylinder send particles away from their middle (or inward), Box and Disc along Dir;
// a Disc fills the whole height of its part, with style Surface only its rim.
import { add, chance, clamp, curve, frameOf, long, range, times, unit } from "./numbers.mjs";

const DEGREE = Math.PI / 180;

// Where a moving effect is at time t: straight way of the stage from "from" to "to" between t0 and t1.
export function wayAt(move, t) {
  if (!move) return [0, 0, 0];
  const k = clamp((t - move.t0) / Math.max(move.t1 - move.t0, 1e-6));
  const at = [0, 1, 2].map((i) => move.from[i] + (move.to[i] - move.from[i]) * k);
  if (move.arc) at[1] += move.arc * 4 * k * (1 - k);
  return at;
}

export const timesOf = (layer) => (Array.isArray(layer.At) ? layer.At : [layer.At ?? 0]);

// Particles alive at one moment at most, for counting (bursts overlap when they live long enough).
export function births(layer, end = 60) {
  if (layer.Emit !== undefined) return timesOf(layer).flatMap((at) => Array.from({ length: layer.Emit }, () => at));
  const from = timesOf(layer)[0], until = Math.min(from + (layer.Duration ?? end), end), list = [];
  for (let t = from; t < until; t += 1 / Math.min(layer.Rate ?? 20, 400)) list.push(t);
  return list;
}

// All particles of one layer. seed fixes the chance, end cuts endless streams, move is the way of a riding emitter.
export function bear(layer, seed, { end = 60, move } = {}) {
  const next = chance(seed), born = births(layer, end), n = born.length;
  const { d, side, up } = frameOf(layer.Dir ?? [0, 1, 0]);
  const spread = layer.SpreadAngle ?? [0, 0], sx = Math.min(spread[0], 180) * DEGREE, sy = Math.min(spread[1], 180) * DEGREE;
  const lean = Math.sin(Math.min(sy, Math.PI / 2)), back = Math.max(0, sy - Math.PI / 2) / Math.PI;
  const life = range(layer.Lifetime, [5, 10]), speed = range(layer.Speed, [5, 5]);
  const turns = range(layer.Rotation), spins = range(layer.RotSpeed);
  const place = layer.Offset ?? [0, 0, 0];
  const list = [];
  for (let i = 0; i < n; i++) {
    const w = next.between(-1, 1) * sx, z = next.between(-1, 1) * lean;
    const flat = Math.sqrt(Math.max(0, 1 - z * z)) * (next() < back ? -1 : 1);
    let way = add(add(times(d, Math.cos(w) * flat), side, Math.sin(w) * flat), up, z);
    let at = place;
    const shape = layer.Shape;
    if (shape) {
      const half = times(shape.size, 0.5);
      let out;
      if (shape.type === "Sphere") {
        out = unit([gauss(next), gauss(next), gauss(next)]);
        at = add(at, [out[0] * half[0], out[1] * half[1], out[2] * half[2]], shape.style === "Surface" ? 1 : Math.cbrt(next()));
      } else if (shape.type === "Box") {
        at = add(at, [next.between(-1, 1) * half[0], next.between(-1, 1) * half[1], next.between(-1, 1) * half[2]]);
      } else {
        // Disc: all go along Dir. Cylinder: away from its round side, and from its two flat ends as often as their area says.
        const r = (half[0] + half[2]) / 2, end = shape.type === "Cylinder" && next() < r / (r + 2 * half[1]) ? (next() < 0.5 ? -1 : 1) : 0;
        const a = next() * 2 * Math.PI, q = shape.style === "Surface" && !end ? 1 : Math.sqrt(next());
        out = end ? [0, end, 0] : [Math.cos(a), 0, Math.sin(a)];
        at = add(at, [Math.cos(a) * half[0] * q, end ? end * half[1] : next.between(-1, 1) * half[1], Math.sin(a) * half[2] * q]);
      }
      if (out && shape.type !== "Disc") way = times(out, shape.inout === "Inward" ? -1 : 1);
    }
    if (move && layer.Rides) at = add(at, wayAt(move, born[i])); // born where the moving thing is
    list.push({
      born: born[i], life: next.between(life[0], life[1]), at, velocity: times(way, next.between(speed[0], speed[1])),
      turn: next.between(turns[0], turns[1]), spin: next.between(spins[0], spins[1]),
      spreads: [next.between(-1, 1), next.between(-1, 1), next.between(-1, 1)], pick: next.whole(0, 1000),
    });
  }
  return list;
}

function gauss(next) {
  return Math.sqrt(-2 * Math.log(Math.max(next(), 1e-9))) * Math.cos(2 * Math.PI * next());
}

// Place, speed and looks of one particle at time t, or null when it does not live.
export function atTime(layer, one, t, move) {
  const age = t - one.born;
  if (age < 0 || age >= one.life) return null;
  const pull = layer.Acceleration ?? [0, 0, 0], k = (layer.Drag ?? 0) * Math.LN2;
  let velocity, at;
  if (Math.abs(k) > 1e-6) {
    const fade = Math.exp(-k * age), rest = times(pull, 1 / k), start = [one.velocity[0] - rest[0], one.velocity[1] - rest[1], one.velocity[2] - rest[2]];
    velocity = add(times(start, fade), rest);
    at = add(add(one.at, start, (1 - fade) / k), rest, age);
  } else {
    velocity = add(one.velocity, pull, age);
    at = add(add(one.at, one.velocity, age), pull, 0.5 * age * age);
  }
  if (layer.LockedToPart && move && layer.Rides) {
    const now = wayAt(move, t), then = wayAt(move, one.born);
    at = add(at, [now[0] - then[0], now[1] - then[1], now[2] - then[2]]);
  }
  const f = age / one.life;
  return {
    f, at, velocity, speed: long(velocity),
    radius: Math.max(0, curve(layer.Radius, f, one.spreads[0], 1)),
    alpha: 1 - clamp(curve(layer.Transparency, f, one.spreads[1], 0)),
    squash: curve(layer.Squash, f, one.spreads[2], 0),
    turn: one.turn + one.spin * age,
  };
}

// Width and height factors of Squash: above 0 slim and tall, below 0 wide and flat.
export const squashed = (s) => (s <= 0 ? [1 - s, 1 / (1 - s)] : [1 / (1 + s), 1 + s]);

// Pieces: solid chips that fly by a throw formula and lie on the ground until they shrink away. No physics of the engine.
export function throwPieces(layer, seed) {
  const next = chance(seed), list = [];
  const out = range(layer.Out, [6, 14]), up = range(layer.Up, [14, 26]), size = range(layer.Piece, [0.3, 0.6]), life = range(layer.Lifetime, [0.8, 1.2]);
  const place = layer.Offset ?? [0, 0, 0];
  for (let i = 0; i < layer.Count; i++) {
    const w = (2 * Math.PI * (i + next.between(-0.35, 0.35))) / layer.Count;
    list.push({
      way: [Math.cos(w), 0, Math.sin(w)], out: next.between(out[0], out[1]), up: next.between(up[0], up[1]), size: next.between(size[0], size[1]),
      from: add(place, [Math.cos(w), 0, Math.sin(w)], layer.Start ?? 0.5), axis: unit([gauss(next), gauss(next), gauss(next)]),
      turn: next() * 360, spin: next.between(230, 690), life: next.between(life[0], life[1]), pick: i,
    });
  }
  return list;
}

// floor = height of the ground, measured from the place of the effect.
export function pieceAt(layer, one, t, floor = 0) {
  const age = t - timesOf(layer)[0];
  if (age < 0 || age >= one.life) return null;
  const g = layer.Gravity ?? 196.2, low = floor + one.size / 2, high = one.from[1];
  if (g <= 0) return { at: add(add(one.from, one.way, one.out * age), [0, 1, 0], one.up * age), turn: one.turn + one.spin * age, size: one.size * clamp(Math.min(age / 0.12, (one.life - age) / 0.25), 0.01, 1) };
  const lands = (one.up + Math.sqrt(one.up * one.up + 2 * g * Math.max(high - low, 0))) / g, a = Math.min(age, lands);
  const at = add(one.from, one.way, one.out * a);
  at[1] = Math.max(low, high + one.up * a - 0.5 * g * a * a);
  return { at, turn: one.turn + one.spin * a, size: one.size * clamp((one.life - age) / 0.22, 0.01, 1) };
}
