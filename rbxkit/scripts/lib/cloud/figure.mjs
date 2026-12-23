// Figures for the pictures of the store page: people of blocks with bent arms and legs, a face, hair and clothes, as parts of a scene file.
// They are put into the scene before the renderer opens it. The game itself never sees them.
//   const cast = new Cast(scene)
//   cast.person({ at: [x, y, z], turn: 180, pose: "run", look: "sun", face: "laugh", hold: thing })     at: the feet; turn 0 looks along -z
//   cast.thing(parts, { at, turn, size })       a copy of things of the game (a coin, a sword), made as large as wanted
//   cast.parts                                  Set of the places in scene.parts that belong to the cast; person.head = where the face is
const RAD = Math.PI / 180, R = 0.8; // R: half the width of a head
const hex = (text) => [1, 3, 5].map((i) => parseInt(text.slice(i, i + 2), 16) / 255);

// Frames as in the scene file: place, then the turn row by row.
export const frame = (x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) => {
  const [a, b, c] = [rx, ry, rz].map((v) => v * RAD), [sa, ca, sb, cb, sc, cc] = [Math.sin(a), Math.cos(a), Math.sin(b), Math.cos(b), Math.sin(c), Math.cos(c)];
  return [x, y, z, cb * cc, -cb * sc, sb, sa * sb * cc + ca * sc, -sa * sb * sc + ca * cc, -sa * cb, -ca * sb * cc + sa * sc, ca * sb * sc + sa * cc, ca * cb];
};
export const times = (f, g) => {
  const out = [0, 1, 2].map((i) => f[i] + f[3 + i * 3] * g[0] + f[4 + i * 3] * g[1] + f[5 + i * 3] * g[2]);
  for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) out.push(f[3 + i * 3] * g[3 + j] + f[4 + i * 3] * g[6 + j] + f[5 + i * 3] * g[9 + j]);
  return out;
};
export const point = (f, p) => [0, 1, 2].map((i) => f[i] + f[3 + i * 3] * p[0] + f[4 + i * 3] * p[1] + f[5 + i * 3] * p[2]);

// Clothes: shirt, second colour, trousers, shoes, hair, skin. Different enough that three people are told apart at 150 pixels.
export const LOOKS = {
  sun: { shirt: "#F2B632", trim: "#FFF3D6", trousers: "#2F4A6D", shoes: "#C8452F", hair: "#4A2C1A", skin: "#E8B58E", cut: "short" },
  sea: { shirt: "#1E9FA8", trim: "#F6F1E4", trousers: "#5A4634", shoes: "#F0E7D2", hair: "#1F1A1C", skin: "#C98C62", cut: "tail" },
  berry: { shirt: "#D9466B", trim: "#FFD9A8", trousers: "#3A3550", shoes: "#F2F2F2", hair: "#D9833B", skin: "#F3CBA6", cut: "bob" },
  leaf: { shirt: "#5BA84A", trim: "#FCEFC2", trousers: "#6B4A33", shoes: "#3A2A22", hair: "#2B211D", skin: "#8D5A3C", cut: "cap" },
  plum: { shirt: "#7A56C2", trim: "#F4E3FF", trousers: "#2C2F45", shoes: "#F2B632", hair: "#E9D7A6", skin: "#F0C09A", cut: "short" },
  night: { shirt: "#39455C", trim: "#8FB6E0", trousers: "#23262F", shoes: "#8A5A3A", hair: "#5B2F22", skin: "#D9A47C", cut: "bob" },
};

