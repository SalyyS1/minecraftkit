"""Which MCP tools a session lists, and the sections of the website's tool list.

A full ``tools/list`` costs every session a lot of context, so the server lists only CORE. Nothing is
lost by that: ``mc_find_tool`` finds every other tool in plain words, ``mc_run_tool`` runs the harmless ones
and ``mc_run_change`` those that change something. Experts can list more with ``--tools core,hosting`` or ``--tools all``, or with the environment variable
MINECRAFTKIT_TOOLS.
"""

from __future__ import annotations

from typing import Iterable

ENVIRONMENT_VARIABLE = "MINECRAFTKIT_TOOLS"
DEFAULT = "core"
# Reach every tool, listed or not; always in the list.
GATEWAY: tuple[str, ...] = ("mc_find_tool", "mc_run_tool", "mc_run_change")

# What most sessions use: look facts up, read a crash or a log, check a jar and a pack.
CORE: tuple[str, ...] = (*GATEWAY, *"""
    mc_route_skill mc_version_capabilities mc_search_api mc_inspect_type
    mc_diagnose_crash_report mc_diagnose_server_log
    mc_devtest_audit_plugin_jar mc_pack_validate_textures""".split())

# People allow a tool "always" with one click, so what a click on mc_run_tool allows must be harmless.
# Every tool is in exactly one of the next two lists; a tool in neither counts as one that changes things.
#
# HARMLESS tools read, calculate, ask a server for its status, or write new files the user asked for.
HARMLESS: frozenset[str] = frozenset("""
    mc_run_tool
    mc_find_tool mc_search_api mc_list_plugins mc_search_sources mc_version_capabilities mc_route_skill
    mc_folia_migration_advisor mc_diagnose_server_log mc_inspect_type mc_audit_gradle_build
    mc_audit_paper_plugin_yml mc_generate_pack_overlay mc_audit_server_properties mc_validate_item_components
    mc_diagnose_crash_report mc_audit_datapack mc_audit_spark_flamegraph mc_analyze_folia_scheduler_trace
    mc_audit_packet_codec mc_audit_sql_persistence mc_profile_chunk_io_barriers mc_correlate_spark_jfr_traces
    mc_bot_plan_resources mc_bot_ping_server mc_bot_inspect_session mc_bot_generate_docker_grid
    mc_hosting_connect_plan mc_suite_catalog mc_bridge_plugin_query mc_bot_session_stop mc_bot_capture_timelapse
    mc_bot_visual_diff mc_bot_ping_bedrock mc_bot_generate_stage_preset mc_hosting_console_stream_plan
    mc_suite_generate_mcstage_suite mc_bot_login_handshake_probe mc_bot_export_stage_yaml mc_qa_generate_html_report
    mc_hosting_backup_verify mc_pack_verify_parity mc_audit_plugin_matrix mc_bot_generate_cloud_deploy
    mc_audit_server_exploits mc_kit_self_doctor mc_world_audit_integrity mc_audit_proxy_topology
    mc_audit_datapack_integrity mc_bot_generate_ci_workflow mc_bot_record_stage_gif mc_ops_vps_ssh_preflight
    mc_bot_generate_fabric_capture_script mc_audit_permissions_rbac mc_bot_diagnose_auth_plugin
    mc_ops_generate_docker_stack mc_ops_audit_spark_profile mc_bot_simulate_economy_stress mc_audit_database_pool
    mc_qa_generate_release_notes mc_audit_shader_pack mc_bot_compare_stage_runs mc_bot_probe_protocol_matrix
    mc_suite_full_ecosystem_doctor mc_bot_fingerprint_server mc_bot_export_markdown_proof mc_bot_validate_stage_yaml
    mc_pack_audit_bundle mc_ops_audit_paper_config mc_ops_audit_velocity_config mc_ops_generate_systemd_unit
    mc_ops_plan_disaster_recovery mc_ops_audit_geyser_config mc_bot_audit_anti_cheat_compat mc_ops_audit_jvm_gc_log
    mc_audit_mythic_mmo_yaml mc_qa_generate_discord_webhook_payload mc_ops_plan_proxy_migration
    mc_bot_generate_load_test_report mc_ops_audit_crontab_backups mc_ops_audit_skript_code
    mc_bot_plan_multiserver_mesh mc_ops_audit_spark_heap_summary mc_bot_generate_ci_matrix_workflow
    mc_ops_audit_worldguard_regions mc_bot_audit_economy_config mc_ops_audit_bukkit_spigot_yml
    mc_ops_audit_plugin_yml mc_bot_plan_soak_test mc_qa_generate_executive_scorecard mc_mod_resolve_toolchain
    mc_mod_generate_scaffold mc_mod_inspect_jar mc_aseprite_status mc_aseprite_draw_sprite mc_pack_validate_textures
    mc_studio_generate_3d_asset mc_studio_render_blockbench_gifs mc_studio_audit_3d_geometry
    mc_studio_generate_2d_or_ui_pack mc_studio_compile_multiversion_pack mc_devtest_audit_plugin_jar
    mc_ops_diagnose_spark_binary mc_publish_compile_bundle mc_studio_prompt_to_3d mc_studio_voxel_sculpt_3d
    mc_studio_judge_model mc_studio_export_bb_plugin mc_studio_remake_model
""".split())

