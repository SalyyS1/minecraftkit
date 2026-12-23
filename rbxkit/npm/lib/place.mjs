// One place, for example ~/.claude: what is there, what has to change, changing it, taking it away again.
// The written list (installed.json in the kit's own folder) holds the checksum of every file the kit put there. With it three things
// can be told apart: a file of the kit, a file of the kit that the person changed, and a file that was never the kit's.
// Rules: nothing that the person wrote is ever lost, nothing that is not in the list is ever removed, a break can be repeated.
import { existsSync, lstatSync, mkdirSync, readFileSync, readdirSync, realpathSync, renameSync, rmSync, rmdirSync, writeFileSync } from "node:fs";
import { dirname, join, posix } from "node:path";
import { patient, readJson } from "../../scripts/lib/core/files.mjs";
import { withLock } from "../../scripts/lib/core/lock.mjs";
import { checksum } from "./contents.mjs";

const NOTE = "Written by the installer of RBXKit: every file it put here, with its checksum. Its command uninstall removes exactly these files.";

// A file is either the old one or the whole new one. What a break leaves half written has this ending, so the next run finds it.
const PART = ".rbxkit-part";
function write(path, data) {
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path + PART, data);
  patient(() => renameSync(path + PART, path));
}
const writeList = (place, list) => write(join(place.root, place.list), `${JSON.stringify({ kit: "rbxkit", note: NOTE, ...list }, null, 2)}\n`);
const clearParts = (place, paths) => { const link = linkFinder(place); for (const path of [place.list, ...paths]) if (!link(path)) rmSync(join(place.root, path) + PART, { force: true }); };

const sumOf = (path) => { try { return checksum(readFileSync(path)); } catch (error) { if (["ENOENT", "ENOTDIR"].includes(error.code)) return null; throw error; } };
const kind = (path) => { try { return lstatSync(path); } catch { return null; } };
export const realPath = (path) => { try { return realpathSync.native(path); } catch { return path; } };

export function readList(place) {
  const list = readJson(join(place.root, place.list), null);
  return list?.kit === "rbxkit" && list.files && typeof list.files === "object" ? list : null;
}

// 1 when a is newer, -1 when it is older, 0 when both are the same.
export function newer(a, b) {
  const [x, y] = [a, b].map((text) => String(text ?? "0").split(/[.-]/).map((part) => Number(part) || 0));
  for (let i = 0; i < Math.max(x.length, y.length); i++) if ((x[i] ?? 0) !== (y[i] ?? 0)) return (x[i] ?? 0) > (y[i] ?? 0) ? 1 : -1;
  return 0;
}

// The kit's own folders and files in this place: skills/rbxkit, skills/rbx-world, commands/rbx.md ...
const tops = (paths) => [...new Set(paths.map((path) => path.split("/").slice(0, 2).join("/")))];

// Finds links from there on downwards. Whoever puts a link there (to a checkout, to a folder with settings) wants to keep it, and
// writing through it would change files somewhere else. Links above that are fine: on macOS and on some Linux systems the home folder
// or the folder for temporary files itself lies behind one.
function linkFinder(place) {
  const known = new Map();
  const link = (path) => {
    if (!path.includes("/")) return null;
    if (!known.has(path)) known.set(path, link(posix.dirname(path)) ?? (kind(join(place.root, path))?.isSymbolicLink() ? path : null));
    return known.get(path);
  };
  return link;
}

// What has to happen with each file. Nothing is written here.
//   same     is there already                       add     is missing
//   renew    an older file of the kit               yours   changed by the person, and this version of the kit has no news for it: stays
//   both     changed by the person and by the kit: the person's file is kept aside, the new one comes in
//   foreign  lies at this path but is not from the kit: is left alone
//   gone     no longer part of the kit              goneYours  the same, but changed by the person: is kept aside
export function compare(place, wanted) {
  const list = readList(place), rows = [];
  const link = linkFinder(place), links = [...new Set([place.list, ...wanted.keys()].map(link).filter(Boolean))], linked = (path) => link(path) !== null;
  const known = (path) => [list?.files[path] ?? []].flat();
  for (const [path, file] of wanted) {
    if (linked(path)) continue;
    const there = sumOf(join(place.root, path)), ours = known(path);
    if (there === file.sum) rows.push({ path, state: "same" });
    else if (there === null) rows.push({ path, state: "add" });
    else if (ours.includes(there)) rows.push({ path, state: "renew" });
    else if (ours.includes(file.sum) && list.state === "done") rows.push({ path, state: "yours" });
    else if (ours.length > 0 || isKits(place, path)) rows.push({ path, state: "both" });
    else rows.push({ path, state: "foreign" });
  }
  for (const path of Object.keys(list?.files ?? {})) {
    if (wanted.has(path) || linked(path)) continue;
    const there = sumOf(join(place.root, path));
    if (there !== null) rows.push({ path, state: known(path).includes(there) ? "gone" : "goneYours" });
  }
  const changes = rows.filter((row) => !["same", "yours", "foreign"].includes(row.state));
  return { list, rows, links, linked: linked(place.list), changes, version: list?.version ?? null, whole: changes.length === 0 && list?.state === "done" };
}

// A file at one of our paths that no list names: from an install whose list was lost, or from somebody else?
function isKits(place, path) {
  if (path.startsWith(`${place.skills}/rbxkit/`)) return true;
  try { return /rbxkit/i.test(readFileSync(join(place.root, path), "utf8")); } catch { return false; }
}

// Null when files can be written there, otherwise the error. Makes the folder when it is missing.
export function writeTest(folder) {
  const probe = join(folder, `.rbxkit-try-${process.pid}`);
  try {
    mkdirSync(folder, { recursive: true });
    mkdirSync(probe, { recursive: true });
    rmdirSync(probe);
    return null;
  } catch (error) { return error; }
}

