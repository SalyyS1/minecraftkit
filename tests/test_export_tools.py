"""The website's tool list must match the MCP server."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import export_tools  # noqa: E402
import mcp_server  # noqa: E402
from tool_groups import CORE, SUPERSEDED  # noqa: E402


class ExportToolsTests(unittest.TestCase):
    def test_groups_cover_every_tool_once(self) -> None:
        groups = export_tools.build_groups()
        names = [tool["name"] for group in groups for tool in group["tools"]]
        self.assertEqual(sorted(names), sorted({tool["name"] for tool in mcp_server.TOOL_DEFINITIONS} - set(SUPERSEDED)))
        self.assertEqual({tool["name"] for group in groups for tool in group["tools"] if tool["core"]}, set(CORE))
        self.assertTrue(8 <= len(groups) <= 12)

    def test_a_tool_without_a_group_is_reported(self) -> None:
        extra = (*mcp_server.TOOL_DEFINITIONS, {"name": "mc_new_tool", "description": "x"})
        with self.assertRaisesRegex(ValueError, "no group: mc_new_tool"):
            export_tools.build_groups(extra)

    def test_site_file_is_current(self) -> None:
        self.assertEqual(export_tools.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
