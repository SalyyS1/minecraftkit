// The start page: an island of the kit behind the words. Sentences change it, scrolling flies through it, and one can walk in at any time.
import { cardName, clamp, Place } from "./place.mjs";
import { Ears } from "./ears.mjs";

const $ = (id) => document.getElementById(id), all = (q, from = document) => [...from.querySelectorAll(q)], data = JSON.parse($("home-data").textContent), W = data.words;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches, thumb = matchMedia("(pointer: coarse)").matches, root = document.documentElement, body = document.body;
const PIECES = Object.keys(data.pieces), WAIT = ["lighthouse", "noodles", "lanterns", ...PIECES], tall = () => innerWidth / innerHeight < 0.95, narrow = () => innerWidth < 900;

// Where the camera stands at each stop. aside moves the picture away from the words; low is the same for a phone held upright, where words stand below.
const VIEWS = {
  talk: { wide: { eye: [92, 24, 82], look: [-50, 14, -6], fov: 50, aside: [0.2, -0.02] }, low: { eye: [104, 27, 98], look: [-40, 14, -2], fov: 58, aside: [0.1, 0.02] } },
  pieces: { wide: { eye: [-92, 21, 92], look: [-130, 21, -10], fov: 54, aside: [0.24, 0] }, low: { eye: [-96, 24, 128], look: [-131, 17, -10], fov: 56, aside: [0, 0.42] } },
  light: { wide: { eye: [-58, 26, 104], look: [-14, 13, -20], fov: 56, aside: [-0.22, 0] }, low: { eye: [-54, 32, 128], look: [-14, 10, -10], fov: 58, aside: [0, 0.4] } },
  effects: { wide: { eye: [-52, 13, 58], look: [-64, 9, 6], fov: 52, aside: [0.28, -0.06] }, low: { eye: [-60, 18, 74], look: [-64, 6, 6], fov: 56, aside: [0, 0.4] } },
  newcomer: { wide: { eye: [54, 222, 78], look: [54, 0, -4], fov: 46, drift: 0 }, low: { eye: [16, 330, 172], look: [16, 0, 66], fov: 50, drift: 0 } },
  release: { wide: { eye: [-20, 34, 58], look: [-88, 40, -26], fov: 52, aside: [0.22, 0] }, low: { eye: [-6, 34, 84], look: [-88, 36, -26], fov: 58, aside: [0, 0.38] } },
};
const NIGHT = new Set(["blue-hour", "storm", "moon-fog", "lantern-night", "show-night", "neon-night", "neon-rain", "campfire-evening", "cave-glow", "dark-rooms", "orbit-night", "red-alert", "warm-room"]);
const ears = new Ears();
let place = null, stop = "talk", busy = false, said = 0, own = null, rain = [], visitor = null, covered = false, seen = null;

function viewOf(id) { const v = VIEWS[id] ?? VIEWS.talk; let one = tall() || narrow() ? v.low : v.wide; if (id === "pieces") { const high = data.pieces[shown]?.size[1] ?? 40, k = clamp(high / 46, 0.62, 2.1); one = { ...one, eye: [one.look[0] + (one.eye[0] - one.look[0]) * k, Math.max(9, one.eye[1] * (0.6 + k * 0.4)), one.look[2] + (one.eye[2] - one.look[2]) * k], look: [one.look[0], 9 + high * 0.42, one.look[2]] }; } return one; }

