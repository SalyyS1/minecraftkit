// npx rbxkit in pretended home folders: what it says, what it writes, what it leaves alone.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { describe, test } from "node:test";
import { ASSISTANTS, computer, findAssistants, named, placesFor } from "../npm/lib/assistants.mjs";
import { packageFiles } from "../npm/lib/contents.mjs";
import { newer } from "../npm/lib/place.mjs";
import { WORDS, languageOf } from "../npm/lib/words.mjs";
import { all, person, put, smallKit } from "./package-lib.mjs";
import { START } from "../scripts/lib/core/start.mjs";

const read = (...parts) => readFileSync(join(...parts), "utf8");
const SKILLS = [".claude/skills/rbxkit/SKILL.md", ".claude/skills/rbx-world/SKILL.md", ".claude/commands/rbx.md", ".claude/commands/rbx/look.md"];
const lastSentence = (text) => text.trim().split("\n").at(-1).trim();

describe("npx rbxkit", { concurrency: true }, () => {
  test("without a terminal it says what it would write and where, and writes nothing", async (t) => {
    const an = person(t, { signs: [".claude", ".codex"] }), before = all(an.home);
    const { code, text } = await an.go();
    assert.equal(code, 0);
    assert.match(text, /Found: Claude Code, Codex/);
    assert.match(text, /\.claude.skills +\d+ files, \d+ kB +for Claude Code/);
    assert.match(text, /\.claude.commands/);
    assert.match(text, /\.agents.skills .*for Codex/);
    assert.match(text, new RegExp(`To go ahead: ${START.replace(/[.?+/]/g, "\\$&")} --yes`));
    assert.deepEqual(all(an.home), before);
  });

  test("in a terminal it asks once, and ends with the one sentence; the second run changes and asks nothing", async (t) => {
    const an = person(t, { interactive: true });
    const first = await an.go();
    assert.deepEqual([first.code, first.asked.length], [0, 1]);
    for (const file of SKILLS) assert.ok(existsSync(join(an.home, file)), file);
    assert.equal(lastSentence(first.text), WORDS.en.sentence);
    const after = all(an.home), second = await an.go();
    assert.deepEqual([second.code, second.asked.length], [0, 0]);
    assert.match(second.text, /already here, complete, for Claude Code/);
    assert.equal(lastSentence(second.text), WORDS.en.sentence);
    assert.deepEqual(all(an.home), after);
  });

  test("a no changes nothing, in both languages", async (t) => {
    const an = person(t, { interactive: true }), before = all(an.home);
    assert.match((await an.go({ answer: "no" })).text, /Nothing was changed\./);
    assert.match((await an.go({ answer: "không", language: "vi" })).text, /Chưa có gì thay đổi\./);
    assert.deepEqual(all(an.home), before);
  });

  test("the folder rbxkit holds the kit, without the repository, the installer, and a second copy of the short skills", async (t) => {
    const an = person(t);
    await an.go("--yes");
    const files = Object.keys(all(join(an.home, ".claude/skills/rbxkit")));
    assert.deepEqual(files.sort(), ["LICENSE", "SKILL.md", "games/island/game.json", "installed.json", "kit.json", "references/old.md", "references/world.md", "scripts/rbx.mjs", "template/gitignore", "template/tests/rules.test.luau"].sort());
  });

  test("Vietnamese when the system speaks Vietnamese", async (t) => {
    const an = person(t, { env: { LANG: "vi_VN.UTF-8" }, language: undefined });
    const { text } = await an.go("--yes");
    assert.match(text, /RBXKit sẽ ghi vào đây/);
    assert.equal(lastSentence(text), WORDS.vi.sentence);
    assert.deepEqual(["vi_VN.UTF-8", "vi", "en_US.UTF-8", "C.UTF-8", "", "vietnam"].map((LANG) => languageOf({ LANG }, "vi-VN")), ["vi", "vi", "en", "vi", "vi", "en"]);
    assert.equal(languageOf({}, "en-US"), "en");
    assert.equal(languageOf({ LC_ALL: "vi_VN", LANG: "en_US" }, "en-US"), "vi");
  });

  test("both languages have the same sentences", () => {
    assert.deepEqual(Object.keys(WORDS.vi), Object.keys(WORDS.en));
    for (const [name, text] of Object.entries(WORDS.en)) {
      assert.equal(typeof WORDS.vi[name], typeof text, name);
      if (typeof text === "function") assert.equal(WORDS.vi[name].length, text.length, name);
    }
  });

  test("every assistant is seen by its own sign and gets the folder it reads", async (t) => {
    const want = { claude: [".claude"], codex: [".agents"], cursor: [".agents"], gemini: [".agents"], windsurf: [".agents"], copilot: [".agents"], antigravity: [".gemini/config"], kiro: [".kiro"], opencode: [".agents", ".config/opencode"], trae: [".trae"], continue: [".continue"] };
    const an = person(t, { signs: [] });
    for (const one of ASSISTANTS) {
      const home = join(an.base, one.id), pc = computer({ home, env: { PATH: "" }, platform: "linux" });
      put(home, { [one.signs[0].replace("~/", "").replace("%/", ".config/") + (/\.json$/.test(one.signs[0]) ? "" : "/x")]: "" });
      assert.deepEqual(findAssistants(pc).map(({ id }) => id), [one.id]);
      assert.deepEqual(placesFor([one], pc).map(({ root }) => root), (want[one.id] ?? [".agents"]).map((path) => join(home, path)));
    }
    assert.equal(named("Claude-Code").id, "claude");
    assert.equal(named("GitHub Copilot").id, "copilot");
    const moved = computer({ home: an.home, env: { PATH: "", CLAUDE_CONFIG_DIR: join(an.base, "other") } });
    assert.equal(placesFor([named("claude")], moved)[0].root, join(an.base, "other"));
  });

  test("a program on the PATH counts too, and without any assistant both common folders are prepared", async (t) => {
    const an = person(t, { signs: [] });
    put(an.base, { [`bin/codex${process.platform === "win32" ? ".cmd" : ""}`]: "" });
    assert.match((await an.go({ env: { PATH: join(an.base, "bin") } })).text, /Found: Codex/);
    const { code, text } = await an.go("--yes");
    assert.equal(code, 0);
    assert.match(text, /No assistant was found/);
    for (const folder of [".claude", ".agents"]) assert.ok(existsSync(join(an.home, folder, "skills/rbxkit/SKILL.md")));
  });

  test("--assistant takes one, understands other spellings and near misses", async (t) => {
    const an = person(t, { signs: [".claude", ".codex"] });
    assert.equal((await an.go("--assistant", "open-code", "--yes")).code, 0);
    assert.ok(existsSync(join(an.home, ".config/opencode/commands/rbx/look.md")));
    assert.ok(existsSync(join(an.home, ".agents/skills/rbxkit/SKILL.md")));
    assert.ok(!existsSync(join(an.home, ".claude/skills")));
    const near = await an.go("--assistant=cursr");
    assert.equal(near.code, 2);
    assert.match(near.text, /Did you mean cursor\?/);
    assert.match((await an.go("--assistant")).text, /needs a name/);
    assert.match((await an.go("--yes", "--colour")).text, /no option --colour/);
  });

  test("--project writes only into that folder", async (t) => {
    const an = person(t), before = all(an.home);
    mkdirSync(join(an.base, "my game"));
    const { code, text } = await an.go("--project", "my game", "--yes");
    assert.equal(code, 0);
    assert.match(text, /my game.\.claude.skills/);
    for (const file of SKILLS) assert.ok(existsSync(join(an.base, "my game", file)), file);
    assert.deepEqual(all(an.home), before);
    assert.match((await an.go("list", "--project", "my game")).text, /1\.0\.0/);
    await an.go("uninstall", "--project", "my game");
    assert.deepEqual(all(join(an.base, "my game")), {});
    assert.equal((await an.go("--project", "nowhere", "--yes")).code, 2);
  });
});

