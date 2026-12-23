// Looks at the finished place: names the engine drops, settings that are missing, parts that fall, scripts that never run,
// uploads the game depends on. It reads the file as it lies on the disk (place/read.mjs), so nothing is hidden.
import { finding } from "../rules.mjs";
import { Near, halfOf, holds } from "./scene.mjs";

const SILENT = new Set(["AttributesSerialize", "Tags", "SourceAssetId", "Capabilities", "UniqueId", "HistoryId", "ScriptGuid", "DefinesCapabilities", "SerializedOverrides"]);
const FRAME = new Set(["Position", "Orientation", "Rotation", "WorldPosition", "WorldOrientation", "WorldCFrame", "WorldAxis", "WorldSecondaryAxis"]);
const CLIENT = new Set(["StarterPlayer", "StarterGui", "StarterPack", "ReplicatedFirst"]);
const SCRIPTS = new Set(["Script", "LocalScript", "ModuleScript"]);

// Gathers equal findings: one sentence, a number, the first places.
export class Heap {
  constructor() {
    this.map = new Map();
  }
  add(rule, key, path, more) {
    const id = `${rule}|${key}`, one = this.map.get(id);
    if (one) one.paths.push(path);
    else this.map.set(id, { rule, paths: [path], more });
  }
  list() {
    return [...this.map.values()].map(({ rule, paths, more }) => {
      const { say, ...rest } = more(paths.length, paths[0]);
      return finding(rule, { say, path: paths[0], count: paths.length, more: paths.slice(1, 40).map((path) => ({ path })), ...rest });
    });
  }
}

// names repeat in a world, places do not:  " at 27, 4, -12"
const at = (part) => ` at ${part.c.slice(0, 3).map((v) => Math.round(v) + 0).join(", ")}`;
const many = (count, one, more = `${one}s`) => (count === 1 ? `1 ${one}` : `${count} ${more}`);
const inside = (thing, test) => { for (let at = thing.parent; at; at = at.parent) if (test(at)) return true; return false; };

function names(place, api, heap, { strict }) {
  for (const thing of place.things) {
    if (!api.has(thing.cls)) {
      heap.add("unknown-class", thing.cls, thing.path(), (n, first) => { const near = api.near(thing.cls, Object.keys(api.raw)); return { say: `There is no class "${thing.cls}" in the engine${near ? `; "${near}" is meant` : ""} (${first}${n > 1 ? ` and ${n - 1} more` : ""}).`, do: near ? `Write ${near}.` : undefined }; });
      continue;
    }
    for (const name of thing.names()) {
      const found = api.property(thing.cls, name);
      if (!found) {
        // service settings of an older Studio are dropped without harm
        if (SILENT.has(name) || !thing.parent) continue;
        // a place that somebody saved with another Studio may hold names of that version; only near misses are worth a word
        if (!strict && !api.near(name, api.propertyNames(thing.cls))) continue;
        heap.add("unknown-property", `${thing.cls}.${name}`, thing.path(), (n, first) => { const near = api.near(name, api.propertyNames(thing.cls)); return { say: `${thing.cls} has no "${name}"${near ? `; "${near}" is meant` : ""} (${many(n, "thing")}, first ${first}).`, do: near ? `Write ${near}.` : undefined }; });
      } else if (found.marks.includes("x") && thing.parent && FRAME.has(name) && !api.isA(thing.cls, "GuiBase")) {
        const given = thing.exact(name), frame = thing.get("CFrame");
        if (given == null || !given.some((v) => Math.abs(v) > 0.001)) continue;
        // in a binary file every part has both; it is lost only when the CFrame does not say the same
        if (frame && (name !== "Position" || given.every((v, i) => Math.abs(v - frame[i]) < 0.01) || frame.slice(0, 3).some((v) => Math.abs(v) > 0.001))) continue;
        heap.add("never-read", `${thing.cls}.${name}`, thing.path(), (n, first) => ({ say: `${many(n, thing.cls)} ${n === 1 ? "has" : "have"} ${name} instead of CFrame: the engine puts ${n === 1 ? "it" : "them"} at 0, 0, 0 (first ${first}).` }));
      } else if (found.type.startsWith("Enum.") && thing.type(name) === "enum") {
        const value = thing.exact(name);
        if (value !== undefined && value !== null && api.enumName(found.type.slice(5), value) === null && api.enums[found.type.slice(5)]) heap.add("wrong-item", `${thing.cls}.${name}.${value}`, thing.path(), (n, first) => ({ say: `${found.type} has no item with the number ${value} (${thing.cls}.${name}, ${first}).` }));
      }
    }
  }
}

