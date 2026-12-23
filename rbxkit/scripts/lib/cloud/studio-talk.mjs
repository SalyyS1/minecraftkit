// Talks to the server that is built into Roblox Studio (MCP, JSON lines over standard input and output). Standard library only.
// So the commands of the kit reach an open Studio even when the assistant itself is not connected yet.
//   const talk = await openTalk(ctx)            starts the server program of Studio and shakes hands
//   await talk.tools()                          the live list, every time anew
//   await talk.studios()                        [{ id, name, mode, file, placeId, … }]
//   await talk.call("screen_capture", { … })    -> { ok, text, pictures: [{ data, type }] }
//   talk.close()
// Start command and switch: https://create.roblox.com/docs/studio/mcp (page of 18 December 2026).
// Never tried with a real Studio by the makers of the kit; the names of the tools were compared with a list recorded on 20 December 2026.
import { spawn } from "node:child_process";
import { dirname } from "node:path";
import { env } from "node:process";
import { setTimeout as sleep } from "node:timers/promises";
import { findStudio } from "../core/studio.mjs";

const VERSION = "2025-06-18";
const NOBODY = /No Roblox Studio instances are connected|Unable to reach Roblox Studio/i;

// The ways to start the server, best first. For tests RBXKIT_STUDIO_MCP names another program as a JSON list.
export function startWays(studio = findStudio(), platform = process.platform) {
  if (env.RBXKIT_STUDIO_MCP) { const [program, ...args] = JSON.parse(env.RBXKIT_STUDIO_MCP); return [{ program, args }]; }
  const ways = [];
  if (platform === "win32") {
    // mcp.bat has to run from its own folder. It was reported to stop at a space in the path, so the program itself is the second way.
    if (studio.start) ways.push({ program: "cmd.exe", args: ["/d", "/c", ".\\mcp.bat"], cwd: dirname(studio.start) });
    if (studio.server) ways[/\s/.test(studio.server) ? "unshift" : "push"]({ program: studio.server, args: [] });
  } else if (studio.server) ways.push({ program: studio.server, args: [] });
  return ways;
}

class Line {
  constructor({ program, args, cwd }) {
    this.child = spawn(program, args, { cwd, stdio: ["pipe", "pipe", "pipe"], windowsHide: true });
    this.waiting = new Map();
    this.next = 1;
    this.said = "";
    let rest = "";
    this.child.stdout.setEncoding("utf8");
    this.child.stdout.on("data", (part) => {
      const lines = (rest + part).split("\n");
      rest = lines.pop();
      for (const line of lines) if (line.trim()) this.hear(line);
    });
    this.child.stderr.setEncoding("utf8");
    this.child.stderr.on("data", (part) => { this.said = (this.said + part).slice(-2000); });
    this.child.stdin.on("error", () => {});
    this.child.on("error", (error) => this.end(error.message));
    this.child.on("close", (code) => this.end(`the server ended (${code})`));
  }
  hear(line) {
    let message;
    try { message = JSON.parse(line); } catch { return; } // a program may print other things
    if (message.method && message.id !== undefined) { // the server asks something of us
      this.write(message.method === "ping" ? { jsonrpc: "2.0", id: message.id, result: {} } : { jsonrpc: "2.0", id: message.id, error: { code: -32601, message: "not supported" } });
      return;
    }
    const one = this.waiting.get(message.id);
    if (!one) return;
    this.waiting.delete(message.id);
    clearTimeout(one.clock);
    if (message.error) one.no(Object.assign(new Error(message.error.message ?? "refused"), { code: message.error.code, data: message.error.data }));
    else one.yes(message.result ?? {});
  }
  write(message) { if (!this.closed) this.child.stdin.write(JSON.stringify(message) + "\n"); }
  ask(method, params, timeout) {
    return new Promise((yes, no) => {
      if (this.closed) return no(new Error(this.closed));
      const id = this.next++, clock = setTimeout(() => { this.waiting.delete(id); no(Object.assign(new Error(`no answer to ${method} in ${Math.round(timeout / 1000)} s`), { late: true })); }, timeout);
      this.waiting.set(id, { yes, no, clock });
      this.write({ jsonrpc: "2.0", id, method, params });
    });
  }
  end(why) {
    if (this.closed) return;
    this.closed = why;
    for (const one of this.waiting.values()) clearTimeout(one.clock), one.no(new Error(why));
    this.waiting.clear();
  }
  close() { this.child.stdin.end(); const child = this.child, clock = setTimeout(() => child.kill(), 1500); child.on("close", () => clearTimeout(clock)); clock.unref?.(); child.unref?.(); }
}

