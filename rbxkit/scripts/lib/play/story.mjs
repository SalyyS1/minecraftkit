// Turns the facts of one visit into a story with a clock: first movement, first reward, first purchase, first moment of not knowing,
// the longest time without anything new, and what the player has after 60 and 180 seconds.
//	const story = storyOf(result, { seconds: 180 })      result comes from engine.mjs, only facts of the player `who` are used
// The clock starts when the body of the player stands in the world. Loading on a real phone comes on top and is not measured here.

import { ENOUGH } from "./engine.mjs";

const round = (value, digits = 0) => Math.round(value * 10 ** digits) / 10 ** digits;
const goods = (change) => change.kind === "goods";

// What he owns at a moment, by plain name: { coins: 35, boots: true }
function purseAt(owns, time) {
  const purse = {};
  for (const row of owns) if (row.time <= time) for (const change of row.changes) if (goods(change) || change.kind === "word") purse[change.name] = change.new;
  return purse;
}

export function purseWords(purse) {
  const words = [];
  for (const [name, value] of Object.entries(purse)) {
    if (typeof value === "number" && value !== 0) words.push(`${value} ${name}`);
    else if (value === true) words.push(name);
  }
  return words.slice(0, 5).join(", ");
}

export function storyOf(result, { who, seconds = 180 } = {}) {
  const facts = result.facts.filter((row) => !who || row.who === who || (row.kind === "own" && row.player === who) || (row.kind === "started" && row.side === "server"));
  const born = facts.find((row) => row.kind === "born"); // a visit that a slow computer cut off counts as far as it came
  if (result.late && !(born && result.reached - born.time >= ENOUGH)) return { late: true, broken: result.broken, t0: 0, events: [], steps: [], finds: [], owns: [], later: [], gaps: [] };
  if (!born) return { broken: result.broken ?? (result.failure || "the player never appeared in the world"), t0: 0, events: [], steps: [], finds: [], owns: [], later: [], gaps: [] };
  const t0 = born.time, clock = (time) => round(Math.max(0, time - t0), 1);
  const steps = facts.filter((row) => row.kind === "step"), finds = facts.filter((row) => row.kind === "find"), end = facts.find((row) => row.kind === "end");
  const firstAct = steps[0] ? steps[0].time - (steps[0].took ?? 0) : t0;
  // Start money and things that everybody gets while the save opens are no reward.
  const owns = facts.filter((row) => row.kind === "own"), later = owns.filter((row) => row.time > Math.max(firstAct, t0 + 0.3));
  const events = [];
  const add = (time, what, words, more = {}) => events.push({ at: clock(time), what, words, ...more });

  const moved = facts.find((row) => row.kind === "moved");
  if (moved) add(moved.time, "moved", "first steps");
  let reward = null, purchase = null;
  const joy = new Map();
  for (const row of later) {
    const more = row.changes.filter((change) => goods(change) && change.more > 0), less = row.changes.filter((change) => goods(change) && change.more < 0);
    if (more.length === 0) continue;
    const words = more.map((change) => (typeof change.new === "number" ? `${round(change.more, 2)} ${change.name}` : change.name)).join(", ");
    if (less.length > 0) {
      const paid = less.map((change) => `${round(-change.more, 2)} ${change.name}`).join(", ");
      const got = { at: clock(row.time), words: `${words} for ${paid}` };
      purchase ??= got;
      add(row.time, "bought", got.words);
    } else {
      reward ??= { at: clock(row.time), words };
      const name = more[0].name, times = (joy.get(name) ?? 0) + 1;
      joy.set(name, times);
      // The first coins are news, the tenth is not.
      add(row.time, "got", words, { news: times <= 4 });
    }
  }
  const lost = facts.filter((row) => row.kind === "lost" || row.kind === "found");
  const lostTimes = [];
  for (let i = 0; i < lost.length; i++) if (lost[i].kind === "lost") lostTimes.push({ at: clock(lost[i].time), for: round((lost[i + 1]?.kind === "found" ? lost[i + 1].time : (end?.time ?? result.duration)) - lost[i].time, 1), place: lost[i].at });
  for (const one of lostTimes) events.push({ at: one.at, what: "lost", words: `does not know what to do for ${round(one.for)} seconds` });
  for (const row of facts.filter((one) => one.kind === "died")) add(row.time, "died", "died", { place: row.at });
  const windows = new Map();
  for (const row of steps) {
    if (row.window && !windows.has(row.window)) windows.set(row.window, { at: clock(row.time - row.took), title: row.window }), add(row.time - row.took, "window", `a window: ${row.window}`, { news: true });
    if (row.news >= 1) events.push({ at: clock(row.time - row.took), what: "seen", words: "something new in view", news: true });
    if (row.verb === "use" && row.changed) add(row.time, "used", row.did, { news: false });
  }
  events.sort((a, b) => a.at - b.at);

  // The longest time without anything new. News: a first of its kind, a purchase, a window, a new thing in view.
  const until = clock(end?.time ?? Math.min(result.duration, t0 + seconds));
  const marks = [0, ...events.filter((one) => one.news || one.what === "bought").map((one) => one.at), until].sort((a, b) => a - b);
  const gaps = [];
  for (let i = 1; i < marks.length; i++) if (marks[i] - marks[i - 1] >= 12) gaps.push({ from: marks[i - 1], to: marks[i], for: round(marks[i] - marks[i - 1]) });
  gaps.sort((a, b) => b.for - a.for);
  const opened = steps[0]?.window && steps.findIndex((row) => row.verb !== "wait") === 0 && clock(steps[0].time - steps[0].took) < 5 ? steps[0].window : null;
  const at = (second) => ({ purse: purseAt(owns, t0 + second), doing: steps.filter((row) => clock(row.time) <= second).at(-1)?.did ?? "", will: steps.filter((row) => clock(row.time) <= second).at(-1)?.will ?? null });
  return {
    ...(result.late && !end ? { cut: until } : {}),
    who: who ?? born.who, covered: facts.filter((row) => row.kind === "uncovered").reduce((sum, row) => sum + row.after, 0), t0, born: born.at, until, why: end?.why ?? "cut", steps, finds, owns, later, events, gaps, windows: [...windows.values()], opened, lost: lostTimes,
    moved: moved ? clock(moved.time) : null, reward, purchase, confused: lostTimes[0] ?? null, deaths: end?.deaths ?? 0, will: end?.will ?? null,
    at60: until >= 55 ? at(60) : null, at180: until >= 170 ? at(180) : null, purse: purseAt(owns, Infinity),
  };
}

