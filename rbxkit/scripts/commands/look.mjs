import { copyFileSync, existsSync, mkdirSync, readdirSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { basename, dirname, join, relative, resolve } from "node:path";
import { rowText } from "../lib/core/explain.mjs";
import { readJson } from "../lib/core/files.mjs";
import { facts } from "../lib/look/facts.mjs";
import { readPng, savePng } from "../lib/look/files.mjs";
import { withMood } from "../lib/look/light.mjs";
import { PictureMaker } from "../lib/look/picture.mjs";
import { getScene } from "../lib/look/scene.mjs";
import { beforeAfter, contactSheet, nameMap, saveSheet } from "../lib/look/sheet.mjs";
import { Plan } from "../lib/look/views.mjs";

const clean = (text) => text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40);

export default {
  name: "look",
  summary: "pictures of the world without Studio, and what they tell: light, colour, landmark, way, goal",
  help: `rbx look                      what a new player sees first, every View mark of the world, and a map with names
rbx look --only first,map     only these pictures (first, map, view-1, view-2 ...)
rbx look --mood golden,toy-day,lantern-night      the same view in several lights on one sheet; --mood all shows all moods
rbx look --compare            the pictures before beside the pictures now
rbx look --stand 3,22 --at 46,-34      behind a player who stands at x 3, z 22 and looks to x 46, z -34
rbx look --eye 30,20,60 --at 0,5,0     a camera of your own (x,y,z), --fov 70
rbx look --around House       four pictures around a model or a place x,y,z; --far 40 for the distance
rbx look --quick              a sketch in about a second each       --fine  slower and cleaner
rbx look --size 1600x900      larger pictures (usually 960x540)     --out FOLDER
rbx look some-place.rbxl      any place file, also outside of a project

It writes out/look/*.png and out/look/sheet.jpg: all pictures on one sheet, small enough to be read by an assistant.
Look at the sheet first. The sentences below the pictures count what can be counted; whether it is beautiful only eyes can say.
The light is close to Roblox, not the same: the last look belongs into Studio or the real game.`,
  async run(args, ctx) {
    const given = ctx.options(args, { flags: ["quick", "fine", "compare", "fresh"], values: ["eye", "at", "stand", "around", "far", "fov", "size", "out", "threads"], many: ["mood", "only"] });
    const file = given.rest[0], own = file ? resolve(ctx.folder, file) : null, project = ctx.hasProject ? ctx.project : null;
    if (given.rest.length > 1) ctx.fail(`rbx look does not know what to do with "${given.rest[1]}".`, "rbx look --help shows how it is used.");
    if (own && !/\.rbx[lm]x?$/.test(own)) ctx.fail(`"${file}" is no place file.`, "A place file ends in .rbxl. Pictures of single views: rbx look --only first,map");
    const place = own ?? ctx.project.place, name = basename(place).replace(/\.\w+$/, ""), inside = !own || (project && place === project.place), out = given.out ? resolve(ctx.folder, given.out) : inside ? project.path("out", "look") : join(dirname(place), `look-${name}`);
    const numbers = (text, count, what) => { const list = String(text).split(",").map(Number); if (!count.includes(list.length) || list.some((v) => !Number.isFinite(v))) ctx.fail(`--${what} needs ${count.join(" or ")} numbers with commas.`, `For example: --${what} ${count[0] === 2 ? "3,22" : "30,20,60"}`); return list; };
    const [w, h] = (given.size ?? "960x540").split("x").map(Number);
    if (!(w >= 64 && w <= 4096 && h >= 64 && h <= 4096)) ctx.fail("--size needs width x height in pixels.", "For example: --size 1280x720");

    const started = performance.now(), scene = await getScene(ctx, place, join(out, "scene"), { fresh: given.fresh });
    if (inside) await staleNote(ctx);
    if (!scene.parts.some((p) => p.t < 0.98) && !scene.terrain) ctx.fail(`${name} holds nothing that can be seen.`, "The world is made by world/make.luau: rbx make");
    const maker = await PictureMaker.open(scene, { quality: given.quick ? "quick" : given.fine ? "fine" : "normal", ...(given.threads ? { threads: Number(given.threads) } : {}) });
    try {
      const plan = new Plan(scene, maker.land), views = chosen(ctx, given, plan, numbers, w, h);
      if (given.mood) return await moods(ctx, { given, scene, maker, views, out, w, h, project: inside ? project : null, started, plan });
      const before = join(out, "before"), old = new Set();
      mkdirSync(out, { recursive: true });
      if (views.some((v) => existsSync(join(out, `${v.id}.png`)))) { // yesterday's pictures stay for --compare
        rmSync(before, { recursive: true, force: true }); mkdirSync(before);
        for (const f of readdirSync(out)) if (f.endsWith(".png")) (views.some((v) => `${v.id}.png` === f) ? renameSync : copyFileSync)(join(out, f), join(before, f));
      }
      if (existsSync(before)) for (const f of readdirSync(before)) old.add(f);
      const entries = [], rows = [], tell = [];
      for (const view of views) {
        const picture = await maker.take(view, { w, h }), found = facts(scene, picture, { plan, id: view.id });
        if (view.labels) nameMap(picture, view.labels);
        savePng(join(out, `${view.id}.png`), picture);
        entries.push({ picture: { w, h, rgb: picture.rgb }, title: view.id, words: view.words, view, found, ms: picture.ms });
      }
      const sheet = contactSheet(entries), bytes = saveSheet(join(out, "sheet.jpg"), sheet), show = (p) => relative(ctx.folder, p) || p;
      ctx.say(`${entries.length} picture${entries.length === 1 ? "" : "s"} in ${((performance.now() - started) / 1000).toFixed(1)} s. Look at this one first: ${show(join(out, "sheet.jpg"))} (${sheet.w} x ${sheet.h}, ${Math.round(bytes / 1000)} KB)`);
      for (const { view, found } of entries) {
        ctx.say(""); ctx.say(`${view.id}  ${view.words}  ${show(join(out, `${view.id}.png`))}`);
        for (const line of found.say) ctx.say(`  ${line}`);
        for (const row of found.rows) { if (row.state !== "ok") { ctx.say(`  ${row.state === "bad" ? "bad " : "look"}  ${row.say}${row.do ? ` ${row.do}` : ""}`); } tell.push({ ...row, view: view.id }); }
        if (view.blocked) ctx.say("  look  Something stands close behind the player: the camera of the game will come nearer there too.");
      }
      const notes = general(scene, plan, maker, views, tell);
      if (notes.length) { ctx.say(""); for (const row of notes) { ctx.say(rowText(row)); tell.push(row); } }
      const compared = given.compare ? compare(ctx, { entries, before, old, out, show }) : null;
      writeFileSync(join(out, "facts.json"), JSON.stringify(entries.map(({ view, found }) => ({ id: view.id, words: view.words, eye: view.eye, look: view.look, fov: view.fov, numbers: found.numbers, rows: found.rows })), null, 1) + "\n");
      for (const row of tell) rows.push(row);
      const answer = { ok: true, sheet: join(out, "sheet.jpg"), pictures: entries.map(({ view, found }) => ({ id: view.id, words: view.words, file: join(out, `${view.id}.png`), numbers: found.numbers })), rows, ...(compared ? { compared } : {}) };
      if (inside) await ctx.report("look", { ok: true, rows, sheet: relative(project.root, answer.sheet), pictures: answer.pictures.map((p) => ({ id: p.id, words: p.words, file: relative(project.root, p.file) })) });
      ctx.answer(answer);
      return 0;
    } finally { await maker.close(); }
  },
};

