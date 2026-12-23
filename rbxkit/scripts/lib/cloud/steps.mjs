// The list between a finished game and its players. Every step says who does it, what the kit can see by itself, what only the person
// knows, and the official page. Used by "rbx ship". Facts come from data/platform-rules.json, words from data/store-page.json.
//   const state = await collect(ctx)            everything that can be read: project, reports, page, signs, and Roblox when there is a key
//   const rows = readSteps(ctx, state)          [{ id, group, title, state, say, do, who, need, link, page }]
// state of a row: "done", "open" (in the way of the release), "ask" (only the person knows), "look" (better first), "later"
// Answers of the person lie in .rbxkit/ship.json: yes or no and the day, nothing personal.
import { gameOf, lookUp } from "./games.mjs";
import { openCloud } from "./http.mjs";
import { findKey } from "./key.mjs";
import { checkPage, differences, readPage, remotePage, storeData } from "./page.mjs";
import { filesNow, lastRelease } from "./release.mjs";
import { openRules } from "./rules.mjs";
import { findSigns, openFiles } from "./signs.mjs";
import { existsSync } from "node:fs";
import { releaseOf } from "../cards/whole.mjs";
import { readJson, stateOf, writeJson } from "../core/files.mjs";
import { changes } from "../core/history.mjs";
import { readReport } from "../core/report.mjs";
import { ago, listed, plural } from "../core/words.mjs";

export const GROUPS = { account: "The account of the person", game: "The game", page: "The page in the store", release: "The release", later: "Later, or only if wanted" };

const answersFile = (project) => project.path(".rbxkit", "ship.json");
export const readAnswers = (project) => readJson(answersFile(project), { steps: {} });
export function writeAnswer(project, id, answer) {
  const all = readAnswers(project);
  if (answer) all.steps[id] = { ...answer, at: new Date().toISOString() }; else delete all.steps[id];
  writeJson(answersFile(project), all);
}

// What Roblox knows, read with the key. Every part may be missing: a list must not break because one right is not ticked.
async function readRoblox(ctx, live) {
  const found = findKey(ctx);
  if (!found || !live) return { key: Boolean(found) };
  const cloud = openCloud(ctx, found, { patience: 30 }), answer = { key: true }, quiet = async (run) => { try { return await run(); } catch (error) { if (!error.cloud) throw error; answer.trouble ??= error.message; return null; } };
  answer.game = await quiet(() => lookUp(cloud, live.universe));
  if (!answer.game) return answer;
  answer.page = await quiet(() => remotePage(cloud, live));
  answer.asset = await quiet(() => cloud.get(`/assets/v1/assets/${live.place}?readMask=icon,previews`, { right: "asset:read", what: `the place ${live.place}` }));
  answer.products = await quiet(() => cloud.get(`/developer-products/v2/universes/${live.universe}/developer-products/creator?pageSize=50`, { right: "developer-product:read", game: live.universe })).then((one) => one?.developerProducts ?? null);
  answer.passes = await quiet(() => cloud.get(`/game-passes/v1/universes/${live.universe}/game-passes/creator?pageSize=50`, { right: "game-pass:read", game: live.universe })).then((one) => one?.gamePasses ?? null);
  return answer;
}

export async function collect(ctx, { roblox = true } = {}) {
  const { project } = ctx, store = storeData(ctx.kit.root), rules = openRules(ctx.kit.root), files = openFiles(project), live = gameOf(project, "live");
  const page = readPage(project);
  return {
    store, rules, files, live, page, report: readReport(project.root), now: stateOf(project.root), answers: readAnswers(project).steps,
    pageRows: page ? checkPage(ctx, page, { store, rules }) : null,
    rating: findSigns(files, store.questions.list), safety: findSigns(files, store.safety.list),
    last: lastRelease(project, "live"), roblox: roblox ? await readRoblox(ctx, live) : { key: false },
    cards: releaseOf(project, ctx.kit.root),
    icon: existsSync(project.path("release", "pictures", "icon.png")),
  };
}

