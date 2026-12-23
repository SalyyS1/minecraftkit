// The key for Open Cloud: a kind of password with which programs may do a few chosen things in the name of its owner.
// It is read from the variable ROBLOX_API_KEY or from a file outside of the project. It is never printed, never written into the
// project, never taken from the command line and never asked for in the chat. Login cookies are refused in every form.
//   findKey(ctx)               -> { key, from } or null
//   needKey(ctx, ["test"])     -> the same, or a stop that explains how to get one
//   keyLink(["test"], 123)     -> the address that opens the form with the right boxes ticked
import { chmodSync, existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { isText, walk } from "../core/files.mjs";
import { inside } from "../core/paths.mjs";

export const FORM = "https://create.roblox.com/dashboard/credentials";
export const VARIABLE = "ROBLOX_API_KEY";

// What a person may want, and the rights it takes: [scope, operations, owner?]. "U" stands for "my own things".
export const WISHES = {
  test: { title: "save test versions and run checks in the real engine", rights: [["universe-places", "write"], ["universe.place.luau-execution-session", "read,write"], ["asset", "read", "U"]] },
  publish: { title: "publish a version after your yes", rights: [["universe", "publish"]] },
  page: { title: "change name, text, devices and server size of the page", rights: [["universe.place", "write"], ["universe", "write"]] },
  pictures: { title: "upload pictures, sounds and models, set icon and thumbnails", rights: [["asset", "read,write", "U"]] },
  numbers: { title: "read the numbers of visitors", rights: [["universe.analytics", "read"]] },
  shop: { title: "look at the things for sale", rights: [["developer-product", "read"], ["game-pass", "read"]] },
  store: { title: "search the Creator Store and load a free model", rights: [["creator-store-product", "read", ""], ["legacy-asset", "manage", ""]] },
  new: { title: "make a new private game", rights: [["universe", "write", "*"]] },
};
export const USUAL = ["test", "publish", "page", "pictures", "numbers", "shop"];

export function rightsOf(wishes) {
  const joined = new Map();
  for (const wish of wishes) for (const [scope, operations, owner] of WISHES[wish].rights) {
    const at = `${scope}|${owner ?? "game"}`, old = joined.get(at) ?? { scope, owner, operations: new Set() };
    for (const operation of operations.split(",")) old.operations.add(operation);
    joined.set(at, old);
  }
  return [...joined.values()].map((one) => ({ scope: one.scope, owner: one.owner, operations: ["read", "write", "publish", "manage"].filter((name) => one.operations.has(name)) }));
}

// Format of the page "Manage API keys", part "Build prefill links": scopeType:target:operations. An empty target lets the person choose the game.
export function keyLink(wishes, universe) {
  const url = new URL(FORM);
  url.searchParams.set("prefill", "1");
  for (const { scope, owner, operations } of rightsOf(wishes)) url.searchParams.append("scope", `${scope}:${owner ?? universe ?? ""}:${operations.join(",")}`);
  return url.toString();
}

export const keyFile = (ctx) => join(ctx.tools.home, "roblox-key.txt");

// What stands in the file or variable, without comment lines and without quotes around it.
const clean = (text) => text.replace(/^\uFEFF/, "").split(/\r?\n/).map((line) => line.trim()).filter((line) => line && !line.startsWith("#")).join("").replace(/^["']|["']$/g, "").replace(/^(ROBLOX_API_KEY|x-api-key)\s*[=:]\s*/i, "");
const isCookie = (text) => /WARNING:?-?_?DO-NOT-SHARE|\.ROBLOSECURITY/i.test(text);

export function findKey(ctx) {
  const file = process.env.ROBLOX_API_KEY_FILE || keyFile(ctx);
  let text = process.env[VARIABLE], from = `the variable ${VARIABLE}`;
  if (!text?.trim()) {
    if (!existsSync(file)) return null;
    if (ctx.hasProject && inside(resolve(file), ctx.project.root)) ctx.fail(`The key file lies inside the project (${file}).`, `Move it to ${keyFile(ctx)}. Whoever gets a copy of the project would get the key too.`);
    if (statSync(file).size > 20_000) ctx.fail(`${file} is much too large for a key.`, "Put only the key into it.");
    text = readFileSync(file, "utf8"), from = file;
  }
  const key = clean(text);
  if (isCookie(text)) ctx.fail(`In ${from} stands the login cookie of a Roblox account, not a key.`, "RBXKit never uses it: whoever has it owns the account. Delete it there, then sign out of all devices in the security settings of Roblox. A key is made here: rbx cloud key");
  if (!key) return null;
  if (key.length < 20 || /\s/.test(key)) ctx.fail(`What stands in ${from} is not a whole key.`, "Copy the key again with the copy button of the form. It is shown only once; if it is lost, press Regenerate there.");
  return { key, from };
}

export function needKey(ctx, wishes = ["test"]) {
  const found = findKey(ctx);
  if (found) return found;
  return ctx.fail("There is no key for Roblox yet.", `A key lets the kit ${wishes.map((wish) => WISHES[wish].title).join(", ")}. How to make one, step by step: rbx cloud key --for ${wishes.join(",")}`);
}

// Which wishes this key fulfils for this game. about = the answer of Roblox about the key (cloud.about()).
export function allows(about, universe) {
  const has = (scope, operation, owner) => (about.scopes ?? []).some((one) => {
    if (one.name !== scope || !(one.operations ?? []).includes(operation)) return false;
    const games = one.universeIds ?? one.universeDatastores?.map((store) => store.universeId);
    return owner !== undefined || !games || games.includes("*") || (universe ? games.map(String).includes(String(universe)) : games.length > 0);
  });
  const list = {};
  for (const [wish, { rights }] of Object.entries(WISHES)) list[wish] = rights.every(([scope, operations, owner]) => operations.split(",").every((operation) => has(scope, operation, owner)));
  return list;
}

// The key must never appear in a text, wherever the text comes from.
export const hide = (text, key) => (key ? String(text).split(key).join("(key)") : String(text));

// Makes the empty file with two lines of explanation, readable only by its owner. The person pastes the key into it.
export function makeKeyFile(ctx) {
  const file = keyFile(ctx);
  if (!existsSync(file)) {
    mkdirSync(dirname(file), { recursive: true });
    writeFileSync(file, "# Paste your Roblox key on the empty line below, save, close.\n# Nobody else may see this file. Never send it to anybody, not even to the assistant.\n\n", { mode: 0o600 });
    try { chmodSync(file, 0o600); } catch { /* Windows has no such thing; the folder belongs to the user there */ }
  }
  return file;
}

// The same key inside of the project would travel with every copy of it. Gives the files in which it stands.
export function keyInProject(project, key) {
  if (!key) return [];
  const list = [];
  for (const file of walk(project.root, { skip: new Set([".git", "node_modules", "gen"]) })) {
    if (!isText(file) && !/(^|\/)\.env/.test(file)) continue;
    try { const path = join(project.root, file); if (statSync(path).size < 5_000_000 && readFileSync(path, "utf8").includes(key)) list.push(file); } catch { /* gone */ }
  }
  return list;
}
