from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import sound_check as sc  # noqa: E402

RATE = sc.RATE


def tone(seconds, loud=0.5, hz=1000):
    return loud * np.sin(2 * np.pi * hz * np.arange(int(seconds * RATE)) / RATE)


class Known(sc.Game):
    """A game whose sounds are made up: {name: (samples, stereo)}."""

    def __init__(s, sounds, **entry):
        super().__init__()
        s.names, s.sounds = set(sounds), sounds
        s.events = {n: {"sounds": [{"name": n, **entry}]} for n in sounds}
        s.seen = _Seen(s)

    def path(s, name):
        return name


class _Seen(dict):
    def __init__(s, game):
        super().__init__()
        s.game = game

    def __contains__(s, key): return True

    def __getitem__(s, key):
        name, pitch = key
        x, stereo = s.game.sounds[name.removeprefix("minecraft/sounds/").removesuffix(".ogg")]
        return sc.analyse((np.interp(np.arange(0, len(x), pitch), np.arange(len(x)), x), stereo))


def kinds(scene, game, **more):
    return [k for k, _ in sc.judge(scene, game, **more)[1]]


class Measuring(unittest.TestCase):
    def test_loudness_length_and_brightness(self):
        loud, quiet, high = (sc.analyse((x, False)) for x in (tone(1), tone(1, .25), tone(1, .5, 4000)))
        self.assertAlmostEqual(loud["loud"] - quiet["loud"], 6.02, delta=.1)
        self.assertAlmostEqual(loud["length"], 1, delta=.01)
        self.assertAlmostEqual(high["bright"], 4000, delta=80)
        deep = sc.analyse((tone(1, .5, 40), False))
        self.assertLess(deep["loud"], loud["loud"] - 4)

    def test_silence_at_the_start_and_end_is_not_the_sound(self):
        h = sc.analyse((np.concatenate([np.zeros(RATE // 2), tone(.3), np.zeros(RATE)]), False))
        self.assertAlmostEqual(h["peak"], .5, delta=.03)
        self.assertAlmostEqual(h["end"], .8, delta=.05)

    def test_what_the_volume_does(self):
        game = Known({"a.b": (tone(1), False), "a.two": (tone(1), True)})
        hear = lambda name="a.b", volume=1.0, away=0.0, pitch=1.0: game.measure(sc.Cue(name, 0, volume, pitch, away))
        self.assertAlmostEqual(hear(volume=.5)["loud"], hear()["loud"] - 6.02, delta=.05)
        self.assertAlmostEqual(hear(volume=3)["loud"], hear()["loud"], delta=.01)
        self.assertEqual((hear()["reach"], hear(volume=3)["reach"]), (16, 48))
        self.assertAlmostEqual(hear(away=8)["loud"], hear()["loud"] - 6.02, delta=.05)
        self.assertAlmostEqual(hear("a.two", away=8)["loud"], hear("a.two")["loud"], delta=.01)
        self.assertAlmostEqual(hear(pitch=.5)["length"], 2, delta=.02)

    def test_a_far_sound_reaches_only_who_the_server_tells(self):
        game = Known({"a.bell": (tone(1), False)}, attenuation_distance=192)
        self.assertEqual(game.measure(sc.Cue("a.bell"))["reach"], 16)


class Judging(unittest.TestCase):
    game = Known({"hit.one": (tone(.4), False), "hit.soft": (tone(.4, .05), False), "slow.one": (np.concatenate([tone(.8, .02), tone(.4)]), False), "long.one": (tone(4), False)})

    def scene(self, *cues, length=5.0, marks=()):
        return sc.Scene("s", [sc.Cue(*c) for c in cues], length, [sc.mark(*m) for m in marks])

    def test_a_good_scene_has_no_findings(self):
        self.assertEqual(kinds(self.scene(("hit.one", 1.0), ("hit.one", 2.0), marks=[(1.0, "x"), (2.0, "y")]), self.game), [])

    def test_wrong_name(self):
        found = sc.judge(self.scene(("minecraft:hit.oen", 1.0)), self.game)[1]
        self.assertEqual(found[0][0], "name")
        self.assertIn("hit.one", found[0][1])

    def test_timing(self):
        self.assertEqual(kinds(self.scene(("long.one", 3.0)), self.game), ["long"])
        self.assertEqual(kinds(self.scene(("slow.one", 1.0), marks=[(1.0, "x")]), self.game), ["late"])
        self.assertEqual(kinds(self.scene(("slow.one", .2), marks=[(1.0, "x")]), self.game), [])
        found = sc.judge(self.scene(("hit.one", .5), marks=[(2.0, "x")]), self.game)[1]
        self.assertEqual(found[0][0], "silent")
        self.assertIn("ended 1.1 s before", found[0][1])

    def test_neighbours_and_the_hit(self):
        self.assertEqual(kinds(self.scene(("hit.one", 1.0), ("hit.soft", 2.0), ("hit.one", 3.0)), self.game), ["level"] * 3)
        near = self.scene(("hit.one", 1.0, .4), ("hit.one", 2.0), marks=[(2.0, "x")])
        self.assertEqual(kinds(near, self.game), ["level"])                       # 8 dB: fine for the hit, not for the quiet one
        self.assertIn("quieter", sc.judge(near, self.game)[1][0][1])
        self.assertEqual(kinds(near, self.game, limit=9), [])

    def test_stacked_and_wide(self):
        self.assertEqual(kinds(self.scene(("hit.one", 1.0), ("hit.one", 1.05)), self.game), ["stacked"])
        self.assertEqual(kinds(sc.Scene("s", [sc.Cue("long.one", every=3)]), self.game), ["stacked"])
        self.assertEqual(kinds(self.scene(("hit.one", 1.0, 4.0)), self.game), ["wide"])
        self.assertEqual(kinds(sc.Scene("s", [sc.Cue("hit.one", 1, 4.0, alone=True)]), self.game), [])


class Reading(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.at = Path(t.name)

    def write(self, name, text):
        (self.at / name).write_text(text if isinstance(text, str) else json.dumps(text), encoding="utf-8")
        return sc.read(self.at / name)

    def test_commands_in_a_nested_zip(self):
        inner, outer = io.BytesIO(), self.at / "pack.zip"
        with zipfile.ZipFile(inner, "w") as z: z.writestr("data/a/function/x.mcfunction", "execute as @a at @s run playsound minecraft:block.bell.use player @a[distance=..5] ~ ~1 ~ 0.7 1.4\nplaysound ui.button.click\n")
        with zipfile.ZipFile(outer, "w") as z: z.writestr("in.zip", inner.getvalue())
        scenes, problems = sc.read(outer)
        self.assertEqual([(c.id, c.volume, c.pitch) for c in scenes[0].cues], [("block.bell.use", .7, 1.4), ("ui.button.click", 1, 1)])
        self.assertEqual(problems, [])

    def test_weapon_settings_in_ticks_and_python_settings(self):
        scenes, _ = self.write("w.json", {"weapons": [{"id": "gun", "sounds": {"fire": [[0, "item.a.b", 1, .5], [10, "item.c.d", .4]]}}]})
        self.assertEqual([(c.at, c.id, c.volume, c.pitch) for c in scenes[0].cues], [(0, "item.a.b", 1, .5), (.5, "item.c.d", .4, 1)])
        scenes, _ = self.write("k.py", 'OPEN = [(0.5, "block.chest.open", .6, 1.2), *((t, "block.note_block.hat", 1, 1) for t in (1, 2))]\ndef f(x):\n    return {"at": x, "s": {"sound": "minecraft:block.bell.use", "every": 9, "volume": .2}}\nraise SystemExit("never run")\n')
        self.assertEqual([(c.at, c.id, c.every) for s in scenes for c in s.cues], [(.5, "block.chest.open", 0), (None, "block.bell.use", 9)])

    def test_sky_and_boss(self):
        scenes, _ = self.write("sky.json", {"moods": {"a": {"music": "music.game", "sound": {"18": "ambient.cave", "05": ""}}}})
        self.assertEqual([(c.id, c.loop) for c in scenes[0].cues], [("music.game", True), ("ambient.cave", True)])
        scenes, _ = self.write("boss.json", {"id": "b", "skills": [{"id": "s", "length": 3, "hits": [{"at": 1.2, "shape": "cone", "sound": "minecraft:a.b"}]}]})
        self.assertEqual((scenes[0].name, scenes[0].length, scenes[0].cues[0].at, scenes[0].marks[0][:2]), ("b s", 3, 1.2, (1.2, "cone")))

    def test_broken_json_is_an_error(self):
        self.assertEqual(len(self.write("x.json", '{"sound": ')[1]), 1)

    def test_the_showcases_are_read(self):
        kill, _ = sc.read(ROOT / "showcase/kill-effects/effects.json")
        self.assertEqual([s.name for s in kill], ["shark", "gate", "lotus", "void", "sword", "cat"])
        sword = next(s for s in kill if s.name == "sword")
        self.assertTrue(any(what == "the movement stops" and abs(t - 1.95) < .06 for t, what, _ in sword.marks), sword.marks)
        scenes, problems = sc.read(ROOT / "showcase/cutscene/boss.json")
        self.assertEqual(problems, [])
        self.assertGreater(scenes[0].cues[0].away, 3)


class CommandLine(unittest.TestCase):
    def client(self, at, files):
        objects = {}
        for name, body in files.items():
            sha = hashlib.sha1(body).hexdigest()
            objects[name] = {"hash": sha, "size": len(body)}
            p = at / "assets/objects" / sha[:2] / sha
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(body)
        (at / "assets/indexes").mkdir(parents=True)
        (at / "assets/indexes/29.json").write_text(json.dumps({"objects": objects}))
        return at

    def run_it(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out): code = sc.main([str(a) for a in args])
        return code, out.getvalue()

    def test_names_against_a_client(self):
        with tempfile.TemporaryDirectory() as t:
            at = self.client(Path(t), {"minecraft/sounds.json": json.dumps({"a.b": {"sounds": ["x"]}}).encode()})
            (at / "f.mcfunction").write_text("playsound a.b\nplaysound a.c\nplaysound demo:own.one\n")
            code, text = self.run_it(at / "f.mcfunction", "--client", at)
            self.assertEqual(code, 1)
            self.assertIn("a.c: this sound does not exist", text)
            self.assertNotIn("demo:own.one", text)
            (at / "f.mcfunction").write_text("playsound a.b\n")
            self.assertEqual(self.run_it(at / "f.mcfunction", "--client", at)[0], 0)
            self.run_it("--client", at, "--write-names", at / "names.json")
            self.assertEqual(json.loads((at / "names.json").read_text())["names"], ["a.b"])

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_a_real_ogg(self):
        with tempfile.TemporaryDirectory() as t:
            ogg = Path(t, "x.ogg")
            made = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "sine=1000:duration=1", "-ac", "2", "-c:a", "libvorbis", str(ogg)], capture_output=True)
            if made.returncode: self.skipTest("this ffmpeg cannot write Ogg Vorbis")
            x, stereo = sc.samples(ogg, .5)
            self.assertTrue(stereo)
            self.assertAlmostEqual(len(x) / RATE, 2, delta=.05)
            self.assertAlmostEqual(sc.analyse((x, stereo))["bright"], 500, delta=25)


if __name__ == "__main__":
    unittest.main()
