import { existsSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { spawnSync } from "node:child_process";
import { resolveMcpScript, resolvePython } from "./mcp.js";

/** Commands that the installed kit's scripts/mckit.py answers. Everything after the name goes there unchanged. */
export const PROJECT_COMMANDS = ["new", "add", "themes", "status", "build", "look", "check", "try", "ship", "deploy", "undo", "prepare", "tool"];

export function pythonInstallHint(platform = process.platform) {
  if (platform === "win32") return "winget install Python.Python.3.12";
  if (platform === "darwin") return "brew install python";
  return "sudo apt install python3 python3-venv   (Fedora: sudo dnf install python3)";
}

export function runProjectCommand(
  options,
  { error = console.error, platform = process.platform, spawn = spawnSync, cwd = process.cwd(), env = process.env, home = homedir(), packageDir } = {}
) {
  const kit = resolveMcpScript(Object.assign({ cwd, env, home }, packageDir ? { packageDir } : {}));
  if (!kit || kit.error) {
    error("MCKit is not installed on this computer yet. Run this once, then repeat your command:\n  npx minecraftkit install --target both");
    return 1;
  }
  const script = join(kit.root, "scripts", "mckit.py");
  if (!existsSync(script)) {
    error(`The installed kit in ${kit.root} is older than project commands. Update it, then repeat your command:\n  npx minecraftkit@latest update --target both`);
    return 1;
  }
  const python = resolvePython({ platform, spawn });
  if (!python) {
    error(`Python 3.10 or newer was not found. Install it, open a new terminal and repeat your command:\n  ${pythonInstallHint(platform)}`);
    return 1;
  }
  // MCKIT_COMMAND: hints printed by mckit.py then show the command the user really typed.
  const result = spawn(python.executable, ["-B", script, options.command].concat(options.projectArgs), {
    stdio: "inherit",
    env: Object.assign({}, env, { MCKIT_COMMAND: "npx minecraftkit" })
  });
  if (result.error) {
    error(result.error.message);
    return 1;
  }
  return result.status ?? 1;
}
