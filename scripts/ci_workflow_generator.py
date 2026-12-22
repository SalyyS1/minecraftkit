"""GitHub Actions workflow that tests a plugin jar on a real Paper server.

The workflow checks this repository out next to the plugin and runs ``showcase/qa/qa.py``: it reads
the jar, starts Paper on the runner, lets bots play a scenario, reads the log and exits with 1 when a
check fails. Two MCP tools share this module; they differ only in file name and extras.
"""

from __future__ import annotations

import json
import re
from pathlib import PurePosixPath
from typing import Any

import bot_pool_env

QA_SCRIPT = "showcase/qa/qa.py"
_JARS = {"gradle": ("./gradlew build --no-daemon", "build/libs"), "maven": ("mvn -B package", "target")}


def build_scenario(bots: int) -> dict[str, Any]:
    """The runner's scenario format: join, chat, walk, and rejoin three times to find leaks."""
    steps: list[dict[str, Any]] = [
        {"name": "Everyone is online", "do": "expect", "what": "online"},
        {"name": "Say something", "do": "chat", "say": "hello from {name}"},
        {"name": "Walk around", "do": "form", "shape": "circle", "center": [0, 0], "size": 8},
        {"name": "Mark cycle 0", "do": "console", "run": "qaprobe mark cycle0"},
    ]
    for cycle in (1, 2, 3):
        steps += [{"name": f"Rejoin {cycle}", "do": "rejoin"},
                  {"name": f"Mark cycle {cycle}", "do": "console", "run": f"qaprobe mark cycle{cycle}"}]
    steps.append({"name": "Nobody was lost", "do": "expect", "what": "online"})
    return {"name": "Smoke check", "description": "Works for any plugin: join, walk, chat, and rejoin three times.",
            "cast": {"count": bots, "prefix": "QaBot"}, "join": {"stagger_ms": 400}, "steps": steps}


def generate_paper_workflow(
    *,
    plugin_name: str,
    build_tool: str,
    mc_version: str,
    bots: int,
    accept_eula: bool,
    scenario_file: str = "",
    include_sarif: bool = False,
    include_report: bool = True,
    kit_ref: str = "main",
    filename: str = ".github/workflows/mckit-plugin-qa.yml",
) -> dict[str, Any]:
    """Return the workflow and, unless you bring your own, the scenario file it plays."""
    if not accept_eula:
        raise ValueError("The workflow starts a Minecraft server, so it needs your consent to the Minecraft EULA. "
                         "Read https://aka.ms/MinecraftEULA and pass accept_eula=true.")
    if mc_version != bot_pool_env.RUNNER_MC_VERSION:
        raise ValueError(f"The test runner starts Paper {bot_pool_env.RUNNER_MC_VERSION} only, not {mc_version}. "
                         "For other versions use mc_suite_generate_mcstage_suite.")
    tool = build_tool.strip().lower()
    if tool not in _JARS:
        raise ValueError("'build_tool' must be gradle or maven.")
    ref = bot_pool_env.checked_ref(kit_ref)
    name = re.sub(r"[^\w .+-]", "", plugin_name).strip() or "Plugin"
    build, folder = _JARS[tool]
    files: dict[str, str] = {}
    scenario = scenario_file.strip()
    if scenario:
        path = PurePosixPath(scenario)
        if path.is_absolute() or ".." in path.parts or not re.fullmatch(r"[\w./-]+\.json", scenario):
            raise ValueError("The scenario must be a .json file inside your repository, in the format of "
                             "bot/scenario-runner.mjs.")
    else:
        scenario = ".github/minecraft-qa-scenario.json"
        files[scenario] = json.dumps(build_scenario(max(1, min(bots, bot_pool_env.MAX_BOTS))), indent=2) + "\n"

    sarif_permission = "\n  security-events: write" if include_sarif else ""
    sarif_steps = """      - name: Read the bytecode for Folia and main-thread problems
        run: |
          python3 minecraftkit/scripts/studio_bridge.py call mc_devtest_audit_plugin_jar \\
            --json "{\\"jar_path\\": \\"$JAR\\", \\"sarif_out\\": \\"qa-report/bytecode.sarif\\"}"
      - uses: github/codeql-action/upload-sarif@v3
        with:
          sarif_file: qa-report/bytecode.sarif
""" if include_sarif else ""
    report_step = """      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: qa-report
          path: qa-report/
          if-no-files-found: warn
""" if include_report else ""
    files[filename] = f"""name: {name} on Paper {mc_version}

on:
  push:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read{sarif_permission}

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - uses: actions/setup-node@v4
        with:
          node-version: "22"
      - name: Build the plugin
        run: {build}
      - name: Find the jar
        run: |
          jar=$(find {folder} -maxdepth 1 -name '*.jar' ! -name '*-sources.jar' ! -name '*-javadoc.jar' ! -name 'original-*' | sort | head -n 1)
          test -n "$jar" || {{ echo "no jar in {folder}"; exit 1; }}
          echo "JAR=$PWD/$jar" >> "$GITHUB_ENV"
      - name: Get the test runner
        uses: actions/checkout@v4
        with:
          repository: {bot_pool_env.REPOSITORY}
          ref: {ref}
          path: minecraftkit
      - name: Install the bots
        run: npm install --omit=optional --no-audit --no-fund --prefix minecraftkit/bot
{sarif_steps}      - name: Start Paper, let the bots play, judge the result
        run: python3 minecraftkit/{QA_SCRIPT} "$JAR" --accept-eula --scenario "{scenario}" --out qa-report
{report_step}"""
    return {
        "ok": True,
        "filename": filename,
        "plugin_name": name,
        "build_tool": tool,
        "platforms": ["paper"],
        "mc_version": mc_version,
        "scenario_file": scenario,
        "files": files,
    }


def generate_ci_qa_workflow(
    *,
    plugin_name: str = "MyPlugin",
    build_tool: str = "gradle",
    platforms: list[str] | None = None,
    mc_version: str = bot_pool_env.RUNNER_MC_VERSION,
    bot_preset: str = "",
    concurrent_bots: int = 5,
    include_sarif: bool = True,
    include_html_proof: bool = True,
    accept_eula: bool = False,
    kit_ref: str = "main",
    scenario_file: str = "",
) -> dict[str, Any]:
    others = sorted({p.strip().lower() for p in platforms or ["paper"]} - {"paper"})
    if others:
        raise ValueError(f"The test runner starts Paper only, not {', '.join(others)}. "
                         "For other servers use mc_suite_generate_mcstage_suite.")
    if bot_preset:
        raise ValueError("The test runner does not read presets. Leave out 'bot_preset' to get a general scenario file, "
                         "which you can extend for your plugin.")
    return generate_paper_workflow(plugin_name=plugin_name, build_tool=build_tool, mc_version=mc_version,
                                   bots=int(concurrent_bots), accept_eula=accept_eula, include_sarif=include_sarif,
                                   include_report=include_html_proof, kit_ref=kit_ref, scenario_file=scenario_file)
