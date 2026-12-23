import { existsSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { folderName, listed, plural } from "../lib/core/words.mjs";
import { openCloud } from "../lib/cloud/http.mjs";
import { findKey, needKey } from "../lib/cloud/key.mjs";
import { intoList } from "../lib/cloud/upload.mjs";
import { credit, details, freeThings, inList, load, search, STORE, verdict } from "../lib/cloud/store.mjs";
import { hasYes, WAITS, wordFor } from "../lib/cloud/yes.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const folder = (project) => project.path("assets", "foreign");

function showList(ctx, wish) {
  const data = freeThings(ctx.kit.root), rows = inList(ctx.kit.root, wish);
  if (rows.length === 0) ctx.say(`Nothing in the list of the kit fits "${wish}".`);
  for (const one of rows.slice(0, wish ? 6 : 99)) { ctx.say(`${one.title}`); ctx.say(`    ${one.from === "official" ? "From Roblox" : "From outside"}. Licence: ${one.licence}. ${one.link}`); if (one.how || one.note) ctx.say(`    ${[one.how, one.note].filter(Boolean).join(". ")}`); }
  return { rows, data };
}

async function look(ctx, words, options) {
  const wish = words.join(" ").trim(), kind = options.kind ?? "model", found = findKey(ctx);
  if (!STORE[kind]) ctx.fail(`There is no kind "${kind}".`, `Known: ${Object.keys(STORE).join(", ")}.`);
  const { rows, data } = showList(ctx, wish);
  if (!wish) { ctx.say(data.rule), ctx.say(`Never: ${data.never.join("; ")}.`), ctx.answer({ ok: true, list: rows }); return 0; }
  if (!found) {
    const link = `https://create.roblox.com/store/${{ model: "models", sound: "audio", picture: "decals", mesh: "meshes" }[kind]}?keyword=${encodeURIComponent(wish)}`;
    ctx.say(`The store itself is searched with a key (rbx cloud key --for store) or in Studio: Toolbox. The person can also look here: ${link}`);
    ctx.say(`What to take: a verified maker, ${data.limits.votes} votes or more, ${data.limits.likes} % likes or more, no scripts, and few triangles.`);
    ctx.answer({ ok: true, list: rows, store: null, link });
    return 0;
  }
  const cloud = openCloud(ctx, found), end = await search(cloud, wish, { kind, verified: !options.all }), judged = end.rows.map((one) => ({ ...one, ...verdict(one, data.limits, kind) })).sort((a, b) => ["take", "look", "leave"].indexOf(a.state) - ["take", "look", "leave"].indexOf(b.state) || (b.likes ?? 0) * Math.log10(10 + b.votes) - (a.likes ?? 0) * Math.log10(10 + a.votes));
  ctx.say(), ctx.say(`Creator Store, free${options.all ? "" : ", verified makers only"}: ${judged.length} of ${end.all}${end.meant ? `. Meant: "${end.meant}"?` : ""}`);
  ctx.table(judged.map((one) => [one.state, one.id, one.name.slice(0, 34), `${one.maker}${one.verified ? "" : " (not verified)"}`, `${one.votes} votes${one.likes !== null ? `, ${one.likes} %` : ""}`, [kind === "sound" ? `${one.seconds ?? "?"} s` : one.triangles !== null ? `${one.triangles.toLocaleString("en")} triangles` : "", one.say].filter(Boolean).join("; ")]));
  if (judged.length === 0) ctx.say(options.all ? "Nothing free there. Try other English words." : "Nothing from verified makers. Try other English words, or --all.");
  else ctx.say(kind === "model" ? "Look at the picture first (the address is https://create.roblox.com/store/asset/NUMBER), then: rbx find get NUMBER" : `Listen or look first (https://create.roblox.com/store/asset/NUMBER), then use it by its number: rbxassetid://NUMBER, and: rbx find credit NUMBER`);
  ctx.answer({ ok: true, list: rows, store: judged });
  return 0;
}

// Loads a free model, takes the scripts out, checks what is left and writes the credit line. The model lies then in assets/foreign.
async function get(ctx, [number], options) {
  const id = Number(/(\d{4,})/.exec(number ?? "")?.[1]), { project } = ctx, { limits } = freeThings(ctx.kit.root);
  if (!id) ctx.fail("Which number? For example: rbx find get 6432306802", "rbx find WORDS lists them.");
  const lune = await ctx.tools.get("lune"), key = needKey(ctx, ["store"]), cloud = openCloud(ctx, key), one = await details(cloud, id);
  if (!one) ctx.fail(`The store has no thing with the number ${id}.`, "Compare the number with the address of its page.");
  const judged = verdict(one, limits), name = folderName(one.name, `model-${id}`), file = join(folder(project), `${name}.rbxm`), shown = relative(project.root, file).replaceAll("\\", "/");
  if (!one.free) ctx.fail(`"${one.name}" costs money.`, "The kit takes only free things. The person may buy it himself in Studio.");
  if (judged.state === "leave") ctx.fail(`"${one.name}" is not good for a game: ${judged.say}.`, "Take another one: rbx find WORDS");
  const word = wordFor("get", id, one.maker, Boolean(options["keep-scripts"])), plan = [`"${one.name}" by ${one.maker}${one.verified ? " (verified)" : " (NOT verified)"}, ${one.votes} votes, free. ${one.link}`, options["keep-scripts"] ? "The scripts inside STAY. Somebody has to read each of them before the game starts." : "Every script inside is taken out before the model comes into the project.", `It lies then in ${shown}, with a line in CREDITS.md.`, ...(judged.say ? [`Careful: ${judged.say}.`] : [])];
  if (!hasYes(ctx, { given: options.yes, word, command: `rbx find get ${id}${options["keep-scripts"] ? " --keep-scripts" : ""}`, ask: `"May I take this free model by ${one.maker} into your game?"`, plan })) return WAITS;
  const data = await load(ctx, cloud, id, key.key), raw = join(project.path("out", "foreign"), `${id}.rbxm`);
  mkdirSync(dirname(raw), { recursive: true }), mkdirSync(folder(project), { recursive: true }), writeFileSync(raw, data);
  const { code, out, err } = await ctx.run(lune, ["run", join(here, "..", "lib", "cloud", "clean-model.luau"), raw, file, ...(options["keep-scripts"] ? ["keep"] : [])], { timeout: 60_000 });
  rmSync(raw, { force: true });
  if (code !== 0) ctx.fail("The model could not be read.", (err || out).trim().split("\n")[0]);
  const inside = JSON.parse(out.trim().split("\n").pop()), bad = inside.scripts.filter((script) => script.bad.length);
  if (inside.roots === 0 || !existsSync(file)) ctx.fail("Nothing is left of this model when the scripts are gone.", "It was only code. Look for what you need in rbx parts, or write it.");
  ctx.say(`"${one.name}": ${plural(inside.parts, "part")}${inside.taken ? `, ${plural(inside.taken, "script or script thing", "scripts and script things")} taken out` : ", no scripts inside"}.`);
  for (const script of bad.slice(0, 6)) ctx.say(`  ${options["keep-scripts"] ? "DANGER" : "was inside"}: ${script.name} (${script.letters} letters) ${listed(script.bad)}`);
  if (options["keep-scripts"] && inside.scripts.length) { ctx.say("Read every script before the game starts. These are inside:"); for (const script of inside.scripts.slice(0, 20)) ctx.say(`  ${script.class} ${script.name}, ${script.letters} letters`); }
  credit(project, { what: one.name, who: `${one.maker}, free on the Creator Store for games on Roblox`, where: `\`${shown}\``, from: one.link });
  intoList(project, { name: one.name, file: shown, id, owner: one.owner, author: one.maker, licence: "creator store", from: one.link });
  const check = await ctx.command("check", [file], { quiet: true }).catch((error) => { if (error.advice === undefined) throw error; return { answer: null, trouble: error.message }; }), faults = (check.answer?.rows ?? []).filter((row) => row.state === "bad");
  for (const row of faults.slice(0, 6)) ctx.say(`  rbx check: ${row.name}: ${row.say}`);
  ctx.say(`It lies in ${shown}, with a line in CREDITS.md. Bring it in: in default.project.json under "ReplicatedStorage" or "Workspace": "Foreign": { "$path": "assets/foreign" }, then rbx make.`);
  ctx.say("Then make it fit: anchored, colours of the style, beside a figure of 5 studs. A foreign thing in its own colours is the first thing people see.");
  ctx.answer({ ok: faults.length === 0, file, id, name: one.name, maker: one.maker, taken: inside.taken, scripts: inside.scripts, assets: inside.assets, faults });
  return faults.length ? 1 : 0;
}

// A thing used only by its number (a sound, a picture) needs its line in CREDITS.md, too.
async function creditOnly(ctx, [number], options) {
  const id = Number(/(\d{4,})/.exec(number ?? "")?.[1]);
  if (!id) ctx.fail("Which number? For example: rbx find credit 9114221327", "It stands in the address of its page in the store.");
  let one = options.maker ? { name: options.name ?? `number ${id}`, maker: options.maker } : null;
  if (!one) { one = await details(openCloud(ctx, needKey(ctx, ["store"])), id); if (!one) ctx.fail(`The store has no thing with the number ${id}.`, `By hand: rbx find credit ${id} --name "Rain" --maker "Somebody"`); }
  const fresh = credit(ctx.project, { what: one.name, who: `${one.maker}, free on the Creator Store for games on Roblox`, where: `rbxassetid://${id}`, from: `https://create.roblox.com/store/asset/${id}` });
  const code = intoList(ctx.project, { name: one.name, id, owner: one.owner ?? "", author: one.maker, licence: "creator store", from: `https://create.roblox.com/store/asset/${id}` });
  ctx.say(fresh ? `Written into CREDITS.md: ${one.name} by ${one.maker}.` : "It stands in CREDITS.md already.");
  if (code) ctx.say(`In code, after rbx make: Assets.${code} (Shared/Config/Assets, from assets.json)`);
  ctx.answer({ ok: true, fresh, code });
}

export default {
  name: "find",
  summary: "free things that are really free: official kits, the Creator Store, CC0 packs, with licence and check",
  help: `rbx find                         the list of the kit: official templates and kits, CC0 packs, each with its licence
rbx find low poly tree           looks in the list, and with a key in the Creator Store: verified makers, votes, scripts, triangles
      --kind sound               model, sound, picture, mesh      --all   also makers that are not verified
rbx find get NUMBER              takes a free model in: asks, takes all scripts out, checks it, writes the line in CREDITS.md
      --keep-scripts             leaves the scripts inside and lists them; each has to be read then
rbx find credit NUMBER           only the line in CREDITS.md, for sounds and pictures used by their number (--name, --maker without a key)
rbx check FILE.rbxm              checks a model that came another way
Search in English. The key needs the right "store": rbx cloud key --for test,publish,store`,
  async run(args, ctx) {
    const options = ctx.options(args, { flags: ["all", "keep-scripts", "list"], values: ["kind", "yes", "name", "maker"] }), [first, ...rest] = options.rest;
    if (first === "get") return get(ctx, rest, options);
    if (first === "credit") return creditOnly(ctx, rest, options);
    if (first === "check") return (await ctx.command("check", rest, { quiet: false })).code;
    return look(ctx, options.list ? [] : options.rest, options);
  },
};
