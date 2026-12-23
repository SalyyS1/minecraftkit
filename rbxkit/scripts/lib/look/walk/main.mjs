// The walk page: loads the packed place, starts the drawing, lets the player walk. Runs in the browser only.
import { Bodies } from "../bodies.mjs";
import { decalImage } from "../decals.mjs";
import { lightOf } from "../light.mjs";
import { wideMesh } from "../meshes.mjs";
import { lens, Stage } from "./stage.mjs";
import { Follow, Player } from "./player.mjs";
import { Hands, Noises, Panel } from "./panel.mjs";
import { addFigure, makeWorld } from "../world.mjs";

const $ = (id) => document.getElementById(id), wait = () => new Promise((done) => requestAnimationFrame(done)), clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (2 - 2 * t) ** 3 / 2);
async function unpack(id) { const node = $(id), text = node?.textContent.trim(); if (!text) return null; const bytes = Uint8Array.from(atob(text), (c) => c.charCodeAt(0)); node.remove(); return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer()); }
const between = (a, b, t) => { if (typeof a === "number" && typeof b === "number") return a + (b - a) * t; if (Array.isArray(a) && Array.isArray(b) && a.length === b.length) return a.map((v, i) => between(v, b[i], t)); if (a && b && typeof a === "object" && typeof b === "object" && !Array.isArray(a)) return Object.fromEntries(Object.keys(b).map((k) => [k, k in a ? between(a[k], b[k], t) : b[k]])); return t < 0.5 ? a : b; };
const hash = Object.fromEntries(new URLSearchParams(location.hash.slice(1)));

