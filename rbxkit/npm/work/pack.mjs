// Makes the archive that goes to npm and to the release page, and its checksum. For the makers of the kit and for the workflows.
//   node npm/work/pack.mjs OUT      ->  OUT/rbxkit-1.0.0.tgz  and  OUT/rbxkit-1.0.0.tgz.sha256
// The very same file is published on npm, so everybody can compare the two.
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { packageFiles } from "../lib/contents.mjs";
import { KIT, npm } from "./npm.mjs";

export function pack(out) {
  mkdirSync(out, { recursive: true });
  const end = npm(["pack", "--json", "--ignore-scripts", "--pack-destination", out], { cwd: KIT });
  if (end.status !== 0) throw new Error(`npm could not make the archive:\n${end.stderr}`);
  const said = JSON.parse(end.stdout.slice(end.stdout.search(/^[[{]/m))), report = Array.isArray(said) ? said[0] : said.rbxkit ?? Object.values(said)[0]; // npm 12 answers with an object
  const [ours, theirs] = [packageFiles(), report.files.map(({ path }) => path.replaceAll("\\", "/")).sort()];
  const missing = ours.filter((path) => !theirs.includes(path)), more = theirs.filter((path) => !ours.includes(path));
  if (missing.length + more.length > 0) throw new Error(`npm packs other files than the installer knows.\n  missing: ${missing.join(", ") || "-"}\n  too many: ${more.join(", ") || "-"}`);
  const archive = join(out, `rbxkit-${report.version}.tgz`), sum = createHash("sha256").update(readFileSync(archive)).digest("hex");
  writeFileSync(`${archive}.sha256`, `${sum}  rbxkit-${report.version}.tgz\n`);
  return { archive, sum, size: report.size, unpacked: report.unpackedSize, files: theirs };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [out] = process.argv.slice(2);
  if (!out) { console.error("Where to? node npm/work/pack.mjs OUT"); process.exit(2); }
  const made = pack(resolve(out));
  console.log(`${made.archive}\n${made.files.length} files, ${(made.size / 1e6).toFixed(2)} MB packed, ${(made.unpacked / 1e6).toFixed(1)} MB on the disk\nSHA-256 ${made.sum}`);
}
