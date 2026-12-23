// How every sound of the kit is made, one function per name. Tones of buttons, rewards and music all come from one scale
// (C major without F and B), so nothing that plays at the same time sounds wrong. v = 0, 1, 2 ... is the variant.
//   import { render } from "./recipes.mjs";   const sound = render("coin", 1);   writeFileSync("coin-2.wav", wav(sound))
// Runs in Node and in the browser page.
import { Track, pitch } from "./synth.mjs";

const pick = (list, v) => list[v % list.length];
const off = (v, step = 0.06) => 1 + [0, step, -step, step * 1.8, -step * 1.7][v % 5]; // variants differ in pitch, a little

// Steps: heel and toe, two short bursts. tune = [what it is made of].
function step(v, { hz, q = 0.8, fall = 0.05, thump = 90, body = 0.5, grain, kind = "band", late = 0.045, air = 0 }) {
  const t = new Track(0.32, { seed: 40 + v * 7 }), k = off(v, 0.09);
  t.tone({ hz: thump * k, to: thump * 0.55, time: 0.06, vol: body });
  t.noise({ hz: hz * k, q, kind, time: fall, vol: 0.6, grain, pink: true });
  t.noise({ at: late + v * 0.004, hz: hz * 1.3 * k, q, kind, time: fall * 0.8, vol: 0.42, grain, pink: true });
  if (air) t.noise({ at: 0.01, hz: 5200, q: 0.7, time: fall * 1.6, vol: air, grain });
  return t.done(0.6);
}
// A swish of air: noise whose middle runs up and down again.
function whoosh(time, low, high, { seed = 5, q = 1.6, peak = 0.7, end = low * 1.2, body = 0, late = 0.45 } = {}) {
  const t = new Track(time + 0.05, { seed });
  t.noise({ hz: [[0, low], [time * late, high], [time, end]], q, attack: time * late, fall: time * (1 - late) * 1.25, vol: 0.8, pink: true });
  if (body) t.tone({ hz: 170, to: 80, time, attack: time * 0.3, vol: body });
  return t.done(peak);
}
const bells = (t, notes, { at = 0, gap = 0.09, fall = 0.8, vol = 0.5, body = "bell", pan = 0 } = {}) => (notes.forEach((note, i) => t.strike({ at: at + i * gap, hz: note, fall, vol, body, pan })), t);
const chord = (t, notes, o) => (notes.forEach((note, i) => t.tone(Object.assign({}, o, { hz: note, at: (o.at ?? 0) + i * (o.gap ?? 0) }))), t);

