// Free memory and disk of this computer, in bytes. null when the system does not tell.   processors(): how many work for us.
// Node 18 is the oldest one the kit promises. What later ones added is asked for as fs.name?.(): a missing name in the braces of
// an import stops the whole file.
import * as fs from "node:fs";
import * as os from "node:os";
import { dirname } from "node:path";

export async function freeMemory(run) {
  try {
    if (process.platform === "linux") return Number(/MemAvailable:\s+(\d+)/.exec(fs.readFileSync("/proc/meminfo", "utf8"))[1]) * 1024;
    if (process.platform === "darwin") { // os.freemem() leaves out what macOS gives back on demand
      const { out } = await run("vm_stat", [], { timeout: 4000 });
      const page = Number(/page size of (\d+)/.exec(out)?.[1] ?? 16384), count = (name) => Number(new RegExp(`${name}:\\s+(\\d+)`).exec(out)?.[1] ?? 0);
      return page * (count("Pages free") + count("Pages inactive") + count("Pages speculative") + count("Pages purgeable"));
    }
  } catch { /* fall through */ }
  return os.freemem();
}
export const allMemory = () => os.totalmem();
export const processors = () => os.availableParallelism?.() ?? os.cpus().length;

export function freeDisk(folder) {
  while (!fs.existsSync(folder) && dirname(folder) !== folder) folder = dirname(folder);
  try { const disk = fs.statfsSync(folder); return disk.bavail * disk.bsize; } catch { return null; } // Node before 18.15 cannot tell
}
