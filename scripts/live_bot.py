"""One real headless player that stays connected and takes one instruction at a time.

A Node.js child process holds the connection through mineflayer. It loads mineflayer and the check
functions from the kit's ``bot/`` folder, so patterns mean the same here as in ``bot/worker.mjs``.
Python and the child exchange one JSON object per line. The child leaves the server and exits when it
is told to, when Python closes its input (so also when Python dies), or after ``idle_seconds`` without
an instruction.

Nothing is assumed: values the server did not send are ``None``, and a step that cannot be checked
returns ``passed: None`` with the reason.
"""

from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

REPOSITORY = "https://github.com/SalyyS1/minecraftkit"
NODE_MAJOR = 22
HEAP_LIMIT_MB = 256
CONNECT_SECONDS = 40.0
STEP_SECONDS = 45.0


class LiveBotError(RuntimeError):
    """The bot could not start, join or answer. The message says what to do."""


# Actions the child can run. 'capture' and 'join' only report the current state.
ACTIONS = (
    "join", "auth", "command", "chat", "move", "wait", "click_slot", "close_gui", "accept_pack", "capture", "snapshot",
    "assert_chat", "assert_no_chat", "assert_inventory", "assert_scoreboard", "assert_title", "assert_entity_nearby",
    "assert_health_above", "assert_position_near", "assert_xp_level_above", "assert_item_lore", "assert_actionbar",
    "assert_gui", "assert_gui_title", "assert_bossbar", "assert_tps",
)

