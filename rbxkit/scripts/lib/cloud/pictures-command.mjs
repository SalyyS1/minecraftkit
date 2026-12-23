// rbx ship pictures: plans the shots, makes icon and thumbnails, measures them, lays a sheet for the eyes, and uploads after a yes.
//   release/shots.json            the plan: cameras, people, poses, clothes. Made once, then it belongs to the assistant and the person
//   release/pictures/icon.png     512 x 512            release/pictures/place.png, action, friends, reward     1920 x 1080
//   release/pictures/sheet.jpg    all of them, large, at 150 pixels, and in grey
import { existsSync, mkdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { basename, join, resolve } from "node:path";
import { hash, readJson, writeJson } from "../core/files.mjs";
import { placeState } from "../core/place.mjs";
import { listed, plural } from "../core/words.mjs";
import { jpeg, png, readPng } from "../look/files.mjs";
import { lightOf } from "../look/light.mjs";
import { getScene } from "../look/scene.mjs";
import { readTerrain } from "../look/terrain.mjs";
import { gameOf, KINDS } from "./games.mjs";
import { openCloud } from "./http.mjs";
import { needKey } from "./key.mjs";
import { storeData } from "./page.mjs";
import { alike, cut, grey, judge, small, takeShot } from "./pictures.mjs";
import { openRules } from "./rules.mjs";
import { planShots } from "./shots.mjs";
import { already, ownerOf, SAYS, upload, watch, writeUpload } from "./upload.mjs";
import { hasYes, WAITS, wordFor } from "./yes.mjs";

const FULL = [1920, 1080], ICON = [512, 512], SKETCH = [640, 360];
const folder = (project) => project.path("release", "pictures");
const shotsFile = (project) => project.path("release", "shots.json");
const fileOf = (project, id) => [".png", ".jpg"].map((end) => join(folder(project), id + end)).find((file) => existsSync(file)) ?? null;

export async function pictures(ctx, options) {
  if (options.send) return send(ctx, options);
  if (options.from) return fromFile(ctx, options);
  const { project } = ctx, store = storeData(ctx.kit.root), rules = openRules(ctx.kit.root);
  if (!placeState(project).fits) {
    ctx.say("The place is older than the files. Making it first.");
    const { code, said } = await ctx.command("make");
    if (code !== 0) ctx.fail("The place could not be made.", said.slice(-3).join("\n") || "rbx make");
  }
  const scene = await getScene(ctx, project.place, project.path("out", "ship", "scene"));
  let plan = options.fresh ? null : readJson(shotsFile(project), null);
  if (!plan?.shots?.length) {
    plan = planShots(scene, readTerrain(scene.voxels), { promises: Object.fromEntries(store.pictures.four.map((one) => [one.id, one.promise])), colors: readJson(project.path("world", "ui.json"), {}).colors ?? {} });
    writeJson(shotsFile(project), plan);
    ctx.say(`Planned ${plural(plan.shots.length, "picture")}: release/shots.json holds cameras, people, poses and clothes. Change it as you like.`);
  }
  const known = plan.shots.map((shot) => shot.id), only = options.only ?? known, wrong = only.find((id) => !known.includes(id));
  if (wrong) ctx.fail(`release/shots.json has no picture "${wrong}".`, `There are: ${known.join(", ")}. --fresh plans all of them anew.`);
  mkdirSync(folder(project), { recursive: true });
  const night = lightOf(scene.lighting).day < 0.4, rows = [], made = [];
  for (const shot of plan.shots.filter((one) => only.includes(one.id))) {
    for (const one of shot.stage ? [] : [shot.eye, shot.look]) if (!Array.isArray(one) || one.length !== 3 || one.some((v) => typeof v !== "number")) ctx.fail(`The picture "${shot.id}" has no usable camera.`, 'Write "eye": [x, y, z] and "look": [x, y, z] into release/shots.json, or plan it anew: rbx ship pictures --fresh');
    const [w, h] = shot.stage ? ICON : options.quick ? SKETCH : FULL, started = Date.now();
    const { picture, people, exposure } = await takeShot(scene, shot, { w, h, quality: options.quick ? "quick" : "normal" });
    const file = save(project, shot.id, picture, rules.value("page.picture-mb")), judged = judge(picture, shot, people, { night });
    made.push({ id: shot.id, picture, file });
    ctx.say(`${shot.id}: release/pictures/${basename(file)}, ${w} x ${h}, ${Math.round(statSync(file).size / 1024)} KB, ${((Date.now() - started) / 1000).toFixed(0)} s${exposure ? `, light ${exposure > 0 ? "+" : ""}${exposure}` : ""}`);
    for (const row of judged.rows) { rows.push({ name: `${shot.id}, ${row.name}`, state: row.state, say: row.say, do: row.do }); if (row.state !== "ok") ctx.say(`  look  ${row.name}: ${row.say}. ${row.do}`); }
  }
  const all = known.map((id) => made.find((one) => one.id === id) ?? stored(project, id)).filter(Boolean), wide = all.filter((one) => one.picture.w !== one.picture.h);
  for (const [i, a] of wide.entries()) for (const b of wide.slice(i + 1)) if (alike(a.picture, b.picture) < 0.045) rows.push({ name: `${a.id} and ${b.id}`, state: "look", say: "look nearly the same", do: "Four pictures shall make four promises. Another side or another moment." }), ctx.say(`  look  ${a.id} and ${b.id} look nearly the same. Another side or another moment for one of them.`);
  if (plan.shots.length < 5) ctx.say(`Only ${plural(plan.shots.length - 1, "place for a thumbnail", "places for thumbnails")} found by itself. Add a shot to release/shots.json, or take a picture in Studio: rbx ship pictures --from FILE.png --as action`);
  writeFileSync(join(folder(project), "sheet.jpg"), jpeg(sheet(all), 84));
  ctx.say(`Now look at release/pictures/sheet.jpg yourself. ${options.quick ? "These are sketches; without --quick they come in full size." : ""}`.trim());
  ctx.say("Ask yourself: Would I click on this? Is the promise true? Can I read it at 150 pixels and without colour? Then change the weakest one.");
  ctx.say(`Never in a picture: ${store.pictures.never.list.join("; ")}.`);
  ctx.answer({ ok: true, sketch: Boolean(options.quick), pictures: made.map(({ id, file }) => ({ id, file })), sheet: join(folder(project), "sheet.jpg"), rows, plan: shotsFile(project) });
  return 0;
}

function save(project, id, picture, most) {
  for (const end of [".png", ".jpg"]) rmSync(join(folder(project), id + end), { force: true });
  const whole = png(picture);
  if (whole.length < most * 1048576 * 0.98) { const file = join(folder(project), `${id}.png`); writeFileSync(file, whole); return file; }
  const file = join(folder(project), `${id}.jpg`); writeFileSync(file, jpeg(picture, 92)); return file;
}
const stored = (project, id) => { const file = fileOf(project, id); if (!file?.endsWith(".png")) return null; try { return { id, file, picture: readPng(file) }; } catch { return null; } };

// All pictures in one: large, as tiles, and as grey tiles. Dark paper, because that is what the home page looks like.
function sheet(list) {
  const W = 1296, wide = list.filter((one) => one.picture.w !== one.picture.h), icon = list.find((one) => one.picture.w === one.picture.h), rows = Math.ceil(wide.length / 2), H = rows * 368 + 8 + 470, out = { w: W, h: H, rgb: new Uint8Array(W * H * 3).fill(28) };
  const put = (image, left, top) => { for (let y = 0; y < image.h && y + top < H; y++) out.rgb.set(image.rgb.subarray(y * image.w * 3, (y * image.w + Math.min(image.w, W - left)) * 3), ((y + top) * W + left) * 3); };
  wide.forEach((one, i) => put(small(one.picture, 640, 360), 4 + (i % 2) * 648, 4 + Math.floor(i / 2) * 368));
  const at = rows * 368 + 8;
  if (icon) { put(small(icon.picture, 460, 460), 4, at); const tiny = small(icon.picture, 150, 150); put(tiny, 472, at), put(grey(tiny), 472, at + 158), put(small(icon.picture, 64, 64), 472, at + 316); }
  wide.slice(0, 4).forEach((one, i) => { const tiny = small(one.picture, 160, 90); put(tiny, 636 + (i % 4) * 165, at); put(grey(tiny), 636 + (i % 4) * 165, at + 98); });
  wide.slice(0, 2).forEach((one, i) => put(small(one.picture, 266, 150), 636 + i * 274, at + 200)); // the size of a tile on a phone
  return out;
}

// A picture from Studio or from the camera of the person: cut to the right shape, made smaller, measured.
function fromFile(ctx, options) {
  const { project } = ctx, id = options.as ?? "place", icon = id === "icon", file = resolve(ctx.folder, options.from), [w, h] = icon ? ICON : FULL, rules = openRules(ctx.kit.root);
  if (!/^[a-z][a-z0-9-]*$/.test(id)) ctx.fail(`"${id}" is no name for a picture.`, "Small letters, for example: --as action");
  let image;
  try { image = readPng(file); } catch (error) { ctx.fail(error.code === "ENOENT" ? `There is no file ${options.from}.` : `${basename(file)} cannot be read: ${error.message}.`, "The kit reads PNG files. rbx studio picture NAME makes one when Studio gives a PNG; other files can be saved as PNG with any picture program."); }
  const part = cut(image, w, h), done = part.w > w ? small(part, w, h) : part;
  mkdirSync(folder(project), { recursive: true });
  const made = save(project, id, done, rules.value("page.picture-mb"));
  ctx.say(`${id}: release/pictures/${basename(made)}, ${done.w} x ${done.h}${part.lost > 0.02 ? `. ${Math.round(part.lost * 100)} % at the edges were cut off for the shape` : ""}.`);
  const { rows } = judge(done, { id }, []);
  if (done.w < w) rows.push({ name: "size", state: icon ? "bad" : "look", say: `${done.w} x ${done.h} is smaller than ${w} x ${h}`, do: "Take it again with a larger window." });
  for (const row of rows.filter((one) => one.state !== "ok")) ctx.say(`  look  ${row.name}: ${row.say}. ${row.do}`);
  ctx.answer({ ok: !rows.some((row) => row.state === "bad"), file: made, rows });
  return rows.some((row) => row.state === "bad") ? 1 : 0;
}

async function send(ctx, options) {
  const { project } = ctx, rules = openRules(ctx.kit.root), live = gameOf(project, "live"), plan = readJson(shotsFile(project), { shots: [] });
  const ids = [...new Set([...plan.shots.map((shot) => shot.id), ...["icon", "place", "action", "friends", "reward"]])].filter((id) => fileOf(project, id) && (!options.only || options.only.includes(id))), list = ids.map((id) => ({ id, file: fileOf(project, id) })).map((one) => ({ ...one, data: readFileSync(one.file) }));
  if (list.length === 0) ctx.fail("There are no pictures yet.", "rbx ship pictures");
  for (const one of list) { const image = one.file.endsWith(".png") ? readPng(one.file) : null; if (one.id === "icon" && image && (image.w !== image.h || image.w < 512)) ctx.fail(`The icon has ${image.w} x ${image.h} pixels.`, rules.say("page.icon")); if (one.id !== "icon" && image && image.w < 1920) ctx.fail(`${basename(one.file)} is only a sketch (${image.w} x ${image.h}).`, "rbx ship pictures without --quick makes it in full size."); }
  if (!live) ctx.fail(`This project does not know ${KINDS.live} on Roblox yet.`, "rbx cloud game NUMBER --live. By hand: Creator Hub > the game > Configurations > Places > the start place > Icon, and Thumbnails; the files lie in release/pictures.");
  const cloud = openCloud(ctx, needKey(ctx, ["pictures"])), word = wordFor("pictures", live, ...list.map((one) => one.data)), again = `rbx ship pictures --send${options.only ? ` --only ${options.only.join(",")}` : ""}`;
  if (!hasYes(ctx, { given: options.yes, word, command: again, ask: `"Shall these ${list.length} pictures stand on the page of the game?"`, plan: [`Upload to the account that owns the game ${live.universe}: ${listed(list.map((one) => basename(one.file)))}. It costs nothing.`, rules.say("upload.permanent"), "Roblox looks at every picture before players see it.", "Show the person release/pictures/sheet.jpg first."] })) return WAITS;
  const creator = await ownerOf(cloud, live), title = project.config.title ?? project.config.name, rows = [];
  for (const one of list) {
    const sum = hash(one.data), old = already(project, sum);
    if (old) { Object.assign(one, { asset: old.id, state: old.state }); rows.push(one); continue; }
    const made = await upload(cloud, { data: one.data, file: one.file, kind: "picture", name: `${title} ${one.id}`, text: `Picture for the page of ${title}`, creator, open: true });
    if (made.waiting) ctx.fail(`Roblox is still working on ${basename(one.file)}.`, "Run the same command again in some minutes. What has arrived is not sent twice.");
    Object.assign(one, { asset: made.id, state: made.state });
    writeUpload(project, { id: made.id, file: `release/pictures/${basename(one.file)}`, kind: "picture", name: `${title} ${one.id}`, sum, state: made.state, at: new Date().toISOString() });
    rows.push(one);
  }
  for (const one of rows) if (one.state === "Reviewing") { one.state = await watch(cloud, one.asset, { seconds: 40 }); const old = already(project, hash(one.data)); if (old) writeUpload(project, { ...old, state: one.state }); }
  const good = rows.filter((one) => one.state !== "Rejected"), icon = good.find((one) => one.id === "icon"), wide = good.filter((one) => one.id !== "icon");
  const right = "asset:write", what = `the place ${live.place}`;
  if (icon) await cloud.send("PATCH", `/assets/v1/assets/${live.place}?updateMask=icon`, { form: { request: { assetId: String(live.place), icon: `assets/${icon.asset}` } }, right, what, safe: true });
  if (wide.length) {
    // The whole list is replaced by this call, so what the person put there himself has to be sent along.
    const now = await cloud.get(`/assets/v1/assets/${live.place}?readMask=previews`, { right: "asset:read", what }), ours = new Set(readJson(project.path(".rbxkit", "uploads.json"), { uploads: [] }).uploads.map((one) => `assets/${one.id}`));
    const own = (now.previews ?? []).filter((one) => !ours.has(one.asset)), promise = (id) => plan.shots.find((shot) => shot.id === id)?.alt ?? plan.shots.find((shot) => shot.id === id)?.promise ?? "", previews = [...wide.map((one) => ({ asset: `assets/${one.asset}`, altText: `${title}. ${promise(one.id)}`.trim().slice(0, 200) })), ...own].slice(0, rules.value("page.pictures-most"));
    await cloud.send("PATCH", `/assets/v1/assets/${live.place}?updateMask=previews`, { form: { request: { assetId: String(live.place), previews } }, right, what, safe: true });
  }
  ctx.table(rows.map((one) => [one.id, `assets/${one.asset}`, SAYS[one.state] ?? one.state]));
  const refused = rows.filter((one) => one.state === "Rejected");
  if (refused.length) ctx.say(`Roblox refused ${listed(refused.map((one) => one.id))}. Look for weapons, blood, words and signs of others in it, change the picture, send it again. Do not send the same picture again and again.`);
  if (wide.length) ctx.say(`${icon ? "Icon and pictures stand" : "The pictures stand"} on the page. One step is left to the person: Creator Hub > the game > Configurations > Places > the start place > Thumbnails > tab Home Page: switch ${rules.value("page.pictures-active")} of them to Active.`);
  ctx.answer({ ok: refused.length === 0, pictures: rows.map(({ id, asset, state }) => ({ id, asset, state })) });
  return refused.length ? 1 : 0;
}
