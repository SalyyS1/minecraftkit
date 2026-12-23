// Makes the pictures of the store page: puts the people into the scene, lets the renderer take the picture, softens what lies far behind,
// cuts the icon out and gives it a quiet ground, and measures what a small tile will show.
//   const { picture, cast } = await takeShot(scene, shot, { w: 1920, h: 1080, quality: "normal" })
//   judge(picture, shot, cast)                  -> [{ name, state: "ok" | "look" | "bad", say, do }]
//   small(image, 150, 150)  grey(image)         what Roblox shows on tiles, and what remains without colour
import { lightOf } from "../look/light.mjs";
import { PictureMaker } from "../look/picture.mjs";
import { Cast, frame, point } from "./figure.mjs";

const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
const hex = (text) => [1, 3, 5].map((i) => parseInt(text.slice(i, i + 2), 16));
const lum = (rgb, i) => (0.2126 * rgb[i] + 0.7152 * rgb[i + 1] + 0.0722 * rgb[i + 2]) / 255;

// ---------------------------------------------------------------------------------------------- small helpers for images { w, h, rgb }
export function small({ w, h, rgb }, nw, nh) { // every point of the small picture is the mean of the points it covers
  const out = new Uint8Array(nw * nh * 3);
  for (let y = 0; y < nh; y++) for (let x = 0; x < nw; x++) {
    const x0 = Math.floor((x * w) / nw), x1 = Math.max(x0 + 1, Math.floor(((x + 1) * w) / nw)), y0 = Math.floor((y * h) / nh), y1 = Math.max(y0 + 1, Math.floor(((y + 1) * h) / nh)), n = (x1 - x0) * (y1 - y0), sum = [0, 0, 0];
    for (let b = y0; b < y1; b++) for (let a = x0; a < x1; a++) for (let c = 0; c < 3; c++) sum[c] += rgb[(b * w + a) * 3 + c];
    for (let c = 0; c < 3; c++) out[(y * nw + x) * 3 + c] = Math.round(sum[c] / n);
  }
  return { w: nw, h: nh, rgb: out };
}
export function grey({ w, h, rgb }) { const out = new Uint8Array(rgb.length); for (let i = 0; i < rgb.length; i += 3) out.fill(Math.round(lum(rgb, i) * 255), i, i + 3); return { w, h, rgb: out }; }
// The middle part in another format, for pictures that come from Studio or a recorder.
export function cut({ w, h, rgb }, wide, high) {
  const k = Math.min(w / wide, h / high), cw = Math.floor(wide * k), ch = Math.floor(high * k), left = (w - cw) >> 1, top = (h - ch) >> 1, out = new Uint8Array(cw * ch * 3);
  for (let y = 0; y < ch; y++) out.set(rgb.subarray(((y + top) * w + left) * 3, ((y + top) * w + left + cw) * 3), y * cw * 3);
  return { w: cw, h: ch, rgb: out, lost: 1 - (cw * ch) / (w * h) };
}

// A soft blur of three channels (or one) with a weight for each point; points without weight give nothing away.
function blurred(data, weight, w, h, n, radius, rounds = 2) {
  let src = new Float32Array(w * h * n), sum = Float32Array.from(weight);
  for (let i = 0; i < w * h; i++) for (let c = 0; c < n; c++) src[i * n + c] = data[i * n + c] * weight[i];
  const pass = (from, ch, along) => {
    const out = new Float32Array(from.length), lines = along ? h : w, long = along ? w : h, step = along ? 1 : w, next = along ? w : 1;
    for (let l = 0; l < lines; l++) for (let c = 0; c < ch; c++) {
      const at = (k) => from[(l * next + clamp(k, 0, long - 1) * step) * ch + c];
      let s = 0;
      for (let k = -radius; k <= radius; k++) s += at(k);
      for (let k = 0; k < long; k++) { out[(l * next + k * step) * ch + c] = s / (2 * radius + 1); s += at(k + radius + 1) - at(k - radius); }
    }
    return out;
  };
  for (let r = 0; r < rounds; r++) { src = pass(pass(src, n, true), n, false); sum = pass(pass(sum, 1, true), 1, false); }
  return { src, sum };
}

