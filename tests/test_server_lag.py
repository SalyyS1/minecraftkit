"""server_setup.py lag: which one thing it names in a report of spark. The reports are real ones, cut down, and small made-up ones."""
from __future__ import annotations

import contextlib
import copy
import io
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import server_lag as lag  # noqa: E402
import server_setup as s  # noqa: E402


def call(cls: str, method: str, ms: float, *below: dict) -> dict:
    """One line of a profile. Its own time is ms; what it calls comes on top."""
    return {"className": cls, "methodName": method, "methodDesc": "()V", "times": [ms + sum(b["times"][0] for b in below)], "children": list(below)}


def report(*calls: dict, ticks: int = 100, tps: float = 14.0, sources: dict | None = None, world: dict | None = None, cpu=(0.6, 0.5), gc: dict | None = None, memory=(500, 1000), version: str = "26.3") -> dict:
    """A report as spark gives it, with the calls in one list and numbers that say who called whom."""
    flat: list[dict] = []

    def add(node: dict) -> int:
        refs = [add(b) for b in node["children"]]
        flat.append({**{k: v for k, v in node.items() if k != "children"}, "childrenRefs": refs})
        return len(flat) - 1
    top = call("net.minecraft.server.MinecraftServer", "runServer", 0, *calls, call("net.minecraft.server.MinecraftServer", "waitUntilNextTick", 900))
    refs = [add(top)]
    total = sum(c["times"][0] for c in calls)
    return {"metadata": {"numberOfTicks": ticks, "platform": {"minecraftVersion": version}, "platformStatistics": {"tps": {"last1m": tps}, "mspt": {"last1m": {"mean": total / ticks, "median": total / ticks, "max": 200}}, "playerCount": 3, "gc": gc or {},
                                                                                                                           "memory": {"heap": {"used": memory[0], "max": memory[1]}}, "world": world or {}}, "systemStatistics": {"cpu": {"threads": 4, "systemUsage": {"last1m": cpu[0]}, "processUsage": {"last1m": cpu[1]}}}},
            "threads": [{"name": "Netty Worker", "children": [], "childrenRefs": []}, {"name": "Server thread", "children": flat, "childrenRefs": refs}], "classSources": sources or {}}


E = "net.minecraft.world.entity."
FARM = report(call("net.minecraft.server.level.ServerLevel", "tickNonPassenger", 0, call(E + "LivingEntity", "tick", 200, call(E + "npc.villager.Villager", "customServerAiStep", 5800))), call("net.minecraft.world.level.block.entity.HopperBlockEntity", "pushItemsTick", 700),
              world={"entityCounts": {"minecraft:villager": 260, "minecraft:cow": 12}, "worlds": [{"name": "world", "regions": [{"chunks": [{"x": 0, "z": 1, "totalEntities": 200, "entityCounts": {"minecraft:villager": 198, "minecraft:cow": 2}}]}]}]})
PLUGIN = report(call("org.bukkit.craftbukkit.scheduler.CraftScheduler", "mainThreadHeartbeat", 100, call("a.Slow", "count", 10, call("java.lang.Math", "sqrt", 6000))), sources={"a.Slow": "SlowShop"})


