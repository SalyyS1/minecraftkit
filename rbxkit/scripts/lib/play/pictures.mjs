// Pictures of the running game at the moments that matter: the first view, the first window or purchase, the place where a player is lost.
// Where r-object is installed and has room, the visit is played once more by the recorder of the test engine (the same visit, second by
// second) and r-object draws the moments. Everywhere else stills.mjs does it with the renderer of the kit.
//	const { pictures, rows } = await takePictures(ctx, engine, stories, { count: 3 })
// RBXKIT_HEAVY may name a program that gets the heavy commands, for machines that many share.
import { existsSync, readFileSync, renameSync, rmSync } from "node:fs";
import { join } from "node:path";
import { freeMemory } from "../core/system.mjs";
import { engineVars, runJobs } from "./engine.mjs";
import { takeStills } from "./stills.mjs";

const clean = (text) => text.replace(/[^a-z0-9]+/gi, "-").replace(/^-|-$/g, "").toLowerCase().slice(0, 40);

// Which moments? Never two within four seconds, in the order of the visit.
export function moments(story, count) {
  const list = [{ at: 0.9, words: "The first thing a new player sees." }];
  const window = story.windows[0], lost = story.lost.find((one) => one.for >= 6), gap = story.gaps.find((one) => one.for >= 30);
  if (window) list.push({ at: window.at + 0.9, words: `Second ${Math.round(window.at)}: the window "${window.title}".` });
  if (lost) list.push({ at: lost.at + 1, words: `Second ${Math.round(lost.at)}: here he does not know what to do.` });
  else if (gap) list.push({ at: gap.from + gap.for / 2, words: `Second ${Math.round(gap.from + gap.for / 2)}: in the middle of ${gap.for} seconds without anything new.` });
  if (story.purchase) list.push({ at: story.purchase.at + 0.5, words: `Second ${Math.round(story.purchase.at)}: the first purchase, ${story.purchase.words}.` });
  if (story.reward) list.push({ at: Math.max(0.3, story.reward.at - 0.4), words: `Second ${Math.round(story.reward.at)}: the first reward, ${story.reward.words}.` });
  for (const second of [60, 180, 20, 100]) if (story.until > second + 2) list.push({ at: second, words: `After ${second} seconds.` });
  const chosen = [];
  for (const one of list) if (chosen.length < count && one.at < story.until && chosen.every((other) => Math.abs(other.at - one.at) >= 4)) chosen.push(one);
  return chosen.sort((a, b) => a.at - b.at);
}

export async function recordVisit(ctx, engine, args, seconds) {
  const folder = ctx.project.path("out", "play", "record");
  rmSync(folder, { recursive: true, force: true });
  const at = args.indexOf("--seconds"), own = [...args];
  own[at + 1] = String(seconds);
  const [result] = await runJobs(ctx, engine, [{ id: "record", args: [...own, "--out", folder], record: true }], { limit: 60 });
  return existsSync(join(folder, "playback.json")) ? { folder } : { broken: result.broken ?? "nothing was recorded" };
}

export function cameraAt(folder, time) {
  const list = JSON.parse(readFileSync(join(folder, "camera.json"), "utf8"));
  let best = list[0];
  for (const one of list) if (one.at <= time + 0.001) best = one;
  return { mode: "cFrame", cFrame: best.cframe, fov: best.fov };
}

export async function drawMoment(ctx, folder, { time, name, size = "960x540@1" }) {
  const tool = ctx.tools.find("r-object"), screens = ctx.tools.find("r-interface"), out = ctx.project.path("out", "play", `${name}.tmp`);
  const args = ["render", join(folder, "scene.rbxm"), "--playback", join(folder, "playback.json"), "--time", String(time), "--camera", JSON.stringify(cameraAt(folder, time)), "--size", size, "--msaa", "1", "--offline", "--no-service", "--out", out];
  const heavy = process.env.RBXKIT_HEAVY, vars = { ...engineVars(ctx), ...(screens ? { R_OBJECT_R_INTERFACE: screens } : {}) };
  const result = await ctx.run(heavy || tool, heavy ? [tool, ...args] : args, { cwd: ctx.project.root, vars, timeout: heavy ? 400_000 : 90_000 });
  const made = ["render.png", "camera1.png"].map((file) => join(out, file)).find((file) => existsSync(file)), file = `${name}.png`;
  if (made) renameSync(made, ctx.project.path("out", "play", file));
  rmSync(out, { recursive: true, force: true });
  return made ? { file, seconds: result.seconds } : { broken: result.late ? "drawing took too long" : (result.err || result.out).trim().split("\n").at(-1)?.slice(0, 200) || `code ${result.code}` };
}

// Which way? r-object draws bodies, clothes and letters like Roblox, but wants about 1000 MB; without it the renderer of rbx look does it.
export async function takePictures(ctx, engine, stories, { count = 3, own = process.env.RBXKIT_PICTURES === "own" } = {}) {
  const group = "pictures", row = (state, say, todo) => ({ group, name: "pictures", state, say, ...(todo ? { do: todo } : {}) });
  const story = stories.find((one) => !one.broken && !one.phone && one.reward) ?? stories.find((one) => !one.broken && one.reward) ?? stories.find((one) => !one.broken);
  if (!story) return { pictures: [], rows: [] };
  const chosen = moments(story, count).map((one, i) => ({ ...one, name: `${i + 1}-${clean(one.words)}` })), tool = ctx.tools.find("r-object"), room = (await freeMemory()) / 2 ** 20 > 1400 || process.env.RBXKIT_HEAVY;
  let made = { pictures: [], broken: "" };
  if (tool && room && !own) made = await byObject(ctx, engine, story, chosen);
  if (made.pictures.length === 0) made = await takeStills(ctx, engine, story.args, chosen).catch((error) => ({ pictures: [], broken: error.message }));
  const rows = made.pictures.length ? [row("ok", `${made.pictures.length} pictures of the running game: look at them. ${made.pictures.map((one) => `out/play/${one.file}`).join(", ")}`)] : [row("skipped", `No pictures: ${made.broken}.`)];
  return { pictures: made.pictures, rows };
}

async function byObject(ctx, engine, story, chosen) {
  const last = story.t0 + Math.max(...chosen.map((one) => one.at)) + 0.6, film = await recordVisit(ctx, engine, story.args, Math.ceil(last));
  if (film.broken) return { pictures: [], broken: film.broken };
  const pictures = [], troubles = [];
  for (const one of chosen) {
    const drawn = await drawMoment(ctx, film.folder, { time: Math.round((story.t0 + one.at) * 60) / 60, name: one.name, size: story.phone ? "844x390@1" : "960x540@1" });
    if (drawn.file) pictures.push({ file: drawn.file, words: one.words, at: one.at });
    else troubles.push(drawn.broken);
  }
  rmSync(film.folder, { recursive: true, force: true });
  return { pictures, broken: troubles[0] ?? "" };
}
