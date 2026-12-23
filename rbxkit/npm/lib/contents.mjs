// Which files belong to the package, and where each of them goes in the folder of an assistant.
// The list "files" in package.json is the only place that decides. npm reads the same list when it makes the archive.
import { createHash } from "node:crypto";
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export const KIT = resolve(dirname(fileURLToPath(import.meta.url)), "../..");

// npm never packs these, whatever the list says: https://docs.npmjs.com/cli/v11/configuring-npm/package-json#files
const NEVER = /(^|\/)(\.git|\.svn|\.hg|CVS|node_modules|\.npmrc|\.gitignore|\.npmignore|\.DS_Store|\.lock-wscript|config\.gypi|npm-debug\.log|package-lock\.json|\._[^/]*|\.[^/]*\.swp|[^/]*\.orig)(\/|$)/;

const asPattern = (glob) => new RegExp(`^${glob.replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*\*\/|\/\*\*$|\*/g, (part) => (part === "**/" ? "(?:.*/)?" : part === "/**" ? "/.*" : "[^/]*"))}$`);

const readPackage = (root) => JSON.parse(readFileSync(join(root, "package.json"), "utf8"));

// All files of the package below root, as paths with "/", sorted.
export function packageFiles(root = KIT) {
  const rules = readPackage(root).files, not = rules.filter((rule) => rule.startsWith("!")).map((rule) => asPattern(rule.slice(1)));
  const found = new Set(["package.json"]);
  const go = (path) => {
    let rows;
    try { rows = readdirSync(join(root, path), { withFileTypes: true }); } catch (error) {
      if (error.code === "ENOTDIR") return add(path);
      if (error.code === "ENOENT") return; // a part that this version of the kit does not have
      throw error;
    }
    for (const row of rows) row.isDirectory() ? go(`${path}/${row.name}`) : row.isFile() && add(`${path}/${row.name}`);
  };
  const add = (path) => { if (!NEVER.test(path) && !not.some((rule) => rule.test(path))) found.add(path); };
  for (const rule of rules) if (!rule.startsWith("!")) go(rule);
  return [...found].sort();
}

// The short skills and the commands lie beside the main folder "rbxkit" and not in it: many assistants search their skills
// folder to the bottom and would show each of them twice. The installer itself is not needed there.
function target(path, place) {
  if (path === "package.json" || path.startsWith("npm/")) return null;
  if (path.startsWith("skills/")) return place.skills && `${place.skills}/${path.slice("skills/".length)}`;
  if (path.startsWith("commands/")) return place.commands && `${place.commands}/${path.slice("commands/".length)}`;
  return place.skills && `${place.skills}/rbxkit/${path}`;
}

export const checksum = (data) => createHash("sha256").update(data).digest("hex");

// Everything the place shall hold: Map { path in the place -> { from, sum, size } }. SKILL.md files and commands come last, so an
// assistant that watches its folder never sees a skill whose other files are still missing.
export function wantedFiles(place, root = KIT, files = packageFiles(root)) {
  const rows = [];
  for (const path of files) {
    const to = target(path, place);
    if (!to) continue;
    const data = readFileSync(join(root, path));
    rows.push([to, { from: join(root, path), sum: checksum(data), size: data.length }]);
  }
  const late = ([path]) => /(^|\/)SKILL\.md$/.test(path) || Boolean(place.commands && path.startsWith(`${place.commands}/`));
  return new Map([...rows.filter((row) => !late(row)), ...rows.filter(late)]);
}

export const kitVersion = (root = KIT) => JSON.parse(readFileSync(join(root, "kit.json"), "utf8")).version;
