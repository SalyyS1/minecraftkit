#!/usr/bin/env node
/**
 * Runs a JSON scenario with many headless players in one process and writes a JSON and an HTML report.
 *
 *   node scenario-runner.mjs parade.json --check                 validate and draw the formations, no connection
 *   node scenario-runner.mjs parade.json --port 25565            run it
 *
 * Options: --host --port --version --bots N --var key=value --report out.json --html out.html --allow-remote --quiet
 * Console steps need RCON: MC_RCON_PORT and MC_RCON_PASSWORD (environment only, so the password stays out of `ps`).
 * Exit code: 0 all steps passed, 1 a step failed, 2 the run could not start (bad file, missing package, no server).
 */
import { readFileSync, realpathSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import net from "node:net";
import { argv as processArgv, env as environment } from "node:process";
import { fileURLToPath } from "node:url";
import { faceYaw, fill, isLoopback, normalise, pick } from "./scenario-format.mjs";
import { assignTargets, detour, drawPoints, minSpacing, shapePoints } from "./shapes.mjs";
import { openRcon } from "./rcon.mjs";
import { renderReport } from "./scenario-report.mjs";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const round = (v, d = 2) => Number(Number(v).toFixed(d));

/** A problem the reader can fix; printed without a stack trace. */
export class SetupError extends Error {}

export function parseArgs(argv) {
  const out = { file: null, server: {}, vars: {}, check: false, quiet: false, allowRemote: false };
  const value = (i, flag) => {
    if (argv[i + 1] === undefined || argv[i + 1].startsWith("--")) throw new SetupError(`${flag} needs a value.`);
    return argv[i + 1];
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--check") out.check = true;
    else if (a === "--quiet") out.quiet = true;
    else if (a === "--allow-remote") out.allowRemote = true;
    else if (["--host", "--port", "--version"].includes(a)) out.server[a.slice(2)] = value(i++, a);
    else if (a === "--bots") out.bots = Number(value(i++, a));
    else if (a === "--report") out.report = value(i++, a);
    else if (a === "--html") out.html = value(i++, a);
    else if (a === "--var") {
      const [key, ...rest] = value(i++, a).split("=");
      out.vars[key] = rest.join("=");
    } else if (a.startsWith("--")) throw new SetupError(`Unknown option ${a}. Run with --help.`);
    else if (out.file) throw new SetupError(`Only one scenario file at a time (got ${out.file} and ${a}).`);
    else out.file = a;
  }
  return out;
}

function loadMineflayer(version) {
  const major = Number(process.versions.node.split(".")[0]);
  if (major < 22) throw new SetupError(`Node ${process.versions.node} is too old: mineflayer 4.39 needs Node 22 or newer.`);
  const require = createRequire(import.meta.url);
  let mineflayer;
  try { mineflayer = require("mineflayer"); } catch (e) {
    throw new SetupError(e.code === "MODULE_NOT_FOUND"
      ? `mineflayer is not installed. Run: npm install --omit=optional --prefix "${fileURLToPath(new URL(".", import.meta.url))}"`
      : `mineflayer could not be loaded: ${e.message}`);
  }
  const known = mineflayer.testedVersions || [];
  if (version && known.length && !known.includes(version)) {
    throw new SetupError(`The installed mineflayer does not know Minecraft ${version} (newest: ${known.at(-1)}). Update it with npm, or set server.version to one of: ${known.slice(-6).join(", ")}.`);
  }
  return mineflayer;
}

async function checkPort(host, port) {
  await new Promise((resolve, reject) => {
    const socket = net.connect({ host, port });
    socket.setTimeout(5000);
    socket.once("connect", () => { socket.destroy(); resolve(); });
    const fail = (why) => { socket.destroy(); reject(new SetupError(`No server at ${host}:${port} (${why}). Start it, wait for "Done", and check --port.`)); };
    socket.once("error", (e) => fail(e.code || e.message));
    socket.once("timeout", () => fail("no answer in 5 s"));
  });
}

/** Turn a kick reason (text, JSON text component or NBT) into one line. */
export function kickText(reason) {
  const words = [];
  const walk = (v) => {
    if (typeof v === "string") words.push(v);
    else if (Array.isArray(v)) v.forEach(walk);
    else if (v && typeof v === "object") {
      if ("type" in v && "value" in v) walk(v.value);
      else for (const key of ["translate", "text", "extra", "with", "value"]) if (key in v) walk(v[key]);
    }
  };
  let value = reason;
  if (typeof reason === "string") try { value = JSON.parse(reason); } catch { /* plain text */ }
  walk(value);
  return words.join(" ").trim() || JSON.stringify(reason);
}

/** What to do about the kicks people really hit when many bots join at once. */
export function kickHint(text) {
  if (/throttled/i.test(text)) return "Set settings.connection-throttle to -1 in bukkit.yml on the test server (loopback is exempt).";
  if (/unverified|not authenticated|failed to verify|invalid session/i.test(text)) return "The server is in online mode; bots need a test server with online-mode=false.";
  if (/outdated|incompatible|unsupported/i.test(text)) return "Client and server versions differ; set server.version in the scenario.";
  if (/server is full|server_full/i.test(text)) return "Raise max-players in server.properties.";
  if (/white-?list/i.test(text)) return "The whitelist is on; add the bots or turn it off.";
  if (/spam/i.test(text)) return "Chat is too fast; raise gap_ms.";
  return "";
}

class Player {
  constructor(name, index, run) {
    Object.assign(this, { name, index, run, bot: null, chat: [], errors: [], joins: 0, joinMs: null, walked: 0, said: 0, online: false, leaving: false });
  }

  async join() {
    const { server, join } = this.run.scenario;
    const started = Date.now();
    const bot = this.run.mineflayer.createBot({
      host: server.host, port: server.port, version: server.version, username: this.name, auth: "offline",
      hideErrors: true, viewDistance: join.view_distance, checkTimeoutInterval: 60000,
    });
    this.bot = bot;
    let last = null;
    bot.on("messagestr", (text) => this.chat.push(text));
    bot.on("move", () => {
      const p = bot.entity?.position;
      if (!p) return;
      const step = last ? Math.hypot(p.x - last.x, p.z - last.z) : 0;
      if (step < 2) this.walked += step; // larger jumps are teleports
      last = p.clone();
    });
    bot.on("resourcePack", () => bot.acceptResourcePack());
    bot.on("end", (reason) => {
      if (this.bot !== bot) return;
      if (this.online && !this.leaving) this.errors.push(`Disconnected: ${reason}`);
      this.online = false;
    });
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error(`${this.name} did not spawn within ${join.timeout_ms} ms`)), join.timeout_ms);
      const stop = (error) => { clearTimeout(timer); reject(error); };
      bot.once("spawn", () => { clearTimeout(timer); resolve(); });
      bot.on("kicked", (reason) => {
        const text = kickText(reason);
        this.errors.push(`Kicked: ${text}`);
        stop(new Error(`${this.name} was kicked: ${text}. ${kickHint(text)}`.trim()));
      });
      bot.on("error", (e) => { this.errors.push(e.message); stop(new Error(`${this.name}: ${e.message}`)); });
      bot.once("end", (reason) => stop(new Error(`${this.name}: connection closed before spawn (${reason})`)));
    });
    // At a wall mineflayer stops exactly on the block border. Paper counts that as inside the block, moves the bot
    // back and clears "on ground", so it could never jump up a step. A hair more width keeps it out.
    bot.physics.playerHalfWidth = 0.3001;
    this.online = true;
    this.joins += 1;
    this.joinMs ??= Date.now() - started;
  }

  async leave() {
    if (!this.bot || !this.online) return;
    this.leaving = true;
    const gone = new Promise((resolve) => this.bot.once("end", resolve));
    this.bot.quit();
    await Promise.race([gone, sleep(3000)]);
    this.leaving = false;
    this.online = false;
  }

  need() { if (!this.online) throw new Error(`${this.name} is offline (${this.errors.at(-1) || "left"})`); }

  say(text) { this.need(); this.bot.chat(text); this.said += 1; }

  /** Yaw and pitch in degrees, as shown by F3. */
  async face(yaw, pitch = 0) {
    this.need();
    await this.bot.look(Math.PI - (yaw * Math.PI) / 180, (-pitch * Math.PI) / 180, true);
  }

  /** Steer in a straight line and jump over one-block steps. Good for plazas and roads; it is not a path finder. */
  async walkTo([x, z], { tolerance = 0.3, timeout = 30000, sprint = false } = {}) {
    this.need();
    const { bot } = this;
    const flat = () => Math.hypot(x - bot.entity.position.x, z - bot.entity.position.z);
    const deadline = Date.now() + timeout;
    let best = flat();
    let bestAt = Date.now();
    try {
      while (flat() > tolerance) {
        this.need();
        const p = bot.entity.position;
        const left = flat();
        if (Date.now() > deadline) throw new Error(`${this.name} stopped ${round(left, 1)} blocks short of (${round(x)}, ${round(z)}) after ${timeout} ms`);
        if (left < best - 0.2) { best = left; bestAt = Date.now(); }
        const stuckMs = Date.now() - bestAt;
        const stuck = stuckMs > 1500;
        await bot.look(Math.atan2(-(x - p.x), -(z - p.z)), 0, true);
        bot.setControlState("forward", true);
        bot.setControlState("sprint", sprint && left > 5);
        bot.setControlState("sneak", left < 1 && !stuck); // slow last steps: no overshoot, also on ice
        bot.setControlState("jump", left > 0.6 && (bot.entity.isCollidedHorizontally || stuck));
        bot.setControlState(this.index % 2 ? "left" : "right", stuck);
        if (stuckMs > 3000) { best = left; bestAt = Date.now(); } // side step for 1.5 s, then straight again
        await bot.waitForTicks(1);
      }
    } finally { bot.clearControlStates(); }
  }
}

