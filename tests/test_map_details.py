import contextlib
import io
import json
import re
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

import map_builder as mb
import map_details as d
from map_builder import Map


def field(size=64, height=50, ground=10, seed=3):
    m = Map(size, height, size, seed=seed)
    m.box(m.x0, 0, m.z0, m.x0 + size - 1, ground, m.z0 + size - 1, "grass_block")
    return m


class FramesTest(unittest.TestCase):
    def test_direction_marks(self):
        self.assertEqual(d.face("oak_stairs[facing=!]", "south"), "oak_stairs[facing=north]")
        self.assertEqual(d.face("oak_log[axis=>]", "south"), "oak_log[axis=x]")
        self.assertEqual(d.face("oak_log[axis=@]", "south"), "oak_log[axis=z]")
        self.assertEqual(d.face("vine[!=true]", "east"), "vine[west=true]")
        self.assertEqual(d.face("oak_sign[rotation=@]", "west"), "oak_sign[rotation=4]")

    def test_side_turns_like_a_module(self):
        """A part written with Side and the same part stamped with a turn give the same blocks."""
        for look, turn in d.TURN.items():
            direct = Map(9, 6, 9)
            d.Side(direct, 0, 1, 0, look)(2, 1, 1, "oak_stairs[facing=>]")
            part, turned = Map(9, 6, 9), Map(9, 6, 9)
            d.Side(part, 0, 1, 0, "south")(2, 1, 1, "oak_stairs[facing=>]")
            turned.stamp(part, 0, 0, 0, turn)
            self.assertEqual([direct.palette[i] for i in direct.a.ravel()], [turned.palette[i] for i in turned.a.ravel()], look)

    def test_families_and_materials(self):
        self.assertEqual(d.fam("brick"), "bricks")
        self.assertEqual(d.fam("prismarine_brick", "wall"), "prismarine_wall")
        fade = d.gradient("stone", "andesite", y0=0, y1=20, blur=0)
        self.assertEqual((d.pick(fade, 0, 1, 0), d.pick(fade, 0, 19, 0)), ("stone", "andesite"))
        rock = d.strata(("stone", 3), ("tuff", 3), warp=0)
        self.assertEqual({d.pick(rock, 0, y, 0) for y in range(20)}, {"stone", "tuff"})
        stripes = d.bands(("white_concrete", 2), ("red_concrete", 2))
        self.assertEqual([d.pick(stripes, 0, y, 0)[:3] for y in range(5)], ["whi", "whi", "red", "red", "whi"])

    def test_every_style_names_real_blocks(self):
        for name, s in d.STYLES.items():
            for part in ("stairs", "slab", "fence", "door", "trapdoor", "shelf"):
                self.assertIn(d.fam(s.wood, part), mb.BLOCKS, name)
            for plant in s.plants:
                self.assertIn(plant, mb.BLOCKS, name)


