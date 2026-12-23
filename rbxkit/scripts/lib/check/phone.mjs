// What does the place cost on an ordinary phone? An estimate from the file, without running anything: how much stands in
// the fullest view of 500 studs, how many different things that are, how many shadows, streams and pictures.
// It says where the most can be saved. The truth is measured on a real phone (Shift F2, or the numbers of Creator Hub).
//   triangles per shape: block 12, wedge 8, corner 6, cylinder 64, ball 384; a mesh of the kit has its true number from
//   data/meshes.json, any other mesh is not known and taken as 1,000
import { existsSync, readFileSync } from "node:fs";
import { finding } from "./rules.mjs";

const TRIANGLES = { block: 12, wedge: 8, corner: 6, cylinder: 64, ball: 384, head: 400, truss: 200, mesh: 1000 };
const SEES = 500, SECTORS = 16, HALF = 50; // studs; a camera sees about 100 degrees from side to side
const LIST = new URL("../../../data/meshes.json", import.meta.url);
let known = null;
// number of a mesh -> its triangles, for every mesh the kit knows
export function meshTriangles(list = null) {
  if (!list && known) return known;
  const all = list ?? (existsSync(LIST) ? JSON.parse(readFileSync(LIST, "utf8")) : {}), found = new Map();
  const add = (address, n) => { const id = /\d{5,}/.exec(String(address ?? ""))?.[0]; if (id && n > 0) found.set(id, n); };
  for (const one of Object.values(all.meshes ?? {})) for (const part of one.parts ?? [one]) add(part.mesh, part.triangles ?? (one.parts ? one.triangles / one.parts.length : one.triangles));
  for (const form of Object.values(all.forms ?? {})) for (const [id, , n] of form.shapes) add(id, n);
  if (!list) known = found;
  return found;
}
function trianglesOf(part) {
  if (part.k !== "mesh") return TRIANGLES[part.k];
  const id = /\d{5,}/.exec(String(meshOf(part.thing)))?.[0];
  return meshTriangles().get(id) ?? TRIANGLES.mesh;
}
const count = (n) => Math.round(n).toLocaleString("en-US");

// Files of today write MeshContent and TextureContent, older ones MeshId and TextureID.
const meshOf = (thing) => thing.get("MeshId") ?? thing.get("MeshContent") ?? thing.kids.find((kid) => kid.cls === "SpecialMesh")?.get("MeshId") ?? "";
function sortOf(part) {
  const { thing } = part;
  let what = part.k;
  if (part.k === "mesh") {
    const skin = thing.kids.find((kid) => kid.cls === "SurfaceAppearance"), special = thing.kids.find((kid) => kid.cls === "SpecialMesh");
    what = `${meshOf(thing) || (thing.get("AssetId") ?? "")}|${skin ? skin.get("ColorMap") ?? "skin" : thing.get("TextureID") ?? thing.get("TextureContent") ?? special?.get("TextureId") ?? ""}`;
  }
  return `${what}|${part.m}|${thing.get("MaterialVariant") ?? ""}|${part.t > 0.02 ? "glass" : ""}`;
}

