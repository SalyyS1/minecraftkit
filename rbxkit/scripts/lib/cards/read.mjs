// The cards of a game: one small file for each person, foe, ability, thing, place, screen and sound, and one for the heart.
//   cards/heart.json     { "rule": { "cannot", "fails", "friend" }, "do", "place", "whose", "wrong" }
//   cards/foes/potling.json     the file name is the id; seven fields: name, set, without, see, needs, make, and the table for the game
//   const game = readCards(root, kit)
//   game = { there, heart, cards, broken, shown, wish, kind, foes }        cards[i] = { id, kind, file, ...what stands in the file }
// shown: the stations written under "Shown" in PROGRESS.md. foes: the kinds of opponents of data/kinds.json and what each one needs.
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { hash, readJson } from "../core/files.mjs";
import { readProgress } from "../core/plan.mjs";

// folder of the cards, what one of them is called, and the table that goes into the game. A thing names its table itself: tower, shelf, bell.
export const KINDS = {
  person: { folder: "people", also: ["wants", "lines", "pose"] },
  foe: { folder: "foes", table: "foe", also: ["lines"] },
  ability: { folder: "abilities", table: "ability", also: [] },
  thing: { folder: "things", also: [] },
  place: { folder: "places", also: [] },
  screen: { folder: "screens", table: "screen", also: [] },
  sound: { folder: "sounds", table: "sound", also: [] },
};
export const FIELDS = ["name", "set", "without", "see", "needs", "make"];
// What a card may need although it has no card of its own: the rule of the heart, and a second player.
export const ALWAYS = new Set(["rule", "friend"]);

export const RULE = {
  cannot: "What may the player not do, or what does he not have?",
  fails: "What happens when he fails?",
  friend: "What does a friend do that he cannot do alone?",
};
export const HEART = {
  do: "What does one do every ten seconds? One sentence that begins with \"You\" and names the things.",
  place: "Where is it, so that the rule can be seen?",
  whose: "Whose place is it?",
  wrong: "What is wrong there today?",
};
export const QUESTIONS = {
  name: "What do people there call it?",
  set: "Which set does it belong to? A set is finished together.",
  without: "What does the game lose when it is gone: a decision, a way, or something one has to know?",
  see: "What does the eye see of it, without a word?",
  needs: "What must be there first? One to three names of cards, or \"rule\", or \"friend\" when it takes two players.",
  make: "What of it is still a stand-in? Empty when nothing is.",
  wants: "What does he want? One line.",
  lines: "What does he say, and when? At most 14 words each.",
};

export const empty = (value) => value === undefined || value === null || (typeof value === "string" && value.trim() === "") || (typeof value === "object" && Object.keys(value).length === 0);
export const list = (value) => (Array.isArray(value) ? value : empty(value) ? [] : [value]).map(String);
export const hasCards = (root) => existsSync(join(root, "cards"));

// The tables of a card that go into the game: { tower: {…} }
export function tablesOf(card) {
  const { table, also } = KINDS[card.kind], own = new Set([...FIELDS, ...also, "tried", "id", "kind", "file"]);
  return Object.fromEntries(Object.entries(card).filter(([key, value]) => (table ? key === table : !own.has(key)) && typeof value === "object" && value !== null));
}

export const at = (thing, path) => path.split(".").reduce((one, key) => one?.[key], thing);

// Every number of the cards in one short text: when it changes, the rule has to be tried again.
export function numbersOf(cards) {
  const found = [], walk = (value, path) => { if (typeof value === "number") found.push(`${path}=${value}`); else if (value && typeof value === "object") for (const [key, one] of Object.entries(value)) walk(one, `${path}.${key}`); };
  for (const card of cards) walk(tablesOf(card), card.id);
  return hash(found.sort().join("\n")).slice(0, 12);
}

const FRIENDS = /\b(friends?|together|co-?op|multiplayer|two players|with my (brother|sister|cousins?|class|family)|bạn bè|với (mấy )?(đứa )?bạn|cùng (mấy )?(đứa )?bạn|chơi chung|chơi cùng|nhóm bạn|voi (may )?(dua )?ban|cung (may )?(dua )?ban|choi chung|ban be)(?![\p{L}])/iu;
export const speaksOfFriends = (wish) => FRIENDS.test(String(wish).normalize("NFC"));

export function readCards(root, kitRoot) {
  const folder = join(root, "cards"), cards = [], broken = [];
  const json = (file) => {
    try {
      const value = readJson(join(folder, file));
      if (value && typeof value === "object" && !Array.isArray(value)) return value;
      broken.push({ file: `cards/${file}`, say: "This file holds no card: it has to begin with {." });
    } catch (error) { broken.push({ file: `cards/${file}`, line: error.line || undefined, say: "This file is not valid JSON." }); }
    return null;
  };
  const heart = existsSync(join(folder, "heart.json")) ? json("heart.json") : null;
  for (const [kind, { folder: inside }] of Object.entries(KINDS)) {
    if (!existsSync(join(folder, inside))) continue;
    for (const file of readdirSync(join(folder, inside)).sort()) if (file.endsWith(".json")) { const card = json(`${inside}/${file}`); if (card) cards.push({ ...card, id: file.slice(0, -5), kind, file: `cards/${inside}/${file}` }); }
  }
  const config = readJson(join(root, "rbxkit.json"), {}), kinds = readJson(join(kitRoot, "data", "kinds.json"), {}), page = (() => { try { return readFileSync(join(root, "GAME.md"), "utf8"); } catch { return ""; } })();
  return {
    there: existsSync(folder), heart, cards, broken, shown: readProgress(root).stations,
    wish: config.answers?.wish ?? /^\*\*The wish in the person's own words:\*\*\s*(.+)$/m.exec(page)?.[1] ?? "",
    kind: kinds.kinds?.find((one) => one.id === config.kind) ?? null, foes: kinds.foes ?? {},
  };
}

export const setsOf = (cards) => [...new Set(cards.map((card) => card.set).filter((name) => typeof name === "string" && name.trim()))];