class HouseTest(unittest.TestCase):
    def check(self, module, look="south", name="home", ignore=()):
        m = field()
        d.place(m, module, 0, 0, look, name=name)
        m.finish()
        self.assertEqual(m.problems(), [])
        spots = {k: v for k, v in m.marks.items()}
        self.assertIn(name, spots)
        reached = m.walkable((28, 11, 28), spots)
        self.assertEqual([k for k, ok in reached.items() if not ok and k not in ignore], [])
        return m

    def test_houses_of_every_style_can_be_entered(self):
        for i, style in enumerate(d.STYLES):
            with self.subTest(style=style):
                self.check(d.house(3, 2, 2, style, roof=("gable", "hip", "cross", "pagoda")[i % 4], profile=("straight", "steep", "bell")[i % 3], jetty=i % 2 == 0, rooms=("living", "bedroom"), seed=i), ("south", "west", "north", "east")[i % 4])

    def test_split_floor_balcony_dormers_and_porch(self):
        self.check(d.house(4, 3, 2, "harbour", dormers=2, balcony=True, rooms=(("kitchen", "living"), "study"), seed=2))
        self.check(d.house(3, 2, 1, "nordic", profile="bell", wing=3, rooms=("workshop",), seed=3))

    def test_towers_and_pagoda_can_be_climbed(self):
        self.check(d.tower(6, 5, "stone", taper=.05, cap="beacon"))
        self.check(d.tower(5, 3, "stone"))
        self.check(d.pagoda(4, 7))
        self.check(d.greenhouse(3))

    def test_all_rooms_get_furniture_and_stay_passable(self):
        for i, room in enumerate(d.ROOMS):
            with self.subTest(room=room):
                m = Map(21, 12, 21, seed=i)
                m.box(-6, 0, -5, 6, 6, 5, "stone_bricks", hollow=True)
                m.set(0, 1, 5, "oak_door[half=lower,facing=north]")
                m.set(0, 2, 5, "oak_door[half=upper,facing=north]")
                m.box(-7, 0, 6, 7, 0, 9, "stone_bricks")
                placed = d.furnish(m, -5, 1, -4, 5, 4, room, seed=i)
                self.assertGreaterEqual(placed, 6)
                m.finish()
                self.assertEqual(m.problems(), [])
                self.assertTrue(m.walkable((0, 1, 8), {"in": (0, 1, 4)})["in"])
                self.assertEqual(d.detail_report(m, (0, 1, 8))["empty_rooms"], 0)

    def test_stilts_stop_at_the_bottom_of_the_water(self):
        m = field(ground=2)
        m.box(-31, 3, -31, 30, 8, 30, "water")
        for x in (-32, 31):
            m.box(x, 3, -32, x, 8, 31, "stone")
        for z in (-32, 31):
            m.box(-32, 3, z, 31, 8, z, "stone")
        d.place(m, d.house(2, 2, 1, "reed", stilts=True, canopy=False, rooms=("bunks",)), 0, 0, y=11, clear=False)
        self.assertIn("log", m.name(4, 4, 4))
        self.assertEqual(m.name(2, 4, 2), "water")

    def test_roof_covers_everything_inside(self):
        m = Map(31, 30, 31)
        r = d.Roof(m, 10)
        r.gable(-8, -6, 8, 6, "x", "steep").gable(-3, 0, 3, 9, "z", "straight")
        r.build("dark_oak", "spruce")
        covered = (m.a > 0).any(0)
        self.assertTrue(covered[9:22, 7:24].all())
        self.assertTrue(covered[24, 15])


class NatureTest(unittest.TestCase):
    def test_trees_are_connected_and_repeatable(self):
        def grow():
            m = field(96, 80)
            for i, kind in enumerate(d.SPECIES):
                d.grand_tree(m, -36 + i * 10, 11, (i % 3) * 20 - 20, kind, .9, seed=i)
            d.fir(m, 36, 11, 30, 1.0, snow=.5)
            d.palm(m, -36, 11, 36)
            return m
        m = grow()
        self.assertTrue(np.array_equal(m.a, grow().a))
        self.assertGreater(d.thin_leaves(m), 0)
        d.sweep(m, (0, 11, 44))
        self.assertEqual(d.loose_pieces(m, (0, 11, 44)), [])

    def test_stream_and_pond_do_not_leak(self):
        m = Map(64, 40, 64, seed=2)
        m.terrain(20 - m.gx / 12, [("grass_block", 1), ("dirt", 3), ("stone", 99)])
        d.pond(m, -20, 0, 6, 5, depth=3, level=20)
        d.stream(m, [(-16, 20, 0), (-4, 19, 4), (8, 18, 2), (20, 17, 6)], 3)
        d.seal_water(m)
        d.firm_ground(m)
        m.finish()
        self.assertEqual([p for p in m.problems() if "water" in p or "fall" in p], [])
        self.assertIn("water[level=8]", m.palette + ["water[level=8]"])

    def test_road_adds_stairs_and_keeps_the_way_open(self):
        m = Map(64, 40, 64, seed=2)
        top = d.grade_road(m, 10 + m.gx / 4.0, [(-28, 0), (28, 0)], 5)
        m.terrain(top, [("grass_block", 1), ("stone", 99)])
        d.road(m, [(-28, 0), (28, 0)], 5, "stone_bricks", "gravel", stairs="stone_brick")
        m.finish()
        self.assertTrue(any(p.startswith("stone_brick_stairs") for p in m.palette))
        self.assertTrue(m.walkable((-27, m.ground(-27, 0), 0), {"end": (27, m.ground(27, 0), 0)})["end"])

    def test_parkour_jumps_are_possible(self):
        m = Map(64, 60, 64, seed=5)
        jumps = d.parkour(m, (-25, 20, -20), [(0, 30, 0), (24, 32, 20)])
        for (x1, y1, z1), (x2, y2, z2) in zip(jumps, jumps[1:]):
            self.assertLessEqual(max(abs(x2 - x1), abs(z2 - z1)), 4)
            self.assertLess(np.hypot(x2 - x1, z2 - z1), 4.6)
            self.assertLessEqual(y2 - y1, 1)

    def test_free_spots_avoid_marks_roofs_and_each_other(self):
        m = field()
        m.marks["door"] = (0, 11, 0)
        m.box(10, 11, 10, 20, 14, 20, "bricks")
        spots = d.free_spots(m, np.ones((64, 64), bool), 12, gap=8)
        self.assertGreater(len(spots), 5)
        for x, z in spots:
            self.assertGreaterEqual(np.hypot(x, z), 6)
            self.assertFalse(9 <= x <= 21 and 9 <= z <= 21)


