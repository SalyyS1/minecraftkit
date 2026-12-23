// Things of others and own things: verdicts, scripts taken out, credit lines, uploads after a yes, moderation, exit codes.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { env } from "node:process";
import { test } from "node:test";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { credit, freeThings, inList, verdict } from "../scripts/lib/cloud/store.mjs";
import { intoList } from "../scripts/lib/cloud/upload.mjs";
import { afterYes, kit, rbx, smallProject, withRoblox } from "./cloud-lib.mjs";
import { GAME } from "./cloud-standin.mjs";
import { png } from "../scripts/lib/look/files.mjs";

const thing = (id, name, { price = 0, asset, creator, voting } = {}) => ({
  asset: Object.assign({ id, name, scriptCount: 0, objectMeshSummary: { triangles: 640 } }, asset),
  creator: Object.assign({ userId: 5, name: "TreeMaker", verified: true }, creator),
  voting: Object.assign({ voteCount: 240, upVotePercent: 93 }, voting),
  creatorStoreProduct: { purchasePrice: { currencyCode: "USD", quantity: { significand: price, exponent: 0 } } },
});
const lune = (() => { try { return makeContext({ folder: kit, quiet: true }).tools.find("lune"); } catch { return null; } })();

test("the list of free things works without a key: every line has a licence and a page, words find the right ones", async (t) => {
  const { list } = freeThings(kit);
  for (const one of list) { assert.ok(one.licence.length > 3, one.id); assert.ok(one.id === "own-voice" || /^https:\/\//.test(one.link), one.id); }
  assert.equal(inList(kit, "low poly trees")[0].id, "forest-pack");
  assert.ok(!inList(kit, "low poly trees").some((one) => one.id === "npc-kit"), "low is not follow");
  assert.deepEqual(inList(kit, "zzz"), []);
  const project = smallProject(t);
  await withRoblox(t, project);
  delete env.ROBLOX_API_KEY;
  assert.match((await rbx(project, "find", "tree")).said, /create\.roblox\.com\/store\/models\?keyword=tree/);
});

test("the store: free things of verified makers first, with a reason for every doubt", async (t) => {
  const project = smallProject(t), roblox = await withRoblox(t, project), { limits } = freeThings(kit);
  roblox.state.store.push(thing(1001, "Street Lamp"), thing(1002, "Lamp with scripts", { asset: { scriptCount: 3 } }), thing(1003, "Huge Lamp", { asset: { objectMeshSummary: { triangles: 90_000 } } }), thing(1004, "Lamp of a stranger", { creator: { verified: false } }), thing(1005, "Dear Lamp", { price: 5 }));
  const end = await rbx(project, "find", "lamp");
  assert.deepEqual(end.answer.store.map((one) => [one.id, one.state]), [[1001, "take"], [1002, "look"], [1003, "leave"]]);
  assert.deepEqual((await rbx(project, "find", "lamp", "--all")).answer.store.map((one) => one.id).sort(), [1001, 1002, 1003, 1004]);
  assert.match(verdict({ free: true, verified: true, votes: 3, likes: 100, scripts: 0, triangles: 10 }, limits).say, /only 3 votes/);
  assert.equal(verdict({ free: true, verified: true, votes: 300, likes: 100, scripts: 793, triangles: 10 }, limits).state, "leave");
  if (lune) assert.match((await rbx(project, "find", "get", "1005")).error, /costs money/);
  if (lune) assert.match((await rbx(project, "find", "get", "1003")).error, /90,000 triangles/);
  if (lune) assert.match((await rbx(project, "find", "get", "9999")).error, /no thing with the number/);
});

test("a free model with a passenger comes in without its scripts and with a credit line", { skip: !lune && "lune is not installed here" }, async (t) => {
  const project = smallProject(t), roblox = await withRoblox(t, project), make = join(project.base, "make.luau"), model = join(project.base, "lamp.rbxm");
  writeFileSync(make, `local fs, roblox = require("@lune/fs"), require("@lune/roblox")
local I = roblox.Instance
local m = I.new("Model") m.Name = "Street Lamp"
local p = I.new("Part") p.Name = "Pole" p.Anchored = false p.Parent = m
local s = I.new("Script") s.Name = "Weld" s.Source = "require(123456789)" s.Parent = p
local inner = I.new("Folder") inner.Parent = m
local l = I.new("ModuleScript") l.Source = "return getfenv()" l.Parent = inner
I.new("RemoteEvent").Parent = inner
fs.writeFile(${JSON.stringify(model)}, roblox.serializeModel({ m }))`);
  assert.equal(spawnSync(lune, ["run", make]).status, 0);
  roblox.state.store.push(thing(1001, "Street Lamp"));
  roblox.state.files[1001] = readFileSync(model);
  assert.equal(project.get("assets/foreign/street-lamp.rbxm"), null);
  const end = await afterYes(project, "find", "get", "1001");
  assert.equal(end.answer.taken, 3, end.all);
  assert.match(end.said, /was inside: Street Lamp\.Pole\.Weld[^\n]*require/);
  const bytes = readFileSync(join(project.root, "assets/foreign/street-lamp.rbxm"));
  assert.equal(bytes.subarray(0, 7).toString(), "<roblox");
  // Read the result again: an own look into the file, not the word of the cleaner.
  const look = join(project.base, "look.luau"), out = join(project.root, "assets/foreign/street-lamp.rbxm");
  writeFileSync(look, `local fs, roblox = require("@lune/fs"), require("@lune/roblox")
for _, root in roblox.deserializeModel(fs.readFile(${JSON.stringify(out)})) do print(root.ClassName) for _, one in root:GetDescendants() do print(one.ClassName, one:IsA("BasePart") and one.Anchored) end end`);
  const inside = spawnSync(lune, ["run", look], { encoding: "utf8" }).stdout;
  assert.match(inside, /Part\s+true/);
  assert.doesNotMatch(inside, /Script|Remote/);
  assert.deepEqual(project.json("assets.json").assets.map((one) => [one.name, one.file, one.id, one.licence]), [["street_lamp", "assets/foreign/street-lamp.rbxm", 1001, "creator store"]]);
  assert.match(project.get("CREDITS.md"), /\| Street Lamp \| TreeMaker, free on the Creator Store[^\n]*store\/asset\/1001 \|/);
  // The key went to Roblox, never to the file server.
  const files = roblox.log.filter((one) => one.path.startsWith("/cdn/"));
  assert.equal(files.length, 1);
  assert.ok(files.every((one) => !one.key && one.code === 200));
});

test("the list of numbers keeps what stood there, gives every thing one name, and a broken list is not touched", (t) => {
  const project = smallProject(t, { "assets.json": '{ "assets": [ { "name": "rain", "id": 5, "author": "A", "licence": "cc0" } ] }' }), box = { path: (...parts) => join(project.root, ...parts) };
  assert.equal(intoList(box, { name: "Rain!", id: 6, author: "B", licence: "creator store" }), "rain_2");
  assert.equal(intoList(box, { name: "Mưa rào", file: "assets/mua.ogg", id: 7, author: "me", licence: "own" }), "mua_rao");
  assert.equal(intoList(box, { name: "again", file: "assets/mua.ogg", id: 8, author: "me", licence: "own" }), "mua_rao");
  assert.deepEqual(project.json("assets.json").assets.map((one) => [one.name, one.id]), [["rain", 5], ["rain_2", 6], ["mua_rao", 8]]);
  project.put("assets.json", "{ broken");
  assert.equal(intoList(box, { name: "x", id: 9, author: "me", licence: "own" }), null);
  assert.equal(project.get("assets.json"), "{ broken");
});

test("credit lines go into the table, once, and bend no other line", async (t) => {
  const project = smallProject(t, { "CREDITS.md": "# Credits\n\n| What | Author, licence | Where in this project | From |\n|---|---|---|---|\n| Kit | us | here | kit |\n\n## Assets\n\nNone.\n" }), box = { path: (...parts) => join(project.root, ...parts), config: { name: "x" } };
  assert.equal(credit(box, { what: "Rain | loud", who: "Somebody, CC0", where: "rbxassetid://5", from: "https://a/5" }), true);
  assert.equal(credit(box, { what: "Rain", who: "Somebody, CC0", where: "rbxassetid://5", from: "https://a/5" }), false);
  assert.match(project.get("CREDITS.md"), /\| Kit \| us \| here \| kit \|\n\| Rain \/ loud \| Somebody, CC0 \| rbxassetid:\/\/5 \| https:\/\/a\/5 \|\n\n## Assets\n\nNone\./);
});

test("own things: wrong files are refused here, a yes is needed, nothing is uploaded twice, no fee is accepted", async (t) => {
  const project = smallProject(t), roblox = await withRoblox(t, project), image = png({ w: 8, h: 8, rgb: new Uint8Array(192).fill(80) }), sent = () => roblox.log.filter((one) => one.method === "POST" && one.path === "/assets/v1/assets");
  await rbx(project, "cloud", "game", String(GAME), "--live");
  project.put("a/door.png", image), project.put("a/false.png", "this is text"), project.put("a/film.mp4", "x"), project.put("a/empty.ogg", "");
  assert.match((await rbx(project, "assets", "upload", "a/false.png")).error, /no real png file/);
  assert.match((await rbx(project, "assets", "upload", "a/film.mp4")).error, /does not take \.mp4/);
  assert.match((await rbx(project, "assets", "upload", "a/empty.ogg")).error, /empty/);
  assert.match((await rbx(project, "assets", "upload", "a/none.png")).error, /no file/);
  assert.equal(sent().length, 0);
  const end = await afterYes(project, "assets", "upload", "a/door.png", "--name", "Door");
  assert.equal(end.code, 0, end.all);
  assert.match(end.plan.said, /belongs to the account for good/);
  assert.deepEqual([sent()[0].wish.displayName, sent()[0].wish.creationContext.expectedPrice, end.answer.uploads[0].state], ["Door", 0, "Approved"]);
  assert.deepEqual(project.json("assets.json").assets, [{ name: "door", file: "a/door.png", id: 9000001, owner: "user 77", author: "the owner of this game", licence: "own" }]);
  assert.match((await rbx(project, "assets", "upload", "a/door.png", "--author", "Kenney")).error, /needs its licence/);
  assert.match((await rbx(project, "assets", "upload", "a/door.png")).said, /uploaded before/);
  assert.equal(sent().length, 1);
  project.put("a/reject.png", png({ w: 8, h: 8, rgb: new Uint8Array(192).fill(10) }));
  const no = await afterYes(project, "assets", "upload", "a/reject.png");
  assert.equal(no.code, 1);
  assert.match(no.said, /REFUSED by the moderation/);
  const all = await rbx(project, "assets");
  assert.equal(all.code, 1);
  assert.match(all.said, /Take it out of the game/);
  assert.match((await rbx(project, "assets", "quota")).said, /audio\s+3 of 10 used/);
});

test("a broken connection ends with a sentence and the exit code 1, also in the real program", async (t) => {
  const project = smallProject(t);
  await withRoblox(t, project);
  const vars = Object.assign({}, env, { RBXKIT_CLOUD_BASE: "http://127.0.0.1:9", RBXKIT_CLOUD_STEP: "0.01" });
  const end = spawnSync(process.execPath, [join(kit, "scripts", "rbx.mjs"), "find", "lamp"], { cwd: project.root, encoding: "utf8", env: vars });
  assert.equal(end.status, 1, end.stderr);
  assert.match(end.stderr, /The connection to Roblox broke \(/);
  assert.doesNotMatch(end.stderr, /TypeError|at process|itself has a fault/);
});
