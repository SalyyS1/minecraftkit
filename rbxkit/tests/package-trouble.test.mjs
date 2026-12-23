// npx rbxkit when things go wrong: broken off in the middle, two windows at once, folders without permission, MCKit beside it.
// These tests start the real program with the real files of the kit. Every variable that names a home folder points to a pretended one.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { chmodSync, chownSync, copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, symlinkSync, utimesSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, parse } from "node:path";
import { after, describe, test } from "node:test";
import { computer, named, placesFor } from "../npm/lib/assistants.mjs";
import { packageFiles, wantedFiles } from "../npm/lib/contents.mjs";
import { compare, install, readList } from "../npm/lib/place.mjs";
import { KIT, all, asRoot, person, put, room } from "./package-lib.mjs";

// The package as people get it, in a folder of its own: nobody changes a file of it while these tests run, and "nobody" can read it.
const PACKAGE = join(mkdtempSync(join(tmpdir(), "rbxkit package ")), "rbxkit");
for (const file of packageFiles()) { mkdirSync(dirname(join(PACKAGE, file)), { recursive: true }); copyFileSync(join(KIT, file), join(PACKAGE, file)); }
chmodSync(dirname(PACKAGE), 0o755);
after(() => rmSync(dirname(PACKAGE), { recursive: true, force: true, maxRetries: 10 }));

// Starts npx rbxkit as a program. kill: the window is closed so many milliseconds after the first written list appears.
function start(home, args, { kill, ...options } = {}) {
  const env = { PATH: "", HOME: home, USERPROFILE: home, HOMEDRIVE: parse(home).root.slice(0, 2), HOMEPATH: home.slice(2), APPDATA: join(home, "AppData"), SystemRoot: process.env.SystemRoot ?? "", LANG: "en_US.UTF-8" };
  return new Promise((done, broken) => {
    const child = spawn(process.execPath, [join(PACKAGE, "npm/bin/rbxkit.mjs"), ...args], { cwd: home, env, stdio: ["ignore", "pipe", "pipe"], ...options });
    let text = "";
    child.stdout.on("data", (part) => (text += part));
    child.stderr.on("data", (part) => (text += part));
    child.on("error", broken);
    child.on("close", (code) => done({ code, text }));
    if (kill === undefined) return;
    const look = setInterval(() => {
      if (!LISTS.some((list) => readList(list(home))?.state === "unfinished")) return;
      clearInterval(look);
      setTimeout(() => child.kill("SIGKILL"), kill);
    }, 1);
    child.on("close", () => clearInterval(look));
  });
}

const LISTS = [".claude", ".agents"].map((folder) => (home) => ({ root: join(home, folder), list: "skills/rbxkit/installed.json" }));
const homeWith = (t, signs) => { const home = join(room(t), "home"); for (const sign of signs) mkdirSync(join(home, sign), { recursive: true }); return home; };

