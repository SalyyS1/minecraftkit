// Helpers of the tests tools-*: archives made in memory, a small web server that behaves badly on command, folders that vanish
// afterwards, the real command in a process of its own, and the smallest project it can work with.
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";
import { deflateRawSync, gzipSync } from "node:zlib";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { crc32 } from "../scripts/lib/core/unpack.mjs";

export const KIT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
export const sha = (data) => createHash("sha256").update(data).digest("hex");

// A folder with spaces and Vietnamese letters in its name, because real people have those.
export function room(t, name = "Nhà của Bé Ơi") {
  const folder = mkdtempSync(join(tmpdir(), `rbxkit ${name} `));
  t.after(() => rmSync(folder, { recursive: true, force: true, maxRetries: 10 }));
  return folder;
}

// files: [{ name, data, mode, store, maker, flags, crc, size, method }]
export function zip(files) {
  const parts = [], heads = [];
  let at = 0;
  for (const file of files) {
    const data = Buffer.from(file.data ?? ""), name = Buffer.from(file.name), method = file.method ?? (file.store ? 0 : 8);
    const packed = file.packed ?? (method === 0 ? data : deflateRawSync(data)), sum = file.crc ?? crc32(data), size = file.size ?? data.length;
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0); local.writeUInt16LE(20, 4); local.writeUInt16LE(file.flags ?? 0x800, 6); local.writeUInt16LE(method, 8);
    if (!file.later) local.writeUInt32LE(sum, 14), local.writeUInt32LE(packed.length, 18), local.writeUInt32LE(size, 22); // "later": sizes stand behind the data
    local.writeUInt16LE(name.length, 26);
    const tail = file.later ? Buffer.concat([Buffer.from([0x50, 0x4b, 7, 8]), Buffer.alloc(12)]) : Buffer.alloc(0);
    const head = Buffer.alloc(46);
    head.writeUInt32LE(0x02014b50, 0); head.writeUInt8(20, 4); head.writeUInt8(file.maker ?? 3, 5); head.writeUInt16LE(20, 6); head.writeUInt16LE(file.flags ?? 0x800, 8); head.writeUInt16LE(method, 10);
    head.writeUInt32LE(sum, 16); head.writeUInt32LE(packed.length, 20); head.writeUInt32LE(size, 24); head.writeUInt16LE(name.length, 28);
    head.writeUInt32LE((((file.mode ?? 0o100644) << 16) >>> 0), 38); head.writeUInt32LE(at, 42);
    parts.push(local, name, packed, tail); heads.push(head, name);
    at += 30 + name.length + packed.length + tail.length;
  }
  const list = Buffer.concat(heads), end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(files.length, 8); end.writeUInt16LE(files.length, 10); end.writeUInt32LE(list.length, 12); end.writeUInt32LE(at, 16);
  return Buffer.concat([...parts, list, end]);
}

// files: [{ name, data, mode, kind, link, pax, gnu }]
export function tarGz(files) {
  const parts = [];
  const add = (name, data, { mode = 0o644, kind = "0", link = "" } = {}) => {
    const head = Buffer.alloc(512);
    head.write(name.slice(0, 100), 0); head.write(mode.toString(8).padStart(7, "0"), 100); head.write("0000000", 108); head.write("0000000", 116);
    head.write(data.length.toString(8).padStart(11, "0"), 124); head.write("00000000000", 136); head.write("        ", 148); head.write(kind, 156); head.write(link, 157); head.write("ustar\0" + "00", 257);
    head.write(head.reduce((sum, byte) => sum + byte, 0).toString(8).padStart(6, "0") + "\0 ", 148);
    parts.push(head, data, Buffer.alloc((512 - (data.length % 512)) % 512));
  };
  for (const file of files) {
    const data = Buffer.from(file.data ?? "");
    if (file.pax) {
      const body = ` path=${file.name}\n`;
      let length = Buffer.byteLength(body) + 2;
      while (String(length).length + Buffer.byteLength(body) !== length) length = String(length).length + Buffer.byteLength(body);
      add("PaxHeader", Buffer.from(length + body), { kind: "x" });
    }
    if (file.gnu) add("././@LongLink", Buffer.from(file.name + "\0"), { kind: "L" });
    add(file.name, data, file);
  }
  return gzipSync(Buffer.concat([...parts, Buffer.alloc(1024)]));
}

