import { games } from "../lib/core/shelf.mjs";
import { readKinds, understand } from "../lib/core/understand.mjs";
import { listed, nearest, shorten } from "../lib/core/words.mjs";

const SIZE = { small: "small", normal: "normal", large: "large, begins with its first playable week" };

export default {
  name: "games",
  summary: "starter games, and what each kind of game needs",
  help: `rbx games                        the starter games of the kit
rbx games --kinds                all kinds of games the kit knows, also those without a starter
rbx games fishing                one starter or kind: loop, first ten minutes, questions for the person and for the rule, what is missing, the usual mistake
rbx games --say "a game like …"  which kind is meant by these words (English or Vietnamese)`,
  async run(args, ctx) {
    const { kinds: all, say, rest } = ctx.options(args, { flags: ["kinds"], values: ["say"] }), data = readKinds(ctx.kit.root), list = games(ctx.kit.root);
    const starterOf = (kind) => [kind.id, ...kind.start].map((id) => list.find((game) => game.id === id || game.kind === id || game.also?.includes(id))).find(Boolean) ?? null;
    if (say) {
      const wish = understand(say, data, { games: list });
      for (const line of wish.say) ctx.say(line);
      if (wish.questions.length > 0) ctx.say(`Ask the person: ${wish.questions.join(" ")}`);
      ctx.answer({ ok: true, ...wish });
      return 0;
    }
    if (rest.length > 0) {
      const id = rest.join("-").toLowerCase(), game = list.find((one) => one.id === id), kind = data.kinds.find((one) => one.id === (game?.kind ?? id));
      if (!game && !kind) { const near = nearest(id, [...list, ...data.kinds].map((one) => one.id)); ctx.fail(`There is no starter game and no kind "${rest.join(" ")}".`, `${near ? `Did you mean ${near}? ` : ""}rbx games --kinds lists all.`); }
      if (game) ctx.say(`${game.title ?? game.id}: ${game.say ?? ""}`), ctx.say(`Begin with: rbx new "My Game" --game ${game.id}`);
      if (kind) {
        const starter = starterOf(kind);
        ctx.say(`${kind.title}. ${kind.loop}`);
        for (const minute of [1, 3, 10]) ctx.say(`  Minute ${minute}: ${kind.first[minute]}`);
        ctx.say(`Players: ${kind.players.join(" to ")}. Size: ${SIZE[kind.size]}${kind.week ? ` (${kind.week})` : ""}. Look that fits: ${kind.style}.`);
        ctx.say(`Ask the person: ${kind.ask.join(" ")}`);
        ctx.say(`For the rule of the game: ${Object.values(kind.rule).join(" ")}`);
        ctx.say(`To feel the action it needs: ${kind.felt}.`);
        if (kind.foe) ctx.say(`Usual opponent: a ${kind.foe}, one that ${data.foes[kind.foe].say}. Its card asks for ${listed(Object.keys(data.foes[kind.foe].fields))}.`);
        if (kind.lacks.length > 0) ctx.say(`Not ready in the kit: ${listed(kind.lacks)}.`);
        ctx.say(`Usual mistake: ${kind.watch}`);
        if (!game) ctx.say(starter ? `Nearest starter: ${starter.id}. Begin with: rbx new "My Game" --game ${starter.id}` : `There is no starter for it yet. Begin with: rbx new "My Game" --kind ${kind.id}`);
      }
      ctx.answer({ ok: true, game: game ?? null, kind: kind ?? null, starter: kind ? starterOf(kind)?.id ?? null : game.id });
      return 0;
    }
    if (!all) {
      if (list.length === 0) ctx.say('There are no starter games in this version yet. rbx new "My Game" begins with a small finished collecting game.');
      else ctx.table(list.map((game) => [game.id, game.title ?? "", game.say ?? ""])), ctx.say('Begin with one: rbx new "My Game" --game ID');
      ctx.say("rbx games --kinds shows all kinds of games the kit can help with.");
    } else {
      ctx.table(data.kinds.map((kind) => [kind.id, kind.size, starterOf(kind)?.id ?? "-", shorten(kind.loop, 100)]));
      ctx.say("Columns: kind, size, nearest starter, what players do. rbx games KIND shows one of them.");
    }
    ctx.answer({ ok: true, games: list, ...(all ? { kinds: data.kinds.map((kind) => ({ id: kind.id, title: kind.title, loop: kind.loop, size: kind.size, style: kind.style, starter: starterOf(kind)?.id ?? null })) } : {}) });
    return 0;
  },
};
