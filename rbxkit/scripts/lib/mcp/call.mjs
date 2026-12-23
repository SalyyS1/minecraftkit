// Runs one command of the kit as a program of its own and gives its answer: the JSON line of --json, and the pictures it names.
// A command of its own process can be stopped at any time, and nothing it prints gets between the messages of the server.
import { spawn } from "node:child_process";
import { existsSync, readFileSync, statSync } from "node:fs";
import { extname, isAbsolute, join } from "node:path";
import { fileURLToPath } from "node:url";
import { findProject } from "../core/context.mjs";

const RBX = fileURLToPath(new URL("../../rbx.mjs", import.meta.url));
const TEXT = 60_000; // letters of an answer; more only fills the memory of the assistant
const PICTURES = 900_000; // letters of all pictures together: Claude Desktop refuses answers over about one megabyte
const KINDS = { ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif" };

// Ends a program with everything it started.
export function end(child) {
  if (child.exitCode !== null || child.signalCode !== null) return;
  if (process.platform === "win32") { spawn("taskkill", ["/pid", String(child.pid), "/T", "/F"], { stdio: "ignore", windowsHide: true }).on("error", () => child.kill()); return; }
  const kill = (signal) => { try { process.kill(-child.pid, signal); } catch { child.kill(signal); } };
  kill("SIGTERM");
  setTimeout(() => { if (child.exitCode === null && child.signalCode === null) kill("SIGKILL"); }, 3000).unref();
}

const firstJson = (text) => { for (const line of text.split("\n")) if (line.startsWith("{")) { try { return JSON.parse(line); } catch { /* not complete yet */ } } return null; };

// -> { child, done }: done gives { code, answer, err, open }. open: the command has answered and goes on, like a page in the browser.
export function start(args, folder, { most = 15 * 60_000, linger = 1500, program = RBX } = {}) {
  const child = spawn(process.execPath, [program, ...args, "--json"], { cwd: folder, stdio: ["ignore", "pipe", "pipe"], windowsHide: true, detached: process.platform !== "win32" });
  const done = new Promise((finish) => {
    let out = "", err = "", settled = false, wait = null;
    const give = (value) => { if (settled) return; settled = true; clearTimeout(clock); clearTimeout(wait); finish({ answer: firstJson(out), err, ...value }); };
    const clock = setTimeout(() => { end(child); give({ code: 124, late: true }); }, most);
    child.stdout.setEncoding("utf8").on("data", (part) => { out += part; if (wait === null && firstJson(out)) wait = setTimeout(() => give({ code: 0, open: true }), linger); });
    child.stderr.setEncoding("utf8").on("data", (part) => { err = (err + part).slice(-4000); });
    child.on("error", (error) => give({ code: 1, err: error.message }));
    child.on("close", (code) => give({ code: code ?? 1 }));
  });
  return { child, done };
}

// Shortens the longest lists of an answer until it fits, and says so.
export function fit(answer, most = TEXT) {
  let text = JSON.stringify(answer);
  if (text.length <= most) return answer;
  const copy = JSON.parse(text), cut = new Map();
  for (let round = 0; round < 200 && text.length > most; round++) {
    let best = null;
    const go = (value, path) => {
      if (Array.isArray(value) && value.length > 3) { const size = JSON.stringify(value).length; if (!best || size > best.size) best = { value, path, size }; }
      if (value && typeof value === "object") for (const [key, one] of Object.entries(value)) go(one, path ? `${path}.${key}` : key);
    };
    go(copy, "");
    if (!best) break;
    if (!cut.has(best.path)) cut.set(best.path, best.value.length);
    best.value.length = Math.max(3, Math.floor(best.value.length * 0.7));
    text = JSON.stringify(copy);
  }
  if (text.length > most) return { ok: answer.ok, shortened: "The answer was too long to be shown.", start: text.slice(0, most / 2) };
  copy.shortened = [...cut].map(([path, count]) => `${path}: only the first ones of ${count}`).join("; ");
  return copy;
}

// Paths of pictures anywhere in an answer, in their order.
function picturesIn(answer, roots) {
  const found = [];
  const go = (value) => {
    if (typeof value === "string") {
      if (!KINDS[extname(value).toLowerCase()] || value.length > 500) return;
      const path = isAbsolute(value) ? value : roots.map((root) => join(root, value)).find((one) => existsSync(one));
      if (path && existsSync(path) && !found.includes(path)) found.push(path);
    } else if (value && typeof value === "object") for (const one of Object.values(value)) go(one);
  };
  go(answer);
  return found;
}

// A picture that is too large becomes a smaller JPEG. null when that is not possible.
async function smaller(path, most) {
  if (extname(path).toLowerCase() !== ".png") return null;
  try {
    const { readPng, jpeg } = await import("../look/files.mjs");
    let image = readPng(path);
    for (let round = 0; round < 6; round++) {
      const data = jpeg(image, round === 0 ? 85 : 78);
      if (data.length * 4 / 3 <= most) return data;
      image = half(image);
    }
  } catch { /* the kind of PNG is unknown, or this version of the kit has no picture code */ }
  return null;
}
function half({ w, h, rgb }) {
  const W = Math.max(1, Math.floor(w / 2)), H = Math.max(1, Math.floor(h / 2)), out = new Uint8Array(W * H * 3);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) for (let c = 0; c < 3; c++) {
    const at = (y * 2 * w + x * 2) * 3 + c;
    out[(y * W + x) * 3 + c] = (rgb[at] + rgb[at + 3] + rgb[at + w * 3] + rgb[at + w * 3 + 3]) >> 2;
  }
  return { w: W, h: H, rgb: out };
}

// The answer of a tool: text, structured value, pictures.
export async function resultOf(command, folder, { code, answer, err, late, open }, { may = () => true, kit = "" } = {}) {
  if (late) return failed(`rbx ${command} did not end after 15 minutes and was stopped.`);
  if (!answer) return failed(`rbx ${command} gave no answer (exit code ${code}).${err ? `\n${err.trim()}` : ""}`);
  const shown = fit(answer), content = [{ type: "text", text: JSON.stringify(shown) }];
  // Pictures come out of the game or out of the kit, never from somewhere else.
  const paths = picturesIn(answer, [folder, findProject(folder) ?? folder]).filter((path) => may(path) || (kit && path.startsWith(kit)));
  let left = PICTURES;
  const without = [];
  for (const [i, path] of paths.entries()) {
    const share = left / Math.min(paths.length - i, 4), kind = KINDS[extname(path).toLowerCase()];
    const whole = statSync(path).size * 4 / 3 <= Math.max(share, 150_000) && statSync(path).size * 4 / 3 <= left ? readFileSync(path) : null, data = whole ?? (share > 20_000 ? await smaller(path, share) : null);
    if (!data || data.length * 4 / 3 > left) { without.push(path); continue; }
    const text = data.toString("base64");
    left -= text.length;
    content.push({ type: "image", data: text, mimeType: whole ? kind : "image/jpeg" });
  }
  if (without.length > 0) content.push({ type: "text", text: `Not shown because the answer would be too large: ${without.slice(0, 20).join(", ")}` });
  if (open) content.push({ type: "text", text: `rbx ${command} goes on running until this server ends or the tool is called again.` });
  return { content, structuredContent: shown, isError: code !== 0 && typeof answer.error === "string" };
}

export const failed = (text) => ({ content: [{ type: "text", text }], isError: true });
