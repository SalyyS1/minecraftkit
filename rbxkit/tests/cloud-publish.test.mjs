// The gate in front of publishing: nothing goes out without passed checks, a copy, a shown plan and one yes for exactly this file.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { env } from "node:process";
import { test } from "node:test";
import { afterYes, rbx, smallProject, withRoblox } from "./cloud-lib.mjs";
import { GAME, PLACE } from "./cloud-standin.mjs";

const TEST = 7000000500, TESTPLACE = 90000000500;
async function start(t, settings) {
  const project = smallProject(t), roblox = await withRoblox(t, project, settings);
  roblox.makeGame(TEST, TESTPLACE, { name: "Small Game test" });
  await rbx(project, "cloud", "game", String(GAME), "--live");
  await rbx(project, "cloud", "game", String(TEST));
  roblox.log.length = 0;
  return { project, roblox, sent: () => roblox.log.filter((one) => one.method === "PATCH"), live: () => roblox.game(GAME).places[PLACE].versions.at(-1) };
}

test("a failed check stops the real game before any question, and names file and line", async (t) => {
  const { project, sent } = await start(t);
  project.prove("one", { check: true, play: false });
  const end = await rbx(project, "publish");
  assert.equal(end.code, 1);
  assert.match(end.error, /rbx play found 1 problem.*Nothing was published/);
  assert.match(end.said, /doors: the door leads nowhere \(src\/Door\.luau:3\)/);
  assert.equal(sent().length, 0);
});

test("without a yes nothing goes out; with the word exactly the shown file goes out", async (t) => {
  const { project, roblox, sent, live } = await start(t);
  project.prove("shown to the person");
  const plan = await rbx(project, "publish");
  assert.equal(plan.code, 2);
  assert.equal(plan.answer.waits, "yes");
  assert.match(plan.said, /first version that goes out/);
  assert.match(plan.said, /Soon, 2027-02-18/);
  assert.equal(sent().length, 0);
  project.prove("shown to the person");
  assert.match((await rbx(project, "publish", "--yes", "yes")).said, /does not belong to this plan/);
  assert.equal(sent().length, 0);
  project.prove("made later, never shown");
  const end = await rbx(project, "publish", "--yes", plan.answer.word.toLowerCase(), "--note", "First version");
  assert.equal(end.code, 0);
  assert.equal(sent().length, 1);
  assert.deepEqual(sent()[0].wish, { assetId: String(PLACE), assetType: "Place", published: true });
  assert.deepEqual([live().data.toString(), live().published], ["<roblox!shown to the person", true]);
  assert.match(end.said, /still private/);
  const copy = join(project.root, end.answer.copy);
  assert.equal(readFileSync(copy, "utf8"), "<roblox!shown to the person");
  assert.match(project.get("release/RELEASES.md"), /First version[\s\S]*Version on Roblox: 2/);
  // The same yes does not count twice.
  project.prove("made later, never shown");
  assert.equal((await rbx(project, "publish", "--yes", plan.answer.word)).code, 2);
  assert.equal(roblox.game(GAME).places[PLACE].versions.length, 2);
});

test("a part that did not run is named in the plan and is never called passed", async (t) => {
  const { project } = await start(t);
  project.prove("one");
  const report = project.json("out/report.json");
  report.check = { ...report.check, ok: false, rows: [{ name: "types", state: "skipped", say: "Not checked: luau-lsp is not installed.", do: "rbx doctor --fix" }] };
  project.put("out/report.json", JSON.stringify(report));
  const plan = await rbx(project, "publish");
  assert.equal(plan.code, 2, plan.all);
  assert.match(plan.said, /rbx check: passed for exactly these files, but 1 part did not run \(rbx doctor --fix\)/);
  assert.match(plan.said, /Not proven:[\s\S]*types: Not checked/);
});

