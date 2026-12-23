// One HTML file to flip through all effects, sounds, motions and pets, moving and sounding, without Roblox and without internet.
// It carries the same modules that draw the sheets, so the picture in the browser is the picture of the sheet. Workers of the
// browser draw the frames ahead; then they play at full speed.
//   writePage(kitRoot, "out/effects.html", { start: "explosion" })
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));

// Joins our own modules into one script: each becomes a function, imports read what the others gave away.
export function bundle(names, folder = HERE) {
  const done = new Set(), out = ["const M = {};"];
  const take = (name) => {
    if (done.has(name)) return;
    done.add(name);
    let code = readFileSync(join(folder, `${name}.mjs`), "utf8");
    const given = new Set();
    code = code.replace(/^import \{([^}]+)\} from "\.\/([\w-]+)\.mjs";$/gm, (_, list, from) => { take(from); return `const {${list.replace(/ as /g, ": ")}} = M["${from}"];`; });
    if (/^import /m.test(code)) throw new Error(`${name}.mjs needs something the page cannot give: ${/^import .*$/m.exec(code)[0]}`);
    code = code.replace(/^export \{([^}]+)\};$/gm, (_, list) => { for (const one of list.split(",")) given.add(one.trim()); return ""; });
    code = code.replace(/^export (async function|function\*?|const|let|class) (\w+)/gm, (_, kind, title) => { given.add(title); return `${kind} ${title}`; });
    out.push(`(() => {\n${code}\nM["${name}"] = { ${[...given].join(", ")} };\n})();`);
  };
  names.forEach(take);
  return out.join("\n");
}

const WORKER = `
const { View, draw } = M.draw, { cameras, prepare, drawCalls } = M.scene, { ready, momentsOf } = M.list;
let DATA, kept = new Map();
const body = (thing) => ({ id: "body", radius: 3, time: 1, layers: [], colors: {}, stage: { player: false, thing: [thing], at: [0, 0, 0] } });
function sceneOf(o) {
  const key = JSON.stringify([o.tab, o.id, o.change]);
  if (!kept.has(key)) {
    if (kept.size > 90) kept.clear();
    let one, eyes;
    if (o.tab === "effects") { one = ready(DATA.effects.find((e) => e.id === o.id), o.change); }
    else {
      const idle = DATA.motions.find((m) => m.id === "idle"), motion = DATA.motions.find((m) => m.id === (o.tab === "pets" ? o.change.motion ?? "breathe" : o.id)), tools = ["swing", "chop", "dig", "cast", "reel", "hold"];
      const thing = o.tab === "pets" ? { kind: "body", figure: DATA.figures.find((f) => f.id === o.id), motion } : { kind: "body", motion, under: motion.joints.legL ? undefined : idle, tool: tools.includes(o.id), crate: o.id === "carry" };
      one = body(thing); eyes = o.tab === "pets" ? [{ eye: [2.8, 2.5, -6], look: [0, 1.25, 0], fov: 34 }, { eye: [6.4, 1.9, 0.6], look: [0, 1.25, 0], fov: 34 }] : [{ eye: [6.2, 4.4, -7.6], look: [0, 2.9, 0], fov: 40 }, { eye: [10, 3.6, 0.4], look: [0, 2.9, 0], fov: 38 }];
    }
    kept.set(key, { scene: prepare(one), eyes, one, views: new Map() });
  }
  return kept.get(key);
}
onmessage = ({ data: o }) => {
  if (o.data) { DATA = o.data; return; }
  if (o.sound) { const s = M.recipes.render(o.sound, o.variant ?? 0); postMessage({ job: o.job, sound: s }, [s.left.buffer].concat(s.right ? [s.right.buffer] : [])); return; }
  const made = sceneOf(o), name = [o.view, o.wide, o.high].join();
  if (!made.views.has(name)) made.views.set(name, new View(Object.assign({}, (made.eyes ?? cameras(made.one.stage, o.wide, o.high))[o.view], { wide: o.wide, high: o.high })));
  const t = o.t === "best" ? (o.tab === "effects" ? momentsOf(made.one)[2] : 0.4) : o.t, shot = draw(made.scene, made.views.get(name), t, { day: o.day }), n = o.wide * o.high, full = new Uint8ClampedArray(n * 4);
  for (let i = 0; i < n; i++) { full[i * 4] = shot.bytes[i * 3]; full[i * 4 + 1] = shot.bytes[i * 3 + 1]; full[i * 4 + 2] = shot.bytes[i * 3 + 2]; full[i * 4 + 3] = 255; }
  postMessage({ job: o.job, wide: o.wide, high: o.high, pixels: full, alive: shot.alive }, [full.buffer]);
};`;

