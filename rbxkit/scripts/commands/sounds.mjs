import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join, relative } from "node:path";
import { nearest, plural } from "../lib/core/words.mjs";
import { OWN, soundSources } from "../lib/fx/hear.mjs";
import { render } from "../lib/fx/recipes.mjs";
import { measure, wav } from "../lib/fx/synth.mjs";

const FROM = { own: "own upload", store: "free sound of the Creator Store", builtin: "file that ships with Roblox", silent: "silent" };

export default {
  name: "sounds",
  summary: "lists the sounds of the kit, says who hears them in this game, and writes them as files for upload",
  help: `rbx sounds                     all sounds by group, one sentence each
rbx sounds coin win            where these sounds come from, with the store numbers
rbx sounds --check             which sounds this game uses and whether anybody hears them
rbx sounds --files             writes the sounds this game uses as .wav into out/sounds; with names only those, --all for every one
rbx sounds --page              the page of rbx effects, opened at the sounds: listen to all in the browser
A game takes the first source that is there: own upload, free store sound, built-in file, silence. Own numbers stand in
${OWN}. How to upload, and which sound for which moment: references/sound.md.`,
  async run(args, ctx) {
    const o = ctx.options(args, { flags: ["check", "files", "all", "page", "open", "write"] }), kit = ctx.kit.root, { sounds, groups } = JSON.parse(readFileSync(join(kit, "data", "sounds.json"), "utf8"));
    if (o.write) return (await ctx.command("effects", ["--write"], { quiet: false })).code;
    if (o.page) {
      const { writePage } = await import("../lib/fx/page.mjs"), file = writePage(kit, join(ctx.hasProject ? ctx.project.root : ctx.folder, "out", "effects.html"), { start: `sounds/${o.rest[0] ?? "coin"}` });
      if (o.open) (await import("../lib/cloud/open.mjs")).openPath(ctx, `${file}`);
      ctx.say(`${relative(ctx.folder, file) || file} is ready. Open it and choose "Sounds".`);
      ctx.answer({ ok: true, page: file });
      return 0;
    }
    const names = o.rest.map((id) => id.toLowerCase());
    for (const id of names) if (!sounds.some((s) => s.id === id)) { const near = nearest(id, sounds.map((s) => s.id)), some = sounds.filter((s) => s.use.includes(id)).map((s) => s.id); ctx.fail(`There is no sound "${id}".`, some.length ? `These fit the word: ${some.join(", ")}.` : near ? `Did you mean ${near}?` : "rbx sounds lists all of them."); }

    if (o.check) {
      const list = soundSources(kit, ctx.project.root), count = (from) => list.filter((s) => s.from === from).length, unknown = list.filter((s) => !s.known);
      ctx.table(list.map((s) => [s.id, s.known ? FROM[s.from] : "there is no such sound", s.uses[0]]));
      ctx.say(`${plural(list.length, "sound")}: ${count("own")} own, ${count("store")} from the store, ${count("builtin")} built in, ${count("silent") - unknown.length} silent.`);
      if (count("store")) ctx.say("Sounds of the store were chosen by name and length. Listen to them once in Studio before a release.");
      ctx.answer({ ok: unknown.length === 0, sounds: list });
      return unknown.length ? 1 : 0;
    }
    if (o.files) {
      const root = ctx.hasProject ? ctx.project.root : ctx.folder, wanted = names.length ? names : o.all || !ctx.hasProject ? sounds.map((s) => s.id) : soundSources(kit, root).filter((s) => s.known).map((s) => s.id), folder = join(root, "out", "sounds"), rows = [], done = new Set();
      mkdirSync(folder, { recursive: true });
      let bytes = 0;
      for (const id of wanted) {
        const s = sounds.find((one) => one.id === id), recipe = s?.made ?? id;
        if (!s || done.has(recipe)) continue;
        done.add(recipe);
        for (let v = 0; v < (s.variants ?? 1); v++) {
          const sound = render(recipe, v), data = wav(sound), name = `${recipe}${(s.variants ?? 1) > 1 ? `-${v + 1}` : ""}.wav`;
          writeFileSync(join(folder, name), data);
          bytes += data.length;
          rows.push({ name, seconds: Math.round(sound.seconds * 100) / 100, ...measure(sound) });
        }
      }
      ctx.say(`${plural(rows.length, "file")} in ${relative(ctx.folder, folder) || folder}, ${Math.round(bytes / 104857.6) / 10} MB. They are made by code and belong to you.`);
      ctx.say(`Upload: create.roblox.com, Creations, Development Items, Audio. An account without identity check may upload 100 sounds in 30 days for free (2,000 with it; read on 2026-12-23).`);
      ctx.say(`Then write the numbers into ${OWN}:`);
      ctx.say(`  return { coin = { 1234567, 1234568 }, ["music-day"] = 1234569 }`);
      if (ctx.hasProject && !existsSync(join(root, OWN))) ctx.say(`That file does not exist yet; Sounds.start(require("@game/ReplicatedStorage/Shared/Config/Sounds")) in the client reads it.`);
      ctx.answer({ ok: true, folder, files: rows });
      return 0;
    }
    if (names.length) {
      for (const id of names) {
        const s = sounds.find((one) => one.id === id);
        ctx.say(`${id}: ${s.use}`);
        for (const [number, title, maker, seconds] of s.store ?? []) ctx.say(`  store: ${number}  "${title}" by ${maker}, ${seconds} s`);
        if (s.builtin) ctx.say(`  built in: rbxasset://sounds/${s.builtin.file}${s.builtin.speed ? `, speed ${s.builtin.speed}` : ""}`);
        ctx.say(`  made by code: ${plural(s.variants ?? 1, "variant")}   rbx sounds ${id} --files`);
      }
      ctx.answer({ ok: true, sounds: sounds.filter((s) => names.includes(s.id)) });
      return 0;
    }
    for (const { id, use } of groups) { const some = sounds.filter((s) => s.group === id); if (some.length) { ctx.say(`${id[0].toUpperCase()}${id.slice(1)} (${use}):`); ctx.table(some.map((s) => [s.id, s.use])); } }
    ctx.say(`${sounds.length} sounds. Listen: rbx sounds --page --open. In code: Sounds.play("coin", position)`);
    ctx.answer({ ok: true, sounds: sounds.map(({ id, group, use }) => ({ id, group, use })) });
    return 0;
  },
};
