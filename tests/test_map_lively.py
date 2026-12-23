"""The small maps: everything in proportion, a boat in the bay, work on the quay, no spike below, and somebody to touch at the arrival."""
from __future__ import annotations

import importlib.util
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.dont_write_bytecode = True
try:
    import numpy as np
    import PIL  # noqa: F401
except ImportError as error:
    raise unittest.SkipTest(f"needs numpy and Pillow: {error}")

import map_lively as lively  # noqa: E402
import map_plan as p  # noqa: E402
import mckit_build  # noqa: E402
import mckit_map_starter as starter  # noqa: E402
import mckit_themes  # noqa: E402
from map_builder import Map  # noqa: E402


def build(wish: str, small: bool = True, name: str = "Name"):
    preset = {**mckit_themes.resolve(wish)[1], "small": small}
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "map/spawn.py"
        file.parent.mkdir()
        (Path(folder) / "mckit.json").write_text(json.dumps({"parts": ["map", "dialog"]}), encoding="utf-8")
        file.write_text(starter.source(preset, "ns", name), encoding="utf-8")
        spec = importlib.util.spec_from_file_location("small_map", file)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.make({"npc": "Guide"}), module.PLAN


class SmallMaps(unittest.TestCase):
    def test_the_whole_landmark_stands_in_the_first_picture(self) -> None:
        """A grey tower of 48 blocks stood on an island of 98 and ran out of the picture of a player who arrives; he sees 35 degrees up."""
        for landmark in starter.HIGH:
            for ground in ([], ["harbour"]):
                preset = {**mckit_themes.resolve("neutral")[1], "small": True}
                preset["land"] = {**preset["land"], "landmark": landmark, "ground": ground}
                plan = starter.plan_of(preset, "ns/Name")
                a, b = plan.zone("arrival"), plan.zone("landmark")
                rise = math.degrees(math.atan2(b.level + b.high - a.level - 1.6, math.hypot(a.x - b.x, a.z - b.z)))
                with self.subTest(landmark=landmark, layout=plan.layout):
                    self.assertLess(rise, 34.5)
                    self.assertEqual(p.check(plan), [])

    def test_the_small_harbour(self) -> None:
        m, plan = build("ben cang")
        start, q = m.marks["spawn"], plan.zone("landmark")
        self.assertEqual((m.problems(), [k for k, ok in m.walkable(start, m.marks).items() if not ok]), ([], []))
        # the landmark as it was really built
        iz, ix = np.nonzero(np.hypot(m.gx - q.x, m.gz - q.z) <= 9)
        self.assertLess(math.degrees(math.atan2(int(m.surface()[iz, ix].max()) - start[1] - 1.6, math.hypot(start[0] - q.x, start[2] - q.z))), 35)
        self.assertIn("lighthouse/top", m.marks)
        # a boat that fits: a sail over the water, lower than the lighthouse
        (x, z, _), = plan.spots["ship"]
        wool = [(X, Y, Z) for Y, Z, X in np.argwhere(np.isin(m.a, [i for i, s in enumerate(m.palette) if s.endswith("_wool")])).tolist() if abs(X + m.x0 - x) < 6 and abs(Z + m.z0 - z) < 6]
        self.assertGreater(len(wool), 40)
        self.assertLess(max(Y for _, Y, _ in wool), plan.G + 18)
        # nobody is caught in the water, wherever he falls in
        top, far = p.swimmers(m, start)
        self.assertLess(int((top & (far == 9999)).sum()), 6)
        self.assertLessEqual(int(far[top & (far < 9999)].max(initial=0)), p.SWIM + 7)
        ladders = [1 for x_ in (-3, 3) for z_ in range(3, 34) if m.name(x_, plan.G, z_) == "ladder"]
        self.assertGreaterEqual(len(ladders), 3, "ladders on both sides of the pier")
        # ground with life: boards along the water, several kinds of stone, and things people work with
        quay = plan.zone("quay")
        floor = {m.name(X, plan.G, Z) for X in range(int(quay.x - quay.rx), int(quay.x + quay.rx)) for Z in range(int(quay.z - quay.rz), int(quay.z + quay.rz))}
        self.assertGreater(len(floor), 7)
        self.assertTrue(any(n.startswith("stripped_") for n in floor))
        names = {s.partition("[")[0] for s in m.palette}
        self.assertTrue({"polished_blackstone_wall", "cobweb", "scaffolding", "barrel"} <= names)

    def test_the_underside_is_broad_and_lit(self) -> None:
        """What hung below the island was one black spike of forty blocks."""
        m, plan = build("map", name="Other")
        solid = m.a > 0
        rock = np.isin(m.a, [i for i, s in enumerate(m.palette) if s.partition("[")[0] in ("stone", "andesite", "tuff", "granite", "cobblestone", "mossy_cobblestone")])
        lowest = int(np.nonzero(rock.any((1, 2)))[0].min())
        self.assertGreater(lowest, plan.G - 40)
        self.assertGreater(int(rock[lowest + 8].sum()), 60, "eight blocks above its end the rock is still broad; the spike had one block there")
        lamps = np.isin(m.a, [i for i, s in enumerate(m.palette) if s.startswith("lantern[hanging=true") or "froglight" in s])
        self.assertGreater(int(lamps[:plan.G - 6].sum()), 8)
        self.assertTrue(solid.any())

    def test_an_older_map_keeps_its_shape(self) -> None:
        old = p.make("plaza", 4)
        self.assertEqual(old.keel, 0)
        self.assertNotIn("keel", old.text())
        self.assertIn("keel=", p.make("cove", 4).text())


