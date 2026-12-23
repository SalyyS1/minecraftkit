// The talk of the installer: look, say what will be written where, ask once, write, end with one sentence for the assistant.
import { existsSync, readdirSync, statSync } from "node:fs";
import { join, relative, resolve } from "node:path";
import { createInterface } from "node:readline";
import { nearest } from "../../scripts/lib/core/words.mjs";
import { ASSISTANTS, allPlaces, findAssistants, named, placesFor } from "./assistants.mjs";
import { KIT, kitVersion, packageFiles, wantedFiles } from "./contents.mjs";
import { compare, folderOf, install, newer, readList, realPath, uninstall, unlisted } from "./place.mjs";

export const WORK = ["install", "update", "uninstall", "list"];

const size = (bytes) => (bytes < 1e6 ? `${Math.max(1, Math.round(bytes / 1e3))} kB` : `${(bytes / 1e6).toFixed(1)} MB`);
const joined = (names) => names.join(", ");

// Asks in the terminal. A closed window or Ctrl+C counts as no.
function askTerminal(question) {
  return new Promise((done) => {
    const line = createInterface({ input: process.stdin, output: process.stdout });
    line.on("close", () => done("n"));
    line.question(question, (answer) => { done(answer); line.close(); });
  });
}

// "--assistant codex --project ./game --yes" -> { work, names, project, yes, dryRun } or { wrong: sentence }
export function readOptions(argv, say) {
  const found = { work: null, names: [], project: null, yes: false, dryRun: false };
  const list = [...argv];
  while (list.length > 0) {
    const word = list.shift(), [name, given] = word.startsWith("--") && word.includes("=") ? [word.slice(0, word.indexOf("=")), word.slice(word.indexOf("=") + 1)] : [word, null];
    const next = () => given ?? (list.length > 0 && !list[0].startsWith("-") ? list.shift() : null);
    if (WORK.includes(word) && !found.work) found.work = word;
    else if (name === "--yes" || name === "-y") found.yes = true;
    else if (name === "--dry-run") found.dryRun = true;
    else if (name === "--project") found.project = next() ?? ".";
    else if (name === "--assistant" || name === "--assistants") {
      const value = next();
      if (!value) return { wrong: say.needsName };
      for (const one of value.split(",").map((text) => text.trim()).filter(Boolean)) {
        const assistant = named(one);
        if (assistant) { found.names.push(assistant); continue; }
        const near = nearest(one, ASSISTANTS.map((other) => other.id));
        return { wrong: near ? say.nearName(one, near) : say.noAssistant(one, joined(ASSISTANTS.map((other) => other.id))) };
      }
    } else return { wrong: word.startsWith("-") ? say.noOption(word) : say.tooMany(word) };
  }
  return found;
}

