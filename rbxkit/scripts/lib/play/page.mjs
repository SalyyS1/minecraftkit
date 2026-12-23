// The page for the owner: out/play/index.html. Plain sentences, the pictures of the running game, a time line of one visit.
// One file without scripts from outside; it opens with a double click.
import { sentence } from "./story.mjs";
import { title } from "./words.mjs";

const e = (text) => String(text ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const WORD = { ok: "fine", bad: "fault", look: "look here", skipped: "not tested" };
const time = (seconds) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;

const CSS = `
:root{--ground:#f4f1ea;--paper:#fffdf8;--ink:#25221d;--soft:#6d675c;--line:#ded8ca;--ok:#3d7a4e;--bad:#b3392c;--look:#a8690f;--skip:#7c776d;--mark:#2f6f8f}
@media (prefers-color-scheme:dark){:root{--ground:#1b1a18;--paper:#242320;--ink:#ece7dc;--soft:#a9a294;--line:#3a3833;--ok:#7dbb8b;--bad:#e58a7c;--look:#e0ae5e;--skip:#99938a;--mark:#7fb8d3}}
*{box-sizing:border-box}body{margin:0;background:var(--ground);color:var(--ink);font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:920px;margin:0 auto;padding:36px 20px 80px}h1{font-size:30px;line-height:1.2;margin:0 0 6px;text-wrap:balance}h2{font-size:20px;margin:44px 0 10px}
p{margin:8px 0;max-width:68ch}.soft{color:var(--soft)}.lead{font-size:19px;max-width:60ch}
.pictures{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:16px;margin:24px 0}figure{margin:0;background:var(--paper);border:1px solid var(--line);border-radius:6px;overflow:hidden}
img{display:block;width:100%;height:auto}figcaption{padding:10px 12px;font-size:14px}
ul.rows{list-style:none;padding:0;margin:0;background:var(--paper);border:1px solid var(--line);border-radius:6px}ul.rows li{padding:11px 14px;border-top:1px solid var(--line);display:grid;grid-template-columns:86px 1fr;gap:10px}ul.rows li:first-child{border-top:0}
.state{font-size:13px;font-weight:650;padding-top:2px}.ok .state{color:var(--ok)}.bad .state{color:var(--bad)}.look .state{color:var(--look)}.skipped .state{color:var(--skip)}
.todo{color:var(--soft);font-size:14.5px;margin-top:3px}code{font:13px ui-monospace,Consolas,monospace;overflow-wrap:anywhere}
.line{overflow-x:auto;background:var(--paper);border:1px solid var(--line);border-radius:6px;padding:12px}svg{display:block;min-width:640px;width:100%;height:auto}svg text{font:12px system-ui,sans-serif;fill:var(--ink)}svg .s{fill:var(--soft)}
.three{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}.three div{background:var(--paper);border:1px solid var(--line);border-radius:6px;padding:14px 16px}.three h3{font-size:15px;margin:0 0 6px}.three ul{margin:0;padding-left:18px}
@media(max-width:560px){ul.rows li{grid-template-columns:1fr;gap:2px}}`;

// A visit as a line with a clock. The two marks of the platform stand in it.
function timeline(story) {
  const wide = 860, left = 12, right = 12, span = Math.max(60, story.until), x = (at) => left + (at / span) * (wide - left - right);
  const parts = [];
  for (const gap of story.gaps.filter((one) => one.for >= 20)) parts.push(`<rect x="${x(gap.from).toFixed(1)}" y="50" width="${(x(gap.to) - x(gap.from)).toFixed(1)}" height="22" fill="var(--look)" opacity=".22"/><text class="s" x="${((x(gap.from) + x(gap.to)) / 2).toFixed(1)}" y="65" text-anchor="middle">${gap.for} s nothing new</text>`);
  for (const mark of [60, 180]) if (mark < span) parts.push(`<line x1="${x(mark)}" x2="${x(mark)}" y1="34" y2="80" stroke="var(--soft)" stroke-dasharray="3 3"/><text class="s" x="${x(mark)}" y="94" text-anchor="middle">${mark} s</text>`);
  parts.push(`<line x1="${left}" x2="${wide - right}" y1="61" y2="61" stroke="var(--line)" stroke-width="2"/>`);
  const color = { got: "var(--ok)", bought: "var(--mark)", died: "var(--bad)", lost: "var(--look)", window: "var(--soft)", moved: "var(--soft)" };
  const ends = [-99, -99, -99]; // three rows of labels, so that they never lie on each other
  for (const event of story.events) {
    if (!color[event.what]) continue;
    const at = x(event.at), strong = event.what === "bought" || event.what === "died";
    parts.push(`<circle cx="${at.toFixed(1)}" cy="61" r="${strong ? 5.5 : 4}" fill="${color[event.what]}"><title>${time(event.at)} ${e(event.words)}</title></circle>`);
    if (event.what === "moved" || (event.what === "got" && !event.news && !strong)) continue;
    const words = event.words.length > 34 ? `${event.words.slice(0, 33)}…` : event.words, width = words.length * 6.3 + 10, row = [2, 1, 0].find((one) => ends[one] < at);
    if (row === undefined || at + width > wide) continue;
    ends[row] = at + width;
    parts.push(`<text x="${at.toFixed(1)}" y="${12 + row * 14}">${e(words)}</text>`);
  }
  return `<div class="line"><svg viewBox="0 0 ${wide} 100" role="img" aria-label="${e(sentence(story))}">${parts.join("")}</svg></div>`;
}

const row = (one) => `<li class="${one.state}"><span class="state">${WORD[one.state]}</span><span>${e(one.say)}${one.file ? ` <code>${e(one.file)}${one.line ? `:${one.line}` : ""}</code>` : ""}${one.do && one.state !== "ok" ? `<div class="todo">${e(one.do)}</div>` : ""}</span></li>`;

export function page(ctx, report, played) {
  const { config } = ctx.project, name = config.title ?? config.name, bad = report.rows.filter((one) => one.state === "bad").length;
  const groups = [...new Set(report.rows.map((one) => one.group))], best = played.stories.find((story) => story.reward && !story.broken) ?? played.stories[0];
  const lists = [["I played this and it worked, unless a line above says otherwise", report.lists.played], ["I only calculated this", report.lists.calculated], ["Please look at this yourself", report.lists.yourself]].filter(([, list]) => list.length);
  return `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${e(name)}: test play</title><style>${CSS}</style></head><body><main>
<h1>${e(name)}, played by test players</h1>
<p class="soft">${new Date().toISOString().slice(0, 16).replace("T", " ")} UTC, ${report.seconds} seconds of work, ${report.engine === "r-engine" ? "in a test engine, without Roblox" : "server scripts with stand-ins, without physics"}. No person has played yet.</p>
<p class="lead">${bad ? `${bad} ${bad === 1 ? "fault was" : "faults were"} found.` : "No fault was found."} ${best ? e(sentence(best)) : ""}</p>
${report.pictures.length ? `<div class="pictures">${report.pictures.map((one) => `<figure><img src="${e(one.file)}" alt="${e(one.words)}"><figcaption>${e(one.words)}</figcaption></figure>`).join("")}</div>` : ""}
${best && !best.broken ? `<h2>One visit with a clock</h2><p class="soft">A player who has never seen the game. Within 60 and within 180 seconds the platform counts who has left.</p>${timeline(best)}` : ""}
${groups.map((group) => `<h2>${e(title(group))}</h2><ul class="rows">${report.rows.filter((one) => one.group === group).map(row).join("")}</ul>`).join("\n")}
<h2>How far this reaches</h2><div class="three">${lists.map(([head, list]) => `<div><h3>${e(head)}</h3><ul>${list.map((one) => `<li>${e(one)}</li>`).join("")}</ul></div>`).join("")}</div>
</main></body></html>
`;
}
