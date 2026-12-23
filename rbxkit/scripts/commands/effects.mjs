import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { availableParallelism, cpus } from "node:os";
import { join, relative } from "node:path";
import { Worker } from "node:worker_threads";
import { openPath } from "../lib/cloud/open.mjs";
import { nearest, plural } from "../lib/core/words.mjs";
import { drawCalls } from "../lib/fx/scene.mjs";
import { ready } from "../lib/fx/list.mjs";

const GROUPS = { fight: "Fights and magic", reward: "Rewards and rounds", move: "Moving", work: "Work and nature", place: "Places and weather" };

// Checks many effects on all cores; the order of the answers is the order of the table.
export function checkAll(kit, ids, pictures = true) {
  const list = [...ids], found = new Map(), crew = Math.max(1, Math.min(6, Math.floor((availableParallelism?.() ?? cpus().length) / 2), list.length));
  return new Promise((done, broken) => {
    let open = crew;
    for (let i = 0; i < crew; i++) {
      const worker = new Worker(new URL("../lib/fx/check-worker.mjs", import.meta.url), { workerData: { kit, pictures } });
      const next = () => worker.postMessage(list.shift() ?? null);
      worker.on("message", (result) => { found.set(result.id, result); next(); });
      worker.on("error", broken);
      worker.on("exit", () => { if (--open === 0) done(ids.map((id) => found.get(id)).filter(Boolean)); });
      next();
    }
  });
}