NODE_PROGRAM = r"""
import { createRequire } from "node:module";
import { createInterface } from "node:readline";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const lines = createInterface({ input: process.stdin })[Symbol.asyncIterator]();
const say = (value) => process.stdout.write(JSON.stringify(value) + "\n");
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const plan = JSON.parse((await lines.next()).value);
const kit = await import(pathToFileURL(join(plan.bot_dir, "worker.mjs")));
const secret = String(plan.password || "");
const clean = (text) => kit.redact(text, secret);

/** Plain text of a chat component in its JSON, NBT or class form. */
function text(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") {
    if (/^\s*[{["]/.test(value)) { try { return text(JSON.parse(value)); } catch { /* ordinary text */ } }
    return value;
  }
  if (typeof value === "number") return String(value);
  if (Array.isArray(value)) return value.map(text).join("");
  if (typeof value.toString === "function" && value.toString !== Object.prototype.toString) return value.toString();
  if ("type" in value && "value" in value) return text(value.value);
  return text(value.text ?? value.translate ?? value[""]) + text(value.extra);
}

const mineflayer = createRequire(join(plan.bot_dir, "worker.mjs"))("mineflayer");
const known = mineflayer.testedVersions || [];
if (plan.version && known.length && !known.includes(plan.version)) {
  say({ fatal: `The installed mineflayer does not know Minecraft ${plan.version}; newest known: ${known.at(-1)}. Update the packages in the bot folder or pass a version the server accepts.` });
  process.exit(3);
}

const seen = { chat: [], title: "", actionbar: "", bars: {}, pack: "NONE", auth: "UNKNOWN", ages: [], scores: {}, left: "" };
let moving = false;
const began = Date.now();
const bot = mineflayer.createBot({ host: plan.host, port: plan.port, username: plan.username, version: plan.version || false, auth: "offline", hideErrors: true });
for (const name of ["add_resource_pack", "resource_pack_send"]) {
  bot._client.on(name, (packet) => {
    const uuid = packet?.uuid ?? "00000000-0000-0000-0000-000000000000";
    try {
      bot._client.write("resource_pack_receive", { uuid, result: 3 });
      bot._client.write("resource_pack_receive", { uuid, result: 0 });
      seen.pack = "ACKNOWLEDGED";
    } catch { seen.pack = "OFFERED"; }
  });
}
// Same filter as bot/worker.mjs: a bot that stands still sends no movement packets.
const write = bot._client.write.bind(bot._client);
bot._client.write = (name, params) => (!moving && ["position", "position_look", "look", "flying"].includes(name) ? undefined : write(name, params));
bot.on("messagestr", (message) => {
  const line = clean(message);
  seen.chat.push(line);
  if (seen.chat.length > 200) seen.chat.shift();
  if (kit.AUTH_OK_RE.test(line)) seen.auth = "AUTHENTICATED";
});
bot.on("title", (value) => { seen.title = clean(text(value)); });
bot.on("actionBar", (value) => { seen.actionbar = clean(text(value)); });
// mineflayer misses these on current versions: text sent with /title ... actionbar, and sidebar lines.
bot._client.on("action_bar", (packet) => { seen.actionbar = clean(text(packet.text)); });
bot._client.on("scoreboard_score", (packet) => {
  const lines = (seen.scores[packet.scoreName] ??= {});
  if (packet.action === 1) delete lines[packet.itemName];
  else lines[packet.itemName] = { value: Number(packet.value), shown: packet.display_name };
});
bot._client.on("reset_score", (packet) => {
  for (const [name, lines] of Object.entries(seen.scores)) if (!packet.objective_name || packet.objective_name === name) delete lines[packet.entity_name];
});
bot._client.on("scoreboard_objective", (packet) => { if (packet.action === 1) delete seen.scores[packet.name]; });
const bar = (b) => { if (b?.entityUUID) seen.bars[String(b.entityUUID)] = { title: clean(text(b.title)), health: Number(b.health ?? 0) }; };
bot.on("bossBarCreated", bar);
bot.on("bossBarUpdated", bar);
bot.on("bossBarDeleted", (b) => { delete seen.bars[String(b?.entityUUID)]; });
bot.on("time", () => {
  seen.ages.push([Date.now(), Number(bot.time.age)]);
  while (Date.now() - seen.ages[0][0] > 15000) seen.ages.shift(); // the last 15 s, so that old lag does not linger
});
bot.on("kicked", (reason) => { seen.left ||= `The server kicked the bot: ${clean(text(reason))}`; });
bot.on("error", (error) => { seen.left ||= clean(error?.message || String(error)); });
bot.on("end", (reason) => { seen.left ||= `The connection ended: ${clean(String(reason))}`; });

/** Server ticks per second, from the world age the server sends once per second. Null until 5 s are covered. */
function measuredTps() {
  const list = seen.ages;
  if (list.length < 2) return null;
  const [first, last] = [list[0], list.at(-1)];
  const seconds = (last[0] - first[0]) / 1000;
  const ticks = last[1] - first[1];
  return seconds >= 5 && ticks > 0 ? { tps: Number(Math.min(20, ticks / seconds).toFixed(2)), seconds: Number(seconds.toFixed(1)) } : null;
}

function windowState() {
  const win = bot.currentWindow;
  if (!win) return null;
  const shown = kit.serializeWindow(win);
  const own = win.inventoryStart ?? Infinity; // slots from here on are the player's own inventory
  return { title: clean(text(win.title)), type: String(shown.type), slots: shown.slots.filter((s) => s.slot < own).map((s) => ({ ...s, name: text(s.name), lore: s.lore.map(text) })) };
}

/** Sidebar lines as a player reads them: highest score first, with the team prefix and suffix. */
function sidebarLines(name) {
  return Object.entries(seen.scores[name] || {}).sort(([, a], [, b]) => b.value - a.value).slice(0, 15).map(([entry, line]) => {
    const team = bot.teamMap?.[entry];
    const label = text(line.shown) || `${text(team?.prefix)}${entry}${text(team?.suffix)}`;
    return clean(`${label.replace(/\u00a7./g, "")} ${line.value}`.trim());
  });
}

function state() {
  const p = bot.entity?.position;
  const side = bot.scoreboard?.sidebar;
  const tps = measuredTps();
  const near = Object.values(bot.entities || {}).filter((e) => e?.position && e.id !== bot.entity?.id);
  return {
    username: bot.username ?? plan.username,
    server: `${plan.host}:${plan.port}`,
    version: bot.version ?? null,
    tier: "tier1-protocol",
    status: seen.left ? "DISCONNECTED" : "CONNECTED",
    auth_state: seen.auth,
    position: p ? { x: Number(p.x.toFixed(2)), y: Number(p.y.toFixed(2)), z: Number(p.z.toFixed(2)) } : null,
    health: bot.health ?? null,
    food: bot.food ?? null,
    xp_level: bot.experience?.level ?? null,
    tps: tps?.tps ?? null,
    tps_window_seconds: tps?.seconds ?? null,
    ram_mb: Number((process.memoryUsage().rss / 1048576).toFixed(1)),
    chat: seen.chat.slice(-40),
    title: seen.title,
    actionbar: seen.actionbar,
    bossbars: Object.values(seen.bars),
    scoreboard: side ? { title: text(side.title), lines: sidebarLines(side.name) } : { title: "", lines: [] },
    open_gui: windowState(),
    inventory: (bot.inventory?.items?.() || []).map((i) => ({ slot: i.slot, item: i.name, name: text(i.customName) || i.displayName, count: i.count })),
    entities: near.slice(0, 30).map((e) => ({ name: e.username || e.name || String(e.type), x: Number(e.position.x.toFixed(1)), y: Number(e.position.y.toFixed(1)), z: Number(e.position.z.toFixed(1)) })),
    resource_pack_status: seen.pack,
  };
}

const until = async (ms, test) => {
  const end = Date.now() + ms;
  while (Date.now() < end && !seen.left) { if (test()) return true; await sleep(50); }
  return Boolean(test());
};
const result = (passed, detail) => ({ passed, detail });
const CONTROLS = ["forward", "back", "left", "right", "jump", "sprint"];

async function walk(step) {
  const from = bot.entity.position.clone();
  moving = true;
  try {
    if (step.x !== undefined && step.z !== undefined) {
      const away = () => Math.hypot(bot.entity.position.x - step.x, bot.entity.position.z - step.z);
      const end = Date.now() + Math.min(20000, 2000 + away() * 400);
      while (away() > 0.8 && Date.now() < end && !seen.left) {
        const p = bot.entity.position;
        await bot.look(Math.atan2(p.x - step.x, p.z - step.z), 0, true);
        bot.setControlState("forward", true);
        bot.setControlState("jump", Boolean(bot.entity.isCollidedHorizontally));
        await sleep(50);
      }
      bot.clearControlStates();
      await sleep(150);
      return result(away() <= 1.5, away() <= 1.5 ? `Walked to ${step.x}, ${step.z}` : `Stopped ${away().toFixed(1)} blocks from ${step.x}, ${step.z}`);
    }
    const control = CONTROLS.includes(step.direction) ? step.direction : "forward";
    bot.setControlState(control, true);
    await sleep(Math.min(5000, Math.max(100, Number(step.ms || 600))));
    bot.clearControlStates();
    await sleep(150);
    const walked = bot.entity.position.distanceTo(from);
    return result(control === "jump" || walked > 0.1, `Pressed ${control}, moved ${walked.toFixed(1)} blocks`);
  } finally { bot.clearControlStates(); moving = false; }
}

async function authenticate() {
  const recent = () => `${seen.chat.slice(-10).join("\n")}\n${seen.title}\n${seen.actionbar}`;
  await until(2500, () => kit.classifyAuthPrompt(recent()) !== "none");
  const kind = kit.classifyAuthPrompt(recent());
  if (kind === "authenticated") return result(true, "The server says the player is logged in");
  if (kind === "none") { seen.auth = "NOT_REQUESTED"; return result(true, "The server did not ask for a login"); }
  if (!secret) return result(false, `The server asks for /${kind}, but no password was given`);
  bot.chat(kind === "register" ? `/register ${secret} ${secret}` : `/login ${secret}`);
  await until(5000, () => seen.auth === "AUTHENTICATED");
  return seen.auth === "AUTHENTICATED" ? result(true, `Sent /${kind}; the server confirmed it`) : result(null, `Sent /${kind}; no confirmation message was recognised`);
}

async function perform(step) {
  const action = String(step.action || "").toLowerCase();
  if (seen.left) return result(false, seen.left);
  if (action === "join") return result(true, `Joined ${plan.host}:${plan.port} as ${bot.username} (Minecraft ${bot.version})`);
  if (action === "capture" || action === "snapshot") return result(true, "Read the current state");
  if (action === "auth") return authenticate();
  if (action === "move") return walk(step);
  if (action === "wait") { const ms = Math.min(15000, Math.max(50, Number(step.ms || 1000))); await sleep(ms); return result(!seen.left, seen.left || `Waited ${ms} ms`); }
  if (action === "command" || action === "chat") {
    const message = String(step.message || step.command || "").trim();
    if (!message) return result(false, "No message given");
    const lines = seen.chat.length;
    bot.chat(message);
    await sleep(Math.min(15000, Number(step.wait_ms || 750)));
    const reply = seen.chat.slice(lines);
    return result(!seen.left, seen.left || `Sent ${clean(message)}${reply.length ? `; then in chat: ${reply.slice(0, 3).join(" | ").slice(0, 200)}` : ""}`);
  }
  if (action === "click_slot") {
    if (!bot.currentWindow) return result(false, "No window is open");
    const slot = Number(step.slot ?? 0);
    await bot.clickWindow(slot, Number(step.mouse_button || 0), 0);
    await sleep(500);
    return result(!seen.left, seen.left || `Clicked slot ${slot}`);
  }
  if (action === "close_gui") {
    if (!bot.currentWindow) return result(false, "No window is open");
    bot.closeWindow(bot.currentWindow);
    return result(true, "Closed the window");
  }
  if (action === "accept_pack") {
    await until(3000, () => seen.pack !== "NONE");
    return seen.pack === "ACKNOWLEDGED" ? result(true, "Accepted the server's pack (this bot does not draw it)") : result(false, "The server offered no resource pack");
  }
  if (action === "assert_tps") {
    const least = Number(step.min_tps ?? 18);
    await until(9000, () => measuredTps());
    const now = measuredTps();
    return now ? result(now.tps >= least, `${now.tps} TPS measured over ${now.seconds} s, needed ${least}`) : result(null, "The server sent too few time updates to measure TPS");
  }
  if (action === "assert_gui" || action === "assert_gui_title") {
    const pattern = String(step.title_pattern || step.pattern || "");
    const least = Number(step.min_populated_slots || 0);
    await until(1500, () => windowState());
    const win = windowState();
    if (!win) return result(false, "No window is open");
    if (pattern && !new RegExp(pattern, "i").test(win.title)) return result(false, `Window "${win.title}" does not match /${pattern}/`);
    return result(win.slots.length >= least, `Window "${win.title}" with ${win.slots.length} filled slots`);
  }
  if (!plan.actions.includes(action)) return result(false, `Unknown action '${action}'`);
  if (!step.pattern && !step.item && !/health|position|xp_level/.test(action)) return result(false, `'${action}' needs a pattern`);
  return kit.evaluateStageAssertion(action, step, state());
}

const spawned = new Promise((resolve) => bot.once("spawn", () => resolve(true)));
await Promise.race([spawned, until(plan.connect_seconds * 1000 - 5000, () => false)]);
if (!bot.entity?.position || seen.left) {
  say({ fatal: seen.left || "The bot did not appear in the world in time." });
  process.exit(4);
}
await sleep(600);
say({ ready: true, join_ms: Date.now() - began, state: state() });

let idle;
const leave = async () => { try { bot.quit("Test finished"); } catch { /* already gone */ } await sleep(200); process.exit(0); };
const rest = () => { clearTimeout(idle); idle = setTimeout(leave, plan.idle_seconds * 1000); };
rest();
for (;;) {
  const { value, done } = await lines.next();
  if (done) break;
  const step = JSON.parse(value);
  if (step.action === "quit") break;
  rest();
  const started = Date.now();
  let outcome;
  try { outcome = await perform(step); } catch (error) { outcome = result(false, clean(error?.message || String(error))); }
  say({ passed: outcome.passed, detail: clean(outcome.detail), elapsed_ms: Date.now() - started, state: state() });
}
await leave();
"""


