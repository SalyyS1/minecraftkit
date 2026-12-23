// The history of a project: nothing is lost, deleted files come back, and going back can be taken back.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { openHistory } from "../scripts/lib/core/history.mjs";
import { room } from "./tools-lib.mjs";

function project(t) {
  const root = room(t);
  const put = (file, data) => { mkdirSync(dirname(join(root, file)), { recursive: true }); writeFileSync(join(root, file), data); };
  return { root, put, get: (file) => (existsSync(join(root, file)) ? readFileSync(join(root, file), "utf8") : null), drop: (file) => rmSync(join(root, file)) };
}

test("a deleted and a changed file come back, a new one goes, pictures and made files stay", (t) => {
  const { root, put, get, drop } = project(t);
  put("GAME.md", "one"); put("src/A.luau", "return 1"); put("world/Đèn lồng.luau", "return 2"); put("gen/x.luau", "made"); put("icon.png", "picture");
  assert.equal(openHistory(root).keep("make").id, 1);
  assert.equal(openHistory(root).keep("make"), null);
  put("GAME.md", "two"); drop("world/Đèn lồng.luau"); put("src/new/B.luau", "return 3"); put("icon.png", "new picture"); put("gen/x.luau", "made again");
  const history = openHistory(root);
  assert.deepEqual(history.keep("make").changes, [{ file: "GAME.md", how: "changed" }, { file: "src/new/B.luau", how: "new" }, { file: "world/Đèn lồng.luau", how: "gone" }]);
  const back = openHistory(root).goTo(1);
  assert.deepEqual([back.written.sort(), back.removed], [["GAME.md", "world/Đèn lồng.luau"], ["src/new/B.luau"]]);
  assert.deepEqual([get("GAME.md"), get("world/Đèn lồng.luau"), get("src/new/B.luau"), get("icon.png"), get("gen/x.luau")], ["one", "return 2", null, "new picture", "made again"]);
  assert.equal(existsSync(join(root, "src/new")), false);
  openHistory(root).goTo(2);
  assert.deepEqual([get("GAME.md"), get("world/Đèn lồng.luau"), get("src/new/B.luau")], ["two", null, "return 3"]);
});

test("changes nobody has made yet are kept before going back", (t) => {
  const { root, put, get } = project(t);
  put("a.md", "1"); openHistory(root).keep("make");
  put("a.md", "2"); openHistory(root).keep("make");
  put("a.md", "3, never made");
  const history = openHistory(root);
  history.keep("undo");
  assert.deepEqual(history.line().map((state) => state.id), [3, 2, 1]);
  history.goTo(history.line()[2].id);
  assert.equal(get("a.md"), "1");
  put("a.md", "4"); openHistory(root).keep("make");
  assert.deepEqual(openHistory(root).line().map((state) => state.id), [4, 1]); // the way taken back is no longer on the line ...
  openHistory(root).goTo(3);
  assert.equal(get("a.md"), "3, never made"); // ... but still there
});

test("the store stays small: equal contents once, old states go first, the newest always stays", (t) => {
  const { root, put, get } = project(t), limits = { bytes: 60_000, states: 20 };
  const noise = (n) => Array.from({ length: 200 }, (_, i) => Math.sin(n * 1000 + i).toString(36)).join("\n");
  put("same.md", noise(0));
  for (let n = 1; n <= 60; n++) { put("a.md", noise(n)); openHistory(root, limits).keep("make"); }
  const history = openHistory(root, limits);
  assert.ok(history.bytes <= limits.bytes, `${history.bytes} bytes`);
  assert.ok(history.states().length <= 20 && history.states().length > 5, `${history.states().length} states`);
  const line = history.line();
  assert.equal(line[0].id, 60);
  history.goTo(line.at(-1).id);
  assert.equal(get("a.md"), noise(line.at(-1).id));
  assert.equal(get("same.md"), noise(0));
});

test("a damaged store changes nothing in the project", (t) => {
  const { root, put, get } = project(t);
  put("a.md", "1"); openHistory(root).keep("make"); put("a.md", "2"); openHistory(root).keep("make");
  rmSync(join(root, ".rbxkit/history/files"), { recursive: true });
  const back = openHistory(root).goTo(1);
  assert.deepEqual([back.lost, back.written], [["a.md"], []]);
  assert.equal(get("a.md"), "2");
});
