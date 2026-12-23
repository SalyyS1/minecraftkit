// The server works only inside of the folders the person named when it was set up. Links are followed first, then the rule is
// applied to the real path: on macOS and on some Linux systems the home folder itself lies behind a link.
import { existsSync, readdirSync, realpathSync, statSync } from "node:fs";
import { homedir } from "node:os";
import { basename, dirname, isAbsolute, join, relative, resolve } from "node:path";
import { findProject } from "../core/context.mjs";

// The real path, also of something that does not exist yet: then of the nearest folder above that does. The native way also turns
// short names of Windows (NGUYEN~1) into the long ones, so that both names of a folder count as the same.
export function realPath(path) {
  const rest = [];
  for (let at = resolve(path); ; at = dirname(at)) {
    try { return join(realpathSync.native(at), ...rest); } catch (error) { if (dirname(at) === at) return resolve(path); rest.unshift(basename(at)); if (!["ENOENT", "ENOTDIR"].includes(error.code)) return null; }
  }
}
export const inside = (path, folder) => { const way = relative(folder, path); return way === "" || (!way.startsWith("..") && !isAbsolute(way)); };

const withHome = (path) => (path === "~" || /^~[\\/]/.test(path) ? join(homedir(), path.slice(1)) : path);

export function allow(named) {
  const folders = [], missing = [];
  for (const one of named) { const path = resolve(withHome(one)); if (existsSync(path) && statSync(path).isDirectory()) folders.push({ shown: path, real: realPath(path) }); else missing.push(one); }
  const holds = (path) => { const real = realPath(path); return real !== null && folders.some((folder) => inside(real, folder.real)); };
  const list = () => folders.map(({ shown }) => shown).join(", ");

  // The games inside of the folders, one level deep: for a helpful sentence when no project was named.
  const games = () => folders.flatMap(({ shown }) => [shown, ...readdirSync(shown, { withFileTypes: true }).filter((row) => row.isDirectory() && !row.name.startsWith(".")).map((row) => join(shown, row.name))]).filter((path) => existsSync(join(path, "rbxkit.json"))).slice(0, 20);

  return {
    folders, missing, holds, list, games,
    // Where a command runs: { folder } or { wrong }.
    place(project) {
      if (folders.length === 0) return { wrong: `No folder was named for this server, so it may not touch anything. The person has to add one to its entry: rbx mcp --folder FOLDER, for example the folder in which the games lie.${missing.length > 0 ? ` Not found: ${missing.join(", ")}.` : ""}` };
      const path = project === undefined ? folders[0].shown : resolve(folders[0].shown, withHome(project));
      if (!holds(path)) return { wrong: `${path} does not lie inside of the folders this server may use (${list()}).` };
      if (!existsSync(path) || !statSync(path).isDirectory()) return { wrong: `There is no folder ${path}.${games().length > 0 ? ` Games here: ${games().join(", ")}.` : ""}` };
      // A game that begins above of the allowed folder does not belong to it.
      const game = findProject(path);
      if (game && !holds(game)) return { wrong: `The game around ${path} begins in ${game}, outside of the folders this server may use (${list()}).` };
      return { folder: path };
    },
    // A path among the words and options that leads out: the sentence that says so, or null. Ordinary words ("a game like ...") pass.
    leak(texts, folder) {
      const out = texts.find((text) => {
        if (text.includes("\0")) return true;
        const path = resolve(folder, withHome(text)), looks = /^([~\\/]|[a-z]:)/i.test(text) || /(^|[\\/])\.\.([\\/]|$)/.test(text);
        // A plain name can still be a link that leads out, or lie behind one. Text that no path can be (too long) is just text.
        return looks || realPath(path) !== null ? !holds(path) : false;
      });
      return out === undefined ? null : `"${out.slice(0, 200)}" leads out of the folders this server may use (${list()}).`;
    },
  };
}
