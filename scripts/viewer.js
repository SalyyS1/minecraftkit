// Plays .bbmodel files in the browser: bones, cube faces, keyframes, glow, and an in-model camera.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

const RAD = Math.PI / 180;
const num = v => { const n = parseFloat(v); return Number.isFinite(n) ? n : 0; };

// [top-left, bottom-left, bottom-right, top-right] of each face, seen from outside.
const CORNERS = {
  north: (a, b) => [[b[0], b[1], a[2]], [b[0], a[1], a[2]], [a[0], a[1], a[2]], [a[0], b[1], a[2]]],
  south: (a, b) => [[a[0], b[1], b[2]], [a[0], a[1], b[2]], [b[0], a[1], b[2]], [b[0], b[1], b[2]]],
  east: (a, b) => [[b[0], b[1], b[2]], [b[0], a[1], b[2]], [b[0], a[1], a[2]], [b[0], b[1], a[2]]],
  west: (a, b) => [[a[0], b[1], a[2]], [a[0], a[1], a[2]], [a[0], a[1], b[2]], [a[0], b[1], b[2]]],
  up: (a, b) => [[a[0], b[1], a[2]], [a[0], b[1], b[2]], [b[0], b[1], b[2]], [b[0], b[1], a[2]]],
  down: (a, b) => [[a[0], a[1], b[2]], [a[0], a[1], a[2]], [b[0], a[1], a[2]], [b[0], a[1], b[2]]],
};
const NORMAL = { north: [0, 0, -1], south: [0, 0, 1], east: [1, 0, 0], west: [-1, 0, 0], up: [0, 1, 0], down: [0, -1, 0] };

async function loadTexture(entry) {
  const image = new Image();
  image.src = entry.source;
  await image.decode();
  const map = new THREE.Texture(image);
  map.magFilter = map.minFilter = THREE.NearestFilter;
  map.generateMipmaps = false;
  map.colorSpace = THREE.SRGBColorSpace;
  map.needsUpdate = true;
  // A texture taller than its UV area is a vertical strip of frames.
  const frames = Math.max(1, Math.round(image.height * (entry.uv_width || image.width) / (image.width * (entry.uv_height || image.height))));
  map.repeat.y = 1 / frames;
  map.offset.y = 1 - 1 / frames;
  const glow = entry.render_mode === 'emissive';
  // Slime, glass, ghosts: many half clear pixels. The solid ones are drawn first, the clear ones over them without hiding what is behind.
  const pen = Object.assign(document.createElement('canvas'), { width: image.width, height: image.height }).getContext('2d');
  pen.drawImage(image, 0, 0);
  const pixels = pen.getImageData(0, 0, image.width, image.height).data;
  let clear = 0, full = 0;
  for (let i = 3; i < pixels.length; i += 4) { if (pixels[i] > 229) full++; else if (pixels[i] > 25) clear++; }
  const seeThrough = clear > 40 && clear > full * 0.02;
  const Kind = glow ? THREE.MeshBasicMaterial : THREE.MeshLambertMaterial;
  const make = side => {
    const material = new Kind({ map, alphaTest: seeThrough ? 0.9 : 0.5, side });
    if (seeThrough) material.userData.over = new Kind({ map, alphaTest: 0.1, side, transparent: true, depthWrite: false });
    return material;
  };
  return {
    map, frames, ticks: entry.frame_time || 1, glow, w: entry.uv_width || image.width, h: entry.uv_height || image.height,
    both: make(THREE.DoubleSide), front: make(THREE.FrontSide),
  };
}

