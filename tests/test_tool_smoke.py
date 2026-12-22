"""Call every MCP tool over stdio the way a client does, without the slow model generators."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import mcp_server  # noqa: E402
import tool_smoke  # noqa: E402


class ToolSmokeTests(unittest.TestCase):
    def test_every_tool_has_a_smoke_case(self) -> None:
        listed = {tool["name"] for tool in mcp_server.TOOL_DEFINITIONS}
        self.assertEqual(set(tool_smoke.build_cases()), listed)

    def test_every_tool_works_or_fails_with_a_readable_message(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mckit-smoke-test-") as folder:
            smoke = tool_smoke.Smoke(ROOT, Path(folder).resolve(), timeout=60)
            try:
                results = smoke.run(fast=True)
            finally:
                smoke.stop()
        failures = [f"{item.tool} [{item.label}]: {'; '.join(item.problems)}: {item.message}"
                    for item in results if item.problems]
        self.assertEqual(failures, [])
        self.assertGreaterEqual(len({item.tool for item in results}), len(mcp_server.TOOL_DEFINITIONS) - 1)

    def test_raw_exception_text_counts_as_a_crash(self) -> None:
        def answer(text: str, is_error: bool) -> dict[str, object]:
            return {"result": {"content": [{"type": "text", "text": text}], "isError": is_error}}

        self.assertEqual(tool_smoke.classify(answer("KeyError: 'x'", True))[0], tool_smoke.CRASH)
        self.assertEqual(tool_smoke.classify(answer("'host' is missing.", True))[0], tool_smoke.CLEAN_ERROR)
        self.assertEqual(tool_smoke.classify(answer('{"ok": true}', False))[0], tool_smoke.OK)
        self.assertEqual(
            tool_smoke.classify(answer('{"ok": false, "error": "OSError: [Errno 5] x"}', False))[0], tool_smoke.CRASH)


if __name__ == "__main__":
    unittest.main()