class SomebodyToTouch(unittest.TestCase):
    def test_every_layout_has_somebody_beside_the_arrival(self) -> None:
        for layout in p.LAYOUTS:
            for seed in (2, 3):
                plan = p.make(layout, seed)
                known = p.check(plan)
                spot, a = p.greeter(plan), plan.zone("arrival")
                with self.subTest(layout=layout, seed=seed):
                    self.assertIsNotNone(spot)
                    self.assertLessEqual(math.hypot(spot[0] - a.x, spot[1] - a.z), 8)
                    self.assertLess(spot[1], a.z, "in front of him, not behind his back")
                    plan.spots["npc"] = [spot]
                    self.assertEqual(p.check(plan), known)

    def test_the_board_opens_the_menu_when_it_is_touched(self) -> None:
        m, _ = build("làng nhỏ", name="Board")
        signs = mckit_build.signs_to_touch(m, 0)
        self.assertGreaterEqual(len(signs), 3)
        (x, y, z), (dx, dz) = signs[0]
        self.assertTrue(m.name(x, y, z).endswith("_wall_sign"))
        self.assertEqual(m.name(x + dx, y, z + dz), "air", "the side one can touch")
        self.assertLess(math.dist((x, z), (m.marks["spawn"][0], m.marks["spawn"][2])), 10)
        self.assertIn("function ns:start/menu", json.dumps(m.data[x, y, z], default=str))

    def test_the_welcome_names_who_stands_there(self) -> None:
        near, far = {"npcs": ["Marin"], "marks": {"spawn": (0, 61, 37), "npc_marin": (4, 61, 33)}}, {"npcs": ["Marin"], "marks": {"spawn": (0, 61, 37), "npc_marin": (5, 61, 1)}}
        self.assertEqual([mckit_build.beside_arrival(x) for x in (near, far, {}, {"marks": {"spawn": (0, 0, 0)}})], ["Marin", "", "", ""])


class Pieces(unittest.TestCase):
    def test_lighthouse_boat_and_quay_tools_stand_by_themselves(self) -> None:
        m = Map(70, 60, 60)
        m.box(-34, 0, -29, 33, 9, 28, "stone"), m.box(-34, 10, -29, 33, 10, 28, "sand"), m.box(-10, 5, 0, 30, 10, 24, "water")
        lively.lighthouse(m, -20, 11, -12)
        lively.boat(m, 8, 10, 12, "east")
        for i, thing in enumerate((lively.crane, lively.anchor, lively.fish_rack, lively.lobster_pots)):
            thing(m, -8 + 10 * i, -10, "south")
        lively.fountain(m, 20, 11, -20, {"trim": "stone_brick", "floor": ["stone_bricks", "andesite"], "glow": "light_blue"})
        m.finish()
        self.assertEqual(m.problems(), [])
        self.assertTrue(m.walkable((-20, 11, 5), {"top": m.marks["lighthouse/top"]})["top"], "one can climb the lighthouse")


if __name__ == "__main__":
    unittest.main()