const STYLE = `
:root { --back: #15171c; --card: #1e2128; --line: #30343e; --text: #e9e6df; --soft: #a2a6b0; --hot: #ffc24b; color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; background: var(--back); color: var(--text); font: 15px/1.5 system-ui, "Segoe UI", sans-serif; }
header { display: flex; flex-wrap: wrap; gap: 10px 18px; align-items: center; padding: 12px 20px; border-bottom: 1px solid var(--line); position: sticky; top: 0; background: var(--back); z-index: 3; }
h1 { font-size: 17px; margin: 0 12px 0 0; }
button, input, select { font: inherit; color: inherit; background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 6px 13px; }
button { cursor: pointer; } button:hover { border-color: var(--soft); } button[aria-pressed=true] { background: var(--hot); color: #201805; border-color: var(--hot); font-weight: 600; }
button:focus-visible, .tile:focus-visible, input:focus-visible { outline: 2px solid var(--hot); outline-offset: 2px; }
main { display: grid; grid-template-columns: minmax(340px, 1fr) minmax(440px, 620px); gap: 20px; padding: 18px 20px; align-items: start; }
#stage { position: sticky; top: 76px; background: var(--card); border: 1px solid var(--line); border-radius: 14px; overflow: hidden; }
#big { width: 100%; display: block; background: #0c0d10; aspect-ratio: 16 / 10; image-rendering: auto; }
#facts { padding: 14px 18px 18px; } #facts h2 { margin: 0; font-size: 20px; } #facts p { margin: 4px 0 10px; color: var(--soft); }
.row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 10px 0; }
code { display: block; background: #101217; border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; font: 13px/1.5 ui-monospace, Consolas, monospace; white-space: pre-wrap; overflow-wrap: anywhere; }
.sw { width: 30px; height: 30px; padding: 0; border-radius: 50%; }
h3 { margin: 18px 0 8px; font-size: 14px; color: var(--soft); font-weight: 600; } h3:first-child { margin-top: 0; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(164px, 1fr)); gap: 10px; }
.tile { background: var(--card); border: 1px solid var(--line); border-radius: 10px; overflow: hidden; cursor: pointer; text-align: left; padding: 0; } .tile:hover { border-color: var(--soft); } .tile[aria-current=true] { border-color: var(--hot); box-shadow: 0 0 0 1px var(--hot); }
.tile canvas { width: 100%; display: block; aspect-ratio: 16 / 10; background: #0c0d10; } .tile b { display: block; padding: 6px 10px 0; font-weight: 600; font-size: 14px; } .tile span { display: block; padding: 0 10px 8px; color: var(--soft); font-size: 12.5px; }
.sound { padding: 9px 12px; } .sound b { padding: 0; } .sound span { padding: 0; }
#wait { position: absolute; right: 12px; top: 10px; color: #fff; font-size: 12px; background: #0009; padding: 2px 8px; border-radius: 6px; } #hold { position: relative; }
@media (max-width: 960px) { main { grid-template-columns: 1fr; } #stage { position: static; order: -1; } header { position: static; } }`;