async function main() {
  const canvas = $("world"), place = JSON.parse(new TextDecoder().decode(await unpack("place"))), voxels = await unpack("voxels"), { scene, info } = place;
  const world = makeWorld(scene, voxels, { meshes: new Map(Object.entries(scene.shapes ?? {}).map(([name, one]) => [name, wideMesh(one)])) }); world.decalImage = decalImage;
  // what moves: the player, coins that turn, platforms
  const moving = {}, figure = addFigure(world.parts, 0, -1e5, 0), own = new Map(); for (let i = 0; i < world.parts.count; i++) { const s = world.parts.source[i]; if (s >= 0) own.set(s, [...(own.get(s) ?? []), i]); }
  moving.player = Array.from({ length: figure.count }, (_, i) => figure.from + i); const groups = []; const take = (mark, kind) => { const list = mark.parts.flatMap((s) => own.get(s) ?? []); if (!list.length) return; const name = `${kind}${groups.length}`; moving[name] = list; groups.push({ name, kind, mark, list, home: list.map((i) => [world.parts.place.slice(i * 3, i * 3 + 3), world.parts.turn.slice(i * 9, i * 9 + 9)]) }); };
  info.marks.coins.slice(0, 160).forEach((m) => take(m, "coin")); info.marks.movers.forEach((m) => take(m, "mover"));
  const slow = /SwiftShader|llvmpipe|Software/i.test(cardName()), phone = matchMedia("(pointer: coarse)").matches, detail = hash.detail !== undefined ? Number(hash.detail) : slow ? 0 : phone ? 1 : 2;
  let stage;
  try { stage = new Stage(canvas, world, { detail, moving, scene }); } catch (error) { sorry(/no-/.test(error.message) ? "This browser cannot show 3D pictures (WebGL2 is missing or switched off)." : `The 3D part could not start. ${error.message.slice(0, 300)}`); throw error; }
  const lights = info.moods.map((m) => lightOf(m.light)); let mood = clamp(info.moods.findIndex((m) => m.id === hash.mood), 0, 99), light = lights[mood], shift = null; stage.setLight(light);
  const resize = () => { const dpr = Math.min(devicePixelRatio || 1, phone ? 1.6 : 2), w = Math.max(2, Math.round(innerWidth * dpr)), h = Math.max(2, Math.round(innerHeight * dpr)); if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; } }; resize(); addEventListener("resize", resize);

  const solid = new Bodies(scene.parts, world.land), eyes = new Bodies(scene.parts, world.land, (p) => p.t < 0.5 && p.k !== "truss" && !p.tags), player = new Player({ bodies: solid, land: world.land, start: info.start, settings: scene.settings, marks: info.marks }), camera = new Follow(eyes, player.yaw), noises = new Noises();
  const taken = new Map(), still = matchMedia("(prefers-reduced-motion: reduce)").matches; let walking = false, flight = null, cam = null, clock = 0, tour = 0, looking = null, black = 0;
  const views = info.views; info.coins = () => info.marks.coins.filter((c) => !player.taken.has(c)).map((c) => c.p); info.counts = { coin: info.marks.coins.length, step: info.marks.checkpoints.length };
  const panel = new Panel(info, { go: begin, view: (i) => goTo(views[i]), mood: (i) => setMood(i), sound: (on) => noises.on(on), travel, opened: () => {} }); panel.picked(mood);
  const hands = new Hands(canvas, { turn: (x, y) => { if (looking) { looking.yaw -= x; looking.pitch = clamp(looking.pitch - y, -1.4, 1.2); } else camera.turn(x, y); }, zoom: (k) => { camera.far = clamp(camera.far * k, 4, 42); }, key: (code) => { if (!walking) { if (code === "Enter" && !$("go").disabled) begin(); return; } if (code === "KeyM") panel.show("map"); else if (code === "KeyL" && lights.length > 1) setMood((mood + 1) % lights.length); else if (code === "KeyF") panel.full(); else if (code === "Escape") panel.show(null); else if (code === "KeyR") player.back(); else if (/^Digit[1-9]$/.test(code) && views[Number(code[5]) - 1]) goTo(views[Number(code[5]) - 1]); } });

  function setMood(i) { shift = { from: light, to: lights[i], t: 0 }; mood = i; panel.picked(i); if (walking) panel.say(info.moods[i].title, 1.4); }
  function begin() { if (walking) return; walking = true; noises.start(); panel.begin(); camera.yaw = player.yaw; fly(null, still ? 0.01 : 1.6); canvas.focus?.(); if (!info.marks.coins.length) return; panel.say(info.marks.coins.length === 1 ? "One coin is hidden here." : `${info.marks.coins.length} coins lie around here.`, 3.4); }
  function goTo(view) { if (!walking) { tour = views.indexOf(view); return; } const d = view.look.map((v, k) => v - view.eye[k]), l = Math.hypot(...d); looking = { eye: view.eye, yaw: Math.atan2(-d[0], -d[2]), pitch: Math.asin(d[1] / l), fov: view.fov }; fly(looking, 1.3); panel.say(`${view.words}. Walk to go back.`, 3.6); }
  function fly(to, seconds) { flight = { from: cam, to, t: 0, seconds }; }
  function travel(x, y) { const m = info.map.view, k = lens(m.eye, m.look, m.fov, info.map.w / info.map.h), a = (x * 2 - 1) * k.wide, b = (1 - y * 2) * k.tall, dir = [0, 1, 2].map((c) => k.f[c] + k.r[c] * a + k.u[c] * b), hit = eyes.ray(m.eye, m.eye.map((v, c) => v + dir[c] * 4000)), at = hit ? m.eye.map((v, c) => v + dir[c] * 4000 * hit.t) : null; if (!at) return; const water = world.land?.waterAt(at[0], at[2]) ?? null; looking = null; player.place({ p: [at[0], Math.max(at[1] + 0.5, water === null ? -1e9 : water - 3), at[2]], dir: [-Math.sin(player.yaw), 0, -Math.cos(player.yaw)] }); if (!walking) begin(); camera.high = null; }
  const lookOf = (l) => { const c = Math.cos(l.pitch); return { eye: l.eye, look: [l.eye[0] - Math.sin(l.yaw) * c, l.eye[1] + Math.sin(l.pitch), l.eye[2] - Math.cos(l.yaw) * c], fov: l.fov ?? 70, focus: l.eye.map((v, k) => v + [-Math.sin(l.yaw), 0, -Math.cos(l.yaw)][k] * 20) }; };

  // before somebody walks in: a slow way through the views, each a few seconds, with a soft dark moment between them
  function show(dt) {
    const list = views.length ? views : [info.first]; if (still || hash.view !== undefined) { const v = list[clamp(Number(hash.view ?? 1) - 1, 0, list.length - 1)]; black = 1; return { ...v, focus: undefined }; }
    tour += dt / 7.5; const i = Math.floor(tour) % list.length, t = tour % 1, v = list[i], d = v.look.map((q, k) => q - v.eye[k]), l = Math.hypot(...d) || 1, side = [d[2] / l, 0, -d[0] / l], s = (t - 0.5) * (i % 2 ? -1 : 1), way = 5.5, near = t * 2.4; black = list.length > 1 ? clamp(Math.min(t, 1 - t) * 16, 0, 1) : 1; if (tour < 0.5) black = Math.min(1, clock * 1.2);
    return { eye: v.eye.map((q, k) => q + side[k] * s * way + (d[k] / l) * near), look: v.look.map((q, k) => (l < 30 ? v.eye[k] + (d[k] / l) * 30 : q) + side[k] * s * way * 0.4), fov: v.fov };
  }
  function spin(seconds, dt) {
    for (const g of groups) {
      let gone = 0, high = 0; if (g.kind === "coin") { if (player.taken.has(g.mark)) { const t = (taken.get(g.mark) ?? 0) + dt; taken.set(g.mark, t); if (t > 1.2) continue; gone = t; high = t * 9; } else high = Math.sin(seconds * 2 + g.mark.p[0]) * 0.22; }
      const by = g.kind === "mover" ? g.mark.p.map((v, k) => v - g.mark.home[k]) : [0, high, 0], a = g.kind === "coin" ? seconds * 2.2 + g.mark.p[2] + gone * 14 : 0, c = Math.cos(a), s = Math.sin(a), size = gone ? Math.max(0, 1 - gone * 2.4) : 1;
      stage.move(g.name, (parts) => g.list.forEach((i, n) => { const [p, t] = g.home[n], m = g.mark.middle ?? g.mark.p, x = (p[0] - (g.kind === "coin" ? m[0] : 0)) * size, y = (p[1] - (g.kind === "coin" ? m[1] : 0)) * size, z = (p[2] - (g.kind === "coin" ? m[2] : 0)) * size; g.size ??= g.list.map((q) => parts.half.slice(q * 3, q * 3 + 3)); for (let k = 0; k < 3; k++) parts.half[i * 3 + k] = Math.max(0.001, g.size[n][k] * size); const o = g.kind === "coin" ? m : [0, 0, 0]; parts.place.set([o[0] + c * x + s * z + by[0], o[1] + y + by[1], o[2] - s * x + c * z + by[2]], i * 3); for (let k = 0; k < 3; k++) { parts.turn[i * 9 + k] = c * t[k] + s * t[6 + k]; parts.turn[i * 9 + 3 + k] = t[3 + k]; parts.turn[i * 9 + 6 + k] = -s * t[k] + c * t[6 + k]; } }));
    }
  }
  function pose() { let n = 0; const list = stage.moving.player.list.slice().sort((a, b) => a - b), { parts } = world, fake = { count: 0, add: (c, size) => { const i = list[n++]; parts.place.set(c.slice(0, 3), i * 3); parts.turn.set(c.slice(3), i * 9); void size; return i; } }; stage.move("player", () => addFigure(fake, player.p[0], player.p[1] + (player.swims ? 0.4 : 0), player.p[2], player.yaw, player.walk, player.stride, player.air)); }
  function happens(e) {
    noises.play(e.kind);
    if (e.kind === "coin") { panel.counter(player.taken.size, player.passed.size); if (!e.left) panel.say("That was the last coin. All found.", 3); } else if (e.kind === "checkpoint") { panel.counter(player.taken.size, [...player.passed].filter((m) => info.marks.checkpoints.includes(m)).length); panel.say(`Checkpoint ${e.order ?? ""} reached`.replace("  ", " ")); } else if (e.kind === "goal") panel.say("You made it to the goal.", 3.4);
    else if (e.kind === "kill" || e.kind === "fall") { black = 0; camera.high = null; } else if (e.kind === "zone") panel.zone(e.name); else if (e.kind === "near" && e.mark) panel.say(e.mark.say, 3);
  }

  let last = performance.now(), speed = 16, frames = 0, dull = 0; pose(); player.step(0.02, {});
  function frame(now) {
    const dt = Math.min(0.1, (now - last) / 1000 || 0.016); last = now; clock += dt; advance(dt); if (document.visibilityState === "visible") tune(dt * 1000); requestAnimationFrame(frame);
  }
  function advance(dt) {
    if (shift) { shift.t = Math.min(1, shift.t + dt / 0.9); light = between(shift.from, shift.to, ease(shift.t)); light.bySun = shift.to.bySun; if (shift.from.bySun !== shift.to.bySun) { const k = Math.abs(shift.t * 2 - 1); light.dir = shift.t < 0.5 ? shift.from.dir : shift.to.dir; light.sun = (shift.t < 0.5 ? shift.from.sun : shift.to.sun).map((v) => v * k); } stage.setLight(light); if (shift.t === 1) { light = shift.to; stage.setLight(light); shift = null; } }
    const want = walking ? hands.want(camera.yaw) : {}; if (looking && (want.any || want.jump) && (!flight || flight.t > 0.3)) { looking = null; fly(null, 0.9); }
    if (walking) for (const e of player.step(dt, looking ? {} : want)) happens(e); else player.platforms(dt); player.time = clock; spin(clock, dt);
    let next = walking ? (looking ? lookOf(looking) : camera.step(dt, player, want)) : show(dt); if (walking) black = Math.min(1, black + dt * 3);
    if (flight) { flight.t = Math.min(1, flight.t + dt / flight.seconds); const k = ease(flight.t), from = flight.from; if (from) { const far = (v) => { const d = v.look.map((q, i) => q - v.eye[i]), l = Math.hypot(...d) || 1; return d.map((q) => q / l); }, a = far(from), b = far(next), d = a.map((v, i) => v + (b[i] - v) * k), eye = from.eye.map((v, i) => v + (next.eye[i] - v) * k); eye[1] += Math.sin(Math.PI * k) * Math.min(16, Math.hypot(...from.eye.map((v, i) => v - next.eye[i])) * 0.12); next = { eye, look: eye.map((v, i) => v + d[i] * 10), fov: from.fov + (next.fov - from.fov) * k, focus: next.focus }; } if (flight.t === 1) flight = null; }
    cam = next; stage.moving.player.shown = walking || Boolean(hash.figure); if (walking) { pose(); if (!looking && camera.now < 2.4) stage.moving.player.shown = false; panel.where(player.p, camera.yaw); } stage.live = walking;
    stage.draw(cam, clock, { feet: walking ? player.p : null, fade: black });
  }
  // too slow: fewer points; fast enough: more again
  function tune(ms) { speed += (ms - speed) * 0.06; if (++frames < 50) return; if (speed > 24 && stage.scale > 0.5) { stage.scale = Math.max(0.5, stage.scale * 0.86); frames = 0; } else if (speed > 30 && dull === 0 && stage.scale <= 0.5) { dull = 1; stage.set = { ...stage.set, mirror: 0, corners: false, grass: [38, 10, stage.set.grass[2]] }; frames = 0; } else if (speed < 17.6 && stage.scale < stage.set.scale) { stage.scale = Math.min(stage.set.scale, stage.scale * 1.06); frames = 10; } }

  // Paint the walls while the first pictures are already there. A slow machine gets longer turns for painting, so that it ends all the same.
  // #wait draws nothing by itself: then whoever tests the page asks for pictures with walk.advance(seconds) or walk.stage.draw(...).
  const quiet = hash.wait !== undefined; window.walk = { stage, player, camera, info, panel, begin, advance, goTo, setMood, travel, ready: false, get cam() { return cam; } };
  $("start").classList.remove("hidden"); const all = stage.left.length; panel.loading(0); if (!quiet) requestAnimationFrame(frame);
  while (stage.left.length) { const t = performance.now(), turn = quiet ? 400 : Math.max(14, Math.min(250, speed * 1.5)); do stage.paint(); while (stage.left.length && performance.now() - t < turn); panel.loading(Math.min(0.99, 1 - stage.left.length / Math.max(1, all))); await (quiet ? new Promise((next) => setTimeout(next, 0)) : wait()); }
  stage.sunMaps = null;
  const m = info.map, mapLens = lens(m.view.eye, m.view.look, m.view.fov, m.w / m.h), project = (p) => { const d = p.map((v, k) => v - m.view.eye[k]), dot = (a) => d[0] * a[0] + d[1] * a[1] + d[2] * a[2], z = dot(mapLens.f); return [dot(mapLens.r) / z / mapLens.wide / 2 + 0.5, 0.5 - dot(mapLens.u) / z / mapLens.tall / 2]; };
  const shown = stage.moving.player.shown; stage.moving.player.shown = false; for (const g of groups) if (g.kind === "coin") stage.moving[g.name].shown = false; panel.setMap(stage.photo(m.view, m.w, m.h, { clear: true, grass: false }), project); for (const g of groups) stage.moving[g.name].shown = true; stage.moving.player.shown = shown;
  panel.loading(1); window.walk.ready = true; if (hash.start !== undefined) begin();
  for (let i = 0; i < views.length; i++) { await wait(); const own = stage.moving.player.shown; stage.moving.player.shown = false; panel.setPicture(i, stage.photo(views[i], 224, 126)); stage.moving.player.shown = own; }
  document.documentElement.dataset.ready = "yes";
}
function cardName() { try { const gl = document.createElement("canvas").getContext("webgl2"), e = gl.getExtension("WEBGL_debug_renderer_info"); const name = String(gl.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : gl.RENDERER)); gl.getExtension("WEBGL_lose_context")?.loseContext(); return name; } catch { return ""; } }
function sorry(text) { const s = $("sorry"); s.textContent = text; s.classList.remove("hidden"); }
main().catch((error) => { console.error(error); sorry($("sorry").textContent || `Something went wrong: ${error.message}`); });