// Angles in degrees. arm and leg: [forward, outward, bend]. Forward means: the hand goes to the front.
export const POSES = {
  stand: { arms: [[8, 6, 14], [-4, 6, 12]], legs: [[0, 3, 0], [0, 3, 0]] },
  walk: { lean: 4, arms: [[32, 5, 28], [-30, 5, 24]], legs: [[-26, 2, 18], [28, 2, 8]], bob: -0.1 },
  run: { lean: 15, arms: [[68, 10, 84], [-58, 14, 78]], legs: [[-44, 3, 62], [62, 3, 48]], head: [-10, 0, 0], bob: 0.35 },
  jump: { lean: -4, arms: [[158, 24, 22], [128, 34, 30]], legs: [[34, 8, 74], [-22, 8, 42]], head: [-12, 0, 0], bob: 2.6 },
  reach: { lean: 13, arms: [[118, 6, 6], [-46, 18, 60]], legs: [[-40, 3, 38], [56, 3, 40]], head: [-14, 0, 0], bob: 0.35 },
  cheer: { lean: -4, arms: [[166, 22, 16], [160, 26, 20]], legs: [[4, 9, 6], [-4, 9, 6]], head: [-10, 0, 4] },
  wave: { arms: [[158, 26, 34], [6, 8, 18]], legs: [[0, 4, 0], [0, 4, 0]], head: [-2, 0, 7] },
  laugh: { lean: 7, arms: [[40, 12, 88], [54, 10, 96]], legs: [[4, 6, 10], [-4, 6, 6]], head: [-15, 0, 6] },
  point: { lean: 2, arms: [[92, 4, 2], [-6, 16, 40]], legs: [[8, 5, 4], [-8, 5, 4]], head: [-4, 0, 0] },
  hold: { lean: -2, arms: [[96, -4, 32], [96, -4, 32]], legs: [[0, 5, 0], [0, 5, 0]], head: [2, 0, 0] },
  show: { lean: -3, arms: [[126, 14, 30], [-6, 26, 74]], legs: [[3, 7, 4], [-3, 7, 4]], head: [-4, 0, 6] },
  wonder: { lean: -5, arms: [[18, 20, 40], [14, 22, 44]], legs: [[2, 4, 0], [-2, 4, 0]], head: [-28, 0, 0] },
  sit: { arms: [[30, 8, 40], [30, 8, 40]], legs: [[88, 6, 82], [88, 6, 82]], bob: -1.7 },
  sneak: { lean: 20, arms: [[44, 16, 70], [30, 18, 80]], legs: [[42, 5, 62], [-12, 5, 40]], head: [-14, 0, 0], bob: -0.35 },
  swing: { lean: 8, arms: [[150, 8, 30], [60, 14, 60]], legs: [[30, 6, 22], [-26, 6, 14]], head: [-6, 0, 0] },
};
const FACES = ["smile", "laugh", "wow", "brave", "scared"];

export class Cast {
  constructor(scene) { this.scene = scene; this.parts = new Set(); this.next = scene.parts.reduce((most, p) => Math.max(most, p.id ?? 0), 0) + 1; }
  add(c, s, rgb, k = "block", more = {}) {
    this.parts.add(this.scene.parts.length);
    this.scene.parts.push({ id: this.next, n: "Cast", path: "Cast", cls: "Part", k, s, c, rgb: typeof rgb === "string" ? hex(rgb) : rgb, m: "SmoothPlastic", t: 0, r: 0, sh: true, anchored: true, collide: false, ...(k === "ball" || k === "cylinder" ? { box: s } : {}), ...more });
    return this.next++;
  }

