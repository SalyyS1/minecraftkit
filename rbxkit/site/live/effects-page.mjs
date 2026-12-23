// The page of effects, sounds and motions. The drawing is done by the kit's own worker (effects-worker.js, out of scripts/lib/fx/page.mjs):
// it draws the pictures of a film ahead, and the page runs them. So no graphics card is needed, and the picture is the one the assistant sees.
const all = (q, from = document) => [...from.querySelectorAll(q)], $ = (id) => document.getElementById(id), data = JSON.parse($("fx-data").textContent), calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const crew = [], waiting = [], open = new Map(); let count = 0, KIT = null, film = null, day = true, view = 1, now = null, sound = true;

const next = () => { for (const w of crew) { if (!w.free) continue; let job; while ((job = waiting.shift()) && job.off?.()) open.delete(job.id); if (!job) return; w.free = false; w.postMessage(job.ask); } };
const ask = (what, { first = false, off } = {}) => new Promise((done) => { const id = ++count, job = { id, off, done, ask: { job: id, ...what } }; open.set(id, job); if (first) waiting.unshift(job); else waiting.push(job); next(); });
const paint = (canvas, shot) => { if (canvas.width !== shot.wide) { canvas.width = shot.wide; canvas.height = shot.high; } canvas.getContext("2d").putImageData(new ImageData(shot.pixels, shot.wide, shot.high), 0, 0); };
async function begin() {
  const [code, kit] = await Promise.all([fetch(data.worker).then((r) => r.text()), fetch(data.worker.replace(".js", ".json")).then((r) => r.json())]); KIT = kit; const link = URL.createObjectURL(new Blob([code], { type: "text/javascript" }));
  for (let i = 0; i < Math.max(2, Math.min(6, (navigator.hardwareConcurrency || 4) - 1)); i++) { const w = new Worker(link); w.free = true; w.onmessage = ({ data: d }) => { w.free = true; const job = open.get(d.job); open.delete(d.job); next(); job?.done(d); }; w.postMessage({ data: kit }); crew.push(w); }
}

// ---- small pictures: each is drawn when it comes near the window
const near = new IntersectionObserver((list) => { for (const e of list) if (e.isIntersecting) { near.unobserve(e.target); const [tab, id] = e.target.dataset.fx.split("/"); ask({ tab, id, t: "best", day: true, view: tab === "effects" ? 1 : 0, wide: 200, high: 125, change: {} }).then((shot) => { paint(e.target.querySelector("canvas"), shot); e.target.classList.add("drawn"); }); } }, { rootMargin: "300px" });

// ---- the film
const entry = (tab, id) => KIT[tab === "pets" ? "figures" : tab].find((e) => e.id === id);
function show(name, { quiet = false } = {}) {
  const [tab, id] = name.split("/"), e = entry(tab, id); if (!e) return; now = name; const button = document.querySelector(`[data-fx="${CSS.escape(name)}"]`), words = tab === "effects" ? data.say[id] : ["", button?.closest("li").querySelector("p").textContent ?? ""];
  $("fx-name").textContent = button?.querySelector("b").textContent ?? id; $("fx-see").textContent = words[0]; $("fx-use").textContent = words[1]; for (const b of all("[data-fx]")) b.setAttribute("aria-pressed", String(b === button));
  const long = tab === "effects" ? e.time + 0.25 : tab === "pets" ? KIT.motions.find((m) => m.id === (id === "ghost" ? "float" : "breathe")).time : e.time * (e.loop ? 1 : 1.25), rate = Math.min(30, 100 / long), n = calm ? 1 : Math.max(2, Math.round(long * rate)), mine = { frames: new Array(n), got: 0, n, long, turn: -1, last: -1, began: performance.now(), e, tab, quiet }; film = mine;
  const order = []; for (const step of [4, 2, 1]) for (let i = 0; i < n; i += step) if (!order.includes(i)) order.push(i);
  for (const i of order) ask({ tab, id, t: calm ? "best" : (i / n) * long, day, view: tab === "effects" ? view : 0, wide: 560, high: 350, change: tab === "pets" ? { motion: id === "ghost" ? "float" : "breathe" } : {} }, { first: i < 8, off: () => film !== mine }).then((shot) => { mine.frames[i] = shot; mine.got++; if (film !== mine) return; $("film-wait").textContent = mine.got < n ? `${data.words.drawing} ${Math.round((mine.got / n) * 100)} %` : ""; if (mine.got === 1) mine.began = performance.now(); document.documentElement.dataset.film = mine.got === n ? name : ""; });
}
(function run() { requestAnimationFrame(run); const f = film; if (!f?.got) return; const t = (performance.now() - f.began) / 1000, turn = Math.floor(t / f.long); let i = Math.floor(((t % f.long) / f.long) * f.n); while (i > 0 && !f.frames[i]) i--; if (f.frames[i] && f.last !== i) { paint($("film"), f.frames[i]); f.last = i; } if (turn !== f.turn) { f.turn = turn; if (turn === 0 && sound && !f.quiet && f.tab === "effects" && f.e.sound) sing(f.e.sound); } })();

