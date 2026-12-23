// Ways to files and folders: the real name of a place, what lies inside of what, and ways that programs of others understand.
//
// A person on Windows may be called Nguyễn An, and then the way to every game holds such letters. Node, Lune, Rojo, selene and the
// programs of the r- family take them as they are. Two do not, because they ask Windows for a way in the old set of letters:
//   luau-lsp  reads its command line well, but asks for its working folder the old way: it gets whole ways and a working folder
//             without such letters, plainFolder(path)
//   lute      knows its working folder well, but reads its command line the old way: it gets short ways that begin in its working
//             folder, plainWay()
// Nothing has to be allowed for that, no link and no second drive letter is made, and it is the same on every system.
import { existsSync, readFileSync, realpathSync, renameSync, rmSync } from "node:fs";
import { basename, dirname, isAbsolute, join, parse, relative, resolve } from "node:path";
import { copyTree, hash, walk } from "./files.mjs";

// The real path, also of something that does not exist yet: then of the nearest folder above that does. The native way also turns
// short names of Windows (NGUYEN~1) into the long ones, so that both names of a folder count as the same.
export function realPath(path) {
  const rest = [];
  for (let at = resolve(path); ; at = dirname(at)) {
    try { return join(realpathSync.native(at), ...rest); } catch (error) { if (dirname(at) === at) return resolve(path); rest.unshift(basename(at)); if (!["ENOENT", "ENOTDIR"].includes(error.code)) return null; }
  }
}

// Does the path lie in the folder, or is it the folder? On another drive of Windows relative() gives a whole path without "..".
export const inside = (path, folder) => { const way = relative(folder, path); return !isAbsolute(way) && !/^\.\.([\\/]|$)/.test(way); };

// Only letters that every set of letters has.
export const ascii = (text) => /^[\x20-\x7e]*$/.test(text);

// A working folder for programs that get whole ways: the beginning of the drive on which the path lies. Nothing is written there.
export const plainFolder = (path) => parse(resolve(path)).root;

// The way from the working folder of a program to a folder of the kit, in letters that survive the command line. Kit and game
// mostly lie below the same home folder, and "..\..\.claude\skills\rbxkit" says nothing of its name. Where that is not enough
// (another drive, another person), the folder is copied to `shelf`, a folder of made things below the working folder.
export function plainWay(folder, { from, shelf, windows = process.platform === "win32" }) {
  if (!windows) return folder;
  const way = relative(from, folder);
  if (ascii(way)) return way;
  const files = walk(folder, { skip: new Set() }), name = hash(files.map((file) => `${file} ${hash(readFileSync(join(folder, file)))}\n`).join("")).slice(0, 12), copy = join(shelf, name);
  if (!existsSync(copy)) {
    const draft = `${copy}.${process.pid}.tmp`;
    rmSync(shelf, { recursive: true, force: true }); // the copy of an older kit
    copyTree(folder, draft);
    try { renameSync(draft, copy); } catch (error) { rmSync(draft, { recursive: true, force: true }); if (!existsSync(copy)) throw error; } // another window was faster
  }
  return relative(from, copy);
}
