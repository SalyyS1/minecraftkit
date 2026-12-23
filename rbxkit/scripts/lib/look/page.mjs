// Packs a place and the walk page into ONE file that runs from the disk, without network and without a library.
//
//   const page = await makePage(scene, { land, moods, title, say, style })      { html, bytes, facts }
//
// Inside: walk/page.css, all modules of walk/main.mjs joined to one script, and the trimmed scene file and the terrain, both packed with gzip.
import { readFileSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { gzipSync } from "node:zlib";
import { curve, lightOf, skyAt, withMood } from "./light.mjs";
import { toShown } from "./maths.mjs";
import { meshOf, nameOf, smallMesh } from "./meshes.mjs";
import { Plan } from "./views.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));

// Joins modules: every file becomes a function that gives back what it exports. Works for the plain import and export lines of this kit.
export async function joinModules(entry) {
  const done = new Map(), out = [];
  const add = async (file) => {
    if (done.has(file)) return done.get(file);
    const name = `M_${relative(HERE, file).replace(/\W+/g, "_")}`; done.set(file, name);
    let text = readFileSync(file, "utf8").replace(/\r\n/g, "\n"); const heads = [];
    for (const [line, what, from] of text.matchAll(/^import\s+\{([^}]*)\}\s+from\s+"([^"]+)";[^\n]*$/gm)) {
      if (!from.startsWith(".")) throw new Error(`${relative(HERE, file)} imports ${from}: the page can only hold modules of the kit`);
      const other = await add(resolve(dirname(file), from)); heads.push(`const {${what.replace(/\s+as\s+/g, ": ")}} = ${other};`); text = text.replace(line, "");
    }
    const names = file === entry ? [] : Object.keys(await import(pathToFileURL(file).href));
    text = text.replace(/^export\s+\{[^}]*\}(\s+from\s+"[^"]+")?;\s*$/gm, "").replace(/^export\s+(?=(async\s+)?(const|let|function|class)\b)/gm, "").replace(/^\s*\/\/.*$/gm, "").replace(/\n{2,}/g, "\n").trim();
    if (/^(import|export)\b/m.test(text)) throw new Error(`${relative(HERE, file)}: an import or export line has a form that the page cannot join`);
    out.push(file === entry ? `(() => { "use strict";\n${heads.join("\n")}\n${text}\n})();` : `const ${name} = (() => { "use strict";\n${heads.join("\n")}\n${text}\nreturn { ${names.join(", ")} };\n})();`);
    return name;
  };
  await add(entry);
  return out.join("\n");
}

// Only what the page needs. Parts nobody sees and nobody touches stay out; `at` leads from the old place in the list to the new one.
export function trim(scene) {
  const wanted = new Set([...(scene.decal ?? []), ...(scene.text ?? []), ...(scene.lights ?? [])].map((x) => x.part)), at = new Map(), parts = [], shapes = {}, short = (v) => Math.round(v * 1000) / 1000, fine = (v) => Math.round(v * 10000) / 10000;
  scene.parts.forEach((p, i) => {
    if (p.t >= 0.98 && !p.collide && !p.tags?.length && !wanted.has(p.id)) return;
    const q = { id: p.id, k: p.k, s: p.s.map(short), c: p.c.map((v, k) => (k < 3 ? short(v) : fine(v))), rgb: p.rgb, m: p.m, t: p.t, collide: p.collide, sh: p.sh };
    if (p.r) q.r = p.r;
    if (p.surf) q.surf = p.surf;
    if (p.box) q.box = p.box;
    if (p.tags?.length) q.tags = p.tags;
    if (p.mesh) q.mesh = p.mesh;
    if (p.tex) q.tex = p.tex;
    const mesh = p.mesh ? meshOf(scene.meshes, p) : null;
    if (mesh?.hole) { if (!p.collide && !p.tags?.length) return; q.t = 1; } else if (mesh) { shapes[nameOf(p)] ??= smallMesh(mesh); if (mesh.picture) q.rgb = p.over ?? [1, 1, 1]; }
    at.set(i, parts.length); parts.push(q);
  });
  const { lights, emit, beam, text, decal, settings, terrain } = scene;
  return { at, scene: { parts, lights, emit, beam, text, decal, settings, terrain, shapes } };
}

