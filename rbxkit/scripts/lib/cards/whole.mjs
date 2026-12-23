// The cards of a project, read and judged in one call, together with the finished place when it fits the files.
//   const { game, findings, world, passed } = wholeOf(ctx.project, ctx.kit.root, { release: false })
//   const { ok, bad, open, missing } = releaseOf(ctx.project, ctx.kit.root)      what keeps the game back; ok for a game without cards
// world is null when there is no place, or an old one: then nothing is said about what stands in it.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { readPlace } from "../check/place/read.mjs";
import { filesBelow } from "../check/project.mjs";
import { placeState } from "../core/place.mjs";
import { judge, knownNames, openIn, passedStations, worldOf } from "./judge.mjs";
import { hasCards, readCards, setsOf } from "./read.mjs";

function worldFrom({ root, place }) {
  const state = placeState({ root, place });
  if (!state.exists || (state.made && !state.fits)) return null;
  try {
    const units = filesBelow(root, "src").map((file) => ({ file, kit: /(^|\/)Kit\//.test(file), text: readFileSync(join(root, file), "utf8") })), world = worldOf(readPlace(place), units);
    return world.names.size > 0 ? world : null;
  } catch { return null; } // rbx check says what is wrong with the place
}

export function wholeOf(project, kitRoot, { release = false } = {}) {
  const game = readCards(project.root, kitRoot), world = worldFrom(project), findings = judge(game, { known: knownNames(kitRoot), world, release });
  return { game, world, findings, passed: passedStations(game, findings, world) };
}

const PEOPLE = [["action", "Nobody has said \"again\" to the action."], ["corner", "Nobody has said that the corner is his game."], ["numbers", "Nobody has played it from the start while somebody sat beside him, with the numbers of now: this is not felt by anybody."]];
export function releaseOf(project, kitRoot) {
  if (!hasCards(project.root)) return { ok: true, there: false, bad: [], open: [], missing: [], world: true };
  const { game, findings, world, passed } = wholeOf(project, kitRoot, { release: true });
  const open = setsOf(game.cards).flatMap((set) => openIn(game, set, world).map((row) => ({ ...row, set }))), missing = PEOPLE.filter(([station]) => !passed.has(station)).map(([station, say]) => ({ station, say }));
  const bad = findings.filter((row) => row.state === "bad" && !["stand-in", "card-nowhere"].includes(row.rule)); // those two are said card by card in open
  return { ok: !bad.length && !open.length && !missing.length && Boolean(world), there: true, bad, open, missing, world: Boolean(world) };
}
