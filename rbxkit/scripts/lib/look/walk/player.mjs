// How a player walks, jumps, swims, stands on moving platforms and touches things. Pure numbers: no browser, no drawing, so tests can walk too.
//
//   const player = new Player({ bodies, land, start: { p: [0, 5, 0], dir: [0, 0, -1] }, settings, marks })
//   const events = player.step(1 / 60, { x: 0, z: -1, jump: false })      x, z: wanted way in the world, length 0 to 1
//   player.p (feet), .yaw (looks along -z when 0), .walk .stride .air (for the figure), .grounded, .swims
//   events: { kind: "coin" | "checkpoint" | "goal" | "kill" | "fall" | "bounce" | "zone" | "jump" | "land" | "near", ... }
//
// The numbers are those of a usual Roblox character: 5 studs high, 2 wide, walks 16 studs a second, jumps 7.2 high, climbs steps up to 1.7.
const STEP = 1.7, RADIUS = 0.95, TALL = 5, SIDES = [[0.62, 0], [-0.62, 0], [0, 0.62], [0, -0.62]];

// 0 at home, 1 at the far end, slow at both ends: the same rule as Kit/Movers.luau.
export function moverShare(now, way, wait) { const turn = (now % (2 * (way + wait))) / (way + wait), a = Math.min(1, Math.max(0, ((turn % 1) * (way + wait)) / way)), s = a * a * (3 - 2 * a); return turn < 1 ? s : 1 - s; }

export class Player {
  constructor({ bodies, land = null, start, settings = {}, marks = {} }) {
    this.bodies = bodies; this.land = land; this.gravity = settings.gravity > 1 ? settings.gravity : 196.2; this.speed = settings.walkSpeed > 0 ? settings.walkSpeed : 16; this.jump = Math.sqrt(2 * this.gravity * (settings.jumpHeight > 0 ? settings.jumpHeight : 7.2)); this.bottom = Math.max(settings.fallen ?? -500, (land ? land.lo[1] : 0) - 120);
    this.marks = { coins: [], checkpoints: [], goals: [], kills: [], bounces: [], conveyors: [], movers: [], zones: [], places: [], ...marks }; this.home = { p: start.p.slice(), dir: start.dir.slice() }; this.time = 0; this.taken = new Set(); this.passed = new Set(); this.zone = null; this.close = null; this.quiet = 0;
    for (const m of this.marks.movers) { m.body = bodies.part.indexOf(m.part); m.home = m.p.slice(); m.by = [0, 0, 0]; }
    this.place(this.home);
  }
  place({ p, dir }) { this.p = p.slice(); this.v = [0, 0, 0]; this.yaw = Math.atan2(-dir[0], -dir[2]); this.grounded = false; this.swims = false; this.walk = 0; this.stride = 0; this.air = 0; this.under = null; this.quiet = 0.25; }
  back() { this.place(this.home); }

  platforms(dt) {
    for (const m of this.marks.movers) {
      const s = moverShare(this.time, m.time, m.wait), to = m.home.map((v, k) => v + m.to[k] * s); m.by = to.map((v, k) => v - m.p[k]); m.p = to;
      if (m.body >= 0) { this.bodies.shift(m.body, ...to); if (this.grounded && this.under === m.body) for (let k = 0; k < 3; k++) this.p[k] += m.by[k]; }
    }
    void dt;
  }

  step(dt, want = {}) {
    const events = []; dt = Math.min(dt, 0.1); const parts = Math.max(1, Math.ceil(dt / 0.012));
    this.time += dt; this.quiet = Math.max(0, this.quiet - dt); this.platforms(dt);
    for (let i = 0; i < parts; i++) this.small(dt / parts, want, events);
    this.touch(events);
    if (this.p[1] < this.bottom) { events.push({ kind: "fall" }); this.back(); }
    // the figure: phase of the legs, how far they swing, how much it is in the air
    const fast = Math.hypot(this.v[0], this.v[2]) / this.speed, ease = 1 - Math.exp(-dt * 12); this.walk += dt * (this.swims ? 5 : 5 + fast * 6.5) * (fast > 0.05 ? 1 : 0); this.stride += ((fast > 0.05 ? Math.min(1, 0.25 + fast * 0.6) : 0) - this.stride) * ease; this.air += ((this.grounded || this.swims ? 0 : 1) - this.air) * ease;
    if (fast > 0.05) { const goal = Math.atan2(-this.v[0], -this.v[2]); let d = goal - this.yaw; d -= Math.round(d / (Math.PI * 2)) * Math.PI * 2; this.yaw += d * (1 - Math.exp(-dt * 14)); }
    return events;
  }

