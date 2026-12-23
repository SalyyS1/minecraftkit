// The way of a real person with the finished archive: a first installation on an empty computer, a game, an update over an older kit,
// taking everything away again. The home folder is a pretended one with a blank and Vietnamese letters in its path; on macOS it
// lies behind a link of the system, as everything for temporary files does there.
//   node npm/work/try-package.mjs rbxkit-1.0.0.tgz            without internet
//   node npm/work/try-package.mjs rbxkit-1.0.0.tgz --tools    also loads the outside tools, then makes and checks the game and looks at it
//   node npm/work/try-package.mjs rbxkit-1.0.0.tgz --engine   also loads the test engine and its sisters (GPL, about 80 MB), then plays the game
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join, parse, resolve } from "node:path";
import { unpack } from "../../scripts/lib/core/unpack.mjs";
import { KIT, findNpm, run } from "./npm.mjs";

const [file, ...more] = process.argv.slice(2), engine = more.includes("--engine"), tools = engine || more.includes("--tools");
if (!file || !existsSync(file)) { console.error("Which archive? node npm/work/try-package.mjs rbxkit-1.0.0.tgz [--tools | --engine]"); process.exit(2); }
const archive = resolve(file), version = JSON.parse(readFileSync(join(KIT, "kit.json"), "utf8")).version;
const base = mkdtempSync(join(tmpdir(), "rbxkit của Bé Ơi "));
const REAL = [".rbxkit", ".claude/skills/rbxkit", ".agents/skills/rbxkit"].map((path) => [path, existsSync(join(homedir(), path))]); // of whoever runs this

const all = (folder, front = "") => readdirSync(join(folder, front), { withFileTypes: true }).flatMap((row) => (row.isDirectory() ? all(folder, `${front}${row.name}/`) : [front + row.name])).sort();
const read = (...parts) => { try { return readFileSync(join(...parts), "utf8"); } catch { return null; } };

// A computer of its own. Every variable that names a home folder points into it, so nothing can reach the real one.
function person(name) {
  const home = join(base, name), { root } = parse(home), env = Object.assign({}, process.env);
  for (const variable of Object.keys(env)) if (/^(npm_|XDG_|CLAUDE|RBXKIT|SUDO_|LC_|NODE_OPTIONS)/i.test(variable)) delete env[variable];
  Object.assign(env, { HOME: home, USERPROFILE: home, HOMEDRIVE: root.slice(0, 2), HOMEPATH: home.slice(2), APPDATA: join(home, "AppData", "Roaming"), LOCALAPPDATA: join(home, "AppData", "Local"), LANG: "en_US.UTF-8", npm_config_cache: join(base, "npm"), npm_config_update_notifier: "false" });
  mkdirSync(join(home, ".claude"), { recursive: true });
  writeFileSync(join(home, ".claude", "settings.json"), "{}\n");
  mkdirSync(join(home, ".codex"));
  mkdirSync(join(home, "Documents"));
  const npx = (...args) => run(process.execPath, [findNpm(), "exec", "--yes", `--package=${archive}`, "--", "rbxkit", ...args], { cwd: join(home, "Documents"), env });
  const rbx = (args, cwd = join(home, "Documents")) => run(process.execPath, [join(home, ".claude/skills/rbxkit/scripts/rbx.mjs"), ...args], { cwd, env }); // the way an assistant starts it
  return { home, env, npx, rbx };
}

let bad = 0;
async function step(title, work, ...looks) {
  const end = await work, wrong = looks.filter(([, look]) => { try { return !look(end); } catch { return true; } }).map(([what]) => what);
  if (end.code !== 0) wrong.unshift(`exit code ${end.code}`);
  console.log(`${wrong.length === 0 ? "ok " : "BAD"} ${title}, ${end.seconds.toFixed(1)} s${wrong.length > 0 ? `: ${wrong.join("; ")}` : ""}`);
  if (wrong.length > 0) (bad += 1), console.log(end.text.trim().split("\n").slice(-25).map((line) => `      ${line}`).join("\n"));
  return wrong.length === 0;
}

const PLACES = [".claude/skills", ".agents/skills"];
const shorts = existsSync(join(KIT, "skills")) ? readdirSync(join(KIT, "skills"), { withFileTypes: true }).filter((row) => row.isDirectory()).map((row) => row.name) : [];
const complete = (home) => [
  ["the skill rbxkit is not the one of the archive", () => read(KIT, "SKILL.md") !== null && PLACES.every((place) => read(home, place, "rbxkit/SKILL.md") === read(KIT, "SKILL.md"))],
  ["a short skill is missing", () => shorts.length > 0 && PLACES.every((place) => shorts.every((name) => existsSync(join(home, place, name, "SKILL.md"))))],
  ["the command /rbx is missing", () => existsSync(join(home, ".claude/commands/rbx.md"))],
  ["the short skills lie inside of the main one too", () => !existsSync(join(home, ".claude/skills/rbxkit/skills"))],
];

