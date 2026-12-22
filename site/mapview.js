// Shows a map exported by map_builder.py: orbit it, or walk in at eye level.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const LIGHT = [0.52, 0.7, 0.86, 1];

export async function loadMap(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  const raw = await response.arrayBuffer();
  const zipped = new Uint8Array(raw, 0, 2);
  const buffer = zipped[0] === 31 && zipped[1] === 139
    ? await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() : raw;
  const view = new DataView(buffer), length = view.getUint32(4, true);
  const header = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 8, length)));
  let at = 8 + length;
  const group = new THREE.Group();
  for (const { name, quads } of header.layers) {
    const spots = new Uint16Array(buffer.slice(at, at += quads * 24)), tint = new Uint8Array(buffer, at, quads * 3);
    at += quads * 3;
    const shade = new Uint8Array(buffer, at, quads);
    at += quads;
    const position = new Float32Array(quads * 12), color = new Float32Array(quads * 12), index = new Uint32Array(quads * 6);
    const c = new THREE.Color();
    for (let q = 0; q < quads; q++) {
      c.setRGB(tint[q * 3] / 255, tint[q * 3 + 1] / 255, tint[q * 3 + 2] / 255, THREE.SRGBColorSpace);
      const l = [0, 1, 2, 3].map(k => LIGHT[shade[q] >> 2 * k & 3]);
      for (let k = 0; k < 4; k++) {
        const v = q * 12 + k * 3;
        position[v] = spots[v] / 16 + header.origin[0];
        position[v + 1] = spots[v + 1] / 16;
        position[v + 2] = spots[v + 2] / 16 + header.origin[2];
        color[v] = c.r * l[k];
        color[v + 1] = c.g * l[k];
        color[v + 2] = c.b * l[k];
      }
      // Split along the brighter diagonal so corner shading stays even.
      index.set((l[0] + l[2] >= l[1] + l[3] ? [0, 1, 2, 0, 2, 3] : [1, 2, 3, 1, 3, 0]).map(k => q * 4 + k), q * 6);
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(position, 3));
    geometry.setAttribute('color', new THREE.BufferAttribute(color, 3));
    geometry.setIndex(new THREE.BufferAttribute(index, 1));
    const water = name === 'water';
    const mesh = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: water, opacity: water ? 0.72 : 1, depthWrite: !water }));
    if (name === 'glow') mesh.material.color.setScalar(1.5);
    mesh.name = name;
    group.add(mesh);
  }
  return { header, group };
}

export class MapViewer {
  // options: sky, fog, light (tint for everything that does not glow), view [yaw, pitch], zoom, target [x, y, z],
  // spin, shift (moves the map to the right, 0 to 0.5), fall (colour of drifting petals, leaves or snow), capture
  constructor(box, options = {}) {
    this.box = box;
    this.opt = { sky: '#cfe6f5', view: [35, 28], zoom: 1, spin: 0, ...options };
    this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: !!options.capture });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    box.append(this.renderer.domElement);
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(this.opt.sky);
    this.camera = new THREE.PerspectiveCamera(38, 1, 0.5, 3000);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    Object.assign(this.controls, { enableDamping: true, enableZoom: false, maxPolarAngle: Math.PI * 0.55, autoRotate: !!this.opt.spin, autoRotateSpeed: this.opt.spin || 0 });
    this.controls.addEventListener('start', () => { this.controls.autoRotate = false; });
  }

  async load(url) {
    const { header, group } = await loadMap(url);
    this.header = header;
    this.scene.add(group);
    if (this.opt.light) for (const mesh of group.children) if (mesh.name !== 'glow') mesh.material.color.set(this.opt.light);
    const [w, h, d] = header.size, box = new THREE.Box3().setFromObject(group), size = box.getSize(new THREE.Vector3());
    this.center = this.opt.target ? new THREE.Vector3(...this.opt.target) : box.getCenter(new THREE.Vector3());
    this.reach = Math.max(size.x, size.z, size.y * 1.4);
    this.scene.fog = new THREE.Fog(this.opt.fog || this.opt.sky, this.reach * 1.6, this.reach * 4.5);
    this.look(...this.opt.view, this.opt.zoom);
    if (this.opt.fall) this.drift();
    this.watch = new ResizeObserver(() => this.resize());
    this.watch.observe(this.box);
    this.resize();
    return this;
  }

  // Yaw 0 looks from the south towards the north.
  look(yaw, pitch, zoom = 1, target = this.center) {
    const a = yaw * Math.PI / 180, b = pitch * Math.PI / 180, r = this.reach * 1.35 / zoom;
    this.controls.target.copy(target);
    this.camera.position.set(target.x + Math.sin(a) * Math.cos(b) * r, target.y + Math.sin(b) * r, target.z + Math.cos(a) * Math.cos(b) * r);
    this.controls.update();
  }

  // Place the camera like a player: feet position plus Minecraft yaw and pitch.
  stand(x, y, z, yaw, pitch) {
    const a = yaw * Math.PI / 180, b = pitch * Math.PI / 180;
    this.camera.position.set(x, y + 1.62, z);
    this.controls.target.set(x - Math.sin(a) * Math.cos(b), y + 1.62 - Math.sin(b), z + Math.cos(a) * Math.cos(b));
    this.controls.update();
  }

  zoom(factor) {
    this.camera.position.sub(this.controls.target).multiplyScalar(factor).clampLength(2, this.reach * 3).add(this.controls.target);
  }

  resize() {
    const { clientWidth: w, clientHeight: h } = this.box;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.fov = w / h < 1 ? 2 * Math.atan(Math.tan(19 * Math.PI / 180) * h / w) * 180 / Math.PI : 38;
    if (this.opt.shift) this.camera.setViewOffset(w, h, -w * this.opt.shift, 0, w, h);
    this.camera.updateProjectionMatrix();
    this.draw();
  }

  // Small squares that fall and sway through the whole scene.
  drift() {
    const count = 420, r = this.reach * 0.75, spots = new Float32Array(count * 3), c = this.center;
    for (let i = 0; i < count; i++) spots.set([c.x + (Math.random() * 2 - 1) * r, c.y + (Math.random() * 2 - 1) * r * 0.6, c.z + (Math.random() * 2 - 1) * r], i * 3);
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(spots, 3));
    this.flakes = new THREE.Points(geometry, new THREE.PointsMaterial({ color: this.opt.fall, size: 0.9 }));
    this.scene.add(this.flakes);
    this.clock = 0;
  }

  tick(delta) {
    if (this.flakes) {
      const spots = this.flakes.geometry.attributes.position, a = spots.array, low = this.center.y - this.reach * 0.45;
      this.clock += delta;
      for (let i = 0; i < spots.count; i++) {
        a[i * 3] += Math.sin(this.clock * 0.9 + i) * delta * 1.6;
        a[i * 3 + 1] -= delta * (3 + i % 5 * 0.6);
        if (a[i * 3 + 1] < low) a[i * 3 + 1] += this.reach * 0.9;
      }
      spots.needsUpdate = true;
    }
    this.draw();
  }

  close() {
    this.watch?.disconnect();
    this.draw = () => {};
    this.scene.traverse(o => { o.geometry?.dispose(); o.material?.dispose(); });
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }

  draw() {
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  }
}
