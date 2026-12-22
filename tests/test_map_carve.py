import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

try:
    import numpy as np
except ImportError:
    raise unittest.SkipTest("numpy is not installed")

import map_carve as c
import map_details as d
from map_builder import Map


def rock(w=60, h=50, depth=60, top=40, seed=2):
    m = Map(w, h, depth, seed=seed)
    m.box(m.x0, 0, m.z0, m.x0 + w - 1, top, m.z0 + depth - 1, "stone")
    return m


class LevelTest(unittest.TestCase):
    def test_work_below_a_ceiling(self):
        m = rock()
        m.box(-10, 10, -10, 10, 15, 10, "air")
        self.assertEqual(m.ground(0, 0), 41)
        with m.level(15):
            self.assertEqual((m.ground(0, 0), m.ground(20, 0)), (10, -1))
            self.assertEqual(int(m.surface()[30, 30]), 10)
            d.boulders(m, 4, 4, 1.5)
            d.well(m, -4, -4)
            spots = d.free_spots(m, np.ones((60, 60), bool), 5, gap=4)
            m.scatter([("red_mushroom", 1)], .6, on=("stone",))
        self.assertTrue(spots and all(abs(x) <= 10 and abs(z) <= 10 for x, z in spots))
        self.assertEqual(int((m.a[41:] > 0).sum()), 0)                         # nothing landed on the summit
        self.assertEqual(m.ground(0, 0), 41)

    def test_a_house_in_a_cave_leaves_the_rock_above_it(self):
        m = rock(80, 60, 80, 50)
        m.box(-14, 10, -14, 14, 26, 14, "air")
        d.place(m, d.house(2, 2, 1, "dwarven", chimney=False), 0, 0, y=10, name="home")
        self.assertTrue((m.a[28:51] > 0).all())
        m.finish()
        m.box(-3, 10, 14, 3, 14, 39, "air")
        self.assertTrue(m.walkable((0, 10, 30), m.marks)["home"])
        self.assertEqual(d.detail_report(m, (0, 10, 30), kind="underground")["roof_holes"], 0)
        m.box(6, 26, 6, 9, 50, 9, "air")                                       # a drilled shaft is noticed
        self.assertEqual(d.detail_report(m, (0, 10, 30), kind="underground")["roof_holes"], 1)


class ChecksTest(unittest.TestCase):
    def test_lava_and_melting(self):
        m = rock(20, 12, 20, 4)
        m.set(0, 5, 0, "lava")
        m.set(5, 5, 5, "snow[layers=2]")
        m.set(6, 5, 5, "lantern")
        m.set(5, 4, 7, "ice")
        text = " ".join(m.problems())
        self.assertIn("lava will spill", text)
        self.assertIn("will melt beside a lamp: snow", text)
        self.assertIn("will melt beside a lamp: ice", text)
        self.assertEqual(m.melt(), 2)
        self.assertNotIn("melt", " ".join(m.problems()))

    def test_one_way_places(self):
        m = rock(30, 20, 30, 8)
        m.box(-8, 6, -8, -4, 8, -4, "air")                                     # a pit three deep
        found = m.one_way((5, 9, 5))
        self.assertEqual((len(found), found[0][0]), (1, 25))
        m.box(-8, 6, -8, -8, 8, -8, "ladder[facing=south]")
        self.assertEqual(m.one_way((5, 9, 5)), [])
        m.box(-8, 6, -8, -8, 8, -8, "air")
        self.assertGreater(m.close_traps((5, 9, 5)), 24)
        self.assertEqual(m.one_way((5, 9, 5)), [])

    def test_lost_blocks_are_counted(self):
        m = Map(10, 10, 10)
        m.set(20, 1, 0, "stone")
        m.box(3, 0, 0, 8, 0, 0, "stone")
        self.assertEqual(m.outside, 5)

    def test_high_halls_count_as_rooms(self):
        m = rock(70, 60, 70, 50)
        m.box(-20, 10, -20, 20, 32, 20, "air")
        r = d.detail_report(m, (0, 10, 0), kind="underground")
        self.assertEqual((r["halls"], r["dark_rooms"]), (1, 1))
        self.assertIn("(wanted", d.report_text(r))


