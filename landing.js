// The front page: one island that is asked for, drawn, built, looked at, played on and handed over while you scroll.
import * as THREE from 'three';
import { loadMap } from './mapview.js';

const tour = document.querySelector('.tour'), stage = tour.querySelector('.stage3d'), steps = [...tour.querySelectorAll('.step')];
const words = [...tour.querySelectorAll('.word')], frame = tour.querySelector('.finder');
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches, GROUND = 53;

// One line per scene. yaw, pitch and dist place the camera around target; show is how much of the island exists,
// build how much of it has risen from the drawing, ink the blueprint look, night the light.
const SCENES = [
  { paper: '#f4a3ba', word: '#c92f63', yaw: 30, pitch: 12, dist: 112, at: [0, 64, -2], show: 0.24, build: 1, ink: 0, night: 0 },
  { paper: '#2340c8', word: '#4d6bff', yaw: 0, pitch: 89, dist: 268, at: [0, 53, 12], show: 1.1, build: 0, ink: 1, night: 0 },
  { paper: '#f5b92e', word: '#e2611c', yaw: 38, pitch: 24, dist: 262, at: [0, 54, 0], show: 1.1, build: 0.6, ink: 0, night: 0 },
  { paper: '#8fd6d0', word: '#0d8a84', yaw: 52, pitch: 1, dist: 92, at: [40, 72, -24], show: 1.1, build: 1, ink: 0, night: 0 },
  { paper: '#17204a', word: '#33439a', yaw: -22, pitch: 5, dist: 172, at: [0, 74, 0], show: 1.1, build: 1, ink: 0, night: 1 },
  { paper: '#ffffff', word: '#f4a3ba', yaw: -62, pitch: 18, dist: 300, at: [0, 52, 0], show: 1.1, build: 1, ink: 0, night: 0 },
].map(s => ({ ...s, paper: new THREE.Color(s.paper), word: new THREE.Color(s.word) }));

const mix = (a, b, t) => a + (b - a) * t, ease = t => t * t * (3 - 2 * t);
const now = { p: 0, paper: new THREE.Color(), word: new THREE.Color() };

// How far the reader is: 0 at the first scene, 1 at the second and so on. Each scene holds still for a while.
function place() {
  const mid = innerHeight / 2;
  const at = steps.map(s => { const r = s.getBoundingClientRect(); return r.top + r.height / 2; });
  if (at[0] >= mid) return 0;
  for (let i = 0; i < at.length - 1; i++) if (at[i + 1] >= mid) return i + ease(Math.min(1, Math.max(0, ((mid - at[i]) / (at[i + 1] - at[i]) - 0.2) / 0.6)));
  return at.length - 1;
}

function paint(p) {
  const i = Math.min(SCENES.length - 2, Math.floor(p)), t = p - i, a = SCENES[i], b = SCENES[i + 1];
  now.paper.copy(a.paper).lerp(b.paper, t);
  now.word.copy(a.word).lerp(b.word, t);
  tour.style.setProperty('--paper', `#${now.paper.getHexString()}`);
  tour.style.setProperty('--word', `#${now.word.getHexString()}`);
  document.body.classList.toggle('dark', p > 0.5 && p < 1.5 || p > 3.5 && p < 4.5);
  words.forEach((w, n) => { w.style.transform = `translate(-50%, calc(-50% + ${(n - p) * 100}svh))`; });
  frame.style.opacity = Math.max(0, 1 - Math.abs(p - 3) * 3);
  return { a, b, t };
}

