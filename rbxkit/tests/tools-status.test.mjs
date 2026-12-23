// rbx status: the day of the plan, what is proven and whether it still counts, and always exactly one next step.
import assert from "node:assert/strict";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { describe, test } from "node:test";
import { readPlan, readProgress, stepOf } from "../scripts/lib/core/plan.mjs";
import { provenFor, readReport, writeReport } from "../scripts/lib/core/report.mjs";
import { KIT, missing, rbx, smallProject } from "./tools-lib.mjs";

const skip = missing("lune", "rojo"), plan = readPlan(KIT);

describe("status", { concurrency: 3 }, () => {
  test("the plan has no holes, and every step says what must be shown and what the person does", () => {
    let next = plan.days[0].day;
    for (const step of plan.days) {
      assert.equal(step.day, next, `day ${step.day}`);
      next = (step.to ?? step.day) + 1;
      for (const field of ["title", "assistant", "person", "gate"]) assert.ok(step[field]?.length > 5, `day ${step.day}: ${field}`);
    }
    assert.equal(plan.questions.length, 10);
    assert.equal(stepOf(plan, 0).step.day, 0);
    assert.equal(stepOf(plan, 999).step, plan.days.at(-1));
    for (const step of plan.days) assert.equal(stepOf(plan, step.to ?? step.day).step, step);
    assert.ok(stepOf(plan, 2, "small").together.length > 1, "a small game does several days at once");
  });

  test("PROGRESS.md is read the way people write", (t) => {
    const root = smallProject(t, { "PROGRESS.md": "# Progress\n\n**Day: 4**\nSize: Small\n\n## Shown\n- day 2: Lan liked it (2026-12-24)\n- [x] Day 3 to 4: fine\nWhat was shown, for example: day 9\n\n## Open\n- [ ] coins make no sound\n- [x] done already\n- (nothing)\n" });
    const read = readProgress(root);
    assert.deepEqual({ ...read, shown: [...read.shown], stations: [...read.stations] }, { there: true, day: 4, size: "small", shown: [2, 3, 4], stations: [], open: ["coins make no sound"] });
    assert.equal(readProgress(join(root, "src")).there, false);
  });

  test("a proof counts only for the files it was made with", async (t) => {
    const root = smallProject(t, { "PROGRESS.md": "Day: 0\n" });
    await writeReport(root, "check", { ok: true, rows: [] });
    assert.equal(provenFor(root, "check"), true);
    writeFileSync(join(root, "PROGRESS.md"), "Day: 1\n");
    assert.equal(provenFor(root, "check"), true, "notes do not change the game");
    writeFileSync(join(root, "src/ReplicatedStorage/Shared/Sizes.luau"), "--!strict\nreturn { house = 21 }\n");
    assert.equal(provenFor(root, "check"), false);
    await Promise.all(["look", "play", "walk"].map((name) => writeReport(root, name, { ok: true, rows: [] })));
    assert.deepEqual(Object.keys(readReport(root)).sort(), ["check", "look", "play", "walk"], "four at the same time lose nothing");
  });

  test("a bad row is never called \"nothing wrong\", whatever the command thought of itself", { skip }, async (t) => {
    const root = smallProject(t), bad = { name: "open-edge", state: "bad", say: "The world ends in view.", do: "Hills." }, eyes = { name: "landmark", state: "look", say: "The landmark is small." };
    assert.equal((await rbx(root, ["make"])).code, 0);
    await writeReport(root, "check", { ok: true, rows: [] });
    for (const name of ["look", "play", "check"]) {
      await writeReport(root, name, { ok: true, rows: [bad, eyes] });
      assert.equal(provenFor(root, name), false, `${name} with a bad row is no proof`);
      const { out } = await rbx(root, ["status"], { text: true }), word = { look: "looked at", play: "played", check: "checked" }[name];
      assert.match(out, new RegExp(`${word} +[^\\n]*, 1 fault`), out);
      assert.doesNotMatch(out.split("\n").find((line) => line.includes(`  ${word} `)), /nothing wrong/);
      await writeReport(root, name, { ok: true, rows: [eyes, eyes] });
      assert.match((await rbx(root, ["status"], { text: true })).out, new RegExp(`${word} +[^\\n]*, nothing to repair, 2 things to look at`));
    }
    // a report from an older kit, written before this was looked at
    const path = join(root, "out", "report.json"), old = JSON.parse(readFileSync(path, "utf8"));
    old.look = { ...old.look, ok: true, rows: [bad] };
    writeFileSync(path, JSON.stringify(old));
    assert.match((await rbx(root, ["status"], { text: true })).out, /looked at +[^\n]*, 1 fault/);
  });

  test("one next step at every point of the way", { skip }, async (t) => {
    const root = smallProject(t), next = async () => { const end = await rbx(root, ["status"]); assert.equal(end.code, 0, end.err); assert.equal(typeof end.json.next.do, "string"); return end.json; };
    assert.equal((await next()).next.do, "rbx make");
    assert.equal((await rbx(root, ["make"])).code, 0);
    assert.equal((await next()).next.do, "rbx check");

    const proven = (name, value = { ok: true, rows: [] }) => writeReport(root, name, value);
    await proven("check", { ok: false, rows: [{ name: "types", state: "bad", say: "This is wrong.", file: "src/a.luau", line: 3, do: "Repair it." }] });
    assert.match((await next()).next.do, /^repair src\/a\.luau:3 {2}This is wrong\./);
    await proven("check"); await proven("play"); await proven("look");
    assert.match((await next()).next.do, /GAME\.md/);
    writeFileSync(join(root, "GAME.md"), "# Game\n**The one thing:** (open)\n");
    assert.match((await next()).next.do, /open questions of GAME\.md/);
    writeFileSync(join(root, "GAME.md"), "# Game\nAll decided.\n");
    const asks = await next();
    assert.equal(asks.next.who, "person");
    assert.match(asks.next.why, /must be shown/);

    // after a change nothing is proven any more, and it says which file it was
    writeFileSync(join(root, "src/ReplicatedStorage/Shared/Sizes.luau"), "--!strict\nreturn { house = 30 }\n");
    const old = await next();
    assert.equal(old.next.do, "rbx make");
    assert.match(old.proofs.find((proof) => proof.name === "check").say, /Not checked since: src\/ReplicatedStorage\/Shared\/Sizes\.luau changed/);

    writeFileSync(join(root, "PROGRESS.md"), "Day: 0\n\n## Shown\n- day 0: seen\n");
    await rbx(root, ["make"]); await proven("check"); await proven("play"); await proven("look");
    assert.match((await next()).next.do, /^go on to day 1/);
    assert.equal((await rbx(root, ["status", "--plan"])).json.days.length, plan.days.length);
  });

  test("a broken report does not break anything", { skip }, async (t) => {
    const root = smallProject(t);
    mkdirSync(join(root, "out"));
    writeFileSync(join(root, "out", "report.json"), "{ broken");
    assert.equal((await rbx(root, ["status"])).code, 0);
    assert.equal((await rbx(root, ["make"])).code, 0);
    JSON.parse(readFileSync(join(root, "out", "report.json"), "utf8"));
  });
});
