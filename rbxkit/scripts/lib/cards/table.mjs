// What the game reads of its cards: src/ReplicatedStorage/Shared/Config/Cards.luau, written by rbx make.
//   return { people = { bram = { name, lines, pose } }, foes = { potling = { name, life, speed, size, … } }, things = { ["nail-tower"] = { name, tower = {…} } },
//            abilities = { slam = { name, button, time, shape, does, cost, show, icon, card, first } }, screens = {…}, sounds = { bell = "door" } }
// Every device can read this file. So reasons, wishes, stand-ins and what a foe does to whom it catches stay in cards/.
import { Raw, toLuau } from "../core/luau.mjs";
import { KINDS, empty, tablesOf } from "./read.mjs";

export const HEAD = "--!strict\n-- Written by rbx make from the folder cards/. Change a card, not this file.\n";
const vector = (value) => (Array.isArray(value) && value.length === 3 && value.every((one) => typeof one === "number") ? new Raw(`Vector3.new(${value.join(", ")})`) : value);

function entryOf(card, { kind, foes }) {
  const { name, lines, pose } = card, tables = tablesOf(card);
  if (card.kind === "sound") return card.sound?.play;
  if (card.kind === "person") return { name, lines, pose };
  if (card.kind === "thing") return empty(tables) ? null : { name, ...tables };
  if (card.kind === "foe") {
    const { as, ...table } = card.foe ?? {}, fields = foes[as ?? kind?.foe]?.fields ?? {};
    const own = Object.entries(table).filter(([field]) => !fields[field]?.words).map(([field, value]) => [field, field === "size" ? vector(value) : fields[field]?.cards ? [value].flat() : value]);
    return { name, ...Object.fromEntries(own), ...(empty(lines) ? {} : { lines }) };
  }
  if (card.kind === "ability" || card.kind === "screen") return { name, ...tables[card.kind] };
  return null; // a place is made in world/, nothing is read from its card
}

// Text of the file, or null when no card holds anything a game reads.
export function cardsLuau(game) {
  const all = {};
  for (const [kind, { folder }] of Object.entries(KINDS)) {
    const rows = game.cards.filter((card) => card.kind === kind).map((card) => [card.id, entryOf(card, game)]).filter(([, entry]) => !empty(entry));
    if (rows.length) all[folder] = Object.fromEntries(rows);
  }
  return empty(all) ? null : `${HEAD}return ${toLuau(Object.fromEntries(Object.values(KINDS).filter(({ folder }) => folder !== "places").map(({ folder }) => [folder, all[folder] ?? {}])))}\n`;
}
