// Takes the lists of the page "Learn" out of the research notes: films with what they teach and at which minute, open works with licence.
//   node site/learn/take.mjs FOLDER-WITH-THE-NOTES        writes films.json and works.json beside this file
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url)), from = process.argv[2]; if (!from) throw new Error("Name the folder with videos.md, open-games.json and libraries.json.");
const text = readFileSync(join(from, "videos.md"), "utf8"), lines = text.split("\n"), films = new Map();
for (const line of lines) {
  const m = /^\| (V\d+) \| ([^|]+) \| \[(.+?)\]\((https:\/\/[^)]+)\),? ?([^|]*) \| ([^|]*) \| ([^|]*) \| ([^|]*) \| (.+?) \| ([A-D][^|]*) \| ([^|]*) \|$/.exec(line);
  if (m) films.set(m[1], { id: m[1], group: m[2].trim(), title: m[3].trim(), link: m[4], channel: m[5].trim(), date: m[6].trim(), long: m[7].trim(), teaches: m[9].trim(), value: m[10].trim()[0], minutes: [] });
}
let subject = null;
for (const line of lines) {
  const head = /^### 2\.\d+ (.+)$/.exec(line); if (head) subject = head[1].trim(); if (/^## /.test(line)) subject = null; if (!subject) continue;
  for (const [, no, at, link] of line.matchAll(/\[(V\d+) (\d+(?::\d\d)+)\]\((https:\/\/[^)]+)\)/g)) { const film = films.get(no); if (film && !film.minutes.some((q) => q.at === at)) film.minutes.push({ at, link, subject }); }
}
const seconds = (at) => at.split(":").reduce((s, v) => s * 60 + Number(v), 0); for (const f of films.values()) f.minutes.sort((a, b) => seconds(a.at) - seconds(b.at));
const said = /(\d+) (?:films|videos)/i.exec(text)?.[1];
writeFileSync(join(HERE, "films.json"), JSON.stringify({ read: "2026-12-23", films: [...films.values()] }, null, 1) + "\n");

const clean = (s) => String(s ?? "").replace(/\s+/g, " ").trim(), games = JSON.parse(readFileSync(join(from, "open-games.json"), "utf8")).entries, libraries = JSON.parse(readFileSync(join(from, "libraries.json"), "utf8")).entries;
const works = games.filter((g) => /^https:/.test(g.link) && !/^leave alone/i.test(g.may_we_reuse ?? "")).map((g) => ({ name: clean(g.name), link: g.link, kind: clean(g.kind), licence: clean(g.licence), changed: clean(g.last_change), learn: clean(g.what_we_learned), reuse: clean(g.may_we_reuse) }));
const helpers = libraries.filter((l) => /^https:/.test(l.link)).map((l) => ({ name: clean(l.name), link: l.link, need: clean(l.need), licence: clean(l.licence), verdict: clean(l.verdict), reason: clean(l.reason) }));
writeFileSync(join(HERE, "works.json"), JSON.stringify({ read: "2026-12-23", works, helpers }, null, 1) + "\n");
console.log(films.size, "films", said ?? "", [...films.values()].filter((f) => f.minutes.length).length, "with minutes", [...films.values()].reduce((n, f) => n + f.minutes.length, 0), "minutes;", works.length, "works", helpers.length, "helpers");
