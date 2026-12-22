from __future__ import annotations

import copy
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import cutscene_kit as ck  # noqa: E402
import cutscene_preview as cp  # noqa: E402
from model_kit import Clip, Kit, flat, tone  # noqa: E402


def scene(**more):
    return {"namespace": "film", "scenes": {"one": {"shots": [{"seconds": 2, "from": [0, 70, 0], "to": [10, 70, 0], "look": [5, 65, 20]},
                                                              {"seconds": 2, "from": [0, 66, 30], "look": [0, 65, 0]}], **more}}}


def first(**more):
    return ck.read(scene(**more)).scenes[0]


def lines(packs, name):
    return packs.data[f"data/{packs.spec.ns}/function/{name}.mcfunction"].splitlines()


class CameraTests(unittest.TestCase):
    def test_flight_starts_and_ends_on_its_points_and_never_jerks(self):
        s = first().shots[0]
        np.testing.assert_allclose(s.pos[0], [0, 70, 0], atol=1e-6)
        np.testing.assert_allclose(s.pos[-1], [10, 70, 0], atol=1e-6)
        speed = np.linalg.norm(np.diff(s.pos, axis=0), axis=1) * ck.RATE
        self.assertLess(np.abs(np.diff(speed)).max(), speed.max() * .2)

    def test_looks_at_the_target(self):
        s = first().shots[1]
        self.assertAlmostEqual(abs(s.rot[0, 0]), 180, places=3)   # from z 30 to z 0 is north
        self.assertGreater(s.rot[0, 1], 0)                        # and a little down

    def test_yaw_does_not_wind_back_at_the_date_line(self):
        x = ck.read({"scenes": {"one": {"shots": [{"seconds": 8, "move": "orbit", "target": [0, 64, 0], "size": 10, "turn": 720}]}}}).scenes[0]
        self.assertLess(np.abs(np.diff(x.rot[:, 0])).max(), 9)
        self.assertGreater(abs(x.rot[-1, 0] - x.rot[0, 0]), 700)

    def test_path_with_times_passes_each_point_in_time(self):
        x = ck.read({"scenes": {"one": {"shots": [{"seconds": 6, "look": [0, 60, 50], "path": [[0, 64, 0], {"pos": [10, 64, 0], "at": 1}, [30, 64, 0]]}]}}}).scenes[0]
        self.assertAlmostEqual(x.pos[20][0], 10, delta=.3)

    def test_every_move_keeps_its_target_in_front(self):
        for kind in ck.MOVES[:4]:
            s = ck.read({"scenes": {"one": {"shots": [{"move": kind, "target": [100, 70, -40], "size": 16, "side": "north-east"}]}}}).scenes[0].shots[0]
            front = [ck.facing(*r) @ (np.array([100, 70, -40]) - p) for p, r in zip(s.pos[:len(s.pos) // 2], s.rot)]
            self.assertGreater(min(front), 0, kind)

    def test_zoom_moves_towards_the_target(self):
        x = ck.read({"scenes": {"one": {"shots": [{"seconds": 2, "from": [0, 64, 20], "look": [0, 64, 0], "zoom": 2}]}}}).scenes[0]
        self.assertAlmostEqual(x.pos[-1][2], 10, places=3)

    def test_moves_command_writes_a_scene_that_works(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "scene.json"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(ck.main(["moves", str(out), "--target", "0", "70", "0", "--size", "20", "--moves", ",".join(ck.MOVES)]), 0)
            self.assertEqual(len(ck.read(out).scenes[0].shots), 5)


class MistakeTests(unittest.TestCase):
    def fails(self, words, **more):
        with self.assertRaises(ck.Problem) as e: ck.build(scene(**more))
        self.assertIn(words, str(e.exception))

    def test_mistakes_are_named_in_plain_words(self):
        self.fails('Did you mean "captions"', caption=[])
        self.fails("shot 1", shots=[{"seconds": 3}])
        self.fails("there is no shot 9", titles=[{"at": "9+1", "text": "x"}])
        self.fails("after the end of the scene", titles=[{"at": 99, "text": "x"}])
        self.fails("the place of the feet", actors={"a": {}})
        self.fails("is no actor", shots=[{"seconds": 3, "from": [0, 0, 0], "look": "nobody"}])
        self.fails("first_join", start="join")
        self.fails("flies through the point", shots=[{"seconds": 3, "from": [0, 0, 0], "to": [0, 0, 9], "look": [0, 0, 5]}])

    def test_broken_json_names_the_line(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "x.json").write_text('{\n "scenes": {\n')
            err = io.StringIO()
            with redirect_stderr(err): self.assertEqual(ck.main(["check", str(Path(d) / "x.json")]), 1)
            self.assertIn("line", err.getvalue())

    def test_bad_direction_is_noticed(self):
        notes = " ".join(first(shots=[{"seconds": 1, "from": [0, 64, 0], "to": [60, 64, 0], "look": [0, 64, 90]}], captions=[{"text": "x " * 80, "for": 1}]).notes)
        for words in ("too short", "blocks a second", "nobody can read"): self.assertIn(words, notes)


class PackTests(unittest.TestCase):
    def test_every_called_function_exists(self):
        packs = ck.build(scene(start=["first_join", "trigger", {"near": [0, 64, 0]}], doubles=True, finish="say end", captions=[{"at": 1, "text": "Xin chào", "who": "Mira"}],
                               actors={"mira": {"at": [0, 64, 5], "do": [{"walk": [[4, 64, 5]]}, {"face": "camera"}, {"pose": "crouching"}, {"hold": "minecraft:lantern"}]}},
                               sounds=[{"sound": "minecraft:block.bell.use"}], leave_at=[0, 64, 0, 90, 0]))
        have = {n.split("/function/")[1][:-11] for n in packs.data if n.endswith(".mcfunction")}
        called = {m for body in packs.data.values() if isinstance(body, str) for m in re.findall(r"function film:([a-z0-9_/]+)", body)}
        self.assertEqual(called - have, set())
        self.assertIn("one/first", have)
        json.dumps({k: v for k, v in packs.data.items() if not isinstance(v, str)})

    def test_camera_gets_one_exact_place_each_tick_and_a_hard_cut(self):
        packs = ck.build(scene())
        ticks = [l for k in range(4) for l in lines(packs, f"one/second/{k}")]
        moves = [l for l in ticks if "run tp @e[type=minecraft:item_display,tag=film.cam" in l]
        self.assertEqual(len(moves), 39 + 1)                        # the second shot stands still
        durations = [re.search(r"matches (\d+) .*teleport_duration set value (\d)", l).groups() for l in ticks if "teleport_duration" in l]
        self.assertEqual(durations, [("39", "0"), ("41", "3")])

    def test_a_far_cut_waits_in_the_dark(self):
        x = first(shots=[{"seconds": 2, "from": [0, 70, 0], "look": [5, 65, 20]}, {"seconds": 2, "from": [500, 70, 0], "look": [505, 65, 20]}])
        self.assertTrue(x.shots[1].far)
        self.assertEqual(x.level[39], ck.FADES)

    def test_place_and_mode_come_back(self):
        packs = ck.build(scene())
        text = "\n".join(lines(packs, "save"))
        for word in ("playerGameType", "abilities.flying", "Dimension", "Rotation[1]"): self.assertIn(word, text)
        self.assertIn("~$(x) ~$(y) ~$(z)", "\n".join(lines(packs, "home/go")))
        self.assertIn("gamemode survival @s", "\n".join(lines(packs, "home/mode")))
        self.assertIn("function film:stop_all", lines(packs, "load"))

    def test_actors_make_a_second_viewer_wait(self):
        self.assertNotIn("one/wait", "\n".join(lines(ck.build(scene()), "one/start")))
        self.assertIn("one/wait", "\n".join(lines(ck.build(scene(actors={"a": {"at": [0, 64, 5]}})), "one/start")))

    def test_black_covers_every_window_and_moves_no_text(self):
        s = ck.Screen("film")
        for p in s.providers[:-1]: self.assertLessEqual(p["ascent"], p["height"])
        back, letter, on = s.words["film.dark.10"]
        width = int(.5 + 8 * 2200 / 4) + 1
        self.assertGreaterEqual(width, 3840)
        self.assertEqual(s.advances[back] + width + s.advances[on], 0)

    def test_no_resource_pack_when_nothing_needs_one(self):
        self.assertEqual(ck.build(scene(bars=False, fade=0)).resources, {})
        self.assertIn("assets/film/font/screen.json", ck.build(scene()).resources)

    def test_two_languages(self):
        packs = ck.build(scene(titles=[{"at": 0, "text": {"en": "Harbour", "vi": "Bến Cảng"}}]))
        self.assertIn("Bến Cảng", packs.resources["assets/film/lang/vi_vn.json"].values())

    def test_long_captions_are_split_between_words(self):
        x = first(shots=[{"seconds": 20, "from": [0, 64, 0], "look": [0, 64, 9]}], captions=[{"text": "một hai ba bốn năm sáu bảy tám chín mười " * 3}])
        self.assertEqual(len(x.captions), 3)
        self.assertEqual(" ".join(c[2] for c in x.captions), ("một hai ba bốn năm sáu bảy tám chín mười " * 3).strip())
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(x.captions, x.captions[1:])))

    def test_items_with_components(self):
        self.assertEqual(ck.item('minecraft:stick[custom_name="a,b",enchantments={sharpness:1}]'),
                         '{id:"minecraft:stick",count:1,components:{"minecraft:custom_name":"a,b","minecraft:enchantments":{sharpness:1}}}')

    def test_input_is_not_changed_and_output_is_the_same_twice(self):
        spec = scene(captions=[{"text": "a"}])
        before = copy.deepcopy(spec)
        a, b = ck.build(spec), ck.build(spec)
        self.assertEqual(spec, before)
        self.assertEqual(ck.zipped(a.data), ck.zipped(b.data))


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        m = Kit("beast", density=1)
        m.bone("root", (0, 0, 0))
        m.bone("head", (0, 20, 0), "root")
        m.cube("root", "body", (-6, 0, -6), (6, 20, 6), flat(tone("b8433a")))
        m.cube("head", "skull", (-4, 20, -4), (4, 28, 4), flat(tone("4a78d8")))
        for name, loop in (("idle", True), ("spawn", False)):
            c = Clip(m, name, 1.0, loop)
            c.rot("head", (0, (0, 0, 0)), (.5, (20, 0, 0)), (1, (0, 0, 0)))
            c.done()
        cls.model = Path(cls.tmp.name) / "beast.bbmodel"
        m.save(cls.model)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def spec(self): return scene(actors={"beast": {"model": str(self.model), "at": [0, 64, 5], "do": [{"at": 0, "clip": "spawn"}]}})

    def test_clip_goes_over_into_idle(self):
        x = ck.read(self.spec()).scenes[0]
        self.assertEqual(x.actors["beast"].clips, [(0, "spawn"), (21, "idle")])
        packs = ck.build(self.spec())
        self.assertEqual(packs.data["data/minecraft/tags/function/tick.json"]["values"], ["film_m:tick", "film:tick"])
        self.assertTrue(any(k.startswith("assets/film_m/models/") for k in packs.resources))

    def test_preview_shows_the_model(self):
        x = ck.read(self.spec()).scenes[0]
        with_it, x.actors = np.array(cp.frame(x, 60, (160, 90))), {}
        self.assertGreater((with_it != np.array(cp.frame(x, 60, (160, 90)))).any(2).sum(), 4)

    def test_blocks_of_a_map_hide_an_actor(self):
        import map_builder as mb
        x = ck.read(self.spec()).scenes[0]
        shots = []
        for wall in (False, True):
            m = mb.Map(40, 80, 80)
            m.a[63, :, :] = m.id("stone")
            if wall: m.a[64:70, 15 - m.z0, :] = m.id("stone")      # between the camera at z 30 and the model at z 5
            view = cp.deep_renderer(m)
            with_it = np.array(cp.frame(x, 60, (160, 90), view))
            actors, x.actors = x.actors, {}
            shots.append((with_it != np.array(cp.frame(x, 60, (160, 90), view))).any(2).sum())
            x.actors = actors
        self.assertGreater(shots[0], 4)
        self.assertEqual(shots[1], 0)

    def test_sheet(self):
        out = Path(self.tmp.name) / "strip.png"
        cp.sheet(ck.read(self.spec()).scenes[0], out, frames=2, size=(160, 90))
        with Image.open(out) as page: self.assertGreater(page.height, 400)


class ShowcaseTests(unittest.TestCase):
    def test_both_examples_are_read_without_a_warning(self):
        for name in ("tour", "boss"):
            path = ROOT / "showcase/cutscene" / f"{name}.json"
            if path.is_file():
                for x in ck.read(path).scenes: self.assertEqual(x.notes, [], name)


if __name__ == "__main__":
    unittest.main()
