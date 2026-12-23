// Helpers of the tests check-*: a small clean game (files and a finished place), into which each test puts one mistake.
//   const found = await check(t, { files, place, config, lighting, only })      the rows of the real check, programs left out
// The place is written as text (.rbxlx), so that a test can also hold names the engine does not know.
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { loadApi } from "../scripts/lib/check/api.mjs";
import { runCheck } from "../scripts/lib/check/run.mjs";
import { run } from "../scripts/lib/core/context.mjs";

export const KIT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
export const api = loadApi({ kitRoot: KIT });

export function folder(t, name = "Trò chơi của Bé") {
  const path = mkdtempSync(join(tmpdir(), `rbxkit-check ${name} `));
  t.after(() => rmSync(path, { recursive: true, force: true, maxRetries: 10 }));
  return path;
}

export function put(root, files) {
  for (const [file, text] of Object.entries(files)) {
    if (text === null) continue;
    mkdirSync(dirname(join(root, file)), { recursive: true });
    writeFileSync(join(root, file), text);
  }
}

// A thing: [class, { property: value }, [things inside]]. Values as in place/read.mjs; the kind comes from the engine list.
// { type: "Vector3", value: [1, 2, 3] } names the kind itself.   $tags: ["Coin"]   $attributes: { Value: 5 } (text, number, yes/no)
const escape = (text) => String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const xyz = (value, names) => names.map((name, i) => `<${name}>${value[i]}</${name}>`).join("");
const WRITE = {
  string: (v) => ["string", escape(v)], ProtectedString: (v) => ["ProtectedString", escape(v)], bool: (v) => ["bool", v], int: (v) => ["int", v], int64: (v) => ["int64", v], float: (v) => ["float", v], double: (v) => ["double", v],
  Vector3: (v) => ["Vector3", xyz(v, ["X", "Y", "Z"])], CFrame: (v) => ["CoordinateFrame", xyz(v.length === 3 ? [...v, 1, 0, 0, 0, 1, 0, 0, 0, 1] : v, ["X", "Y", "Z", "R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22"])],
  Color3: (v) => ["Color3", xyz(v.map((one) => one / 255), ["R", "G", "B"])], UDim2: (v) => ["UDim2", xyz(v, ["XS", "XO", "YS", "YO"])], Content: (v) => ["Content", `<url>${escape(v)}</url>`], ContentId: (v) => ["Content", `<url>${escape(v)}</url>`],
  NumberRange: (v) => ["NumberRange", v.join(" ")], NumberSequence: (v) => ["NumberSequence", v.flat().join(" ")], ColorSequence: (v) => ["ColorSequence", v.map(([at, r, g, b]) => [at, r, g, b, 0].join(" ")).join(" ")], Ref: (v) => ["Ref", v],
};
const STORED = { Use2022Materials: "Use2022MaterialsXml", Size: "size" };
function attributes(list) {
  const parts = [Buffer.alloc(4)], word = (text) => { const data = Buffer.from(text), size = Buffer.alloc(4); size.writeUInt32LE(data.length); return [size, data]; };
  parts[0].writeUInt32LE(Object.keys(list).length);
  for (const [name, value] of Object.entries(list)) {
    parts.push(...word(name));
    if (typeof value === "string") parts.push(Buffer.from([2]), ...word(value));
    else if (typeof value === "boolean") parts.push(Buffer.from([3, value ? 1 : 0]));
    else { const number = Buffer.alloc(9); number[0] = 6; number.writeDoubleLE(value, 1); parts.push(number); }
  }
  return Buffer.concat(parts).toString("base64");
}
function item([cls, props = {}, kids = []]) {
  const { $tags, $attributes, $ref, ...own } = props, lines = [];
  for (const [name, given] of Object.entries({ Name: cls, ...own })) {
    if (given === undefined || given === null) continue;
    const claimed = typeof given === "object" && !Array.isArray(given) && given.type, known = api.property(cls, name)?.type ?? "";
    const value = claimed ? given.value : known.startsWith("Enum.") && typeof given === "string" ? api.enums[known.slice(5)][given] : given;
    const kind = claimed ? given.type : known.startsWith("Enum.") ? "enum" : api.has(known) ? "Ref" : known || "string";
    const [tag, body] = kind === "enum" ? ["token", value] : (WRITE[kind] ?? WRITE.string)(value);
    lines.push(`<${tag} name="${claimed ? name : cls === "MaterialService" || api.isA(cls, "BasePart") ? STORED[name] ?? name : name}">${body}</${tag}>`);
  }
  if ($tags) lines.push(`<BinaryString name="Tags">${Buffer.from($tags.join("\0")).toString("base64")}</BinaryString>`);
  if ($attributes) lines.push(`<BinaryString name="AttributesSerialize">${attributes($attributes)}</BinaryString>`);
  return `<Item class="${cls}"${$ref ? ` referent="${$ref}"` : ""}><Properties>${lines.join("")}</Properties>${kids.map(item).join("")}</Item>`;
}
export const xml = (things) => `<roblox version="4">${things.map(item).join("\n")}</roblox>\n`;

