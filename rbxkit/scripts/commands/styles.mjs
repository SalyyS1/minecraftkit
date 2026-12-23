import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { hash, readJson, writeJson } from "../lib/core/files.mjs";
import { openHistory } from "../lib/core/history.mjs";
import { lookOf, useStyle } from "../lib/core/project.mjs";
import { moods, styles, usualMood } from "../lib/core/shelf.mjs";
import { spoken } from "../lib/core/start.mjs";
import { listed, nearest } from "../lib/core/words.mjs";

const same = (a, b) => existsSync(a) && existsSync(b) && hash(readFileSync(a)) === hash(readFileSync(b));

export default {
  name: "styles",
  summary: "the looks of the kit; gives a project another look",
  help: `rbx styles                          all styles: what they look like and what they fit
rbx styles neon                     one style with the lights that belong to it
rbx styles neon --use               gives this project another look: world, screens and light
rbx styles neon --use --mood ID     with this light. --mood alone changes only the light: rbx styles --use --mood storm
Colours that were changed by hand in world/style.json or world/ui.json are named before they are replaced, and rbx undo brings
them back. World scripts that ask for things only one style has must be looked at afterwards.`,
  async run(args, ctx) {
    const { use, mood, force, rest } = ctx.options(args, { flags: ["use", "force"], values: ["mood"] }), kit = ctx.kit.root, list = styles(kit), allMoods = moods(kit);
    if (list.length === 0) ctx.fail("The styles of the kit are missing.", spoken("Bring the kit up to date: npx rbxkit@latest"));
    const id = rest[0]?.toLowerCase(), one = list.find((style) => style.id === id);
    if (id && !one) { const near = nearest(id, list.map((style) => style.id)); ctx.fail(`There is no style "${rest[0]}".`, `${near ? `Did you mean ${near}? ` : ""}There are: ${list.map((style) => style.id).join(", ")}.`); }
    if (mood && !use) ctx.fail("--mood only works together with --use.", `rbx styles ${id ?? ""} --use --mood ${mood}`.replace(/ +/g, " "));
    if (!use) {
      if (one) {
        ctx.say(`${one.name}: ${one.say}`);
        ctx.table(one.moods.map((name, i) => [name, `${allMoods[name]?.say ?? ""}${i === 0 ? " (the usual one)" : ""}`]));
        ctx.say(`${ctx.hasProject ? `For this project: rbx styles ${one.id} --use` : `Begin with it: rbx new "My Game" --style ${one.id}`}`);
        ctx.answer({ ok: true, style: one, moods: Object.fromEntries(one.moods.map((name) => [name, allMoods[name]?.say ?? ""])) });
      } else {
        ctx.table(list.map((style) => [style.id, style.say]));
        ctx.say("rbx styles ID shows the lights that belong to a style.");
        ctx.answer({ ok: true, styles: list });
      }
      return 0;
    }
    const { project } = ctx, { root, config } = project, next = one ?? list.find((style) => style.id === config.style);
    if (!next) ctx.fail(`The style "${config.style}" of this project is not in the kit.`, `Choose one: rbx styles ${list[0].id} --use`);
    if (mood && !allMoods[mood]) { const near = nearest(mood, Object.keys(allMoods)); ctx.fail(`There is no light "${mood}".`, `${near ? `Did you mean ${near}? ` : ""}rbx styles ${next.id} lists the ones that fit.`); }
    const changed = one ? [["world.json", "world/style.json"], ["ui.json", "world/ui.json"]].filter(([from, to]) => existsSync(join(root, to)) && !same(join(kit, "styles", config.style ?? "", from), join(root, to))).map(([, to]) => to) : [];
    if (changed.length > 0 && !force) ctx.fail(`${listed(changed)} ${changed.length === 1 ? "was" : "were"} changed by hand in this project and would be replaced.`, `When that is fine: rbx styles ${next.id} --use --force. rbx undo brings the old ones back.`);
    openHistory(root).keep("styles");
    // world/plan.luau belongs to the style as long as nobody has worked on it; afterwards it belongs to the game.
    const look = join(root, "world", "plan.luau"), oldLook = lookOf(kit, config.starter, config.style), newLook = one && lookOf(kit, config.starter, one.id), own = existsSync(look) && !(oldLook && same(oldLook, look));
    if (one) useStyle(kit, root, one.id);
    if (newLook && existsSync(look) && !own) writeFileSync(look, readFileSync(newLook));
    const light = mood ?? (one && !one.moods.includes(config.mood) ? usualMood(kit, config.starter, one.id) : config.mood);
    writeJson(join(root, "rbxkit.json"), { ...readJson(join(root, "rbxkit.json")), style: next.id, mood: light });
    const made = await ctx.command("make");
    ctx.say(`Style ${next.id}, light ${light}.${made.code === 0 ? " The place is made again." : ""}`);
    if (one && own && newLook && one.id !== config.style) ctx.say("world/plan.luau was changed for this game and stays as it is. It was drawn for the old style: look whether arrangement and coins still fit.");
    if (made.code !== 0) for (const line of made.said) ctx.say(line);
    ctx.say(`Next: ${made.code === 0 ? "rbx look, and look whether everything still fits together" : "repair the place named above, then rbx make"}`);
    ctx.answer({ ok: made.code === 0, style: next.id, mood: light, made: made.answer });
    return made.code;
  },
};
