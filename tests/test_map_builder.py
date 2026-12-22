import gzip
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

try:
    import numpy as np
except ImportError:
    raise unittest.SkipTest("numpy is not installed")

from map_builder import Byte, Float, Map, banner_data, book_data, canonical, light_level, load_schem, read_nbt, rotate, sign_text, snbt


class MapBuilderTest(unittest.TestCase):
    def test_states_are_completed_and_checked(self):
        self.assertEqual(canonical("oak_stairs[facing=east]"), "oak_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]")
        self.assertIn("persistent=true", canonical("oak_leaves"))
        for bad in ("chain", "oak_stairs[facing=up]", "stone[axis=y]"):
            with self.assertRaises(ValueError):
                canonical(bad)

    def test_rotation(self):
        self.assertIn("facing=south", rotate("oak_stairs[facing=east,half=top]", 1))
        self.assertIn("axis=z", rotate("oak_log[axis=x]", 1))
        self.assertIn("east=true", rotate("oak_fence[north=true,east=false,south=false,west=false]", 1))

    def test_finish_joins_neighbours(self):
        m = Map(9, 5, 9)
        for x in range(-1, 2):
            m.set(x, 1, 0, "oak_fence")
        m.set(0, 1, 3, "oak_stairs[facing=south]")
        m.set(0, 1, 4, "oak_stairs[facing=east]")
        m.finish()
        self.assertIn("east=true", m.get(0, 1, 0))
        self.assertIn("north=false", m.get(0, 1, 0))
        self.assertIn("shape=outer_left", m.get(0, 1, 3))

    def test_problems(self):
        m = Map(9, 6, 9)
        m.set(0, 3, 0, "poppy")
        m.set(2, 3, 0, "sand")
        m.set(-2, 3, 0, "lantern[hanging=true]")
        text = " ".join(m.problems())
        for word in ("poppy", "sand", "lantern"):
            self.assertIn(word, text)
        sealed = Map(5, 4, 5)
        sealed.box(-1, 0, -1, 1, 1, 1, "stone")
        sealed.set(0, 1, 0, "water")
        self.assertEqual(sealed.problems(), [])
        sealed.set(0, 0, 0, "hanging_roots")                                   # water washes plants away
        self.assertIn("water will drop", " ".join(sealed.problems()))

    def test_walkable(self):
        m = Map(21, 8, 9)
        m.box(-10, 0, -4, 10, 0, 4, "stone")
        m.box(4, 1, -4, 4, 3, 4, "stone")
        self.assertEqual(m.walkable((-8, 1, 0), {"near": (2, 1, 0), "behind wall": (8, 1, 0)}), {"near": True, "behind wall": False})

    def test_fences_block_the_way_and_ladders_open_it(self):
        m = Map(21, 12, 9)
        m.box(-10, 0, -4, 10, 0, 4, "stone")
        m.box(-3, 1, -4, -3, 1, 4, "oak_fence")
        m.box(5, 1, -4, 10, 6, 4, "stone")
        goals = {"yard": (0, 1, 0), "roof": (7, 7, 0)}
        self.assertEqual(m.walkable((-8, 1, 0), goals), {"yard": False, "roof": False})
        m.set(-3, 1, 0, "oak_fence_gate[facing=east]")
        m.box(4, 1, 0, 4, 6, 0, "ladder[facing=west]")
        self.assertEqual(m.walkable((-8, 1, 0), goals), {"yard": True, "roof": True})

    def test_missing_support_is_reported(self):
        m = Map(15, 8, 15)
        m.box(-7, 0, -7, 7, 0, 7, "stone")
        m.set(0, 3, 0, "wall_torch[facing=north]")
        m.set(3, 1, 0, "red_bed[part=foot,facing=north]")
        m.set(-3, 1, 0, "oak_door[half=lower,facing=north]")
        m.set(0, 4, 4, "white_carpet")
        text = " ".join(m.problems())
        for word in ("nothing to hang on: wall_torch", "half a bed", "cut in half: oak_door", "nothing to stand on: white_carpet"):
            self.assertIn(word, text)
        m = Map(15, 8, 15)
        m.box(-7, 0, -7, 7, 0, 7, "stone")
        m.box(0, 1, 1, 0, 3, 1, "stone")
        m.set(0, 3, 0, "wall_torch[facing=north]")
        m.set(3, 1, 0, "red_bed[part=foot,facing=north]")
        m.set(3, 1, -1, "red_bed[part=head,facing=north]")
        self.assertEqual(m.problems(), [])

    def test_modules_cut_rooms_and_carry_their_data(self):
        part = Map(7, 6, 7, module=True)
        part.box(-2, 0, -2, 2, 4, 2, "bricks", hollow=True)
        part.box(-1, 1, -1, 1, 3, 1, "air")
        part.set(0, 1, -1, "oak_wall_sign[facing=south]", data=sign_text("Hi"))
        part.marks["bed"] = (1, 1, 0)
        part.entities.append((1, 1, 0, 0, "cat", {}))
        m = Map(21, 10, 21)
        m.box(-10, 0, -10, 10, 6, 10, "stone")
        m.stamp(part, 4, 0, 0, turn=1)
        self.assertEqual(m.name(4, 2, 0), "air")
        self.assertEqual(m.name(8, 2, 0), "stone")
        self.assertEqual(m.get(5, 1, 0), canonical("oak_wall_sign[facing=west]"))
        self.assertEqual(m.data[(5, 1, 0)]["front_text"]["messages"][0], "Hi")
        self.assertEqual(m.marks["bed"], (4, 1, 1))
        self.assertEqual(m.entities[0][:4], (4, 1, 1, 90))
        m.blob(4, 2, 0, 2, block="oak_leaves", keep=True)
        m.set(4, 2, 0, "oak_leaves", keep=True)
        self.assertEqual(m.name(4, 2, 0), "air")                               # trees stay out of rooms

    def test_light_levels(self):
        self.assertEqual([light_level(canonical(s)) for s in ("lantern", "candle[candles=3,lit=true]", "candle", "furnace[lit=true]", "sea_lantern", "stone", "waxed_oxidized_copper_lantern")], [15, 9, 0, 13, 15, 0, 15])

    def test_schematic_round_trip_with_block_entities(self):
        m = Map(12, 8, 9)
        m.box(-6, 0, -4, 5, 0, 4, "stone_bricks")
        for i, block in enumerate(("oak_planks", "bricks", "tuff")):
            m.set(i, 1, 0, block)
        m.set(0, 2, 0, "oak_sign[rotation=8]", data=sign_text("Shop", glow=True))
        m.set(1, 2, 0, "red_banner", data=banner_data(("circle", "white")))
        m.set(2, 2, 0, "lectern[has_book=true]", data=book_data("Title", "Author", "One", "Two"))
        m.set(3, 1, 0, "chest")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.schem"
            m.save_schem(path)
            back = load_schem(path)
            body = read_nbt(gzip.decompress(path.read_bytes()))["Schematic"]
        self.assertEqual([m.palette[i] for i in m.a.ravel()], [back.palette[i] for i in back.a.ravel()])
        self.assertEqual({e["Id"] for e in body["Blocks"]["BlockEntities"]}, {"minecraft:sign", "minecraft:banner", "minecraft:lectern", "minecraft:chest"})
        self.assertEqual(back.data[(0, 2, 0)]["front_text"]["messages"][0], "Shop")

    def test_snbt(self):
        self.assertEqual(snbt({"a": Byte(1), "b": [Float(.5), 2.0], "c:d": 'say "x"', "e": 7}), '{a:1b,b:[0.5f,2d],"c:d":"say \\"x\\"",e:7}')

    def test_a_map_grows_for_a_taller_module(self):
        m, tower = Map(40, 20, 40), Map(5, 30, 5, module=True)
        m.box(-20, 0, -20, 19, 4, 19, "stone")
        tower.box(-2, 0, -2, 2, 29, 2, "bricks")
        tower.box(-1, 1, -1, 1, 28, 1, "air")
        m.stamp(tower, 0, 5, 0)
        self.assertEqual((m.name(2, 34, 2), m.name(0, 10, 0), m.outside), ("bricks", "air", 0))
        self.assertEqual(m.a.shape, m.rooms.shape)
        self.assertGreater(m.h, 35)
        m.stamp(tower, 19, 5, 0)
        self.assertGreater(m.outside, 100, "what is cut off at the side is counted")

    def test_blocks_above_the_top_are_named_with_the_height_that_holds_them(self):
        m = Map(10, 20, 10)
        m.box(-3, 0, -3, 3, 40, 3, "stone")
        self.assertIn("new_map(height=43)", " ".join(m.problems()))

    def test_holes_into_the_void(self):
        m = Map(60, 20, 60)
        m.disc(0, 0, 0, 28, "stone", height=8)
        self.assertEqual(m.problems(), [])
        m.box(-3, 0, -3, 3, 8, 3, "air")
        self.assertEqual([t.partition(" columns")[0] for t in m.problems()], ["open to the void: 49"])
        m = Map(80, 20, 60)                                          # two islands and two bridges: the gap between them is meant
        for x in (-25, 25):
            m.box(x - 12, 0, -20, x + 12, 9, 20, "stone")
        for z in (-15, 15):
            m.box(-13, 9, z - 1, 13, 9, z + 1, "spruce_planks")
        self.assertEqual(m.problems(), [])

    def test_two_figures_with_one_name(self):
        m = Map(20, 10, 20)
        m.box(-10, 0, -10, 9, 0, 9, "stone")
        for x in (-4, 4):
            m.entities.append((x + .5, 1, .5, 0, "mannequin", {"CustomName": {"text": "Edmund"}}))
        self.assertEqual(m.problems(), ["2 figures are called Edmund: give each its own name"])

    def test_same_seed_same_map(self):
        def make():
            m = Map(32, 32, 32, seed=5)
            m.box(-16, 0, -16, 15, 4, 15, "grass_block")
            m.tree(0, 5, 0, "cherry")
            m.scatter([("short_grass", 1)], .3)
            return m.a
        self.assertTrue(np.array_equal(make(), make()))

    def test_exports_can_be_read_back(self):
        m = Map(20, 20, 20)
        m.box(-3, 2, -3, 3, 5, 3, "stone_bricks")
        m.set(0, 6, 0, "gold_block")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            m.save_schem(tmp / "a.schem", anchor=(0, 6, 0))
            raw = gzip.decompress((tmp / "a.schem").read_bytes())
            self.assertTrue(raw.startswith(b"\x0a\x00\x00\x0a\x00\x09Schematic"))
            self.assertIn(b"minecraft:gold_block", raw)
            m.save_regions(tmp / "region", 0, 60, 0)
            self.assertEqual({p.name for p in (tmp / "region").iterdir()}, {"r.0.0.mca", "r.-1.0.mca", "r.0.-1.mca", "r.-1.-1.mca"})
            blob = (tmp / "region" / "r.0.0.mca").read_bytes()
            entry = struct.unpack(">I", blob[:4])[0]
            at = (entry >> 8) * 4096
            size, kind = struct.unpack(">IB", blob[at:at + 5])
            chunk = zlib.decompress(blob[at + 5:at + 4 + size])
            self.assertEqual(kind, 2)
            self.assertIn(b"minecraft:gold_block", chunk)
            m.save_preview(tmp / "a.bin")
            data = gzip.decompress((tmp / "a.bin").read_bytes())
            self.assertEqual(data[:4], b"MCKM")
            head = json.loads(data[8:8 + struct.unpack("<I", data[4:8])[0]])
            quads = sum(layer["quads"] for layer in head["layers"])
            self.assertEqual(len(data), 8 + struct.unpack("<I", data[4:8])[0] + quads * 28)


if __name__ == "__main__":
    unittest.main()
