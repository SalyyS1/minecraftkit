"""Rules that apply to every MCP tool: arguments, error messages, output size and descriptions."""

from __future__ import annotations

import json
import os
import re
import socket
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
import studio_bridge  # noqa: E402
import studio_engines  # noqa: E402
import tool_contract as contract  # noqa: E402

try:
    import nbtlib  # noqa: F401
    import numpy  # noqa: F401
    import yaml  # noqa: F401
    HAS_ENGINE_PACKAGES = True
except ImportError:
    HAS_ENGINE_PACKAGES = False

SCHEMA = {
    "type": "object",
    "properties": {
        "host": {"type": "string"},
        "port": {"type": "integer"},
        "dry_run": {"type": "boolean"},
        "mode": {"type": "string", "enum": ["fast", "slow"]},
        "terms": {"oneOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}]},
        "stages": {"type": "array", "items": {"type": "object"}},
    },
    "required": ["host"],
    "additionalProperties": False,
}


class ArgumentTests(unittest.TestCase):
    def _message(self, **arguments: Any) -> str:
        with self.assertRaises(contract.ArgumentError) as caught:
            contract.check_arguments(SCHEMA, arguments)
        return str(caught.exception)

    def test_valid_arguments_pass_unchanged(self) -> None:
        given = {"host": "a", "port": 1, "dry_run": False, "terms": ["x"], "stages": [{"action": "join"}]}
        self.assertEqual(contract.check_arguments(SCHEMA, given), given)

    def test_text_numbers_and_booleans_are_converted(self) -> None:
        self.assertEqual(
            contract.check_arguments(SCHEMA, {"host": "a", "port": "25565", "dry_run": "false", "mode": "FAST"}),
            {"host": "a", "port": 25565, "dry_run": False, "mode": "fast"})

    def test_null_means_not_given(self) -> None:
        self.assertEqual(contract.check_arguments(SCHEMA, {"host": "a", "port": None}), {"host": "a"})
        self.assertIn("'host'", self._message(host=None))

    def test_messages_name_the_argument(self) -> None:
        self.assertEqual(self._message(), "Missing required argument: 'host'.")
        self.assertIn("'port' must be a whole number", self._message(host="a", port="many"))
        self.assertIn("'port' must be a whole number", self._message(host="a", port=True))
        self.assertIn("fast, slow", self._message(host="a", mode="medium"))
        self.assertIn("'stages[1]' must be a JSON object", self._message(host="a", stages=[{}, "x"]))
        self.assertIn("text or a list", self._message(host="a", terms=5))
        self.assertIn("Did you mean 'dry_run'?", self._message(host="a", dryrun=True))


class ErrorTextTests(unittest.TestCase):
    def test_socket_errors_become_sentences(self) -> None:
        for raw in ("ConnectionRefusedError: [Errno 111] Connection refused",
                    "URLError: <urlopen error [Errno 61] Connection refused>",
                    "ConnectionRefusedError: [WinError 10061] No connection could be made because the target "
                    "machine actively refused it"):
            self.assertTrue(contract.describe_failure_text(raw).startswith("Connection refused: nothing is listening"))
        self.assertIn("No answer", contract.describe_failure_text("TimeoutError: timed out"))
        self.assertIn("host name", contract.describe_failure_text("gaierror: [Errno -2] Name or service not known"))
        self.assertEqual(contract.describe_failure_text("You are not whitelisted!"), "You are not whitelisted!")

    def test_file_errors_name_the_path(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            missing = Path(folder) / "missing.txt"
            with self.assertRaises(OSError) as caught:
                missing.read_text(encoding="utf-8")
        self.assertEqual(contract.describe_exception(caught.exception), f"File or folder not found: {missing}")

    def test_missing_module_names_the_pip_package(self) -> None:
        message = contract.describe_exception(ModuleNotFoundError("No module named 'PIL'", name="PIL"))
        self.assertIn("pip install pillow", message)

    def test_helper_program_timeouts_are_named(self) -> None:
        error = subprocess.TimeoutExpired(["/usr/bin/node", "worker.mjs"], 90)
        self.assertEqual(contract.describe_exception(error), "The program 'node' did not finish within 90 seconds.")

    def test_unexpected_exceptions_are_marked_as_bugs(self) -> None:
        try:
            {}["x"]
        except KeyError as error:
            message = contract.describe_exception(error)
        self.assertTrue(message.startswith(contract.INTERNAL_ERROR_PREFIX))
        self.assertIn("test_tool_contract.py", message)


class ResultTests(unittest.TestCase):
    def test_failed_results_are_marked_as_errors(self) -> None:
        text, is_error = contract.finish_text(json.dumps({"reachable": False, "error": "TimeoutError: timed out"}), False)
        self.assertTrue(is_error)
        self.assertNotIn("TimeoutError", text)

    def test_a_bad_grade_is_not_a_failure(self) -> None:
        text = json.dumps({"ok": False, "grade": "F", "findings": [{"severity": "error"}]})
        self.assertEqual(contract.finish_text(text, False), (text, False))

    def test_long_results_are_shortened_and_say_so(self) -> None:
        payload = {"total": 9000, "results": [{"id": index, "text": "x" * 40} for index in range(9000)],
                   "blob": "y" * 300_000}
        text, is_error = contract.finish_text(json.dumps(payload), False)
        self.assertFalse(is_error)
        self.assertLessEqual(len(text.encode("utf-8")), contract.MAX_TEXT_BYTES)
        short = json.loads(text)
        self.assertEqual(short["total"], 9000)
        self.assertGreater(len(short["results"]), 100)
        self.assertIn("of 9000 entries", short["shortened"]["results"])
        self.assertIn("300000 characters", short["blob"])


class DescriptionTests(unittest.TestCase):
    MARKETING = re.compile(
        r"flagship|turnkey|enterprise|autonomous|production-|anti-oom|screen.lock|zero-|\bv\d+\.\d|\bR8\b"
        r"|schema_version|[A-Z]{2,}-00\d|\b\d[\d,]+\+ ", re.IGNORECASE)

    def test_tool_and_argument_descriptions(self) -> None:
        for tool in mcp_server.TOOL_DEFINITIONS:
            with self.subTest(tool=tool["name"]):
                self.assertLessEqual(len(tool["title"]), 60)
                self.assertLessEqual(len(tool["description"]), 420)
                self.assertTrue(tool["description"].endswith("."))
                self.assertIsNone(self.MARKETING.search(tool["title"] + " " + tool["description"]))
                for name, schema in tool["inputSchema"].get("properties", {}).items():
                    self.assertTrue(schema.get("description"), f"argument {name} has no description")
                    self.assertIsNone(self.MARKETING.search(schema["description"]), schema["description"])


class StudioEngineTests(unittest.TestCase):
    def test_engines_contain_no_personal_paths_or_contacts(self) -> None:
        pattern = re.compile(r"/root/|/home/\w+/|discord\.gg/|omnisamp\.(?:github|gg)")
        for path in sorted((SCRIPTS / "studio_engines").glob("*.py")):
            found = pattern.search(path.read_text(encoding="utf-8"))
            self.assertIsNone(found, f"{path.name}: {found and found.group(0)}")

    def test_missing_packages_are_listed_together(self) -> None:
        find_spec = studio_engines.importlib.util.find_spec

        def without_packages(name: str, *args: Any) -> Any:
            return None if name in studio_engines.PIP_PACKAGES else find_spec(name, *args)

        with mock.patch.object(studio_engines.importlib.util, "find_spec", without_packages), \
                mock.patch.object(studio_engines.importlib, "import_module",
                                  side_effect=ModuleNotFoundError("No module named 'numpy'", name="numpy")):
            with self.assertRaisesRegex(RuntimeError, r"pip install numpy pillow pyyaml$"):
                studio_engines.load_engine("omni_pixelpack")

    @unittest.skipUnless(HAS_ENGINE_PACKAGES, "needs numpy, nbtlib and pyyaml")
    def test_region_edit_backs_up_every_file_and_keeps_older_backups(self) -> None:
        import tool_smoke

        with tempfile.TemporaryDirectory() as folder:
            region = Path(folder) / "region"
            region.mkdir()
            original = tool_smoke._region_file()
            for name in ("r.0.0.mca", "r.1.0.mca"):
                (region / name).write_bytes(original)
            (region / "r.0.0.mca.bak").write_bytes(b"older")
            payload, _images, _error = studio_bridge.call_tool("mc_world_patch_anvil_mca", {
                "region_path": str(region), "action": "patch", "dry_run": False,
                "replace_blocks": {"minecraft:stone": "minecraft:dirt"}})
            self.assertEqual((region / "r.0.0.mca.bak").read_bytes(), b"older")
            self.assertEqual((region / "r.0.0.mca.bak1").read_bytes(), original)
            self.assertEqual((region / "r.1.0.mca.bak").read_bytes(), original)
            self.assertEqual(len(payload["backup_paths"]), 2)
            self.assertNotEqual((region / "r.0.0.mca").read_bytes(), original)

    @unittest.skipUnless(HAS_ENGINE_PACKAGES, "needs pyyaml")
    def test_marketplace_texts_contain_only_what_the_author_supplied(self) -> None:
        payload, _images, _error = studio_bridge.call_tool(
            "mc_publish_compile_bundle", {"markdown_text": "# Demo\n\nA shop plugin.\n", "name": "Demo"})
        text = json.dumps(payload["outputs"]).lower()
        for invented in ("discord.gg", "omnis", "github.com", "chest gui", "drm", "config.yml"):
            self.assertNotIn(invented, text)
        self.assertNotIn("url", payload["outputs"]["discord_embed"]["embeds"][0])


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = mcp_server.MinecraftKitMcpServer(ROOT)

    def _call(self, name: str, **arguments: Any) -> tuple[dict[str, Any], bool]:
        raw = self.server.handle_message(json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}))
        result = json.loads(raw or "{}")["result"]
        return json.loads(result["content"][0]["text"]), result["isError"]

    def test_unreachable_server_is_not_fingerprinted(self) -> None:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        payload, is_error = self._call("mc_bot_fingerprint_server", host="127.0.0.1", port=port, timeout_seconds=1)
        self.assertTrue(is_error)
        self.assertIn("nothing is listening", payload["error"])
        self.assertIsNone(payload["detected_mc_version"])

    def test_live_bot_without_node_explains_what_to_install(self) -> None:
        with mock.patch("live_bot.shutil.which", return_value=None):
            raw = self.server.handle_message(json.dumps({
                "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "mc_bot_run_stages", "arguments": {"mode": "live-node"}}}))
        result = json.loads(raw or "{}")["result"]
        self.assertTrue(result["isError"])
        payload = json.loads(result["content"][0]["text"])
        self.assertEqual(payload["verdict"], "NOT_RUN")
        self.assertIn("Node.js was not found", payload["error"])

    def test_simulated_results_say_so(self) -> None:
        for name, arguments in (("mc_bot_session_start", {"simulate": True}), ("mc_bot_run_stages", {"mode": "simulate"}),
                                ("mc_run_qa_pipeline", {"simulate": True})):
            payload, _is_error = self._call(name, **arguments)
            self.assertTrue(payload["simulated"], name)
            self.assertIn("SIMULATED", payload["simulation_note"])

    def test_output_of_tools_and_child_processes_stays_off_the_protocol_stream(self) -> None:
        program = (
            "import os, subprocess, sys\n"
            f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
            "import mcp_server\n"
            "real = mcp_server.studio_bridge.call_tool\n"
            "def noisy(name, args):\n"
            "    print('printed by a tool')\n"
            "    subprocess.run([sys.executable, '-c', 'import sys; print(1); sys.stdin.read()'])\n"
            "    return {'ok': True}, [], False\n"
            "mcp_server.studio_bridge.call_tool = noisy\n"
            "raise SystemExit(mcp_server.main([]))\n")
        call = {"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "mc_studio_generate_3d_asset", "arguments": {}}}
        lines = [json.dumps({**call, "id": 1}), json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"})]
        done = subprocess.run([sys.executable, "-B", "-c", program], input="\n".join(lines) + "\n", text=True,
                              capture_output=True, timeout=60, check=False, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        answers = [json.loads(line) for line in done.stdout.splitlines()]
        self.assertEqual([answer["id"] for answer in answers], [1, 2], done.stderr)
        self.assertIn("printed by a tool", done.stderr)


if __name__ == "__main__":
    unittest.main()
