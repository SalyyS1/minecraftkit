// The page of the world kit: the wheel changes the picture, and every piece can be turned in the browser.
import { Place } from "./place.mjs";

const all = (q, from = document) => [...from.querySelectorAll(q)], $ = (id) => document.getElementById(id), calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---- light
for (const b of all("[data-light]")) b.addEventListener("click", () => {
  for (const q of all("[data-light]")) q.setAttribute("aria-pressed", String(q === b)); $("light-name").textContent = b.dataset.name; $("light-say").textContent = b.dataset.words;
  for (const img of all(".light-picture img")) { const on = img.dataset.of === b.dataset.light; if (on && !img.src) img.src = img.dataset.src; img.hidden = !on; }
});

// ---- one piece on its plate
const data = JSON.parse($("things").textContent), box = $("turn"), canvas = box.querySelector("canvas"), MOOD = { island: "sea-morning", hearth: "storybook", sunny: "toy-day", lantern: "campfire-evening", neon: "city-sundown", orbit: "bright-shop" };
let place = null, yaw = 0.62, pitch = 0.3, far = 1, held = null, idle = 0, turnNo = 0;
function view(m) {
  const mid = m.lo.map((v, k) => (v + m.hi[k]) / 2), r = Math.hypot(...m.lo.map((v, k) => m.hi[k] - v)) / 2, d = (r / Math.sin((16 * Math.PI) / 180)) * 0.92 * far, c = Math.cos(pitch);
  return { eye: [mid[0] + Math.sin(yaw) * c * d, mid[1] + Math.sin(pitch) * d, mid[2] + Math.cos(yaw) * c * d], look: mid, fov: 32, drift: 0 };
}
async function turn(id) {
  const m = data.things[id], li = $(`piece-${id}`), mine = ++turnNo; box.querySelector("h3").textContent = li.querySelector("b").textContent; box.querySelector(".size").textContent = li.querySelector("small").textContent; box.querySelector(".words").textContent = li.querySelector("p").textContent; box.classList.add("wait"); box.showModal();
  const fresh = canvas.cloneNode(); canvas2().replaceWith(fresh); hands(fresh); yaw = 0.62; pitch = 0.3; far = 1; idle = 0; stop();
  try {
    const made = await Place.load(fresh, { file: `${data.at}${id}.world` }, { detail: matchMedia("(pointer: coarse)").matches ? 1 : 2, moods: data.moods, still: calm }); if (mine !== turnNo) return;
    made.fit(1.75); made.mood(MOOD[m.style], 0); made.go(view(m), 0); await made.paint(); if (mine !== turnNo || !box.open) return; place = made; box.classList.remove("wait");
    const step = made.step.bind(made); made.step = (dt, w) => { if (held === null && !calm && idle <= 0) yaw += dt * 0.42; idle -= dt; made.view = view(m); step(dt, w); }; made.start(); document.documentElement.dataset.turned = id;
  } catch (error) { console.error(error); box.close(); }
}
const canvas2 = () => box.querySelector("canvas"); function stop() { place?.stop(); place?.stage.gl.getExtension("WEBGL_lose_context")?.loseContext(); place = null; }
function hands(c) {
  c.addEventListener("pointerdown", (e) => { held = [e.pointerId, e.clientX, e.clientY]; c.setPointerCapture(e.pointerId); }); c.addEventListener("pointermove", (e) => { if (!held || held[0] !== e.pointerId) return; yaw -= (e.clientX - held[1]) * 0.009; pitch = Math.max(-0.05, Math.min(1.35, pitch + (e.clientY - held[2]) * 0.007)); held = [e.pointerId, e.clientX, e.clientY]; idle = 3; });
  for (const end of ["pointerup", "pointercancel"]) c.addEventListener(end, () => { held = null; }); c.addEventListener("wheel", (e) => { e.preventDefault(); far = Math.max(0.45, Math.min(2.2, far * Math.exp(e.deltaY * 0.0012))); }, { passive: false });
  c.addEventListener("keydown", (e) => { const s = { ArrowLeft: [-0.16, 0], ArrowRight: [0.16, 0], ArrowUp: [0, 0.1], ArrowDown: [0, -0.1] }[e.key]; if (!s) return; e.preventDefault(); yaw += s[0]; pitch = Math.max(-0.05, Math.min(1.35, pitch + s[1])); idle = 3; });
}
box.addEventListener("close", () => { turnNo++; stop(); }); box.addEventListener("click", (e) => { if (e.target === box) box.close(); }); if (canvas.getContext && document.createElement("canvas").getContext("webgl2")) for (const b of all("[data-turn]")) b.addEventListener("click", () => turn(b.dataset.turn)); else document.documentElement.classList.add("no-world");
document.documentElement.dataset.ready = "yes";
