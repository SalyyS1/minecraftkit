"""Plans of maps: shapes, rules, text and drawing. What the layouts become as blocks is in test_map_layouts.py."""
from __future__ import annotations

import contextlib
import io
import json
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


class Shapes(unittest.TestCase):
    def test_distances(self) -> None:
        x, z = np.array([0.0, 10.0]), np.array([0.0, 0.0])
        self.assertEqual(p.away(("round", 0, 0, 4, 4), x, z).tolist(), [-4, 6])
        self.assertEqual(p.away(("box", 0, 0, 4, 2), x, z).tolist(), [-2, 6])
        self.assertEqual(p.away(("lane", [(0, 5), (10, 5)], 2), x, z).tolist(), [3, 3])
        far, level = p.along([(0, 0, 0), (10, 0, 5)], np.array([4.0]), np.array([3.0]))
        self.assertEqual((far[0], level[0]), (3, 2))

    def test_arc_climbs_evenly(self) -> None:
        points = p.arc(0, 0, 10, 0, 90, 0, 4)
        self.assertEqual((points[0], points[-1]), ((10, 0, 0), (0, 10, 4)))
        self.assertTrue(all(b[2] >= a[2] for a, b in zip(points, points[1:])))


class Rules(unittest.TestCase):
    def says(self, plan, words) -> None:
        self.assertIn(words, " | ".join(p.check(plan)))

    def test_every_layout_keeps_the_rules_on_both_sides(self) -> None:
        for name in p.LAYOUTS:
            for seed, more in ((0, {"mountain": True}), (1, {"village": True, "market": True})):
                with self.subTest(layout=name, seed=seed, more=more):
                    self.assertEqual(p.check(p.make(name, seed, **more)), [])

    def test_mistakes_are_named_with_their_fix(self) -> None:
        plan = p.make("street")
        plan.zone("gates").level = 6
        self.says(plan, "gates cannot be reached: end a route inside it at level 6")
        plan = p.make("street")
        plan.zone("shop").x = 2
        self.says(plan, "the route street runs through the building shop")
        self.says(plan, "of the landmark can be seen from the arrival, shop stands in between")
        plan = p.make("terraces")
        plan.route("second stairs").points = [(-29, 26, 5), (-29, 14.5, 5), (-25, 14.5, 11)]
        self.says(plan, "climbs 6 blocks on 4")
        plan = p.make("plaza")
        plan.zone("landmark").z = -120
        self.says(plan, "blocks apart: keep 38 to 125")
        plan = p.make("plaza")
        plan.zone("landmark").high = 6
        self.says(plan, "will look small")
        plan = p.make("plaza")
        plan.zone("cottage").x = plan.zone("shop").x = plan.zone("shop").x
        plan.zone("cottage").z = plan.zone("shop").z
        self.says(plan, "shop and cottage overlap")
        plan = p.make("courtyard")
        plan.spots["gate"] = [(0, 7, 13)]
        self.says(plan, "covers the landmark with its beam")
        plan = p.make("islets")
        plan.zones = [q for q in plan.zones if q.role != "arrival"]
        self.says(plan, "exactly one zone with the role arrival")

    def test_every_layout_holds_with_more_houses_and_more_places(self) -> None:
        more = 0
        for name in p.LAYOUTS:
            for seed in (0, 1):
                with self.subTest(layout=name, seed=seed):
                    plain, plan = p.make(name, seed), p.make(name, seed, village=True)
                    more += len(plan.zones) > len(plain.zones)
                    for what, role, rx, rz in (("railway", "free", 27, 6), ("rice", "field", 15, 11)):
                        place = p.add_place(plan, what, role, rx, rz)
                        self.assertTrue(place is None or plan.zone(what).role == role)
                    self.assertEqual(p.check(plan), [])
        self.assertGreater(more, 10, "a village needs more houses in most layouts")

    def test_names_say_the_side_that_the_picture_shows(self) -> None:
        for name in p.LAYOUTS:
            for seed in (4, 5):
                for q in p.make(name, seed).zones:
                    side = {"west": -1, "east": 1}.get(q.name.split()[0], 0)
                    self.assertGreaterEqual(side * q.x, 0, f"{name} {seed}: {q.name} at x {q.x}")

    def test_figures_arenas_and_tall_landmarks_are_checked(self) -> None:
        plan = p.make("plaza")
        plan.spots["npc"] += [(9, 8, "west")]
        self.says(plan, 'becomes a twin of the first: write (9, 8, "west", "Name", "what they do")')
        plan.spots["npc"][1] = (9, 8, "west", "Bran", "Gym")
        self.assertEqual(p.check(plan), [])
        plan.spots["npc"][0] = (5, 9, "south", "Bran")
        self.says(plan, "two npcs are called Bran")
        plan = p.make("plaza")
        plan.zone("pond garden").role = "arena"
        self.says(plan, "a fight needs 24")
        plan = p.make("terraces")
        plan.zone("landmark").high = 80
        self.says(plan, "its top is cut off in the first view")

    def test_missing_names_are_explained(self) -> None:
        plan = p.make("harbour")
        for ask in (lambda: plan.at("market hall"), lambda: plan.route("canal")):
            with self.assertRaisesRegex(ValueError, "it has: (arrival|pier)"):
                ask()

    def test_pictures_are_not_taken_from_inside_a_house(self) -> None:
        for name in p.LAYOUTS:
            for seed in (0, 1):
                plan = p.make(name, seed)
                for view in p.views(plan)[1:]:
                    x, z = float(view.split(":")[1]), float(view.split(":")[3])
                    self.assertGreater(min(float(p.away(q.form, x, z)) for q in plan.of(*p.BUILDINGS)), 0, name)

    def test_the_text_of_a_plan_gives_the_same_plan(self) -> None:
        for name in p.LAYOUTS:
            with self.subTest(layout=name):
                plan, place = p.make(name, 5), {"Plan": p.Plan, "Zone": p.Zone, "Route": p.Route}
                exec(plan.text(), place)                                      # noqa: S102  our own text
                self.assertEqual(place["PLAN"], plan)

    def test_layouts_differ_from_above_and_across_seeds(self) -> None:
        def ground(name, seed=0):
            plan = p.make(name, seed)
            m = mb.Map(180, 4, 200, seed=plan.seed)
            site = p.shape(m, plan)
            return np.where(site.edge > 0, np.where(site.water, -8, site.top - plan.G) + 12, 0).ravel()
        seen = {name: ground(name) for name in p.LAYOUTS}
        names = list(seen)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                self.assertLess(np.corrcoef(seen[a], seen[b])[0, 1], .8, f"{a} and {b} look alike")
        for name in names:
            self.assertLess(np.corrcoef(seen[name], ground(name, 1))[0, 1], .97, f"{name} is the same for every project")

    def test_measured_numbers_are_there_and_name_nobody(self) -> None:
        text = p.PRIORS.read_text(encoding="utf-8")
        data = json.loads(text)
        self.assertEqual(set(data), {"about", "measured", "borders"})
        for name, row in data["measured"].items():
            self.assertLessEqual(row["low"], row["median"], name)
            self.assertLessEqual(row["median"], row["high"], name)
        self.assertNotRegex(text, r"\.(zip|rar|schem|schematic)|https?:")
        self.assertLess(len(text), 9000)


