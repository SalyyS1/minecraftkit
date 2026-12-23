// Plays the whole programme: start, newcomers, forger, returner, crowd, characters. Gives rows for the report and the facts behind them.
//	const played = await playAll(ctx, engine, { fast: false, only: null, ground })
import { cpus } from "node:os";
import { join } from "node:path";
import { readJson } from "../core/files.mjs";
import { abilitiesJob, abilityRows, usesAbilities } from "./abilities.mjs";
import { againRows, crowdRows, errorRows, findRows, forgeRows, startRows, visitRows } from "./judge.mjs";
import { goodbye, sentence, storyOf } from "./story.mjs";
import { job, runJobs, workers } from "./engine.mjs";

export const PARTS = ["start", "newcomer", "forger", "abilities", "returner", "crowd", "characters"];
const FAST = 11; // seconds of the clock on the wall that rbx play --fast gives to everything after the start; what is not ready then is "skipped"
export const players = (ctx) => readJson(join(ctx.kit.root, "data", "players.json"));

// The same newcomer six times with other dice: one lucky visit proves little.
export function visitJobs(ctx, { ground, seconds, count, character, fps }) {
  return Array.from({ length: count }, (_, i) => {
    const phone = character.device === "phone" ? i % 3 !== 2 : i % 3 === 2 && count > 2; // newcomers come with both, two of three on a phone
    return { ...job(ctx.project, { id: `${character.id}-${i + 1}`, what: "visit", seconds: seconds + 12, ground, phone, ...(fps ? { fps } : {}), context: { Length: seconds, Character: { ...character, seed: i + 1, device: phone ? "phone" : "desktop" } } }), phone, seed: i + 1, character };
  });
}

// A big world costs the test engine many times more than a small one, and computers differ. The start shows what one second costs here; when
// the whole programme would take longer than `budget` seconds, fewer newcomers come and the others stay shorter. The report says so.
async function fit(start, { count, seconds, cast, budget }) {
  const pace = Math.max(0.004, ((start.wall ?? 1) - 0.4) / Math.max(1, start.duration || 1)), lanes = await workers(Array(8));
  const visits = count * seconds + (cast ? cast.players.reduce((sum, one) => sum + one.minutes * 60, 0) + 200 : 0), needs = (visits * pace * 1.8 * 1.3) / lanes, share = Math.min(1, budget / needs);
  return { share, count: Math.max(Math.min(count, 3), Math.round(count * Math.sqrt(share))), seconds: share < 0.35 ? Math.max(65, Math.round(seconds * 0.67)) : seconds, others: Math.max(0.4, share), pace, lanes, needs };
}