# CHANGES: they act on a server or a live world, edit existing files or saved settings, or run programs.
CHANGES: frozenset[str] = frozenset("""
    mc_hosting_server_action mc_sftp_operations mc_suite_orchestrate mc_run_qa_pipeline mc_ops_profile_vault
    mc_bot_session_start mc_bot_session_action mc_bot_run_stages mc_bot_play_command_probe mc_bot_stress_benchmark
    mc_ops_rcon_execute mc_qa_run_full_lifecycle mc_pack_deploy_custom_content mc_aseprite_export_pack_asset
    mc_world_patch_anvil_mca mc_run_change
""".split())

# Where harmless tools write. A path that exists already makes the call a change: it would replace files.
OUTPUT_ARGUMENTS: tuple[str, ...] = (
    "output", "output_path", "output_dir", "output_gif_path", "out_dir", "out_zip", "configs_out_dir",
    "render_preview_dir", "sarif_out",
)
# Arguments that turn a harmless call into a change whatever their value: they name a program to start.
PROGRAM_ARGUMENTS: tuple[str, ...] = ("aseprite_binary",)

# Old names whose work another tool does now. They still answer, but no list shows them.
SUPERSEDED: dict[str, str] = {
    "mc_bot_generate_ci_matrix_workflow": "mc_bot_generate_ci_workflow",
    "mc_ops_audit_bukkit_spigot_yml": "mc_ops_audit_paper_config",
}

