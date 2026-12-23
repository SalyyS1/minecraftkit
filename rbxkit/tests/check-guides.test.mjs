// The guides of rbx check may not name anything that does not exist: names of the engine, rules, commands, numbers.
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { about } from "../scripts/lib/check/about.mjs";
import { CHECKS, GROUPS, RULES } from "../scripts/lib/check/rules.mjs";
import { parse } from "../scripts/lib/check/luau/parse.mjs";
import { KIT, api } from "./check-lib.mjs";

const read = (file) => readFileSync(join(KIT, file), "utf8");
const GUIDES = ["checks", "performance", "luau-now"].map((name) => ({ name, text: read(`references/${name}.md`) }));
const quoted = (text) => [...text.matchAll(/`([^`\n]+)`/g)].map((m) => m[1]);

test("every name of the engine in the guides exists", () => {
  const wrong = [];
  let seen = 0;
  for (const { name, text } of GUIDES) for (const word of quoted(text)) {
    const plain = word.replace(/\(.*\)$/, "");
    const dotted = /^([A-Z]\w+)[.:]([A-Z]\w+)$/.exec(plain), item = /Enum\.\w+\.\w+/.exec(word)?.[0];
    if (item) { seen++; if (!about(api, item).found) wrong.push(`${name}: ${item}`); }
    // Kit, Part.Colour (shown as a mistake) and modules of the kit are no classes
    else if (dotted && api.has(dotted[1]) && dotted[2] !== "Colour") { seen++; if (!about(api, plain).found) wrong.push(`${name}: ${plain}`); }
  }
  assert.deepEqual(wrong, []);
  assert.ok(seen > 20, `only ${seen} names were looked at`);
});

test("the Luau in the guides can be read", () => {
  const wrong = [];
  for (const { name, text } of GUIDES) for (const word of quoted(text)) {
    if (!/^(local |for |while |if .* then |repeat |[A-Z]\w*[.:]\w+[({].*[)}]$|part\.|script\.)/.test(word) || /\.\.\.|^(if|while) local/.test(word)) continue;
    const code = /^(for|if|while) .*(do|then)$/.test(word) ? `${word} end` : /^if .* then .* else /.test(word) && !/ end$/.test(word) ? `print(${word})` : /^\w+\.\w+$/.test(word) ? `print(${word})` : word;
    try { parse(code); } catch (error) { wrong.push(`${name}: ${word} (${error.message})`); }
  }
  assert.deepEqual(wrong, []);
});

test("commands, groups, rules and files in the guides exist", () => {
  const command = read("scripts/commands/check.mjs"), known = new Set([...GROUPS, ...CHECKS.map((check) => check.name)]);
  for (const { name, text } of GUIDES) {
    for (const [, option] of text.matchAll(/rbx check --([a-z]+)/g)) assert.ok(command.includes(`"${option}"`) || option === "json", `${name}: rbx check --${option}`);
    for (const [, list] of text.matchAll(/--only ([a-z,]+)/g)) for (const one of list.split(",")) assert.ok(known.has(one), `${name}: --only ${one}`);
    for (const [, id] of text.matchAll(/rule `([\w-]+)`/g)) assert.ok(RULES[id], `${name}: rule ${id}`);
    for (const [, file] of text.matchAll(/`(data\/[\w./-]+\.json)`/g)) assert.ok(existsSync(join(KIT, file)), `${name}: ${file}`);
  }
});

test("the modules of the kit that the messages and guides name exist, with these functions", () => {
  const files = new Map();
  const walk = (folder) => { for (const entry of readdirSync(join(KIT, folder), { withFileTypes: true })) { const module = entry.name.replace(/\.luau$/, ""); if (entry.isDirectory()) walk(`${folder}/${entry.name}`); else files.set(module, `${files.get(module) ?? ""}\n${read(`${folder}/${entry.name}`)}`); } };
  walk("core");
  const said = [...GUIDES.flatMap(({ text }) => quoted(text)), ...Object.values(RULES).map((rule) => rule.do)].join("\n");
  const missing = [];
  for (const [, module, fn] of said.matchAll(/\b(PlayerData|Purchases|Trade|Loot|Policy|TextFilter|Format|Sounds|Effects|Start|UI|Net)\.(\w+)/g)) {
    if (!files.has(module)) missing.push(module);
    else if (!new RegExp(`\\b${fn}\\b`).test(files.get(module))) missing.push(`${module}.${fn}`);
  }
  assert.deepEqual([...new Set(missing)], []);
});

test("every limit and date carries link, day of reading and a sentence", () => {
  const limits = JSON.parse(read("data/limits.json")), day = /^20\d\d-\d\d-\d\d$/;
  for (const [id, one] of Object.entries(limits.limits)) {
    assert.match(one.link, /^https:\/\//, id);
    assert.match(one.read, day, id);
    assert.match(one.say, /[.]$/, id);
    assert.ok(["official", "announced", "staff", "compare"].includes(one.sure), `${id}: ${one.sure}`);
  }
  for (const one of limits.endings) {
    assert.ok(one.date === null || day.test(one.date), one.id);
    assert.match(one.link, /^https:\/\//, one.id);
    assert.match(one.read, day, one.id);
    assert.ok(one.say && one.do && one.what, one.id);
    // the names it looks for exist in the engine, else it would never speak
    for (const name of one.members ?? []) assert.ok(about(api, name).found, `${one.id}: ${name}`);
  }
  for (const [id, one] of Object.entries(limits.words.links)) assert.match(one.link, /^https:\/\//, id);
  for (const [id, one] of Object.entries(limits.own)) assert.ok(one.look && one.say && one.unit, id);
});

test("the list of the engine is whole, and the word list never corrects a right word", () => {
  assert.ok(Object.keys(api.raw).length > 900);
  assert.equal(api.member("Part", "CFrame").type, "CFrame");
  assert.ok(api.member("Part", "Position").marks.includes("x"), "Position is never read from a file");
  assert.equal(api.enums.Material.Neon, 288);
  const { typos } = JSON.parse(read("data/cheap-signs.json")).english, right = new Set(Object.values(typos).flatMap((text) => text.toLowerCase().split(" ")));
  assert.deepEqual(Object.keys(typos).filter((word) => right.has(word)), []);
});
