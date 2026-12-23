// Measures the letters of the fonts that come with Roblox and writes data/letters.json, so that the kit can calculate how wide
// a text is without Studio, without fonts and without a picture. Only for the makers of the kit, after a new Studio brings new fonts:
//   node scripts/lib/screens/letters-make.mjs "C:/…/RobloxStudio/content/fonts" "0.751"
// The file holds numbers (width of each letter, height of a line) and names, never a font.
//   families.<Name>.faces   [weight, "normal" | "italic", face]   face is null when Roblox fetches this weight from its cloud
//   faces.<Face>            line: height of a line, rise: letters above the base line, cap: height of a capital, all in parts of the em;
//                           w: two signs for each letter of `letters`, a number to the base of 64 in thousandths of the em
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { basename, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const SIGNS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_";
const range = (from, to) => Array.from({ length: to - from + 1 }, (_, i) => from + i);
// Latin letters, the signs of good typography, the sign of Robux (E002).
const LETTERS = [...range(32, 126), ...range(160, 255), 0x2013, 0x2014, 0x2018, 0x2019, 0x201c, 0x201d, 0x2022, 0x2026, 0x20ac, 0x2122, 0x00d7, 0x2192, 0xe002];

export function face(file) {
  const data = readFileSync(file), view = new DataView(data.buffer, data.byteOffset, data.length), tables = {};
  for (let i = 0; i < view.getUint16(4); i++) {
    const at = 12 + i * 16;
    tables[data.toString("latin1", at, at + 4)] = view.getUint32(at + 8);
  }
  const em = view.getUint16(tables.head + 18), rise = view.getInt16(tables.hhea + 4), fall = view.getInt16(tables.hhea + 6), gap = view.getInt16(tables.hhea + 8), many = view.getUint16(tables.hhea + 34);
  const width = (glyph) => view.getUint16(tables.hmtx + Math.min(glyph, many - 1) * 4);
  const maps = [];
  for (let i = 0; i < view.getUint16(tables.cmap + 2); i++) maps.push(tables.cmap + view.getUint32(tables.cmap + 4 + i * 8 + 4));
  const glyphOf = (code) => {
    for (const map of maps) {
      const kind = view.getUint16(map);
      if (kind === 4) {
        const count = view.getUint16(map + 6) / 2, ends = map + 14, starts = ends + count * 2 + 2, deltas = starts + count * 2, offsets = deltas + count * 2;
        for (let i = 0; i < count; i++) if (code <= view.getUint16(ends + i * 2)) {
          const start = view.getUint16(starts + i * 2);
          if (code < start) break;
          const offset = view.getUint16(offsets + i * 2), delta = view.getInt16(deltas + i * 2);
          const glyph = offset === 0 ? (code + delta) & 0xffff : view.getUint16(offsets + i * 2 + offset + (code - start) * 2);
          if (glyph) return offset === 0 ? glyph : (glyph + delta) & 0xffff;
          break;
        }
      } else if (kind === 12) {
        for (let i = 0; i < view.getUint32(map + 12); i++) {
          const at = map + 16 + i * 12, start = view.getUint32(at);
          if (code >= start && code <= view.getUint32(at + 4)) return view.getUint32(at + 8) + code - start;
        }
      }
    }
    return 0;
  };
  const round = (value) => Math.round((value / em) * 1000) / 1000;
  const cap = tables["OS/2"] && view.getUint16(tables["OS/2"]) >= 2 ? view.getInt16(tables["OS/2"] + 88) : 0;
  const w = LETTERS.map((code) => {
    const glyph = glyphOf(code), parts = glyph ? Math.min(4095, Math.round((width(glyph) / em) * 1000)) : 0;
    return SIGNS[parts >> 6] + SIGNS[parts & 63];
  }).join("");
  return { line: round(rise - fall + gap), rise: round(rise), cap: round(cap || rise * 0.72), w };
}

export function letters(folder, version) {
  const faces = {}, families = {};
  for (const file of readdirSync(folder).filter((name) => /\.(ttf|otf)$/i.test(name)).sort()) try { faces[basename(file).replace(/\.\w+$/, "")] = face(join(folder, file)); } catch { /* a font of colour pictures has no such tables */ }
  for (const file of readdirSync(join(folder, "families")).filter((name) => name.endsWith(".json")).sort()) {
    const plan = JSON.parse(readFileSync(join(folder, "families", file), "utf8"));
    families[file.replace(".json", "")] = { title: plan.name, faces: plan.faces.map((one) => {
      const local = /^rbxasset:\/\/fonts\/(.+)\.\w+$/.exec(one.assetId)?.[1] ?? null;
      return [one.weight, one.style, local && faces[local] ? local : null];
    }) };
  }
  const used = new Set(Object.values(families).flatMap((family) => family.faces.map((one) => one[2])));
  for (const name of Object.keys(faces)) if (!used.has(name)) delete faces[name];
  return { about: "Widths of the letters of the fonts that come with Roblox. Numbers only, made by scripts/lib/screens/letters-make.mjs, which explains them.", version, letters: LETTERS, families, faces };
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const [folder, version = ""] = process.argv.slice(2), out = join(dirname(fileURLToPath(import.meta.url)), "../../../data/letters.json");
  const all = letters(folder, version);
  const lines = (table) => Object.entries(table).map(([name, value]) => `  ${JSON.stringify(name)}: ${JSON.stringify(value)}`).join(",\n");
  writeFileSync(out, `{\n "about": ${JSON.stringify(all.about)},\n "version": ${JSON.stringify(all.version)},\n "letters": ${JSON.stringify(all.letters)},\n "families": {\n${lines(all.families)}\n },\n "faces": {\n${lines(all.faces)}\n }\n}\n`);
  console.log(`${Object.keys(all.families).length} families, ${Object.keys(all.faces).length} faces -> ${out}`);
}
