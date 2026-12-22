// The four islands of the front page. Stage3D draws them live; Film plays ready-made pictures of the same views
// (site/media/film, made by scripts/film_landing.py) on devices without a graphics card.
export const mix = (a, b, t) => a + (b - a) * t, ease = t => t * t * (3 - 2 * t), clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const rgb = hex => [1, 3, 5].map(k => parseInt(hex.slice(k, k + 2), 16));
export const blend = (a, b, t) => a.map((v, k) => Math.round(mix(v, b[k], t)));

const GROUND = 53, SWING = 17;
// The film: how many pictures show the island growing, turning, and each scene change; ROOM is how much more they
// show above and below than the screen does.
export const GROW = 24, SWAY = 30, TRIP = 16, ROOM = 1.25;

// One line per scene. yaw, pitch and dist place the camera around the point at; build is how much has risen from the
// drawing, ink the blueprint look, night the light, halo the size of the glow around lamps.
export const SCENES = [
  { yaw: 32, pitch: 13, dist: 214, at: [0, 47, 0], fov: 36, build: 1, ink: 0, night: 0, halo: 1 },
  { paper: '#2340c8', word: '#4d6bff', yaw: 0, pitch: 89, dist: 268, at: [0, 53, 12], fov: 36, build: 0, ink: 1, night: 0, halo: 1 },
  { paper: '#f5b92e', word: '#e2611c', yaw: 38, pitch: 24, dist: 262, at: [0, 54, 0], fov: 36, build: 0.46, ink: 0, night: 0, halo: 1 },
  { paper: '#8fd6d0', word: '#0d8a84', yaw: 52, pitch: 1, dist: 92, at: [40, 72, -24], fov: 36, build: 1, ink: 0, night: 0, halo: 1 },
  { paper: '#17204a', word: '#33439a', yaw: 0, pitch: 1, dist: 14, at: [0, 58.5, 20], fov: 62, build: 1, ink: 0, night: 1, halo: 0.34 },
  { paper: '#ffffff', word: '#f4a3ba', yaw: -62, pitch: 16, dist: 232, at: [0, 50, 0], fov: 36, build: 1, ink: 0, night: 0, halo: 1 },
].map(s => ({ ...s, paper: s.paper && rgb(s.paper), word: s.word && rgb(s.word) }));

// What the fourth scene looks at on each island, and what falls from the sky.
export const SEASONS = {
  spring: { look: {}, fall: '#ffd3df' },
  summer: { look: { yaw: 30, at: [-38, 74, -40] }, fall: '#fff3c4' },
  autumn: { look: { yaw: 40, at: [30, 72, -30] }, fall: '#ffb347' },
  winter: { look: { yaw: 20, pitch: 3, at: [0, 70, -30] }, fall: '#ffffff' },
};

// Where the camera is at p, 0 at the first scene and 5 at the last. grow is how much of the island exists.
function view(season, p, grow, sway) {
  const i = Math.min(SCENES.length - 2, Math.floor(p)), t = p - i, pick = n => n === 3 ? { ...SCENES[3], ...SEASONS[season].look } : SCENES[n];
  const a = pick(i), b = pick(i + 1), v = { at: a.at.map((x, k) => mix(x, b.at[k], t)) };
  for (const key of ['yaw', 'pitch', 'dist', 'fov', 'build', 'ink', 'night', 'halo']) v[key] = mix(a[key], b[key], t);
  const far = 1 - ease(grow);
  v.yaw += sway * SWING - far * 70;
  v.dist *= 1 - far * 0.3;
  v.show = 1.5 * ease(grow);
  if (i === 3) v.pitch += Math.sin(t * Math.PI) * 26; // over the roofs on the way down
  return v;
}

// Tall screens step back so that the island still fits, but not when the reader stands on it.
const tallness = (w, h, dist) => mix(1, w / h < 1 ? Math.min(1.9, 1.05 * h / w) : 1, Math.min(dist / 90, 1));

// The first scene leaves room for the headline below the island: smaller, and higher up.
const opening = p => 1 - ease(clamp(p * 1.5));

