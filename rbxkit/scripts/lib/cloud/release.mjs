// Everything a project knows about its versions on Roblox lies in the folder release/:
//   release/copies/0003-2026-12-23-my-game.rbxl   a copy of every version that went out, on the person's own computer
//   release/RELEASES.md                           number, day, note, version on Roblox and the way back, for people
//   .rbxkit/releases.json                         the same for the kit, with what the files were then. It lies there because
//                                                 "rbx undo" brings back old files, and what went out cannot be undone.
// Why a copy: when Roblox takes a game down, its makers are often locked out of the file as well.
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { hash, hashes, patient, readJson, walk, writeJson, writeWhole } from "../core/files.mjs";
import { changes } from "../core/history.mjs";
import { listed, plural } from "../core/words.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const SKIP = new Set(["gen", "out", ".rbxkit", ".git", ".github", "node_modules", ".vscode", ".idea", "release"]);

export const releaseFolder = (project) => project.path("release");
const logFile = (project) => project.path(".rbxkit", "releases.json");
export const readLog = (project) => readJson(logFile(project), { releases: [] });
export const lastRelease = (project, kind = "live") => readLog(project).releases.filter((one) => one.kind === kind).at(-1) ?? null;
export const filesNow = (project) => hashes(project.root, walk(project.root, { skip: SKIP }));

const nextFile = (project) => join(releaseFolder(project), "copies", "next.rbxl");
const fileOf = (project, one) => join(releaseFolder(project), "copies", one.file);
export const copyOf = (project, number) => { const one = readLog(project).releases.find((entry) => entry.number === number); return one && existsSync(fileOf(project, one)) ? { ...one, path: fileOf(project, one) } : null; };

// Puts the place aside, so that exactly what was shown is what goes out later.
export function keepNext(project, from) {
  const to = nextFile(project);
  mkdirSync(dirname(to), { recursive: true });
  copyFileSync(from, to);
  return to;
}
export const dropNext = (project) => rmSync(nextFile(project), { force: true });

const day = (time) => new Date(time).toISOString().slice(0, 10);

// Writes the finished release down and gives the copy its lasting name.
export function writeRelease(project, { kind, version, universe, place, note, facts, files, by }) {
  const log = readLog(project), at = new Date().toISOString(), number = (log.releases.at(-1)?.number ?? 0) + 1;
  const file = `${String(number).padStart(4, "0")}-${day(at)}-${project.config.name}.rbxl`, from = nextFile(project);
  if (existsSync(from)) patient(() => renameSync(from, join(dirname(from), file)));
  const entry = { number, at, kind, version, universe, place, note, by, file, sum: hash(readFileSync(join(dirname(from), file))), facts, files };
  log.releases.push(entry);
  writeJson(logFile(project), log);
  writeWhole(join(releaseFolder(project), "RELEASES.md"), diary(project, log));
  tidy(project, log);
  return entry;
}

// Test versions pile up quickly: the last five are enough. Copies of the real game are never deleted by the kit.
function tidy(project, log) {
  const old = log.releases.filter((one) => one.kind === "test").slice(0, -5);
  for (const one of old) rmSync(fileOf(project, one), { force: true });
}

function diary(project, log) {
  const rows = log.releases.filter((one) => one.kind === "live").reverse();
  return `# Versions of ${project.config.title ?? project.config.name}\n\nWritten by rbx publish. Every version lies as a file in release/copies.\nBack to an older one: rbx publish --copy NUMBER. It asks before it does anything.\n\n${rows.length === 0 ? "The real game was not published yet.\n" : rows.map((one) => `## ${one.number}, ${day(one.at)}\n\n${one.note || "No note."}\n\nVersion on Roblox: ${one.version ?? "not known"}. File: release/copies/${one.file}\n`).join("\n")}`;
}

const GROUPS = [["Code", /^src\/.*\.luau?$/], ["World", /^world\//], ["Settings", /^(default|code)\.project\.json$|^\.luaurc$|^rbxkit\.json$/], ["Tests", /^tests\//], ["Texts of the project", /\.md$/]];

// What is different from the last version that went out, in sentences. before = its files, facts = counted objects then and now.
export function whatChanges(before, now, factsBefore, factsNow) {
  if (!before) return ["This is the first version that goes out from this project."];
  const lines = [], list = changes(before, now);
  for (const [title, fits] of [...GROUPS, ["Other files", null]]) {
    const mine = list.filter(({ file }) => (fits ? fits.test(file) : !GROUPS.some(([, other]) => other.test(file))));
    if (mine.length === 0) continue;
    const names = (how) => mine.filter((one) => one.how === how).map(({ file }) => file.split("/").pop().replace(/\.(server|client)?\.?luau?$/, "")), say = [];
    for (const [how, word] of [["changed", "changed"], ["new", "new"], ["gone", "gone"]]) { const all = names(how); if (all.length > 0) say.push(`${all.length} ${word} (${all.length > 6 ? `${all.slice(0, 6).join(", ")} ...` : listed(all)})`); }
    lines.push(`${title}: ${say.join(", ")}`);
  }
  if (factsBefore && factsNow) {
    const count = [];
    for (const [name, a, b] of [["things", factsBefore.all, factsNow.all], ["parts", factsBefore.parts, factsNow.parts], ["scripts", factsBefore.scripts?.length, factsNow.scripts?.length]]) if (a !== b && a !== undefined) count.push(`${a} -> ${b} ${name}`);
    if (count.length > 0) lines.push(`In the place: ${count.join(", ")}`);
  }
  return lines.length > 0 ? lines : ["Nothing changed since the last version that went out."];
}

// Counts what lies in a place or model file. null when Lune is not there or cannot read the file.
export async function placeFacts(ctx, file) {
  const lune = ctx.tools.find("lune");
  if (!lune) return null;
  const { code, out } = await ctx.run(lune, ["run", join(here, "place-facts.luau"), file], { timeout: 60_000 });
  if (code !== 0) return null;
  try { return JSON.parse(out.trim().split("\n").pop()); } catch { return null; }
}

// Kinds of objects that the upload does not renew (rule cloud.not-updated). BaseWrap has two kinds.
const STUCK = { UnionOperation: "union", NegateOperation: "union", IntersectOperation: "union", PartOperation: "union", SurfaceAppearance: "SurfaceAppearance", EditableImage: "EditableImage", EditableMesh: "EditableMesh", WrapLayer: "WrapLayer", WrapTarget: "WrapTarget", WrapDeformer: "WrapDeformer" };
export function stuckThings(facts) {
  const count = {};
  for (const [name, many] of Object.entries(facts?.classes ?? {})) if (STUCK[name]) count[STUCK[name]] = (count[STUCK[name]] ?? 0) + many;
  return Object.entries(count).map(([name, many]) => plural(many, name));
}

export const copies = (project) => { try { return readdirSync(join(releaseFolder(project), "copies")).filter((name) => /^\d{4}-/.test(name)).sort(); } catch { return []; } };
