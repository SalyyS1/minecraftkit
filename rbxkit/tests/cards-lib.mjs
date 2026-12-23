// A small whole game on cards for the tests cards-* and check-*: Lantern Harbour. Every card is finished, the action was played, the rule
// was tried, and everything stands in the place.   harbour((cards) => { delete cards.lantern.see; })   puts one mistake into it.
//   -> { files, config, place }      as check-lib.mjs takes it; files alone make a project of cards for a real folder
import { KINDS, numbersOf } from "../scripts/lib/cards/read.mjs";
import { part } from "./check-lib.mjs";

const card = (kind, name, without, see, needs, more = {}) => ({ kind, card: { name, set: "the harbour", without, see, needs, make: [], ...more } });
export const WISH = "a harbour game with my friends";

function clean() {
  return {
    heart: {
      rule: { cannot: "A lantern burns only while somebody holds its rope.", fails: "The boat behind it turns away and does not come back tonight.", friend: "He holds one rope while the other one climbs." },
      do: "You climb to a lantern, light it, and hold the rope until the boat is in.",
      place: "a harbour of steep steps, half under water", whose: "Pell's, who has two hands and nine lanterns", wrong: "The tide has eaten the lamp house, and the boats come home in the dark.",
      needed: { of: "boats", keeps: 9, ignores: 2 },
    },
    lantern: card("thing", "Lantern", "a boat would not know where the steps are", "a glass box on a pole, soot on one side, a rope hangs from it", ["rule"], { lantern: { burns: 20 } }),
    rope: card("thing", "Rope", "you could light all nine and go home", "wet, thick, a red rag at the height of a hand", ["lantern", "friend"]),
    boat: card("foe", "Night Boat", "it would not matter how long you hold on", "low, no light on board, somebody whistles", ["lantern"], { foe: { every: 30, warns: 6, reach: 8, hits: "whoever stands on the lowest step is wet and has to climb again" }, lines: { near: "Hold it! Hold it!" } }),
    fish: card("thing", "Smoked Fish", "a boat that came home would leave nothing on the steps for you", "wrapped in newspaper, still warm", ["boat"], { fish: { gives: 1 } }),
    climb: card("ability", "Climb", "every lantern would be reached at the same speed", "both hands on the pole, feet wrapped round it", ["lantern"], { ability: { button: "Climb", time: { tell: 0.2, active: 1.5, rest: 0.3 }, shape: { kind: "target", reach: 5 }, does: [{ to: "yourself", what: "up to the glass" }], cost: [{ what: "both hands are busy", seconds: 1.5 }], show: { tell: {}, land: { sound: "wood" }, fail: "the pole is wet, he slides down" }, card: "Both hands are busy for {cost.0.seconds} seconds.", first: "Hold to climb." } }),
    pell: card("person", "Old Pell", "you would not hear which boat is still out", "small, yellow coat, holds a list under his hat", ["boat"], { wants: "nine boats in the morning", lines: { first: "Seven are out. Eight with my brother." } }),
    quay: card("place", "Harbour Steps", "one lantern would be as far away as the other", "steps that go down into black water", ["lantern"]),
    edge: card("screen", "At the edge", "with your back to the sea you would miss a boat", "a small boat for each one that is out", ["boat"], { screen: { words: ["Climb"], states: { none: "all are home" } } }),
    whistle: card("sound", "Whistle", "in the fog you would not know from which side it comes", "two notes, the second one higher", ["boat"], { sound: { play: "wood" } }),
  };
}

export function harbour(change = () => {}, { progress = "## Shown\n- picture: Lan took the second one\n- action: Lan played nine times and said \"again\"\n", place, wish = WISH, kind = "obby", keepNumbers = false } = {}) {
  const all = clean(), cards = { heart: all.heart, ...Object.fromEntries(Object.entries(all).filter(([id]) => id !== "heart").map(([id, one]) => [id, one.card])) }, kinds = Object.fromEntries(Object.entries(all).map(([id, one]) => [id, one.kind]));
  const numbers = () => numbersOf(Object.entries(cards).filter(([id, one]) => id !== "heart" && one).map(([id, one]) => ({ ...one, id, kind: kinds[id] })));
  const before = numbers();
  change(cards, kinds);
  if (cards.heart?.needed && !cards.heart.needed.numbers) cards.heart.needed.numbers = keepNumbers ? before : numbers();
  const files = { "PROGRESS.md": `# Progress\n\n${progress}` };
  for (const [id, one] of Object.entries(cards)) if (one) files[id === "heart" ? "cards/heart.json" : `cards/${KINDS[kinds[id]].folder}/${id}.json`] = typeof one === "string" ? one : JSON.stringify(one, null, 2);
  const things = [["Lantern", {}], ["Rope", {}], ["Smoked Fish", {}], ["Harbour Steps", {}], ["Old Pell", { $tags: ["Npc"] }]].map(([Name, more], i) => part({ Name, CFrame: [i * 9 - 18, 5, 0], ...more }));
  return { files, config: { kind, answers: { wish } }, place: { Workspace: place ? place(things) : things } };
}
