// Uploads own pictures, sounds and models to Roblox and watches what the moderation says. An upload cannot be taken back by a program,
// so every command that uses this asks first. The kit never agrees to a fee: expectedPrice is 0, and Roblox refuses when one is wanted.
//   const made = await upload(cloud, { file, name, text, kind, creator })     -> { id, state: "Approved" | "Reviewing" | "Rejected" }
//   await watch(cloud, id, { seconds: 60 })                                   -> the newest state
// Kinds, file types and limits: https://create.roblox.com/docs/cloud/guides/usage-assets (page of 18 December 2026).
import { readFileSync, statSync } from "node:fs";
import { basename, extname } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
import { env } from "node:process";
import { readJson, writeJson } from "../core/files.mjs";
import { plain } from "../core/words.mjs";

export const UPLOADS = {
  picture: { type: "Image", ends: { ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".bmp": "image/bmp", ".tga": "image/tga" } },
  sound: { type: "Audio", ends: { ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".wav": "audio/wav", ".flac": "audio/flac" } },
  model: { type: "Model", ends: { ".fbx": "model/fbx", ".glb": "model/gltf-binary", ".gltf": "model/gltf+json", ".rbxm": "model/x-rbxm", ".rbxmx": "model/x-rbxm" } },
};
export const kindOf = (file) => Object.keys(UPLOADS).find((kind) => UPLOADS[kind].ends[extname(file).toLowerCase()]) ?? null;

// What the first bytes of a file say. A file with the wrong ending is refused here, not by Roblox after minutes.
const HEADS = { ".png": [[0x89, 0x50, 0x4e, 0x47]], ".jpg": [[0xff, 0xd8]], ".jpeg": [[0xff, 0xd8]], ".bmp": [[0x42, 0x4d]], ".ogg": [[0x4f, 0x67, 0x67, 0x53]], ".wav": [[0x52, 0x49, 0x46, 0x46]], ".flac": [[0x66, 0x4c, 0x61, 0x43]], ".glb": [[0x67, 0x6c, 0x54, 0x46]], ".rbxm": [[0x3c, 0x72, 0x6f, 0x62]], ".rbxmx": [[0x3c, 0x72, 0x6f, 0x62]], ".mp3": [[0x49, 0x44, 0x33], [0xff, 0xfb], [0xff, 0xf3], [0xff, 0xf2]] };
export function pictureSize(data) {
  if (data[0] === 0x89) return [data.readUInt32BE(16), data.readUInt32BE(20)];
  if (data[0] === 0xff) for (let at = 2; at < data.length - 9; ) { const mark = data[at + 1], size = data.readUInt16BE(at + 2); if (mark >= 0xc0 && mark <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(mark)) return [data.readUInt16BE(at + 7), data.readUInt16BE(at + 5)]; at += size + 2; }
  return null;
}
// -> { data, kind, trouble, size }
export function readUpload(file, rules, wanted = null) {
  const kind = wanted ?? kindOf(file), end = extname(file).toLowerCase();
  if (!kind || !UPLOADS[kind]?.ends[end]) return { trouble: `${basename(file)}: Roblox does not take ${end || "files without an ending"} here. Pictures: png, jpg, bmp, tga. Sounds: mp3, ogg, wav, flac. Models: fbx, glb, gltf, rbxm.` };
  let bytes; try { bytes = statSync(file).size; } catch { return { trouble: `There is no file ${file}.` }; }
  const most = rules.value("upload.mb");
  if (bytes > most * 1048576) return { trouble: `${basename(file)} has ${(bytes / 1048576).toFixed(1)} MB. ${rules.say("upload.mb")}` };
  if (bytes === 0) return { trouble: `${basename(file)} is empty.` };
  const data = readFileSync(file), heads = HEADS[end];
  if (heads && !heads.some((head) => head.every((byte, i) => data[i] === byte))) return { trouble: `${basename(file)} is no real ${end.slice(1)} file, only its name says so.` };
  const size = kind === "picture" ? pictureSize(data) : null, pixels = rules.value("upload.picture-pixels");
  if (size && Math.max(...size) >= pixels) return { trouble: `${basename(file)} has ${size.join(" x ")} pixels. ${rules.say("upload.picture-pixels")}` };
  return { data, kind, size, bytes };
}

