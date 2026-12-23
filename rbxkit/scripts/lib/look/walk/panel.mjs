// Everything of the walk page that is no 3D: first screen, buttons, panels, map, counters, thumbs.
//   const panel = new Panel(info, { go, view, mood, travel, sound })      the functions are called when somebody presses something
const ICONS = {
  view: "M4 8h3l1.6-2.4h6.8L17 8h3v11H4zM12 16.4a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4z", light: "M12 16.6a4.6 4.6 0 1 0 0-9.2 4.6 4.6 0 0 0 0 9.2zM12 2.6v1.8M12 19.6v1.8M2.6 12h1.8M19.6 12h1.8M5.4 5.4l1.2 1.2M17.4 17.4l1.2 1.2M5.4 18.6l1.2-1.2M17.4 6.6l1.2-1.2",
  map: "M9 4.5L3.5 6.8v12.7L9 17.2l6 2.3 5.5-2.3V4.5L15 6.8zM9 4.5v12.7M15 6.8v12.7", sound: "M4 9.6v4.8h3.4L12 18.6V5.4L7.4 9.6zM15.4 9.2a4 4 0 0 1 0 5.6M17.9 6.7a7.6 7.6 0 0 1 0 10.6", mute: "M4 9.6v4.8h3.4L12 18.6V5.4L7.4 9.6zM16 9.8l4.4 4.4M20.4 9.8L16 14.2",
  full: "M4 9V4.5h4.5M20 9V4.5h-4.5M4 15v4.5h4.5M20 15v4.5h-4.5", jump: "M12 19V6M6.2 11.6L12 5.6l5.8 6",
};
const icon = (name) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[name]}"/></svg>`;
const make = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const $ = (id) => document.getElementById(id);

