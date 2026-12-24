import { existsSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import { delimiter, join } from "node:path";
import { createInterface } from "node:readline/promises";
import { spawnSync } from "node:child_process";
import { packageMetadata } from "./constants.js";
import { resolvePython } from "./mcp.js";
import { runBundledInstaller } from "./powershell.js";

const WORDS = {
  en: {
    found: (names) => `Found: ${names}`,
    none: "Neither Claude Code nor Codex was found, so the skills are prepared for both. Install one of them first or afterwards: https://claude.com/claude-code",
    plan: "MCKit will now:",
    skills: (names) => `add the Minecraft skills to ${names}`,
    python: "install Python (free)",
    packages: "get two drawing packages for its own use (about 25 MB)",
    java: "get Java 21 for the test server (about 200 MB)",
    nothing: "Everything is already here.",
    ask: "OK? [Y/n] ",
    sudo: (line) => `Python is missing, and installing it needs your computer password. The command is:\n  ${line}\nRun it now? [y/N] `,
    manual: (line) => `Python is missing. Install it like this, then run npx minecraftkit again:\n  ${line}`,
    noTerminal: "Nothing was changed. To go ahead without questions: npx minecraftkit --yes",
    stopped: "Nothing was changed.",
    working: { skills: "Adding the skills ...", python: "Installing Python ...", extras: "Getting what is missing ..." },
    failed: "The skills could not be installed:",
    partly: "The skills are ready. One download did not work; your assistant will try it again when it is needed.",
    done: (app) => `\nDone. Open ${app} (restart it if it is running) and paste this:`,
    sentence: "Use MCKit and make me a jungle temple spawn for my Minecraft server. Show me pictures first.",
    own: "Change the words to what you want. You only talk; the assistant does the rest."
  },
  vi: {
    found: (names) => `Đã thấy: ${names}`,
    none: "Chưa thấy Claude Code hay Codex, nên bộ kỹ năng được chuẩn bị cho cả hai. Hãy cài một trong hai: https://claude.com/claude-code",
    plan: "MCKit sẽ:",
    skills: (names) => `thêm bộ kỹ năng Minecraft vào ${names}`,
    python: "cài Python (miễn phí)",
    packages: "tải hai gói vẽ hình để dùng riêng (khoảng 25 MB)",
    java: "tải Java 21 cho máy chủ thử (khoảng 200 MB)",
    nothing: "Mọi thứ đã có sẵn.",
    ask: "Đồng ý? [Y/n] ",
    sudo: (line) => `Máy chưa có Python, và cài nó cần mật khẩu máy tính của bạn. Lệnh là:\n  ${line}\nChạy ngay? [y/N] `,
    manual: (line) => `Máy chưa có Python. Hãy cài bằng lệnh này rồi chạy lại npx minecraftkit:\n  ${line}`,
    noTerminal: "Chưa thay đổi gì. Để chạy luôn không cần hỏi: npx minecraftkit --yes",
    stopped: "Chưa thay đổi gì.",
    working: { skills: "Đang thêm bộ kỹ năng ...", python: "Đang cài Python ...", extras: "Đang tải phần còn thiếu ..." },
    failed: "Không cài được bộ kỹ năng:",
    partly: "Bộ kỹ năng đã sẵn sàng. Có một phần chưa tải được; trợ lý sẽ tự thử lại khi cần.",
    done: (app) => `\nXong. Mở ${app} (đang mở thì khởi động lại) rồi dán câu này:`,
    sentence: "Dùng MCKit làm cho mình khu spawn đền cổ trong rừng cho server Minecraft. Cho mình xem ảnh trước nhé.",
    own: "Đổi lại theo ý bạn. Bạn chỉ cần nói; trợ lý làm phần còn lại."
  }
};

export function setupLanguage(env = process.env, locale = Intl.DateTimeFormat().resolvedOptions().locale) {
  const text = String(env.LC_ALL || env.LC_MESSAGES || env.LANG || "");
  const chosen = /^(C|POSIX)(\.|$)|^$/i.test(text) ? String(locale) : text;
  return /^vi\b|^vi_/i.test(chosen) ? "vi" : "en";
}

function onPath(name, { env, platform }) {
  const endings = platform === "win32" ? [".exe", ".cmd", ".ps1"] : [""];
  return String(env.PATH || env.Path || "").split(delimiter).filter(Boolean).some((folder) => endings.some((end) => existsSync(join(folder, name + end))));
}

export function findAssistants({ home = homedir(), env = process.env, platform = process.platform } = {}) {
  const host = { env, platform };
  return {
    claude: existsSync(join(home, ".claude")) || onPath("claude", host),
    codex: existsSync(join(home, ".codex")) || onPath("codex", host)
  };
}

export function pythonInstall(platform = process.platform, has = () => false) {
  if (platform === "win32") return has("winget") ? { command: ["winget", "install", "--id", "Python.Python.3.12", "--scope", "user", "--silent", "--accept-package-agreements", "--accept-source-agreements"] } : { manual: "https://www.python.org/downloads/" };
  if (platform === "darwin") return has("brew") ? { command: ["brew", "install", "python"] } : { manual: "https://www.python.org/downloads/" };
  for (const [tool, line] of [["apt-get", "sudo apt-get install -y python3 python3-venv"], ["dnf", "sudo dnf install -y python3"], ["pacman", "sudo pacman -S --noconfirm python"], ["zypper", "sudo zypper install -y python3"], ["apk", "sudo apk add python3"]]) {
    if (has(tool)) return { command: line.split(" "), sudo: true };
  }
  return { manual: "https://www.python.org/downloads/" };
}

function kitRoots(home, target) {
  const claude = join(home, ".claude", "skills", "minecraftkit");
  const codex = join(home, ".agents", "skills", "minecraftkit");
  return target === "claude" ? [claude] : target === "codex" ? [codex] : [claude, codex];
}

function installedVersion(root) {
  try { return JSON.parse(readFileSync(join(root, "manifest.json"), "utf8")).version; } catch { return null; }
}

/** Missing counts as older. A newer kit stays: the installer always fetches the latest release, the package may come from a cache. */
export function isOlder(installed, wanted) {
  if (!installed) return true;
  const [have, need] = [installed, wanted].map((text) => String(text).split(".").map(Number));
  const at = need.findIndex((part, index) => part !== (have[index] ?? 0));
  return at >= 0 && (have[at] ?? 0) < need[at];
}

async function askTerminal(question) {
  const terminal = createInterface({ input: process.stdin, output: process.stdout });
  try { return await terminal.question(question); } finally { terminal.close(); }
}

/** One command from nothing to a working kit. Asks once, uses sudo only after a question of its own. */
export async function runSetup(options, {
  output = console.log,
  error = console.error,
  platform = process.platform,
  env = process.env,
  home = homedir(),
  spawn = spawnSync,
  runInstaller = runBundledInstaller,
  ask = askTerminal,
  interactive = Boolean(process.stdin.isTTY && process.stdout.isTTY),
  language = setupLanguage(env),
  version = packageMetadata().version
} = {}) {
  const say = WORDS[language];
  const found = findAssistants({ home, env, platform });
  const wanted = options.targetGiven ? options.target : found.claude !== found.codex ? (found.claude ? "claude" : "codex") : "both";
  // A kit that is current or newer stays as it is, also when the other assistant's copy is updated.
  const behind = ["claude", "codex"].filter((app) => (wanted === "both" || wanted === app) && kitRoots(home, app).some((root) => isOlder(installedVersion(root), version)));
  const wantSkills = Boolean(options.releaseVersion) || behind.length > 0;
  const target = options.releaseVersion || behind.length !== 1 ? wanted : behind[0];
  const names = target === "both" ? "Claude Code, Codex" : target === "claude" ? "Claude Code" : "Codex";
  const seen = [found.claude && "Claude Code", found.codex && "Codex"].filter(Boolean).join(", ");
  output(seen ? say.found(seen) : say.none);

  const quiet = (command, args) => spawn(command, args, { encoding: "utf8", stdio: "pipe", windowsHide: true, maxBuffer: 1 << 26 });
  const roots = kitRoots(home, wanted);
  let python = resolvePython({ platform, spawn });
  const report = () => {
    const root = roots.find((folder) => existsSync(join(folder, "scripts", "mckit.py")));
    if (!root || !python) return null;
    const run = quiet(python.executable, ["-B", join(root, "scripts", "mckit.py"), "prepare", "--report", "--json"]);
    try { return { root, state: JSON.parse(run.stdout) }; } catch { return null; }
  };
  // Before the first install there is no kit to ask, so the two usual gaps are looked up directly.
  const early = report()?.state ?? {
    packages_missing: python && quiet(python.executable, ["-c", "import numpy, PIL"]).status === 0 ? [] : ["numpy", "pillow"],
    java: /(?:version |javac )"?(2[1-9]|[3-9]\d)/.test(((r) => `${r.stdout || ""}${r.stderr || ""}`)(quiet("javac", ["-version"]))) ? 21 : null
  };
  const plan = [
    wantSkills && say.skills(names),
    !python && say.python,
    early.packages_missing.length && say.packages,
    !early.java && say.java
  ].filter(Boolean);
  if (!plan.length) output(say.nothing);
  else {
    output(`${say.plan}\n${plan.map((line) => `  - ${line}`).join("\n")}`);
    if (options.dryRun) return 0;
    if (!options.yes) {
      if (!interactive) { output(say.noTerminal); return 0; }
      if (/^\s*n/i.test(await ask(say.ask))) { output(say.stopped); return 0; }
    }
  }

  if (!python) {
    const way = pythonInstall(platform, (tool) => onPath(tool, { env, platform }));
    const line = way.manual ?? way.command.join(" ");
    const allowed = way.command && (!way.sudo || (interactive && !options.yes && /^\s*y/i.test(await ask(say.sudo(line)))));
    if (!allowed) { error(say.manual(line)); return 1; }
    output(say.working.python);
    spawn(way.command[0], way.command.slice(1), { stdio: "inherit" });
    python = resolvePython({ platform, spawn });
    if (!python) { error(say.manual(line)); return 1; }
  }

  if (wantSkills) {
    output(say.working.skills);
    let log = "";
    // The installer reports every file it moves. That is useful only when something goes wrong.
    const hushed = (command, args) => {
      const result = quiet(command, args);
      log += `${result.stdout || ""}${result.stderr || ""}`;
      return result;
    };
    // kitVersion lets the installer fetch this release by its address when GitHub rate-limits the release lookup.
    const result = runInstaller({ command: "install", target, dryRun: false, releaseVersion: options.releaseVersion, kitVersion: version }, { platform, spawn: hushed });
    if (result.code !== 0) {
      error(`${say.failed}\n${[log.trim().split("\n").slice(-6).join("\n"), result.error].filter(Boolean).join("\n")}`);
      return result.code || 1;
    }
  }

  const after = report();
  let complete = true;
  if (after && !after.state.ready_to_try) {
    output(say.working.extras);
    complete = spawn(python.executable, ["-B", join(after.root, "scripts", "mckit.py"), "prepare", "--java"], { stdio: ["ignore", "ignore", "pipe"], windowsHide: true }).status === 0;
  }
  if (!complete) output(say.partly);
  output(`${say.done(wanted === "codex" ? "Codex" : "Claude Code")}\n\n  ${say.sentence}\n\n${say.own}`);
  return 0;
}
