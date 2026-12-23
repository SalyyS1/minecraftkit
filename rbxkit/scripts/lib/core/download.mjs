// Fetches one file from the net and gives it back only when size and SHA-256 are the ones written in the kit.
// A break does no harm: what has arrived stays in FILE.part and the next try goes on from there. Slow lines have all the time
// they need; only a line on which nothing arrives any more is given up and opened again.
import { createHash } from "node:crypto";
import { createReadStream, existsSync, mkdirSync, openSync, closeSync, renameSync, rmSync, statSync, writeSync } from "node:fs";
import { dirname } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
import { patient } from "./files.mjs";
import { spoken } from "./start.mjs";

// kind: "sum" (another file than expected), "gone" (the address does not have it), "net" (no connection), "disk"
export class NoFile extends Error {
  constructor(kind, message, advice = "") { super(message); this.kind = kind; this.advice = advice; }
}

export const megabytes = (bytes) => (bytes < 95_000 ? `${Math.max(1, Math.round(bytes / 1000))} KB` : `${(bytes / 1_000_000).toFixed(1)} MB`);

export async function sha256(path) {
  const sum = createHash("sha256");
  for await (const part of createReadStream(path)) sum.update(part);
  return sum.digest("hex");
}

const sizeOf = (path) => { try { return statSync(path).size; } catch { return 0; } };
const reason = (error) => error?.cause?.code ?? error?.code ?? error?.cause?.message ?? error?.message ?? String(error);
const DISK = { ENOSPC: "The disk is full.", EACCES: "This folder may not be written to.", EPERM: "This folder may not be written to.", EROFS: "This disk can only be read." };

// One connection. Adds to `part` and says how it ended: "done", "again" (go on from here) or throws NoFile.
async function once({ url, size, part, stall, progress, name }) {
  let have = sizeOf(part);
  if (have > size) rmSync(part), (have = 0);
  if (have === size) return "done";
  const stop = new AbortController();
  let clock = setTimeout(() => stop.abort(), stall);
  const alive = () => (clearTimeout(clock), (clock = setTimeout(() => stop.abort(), stall)));
  let out;
  try {
    const headers = { "user-agent": "rbxkit", "accept-encoding": "identity" };
    if (have > 0) headers.range = `bytes=${have}-`;
    const reply = await fetch(url, { headers, redirect: "follow", signal: stop.signal });
    alive();
    if (new URL(url).protocol === "https:" && new URL(reply.url).protocol !== "https:") throw new NoFile("sum", `${name}: the address leads to a page without protection. Nothing was loaded.`);
    if (reply.status === 416) return rmSync(part, { force: true }), "again";
    if (reply.status === 404 || reply.status === 410) throw new NoFile("gone", `${name} is no longer at its address (${url}).`, spoken("This version of RBXKit is too old for it. Bring the kit up to date: npx rbxkit@latest"));
    if (!reply.ok) {
      const wait = Number(reply.headers.get("retry-after"));
      return { again: `the server answered ${reply.status}`, wait: wait > 0 ? Math.min(wait, 60) * 1000 : 0 };
    }
    const from = reply.status === 206 ? Number(/^bytes (\d+)-/.exec(reply.headers.get("content-range") ?? "")?.[1] ?? -1) : 0;
    if (from !== have && from !== 0) return rmSync(part, { force: true }), "again"; // the server went on somewhere else
    if (from === 0) have = 0;
    out = openSync(part, from === 0 ? "w" : "a");
    for await (const piece of reply.body) {
      alive();
      have += piece.length;
      if (have > size) throw new NoFile("sum", `${name} is larger than the file the kit knows (${megabytes(size)}). It was thrown away.`, "Something on the way sends another file: a login page of the network, a filter or an attack. Try another network.");
      writeSync(out, piece);
      progress(have);
    }
    return have === size ? "done" : { again: "the connection ended early" };
  } catch (error) {
    if (error instanceof NoFile) throw error;
    if (DISK[error.code]) throw new NoFile("disk", `${DISK[error.code]} (${part})`, error.code === "ENOSPC" ? "Make room and run the same command again. It goes on where it stopped." : "");
    return { again: stop.signal.aborted ? "nothing arrived any more" : `no connection (${reason(error)})` };
  } finally {
    clearTimeout(clock);
    if (out !== undefined) closeSync(out);
  }
}

export async function download({ url, size, sha256: sum, to, name = to, say = () => {}, tries = 6, stall = 30_000, pause = 1000, tell = 10_000 }) {
  if (existsSync(to)) {
    if (sizeOf(to) === size && (await sha256(to)) === sum) return to;
    rmSync(to, { force: true });
  }
  mkdirSync(dirname(to), { recursive: true });
  const part = `${to}.part`;
  let fresh = sizeOf(part) === 0, last = "", told = Date.now();
  const progress = (have) => {
    if (Date.now() - told < tell) return;
    told = Date.now();
    say(`${name}: ${megabytes(have)} of ${megabytes(size)} are here.`);
  };
  for (let left = tries; left > 0; ) {
    const before = sizeOf(part);
    const end = await once({ url, size, part, stall, progress, name });
    if (end === "done") {
      const got = await sha256(part);
      if (got === sum) return patient(() => renameSync(part, to)), to;
      rmSync(part, { force: true });
      // Two halves of two different answers can be glued together after a break: one clean try from the start settles it.
      if (!fresh) { fresh = true; continue; }
      throw new NoFile("sum", `${name} is not the file the kit expects: its checksum is wrong. It was deleted, nothing of it was started.`, `Address: ${url}\nExpected SHA-256 ${sum}\nReceived SHA-256 ${got}\nTry another network. When it stays like this, do not install the file by hand: report it to the makers of RBXKit.`);
    }
    if (end === "again") { left--; continue; }
    if (sizeOf(part) > before) { left = tries; fresh = false; } else left--;
    last = end.again;
    if (left > 0) await sleep(end.wait || pause * 2 ** (tries - left));
  }
  const have = sizeOf(part), proxy = process.env.HTTPS_PROXY ?? process.env.https_proxy;
  throw new NoFile("net", `${name} could not be loaded: ${last}.`, `${have > 0 ? `${megabytes(have)} of ${megabytes(size)} are here and stay. ` : ""}Check the internet connection and run the same command again.${proxy ? " This computer uses a proxy: set NODE_USE_ENV_PROXY=1 before the command, so that Node uses it too." : ""}`);
}