// Who the new thing belongs to: the owner of the game, else the owner of the key.
export async function ownerOf(cloud, game) {
  if (game) { const seen = await cloud.get(`/cloud/v2/universes/${game.universe}`, { what: `the game ${game.universe}`, empty: true }); if (seen?.group) return { groupId: seen.group.split("/")[1] }; if (seen?.user) return { userId: seen.user.split("/")[1] }; }
  const about = await cloud.about();
  return about.authorizedUserId ? { userId: String(about.authorizedUserId) } : null;
}

export async function upload(cloud, { data, file, kind, name, text = "", creator, open = false }) {
  const wish = { assetType: UPLOADS[kind].type, displayName: name.slice(0, 50), description: text.slice(0, 1000), creationContext: { creator, expectedPrice: 0, ...(open ? { assetPrivacy: "OpenUse" } : {}) } };
  const started = await cloud.send("POST", "/assets/v1/assets", { form: { request: wish, fileContent: { data, type: UPLOADS[kind].ends[extname(file).toLowerCase()], name: basename(file) } }, right: "asset:write", what: "the account", advice: "Look at the sentence above. Usual causes: the monthly number of uploads is used up (rbx assets quota), or the name holds a word that is not allowed." });
  const path = started.path ?? (started.operationId ? `operations/${started.operationId}` : null);
  const done = started.done || !path ? started : await cloud.poll(`/assets/v1/${path}`, (answer) => answer.done, { right: "asset:write", what: "the upload" });
  if (done.late) return { waiting: path };
  if (done.error) throw Object.assign(new Error(done.error.message ?? "the upload failed"), { cloud: true, code: done.error.code });
  const one = done.response ?? done;
  return { id: Number(one.assetId ?? /assets\/(\d+)/.exec(one.path ?? "")?.[1]), state: one.moderationResult?.moderationState ?? "Reviewing" };
}
export async function stateOfAsset(cloud, id) { const one = await cloud.get(`/assets/v1/assets/${id}`, { right: "asset:read", what: `the upload ${id}`, empty: true }); return one ? { state: one.moderationResult?.moderationState ?? "unknown", name: one.displayName, type: one.assetType } : { state: "gone" }; }
export async function watch(cloud, id, { seconds = 60 } = {}) {
  const step = Number(env.RBXKIT_CLOUD_STEP || 3), end = Date.now() + seconds * 1000;
  for (;;) { const now = await stateOfAsset(cloud, id); if (now.state !== "Reviewing" || Date.now() > end) return now.state; await sleep(step * 1000); }
}
export const SAYS = { Approved: "allowed", Reviewing: "still being looked at by Roblox", Rejected: "REFUSED by the moderation", gone: "not there", unknown: "no answer about it" };

// The list of the project that code reads (assets.json, see lib/core/assets.mjs): one entry for each own or foreign thing, by name.
// Gives the name under which the code finds it, or null when the file cannot be read; then nothing is written.
export const codeName = (text) => { const name = plain(text).toLowerCase().replace(/\.[^.]+$/, "").replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40); return /^[a-z]/.test(name) ? name : `asset_${name || "new"}`; };
export function intoList(project, { name, file = null, id, owner = "", author, licence, from = "" }) {
  const path = project.path("assets.json");
  let data; try { data = readJson(path, undefined); } catch (error) { if (error.code !== "ENOENT") return null; data = { assets: [] }; }
  const list = Array.isArray(data) ? data : data?.assets;
  if (!Array.isArray(list)) return null;
  const old = list.find((one) => (file && one.file === file) || (id && Number(one.id) === id));
  if (old) Object.assign(old, { id, ...(owner ? { owner } : {}) });
  else {
    let free = codeName(name); for (let i = 2; list.some((one) => one.name === free); i++) free = `${codeName(name)}_${i}`;
    list.push({ name: free, ...(file ? { file } : {}), id, ...(owner ? { owner } : {}), author, licence, ...(from ? { from } : {}) });
  }
  writeJson(path, data);
  return old?.name ?? list.at(-1).name;
}

// What was uploaded from this project: number, file, sum of the file. The same file is never uploaded twice.
const book = (project) => project.path(".rbxkit", "uploads.json");
export const uploads = (project) => readJson(book(project), { uploads: [] }).uploads;
export function writeUpload(project, entry) { const all = uploads(project).filter((one) => one.id !== entry.id); all.push(entry); writeJson(book(project), { uploads: all }); }
export const already = (project, sum) => uploads(project).find((one) => one.sum === sum && one.state !== "Rejected") ?? null;