// ---- light
function mood(id, seconds) { place?.mood(id === "golden" ? null : id, seconds); root.classList.toggle("dark-sky", NIGHT.has(id)); seen = id; all("[data-mood]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mood === id))); }
const base = () => own ?? "golden";

// ---- rain: the effect of the kit, many times, at places in front of the camera of the first stop
function weather(on) {
  const bursts = place?.stage.bursts; if (!bursts) return; for (const r of rain) bursts.stop(r); rain = []; if (!on || calm) return;
  const v = viewOf("talk"), d = v.look.map((q, k) => q - v.eye[k]), l = Math.hypot(d[0], d[2]), f = [d[0] / l, d[2] / l];
  for (const [far, side] of [[14, -7], [14, 9], [24, -20], [24, 0], [24, 20], [40, -34], [40, -12], [40, 12], [40, 34], [64, -40], [64, 0], [64, 40]]) { const one = bursts.play(data.effects.rain, [v.eye[0] + f[0] * far - f[1] * side, v.eye[1] - 11 - far * 0.12, v.eye[2] + f[1] * far + f[0] * side], { again: true, scale: 0.8 + far / 50, color: "#EAF6FF" }); one.age = Math.random() * one.time; rain.push(one); }
}

// ---- the talk
const log = $("log"), line = $("line");
const DO = {
  lighthouse: () => place.show("lighthouse", true), noodles: () => place.show("noodles", true), night: () => { own = "blue-hour"; mood("blue-hour", 1.4); },
  lanterns: () => { place.show("lanterns", true); if (!NIGHT.has(base())) { own = "blue-hour"; mood("blue-hour", 1.4); } }, rain: () => { own = "storm"; mood("storm", 1.4); weather(true); },
  undo: () => { const last = past.pop(); if (!last) return false; for (const name of ["lighthouse", "noodles", "lanterns"]) place.show(name, last.here.includes(name)); own = last.own; weather(last.wet); mood(base(), 1.1); return true; },
};
const past = []; const state = () => ({ here: ["lighthouse", "noodles", "lanterns"].filter((n) => place.groups[n].want), own, wet: rain.length > 0 });
const add = (kind, text) => { const p = document.createElement("p"); p.className = kind; p.textContent = text; log.append(p); while (log.children.length > 2) log.firstElementChild.remove(); return p; };
const nap = (ms) => new Promise((done) => setTimeout(done, ms));
async function say(id, byHand) {
  if (busy || !place) return; busy = true; const s = data.say.find((q) => q.id === id), button = document.querySelector(`[data-say="${id}"]`); body.classList.add("talking");
  if (!calm) { line.value = ""; for (const letter of s.words) { line.value += letter; await nap(byHand ? 11 : 34); } await nap(byHand ? 90 : 320); } line.value = "";
  add("me", s.words); if (id !== "undo") past.push(state()); const done = DO[id](); if (byHand) ears.play(id === "undo" ? "whoosh" : id === "night" || id === "lanterns" ? "air" : id === "rain" ? "wind" : "build");
  await nap(calm ? 0 : 650); add("kit", id === "undo" && done === false ? W.nothing : s.answer); if (id !== "undo" && button) button.hidden = true; else again(); $("undo").disabled = !past.length; said++; busy = false;
}
// Sentences that are done step aside; what was taken back returns.
function again() {
  all("[data-say]").forEach((b) => { const g = place.groups[b.dataset.say]; if (b.dataset.say === "undo") return; const still = g ? g.want : b.dataset.say === "night" ? own === "blue-hour" : own === "storm"; b.hidden = Boolean(still); });
  $("undo").disabled = !past.length; said++; busy = false;
}

// What somebody writes himself: a few words are enough.
const flatten = (text) => ` ${text.toLowerCase().replace(/đ/g, "d").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, " ")} `;
$("own").addEventListener("submit", (e) => {
  e.preventDefault(); const text = line.value.trim(); if (!text || busy || !place) return; line.value = ""; said++; const flat_ = flatten(text), hit = data.understand.find(([, words]) => words.split("|").some((w) => flat_.includes(` ${w}`)))?.[0]; add("me", text); let answer = W.lost;
  if (hit && DO[hit]) { if (hit !== "undo") past.push(state()); answer = DO[hit]() === false ? W.nothing : data.say.find((q) => q.id === hit).answer; } else if (hit?.startsWith("mood:")) { past.push(state()); own = hit.slice(5); weather(own === "storm"); mood(own, 1.4); answer = `${W.light} “${document.querySelector(`[data-mood="${own}"]`).dataset.name}”.`; } else if (hit?.startsWith("piece:")) { shown = hit.slice(6); piece(shown); answer = W.stands; }
  ears.play(hit ? "build" : "deny"); setTimeout(() => add("kit", answer), calm ? 0 : 500); again();
});

// ---- things on the meadow
let shown = "windmill";
function piece(id) { shown = id; if (stop === "pieces") for (const name of PIECES) place?.show(name, name === id); all("[data-piece]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.piece === id))); const p = data.pieces[id]; $("piece-size").textContent = p.words; if (stop === "pieces" && place) place.go(viewOf("pieces"), 1.1); }

// ---- effects on the beach
const BEACH = [-68, 0, 13]; let ground = null;
function effect(id) { if (!place?.stage.bursts) return; ground ??= place.world.land?.heightAt?.(BEACH[0], BEACH[2]) ?? place.solid.ray([BEACH[0], 60, BEACH[2]], [BEACH[0], -20, BEACH[2]]) ?? null; const y = typeof ground === "number" ? ground : ground ? 60 - 80 * ground.t : 2.4; place.stage.bursts.play(data.effects[id], [BEACH[0], y, BEACH[2]], { scale: 2.1 }); ears.play(data.effects[id].sound ?? id); const card = $("effect-say"); card.textContent = data.effects[id].words; }

// ---- the walk of the newcomer: the line on the ground, the clock, the sentences
function newcomer(on) {
  if (!place) return; const bursts = place.stage.bursts; if (!on) { if (visitor) { visitor.on = false; bursts.lines = []; place.someone = false; } return; }
  if (visitor?.on) return; const v = data.visit, line2 = { points: v.steps.map((s) => [s.at[0], s.at[1] + 0.35, s.at[2]]), share: 0, wide: 1.5 }; bursts.lines = [line2]; const long = [0]; line2.points.slice(1).forEach((p, i) => long.push(long[i] + Math.hypot(p[0] - line2.points[i][0], p[2] - line2.points[i][2]))); const whole = long[long.length - 1];
  visitor = { on: true, now: calm ? v.until : 0, line: line2, long, whole, row: -1 }; place.someone = true; if (calm) visit(0);
}
function visit(dt) {
  if (!visitor?.on) return; const v = data.visit, { line: l, long, whole } = visitor; visitor.now = Math.min(v.until, visitor.now + dt * v.pace); const t = visitor.now; let i = 0; while (i + 1 < v.steps.length && v.steps[i + 1].time <= t) i++;
  const a = v.steps[i], b = v.steps[Math.min(i + 1, v.steps.length - 1)], took = Math.max(0.6, b.took), k = b === a ? 1 : clamp((t - (b.time - took)) / took, 0, 1); l.share = (long[i] + ((long[i + 1] ?? long[i]) - long[i]) * k) / whole;
  const p = l.points[i], q = l.points[Math.min(i + 1, l.points.length - 1)], at = p.map((n, c) => n + (q[c] - n) * k), yaw = Math.atan2(-(q[0] - p[0]), -(q[2] - p[2])), big = 1; void big; place.figure([at[0], at[1] - 0.3, at[2]], yaw, place.clock * 9, k > 0 && k < 1 ? 0.7 : 0); place.stage.moving.player.shown = true;
  const clock = `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`; if ($("clock").textContent !== clock) $("clock").textContent = clock; $("clock-hand").style.transform = `rotate(${(t / 180) * 360}deg)`;
  let row = -1; v.rows.forEach((r, n) => { if (r.time <= t) row = n; }); if (row !== visitor.row) { visitor.row = row; all("#visit li").forEach((li, n) => { li.classList.toggle("now", n === row); li.classList.toggle("past", n < row); }); }
}

// ---- walking
const keys = new Set(), stick = [0, 0]; let jumping = false, coins = 0;
const want = () => { if (!place?.walking) return {}; const has = (...n) => n.some((q) => keys.has(q)), yaw = place.follow.yaw, side = (has("KeyD", "ArrowRight") ? 1 : 0) - (has("KeyA", "ArrowLeft") ? 1 : 0) + stick[0], ahead = (has("KeyW", "ArrowUp") ? 1 : 0) - (has("KeyS", "ArrowDown") ? 1 : 0) - stick[1], l = Math.max(1, Math.hypot(side, ahead)), x = side / l, z = ahead / l; return { x: Math.cos(yaw) * x - Math.sin(yaw) * z, z: -Math.sin(yaw) * x - Math.cos(yaw) * z, side: Math.abs(x) > 0.2 ? x : 0, any: Math.hypot(x, z) > 0.08, jump: jumping || has("Space") }; };
let back = null;
function walkIn() {
  if (!place || place.walking) return; back = document.activeElement; scrollTo({ top: 0, behavior: "instant" }); newcomer(false); body.classList.add("walking"); root.classList.add("held"); place.begin(); $("walk-bar").hidden = false; $("page").inert = true; $("top").inert = true; $("world").focus({ preventScroll: true }); $("coins").textContent = `0 / ${data.coins}`; tell(thumb ? W.walkThumb : W.walkKeys, 6);
}
function walkOut() { if (!place?.walking) return; place.end(); body.classList.remove("walking"); root.classList.remove("held"); $("walk-bar").hidden = true; $("page").inert = false; $("top").inert = false; keys.clear(); place.go(viewOf(stop), 1.4); (back && back !== body ? back : document.querySelector("[data-walk]")).focus({ preventScroll: true }); }
let telling = 0; function tell(text, seconds = 3) { const box = $("tell"); box.textContent = text; box.classList.add("on"); clearTimeout(telling); telling = setTimeout(() => box.classList.remove("on"), seconds * 1000); }
function happened(e) { if (e.kind === "coin") { coins = place.player.taken.size; $("coins").textContent = `${coins} / ${data.coins}`; ears.play("coin"); if (coins === data.coins) tell(W.allCoins, 5); } else if (e.kind === "goal") { tell(W.goal, 4); ears.play("win"); } else if (["jump", "land", "bounce", "splash"].includes(e.kind)) ears.play(e.kind); }

addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || document.querySelector("dialog[open]")) return; const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName);
  if (place?.walking) { if (e.code === "Escape") { e.preventDefault(); walkOut(); return; } if (/^(Arrow|Space|Key[WASD])/.test(e.code)) { if (!(e.code === "Space" && e.target.tagName === "BUTTON")) e.preventDefault(); keys.add(e.code); } if (e.code === "KeyR") place.player.back(); return; }
  if (!typing && /^Key[WASD]$/.test(e.code) && stop === "talk" && !e.repeat && place) { walkIn(); keys.add(e.code); }
});
addEventListener("keyup", (e) => keys.delete(e.code)); addEventListener("blur", () => keys.clear());
function hands(canvas) {
  const held = new Map(); canvas.addEventListener("pointerdown", (e) => { if (!place?.walking) return; canvas.setPointerCapture(e.pointerId); held.set(e.pointerId, [e.clientX, e.clientY]); });
  canvas.addEventListener("pointermove", (e) => { const last = held.get(e.pointerId); if (!last || !place?.walking) return; const k = e.pointerType === "touch" ? 0.0062 : 0.0044; place.follow.turn((e.clientX - last[0]) * k, (e.clientY - last[1]) * k); held.set(e.pointerId, [e.clientX, e.clientY]); });
  for (const end of ["pointerup", "pointercancel"]) canvas.addEventListener(end, (e) => held.delete(e.pointerId)); canvas.addEventListener("wheel", (e) => { if (!place?.walking) return; e.preventDefault(); place.follow.far = clamp(place.follow.far * Math.exp(clamp(e.deltaY, -120, 120) * 0.0016), 4, 40); }, { passive: false });
  const pad = $("stick"), knob = pad.firstElementChild, drag = (e) => { const r = pad.getBoundingClientRect(), h = r.width / 2, x = (e.clientX - r.left - h) / h, y = (e.clientY - r.top - h) / h, l = Math.max(1, Math.hypot(x, y)); stick[0] = x / l; stick[1] = y / l; knob.style.transform = `translate(${stick[0] * h * 0.6}px, ${stick[1] * h * 0.6}px)`; }; let finger = null;
  pad.addEventListener("pointerdown", (e) => { finger = e.pointerId; pad.setPointerCapture(e.pointerId); drag(e); }); pad.addEventListener("pointermove", (e) => { if (e.pointerId === finger) drag(e); }); for (const end of ["pointerup", "pointercancel"]) pad.addEventListener(end, () => { finger = null; stick[0] = stick[1] = 0; knob.style.transform = ""; });
  $("jump").addEventListener("pointerdown", (e) => { e.preventDefault(); jumping = true; }); for (const end of ["pointerup", "pointercancel", "pointerleave"]) $("jump").addEventListener(end, () => { jumping = false; });
}

