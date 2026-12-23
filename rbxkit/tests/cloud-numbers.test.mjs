// The numbers after a release: read from the interface or from a saved table, honest about small counts, one weak step at a time.
import assert from "node:assert/strict";
import { env } from "node:process";
import { test } from "node:test";
import { between, fromTable, weakest } from "../scripts/lib/cloud/numbers.mjs";
import { openRules } from "../scripts/lib/cloud/rules.mjs";
import { kit, rbx, smallProject, withRoblox } from "./cloud-lib.mjs";
import { GAME } from "./cloud-standin.mjs";

const rules = openRules(kit);
const days = (count, value) => Array.from({ length: count }, (_, i) => ({ time: new Date(Date.now() - (i + 1) * 86_400_000).toISOString().slice(0, 10) + "T00:00:00Z", value }));
// What Roblox would answer for a game with `fresh` new people a day.
function fill(roblox, fresh, values, bands = {}) {
  roblox.state.numbers = { "DailyActiveUsers/IsNewUser": [{ breakdowns: [{ dimension: "IsNewUser", value: "True" }], dataPoints: days(14, fresh) }, { breakdowns: [{ dimension: "IsNewUser", value: "False" }], dataPoints: days(14, 5) }], ...Object.fromEntries(Object.entries(values).map(([name, value]) => [name, [{ breakdowns: [], dataPoints: days(14, value) }]])) };
  roblox.state.bands = bands;
}
async function start(t) { const project = smallProject(t), roblox = await withRoblox(t, project); await rbx(project, "cloud", "game", String(GAME), "--live"); return { project, roblox }; }

test("with a key: new people are counted, the weakest step is named, compared with the band of Roblox", async (t) => {
  const { project, roblox } = await start(t);
  fill(roblox, 40, { RFYDuration0To60: 0.1, RFYDuration61To180: 0.12, AverageSessionLengthMinutes: 7, ForwardD1Retention: 0.03, PayingUsersCVR: 0.01, ClientCrashRate15m: 0.004 }, { ForwardD1Retention: { 10: 0.02, 50: 0.06, 90: 0.14 } });
  const end = await rbx(project, "numbers");
  assert.equal(end.code, 0, end.all);
  assert.equal(end.answer.newcomers, 560);
  assert.equal(end.answer.weak, "next-day");
  assert.match(end.said, /middle 6\.0 %, best tenth 14 % \(similar games, from Roblox\)/);
  assert.match(end.said, /One change: /);
  assert.match(project.get("release/NUMBERS.md"), /560 new players/);
});

test("a slow answer of Roblox is waited for, a missing right is said once and the rest still works", async (t) => {
  const { project, roblox } = await start(t);
  fill(roblox, 40, { ForwardD1Retention: 0.12, AverageSessionLengthMinutes: 11 });
  roblox.state.slowNumbers = true;
  assert.equal((await rbx(project, "numbers")).answer.state, "fine");
  roblox.state.slowNumbers = false;
  roblox.state.keys[roblox.key].rights.delete("universe.analytics:read");
  const no = await rbx(project, "numbers");
  assert.match(no.error + no.advice, /universe\.analytics:read|does not accept/);
});

test("small numbers: nothing is judged below 100 new people", async (t) => {
  const { project, roblox } = await start(t);
  fill(roblox, 4, { RFYDuration0To60: 0.7, ForwardD1Retention: 0 });
  const end = await rbx(project, "numbers");
  assert.equal(end.answer.state, "early");
  assert.match(end.said, /Too early: 56 new players/);
  assert.doesNotMatch(end.said, /One change/);
});

test("the order of a visit decides, and only what is certain counts", () => {
  const judge = (newcomers, values) => { const end = weakest({ newcomers, values, bands: {} }, rules); return end.id ?? end.state; };
  assert.equal(judge(300, { "gone-60": 0.45, "next-day": 0.02, "next-week": 0.001 }), "gone-60");
  assert.equal(judge(300, { "gone-60": 0.18, "gone-180": 0.36, minutes: 4 }), "gone-180");
  assert.equal(judge(500, { crashes: 0.06, "gone-60": 0.5 }), "crashes");
  assert.equal(judge(900, { "gone-60": 0.1, "next-day": 0.11, "next-week": 0.002 }), "next-week");
  assert.equal(judge(900, { "next-day": 0.14, "next-week": 0.03, payers: 0.002 }), "payers");
  assert.equal(judge(150, { "gone-60": 0.33 }), "fine", "33 % of 150 may be 26 %");
  assert.equal(judge(150, { "next-day": 0.01 }), "fine", "too few people for the next day");
  assert.equal(judge(0, {}), "early");
  const [lo, hi] = between(0.1, 200);
  assert.ok(lo > 0.06 && lo < 0.07 && hi > 0.14 && hi < 0.16);
});

test("a saved table is read in every usual form, and an unknown one is refused with a hint", async (t) => {
  assert.equal(fromTable("\uFEFFTime,Day 1 retention\n2026-12-01,3.0%\n2026-12-02,5.0%\n").values["next-day"].toFixed(3), "0.040");
  assert.equal(fromTable("Date;Average session time\n01.12.2026;7,4\n02.12.2026;6,6\n").values.minutes.toFixed(1), "7.0");
  assert.equal(fromTable('"Date","D7 retention"\n"Dec 1, 2026","1.5"\n"Dec 2, 2026","2.5"\n').values["next-week"].toFixed(3), "0.020");
  assert.equal(fromTable("Date,New users\n2026-12-01,12\n2026-12-02,\"1,030\"\n").newcomers, 1042);
  assert.equal(typeof fromTable("a,b\n1,2\n").trouble, "string");
  const project = smallProject(t);
  await withRoblox(t, project);
  delete env.ROBLOX_API_KEY;
  assert.equal((await rbx(project, "numbers")).answer.waits, "person");
  project.put("x.csv", "Day,Something\n2026-12-01,0.03\n");
  assert.match((await rbx(project, "numbers", "--file", "x.csv")).advice, /--as next-day/);
  const end = await rbx(project, "numbers", "--file", "x.csv", "--as", "next-day", "--people", "600");
  assert.equal(end.answer.weak, "next-day");
});

test("a change is written down and the next reading compares, with a warning when it may be chance", async (t) => {
  const project = smallProject(t);
  await withRoblox(t, project);
  delete env.ROBLOX_API_KEY;
  project.put("a.csv", "Time,Day 1 retention\n2026-12-01,3%\n"), project.put("b.csv", "Time,Day 1 retention\n2026-12-11,4%\n"), project.put("c.csv", "Time,Day 1 retention\n2026-12-21,11%\n");
  await rbx(project, "numbers", "--file", "a.csv", "--people", "300");
  await new Promise((done) => setTimeout(done, 5));
  await rbx(project, "numbers", "--change", "a plant that grows over night");
  await new Promise((done) => setTimeout(done, 5));
  assert.match((await rbx(project, "numbers", "--file", "b.csv", "--people", "300")).said, /Since "a plant that grows over night"[^\n]*3\.0 % -> 4\.0 %\. That can be chance/);
  assert.match(project.get("release/NUMBERS.md"), /Changed: a plant/);
  await rbx(project, "numbers", "--change", "a friend gets a gift, too");
  await new Promise((done) => setTimeout(done, 5));
  assert.doesNotMatch((await rbx(project, "numbers", "--file", "c.csv", "--people", "900")).said.split("\n").find((line) => line.startsWith("Since")), /chance/);
  assert.equal((await rbx(project, "numbers", "--diary")).answer.days.length, 5);
});