// Softens what lies far behind the people, as a camera with an open lens does. strength 0 to 1, focus = way to the people in studs.
function soften(picture, focus, strength) {
  const { w, h, rgb, dist } = picture, n = w * h, near = new Float32Array(n), k = Math.round((h / 1080) * 11 * strength);
  if (k < 1) return;
  for (let i = 0; i < n; i++) { const way = dist[i] > 0 ? 1 / dist[i] : 1e6; near[i] = clamp((way / focus - 1.5) / 1.6); }
  const { src, sum } = blurred(rgb, near, w, h, 3, k);
  for (let i = 0; i < n; i++) { const a = near[i]; if (a <= 0 || sum[i] < 1e-3) continue; for (let c = 0; c < 3; c++) rgb[i * 3 + c] = rgb[i * 3 + c] * (1 - a) + (src[i * 3 + c] / sum[i]) * a; }
}

// ---------------------------------------------------------------------------------------------- the pictures
const things = (scene, { tag, name }) => { // the parts of one thing of the game: by tag, else by name
  const { parts, groups = [] } = scene, hit = parts.findIndex((p) => (tag ? p.tags?.includes(tag) : p.n === name || p.path?.split("/").includes(name)));
  if (hit < 0) return null;
  const { g } = parts[hit], group = g && groups.find((one) => one.id === g), whole = group && group.cls === "Model" && group.parts <= 60 ? parts.flatMap((p, i) => (p.g === g ? [i] : [])) : [hit];
  return whole;
};
const own = (scene) => ({ ...scene, parts: [...scene.parts], decal: [...(scene.decal ?? [])], lights: [...(scene.lights ?? [])] });

export async function takeShot(scene, shot, { w, h, quality = "normal", threads } = {}) {
  if (shot.stage) return takeIcon(scene, shot, { size: w, quality, threads });
  const copy = own(scene), cast = new Cast(copy), people = shot.people.map((one) => cast.person({ ...one, hold: held(scene, one.hold) })), dark = lightOf(scene.lighting).day < 0.4;
  if (dark && shot.lamps !== false) photoLight(copy, shot, people);
  const maker = await PictureMaker.open(copy, { quality, threads }), view = { eye: shot.eye, look: shot.look, fov: shot.fov ?? 60 };
  try {
    const light = await exposed(maker, copy.lighting, view, dark, shot.exposure), taken = await maker.take(view, { w, h }), picture = { ...taken, mask: maskOf(maker, taken, cast) };
    if (shot.blur && people.length) soften(picture, Math.min(...people.map((one) => Math.hypot(...one.head.map((v, k) => v - shot.eye[k])))), shot.blur);
    return { picture, exposure: light, people: people.map((one) => ({ ...one, seen: spot(taken.cam, one.head) })) };
  } finally { await maker.close(); }
}

// What a photographer does at night: one warm lamp in front of the faces, a cool one behind the heads, a little more moon.
function photoLight(scene, shot, people) {
  const L = scene.lighting, more = (list, by) => (list ?? [0, 0, 0]).map((v, k) => v + (by[k] - v) * 0.45);
  scene.lighting = { ...L, brightness: Math.max(L.brightness ?? 1, 2.4), ambient: more(L.ambient, [0.2, 0.22, 0.3]), outdoor: more(L.outdoor, [0.34, 0.38, 0.52]) };
  const power = typeof shot.lamps === "number" ? shot.lamps : { place: 0.3, reward: 0.16 }[shot.id] ?? 1; // seen from behind, people need only a hint of light
  for (const { head } of people) {
    const to = [0, 1, 2].map((k) => shot.eye[k] - head[k]), far = Math.hypot(...to), d = to.map((v) => v / far), side = [-d[2], 0, d[0]], size = Math.max(1, far / 12);
    scene.lights.push({ k: "PointLight", part: -1, p: [0, 1, 2].map((k) => head[k] + d[k] * 3.4 * size + side[k] * 1.8 * size + (k === 1 ? 1.4 : 0)), rgb: [1, 0.84, 0.64], b: 1.5 * power, r: 13 * size, shadows: false });
    scene.lights.push({ k: "PointLight", part: -1, p: [0, 1, 2].map((k) => head[k] - d[k] * 2.6 * size - side[k] * 2.2 * size + (k === 1 ? 2.6 : 0)), rgb: [0.5, 0.68, 1], b: 2.2 * power, r: 9 * size, shadows: false });
  }
}

