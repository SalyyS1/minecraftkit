// The router, the short skills and the slash commands fit together: every skill is named, every reference is reached from somewhere,
// every Luau example uses functions that exist, and the two promises they make about the command itself hold.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { head } from "../npm/check/kit.mjs";

const KIT = resolve(dirname(fileURLToPath(import.meta.url)), ".."), read = (file) => readFileSync(join(KIT, file), "utf8");
const router = read("SKILL.md"), names = readdirSync(join(KIT, "skills")).sort();
const skills = names.map((name) => ({ name, text: read(`skills/${name}/SKILL.md`) }));
const commands = ["commands/rbx.md", ...readdirSync(join(KIT, "commands/rbx")).map((file) => `commands/rbx/${file}`)].map(read);

test("the router names every skill, and nobody names one that does not exist", () => {
  for (const name of names) assert.ok(router.includes(`\`${name}\``), `SKILL.md does not name ${name}`);
  const texts = [router, ...skills.map(({ text }) => text), ...commands, ...readdirSync(join(KIT, "references")).map((file) => read(`references/${file}`))];
  const wrong = texts.flatMap((text) => [...text.matchAll(/\brbx-(world|features|screens|feel|fix|money|release|grow|studio|[a-z]+)\b(?=`|:|\.| )/g)].map(([word]) => word)).filter((word) => !names.includes(word));
  assert.deepEqual([...new Set(wrong)], []);
});

test("they stay short, and every description says that it is about Roblox", () => {
  assert.ok(router.split("\n").length < 180, "SKILL.md is read whole each time: under 180 lines");
  for (const { name, text } of skills) assert.ok(text.split("\n").length < 120, `${name}: under 120 lines`);
  for (const { name, text } of [{ name: "rbxkit", text: router }, ...skills]) {
    const { description } = head(text);
    assert.match(description.slice(0, 12), /^Roblox/, name);
    assert.ok(description.length < 700, `${name}: ${description.length} letters, assistants cut long ones off`);
  }
});

test("every guide is reached from the router or from a skill, a rare one through a guide that is", () => {
  const all = [router, ...skills.map(({ text }) => text)].join("\n"), files = readdirSync(join(KIT, "references")), first = files.filter((file) => all.includes(`references/${file}`));
  const more = first.map((file) => read(`references/${file}`)).join("\n");
  assert.deepEqual(files.filter((file) => !first.includes(file) && !more.includes(`references/${file}`)), []);
  assert.deepEqual(files.filter((file) => !first.includes(file)), ["figma.md"], "only what most people never need may stand a step further away");
});

test("functions of the kit that skills and guides name exist", () => {
  const files = new Map();
  const walk = (folder) => { for (const one of readdirSync(join(KIT, folder), { withFileTypes: true })) if (one.isDirectory()) walk(`${folder}/${one.name}`); else files.set(one.name.replace(/\.luau$/, ""), `${files.get(one.name.replace(/\.luau$/, "")) ?? ""}${read(`${folder}/${one.name}`)}`); };
  walk("core");
  const guides = ["new-game", "server-core", "saving", "money", "safety", "rounds-and-players", "enemies-and-fights", "big-worlds", "play-tests"].map((name) => ({ name, text: read(`references/${name}.md`) })), wrong = [];
  let seen = 0;
  for (const { name, text } of [...guides, ...skills]) for (const [, module, entry] of text.matchAll(/\b([A-Z]\w+)\.([a-z]\w*)/g)) {
    if (!files.has(module) || entry === "luau") continue;
    seen++;
    if (!new RegExp(`\\b${module}\\.${entry}\\b`).test(files.get(module))) wrong.push(`${name}: ${module}.${entry}`);
  }
  assert.deepEqual(wrong, []);
  assert.ok(seen > 40, `only ${seen} were looked at`);
});

// Starts the command as an assistant does. With "early" the reader closes the line after the first piece, like "| head".
const rbx = (args, early = false) => new Promise((done) => {
  const child = spawn(process.execPath, [join(KIT, "scripts/rbx.mjs"), ...args], { stdio: ["ignore", "pipe", "pipe"] });
  let out = "", err = "";
  child.stdout.setEncoding("utf8").on("data", (piece) => { out += piece; if (early) child.stdout.destroy(); });
  child.stderr.setEncoding("utf8").on("data", (piece) => (err += piece));
  child.on("close", (code) => done({ code, out, err }));
});

test("rbx play --step --help explains the acts, rbx play --help the command", async () => {
  const [step, whole] = await Promise.all([rbx(["play", "--step", "--help"]), rbx(["play", "--help"])]);
  assert.match(step.out, /walk forward 10/);
  assert.doesNotMatch(whole.out, /walk forward 10/);
  assert.equal(step.code, 0);
});

test("a reader who closes the line early sees no error", async () => {
  const { err } = await rbx(["games", "--kinds"], true);
  assert.equal(err, "");
});
