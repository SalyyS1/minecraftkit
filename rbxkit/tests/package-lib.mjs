// Helpers of the tests package-*: a small kit in a folder, a pretended home, and the installer started inside of it.
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { run } from "../npm/lib/main.mjs";

export const KIT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
export const asRoot = process.getuid?.() === 0;

// A folder with a space and Vietnamese letters in its name, because real people have those.
export function room(t) {
  const folder = mkdtempSync(join(tmpdir(), "rbxkit Nhà của Bé Ơi "));
  t.after(() => rmSync(folder, { recursive: true, force: true, maxRetries: 10 }));
  return folder;
}

export function put(folder, files) {
  for (const [path, text] of Object.entries(files)) {
    mkdirSync(dirname(join(folder, path)), { recursive: true });
    writeFileSync(join(folder, path), text);
  }
}

// { "a/b.txt": "text" } of everything below the folder; an empty folder counts as "a/": null.
export function all(folder) {
  const found = {};
  const go = (path) => {
    const rows = readdirSync(join(folder, path), { withFileTypes: true });
    if (rows.length === 0 && path) found[`${path}/`] = null;
    for (const row of rows) { const one = path ? `${path}/${row.name}` : row.name; if (row.isDirectory()) go(one); else found[one] = row.isSymbolicLink() ? "link" : readFileSync(join(folder, one), "utf8"); }
  };
  go("");
  return found;
}

const FILES = JSON.parse(readFileSync(join(KIT, "package.json"), "utf8")).files;

// A kit of a dozen files with the real rules for what belongs into the package.
export function smallKit(folder, version = "1.0.0", more = {}) {
  put(folder, {
    "package.json": JSON.stringify({ name: "rbxkit", version, files: FILES }),
    "kit.json": JSON.stringify({ name: "rbxkit", title: "RBXKit", version }),
    "SKILL.md": `---\nname: rbxkit\ndescription: makes games\n---\nVersion ${version}\n`,
    "skills/rbx-world/SKILL.md": "---\nname: rbx-world\ndescription: worlds\n---\nKIT = ../rbxkit\n",
    "commands/rbx.md": "Load the skill rbxkit.\n",
    "commands/rbx/look.md": "Load the skill rbxkit and look.\n",
    "references/world.md": "# World\n",
    "references/old.md": "# Old\n",
    "scripts/rbx.mjs": "// rbx\n",
    "scripts/check-kit.mjs": "// only in the repository\n",
    "template/gitignore": "/out/\n",
    "template/tests/rules.test.luau": "-- a test of the game\n",
    "npm/lib/main.mjs": "// installer\n",
    "tests/a.test.mjs": "// a test of the kit\n",
    "site/index.html": "<p>",
    "games/island/out/island.rbxl": "place",
    "games/island/game.json": "{}",
    LICENSE: "licence\n",
    ...more,
  });
  return folder;
}

// A pretended computer. go("--yes") -> { code, text, asked }
export function person(t, { signs = [".claude"], kit, env = {}, version, ...settings } = {}) {
  const base = room(t), home = join(base, "home");
  mkdirSync(home);
  for (const sign of signs) mkdirSync(join(home, sign), { recursive: true });
  const root = kit ?? smallKit(join(base, "kit"), version);
  return {
    base, home, root,
    async go(...argv) {
      const { answer = "", ...now } = typeof argv.at(-1) === "object" ? argv.pop() : {};
      const lines = [], asked = [];
      const code = await run(argv, { env: { PATH: "", ...env }, home, root, cwd: base, platform: process.platform, user: 1000, interactive: false, language: "en", out: (text) => lines.push(text), ask: async (question) => (asked.push(question), answer), ...settings, ...now });
      return { code, text: lines.join("\n"), asked };
    },
  };
}
