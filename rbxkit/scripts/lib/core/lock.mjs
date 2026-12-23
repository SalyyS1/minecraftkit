// One at a time: withLock(folder, fn). The lock is a folder, because making a folder is the one step every system does in one piece.
// A lock whose owner is gone (a computer that was switched off, a window that was closed) does not block anybody.
import { mkdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";

function alive(folder) {
  let pid = 0;
  try { pid = Number(readFileSync(join(folder, "pid"), "utf8")); } catch { /* not written yet */ }
  if (!pid) { try { return Date.now() - statSync(folder).mtimeMs < 5000; } catch { return false; } }
  try { process.kill(pid, 0); return true; } catch (error) { return error.code === "EPERM"; }
}

export async function withLock(folder, fn, { wait = 60_000, waiting = () => {} } = {}) {
  mkdirSync(dirname(folder), { recursive: true });
  for (let start = Date.now(), told = false; ; ) {
    try { mkdirSync(folder); break; } catch (error) {
      if (error.code !== "EEXIST" && error.code !== "EPERM") throw error;
      if (!alive(folder)) { rmSync(folder, { recursive: true, force: true }); continue; }
      if (Date.now() - start > wait) return { busy: true };
      if (!told && Date.now() - start > 1500) (told = true), waiting();
      await sleep(40 + Math.random() * 60);
    }
  }
  try {
    writeFileSync(join(folder, "pid"), String(process.pid));
    return { value: await fn() };
  } finally {
    rmSync(folder, { recursive: true, force: true, maxRetries: 8, retryDelay: 50 });
  }
}
