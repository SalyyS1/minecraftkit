// Every ready screen of the kit in every style, without a fault: each style on one kind of glass, all kinds are used.
// All styles on all sizes, with pictures: rbx screens --style all
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { craft, craftTools } from "../scripts/lib/screens/craft.mjs";
import { measure } from "../scripts/lib/screens/measure.mjs";
import { calculate, kitSubject, namesOf } from "../scripts/lib/screens/numbers.mjs";
import { styleIds } from "../scripts/lib/screens/style.mjs";

const HERE = dirname(fileURLToPath(import.meta.url)), ROUND = [["phone"], ["desktop"], ["tablet"], ["phone", true], ["wide", false, [47, 0, 47, 21]], ["desktop"]];

test("no ready screen has a fault in any style", { concurrency: 2 }, async (t) => {
  const ctx = makeContext({ folder: HERE, quiet: true });
  if (!ctx.tools.find("lune")) return t.skip("Lune is not here");
  await Promise.all(styleIds(ctx.kit.root).map((id, i) => t.test(`${id}, ${ROUND[i][0]}${ROUND[i][1] ? ", long texts" : ""}${ROUND[i][2] ? ", with a notch" : ""}`, async (t) => {
    const folder = mkdtempSync(join(tmpdir(), "rbxkit-style-")), [size, long, notch] = ROUND[i];
    t.after(() => rmSync(folder, { recursive: true, force: true, maxRetries: 10 }));
    const subject = kitSubject(ctx, id, folder), names = (await namesOf(ctx, subject, folder)).names.filter((name) => !["icons", "parts", "signs", "portraits"].includes(name));
    assert.ok(names.length >= 20, `only ${names.length} screens`);
    const shots = await calculate(ctx, subject, folder, names.map((screen) => ({ screen, size, long, notch })));
    const wrong = shots.flatMap((shot) => (shot.fault ? [`${shot.screen}: ${shot.fault}`] : [...measure(shot), ...craft(shot, craftTools(ctx.kit.root))].filter((one) => one.state === "bad").map((one) => `${shot.screen}: ${one.say} (${one.path})`)));
    assert.deepEqual(wrong, []);
  })));
});