export class Run {
  constructor(scenario, { log = () => {}, rcon = null, mineflayer = null } = {}) {
    Object.assign(this, { scenario, log, rcon, mineflayer, started: Date.now(), steps: [], formations: [], rss: 0 });
    this.players = scenario.names.map((name, i) => new Player(name, i, this));
  }

  /** Values for {placeholders}. */
  values(player) {
    const p = player?.bot?.entity?.position;
    return {
      ...this.scenario.vars, count: this.players.length,
      ...(player && { name: player.name, i: player.index + 1 }),
      ...(p && { x: round(p.x), y: round(p.y), z: round(p.z) }),
    };
  }

  /** Run fn for each player; collect the failures instead of stopping at the first one. */
  async each(players, fn) {
    const results = await Promise.allSettled(players.map(fn));
    const bad = results.filter((r) => r.status === "rejected").map((r) => r.reason.message);
    if (bad.length) throw new Error(`${bad.length} of ${players.length} bots failed. ${bad.slice(0, 4).join("; ")}${bad.length > 4 ? "; ..." : ""}`);
  }

  async joinAll(players) {
    const { stagger_ms: gap } = this.scenario.join;
    await this.each(players, async (p, k) => { await sleep(k * gap); await p.join(); });
    return `${players.length} bots online, slowest first join ${Math.max(...players.map((p) => p.joinMs))} ms`;
  }

