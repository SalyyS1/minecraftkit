// The official Creator Store and the list of free things: search, verdict, loading, taking scripts out, credit line.
//   await search(cloud, "low poly tree", { kind: "model" })       [{ id, name, maker, verified, votes, likes, scripts, triangles, free, link }]
//   verdict(one, limits)                                          { state: "take" | "look" | "leave", say }
//   await load(ctx, cloud, id)                                    the bytes of a free model (needs the right "store" on the key)
// Search and fields: https://create.roblox.com/docs/cloud/reference (toolbox-service v2), read 23 December 2026.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { gunzipSync } from "node:zlib";
import { readJson, writeWhole } from "../core/files.mjs";
import { hide } from "./key.mjs";

export const STORE = { model: "Model", sound: "Audio", picture: "Decal", mesh: "MeshPart" };
export const freeThings = (kitRoot) => readJson(join(kitRoot, "data", "free-things.json"));

// The list that needs no key. Words count more when they stand in the title.
const SMALL = new Set(["the", "and", "for", "with", "free", "some", "that", "low", "poly", "good", "nice", "game"]); // words that fit everything
const wordsOf = (text) => text.toLowerCase().split(/[^\p{L}\p{N}]+/u).filter((word) => word.length > 2).map((word) => (word.length > 4 ? word.replace(/(?<=[^aeiou])ies$/, "y").replace(/(?<=(s|x|ch|sh))es$|s$/, "") : word.replace(/(?<=..)s$/, "")));
export function inList(kitRoot, wish) {
  const { list } = freeThings(kitRoot), all = wordsOf(wish), words = all.filter((word) => !SMALL.has(word)).length ? all.filter((word) => !SMALL.has(word)) : all;
  if (!words.length) return wish.trim() ? [] : list;
  const points = (one) => { const title = new Set(wordsOf(one.title)), more = new Set(wordsOf(one.words)); return words.reduce((sum, word) => sum + (more.has(word) ? 2 : 0) + (title.has(word) ? 1 : 0), 0); };
  return list.map((one) => [one, points(one)]).filter(([, sum]) => sum > 0).sort((a, b) => b[1] - a[1]).map(([one]) => one);
}

const flat = (row) => {
  const { asset = {}, creator = {}, voting = {}, creatorStoreProduct: product = {} } = row, price = product.purchasePrice?.quantity, cost = price ? Number(price.significand ?? 0) * 10 ** Number(price.exponent ?? 0) : 0;
  return {
    id: Number(asset.id), name: asset.name ?? "", maker: creator.name ?? "?", owner: creator.groupId ? `group ${creator.groupId}` : creator.userId ? `user ${creator.userId}` : "", verified: creator.verified === true, roblox: Number(creator.userId) === 1, votes: voting.voteCount ?? (voting.upVotes ?? 0) + (voting.downVotes ?? 0), likes: voting.upVotePercent ?? null,
    scripts: asset.scriptCount ?? (asset.hasScripts ? null : 0), triangles: asset.objectMeshSummary?.triangles ?? null, seconds: asset.durationSeconds ?? null, free: cost === 0, updated: asset.updateTime?.slice(0, 10) ?? "", link: `https://create.roblox.com/store/asset/${asset.id}`,
  };
};
const right = "creator-store-product:read";
export async function search(cloud, query, { kind = "model", verified = true, count = 12 } = {}) {
  const answer = await cloud.send("POST", "/toolbox-service/v2/assets:search", { json: { searchCategoryType: STORE[kind], query, maxPageSize: Math.min(50, count * 2), includeOnlyVerifiedCreators: verified, maxPriceCents: 0, searchView: "Full" }, right, what: "the store", safe: true });
  return { all: answer.totalResults ?? 0, rows: (answer.creatorStoreAssets ?? []).map(flat).filter((one) => one.free).slice(0, count), meant: answer.queryCorrection?.suggestedQuery ?? null };
}
export async function details(cloud, id) { const one = await cloud.get(`/toolbox-service/v2/assets/${id}`, { right, what: `the thing ${id} in the store`, empty: true }); return one ? flat(one) : null; }

