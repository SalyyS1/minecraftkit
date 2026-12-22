#!/usr/bin/env python3
"""Write site/tools.json: every MCP tool, in groups that a server owner understands.

Names and descriptions come from the server's own tool list, so the website cannot drift from what
the server offers. Only the grouping is kept here. The script stops when a tool has no group or a
group names a tool that no longer exists.

Usage::

    python3 scripts/export_tools.py           # write site/tools.json
    python3 scripts/export_tools.py --check   # exit 1 when the file is out of date

Output: ``[{"title": {"en", "vi"}, "tools": [{"name", "description"}]}]``
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import mcp_server  # noqa: E402

DEFAULT_OUTPUT = SCRIPTS_DIR.parent / "site" / "tools.json"

GROUPS: tuple[tuple[str, str, str], ...] = (
    ("Find and look up", "Tra cứu", """
        mc_route_skill mc_version_capabilities mc_search_api mc_inspect_type mc_list_plugins mc_search_sources
        mc_bot_probe_protocol_matrix"""),
    ("3D models", "Mô hình 3D", """
        mc_studio_prompt_to_3d mc_studio_generate_3d_asset mc_studio_voxel_sculpt_3d mc_studio_remake_model
        mc_studio_judge_model mc_studio_audit_3d_geometry mc_studio_render_blockbench_gifs mc_studio_export_bb_plugin"""),
    ("Pixel art, resource packs and data packs", "Pixel art, resource pack và data pack", """
        mc_studio_generate_2d_or_ui_pack mc_aseprite_status mc_aseprite_draw_sprite mc_aseprite_export_pack_asset
        mc_studio_compile_multiversion_pack mc_generate_pack_overlay mc_pack_validate_textures mc_pack_audit_bundle
        mc_pack_verify_parity mc_pack_deploy_custom_content mc_validate_item_components mc_audit_datapack
        mc_audit_datapack_integrity mc_audit_shader_pack"""),
    ("Plugin development", "Phát triển plugin", """
        mc_audit_gradle_build mc_ops_audit_plugin_yml mc_audit_paper_plugin_yml mc_devtest_audit_plugin_jar
        mc_folia_migration_advisor mc_analyze_folia_scheduler_trace mc_audit_server_exploits mc_audit_packet_codec
        mc_audit_sql_persistence mc_profile_chunk_io_barriers"""),
    ("Fabric and NeoForge mods", "Mod Fabric và NeoForge", """
        mc_mod_resolve_toolchain mc_mod_generate_scaffold mc_mod_inspect_jar"""),
    ("Check server and plugin settings", "Kiểm tra cấu hình server và plugin", """
        mc_audit_server_properties mc_ops_audit_paper_config mc_ops_audit_bukkit_spigot_yml mc_audit_plugin_matrix
        mc_audit_permissions_rbac mc_audit_database_pool mc_bot_diagnose_auth_plugin mc_bot_audit_anti_cheat_compat
        mc_audit_mythic_mmo_yaml mc_bot_audit_economy_config mc_bot_simulate_economy_stress mc_ops_audit_skript_code
        mc_ops_audit_worldguard_regions"""),
    ("Proxies and Bedrock players", "Proxy và người chơi Bedrock", """
        mc_audit_proxy_topology mc_ops_audit_velocity_config mc_ops_audit_geyser_config mc_ops_plan_proxy_migration"""),
    ("Crashes and lag", "Crash và giật lag", """
        mc_diagnose_crash_report mc_diagnose_server_log mc_ops_diagnose_spark_binary mc_ops_audit_spark_profile
        mc_audit_spark_flamegraph mc_correlate_spark_jfr_traces mc_ops_audit_spark_heap_summary
        mc_ops_audit_jvm_gc_log mc_bridge_plugin_query"""),
    ("Hosting, VPS and deployment", "Hosting, VPS và triển khai", """
        mc_hosting_connect_plan mc_hosting_server_action mc_hosting_console_stream_plan mc_sftp_operations
        mc_ops_rcon_execute mc_ops_profile_vault mc_ops_vps_ssh_preflight mc_ops_generate_systemd_unit
        mc_ops_generate_docker_stack"""),
    ("Worlds and backups", "Thế giới và sao lưu", """
        mc_world_audit_integrity mc_world_patch_anvil_mca mc_hosting_backup_verify mc_ops_audit_crontab_backups
        mc_ops_plan_disaster_recovery"""),
    ("Test bots", "Bot kiểm thử", """
        mc_bot_ping_server mc_bot_ping_bedrock mc_bot_fingerprint_server mc_bot_login_handshake_probe
        mc_bot_play_command_probe mc_bot_stress_benchmark mc_bot_run_stages mc_bot_generate_stage_preset
        mc_bot_export_stage_yaml mc_bot_validate_stage_yaml mc_bot_session_start mc_bot_session_action
        mc_bot_session_stop mc_bot_capture_timelapse mc_bot_inspect_session mc_bot_visual_diff
        mc_bot_plan_resources mc_bot_plan_multiserver_mesh mc_bot_plan_soak_test mc_bot_generate_docker_grid
        mc_bot_generate_cloud_deploy mc_bot_generate_fabric_capture_script"""),
    ("Test reports, releases and companion tools", "Báo cáo, phát hành và công cụ đi kèm", """
        mc_kit_self_doctor mc_suite_full_ecosystem_doctor mc_suite_catalog mc_suite_orchestrate mc_run_qa_pipeline
        mc_qa_run_full_lifecycle mc_suite_generate_mcstage_suite mc_bot_generate_ci_workflow
        mc_bot_generate_ci_matrix_workflow mc_bot_record_stage_gif mc_bot_compare_stage_runs
        mc_bot_export_markdown_proof mc_bot_generate_load_test_report mc_qa_generate_html_report
        mc_qa_generate_executive_scorecard mc_qa_generate_discord_webhook_payload mc_qa_generate_release_notes
        mc_publish_compile_bundle"""),
)


def build_groups(definitions: Any = mcp_server.TOOL_DEFINITIONS) -> list[dict[str, Any]]:
    """Return the groups with every tool exactly once, or raise ValueError naming the mismatch."""
    descriptions = {tool["name"]: tool["description"] for tool in definitions}
    placed = [name for _en, _vi, names in GROUPS for name in names.split()]
    problems = [f"no group: {name}" for name in descriptions if name not in placed]
    problems += [f"unknown tool: {name}" for name in placed if name not in descriptions]
    problems += [f"listed twice: {name}" for name in sorted(set(placed)) if placed.count(name) > 1]
    if problems:
        raise ValueError("Update GROUPS in scripts/export_tools.py: " + "; ".join(problems))
    return [
        {"title": {"en": en, "vi": vi},
         "tools": [{"name": name, "description": descriptions[name]} for name in names.split()]}
        for en, vi, names in GROUPS
    ]


def render() -> str:
    return json.dumps(build_groups(), indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="file to write (default: site/tools.json)")
    parser.add_argument("--check", action="store_true", help="only report whether the file is up to date")
    args = parser.parse_args(argv)
    text = render()
    if args.check:
        current = args.output.read_text(encoding="utf-8") if args.output.is_file() else ""
        if current != text:
            print(f"{args.output} is out of date; run: python3 scripts/export_tools.py", file=sys.stderr)
            return 1
        return 0
    args.output.write_text(text, encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
