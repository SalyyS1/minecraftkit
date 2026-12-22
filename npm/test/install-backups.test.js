import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, renameSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { defaultBackupsRoot, movePath } from "../lib/install-backups.js";
import { installFromSourceRoot } from "../lib/posix-installer.js";

const ID = "0123456789abcdef0123456789abcdef";

function put(root, path, content = "x\n") {
  mkdirSync(dirname(join(root, path)), { recursive: true });
  writeFileSync(join(root, path), content);
}

function createSource(root, version, { smokeExit = 0 } = {}) {
  put(root, "SKILL.md", `kit ${version}\n`);
  put(root, "manifest.json", JSON.stringify({ version }));
  put(root, "data/minecraft-domain-catalog.json", JSON.stringify({
    schema_version: 1,
    domains: [{ id: "core", route: "mc:core", skill_directory: "mc-core" }]
  }));
  put(root, "skill-wrappers/mc-core/SKILL.md", `core ${version}\n`);
  put(root, "commands/mc/core.md", `command ${version}\n`);
  put(root, "commands/mc.md", `/mc ${version}\n`);
  put(root, "scripts/validate_kit.py", "raise SystemExit(0)\n");
  put(root, "scripts/query_api.py", `raise SystemExit(${smokeExit})\n`);
  return root;
}

const read = (...parts) => readFileSync(join(...parts), "utf8");

function inHome(run) {
  const work = mkdtempSync(join(tmpdir(), "mk-backups-test-"));
  const home = join(work, "home");
  const backups = join(home, ".minecraftkit", "backups");
  const lines = [];
  const install = (version, options = {}) => installFromSourceRoot({
    sourceRoot: createSource(join(work, `source-${version}-${lines.length}-${Math.random()}`), version, options),
    target: options.target ?? "both",
    codexSkillsRoot: join(home, ".agents", "skills"),
    claudeSkillsRoot: join(home, ".claude", "skills"),
    claudeCommandsRoot: join(home, ".claude", "commands"),
    backupsRoot: options.backupsRoot ?? defaultBackupsRoot(home),
    output: (line) => lines.push(line),
    ...(options.rename ? { rename: options.rename } : {}),
    ...(options.remove ? { remove: options.remove } : {})
  });
  const sets = () => (existsSync(backups) ? readdirSync(backups).filter((name) => /^\d{8}-/.test(name)).sort() : []);
  try {
    run({ work, home, backups, install, sets, lines });
  } finally {
    rmSync(work, { recursive: true, force: true });
  }
}

function assertOnlyTheKit(home) {
  assert.deepEqual(readdirSync(join(home, ".claude", "skills")).sort(), ["mc-core", "minecraftkit"]);
  assert.deepEqual(readdirSync(join(home, ".agents", "skills")).sort(), ["mc-core", "minecraftkit"]);
  assert.deepEqual(readdirSync(join(home, ".claude", "commands")).sort(), ["mc", "mc.md"]);
}

const otherDisk = (source, destination) => {
  if (source.includes(".minecraftkit-") && !source.includes("backups")) return renameSync(source, destination);
  throw Object.assign(new Error("cross-device link"), { code: "EXDEV" });
};

test("an update puts the previous kit into one folder outside the skills", () => inHome(({ home, backups, install, sets }) => {
  install("12.0.0");
  assert.deepEqual(sets(), [], "a first install has nothing to back up");
  install("12.1.0");
  assertOnlyTheKit(home);
  assert.equal(sets().length, 1);
  assert.match(sets()[0], /^\d{8}-\d{6}-12\.0\.0$/);
  const set = join(backups, sets()[0]);
  assert.equal(read(set, "claude-skills", "minecraftkit", "SKILL.md"), "kit 12.0.0\n");
  assert.equal(read(set, "codex-skills", "mc-core", "SKILL.md"), "core 12.0.0\n");
  assert.equal(read(set, "claude-commands", "mc.md"), "/mc 12.0.0\n");
  assert.equal(read(home, ".claude", "skills", "minecraftkit", "SKILL.md"), "kit 12.1.0\n");
}));

