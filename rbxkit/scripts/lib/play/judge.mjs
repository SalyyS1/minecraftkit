// Turns counted facts into rows for the report: { group, name, state: "ok" | "bad" | "look" | "skipped", say, file, line, do }.
// The limits stand here in one place. Those of the platform (60 and 180 seconds) are the bounce marks of the home page:
// https://create.roblox.com/docs/discovery (read 18 Dec 2026). The others are ours, from the research on first sessions.
import { existsSync } from "node:fs";
import { join } from "node:path";
import { explain } from "../core/explain.mjs";
import { middle, purseWords } from "./story.mjs";

export const LIMITS = {
  move: [3, 10], // seconds until the first step: fine, bad
  reward: [30, 60], // seconds until the first reward
  purchase: [180, 300],
  quiet: [40, 90], // seconds without anything new
  messages: [30, 120], // messages a second that one player gets
  bytes: [15_000, 50_000], // bytes a second that one player gets
  step: [3, 9], // milliseconds of script time per step of the server; a step at 60 a second has 16.7
  peak: [12, 40],
  memory: [250, 1000], // KB a minute that stay after cleaning up, with the same number of players
};
// The test engine itself keeps this much per player who has left, also in an empty game (measured: 36 to 57 KB). It is taken off.
const PER_LEAVER = 55;
const round = (value, digits = 0) => Math.round(value * 10 ** digits) / 10 ** digits;
const level = (value, [fine, bad]) => (value <= fine ? "ok" : value <= bad ? "look" : "bad");
const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;