// Gives a talk, or throws an error with .step: "program" (no way to start), "start" (it does not start), "old" (it speaks another language).
export async function openTalk(ctx, { ways = startWays(), patience = Number(env.RBXKIT_STUDIO_PATIENCE || 12_000) } = {}) {
  if (ways.length === 0) throw Object.assign(new Error("the server program of Studio was not found"), { step: "program" });
  let line, server, trouble;
  for (const way of ways) {
    line = new Line(way);
    try {
      server = await line.ask("initialize", { protocolVersion: VERSION, capabilities: {}, clientInfo: { name: "rbxkit", version: ctx.kit.version } }, 20_000);
      line.write({ jsonrpc: "2.0", method: "notifications/initialized" });
      break;
    } catch (error) {
      trouble = Object.assign(new Error(`${error.message}${line.said ? `; it said: ${line.said.trim().split("\n").pop().slice(0, 200)}` : ""}`), { step: error.code !== undefined ? "old" : "start" });
      line.close();
      server = null;
    }
  }
  if (!server) throw trouble;

  const raw = async (name, args, timeout = 120_000) => {
    let result;
    try { result = await line.ask("tools/call", { name, arguments: args }, timeout); }
    catch (error) { return { ok: false, text: error.message, pictures: [], late: error.late }; }
    const content = result.content ?? [];
    return { ok: !result.isError, text: content.filter((one) => one.type === "text").map((one) => one.text).join("\n"), pictures: content.filter((one) => one.type === "image").map((one) => ({ data: Buffer.from(one.data, "base64"), type: one.mimeType ?? "" })) };
  };
  const talk = {
    server: server.serverInfo ?? {}, chosen: null,
    async tools() {
      const list = [];
      for (let cursor; ; ) {
        const page = await line.ask("tools/list", cursor ? { cursor } : {}, 30_000);
        list.push(...(page.tools ?? []));
        cursor = page.nextCursor;
        if (!cursor) return list;
      }
    },
    // A freshly started server needs some seconds until the open windows have found it. An empty list is asked again for a while.
    async studios({ wait = patience } = {}) {
      for (const start = Date.now(); ; await sleep(Math.min(1500, wait / 8))) {
        const { text } = await raw("list_roblox_studios", {}, 30_000);
        let list = [];
        try { const all = JSON.parse(text); list = Array.isArray(all) ? all : all.studios ?? []; } catch { /* a sentence instead of a list */ }
        if (list.length > 0 || Date.now() - start >= wait) return list.map((one) => ({ ...one, id: String(one.id ?? one.studio_id), name: one.name ?? "" }));
      }
    },
    async call(name, args = {}, { timeout } = {}) {
      const give = name === "list_roblox_studios" ? args : { ...args, studio_id: args.studio_id ?? talk.chosen };
      // When another program held the line and ends, Studio needs some seconds to come back.
      for (const start = Date.now(); ; await sleep(Math.min(2000, patience / 6))) {
        const answer = await raw(name, give, timeout);
        if (answer.ok || !NOBODY.test(answer.text) || Date.now() - start > patience * 2) return answer;
      }
    },
    close: () => line.close(),
  };
  return talk;
}

// Which window is meant: the one with the place of this project, else the only one, else nobody knows.
export function chooseStudio(list, project) {
  const plain = (path) => String(path ?? "").replaceAll("\\", "/").toLowerCase();
  if (project) {
    const place = plain(project.place), base = place.split("/").pop();
    const mine = list.filter((one) => one.file && (plain(one.file) === place || plain(one.file).split("/").pop() === base));
    if (mine.length === 1) return { one: mine[0], mine: true };
    const numbers = Object.values(project.config.roblox ?? {}).map((game) => String(game.place));
    const known = list.filter((one) => one.placeId && numbers.includes(String(one.placeId)));
    if (known.length === 1) return { one: known[0], mine: true };
  }
  return list.length === 1 ? { one: list[0], mine: false } : { one: null, mine: false };
}

// Values travel as %XX, so that neither Luau nor the server can bend quotes or line ends.
export const LUAU_PACK = `local function pack(value)
	local text = game:GetService("HttpService"):JSONEncode(value)
	return "RBXKIT[" .. string.gsub(text, "[^%w]", function(letter) return string.format("%%%02X", string.byte(letter)) end) .. "]"
end
`;
export function unpack(text) {
  const found = /RBXKIT\[([\w%]*)\]/.exec(text);
  if (!found) return null;
  try { return JSON.parse(decodeURIComponent(found[1])); } catch { return null; }
}