export async function buildModel(json) {
  const textures = await Promise.all((json.textures || []).map(loadTexture));
  const cubes = new Map(json.elements.filter(e => e.from).map(e => [e.uuid, e]));
  const groups = new Map((json.groups || []).map(g => [g.uuid, g]));
  const legacy = num((json.meta || {}).format_version) < 5;
  // Artists turn a cube inside out to show the inside of a shell; then every face may draw one side only.
  const shells = [...cubes.values()].some(e => e.from.some((v, i) => e.to[i] < v));
  const root = new THREE.Group(), bones = new Map(), named = {}, waiting = [];       // waiting = groups with a closed eye in Blockbench

  const addCubes = (holder, ids, pivot, closed) => {
    const layers = new Map();
    for (const id of ids) {
      const cube = cubes.get(id);
      if (!cube || cube.visibility === false && !closed) continue;
      const grow = num(cube.inflate), a = cube.from.map(v => v - grow), b = cube.to.map(v => v + grow);
      const o = cube.origin || [0, 0, 0], r = cube.rotation || [0, 0, 0];
      const turn = new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(r[0] * RAD, r[1] * RAD, r[2] * RAD, 'ZYX'));
      const m = new THREE.Matrix4().makeTranslation(o[0] - pivot[0], o[1] - pivot[1], o[2] - pivot[2])
        .multiply(turn).multiply(new THREE.Matrix4().makeTranslation(-o[0], -o[1], -o[2]));
      // The two faces of a flat plane share one depth, so each may only draw its own side.
      const drawn = Object.values(cube.faces || {}).filter(f => f && f.texture !== null).length;
      const side = drawn > 1 && (shells || a.some((v, i) => Math.abs(b[i] - v) < 0.01)) ? 'front' : 'both';
      for (const [name, face] of Object.entries(cube.faces || {})) {
        const tex = face && face.texture !== null && textures[face.texture];
        if (!tex || !CORNERS[name]) continue;
        const layer = layers.get(tex[side]) || layers.set(tex[side], { glow: tex.glow, pos: [], nor: [], uv: [] }).get(tex[side]);
        const points = CORNERS[name](a, b).map(p => new THREE.Vector3(...p).applyMatrix4(m));
        const normal = new THREE.Vector3(...NORMAL[name]).transformDirection(turn);
        const [u1, v1, u2, v2] = face.uv;
        let uv = [[u1, v1], [u1, v2], [u2, v2], [u2, v1]];
        const step = Math.round(num(face.rotation) / 90) % 4;
        uv = uv.slice(step).concat(uv.slice(0, step));
        for (const i of [0, 1, 2, 0, 2, 3]) {
          layer.pos.push(points[i].x, points[i].y, points[i].z);
          layer.nor.push(normal.x, normal.y, normal.z);
          layer.uv.push(uv[i][0] / tex.w, 1 - uv[i][1] / tex.h);
        }
      }
    }
    for (const [material, d] of layers) {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute(d.pos, 3));
      g.setAttribute('normal', new THREE.Float32BufferAttribute(d.nor, 3));
      g.setAttribute('uv', new THREE.Float32BufferAttribute(d.uv, 2));
      const mesh = new THREE.Mesh(g, material);
      mesh.castShadow = !d.glow;
      mesh.receiveShadow = !d.glow;
      mesh.frustumCulled = false;
      holder.add(mesh);
      if (material.userData.over) {
        const over = new THREE.Mesh(g, material.userData.over);
        over.frustumCulled = false;
        over.renderOrder = 1;
        holder.add(over);
      }
    }
  };

  const walk = (nodes, parent, parentPivot, above = null, closed = false) => {
    addCubes(parent, nodes.filter(n => typeof n === 'string'), parentPivot, closed);
    for (const node of nodes) {
      if (typeof node === 'string') continue;
      const data = { ...groups.get(node.uuid), ...node }, pivot = data.origin || [0, 0, 0], rest = data.rotation || [0, 0, 0];
      const holder = new THREE.Group();
      holder.name = data.name;
      holder.rotation.order = 'ZYX';
      parent.add(holder);
      const offset = pivot.map((v, i) => v - parentPivot[i]);
      holder.position.set(...offset);
      holder.rotation.set(...rest.map(v => v * RAD));
      const bone = { holder, offset, rest, above }, shut = data.visibility === false;
      bones.set(data.uuid, bone);
      named[data.name] = holder;
      if (shut && !closed) waiting.push(bone);
      walk(node.children || [], holder, pivot, bone, closed || shut);
    }
  };
  walk(json.outliner || [], root, [0, 0, 0]);

  const flip = legacy ? { rotation: [-1, -1, 1], position: [-1, 1, 1], scale: [1, 1, 1] } : { rotation: [1, 1, 1], position: [1, 1, 1], scale: [1, 1, 1] };
  const clips = (json.animations || []).map(anim => ({
    name: anim.name, length: num(anim.length), loop: anim.loop,
    tracks: Object.entries(anim.animators || {}).flatMap(([id, animator]) => {
      const bone = bones.get(id), by = {};
      if (!bone) return [];
      for (const k of animator.keyframes || []) {
        if (!flip[k.channel]) continue;
        const p = k.data_points[0], fallback = k.channel === 'scale' ? 1 : 0;
        const value = ['x', 'y', 'z'].map((axis, i) => (p[axis] === undefined || p[axis] === '' ? fallback : num(p[axis])) * flip[k.channel][i]);
        (by[k.channel] ||= []).push({ t: num(k.time), v: value, mode: k.interpolation || 'linear' });
      }
      return Object.entries(by).map(([channel, keys]) => ({ bone, channel, keys: keys.sort((x, y) => x.t - y.t) }));
    }),
  }));
  // What a clip leaves alone, above it too, goes on with the loop below, as on a server.
  for (const clip of clips) {
    clip.keyed = new Set(clip.tracks.map(t => t.bone));
    clip.free = bone => { for (let b = bone; b; b = b.above) if (clip.keyed.has(b)) return false; return true; };
    // A clip that has a key for the size of every waiting part belongs to the second form.
    clip.second = waiting.length > 0 && waiting.every(w => clip.tracks.some(t => t.bone === w && t.channel === 'scale'));
  }
  return { root, bones, named, clips, waiting, flipbooks: textures.filter(t => t.frames > 1) };
}