class DigTest(unittest.TestCase):
    def dig(self, vault):
        m = rock(60, 60, 60, 55)
        dig = c.Dig(m).hall("hall", -12, -16, 12, 8, 10, 7, vault, bay=8).tunnel("way", [(0, 10, 7), (0, 10, 28)], 5, 4, order="castle")
        self.assertEqual(dig.cut(), [])
        dig.columns("hall", 4)
        c.brighten(m, (0, 10, 24), 6)
        m.finish()
        return m

    def test_every_vault_is_closed_lit_and_reachable(self):
        for vault in ("flat", "barrel", "pointed", "groin", "dome", "coffer"):
            with self.subTest(vault=vault):
                m = self.dig(vault)
                self.assertEqual(m.problems(), [])
                self.assertTrue(all(m.walkable((0, 10, 24), m.marks).values()))
                r = d.detail_report(m, (0, 10, 24), kind="underground")
                self.assertEqual((r["dark_rooms"], r["loose_pieces"], r["roof_holes"]), (0, 0, 0))

    def test_neighbours_do_not_wall_each_other_up(self):
        m = rock()
        c.Dig(m).hall("a", -12, -5, -1, 5, 10, 5, "flat").hall("b", 0, -5, 10, 5, 10, 5, "flat").cut()
        self.assertEqual(m.name(0, 12, 0), "air")
        self.assertEqual(m.name(-1, 12, 0), "air")

    def test_thin_rock_is_reported_and_sheltered(self):
        m = Map(70, 70, 70, seed=2)
        land = c.landform(m, "plot", level=20)
        dig = c.Dig(m).hall("deep", -8, -8, 8, 8, 12, 7, "barrel")
        c.raise_land(m, land)
        self.assertTrue(any("deep" in line for line in dig.cover()))
        m = Map(70, 70, 70, seed=2)
        dig = c.Dig(m).hall("deep", -8, -8, 8, 8, 12, 7, "barrel")
        c.raise_land(m, dig.shelter(c.landform(m, "plot", level=20)))
        self.assertEqual(dig.cut(), [])

    def test_sloping_tunnels_can_be_walked_both_ways(self):
        m = rock(80, 60, 80, 55)
        line = [(-30, 30, -20), (-5, 24, -5), (20, 12, 10)]
        dig = c.Dig(m).tunnel("down", line, 5, 5, "rough", stairs="stone").cave("end", 26, 12, 9, 9, 12, 8)
        self.assertEqual(dig.cut(), [])
        c.mine_frames(m, line, track=False)
        m.finish()
        self.assertTrue(m.walkable((-29, 30, -20), m.marks)["end"])
        self.assertTrue(m.walkable(m.marks["end"], {"back": (-29, 30, -20)})["back"])


class LandTest(unittest.TestCase):
    def test_every_landform_meets_the_border_cleanly(self):
        for kind in ("plot", "island", "mountain", "cliff", "valley", "harbour", "underground", "city"):
            with self.subTest(kind=kind):
                m = Map(64, 90, 64, seed=3)
                ridges = [[(-20, -20, 30), (20, -24, 40)]] if kind == "mountain" else ()
                c.raise_land(m, c.landform(m, kind, 40, ridges=ridges), layers=[("grass_block", 1)])
                rim = np.concatenate([m.a[:, 0], m.a[:, -1], m.a[:, :, 0], m.a[:, :, -1]], 1)
                self.assertEqual(int((rim[5] > 0).all()), int(kind != "island"))
                self.assertEqual(int((rim > 0).any()), int(kind != "island"))
                self.assertEqual(m.outside, 0)
        with self.assertRaises(ValueError):
            c.landform(Map(16, 60, 16), "cake")

    def test_cliffs_are_not_pipes(self):
        m = Map(80, 90, 80, seed=3)
        c.raise_land(m, c.landform(m, "cliff", 60, drop=36))
        solid = m.a > 0
        hanging = solid[1:] & ~solid[:-1]
        self.assertGreater(int(hanging[20:].sum()), 40)