// What a place made in Studio today has, and a place from files has only when somebody writes it down.
function settings(place, api, heap, { strict, parts }) {
  const read = (cls, name) => {
    const thing = place.service(cls), member = api.property(cls, name) ?? api.property(cls, `${name}2`) ?? api.property(cls, `${name}Xml`);
    const value = thing?.get(name);
    if (value === undefined) return undefined;
    return member?.type.startsWith("Enum.") ? api.enumName(member.type.slice(5), value) : value;
  };
  const want = (cls, name, good, wanted, why, state = "bad") => {
    const value = read(cls, name);
    if (value !== undefined && good(value)) return;
    const hard = state === "bad" && strict;
    heap.add(hard ? "setting" : "setting-advice", `${cls}.${name}`, cls, () => ({ say: `${cls}.${name} is ${value === undefined ? "missing" : JSON.stringify(value)}: ${why}.`, do: `Write "${name}": ${JSON.stringify(wanted)} at "${cls}" in default.project.json.` }));
  };
  const yes = (value) => value === true;
  want("Workspace", "StreamingEnabled", yes, true, "a phone loads the whole map at once", parts > 1500 ? "bad" : "look");
  if (read("Workspace", "StreamingEnabled") === true) {
    want("Workspace", "StreamOutBehavior", (v) => v === "Opportunistic", "Opportunistic", "far things stay in the memory of the phone", "look");
    want("Workspace", "StreamingIntegrityMode", (v) => ["PauseOutsideLoadedArea", "MinimumRadiusPause"].includes(v), "PauseOutsideLoadedArea", "a fast player falls through ground that is not loaded yet", "look");
  }
  want("Workspace", "SignalBehavior", (v) => v === "Deferred", "Deferred", "events run in the old order; new places use Deferred", "look");
  want("Workspace", "PlayerCharacterDestroyBehavior", (v) => v === "Enabled", "Enabled", "players who have left stay in the memory", "look");
  want("Workspace", "PlayerScriptsUseInputActionSystem", (v) => v === "Enabled", "Enabled", "the default controls run through the old input system", "look");
  want("TextChatService", "ChatVersion", (v) => v === "TextChatService", "TextChatService", "the place falls back to the old chat, which Roblox has switched off");
  want("MaterialService", "Use2022Materials", yes, true, "wood, grass and stone look as before 2022");
  want("Lighting", "GlobalShadows", yes, true, "the sun throws no shadows");
  want("Lighting", "EnvironmentDiffuseScale", (v) => v > 0, 1, "the sky gives no light, everything looks flat");
  const style = read("Lighting", "LightingStyle"), technology = read("Lighting", "Technology");
  if (style === undefined && !["Future", "ShadowMap", "Voxel", "Unified"].includes(technology)) want("Lighting", "LightingStyle", () => false, "Realistic", "the engine takes its oldest light");
  want("SoundService", "RespectFilteringEnabled", yes, true, "a sound that one player starts is heard by all", "look");
  want("StarterPlayer", "CharacterUseJumpPower", (v) => v === false, false, "the jump is counted in power instead of studs", "look");
  if (read("ServerScriptService", "LoadStringEnabled") === true) heap.add("setting", "LoadStringEnabled", "ServerScriptService", () => ({ say: "ServerScriptService.LoadStringEnabled is on: any text can be run as code.", do: "Remove the setting." }));
}

