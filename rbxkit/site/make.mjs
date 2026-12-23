#!/usr/bin/env node
// Writes the whole website of RBXKit into a folder: English at its root, Vietnamese under vi/. Seconds, no internet, no packages.
//   node site/make.mjs OUT          the site, ready to be served at .../minecraftkit/roblox/
//   node site/make.mjs OUT --only home,world     only these pages (for work on them)
//   node site/make.mjs OUT --package            also the archive that the line on the installation page fetches (needs npm); always for the real website
// Lists come from the kit (lists.mjs), words of the pages from pages/, Vietnamese for the lists from words/vi, pictures and worlds from ready/.
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { gzipSync } from "node:zlib";
import { page as effectsPage } from "../scripts/lib/fx/page.mjs";
import { joinModules } from "../scripts/lib/look/page.mjs";
import { families, KIT, kitLists, SITE } from "./lists.mjs";
import { context, GROUPS, MARK, plain, ROOT } from "./shell.mjs";
import { vietnamese } from "./words/strings.mjs";

const files = (folder, more = "") => (existsSync(join(folder, more)) ? readdirSync(join(folder, more), { withFileTypes: true }).flatMap((f) => (f.isDirectory() ? files(folder, join(more, f.name)) : [join(more, f.name).replaceAll("\\", "/")])) : []);
// Width and height out of the first bytes of a picture.
export function sizeOf(bytes) {
  if (bytes.toString("latin1", 0, 4) === "RIFF") { const kind = bytes.toString("latin1", 12, 16); if (kind === "VP8 ") return [bytes.readUInt16LE(26) & 0x3fff, bytes.readUInt16LE(28) & 0x3fff]; if (kind === "VP8L") { const n = bytes.readUInt32LE(21); return [(n & 0x3fff) + 1, ((n >> 14) & 0x3fff) + 1]; } return [bytes.readUIntLE(24, 3) + 1, bytes.readUIntLE(27, 3) + 1]; }
  if (bytes[0] === 0x89) return [bytes.readUInt32BE(16), bytes.readUInt32BE(20)];
  if (bytes[0] === 0xff) for (let i = 2; i < bytes.length; ) { const kind = bytes[i + 1], long = bytes.readUInt16BE(i + 2); if (kind >= 0xc0 && kind <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(kind)) return [bytes.readUInt16BE(i + 7), bytes.readUInt16BE(i + 5)]; i += 2 + long; }
  return null;
}
const squeeze = (css) => css.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\s+/g, " ").replace(/ ?([{};,>]) ?/g, "$1").replace(/;}/g, "}").trim();

export async function loadPages() {
  const list = []; for (const file of readdirSync(join(SITE, "pages")).filter((f) => f.endsWith(".mjs") && !f.startsWith("_")).sort()) { const made = await import(pathToFileURL(join(SITE, "pages", file)).href); for (const one of made.pages ?? [made]) list.push({ file, ...one }); }
  const order = ["", ...GROUPS.flatMap((g) => g.pages)], rank = (id) => { const at = order.indexOf(id.split("/")[0]); return at < 0 ? 99 : at + (id.includes("/") ? 0.5 : 0); };
  for (const id of order) if (!list.some((p) => p.id === id)) throw new Error(`The menu names the page "${id}", but site/pages has none with this id.`);
  return list.sort((a, b) => rank(a.id) - rank(b.id));
}