export class Stage3D {
  constructor(stage, three, loadMap, film) {
    this.THREE = three;
    this.loadMap = loadMap;
    this.stage = stage;
    this.islands = {};
    this.renderer = new three.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: film });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
    this.canvas = this.renderer.domElement;
    this.scene = new three.Scene();
    this.camera = new three.PerspectiveCamera(36, 1, 0.5, 1200);
    this.u = { uShow: { value: 0 }, uBuild: { value: 1 }, uInk: { value: 0 }, uNight: { value: 0 }, uPaper: { value: new three.Color() } };
    this.petals();
  }

  load(season) {
    return this.islands[season] ??= this.loadMap(`${this.stage.dataset.maps}/${season}.bin`).then(({ group }) => {
      for (const mesh of group.children) this.dress(mesh);
      group.halo = this.lamps(group.children.find(m => m.name === 'glow'));
      if (group.halo) group.add(group.halo);
      group.visible = false;
      this.scene.add(group);
      return this.islands[season].group = group;
    });
  }

  // Every face learns where its middle is, so that it can fly in on its own.
  dress(mesh) {
    const { BufferAttribute } = this.THREE;
    const at = mesh.geometry.attributes.position.array, n = at.length / 12, mid = new Float32Array(at.length), luck = new Float32Array(n * 4);
    for (let q = 0; q < n; q++) {
      const o = q * 12, x = (at[o] + at[o + 6]) / 2, y = (at[o + 1] + at[o + 7]) / 2, z = (at[o + 2] + at[o + 8]) / 2;
      const r = Math.abs(Math.sin(Math.floor(x) * 12.9898 + Math.floor(z) * 78.233) * 43758.5453) % 1;
      for (let k = 0; k < 4; k++) { mid.set([x, y, z], o + k * 3); luck[q * 4 + k] = r; }
    }
    mesh.geometry.setAttribute('aMid', new BufferAttribute(mid, 3));
    mesh.geometry.setAttribute('aLuck', new BufferAttribute(luck, 1));
    mesh.frustumCulled = false;
    const glow = mesh.name === 'glow' ? 1 : 0;
    mesh.material.onBeforeCompile = shader => {
      Object.assign(shader.uniforms, this.u);
      shader.vertexShader = `attribute vec3 aMid; attribute float aLuck; varying float vHigh; uniform float uShow, uBuild;\n${shader.vertexShader}`.replace('#include <begin_vertex>', `
        vHigh = aMid.y;
        float away = length(aMid.xz) / 72.0;
        float here = smoothstep(0.0, 0.16, uShow - away * 0.86 - aLuck * 0.07);
        float flat_ = 1.0 - smoothstep(0.0, 0.17, uBuild * 1.9 - away * 1.05 - aLuck * 0.09);
        vec3 transformed = mix(aMid, position, here);
        transformed.y = mix(transformed.y, ${GROUND}.0 + (transformed.y - ${GROUND}.0) * 0.006, flat_);
        float air = flat_ * (1.0 - flat_) * 4.0;
        transformed.y += air * (8.0 + 30.0 * aLuck);
        transformed.xz += air * vec2(sin(aLuck * 40.0), cos(aLuck * 57.0)) * 5.0;
        float gone = 1.0 - here;
        transformed.y += gone * (-14.0 + 46.0 * aLuck);
        transformed.xz *= 1.0 + gone * 0.5 * aLuck;`);
      shader.fragmentShader = `uniform float uInk, uNight; uniform vec3 uPaper; varying float vHigh;\n${shader.fragmentShader}`.replace('#include <color_fragment>', `#include <color_fragment>
        float light = dot(diffuseColor.rgb, vec3(0.3, 0.59, 0.11));
        diffuseColor.rgb = mix(diffuseColor.rgb, ${glow ? 'diffuseColor.rgb * vec3(1.9, 1.5, 0.9)' : 'diffuseColor.rgb * vec3(0.30, 0.38, 0.74)'}, uNight);
        diffuseColor.rgb = mix(diffuseColor.rgb, mix(uPaper * mix(0.72, 0.9, step(0.35, light)), vec3(1.0), floor(clamp((vHigh - 53.2) / 26.0, 0.0, 1.0) * 4.0 + 0.9) / 4.0), uInk);`);
    };
  }

  petals() {
    const { THREE } = this, n = 260, at = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) at.set([(Math.random() - 0.5) * 150, 40 + Math.random() * 60, (Math.random() - 0.5) * 150], i * 3);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(at, 3));
    this.fall = new THREE.Points(g, new THREE.PointsMaterial({ size: 0.7, transparent: true }));
    this.fall.frustumCulled = false;
    this.scene.add(this.fall);
  }

  // A warm halo around every light, seen at night.
  lamps(glow) {
    if (!glow) return null;
    const { THREE } = this, mid = glow.geometry.attributes.aMid.array, spots = new Map();
    for (let i = 0; i < mid.length; i += 12) spots.set(`${Math.floor(mid[i])},${Math.floor(mid[i + 1])},${Math.floor(mid[i + 2])}`, [mid[i], mid[i + 1], mid[i + 2]]);
    const c = document.createElement('canvas'), x = c.getContext('2d');
    c.width = c.height = 64;
    const ball = x.createRadialGradient(32, 32, 0, 32, 32, 32);
    ball.addColorStop(0, 'rgba(255,214,130,1)');
    ball.addColorStop(0.25, 'rgba(255,176,84,.45)');
    ball.addColorStop(1, 'rgba(255,150,60,0)');
    x.fillStyle = ball;
    x.fillRect(0, 0, 64, 64);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([...spots.values()].flat()), 3));
    const halo = new THREE.Points(g, new THREE.PointsMaterial({ map: new THREE.CanvasTexture(c), size: 9, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    halo.frustumCulled = false;
    return halo;
  }

  draw({ season, p, grow, sway, bob, time, paper }, dt, box) {
    const { THREE, camera, u } = this, [w, h] = box || [this.stage.clientWidth, this.stage.clientHeight], v = view(season, p, grow, sway);
    if (!w || !h) return;
    if (this.w !== w || this.h !== h) { this.renderer.setSize(w, h, false); this.w = w; this.h = h; }
    camera.aspect = w / h;
    camera.fov = box ? 2 * Math.atan(Math.tan(v.fov * Math.PI / 360) * ROOM) * 180 / Math.PI : v.fov;
    const first = box ? 0 : opening(p), lift = box ? 0 : (w < 761 ? 0.1 * clamp(v.dist / 90) : 0) + first * 0.055;
    if (lift) camera.setViewOffset(w, h, 0, h * lift, w, h); else camera.clearViewOffset();
    camera.updateProjectionMatrix();
    for (const [key, name] of [['uShow', 'show'], ['uBuild', 'build'], ['uInk', 'ink'], ['uNight', 'night']]) u[key].value = v[name];
    u.uPaper.value.setRGB(...paper.map(x => x / 255), THREE.SRGBColorSpace);
    const yaw = v.yaw * Math.PI / 180, pitch = v.pitch * Math.PI / 180, dist = v.dist * tallness(w, h, v.dist) * (1 + first * 0.14), at = [v.at[0], v.at[1] - bob * Math.min(1, v.dist / 90), v.at[2]];
    camera.position.set(at[0] + Math.sin(yaw) * Math.cos(pitch) * dist, at[1] + Math.sin(pitch) * dist, at[2] + Math.cos(yaw) * Math.cos(pitch) * dist);
    camera.lookAt(...at);
    for (const [name, { group }] of Object.entries(this.islands)) if (group) group.visible = name === season;
    const halo = this.islands[season].group.halo;
    if (halo) { halo.material.opacity = v.night * 0.9 * v.halo; halo.material.size = 9 * Math.sqrt(v.halo); halo.visible = v.night > 0.02; }
    this.fall.material.color.set(SEASONS[season].fall);
    this.fall.material.opacity = 1 - v.ink;
    if (dt) {
      const spots = this.fall.geometry.attributes.position, a = spots.array;
      for (let i = 0; i < spots.count; i++) {
        a[i * 3] += Math.sin(time + i) * dt * 1.8;
        a[i * 3 + 1] -= dt * (2 + i % 4);
        if (a[i * 3 + 1] < 30) a[i * 3 + 1] = 100;
      }
      spots.needsUpdate = true;
    }
    this.renderer.render(this.scene, camera);
  }

  close() { this.renderer.dispose(); }
}

export class Film {
  constructor(stage) {
    this.stage = stage;
    this.canvas = document.createElement('canvas');
    this.pen = this.canvas.getContext('2d');
    this.strips = {};
    this.petals = Array.from({ length: 70 }, () => [Math.random(), Math.random(), 0.5 + Math.random()]);
  }

  // Ready once the island can grow. The other pictures follow, the coarse ones first.
  load(season) {
    if (this.strips[season]) return this.strips[season].ready;
    const strip = this.strips[season] = { g: [], s: [], t: [] };
    const one = async ([kind, i]) => {
      const picture = new Image();
      picture.src = `${this.stage.dataset.film}/${season}/${kind}${String(i).padStart(2, '0')}.avif`;
      await picture.decode();
      strip[kind][i] = picture;
    };
    const run = async (list, lanes) => { await Promise.all(Array.from({ length: lanes }, async () => { while (list.length) await one(list.shift()); })); };
    const grow = [], sway = [], trip = [], last = (SCENES.length - 1) * TRIP;
    for (let i = 0; i <= GROW; i++) grow.push(['g', i]);
    for (let i = 0; i <= SWAY; i++) sway.push(['s', i]);
    for (const gap of [TRIP, 4, 1]) for (let i = 0; i <= last; i += gap) if (gap === TRIP || i % (gap === 4 ? TRIP : 4)) trip.push(['t', i]);
    strip.ready = run(grow, 8);
    strip.ready.then(() => run(sway, 6)).then(() => run(trip, 6)).catch(() => {});
    return strip.ready;
  }

  // The two pictures around a place in a strip, and how far it is towards the second.
  between(strip, at) {
    const near = (from, step) => { for (let i = from; i >= 0 && i < strip.length; i += step) if (strip[i]) return i; return -1; };
    const lo = near(Math.min(Math.floor(at), strip.length - 1), -1), hi = near(Math.ceil(at), 1);
    if (lo < 0) return [strip[hi]];
    if (hi < 0 || hi === lo) return [strip[lo]];
    return [strip[lo], strip[hi], (at - lo) / (hi - lo)];
  }

  draw({ season, p, grow, sway, bob, time }, dt) {
    const w = this.stage.clientWidth, h = this.stage.clientHeight, { canvas, pen } = this, strip = this.strips[season], v = view(season, p, grow, 0);
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    pen.clearRect(0, 0, w, h);
    const turning = grow === 1 && p < 0.08 && strip.s.length > SWAY / 2;
    let [a, b, t] = grow < 1 || (!strip.t.length && !turning) ? this.between(strip.g, grow * GROW) : turning ? this.between(strip.s, (sway + 1) / 2 * SWAY) : this.between(strip.t, p * TRIP);
    if (!a) return;
    if (b && grow === 1 && !turning) { a = t < 0.5 ? a : b; b = null; }
    // Close to the ground the picture must reach both sides of a wide screen.
    const first = opening(p), plain = h / tallness(w, h, v.dist) * ROOM / (1 + first * 0.14), close = p > 0.1 ? clamp((190 - v.dist) / 80) : 0;
    const size = mix(plain, Math.max(plain, w * 1.05 * a.height / a.width), close), wide = size * a.width / a.height, lean = turning || p < 0.08 ? 0 : sway;
    pen.save();
    pen.translate(w / 2 + lean * size * 0.02, h * (0.5 - (w < 761 ? 0.1 * (1 - close) : 0) - first * 0.055) + bob * size * 0.006);
    pen.scale(1 + Math.abs(lean) * 0.03, 1 + Math.abs(lean) * 0.03);
    pen.drawImage(a, -wide / 2, -size / 2, wide, size);
    if (b) { pen.globalAlpha = t; pen.drawImage(b, -wide / 2, -size / 2, wide, size); }
    pen.restore();
    pen.globalAlpha = 1 - v.ink;
    pen.fillStyle = SEASONS[season].fall;
    for (const petal of this.petals) {
      petal[0] = (petal[0] + Math.sin(time + petal[2] * 20) * dt * 0.03 + 1) % 1;
      petal[1] = (petal[1] + dt * 0.06 * petal[2]) % 1;
      pen.fillRect(petal[0] * w, petal[1] * h, 5 * petal[2], 5 * petal[2]);
    }
    pen.globalAlpha = 1;
  }

  close() {}
}

// A browser that draws 3D on the processor would crawl, so it gets the film from the start.
export function hasCard() {
  const gl = document.createElement('canvas').getContext('webgl2');
  if (!gl) return false;
  const info = gl.getExtension('WEBGL_debug_renderer_info'), name = gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
  gl.getExtension('WEBGL_lose_context')?.loseContext();
  return !/swiftshader|llvmpipe|softpipe|software|basic render/i.test(name);
}
