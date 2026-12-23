// Place versions on Roblox: save, publish, list, go back.
// Way of the official guide: https://create.roblox.com/docs/cloud/guides/usage-place-publishing (page of 18 December 2026).
// "published" must be said in words; whatever is sent without it is only saved and no player sees it.
import { readFileSync, statSync } from "node:fs";
import { basename } from "node:path";

const typeOf = (data) => (data.subarray(0, 8).toString("latin1") === "<roblox!" ? "application/octet-stream" : "application/xml");

export function readPlace(ctx, file) {
  let size;
  try { ({ size } = statSync(file)); } catch { return ctx.fail(`There is no place file yet (${basename(file)}).`, "rbx make"); }
  if (size > 104_857_600) ctx.fail(`The place has ${(size / 1048576).toFixed(0)} MB. Roblox takes 100 MB at most.`, "Look for many copies of the same thing and for pictures inside of models.");
  const data = readFileSync(file), head = data.subarray(0, 8).toString("latin1");
  if (!head.startsWith("<roblox")) ctx.fail(`${basename(file)} is not a place file.`, "rbx make writes a new one.");
  return data;
}

// Sends the file. publish = false: a saved version, nobody sees it. Gives { version, published }.
export async function sendPlace(cloud, { universe, place, data, name, publish = false }) {
  if (publish !== true && publish !== false) throw new Error("publish must be said with true or false");
  const type = typeOf(data), file = { data, type, name: name ?? (type.endsWith("xml") ? "place.rbxlx" : "place.rbxl") };
  const right = publish ? "universe:publish" : "universe-places:write", what = `the place ${place} in the game ${universe}`;
  const started = await cloud.send("PATCH", `/assets/v1/assets/${place}`, { form: { request: { assetId: String(place), assetType: "Place", published: publish }, fileContent: file }, right, game: universe, what });
  const path = started.path ?? (started.operationId ? `operations/${started.operationId}` : null);
  const done = started.done || !path ? started : await cloud.poll(`/assets/v1/${path}`, (answer) => answer.done, { right, what: "the upload" });
  if (done.late) return { waiting: path };
  if (done.error) throw Object.assign(new Error(done.error.message ?? "the upload failed"), { cloud: true, code: done.error.code });
  const answer = done.response ?? done;
  return { version: Number(answer.revisionId ?? answer.versionNumber ?? 0), published: answer.isPublished ?? answer.published ?? false, operation: path };
}

export async function versions(cloud, place, count = 10) {
  const answer = await cloud.get(`/assets/v1/assets/${place}/versions?maxPageSize=${count}`, { right: "asset:read", what: `the place ${place}` });
  return (answer.assetVersions ?? []).map((one) => ({ version: Number(one.path?.split("/").pop()), at: one.createTime, published: one.published === true }));
}

// An older version becomes the newest one again. It is not live by that: the documentation says so for the page, the answer says it for the call.
export async function goBack(cloud, place, version) {
  const answer = await cloud.send("POST", `/assets/v1/assets/${place}/versions:rollback`, { json: { assetVersion: `assets/${place}/versions/${version}` }, right: "universe-places:write", what: `version ${version} of the place ${place}` });
  return { version: Number(answer.path?.split("/").pop() ?? 0), published: answer.published === true };
}

// Old servers go on with the old version until they are empty. This ends them after a pause in which players can finish.
export const restart = (cloud, universe, minutes = 5) => cloud.send("POST", `/cloud/v2/universes/${universe}:restartServers`, { json: { closeAllVersions: false, bleedOffServers: true, bleedOffDurationMinutes: minutes }, right: "universe:write", game: universe, what: `the game ${universe}` });
