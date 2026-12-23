// A stand-in for the server inside Roblox Studio: JSON lines over standard input and output, the tools of data/studio-tools.json with
// their fields and allowed values. Every call is compared with them, so a command of the kit that sends a wrong field fails here.
// It is not Studio: whether the real one behaves the same is only known after a try on Windows or a Mac.
// Settings come as JSON in the first argument: { studios, late, tools, start, errors, fall, jpeg, log, silent, old, busy }
import { appendFileSync, existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { createInterface } from "node:readline";

const settings = JSON.parse(process.argv[2] ?? "{}");
if (settings.dead) { process.stderr.write("StudioMCP: port 13469 is in use\n"); process.exit(3); }
const memory = JSON.parse(readFileSync(join(resolve(dirname(fileURLToPath(import.meta.url)), ".."), "data", "studio-tools.json"), "utf8"));
// The windows live in a file, because every command of the kit starts a new server.
const load = () => (settings.state && existsSync(settings.state) ? JSON.parse(readFileSync(settings.state, "utf8")) : { studios: settings.studios ?? [], playing: false, next: 10 });
const keep = (state) => settings.state && writeFileSync(settings.state, JSON.stringify(state));
const started = Date.now();
const PIXEL = "iVBORw0KGgoAAAANSUhEUgAAAAoAAAAKCAIAAAACUFjqAAAAFklEQVR4nGP8z8DAwMDAxMDAwMDAAAANHQEDasKb6QAAAABJRU5ErkJggg==";

const say = (message) => process.stdout.write(JSON.stringify(message) + "\n");
const tools = memory.tools.filter((tool) => !settings.gone?.includes(tool.name)).map((tool) => ({ name: tool.name, description: tool.does, inputSchema: { type: "object", properties: { ...Object.fromEntries(Object.entries(tool.give).map(([name, kind]) => [name, { type: kind.split(" ")[0] }])), ...(tool.studio ? { studio_id: { type: "string" } } : {}) }, required: [...Object.entries(tool.give).filter(([, kind]) => kind.endsWith("!")).map(([name]) => name), ...(tool.studio ? ["studio_id"] : [])] } }));
if (settings.fresh) tools.push({ name: settings.fresh, description: "Something new\nmore", inputSchema: { type: "object", properties: {}, required: [] } });

// Gives a sentence when the call does not have the recorded form.
function wrong(name, args) {
  const tool = memory.tools.find((one) => one.name === name);
  if (!tool || settings.gone?.includes(name)) return `Unknown tool: ${name}`;
  for (const [field, kind] of Object.entries(tool.give)) {
    const value = args[field], [type, rest] = kind.replace(" !", "").split(" ");
    if (value === undefined) { if (kind.endsWith("!")) return `missing required argument ${field}`; continue; }
    const real = Array.isArray(value) ? "array" : typeof value === "number" && type === "integer" && Number.isInteger(value) ? "integer" : typeof value;
    if (type !== "any" && real !== type) return `${field} must be ${type}, got ${real}`;
    if (rest && !rest.split("|").includes(value)) return `${field} must be one of ${rest}`;
  }
  for (const field of Object.keys(args)) if (!(field in tool.give) && field !== "studio_id") return `unexpected argument ${field}`;
  return tool.studio && !args.studio_id ? "missing required argument studio_id" : null;
}

const pack = (value) => `RBXKIT[${[...Buffer.from(JSON.stringify(value))].map((byte) => (/[a-zA-Z0-9]/.test(String.fromCharCode(byte)) ? String.fromCharCode(byte) : `%${byte.toString(16).toUpperCase().padStart(2, "0")}`)).join("")}]`;

function act(name, args) {
  const state = load(), text = (value, isError = false) => ({ content: [{ type: "text", text: typeof value === "string" ? value : JSON.stringify(value) }], isError });
  if (name === "list_roblox_studios") return text(settings.late && Date.now() - started < settings.late ? [] : state.studios);
  const one = state.studios.find((studio) => studio.id === args.studio_id);
  if (!one) return text(state.studios.length === 0 ? "No Roblox Studio instances are connected." : `Studio ${args.studio_id} is not connected.`, true);
  switch (name) {
    case "get_studio_state": return text({ playState: state.playing ? "Play" : "Edit", availableDataModels: state.playing ? ["Edit", "Server", "Client"] : ["Edit"] });
    case "start_stop_play":
      if (args.is_start && settings.start) return text(settings.start, true);
      state.playing = args.is_start, one.mode = args.is_start ? "Play" : "Edit", keep(state);
      return text("ok");
    case "close_place":
      if (settings.dirty) return text("The user did not answer the save prompt within 60 seconds.", true);
      Object.assign(one, { id: `studio-${state.next++}`, name: "Start page", state: "Place is not open" }), delete one.file, delete one.placeId, keep(state);
      return text({ status: "Closed" });
    case "open_place":
      if (one.file || one.placeId) return text("A place is already open. Call close_place first.", true);
      if (args.file_path && !existsSync(args.file_path)) return text(`File not found: ${args.file_path}`, true);
      Object.assign(one, { name: args.file_path ? args.file_path.split(/[\\/]/).pop() : `Place ${args.place_id}`, file: args.file_path, mode: "Edit" }), delete one.state, keep(state);
      return text({ status: "Opened" });
    case "save_place": return text(settings.busy ? { status: "Busy", message: "A playtest is running." } : one.file || one.placeId ? { status: "Saved", version: 12 } : { status: "NeedsUserAction", message: "never saved" });
    case "screen_capture":
      if (args.datamodel_type === "Client" && !state.playing) return text("The Client data model is not available.", true);
      if (settings.dark) return text("null");
      return { content: [{ type: "image", data: PIXEL.repeat(1), mimeType: settings.jpeg ? "image/jpeg" : "image/png" }] };
    case "execute_luau": {
      if (args.datamodel_type !== "Edit" && !state.playing) return text(`The ${args.datamodel_type} data model is not available.`, true);
      const lines = (settings.errors ?? []).map((line) => ({ kind: "error", text: line }));
      if (/GetTagged\("View"\)/.test(args.code)) return text(pack(settings.views ?? []));
      if (/character ~= nil/.test(args.code)) return text(pack({ player: true, character: !settings.nobody, seconds: 0.4 }));
      if (/GetLogHistory/.test(args.code)) return text(pack({ lines: args.datamodel_type === "Client" ? [] : lines, counts: { error: args.datamodel_type === "Client" ? 0 : lines.length, warning: 1 }, y: settings.fall ? -400 : 4, attributes: { Coins: 5 } }));
      if (/GetPlayers\(\)\[1\]/.test(args.code)) return text(pack({ y: 4, attributes: { Coins: 0 } }));
      return text("nil");
    }
    default: return text(`${name} done`);
  }
}

createInterface({ input: process.stdin }).on("line", (line) => {
  const message = JSON.parse(line);
  if (settings.log) appendFileSync(settings.log, line + "\n");
  if (message.id === undefined) return;
  if (settings.silent) return;
  if (message.method === "initialize") return say(settings.old ? { jsonrpc: "2.0", id: message.id, error: { code: -32601, message: "initialize is not known; supported: 2026-07-28" } } : { jsonrpc: "2.0", id: message.id, result: { protocolVersion: message.params.protocolVersion, capabilities: { tools: { listChanged: true } }, serverInfo: { name: "RobloxStudio", version: "1.0.0" } } });
  process.stdout.write("StudioMCP says something that is no JSON\n");
  say({ jsonrpc: "2.0", id: 9999, method: "ping" }); // a server may ask, too
  if (message.method === "tools/list") { const from = Number(message.params?.cursor ?? 0); return say({ jsonrpc: "2.0", id: message.id, result: { tools: tools.slice(from, from + 20), ...(from + 20 < tools.length ? { nextCursor: String(from + 20) } : {}) } }); }
  if (message.method === "tools/call") {
    const { name, arguments: args = {} } = message.params, bad = wrong(name, args);
    if (bad) { if (settings.log) appendFileSync(settings.log, JSON.stringify({ wrong: bad, name }) + "\n"); return say({ jsonrpc: "2.0", id: message.id, error: { code: -32602, message: bad } }); }
    return say({ jsonrpc: "2.0", id: message.id, result: act(name, args) });
  }
  return say({ jsonrpc: "2.0", id: message.id, error: { code: -32601, message: `unknown method ${message.method}` } });
});