  small(dt, want, events) {
    const { p, v, bodies, land } = this, level = land ? land.waterAt(p[0], p[2]) : null, deep = level === null ? -1 : level - p[1], swim = deep > 3.1, pace = this.speed * (swim ? 0.7 : deep > 1 ? 0.8 : 1), pull = 1 - Math.exp(-dt * (this.grounded ? 14 : swim ? 5 : 6)); let wx = (want.x ?? 0) * pace, wz = (want.z ?? 0) * pace;
    if (this.grounded && this.under !== null && this.under >= 0) { const c = this.marks.conveyors.find((q) => q.part === bodies.part[this.under]); if (c) { wx += c.v[0]; wz += c.v[2]; } }
    v[0] += (wx - v[0]) * pull; v[2] += (wz - v[2]) * pull;
    if (swim) { const goal = Math.max(-14, Math.min(14, (deep - 3.4) * 5)); v[1] += (goal - v[1]) * (1 - Math.exp(-dt * 7)); if (want.jump && deep < 4.6) v[1] = this.jump * 0.72; } else if (!this.grounded) v[1] = Math.max(-160, v[1] - this.gravity * dt);
    if (this.grounded && want.jump && !this.held) { v[1] = this.jump - this.gravity * dt; this.grounded = false; this.held = true; this.quiet = Math.max(this.quiet, 0.06); events.push({ kind: "jump" }); }
    if (!want.jump) this.held = false;
    this.swims = swim;
    // sideways, then out of the walls; two balls stand for the body, what is lower than a step does not stop anybody
    const fromX = p[0], fromZ = p[2]; p[0] += v[0] * dt; p[2] += v[2] * dt; let climbs = false;
    for (const high of [STEP + RADIUS, TALL - RADIUS]) { const ball = [p[0], p[1] + high, p[2]]; bodies.push(ball, RADIUS, (part, nx, ny, nz, body) => { if (bodies.climb[body] && nx * wx + nz * wz < -1) climbs = true; const into = v[0] * nx + v[2] * nz; if (into < 0) { v[0] -= nx * into; v[2] -= nz * into; } }, true); p[0] = ball[0]; p[2] = ball[2]; }
    if (land) for (let k = 0; k < 3 && land.solidAt(p[0], p[1] + STEP + 0.5, p[2]) > 0.5; k++) { const n = bodies.slope(p[0], p[1] + STEP + 0.5, p[2]), flat = Math.hypot(n[0], n[2]) || 1; p[0] += (n[0] / flat) * 0.12; p[2] += (n[2] / flat) * 0.12; const into = (v[0] * n[0] + v[2] * n[2]) / flat; if (into < 0) { v[0] -= (n[0] / flat) * into; v[2] -= (n[2] / flat) * into; } }
    // terrain steeper than about 70 degrees is a wall, not a way
    if (land && this.grounded) { const g = land.groundBelow(p[0], p[1] + STEP, p[2]), rise = g ? g.y - p[1] : 0; if (rise > 0.06 && rise > 2.7 * Math.hypot(p[0] - fromX, p[2] - fromZ)) { const n = bodies.slope(p[0], g.y, p[2]), flat = Math.hypot(n[0], n[2]) || 1, into = (v[0] * n[0] + v[2] * n[2]) / flat; p[0] = fromX; p[2] = fromZ; if (into < 0) { v[0] -= (n[0] / flat) * into; v[2] -= (n[2] / flat) * into; } } }
    if (climbs) { v[1] = 11; this.grounded = false; }
    // the floor: the highest one under the feet that a step can reach
    const reach = this.grounded ? 1.1 : 0.05, floor = this.floor(reach + Math.max(0, -v[1] * dt)); const was = p[1];
    if (this.grounded) { if (floor && floor.y > p[1] - 1.1) { p[1] = floor.y; v[1] = 0; this.under = floor.body; } else { this.grounded = false; v[1] = 0; } }
    if (!this.grounded) {
      if (v[1] > 0) { const roof = bodies.ray([p[0], p[1] + 3, p[2]], [p[0], p[1] + TALL + 0.2 + v[1] * dt, p[2]]); if (roof && roof.t >= 0) v[1] = 0; }
      p[1] += v[1] * dt + (swim || climbs ? 0 : 0.5 * this.gravity * dt * dt);
      if (v[1] <= 0 && !climbs && floor && p[1] <= floor.y + 0.02 && !(swim && floor.y < p[1])) { const hard = -v[1]; p[1] = floor.y; v[1] = 0; this.grounded = true; this.under = floor.body; if (hard > 30 && !this.quiet) events.push({ kind: "land", hard }); }
    }
    void was;
  }
  floor(down) {
    const { p, bodies } = this; let best = bodies.floor(p[0], p[1], p[2], STEP, down + 0.4);
    for (const [x, z] of SIDES) { const f = bodies.floor(p[0] + x, p[1], p[2] + z, STEP, down + 0.4, false); if (f && (!best || f.y > best.y)) best = f; }
    return best;
  }