def find_bot_folder(kit_root: Path) -> Path:
    """Return the folder with the bot programs and installed packages, or say how to get it."""
    override = os.environ.get("MCKIT_BOT_DIR", "").strip()
    folder = Path(override).expanduser().resolve() if override else kit_root / "bot"
    if not (folder / "worker.mjs").is_file():
        raise LiveBotError(
            f"The bot programs are not part of this installation ({folder} is missing). Clone {REPOSITORY}, run "
            "'npm install --omit=optional' in its bot folder and set MCKIT_BOT_DIR to that folder.")
    return folder


def check_requirements(kit_root: Path) -> tuple[str, Path]:
    """Return (node program, bot folder), or raise LiveBotError naming the first thing that is missing."""
    node = shutil.which("node")
    if node is None:
        raise LiveBotError(f"Node.js was not found on PATH. Install Node.js {NODE_MAJOR} or newer.")
    version = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=20, check=False).stdout.strip()
    major = version.lstrip("v").split(".")[0]
    if not major.isdigit() or int(major) < NODE_MAJOR:
        raise LiveBotError(f"Node.js {version or 'of unknown version'} is too old. Install Node.js {NODE_MAJOR} or newer.")
    folder = find_bot_folder(kit_root)
    if not (folder / "node_modules" / "mineflayer").is_dir():
        raise LiveBotError(f"The bot packages are not installed. Run: npm install --omit=optional --prefix \"{folder}\"")
    return node, folder


