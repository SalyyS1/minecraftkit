// Every rule of rbx check finds its planted mistake, at the right line, and says nothing about the clean twin.
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { RULES } from "../scripts/lib/check/rules.mjs";
import { readPlace } from "../scripts/lib/check/place/read.mjs";
import { placeRules } from "../scripts/lib/check/place/rules.mjs";
import { sceneOf } from "../scripts/lib/check/place/scene.mjs";
import { KIT, api, check, placeText, short } from "./check-lib.mjs";
import { BY_PROGRAMS, PLANTED } from "./check-planted.mjs";

test("every rule has a planted mistake and a clean twin", () => {
  assert.deepEqual(Object.keys(RULES).filter((id) => !PLANTED[id] && !BY_PROGRAMS.includes(id)), []);
  assert.deepEqual(Object.keys(PLANTED).filter((id) => !RULES[id]), []);
});

test("the small clean game gives no finding at all", async (t) => {
  assert.deepEqual(short(await check(t)), []);
});

for (const [id, one] of Object.entries(PLANTED)) {
  if (one.direct) continue;
  test(`${id}: found where it stands, silent about the twin`, async (t) => {
    const rows = await check(t, one.bad), mine = rows.filter((row) => row.rule === id);
    assert.ok(mine.length, `not found; the check said: ${short(rows).join("; ") || "nothing"}`);
    if (one.at) assert.ok(mine.some((row) => row.line === one.at), `found in line ${mine.map((row) => row.line)}, planted in line ${one.at}`);
    if (one.says) assert.match(mine.map((row) => `${row.say} ${row.do}`).join(" "), one.says);
    for (const row of mine) {
      assert.match(row.say, /^(["'A-Z\d]|[\w./-]+[.(]|loadstring |getfenv ).*[.!?]$/s, `no whole sentence: ${row.say}`);
      assert.ok(row.why?.endsWith(".") && row.do?.endsWith("."), "why and do are whole sentences");
      assert.doesNotMatch(`${row.say} ${row.do}`, /undefined|null|NaN|\[object/);
    }
    assert.deepEqual(short(rows.filter((row) => row.rule !== id && !(one.also ?? []).includes(row.rule))), [], "one mistake, one message");
    const quiet = await check(t, one.good);
    assert.deepEqual(short(quiet.filter((row) => !(one.still ?? []).includes(row.rule))), [], "the clean twin is clean");
  });
}

test("too-large: a place above the limit of Roblox", () => {
  const limits = JSON.parse(readFileSync(join(KIT, "data", "limits.json"), "utf8")), place = readPlace(Buffer.from(placeText())), scene = sceneOf(place, api);
  const found = (megabytes) => placeRules({ place: Object.assign(place, { bytes: megabytes * 1048576 }), scene, api, limits }).findings.map((one) => one.rule);
  assert.deepEqual([found(99), found(101)], [[], ["too-large"]]);
});

test("references/checks.md explains every rule, and no other", (t) => {
  const file = join(KIT, "references", "checks.md");
  if (!existsSync(file)) return t.skip("the guide is not written yet");
  const told = [...readFileSync(file, "utf8").matchAll(/^\| `([\w-]+)` \|/gm)].map((m) => m[1]);
  assert.deepEqual(told.filter((id, i) => told.indexOf(id) !== i), [], "told twice");
  assert.deepEqual(Object.keys(RULES).filter((id) => !told.includes(id)), [], "missing in the guide");
  assert.deepEqual(told.filter((id) => !RULES[id]), [], "in the guide, but no rule");
});
