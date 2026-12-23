// Starts the test engine (r-engine, a separate program under the GPL that the person agreed to download) and reads what it says.
// It runs server and players of the project with physics, without a window, without an account and without network.
//	const engine = findEngine(ctx)                         null when it is not installed
//	const [visit] = await runJobs(ctx, engine, [job(project, { id: "a", what: "visit", seconds: 60 })])
// Many jobs run side by side in one process; each has a world of its own. The same job gives the same answer every time.
import { readFileSync } from "node:fs";
import { cpus } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { freeMemory } from "../core/system.mjs";

export const STAGE = join(fileURLToPath(new URL(".", import.meta.url)), "stage", "init.luau");

export function findEngine(ctx) {
  const path = ctx.tools.find("r-engine");
  return path ? { path } : null;
}

// Bodies for everybody at once: without this the engine asks the web for each avatar and waits two seconds in vain.
const range = (from, count) => Array.from({ length: count }, (_, i) => from + i);
const IDS = [...range(4001, 12), 4999, 6001, ...range(5001, 420)];
const AVATARS = Object.fromEntries(IDS.map((id) => [String(id), { BodyTypeScale: 0 }]));

// what: "visit" | "forge" | "crowd" | "again" | "steps" | "start" (start has no stage: the place boots exactly as for a player)
// Phones run at 30 frames a second, computers at 60. context: fields for the stage. Seconds, Fps, Mount and StandIn are taken by the engine itself, a field of ours with such a name is lost.
export function job(project, { id, what, seconds, context = {}, side = "both", phone = false, fps = phone ? 30 : 60, live = false, players, data, record, ground, timeLimit = 70 }) {
  const args = ["--rojo", project.path("default.project.json"), "--run-context", side === "server" ? "server" : "loopback", "--physics", "on", "--fps", String(fps), "--seconds", String(seconds), "--offline", "--max-wall-seconds", String(timeLimit)];
  if (ground) args.push("--mount", `Workspace/TestGround=${ground}`);
  if (what !== "start") args.push("--harness", STAGE, "--context", JSON.stringify({ Job: what, ...context }));
  if (live) args.push("--studio", "false");
  if (phone) args.push("--client-profile", "phone");
  // Every run is a server of its own; with the same id a save that is open elsewhere would not be locked.
  const profile = { web: { avatars: AVATARS }, game: { jobId: `${id}-${Date.now().toString(36)}`.replace(/[^\w-]/g, "-") } };
  if (data) profile.data = data;
  if (!players) profile.identity = { name: "Player", userId: 4001 };
  args.push("--client-profile", JSON.stringify(profile));
  if (players) args.push("--client-profile", JSON.stringify(players.map((name, i) => ({ identity: { name, userId: 4001 + i } }))));
  if (record) args.push("--out", record);
  return { id, what, args, seconds, record: Boolean(record) };
}

// Lines the engine writes because it is a test engine, not because the game is wrong.
const OWN = ["default player scripts", "Failed to load sound", "Failed to load animation", "missing from the offline asset cache", "[ProfileStore]: Roblox API services", "HttpError: ConnectFail", "never joined", "RbxPlay", "offline asset"];
const own = (text) => OWN.some((words) => text.includes(words));

// What the engine says when the time it was given is over: it stops whatever script is at work in that moment, wherever that is. Nobody
// wrote a mistake there. A script that never lets go ends with the same words, so stuck() below asks a second time.
const OVER = /reached wall-clock cap|Script timeout: exhausted allowed execution time/;

