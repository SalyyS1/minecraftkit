// Finds Roblox Studio on this computer and says what stands between Studio and the assistant.
// Studio brings its own server for assistants (MCP). Its switch lies inside Studio (Assistant > ... > Settings > MCP Servers) and
// cannot be read from outside, so the kit never claims that it is on: it says how to see it.
// Sources, read 23 December 2026: https://create.roblox.com/docs/studio/mcp  https://create.roblox.com/docs/en-us/studio/cli
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";

export const SWITCH = "In Studio, with a place open: Assistant > ... > Settings > MCP Servers > Enable Studio as MCP server, then Quick connect and the name of your assistant. A green dot there means: connected.";

const time = (path) => { try { return statSync(path).mtimeMs; } catch { return 0; } };

// -> { installed, program, server, start, version, trouble: [{ say, do }], possible }
export function findStudio({ platform = process.platform, vars = process.env, home = homedir() } = {}) {
  if (platform === "win32") {
    const base = vars.LOCALAPPDATA ? join(vars.LOCALAPPDATA, "Roblox") : join(home, "AppData", "Local", "Roblox");
    const roots = [join(base, "Versions"), ...[vars["ProgramFiles(x86)"], vars.ProgramFiles].filter(Boolean).map((folder) => join(folder, "Roblox", "Versions"))];
    const found = [];
    for (const root of roots) for (const name of existsSync(root) ? readdirSync(root) : []) {
      const program = join(root, name, "RobloxStudioBeta.exe");
      if (existsSync(program)) found.push({ program, folder: join(root, name), version: name, time: time(program) });
    }
    if (found.length === 0) return { possible: true, installed: false, trouble: [] };
    const newest = found.sort((a, b) => b.time - a.time)[0];
    const server = join(newest.folder, "StudioMCP.exe"), start = join(base, "mcp.bat"), trouble = [];
    if (!existsSync(server)) trouble.push({ say: "This Studio is too old: it has no server for assistants.", do: "Start Studio once and let it update itself." });
    // The start file mcp.bat stops at a space in the path, and names with letters like "ầ" are a known source of trouble.
    else if (/\s/.test(base) || /[^\x20-\x7e]/.test(base)) trouble.push({ say: `The name of the Windows user has a space or a special letter (${base}). The start file mcp.bat of Studio can fail there.`, do: `When Quick connect does not work, connect the program directly: claude mcp add Roblox_Studio -s user -- "${server}"   (repeat it after an update of Studio, the folder changes)` });
    return { possible: true, installed: true, program: newest.program, server: existsSync(server) ? server : null, start: existsSync(start) ? start : null, version: newest.version, trouble };
  }
  if (platform === "darwin") {
    const app = [join("/Applications", "RobloxStudio.app"), join(home, "Applications", "RobloxStudio.app")].find((path) => existsSync(path));
    if (!app) return { possible: true, installed: false, trouble: [] };
    const server = join(app, "Contents", "MacOS", "StudioMCP");
    let version = "";
    try { version = /CFBundleShortVersionString<\/key>\s*<string>([^<]+)/.exec(readFileSync(join(app, "Contents", "Info.plist"), "utf8"))?.[1] ?? ""; } catch { /* not readable */ }
    return { possible: true, installed: true, program: join(app, "Contents", "MacOS", "RobloxStudio"), server: existsSync(server) ? server : null, start: null, version, trouble: existsSync(server) ? [] : [{ say: "This Studio is too old: it has no server for assistants.", do: "Start Studio once and let it update itself." }] };
  }
  return { possible: false, installed: false, trouble: [] };
}

// Is Studio open right now? null when that cannot be found out.
export async function studioRuns(run, platform = process.platform) {
  try {
    if (platform === "win32") return /RobloxStudioBeta\.exe/i.test((await run("tasklist", ["/FI", "IMAGENAME eq RobloxStudioBeta.exe", "/NH"], { timeout: 8000 })).out);
    if (platform === "darwin") return (await run("pgrep", ["-x", "RobloxStudio"], { timeout: 5000 })).code === 0;
  } catch { /* no such program */ }
  return platform === "linux" ? false : null;
}
