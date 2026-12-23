// rbx scripts: out of a finished place and back into a copy. The original is never touched, nothing else in the place changes.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { hash } from "../scripts/lib/core/files.mjs";
import { part, xml } from "./check-lib.mjs";
import { KIT, room } from "./tools-lib.mjs";

const here = makeContext({ folder: KIT, quiet: true }), lune = here.tools.find("lune");
// in a process of its own: what is written there cannot mix with the lines of the tests
const rbx = (folder, ...args) => new Promise((done) => {
  const child = spawn(process.execPath, [join(KIT, "scripts/rbx.mjs"), "scripts", ...args], { cwd: folder, stdio: ["ignore", "pipe", "pipe"], windowsHide: true });
  let out = "";
  for (const stream of [child.stdout, child.stderr]) stream.setEncoding("utf8").on("data", (piece) => (out += piece));
  child.on("close", (code) => done({ code, out }));
});
const SHOP = "print('shop')\nprint('tiệm')\n", SAME = "return 1\n";
const place = () => xml([
  ["Workspace", {}, [part({ Name: "Wall" }), ["Model", { Name: "Oak: a/b" }, [["Script", { Name: "Leaves?", Source: "print(1)" }], part({ Name: "Trunk" })]]]],
  ["ServerScriptService", {}, [["Script", { Name: "Shop", Source: SHOP }], ["ModuleScript", { Name: "Twin", Source: SAME }], ["ModuleScript", { Name: "Twin", Source: SAME }]]],
  ["StarterGui", {}, [["ScreenGui", { Name: "Hud" }, [["LocalScript", { Name: "Cửa hàng", Source: "print(2)" }]]]]],
]);
const setUp = (t) => { const root = room(t), file = join(root, "Quán của Bé.rbxlx"); writeFileSync(file, place()); return { root, file, name: "Quán của Bé.rbxlx", folder: join(root, "Quán của Bé-scripts"), sum: hash(readFileSync(file)) }; };

test("out and back: only the changed text differs, the original stays as it was", async (t) => {
  if (!lune) return t.skip("Lune is not here");
  const { root, file, name, folder, sum } = setUp(t);
  const listed = await rbx(root, name);
  assert.match(listed.out, /5 scripts\./);
  const out = await rbx(root, "take", name);
  assert.equal(out.code, 0, out.out);
  const list = JSON.parse(readFileSync(join(folder, "list.json"), "utf8"));
  assert.deepEqual(list.scripts.map((one) => one.file).sort(), ["ServerScriptService/Shop.server.luau", "ServerScriptService/Twin-2.luau", "ServerScriptService/Twin.luau", "StarterGui/Hud/Cua hang.client.luau", "Workspace/Oak_ a_b/Leaves_.server.luau"]);
  assert.equal(readFileSync(join(folder, "ServerScriptService/Shop.server.luau"), "utf8"), SHOP);

  // Windows line ends alone are no change; the second twin changes, the first does not
  writeFileSync(join(folder, "ServerScriptService/Shop.server.luau"), SHOP.replaceAll("\n", "\r\n"));
  const none = await rbx(root, "put", name);
  assert.equal(none.code, 1);
  assert.match(none.out, /No script was changed/);
  writeFileSync(join(folder, "ServerScriptService/Twin-2.luau"), "return 2\r\n");
  const back = await rbx(root, "put", name);
  assert.equal(back.code, 0, back.out);
  assert.match(back.out, /1 script changed: ServerScriptService\/Twin\./);
  assert.equal(hash(readFileSync(file)), sum, "the original");
  const copy = "Quán của Bé-repaired.rbxlx", again = await rbx(root, "take", copy, "--folder", "second");
  assert.equal(again.code, 0, again.out);
  const old = list.scripts, now = JSON.parse(readFileSync(join(root, "second/list.json"), "utf8")).scripts;
  assert.deepEqual(now.map(({ file: where, class: cls }) => [where, cls]), old.map(({ file: where, class: cls }) => [where, cls]));
  assert.deepEqual(now.filter((one, i) => one.sum !== old[i].sum).map((one) => one.file), ["ServerScriptService/Twin-2.luau"]);
  assert.equal(readFileSync(join(root, "second/ServerScriptService/Twin-2.luau"), "utf8"), "return 2\n");
  assert.ok(!existsSync(join(folder, "changes.json")));

  // a second copy never replaces the first
  const first = hash(readFileSync(join(root, copy))), more = await rbx(root, "put", name);
  assert.match(more.out, /repaired-2\.rbxlx/);
  assert.equal(hash(readFileSync(join(root, copy))), first);
  return undefined;
});

test("it says no before anything is lost", async (t) => {
  if (!lune) return t.skip("Lune is not here");
  const { root, file, name, folder, sum } = setUp(t), shop = join(folder, "ServerScriptService/Shop.server.luau");
  assert.match((await rbx(root, "put", name)).out, /holds no scripts that were taken out/);
  await rbx(root, "take", name);
  writeFileSync(shop, "local x = (");
  const broken = await rbx(root, "put", name);
  assert.match(broken.out, /could not read 1 changed script: ServerScriptService\/Shop\.server\.luau:1/);
  writeFileSync(shop, "print('new')\n");
  assert.match((await rbx(root, "take", name)).out, /holds changed scripts already/);
  assert.equal(readFileSync(shop, "utf8"), "print('new')\n", "the work of the person stays");
  assert.match((await rbx(root, "put", name, "--to", name)).out, /exists already\. Nothing is written over/);
  assert.match((await rbx(root, "put", name, "--to", "new.rbxm")).out, /has to end in \.rbxlx/);
  assert.equal(hash(readFileSync(file)), sum);
  // the game was changed in Studio in between
  writeFileSync(file, place().replace("Wall", "Gate"));
  assert.match((await rbx(root, "put", name)).out, /is not the file these scripts were taken from; it was changed since then/);
  mkdirSync(join(root, "Other-scripts"));
  copyFileSync(file, join(root, "Other.rbxlx"));
  assert.match((await rbx(root, "take", "Other.rbxlx")).out, /exists already and was not made by this command/);
  assert.deepEqual(readdirSync(root).filter((one) => /repaired|new/.test(one)), [], "nothing was written");
  return undefined;
});

test("words that lead on", async (t) => {
  const root = room(t);
  assert.match((await rbx(root)).out, /Which file\?/);
  assert.match((await rbx(root, "take", "gone.rbxl")).out, /There is no file gone\.rbxl/);
  writeFileSync(join(root, "notes.txt"), "x");
  assert.match((await rbx(root, "take", "notes.txt")).out, /is no place and no model/);
});