describe("trouble", { concurrency: true }, () => {
  test("windows closed in the middle: the next run completes the kit, and uninstall still leaves nothing behind", async (t) => {
    const home = homeWith(t, [".claude", ".codex"]), before = all(home);
    let caught = 0, tries = 0;
    for (const waits = [0, 2, 5, 10, 20]; caught < 5 && tries < 20; tries++) {
      await start(home, ["--yes"], { kill: waits[caught] });
      if (LISTS.some((list) => readList(list(home))?.state === "unfinished")) caught += 1;
      else await start(home, ["uninstall"]); // this one was done before the window closed
    }
    t.diagnostic(`${caught} of ${tries} runs were caught while writing`);
    assert.ok(caught > 0, "no run was caught while writing, so this test proved nothing");
    const { code, text } = await start(home, ["--yes"]);
    assert.equal(code, 0, text);
    const pc = computer({ home, env: { PATH: "" } });
    for (const place of placesFor([named("claude"), named("codex")], pc)) assert.equal(compare(place, wantedFiles(place, PACKAGE)).whole, true, place.id);
    assert.equal((await start(home, ["uninstall"])).code, 0);
    // A folder made in the moment before the first list was written can stay, empty.
    const left = all(home);
    if (left[".agents/"] === null) delete left[".agents/"];
    assert.deepEqual(left, before);
  });

  test("a break at a chosen file: the written list knows old and new files", async (t) => {
    const an = person(t), pc = computer({ home: an.home, env: { PATH: "" } }), [place] = placesFor([named("claude")], pc);
    await an.go("--yes");
    put(an.root, { "references/world.md": "# World, better\n", "references/zoo.md": "# Zoo\n", "kit.json": JSON.stringify({ version: "1.1.0" }) });
    const wanted = wantedFiles(place, an.root);
    wanted.get("skills/rbxkit/references/zoo.md").from = join(an.base, "gone.md"); // the disk gives up here
    await assert.rejects(install(place, wanted, "1.1.0", { aside: join(an.base, "kept") }));
    assert.equal(readList(place).state, "unfinished");
    assert.equal(readFileSync(join(an.home, ".claude/skills/rbxkit/references/world.md"), "utf8"), "# World, better\n");
    assert.match((await an.go("list")).text, /not complete/);
    // The window can also close between writing a file and giving it its name.
    const half = join(an.home, ".claude/skills/rbxkit/references/world.md.rbxkit-part");
    writeFileSync(half, "# Wor");
    await an.go("update");
    assert.ok(!existsSync(half), "the half written file is gone");
    assert.equal(readList(place).state, "done");
    assert.ok(!existsSync(join(an.home, ".rbxkit")), "nothing was taken for a change of the person");
    writeFileSync(half, "# Wor");
    await an.go("uninstall");
    assert.deepEqual(all(join(an.home, ".claude")), {});
  });

  test("three windows at once end with one complete kit", async (t) => {
    const home = homeWith(t, [".claude", ".codex"]), before = all(home);
    const ends = await Promise.all([1, 2, 3].map(() => start(home, ["--yes"])));
    for (const { code, text } of ends) assert.equal(code, 0, text);
    const pc = computer({ home, env: { PATH: "" } });
    for (const place of placesFor([named("claude"), named("codex")], pc)) assert.equal(compare(place, wantedFiles(place, PACKAGE)).whole, true, place.id);
    assert.ok(!existsSync(join(home, ".rbxkit")), "no window took the files of another one for changes of the person");
    await start(home, ["uninstall"]);
    assert.deepEqual(all(home), before);
  });

  test("a folder without write permission is named, the others get the kit", { skip: process.platform === "win32" && "rights work differently on Windows" }, async (t) => {
    const base = room(t), home = join(base, "home");
    for (const folder of [".claude", ".codex"]) mkdirSync(join(home, folder), { recursive: true });
    // The administrator may write everywhere, so for the administrator the program runs as "nobody".
    let options = {};
    if (asRoot) {
      chmodSync(base, 0o755);
      chownSync(home, 65534, 65534);
      options = { uid: 65534, gid: 65534 };
    } else chmodSync(join(home, ".claude"), 0o555);
    let end;
    try { end = await start(home, ["--yes"], options); } catch (error) { if (asRoot && error.code === "EACCES") return t.skip(`"nobody" may not start ${process.execPath}`); throw error; }
    const { code, text } = end;
    if (asRoot && /Cannot find module/.test(text)) return t.skip('"nobody" may not enter the folder for temporary files');
    if (!asRoot) chmodSync(join(home, ".claude"), 0o755);
    assert.equal(code, 1, text);
    assert.match(text, /The folder .*\.claude may not be written to, so nothing was changed there.*sudo chown/);
    assert.match(text, /ready for Codex/);
    assert.deepEqual(all(join(home, ".claude")), {});
    assert.ok(existsSync(join(home, ".agents/skills/rbxkit/kit.json")));
  });

  test("a home folder behind a link, as on macOS and Fedora Silverblue, works like any other", async (t) => {
    const base = room(t), real = join(base, "var/home/an"), home = join(base, "home/an");
    for (const folder of [".claude", ".codex"]) mkdirSync(join(real, folder), { recursive: true });
    symlinkSync(join(base, "var/home"), join(base, "home"), "junction");
    const before = all(real), first = await start(home, ["--yes"]);
    assert.equal(first.code, 0, first.text);
    assert.doesNotMatch(first.text, /is a link to/);
    assert.ok(existsSync(join(real, ".claude/skills/rbxkit/kit.json")) && existsSync(join(real, ".agents/skills/rbxkit/kit.json")));
    assert.match((await start(home, ["--yes"])).text, /already here, complete/);
    assert.equal((await start(home, ["uninstall"])).code, 0);
    assert.deepEqual(all(real), before);
  });

  test("a lock from before the last restart of the computer does not block", async (t) => {
    const an = person(t), lock = join(an.home, ".claude/.rbxkit-lock"), old = new Date(Date.now() - 3600_000);
    put(lock, { pid: String(process.pid) }); // the number belongs to a program that runs: this test
    utimesSync(lock, old, old);
    const { code, text } = await an.go("--yes");
    assert.equal(code, 0, text);
    assert.ok(!existsSync(lock));
  });

  test("a file where the folder should be is said plainly", async (t) => {
    const an = person(t, { signs: [] });
    writeFileSync(join(an.home, ".claude"), "not a folder");
    const { code, text } = await an.go("--yes");
    assert.equal(code, 1);
    assert.match(text, /\.claude is not complete yet|may not be written to/);
    assert.equal(readFileSync(join(an.home, ".claude"), "utf8"), "not a folder");
  });
});

