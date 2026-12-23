// The workflows of RBXKit and the proof that a release of it never hides MCKit. Everything here is only in the repository.
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { pathToFileURL } from "node:url";
import { newestTag, look } from "../npm/work/mckit-newest.mjs";
import { KIT } from "./package-lib.mjs";

const flows = join(KIT, "../.github/workflows"), there = existsSync(join(flows, "release-rbxkit.yml")), only = !there && "only in the repository";
const flow = (name) => readFileSync(join(flows, name), "utf8");
const release = (tag, name = "minecraftkit", more = {}) => { const version = tag.replace(/^\D*/, ""); return { tag_name: tag, draft: false, prerelease: false, assets: [`${name}-${version}.zip`, `${name}-${version}.zip.sha256`].map((file) => ({ name: file, size: 5 })), ...more }; };

test("the newest MCKit is the highest number, never a draft, a trial or the other kit", () => {
  const list = [release("rbxkit-v20.0.0", "rbxkit"), release("v14.2.2"), release("v14.10.0"), release("v9.9.9"), release("v99.0.0", "minecraftkit", { draft: true }), release("v98.0.0", "minecraftkit", { prerelease: true })];
  assert.equal(newestTag(list), "v14.10.0");
  assert.equal(newestTag([release("rbxkit-v1.0.0", "rbxkit")]), null);
});

const theirs = join(KIT, "../npm/lib/posix-installer.js");
test("MCKit's own installer agrees, and a stolen mark is noticed", { skip: !existsSync(theirs) && "only in the repository" }, async () => {
  const installer = await import(pathToFileURL(theirs).href), ours = release("rbxkit-v1.0.0", "rbxkit"), list = [ours, release("v14.2.2"), release("v14.2.0")];
  assert.deepEqual(look(list, release("v14.2.2"), installer), { tag: "v14.2.2", wrong: [] });
  const stolen = look(list, ours, installer);
  assert.match(stolen.wrong[0], /marks rbxkit-v1\.0\.0 as the latest release, not v14\.2\.2.*gh release edit v14\.2\.2 --latest/);
  assert.match(stolen.wrong[1], /finds nothing in the release marked latest/);
  assert.match(look([ours, release("v14.2.2", "minecraftkit", { assets: [] })], release("v14.2.2"), installer).wrong.join(), /finds nothing in the list/);
});

test("each kit has its own releases, and nothing of ours waits for a workflow of MCKit", { skip: only }, () => {
  const ours = flow("release-rbxkit.yml"), mckit = flow("release.yml"), group = (text) => /^ {2}group: (.*)$/m.exec(text)[1];
  assert.match(ours, /startsWith\(github\.event\.release\.tag_name, 'rbxkit-v'\)/);
  assert.match(mckit, /startsWith\(github\.event\.release\.tag_name, 'v'\)/);
  assert.notEqual(group(ours), group(mckit));
  assert.match(flow("ci.yml"), /paths-ignore: \["rbxkit\/\*\*"\]/);
});

test("actions are pinned to a commit, the same one everywhere, and the publishing job may do what it needs", { skip: only }, () => {
  const pins = new Map();
  for (const name of ["ci-rbxkit.yml", "release-rbxkit.yml", "release.yml"]) for (const [, action, ref] of flow(name).matchAll(/uses: (actions\/[\w-]+)@(\S+)/g)) {
    assert.match(ref, /^[0-9a-f]{40}$/, `${name}: ${action}@${ref}`);
    if (name === "release.yml" && !pins.has(action)) continue; // MCKit uses more actions than we do
    assert.equal(pins.get(action) ?? ref, ref, `${name}: ${action}`);
    pins.set(action, ref);
  }
  const text = flow("release-rbxkit.yml"), job = text.slice(text.indexOf("\n  release:\n"), text.indexOf("\n  mckit:\n"));
  assert.match(job, /id-token: write/);
  assert.match(job, /npm publish "\.\/rbxkit-\$VERSION\.tgz" --provenance --access public/);
  assert.doesNotMatch(text, /NODE_AUTH_TOKEN|secrets\./);
  // The last job runs also when publishing failed: then it matters most.
  assert.match(text.slice(text.indexOf("\n  mckit:\n")), /if: always\(\)/);
  // Windows first, as for our readers, and the oldest Node the package promises.
  assert.match(flow("ci-rbxkit.yml"), /os: \[windows-latest, macos-latest, ubuntu-latest\]/);
  assert.match(JSON.parse(readFileSync(join(KIT, "package.json"), "utf8")).engines.node, /18/);
  assert.match(flow("ci-rbxkit.yml"), /node: \["18", "lts\/\*"\]/);
});