// The clean place: everything a new place of today has, a mood of its own, ground, a spawn
export const PART = { Anchored: true, CFrame: [0, 5, 0], Size: [4, 4, 4], Color: [120, 82, 60], Material: "WoodPlanks" };
export const part = (more = {}, kids = [], cls = "Part") => [cls, { ...PART, ...more }, kids];
const SETTINGS = {
  Workspace: { StreamingEnabled: true, StreamOutBehavior: "Opportunistic", StreamingIntegrityMode: "PauseOutsideLoadedArea", SignalBehavior: "Deferred", PlayerCharacterDestroyBehavior: "Enabled", PlayerScriptsUseInputActionSystem: "Enabled" },
  TextChatService: { ChatVersion: "TextChatService" },
  MaterialService: { Use2022Materials: true },
  Lighting: { GlobalShadows: true, EnvironmentDiffuseScale: 0.8, LightingStyle: "Realistic", ClockTime: 17.4, Brightness: 2.4, Ambient: [80, 70, 90], OutdoorAmbient: [130, 120, 140], ColorShift_Top: [40, 20, 0], ShadowSoftness: 0.4 },
  SoundService: { RespectFilteringEnabled: true },
  StarterPlayer: { CharacterUseJumpPower: false },
  ServerScriptService: {}, ReplicatedStorage: {}, StarterGui: {},
};
const AIR = ["Atmosphere", { Density: 0.35, Color: [190, 205, 230], Decay: [110, 120, 150], Haze: 1.2 }];

// place: { Workspace: [things], StarterGui: [things], ... }   set: { Workspace: { StreamingEnabled: false } }, null takes a setting away
export function placeText({ place = {}, set = {}, air = AIR, spawn = true } = {}) {
  const ground = [["Terrain", {}], part({ Name: "Meadow", CFrame: [0, -1, 0], Size: [200, 2, 200], Color: [86, 140, 70], Material: "Grass" })];
  if (spawn) ground.push(part({ Name: "Start", CFrame: [0, 0.5, 40], Size: [8, 1, 8], Color: [214, 190, 140], Material: "Slate" }, [], "SpawnLocation"));
  const names = new Set([...Object.keys(SETTINGS), ...Object.keys(place)]);
  return xml([...names].map((cls) => [cls, { ...SETTINGS[cls], ...set[cls] }, [...(cls === "Workspace" ? ground : cls === "Lighting" && air ? [air] : []), ...(place[cls] ?? [])]]));
}

const PROJECT = { name: "small-game", tree: { $className: "DataModel" }, emitLegacyScripts: false };

// Runs the real check over the clean game with something added. Gives the rows that say more than "ok" or "skipped".
export async function check(t, { files = {}, config = {}, only, fast, file, project = PROJECT, options = {}, ...place } = {}) {
  const root = folder(t);
  const settings = { name: "small-game", title: "Lantern Harbour", languages: ["en"], ...config };
  put(root, { "rbxkit.json": JSON.stringify(settings), "default.project.json": JSON.stringify(project), ".luaurc": '{ "languageMode": "strict" }', "CREDITS.md": "# Credits\n", ...files });
  const placePath = join(root, "out", "small-game.rbxlx");
  put(root, { "out/small-game.rbxlx": place.text ?? placeText(place) });
  const result = await runCheck({ root, config: settings, placePath, kitRoot: KIT, home: join(root, "home"), run, find: () => null, fits: true, only, fast, now: new Date("2026-12-23T12:00:00Z"), ...options, ...(file ? { file: join(root, file), root: null } : {}) });
  return Object.assign(result.rows.filter((row) => row.rule), { result, root });
}

export const short = (rows) => rows.map((row) => `${row.state} ${row.rule} ${row.file ?? row.path ?? ""}${row.line ? `:${row.line}` : ""} | ${row.say}`);
