"""Which tools a session sees: the small default list, the groups, and old names that still answer."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import mcp_server  # noqa: E402
import tool_groups  # noqa: E402

MAX_DEFAULT_LIST_BYTES = 12_000
DEFINED = {tool["name"] for tool in mcp_server.TOOL_DEFINITIONS}


def request(method: str, params: dict[str, Any] | None = None) -> str:
    return json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})


def call(server: mcp_server.MinecraftKitMcpServer, name: str, arguments: dict[str, Any]) -> tuple[Any, bool]:
    result = json.loads(server.handle_message(request("tools/call", {"name": name, "arguments": arguments})))["result"]
    return json.loads(result["content"][0]["text"]), result["isError"]


class ToolGroupTests(unittest.TestCase):
    def names(self, selection: str) -> set[str]:
        return {tool["name"] for tool in mcp_server.MinecraftKitMcpServer(ROOT, tools=selection).listed_tools()}

    def test_the_default_list_is_the_core_and_small(self) -> None:
        server = mcp_server.MinecraftKitMcpServer(ROOT)
        answer = server.handle_message(request("tools/list"))
        self.assertEqual({tool["name"] for tool in json.loads(answer)["result"]["tools"]}, set(tool_groups.CORE))
        self.assertLessEqual(len(tool_groups.CORE), 14)
        self.assertLess(len(answer.encode("utf-8")), MAX_DEFAULT_LIST_BYTES)

    def test_groups_hold_every_tool_that_is_not_superseded(self) -> None:
        self.assertEqual(self.names("all"), DEFINED - set(tool_groups.SUPERSEDED))
        self.assertEqual(set().union(*(self.names(group) for group in tool_groups.GROUP_IDS)), self.names("all"))
        self.assertLessEqual(set(tool_groups.CORE), DEFINED)

    def test_selections_can_be_combined(self) -> None:
        self.assertEqual(self.names("core, Hosting"), self.names("core") | self.names("hosting"))
        with self.assertRaisesRegex(ValueError, "Unknown tool group 'maps'.*hosting"):
            tool_groups.split("core,maps")

    def test_a_tool_outside_the_list_still_answers(self) -> None:
        server = mcp_server.MinecraftKitMcpServer(ROOT)
        self.assertNotIn("mc_bot_probe_protocol_matrix", tool_groups.CORE)
        payload, is_error = call(server, "mc_bot_probe_protocol_matrix", {})
        self.assertFalse(is_error, payload)

    def test_command_line_wins_over_the_environment(self) -> None:
        def count(arguments: list[str], environment: str) -> int:
            result = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "mcp_server.py"), *arguments], input=request("tools/list") + "\n",
                capture_output=True, text=True, check=True, timeout=60,
                env={**os.environ, tool_groups.ENVIRONMENT_VARIABLE: environment})
            return len(json.loads(result.stdout)["result"]["tools"])

        self.assertEqual(count([], "worlds"), len(self.names("worlds")))
        self.assertEqual(count(["--tools", "mods"], "worlds"), len(self.names("mods")))
        self.assertEqual(count([], ""), len(tool_groups.CORE))


class SupersededToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = mcp_server.MinecraftKitMcpServer(ROOT)

    def test_the_ci_tool_takes_an_own_scenario_like_the_old_one(self) -> None:
        arguments = {"accept_eula": True, "stage_file": "qa/shop.json"}
        for name in ("mc_bot_generate_ci_workflow", "mc_bot_generate_ci_matrix_workflow"):
            payload, is_error = call(self.server, name, arguments)
            self.assertFalse(is_error, payload)
            self.assertEqual(payload["scenario_file"], "qa/shop.json")
            self.assertEqual(len(payload["files"]), 1)

    def test_the_paper_check_covers_the_old_spigot_check(self) -> None:
        text = ("spawn-limits:\n  monsters: 90\nentity-activation-range:\n  monsters: 40\n"
                "merge-radius:\n  item: 1.0\nmob-spawn-range: 8\nbungeecord: true\n")
        old, _ = call(self.server, "mc_ops_audit_bukkit_spigot_yml", {"config_text": text})
        new, _ = call(self.server, "mc_ops_audit_paper_config", {"config_text": text})
        self.assertEqual([item["rule_id"] for item in old["findings"]], [f"SPG-00{number}" for number in range(1, 6)])
        rules = [item["rule_id"] for item in new["findings"]]
        self.assertEqual(sorted(rules), ["CFG-003", "SPG-002", "SPG-003", "SPG-004", "SPG-005"])
        self.assertFalse(new["ok"])


if __name__ == "__main__":
    unittest.main()
