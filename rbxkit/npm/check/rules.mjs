// Is the kit complete and does it fit together? Each rule gives a list of findings: { file, line, say, look }.
// look: true means "a person should decide"; everything else has to be repaired before a release.
import { createHash } from "node:crypto";
import { posix } from "node:path";
import { gzipSync } from "node:zlib";
import { head, places } from "./kit.mjs";

const GUIDES = /^(SKILL\.md|(skills|commands|references)\/.*\.md)$/, PAGES = /^(README(\.vi)?|NOTICE|CREDITS)\.md$/;
const GAME = /^(core|world|template|games|features)\/.*\.luau$/, FOREIGN = /\/Libraries\/|^data\/api\//;
const STYLES = ["sunny", "island", "hearth", "lantern", "neon", "orbit"];

// 1. One version, one name.
function versions(kit, { tag }) {
  const found = [], { version, name } = kit.json("kit.json") ?? {}, pack = kit.json("package.json") ?? {}, server = kit.json("server.json");
  if (!/^\d+\.\d+\.\d+$/.test(version ?? "")) found.push({ file: "kit.json", say: `The version "${version}" is not of the form 1.2.3.` });
  const same = (file, what, value) => value !== version && found.push({ file, say: `${what} is ${value}, kit.json says ${version}. kit.json is the only place that decides.` });
  same("package.json", "The version", pack.version);
  if (!server) found.push({ file: "server.json", say: "The file for the MCP registry is missing or no valid JSON." });
  else {
    same("server.json", "The version", server.version);
    for (const one of server.packages ?? []) same("server.json", `The version of the package ${one.identifier}`, one.version);
    if (server.name !== pack.mcpName) found.push({ file: "server.json", say: `The name ${server.name} is not the one in package.json (mcpName: ${pack.mcpName}). The registry refuses that.` });
    if ((server.description ?? "").length > 100) found.push({ file: "server.json", say: `The description has ${server.description.length} letters, the registry takes 100.` });
  }
  if (tag !== undefined && tag !== `${name}-v${version}`) found.push({ file: "kit.json", say: `The release is called ${tag}, but this is ${name}-v${version}.` });
  if (pack.name !== name || !pack.bin?.[name] || !kit.holds(pack.bin[name])) found.push({ file: "package.json", say: "Name and start file do not fit to kit.json." });
  if (pack.dependencies || pack.scripts?.install || pack.scripts?.postinstall) found.push({ file: "package.json", say: "The package may not need other packages and may not run anything while it is installed." });
  return found;
}