// Everything with a meaning, as the page wants it.
export function marksOf(plan, at) {
  const all = (tag) => plan.things(tag), number = (v, usual) => (v !== undefined && Number.isFinite(Number(v)) ? Number(v) : usual), named = (t, usual) => String(t.attr.Name ?? t.attr.Title ?? t.attr.Id ?? usual);
  const parts = (set) => [...set].map((i) => at.get(i)).filter((i) => i !== undefined);
  const body = (t) => ({ p: t.lo ? t.p : t.c.slice(0, 3), half: t.lo ? t.lo.map((v, k) => (t.hi[k] - v) / 2) : t.size.map((v) => v / 2), ...(t.lo ? {} : { c: t.c }) });
  const centre = (t) => { const b = plan.box(t.parts); return b ? b.lo.map((v, k) => (v + b.hi[k]) / 2) : t.p; };
  const own = (t) => at.get(plan.scene.parts.findIndex((p) => p.path === t.path && p.tags && p.c[0] === t.c[0] && p.c[2] === t.c[2]));
  const place = (t, kind, say) => ({ p: centre(t), kind, name: named(t, t.name), say });
  const places = [...all("Shop").map((t) => place(t, "shop", `${named(t, "Shop")}: in the game this opens the shop.`)), ...all("Npc").map((t) => place(t, "npc", `${named(t, t.name)}: in the game you can talk here.`)), ...all("Door").map((t) => place(t, "door", "A door. In the game it opens."))];
  for (const q of plan.scene.prompt ?? []) if (!places.some((p) => Math.hypot(p.p[0] - q.p[0], p.p[2] - q.p[2]) < 5)) places.push({ p: q.p, kind: "prompt", name: q.object || q.action, say: `${[q.action, q.object].filter(Boolean).join(": ") || "Something to press"} (works in the game).` });
  return {
    coins: all("Coin").map((t) => ({ p: centre(t), middle: centre(t), value: number(t.attr.Value, 1), parts: parts(t.parts) })),
    checkpoints: all("Checkpoint").map((t) => ({ ...body(t), order: t.attr.Order })).sort((a, b) => (a.order ?? 0) - (b.order ?? 0)),
    goals: all("Goal").map(body), kills: all("Kill").map(body), bounces: all("Bounce").map((t) => ({ ...body(t), power: number(t.attr.Power, 90) })),
    conveyors: all("Conveyor").filter((t) => t.c && t.size).map((t) => ({ part: own(t), v: [-t.c[5], -t.c[8], -t.c[11]].map((v) => v * number(t.attr.Speed, 10)) })),
    movers: all("Mover").filter((t) => Array.isArray(t.attr.To) && t.c && t.size).map((t) => ({ part: own(t), p: t.c.slice(0, 3), to: t.attr.To, time: number(t.attr.Time, 3), wait: number(t.attr.Wait, 0.5), parts: [own(t)] })),
    zones: all("Zone").map((t) => ({ ...body(t), name: String(t.attr.Name ?? "") })).filter((z) => z.name), places,
  };
}

