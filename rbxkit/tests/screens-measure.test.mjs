// rbx screens finds what it promises: each planted fault by its name, and nothing on a good screen. Then the command itself, on the
// screens of the kit and in a project.
import assert from "node:assert/strict";
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { craft, craftTools } from "../scripts/lib/screens/craft.mjs";
import { compare, fadeAt, measure } from "../scripts/lib/screens/measure.mjs";
import { calculate, namesOf } from "../scripts/lib/screens/numbers.mjs";
import { ownFaults } from "../scripts/lib/screens/own.mjs";
import { checkStyle, fontWeights, readStyle, styleIds, styleToLuau } from "../scripts/lib/screens/style.mjs";

const HERE = dirname(fileURLToPath(import.meta.url)), KIT = join(HERE, "..");
const room = (t) => { const folder = mkdtempSync(join(tmpdir(), "rbxkit-screens-")); t.after(() => rmSync(folder, { recursive: true, force: true, maxRetries: 10 })); return folder; };

test("every planted fault is found by its name, a good screen is left in peace", async (t) => {
  const ctx = makeContext({ folder: HERE, quiet: true }), folder = room(t);
  if (!ctx.tools.find("lune")) return t.skip("Lune is not here");
  const subject = { story: join(HERE, "screens-planted.luau"), mounts: [] }, { names, faults } = await namesOf(ctx, subject, folder);
  assert.deepEqual(faults, []);
  const tools = craftTools(KIT), shots = await calculate(ctx, subject, folder, names.map((screen) => ({ screen, size: "phone" })));
  for (const shot of shots) {
    assert.equal(shot.fault, undefined, `${shot.screen}: ${shot.fault}`);
    const found = [...measure(shot), ...craft(shot, tools)], kind = shot.screen.split(" ")[0], say = found.map((one) => `${one.check}: ${one.say}`).join("\n");
    if (kind === "good") assert.deepEqual(found, []);
    else assert.ok(found.some((one) => one.check === kind), `${shot.screen} was not found. Found: ${say || "nothing"}`);
    assert.ok(found.every((one) => one.say && one.do && one.path), "every finding says what, where and what to do");
  }
  assert.ok(names.length >= 30);
});

test("words that stay small on a large screen are found", () => {
  const node = (px, high) => ({ path: "Hud.Plate.Name", name: "Name", shown: true, text: { words: "Willow Rod", scaled: true, px, w: px * 5, h: px, room: [high * 6, high], lines: 1 } });
  const shot = (px, high) => ({ nodes: [node(px, high)] });
  assert.equal(compare(shot(15, 20), shot(15, 34)).length, 1);
  assert.equal(compare(shot(15, 20), shot(26, 34)).length, 0);
});

test("a gradient is calculated at the point where the words stand", () => {
  const plate = { x: 0, y: 0, w: 200, h: 40, gradient: { kind: "Linear", turn: 0, scale: 1, clear: [[0, 1], [0.5, 0], [1, 1]], colors: [[0, 1, 0, 0], [1, 0, 0, 1]], offset: [0, 0] } };
  assert.equal(fadeAt(plate, 100, 20).left, 1);
  assert.ok(fadeAt(plate, 1, 20).left < 0.02);
  assert.ok(Math.abs(fadeAt(plate, 150, 20).tint[2] - 0.75) < 0.01);
});

