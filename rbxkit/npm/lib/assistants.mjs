// Which assistants there are, how to see that one is here, and from which folder it reads skills.
// Folders read on the official pages on 23 December 2026:
//   Claude Code  https://code.claude.com/docs/en/skills                                    only .claude/skills
//   Codex        https://learn.chatgpt.com/docs/build-skills                               .agents/skills
//   Cursor       https://docs.grok.com/build/agents-window/skills (from cursor.com/docs)   .agents/skills
//   Gemini CLI   https://geminicli.com/docs/cli/skills/                                    .agents/skills
//   Windsurf     https://docs.devin.ai/desktop/cascade/skills (from docs.windsurf.com)     .agents/skills
//   OpenCode     https://opencode.ai/docs/skills/  https://opencode.ai/docs/commands/      .agents/skills and own commands
//   Copilot      https://docs.github.com/en/copilot/concepts/agents/about-agent-skills     .agents/skills
//   Antigravity  https://antigravity.google/docs/skills                                    .gemini/config/skills (app, IDE, CLI)
//   Kiro         https://kiro.dev/docs/skills/                                             .kiro/skills
//   all others   https://github.com/vercel-labs/skills/blob/main/docs/agents.md
import { existsSync } from "node:fs";
import { homedir } from "node:os";
import { delimiter, join } from "node:path";

// A place is a folder that gets files. Several assistants can read the same one.
//   root     below the home folder ("~") or the settings folder ("%"); inside of a project: below the project
//   skills   takes rbxkit and rbx-*;  commands  takes rbx.md and rbx/*.md;  list  the written list of what the kit put there
const PLACES = {
  claude: { root: "~/.claude", project: ".claude", skills: "skills", commands: "commands", list: "skills/rbxkit/installed.json" },
  agents: { root: "~/.agents", project: ".agents", skills: "skills", list: "skills/rbxkit/installed.json" },
  antigravity: { root: "~/.gemini/config", project: ".agents", skills: "skills", list: "skills/rbxkit/installed.json" },
  kiro: { root: "~/.kiro", project: ".kiro", skills: "skills", list: "skills/rbxkit/installed.json" },
  trae: { root: "~/.trae", project: ".trae", skills: "skills", list: "skills/rbxkit/installed.json" },
  continue: { root: "~/.continue", project: ".continue", skills: "skills", list: "skills/rbxkit/installed.json" },
  opencode: { root: "%/opencode", project: ".opencode", commands: "commands", list: "commands/rbx/installed.json" },
};

