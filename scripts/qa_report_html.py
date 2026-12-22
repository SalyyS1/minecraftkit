"""One-file HTML report of test results.

The page shows exactly the results it is given. Anything that was not supplied is printed as
"not measured", a step without a result counts as not run, and a report without steps has the
verdict NOT_RUN. Passwords, tokens and TOTP seeds are removed from every text.
"""

from __future__ import annotations

import base64
import datetime as _dt
import html
from pathlib import Path
from typing import Any

import bot_engine
import hosting_bridge
import visual_capture


def _esc(val: Any) -> str:
    text = hosting_bridge.redact_secrets(bot_engine.redact_bot_text(str(val)))
    return html.escape(text, quote=True)


_PASSED = ("pass", "passed", "ok", "true")
_FAILED = ("fail", "failed", "error", "false")
_COLORS = {"PASS": "#34d399", "FAIL": "#f87171", "INCOMPLETE": "#fbbf24", "NOT_RUN": "#94a3b8", "SIMULATED": "#fbbf24"}
_BADGE_COLORS = {"PASS": "brightgreen", "FAIL": "red", "INCOMPLETE": "yellow", "NOT_RUN": "lightgrey", "SIMULATED": "yellow"}


def step_status(step: dict[str, Any]) -> str:
    """PASS, FAIL or NOT_RUN; a missing or unknown status never counts as passed."""
    value = str(step.get("status", step.get("passed", ""))).strip().lower()
    return "PASS" if value in _PASSED else "FAIL" if value in _FAILED else "NOT_RUN"