// ---- which stop is on the screen, and whether the island can be seen at all
const stops = all("[data-stop]"), lids = all("[data-lid]");
function look() {
  if (place?.walking) return; const mid = innerHeight * 0.5; let near = stop, best = 1e9;
  for (const s of stops) { const r = s.getBoundingClientRect(), d = r.top > mid ? r.top - mid : r.bottom < mid ? mid - r.bottom : 0; if (d < best) { best = d; near = s.dataset.stop; } }
  covered = lids.some((l) => { const r = l.getBoundingClientRect(); return r.top <= 0 && r.bottom >= innerHeight; });
  if (near !== stop) arrive(near);
}
function arrive(id) {
  const left = stop; stop = id; body.dataset.at = id; if (!place) return; if (left === "newcomer") newcomer(false); place.go(viewOf(id), calm ? 0 : 1.9);
  for (const name of PIECES) place.show(name, id === "pieces" && name === shown);
  if (id === "newcomer") { weather(false); if (NIGHT.has(seen)) mood("golden"); newcomer(true); } else if (id === "release") { place.show("lighthouse", true); mood("story-dusk", 1.6); } else if (id === "light") mood(own ?? "golden"); else if (id === "pieces") mood("golden"); else if (id === "effects") mood("campfire-evening", 1.4); else { mood(base()); weather(own === "storm"); }
}

