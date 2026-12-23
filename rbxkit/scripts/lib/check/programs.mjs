// The checks other people's programs do for us, and their messages in plain words:
//   types   luau-lsp analyze with the Roblox types (data/api/roblox.d.luau) and the source map of Rojo
//   names   lute lint with the rules of Roblox (data/api/lints); where Lute has no version, selene (data/api/selene)
// Each gives { findings } or { skipped: "why" }. A program that is missing or falls over is never counted as "ok".
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { gunzipSync } from "node:zlib";
import { writeWhole } from "../core/files.mjs";
import { toLuau } from "../core/luau.mjs";
import { ascii, inside, plainFolder } from "../core/paths.mjs";
import { finding } from "./rules.mjs";
import { inProject } from "./project.mjs";

const kitFile = (file) => /(^|\/)(Libraries|Vendor|Dependencies|Packages|_Index)\//.test(file);

// Luau's own small hints that are worth a word; unused names are not a mistake a player sees
const HINTS = { TableLiteral: "double-key", MisleadingAndOr: "always-same", ForRange: "lint", UninitializedLocal: "lint", DuplicateCondition: "lint", DuplicateFunction: "lint", FormatString: "lint", TableOperations: "lint", ComparisonPrecedence: "lint", UnreachableCode: "lint", IntegerParsing: "lint", CommentDirective: "lint" };

function plainType(message, api, named) {
  let m;
  if ((m = /^Key '(.+?)' not found in (?:external type|class) '(?:Enum\.(\w+)|(\w+))'/.exec(message))) {
    const near = m[2] ? api.near(m[1], Object.keys(api.enums[m[2]] ?? {})) : api.has(m[3]) ? api.near(m[1], [...new Set(api.chain(m[3]).flatMap((cls) => [...api.own(cls).keys()]))]) : null;
    return { rule: "engine-name", say: m[2] ? `Enum.${m[2]} has no "${m[1]}"${near ? `; "${near}" is meant` : ""}.` : `${m[3]} has no "${m[1]}"${near ? `; "${near}" is meant` : ""}.`, do: near ? `Write ${near}.` : api.has(m[3] ?? "") ? "When it is a thing inside, reach it with :WaitForChild(\"" + m[1] + "\") or FindFirstChild; else correct the name." : undefined };
  }
  if ((m = /^Key '(.+?)' not found in table '?(.{0,80}?)'?\.?(?:\s+Did you mean '(.+?)'\?)?$/s.exec(message))) return { say: `This table has no "${m[1]}"${m[3] ? `; "${m[3]}" is meant` : ""}.`, do: m[3] ? `Write ${m[3]}.` : "Correct the name, or add it where the table is made." };
  if ((m = /^Value of type '(.+?)' could be nil/s.exec(message))) return { say: `This value (${m[1].replace(/\s+/g, " ").slice(0, 60)}) can be missing here.`, do: "Ask first: if value then ... end, or leave the function when it is nil." };
  if ((m = /^Unknown global '(.+?)'/.exec(message))) return { say: `"${m[1]}" is known nowhere in this file.`, do: "Correct the spelling, or make it first with local." };
  if ((m = /^Invalid (class|service) name '(.+?)'/.exec(message))) { const near = api.near(m[2], Object.keys(api.raw)); return { rule: "engine-name", say: `There is no ${m[1]} "${m[2]}"${near ? `; "${near}" is meant` : ""}.`, do: near ? `Write ${near}.` : undefined }; }
  if ((m = /^Expected this to be '(.+?)', but got '(.+?)'/s.exec(message))) return { say: `A ${m[1].replace(/\s+/g, " ").slice(0, 60)} is needed here, but this is a ${m[2].replace(/\s+/g, " ").slice(0, 60)}.` };
  if ((m = /^Argument count mismatch\. (.+)/s.exec(message))) return { say: `Wrong number of values: ${m[1][0].toLowerCase()}${m[1].slice(1).replace(/\s+/g, " ")}.`.replace(/\.\.$/, "."), do: "A method is called with a colon: thing:Destroy()." };
  if ((m = /^Property (\w+) of type '(.+?)' is read-only/.exec(message))) return { rule: "engine-name", say: `${m[2]} has no "${m[1]}" that can be written.` };
  if ((m = /^Unknown require: (.+)/.exec(message))) return { say: `There is no module ${named(m[1]).replace(/\.luau?$/, "")}.`, do: "Correct the path in require, or bring the module in; when it belongs to the kit: rbx parts." };
  return { say: message.replace(/\s+/g, " ").slice(0, 220).replace(/\.?$/, ".") };
}

