import { cpSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { convert, framesOf, picturesIn, report, savePictures, stylesOf, tagsOf } from "../lib/figma/figma-to-kit.mjs";
import { readStyles, toScript, toVariables } from "../lib/figma/styles-to-figma.mjs";
import { openHistory } from "../lib/core/history.mjs";
import { plural } from "../lib/core/words.mjs";

const UNTRIED = "This road was made after the pages of Figma and was never tried with the real program. Look at the result: rbx screens";

export default {
  name: "figma",
  summary: "optional: a design from Figma becomes a screen of the game, the colours of the game go to Figma and back",
  help: `Nobody needs Figma. Whoever designs there anyway saves a frame with the small plugin of the kit, and it becomes real Roblox objects.
rbx figma plugin                    puts the plugin into out/figma/plugin; in Figma: Plugins, Development, Import plugin from manifest
rbx figma from FILE                 the frame in this file becomes a screen; --name Shop, --frame "Phone", --force writes over an old one
rbx figma list FILE                 the frames in the file
rbx figma styles                    colours, fonts and measures of the game as variables for Figma: out/figma/variables.json
rbx figma styles --style neon       those of a style of the kit; --script writes a script for the tool use_figma of Figma's MCP server
rbx figma back FILE                 variables changed in Figma come back into world/ui.json; rbx undo takes it back
Words after a # in the name of a layer say what it does: Buy #button, Coins #value=coins, Goods #scroll. More: references/figma.md
${UNTRIED}.`,
  async run(args, ctx) {
    const given = ctx.options(args, { flags: ["force", "script"], values: ["name", "frame", "style"] }), [what, file] = given.rest, base = ctx.hasProject ? ctx.project.root : ctx.folder;
    const short = (path) => relative(base, path).replaceAll("\\", "/"), out = (...parts) => join(base, "out", "figma", ...parts);
    const read = () => {
      if (!file) ctx.fail("Say which file.", `rbx figma ${what} FILE`);
      const path = resolve(ctx.folder, file);
      if (!existsSync(path)) ctx.fail(`There is no file ${file}.`, "The plugin of the kit saves it into the download folder of the browser.");
      try { return JSON.parse(readFileSync(path, "utf8")); } catch { return ctx.fail(`${file} is no JSON.`, "In Figma: Plugins, RBXKit bridge, Save this frame for the kit."); }
    };
    const attempt = (call) => { try { return call(); } catch (error) { return ctx.fail(error.message, "rbx help figma explains what the file has to be."); } };

    if (what === "plugin") {
      cpSync(join(ctx.kit.root, "scripts", "lib", "figma", "plugin"), out("plugin"), { recursive: true });
      ctx.say(`The plugin lies in ${short(out("plugin"))}. In the Figma desktop program: menu, Plugins, Development, Import plugin from manifest, then choose manifest.json there.`);
      ctx.say(UNTRIED + ".");
      ctx.answer({ ok: true, folder: out("plugin") });
      return 0;
    }
    if (what === "list") {
      const frames = attempt(() => framesOf(read())).map((frame) => ({ name: tagsOf(frame.name).title, width: Math.round(frame.size?.x ?? frame.absoluteBoundingBox?.width ?? 0), height: Math.round(frame.size?.y ?? frame.absoluteBoundingBox?.height ?? 0) }));
      ctx.table(frames.map((frame) => [frame.name, `${frame.width} x ${frame.height}`]));
      ctx.answer({ ok: true, frames });
      return 0;
    }
    if (what === "from") {
      const json = read(), name = given.name ?? tagsOf(attempt(() => framesOf(json))[0]?.name).title.replace(/[^A-Za-z0-9]+(.)?/g, (_, next) => (next ?? "").toUpperCase());
      if (!/^[A-Z][A-Za-z0-9]*$/.test(name)) ctx.fail(`"${name}" cannot be the name of a module.`, "Give one with a capital letter: --name Shop");
      const target = ctx.hasProject ? ctx.project.path("src", "ReplicatedStorage", "Client", "Screens", `${name}.luau`) : out(`${name}.luau`);
      if (existsSync(target) && !given.force) ctx.fail(`${short(target)} is there already.`, "Another --name, or --force to write over it. What was changed by hand in it is lost then.");
      const done = attempt(() => convert(json, { frame: given.frame, name, images: picturesIn(json, name) }));
      mkdirSync(dirname(target), { recursive: true });
      writeFileSync(target, done.luau);
      const saved = savePictures(done, json, join(base, "assets", "screens"));
      ctx.say(`${short(target)}: ${report(done)}`);
      if (saved.saved.length) ctx.say(`${plural(saved.saved.length, "picture")} in assets/screens. Until they are uploaded, their places stay empty: rbx screens --pictures assets/screens shows them. After the upload: Pictures.use({ ["${done.pictures[0].name}"] = "rbxassetid://NUMBER" }) before UI.start.`);
      if (saved.missing.length) ctx.say(`Not in the file: ${saved.missing.join(", ")}. Only the plugin puts pictures into it.`);
      ctx.say(UNTRIED + ".");
      ctx.answer({ ok: true, file: target, pictures: saved.saved, missing: saved.missing, notes: done.notes });
      return 0;
    }
    if (what === "styles") {
      const all = attempt(() => readStyles(join(ctx.kit.root, "styles"))), own = !given.style && ctx.hasProject && existsSync(ctx.project.path("world", "ui.json"));
      if (given.style && !all[given.style]) ctx.fail(`There is no style "${given.style}".`, `There are: ${Object.keys(all).join(", ")}.`);
      const chosen = own ? { game: JSON.parse(readFileSync(ctx.project.path("world", "ui.json"), "utf8")) } : given.style ? { [given.style]: all[given.style] } : all, json = toVariables(chosen), target = out(given.script ? "variables.js" : "variables.json");
      mkdirSync(dirname(target), { recursive: true });
      writeFileSync(target, given.script ? toScript(json) : JSON.stringify(json, null, 1));
      ctx.say(`${short(target)}: ${plural(Object.keys(json.meta.variables).length, "variable")} of ${own ? "this game" : plural(Object.keys(chosen).length, "style")}. ${given.script ? "The assistant sends it through the tool use_figma." : "In Figma: Plugins, RBXKit bridge, Bring the styles of the kit."}`);
      ctx.answer({ ok: true, file: target });
      return 0;
    }
    if (what === "back") {
      const styles = attempt(() => stylesOf(read())), names = Object.keys(styles), id = given.style ?? (styles.game ? "game" : names[0]), target = ctx.project.path("world", "ui.json");
      if (!styles[id]) ctx.fail(`There is no style "${id}" in the file.`, `There are: ${names.join(", ")}.`);
      if (!given.style && !styles.game && names.length > 1) ctx.fail(`The file holds ${names.length} styles.`, `Say which one: --style ${names[0]}`);
      const old = JSON.parse(readFileSync(target, "utf8")), lay = (a, b) => { for (const [key, value] of Object.entries(b)) if (key !== "id") a[key] = value && typeof value === "object" && !Array.isArray(value) ? lay(a[key] ?? {}, value) : value; return a; };
      openHistory(ctx.project.root).keep("figma");
      writeFileSync(target, JSON.stringify(lay(old, styles[id]), null, "\t") + "\n");
      ctx.say(`${short(target)} has the values from Figma. Now: rbx make, then rbx screens. It says when words can no longer be read on a colour.`);
      ctx.answer({ ok: true, file: target });
      return 0;
    }
    return ctx.fail(what ? `rbx figma knows no "${what}".` : "Say what to do.", "from FILE, list FILE, styles, back FILE or plugin. rbx help figma explains them.");
  },
};
