// An MCP server over standard input and output, in plain Node: one JSON message per line. It speaks both ages of the protocol:
//   2026-07-28   every request names its version in _meta, nothing is agreed beforehand       https://modelcontextprotocol.io/specification/2026-07-28
//   until 2025   the client says "initialize" first, everything after it follows that version https://modelcontextprotocol.io/specification/2025-11-25
import { StringDecoder } from "node:string_decoder";

export const MODERN = ["2026-07-28"], LEGACY = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];
const META = "io.modelcontextprotocol/", LONGEST = 10_000_000; // letters of one message
const HOUR = 3600_000;

class Wrong extends Error { constructor(code, message, data) { super(message); this.code = code; this.data = data; } }

// call(name, args, { signal, tell }) -> tool result; throws Wrong-like errors with code for the protocol, everything else is a fault.
export function makeServer({ info, instructions, tools, call }) {
  const running = new Map(); // id of the request -> AbortController
  const capabilities = { tools: {} };

  async function answer({ method, params = {}, id }, send) {
    const meta = params._meta ?? {}, version = meta[`${META}protocolVersion`], modern = version !== undefined;
    // Results carry the marks of the new protocol only when the request came in the new way.
    const wrap = (result, cache) => (modern ? { resultType: "complete", ...result, ...(cache ? { ttlMs: HOUR, cacheScope: "public" } : {}), _meta: { [`${META}serverInfo`]: info } } : result);
    if (modern) {
      if (!MODERN.includes(version)) throw new Wrong(-32022, "Unsupported protocol version", { supported: [...MODERN, ...LEGACY], requested: String(version) });
      if (!meta[`${META}clientCapabilities`] || typeof meta[`${META}clientCapabilities`] !== "object") throw new Wrong(-32602, `The request lacks ${META}clientCapabilities in _meta.`);
    }
    switch (method) {
      case "initialize": {
        const wanted = params.protocolVersion;
        return { protocolVersion: LEGACY.includes(wanted) ? wanted : LEGACY[0], capabilities, serverInfo: info, instructions };
      }
      case "server/discover":
        if (!modern) throw new Wrong(-32602, `The request lacks ${META}protocolVersion in _meta.`);
        return wrap({ supportedVersions: [...MODERN, ...LEGACY], capabilities, instructions }, true);
      case "ping": return {};
      case "tools/list": return wrap({ tools }, true);
      case "tools/call": {
        if (typeof params.name !== "string" || !tools.some((tool) => tool.name === params.name)) throw new Wrong(-32602, `Unknown tool: ${params.name}`);
        const given = params.arguments ?? {};
        if (typeof given !== "object" || Array.isArray(given)) throw new Wrong(-32602, "The arguments of a tool have to be an object.");
        const stop = new AbortController(), token = meta.progressToken, began = Date.now();
        running.set(id, stop);
        // Long work reports every few seconds, so that the client does not give up.
        const clock = token === undefined ? null : setInterval(() => { const seconds = Math.round((Date.now() - began) / 1000); send({ jsonrpc: "2.0", method: "notifications/progress", params: { progressToken: token, progress: seconds, message: `${params.name}: ${seconds} seconds` } }); }, 5000);
        try {
          const result = await call(params.name, given, { signal: stop.signal });
          return stop.signal.aborted ? null : wrap(result);
        } finally { clearInterval(clock); running.delete(id); }
      }
      default: throw new Wrong(-32601, `Method not found: ${method}`);
    }
  }

  // Takes one message and sends what belongs to it. Never throws.
  async function handle(message, send) {
    const isId = (id) => typeof id === "string" || Number.isInteger(id);
    if (!message || typeof message !== "object" || Array.isArray(message) || message.jsonrpc !== "2.0") return send({ jsonrpc: "2.0", ...(isId(message?.id) ? { id: message.id } : {}), error: { code: -32600, message: "This is not a single JSON-RPC 2.0 message." } });
    if (typeof message.method !== "string") return; // an answer to a question this server never asks
    if (!("id" in message)) {
      if (message.method === "notifications/cancelled") running.get(message.params?.requestId)?.abort();
      return;
    }
    const { id } = message;
    if (!isId(id)) return send({ jsonrpc: "2.0", error: { code: -32600, message: "The id has to be a text or a whole number." } });
    if (running.has(id)) return send({ jsonrpc: "2.0", id, error: { code: -32600, message: "A request with this id is still running." } });
    try {
      const result = await answer(message, send);
      if (result !== null) send({ jsonrpc: "2.0", id, result });
    } catch (error) {
      send({ jsonrpc: "2.0", id, error: error instanceof Wrong ? { code: error.code, message: error.message, ...(error.data ? { data: error.data } : {}) } : { code: -32603, message: `RBXKit itself has a fault: ${error?.message ?? error}` } });
    }
  }
  return { handle, stopAll: () => { for (const stop of running.values()) stop.abort(); } };
}

// Reads messages line by line until the client closes the line. Letters of several bytes may be cut anywhere.
export function serve(server, { input = process.stdin, output = process.stdout } = {}) {
  let open = true;
  const send = (message) => { if (open) output.write(`${JSON.stringify(message)}\n`); };
  output.on("error", () => (open = false)); // the client is gone
  return new Promise((done) => {
    const decoder = new StringDecoder("utf8");
    let rest = "";
    const take = (line) => {
      if (line.trim() === "") return;
      let message;
      try { message = JSON.parse(line); } catch { return send({ jsonrpc: "2.0", error: { code: -32700, message: "This line is not valid JSON." } }); }
      server.handle(message, send);
    };
    input.on("data", (part) => {
      const lines = (rest + decoder.write(part)).split("\n");
      rest = lines.pop();
      for (const line of lines) take(line);
      if (rest.length > LONGEST) { rest = ""; send({ jsonrpc: "2.0", error: { code: -32600, message: "This message is too long." } }); }
    });
    const finish = () => { open = false; server.stopAll(); done(); };
    input.on("end", finish);
    input.on("close", finish);
    input.on("error", finish);
  });
}
