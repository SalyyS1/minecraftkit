// Starts npm without a shell in between: npm.cmd on Windows needs one, and a shell cuts paths with blanks into pieces.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, realpathSync } from "node:fs";
import { delimiter, dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export const KIT = resolve(dirname(fileURLToPath(import.meta.url)), "../..");

export function findNpm(env = process.env) {
  const beside = dirname(process.execPath), spots = [env.npm_execpath, join(beside, "node_modules/npm/bin/npm-cli.js"), join(beside, "../lib/node_modules/npm/bin/npm-cli.js")];
  for (const folder of (env.PATH ?? env.Path ?? "").split(delimiter).filter(Boolean)) spots.push(join(folder, "npm"), join(folder, "node_modules/npm/bin/npm-cli.js"));
  for (const spot of spots.filter((one) => one && existsSync(one))) { const real = realpathSync(spot); if (/npm-cli\.js$/.test(real)) return real; }
  return null;
}

export function npm(args, options = {}) {
  const program = findNpm();
  if (!program) throw new Error("npm was not found on this computer.");
  const end = spawnSync(process.execPath, [program, ...args], { encoding: "utf8", maxBuffer: 1 << 28, ...options });
  if (end.error) throw end.error;
  return end;
}

// Runs a program and gives { code, text, seconds }.
export function run(program, args, options = {}) {
  return new Promise((done, broken) => {
    const began = Date.now(), child = spawn(program, args, { stdio: ["ignore", "pipe", "pipe"], windowsHide: true, ...options });
    let text = "";
    for (const pipe of [child.stdout, child.stderr]) pipe.setEncoding("utf8").on("data", (part) => (text += part));
    child.on("error", broken);
    child.on("close", (code) => done({ code: code ?? 1, text, seconds: (Date.now() - began) / 1000 }));
  });
}