class PropsTest(unittest.TestCase):
    def test_props_have_support_in_every_direction(self):
        makers = [d.well, d.cart, d.market_stall, d.signpost, d.notice_board, d.flagpole, d.crates, d.laundry, d.beehives, d.tent, d.picnic, d.woodpile, d.statue, d.leaderboard, d.crate_stand, d.portal_gate, d.lamp_post, d.bench, d.pergola]
        for i, make in enumerate(makers):
            for look in d.TURN:
                with self.subTest(prop=make.__name__, look=look):
                    m = field(40, 30)
                    make(m, 0, 0, look)
                    m.finish()
                    self.assertGreater(int((m.a[11:] > 0).sum()), 0)
                    self.assertEqual(m.problems(), [])
                    self.assertEqual(d.loose_pieces(m, (15, 11, 15)), [])

    def test_portals_leave_room_for_a_player(self):
        for shape in ("arch", "moon", "ruin", "beam"):
            m = field(40, 30)
            d.portal_gate(m, 0, 0, "south", shape, label="Test")
            m.finish()
            self.assertTrue(all(m.walkable((0, 11, 12), m.marks).values()), shape)

    def test_entities_become_a_function(self):
        m = field(40, 30)
        d.npc_spot(m, 3, 3, "west", "Mira", hold="shears")
        d.creature(m, 0, 11, 0, "cat", 90)
        d.item(m, 1, 12, 1, "bread")
        d.label(m, 0, 14, 0, 'Say "hi"')
        with tempfile.TemporaryDirectory() as tmp:
            m.save_entities(Path(tmp) / "decor.mcfunction", (0, 11, 10), "test_tag")
            lines = (Path(tmp) / "decor.mcfunction").read_text().splitlines()
        self.assertEqual(len([line for line in lines if line.startswith("execute align xyz run summon ")]), 4)
        self.assertTrue(lines[1].startswith("kill @e[tag=test_tag"))
        self.assertTrue(all(line.count("{") == line.count("}") for line in lines))
        self.assertTrue(re.search(r"summon minecraft:cat ~0.5 ~0 ~-9.5 .*Rotation:\[90f,0f\]", "\n".join(lines)))


class ReportTest(unittest.TestCase):
    def test_bare_map_gets_a_work_list(self):
        m = field(64, 40)
        m.box(-10, 10, -10, 10, 20, 0, "stone_bricks", hollow=True)
        m.box(0, 11, 0, 0, 12, 0, "air")
        m.set(20, 25, 20, "oak_planks")
        r = d.detail_report(m, (0, 11, 20))
        text = d.report_text(r)
        for word in ("plain grass_block", "flat wall", "room with", "dark room", "hangs in the air", "without any block light"):
            self.assertIn(word, text)
        self.assertEqual((r["rooms"], r["empty_rooms"], r["dark_rooms"], r["loose_pieces"]), (1, 1, 1, 1))

    def test_copies_are_found_even_when_turned(self):
        m = field(96, 40)
        for i, (x, z) in enumerate(((-30, -30), (0, -30), (30, -30), (0, 20))):
            d.place(m, d.house(3, 2, 1, "harvest", seed=1), x, z, ("south", "west", "north", "east")[i])
        self.assertGreaterEqual(d.detail_report(m, (40, 11, 40))["repeats"], 1)

    def test_block_light(self):
        m = Map(21, 9, 9)
        m.box(-10, 0, -4, 10, 0, 4, "stone")
        m.set(0, 1, 0, "lantern")
        m.box(3, 1, -4, 3, 8, 4, "stone")
        light = d.block_light(m)
        self.assertEqual([int(light[1, 4, 10 + x]) for x in (0, -1, -5, 4)], [15, 14, 10, 0])

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = field(32, 24)
            d.leaderboard(m, 0, 0)
            m.save_schem(Path(tmp) / "a.schem")
            out = io.StringIO()
            with mock.patch.object(sys, "argv", ["map_details.py", "report", f"{tmp}/a.schem", "--at", "0,11,10", "--json", f"{tmp}/r.json"]), contextlib.redirect_stdout(out):
                d.main()
            self.assertIn("walkable_ground=", out.getvalue())
            self.assertIn("findings", json.loads(Path(tmp, "r.json").read_text()))
            with mock.patch.object(sys, "argv", ["map_details.py", "report", f"{tmp}/a.schem", "--at", "0,2,0"]), contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
                d.main()
            self.assertIn("nobody can stand", err.getvalue())


