"""Every tool is reachable in plain words and through one call, in MCP and from the command line."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import mcp_server  # noqa: E402
import tool_finder  # noqa: E402
import tool_gateway  # noqa: E402
import tool_groups  # noqa: E402

# What people write, and the tools of which one must be among the first three answers.
PHRASES: tuple[tuple[str, str], ...] = (
    ("my server is lagging", "mc_ops_diagnose_spark_binary mc_ops_audit_spark_profile"),
    ("tps drops to 12 when 30 people are on", "mc_ops_diagnose_spark_binary mc_ops_audit_spark_profile mc_bridge_plugin_query"),
    ("there is a lag spike every few minutes", "mc_correlate_spark_jfr_traces"),
    ("ram keeps growing until the server dies", "mc_ops_audit_spark_heap_summary"),
    ("the game crashes when I open the menu", "mc_diagnose_crash_report"),
    ("server wont start, red text in console", "mc_diagnose_server_log"),
    ("players can dupe items in my shop", "mc_audit_server_exploits"),
    ("someone found an infinite money trick", "mc_bot_simulate_economy_stress"),
    ("resource pack broken, everything is purple and black", "mc_pack_validate_textures"),
    ("it says my pack was made for an older version", "mc_generate_pack_overlay"),
    ("itemsadder items look wrong", "mc_pack_verify_parity mc_pack_deploy_custom_content"),
    ("datapack is not loading", "mc_audit_datapack_integrity"),
    ("shader does not compile", "mc_audit_shader_pack"),
    ("upload my plugin to the host", "mc_sftp_operations"),
    ("restart my server on pterodactyl", "mc_hosting_server_action"),
    ("how much ram do I need on a vps", "mc_ops_vps_ssh_preflight"),
    ("backup my world every night", "mc_ops_plan_disaster_recovery"),
    ("my world is corrupted, chunks are missing", "mc_world_audit_integrity"),
    ("remove all spawners from the world, replace blocks", "mc_world_patch_anvil_mca"),
    ("phone players cannot join", "mc_ops_audit_geyser_config"),
    ("players cannot connect to the server", "mc_bot_login_handshake_probe"),
    ("is my server online right now", "mc_bot_ping_server"),
    ("two plugins do not work together", "mc_audit_plugin_matrix"),
    ("test my plugin with a fake player", "mc_bot_run_stages mc_qa_run_full_lifecycle"),
    ("make my plugin work on folia", "mc_folia_migration_advisor"),
    ("gradle build failed", "mc_audit_gradle_build"),
    ("make a 3d model of a sword", "mc_studio_prompt_to_3d mc_studio_generate_3d_asset"),
    ("the faces of my model are flickering", "mc_studio_audit_3d_geometry"),
    ("I want to start a fabric mod", "mc_mod_generate_scaffold"),
    ("people get kicked by the anticheat for no reason", "mc_bot_audit_anti_cheat_compat"),
    ("everyone can break blocks at spawn", "mc_ops_audit_worldguard_regions"),
    ("write a changelog for my update", "mc_qa_generate_release_notes"),
    ("resorce pack validtion", "mc_pack_validate_textures"),
    ("server bị lag quá", "mc_ops_diagnose_spark_binary mc_ops_audit_spark_profile"),
    ("em bị văng game khi vào server", "mc_diagnose_crash_report"),
    ("server không khởi động được, console toàn chữ đỏ", "mc_diagnose_server_log"),
    ("người chơi nhân đồ trong server", "mc_audit_server_exploits"),
    ("texture bị tím đen", "mc_pack_validate_textures"),
    ("resource pack của mình bị lỗi", "mc_pack_validate_textures"),
    ("làm sao đưa plugin lên server", "mc_sftp_operations"),
    ("khởi động lại server trên hosting", "mc_hosting_server_action"),
    ("bạn bè không vào được server", "mc_bot_login_handshake_probe"),
    ("sao luu world tu dong", "mc_ops_plan_disaster_recovery"),
    ("tạo model 3d con rồng", "mc_studio_prompt_to_3d mc_studio_generate_3d_asset"),
    ("bảo vệ spawn không cho phá", "mc_ops_audit_worldguard_regions"),
    ("thuê vps bao nhiêu ram là đủ", "mc_ops_vps_ssh_preflight"),
    ("plugin của em không load", "mc_ops_audit_plugin_yml"),
    ("server mình bị lỗi", "mc_diagnose_server_log"),
    ("lỗi đỏ", "mc_diagnose_server_log"),
    ("đọc log giúp em", "mc_diagnose_server_log"),
    ("nhạc nền", "mc_route_skill"),
    ("add music to my spawn", "mc_route_skill"),
    ("players cant join thru velocity", "mc_ops_audit_velocity_config mc_audit_proxy_topology"),
    ("make bots join my server", "mc_bot_run_stages mc_bot_session_start"),
    ("cho 5 con bot vô server", "mc_bot_run_stages mc_bot_session_start"),
    ("enter my server with a bot and open the shop", "mc_bot_run_stages mc_bot_session_start"),
    ("make a report of my load test", "mc_bot_generate_load_test_report"),
    ("không vào được server qua velocity", "mc_ops_audit_velocity_config mc_audit_proxy_topology"),
    ("our bungeecord proxy kicks everybody", "mc_ops_audit_velocity_config mc_audit_proxy_topology"),
    ("ai cũng dùng được lệnh admin là sao", "mc_audit_permissions_rbac"),
    ("normal players can use admin commands", "mc_audit_permissions_rbac"),
)

# Written before the matching was tuned and never tuned on: the honest measure. Do not add keywords for
# these; when the matching changes, replace them with new phrases instead. Measured: 9 of 9; a tenth
# phrase was missed, and moved to PHRASES when the matching learned it.
HELD_OUT: tuple[tuple[str, str], ...] = (
    ("our bungee network lets people in with someone elses name", "mc_audit_proxy_topology mc_ops_audit_velocity_config"),
    ("have three bots walk around and chat on my test server", "mc_bot_run_stages mc_bot_session_start mc_bot_session_action"),
    ("the villagers in my shop give items for free", "mc_bot_audit_economy_config mc_bot_simulate_economy_stress mc_audit_server_exploits"),
    ("why did my minecraft close by itself with exit code 1", "mc_diagnose_crash_report"),
    ("half of my custom swords show up as missing textures", "mc_pack_validate_textures mc_pack_verify_parity"),
    ("i want the server to run on my linux box and come back after power loss", "mc_ops_generate_systemd_unit"),
    ("cho bot vào server rồi gõ lệnh /shop", "mc_bot_run_stages mc_bot_play_command_probe mc_bot_session_start"),
    ("người chơi vào qua velocity bị kick", "mc_ops_audit_velocity_config mc_audit_proxy_topology"),
    ("gửi file plugin mới lên hosting rồi khởi động lại", "mc_sftp_operations mc_hosting_server_action"),
)


def call(server: mcp_server.MinecraftKitMcpServer, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    return json.loads(server.handle_message(json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}})))["result"]


def read(result: dict[str, Any]) -> dict[str, Any]:
    return json.loads(result["content"][0]["text"])


class FindToolTests(unittest.TestCase):
    def test_plain_words_find_the_right_tool(self) -> None:
        misses = []
        for need, accepted in PHRASES:
            found = [tool["name"] for tool in tool_gateway.find(need, 3)["tools"]]
            if not set(found) & set(accepted.split()):
                misses.append(f"{need!r}: {found}")
        self.assertEqual(misses, [])

    def test_the_first_answer_is_usually_right(self) -> None:
        first = [tool_gateway.find(need, 1)["tools"] for need, _ in PHRASES]
        right = sum(bool(tools) and tools[0]["name"] in accepted.split() for tools, (_, accepted) in zip(first, PHRASES))
        self.assertGreaterEqual(right / len(PHRASES), 0.85)

    def test_phrases_nobody_tuned_on(self) -> None:
        hits = sum(bool({tool["name"] for tool in tool_gateway.find(need, 3)["tools"]} & set(accepted.split()))
                   for need, accepted in HELD_OUT)
        self.assertGreaterEqual(hits, len(HELD_OUT) - 1)

    def test_every_tool_has_words_and_is_found_by_its_name(self) -> None:
        names = tool_groups.names(["all"]) - set(tool_groups.GATEWAY)
        self.assertEqual(set(tool_finder.KEYWORDS), names)
        for name in names:
            self.assertEqual(tool_gateway.find(name, 1)["tools"][0]["name"], name)

    def test_answers_hold_all_that_a_call_needs(self) -> None:
        answer = tool_gateway.find("send a console command over rcon", 2)
        self.assertEqual(len(answer["tools"]), 2)
        best = answer["tools"][0]
        self.assertEqual(best["name"], "mc_ops_rcon_execute")
        self.assertEqual(best["run_with"], "mc_run_change")
        self.assertIn("password", best["arguments"]["properties"])
        self.assertEqual(tool_gateway.find("read a crash report", 1)["tools"][0]["run_with"], "mc_run_tool")

    def test_nonsense_gives_no_tool_but_a_next_step(self) -> None:
        for need in ("let somebody play my server", "cho người lạ chơi thử", "is my map fun", "chơi có vui không", "would people like my server"):      # no bot, a player with a mind
            answer = tool_gateway.find(need)
            self.assertEqual((answer["tools"], [g["guide"] for g in answer["guides"]]), ([], ["references/player-with-a-mind.md"]), need)
        for need in ("let bots join", "test my plugin with a fake player", "how many players can it take", "make a fun map"):
            self.assertNotIn("references/player-with-a-mind.md", [g["guide"] for g in tool_gateway.find(need)["guides"]], need)
        answer = tool_gateway.find("qwrtz plmokn")
        self.assertEqual(answer["tools"], [])
        self.assertIn("other words", answer["note"])


class RunToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = mcp_server.MinecraftKitMcpServer(ROOT)

    def test_the_answer_is_the_same_as_from_a_direct_call(self) -> None:
        for name, arguments in (
            ("mc_bot_probe_protocol_matrix", {}),
            ("mc_ops_audit_skript_code", {}),                          # missing argument
            ("mc_ops_audit_skript_code", {"skript_text": 5}),          # wrong type
            ("mc_ops_audit_skript_code", {"script": "on join:"}),      # unknown argument
            ("mc_ops_audit_bukkit_spigot_yml", {"config_text": "bungeecord: true"}),  # an old name
            ("mc_bot_inspect_session", {"state": {"username": "Bot"}}),  # answers with a picture
        ):
            with self.subTest(name=name, arguments=arguments):
                direct = call(self.server, name, arguments)
                through = call(self.server, "mc_run_tool", {"name": name, "arguments": arguments})
                self.assertEqual(through, direct)
                self.assertEqual([part["type"] for part in through["content"]],
                                 ["text", "image"] if name == "mc_bot_inspect_session" else ["text"])

    def test_nothing_is_sent_without_dry_run_false(self) -> None:
        with mock.patch("socket.create_connection", side_effect=AssertionError("a connection was opened")):
            result = call(self.server, "mc_run_change", {
                "name": "mc_ops_rcon_execute", "arguments": {"host": "127.0.0.1", "command": "stop"}})
        self.assertFalse(result["isError"], result)
        self.assertTrue(read(result)["dry_run"])

    def test_unknown_names_get_a_suggestion(self) -> None:
        result = call(self.server, "mc_run_tool", {"name": "mc_ops_rcon_exec", "arguments": {}})
        self.assertTrue(result["isError"])
        self.assertIn("mc_ops_rcon_execute", result["content"][0]["text"])

    def test_the_gateway_does_not_call_itself(self) -> None:
        for outer in ("mc_run_tool", "mc_run_change"):
            for inner in ("mc_run_tool", "mc_run_change"):
                result = call(self.server, outer, {"name": inner, "arguments": {"name": "mc_ops_rcon_execute"}})
                self.assertTrue(result["isError"])
                self.assertIn("the tool that does the work", result["content"][0]["text"])

    def test_clients_are_told_which_one_can_change_things(self) -> None:
        tools = {tool["name"]: tool["annotations"] for tool in mcp_server.TOOL_DEFINITIONS}
        self.assertEqual(tools["mc_run_tool"], {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": True})
        self.assertEqual(tools["mc_run_change"], {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": True})
        self.assertTrue(tools["mc_find_tool"]["readOnlyHint"])


class ChangeTests(unittest.TestCase):
    """What a user allows for ever with one click on mc_run_tool must be harmless."""

    def setUp(self) -> None:
        self.server = mcp_server.MinecraftKitMcpServer(ROOT)

    def test_every_tool_is_classed_exactly_once(self) -> None:
        names = {tool["name"] for tool in mcp_server.TOOL_DEFINITIONS}
        unclassed = names - tool_groups.HARMLESS - tool_groups.CHANGES
        self.assertEqual(set(), unclassed, "add these to HARMLESS or CHANGES in scripts/tool_groups.py")
        self.assertEqual(set(), tool_groups.HARMLESS & tool_groups.CHANGES)
        self.assertEqual(names, tool_groups.HARMLESS | tool_groups.CHANGES)

    def test_the_classes_agree_with_what_clients_are_told(self) -> None:
        for tool in mcp_server.TOOL_DEFINITIONS:
            if tool["name"] in tool_groups.CHANGES:
                self.assertFalse(tool["annotations"]["readOnlyHint"], tool["name"])
            else:
                self.assertFalse(tool["annotations"].get("destructiveHint", False), tool["name"])

    def test_every_writing_argument_of_a_harmless_tool_is_watched(self) -> None:
        known = {*tool_groups.OUTPUT_ARGUMENTS, *tool_groups.PROGRAM_ARGUMENTS, "overwrite"}
        for tool in mcp_server.TOOL_DEFINITIONS:
            if tool["name"] in tool_groups.HARMLESS:
                writing = {name for name in tool["inputSchema"]["properties"]
                           if name.split("_")[0] in ("out", "output", "overwrite", "write", "save")
                           or name.endswith(("_out", "_binary", "_out_dir", "_preview_dir"))}
                self.assertEqual(set(), writing - known, tool["name"])

    def test_no_change_gets_through_mc_run_tool(self) -> None:
        for name in tool_groups.CHANGES - {"mc_run_change"}:
            with self.subTest(name=name), mock.patch.dict(self.server._handlers, {name: mock.Mock(side_effect=AssertionError)}):
                result = call(self.server, "mc_run_tool", {"name": name, "arguments": {"dry_run": False}})
                self.assertTrue(result["isError"])
                self.assertIn("mc_run_change", result["content"][0]["text"])

    def test_a_tool_without_a_class_counts_as_a_change(self) -> None:
        self.assertIsNotNone(tool_gateway.change_reason("mc_brand_new", {}))

    def test_a_harmless_call_through_mc_run_change_names_the_other_one(self) -> None:
        result = call(self.server, "mc_run_change", {"name": "mc_bot_probe_protocol_matrix", "arguments": {}})
        self.assertTrue(result["isError"])
        self.assertIn("mc_run_tool", result["content"][0]["text"])

    def test_replacing_a_file_is_a_change_and_a_new_file_is_not(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "report.html"
            arguments = {"title": "Demo", "output_path": str(page)}
            made = call(self.server, "mc_run_tool", {"name": "mc_qa_generate_html_report", "arguments": arguments})
            self.assertFalse(made["isError"], made["content"][0]["text"])
            page.write_text("mine", encoding="utf-8")
            refused = call(self.server, "mc_run_tool", {"name": "mc_qa_generate_html_report", "arguments": arguments})
            self.assertTrue(refused["isError"])
            self.assertIn("mc_run_change", refused["content"][0]["text"])
            self.assertEqual(page.read_text(encoding="utf-8"), "mine")
            agreed = call(self.server, "mc_run_change", {"name": "mc_qa_generate_html_report", "arguments": arguments})
            self.assertFalse(agreed["isError"])
            self.assertNotEqual(page.read_text(encoding="utf-8"), "mine")

    def test_side_outputs_and_programs_count_too(self) -> None:
        reason = tool_gateway.change_reason
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            draw = {"spec": {}, "output": str(base / "sword.aseprite")}
            self.assertIsNone(reason("mc_aseprite_draw_sprite", draw))
            self.assertIsNotNone(reason("mc_aseprite_draw_sprite", {**draw, "aseprite_binary": "/bin/sh"}))
            self.assertIsNotNone(reason("mc_aseprite_status", {"aseprite_binary": "/bin/sh"}))
            (base / "sword.sheet.png").write_bytes(b"mine")
            self.assertIsNotNone(reason("mc_aseprite_draw_sprite", draw))
            pack = {"assets_dir": folder, "out_zip": str(base / "new" / "pack.zip")}
            self.assertIsNone(reason("mc_studio_compile_multiversion_pack", pack))
            self.assertIsNotNone(reason("mc_studio_compile_multiversion_pack", {"assets_dir": folder}))
            (base / "new" / "pack_server_configs").mkdir(parents=True)
            (base / "new" / "pack_server_configs" / "mine.yml").write_text("x", encoding="utf-8")
            self.assertIsNotNone(reason("mc_studio_compile_multiversion_pack", pack))
            (base / "link").symlink_to(base / "missing")
            self.assertIsNotNone(reason("mc_studio_prompt_to_3d", {"out_dir": str(base / "link")}))
            self.assertIsNone(reason("mc_studio_prompt_to_3d", {"out_dir": str(base / "empty")}))


class MessageTests(unittest.TestCase):
    def test_instructions_are_three_sentences_about_the_gateway(self) -> None:
        text = mcp_server.MinecraftKitMcpServer(ROOT)._initialize({})["instructions"]
        self.assertEqual(text.count(". ") + 1, 3)
        self.assertIn("mc_find_tool", text)
        self.assertIn("mc_run_tool", text)
        self.assertIn("mc_run_change", text)

    def test_no_message_asks_to_switch_something_on(self) -> None:
        texts = [mcp_server.MinecraftKitMcpServer(ROOT)._initialize({})["instructions"], tool_gateway.find("lag")["note"],
                 tool_gateway.find("qwrtz plmokn")["note"]]
        texts += [tool["description"] for tool in mcp_server.TOOL_DEFINITIONS]
        for text in texts:
            self.assertNotRegex(text.lower(), r"--tools|minecraftkit_tools|tool group|enable (the|a) (tool|group)|restart the mcp")


class CommandLineTests(unittest.TestCase):
    def run_cli(self, *arguments: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, "-B", str(SCRIPTS / "tool_gateway.py"), *arguments], input=stdin,
                              capture_output=True, text=True, encoding="utf-8", timeout=60, check=False)

    def test_find_and_run(self) -> None:
        found = self.run_cli("find", "server", "bị", "lag", "--limit", "2")
        self.assertEqual(found.returncode, 0, found.stderr)
        self.assertEqual(len(json.loads(found.stdout)["tools"]), 2)
        ran = self.run_cli("run", "mc_ops_audit_skript_code", "--json", "-", stdin='{"skript_text": "on join:\\n\\tstop"}')
        self.assertEqual(ran.returncode, 0, ran.stderr)
        self.assertIn("grade", json.loads(ran.stdout))

    def test_arguments_can_come_from_a_file_and_pictures_become_files(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "arguments.json"
            source.write_text('{"state": {"username": "Bot"}}', encoding="utf-8")
            result = self.run_cli("run", "mc_bot_inspect_session", "--json", f"@{source}", "--pictures", folder)
            self.assertEqual(result.returncode, 0, result.stderr)
            pictures = list(Path(folder).glob("*.png"))
            self.assertEqual(len(pictures), 1)
            self.assertIn(str(pictures[0]), result.stderr)
            self.assertTrue(pictures[0].read_bytes().startswith(b"\x89PNG"))

    def test_mistakes_are_explained(self) -> None:
        for arguments, code, message in (
            (("run", "mc_ops_audit_skript_code"), 1, "skript_text"),
            (("run", "mc_ops_audit_skript_code", "--json", "{bad"), 2, "not valid JSON"),
            (("run", "mc_ops_audit_skript_code", "--json", "[1]"), 2, "JSON object"),
            (("run", "mc_nothing"), 1, "no tool"),
            (("change", "mc_bot_session_start", "--json", "{}"), 1, "mc_bot_run_stages"),
            (("run", "mc_ops_rcon_execute", "--json", '{"command": "stop"}'), 1, "tool change"),
            (("change", "mc_ops_audit_skript_code", "--json", '{"skript_text": "x"}'), 1, "tool run"),
        ):
            with self.subTest(arguments=arguments):
                result = self.run_cli(*arguments)
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                self.assertIn(message, result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