class ReliefTest(unittest.TestCase):
    def test_every_order_carves_a_walkable_gate(self):
        for order in c.ORDERS:
            with self.subTest(order=order):
                m = rock(60, 60, 40, 9)
                m.box(-30, 10, -20, 29, 50, -6, "stone")
                front = c.gate_front(16, 34, order, gate=(3, 8), emblem="star")
                front.carve(m, 0, 10, -5, "south", back=14)
                m.finish()
                self.assertEqual(m.problems(), [])
                self.assertTrue(m.walkable((0, 10, 10), {"through": (0, 10, -12)})["through"])
                self.assertGreater(len({int(v) for v in front.depth.ravel()}), 4)

    def test_same_wall_in_all_directions(self):
        counts = set()
        for look in d.TURN:
            m = rock(50, 40, 50, 9)
            c.Relief(6, 14).pier(5, 0, 12).niche(0, 2, 1, 4).cornice(12).carve(m, 0, 10, 0, look)
            counts.add(int((m.a[10:] > 0).sum()))
        self.assertEqual(len(counts), 1)


class PartsTest(unittest.TestCase):
    def test_parts_stand_firmly(self):
        parts = {"dwarf": lambda m: c.colossus(m, 0, 10, 0), "guard": lambda m: c.colossus(m, 0, 10, 0, "west", "guard", "sword", "castle"), "forge": lambda m: c.great_forge(m, 0, 10, 0, chimney=False), "brazier": lambda m: c.brazier(m, 0, 10, 0, large=True),
                 "headframe": lambda m: c.headframe(m, 0, 10, 0), "cask": lambda m: c.cask(m, 0, 10, 0), "still": lambda m: c.still(m, 0, 10, 0), "wall": lambda m: c.curtain_wall(m, [(-20, 0), (20, 0)], gate=(0, 0)),
                 "onion": lambda m: c.dome(m, 0, 10, 0, 6, "onion"), "round": lambda m: c.dome(m, 0, 10, 0, 6), "column": lambda m: c.column(m, 0, 10, 0, 16, "gothic", "cluster", 2)}
        for name, make in parts.items():
            with self.subTest(part=name):
                m = rock(60, 60, 60, 9)
                make(m)
                m.finish()
                self.assertEqual(m.problems(), [])
                self.assertEqual(d.loose_pieces(m, (25, 10, 25)), [])

    def test_lava_fall_keeps_its_lava(self):
        m = rock(40, 40, 40, 30)
        m.box(-8, 10, -4, 8, 22, 10, "air")
        c.lava_fall(m, 0, 10, -4, "south", 8)
        m.finish()
        self.assertEqual(m.problems(), [])

    def test_chandelier_needs_a_ceiling(self):
        m = rock(40, 40, 40, 30)
        m.box(-8, 10, -8, 8, 24, 8, "air")
        self.assertTrue(c.chandelier(m, 0, 18, 0, 3, 2))
        self.assertEqual(m.finish().problems(), [])
        self.assertFalse(c.chandelier(rock(20, 40, 20, 5), 0, 12, 0))

    def test_new_house_styles_and_flat_roofs(self):
        for i, style in enumerate(("dwarven", "castle", "gothic", "oriental", "elven", "ruin", "modern", "scifi")):
            with self.subTest(style=style):
                m = rock(50, 50, 50, 10)
                d.place(m, d.house(3, 2, 2, style, roof="flat" if i % 2 else "gable", parapet=("wall", "battlement", "glass")[i % 3], height=3 + i % 2, rooms=("living", "study"), seed=i), 0, 0, name="a")
                m.finish()
                self.assertEqual(m.problems(), [])
                self.assertTrue(all(m.walkable((20, 11, 20), m.marks).values()))

    def test_tall_houses_can_be_climbed(self):
        for bays, floors, height in ((2, 3, 4), (3, 3, 4), (3, 4, 3), (5, 3, 4)):
            with self.subTest(bays=bays, floors=floors):
                m = rock(50, 70, 50, 10)
                d.place(m, d.house(bays, 3, floors, "castle", height=height, rooms=("living", "study", "storage", "bedroom")[:floors], seed=bays), 0, 0, name="k")
                d.place(m.finish(), d.tower(6, 2, "castle", cap="battlement"), -17, 0, name="t")
                self.assertTrue(all(m.walkable((0, 11, 22), m.marks).values()))
        with self.assertRaises(ValueError):
            d.house(4, 3, 3, rooms=("living", ("study", "bedroom"), "storage"))

    def test_ruin_removes_the_upper_parts_first(self):
        m = rock(50, 50, 50, 10)
        d.place(m, d.house(3, 2, 2, "ruin"), 0, 0)
        before = (m.a[11:] > 0).sum((1, 2))
        self.assertGreater(c.ruin(m, -8, 11, -7, 8, 35, 8, .5), 100)
        after = (m.a[11:] > 0).sum((1, 2))
        self.assertLess(after[12] / before[12], after[2] / before[2])

    def test_person_options(self):
        m = Map(10, 10, 10)
        d.person(m, .5, 1, .5, 0, "Brokk", scale=.75, head="iron_helmet", robe=None, Tags=["smith"])
        self.assertEqual(m.problems(), [])
        m.set(1, 1, 0, "stone")
        self.assertEqual(m.problems(), [])                                     # beside, not inside
        m.set(0, 1, 0, "stone")
        self.assertIn("figure stands inside a block", m.problems()[0])
        tags = m.entities[0][5]
        self.assertEqual((tags["attributes"][0]["base"], tags["Tags"], tags["equipment"]["head"]["id"]), (.75, ["smith"], "minecraft:iron_helmet"))