  person({ at, turn = 0, pose = "stand", look = "sun", face = "smile", hold = null, size = 1, gaze = null, mirror = false }) {
    const P = { lean: 0, bob: 0, head: [0, 0, 0], ...(typeof pose === "string" ? POSES[pose] ?? POSES.stand : pose) }, L = typeof look === "string" ? LOOKS[look] ?? LOOKS.sun : look, k = size;
    if (mirror) P.arms = [...P.arms].reverse(), P.legs = [...P.legs].reverse(), P.head = P.head.map((v, i) => (i ? -v : v));
    const put = (f, offset, s, color, shape = "block", turned = [0, 0, 0], more) => this.add(times(f, frame(...offset.map((v) => v * k), ...turned)), s.map((v) => v * k), color, shape, more);
    const base = times(frame(...at), frame(0, 0, 0, 0, turn, 0)), hips = times(base, frame(0, (2 + (P.bob ?? 0)) * k, 0)), body = times(hips, frame(0, 0, 0, -P.lean, P.twist ?? 0, P.side ?? 0));

    // legs: thigh, knee, lower leg, shoe. The foot stays level, which is what makes a stride look right.
    P.legs.forEach(([forward, out, bend], i) => {
      const side = i ? 1 : -1, hip = times(hips, frame(side * 0.48 * k, 0.05 * k, 0, forward, 0, side * out)), knee = times(hip, frame(0, -1.02 * k, 0, -bend, 0, 0));
      put(hip, [0, -0.5, 0], [0.88, 1.1, 0.92], L.trousers);
      put(knee, [0, 0, 0], [0.87, 0.9, 0.9], L.trousers, "cylinder");
      put(knee, [0, -0.36, 0], [0.86, 0.94, 0.88], L.trousers);
      const foot = times(knee, frame(0, -0.88 * k, 0, Math.max(-24, Math.min(24, (bend - forward) * 0.6)), 0, 0));
      put(foot, [0, 0, -0.12], [0.94, 0.36, 1.26], L.shoes);
      put(foot, [0, -0.14, -0.12], [0.99, 0.1, 1.31], "#F4F0E6");
    });
    // body: hips, chest, a stripe and a collar so that the front is told from the back
    put(body, [0, 0.18, 0], [1.8, 0.42, 0.94], L.trousers);
    put(body, [0, 0.4, 0], [1.84, 0.14, 0.98], "#3B2A20");
    put(body, [0, 1.2, 0], [1.84, 1.52, 0.96], L.shirt);
    put(body, [0, 1.02, 0], [1.86, 0.26, 0.98], L.trim);
    put(body, [0, 1.95, -0.03], [0.92, 0.12, 0.92], L.trim);

    const hands = P.arms.map(([forward, out, bend], i) => {
      const side = i ? 1 : -1, shoulder = times(body, frame(side * 1.31 * k, 1.62 * k, 0, forward, 0, side * out)), elbow = times(shoulder, frame(0, -0.86 * k, 0, bend, 0, 0));
      put(shoulder, [0, 0, 0], [0.8, 0.82, 0.82], L.shirt, "cylinder");
      put(shoulder, [0, -0.4, 0], [0.8, 0.82, 0.82], L.shirt);
      put(shoulder, [0, -0.74, 0], [0.84, 0.16, 0.86], L.trim);
      put(elbow, [0, 0, 0], [0.7, 0.7, 0.7], L.skin, "ball");
      put(elbow, [0, -0.36, 0], [0.68, 0.82, 0.68], L.skin);
      put(elbow, [0, -0.9, 0], [0.76, 0.4, 0.76], L.skin);
      return times(elbow, frame(0, -1.1 * k, 0));
    });

    const neck = times(body, frame(0, 1.98 * k, 0, P.head[0] + P.lean * 0.7 + (gaze?.[0] ?? 0), P.head[1] + (gaze?.[1] ?? 0), P.head[2])), head = times(neck, frame(0, 0.74 * k, 0));
    put(neck, [0, 0.02, 0], [0.86, 0.34, 0.84], L.skin);
    put(head, [0, 0, 0], [R * 2, 1.5, R * 2], L.skin, "head");
    this.face(put, head, face, L);
    this.hair(put, head, L);
    if (hold) this.thing(hold.parts, { at: point(hands[hold.hand ?? 0], (hold.offset ?? [0, -0.35, 0]).map((v) => v * k)), turn: hold.turn ?? turn, size: (hold.size ?? 1.4) * k, tilt: hold.tilt ?? 0 });
    return { head: point(head, [0, 0, 0]), hands: hands.map((f) => point(f, [0, 0, 0])), forward: [-Math.sin(turn * RAD), 0, -Math.cos(turn * RAD)] };
  }

  // Eyes, brows and mouth lie on the front of the round head: x across, y up, out = how far they stand out of the skin.
  face(put, head, kind, L) {
    const dark = "#1C1719", wow = kind === "wow" || kind === "scared", laugh = kind === "laugh";
    const on = (x, y, s, color, shape = "ball", { out = 0.01, roll = 0, ...more } = {}) => put(head, [x, y, -Math.sqrt(R * R - x * x) - out], s, color, shape, [0, (Math.asin(x / R) / RAD) * -1, roll], more);
    for (const side of [-1, 1]) {
      const x = side * 0.3;
      if (wow) on(x, 0.12, [0.4, 0.5, 0.08], "#FFFFFF");
      on(x, 0.11, wow ? [0.21, 0.29, 0.1] : [0.26, laugh ? 0.34 : 0.4, 0.09], dark, "ball", { out: wow ? 0.03 : 0.01 });
      on(x + 0.055, 0.2, [0.085, 0.11, 0.05], "#FFFFFF", "ball", { out: wow ? 0.075 : 0.045 });
      on(x, wow ? 0.5 : 0.42, [0.36, 0.085, 0.1], L.hair, "block", { roll: kind === "brave" ? side * 16 : kind === "scared" ? -side * 18 : -side * 5 });
      if (kind !== "scared" && kind !== "brave") on(side * 0.5, -0.14, [0.24, 0.14, 0.05], [0.93, 0.5, 0.45], "ball", { t: 0.4, out: -0.005 });
    }
    if (laugh) on(0, -0.3, [0.62, 0.42, 0.12], "#5A1620"), on(0, -0.18, [0.44, 0.1, 0.1], "#FFFFFF", "block", { out: 0.03 }), on(0, -0.42, [0.32, 0.14, 0.1], "#E8697A", "ball", { out: 0.03 });
    else if (wow) on(0, -0.34, [0.28, 0.36, 0.1], "#5A1620");
    else for (let i = -4; i <= 4; i++) { const a = i / 4; on(a * 0.27, kind === "brave" ? -0.3 + 0.03 * a : -0.36 + a * a * 0.11, [0.09, 0.075, 0.06], dark, "block", { roll: kind === "brave" ? 5 : a * 38 }); }
  }