// Splits the answer of a run into facts of the stage, errors and warnings of the game, and members the engine does not know.
export function read(summary) {
  const facts = [], errors = [], warnings = [], lines = [], stopped = [];
  for (const line of summary?.output ?? []) {
    const text = line.message ?? "";
    if (text.startsWith("@rbx ")) {
      try { facts.push({ time: line.time, side: line.side ?? "server", ...JSON.parse(text.slice(5)) }); } catch { /* a broken line is no fact */ }
      continue;
    }
    if (text === "@done" || line.kind === "missing" || own(text)) continue;
    const row = { time: line.time, side: line.side ?? "server", text, ...(line.trace ? { trace: line.trace } : {}) };
    (line.kind === "error" && OVER.test(text) ? stopped : line.kind === "error" ? errors : line.kind === "warn" ? warnings : lines).push(row);
  }
  const drawn = ["ProximityPrompt.Style", "RemoteEvent.FireClient", "RemoteEvent.FireAllClients", "UnreliableRemoteEvent.FireClient"];
  const unknown = (summary?.unemulated ?? []).filter((row) => !drawn.some((word) => row.member.startsWith(word)));
  return { status: summary?.status ?? "none", failure: summary?.failure ?? "", facts, errors, warnings, lines, stopped, unknown, frames: summary?.frames ?? 0, duration: summary?.duration ?? 0 };
}

// How many worlds at once? One needs 90 to 150 MB and one processor. More than there is room for makes everything slower, the other
// programs of the person too: where Linux says that programs wait for memory already, two are enough.
export async function workers(jobs) {
  const free = (await freeMemory()) / 2 ** 20, cores = cpus().length;
  let most = Math.min(8, cores > 4 ? cores - 1 : cores, Math.floor((free * 0.7 - 200) / 150));
  try { if (Number(/^some avg10=[\d.]+ avg60=([\d.]+)/m.exec(readFileSync("/proc/pressure/memory", "utf8"))?.[1]) > 10) most = Math.min(most, 2); } catch { /* not Linux */ }
  return Math.max(1, Math.min(jobs.length, most));
}

// The engine keeps its caches beside the tools of the kit, never in the project.
export const engineVars = (ctx) => ({ R_INTERFACE_STATE_DIR: process.env.R_INTERFACE_STATE_DIR ?? join(ctx.tools.home, "state", "r-engine"), R_INTERFACE_CACHE_DIR: process.env.R_INTERFACE_CACHE_DIR ?? join(ctx.tools.home, "cache", "r-engine"), R_ENGINE_CLIENT_PROFILE: "", R_ENGINE_HOST_CALL: "", R_ENGINE_HOST_TOKEN: "" });

// A slow computer and a loop without an end look alike: the time is over. But the same job always runs the same way, so a loop stops the
// second try in the very same picture and at the same line, and a slow computer does not. The run that came the least far is tried again alone, so that
// somebody has played also when the computer is busy.
const SHARE = 4; // seconds that a job in a queue leaves to each one behind it
export const ENOUGH = 45; // seconds of a visit from which on it counts, also when it was cut off
async function stuck(jobs, results, play, seconds) {
  const line = (result) => result.stopped.find((row) => row.trace)?.trace.split("\n")[0];
  const first = jobs.map((one) => ({ one, was: results.get(one.id) })).filter(({ was }) => was.late).sort((a, b) => a.was.frames - b.was.frames)[0];
  if (!first) return;
  // Is it worth it? Yes, when nobody else of this kind came far enough to tell something. And yes, when it looks like a loop: stopped in a
  // file of the game (the kit has no loop without an end), and others at the same line, or far behind their pace, or there are no others.
  const same = jobs.filter((one) => one.what === first.one.what).map((one) => results.get(one.id)), pace = (result) => result.frames / Math.max(0.1, result.wall ?? 0.1);
  const nobody = !same.some((result) => !result.late || result.reached >= ENOUGH), at = line(first.was), own = at && !/[./]Kit[./]/.test(at);
  const loop = own && (same.length === 1 || same.filter((result) => line(result) === at).length > 1 || pace(first.was) < Math.max(...same.map(pace)) / 2);
  if (!loop && !(nobody && seconds > (first.was.wall ?? 0) * 1.2)) return; // the same time once more would end the same way
  const { one, was } = first;
  await play([one], seconds, Date.now() + (seconds + 3) * 1000);
  const now = results.get(one.id), again = now.late && line(was) && now.frames === was.frames && line(now) === line(was);
  if (!again) { if (now.late && now.reached < was.reached) results.set(one.id, was); return; }
  for (const { id } of jobs) {
    const result = results.get(id);
    if (!result.late || line(result) !== line(was)) continue;
    Object.assign(result, { late: false, broken: "a script never lets go, and everything stands still", errors: [...result.errors, result.stopped.find((row) => row.trace)] });
  }
}

