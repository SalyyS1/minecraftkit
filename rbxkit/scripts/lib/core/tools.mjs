// The few outside programs (Lune, Rojo ...). data/tools.json names version, address, size and checksum of each file.
//   await ctx.tools.get("rojo")   the path of a program, or a stop with one clear sentence
//   ctx.tools.find("rojo")        the same path or null
//   ctx.tools.install("rojo")     loads it from its official page, compares size and SHA-256, unpacks it to ~/.rbxkit/tools/NAME-VERSION
// Order of the search: folders in RBXKIT_TOOLS, then the kit's own folder. Programs of the same name on the PATH are not used,
// because their version is unknown. An entry with "file" instead of "binary" is data: get() gives that file or folder.
import { copyFileSync, existsSync, mkdirSync, readFileSync, renameSync, rmSync, statSync } from "node:fs";
import { cpus, homedir } from "node:os";
import { basename, delimiter, join } from "node:path";
import { NoFile, download, megabytes } from "./download.mjs";
import { patient, readJson, writeJson } from "./files.mjs";
import { withLock } from "./lock.mjs";
import { BadArchive, unpack } from "./unpack.mjs";

export { megabytes };

// "win-x64", "mac-arm64", "linux-x64" ... or null for a computer that nobody makes these programs for.
export function systemOf({ platform = process.platform, arch = process.arch, cpu = cpus()[0]?.model ?? "" } = {}) {
  const name = { win32: "win", darwin: "mac", linux: "linux" }[platform];
  const kind = platform === "darwin" && /apple/i.test(cpu) ? "arm64" : arch; // an Intel Node on an Apple chip
  return name && (kind === "x64" || kind === "arm64") ? `${name}-${kind}` : null;
}
export const systemTitle = (system) => ({ "win-x64": "Windows", "win-arm64": "Windows on ARM", "mac-arm64": "macOS with Apple chip", "mac-x64": "macOS with Intel chip", "linux-x64": "Linux", "linux-arm64": "Linux on ARM" })[system] ?? `${process.platform} ${process.arch}`;

