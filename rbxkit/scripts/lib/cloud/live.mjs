// Live work with an open Studio: Rojo serves the code of the project (code.project.json), its plugin inside Studio takes every change over.
// One direction only, from the files to Studio. The world is not part of it: after a change there, rbx make and rbx studio open.
// The server runs in the background until "rbx studio live --stop". Its number and port stand in .rbxkit/live.json.
import { spawn } from "node:child_process";
import { closeSync, existsSync, mkdirSync, openSync, readFileSync } from "node:fs";
import { dirname } from "node:path";
import { env } from "node:process";
import { setTimeout as sleep } from "node:timers/promises";
import { readJson, writeJson } from "../core/files.mjs";
import { hasYes, WAITS, wordFor } from "./yes.mjs";

const PORT = 34872; // the port that the plugin of Rojo tries first
const stateFile = (project) => project.path(".rbxkit", "live.json");
const alive = (pid) => { try { process.kill(pid, 0); return true; } catch (error) { return error.code === "EPERM"; } };

// Who answers on this port? null nobody, "" something else, else the name of the project that Rojo serves there.
async function whoServes(port) {
  try {
    const answer = await fetch(`http://127.0.0.1:${port}/api/rojo`, { signal: AbortSignal.timeout(1500) }), text = Buffer.from(await answer.arrayBuffer()).toString("latin1");
    if (!answer.ok || !text.includes("serverVersion")) return "";
    // The answer is packed (MessagePack): the name is a short text behind the word projectName, its length stands before it.
    const at = text.indexOf("projectName") + "projectName".length, head = text.charCodeAt(at), length = head >= 0xa0 && head < 0xc0 ? head - 0xa0 : head === 0xd9 ? text.charCodeAt(at + 1) : -1, from = head === 0xd9 ? at + 2 : at + 1;
    return length > 0 ? Buffer.from(text.slice(from, from + length), "latin1").toString("utf8") : "?";
  } catch (error) { return error.cause?.code === "ECONNREFUSED" ? null : error.name === "TimeoutError" ? "" : null; }
}

const STEPS = (port, fresh) => [
  ...(fresh ? ["Close Studio and start it again once, so that it finds the new plugin."] : []),
  "In Studio open the game of this project (rbx studio open).",
  `Tab "Plugins", button "Rojo", then "Connect"${port === PORT ? "" : ` (port ${port})`}. The first time Studio asks whether the plugin may do this: allow it.`,
  "From now on every change in src/ appears in Studio by itself. Changes made in Studio do not come back.",
  "Changes of the world do not travel this way: rbx make, then rbx studio open.",
];

export async function startLive(ctx, { at, options }) {
  const { project } = ctx, rojo = await ctx.tools.get("rojo"), known = readJson(stateFile(project), null), port = Number(options.port ?? PORT);
  if (!existsSync(project.path("code.project.json"))) ctx.fail("This project has no code.project.json.", "rbx renew brings it back.");
  const name = readJson(project.path("code.project.json")).name;
  if (known?.pid && alive(known.pid) && (await whoServes(known.port)) === name) {
    ctx.say(`The server runs already (port ${known.port}).`);
    for (const [i, step] of STEPS(known.port).entries()) ctx.say(`${i + 1}. ${step}`);
    ctx.answer({ ok: true, port: known.port, already: true });
    return 0;
  }
  let fresh = false;
  if (at.studio.possible && at.studio.installed && !known?.plugin && !env.RBXKIT_STUDIO_MCP) {
    // The plugin of Rojo has to be in Studio once. It is copied by Rojo itself, into the plugin folder of this user.
    const word = wordFor("rojo-plugin", project.root);
    if (!hasYes(ctx, { given: options.yes, word, command: "rbx studio live", ask: '"May I put the plugin Rojo into your Studio? It is free, open and made by others (MPL-2.0). It takes changed code from the files over into Studio."', plan: ["Live work needs a small plugin inside Studio, once.", "It is copied by the program Rojo, which the kit uses anyway. It can be removed in Studio under Plugins > Manage Plugins."] })) return WAITS;
    const { code, out, err } = await ctx.run(rojo, ["plugin", "install"], { timeout: 60_000 });
    if (code !== 0) ctx.fail(`The plugin could not be installed: ${(err || out).trim().split("\n").pop()}`, "The person gets it from the Creator Store: https://create.roblox.com/store/asset/13916111004/Rojo");
    fresh = true;
  }
  const other = await whoServes(port);
  if (other !== null) ctx.fail(other ? `Port ${port} is taken by the project "${other}".` : `Port ${port} is used by another program.`, other === name ? "It is this project, started by somebody else. Use it, or end it there." : `End it there (rbx studio live --stop in that project), or take another port: rbx studio live --port ${port + 1}. The port must be typed into the plugin then.`);
  mkdirSync(dirname(stateFile(project)), { recursive: true });
  const log = openSync(project.path(".rbxkit", "live.log"), "w");
  const child = spawn(rojo, ["serve", "code.project.json", "--port", String(port), "--address", "127.0.0.1", "--color", "never"], { cwd: project.root, detached: true, stdio: ["ignore", log, log], windowsHide: true });
  closeSync(log);
  let broken = null;
  child.on("error", (error) => { broken = error.message; });
  child.on("exit", (code) => { broken ??= `ended with ${code}`; });
  child.unref();
  for (let i = 0; i < 40 && !broken; i++) { if ((await whoServes(port)) === name) break; await sleep(150); }
  if (broken || (await whoServes(port)) !== name) { try { process.kill(child.pid); } catch { /* gone */ } ctx.fail(`Rojo did not start: ${readFileSync(project.path(".rbxkit", "live.log"), "utf8").split("\n").map((line) => line.trim()).filter(Boolean).slice(-3).join(" ") || broken}`, "rbx check shows whether a file of the project is broken."); }
  writeJson(stateFile(project), { pid: child.pid, port, since: new Date().toISOString(), plugin: fresh || known?.plugin || false });
  ctx.say(`The server runs in the background on port ${port}. What the person does:`);
  for (const [i, step] of STEPS(port, fresh).entries()) ctx.say(`${i + 1}. ${step}`);
  ctx.say("End it when the work is done: rbx studio live --stop");
  ctx.answer({ ok: true, port, pid: child.pid, steps: STEPS(port, fresh) });
  return 0;
}

export async function stopLive(ctx) {
  const { project } = ctx, known = readJson(stateFile(project), null), name = readJson(project.path("code.project.json"), {}).name;
  // Only the server that this project started is ended, and only when it still is that server.
  if (known?.pid && alive(known.pid) && (await whoServes(known.port)) === name) {
    process.kill(known.pid);
    for (let i = 0; i < 20 && alive(known.pid); i++) await sleep(100);
    ctx.say("The server has ended. Studio keeps what it has.");
  } else ctx.say("No server of this project runs.");
  writeJson(stateFile(project), { plugin: known?.plugin ?? false });
  ctx.answer({ ok: true });
  return 0;
}
