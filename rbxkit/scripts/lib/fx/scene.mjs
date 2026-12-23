// From an effect of data/effects.json to things that can be drawn: quads, bands, solid sides, lights, tints.
// The same list feeds the drawing in Node (draw.mjs) and the page in the browser (page-gl.mjs), so both show the same.
// Every curve runs from 0 to 1 over the life of its thing, as in Roblox. Colours are 0 to 255 in the file, 0 to 1 here.
import { atTime, bear, pieceAt, squashed, throwPieces, timesOf, wayAt } from "./fly.mjs";
import { add, chance, clamp, colourAt, cross, curve, dot, frameOf, lerp, long, mix, sub, times, turn, unit } from "./numbers.mjs";
import { block, cameras, placeOf, round, still } from "./stage.mjs";
import { PICTURES } from "./pictures.mjs";

export { cameras };
export const endless = (layer) => layer.class === "ParticleEmitter" ? layer.Rate !== undefined && layer.Duration === undefined : layer.Lifetime === undefined || layer.Repeat === true;

// Life of a thing that is no particle: { f } from 0 to 1, or null when it is not there.
export function lifeAt(layer, t) {
  for (const at of timesOf(layer).toReversed?.() ?? timesOf(layer).slice().reverse()) { // the latest start counts
    const age = t - at;
    if (age < 0 || (layer.Until !== undefined && t >= layer.Until)) continue;
    if (layer.Lifetime === undefined) return { f: layer.Arrive ? clamp(age / layer.Arrive) : 0, age }; // stays until it is stopped
    if (layer.Repeat) return { f: (age / layer.Lifetime) % 1, age };
    if (age < layer.Lifetime) return { f: age / layer.Lifetime, age };
  }
  return null;
}

export function prepare(effect, { seed = 7, end = effect.time } = {}) {
  const stage = Object.assign({}, effect.stage), origin = placeOf(stage);
  if (effect.travel) stage.move = { from: [0, 0, 0], to: sub(stage.to ?? [0, 3, -12], origin), t0: 0, t1: effect.travel, arc: effect.arc ?? 0 };
  const layers = effect.layers.map((layer, i) => {
    const own = { layer, order: (layer.ZOffset ?? 0) - (isFlat(layer) ? 5 : 0) + i * 1e-4 };
    if (layer.class === "ParticleEmitter") own.particles = bear(layer, seed * 100 + i, { end, move: stage.move });
    if (layer.class === "Pieces") own.pieces = throwPieces(layer, seed * 100 + 50 + i);
    if (layer.class === "Cracks") own.cracks = crackLines(layer, seed + i);
    if (layer.class === "Bolt") own.bolt = boltLines(layer, seed + i);
    return own;
  });
  return { effect, stage, layers: layers.sort((a, b) => a.order - b.order), origin };
}
const isFlat = (layer) => ["Ring", "Disc", "Cracks"].includes(layer.class) || (layer.Orientation === "VelocityPerpendicular" && (layer.Dir?.[1] ?? 1) > 0.9);

// Uneven dark lines on the ground: arms of three straight pieces each. The same seed gives the same cracks.
export function crackLines(layer, seed) {
  const next = chance(seed), lines = [];
  for (let i = 0; i < layer.Arms; i++) {
    let w = ((i + next.between(-0.28, 0.28)) / layer.Arms) * 2 * Math.PI, p = [0, 0], wide = layer.Width ?? 0.5;
    const reach = layer.Radius * next.between(0.62, 1);
    for (let k = 0; k < 3; k++) {
      w += next.between(-0.45, 0.45);
      const length = (reach / 3) * next.between(0.85, 1.15), q = [p[0] + Math.cos(w) * length, p[1] + Math.sin(w) * length];
      lines.push({ from: p, to: q, wide, late: k / 3 });
      p = q; wide *= 0.62;
    }
  }
  return lines;
}

// A zigzag of straight pieces between two places, with short branches. Values are parts of the way and studs across it.
export function boltLines(layer, seed) {
  const next = chance(seed), n = layer.Segments ?? 6, sway = layer.Sway ?? 1.6, points = [[0, 0, 0]], lines = [];
  for (let i = 1; i < n; i++) points.push([i / n + next.between(-0.05, 0.05), next.between(-sway, sway), next.between(-sway, sway)]);
  points.push([1, 0, 0]);
  for (let i = 0; i < n; i++) lines.push({ from: points[i], to: points[i + 1], wide: 1 });
  for (let i = 0; i < (layer.Branches ?? 2); i++) {
    const p = points[1 + Math.floor(((i + 0.5) / (layer.Branches ?? 2)) * (n - 1))], way = i % 2 ? 1 : -1;
    lines.push({ from: p, to: [p[0] + 0.7 / n, p[1] + way * sway * next.between(0.9, 1.5), p[2] + next.between(-1, 1) * sway * 0.6], wide: 0.5 });
  }
  return lines;
}