  // Is the body of the player inside of a box with a turn? more: how much wider the box counts
  meets(m, more = 0.9) { const d = [this.p[0] - m.p[0], this.p[1] + 2.5 - m.p[1], this.p[2] - m.p[2]], c = m.c; for (let k = 0; k < 3; k++) { const l = c ? c[3 + k] * d[0] + c[6 + k] * d[1] + c[9 + k] * d[2] : d[k], up = c ? Math.abs(c[6 + k]) : k === 1 ? 1 : 0; if (Math.abs(l) > m.half[k] + more + up * 1.9) return false; } return true; }
  touch(events) {
    const { marks, p } = this;
    for (const c of marks.coins) if (!this.taken.has(c) && Math.hypot(c.p[0] - p[0], c.p[1] - p[1] - 2.5, c.p[2] - p[2]) < 3.6) { this.taken.add(c); events.push({ kind: "coin", mark: c, value: c.value, left: marks.coins.length - this.taken.size }); }
    if (this.quiet > 0.1) return;
    for (const c of marks.checkpoints) if (!this.passed.has(c) && this.meets(c, 1)) { this.passed.add(c); this.home = { p: [c.p[0], this.p[1], c.p[2]], dir: [-Math.sin(this.yaw), 0, -Math.cos(this.yaw)] }; events.push({ kind: "checkpoint", mark: c, order: c.order, count: marks.checkpoints.length }); }
    for (const c of marks.goals) if (!this.passed.has(c) && this.meets(c, 0.6)) { this.passed.add(c); events.push({ kind: "goal", mark: c }); }
    for (const c of marks.kills) if (this.meets(c, 0.25)) { events.push({ kind: "kill", mark: c, p: p.slice() }); this.back(); return; }
    for (const c of marks.bounces) if (this.meets(c, 0.5) && this.v[1] <= 1) { this.v[1] = c.power; this.grounded = false; this.p[1] += 0.1; events.push({ kind: "bounce", mark: c }); }
    let zone = null; for (const c of marks.zones) if (this.meets(c, 0)) zone = c; if (zone !== this.zone) { this.zone = zone; if (zone) events.push({ kind: "zone", mark: zone, name: zone.name }); }
    let near = null, best = 11; for (const c of marks.places) { const d = Math.hypot(c.p[0] - p[0], (c.p[1] - p[1] - 2.5) * 0.7, c.p[2] - p[2]); if (d < best) { best = d; near = c; } } if (near !== this.close) { this.close = near; events.push({ kind: "near", mark: near }); }
  }
}

// The camera behind the player: yaw 0 looks along -z, pitch is up, it comes closer when a wall is in the way.
export class Follow {
  constructor(eyes, yaw = 0) { this.eyes = eyes; this.yaw = yaw; this.pitch = -0.24; this.far = 13; this.now = 13; this.high = null; this.still = 0; }
  turn(dx, dy) { this.yaw -= dx; this.pitch = Math.max(-1.35, Math.min(0.75, this.pitch - dy)); this.still = 2.2; }
  step(dt, player, want) {
    const { p } = player, goal = p[1] + 4.4; this.high = this.high === null || Math.abs(goal - this.high) > 9 ? goal : this.high + (goal - this.high) * (1 - Math.exp(-dt * (player.grounded ? 11 : 16))); this.still = Math.max(0, this.still - dt);
    // when nobody turns the camera, it follows slowly round the back of somebody who walks sideways
    if (!this.still && want.side && player.stride > 0.2) this.yaw -= want.side * dt * 1.15;
    const c = Math.cos(this.pitch), dir = [-Math.sin(this.yaw) * c, Math.sin(this.pitch), -Math.cos(this.yaw) * c], look = [p[0], this.high, p[2]], end = look.map((v, k) => v - dir[k] * (this.far + 0.8)), hit = this.eyes.ray(look, end), free = hit && hit.t > 0 ? Math.max(1.6, hit.t * (this.far + 0.8) - 0.8) : this.far;
    this.now = free < this.now ? free : this.now + (free - this.now) * (1 - Math.exp(-dt * 5));
    return { eye: look.map((v, k) => v - dir[k] * this.now), look: look.map((v, k) => v + dir[k]), fov: 70, focus: look };
  }
}
