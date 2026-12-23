// Tells an assistant (Claude Code, Codex, Cursor, Gemini ...) where the server of Roblox Studio is, so that nobody edits a settings file by hand.
// The same entry that "Quick connect" in Studio writes, under the same name, never twice. Each old file is kept beside the new one.
// Places and formats were read on 23 December 2026 on the pages of the makers (PAGES below). The entries for Claude Code 2.1 and
// Codex 0.177 were written with these programs themselves and compared.
import { copyFileSync, existsSync, mkdirSync, readFileSync, statSync } from "node:fs";
import { delimiter, dirname, join } from "node:path";
import { writeWhole } from "../core/files.mjs";

export const NAME = "Roblox_Studio";
const OURS = /mcp\.bat|StudioMCP/i, OLD = /rbx-studio-mcp|studio-rust-mcp/i;

export const PAGES = {
  claude: "https://code.claude.com/docs/en/mcp", codex: "https://learn.chatgpt.com/docs/extend/mcp", cursor: "https://cursor.com/docs/mcp", gemini: "https://geminicli.com/docs/tools/mcp-server/",
  antigravity: "https://antigravity.google/docs/mcp", vscode: "https://code.visualstudio.com/docs/copilot/reference/mcp-configuration", "claude-desktop": "https://modelcontextprotocol.io/docs/develop/connect-local-servers",
};

// at = { platform, home, vars, root (project folder or null), studio (answer of findStudio) }
const isDir = (path) => { try { return statSync(path).isDirectory(); } catch { return false; } };
export function programIn(at, name) {
  const ends = at.platform === "win32" ? [".exe"] : [""]; // .cmd files cannot be started without a shell, so they do not count
  for (const folder of String(at.vars.PATH ?? at.vars.Path ?? "").split(at.platform === "win32" ? ";" : delimiter).filter(Boolean)) for (const end of ends) { const file = join(folder, name + end); if (existsSync(file)) return file; }
  return null;
}

// How the server is started. The form of the official plugin of Roblox: mcp.bat has to run from its own folder.
export function entryFor(at) {
  const { studio } = at;
  if (at.platform === "win32") {
    if (studio?.server && (/\s/.test(studio.server) || /[^\x20-\x7e]/.test(studio.server))) return { command: studio.server, args: [], moves: true };
    return { command: "cmd.exe", args: ["/c", "cd /d %LOCALAPPDATA%\\Roblox && .\\mcp.bat"] };
  }
  return { command: studio?.server ?? "/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP", args: [] };
}

const appData = (at) => (at.platform === "win32" ? at.vars.APPDATA ?? join(at.home, "AppData", "Roaming") : join(at.home, "Library", "Application Support"));
const codexHome = (at) => at.vars.CODEX_HOME ?? join(at.home, ".codex");