function solids(place, scene, api, heap, { strict }) {
  const { parts } = scene, joined = new Set(), workspace = place.service("Workspace");
  if (!workspace) return;
  const partOf = new Map(parts.map((part) => [part.thing, part]));
  const mark = (thing) => { if (thing && partOf.has(thing)) joined.add(thing); else if (thing?.parent && partOf.has(thing.parent)) joined.add(thing.parent); };
  for (const thing of place.things) {
    if (api.isA(thing.cls, "JointInstance") || thing.cls === "WeldConstraint" || thing.cls === "NoCollisionConstraint") mark(thing.get("Part0") ?? thing.get("Part0Internal")), mark(thing.get("Part1") ?? thing.get("Part1Internal"));
    else if (api.isA(thing.cls, "Constraint")) mark(thing.get("Attachment0")), mark(thing.get("Attachment1"));
    else if (api.isA(thing.cls, "BodyMover")) mark(thing.parent);
  }
  const carried = (thing) => inside(thing, (at) => at.cls === "Tool" || at.cls === "Accessory" || (at.cls === "Model" && at.kids.some((kid) => kid.cls === "Humanoid" || kid.cls === "AnimationController")));
  const floor = workspace.get("FallHeightEnabled") === false ? -Infinity : workspace.get("FallenPartsDestroyHeight") ?? -500;
  const boxes = new Map();
  for (const part of parts) {
    const { thing, s, c, box } = part, path = thing.path();
    // glued by studs: old places join parts by the surfaces when the game starts
    const studs = ["TopSurface", "BottomSurface"].some((face) => [3, 4, 5].includes(thing.get(face)));
    if (!part.anchored && !joined.has(thing) && !carried(thing) && !studs && part.attr.Loose !== true) {
      heap.add("loose-part", "", path, (n, first) => ({ say: `${many(n, "part")} ${n === 1 ? "is" : "are"} neither anchored nor joined to anything and will fall (first ${first}${at(part)}).`, ...(strict ? {} : { state: "look" }) }));
    }
    if (Math.max(...box) > 2048) heap.add("huge-part", "", path, (n, first) => ({ say: `${many(n, "part")} longer than 2,048 studs: ${first}${at(part)}.` }));
    const visible = part.t < 0.98;
    if (!part.placed && !thing.has("Position")) heap.add("no-frame", "", path, (n, first) => ({ say: `${many(n, "part")} ${n === 1 ? "has" : "have"} no CFrame (first ${first}).` }));
    if (c[1] + halfOf(part)[1] < floor && part.collide && thing.name !== "Baseplate") heap.add("below-floor", "", path, (n, first) => ({ say: `${many(n, "part")} ${n === 1 ? "lies" : "lie"} below ${floor} studs, where every player and every loose thing is deleted (first ${first}${at(part)}).` }));
    if (visible && part.placed && part.k !== "mesh") {
      const key = `${part.k}|${c.map((v) => v.toFixed(2))}|${s.map((v) => v.toFixed(2))}`;
      if (boxes.has(key)) heap.add("same-place", "", path, (n, first) => ({ say: `${many(n, "part")} ${n === 1 ? "lies" : "lie"} exactly in another part of the same size (first ${first}${at(part)}).` }));
      else boxes.set(key, part);
    }
  }
}

// Faces in one plane, both turned the same way, of two different looks, and nothing in front of them.
export function planes(scene) {
  const groups = new Map(), hits = [];
  const solid = scene.parts.filter((part) => part.k === "block" && part.t < 0.5 && part.placed && Math.min(...part.s) >= 0.05);
  for (const part of solid) {
    // parts that are turned alike are compared in their own turning
    const { c, s } = part, axes = [[c[3], c[6], c[9]], [c[4], c[7], c[10]], [c[5], c[8], c[11]]];
    const main = axes.map((axis, i) => ({ axis, size: s[i] })).map((one) => { const big = one.axis.reduce((best, v, i) => (Math.abs(v) > Math.abs(one.axis[best]) + 1e-4 ? i : best), 0); return one.axis[big] < 0 ? { axis: one.axis.map((v) => -v), size: one.size, big } : { ...one, big }; }).sort((a, b) => a.big - b.big);
    if (new Set(main.map((one) => one.big)).size < 3) continue;
    const at = main.map((one) => one.axis[0] * c[0] + one.axis[1] * c[1] + one.axis[2] * c[2]), turn = main.map((one) => one.axis.map((v) => v.toFixed(3)).join(",")).join(";");
    for (let i = 0; i < 3; i++) for (const side of [-1, 1]) {
      const [j, k] = [(i + 1) % 3, (i + 2) % 3], level = at[i] + (side * main[i].size) / 2;
      const key = `${turn}|${i}|${side}|${Math.round(level * 200)}`;
      const face = { part, j: [at[j] - main[j].size / 2, at[j] + main[j].size / 2], k: [at[k] - main[k].size / 2, at[k] + main[k].size / 2], level, side, main, i, jj: j, kk: k };
      const list = groups.get(key);
      if (list) list.push(face);
      else groups.set(key, [face]);
    }
  }
  const look = ({ m, rgb, t }) => `${m}|${rgb.map((v) => Math.round(v * 255))}|${t}`;
  let near = null;
  for (const list of groups.values()) {
    if (list.length < 2) continue;
    list.sort((a, b) => a.j[0] - b.j[0]);
    for (let a = 0; a < list.length; a++) {
      for (let b = a + 1; b < list.length && list[b].j[0] < list[a].j[1]; b++) {
        const one = list[a], two = list[b];
        const j = [Math.max(one.j[0], two.j[0]), Math.min(one.j[1], two.j[1])], k = [Math.max(one.k[0], two.k[0]), Math.min(one.k[1], two.k[1])];
        if (j[1] - j[0] < 0.25 || k[1] - k[0] < 0.25 || look(one.part) === look(two.part)) continue;
        // something in front of the doubled place? then nobody sees it. Faces that look down are seen only from a room below.
        near ??= new Near(scene.parts.filter((part) => part.t < 0.5));
        const outward = one.main[one.i].axis[1] * one.side;
        if (outward < -0.9 && scene.terrain) continue;
        const free = outward < -0.9 ? [0.04, 1.5, 3, 4.5] : [0.04];
        const seen = [[0.5, 0.5], [0.15, 0.15], [0.85, 0.85]].some(([u, v]) => free.every((far) => {
          const spot = [0, 0, 0], add = (axis, amount) => { for (let q = 0; q < 3; q++) spot[q] += axis[q] * amount; };
          add(one.main[one.i].axis, one.level + one.side * far), add(one.main[one.jj].axis, j[0] + (j[1] - j[0]) * u), add(one.main[one.kk].axis, k[0] + (k[1] - k[0]) * v);
          return !near.at(spot[0], spot[2]).some((other) => other !== one.part && other !== two.part && holds(other, ...spot));
        }));
        if (seen) hits.push({ a: one.part, b: two.part, area: (j[1] - j[0]) * (k[1] - k[0]) });
        if (hits.length > 5000) return hits;
      }
    }
  }
  return hits.sort((a, b) => b.area - a.area);
}