test("the second version says what changed, and the first can come back", async (t) => {
  const { project, live } = await start(t);
  project.prove("one");
  assert.equal((await afterYes(project, "publish")).code, 0);
  project.put("src/ReplicatedStorage/Shared/Config/Prices.luau", "return {}");
  project.put("src/ServerScriptService/Main.server.luau", "--!strict\nprint(2)\n");
  project.put("world/plan.luau", "return {}");
  project.prove("two");
  const { plan, said, code } = await afterYes(project, "publish");
  assert.equal(code, 0);
  assert.match(plan.said, /Code: 1 changed \(Main\), 1 new \(Prices\)/);
  assert.match(plan.said, /World: 1 new \(plan\)/);
  assert.match(said, /rbx publish --copy 1/);
  const back = await afterYes(project, "publish", "--copy", "1");
  assert.match(back.plan.said, /Goes back to version 1[\s\S]*Careful: what players saved/);
  assert.equal(back.code, 0);
  assert.equal(live().data.toString(), "<roblox!one");
  assert.deepEqual((await rbx(project, "publish", "--list")).answer.releases.map((one) => [one.number, one.version]), [[1, 2], [2, 3], [3, 4]]);
  assert.match((await rbx(project, "publish", "--copy", "9")).error, /no copy with the number 9/);
});

test("the private test game: a standing yes holds only while the game is private", async (t) => {
  const { project, roblox, sent } = await start(t);
  project.prove("try one", { check: false });
  const plan = await rbx(project, "publish", "--test");
  assert.equal(plan.code, 2);
  assert.match(plan.said, /1 problem open/);
  assert.equal((await rbx(project, "publish", "--test", "--yes", plan.answer.word, "--always")).code, 0);
  project.prove("try two");
  const second = await rbx(project, "publish", "--test");
  assert.equal(second.code, 0, second.all);
  assert.equal(roblox.game(TEST).places[TESTPLACE].versions.at(-1).data.toString(), "<roblox!try two");
  roblox.game(TEST).visibility = "PUBLIC";
  project.prove("try three");
  const open = await rbx(project, "publish", "--test");
  assert.match(open.error, /open to players/);
  assert.equal(sent().length, 2);
  // The real game never accepts a standing yes.
  project.prove("try three");
  const real = await rbx(project, "publish");
  assert.equal(real.code, 2);
  await rbx(project, "publish", "--yes", real.answer.word, "--always");
  project.prove("try four");
  assert.equal((await rbx(project, "publish")).code, 2);
});

test("a line that breaks after the order: the kit looks before it says anything, and does not send twice", async (t) => {
  const { project, roblox, sent } = await start(t);
  project.prove("one");
  const plan = await rbx(project, "publish");
  roblox.next({ match: /^PATCH/, cutAfter: true });
  const end = await rbx(project, "publish", "--yes", plan.answer.word);
  assert.equal(end.code, 0, end.all);
  assert.equal(end.answer.version, 2);
  assert.equal(sent().length, 1);
});

test("Roblox stores the file but does not publish it: that is not called a success", async (t) => {
  const { project, roblox } = await start(t);
  project.prove("one");
  roblox.game(GAME).places[PLACE].team = true;
  const end = await afterYes(project, "publish");
  assert.equal(end.code, 1);
  assert.match(end.error + end.advice, /Team Create/);
  assert.equal(project.get("release/RELEASES.md"), null);
});

test("without a key the same gate prepares everything for Studio, and the diary is written after the word done", async (t) => {
  const { project, sent } = await start(t);
  project.prove("by hand");
  delete env.ROBLOX_API_KEY;
  const plan = await rbx(project, "publish");
  assert.deepEqual([plan.code, plan.answer.waits], [2, "person"]);
  assert.match(plan.said, /File > Publish As/);
  assert.equal(sent().length, 0);
  assert.equal((await rbx(project, "publish", "--done", "7")).code, 0);
  assert.match(project.get("release/RELEASES.md"), /Version on Roblox: 7/);
  assert.match((await rbx(project, "publish", "--done")).error, /no version waiting/);
});

test("ending old servers asks first and gives players time", async (t) => {
  const { project, roblox } = await start(t);
  assert.match((await rbx(project, "publish", "--restart", "90")).error, /1 to 60/);
  assert.equal((await afterYes(project, "publish", "--restart", "5")).code, 0);
  assert.deepEqual(roblox.log.at(-1).json, { closeAllVersions: false, bleedOffServers: true, bleedOffDurationMinutes: 5 });
});
