// This repository publishes two kits. A release of RBXKit must never hide the newest one of MCKit from MCKit's installers:
// those up to 14.2.0 ask GitHub for the release marked "latest", the newer ones read the list and take the highest vX.Y.Z.
//   node npm/work/mckit-newest.mjs RELEASES.json LATEST.json [--name]
// RELEASES.json: the answer of repos/OWNER/REPO/releases, LATEST.json: that of releases/latest. --name only prints the newest tag of MCKit.
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { KIT } from "./npm.mjs";

const numbers = (tag) => /^v(\d+)\.(\d+)\.(\d+)$/.exec(tag ?? "")?.slice(1).map(Number);

export function newestTag(releases) {
  const mine = releases.filter((one) => numbers(one.tag_name) && !one.draft && !one.prerelease);
  return mine.sort((a, b) => { const [x, y] = [numbers(a.tag_name), numbers(b.tag_name)], at = x.findIndex((n, i) => n !== y[i]); return at < 0 ? 0 : y[at] - x[at]; })[0]?.tag_name ?? null;
}

// -> { tag, wrong: [sentences] }. installer: MCKit's own npm/lib/posix-installer.js
export function look(releases, latest, installer) {
  const tag = newestTag(releases), wrong = [];
  if (!tag) return { tag, wrong: ["No release of MCKit was found."] };
  if (latest?.tag_name !== tag) wrong.push(`GitHub marks ${latest?.tag_name ?? "nothing"} as the latest release, not ${tag}. MCKit up to 14.2.0 asks for that mark and cannot be installed any more. Repair: gh release edit ${tag} --latest`);
  for (const [what, choose] of [["the list of releases", () => installer.newestRelease(releases)], ["the release marked latest", () => latest]]) {
    try {
      const { version } = installer.selectReleaseAssets(choose());
      if (`v${version}` !== tag) wrong.push(`MCKit's installer takes ${version} from ${what}, not ${tag}.`);
    } catch (error) { wrong.push(`MCKit's installer finds nothing in ${what}: ${error.message}`); }
  }
  return { tag, wrong };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [list, latest, name] = process.argv.slice(2), read = (path) => JSON.parse(readFileSync(path, "utf8")), theirs = join(KIT, "../npm/lib/posix-installer.js");
  if (!list || !latest) { console.error("node npm/work/mckit-newest.mjs RELEASES.json LATEST.json [--name]"); process.exit(2); }
  if (name === "--name") console.log(newestTag(read(list)) ?? "");
  else {
    if (!existsSync(theirs)) { console.error(`MCKit's installer is not at ${theirs}.`); process.exit(1); }
    const { tag, wrong } = look(read(list), read(latest), await import(pathToFileURL(theirs).href));
    for (const line of wrong) console.log(`::error::${line}`);
    if (wrong.length === 0) console.log(`MCKit ${tag} is found by the list and by the mark "latest".`);
    process.exitCode = wrong.length === 0 ? 0 : 1;
  }
}
