import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { installFromSourceRoot } from "../lib/posix-installer.js";

function put(root, path, content) {
  mkdirSync(dirname(join(root, path)), { recursive: true });
  writeFileSync(join(root, path), content);
}

// A small source tree whose Python checks end with the given exit code.
function createSource(root, { smokeExit = 0, entryCommand = "# /mc new\n", extra = [] } = {}) {
  put(root, "SKILL.md", "---\nname: minecraftkit\n---\n");
  put(root, "data/minecraft-domain-catalog.json", JSON.stringify({
    schema_version: 1,
    domains: [{ id: "core", route: "mc:core", skill_directory: "mc-core" }]
  }));
  put(root, "skill-wrappers/mc-core/SKILL.md", "---\nname: mc-core\n---\n");
  put(root, "commands/mc/core.md", "# /mc:core\n");
  if (entryCommand !== null) put(root, "commands/mc.md", entryCommand);
  put(root, "scripts/validate_kit.py", "raise SystemExit(0)\n");
  put(root, "scripts/query_api.py", `raise SystemExit(${smokeExit})\n`);
  for (const path of extra) put(root, path, "extra\n");
  return root;
}

function install(work, source) {
  return installFromSourceRoot({
    sourceRoot: source,
    target: "claude",
    claudeSkillsRoot: join(work, "skills"),
    claudeCommandsRoot: join(work, "commands"),
    backupsRoot: join(work, "backups"),
    output: () => {}
  });
}

function inTemporaryFolder(run) {
  const work = mkdtempSync(join(tmpdir(), "mk-update-test-"));
  try {
    run(work);
  } finally {
    rmSync(work, { recursive: true, force: true });
  }
}

test("the /mc entry command is installed and a foreign mc.md is backed up", () => inTemporaryFolder((work) => {
  put(work, "commands/mc.md", "my own command\n");
  assert.equal(install(work, createSource(join(work, "source"))).installed, 4);
  assert.equal(readFileSync(join(work, "commands", "mc.md"), "utf8"), "# /mc new\n");
  assert.deepEqual(readdirSync(join(work, "commands")).sort(), ["mc", "mc.md"]);
  const [set] = readdirSync(join(work, "backups"));
  assert.equal(readFileSync(join(work, "backups", set, "claude-commands", "mc.md"), "utf8"), "my own command\n");
}));

test("a failed install puts a foreign mc.md and the old kit back", () => inTemporaryFolder((work) => {
  put(work, "commands/mc.md", "my own command\n");
  put(work, "skills/minecraftkit/SKILL.md", "old kit\n");
  const source = createSource(join(work, "source"), { smokeExit: 7 });
  assert.throws(() => install(work, source), /smoke test failed/);
  assert.deepEqual(readdirSync(join(work, "commands")), ["mc.md"]);
  assert.equal(readFileSync(join(work, "commands", "mc.md"), "utf8"), "my own command\n");
  assert.deepEqual(readdirSync(join(work, "skills")), ["minecraftkit"]);
  assert.equal(readFileSync(join(work, "skills", "minecraftkit", "SKILL.md"), "utf8"), "old kit\n");
}));

test("an update leaves nothing of an older, larger release behind", () => inTemporaryFolder((work) => {
  const older = createSource(join(work, "old"), {
    entryCommand: null,
    extra: ["web/index.html", "docs/api/index.md", "data/docs-manifest.json"]
  });
  assert.equal(install(work, older).installed, 3);
  assert.equal(existsSync(join(work, "skills", "minecraftkit", "web", "index.html")), true);

  install(work, createSource(join(work, "new"), { extra: ["npm/package.json", "tests/evals.json", "docs/maintainers/notes.md"] }));
  assert.deepEqual(readdirSync(join(work, "skills", "minecraftkit")).sort(), ["SKILL.md", "commands", "data", "scripts"]);
  assert.equal(existsSync(join(work, "commands", "mc.md")), true);
  assert.deepEqual(readdirSync(join(work, "skills")).filter((name) => name.startsWith(".")), []);
}));

test("an older release is installed exactly as it was published", () => inTemporaryFolder((work) => {
  // Its validator asks for files that newer releases no longer contain.
  const release = createSource(join(work, "release"), { entryCommand: null, extra: ["tests/test_site.py", "data/source-inventory.json"] });
  put(release, "scripts/validate_kit.py", [
    "import sys",
    "from pathlib import Path",
    "root = Path(sys.argv[1])",
    "raise SystemExit(0 if (root / 'tests/test_site.py').is_file() and (root / 'data/source-inventory.json').is_file() else 1)",
    ""
  ].join("\n"));
  assert.equal(install(work, release).installed, 3);
  assert.equal(existsSync(join(work, "skills", "minecraftkit", "tests", "test_site.py")), true);
}));
