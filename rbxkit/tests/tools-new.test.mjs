// rbx new, add, styles and renew with the real template, core and world kit: what a person gets in the first minute.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, symlinkSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { describe, test } from "node:test";
import { loadCommand } from "../scripts/lib/core/commands.mjs";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { walk } from "../scripts/lib/core/files.mjs";
import { styles } from "../scripts/lib/core/shelf.mjs";
import { KIT, missing, rbx, room } from "./tools-lib.mjs";

const skip = missing("lune", "rojo"), read = (root, file) => readFileSync(join(root, file), "utf8");
const lune = () => makeContext({ folder: KIT, quiet: true }).tools.find("lune");
// No tools at all, as on a computer that has just got the kit.
const BARE = { RBXKIT_TOOLS: "", RBXKIT_HOME: join(KIT, "tests", "nothing-is-here") };

function scene(root, place) {
  const out = join(root, "out", "scene");
  mkdirSync(out, { recursive: true });
  execFileSync(lune(), ["run", join(KIT, "scripts", "luau", "scene"), place, out], { stdio: ["ignore", "ignore", "pipe"] });
  return JSON.parse(readFileSync(join(out, "scene.json"), "utf8"));
}

describe("a new game", { concurrency: 3 }, () => {
  test("--kind decides what is said and asked, with a wish and without one", async (t) => {
    const folder = room(t), [plainOne, withWish] = await Promise.all([rbx(folder, ["new", "One", "--kind", "fishing"], { vars: BARE, text: true }), rbx(folder, ["new", "Two", "--kind", "fishing", "--say", "a chill place to sit with my friends"], { vars: BARE, text: true })]);
    for (const { code, out, err } of [plainOne, withWish]) {
      assert.equal(code, 0, err);
      assert.match(out, /^Understood: Fishing game\./);
      assert.match(out, /Ask the person.*What strange thing is on the hook sometimes\?/);
      assert.doesNotMatch(out, /Place to meet|place to meet/);
    }
    assert.match(read(join(folder, "two"), "GAME.md"), /catch fish nobody has a name for[^]*a chill place to sit with my friends/);
  });

  for (const { id } of styles(KIT)) {
    test(`style ${id}: a place with landmark, ten coins, a goal and a start, in a few seconds`, { skip }, async (t) => {
      const folder = room(t), end = await rbx(folder, ["new", "Đảo Câu Cá", "--style", id]), root = join(folder, "dao-cau-ca");
      assert.equal(end.code, 0, JSON.stringify(end.json?.made?.rows?.filter((row) => row.state === "bad") ?? end.json) + end.err);
      assert.ok(existsSync(end.json.place));
      for (const file of ["rbxkit.json", "GAME.md", "AGENTS.md", "CLAUDE.md", "CREDITS.md", "PROGRESS.md", "default.project.json", "code.project.json", ".luaurc", ".gitignore", "src/ServerScriptService/Main.server.luau", "src/ReplicatedStorage/Client/Main.client.luau", "src/ReplicatedFirst/Loading.client.luau", "src/ReplicatedStorage/Shared/Config/Style.luau", "world/make.luau", "world/plan.luau", "world/kit/World.luau"]) assert.ok(existsSync(join(root, file)), file);
      const { parts, lighting } = scene(root, end.json.place), tagged = (tag) => parts.filter((part) => part.tags?.includes(tag)).length;
      assert.equal(tagged("Coin"), 10);
      assert.equal(tagged("Goal"), 1);
      assert.ok(tagged("View") >= 4, "cameras for rbx look");
      assert.ok(parts.some((part) => part.cls === "SpawnLocation"));
      assert.ok(parts.length > 400 && parts.length < 9000, `${parts.length} parts`);
      assert.notEqual(lighting.brightness, 3, "not the light of an empty place");
      if (id === "island") assert.match(execFileSync(lune(), ["run", "tests/round.test"], { cwd: root, encoding: "utf8" }), /round: fine/);
    });
  }

  test("everything is filled in, nothing of the maker's table is left", async (t) => {
    const folder = room(t), end = await rbx(folder, ["new", 'Bé "Na" & 100% \\ {{x}}', "--folder", "be na", "--say", "làm game câu cá với bạn bè, ko cần nạp tiền"], { vars: BARE }), root = join(folder, "be na");
    assert.equal(end.code, 0, end.err);
    assert.match(end.json.next, /rbx doctor --fix/);
    for (const file of walk(root)) {
      if (!/\.(md|json|luau|luaurc)$/.test(file) || /(^|\/)(Kit|kit)\//.test(file)) continue;
      const text = read(root, file).replaceAll("{{x}}", "");
      assert.doesNotMatch(text, /\{\{[\w-]+\}\}/, file);
      if (file.endsWith(".json")) JSON.parse(read(root, file));
    }
    const config = JSON.parse(read(root, "rbxkit.json")), page = read(root, "GAME.md");
    assert.equal(config.kind, "fishing");
    assert.equal(config.title, 'Bé "Na" & 100% \\ {{x}}');
    assert.equal(config.answers.wish, "làm game câu cá với bạn bè, ko cần nạp tiền");
    assert.ok(page.includes("làm game câu cá với bạn bè"), "the wish stands in GAME.md in the person's own words");
    assert.ok(read(root, "AGENTS.md").split("\n").length <= 40, "AGENTS.md stays short");
    assert.ok(read(root, "src/ReplicatedFirst/Loading.client.luau").includes('title = "Bé \\"Na\\" & 100% \\\\ {{x}}"'));
    assert.match(read(root, "CREDITS.md"), /ProfileStore 1\.0\.3.*Apache-2\.0/);
  });

  test("names and folders: safe on every system, nothing is ever overwritten", async (t) => {
    const folder = room(t), make = (...args) => rbx(folder, ["new", ...args], { vars: BARE });
    for (const [title, name] of [["Đảo Câu Cá!", "dao-cau-ca"], ["CON", "con-game"], ["2048", "game-2048"], ["🐟🐟", "my-game"], ["../../etc", "etc"]]) {
      const end = await make(title);
      assert.equal(end.code, 0, `${title}: ${end.out}`);
      assert.equal(end.json.name, name);
      assert.ok(existsSync(join(folder, name, "rbxkit.json")));
    }
    const mine = join(folder, "full");
    mkdirSync(mine); writeFileSync(join(mine, "homework.txt"), "important");
    const refused = await make("Full");
    assert.equal(refused.code, 1);
    assert.match(refused.json.error, /exists already and is not empty\. Nothing was changed/);
    assert.deepEqual(walk(mine), ["homework.txt"]);
    mkdirSync(join(folder, "empty"));
    assert.equal((await make("Empty")).code, 0, "an empty folder may be used");
    assert.match((await rbx(join(folder, "etc"), ["new", "Inside"], { vars: BARE })).json.error, /already the game "etc"/);
    assert.match((await rbx(join(KIT, "data"), ["new", "In The Kit"], { vars: BARE })).json.error, /the folder of RBXKit itself/);
    assert.match((await make()).json.error, /needs a name/);
    assert.match((await make("A", "--style", "iland")).json.do, /Did you mean island\?/);
    assert.match((await make("A", "--seed", "x")).json.error, /whole number/);
    assert.match((await make("A", "--sytle", "island")).json.error, /no option --sytle/);
    assert.ok(!existsSync(join(folder, "a")), "a refusal leaves nothing behind");
  });

  test("add: a feature is hung in completely, its tests pass, twice is refused, undo takes it back", { skip }, async (t) => {
    const folder = room(t), root = join(folder, "stall");
    assert.equal((await rbx(folder, ["new", "Stall"])).code, 0);
    const main = read(root, "src/ServerScriptService/Main.server.luau"), dry = await rbx(root, ["add", "shop", "--dry"]);
    assert.equal(dry.code, 0);
    assert.equal(read(root, "src/ServerScriptService/Main.server.luau"), main, "--dry changes nothing");
    const end = await rbx(root, ["add", "shop"]);
    assert.equal(end.code, 0, end.out);
    for (const file of end.json.files) assert.ok(existsSync(join(root, file)), file);
    assert.match(read(root, "src/ServerScriptService/Main.server.luau"), /Services\.Light, Services\.Shop \}/);
    assert.match(read(root, "src/ReplicatedStorage/Client/Main.client.luau"), /"Controllers\/Light", "Screens\/Shop" \}/);
    assert.match(read(root, "src/ReplicatedStorage/Shared/Messages.luau"), /\n\tbuy = \{ from = "client", rate = 4, answer = true, args = \{ Net\.id\(24\) \} \},/);
    assert.match(read(root, "src/ServerScriptService/Data/Template.luau"), /\n\tthings = \{\} :: \{ \[string\]: boolean \},/);
    assert.equal((await rbx(root, ["make"])).code, 0);
    assert.match(execFileSync(lune(), ["run", "tests/shop.test"], { cwd: root, encoding: "utf8" }), /shop: fine/);
    assert.match((await rbx(root, ["add", "shop"])).json.error, /already in this game/);
    assert.match((await rbx(root, ["add", "shpo"])).json.do, /Did you mean shop\?/);
    // undo: once back before "make" (nothing new there), once back before "add"
    await rbx(root, ["undo"]);
    assert.equal(read(root, "src/ServerScriptService/Main.server.luau"), main);
    assert.ok(!existsSync(join(root, "src/ServerScriptService/Services/Shop.luau")));
    // a message of the same name stands in the way: it says so before it changes anything
    writeFileSync(join(root, "src/ReplicatedStorage/Shared/Messages.luau"), read(root, "src/ReplicatedStorage/Shared/Messages.luau").replace("return Net.define({", 'return Net.define({\n\tbuy = { from = "client", rate = 1, args = {} },'));
    const double = await rbx(root, ["add", "shop"]);
    assert.match(double.json.error, /"buy" in the list of messages.*Nothing was changed/);
    assert.ok(!existsSync(join(root, "src/ServerScriptService/Services/Shop.luau")));
  });

  test("styles: another look for a project; colours changed by hand are not lost without a word", { skip }, async (t) => {
    const folder = room(t), root = join(folder, "coat");
    assert.equal((await rbx(folder, ["new", "Coat", "--style", "island"])).code, 0);
    const end = await rbx(root, ["styles", "orbit", "--use"]);
    assert.equal(end.code, 0, end.out);
    assert.equal(JSON.parse(read(root, "rbxkit.json")).style, "orbit");
    assert.equal(read(root, "world/style.json"), read(KIT, "styles/orbit/world.json"));
    assert.equal(read(root, "world/plan.luau"), read(KIT, "template/looks/orbit.luau"));
    writeFileSync(join(root, "world/ui.json"), read(root, "world/ui.json").replace("{", '{ "mine": true,'));
    assert.match((await rbx(root, ["styles", "neon", "--use"])).json.error, /world\/ui\.json was changed by hand/);
    assert.match(read(root, "world/ui.json"), /"mine": true/);
    assert.match((await rbx(root, ["styles", "--use", "--mood", "nonsense"])).json.error, /no light "nonsense"/);
  });

  test("renew: only the Kit folders become new, changes by hand are shown and kept", async (t) => {
    const folder = room(t), root = join(folder, "old"), net = "src/ReplicatedStorage/Kit/Net.luau", main = "src/ServerScriptService/Main.server.luau", go = (...args) => rbx(root, ["renew", ...args], { vars: BARE });
    assert.equal((await rbx(folder, ["new", "Old"], { vars: BARE })).code, 0);
    assert.match((await rbx(root, ["renew"], { vars: BARE, text: true })).out, /Nothing to do/);

    const config = JSON.parse(read(root, "rbxkit.json"));
    writeFileSync(join(root, "rbxkit.json"), JSON.stringify({ ...config, kit: "0.9.0" }));
    writeFileSync(join(root, main), read(root, main) + "-- mine\n");
    writeFileSync(join(root, net), read(root, net) + "-- my change\n");
    const asks = await go();
    assert.equal(asks.code, 1);
    assert.deepEqual(asks.json.byHand, [net]);
    assert.match(read(root, net), /my change/, "nothing is changed without a yes");
    const done = await go("--yes");
    assert.equal(done.code, 0, done.out);
    assert.equal(read(root, net), read(KIT, "core/ReplicatedStorage/Kit/Net.luau"));
    assert.match(read(root, join(done.json.kept, net)), /my change/);
    assert.match(read(root, main), /-- mine/, "files of the game are not touched");
    assert.equal(JSON.parse(read(root, "rbxkit.json")).kit, JSON.parse(read(KIT, "kit.json")).version);
    writeFileSync(join(root, "rbxkit.json"), JSON.stringify({ ...config, kit: "99.0.0" }));
    assert.match((await go()).json.error, /newer than the installed/);
  });

  // games/ID as the starter games will be: everything of the game itself, without the Kit folders and without what rbx make writes.
  test("a starter game: its files instead of those of the template, the rest from the kit", { skip }, async (t) => {
    const folder = room(t), kit = join(folder, "kit"), demo = join(kit, "games", "demo"), put = (file, text) => { mkdirSync(dirname(join(demo, file)), { recursive: true }); writeFileSync(join(demo, file), text); };
    mkdirSync(demo, { recursive: true });
    for (const name of ["core", "world", "template", "styles", "data", "features", "scripts"]) symlinkSync(join(KIT, name), join(kit, name), "junction");
    writeFileSync(join(kit, "kit.json"), read(KIT, "kit.json"));
    const own = JSON.parse(read(KIT, "template/template.json")).game;
    for (const file of walk(join(KIT, "template"))) if (own.some((one) => file === one || file.startsWith(`${one}/`))) put(file, read(KIT, `template/${file}`));
    put("game.json", JSON.stringify({ title: "Demo Quay", kind: "fishing", say: "a demo", style: "island", mood: "sea-morning", sentence: "fish at the quay.", first: { 1: "one", 3: "three", 10: "ten" }, also: ["collector"] }));
    put("src/ReplicatedStorage/Shared/Config/Fish.luau", '--!strict\nreturn { title = "{{title}}" }\n');
    put("README.md", "only for the makers"); put("out/old.rbxl", "x"); put("gen/World.rbxm", "x");

    const ctx = makeContext({ folder, quiet: true, json: true, kitRoot: kit });
    assert.equal(await (await loadCommand("new")).run(["Fish Now", "--game", "demo", "--say", "a fishing game at night"], ctx), 0, ctx.said.join("\n"));
    const root = join(folder, "fish-now"), config = JSON.parse(read(root, "rbxkit.json"));
    assert.deepEqual([config.starter, config.kind, config.style], ["demo", "fishing", "island"]);
    assert.match(read(root, "src/ReplicatedStorage/Shared/Config/Fish.luau"), /title = "Fish Now"/);
    assert.match(read(root, "GAME.md"), /\*\*In this game you\*\* fish at the quay\.[\s\S]*starter game "Demo Quay"/);
    assert.ok(!existsSync(join(root, "README.md")) && !existsSync(join(root, "game.json")) && !existsSync(join(root, "out", "old.rbxl")));
    assert.ok(existsSync(join(root, "src/ReplicatedStorage/Kit/Net.luau")) && existsSync(ctx.answered.place));
    assert.equal((await rbx(folder, ["new", "X", "--game", "nothing"])).code, 1);

    // without --game the wish finds it
    const other = makeContext({ folder, quiet: true, json: true, kitRoot: kit });
    assert.equal(await (await loadCommand("new")).run(["Two", "--say", "làm game câu cá"], other), 0);
    assert.equal(other.answered.starter, "demo");
  });
});