test("only the three newest backups are kept", () => inHome(({ backups, install, sets }) => {
  for (let minor = 0; minor < 6; minor += 1) install(`12.${minor}.0`);
  assert.deepEqual(sets().map((name) => name.split("-")[2]), ["12.2.0", "12.3.0", "12.4.0"]);
  assert.equal(existsSync(join(backups, ".minecraftkit-install.lock")), false);
}));

test("a backup with a command of the user is never pruned", () => inHome(({ home, backups, install, sets }) => {
  put(home, ".claude/commands/mc.md", "my own command\n");
  for (let minor = 0; minor < 6; minor += 1) install(`12.${minor}.0`);
  const own = sets().filter((name) => existsSync(join(backups, name, "claude-commands", "mc.md"))
    && read(backups, name, "claude-commands", "mc.md") === "my own command\n");
  assert.equal(own.length, 1);
  assert.equal(sets().length, 4);
}));

test("pruning touches only folders this scheme made", () => inHome(({ backups, install }) => {
  put(backups, "20200101-000000-1.0.0/notes.txt");                       // looks like one, but has no backup.json
  put(backups, "20200102-000000-1.0.0/backup.json", '{"scheme":"other"}');
  put(backups, "my things/file.txt");
  for (let minor = 0; minor < 6; minor += 1) install(`12.${minor}.0`);
  for (const path of ["20200101-000000-1.0.0/notes.txt", "20200102-000000-1.0.0/backup.json", "my things/file.txt"]) {
    assert.equal(existsSync(join(backups, path)), true, path);
  }
}));

test("backups of earlier installers move out of the skills folders and are never deleted", () => inHome(({ home, backups, install }) => {
  const name = `minecraftkit.backup-20261201-101112-${ID}`;
  put(home, `.claude/skills/${name}/SKILL.md`, "old kit\n");
  put(home, `.agents/skills/mc-core.backup-20261201-101112-${ID}/SKILL.md`, "old core\n");
  put(home, `.claude/commands/mc.backup-20261201-101112-${ID}/core.md`, "old command\n");
  put(home, `.claude/commands/mc.md.backup-20261201-101112-${ID}`, "old entry\n");
  put(home, ".claude/skills/other.backup-20261201-101112/SKILL.md", "not ours\n");
  put(home, `.claude/skills/somebody.backup-20261201-101112-${ID}/SKILL.md`, "not ours\n");
  put(backups, `earlier-installers/claude-skills/${name}/SKILL.md`, "already there\n");
  for (let minor = 0; minor < 6; minor += 1) install(`12.${minor}.0`);
  const earlier = join(backups, "earlier-installers");
  assert.equal(read(earlier, "claude-skills", name, "SKILL.md"), "already there\n");
  assert.equal(read(earlier, "claude-skills", `${name}-2`, "SKILL.md"), "old kit\n");
  assert.equal(read(earlier, "codex-skills", `mc-core.backup-20261201-101112-${ID}`, "SKILL.md"), "old core\n");
  assert.equal(read(earlier, "claude-commands", `mc.backup-20261201-101112-${ID}`, "core.md"), "old command\n");
  assert.equal(read(earlier, "claude-commands", `mc.md.backup-20261201-101112-${ID}`), "old entry\n");
  assert.deepEqual(readdirSync(join(home, ".claude", "skills")).sort(),
    ["mc-core", "minecraftkit", "other.backup-20261201-101112", `somebody.backup-20261201-101112-${ID}`]);
}));

test("a failed update puts everything back and leaves no backup behind", () => inHome(({ home, backups, install, sets }) => {
  const old = `minecraftkit.backup-20261201-101112-${ID}`;
  install("12.0.0");
  put(home, `.claude/skills/${old}/SKILL.md`, "old kit\n");
  for (const rename of [undefined, otherDisk]) {
    assert.throws(() => install("12.1.0", { smokeExit: 7, rename }), /smoke test failed/);
    assert.equal(read(home, ".claude", "skills", "minecraftkit", "SKILL.md"), "kit 12.0.0\n");
    assert.equal(read(home, ".agents", "skills", "mc-core", "SKILL.md"), "core 12.0.0\n");
    assert.equal(read(home, ".claude", "commands", "mc.md"), "/mc 12.0.0\n");
    assert.equal(existsSync(join(home, ".claude", "skills", old, "SKILL.md")), true, "nothing is moved before success");
    assert.deepEqual(sets(), []);
    assert.deepEqual(readdirSync(backups), []);
  }
}));