// Longer or shorter light, measured on a small trial picture: by day the middle shall lie near 45 %, at night the upper quarter near 34 %.
async function exposed(maker, lighting, view, dark, wish) {
  let add = wish ?? 0;
  const base = lighting.exposure ?? 0, set = () => maker.setMood({ ...lighting, exposure: base + add });
  if (wish === undefined) for (let round = 0; round < 3; round++) {
    set();
    const m = measure(await maker.take(view, { w: 256, h: 144 })), now = dark ? m.upper : m.median, goal = dark ? 0.34 : 0.45;
    if (!dark && now > 0.32 && now < 0.62) break;
    const step = Math.max(-0.8, Math.min(1.2, Math.log2((goal + 0.02) / (now + 0.02)) * 0.8));
    add = Math.max(-0.8, Math.min(dark ? 2.4 : 1, add + step));
    if (Math.abs(step) < 0.12) break;
  }
  set();
  return Math.round(add * 100) / 100;
}
const held = (scene, hold) => { const parts = hold && things(scene, hold); return parts ? { ...hold, parts } : null; };
const maskOf = (maker, { main }, cast) => { const known = new Map(), mask = new Uint8Array(main.length); for (let i = 0; i < main.length; i++) { let v = known.get(main[i]); if (v === undefined) { const t = maker.thing(main[i]); v = t.kind === "part" && cast.parts.has(t.part) ? 1 : 0; known.set(main[i], v); } mask[i] = v; } return mask; };
// Where a place of the world lies in the picture, 0 to 1 from the left and from the top; null behind the camera.
function spot(cam, p) { const d = p.map((v, k) => v - cam.eye[k]), z = d[0] * cam.f[0] + d[1] * cam.f[1] + d[2] * cam.f[2]; if (z < 0.1) return null; const x = cam.mx + ((d[0] * cam.r[0] + d[1] * cam.r[1] + d[2] * cam.r[2]) / z) * cam.k, y = cam.my - ((d[0] * cam.u[0] + d[1] * cam.u[1] + d[2] * cam.u[2]) / z) * cam.k; return [x / (cam.mx * 2), y / (cam.my * 2), z]; }

// The icon: the people alone on a stage in studio light, twice as large as wanted, cut out, with a line around and a quiet ground behind.
async function takeIcon(scene, shot, { size, quality, threads }) {
  const night = (scene.lighting?.time ?? 14) < 6 || (scene.lighting?.time ?? 14) > 18.2, stage = { ...scene, parts: [...scene.parts], decal: [...(scene.decal ?? [])], groups: [], emit: [], beam: [], text: [], prompt: [], terrain: null, voxels: null, lights: [] };
  const cast = new Cast(stage), people = shot.people.map((one, i) => cast.person({ turn: 180 + (shot.turn ?? 0) * (i % 2 ? -1 : 1), ...one, at: one.at ?? [(i - (shot.people.length - 1) / 2) * 2.7, 0, i ? 0.8 : 0], hold: held(scene, one.hold) }));
  // only the cast stays on the stage
  const list = [...cast.parts].map((i) => stage.parts[i]);
  stage.parts = list; cast.parts = new Set(list.map((_, i) => i));
  const [head] = people.map((one) => one.head), rim = hex(shot.glow ?? "#BFEFEA").map((v) => v / 255);
  stage.lights = [{ k: "SpotLight", part: 0, p: [head[0] - 5, head[1] + 4.5, head[2] - 6], d: [0.55, -0.42, 0.72], rgb: rim, b: 7, r: 22, angle: 70, shadows: false }, { k: "PointLight", part: 0, p: [head[0] + 4.5, head[1] + 0.5, head[2] + 7], rgb: [1, 0.95, 0.88], b: night ? 0.9 : 0.45, r: 18, shadows: false }];
  stage.lighting = { ...scene.lighting, time: 14.6, latitude: -28, brightness: 2.4, ambient: [0.42, 0.42, 0.46], outdoor: [0.52, 0.52, 0.56], exposure: 0, shadows: true, softness: 0.3, atmosphere: null, clouds: null, colors: [], rays: null, bloom: { intensity: 0.2, size: 20, threshold: 2 }, fog: null };
  const held0 = shot.people[0].hold && people[0].hands[shot.people[0].hold.hand ?? 0], middle = shot.look ?? [people.reduce((sum, one) => sum + one.head[0], 0) / people.length + (held0 ? (held0[0] - head[0]) * 0.3 : 0), head[1] - (held0 ? 0.3 : 0.42), head[2]], far = shot.far ?? (shot.people.length > 1 ? 13 : held0 ? 10 : 9.4), big = size * 2, maker = await PictureMaker.open(stage, { quality: quality === "quick" ? "quick" : "fine", threads });
  try {
    const taken = await maker.take({ eye: shot.eye ?? [middle[0], middle[1] + 0.7, middle[2] + far], look: middle, fov: shot.fov ?? 30 }, { w: big, h: big }), mask = maskOf(maker, taken, cast), done = onGround(taken, mask, shot), picture = small(done, size, size);
    picture.mask = shrinkMask(mask, big, size);
    return { picture, people: people.map((one) => ({ ...one, seen: spot(taken.cam, one.head) })) };
  } finally { await maker.close(); }
}
const shrinkMask = (mask, big, size) => { const out = new Uint8Array(size * size), k = big / size; for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) out[y * size + x] = mask[Math.floor(y * k) * big + Math.floor(x * k)]; return out; };