describe("update", { concurrency: true }, () => {
  const twoVersions = (t, more = {}) => {
    const an = person(t);
    return { an, next: () => { smallKit(join(an.base, "next"), "1.1.0", { "references/world.md": "# World, better\n", "references/new.md": "# New\n", ...more }); rmSync(join(an.base, "next/references/old.md")); return { root: join(an.base, "next") }; } };
  };
  const kit = ".claude/skills/rbxkit";

  test("brings new files, renews old ones, removes what is gone", async (t) => {
    const { an, next } = twoVersions(t);
    await an.go("--yes");
    const { code, text } = await an.go("update", next());
    assert.equal(code, 0);
    assert.match(text, /RBXKit is now 1\.1\.0 for Claude Code/);
    assert.equal(read(an.home, kit, "references/world.md"), "# World, better\n");
    assert.ok(existsSync(join(an.home, kit, "references/new.md")));
    assert.ok(!existsSync(join(an.home, kit, "references/old.md")));
    assert.equal(JSON.parse(read(an.home, kit, "installed.json")).version, "1.1.0");
  });

  test("a changed file stays when the kit has no news for it, and still counts as changed later", async (t) => {
    const { an, next } = twoVersions(t);
    await an.go("--yes");
    writeFileSync(join(an.home, kit, "SKILL.md"), "my own router\n");
    writeFileSync(join(an.home, ".claude/commands/rbx.md"), "my own command\n");
    // The same version again: nothing to do, the change stays.
    assert.match((await an.go("--yes")).text, /already here/);
    const to = next();
    writeFileSync(join(to.root, "commands/rbx.md"), read(an.root, "commands/rbx.md"));
    const { text } = await an.go("update", to);
    assert.equal(read(an.home, ".claude/commands/rbx.md"), "my own command\n");
    assert.match(text, /1 file that you changed stays as you made it/);
    assert.match((await an.go("list", to)).text, /changed by you[^]*commands\/rbx\.md/);
  });

  test("a file changed by both is kept aside, outside of the folders that assistants read", async (t) => {
    const { an, next } = twoVersions(t);
    await an.go("--yes");
    writeFileSync(join(an.home, kit, "references/world.md"), "my world notes\n");
    writeFileSync(join(an.home, kit, "references/old.md"), "my old notes\n");
    const { text } = await an.go("update", next());
    assert.match(text, /You had changed 2 files that are new in this version/);
    assert.equal(read(an.home, kit, "references/world.md"), "# World, better\n");
    const kept = Object.entries(all(join(an.home, ".rbxkit/kept"))).map(([path, data]) => [path.split("/").slice(1).join("/"), data]);
    assert.deepEqual(Object.fromEntries(kept), { "claude/skills/rbxkit/references/world.md": "my world notes\n", "claude/skills/rbxkit/references/old.md": "my old notes\n" });
  });

  test("files that the person added are never touched", async (t) => {
    const { an, next } = twoVersions(t);
    await an.go("--yes");
    put(an.home, { [`${kit}/references/mine.md`]: "mine\n", ".claude/skills/rbx-world/notes.md": "mine too\n" });
    await an.go("update", next());
    const { text } = await an.go("uninstall");
    assert.match(text, /2 files of your own stay/);
    assert.deepEqual(all(join(an.home, ".claude")), { "skills/rbx-world/notes.md": "mine too\n", "skills/rbxkit/references/mine.md": "mine\n" });
  });

  test("an older package does not push a newer kit back", async (t) => {
    const { an, next } = twoVersions(t);
    await an.go("--yes", next());
    const before = all(an.home), { text } = await an.go("--yes");
    assert.match(text, /lies RBXKit 1\.1\.0\. This package is the older 1\.0\.0/);
    assert.deepEqual(all(an.home), before);
    assert.deepEqual([newer("1.10.0", "1.9.9"), newer("1.0.0", "1.0.0"), newer(null, "0.1.0")], [1, 0, -1]);
  });

  test("update alone never adds a place", async (t) => {
    const an = person(t, { signs: [".claude", ".codex"] });
    assert.match((await an.go("update")).text, /not installed for any assistant here/);
    await an.go("--yes", "--assistant", "claude");
    await an.go("update");
    assert.ok(!existsSync(join(an.home, ".agents")));
    assert.match((await an.go("list")).text, /Codex is here too, without RBXKit/);
  });
});