// ---- sounds
let ears = null; const tones = new Map(), playing = new Set();
const recipe = (id) => KIT.sounds.find((s) => s.id === id)?.made ?? id;
async function sing(id) {
  try { ears ??= new AudioContext(); ears.resume(); if (!tones.has(id)) tones.set(id, ask({ sound: recipe(id), variant: 0 }, { first: true }).then(({ sound: s }) => { const b = ears.createBuffer(s.right ? 2 : 1, s.left.length, s.rate); b.copyToChannel(s.left, 0); if (s.right) b.copyToChannel(s.right, 1); return { b, loop: s.loop }; })); const { b, loop } = await tones.get(id), node = ears.createBufferSource(), gain = ears.createGain(); node.buffer = b; node.loop = Boolean(loop); node.connect(gain).connect(ears.destination); node.start(); const one = { node, gain, id }; playing.add(one); node.onended = () => { playing.delete(one); mark(); }; if (loop) node.stop(ears.currentTime + 12); mark(); } catch { /* no sound card */ }
}
const mark = () => { const on = new Set([...playing].map((p) => p.id)); for (const b of all("[data-sound]")) b.setAttribute("aria-pressed", String(on.has(b.dataset.sound))); };
const hush = () => { for (const { node, gain } of playing) { gain.gain.setTargetAtTime(0, ears.currentTime, 0.05); node.stop(ears.currentTime + 0.3); } };

begin().then(() => {
  for (const b of all("[data-fx]")) { near.observe(b); b.addEventListener("click", () => { show(b.dataset.fx); if (innerWidth < 1000) $("stage").scrollIntoView({ block: "start", behavior: calm ? "instant" : "smooth" }); }); }
  for (const b of all("[data-sound]")) b.addEventListener("click", () => { const same = [...playing].some((p) => p.id === b.dataset.sound); hush(); if (!same) sing(b.dataset.sound); }); $("hush").addEventListener("click", hush);
  for (const b of all("#fx-views button")) b.addEventListener("click", () => { if (b.dataset.day) day = b.dataset.day === "1"; else view = Number(b.dataset.view); for (const q of all("#fx-views button")) q.setAttribute("aria-pressed", String(q.dataset.day ? (q.dataset.day === "1") === day : Number(q.dataset.view) === view)); show(now, { quiet: true }); });
  $("fx-ears").addEventListener("click", () => { sound = !sound; $("fx-ears").setAttribute("aria-pressed", String(sound)); if (!sound) hush(); }); const linked = /^#(effects|motions|pets)-([\w-]+)$/.exec(location.hash); show(linked ? `${linked[1]}/${linked[2]}` : data.start, { quiet: true }); document.documentElement.dataset.ready = "yes";
}).catch((error) => { console.error(error); document.documentElement.classList.add("no-world"); document.documentElement.dataset.ready = "yes"; });
