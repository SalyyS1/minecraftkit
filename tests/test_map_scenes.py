"""Whole scenes: arena, field, railway, street food, volcano, old tree."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import numpy as np
except ImportError as error:
    raise unittest.SkipTest(f"needs numpy: {error}")

import map_details as d  # noqa: E402
import map_scenes as scenes  # noqa: E402
from map_builder import Map  # noqa: E402


def lawn(wide=80, high=50):
    m = Map(wide, high, wide, seed=2)
    m.box(-wide // 2, 0, -wide // 2, wide // 2 - 1, 9, wide // 2 - 1, "dirt")
    m.box(-wide // 2, 10, -wide // 2, wide // 2 - 1, 10, wide // 2 - 1, "grass_block")
    return m


class Scenes(unittest.TestCase):
    def clean(self, m, start=(38, 11, 38)) -> None:
        m.finish()
        self.assertEqual(m.problems(), [])
        self.assertEqual([k for k, ok in m.walkable(start, m.marks).items() if not ok], [])

    def test_arena_is_empty_inside_and_open_at_its_gates(self) -> None:
        for r in (12, 18):
            m = lawn()
            scenes.arena(m, 0, 11, 0, r, gates=[(0, 30), (30, 0)])
            floor = np.hypot(m.gx, m.gz) < r - (6 if r > 15 else 3)
            self.assertFalse(m.a[11:, floor].any(), "something stands on the fighting ground")
            self.clean(m)

    def test_fields_hold_their_water(self) -> None:
        for crop in ("rice", "wheat", "beetroots"):
            for round_ in (False, True):
                m = lawn()
                scenes.field(m, 0, 11, 0, 17, 12, crop, round_=round_, seed=1)
                names = {p.partition("[")[0] for p in m.palette}
                self.assertTrue({"water", "farmland"} <= names, crop)
                self.clean(m)

    def test_railway_station_and_train_in_both_directions(self) -> None:
        for rx, rz, door in ((27, 6, (0, 20)), (27, 6, (0, -20)), (6, 27, (20, 0)), (6, 27, (-20, 0)), (27, 6, (30, 0))):
            with self.subTest(rx=rx, door=door):
                m = lawn()
                scenes.station(m, 0, 11, 0, rx, rz, door)
                self.assertEqual(int((m.a[:, (abs(m.gx) > rx + 1) | (abs(m.gz) > rz + 1)] > 0).sum()), int((lawn().a[:, (abs(m.gx) > rx + 1) | (abs(m.gz) > rz + 1)] > 0).sum()), "it leaves its zone")
                self.clean(m)
        with self.assertRaisesRegex(ValueError, "slanted"):
            scenes.railway(lawn(), [(0, 0), (9, 9)], 11)

    def test_food_volcano_and_tree(self) -> None:
        m = lawn()
        scenes.food_court(m, -20, 11, 10, 11, 9)
        scenes.volcano(m, 18, 11, -18)
        scenes.old_tree(m, -20, 11, -20)
        for i, look in enumerate(("south", "north", "east", "west")):
            scenes.food_stall(m, 6 + i * 9, 25, look, sign="Phở", tables=False, seed=i)
        self.assertGreater(len(m.entities), 12)
        self.clean(m)

    def test_goods_of_a_street_kitchen(self) -> None:
        m = lawn(30)
        d.market_stall(m, 0, 0, goods="street food")
        self.clean(m, (12, 11, 12))


if __name__ == "__main__":
    unittest.main()
