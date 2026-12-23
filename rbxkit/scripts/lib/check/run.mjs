// The whole check in one call. The programs of others run beside our own rules, everything reads the files only once.
//   const result = await runCheck({ root, config, placePath, kitRoot, home, find, run, fast, only })
//   result = { ok, full, bad, look, skipped, seconds, rows, accepted, phone }      rows as in out/report.json
// find(name) gives the path of a program or null; run(program, args, options) starts it.
import { existsSync, mkdirSync, readFileSync, statSync } from "node:fs";
import { basename, join } from "node:path";
import { judge, knownNames, worldOf } from "../cards/judge.mjs";
import { hasCards, readCards } from "../cards/read.mjs";
import { readAssets } from "../core/assets.mjs";
import { explain } from "../core/explain.mjs";
import { feelRows } from "../fx/hear.mjs";
import { loadApi } from "./api.mjs";
import { english } from "./english.mjs";
import { foreign } from "./foreign.mjs";
import { habits } from "./habits.mjs";
import { looks, worldCheck } from "./looks.mjs";
import { messageLists, messageUses, safetyOfMessages, wiringOfMessages } from "./messages.mjs";
import { phone } from "./phone.mjs";
import { placeRules } from "./place/rules.mjs";
import { NeedsNewerNode, PlaceFault, readPlace } from "./place/read.mjs";
import { sceneOf } from "./place/scene.mjs";
import { platform } from "./platform.mjs";
import { names, ownTests, strictness, types } from "./programs.mjs";
import { accepted, collect, filesBelow, fromPlace } from "./project.mjs";
import { CHECKS, FAST, GROUPS, finding } from "./rules.mjs";
import { collectTexts } from "./texts.mjs";
import { saves } from "./saves.mjs";
import { ownFaults } from "../screens/own.mjs";
import { dates, deafMarks, wiring } from "./wiring.mjs";

const json = (path, otherwise) => { try { return JSON.parse(readFileSync(path, "utf8").replace(/^\uFEFF/, "")); } catch { return otherwise; } };
const text = (path) => { try { return readFileSync(path, "utf8"); } catch { return ""; } };

const kept = new Map();
// free: the uploads the kit itself offers, each with maker and licence in one of these lists
function lines(kitRoot) {
  const data = (name) => join(kitRoot, "data", `${name}.json`);
  if (!kept.has(kitRoot)) kept.set(kitRoot, { limits: json(data("limits")), signs: json(data("cheap-signs")), free: ["sounds", "free-things", "meshes", "textures"].map((name) => text(data(name))).join("\n") });
  return kept.get(kitRoot);
}

// What --only and --fast mean: names of checks
export function wantedChecks({ only = null, fast = false } = {}) {
  if (only?.length) {
    const unknown = only.filter((one) => !GROUPS.includes(one) && !CHECKS.some((check) => check.name === one));
    if (unknown.length) return { unknown };
    return { list: CHECKS.filter((check) => only.includes(check.group) || only.includes(check.name)).map((check) => check.name) };
  }
  if (fast) return { list: CHECKS.filter((check) => FAST.includes(check.group) && check.name !== "wiring").map((check) => check.name) };
  return { list: CHECKS.map((check) => check.name) };
}

