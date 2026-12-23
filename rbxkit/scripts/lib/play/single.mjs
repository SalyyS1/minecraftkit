// rbx play --player tim: one visit of one character, every step in words with a clock. For looking closely at one minute of the game.
//	return single(ctx, engine, { id: "tim", seed: 1, ground })
import { writeFileSync } from "node:fs";
import { errorRows, findRows } from "./judge.mjs";
import { job, runJobs } from "./engine.mjs";
import { players } from "./run.mjs";
import { goodbye, sentence, storyOf } from "./story.mjs";
import { rowLine } from "./words.mjs";

const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
const signed = (value) => (value > 0 ? `+${Math.round(value * 100) / 100}` : String(Math.round(value * 100) / 100));

export async function single(ctx, engine, { id, seed = 1, seconds: wanted, ground, pictures = 0 }) {
  const cast = players(ctx), everybody = [cast.newcomer, ...cast.players, ...cast.friends];
  const character = everybody.find((one) => one.id === id.toLowerCase() || one.name.toLowerCase() === id.toLowerCase());
  if (!character) ctx.fail(`There is no player "${id}".`, `Players: ${everybody.map((one) => one.id).join(", ")}. They stand in data/players.json.`);
  const seconds = wanted ?? (character.minutes ?? 3) * 60, phone = character.device === "phone", who = character.id === "newcomer" ? "Player" : character.name;
  const one = job(ctx.project, { id: character.id, what: "visit", seconds: seconds + 12, ground, phone, players: who === "Player" ? undefined : [who], context: { Length: seconds, Character: { ...character, seed } } });
  const [result] = await runJobs(ctx, engine, [one], { limit: 110, side: 1 });
  const story = { ...storyOf(result, { who, seconds }), id: character.id, seed, phone, args: one.args };
  if (story.broken) ctx.fail(`${character.name} could not play: ${story.broken}.`, "rbx play --only start shows whether the game starts at all.");
  const lines = story.steps.map((row) => ({ at: Math.max(0, row.time - row.took - story.t0), words: `${row.did}  (${row.why})` }));
  for (const event of story.events) if (["got", "bought", "died", "lost", "window"].includes(event.what)) lines.push({ at: event.at, words: { got: `  got ${event.words}`, bought: `  bought ${event.words}`, died: "  died", lost: `  ${event.words}`, window: `  ${event.words}` }[event.what] });
  lines.sort((a, b) => a.at - b.at);
  ctx.say(`${character.name}, ${character.title}, on ${phone ? "a phone" : "a computer"}. Dice ${seed}: the same number gives the same visit.`);
  for (const line of lines) ctx.say(`  ${clock(line.at)}  ${line.words}`);
  const rows = [...errorRows(ctx.project.root, [result], "visit"), ...findRows([story], "visit")];
  for (const row of rows) ctx.say(rowLine(row));
  const say = goodbye(story, character);
  ctx.say(sentence(story));
  ctx.say(say);
  let drawn = [];
  if (pictures > 0) {
    const made = await (await import("./pictures.mjs")).takePictures(ctx, engine, [story], { count: pictures });
    drawn = made.pictures;
    for (const row of made.rows) ctx.say(rowLine(row));
  }
  const ok = rows.every((row) => row.state !== "bad"), { steps, owns, later: _later, args: _args, ...short } = story;
  writeFileSync(ctx.project.path("out", "play", `visit-${character.id}.json`), JSON.stringify({ say, ...short, owns: owns.map((row) => ({ at: Math.round((row.time - story.t0) * 10) / 10, changes: row.changes.map((change) => `${change.name} ${signed(change.more)}`) })), steps, rows, pictures: drawn }, null, 1) + "\n");
  ctx.answer({ ok, say, character: character.id, seed, story: { reward: story.reward, purchase: story.purchase, gaps: story.gaps, lost: story.lost, until: story.until, will: story.will }, rows, pictures: drawn });
  return ok ? 0 : 1;
}
