// The client for Open Cloud against the stand-in: the key, waiting, every kind of error, saving, running, and never publishing by accident.
import assert from "node:assert/strict";
import { mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { env } from "node:process";
import { test } from "node:test";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { openCloud, pauseOf, reasonOf } from "../scripts/lib/cloud/http.mjs";
import { keyLink, rightsOf, WISHES } from "../scripts/lib/cloud/key.mjs";
import { afterYes, kit, rbx, smallProject, withRoblox } from "./cloud-lib.mjs";
import { GAME, PLACE } from "./cloud-standin.mjs";

const start = async (t, settings) => { const project = smallProject(t), roblox = await withRoblox(t, project, settings); return { project, roblox }; };
const remembered = async (t, settings) => { const both = await start(t, settings); assert.equal((await rbx(both.project, "cloud", "game", String(GAME))).code, 0); both.roblox.log.length = 0; return both; };

test("the ready link has the form of the official page and only the rights that were wished", () => {
  const url = new URL(keyLink(["test", "publish"], GAME));
  assert.equal(url.origin + url.pathname, "https://create.roblox.com/dashboard/credentials");
  assert.deepEqual(url.searchParams.getAll("prefill"), ["1"]);
  assert.deepEqual(url.searchParams.getAll("scope"), [`universe-places:${GAME}:write`, `universe.place.luau-execution-session:${GAME}:read,write`, "asset:U:read", `universe:${GAME}:publish`]);
  assert.equal(new URL(keyLink(["test"])).searchParams.getAll("scope")[0], "universe-places::write"); // the person chooses the game in the form
  assert.ok(Buffer.byteLength(keyLink(Object.keys(WISHES))) < 4096);
  assert.deepEqual(rightsOf(["publish", "page"]).find((one) => one.scope === "universe").operations, ["write", "publish"]);
});

test("the key is found in the variable or in the file, never inside the project, and a login cookie is refused", async (t) => {
  const { project, roblox } = await start(t);
  assert.match((await rbx(project, "cloud")).said, /works: "RBXKit"/);
  delete env.ROBLOX_API_KEY;
  const none = await rbx(project, "cloud", "game", String(GAME));
  assert.equal(none.code, 1);
  assert.match(none.advice, /rbx cloud key --for test/);
  const file = join(project.home, "roblox-key.txt");
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, `# my key\n\n"${roblox.key}"\r\n`);
  assert.match((await rbx(project, "cloud")).said, /works: "RBXKit", from .*roblox-key\.txt/);
  writeFileSync(file, "_|WARNING:-DO-NOT-SHARE-THIS.--Sharing-this-will-allow-someone-to-log-in-as-you|_ABCDEF");
  const cookie = await rbx(project, "cloud");
  assert.match(cookie.error, /login cookie/);
  assert.ok(!cookie.all.includes("ABCDEF"));
  writeFileSync(file, "abc");
  assert.match((await rbx(project, "cloud")).error, /not a whole key/);
  project.put("key.txt", roblox.key);
  env.ROBLOX_API_KEY_FILE = join(project.root, "key.txt");
  assert.match((await rbx(project, "cloud")).error, /inside the project/);
});

test("the empty key file is readable only by its owner and never overwrites a key", async (t) => {
  const { project } = await start(t), file = join(project.home, "roblox-key.txt");
  await rbx(project, "cloud", "key", "--open");
  if (process.platform !== "win32") assert.equal(statSync(file).mode & 0o777, 0o600);
  writeFileSync(file, "something the person pasted 0123456789");
  await rbx(project, "cloud", "key", "--open");
  assert.equal(readFileSync(file, "utf8"), "something the person pasted 0123456789");
});

test("a key on the command line is refused before anything is sent", async (t) => {
  const { project, roblox } = await start(t);
  for (const args of [["--key", "abc"], ["save", "--api-key=abc"], ["game", "A".repeat(80)]]) assert.match((await rbx(project, "cloud", ...args)).error, /never typed into a command/);
  assert.equal(roblox.log.length, 0);
});