// How far each point outside of the cut-out is away from it, up to `most` (two sweeps, good to a tenth of a point).
function away(mask, w, h, most) {
  const d = new Float32Array(w * h).fill(1e6), s = Math.SQRT2;
  for (let i = 0; i < d.length; i++) if (mask[i]) d[i] = 0;
  const take = (i, j, c) => { if (d[j] + c < d[i]) d[i] = d[j] + c; };
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = y * w + x; if (x) take(i, i - 1, 1); if (y) { take(i, i - w, 1); if (x) take(i, i - w - 1, s); if (x < w - 1) take(i, i - w + 1, s); } }
  for (let y = h - 1; y >= 0; y--) for (let x = w - 1; x >= 0; x--) { const i = y * w + x; if (x < w - 1) take(i, i + 1, 1); if (y < h - 1) { take(i, i + w, 1); if (x < w - 1) take(i, i + w + 1, s); if (x) take(i, i + w - 1, s); } }
  void most;
  return d;
}

function onGround({ w, h, rgb }, mask, shot) {
  const out = new Uint8Array(rgb.length), deep = hex(shot.back ?? "#2C9FB0"), glow = hex(shot.glow ?? "#BFEFEA"), line = hex(shot.line ?? "#FFFFFF"), wide = (shot.wide ?? 9) * (w / 512), far = away(mask, w, h), shift = Math.round(w * 0.018), shade = new Float32Array(w * h);
  // a soft shadow on the ground, a little lower than the cut-out
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) shade[y * w + x] = y >= shift ? clamp(1 - (far[(y - shift) * w + x] - wide * 0.4) / (w * 0.05)) : 0;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = y * w + x, dx = (x / w - 0.5) * 1.12, dy = y / h - 0.44, r = Math.hypot(dx, dy), t = clamp(1 - r / 0.62) ** 1.25, ray = 0.5 + 0.5 * Math.cos(Math.atan2(dy, dx) * 14), beam = smooth(0.35, 0.65, ray) * 0.1 * clamp(r / 0.25) * clamp((0.95 - r) / 0.5), edge = clamp((r - 0.42) / 0.5) * 0.34, dark = 1 - shade[i] * 0.3;
    const o = clamp(wide + 0.5 - far[i]); // the line around the cut-out
    for (let c = 0; c < 3; c++) {
      const ground = (deep[c] + (glow[c] - deep[c]) * clamp(t * 0.86 + beam)) * (1 - edge) * dark;
      out[i * 3 + c] = mask[i] ? rgb[i * 3 + c] : Math.round(ground * (1 - o) + line[c] * o);
    }
  }
  return { w, h, rgb: out };
}
const smooth = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };

