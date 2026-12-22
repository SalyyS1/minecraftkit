"""The HTML page of a QA result: one file, no scripts, no external resources."""

from __future__ import annotations

from html import escape

WORD = {"pass": "Pass", "warn": "Look", "fail": "Fail"}
# How a failed check reads at the top of the page, where the reader has not seen the list yet.
FAILED = {"descriptor": "The descriptor is wrong", "java": "Compiled for a newer Java", "bundled": "Server classes are packed into the jar", "blocking": "A slow call runs on the main thread",
          "exit": "The plugin can stop the whole server", "server": "The server did not survive", "enabled": "The plugin did not start", "scenario": "The bots found a problem", "stall": "The server froze",
          "listeners": "Listeners leak", "tasks": "Tasks leak", "stop": "The server did not stop cleanly", "errors": "The plugin throws errors"}
STYLE = """
:root{--ink:#1e1a24;--paper:#fff8ec;--card:#fff;--line:#e6dccb;--soft:#6b6272;--bar:#167c77;--base:#b9ad9b;--pass:#2f7d4f;--warn:#8a5a00;--fail:#b3341f}
@media (prefers-color-scheme:dark){:root{--ink:#f6efe3;--paper:#17141c;--card:#211d29;--line:#3a3444;--soft:#b3a9bb;--bar:#35b5ae;--base:#6d6478;--pass:#7fcf9b;--warn:#f2b134;--fail:#ff9a80}}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,sans-serif}main{max-width:1040px;margin:auto;padding:32px 20px 64px}
header{display:flex;gap:22px;align-items:center;flex-wrap:wrap}header>div:last-child{flex:1;min-width:260px}h1{margin:0;font-size:2rem;line-height:1.15}h2{margin:40px 0 12px;font-size:1.25rem}p{margin:4px 0;color:var(--soft)}
.verdict{font-size:1.6rem;font-weight:700;color:#fff;border-radius:12px;padding:14px 26px}.v-pass{background:#2f7d4f}.v-fail{background:#b3341f}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px}.why{padding:14px 20px;margin-top:24px}.why ul{margin:6px 0 0;padding-left:20px}.why li{margin:6px 0}
.check{display:grid;grid-template-columns:64px 230px 1fr;gap:4px 16px;padding:12px 18px;border-top:1px solid var(--line)}.check:first-child{border-top:0}.check b.t{font-weight:600}.check div{overflow-wrap:anywhere}
.fix{color:var(--soft);display:block}.pass{color:var(--pass)}.warn{color:var(--warn)}.fail{color:var(--fail)}h3{margin:22px 0 8px;font-size:1rem;color:var(--soft)}
table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:9px 16px;border-top:1px solid var(--line);vertical-align:top;overflow-wrap:anywhere}tr:first-child>th{border-top:0}th{font-size:.85rem;color:var(--soft);font-weight:600}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}figure{margin:0;padding:18px}svg{display:block;width:100%;height:auto}svg text{fill:var(--soft);font:12px system-ui,sans-serif}
.grid{stroke:var(--line)}.limit{stroke:var(--fail);stroke-dasharray:4 4}.bar{fill:var(--bar)}.base{fill:none;stroke:var(--base);stroke-width:2}.hit{fill:transparent}g:hover .hit{fill:var(--line);opacity:.5}
.legend{display:flex;gap:20px;flex-wrap:wrap;margin:0 0 10px;color:var(--soft);font-size:.9rem}.legend i{display:inline-block;width:12px;height:12px;margin-right:6px;border-radius:3px;vertical-align:-1px}
@media (max-width:640px){.check{grid-template-columns:56px 1fr}.check div{grid-column:1/-1}}"""


def chart(plugin: list[float], control: list[float] | None) -> str:
    """Slowest tick in every second: bars with the plugin, line without it."""
    width, height, left, bottom, top = 960, 260, 66, 28, 14
    peak = max([100, *plugin, *(control or [])])
    step = next(s for s in (25, 50, 100, 200, 250, 500, 1000, 2000, 5000, 10**9) if peak / s <= 5)
    peak = (int(peak / step) + 1) * step
    count = max(len(plugin), len(control or []), 1)
    slot = (width - left) / count

    def y(value: float) -> float:
        return top + (height - top - bottom) * (1 - value / peak)

    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Slowest tick in each second of the bot run">']
    for v in range(0, int(peak) + 1, step):
        out.append(f'<line class="grid" x1="{left}" x2="{width}" y1="{y(v):.1f}" y2="{y(v):.1f}"/><text x="{left - 8}" y="{y(v) + 4:.1f}" text-anchor="end">{v} ms</text>')
    for i, v in enumerate(plugin):
        x = left + i * slot
        tip = f"second {i}: {v:g} ms" + (f", without the plugin {control[i]:g} ms" if control and i < len(control) else "")
        out.append(f'<g><title>{tip}</title><rect class="hit" x="{x:.1f}" y="{top}" width="{slot:.1f}" height="{height - top - bottom}"/>'
                   f'<rect class="bar" x="{x + 1:.1f}" y="{y(v):.1f}" width="{max(1, slot - 2):.1f}" height="{max(0, y(0) - y(v)):.1f}" rx="2"/></g>')
    if control:
        out.append('<polyline class="base" pointer-events="none" points="' + " ".join(f"{left + (i + .5) * slot:.1f},{y(v):.1f}" for i, v in enumerate(control)) + '"/>')
    out.append(f'<line class="limit" x1="{left}" x2="{width}" y1="{y(50):.1f}" y2="{y(50):.1f}"/>')
    every = next(s for s in (5, 10, 15, 30, 60, 120, 300, 10**9) if count / s <= 10)
    out += [f'<text x="{left + (i + .5) * slot:.1f}" y="{height - 8}" text-anchor="middle">{i} s</text>' for i in range(0, count, every)]
    return "".join(out) + "</svg>"