  /** Where a player stands as seen by another client: the server's view, not the bot's own belief. */
  seen(player) {
    const other = this.players.find((p) => p !== player && p.online && p.bot.players[player.name]?.entity);
    return (other ? other.bot.players[player.name].entity : player.bot.entity).position;
  }

  async goTo(step, players, targets) {
    const starts = players.map((p) => { p.need(); return [p.bot.entity.position.x, p.bot.entity.position.z]; });
    const via = step.via || [];
    const order = step.do === "goto_each" ? targets.map((_, i) => i) : assignTargets(starts, targets);
    const tolerance = step.tolerance ?? 0.3;
    const options = { timeout: step.timeout_ms ?? 25000, sprint: Boolean(step.sprint) };
    await this.each(players, async (p, k) => {
      await sleep(k * (step.stagger_ms ?? 0));
      for (const [x, z] of via) await p.walkTo([x + ((k % 3) - 1) * 0.8, z], { ...options, tolerance: 0.8 });
      const target = targets[order[k]];
      if (step.around) {
        p.need();
        const { x, z } = p.bot.entity.position;
        for (const point of detour([x, z], target, step.around)) await p.walkTo(point, { ...options, tolerance: 0.8 });
      }
      await p.walkTo(target, { ...options, tolerance });
      const yaw = faceYaw(step.face, target, step.center || step.to || [0, 0]);
      if (yaw !== null) await p.face(yaw);
    });
    await sleep(400);
    const limit = tolerance + 0.4;
    const placed = players.map((p, k) => {
      const at = this.seen(p);
      const [x, z] = targets[order[k]];
      return { name: p.name, target: [round(x), round(z)], at: [round(at.x), round(at.z)], off: round(Math.hypot(at.x - x, at.z - z)) };
    });
    if (step.do === "form") this.formations.push({ step: step.name, shape: step.shape, digit: step.digit, placed });
    const late = placed.filter((p) => p.off > limit);
    if (late.length) throw new Error(`${late.map((p) => `${p.name} is ${p.off} blocks off`).join("; ")} (limit ${round(limit)})`);
    return `${players.length} bots in place, largest error ${Math.max(...placed.map((p) => p.off))} blocks`;
  }

