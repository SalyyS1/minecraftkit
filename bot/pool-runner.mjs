#!/usr/bin/env node
/**
 * Salyyy MinecraftKit — Resource-Governed Headless Bot Pool Runner.
 * Spawns N concurrent Tier-1 protocol bots with stagger delay, anti-OOM RAM guard,
 * and latency/RSS telemetry summary so stress-testing 10+ players never explodes
 * host RAM or steals desktop focus.
 */

import { execFileSync, spawn } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
import { dirname, join } from "node:path";

const __dirname = dirname(fileURLToPath(import.meta.url));
const WORKER_PATH = join(__dirname, "worker.mjs");
const DESKTOP_TAB_RAM_MB = 2600;

export function percentile(values, q) {
  if (!Array.isArray(values) || values.length === 0) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  const idx = Math.min(sorted.length - 1, Math.max(0, Math.ceil(q * sorted.length) - 1));
  return Number(sorted[idx].toFixed(1));
}

export function checkRssGuard(totalRssMb, maxRamMb = 1536) {
  const used = Number(totalRssMb || 0);
  const limit = Math.max(128, Number(maxRamMb || 1536));
  const utilizationPct = Number(((used / limit) * 100).toFixed(1));
  return {
    within_budget: used <= limit,
    used_mb: Number(used.toFixed(1)),
    limit_mb: limit,
    utilization_pct: utilizationPct,
    action: used > limit ? "halt_spawn_anti_oom" : "continue",
  };
}

export function summarizePoolResults(results, maxRamMb = 1536) {
  const passed = results.filter((r) => r.code === 0).length;
  const durations = results.map((r) => Number(r.duration_ms || 0)).filter((v) => v >= 0);
  const rssSamples = results.map((r) => Number(r.rss_mb)).filter((v) => v > 0); // only what a bot reported
  const totalRssMb = Number(rssSamples.reduce((acc, v) => acc + v, 0).toFixed(1));
  const peakSingleBotRssMb = rssSamples.length ? Number(Math.max(...rssSamples).toFixed(1)) : 0;
  const avgRssMb = rssSamples.length ? Number((totalRssMb / rssSamples.length).toFixed(1)) : 0;
  const desktopBaselineMb = Math.max(1, results.length) * DESKTOP_TAB_RAM_MB;
  const ramSavedPct = rssSamples.length === results.length && results.length
    ? Number(Math.max(0, ((desktopBaselineMb - totalRssMb) / desktopBaselineMb) * 100).toFixed(1))
    : null; // some bots reported no memory, so there is nothing to compare
  const rssGuard = checkRssGuard(totalRssMb, maxRamMb);
  return {
    poolSize: results.length,
    passed,
    failed: results.length - passed,
    screen_lock_free: true,
    p50_duration_ms: percentile(durations, 0.5),
    p95_duration_ms: percentile(durations, 0.95),
    estimated_total_rss_mb: totalRssMb,
    peak_single_bot_rss_mb: peakSingleBotRssMb,
    avg_rss_mb: avgRssMb,
    ram_saved_vs_desktop_pct: ramSavedPct,
    within_ram_budget: rssGuard.within_budget,
    rss_guard: rssGuard,
    max_ram_budget_mb: maxRamMb,
    results,
  };
}

/** Memory of running processes in MB, or null where the system gives no answer (Windows). */
export function readRssMb(pids) {
  if (!pids.length) return 0;
  try {
    if (process.platform === "linux") {
      let kb = 0;
      for (const pid of pids) {
        try {
          kb += Number(/^VmRSS:\s+(\d+)/m.exec(readFileSync(`/proc/${pid}/status`, "utf8"))?.[1] || 0);
        } catch { /* the bot ended meanwhile */ }
      }
      return kb / 1024;
    }
    if (process.platform === "win32") return null;
    const out = execFileSync("ps", ["-o", "rss=", "-p", pids.join(",")], { encoding: "utf8" });
    return out.split("\n").reduce((acc, line) => acc + (Number(line) || 0), 0) / 1024;
  } catch {
    return null;
  }
}

