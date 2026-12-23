// The downloader and the unpacker against a small server on this computer: breaks, slow lines, wrong files, nasty archives.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { randomBytes } from "node:crypto";
import { join } from "node:path";
import { test } from "node:test";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { NoFile, download } from "../scripts/lib/core/download.mjs";
import { BadArchive, readArchive, unpack } from "../scripts/lib/core/unpack.mjs";
import { systemOf } from "../scripts/lib/core/tools.mjs";
import { room, send, serve, sha, tarGz, zip } from "./tools-lib.mjs";

const big = randomBytes(400_000);
const quick = { pause: 5, stall: 30_000, tell: 0 }; // patience for a busy computer; only the test about silent lines has little

test("a file comes in one piece and a second call does not load it again", async (t) => {
  const home = room(t), net = await serve(t, (q, a) => send(q, a, big));
  const order = { url: net.url + "/a.zip", size: big.length, sha256: sha(big), to: join(home, "tải về", "a b.zip"), ...quick };
  await download(order);
  assert.deepEqual(readFileSync(order.to), big);
  await download(order);
  assert.equal(net.asked.length, 1);
});

test("after breaks it goes on where it stopped", async (t) => {
  const home = room(t), net = await serve(t, (q, a) => send(q, a, big, { cut: 90_000 }));
  const said = [];
  await download({ url: net.url + "/a", size: big.length, sha256: sha(big), to: join(home, "a"), say: (line) => said.push(line), ...quick, tries: 2 });
  assert.deepEqual(readFileSync(join(home, "a")), big);
  assert.ok(net.asked.length >= 5, `asked ${net.asked.length} times`);
  assert.equal(net.asked[1].range, "bytes=90000-");
  assert.ok(said.some((line) => /of 0\.4 MB are here/.test(line)), said.join("\n"));
});

test("a stopped program goes on the next time", async (t) => {
  const home = room(t);
  let open = false;
  const net = await serve(t, (q, a) => (open ? send(q, a, big) : send(q, a, big, { cut: 150_000 })));
  const order = { url: net.url + "/a", size: big.length, sha256: sha(big), to: join(home, "a"), ...quick, tries: 1 };
  writeFileSync(join(home, "a.part"), big.subarray(0, 123_000));
  open = true;
  await download(order);
  assert.equal(net.asked[0].range, "bytes=123000-");
  assert.deepEqual(readFileSync(order.to), big);
});

test("a server without ranges starts from the beginning", async (t) => {
  const home = room(t), net = await serve(t, (q, a, times) => send(q, a, big, { ranges: false, cut: times === 1 ? 200_000 : Infinity }));
  await download({ url: net.url + "/a", size: big.length, sha256: sha(big), to: join(home, "a"), ...quick });
  assert.deepEqual(readFileSync(join(home, "a")), big);
});

test("a line on which nothing arrives any more is opened again, a slow one is not cut", async (t) => {
  const home = room(t), small = big.subarray(0, 60_000);
  const net = await serve(t, async (q, a, times) => {
    if (times === 1) { a.writeHead(200, { "content-length": small.length }); a.write(small.subarray(0, 10_000)); return; } // hangs
    const from = Number(/bytes=(\d+)-/.exec(q.headers.range)[1]);
    a.writeHead(206, { "content-range": `bytes ${from}-${small.length - 1}/${small.length}` });
    for (let at = from; at < small.length; at += 5000) { a.write(small.subarray(at, at + 5000)); await new Promise((done) => setTimeout(done, 250)); } // 2.5 s in all, longer than the patience of 2 s with silence
    a.end();
  });
  await download({ url: net.url + "/a", size: small.length, sha256: sha(small), to: join(home, "a"), ...quick, stall: 2000 });
  assert.equal(net.asked.length, 2);
});

test("server trouble passes, a missing address stops at once", async (t) => {
  const home = room(t), net = await serve(t, (q, a, times) => (q.url === "/gone" ? a.writeHead(404).end("no") : times < 3 ? a.writeHead(503).end("busy") : send(q, a, big)));
  await download({ url: net.url + "/a", size: big.length, sha256: sha(big), to: join(home, "a"), ...quick });
  await assert.rejects(download({ url: net.url + "/gone", size: 5, sha256: "x", to: join(home, "b"), name: "Rojo", ...quick }), (error) => error instanceof NoFile && error.kind === "gone" && /Rojo is no longer/.test(error.message));
  assert.equal(net.asked.filter((one) => one.path === "/gone").length, 1);
});

test("a wrong checksum stops, says so and leaves nothing behind", async (t) => {
  const home = room(t), net = await serve(t, (q, a) => send(q, a, big));
  await assert.rejects(download({ url: net.url + "/a", size: big.length, sha256: sha("something else"), to: join(home, "a"), name: "Rojo", ...quick }), (error) => error.kind === "sum" && /Rojo is not the file the kit expects: its checksum is wrong/.test(error.message) && error.advice.includes(sha(big)));
  assert.deepEqual(readdirSync(home), []);
  assert.equal(net.asked.length, 1);
});