export async function runCheck(options) {
  const { root = null, config = {}, placePath = null, file = null, kitRoot, home, find = () => null, run, now = new Date(), fits = null, makers = false } = options;
  const started = performance.now(), { list: wanted } = wantedChecks(options), on = (...checks) => checks.some((check) => wanted.includes(check));
  const api = loadApi({ kitRoot, home }), { limits, signs, free } = lines(kitRoot);
  const found = [], skipped = new Map(), fine = new Map(), strict = !file;
  const skip = (check, why) => wanted.includes(check) && !skipped.has(check) && skipped.set(check, why);
  const needsPlace = on("wiring", "file", "settings", "parts", "scripts", "assets", "light", "world", "screens", "phone", "foreign", "brands", "english") || (on("cards") && root && hasCards(root));

  // 1. The map of the project says which file becomes what in the game. rbx make has written one; it counts while nothing changed.
  const project = root ? json(join(root, "default.project.json"), null) : null, lastMap = root ? join(root, "gen", "sourcemap.json") : "";
  let map = null, mapPath = null;
  if (root && !project && existsSync(join(root, "default.project.json"))) found.push(finding("broken-place", { file: "default.project.json", say: "default.project.json is no valid JSON, so no place can be made.", do: "Look for a missing comma or bracket, or bring back the last good state: rbx undo." }));
  if (root && project) {
    const rojo = find("rojo");
    if (fits === true && existsSync(lastMap)) mapPath = lastMap;
    else if (rojo) {
      mapPath = join(root, "out", "check", "sourcemap.json");
      mkdirSync(join(root, "out", "check"), { recursive: true });
      const end = await run(rojo, ["sourcemap", "default.project.json", "--include-non-scripts", "-o", mapPath], { cwd: root, timeout: 30_000 });
      if (end.code !== 0) {
        mapPath = null;
        const { say, do: todo, file: at, line } = explain(`${end.err}\n${end.out}`, root) ?? {};
        found.push(finding("broken-place", { file: at ?? "default.project.json", line, say: say ?? "Rojo cannot read the project.", do: todo }));
      }
    }
    if (!mapPath && existsSync(lastMap)) mapPath = lastMap;
    map = mapPath ? json(mapPath, null) : null;
  }

  // 2. The programs start now and work while we read
  const folders = root ? ["src"].filter((folder) => existsSync(join(root, folder)) && filesBelow(root, folder).length) : [];
  const units = file ? [] : root ? collect({ root, api, map, kitRoot }) : [];
  // for the makers of the kit (--kit): its own modules are looked at like files of the game
  if (makers) for (const unit of units) if (unit.kit) (unit.kit = false), (unit.original = undefined);
  const jobs = [];
  if (on("types")) jobs.push(folders.length ? types({ root, folders, run, program: find("luau-lsp"), kitRoot, map: mapPath, api, units }).then((end) => ["types", end]) : ["types", { skipped: "there is no folder src" }]);
  if (on("names")) jobs.push(folders.length ? names({ root, folders, run, lute: find("lute"), selene: find("selene"), kitRoot, home, api, units }).then((end) => ["names", end]) : ["names", { skipped: "there is no folder src" }]);
  const tests = root && on("tests") ? filesBelow(root, "tests", /\.test\.luau?$/) : [];
  if (tests.length) jobs.push(ownTests({ root, files: tests, run, lune: find("lune") }).then((end) => ["tests", end]));

  let windows = 0; // how many windows were calculated
  if (root && on("windows") && !makers) {
    jobs.push(ownFaults({ root, kitRoot, find, run }).then(({ findings, count: many, skipped: why }) => {
      windows = many;
      if (why) return ["windows", { skipped: why }];
      return ["windows", { findings: findings.map((one) => finding(one.state === "bad" ? "window-fault" : "window-question", { say: `${one.screen}: ${one.say}${one.sizes.length === 1 ? ` (${one.sizes[0]})` : ""}`, path: one.path || undefined, do: one.do })) }];
    }));
  }

  // 3. The finished place
  let place = null, scene = null;
  const path = file ?? placePath;
  if (path && existsSync(path) && (file || needsPlace)) {
    try {
      place = readPlace(path);
      scene = sceneOf(place, api);
    } catch (error) {
      if (error instanceof NeedsNewerNode) for (const check of ["file", "settings", "parts", "scripts", "assets", "light", "world", "screens", "phone"]) skip(check, error.message);
      else found.push(finding("broken-place", { say: `${basename(path)} cannot be read: ${error instanceof PlaceFault ? error.message : "it is damaged"}.`, file: file ? null : `out/${basename(path)}`, do: file ? "Load it again from where it came, or save it again in Studio." : undefined }));
    }
  }
  if (!place && !file) for (const check of ["wiring", "file", "settings", "parts", "scripts", "assets", "light", "world", "screens", "phone"]) skip(check, path && existsSync(path) ? "the place cannot be read" : "there is no place yet: rbx make");
  // a project of code alone: the world lies in a place on Roblox, and nothing can be said about it here
  const empty = Boolean(place) && !file && !scene.parts.length;
  if (empty) for (const check of ["wiring", "parts", "world", "phone"]) skip(check, "the place holds no world, not a single part");
  if (file && place) units.push(...fromPlace(place, api));
  // a model is no game: nothing is said about light, spawn or money
  const model = Boolean(file && place && !place.service("Workspace")), leave = new Set(model ? ["types", "names", "wiring", "settings", "scripts", "light", "world", "screens", "phone", "money", "chat"] : file ? ["types", "names"] : []);
  if (file && !place) for (const { name } of CHECKS) if (name !== "file") leave.add(name); // nothing was read, so nothing can be said
  if (place && !file && on("file")) {
    const newest = Math.max(...["default.project.json", ...units.filter((unit) => !unit.test).map((unit) => unit.file), ...filesBelow(root, "world", /./)].map((one) => { try { return statSync(join(root, one)).mtimeMs; } catch { return 0; } }));
    const old = fits === null ? newest > statSync(path).mtimeMs + 2000 : !fits;
    if (old) found.push(finding("stale-place", { say: `out/${basename(path)} is older than the files of the project.`, file: `out/${basename(path)}` }));
  }

  // 4. Our own rules
  const lists = messageLists(units), uses = messageUses(units, lists), hasNet = lists.length > 0 || units.some((unit) => unit.kit && /Net\.luau$/.test(unit.file));
  const broken = units.filter((unit) => !unit.foreign && unit.original !== "same" && unit.fault);
  const utf = "Save it as UTF-8 without BOM. Windows PowerShell 5 does it with [IO.File]::WriteAllText($path, $text), but not with > and not with Out-File.";
  for (const unit of units) if (unit.letters === "mark") found.push(finding("syntax", { file: unit.file, line: 1, say: "The file begins with an invisible mark (BOM) that some Windows programs write, and Roblox cannot read it.", do: utf }));
  for (const unit of broken) found.push(unit.letters === "wide" ? finding("syntax", { file: unit.file, line: 1, say: "The file is saved as UTF-16, two bytes for each letter, and Roblox cannot read it.", do: utf }) : finding("syntax", { file: unit.file, line: unit.fault.line, say: `This cannot be read: ${unit.fault.message}.` }));
  if (on("types") && root) found.push(...strictness(units, json(join(root, ".luaurc"), {})));
  if (on("habits")) {
    const legacy = project ? project.emitLegacyScripts !== false : false;
    for (const unit of units) {
      if (unit.original === "same") continue;
      if (unit.kit && unit.original === "changed") found.push(finding("kit-changed", { file: unit.file, say: "This copy of a kit file was changed by hand." }));
      if (unit.kit && unit.original === "own") found.push(finding("kit-changed", { file: unit.file, say: "This file is yours, but it lies in a Kit folder, and those are replaced as a whole.", do: "Move it to Services, Controllers or Shared." }));
      found.push(...habits(unit, { api, legacy }));
    }
  }
  if (on("habits")) found.push(...saves(units));
  if (on("wiring")) found.push(...wiringOfMessages(units, lists, uses));
  if (on("wiring") && place && !empty) found.push(...wiring(units, { place, api }), ...(root ? deafMarks(units, { place }) : []));
  if (on("dates")) found.push(...dates(units, { api, place, limits, now }));
  if (on("messages")) {
    const raw = safetyOfMessages(units.filter((unit) => unit.original !== "same"), lists, uses);
    // a game that was made without the kit: one word about it is enough, the real holes are told one by one
    const [first, ...more] = hasNet ? [] : raw.filter((one) => one.rule === "raw-remote");
    found.push(...(first ? raw.filter((one) => one.rule !== "raw-remote") : raw));
    if (first) found.push({ ...first, state: "look", count: more.length + 1, more: more.map(({ file: at, line }) => ({ file: at, line })), say: `${more.length ? `${more.length + 1} times a remote is made or heard` : "A remote is made or heard"} without Net.`, do: "Look whether each one checks sender, values and speed; in a new game Net.define of the kit does it." });
  }
  if (on("secrets", "foreign")) {
    const files = root ? ["rbxkit.json", "default.project.json", "code.project.json", "GAME.md"].filter((one) => existsSync(join(root, one))).map((one) => ({ file: one, text: text(join(root, one)) })) : [];
    found.push(...foreign(units.filter((unit) => unit.original !== "same"), { place, map: file ? null : map, files }));
  }
  let texts = [];
  if (on("english", "brands", "money", "chat", "age", "screens", "world")) texts = collectTexts({ units, lists, place, config, api });
  if (on("english")) found.push(...english({ units, texts, config, signs, place }));
  if (on("brands", "money", "chat", "age")) found.push(...platform({ units, texts, lists, uses, place, config, limits }));
  let uploads = [], cost = null;
  if (place && on("file", "settings", "parts", "scripts", "assets")) {
    const end = placeRules({ place, scene, api, limits, credits: root ? `${text(join(root, "CREDITS.md"))}\n${text(join(root, "assets.json"))}\n${text(join(root, "world", "kit", "meshes.json"))}\n${free}` : "", strict });
    uploads = end.uploads;
    found.push(...(empty ? end.findings.filter((one) => one.check !== "parts") : model ? end.findings.filter((one) => one.check !== "scripts") : end.findings));
    if (model && units.length) found.push(finding("script-in-model", { path: units[0].file, state: "look", count: units.length, more: units.slice(1).map((unit) => ({ path: unit.file })), say: `The model carries ${count(units.length, "script")}: ${units.slice(0, 3).map((unit) => unit.file).join(", ")}${units.length > 3 ? " and others" : ""}.`, do: "Read them all before the model comes into the game. Delete each one the model works without." }));
  }
  let covered = new Set();
  if (place?.service("Workspace") && on("parts", "light", "world", "screens")) {
    if (on("light", "world", "screens")) found.push(...looks({ place, scene, units, texts, signs, config }));
    const made = root ? worldCheck(json(join(root, "gen", "world-check.json"), null)) : null;
    if (made) found.push(...made.findings), (covered = made.covers);
  }
  if (root && on("wiring", "assets") && units.some((unit) => !unit.kit && !unit.tool && /\b(Effects|Sounds|Feel|Motion|Figures|Footsteps)\b/.test(unit.text))) {
    // which effects, sounds and movements the scripts ask for, and who hears the sounds: the list makers know it best
    const RULE = { "feel-names": "feel-name", "silent-sounds": "silent-sound", "store-sounds": "unheard-sound" };
    let rows = [];
    try { rows = feelRows(kitRoot, root); } catch { /* a kit without these lists */ }
    for (const { name, state, say, file: at, line, do: todo } of rows) if (state !== "ok" && RULE[name]) found.push(finding(RULE[name], { state, say, file: at, line, do: todo ? todo.replace(/([^.!?])$/, "$1.") : undefined }));
  }
  if (root && on("assets")) for (const { state, say, file: at, line, do: todo } of readAssets(root).rows) found.push(finding("asset-list", { state, say, file: at, line, do: todo }));
  const cards = root && on("cards") && hasCards(root) ? readCards(root, kitRoot) : null;
  if (cards) found.push(...judge(cards, { known: knownNames(kitRoot), world: empty ? null : worldOf(place, units) }));
  if (place?.service("Workspace") && !empty && on("phone")) {
    cost = phone({ place, scene, limits });
    found.push(...cost.findings);
    fine.set("phone", cost.say);
  }

  const unread = broken[0] ?? units.find((unit) => unit.letters === "mark");
  for (const [check, end] of await Promise.all(jobs)) {
    if (end.skipped) skip(check, unread && / stopped: /.test(end.skipped) ? `first repair ${unread.file}, which cannot be read` : end.skipped);
    else found.push(...end.findings);
  }

  if (place?.damaged.length) found.push(finding("broken-place", { say: `${basename(path)} is damaged: ${count(place.damaged.length, "column")} of settings cannot be read (first ${place.damaged[0]}).`, file: file ? null : `out/${basename(path)}` }));

  // 5. One finding for one mistake
  const once = unite(found.filter((one) => wanted.includes(one.check) && !covered.has(one.rule)));
  const { left, allowed } = allow(once, units, config);
  const checked = units.filter((unit) => !unit.tool && !unit.foreign && unit.original !== "same").length;
  const say = {
    types: `${count(checked, "file")} ${checked === 1 ? "fits its" : "fit their"} types.`,
    names: `Every name exists in engine ${api.version.split(".").slice(0, 2).join(".")}.`, habits: "No slip found that the other checkers miss.",
    wiring: `${count([...lists].reduce((sum, list) => sum + list.lines.size, 0), "message")}, and every name, tag and attribute that a script looks for exists.`, tests: `${count(tests.length, "test file")} of the game ${tests.length === 1 ? "passes" : "pass"}.`, dates: "Nothing is used that Roblox is about to end.",
    messages: "Every message from players is checked before it is used.", secrets: "No key, webhook or login stands in a file.", foreign: "No foreign or hidden code.",
    file: "The engine knows every class and property.", settings: "Streaming, light, chat and materials are set as in a new place of today.", parts: !scene ? "" : model ? `${count(scene.parts.length, "part")}, none of them strange.` : `${count(scene.parts.length, "part")} ${scene.parts.length === 1 ? "stands" : "stand"} fast, a spawn is there.`, scripts: "Every script stands where it runs.",
    assets: uploads.length ? `${count(uploads.length, "upload")}, and the maker of each is known.` : "Nothing has to be uploaded.", light: "The light is not that of an empty place.", world: "None of the cheap signs that can be counted.", screens: "None of the cheap signs that can be counted.",
    windows: `${count(windows, "window")} calculated on a phone and a monitor: nothing cut off, too small, hidden or uneven. Whether they are beautiful, the pictures of rbx screens must say.`,
    phone: cost?.say ?? "", brands: "No name of others found.", money: "Nothing against the rules for Robux found.", chat: "No talk between players past the chat of Roblox.", age: "Nothing found that raises the age.", english: `${count(texts.length, "text")} read, no mistake found.`,
    cards: cards ? `${count(cards.cards.length, "card")}, and each of them has its purpose. It counts; whether a reason is good, eyes must say.` : "",
  };
  const rows = [];
  for (const { name, group } of CHECKS) {
    if (!wanted.includes(name) || leave.has(name) || (name === "tests" && !tests.length) || (name === "cards" && !cards) || (name === "windows" && !windows && !skipped.has(name) && !left.some((one) => one.check === name))) continue;
    const mine = left.filter((one) => one.check === name).sort((a, b) => (a.state === b.state ? 0 : a.state === "bad" ? -1 : 1));
    if (skipped.has(name)) rows.push({ name, group, state: "skipped", say: `Not checked: ${skipped.get(name)}.`, do: /not installed|installed$/.test(skipped.get(name)) ? "rbx doctor --fix" : undefined });
    else if (!mine.length) rows.push({ name, group, state: "ok", say: say[name] });
    else if (name === "phone" && mine.every((one) => one.state !== "bad") && cost) rows.push({ name, group, state: "look", say: cost.say });
    for (const { check, ...one } of mine) rows.push({ name, group, ...one });
  }
  const sum = (state) => rows.filter((row) => row.state === state).length, full = wanted.length === CHECKS.length && !file && !makers;
  return { ok: full && !sum("bad") && !sum("skipped"), full, bad: sum("bad"), look: sum("look"), skipped: sum("skipped"), checks: wanted, seconds: Math.round((performance.now() - started) / 10) / 100, engine: api.version, rows, accepted: allowed, ...(cost ? { phone: cost.numbers } : {}) };
}