// Modules of the kit that nobody has changed were tested by its makers: a third of the time is saved without them.
// Very many names do not fit into one command of Windows; then the whole folder is given and the answer is sifted.
const own = (unit) => !unit.tool && !unit.foreign && unit.original !== "same";
// front: letters that come before each name.
function wanted(units, folders, front = 0) {
  if (!units.length) return folders;
  const files = units.filter((unit) => own(unit) && /\.luau?$/.test(unit.file)).map((unit) => unit.file);
  return files.reduce((sum, file) => sum + file.length + front + 3, 0) < 24_000 ? files : folders;
}

// The source map of Rojo names files from the project folder on. luau-lsp works elsewhere, so it gets a copy with whole ways.
function wholeMap(root, map) {
  const go = (node) => ({ ...node, ...(node.filePaths ? { filePaths: node.filePaths.map((file) => resolve(root, file)) } : {}), ...(node.children ? { children: node.children.map(go) } : {}) });
  const file = join(root, "out", "check", "sourcemap-whole.json");
  writeWhole(file, JSON.stringify(go(JSON.parse(readFileSync(map, "utf8")))));
  return file;
}

export async function types({ root, folders, run, program, kitRoot, map, api, units = [] }) {
  const definitions = join(kitRoot, "data", "api", "roblox.d.luau");
  if (!program) return { skipped: "luau-lsp is not installed" };
  if (!existsSync(definitions)) return { skipped: "the types of Roblox are missing in the kit" };
  const files = wanted(units, folders, root.length);
  if (!files.length) return { findings: [] };
  // It works from the beginning of the drive and gets whole ways; core/paths.mjs says why. It names files from there on.
  const front = plainFolder(root), named = (text) => inProject(root, inside(resolve(front, text), root) ? resolve(front, text) : text);
  const args = ["analyze", "--platform=roblox", `--definitions=@roblox=${definitions}`, "--formatter=plain", ...(map ? [`--sourcemap=${wholeMap(root, map)}`] : []), "--ignore=**/Libraries/**", "--ignore=**/Vendor/**", "--ignore=**/Packages/**", ...files.map((file) => join(root, file))];
  const end = await run(program, args, { cwd: front, timeout: 60_000 });
  const lines = `${end.out}\n${end.err}`.split(/\r?\n/), found = [], kits = new Set(units.filter((unit) => unit.kit && unit.original === "same").map((unit) => unit.file));
  let last = null;
  for (const line of lines) {
    const m = /^(.+?):(\d+):(\d+)-(\d+): \((?:E|W)\d+\) (\w+): ([\s\S]*)$/.exec(line);
    // with a source map the name is followed by the place in the game: src/A.luau [game/ServerScriptService/A]
    if (m) found.push((last = { file: named(m[1].replace(/ \[[^\]]*\]$/, "")), line: Number(m[2]), kind: m[5], message: m[6] }));
    else if (last && /^\s+\S/.test(line)) last.message += "\n" + line;
    else if (!/^\[(INFO|WARN)\]/.test(line)) last = null;
  }
  if (end.late) return { skipped: "luau-lsp was not ready after 60 seconds" };
  if (!found.length && end.code !== 0) return { skipped: `luau-lsp stopped: ${lines.find((line) => line.trim() && !/^\[(INFO|WARN)\]/.test(line)) ?? `code ${end.code}`}` };
  const out = [];
  for (const { file, line, kind, message } of found) {
    if (kitFile(file) || kits.has(file)) continue;
    // a mistake that follows from another one: a module that cannot be read has no types
    if (message.includes("*error-type*") && found.some((other) => other.file !== file && ["SyntaxError", "TypeError"].includes(other.kind) && !other.message.includes("*error-type*"))) continue;
    if (kind === "SyntaxError") out.push(finding("syntax", { file, line, say: `This cannot be read: ${message.replace(/\s+/g, " ").slice(0, 160)}.` }));
    else if (kind === "TypeError") { const { rule = "type", ...more } = plainType(message, api, named); out.push(finding(rule, { file, line, ...more, check: "types", raw: message.slice(0, 400) })); }
    else if (kind === "DeprecatedApi") out.push(finding("engine-old", { file, line, say: message.replace(/^(?:Function|Member) '(.+?)' is deprecated,? ?(?:use '(.+?)' instead)?.*$/s, (all, old, now) => `${old} is old${now ? `; ${now} is the new name` : ""}.`), check: "types" }));
    else if (HINTS[kind]) out.push(finding(HINTS[kind], { file, line, say: message.replace(/\s+/g, " ").replace(/\.?$/, "."), check: "types" }));
  }
  // "can be missing" says it all; "a Model is needed, but this is a Model?" is the same mistake in harder words
  const missing = new Set(out.filter((one) => / can be missing here\.$/.test(one.say)).map((one) => `${one.file}:${one.line}`));
  return { findings: out.filter((one) => !(missing.has(`${one.file}:${one.line}`) && /\?\.$/.test(one.say))) };
}