// 2. Nothing is missing, nothing is too much, and it stays small.
function contents(kit) {
  const found = [], need = ["SKILL.md", "commands/rbx.md", "LICENSE", "LICENSE-ASSETS", "NOTICE.md", "CREDITS.md", "README.md", "README.vi.md", "data/tools.json", "scripts/rbx.mjs", "npm/bin/rbxkit.mjs", "template/gitignore", "template/default.project.json", ...STYLES.flatMap((id) => [`styles/${id}/world.json`, `styles/${id}/ui.json`])];
  for (const file of need) if (!kit.holds(file)) found.push({ file, say: "This file is missing in the package." });
  for (const [folder, what] of [["skills", "short skills"], ["references", "guides"], ["core/ReplicatedStorage/Kit", "modules for both sides"], ["core/ServerScriptService/Kit", "server modules"], ["world", "the world kit"]]) if (!kit.holds(folder)) found.push({ file: folder, say: `The folder with the ${what} is missing or empty.` });
  if (!kit.paths.some((path) => /^games\/[\w-]+\/game\.json$/.test(path))) found.push({ file: "games", say: "There is no starter game yet.", look: true });
  for (const path of kit.paths) { // tests/luau/lab holds the stand-ins that rbx play uses where the engine is missing
    if (/^(tests(?!\/luau\/lab\/)|site|showcase|npm\/(work|check))\/|(^|\/)(node_modules|\.git|\.rbxkit|out|gen|release)\//.test(path) || /(^|\/)(\.env[^/]*|\.npmrc|id_rsa[^/]*|[^/]*\.(pem|key|p12|rbxl|rbxlx|log|tmp))$/i.test(path)) found.push({ file: path, say: "This does not belong into the package." });
    if (/(^|\/)\.gitignore$/.test(path)) found.push({ file: path, say: 'npm leaves files called ".gitignore" out. Call it "gitignore" and give it its name when it is copied.' });
  }
  const sizes = kit.paths.map((path) => [path, kit.data(path)?.length ?? 0]), packed = gzipSync(Buffer.concat(kit.paths.map((path) => kit.data(path) ?? Buffer.alloc(0)))).length;
  if (packed > 6e6) found.push({ file: "package.json", say: `The package has about ${(packed / 1e6).toFixed(1)} MB, the goal is under 6. The largest: ${sizes.sort((a, b) => b[1] - a[1]).slice(0, 5).map(([path, size]) => `${path} ${(size / 1e6).toFixed(1)} MB`).join(", ")}.` });
  if (kit.paths.length > 2000) found.push({ file: "package.json", say: `The package has ${kit.paths.length} files. That makes every installation slow.`, look: true });
  for (const [path, size] of sizes) if (size > 1.6e6) found.push({ file: path, say: `${(size / 1e6).toFixed(1)} MB in one file.`, look: true });
  // Git turns the line ends of texts into LF (.gitattributes), and then the checksum of a foreign file is another one.
  for (const { path, text } of kit.texts(/./)) if (text.includes("\r")) found.push({ file: path, say: "Line ends of Windows. Git changes them, so the file and its checksum would not fit any more. Save it with LF." });
  for (const { path } of kit.texts(/\.json$/)) if (kit.json(path) === null) found.push({ file: path, say: "This is not valid JSON." });
  return found;
}

// 3. The limits of assistants for skills and commands: https://agentskills.io/specification
function skills(kit) {
  const found = [];
  for (const { path, text } of kit.texts(/^(SKILL\.md|skills\/[^/]+\/SKILL\.md)$/)) {
    const top = head(text), folder = path === "SKILL.md" ? "rbxkit" : path.split("/")[1];
    if (!top) { found.push({ file: path, line: 1, say: "It has to begin with --- and the lines name and description." }); continue; }
    if (top.name !== folder) found.push({ file: path, line: 2, say: `The name is "${top.name}", but the folder is called "${folder}". Assistants then do not find it.` });
    if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(folder) || folder.length > 64 || (path !== "SKILL.md" && !folder.startsWith("rbx-"))) found.push({ file: path, say: `The folder "${folder}" has to begin with "rbx-" and hold only small letters, digits and single dashes.` });
    if (!top.description) found.push({ file: path, line: 3, say: "The description is missing." });
    else if (top.description.length >= 1000) found.push({ file: path, line: 3, say: `The description has ${top.description.length} letters. Under 1,000 are allowed.` });
    if (/[<>]/.test(top.description ?? "")) found.push({ file: path, line: 3, say: "Signs like < and > are not allowed in a description." });
    if (top.lines > 500) found.push({ file: path, say: `${top.lines} lines. Assistants read it whole each time: under 500, and the rest into references.` });
  }
  for (const { path, text } of kit.texts(/^commands\/.*\.md$/)) if (!head(text)?.description) found.push({ file: path, line: 1, say: "The line with the description is missing, so the menu shows nothing." });
  return found;
}

// 4. Links and named files lead somewhere, also after the installation, where skills and commands lie beside the kit and not in it.
function links(kit) {
  const found = [];
  for (const { path, text } of [...kit.texts(GUIDES), ...kit.texts(PAGES)]) {
    const page = PAGES.test(path), short = path.startsWith("skills/"), base = posix.dirname(path);
    const look = (target, line, from) => {
      const clean = decodeURI(target.split("#")[0].split("?")[0]);
      if (clean === "" || /[{}*<>…]|\.\.\./.test(clean) || /^[a-z][a-z0-9+.-]*:/i.test(clean)) return;
      const rest = /(?:^|\/)\.\.\/rbxkit\/(.*)$/.exec(clean)?.[1] ?? (clean.startsWith("KIT/") ? clean.slice(4) : null), to = rest !== null ? posix.normalize(rest) : posix.normalize(posix.join(from, clean));
      if (to.startsWith("..") ? !page : !kit.exists(to)) return void found.push({ file: path, line, say: `"${target}" leads nowhere.` });
      if (page || to.startsWith("..")) return;
      const installed = short && rest === null ? to.startsWith(`${base}/`) : !/^(skills|commands|npm|tests|site|showcase)\//.test(to);
      if (!installed || !kit.holds(to)) found.push({ file: path, line, say: `"${target}" exists only in the repository. After the installation it leads nowhere.` });
    };
    for (const { match, line } of places(text, /\]\(([^()\s]+(?:\([^()]*\))?)\)/g)) look(match[1], line, base === "." ? "" : base);
    if (!page) for (const { match, line } of places(text, /(?<![\w./-])((?:KIT|references|scripts|data|styles|core|world|template|games|features)\/[\w./-]*[\w-]\.\w+)(?![\w/])/g)) look(match[1], line, "");
  }
  return found;
}

