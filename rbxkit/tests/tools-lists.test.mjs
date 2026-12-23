// The lists of the kit come from its folders and head lines: games, styles, parts, pieces of the world, features.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, test } from "node:test";
import { KIT_PLACES, features, partOf, parts, styles } from "../scripts/lib/core/shelf.mjs";
import { readTable, addToTable } from "../scripts/lib/core/insert.mjs";
import { KIT, missing, rbx, room } from "./tools-lib.mjs";

describe("lists", { concurrency: 3 }, () => {
  test("every module of the core says in its second line what it is", () => {
    const list = parts(KIT, KIT_PLACES);
    assert.ok(list.length > 60, `${list.length} modules`);
    for (const part of list) assert.ok(part.id && part.say.length > 15, part.file);
    const known = new Set(list.map((part) => part.id));
    for (const part of list.filter((one) => one.file.startsWith("core/"))) for (const need of part.needs) assert.ok(known.has(need) || /^(style|signal|trove|spr|profilestore|the|of|game)$/i.test(need), `${part.id} needs ${need}, which nobody has written`);
    assert.deepEqual(partOf("--!strict\r\n-- @part net | every message in one list | needs checks, log\r\n"), { id: "net", say: "every message in one list", needs: ["checks", "log"] });
    assert.equal(partOf("--!strict\n-- nothing\n"), null);
  });

  test("the six styles are whole: world, screens, lights that exist", async (t) => {
    assert.deepEqual(styles(KIT).map((style) => style.id), ["sunny", "island", "hearth", "lantern", "neon", "orbit"]);
    for (const style of styles(KIT)) assert.ok(style.world && style.ui && style.moods.length > 0 && style.say.length > 20, style.id);
    const home = room(t), one = await rbx(home, ["styles", "neon"]);
    for (const [name, say] of Object.entries(one.json.moods)) assert.ok(say.length > 5, `neon names the light "${name}", which data/moods.json does not have`);
    assert.match((await rbx(home, ["styles", "noen"])).json.do, /Did you mean neon\?/);
  });

  test("games: kinds with loop, first minutes and questions; a wish is read", async (t) => {
    const home = room(t), all = await rbx(home, ["games", "--kinds"]);
    assert.ok(all.json.kinds.length >= 30);
    const fishing = await rbx(home, ["games", "fishing"], { text: true });
    for (const part of [/Minute 1: /, /Minute 10: /, /Ask the person: /, /Usual mistake: /]) assert.match(fishing.out, part);
    assert.equal((await rbx(home, ["games", "--say", "làm game đua thuyền"])).json.kind, "racing");
    assert.match((await rbx(home, ["games", "fihsing"])).json.do, /Did you mean fishing\?/);
  });

  test("parts: found by a word, in the kit and in a project", { skip: missing("lune") }, async (t) => {
    const home = room(t), save = await rbx(home, ["parts", "saved"]);
    assert.ok(save.json.parts.some((part) => part.id === "playerdata"));
    const world = await rbx(home, ["parts", "--world"]);
    assert.ok(world.json.pieces.length > 80 && world.json.plans.length >= 6, `${world.json.pieces.length} pieces, ${world.json.plans.length} arrangements`);
    for (const row of [...world.json.pieces, ...world.json.plans]) assert.ok(row.say?.length > 5, row.id);
    // every arrangement and piece the template asks for exists
    const ids = new Set(world.json.plans.map((plan) => plan.id));
    for (const file of readdirSync(join(KIT, "template", "looks"))) assert.ok(ids.has(/place = "([\w-]+)"/.exec(readFileSync(join(KIT, "template", "looks", file), "utf8"))[1]), file);
    assert.match((await rbx(home, ["parts", "--world", "lighthouse"], { text: true })).out, /high\s+\S/, "one piece is shown with what its options mean");
  });

  test("features: each folder is complete and fits the core", () => {
    const known = new Set(parts(KIT, KIT_PLACES).map((part) => part.id)), list = features(KIT);
    assert.ok(list.length >= 1);
    for (const one of list) {
      assert.ok(one.title && one.say?.length > 20, one.id);
      for (const need of one.needs) assert.ok(known.has(need), `${one.id} needs ${need}`);
    }
  });

  test("an entry goes into a Luau table the way a careful person writes it", () => {
    const line = 'local ORDER = { "A", "B" }\n', more = "return {\n\tcoins = 0, -- money { not a table }\n\tnote = \"a } in a text\"\n}\n";
    assert.equal(addToTable(line, /ORDER\s*=\s*\{/, '"C"').text, 'local ORDER = { "A", "B", "C" }\n');
    assert.equal(addToTable("x = {}", /x = \{/, "1").text, "x = { 1 }");
    assert.equal(addToTable(more, /return \{/, "gems = 0", "more money").text, "return {\n\tcoins = 0, -- money { not a table }\n\tnote = \"a } in a text\",\n\tgems = 0, -- more money\n}\n");
    assert.deepEqual(readTable(more, /return \{/).names, ["coins", "note"]);
    assert.deepEqual(readTable('Start.run({ Services.Data, Services.Coins }, Services)', /Start\.run\(\s*\{/).entries, ["Services.Data", "Services.Coins"]);
    assert.equal(readTable("return { a = 1", /return \{/), null, "a table that never ends is left alone");
  });
});