export function verdict(one, limits, kind = "model") {
  const doubt = [];
  if (!one.free) return { state: "leave", say: "costs money" };
  if (!one.verified && !one.roblox) doubt.push("maker not verified");
  if (one.votes < limits.votes) doubt.push(`only ${one.votes} votes`); else if (one.likes !== null && one.likes < limits.likes) doubt.push(`only ${one.likes} % like it`);
  if (kind === "model" || kind === "mesh") {
    if (one.scripts === null) doubt.push("has scripts"); else if (one.scripts > 10) return { state: "leave", say: `${one.scripts} scripts inside` }; else if (one.scripts > limits.scripts) doubt.push(`${one.scripts} script${one.scripts === 1 ? "" : "s"} inside, they are taken out`);
    if (one.triangles > limits.triangles.house * 5) return { state: "leave", say: `${one.triangles.toLocaleString("en")} triangles, a phone would stop` };
    if (one.triangles > limits.triangles.house) doubt.push(`${one.triangles.toLocaleString("en")} triangles, only once in the game`);
  }
  return doubt.length ? { state: "look", say: doubt.join("; ") } : { state: "take", say: "" };
}

// Two steps: Roblox names an address on its file server, the file is fetched from there without the key.
export async function load(ctx, cloud, id, key) {
  const place = await cloud.get(`/asset-delivery-api/v1/assetId/${id}`, { right: "legacy-asset:manage", what: `the file of ${id}. It may be private, or not free. The file` });
  if (!place.location) ctx.fail(`Roblox names no file for ${id}.`, "In Studio it goes by hand: Toolbox, search the number, insert.");
  const where = new URL(place.location), here = ["127.0.0.1", "localhost"].includes(where.hostname) && process.env.RBXKIT_CLOUD_BASE;
  if (!here && (where.protocol !== "https:" || !/(^|\.)(rbxcdn|roblox)\.com$/.test(where.hostname))) ctx.fail(`Roblox names a file on ${where.hostname}, which is not a file server of Roblox.`, "The kit does not load it.");
  let answer; try { answer = await fetch(place.location, { signal: AbortSignal.timeout(60_000) }); } catch (error) { ctx.fail(`The file could not be loaded: ${hide(error.cause?.code ?? error.message, key)}.`, "Try again in some minutes."); }
  if (!answer.ok) ctx.fail(`The file server answers ${answer.status}.`, "Try again in some minutes.");
  let data = Buffer.from(await answer.arrayBuffer());
  if (data[0] === 0x1f && data[1] === 0x8b) data = gunzipSync(data);
  if (data.subarray(0, 7).toString("latin1") !== "<roblox") ctx.fail(`The file of ${id} is no model (it is a picture, a sound or a single mesh).`, "Pictures and sounds are used by their number: rbxassetid://" + id);
  return data;
}

// One line in the credit table: what, who and licence, where, from. The same thing never twice.
export function credit(project, { what, who, where, from }) {
  const path = project.path("CREDITS.md");
  let text; try { text = readFileSync(path, "utf8"); } catch { text = `# Credits of ${project.config.title ?? project.config.name}\n\n`; }
  if (text.includes(from)) return false;
  const clean = (cell) => String(cell).replaceAll("|", "/").replace(/\s+/g, " ").trim(), line = `| ${clean(what)} | ${clean(who)} | ${clean(where)} | ${clean(from)} |`, rows = text.split("\n");
  // behind the last row of the first table; without a table a new one is begun
  const head = rows.findIndex((row) => /^\|\s*What\s*\|/i.test(row));
  if (head < 0) { rows.push("", "| What | Author, licence | Where in this project | From |", "|---|---|---|---|", line, ""); } else { let end = head; while (/^\s*\|/.test(rows[end + 1] ?? "")) end++; rows.splice(end + 1, 0, line); }
  writeWhole(path, rows.join("\n"));
  return true;
}