function sample(keys, t) {
  let i = keys.findIndex(k => k.t > t);
  if (i === 0) return keys[0].v;
  if (i < 0) return keys[keys.length - 1].v;
  const a = keys[i - 1], b = keys[i];
  if (a.mode === 'step') return a.v;
  const x = (t - a.t) / (b.t - a.t);
  if (a.mode !== 'catmullrom' && b.mode !== 'catmullrom') return a.v.map((v, n) => v + (b.v[n] - v) * x);
  const before = keys[i - 2] || a, after = keys[i + 1] || b;
  return a.v.map((p1, n) => {
    const p0 = before.v[n], p2 = b.v[n], p3 = after.v[n], m1 = (p2 - p0) / 2, m2 = (p3 - p1) / 2;
    return (2 * p1 - 2 * p2 + m1 + m2) * x ** 3 + (-3 * p1 + 3 * p2 - 2 * m1 - m2) * x ** 2 + m1 * x + p1;
  });
}

// second = { below: clip, hide: [names] }: the second form of a boss. Parts that wait are shown, others are gone, and a loop runs below the clip.
export function pose(model, clip, time, second = null) {
  for (const { holder, offset, rest } of model.bones.values()) {
    holder.position.set(...offset);
    holder.rotation.set(rest[0] * RAD, rest[1] * RAD, rest[2] * RAD);
    holder.scale.set(1, 1, 1);
  }
  for (const { map, frames, ticks } of model.flipbooks) map.offset.y = 1 - (Math.floor(time * 20 / ticks) % frames + 1) / frames;
  for (const w of model.waiting) w.holder.visible = !!second || !!clip?.second;
  for (const [name, holder] of Object.entries(model.named)) if (second?.hide?.includes(name)) holder.scale.setScalar(1e-5);
  if (!clip) return;
  const below = second?.below && second.below !== clip && clip.loop !== 'loop' ? second.below : null;
  const tracks = below ? [...below.tracks.filter(t => clip.free(t.bone)).map(t => [t, time % below.length]), ...clip.tracks.map(t => [t, time])] : clip.tracks.map(t => [t, time]);
  for (const [{ bone, channel, keys }, at] of tracks) {
    if (channel === 'scale' && second?.hide?.includes(bone.holder.name)) continue;
    const v = sample(keys, at), { holder, offset, rest } = bone;
    if (channel === 'rotation') holder.rotation.set(...v.map((d, i) => (d + rest[i]) * RAD));
    else if (channel === 'position') holder.position.set(...v.map((d, i) => d + offset[i]));
    else holder.scale.set(...v.map(s => s || 1e-5));
  }
}

