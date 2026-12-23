// The style of the screens: reads styles/<id>/ui.json, checks it, turns it into the Luau table a game requires.
//   import { readStyle, checkStyle, styleToLuau } from "../screens/style.mjs"
//   writeFileSync("src/ReplicatedStorage/Shared/Config/Style.luau", styleToLuau(readStyle(kitRoot, "island")))
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { meanings } from "./craft.mjs";

const NAME = /^[A-Za-z_][A-Za-z0-9_]*$/;
const KEYWORDS = new Set("and break do else elseif end false for function if in local nil not or repeat return then true until while continue type export".split(" "));

// Any JSON value as a Luau literal, tabs as indent.
export function toLuau(value, depth = 0) {
  const pad = "\t".repeat(depth + 1), end = "\t".repeat(depth);
  if (value === null || value === undefined) return "nil";
  if (typeof value === "string") return JSON.stringify(value).replace(/\\u([0-9a-fA-F]{4})/g, "\\u{$1}");
  if (typeof value !== "object") return String(value);
  if (Array.isArray(value)) {
    if (value.every((item) => typeof item !== "object")) return `{ ${value.map((item) => toLuau(item)).join(", ")} }`;
    return `{\n${value.map((item) => pad + toLuau(item, depth + 1) + ",\n").join("")}${end}}`;
  }
  const rows = Object.entries(value).filter(([, item]) => item !== null);
  if (!rows.length) return "{}";
  const key = (name) => (NAME.test(name) && !KEYWORDS.has(name) ? name : `[${JSON.stringify(name)}]`);
  if (rows.length <= 4 && rows.every(([, item]) => typeof item !== "object")) return `{ ${rows.map(([name, item]) => `${key(name)} = ${toLuau(item)}`).join(", ")} }`;
  return `{\n${rows.map(([name, item]) => `${pad}${key(name)} = ${toLuau(item, depth + 1)},\n`).join("")}${end}}`;
}

export function styleToLuau(style) {
  return `--!strict\n-- Made by "rbx make" from the ui.json of the style "${style.id}". Do not change it here: the next run writes it anew.\nreturn ${toLuau(style)}\n`;
}

export function styleIds(kitRoot) {
  const folder = join(kitRoot, "styles");
  return existsSync(folder) ? readdirSync(folder).filter((id) => existsSync(join(folder, id, "ui.json"))).sort() : [];
}

// file: the ui.json of a project, which may have been changed by hand
export function readStyle(kitRoot, id, file = join(kitRoot, "styles", id, "ui.json")) {
  return { id, ...JSON.parse(readFileSync(file, "utf8")) };
}

const WEIGHTS = { 100: "Thin", 200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium", 600: "SemiBold", 700: "Bold", 800: "ExtraBold", 900: "Heavy" };
// Every font family that comes with Roblox and the weights it has: { "Oswald": { weights: ["Regular", "Bold"] } }
export function fontWeights(kitRoot) {
  const { families } = JSON.parse(readFileSync(join(kitRoot, "data", "letters.json"), "utf8"));
  return Object.fromEntries(Object.entries(families).filter(([name]) => !/^Legacy|Fallback$/.test(name)).map(([name, one]) => [name, { weights: [...new Set(one.faces.filter((face) => face[1] === "normal").map((face) => WEIGHTS[face[0]]))] }]));
}

// --- colour ---------------------------------------------------------------------------------------------------------
export function rgb(hex) {
  const text = hex.replace("#", "");
  return [0, 2, 4].map((at) => parseInt(text.slice(at, at + 2), 16) / 255);
}
const channel = (v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
export const light = (c) => 0.2126 * channel(c[0]) + 0.7152 * channel(c[1]) + 0.0722 * channel(c[2]);
export function contrast(a, b) {
  const one = light(a), two = light(b);
  return (Math.max(one, two) + 0.05) / (Math.min(one, two) + 0.05);
}

// --- check ----------------------------------------------------------------------------------------------------------
const COLORS = "ink paper card line text soft light dark veil main second plain off good bad gold".split(" ");
const SKINS = ["toy", "wood", "beam", "note", "slant", "panel"];
const SOUNDS = "press open close buy deny gain reward tick toggle".split(" ");

// Faults of a style file as plain sentences; an empty list is a good style.
export function checkStyle(style, fonts) {
  const bad = [], say = (text) => bad.push(text);
  for (const name of COLORS) if (!/^#[0-9A-Fa-f]{6}$/.test(style.colors?.[name] ?? "")) say(`colors.${name} is missing or is not a colour like "#FFC21A".`);
  if (bad.length) return bad;
  if (!Array.isArray(style.rarity) || style.rarity.length !== 5) say("rarity needs five colours, from common to legendary.");
  if (!SKINS.includes(style.shape?.skin)) say(`shape.skin is "${style.shape?.skin}", but the skins are ${SKINS.join(", ")}.`);
  for (const name of ["corner", "small", "stroke", "edge", "pad"]) if (typeof style.shape?.[name] !== "number") say(`shape.${name} must be a number.`);
  const c = Object.fromEntries(Object.entries(style.colors).map(([name, hex]) => [name, rgb(hex)]));
  const pair = (words, ground, least) => {
    const have = contrast(c[words], c[ground]);
    if (have < least) say(`Words in "${words}" on "${ground}" have a contrast of ${have.toFixed(1)}; ${least} is the least. Make one of them ${light(c[words]) < light(c[ground]) ? "darker words or a lighter ground" : "lighter words or a darker ground"}.`);
  };
  pair("text", "paper", 7), pair("text", "card", 7), pair("soft", "paper", 4.5), pair("soft", "card", 4.5), pair("light", "dark", 7);
  for (const voice of ["title", "button", "number", "text"]) {
    const plan = style.fonts?.[voice];
    if (!plan?.family) { say(`fonts.${voice} needs a family.`); continue; }
    if (fonts) {
      const font = fonts[plan.family];
      if (!font) say(`fonts.${voice}: "${plan.family}" does not come with Roblox. Near it: ${Object.keys(fonts).filter((f) => f[0] === plan.family[0]).join(", ")}.`);
      else for (const weight of [plan.weight ?? "Regular", plan.strong].filter(Boolean)) if (!font.weights.includes(weight) && weight !== "Bold") say( // Roblox draws Bold thicker by itself where a family has none
        `fonts.${voice}: "${plan.family}" has no weight "${weight}", only ${font.weights.join(", ")}.`);
    }
  }
  for (const moment of SOUNDS) if (!style.sounds?.[moment]) say(`sounds.${moment} is missing: this moment would be silent.`);
  const violet = (hex) => {
    const [r, g, b] = rgb(hex), max = Math.max(r, g, b), min = Math.min(r, g, b);
    if (max - min < 0.35) return false;
    const h = max === r ? ((g - b) / (max - min) + 6) % 6 : max === g ? (b - r) / (max - min) + 2 : (r - g) / (max - min) + 4;
    return h * 60 > 232 && h * 60 < 290;
  };
  for (const fault of meanings(style)) say(fault);
  if (violet(style.colors.main) && violet(style.colors.second)) say("main and second are both violet-blue: the look of every generated page. Take one colour from the world of the game.");
  return bad;
}