function spawns(place, scene, heap) {
  const spots = scene.parts.filter((part) => part.cls === "SpawnLocation" && part.thing.get("Enabled") !== false);
  if (!spots.length) {
    if (place.things.some((thing) => thing.tags.includes("Spawn"))) return;
    // without one players start 100 studs above the middle: harmless only when there is ground
    const ground = new Near(scene.parts.filter((part) => part.collide && part.anchored)).at(0, 0).some((part) => { const half = halfOf(part); return Math.abs(part.c[0]) <= half[0] && Math.abs(part.c[2]) <= half[2]; });
    return heap.add("no-spawn", "", "Workspace", () => ({ say: `The place has no SpawnLocation: players start 100 studs above 0, 0${ground || scene.terrain ? "" : ", where no ground is"}.`, ...(ground || scene.terrain ? { state: "look" } : {}) }));
  }
  const near = new Near(scene.parts.filter((part) => part.collide && part.anchored));
  for (const spot of spots) {
    const top = spot.c[1] + halfOf(spot)[1];
    for (const part of near.at(spot.c[0], spot.c[2])) {
      if (part === spot || part.k === "mesh") continue;
      if ([1.5, 3, 4.5].some((up) => holds(part, spot.c[0], top + up, spot.c[2]))) heap.add("blocked-spawn", "", part.thing.path(), (n, first) => ({ say: `${first} stands where players appear (${spot.thing.path()}).` }));
    }
  }
}

