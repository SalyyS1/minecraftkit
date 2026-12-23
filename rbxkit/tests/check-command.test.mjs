// The command itself: exit codes, parts, files of others, reasons that were given, the report, the look-up of names.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { renew } from "../scripts/lib/check/api-make.mjs";
import { runCheck, wantedChecks } from "../scripts/lib/check/run.mjs";
import { main } from "../scripts/rbx.mjs";
import { KIT, check, folder, part, placeText, put, short, xml } from "./check-lib.mjs";

// Runs the command as a person would; gives the exit code and what was printed
async function rbx(root, ...args) {
  const [write, wrong] = [process.stdout.write, process.stderr.write], out = [], home = join(root, "home");
  process.stdout.write = process.stderr.write = (text) => (out.push(String(text)), true);
  try {
    const code = await main(["check", ...args, "--project", root], { tools: { home, places: "" } });
    return { code, out: out.join("") };
  } finally {
    [process.stdout.write, process.stderr.write] = [write, wrong];
  }
}

function game(t, { files = {}, config = {}, place = {} } = {}) {
  const root = folder(t);
  put(root, { "rbxkit.json": JSON.stringify({ name: "small-game", title: "Lantern Harbour", languages: ["en"], ...config }), "default.project.json": '{ "name": "small-game", "tree": { "$className": "DataModel" }, "emitLegacyScripts": false }', ".luaurc": '{ "languageMode": "strict" }', "out/small-game.rbxl": placeText(place), "src/ServerScriptService/Main.server.luau": "--!strict\nprint(1)\n", ...files });
  return root;
}
const main_ = (line) => ({ "src/ServerScriptService/Main.server.luau": `--!strict\n${line}\n` });

test("exit codes: 0 only when all was looked at and nothing is bad, 1 for bad, 2 for skipped", async (t) => {
  const good = await rbx(game(t), "--only", "habits,place,phone");
  assert.equal(good.code, 0, good.out);
  assert.match(good.out, /Nothing to repair in this part\. Before you say done: rbx check/);
  const bad = await rbx(game(t, { files: main_("print(CFrame.Angles(0, 90, 0))") }), "--only", "habits");
  assert.equal(bad.code, 1);
  assert.match(bad.out, /habits +bad +src\/ServerScriptService\/Main\.server\.luau:2 /);
  assert.match(bad.out, /Write math\.rad\(90\)/);
  assert.match(bad.out, /Not good yet: 1 to repair/);
  const holes = await rbx(game(t));
  assert.equal(holes.code, 2, holes.out);
  assert.match(holes.out, /types +skipped/);
  assert.match(holes.out, /may not be called good: 2 checks did not run \(types, names\)/);
  assert.doesNotMatch(holes.out, /^Good/m);
});

test("--json is one line, and out/report.json keeps every row; a part never replaces the proof of the whole", async (t) => {
  const root = game(t), { out } = await rbx(root, "--json"), answer = JSON.parse(out);
  assert.equal(out.trim().split("\n").length, 1);
  assert.deepEqual([answer.ok, answer.full, answer.skipped], [false, true, 2]);
  for (const row of answer.rows) assert.ok(row.name && ["ok", "bad", "look", "skipped"].includes(row.state) && row.say, JSON.stringify(row));
  await rbx(root, "--fast");
  const report = JSON.parse(readFileSync(join(root, "out", "report.json"), "utf8"));
  assert.deepEqual([report.check.full, report["check-part"].full], [true, false]);
  assert.ok(report.check.at && report.check.state);
});

test("wrong words get a sentence, not a stack", async (t) => {
  const root = game(t);
  const tries = [["There is no check \"colour\"", "--only", "colour"], ["There is no file nothing.rbxm", "nothing.rbxm"], ["no place and no model", "rbxkit.json"], ["There is no option --quick", "--quick"]];
  for (const [answer, ...args] of tries) {
    const { code, out } = await rbx(root, ...args);
    assert.equal(code, 1);
    assert.ok(out.includes(answer), out);
    assert.ok(!out.includes(".mjs:"), out);
  }
  assert.deepEqual(wantedChecks({ only: ["safety", "phone"] }).list, ["messages", "secrets", "foreign", "phone"]);
});