class Ground(unittest.TestCase):
    """No column inside a plan may be open to the void, with its water or without."""

    def site(self, plan):
        wide, deep = plan.reach()
        return p.shape(mb.Map(2 * wide, 4, 2 * deep, seed=plan.seed), plan)

    def test_no_holes_with_water_and_without(self) -> None:
        for name in p.LAYOUTS:
            for seed in (0, 3, 7):
                for dry in (False, True):
                    plan = p.make(name, seed)
                    if dry and not plan.water:
                        continue
                    plan.water = [] if dry else plan.water
                    with self.subTest(layout=name, seed=seed, dry=dry):
                        self.assertEqual(int(mb.enclosed(self.site(plan).edge <= 0).sum()), 0)

    def test_the_gaps_between_islands_stay(self) -> None:
        plan = p.make("islets")
        self.assertLess(float((self.site(plan).edge > 0).mean()), .6)

    def test_lamps_stand_on_the_ground_and_not_in_an_arena(self) -> None:
        plan = p.make("street", 2)
        ring = p.add_place(plan, "ring", "arena", 14, 14, "round")
        m = plan.new_map()
        site = p.shape(m, plan)
        z, x = np.nonzero(site.edge > 0)
        m.paint(site.top[z, x], z + m.z0, x + m.x0, "stone")
        places = p.lamps(m, plan, site)
        self.assertGreater(len(places), 20)
        self.assertGreaterEqual(min(float(p.away(ring.form, np.float64(x), np.float64(z))) for x, z, _ in places), -1.6)
        x, z, _ = places[0]
        m.rooms[p.plan_feet(site, m, x, z), z - m.z0, x - m.x0] = True
        self.assertNotIn((x, z), [v[:2] for v in p.lamps(m, plan, site)], "a lamp inside a house")


class Picture(unittest.TestCase):
    def test_the_command_reads_the_plan_of_a_project(self) -> None:
        import subprocess
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "spawn.py"
            script.write_text("from map_plan import Plan, Route, Zone\n" + p.make("plaza").text() + "\n", encoding="utf-8")
            run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/map_plan.py"), "check", str(script)], capture_output=True, text=True)
            self.assertEqual((run.returncode, run.stdout.strip()), (0, "The plan keeps all rules."), run.stderr)

    def test_drawing_and_command_line(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "plan.png"
            with contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(p.main(["draw", "ring", str(out), "--seed", "1"]), 0)
                self.assertEqual(p.main(["list"]), 0)
            self.assertIn("terraces", said.getvalue())
            image = p.draw(p.make("ring"))
            self.assertGreater(image.width, 900)
            self.assertGreater(out.stat().st_size, 20_000)
            script = Path(folder) / "spawn.py"
            bad = p.make("plaza")
            bad.zone("inn").level = 9
            script.write_text("from map_plan import Plan, Route, Zone\n" + bad.text() + "\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(p.main(["check", str(script)]), 1)
            self.assertIn("inn cannot be reached", said.getvalue())


if __name__ == "__main__":
    unittest.main()