// 5. Every command a text names exists, with that option.
function commands(kit, { list }) {
  const found = [], byName = new Map(list.map((one) => [one.name, one]));
  for (const one of list) if (one.broken) found.push({ file: `scripts/commands/${one.name}.mjs`, say: `The command cannot be loaded: ${one.broken.message.split("\n")[0]}` });
  const spots = [...kit.texts(GUIDES), ...kit.texts(PAGES), ...kit.texts(/^(template|features|games)\/.*\.(md|json)$/), ...kit.texts(/^data\/[\w-]+\.json$/), ...list.map((one) => ({ path: `scripts/commands/${one.name}.mjs`, text: `${one.summary}\n${one.help ?? ""}` }))];
  for (const { path, text } of spots) {
    for (const { match, line } of places(text, /(?<![\w./:-])(?:npx rbxkit|rbx) ([a-z][a-z-]*)([^\n`"]*)/g)) {
      const [, name, rest] = match, own = match[0].startsWith("npx") && ["update", "uninstall", "list", "install", "help"].includes(name);
      if (own) continue;
      const command = byName.get(name);
      if (!command) { if (name !== "help") found.push({ file: path, line, say: `There is no command "rbx ${name}".` }); continue; }
      for (const [, option] of rest.split(/[;,.] |  /)[0].matchAll(/(?:^|\s)--([a-z][a-z-]*)/g)) if (!["json", "project", "help"].includes(option) && !command.known.includes(option)) found.push({ file: path, line, say: `rbx ${name} has no option --${option}.` });
    }
    for (const { match, line } of places(text, /(?<![\w./-])\/rbx:([a-z][a-z-]*)/g)) if (!kit.holds(`commands/rbx/${match[1]}.md`)) found.push({ file: path, line, say: `There is no command /rbx:${match[1]}.` });
  }
  return found;
}

// 6. The head lines from which the lists of parts are made: -- @part id | one sentence | needs a, b
function parts(kit) {
  const found = [], seen = new Map(), needs = [];
  for (const { path, text } of kit.texts(/^(core|world|features)\/.*\.luau$/)) {
    if (FOREIGN.test(path)) continue;
    const lines = text.split("\n"), at = lines.findIndex((line) => line.startsWith("-- @part"));
    if (at < 0) continue;
    if (at !== 1 || lines[0].trim() !== "--!strict") found.push({ file: path, line: at + 1, say: "The line -- @part has to be line 2, and line 1 has to be --!strict." });
    const [, id, what, need] = /^-- @part ([a-z0-9][\w/-]*) \| ([^|]+?) \| needs ?([^|]*)$/.exec(lines[at].trimEnd()) ?? [];
    if (!id) { found.push({ file: path, line: at + 1, say: "This line has to look like: -- @part name | what it does in one sentence | needs a, b" }); continue; }
    if (what.length < 10 || what.length > 220) found.push({ file: path, line: at + 1, say: `The sentence about ${id} has ${what.length} letters. 10 to 220 are good.`, look: true });
    if (seen.has(id)) found.push({ file: path, line: at + 1, say: `The name ${id} is taken already by ${seen.get(id)}.` });
    seen.set(id, path);
    if (need.trim() && need.trim() !== "nothing") needs.push([path, at + 1, id, need.split(",").map((one) => one.trim())]);
  }
  // A need is the name of a part, a folder of parts (world/base) or a foreign library (spr).
  const libraries = kit.paths.filter((path) => /\/Libraries\/[^/]+\.luau$/.test(path)).map((path) => posix.basename(path, ".luau").toLowerCase()), known = (one) => [...seen.keys()].some((id) => id === one || id === `world/${one}` || id.startsWith(`${one}/`)) || libraries.includes(one.toLowerCase());
  for (const [file, line, id, list] of needs) for (const one of list) if (!known(one)) found.push({ file, line, say: `${id} needs "${one}", but no part has this name.`, look: true });
  return found;
}

// 7. Nothing that may not leave this house: keys, places of this machine, names we do not use.
const SECRETS = [[/\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}/g, "a key of GitHub"], [/\bnpm_[A-Za-z0-9]{36}\b/g, "a key of npm"], [/\bsk-(ant-)?[A-Za-z0-9_-]{24,}/g, "a key of an AI service"], [/\bAKIA[0-9A-Z]{16}\b/g, "a key of Amazon"], [/-----BEGIN [A-Z ]*PRIVATE KEY-----/g, "a private key"], [/_\|WARNING:-DO-NOT-SHARE-THIS[^\s"'`/)]{10,}/g, "a login cookie of Roblox"], [/\b(x-api-key|api[_-]?key)["']?\s*[:=]\s*["'][A-Za-z0-9+/=_-]{40,}["']/gi, "a key"]];
const OURS = /^npm\/|^scripts\/lib\/cloud\/|^scripts\/lib\/check\//; // these files describe such patterns
function leaks(kit) {
  const found = [];
  for (const { path, text } of kit.texts(/./)) {
    for (const [pattern, what] of SECRETS) for (const { line } of places(text, pattern)) found.push({ file: path, line, say: `This looks like ${what}. Take it out, and make it invalid where it was made.` });
    for (const { match, line } of places(text, /\/root\/[\w.-]+|\/home\/(?!you\b|an\b|NAME\b|\w*\.\.\.)[a-z][\w-]*\/|mck-lab|\/tmp\/claude[\w/-]*|[A-Z]:\\+Users\\+(?!An\b|you\b|NAME\b|Public\b)[A-Za-z][\w-]*/g)) if (!OURS.test(path)) found.push({ file: path, line, say: `"${match[0]}" is a place on the machine of somebody who made the kit.` });
    for (const { match, line } of places(text, /roblox[ _-]?kit\b/gi)) found.push({ file: path, line, say: `"${match[0]}" is not our name. The rules of Roblox do not allow it. Write RBXKit.` });
  }
  return found;
}

// 8. Rules of Roblox and of the kit for everything that becomes part of a game.
function games(kit) {
  const found = [], credits = `${kit.text("CREDITS.md") ?? ""}\n${kit.texts(/^data\/[\w-]+\.json$/).map(({ text }) => text).join("\n")}`;
  for (const { path, text } of kit.texts(/\.(luau|json|md)$/)) {
    if (path === "CREDITS.md" || /^data\//.test(path)) continue;
    for (const { match, line } of places(text, /(?:rbxassetid:\/\/|asset\/\?id=|(?:LoadAsset(?:Async)?|InsertService[^\n]{0,30})\(\s*|\brequire\(\s*)(\d{5,})/g)) {
      if (/require/.test(match[0])) found.push({ file: path, line, say: "Code is loaded by its number. Nobody can read what it does, and it can change at any time." });
      else if (!new RegExp(`\\b${match[1]}\\b`).test(credits)) found.push({ file: path, line, say: `The asset number ${match[1]} is not listed. Write author and licence into CREDITS.md or into a list in data/.` });
    }
  }
  for (const { path, text } of kit.texts(GAME)) {
    if (FOREIGN.test(path)) continue;
    const code = text.replace(/--\[(=*)\[[^]*?\]\1\]/g, (all) => all.replace(/[^\n]/g, " ")).replace(/--[^\n]*/g, "");
    for (const { match, line } of places(code, /["'`][^"'`\n]*\bhttps?:\/\/[^"'`\n]*/g)) found.push({ file: path, line, say: `A web address in a text of the game (${match[0].slice(1, 60)}). Roblox forbids addresses in games: https://about.roblox.com/community-standards` });
    for (const { match, line } of places(code, /\b(loadstring|getfenv|setfenv)\s*\(|\.ROBLOSECURITY|getAuthCookie/g)) found.push({ file: path, line, say: `"${match[0]}" is forbidden in the kit.` });
  }
  for (const path of kit.paths.filter((one) => /\.(png|jpe?g|webp|gif|svg|ico|ttf|otf|ogg|mp3|wav|rbxmx?)$/i.test(one))) {
    if (/roblox|studio|robux|logo|badge|claude|openai|chatgpt|discord|youtube/i.test(posix.basename(path))) found.push({ file: path, say: "This looks like the logo of somebody else. Logos are not part of the kit." });
    else if (!/^games\/[\w-]+\/pictures\//.test(path) && !credits.includes(path)) found.push({ file: path, say: "Nobody has written down where this file comes from. Add a line to CREDITS.md.", look: true });
  }
  return found;
}

// 9. Foreign files: each has its line, and what is called unchanged is unchanged.
function credits(kit) {
  const found = [], text = kit.text("CREDITS.md") ?? "", rows = places(text, /^\| `([^`]+)` \|(.*)$/gm).map(({ match, line }) => ({ path: match[1], rest: match[2], line }));
  for (const { path, rest, line } of rows) {
    if (!kit.holds(path)) { found.push({ file: "CREDITS.md", line, say: `${path} is not in the package any more.` }); continue; }
    const sum = /`([0-9a-f]{64})`\s*\|\s*$/.exec(rest)?.[1];
    if (sum && createHash("sha256").update(kit.data(path)).digest("hex") !== sum) found.push({ file: path, say: "This foreign file was changed, or renewed without a new line in CREDITS.md." });
    if (!/\b(MIT|Apache-2\.0|BSD|ISC|0BSD|Unlicense|CC0|CC BY 4\.0|facts)\b/.test(rest) || /\bA?GPL/.test(rest)) found.push({ file: "CREDITS.md", line, say: `The licence of ${path} is not one of those the kit allows.` });
  }
  for (const path of kit.paths) if (/\/Libraries\/.*\.luau$/.test(path) && !rows.some((row) => path === row.path || path.startsWith(row.path))) found.push({ file: path, say: "A foreign file without a line in CREDITS.md." });
  return found;
}

// 10. What went wrong on real computers of other people once and may not come back.
function lessons(kit) {
  const found = [], tools = kit.json("data/tools.json")?.tools ?? {};
  for (const { path, text } of kit.texts(/^(scripts|npm)\/.*\.mjs$/)) {
    for (const { line } of places(text, /["'`](powershell|pwsh)(\.exe)?["'`]/gi)) found.push({ file: path, line, say: "This starts PowerShell. Inside of PowerShell 7 the older one gets wrong modules and fails. Use Node." });
    for (const { line } of places(text, /api\.github\.com/g)) found.push({ file: path, line, say: "GitHub answers only 60 questions an hour for a whole street. Use the fixed address of the file." });
  }
  for (const [name, tool] of Object.entries(tools)) for (const [system, file] of Object.entries(tool.files ?? {})) {
    if (!/^https:\/\//.test(file.url) || /\/latest\/|\/(main|master)\//.test(file.url)) found.push({ file: "data/tools.json", say: `${name} for ${system}: the address is not a fixed one (${file.url}).` });
    if (!/^[0-9a-f]{64}$/.test(file.sha256 ?? "") || !(file.size > 0)) found.push({ file: "data/tools.json", say: `${name} for ${system}: size or checksum is missing.` });
  }
  return found;
}

// 11. The tone: no emoji, no dashes as decoration.
function tone(kit) {
  const found = [];
  for (const { path, text } of [...kit.texts(GUIDES), ...kit.texts(PAGES), ...kit.texts(/^template\/.*\.md$/)]) {
    for (const { match, line } of places(text, /(?![©®™])\p{Extended_Pictographic}/gu)) found.push({ file: path, line, say: `An emoji (${match[0]}). The kit writes without them.` });
    for (const { line } of places(text, / [–—] /g)) found.push({ file: path, line, say: "A long dash. Two sentences read easier.", look: true });
  }
  return found;
}

export const RULES = { versions, contents, skills, links, commands, parts, leaks, games, credits, lessons, tone };