export function measure({ place, scene }) {
  const parts = scene.parts.filter((part) => part.t < 0.98).map((part) => ({ part, sort: sortOf(part), tris: trianglesOf(part) }));
  // where to look from: the spawns, the marks for pictures, the fullest corners
  const cells = new Map();
  for (const { part, tris } of parts) { const key = `${Math.floor(part.c[0] / 64)},${Math.floor(part.c[2] / 64)}`, cell = cells.get(key) ?? { n: 0, x: 0, z: 0 }; cell.n += tris; cell.x += part.c[0] * tris; cell.z += part.c[2] * tris; cells.set(key, cell); }
  const spots = [...cells.values()].sort((a, b) => b.n - a.n).slice(0, 6).map((cell) => ({ x: cell.x / cell.n, z: cell.z / cell.n, name: "the fullest corner" }));
  for (const part of scene.parts) if (part.cls === "SpawnLocation") spots.push({ x: part.c[0], z: part.c[2], name: "the spawn" });
  for (const thing of place.things) if (thing.tags.includes("View") && thing.get("CFrame")) { const [x, , z] = thing.get("CFrame"); spots.push({ x, z, name: `the view "${thing.attributes.Text ?? thing.name}"` }); }
  let worst = { triangles: 0, calls: 0, spot: spots[0] ?? { x: 0, z: 0, name: "the middle" }, by: {} };
  for (const spot of spots.slice(0, 24)) {
    const sum = new Float64Array(SECTORS), sorts = Array.from({ length: SECTORS }, () => new Set()), by = Array.from({ length: SECTORS }, () => ({}));
    for (const { part, sort, tris } of parts) {
      const dx = part.c[0] - spot.x, dz = part.c[2] - spot.z, far = Math.hypot(dx, dz);
      if (far - Math.max(...part.s) / 2 > SEES) continue;
      const cost = part.k === "mesh" ? tris * (far < 125 ? 1 : far < 250 ? 0.6 : 0.3) : tris, near = far < Math.max(...part.s) / 2 + 4, angle = ((Math.atan2(dz, dx) * 180) / Math.PI + 360) % 360;
      for (let i = 0; i < SECTORS; i++) {
        const off = Math.abs(((angle - (i * 360) / SECTORS + 540) % 360) - 180);
        if (!near && off > HALF) continue;
        sum[i] += cost;
        sorts[i].add(sort);
        by[i][part.k] = (by[i][part.k] ?? 0) + cost;
      }
    }
    for (let i = 0; i < SECTORS; i++) if (sum[i] + sorts[i].size * 1000 > worst.triangles + worst.sorts * 1000 || worst.sorts === undefined) worst = { triangles: sum[i], sorts: sorts[i].size, spot, by: by[i] };
  }
  const of = (...kinds) => place.things.filter((thing) => kinds.includes(thing.cls) && thing.top().cls === "Workspace");
  const pictures = new Map(), picture = (thing, name, size) => { const id = /\d{5,}/.exec(String(thing.get(name) ?? ""))?.[0]; if (id) pictures.set(id, { size, n: (pictures.get(id)?.n ?? 0) + 1 }); };
  for (const thing of place.things) {
    if (thing.cls === "Decal" || thing.cls === "Texture" || thing.cls === "ParticleEmitter" || thing.cls === "Beam" || thing.cls === "Trail") picture(thing, "Texture", 0.35);
    else if (thing.cls === "ImageLabel" || thing.cls === "ImageButton") picture(thing, "Image", 0.35);
    else if (thing.cls === "MeshPart") { picture(thing, "TextureID", 1.4); picture(thing, "TextureContent", 1.4); }
    else if (thing.cls === "SurfaceAppearance" || thing.cls === "MaterialVariant") for (const map of ["ColorMap", "NormalMap", "RoughnessMap", "MetalnessMap"]) picture(thing, map, 1.4);
  }
  const flat = new Set(of("Decal", "Texture").map((thing) => String(thing.get("Texture") ?? "")));
  const streams = scene.emit.filter((one) => one.k === "ParticleEmitter" && one.on && one.rate > 0);
  const terrain = scene.terrain ? 60000 : 0;
  return {
    instances: place.things.length, parts: scene.parts.length, bytes: place.bytes,
    triangles: worst.triangles + terrain, calls: worst.sorts === undefined ? 0 : worst.sorts + Math.min(flat.size, 60) + Math.min(streams.length, 40) + of("SurfaceGui", "BillboardGui").length + (scene.terrain ? 8 : 0) + 6,
    where: worst.spot.name, by: worst.by, terrain,
    shadows: scene.lights.filter((one) => one.shadows).length, lights: scene.lights.length,
    streams: streams.length, flood: streams.filter((one) => one.rate > 100), alive: streams.reduce((all, one) => all + Math.min(one.rate, 100) * ((one.life?.[0] ?? 5) + (one.life?.[1] ?? 10)) / 2, 0),
    small: scene.parts.filter((part) => part.sh && part.t < 0.9 && Math.max(...part.s) < 1.01), glass: scene.parts.filter((part) => part.t > 0.02 && part.t < 0.98),
    humanoids: place.things.filter((thing) => thing.cls === "Humanoid" && thing.top().cls === "Workspace").length, highlights: place.things.filter((thing) => thing.cls === "Highlight").length,
    pictures: pictures.size, pictureMb: [...pictures.values()].reduce((all, one) => all + one.size, 0), sorts: parts,
  };
}