class Naming(unittest.TestCase):
    def test_the_plugin_and_what_it_calls(self):
        m = lag.measure(PLUGIN)
        top = lag.judge(m)["top"]
        self.assertEqual((top["cause"], top["name"], top["ms"]), ("plugin", "SlowShop", 60.1))
        self.assertEqual(m["step"], 61.1, "waiting for the next step is no work")
        text = " ".join(lag.words_of(m, False))
        self.assertIn("One step takes 61.1 ms, 50 are allowed: the server lags", text)
        self.assertIn("The main cause: the plugin SlowShop. It takes 60.1 ms of every step, 98% of the work.", text)
        self.assertIn("Update SlowShop", text)
        self.assertIsNone(lag.cure(m, lag.judge(m)), "no setting of the server repairs a plugin")

    def test_the_farm_with_number_and_place(self):
        m = lag.measure(FARM)
        text = " ".join(lag.words_of(m, False))
        self.assertIn("260 villagers, 198 of them close together at x 8, z 24 (world)", text)
        self.assertIn("Next in line: hoppers 7 ms", text)
        self.assertEqual(lag.cure(m, lag.judge(m)), ("spigot.yml", "world-settings/default/entity-activation-range/tick-inactive-villagers", False))
        self.assertIn("260 villager, 198 con đứng sát nhau ở x 8, z 24", " ".join(lag.words_of(m, True)))

    def test_the_setting_has_another_place_since_26_4(self):
        new = copy.deepcopy(FARM)
        new["metadata"]["platform"]["minecraftVersion"] = "26.4.1"
        m = lag.measure(new)
        self.assertEqual(lag.cure(m, lag.judge(m))[:2], ("config/paper-world-defaults.yml", "entities/activation-range/tick-inactive-villagers"))

    def test_when_it_is_not_the_server(self):
        busy = lag.measure(report(call("x.Y", "z", 6000), cpu=(0.98, 0.2)))
        self.assertEqual(lag.judge(busy)["kind"], "computer")
        self.assertIn("It is not the server", " ".join(lag.words_of(busy, False)))
        full = lag.measure(report(call("x.Y", "z", 6000), gc={"G1 Young Generation": {"total": 90, "avgTime": 80, "avgFrequency": 500}}, memory=(990, 1000)))
        self.assertEqual(lag.judge(full)["kind"], "memory")
        fine = lag.measure(report(call("x.Y", "z", 800), tps=20.0))
        self.assertEqual(lag.judge(fine)["kind"], "quiet")
        self.assertIn("did not lag", " ".join(lag.words_of(fine, False)))

    def test_jerks_mods_and_a_report_without_names(self):
        jerky = copy.deepcopy(PLUGIN)
        jerky["metadata"]["platformStatistics"]["mspt"]["last1m"] = {"mean": 61, "median": 20, "max": 14620}
        self.assertIn("It comes in jerks: most steps take 20 ms, the worst took 14.6 seconds", " ".join(lag.words_of(lag.measure(jerky), False)))
        jerky["metadata"]["platform"]["name"] = "NeoForge"
        self.assertIn("the mod SlowShop", " ".join(lag.words_of(lag.measure(jerky), False)))
        blind = lag.measure(report(call("native", "libc.so.6", 8000), cpu=(0.5, 0.5)))
        self.assertIn("does not show what the server was doing", " ".join(lag.words_of(blind, False)))

    def test_steps_that_nobody_counted(self):
        given = copy.deepcopy(PLUGIN)
        given["metadata"]["numberOfTicks"] = 0
        given["timeWindowStatistics"] = {"1": {"ticks": 0, "duration": 5000, "tps": 20.0, "msptMedian": 61, "msptMax": 70}}
        self.assertEqual(lag.judge(lag.measure(given))["top"]["ms"], 60.1)

    def test_old_reports_with_calls_inside_calls(self):
        old = {"metadata": {"numberOfTicks": 100}, "threads": [{"name": "Server thread", "children": [call("a.Slow", "count", 6000)]}], "classSources": {"a.Slow": "SlowShop"}}
        self.assertEqual(lag.judge(lag.measure(old))["top"]["name"], "SlowShop")

    def test_every_answer_exists_in_two_languages(self):
        causes = {c for c, _, _ in lag.PLACES}
        self.assertLessEqual(causes, set(lag.SAYS))
        for kind, row in {**lag.SAYS, **{k: (("", ""), *v) for k, v in lag.CREATURES.items()}}.items():
            self.assertEqual((len(row[0]), len(row[1])), (2, 2), kind)
            self.assertNotEqual(row[1][0], row[1][1], kind)
            self.assertIn(len(row), (2, 5), kind)

    def test_no_server_in_the_report(self):
        with self.assertRaises(s.Stop):
            lag.measure({"threads": [{"name": "Render thread", "children": []}]})