export const found = (map) => [...map].filter(([, list]) => list.length > 0).map(([id]) => id);
const where = (list) => `${list[0].file}:${list[0].line}`;

// A step that only the person can answer. "done" stays done, "no" stays open and keeps the note.
const asked = (state, id, open, done = "the person says: done") => {
  const answer = state.answers[id];
  if (!answer) return { state: "ask", say: open };
  if (answer.state === "done") return { state: "done", say: `${done}, ${ago(answer.at)}${answer.note ? `: ${answer.note}` : ""}` };
  return { state: answer.state === "later" ? "later" : "open", say: `${answer.state === "later" ? "put off" : "not yet"}${answer.note ? `: ${answer.note}` : ""}. ${open}` };
};

const RECOMMENDED = "https://create.roblox.com/dashboard/creations";

export const STEPS = [
  {
    id: "account", group: "account", who: "person", title: "A Roblox account in good standing", rules: ["account.age-days", "account.eligibility-page"],
    ask: "Do you have a Roblox account that is at least two days old and has no warning?",
    how: ["Open https://create.roblox.com/settings/eligibility/publishing-permissions in a browser and sign in there.", "Read out what stands there. Yes or no is enough: no name, no birthday, no password belongs into the chat."],
    more: "references/account.md; from Vietnam also references/vietnam.md",
    read: (state) => (state.roblox.game ? { state: "done", say: "there: the key belongs to it" } : asked(state, "account", "Only the person knows.")),
  },
  {
    id: "age", group: "account", who: "person", title: "The age check", rules: ["account.age-check", "account.id-where", "account.adult-needs-id"],
    ask: "Has this account passed the age check, by face or with a document?",
    how: ["On roblox.com or in the Roblox app: Settings > Account Info, below the birthday.", 'Take the check that is offered there: a short film of the face, or "Continue with ID".', "Without it nobody else can play, whatever the kit does. Nobody else may do it for the person, and no document of somebody else may be used."],
    read: (state) => asked(state, "age", "Without it no game can be released."),
  },
  {
    id: "twostep", group: "account", who: "person", title: "Two-step login", rules: ["account.two-step"],
    ask: "Is two-step login switched on for this account?",
    how: ["In the settings of the account, part Security: 2-Step Verification, best with an authenticator app. Keep the recovery codes on paper. Help page: https://en.help.roblox.com/hc/en-us/articles/212459863", "For the first release (16 and older) it is not required. Whoever makes games is a target for thieves, so it is on anyway."],
    read: (state) => { const row = asked(state, "twostep", "Not required for 16 and older, but accounts of makers are stolen every day."); return row.state === "ask" ? { ...row, state: "look" } : row; },
  },
  {
    id: "proof", group: "game", who: "assistant", title: "Checked and played", rules: ["release.checked-always"],
    how: ["rbx check, then rbx play. Repair what they name.", "A game with cards: rbx cards release. No stand-in goes out, and one person has played it beside you.", "rbx publish runs both again by itself when something was changed."],
    read: (state) => {
      const { cards } = state, kept = cards ? cards.bad.length + cards.open.length + cards.missing.length : 0;
      if (kept) return { state: "open", say: `${plural(kept, "thing")} on the cards open, first: ${cards.bad[0]?.say ?? (cards.open[0] ? `${cards.open[0].id}, ${cards.open[0].say}` : cards.missing[0].say)}`, do: "rbx cards release" };
      const rows = ["check", "play"].map((name) => ({ name, entry: state.report[name], fits: state.report[name]?.state === state.now })), bad = rows.find(({ entry, fits }) => entry && fits && !entry.ok), never = rows.filter(({ entry, fits }) => !entry || !fits).map(({ name }) => `rbx ${name}`);
      if (bad) { const row = bad.entry.rows?.find((one) => one.state === "bad") ?? bad.entry.rows?.find((one) => one.state === "skipped"); return { state: row?.state === "skipped" ? "look" : "open", say: `rbx ${bad.name}: ${row?.say ?? "not passed"}`, do: `rbx ${bad.name}` }; }
      return never.length ? { state: "open", say: `${listed(never)} did not run for the files as they are now`, do: never[0] } : { state: "done", say: "both passed for exactly these files" };
    },
  },
  {
    id: "safety", group: "game", who: "assistant", title: "Ten questions about safety", rules: ["text.signs", "chance.percent", "store.no-hidden-load"],
    how: ["rbx ship safety shows the ten questions and the places in the files that belong to them.", "Look at each place. Take out what is not needed. Then: rbx ship safety --done"],
    read: (state) => signsStep(state, "safety", "places to look at", "nothing in the files speaks for trouble, but some questions have no word to look for"),
  },
  {
    id: "saving", group: "game", who: "person", title: "Leave, come back, everything is there", rules: ["studio.live-data", "data.read-per-minute"],
    ask: "Did you play in the private game, leave, join again, and was everything still there?",
    how: ["rbx publish --test puts the game into the private test game. The person plays it in the Roblox app, earns something, leaves, joins again.", "In the live game never try saving with scripts from Studio: Studio works with the real data of the players.", "Creator Hub > the game > Settings: in the real game leave the access of Studio to the saved data switched off."],
    read: (state) => (state.files.some(({ lines }) => lines.some((line) => /PlayerData|ProfileStore|DataStoreService/.test(line))) ? asked(state, "saving", "Tests on this computer use a stand-in for the store of Roblox.") : { state: "done", say: "this game saves nothing" }),
  },
  {
    id: "products", group: "game", who: "person", title: "Things for sale", rules: ["money.product-price", "money.price-by-asking", "chance.percent", "chance.ask"],
    ask: "Did you buy the cheapest thing once yourself, and did it arrive?",
    how: ["Creator Hub > the game > Monetization > Developer Products > Create developer product: picture, name, one sentence, price. The number goes into the file with the prices.", "The game asks Roblox for the price and never writes it into a text.", "Things with chance: every result with its percentage before the purchase.", "Buy the cheapest thing once in the private game, leave, come back: is it there, and only once?"],
    read: (state) => {
      const sells = state.rating.get("buying") ?? [];
      if (sells.length === 0) return { state: "done", say: "this game sells nothing" };
      const list = [...(state.roblox.products ?? []), ...(state.roblox.passes ?? [])], bare = list.filter((one) => !(one.iconImageAssetId ?? one.iconAssetId) || !one.description);
      const known = state.roblox.products === undefined || state.roblox.products === null ? "" : list.length ? ` Roblox knows ${plural(list.length, "thing")} for sale${bare.length ? `; without picture or text: ${listed(bare.slice(0, 4).map((one) => `"${one.name}"`))}` : ""}.` : " Roblox knows nothing for sale in this game yet.";
      const row = asked(state, "products", `The game sells (${where(sells)}).${known}`);
      return row.state === "done" && (bare.length || (known && !list.length)) ? { state: "look", say: known.trim() } : row;
    },
  },
  {
    id: "group", group: "game", who: "person", title: "Game of a group: who may do what", rules: ["group.owner-conditions", "group.no-help-in-conflict", "group.price"],
    ask: "Who may edit and publish this game in the group, and is that right?",
    how: ["Creator Hub, switch to the group in the upper left, Roles: look at the rights of every role. Only people who are trusted may edit games or manage keys.", "The owner of the group passes the age check himself."],
    read: (state) => (state.roblox.game ? (state.roblox.game.owner.startsWith("group") ? asked(state, "group", "The game belongs to a group. Its owner must meet the conditions himself.") : { state: "done", say: "the game belongs to one person" }) : { state: "later", say: "only when a group owns the game" }),
  },
  {
    id: "page", group: "page", who: "assistant", title: "Name and text", rules: ["page.text-first", "page.name-no-repeat", "page.no-copies", "page.true"],
    how: ["rbx ship page writes a first version into release/page.json and checks it. The person reads it and says what is not true.", "rbx ship page --send puts it on Roblox after a yes."],
    read: (state) => {
      if (!state.page) return { state: "open", say: "there is no text yet", do: "rbx ship page" };
      const rows = state.pageRows.filter((row) => ["name", "text", "genre"].includes(row.name)), bad = rows.find((row) => row.state === "bad"), look = rows.find((row) => row.state === "look");
      if (bad) return { state: "open", say: `${bad.name}: ${bad.say}`, do: "rbx ship page" };
      const away = state.roblox.page ? differences(state.page, state.roblox.page).filter((one) => ["name", "text"].includes(one.field)) : null;
      if (away?.length) return { state: "open", say: `ready, but not on Roblox yet (${listed(away.map((one) => one.field))})`, do: "rbx ship page --send" };
      return look ? { state: "look", say: `${look.name}: ${look.say}`, do: "rbx ship page" } : { state: "done", say: `"${state.page.name}"${away ? ", the same on Roblox" : ""}` };
    },
  },
  {
    id: "genre", group: "page", who: "person", title: "Genre", rules: ["page.genre-days"],
    ask: "Did you choose the genre in Creator Hub?",
    how: ["Creator Hub > the game > Publish settings > Game details: Genre and Subgenre. No program can set it. release/page.json names the right one.", "Choose with care: it can be changed only once in 30 days."],
    read: (state) => asked(state, "genre", state.page?.genre ? `Take ${state.page.genre}${state.page.subgenre ? `, ${state.page.subgenre}` : ""}.` : "rbx ship page names the right one."),
  },
  {
    id: "pictures", group: "page", who: "assistant", title: "Icon and pictures of its own", rules: ["page.picture-needed", "page.icon", "page.picture", "page.pictures-active", "page.never-shown"],
    how: ["rbx ship pictures makes an icon and four thumbnails from the game itself and a sheet that shows them small and in grey. Look at them, change release/shots.json, make them again.", "rbx ship pictures --send uploads them after a yes. Without a key: Creator Hub > the game > Configurations > Places > the start place > Icon, and Thumbnails.", "On the tab Home Page switch 2 to 5 pictures to Active."],
    read: (state) => {
      const { asset } = state.roblox;
      if (asset) return asset.previews?.length && asset.icon ? { state: "done", say: `an icon and ${plural(asset.previews.length, "picture")} stand on Roblox` } : { state: "open", say: `on Roblox ${!asset.icon && !asset.previews?.length ? "icon and pictures are" : asset.icon ? "a picture is" : "the icon is"} missing`, do: state.icon ? "rbx ship pictures --send" : "rbx ship pictures" };
      return state.icon ? asked(state, "pictures", "The pictures lie in release/pictures. They have to stand on Roblox.") : { state: "open", say: "there are none yet", do: "rbx ship pictures" };
    },
  },
  {
    id: "servers", group: "page", who: "assistant", title: "Players on one server, devices", rules: ["speed.android"],
    how: ["Both stand in release/page.json: rbx ship page --send puts them on Roblox after a yes.", "A small game feels fuller with 8 to 12 players on one server. Leave the phone switched on."],
    read: (state) => {
      if (!state.page) return { state: "look", say: "stand in release/page.json, which is not there yet", do: "rbx ship page" };
      const bad = state.pageRows.find((row) => ["players", "devices", "private servers"].includes(row.name) && row.state !== "ok");
      if (bad) return { state: bad.state === "bad" ? "open" : "look", say: bad.say, do: "rbx ship page" };
      const away = state.roblox.page ? differences(state.page, state.roblox.page).filter((one) => ["players", "devices"].includes(one.field)) : [], say = `${state.page.players} players, ${listed(state.page.devices)}`;
      return away.length ? { state: "look", say: `${say}; Roblox has other values (${listed(away.map((one) => one.field))})`, do: "rbx ship page --send" } : { state: "done", say };
    },
  },
  {
    id: "languages", group: "page", who: "person", title: "Translation", rules: ["page.languages"],
    ask: "Did you switch the automatic translation on?",
    how: ["Creator Hub > the game > the page for localization > Settings: switch on the capture of text while people play, and Use Translated Content.", "The language of the game itself stays English. Texts inside of pictures are not translated."],
    read: (state) => { const row = asked(state, "languages", "Roblox can translate the texts of the game by itself."); return row.state === "ask" ? { ...row, state: "look" } : row; },
  },
  {
    id: "rating", group: "release", who: "person", title: "The question about content", rules: ["release.one-question", "release.first-audience", "rating.worst-case", "rating.again"],
    ask: "Did you answer the question about content that is only for adults?",
    how: ["rbx ship rating shows what in the files speaks for a yes, question by question, and writes release/questionnaire.md.", "The question comes by itself when the game is opened. The whole questionnaire: Creator Hub > the game > Publish settings > Content ratings.", "The person answers, honestly and for the strongest thing a player can meet. A wrong answer can cost the game and the account."],
    read: (state) => signsStep(state, "rating", "topics", "no word in the files speaks for a topic", { wait: "The person answers it while opening the game." }),
  },
  {
    id: "version", group: "release", who: "assistant", title: "The newest version is on Roblox", rules: ["cloud.save-is-private", "release.private-first"],
    how: ["rbx publish: it checks, keeps a copy on this computer, shows what changes and asks once.", "A published game is still private until the person opens it."],
    read: (state) => {
      if (!state.live) return { state: "open", say: "the kit does not know the real game on Roblox yet", do: 'rbx cloud game NUMBER --live, or the person makes it: Studio, File > Publish' };
      if (!state.last) return { state: "open", say: "nothing was published from here yet", do: "rbx publish" };
      const list = changes(state.last.files ?? {}, state.filesNow).filter(({ file }) => !/^[^/]*\.md$/.test(file));
      return list.length ? { state: "open", say: `${plural(list.length, "file")} changed since version ${state.last.number}`, do: "rbx publish" } : { state: "done", say: `version ${state.last.number} of ${state.last.at.slice(0, 10)}, copy in release/copies` };
    },
  },
  {
    id: "friends", group: "release", who: "person", title: "Friends try it first", rules: ["release.early-testers"],
    ask: "Did somebody else play it while you watched and said nothing?",
    how: ["Studio: File > Invite early testers, up to ten friends of similar age. This needs the age check.", "Watch one friend on a phone and do not help. Where does the hand stop? Three questions afterwards: What did you think it was? What was good? Where were you lost?"],
    read: (state) => { const row = asked(state, "friends", "The most useful hour before a release."); return row.state === "ask" ? { ...row, state: "look" } : row; },
  },
  {
    id: "sharing", group: "release", who: "person", title: "Data for the AI of Roblox", rules: ["account.data-sharing"],
    ask: "New games share their data with Roblox for the training of AI. Shall it stay on?",
    how: ["Creator Hub > your name > Settings > Data Sharing. Both answers are fine, but the person decides it once."],
    read: (state) => { const row = asked(state, "sharing", "It is switched on for new games. The person decides.", "decided"); return row.state === "ask" ? { ...row, state: "look" } : row; },
  },
  {
    id: "open", group: "release", who: "person", title: "Open the game", rules: ["release.audience-page", "release.first-audience", "release.quiet", "release.new-per-day"],
    ask: "Everything else is done. Shall the game be opened to players of 16 and older now?",
    how: ["Only the person does this. The kit has no command for it, on purpose.", "With Studio: File > Publish, Continue, answer the question about content, Publish.", "In the browser: Creator Hub > the game > Publish settings > Manage Audience > Manage access > tab Public, then Save Changes.", "Good for the first two days: Audience > Advanced Settings > Exclude from recommendations. Then friends and first strangers find the faults, not the home page.", "Friends below 16 cannot join yet. That is no mistake."],
    read: (state) => (state.roblox.game ? (state.roblox.game.open ? { state: "done", say: "the game is open to players" } : { state: "open", say: "the game is private. Last step, only the person does it" }) : asked(state, "open", "The last step. Only the person does it.")),
  },
  {
    id: "film", group: "later", who: "person", title: "A film of real play", rules: ["page.video-month", "page.video-no-voice", "page.video-no-claims"],
    ask: "Is there a film on the page?",
    how: ["rbx ship film writes the list of shots into release/film.md. The person records them during a test in Studio (Left Shift + P frees the camera).", "Creator Hub > the game > Configurations > Places > the start place > Videos."],
    read: (state) => { const row = asked(state, "film", "Free, and it shows what the game really is."); return row.state === "ask" ? { ...row, state: "later" } : row; },
  },
  {
    id: "badges", group: "later", who: "person", title: "Badges", rules: ["badge.free", "badge.icon"],
    ask: "Are the badges made and their numbers in the files?",
    how: ["Creator Hub: point at the game, three dots, Create Badge. Picture 512 x 512, nothing important in the corners.", "Five a day are free. A sixth on the same day costs Robux."],
    read: (state) => { const uses = state.files.find(({ lines }) => lines.some((line) => /BadgeService|badges?\s*=/i.test(line))), row = asked(state, "badges", uses ? `The files speak of badges (${uses.file}).` : "Small and free: first jump, first friend, first thing bought."); return row.state === "ask" ? { ...row, state: uses ? "look" : "later" } : row; },
  },
  {
    id: "under16", group: "later", who: "person", title: "Players below 16", rules: ["release.all-ages-players", "release.engaged-player", "release.all-ages-fee", "release.all-ages-months", "rating.minutes", "release.fee-refund-b"],
    ask: "",
    how: ["Not on the first day. It takes: identity check for makers of 18 and older, two-step login, the whole questionnaire with a mild result, 1,000 Robux once for this game or two months of Roblox Plus or Premium, and 100 different players of the right kind within 60 days.", "The counter stands in Creator Hub > the game > Publish settings > Manage Audience.", "Nobody has to buy anything in the game for it. Never pay for false visitors: that ends the account."],
    read: (state) => ({ state: "later", say: `first ${state.rules.value("release.all-ages-players")} players of the right kind, then the fee or a subscription` }),
  },
];
export const stepOf = (id) => STEPS.find((one) => one.id === id);

