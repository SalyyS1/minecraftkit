import { mkdirSync, writeFileSync } from "node:fs";
import { findEngine } from "../lib/play/engine.mjs";
import { makeReady } from "../lib/play/ready.mjs";
import { PARTS, playAll, players } from "../lib/play/run.mjs";
import { overview, threeLists } from "../lib/play/words.mjs";

const ALIAS = { newcomers: "newcomer", cheater: "forger", forge: "forger", return: "returner", returners: "returner", save: "returner", saves: "returner", character: "characters", many: "crowd", load: "crowd", ability: "abilities", skills: "abilities" };

export default {
  name: "play",
  ownHelp: (args) => args.includes("--step"), // the acts have a help of their own
  summary: "test players play the game: newcomers with a clock, a cheater, somebody who comes back, 30 at once",
  help: `rbx play                 the whole programme, about a minute on a quiet computer: start, six newcomers with a clock, a cheater, every ability tried by two,
                         somebody who leaves and comes back, 2, 8 and 30 players at once, five characters and two friends, pictures of the running game
rbx play --fast          start, up to three newcomers, the cheater and eight players at once: under 15 seconds, for every small change;
                         what a busy computer does not get ready in this time is "skipped", never called wrong
rbx play --only PART     one part (or several, with commas): ${PARTS.join(", ")}
rbx play --player tim    one visit of one character, every step in words (newcomer, tim, ana, ben, ida)
rbx play --step          act by act, for a mind of your own: rbx play --step --help
rbx play --seconds N     length of the newcomers' visits (usually 185)      --long  thirty players for five minutes
rbx play --pictures N    how many pictures (usually 3, 0 for none)

It writes out/play/report.json, a page out/play/index.html and out/play/*.png.
It needs the test engine r-engine (rbx doctor --fix --with r-engine). Without it only the rules and the server scripts are tried, and the report says so.`,
  async run(args, ctx) {
    if (args.includes("--step")) return (await import("../lib/play/step.mjs")).step(args.filter((word) => word !== "--step"), ctx);
    const given = ctx.options(args, { flags: ["fast", "long"], values: ["player", "seconds", "pictures", "seed"], many: ["only"] });
    if (given.rest.length > 0) ctx.fail(`rbx play does not know what to do with "${given.rest[0]}".`, "rbx play --help shows how it is used.");
    const only = given.only?.map((word) => ALIAS[word] ?? word) ?? null, wrong = only?.find((word) => !PARTS.includes(word));
    if (wrong) ctx.fail(`There is no part "${wrong}".`, `Parts: ${PARTS.join(", ")}.`);
    const seconds = given.seconds === undefined ? undefined : Number(given.seconds);
    if (seconds !== undefined && !(seconds >= 10 && seconds <= 900)) ctx.fail("--seconds needs a number from 10 to 900.", "For example: --seconds 185");
    const { project } = ctx, engine = findEngine(ctx), started = Date.now();
    mkdirSync(project.path("out", "play"), { recursive: true });
    const ready = await makeReady(ctx);
    for (const note of ready.notes) ctx.say(note);

    if (given.player) {
      if (!engine) ctx.fail("A visit of one player needs the test engine r-engine.", "rbx doctor --fix --with r-engine downloads it after you agreed.");
      return (await import("../lib/play/single.mjs")).single(ctx, engine, { id: given.player, seed: Number(given.seed ?? 1), seconds, ground: ready.ground, pictures: Number(given.pictures ?? 0) });
    }
    const count = given.pictures !== undefined ? Math.max(0, Math.min(8, Number(given.pictures) || 0)) : given.fast || only ? 0 : 3;
    const options = { fast: Boolean(given.fast), long: Boolean(given.long), only, seconds, ground: ready.ground };
    if (count > 0) options.onVisits = async (stories) => (await import("../lib/play/pictures.mjs")).takePictures(ctx, engine, stories, { count });
    const played = engine ? await playAll(ctx, engine, options) : await (await import("../lib/play/without.mjs")).playWithout(ctx, options), { pictures } = played;
    const bad = played.rows.filter((row) => row.state === "bad"), ok = bad.length === 0 && played.rows.some((row) => row.state === "ok");
    const lists = threeLists(played, { engine: Boolean(engine), pictures, cast: players(ctx) });
    const report = {
      ok, seconds: Math.round((Date.now() - started) / 100) / 10, engine: engine ? "r-engine" : "stand-ins", mode: given.fast ? "fast" : only ? only.join(", ") : given.long ? "long" : "full",
      rows: played.rows, visits: played.stories.map(({ args: _args, steps, owns: _owns, later: _later, ...story }) => ({ ...story, steps: steps.length })), characters: played.characters.map((row) => ({ id: row.character.id, name: row.character.name, title: row.character.title, say: row.say })), pictures, lists,
    };
    writeFileSync(project.path("out", "play", "report.json"), JSON.stringify(report, null, 2) + "\n");
    writeFileSync(project.path("out", "play", "facts.json"), JSON.stringify(Object.fromEntries(Object.entries(played.raw).map(([id, result]) => [id, { facts: result?.facts, errors: result?.errors, warnings: result?.warnings?.slice(0, 40), unknown: result?.unknown, wall: result?.wall }]))) + "\n");
    writeFileSync(project.path("out", "play", "index.html"), (await import("../lib/play/page.mjs")).page(ctx, report, played));
    await ctx.report("play", { ok, seconds: report.seconds, engine: report.engine, mode: report.mode, rows: played.rows, page: "out/play/index.html", lists });

    for (const line of overview(report)) ctx.say(line);
    ctx.answer({ ok, seconds: report.seconds, mode: report.mode, engine: report.engine, rows: played.rows, characters: report.characters, pictures, lists, page: project.path("out", "play", "index.html") });
    return ok ? 0 : 1;
  },
};
