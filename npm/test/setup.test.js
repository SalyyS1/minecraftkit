import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { parseCliArguments } from "../lib/arguments.js";
import { runCli } from "../lib/cli.js";
import { isOlder, pythonInstall, runSetup, setupLanguage } from "../lib/setup.js";

/** A computer in a temporary folder. python/java say what is there; calls records what was started. */
async function computer({ apps = [".claude"], python = true, ready = true, options = {}, prepare = () => {}, ...rest }) {
  const home = mkdtempSync(join(tmpdir(), "mckit-setup-"));
  const seen = { calls: [], lines: [], errors: [], questions: [], installs: [] };
  try {
    for (const app of apps) mkdirSync(join(home, app));
    prepare(home);
    const spawn = (command, args) => {
      seen.calls.push([command].concat(args).join(" "));
      if (args[0] === "--version") return python ? { status: 0, stdout: "Python 3.12.1" } : { status: 1 };
      if (args.includes("--report")) return { status: 0, stdout: JSON.stringify({ packages_missing: ready ? [] : ["numpy"], java: ready ? 21 : null, ready_to_try: ready }) };
      if (args[0] === "-version") return { status: 0, stderr: ready ? "javac 21.0.2" : "" };
      return { status: ready || args.includes("prepare") ? 0 : 1 };
    };
    const runInstaller = (request) => {
      seen.installs.push(request.target);
      const root = join(home, request.target === "codex" ? ".agents" : ".claude", "skills", "minecraftkit");
      mkdirSync(join(root, "scripts"), { recursive: true });
      writeFileSync(join(root, "scripts", "mckit.py"), "");
      writeFileSync(join(root, "manifest.json"), JSON.stringify({ version: "1.0.0" }));
      return { code: 0 };
    };
    seen.run = () => runSetup(options, Object.assign({
      home, env: { PATH: "" }, platform: "linux", spawn, runInstaller, language: "en", version: "1.0.0", interactive: true,
      output: (line) => seen.lines.push(line), error: (line) => seen.errors.push(line),
      ask: async (question) => { seen.questions.push(question); return ""; }
    }, rest));
    seen.code = await seen.run();
    seen.again = seen.code === 0 && seen.installs.length ? await seen.run() : null;
    return seen;
  } finally { rmSync(home, { recursive: true, force: true }); }
}

test("no arguments mean setup; the old words keep their meaning", () => {
  assert.equal(parseCliArguments([]).command, "setup");
  assert.equal(parseCliArguments(["--yes"]).command, "setup");
  assert.equal(parseCliArguments(["--help"]).command, "help");
  assert.equal(parseCliArguments(["install", "claude"]).command, "install");
  let called;
  runCli([], { runSetupCommand: (options) => { called = options.command; return 0; } });
  assert.equal(called, "setup");
});

test("one question, default yes, then one sentence to paste; a second run changes nothing", async () => {
  const pc = await computer({ ready: false });
  assert.equal(pc.code, 0);
  assert.deepEqual(pc.installs, ["claude"]);
  assert.equal(pc.questions.length, 2, "one question for each of the two runs, because the fake computer stays without Java");
  assert.ok(pc.calls.some((line) => line.endsWith("prepare --java")));
  assert.match(pc.lines.join("\n"), /paste this:\n\n  Use MCKit and make me/);
  const complete = await computer({});
  assert.equal(complete.questions.length, 1);
  assert.match(complete.lines.join("\n"), /Everything is already here/);
});

test("--yes asks nothing, and never runs sudo", async () => {
  const pc = await computer({ options: { yes: true }, python: false, interactive: false });
  assert.equal(pc.code, 1);
  assert.deepEqual(pc.questions, []);
  assert.equal(pc.calls.some((line) => line.startsWith("sudo")), false);
  assert.match(pc.errors[0], /Python is missing/);
});

test("without a terminal and without --yes nothing happens", async () => {
  const pc = await computer({ interactive: false });
  assert.equal(pc.code, 0);
  assert.deepEqual(pc.installs, []);
  assert.match(pc.lines.join("\n"), /--yes/);
});

test("a no leaves the computer alone", async () => {
  const pc = await computer({ ask: async () => "n" });
  assert.deepEqual(pc.installs, []);
});

test("Python comes from the package manager of the system", () => {
  const only = (name) => (tool) => tool === name;
  assert.equal(pythonInstall("win32", only("winget")).command[0], "winget");
  assert.equal(pythonInstall("darwin", only("brew")).command[0], "brew");
  assert.equal(pythonInstall("linux", only("apt-get")).sudo, true);
  assert.match(pythonInstall("darwin").manual, /python\.org/);
});

test("Vietnamese computers get Vietnamese", () => {
  assert.equal(setupLanguage({ LANG: "vi_VN.UTF-8" }), "vi");
  assert.equal(setupLanguage({}, "vi-VN"), "vi");
  assert.equal(setupLanguage({ LANG: "en_US.UTF-8" }, "vi-VN"), "en");
});

test("only an older or missing kit is replaced", () => {
  assert.equal(isOlder(null, "13.0.0"), true);
  assert.equal(isOlder("12.9.9", "13.0.0"), true);
  assert.equal(isOlder("13.0.0", "13.0.0"), false);
  assert.equal(isOlder("13.0.1", "13.0.0"), false);
});

test("the installer is told the version of this package, its way through when GitHub refuses the release question", async () => {
  const requests = [];
  await computer({ options: { yes: true }, version: "2.0.0", runInstaller: (request) => { requests.push(request); return { code: 0 }; } });
  assert.equal(requests[0].kitVersion, "2.0.0");
});

test("a newer copy is not replaced when the other assistant is updated", async () => {
  const pc = await computer({ apps: [".claude", ".codex"], options: { yes: true }, version: "2.0.0", prepare: (home) => {
    const root = join(home, ".claude", "skills", "minecraftkit");
    mkdirSync(root, { recursive: true });
    writeFileSync(join(root, "manifest.json"), JSON.stringify({ version: "3.0.0" }));
  } });
  assert.equal(pc.installs[0], "codex");
});
