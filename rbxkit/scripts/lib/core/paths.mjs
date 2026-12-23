// Ways to files and folders: the real name of a place, what lies inside of what, and ways that programs of others understand.
//
// A person on Windows may be called Nguyễn An, and then the way to every game holds such letters. Node, Lune, Rojo, selene and the
// programs of the r- family take them as they are. Two do not, because they ask Windows for a way in the old set of letters:
//   luau-lsp  reads its command line well, but asks for its working folder the old way. It works in plainFolder(path) and gets whole ways.
//   lute      reads its command line the old way, and asks for its working folder the old way when a rule loads another file. It gets
//             short ways of plain letters (ascii), and whole ways only inside of a settings file, which it reads well.
// lib/check/programs.mjs does both, the same on every system. No link, no copy and no second drive letter is made, and nobody has to
// allow anything.
import { realpathSync } from "node:fs";
import { basename, dirname, isAbsolute, join, parse, relative, resolve } from "node:path";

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