const CLIENT = `
const $ = (id) => document.getElementById(id), groups = { fight: "Fights and magic", reward: "Rewards and rounds", move: "Moving", work: "Work and nature", place: "Places and weather" };
const state = { tab: "effects", id: null, day: true, view: 0, color: null, radius: 1, sound: false, motion: "breathe" };
// ---- workers
const source = $("worker").textContent, link = URL.createObjectURL(new Blob([source], { type: "text/javascript" })), crew = [], waiting = [], open = new Map(); let count = 0;
for (let i = 0; i < Math.max(2, Math.min(8, (navigator.hardwareConcurrency || 4) - 1)); i++) { const w = new Worker(link); w.free = true; w.onmessage = ({ data }) => { w.free = true; const job = open.get(data.job); open.delete(data.job); next(); if (job) job.done(data); }; w.onerror = (e) => { $("wait").hidden = false; $("wait").textContent = "This browser cannot draw: " + e.message; }; w.postMessage({ data: DATA }); crew.push(w); }
function next() { for (const w of crew) { if (!w.free) continue; let job; while ((job = waiting.shift()) && job.off?.()) open.delete(job.id); if (!job) return; w.free = false; w.postMessage(job.ask); } }
const ask = (what, { first = false, off } = {}) => new Promise((done) => { const id = ++count, job = { id, off, done, ask: Object.assign({ job: id }, what) }; open.set(id, job); first ? waiting.unshift(job) : waiting.push(job); next(); });
const paint = (canvas, shot) => { if (canvas.width !== shot.wide) { canvas.width = shot.wide; canvas.height = shot.high; } canvas.getContext("2d").putImageData(new ImageData(shot.pixels, shot.wide, shot.high), 0, 0); };
// ---- sounds
let ears; const tones = new Map(), playing = new Set();
async function sing(id, variant = 0, loop = false) {
  ears ??= new AudioContext(); ears.resume(); const key = id + variant;
  if (!tones.has(key)) tones.set(key, ask({ sound: recipe(id), variant }, { first: true }).then(({ sound: s }) => { const b = ears.createBuffer(s.right ? 2 : 1, s.left.length, s.rate); b.copyToChannel(s.left, 0); if (s.right) b.copyToChannel(s.right, 1); return { b, loop: s.loop }; }));
  const { b, loop: goes } = await tones.get(key), node = ears.createBufferSource(), gain = ears.createGain(); node.buffer = b; node.loop = loop && goes; gain.gain.value = 0.9; node.connect(gain).connect(ears.destination); node.start(); const one = { node, gain }; playing.add(one); node.onended = () => playing.delete(one);
  if (goes && !loop) node.stop(ears.currentTime + 4); return one;
}
const hush = () => { for (const { node, gain } of playing) { gain.gain.setTargetAtTime(0, ears.currentTime, 0.05); node.stop(ears.currentTime + 0.3); } };
const recipe = (id) => DATA.sounds.find((s) => s.id === id)?.made ?? id;
// ---- the big picture: frames are drawn ahead and then run
let film = null;
function film_(first) {
  const e = entry(); if (!e || state.tab === "sounds") { film = null; return; }
  const long = state.tab === "effects" ? e.time + 0.25 : state.tab === "pets" ? DATA.motions.find((m) => m.id === state.motion).time : e.time * (e.loop ? 1 : 1.25), rate = Math.min(30, 110 / long), n = Math.max(2, Math.round(long * rate)), mine = { frames: new Array(n), n, long, began: performance.now(), got: 0, turn: -1 }; film = mine;
  const change = state.tab === "pets" ? { motion: state.motion } : { color: state.color ?? undefined, radius: state.radius === 1 ? undefined : e.radius * state.radius };
  const order = []; for (const step of [4, 2, 1]) for (let i = 0; i < n; i += step) if (!order.includes(i)) order.push(i);
  for (const i of order) ask({ tab: state.tab, id: e.id, t: (i / n) * long, day: state.day, view: state.view, wide: 560, high: 350, change }, { first: first && i < 8, off: () => film !== mine }).then((shot) => { mine.frames[i] = shot; mine.got++; $("wait").hidden = mine.got === n || film !== mine; $("wait").textContent = "drawing " + Math.round((mine.got / n) * 100) + " %"; if (mine.got === 1) mine.began = performance.now(); });
}
(function run() { requestAnimationFrame(run); const f = film; if (!f || !f.got) return; const t = (performance.now() - f.began) / 1000, turn = Math.floor(t / f.long); let i = Math.floor(((t % f.long) / f.long) * f.n); while (i > 0 && !f.frames[i]) i--; if (f.frames[i] && f.last !== i) { paint($("big"), f.frames[i]); f.last = i; } if (turn !== f.turn) { f.turn = turn; const e = entry(); if (state.sound && state.tab === "effects" && e.sound) sing(e.sound); if (state.sound && state.tab === "effects" && e.lands) setTimeout(() => state.sound && film === f && sing(e.lands), e.travel * 1000); } })();
// ---- lists
const entry = () => DATA[state.tab === "pets" ? "figures" : state.tab].find((e) => e.id === state.id);
const el = (tag, props = {}, kids = []) => { const e = Object.assign(document.createElement(tag), props); for (const k of [kids].flat()) e.append(k); return e; };
const cached = new Map();
function tile(e, tab) {
  if (tab === "sounds") return el("button", { className: "tile sound", id: "t-" + e.id, onclick: () => choose(e.id) }, [el("b", { textContent: e.id }), el("span", { textContent: e.use })]);
  const canvas = el("canvas", { width: 200, height: 125 }), key = tab + e.id;
  (cached.get(key) ? Promise.resolve(cached.get(key)) : ask({ tab, id: e.id, t: "best", day: true, view: tab === "effects" ? 1 : 0, wide: 200, high: 125, change: {} })).then((shot) => { cached.set(key, shot); paint(canvas, shot); });
  return el("button", { className: "tile", id: "t-" + e.id, onclick: () => choose(e.id) }, [canvas, el("b", { textContent: e.name ?? e.id }), el("span", { textContent: e.use })]);
}
function list() {
  const words = $("find").value.toLowerCase().split(/\\s+/).filter(Boolean), all = DATA[state.tab === "pets" ? "figures" : state.tab].filter((e) => words.every((w) => (e.id + " " + (e.name ?? "") + " " + e.use + " " + (e.group ?? "")).toLowerCase().includes(w))), box = $("list"); box.replaceChildren();
  const parts = state.tab === "effects" ? Object.entries(groups) : state.tab === "sounds" ? DATA.groups.map((g) => [g.id, g.id[0].toUpperCase() + g.id.slice(1) + ": " + g.use]) : [[undefined, state.tab === "motions" ? "Motions for figures and real characters" : "Pets and creatures of simple shapes"]];
  for (const [id, title] of parts) { const some = all.filter((e) => id === undefined || e.group === id); if (some.length) box.append(el("h3", { textContent: title }), el("div", { className: "grid" }, some.map((e) => tile(e, state.tab)))); }
  if (!all.length) box.append(el("p", { textContent: "Nothing fits these words." }));
  mark();
}
const mark = () => { for (const t of document.querySelectorAll(".tile")) t.setAttribute("aria-current", t.id === "t-" + state.id); };
function lines(e) {
  const q = JSON.stringify(e.id);
  if (state.tab === "sounds") return "Sounds.play(" + q + (e.flat || e.group === "interface" ? "" : ", position") + ")";
  if (state.tab === "motions") return "Motion.on(model):" + (e.loop && ["carry", "hold"].includes(e.id) ? "hold(" + q + ", true)" : "play(" + q + ")");
  if (state.tab === "pets") return "Figures.pet(" + q + ", player)";
  const o = []; if (e.travel) o.push("to = enemy"); if (state.radius !== 1) o.push("radius = " + Math.round(e.radius * state.radius * 10) / 10); if (state.color) o.push('color = Color3.fromHex("' + state.color + '")'); if (e.holds && !["loop"].includes(e.kind)) o.push("time = 4");
  return "Effects.play(" + q + ", " + (e.where === "point" ? "position" : e.kind === "status" ? "character" : "position") + (o.length ? ", { " + o.join(", ") + " }" : "") + ")" + (e.holds && e.kind === "loop" ? "      -- runs until :stop()" : "");
}
function facts() {
  const e = entry(), box = $("facts"); if (!e) return; box.replaceChildren(el("h2", { textContent: e.name ?? e.id }), el("p", { textContent: e.use + (e.see ? ". " + e.see : "") }));
  const press = (text, on, fn) => { const b = el("button", { textContent: text, onclick: fn }); b.setAttribute("aria-pressed", on); return b; }, again = () => { facts(); film_(true); };
  if (state.tab !== "sounds") {
    box.append(el("div", { className: "row" }, [press("Day", state.day, () => { state.day = true; again(); }), press("Night", !state.day, () => { state.day = false; again(); }), press(state.tab === "effects" ? "Player" : "Front", state.view === 0, () => { state.view = 0; again(); }), press(state.tab === "effects" ? "Close" : "Side", state.view === 1, () => { state.view = 1; again(); })].concat(state.tab === "effects" ? [press("Sound", state.sound, () => { state.sound = !state.sound; facts(); if (state.sound && e.sound) sing(e.sound); })] : [])));
    if (state.tab === "pets") box.append(el("div", { className: "row" }, ["breathe", "hop", "float"].map((m) => press(m, state.motion === m, () => { state.motion = m; again(); }))));
    if (state.tab === "effects") {
      const dots = [null, "#FF5A4E", "#FF9F2E", "#FFD84A", "#5CD66A", "#3EC6FF", "#5B7BFF", "#B06BFF", "#FF77C0", "#F4F6FF"].map((c) => { const b = el("button", { className: "sw", title: c ?? "own colours", ariaLabel: c ?? "own colours", onclick: () => { state.color = c; again(); } }); b.style.background = c ?? "conic-gradient(#f55,#fc4,#5d6,#4cf,#96f,#f55)"; b.style.outline = state.color === c ? "2px solid var(--hot)" : ""; return b; });
      const size = el("input", { type: "range", min: 0.5, max: 2, step: 0.25, value: state.radius, ariaLabel: "size", oninput: (x) => { state.radius = Number(x.target.value); $("code").textContent = lines(e); }, onchange: again });
      box.append(el("div", { className: "row" }, dots), el("div", { className: "row" }, [el("span", { textContent: "Reach" }), size, el("span", { textContent: Math.round(e.radius * state.radius * 10) / 10 + " studs" })]));
    }
  } else {
    const n = e.variants ?? 1; box.append(el("div", { className: "row" }, Array.from({ length: n }, (_, i) => el("button", { textContent: n > 1 ? "Play " + (i + 1) : "Play", onclick: () => { hush(); sing(e.id, i, e.loop); } })).concat(el("button", { textContent: "Stop", onclick: () => ears && hush() }))));
    box.append(el("p", { textContent: "You hear the version made by code. In the game the first one that is there is taken: your own upload" + (e.store ? ", then the free store sound " + e.store.map((s) => '"' + s[1] + '" (' + s[2] + ")").join(" or ") : "") + (e.builtin ? ", then a built-in file" : "") + "." }));
  }
  const cost = COST[e.id]; box.append(el("code", { id: "code", textContent: lines(e) }), el("div", { className: "row" }, [el("button", { textContent: "Copy", onclick: (x) => { navigator.clipboard?.writeText(lines(e)); x.target.textContent = "Copied"; } }), el("span", { textContent: state.tab === "effects" && cost ? cost.calls + " draw calls (" + cost.light + " on weak phones), at most " + cost.particles + " things at once, " + (e.holds ? "goes on" : e.time + " s") : e.time ? e.time + " s" + (e.loop ? ", goes on" : "") : "" })]));
}
function choose(id) { state.id = id; state.color = null; state.radius = 1; if (state.tab === "pets") state.motion = id === "ghost" ? "float" : "breathe"; mark(); facts(); film_(true); if (state.tab === "sounds") { hushIfAny(); sing(id, 0, false); } location.hash = state.tab + "/" + id; }
const hushIfAny = () => ears && hush();
function open_(tab, id) { state.tab = tab; state.view = 0; for (const b of document.querySelectorAll("[data-tab]")) b.setAttribute("aria-pressed", b.dataset.tab === tab); $("hold").style.display = tab === "sounds" ? "none" : ""; list(); const all = DATA[tab === "pets" ? "figures" : tab], e = all.find((x) => x.id === id) ?? all[0]; state.id = e.id; state.color = null; state.radius = 1; if (tab === "pets") state.motion = e.id === "ghost" ? "float" : "breathe"; mark(); facts(); film_(true); }
for (const b of document.querySelectorAll("[data-tab]")) b.onclick = () => { hushIfAny(); open_(b.dataset.tab); }; $("find").oninput = list;
document.onkeydown = (x) => { if (x.target === $("find")) return; const all = [...document.querySelectorAll(".tile")], i = all.findIndex((t) => t.id === "t-" + state.id); if (["ArrowRight", "ArrowDown"].includes(x.key)) { x.preventDefault(); all[Math.min(i + 1, all.length - 1)]?.click(); all[Math.min(i + 1, all.length - 1)]?.scrollIntoView({ block: "nearest" }); } if (["ArrowLeft", "ArrowUp"].includes(x.key)) { x.preventDefault(); all[Math.max(i - 1, 0)]?.click(); all[Math.max(i - 1, 0)]?.scrollIntoView({ block: "nearest" }); } if (x.key === "n") { state.day = !state.day; facts(); film_(true); } };
const [tab0, id0] = (location.hash.slice(1) || START).split("/"); open_(["effects", "sounds", "motions", "pets"].includes(tab0) ? tab0 : "effects", id0);`;