// onVisits(stories) is called as soon as the newcomers are back, so that pictures can be drawn while the crowd still runs.
export async function playAll(ctx, engine, { fast = false, only = null, ground = null, long = false, seconds: wanted, onVisits = async () => ({ pictures: [], rows: [] }) } = {}) {
  const wants = (part) => !only || only.includes(part), { project } = ctx, cast = players(ctx), kind = project.config.kind;
  const rows = [], raw = {};

  // The start alone first: when it is broken, everything else only repeats the same mistake.
  const first = [job(project, { id: "start", what: "start", seconds: fast ? 8 : 12, ground })];
  if (wants("returner") && !fast) first.push(job(project, { id: "first", what: "again", seconds: 320, side: "server", fps: 30, live: true, ground, context: { Phase: "first" } }));
  const [start, again] = await runJobs(ctx, engine, first, { limit: fast ? 12 : 40 });
  raw.start = start;
  const dead = (start.broken && !start.late) || start.errors.some((row) => row.side === "server");

  const full = { count: fast ? 3 : 6, seconds: wanted ?? (fast ? 70 : 185) };
  // One newcomer who has time shows more than three who are cut off. A second of a visit costs about 2.5 times a second of standing still.
  const costs = full.seconds * Math.max(0.01, ((start.wall ?? 1) - 0.4) / Math.max(1, start.duration || 1)) * 2.5;
  if (fast && !wanted) full.few = Math.max(1, Math.min(full.count, Math.floor(((await workers(Array(4))) * (FAST - 2)) / costs)));
  const plan = fast && !wanted ? { count: full.few, seconds: full.seconds, share: 1, others: 1 } : long || wanted ? { ...full, share: 1, others: 1 } : await fit(start, { ...full, cast: wants("characters") && !fast ? cast : null, budget: 45 }), { seconds } = plan;
  if (plan.count < full.count || seconds < full.seconds || (plan.others < 0.95 && !fast)) rows.push({ group: "start", name: "shorter than usual", state: "skipped", say: `This world is heavy for the test engine on this computer, so ${plan.count === full.count ? "everybody" : `${plan.count} instead of ${full.count} newcomers played and everybody`} stayed shorter.`, do: fast ? "rbx play without --fast gives everybody more time." : "rbx play --long plays everything in full length." });
  const jobs = [], many = new Map();
  if (wants("newcomer")) jobs.push(...visitJobs(ctx, { ground, seconds, count: plan.count, character: cast.newcomer, fps: fast ? 30 : undefined }));
  if (wants("forger")) jobs.push(job(project, { id: "forger", what: "forge", seconds: fast ? 260 : 500, ground, context: {} }));
  const abilities = wants("abilities") && usesAbilities(project);
  if (abilities) jobs.push(abilitiesJob(project, cast, { ground }));
  if (wants("returner") && again) {
    const stores = (phase) => again.facts.find((row) => row.kind === "stores" && row.phase === phase)?.data;
    const closed = stores("closed"), open = stores("open");
    const later = (id, data, time) => jobs.push(job(project, { id, what: "again", seconds: time, side: "server", fps: 30, live: true, ground, data: { dataStores: data }, context: { Phase: id } }));
    if (closed && Object.keys(closed).length) later("other", closed, 130), later("broken", closed, 200), later("unsaved", closed, 200);
    if (open && Object.keys(open).length) later("locked", open, 160);
  }
  if (wants("crowd")) {
    const crowd = (count, whole, seed, index = "") => { const time = Math.max(35, Math.round(whole * (whole > 60 ? plan.others : 1))), id = `crowd-${count}${index}`; many.set(id, count); jobs.push(job(project, { id, what: "crowd", seconds: time + 90, side: "server", fps: 30, ground, context: { Many: count, Length: time, Seed: seed } })); };
    if (fast) crowd(8, 40, 7);
    else {
      crowd(2, 300, 5), crowd(8, 300, 7);
      // Thirty bodies cost time. With enough processors three servers of 100 seconds run side by side instead of one of 300.
      if (long || cpus().length < 4) crowd(30, long ? 300 : 120, 11);
      else for (const [i, seed] of [11, 12, 13].entries()) crowd(30, 100, seed, `-${"abc"[i]}`);
    }
  }
  const lengthOf = (one) => Math.max(75, Math.round(one.minutes * 60 * plan.others));
  if (wants("characters") && !fast) {
    for (const one of cast.players) jobs.push({ ...job(project, { id: one.id, what: "visit", seconds: lengthOf(one) + 12, ground, phone: one.device === "phone", players: [one.name], context: { Length: lengthOf(one), Character: { ...one, seed: 3 } } }), character: one });
    const [mia, leo] = cast.friends;
    jobs.push({ ...job(project, { id: "friends", what: "visit", seconds: 100, ground, players: [mia.name, leo.name], context: { Length: 90, Characters: { [mia.name]: { ...mia, seed: 5 }, [leo.name]: { ...leo, seed: 6 } } } }), friends: cast.friends });
  }
  const heavy = (one) => !fast && (one.id.startsWith("crowd") || one.id === "friends"), results = new Map();
  const play = async (list, limit) => { for (const one of list.length ? await runJobs(ctx, engine, list, { limit, queue: fast }) : []) results.set(one.id, one), (raw[one.id] = one); };
  const skip = dead && only === null;
  // The short ones first: they leave their lane to a visit.
  if (!skip) await play(jobs.filter((one) => !heavy(one)).sort((a, b) => (fast ? (a.what === "visit") - (b.what === "visit") : 0)), fast ? FAST : 100);
  const visits = jobs.filter((one) => one.what === "visit" && one.character?.id === "newcomer").map((one) => results.get(one.id)).filter(Boolean);
  const stories = visits.map((result) => { const from = jobs.find((one) => one.id === result.id); return { ...storyOf(result, { who: "Player", seconds }), id: result.id, seed: from.seed, phone: from.phone, args: from.args }; });
  // The biggest crowd first, so that nobody waits for it at the end.
  const [film] = await Promise.all([skip ? { pictures: [], rows: [] } : onVisits(stories), skip ? null : play(jobs.filter(heavy).sort((a, b) => (many.get(b.id) ?? 9) - (many.get(a.id) ?? 9)), long ? 280 : fast ? FAST : 115)]);
  if (wants("start") || dead) rows.push(...startRows(project.root, start, stories));
  if (dead && only === null) {
    rows.push({ group: "newcomer", name: "not played", state: "skipped", say: "Nobody could play, because the game does not start.", do: "Repair the lines above and run rbx play again." });
    return { rows, stories: [], raw, characters: [], seconds, pictures: [] };
  }
  if (wants("newcomer")) rows.push(...errorRows(project.root, visits, "newcomer", 5), ...visitRows(stories, { seconds, kind }));
  if (wants("forger")) rows.push(...forgeRows(project.root, results.get("forger")));
  if (abilities) rows.push(...abilityRows(project.root, results.get("abilities")));
  else if (only?.includes("abilities")) rows.push({ group: "abilities", name: "abilities", state: "skipped", say: "This game has no abilities: no script of its own uses ServerScriptService/Kit/Abilities.", do: "references/abilities.md shows how one is made." });
  if (wants("returner") && again) rows.push(...againRows(project.root, { first: again, other: results.get("other"), broken: results.get("broken"), unsaved: results.get("unsaved"), locked: results.get("locked") }));
  if (wants("crowd")) rows.push(...crowdRows(project.root, [...many].map(([id, count]) => ({ ...results.get(id), many: count }))));

  const characters = [];
  if (wants("characters") && !fast) {
    for (const one of cast.players) {
      const result = results.get(one.id), story = storyOf(result, { who: one.name, seconds: lengthOf(one) });
      characters.push({ character: one, story, say: goodbye(story, one) });
    }
    const both = results.get("friends"), pair = cast.friends.map((one) => ({ character: one, story: storyOf(both, { who: one.name, seconds: 90 }) }));
    characters.push(...pair.map((row) => ({ ...row, say: goodbye(row.story, row.character) })));
    const troubles = errorRows(project.root, [...cast.players.map((one) => results.get(one.id)), both], "characters", 4);
    rows.push(...troubles);
    for (const row of characters) {
      const { story, character } = row, early = story.why === "bored" && story.until < 90;
      rows.push({ group: "characters", name: character.name, state: story.late ? "skipped" : story.broken ? "bad" : early ? "look" : "ok", say: row.say, ...(early ? { do: story.gaps[0] ? `Look at second ${Math.round(story.gaps[0].from)} of this visit: what could come there?` : "" } : {}) });
    }
    // What only one of them met is worth more than what all newcomers have met already.
    const known = new Set(rows.map((row) => row.name + row.say.slice(0, 40)));
    rows.push(...findRows(characters.map((row) => ({ ...row.story, seed: 0 })), "characters").filter((row) => !known.has(row.name + row.say.slice(0, 40))).slice(0, 4));
  }
  rows.push(...film.rows);
  return { rows, stories, raw, characters, seconds, pictures: film.pictures };
}

export { sentence };
