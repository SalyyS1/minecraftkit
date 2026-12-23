// Free memory and disk of this computer, in bytes. null when the system does not tell.
import { existsSync, readFileSync, statfsSync } from "node:fs";
import { freemem, totalmem } from "node:os";
import { dirname } from "node:path";

export async function freeMemory(run) {
  try {
    if (process.platform === "linux") return Number(/MemAvailable:\s+(\d+)/.exec(readFileSync("/proc/meminfo", "utf8"))[1]) * 1024;
    if (process.platform === "darwin") { // os.freemem() leaves out what macOS gives back on demand
      const { out } = await run("vm_stat", [], { timeout: 4000 });
      const page = Number(/page size of (\d+)/.exec(out)?.[1] ?? 16384), count = (name) => Number(new RegExp(`${name}:\\s+(\\d+)`).exec(out)?.[1] ?? 0);
      return page * (count("Pages free") + count("Pages inactive") + count("Pages speculative") + count("Pages purgeable"));
    }
  } catch { /* fall through */ }
  return freemem();
}
export const allMemory = () => totalmem();

export function freeDisk(folder) {
  while (!existsSync(folder) && dirname(folder) !== folder) folder = dirname(folder);
  try { const disk = statfsSync(folder); return disk.bavail * disk.bsize; } catch { return null; }
}
