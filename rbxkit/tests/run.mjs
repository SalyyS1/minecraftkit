#!/usr/bin/env node
// Runs every test of the kit side by side and ends with one line.   node tests/run.mjs [WORD ...] [--json]
//   *.test.mjs in tests/ run with Node, *.test.luau in tests/luau, world/tests and core/ with Lune, each in a process of its own.
//   A WORD chooses files: node tests/run.mjs tools data
// Nothing in here needs the internet, an account or Studio. Where Lune is missing, its tests are skipped, and the last line says so:
// skipped is not passed. In a Node test a missing tool is said with t.skip("Lune is not here").
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { cpus, freemem, loadavg, tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { readJson, walk, writeJson } from "../scripts/lib/core/files.mjs";
import { freeMemory } from "../scripts/lib/core/system.mjs";
import { listed, plural, shorten } from "../scripts/lib/core/words.mjs";

const HERE = dirname(fileURLToPath(import.meta.url)), KIT = resolve(HERE, "..");
// ms for one file: a test that hangs must not hold up the others. A busy computer gets more time, so that slow is never called wrong.
const LONGEST = Math.round(100_000 * Math.min(6, Math.max(1, loadavg()[0] / cpus().length)));
const json = process.argv.includes("--json"), words = process.argv.slice(2).filter((word) => !word.startsWith("--")).map((word) => word.toLowerCase());
const say = (text) => { if (!json) process.stdout.write(text + "\n"); };

const ctx = makeContext({ folder: KIT, quiet: true }), lune = ctx.tools.find("lune");
const all = [
  ...walk(HERE, { skip: new Set(["luau"]) }).filter((file) => file.endsWith(".test.mjs")).map((file) => `tests/${file}`),
  ...["tests/luau", "world/tests", "core"].filter((folder) => existsSync(join(KIT, folder))).flatMap((folder) => walk(join(KIT, folder), { skip: new Set() }).filter((file) => file.endsWith(".test.luau")).map((file) => `${folder}/${file}`)),
];
const files = all.filter((file) => words.length === 0 || words.some((word) => file.toLowerCase().includes(word)));
// How long each file took last time: the slowest begin first, so that nobody waits for one of them at the end.
const TIMES = join(tmpdir(), "rbxkit-test-times.json"), times = readJson(TIMES, {});
files.sort((a, b) => (times[b] ?? 15) - (times[a] ?? 15));
const nameOf = (file) => file.replace(/^tests\//, "").replace(/\.test\.(mjs|luau)$/, (_, kind) => (kind === "luau" ? " (Luau)" : ""));

function start(program, args) {
  return new Promise((done) => {
    const begun = Date.now(), child = spawn(program, args, { cwd: KIT, stdio: ["ignore", "pipe", "pipe"], windowsHide: true, env: Object.assign({}, process.env, { NODE_NO_WARNINGS: "1", FORCE_COLOR: "0" }) });
    let out = "", err = "", late = false;
    const clock = setTimeout(() => ((late = true), child.kill("SIGKILL")), LONGEST);
    child.stdout.setEncoding("utf8").on("data", (text) => (out += text));
    child.stderr.setEncoding("utf8").on("data", (text) => (err += text));
    const end = (code) => (clearTimeout(clock), done({ code, out, err, late, seconds: (Date.now() - begun) / 1000 }));
    child.on("error", (error) => ((err += error.message), end(1)));
    child.on("close", (code) => end(code ?? 1));
  });
}

// Node writes TAP: "not ok 3 - name", then an indented block with the reason; "ok 4 - name # SKIP why".
function readTap(text) {
  const count = (name) => Number(new RegExp(`^# ${name} (\\d+)`, "m").exec(text)?.[1] ?? 0), lines = text.split(/\r?\n/), faults = [], skips = [];
  lines.forEach((line, i) => {
    const skip = /^\s*ok \d+ - (.+?) # SKIP\s*(.*)$/.exec(line);
    if (skip) skips.push(skip[2] || skip[1]);
    const bad = /^(\s*)not ok \d+ - (.+)$/.exec(line);
    if (!bad || / # TODO/.test(line)) return;
    const block = [];
    for (let k = i + 1; k < lines.length && !/^\s*\.\.\.$/.test(lines[k]); k++) block.push(lines[k]);
    if (block.some((one) => /failureType: 'subtestsFailed'/.test(one))) return; // its inner test is named already
    const at = block.findIndex((one) => /^\s*error: /.test(one)), first = /error: (?:\|-|'?(.*?)'?)$/.exec(block[at] ?? "")?.[1];
    const why = first ? [first] : block.slice(at + 1, at + 9).filter((one) => one.trim() && !/^\s*(code|stack|name|expected|actual|operator): /.test(one)).map((one) => one.trim());
    const where = /location: '.*?([^/\\]+\.mjs):(\d+)/.exec(block.join("\n"));
    faults.push({ name: bad[2], why: why.slice(0, 5), where: where ? `${where[1]}:${where[2]}` : "" });
  });
  return { passed: count("pass"), skipped: count("skipped") + count("todo"), failed: count("fail") + count("cancelled"), faults, skips };
}

async function test(file) {
  const base = { file, name: nameOf(file), passed: 0, failed: 0, skipped: 0, faults: [], skips: [] };
  const luau = file.endsWith(".luau");
  if (luau && !lune) return { ...base, skipped: 1, skips: ["Lune is not here"], seconds: 0 };
  const reporter = process.allowedNodeEnvironmentFlags.has("--test-reporter") ? ["--test-reporter=tap"] : [];
  const end = luau ? await start(lune, ["run", file]) : await start(process.execPath, [...reporter, file]);
  const row = { ...base, seconds: end.seconds };
  if (luau) {
    const last = end.out.trim().split(/\r?\n/).at(-1) ?? "", sum = /(\d+) passed, (\d+) failed/.exec(last);
    if (sum) (row.passed = Number(sum[1])), (row.failed = Number(sum[2])); else if (end.code === 0) row.passed = 1;
    row.say = /planted mistakes found/.test(last) ? /(\d+ of \d+ planted mistakes found)/.exec(last)[1] : "";
    if (end.code !== 0) row.faults = [{ name: "", why: [...end.out.split(/\r?\n/).filter((line) => /FAILED|NOT FOUND|^BAD/.test(line)), ...end.err.trim().split(/\r?\n/).filter((line) => line && !/^\s*(Script '|\[Stack)/.test(line))].map((line) => line.trim()).slice(0, 8), where: "" }];
  } else Object.assign(row, readTap(end.out));
  if (end.late) row.faults.push({ name: "", why: [`stopped after ${Math.round(LONGEST / 1000)} s: it hangs, or the computer is far too busy`], where: "" });
  if (end.code !== 0 || end.late) {
    row.failed = Math.max(1, row.failed);
    // A file with a mistake in it never gets as far as a test.
    if (row.faults.length === 0) row.faults.push({ name: "", why: (end.err || end.out).trim().split(/\r?\n/).filter((line) => line.trim() && !/^\s*at (node:|async node:)/.test(line)).slice(0, 8), where: "" });
  }
  return row;
}

if (files.length === 0) {
  say(`No test file has to do with ${listed(words.map((word) => `"${word}"`), "or")}. There are: ${all.map(nameOf).join(", ")}.`);
  process.exitCode = 1;
} else {
  const begun = Date.now(), memory = (await freeMemory(ctx.run)) ?? freemem(), rows = [];
  const lanes = Math.max(2, Math.min(cpus().length, 8, Math.floor(memory / 350e6))), queue = [...files], wide = Math.max(...files.map((file) => nameOf(file).length));
  await Promise.all(Array.from({ length: Math.min(lanes, files.length) }, async () => {
    while (queue.length > 0) {
      const row = await test(queue.shift());
      rows.push(row);
      const parts = [`${row.passed} passed`, ...(row.failed ? [`${row.failed} FAILED`] : []), ...(row.skipped ? [`${row.skipped} skipped`] : []), ...(row.say ? [row.say] : [])];
      say(`  ${row.failed ? "BAD" : row.passed ? "ok " : "-  "} ${row.name.padEnd(wide)}  ${parts.join(", ")}, ${row.seconds.toFixed(1)} s`);
      for (const fault of row.faults) say([fault.name || fault.where ? `        ${[fault.name, fault.where && `(${fault.where})`].filter(Boolean).join(" ")}` : null, ...fault.why.map((line) => `          ${shorten(line, 200)}`)].filter(Boolean).join("\n"));
    }
  }));
  try { writeJson(TIMES, { ...times, ...Object.fromEntries(rows.map((row) => [row.file, row.seconds])) }); } catch { /* only a help for next time */ }
  const sum = (key) => rows.reduce((total, row) => total + row[key], 0), seconds = (Date.now() - begun) / 1000;
  const why = [...new Set(rows.flatMap((row) => row.skips))].slice(0, 4).join("; "), bad = rows.filter((row) => row.failed);
  const skipped = sum("skipped") > 0 ? `, ${sum("skipped")} skipped and not proven${why ? ` (${why})` : ""}` : "";
  const line = bad.length === 0 ? `Everything passed: ${plural(sum("passed"), "check")} in ${plural(rows.length, "file")}${skipped}. ${seconds.toFixed(1)} s` : `${sum("failed")} failed in ${listed(bad.map((row) => row.name))}; ${sum("passed")} passed${skipped}. ${seconds.toFixed(1)} s`;
  say(line);
  if (json) process.stdout.write(JSON.stringify({ ok: bad.length === 0, seconds, passed: sum("passed"), failed: sum("failed"), skipped: sum("skipped"), rows, say: line }) + "\n");
  process.exitCode = bad.length === 0 ? 0 : 1;
}