const s = (value) => `${round(value)} second${round(value) === 1 ? "" : "s"}`;

// One sentence for the owner.
export function sentence(story) {
  if (story.broken) return `The player could not play: ${story.broken}.`;
  const parts = [];
  if (story.reward) parts.push(`after ${s(story.reward.at)} the first reward (${story.reward.words})`);
  else parts.push(`no reward in ${s(story.until)}`);
  if (story.purchase) parts.push(`after ${s(story.purchase.at)} the first purchase (${story.purchase.words})`);
  const gap = story.gaps[0];
  if (gap && gap.for >= 20) parts.push(`from second ${round(gap.from)} to ${round(gap.to)} nothing new`);
  else if (story.until > 30) parts.push("never longer than 20 seconds without something new");
  const text = parts.join(", then ");
  return text[0].toUpperCase() + text.slice(1) + ".";
}

// What a character would say when he closes the game. Made from counted facts, not from an opinion.
export function goodbye(story, character) {
  const name = `${character.name} (${character.title})`;
  if (story.broken) return `${name} could not play: ${story.broken}.`;
  const has = purseWords(story.purse), gap = story.gaps[0];
  const things = has ? `with ${has}` : "with nothing";
  if (story.why === "bored") {
    const reason = !story.reward ? "never got anything" : story.finds.some((one) => one.what.startsWith("dead")) ? `pressed things that did nothing` : gap && gap.for >= 20 ? `had nothing new for ${s(gap.for)}` : "had seen enough";
    return `${name} left after ${s(story.until)} ${things}, because he ${reason}.`.replace("because he", character.name === "Ana" || character.name === "Ida" || character.name === "Mia" ? "because she" : "because he");
  }
  if (story.why === "died too often") return `${name} gave up after ${story.deaths} deaths.`;
  const mood = story.will === null ? "" : story.will >= 70 ? " and wants to go on" : story.will >= 35 ? " and is not sure about going on" : " and is close to leaving";
  return `${name} played ${s(story.until)}, ends ${things}${mood}.`;
}

// What the test players of the last rbx play really earned: { currency, perSecond, visits }. facts: the content of out/play/facts.json.
export function measuredIncome(facts) {
  const sums = new Map(), times = [];
  for (const [id, run] of Object.entries(facts)) {
    if (!/^newcomer-|^visit/.test(id) || !run?.facts) continue;
    const story = storyOf(run, {});
    if (story.broken || story.until < 30) continue;
    times.push(story.until);
    for (const row of story.later) for (const change of row.changes) if (change.kind === "goods" && typeof change.new === "number" && change.more > 0) { const one = sums.get(change.name) ?? { sum: 0, times: 0 }; one.sum += change.more; one.times += 1; sums.set(change.name, one); }
  }
  const best = [...sums].sort((a, b) => b[1].times - a[1].times)[0], seconds = times.reduce((a, b) => a + b, 0);
  return best && seconds > 0 ? { currency: best[0], perSecond: best[1].sum / seconds, visits: times.length } : null;
}

export const middle = (values) => { const list = values.filter((v) => v !== null && v !== undefined).sort((a, b) => a - b); return list.length ? list[Math.floor((list.length - 1) / 2)] : null; };
