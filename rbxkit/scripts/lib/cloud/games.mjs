// Which game on Roblox belongs to this project. The numbers are no secret and stand in rbxkit.json:
//   "roblox": { "test": { "universe": 1, "place": 2 }, "live": { "universe": 3, "place": 4 } }
// test = the private game for trying things. live = the game that players see. In the beginning one game may be both.
import { readFileSync } from "node:fs";
import { writeWhole } from "../core/files.mjs";

export const KINDS = { test: "the test game", live: "the real game" };

export function gameOf(project, kind) {
  const game = project.config.roblox?.[kind];
  return game?.universe && game?.place ? game : null;
}
// The game a command works on. Without a test game the real one is used, but only as long as it is not open to players (see isOpen).
export function anyGame(project, kind) { const found = gameOf(project, kind); return found ? { ...found, kind } : null; }

export function needGame(ctx, kind) {
  const { project } = ctx, found = anyGame(project, kind) ?? (kind === "test" ? anyGame(project, "live") : null);
  return found ?? ctx.fail(`This project does not know ${KINDS[kind]} on Roblox yet.`, `The person opens https://create.roblox.com/dashboard/creations, points at the game, clicks the three dots and "Copy Universe ID". Then: rbx cloud game NUMBER${kind === "live" ? " --live" : ""}. No game there yet? rbx cloud new "Name" makes a private one.`);
}

// Changes only the part "roblox" and leaves everything else as it was written.
export function rememberGame(project, kind, game) {
  const path = project.path("rbxkit.json"), config = JSON.parse(readFileSync(path, "utf8").replace(/^\uFEFF/, ""));
  config.roblox = { ...config.roblox, [kind]: game };
  project.config.roblox = config.roblox;
  writeWhole(path, JSON.stringify(config, null, 2) + "\n");
}

// "123", "https://create.roblox.com/dashboard/creations/experiences/123/places/456/configure", "https://www.roblox.com/games/456/Name"
export function readNumbers(text) {
  const word = String(text ?? "").trim();
  const hub = /experiences\/(\d+)(?:\/places\/(\d+))?/.exec(word);
  if (hub) return { universe: Number(hub[1]), place: hub[2] ? Number(hub[2]) : null };
  const page = /roblox\.com\/(?:[a-z-]+\/)?games\/(\d+)/.exec(word);
  if (page) return { universe: null, place: Number(page[1]) };
  return /^\d{3,20}$/.test(word) ? { universe: Number(word), place: null } : null;
}

export const isOpen = (universe) => universe?.visibility === "PUBLIC";

export async function lookUp(cloud, universe) {
  const answer = await cloud.get(`/cloud/v2/universes/${universe}`, { what: `the game ${universe}`, empty: true });
  if (!answer) return null;
  const place = Number(/places\/(\d+)/.exec(answer.rootPlace ?? "")?.[1] ?? 0);
  return { universe: Number(universe), place, name: answer.displayName ?? "", open: isOpen(answer), owner: answer.group ? `group ${answer.group.split("/")[1]}` : answer.user ? `user ${answer.user.split("/")[1]}` : "", raw: answer };
}