export class Panel {
  constructor(info, act) {
    this.info = info; this.act = act; this.open = null; this.sound = true;
    const tools = $("tools"), button = (name, title, press) => { const b = make("button", { id: name, title, innerHTML: icon(name), onclick: press }); b.setAttribute("aria-label", title); tools.append(b); return b; };
    this.buttons = {
      views: info.views.length ? button("view", "Places to see", () => this.show("views")) : null, lights: info.moods.length > 1 ? button("light", "Change the light (L)", () => this.show("lights")) : null, map: button("map", "Map (M)", () => this.show("map")),
      sound: button("sound", "Sound", () => { this.sound = !this.sound; this.buttons.sound.innerHTML = icon(this.sound ? "sound" : "mute"); act.sound(this.sound); }), full: document.documentElement.requestFullscreen ? button("full", "Full screen (F)", () => this.full()) : null,
    };
    for (const b of tools.children) b.id = `do-${b.id}`;
    if (this.buttons.full) this.buttons.full.id = "full";
    $("jump").innerHTML = icon("jump"); this.panels = { views: this.makeViews(), lights: this.makeLights(), map: this.makeMap() };
    $("go").onclick = () => act.go(); this.counter(); addEventListener("pointerdown", (e) => { if (this.open && !e.target.closest(".panel") && !e.target.closest("#tools")) this.show(null); }, true);
  }
  full() { if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen().catch(() => {}); }
  show(name) {
    if (this.open) { this.panels[this.open].classList.add("hidden"); this.buttons[this.open]?.classList.remove("on"); }
    this.open = name === this.open ? null : name;
    if (this.open) { this.panels[name].classList.remove("hidden"); this.buttons[name]?.classList.add("on"); this.act.opened?.(name); }
  }
  makePanel(id, title) { const p = make("section", { id, className: "panel hidden" }, make("h2", { textContent: title })); p.setAttribute("aria-label", title); document.body.append(p); return p; }
  makeViews() { const p = this.makePanel("views", "Places to see"); this.pictures = this.info.views.map((v, i) => { const c = make("canvas", { width: 224, height: 126 }); p.append(make("button", { className: "view", onclick: () => { this.show(null); this.act.view(i); } }, c, make("span", { textContent: v.words }))); return c; }); return p; }
  makeLights() {
    const p = this.makePanel("lights", "Light"), css = (c) => `rgb(${c.map((v) => Math.round(v * 255)).join(",")})`;
    this.lights = this.info.moods.map((m, i) => { const b = make("button", { className: "light", onclick: () => this.act.mood(i) }, make("i", { style: `background:linear-gradient(to bottom, ${css(m.swatch[0])}, ${css(m.swatch[1])} 58%, ${css(m.swatch[2])} 59%)` }), make("span", {}, make("b", { textContent: m.title }), make("small", { textContent: m.say }))); p.append(b); return b; });
    return p;
  }
  picked(i) { this.lights.forEach((b, n) => b.classList.toggle("on", n === i)); }
  makeMap() {
    const p = this.makePanel("map", "Map"), canvas = make("canvas", { width: this.info.map.w, height: this.info.map.h }), sheet = make("div", { className: "sheet" }, canvas); this.sheet = canvas; this.pins = [];
    for (const l of this.info.map.labels) if (l.say) { const pin = make("span", { className: `pin ${l.kind}`, textContent: l.say }); this.pins.push([pin, l.p]); sheet.append(pin); }
    this.you = make("i", { id: "you" }); sheet.append(this.you); sheet.onclick = (e) => { const r = canvas.getBoundingClientRect(); this.act.travel((e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height); this.show(null); }; p.append(sheet, make("p", { textContent: "Press a place on the map to go there." })); return p;
  }
  // The pictures come from the 3D part once the walls are painted.
  setMap(data, project) { const { w, h } = this.info.map; this.project = project; const image = new ImageData(data, w, h); this.sheet.getContext("2d").putImageData(image, 0, 0); for (const [pin, p] of this.pins) { const [x, y] = project(p); pin.style.left = `${x * 100}%`; pin.style.top = `${y * 100}%`; if (x < 0 || y < 0.03 || x > 1 || y > 1) pin.classList.add("hidden"); } const s = $("small"); s.width = s.height = 296; $("small").onclick = () => this.show("map"); s.classList.remove("hidden"); }
  setPicture(i, data) { this.pictures[i]?.getContext("2d").putImageData(new ImageData(data, 224, 126), 0, 0); }
  where(p, yaw) {
    if (!this.project) return; const [x, y] = this.project(p);
    if (this.open === "map") { this.you.style.left = `${x * 100}%`; this.you.style.top = `${y * 100}%`; this.you.style.transform = `rotate(${-yaw}rad)`; }
    const c = $("small"); if (!c.offsetParent) return; const g = c.getContext("2d"), n = c.width, { w, h, scale } = this.info.map, k = (n / 150) / scale; // about 150 studs across
    g.save(); g.fillStyle = "#24343e"; g.fillRect(0, 0, n, n); g.translate(n / 2, n / 2); g.rotate(yaw); g.scale(k, k); g.drawImage(this.sheet, -x * w, -y * h); g.fillStyle = "#ffc53d"; for (const q of this.info.coins?.() ?? []) { const [a, b] = this.project(q); g.beginPath(); g.arc((a - x) * w, (b - y) * h, 5 / k, 0, 7); g.fill(); } g.restore();
    g.fillStyle = "#17191f"; g.strokeStyle = "#fff"; g.lineWidth = 5; g.lineJoin = "round"; g.beginPath(); g.moveTo(n / 2, n / 2 - 17); g.lineTo(n / 2 + 13, n / 2 + 13); g.lineTo(n / 2, n / 2 + 6); g.lineTo(n / 2 - 13, n / 2 + 13); g.closePath(); g.stroke(); g.fill();
  }
  counter(coins = 0, steps = 0) {
    const box = $("count"), { coin, step } = this.info.counts; if (!this.chips) { this.chips = {}; if (coin) box.append((this.chips.coin = make("div", { className: "chip" }, make("i"), make("span"), make("em")))); if (step) box.append((this.chips.step = make("div", { className: "chip" }, make("i", { className: "flag" }), make("span"), make("em")))); }
    for (const [name, now, all] of [["coin", coins, coin], ["step", steps, step]]) { const c = this.chips[name]; if (!c) continue; const old = c.children[1].textContent; c.children[1].textContent = String(now); c.children[2].textContent = `of ${all}`; if (old !== "" && old !== String(now)) { c.classList.remove("pop"); void c.offsetWidth; c.classList.add("pop"); } }
  }
  say(text, seconds = 2.4) { const s = $("say"); clearTimeout(this.saying); if (!text) { s.classList.remove("on"); return; } s.textContent = text; s.classList.add("on"); this.saying = setTimeout(() => s.classList.remove("on"), seconds * 1000); }
  loading(part) { const b = $("bar"); b.firstElementChild.style.width = `${Math.round(part * 100)}%`; if (part >= 1) { b.classList.add("hidden"); $("keys").classList.remove("hidden"); $("go").disabled = false; $("go").textContent = "Walk in"; } }
  begin() { $("start").classList.add("gone"); for (const id of ["tools", "name", "count"]) $(id).classList.remove("hidden"); if (this.project) $("small").classList.remove("hidden"); if (document.body.classList.contains("touch")) for (const id of ["stick", "jump"]) $(id).classList.remove("hidden"); setTimeout(() => $("start").remove(), 700); }
  zone(name) { $("name").lastElementChild.textContent = name ?? ""; }
}

// Keys, mouse and thumbs become { x, z, jump } and turns of the camera.
export class Hands {
  constructor(canvas, { turn, zoom, key }) {
    this.keys = new Set(); this.stick = [0, 0]; this.jumping = false; this.turns = new Map(); const typing = (e) => /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName);
    addEventListener("keydown", (e) => { if (typing(e) || e.ctrlKey || e.metaKey || e.altKey) return; if (/^(Arrow|Space)/.test(e.code)) e.preventDefault(); if (!e.repeat) key(e.code); this.keys.add(e.code); }); addEventListener("keyup", (e) => this.keys.delete(e.code)); addEventListener("blur", () => { this.keys.clear(); this.stick = [0, 0]; });
    canvas.addEventListener("pointerdown", (e) => { this.touch(e.pointerType); canvas.setPointerCapture?.(e.pointerId); this.turns.set(e.pointerId, [e.clientX, e.clientY]); canvas.classList.add("turning"); });
    canvas.addEventListener("pointermove", (e) => {
      const last = this.turns.get(e.pointerId); if (!last) return; const dx = e.clientX - last[0], dy = e.clientY - last[1];
      if (this.turns.size === 2) { const other = [...this.turns].find(([id]) => id !== e.pointerId)[1], before = Math.hypot(last[0] - other[0], last[1] - other[1]), after = Math.hypot(e.clientX - other[0], e.clientY - other[1]); if (before > 8) zoom(before / Math.max(8, after)); } else { const k = e.pointerType === "touch" ? 0.0062 : 0.0044; turn(dx * k, dy * k); }
      this.turns.set(e.pointerId, [e.clientX, e.clientY]);
    });
    const end = (e) => { this.turns.delete(e.pointerId); if (!this.turns.size) canvas.classList.remove("turning"); }; canvas.addEventListener("pointerup", end); canvas.addEventListener("pointercancel", end); canvas.addEventListener("contextmenu", (e) => e.preventDefault());
    canvas.addEventListener("wheel", (e) => { e.preventDefault(); zoom(Math.exp(Math.sign(e.deltaY) * Math.min(0.2, Math.abs(e.deltaY) * 0.0016))); }, { passive: false });
    const stick = $("stick"), knob = stick.firstElementChild; let held = null; const drag = (e) => { const r = stick.getBoundingClientRect(), half = r.width / 2, x = (e.clientX - r.left - half) / half, y = (e.clientY - r.top - half) / half, l = Math.max(1, Math.hypot(x, y)); this.stick = [x / l, y / l]; knob.style.transform = `translate(${(x / l) * half * 0.62}px, ${(y / l) * half * 0.62}px)`; };
    stick.addEventListener("pointerdown", (e) => { held = e.pointerId; stick.setPointerCapture?.(e.pointerId); drag(e); }); stick.addEventListener("pointermove", (e) => { if (e.pointerId === held) drag(e); }); const let2 = (e) => { if (e.pointerId !== held) return; held = null; this.stick = [0, 0]; knob.style.transform = ""; }; stick.addEventListener("pointerup", let2); stick.addEventListener("pointercancel", let2);
    const jump = $("jump"); jump.addEventListener("pointerdown", (e) => { e.preventDefault(); this.jumping = true; }); for (const end2 of ["pointerup", "pointercancel", "pointerleave"]) jump.addEventListener(end2, () => { this.jumping = false; });
    if (matchMedia("(pointer: coarse)").matches && !matchMedia("(any-pointer: fine)").matches) this.touch("touch"); addEventListener("touchstart", () => this.touch("touch"), { once: true, passive: true });
  }
  touch(kind) { if (kind === "touch") document.body.classList.add("touch"); }
  // The wanted way in the world for a camera that looks along yaw.
  want(yaw) {
    const k = (...names) => names.some((n) => this.keys.has(n)), side = (k("KeyD", "ArrowRight") ? 1 : 0) - (k("KeyA", "ArrowLeft") ? 1 : 0) + this.stick[0], ahead = (k("KeyW", "ArrowUp") ? 1 : 0) - (k("KeyS", "ArrowDown") ? 1 : 0) - this.stick[1], l = Math.max(1, Math.hypot(side, ahead)), x = side / l, z = ahead / l;
    return { x: Math.cos(yaw) * x - Math.sin(yaw) * z, z: -Math.sin(yaw) * x - Math.cos(yaw) * z, side: Math.abs(x) > 0.2 ? x : 0, any: Math.hypot(x, z) > 0.08, jump: this.jumping || k("Space") };
  }
}

