import { readFileSync } from "node:fs";
import { join } from "node:path";
import { KIT_PLACES, PROJECT_PLACES, features, parts } from "../lib/core/shelf.mjs";
import { plain, plural } from "../lib/core/words.mjs";

const SIDE = (file) => (file.startsWith("world/") ? "world" : file.includes("ServerScriptService") ? "server" : file.includes("/Client/") ? "player" : "both");

export default {
  name: "parts",
  summary: "what is ready to use: modules of the kit, pieces of the world, features",
  help: `rbx parts                 every module of the kit with one sentence; the list comes from the head lines of the files
rbx parts save            only those that have to do with this word
rbx parts --world         the pieces for world/make.luau (houses, trees, lamps ...) and the ready arrangements (village, harbour ...)
rbx parts --world lamp    only those with this word, with all their options
rbx parts --figures       people and creatures that are ready to stand in the world; with a name: the whole story of one
In a project it reads the kit folders of the project, so it shows what is really there. The head of each file explains its use.`,
  async run(args, ctx) {
    const { world, figures, rest } = ctx.options(args, { flags: ["world", "figures"] }), word = plain(rest.join(" ")).toLowerCase(), has = (...texts) => word === "" || texts.some((text) => plain(String(text ?? "")).toLowerCase().includes(word));
    if (figures) {
      const read = (name) => JSON.parse(readFileSync(join(ctx.kit.root, "data", name), "utf8")), all = [...read("people.json").people.map((one) => ({ ...one, kind: "person", title: `${one.name}, ${one.job}` })), ...read("creatures.json").creatures.map((one) => ({ ...one, kind: one.thing ? "thing" : "creature", says: [one.says ?? []].flat() }))];
      const list = all.filter((one) => has(one.id, one.title, one.say, one.job, one.story?.wants)), few = word !== "" && list.length <= 3;
      if (few) for (const one of list) {
        ctx.say(`${one.title} (${one.id}, ${one.kind}${one.height ? `, ${one.height} studs high` : ""})`);
        if (one.story) ctx.table([["wants", one.story.wants], ["all day", one.story.day], ["holds", one.story.holds], ["habit", one.habit.say], ["stands", one.story.place], ...one.says.map((line) => ["says", `"${line}"`]), ...(one.poses && Object.keys(one.poses).length ? [["poses", Object.keys(one.poses).join(", ")]] : [])]);
      } else for (const [kind, title] of [["person", "People:"], ["creature", "Creatures:"], ["thing", "Things to hold:"]]) {
        const rows = list.filter((one) => one.kind === kind);
        if (rows.length) ctx.say(title), ctx.table(rows.map((one) => [one.id, kind === "person" ? one.title : one.say]));
      }
      ctx.say(list.length ? `In world/make.luau: w:mark("Npc", { x = 12, z = -4, turn = 180, Id = "${list[0].id}" }). Then People.start() on the server, Figures.start() on the device: references/motion-and-characters.md` : `Nobody has to do with "${word}".`);
      ctx.answer({ ok: true, figures: list.map(({ id, kind, title, says, story, habit }) => ({ id, kind, title, says, story, habit })) });
      return 0;
    }
    if (world) {
      const lune = await ctx.tools.get("lune"), end = await ctx.run(lune, ["run", join(ctx.kit.root, "scripts", "lib", "core", "luau", "pieces")], { timeout: 30_000 });
      let all;
      try { all = JSON.parse(end.out); } catch { ctx.fail(`The pieces of the world cannot be read: ${(end.err || end.out).split("\n")[0]}`, "Look into world/World.luau of the kit."); }
      const pieces = all.pieces.filter((piece) => has(piece.id, piece.say)), plans = all.plans.filter((plan) => has(plan.id, plan.say)), few = word !== "" && pieces.length + plans.length <= 6;
      const show = (rows) => {
        for (const row of rows) {
          const names = Object.keys(row.options).sort();
          if (!few) { ctx.table([[row.id.padEnd(16), (row.size ? row.size.map((n) => Math.round(n)).join(" x ") : "").padEnd(18), `${row.say ?? ""}${names.length > 0 ? ` Options: ${names.join(", ")}.` : ""}`]]); continue; }
          ctx.say(`  ${row.id}${row.size ? `, ${row.size.map((n) => Math.round(n)).join(" x ")} studs` : ""}: ${row.say ?? ""}`);
          for (const name of names) ctx.say(`      ${name.padEnd(12)}${row.options[name] === true ? "" : row.options[name]}`);
        }
      };
      if (pieces.length > 0) ctx.say('Pieces, in world/make.luau: w:put("ID", { x = 20, z = -10, face = { 0, 0 } }). Sizes are wide x high x deep in studs.'), show(pieces);
      if (plans.length > 0) ctx.say('Ready arrangements: w:compose("ID", { x = 0, z = 0 }). In an empty world one of them makes ground, start, cameras and horizon too.'), show(plans);
      if (pieces.length + plans.length === 0) ctx.say(`Nothing for the world has to do with "${word}".`);
      ctx.answer({ ok: true, pieces, plans });
      return 0;
    }
    const inside = ctx.hasProject, list = parts(inside ? ctx.project.root : ctx.kit.root, inside ? PROJECT_PLACES : KIT_PLACES).filter((part) => has(part.id, part.say, part.file)).map((part) => ({ ...part, side: SIDE(part.file) }));
    const ready = features(ctx.kit.root).filter((one) => has(one.id, one.title, one.say));
    for (const [side, title] of [["both", "Server and player"], ["server", "Server"], ["player", "Player's device"], ["world", "World"]]) {
      const rows = list.filter((part) => part.side === side).sort((a, b) => (a.id < b.id ? -1 : 1));
      if (rows.length === 0) continue;
      ctx.say(`${title}:`);
      ctx.table(rows.map((part) => [part.id, `${part.say}  (${part.file})`]));
    }
    if (ready.length > 0) ctx.say("Whole features, put in with rbx add:"), ctx.table(ready.map((one) => [one.id, one.say]));
    if (list.length + ready.length === 0) ctx.say(word ? `Nothing in the kit has to do with "${word}".` : "The kit folders are empty.");
    else ctx.say(`${plural(list.length, "module")}. The first lines of each file show how it is used. Pieces of the world: rbx parts --world`);
    ctx.answer({ ok: true, parts: list, features: ready.map(({ id, title, say }) => ({ id, title, say })) });
    return 0;
  },
};