// Without WebGL a photograph of the island stands there, and the wheel changes the photograph.
function flat() { root.classList.add("no-world"); const img = document.querySelector(".still img"); img.removeAttribute("srcset"); img.src = data.flat; for (const b of all("[data-mood]")) b.addEventListener("click", () => { img.src = data.light.replace("golden", b.dataset.mood); root.classList.toggle("dark-sky", NIGHT.has(b.dataset.mood)); for (const q of all("[data-mood]")) q.setAttribute("aria-pressed", String(q === b)); }); root.dataset.ready = "yes"; }
async function open() {
  const card = cardName(), canvas = $("world"); if (!card) { flat(); return; }
  const slow = /SwiftShader|llvmpipe|Software|Basic Render/i.test(card), asked = new URLSearchParams(location.search).get("detail");
  const made = await Place.load(canvas, data.world, { detail: asked !== null ? Number(asked) : slow ? 0 : thumb ? 1 : 2, hidden: WAIT, moods: data.moods, still: calm, soft: true });
  made.fit(thumb ? 1.5 : 1.6); made.go(viewOf(stop), 0); await made.paint(() => {}, 12);
  // boats and ducks lie on moving water, lanterns drift, the light of the lighthouse goes round
  const { groups } = made, floats = Object.keys(groups).filter((n) => /^(boat|ship|buoy|duck)\d/.test(n) && groups[n].lo[1] < 1), tower = groups.lighthouse.foot;
  made.ticks.push((t) => { floats.forEach((n, i) => { const g = groups[n], heavy = n.startsWith("ship") ? 0.4 : 1; made.put(g, { by: [0, Math.sin(t * 1.1 + i * 1.7) * 0.16 * heavy, 0], roll: Math.sin(t * 0.9 + i) * 0.035 * heavy, tilt: Math.sin(t * 0.7 + i * 2) * 0.025 * heavy }); }); if (groups.lanterns.here === 1) made.put(groups.lanterns, { by: [Math.sin(t * 0.2) * 3, Math.sin(t * 0.33) * 1.6, 0], turn: t * 0.012 }); if (groups.lighthouse.here === 1) made.sweep("lighthouse", t * 0.5, tower, (q) => q.place[1] > data.beam); visit(made.dt ?? 0.016); });
  const step = made.step.bind(made); made.step = (dt, w) => { made.dt = dt; step(dt, w); };
  made.heard = happened; place = made; window.island = made; made.step(0.016, {}); made.draw(); root.classList.add("world-on"); hands(canvas);
  addEventListener("resize", () => { made.fit(thumb ? 1.5 : 1.6); if (!made.walking) made.go(viewOf(stop), 0.3); if (calm) made.draw(); });
  piece(shown); arrive(stop); mood(base(), 0.01); stop === "newcomer" && newcomer(true);
  const still = new URLSearchParams(location.search).has("still"); // for tests: they step the island themselves
  if (!still) made.start(want); const halt = () => { if (still) return; if ((covered || document.hidden) && !made.walking) made.stop(); else made.start(want); }; addEventListener("scroll", () => { look(); halt(); }, { passive: true }); document.addEventListener("visibilitychange", halt); look(); halt();
  root.dataset.ready = "yes";
  // the first sentence says itself, once, when nobody has touched anything
  if (!calm && !still && scrollY < 40) { await nap(1700); if (!said && !busy && !made.walking && stop === "talk") await say("lighthouse", false); }
}