function savings(m, own) {
  const list = [], all = m.triangles - m.terrain, balls = m.by.ball ?? 0;
  if (balls > all * 0.4 && balls > 20000) list.push([balls / own.triangles.look, `use fewer or lower-detailed balls (${Math.round((100 * balls) / all)} % of the triangles)`]);
  const once = new Map();
  for (const { part, sort } of m.sorts) if (part.k === "mesh") once.set(sort, (once.get(sort) ?? 0) + 1);
  const lonely = [...once.values()].filter((n) => n <= 2).length;
  if (lonely > 30) list.push([lonely / own.calls.look, `reuse meshes: ${lonely} of them stand only once or twice`]);
  if (m.small.length > 40) list.push([m.small.length / 900, `switch CastShadow off on ${count(m.small.length)} parts smaller than a stud`]);
  if (m.shadows > 3) list.push([m.shadows / own.shadows.look, `switch Shadows off on lamps that need none (${m.shadows} have them)`]);
  if (m.streams > 8) list.push([m.streams / own.streams.look, `start particle streams only near a player (${m.streams} always run)`]);
  if (m.glass.length > 60) list.push([m.glass.length / 600, `make ${count(m.glass.length)} half transparent parts solid or invisible`]);
  if (m.pictureMb > 60) list.push([m.pictureMb / own.pictures.look, `use smaller and fewer pictures (${m.pictures} different ones)`]);
  if (m.humanoids > 6) list.push([m.humanoids / own.humanoids.look, `give the ${m.humanoids} figures that only stand an AnimationController in place of a Humanoid`]);
  return list.sort((a, b) => b[0] - a[0]).slice(0, 3).map(([, say]) => say);
}

export function phone({ place, scene, limits }) {
  const out = [], own = limits.own, m = measure({ place, scene }), official = limits.limits;
  const add = (say, todo, more = {}) => out.push(finding("budget", { say, do: todo, ...more }));
  if (m.calls > own.calls.look) add(`About ${count(m.calls)} draw calls in the fullest view (${m.where}); plan with ${own.calls.look}.`, "Use the same mesh and material again and again, in other sizes and turnings.", m.calls > own.calls.bad ? { state: "bad" } : {});
  if (m.triangles > own.triangles.look) add(`About ${count(m.triangles)} triangles in the fullest view (${m.where}); plan with ${count(own.triangles.look)}.`, "Fewer balls and finer meshes; far houses with LevelOfDetail SLIM.", m.triangles > own.triangles.bad ? { state: "bad" } : {});
  if (m.shadows > own.shadows.look) add(`${m.shadows} lamps throw shadows.`, "Keep Shadows for the few lamps that carry the mood.");
  if (m.flood.length) add(`${m.flood.length === 1 ? "1 stream makes" : `${m.flood.length} streams make`} more than ${official["phone.particles"].value} particles a second, which a phone cuts off (first ${m.flood[0].path}).`, `Stay at ${official["phone.particles"].value} or below, with bigger and fewer particles.`, { path: m.flood[0].thing.path(), link: official["phone.particles"].link });
  if (m.streams > own.streams.look) add(`${m.streams} particle streams always run.`, "Switch them on only near a player.");
  if (m.pictureMb > own.pictures.look) add(`${m.pictures} different pictures need about ${count(m.pictureMb)} MB of memory if they are 1,024 pixels wide.`, `Most need ${official["picture.normal"].value} pixels, small ones 256.`, { link: official["picture.normal"].link });
  if (m.humanoids > own.humanoids.look) add(`${m.humanoids} figures in the world carry a Humanoid.`, "Figures that only stand need an AnimationController.");
  if (m.highlights > official.highlights.value) add(`${m.highlights} Highlights: only ${official.highlights.value} are shown.`, "Delete those that are switched off.", { link: official.highlights.link });
  if (m.bytes > own.megabytes.look * 1048576) add(`The place has ${(m.bytes / 1048576).toFixed(0)} MB: joining takes long on a phone.`, "Leave big meshes and unions out of the place file.");
  if (m.instances > own.instances.look) add(`The place holds ${count(m.instances)} things.`, "Merge small parts, or bring rooms in only when they are needed.");
  const best = savings(m, own);
  const say = `About ${count(m.calls)} draw calls and ${count(m.triangles)} triangles in the fullest view (plan: ${own.calls.look} and ${count(own.triangles.look)}), ${count(m.parts)} parts, ${(m.bytes / 1048576).toFixed(1)} MB.${best.length ? ` ${best.length === 1 ? "Best saving" : "Best savings"}: ${best.join("; ")}.` : ""}`;
  const { sorts, small, glass, flood, ...numbers } = m;
  return { findings: out, say, numbers: { ...numbers, small: small.length, glass: glass.length, flood: flood.length } };
}