  async perform(step) {
    const who = pick(step.who, this.scenario.names).map((i) => this.players[i]);
    switch (step.do) {
      case "join": return this.joinAll(who);
      case "walk": {
        const spread = step.spread ?? 1.2;
        const side = Math.ceil(Math.sqrt(who.length));
        const offset = (n) => (n - (side - 1) / 2) * spread;
        return this.goTo({ tolerance: 0.8, ...step }, who, who.map((_, k) => [step.to[0] + offset(k % side), step.to[1] + offset(Math.floor(k / side))]));
      }
      case "form":
        return this.goTo(step, who, shapePoints({ ...step, count: who.length }).map(([x, z]) => [step.center[0] + x, step.center[1] + z]));
      case "goto_each":
        if (step.points.length < who.length) throw new Error(`goto_each has ${step.points.length} points for ${who.length} bots`);
        return this.goTo(step, who, step.points.slice(0, who.length));
      case "chat": {
        const lines = [].concat(step.say);
        for (const [k, p] of who.entries()) { p.say(fill(lines[k % lines.length], this.values(p))); await sleep(step.gap_ms ?? 700); }
        return `${who.length} lines said`;
      }
      case "command":
        for (const p of who) { p.say(`/${fill(step.run, this.values(p)).replace(/^\//, "")}`); await sleep(step.gap_ms ?? 150); }
        return `${who.length} bots ran the command`;
      case "emote":
        await this.each(who, (p, k) => this.emote(p, k, step));
        return `${who.length} bots: ${step.kind}`;
      case "look":
        await this.each(who, async (p) => {
          p.need();
          const e = p.bot.entity.position;
          const [x, y, z] = step.at;
          await p.face(faceYaw([x, z], [e.x, e.z]), (-Math.atan2(y - e.y - 1.62, Math.hypot(x - e.x, z - e.z)) * 180) / Math.PI);
        });
        return `${who.length} bots looked`;
      case "wait": await sleep(step.ms); return `${step.ms} ms`;
      case "console": return this.console(step, who);
      case "open":
        await this.each(who, (p) => this.open(p, step));
        return `${who.length} bots opened ${step.block.join(" ")}${step.take ? ` and took ${step.take}` : ""}`;
      case "rejoin":
        for (let n = 0; n < (step.cycles ?? 1); n++) {
          await this.each(who, (p) => p.leave());
          await sleep(step.pause_ms ?? 500);
          await this.joinAll(who);
          await sleep(step.stay_ms ?? 500);
        }
        return `${who.length} bots rejoined ${step.cycles ?? 1} times`;
      case "expect": return this.expect(step, who);
      default: throw new Error(`Unknown step ${step.do}`);
    }
  }

  async emote(p, k, step) {
    p.need();
    if (step.kind === "ripple") await sleep(k * (step.gap_ms ?? 120));
    for (let n = 0; n < (step.times ?? (step.kind === "ripple" ? 1 : 3)); n++) {
      if (step.kind === "wave") { p.bot.swingArm("right"); await sleep(350); continue; }
      const control = step.kind === "bow" ? "sneak" : "jump";
      p.bot.setControlState(control, true);
      await sleep(control === "sneak" ? 450 : 150);
      p.bot.setControlState(control, false);
      await sleep(400);
    }
  }

  async console(step, who) {
    if (!this.rcon) return "skipped: no RCON configured and the step is optional";
    const commands = (step.each ? who : [null]).flatMap((p) => [].concat(step.run).map((c) => fill(c, this.values(p))));
    const replies = [];
    for (const command of commands) replies.push({ command, reply: (await this.rcon.run(command)).trim() });
    const pattern = step.expect && new RegExp(step.expect, "i");
    const refused = /^(Unknown or incomplete command|Incorrect argument|Expected |Invalid |That position is not loaded|Could not set the block|No entity was found|No player was found|Unknown )|<--\[HERE\]/;
    const bad = replies.filter((r) => (pattern ? !pattern.test(r.reply) : refused.test(r.reply)));
    if (bad.length) throw new Error(`${bad.length} of ${replies.length} commands ${pattern ? `did not answer /${step.expect}/` : "were refused"}: "${bad[0].command}" -> "${bad[0].reply}"`);
    return `${replies.length} commands${pattern ? `, every reply matches /${step.expect}/` : ""}`;
  }

