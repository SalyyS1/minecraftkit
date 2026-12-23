from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import sky_art  # noqa: E402
import sky_kit as sk  # noqa: E402

V = "minecraft:visual/"
EIGHT = [m for m in sk.MOODS if m != "clear_day"]
# What the 1.21.11 game computed for these moods, read with its own timeline code.
GAME = [('jade_morning', 4119, 'sky', '#52acb0'), ('ember_dusk', 24824, 'sky', '#996d66'), ('jade_morning', 4119, 'horizon', '#d1ecd8'),
        ('ember_dusk', 24824, 'horizon', '#e2a87f'), ('jade_morning', 4119, 'glow', '#00ffeec0'), ('ember_dusk', 24824, 'glow', '#44ffad63'),
        ('jade_morning', 4119, 'clouds', '#d2fafffc'), ('ember_dusk', 24824, 'clouds', '#d9ffb58f'), ('jade_morning', 4119, 'cloud_height', 192.0),
        ('ember_dusk', 24824, 'cloud_height', 192.0), ('jade_morning', 4119, 'haze', 621.904), ('ember_dusk', 24824, 'haze', 437.68),
        ('jade_morning', 4119, 'near', 0.0), ('ember_dusk', 24824, 'near', 0.0), ('jade_morning', 4119, 'light', '#fffbf1'),
        ('ember_dusk', 24824, 'light', '#ffcda6'), ('jade_morning', 4119, 'bright', 0.9791), ('ember_dusk', 24824, 'bright', 0.7618),
        ('jade_morning', 4119, 'stars', 0.0), ('ember_dusk', 24824, 'stars', 0.0)]


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = sk.main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


def played(track, tick, period):
    """A track read the way the game reads it, for numbers and colours."""
    def parts(v):
        return [float(v)] if not isinstance(v, str) else [int(v[i:i + 2], 16) for i in range(1, len(v), 2)]
    return sk.sample([(k["ticks"], parts(k["value"])) for k in track["keyframes"]], tick, period)


