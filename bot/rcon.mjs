/**
 * Minimal Source RCON client for a server on this machine.
 * Minecraft closes the connection when two packets arrive in one read, so the next packet is only sent after a reply.
 * It splits replies at 4096 bytes; after a full packet an empty marker request shows where the reply ends.
 */
import net from "node:net";

export async function openRcon({ host = "127.0.0.1", port, password, timeoutMs = 10000 }) {
  const socket = net.connect({ host, port });
  let buffer = Buffer.alloc(0);
  let nextId = 1;
  const waiting = new Map();
  const failAll = (error) => { for (const w of waiting.values()) w.reject(error); waiting.clear(); };
  await new Promise((resolve, reject) => {
    socket.once("connect", resolve);
    socket.once("error", (e) => reject(new Error(`RCON ${host}:${port}: ${e.code || e.message}. Is enable-rcon=true and rcon.port correct?`)));
  });
  socket.on("error", failAll);
  socket.on("close", () => failAll(new Error("RCON connection closed")));
  socket.on("data", (chunk) => {
    buffer = Buffer.concat([buffer, chunk]);
    while (buffer.length >= 4 && buffer.length >= buffer.readInt32LE(0) + 4) {
      const size = buffer.readInt32LE(0);
      const id = buffer.readInt32LE(4);
      const body = buffer.toString("utf8", 12, size + 2);
      buffer = buffer.subarray(size + 4);
      if (id === -1) { failAll(new Error("RCON password rejected")); continue; }
      const w = waiting.get(id);
      if (!w) { waiting.get(id - 1)?.finish(); continue; } // answer to the marker
      w.text += body;
      if (size - 10 < 4096) w.finish();
      else if (!w.marked) { w.marked = true; send(id + 1, 100, ""); }
    }
  });
  const send = (id, type, body) => {
    const text = Buffer.from(body, "utf8");
    const packet = Buffer.alloc(text.length + 14);
    packet.writeInt32LE(text.length + 10, 0);
    packet.writeInt32LE(id, 4);
    packet.writeInt32LE(type, 8);
    text.copy(packet, 12);
    socket.write(packet);
  };
  const request = (type, body, auth = false) => new Promise((resolve, reject) => {
    const id = nextId;
    nextId += 2;
    const timer = setTimeout(() => { waiting.delete(id); reject(new Error(`No RCON reply within ${timeoutMs} ms to: ${auth ? "login" : body}`)); }, timeoutMs);
    const done = (fn) => (value) => { clearTimeout(timer); waiting.delete(id); fn(value); };
    const entry = { text: "", marked: false, reject: done(reject) };
    entry.finish = () => done(resolve)(entry.text);
    waiting.set(id, entry);
    send(id, type, body);
  });
  try { await request(3, password, true); } catch (e) { socket.destroy(); throw e; }
  let queue = Promise.resolve();
  const run = (command) => {
    const answer = queue.then(() => request(2, command.replace(/^\//, "")));
    queue = answer.catch(() => {});
    return answer;
  };
  return { run, close: () => socket.end() };
}