test("backups on another disk are copied, compared and then moved", () => inHome(({ home, backups, install, sets }) => {
  install("12.0.0");
  put(home, `.claude/skills/minecraftkit.backup-20261201-101112-${ID}/SKILL.md`, "old kit\n");
  install("12.1.0", { rename: otherDisk });
  assertOnlyTheKit(home);
  assert.equal(read(backups, sets()[0], "claude-skills", "minecraftkit", "SKILL.md"), "kit 12.0.0\n");
  assert.equal(read(backups, "earlier-installers", "claude-skills", `minecraftkit.backup-20261201-101112-${ID}`, "SKILL.md"), "old kit\n");
}));

test("a copy that fails keeps the source and removes the half copy", { skip: process.platform === "win32" && "needs mkfifo" }, () => inHome(({ work }) => {
  put(work, "from/a.txt");
  assert.equal(spawnSync("mkfifo", [join(work, "from", "pipe")]).status, 0);  // cannot be copied
  assert.throws(() => movePath(join(work, "from"), join(work, "to"), { rename: otherDisk }));
  assert.equal(existsSync(join(work, "from", "a.txt")), true);
  assert.equal(existsSync(join(work, "to")), false);
}));

test("a source that can only be half removed is restored from the copy", () => inHome(({ home, install, sets }) => {
  install("12.0.0");
  const remove = (path, options) => {
    if (!path.endsWith("minecraftkit")) return rmSync(path, options);
    rmSync(join(path, "SKILL.md"));
    throw new Error("a file is in use");
  };
  assert.throws(() => install("12.1.0", { rename: otherDisk, remove }), /a file is in use/);
  assert.equal(read(home, ".claude", "skills", "minecraftkit", "SKILL.md"), "kit 12.0.0\n");
  assert.equal(read(home, ".agents", "skills", "minecraftkit", "SKILL.md"), "kit 12.0.0\n");
  assert.deepEqual(sets(), []);
}));

test("nothing else in ~/.minecraftkit is read, listed or changed", () => inHome(({ home, install, lines }) => {
  const own = join(home, ".minecraftkit");
  // Reading either of these would fail or show: a dangling link and a file that is not JSON.
  put(own, "profiles.json", "SECRET-VALUE {not json");
  put(own, "notes/private.txt", "SECRET-VALUE\n");
  symlinkSync(join(home, "missing"), join(own, "dangling"));
  for (let minor = 0; minor < 5; minor += 1) install(`12.${minor}.0`);
  assert.deepEqual(readdirSync(own).sort(), ["backups", "dangling", "notes", "profiles.json"]);
  assert.equal(read(own, "profiles.json"), "SECRET-VALUE {not json");
  assert.equal(read(own, "notes", "private.txt"), "SECRET-VALUE\n");
  assert.equal(lines.join("\n").includes("SECRET-VALUE"), false);
  const code = read(fileURLToPath(new URL("../lib/install-backups.js", import.meta.url)));
  assert.equal(code.split('".minecraftkit"').length, 2, "the folder is named once, together with backups");
}));

test("a backups folder inside a skills folder or behind a link is refused", () => inHome(({ home, work, install }) => {
  assert.throws(() => install("12.0.0", { backupsRoot: join(home, ".claude", "skills", "backups") }), /must be outside/);
  mkdirSync(join(work, "elsewhere"));
  mkdirSync(home, { recursive: true });
  symlinkSync(join(work, "elsewhere"), join(home, ".minecraftkit"));
  assert.throws(() => install("12.0.0"), /Symbolic-link/);
}));