const stampOf = (now) => { const two = (n) => String(n).padStart(2, "0"); return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}-${two(now.getHours())}${two(now.getMinutes())}${two(now.getSeconds())}`; };

export async function setup(options, { pc, say, out, ask = askTerminal, interactive = Boolean(process.stdin.isTTY && process.stdout.isTTY), root = KIT, now = new Date(), cwd = process.cwd(), user = process.getuid?.() }) {
  const windows = pc.platform === "win32", project = options.project === null ? null : resolve(cwd, options.project);
  // Paths as people know them: ~/.claude, or .claude inside of the project.
  const shown = (path) => (project ? relative(cwd, path) || "." : !windows && path.startsWith(`${pc.home}/`) ? `~${path.slice(pc.home.length)}` : path);
  if (project && !(existsSync(project) && statSync(project).isDirectory())) { out(say.noFolder(project)); return 2; }

  const here = findAssistants(pc), version = kitVersion(root), privately = pc.env.RBXKIT_HOME || join(pc.home, ".rbxkit"), aside = join(privately, "kept", stampOf(now));
  const unique = (places) => { const seen = new Set(); return places.filter(({ root: folder }) => { const real = realPath(folder); if (seen.has(real)) return false; seen.add(real); return true; }); };
  const chosen = options.names.length > 0 ? options.names : here.length > 0 ? here : ["claude", "codex"].map(named);
  const usual = unique(placesFor(chosen, pc, project)), every = unique(options.names.length > 0 ? usual : allPlaces(pc, project));
  const context = { pc, say, out, shown, windows, version, aside, project, privately, here, root };

  if (options.work === "list") return listing(every, context);
  if (withSudo(pc, user, here) && !project) { out(say.sudo); return 1; }
  if (options.work === "uninstall") return takeAway(every, context, options);
  const places = options.work === "update" ? every.filter((place) => readList(place) || unlisted(place)) : usual;
  if (places.length === 0) { out(say.notHere); return 0; }

  // What there is to do.
  const files = packageFiles(root);
  const jobs = places.map((place) => { const wanted = wantedFiles(place, root, files); return { place, wanted, plan: compare(place, wanted) }; })
    .filter(({ wanted, plan }) => wanted.size > 0 || plan.list);
  const names = (list) => joined([...new Set(list.flatMap(({ place }) => place.readers))].filter((name) => chosen.some((one) => one.title === name) || options.work === "update"));
  const ahead = jobs.filter(({ plan }) => newer(plan.version, version) > 0);
  const own = jobs.filter(({ plan }) => plan.linked);
  const open = jobs.filter((job) => !ahead.includes(job) && !own.includes(job) && !job.plan.whole);
  out(options.work === "update" || options.names.length > 0 ? `RBXKit ${version}` : here.length > 0 ? say.found(joined(here.map((one) => one.title))) : say.none);
  for (const { place, plan } of ahead) out(say.newerThere(shown(place.root), plan.version, version));
  for (const { place } of own) out(say.linked(shown(folderOf(place)), realPath(folderOf(place))));

  let code = 0;
  const fine = jobs.filter((job) => !open.includes(job) && !own.includes(job));
  const before = open.some(({ plan }) => plan.version);
  if (open.length > 0) {
    out(`\n${say.plan}`);
    const rows = open.flatMap((job) => describe(job, context));
    const wide = [0, 1].map((i) => Math.max(...rows.map((row) => row[i].length)));
    for (const row of rows) out(`  ${row[0].padEnd(wide[0])}   ${row[1].padEnd(wide[1])}   ${row[2]}`);
    out(say.nothingElse);
    if (options.dryRun) return 0;
    if (!options.yes && options.work === null) {
      if (!interactive) { out(say.noTerminal(`npx rbxkit --yes${options.names.map((one) => ` --assistant ${one.id}`).join("")}${options.project === null ? "" : ` --project "${options.project}"`}`)); return 0; }
      if (say.no.test(await ask(say.ask))) { out(say.stopped); return 0; }
    }
    out("");
    for (const job of open) {
      const end = await install(job.place, job.wanted, version, { aside, waiting: () => out(say.waiting) }).catch((error) => ({ error, half: true }));
      if (tell(job.place, end, context)) fine.push(job); else code = 1;
    }
  }
  if (fine.length === 0) return code;
  const done = fine.filter((job) => open.includes(job));
  if (done.length > 0) out((before ? say.updated : say.done)(version, names(done)));
  else if (code === 0 && ahead.length === 0) out(say.already(version, names(fine)));
  if (options.work === "update") return code;
  const first = fine.flatMap(({ place }) => place.readers).find((name) => chosen.some((one) => one.title === name)) ?? "Claude Code";
  out(`\n${say.say(first)}\n\n  ${say.sentence}\n`);
  return code;
}

// "sudo npx rbxkit" does harm in two cases: the home folder is that of a normal user, who could not renew files of the administrator,
// or it is that of the administrator, who has no assistant. Somebody who works as administrator all the time is fine.
function withSudo(pc, user, here) {
  if (user !== 0 || !pc.env.SUDO_USER) return false;
  try { return statSync(pc.home).uid !== 0 || here.length === 0; } catch { return false; }
}

// Lines of the plan: folder, how much, for whom.
function describe({ place, wanted, plan }, { shown, say }) {
  const readers = say.forNames(joined(place.readers)), rows = [];
  for (const part of [place.skills, place.commands].filter(Boolean)) {
    const mine = [...wanted].filter(([path]) => path.startsWith(`${part}/`)), changes = plan.changes.filter((row) => row.path.startsWith(`${part}/`));
    if (changes.length === 0) continue;
    const bytes = mine.reduce((sum, [, file]) => sum + file.size, 0);
    rows.push([shown(join(place.root, part)), changes.length < mine.length ? say.part(changes.length, mine.length) : say.whole(mine.length, size(bytes)), readers]);
  }
  // Only the written list has to be finished after a break.
  return rows.length > 0 ? rows : [[shown(folderOf(place)), say.part(1, wanted.size), readers]];
}

// Says what happened in one place. True when it is complete there.
function tell(place, end, { say, out, shown, windows, version }) {
  const at = shown(place.root), some = (list, path) => { for (const one of list.slice(0, 5)) out(`  ${path(one)}`); if (list.length > 5) out(`  ... ${list.length - 5}`); };
  if (end.busy) { out(say.busy(at)); return false; }
  if (end.vanished) { out(say.vanished(at)); return false; }
  if (end.error) { out(trouble(end, place, { say, at, windows })); return false; }
  if (end.kept.length > 0) { out(say.kept(end.kept.length, shown(end.kept[0].to.slice(0, -end.kept[0].path.length - 1)))); some(end.kept, (one) => one.path); }
  const yours = end.plan.rows.filter((row) => row.state === "yours"), foreign = end.plan.rows.filter((row) => row.state === "foreign");
  if (yours.length > 0) { out(say.yours(yours.length)); some(yours, (one) => shown(join(place.root, one.path))); }
  for (const { path } of foreign) out(say.foreign(shown(join(place.root, path))));
  for (const link of end.plan.links) out(say.linked(shown(join(place.root, link)), realPath(join(place.root, link))));
  return version !== undefined;
}

function trouble({ error, half }, place, { say, at, windows }) {
  if (error.code === "ENOSPC" || error.code === "EDQUOT") return say.noRoom(at);
  if (["EBUSY", "ENOTEMPTY"].includes(error.code) || (half && windows && ["EPERM", "EACCES"].includes(error.code))) return say.held(at);
  if (["EACCES", "EPERM", "EROFS"].includes(error.code)) return say.noRight(windows ? place.root : (error.path ?? place.root).replace(/\/\.rbxkit-(try-\d+|lock)$/, ""), windows);
  return say.broken(at, error.code ?? error.message);
}

// Whoever of the readers is on this computer; the first few names when none is.
const present = (place, here) => { const found = place.readers.filter((name) => here.some((one) => one.title === name)); return found.length > 0 ? found : place.readers.slice(0, 3).concat(place.readers.length > 3 ? "..." : []); };

function listing(places, { say, out, shown, version, root, here, project }) {
  const found = places.filter((place) => readList(place) || unlisted(place));
  if (found.length === 0) out(say.notHere);
  else {
    out(say.here(version));
    const files = packageFiles(root);
    for (const place of found) {
      if (!readList(place)) { out(`  ${say.unlisted(shown(folderOf(place)))}`); continue; }
      const { list, rows, version: there } = compare(place, wantedFiles(place, root, files)), age = newer(there, version);
      const changed = rows.filter((row) => ["yours", "both", "goneYours"].includes(row.state)), missing = age === 0 && rows.some((row) => row.state === "add");
      const notes = [say.whole(Object.keys(list.files).length, "").replace(/, $/, ""), say.forNames(joined(present(place, here))), list.state !== "done" || missing ? say.unfinished : age < 0 ? say.older : age > 0 ? say.newerList : "", changed.length > 0 ? say.changedByYou(changed.length) : ""].filter(Boolean);
      out(`  ${shown(place.root)}   ${there}   ${notes.join("   ")}`);
      for (const row of changed.slice(0, 10)) out(`      ${row.path}`);
    }
  }
  const without = here.filter((one) => !found.some((place) => place.readers.includes(one.title)));
  if (without.length > 0 && found.length > 0 && !project) out(say.alsoHere(joined(without.map((one) => one.title))));
  return 0;
}

async function takeAway(places, context, { dryRun }) {
  const { say, out, shown, windows, aside, privately, project } = context;
  let code = 0, any = false;
  for (const place of places) {
    const list = readList(place);
    if (!list) { if (unlisted(place)) { any = true; out(say.unlisted(shown(folderOf(place)))); } continue; }
    any = true;
    if (dryRun) { out(`  ${shown(place.root)}   ${say.whole(Object.keys(list.files).length, "").replace(/, $/, "")}`); continue; }
    const end = await uninstall(place, { aside, waiting: () => out(say.waiting) }).catch((error) => ({ error, half: true }));
    if (end.busy || end.error) { out(end.busy ? say.busy(shown(place.root)) : trouble(end, place, { say, at: shown(place.root), windows })); code = 1; continue; }
    if (end.none) continue;
    out(say.removed(end.removed, shown(place.root)));
    if (end.kept.length > 0) out(say.keptAway(end.kept.length, shown(join(aside, place.id))));
    if (end.left.length > 0) out(say.left(end.left.length, shown(folderOf(place))));
  }
  if (!any) { out(say.notHere); return code; }
  if (dryRun || project) return code;
  out(say.gamesStay);
  const tools = join(privately, "tools"), key = join(privately, "roblox-key.txt");
  if (existsSync(tools) && readdirSync(tools).length > 0) out(say.toolsStay(shown(tools)));
  if (existsSync(key)) out(say.keyStays(shown(key)));
  return code;
}