export default {
  name: "effects",
  summary: "looks at effects, motions and pets without Roblox: a sheet of pictures, a page in the browser, a check",
  help: `rbx effects                       all effects by use, one sentence each
rbx effects coin buy              draws six moments of each by day and by night: out/effects/coin.png; look at the picture
rbx effects coin --color #3EC6FF --radius 4     the same with another colour and reach
rbx effects --page                one page in the browser with all effects, sounds, motions and pets, moving
rbx effects --check               measures every effect: draw calls, particles, glare, flashes. With names only those
rbx effects --own FILE.json ...   the same for effects of this game, written like data/effects.json
The sheet shows the upper row as the player sees it, the lower row from close by. In code: Effects.play("coin", position).
What to take when: references/effects.md.`,
  async run(args, ctx) {
    const o = ctx.options(args, { flags: ["page", "check", "fast", "write", "open", "light"], values: ["color", "radius", "own", "out"] }), kit = ctx.kit.root;
    const table = JSON.parse(readFileSync(join(kit, "data", "effects.json"), "utf8")), home = ctx.hasProject ? ctx.project.root : ctx.folder, out = join(home, o.out ?? "out", o.out ? "" : "effects");
    let effects = table.effects;
    if (o.own) {
      if (!existsSync(o.own)) ctx.fail(`There is no file ${o.own}.`, "Write effects like those in data/effects.json of the kit: { \"effects\": [ ... ] }");
      let own;
      try { own = JSON.parse(readFileSync(o.own, "utf8")); } catch (error) { ctx.fail(`${o.own} is no valid JSON: ${error.message}`, "Look for a missing comma or bracket."); }
      effects = own.effects ?? own;
    }
    if (o.write) { // for whoever changes the kit
      const { writeModules } = await import("../lib/fx/to-luau.mjs"), made = writeModules(kit);
      ctx.say(made.length ? `Written into core/ReplicatedStorage/Kit/Client/Lists: ${made.join(", ")}.` : "The lists are up to date.");
      ctx.answer({ ok: true, written: made });
      return 0;
    }
    const wanted = o.rest.map((id) => id.toLowerCase());
    for (const id of wanted) if (!effects.some((e) => e.id === id)) { const near = nearest(id, effects.map((e) => e.id)), some = effects.filter((e) => `${e.use} ${e.name}`.toLowerCase().includes(id)).map((e) => e.id); ctx.fail(`There is no effect "${id}".`, some.length ? `These fit the word: ${some.join(", ")}.` : near ? `Did you mean ${near}?` : "rbx effects lists all of them."); }

    if (o.page) {
      const { writePage } = await import("../lib/fx/page.mjs");
      const costs = Object.fromEntries(table.effects.map((e) => [e.id, { calls: drawCalls(e), light: drawCalls(e, true), particles: things(e) }]));
      const file = writePage(kit, join(home, "out", "effects.html"), { start: `effects/${wanted[0] ?? "explosion"}`, costs });
      const opened = o.open && openPath(ctx, file);
      ctx.say(`${relative(ctx.folder, file) || file} is ready: ${table.effects.length} effects, sounds, motions and pets.${opened ? " It opens in the browser." : " Open it with a double click."}`);
      ctx.answer({ ok: true, page: file });
      return 0;
    }
    if (o.check) {
      const started = Date.now(), ids = wanted.length ? wanted : effects.map((e) => e.id);
      let results;
      if (o.own) { const { checkEffect } = await import("../lib/fx/check.mjs"); results = effects.filter((e) => ids.includes(e.id)).map((e) => checkEffect(e, table.limits, { pictures: !o.fast })); }
      else results = await checkAll(kit, ids, !o.fast);
      const bad = results.filter((r) => r.bad.length);
      for (const r of bad) { ctx.say(`${r.id}:`); for (const line of r.bad) ctx.say(`  ${line}`); }
      ctx.say(bad.length ? `${plural(bad.length, "effect")} of ${results.length} ${bad.length === 1 ? "needs" : "need"} work.` : `${plural(results.length, "effect")} checked in ${Math.round((Date.now() - started) / 1000)} s, all inside the limits (at most ${table.limits.calls} draw calls and ${table.limits.particles} particles each).`);
      ctx.answer({ ok: bad.length === 0, results });
      return bad.length ? 1 : 0;
    }
    if (wanted.length) {
      const { sheet, stack } = await import("../lib/fx/sheet.mjs"), change = {}, files = [];
      if (o.color) { if (!/^#[0-9a-f]{6}$/i.test(o.color)) ctx.fail(`"${o.color}" is no colour.`, "Write it like #3EC6FF."); change.color = o.color; }
      if (o.radius) change.radius = Number(o.radius) || ctx.fail(`"${o.radius}" is no number.`, "The reach in studs: --radius 6");
      mkdirSync(out, { recursive: true });
      for (const id of wanted) {
        const effect = effects.find((e) => e.id === id), file = join(out, `${id}.png`), one = ready(effect, change);
        writeFileSync(file, stack([sheet(effect, { day: true, change, light: o.light }), sheet(effect, { day: false, change, light: o.light })]).save());
        files.push(file);
        ctx.say(`${effect.name}: ${effect.use}`);
        ctx.say(`  ${relative(ctx.folder, file)}   ${drawCalls(one)} draw calls (${drawCalls(one, true)} on weak phones), ${effect.holds ? "goes on until stopped" : `${Math.round(one.time * 10) / 10} s`}, sound: ${effect.sound ?? "none"}`);
        ctx.say(`  Effects.play("${id}", ${effect.where === "point" || effect.kind !== "status" ? "position" : "character"}${effect.travel ? ", { to = enemy }" : change.radius ? `, { radius = ${change.radius} }` : ""})`);
      }
      ctx.say("Look at the pictures before you say how it looks.");
      ctx.answer({ ok: true, files });
      return 0;
    }
    for (const [id, title] of Object.entries(GROUPS)) {
      const some = effects.filter((e) => (e.group ?? "place") === id);
      if (some.length) { ctx.say(`${title}:`); ctx.table(some.map((e) => [e.id, e.use])); }
    }
    ctx.say(`${effects.length} effects. See one: rbx effects NAME. See all, moving: rbx effects --page --open`);
    ctx.answer({ ok: true, effects: effects.map(({ id, name, use, group, kind, sound }) => ({ id, name, use, group, kind, sound })) });
    return 0;
  },
};

// How many particles and pieces live at the same time at most, from the numbers alone.
function things(effect) {
  let most = 0;
  const spans = effect.layers.flatMap((x) => { const life = [x.Lifetime ?? 0].flat().at(-1), at = [typeof x.At === "number" ? x.At : 0].concat(Array.isArray(x.At) ? x.At : []); return x.Emit ? at.map((t) => [t, t + life, x.Emit]) : x.Rate ? [[0, 99, Math.ceil(x.Rate * Math.min(life, x.Duration ?? life))]] : x.Count ? [[0, life, x.Count]] : [[0, life || 99, 1]]; });
  for (const [t] of spans) most = Math.max(most, spans.reduce((sum, [a, b, n]) => sum + (a <= t && t < b ? n : 0), 0));
  return most;
}