async function staleNote(ctx) {
  try {
    const { placeState } = await import("../lib/core/place.mjs"), state = placeState(ctx.project);
    if (state.exists && state.made && !state.fits) ctx.say("Note: files were changed after the last rbx make. These pictures show the place as it was made then.");
  } catch { /* no state is known yet */ }
}

function chosen(ctx, given, plan, numbers, w, h) {
  const fov = given.fov ? Number(given.fov) : undefined, flat = (x, z) => plan.ground(x, z) ?? plan.start().p[1];
  if (given.eye) {
    const eye = numbers(given.eye, [3], "eye"), at = given.at ? numbers(given.at, [3], "at") : [0, eye[1] - 4, 0];
    return [{ id: "eye", words: `From ${eye.join(", ")} to ${at.join(", ")}`, eye, look: at, fov: fov ?? 70 }];
  }
  if (given.stand) {
    const [x, z] = numbers(given.stand, [2], "stand"), mark = plan.landmark(), at = given.at ? numbers(given.at, [2, 3], "at") : mark ? [(mark.lo[0] + mark.hi[0]) / 2, (mark.lo[2] + mark.hi[2]) / 2] : [0, 0], dx = at[0] - x, dz = at.at(-1) - z, l = Math.hypot(dx, dz) || 1;
    return [{ id: "stand", words: `Behind a player at ${x}, ${z}`, ...plan.behind([x, flat(x, z), z], [dx / l, 0, dz / l]) }];
  }
  if (given.around) {
    let at = null, far = given.far ? Number(given.far) : 0;
    if (/^-?[\d.]+,/.test(given.around)) { const list = numbers(given.around, [2, 3], "around"); at = list.length === 3 ? list : [list[0], flat(list[0], list[1]) + 3, list[1]]; }
    else {
      const word = given.around.toLowerCase(), found = [...plan.groupOf.values()].filter((g) => g.lo && g.n.toLowerCase().includes(word)).sort((a, b) => a.n.length - b.n.length)[0] ?? (() => { const i = plan.scene.parts.findIndex((p) => p.n.toLowerCase().includes(word) && p.t < 0.98); return i < 0 ? null : plan.box(new Set([i])); })();
      if (!found) ctx.fail(`Nothing in this place is called "${given.around}".`, `Models here: ${[...new Set([...plan.groupOf.values()].filter((g) => g.lo).map((g) => g.n))].slice(0, 20).join(", ")}`);
      at = [0, 1, 2].map((k) => (found.lo[k] + found.hi[k]) / 2); far ||= Math.max(10, Math.hypot(found.hi[0] - found.lo[0], found.hi[1] - found.lo[1], found.hi[2] - found.lo[2]) * 1.15);
    }
    return plan.around(at, far || 40);
  }
  const all = [plan.first(), ...plan.marks(), plan.map(w, h)];
  if (fov) for (const v of all) if (!v.top) v.fov = fov;
  if (!given.only) return given.mood ? [all[0]] : all;
  const list = given.only.flatMap((word) => { const found = all.filter((v) => v.id === word || v.id === `view-${word}` || (word.length > 3 && v.words.toLowerCase().includes(word.toLowerCase()))); if (!found.length) ctx.fail(`There is no picture "${word}".`, `Pictures of this place: ${all.map((v) => v.id).join(", ")}`); return found; });
  return [...new Set(list)];
}