export const RECIPES = {
  // ------------------------------------------------------------------------------------------------ buttons and windows
  click: (v) => new Track(0.08, { seed: 1 + v }).tone({ hz: 1500, to: 900, time: 0.022, vol: 0.5 }).noise({ hz: 3400, q: 1.2, time: 0.012, vol: 0.5 }).done(0.5),
  press: (v) => new Track(0.16, { seed: 2 + v }).tone({ hz: pitch("G4") * off(v, 0.02), to: "C5", time: 0.07, vol: 0.7, wave: "triangle" }).tone({ hz: 180, to: 110, time: 0.05, vol: 0.5 }).noise({ hz: 2400, q: 1, time: 0.01, vol: 0.3 }).done(0.6),
  hover: () => new Track(0.05, { seed: 3 }).tone({ hz: "C7", time: 0.03, attack: 0.004, vol: 0.4 }).done(0.18),
  toggle: () => new Track(0.16, { seed: 4 }).tone({ hz: "E5", time: 0.05, vol: 0.5, wave: "triangle" }).tone({ at: 0.06, hz: "A5", time: 0.08, vol: 0.5, wave: "triangle" }).done(0.5),
  switch: () => new Track(0.1, { seed: 5 }).noise({ hz: 2600, q: 2.5, time: 0.008, vol: 0.8 }).strike({ hz: 620, body: "wood", fall: 0.05, vol: 0.5 }).noise({ at: 0.028, hz: 1900, q: 3, time: 0.01, vol: 0.5 }).done(0.55),
  open: () => new Track(0.3, { seed: 6 }).tone({ hz: "C5", to: "G5", time: 0.1, vol: 0.5 }).tone({ at: 0.07, hz: "G5", to: "C6", time: 0.13, vol: 0.5 }).noise({ hz: [[0, 700], [0.2, 2600]], q: 1.2, attack: 0.08, fall: 0.14, vol: 0.14, pink: true }).done(0.5),
  close: () => new Track(0.26, { seed: 7 }).tone({ hz: "G5", to: "D5", time: 0.09, vol: 0.5 }).tone({ at: 0.06, hz: "D5", to: "G4", time: 0.12, vol: 0.5 }).done(0.42),
  wood: (v) => new Track(0.16, { seed: 8 + v }).strike({ hz: 520 * off(v), body: "wood", fall: 0.11, vol: 0.9 }).noise({ hz: 1800, q: 1, time: 0.012, vol: 0.35 }).done(0.55),
  paper: (v) => new Track(0.3, { seed: 11 + v }).noise({ hz: [[0, 2600], [0.1, 5200], [0.24, 3000]], q: 0.7, attack: 0.05, fall: 0.2, vol: 0.6, grain: 0.35 }).noise({ at: 0.03, hz: 900, q: 0.8, attack: 0.03, fall: 0.12, vol: 0.2, pink: true }).done(0.36),
  cloth: (v) => new Track(0.34, { seed: 14 + v }).noise({ hz: [[0, 500], [0.13, 1500], [0.3, 600]], q: 0.8, attack: 0.09, fall: 0.22, vol: 0.7, pink: true }).noise({ hz: 3800, q: 0.6, attack: 0.06, fall: 0.12, vol: 0.1, grain: 0.4 }).done(0.4),
  whoosh: (v) => whoosh(0.3, 480, 2100, { seed: 17 + v, q: 1.1, peak: 0.42 }),
  air: () => new Track(0.34, { seed: 20 }).noise({ hz: [[0, 1200], [0.3, 4200]], q: 0.6, attack: 0.05, fall: 0.26, vol: 0.5 }).tone({ hz: "C5", to: "E5", time: 0.24, attack: 0.05, vol: 0.12 }).done(0.36),
  blip: (v) => new Track(0.12, { seed: 21 }).tone({ hz: pick(["E6", "G6", "D6"], v), time: 0.06, vol: 0.4, fm: [2, 1.2, 0.04] }).tone({ at: 0.03, hz: pick(["A6", "C7", "G6"], v), time: 0.07, vol: 0.3 }).done(0.42),
  tick: () => new Track(0.05, { seed: 22 }).strike({ hz: 1900, body: "wood", fall: 0.03, vol: 0.7 }).noise({ hz: 4200, q: 1.4, time: 0.006, vol: 0.4 }).done(0.4),
  type: (v) => new Track(0.05, { seed: 23 + v }).tone({ hz: 620 * off(v, 0.12), to: 480, time: 0.03, vol: 0.6, wave: "triangle" }).done(0.24),
  pop: (v) => new Track(0.12, { seed: 26 }).tone({ hz: 380 * off(v), to: 940 * off(v), time: 0.075, bend: 0.7, vol: 0.8 }).noise({ hz: 2600, q: 1, time: 0.006, vol: 0.2 }).done(0.6),
  deny: () => new Track(0.3, { seed: 27 }).tone({ hz: "D#4", time: 0.09, hold: 0.04, vol: 0.4, wave: "square" }).tone({ at: 0.12, hz: "C4", time: 0.15, hold: 0.05, vol: 0.45, wave: "square" }).dull(1500).done(0.45),
  notice: () => bells(new Track(0.9, { seed: 28 }), ["G5", "C6"], { gap: 0.11, fall: 0.6, body: "marimba", vol: 0.7 }).room({ size: 0.6, wet: 0.2 }).done(0.5),
  beep: () => new Track(0.16, { seed: 29 }).tone({ hz: "G5", hold: 0.07, fall: 0.06, attack: 0.004, vol: 0.5, fm: [1, 0.6, 0.1] }).done(0.5),
  go: () => { const t = new Track(0.75, { seed: 30 }); for (const [note, vol] of [["C5", 0.4], ["G5", 0.4], ["C6", 0.5]]) t.tone({ hz: note, attack: 0.006, hold: 0.22, fall: 0.35, vol, wave: "saw", shake: [6, 0.004, 0.2] }); return t.dull(4200).room({ size: 0.7, wet: 0.2 }).done(0.65); },

  // ------------------------------------------------------------------------------------------------ rewards
  coin: (v) => { const t = new Track(0.6, { seed: 60 + v }), k = off(v, 0.015); t.strike({ hz: pitch("E6") * k, body: "coin", fall: 0.12, vol: 0.7 }).strike({ at: 0.055, hz: pitch("A6") * k, body: "coin", fall: 0.45, vol: 0.9 }).noise({ hz: 7000, q: 1, time: 0.01, vol: 0.2 }); return t.done(0.6); },
  coins: () => { const t = new Track(1.2, { seed: 64 }); for (let i = 0; i < 13; i++) t.strike({ at: 0.02 + 0.8 * (i / 13) ** 1.2 + t.next() * 0.03, hz: pitch(pick(["E6", "A6", "G6", "C7", "D6"], i)) * (1 + (t.next() - 0.5) * 0.02), body: "coin", fall: 0.25, vol: 0.35 + 0.3 * t.next() }); return t.room({ size: 0.4, wet: 0.12 }).done(0.6); },
  buy: () => { const t = new Track(0.95, { seed: 65 }); t.noise({ hz: 2600, q: 1.6, time: 0.02, vol: 0.6 }).strike({ hz: 420, body: "wood", fall: 0.07, vol: 0.5 }); t.strike({ at: 0.09, hz: "E6", body: "bell", fall: 0.6, vol: 0.6 }).strike({ at: 0.15, hz: "C7", body: "bell", fall: 0.7, vol: 0.55 }); for (let i = 0; i < 4; i++) t.strike({ at: 0.2 + i * 0.05, hz: 2300 + 700 * t.next(), body: "coin", fall: 0.16, vol: 0.2 }); return t.done(0.6); },
  reward: () => { const t = new Track(1.4, { seed: 66 }); bells(t, ["C5", "E5", "G5", "C6"], { gap: 0.07, fall: 0.9, body: "marimba", vol: 0.8 }); bells(t, ["E6", "G6", "C7"], { at: 0.3, gap: 0.05, fall: 0.6, vol: 0.22 }); return t.room({ size: 0.9, wet: 0.25 }).done(0.62); },
  "level-up": () => { const t = new Track(1.9, { seed: 67 }); ["C5", "E5", "G5", "C6", "E6"].forEach((note, i) => { t.pluck({ at: i * 0.075, hz: note, fall: 1, vol: 0.6, soft: 0.35 }); t.strike({ at: i * 0.075, hz: note, body: "bell", fall: 0.7, vol: 0.3 }); }); chord(t, ["C4", "G4", "C5", "E5"], { at: 0.36, attack: 0.05, hold: 0.25, fall: 0.9, vol: 0.16, wave: "saw" }); return t.dull(6500).room({ size: 1.1, wet: 0.25 }).done(0.66); },
  rare: () => { const t = new Track(3, { seed: 68 }); ["C5", "D5", "E5", "G5", "A5", "C6", "D6", "E6", "G6", "A6", "C7"].forEach((note, i) => t.pluck({ at: 0.03 + i * 0.052, hz: note, fall: 1.4, vol: 0.4, soft: 0.25 })); chord(t, ["C4", "G4", "E5", "A5"], { at: 0.5, attack: 0.35, hold: 0.5, fall: 1.4, vol: 0.16, wave: "triangle", shake: [5, 0.004, 0.6] }); for (let i = 0; i < 12; i++) t.strike({ at: 0.6 + 1.5 * t.next(), hz: pitch(pick(["C7", "E7", "G7", "A7", "D7"], i)), body: "glass", fall: 0.5, vol: 0.12 }); return t.room({ size: 1.8, wet: 0.35 }).done(0.66); },
  chest: () => { const t = new Track(1.7, { seed: 69 }); for (let i = 0; i < 9; i++) t.strike({ at: 0.02 + i * 0.034 + t.next() * 0.012, hz: 240 + i * 22, body: "wood", fall: 0.035, vol: 0.3 }); t.strike({ at: 0.36, hz: 150, body: "wood", fall: 0.16, vol: 0.9 }).noise({ at: 0.36, hz: 700, q: 0.8, time: 0.06, vol: 0.5, pink: true }); bells(t, ["G5", "C6", "E6", "G6"], { at: 0.44, gap: 0.06, fall: 0.8, vol: 0.32 }); return t.room({ size: 0.9, wet: 0.2 }).done(0.64); },
  crack: (v) => { const t = new Track(0.5, { seed: 70 + v }); for (const [at, vol] of [[0, 0.7], [0.06, 0.4], [0.13, 0.9], [0.17, 0.5]]) { t.noise({ at, hz: 3000 + 1800 * t.next(), q: 1.4, time: 0.018, vol }); t.strike({ at, hz: 900 + 500 * t.next(), body: "wood", fall: 0.035, vol: vol * 0.7 }); } t.tone({ at: 0.17, hz: 300, to: 760, time: 0.09, vol: 0.4 }); return t.done(0.6); },
  win: () => { const t = new Track(3.2, { seed: 73, stereo: false }), horn = (at, note, long, vol = 0.2) => { for (const k of [0.997, 1.003]) t.tone({ at, hz: pitch(note) * k, attack: 0.02, hold: long, fall: 0.35, vol, wave: "saw", shake: [5.5, 0.004, 0.3] }); };
    for (const [at, notes, long] of [[0, ["C4", "G4", "E5"], 0.1], [0.17, ["C4", "G4", "E5"], 0.05], [0.28, ["C4", "G4", "E5"], 0.05], [0.4, ["D4", "A4", "G5"], 0.22], [0.78, ["E4", "C5", "G5"], 0.1], [0.96, ["C4", "G4", "C5", "E5", "C6"], 0.9]]) notes.forEach((note) => horn(at, note, long));
    t.dull(3600); bells(t, ["C6", "E6", "G6", "C7"], { at: 0.96, gap: 0.06, fall: 1.2, vol: 0.25 }); t.tone({ at: 0.96, hz: 98, to: 62, time: 0.4, vol: 0.5 }); return t.room({ size: 1.5, wet: 0.28 }).done(0.68); },
  lose: () => { const t = new Track(2, { seed: 74 }); [["E4", 0], ["D4", 0.26], ["C4", 0.52]].forEach(([note, at], i) => t.tone({ at, hz: note, to: i === 2 ? "A3" : note, glide: 0.5, attack: 0.02, hold: 0.14 + i * 0.12, fall: 0.4 + i * 0.3, vol: 0.5, wave: "triangle", shake: [5, 0.008, 0.3] })); return t.dull(1400).room({ size: 1, wet: 0.25 }).done(0.52); },
  checkpoint: () => bells(new Track(1.5, { seed: 75 }), ["C5", "G5", "E6"], { gap: 0.1, fall: 1.1, vol: 0.6 }).room({ size: 1, wet: 0.22 }).done(0.6),
  star: (v) => bells(new Track(0.8, { seed: 76 }), [pick(["C6", "E6", "G6"], v), pick(["G6", "C7", "E7"], v)], { gap: 0.06, fall: 0.6, vol: 0.5 }).done(0.58),

  // ------------------------------------------------------------------------------------------------ moving
  jump: (v) => new Track(0.24, { seed: 90 }).tone({ hz: 250 * off(v), to: 560 * off(v), time: 0.15, bend: 0.8, vol: 0.7, wave: "triangle" }).noise({ hz: 1100, q: 0.8, attack: 0.02, fall: 0.09, vol: 0.18, pink: true }).done(0.5),
  land: (v) => new Track(0.26, { seed: 91 + v }).tone({ hz: 150 * off(v), to: 52, time: 0.13, vol: 0.8 }).noise({ hz: [[0, 1900], [0.09, 600]], q: 0.7, time: 0.1, vol: 0.9, pink: true }).drive(1.5).done(0.65),
  dash: (v) => whoosh(0.32, 420, 2600, { seed: 95 + v, q: 1.4, peak: 0.6, body: 0.3, late: 0.3 }),
  bump: (v) => new Track(0.24, { seed: 98 + v }).tone({ hz: 190 * off(v), to: 80, time: 0.11, vol: 0.7 }).strike({ hz: 330, body: "wood", fall: 0.1, vol: 0.9 }).noise({ hz: 1300, q: 0.7, time: 0.05, vol: 0.7, pink: true }).done(0.62),
  bounce: (v) => new Track(0.55, { seed: 101 }).tone({ curve: [[0, 190], [0.09, 430], [0.2, 300], [0.5, 340]], hz: 300, time: 0.45, vol: 0.7, wave: "triangle", shake: [17 + v, 0.07, 0.02] }).tone({ hz: 95, to: 60, time: 0.09, vol: 0.5 }).done(0.6),
  splash: (v) => { const t = new Track(0.95, { seed: 102 + v }); t.noise({ hz: [[0, 3800], [0.12, 1900], [0.7, 700]], q: 0.6, attack: 0.006, fall: 0.6, vol: 0.8, pink: true }).tone({ hz: 150, to: 60, time: 0.14, vol: 0.5 }).drops({ from: 0.1, until: 0.7, count: 16, low: 500, high: 1900, vol: 0.18 }); return t.done(0.65); },
  "step-plain": (v) => step(v, { hz: 1500, q: 1, fall: 0.034, thump: 150, body: 0.3 }),
  "step-stone": (v) => step(v, { hz: 2300, q: 1.3, fall: 0.03, thump: 140, body: 0.16 }),
  "step-wood": (v) => { const t = new Track(0.26, { seed: 150 + v }), k = off(v, 0.08); return t.strike({ hz: 210 * k, body: "wood", fall: 0.09, vol: 0.9 }).strike({ at: 0.05, hz: 280 * k, body: "wood", fall: 0.06, vol: 0.5 }).noise({ hz: 1400, q: 0.9, time: 0.02, vol: 0.3, pink: true }).done(0.6); },
  "step-grass": (v) => step(v, { hz: 2600, q: 0.6, fall: 0.085, thump: 80, body: 0.25, grain: 0.5, air: 0.16 }),
  "step-sand": (v) => step(v, { hz: 1900, q: 0.6, fall: 0.1, thump: 70, body: 0.2, grain: 0.7, air: 0.1 }),
  "step-snow": (v) => { const t = new Track(0.34, { seed: 160 + v }); for (let i = 0; i < 9; i++) t.noise({ at: i * 0.014 + t.next() * 0.006, hz: 900 + 1500 * t.next(), q: 2.2, time: 0.022, vol: 0.5 * (1 - i / 11) }); return t.tone({ hz: 85, to: 50, time: 0.07, vol: 0.4 }).done(0.55); },
  "step-metal": (v) => { const t = new Track(0.4, { seed: 170 + v }); return t.strike({ hz: 410 * off(v, 0.07), body: "metal", fall: 0.2, vol: 0.6 }).strike({ at: 0.05, hz: 520 * off(v, 0.07), body: "metal", fall: 0.13, vol: 0.35 }).noise({ hz: 3000, q: 1, time: 0.012, vol: 0.4 }).done(0.5); },
  "step-water": (v) => { const t = new Track(0.4, { seed: 180 + v }); return t.noise({ hz: [[0, 1700], [0.2, 700]], q: 0.7, attack: 0.012, fall: 0.17, vol: 0.7, pink: true }).drops({ from: 0.03, until: 0.2, count: 6, low: 450, high: 1300, vol: 0.2 }).done(0.55); },

  // ------------------------------------------------------------------------------------------------ fighting and magic
  swing: (v) => whoosh(0.24, 700, 3300, { seed: 200 + v, q: 2.4, peak: 0.6 }),
  hit: (v) => new Track(0.24, { seed: 205 + v }).tone({ hz: 210 * off(v), to: 62, time: 0.12, vol: 1 }).noise({ hz: [[0, 3200], [0.07, 900]], q: 0.7, time: 0.07, vol: 0.9, pink: true }).noise({ hz: 5200, q: 1, time: 0.008, vol: 0.5 }).drive(1.7).done(0.72),
  hurt: (v) => new Track(0.32, { seed: 210 + v }).tone({ hz: 330 * off(v), to: 170, time: 0.2, vol: 0.6, wave: "triangle", shake: [28, 0.05] }).tone({ hz: 140, to: 60, time: 0.12, vol: 0.8 }).noise({ hz: 1200, q: 0.8, time: 0.05, vol: 0.4 }).done(0.6),
  crit: () => new Track(0.6, { seed: 214 }).tone({ hz: 240, to: 55, time: 0.16, vol: 1 }).noise({ hz: 3600, q: 0.7, time: 0.08, vol: 0.9 }).drive(1.8).strike({ at: 0.02, hz: "E6", body: "bell", fall: 0.45, vol: 0.4 }).strike({ at: 0.05, hz: "C7", body: "bell", fall: 0.45, vol: 0.3 }).done(0.74),
  block: (v) => new Track(0.8, { seed: 215 + v }).strike({ hz: 640 * off(v, 0.04), body: "metal", fall: 0.55, vol: 1 }).noise({ hz: 4400, q: 0.9, time: 0.014, vol: 0.8 }).tone({ hz: 180, to: 90, time: 0.05, vol: 0.4 }).room({ size: 0.5, wet: 0.15 }).done(0.66),
  slam: (v) => { const t = new Track(1.3, { seed: 220 + v }); t.tone({ hz: 110, to: 36, time: 0.55, vol: 0.9 }).tone({ hz: 300, to: 120, time: 0.16, vol: 0.5 }).noise({ hz: [[0, 3200], [0.4, 420]], q: 0.7, kind: "low", time: 0.7, vol: 1.2, pink: true }).noise({ hz: 2600, q: 0.8, time: 0.03, vol: 0.6 }).drive(2.2); for (let i = 0; i < 12; i++) t.strike({ at: 0.16 + 0.7 * t.next(), hz: 500 + 900 * t.next(), body: "stone", fall: 0.05, vol: 0.12 }); return t.done(0.8); },
  explosion: (v) => { const t = new Track(2.4, { seed: 225 + v }); t.noise({ hz: [[0, 7000], [0.08, 2600], [0.5, 700], [2, 160]], q: 0.7, kind: "low", attack: 0.003, hold: 0.04, fall: 1.9, vol: 1.3, pink: true }).tone({ hz: 88, to: 30, time: 0.8, vol: 1 }).drive(2.6); for (let i = 0; i < 16; i++) t.noise({ at: 0.3 + 1.4 * t.next(), hz: 1500 + 2500 * t.next(), q: 1.5, time: 0.03, vol: 0.12 * t.next() }); return t.room({ size: 1.3, wet: 0.25, soft: 0.6 }).done(0.85); },
  cannon: (v) => { const t = new Track(1.1, { seed: 230 + v }); t.noise({ hz: [[0, 5200], [0.05, 1300], [0.6, 220]], q: 0.7, kind: "low", time: 0.7, vol: 1.2, pink: true }).tone({ hz: 130 * off(v), to: 40, time: 0.35, vol: 1 }).drive(2.2); return t.room({ size: 0.8, wet: 0.2, soft: 0.6 }).done(0.75); },
  shot: (v) => new Track(0.32, { seed: 235 + v }).noise({ hz: [[0, 6200], [0.03, 2400], [0.15, 700]], q: 0.6, time: 0.15, vol: 1, pink: true }).tone({ hz: 900 * off(v), to: 120, time: 0.07, vol: 0.7, wave: "saw" }).drive(1.8).done(0.66),
  laser: () => { const t = new Track(1, { seed: 240 }); for (const k of [1, 1.006, 0.5]) t.tone({ hz: 440 * k, to: 392 * k, glide: 0.9, attack: 0.02, hold: 0.5, fall: 0.35, vol: 0.4, wave: "saw", shake: [31, 0.012] }); return t.noise({ hz: 3400, q: 1, attack: 0.02, hold: 0.45, fall: 0.3, vol: 0.18 }).dull(5200).done(0.5); },
  zap: (v) => { const t = new Track(0.8, { seed: 242 + v }); t.noise({ hz: 5200, q: 0.6, time: 0.03, vol: 1.1 }); for (let i = 0; i < 26; i++) t.noise({ at: 0.02 + 0.5 * (i / 26) + 0.012 * t.next(), hz: 1600 + 4200 * t.next(), q: 1.2, time: 0.01 + 0.014 * t.next(), vol: (1 - i / 30) * (0.3 + 0.7 * t.next()) }); return t.tone({ hz: 110, hold: 0.25, fall: 0.25, vol: 0.35, wave: "saw", shake: [60, 0.2] }).tone({ hz: 90, to: 40, time: 0.25, vol: 0.6 }).done(0.7); },
  ice: (v) => { const t = new Track(1.1, { seed: 246 + v }); t.noise({ hz: 4600, q: 1.1, time: 0.05, vol: 0.7 }).strike({ hz: 1100, body: "glass", fall: 0.3, vol: 0.5 }); for (let i = 0; i < 14; i++) t.strike({ at: 0.02 + 0.5 * t.next() ** 1.5, hz: 1900 + 3300 * t.next(), body: "glass", fall: 0.22, vol: 0.26 * t.next() + 0.06 }); return t.room({ size: 0.9, wet: 0.24, soft: 0.2 }).done(0.6); },
  "fire-cast": (v) => { const t = new Track(0.7, { seed: 250 + v }); return t.noise({ hz: [[0, 500], [0.14, 2200], [0.6, 500]], q: 0.7, attack: 0.09, fall: 0.5, vol: 0.9, pink: true }).tone({ hz: 95, to: 60, time: 0.4, attack: 0.05, vol: 0.5 }).noise({ hz: 3200, q: 0.8, attack: 0.05, fall: 0.35, vol: 0.2, grain: 0.15 }).done(0.6); },
  "fire-hit": (v) => { const t = new Track(1, { seed: 253 + v }); t.noise({ hz: [[0, 4200], [0.08, 1500], [0.8, 300]], q: 0.7, kind: "low", time: 0.8, vol: 1.1, pink: true }).tone({ hz: 105, to: 38, time: 0.32, vol: 0.9 }).drive(1.9); return t.noise({ at: 0.1, hz: 3600, q: 0.8, time: 0.6, vol: 0.25, grain: 0.06 }).done(0.7); },
  heal: () => { const t = new Track(1.6, { seed: 256 }); chord(t, ["C5", "E5", "G5", "C6"], { gap: 0.07, attack: 0.05, hold: 0.12, fall: 0.8, vol: 0.3 }); bells(t, ["G6", "C7", "E7"], { at: 0.16, gap: 0.09, fall: 0.6, vol: 0.14, body: "glass" }); return t.room({ size: 1.1, wet: 0.3 }).done(0.55); },
  revive: () => { const t = new Track(2.1, { seed: 257 }); chord(t, ["C4", "G4", "C5", "E5"], { gap: 0.05, attack: 0.4, hold: 0.25, fall: 1, vol: 0.2, wave: "saw" }); t.dull(2600); bells(t, ["C5", "G5", "C6", "E6", "G6"], { at: 0.35, gap: 0.07, fall: 1, vol: 0.34 }); return t.room({ size: 1.4, wet: 0.3 }).done(0.62); },
  shield: () => { const t = new Track(1.1, { seed: 258 }); for (const [hz, vol] of [[196, 0.5], [294, 0.35], [392.8, 0.25]]) t.tone({ hz: hz * 0.7, to: hz, glide: 0.22, attack: 0.05, hold: 0.25, fall: 0.6, vol, wave: "triangle", shake: [7, 0.01] }); return t.noise({ hz: [[0, 700], [0.25, 3000]], q: 1.4, attack: 0.12, fall: 0.35, vol: 0.2 }).room({ size: 0.8, wet: 0.2 }).done(0.55); },
  charge: () => { const t = new Track(1.4, { seed: 259 }); for (const k of [1, 1.007, 2]) t.tone({ hz: 98 * k, to: 392 * k, glide: 1.2, bend: 1.4, attack: 0.25, hold: 0.95, fall: 0.12, vol: k === 2 ? 0.14 : 0.3, wave: "saw", wobble: [14, 0.35] }); return t.noise({ hz: [[0, 400], [1.2, 3600]], q: 1.6, attack: 0.9, hold: 0.3, fall: 0.12, vol: 0.3, pink: true }).dull(4000).done(0.55); },
  blink: (v) => new Track(0.4, { seed: 260 + v }).noise({ hz: [[0, 900], [0.14, 3800], [0.3, 1500]], q: 1.8, attack: 0.12, fall: 0.18, vol: 0.6 }).tone({ hz: 1500 * off(v), to: 420, time: 0.2, vol: 0.35, fm: [1.5, 1.4, 0.2] }).done(0.5),
  teleport: () => { const t = new Track(1.3, { seed: 263 }); t.tone({ hz: 220, to: 1320, glide: 0.5, bend: 1.5, attack: 0.2, hold: 0.28, fall: 0.16, vol: 0.35, fm: [2.01, 1.6, 0.8] }).noise({ hz: [[0, 500], [0.5, 4200], [0.9, 1600]], q: 1.4, attack: 0.4, fall: 0.4, vol: 0.4 }); bells(t, ["C6", "G6", "C7"], { at: 0.5, gap: 0.045, fall: 0.6, vol: 0.2, body: "glass" }); return t.room({ size: 1, wet: 0.28 }).done(0.55); },
  poof: (v) => new Track(0.4, { seed: 264 + v }).noise({ hz: [[0, 2100], [0.3, 420]], q: 0.6, attack: 0.012, fall: 0.3, vol: 0.9, pink: true }).tone({ hz: 260 * off(v), to: 110, time: 0.1, vol: 0.5 }).done(0.55),
  warn: () => { const t = new Track(0.75, { seed: 267 }); for (const at of [0, 0.2, 0.4]) t.tone({ at, hz: "A5", to: "E5", glide: 0.12, attack: 0.004, hold: 0.06, fall: 0.09, vol: 0.5, wave: "square" }); return t.dull(3200).done(0.5); },
  bubble: (v) => new Track(0.7, { seed: 268 + v }).drops({ from: 0, until: 0.55, count: 9, low: 180, high: 520, vol: 0.5, fall: 0.09, up: 1.9 }).done(0.5),
  boom: () => { const t = new Track(1.6, { seed: 271 }); return t.tone({ hz: 74, to: 36, time: 1, vol: 1 }).tone({ hz: 260, to: 110, time: 0.4, vol: 0.5 }).noise({ hz: [[0, 1900], [0.3, 500]], q: 0.7, kind: "low", time: 0.6, vol: 0.9, pink: true }).drive(2.4).room({ size: 1.8, wet: 0.35, soft: 0.7 }).done(0.75); },

  // ------------------------------------------------------------------------------------------------ work and nature
  bite: () => { const t = new Track(0.75, { seed: 300 }); t.tone({ hz: 320, to: 130, time: 0.07, vol: 0.8 }).noise({ hz: 1500, q: 0.7, attack: 0.01, fall: 0.16, vol: 0.5, pink: true }).drops({ from: 0.05, until: 0.24, count: 5, low: 350, high: 900, vol: 0.3 }); for (let i = 0; i < 6; i++) t.strike({ at: 0.28 + i * 0.05, hz: 2600, body: "metal", fall: 0.025, vol: 0.35 }); return t.done(0.6); },
  reel: () => { const t = new Track(0.6, { seed: 301, loop: true }); for (let i = 0; i < 12; i++) t.strike({ at: i * 0.05, hz: 2300 + (i % 2) * 260, body: "metal", fall: 0.028, vol: 0.5 }).noise({ at: i * 0.05, hz: 3600, q: 1.5, time: 0.006, vol: 0.4 }); return t.done(0.4); },
  pour: () => { const t = new Track(2.4, { seed: 302, loop: true }); return t.noise({ bed: true, hz: 1500, q: 0.7, vol: 0.4, pink: true }).noise({ bed: true, hz: 4200, q: 0.6, vol: 0.1 }).drops({ from: 0, until: 2.4, count: 70, low: 420, high: 1500, vol: 0.2, fall: 0.05 }).done(0.42); },
  grow: (v) => { const t = new Track(0.75, { seed: 303 + v }); [0, 0.11, 0.22, 0.33].forEach((at, i) => t.tone({ at, hz: 260 * 1.26 ** i, to: 330 * 1.26 ** i, time: 0.1, vol: 0.45, wave: "triangle" })); return t.noise({ hz: 2600, q: 0.6, attack: 0.1, fall: 0.35, vol: 0.14, grain: 0.4 }).tone({ at: 0.45, hz: 520, to: 1040, time: 0.08, vol: 0.6 }).done(0.55); },
  harvest: (v) => { const t = new Track(0.5, { seed: 306 + v }); return t.noise({ hz: 2700, q: 1.6, time: 0.014, vol: 0.8 }).strike({ hz: 520 * off(v), body: "wood", fall: 0.05, vol: 0.6 }).noise({ at: 0.02, hz: 3400, q: 0.6, attack: 0.02, fall: 0.18, vol: 0.4, grain: 0.4 }).tone({ at: 0.05, hz: pick(["E5", "G5", "D5"], v), to: pick(["A5", "C6", "G5"], v), time: 0.11, vol: 0.5 }).done(0.6); },
  dig: (v) => { const t = new Track(0.45, { seed: 310 + v }); return t.noise({ hz: [[0, 1700], [0.14, 900]], q: 0.7, attack: 0.02, fall: 0.17, vol: 0.8, grain: 0.75, pink: true }).tone({ at: 0.1, hz: 130 * off(v), to: 60, time: 0.1, vol: 0.7 }).noise({ at: 0.17, hz: 1100, q: 0.6, time: 0.16, vol: 0.35, grain: 0.3 }).done(0.6); },
  chop: (v) => new Track(0.34, { seed: 314 + v }).strike({ hz: 330 * off(v), body: "wood", fall: 0.12, vol: 1 }).strike({ hz: 760 * off(v), body: "wood", fall: 0.05, vol: 0.5 }).noise({ hz: 2600, q: 0.9, time: 0.022, vol: 0.7 }).tone({ hz: 140, to: 80, time: 0.06, vol: 0.5 }).done(0.68),
  mine: (v) => new Track(0.5, { seed: 318 + v }).strike({ hz: 1750 * off(v, 0.04), body: "metal", fall: 0.2, vol: 0.5 }).strike({ hz: 480 * off(v), body: "stone", fall: 0.09, vol: 0.9 }).noise({ hz: 3400, q: 0.9, time: 0.016, vol: 0.7 }).done(0.64),
  break: (v) => { const t = new Track(1, { seed: 322 + v }); t.noise({ hz: [[0, 2600], [0.1, 900]], q: 0.7, time: 0.12, vol: 0.9, pink: true }).tone({ hz: 150, to: 55, time: 0.16, vol: 0.7 }); for (let i = 0; i < 20; i++) { const at = 0.03 + 0.7 * t.next() ** 1.7; t.strike({ at, hz: 350 + 1100 * t.next(), body: "stone", fall: 0.06, vol: 0.34 * (1 - at) }); t.noise({ at, hz: 1400 + 2200 * t.next(), q: 1, time: 0.02, vol: 0.25 * (1 - at) }); } return t.done(0.68); },
  build: (v) => { const t = new Track(0.75, { seed: 326 + v }); [0, 0.13, 0.26].forEach((at, i) => t.strike({ at, hz: 380 * (1 + i * 0.12), body: "wood", fall: 0.08, vol: 0.8 }).noise({ at, hz: 2400, q: 1, time: 0.012, vol: 0.45 })); return t.tone({ at: 0.4, hz: "C5", to: "G5", time: 0.1, vol: 0.5 }).strike({ at: 0.43, hz: "C6", body: "bell", fall: 0.3, vol: 0.25 }).done(0.6); },
  door: () => { const t = new Track(0.75, { seed: 329 }); return t.noise({ hz: [[0, 500], [0.35, 900], [0.5, 600]], q: 1.2, attack: 0.08, hold: 0.3, fall: 0.1, vol: 0.5, pink: true }).tone({ hz: 70, to: 90, glide: 0.4, attack: 0.05, hold: 0.32, fall: 0.08, vol: 0.4, wave: "saw" }).dull(1800).strike({ at: 0.47, hz: 140, body: "wood", fall: 0.13, vol: 0.9 }).done(0.6); },

  // ------------------------------------------------------------------------------------------------ things that go on (loops)
  fire: () => { const t = new Track(4, { seed: 340, loop: true }); t.noise({ bed: true, hz: 260, q: 0.6, kind: "low", vol: 0.8, pink: true, swell: (x) => 0.75 + 0.25 * Math.sin(2 * Math.PI * 3 * x) }).noise({ bed: true, hz: 1200, q: 0.6, vol: 0.12, pink: true }); for (let i = 0; i < 46; i++) t.noise({ at: 4 * t.next(), hz: 1800 + 3800 * t.next(), q: 1.6, time: 0.006 + 0.012 * t.next(), vol: 0.7 * t.next() ** 2 }); return t.done(0.5); },
  lava: () => { const t = new Track(5, { seed: 341, loop: true }); return t.noise({ bed: true, hz: 170, q: 0.7, kind: "low", vol: 0.9, pink: true, swell: (x) => 0.7 + 0.3 * Math.sin(2 * Math.PI * 2 * x) }).drops({ from: 0, until: 5, count: 26, low: 110, high: 330, vol: 0.5, fall: 0.17, up: 1.9 }).noise({ bed: true, hz: 620, q: 0.6, vol: 0.4, pink: true, swell: (x) => 0.5 + 0.5 * Math.sin(2 * Math.PI * 3 * x) }).done(0.5); },
  portal: () => { const t = new Track(6, { seed: 342, loop: true }); for (const [n, vol, beats] of [[882, 0.24, 2], [888, 0.24, 2], [1764, 0.18, 3], [2646, 0.12, 4], [3528, 0.07, 5]]) t.tone({ hz: n / 6, bed: true, vol, wave: "triangle", wobble: [beats / 6, 0.5] }); return t.noise({ bed: true, hz: 1300, q: 2, vol: 0.16, pink: true, swell: (x) => 0.5 + 0.5 * Math.sin(2 * Math.PI * 2 * x) }).done(0.42); },
  hum: () => { const t = new Track(3, { seed: 343, loop: true }); for (const [n, vol] of [[180, 0.3], [360, 0.3], [720, 0.2], [1083, 0.14], [1440, 0.06]]) t.tone({ hz: n / 3, bed: true, vol, wobble: [2 / 3, 0.25] }); return t.noise({ bed: true, hz: 420, q: 0.8, vol: 0.12, pink: true }).done(0.38); },
  engine: () => { const t = new Track(1.5, { seed: 344, loop: true }); for (let i = 0; i < 42; i++) t.tone({ at: i / 28, hz: 84 + (i % 3) * 5, to: 52, time: 0.05, vol: 0.8 }).noise({ at: i / 28, hz: 900 + (i % 2) * 260, q: 0.7, time: 0.026, vol: 0.9, pink: true }); return t.drive(1.8).dull(2800).done(0.5); },
  boost: () => { const t = new Track(2, { seed: 345, loop: true }); return t.noise({ bed: true, hz: 700, q: 0.5, vol: 0.8, pink: true }).noise({ bed: true, hz: 130, q: 0.8, kind: "low", vol: 0.7, pink: true }).noise({ bed: true, hz: 3200, q: 0.6, vol: 0.12 }).done(0.5); },
  rain: () => { const t = new Track(8, { seed: 346, stereo: true, loop: true }); for (const pan of [-0.6, 0.6]) t.noise({ bed: true, hz: 5200, q: 0.5, vol: 0.22, pan }).noise({ bed: true, hz: 1500, q: 0.5, vol: 0.25, pink: true, pan }); return t.drops({ from: 0, until: 8, count: 220, low: 900, high: 3200, vol: 0.07, fall: 0.018, up: 1.2, wide: 0.9 }).done(0.4); },
  wind: () => { const t = new Track(12, { seed: 347, stereo: true, loop: true }); [[-0.7, 420, 1, 0], [0.7, 520, 2, 1], [0, 240, 1, 2.2]].forEach(([pan, hz, turns, late]) => t.noise({ bed: true, hz, q: 1.3, vol: 0.5, pink: true, pan, swell: (x) => 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(2 * Math.PI * turns * x + late)) ** 2 })); return t.done(0.42); },
};