test("a model of somebody else: its back doors are named, nothing of the project is mixed in", async (t) => {
  const root = game(t), file = join(root, "tree.rbxmx");
  writeFileSync(file, xml([["Model", { Name: "Oak" }, [part({ Name: "Trunk" }), ["Script", { Name: "Leaves", Source: `local a = "x"\nrequire(1234567890)\n${"\n".repeat(80)}loadstring(a)()` }]]]]));
  const { code, out } = await rbx(root, file);
  assert.equal(code, 1);
  for (const words of ["Oak/Leaves:2  require(1234567890) loads code of somebody else", "stands behind 80 empty lines", "The model carries 1 script: Oak/Leaves."]) assert.ok(out.includes(words), `${words}\n${out}`);
  assert.doesNotMatch(out, /Main\.server|spawn|Streaming|skipped|phone|light/);
  writeFileSync(file, xml([["Model", { Name: "Oak" }, [part({ Name: "Trunk" })]]]));
  const clean = await rbx(root, file);
  assert.equal(clean.code, 0, clean.out);
});

test("a place in two readings: somebody else's by default, the person's own with --mine, and it is said which", async (t) => {
  const root = game(t), file = join(root, "Cong vien.rbxlx");
  const shop = 'local purses: { [Player]: number } = {}\nlocal remote = workspace:FindFirstChildOfClass("RemoteEvent") :: RemoteEvent\nremote.OnServerEvent:Connect(function(player: Player, price: number)\n\tpurses[player] -= price\nend)\nprint(purses)';
  const save = 'local store = game:GetService("DataStoreService"):GetDataStore("Coins")\ngame.Players.PlayerRemoving:Connect(function(player)\n\tpcall(function()\n\t\tstore:SetAsync("User_" .. player.UserId, 1)\n\tend)\nend)';
  const put = (...scripts) => writeFileSync(file, xml([["Workspace", {}, [part()]], ["ServerScriptService", {}, scripts.map(([Name, Source]) => ["Script", { Name, Source }])]]));
  put(["Shop", shop], ["Save", save]);
  const [foreign, mine] = [await rbx(root, file), await rbx(root, file, "--mine")];
  assert.match(foreign.out, /^Read as a file of somebody else: Cong vien\.rbxlx\. .*rbx check "Cong vien\.rbxlx" --mine/);
  assert.match(foreign.out, /believe everything a player's device sends/);
  assert.doesNotMatch(foreign.out, /behind your back/, "a hole for cheaters is no back door");
  assert.match(mine.out, /^Read as the person's own game: Cong vien\.rbxlx\./);
  assert.match(mine.out, /In this order: 1\. what loses saves; 2\. what lets cheaters in/);
  assert.doesNotMatch(mine.out, /Do not take|take another|Delete the script|default\.project\.json|out\/report\.json/);
  assert.match(mine.out, /In Studio: choose Workspace in the Explorer and set StreamingEnabled to on in the Properties/);
  const rules = (text) => JSON.parse(text).rows.filter((row) => row.state === "bad").map((row) => row.rule);
  const [a, b] = [await rbx(root, file, "--json"), await rbx(root, file, "--mine", "--json")];
  assert.deepEqual(rules(a.out), rules(b.out), "both readings find the same");
  assert.deepEqual([JSON.parse(a.out).reading, JSON.parse(b.out).reading], ["foreign", "mine"]);
  // a back door is one in both readings
  put(["Shop", 'require(1234567890)']);
  const [door, own] = [await rbx(root, file), await rbx(root, file, "--mine")];
  assert.match(door.out, /Do not take Cong vien\.rbxlx as it is/);
  assert.match(own.out, /1\. scripts that came from outside and do something behind your back/);
  const alone = await rbx(root, "--mine");
  assert.equal(alone.code, 1);
  assert.match(alone.out, /--mine belongs to a file/);
});

test("a reason beside the line or in rbxkit.json is respected, but not without words, and never for keys and back doors", async (t) => {
  const turn = (note = "") => ({ files: main_(`print(CFrame.Angles(0, 90, 0))${note}`), only: ["habits", "foreign"] });
  const fine = await check(t, turn(" -- check: degrees is fine, the wheel turns fourteen times on purpose"));
  assert.deepEqual([short(fine), fine.result.accepted[0].why], [[], "the wheel turns fourteen times on purpose"]);
  assert.equal((await check(t, turn(" -- check: degrees is fine"))).length, 1, "no reason, no pass");
  assert.deepEqual(short(await check(t, { files: main_("-- check: degrees is fine, it is a wheel\nprint(CFrame.Angles(0, 90, 0))"), only: ["habits"] })), []);
  assert.deepEqual(short(await check(t, { ...turn(), config: { accepted: { degrees: "all wheels here count in turns" } } })), []);
  const rows = { rows: [{ name: "flicker", state: "bad", say: "Two walls flicker." }, { name: "floats", state: "bad", say: "A bench hangs in the air." }] };
  const world = await check(t, { files: { "gen/world-check.json": JSON.stringify(rows) }, only: ["world"], config: { accepted: { "world-check:flicker": "nobody gets there" } } });
  assert.deepEqual(world.map((row) => row.say), ["A bench hangs in the air."]);
  const door = await check(t, { files: main_("require(1234567) -- check: load-by-number is fine, I trust him"), only: ["foreign"], config: { accepted: { "load-by-number": "I trust him" } } });
  assert.equal(door.length, 1);
});

test("a place without a world: names and parts are left out openly", async (t) => {
  const root = folder(t);
  put(root, { "rbxkit.json": '{ "name": "code-only" }', "default.project.json": '{ "name": "code-only", "tree": { "$className": "DataModel" } }', "out/code-only.rbxlx": xml([["ServerScriptService", {}]]), ...main_('print(workspace:WaitForChild("Harbour"))') });
  const { rows } = await runCheck({ root, config: {}, placePath: join(root, "out", "code-only.rbxlx"), kitRoot: KIT, home: join(root, "home"), run: null, find: () => null, fits: true });
  const row = (name) => rows.find((one) => one.name === name);
  assert.deepEqual(["wiring", "parts", "world", "phone"].map((name) => row(name).state), ["skipped", "skipped", "skipped", "skipped"]);
  assert.match(row("wiring").say, /holds no world/);
});

test("files as Windows PowerShell writes them: the mark and the wide letters are named, with the way out", async (t) => {
  const put16 = (text) => Buffer.concat([Buffer.from([0xff, 0xfe]), Buffer.from(text, "utf16le")]);
  const rows = await check(t, { files: { "src/ServerScriptService/A.server.luau": "\uFEFF--!strict\r\nprint(1)\r\n", "src/ServerScriptService/B.server.luau": put16("--!strict\r\nprint(2)\r\n"), "src/ServerScriptService/C.server.luau": "--!strict\r\nprint(3)\r\n" }, only: ["code"] });
  assert.deepEqual(rows.map((row) => [row.rule, row.file.at(-13), row.line]), [["syntax", "A", 1], ["syntax", "B", 1]]);
  assert.match(rows[0].say, /BOM/);
  assert.match(rows[1].say, /UTF-16/);
  assert.match(rows[0].do, /WriteAllText/);
});

test("--about looks names up, and says what is meant", async (t) => {
  const root = game(t), ask = (word) => rbx(root, "--about", word);
  const [good, wrong, item, saved] = [await ask("ParticleEmitter.Rate"), await ask("Part.Colour"), await ask("Enum.Material.Stone"), await ask("BasePart.Position")];
  assert.deepEqual([good.code, wrong.code, item.code], [0, 1, 1]);
  assert.ok(good.out.includes("Rate: float = 20"), good.out);
  assert.ok(wrong.out.includes('"Color" is meant'), wrong.out);
  assert.ok(item.out.includes("It has: Plastic"), item.out);
  assert.ok(saved.out.includes("never read from a file"), saved.out);
});

test("--renew keeps the last good copy when the net or the answer is bad", async (t) => {
  const home = folder(t), answer = (body) => ({ ok: true, status: 200, json: async () => body });
  const version = { clientVersionUpload: "version-0123456789abcdef", version: "0.900.0.1" };
  const from = (dump) => async (address) => answer(address.includes("client-version") ? version : dump);
  assert.equal((await renew({ home, fetcher: async () => { throw new Error("no net"); } })).state, "kept");
  assert.equal((await renew({ home, fetcher: from({ Classes: [], Enums: [] }) })).state, "kept");
  const Classes = Array.from({ length: 900 }, (_, i) => ({ Name: i ? `Class${i}` : "Part", Superclass: "<<<ROOT>>>", Members: [] }));
  let asked = 0;
  const fetcher = async (address) => (asked++, from({ Classes, Enums: [] })(address));
  assert.equal((await renew({ home, fetcher })).state, "renewed");
  assert.equal((await renew({ home, fetcher })).state, "fresh");
  assert.equal(asked, 2, "at most once a week");
  assert.equal(JSON.parse(readFileSync(join(home, "api", "engine.json"), "utf8")).version, "0.900.0.1");
});
