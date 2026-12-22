/** One self-contained HTML page from a scenario report. No scripts, no external files. */
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const secs = (ms) => `${(ms / 1000).toFixed(1)} s`;

/** Top view of a formation: ring = planned place, dot = where another client saw the bot. North is up. */
export function formationSvg({ placed }) {
  const all = placed.flatMap((p) => [p.target, p.at]);
  const pad = 1.4;
  const low = [0, 1].map((k) => Math.min(...all.map((p) => p[k])) - pad);
  const [w, h] = [0, 1].map((k) => (Math.max(...all.map((p) => p[k])) + pad - low[k]).toFixed(2));
  const circle = (kind, p, r) => `<circle class="${kind}" cx="${(p[0] - low[0]).toFixed(2)}" cy="${(p[1] - low[1]).toFixed(2)}" r="${r}"/>`;
  const dots = placed.map((p) => `<g><title>${esc(p.name)}: ${p.off} blocks off</title>${circle("goal", p.target, 0.48)}${circle("bot", p.at, 0.3)}</g>`);
  return `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Top view of the formation">${dots.join("")}</svg>`;
}

const STYLE = `
:root{--ink:#1e1a24;--paper:#fff8ec;--card:#fff;--line:#e6dccb;--soft:#6b6272;--night:#26365e;--ice:#7fb7e6;--ok:#2f7d4f;--no:#b3341f}
@media (prefers-color-scheme:dark){:root{--ink:#f6efe3;--paper:#17141c;--card:#211d29;--line:#3a3444;--soft:#b3a9bb;--night:#7fb7e6;--ice:#5a6fa8;--ok:#7fcf9b;--no:#ff9a80}}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,sans-serif}main{max-width:1080px;margin:auto;padding:32px 20px 64px}
header{display:flex;gap:20px;align-items:center;flex-wrap:wrap}header>div:last-child{flex:1;min-width:260px}h1{margin:0;font-size:2rem;line-height:1.15}h2{margin:40px 0 12px;font-size:1.25rem}p{margin:4px 0;color:var(--soft)}
.verdict{font-size:1.5rem;font-weight:700;color:#fff;border-radius:12px;padding:12px 22px}.pass{background:#2f7d4f}.fail{background:#b3341f}
dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:24px 0 0}dl div,figure,.wrap,pre{background:var(--card);border:1px solid var(--line);border-radius:12px}dl div{padding:12px 16px}
dt{color:var(--soft);font-size:.85rem}dd{margin:0;font-size:1.35rem;font-weight:650}
.shapes{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}figure{margin:0;padding:16px;display:flex;flex-direction:column;justify-content:space-between}
svg{width:100%;height:210px}.goal{fill:none;stroke:var(--ice);stroke-width:.1}.bot{fill:var(--night)}figcaption{margin-top:8px;font-weight:600}
small{display:block;color:var(--soft);font-weight:400;font-size:.82rem}.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:9px 14px;border-top:1px solid var(--line);vertical-align:top}
tr:first-child>th{border-top:0;font-size:.85rem;color:var(--soft);font-weight:600}td.n,th.n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.n i{display:block;height:3px;background:var(--ice);margin:4px 0 0 auto;border-radius:2px}.ok{color:var(--ok)}.no{color:var(--no)}pre{padding:16px;overflow:auto;max-height:340px;margin:0;font-size:.88rem}`;

export function renderReport(r) {
  const s = r.summary;
  const word = r.ok ? "Pass" : "Fail";
  const longest = Math.max(1, ...r.steps.map((x) => x.ms));
  const tiles = [["Bots", s.bots], ["Steps passed", `${s.steps - s.failed_steps} of ${s.steps}`], ["Bots with errors", s.bots_with_errors], ["Run time", secs(r.duration_ms)], ["Memory, all bots", `${s.process_rss_mb} MB`]];
  const steps = r.steps.map((x) => `<tr><td><b class="${x.ok ? "ok" : "no"}">${x.ok ? "Pass" : "Fail"}</b></td><td>${esc(x.name)}<small>${esc(x.phase === "steps" ? x.do : `${x.phase}, ${x.do}`)}</small></td><td>${esc(x.detail)}</td><td class="n">${secs(x.ms)}<i style="width:${Math.max(2, (x.ms / longest) * 100).toFixed(0)}%"></i></td></tr>`);
  const bots = r.bots.map((b) => `<tr><td>${esc(b.name)}</td><td class="n">${b.join_ms ?? "-"} ms</td><td class="n">${b.joins}</td><td class="n">${b.walked_blocks}</td><td class="n">${b.lines_said}</td><td>${b.errors.length ? `<b class="no">${esc(b.errors.join("; "))}</b>` : "none"}</td></tr>`);
  const shapes = r.formations.map((f) => `<figure>${formationSvg(f)}<figcaption>${esc(f.step)}<small>largest error ${Math.max(...f.placed.map((p) => p.off))} blocks</small></figcaption></figure>`);
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(r.name)}: ${word}</title><style>${STYLE}</style></head><body><main>
<header><div class="verdict ${word.toLowerCase()}">${word}</div><div><h1>${esc(r.name)}</h1><p>${esc(r.description)}</p><p>Minecraft ${esc(r.version)}, ${esc(r.server)}, ${esc(r.started.replace("T", " ").slice(0, 16))} UTC</p></div></header>
<dl>${tiles.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl>
${shapes.length ? `<h2>Formations</h2><p>Seen from above, north is up. Ring: planned place. Dot: where another player saw the bot.</p><div class="shapes">${shapes.join("\n")}</div>` : ""}
<h2>Steps</h2><div class="wrap"><table><tr><th>Result</th><th>Step</th><th>Detail</th><th class="n">Time</th></tr>${steps.join("\n")}</table></div>
<h2>Bots</h2><div class="wrap"><table><tr><th>Name</th><th class="n">First join</th><th class="n">Joins</th><th class="n">Blocks walked</th><th class="n">Lines said</th><th>Errors</th></tr>${bots.join("\n")}</table></div>
<h2>Chat</h2><pre>${esc(r.chat.join("\n")) || "No chat."}</pre>
</main></body></html>
`;
}
