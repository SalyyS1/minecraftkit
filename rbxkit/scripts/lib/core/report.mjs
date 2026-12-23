// out/report.json: what was proven last. One object per command, for example { "make": { ok, at, state, rows }, "check": {…} }.
// at = when, state = short text for the files as they were then. So everybody can see later whether a proof still counts:
// provenFor(root, "check") is true only when nothing was changed since.
// ok is never believed against its own rows: with one row that is "bad", a proof is none (rbx look draws its pictures well and still
// finds that the world ends in view).
// A row: { name, state: "ok" | "bad" | "look" | "skipped", say, file, line, do }. "skipped" is never counted as passed.
import { join } from "node:path";
import { mkdirSync } from "node:fs";
import { readJson, stateOf, writeJson } from "./files.mjs";
import { withLock } from "./lock.mjs";

export const reportPath = (root) => join(root, "out", "report.json");
export const readReport = (root) => readJson(reportPath(root), {});

export const faults = (entry) => (entry?.rows ?? []).filter((row) => row.state === "bad");
export const holds = (entry) => Boolean(entry?.ok) && faults(entry).length === 0;

export async function writeReport(root, name, value) {
  mkdirSync(join(root, "out"), { recursive: true });
  const entry = { at: new Date().toISOString(), state: stateOf(root), ...value, ...(value.ok ? { ok: holds(value) } : {}) };
  await withLock(join(root, ".rbxkit", "lock-report"), () => {
    const all = readReport(root);
    all[name] = entry;
    writeJson(reportPath(root), all);
  }, { wait: 5000 });
  return entry;
}

export function provenFor(root, name, state = stateOf(root)) {
  const entry = readReport(root)[name];
  return holds(entry) && entry.state === state;
}
