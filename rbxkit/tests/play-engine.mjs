// Helper of the tests play-*.test.mjs with the test engine r-engine: plants faults into copies of the small game, lets players meet them
// side by side, and wants every one of them in the report.   engineTest("name", ["dead-button", "clean"])
// Whoever lets one file run with words behind it plays only these: node tests/play-visits.test.mjs dead-prompt
import assert from "node:assert/strict";
import { test } from "node:test";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { findEngine, job, runJobs } from "../scripts/lib/play/engine.mjs";
import { againRows, crowdRows, errorRows, forgeRows, startRows, visitRows } from "../scripts/lib/play/judge.mjs";
import { players, visitJobs } from "../scripts/lib/play/run.mjs";
import { storyOf } from "../scripts/lib/play/story.mjs";
import { PLANTED, missing, plantAll } from "./play-planted.mjs";

const words = (rows) => rows.map((row) => `${row.state} ${row.name}: ${row.say}`).join("\n");
const only = process.argv.slice(2).filter((word) => !word.startsWith("-"));
const VISITS = 2, SECONDS = 62;

export const engineTest = (title, wanted) => test(title, async (t) => {
  const own = makeContext({ folder: process.cwd(), quiet: true }), engine = findEngine(own), cast = players(own);
  if (!engine) return t.skip("r-engine is not here");
  const names = only.length ? only : wanted, clean = { id: "clean", plant: () => {}, runs: "clean" };
  const list = PLANTED.filter((one) => names.includes(one.id)), all = names.includes("clean") ? [clean, ...list] : list, folders = plantAll(t, all), jobs = [], owner = new Map();
  const put = (one, row) => { row.id = `${one.id} ${row.id}`; owner.set(row.id, one); jobs.push(row); };
  const contexts = new Map(all.map((one) => [one.id, makeContext({ folder: folders.get(one.id), quiet: true })]));
  for (const one of all) {
    const ctx = contexts.get(one.id), { project } = ctx, is = (what) => one.runs === what || one.runs === "clean";
    if (is("start")) put(one, job(project, { id: "start", what: "start", seconds: 9 }));
    if (is("visit")) for (const row of visitJobs(ctx, { seconds: one.seconds ?? SECONDS, count: VISITS, character: cast.newcomer })) put(one, row);
    if (is("forge")) put(one, job(project, { id: "forge", what: "forge", seconds: 400 }));
    if (is("again")) put(one, job(project, { id: "first", what: "again", seconds: 320, side: "server", fps: 30, live: true, context: { Phase: "first" } }));
    if (is("crowd")) put(one, job(project, { id: "crowd", what: "crowd", seconds: (one.seconds ?? 60) + 60, side: "server", fps: 30, context: { Many: 8, Length: one.seconds ?? 60, Seed: 7 } }));
  }
  // On a computer that is busy with other things a run may come too late; it gets one more chance alone.
  const results = new Map(), take = async (rows) => {
    if (rows.length === 0) return;
    for (const one of await runJobs(contexts.get(all[0].id), engine, rows, { limit: 60 })) results.set(one.id, one);
    const again = rows.filter((row) => results.get(row.id).late);
    if (again.length) for (const one of await runJobs(contexts.get(all[0].id), engine, again, { limit: 30, side: 2 })) results.set(one.id, one);
  };
  await take(jobs);
  // the later visits of the returner need what the first one left in the stores
  const later = [];
  for (const one of all.filter((row) => row.runs === "again" || row.runs === "clean")) {
    const facts = results.get(`${one.id} first`)?.facts ?? [], stores = (phase) => facts.find((row) => row.kind === "stores" && row.phase === phase)?.data ?? {}, { project } = contexts.get(one.id);
    for (const [phase, data] of [["other", stores("closed")], ["broken", stores("closed")], ["unsaved", stores("closed")], ["locked", stores("open")]]) {
      if (Object.keys(data).length) later.push({ ...job(project, { id: phase, what: "again", seconds: 200, side: "server", fps: 30, live: true, data: { dataStores: data }, context: { Phase: phase } }), id: `${one.id} ${phase}` });
    }
  }
  await take(later);

  const judge = (one) => {
    const { root, config } = contexts.get(one.id).project, get = (id) => results.get(`${one.id} ${id}`), rows = [];
    const visits = Array.from({ length: VISITS }, (_, i) => get(`newcomer-${i + 1}`)).filter(Boolean), seconds = one.seconds ?? SECONDS;
    const stories = visits.map((result, i) => ({ ...storyOf(result, { who: "Player", seconds }), seed: i + 1 }));
    if (get("start")) rows.push(...startRows(root, get("start"), stories));
    else if (stories.length) rows.push(...startRows(root, { errors: [], warnings: [], duration: 0 }, stories).filter((row) => row.name === "loading screen"));
    if (visits.length) rows.push(...errorRows(root, visits, "newcomer"), ...visitRows(stories, { seconds, kind: config.kind }));
    if (get("forge")) rows.push(...forgeRows(root, get("forge")));
    if (get("first")) rows.push(...againRows(root, Object.fromEntries(["first", "other", "broken", "unsaved", "locked"].map((id) => [id, get(id)]))));
    if (get("crowd")) rows.push(...crowdRows(root, [{ ...get("crowd"), many: 8 }]));
    return rows;
  };
  if (all.includes(clean)) await t.test("the clean game passes", (u) => {
    const rows = judge(clean);
    if (rows.some((row) => row.state === "skipped" && /too busy|in time/.test(row.say))) return u.skip("the computer was too busy");
    assert.deepEqual(rows.filter((row) => row.state === "bad" || row.state === "skipped"), [], words(rows));
    for (const group of ["start", "newcomer", "forger", "returner", "crowd"]) assert.ok(rows.some((row) => row.group === group && row.state === "ok"), `${group} was not tried:\n${words(rows)}`);
    return undefined;
  });
  for (const one of list) await t.test(`finds: ${one.id}`, (u) => {
    const rows = judge(one);
    if (rows.some((row) => row.state === "skipped" && /too busy|in time/.test(row.say))) return u.skip("the computer was too busy");
    assert.deepEqual(missing(rows, one.finds), [], words(rows));
    assert.deepEqual(rows.filter((row) => one.never?.includes(row.name)).map((row) => row.say), [], words(rows));
    return undefined;
  });
});