test("a key that lies in the project is found, and publishing stops", async (t) => {
  const { project, roblox } = await remembered(t);
  project.put("src/ServerScriptService/Secret.luau", `return "${roblox.key}"`);
  const look = await rbx(project, "cloud");
  assert.equal(look.code, 1);
  assert.match(look.said, /DANGER.*Secret\.luau/);
  await rbx(project, "cloud", "game", String(GAME), "--live");
  project.prove();
  assert.match((await rbx(project, "publish")).error, /key for Roblox stands in src\/ServerScriptService\/Secret\.luau/);
  assert.ok(!roblox.log.some((one) => one.method === "PATCH"));
});

test("save sends a version that is not published, in the documented form", async (t) => {
  const { project, roblox } = await remembered(t);
  project.prove("hello");
  const end = await rbx(project, "cloud", "save");
  assert.deepEqual([end.code, end.answer.version, end.answer.published], [0, 2, false]);
  const sent = roblox.log.find((one) => one.method === "PATCH");
  assert.deepEqual(sent.wish, { assetId: String(PLACE), assetType: "Place", published: false });
  assert.deepEqual(sent.right, ["universe-places:write", "asset:write"]);
  const stored = roblox.game(GAME).places[PLACE].versions.at(-1);
  assert.equal(stored.data.toString(), "<roblox!hello");
  assert.equal(stored.published, false);
});

test("no file, a wrong file and a place that is held by Team Create give one clear sentence", async (t) => {
  const { project, roblox } = await remembered(t);
  assert.match((await rbx(project, "cloud", "save")).error, /no place file yet/);
  project.put("out/small-game.rbxl", "PNG");
  assert.match((await rbx(project, "cloud", "save")).error, /not a place file/);
  project.prove();
  roblox.game(GAME).places[PLACE].team = true;
  const held = await rbx(project, "cloud", "save");
  assert.match(held.error + held.advice, /Team Create/);
});

test("too many requests: the kit waits as long as the answer says and gives up with a clear time", async (t) => {
  const { project, roblox } = await remembered(t);
  project.prove();
  roblox.next({ match: /^PATCH/, status: 429, headers: { "retry-after": "0.2" } });
  roblox.next({ match: /^PATCH/, status: 429, headers: { "x-ratelimit-reset": "0.2" } });
  const began = Date.now(), end = await rbx(project, "cloud", "save");
  assert.equal(end.code, 0);
  assert.ok(Date.now() - began >= 390, "it waited");
  assert.equal(roblox.log.filter((one) => one.method === "PATCH").length, 3);
  roblox.next({ match: /^PATCH/, status: 429, headers: { "retry-after": "900" } });
  const long = await rbx(project, "cloud", "save");
  assert.match(long.error, /fewer requests/);
  assert.match(long.advice, /15 minute/);
  const headers = (all) => new Headers(all);
  assert.deepEqual([pauseOf(headers({}), 0), pauseOf(headers({}), 3), pauseOf(headers({ "x-ratelimit-reset": "20" }), 0)], [1, 8, 20]);
  assert.ok(Math.abs(pauseOf(headers({ "retry-after": new Date(Date.now() + 30_000).toUTCString() }), 0) - 30) < 2);
});

test("a fault of Roblox: questions are asked again, orders are not sent twice", async (t) => {
  const { project, roblox } = await remembered(t);
  project.prove();
  roblox.next({ match: /^GET/, status: 502, body: { message: "bad gateway" }, headers: { "retry-after": "0.05" }, times: 2 });
  assert.equal((await rbx(project, "cloud", "versions")).code, 0);
  roblox.log.length = 0;
  roblox.next({ match: /^PATCH/, status: 500, body: { message: "oops" } });
  const broken = await rbx(project, "cloud", "save");
  assert.match(broken.error, /fault right now \(500\).*oops/);
  assert.match(broken.advice, /may have been carried out/);
  assert.equal(roblox.log.filter((one) => one.method === "PATCH").length, 1);
});