def generate_qa_html_report(
    *,
    title: str = "Minecraft test report",
    server_target: str = "",
    mc_version: str = "",
    bot_tier: str = "",
    bot_ram_mb: float | None = None,
    tps: float | None = None,
    mspt: float | None = None,
    stages: list[dict[str, Any]] | None = None,
    chat_log: list[str] | None = None,
    snapshots_base64: list[dict[str, str]] | None = None,
    tps_samples: list[dict[str, Any]] | None = None,
    entity_worlds: list[dict[str, Any]] | None = None,
    include_tps_chart: bool = True,
    auto_render_snapshot: bool = True,
    output_path: str = "",
    simulated: bool = False,
    note: str = "",
) -> dict[str, Any]:
    """Build the page. ``note`` is shown under the title, e.g. why a run is not complete."""
    stage_rows = list(stages or [])
    statuses = [step_status(row) for row in stage_rows]
    passed, failed, not_run = (statuses.count(name) for name in ("PASS", "FAIL", "NOT_RUN"))
    total = len(stage_rows)
    if simulated:
        verdict = "SIMULATED"
    elif failed:
        verdict = "FAIL"
    elif not passed:
        verdict = "NOT_RUN"
    else:
        verdict = "INCOMPLETE" if not_run else "PASS"
    verdict_color = _COLORS[verdict]

    def shown(value: float | None, digits: int, unit: str = "") -> str:
        return "not measured" if value is None else f"{value:.{digits}f}{unit}"

    transcript = [hosting_bridge.redact_secrets(bot_engine.redact_bot_text(str(line))) for line in (chat_log or [])]

    embedded_snaps: list[tuple[str, str]] = []
    for idx, snap in enumerate(snapshots_base64 or []):
        if isinstance(snap, dict) and isinstance(snap.get("png_base64"), str) and snap["png_base64"].strip():
            caption = str(snap.get("caption") or f"Captured Snapshot #{idx + 1}")
            embedded_snaps.append((caption, snap["png_base64"].strip()))

    preview_b64 = ""
    if not embedded_snaps and auto_render_snapshot and stage_rows:
        rendered_png = visual_capture.render_bot_snapshot_png({
            "status": verdict,
            "server": server_target,
            "version": mc_version,
            "tier": bot_tier or "?",
            "tps": tps,
            "ram_mb": bot_ram_mb,
            "chat": transcript[-9:],
            "stages": [{"name": row.get("name"), "passed": {"PASS": True, "FAIL": False}.get(status), "detail": row.get("detail", "")}
                       for row, status in zip(stage_rows, statuses)],
        }, title=f"TEST RESULTS: {verdict}")
        preview_b64 = base64.b64encode(rendered_png).decode("ascii")
        embedded_snaps.append(("Summary card drawn from the results below", preview_b64))
    elif embedded_snaps:
        preview_b64 = embedded_snaps[0][1]

    if include_tps_chart and tps_samples:
        tps_png = visual_capture.render_tps_sparkline_png(list(tps_samples))
        embedded_snaps.append((f"TPS and MSPT, {len(tps_samples)} samples", base64.b64encode(tps_png).decode("ascii")))

    if entity_worlds:
        ent_png = visual_capture.render_entity_bar_chart_png({"worlds": list(entity_worlds)})
        ent_b64 = base64.b64encode(ent_png).decode("ascii")
        embedded_snaps.append(("Entities per world", ent_b64))

    generated_at = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    stage_html_parts: list[str] = []
    for idx, (st, status) in enumerate(zip(stage_rows, statuses), start=1):
        badge_cls = {"PASS": "ok", "FAIL": "err"}.get(status, "skip")
        badge_txt = status.replace("_", " ")
        elapsed = "-" if st.get("elapsed_ms") is None else f"{st['elapsed_ms']} ms"
        stage_html_parts.append(
            "<tr>"
            f"<td>{idx}</td>"
            f"<td><strong>{_esc(st.get('name', 'Stage'))}</strong></td>"
            f"<td><span class='badge {badge_cls}'>{badge_txt}</span></td>"
            f"<td>{_esc(elapsed)}</td>"
            f"<td>{_esc(st.get('detail', ''))}</td>"
            "</tr>"
        )

    snap_html_parts: list[str] = []
    for caption, b64 in embedded_snaps:
        clean_b64 = "".join(ch for ch in b64 if ch.isalnum() or ch in "+/=")
        snap_html_parts.append(
            "<figure class='snap-card'>"
            f"<img alt='{_esc(caption)}' src='data:image/png;base64,{clean_b64}' />"
            f"<figcaption>{_esc(caption)}</figcaption>"
            "</figure>"
        )

    chat_html = "\n".join(f"<div class='chat-line'>{_esc(line)}</div>" for line in transcript) or "No chat was supplied."
    facts = [("Server", server_target), ("Minecraft", mc_version), ("Bot", bot_tier)]
    meta = " · ".join(f"{label}: <code>{_esc(value)}</code>" for label, value in facts if value)
    if simulated:
        note = f"SIMULATED: no player joined a server. {note}".strip()
    note_html = f"<p class='note'>{_esc(note)}</p>" if note else ""

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_esc(title)}</title>
  <style>
    :root {{ color-scheme: dark; }}
    body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:#070d14; color:#e6f1ff; line-height:1.5; }}
    .wrap {{ max-width:980px; margin:0 auto; padding:28px 20px 56px; }}
    .hero {{ background:#0d1724; border:1px solid #1e3147; border-radius:14px; padding:22px 24px; display:flex; flex-wrap:wrap; justify-content:space-between; gap:16px; align-items:center; }}
    .hero h1 {{ margin:0 0 6px; font-size:1.45rem; }}
    .meta {{ color:#8aa4bf; font-size:0.88rem; }}
    .verdict {{ font-weight:800; font-size:1.1rem; padding:8px 16px; border-radius:999px; border:1px solid {verdict_color}; color:{verdict_color}; background:rgba(52,211,153,0.08); }}
    .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; margin:18px 0 24px; }}
    .kpi {{ background:#0d1724; border:1px solid #1e3147; border-radius:10px; padding:14px; }}
    .kpi span {{ display:block; color:#8aa4bf; font-size:0.78rem; text-transform:uppercase; letter-spacing:0.05em; }}
    .kpi strong {{ font-size:1.25rem; color:#5eead4; }}
    .card {{ background:#0d1724; border:1px solid #1e3147; border-radius:12px; padding:18px 20px; margin-bottom:20px; }}
    .card h2 {{ margin:0 0 12px; font-size:1.05rem; color:#bae6fd; }}
    table {{ width:100%; border-collapse:collapse; font-size:0.9rem; }}
    th, td {{ text-align:left; padding:9px 10px; border-bottom:1px solid #1b2c40; }}
    th {{ color:#8aa4bf; font-weight:600; }}
    .badge {{ display:inline-block; padding:2px 9px; border-radius:999px; font-size:0.75rem; font-weight:700; }}
    .badge.ok {{ background:rgba(52,211,153,0.16); color:#34d399; }}
    .badge.skip {{ background:rgba(148,163,184,0.16); color:#cbd5e1; }}
    .note {{ margin:8px 0 0; color:#fbbf24; }}
    .badge.err {{ background:rgba(248,113,113,0.16); color:#f87171; }}
    .snap-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:14px; }}
    .snap-card {{ margin:0; background:#08101a; border:1px solid #1e3147; border-radius:10px; padding:10px; }}
    .snap-card img {{ width:100%; height:auto; border-radius:6px; display:block; }}
    .snap-card figcaption {{ margin-top:8px; font-size:0.82rem; color:#9bb4ce; }}
    .chat {{ background:#060c13; border:1px solid #1a2b3f; border-radius:8px; padding:12px 14px; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:0.84rem; }}
    .chat-line {{ padding:2px 0; border-bottom:1px dashed rgba(138,164,191,0.12); }}
    footer {{ text-align:center; color:#6d87a3; font-size:0.8rem; margin-top:26px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header class="hero">
      <div>
        <h1>{_esc(title)}</h1>
        <div class="meta">{meta}{" · " if meta else ""}Written {_esc(generated_at)}</div>
        {note_html}
      </div>
      <div class="verdict">{verdict.replace("_", " ")} ({passed}/{total})</div>
    </header>

    <section class="kpis">
      <div class="kpi"><span>Server TPS</span><strong>{shown(tps, 1)}</strong></div>
      <div class="kpi"><span>Mean MSPT</span><strong>{shown(mspt, 1, " ms")}</strong></div>
      <div class="kpi"><span>Bot memory</span><strong>{shown(bot_ram_mb, 0, " MB")}</strong></div>
      <div class="kpi"><span>Steps not run</span><strong>{not_run}</strong></div>
    </section>

    <section class="card">
      <h2>Steps</h2>
      <table>
        <thead><tr><th>#</th><th>Stage</th><th>Status</th><th>Elapsed</th><th>Detail</th></tr></thead>
        <tbody>{''.join(stage_html_parts)}</tbody>
      </table>
    </section>

    <section class="card">
      <h2>Pictures ({len(embedded_snaps)})</h2>
      <div class="snap-grid">{''.join(snap_html_parts)}</div>
    </section>

    <section class="card">
      <h2>Chat (passwords removed)</h2>
      <div class="chat">{chat_html}</div>
    </section>

    <footer>Written by MinecraftKit from the results it was given. "Not measured" means that nobody supplied a value.</footer>
  </div>
</body>
</html>
"""

    written_path = ""
    if output_path and output_path.strip():
        target = Path(output_path.strip()).expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html_doc, encoding="utf-8")
        written_path = str(target)

    badge_json = {
        "schemaVersion": 1,
        "label": "MinecraftKit tests",
        "message": f"{verdict.replace('_', ' ')} {passed}/{total}" + (f" · {tps:.1f} TPS" if tps is not None else ""),
        "color": _BADGE_COLORS[verdict],
    }

    return {
        "ok": verdict == "PASS",
        "verdict": verdict,
        "passed_stages": passed,
        "failed_stages": failed,
        "not_run_stages": not_run,
        "total_stages": total,
        "snapshot_count": len(embedded_snaps),
        "badge_json": badge_json,
        "html_bytes": len(html_doc.encode("utf-8")),
        "written_path": written_path or None,
        "html": html_doc,
        "preview_png_base64": preview_b64,
    }