// serve(t, (request, response, times) => …) -> { url, asked: [{ path, range }] }
export async function serve(t, answer) {
  const asked = [];
  const server = createServer((request, response) => {
    asked.push({ path: request.url, range: request.headers.range });
    answer(request, response, asked.filter((one) => one.path === request.url).length);
  });
  await new Promise((done) => server.listen(0, "127.0.0.1", done));
  t.after(() => { server.closeAllConnections(); server.close(); });
  return { url: `http://127.0.0.1:${server.address().port}`, asked };
}

// Sends a file like GitHub does: with ranges. cut: break the line after so many bytes of this answer.
export function send(request, response, data, { cut = Infinity, ranges = true } = {}) {
  const from = ranges ? Number(/bytes=(\d+)-/.exec(request.headers.range ?? "")?.[1] ?? 0) : 0;
  if (from >= data.length) return response.writeHead(416).end();
  const rest = data.subarray(from);
  response.writeHead(from > 0 ? 206 : 200, { "content-length": rest.length, ...(from > 0 ? { "content-range": `bytes ${from}-${data.length - 1}/${data.length}` } : {}) });
  if (rest.length <= cut) return response.end(rest);
  return response.write(rest.subarray(0, cut), () => setTimeout(() => response.destroy(), 5));
}

// Runs the real command in a process of its own, as a person or an assistant would.  -> { code, out, err, json }
export function rbx(folder, args, { vars = {}, text = false } = {}) {
  return new Promise((done) => {
    const child = spawn(process.execPath, [join(KIT, "scripts", "rbx.mjs"), ...args, ...(text ? [] : ["--json"])], { cwd: folder, env: Object.assign({}, process.env, vars), stdio: ["ignore", "pipe", "pipe"], windowsHide: true });
    let out = "", err = "";
    child.stdout.setEncoding("utf8").on("data", (part) => (out += part));
    child.stderr.setEncoding("utf8").on("data", (part) => (err += part));
    child.on("close", (code) => { let json = null; try { json = JSON.parse(out); } catch { /* text, or a crash */ } done({ code, out, err, json }); });
  });
}

const tools = makeContext({ folder: KIT, quiet: true }).tools;
// The reason to skip a test, or false: test("…", { skip: missing("lune", "rojo") }, …)
export const missing = (...names) => { const gone = names.filter((name) => !tools.find(name)); return gone.length > 0 ? `${gone.join(" and ")} ${gone.length === 1 ? "is" : "are"} not here` : false; };

const SMALL = {
  "rbxkit.json": '{ "name": "nha-nho", "title": "Nhà Nhỏ", "style": "none", "seed": 7, "kit": "1.0.0" }\n',
  "default.project.json": JSON.stringify({
    name: "Nhà Nhỏ", emitLegacyScripts: false,
    tree: {
      $className: "DataModel",
      Workspace: { $properties: { StreamingEnabled: true }, World: { $path: "gen/World.rbxm" } },
      Lighting: { $path: "gen/Lighting.model.json" },
      ReplicatedStorage: { $path: "src/ReplicatedStorage" },
      ServerScriptService: { $path: "src/ServerScriptService" },
    },
  }, null, 2) + "\n",
  ".luaurc": '{ "languageMode": "strict", "aliases": { "game": "./src" } }\n',
  "world/make.luau": `--!strict
local fs, roblox = require("@lune/fs"), require("@lune/roblox")
local Sizes = require("@game/ReplicatedStorage/Shared/Sizes")
local part = roblox.Instance.new("Part")
part.Name = "House"
part.Size = roblox.Vector3.new(Sizes.house, 10, 12)
part.Anchored = true
part.Material = roblox.Enum.Material.Wood
fs.writeFile("gen/World.rbxm", roblox.serializeModel({ part }))
print("world: 1 part")
`,
  "src/ReplicatedStorage/Shared/Sizes.luau": "--!strict\nreturn { house = 20 }\n",
  "src/ReplicatedStorage/Shared/Rules.luau": "--!strict\nlocal Rules = {}\nfunction Rules.price(level: number): number\n\treturn level * 10\nend\nreturn Rules\n",
  "src/ServerScriptService/Main.server.luau": '--!strict\nlocal Rules = require("@game/ReplicatedStorage/Shared/Rules")\nprint(Rules.price(2))\n',
};
// The smallest project rbx make can work with: one house, three scripts. It needs nothing of the world kit or the core.
export function smallProject(t, change = {}) {
  const root = join(room(t), "Nhà Nhỏ");
  for (const [file, text] of Object.entries({ ...SMALL, ...change })) {
    if (text === null) continue;
    mkdirSync(dirname(join(root, file)), { recursive: true });
    writeFileSync(join(root, file), text);
  }
  return root;
}
