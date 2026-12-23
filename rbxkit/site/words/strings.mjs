// Every English sentence of a list that the pages show, by group and id. Vietnamese stands in words/vi/GROUP.json as { id: [mark, text] };
// mark belongs to the English text it was written for, so a changed sentence is found:   node site/words/strings.mjs            what is missing or old
//   node site/words/strings.mjs --todo FOLDER   writes the missing ones as FOLDER/GROUP.json { id: english }
//   node site/words/strings.mjs --take FOLDER   takes FOLDER/GROUP.vi.json { id: vietnamese } and stamps them
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { kitLists } from "../lists.mjs";

const HERE = dirname(fileURLToPath(import.meta.url)), VI = join(HERE, "vi"), json = (file) => JSON.parse(readFileSync(file, "utf8"));
export const mark = (text) => createHash("sha256").update(text).digest("hex").slice(0, 8);

export function strings(lists = kitLists()) {
  const out = {}, put = (group, id, text) => { if (text) (out[group] ??= {})[id] = text; };
  for (const p of lists.pieces) put("pieces", p.id, p.say);
  for (const p of lists.plans) put("pieces", `plan ${p.id}`, p.say);
  for (const [id, m] of Object.entries(lists.moods)) put("looks", `mood ${id}`, m.say);
  for (const s of lists.styles) put("looks", `style ${s.id}`, s.say);
  for (const e of lists.effects) { put("effects", `${e.id} name`, e.name); put("effects", `${e.id} see`, e.see); put("effects", `${e.id} use`, e.use); }
  for (const s of lists.sounds) put("effects", `sound ${s.id}`, s.use);
  for (const m of lists.motions) put("effects", `motion ${m.id}`, m.use);
  for (const p of lists.parts) put("parts", p.id, p.say);
  for (const c of lists.checks) for (const r of c.rows) { put("checks", `${r.id} means`, r.means); put("checks", `${r.id} repair`, r.repair); }
  for (const [id, r] of Object.entries(lists.rules)) put("rules", id, r.say);
  for (const [id, t] of Object.entries(lists.sure)) put("rules", `sure ${id}`, t);
  lists.open.forEach((t, i) => put("rules", `open ${i + 1}`, t));
  for (const k of lists.kinds) { put("kinds", `${k.id} title`, k.title); put("kinds", `${k.id} loop`, k.loop); }
  for (const s of lists.stations) for (const f of ["title", "assistant", "person", "gate"]) put("days", `${s.id} ${f}`, s[f]);
  for (const d of lists.days) for (const f of ["title", "assistant", "person", "gate"]) put("days", `day ${d.day} ${f}`, d[f]);
  for (const p of lists.players) { put("days", `player ${p.id} title`, p.title); put("days", `player ${p.id} who`, p.who); }
  for (const t of lists.studio) put("studio", t.name, t.does);
  for (const t of lists.tools) put("studio", `tool ${t.id}`, t.does);
  for (const f of lists.free) { put("studio", `free ${f.id} title`, f.title); put("studio", `free ${f.id} note`, f.note); }
  for (const c of lists.creatures) { put("kinds", `creature ${c.id} title`, c.title); put("kinds", `creature ${c.id}`, c.say); }
  for (const f of lists.films) put("films", f.id, f.teaches);
  for (const w of lists.works) { put("works", `${w.name} learn`, w.learn); put("works", `${w.name} kind`, w.kind); put("works", `${w.name} reuse`, w.reuse); }
  for (const w of lists.helpers) { put("works", `helper ${w.name} need`, w.need); put("works", `helper ${w.name} reason`, w.reason); }
  return out;
}
export function vietnamese() { const all = {}; if (existsSync(VI)) for (const file of readdirSync(VI).filter((f) => f.endsWith(".json"))) all[file.slice(0, -5)] = json(join(VI, file)); return all; }
export function missing(want = strings(), have = vietnamese()) {
  const out = {};
  for (const [group, list] of Object.entries(want)) for (const [id, text] of Object.entries(list)) if (have[group]?.[id]?.[0] !== mark(text)) (out[group] ??= {})[id] = text;
  return out;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [what, folder] = process.argv.slice(2), want = strings();
  if (what === "--take") {
    mkdirSync(VI, { recursive: true });
    for (const file of readdirSync(folder).filter((f) => f.endsWith(".vi.json"))) {
      const group = file.slice(0, -8), given = json(join(resolve(folder), file)), place = join(VI, `${group}.json`), had = existsSync(place) ? json(place) : {}, next = {};
      for (const id of Object.keys(want[group] ?? {})) { if (given[id]) next[id] = [mark(want[group][id]), given[id]]; else if (had[id]) next[id] = had[id]; }
      writeFileSync(place, JSON.stringify(next, null, 1) + "\n");
    }
  }
  const left = missing(want), count = (o) => Object.values(o).reduce((n, l) => n + Object.keys(l).length, 0);
  if (what === "--todo") { mkdirSync(folder, { recursive: true }); for (const [group, list] of Object.entries(left)) writeFileSync(join(folder, `${group}.json`), JSON.stringify(list, null, 1) + "\n"); }
  console.log(Object.entries(want).map(([g, l]) => `${g}: ${Object.keys(l).length} sentences, ${Object.values(l).join("").length} letters, ${Object.keys(left[g] ?? {}).length} to write`).join("\n"));
  console.log(`${count(left)} of ${count(want)} are missing or old.`);
}