// Straight from above, so that a place on the picture is a place in the world.
export function mapView(plan) {
  const { lo, hi } = plan.extent(), wide = hi[0] - lo[0], deep = hi[2] - lo[2], ratio = Math.max(1, Math.min(1.6, wide / Math.max(1, deep))), w = 900, h = Math.round(w / ratio), fov = 30, need = Math.max(deep, wide / ratio, 60) * 1.06, c = [(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2], high = need / 2 / Math.tan((fov * Math.PI) / 360);
  return { w, h, scale: h / need, view: { eye: [c[0], c[1] + high, c[2]], look: c, fov }, labels: plan.labels().filter((l) => l.kind !== "coin" && l.kind !== "step") };
}

// Three colours for the button of a light: sky above, sky at the horizon, ground.
function swatch(settings) {
  const light = lightOf(settings), { sun, dir, outdoor, exposure } = light, around = light["env"], sky = (y) => skyAt(light, 0.4, y, -0.6, [0, 0, 0]), shown = (c) => c.map((v) => toShown(curve(v * exposure))), ground = [0.13, 0.2, 0.07].map((v, k) => v * (outdoor[k] + around[k] + sun[k] * Math.max(0.1, dir[1])));
  return [shown(sky(0.75)), shown(sky(0.09)), shown(ground)];
}
const TITLES = { "toy-day": "Bright day", golden: "Golden hour", "village-morning": "Clear morning", "lantern-night": "Lantern night", "neon-night": "Neon night", "clean-station": "Clean white" };
const letters = (text) => String(text).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

// The colours of a style, but only when words stay readable on them.
function colours(style) {
  const C = style?.colors ?? {}, hex = (c) => (typeof c === "string" && /^#[0-9a-f]{6}$/i.test(c) ? c : null), ink = hex(C.ink), paper = hex(C.card) ?? hex(C.paper), accent = hex(C.gold) ?? hex(C.main);
  const bright = (h) => { const n = parseInt(h.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255].reduce((sum, v, i) => sum + (v / 255) ** 2.2 * [0.2126, 0.7152, 0.0722][i], 0); };
  const list = []; if (ink && paper && (bright(paper) + 0.05) / (bright(ink) + 0.05) > 7) list.push(`--ink: ${ink};`, `--paper: ${paper};`); if (accent && bright(accent) > 0.3) list.push(`--accent: ${accent};`);
  return list.join(" ");
}

export async function makePage(scene, { land = null, moods = {}, title = "A place", say = "", style = null } = {}) {
  const plan = new Plan(scene, land), small = trim(scene), first = plan.first(), marks = plan.marks(), start = plan.start(), base = scene.lighting ?? {};
  const list = [{ id: "now", title: "As it is", say: "The light the place has now", light: base }, ...Object.entries(moods).map(([id, m]) => ({ id, title: TITLES[id] ?? id, say: m.say ?? "", light: withMood(base, m) }))].map((m) => ({ ...m, swatch: swatch(m.light) }));
  const seen = (v) => ({ words: v.words, eye: v.eye, look: v.look, fov: v.fov }), info = { title, views: (marks.length ? marks : [first]).slice(0, 12).map(seen), first: seen(first), start: { p: start.p, dir: start.dir }, moods: list, marks: marksOf(plan, small.at), map: mapView(plan) };
  const pack = (data) => gzipSync(data, { level: 9 }).toString("base64"), place = pack(JSON.stringify({ scene: small.scene, info })), voxels = scene.voxels?.length ? pack(scene.voxels) : "", css = readFileSync(join(HERE, "walk", "page.css"), "utf8"), code = (await joinModules(join(HERE, "walk", "main.mjs"))).replace(/<\/(script)/gi, "<\\/$1"), vars = colours(style);
  const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, user-scalable=no">
<meta name="generator" content="RBXKit walk page">
<meta name="description" content="${letters(say || `Walk through ${title} in the browser.`)}">
<title>${letters(title)}</title>
<style>${css}${vars ? `:root { ${vars} }` : ""}</style>
</head>
<body>
<canvas id="world" tabindex="0" aria-label="${letters(title)}, a place to walk through"></canvas>
<div id="name" class="hidden"><b>${letters(title)}</b><small></small></div>
<nav id="tools" class="hidden" aria-label="Tools"></nav>
<div id="count" class="hidden"></div>
<canvas id="small" class="hidden" width="296" height="296" title="Map (M)"></canvas>
<div id="say" role="status"></div>
<div id="stick" class="hidden"><i></i></div><button id="jump" class="hidden" aria-label="Jump"></button>
<main id="start" class="hidden">
<h1>${letters(title)}</h1>
${say ? `<p>${letters(say)}</p>\n` : ""}<div class="row"><button id="go" disabled>Painting the walls</button><div id="bar"><i></i></div><div id="keys" class="hidden"><span><kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd> walk</span><span><kbd>Space</kbd> jump</span><span>drag to look</span></div></div>
<small id="note">A preview in the browser. In Roblox light and materials look a little different.</small>
</main>
<div id="sorry" class="hidden"></div>
<script type="text/plain" id="place">${place}</script>
<script type="text/plain" id="voxels">${voxels}</script>
<script type="module">
${code}
</script>
</body>
</html>
`;
  return { html, bytes: Buffer.byteLength(html), facts: { parts: small.scene.parts.length, views: info.views.length, coins: info.marks.coins.length, checkpoints: info.marks.checkpoints.length, code: code.length, place: place.length, voxels: voxels.length } };
}