all("[data-say]").forEach((b) => b.addEventListener("click", () => say(b.dataset.say, true))); all("[data-mood]").forEach((b) => { const pick = () => { own = b.dataset.mood; mood(own, 0.8); $("mood-say").textContent = b.dataset.words; $("mood-name").textContent = b.dataset.name; }; b.addEventListener("click", pick); });
all("[data-piece]").forEach((b) => b.addEventListener("click", () => { piece(b.dataset.piece); ears.play("build"); })); all("[data-effect]").forEach((b) => b.addEventListener("click", () => effect(b.dataset.effect)));
all("[data-walk]").forEach((b) => b.addEventListener("click", walkIn)); $("leave").addEventListener("click", walkOut); $("again").addEventListener("click", () => { newcomer(false); visitor = null; newcomer(true); });
$("ears").addEventListener("click", () => { ears.on = !ears.on; $("ears").setAttribute("aria-pressed", String(ears.on)); if (ears.on) ears.play("click"); });

// The six sentences and their pictures: no island needed.
const six = all("[data-game]"); const pick = (n) => { six.forEach((b, i) => b.setAttribute("aria-selected", String(i === n))); six.forEach((b, i) => { b.tabIndex = i === n ? 0 : -1; }); all(".six-pictures > *").forEach((p, i) => p.classList.toggle("on", i === n)); }; let turn = 0, touched = false;
six.forEach((b, i) => { b.addEventListener("click", () => { touched = true; turn = i; pick(i); }); b.addEventListener("keydown", (e) => { const d = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key]; if (!d) return; e.preventDefault(); touched = true; turn = (i + d + six.length) % six.length; pick(turn); six[turn].focus(); }); });
if (six.length && !calm) { let near = false; new IntersectionObserver(([e]) => { near = e.isIntersecting; }, { threshold: 0.3 }).observe(six[0].closest("section")); setInterval(() => { if (near && !touched && !document.hidden) pick((turn = (turn + 1) % six.length)); }, 4200); }

open().catch((error) => { console.error(error); flat(); });