// signs: folders or files that only this program makes. programs: names on the PATH.
export const ASSISTANTS = [
  { id: "claude", title: "Claude Code", also: ["claude-code"], signs: ["~/.claude"], programs: ["claude"], places: ["claude"] },
  { id: "codex", title: "Codex", also: ["chatgpt", "openai"], signs: ["~/.codex"], programs: ["codex"], places: ["agents"] },
  { id: "cursor", title: "Cursor", signs: ["~/.cursor"], programs: ["cursor"], places: ["agents"] },
  { id: "gemini", title: "Gemini CLI", also: ["gemini-cli"], signs: ["~/.gemini/settings.json", "~/.gemini/oauth_creds.json"], programs: ["gemini"], places: ["agents"] },
  { id: "antigravity", title: "Antigravity", also: ["agy"], signs: ["~/.gemini/antigravity", "~/.gemini/antigravity-ide", "~/.gemini/antigravity-cli", "~/.gemini/config"], programs: ["agy", "antigravity"], places: ["antigravity"] },
  { id: "windsurf", title: "Windsurf", also: ["devin", "cascade"], signs: ["~/.codeium/windsurf", "%/devin"], programs: ["windsurf", "devin"], places: ["agents"] },
  { id: "opencode", title: "OpenCode", also: ["open-code"], signs: ["%/opencode"], programs: ["opencode"], places: ["agents", "opencode"] },
  { id: "copilot", title: "GitHub Copilot", also: ["github-copilot", "github", "vscode"], signs: ["~/.copilot"], programs: ["copilot"], places: ["agents"] },
  { id: "kiro", title: "Kiro", also: ["kiro-cli"], signs: ["~/.kiro"], programs: ["kiro", "kiro-cli"], places: ["kiro"] },
  { id: "cline", title: "Cline", signs: ["~/.cline"], programs: ["cline"], places: ["agents"] },
  { id: "roo", title: "Roo Code", also: ["roo-code"], signs: ["~/.roo"], programs: [], places: ["agents"] },
  { id: "kilo", title: "Kilo Code", also: ["kilo-code"], signs: ["~/.kilo", "~/.kilocode"], programs: ["kilo"], places: ["agents"] },
  { id: "goose", title: "Goose", signs: ["%/goose"], programs: ["goose"], places: ["agents"] },
  { id: "amp", title: "Amp", signs: ["%/amp"], programs: ["amp"], places: ["agents"] },
  { id: "zed", title: "Zed", signs: ["%/zed"], programs: ["zed"], places: ["agents"] },
  { id: "warp", title: "Warp", signs: ["~/.warp"], programs: [], places: ["agents"] },
  { id: "qwen", title: "Qwen Code", also: ["qwen-code"], signs: ["~/.qwen"], programs: ["qwen"], places: ["agents"] },
  { id: "kimi", title: "Kimi Code", also: ["kimi-code"], signs: ["~/.kimi-code", "~/.kimi"], programs: ["kimi"], places: ["agents"] },
  { id: "grok", title: "Grok Build", also: ["grok-build"], signs: ["~/.grok"], programs: ["grok"], places: ["agents"] },
  { id: "junie", title: "Junie", signs: ["~/.junie"], programs: ["junie"], places: ["agents"] },
  { id: "droid", title: "Droid", also: ["factory"], signs: ["~/.factory"], programs: ["droid"], places: ["agents"] },
  { id: "crush", title: "Crush", signs: ["%/crush"], programs: ["crush"], places: ["agents"] },
  { id: "trae", title: "Trae", signs: ["~/.trae"], programs: ["trae"], places: ["trae"] },
  { id: "continue", title: "Continue", signs: ["~/.continue"], programs: ["cn"], places: ["continue"] },
];

// The computer as the installer sees it. Tests give their own.
export function computer({ home, env = process.env, platform = process.platform } = {}) {
  const base = home ?? homedir();
  return { home: base, env, platform, settings: env.XDG_CONFIG_HOME?.trim() || join(base, ".config") };
}

const real = (path, { home, settings, env }) => {
  // Claude Code moves its whole folder when this variable is set: https://code.claude.com/docs/en/settings
  if (path === "~/.claude" && env.CLAUDE_CONFIG_DIR?.trim()) return env.CLAUDE_CONFIG_DIR.trim();
  return join(path[0] === "%" ? settings : home, path.slice(2));
};

function onPath(name, { env, platform }) {
  const endings = platform === "win32" ? [".exe", ".cmd", ".bat", ".ps1"] : [""];
  return (env.PATH ?? env.Path ?? "").split(platform === process.platform ? delimiter : ":").filter(Boolean).some((folder) => endings.some((end) => existsSync(join(folder, name + end))));
}

export const findAssistants = (pc) => ASSISTANTS.filter((one) => one.signs.some((sign) => existsSync(real(sign, pc))) || one.programs.some((name) => onPath(name, pc)));

// "claude-code" -> the entry, or undefined
export const named = (word) => ASSISTANTS.find((one) => [one.id, ...(one.also ?? []), one.title.toLowerCase()].includes(word.trim().toLowerCase()));

// The places for these assistants, each once: [{ id, root, skills, commands, list, readers: ["Codex", "Cursor"] }]
export function placesFor(assistants, pc, project = null) {
  const found = new Map();
  for (const one of assistants) for (const id of one.places) {
    const place = PLACES[id], root = project ? join(project, place.project) : real(place.root, pc);
    // In a project Antigravity reads the common folder, so two places can be the same one.
    const same = [...found.values()].find((other) => other.root === root);
    if (same) { if (!same.readers.includes(one.title)) same.readers.push(one.title); continue; }
    found.set(id, { id, root, skills: place.skills, commands: place.commands, list: place.list, readers: [one.title] });
  }
  return [...found.values()];
}

export const allPlaces = (pc, project = null) => placesFor(ASSISTANTS, pc, project);