export async function makeSite(out, { only = null, quiet = false } = {}) {
  const began = performance.now(), READY = join(SITE, "ready"), lists = kitLists(), words = vietnamese(), pages = await loadPages(), copies = new Map(), sizes = new Map(), write = (path, data) => { const to = join(out, path); mkdirSync(dirname(to), { recursive: true }); writeFileSync(to, data); };
  // files that are only copied
  for (const file of files(join(READY, "img"))) copies.set(`img/${file}`, join(READY, "img", file)); for (const file of files(join(READY, "worlds")).filter((f) => !f.endsWith(".json"))) copies.set(`worlds/${file}`, join(READY, "worlds", file)); for (const file of files(join(SITE, "fonts")).filter((f) => !f.endsWith(".css"))) copies.set(`fonts/${file}`, join(SITE, "fonts", file)); for (const file of files(join(READY, "play"))) copies.set(`play/${file}`, join(READY, "play", file));
  for (const [path, from] of copies) { const size = /\.(webp|jpg|png)$/.test(path) ? sizeOf(readFileSync(from)) : []; sizes.set(path, size ?? []); }
  // programs and style
  const styles = { "site.css": `${readFileSync(join(SITE, "fonts", "fonts.css"), "utf8")}\n${readFileSync(join(SITE, "style", "site.css"), "utf8")}`, "home.css": readFileSync(join(SITE, "style", "home.css"), "utf8") };
  const programs = { "site.js": "site", "home.js": "home", ...Object.fromEntries(readdirSync(join(SITE, "live")).filter((f) => f.endsWith("-page.mjs")).map((f) => [f.replace("-page.mjs", ".js"), f.slice(0, -4)])) };
  // the worker that draws effects: the one of the kit's own page, with its data beside it
  const fx = effectsPage(KIT), worker = /<script id="worker"[^>]*>([\s\S]*?)<\/script>/.exec(fx)?.[1]?.replace(/<\\\/script/g, "</script"), fxData = /<script>const DATA = (\{[\s\S]*?\}), COST = /.exec(fx)?.[1]?.replace(/<\\\/script/g, "</script"); if (!worker || !fxData) throw new Error("scripts/lib/fx/page.mjs has changed its form: site/make.mjs takes the worker out of it.");
  const extra = { "effects-worker.js": worker.replace(/^\s+/gm, ""), "effects-worker.json": fxData };
  for (const name of [...Object.keys(styles), ...Object.keys(extra), ...Object.keys(programs), "mark.svg"]) sizes.set(name, []);
  const json = (name) => (existsSync(join(READY, name)) ? JSON.parse(readFileSync(join(READY, name), "utf8")) : null), facts = { island: json("worlds/island.json"), visit: json("visit.json"), screens: json("screens.json"), lights: json("lights.json"), things: json("things.json"), families: families() };

  const search = { en: [], vi: [] }, made = [], texts = {};
  for (const lang of ["en", "vi"]) for (const page of pages) {
    if (only && !only.includes(page.id || "home")) continue;
    const c = context({ lang, page, pages, lists, words, facts, sizes }), html = page.body(c), path = `${lang === "vi" ? "vi/" : ""}${page.id ? `${page.id}/` : ""}index.html`; write(path, html); made.push({ path, bytes: Buffer.byteLength(html) });
    // what the search finds: every heading with the words below it
    const main = /<main\b[\s\S]*?<\/main>/.exec(html)?.[0] ?? html, here = page.id ? `${page.id}/` : "", own = page.title[lang]; search[lang].push({ t: own, u: here || "./", s: page.say[lang], p: 1 });
    for (const [, id, head, rest] of main.matchAll(/<h[23][^>]* id="([^"]+)">([\s\S]*?)<\/h[23]>([\s\S]*?)(?=<h[23][ >]|<\/main>)/g)) search[lang].push({ t: plain(head.replace(/<a class="here"[\s\S]*?<\/a>/, "")), u: `${here}#${id}`, s: plain(rest.replace(/<li [^>]*data-find[\s\S]*?<\/li>/g, " ")).slice(0, 220), o: own });
    for (const [, id, name, rest] of main.matchAll(/<(?:li|article|tr|details|figure)\b[^>]*? id="([^"]+)"[^>]*? data-find="([^"]+)"[^>]*>([\s\S]*?)(?=<\/(?:li|article|tr|details|figure)>)/g)) search[lang].push({ t: name.replace(/&quot;/g, '"').replace(/&amp;/g, "&"), u: `${here}#${id}`, s: plain(rest).slice(0, 150), o: own });
    if (lang === "en") texts[page.id] = main;
  }
  if (!only || only.includes("assets")) for (const [path, from] of copies) write(path, readFileSync(from));
  for (const [name, css] of Object.entries(styles)) write(name, squeeze(css));
  for (const [name, entry] of Object.entries(programs)) { const code = (await joinModules(join(SITE, "live", `${entry}.mjs`))).replace(/^\s+/gm, ""); write(name, code); made.push({ path: name, bytes: Buffer.byteLength(code) }); }
  for (const [name, text] of Object.entries(extra)) write(name, text);
  write("mark.svg", MARK.replace('<svg class="mark"', '<svg xmlns="http://www.w3.org/2000/svg"').replace(/var\(--coin\)/g, "#f39a1e").replace(/var\(--ink\)/g, "#14233f").replace(/var\(--paper\)/g, "#fbf3e1").replace(/var\(--sea\)/g, "#1c7480"));
  if (!only) {
    for (const lang of ["en", "vi"]) write(`search-${lang}.json`, JSON.stringify(search[lang]));
    write("sitemap.xml", `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n${pages.flatMap((p) => ["en", "vi"].map((lang) => { const at = (l) => `${ROOT}${l === "vi" ? "vi/" : ""}${p.id ? `${p.id}/` : ""}`; return `<url><loc>${at(lang)}</loc><xhtml:link rel="alternate" hreflang="en" href="${at("en")}"/><xhtml:link rel="alternate" hreflang="vi" href="${at("vi")}"/></url>`; })).join("\n")}\n</urlset>\n`);
    const { llms } = await import("./llms.mjs"); for (const [path, text] of Object.entries(llms({ pages, lists, texts }))) write(path, text);
  }
  const all = files(out).map((f) => [f, statSync(join(out, f)).size]), whole = all.reduce((s, [, n]) => s + n, 0), first = ["index.html", "site.css", "home.css", "site.js", "home.js"].reduce((s, f) => s + (existsSync(join(out, f)) ? gzipSync(readFileSync(join(out, f))).length : 0), 0) + ["worlds/island.world", "worlds/island.land", "fonts/rowdies-700-latin.woff2", "fonts/be-vietnam-pro-400-latin.woff2", "fonts/be-vietnam-pro-600-latin.woff2", "img/island.webp"].reduce((s, f) => s + (existsSync(join(out, f)) ? statSync(join(out, f)).size : 0), 0);
  if (!quiet) console.log(`${out}: ${made.filter((m) => m.path.endsWith(".html")).length} pages, ${all.length} files, ${(whole / 1e6).toFixed(1)} MB; first view ${(first / 1e6).toFixed(2)} MB; ${((performance.now() - began) / 1000).toFixed(1)} s`);
  return { pages, files: all, bytes: whole, first, search };
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const args = process.argv.slice(2), at = args.indexOf("--only"), only = at >= 0 ? args.splice(at, 2)[1].split(",") : null;
  const packs = args.indexOf("--package"); if (packs >= 0) args.splice(packs, 1);
  if (!args[0]) { console.error("Name the folder: node site/make.mjs OUT"); process.exit(2); }
  await makeSite(resolve(args[0]), { only });
  if (packs >= 0) process.exitCode = spawnSync(process.execPath, [join(KIT, "npm", "work", "pack.mjs"), resolve(args[0])], { stdio: "inherit" }).status ?? 1;
}
