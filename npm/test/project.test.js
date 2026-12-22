import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { runCli } from "../lib/cli.js";
import { runProjectCommand } from "../lib/project.js";

const KIT = ["scripts/mcp_server.py", "data/api-index.json"];
const WITH_PROJECTS = KIT.concat("scripts/mckit.py");

function withKit(files, run) {
  const root = mkdtempSync(join(tmpdir(), "mckit-project-"));
  try {
    for (const folder of ["scripts", "data"]) mkdirSync(join(root, folder));
    for (const file of files) writeFileSync(join(root, file), "{}");
    return run(root);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
}

const python = (calls, status = 0) => (command, args) => {
  calls.push([command].concat(args));
  return args[0] === "--version" ? { status: 0, stdout: "Python 3.12.1" } : { status };
};

const call = (root, spawn, errors = []) => runProjectCommand(
  { command: "check", projectArgs: ["my server"] },
  { cwd: root, home: root, env: {}, packageDir: join(root, "none"), platform: "linux", spawn, error: (line) => errors.push(line) }
);

test("a project command runs mckit.py and returns its exit code", () => withKit(WITH_PROJECTS, (root) => {
  const calls = [];
  assert.equal(call(root, python(calls, 1)), 1);
  assert.deepEqual(calls.at(-1), ["python3", "-B", join(root, "scripts", "mckit.py"), "check", "my server"]);
}));

test("an old kit, no kit and no Python each name the command to run", () => {
  const errors = [];
  withKit(KIT, (root) => assert.equal(call(root, python([]), errors), 1));
  withKit([], (root) => assert.equal(call(root, python([]), errors), 1));
  withKit(WITH_PROJECTS, (root) => assert.equal(call(root, () => ({ status: 1 }), errors), 1));
  assert.match(errors[0], /minecraftkit@latest update/);
  assert.match(errors[1], /minecraftkit install/);
  assert.match(errors[2], /apt install python3/);
});

test("the command line hands project commands over", () => {
  let received;
  assert.equal(runCli(["try", "--smoke"], { runProject: (options) => { received = options; return 7; } }), 7);
  assert.deepEqual(received, { command: "try", projectArgs: ["--smoke"] });
});
