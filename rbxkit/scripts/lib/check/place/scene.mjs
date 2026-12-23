// The scene of a place in the form of the scene file (scripts/luau/scene.luau writes the same with Lune), made in this
// process in a few milliseconds: parts, lights, particles, light. Rules about looks and phones read only this.
//   const scene = sceneOf(place, api)      scene.parts[i] = { id, n, path, cls, k, s, c, rgb, m, t, r, sh, anchored, collide, tags, attr, thing }
// "thing" leads back to the raw entry of the file; the scene file has no such key.
const SHAPES = ["ball", "block", "cylinder", "wedge", "corner", "block"];
// DataModelMesh changes what is seen: Head 0, Torso 1, Wedge 2, Sphere 3, Cylinder 4, FileMesh 5, Brick 6 ...
const MESHES = { 0: "head", 1: "block", 2: "wedge", 3: "ball", 4: "cylinder", 5: "mesh", 6: "block", 11: "corner" };
const rgb = (value) => value ?? [0.639, 0.635, 0.647];

export function kindOf(thing, api) {
  if (thing.cls === "Part" || thing.cls === "SpawnLocation" || thing.cls === "Seat" || thing.cls === "VehicleSeat" || thing.cls === "FlagStand" || thing.cls === "Platform" || thing.cls === "SkateboardPlatform") return SHAPES[thing.get("Shape") ?? 1] ?? "block";
  if (thing.cls === "WedgePart") return "wedge";
  if (thing.cls === "CornerWedgePart") return "corner";
  if (thing.cls === "TrussPart") return "truss";
  if (thing.cls === "MeshPart" || api.isA(thing.cls, "PartOperation")) return "mesh";
  return "block";
}

export function sceneOf(place, api) {
  const workspace = place.service("Workspace"), parts = [], lights = [], emit = [], byThing = new Map();
  const material = (value) => api.enumName("Material", value) ?? "Plastic";
  const roots = workspace ? [workspace] : place.roots;
  for (const root of roots) {
    for (const thing of root.all()) {
      if (!api.isA(thing.cls, "BasePart") || thing.cls === "Terrain") continue;
      const size = thing.get("Size") ?? [4, 1.2, 2], frame = thing.get("CFrame") ?? null;
      const special = thing.kids.find((kid) => api.isA(kid.cls, "DataModelMesh"));
      let k = kindOf(thing, api), s = size;
      if (special) {
        const scale = special.get("Scale") ?? [1, 1, 1];
        k = special.cls === "SpecialMesh" ? MESHES[special.get("MeshType") ?? 0] ?? k : special.cls === "CylinderMesh" ? "cylinder" : special.cls === "FileMesh" ? "mesh" : "block";
        if (k !== "mesh") s = size.map((v, i) => v * scale[i]);
      }
      const part = {
        id: parts.length + 1, n: thing.name, path: pathIn(thing, workspace), cls: thing.cls, k, s, c: frame ?? [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1],
        rgb: rgb(thing.get("Color")), m: material(thing.get("Material") ?? 256), t: thing.get("Transparency") ?? 0, r: thing.get("Reflectance") ?? 0, sh: thing.get("CastShadow") !== false,
        anchored: thing.get("Anchored") === true, collide: thing.get("CanCollide") !== false, tags: thing.tags, attr: thing.attributes, box: size, placed: frame !== null, thing,
      };
      byThing.set(thing, part);
      parts.push(part);
    }
    for (const thing of root.all()) {
      const light = api.isA(thing.cls, "Light");
      if (!light && !["ParticleEmitter", "Fire", "Smoke", "Sparkles", "Beam", "Trail", "Highlight"].includes(thing.cls)) continue;
      const on = thing.get("Enabled") !== false, holder = above(thing, byThing);
      if (light) {
        if (on) lights.push({ k: thing.cls, part: holder?.id ?? 0, path: pathIn(thing, workspace), p: holder ? holder.c.slice(0, 3) : [0, 0, 0], rgb: thing.get("Color") ?? [1, 1, 1], b: thing.get("Brightness") ?? 1, r: thing.get("Range") ?? 8, shadows: thing.get("Shadows") === true, thing });
      } else emit.push({ k: thing.cls, on, part: holder?.id ?? 0, path: pathIn(thing, workspace), p: holder ? holder.c.slice(0, 3) : null, rate: thing.get("Rate") ?? 20, life: thing.get("Lifetime") ?? [5, 10], tex: thing.get("Texture") ?? null, thing });
    }
  }
  return { format: "rbxkit-scene", parts, lights, emit, lighting: lightingOf(place, api), terrain: terrainOf(workspace, api), counts: { parts: parts.length, instances: place.things.length, lights: lights.length } };
}

function above(thing, byThing) {
  for (let at = thing.parent; at; at = at.parent) if (byThing.has(at)) return byThing.get(at);
  return null;
}