test("the six styles are good, differ, and a spoiled one is found", () => {
  const fonts = fontWeights(KIT), ids = styleIds(KIT);
  assert.deepEqual(ids, ["hearth", "island", "lantern", "neon", "orbit", "sunny"]);
  const styles = ids.map((id) => readStyle(KIT, id));
  for (const style of styles) assert.deepEqual(checkStyle(style, fonts), [], style.id);
  for (const what of [(s) => s.colors.main, (s) => s.fonts.title.family, (s) => s.shape.skin]) assert.equal(new Set(styles.map(what)).size, 6);
  const spoil = (change) => { const style = structuredClone(readStyle(KIT, "sunny")); change(style); return checkStyle(style, fonts).join(" "); };
  assert.match(spoil((s) => { s.colors.text = "#BBAA88"; }), /contrast/);
  assert.match(spoil((s) => { s.fonts.title.family = "Fredoka"; }), /does not come with Roblox.*FredokaOne/);
  assert.match(spoil((s) => { s.fonts.text.weight = "Light"; s.fonts.text.family = "Oswald"; }), /has no weight|^$/);
  assert.match(spoil((s) => { s.colors.main = "#5865F2"; s.colors.second = "#7A3FF0"; }), /violet/);
  assert.match(spoil((s) => { delete s.colors.gold; }), /colors\.gold/);
  // colours mean the same in every game, and two families of letters are enough
  assert.match(spoil((s) => { s.colors.good = "#1FA2E0"; }), /colors\.good means "what can be done now"/);
  assert.match(spoil((s) => { s.colors.main = "#EA4A3C"; }), /colors\.main .* is nearly colors\.bad/);
  assert.match(spoil((s) => { s.fonts.number.family = "Oswald"; }), /3 families of letters/);
  assert.match(styleToLuau({ id: "x", colors: { main: "#FFF" }, end: [1, 2] }), /\["end"\] = \{ 1, 2 \}/);
});

// A small game in the layout of the kit, in a folder that is gone after the test.
function game(t, style = "island") {
  const root = join(room(t), "game"), at = (...parts) => join(root, ...parts), put = (file, text) => { mkdirSync(dirname(at(file)), { recursive: true }); writeFileSync(at(file), text); };
  put("rbxkit.json", JSON.stringify({ name: "game", style }));
  cpSync(join(KIT, "core/ReplicatedStorage/Kit"), at("src/ReplicatedStorage/Kit"), { recursive: true });
  put("src/ReplicatedStorage/Shared/Config/Style.luau", styleToLuau(readStyle(KIT, style)));
  put("src/ReplicatedStorage/Shared/Messages.luau", `--!strict\nlocal Net = require("@game/ReplicatedStorage/Kit/Net")\nreturn Net.define({ buy = { from = "client", args = { Net.id(24) } } })\n`);
  put("src/ServerScriptService/Data/Template.luau", "return { coins = 0, things = {} }\n");
  put("src/ReplicatedStorage/Client/Screens/Hud.luau", `local UI = require("@game/ReplicatedStorage/Kit/Client/UI")\nlocal Hud = {}\nfunction Hud.start()\n\tUI.hud({ money = { { key = "coins", icon = "coin" } }, buttons = { { name = "Shop", icon = "shop" } } })\nend\nreturn Hud\n`);
  const look = async (...args) => { const own = makeContext({ folder: root, quiet: true }), { default: command } = await import("../scripts/commands/screens.mjs"); const code = await command.run(["--numbers", ...args], own); return { code, ...own.answered }; };
  return { at, put, look };
}

test("the examples of references/screens.md work as they stand there", async (t) => {
  if (!makeContext({ folder: HERE, quiet: true }).tools.find("lune")) return t.skip("Lune is not here");
  const { put, look } = game(t, "hearth"), guide = readFileSync(join(KIT, "references/screens.md"), "utf8"), blocks = [...guide.matchAll(/```lua\n([\s\S]*?)```/g)].map((match) => match[1]);
  const [path, ...lines] = blocks[0].trimEnd().split("\n");
  assert.match(path, /Screens\/Baker\.luau$/);
  assert.ok(lines.filter((line) => line.trim()).length <= 45, "a new window must stay short");
  put(path.replace("-- ", ""), lines.join("\n"));
  const hud = blocks.find((block) => block.startsWith("UI.hud{"));
  put("tests/screens.luau", `return { show = { always = function(UI)\n${hud}\nend } }\n`);
  const [, start, code] = /```lua\n-- (src\S+)\n([\s\S]*?)```/.exec(readFileSync(join(KIT, "references/first-minute.md"), "utf8"));
  put(start, code);
  const seen = await look();
  assert.deepEqual([seen.rows, seen.screens], [[], ["hud", "Baker", "always"]]);
  for (const word of ["Baker", "ORDER"]) assert.ok(guide.includes(word));
});

