// The list before a release: what is read, what is asked, what opens again; the page; the pictures on their way; the facts in the guides.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { createServer } from "node:http";
import { join } from "node:path";
import { env } from "node:process";
import { test } from "node:test";
import { afterYes, kit, rbx, smallProject, withRoblox } from "./cloud-lib.mjs";
import { GAME, PLACE } from "./cloud-standin.mjs";
import { png } from "../scripts/lib/look/files.mjs";

const PAGE = { name: "Lantern Keepers", text: "Light the lanterns of a sunken town before the tide comes back.\n\nEvery lantern shows a piece of the story.\n\n- Climb roofs and towers\n- Alone or with friends", genre: "Adventure", subgenre: "Exploration", players: 12, devices: ["computer", "phone", "tablet"], privateServers: 0, languages: ["en"] };
const row = (end, id) => end.answer.rows.find((one) => one.id === id);
const plain = (w, h, shade = 90) => png({ w, h, rgb: new Uint8Array(w * h * 3).map((_, i) => (i % 3 === 0 ? shade : (i >> 6) & 127)) });

test("without a key the list asks the person, names one next step, and every line has an official page", async (t) => {
  const project = smallProject(t);
  await withRoblox(t, project);
  delete env.ROBLOX_API_KEY;
  const end = await rbx(project, "ship");
  assert.equal(end.code, 0);
  assert.equal(end.answer.ready, false);
  assert.equal(row(end, "age").state, "ask");
  assert.equal(row(end, "proof").state, "open");
  assert.equal(end.answer.next.do, "rbx check");
  for (const one of end.answer.rows) assert.match(one.link, /^https:\/\//, one.id);
  assert.match(project.get("release/CHECKLIST.md"), /The age check \(`age`\)[^\n]*create\.roblox\.com\/docs/);
  assert.doesNotMatch(end.all, /undefined|NaN|\[object/);
});

test("what a release writes does not make the tested game untested; a change of the game does", async (t) => {
  const project = smallProject(t);
  await withRoblox(t, project);
  project.prove("one");
  const proof = async () => row(await rbx(project, "ship"), "proof").state;
  assert.equal(await proof(), "done");
  assert.equal(await proof(), "done", "the list itself was written in between");
  await rbx(project, "ship", "page"), await rbx(project, "cloud", "game", String(GAME), "--live");
  project.put("release/page.json", JSON.stringify(PAGE)); // by the hand of the assistant
  assert.equal(await proof(), "done");
  project.put("src/ReplicatedStorage/Shared/Config/Coins.luau", "--!strict\nreturn { value = 2 }\n");
  assert.equal(await proof(), "open");
  project.put("src/ReplicatedStorage/Shared/Config/Coins.luau", "--!strict\nreturn { value = 1 }\n");
  project.put("release/page.json", JSON.stringify({ ...PAGE, players: 10 }));
  assert.equal(await proof(), "open", "after a change of the game nothing is carried back by itself");
});

test("answers of the person are kept as yes or no, and can be taken back", async (t) => {
  const project = smallProject(t);
  await withRoblox(t, project);
  await rbx(project, "ship", "age", "--done", "by face");
  assert.equal(row(await rbx(project, "ship"), "age").state, "done");
  await rbx(project, "ship", "age", "--no", "the form is not offered");
  const end = await rbx(project, "ship");
  assert.equal(row(end, "age").state, "open");
  assert.match(row(end, "age").say, /not offered/);
  await rbx(project, "ship", "age", "--forget");
  assert.equal(row(await rbx(project, "ship"), "age").state, "ask");
  // What the kit can read itself counts more than an answer.
  const proof = await rbx(project, "ship", "proof", "--done");
  assert.match(proof.said, /still sees/);
});

test("the questions about content find their places, and open again when an update brings a new topic", async (t) => {
  const project = smallProject(t, { "src/ServerScriptService/Services/Fight.luau": '--!strict\nlocal sword = 1\nreturn { damage = 10, sword = sword }\n' });
  await withRoblox(t, project);
  const first = await rbx(project, "ship", "rating");
  assert.deepEqual(first.answer.found.map((one) => one.id), ["violence"]);
  assert.match(first.said, /Fight\.luau:2/);
  assert.match(project.get("release/questionnaire.md"), /### violence[\s\S]*Fight\.luau:2/);
  await rbx(project, "ship", "rating", "--done");
  assert.equal(row(await rbx(project, "ship"), "rating").state, "done");
  project.put("src/ReplicatedStorage/Shared/Content/Drinks.luau", '--!strict\nreturn { "beer" }\n');
  const later = row(await rbx(project, "ship"), "rating");
  assert.equal(later.state, "open");
  assert.match(later.say, /new since the answer[^\n]*substances \([^)]*Drinks\.luau:2\)/);
});

test("notes behind -- and files of the kit are not taken for content", async (t) => {
  const project = smallProject(t, { "src/ServerScriptService/Services/A.luau": "--!strict\n-- no blood and no gun here\nreturn { therapist = 1, class = 2 }\n", "src/ServerScriptService/Kit/B.luau": 'return { "sword", "casino" }\n' });
  await withRoblox(t, project);
  assert.deepEqual((await rbx(project, "ship", "rating")).answer.found, []);
});

test("the page: a first version from the project, faults with a reason, foreign names refused", async (t) => {
  const project = smallProject(t);
  await withRoblox(t, project);
  delete env.ROBLOX_API_KEY;
  const first = await rbx(project, "ship", "page");
  assert.equal(first.code, 1);
  assert.match(first.said, /still open/);
  assert.equal(project.json("release/page.json").genre, "Obby & platformer");
  const bad = async (more) => { project.put("release/page.json", JSON.stringify({ ...PAGE, ...more })); const end = await rbx(project, "ship", "page"); return end.answer.rows.filter((one) => one.state !== "ok").map((one) => `${one.state} ${one.name}: ${one.say}`).join("\n"); };
  assert.equal(await bad({}), "");
  assert.match(await bad({ name: "Pokemon Lanterns" }), /bad name: "pokemon" belongs to somebody else/);
  assert.match(await bad({ name: "Blox Lanterns" }), /belong to Roblox/);
  assert.match(await bad({ text: PAGE.text + "\nJoin discord.gg/abc" }), /bad text: Links/);
  assert.match(await bad({ text: PAGE.text + " A great hangout with a vibe." }), /16 and older/);
  assert.match(await bad({ text: "x".repeat(1001) + " lantern" }), /1009 characters/);
  assert.match(await bad({ genre: "Horror" }), /no genre "Horror"/);
  assert.match(await bad({ subgenre: "Tycoon" }), /does not belong to Adventure/);
  assert.match(await bad({ devices: ["computer"] }), /look devices/);
});

test("the page goes to Roblox only after a yes, only what is different, and is read back", async (t) => {
  const project = smallProject(t, { "release/page.json": JSON.stringify(PAGE) }), roblox = await withRoblox(t, project);
  await rbx(project, "cloud", "game", String(GAME), "--live");
  const plan = await rbx(project, "ship", "page", "--send");
  assert.equal(plan.code, 2);
  assert.equal(roblox.log.filter((one) => one.method === "PATCH").length, 0);
  const end = await rbx(project, "ship", "page", "--send", "--yes", plan.answer.word);
  assert.equal(end.code, 0, end.all);
  assert.deepEqual(end.answer.changed, ["name", "text", "privateServers"]);
  assert.equal(roblox.game(GAME).places[PLACE].name, "Lantern Keepers");
  assert.equal(roblox.game(GAME).privateServerPriceRobux, 0);
  assert.equal((await rbx(project, "ship", "page", "--send")).answer.same, true);
  // The old yes does not hold for another text.
  project.put("release/page.json", JSON.stringify({ ...PAGE, text: PAGE.text + "!" }));
  assert.equal((await rbx(project, "ship", "page", "--send", "--yes", plan.answer.word)).code, 2);
  assert.equal(row(await rbx(project, "ship"), "page").state, "open");
});

test("pictures: uploaded once, icon and list set, pictures of the person stay, a refused one is named and left out", async (t) => {
  const project = smallProject(t, { "release/shots.json": JSON.stringify({ shots: [{ id: "place", promise: "Here I want to be." }] }) }), roblox = await withRoblox(t, project);
  await rbx(project, "cloud", "game", String(GAME), "--live");
  project.put("release/pictures/icon.png", plain(512, 512));
  project.put("release/pictures/place.png", plain(640, 360));
  assert.match((await rbx(project, "ship", "pictures", "--send")).error, /only a sketch/);
  project.put("release/pictures/place.png", plain(1920, 1080));
  roblox.game(GAME).places[PLACE].previews = [{ asset: "assets/55", altText: "from the person" }], roblox.state.assets[55] = { path: "assets/55" };
  const end = await afterYes(project, "ship", "pictures", "--send");
  assert.equal(end.code, 0, end.all);
  const { icon, previews } = roblox.game(GAME).places[PLACE], made = roblox.log.filter((one) => one.method === "POST" && one.path === "/assets/v1/assets");
  assert.equal(made.length, 2);
  for (const one of made) assert.deepEqual([one.wish.assetType, one.wish.creationContext.expectedPrice, one.wish.creationContext.assetPrivacy, one.wish.creationContext.creator.userId], ["Image", 0, "OpenUse", "77"]);
  assert.match(icon, /^assets\/\d+$/);
  assert.equal(previews.length, 2);
  assert.equal(previews[1].asset, "assets/55");
  assert.match(previews[0].altText, /Here I want to be/);
  // Again: nothing is uploaded twice.
  assert.equal((await afterYes(project, "ship", "pictures", "--send")).code, 0);
  assert.equal(roblox.log.filter((one) => one.method === "POST" && one.path === "/assets/v1/assets").length, 2);
  assert.equal(row(await rbx(project, "ship"), "pictures").state, "done");
  // The stand-in refuses files with "reject" in the name.
  project.put("release/shots.json", JSON.stringify({ shots: [{ id: "reject" }] }));
  project.put("release/pictures/reject.png", plain(1920, 1080, 30));
  const no = await afterYes(project, "ship", "pictures", "--send", "--only", "reject");
  assert.equal(no.code, 1);
  assert.match(no.said, /refused reject/);
});

test("the official pages are compared again: same, changed and silent ones are told apart", async (t) => {
  const project = smallProject(t);
  await withRoblox(t, project);
  const { rules } = JSON.parse(readFileSync(join(kit, "data", "platform-rules.json"), "utf8")), pages = new Map();
  for (const rule of Object.values(rules)) if (/^https:\/\/create\.roblox\.com\/docs\//.test(rule.link) && rule.quote) pages.set(new URL(rule.link).pathname, `${pages.get(new URL(rule.link).pathname) ?? "last_updated: 2027-01-05T00:00:00Z\n"}\n${rule.quote}`);
  const genre = new URL(rules["page.genre-days"].link).pathname, groups = new URL(rules["group.price"].link).pathname;
  pages.set(genre, "last_updated: 2027-01-05T00:00:00Z\nYou can change genres whenever you want.");
  pages.delete(groups);
  const server = createServer((request, response) => { const text = pages.get(request.url.replace(/\.md$/, "")); response.writeHead(text ? 200 : 404); response.end(text ?? ""); });
  await new Promise((ready) => server.listen(0, "127.0.0.1", ready));
  env.RBXKIT_DOCS_BASE = `http://127.0.0.1:${server.address().port}`;
  t.after(() => { delete env.RBXKIT_DOCS_BASE; server.close(); });
  const end = await rbx(project, "ship", "rules");
  assert.equal(end.code, 1);
  assert.deepEqual(end.answer.rows.filter((one) => one.state === "changed").map((one) => one.id), ["page.genre-days"]);
  assert.equal(end.answer.missing, 1);
  assert.ok(end.answer.same > 150);
});

test("every fact that a guide names exists, and a number beside it is the number of the fact", () => {
  const { rules } = JSON.parse(readFileSync(join(kit, "data", "platform-rules.json"), "utf8")), groups = new Set(Object.keys(rules).map((id) => id.split(".")[0])), folder = join(kit, "references"), wrong = [];
  let count = 0;
  for (const file of readdirSync(folder).filter((name) => ["studio", "without-studio", "release", "store-page", "after-release", "free-assets", "account", "vietnam"].includes(name.replace(".md", "")))) {
    const text = readFileSync(join(folder, file), "utf8");
    for (const line of text.split("\n").map((one) => one.replace(/^\s*\d+\. /, ""))) for (const [, id] of line.matchAll(/`([a-z0-9]+\.[a-z0-9-]+)`/g)) {
      if (!groups.has(id.split(".")[0]) || id.endsWith(".md")) continue;
      count++;
      const rule = rules[id];
      if (!rule) { wrong.push(`${file}: no fact ${id}`); continue; }
      // A line that names one fact with a number of its own must not say another number of the same unit.
      const said = typeof rule.value === "number" && rule.value > 1 && [...line.matchAll(new RegExp(`(\\d[\\d,.]*)\\s*(${String(rule.unit).split(" ")[0]})\\b`, "gi"))].map((m) => Number(m[1].replace(/,(?=\d{3})/g, "")));
      if (said && said.length === 1 && [...line.matchAll(/`[a-z0-9]+\.[a-z0-9-]+`/g)].length === 1 && said[0] !== rule.value) wrong.push(`${file}: "${line.trim().slice(0, 90)}" but ${id} is ${rule.value}`);
    }
  }
  assert.deepEqual(wrong, []);
  assert.ok(count > 100, String(count));
});
