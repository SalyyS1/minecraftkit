"""GitHub Actions workflow that plays your own bot scenario; see ci_workflow_generator."""

from __future__ import annotations

from typing import Any

import bot_pool_env
import ci_workflow_generator


def generate_bot_ci_workflow(
    *,
    plugin_name: str = "MyPlugin",
    build_tool: str = "gradle",
    mc_version: str = bot_pool_env.RUNNER_MC_VERSION,
    server_type: str = "paper",
    stage_file: str = "",
    concurrent_bots: int = 2,
    upload_html_proof: bool = True,
    accept_eula: bool = False,
    kit_ref: str = "main",
) -> dict[str, Any]:
    if server_type.strip().lower() != "paper":
        raise ValueError("The test runner starts Paper only. For other servers use mc_suite_generate_mcstage_suite.")
    return ci_workflow_generator.generate_paper_workflow(
        plugin_name=plugin_name, build_tool=build_tool, mc_version=mc_version, bots=int(concurrent_bots),
        accept_eula=accept_eula, scenario_file=stage_file, include_report=upload_html_proof, kit_ref=kit_ref,
        filename=".github/workflows/mckit-bot-qa.yml")