// ---------------------------------------------------------------------------------------------------- places: six loops of 24 seconds

const LONG = 24;
const birds = (t, count, { low = 2300, high = 4200, vol = 0.1 } = {}) => {
  for (let i = 0; i < count; i++) {
    const at = LONG * ((i + 0.15 + 0.7 * t.next()) / count), hz = low * (high / low) ** t.next(), pan = (t.next() * 2 - 1) * 0.85, notes = 2 + Math.floor(t.next() * 4), kind = t.next(), loud = vol * (0.35 + 0.65 * t.next());
    for (let k = 0; k < notes; k++) t.tone({ at: at + k * (0.1 + 0.05 * kind), curve: kind < 0.5 ? [[0, hz], [0.03, hz * 1.22], [0.08, hz * 0.94]] : [[0, hz * 1.15], [0.08, hz * 0.88]], hz, attack: 0.012, fall: 0.075, vol: loud * (1 - k * 0.12), pan });
  }
  return t;
};
const HALF = 22050; // soft long things need no high tones: half the work, half the file
const place = (seed, fill, peak = 0.34) => () => { const t = new Track(LONG, { seed, stereo: true, loop: true, rate: HALF }); fill(t); return t.done(peak); };
const breeze = (t, hz, vol, turns = 2) => { for (const pan of [-0.7, 0.7]) t.noise({ bed: true, hz: hz * (1 + pan * 0.12), q: 0.7, vol, pink: true, pan, swell: (x) => 0.45 + 0.55 * (0.5 + 0.5 * Math.sin(2 * Math.PI * turns * x + pan * 2)) }); return t; };
Object.assign(RECIPES, {
  "place-sunny": place(400, (t) => birds(breeze(t, 700, 0.22), 13, { low: 2400, high: 4400, vol: 0.13 })),
  "place-island": place(401, (t) => { for (const [pan, late] of [[-0.6, 0], [0.6, 0.8]]) { t.noise({ bed: true, hz: 620, q: 0.5, vol: 0.62, pink: true, pan, swell: (x) => 0.12 + 0.88 * (0.5 + 0.5 * Math.sin(2 * Math.PI * 3 * x - late)) ** 3 }); t.noise({ bed: true, hz: 3400, q: 0.5, vol: 0.1, pan, swell: (x) => (0.5 + 0.5 * Math.sin(2 * Math.PI * 3 * x - late - 0.6)) ** 5 }); } birds(t, 3, { low: 1500, high: 2100, vol: 0.05 }); }),
  "place-hearth": place(402, (t) => { breeze(t, 520, 0.2); birds(t, 7, { low: 1900, high: 3300, vol: 0.08 }); for (const [at, note] of [[3.1, "G4"], [3.6, "C5"], [15.2, "E5"], [15.6, "D5"], [16.3, "G4"]]) t.strike({ at, hz: note, body: "marimba", fall: 1.6, vol: 0.05, pan: 0.5 }); for (const at of [8.2, 8.75, 9.3, 20.1, 20.7]) t.strike({ at, hz: 900, body: "metal", fall: 0.25, vol: 0.035, pan: -0.7 }); }),
  "place-lantern": place(403, (t) => { breeze(t, 300, 0.3, 1); for (const [hz, pan, rate] of [[4300, -0.6, 1.5], [4650, 0.7, 2]]) for (let at = 0.1; at < LONG - 0.3; at += 1 / rate) for (let k = 0; k < 3; k++) t.tone({ at: at + k * 0.045, hz, attack: 0.01, fall: 0.03, vol: 0.05 * (0.6 + 0.4 * Math.sin((2 * Math.PI * at) / 12)), pan }); for (const at of [6, 6.7, 18.4]) t.tone({ at, hz: 392, to: 370, attack: 0.08, hold: at === 6.7 ? 0.35 : 0.14, fall: 0.25, vol: 0.09, pan: 0.4 }); t.room({ size: 1.6, wet: 0.2, soft: 0.6 }); }),
  "place-neon": place(404, (t) => { t.noise({ bed: true, hz: 150, q: 0.6, kind: "low", vol: 0.45, pink: true }); breeze(t, 760, 0.2, 3); for (const [n, vol] of [[1440, 0.05], [2880, 0.03]]) t.tone({ hz: n / LONG, bed: true, vol, pan: 0.6 }); for (const [at, pan] of [[4, -1], [11.5, 1], [19, -0.6]]) t.noise({ at, hz: [[0, 300], [1.4, 760], [3, 260]], q: 0.8, attack: 1.4, fall: 2.6, vol: 0.3, pink: true, pan }); t.drops({ from: 0, until: LONG, count: 30, low: 1100, high: 2600, vol: 0.05, fall: 0.03, up: 1.2, wide: 0.9 }); }),
  "place-orbit": place(405, (t) => { for (const [n, vol, beats, pan] of [[1560, 0.2, 2, -0.3], [3120, 0.16, 3, 0.3], [4704, 0.14, 2, 0.5], [7872, 0.1, 5, -0.5], [9408, 0.07, 3, 0.4], [12528, 0.04, 4, -0.7]]) t.tone({ hz: n / LONG, bed: true, vol, wobble: [beats / LONG, 0.5], pan }); breeze(t, 480, 0.2, 1); for (const [at, note, pan] of [[5, "C6", 0.8], [5.16, "G6", 0.8], [14.2, "E6", -0.8], [20.5, "C6", 0.4]]) t.tone({ at, hz: note, attack: 0.01, hold: 0.04, fall: 0.3, vol: 0.022, pan }); t.room({ size: 1.8, wet: 0.2 }); }),
});

