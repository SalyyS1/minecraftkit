import { copyFileSync, existsSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { nearest, plural } from "../lib/core/words.mjs";
import { craft, craftTools } from "../lib/screens/craft.mjs";
import { SIZES, drawAll } from "../lib/screens/draw.mjs";
import { compare, measure, tidy } from "../lib/screens/measure.mjs";
import { calculate, kitSubject, namesOf, projectSubject } from "../lib/screens/numbers.mjs";
import { localPictures } from "../lib/screens/pictures.mjs";
import { sheet } from "../lib/screens/sheet.mjs";
import { checkStyle, fontWeights, readStyle, styleIds } from "../lib/screens/style.mjs";

const SHEETS = ["icons", "parts", "signs", "portraits"]; // of the kit: collections to look at, not screens of a game
const MOST = Number(process.env.RBX_MOST ?? 24); // findings that are printed; out/report.json holds all of them

export default {
  name: "screens",
  summary: "pictures of every window and the HUD without Studio, and what is wrong with them on phone, tablet and monitor",
  help: `rbx screens                     the HUD and every window of this game, on a small phone, a tablet and a monitor
rbx screens Shop hud            only these
rbx screens --size phone,wide   phone (667 x 375), wide (844 x 390), tablet (1024 x 768), desktop (1920 x 1080)
rbx screens --numbers           only calculates, no pictures: about one second
rbx screens --long              as if every text were 40 percent longer, as in German or Russian
rbx screens --kit               the ready screens of the kit in the style of this game: what UI, Icons and Kit/Client/Screens can do
rbx screens --style neon        the same in another style, also outside of a project; --style all compares them
rbx screens --kit --states      the same windows on their other days: empty, loading, failed, full, one thing, fifty, long words
rbx screens --pictures FOLDER   with drawn pictures that are not uploaded yet: FOLDER/icons/sunny.png, names as in data/pictures.json
rbx screens --kit icons parts   a sheet of all icons, a sheet of all buttons, bars and switches; portraits: the moods of the creatures
rbx screens --out FOLDER        where the pictures go (usually out/screens)

It writes out/screens/SCREEN-SIZE.png and one sheet for each size, sheet-phone.jpg and so on, small enough to be read by an assistant.
Look at the sheets: numbers find what is cut off, too small, covered or hard to read, but only eyes see whether it is beautiful.
Pictures need r-interface, a separate free program: rbx doctor --fix --with r-interface. Without it everything is still measured.
Values that a game wants to show stand in tests/screens.luau: return { data = { coins = 320 }, show = { full = function(UI) … end } }`,
  async run(args, ctx) {
    const given = ctx.options(args, { flags: ["numbers", "long", "kit", "states"], values: ["style", "out", "pictures"], many: ["size"] });
    const project = ctx.hasProject ? ctx.project : null, ids = styleIds(ctx.kit.root), ofKit = given.kit || given.states || Boolean(given.style) || !project;
    const out = given.out ? resolve(ctx.folder, given.out) : project ? project.path("out", "screens") : join(ctx.folder, "out", "screens"), work = join(out, ".work");
    const sizes = given.size ?? ["phone", "tablet", "desktop"];
    for (const size of sizes) if (!SIZES[size]) ctx.fail(`There is no size "${size}".`, `Sizes: ${Object.entries(SIZES).map(([name, one]) => `${name} (${one.w} x ${one.h})`).join(", ")}.`);
    if (given.style && given.style !== "all" && !ids.includes(given.style)) ctx.fail(`There is no style "${given.style}".`, `Styles: ${ids.join(", ")}, or all.`);
    if (!ofKit && !existsSync(project.path("src", "ReplicatedStorage", "Shared", "Config", "Style.luau"))) ctx.fail("The style of the screens is not written yet.", "Run rbx make first.");
    if (!ofKit && !existsSync(project.path("src", "ReplicatedStorage", "Kit", "Client", "UI.luau"))) ctx.fail("This project has no Kit/Client/UI.luau, so there are no screens of the kit in it.", "rbx renew brings the kit files of a project up to date.");

    // whose screens: one subject for each style
    const styles = !ofKit ? [null] : given.style === "all" ? ids : [given.style ?? project?.config.style ?? ids[0]], fonts = fontWeights(ctx.kit.root);
    mkdirSync(work, { recursive: true });
    const subjects = styles.map((id) => {
      const own = id && project && id === project.config.style && existsSync(project.path("world", "ui.json")) ? "world/ui.json" : null;
      const style = id ? readStyle(ctx.kit.root, id, own ? project.path("world", "ui.json") : undefined) : null;
      return { id, style, faults: style ? checkStyle(style, fonts) : [], ...(id ? kitSubject(ctx, style, work) : projectSubject(ctx)) };
    });
    if (given.pictures) {
      const from = resolve(ctx.folder, given.pictures), file = join(work, "Pictures.luau"), { text, count } = localPictures(ctx.kit.root, from);
      if (!count) ctx.fail(`No picture of the kit lies in ${from}.`, "The names stand in data/pictures.json, for example icons/sunny.png.");
      writeFileSync(file, text);
      for (const subject of subjects) subject.mounts.push(["ReplicatedStorage/Kit/Client/Lists/Pictures", file]);
    }
    const tools = craftTools(ctx.kit.root), known = await namesOf(ctx, subjects[0], work), rows = [];
    for (const fault of known.faults) rows.push({ name: "screens", state: "bad", say: fault.split("\n")[0], do: "This screen did not start. Repair the line that is named." });
    const names = given.rest.length === 0 ? known.names.filter((name) => ofKit ? !SHEETS.includes(name) && name.includes("-") === Boolean(given.states) : true) : given.rest.map((word) => {
      const name = known.names.find((one) => one.toLowerCase() === word.toLowerCase());
      if (!name) { const near = nearest(word, known.names); ctx.fail(`There is no screen "${word}"${ofKit ? " in the kit" : " in this game"}.`, `${near ? `Did you mean ${near}? ` : ""}There are: ${known.names.join(", ")}.`); }
      return name;
    });

    // measure everything; draw when the program for it is here
    const tool = given.numbers ? null : ctx.tools.find("r-interface"), shots = [], long = Boolean(given.long);
    for (const subject of subjects) {
      const wanted = sizes.flatMap((size) => names.map((screen) => ({ screen, size, long })));
      const plain = await calculate(ctx, subject, work, wanted);
      let drawn = [];
      if (tool) drawn = await drawAll(ctx, tool, sizes.map((size) => ({ subject, screens: names, size, long, folder: join(work, `${subject.id ?? "own"}-${size}`) })));
      for (const one of plain) {
        const picture = drawn.find((shot) => shot.screen === one.screen && shot.size === one.size), shot = picture?.nodes.length ? { ...picture, fault: picture.fault ?? one.fault } : { ...one, picture: picture?.picture ?? null, drawFault: picture?.fault };
        shots.push({ ...shot, style: subject.id, found: shot.fault || (ofKit && SHEETS.includes(one.screen)) ? [] : tidy([...measure(shot), ...craft(shot, tools)]) });
      }
      for (const fault of subject.faults) rows.push({ name: `style ${subject.id}`, state: "bad", say: fault, file: project && subject.id === project.config.style ? "world/ui.json" : `styles/${subject.id}/ui.json`, do: "rbx styles puts the colours and fonts back." });
    }

    for (const large of shots) { // the same screen on small glass
      const small = shots.find((shot) => shot.style === large.style && shot.screen === large.screen && shot.view.h < 600);
      if (small && large.view.h > 600 && !small.fault && !large.fault) large.found.push(...compare(small, large));
    }

    // the same fault on three glasses is one row
    const groups = new Map();
    for (const shot of shots) {
      const title = `${shot.style && subjects.length > 1 ? `${shot.style} ` : ""}${shot.screen}`;
      if (shot.fault) { const row = { name: title, state: "bad", say: `This screen stops with an error: ${shot.fault.split("\n")[0]}`, do: "Repair the line that is named." }; if (!rows.some((old) => old.name === title && old.say === row.say)) rows.push(row); continue; }
      for (const one of shot.found) {
        const key = `${title}|${one.check}|${one.state}|${one.path}`, old = groups.get(key);
        if (old) old.sizes.push(shot.size);
        else groups.set(key, { name: title, state: one.state, check: one.check, say: one.say, do: one.do, path: one.path, sizes: [shot.size] });
      }
    }
    for (const one of groups.values()) rows.push({ ...one, say: `${one.say} (${one.sizes.length === sizes.length && sizes.length > 1 ? "every size" : one.sizes.join(", ")})` });
    rows.sort((a, b) => (a.state === b.state ? 0 : a.state === "bad" ? -1 : 1));

    // pictures and sheets
    const sheets = [];
    if (shots.some((shot) => shot.picture)) {
      for (const subject of subjects) for (const size of sizes) {
        const list = shots.filter((shot) => shot.style === subject.id && shot.size === size && shot.picture), before = subjects.length > 1 ? `${subject.id}-` : "";
        const files = list.map((shot) => { const file = join(out, `${before}${shot.screen}-${size}${long ? "-long" : ""}.png`); copyFileSync(shot.picture, file); return file; });
        for (let i = 0; i < files.length; i += 12) {
          const file = join(out, `sheet-${before}${size}${long ? "-long" : ""}${files.length > 12 ? `-${i / 12 + 1}` : ""}.jpg`), part = files.slice(i, i + 12);
          sheet(file, part, { columns: part.length > 6 ? 3 : Math.min(2, part.length), names: list.slice(i, i + 12).map((shot) => shot.screen) });
          sheets.push(file);
        }
      }
    }
    rmSync(work, { recursive: true, force: true });

    const bad = rows.filter((row) => row.state === "bad").length, look = rows.filter((row) => row.state === "look").length, count = `${plural(names.length, "screen")}${subjects.length > 1 ? ` in ${subjects.length} styles` : ""} on ${plural(sizes.length, "size")}`;
    ctx.table(rows.slice(0, MOST).map((row) => [row.name, row.state, `${row.say} ${row.do ?? ""}`.trim()]));
    if (rows.length > MOST) ctx.say(`${rows.length - MOST} more${project ? ", see out/report.json" : ": ask for single screens"}.`);
    if (sheets.length) ctx.say(`Look at ${sheets.length === 1 ? "the sheet" : "the sheets"}: ${sheets.map((file) => (project ? file.slice(project.root.length + 1) : file).replaceAll("\\", "/")).join(", ")}`);
    else if (!given.numbers) ctx.say(tool ? `No picture could be drawn: ${shots.find((shot) => shot.drawFault)?.drawFault ?? "the program gave none"}. Everything was measured without it.` : "No pictures: r-interface is not here. Everything was measured. After a yes of the person: rbx doctor --fix --with r-interface");
    if (sheets.length && shots.some((shot) => shot.picture && shot.nodes.some((node) => node.class === "ViewportFrame"))) ctx.say("Faces and models in small 3D windows (ViewportFrame) stay empty in these pictures: the program does not draw them on every computer. In Roblox they are there.");
    if (shots.some((shot) => shot.noFonts)) ctx.say("The words are missing in the pictures, because the fonts of Roblox come with Studio. With Studio on this computer they appear.");
    ctx.say(bad ? `Not good yet: ${bad} to repair${look ? `, ${look} to look at` : ""} (${count}).` : `${count}: nothing to repair${look ? `, ${look} to look at` : ""}.`);
    if (project && !given.style) await ctx.report(ofKit ? "kitScreens" : "screens", { ok: bad === 0, rows, screens: names, sizes, pictures: sheets.length > 0 });
    ctx.answer({ ok: bad === 0, screens: names, sizes, rows, sheets });
    return bad ? 1 : 0;
  },
};
