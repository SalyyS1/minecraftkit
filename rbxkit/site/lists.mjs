// Everything the site lists comes from here, and here everything comes from the kit's own files. Nothing is typed in twice.
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export const SITE = dirname(fileURLToPath(import.meta.url)), KIT = resolve(SITE, "..");
const read = (...path) => readFileSync(join(KIT, ...path), "utf8"), json = (...path) => JSON.parse(read(...path));
const files = (folder, more = "") => readdirSync(join(KIT, folder, more), { withFileTypes: true }).flatMap((f) => (f.isDirectory() ? files(folder, join(more, f.name)) : [join(folder, more, f.name)]));
const cells = (line) => line.slice(1, -1).split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));

// Tables "| Rule | What it means | Repair |" of references/checks.md, by heading.
function checks() {
  const out = []; let now = null, table = false;
  for (const line of read("references", "checks.md").split("\n")) {
    const head = /^## (.+)$/.exec(line);
    if (head) { now = { title: head[1], rows: [] }; table = false; out.push(now); continue; }
    if (!now) continue;
    if (/^\| Rule \|/.test(line)) { table = true; continue; }
    if (!line.startsWith("|")) { table = false; continue; }
    if (table && !/^\|[\s|:-]+\|$/.test(line)) { const [rule, means, repair] = cells(line); now.rows.push({ id: rule.replace(/`/g, ""), means, repair: repair ?? "" }); }
  }
  return out.filter((c) => c.rows.length);
}

// The pieces of the world with their sizes: rbx parts --world --json, kept by site/prepare.mjs because Lune has to run for it.
function world() { const made = join(SITE, "ready", "pieces.json"); return existsSync(made) ? JSON.parse(readFileSync(made, "utf8")) : { pieces: [], plans: [] }; }

// Every module of a game: its head line, what the head says about its use, and the functions it gives.
function parts() {
  const list = files("core").filter((f) => f.endsWith(".luau") && !f.endsWith(".test.luau") && !f.includes("Libraries")).map((path) => {
    const file = path.replaceAll("\\", "/"), text = read(path), m = /^-- @part ([\w/-]+) \| (.+?) \| needs ?(.*)$/m.exec(text); if (!m) return null;
    const lines = text.split("\n"), at = lines.findIndex((l) => l.startsWith("-- @part")), head = [];
    for (const line of lines.slice(at + 1)) { if (!line.startsWith("--")) break; head.push(line.replace(/^-- ?/, "")); }
    const gives = [...text.matchAll(/^function (\w+)[.:](\w+)\((.*?)\)/gm)].filter(([, , name]) => !name.startsWith("_")).map(([, , name, args]) => `${name}(${args.replace(/\s+/g, " ")})`);
    const server = file.includes("ServerScriptService"), inner = /Kit\/Client\/(\w+)\//.exec(file)?.[1], client = file.includes("Kit/Client/");
    return { id: m[1], say: m[2], needs: m[3].split(",").map((s) => s.trim()).filter((s) => s && s !== "nothing"), file, side: server ? "server" : client ? "client" : "both", folder: server ? "Server" : inner ? `Client/${inner}` : client ? "Client" : "Shared", use: head.join("\n").replace(/^\n+|\s+$/g, ""), gives: [...new Set(gives)], lines: lines.length };
  });
  return list.filter(Boolean).sort((a, b) => a.id.localeCompare(b.id));
}

let kept;
export function kitLists() {
  if (kept) return kept;
  const learn = (name) => JSON.parse(readFileSync(join(SITE, "learn", name), "utf8")), rules = json("data", "platform-rules.json"), plan = json("data", "day-plan.json"), tools = json("data", "tools.json"), studio = json("data", "studio-tools.json"), players = json("data", "players.json"), sounds = json("data", "sounds.json"), effects = json("data", "effects.json"), films = learn("films.json"), works = learn("works.json");
  const good = (h) => /^(first|second) choice|^learn from/i.test(h.verdict);
  kept = {
    kit: json("kit.json"), pack: json("package.json"), ...world(), parts: parts(), checks: checks(),
    moods: json("data", "moods.json").moods, effects: effects.effects, limits: effects.limits, sounds: sounds.sounds, soundGroups: sounds.groups, motions: json("data", "motions.json").motions, figures: json("data", "figures.json").figures,
    styles: ["sunny", "island", "hearth", "lantern", "neon", "orbit"].map((id) => ({ ...json("styles", id, "world.json"), ui: json("styles", id, "ui.json") })),
    rules: rules.rules, sure: rules.sure, open: rules.open, rulesRead: rules.read,
    kinds: json("data", "kinds.json").kinds, stations: plan.stations, days: plan.days, sizes: plan.sizes, ideaQuestions: plan.questions,
    players: [players.newcomer, ...players.players, ...(players.friends ?? []), players.cheater],
    studio: studio.tools, studioState: studio.state, tools: Object.entries(tools.tools).map(([id, t]) => ({ id, ...t })), toolsRead: tools.read, free: json("data", "free-things.json").list,
    creatures: json("data", "creatures.json").creatures.map(({ id, title, say, height }) => ({ id, title, say, height })),
    films: films.films, filmsRead: films.read, works: works.works, helpers: works.helpers.filter(good),
    references: files("references").filter((f) => f.endsWith(".md")).map((file) => ({ file, text: read(file) })), credits: read("CREDITS.md"),
  };
  return kept;
}

// Which piece belongs to which drawer of the catalogue: by the file of the world kit it is made in, with a few exceptions.
const DRAWERS = { city: "city", fronts: "city", station: "space", shells: "space", obby: "jump", show: "jump", timber: "homes", houses: "homes", stronghold: "castle", castle: "castle", market: "things", props: "things", water: "water", lamps: "light", far: "far", plants: "plants", people: "alive" };
const OTHERS = { "campfire": "light", "fireflies": "light", "bread-stall": "homes", "stall": "homes", "tent": "homes", "windmill": "homes", "clock-tower": "homes", "tiled-well": "homes", "well": "homes", "potling": "alive", "service-bot": "alive", "rover": "space", "fence": "things", "garden-tree": "plants", "garden-beds": "plants", "pumpkin": "plants", "pumpkin-patch": "plants", "arm-lamp": "light", "birds": "alive", "lighthouse": "homes", "sky-lanterns": "light", "food-stand": "city", "crystal": "plants", "treasure": "jump", "stairs": "castle", "statue": "castle", "fountain": "castle" };
export function families() {
  const out = {}; for (const file of files(join("world", "pieces"))) for (const m of read(file).matchAll(/^[A-Z]\w+(?:\.(\w+)|\["([\w-]+)"\]) = /gm)) out[m[1] ?? m[2]] ??= DRAWERS[file.replaceAll("\\", "/").split("/").pop().replace(".luau", "")] ?? "things";
  return { ...out, ...OTHERS };
}
