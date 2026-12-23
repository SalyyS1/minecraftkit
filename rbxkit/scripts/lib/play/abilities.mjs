// The part "abilities" of rbx play: every ability of the game, used by one player while a second one watches.
//	if (usesAbilities(project)) jobs.push(abilitiesJob(project, cast, { ground }))      rows.push(...abilityRows(project.root, result))
import { readFileSync } from "node:fs";
import { walk } from "../core/files.mjs";
import { job } from "./engine.mjs";
import { errorRow, errorRows } from "./judge.mjs";

const LENGTH = 75;

export const usesAbilities = (project) => walk(project.path("src")).some((file) => file.endsWith(".luau") && !/(^|\/)Kit\//.test(file.replaceAll("\\", "/")) && /ServerScriptService\/Kit\/Abilities\b/.test(readFileSync(project.path("src", file), "utf8")));

export function abilitiesJob(project, cast, { ground } = {}) {
  const [hands, eyes] = cast.friends;
  return job(project, { id: "abilities", what: "abilities", seconds: LENGTH + 40, ground, players: [hands.name, eyes.name], context: { Length: LENGTH, Hands: hands.name } });
}

const seconds = (value) => `${(Math.round(value * 100) / 100).toString()} s`;

export function abilityRows(root, result) {
  const group = "abilities", facts = (result?.facts ?? []).filter((row) => row.kind === "ability"), end = facts.find((row) => row.how === "end"), of = (how, id) => facts.filter((row) => row.how === how && row.id === id);
  if (facts.some((row) => row.how === "none")) return [{ group, name: "abilities", state: "look", say: "The game loads Kit/Abilities, but no ability has a button and a deed, so nothing could be tried.", do: "Give the card a `button` and Abilities.start a deed with the same name." }];
  if (!end && result?.late) return [{ group, name: "abilities", state: "skipped", say: `The abilities were not all tried: ${result.broken}.`, do: "Nothing is wrong with the game because of this. Run it alone: rbx play --only abilities." }];
  if (!end) return [...(result?.errors ?? []).slice(0, 4).map((row) => errorRow(root, row, group)), { group, name: "abilities", state: result?.errors?.length ? "skipped" : "bad", say: `The test of the abilities did not finish${result?.broken ? `: ${result.broken}` : ""}.`, do: "Repair the start of the game first, then run it again." }];
  const rows = [], names = Object.entries(end.names).sort(([a], [b]) => (a < b ? -1 : 1));
  for (const [id, name] of names) {
    const bad = (what, say, repair) => rows.push({ group, name: `${id}: ${what}`, state: "bad", say: `${name}: ${say}`, do: repair }), look = (what, say, repair) => rows.push({ group, name: `${id}: ${what}`, state: "look", say: `${name}: ${say}`, do: repair });
    const [without] = of("without", id), [right] = of("right", id), [hammer] = of("hammer", id), [never] = of("never", id), [error] = of("error", id), before = rows.length;
    if (error) rows.push({ ...errorRow(root, { text: error.words, side: "server" }, group), name: `${id}: error` });
    if (without?.count > 0) bad("without", `it worked ${without.count} times for a player who may not use it.`, "Ask in `may` for what he needs. It is asked at the press and again at the moment.");
    if (without?.gain?.length > 0) bad("gain", `a hundred forged wishes brought him something: ${without.gain.join(", ")}.`, "Give nothing in `may`: it only answers. Everything that is given or paid belongs into `go`.");
    if (without && !without.count && !/ /.test(without.why ?? "")) look("no reason", "it is refused, and the player does not hear why.", 'Give a sentence as second value of `may`: return false, "You carry nothing."');
    if (hammer?.count > hammer?.most) bad("clock", `a hundred wishes in two and a half seconds made it happen ${hammer.count} times; its times allow ${hammer.most}.`, "Do the deed only in `go` of Abilities.start, not in a message of your own.");
    if (right?.early > 0) bad("too early", "used again before its time was over, it worked.", "Do the deed only in `go` of Abilities.start, not in a message of your own.");
    if (never) {
      look("not tried", never.late ? "the time was over before it was its turn." : `nobody could use it, wherever he stood${never.why ? ` ("${never.why}")` : ""}.`, "When it needs a special moment, give the deed a function `try = function(player) ... end` that makes this moment; only rbx play calls it.");
      continue;
    }
    const seen = of("saw", id), sign = seen.find((row) => row.what === "sign"), go = seen.find((row) => row.what === "go");
    if (!sign) bad("sign", "the second player, who stands beside, sees nothing of it.", "Start Kit/Client/Abilities on the device with the same cards.");
    else if (go && right.go - right.sign > 0.05 && go.at - sign.at < (right.go - right.sign) / 2) bad("sign", `the second player sees the sign only ${seconds(Math.max(0, go.at - sign.at))} before it lands.`, "Nothing may wait between the press and the sign; look for a waiting function in `may`.");
    if (rows.length > before && rows.slice(before).some((row) => row.state === "bad")) continue;
    const tell = right.go - right.sign, tried = ["again too early", without ? `without what it needs${/ /.test(without.why ?? "") ? ` ("${without.why}")` : ""}` : null, without || hammer ? "a hundred times forged" : null].filter(Boolean);
    rows.push({ group, name: id, state: "ok", say: `${name}: works${tell > 0.02 ? `, the second player sees it ${seconds(tell)} before` : ", the second player sees it"}${right.hits ? `, meets ${right.hits}` : ""}.${tried.length ? ` ${tried.join(", ").replace(/^./, (one) => one.toUpperCase())}: nothing happened.` : ""}` });
  }
  const known = new Set(facts.filter((row) => row.how === "error").map((row) => row.words.slice(0, 60)));
  rows.push(...errorRows(root, [{ ...result, errors: (result.errors ?? []).filter((one) => ![...known].some((text) => one.text.includes(text.slice(0, 40)))) }], group, 3));
  return rows;
}