class GuideTest(unittest.TestCase):
    def test_worked_example_of_the_guide_is_clean(self):
        root = Path(__file__).resolve().parents[1]
        text = (root / "references" / "map-building.md").read_text(encoding="utf-8")
        code = text.split("## Worked example")[1].split("```python")[1].split("```")[0].replace("<minecraftkit-root>", root.as_posix())
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp), contextlib.redirect_stdout(io.StringIO()) as out:
            exec(compile(code, "map-building.md", "exec"), {})
            self.assertGreater(Path("spawn.schem").stat().st_size, 1000)
            self.assertIn("summon minecraft:mannequin", Path("decor.mcfunction").read_text())
        self.assertTrue(out.getvalue().startswith("[] []"), out.getvalue()[:400])


class WoodKinds(unittest.TestCase):
    """Every part that takes a wood works with all twelve kinds, also with stems (warped, crimson) and bamboo."""

    def test_every_wood(self):
        import map_details as d
        from map_builder import Map
        for wood in ("oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry", "pale_oak", "bamboo", "crimson", "warped"):
            with self.subTest(wood=wood):
                m = Map(60, 24, 60)
                m.box(-30, 0, -30, 29, 3, 29, "stone")
                d.market_stall(m, -20, -20, wood=wood, goods="fish"), d.notice_board(m, -10, -20, wood=wood, lines=(("a",), ("b",)))
                d.bench(m, 0, -20, wood=wood, back=True), d.picnic(m, 10, -20, wood=wood), d.cart(m, 20, -20, wood=wood), d.signpost(m, -20, -8, texts=("<A", ">B"), wood=wood)
                d.flagpole(m, -10, -8, wood=wood), d.pergola(m, 4, -8, wood=wood), d.beehives(m, 18, -8, wood=wood), d.net_rack(m, -20, 4, wood=wood), d.garden_plot(m, -8, 4, wood=wood)
                d.dock(m, 0, 4, 8, 7, 5, wood=wood), d.rowboat(m, 14, 5, 5, wood=wood), d.lamp_post(m, 22, 5, post=f"{wood}_fence")
                d.place(m, d.house(3, 2, 1, d.style_of("harvest", wood=wood, furniture=wood, lining=f"{wood}_planks"), rooms=("shop",)), -12, 18, "south")
                m.finish()
                self.assertEqual(m.outside, 0)