// What concerns the place and not one picture.
function general(scene, plan, maker, views, told) {
  const out = [], add = (name, say, todo) => out.push({ name, state: "look", say, do: todo });
  if (!plan.start().sure) add("no-spawn", "There is no spawn: players will drop into the middle of the world.", "w:spawn{ x = 0, z = 100, face = { 0, 0 } } in world/make.luau.");
  if (!plan.marks().length && views.length > 1) add("no-views", "The world has no View marks, so there are only the first view and the map.", 'Add three to six: w:eyes(1, "What a new player sees first", x, z, { goalX, goalZ }) or w:view(...).');
  const shapes = scene.shapes ?? {};
  if (maker.unknown && !shapes.offline && !shapes.closed) add("unknown-meshes", `${maker.unknown} part${maker.unknown === 1 ? " is a mesh" : "s are meshes"} without a file of ${maker.unknown === 1 ? "its" : "their"} shape here; the pictures show a box in ${maker.unknown === 1 ? "its" : "their"} place.`, "In Studio they look as they should. Shapes of your own files lie in gen/meshes, see references/free-assets.md.");
  if (shapes.offline) add("shapes-not-loaded", "The shapes of the trees, stones and people could not be loaded from Roblox: the pictures show boxes in their place.", "Look again with a connection to the internet; what has come once is kept in ~/.rbxkit/shapes.");
  else if (shapes.closed) add("shapes-closed", `${shapes.closed} shape${shapes.closed === 1 ? "" : "s"} of this place answer${shapes.closed === 1 ? "s" : ""} only to an account of Roblox: the pictures show a box in ${shapes.closed === 1 ? "its" : "their"} place.`, "Look at them in Studio, or take a mesh that everybody may use: references/free-assets.md.");
  void told;
  return out;
}

