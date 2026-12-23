import { basename, relative, resolve } from "node:path";
import { hash } from "../lib/core/files.mjs";
import { ago, listed, plural } from "../lib/core/words.mjs";
import { gameOf } from "../lib/cloud/games.mjs";
import { openCloud } from "../lib/cloud/http.mjs";
import { findKey, needKey } from "../lib/cloud/key.mjs";
import { openRules } from "../lib/cloud/rules.mjs";
import { already, intoList, ownerOf, readUpload, SAYS, stateOfAsset, upload, uploads, UPLOADS, watch, writeUpload } from "../lib/cloud/upload.mjs";
import { hasYes, WAITS, wordFor } from "../lib/cloud/yes.mjs";

const short = (ctx, file) => { const path = relative(ctx.project.root, file).replaceAll("\\", "/"); return path.startsWith("..") ? file : path; };
const named = (file) => basename(file).replace(/\.[^.]+$/, "").replace(/[-_]+/g, " ").trim();

async function overview(ctx) {
  const list = uploads(ctx.project), found = findKey(ctx), waiting = list.filter((one) => one.state === "Reviewing");
  if (list.length === 0) { ctx.say("Nothing was uploaded from this project."); ctx.say("Own pictures, sounds and models: rbx assets upload FILE. Free things of others: rbx find"); ctx.answer({ ok: true, uploads: [] }); return 0; }
  if (found && waiting.length) { const cloud = openCloud(ctx, found); for (const one of waiting.slice(0, 30)) { const now = await stateOfAsset(cloud, one.id); one.state = now.state; writeUpload(ctx.project, one); } }
  ctx.table(list.map((one) => [one.kind, `rbxassetid://${one.id}`, one.name, `${SAYS[one.state] ?? one.state}, ${ago(one.at)}`]));
  const refused = list.filter((one) => one.state === "Rejected");
  if (refused.length) ctx.say(`Refused: ${listed(refused.map((one) => `"${one.name}"`))}. Take it out of the game and do not send the same file again: repeated refusals count against the account.`);
  if (!found && waiting.length) ctx.say("Without a key the kit cannot ask how far the moderation is.");
  ctx.answer({ ok: refused.length === 0, uploads: list });
  return refused.length ? 1 : 0;
}

async function send(ctx, files, options) {
  const { project } = ctx, rules = openRules(ctx.kit.root), list = [];
  if (!files.length) ctx.fail("Which file? For example: rbx assets upload assets/door.ogg", "Pictures: png, jpg. Sounds: mp3, ogg, wav, flac. Models: fbx, glb, rbxm.");
  if (options.kind && !UPLOADS[options.kind]) ctx.fail(`There is no kind "${options.kind}".`, `Known: ${Object.keys(UPLOADS).join(", ")}.`);
  if (options.author && !options.licence) ctx.fail("A thing of somebody else needs its licence.", "For example: --author Kenney --licence cc0 --from https://kenney.nl/assets");
  if (options.name && files.length > 1) ctx.fail("--name fits only one file.", "Without it the names of the files are taken.");
  for (const word of files) {
    const file = resolve(ctx.folder, word), one = readUpload(file, rules, options.kind ?? null);
    if (one.trouble) ctx.fail(one.trouble, "Nothing was uploaded.");
    list.push({ ...one, file, name: options.name ?? named(file), sum: hash(one.data) });
  }
  const known = list.filter((one) => already(project, one.sum)), fresh = list.filter((one) => !already(project, one.sum));
  for (const one of known) ctx.say(`${short(ctx, one.file)} was uploaded before: rbxassetid://${already(project, one.sum).id}`);
  if (fresh.length === 0) { ctx.answer({ ok: true, uploads: known.map((one) => already(project, one.sum)) }); return 0; }
  const cloud = openCloud(ctx, needKey(ctx, ["pictures"])), sounds = fresh.filter((one) => one.kind === "sound").length, models = fresh.some((one) => one.kind === "model"), word = wordFor("assets", ...fresh.map((one) => one.sum), fresh.map((one) => one.name).join("|"));
  const plan = [`Upload to the Roblox account: ${listed(fresh.map((one) => `${short(ctx, one.file)} (${one.kind}, ${Math.max(1, Math.round(one.bytes / 1024))} KB)`))}.`, rules.say("upload.permanent"), "Only own things, or things whose licence allows it. The person answers for every upload, also when an assistant made it.", ...(sounds ? [`Sounds are counted by the month: ${rules.say("upload.sounds-cloud")}`] : []), ...(models ? [rules.say("upload.outside-rbxm")] : []), "It costs nothing: the kit refuses every fee."];
  if (!hasYes(ctx, { given: options.yes, word, command: `rbx assets upload ${files.map((file) => (/\s/.test(file) ? `"${file}"` : file)).join(" ")}${options.kind ? ` --kind ${options.kind}` : ""}${options.name ? ` --name "${options.name}"` : ""}`, ask: `"May I upload ${fresh.length === 1 ? `"${fresh[0].name}"` : `these ${fresh.length} files`} to your Roblox account?"`, plan })) return WAITS;
  const creator = await ownerOf(cloud, gameOf(project, "live") ?? gameOf(project, "test")), done = [];
  if (!creator) ctx.fail("Roblox does not say who owns the key.", "rbx cloud shows whether the key works.");
  for (const one of fresh) {
    const made = await upload(cloud, { data: one.data, file: one.file, kind: one.kind, name: one.name, text: options.text ?? "", creator });
    if (made.waiting) { ctx.say(`${short(ctx, one.file)}: Roblox is still working on it. Look later in Creator Hub under Development Items.`); continue; }
    const entry = { id: made.id, file: short(ctx, one.file), kind: one.kind, name: one.name, sum: one.sum, state: made.state, at: new Date().toISOString() };
    writeUpload(project, entry); // written at once: a break in the middle must not lose a number
    if (entry.state === "Reviewing") { entry.state = await watch(cloud, made.id, { seconds: Number(options.wait ?? 45) }); writeUpload(project, entry); }
    const own = !entry.file.startsWith("/") && !/^[A-Za-z]:/.test(entry.file) && !entry.file.startsWith("release/") && entry.state !== "Rejected"; // what lies outside of the project, or belongs to the page, is no thing of the game
    entry.code = own ? intoList(project, { name: named(one.file), file: entry.file, id: entry.id, owner: creator.groupId ? `group ${creator.groupId}` : `user ${creator.userId}`, author: options.author ?? "the owner of this game", licence: options.licence ?? "own", from: options.from ?? "" }) : null;
    done.push(entry);
    ctx.say(`${entry.file}: rbxassetid://${entry.id}, ${SAYS[entry.state] ?? entry.state}${entry.code ? `. In code: Assets.${entry.code}` : ""}`);
  }
  if (done.some((one) => one.state === "Rejected")) ctx.say("Refused things do not appear in the game. Change them; do not send the same file again.");
  if (done.some((one) => one.state === "Reviewing")) ctx.say("Until Roblox has looked at it, only the owner sees or hears it. Later: rbx assets");
  if (done.some((one) => one.code)) ctx.say("The numbers stand in assets.json. After rbx make the code finds them by name: Shared/Config/Assets.");
  const ok = done.every((one) => one.state !== "Rejected") && done.length === fresh.length;
  ctx.answer({ ok, uploads: done });
  return ok ? 0 : 1;
}