describe("uninstall", { concurrency: true }, () => {
  test("leaves the home folder exactly as it was", async (t) => {
    const an = person(t, { signs: [".claude", ".codex", ".gemini/config", ".config/opencode"] });
    put(an.home, { ".claude/skills/other/SKILL.md": "other", ".claude/commands/mine.md": "mine", ".claude/settings.json": "{}", ".config/opencode/opencode.json": "{}" });
    const before = all(an.home);
    await an.go("--yes");
    assert.notDeepEqual(all(an.home), before);
    const { code, text } = await an.go("uninstall");
    assert.equal(code, 0);
    assert.match(text, /files removed from .*\.claude/);
    assert.deepEqual(all(an.home), before);
    assert.match((await an.go("uninstall")).text, /not installed for any assistant/);
  });

  test("a changed file is kept aside, loaded programs and the key are named and stay", async (t) => {
    const an = person(t);
    await an.go("--yes");
    put(an.home, { ".claude/commands/rbx.md": "changed\n", ".rbxkit/tools/lune-1/lune": "program", ".rbxkit/roblox-key.txt": "a key" });
    const { text } = await an.go("uninstall");
    assert.match(text, /1 file that you had changed is kept in/);
    assert.match(text, /programs that RBXKit loaded stay in/);
    assert.match(text, /Your Roblox key stays in/);
    assert.ok(!text.includes("a key"));
    assert.deepEqual(all(join(an.home, ".claude")), {});
    assert.equal(Object.values(all(join(an.home, ".rbxkit/kept")))[0], "changed\n");
  });

  test("without the written list nothing is removed", async (t) => {
    const an = person(t);
    await an.go("--yes");
    rmSync(join(an.home, ".claude/skills/rbxkit/installed.json"));
    const before = all(an.home), { text } = await an.go("uninstall");
    assert.match(text, /its written list is missing\. It was left alone/);
    assert.deepEqual(all(an.home), before);
    // The next run writes the list again, and then it works.
    await an.go("--yes");
    await an.go("uninstall");
    // Who made these two empty folders stood in the lost list, so they stay.
    assert.deepEqual(all(join(an.home, ".claude")), { "commands/": null, "skills/": null });
  });
});

