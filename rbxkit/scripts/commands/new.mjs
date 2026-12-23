import { existsSync, mkdirSync, realpathSync } from "node:fs";
import { basename, dirname, join, relative, resolve } from "node:path";
import { findProject } from "../lib/core/context.mjs";
import { createProject, isEmpty, lookOf } from "../lib/core/project.mjs";
import { games, moods, styles, usualMood } from "../lib/core/shelf.mjs";
import { pageTexts, readKinds, understand } from "../lib/core/understand.mjs";
import { folderName, listed, nearest, plural, shorten } from "../lib/core/words.mjs";

const real = (path) => { try { return realpathSync(path); } catch { return path; } };

export default {
  name: "new",
  summary: "makes a new game that can be played at once",
  help: `rbx new "My Game"                                      a small finished game: collect ten coins, bring them to the landmark
rbx new "My Game" --say "a fishing game with my friends"  reads the wish and chooses kind, starter and style from it
      --game ID     a starter game            rbx games lists them
      --kind ID     what it shall become, when there is no starter for it: rbx games --kinds
      --style ID    the look                  rbx styles lists them
      --mood ID     the light                 rbx styles ID lists the moods that fit
      --seed N      another number, another world of the same kind
      --folder F    another folder than the name of the game
It copies everything the game needs into its own folder, so it goes on working when the kit changes, and makes the place at once.
It works without internet, never overwrites anything and needs no account.`,
  async run(args, ctx) {
    const given = ctx.options(args, { values: ["game", "kind", "style", "mood", "seed", "say", "folder"] }), kit = ctx.kit.root;
    const kinds = readKinds(kit), said = given.say?.trim() ?? "", decided = kinds.kinds.find((kind) => kind.id === (given.kind ?? games(kit).find((game) => game.id === given.game)?.kind))?.id ?? null;
    // Whoever names the kind has decided: the words then only tell the look, the players, the numbers. Text and questions are those of this kind.
    const understood = said || decided ? understand(said, kinds, { games: games(kit), styles: styles(kit), asNew: true, kind: decided }) : null, wish = said ? understood : null;
    const title = (given.rest.join(" ").trim() || wish?.title || "").replace(/\s+/g, " ").slice(0, 60);
    if (!title) ctx.fail("The game needs a name.", 'For example: rbx new "Ramen Rush". A working name is enough, it can change later.');
    if (/[\u0000-\u001f]/.test(title)) ctx.fail("The name holds signs that cannot be written.", "Use letters, digits and spaces.");

    // Where to. Never inside another project or inside the kit, never over something.
    const folder = resolve(ctx.folder, given.folder ?? folderName(title)), name = folderName(given.folder ? basename(folder) : title), inside = findProject(dirname(folder));
    if (inside) ctx.fail(`This folder is already the game "${basename(inside)}".`, "A new game gets its own folder beside it: go one folder up and run the same command again.");
    if (!relative(real(kit), real(existsSync(folder) ? folder : dirname(folder))).startsWith("..")) ctx.fail("This is the folder of RBXKit itself. A game in here would be lost with the next update.", "Go into a folder of your own, for example Documents, and run the same command again.");
    if (existsSync(folder) && !isEmpty(folder)) ctx.fail(`The folder ${basename(folder)} exists already and is not empty. Nothing was changed.`, `Take another name, or another folder: rbx new "${title}" --folder ${basename(folder)}-2`);

    const pick = (word, list, what, how) => { if (list.some((one) => one.id === word)) return word; const near = nearest(word, list.map((one) => one.id)); return ctx.fail(`There is no ${what} "${word}".`, `${near ? `Did you mean ${near}? ` : ""}${list.length > 0 ? `There are: ${list.map((one) => one.id).join(", ")}.` : how}`); };
    const allGames = games(kit), allStyles = styles(kit), allMoods = moods(kit);
    const wanted = given.kind ? pick(given.kind, kinds.kinds, "kind of game", "") : null;
    const starter = given.game ? pick(given.game, allGames, "starter game", "This version of the kit has no starter games yet. Without --game it begins with the small collecting game.") : (wanted ? [wanted, ...kinds.kinds.find((one) => one.id === wanted).start].map((id) => allGames.find((one) => one.id === id || one.kind === id || one.also?.includes(id))?.id).find(Boolean) : wish?.starter) ?? null;
    const game = allGames.find((one) => one.id === starter);
    const kind = kinds.kinds.find((one) => one.id === (wanted ?? wish?.kind ?? game?.kind));
    // A starter keeps the look it was made for, unless it brings a plan for the look the wish speaks of.
    const wishedStyle = wish?.style && (!game || wish.style === game.style || lookOf(kit, starter, wish.style)) ? wish.style : null;
    const style = given.style ? pick(given.style, allStyles, "style", "The styles of the kit are missing.") : wishedStyle ?? game?.style ?? (wanted ? kind.style : null) ?? "island";
    const mood = given.mood ? pick(given.mood, Object.keys(allMoods).map((id) => ({ id })), "mood", "The moods of the kit are missing.") : wish?.mood && allMoods[wish.mood] && (!game || allStyles.find((one) => one.id === style)?.moods.includes(wish.mood)) ? wish.mood : usualMood(kit, starter, style);
    const seed = given.seed === undefined ? 7 : Number(given.seed);
    if (!Number.isInteger(seed) || seed < 0 || seed > 2 ** 31) ctx.fail(`--seed needs a whole number, not "${given.seed}".`, "For example: --seed 12");

    try { mkdirSync(dirname(folder), { recursive: true }); } catch { ctx.fail(`The folder ${dirname(folder)} cannot be written to.`, "Go into a folder of your own and run the same command again."); }
    const texts = pageTexts({ kind, game, wish: wish && { ...wish, text: given.say.trim() }, title });
    let made;
    try {
      made = createProject(ctx, { name, title, folder, style, mood, seed, kind: kind?.id ?? game?.kind ?? "collector", starter, texts, size: wish?.plan ?? kind?.size ?? "small", answers: wish ? { wish: given.say.trim(), ...(wish.numbers ? { numbers: wish.numbers } : {}), ...(wish.players ? { players: wish.players } : {}), ...(wish.likes.length > 0 ? { likes: wish.likes } : {}) } : {} });
    } catch (error) {
      if (["EACCES", "EPERM", "EROFS"].includes(error.code)) ctx.fail(`The folder ${dirname(folder)} cannot be written to.`, "Go into a folder of your own and run the same command again.");
      if (error.code === "ENOSPC") ctx.fail("The disk is full. Nothing was left behind.", "Make room and run the same command again.");
      throw error;
    }

    const shown = relative(process.cwd(), folder) || ".";
    if (understood) for (const line of understood.say) ctx.say(line);
    // A list of words understands less than the assistant who talks with the person, so the choice is handed over plainly.
    if (wish && !kind) ctx.say('Choose the kind yourself when it is clear from the conversation: rbx games --kinds lists them, rbx games ID says what the first ten minutes need. Then write it into rbxkit.json ("kind") and GAME.md. When it is not clear, ask.');
    ctx.say(`"${title}" lies in ${shown}: ${game ? `the starter game "${game.title ?? game.id}"` : "a small collecting game to begin with"}, style ${style}, light ${mood}, ${plural(made.files, "file")}.`);
    let make = null, next = `cd ${/\s/.test(shown) ? `"${shown}"` : shown}, then rbx check`;
    if (ctx.tools.find("lune") && ctx.tools.find("rojo")) {
      make = await ctx.command("make", [], { folder });
      if (make.code === 0) ctx.say(`The place is ready: ${join(shown, make.answer.place)}. It opens in Roblox Studio with a double click.`);
      else ctx.say(...make.said.slice(0, 1)), (next = "repair the place named above, then rbx make");
    } else next = `rbx doctor --fix, then rbx make in ${shown}`;
    if (understood?.questions.length > 0) ctx.say(`Ask the person, one after the other: ${understood.questions.slice(0, 3).join(" ")}`);
    ctx.say(`Next: ${next}`);
    ctx.answer({ ok: !make || make.code === 0, name, title, folder, starter: starter ?? "template", kind: kind?.id ?? null, style, mood, seed, files: made.files, place: make?.code === 0 ? join(folder, make.answer.place) : null, made: make?.answer ?? null, wish: wish ? { ...wish, say: undefined, read: wish.say } : null, next });
    return !make || make.code === 0 ? 0 : 1;
  },
};