// Small sounds made by the browser itself; nothing is loaded.
export class Noises {
  start() { if (this.audio) return; const Kind = window.AudioContext ?? window.webkitAudioContext; if (!Kind) return; this.audio = new Kind(); this.out = this.audio.createGain(); this.out.gain.value = 0.16; this.out.connect(this.audio.destination); }
  on(yes) { if (this.out) this.out.gain.value = yes ? 0.16 : 0; }
  note(from, to, at, long, kind = "sine", loud = 1) { const { audio } = this; if (!audio) return; const t = audio.currentTime + at, o = audio.createOscillator(), g = audio.createGain(); o.type = kind; o.frequency.setValueAtTime(from, t); o.frequency.exponentialRampToValueAtTime(Math.max(20, to), t + long); g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(loud, t + 0.008); g.gain.exponentialRampToValueAtTime(0.0001, t + long); o.connect(g).connect(this.out); o.start(t); o.stop(t + long + 0.02); }
  play(name) {
    const lift = 0.97 + Math.random() * 0.06;
    if (name === "coin") { this.note(988 * lift, 988 * lift, 0, 0.09, "triangle", 0.8); this.note(1319 * lift, 1319 * lift, 0.075, 0.32, "triangle", 0.8); } else if (name === "jump") this.note(240 * lift, 520 * lift, 0, 0.13, "sine", 0.55); else if (name === "land") this.note(130 * lift, 60, 0, 0.12, "sine", 0.9);
    else if (name === "checkpoint" || name === "goal") [523, 659, 784, 1047].forEach((f, i) => this.note(f, f, i * 0.085, 0.34, "triangle", 0.6)); else if (name === "bounce") this.note(180, 760, 0, 0.24, "sine", 0.9); else if (name === "kill" || name === "fall") this.note(320, 90, 0, 0.32, "triangle", 0.7);
  }
}