describe("other people's files", { concurrency: true }, () => {
  test("a skill or command with the same name that is not from RBXKit is left alone and named", async (t) => {
    const an = person(t);
    put(an.home, { ".claude/skills/rbx-world/SKILL.md": "a skill of somebody else", ".claude/commands/rbx.md": "my own thing" });
    const { code, text } = await an.go("--yes");
    assert.equal(code, 0);
    assert.match(text, /rbx-world.SKILL\.md is not from RBXKit\. It was left alone/);
    assert.equal(read(an.home, ".claude/skills/rbx-world/SKILL.md"), "a skill of somebody else");
    assert.equal(read(an.home, ".claude/commands/rbx.md"), "my own thing");
    await an.go("uninstall");
    assert.deepEqual(all(join(an.home, ".claude")), { "skills/rbx-world/SKILL.md": "a skill of somebody else", "commands/rbx.md": "my own thing" });
  });

  test("a link to a checkout is never written through", async (t) => {
    const an = person(t), mine = smallKit(join(an.base, "checkout"), "0.9.0"), before = all(mine);
    mkdirSync(join(an.home, ".claude/skills"), { recursive: true });
    try { symlinkSync(mine, join(an.home, ".claude/skills/rbxkit"), "junction"); } catch (error) { if (error.code === "EPERM") return t.skip("this computer does not allow links"); throw error; }
    const { text } = await an.go("--yes");
    assert.match(text, /is a link to .*checkout\. It was left alone/);
    await an.go("uninstall");
    assert.deepEqual(all(mine), before);
  });

  test("a link deeper inside, or one that came after the installation, is left alone too", async (t) => {
    const an = person(t), notes = join(an.base, "notes"), checkout = smallKit(join(an.base, "checkout"));
    put(notes, { "world.md": "notes of the person" });
    await an.go("--yes");
    rmSync(join(an.home, ".claude/skills/rbxkit/references"), { recursive: true });
    rmSync(join(an.home, ".claude/skills/rbx-world"), { recursive: true });
    try { symlinkSync(notes, join(an.home, ".claude/skills/rbxkit/references"), "junction"); } catch (error) { if (error.code === "EPERM") return t.skip("this computer does not allow links"); throw error; }
    symlinkSync(join(checkout, "skills/rbx-world"), join(an.home, ".claude/skills/rbx-world"), "junction"); // the very same file as the one of the kit
    const before = all(checkout), { code, text } = await an.go("--yes");
    assert.equal(code, 0);
    assert.doesNotMatch(text, /is not from RBXKit/);
    await an.go("uninstall");
    assert.deepEqual([all(notes), all(checkout)], [{ "world.md": "notes of the person" }, before]);
  });

  test("two assistants whose folders are the same one get the kit once", async (t) => {
    const an = person(t, { signs: [".claude/skills", ".codex"] });
    try { symlinkSync(join(an.home, ".claude"), join(an.home, ".agents"), "junction"); } catch (error) { if (error.code === "EPERM") return t.skip("this computer does not allow links"); throw error; }
    const { text } = await an.go("--yes");
    assert.equal(text.match(/^ .*skills .*for /gm).length, 1);
    await an.go("uninstall");
    assert.deepEqual(all(join(an.home, ".claude")), { "skills/": null });
  });
});

