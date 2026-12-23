// Every command, whoever wrote it: it can be explained, it speaks JSON when asked, and it never ends in a stack trace.
import assert from "node:assert/strict";
import { mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, test } from "node:test";
import { allCommands } from "../scripts/lib/core/commands.mjs";
import { walk } from "../scripts/lib/core/files.mjs";
import { nearest } from "../scripts/lib/core/words.mjs";
import { KIT, rbx, room } from "./tools-lib.mjs";

const NOTHING = (home) => ({ RBXKIT_TOOLS: "", RBXKIT_HOME: join(home, "kit"), ROBLOX_API_KEY: "" });
const all = await allCommands(), shown = [...all.values()].filter((command) => !command.hidden);

describe("commands", { concurrency: 4 }, () => {
  test("each has a name, one short line for the list, and a help that shows how it is used", () => {
    for (const [name, command] of all) {
      assert.ok(!command.broken, `${name}: ${command.broken?.stack?.split("\n").slice(0, 3).join(" ")}`);
      assert.equal(command.name, name);
      assert.equal(typeof command.run, "function", name);
      if (command.hidden) continue;
      assert.ok(command.summary.length > 10 && command.summary.length < 130, `${name}: "${command.summary}"`);
      assert.ok(command.help?.includes(`rbx ${name}`), `${name}: the help shows the command itself`);
      assert.doesNotMatch(command.summary + command.help, /[\u{1F300}-\u{1FAFF}\u2600-\u27BF]|\u001b\[/u, `${name}: no emoji, no colours`);
    }
  });

  // A question a command cannot answer here (no project, no tools, a wrong option) is one JSON line with a sentence, never a crash.
  for (const name of all.keys()) {
    test(`${name}: a wrong option outside of any project`, async (t) => {
      const home = room(t), end = await rbx(home, [name, "--no-such-option"], { vars: NOTHING(home) });
      assert.ok(end.json, end.out.slice(0, 200) + end.err.slice(0, 400));
      assert.ok(!end.json.fault, end.json.error);
      assert.notEqual(end.code, 0);
      assert.ok(end.json.error?.length > 10);
    });
  }

  test("rbx alone, --help, unknown words, a project folder that is given", async (t) => {
    const home = room(t), list = await rbx(home, []);
    assert.equal(list.code, 0);
    assert.deepEqual(list.json.commands.map((one) => one.name).sort(), shown.map((one) => one.name).sort());
    assert.equal((await rbx(home, ["make", "--help"])).json.name, "make");
    assert.match((await rbx(home, ["help", "undo"], { text: true })).out, /rbx undo 3 +three steps back/);
    const guesses = [["mkae", "make"], ["compile", "make"], ["udno", "undo"], ["install", "doctor"], ["next", "status"], ["update", "renew"]];
    await Promise.all(guesses.map(async ([typed, meant]) => assert.match((await rbx(home, [typed])).json.do, new RegExp(`Did you mean: rbx ${meant}\\?`), typed)));
    assert.match((await rbx(home, ["make"])).json.error, /not an RBXKit project/);
    mkdirSync(join(home, "x"));
    assert.match((await rbx(home, ["make", "--project", "x"])).json.error, /not an RBXKit project/);
    assert.match((await rbx(home, ["make", "--project"])).json.error, /needs a folder/);
    assert.match((await rbx(home, ["--version"], { text: true })).out, /^\d+\.\d+\.\d+/);
    assert.equal(nearest("xyzzy", ["make", "undo"]), null, "no guess where nothing is near");
  });
});

// package.json promises Node 18. A name that came later, asked for in the braces of an import, stops the whole file there.
test("no file imports a name that the first Node 18 does not have", () => {
  const later = ["crc32", "zstdCompressSync", "zstdDecompressSync", "createZstdDecompress", "statfsSync", "statfs", "globSync", "glob", "openAsBlob", "availableParallelism", "getBuiltinModule", "styleText", "parseEnv", "getCallSites", "stripTypeScriptTypes", "hash", "registerHooks", "DatabaseSync"];
  const found = [];
  for (const folder of ["scripts", "npm"]) for (const file of walk(join(KIT, folder)).filter((one) => one.endsWith(".mjs"))) {
    const text = readFileSync(join(KIT, folder, file), "utf8");
    for (const [, names, from] of text.matchAll(/^import\s*(?:\w+\s*,\s*)?\{([^}]*)\}\s*from\s*"(node:[\w/]+)"/gm)) for (const name of names.split(",").map((one) => one.trim().split(/\s+as\s+/)[0])) if (later.includes(name) || from === "node:sqlite") found.push(`${folder}/${file}: ${name}`);
  }
  assert.deepEqual(found, []);
});