// limit: seconds for all jobs together. Every job gets an equal share of that time as its own limit, and the engine still tells what happened
// until then, so on a slow computer visits become shorter and nothing is lost. The engine answers when a whole group is ready, therefore
// the jobs go in small groups, each in a process of its own. `broken` says why a job has no result; `late` means that the computer was too
// slow, not that the game is wrong; `queue`: every job in a process of its own, one after the other in as many lanes as there is room
// for, and each may use what is left of the time: right for a few jobs of different length; `reached` is the second of the run it came to.
export async function runJobs(ctx, engine, jobs, { limit = 110, side, queue = false } = {}) {
  const together = jobs.filter((one) => !one.record), alone = jobs.filter((one) => one.record), results = new Map(), ends = Date.now() + limit * 1000;
  const all = together.length ? Math.min(together.length, side ?? (await workers(together))) : 1, lanes = Math.max(1, Math.floor(all / 3)), each = Math.max(1, Math.floor(all / lanes));
  const most = Math.max(5, Math.floor((limit - 3) / Math.ceil(together.length / (lanes * each))) - 1), groups = [];
  for (let i = 0; i < together.length; i += each) groups.push(together.slice(i, i + each));
  const play = async (list, cap, ends) => {
    const args = (one) => { const own = [...one.args], at = own.indexOf("--max-wall-seconds") + 1; if (at) own[at] = String(Math.min(cap, Number(own[at]))); return own; };
    const input = JSON.stringify({ workers: list.length, jobs: list.map((one) => ({ id: one.id, args: args(one) })) }), rest = ends - Date.now();
    const out = rest < 2000 ? { code: 124, out: "", err: "", late: true } : await ctx.run(engine.path, ["run", "--batch", "-"], { input, timeout: rest, vars: engineVars(ctx), cwd: ctx.project.root });
    const at = out.out.indexOf('{"results"');
    let rows = [];
    try { rows = JSON.parse(out.out.slice(at, out.out.lastIndexOf("}") + 1)).results; } catch { /* said below */ }
    for (const one of list) {
      const row = rows.find((other) => other.id === one.id), late = row ? row.code === 124 : out.late, found = read(row?.summary);
      const why = late ? `the computer was too busy, the time for this test was over after ${Math.round(row?.wallSeconds ?? limit)} seconds` : out.err.trim().split("\n")[0] || `the test engine stopped with code ${out.code}`;
      if (late) found.duration = found.facts.at(-1)?.time ?? 0;
      else found.errors.push(...found.stopped); // there was time left, so the script itself is what never ended
      results.set(one.id, { id: one.id, code: row?.code ?? 1, wall: row?.wallSeconds, ...(row?.error ? { broken: row.error } : late || !row ? { broken: why, late, reached: found.duration } : {}), ...found });
    }
  };
  if (queue) {
    const open = [...together];
    let free = all; // lanes that will take a job at once
    await Promise.all(Array.from({ length: all }, async () => { for (let one = open.shift(); one; one = open.shift()) { free--; const left = (ends - Date.now()) / 1000 - 1 - (SHARE * Math.max(0, open.length - free)) / all; await play([one], Math.max(4, Math.floor(left)), ends); free++; } }));
  } else await Promise.all(Array.from({ length: lanes }, async () => { for (let list = groups.shift(); list; list = groups.shift()) await play(list, most, ends); }));
  await stuck(together, results, play, queue ? 8 : Math.max(12, Math.min(20, most)));
  for (const one of alone) {
    const out = await ctx.run(engine.path, ["record", ...one.args], { timeout: limit * 1000, vars: engineVars(ctx), cwd: ctx.project.root });
    results.set(one.id, { id: one.id, code: out.code, wall: out.seconds, ...(out.late ? { broken: "the recording took too long" } : out.code !== 0 ? { broken: out.err.trim().split("\n").slice(-2).join(" ") } : {}) });
  }
  return jobs.map((one) => results.get(one.id));
}
