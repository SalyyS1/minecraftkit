// Unpacks .zip and .tar.gz with nothing but Node. Used for programs from the net, so it believes nothing that stands in the archive:
// no path outside of the folder, no links, no device files, sizes and check sums are compared, and there is an upper limit.
import { chmodSync, mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { gunzipSync, inflateRawSync } from "node:zlib";

const MOST = 1_000_000_000; // bytes in all; the largest helper has 100 MB
const RESERVED = /^(con|prn|aux|nul|com\d|lpt\d)(\.|$)/i;

export class BadArchive extends Error {}
const bad = (text) => { throw new BadArchive(text); };

let table;
export function crc32(data) {
  table ??= Uint32Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; });
  let sum = 0xffffffff;
  for (let i = 0; i < data.length; i++) sum = table[(sum ^ data[i]) & 255] ^ (sum >>> 8);
  return (sum ^ 0xffffffff) >>> 0;
}

// "a/b.txt" stays, everything that could leave the folder stops the work.
export function safeName(name) {
  const plain = name.replaceAll("\\", "/");
  const parts = plain.split("/").filter((part) => part !== "" && part !== ".");
  if (plain.startsWith("/") || /^[a-z]:/i.test(plain) || plain.includes("\0") || parts.includes("..")) bad(`The archive holds a path that leads out of its folder: ${JSON.stringify(name)}.`);
  if (parts.some((part) => RESERVED.test(part) || /[<>:"|?*\u0001-\u001f]/.test(part) || /[. ]$/.test(part))) bad(`The archive holds a name that Windows cannot keep: ${JSON.stringify(name)}.`);
  return parts;
}

// -> [{ name, data(), size, runs }]
export function readZip(file) {
  let end = file.length - 22;
  const stop = Math.max(0, file.length - 22 - 65535);
  while (end >= stop && file.readUInt32LE(end) !== 0x06054b50) end--;
  if (end < stop || end < 0) bad("This is not a complete ZIP file: its table of contents is missing.");
  const count = file.readUInt16LE(end + 10);
  let at = file.readUInt32LE(end + 16);
  if (count === 0xffff || at === 0xffffffff) bad("This ZIP file is of the very large kind, which the kit does not need and does not read.");
  const list = [];
  for (let i = 0; i < count; i++) {
    if (at + 46 > file.length || file.readUInt32LE(at) !== 0x02014b50) bad("The table of contents of this ZIP file is damaged.");
    const [flags, method] = [file.readUInt16LE(at + 8), file.readUInt16LE(at + 10)];
    const [sum, packed, size] = [file.readUInt32LE(at + 16), file.readUInt32LE(at + 20), file.readUInt32LE(at + 24)];
    const [nameLength, extra, comment] = [file.readUInt16LE(at + 28), file.readUInt16LE(at + 30), file.readUInt16LE(at + 32)];
    const mode = file.readUInt8(at + 5) === 3 ? file.readUInt32LE(at + 38) >>> 16 : 0;
    const start = file.readUInt32LE(at + 42);
    const name = file.toString("utf8", at + 46, at + 46 + nameLength);
    at += 46 + nameLength + extra + comment;
    if (name.endsWith("/") || name.endsWith("\\")) continue;
    if (flags & 1) bad(`${name} is locked with a password.`);
    if ((mode & 0o170000) === 0o120000) bad(`${name} is a link. The kit unpacks real files only.`);
    if (method !== 0 && method !== 8) bad(`${name} is packed in a way the kit does not know (${method}).`);
    list.push({
      name, size, runs: (mode & 0o111) !== 0,
      data() {
        if (start + 30 > file.length || file.readUInt32LE(start) !== 0x04034b50) bad(`${name} is damaged inside the archive.`);
        const from = start + 30 + file.readUInt16LE(start + 26) + file.readUInt16LE(start + 28);
        const raw = file.subarray(from, from + packed);
        let data;
        try { data = method === 0 ? raw : inflateRawSync(raw, { maxOutputLength: Math.max(1, size) }); } catch { bad(`${name} is damaged inside the archive.`); }
        if (raw.length !== packed || data.length !== size || crc32(data) !== sum) bad(`${name} is damaged inside the archive.`);
        return data;
      },
    });
  }
  return list;
}

const digits = (block, at, length) => {
  if (block[at] & 0x80) bad("The archive holds a file that is too large.");
  const text = block.toString("latin1", at, at + length).replace(/\0.*$/s, "").trim();
  if (text !== "" && !/^[0-7]+$/.test(text)) bad("The archive is damaged: a size in it cannot be read.");
  return text === "" ? 0 : parseInt(text, 8);
};
const words = (block, at, length) => block.toString("utf8", at, at + length).replace(/\0.*$/s, "");

export function readTar(file) {
  const list = [];
  let long = null, ended = false;
  for (let at = 0; at + 512 <= file.length; ) {
    const head = file.subarray(at, at + 512);
    if (head.every((byte) => byte === 0)) { ended = true; break; }
    let sum = 256;
    for (let i = 0; i < 512; i++) if (i < 148 || i >= 156) sum += head[i];
    if (sum !== digits(head, 148, 8)) bad("The archive is damaged: the head of a file in it is wrong.");
    const size = digits(head, 124, 12), kind = String.fromCharCode(head[156] || 48);
    const from = at + 512;
    if (from + size > file.length) bad("The archive ends too early.");
    const data = file.subarray(from, from + size);
    at = from + Math.ceil(size / 512) * 512;
    if (kind === "x") {
      for (let p = 0; p < data.length; ) { // "27 path=some/long/name\n"
        const space = data.indexOf(32, p), length = Number(data.toString("latin1", p, space));
        if (space < 0 || !(length > 0)) break;
        const line = data.toString("utf8", space + 1, p + length - 1);
        if (line.startsWith("path=")) long = line.slice(5);
        p += length;
      }
      continue;
    }
    if (kind === "L") { long = words(data, 0, data.length); continue; }
    if (kind === "g") continue;
    const front = head.toString("latin1", 257, 262) === "ustar" ? words(head, 345, 155) : "";
    const name = long ?? (front ? front + "/" : "") + words(head, 0, 100);
    long = null;
    if (kind === "5") continue;
    if (kind !== "0" && kind !== "7") bad(`${name} is a link or a device. The kit unpacks real files only.`);
    list.push({ name, size, runs: (digits(head, 100, 8) & 0o111) !== 0, data: () => data });
  }
  if (!ended && list.length === 0) bad("This is not a TAR file.");
  return list;
}

export function readArchive(file, name = "") {
  if (file.length > 4 && file.readUInt32LE(0) === 0x04034b50) return readZip(file);
  if (file.length > 2 && file[0] === 0x1f && file[1] === 0x8b) {
    let plain;
    try { plain = gunzipSync(file, { maxOutputLength: MOST }); } catch { bad(`${name || "The archive"} is damaged or incomplete.`); }
    return readTar(plain);
  }
  return bad(`${name || "The file"} is neither a ZIP nor a TAR.GZ archive.`);
}

// Writes the files below `to`. strip: how many folders at the front to leave out. only: take just these files and folders.
// runs: names that must be able to start.
export function unpack(file, to, { strip = 0, only = null, runs = [], name = "" } = {}) {
  const list = readArchive(file, name);
  if (list.length === 0) bad(`${name || "The archive"} is empty.`);
  if (list.reduce((sum, entry) => sum + entry.size, 0) > MOST) bad(`${name || "The archive"} would fill more than a gigabyte. That is not what the kit expects.`);
  const written = [], seen = new Set();
  for (const entry of list) {
    const parts = safeName(entry.name).slice(strip);
    if (parts.length === 0 || (only && !only.some((start) => (parts.join("/") + "/").startsWith(start.replace(/\/?$/, "/"))))) continue;
    const key = parts.join("/").toLowerCase();
    if (seen.has(key)) bad(`The archive holds ${parts.join("/")} twice.`);
    seen.add(key);
    const path = join(to, ...parts);
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, entry.data());
    // Some makers forget the mark that a program may start (selene does), so the names given in `runs` always get it.
    if (process.platform !== "win32") chmodSync(path, entry.runs || runs.includes(parts.join("/")) ? 0o755 : 0o644);
    written.push(parts.join("/"));
  }
  if (written.length === 0) bad(`${name || "The archive"} does not hold the files the kit needs.`);
  return written;
}