// ---------------------------------------------------------------------------------------------------- two calm pieces of music, 16 bars each

// A phrase answers the one before: the first two bars come back, with another end. Chance only chooses inside of the chord.
function song({ seed, beat, chords, scale, lead, bass, pad, busy, low }) {
  const bar = beat * 4, long = bar * chords.length, t = new Track(long, { seed, stereo: true, loop: true, rate: HALF });
  chords.forEach((notes, i) => {
    const at = i * bar;
    notes.forEach((note, k) => pad(t, at, note, bar, (k - 1) * 0.4));
    bass(t, at, notes[0], beat);
  });
  const motif = Array.from({ length: 8 }, () => (t.next() < busy ? Math.floor(t.next() * scale.length) : -1));
  motif[0] = 2;
  for (let i = 0; i < chords.length; i++) {
    if (i % 8 === 7) continue; // one bar of rest before each half
    const turn = i % 4, sky = chords[i].map((note) => pitch(note));
    for (let k = 0; k < 8; k++) {
      let n = motif[k];
      if (turn === 1) n = n < 0 ? n : (n + 2) % scale.length;
      if (turn === 3) n = k % 2 ? -1 : motif[7 - k];
      if (n < 0) continue;
      let hz = pitch(scale[n]);
      if (k === 0) hz = sky.map((note) => note * 2 ** Math.round(Math.log2(hz / note))).reduce((a, b) => (Math.abs(b - hz) < Math.abs(a - hz) ? b : a)); // the first beat rests in the chord
      lead(t, i * bar + (k * beat) / 2 + (k % 2 ? beat * 0.04 : 0), hz * (low && i >= 8 ? 0.5 : 1), 0.75 + 0.25 * (k % 4 === 0), k % 2 ? 0.25 : -0.2);
    }
  }
  return t;
}
Object.assign(RECIPES, {
  // Day: 88 beats a minute, C major, a marimba over plucked chords.
  "music-day": () => song({ seed: 501, beat: 60 / 88, busy: 0.62, scale: ["G4", "A4", "C5", "D5", "E5", "G5", "A5"],
    chords: [["C3", "G3", "E4"], ["A2", "E3", "C4"], ["F3", "C4", "A4"], ["G3", "D4", "B4"], ["C3", "G3", "E4"], ["E3", "B3", "G4"], ["F3", "C4", "A4"], ["G3", "D4", "G4"], ["A2", "E3", "C4"], ["F3", "C4", "A4"], ["C3", "G3", "E4"], ["G3", "D4", "B4"], ["F3", "C4", "A4"], ["G3", "D4", "B4"], ["C3", "G3", "E4"], ["C3", "G3", "C4"]],
    lead: (t, at, hz, vol, pan) => t.strike({ at, hz, body: "marimba", fall: 0.7, vol: 0.62 * vol, pan }),
    pad: (t, at, note, bar, pan) => { [0, bar * 0.375, bar * 0.75].forEach((late, i) => t.pluck({ at: at + late + 0.012 * (pan + 1), hz: note, fall: 1.4, vol: 0.2 - i * 0.03, soft: 0.6, pan })); t.tone({ at, hz: pitch(note) * 2, attack: bar * 0.3, hold: bar * 0.4, fall: bar * 0.6, vol: 0.022, pan: -pan }); },
    bass: (t, at, note, beat) => [0, 2.5].forEach((b) => t.tone({ at: at + b * beat, hz: pitch(note) / 2, attack: 0.01, hold: beat * 0.8, fall: 0.35, vol: 0.34, wave: "triangle" })) }).room({ size: 1.4, wet: 0.24 }).done(0.6),
  // Evening: 70 beats a minute, A minor, soft electric piano with long echoes.
  "music-evening": () => song({ seed: 507, beat: 60 / 70, busy: 0.45, low: true, scale: ["E4", "G4", "A4", "C5", "D5", "E5", "G5"],
    chords: [["A2", "E3", "C4", "G4"], ["F2", "C3", "A3", "E4"], ["C3", "G3", "E4", "B4"], ["G2", "D3", "B3", "D4"], ["A2", "E3", "C4", "G4"], ["D3", "A3", "F4", "C5"], ["F2", "C3", "A3", "E4"], ["E3", "B3", "D4", "G4"], ["F2", "C3", "A3", "E4"], ["G2", "D3", "B3", "D4"], ["A2", "E3", "C4", "G4"], ["C3", "G3", "E4", "G4"], ["F2", "C3", "A3", "E4"], ["D3", "A3", "F4", "C5"], ["A2", "E3", "C4", "E4"], ["A2", "E3", "A3", "E4"]],
    lead: (t, at, hz, vol, pan) => t.tone({ at, hz, attack: 0.006, fall: 1.7, vol: 0.2 * vol, fm: [1, 1.1, 0.7], pan }).tone({ at, hz: hz * 2, attack: 0.004, fall: 0.5, vol: 0.03 * vol, pan }),
    pad: (t, at, note, bar, pan) => t.tone({ at: at + 0.02 * (pan + 1), hz: note, attack: 0.012, hold: bar * 0.3, fall: bar * 1.1, vol: 0.11, fm: [2, 0.5, 0.8], pan }).tone({ at, hz: note, attack: bar * 0.35, hold: bar * 0.35, fall: bar * 0.7, vol: 0.03, wave: "triangle", pan: -pan }),
    bass: (t, at, note, beat) => t.tone({ at, hz: pitch(note) / (pitch(note) > 120 ? 2 : 1), attack: 0.02, hold: beat * 2.2, fall: 1, vol: 0.3 }) }).dull(5200).room({ size: 2, wet: 0.32, soft: 0.5 }).done(0.55),
});

export const render = (id, variant = 0) => {
  const how = RECIPES[id];
  if (!how) throw new Error(`There is no recipe for the sound "${id}".`);
  return how(variant);
};