  async open(p, step) {
    p.need();
    const block = p.bot.blockAt(p.bot.entity.position.clone().set(...step.block));
    if (!block || /(^|_)air$/.test(block.name)) throw new Error(`${p.name} sees no block at ${step.block.join(" ")}`);
    if (!/(chest|barrel|shulker_box|furnace|smoker|hopper|dispenser|dropper)$/.test(block.name)) throw new Error(`${p.name} sees ${block.name} at ${step.block.join(" ")}, which cannot be opened`);
    const window = await p.bot.openContainer(block);
    try {
      if (!step.take) return;
      const item = window.containerItems().find((i) => new RegExp(step.take, "i").test(i.name));
      if (!item) throw new Error(`${p.name} found no ${step.take} in ${block.name}`);
      await window.withdraw(item.type, null, step.count ?? 1);
    } finally { window.close(); }
  }

  async expect(step, who) {
    const chat = (p) => p.chat.some((line) => new RegExp(fill(step.pattern, this.values(p)), "i").test(line));
    const test = {
      online: () => [true, "online"],
      chat: (p) => [chat(p), `no line matched /${step.pattern}/`],
      no_chat: (p) => [!chat(p), `a line matched /${step.pattern}/`],
      inventory: (p) => {
        const have = p.bot.inventory.items().filter((i) => new RegExp(step.item, "i").test(i.name)).reduce((n, i) => n + i.count, 0);
        return [have >= (step.min ?? 1), `${have} of ${step.min ?? 1} ${step.item}`];
      },
      position: (p) => {
        const e = this.seen(p);
        const d = Math.hypot(e.x - step.near[0], e.z - step.near.at(-1));
        return [d <= (step.radius ?? 3), `${round(d, 1)} blocks away`];
      },
      health: (p) => [p.bot.health >= (step.min ?? 1), `health ${round(p.bot.health, 1)}`],
    }[step.what];
    const deadline = Date.now() + (step.within_ms ?? 5000);
    for (;;) {
      const bad = who.map((p) => (p.online ? [...test(p), p.name] : [false, `offline: ${p.errors.at(-1) || "left"}`, p.name])).filter((r) => !r[0]);
      if (!bad.length) return `${who.length} bots: ${step.what} ok`;
      if (Date.now() > deadline) throw new Error(`${bad.length} of ${who.length} bots failed "${step.what}": ${bad.slice(0, 4).map((r) => `${r[2]} (${r[1]})`).join(", ")}`);
      await sleep(200);
    }
  }

  async runStep(step, phase) {
    const t = Date.now();
    const entry = { phase, name: step.name, do: step.do, at_ms: t - this.started, ok: true, ms: 0, detail: "" };
    this.log(`start ${phase} ${step.name}`);
    try { entry.detail = await this.perform(step); } catch (e) { entry.ok = false; entry.detail = e.message; }
    entry.ms = Date.now() - t;
    this.steps.push(entry);
    this.log(`${entry.ok ? "ok   " : "FAIL "} ${phase} ${step.name} (${(entry.ms / 1000).toFixed(1)} s) ${entry.detail}`);
    if (step.hold_ms) await sleep(step.hold_ms);
    return entry.ok;
  }

  /** setup, join, steps; teardown always runs, also after a failure. */
  async execute() {
    const { setup, steps, teardown } = this.scenario;
    let ready = true;
    for (const step of setup) ready = ready && (await this.runStep(step, "setup"));
    if (ready) ready = await this.runStep({ name: "Join", do: "join" }, "steps");
    if (ready) for (const step of steps) if (!(await this.runStep(step, "steps")) && step.stop_on_fail) break;
    for (const step of teardown) await this.runStep(step, "teardown");
    this.rss = round(process.memoryUsage().rss / 1048576, 0);
    await Promise.allSettled(this.players.map((p) => p.leave()));
    return this.report();
  }

