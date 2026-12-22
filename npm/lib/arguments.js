import { TARGETS } from "./constants.js";
import { PROJECT_COMMANDS } from "./project.js";

const COMMANDS = new Set(["setup", "install", "update", "doctor", "commands", "mcp", "docs", "wiki", "showcase", "bot-plan", "version", "help"]);
const VERSION_PATTERN = /^\d+\.\d+\.\d+$/;

function requireValue(argv, index, flag) {
  const value = argv[index + 1];
  if (!value || value.startsWith("-")) throw new Error(`${flag} requires a value.`);
  return value;
}

function parsePositiveInt(raw, flag) {
  if (!/^\d+$/.test(raw)) throw new Error(`${flag} must be a positive integer.`);
  const parsed = Number.parseInt(raw, 10);
  if (parsed < 1) throw new Error(`${flag} must be >= 1.`);
  return parsed;
}

export function parseCliArguments(argv) {
  // Project commands have options of their own; mckit.py reads and explains them.
  if (PROJECT_COMMANDS.includes(argv[0])) return { command: argv[0], projectArgs: argv.slice(1) };
  const options = { target: "both", dryRun: false, json: false, command: "setup" };
  const positional = [];

  for (let index = 0; index < argv.length; index += 1) {
    const token = argv[index];
    if (token === "--target" || token === "-t") {
      options.target = requireValue(argv, index, token);
      if (!["install", "update"].includes(argv[0])) options.targetGiven = true;
      index += 1;
    } else if (token === "--version") {
      options.releaseVersion = requireValue(argv, index, token);
      index += 1;
    } else if (token === "--root") {
      options.kitRoot = requireValue(argv, index, token);
      index += 1;
    } else if (token === "--tools") {
      options.tools = requireValue(argv, index, token);
      index += 1;
    } else if (token === "--bots") {
      options.bots = parsePositiveInt(requireValue(argv, index, token), token);
      index += 1;
    } else if (token === "--ram") {
      options.ramGb = parsePositiveInt(requireValue(argv, index, token), token);
      index += 1;
    } else if (token === "--visual") {
      options.visual = true;
    } else if (token === "--print-config") {
      options.printConfig = true;
    } else if (token === "--dry-run") {
      options.dryRun = true;
    } else if (token === "--json") {
      options.json = true;
    } else if (token === "--yes" || token === "-y") {
      options.yes = true;
    } else if (token === "--help" || token === "-h") {
      options.command = "help";
    } else if (token.startsWith("-")) {
      throw new Error(`Unknown option: ${token}`);
    } else {
      positional.push(token);
    }
  }

  if (positional.length) options.command = positional.shift();
  if (positional.length && ["install", "update"].includes(options.command)) {
    options.target = positional.shift();
  }
  if (positional.length) throw new Error(`Unexpected argument: ${positional[0]}`);
  if (options.tools && options.command !== "mcp") throw new Error("--tools belongs to the mcp command.");
  if (!COMMANDS.has(options.command)) throw new Error(`Unknown command: ${options.command}`);
  if (!TARGETS.includes(options.target)) throw new Error(`Invalid target: ${options.target}. Use codex, claude, or both.`);
  if (options.releaseVersion && !VERSION_PATTERN.test(options.releaseVersion)) {
    throw new Error("--version must use x.y.z SemVer format.");
  }
  return options;
}

export function usage() {
  return `MCKit CLI

  minecraftkit                              set everything up, or update it (--yes: no questions)

After that you only talk to your assistant. The commands below are what it runs for you.

One project, from idea to server:
  minecraftkit new "Jungle Temple" --theme "jungle temple"   working starter in that theme
  minecraftkit build | look | check         build what changed, see it, verify it
  minecraftkit try --accept-eula            local test server, join localhost
  minecraftkit ship                         folder and zip to install
  minecraftkit undo                         back to the version before the last change
  minecraftkit new --help                   every project command has --help

Setup and tools:
  minecraftkit install [codex|claude|both] [--dry-run] [--version x.y.z]
  minecraftkit update [codex|claude|both]
  minecraftkit mcp [--print-config] [--root <dir>] [--tools <core|all|group,...>]
  minecraftkit bot-plan [--bots <N>] [--ram <GB>] [--visual] [--json]
  minecraftkit showcase [--json]
  minecraftkit doctor [--json]
  minecraftkit commands [--json]
  minecraftkit docs            (alias: wiki)
  minecraftkit version

Examples:
  npx minecraftkit install --target both
  npx minecraftkit mcp --print-config
  npx minecraftkit bot-plan --bots 10 --ram 8 --visual
  npx minecraftkit showcase
  npx minecraftkit doctor --json`;
}
