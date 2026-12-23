// The line that brings the kit to a computer is the same in both README files, in the installer and on the website, and it fits this version.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { WORDS } from "../npm/lib/words.mjs";
import { ARCHIVE, npm, spoken, START, version } from "../scripts/lib/core/start.mjs";

const KIT = fileURLToPath(new URL("..", import.meta.url)), text = (...path) => readFileSync(join(KIT, ...path), "utf8");

test("both README files name the line that works today", () => {
  for (const file of ["README.md", "README.vi.md"]) {
    const lines = text(file).split("\n").filter((line) => line.startsWith("npx "));
    assert.ok(lines.length > 0, file);
    for (const line of lines) assert.ok(line === START || line.startsWith(`${START} `), `${file}: ${line}`);
  }
  assert.equal(ARCHIVE, `rbxkit-${version}.tgz`);
});

test("the installer never names a line that does not exist yet", () => {
  if (npm) return;
  const say = (one) => (typeof one === "function" ? String(one("x", "y", "z")) : typeof one === "string" ? one : "");
  for (const [lang, words] of Object.entries(WORDS)) for (const [key, one] of Object.entries(words)) assert.doesNotMatch(say(one), /npx rbxkit/, `${lang}.${key}`);
  assert.doesNotMatch(spoken("a: npx rbxkit@latest, b: npx rbxkit list"), /npx rbxkit/);
});