export const ASSISTANTS = {
  claude: {
    title: "Claude Code", found: (at) => Boolean(programIn(at, "claude")) || isDir(join(at.home, ".claude")), runs: (at) => Boolean(at.vars.CLAUDECODE),
    file: (at) => (at.root ? join(at.root, ".mcp.json") : null), kind: "json", list: "mcpServers", more: { type: "stdio" },
    after: "In Claude Code type /mcp and choose Roblox_Studio, or start a new session. It may ask once whether this server may run: yes.",
  },
  codex: { title: "Codex and the ChatGPT app", found: (at) => Boolean(programIn(at, "codex")) || isDir(codexHome(at)), runs: (at) => Object.keys(at.vars).some((name) => name.startsWith("CODEX_SANDBOX") || name === "CODEX_THREAD_ID"), file: (at) => join(codexHome(at), "config.toml"), kind: "toml", after: "Start the ChatGPT app again, or open a new thread in Codex with /new." },
  cursor: { title: "Cursor", found: (at) => isDir(join(at.home, ".cursor")), runs: (at) => Boolean(at.vars.CURSOR_AGENT || at.vars.CURSOR_TRACE_ID), file: (at) => join(at.home, ".cursor", "mcp.json"), kind: "json", list: "mcpServers", more: { type: "stdio" }, after: "Close Cursor and start it again." },
  gemini: { title: "Gemini CLI", found: (at) => Boolean(programIn(at, "gemini")) || existsSync(join(at.home, ".gemini", "settings.json")), runs: (at) => Boolean(at.vars.GEMINI_CLI), file: (at) => join(at.home, ".gemini", "settings.json"), kind: "json", list: "mcpServers", more: {}, after: "Start Gemini CLI again. /mcp shows the server." },
  antigravity: {
    title: "Antigravity", found: (at) => isDir(join(at.home, ".gemini", "config")) || isDir(join(at.home, ".gemini", "antigravity")), runs: () => false,
    file: (at) => { const now = join(at.home, ".gemini", "config", "mcp_config.json"), before = join(at.home, ".gemini", "antigravity", "mcp_config.json"); return !existsSync(now) && existsSync(before) ? before : now; },
    kind: "json", list: "mcpServers", more: {}, after: "In Antigravity: Manage MCP Servers, then Refresh. Or start it again.",
  },
  vscode: { title: "Visual Studio Code", found: (at) => isDir(join(at.home, ".vscode")), runs: () => false, file: (at) => (at.root ? join(at.root, ".vscode", "mcp.json") : null), kind: "json", list: "servers", more: { type: "stdio" }, after: "Open the project folder in Visual Studio Code. It asks whether the server may be started: yes." },
  "claude-desktop": { title: "Claude Desktop", found: (at) => isDir(join(appData(at), "Claude")), runs: () => false, file: (at) => join(appData(at), "Claude", "claude_desktop_config.json"), kind: "json", list: "mcpServers", more: {}, after: "Quit Claude Desktop completely (not only the window) and start it again." },
};

const readJsonFile = (file) => { try { return { data: JSON.parse(readFileSync(file, "utf8").replace(/^\uFEFF/, "") || "{}") }; } catch (error) { return error.code === "ENOENT" ? { data: null } : { broken: true }; } };
const kindOf = (entry) => { const text = [entry?.command, ...(entry?.args ?? [])].join(" "); return OURS.test(text) ? "right" : OLD.test(text) ? "old" : "other"; };

