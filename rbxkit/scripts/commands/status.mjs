import { readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { openIn } from "../lib/cards/judge.mjs";
import { hasCards, setsOf } from "../lib/cards/read.mjs";
import { wholeOf } from "../lib/cards/whole.mjs";
import { commandNames } from "../lib/core/commands.mjs";
import { rowText } from "../lib/core/explain.mjs";
import { gameFiles, newest, stateOf } from "../lib/core/files.mjs";
import { placeState } from "../lib/core/place.mjs";
import { readPlan, readProgress, stationOf, stepOf } from "../lib/core/plan.mjs";
import { faults, holds, readReport } from "../lib/core/report.mjs";
import { ago, listed, plural } from "../lib/core/words.mjs";

const PROOFS = [["make", "made"], ["check", "checked"], ["play", "played"], ["look", "looked at"]];
const small = (text) => text[0].toLowerCase() + text.slice(1);

// Which files were changed after a moment.
function changedAfter(root, at) {
  const time = new Date(at).getTime() + 5;
  return gameFiles(root).filter((file) => { try { return statSync(join(root, file)).mtimeMs > time; } catch { return false; } });
}

// The one next step of a game with cards. Only three times the person is asked: which picture, play it, is this your game.
function stationStep({ station, done }, { game, findings, passed, world }) {
  const says = { picture: "which picture it is", action: "how often he played, and that he said \"again\"", corner: "that this is his game", numbers: "who played it to the end, and where it was too much", show: "that it is out" }[station.id], write = `Then write "- ${station.id}: ${says}" under Shown in PROGRESS.md`, bad = findings.find((row) => row.state === "bad");
  if (done) return { do: "one new set for the next update, its cards first", why: "all stations are behind you", who: "assistant" };
  if (bad && station.id !== "show") return { do: `repair ${rowText(bad)}`, why: "a card says something that is not so", who: "assistant" };
  if (station.id === "action" && !game.heart?.needed) return { do: "let one test player keep the rule and one ignore it, then rbx cards rule", why: "a rule one can ignore is no game, and this is worth more than all other checks", who: "assistant" };
  if (station.id === "numbers" && findings.some((row) => row.rule === "rule-untried")) return { do: "try the rule again with the new numbers: rbx cards rule", why: "numbers of the cards have changed since", who: "assistant" };
  if (["picture", "action", "corner", "numbers"].includes(station.id)) return { do: `the person: ${small(station.person)}`, why: `to go on: ${small(station.gate)} ${write}`, who: "person" };
  if (station.id === "sets") { const set = setsOf(game.cards).find((one) => openIn(game, one, world).length > 0), [row] = openIn(game, set, world); return { do: `finish the set "${set}", first ${row.id}: ${row.say}`, why: `the next set begins when this one is closed: rbx cards close ${set}`, who: "assistant" }; }
  if (station.id === "show") return { do: passed.has("sets") ? "rbx cards release, then rbx ship" : "rbx cards release", why: `to go on: ${small(station.gate)} ${write}`, who: "assistant and person" };
  return { do: small(station.assistant), why: `to go on: ${small(station.gate)}`, who: "assistant" };
}

export default {
  name: "status",
  summary: "where the game stands, what is proven, and the one next step",
  help: `rbx status      where the project stands in the day plan, what was proven last and whether it still counts, and exactly one next step
A proof counts only for the files it was made with: after a change it says "not checked since".
The day comes from PROGRESS.md in the project. The assistant keeps that file:
  Day: 4                         the step of the plan (data/day-plan.json has all of them)
  ## Shown                       - day 3: Lan chose the fast jump (2026-12-24)       what was shown, with a day
  ## Open                        - the coins make no sound yet
A game with cards (rbx cards) goes by stations: picture, action, first set, corner, sets, numbers, show. What the person has said:
  ## Shown                       - action: Lan played nine times and said "again" (2026-12-24)       also picture, corner, numbers, show
First set and sets are counted from the cards, and the action also needs rbx cards rule: is the rule needed?
rbx status --plan      all steps of the plan, station by station`,
  async run(args, ctx) {
    const { plan: all } = ctx.options(args, { flags: ["plan"] }), plan = readPlan(ctx.kit.root);
    if (all) {
      const at = ctx.hasProject ? readProgress(ctx.project.root) : null;
      const cards = ctx.hasProject && hasCards(ctx.project.root) ? stationOf(plan, wholeOf(ctx.project, ctx.kit.root).passed) : null;
      for (const one of plan.stations) { const mine = plan.days.filter((day) => day.station === one.id); ctx.say(`${cards ? (one === cards.station ? "> " : "  ") : ""}${one.title}: to go on: ${one.gate} (days ${mine[0].day} to ${mine.at(-1).to ?? mine.at(-1).day})`); }
      ctx.say("Day by day:");
      ctx.table(plan.days.map((step) => [at && at.day >= step.day && at.day <= (step.to ?? step.day) ? ">" : at?.shown.has(step.day) ? "x" : " ", step.to ? `${step.day} to ${step.to}` : step.day, step.title, `to go on: ${step.gate}`]));
      ctx.answer({ ok: true, stations: plan.stations, days: plan.days, questions: plan.questions });
      return 0;
    }
    const { root, config } = ctx.project, progress = readProgress(root), report = readReport(root), now = stateOf(root), place = placeState(ctx.project);
    const { step, together, next: after, from, to } = stepOf(plan, progress.day, progress.size), known = commandNames();

    // A game with cards stands at a station, which is counted from the cards and from what the person has said.
    const whole = hasCards(root) ? wholeOf(ctx.project, ctx.kit.root) : null, way = whole && stationOf(plan, whole.passed);

    const proofs = PROOFS.map(([name, word]) => {
      const entry = report[name];
      if (!entry) return { name, word, state: "none", say: "not yet" };
      const counts = entry.state === now, later = counts ? [] : changedAfter(root, entry.at), fine = holds(entry), bad = faults(entry), eyes = (entry.rows ?? []).filter((row) => row.state === "look").length, skipped = (entry.rows ?? []).filter((row) => row.state === "skipped").length;
      const say = fine ? `${ago(entry.at)}, ${name === "make" ? "fine" : eyes > 0 ? `nothing to repair, ${plural(eyes, "thing")} to look at` : "nothing wrong"}${skipped > 0 ? `, ${plural(skipped, "step")} skipped` : ""}` : `${ago(entry.at)}, ${bad.length > 0 ? `${plural(bad.length, "fault")}` : "it failed"}`;
      return { name, word, at: entry.at, ok: fine, state: fine ? (counts ? "proven" : "old") : "failed", counts, say: counts ? say : `${say}. Not ${word} since: ${later.length > 0 ? `${listed(later.slice(0, 2))}${later.length > 2 ? ` and ${later.length - 2} more` : ""} changed` : "files were changed"}`, bad: bad[0] };
    });
    const of = Object.fromEntries(proofs.map((proof) => [proof.name, proof]));

    // Exactly one next step: the first thing in this order that is not in order.
    const missing = ["lune", "rojo"].filter((name) => !ctx.tools.find(name));
    const game = (() => { try { return readFileSync(join(root, "GAME.md"), "utf8"); } catch { return ""; } })();
    const wanted = new Set(["check", ...(way ? way.station.proof : together.flatMap((one) => one.proof ?? []))]);
    const open = together.filter((one) => !progress.shown.has(one.day));
    const next = (() => {
      if (missing.length > 0) return { do: "rbx doctor --fix", why: `${listed(missing)} ${missing.length === 1 ? "is" : "are"} missing on this computer`, who: "assistant" };
      if (of.make.state === "failed" && of.make.counts) return { do: `repair ${of.make.bad ? rowText(of.make.bad) : "what rbx make names"}`, why: "the place could not be made", who: "assistant" };
      if (!place.fits) return { do: "rbx make", why: of.make.state === "none" ? "the place was never made" : "files were changed after the last make", who: "assistant" };
      for (const name of ["check", "play", "look"]) {
        if (!known.includes(name) || !wanted.has(name)) continue;
        const proof = of[name];
        if (proof.state === "failed") return proof.counts ? { do: proof.bad ? `repair ${rowText(proof.bad)}` : `rbx ${name}`, why: `rbx ${name} found faults`, who: "assistant" } : { do: `rbx ${name}`, why: `it had found faults, and files were changed since`, who: "assistant" };
        if (proof.state !== "proven") return { do: `rbx ${name}${name === "look" ? ", then look at the pictures yourself" : ""}`, why: proof.state === "none" ? `the game was never ${proof.word}` : `not ${proof.word} since the last change`, who: "assistant" };
      }
      if (way) return stationStep(way, whole);
      if (!game) return { do: "write GAME.md: the game in one page", why: "without it every new conversation guesses", who: "assistant" };
      if (progress.day <= 1 && /\(open\)/.test(game)) return { do: "ask the person the open questions of GAME.md, one after the other, each with a suggestion", why: "GAME.md still has open lines", who: "assistant and person" };
      if (open.length > 0) return { do: `the person: ${small(open[0].person)}`, why: `to go on, this must be shown: ${small(open[0].gate)} Then write "- day ${open[0].day}: what was seen" under Shown in PROGRESS.md`, who: "person" };
      if (after) return { do: `go on to day ${after.day}, "${after.title}": ${small(after.assistant)}`, why: `day ${from === to ? from : `${from} to ${to}`} is shown. Write "Day: ${after.day}" into PROGRESS.md`, who: "assistant" };
      return { do: "decide with the person: go on with small updates, or keep the good parts for the next game", why: "the plan is at its end", who: "person" };
    })();

    const change = newest(root);
    if (way) ctx.say(`${config.title ?? config.name}: station ${plan.stations.indexOf(way.station) + 1} of ${plan.stations.length}, ${way.station.title}${way.done ? ", and all of them are behind you" : ""}.`);
    else ctx.say(`${config.title ?? config.name}: day ${from === to ? from : `${from} to ${to}`} of the plan, ${listed(together.map((one) => one.title))}.${progress.there ? "" : " (There is no PROGRESS.md yet, so this counts as day 0.)"}`);
    ctx.table(proofs.filter((proof) => proof.name === "make" || known.includes(proof.name) || proof.at).map((proof) => [proof.word, proof.say]));
    if (change.time > 0) ctx.say(`Last change: ${change.name}, ${ago(change.time)}.`);
    if (progress.open.length > 0) ctx.say(`Still open: ${progress.open.slice(0, 4).join("; ")}${progress.open.length > 4 ? `; and ${progress.open.length - 4} more` : ""}.`);
    if (way) for (const set of setsOf(whole.game.cards)) { const left = new Set(openIn(whole.game, set, whole.world).map((row) => row.id)).size; ctx.say(`Set "${set}": ${left ? `${plural(left, "card")} not finished` : "finished"}.`); }
    if (way) ctx.say(`To go on: ${way.station.gate}`);
    else for (const one of together) ctx.say(`${progress.shown.has(one.day) ? "Shown" : "To go on"}: ${one.gate}`);
    ctx.say(`Next: ${next.do}`);
    ctx.say(`Because ${next.why}.`.replace(/\.\.$/, "."));
    ctx.answer({ ok: true, name: config.name, day: progress.day, size: progress.size, ...(way ? { station: way.station.id, passed: [...whole.passed] } : {}), steps: together.map(({ day, to: end, title, assistant, person, gate }) => ({ day, ...(end ? { to: end } : {}), title, assistant, person, gate, shown: progress.shown.has(day) })), proofs, open: progress.open, next });
    return 0;
  },
};
