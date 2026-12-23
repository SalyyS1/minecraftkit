// Reads the real particle pictures from a Roblox Studio or Roblox player that is installed on this computer. They stay where they are.
//   realPicture("glow")   { size, data } or null when nothing is installed (then pictures.mjs draws a stand-in)
// RBXKIT_CONTENT=folder names the "content" folder of an installation by hand.
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { PICTURES } from "./pictures.mjs";

export function contentFolder() {
  const named = process.env.RBXKIT_CONTENT;
  if (named !== undefined) return named && existsSync(join(named, "textures", "particles")) ? named : null;
  const spots = [];
  if (process.platform === "win32") {
    const versions = join(process.env.LOCALAPPDATA ?? join(homedir(), "AppData", "Local"), "Roblox", "Versions");
    try { for (const name of readdirSync(versions)) spots.push(join(versions, name, "content")); } catch { /* not installed */ }
    spots.sort((a, b) => age(b) - age(a));
  } else if (process.platform === "darwin") {
    for (const app of ["RobloxStudio.app", "Roblox.app"]) for (const root of ["/Applications", join(homedir(), "Applications")]) spots.push(join(root, app, "Contents", "Resources", "content"));
  }
  return spots.find((spot) => existsSync(join(spot, "textures", "particles"))) ?? null;
}
const age = (folder) => { try { return statSync(folder).mtimeMs; } catch { return 0; } };

export function realPicture(name, folder = contentFolder()) {
  const file = PICTURES[name]?.file;
  if (!folder || !file?.endsWith(".dds")) return null; // the white square is drawn exactly by code
  try { return readDds(readFileSync(join(folder, "textures", "particles", file))); } catch { return null; }
}

// Pictures of the kind DXT1, DXT3 and DXT5: blocks of 4 x 4 pixels with two colours (and two strengths) each.
export function readDds(bytes) {
  if (bytes.toString("latin1", 0, 4) !== "DDS ") throw new Error("not a DDS picture");
  const high = bytes.readUInt32LE(12), wide = bytes.readUInt32LE(16), kind = bytes.toString("latin1", 84, 88);
  if (!["DXT1", "DXT3", "DXT5"].includes(kind) || high !== wide) throw new Error(`unknown kind of DDS: ${kind}`);
  const data = new Float32Array(wide * high * 4);
  let at = 128;
  const colour = (c) => [((c >> 11) & 31) / 31, ((c >> 5) & 63) / 63, (c & 31) / 31];
  const between = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
  for (let by = 0; by < high; by += 4) {
    for (let bx = 0; bx < wide; bx += 4) {
      const alpha = new Array(16).fill(1);
      if (kind === "DXT5") {
        const a0 = bytes[at], a1 = bytes[at + 1], table = [a0, a1];
        for (let i = 1; i <= (a0 > a1 ? 6 : 4); i++) table.push(((((a0 > a1 ? 7 : 5) - i) * a0 + i * a1) / (a0 > a1 ? 7 : 5)));
        if (a0 <= a1) table.push(0, 255);
        let bits = 0n;
        for (let i = 7; i >= 2; i--) bits = (bits << 8n) | BigInt(bytes[at + i]);
        for (let i = 0; i < 16; i++) alpha[i] = table[Number((bits >> BigInt(3 * i)) & 7n)] / 255;
        at += 8;
      } else if (kind === "DXT3") {
        for (let i = 0; i < 16; i++) alpha[i] = ((bytes[at + (i >> 1)] >> (4 * (i & 1))) & 15) / 15;
        at += 8;
      }
      const c0 = bytes.readUInt16LE(at), c1 = bytes.readUInt16LE(at + 2), one = colour(c0), two = colour(c1);
      const four = kind !== "DXT1" || c0 > c1, table = four ? [one, two, between(one, two, 1 / 3), between(one, two, 2 / 3)] : [one, two, between(one, two, 0.5), [0, 0, 0]];
      const picks = bytes.readUInt32LE(at + 4);
      at += 8;
      for (let i = 0; i < 16; i++) {
        const x = bx + (i & 3), y = by + (i >> 2), pick = (picks >>> (2 * i)) & 3, k = (y * wide + x) * 4;
        if (x >= wide || y >= high) continue;
        data.set(table[pick], k);
        data[k + 3] = !four && pick === 3 ? 0 : alpha[i];
      }
    }
  }
  return { size: wide, data };
}