class GuideTest(unittest.TestCase):
    def snippets(self):
        text = (Path(__file__).resolve().parents[1] / "references" / "map-types.md").read_text(encoding="utf-8")
        return [part.split("```")[0] for part in text.split("```python\n")[1:]]

    def test_examples_run_and_are_clean(self):
        level, relief, castle = self.snippets()
        m = rock(120, 70, 120, 60)
        m.box(-50, 41, -40, -5, 52, 20, "air")
        exec(level, {"m": m, "d": d, "home": d.house(2, 2, 1, "dwarven")})
        self.assertEqual(int((m.a[61:] > 0).sum()), 0)
        m = rock(60, 60, 60, 9)
        exec(relief, {"m": m, "c": c, "x": 0, "y": 10, "z": 0})
        self.assertEqual(m.finish().problems(), [])
        m = rock(100, 60, 80, 20)
        exec(castle, {"m": m, "c": c, "d": d, "G": 20})
        d.place(m, d.house(5, 4, 3, "castle", roof="flat", parapet="battlement"), 0, -8, y=21, name="keep")
        m.finish()
        self.assertEqual(m.problems(), [])
        self.assertTrue(all(m.walkable((0, 21, 36), m.marks).values()))
        self.assertEqual(d.loose_pieces(m, (0, 21, 36)), [])


class RenderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import PIL  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("Pillow is not installed")
        from map_render import Renderer
        m = rock(40, 40, 40, 20)
        m.box(-8, 10, -8, 8, 15, 8, "air")
        m.set(0, 10, 0, "lantern")
        m.set(6, 21, 6, "gold_block")
        cls.m, cls.r = m, Renderer(m)

    def test_views_show_what_they_should(self):
        size = (64, 40)
        sky = self.r.view("30:30", size)[0, 0]
        self.assertGreater(int(sky[2]), int(sky[0]))
        inside = self.r.view("stand:-6:10:0:-90:0", size)
        self.assertGreater(int(inside.max()), 200)                             # the lantern
        self.assertLess(int(inside[0, 0].max()), 160)
        plan = self.r.view("plan:12", size)
        self.assertGreater(int(plan[20, 26].max()), int(plan[2, 32].max()) + 10)   # floor of the room against sawn rock
        self.assertEqual(self.r.view("top!cut=18", size, fine=True).shape, (80, 128, 3))

    def test_mistakes_are_explained(self):
        for bad in ("stand:1:2", "plan", "30", "10:20!foo", "a:b"):
            with self.assertRaises(ValueError):
                self.r.view(bad, (16, 10))

    def test_command_line_needs_no_browser(self):
        import map_shots
        with tempfile.TemporaryDirectory() as tmp:
            self.m.save_schem(Path(tmp) / "a.schem")
            with mock.patch.object(sys, "argv", ["map_shots.py", f"{tmp}/a.schem", f"{tmp}/a.jpg", "30:30", "top", "--size", "80x50"]), contextlib.redirect_stdout(io.StringIO()):
                map_shots.main()
            self.assertGreater((Path(tmp) / "a.jpg").stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()
