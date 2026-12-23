// Where an update keeps the previous kit: ~/.minecraftkit/backups/<date>-<version>/<place>/<name>.
//
// Assistants load everything in their skills and commands folders, so a backup there shows up as a second
// copy of the kit. ~/.minecraftkit also holds files of the user: only the backups/ folder in it is ever
// listed, read or written here. scripts/install-global.ps1 follows the same rules.
import { createHash } from "node:crypto";
import {
  cpSync, existsSync, lstatSync, mkdirSync, readdirSync, readFileSync, readlinkSync, realpathSync, renameSync, rmdirSync, rmSync,
  writeFileSync
} from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";

export const KEPT_BACKUPS = 3;
export const EARLIER_FOLDER = "earlier-installers";
const SCHEME = "minecraftkit-backup-1";
const INFO_FILE = "backup.json";
const SET_NAME = /^\d{8}-\d{6}-(?:\d+\.\d+\.\d+|unknown)(?:-\d+)?$/;
// What earlier installers left beside the skills: <name>.backup-<date>-<time>-<32 hex digits>.
const EARLIER_NAME = /^(?:minecraftkit|mc(?:-[a-z0-9]+)*|mc\.md)\.backup-\d{8}-\d{6}-[0-9a-f]{32}$/;

/** Where the home folder really lies: on some Linux systems (Fedora Silverblue, Bazzite) /home is a link of the system to /var/home. */
export function homeFolder() {
  try { return realpathSync(homedir()); } catch { return homedir(); }
}

export function defaultBackupsRoot(home = homeFolder()) {
  return join(home, ".minecraftkit", "backups");
}

function entryAt(path) {
  return lstatSync(path, { throwIfNoEntry: false });
}

/** Everything below a path with its content, so that a copy can be compared with its source. */
function fingerprint(path, relative = "") {
  const stat = lstatSync(path);
  if (stat.isSymbolicLink()) return [`${relative}|link|${readlinkSync(path)}`];
  if (stat.isDirectory()) {
    return [`${relative}|folder`, ...readdirSync(path).sort().flatMap((name) => fingerprint(join(path, name), `${relative}/${name}`))];
  }
  if (!stat.isFile()) throw new Error(`Unsupported special file: ${path}`);
  return [`${relative}|${stat.size}|${createHash("sha256").update(readFileSync(path)).digest("hex")}`];
}

/** Move a file or folder. On another disk: copy, compare, and only then remove the source. */
export function movePath(source, destination, { rename = renameSync, remove = rmSync } = {}) {
  if (entryAt(destination)) throw new Error(`Refusing to overwrite: ${destination}`);
  mkdirSync(dirname(destination), { recursive: true });
  try {
    rename(source, destination);
    return;
  } catch (error) {
    if (error.code !== "EXDEV") throw error;
  }
  try {
    cpSync(source, destination, { recursive: true, verbatimSymlinks: true, preserveTimestamps: true, errorOnExist: true, force: false });
    if (fingerprint(source).join("\n") !== fingerprint(destination).join("\n")) {
      throw new Error(`The copy differs from its source: ${source}`);
    }
  } catch (error) {
    rmSync(destination, { recursive: true, force: true });
    throw error;
  }
  try {
    remove(source, { recursive: true, force: true });
  } catch (error) {
    // The copy is complete, the source may be half gone: the caller has to restore from the copy.
    throw Object.assign(error, { copied: true });
  }
}

export function installedVersion(kitFolder) {
  try {
    const version = JSON.parse(readFileSync(join(kitFolder, "manifest.json"), "utf8")).version;
    return /^\d+\.\d+\.\d+$/.test(version) ? version : "unknown";
  } catch {
    return "unknown";
  }
}

export function newSetPath(backupsRoot, stamp, version) {
  for (let number = 1; ; number += 1) {
    const path = join(backupsRoot, `${stamp}-${version}${number > 1 ? `-${number}` : ""}`);
    if (!entryAt(path)) return path;
  }
}

/** Create the folder of one update. ``keep`` protects it from pruning because it holds a file of the user. */
export function createSet(setPath, { version, keep }) {
  mkdirSync(dirname(setPath), { recursive: true, mode: 0o700 });
  mkdirSync(setPath, { mode: 0o700 });
  writeFileSync(join(setPath, INFO_FILE), `${JSON.stringify({ scheme: SCHEME, version, keep }, null, 2)}\n`, { flag: "wx" });
}

/** After a rollback: remove the set's own file and empty folders; anything that is still in it stays. */
export function discardEmptySet(setPath) {
  if (!entryAt(setPath)) return;
  const folders = readdirSync(setPath).filter((name) => name !== INFO_FILE);
  for (const name of folders) {
    try { rmdirSync(join(setPath, name)); } catch {}
  }
  if (readdirSync(setPath).some((name) => name !== INFO_FILE)) return;
  rmSync(join(setPath, INFO_FILE), { force: true });
  rmdirSync(setPath);
}

function readInfo(setPath) {
  try {
    const info = JSON.parse(readFileSync(join(setPath, INFO_FILE), "utf8"));
    return info.scheme === SCHEME ? info : null;
  } catch {
    return null;
  }
}

/** Remove all but the newest backups of this scheme. Returns warnings; a failure here never fails an install. */
export function pruneSets(backupsRoot, currentSet) {
  if (!entryAt(backupsRoot)?.isDirectory()) return [];
  const warnings = [];
  const sets = readdirSync(backupsRoot, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && SET_NAME.test(entry.name))
    .map((entry) => join(backupsRoot, entry.name))
    .filter((path) => path !== currentSet)
    .filter((path) => readInfo(path)?.keep === false)
    .sort()
    .reverse();
  for (const path of sets.slice(currentSet ? KEPT_BACKUPS - 1 : KEPT_BACKUPS)) {
    try {
      rmSync(path, { recursive: true });
    } catch (error) {
      warnings.push(`Could not remove the old backup ${path}: ${error.message}`);
    }
  }
  return warnings;
}

/** Move the backups that earlier installers left beside the skills. They are never deleted. */
export function moveEarlierBackups(backupsRoot, places, options = {}) {
  const moved = [];
  const warnings = [];
  for (const { place, root } of places) {
    if (!entryAt(root)?.isDirectory()) continue;
    for (const name of readdirSync(root).filter((item) => EARLIER_NAME.test(item)).sort()) {
      const source = join(root, name);
      try {
        if (lstatSync(source).isSymbolicLink()) throw new Error("it is a symbolic link");
        let destination = join(backupsRoot, EARLIER_FOLDER, place, name);
        for (let number = 2; entryAt(destination); number += 1) {
          destination = join(backupsRoot, EARLIER_FOLDER, place, `${name}-${number}`);
        }
        movePath(source, destination, options);
        moved.push(destination);
      } catch (error) {
        warnings.push(`Could not move the earlier backup ${source}: ${error.message}`);
      }
    }
  }
  return { moved, warnings };
}

/** True when a command file or folder of the user is about to be replaced, not one the kit installed. */
export function isForeignCommand(target, installedCopy) {
  if (!existsSync(target)) return false;
  if (!existsSync(installedCopy)) return true;
  return fingerprint(target).join("\n") !== fingerprint(installedCopy).join("\n");
}