const theirs = join(KIT, "../npm/lib/posix-installer.js");
test("MCKit and RBXKit live beside each other", { skip: !existsSync(theirs) && "only in the repository, where MCKit lies beside this kit" }, async (t) => {
  const { installFromSourceRoot } = await import(`file://${theirs.split(/[\\/]/).map(encodeURIComponent).join("/").replace(/^([A-Za-z])%3A/, "/$1:")}`);
  // MCKit asks the system for the real home folder first; on macOS the one of this test lies behind the link /var.
  const an = person(t, { signs: [".claude", ".codex"] }), home = realpathSync(an.home), source = join(realpathSync(an.base), "minecraftkit");
  const mckit = (version) => {
    rmSync(source, { recursive: true, force: true, maxRetries: 10 });
    put(source, {
      "SKILL.md": `---\nname: minecraftkit\n---\n${version}\n`, "manifest.json": JSON.stringify({ version }), "scripts/validate_kit.py": "", "scripts/query_api.py": "",
      "data/minecraft-domain-catalog.json": JSON.stringify({ schema_version: 1, domains: [{ id: "map", route: "mc:map", skill_directory: "mc-map" }] }),
      "skill-wrappers/mc-map/SKILL.md": "---\nname: mc-map\n---\n", "commands/mc.md": "# /mc\n", "commands/mc/map.md": "# /mc:map\n",
    });
    installFromSourceRoot({ sourceRoot: source, codexSkillsRoot: join(home, ".agents/skills"), claudeSkillsRoot: join(home, ".claude/skills"), claudeCommandsRoot: join(home, ".claude/commands"), backupsRoot: join(home, ".minecraftkit/backups"), pythonExecutable: "python", spawn: () => ({ status: 0 }), output: () => {} });
  };
  const only = (mine) => Object.fromEntries(Object.entries(all(an.home)).filter(([path]) => /rbx/.test(path) === mine));

  mckit("1.0.0");
  const mc = only(false);
  assert.ok(".claude/skills/minecraftkit/SKILL.md" in mc && ".claude/commands/mc.md" in mc && ".agents/skills/mc-map/SKILL.md" in mc);
  await an.go("--yes");
  assert.deepEqual(only(false), mc, "installing RBXKit changes nothing of MCKit");
  const rbx = only(true);
  mckit("1.1.0");
  assert.deepEqual(only(true), rbx, "updating MCKit changes nothing of RBXKit");
  const mc2 = only(false);
  put(an.root, { "references/world.md": "# World, better\n", "kit.json": JSON.stringify({ version: "1.1.0" }) });
  await an.go("update");
  assert.deepEqual(only(false), mc2, "updating RBXKit changes nothing of MCKit");
  await an.go("uninstall");
  assert.deepEqual(only(false), mc2, "removing RBXKit changes nothing of MCKit");
  assert.deepEqual(only(true), {});
});
