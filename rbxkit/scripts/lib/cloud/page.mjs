// The page of the game in the store: name, text, genre, players, devices. Kept in release/page.json, checked with data/store-page.json,
// compared with what stands on Roblox and sent there after a yes. Icon and thumbnails: pictures.mjs. The game is never opened to
// players from here: no call for that exists, the person does it in Creator Hub.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { readJson, writeJson } from "../core/files.mjs";
import { plural } from "../core/words.mjs";

export const pageFile = (project) => project.path("release", "page.json");
export const readPage = (project) => readJson(pageFile(project), null);
export const storeData = (kitRoot) => readJson(join(kitRoot, "data", "store-page.json"));
export const DEVICES = { computer: "desktopEnabled", phone: "mobileEnabled", tablet: "tabletEnabled", console: "consoleEnabled", vr: "vrEnabled" };

const text = (project, file) => { try { return readFileSync(project.path(file), "utf8"); } catch { return ""; } };
export const playersInPlace = (project) => Number(readJson(project.path("default.project.json"), {}).tree?.Players?.$properties?.MaxPlayers) || null;

// A first page made from what the project knows already. "(open)" marks what somebody has to write.
export function draftPage(ctx, store = storeData(ctx.kit.root)) {
  const { project } = ctx, { config } = project;
  const sentence = /\*\*In this game you\*\*\s*(.+)/i.exec(text(project, "GAME.md"))?.[1]?.trim().replace(/\{\{.*?\}\}|\(open\)/g, "").trim() ?? "";
  const [genre, subgenre] = store.genres.kinds[config.kind] ?? ["", ""];
  return {
    name: config.title ?? config.name,
    text: `${sentence ? sentence[0].toUpperCase() + sentence.slice(1) : "(open) The first sentence says what one does here."}\n\n(open) What is different here than in other games of this kind?\n\n- (open) one thing to do\n- (open) one thing to reach\n- (open) alone or with friends`,
    genre, subgenre, players: playersInPlace(project) ?? 12, devices: ["computer", "phone", "tablet"], privateServers: 0,
    languages: config.languages ?? ["en"],
  };
}
export const savePage = (project, page) => writeJson(pageFile(project), page);