function pathIn(thing, workspace) {
  const names = [];
  for (let at = thing; at && at !== workspace; at = at.parent) names.unshift(at.name);
  return names.join("/");
}

function lightingOf(place, api) {
  const L = place.service("Lighting");
  if (!L) return {};
  const enumOf = (name, list) => (L.has(name) ? api.enumName(list, L.get(name)) : null);
  const clock = L.get("ClockTime") ?? hours(L.get("TimeOfDay"));
  const kid = (cls) => L.kids.find((one) => one.cls === cls && one.get("Enabled") !== false) ?? null;
  const air = kid("Atmosphere"), sky = kid("Sky"), bloom = kid("BloomEffect"), colors = kid("ColorCorrectionEffect");
  return {
    time: clock, brightness: L.get("Brightness") ?? 1, ambient: L.get("Ambient") ?? [0.5, 0.5, 0.5], outdoor: L.get("OutdoorAmbient") ?? [0.5, 0.5, 0.5], exposure: L.get("ExposureCompensation") ?? 0,
    shiftTop: L.get("ColorShift_Top") ?? [0, 0, 0], diffuse: L.get("EnvironmentDiffuseScale") ?? 0, specular: L.get("EnvironmentSpecularScale") ?? 0, shadows: L.get("GlobalShadows") === true, softness: L.get("ShadowSoftness") ?? 0.5,
    style: enumOf("LightingStyle", "LightingStyle"), technology: enumOf("Technology", "Technology"), fog: { near: L.get("FogStart") ?? 0, far: L.get("FogEnd") ?? 100000 },
    atmosphere: air && { density: air.get("Density") ?? 0.395, color: air.get("Color") ?? [0.784, 0.667, 0.423], decay: air.get("Decay") ?? [0.361, 0.235, 0.055], haze: air.get("Haze") ?? 0, glare: air.get("Glare") ?? 0 },
    sky: sky && { bk: sky.get("SkyboxBk") ?? "" }, bloom: bloom && { intensity: bloom.get("Intensity") ?? 0.4, threshold: bloom.get("Threshold") ?? 0.95 }, colors: colors ? [{ saturation: colors.get("Saturation") ?? 0 }] : [],
  };
}
const hours = (text) => { const m = /^(\d+):(\d+)/.exec(String(text ?? "14:00:00")); return m ? Number(m[1]) + Number(m[2]) / 60 : 14; };

function terrainOf(workspace) {
  const terrain = workspace?.ofClass("Terrain"), grid = terrain?.exact("SmoothGrid") ?? "";
  return grid.length > 64 ? { bytes: grid.length, thing: terrain } : null;
}

// Geometry that several rules need

// corner points are not needed: the half sizes along the axes of the world are enough for boxes and grids
export function halfOf({ s, c }) {
  return [0, 1, 2].map((i) => (Math.abs(c[3 + 3 * i]) * s[0] + Math.abs(c[4 + 3 * i]) * s[1] + Math.abs(c[5 + 3 * i]) * s[2]) / 2);
}

// Is a point (in the world) inside the part? Balls and wedges are taken as what they are.
export function holds(part, x, y, z, slack = 0) {
  const { c, s } = part, dx = x - c[0], dy = y - c[1], dz = z - c[2];
  const u = (c[3] * dx + c[6] * dy + c[9] * dz) / (s[0] / 2 + slack), v = (c[4] * dx + c[7] * dy + c[10] * dz) / (s[1] / 2 + slack), w = (c[5] * dx + c[8] * dy + c[11] * dz) / (s[2] / 2 + slack);
  if (Math.abs(u) > 1 || Math.abs(v) > 1 || Math.abs(w) > 1) return false;
  if (part.k === "ball") return u * u + v * v + w * w <= 1;
  if (part.k === "cylinder") return v * v + w * w <= 1;
  if (part.k === "wedge") return v <= w; // the slope falls towards the front (-Z)
  if (part.k === "mesh") return false; // only the box is known, and a mesh seldom fills it
  return true;
}

// A grid over the ground: which parts are near this place?
export class Near {
  constructor(parts, cell = 16) {
    this.cell = cell;
    this.map = new Map();
    this.wide = [];
    for (const part of parts) {
      const half = halfOf(part), from = [part.c[0] - half[0], part.c[2] - half[2]].map((v) => Math.floor(v / cell)), to = [part.c[0] + half[0], part.c[2] + half[2]].map((v) => Math.floor(v / cell));
      if ((to[0] - from[0] + 1) * (to[1] - from[1] + 1) > 400) { this.wide.push(part); continue; }
      for (let i = from[0]; i <= to[0]; i++) for (let j = from[1]; j <= to[1]; j++) { const key = i * 73856093 + j; const list = this.map.get(key); if (list) list.push(part); else this.map.set(key, [part]); }
    }
  }
  at(x, z) {
    return [...(this.map.get(Math.floor(x / this.cell) * 73856093 + Math.floor(z / this.cell)) ?? []), ...this.wide];
  }
}