test("wrong key, missing right, wrong game, strange answers: a sentence and a next step each time", async (t) => {
  const { project, roblox } = await remembered(t, { rights: ["universe.place.luau-execution-session:write", "asset:read"] });
  project.prove();
  const right = await rbx(project, "cloud", "save");
  assert.match(right.error, new RegExp(`needs the right universe-places:write for the game ${GAME}`));
  assert.match(right.advice, /create\.roblox\.com\/dashboard\/credentials/);
  roblox.next({ match: /^PATCH/, status: 401, body: { errors: [{ code: 0, message: "Invalid API Key" }] } });
  assert.match((await rbx(project, "cloud", "save")).error, /does not accept the key/);
  roblox.next({ match: /^PATCH/, status: 404, body: { code: "NOT_FOUND", message: "gone" } });
  assert.match((await rbx(project, "cloud", "save")).error, /does not find the place/);
  roblox.next({ match: /^PATCH/, status: 418, body: Buffer.from("<html><b>teapot</b></html>") });
  assert.match((await rbx(project, "cloud", "save")).error, /refuses the request \(418\).*teapot/);
  assert.match((await rbx(project, "cloud", "game", "1234567")).error, /knows no game/);
  assert.match((await rbx(project, "cloud", "game", "https://www.roblox.com/games/123456/Name")).error, /names only the place/);
});

test("all four shapes of error texts are read", () => {
  assert.equal(reasonOf('{"errors":[{"code":0,"message":"Invalid API Key"}]}'), "Invalid API Key");
  assert.equal(reasonOf('{"code":"INVALID_ARGUMENT","message":"Invalid User ID in the request."}'), "Invalid User ID in the request.");
  assert.equal(reasonOf('{"error":"INVALID_ARGUMENT","message":"Invalid cursor.","errorDetails":[]}'), "Invalid cursor.");
  assert.equal(reasonOf('{"errors":{"assetId":["The value \'a\' is not valid."]},"title":"One or more validation errors occurred.","status":400}'), "assetId: The value 'a' is not valid.; One or more validation errors occurred.");
  assert.equal(reasonOf("<html>Bad <b>gateway</b></html>"), "Bad gateway");
});

test("a broken line and a silent server are told apart from a refusal", async (t) => {
  const { project, roblox } = await remembered(t);
  project.prove();
  roblox.next({ match: /^PATCH/, cut: true });
  const cut = await rbx(project, "cloud", "save");
  assert.match(cut.error, /connection to Roblox broke/);
  assert.match(cut.advice, /may have arrived/);
  env.RBXKIT_CLOUD_BASE = "http://127.0.0.1:9";
  assert.match((await rbx(project, "cloud", "save")).error, /connection to Roblox broke/);
  env.RBXKIT_CLOUD_BASE = "https://roblox.example.com";
  assert.match((await rbx(project, "cloud", "save")).error, /only name this computer/);
});

test("the key never shows up: not in texts, not in answers, not in addresses, not in files", async (t) => {
  const { project, roblox } = await remembered(t);
  project.prove();
  roblox.next({ match: /^PATCH/, status: 400, body: { message: `key ${roblox.key} is bad` } });
  const ends = [];
  for (const args of [[], ["save"], ["save"], ["run"], ["key"]]) ends.push(await rbx(project, "cloud", ...args));
  for (const end of ends) assert.ok(!end.all.includes(roblox.key), end.all);
  assert.match(ends[1].error, /key \(key\) is bad/);
  for (const one of roblox.log) { assert.ok(!one.path.includes(roblox.key)); if (!one.path.includes("introspect")) assert.equal(one.key, roblox.key); }
  for (const file of ["rbxkit.json", ".rbxkit/cloud.json", "out/report.json"]) assert.ok(!(project.get(file) ?? "").includes(roblox.key));
});