test("sudo is refused only where it does harm", { skip: process.platform === "win32" && "Windows has no sudo of this kind" }, async (t) => {
  const an = person(t, { signs: [], env: { SUDO_USER: "an" }, user: 0 }), before = all(an.home);
  assert.match((await an.go("--yes")).text, /without sudo/);
  assert.deepEqual(all(an.home), before);
  mkdirSync(join(an.home, ".claude"));
  assert.equal((await an.go("--yes")).code, process.getuid() === 0 ? 0 : 1); // the home folder belongs to whoever runs this test
});

test("words of the kit go to the kit, also behind --project", async (t) => {
  const an = person(t), written = [], write = process.stdout.write;
  process.stdout.write = (text) => (written.push(String(text)), true);
  let codes;
  try { codes = [(await an.go("doctor", "--help")).code, (await an.go("--project", an.base, "doctor", "--help")).code]; } finally { process.stdout.write = write; }
  assert.deepEqual(codes, [0, 0]);
  assert.equal(written.join("").match(/rbx doctor --fix/g)?.length >= 2, true, written.join(""));
});

test("the small kit follows the rules of the real package", (t) => {
  const an = person(t);
  const files = packageFiles(an.root);
  assert.ok(files.includes("template/tests/rules.test.luau") && files.includes("npm/lib/main.mjs"));
  for (const path of ["tests/a.test.mjs", "site/index.html", "games/island/out/island.rbxl", "scripts/check-kit.mjs"]) assert.ok(!files.includes(path), path);
  renameSync(join(an.root, "template/gitignore"), join(an.root, "template/.gitignore"));
  assert.ok(!packageFiles(an.root).includes("template/.gitignore"), "npm leaves this name out, so the list has to as well");
});