const count = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;

// The same mistake seen by two checkers is told once, by the one that names the right word.
function unite(list) {
  const byLine = new Map(), out = [], at = (one) => (one.file && one.line ? `${one.file}:${one.line}` : null);
  for (const one of list) { const key = at(one); if (key) byLine.set(key, [...(byLine.get(key) ?? []), one]); }
  const seen = new Map();
  for (const one of list) {
    const beside = (byLine.get(at(one)) ?? []).filter((other) => other !== one);
    const lute = beside.find((other) => other.code && other.check === "names");
    if (one.check === "types" && lute && lute.state === "bad" && ["engine-name", "type", "engine-old"].includes(one.rule)) continue;
    if (one.check === "types" && one.rule === "engine-old" && lute) continue;
    // our own sentence names the new way, the general one only says "old"
    if (one.rule === "engine-old" && beside.some((other) => ["old-wait", "old-mover", "old-input", "avatar-joint"].includes(other.rule))) continue;
    if (one.check === "types" && beside.some((other) => other.rule === one.rule && other.check === "habits")) continue;
    if (one.rule === "syntax" && seen.has(`syntax|${one.file}`)) continue;
    if (one.check === "types" && one.rule === "lint" && list.some((other) => other.rule === "syntax" && other.file === one.file)) continue;
    // copies of one script in many models: told once, with the number
    const key = `${one.rule}|${one.rule === "syntax" ? one.file : at(one) ?? one.path}|${one.rule === "syntax" ? "" : one.say}`, twin = `${one.rule}|${one.say}|${one.line}`;
    if (seen.has(key)) continue;
    const other = one.file && one.line ? seen.get(twin) : null;
    if (other && other.file !== one.file && other.file.split("/").pop() === one.file.split("/").pop()) { (other.more ??= []).push({ file: one.file, line: one.line }); continue; }
    seen.set(key, one);
    if (one.rule === "syntax") seen.set(`syntax|${one.file}`, one);
    seen.set(twin, one);
    out.push(one);
  }
  return out;
}

// What the person has looked at and found right: a comment at the line, or "accepted" in rbxkit.json with the reason
function allow(list, units, config) {
  const marks = new Map(), general = config?.accepted ?? {}, allowed = [], left = [], byFile = new Map(units.map((unit) => [unit.file, unit]));
  const marksOf = (file) => { if (!marks.has(file)) marks.set(file, byFile.has(file) ? accepted(byFile.get(file)) : []); return marks.get(file); };
  const never = new Set(["secrets", "foreign"]);
  for (const one of list) {
    const mark = one.file && marksOf(one.file).find((other) => other.rule === one.rule && other.line === one.line), reason = general[one.rule] ?? general[`${one.rule}:${one.kind}`], why = mark?.why || (typeof reason === "string" ? reason.trim() : "");
    if (!why || (never.has(one.check) && one.state === "bad")) left.push(one);
    else allowed.push({ rule: one.rule, file: one.file, line: one.line, path: one.path, say: one.say, why });
  }
  return { left, allowed };
}