// ---------------------------------------------------------------------------------------------- what a small tile will show
export function measure({ w, h, rgb, mask }) {
  const wide = w === h ? 150 : 266, high = 150, tiny = small({ w, h, rgb }, wide, high), n = wide * high, light = new Float32Array(n), inside = new Uint8Array(n);
  let strong = 0;
  for (let i = 0; i < n; i++) { light[i] = lum(tiny.rgb, i * 3); const a = Math.max(tiny.rgb[i * 3], tiny.rgb[i * 3 + 1], tiny.rgb[i * 3 + 2]), b = Math.min(tiny.rgb[i * 3], tiny.rgb[i * 3 + 1], tiny.rgb[i * 3 + 2]); strong += a ? (a - b) / a : 0; if (mask) inside[i] = mask[Math.floor(((i / wide | 0) + 0.5) * h / high) * w + Math.floor(((i % wide) + 0.5) * w / wide)]; }
  const sorted = Float32Array.from(light).sort(), at = (t) => sorted[Math.floor(t * (n - 1))], share = inside.reduce((sum, v) => sum + v, 0) / n;
  // the difference between the people and what lies directly around them, in grey
  let edge = 0, count = 0;
  for (let y = 2; y < high - 2; y++) for (let x = 2; x < wide - 2; x++) { const i = y * wide + x; if (!inside[i]) continue; for (const j of [i - 1, i + 1, i - wide, i + wide]) if (!inside[j]) { const step = j - i, o = i + step * 2, p = i - step; if (o >= 0 && o < n) edge += Math.abs(light[o] - light[p]), count++; } }
  return { low: at(0.05), median: at(0.5), upper: at(0.75), high: at(0.95), strength: strong / n, share, edge: count ? edge / count : 0 };
}

export function judge(picture, shot, people, { night = false } = {}) {
  const m = measure(picture), rows = [], icon = picture.w === picture.h, row = (name, good, say, todo, state = "look") => rows.push({ name, state: good ? "ok" : state, say, ...(good ? {} : { do: todo }) }), pc = (v) => `${Math.round(v * 100)} %`;
  const dark = night && !icon; // a night may be dark, but a quarter of the picture has to be read
  row("light", dark ? m.upper > 0.17 : m.median > 0.2 && m.median < 0.82, dark ? `a night: a quarter of the picture is brighter than ${pc(m.upper)}` : `middle brightness ${pc(m.median)}, darkest ${pc(m.low)}, brightest ${pc(m.high)}`, dark ? "Too dark for a small tile. Come nearer to the lamps, or give the shot a higher \"exposure\"." : "Popular icons lie around 50 %. Take another time of day or another side.");
  row("depth", m.high - m.low > 0.35, `from ${pc(m.low)} to ${pc(m.high)}`, "Everything has the same brightness, so nothing stands out. Turn the camera until light and shadow are both in the picture.");
  if (!icon && picture.mask && !people.length) row("people", false, "nobody is in it", "One figure tells how big things are. Add somebody to the shot in release/shots.json, or take it as it is.");
  else if (picture.mask) {
    const least = icon ? 0.25 : shot.id === "place" ? 0.004 : shot.id === "reward" ? 0.015 : 0.06, most = icon ? 0.8 : 0.5;
    row("people", m.share >= least && m.share <= most, `fill ${m.share < 0.01 ? "under 1 %" : pc(m.share)} of the picture`, m.share < least ? "Nearer with the camera, or a smaller fov." : "A little farther away.");
    row("small tile", m.edge > 0.07, `at 150 pixels the people differ from what is behind them by ${pc(m.edge)} in grey`, "They melt into the ground. Another side, a brighter place, other clothes, or more blur.");
  }
  if (!icon) for (const [i, one] of (people ?? []).entries()) if (one.seen) { const [x, y] = one.seen; row(`face ${i + 1}`, x > 0.06 && x < 0.94 && y > 0.05 && y < 0.8, `at ${pc(x)} from the left, ${pc(y)} from the top`, y >= 0.8 ? "The lowest part is covered by the number of players. Lower the camera's look." : "It is cut off at the edge."); } else row(`face ${i + 1}`, false, "is behind the camera", "Move eye or people.");
  return { rows, numbers: m };
}

// Are the four pictures really four? Compares coarse colours; 0 is the same picture.
export function alike(a, b) { const x = small(a, 16, 9), y = small(b, 16, 9); let sum = 0; for (let i = 0; i < x.rgb.length; i++) sum += Math.abs(x.rgb[i] - y.rgb[i]); return sum / x.rgb.length / 255; }
export { frame, point };
