// A person called Nguyễn An: programs that lose such letters get ways without them (scripts/lib/core/paths.mjs), and the check finds
// the same as in a folder with a plain name. The Windows way is tried on every system; with the real programs where they are.
import assert from "node:assert/strict";
import { cpSync, existsSync, mkdirSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, isAbsolute, join, resolve } from "node:path";
import { test } from "node:test";
import { loadApi } from "../scripts/lib/check/api.mjs";
import { names, types } from "../scripts/lib/check/programs.mjs";
import { makeContext, run } from "../scripts/lib/core/context.mjs";
import { ascii, inside, plainFolder, plainWay, realPath } from "../scripts/lib/core/paths.mjs";
import { KIT, missing, room } from "./tools-lib.mjs";

const { tools } = makeContext({ folder: KIT, quiet: true });
const put = (root, files) => { for (const [file, text] of Object.entries(files)) { mkdirSync(dirname(join(root, file)), { recursive: true }); writeFileSync(join(root, file), text); } return root; };
// A home folder with the kit in it, as far as the checks read it, and a game beside it or somewhere else.
function home(t) {
  const base = room(t, "Nguyễn Thị Ánh"), kit = join(base, ".claude", "skills", "rbxkit");
  cpSync(join(KIT, "data", "api"), join(kit, "data", "api"), { recursive: true });
  const files = { "src/ServerScriptService/Main.server.luau": '--!strict\nlocal part = Instance.new("Part")\npart.Colour = Color3.new(1, 0, 0)\nreturn part\n', "src/ServerScriptService/Cá chép.luau": '--!strict\nlocal text: string = 5\nreturn text\n' };
  return { base, kit, api: loadApi({ kitRoot: kit }), near: put(join(base, "Documents", "game"), files), away: put(join(room(t, "Ổ khác"), "game"), files) };
}

test("what lies inside of what", (t) => {
  const base = room(t);
  assert.ok(inside(base, base) && inside(join(base, "a", "b"), base) && inside(join(base, "..a"), base));
  assert.ok(!inside(dirname(base), base) && !inside(`${base}-2`, base));
  if (process.platform === "win32") assert.ok(!inside("D:\\games\\one", "C:\\kit") && inside("c:\\KIT\\games", "C:\\kit"), "another drive is outside, and letters may be large or small");
  assert.equal(realPath(join(base, "not", "there")), join(realPath(base), "not", "there"));
  assert.ok(ascii(plainFolder(base)) && existsSync(plainFolder(base)));
});

test("a way without the letters of a name: from here on, or to a copy", (t) => {
  const { kit, near, away } = home(t), rules = join(kit, "data", "api", "lints"), way = (from) => plainWay(rules, { from, shelf: join(from, "out", "check", "lints"), windows: true });
  assert.equal(plainWay(rules, { from: near, shelf: "", windows: false }), rules);
  assert.ok(ascii(way(near)) && !isAbsolute(way(near)));
  assert.equal(resolve(near, way(near)), rules);
  assert.ok(!existsSync(join(near, "out")), "nothing is copied when it is not needed");
  mkdirSync(join(away, "out", "check", "lints", "of-an-older-kit"), { recursive: true });
  const copy = way(away);
  assert.ok(ascii(copy) && !isAbsolute(copy));
  assert.deepEqual(readdirSync(resolve(away, copy)).sort(), readdirSync(rules).sort());
  assert.equal(way(away), copy);
  assert.equal(readdirSync(join(away, "out", "check", "lints")).length, 1, "only the newest copy stays");
});

test("lute finds the wrong name in such folders", { skip: missing("lute") }, async (t) => {
  const { kit, api, near, away } = home(t), units = (root) => ["Main.server.luau", "Cá chép.luau"].map((name) => ({ file: `src/ServerScriptService/${name}`, root }));
  for (const root of [near, away]) {
    const { findings, skipped } = await names({ root, folders: ["src"], run, lute: tools.find("lute"), kitRoot: kit, home: join(root, "home"), api, units: units(root), windows: true });
    assert.equal(skipped, undefined);
    assert.deepEqual(findings.map((one) => [one.rule, one.file, one.line]), [["engine-name", "src/ServerScriptService/Main.server.luau", 3]]);
  }
});

test("luau-lsp reads files, types and source map in such folders", { skip: missing("luau-lsp") }, async (t) => {
  const { kit, api, near } = home(t), map = join(near, "gen", "sourcemap.json");
  put(near, { "gen/sourcemap.json": JSON.stringify({ name: "Game", className: "DataModel", children: [{ name: "ServerScriptService", className: "ServerScriptService", children: [{ name: "Main", className: "Script", filePaths: ["src/ServerScriptService/Main.server.luau"] }, { name: "Cá chép", className: "ModuleScript", filePaths: ["src/ServerScriptService/Cá chép.luau"] }] }] }) });
  const { findings, skipped } = await types({ root: near, folders: ["src"], run, program: tools.find("luau-lsp"), kitRoot: kit, map, api, units: [] });
  assert.equal(skipped, undefined);
  assert.deepEqual(findings.map((one) => [one.file, one.line]).sort(), [["src/ServerScriptService/Cá chép.luau", 2], ["src/ServerScriptService/Main.server.luau", 3]]);
});
