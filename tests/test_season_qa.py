"""Static checks, verdict rules and report of showcase/qa, plus the tool pins of showcase/suite. No server, no network."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
QA, SUITE = ROOT / "showcase" / "qa", ROOT / "showcase" / "suite"
if not (QA / "qa.py").is_file():
    raise unittest.SkipTest("showcase/qa is not part of this copy of the kit")
sys.path.insert(0, str(QA))
import jar_checks  # noqa: E402
import qa  # noqa: E402
import qa_report  # noqa: E402

GOOD, BROKEN = SUITE / "project/server/plugins/SeasonGreeter.jar", SUITE / "project/BrokenGreeter.jar"
LISTENER = "io.github.salyys1.seasons.brokengreeter.BrokenGreeter"


def status(checks: list[dict]) -> dict[str, str]:
    return {c["id"]: c["status"] for c in checks}


def observed(name: str, counts: list[int], gap_ms: int = 50, stalls: list | None = None, log: str = "") -> dict:
    marks = [{"label": label, "ms": 1000 + i * 1000, "players": 6, "tps": 20.0, "heap_mb": 300, "listeners": {name: n}, "tasks": {}}
             for i, (label, n) in enumerate(zip(["ready", "cycle0", "cycle1", "cycle2", "end"], [1, *counts, counts[-1]]))]
    return {"probe": {"plugins": {name: True}, "marks": marks, "stalls": stalls or [], "ticks": [[1000 + i * 50, 2000, gap_ms * 1000 if i == 30 else 50_000] for i in range(81)]},
            "bots": {"name": "Smoke", "ok": True, "steps": [{"name": "Join", "do": "join", "ok": True, "detail": "", "ms": 10}], "bots": [{"name": "A", "errors": []}]},
            "log": log, "start_s": 5, "stop_s": 1, "exit": 0, "problem": None}


class JarChecks(unittest.TestCase):
    def test_good_plugin_passes_every_check(self) -> None:
        audit = jar_checks.audit(GOOD)
        self.assertEqual(audit["name"], "SeasonGreeter")
        self.assertEqual(set(status(audit["checks"]).values()), {"pass"})

    def test_broken_plugin_names_the_sleeping_handler_and_the_leak(self) -> None:
        checks = {c["id"]: c for c in jar_checks.audit(BROKEN)["checks"]}
        self.assertEqual(checks["blocking"]["status"], "fail")
        self.assertIn("Thread.sleep in BrokenGreeter.loadProfile", checks["blocking"]["detail"])
        self.assertIn("BrokenGreeter.trackPlayer", checks["register"]["detail"])

    def test_descriptor_problems(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            jar = Path(folder) / "x.jar"
            for text, expected in (("name: X\nversion: 1\nmain: a.B\n", "not in the jar"), ("name: X\n", "no version, main")):
                with zipfile.ZipFile(jar, "w") as z:
                    z.writestr("plugin.yml", text)
                self.assertIn(expected, jar_checks.audit(jar)["checks"][0]["detail"])
            with zipfile.ZipFile(jar, "w") as z:
                z.writestr("readme.txt", "x")
            with self.assertRaisesRegex(ValueError, "not a server plugin"):
                jar_checks.audit(jar)

    def test_switch_instructions_are_skipped_correctly(self) -> None:
        # nop, tableswitch 0..1 (padded to 4), invokevirtual #7
        code = bytes([0, 170, 0, 0]) + (0).to_bytes(4, "big") + (0).to_bytes(4, "big") + (1).to_bytes(4, "big") + bytes(8) + bytes([182, 0, 7])
        self.assertEqual(list(jar_checks.calls_in(code)), [7])


class Verdict(unittest.TestCase):
    good = jar_checks.audit(GOOD)
    broken = jar_checks.audit(BROKEN)

    def test_quiet_run_passes(self) -> None:
        result = qa.judge(self.good, observed("SeasonGreeter", [1, 1, 1]), observed("x", [0, 0, 0]))
        self.assertEqual(result["verdict"], "pass", result["checks"])

    def test_growing_listener_count_fails(self) -> None:
        result = qa.judge(self.good, observed("SeasonGreeter", [7, 13, 19]), None)
        self.assertEqual(status(result["checks"])["listeners"], "fail")
        self.assertIsNone(qa.growing(observed("SeasonGreeter", [7, 7, 8])["probe"]["marks"], "listeners", "SeasonGreeter"))

    def test_stall_is_blamed_on_the_plugin_method(self) -> None:
        trace = f"java.lang.Thread#sleep0:-2\njava.lang.Thread#sleep:509\n{LISTENER}#loadProfile:27\norg.bukkit.Server#x:1\n"
        result = qa.judge(self.broken, observed("BrokenGreeter", [1, 1, 1], 450, [{"samples": 9, "trace": trace}]), observed("x", [0, 0, 0]))
        stall = next(c for c in result["checks"] if c["id"] == "stall")
        self.assertEqual(stall["status"], "fail")
        self.assertIn("BrokenGreeter.loadProfile:27", stall["detail"])

    def test_one_chance_sample_is_not_a_failure(self) -> None:
        trace = f"java.lang.Thread#start0:-2\n{LISTENER}#loadProfile:27\n"
        for samples, expected in ((1, "warn"), (3, "fail")):
            result = qa.judge(self.broken, observed("BrokenGreeter", [1, 1, 1], 200, [{"samples": samples, "trace": trace}]), None)
            self.assertEqual(status(result["checks"])["stall"], expected)

    def test_stall_decision(self) -> None:
        self.assertFalse(qa.convicted(1, 6, 1))      # one chance sample on a busy host
        self.assertFalse(qa.convicted(5, 4, 4))      # the server without the plugin was just as slow
        self.assertTrue(qa.convicted(370, 22, 1))    # a real 400 ms sleep on every join
        self.assertTrue(qa.convicted(14, 1, 0))      # a single 400 ms sleep
        self.assertTrue(qa.convicted(14, 1, None))   # no control run

    def test_slow_machine_is_not_blamed_on_the_plugin(self) -> None:
        trace = "net.minecraft.server.MinecraftServer#tick:1\n"
        slow = observed("SeasonGreeter", [1, 1, 1], 450, [{"samples": 9, "trace": trace}])
        self.assertEqual(status(qa.judge(self.good, slow, slow)["checks"])["stall"], "pass")
        self.assertEqual(status(qa.judge(self.good, slow, observed("x", [0, 0, 0]))["checks"])["stall"], "warn")

    def test_errors_are_grouped_and_noise_is_dropped(self) -> None:
        entry = (f"[00:00:01 ERROR]: Could not pass event PlayerJoinEvent to BrokenGreeter v1.0.0\njava.lang.NullPointerException: value is null\n"
                 f"\tat BrokenGreeter.jar/{LISTENER}.greet(BrokenGreeter.java:41) ~[BrokenGreeter.jar:?]\n")
        errors = qa.group_errors("[00:00:00 WARN]: **** SERVER IS RUNNING IN OFFLINE MODE\n[00:00:00 INFO]: Done\n" + entry * 3, set(self.broken["classes"]))
        self.assertEqual([(e["count"], e["own"]) for e in errors], [(3, True)])
        self.assertIn("NullPointerException", errors[0]["cause"])
        self.assertIn("BrokenGreeter.java:41", errors[0]["frame"])

    def test_crash_at_start_still_gives_a_report(self) -> None:
        run = {"probe": None, "bots": None, "log": "", "start_s": None, "stop_s": None, "exit": None, "problem": "the server stopped during start-up with code 1"}
        result = qa.judge(self.good, run, None)
        self.assertEqual(result["verdict"], "fail")
        page = qa_report.render({"plugin": "<X>", "version": "1", "minecraft": "1.21.11", "memory": "1G", "date": "", "seconds": 1, "file": "x.jar", "sha256": "0" * 64, "marks": [], "bots": None, **result})
        self.assertIn("&lt;X&gt;", page)
        self.assertNotIn("<script", page)


class SuitePins(unittest.TestCase):
    def test_every_tool_of_the_catalogue_is_pinned_or_explained(self) -> None:
        plan = json.loads((SUITE / "tools.json").read_text())
        named = [t["id"] for t in plan["tools"] + plan["not_used"]]
        self.assertEqual(sorted(named), sorted({"mcstage", "shadersmith", "packmigrate", "packmerge", "glyphsmith", "pluginscope", "serverdoctor", "foliascan", "rp-engine", "texlab"}))
        self.assertTrue(all(len(t["sha256"]) == 64 for t in plan["tools"]))

    @unittest.skipUnless(shutil.which("java"), "java is not installed")
    def test_missing_tools_are_named_before_anything_runs(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            run = subprocess.run([sys.executable, "-B", str(SUITE / "pipeline.py"), "--tools", folder, "--out", f"{folder}/out"], capture_output=True, text=True)
            self.assertEqual(run.returncode, 2)
            self.assertIn("Run once with --fetch", run.stderr)
            self.assertFalse(Path(folder, "out").exists())


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class BotScenarios(unittest.TestCase):
    def test_all_showcase_scenarios_are_valid(self) -> None:
        for path in [*QA.glob("scenario-*.json"), *(ROOT / "showcase" / "bot").glob("*.json")]:
            if path.name in ("showcase.json", "package.json"):
                continue
            run = subprocess.run(["node", str(ROOT / "bot/scenario-runner.mjs"), str(path), "--check"], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, f"{path.name}: {run.stderr}")

    @unittest.skipUnless((ROOT / "bot" / "node_modules").is_dir(), "run npm ci in bot/ first")
    def test_scenario_unit_tests(self) -> None:
        run = subprocess.run(["node", "--test", str(ROOT / "bot/test/scenario.test.mjs")], capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stdout[-3000:])


if __name__ == "__main__":
    unittest.main()
