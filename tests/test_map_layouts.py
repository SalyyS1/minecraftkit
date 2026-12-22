"""Every layout of map_plan as blocks: built in a setting of its own, the way mckit writes it, and walked."""
from __future__ import annotations

import importlib.util
import json
import math
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import numpy as np
    import PIL  # noqa: F401
except ImportError as error:
    raise unittest.SkipTest(f"needs numpy and Pillow: {error}")

import map_builder as mb  # noqa: E402
import map_plan as p  # noqa: E402
import mckit_map_starter as starter  # noqa: E402
import mckit_themes  # noqa: E402


def seen_share(m, start, goal, high) -> float:
    """Share of straight lines from the eyes at start that reach the landmark's volume before anything else."""
    opaque = np.array([i > 0 and (mb.is_full(n := s.partition("[")[0]) and "glass" not in n or n.endswith("_leaves")) for i, s in enumerate(m.palette)])
    eye, hits, count = np.array([start[0] + .5, start[1] + 1.62, start[2] + .5]), 0, 0
    for u in np.linspace(-9, 9, 13):
        for h in np.linspace(high * .3, high * 1.05, 16):
            aim = np.array([goal[0] + u, goal[1] + h, goal[2]])
            way = aim - eye
            for t in np.arange(1, np.linalg.norm(way) + 16, .5):
                x, y, z = (int(math.floor(v)) for v in eye + way / np.linalg.norm(way) * t)
                if m.inside(x, y, z) and opaque[m.a[y, z - m.z0, x - m.x0]]:
                    hits += math.hypot(x - goal[0], z - goal[2]) < 17
                    break
            count += 1
    return hits / count


class Built(unittest.TestCase):
    """Every layout in another setting, as mckit writes it."""

    def build(self, wish: str, layout: str | None, change=lambda preset, text: text, parts=("map",)):
        _, preset, _ = mckit_themes.resolve(wish)
        change(preset, "")
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "map/spawn.py"
            file.parent.mkdir()
            (Path(folder) / "mckit.json").write_text(json.dumps({"parts": parts}), encoding="utf-8")
            file.write_text(change(preset, starter.source(preset, "ns", "Name", layout=layout)), encoding="utf-8")
            spec = importlib.util.spec_from_file_location("spawn_under_test", file)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module.make({"npc": "Guide"}), module.PLAN

    def test_all_layouts(self) -> None:
        settings = {"plaza": "holiday", "street": "vietnam", "terraces": "winter", "stairway": "sakura", "village": "vietnam", "ring": "candy", "harbour": "pirate", "canyon": "jungle", "courtyard": "desert", "islets": "heaven"}
        self.assertEqual(set(settings), set(p.LAYOUTS))
        for layout, wish in settings.items():
            with self.subTest(layout=layout, wish=wish):
                m, plan = self.build(wish, layout)
                self.assertEqual(plan.layout, layout)
                self.assertEqual(p.check(plan), [])
                self.assertEqual(m.problems(), [], "floating plants or lamps, spilling water, blocks that fall")
                start = m.marks["spawn"]
                self.assertEqual([k for k, ok in m.walkable(start, m.marks).items() if not ok], [])
                self.assertTrue({"landmark", "shop", "inn", "portal/Survival", "portal/Arena"} <= set(m.marks))
                q = plan.zone("landmark")
                self.assertGreater(seen_share(m, start, (q.x, plan.G + q.level, q.z), q.high), .2, "the landmark is hidden from the arrival")
                names = {s.partition("[")[0] for s in m.palette}
                self.assertGreater(len(names), 85)
                signs = json.dumps(list(m.data.values()), default=str)
                self.assertNotIn("/trigger", signs, "a project without dialogs has no menu")
                poles = [(x, z) for y, z, x in np.argwhere(m.a == m.id("stone_brick_wall")) if m.name(x + m.x0, y + 1, z + m.z0).endswith("_fence") and y > p.plan_feet(self.site(plan), m, x + m.x0, z + m.z0) + 3] if layout in ("street", "canyon") else []
                self.assertLess(len(poles), 2, "lamps on roofs")

    def site(self, plan):
        self.sites = getattr(self, "sites", {})
        if plan.layout not in self.sites:
            wide, deep = plan.reach()
            self.sites[plan.layout] = p.shape(mb.Map(2 * wide, 4, 2 * deep, seed=plan.seed), plan)
        return self.sites[plan.layout]

    def test_a_lake_taken_out_and_a_taller_tower_leave_a_whole_map(self) -> None:
        def change(preset, text):
            text = re.sub(r"\n    water=.*(?=      # \(shape, level)", "\n    water=[],", text)
            return text.replace("d.tower(6, 6,", "d.tower(6, 11,")
        m, plan = self.build("arcane", "ring", change, parts=("map", "dialog"))
        self.assertEqual((plan.water, m.problems()), ([], []))
        self.assertEqual([k for k, ok in m.walkable(m.marks["spawn"], m.marks).items() if not ok], [])
        self.assertIn("tower/top", m.marks)
        self.assertIn("ns.menu", json.dumps(list(m.data.values()), default=str))

    def test_railway_food_and_volcano(self) -> None:
        def change(preset, text):
            preset["land"].update(landmark="volcano", things=["railway", "food stalls", "rice fields"])
            return text
        m, plan = self.build("western", "canyon", change)
        self.assertTrue({"railway"} <= {q.name for q in plan.zones})
        self.assertEqual(m.problems(), [])
        self.assertEqual([k for k, ok in m.walkable(m.marks["spawn"], m.marks).items() if not ok], [])
        self.assertIn("station", m.marks)

    def test_words_of_a_stair_and_a_village_choose_their_layout(self) -> None:
        for wish, layout in (("bậc thang lên núi", "stairway"), ("sakura terraces", "terraces"), ("làng quê việt nam", "village"), ("viking village", "harbour")):
            preset = mckit_themes.resolve(wish)[1]
            self.assertEqual(starter.choose(preset, "ns/Name"), layout, wish)
        preset = mckit_themes.resolve("village")[1]
        starter.source(preset, "ns", "Name", layout="courtyard")                # no room for more houses there
        self.assertIn("village", preset["unused"])


if __name__ == "__main__":
    unittest.main()
