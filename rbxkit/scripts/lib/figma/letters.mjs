// letters.mjs: how wide and high words are in the fonts of Roblox. Numbers from rbxkit/data/letters.json, no font files needed.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const FILE = join(dirname(fileURLToPath(import.meta.url)), "../../../data/letters.json");
const D = JSON.parse(readFileSync(FILE, "utf8")), SIGNS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_", AT = new Map(D.letters.map((c, i) => [c, i]));
const plain = (s) => s.toLowerCase().replace(/[^a-z0-9]/g, "");
const BY_NAME = new Map(Object.entries(D.families).flatMap(([id, f]) => [[plain(id), id], [plain(f.title), id]]));
export const WEIGHTS = { 100: "Thin", 200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium", 600: "SemiBold", 700: "Bold", 800: "ExtraBold", 900: "Heavy" };
// Families people use in Figma that Roblox does not have, and what comes closest. Reported whenever it is used.
const NEAR = { inter: "BuilderSans", poppins: "Montserrat", lilitaone: "LuckiestGuy", fredoka: "FredokaOne", baloo2: "FredokaOne", rubik: "BuilderSans", helvetica: "Arimo", helveticaneue: "Arimo", arial: "Arimo", sfpro: "BuilderSans", sfprotext: "BuilderSans", opensans: "SourceSansPro", lato: "SourceSansPro", bebasneue: "Oswald", anton: "Oswald", gothamssm: "Montserrat", gotham: "Montserrat", jetbrainsmono: "RobotoMono", spacemono: "BuilderMono", caveat: "PatrickHand", cinzel: "Balthazar", medievalsharp: "GrenzeGotisch", orbitron: "Michroma", rajdhani: "TitilliumWeb" };
export function familyOf(name) { const k = plain(name ?? ""); return BY_NAME.has(k) ? { id: BY_NAME.get(k), exact: true } : { id: NEAR[k] ?? "BuilderSans", exact: false }; }
export const titleOf = (id) => D.families[id]?.title ?? id;
// the face Roblox draws: the weight itself, else Bold from 600 up, else Regular. local: false means Roblox loads it from its cloud
export function faceOf(id, weight = 400, italic = false) {
  const list = D.families[id]?.faces ?? [], kind = list.some((f) => f[1] === (italic ? "italic" : "normal")) ? (italic ? "italic" : "normal") : list[0]?.[1], own = list.filter((f) => f[1] === kind);
  const hit = own.find((f) => f[0] === weight), pick = hit ?? (weight >= 600 ? own.findLast((f) => f[0] >= 700) : null) ?? own.find((f) => f[0] === 400) ?? own[0];
  const known = pick?.[2] ?? own.filter((f) => f[2]).sort((a, b) => Math.abs(a[0] - weight) - Math.abs(b[0] - weight))[0]?.[2] ?? list.find((f) => f[2])?.[2];
  return { weight: pick?.[0] ?? 400, italic: kind === "italic" && italic, local: Boolean(pick?.[2]), has: Boolean(hit), m: D.faces[known] };
}
export function width(words, id, weight, size, italic) { const { m } = faceOf(id, weight, italic); if (!m) return words.length * size * .55; let w = 0; for (const ch of words) { const i = AT.get(ch.codePointAt(0)); w += i === undefined ? 600 : SIGNS.indexOf(m.w[i * 2]) * 64 + SIGNS.indexOf(m.w[i * 2 + 1]); } return w / 1000 * size; }
export const lineOf = (id, weight, italic) => faceOf(id, weight, italic).m?.line ?? 1.2;   // height of a line, in parts of the em
export function wrap(words, id, weight, size, room, italic) { const out = []; for (const part of words.split("\n")) { let line = ""; for (const word of part.split(" ")) { const next = line ? line + " " + word : word; if (line && width(next, id, weight, size, italic) > room + .5) { out.push(line); line = word; } else line = next; } out.push(line); } return out; }