test("two glued halves are loaded once more from the start", async (t) => {
  const home = room(t), net = await serve(t, (q, a) => send(q, a, big));
  writeFileSync(join(home, "a.part"), randomBytes(100_000)); // rest of another version
  await download({ url: net.url + "/a", size: big.length, sha256: sha(big), to: join(home, "a"), ...quick });
  assert.deepEqual(net.asked.map((one) => one.range), ["bytes=100000-", undefined]);
});

test("a login page of the network is not taken for a program", async (t) => {
  const home = room(t), page = Buffer.from("<html>Please log in to the school network</html>");
  const net = await serve(t, (q, a) => a.writeHead(200, { "content-type": "text/html", "content-length": page.length }).end(page));
  await assert.rejects(download({ url: net.url + "/a", size: big.length, sha256: sha(big), to: join(home, "a"), ...quick, tries: 2 }), (error) => error instanceof NoFile);
  await assert.rejects(download({ url: net.url + "/a", size: 10, sha256: sha(big), to: join(home, "b"), ...quick }), (error) => error.kind === "sum" && /larger/.test(error.message));
  assert.equal(existsSync(join(home, "a")), false);
});

test("without a net it says so and keeps what has arrived", async (t) => {
  const home = room(t);
  writeFileSync(join(home, "a.part"), big.subarray(0, 200_000));
  await assert.rejects(download({ url: "http://127.0.0.1:9/a", size: big.length, sha256: sha(big), to: join(home, "a"), name: "Lune", ...quick, tries: 2 }), (error) => error.kind === "net" && /Lune could not be loaded/.test(error.message) && /0\.2 MB of 0\.4 MB are here and stay/.test(error.advice));
  assert.equal(statSync(join(home, "a.part")).size, 200_000);
});

test("ZIP and TAR.GZ are unpacked with folders, long names and the mark to start", (t) => {
  const home = room(t), long = "a/very/long/path/" + "x".repeat(120) + ".luau";
  const files = [{ name: "tool", data: "#!/bin/sh\necho 1.2.3\n", mode: 0o100644 }, { name: "docs/", data: "" }, { name: "docs/Hướng dẫn.txt", data: "xin chào", store: true }, { name: "late.txt", data: "sizes stand behind", later: true, flags: 0x808 }, { name: "dos.txt", data: "from Windows", maker: 0, mode: 0 }];
  assert.deepEqual(unpack(zip(files), join(home, "z"), { runs: ["tool"] }), ["tool", "docs/Hướng dẫn.txt", "late.txt", "dos.txt"]);
  assert.equal(readFileSync(join(home, "z", "docs", "Hướng dẫn.txt"), "utf8"), "xin chào");
  if (process.platform !== "win32") assert.equal(statSync(join(home, "z", "tool")).mode & 0o777, 0o755);
  const tar = tarGz([{ name: "repo-1/", kind: "5" }, { name: "repo-1/src/a.luau", data: "return 1" }, { name: "repo-1/" + long, data: "pax", pax: true }, { name: "repo-1/gnu/" + long, data: "gnu", gnu: true }, { name: "repo-1/.claude/skill.md", data: "not wanted" }]);
  assert.deepEqual(unpack(tar, join(home, "t"), { strip: 1, only: ["src", "a", "gnu/"] }), ["src/a.luau", long, "gnu/" + long]);
  assert.equal(readFileSync(join(home, "t", ...long.split("/")), "utf8"), "pax");
});

test("archives that want to do harm are refused before anything is written outside", (t) => {
  const home = room(t), at = join(home, "inner");
  mkdirSync(at);
  const cases = {
    "path with ..": zip([{ name: "../evil.txt", data: "x" }]), "path from the root": zip([{ name: "/etc/evil", data: "x" }]), "drive letter": zip([{ name: "C:\\evil.txt", data: "x" }]),
    "backslashes with ..": zip([{ name: "a\\..\\..\\evil.txt", data: "x" }]), "name of a device": zip([{ name: "aux.txt", data: "x" }]), "link in a ZIP": zip([{ name: "l", data: "/etc/passwd", mode: 0o120777 }]),
    "twice the same": zip([{ name: "a", data: "1" }, { name: "A", data: "2" }]), "wrong sum": zip([{ name: "a", data: "hello", crc: 1 }]), "false size": zip([{ name: "a", data: "hello".repeat(1000), size: 10 }]),
    "with a password": zip([{ name: "a", data: "x", flags: 1 }]), "unknown packing": zip([{ name: "a", data: "x", method: 12, packed: Buffer.from("x") }]), empty: zip([]),
    "link in a TAR": tarGz([{ name: "l", kind: "2", link: "/etc/passwd" }]), "TAR path with ..": tarGz([{ name: "../../evil", data: "x" }]), "half a TAR.GZ": tarGz([{ name: "a", data: randomBytes(9000) }]).subarray(0, 4000),
    "half a ZIP": zip([{ name: "a", data: randomBytes(9000) }]).subarray(0, 5000), "a web page": Buffer.from("<html>"), nothing: Buffer.alloc(0),
  };
  for (const [name, data] of Object.entries(cases)) assert.throws(() => unpack(data, at), BadArchive, name);
  assert.deepEqual(readdirSync(home), ["inner"]);
  assert.throws(() => readArchive(zip([{ name: "big", data: "x", size: 3_000_000_000 }]))[0].data(), BadArchive);
});