class Clock:
    """Runs the generated functions far enough to test the logic: scores, storage, time and the few forms of execute they use."""

    def __init__(self, data, ns):
        self.fn = {re.sub(r".*/function/(.*)\.mcfunction", r"\1", k): v.splitlines() for k, v in data.items() if k.endswith(".mcfunction")}
        self.ns, self.s, self.store, self.time, self.run, self.sent = ns, {}, {}, 1000, True, []

    def tick(self, n=1):
        for _ in range(n):
            self.call("tick")
            self.time += self.run

    def call(self, name, macro=None):
        for line in self.fn[name]:
            if line.startswith("$"):
                line = re.sub(r"\$\((\w+)\)", lambda m: str(macro[m[1]]), line[1:])
            done, value = self.do(line)
            if done:
                return value
        return 0

    def do(self, line):
        """(whether the function ends here, value)"""
        if line.startswith("execute "):
            rest, target = line[8:], None
            while True:
                m = re.match(r"(if|unless) score (\S+) \S+ (?:matches (\S+)|(=|>=) (\S+) \S+) ", rest)
                if m:
                    have = self.s.get(m[2])
                    if m[3]:
                        lo, _, hi = m[3].partition("..") if ".." in m[3] else (m[3], "", m[3])
                        ok = have is not None and (not lo or have >= int(lo)) and (not hi or have <= int(hi))
                    else:
                        other = self.s.get(m[5])
                        ok = have is not None and other is not None and (have == other if m[4] == "=" else have >= other)
                    if ok != (m[1] == "if"):
                        return False, 0
                    rest = rest[m.end():]
                    continue
                if rest.startswith("as @a[scores="):              # one player, whose trigger is the score "@s"
                    if "@s" not in self.s:
                        return False, 0
                    rest = rest.split(" ", 2)[2]
                    continue
                m = re.match(r"in \S+ ", rest)
                if m:
                    rest = rest[m.end():]
                    continue
                m = re.match(r"store result (score (\S+) \S+|storage \S+ (\w+) int 1) ", rest)
                if m:
                    target, rest = ("s", m[2]) if m[2] else ("d", m[3]), rest[m.end():]
                    continue
                assert rest.startswith("run "), rest
                done, value = self.do(rest[4:])
                if target:
                    (self.s if target[0] == "s" else self.store)[target[1]] = value
                return done, value
        if line.startswith("return "):
            return (True, 0) if line == "return fail" else (True, int(line[7:]) if line[7:].isdigit() else self.do(line[11:])[1])
        w = line.split()
        if w[0] == "function":
            return False, self.call(w[1].split(":")[1], self.store if "with" in w else None)
        if w[:2] == ["time", "query"]:
            return False, self.time % 24000 if w[2] == "daytime" else self.time // 24000
        if w[:2] == ["time", "set"]:
            self.time = int(w[2])
        elif w[:2] == ["time", "add"]:
            self.time += int(w[2])
        elif w[:2] == ["gamerule", "advance_time"]:
            self.run = w[2] == "true"
        elif w[:3] == ["scoreboard", "players", "set"]:
            self.s[w[3]] = int(w[5])
        elif w[:3] == ["scoreboard", "players", "add"]:
            self.s[w[3]] += int(w[5])
        elif w[:3] == ["scoreboard", "players", "remove"]:
            self.s[w[3]] -= int(w[5])
        elif w[:3] == ["scoreboard", "players", "reset"]:
            del self.s[w[3]]
        elif w[:3] == ["scoreboard", "players", "get"]:
            return False, self.s[w[3]]
        elif w[:3] == ["scoreboard", "players", "operation"]:
            a, op, b = w[3], w[5], self.s[w[6]]
            self.s[a] = {"=": lambda: b, "+=": lambda: self.s[a] + b, "-=": lambda: self.s[a] - b, "*=": lambda: self.s[a] * b, "/=": lambda: self.s[a] // b, "%=": lambda: self.s[a] % b}[op]()
        elif w[:2] == ["random", "value"]:
            return False, 1
        else:
            self.sent.append(line)
        return False, 0


def clock(config):
    plan, data, _ = sk.build(config)
    c = Clock(data, plan.ns)
    c.call("load")
    return plan, data, c


class MoodTest(unittest.TestCase):
    def test_every_finished_mood_is_complete_and_draws_no_warning(self):
        plan = sk.Plan({"moods": list(sk.MOODS)})
        self.assertGreaterEqual(len(plan.moods), 9)
        self.assertEqual(sk.advice(plan), [])
        for m in plan.moods:
            self.assertEqual(set(sk.CURVES), set(m.curves))
            self.assertTrue(sk.MOODS[m.id]["name"]["vi"])

    def test_moods_differ_at_their_best_hour(self):
        looks = {m: sk.Mood(m, sk.MOODS[m]) for m in EIGHT}
        seen = {m: np.array(x.at("sky", sk.ticks(x.hour)) + x.at("horizon", sk.ticks(x.hour))) for m, x in looks.items()}
        for a in EIGHT:
            for b in EIGHT:
                if a < b:
                    self.assertGreater(np.abs(seen[a] - seen[b]).sum(), 60, f"{a} and {b} look alike")

    def test_values_are_those_of_the_game(self):
        for mood, tick, curve, value in GAME:
            ours = sk.tone(sk.Mood(mood, sk.MOODS[mood]).at(curve, tick), sk.CURVES[curve][1])
            if isinstance(value, str):
                a, b = ([int(v[i:i + 2], 16) for i in range(1, len(v), 2)] for v in (ours, value))
                self.assertLessEqual(max(abs(x - y) for x, y in zip(a, b)), 1, (mood, tick, curve))
            else:
                self.assertAlmostEqual(ours, value, places=3)

    def test_sun_angle_follows_the_curve_of_the_game(self):
        self.assertAlmostEqual(sk.clock_angle(6000), 0, places=3)
        self.assertAlmostEqual(sk.clock_angle(18000), 180, places=3)
        self.assertTrue(77 < sk.clock_angle(12000) < 90 and 270 < sk.clock_angle(0) < 283)

    def test_own_mood_from_four_colour_pairs(self):
        m = sk.read_mood({"name": "rose", "day": ["#e7a6b8", "#ffe9dc"], "night": ["#1c1430", "#3a2748"], "dusk": ["#a04a6c", "#ffb08a", "#ff7a5a"]}, {})
        self.assertEqual(sk.tone(m.at("sky", sk.ticks(12)), "rgb"), "#e7a6b8")
        self.assertEqual(sk.tone(m.at("horizon", sk.ticks(18)), "rgb"), "#ffb08a")
        self.assertGreater(m.at("glow", sk.ticks(18))[3], 200)
        self.assertEqual(m.at("glow", 0)[3], 0)


class TimelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan, cls.data, cls.pack = sk.build({"moods": EIGHT})
        cls.mood, cls.veil, cls.light = (cls.data[f"data/sky/timeline/{n}.json"] for n in ("mood", "veil", "veil_light"))

    def test_only_real_attributes_and_modifiers_in_range(self):
        for line in (self.mood, self.veil, self.light):
            for name, track in line["tracks"].items():
                a = sk.ATTRIBUTES[name]
                self.assertTrue(a["synced"], name)
                self.assertIn(track.get("modifier", "override"), sk.MODIFIERS.get(a["type"], "override"))
                ticks = [k["ticks"] for k in track["keyframes"]]
                self.assertEqual(ticks, sorted(set(ticks)))
                self.assertLess(ticks[-1], line["period_ticks"])
                if a["type"] == "float" and "modifier" not in track:
                    for k in track["keyframes"]:
                        self.assertTrue((a["min"] is None or k["value"] >= a["min"]) and (a["max"] is None or k["value"] <= a["max"]))

    def test_45_attributes(self):
        self.assertEqual(len(sk.ATTRIBUTES), 45)
        self.assertEqual(sk.ATTRIBUTES["minecraft:gameplay/sky_light_level"]["max"], 15)

    def test_every_mood_has_its_days_in_three_versions(self):
        for m in self.plan.moods:
            for version in range(3):
                day = self.plan.day_of(m, version)
                self.assertEqual((day // 2) % 3, version)
                got = played(self.mood["tracks"][V + "sky_color"], day * 24000 + 7000, self.mood["period_ticks"])
                self.assertLess(max(abs(a - b) for a, b in zip(got, m.at("sky", 7000))), 1.01)

    def test_players_can_still_join(self):
        """The client counts every entry of a registry and refuses the login above two megabytes."""
        _, data, _ = sk.build({"moods": list(sk.MOODS)})
        for path, content in data.items():
            if "/timeline/" in path:
                self.assertLess(sk.weight(content), sk.QUOTA / 2, path)
        many = [{"name": f"m{i}", "like": "aurora_winter"} for i in range(99)]
        with self.assertRaisesRegex(sk.SkyError, "could not join"):
            sk.build({"moods": many})

    def test_day_flows_over_midnight(self):
        """The clock is set back one day in the first minutes after midnight of the game's day: both days must look the same there."""
        for name in ("sky_color", "fog_end_distance", "cloud_color"):
            track, period = self.mood["tracks"][V + name], self.mood["period_ticks"]
            for m in self.plan.moods:
                base = self.plan.day_of(m) * 24000
                for t in (0, 150, 900, 3500):
                    a, b = played(track, base + t, period), played(track, base + 24000 + t, period)
                    self.assertLess(max(abs(x - y) for x, y in zip(a, b)), 1.01, (name, m.id, t))

    def test_mist_closes_and_opens_at_any_hour(self):
        half, step = sk.blend_times(self.plan)
        alpha = lambda day, t: self.at_alpha(day * 24000 + t)
        for start in (0, step * 7, 24000 - step):
            self.assertEqual(alpha(0, start), 0)
            self.assertLess(alpha(2, start), .01)
            self.assertAlmostEqual(alpha(2, start + half), 1)
            self.assertAlmostEqual(alpha(4, start + half + sk.REST - 1), 1)
            self.assertLess(alpha(4, start + 2 * half + sk.REST + 1), .01)

    def at_alpha(self, tick):
        keys = [(k["ticks"], (k["value"]["alpha"],)) for k in self.veil["tracks"][V + "fog_end_distance"]["keyframes"]]
        return sk.sample(keys, tick, self.veil["period_ticks"])[0]

    def test_number_of_moods_in_threes_gets_a_filler(self):
        for n in range(1, 10):
            plan = sk.Plan({"moods": list(sk.MOODS)[:n]})
            self.assertEqual(len(plan.slots) % 3 != 0, True)
            self.assertEqual(len({plan.day_of(m, v) for m in plan.moods for v in range(3)}), 3 * n)

    def test_vanilla_list_is_extended_not_replaced(self):
        tag = self.data["data/minecraft/tags/timeline/in_overworld.json"]
        self.assertEqual(tag, {"replace": False, "values": ["sky:mood", "sky:veil", "sky:veil_light"]})
        self.assertFalse([k for k in self.data if "dimension" in k])

    def test_one_mood_needs_one_day(self):
        _, data, _ = sk.build({"moods": ["ember_dusk"]})
        self.assertEqual(data["data/sky/timeline/mood.json"]["period_ticks"], 24000)
        self.assertNotIn("data/sky/timeline/veil.json", data)
        self.assertNotIn("data/sky/function/clock/check.mcfunction", data)


class ClockTest(unittest.TestCase):
    def test_switch_keeps_the_hour_and_ends_in_the_new_mood(self):
        plan, _, c = clock({"moods": EIGHT, "start": "jade_morning"})
        c.tick(5)
        self.assertEqual(c.time // 24000, plan.day_of(plan.by_id["jade_morning"]))
        before = c.time % 24000
        c.call("mood/dead_world")
        seen = set()
        for _ in range(400):
            c.tick()
            seen.add((c.time // 48000) % 3)
        self.assertEqual(seen, {0, 1, 2})
        self.assertEqual(c.time // 24000, plan.day_of(plan.by_id["dead_world"]))
        self.assertLess(c.time % 24000 - before, 1100)
        self.assertEqual(c.s["#blend"], 0)
        self.assertTrue(c.run)

    def test_midnight_and_foreign_time_commands(self):
        plan, _, c = clock({"moods": EIGHT, "start": "monsoon"})
        c.tick(3)
        home = plan.day_of(plan.by_id["monsoon"])
        c.time = home * 24000 + 23990
        c.tick(100)
        self.assertEqual(c.time // 24000, home + 1)          # the spill-over
        c.tick(200)
        self.assertEqual(c.time // 24000, home)
        c.time = 1000                                         # somebody's /time set day
        c.tick(2)
        self.assertEqual((c.time // 24000, c.time % 24000 // 100), (home, 10))

    def test_hold_survives_a_blend(self):
        plan, _, c = clock({"moods": ["jade_morning", "ember_dusk"]})
        c.tick(3)
        c.call("hold")
        still = c.time
        c.tick(20)
        self.assertEqual(c.time, still)
        c.call("mood/ember_dusk")
        c.tick(400)
        self.assertFalse(c.run)
        self.assertEqual(c.time // 24000, plan.day_of(plan.by_id["ember_dusk"]))

    def test_second_wish_during_a_blend(self):
        plan, _, c = clock({"moods": EIGHT})
        c.tick(3)
        c.call("mood/ember_dusk")
        for _ in range(400):
            c.tick()
            if c.s["#blend"] == 3:
                break
        c.call("mood/storm_front")
        c.tick(600)
        self.assertEqual(c.time // 24000, plan.day_of(plan.by_id["storm_front"]))

    def test_glide_reaches_the_hour(self):
        _, _, c = clock({"moods": ["jade_morning", "ember_dusk"]})
        c.tick(3)
        c.call("hour/dusk")
        c.tick(120)
        self.assertLess(abs(c.time % 24000 - sk.ticks(sk.HOURS["dusk"])), 160)
        self.assertEqual(c.s["#goal"], -1)

    def test_a_storm_called_at_night_ends_in_thunder(self):
        """The case it is made for: a boss appears at nine in the evening."""
        for extra in ({}, {"day_minutes": 40}, {"blend_seconds": 30}):
            plan, _, c = clock({"moods": EIGHT, "start": "jade_morning", **extra})
            c.time = plan.day_of(plan.by_id["jade_morning"]) * 24000 + sk.ticks(21)
            c.tick(3)
            c.call("scene/storm_front")
            c.tick(1500 if extra.get("blend_seconds") else 700)
            self.assertEqual((c.s["#blend"], c.s["#goal"]), (0, -1))
            self.assertEqual(c.time // 24000, plan.day_of(plan.by_id["storm_front"]))
            self.assertTrue(7000 <= c.time % 24000 < 9000, c.time % 24000)
            self.assertIn("weather thunder 1000000", c.sent[-1])

    def test_every_scene_reaches_its_hour_and_can_be_held(self):
        plan, _, c = clock({"moods": list(sk.MOODS)})
        c.tick(3)
        for m in plan.moods:
            c.call("scene/" + m.id)
            c.call("hold")                                    # said at once, as a boss plugin does
            c.tick(700)
            self.assertEqual(c.time // 24000, plan.day_of(m))
            late = (c.time % 24000 - sk.ticks(m.hour)) % 24000
            self.assertTrue(late < 1600 or late > 23980, (m.id, late))
            self.assertEqual((m.step("weather", c.time, "clear"), m.id in ("storm_front", "monsoon")), (m.step("weather", sk.ticks(m.hour), "clear"), c.s["#weather"] > 1))
            still = c.time
            c.tick(50)
            self.assertEqual(c.time, still)

    def test_a_scene_that_is_there_already_does_not_run_through_a_day(self):
        plan, _, c = clock({"moods": EIGHT, "start": "storm_front"})
        c.time = plan.day_of(plan.by_id["storm_front"]) * 24000 + 7600
        c.tick(2)
        c.call("scene/storm_front")
        c.tick(30)
        self.assertLess(c.time % 24000, 7700)

    def test_rain_starts_while_the_mist_is_shut(self):
        _, _, c = clock({"moods": EIGHT, "start": "jade_morning"})
        c.time = sk.ticks(21)
        c.tick(3)
        c.call("scene/storm_front")
        seen = []
        for _ in range(400):
            c.tick()
            seen += [c.s["#blend"]] if c.sent and "thunder" in c.sent[-1] else []
        self.assertEqual(seen[0], 2)

    def test_mood_command_during_a_scene_keeps_the_hour(self):
        plan, _, c = clock({"moods": EIGHT})
        c.tick(3)
        c.call("scene/moon_festival")
        c.tick(5)
        c.call("mood/dead_world")
        c.tick(400)
        self.assertEqual(c.time // 24000, plan.day_of(plan.by_id["dead_world"]))
        self.assertLess(c.time % 24000, 3000)

    def test_menu_buttons_reach_their_functions(self):
        plan, data, c = clock({"moods": EIGHT})
        c.tick(3)
        first = data["data/sky/dialog/menu.json"]["actions"]
        storm = next(b for b in first if b["label"] == "Storm Front")
        c.s["@s"] = int(re.fullmatch(r"trigger sky\.pick set (\d+)", storm["action"]["command"])[1])
        c.tick(700)
        self.assertEqual(c.time // 24000, plan.day_of(plan.by_id["storm_front"]))
        self.assertIn("thunder", c.sent[-1])
        self.assertNotIn("@s", c.s)                           # one press for one opening
        self.assertIn("scoreboard players enable @s sky.pick", data["data/sky/function/menu.mcfunction"])
        self.assertEqual(len(data["data/sky/dialog/menu_keep.json"]["actions"]), len(EIGHT))
        _, one, _ = sk.build({"moods": ["ember_dusk"]})
        self.assertNotIn("data/sky/dialog/menu_keep.json", one)
        self.assertIn("data/sky/function/scene/ember_dusk.mcfunction", one)

    def test_day_length(self):
        for minutes in (10, 15, 60):
            _, _, c = clock({"moods": ["jade_morning"], "day_minutes": minutes})
            self.assertFalse(c.run)
            start = c.time
            c.tick(1200)
            self.assertAlmostEqual((c.time - start) / 24000 * minutes, 1, delta=.01)

    def test_weather_follows_the_mood(self):
        _, _, c = clock({"moods": ["storm_front", "jade_morning"]})
        c.time = sk.ticks(13)
        c.tick(3)
        self.assertIn("weather thunder 1000000", c.sent[-1])
        n = len(c.sent)
        c.tick(50)
        self.assertEqual(len(c.sent), n)                      # said once, not every tick
        c.call("mood/jade_morning")
        c.tick(400)
        self.assertIn("weather clear 1000000", c.sent[-1])

    def test_every_called_function_exists(self):
        for config in ({"moods": EIGHT}, {"moods": ["jade_morning"], "day_minutes": 5, "every_day": True}, {"areas": [{"name": "a", "mood": "dead_world", "from": [0, 0, 0], "to": [9, 9, 9]}]}):
            plan, data, _ = sk.build(config)
            names = {re.sub(r"data/(\w+)/function/(.*)\.mcfunction", r"\1:\2", k) for k in data if k.endswith(".mcfunction")}
            for k, text in data.items():
                if k.endswith(".mcfunction"):
                    self.assertLessEqual(set(re.findall(r"function (\w+:[\w/]+)", text)), names, k)


class LanguageTest(unittest.TestCase):
    def test_vietnamese_reaches_every_text_a_player_reads(self):
        _, data, _ = sk.build({"moods": EIGHT, "language": "vi", "areas": [{"name": "a", "mood": "dead_world", "from": [0, 0, 0], "to": [9, 9, 9]}]})
        for page in ("menu", "menu_keep"):
            raw = json.dumps(data[f"data/sky/dialog/{page}.json"], ensure_ascii=False)
            self.assertIn("Bão Kéo Tới", raw)
            for m in EIGHT:
                self.assertNotIn(sk.MOODS[m]["name"]["en"], raw)
                self.assertNotIn(sk.MOODS[m]["about"]["en"], raw)
        said = "".join(v for k, v in data.items() if k.endswith(".mcfunction"))
        self.assertIn("Đang là Bão Kéo Tới rồi.", said)
        self.assertIn("Khu a chưa tải xong", said)
        for en, vi in sk.TEXT.values():
            self.assertNotEqual(en, vi)
            self.assertEqual(en.count("{}"), vi.count("{}"))
        with self.assertRaisesRegex(sk.SkyError, "en or vi"):
            sk.build({"language": "fr"})

    def test_texts_agree_with_the_hours_of_the_weather(self):
        storm = sk.MOODS["storm_front"]
        self.assertEqual(storm["weather"], {"12:30": "thunder", "18": "rain", "20": "clear"})
        self.assertIn("thunder until six, rain until eight", storm["about"]["en"])
        self.assertIn("sấm sét đến sáu giờ, mưa đến tám giờ", storm["about"]["vi"])

    def test_check_names_a_rain_mood_with_a_dry_show_hour(self):
        self.assertEqual(sk.advice(sk.Plan({"moods": ["storm_front"]})), [])
        self.assertIn("Set \"hour\"", " ".join(sk.advice(sk.Plan({"moods": [{"name": "x", "like": "storm_front", "hour": "9"}]}))))


class DryTest(unittest.TestCase):
    def test_without_rain_the_wet_hours_look_as_if_it_had_rained(self):
        wet = sk.Mood("storm_front", sk.MOODS["storm_front"])
        dry = sk.Plan({"moods": ["storm_front"], "weather": False}).moods[0]
        t = sk.ticks(15)
        a, b = sky_art.State(wet, t), sky_art.State(dry, t)
        self.assertEqual(b.weather, "clear")
        self.assertLess(np.abs(a.sky - b.sky).max(), .02)
        self.assertLess(sum(dry.at("sky", t)), sum(wet.at("sky", t)) * .7)
        self.assertEqual(dry.at("sky", sk.ticks(9)), wet.at("sky", sk.ticks(9)))
        area = sk.area_biome(wet, 15)["attributes"][V + "sky_color"]
        self.assertEqual(area, sk.tone(dry.at("sky", t), "rgb"))


class AreaTest(unittest.TestCase):
    def test_area_biome_and_commands(self):
        plan, data, _ = sk.build({"namespace": "lab", "areas": [{"name": "market", "mood": "ember_dusk", "from": [70, 60, -5], "to": [0, 110, 60], "at": "18"}]})
        biome = data["data/lab/worldgen/biome/ember_dusk_1800.json"]
        self.assertEqual(biome["effects"]["grass_color"], sk.MOODS["ember_dusk"]["grass"])
        self.assertTrue(set(biome["attributes"]) <= set(sk.ATTRIBUTES))
        self.assertEqual(plan.moods, [])
        lines = [l for l in data["data/lab/function/area/market/on_paint.mcfunction"].splitlines() if " fillbiome " in l]
        cells = 0
        for l in lines:
            p = [int(v) for v in re.search(r"fillbiome (.*) lab:ember_dusk_1800$", l)[1].split()]
            size = [b - a + 1 for a, b in zip(p, p[3:])]
            self.assertLessEqual(np.prod(size), sk.FILL)
            self.assertFalse(any(v % 4 for v in (*p[:3], *size)))
            cells += np.prod(size)
        self.assertEqual(cells, 72 * 52 * 72)                 # -8..63, 60..111, 0..71 without gaps or overlaps
        self.assertIn("minecraft:plains", data["data/lab/function/area/market/off_paint.mcfunction"])

    def test_a_large_area_loads_its_own_chunks_and_lets_them_go(self):
        """Without this nothing happened in areas wider than the simulation distance."""
        _, data, _ = sk.build({"namespace": "lab", "areas": [{"name": "a", "mood": "ember_dusk", "from": [-88, 40, -80], "to": [-9, 140, 80]}]})
        on, paint, loaded = (data[f"data/lab/function/area/a/{n}.mcfunction"] for n in ("on", "on_paint", "loaded"))
        added = re.findall(r"forceload add (.*)", on)
        self.assertEqual(added, re.findall(r"forceload remove (.*)", paint))
        chunks = set()
        for box in added:
            x, z, x2, z2 = map(int, box.split())
            chunks |= {(cx, cz) for cx in range(x // 16, x2 // 16 + 1) for cz in range(z // 16, z2 // 16 + 1)}
        self.assertEqual({(int(x) // 16, int(z) // 16) for x, z in re.findall(r"unless loaded (-?\d+) \d+ (-?\d+)", loaded)}, chunks)
        self.assertTrue({(-6, -5), (-1, 5)} <= chunks)
        self.assertIn("schedule function lab:area/a/on_paint", on)
        self.assertNotIn("@s", paint)                         # a scheduled function has no player

    def test_no_ice_or_snow_on_somebodys_map(self):
        for m in sk.MOODS:
            self.assertGreaterEqual(sk.area_biome(sk.Mood(m, sk.MOODS[m]), 12)["temperature"], .15)


class PictureTest(unittest.TestCase):
    def test_moons_and_suns(self):
        for image in [sky_art.moon(m) for m in sk.MOON_SLOT] + [sky_art.sun(s) for s in sky_art.SUNS] + [sky_art.phase(i) for i in range(8)]:
            self.assertEqual(image.size, (32, 32))
            a = np.asarray(image)
            self.assertTrue((a[..., 3] == 255).all())
            self.assertLessEqual(len(np.unique(a.reshape(-1, 4), axis=0)), 8)
            self.assertFalse(a[[0, 0, -1, -1], [0, -1, 0, -1], :3].any())   # corners black: no square around the moon

    def test_pack_brings_a_picture_for_every_phase(self):
        _, _, pack = sk.build({"moods": EIGHT})
        moons = [k for k in pack if "/moon/" in k]
        self.assertEqual({Path(k).stem for k in moons}, set(sk.PHASES))
        self.assertEqual(Image.open(io.BytesIO(pack["assets/minecraft/textures/environment/celestial/sun.png"])).size, (32, 32))
        self.assertEqual(len({sk.MOON_SLOT[sk.MOODS[m]["moon"]] for m in EIGHT}), 8)

    def test_the_preview_looks_where_the_mood_happens(self):
        look = lambda m, h: sky_art.facing(sk.Mood(m, sk.MOODS[m]), sk.ticks(h))[1]
        self.assertEqual(look("aurora_winter", 22.25), "west")
        self.assertEqual(look("aurora_winter", 3.5), "east")
        self.assertEqual(look("moon_festival", 20.5), "east")   # the moon
        self.assertEqual((look("ember_dusk", 17.8), look("jade_morning", 6.6)), ("west", "east"))

    def test_the_ordinary_moon_never_pushes_a_drawn_one_out(self):
        festival = sk.png(sky_art.moon("festival"))
        art = "assets/minecraft/textures/environment/celestial/moon/"
        for moods in (["clear_day", "moon_festival"], ["moon_festival", "clear_day"], list(sk.MOODS), ["clear_day", *EIGHT]):
            plan, data, pack = sk.build({"moods": moods})
            self.assertEqual(pack[art + plan.moon_slot["festival"] + ".png"], festival, moods)
            seen = data["data/sky/timeline/mood.json"]["tracks"][V + "moon_phase"]["keyframes"]
            self.assertIn(plan.moon_slot["festival"], [k["value"] for k in seen])
        plan, _, pack = sk.build({"moods": ["clear_day", "moon_festival"]})
        self.assertEqual(pack[art + plan.moon_slot["plain"] + ".png"], sk.png(sky_art.moon("plain")))

    def test_the_storm_is_dark_but_not_murky(self):
        storm = sky_art.State(sk.Mood("storm_front", sk.MOODS["storm_front"]), sk.ticks(13))
        self.assertGreater(storm.end, 200)                    # the first version was solid fog at 96 blocks
        self.assertLess(float(storm.haze(50)), .35)
        self.assertGreater(storm.fog[2], storm.fog[0])        # slate, not olive

    def test_strip_and_view(self):
        ember, storm = (sk.Mood(m, sk.MOODS[m]) for m in ("ember_dusk", "storm_front"))
        s = sky_art.strip(ember, sky_art.sun())
        night, dusk = s[70, 10], s[70, int(17.9 / 24 * 480)]
        self.assertGreater(dusk[0], night[0] + .3)
        clear, thunder = sky_art.State(storm, sk.ticks(9)), sky_art.State(storm, sk.ticks(15))
        self.assertLess(thunder.sky.mean(), clear.sky.mean())
        self.assertGreater(float(thunder.haze(100)), .5)
        self.assertEqual(sky_art.view(ember, sk.ticks(17.8), width=96, height=54).shape, (54, 96, 3))


class CommandLineTest(unittest.TestCase):
    def test_make_writes_two_small_zips_that_repeat(self):
        with tempfile.TemporaryDirectory() as d:
            code, out, _ = run("make", d, "--moods", "all")
            self.assertEqual(code, 0)
            self.assertIn("RESTART", out)
            first = (Path(d) / "sky-datapack.zip").read_bytes()
            self.assertLess(len(first), 160_000)
            run("make", d, "--moods", "all")
            self.assertEqual(first, (Path(d) / "sky-datapack.zip").read_bytes())
            with zipfile.ZipFile(Path(d) / "sky-datapack.zip") as z:
                self.assertEqual(json.loads(z.read("pack.mcmeta"))["pack"]["min_format"], [94, 1])

    def test_attach(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "lobby.json"
            f.write_text(json.dumps({"infiniburn": "#minecraft:infiniburn_overworld", "has_fixed_time": True, "attributes": {"minecraft:gameplay/sky_light_level": 1.0}}))
            self.assertEqual(run("attach", f, "--moods", "monsoon,ember_dusk")[0], 0)
            got = json.loads(f.read_text())
            self.assertFalse(got["has_fixed_time"])
            self.assertEqual(got["timelines"][-3:], ["sky:mood", "sky:veil", "sky:veil_light"])

    def test_mistakes_get_plain_words(self):
        for config, words in (
                ({"moods": ["ember"]}, "There are: jade_morning"), ({"mods": []}, "unknown key mods"),
                ({"moods": [{"name": "x", "like": "ember_dusk", "sky": "17 #ff00"}]}, "is not a colour"), ({"moods": [{"name": "x", "sky": "25 #ffffff", "horizon": "#ffffff"}]}, "time of day"),
                ({"moods": [{"name": "x", "like": "ember_dusk", "particles": {"0": [["lava", .01]]}}]}, "Good ones"), ({"moods": [{"name": "x", "like": "ember_dusk", "fog": "#ffffff"}]}, "Curves are"),
                ({"moods": [{"name": "x"}]}, "give \"like\""), ({"areas": [{"name": "a", "mood": "monsoon", "from": [0, 0, 0], "to": [9, 9]}]}, "two corners"),
                ({"dimension": "Lobby"}, "minecraft:overworld"), ({"day_minutes": 0}, "outside"), ({"moods": ["monsoon"], "start": "ember_dusk"}, "not in \"moods\""),
                ({"sun": "green"}, "There are: gold")):
            with self.assertRaises(sk.SkyError) as e:
                sk.build(config)
            self.assertIn(words, str(e.exception))
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "sky.json"
            f.write_text('{"moods": [}')
            code, _, err = run("check", f)
            self.assertEqual(code, 2)
            self.assertIn("line 1", err)


class VersionTest(unittest.TestCase):
    """The same sky for 26.3 and later: translated by pack_port.py, and the colours of lamps and darkness come along."""
    CONFIG = {"moods": ["moon_festival", "clear_day"], "areas": [{"name": "market", "mood": "storm_front", "at": "13:00", "from": [0, 60, 0], "to": [60, 110, 60], "restore": "minecraft:plains"}]}

    def packs(self, mc):
        plan, data, pack = sk.build(json.loads(json.dumps(self.CONFIG)))
        return data, sk.for_versions(plan, data, pack, mc)

    def test_one_pack_for_all_versions_leaves_1_21_11_alone(self):
        old, (data, _) = self.packs("all")
        plain = lambda v: v if isinstance(v, bytes) else v.encode() if isinstance(v, str) else json.dumps(v, ensure_ascii=False, separators=(",", ":")).encode()
        for path, body in old.items():
            if path != "pack.mcmeta":
                self.assertEqual(json.loads(data[path]) if path.endswith(".json") else data[path], json.loads(plain(body)) if path.endswith(".json") else plain(body), path)
        self.assertNotIn(b"block_light_tint", b"".join(d for p, d in data.items() if not p.startswith("from-")))       # 1.21.11 does not start with a name it does not know
        line = json.loads(data["from-26.1/data/sky/timeline/mood.json"])
        self.assertEqual(line["clock"], "minecraft:overworld")
        self.assertIn(sk.V + "block_light_tint", line["tracks"])

    def test_lamps_and_darkness_follow_the_mood(self):
        _, (data, _) = self.packs("26.3")
        tracks = json.loads(data["data/sky/timeline/mood.json"])["tracks"]
        lamps = {k["value"] for k in tracks[sk.V + "block_light_tint"]["keyframes"]}
        self.assertIn("#ffaa3e", {v.lower() for v in lamps})                          # the lanterns of the festival
        self.assertIn("#ffd88c", {v.lower() for v in lamps})                          # an ordinary day has the lamps of the game
        area = json.loads(data["data/sky/worldgen/biome/storm_front_1300.json"])["attributes"]
        self.assertIn(sk.V + "ambient_light_color", area)
        dark = [sum(int(k["value"][i:i + 2], 16) for i in (1, 3, 5)) for k in tracks[sk.V + "ambient_light_color"]["keyframes"]]
        self.assertLess(max(dark), 3 * 64)                                            # darkness stays dark

    def test_own_curves_and_unknown_versions(self):
        mood = sk.read_mood({"name": "mine", "like": "clear_day", "lamps": "00 #ff4040"}, {})
        self.assertEqual(mood.at("lamps", 0), (255, 64, 64))
        self.assertEqual(mood.at("dark", 0), (10, 10, 10))
        with self.assertRaisesRegex(sk.SkyError, "no Minecraft '1.20'"):
            self.packs("1.20")


if __name__ == "__main__":
    unittest.main()
