// The website is made into a folder of its own and read like a visitor would: every link, every picture, both languages, nothing private.
import assert from "node:assert/strict";
import { existsSync, mkdtempSync, readFileSync, rmSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, posix } from "node:path";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";
import { gunzipSync } from "node:zlib";
import { kitLists } from "../site/lists.mjs";
import { makeSite } from "../site/make.mjs";
import { missing } from "../site/words/strings.mjs";
import { START } from "../scripts/lib/core/start.mjs";

const KIT = join(dirname(fileURLToPath(import.meta.url)), "..");
let out, made, pages;
const text = (path) => readFileSync(join(out, path), "utf8");

before(async () => {
  out = mkdtempSync(join(tmpdir(), "rbxkit-site-")); made = await makeSite(out, { quiet: true });
  pages = made.files.map(([f]) => f).filter((f) => f.endsWith(".html") && !f.startsWith("play/")).map((path) => ({ path, html: text(path) }));
});
after(() => rmSync(out, { recursive: true, force: true, maxRetries: 10 }));

test("every page exists in English and Vietnamese, with its own title and description", () => {
  assert.ok(pages.length >= 36, `${pages.length} pages`); const titles = new Set();
  for (const { path, html } of pages) {
    const vi = path.startsWith("vi/"), title = /<title>([^<]+)<\/title>/.exec(html)[1];
    assert.ok(existsSync(join(out, vi ? path.slice(3) : `vi/${path}`)), `${path} has no twin`);
    assert.match(html, vi ? /<html lang="vi"/ : /<html lang="en"/); assert.equal(html.match(/<h1\b/g)?.length, 1, `${path}: one h1`);
    assert.ok(!titles.has(title + vi), `${path}: the title "${title}" is there twice`); titles.add(title + vi);
    assert.ok(/<meta name="description" content="[^"]{50,}"/.test(html), `${path}: description`);
  }
});

test("no link and no picture leads nowhere, and no id is there twice", () => {
  const ids = new Map(pages.map(({ path, html }) => {
    const list = [...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]);
    assert.equal(new Set(list).size, list.length, `${path}: twice ${list.filter((x, i) => list.indexOf(x) !== i).slice(0, 3)}`); return [path, new Set(list)];
  }));
  for (const { path, html } of pages) for (const [, to] of html.matchAll(/(?:href|src|data-src|data-play)="([^"]*)"/g)) {
    if (/^(https?|data):/.test(to)) continue;
    const [file, hash] = to.split("#"), full = file ? posix.normalize(posix.join(posix.dirname(path), file)) : path, real = file && (file.endsWith("/") || full === ".") ? posix.join(full, "index.html") : full;
    assert.ok(existsSync(join(out, real)), `${path}: "${to}" leads nowhere`);
    if (hash && ids.has(real)) assert.ok(ids.get(real).has(hash), `${path}: "${to}" has no such place`);
  }
  for (const [lang, list] of Object.entries(made.search)) {
    assert.ok(list.length > 800, `the search in ${lang} knows only ${list.length} places`);
    for (const e of list) { const [file, hash] = e.u.split("#"), page = posix.normalize(`${lang === "vi" ? "vi/" : ""}${file}/index.html`); assert.ok(ids.has(page), `search: ${e.u}`); if (hash) assert.ok(ids.get(page).has(hash), `search: ${e.u}`); }
  }
});

test("everything the kit has is on the pages, in both languages", () => {
  const lists = kitLists(), has = (path, some, form) => { const html = text(path); for (const id of some) assert.ok(html.includes(form(id)), `${path} does not show ${id}`); };
  for (const l of ["", "vi/"]) {
    has(`${l}world/index.html`, lists.pieces.map((p) => p.id), (id) => `id="piece-${id}"`); has(`${l}world/index.html`, Object.keys(lists.moods), (id) => `id="mood-${id}"`);
    has(`${l}effects/index.html`, lists.effects.map((e) => e.id), (id) => `id="effects-${id}"`); has(`${l}effects/index.html`, lists.sounds.map((e) => e.id), (id) => `data-sound="${id}"`);
    has(`${l}rules/index.html`, Object.keys(lists.rules), (id) => `id="${id.replaceAll(".", "-")}"`); has(`${l}learn/index.html`, lists.films.map((f) => f.id.toLowerCase()), (id) => `id="${id}"`);
    has(`${l}days/index.html`, lists.days.map((d) => d.day), (id) => `id="day-${id}"`); has(`${l}days/index.html`, lists.kinds.map((k) => k.id), (id) => `id="kind-${id}"`);
  }
  assert.equal(lists.films.length, 97); assert.ok(lists.checks.reduce((n, g) => n + g.rows.length, 0) > 120);
});

test("no Vietnamese sentence is missing or belongs to an older English one", () => {
  const left = Object.entries(missing()).flatMap(([group, list]) => Object.keys(list).map((id) => `${group}: ${id}`));
  assert.equal(left.length, 0, `node site/words/strings.mjs --todo FOLDER lists them: ${left.slice(0, 5).join(", ")}`);
  for (const { path, html } of pages) if (path.startsWith("vi/")) assert.equal(html, html.normalize("NFC"), `${path}: letters are put together from pieces`);
});

test("nothing private, no promises, the notice on every page", () => {
  for (const [file] of made.files) if (/\.(html|js|json|css|txt|xml|svg)$/.test(file)) assert.doesNotMatch(text(file), /\/root\/|\/home\/(?!you|an)|mck-lab|\/tmp\/|roblox ?kit\b/i, file);
  for (const { path, html } of pages) { assert.match(html, /Luau (is a trademark|là nhãn hiệu)/, path); assert.doesNotMatch(html, /coming soon|sắp ra mắt|[\u{1F300}-\u{1FAFF}]/iu, path); }
});

test("the live worlds hold only shapes of our own, and pictures with others' pieces name them", () => {
  const worlds = made.files.map(([f]) => f).filter((f) => f.endsWith(".world")); assert.ok(worlds.length > 150);
  for (const file of worlds) {
    const { scene } = JSON.parse(gunzipSync(readFileSync(join(out, file))).toString("utf8"));
    for (const p of scene.parts) for (const id of [p.mesh, p.tex]) assert.ok(!id || /own-/.test(id), `${file}: ${id}`);
    for (const id of Object.keys(scene.shapes ?? {})) assert.match(id, /^own-/, file);
  }
  for (const { path, html } of pages) if (/src="[./]*img\/(keep|six|drafts)\//.test(html)) assert.ok(html.includes("#credits") || path.includes("about/"), `${path} says nothing about the makers of the pieces`);
});

test("the first view stays light, and the site is no part of the npm package", () => {
  assert.ok(made.first < 1.5e6, `${made.first} bytes`); assert.ok(made.bytes < 40e6); assert.ok(statSync(join(out, "index.html")).size < 400_000);
  assert.ok(!JSON.parse(readFileSync(join(KIT, "package.json"), "utf8")).files.some((f) => /^site\b/.test(f)));
});

test("assistants and search engines find every page", () => {
  const llms = text("llms.txt"); assert.ok(llms.includes(START));
  for (const { path } of pages) if (/^\w+\/index/.test(path) && !path.startsWith("vi/")) assert.ok(llms.includes(`/${path.replace("index.html", "")})`), path);
  assert.ok(text("llms-full.txt").length > 100_000); assert.equal(text("sitemap.xml").match(/<url>/g).length, pages.length);
});