// Rating and safety: done once, open again as soon as a new topic appears in the files.
function signsStep(state, id, words, none, { wait = "" } = {}) {
  const now = found(state[id]), answer = state.answers[id], names = now.length ? `${plural(now.length, words.replace(/s$/, ""), words)}: ${now.join(", ")}` : none;
  if (answer?.state === "done") {
    const fresh = now.filter((one) => !(answer.found ?? []).includes(one));
    return fresh.length ? { state: "open", say: `new since the answer of ${answer.at.slice(0, 10)}: ${fresh.map((one) => `${one} (${where(state[id].get(one))})`).join(", ")}`, do: `rbx ship ${id}` } : { state: "done", say: `answered ${ago(answer.at)}` };
  }
  return { state: id === "rating" ? "ask" : "open", say: `${names}${wait ? `. ${wait}` : ""}`, do: `rbx ship ${id}` };
}

export function readSteps(ctx, state) {
  state.filesNow ??= filesNow(ctx.project);
  return STEPS.map((step) => {
    const row = step.read(state), first = state.rules.get(step.rules[0]);
    return { id: step.id, group: step.group, title: step.title, who: step.who, ...row, link: first.link, page: first.page ?? first.read, sure: first.sure };
  });
}

// The one next thing: what the assistant can do by itself comes first, then one question, and opening the game last of all.
export function nextStep(rows) {
  const last = (row) => row.id === "open", wants = rows.filter((row) => !last(row));
  return wants.find((row) => row.state === "open" && row.who === "assistant") ?? wants.find((row) => row.state === "open") ?? wants.find((row) => row.state === "ask") ?? rows.find((row) => last(row) && row.state !== "done") ?? wants.find((row) => row.state === "look") ?? null;
}
export { RECOMMENDED as HUB };