// "ServerScriptService.Services.Shop:12: text" -> { file, line } of the project; a text may name several places
const ENDS = [".luau", ".server.luau", ".client.luau", "/init.luau", "/init.server.luau", "/init.client.luau", ".lua"];
export function placesOf(root, text) {
  const found = [];
  for (const hit of String(text ?? "").matchAll(/((?:ServerScriptService|ServerStorage|ReplicatedStorage|ReplicatedFirst|StarterGui|StarterPlayer|Workspace)(?:[./][\w-]+(?: [\w-]+)*)+)[:"', ]+(?:[Ll]ine )?(\d+)/g)) {
    const front = join("src", ...hit[1].split(/[./]/)).replaceAll("\\", "/"), file = ENDS.map((end) => front + end).find((one) => existsSync(join(root, one)));
    found.push(file ? { file, line: Number(hit[2]) } : { place: hit[1], line: Number(hit[2]) });
  }
  return found;
}
export const placeOf = (root, text) => placesOf(root, text)[0] ?? {};

export function errorRow(root, row, group) {
  // The place to repair: the innermost one (a chain of "did not start" ends with the cause) that is not the kit's own file.
  const spots = [...placesOf(root, row.text).reverse(), ...placesOf(root, row.trace)];
  const spot = spots.find((one) => one.file && !/\/Kit\//.test(one.file)) ?? spots[0] ?? {};
  const message = row.text.replace(/^(?:[\w .-]+:\d+: )/, "");
  if (/^Script timeout/.test(message)) return { group, name: "error", state: "bad", say: `${row.side === "client" ? "On the player's side" : "On the server"} a script never lets go, and the whole game stands still.`, ...(spot.file ? { file: spot.file, line: spot.line } : {}), do: "Look for a loop at this line that never waits: put task.wait() into it, or give it an end.", text: row.text, at: round(row.time, 1) };
  const known = spot.file ? explain(`${message}\n[Stack Begin]\nScript '${spot.file}', Line ${spot.line}\n[Stack End]`, root) : null;
  return { group, name: "error", state: "bad", say: `${row.side === "client" ? "The player's side" : "The server"} stops with an error: ${known?.say ?? message}`, ...(spot.file ? { file: spot.file, line: spot.line } : {}), do: known?.do ?? "Repair the line named in the text.", text: row.text, at: round(row.time, 1) };
}

const same = (text) => text.replace(/\d+(\.\d+)?/g, "#").replace(/"[^"]*"/g, '"…"').slice(0, 160);
export function errorRows(root, results, group = "start", most = 8) {
  const seen = new Map();
  for (const result of results) for (const row of result?.errors ?? []) {
    const key = `${row.side} ${same(row.text)}`, old = seen.get(key);
    if (old) old.times += 1; else seen.set(key, { ...errorRow(root, row, group), times: 1, run: result.id });
  }
  return [...seen.values()].slice(0, most).map((row) => (row.times > 1 ? { ...row, say: `${row.say} (${row.times} times)` } : row));
}

// Too slow is not wrong: a run that was not ready in time was not tested.
const SLOW = "Nothing is wrong with the game because of this. Close other programs and run it again, or play one part: rbx play --only newcomer.";
const slowRow = (group, name, say) => ({ group, name, state: "skipped", say, do: SLOW });

export function startRows(root, result, visits, { who = "Server and player start" } = {}) {
  if (result.late) return [slowRow("start", "start", `The start was not tested: ${result.broken}.`)];
  const rows = errorRows(root, [result]);
  if (result.broken) return [{ group: "start", name: "start", state: "bad", say: `The game could not be started: ${result.broken}.`, do: "Run rbx check first; it names most mistakes with file and line." }];
  const waits = result.warnings.filter((row) => row.text.includes("Infinite yield possible"));
  for (const row of waits) {
    const [, where = "", what = ""] = /Infinite yield possible on '(.+?):WaitForChild\("(.+?)"/.exec(row.text) ?? [];
    const spot = placeOf(root, row.trace ?? row.text);
    rows.push({ group: "start", name: "endless wait", state: "bad", say: `${row.side === "client" ? "The player's side" : "The server"} waits for ever for "${what}" in ${where || "the game"}.`, ...(spot.file ? { file: spot.file, line: spot.line } : {}), do: "Look at the name: is it written the same way where the thing is made, and is it made before somebody waits for it?" });
  }
  for (const row of result.warnings.filter((one) => /did not start|failed to start/i.test(one.text))) rows.push({ group: "start", name: "part that does not start", state: "bad", say: row.text, ...placeOf(root, row.text), do: "Repair this part; the game runs without it now." });
  const other = result.warnings.filter((row) => !row.text.includes("Infinite yield") && !/did not start|failed to start/i.test(row.text));
  for (const text of [...new Set(other.map((row) => same(row.text)))].slice(0, 3)) rows.push({ group: "start", name: "warning", state: "look", say: `The game warns: ${other.find((row) => same(row.text) === text).text}`, do: "Read it. A warning that is meant to stay should not appear on every start." });
  const covered = middle(visits.map((story) => story.covered ?? 0));
  if (rows.every((row) => row.state !== "bad")) rows.unshift({ group: "start", name: "start", state: "ok", say: `${who} without an error and nobody waits for ever (${round(result.duration)} seconds watched).` });
  if (covered > 0.5) rows.push({ group: "start", name: "loading screen", state: level(covered, [6, 12]), say: `A screen covers the game for ${round(covered)} seconds after the player is in the world.`, do: covered > 6 ? "Take it away earlier: show the world and let the rest load behind it." : undefined });
  return rows;
}

const FINDS = {
  "dead button": ["bad", "A button that does nothing. Connect it, or take it away."],
  "dead prompt": ["bad", "A prompt that does nothing. Let it answer: a window, a sound, a sentence."],
  "covered button": ["bad", "Move one of the two, or give the upper one Active = false."],
  "raw text": ["bad", "A value is missing where this text is made. Look for the name in the code of the screen."],
  "foreign text": ["bad", "The game speaks English first. Translate it, or move it into the texts of that language."],
  "text out of its box": ["look", "Let the text wrap or make the box wider; TextScaled with a UITextSizeConstraint helps on phones."],
  "invisible wall": ["look", "Players take it for a fault. Put something there that one can see: a fence, rocks, water."],
  "window that does not close": ["bad", "The close button must close the window."],
  "guide without a way": ["bad", "Lead to a place that can be reached, or open the way first."],
  "button off the screen": ["bad", "On this screen size the button cannot be reached. Place it with Scale or keep a safe distance to the edge."],
  "silent gain": ["look", "Show every gain at once: a number that jumps, a sound, a spark."],
  "long text": ["look", "Players do not read this much. One verb and one goal are enough."],
};

export function visitRows(stories, { seconds, kind } = {}) {
  const rows = [], fine = stories.filter((story) => !story.broken), n = fine.length, group = "newcomer";
  const slow = stories.filter((story) => story.late).length;
  if (n === 0 && slow > 0) return [slowRow(group, "visit", `No visit was ready in time: ${stories[0].broken}.`)];
  if (n === 0) return [{ group, name: "visit", state: "bad", say: `No player got into the game: ${stories[0]?.broken ?? "unknown"}.`, do: "Repair the start first." }];
  if (slow > 0) rows.push(slowRow(group, "visits", `${slow} of ${stories.length} visits were not ready in time, the others count.`));
  const cut = fine.filter((story) => story.cut);
  if (cut.length > 0) rows.push(slowRow(group, "visits cut short", `${cut.length === n ? "The" : `${cut.length} of the`} visits ended after ${round(Math.min(...cut.map((story) => story.cut)))} of ${seconds} seconds, because the computer was busy. What would have come later is not proven.`));
  const list = (key) => fine.map((story) => story[key]);
  const move = middle(list("moved")), still = fine.filter((story) => story.moved === null).length;
  rows.push(still > n / 2 ? { group, name: "first movement", state: "bad", say: `${still} of ${n} newcomers could not move at all.`, do: "Look at the spawn: a closed box, an anchored body, or a walking speed of 0?" }
    : { group, name: "first movement", state: level(move, LIMITS.move), say: `The newcomer walks after ${round(move, 1)} seconds.`, ...(move > 3 ? { do: "Let players move at once. Everything that covers the screen at the start can come later." } : {}) });

  const rewards = fine.map((story) => story.reward?.at ?? null), had = rewards.filter((value) => value !== null), quick = had.filter((value) => value <= 60).length;
  const first = fine.find((story) => story.reward)?.reward;
  if (had.length === 0) rows.push({ group, name: "first reward", state: "bad", say: `None of ${n} newcomers got anything in ${seconds} seconds.`, do: "Put the first reward in view of the spawn, reachable in ten seconds, without any text." });
  else {
    const state = quick <= n / 2 ? "bad" : level(middle(had), LIMITS.reward);
    rows.push({ group, name: "first reward", state, say: `${had.length} of ${n} newcomers got a first reward, the middle one after ${round(middle(had))} seconds (${first.words}).${had.length < n ? ` ${n - had.length} found nothing.` : ""}`, ...(state === "ok" ? {} : { do: "Bring the first reward closer to the spawn, or lead to it with one arrow and one verb." }) });
  }
  const bought = fine.filter((story) => story.purchase), at = middle(bought.map((story) => story.purchase.at));
  if (bought.length > n / 3) rows.push({ group, name: "first purchase", state: level(at, LIMITS.purchase), say: `${bought.length} of ${n} bought something, the middle one after ${round(at)} seconds (${bought[0].purchase.words}).` });
  else if (fine.some((story) => story.steps.some((step) => /^You pressed .*(shop|store|buy|upgrade|\d)/i.test(step.did) && /pay|expensive|shop|store|buy|upgrade/i.test(step.did + step.why)))) rows.push({ group, name: "first purchase", state: "look", say: `${bought.length === 0 ? "Nobody" : `Only ${bought.length} of ${n}`} bought something in ${seconds} seconds.`, do: "Is the first thing cheap enough? The first purchase belongs into the first three minutes. rbx balance shows the times." });

  const gaps = fine.map((story) => story.gaps[0] ?? { for: 0, from: 0, to: 0 }), gap = middle(gaps.map((one) => one.for));
  const typical = gaps.find((one) => one.for === gap);
  rows.push({ group, name: "nothing new", state: level(gap, LIMITS.quiet), say: gap < 12 ? "Something new comes at least every twelve seconds." : `The longest time without anything new is ${round(gap)} seconds (from second ${round(typical.from)} to ${round(typical.to)}).`, ...(gap > LIMITS.quiet[0] ? { do: "Give this stretch a goal that can be seen: the next thing to buy, a closed door with a price, a second place." } : {}) });

  const lost = fine.map((story) => story.lost.reduce((sum, one) => sum + one.for, 0)), long = fine.filter((story) => story.lost.some((one) => one.for >= 8 && one.at < 120));
  if (long.length > n / 3) {
    const one = long[0].lost.find((row) => row.for >= 8);
    rows.push({ group, name: "first confusion", state: long.length > n / 2 && one.at < 60 ? "bad" : "look", say: `${long.length} of ${n} did not know what to do for a while, first after ${round(one.at)} seconds, for ${round(one.for)} seconds.`, spot: one.place, do: "Show the next step from this place: an arrow, a light, something that moves." });
  } else rows.push({ group, name: "first confusion", state: "ok", say: `Nobody stood around for long (the middle one ${round(middle(lost))} of ${seconds} seconds without an idea).` });

  for (const [key, second] of [["at60", 60], ["at180", 180]]) {
    const there = fine.filter((story) => story[key]), gone = fine.filter((story) => story.why === "bored" && story.until < second);
    if (there.length + gone.length === 0) continue;
    const owns = there.map((story) => purseWords(story[key].purse)).filter(Boolean);
    const state = gone.length > n / 2 ? "bad" : gone.length > n / 5 ? "look" : "ok";
    rows.push({ group, name: `after ${second} seconds`, state, say: `${gone.length === 0 ? "Nobody has left" : `${gone.length} of ${n} would have left`}. ${owns.length ? `One of them has ${owns[Math.floor(owns.length / 2)]}.` : "They own nothing yet."}`, ...(state === "ok" ? {} : { do: "Leaving within 60 and within 180 seconds is what lowers a game on the home page. Repair the first row above that is not fine." }) });
  }
  const opened = fine.filter((story) => story.opened);
  if (opened.length > n / 2) rows.push({ group, name: "window at the start", state: "look", say: `The game begins with a window ("${opened[0].opened}") before the player has seen anything.`, do: "Let players play first. Nothing should open by itself in the first five minutes." });

  const falls = fine.flatMap((story) => story.events.filter((one) => one.what === "died").map((one) => ({ ...one, story })));
  const early = falls.filter((one) => one.at < 5);
  if (early.length > 0) rows.push({ group, name: "death at the start", state: "bad", say: `${early.length} of ${n} died within five seconds after arriving.`, spot: early[0].place, do: "Look at the place of the spawn: is there ground under it, and nothing deadly near it?" });
  else if (falls.length > 0) rows.push({ group, name: "deaths", state: kind === "obby" || kind === "horror" ? "ok" : falls.length > n * 2 ? "bad" : "look", say: `${plural(falls.length, "death")} in ${n} visits, the first after ${round(falls[0].at)} seconds.`, spot: falls[0].place, ...(kind === "obby" || kind === "horror" ? {} : { do: "Is this meant? If it is the edge of the map, close it with something one can see." }) });
  return rows.concat(findRows(fine, group));
}

export function findRows(stories, group) {
  const found = new Map();
  for (const story of stories) for (const one of story.finds) {
    const key = `${one.what}: ${one.words.replace(/\d+/g, "#")}`, old = found.get(key);
    if (old) old.who.add(story.who + story.seed); else found.set(key, { ...one, who: new Set([story.who + story.seed]) });
  }
  const rows = [];
  for (const one of found.values()) {
    const [state, todo] = FINDS[one.what] ?? ["look", ""];
    rows.push({ group, name: one.what, state, say: `${one.words[0].toUpperCase() + one.words.slice(1)}${stories.length > 1 ? ` (noticed by ${one.who.size} of ${stories.length})` : ""}.`, spot: one.at, ...(one.object ? { object: one.object } : {}), do: todo });
  }
  return rows.sort((a, b) => (a.state === "bad" ? 0 : 1) - (b.state === "bad" ? 0 : 1)).slice(0, 12);
}

export function forgeRows(root, result) {
  const group = "forger", facts = result.facts.filter((row) => row.kind === "forge"), end = facts.find((row) => row.how === "end");
  if (!end) return result.late ? [slowRow(group, "forged messages", `The forger was not ready: ${result.broken}.`)] : [...errorRows(root, [result], group), { group, name: "forged messages", state: "skipped", say: `The forger did not finish${result.broken ? `: ${result.broken}` : result.failure ? `: ${result.failure}` : ""}.`, do: "Repair the start of the game first, then run it again." }];
  const DO = {
    wrong: "Check every value on the server before it is used: Net.define with the right kind (Net.whole(1, 99), Net.id(24)) does it.",
    negative: "Never let a number below zero through: Net.whole(1, …), and compare before you take.",
    error: "Check the values before you use them. A cheater can stop your script this way.",
    early: "Do nothing before the save is open: PlayerData.update says no by itself, own tables do not.",
    often: "Remember on the server when the player got it last, and give nothing before the time is over.",
    far: "Compare the distance between the player and the thing on the server.",
    touch: "Compare the distance on the server before you give anything. Touches come from the player's device.",
    twice: "Remember per player which thing he has taken, before you pay.",
    price: "Look up the price on the server and take the money in the same step as you give the goods.",
    dead: "Ask for Humanoid.Health > 0 before you give anything.",
    loss: "Take nothing when nothing is given.", free: "",
  };
  const rows = facts.filter((row) => row.state === "bad" || row.state === "look").map((row) => ({ group, name: { wrong: "wrong value", negative: "less than nothing", error: "error by a message", early: "before the save", often: "too often", far: "from far away", touch: "touch from far away", twice: "paid twice", price: "goods without a price", dead: "dead player", loss: "takes and gives nothing", free: "gift by message" }[row.how] ?? row.how, state: row.state, say: `${row.words}.`, message: row.message, do: DO[row.how] || undefined }));
  // The same mistake shows itself with many values: one line for each kind and message, faults first.
  const kept = new Map();
  for (const row of rows) { const key = `${row.name} ${row.message}`, old = kept.get(key); if (old) old.more += 1; else kept.set(key, { ...row, more: 0 }); }
  const few = [...kept.values()].sort((a, b) => (a.state === "bad" ? 0 : 1) - (b.state === "bad" ? 0 : 1)).map(({ more, ...row }) => (more ? { ...row, say: `${row.say} The same with ${more} other value${more === 1 ? "" : "s"}.` } : row));
  const bad = rows.filter((row) => row.state === "bad"), kinds = new Set(facts.filter((row) => row.how === "wrong").map((row) => row.message));
  const limited = few.slice(0, 12);
  if (few.length > 12) limited.push({ group, name: "more", state: "look", say: `${few.length - 12} more lines like these; repair the first ones and play again.` });
  if (bad.length === 0) limited.unshift({ group, name: "forged messages", state: "ok", say: `${end.sent} forged messages of ${plural(kinds.size, "kind")} (wrong, too early, too often, from far away, dead, without money): nothing gained, no error.` });
  const control = facts.find((row) => row.how === "control");
  if (!control?.count && kinds.size > 0) limited.push({ group, name: "forger without a purse", state: "look", say: "No message gave anything even with honest values, so prices were not tested.", do: "Fine for a game without purchases. Otherwise the forger needs PlayerData of the kit to fill the purse for the test." });
  if (end.unknown?.length > 0) limited.push({ group, name: "unknown messages", state: "look", say: `${end.unknown.length === 1 ? "One message is" : `${end.unknown.length} messages are`} not described by Net.define (${end.unknown.slice(0, 5).join(", ")}), so the forger had to guess the values.`, do: "Define all messages with Net.define: then every value has a check and every check is tested." });
  return limited;
}

// Compares two purses: what is missing or less, what is more.
export function difference(had = {}, has = {}) {
  const less = [], more = [];
  for (const [path, value] of Object.entries(had)) {
    const now = has[path];
    if (typeof value === "number" && (typeof now !== "number" || now < value - 1e-6)) less.push(`${path.replace(/^data\.|^@/, "")} ${value} to ${now ?? "nothing"}`);
    else if (value === true && now !== true) less.push(path.replace(/^data\.|^@/, ""));
    else if (typeof value === "number" && now > value + 1e-6) more.push(`${path.replace(/^data\.|^@/, "")} ${value} to ${now}`);
  }
  for (const [path, value] of Object.entries(has)) if (had[path] === undefined && (value === true || (typeof value === "number" && value > 0))) more.push(`${path.replace(/^data\.|^@/, "")} ${value}`);
  return { less, more };
}

export function againRows(root, results) {
  const group = "returner", rows = errorRows(root, Object.values(results).filter(Boolean), group, 4);
  const fact = (run, phase) => results[run]?.facts.find((row) => row.kind === "again" && row.phase === phase);
  const played = fact("first", "played");
  if (!played && results.first?.late) return [slowRow(group, "coming back", `Leaving and coming back was not tested: ${results.first.broken}.`)];
  if (!played) return [...rows, { group, name: "coming back", state: "skipped", say: `The visit did not get through${results.first?.broken ? `: ${results.first.broken}` : results.first?.failure ? `: ${results.first.failure}` : ""}.`, do: "Repair the start of the game first." }];
  if (fact("first", "nothing saved")) return [...rows, { group, name: "nothing is saved", state: "look", say: "The game never asked the data store for anything: whoever leaves loses everything.", do: "Right for a game of short rounds. Otherwise start PlayerData of the kit in Main.server.luau." }];
  const check = (run, phase, name, words, had) => {
    const row = fact(run, phase);
    if (!row) return rows.push({ group, name, state: "skipped", say: `${words}: this run did not finish.` });
    if (row.loaded === false && row.comesBack !== true) return rows.push({ group, name, state: "bad", say: `${words}: his save did not open (${round(row.waited)} seconds).`, do: "Look at the messages of the server at this moment in out/play/report.json." });
    const { less, more } = difference(had ?? row.had, row.has);
    if (less.length) rows.push({ group, name, state: "bad", say: `${words}: lost ${less.slice(0, 4).join(", ")}.`, do: "What must survive belongs into the save (Data/Template.luau) and is changed only with PlayerData.update." });
    else if (more.length) rows.push({ group, name, state: "bad", say: `${words}: he has more than before (${more.slice(0, 4).join(", ")}).`, do: "Give start money and gifts only once: remember them in the save, not in a table of the server." });
    else rows.push({ group, name, state: "ok", say: `${words}: everything is there${row.waited > 10 ? `, after ${round(row.waited)} seconds of waiting` : ""}.` });
    return undefined;
  };
  const had = fact("first", "same server")?.had ?? played.had;
  if (Object.values(had).every((value) => value === 0 || value === false)) rows.push({ group, name: "nothing to lose", state: "look", say: "The player had earned nothing when he left, so little was proven about saving.", do: "Is there something to earn in the first minute?" });
  check("first", "same server", "leaves and comes back", "Leaves in the middle and comes back to the same server");
  check("first", "three times", "comes and goes", "Leaves and comes back three times in a row");
  check("other", "other server", "another server", "Comes back on another server", had);
  const locked = fact("locked", "locked");
  if (locked) {
    if (locked.loaded && locked.waited < 5) {
      rows.push({ group, name: "two servers", state: "bad", say: "Joins while his save is still open on another server: it opens at once, so two servers write the same save. What he earns on one of them is lost, or a thing exists twice.", do: "Lock a save while a server uses it. PlayerData of the kit does it." });
    } else if (locked.loaded) {
      rows.push({ group, name: "two servers", state: locked.waited > 60 ? "look" : "ok", say: `Joins while his save is still open on another server: it opens after ${round(locked.waited)} seconds, the other server loses it.`, ...(locked.waited > 60 ? { do: "Show a sentence while he waits, so that he does not think the game is broken." } : {}) });
    } else rows.push({ group, name: "two servers", state: locked.gone ? "ok" : "bad", say: locked.gone ? "Joins while his save is still open on another server: he is sent away and nothing is overwritten." : "Joins while his save is still open on another server: he stands in the game without a save.", ...(locked.gone ? {} : { do: "A player without a save must wait or be asked to join again, never play." }) });
  }
  const broken = fact("broken", "broken");
  if (broken) {
    const { less } = difference(had, broken.has ?? {});
    const emptyPlay = broken.stayed && broken.loaded !== false && difference(had, broken.meanwhile ?? {}).less.length > 0;
    if (less.length) rows.push({ group, name: "the store fails", state: "bad", say: `The data store fails for 12 seconds while he joins. Afterwards he has lost ${less.slice(0, 4).join(", ")}.`, do: '"Could not be read" is not "new": never give an empty save after an error, and never write over what could not be read.' });
    else rows.push({ group, name: "the store fails", state: emptyPlay ? "look" : "ok", say: `The data store fails for 12 seconds while he joins (${broken.refused} refused requests): ${broken.stayed ? (broken.loaded === false ? "he waits, nothing is lost" : "nothing is lost") : "he is asked to join again, nothing is lost"}.`, ...(emptyPlay ? { do: "He could play with an empty purse meanwhile. Say on the screen that the save is still opening." } : {}) });
  }
  const unsaved = fact("unsaved", "unsaved");
  if (unsaved) {
    const { less } = difference(unsaved.had, unsaved.has);
    rows.push({ group, name: "saving fails", state: less.length ? "bad" : "ok", say: `Writing fails for 9 seconds while he leaves: ${less.length ? `he has lost ${less.slice(0, 4).join(", ")}` : "tried again until it worked, nothing is lost"}.`, ...(less.length ? { do: "Try again after a failed save instead of giving up after the first time." } : {}) });
  }
  return rows;
}

export function crowdRows(root, results) {
  const group = "crowd", rows = errorRows(root, results.filter(Boolean), group, 6), sizes = [];
  const slow = results.filter((result) => result?.late);
  if (slow.length > 0) rows.push(slowRow(group, "many at once", `${slow.length === results.length ? "Many players at once were not tested" : `The run with ${[...new Set(slow.map((result) => result.many))].join(" and ")} players was not ready`}: ${slow[0].broken}.`));
  for (const result of results) {
    if (result?.late) continue;
    const row = result?.facts.find((one) => one.kind === "crowd");
    if (!row) { rows.push({ group, name: `${result?.many ?? "many"} players`, state: "skipped", say: `The run with ${result?.many ?? "many"} players did not finish${result?.broken ? `: ${result.broken}` : result?.failure ? `: ${result.failure}` : ""}.` }); continue; }
    sizes.push({ ...row, wall: result.wall });
  }
  if (sizes.length === 0) return rows;
  sizes.sort((a, b) => a.many - b.many);
  const big = sizes.at(-1), seconds = [...new Set(sizes.map((row) => `${row.many} players for ${round((row.time ?? 0) / 60, 1)} minutes`))].join(", ");
  if (rows.every((row) => row.state === "skipped")) rows.push({ group, name: "many at once", state: "ok", say: `${seconds}: ${sizes.reduce((sum, row) => sum + row.sent + row.used, 0)} acts, ${sizes.reduce((sum, row) => sum + row.left, 0)} left and came, ${sizes.reduce((sum, row) => sum + row.deaths, 0)} died, no error.` });
  const kept = new Map();
  for (const size of sizes) for (const one of size.kept ?? []) kept.set(one.way, one);
  for (const one of [...kept.values()].slice(0, 3)) rows.push({ group, name: "remembers who has left", state: "bad", say: `${plural(one.count ?? 1, "player")} who left long ago ${one.count === 1 ? "is" : "are"} still remembered by ${/thread/.test(one.way) ? "a loop that never ends" : "a table or a connection"}.`, ...(placesOf(root, one.example ?? one.way).filter((spot) => spot.file).at(-1) ?? { place: one.example ?? one.way }), do: "Forget a player on Players.PlayerRemoving: tables[player] = nil, and cut connections that belong to him." });
  const grown = new Map();
  for (const size of sizes) for (const one of size.grown ?? []) grown.set(`${one.where} ${one.event}`, { ...one, many: size.many });
  for (const one of [...grown.values()].slice(0, 3)) rows.push({ group, name: "connections pile up", state: "bad", say: `The connections to ${one.event} grew from ${one.from} to ${one.to} with the same number of players.`, ...placeOf(root, one.where), do: "Connect once, or disconnect the old connection before you make a new one." });
  const steady = sizes.filter((row) => row.time >= 90).map((row) => ({ many: row.many, minutes: row.time / 60, perMinute: (row.heap.late - row.heap.early - PER_LEAVER * Math.max(0, row.left - row.many)) / (row.time / 60) }));
  if (steady.length) {
    const worst = steady.reduce((a, b) => (b.perMinute > a.perMinute ? b : a));
    const state = level(worst.perMinute, LIMITS.memory);
    rows.push({ group, name: "memory", state, say: `Memory of the scripts ${worst.perMinute > LIMITS.memory[0] ? `grows by ${round(worst.perMinute)} KB a minute with ${worst.many} players` : `stays where it is while players come and go (${round(steady.reduce((sum, row) => sum + row.minutes, 0))} minutes of game time)`}.`, ...(state === "ok" ? {} : { do: "Something is stored for ever. Look for tables that only grow." }) });
  }
  const messages = big.perSecond.messages / big.many, bytes = big.perSecond.bytes / big.many;
  const state = [level(messages, LIMITS.messages), level(bytes, LIMITS.bytes)].sort((a, b) => ["ok", "look", "bad"].indexOf(b) - ["ok", "look", "bad"].indexOf(a))[0];
  rows.push({ group, name: "messages", state, say: `With ${big.many} players each one gets ${round(messages, 1)} messages and ${bytes > 2000 ? `${round(bytes / 1000, 1)} KB` : `${round(bytes)} bytes`} a second${state === "ok" ? "" : `, most of it "${big.loudest?.[0]?.name}"`}.`, ...(state === "ok" ? {} : { do: "Send only what changed, only to those who need it, and use an attribute for what everybody may see." }) });
  if (big.pushed > 12) rows.push({ group, name: "moved by the server", state: big.pushed > 60 ? "bad" : "look", say: `The server moves ${big.pushed} parts itself, every step, for every player.`, do: "Let each device move what only looks pretty, from the shared clock: workspace:GetServerTimeNow()." });
  const spent = [level(big.step.average, LIMITS.step), level(big.step.worst, LIMITS.peak)].includes("bad") ? "bad" : [level(big.step.average, LIMITS.step), level(big.step.worst, LIMITS.peak)].includes("look") ? "look" : "ok";
  rows.push({ group, name: "server time", state: spent, say: `The scripts need ${round(big.step.average, 2)} ms per step with ${big.many} players, ${round(big.step.worst, 1)} ms in the worst step (a step has 16.7).`, ...(spent === "ok" ? {} : { do: "Do heavy work a few times a second instead of every step, and only near players." }) });
  return rows;
}