function scripts(place, api, heap) {
  const all = place.things.filter((thing) => SCRIPTS.has(thing.cls)).map((thing) => ({ thing, text: String(thing.get("Source") ?? "") }));
  // a script that others name is copied out or switched on by them
  const named = (thing) => all.some((one) => one.thing !== thing && one.text.includes(thing.name) && /:Clone\(|\.(Disabled|Enabled)\b/.test(one.text));
  for (const thing of place.things) {
    if (!SCRIPTS.has(thing.cls)) continue;
    const service = thing.top().cls, path = thing.path(), run = thing.get("RunContext") ?? 0, source = String(thing.get("Source") ?? "");
    if (thing.cls === "ModuleScript") {
      // the kit's own shared modules ask first on which side they are
      const only = CLIENT.has(service) || service === "ReplicatedStorage" ? /GetService\(\s*["'](DataStoreService|MemoryStoreService|MessagingService|ServerStorage|ServerScriptService)["']\s*\)/.exec(source)?.[1] : null;
      if (only && !/:IsServer\(\)/.test(source)) heap.add("public-server-code", only, path, (n, first) => ({ say: `${first}${n > 1 ? ` and ${n - 1} more` : ""} uses ${only}, but lies in ${service}, where players read it.` }));
      continue;
    }
    const off = thing.get("Disabled") === true || thing.get("Enabled") === false;
    if (off || !source.trim()) {
      if (!(off && named(thing))) heap.add("empty-script", "", path, (n, first) => ({ say: `${many(n, "script")} ${n === 1 ? "is" : "are"} empty or switched off (first ${first}).` }));
      continue;
    }
    // things in store rooms are copied out by scripts and may run then
    const stored = ["ReplicatedStorage", "ServerStorage", "Lighting"].includes(service) && inside(thing, (at) => at.parent && !["Folder", "Configuration"].includes(at.cls) && at.parent !== null && !SCRIPTS.has(at.cls));
    const carried = inside(thing, (at) => at.cls === "Tool" || at.cls === "HopperBin" || at.name === "StarterCharacter" || (at.cls === "Model" && at.kids.some((kid) => kid.cls === "Humanoid")));
    if (stored || carried || thing.parent?.name === "StarterCharacterScripts" && thing.cls === "Script" && run === 0) continue;
    if (thing.cls === "LocalScript" && !CLIENT.has(service) && named(thing)) continue;
    const add = (rule, say, todo) => heap.add(rule, say(0, ""), path, (n, first) => ({ say: say(n, first), do: todo }));
    if (thing.cls === "LocalScript") {
      if (!CLIENT.has(service)) add("never-runs", (n, first) => (n ? `${many(n, "LocalScript")} in ${service} never ${n === 1 ? "runs" : "run"} (first ${first}).` : `local ${service}`), "Move it to ReplicatedStorage as a Script with RunContext Client, or to StarterPlayerScripts.");
    } else if (run === 0 && !["ServerScriptService", "Workspace"].includes(service)) {
      add("never-runs", (n, first) => (n ? `${many(n, "server script")} in ${service} never ${n === 1 ? "runs" : "run"} (first ${first}).` : `server ${service}`), "Move it to ServerScriptService.");
    } else if (run === 2 && ["StarterPlayer", "StarterGui", "StarterPack"].includes(service)) {
      add("runs-twice", (n, first) => (n ? `${many(n, "client script")} in ${service} ${n === 1 ? "runs" : "run"} twice (first ${first}).` : `twice ${service}`));
    } else if (run === 1 && ["ServerStorage", "StarterPlayer", "StarterGui"].includes(service)) {
      add("never-runs", (n, first) => (n ? `${many(n, "server script")} in ${service} never ${n === 1 ? "runs" : "run"} (first ${first}).` : `server ${service}`), "Move it to ServerScriptService.");
    } else if (service === "Workspace" && run !== 2) {
      heap.add("script-on-part", "", path, (n, first) => ({ say: `${many(n, "script")} ${n === 1 ? "hangs" : "hang"} on things in the world (first ${first}).` }));
    }
  }
}

const CONTENT = new Set(["Content", "string", "SharedString"]);
export function assetsOf(place) {
  const found = new Map();
  for (const thing of place.things) {
    if (SCRIPTS.has(thing.cls)) continue;
    for (const name of thing.names()) {
      if (!CONTENT.has(thing.type(name)) || name === "Name" || name === "Tags" || name === "AttributesSerialize") continue;
      const value = thing.exact(name);
      if (typeof value !== "string" || value.length > 300) continue;
      const id = /(?:rbxassetid:\/\/|asset\/?\?id=)(\d+)/i.exec(value)?.[1];
      if (!id || id === "0") continue;
      const one = found.get(id) ?? { id, use: `${thing.cls}.${name}`, count: 0, path: thing.path() };
      one.count++;
      found.set(id, one);
    }
  }
  return [...found.values()].sort((a, b) => b.count - a.count);
}

// Numbers of uploads that stand in the scripts: tables of sounds and pictures are the usual place
function assetsInCode(place) {
  const found = new Map();
  for (const thing of place.things) {
    if (!SCRIPTS.has(thing.cls) || /\.(Kit|Libraries|Packages|PlayerModule)(\.|$)/.test(thing.path())) continue;
    for (const [, id] of String(thing.get("Source") ?? "").matchAll(/rbxassetid:\/\/(\d{5,})/g)) if (!found.has(id)) found.set(id, { id, use: `${thing.cls} (text)`, count: 1, path: thing.path() });
  }
  return [...found.values()];
}

function assets(place, heap, credits, out) {
  const things = assetsOf(place), seen = new Set(things.map((one) => one.id)), list = [...things, ...assetsInCode(place).filter((one) => !seen.has(one.id))], known = new Set((credits ?? "").match(/\d{5,}/g) ?? []);
  const open = list.filter((one) => !known.has(one.id) && !/^Sky\.|^Humanoid|BodyColors/.test(one.use));
  if (!open.length) return list;
  const sort = {};
  for (const one of open) (sort[one.use.split(".")[0]] ??= []).push(one);
  const words = Object.entries(sort).sort((a, b) => b[1].length - a[1].length).slice(0, 4).map(([use, of]) => `${of.length} ${use}`).join(", ");
  out.push(finding("asset-uncredited", { say: `The place needs ${many(open.length, "uploaded thing")} that ${open.length === 1 ? "is" : "are"} not named in CREDITS.md (${words}; first ${open[0].id} in ${open[0].path}).`, file: "CREDITS.md", count: open.length, more: open.slice(1, 60).map((one) => ({ path: one.path, id: one.id, use: one.use })) }));
  return list;
}

// Files that lie in no installation of Roblox: the house is there and nobody sees it.
function meshless(place, out) {
  const lost = [];
  for (const thing of place.things) for (const name of thing.names()) { if (!CONTENT.has(thing.type(name)) || SCRIPTS.has(thing.cls)) continue; const value = thing.exact(name); if (typeof value === "string" && /^rbxasset:\/\/rbxkit\//i.test(value)) lost.push({ path: thing.path(), id: value }); }
  if (lost.length) out.push(finding("mesh-nowhere", { say: `${many(lost.length, "thing")} ${lost.length === 1 ? "names" : "name"} a file that no Roblox has (${lost[0].id} in ${lost[0].path}).`, path: lost[0].path, count: lost.length, more: lost.slice(1, 40) }));
}
// Marks with the tag Npc wait for somebody with this Id. The lists of the kit and own people both stand in the scripts of the place.
function nobody(place, scene, out) {
  const texts = place.things.filter((thing) => SCRIPTS.has(thing.cls)).map((thing) => String(thing.get("Source") ?? "")), marks = scene.parts.filter((part) => part.tags?.includes("Npc"));
  if (!marks.length || !texts.some((text) => /GetTagged\(["']Npc["']\)/.test(text))) return;
  const known = (id) => texts.some((text) => text.includes(`"${id}"`) || text.includes(`'${id}'`)), lost = marks.filter((part) => typeof part.attr?.Id !== "string" || !known(part.attr.Id));
  if (lost.length) out.push(finding("npc-nobody", { say: `${many(lost.length, "Npc mark")} ${lost.length === 1 ? "waits" : "wait"} for somebody who does not exist (${[...new Set(lost.map((part) => (part.attr?.Id ? `"${part.attr.Id}"` : "no Id")))].slice(0, 5).join(", ")}).`, path: lost[0].thing.path(), count: lost.length, more: lost.slice(1, 40).map((part) => ({ path: part.thing.path() })) }));
}

export function placeRules({ place, scene, api, limits, credits = "", strict = true }) {
  const heap = new Heap(), out = [];
  if (place.bytes > limits.limits["place.mb"].value * 1024 * 1024) out.push(finding("too-large", { say: `The place has ${(place.bytes / 1048576).toFixed(0)} MB; Roblox takes ${limits.limits["place.mb"].value} MB at most.` }));
  names(place, api, heap, { strict });
  if (place.service("Workspace")) {
    settings(place, api, heap, { strict, parts: scene.parts.length });
    solids(place, scene, api, heap, { strict });
    spawns(place, scene, heap);
    const flicker = planes(scene).filter((hit) => hit.area >= 0.5);
    if (flicker.length) {
      const spots = flicker.map(({ a, b }) => `${a.path} and ${b.path}${at(b)}`), first = flicker[0];
      out.push(finding("same-plane", { say: `${flicker.length === 1 ? "1 pair" : `${flicker.length} pairs`} of parts share a visible face and flicker (largest: ${spots[0]}).`, path: first.a.thing.path(), count: flicker.length, more: spots.slice(1, 40).map((path) => ({ path })) }));
    }
  }
  scripts(place, api, heap);
  const uploads = assets(place, heap, credits, out);
  meshless(place, out);
  nobody(place, scene, out);
  return { findings: [...heap.list(), ...out], uploads };
}