const TABLE = new RegExp(`^\\s*\\[\\s*mcp_servers\\s*\\.\\s*["']?([\\w-]+)["']?\\s*\\]\\s*$`);
function tables(text) { // the [mcp_servers.NAME] tables of a TOML file: each goes from its head to the next head
  const lines = text.split("\n"), heads = lines.flatMap((line, i) => (/^\s*\[/.test(line) ? [i] : []));
  const found = heads.flatMap((from, n) => { const name = TABLE.exec(lines[from])?.[1], to = heads[n + 1] ?? lines.length; return name ? [{ name, from, to, text: lines.slice(from, to).join("\n") }] : []; });
  return { lines, found };
}

// state: "none", "right", "old" (points to the archived server), "other" (same name, something else), "broken" (file not readable)
export function look(id, at) {
  const one = ASSISTANTS[id], file = one.file(at), answer = { id, title: one.title, found: one.found(at), runs: one.runs(at), file, state: "none" };
  if (id === "claude") {
    // Entries that Claude Code keeps itself. Only the names of servers are read there, nothing is written.
    const mine = readJsonFile(at.vars.CLAUDE_CONFIG_DIR ? join(at.vars.CLAUDE_CONFIG_DIR, ".claude.json") : join(at.home, ".claude.json")).data, settings = readJsonFile(join(at.vars.CLAUDE_CONFIG_DIR ?? join(at.home, ".claude"), "settings.json")).data;
    if (Object.entries(settings?.enabledPlugins ?? {}).some(([name, on]) => on && /^roblox-studio@/.test(name))) return { ...answer, state: "right", by: "the official plugin of Roblox" };
    for (const list of [mine?.mcpServers, at.root ? mine?.projects?.[at.root]?.mcpServers ?? mine?.projects?.[at.root.replaceAll("\\", "/")]?.mcpServers : null]) for (const entry of Object.values(list ?? {})) if (kindOf(entry) === "right") return { ...answer, state: "right", by: "an entry of Claude Code" };
  }
  if (!file) return answer;
  if (one.kind === "toml") {
    let text; try { text = readFileSync(file, "utf8"); } catch { return answer; }
    for (const table of tables(text).found) { const kind = OURS.test(table.text) ? "right" : OLD.test(table.text) ? "old" : table.name === NAME ? "other" : null; if (kind) return { ...answer, state: kind, name: table.name }; }
    return /mcp_servers\s*=|Roblox_Studio/.test(text.replace(/#.*/g, "")) ? { ...answer, state: "broken" } : answer; // written in a form the kit does not touch
  }
  const { data, broken } = readJsonFile(file);
  if (broken || (data && (typeof data !== "object" || Array.isArray(data)))) return { ...answer, state: "broken" };
  for (const [name, entry] of Object.entries(data?.[one.list] ?? {})) { const kind = kindOf(entry); if (kind !== "other" || name === NAME) return { ...answer, state: kind, name }; }
  return answer;
}

const quoted = (text) => (/['\n]/.test(text) ? JSON.stringify(text) : text.includes("\\") ? `'${text}'` : `"${text}"`);

// Writes the entry. Everything else in the file stays. Gives { file, copy, how }.
export async function connect(id, at, run) {
  const one = ASSISTANTS[id], { command, args } = entryFor(at), program = id === "claude" ? programIn(at, "claude") : null;
  if (program) {
    // Claude Code writes its own file all the time while it runs. Its own command is the only safe way into it.
    const { code, out, err } = await run(program, ["mcp", "add", "--scope", "user", "--transport", "stdio", NAME, "--", command, ...args], { timeout: 60_000 });
    if (code === 0) return { file: "the settings of Claude Code", copy: null, how: "claude mcp add" };
    if (/already exists/i.test(out + err)) return { file: "the settings of Claude Code", copy: null, how: "was there" };
  }
  const file = one.file(at);
  if (!file) return null;
  let old = null;
  try { old = readFileSync(file, "utf8"); } catch { /* new file */ }
  let text;
  if (one.kind === "toml") {
    const table = [`[mcp_servers.${NAME}]`, `command = ${quoted(command)}`, ...(args.length > 0 ? [`args = [${args.map(quoted).join(", ")}]`] : [])], { lines, found } = tables(old ?? ""), mine = found.find((entry) => entry.name === NAME || OLD.test(entry.text));
    if (mine) lines.splice(mine.from, mine.to - mine.from, ...table, ""), (text = lines.join("\n"));
    else text = `${old ? old.replace(/\s*$/, "\n\n") : ""}${table.join("\n")}\n`;
  } else {
    const data = readJsonFile(file).data ?? {}, indent = /^([ \t]+)"/m.exec(old ?? "")?.[1] ?? "  ";
    data[one.list] ??= {};
    for (const [name, entry] of Object.entries(data[one.list])) if (kindOf(entry) === "old") delete data[one.list][name];
    data[one.list][NAME] = { ...one.more, command, ...(args.length > 0 ? { args } : {}) };
    text = JSON.stringify(data, null, indent) + "\n";
  }
  let copy = null;
  if (old !== null) { copy = `${file}.before-rbxkit`; if (!existsSync(copy)) copyFileSync(file, copy); }
  mkdirSync(dirname(file), { recursive: true });
  writeWhole(file, text);
  return { file, copy, how: "file" };
}

// For every other assistant: the same entry in the common form, to be put where its own guide says.
export const forOthers = (at) => { const { command, args } = entryFor(at); return { json: { mcpServers: { [NAME]: { command, args } } }, line: [command, ...args].join(" ") }; };