class Settings(unittest.TestCase):
    """The settings that --fix writes exist in the files Paper really makes."""

    def test_names_are_in_paper_26_4(self):
        names = json.loads((ROOT / "tests" / "fixtures" / "paper_settings_26_4.json").read_text(encoding="utf-8"))
        for row in [*(r[2:4] for r in lag.SAYS.values() if len(r) > 2), *(r[1:3] for r in lag.CREATURES.values())]:
            file, name = lag.newer_place(*row, "26.4.1")
            if file != "server.properties":
                self.assertIn(name, names[file], row)


class Folder(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        s.write(self.folder / "server.properties", "view-distance=10\nsimulation-distance=8\n")
        s.write(self.folder / "logs" / "latest.log", "old https://spark.lucko.me/oldoldold\n")
        s.write(self.folder / "spigot.yml", "world-settings:\n  default:\n    entity-activation-range:\n      # a remark\n      tick-inactive-villagers: true\n")

    def run_tool(self, given: dict, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with mock.patch.object(lag, "fetch", return_value=given), contextlib.redirect_stdout(out):
            code = s.main(["lag", str(self.folder), *argv])
        return code, out.getvalue()

    def test_one_change_and_the_comparison(self):
        code, text = self.run_tool(FARM, "--report", "https://spark.lucko.me/abcdefgh", "--fix")
        self.assertEqual(code, 0)
        self.assertIn("tick-inactive-villagers true -> false", text)
        now = (self.folder / "spigot.yml").read_text()
        self.assertIn("# a remark", now)
        self.assertEqual(s.read_yaml(now)["world-settings/default/entity-activation-range/tick-inactive-villagers"], "false")
        self.assertIn("true", (self.folder / "spigot.yml.before-lag").read_text(), "the way back")
        less = report(call("net.minecraft.server.level.ServerLevel", "tickNonPassenger", 2000), tps=20.0)
        self.assertRegex(self.run_tool(less, "--report", "https://spark.lucko.me/abcdefgh")[1], r"it was 67 ms, now 20 ms: 70% less\. Changed since then: spigot\.yml")
        self.assertRegex(self.run_tool(FARM, "--report", "https://spark.lucko.me/abcdefgh")[1], r"it was 20 ms, now 67 ms: no better")
        for more in (["--fix"], []):                                        # nobody is told to change what is changed already
            text = self.run_tool(FARM, "--report", "https://spark.lucko.me/abcdefgh", *more)[1]
            self.assertIn("is right already", text)
            self.assertNotIn("--fix", text)

    def test_a_number_that_goes_down(self):
        self.assertEqual(lag.apply(self.folder, ("server.properties", "simulation-distance", -1), False), "server.properties: simulation-distance 8 -> 7")
        self.assertEqual(s.read_properties(self.folder)["simulation-distance"], "7")

    def test_waits_for_the_line_that_the_owner_types(self):
        def owner():
            time.sleep(0.3)
            with (self.folder / "logs" / "latest.log").open("a") as f:
                f.write("[10:00:00 INFO]: [spark] https://spark.lucko.me/newnewnew\n")
        threading.Thread(target=owner, daemon=True).start()
        self.assertEqual(lag.wait_for_link(self.folder / "logs" / "latest.log", (self.folder / "logs" / "latest.log").stat().st_size, 10), "https://spark.lucko.me/newnewnew")

    def test_remote_console_is_used_when_it_is_on(self):
        self.assertIsNone(lag.console(self.folder))
        s.write(self.folder / "server.properties", "enable-rcon=true\nrcon.password=long enough secret\nrcon.port=25599\n")
        import rcon_client
        with mock.patch.object(rcon_client, "execute_rcon_command", return_value={"ok": True, "response": "x"}) as sent:
            lag.console(self.folder)("spark profiler start --timeout 60")
        self.assertEqual((sent.call_args.kwargs["host"], sent.call_args.kwargs["port"], sent.call_args.kwargs["command"]), ("127.0.0.1", 25599, "spark profiler start --timeout 60"))


if __name__ == "__main__":
    unittest.main()
