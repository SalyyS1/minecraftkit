import { mkdirSync, writeFileSync } from "node:fs";
import { basename, dirname, join, relative, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { readJson } from "../lib/core/files.mjs";
import { makePage } from "../lib/look/page.mjs";
import { getScene } from "../lib/look/scene.mjs";
import { readTerrain } from "../lib/look/terrain.mjs";

export default {
  name: "walk",
  summary: "one file to walk through the world in the browser: no Roblox account, no Studio, no network",
  help: `rbx walk                 writes out/walk.html: the place as a small 3D game in the browser, with jumping, coins, checkpoints and a map
rbx walk --open          the same and opens it
rbx walk --mood golden,lantern-night      which kinds of light can be chosen (usually those that fit the style; all for every one, none for no choice)
rbx walk --title "Little Island" --say "One sentence."        words of the first screen
rbx walk some-place.rbxl --out page.html                      any place file, also outside of a project

It is one file without anything else: send it to a friend, put it on a website, open it on a phone.
Scripts of the game do not run in it. It shows the world, not the game: shops, rounds and other players come with rbx play and in Roblox.`,
  async run(args, ctx) {
    const given = ctx.options(args, { flags: ["open", "fresh"], values: ["title", "say", "out"], many: ["mood"] }), file = given.rest[0], own = file ? resolve(ctx.folder, file) : null, project = ctx.hasProject ? ctx.project : null;
    if (given.rest.length > 1) ctx.fail(`rbx walk does not know what to do with "${given.rest[1]}".`, "rbx walk --help shows how it is used.");
    if (own && !/\.rbx[lm]x?$/.test(own)) ctx.fail(`"${file}" is no place file.`, "A place file ends in .rbxl.");
    const place = own ?? ctx.project.place, inside = !own || (project && place === project.place), name = basename(place).replace(/\.\w+$/, ""), out = given.out ? resolve(ctx.folder, given.out) : inside ? project.path("out", "walk.html") : join(dirname(place), `${name}-walk.html`);
    const started = performance.now(), scene = await getScene(ctx, place, inside ? project.path("out", "look", "scene") : join(dirname(place), `look-${name}`, "scene"), { fresh: given.fresh });
    if (!scene.parts.some((p) => p.t < 0.98) && !scene.terrain) ctx.fail(`${name} holds nothing that can be seen.`, "The world is made by world/make.luau: rbx make");
    const all = readJson(join(ctx.kit.root, "data", "moods.json"), { moods: {} }).moods, config = inside ? project.config : {}, words = given.mood ?? [];
    const wrong = words.find((id) => !all[id] && !["all", "none"].includes(id));
    if (wrong) ctx.fail(`There is no mood "${wrong}".`, `Moods: ${Object.keys(all).join(", ")}, all, none.`);
    const fits = Object.keys(all).filter((id) => all[id].styles?.includes(config.style)), ids = words.includes("none") ? [] : words.includes("all") ? Object.keys(all) : words.length ? words : [...new Set([...fits, "toy-day", "golden", "village-morning", "lantern-night"])].filter((id) => all[id]).slice(0, 5);
    const title = given.title ?? config.title ?? (config.name ?? name).replace(/[-_]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
    const page = await makePage(scene, { land: readTerrain(scene.voxels), moods: Object.fromEntries(ids.map((id) => [id, all[id]])), title, say: given.say ?? "", style: config.style ? readJson(join(ctx.kit.root, "styles", config.style, "ui.json"), null) : null });
    mkdirSync(dirname(out), { recursive: true });
    writeFileSync(out, page.html);
    const show = relative(ctx.folder, out) || out, size = (page.bytes / 1e6).toFixed(2), seconds = ((performance.now() - started) / 1000).toFixed(1), { facts } = page;
    ctx.say(`${show} (${size} MB, ${seconds} s): ${facts.parts} parts, ${facts.views} view${facts.views === 1 ? "" : "s"}${facts.coins ? `, ${facts.coins} coins` : ""}${facts.checkpoints ? `, ${facts.checkpoints} checkpoints` : ""}, ${ids.length + 1} kinds of light.`);
    if (page.bytes > 6e6) ctx.say("That is large for a phone. Fewer parts or a smaller terrain make it lighter.");
    ctx.say(given.open ? "It opens in your browser now." : "Open it with a double click, or: rbx walk --open. Walk with W A S D, jump with the space bar, turn by dragging.");
    if (given.open) await open(ctx, out);
    if (inside) await ctx.report("walk", { ok: true, rows: [], page: relative(project.root, out), bytes: page.bytes, facts });
    ctx.answer({ ok: true, page: out, address: pathToFileURL(out).href, bytes: page.bytes, facts, moods: ["now", ...ids] });
    return 0;
  },
};

async function open(ctx, file) {
  const [program, words] = process.platform === "win32" ? ["cmd", ["/c", "start", "", file]] : process.platform === "darwin" ? ["open", [file]] : ["xdg-open", [file]];
  try { const done = await ctx.run(program, words, { timeout: 15_000 }); if (done.code !== 0) throw new Error(done.err); } catch { ctx.say(`No browser could be started from here. Open this file yourself: ${file}`); }
}