export function makeTools(ctx, { system = systemOf(), home = process.env.RBXKIT_HOME || join(homedir(), ".rbxkit"), places = process.env.RBXKIT_TOOLS ?? "", source, run = ctx.run } = {}) {
  let known;
  const list = () => (known ??= source ?? readJson(join(ctx.kit.root, "data", "tools.json"), { tools: {} }).tools);
  const exe = (system ?? "").startsWith("win") ? ".exe" : "";
  const folderOf = (name) => join(home, "tools", `${name}-${list()[name]?.version ?? "any"}`);
  const inside = (name) => { const entry = list()[name] ?? {}; return entry.file ?? (entry.binary ?? name) + exe; };

  function find(name) {
    const file = inside(name), data = Boolean(list()[name]?.file);
    const spots = places.split(delimiter).filter(Boolean).flatMap((folder) => (data ? [join(folder, name, file)] : [join(folder, file), join(folder, name, file)]));
    if (list()[name]) spots.push(join(folderOf(name), file));
    return spots.find((spot) => { try { return statSync(spot).isFile() || data; } catch { return false; } }) ?? null;
  }

  // The file for this computer; Windows on ARM runs Intel programs through its own translation.
  function fileFor(name) {
    const files = list()[name]?.files ?? {};
    return files[system] ?? files.any ?? (system === "win-arm64" ? files["win-x64"] : undefined) ?? null;
  }

  // What this computer needs: "need", "ask" (only after a yes of the person) or "no" (another tool does the work, or there is no version).
  function wanted(name) {
    const entry = list()[name];
    if (!entry) return "no";
    if (entry.needed === "ask") return fileFor(name) ? "ask" : "no";
    if (entry.needed === "instead") return Object.entries(list()).some(([other, one]) => one.instead === name && !fileFor(other)) ? "need" : "no";
    return fileFor(name) ? "need" : "no";
  }

  // Starts the program once. An answer proves more than a file that lies there.
  async function test(name, path = find(name)) {
    const entry = list()[name] ?? {};
    if (!path) return { ok: false, say: "not here" };
    if (entry.file) return { ok: true, say: "here", path };
    let end;
    try { end = await run(path, entry.test ?? ["--version"], { timeout: 20_000 }); } catch (error) { end = { code: 1, out: "", err: error.code ?? error.message }; }
    const text = `${end.out}\n${end.err}`.trim();
    if (end.code === 0) return { ok: true, say: text.split("\n")[0].trim(), path, version: /\d+\.\d+\.\d+(-[\w.]+)?/.exec(text)?.[0] };
    return { ok: false, path, say: explainStart(text, end) };
  }

  async function install(name, { say = () => {}, force = false, ...options } = {}) {
    const entry = list()[name];
    if (!entry) ctx.fail(`RBXKit does not know a tool called "${name}".`, `Known: ${Object.keys(list()).join(", ")}.`);
    const file = fileFor(name);
    if (!file) ctx.fail(`${entry.title} has no version for this computer (${systemTitle(system)}).`, entry.instead ? `The kit uses ${list()[entry.instead].title} in its place.` : "");
    const target = folderOf(name), goal = join(target, inside(name));
    const work = async () => {
      if (existsSync(goal) && !force) return { path: goal, fresh: false };
      const load = join(home, "tools", "loads", file.as ?? basename(new URL(file.url).pathname));
      const draft = join(home, "tools", `.new-${name}-${process.pid}`);
      say(`${entry.title} ${entry.version}: loading ${megabytes(file.size)} from ${new URL(file.url).host}.`);
      try {
        await download({ ...file, to: load, name: entry.title, say, ...options });
        rmSync(draft, { recursive: true, force: true });
        mkdirSync(draft, { recursive: true });
        if (/\.(zip|tar\.gz|tgz)$/.test(load)) unpack(readFileSync(load), draft, { strip: entry.strip ?? 0, only: entry.only, runs: [inside(name)], name: entry.title });
        else copyFileSync(load, join(draft, inside(name)));
        if (!existsSync(join(draft, inside(name)))) throw new BadArchive(`The archive of ${entry.title} does not hold ${inside(name)}.`);
        writeJson(join(draft, "rbxkit-origin.json"), { name, version: entry.version, licence: entry.licence, home: entry.home, address: file.url, sha256: file.sha256 });
        rmSync(target, { recursive: true, force: true });
        patient(() => renameSync(draft, target));
        rmSync(load, { force: true });
      } catch (error) {
        rmSync(draft, { recursive: true, force: true });
        if (error instanceof NoFile) ctx.fail(error.message, error.advice);
        if (error instanceof BadArchive) { rmSync(load, { force: true }); ctx.fail(`${entry.title} could not be unpacked. ${error.message}`, "Run the same command again. When it happens twice, report it to the makers of RBXKit."); }
        if (error.code === "ENOSPC") ctx.fail(`The disk is full. ${entry.title} was not installed.`, `Make room for about 300 MB in ${home} and run the same command again.`);
        if (["EACCES", "EPERM", "EROFS"].includes(error.code)) ctx.fail(`The folder ${home} may not be written to. ${entry.title} was not installed.`, "Set RBXKIT_HOME to a folder of your own and run the same command again.");
        throw error;
      }
      // A virus scanner may take the program away right after it was written.
      if (!existsSync(goal) || statSync(goal).size === 0) ctx.fail(`${entry.title} was unpacked and then disappeared from ${target}.`, "A virus scanner did that. Allow this folder in the scanner and run the same command again.");
      return { path: goal, fresh: true };
    };
    const end = await withLock(join(home, "tools", `.lock-${name}`), work, { wait: 15 * 60_000, waiting: () => say(`Another window is loading ${entry.title} right now. Waiting for it.`) });
    if (end.busy) ctx.fail(`Another window has been loading ${entry.title} for 15 minutes.`, "Close it, or wait until it is done, then run the same command again.");
    return end.value;
  }

  return {
    home, system, list, find, fileFor, wanted, test, install, folderOf,
    async get(name) {
      const path = find(name);
      if (path) return path;
      const entry = list()[name];
      if (entry && !fileFor(name)) return ctx.fail(`${entry.title} has no version for this computer (${systemTitle(system)}).`, entry.instead ? `Use ${list()[entry.instead].title} in its place.` : "");
      if (entry?.needed === "ask") return ctx.fail(`${entry.title} is not here. It ${entry.does}.`, `Ask the person first: it is a program made by others (${entry.licence}, ${megabytes(fileFor(name).size)}, ${entry.home}). After a yes: rbx doctor --fix --with ${name}`);
      return ctx.fail(`The tool "${name}" is not installed yet.`, "rbx doctor --fix downloads it from its official page and compares the checksum.");
    },
  };
}

function explainStart(text, end) {
  if (end.late) return "it does not answer";
  if (/GLIBC(XX)?_[\d.]+'? not found/.test(text)) return "this Linux is too old for it (its C library lacks a version the program asks for). Ubuntu 22.04, Debian 12 or newer has it";
  if (/ENOENT|no such file/i.test(text) && process.platform === "linux") return "it cannot start: this Linux has no glibc (Alpine and the like). Use Debian, Ubuntu or Fedora";
  if (/ENOEXEC|EBADARCH|Exec format|Bad CPU type|UNKNOWN/i.test(text)) return "it is made for another kind of computer";
  if (/EACCES|EPERM/.test(text)) return "the system does not let it start (a virus scanner or a rule of the computer)";
  return `it does not start: ${text.split("\n")[0].slice(0, 160) || `code ${end.code}`}`;
}