def render(r: dict) -> str:
    failed = [c for c in r["checks"] if c["status"] == "fail"]
    looks = [c for c in r["checks"] if c["status"] == "warn"]
    if failed:
        why = "<strong>Why it fails</strong><ul>" + "".join(f"<li><b>{escape(FAILED.get(c['id'], c['title']))}.</b> {escape(c['detail'])}.<span class='fix'>{escape(c['fix'])}</span></li>" for c in failed) + "</ul>"
    else:
        why = f"<strong>Nothing failed.</strong> {len(r['checks']) - len(looks)} checks passed" + (f", {len(looks)} worth a look." if looks else ".")
    groups: dict[str, list] = {}
    for c in r["checks"]:
        groups.setdefault(c["group"], []).append(c)
    checks = "".join(f"<h3>{escape(g)}</h3><div class='card'>" + "".join(
        f"<div class='check'><b class='{c['status']}'>{WORD[c['status']]}</b><b class='t'>{escape(c['title'])}</b><div>{escape(c['detail'])}"
        + (f"<span class='fix'>{escape(c['fix'])}</span>" if c["fix"] else "") + "</div></div>" for c in items) + "</div>" for g, items in groups.items())
    speed = ""
    if r["timings"]:
        t, base = r["timings"]["plugin"], r["timings"]["control"]
        rows = [("Average tick work", "mspt_mean", "ms"), ("95 % of ticks are faster than", "mspt_p95", "ms"), ("Longest tick", "worst_ms", "ms"), ("Ticks over 100 ms", "slow_ticks", ""),
                ("Lowest TPS over 5 s", "lowest_tps", ""), ("Heap at the end", "heap_mb", "MB")]
        table = "".join(f"<tr><td>{n}</td><td class='n'>{t[k]:g} {u}</td><td class='n'>{f'{base[k]:g} {u}' if base else '-'}</td></tr>" for n, k, u in rows)
        legend = "<span><i style='background:var(--bar)'></i>with the plugin</span>" + ("<span><i style='background:var(--base)'></i>control run without it</span>" if base else "") + "<span><i style='background:var(--fail)'></i>50 ms, the limit for 20 TPS</span>"
        speed = (f"<h2>Tick times</h2><figure class='card'><div class='legend'>{legend}</div>{chart(t['per_second'], base and base['per_second'])}<p>Slowest tick in each second while the bots play.</p></figure>"
                 f"<div class='card' style='margin-top:12px'><table><tr><th>Measured</th><th class='n'>With the plugin</th><th class='n'>Control</th></tr>{table}</table></div>")
    marks = [m for m in r["marks"] if m["label"].startswith("cycle")]
    leaks = "" if not marks else "<h2>Leak check</h2><p>The same bots leave and join again. The numbers must not grow.</p><div class='card'><table><tr><th>After</th><th class='n'>Players</th><th class='n'>Listeners</th><th class='n'>Tasks</th></tr>" + "".join(
        f"<tr><td>{'first join' if m['label'] == 'cycle0' else 'rejoin ' + escape(m['label'][5:])}</td><td class='n'>{m['players']}</td><td class='n'>{m['listeners'].get(r['plugin'], 0)}</td><td class='n'>{m['tasks'].get(r['plugin'], 0)}</td></tr>" for m in marks) + "</table></div>"
    errors = "" if not r["errors"] else "<h2>Log entries</h2><div class='card'><table><tr><th class='n'>Times</th><th>Message</th><th>Where in the plugin</th></tr>" + "".join(
        f"<tr><td class='n'>{e['count']}</td><td><b class='{'warn' if e['level'] == 'WARN' else 'fail'}'>{e['level'].title()}</b> {escape(e['text'][:300])}<span class='fix'>{escape(e['cause'][:300])}</span></td><td>{escape(e['frame']) or '-'}</td></tr>" for e in r["errors"][:12]) + "</table></div>"
    steps = "" if not r["bots"] else "<h2>Bot scenario</h2><div class='card'><table><tr><th>Result</th><th>Step</th><th>Detail</th><th class='n'>Time</th></tr>" + "".join(
        f"<tr><td><b class='{'pass' if s['ok'] else 'fail'}'>{'Pass' if s['ok'] else 'Fail'}</b></td><td>{escape(s['name'])}</td><td>{escape(s['detail'])}</td><td class='n'>{s['ms'] / 1000:.1f} s</td></tr>" for s in r["bots"]["steps"]) + "</table></div>"
    word = WORD[r["verdict"]]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(r['plugin'])}: {word}</title><style>{STYLE}</style></head><body><main>
<header><div class="verdict v-{r['verdict']}">{word}</div><div><h1>{escape(r['plugin'])} {escape(r['version'])}</h1><p>Paper {escape(r['minecraft'])}, {escape(r['memory'])} heap, {escape(r['date'])}, checked in {r['seconds']} s</p><p>{escape(r['file'])}, SHA-256 {r['sha256'][:16]}…</p></div></header>
<div class="card why">{why}</div>
{speed}{leaks}<h2>All checks</h2>{checks}{errors}{steps}
</main></body></html>
"""