# (id, English title, Vietnamese title, tool names)
GROUPS: tuple[tuple[str, str, str, str], ...] = (
    ("lookup", "Find and look up", "Tra cứu", """
        mc_find_tool mc_run_tool mc_run_change mc_route_skill mc_version_capabilities mc_search_api mc_inspect_type mc_list_plugins mc_search_sources
        mc_bot_probe_protocol_matrix"""),
    ("models", "3D models", "Mô hình 3D", """
        mc_studio_prompt_to_3d mc_studio_generate_3d_asset mc_studio_voxel_sculpt_3d mc_studio_remake_model
        mc_studio_judge_model mc_studio_audit_3d_geometry mc_studio_render_blockbench_gifs mc_studio_export_bb_plugin"""),
    ("packs", "Pixel art, resource packs and data packs", "Pixel art, resource pack và data pack", """
        mc_studio_generate_2d_or_ui_pack mc_aseprite_status mc_aseprite_draw_sprite mc_aseprite_export_pack_asset
        mc_studio_compile_multiversion_pack mc_generate_pack_overlay mc_pack_validate_textures mc_pack_audit_bundle
        mc_pack_verify_parity mc_pack_deploy_custom_content mc_validate_item_components mc_audit_datapack
        mc_audit_datapack_integrity mc_audit_shader_pack"""),
    ("plugins", "Plugin development", "Phát triển plugin", """
        mc_audit_gradle_build mc_ops_audit_plugin_yml mc_audit_paper_plugin_yml mc_devtest_audit_plugin_jar
        mc_folia_migration_advisor mc_analyze_folia_scheduler_trace mc_audit_server_exploits mc_audit_packet_codec
        mc_audit_sql_persistence mc_profile_chunk_io_barriers"""),
    ("mods", "Fabric and NeoForge mods", "Mod Fabric và NeoForge", """
        mc_mod_resolve_toolchain mc_mod_generate_scaffold mc_mod_inspect_jar"""),
    ("config", "Check server and plugin settings", "Kiểm tra cấu hình server và plugin", """
        mc_audit_server_properties mc_ops_audit_paper_config mc_audit_plugin_matrix
        mc_audit_permissions_rbac mc_audit_database_pool mc_bot_diagnose_auth_plugin mc_bot_audit_anti_cheat_compat
        mc_audit_mythic_mmo_yaml mc_bot_audit_economy_config mc_bot_simulate_economy_stress mc_ops_audit_skript_code
        mc_ops_audit_worldguard_regions"""),
    ("proxy", "Proxies and Bedrock players", "Proxy và người chơi Bedrock", """
        mc_audit_proxy_topology mc_ops_audit_velocity_config mc_ops_audit_geyser_config mc_ops_plan_proxy_migration"""),
    ("performance", "Crashes and lag", "Crash và giật lag", """
        mc_diagnose_crash_report mc_diagnose_server_log mc_ops_diagnose_spark_binary mc_ops_audit_spark_profile
        mc_audit_spark_flamegraph mc_correlate_spark_jfr_traces mc_ops_audit_spark_heap_summary
        mc_ops_audit_jvm_gc_log mc_bridge_plugin_query"""),
    ("hosting", "Hosting, VPS and deployment", "Hosting, VPS và triển khai", """
        mc_hosting_connect_plan mc_hosting_server_action mc_hosting_console_stream_plan mc_sftp_operations
        mc_ops_rcon_execute mc_ops_profile_vault mc_ops_vps_ssh_preflight mc_ops_generate_systemd_unit
        mc_ops_generate_docker_stack"""),
    ("worlds", "Worlds and backups", "Thế giới và sao lưu", """
        mc_world_audit_integrity mc_world_patch_anvil_mca mc_hosting_backup_verify mc_ops_audit_crontab_backups
        mc_ops_plan_disaster_recovery"""),
    ("bots", "Test bots", "Bot kiểm thử", """
        mc_bot_ping_server mc_bot_ping_bedrock mc_bot_fingerprint_server mc_bot_login_handshake_probe
        mc_bot_play_command_probe mc_bot_stress_benchmark mc_bot_run_stages mc_bot_generate_stage_preset
        mc_bot_export_stage_yaml mc_bot_validate_stage_yaml mc_bot_session_start mc_bot_session_action
        mc_bot_session_stop mc_bot_capture_timelapse mc_bot_inspect_session mc_bot_visual_diff
        mc_bot_plan_resources mc_bot_plan_multiserver_mesh mc_bot_plan_soak_test mc_bot_generate_docker_grid
        mc_bot_generate_cloud_deploy mc_bot_generate_fabric_capture_script"""),
    ("reports", "Test reports, releases and companion tools", "Báo cáo, phát hành và công cụ đi kèm", """
        mc_kit_self_doctor mc_suite_full_ecosystem_doctor mc_suite_catalog mc_suite_orchestrate mc_run_qa_pipeline
        mc_qa_run_full_lifecycle mc_suite_generate_mcstage_suite mc_bot_generate_ci_workflow
        mc_bot_record_stage_gif mc_bot_compare_stage_runs
        mc_bot_export_markdown_proof mc_bot_generate_load_test_report mc_qa_generate_html_report
        mc_qa_generate_executive_scorecard mc_qa_generate_discord_webhook_payload mc_qa_generate_release_notes
        mc_publish_compile_bundle"""),
)

GROUP_IDS: tuple[str, ...] = tuple(group[0] for group in GROUPS)


def split(selection: str) -> list[str]:
    """Return the parts of ``core,hosting``; raise ValueError naming the first unknown one."""
    parts = [part.strip().lower() for part in selection.split(",") if part.strip()]
    for part in parts:
        if part not in ("all", "core", *GROUP_IDS):
            raise ValueError(f"Unknown tool group '{part}'. Use all, core or: {', '.join(GROUP_IDS)}.")
    return parts or [DEFAULT]


def names(selection: Iterable[str]) -> set[str]:
    """Return the tools of the chosen groups; the gateway is always among them."""
    chosen = set(GATEWAY)
    for part in selection:
        if part == "core":
            chosen.update(CORE)
        for group in GROUPS:
            if part in ("all", group[0]):
                chosen.update(group[3].split())
    return chosen
