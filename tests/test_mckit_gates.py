"""The gates of a project map: where they lead, how a player arrives, and what is said about a gate without a target. Offline."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import numpy  # noqa: F401
    import PIL  # noqa: F401
except ImportError as error:
    raise unittest.SkipTest(f"needs numpy and Pillow: {error}")

import mckit  # noqa: E402

# A floor of stone with three gates that face three ways, a pool of lava, a pillar and a place high up in the air.
MAP = '''import map_details as d
from map_builder import Map


def make(theme):
    m = Map(64, 40, 64)
    m.box(-30, 4, -30, 30, 5, 30, "stone")
    d.portal_gate(m, -12, -10, "south", "arch", label="Survival", y=6)
    d.portal_gate(m, 14, 0, "west", "beam", label="Sky Block", y=6)
    d.portal_gate(m, 0, 20, "north", "moon", label="Đấu Trường", y=6)
    m.box(-22, 5, 10, -18, 5, 14, "lava")
    m.box(8, 6, -20, 8, 9, -20, "stone")
    m.marks["spawn"] = (0, 6, 5)
    m.marks["harbour"] = (5, 6, -14)
    m.marks["cloud"] = (-28, 30, -28)
    m.marks["own/portal"] = (0, 6, -20)
    return m
'''


def call(*args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = mckit.main(list(args))
    return code, out.getvalue(), err.getvalue()


def touches(player: list, box: list) -> bool:
    """Like the game: the selector's volume is one block larger than dx, dy, dz, and any part of the player counts."""
    x, y, z = player
    return x + .3 > box[0] and x - .3 < box[0] + box[3] + 1 and y + 1.8 > box[1] and y < box[1] + box[4] + 1 and z + .3 > box[2] and z - .3 < box[2] + box[5] + 1


