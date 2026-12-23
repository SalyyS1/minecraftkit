// rbx make and rbx undo on a small project whose folder has spaces and Vietnamese letters: only what changed is made, every mistake
// is one sentence with file and line, the last good place stays, and nothing a person made gets lost.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, symlinkSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { describe, test } from "node:test";
import { missing, rbx, smallProject } from "./tools-lib.mjs";

const side = { skip: missing("lune", "rojo") };
const read = (root, file) => readFileSync(join(root, file), "utf8");
const edit = (root, file, from, to) => { const text = read(root, file); assert.ok(text.includes(from), `${file} holds "${from}"`); writeFileSync(join(root, file), text.replace(from, () => to)); };
const PLACE = "out/nha-nho.rbxl", time = (root, file) => statSync(join(root, file)).mtimeMs;
const fresh = (end) => end.json.rows.filter((row) => row.fresh).map((row) => row.name);
const good = async (root, ...args) => { const end = await rbx(root, ["make", ...args]); assert.equal(end.code, 0, end.out + end.err); return end; };

describe("make and undo", { concurrency: 4 }, () => {
test("make: once everything, then only what changed", side, async (t) => {
  const root = smallProject(t);
  const first = await good(root);
  assert.deepEqual(fresh(first), ["world", "scripts", "light", "place"]);
  assert.ok(statSync(join(root, PLACE)).size > 500);
  assert.ok(existsSync(join(root, "gen", "sourcemap.json")));

  const placed = time(root, PLACE), second = await good(root);
  assert.deepEqual(fresh(second), []);
  assert.equal(time(root, PLACE), placed, "the place is not written again");
  assert.ok(second.json.seconds < 3, `${second.json.seconds} s`);

  const world = time(root, "gen/World.rbxm");
  edit(root, "src/ServerScriptService/Main.server.luau", "price(2)", "price(3)");
  assert.deepEqual(fresh(await good(root)), ["scripts", "place"]);
  assert.equal(time(root, "gen/World.rbxm"), world, "a script of the game does not make the world again");

  // this world reads a number of the game, so it is made again when the number changes
  edit(root, "src/ReplicatedStorage/Shared/Sizes.luau", "20", "24");
  assert.ok(fresh(await good(root)).includes("world"));
  assert.ok(time(root, "gen/World.rbxm") > world);
  assert.deepEqual(fresh(await good(root, "--all")), ["world", "scripts", "place"]);
});

test("make: every mistake is one sentence with file and line, and the last good place stays", side, async (t) => {
  const root = smallProject(t);
  await good(root);
  const before = readFileSync(join(root, PLACE));
  // [file, from, to, what is said, line]
  const faults = [
    ["src/ReplicatedStorage/Shared/Rules.luau", "level * 10\nend", "level * 10", /"end" is missing for the "function" of line 3/, undefined],
    ["src/ServerScriptService/Main.server.luau", "print(Rules", "print Rules", /not a complete instruction/, 3],
    ["world/make.luau", "part.Anchored", "part.Anchord", /"House" has no property or function "Anchord"\. Did you mean Anchored\?/, 7],
    ["world/make.luau", "Material.Wood\n", "Material.Woood\n", /Enum\.Material has no item "Woood"\. Did you mean Wood\?/, 8],
    ["world/make.luau", 'Instance.new("Part")', 'Instance.new("Prat")', /no class "Prat" in Roblox\. Did you mean Part\?/, 4],
    ["world/make.luau", 'Shared/Sizes")', 'Shared/Size")', /The file "@game\/ReplicatedStorage\/Shared\/Size" does not exist/, 3],
    ["world/make.luau", "Sizes.house,", "Sizes.haus.x,", /does not exist \(it is nil\)/, 6],
    ["world/make.luau", 'fs.writeFile("gen/World.rbxm"', 'fs.writeFile("gen/Wrld.rbxm"', null, undefined],
    ["default.project.json", '"tree": {', '"tree": {{', /not valid JSON/, undefined],
    ["default.project.json", '"src/ReplicatedStorage"', '"src/ReplicatedStorag"', /points to src\/ReplicatedStorag, which does not exist\. Did you mean src\/ReplicatedStorage\?/, 18],
    ["default.project.json", '"StreamingEnabled"', '"StreamingEnabeld"', /Workspace has no property "StreamingEnabeld"\. Did you mean StreamingEnabled\?/, 8],
  ];
  for (const [file, from, to, say, line] of faults) {
    const text = read(root, file);
    edit(root, file, from, to);
    const end = await rbx(root, ["make"]);
    if (say === null) { // the old world is still there, so the place is made; nothing to complain about
      writeFileSync(join(root, file), text);
      rmSync(join(root, "gen", "World.rbxm"));
      await good(root);
      writeFileSync(join(root, PLACE), before);
      continue;
    }
    assert.equal(end.code, 1, `${to}: ${end.out}`);
    const [row] = end.json.rows.filter((one) => one.state === "bad");
    assert.match(row.say, say);
    assert.equal(row.file, file);
    if (line) assert.equal(row.line, line, row.say);
    assert.ok(row.do, "and what to do");
    assert.ok(readFileSync(join(root, PLACE)).equals(before), "the place is untouched");
    writeFileSync(join(root, file), text);
  }
  await good(root);
  assert.deepEqual(readdirSync(join(root, "out")).filter((name) => name.startsWith(".")), [], "no half files lie around");
});

test("make: a broken rbxkit.json is named, with its line", side, async (t) => {
  const root = smallProject(t, { "rbxkit.json": '{\n  "name": "nha-nho",\n  "style": "none",,\n}\n' });
  const end = await rbx(root, ["make"]);
  assert.equal(end.code, 1);
  assert.match(end.json.error, /rbxkit\.json cannot be read: it is not valid JSON \(line 3\)/);
});

test("make: what somebody saved in Studio is kept before it is replaced", side, async (t) => {
  const root = smallProject(t);
  await good(root);
  writeFileSync(join(root, PLACE), "a place somebody has worked on for three hours");
  const end = await good(root), kept = readdirSync(join(root, "out", "saved-in-studio"));
  assert.equal(kept.length, 1);
  assert.equal(read(root, `out/saved-in-studio/${kept[0]}`), "a place somebody has worked on for three hours");
  assert.match(end.json.rows.find((row) => row.state === "look").say, /Somebody had saved into the place/);
  assert.ok(!(await good(root)).json.rows.some((row) => row.state === "look"), "said once");
});

test("make: a place that is open in Studio is named", side, async (t) => {
  const root = smallProject(t);
  await good(root);
  writeFileSync(join(root, `${PLACE}.lock`), "");
  edit(root, "src/ReplicatedStorage/Shared/Rules.luau", "10", "11");
  assert.match((await good(root)).json.rows.find((row) => row.name === "studio").say, /open in Studio/);
});

test("make: two at the same time do not disturb each other", side, async (t) => {
  const root = smallProject(t), ends = await Promise.all([rbx(root, ["make"]), rbx(root, ["make"]), rbx(root, ["make"])]);
  for (const end of ends) assert.equal(end.code, 0, end.out + end.err);
  assert.equal(ends.filter((end) => fresh(end).includes("place")).length, 1, "one makes, the others find it ready");
});

test("undo: one step, several steps, deleted files, and back again", side, async (t) => {
  const root = smallProject(t), RULES = "src/ReplicatedStorage/Shared/Rules.luau", one = read(root, RULES);
  await good(root);
  edit(root, RULES, "10", "20");
  await good(root);
  rmSync(join(root, RULES));
  edit(root, "src/ServerScriptService/Main.server.luau", 'local Rules = require("@game/ReplicatedStorage/Shared/Rules")\nprint(Rules.price(2))', "print(1)");
  writeFileSync(join(root, "src", "ReplicatedStorage", "Shared", "New.luau"), "--!strict\nreturn 1\n");
  await good(root);

  const list = (await rbx(root, ["undo", "--list"])).json;
  assert.equal(list.states.length, 3);
  assert.deepEqual(list.states[0].changes.map(({ file, how }) => `${file} ${how}`), ["src/ReplicatedStorage/Shared/New.luau new", `${RULES} gone`, "src/ServerScriptService/Main.server.luau changed"]);

  const back = await rbx(root, ["undo"]);
  assert.equal(back.code, 0, back.out + back.err);
  assert.equal(read(root, RULES), one.replace("10", "20"), "the deleted file is here again");
  assert.ok(!existsSync(join(root, "src/ReplicatedStorage/Shared/New.luau")), "the new file is gone");
  assert.equal(back.json.made, true, "and the place fits again");

  await rbx(root, ["undo"]);
  assert.equal(read(root, RULES), one);
  assert.match((await rbx(root, ["undo"])).json.error, /oldest state/);
  assert.equal((await rbx(root, ["undo", "--redo"])).code, 0);
  assert.equal(read(root, RULES), one.replace("10", "20"));

  // work that nobody had made into a place yet is not lost by going back
  edit(root, RULES, "20", "33");
  await rbx(root, ["undo"]);
  assert.equal(read(root, RULES), one.replace("10", "20"));
  assert.equal((await rbx(root, ["undo", "--redo"])).code, 0);
  assert.equal(read(root, RULES), one.replace("10", "33"));
  assert.match((await rbx(root, ["undo", "99"])).json.error, /only \d+ earlier states?/);
  assert.match((await rbx(root, ["undo", "soon"])).json.error, /no number of steps/);
});

test("assets: names for the code, and an honest word about each number", side, async (t) => {
  const list = [
    { name: "crown", file: "assets/crown.png", id: 1234567890, owner: "user 42", licence: "own" },
    { name: "waves", file: "assets/waves.ogg", id: null, author: "Ana Lima", licence: "CC-BY-4.0" },
  ];
  const root = smallProject(t, { "assets.json": JSON.stringify({ assets: list }, null, 1), "assets/crown.png": "png", "assets/waves.ogg": "ogg", "assets/notes.png": "png", "CREDITS.md": "Waves: Ana Lima\n" });
  const end = await good(root), says = end.json.rows.filter((row) => row.name === "assets" && row.state === "look").map((row) => row.say).join(" ");
  assert.match(read(root, "src/ReplicatedStorage/Shared/Config/Assets.luau"), /crown = "rbxassetid:\/\/1234567890"/);
  assert.match(says, /1 file has no id yet.*assets\/waves\.ogg/);
  assert.match(says, /Not in assets\.json: assets\/notes\.png/);

  const wrong = async (change, say) => {
    writeFileSync(join(root, "assets.json"), JSON.stringify({ assets: list.map((one, i) => (i === 1 ? { ...one, ...change } : one)) }));
    const bad = await rbx(root, ["make"]);
    assert.equal(bad.code, 1);
    assert.match(bad.json.rows.filter((row) => row.state === "bad").map((row) => row.say).join(" "), say);
  };
  await wrong({ licence: "CC-BY-NC-4.0" }, /may not be used in this game/);
  await wrong({ licence: "" }, /under which licence/);
  await wrong({ file: "assets/wave.ogg" }, /does not exist/);
  await wrong({ id: "abc" }, /no asset number/);
  await wrong({ name: "crown" }, /there twice/);
  await wrong({ author: "Somebody Else" }, /must be named/);
  await wrong({ author: undefined }, /author of "waves" is missing/);
});

test("make: a program the system refuses to start is said plainly, it is no fault of the kit", async (t) => {
  if (process.platform === "win32") return t.skip("files are marked in another way on Windows");
  const root = smallProject(t), folder = join(root, "..", "held");
  mkdirSync(folder);
  for (const name of ["lune", "rojo"]) writeFileSync(join(folder, name), "not a program", { mode: 0o644 });
  const end = await rbx(root, ["make"], { vars: { RBXKIT_TOOLS: folder } });
  assert.equal(end.code, 1, end.out);
  assert.match(end.json.error, /(lune|rojo) cannot be started on this computer \((EACCES|EPERM)\)/);
  assert.match(end.json.do, /virus scanner/);
});

test("make: a project behind a link keeps short file names in its messages", { ...side, skip: side.skip || (process.platform === "win32" && "links need rights on Windows") }, async (t) => {
  const root = smallProject(t), link = join(root, "..", "link");
  symlinkSync(root, link);
  edit(root, "world/make.luau", "part.Anchored", "part.Anchord");
  const end = await rbx(link, ["make"]);
  assert.equal(end.json.rows.find((row) => row.state === "bad").file, "world/make.luau");
});
});
