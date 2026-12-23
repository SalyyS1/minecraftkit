// check-kit finds planted faults, and says nothing about the same files when they are right.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { packageFiles } from "../npm/lib/contents.mjs";
import { checkKit, prepare } from "../scripts/check-kit.mjs";
import { KIT } from "./package-lib.mjs";

const read = (path) => readFileSync(join(KIT, path), "utf8");
const json = (path, change) => { const value = JSON.parse(read(path)); change(value); return JSON.stringify(value); };
const prepared = await prepare(KIT);
const HEAD = "---\nname: rbxkit\ndescription: Makes Roblox games.\n---\n";
const part = (line, code = "return {}") => `--!strict\n${line}\n${code}\n`;
const GOOD = "-- @part planted | a part that only exists in this test | needs nothing";
const LUAU = "core/ReplicatedStorage/Kit/Planted.luau", GUIDE = "references/planted.md";

// rule, what is planted, what has to be said. Every one of them alone, with only its own rule.
const FAULTS = [
  ["versions", { "package.json": json("package.json", (one) => (one.version = "9.9.9")) }, /version is 9\.9\.9, kit\.json says/],
  ["versions", { "server.json": json("server.json", (one) => (one.packages[0].version = "0.1.0")) }, /package rbxkit is 0\.1\.0/],
  ["versions", { "server.json": json("server.json", (one) => (one.name = "io.github.someone/rbxkit")) }, /registry refuses/],
  ["versions", { "server.json": json("server.json", (one) => (one.description = "x".repeat(101))) }, /the registry takes 100/],
  ["versions", { "package.json": json("package.json", (one) => (one.scripts.postinstall = "node x.mjs")) }, /may not run anything/],
  ["contents", { "styles/neon/world.json": null }, /missing in the package/],
  ["contents", { "tests/planted.test.mjs": "x" }, /does not belong into the package/],
  ["contents", { "data/.env": "KEY=1" }, /does not belong into the package/],
  ["contents", { "template/.gitignore": "/out/" }, /npm leaves files called/],
  ["contents", { "data/planted.json": "{ broken" }, /not valid JSON/],
  ["contents", { "data/planted.md": "a\r\nb\r\n" }, /Line ends of Windows/],
  ["skills", { "SKILL.md": HEAD.replace("name: rbxkit", "name: rbx") }, /the folder is called "rbxkit"/],
  ["skills", { "SKILL.md": HEAD.replace("Makes Roblox games.", "x".repeat(1000)) }, /Under 1,000 are allowed/],
  ["skills", { "SKILL.md": "# RBXKit\n" }, /has to begin with ---/],
  ["skills", { "skills/planted/SKILL.md": HEAD.replace("rbxkit", "planted") }, /has to begin with "rbx-"/],
  ["skills", { "commands/planted.md": "# no head\n" }, /description is missing/],
  ["links", { [GUIDE]: "See [the other guide](nowhere.md).\n" }, /"nowhere\.md" leads nowhere/],
  ["links", { [GUIDE]: "Read `references/nowhere.md` first.\n" }, /"references\/nowhere\.md" leads nowhere/],
  ["links", { [GUIDE]: "See [the skill](../skills/rbx-planted/SKILL.md).\n", "skills/rbx-planted/SKILL.md": HEAD.replace("rbxkit", "rbx-planted") }, /only in the repository/],
  ["links", { "skills/rbx-planted/SKILL.md": `${HEAD.replace("rbxkit", "rbx-planted")}Read \`KIT/references/nowhere.md\`.\n` }, /"KIT\/references\/nowhere\.md" leads nowhere/],
  ["commands", { [GUIDE]: "Then run `rbx compile`.\n" }, /no command "rbx compile"/],
  ["commands", { [GUIDE]: "Then run `rbx check --quickly`.\n" }, /rbx check has no option --quickly/],
  ["commands", { [GUIDE]: "The person may type /rbx:planted.\n" }, /no command \/rbx:planted/],
  ["parts", { [LUAU]: part("-- @part planted: a part without lines") }, /has to look like/],
  ["parts", { [LUAU]: part("-- @part net | the same name as another part has | needs nothing") }, /name net is taken already/],
  ["parts", { [LUAU]: `--!strict\n-- something else\n${GOOD}\nreturn {}\n` }, /has to be line 2/],
  ["parts", { [LUAU]: part("-- @part planted | a part that needs something unknown | needs unicorn") }, /needs "unicorn"/, "look"],
  ["leaks", { [GUIDE]: `The key is ghp_${"a1B2".repeat(9)}.\n` }, /a key of GitHub/],
  ["leaks", { [GUIDE]: "-----BEGIN PRIVATE KEY-----\n" }, /a private key/],
  ["leaks", { [LUAU]: part(GOOD, 'local path = "/root/work/x"\nreturn path') }, /machine of somebody/],
  ["leaks", { [GUIDE]: `Welcome to Roblox${""}Kit.\n` }, /is not our name/],
  ["games", { [LUAU]: part(GOOD, 'return "rbxassetid://123456789012"') }, /asset number 123456789012 is not listed/],
  ["games", { [LUAU]: part(GOOD, "return require(1234567)") }, /loaded by its number/],
  ["games", { [LUAU]: part(GOOD, 'return "Read more on https://example.com"') }, /Roblox forbids addresses/],
  ["games", { [LUAU]: part(GOOD, 'return loadstring("x")') }, /is forbidden in the kit/],
  ["games", { "data/roblox-logo.png": "png" }, /logo of somebody else/],
  ["credits", { "core/ReplicatedStorage/Kit/Libraries/Trove.luau": `${read("core/ReplicatedStorage/Kit/Libraries/Trove.luau")}\n` }, /foreign file was changed/],
  ["credits", { "core/ReplicatedStorage/Kit/Libraries/Planted.luau": "return {}" }, /without a line in CREDITS/],
  ["credits", { "CREDITS.md": `${read("CREDITS.md")}\n| \`data/tools.json\` | x | somebody, GPL-3.0 | y | z |\n` }, /not one of those the kit allows/],
  ["lessons", { "scripts/lib/planted.mjs": 'spawn("powershell.exe", []);' }, /starts PowerShell/],
  ["lessons", { "scripts/lib/planted.mjs": 'fetch("https://api.github.com/repos/x");' }, /60 questions an hour/],
  ["lessons", { "data/tools.json": json("data/tools.json", (one) => (one.tools.rojo.files["win-x64"].url = "https://github.com/rojo-rbx/rojo/releases/latest/download/rojo.zip")) }, /not a fixed one/],
  ["tone", { [GUIDE]: "Well done \u{1F389}\n" }, /An emoji/],
];