class LiveBot:
    """A connected player. Always call ``close`` (or use ``with``)."""

    def __init__(self, *, kit_root: Path, host: str, port: int, username: str, version: str = "", password: str = "",
                 idle_seconds: float = 300.0, connect_seconds: float = CONNECT_SECONDS) -> None:
        node, folder = check_requirements(kit_root)
        self._errors: list[str] = []
        self._answers: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self._process = subprocess.Popen(
            [node, "--no-deprecation", f"--max-old-space-size={HEAP_LIMIT_MB}", "--input-type=module", "-e", NODE_PROGRAM],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
            errors="replace", cwd=folder)
        self._threads = [threading.Thread(target=target, daemon=True) for target in (self._read, self._read_errors)]
        for thread in self._threads:
            thread.start()
        try:
            self._send({
                "bot_dir": str(folder), "host": host, "port": int(port), "username": username, "version": version,
                "password": password, "idle_seconds": idle_seconds, "connect_seconds": connect_seconds,
                "actions": list(ACTIONS),
            })
            hello = self._receive(connect_seconds)
        except BaseException:
            self.close()
            raise
        self.join_ms = int(hello["join_ms"])
        self.state: dict[str, Any] = hello["state"]

    def __enter__(self) -> LiveBot:
        return self

    def __exit__(self, *_details: object) -> None:
        self.close()

    def _read(self) -> None:
        assert self._process.stdout is not None
        for line in self._process.stdout:
            try:
                answer = json.loads(line)
            except ValueError:
                continue  # a library printed something
            if isinstance(answer, dict):
                self._answers.put(answer)
        self._answers.put(None)

    def _read_errors(self) -> None:
        assert self._process.stderr is not None
        for line in self._process.stderr:
            self._errors = [*self._errors[-20:], line.rstrip()]

    def _send(self, message: dict[str, Any]) -> None:
        assert self._process.stdin is not None
        try:
            self._process.stdin.write(json.dumps(message) + "\n")
            self._process.stdin.flush()
        except (OSError, ValueError):
            raise LiveBotError(self._why_gone()) from None

    def _why_gone(self) -> str:
        reason = next((line for line in reversed(self._errors) if "Error" in line), "")
        return f"The bot process has ended. {reason}".strip()

    def _receive(self, seconds: float) -> dict[str, Any]:
        try:
            answer = self._answers.get(timeout=seconds)
        except queue.Empty:
            raise LiveBotError(f"The bot did not answer within {seconds:.0f} seconds.") from None
        if answer is None:
            raise LiveBotError(self._why_gone())
        if "fatal" in answer:
            raise LiveBotError(str(answer["fatal"]))
        return answer

    @property
    def alive(self) -> bool:
        return self._process.poll() is None

    def step(self, action: str, **values: Any) -> dict[str, Any]:
        """Run one action; return {passed: True, False or None, detail, elapsed_ms, state}."""
        self._send({**values, "action": action})
        answer = self._receive(STEP_SECONDS)
        self.state = answer["state"]
        return answer

    def close(self) -> None:
        """Leave the server and end the child process; kill it when it does not react."""
        process = self._process
        try:
            if process.stdin is not None:
                process.stdin.close()  # end of input makes the child leave
        except OSError:
            pass
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        for thread in self._threads:
            thread.join(timeout=2)
        for stream in (process.stdout, process.stderr):
            if stream is not None:
                stream.close()