const linux = process.platform === "linux" || process.platform === "darwin";
function makeKit(t, net, files) {
  const home = room(t);
  const source = Object.fromEntries(Object.entries(files).map(([name, { data, as = `${name}.zip`, ...more }]) => [name, { version: "1.2.3", title: name, does: "tests", licence: "MIT", home: "https://example.org", needed: "always", binary: name, test: [], files: { any: { url: `${net.url}/${as}`, size: data.length, sha256: sha(data) } }, ...more }]));
  return { home, tools: makeContext({ folder: home, quiet: true, tools: { home, source, places: "" } }).tools };
}

test("a tool is installed completely or not at all", { skip: linux ? false : "needs a program that starts from a script" }, async (t) => {
  const good = zip([{ name: "good", data: "#!/bin/sh\necho good 1.2.3\n" }]), other = zip([{ name: "readme", data: "x" }]), rules = tarGz([{ name: "r-1/src/a.luau", data: "return {}" }, { name: "r-1/junk", data: "x" }]);
  const parts = { good: { data: good }, other: { data: other }, rules: { data: rules, as: "rules.tar.gz", binary: undefined, file: "src", strip: 1, only: ["src"] } };
  const net = await serve(t, (q, a) => send(q, a, parts[q.url.slice(1).split(".")[0]].data));
  const { home, tools } = makeKit(t, net, parts);
  await assert.rejects(tools.get("good"), /not installed yet/);
  const [first, second] = await Promise.all([tools.install("good"), tools.install("good")]); // two windows at the same time
  assert.deepEqual([first.fresh, second.fresh].sort(), [false, true]);
  assert.equal(net.asked.length, 1);
  assert.deepEqual(await tools.test("good"), { ok: true, say: "good 1.2.3", path: join(home, "tools", "good-1.2.3", "good"), version: "1.2.3" });
  assert.equal(await tools.get("good"), first.path);
  await assert.rejects(tools.install("other"), /other could not be unpacked. The archive of other does not hold other/);
  assert.equal((await tools.install("rules")).path, join(home, "tools", "rules-1.2.3", "src"));
  assert.deepEqual(readdirSync(join(home, "tools")).filter((name) => name !== "loads").sort(), ["good-1.2.3", "rules-1.2.3"]);
  assert.deepEqual(readdirSync(join(home, "tools", "rules-1.2.3")).sort(), ["rbxkit-origin.json", "src"]);
});

test("each kind of computer gets its own file, and an honest sentence where there is none", async (t) => {
  assert.equal(systemOf({ platform: "win32", arch: "x64", cpu: "" }), "win-x64");
  assert.equal(systemOf({ platform: "darwin", arch: "x64", cpu: "VirtualApple @ 2.50GHz" }), "mac-arm64");
  assert.equal(systemOf({ platform: "darwin", arch: "x64", cpu: "Intel(R) Core(TM) i5" }), "mac-x64");
  assert.equal(systemOf({ platform: "linux", arch: "riscv64" }), null);
  const kit = (system) => makeContext({ quiet: true, tools: { system, home: join(room(t), "none"), places: "" } }).tools;
  assert.match(kit("win-x64").find.name, /find/);
  for (const [system, wanted] of Object.entries({ "win-x64": "lune rojo luau-lsp lute", "win-arm64": "lune rojo luau-lsp lute", "mac-arm64": "lune rojo luau-lsp lute", "mac-x64": "lune rojo luau-lsp selene", "linux-x64": "lune rojo luau-lsp lute", "linux-arm64": "lune rojo luau-lsp lute" })) {
    const tools = kit(system);
    assert.deepEqual(Object.keys(tools.list()).filter((name) => tools.wanted(name) === "need" && tools.list()[name].binary), wanted.split(" "), system);
    for (const name of wanted.split(" ")) assert.match(tools.fileFor(name).url, /^https:\/\/github\.com\//);
  }
  await assert.rejects(kit("mac-x64").get("lute"), (error) => /Lute has no version for this computer \(macOS with Intel chip\)/.test(error.message) && /selene/.test(error.advice));
  await assert.rejects(kit("linux-x64").get("r-engine"), (error) => /Ask the person first/.test(error.advice) && /GPL/.test(error.advice));
});