class Island {
  constructor(group) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
    stage.append(this.renderer.domElement);
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(36, 1, 1, 1200);
    this.u = { uShow: { value: 0 }, uBuild: { value: 1 }, uInk: { value: 0 }, uNight: { value: 0 }, uPaper: { value: now.paper }, uTime: { value: 0 } };
    for (const mesh of group.children) this.dress(mesh);
    this.scene.add(group);
    this.petals();
    this.lamps(group.children.find(m => m.name === 'glow'));
    new ResizeObserver(() => { this.size(); this.dirty = true; }).observe(stage);
    this.size();
  }

  // Every face learns where its middle is, so that it can fly in on its own.
  dress(mesh) {
    const at = mesh.geometry.attributes.position.array, n = at.length / 12, mid = new Float32Array(at.length), luck = new Float32Array(n * 4);
    for (let q = 0; q < n; q++) {
      const o = q * 12, x = (at[o] + at[o + 6]) / 2, y = (at[o + 1] + at[o + 7]) / 2, z = (at[o + 2] + at[o + 8]) / 2;
      const r = Math.abs(Math.sin(Math.floor(x) * 12.9898 + Math.floor(z) * 78.233) * 43758.5453) % 1;
      for (let k = 0; k < 4; k++) { mid.set([x, y, z], o + k * 3); luck[q * 4 + k] = r; }
    }
    mesh.geometry.setAttribute('aMid', new THREE.BufferAttribute(mid, 3));
    mesh.geometry.setAttribute('aLuck', new THREE.BufferAttribute(luck, 1));
    mesh.frustumCulled = false;
    const glow = mesh.name === 'glow' ? 1 : 0;
    mesh.material.onBeforeCompile = shader => {
      Object.assign(shader.uniforms, this.u);
      shader.vertexShader = `attribute vec3 aMid; attribute float aLuck; varying float vHigh; uniform float uShow, uBuild, uTime;\n${shader.vertexShader}`.replace('#include <begin_vertex>', `
        vHigh = aMid.y;
        float away = length(aMid.xz) / 72.0;
        float here = smoothstep(0.0, 0.10, uShow - away - aLuck * 0.05);
        float flat_ = 1.0 - smoothstep(0.0, 0.17, uBuild * 1.45 - away * 1.05 - aLuck * 0.09);
        vec3 transformed = mix(aMid, position, here);
        transformed.y = mix(transformed.y, ${GROUND}.0 + (transformed.y - ${GROUND}.0) * 0.006, flat_);
        float air = flat_ * (1.0 - flat_) * 4.0;
        transformed.y += air * (8.0 + 30.0 * aLuck);
        transformed.xz += air * vec2(sin(aLuck * 40.0), cos(aLuck * 57.0)) * 5.0;
        transformed.y += (1.0 - here) * -8.0;`);
      shader.fragmentShader = `uniform float uInk, uNight; uniform vec3 uPaper; varying float vHigh;\n${shader.fragmentShader}`.replace('#include <color_fragment>', `#include <color_fragment>
        float light = dot(diffuseColor.rgb, vec3(0.3, 0.59, 0.11));
        diffuseColor.rgb = mix(diffuseColor.rgb, ${glow ? 'diffuseColor.rgb * vec3(1.9, 1.5, 0.9)' : 'diffuseColor.rgb * vec3(0.30, 0.38, 0.74)'}, uNight);
        diffuseColor.rgb = mix(diffuseColor.rgb, mix(uPaper * mix(0.72, 0.9, step(0.35, light)), vec3(1.0), floor(clamp((vHigh - 53.2) / 26.0, 0.0, 1.0) * 4.0 + 0.9) / 4.0), uInk);`);
    };
  }

  petals() {
    const n = 260, at = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) at.set([(Math.random() - 0.5) * 150, 40 + Math.random() * 60, (Math.random() - 0.5) * 150], i * 3);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(at, 3));
    this.fall = new THREE.Points(g, new THREE.PointsMaterial({ color: '#ffd3df', size: 0.7, transparent: true }));
    this.scene.add(this.fall);
  }

  // A warm halo around every light, seen at night.
  lamps(glow) {
    if (!glow) return;
    const mid = glow.geometry.attributes.aMid.array, spots = new Map();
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
    this.halo = new THREE.Points(g, new THREE.PointsMaterial({ map: new THREE.CanvasTexture(c), size: 9, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    this.scene.add(this.halo);
  }

  size() {
    const w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.tall = w / h < 1 ? Math.min(1.9, 1.05 * h / w) : 1;
    if (w < 761) this.camera.setViewOffset(w, h, 0, h * 0.12, w, h); else this.camera.clearViewOffset();
    this.camera.updateProjectionMatrix();
  }

  draw({ a, b, t }, dt) {
    for (const [key, name] of [['uShow', 'show'], ['uBuild', 'build'], ['uInk', 'ink'], ['uNight', 'night']]) this.u[key].value = mix(a[name], b[name], t);
    const yaw = mix(a.yaw, b.yaw, t) * Math.PI / 180, pitch = mix(a.pitch, b.pitch, t) * Math.PI / 180;
    const close = Math.min(mix(a.dist, b.dist, t) / 90, 1), dist = mix(a.dist, b.dist, t) * mix(1, this.tall, close);
    const at = a.at.map((v, k) => mix(v, b.at[k], t));
    this.camera.position.set(at[0] + Math.sin(yaw) * Math.cos(pitch) * dist, at[1] + Math.sin(pitch) * dist, at[2] + Math.cos(yaw) * Math.cos(pitch) * dist);
    this.camera.lookAt(...at);
    if (this.halo) { this.halo.material.opacity = this.u.uNight.value * 0.9; this.halo.visible = this.u.uNight.value > 0.02; }
    this.fall.material.opacity = 1 - this.u.uInk.value;
    if (dt) {
      const spots = this.fall.geometry.attributes.position, v = spots.array;
      this.time = (this.time || 0) + dt;
      for (let i = 0; i < spots.count; i++) {
        v[i * 3] += Math.sin(this.time + i) * dt * 1.8;
        v[i * 3 + 1] -= dt * (2 + i % 4);
        if (v[i * 3 + 1] < 30) v[i * 3 + 1] = 100;
      }
      spots.needsUpdate = true;
    }
    this.renderer.render(this.scene, this.camera);
  }
}

let island, last = 0, seen = true;
now.p = place();
paint(now.p);
function frameLoop(time) {
  if (!seen || document.hidden) { last = 0; return; }
  const dt = last ? Math.min(0.05, (time - last) / 1000) : 0;
  last = time;
  const want = place();
  now.p = calm ? Math.round(want) : Math.abs(want - now.p) < 0.0005 ? want : mix(now.p, want, 1 - Math.exp(-dt * 7));
  const scene = paint(now.p);
  island?.draw(scene, calm ? 0 : dt);
  requestAnimationFrame(frameLoop);
}
const wake = () => { if (seen && !document.hidden && !last) requestAnimationFrame(frameLoop); };
new IntersectionObserver(([e]) => { seen = e.isIntersecting; wake(); }).observe(tour);
document.addEventListener('visibilitychange', wake);
wake();
const past = () => document.body.classList.toggle('past', tour.getBoundingClientRect().bottom < 56);
addEventListener('scroll', past, { passive: true });
past();

try {
  const { group } = await loadMap(stage.dataset.map);
  island = new Island(group);
  tour.classList.add('ready');
} catch (error) {
  console.warn('no 3D on this device, showing photographs', error);
  tour.classList.add('flat');
}