def run_steps(bot: LiveBot, steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Run steps in order and return one row per step with status PASS, FAIL or NOT_RUN."""
    rows: list[dict[str, Any]] = []
    for number, step in enumerate(steps, start=1):
        action = str(step.get("action", "")).strip().lower()
        row: dict[str, Any] = {"index": number, "name": str(step.get("name") or action or f"Step {number}"), "action": action}
        began = time.monotonic()
        try:
            answer = bot.step(action, **{key: value for key, value in step.items() if key not in ("action", "name")})
        except LiveBotError as error:
            rows.append({**row, "status": "FAIL", "passed": False, "detail": str(error),
                         "elapsed_ms": round((time.monotonic() - began) * 1000)})
            rows += [{"index": later, "name": str(other.get("name") or other.get("action") or f"Step {later}"),
                      "action": str(other.get("action", "")), "status": "NOT_RUN", "passed": None,
                      "detail": "The bot was no longer connected.", "elapsed_ms": None}
                     for later, other in enumerate(steps[number:], start=number + 1)]
            break
        status = {True: "PASS", False: "FAIL"}.get(answer["passed"], "NOT_RUN")
        rows.append({**row, "status": status, "passed": answer["passed"], "detail": answer["detail"],
                     "elapsed_ms": answer["elapsed_ms"]})
    return rows


def verdict_of(rows: list[dict[str, Any]]) -> str:
    """PASS needs every step to have run and passed; steps that could not run make it INCOMPLETE."""
    statuses = [row["status"] for row in rows]
    if "FAIL" in statuses:
        return "FAIL"
    if not statuses or set(statuses) == {"NOT_RUN"}:
        return "NOT_RUN"
    return "INCOMPLETE" if "NOT_RUN" in statuses else "PASS"