// What remains after "uninstall", besides the games, the loaded programs and what the driver of the graphics card keeps for itself.
const leftover = (one, before) => {
  const rest = () => all(one.home).filter((path) => !/^(Documents\/(cho-noi|floating-market)|\.rbxkit|\.cache\/mesa_shader_cache\w*|AppData\/Local\/D3DSCache)\//.test(path) && !before.includes(path));
  return [["something of the person is gone", () => before.every((path) => existsSync(join(one.home, path)))], ["something stays behind", () => { const list = rest(); if (list.length > 0) console.log(`      stays behind: ${list.slice(0, 8).join(", ")}`); return list.length === 0; }]];
};

try {
  // 1. An empty computer.
  const an = person("Nguyễn An"), before = all(an.home), game = join(an.home, "Documents", "cho-noi");
  await step("first installation", an.npx("--yes"), ...complete(an.home), ["it does not end with the sentence for the assistant", ({ text }) => /Use RBXKit and .*\.$/.test(text.trim().split("\n").at(-1))]);
  await step("the same again", an.npx("--yes"), ["it does not see that everything is there", ({ text }) => /already here, complete/.test(text)]);
  await step("the command of the kit out of the package", an.npx("--version"), ["another version", ({ text }) => text.includes(version)]);
  await step("a new game", an.rbx(["new", "Chợ Nổi"]), ["the game is not there", () => existsSync(join(game, "rbxkit.json")) && read(game, "GAME.md").includes("Chợ Nổi")], ["the file .gitignore is missing", () => existsSync(join(game, ".gitignore"))]);
  if (tools) {
    // Games speak English first, and rbx check insists on it, so the game that is checked has an English name.
    const market = join(an.home, "Documents", "floating-market");
    await step("another game", an.rbx(["new", "Floating Market"]), ["the game is not there", () => existsSync(join(market, "rbxkit.json"))]);
    await step("the tools are loaded", an.rbx(["doctor", "--fix"]), ["they do not lie in the pretended home", () => readdirSync(join(an.home, ".rbxkit/tools")).length > 3]);
    await step("the game is made", an.rbx(["make"], market), ["there is no place file", () => statSync(join(market, "out/floating-market.rbxl")).size > 5000]);
    await step("the game is checked", an.rbx(["check"], market), ["a check did not run", ({ text }) => !/ skipped /.test(text)]);
    const picture = (path) => () => statSync(join(market, path)).size > 20_000;
    await step("pictures of the world", an.rbx(["look"], market), ["there is no sheet of pictures", picture("out/look/sheet.jpg")]);
    if (engine) await step("the test engine is loaded", an.rbx(["doctor", "--fix", "--with", "r-engine,r-object,r-interface"]));
    await step("the screens are measured", an.rbx(["screens"], market), ...(engine ? [["no picture was drawn", picture("out/screens/sheet-desktop.jpg")]] : []));
    // Exit code 1 is a verdict about the game, and other tests give that one. Here somebody has to walk and to get something.
    const verdict = (end) => (end.code === 1 ? { ...end, code: 0 } : end);
    if (engine) await step("a newcomer plays the game", an.rbx(["play", "--only", "start,newcomer"], market).then(verdict), ["nobody got a reward", ({ text }) => /After \d+ seconds the first reward/.test(text)], ["there is no page", () => existsSync(join(market, "out/play/index.html"))]);
    else await step("the game is played without the test engine", an.rbx(["play"], market).then(verdict), ["it does not say what was left out", ({ text }) => /doctor --fix --with r-engine/.test(text)]);
  }
  await step("taken away again", an.npx("uninstall"), ...leftover(an, before), ["the game is gone", () => existsSync(join(game, "rbxkit.json"))]);

  // 2. A computer with an older kit, in which the person changed one file and added another.
  const be = person("Bé Ơi"), old = join(base, "older"), kit = join(be.home, ".claude/skills/rbxkit");
  unpack(readFileSync(archive), old, { strip: 1 });
  for (const name of ["kit.json", "package.json"]) writeFileSync(join(old, name), read(old, name).replace(`"version": "${version}"`, '"version": "0.0.9"'));
  writeFileSync(join(old, "SKILL.md"), "an older skill rbxkit\n");
  mkdirSync(join(old, "references"), { recursive: true });
  writeFileSync(join(old, "references/gone.md"), "only in the older kit\n");
  await step("an older kit", run(process.execPath, [join(old, "npm/bin/rbxkit.mjs"), "--yes"], { cwd: be.home, env: be.env }), ["it is not there", () => existsSync(join(kit, "references/gone.md"))]);
  writeFileSync(join(kit, "SKILL.md"), "changed by the person\n");
  writeFileSync(join(kit, "mine.md"), "my own file\n");
  await step("update", be.npx("update"), ...complete(be.home), ["the old file is still there", () => !existsSync(join(kit, "references/gone.md"))], ["the person's own file is gone", () => read(kit, "mine.md") === "my own file\n"],
    ["the changed file was not kept", () => all(join(be.home, ".rbxkit/kept")).some((path) => read(be.home, ".rbxkit/kept", path) === "changed by the person\n")]);
  await step("list", be.npx("list"), ["the new version is not named", ({ text }) => text.includes(`${version}`) && !text.includes("0.0.9")]);
  await step("taken away, the own file stays", be.npx("uninstall"), ["other files", () => all(join(be.home, ".claude")).join() === "settings.json,skills/rbxkit/mine.md"]);
  for (const [path, was] of REAL) if (existsSync(join(homedir(), path)) !== was) (bad += 1), console.log(`BAD something was written into the real home folder: ${path}`);
} finally {
  rmSync(base, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
}
console.log(bad === 0 ? "Everything works." : `${bad} steps failed.`);
process.exitCode = bad === 0 ? 0 : 1;
