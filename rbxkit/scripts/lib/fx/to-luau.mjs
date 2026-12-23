// Turns the tables in data/ into Luau modules that a game can read: core/ReplicatedStorage/Kit/Client/Lists/*.luau
//   node scripts/lib/fx/to-luau.mjs           writes them        node scripts/lib/fx/to-luau.mjs --check   only says whether they are up to date
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { ADDRESS, PICTURES } from "./pictures.mjs";

const KIT = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const SKIP = new Set(["stage", "moments", "see", "use", "about", "group"]); // only for people and for the preview

// A value as Luau. Short lists stay in one line; long tables get a line per entry.
export function luau(value, { skip = new Set(), depth = 0, lines = 0 } = {}) {
  if (value === null || value === undefined) return "nil";
  if (typeof value === "number") return Number.isFinite(value) ? String(Math.round(value * 1e5) / 1e5) : "nil";
  if (typeof value === "boolean") return String(value);
  if (typeof value === "string") return JSON.stringify(value).replace(/\\u([0-9a-f]{4})/g, "\\u{$1}");
  const deeper = { skip, depth: depth + 1, lines };
  const inside = Array.isArray(value)
    ? value.map((one) => luau(one, deeper))
    : Object.entries(value).filter(([key, one]) => !skip.has(key) && one !== undefined).map(([key, one]) => `${/^[A-Za-z_]\w*$/.test(key) && !WORDS.has(key) ? key : `[${JSON.stringify(key)}]`} = ${luau(one, deeper)}`);
  if (inside.length === 0) return "{}";
  if (depth < lines) return `{\n${"\t".repeat(depth + 1)}${inside.join(`,\n${"\t".repeat(depth + 1)}`)},\n${"\t".repeat(depth)}}`;
  return `{ ${inside.join(", ")} }`;
}
const WORDS = new Set("and break do else elseif end false for function if in local nil not or repeat return then true until while continue".split(" "));

const head = (file, what, command) => `--!strict\n-- ${what}\n-- Made from rbxkit/data/${file} by ${command}. Change the table there, not here.\n`;
const read = (kit, name) => JSON.parse(readFileSync(join(kit, "data", name), "utf8"));