export class Viewer {
  // options: clip, frame (clip that sets the framing), view [yaw, pitch], zoom, sky, ground, cinema, autoplay, spin
  constructor(box, options = {}) {
    this.box = box;
    this.opt = { view: [35, 14], zoom: 1, sky: '#1b1d29', ground: '#262a3a', ...options };
    this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: !!options.capture });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    box.append(this.renderer.domElement);
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(this.opt.sky);
    this.camera = new THREE.PerspectiveCamera(this.opt.cinema ? 40 : 32, 1, 2, 4000);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.enablePan = false;
    this.controls.enableZoom = false; // the page must keep scrolling; zoom has buttons
    this.composer = new EffectComposer(this.renderer);
    this.composer.addPass(new RenderPass(this.scene, this.camera));
    this.bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), 0.35, 0.5, 0.85);
    this.composer.addPass(this.bloom);
    this.composer.addPass(new OutputPass());
    this.time = 0;
    this.playing = this.opt.autoplay !== false;
    this.free = !this.opt.cinema;
  }

  async load(url) {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${url}: ${response.status}`);
    this.model = await buildModel(await response.json());
    this.scene.add(this.model.root);
    this.setClip(this.opt.clip || (this.model.clips[0] || {}).name);
    this.frame();
    this.resize();
    this.watch = new ResizeObserver(() => { this.resize(); this.draw(); });
    this.watch.observe(this.box);
    return this;
  }

  close() {
    this.watch?.disconnect();
    this.draw = () => {};
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }

  setClip(name) {
    this.clip = this.model.clips.find(c => c.name === name) || null;
    this.time = 0;
    this.playing = true;
    if (!this.center || this.opt.cinema) return;
    this.measure().getCenter(this.center);
    this.touched = false;
    this.refit();
  }

  // The second form of a boss: item.second = { loop: 'idle_rage', hide: ['armor_chest'] }.
  setSecond(on) {
    const { loop, hide } = this.opt.second;
    this.second = on ? { below: this.model.clips.find(c => c.name === loop), hide } : null;
    this.draw();
  }

  refit() { if (!this.opt.cinema && !this.touched) this.fit(...this.opt.view, this.opt.zoom); }

  // Corners of every visible part across the current clip.
  measure() {
    const all = new THREE.Box3(), size = new THREE.Vector3(), clip = this.model.clips.find(c => c.name === this.opt.frame) || this.clip, steps = clip ? 14 : 1;
    this.points = [];
    for (let i = 0; i < steps; i++) {
      pose(this.model, clip, clip ? clip.length * i / steps : 0, this.second);
      this.model.root.updateMatrixWorld(true);
      this.model.root.traverse(o => {
        for (let up = o; up; up = up.parent) if (!up.visible) return;
        if (!o.isMesh) return;
        const { min, max } = o.geometry.boundingBox || (o.geometry.computeBoundingBox(), o.geometry.boundingBox);
        const corners = [0, 1, 2, 3, 4, 5, 6, 7].map(n => new THREE.Vector3(n & 1 ? max.x : min.x, n & 2 ? max.y : min.y, n & 4 ? max.z : min.z).applyMatrix4(o.matrixWorld));
        new THREE.Box3().setFromPoints(corners).getSize(size);
        if (Math.max(size.x, size.y, size.z) < 0.05) return; // hidden by scale
        corners.forEach(c => { this.points.push(c); all.expandByPoint(c); });
      });
    }
    return all;
  }

  // Move the camera back along a direction until every point fits the picture.
  fit(yaw, pitch, zoom = 1) {
    const dir = new THREE.Vector3(Math.sin(yaw * RAD) * Math.cos(pitch * RAD), Math.sin(pitch * RAD), -Math.cos(yaw * RAD) * Math.cos(pitch * RAD));
    const right = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 1, 0), dir).normalize(), up = new THREE.Vector3().crossVectors(dir, right);
    const tall = Math.tan(this.camera.fov * RAD / 2), wide = tall * this.camera.aspect;
    const range = (axis, slope) => {
      let hi = -Infinity, lo = Infinity;
      for (const p of this.points) { const x = p.dot(axis), z = p.dot(dir) * slope; hi = Math.max(hi, x + z); lo = Math.min(lo, x - z); }
      return [(hi + lo) / 2, (hi - lo) / 2 / slope];
    };
    const [x, dx] = range(right, wide), [y, dy] = range(up, tall);
    const reach = Math.max(dx, dy) * 1.06, depth = this.center.dot(dir);
    const target = new THREE.Vector3().addScaledVector(right, x).addScaledVector(up, y).addScaledVector(dir, depth);
    const distance = (reach - depth) / zoom;
    this.controls.target.copy(target);
    this.controls.minDistance = distance * 0.3;
    this.controls.maxDistance = distance * 2;
    this.camera.position.copy(target).addScaledVector(dir, distance);
    this.camera.lookAt(target);
  }

  frame() {
    const box = this.measure(), size = box.getSize(new THREE.Vector3()), center = box.getCenter(new THREE.Vector3());
    const radius = size.length() / 2;
    this.radius = radius;
    this.center = center;
    this.controls.maxPolarAngle = Math.PI * 0.56;
    this.controls.addEventListener('start', () => { this.touched = true; });

    this.scene.add(new THREE.HemisphereLight('#dfe6ff', '#6b5a4c', 1.9));
    const sun = new THREE.DirectionalLight('#fff1dc', 2.4);
    sun.position.set(center.x - radius * 1.2, center.y + radius * 2.2, center.z - radius * 1.8);
    sun.target.position.copy(center);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.bias = -0.0006;
    sun.shadow.normalBias = 0.25;
    Object.assign(sun.shadow.camera, { left: -radius * 1.2, right: radius * 1.2, top: radius * 1.2, bottom: -radius * 1.2, near: 1, far: radius * 7 });
    this.scene.add(sun, sun.target);
    if (this.opt.ground && !this.opt.cinema) {
      const floor = new THREE.Mesh(new THREE.CircleGeometry(radius * 1.5, 64), new THREE.MeshLambertMaterial({ color: this.opt.ground }));
      floor.rotation.x = -Math.PI / 2;
      floor.position.y = Math.min(0, box.min.y) - 0.05;
      floor.receiveShadow = true;
      this.scene.add(floor);
    }
  }

  resize() {
    const { clientWidth: w, clientHeight: h } = this.box;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.composer.setSize(w, h);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.refit();
  }

  zoom(factor) {
    this.touched = true;
    const arm = this.camera.position.clone().sub(this.controls.target).multiplyScalar(factor);
    arm.clampLength(this.controls.minDistance, this.controls.maxDistance);
    this.camera.position.copy(this.controls.target).add(arm);
    this.draw();
  }

  seek(time) { this.time = time; this.draw(); }

  draw() {
    if (!this.model) return;
    pose(this.model, this.clip, this.time, this.second);
    const eye = this.model.named.camera, target = this.model.named.camera_target;
    if (this.opt.cinema && !this.free && eye && target) {
      this.model.root.updateMatrixWorld(true);
      eye.getWorldPosition(this.camera.position);
      this.camera.lookAt(target.getWorldPosition(new THREE.Vector3()));
    } else this.controls.update();
    this.composer.render();
  }

  // The current clip, or a full turn of a still model, as pictures seen from the present camera.
  async film({ fps = 20, width = 480, progress = () => {} } = {}) {
    const { clientWidth: w, clientHeight: h } = this.box, high = Math.round(width * Math.min(1, h / w) / 2) * 2, ratio = this.renderer.getPixelRatio();
    const copy = document.createElement('canvas'), pen = copy.getContext('2d', { willReadFrequently: true }), frames = [], was = { time: this.time, playing: this.playing };
    const length = this.clip ? this.clip.length : 4, rest = this.clip && this.clip.loop !== 'loop' ? 0.6 : 0, count = Math.min(240, Math.round((length + rest) * fps));
    const arm = this.camera.position.clone().sub(this.controls.target), damping = this.controls.enableDamping;
    copy.width = width;
    copy.height = high;
    this.busy = true;
    this.controls.enableDamping = false;
    this.renderer.setPixelRatio(1);
    this.renderer.setSize(width * 2, high * 2, false);                               // drawn at twice the size: smooth edges
    this.composer.setPixelRatio(1);
    this.composer.setSize(width * 2, high * 2);
    this.camera.aspect = width / high;
    this.camera.updateProjectionMatrix();
    for (let i = 0; i < count; i++) {
      if (!this.clip) this.camera.position.copy(this.controls.target).add(arm.clone().applyAxisAngle(new THREE.Vector3(0, 1, 0), i / count * Math.PI * 2));
      this.seek(Math.min(i / fps, length - (rest ? 1e-4 : 0)));
      pen.drawImage(this.renderer.domElement, 0, 0, width, high);
      frames.push(pen.getImageData(0, 0, width, high));
      progress((i + 1) / count);
      if (i % 4 === 3) await new Promise(done => setTimeout(done));
    }
    this.renderer.setPixelRatio(ratio);
    this.composer.setPixelRatio(ratio);
    this.controls.enableDamping = damping;
    this.camera.position.copy(this.controls.target).add(arm);
    this.busy = false;
    const kept = this.touched;
    this.touched = true;                                                             // resize() must not move the camera back
    this.resize();
    this.touched = kept;
    Object.assign(this, was);
    this.draw();
    return frames;
  }

  tick(delta) {
    if (this.busy) return;
    if (this.playing && this.clip) {
      this.time += delta;
      const end = this.clip.length;
      if (this.time >= end) {
        if (this.clip.loop === 'loop') this.time %= end;
        else if (this.time > end + 1) this.time = 0; // hold the last frame for a second, then replay
      }
    }
    const shown = this.time;
    this.time = Math.min(shown, this.clip ? this.clip.length : 0);
    this.draw();
    this.time = shown;
  }
}