  report() {
    const { scenario } = this;
    const lost = this.players.filter((p) => p.errors.length).length;
    const failed = this.steps.filter((s) => !s.ok).length;
    const longest = this.players.map((p) => p.chat).sort((a, b) => b.length - a.length)[0] || [];
    return {
      format: 1, name: scenario.name, description: scenario.description, ok: failed === 0 && lost === 0,
      server: `${scenario.server.host}:${scenario.server.port}`, version: scenario.server.version,
      started: new Date(this.started).toISOString(), duration_ms: Date.now() - this.started,
      summary: { bots: this.players.length, steps: this.steps.length, failed_steps: failed, bots_with_errors: lost, process_rss_mb: this.rss, rss_per_bot_mb: round(this.rss / this.players.length, 1) },
      steps: this.steps, formations: this.formations,
      bots: this.players.map((p) => ({ name: p.name, joins: p.joins, join_ms: p.joinMs, walked_blocks: round(p.walked, 1), lines_said: p.said, errors: p.errors })),
      chat: longest.slice(-80),
    };
  }
}

const HELP = readFileSync(fileURLToPath(import.meta.url), "utf8").split("*/")[0].replace(/^#!.*\n\/\*\*\n/, "").replace(/^ \* ?/gm, "").trim();

export async function main(argv, env) {
  if (argv.includes("--help") || !argv.length) { console.log(HELP); return argv.length ? 0 : 2; }
  const args = parseArgs(argv);
  if (!args.file) throw new SetupError("Which scenario? Example: node scenario-runner.mjs season-parade.json --check");
  let raw;
  try { raw = JSON.parse(readFileSync(args.file, "utf8")); } catch (e) {
    throw new SetupError(e.code === "ENOENT" ? `Scenario file not found: ${args.file}` : `${args.file} is not valid JSON: ${e.message}`);
  }
  const { scenario, problems, warnings } = normalise(raw, args);
  for (const w of warnings) console.error(`warning: ${w}`);
  if (problems.length) throw new SetupError(`The scenario has ${problems.length} problem(s):\n  - ${problems.join("\n  - ")}`);
  if (args.check) {
    for (const step of scenario.steps.filter((s) => s.do === "form")) {
      const points = shapePoints({ ...step, count: pick(step.who, scenario.names).length });
      console.log(`${step.name}: ${points.length} bots, ${minSpacing(points)} blocks apart\n${drawPoints(points)}\n`);
    }
    console.log(`Valid: ${scenario.names.length} bots, ${scenario.steps.length} steps${scenario.needsConsole ? ", needs RCON" : ""}.`);
    return 0;
  }
  const { host, port, version } = scenario.server;
  if (!isLoopback(host) && !args.allowRemote) throw new SetupError(`${host} is not this machine. Bots are load: add --allow-remote only for a server you run yourself.`);
  const password = env.MC_RCON_PASSWORD;
  if (scenario.needsConsole && !password) throw new SetupError("This scenario has console steps. Set MC_RCON_PASSWORD (and MC_RCON_PORT when it is not 25575).");
  const mineflayer = loadMineflayer(version);
  await checkPort(host, port);
  const rcon = password ? await openRcon({ host, port: Number(env.MC_RCON_PORT || 25575), password }).catch((e) => { throw new SetupError(e.message); }) : null;
  const started = Date.now();
  const log = args.quiet ? () => {} : (line) => console.error(`${((Date.now() - started) / 1000).toFixed(1).padStart(6)} s  ${line}`);
  const report = await new Run(scenario, { log, rcon, mineflayer }).execute();
  rcon?.close();
  if (args.report) writeFileSync(args.report, `${JSON.stringify(report, null, 2)}\n`);
  if (args.html) writeFileSync(args.html, renderReport(report));
  if (!args.report) console.log(JSON.stringify(report, null, 2));
  const s = report.summary;
  console.error(`${report.ok ? "PASS" : "FAIL"}  ${s.steps - s.failed_steps}/${s.steps} steps, ${s.bots} bots, ${s.process_rss_mb} MB`);
  return report.ok ? 0 : 1;
}

if (processArgv[1] && realpathSync(processArgv[1]) === fileURLToPath(import.meta.url)) {
  main(processArgv.slice(2), environment).then((code) => process.exit(code), (e) => {
    console.error(e instanceof SetupError ? `error: ${e.message}` : e.stack);
    process.exit(2);
  });
}