function compare(ctx, { entries, before, old, out, show }) {
  const pairs = entries.filter(({ view }) => old.has(`${view.id}.png`)), result = [];
  if (!pairs.length) { ctx.say(""); ctx.say("There are no earlier pictures to compare with. The ones from now are kept: change something, then rbx look --compare."); return result; }
  const sides = [];
  for (const { view, picture } of pairs) {
    const both = beforeAfter(readPng(join(before, `${view.id}.png`)), picture);
    sides.push({ picture: both, title: view.id, words: "before | now" }); result.push({ id: view.id, changed: both.changed, mean: both.mean });
  }
  const file = join(out, "compare.jpg"), sheet = contactSheet(sides), bytes = saveSheet(file, sheet);
  ctx.say(""); ctx.say(`Before and now: ${show(file)} (${sheet.w} x ${sheet.h}, ${Math.round(bytes / 1000)} KB)`);
  for (const r of result) ctx.say(`  ${r.id}: ${r.changed < 0.002 ? "nothing has changed" : `${Math.max(1, Math.round(r.changed * 100))} % of the picture is different`}`);
  return result;
}

async function moods(ctx, { given, scene, maker, views, out, w, h, project, started, plan }) {
  const all = readJson(join(ctx.kit.root, "data", "moods.json")).moods, ids = given.mood.includes("all") ? Object.keys(all) : given.mood, wrong = ids.find((id) => !all[id] && id !== "now");
  if (wrong) ctx.fail(`There is no mood "${wrong}".`, `Moods: ${Object.keys(all).join(", ")}, or "now" for the light of the place.`);
  mkdirSync(out, { recursive: true });
  const entries = [], list = [...(ids.includes("now") || ids.length > 5 ? [] : ["now"]), ...ids], base = scene.lighting;
  for (const id of list) {
    maker.setMood(id === "now" ? base : withMood(base, all[id]));
    scene.lighting = maker.lighting;
    for (const view of views) {
      const picture = await maker.take(view, { w, h }), found = facts(scene, picture, { plan, id: view.id }), file = join(out, `mood-${clean(id)}${views.length > 1 ? `-${view.id}` : ""}.png`);
      if (view.labels) nameMap(picture, view.labels);
      savePng(file, picture);
      entries.push({ picture: { w, h, rgb: picture.rgb }, title: id === "now" ? "now" : id, words: id === "now" ? "the light of the place" : all[id].say, id, file, numbers: found.numbers, view: view.id });
    }
  }
  scene.lighting = base;
  const file = join(out, "moods.jpg"), sheet = contactSheet(entries), bytes = saveSheet(file, sheet), show = (p) => relative(ctx.folder, p) || p;
  ctx.say(`${entries.length} pictures in ${((performance.now() - started) / 1000).toFixed(1)} s, all on ${show(file)} (${sheet.w} x ${sheet.h}, ${Math.round(bytes / 1000)} KB)`);
  ctx.table([["mood", "dark 5 %", "middle", "bright 5 %", "colour", "what it is"], ...entries.map((e) => [e.title, e.numbers.low.toFixed(2), e.numbers.median.toFixed(2), e.numbers.high.toFixed(2), e.numbers.strength.toFixed(2), e.words])]);
  ctx.say(`To take one: w:mood("${ids.find((id) => id !== "now") ?? "golden"}") in world/make.luau, then rbx make.`);
  const answer = { ok: true, sheet: file, moods: entries.map(({ id, file: one, numbers, view }) => ({ id, view, file: one, numbers })) };
  if (project) await ctx.report("moods", { ok: true, rows: [], sheet: relative(project.root, file) });
  ctx.answer(answer);
  return 0;
}