test("rbx screens looks at every screen of a game and finds what somebody broke in it", async (t) => {
  const ctx = makeContext({ folder: HERE, quiet: true });
  if (!ctx.tools.find("lune")) return t.skip("Lune is not here");
  const { at, put, look } = game(t);
  const shop = `local Messages = require("@game/ReplicatedStorage/Shared/Messages")\nlocal Shop = require("@game/ReplicatedStorage/Kit/Client/Screens/Shop")\nlocal Screen = {}\nfunction Screen.start()\n\tShop.start({ title = "Stall", money = { key = "coins", icon = "coin" }, goods = { { id = "rod", name = "Willow Rod", price = 40, icon = "rod" } }, buy = function(id) Messages.buy:send(id) end })\nend\nreturn Screen\n`;
  put("src/ReplicatedStorage/Client/Screens/Shop.luau", shop);

  const good = await look();
  assert.deepEqual([good.code, good.ok, good.screens, good.rows], [0, true, ["hud", "Shop"], []]);
  assert.equal(JSON.parse(readFileSync(at("out/report.json"), "utf8")).screens.ok, true);
  assert.equal(existsSync(at("out/screens/.work")), false);

  put("tests/screens.luau", `return { data = { coins = 7 }, show = { full = function(UI)\n\tUI.text("Your basket is full, and nobody can read this line to its end on a phone", { size = "title" }).Parent = UI.box(300, 40, { Position = UDim2.fromOffset(400, 40), Parent = UI.layer("Notes") })\nend } }\n`);
  const own = await look("--size", "phone");
  assert.equal(own.code, 1);
  assert.deepEqual(own.screens, ["hud", "Shop", "full"]);
  assert.ok(own.rows.some((row) => row.name === "full" && /out of the screen/.test(row.say)), JSON.stringify(own.rows));

  put("src/ReplicatedStorage/Client/Screens/Shop.luau", shop.replace('title = "Stall"', "title = nil + 1"));
  const broken = await look("hud");
  assert.ok(broken.code === 1 && broken.rows.some((row) => /Shop/.test(row.say) && /arithmetic/.test(row.say)), JSON.stringify(broken.rows));
  await assert.rejects(look("Shp"), /There is no screen "Shp"/);
});

test("rbx check calculates the windows of a game and names the one that is bad", async (t) => {
  const ctx = makeContext({ folder: HERE, quiet: true });
  if (!ctx.tools.find("lune")) return t.skip("Lune is not here");
  const { at, put } = game(t), root = at(), ask = () => ownFaults({ root, kitRoot: KIT, find: (name) => ctx.tools.find(name), run: ctx.run });
  const good = await ask();
  assert.deepEqual([good.findings, good.count], [[], 1]);
  put("src/ReplicatedStorage/Client/Screens/Pets.luau", `local UI = require("@game/ReplicatedStorage/Kit/Client/UI")\nlocal Pets = {}\nfunction Pets.start()\n\tUI.window({ name = "Pets", title = "Pets", body = function(body)\n\t\tUI.box(nil, 57, {}, { UI.row("across", 8), UI.button({ text = "Feed" }), UI.button({ text = "Walk" }) }).Parent = body\n\t\tUI.text("Give them water", { size = 9, props = { Position = UDim2.fromOffset(0, 90) } }).Parent = body\n\tend })\nend\nreturn Pets\n`);
  const bad = await ask(), say = bad.findings.map((one) => `${one.screen} ${one.check} ${one.sizes.join("+")}`);
  assert.deepEqual(say.filter((one) => /two-main|small-words|letters/.test(one)).map((one) => one.split(" ")[0]), say.map(() => "Pets"));
  assert.ok(say.some((one) => one === "Pets two-main phone+desktop"), say.join("; "));
  assert.ok(bad.findings.every((one) => one.say && one.do && one.state));
  assert.equal(existsSync(at("out/check/screens")), false);
});