test("every planted fault is found, by its own rule and at its own file", async (t) => {
  await Promise.all(FAULTS.map(async ([rule, change, say, state = "bad"]) => {
    const { rows } = await checkKit(KIT, { only: [rule], change, prepared }), about = new Set(Object.keys(change));
    assert.ok(rows.some((row) => say.test(row.say) && row.state === state), `${rule}: ${say} was not said. ${JSON.stringify(rows.filter((row) => about.has(row.file)))}`);
  }));
  t.diagnostic(`${FAULTS.length} faults`);
});

test("the same files without the fault are fine", async () => {
  const change = { [LUAU]: part(GOOD, '-- see https://example.com\nreturn "rbxasset://textures/x.png"'), [GUIDE]: "Read `references/planted.md` and [this](planted.md), then `rbx check --fast`, `rbx make`, npx rbxkit update.\n", "skills/rbx-planted/SKILL.md": `${HEAD.replace("rbxkit", "rbx-planted")}KIT = ../rbxkit. Read \`KIT/references/planted.md\` or [it](../rbxkit/references/planted.md).\n` };
  const { rows } = await checkKit(KIT, { change, prepared });
  assert.deepEqual(rows.filter((row) => row.file in change), []);
  assert.deepEqual((await checkKit(KIT, { prepared, only: ["versions"], tag: `rbxkit-v${JSON.parse(read("kit.json")).version}` })).rows, []);
  assert.match((await checkKit(KIT, { prepared, only: ["versions"], tag: "rbxkit-v0.0.1" })).rows[0].say, /The release is called rbxkit-v0\.0\.1/);
});

test("rules that do not depend on parts that are still being written hold today", async () => {
  const { rows } = await checkKit(KIT, { prepared, only: ["versions", "credits", "lessons"] });
  assert.deepEqual(rows.filter((row) => row.state === "bad"), []);
});

test("the list of the package leaves out what is only for the makers", () => {
  const files = packageFiles();
  for (const path of ["kit.json", "npm/bin/rbxkit.mjs", "scripts/rbx.mjs", "scripts/commands/mcp.mjs", "template/gitignore", "LICENSE", "README.vi.md"]) assert.ok(files.includes(path), path);
  assert.ok(files.includes("tests/luau/lab/init.luau"), "rbx play needs the stand-ins where the engine is missing");
  assert.deepEqual(files.filter((path) => /^(tests(?!\/luau\/lab\/)|site|showcase|npm\/(work|check))\/|^(scripts\/check-kit\.mjs|server\.json)$/.test(path)), []);
  // npm/work/pack.mjs compares this list with the one npm makes. It runs in the workflows, because npm is slow.
});