class Gates(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.base = Path(cls.temp.name)
        patch = mock.patch.dict(os.environ, {"MCKIT_CACHE": str(cls.base / "cache")})
        patch.start()
        cls.addClassCleanup(patch.stop)
        cls.root = cls.base / "small"
        code, out, err = call("new", "Small", "--theme", "winter", "--parts", "map", "--languages", "en,vi", "--no-build", "--folder", str(cls.root))
        assert code == 0, out + err
        (cls.root / "map/spawn.py").write_text(MAP, encoding="utf-8")

    def build(self, gates) -> dict:
        self.config(gates)
        code, out, err = call("build", "--project", str(self.root))
        self.assertEqual(code, 0, out + err)
        return json.loads((self.root / "build/state.json").read_text(encoding="utf-8"))

    def config(self, gates) -> None:
        path = self.root / "mckit.json"
        config = json.loads(path.read_text(encoding="utf-8"))
        config.pop("gates", None)
        path.write_text(json.dumps(config if gates is None else {**config, "gates": gates}), encoding="utf-8")

    def function(self, name: str) -> str:
        with zipfile.ZipFile(self.root / "release/small-data.zip") as z:
            return z.read(f"data/small/function/gate/{name}.mcfunction").decode("utf-8")

    def test_a_gate_is_the_half_block_before_its_light(self) -> None:
        info = self.build(None)["parts"]["map"]["result"]
        gates = {g["id"]: g for g in info["gates"]}
        self.assertEqual(set(gates), {"survival", "sky_block", "dau_truong"})
        self.assertEqual(gates["survival"]["box"], [-13, 6, -10.65, 2, 1, 0])
        self.assertEqual(gates["sky_block"]["box"], [14.65, 6, -1, 0, 1, 2])
        for gate, stand, walk_past in (("survival", (-11.5, 6, -9.7), (-11.5, 6, -7.5)), ("sky_block", (14.7, 6, .5), (12.5, 6, .5)), ("dau_truong", (.5, 6.5, 20.7), (.5, 6, 18.5))):
            self.assertTrue(touches(stand, gates[gate]["box"]), gate)
            self.assertFalse(touches(walk_past, gates[gate]["box"]), gate)
            self.assertIn("_stained_glass", gates[gate]["block"][3])

    def test_nobody_arrives_inside_a_gate(self) -> None:
        info = self.build(None)["parts"]["map"]["result"]
        for name, (x, y, z, _) in info["arrivals"].items():
            for gate in info["gates"]:
                self.assertFalse(touches((x, y, z), gate["box"]), f"{name} in {gate['id']}")
        self.assertEqual(info["arrivals"]["harbour"][:3], [5.5, 6, -13.5])
        self.assertEqual(info["arrivals"]["portal_survival"], [-11.5, 6, -6.5, 0])          # three steps before it, with the back to it
        self.assertEqual(info["arrivals"]["portal_sky_block"], [11.5, 6, .5, 90])
        self.assertEqual(abs(info["arrivals"]["portal_dau_truong"][3]), 180)
        self.assertNotIn("cloud", info["arrivals"])

    def test_every_kind_of_target(self) -> None:
        self.build({"Survival": "harbour", "sky block": "the_nether 0 80 -4 90", "Đấu Trường": "server:survival-1"})
        self.assertIn("execute in minecraft:overworld run tp @s 5.5 6.0 -13.5\n", self.function("survival"))
        nether = self.function("sky_block")
        self.assertIn("in minecraft:the_nether store success score #arrived small.gate run spreadplayers 0.5 -3.5 0 1 under 83 false @s", nether)
        self.assertIn("run tp @s ~ ~ ~ 90 0", nether)
        tries = [line for line in nether.splitlines() if "store success" in line]
        self.assertEqual(len(tries), 4)
        for line, far in zip(tries[2:], (12, 48)):
            self.assertTrue(line.startswith("execute unless score #arrived small.gate matches 1 in minecraft:the_nether") and f" 0 {far} under 83 " in line, "only when the place itself does not work")
        self.assertIn("small.gate.blocked", nether)
        self.assertIn('"command":"server survival-1"', self.function("dau_truong"))
        with zipfile.ZipFile(self.root / "release/small-data.zip") as z:
            self.assertIn("#minecraft:air", json.loads(z.read("data/small/tags/block/gate_free.json"))["values"])
            self.assertIn("function small:gate/load", z.read("data/small/function/start/load.mcfunction").decode())
        watch = self.function("watch")
        self.assertIn("schedule function small:gate/watch 5t replace", watch)
        self.assertEqual(watch.count("tag=!small.gate"), 3)
        self.assertIn("if block -12 6 -11 light_blue_stained_glass at @s run function small:gate/survival", watch)
        leave = self.function("leave").splitlines()
        self.assertEqual((sum("run return 0" in line for line in leave), leave[-1]), (3, "tag @s remove small.gate"))
        self.assertIn("leads to harbour", (self.root / "release/COMMANDS.md").read_text(encoding="utf-8"))

        self.build({"Survival": "Sky Block", "Sky Block": [100000, 64, -20.25], "Đấu Trường": "my_worlds:deep/mine, 1, 2.0, 3"})
        self.assertIn("tp @s 11.5 6.0 0.5 90 0", self.function("survival"))
        self.assertIn("positioned 100000.5 64.0 -20.25 ", self.function("sky_block"))
        self.assertIn("in my_worlds:deep/mine positioned 1.5 2.0 3.5 ", self.function("dau_truong"))
        code, out, _ = call("check", "--project", str(self.root))
        self.assertEqual(code, 0, out)
        self.assertIn("leads to the world my_worlds:deep/mine", out)

    def test_coordinates_in_a_wall_or_in_lava_are_moved(self) -> None:
        state = self.build({"Survival": "8 7 -20", "Sky Block": "-20 6 12", "Đấu Trường": "14 6 0"})
        info, seen = state["parts"]["map"]["result"], []
        for gate in state["facts"]["gates"]:
            self.assertIn("players arrive at", gate["moved"])
            x, y, z = gate["at"]
            seen.append(gate["at"])
            self.assertEqual(y, 6)
            self.assertFalse(-22 <= x < -17 and 10 <= z < 15, "lava")
            self.assertFalse(any(touches(gate["at"], g["box"]) for g in info["gates"]))
        self.assertEqual(len(seen), 3)
        self.assertIn("Nobody can stand at 8 7 -20", call("check", "--project", str(self.root))[1])

    def test_mistakes_say_what_to_do(self) -> None:
        for gates, wanted in (({"Creative": "harbour"}, "Its gates are: Survival, Sky Block"), ({"Survival": "harbor"}, "harbour"), ({"Survival": "Survival"}, "the gate itself"), ({"Survival": "cloud"}, "nobody can stand there"),
                              ({"Survival": "0 9000 0"}, "outside the world"), ({"Survival": "server:my server"}, "no such place"), ({"Survival": True}, "no such place"), ({"Survival": "harbour", "survival": "spawn"}, "twice"), (["harbour"], "curly braces")):
            with self.subTest(gates=gates):
                self.config(gates)
                code, _, err = call("build", "--project", str(self.root))
                self.assertEqual(code, 2, err)
                self.assertIn(wanted, err)
                self.assertIn("What to do:", err)

    def test_check_and_ship_name_the_gates_that_wait(self) -> None:
        self.build({"Survival": "harbour"})
        for command in ("check", "ship"):
            code, out, err = call(command, "--project", str(self.root))
            self.assertEqual(code, 0, out + err)
            line = next(x for x in out.splitlines() if x.startswith("Gates without a target yet"))
            self.assertIn("Sky Block, Đấu Trường.", line)
            self.assertNotIn("Survival", line)
        self.assertEqual(json.loads(call("check", "--json", "--project", str(self.root))[1])["gates_without_target"], ["Sky Block", "Đấu Trường"])
        self.assertIn("Survival: leads to `harbour`", (self.root / "release/INSTALL.md").read_text(encoding="utf-8"))
        self.assertIn("Sky Block: chưa có đích", (self.root / "release/INSTALL.vi.md").read_text(encoding="utf-8"))
        self.assertIn("small.gate.open", self.function("sky_block"))
        self.assertNotIn(" tp ", self.function("sky_block"))
        with zipfile.ZipFile(self.root / "release/small-resources.zip") as z:
            self.assertEqual(json.loads(z.read("assets/small/lang/vi_vn.json"))["small.gate.open"], "Cổng này chưa mở.")
        self.build({"Survival": "harbour", "Sky Block": "spawn", "Đấu Trường": "spawn"})
        self.assertNotIn("Gates without", call("check", "--project", str(self.root))[1])


class StarterMap(unittest.TestCase):
    def test_new_says_which_gates_wait_and_both_can_lead_somewhere(self) -> None:
        with tempfile.TemporaryDirectory() as temp, mock.patch.dict(os.environ, {"MCKIT_CACHE": temp + "/cache"}):
            root = Path(temp) / "p"
            code, out, err = call("new", "Tiệm Lá", "--theme", "nhật bản mùa thu", "--parts", "map", "--folder", str(root))
            self.assertEqual(code, 0, out + err)
            self.assertEqual(sum(x.startswith("Gates without a target yet: Sinh Tồn, Đấu Trường.") for x in out.splitlines()), 1)
            info = json.loads((root / "build/state.json").read_text(encoding="utf-8"))["parts"]["map"]["result"]
            for name, (x, y, z, _) in info["arrivals"].items():
                self.assertFalse(any(touches((x, y, z), g["box"]) for g in info["gates"]), name)
            self.assertLessEqual(set(info["marks"]) - set(info["arrivals"]), set(info["unreachable"]), "every place that can be reached can be a target")


if __name__ == "__main__":
    unittest.main()