  hair(put, head, L) {
    const { hair } = L;
    if (L.cut === "cap") {
      put(head, [0, 0.12, 0.42], [1.58, 0.9, 0.86], hair, "ball");
      put(head, [0, 0.58, 0.02], [1.7, 0.62, 1.7], L.shirt, "head");
      put(head, [0, 0.56, -0.98], [1.24, 0.12, 0.8], L.trim, "block", [9, 0, 0]);
      put(head, [0, 0.92, 0.02], [0.24, 0.14, 0.24], L.trim, "ball");
      return;
    }
    put(head, [0, 0.46, 0.06], [1.7, 0.74, 1.68], hair, "ball");
    put(head, [0, 0.2, 0.48], [1.64, 1.2, 0.8], hair, "ball");
    for (const [x, y, r] of [[-0.5, 0.58, 24], [-0.18, 0.65, 10], [0.2, 0.63, -12], [0.53, 0.55, -26]]) put(head, [x, y, -0.64 + Math.abs(x) * 0.16], [0.44, 0.36, 0.34], hair, "block", [-14, 0, r]);
    if (L.cut === "bob") for (const side of [-1, 1]) put(head, [side * 0.75, -0.08, 0.16], [0.3, 1.1, 0.98], hair, "block", [0, 0, side * 4]);
    if (L.cut === "tail") put(head, [0, 0.4, 1], [0.54, 0.54, 0.5], hair, "ball"), put(head, [0, -0.12, 1.2], [0.46, 1.05, 0.42], hair, "ball", [18, 0, 0]);
    if (L.cut === "short") for (const side of [-1, 1]) put(head, [side * 0.76, 0.22, -0.06], [0.16, 0.46, 0.62], hair);
  }

  // Copies parts of the game (by their places in scene.parts) to another spot, scaled so that the longest side has the wanted size.
  thing(indices, { at, turn = 0, size = 2, tilt = 0 }) {
    const list = [...indices].map((i) => this.scene.parts[i]).filter((p) => p && p.t < 0.98);
    if (list.length === 0) return null;
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (const p of list) for (let k = 0; k < 3; k++) { const r = (Math.abs(p.c[3 + k * 3]) * p.s[0] + Math.abs(p.c[4 + k * 3]) * p.s[1] + Math.abs(p.c[5 + k * 3]) * p.s[2]) / 2; lo[k] = Math.min(lo[k], p.c[k] - r); hi[k] = Math.max(hi[k], p.c[k] + r); }
    const middle = [0, 1, 2].map((k) => (lo[k] + hi[k]) / 2), scale = size / Math.max(...[0, 1, 2].map((k) => hi[k] - lo[k])), place = times(frame(...at), frame(0, 0, 0, tilt, turn, 0));
    for (const p of list) {
      const id = this.next++;
      this.parts.add(this.scene.parts.length);
      this.scene.parts.push({ ...p, id, path: "Cast", tags: undefined, collide: false, s: p.s.map((v) => v * scale), ...(p.box ? { box: p.box.map((v) => v * scale) } : {}), c: times(place, [...[0, 1, 2].map((k) => (p.c[k] - middle[k]) * scale), ...p.c.slice(3)]) });
      for (const decal of (this.scene.decal ?? []).filter((one) => one.part === p.id)) this.scene.decal.push({ ...decal, part: id });
    }
    return { size: [0, 1, 2].map((k) => (hi[k] - lo[k]) * scale) };
  }
}
export { FACES };