const count = (words) => [...words].length;
const words = (given) => given.toLowerCase().normalize("NFC").split(/[^\p{L}\p{N}+']+/u).filter(Boolean);

function against(list, given, rules, name) {
  const rows = [];
  for (const one of list) { const hit = new RegExp(one.find, "iu").exec(given); if (hit) rows.push({ say: `${one.say} ("${hit[0].trim().slice(0, 40)}")${one.rule ? ` ${rules.say(one.rule)}` : ""}`, name }); }
  return rows;
}
function foreign(store, given) {
  const low = ` ${words(given).join(" ")} `, whole = low.trim();
  const sure = store.brands.sure.find((name) => low.includes(` ${words(name).join(" ")} `) || low.includes(` ${words(name).join(" ")}s `));
  return { sure, perhaps: store.brands.whole.includes(whole) ? whole : null };
}

// -> rows { name, state: ok|look|bad, say, do }
export function checkPage(ctx, page, { store = storeData(ctx.kit.root), rules }) {
  const rows = [], add = (name, state, say, todo = "") => rows.push({ name, state, say, ...(todo ? { do: todo } : {}) });
  const section = (name, good, run) => { const before = rows.length; run(); if (!rows.slice(before).some((row) => row.state !== "ok")) add(name, "ok", good); };
  const name = String(page.name ?? "").trim(), said = String(page.text ?? "").trim();

  section("name", `"${name}", ${count(name)} characters`, () => {
    if (!name) return add("name", "bad", "There is no name.", "Write it into release/page.json.");
    for (const row of against(store.name.bad, name, rules)) add("name", "bad", row.say, "Take another name.");
    const brand = foreign(store, name);
    if (brand.sure) add("name", "bad", `"${brand.sure}" belongs to somebody else.`, "An own name. Ideas are free, names are not.");
    if (brand.perhaps) add("name", "look", `A well-known game or work is called exactly "${brand.perhaps}".`, "Add a word that only fits this game.");
    for (const row of against(store.name.look, name, rules)) add("name", "look", row.say);
    if (count(name) > store.name.characters.most) add("name", "bad", `${count(name)} characters are too long for a name.`, "Two to four words.");
    else if (count(name) > store.name.characters.good || words(name).length > store.name.words[1]) add("name", "look", `${count(name)} characters, ${plural(words(name).length, "word")}: small tiles cut it off.`, "Two to four words.");
    if (new Set(words(name)).size < words(name).length) add("name", "look", `A word stands twice in the name. ${rules.say("page.name-no-repeat")}`);
    if (/\p{Lu}{4,}/u.test(name) && name === name.toUpperCase()) add("name", "look", "Capital letters only look like shouting.");
    if (said && !words(name).some((word) => count(word) > 3 && words(said).some((other) => other.startsWith(word.slice(0, Math.max(4, count(word) - 2)))))) add("name", "look", "No word of the name appears in the text. Whoever searches for what one does here does not find it.", "Name the thing or the deed, or use the word in the first sentence.");
  });
  section("text", `${count(said)} of ${rules.value("page.text-characters")} characters`, () => {
    if (!said) return add("text", "bad", "There is no text.", "Write it into release/page.json.");
    if (/\(open\)/i.test(said)) add("text", "bad", "Parts of the text are still open.", "Write them, best in the words of the person.");
    if (count(said) > rules.value("page.text-characters")) add("text", "bad", `${count(said)} characters. ${rules.say("page.text-characters")}`, "Shorten it.");
    const first = /^[\s\S]*?[.!?](?=\s|$)/.exec(said)?.[0] ?? said.split("\n")[0];
    if (count(first) > rules.value("page.text-first")) add("text", "look", `The first sentence has ${count(first)} characters. ${rules.say("page.text-first")}`, "One short sentence: what one does.");
    for (const row of against(store.text.bad, said, rules)) add("text", "bad", row.say);
    const brand = foreign(store, said);
    if (brand.sure) add("text", "bad", `"${brand.sure}" belongs to somebody else.`, "Take it out, also as a comparison.");
    for (const row of against(store.text.look, said, rules)) add("text", "look", row.say);
    if ((page.languages ?? ["en"])[0] === "en" && /[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]/iu.test(said)) add("text", "look", `The text is not in English. ${rules.say("page.languages")}`, "English first reaches most players; Roblox translates the rest.");
  });
  section("genre", `${page.genre}${page.subgenre ? `, ${page.subgenre}` : ""}`, () => {
    const list = store.genres.list[page.genre];
    if (!list) add("genre", "bad", page.genre ? `Roblox has no genre "${page.genre}".` : "There is no genre.", `One of: ${Object.keys(store.genres.list).join(", ")}.`);
    else if (page.subgenre && !list.includes(page.subgenre)) add("genre", "bad", `"${page.subgenre}" does not belong to ${page.genre}.`, list.length ? `One of: ${list.join(", ")}.` : "This genre has no second level.");
  });
  section("players", `${page.players} on one server`, () => {
    const place = playersInPlace(ctx.project);
    if (!Number.isInteger(page.players) || page.players < 1) add("players", "bad", "The number of players on one server is missing.", "A small game feels fuller with 8 to 12.");
    else if (place && place !== page.players) add("players", "look", `The page says ${page.players}, the place says ${place} (default.project.json, Players.MaxPlayers).`, "Make both the same.");
  });
  section("devices", (page.devices ?? []).join(", "), () => {
    const wrong = (page.devices ?? []).filter((one) => !DEVICES[one]);
    if (wrong.length > 0 || !page.devices?.length) add("devices", "bad", wrong.length ? `Unknown device "${wrong[0]}".` : "No device is chosen.", `Known: ${Object.keys(DEVICES).join(", ")}.`);
    else if (!page.devices.includes("phone")) add("devices", "look", `Without the phone most players stay out. ${rules.say("speed.android")}`);
  });
  if (page.privateServers !== null && (!Number.isInteger(page.privateServers) || page.privateServers < 0)) add("private servers", "bad", "The price must be a whole number of Robux, 0 for free, or null for none.");
  return rows;
}

// What stands on Roblox now, in the shape of page.json.
export async function remotePage(cloud, game) {
  const universe = await cloud.get(`/cloud/v2/universes/${game.universe}`, { what: `the game ${game.universe}` }), place = await cloud.get(`/cloud/v2/universes/${game.universe}/places/${game.place}`, { what: `the place ${game.place}` });
  return {
    name: place.displayName ?? universe.displayName ?? "", text: (place.description ?? "").trim(), players: place.serverSize ?? null, open: universe.visibility === "PUBLIC", rating: universe.ageRating ?? "",
    devices: Object.entries(DEVICES).filter(([, field]) => universe[field]).map(([name]) => name), privateServers: universe.privateServerPriceRobux ?? null,
  };
}

const same = (a, b) => (Array.isArray(a) ? JSON.stringify([...a].sort()) === JSON.stringify([...(b ?? [])].sort()) : (a ?? null) === (b ?? null));
export const differences = (page, remote) => ["name", "text", "players", "devices", "privateServers"].filter((field) => !same(field === "text" ? String(page.text).trim() : page[field], remote[field])).map((field) => ({ field, here: page[field], there: remote[field] }));

export async function sendPage(cloud, game, page, list) {
  const fields = list.map((one) => one.field), place = {}, universe = {};
  if (fields.includes("name")) place.displayName = page.name.trim();
  if (fields.includes("text")) place.description = page.text.trim();
  if (fields.includes("players")) place.serverSize = page.players;
  if (fields.includes("devices")) for (const [name, field] of Object.entries(DEVICES)) universe[field] = page.devices.includes(name);
  if (fields.includes("privateServers")) universe.privateServerPriceRobux = page.privateServers;
  if (Object.keys(place).length) await cloud.send("PATCH", `/cloud/v2/universes/${game.universe}/places/${game.place}?updateMask=${Object.keys(place).join(",")}`, { json: place, right: "universe.place:write", game: game.universe, what: `the place ${game.place}`, safe: true });
  if (Object.keys(universe).length) await cloud.send("PATCH", `/cloud/v2/universes/${game.universe}?updateMask=${Object.keys(universe).join(",")}`, { json: universe, right: "universe:write", game: game.universe, what: `the game ${game.universe}`, safe: true });
}