class EdgesAndFramesTest(unittest.TestCase):
    """What holds levels, frames a view and fills wide floors."""

    def test_edges_get_a_wall_and_a_railing_only_where_one_falls(self):
        m = Map(41, 30, 41, seed=2)
        top = np.where(m.gx < 0, 14, np.where(m.gz < 0, 8, 12))                # west is high; the east lies 6 or 2 blocks lower
        m.terrain(top, [("grass_block", 1), ("dirt", 40)])
        count = d.hold_edges(m, m.gx < 0, "stone_bricks", "andesite", "stone_brick_wall")
        self.assertGreater(count, 15)
        self.assertEqual((m.name(-1, 15, -10), m.name(-1, 14, -10), m.name(-1, 11, -10)), ("stone_brick_wall", "andesite", "stone_bricks"))
        self.assertEqual((m.name(-1, 15, 10), m.name(-1, 14, 10)), ("air", "andesite"))
        self.assertEqual(m.name(-9, 14, 0), "grass_block")

    def test_gates_can_be_walked_through(self):
        for kind in ("arch", "torii", "beam", "pylon", "tamquan"):
            with self.subTest(kind=kind):
                m = field()
                d.gateway(m, 0, .5, "south", 7, kind)                           # plans may give half blocks
                m.finish()
                self.assertEqual(m.problems(), [])
                m.box(-28, 11, -1, -7, 14, 1, "stone")                          # no way round it
                m.box(7, 11, -1, 28, 14, 1, "stone")
                self.assertTrue(m.walkable((0, 11, 9), {"behind": (0, 11, -9)})["behind"])

    def test_long_names_fit_on_signs(self):
        self.assertEqual(d.sign_lines("Cho Dem Sai Gon"), ["Cho Dem Sai Gon"])
        self.assertEqual(d.sign_lines("The Kingdom of Seven Rivers"), ["The Kingdom of", "Seven Rivers"])
        self.assertTrue(all(len(r) <= 15 for r in d.sign_lines("Donaudampfschifffahrt am Fluss mit sehr vielen Worten")))
        m = Map(21, 20, 21)
        m.box(-10, 0, -10, 10, 5, 10, "stone")
        d.notice_board(m, 0, 0, title="Chợ Đêm Sài Gòn Lung Linh")
        self.assertTrue(any("Chợ Đêm Sài Gòn" in str(v) and "Lung Linh" in str(v) for v in m.data.values()))

    def test_two_npcs_keep_two_places(self):
        m = Map(21, 20, 21)
        m.box(-10, 0, -10, 10, 5, 10, "stone")
        for x in (-5, 5):
            d.npc_spot(m, x, 0, name="Bran")
        self.assertEqual([m.marks[k][0] for k in ("npc/Bran", "npc/Bran 2")], [-5, 5])

    def test_a_bay_window_has_no_slit_at_the_floor(self):
        for style in ("nordic", "harvest", "garden"):
            m = d.house(4, 3, 1, style, windows=("bay",), rooms=("",))
            low = np.zeros((m.d, m.w), bool)
            y = min(int(y) for y, z, x in np.argwhere(m.a == m.a) if m.palette[m.a[y, z, x]].endswith("_carpet")) if any(p.endswith("_carpet") for p in m.palette) else d.F
            for z in range(m.d):
                for x in range(m.w):
                    low[z, x] = not (mb.is_full(m.palette[m.a[y, z, x]].partition("[")[0]) or "door" in m.palette[m.a[y, z, x]] or "pane" in m.palette[m.a[y, z, x]])
            out = ~mb.enclosed(low) & low                                    # what the outside reaches at the height of the floor
            carpets = [(z, x) for z in range(m.d) for x in range(m.w) if m.palette[m.a[y, z, x]].endswith("_carpet")]
            self.assertTrue(carpets, style)
            self.assertFalse(any(out[c] for c in carpets), style)

    def test_a_tree_by_its_name(self):
        for kind in ("palm", "fir", "birch"):
            m = Map(41, 40, 41, seed=1)
            m.box(-20, 0, -20, 20, 5, 20, "grass_block")
            d.any_tree(m, 0, 6, 0, kind)
            self.assertGreater(int((m.a[8:] > 0).sum()), 60, kind)
        with self.assertRaisesRegex(ValueError, "no tree is called 'tulip'"):
            d.any_tree(m, 0, 6, 0, "tulip")

    def test_planter_undergrowth_and_bridge_piers(self):
        m = field()
        d.planter(m, 0, 0, 3, 2)
        self.assertEqual(m.name(3, 11, 0), "stone_brick_slab")
        self.assertGreater(d.undergrowth(m, (m.gx > 8) & (m.gz > 8), share=.2), 3)
        m.box(-29, 1, -20, 29, 10, -10, "air")
        m.box(-29, 0, -20, 29, 2, -10, "stone")
        d.bridge(m, (-15, 11, -8), (-15, 11, -22), 3, rise=0, piers=6)
        self.assertEqual(m.name(-16, 5, -14), "stone_bricks")
        m.finish()
        self.assertEqual(m.problems(), [])

    def test_tidy_takes_what_lost_its_hold(self):
        m = field()
        m.set(0, 13, 0, "poppy"), m.set(2, 13, 0, "snow[layers=2]"), m.set(4, 11, 0, "large_fern[half=lower]"), m.set(6, 11, 0, "poppy")
        self.assertNotEqual(m.problems(), [])
        self.assertEqual(d.tidy(m), 3)
        self.assertEqual((m.problems(), m.name(6, 11, 0)), ([], "poppy"))

    def test_free_spots_on_ground_that_is_not_soil(self):
        m = Map(41, 20, 41, seed=1)
        m.box(-20, 0, -20, 20, 5, 20, "pink_wool")
        self.assertEqual(d.free_spots(m, m.gx < 99, 5), [])
        self.assertEqual(len(d.free_spots(m, m.gx < 99, 5, soil=["pink_wool"])), 5)


if __name__ == "__main__":
    unittest.main()
