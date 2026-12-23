import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { readJson } from "../lib/core/files.mjs";
import { balanceRows, goodsOf, marksIncome, needed, PLAYERS, propose, short, span, walk } from "../lib/play/balance.mjs";
import { measuredIncome } from "../lib/play/story.mjs";
import { rowLine } from "../lib/play/words.mjs";

export default {
  name: "balance",
  summary: "how long until each thing can be bought, where nobody can go on, when everything is over; proposes prices",
  help: `rbx balance                reads the tables in Shared/Config and Shared/Content and lets a child, a usual and an eager player buy their way through
rbx balance --hours 10     proposes prices so that everything is bought after 10 hours of playing (nothing is written into your files)
rbx balance --income 2     money per second, when you know better than the test players
rbx balance --order given  buys in the order of the tables; usually the cheapest thing comes first

What counts as a thing to buy: every entry with a number price or cost. With growth and levels it is an upgrade with many levels. A field adds
or perSecond raises the income, times multiplies it. The income comes from the last rbx play, else from the coins of the world.
A game with an economy of its own kind writes its plan into tests/balance.luau:
  return { money = 0, income = 1, steps = { { id = "boots", price = 30, adds = 1 } }, away = { share = 0.5, longest = 8 * 3600 } }`,
  async run(args, ctx) {
    const given = ctx.options(args, { values: ["hours", "income", "order"] }), { project } = ctx;
    if (given.rest.length > 0) ctx.fail(`rbx balance does not know what to do with "${given.rest[0]}".`, "rbx balance --help shows how it is used.");
    const amount = (name, low, high) => { if (given[name] === undefined) return undefined; const value = Number(given[name]); if (!(value >= low && value <= high)) ctx.fail(`--${name} needs a number from ${low} to ${high}.`, `For example: --${name} ${name === "hours" ? 10 : 2}`); return value; };
    const hours = amount("hours", 0.2, 2000), income = amount("income", 0.0001, 1e15), lune = await ctx.tools.get("lune");
    const out = await ctx.run(lune, ["run", join(ctx.kit.root, "scripts", "luau", "play-tables.luau"), project.root.replaceAll("\\", "/")], { cwd: project.root, timeout: 30_000 });
    let read;
    try { read = JSON.parse(out.out.slice(out.out.indexOf("{"))); } catch { ctx.fail("The tables of this game could not be read.", (out.err || out.out).trim().split("\n")[0]); }
    const modules = Object.values(read.modules ?? {}), failed = Object.values(read.failed ?? {}), goods = goodsOf(modules);
    for (const one of failed) ctx.say(`${one.path} could not be read: ${one.why}`);

    // Where does the money come from? What was measured counts more than what was calculated.
    const facts = existsSync(project.path("out", "play", "facts.json")) ? readJson(project.path("out", "play", "facts.json"), null) : null, measured = facts ? measuredIncome(facts) : null;
    const scene = [["out", "play", "ground", "scene", "scene.json"], ["out", "look", "scene", "scene.json"]].map((path) => project.path(...path)).find((file) => existsSync(file)), marks = scene ? marksIncome(readJson(scene, {}).parts, modules) : null;
    const own = read.plan && read.plan.steps ? read.plan : null, source = {};
    let perSecond = income;
    if (perSecond !== undefined) source.say = "given by you";
    else if (own) (perSecond = own.income ?? 0), (source.say = "from tests/balance.luau");
    else if (measured) (perSecond = measured.perSecond), (source.say = `measured: ${measured.visits} test players earned ${short(measured.perSecond * 60)} ${measured.currency} a minute in the last rbx play`), (source.currency = measured.currency);
    else if (marks) (perSecond = marks.perSecond), (source.say = marks.back ? `calculated: ${marks.count} coins worth ${marks.all}, back after ${marks.back} seconds, one round takes about ${marks.round} seconds` : `calculated: ${marks.count} coins worth ${marks.all}, once`);
    else (perSecond = 0), (source.say = "unknown: play once with rbx play, or give --income");
    const steps = own ? own.steps.map((step) => ({ name: step.id, group: "tests/balance.luau", ...step })) : given.order === "given" ? goods.steps : [...goods.steps].sort((a, b) => a.price - b.price);
    const plan = { money: own?.money ?? (marks && !marks.back && !measured ? marks.all : 0), income: perSecond, steps, away: own?.away }, unknown = perSecond === 0 && !own && !marks && income === undefined;

    ctx.say(`Income: ${short(perSecond)} a second (${source.say}).`);
    const rows = unknown && steps.length ? [{ group: "balance", name: "income", state: "skipped", say: "Nobody knows yet how fast money comes in, so the times were not calculated.", do: "rbx play first; it measures what players really earn. Or rbx balance --income 1." }] : balanceRows({ plan, goods, source, hours: hours ?? 1 });
    const walks = unknown ? [] : PLAYERS.map((player) => ({ ...player, ...walk(plan, player) }));
    if (steps.length > 0 && !unknown) {
      const at = (list, i) => (list[i] ? span(list[i].at) : "never"), shown = steps.length <= 24 ? steps.map((_, i) => i) : [...Array(12).keys(), ...Array.from({ length: 11 }, (_, i) => Math.round(12 + ((steps.length - 13) * i) / 10))];
      ctx.table([["thing", "price", "wait", "usual player", "a child", "eager"], ...shown.map((i) => [steps[i].name, short(steps[i].price), walks[1].rows[i] ? span(walks[1].rows[i].waited) : "-", at(walks[1].rows, i), at(walks[0].rows, i), at(walks[2].rows, i)])]);
      if (shown.length < steps.length) ctx.say(`  (${steps.length} steps in all, some are left out here)`);
    }
    for (const row of rows) ctx.say(rowLine(row));
    let proposal = [];
    if (hours !== undefined && !unknown) {
      proposal = propose(plan, { hours });
      if (proposal.length === 0) ctx.say("No prices can be proposed: there is nothing to buy, or no income.");
      else {
        ctx.say(`Prices for ${span(hours * 3600)} of playing, first purchase after about 45 seconds:`);
        ctx.table([["thing", "now", "then", "wait"], ...proposal.slice(0, 40).map((one) => [one.name, short(one.old), short(one.price), span(one.waits)])]);
        const want = needed(hours);
        if (steps.length < want * 0.7) ctx.say(`${steps.length} things are few for ${span(hours * 3600)}: the last waits are long. About ${want} steps (things, levels, places) keep something new coming every 3 to 10 minutes.`);
        ctx.say("These are start values. Write them into the tables, then rbx play and rbx balance again.");
      }
    }
    const ok = rows.every((row) => row.state !== "bad");
    mkdirSync(project.path("out", "play"), { recursive: true });
    writeFileSync(project.path("out", "play", "balance.json"), JSON.stringify({ ok, income: perSecond, source: source.say, rows, players: walks, proposal }, null, 1) + "\n");
    await ctx.report("balance", { ok, rows });
    ctx.say(`This is calculated, nobody has played it to the end. ${steps.length} things to buy, out/play/balance.json holds all times.`);
    ctx.answer({ ok, income: perSecond, source: source.say, rows, players: walks, proposal });
    return ok ? 0 : 1;
  },
};