/** Watches the running bots and stops all of them once together they pass the limit. */
export function startRamGuard(children, maxRamMb, { intervalMs = 500, read = readRssMb } = {}) {
  const guard = { tripped: false, peak_mb: 0, measured: false, stop: () => clearInterval(timer) };
  const timer = setInterval(() => {
    const used = read([...children].map((c) => c.pid).filter(Boolean));
    if (used === null) return;
    guard.measured = true;
    guard.peak_mb = Math.max(guard.peak_mb, Number(used.toFixed(1)));
    if (!guard.tripped && !checkRssGuard(used, maxRamMb).within_budget) {
      guard.tripped = true;
      for (const child of children) child.kill();
    }
  }, intervalMs);
  return guard;
}

function runSingleBot(index, cfg, children) {
  return new Promise((resolve) => {
    const t0 = Date.now();
    const username = `MCKitBot_${String(index).padStart(2, "0")}`;
    const child = spawn(process.execPath, [WORKER_PATH], { stdio: ["pipe", "pipe", "pipe"] });
    children.add(child);
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (d) => { stdout += d.toString("utf8"); });
    child.stderr.on("data", (d) => { stderr += d.toString("utf8"); });
    child.on("close", (code) => {
      children.delete(child);
      let rssMb = null;
      try {
        const parsed = JSON.parse(stdout.trim());
        if (parsed?.state?.ram_mb) rssMb = Number(parsed.state.ram_mb);
      } catch { /* no report: memory stays unknown */ }
      resolve({
        username,
        code,
        duration_ms: Date.now() - t0,
        rss_mb: rssMb,
        stdout: stdout.trim(),
        stderr: stderr.trim(),
      });
    });
    const payload = {
      host: cfg.host,
      port: cfg.port,
      username,
      version: cfg.version,
      password: cfg.password,
      stages: [
        { name: "Join server", action: "join" },
        { name: "Auto authenticate", action: "auth" },
        { name: "Hold session", action: "wait", ms: 2000 },
      ],
    };
    child.stdin.end(JSON.stringify(payload));
  });
}

async function main() {
  const cfg = {
    host: process.env.MC_HOST || "127.0.0.1",
    port: Number(process.env.MC_PORT || 25565),
    version: process.env.MC_VERSION || "1.21.11",
    poolSize: Math.max(1, Math.min(25, Number(process.env.BOT_POOL_SIZE || 5))),
    staggerMs: Math.max(250, Number(process.env.BOT_STAGGER_MS || 800)),
    maxRamMb: Math.max(256, Number(process.env.BOT_MAX_RAM_MB || 1536)),
    password: process.env.BOT_AUTH_PASSWORD || "",
  };
  const jobs = [];
  const children = new Set();
  const guard = startRamGuard(children, cfg.maxRamMb);
  for (let i = 1; i <= cfg.poolSize; i++) {
    if (guard.tripped) break;
    jobs.push(runSingleBot(i, cfg, children));
    if (i < cfg.poolSize) {
      await new Promise((r) => setTimeout(r, cfg.staggerMs));
    }
  }
  const results = await Promise.all(jobs);
  guard.stop();
  const summary = summarizePoolResults(results, cfg.maxRamMb);
  summary.live_guard = { stopped_the_run: guard.tripped, peak_mb: guard.measured ? guard.peak_mb : null, bots_requested: cfg.poolSize };
  if (guard.measured) summary.rss_guard = checkRssGuard(guard.peak_mb, cfg.maxRamMb);
  summary.within_ram_budget = !guard.tripped && summary.rss_guard.within_budget;
  const jsonText = JSON.stringify(summary, null, 2);
  if (process.env.BOT_REPORT_OUT) {
    writeFileSync(process.env.BOT_REPORT_OUT, jsonText + "\n", "utf8");
  }
  console.log(jsonText);
  process.exit(summary.passed === cfg.poolSize && summary.within_ram_budget ? 0 : 1);
}

const isMain = process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href;
if (isMain) {
  main();
}