// The tests of the game itself: tests/*.test.luau are small Lune programs that end with code 0 when everything is right.
export async function ownTests({ root, files, run, lune }) {
  if (!lune) return { skipped: "lune is not installed" };
  const out = [], waiting = [...files];
  const worker = async () => {
    for (let file = waiting.shift(); file; file = waiting.shift()) {
      const end = await run(lune, ["run", file.replace(/\.luau?$/, "")], { cwd: root, timeout: 30_000 });
      if (end.code === 0) continue;
      const lines = `${end.out}\n${end.err}`.split(/\r?\n/).map((line) => line.trim()).filter(Boolean), wrong = lines.filter((line) => /^(BAD|FAIL|not ok|✗|x )/i.test(line));
      const crash = lines.find((line) => /:\d+: /.test(line)), line = wrong.length ? null : Number(/\.test(?:\.luau)?"?\]?:(\d+)/.exec(crash ?? "")?.[1]) || null;
      const what = end.late ? "it was not ready after 30 seconds" : (wrong[0] ?? crash ?? lines.at(-1) ?? "it ended without a word").replace(/^(BAD|FAIL|not ok)[:\s-]*/i, "").replace(root, "").slice(0, 200);
      out.push(finding("own-test", { file, line, say: `${wrong.length > 1 ? `${wrong.length} tests fail, first` : "A test fails"}: ${what.replace(/[.\s]*$/, "")}.` }));
    }
  };
  await Promise.all(Array.from({ length: Math.min(4, files.length) }, worker));
  return { findings: out };
}

const NAMES = new Set(["unknown_enum", "enum_from_argument", "invalid_class_name", "unknown_member", "unknown_datatype_member"]);
const WRONG = new Set(["suspicious_udim2_new", "color3_new_out_of_range"]);

// Where the rules lie stands in a file and not in the command line; core/paths.mjs says why. A .config.luau of the project does not
// count here: it could switch rules off without a word, and what is right after all is said beside the line (-- check: ...).
function luteSettings(root, kitRoot) {
  const file = "out/check/lute.luau", rules = join(kitRoot, "data", "api", "lints", "rules").replaceAll("\\", "/");
  writeWhole(join(root, file), `return ${toLuau({ rulepaths: [rules] })}\n`);
  return file;
}

export async function names({ root, folders, run, lute, selene, kitRoot, home, api, units = [] }) {
  const mine = (file) => !kitFile(file) && !units.some((unit) => unit.file === file && !own(unit)), files = wanted(units, folders);
  if (!files.length && (lute || selene)) return { findings: [] };
  if (lute) {
    const end = await run(lute, ["lint", "--json", "--no-default-lints", "-c", luteSettings(root, kitRoot), ...(files.every(ascii) ? files : folders)], { cwd: root, timeout: 60_000 });
    if (end.late) return { skipped: "lute was not ready after 60 seconds" };
    let answer = null;
    try { answer = JSON.parse(end.out.slice(end.out.indexOf("{"))); } catch { /* said below */ }
    if (end.code === 2 || !answer) return { skipped: `lute stopped: ${(end.err || end.out).trim().split("\n")[0].slice(0, 160) || `code ${end.code}`}` };
    const out = [];
    for (const { uri, items } of answer.items ?? []) {
      const file = inProject(root, uri);
      if (!mine(file)) continue;
      for (const { message, code, severity, range, codeDescription } of items) {
        const wrong = severity === 1 || WRONG.has(code);
        if (!wrong && severity > 2) continue; // matters of style
        const near = /Did you mean '(.+?)'/.exec(message)?.[1];
        const id = NAMES.has(code) ? "engine-name" : wrong ? "engine-use" : code === "deprecated_api" ? "engine-old" : "engine-hint";
        out.push(finding(id, { file, line: range.start.line + 1, say: message.replace(/\s+/g, " ").replace(/\.?\??$/, (end2) => end2 || "."), do: near ? `Write ${near}.` : undefined, link: codeDescription, code }));
      }
    }
    return { findings: out, by: "lute" };
  }
  if (selene) {
    const config = seleneConfig({ kitRoot, home, api });
    if (!config) return { skipped: "Lute has no version for this computer, and the list for selene is missing in the kit" };
    const end = await run(selene, ["--config", config, "--display-style", "json", "-n", ...files], { cwd: root, timeout: 60_000 });
    const out = [];
    for (const line of end.out.split(/\r?\n/)) {
      if (!line.startsWith("{")) continue;
      const one = JSON.parse(line), file = inProject(root, one.primary_label.filename);
      // selene cannot read the newest Luau (if local, read and write in types); whether the text is right says luau-lsp
      if (!mine(file) || ["parse_error", "undefined_variable"].includes(one.code)) continue;
      const id = { incorrect_standard_library_use: "engine-name", deprecated: "engine-old", duplicate_keys: "double-key" }[one.code] ?? (one.severity === "Error" || /^roblox_/.test(one.code) ? "engine-use" : "engine-hint");
      out.push(finding(id, { file, line: one.primary_label.span.start_line + 1, say: `${one.message.replace(/`/g, '"').replace(/\.?$/, ".")}`, check: "names", code: one.code }));
    }
    if (!out.length && end.code !== 0 && !end.out.trim()) return { skipped: `selene stopped: ${end.err.trim().split("\n")[0].slice(0, 160)}` };
    return { findings: out, by: "selene" };
  }
  return { skipped: "neither lute nor selene is installed" };
}

function seleneConfig({ kitRoot, home, api }) {
  const packed = join(kitRoot, "data", "api", "selene", "roblox.yml.gz"), folder = join(home, "cache", `selene-${api.version}`);
  if (!existsSync(packed)) return null;
  if (!existsSync(join(folder, "roblox.yml"))) {
    mkdirSync(folder, { recursive: true });
    writeFileSync(join(folder, "roblox.yml"), gunzipSync(readFileSync(packed)));
  }
  const quiet = ["multiple_statements", "unused_variable", "shadowing", "empty_if", "empty_loop", "parenthese_conditions", "unscoped_variables", "global_usage", "high_cyclomatic_complexity", "manual_table_clone", "mixed_table", "bad_string_escape"];
  writeFileSync(join(folder, "selene.toml"), `std = "roblox"\n\n[lints]\n${quiet.map((name) => `${name} = "allow"`).join("\n")}\n`);
  return join(folder, "selene.toml");
}

// The first lines of own files: the type check is only as strict as they ask for.
export function strictness(units, config) {
  const all = config?.languageMode === "strict", out = [], without = [];
  for (const unit of units) {
    if (unit.foreign || unit.tool || unit.thing || unit.original === "same") continue;
    const mode = /^--!(strict|nonstrict|nocheck)\b/m.exec(unit.text.slice(0, 2000))?.[1];
    if (mode === "strict" || (!mode && all)) continue;
    if (mode) out.push(finding("strict", { file: unit.file, line: 1, say: `This file is switched to --!${mode}.` }));
    else without.push({ file: unit.file, line: 1 });
  }
  if (without.length) out.push(finding("strict", { ...without[0], count: without.length, more: without.slice(1), say: without.length === 1 ? "This file does not begin with --!strict." : `${without.length} files do not begin with --!strict.`, do: "Write { \"languageMode\": \"strict\" } into .luaurc, or --!strict into the first line of each file." }));
  return out;
}
