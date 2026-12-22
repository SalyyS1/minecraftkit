"""One call that tests a plugin jar, a plugin list and a running server, as far as you supply them.

Every row in the result comes from something that ran during the call. What was asked for but could
not run is ``NOT_RUN`` with the reason, and the verdict is ``PASS`` only when every row passed.
JSON, Markdown, picture and HTML page are built from the same rows.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

import bot_engine
import bot_pool_env
import hosting_bridge
import live_bot
import plugin_conflict_auditor
import plugin_yml_auditor
import qa_report_html

QA_RUNNER_SECONDS = 1500
BASIC_STEPS: list[dict[str, Any]] = [
    {"name": "Bot joins", "action": "join"},
    {"name": "Login, if the server asks for one", "action": "auth"},
    {"name": "Bot stays connected for five seconds", "action": "wait", "ms": 5000},
]
NOTHING_TO_TEST = (
    "Nothing was tested. Pass at least one of: 'server_host' (a running server that a bot may join), 'plugin_jar' "
    "(a jar to check; with accept_eula=true it also runs on a throw-away Paper server) or 'plugins' (names to check for conflicts)."
)


def _row(phase: str, name: str, status: str, detail: str, elapsed_ms: float | None = None) -> dict[str, Any]:
    return {"phase": phase, "name": name, "status": status, "detail": detail,
            "elapsed_ms": None if elapsed_ms is None else round(elapsed_ms)}


def _timed(work: Any) -> tuple[Any, float]:
    began = time.monotonic()
    return work(), (time.monotonic() - began) * 1000


def _check_plugin_list(plugins: list[str], platform: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    audit, elapsed = _timed(lambda: plugin_conflict_auditor.audit_plugin_matrix(plugins=plugins, platform=platform))
    first = "; ".join(str(finding["message"]) for finding in audit["findings"][:3])
    detail = f"{len(plugins)} plugins, no conflicts found" if audit["ok"] and not first else first
    return [_row("plugins", "Plugin list has no conflicts", "PASS" if audit["ok"] else "FAIL", detail, elapsed)], audit


def _check_descriptor(jar: Path, platform: str) -> list[dict[str, Any]]:
    """Read plugin.yml from the jar; this works without Java, Node.js or a server."""
    began = time.monotonic()
    try:
        with zipfile.ZipFile(jar) as archive:
            names = set(archive.namelist())
            entry = next((name for name in ("paper-plugin.yml", "plugin.yml") if name in names), None)
            text = archive.read(entry).decode("utf-8", "replace") if entry else ""
    except (OSError, zipfile.BadZipFile) as error:
        return [_row("jar", "Jar can be read", "FAIL", f"{jar.name}: {error}")]
    if entry is None:
        return [_row("jar", "Jar contains a plugin descriptor", "FAIL", "Neither plugin.yml nor paper-plugin.yml is in the jar.")]
    audit = plugin_yml_auditor.audit_plugin_yml(text, target_folia=platform == "folia")
    problems = "; ".join(str(finding["title"]) for finding in audit["findings"][:4])
    return [_row("jar", f"{entry} is valid", "PASS" if audit["ok"] else "FAIL", problems or "no problems found",
                 (time.monotonic() - began) * 1000)]


def _run_on_paper(jar: Path, kit_root: Path, accept_eula: bool, mc_version: str) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Run showcase/qa/qa.py: a temporary Paper server on 127.0.0.1, bots, tick times and the log."""
    title = "Plugin runs on a temporary Paper server"
    runner = kit_root / "showcase" / "qa" / "qa.py"
    if not accept_eula:
        return [_row("paper", title, "NOT_RUN", "Needs your consent to https://aka.ms/MinecraftEULA: pass accept_eula=true.")], None
    if mc_version and mc_version != bot_pool_env.RUNNER_MC_VERSION:
        return [_row("paper", title, "NOT_RUN", f"The runner starts Paper {bot_pool_env.RUNNER_MC_VERSION}, not {mc_version}.")], None
    if not runner.is_file():
        return [_row("paper", title, "NOT_RUN", "The test runner is not part of this installation. Clone "
                     f"{bot_pool_env.REPOSITORY_URL} and start the server from there.")], None
    try:
        live_bot.check_requirements(kit_root)
    except live_bot.LiveBotError as error:
        return [_row("paper", title, "NOT_RUN", str(error))], None
    with tempfile.TemporaryDirectory(prefix="mckit-qa-") as folder:
        out = Path(folder) / "report"
        began = time.monotonic()
        try:
            run = subprocess.run(
                [sys.executable, "-B", str(runner), str(jar), "--accept-eula", "--out", str(out)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=folder,
                stdin=subprocess.DEVNULL, timeout=QA_RUNNER_SECONDS, env={**os.environ, "PYTHONUTF8": "1"}, check=False)
        except subprocess.TimeoutExpired:
            return [_row("paper", title, "NOT_RUN", f"The runner did not finish within {QA_RUNNER_SECONDS} seconds.")], None
        elapsed = (time.monotonic() - began) * 1000
        if run.returncode not in (0, 1) or not (out / "report.json").is_file():
            reason = next((line for line in reversed(run.stderr.splitlines()) if line.strip()), f"exit code {run.returncode}")
            return [_row("paper", title, "NOT_RUN", reason.removeprefix("error: ")[:500], elapsed)], None
        report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    words = {"pass": "PASS", "warn": "PASS", "fail": "FAIL"}
    rows = [_row("paper", f"{check['group']}: {check['title']}", words[check["status"]],
                 ("Warning: " if check["status"] == "warn" else "") + str(check["detail"])) for check in report["checks"]]
    return rows, {"plugin": report["plugin"], "version": report["version"], "verdict": report["verdict"],
                  "minecraft": report["minecraft"], "timings": (report.get("timings") or {}).get("plugin"), "seconds": report["seconds"]}


def _run_pool(kit_root: Path, host: str, port: int, version: str, bots: int, password: str) -> dict[str, Any]:
    """Let several bots join at the same time with bot/pool-runner.mjs."""
    name = f"{bots} bots join at the same time"
    node, folder = live_bot.check_requirements(kit_root)
    environment = {**os.environ, **bot_pool_env.pool_environment(host=host, port=port, version=version, bots=bots),
                   "BOT_AUTH_PASSWORD": password}
    began = time.monotonic()
    try:
        run = subprocess.run([node, "--no-deprecation", str(folder / "pool-runner.mjs")], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", env=environment, stdin=subprocess.DEVNULL,
                             timeout=60 + 5 * bots, check=False)
        summary = json.loads(run.stdout)
    except (subprocess.TimeoutExpired, ValueError) as error:
        return _row("server", name, "FAIL", f"The bot pool gave no result ({type(error).__name__}).")
    elapsed = (time.monotonic() - began) * 1000
    refused = next((str(result["stderr"]) for result in summary["results"] if result["code"] != 0), "")
    detail = f"{summary['passed']} of {summary['poolSize']} joined and stayed two seconds" + (f"; {refused[:200]}" if refused else "")
    return _row("server", name, "PASS" if summary["passed"] == bots else "FAIL", detail, elapsed)


def _test_server(*, kit_root: Path, host: str, port: int, version: str, preset: str, stages: list[dict[str, Any]] | None,
                 bots: int, username: str, password: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    probe, elapsed = _timed(lambda: bot_engine.ping_minecraft_server(host, port, timeout_seconds=4.0))
    if not probe.get("reachable"):
        return [_row("server", "Server answers", "NOT_RUN", f"No Minecraft server answers at {host}:{port}.")], {"probe": probe}
    players = probe.get("players") or {}
    rows = [_row("server", "Server answers", "PASS", f"{(probe.get('version') or {}).get('name') or 'version not stated'}, "
                 f"{players.get('online', '?')} of {players.get('max', '?')} players online", elapsed)]
    steps = stages or (bot_engine.build_stage_preset(preset)["stages"] if preset.strip() else BASIC_STEPS)
    # Ask for a TPS measurement in every run, so that the report never needs a guess.
    if not any(step.get("action") == "assert_tps" for step in steps):
        steps = [*steps, {"name": "Server keeps 18 TPS", "action": "assert_tps", "min_tps": 18}]
    run = bot_engine.run_bot_stages(host=host, port=port, username=username, version=version, password=password,
                                    stages=steps, root_dir=kit_root)
    rows += [_row("bot", step["name"], step["status"], step["detail"], step["elapsed_ms"])
             for step in run.get("stages") or run["state"]["stages"]]
    if run.get("error"):
        rows.insert(1, _row("bot", "Bot joins", "FAIL" if run["verdict"] == "FAIL" else "NOT_RUN", run["error"]))
    elif bots > 1:
        rows.append(_run_pool(kit_root, host, port, version or str(run["state"]["version"]), bots, password))
    return rows, {"probe": probe, "bot": run}


def run_full_qa_lifecycle(
    *,
    project_name: str = "",
    server_host: str = "",
    server_port: int = 25565,
    mc_version: str = "",
    platform: str = "paper",
    bot_count: int = 1,
    host_ram_gb: float = 8.0,
    needs_visual_shaders: bool = False,
    plugins: list[str] | None = None,
    plugin_jar: str = "",
    accept_eula: bool = False,
    stages: list[dict[str, Any]] | None = None,
    bot_username: str = "MCKitQABot",
    bot_password: str = "",
    panel_domain: str = "",
    panel_type: str = "pterodactyl",
    preset: str = "",
    html_output_path: str = "",
    patched_config_path: str = "",
    kit_root: Path | None = None,
) -> dict[str, Any]:
    """Run every check that the arguments allow and return one verdict."""
    root = kit_root or Path(__file__).resolve().parents[1]
    bots = max(1, min(bot_pool_env.MAX_BOTS, int(bot_count)))
    rows: list[dict[str, Any]] = []
    phases: dict[str, Any] = {}
    if plugins:
        found, phases["plugin_list"] = _check_plugin_list(plugins, platform)
        rows += found
    if plugin_jar.strip():
        jar = Path(plugin_jar).expanduser().resolve()
        if not jar.is_file():
            raise FileNotFoundError(f"Plugin jar not found: {jar}")
        rows += _check_descriptor(jar, platform)
        found, phases["paper"] = _run_on_paper(jar, root, accept_eula, mc_version)
        rows += found
    server: dict[str, Any] = {}
    if server_host.strip():
        found, server = _test_server(kit_root=root, host=server_host.strip(), port=int(server_port), version=mc_version,
                                     preset=preset, stages=stages, bots=bots, username=bot_username, password=bot_password)
        rows += found
        phases["server"] = server["probe"]
    if needs_visual_shaders and rows:
        rows.append(_row("visual", "Shaders and models look right", "NOT_RUN",
                         "No Minecraft client was started; record yours with mc_bot_generate_fabric_capture_script."))
        phases["memory_estimate"] = bot_engine.plan_bot_resources(bot_count=bots, host_ram_gb=host_ram_gb, needs_shader_or_3d_render=True)
    if panel_domain.strip():
        phases["hosting_plan"] = hosting_bridge.build_hosting_connection_plan(domain=panel_domain, panel_type=panel_type)

    verdict = live_bot.verdict_of(rows)
    missing = [f"{row['name']}: {row['detail']}" for row in rows if row["status"] == "NOT_RUN"] if rows else [NOTHING_TO_TEST]
    bot = server.get("bot") or {}
    state = bot.get("state") or {}
    timings = (phases.get("paper") or {}).get("timings") or {}
    note = "Not everything was tested. " + " ".join(missing[:3]) if missing else ""
    target = f"{server_host.strip()}:{int(server_port)}" if server_host.strip() else ""
    version = str(state.get("version") or (phases.get("paper") or {}).get("minecraft") or "")
    pictures = [{"png_base64": bot["snapshot_png_base64"], "caption": "State of the bot after its last step"}] if bot.get("snapshot_png_base64") else None
    page = qa_report_html.generate_qa_html_report(
        title=f"{project_name.strip() or 'Minecraft'} test report", server_target=target, mc_version=version,
        bot_tier="tier1-protocol" if state else "", bot_ram_mb=state.get("ram_mb"), tps=state.get("tps"),
        mspt=timings.get("mspt_mean"), stages=rows, chat_log=state.get("chat"), snapshots_base64=pictures,
        output_path=html_output_path, note=note)
    if page["verdict"] != verdict:
        raise RuntimeError(f"report and result disagree: {page['verdict']} and {verdict}")
    picture = page.pop("preview_png_base64", "")
    page.pop("html", None)
    badge = page.pop("badge_json")

    rollback: dict[str, Any] = {"triggered": verdict == "FAIL" and bool(patched_config_path.strip()), "reason": "No rollback needed"}
    if rollback["triggered"]:
        rollback["reason"] = "A check failed after a config change; restore the backup with the call below."
        rollback["mcp_call"] = {"tool": "mc_sftp_operations",
                                "arguments": {"operation": "rollback_config", "remote_path": patched_config_path.strip()}}
    result: dict[str, Any] = {
        "ok": verdict == "PASS",
        "verdict": verdict,
        "project_name": project_name,
        "target": target or None,
        "minecraft_version": version or None,
        "measured": {"tps": state.get("tps"), "tps_window_seconds": state.get("tps_window_seconds"), "bot_ram_mb": state.get("ram_mb"),
                     "paper_run": timings or None},
        "checks": rows,
        "missing": missing,
        "badge_json": badge,
        "markdown_proof": bot_engine.export_redacted_markdown_summary(
            {"target": target, "tier": "tier1-protocol" if state else "", "stages": rows, "note": note}, (bot_password,) if bot_password else ()),
        "rollback_recovery_plan": rollback,
        "phases": phases,
        "html_report": page,
        "preview_png_base64": picture,
    }
    if verdict == "NOT_RUN":
        result["error"] = "NOT_RUN: " + " ".join(missing[:3])
    return result