test("a script runs against the saved version, its log is read page by page, a mistake is told", async (t) => {
  const { project, roblox } = await remembered(t);
  project.prove();
  await rbx(project, "cloud", "save");
  project.put("tests/hello.luau", 'print("one")\nprint("two")\nprint("three")\nreturn true');
  const good = await rbx(project, "cloud", "run", "tests/hello.luau", "--seconds", "20");
  assert.equal(good.code, 0);
  assert.deepEqual(good.answer.lines.map((line) => line.text), ["one", "two", "three"]);
  const order = roblox.log.find((one) => /luau-execution-session-tasks$/.test(one.path));
  assert.equal(order.path, `/cloud/v2/universes/${GAME}/places/${PLACE}/versions/2/luau-execution-session-tasks`);
  assert.equal(order.json.timeout, "20s");
  assert.match((await rbx(project, "cloud", "log")).said, /one[\s\S]*two[\s\S]*three/);
  project.put("tests/bad.luau", 'error("boom")');
  const bad = await rbx(project, "cloud", "run", "tests/bad.luau");
  assert.equal(bad.code, 1);
  assert.match(bad.said, /script itself stopped with a mistake/);
  assert.equal(project.json("out/report.json").cloud.ok, false);
  assert.match(bad.said, /Not tested by this/);
});

test("scripts do not run in a game that is open to players, unless the person wants it there", async (t) => {
  const { project, roblox } = await remembered(t);
  project.prove();
  roblox.game(GAME).visibility = "PUBLIC";
  assert.match((await rbx(project, "cloud", "run")).error, /open to players/);
  assert.ok(!roblox.log.some((one) => one.path.includes("luau-execution")));
});

test("a new private game is made only after a yes", async (t) => {
  const { project, roblox } = await start(t);
  const { plan, code, answer } = await afterYes(project, "cloud", "new", "Lighthouse");
  assert.equal(plan.code, 2);
  assert.equal(code, 0);
  const made = roblox.game(answer.universe);
  assert.deepEqual([made.visibility, made.places[answer.place].name], ["PRIVATE", "Lighthouse"]);
  const orders = roblox.log.filter((one) => one.path.includes("create"));
  assert.equal(orders.length, 1);
  assert.deepEqual(orders[0].json, { templatePlaceId: 95206881, isPublish: false });
  assert.deepEqual(project.json("rbxkit.json").roblox.test, { universe: answer.universe, place: answer.place });
  assert.match((await rbx(project, "cloud", "new", "Again")).error, /exists already/);
});

test("going back to an old version asks, and says that it is not live by that", async (t) => {
  const { project, roblox } = await remembered(t);
  project.prove();
  await rbx(project, "cloud", "save");
  const { code, answer, said } = await afterYes(project, "cloud", "back", "1");
  assert.deepEqual([code, answer.version, answer.published], [0, 3, false]);
  assert.match(said, /not published/);
  assert.equal(roblox.game(GAME).places[PLACE].versions.length, 3);
  assert.match((await rbx(project, "cloud", "back", "1", "--yes", "AAAAA")).said, /does not belong to this plan/);
});

test("every dated fact has a sentence, a page, a day and says how sure it is", () => {
  const { rules, sure } = JSON.parse(readFileSync(join(kit, "data", "platform-rules.json"), "utf8"));
  for (const [id, rule] of Object.entries(rules)) {
    assert.match(id, /^[a-z]+\.[a-z0-9-]+$/, id);
    assert.ok(rule.say.length > 10 && rule.say.length < 260, `${id}: ${rule.say.length}`);
    assert.match(rule.link, /^https:\/\//, id);
    assert.match(rule.read, /^2\d{3}-\d\d-\d\d$/, id);
    assert.ok(sure[rule.sure], id);
    if (rule.sure === "official" || rule.sure === "announced") assert.ok(rule.quote || rule.note, `${id} has no quote`);
    // The help pages refuse automatic readers: their facts must carry the warning.
    if (/en\.help\.roblox\.com|help\.tipalti\.com/.test(rule.link)) assert.equal(rule.sure, "compare", id);
  }
  const ctx = makeContext({ folder: kit, quiet: true });
  assert.equal(typeof openCloud(ctx, { key: "x".repeat(30), from: "test" }).get, "function");
});
