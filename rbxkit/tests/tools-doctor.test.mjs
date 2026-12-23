// rbx doctor: finds Studio in the places where Windows and macOS keep it, says what is missing, and never claims what it cannot know.
import assert from "node:assert/strict";
import { mkdirSync, utimesSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { describe, test } from "node:test";
import { findStudio } from "../scripts/lib/core/studio.mjs";
import { systemOf } from "../scripts/lib/core/tools.mjs";
import { KIT, missing, rbx, room, smallProject } from "./tools-lib.mjs";

const put = (path, age = 0) => { mkdirSync(dirname(path), { recursive: true }); writeFileSync(path, "x"); const at = new Date(Date.now() - age * 86400e3); utimesSync(path, at, at); };

describe("doctor", { concurrency: 3 }, () => {
  test("Studio on Windows: the newest version counts, a special letter in the user name is named", (t) => {
    const home = room(t), local = join(home, "AppData", "Local"), roblox = join(local, "Roblox"), look = () => findStudio({ platform: "win32", vars: { LOCALAPPDATA: local }, home });
    assert.deepEqual(look(), { possible: true, installed: false, trouble: [] });
    put(join(roblox, "Versions", "version-old", "RobloxStudioBeta.exe"), 30);
    assert.match(look().trouble[0].say, /too old/, "without its server for assistants");
    put(join(roblox, "Versions", "version-player", "RobloxPlayerBeta.exe"));
    put(join(roblox, "Versions", "version-new", "RobloxStudioBeta.exe"));
    put(join(roblox, "Versions", "version-new", "StudioMCP.exe"));
    const found = look();
    assert.equal(found.version, "version-new");
    assert.ok(found.server.endsWith("StudioMCP.exe"));
    assert.match(found.trouble[0].say, /space or a special letter/);
    assert.ok(found.trouble[0].do.includes(found.server), "the way around is a whole command");
  });

  test("Studio on macOS, and Linux where there is none", (t) => {
    const home = room(t), app = join(home, "Applications", "RobloxStudio.app", "Contents");
    put(join(app, "MacOS", "RobloxStudio")); put(join(app, "MacOS", "StudioMCP"));
    writeFileSync(join(app, "Info.plist"), "<plist><dict><key>CFBundleShortVersionString</key>\n\t<string>0.751.0.7510663</string></dict></plist>");
    const found = findStudio({ platform: "darwin", vars: {}, home });
    assert.equal(found.version, "0.751.0.7510663");
    assert.deepEqual(found.trouble, []);
    assert.equal(findStudio({ platform: "linux", vars: {}, home }).possible, false);
  });

  test("the right files for each kind of computer", () => {
    assert.equal(systemOf({ platform: "win32", arch: "x64" }), "win-x64");
    assert.equal(systemOf({ platform: "darwin", arch: "x64", cpu: "Apple M3" }), "mac-arm64", "an Intel Node on an Apple chip");
    assert.equal(systemOf({ platform: "darwin", arch: "x64", cpu: "Intel(R) Core(TM) i7" }), "mac-x64");
    assert.equal(systemOf({ platform: "linux", arch: "ia32" }), null);
    assert.equal(systemOf({ platform: "freebsd", arch: "x64" }), null);
  });

  test("without any tool it says what is missing, how large it is and the one command", async (t) => {
    const home = room(t), end = await rbx(home, ["doctor"], { vars: { RBXKIT_TOOLS: "", RBXKIT_HOME: join(home, "kit") } });
    assert.equal(end.code, 1);
    assert.equal(end.json.next, "rbx doctor --fix");
    const bad = end.json.rows.filter((row) => row.state === "bad").map((row) => row.name);
    for (const name of ["lune", "rojo", "luau-lsp"]) assert.ok(bad.includes(name), name);
    assert.ok(end.json.optional.includes("r-engine"), "helpers made by others are only offered");
    assert.ok(!bad.includes("r-engine"));
    for (const row of end.json.rows) assert.match(row.state, /^(ok|bad|look|skipped)$/);
    const text = (await rbx(home, ["doctor"], { text: true, vars: { RBXKIT_TOOLS: "", RBXKIT_HOME: join(home, "kit") } })).out;
    assert.match(text, /Missing: .*Lune.*Next: rbx doctor --fix \([\d.]+ MB from their official pages, checksums are compared\)/);
    assert.match((await rbx(home, ["doctor", "--fix", "--with", "nonsense"])).json.error, /does not know a tool called "nonsense"/);
  });

  test("the place: not made yet, fits, older than the files, saved in Studio, still open with the old version", { skip: missing("lune", "rojo") }, async (t) => {
    const root = smallProject(t), row = async (name = "place") => (await rbx(root, ["doctor"])).json.rows.find((one) => one.name === name), place = join(root, "out", "nha-nho.rbxl");
    assert.match((await row()).say, /not made yet/);
    await rbx(root, ["make"]);
    assert.equal((await row()).state, "ok");
    put(`${place}.lock`, 1);
    assert.match((await row("open-place")).say, /older version/);
    writeFileSync(join(root, "src/ReplicatedStorage/Shared/Sizes.luau"), "--!strict\nreturn { house = 30 }\n");
    assert.match((await row()).say, /older than the files/);
    writeFileSync(place, "saved in Studio");
    assert.match((await row()).say, /probably Studio/);
  });

  test("the tool list is complete and points only to official release pages", async () => {
    const { tools } = JSON.parse((await import("node:fs")).readFileSync(join(KIT, "data", "tools.json"), "utf8"));
    for (const [name, tool] of Object.entries(tools)) {
      for (const field of ["version", "title", "does", "licence", "home", "needed"]) assert.ok(tool[field], `${name}: ${field}`);
      assert.ok(Object.keys(tool.files).length > 0, name);
      for (const [system, file] of Object.entries(tool.files)) {
        assert.match(file.url, /^https:\/\/(github\.com\/[\w.-]+\/[\w.-]+\/(releases\/download|archive)\/|raw\.githubusercontent\.com\/|codeload\.github\.com\/)/, `${name} ${system}`);
        assert.doesNotMatch(file.url, /\/latest\/|\/(main|master)(\/|\.)/, "a fixed version, never the newest");
        assert.match(file.sha256, /^[0-9a-f]{64}$/, `${name} ${system}`);
        assert.ok(file.size > 1000, `${name} ${system}`);
      }
      if (tool.needed === "always" && !tool.files.any) for (const system of ["win-x64", "mac-arm64", "linux-x64"]) assert.ok(tool.files[system] || Object.values(tools).some((other) => other.needed === "instead" && tool.instead && other.files[system]), `${name} for ${system}`);
    }
  });
});