// Folders that are not there yet, seen from the place ("" is the place itself, ".." the folder above), the deepest first,
// so that uninstall can remove what install made.
function missingFolders(place) {
  const above = [];
  for (let folder = place.root, name = ""; !existsSync(folder) && dirname(folder) !== folder; folder = dirname(folder), name = name ? `../${name}` : "..") above.push(name);
  return [place.commands, place.skills].filter((path) => path && !existsSync(join(place.root, path))).concat(above);
}

function keepAside(place, path, folder) {
  let to = join(folder, place.id, path);
  for (let i = 2; existsSync(to); i++) to = join(folder, place.id, `${path}.${i}`);
  write(to, readFileSync(join(place.root, path)));
  return to;
}

const remove = (path) => patient(() => rmSync(path, { force: true }));

// Removes empty folders from the file upwards, never the skills or commands folder itself.
function tidy(place, path) {
  for (let folder = posix.dirname(path); folder.includes("/"); folder = posix.dirname(folder)) {
    try { if (readdirSync(join(place.root, folder)).length > 0) return; rmdirSync(join(place.root, folder)); } catch { return; }
  }
}

// One at a time in each place. busy when another window works there for more than a minute.
async function alone(place, work, waiting) {
  const lock = join(place.root, ".rbxkit-lock"), there = kind(lock);
  // No install takes ten minutes. After a restart of the computer the number in an old lock can belong to any other program.
  if (there && Date.now() - there.mtimeMs > 10 * 60_000) rmSync(lock, { recursive: true, force: true });
  const end = await withLock(lock, work, { wait: 60_000, waiting });
  return end.busy ? { busy: true } : end.value;
}

// Brings the place to the wanted state. aside = folder for files of the person that have to make room.
export async function install(place, wanted, version, { aside, waiting } = {}) {
  const made = missingFolders(place), trouble = writeTest(place.root);
  if (trouble) return { error: trouble };
  return alone(place, () => {
    const plan = compare(place, wanted), kept = [];
    if (plan.linked) return { plan, kept, linked: true };
    const folders = plan.list?.folders ?? made, at = new Date().toISOString();
    const files = {};
    for (const row of plan.rows) if (row.state !== "foreign") files[row.path] = wanted.has(row.path) ? wanted.get(row.path).sum : null;
    if (plan.whole && newer(version, plan.version) === 0) return { plan, kept, wrote: 0 };
    if (plan.list?.state !== "done") clearParts(place, Object.keys(files));
    // First the list, with every checksum that may lie there while the work is going on. After a break the next run knows its files.
    const both = Object.fromEntries(Object.entries(files).map(([path, sum]) => [path, [...new Set([sum, ...[plan.list?.files[path] ?? []].flat()].filter(Boolean))]]));
    writeList(place, { version, state: "unfinished", at, folders, files: both });
    for (const { path, state } of plan.changes) {
      const to = join(place.root, path);
      if (state === "both" || state === "goneYours") kept.push({ path, to: keepAside(place, path, aside) });
      if (state === "gone" || state === "goneYours") { remove(to); tidy(place, path); } else write(to, readFileSync(wanted.get(path).from));
    }
    const missing = [...wanted.keys()].filter((path) => path in files && !existsSync(join(place.root, path)));
    if (missing.length > 0) return { plan, kept, vanished: missing };
    writeList(place, { version, state: "done", at, folders, files: Object.fromEntries(Object.entries(files).filter(([, sum]) => sum)) });
    return { plan, kept, wrote: plan.changes.length };
  }, waiting);
}

// Takes away what the list names. Changed files go aside, files that are not in the list stay.
export async function uninstall(place, { aside, waiting } = {}) {
  if (!readList(place) || linkFinder(place)(place.list)) return { none: true };
  const trouble = writeTest(place.root);
  if (trouble) return { error: trouble };
  const end = await alone(place, () => {
    const list = readList(place), link = linkFinder(place), kept = [];
    if (!list) return { none: true };
    let removed = 0;
    clearParts(place, Object.keys(list.files));
    for (const [path, sums] of Object.entries(list.files)) {
      if (link(path)) continue;
      const there = sumOf(join(place.root, path));
      if (there === null) { tidy(place, path); continue; }
      if (![sums].flat().includes(there)) kept.push({ path, to: keepAside(place, path, aside) });
      remove(join(place.root, path));
      tidy(place, path);
      removed += 1;
    }
    remove(join(place.root, place.list));
    tidy(place, place.list);
    return { removed, kept, folders: list.folders ?? [], left: leftovers(place, tops([place.list, ...Object.keys(list.files)])) };
  }, waiting);
  // Folders that the kit made go too, when nobody else put something in.
  for (const path of end.folders ?? []) { try { rmdirSync(join(place.root, path)); } catch { /* somebody uses it */ } }
  return end;
}

// Files in the folders of the kit that the kit did not put there.
function leftovers(place, folders) {
  const found = [];
  const go = (path) => { for (const row of readdirSync(join(place.root, path), { withFileTypes: true })) row.isDirectory() ? go(`${path}/${row.name}`) : found.push(`${path}/${row.name}`); };
  for (const folder of folders) if (kind(join(place.root, folder))?.isDirectory()) go(folder);
  return found;
}

// The folder of the kit without a list: copied by hand, or the list was lost. Whole folders with that name are ours, but not proven.
export const unlisted = (place) => !readList(place) && Boolean(place.skills) && existsSync(join(place.root, place.skills, "rbxkit", "kit.json"));
export const folderOf = (place) => join(place.root, dirname(place.list));