async function quota(ctx) {
  const rules = openRules(ctx.kit.root), cloud = openCloud(ctx, needKey(ctx, ["pictures"])), about = await cloud.about();
  if (!about.authorizedUserId) ctx.fail("Roblox does not accept the key.", "rbx cloud says why.");
  const { assetQuotas: list = [] } = await cloud.get(`/cloud/v2/users/${about.authorizedUserId}/asset-quotas`, { right: "asset:read", what: "the counts of this account" });
  ctx.table(list.map((one) => [String(one.assetType ?? "").toLowerCase(), `${one.usage ?? 0} of ${one.capacity} used`, `a ${String(one.period ?? "").toLowerCase()}, new on ${String(one.usageResetTime ?? "").slice(0, 10)}`]));
  if (!list.length) ctx.say("Roblox names no limits for this account.");
  ctx.say(`The pages of Roblox disagree about sounds (${rules.say("upload.sounds-verified")} ${rules.say("upload.sounds-cloud")}) This count is the one that holds.`);
  ctx.answer({ ok: true, quotas: list });
  return 0;
}

export default {
  name: "assets",
  summary: "own pictures, sounds and models: uploads them after a yes and watches the moderation",
  help: `rbx assets                       what was uploaded from this project, with its number and what the moderation says
rbx assets upload FILE...        png, jpg, mp3, ogg, wav, flac, fbx, glb, rbxm. Asks first; every upload stays with the account for good
      --name "Door"  --text "..."   name and description on Roblox
      --author "Kenney" --licence cc0 --from https://...   for a thing of somebody else whose licence allows it (without these: own work)
      --kind picture|sound|model    when the ending does not say it
rbx assets quota                 how many uploads are left this month, asked from Roblox
The same file is never uploaded twice. Only own things: for things of others there is rbx find. Uploading a film costs Robux, so the kit does not do it.`,
  async run(args, ctx) {
    const options = ctx.options(args, { values: ["yes", "name", "text", "kind", "wait", "author", "licence", "from"] }), [part, ...rest] = options.rest;
    void ctx.project;
    if (!part) return overview(ctx);
    if (part === "upload") return send(ctx, rest, options);
    if (part === "quota") return quota(ctx);
    ctx.fail(`rbx assets has no part "${part}".`, "Parts: upload, quota. Without a part it lists what was uploaded.");
    return plural(0, "");
  },
};