export function modules(kit = KIT) {
  const made = {};
  const fx = read(kit, "effects.json");
  const list = Object.fromEntries(fx.effects.map(({ id, ...rest }) => [id, rest]));
  made.Effects = head("effects.json", "Every effect of the kit as data. Effects plays them; the order of the names is also their number in messages.", '"rbx effects --write"') +
    `return {\n\tpictures = ${luau(Object.fromEntries(Object.entries(PICTURES).map(([name, { file, fill }]) => [name, { Texture: ADDRESS + file, fill }])), { depth: 1, lines: 2 })},\n\tnames = ${luau(Object.keys(list).sort())},\n\teffects = ${luau(list, { skip: SKIP, depth: 1, lines: 2 })},\n} :: { pictures: { [string]: { Texture: string, fill: number } }, names: { string }, effects: { [string]: any } }\n`;
  if (existsSync(join(kit, "data", "sounds.json"))) {
    const { sounds, groups } = read(kit, "sounds.json"), quiet = new Set(["use", "about", "variants", "made"]);
    const short = sounds.map(({ id, store, ...rest }) => [id, { ...rest, store: store?.map(([number]) => number) }]);
    made.Sounds = head("sounds.json", "Every sound of the kit as data. Sounds plays them; what each one is for stands in the table.", '"rbx sounds --write"') +
      `return {\n\tgroups = ${luau(groups, { skip: quiet, depth: 1, lines: 2 })},\n\tsounds = ${luau(Object.fromEntries(short), { skip: quiet, depth: 1, lines: 2 })},\n} :: { groups: { any }, sounds: { [string]: any } }\n`;
  }
  if (existsSync(join(kit, "data", "motions.json"))) {
    const { motions, joints } = read(kit, "motions.json");
    made.Motions = head("motions.json", "Every motion of the kit as data. Motion plays them.", '"rbx effects --write"') +
      `return {\n\tjoints = ${luau(joints, { depth: 1, lines: 2 })},\n\tmotions = ${luau(Object.fromEntries(motions.map(({ id, ...rest }) => [id, rest])), { skip: SKIP, depth: 1, lines: 2 })},\n} :: { [string]: { [string]: any } }\n`;
  }
  if (existsSync(join(kit, "data", "figures.json"))) {
    const { figures } = read(kit, "figures.json");
    made.Figures = head("figures.json", "Pets and small creatures as shapes. Figures builds them.", '"rbx effects --write"') +
      `return ${luau(Object.fromEntries(figures.map(({ id, ...rest }) => [id, rest])), { skip: SKIP, depth: 0, lines: 2 })} :: { [string]: any }\n`;
  }
  if (existsSync(join(kit, "data", "creatures.json"))) {
    const { creatures } = read(kit, "creatures.json"), quiet = new Set(["say", "game", "story"]);
    made.Creatures = head("creatures.json", "The creatures of the kit and things to hold: pieces, joints, poses. Kit/Creatures builds them.", '"rbx effects --write"') +
      `return ${luau(Object.fromEntries(creatures.map(({ id, ...rest }) => [id, rest])), { skip: quiet, depth: 0, lines: 2 })} :: { [string]: any }\n`;
  }
  if (existsSync(join(kit, "data", "people.json"))) {
    const { people, bodies, animations, pictures } = read(kit, "people.json"), quiet = new Set(["picture", "job", "story", "say"]);
    made.People = head("people.json", "People that Kit/People can dress and place.", '"rbx effects --write"') +
      `return ${luau({ pictures, bodies, animations, people }, { skip: quiet, depth: 0, lines: 2 })} :: { [string]: any }\n`;
  }
  if (existsSync(join(kit, "data", "pictures.json"))) { // only what is uploaded: the rest is no use to a game
    const { numbers, icons } = read(kit, "pictures.json"), given = Object.entries(numbers).filter(([, number]) => number);
    made.Pictures = head("pictures.json", "Numbers of the uploaded pictures for screens. Pictures hands them out.", '"rbx effects --write"') +
      `return ${luau({ pictures: Object.fromEntries(given.map(([name, number]) => [name, `rbxassetid://${number}`])), icons: Object.fromEntries(Object.entries(icons).filter(([style]) => numbers[`icons/${style}`])) }, { depth: 0, lines: 2 })} :: { pictures: { [string]: string }, icons: { [string]: { [string]: { number } } } }\n`;
  }
  if (existsSync(join(kit, "data", "feel.json"))) {
    const { moments } = read(kit, "feel.json");
    made.Moments = head("feel.json", "The answers to the most frequent actions as data. Feel.moment plays them.", '"rbx effects --write"') +
      `return ${luau(Object.fromEntries(moments.map(({ id, ...rest }) => [id, rest])), { skip: SKIP, depth: 0, lines: 1 })} :: { [string]: any }\n`;
  }
  return made;
}

export function writeModules(kit = KIT, { check = false } = {}) {
  const folder = join(kit, "core", "ReplicatedStorage", "Kit", "Client", "Lists"), old = [];
  mkdirSync(folder, { recursive: true });
  for (const [name, text] of Object.entries(modules(kit))) {
    const file = join(folder, `${name}.luau`);
    if (existsSync(file) && readFileSync(file, "utf8") === text) continue;
    old.push(name);
    if (!check) writeFileSync(file, text);
  }
  return old;
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const check = process.argv.includes("--check"), old = writeModules(KIT, { check });
  console.log(old.length === 0 ? "The lists are up to date." : check ? `Out of date: ${old.join(", ")}. Run: node scripts/lib/fx/to-luau.mjs` : `Written: ${old.join(", ")}.`);
  if (check && old.length) process.exitCode = 1;
}