const place = (scene, value, t) => (value?.[0] === "to" ? add(place(scene, "to", t), value.slice(1)) : value === "to" ? sub(scene.stage.to ?? [0, 3, -12], scene.origin) : value === "ride" ? wayAt(scene.stage.move, t) : value ?? [0, 0, 0]);
const gone = (layer, scene, t) => layer.Rides && scene.stage.move && scene.effect.travel && t >= scene.stage.move.t1; // the flying thing has arrived

// Everything of the effect at time t. view: { eye, look } for things that turn to the camera. amb: light of the place, 1 by day.
export function frameAt(scene, t, view, { amb = 1, light = false } = {}) {
  const out = { faces: still(scene.stage, t), quads: [], bands: [], lights: [], tints: [], alive: 0 };
  const seen = unit(sub(view.look, view.eye)), right = unit(cross(seen, [0, 1, 0])), above = cross(right, seen);
  for (const own of scene.layers) {
    const x = own.layer;
    if (light && x.extra) continue;
    const o = x.Place === "to" ? add(scene.origin, place(scene, "to", t)) : scene.origin;
    const base = { bright: x.Brightness ?? 1, emission: x.LightEmission ?? 0, influence: x.LightInfluence ?? 0, zoff: x.ZOffset ?? 0, flat: isFlat(x) };
    if (x.class === "ParticleEmitter") {
      const list = [], fill = PICTURES[x.picture].fill; // Radius is what one sees; the picture has an empty border around it
      own.particles.forEach((one, i) => { if (light && i % 2) return; const p = atTime(x, one, t, scene.stage.move); if (p && p.radius > 0 && p.alpha > 0.004) list.push(p); });
      out.alive += list.length;
      for (const p of list) p.at = add(p.at, o);
      list.sort((a, b) => dot(sub(b.at, view.eye), seen) - dot(sub(a.at, view.eye), seen));
      for (const p of list) {
        const [sa, sb] = squashed(p.squash), w = (p.turn * Math.PI) / 180;
        const h = p.radius / fill; let ax = right, ay = above, soft = h * 0.8;
        if (x.Orientation === "VelocityParallel") {
          if (p.speed < 1e-3) continue;
          ax = times(p.velocity, 1 / p.speed); ay = cross(seen, ax); ay = long(ay) > 1e-3 ? unit(ay) : above; soft = 0;
        } else if (x.Orientation === "VelocityPerpendicular") {
          if (p.speed < 1e-4) continue;
          const f = frameOf(p.velocity); ax = f.side; ay = f.up; soft = 0;
        }
        const c = Math.cos(w), s = Math.sin(w);
        out.quads.push(Object.assign({}, base, { at: p.at, e1: times(add(times(ax, c), ay, s), h * sa), e2: times(add(times(ax, -s), ay, c), h * sb), picture: x.picture, colour: colourAt(x.Color, p.f), alpha: p.alpha, soft }));
      }
      continue;
    }
    if (x.class === "Pieces") {
      for (const one of own.pieces) {
        if (light && one.pick % 2) continue;
        const p = pieceAt(x, one, t, -o[1]);
        if (!p) continue;
        out.alive++;
        const colour = (Array.isArray(x.Color?.[0]) ? x.Color[one.pick % x.Color.length] : x.Color ?? [200, 200, 200]).map((c) => c * (x.Material === "Neon" ? 1 : amb));
        if (x.Sign === "plus") { // two crossed bars that turn slowly around the upright line
          for (const form of [[1, 0.32, 0.32], [0.32, 1, 0.32]]) block(out.faces, add(p.at, o), form.map((f) => f * p.size), colour, { who: 0, glow: 0.8, turns: [{ axis: [0, 1, 0], degrees: 65 + p.turn * 0.12 }] });
          continue;
        }
        block(out.faces, add(p.at, o), (x.Form ?? [1, 1, 1]).map((f) => f * p.size), colour, { who: 0, glow: x.Material === "Neon" ? 1.2 : 0, turns: [{ axis: one.axis, degrees: p.turn }] });
      }
      continue;
    }
    const life = lifeAt(x, t);
    if (!life || gone(x, scene, t)) continue;
    const { f, age } = life, alpha = 1 - clamp(curve(x.Transparency, f, 0, 0)), colour = colourAt(x.Color, f), at = add(add(o, place(scene, x.Offset, t)), x.Rides ? wayAt(scene.stage.move, t) : [0, 0, 0]);
    if (x.class === "PointLight") out.lights.push({ at, colour, bright: curve(x.Brightness, f, 0, 1), range: x.Range });
    else if (x.class === "Highlight") out.tints.push({ colour, alpha, who: x.on === "self" || scene.stage.on === "self" ? 1 : 2 });
    else if (x.class === "Ring" || x.class === "Disc") {
      out.alive++;
      const r = curve(x.Radius, f), wide = x.class === "Ring" ? Math.min(curve(x.Width, f, 0, 0.5), r) : r, arc = x.Angle ?? 360, n = Math.max(6, Math.round(arc / 7.5));
      const { side, up } = frameOf(x.Dir ?? [0, 1, 0]), left = [], other = [];
      for (let i = 0; i <= n; i++) {
        const w = (((i / n) * arc - arc / 2 + 90) * Math.PI) / 180, way = add(times(side, Math.cos(w)), up, -Math.sin(w));
        left.push(add(at, way, r - wide)); other.push(add(at, way, r));
      }
      out.bands.push(Object.assign({}, base, { left, right: other, picture: null, us: left.map(() => 0), colours: left.map(() => colour), alphas: left.map(() => alpha) }));
    } else if (x.class === "Ball") {
      out.alive++;
      const r = curve(x.Radius, f), rim = x.Material === "ForceField";
      out.quads.push(Object.assign({}, base, { at, e1: times(right, r), e2: times(above, r), picture: rim ? "_rim" : "_ball", colour, alpha, bright: (x.Brightness ?? 1) * (rim ? 1.6 : 1), emission: rim ? 0.5 : 0, soft: r * 0.5 }));
    } else if (x.class === "Box") {
      out.alive++;
      const half = x.Size.map((v) => (v * curve(x.Scale, f, 0, 1)) / 2);
      for (const [a, b, c] of [[0, 1, 2], [1, 2, 0], [2, 0, 1]]) for (const way of [1, -1]) {
        const axis = (i, v) => { const p = [0, 0, 0]; p[i] = v; return p; }, normal = axis(c, way), middle = add(at, axis(c, way * half[c]));
        if (dot(normal, sub(view.eye, middle)) <= 0) continue;
        out.quads.push(Object.assign({}, base, { at: middle, e1: axis(a, half[a]), e2: axis(b, half[b]), picture: "_flat", colour: colour.map((v) => v * (0.72 + 0.28 * Math.max(normal[1], 0)) * (x.Material === "Neon" ? 1 : amb)), alpha, soft: 0, zoff: 0.02 }));
      }
    } else if (x.class === "Beam") {
      const from = add(o, place(scene, x.From, t)), to = add(o, place(scene, x.To, t)), n = x.Segments ?? 10, w0 = curve(x.Width0, f, 0, 1), w1 = curve(x.Width1 ?? x.Width0, f, 0, 1);
      const reach = long(sub(to, from)), across = unit(cross(sub(to, from), sub(view.eye, mix(from, to, 0.5))));
      const band = Object.assign({}, base, { left: [], right: [], picture: x.picture ?? null, us: [], colours: [], alphas: [] });
      for (let i = 0; i <= n; i++) {
        const q = i / n, p = mix(from, to, q), w = lerp(w0, w1, q) / 2;
        band.left.push(add(p, across, -w)); band.right.push(add(p, across, w));
        band.us.push((q * reach) / (x.TextureLength ?? reach) - (x.TextureSpeed ?? 0) * age);
        band.colours.push(colourAt(x.Color, q)); band.alphas.push(alpha * (1 - clamp(curve(x.Fade, q, 0, 0))));
      }
      out.bands.push(band);
    } else if (x.class === "Arc") {
      const r = curve(x.Radius, f), wide = curve(x.Width, f, 0, 1), spin = curve(x.Turn, f, 0, 0), n = 28, band = Object.assign({}, base, { left: [], right: [], picture: null, us: [], colours: [], alphas: [] });
      const plane = frameOf(turn([0, 1, 0], [0, 0, 1], x.Tilt ?? 0)), ahead = [0, 0, -1], flat = unit(sub(ahead, times(plane.d, dot(ahead, plane.d)))), beside = cross(plane.d, flat);
      for (let i = 0; i <= n; i++) {
        const q = i / n, w = ((lerp(-0.5, 0.5, q) * x.Angle + spin) * Math.PI) / 180, way = add(times(flat, Math.cos(w)), beside, Math.sin(w)), half = (wide * (1 - Math.abs(2 * q - 1))) / 2;
        band.left.push(add(at, way, r - wide / 2 - half)); band.right.push(add(at, way, r - wide / 2 + half));
        band.us.push(q); band.colours.push(colourAt(x.Color, q)); band.alphas.push(alpha * (1 - clamp(curve(x.Fade, q, 0, 0))));
      }
      out.bands.push(band);
    } else if (x.class === "Bolt") {
      const from = add(o, place(scene, x.From, t)), to = add(o, place(scene, x.To, t)), way = sub(to, from), { side, up } = frameOf(way), wide = curve(x.Width, f, 0, 0.5);
      const spot = ([q, a, b]) => add(add(add(from, way, q), side, a), up, b);
      if (alpha > 0.05) for (const line of own.bolt) bar(out.faces, spot(line.from), spot(line.to), wide * line.wide, colour.map((c) => c * 255), 1.8 * (x.Brightness ?? 1) * alpha);
    } else if (x.class === "Cracks") {
      const shrink = 1 - clamp((f - 0.8) / 0.2), grown = clamp(age / 0.07);
      for (const line of own.cracks) if (grown > line.late && shrink > 0.02) {
        const a = [line.from[0], 0.04, line.from[1]], b = [line.to[0], 0.04, line.to[1]], middle = mix(a, b, 0.5), length = long(sub(b, a)) + line.wide * 0.4;
        block(out.faces, add(at, middle), [length, 0.08, line.wide * shrink], colour.map((c) => c * 255 * amb), { who: 0, turns: [{ axis: [0, 1, 0], degrees: (-Math.atan2(b[2] - a[2], b[0] - a[0]) * 180) / Math.PI }] });
      }
    } else if (x.class === "Crystals") {
      x.Crystals.forEach(([degrees, far, high, thick, lean], i) => {
        const q = age - i * (x.Stagger ?? 0);
        if (q < 0) return;
        out.alive++;
        const k = clamp(q / (x.Grow ?? 0.12)), grow = (1 - (1 - k) ** 3) * (1 + 0.14 * Math.sin(k * Math.PI)), w = (degrees * Math.PI) / 180, foot = add(at, [Math.cos(w) * far, -0.2, Math.sin(w) * far]);
        const h = high * grow, low = colourAt(x.Color, 0.25).map((c) => c * 255 * Math.max(amb, 0.8)), tip = colourAt(x.Color, 0.85).map((c) => c * 255 * Math.max(amb, 0.8));
        round(out.faces, foot, [[0, thick * 0.8], [h * 0.7, thick], [h, 0]], low, { sides: 4, who: 0, glow: 0, colours: [low, tip], turns: [{ axis: [0, 1, 0], degrees: degrees * 3 }, { axis: [Math.sin(w), 0, -Math.cos(w)], degrees: lean }] });
      });
    }
  }
  return out;
}

// A square bar between two places.
function bar(faces, a, b, wide, colour, glow) {
  const way = sub(b, a), middle = mix(a, b, 0.5), length = long(way), axis = cross([0, 1, 0], way), s = long(axis) / length, degrees = (Math.atan2(s, dot([0, 1, 0], way) / length) * 180) / Math.PI;
  block(faces, middle, [wide, length + wide * 0.5, wide], colour, { who: 0, glow, turns: s > 1e-4 ? [{ axis, degrees }] : [] });
}

// What a phone pays, counted from the values: one call per emitter and band; solid pieces of one shape and material share one.
const CALLS = { ParticleEmitter: 1, Beam: 1, Arc: 2, Ring: 1, Disc: 1, Ball: 1, Box: 1, Bolt: 1, Pieces: 1, Cracks: 1, Crystals: 2, Highlight: 1, PointLight: 0 };
export const CLASSES = Object.keys(CALLS);
export const drawCalls = (effect, light = false) => effect.layers.reduce((sum, layer) => sum + (light && layer.extra ? 0 : CALLS[layer.class] ?? 1), 0);
export const pictureCount = (effect) => new Set(effect.layers.map((layer) => layer.picture).filter(Boolean)).size;