export function page(kit, { start = "effects/explosion", costs = {} } = {}) {
  const read = (name) => JSON.parse(readFileSync(join(kit, "data", name), "utf8")), safe = (text) => text.replace(/<\/(script)/gi, "<\\/$1");
  const sounds = read("sounds.json"), data = { effects: read("effects.json").effects, sounds: sounds.sounds, groups: sounds.groups, motions: read("motions.json").motions, figures: read("figures.json").figures };
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>RBXKit effects</title><style>${STYLE}</style></head><body>
<header><h1>RBXKit</h1><button data-tab="effects">Effects</button><button data-tab="sounds">Sounds</button><button data-tab="motions">Motions</button><button data-tab="pets">Pets</button><input id="find" type="search" placeholder="Search: coin, fire, win" aria-label="Search"></header>
<main><section id="list"></section><section id="stage"><div id="hold"><canvas id="big" width="560" height="350"></canvas><div id="wait">drawing</div></div><div id="facts"></div></section></main>
<script id="worker" type="text/plain">${safe(bundle(["draw", "scene", "list", "recipes"]))}\n${safe(WORKER)}</script>
<script>const DATA = ${safe(JSON.stringify(data))}, COST = ${JSON.stringify(costs)}, START = ${JSON.stringify(start)};\n${safe(CLIENT)}</script>
</body></html>
`;
}

export function writePage(kit, file, options) {
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, page(kit, options));
  return file;
}
