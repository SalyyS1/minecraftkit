// The guides and the heads of the modules for effects, sound, feel, motion and input name only what exists, and leave nothing out.
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

const KIT = resolve(dirname(fileURLToPath(import.meta.url)), ".."), read = (file) => readFileSync(join(KIT, file), "utf8"), CLIENT = "core/ReplicatedStorage/Kit/Client/";
const GUIDES = Object.fromEntries(["effects", "sound", "feel", "motion-and-characters", "input"].map((name) => [name, read(`references/${name}.md`)]));
const MODULES = Object.fromEntries(["Alive", "Ambient", "CameraMoves", "Clock", "Comfort", "Controls", "EffectParts", "Effects", "EffectsWire", "Feel", "Figures", "Footsteps", "Gaits", "Motion", "Sounds", "Sums"].map((name) => [name, read(`${CLIENT}${name}.luau`)]));
MODULES.EffectsRelay = read("core/ServerScriptService/Kit/EffectsRelay.luau");
MODULES.Creatures = read("core/ReplicatedStorage/Kit/Creatures.luau");
MODULES.People = read("core/ServerScriptService/Kit/People.luau");
MODULES.Bodies = read("core/ReplicatedStorage/Kit/Bodies.luau");
const list = (file, key) => new Set(JSON.parse(read(`data/${file}.json`))[key].map((one) => one.id));
const names = { effect: list("effects", "effects"), sound: list("sounds", "sounds"), moment: list("feel", "moments"), motion: list("motions", "motions"), figure: new Set([...list("figures", "figures"), ...list("creatures", "creatures")]) };
const poses = new Set();
for (const one of JSON.parse(read("data/creatures.json")).creatures) for (const pose of Object.keys(one.poses ?? {})) poses.add(pose), names.motion.add(pose); // a creature has poses of its own
const heads = Object.fromEntries(Object.entries(MODULES).map(([name, code]) => [name, code.split("\n").slice(0, 26).filter((line) => line.startsWith("--")).join("\n")]));
const texts = Object.entries(GUIDES).concat(Object.entries(heads).filter(([name]) => name !== "Bodies"));

test("functions in the guides and the heads exist in their module", () => {
  const wrong = [];
  let seen = 0;
  for (const [where, text] of texts) for (const [, module, name] of text.matchAll(/\b([A-Z]\w+)\.([a-z]\w*)\s*\(/g)) {
    if (!MODULES[module]) continue;
    seen++;
    const made = new RegExp(`function ${module}\\.${name}\\b|\\b${module}\\.${name}\\b[^\\n(]* = `);
    if (!made.test(MODULES[module])) wrong.push(`${where}: ${module}.${name}`);
  }
  assert.deepEqual(wrong, []);
  assert.ok(seen > 90, `only ${seen} were looked at`);
});

test("effects, sounds, moments, motions and figures in the examples exist", () => {
  const wrong = [], own = new Set(["bubble-hit", "roar"]), look = (kind, where, name) => { if (!names[kind].has(name) && !own.has(name)) wrong.push(`${where}: ${kind} "${name}"`); };
  for (const [where, text] of texts) {
    for (const [, name] of text.matchAll(/Effects(?:Relay|Wire)?\.(?:play|write)\("([^"]+)"/g)) look("effect", where, name);
    for (const [, name] of text.matchAll(/Sounds\.(?:play|music|place)\("([^"]+)"/g)) look("sound", where, name);
    for (const [, name] of text.matchAll(/Feel\.moment\("([^"]+)"/g)) look("moment", where, name);
    for (const [, name] of text.matchAll(/(?::(?:play|hold)|hitAt)\("([^"]+)"/g)) look("motion", where, name);
    for (const [, name] of text.matchAll(/Figures\.(?:make|pet)\("([^"]+)"/g)) look("figure", where, name);
  }
  assert.deepEqual(wrong, []);
});

test("the guides leave nothing out", () => {
  const missing = (kind, guide) => [...names[kind]].filter((name) => !GUIDES[guide].includes(`\`${name}\``));
  assert.deepEqual(missing("effect", "effects"), []);
  assert.deepEqual(missing("moment", "feel"), []);
  assert.deepEqual(missing("motion", "motion-and-characters").filter((name) => !["walk", "run"].includes(name) && !poses.has(name)), []);
  assert.deepEqual(missing("figure", "motion-and-characters"), []);
});

test("each module says in line 2 what it is, and what it needs exists", () => {
  for (const [name, code] of Object.entries(MODULES)) {
    const [first, second] = code.split("\n"), head = /^-- @part ([\w-]+) \| ([^|]{20,}) \| needs ?([^|]*)$/.exec(second);
    assert.equal(first, "--!strict", name);
    assert.ok(head, `${name}: ${second}`);
    if (name === "Bodies") continue;
    const needs = head[3].split(", ").filter(Boolean);
    for (const need of needs) assert.ok(need === "net" || Object.keys(MODULES).some((other) => other.toLowerCase() === need), `${name} needs ${need}`);
    for (const [, other] of code.matchAll(/require\("(?:\.\/|@game\/ReplicatedStorage\/Kit\/Client\/)(\w+)"\)/g)) assert.ok(needs.includes(other.toLowerCase()), `${name} uses ${other} but does not say so in line 2`);
  }
});

test("guides are short, plain, and carry a day for what Roblox decides", () => {
  for (const [name, text] of Object.entries(GUIDES)) {
    assert.ok(text.length < 12000, `${name}: ${text.length} letters`);
    assert.doesNotMatch(text, /[\u{1F300}-\u{1FAFF}\u2014\u2013]/u, `${name}: emoji or long dashes`);
    for (const [link] of text.matchAll(/\]\(https:\/\/(?:create|devforum)\.roblox\.com[^)]*\)[^|\n]{0,40}/g)) assert.match(link, /20\d\d-\d\d-\d\d/, `${name}: ${link} has no day`);
    for (const [, file] of text.matchAll(/`((?:data|references)\/[\w./-]+)`/g)) assert.ok(existsSync(join(KIT, file)), `${name}: ${file}`);
    for (const [, file] of text.matchAll(/`([\w-]+\.md)`/g)) assert.ok(existsSync(join(KIT, "references", file)), `${name}: ${file}`);
  }
});
