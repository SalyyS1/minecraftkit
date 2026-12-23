"""The survival land behind the spawn: which wishes get it, where the map goes, and what the functions say."""
import json
import re
import shutil
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import mckit_land as land  # noqa: E402
from map_builder import Map  # noqa: E402
from mckit_project import Project, Stop  # noqa: E402

THEME = {"name": "test", "base": "neutral", "style": "royal", "emblem": "star", "colors": {"frame": "gold", "deep": "burgundy", "accent": "verdigris", "page": "linen", "glow": "gold"}}


def gate(label, kind="open"):
    return {"id": land.slug(label), "label": label, "kind": kind, "target": "", "box": [0, 0, 0, 0, 1, 0], "block": [0, 0, 0, "stone"]}


class LandTest(unittest.TestCase):
    def setUp(self):
        keep = tempfile.TemporaryDirectory()
        self.addCleanup(keep.cleanup)
        self.root = Path(keep.name) / "p"
        folder = self.root / "build" / "map"
        folder.mkdir(parents=True)
        (folder / "spawn.schem").write_bytes(b"map one")
        m = Map(20, 12, 20)
        m.box(-10, 0, -10, 9, 3, 9, "stone")
        m.save_regions(folder / "region", 0, 60, 0, -64, 320)
        self.project = self.of(land=True)
        self.info = {"spawn": [0, 64, 0], "yaw": 90.0, "dy": 60, "time": 13000}

    def of(self, **more):
        return Project(self.root, {"name": "Test", "namespace": "test", "languages": ["vi", "en"], "platform": "paper", "theme": THEME, "parts": ["map"], **more})

    def files(self, data=None, gates=()):
        return land.land_files(self.project, {"map": self.info}, data or {}, gates)

    def text(self, files, name):
        return files[f"data/test/function/{name}.mcfunction"].decode()

    def test_wishes(self):
        self.assertTrue(land.named("sv sinh tồn chủ đề làng chài"))
        self.assertTrue(land.named("", "a pirate SMP"))
        self.assertFalse(land.named("lobby chủ đề làng chài"))

    def test_settings(self):
        self.assertFalse(land.wanted(self.of()))
        self.assertFalse(land.wanted(self.of(land=False)))
        self.assertFalse(land.wanted(self.of(land=True, parts=["pack"])))
        self.assertEqual(land.options(self.of(land={"radius": 500}))["radius"], 500)
        for wrong in ({"radius": 5}, {"radius": "far"}, {"wait": True}, {"size": 3}, "yes"):
            with self.assertRaises(Stop, msg=str(wrong)):
                land.options(self.of(land=wrong))

    def test_gate(self):
        out = land.land_gates(self.project, [gate("Đấu Trường"), gate("Sinh Tồn")])
        self.assertEqual([g["kind"] for g in out], ["open", "land"])
        chosen = [gate("Sinh Tồn", "place"), gate("Arena")]
        self.assertEqual(land.land_gates(self.project, chosen), chosen)          # the user's own target stays
        self.assertEqual(land.land_gates(self.of(), [gate("Survival")])[0]["kind"], "open")
        self.assertTrue(land.is_land("land") and land.is_land("Sinh tồn") and not land.is_land("landmark"))

    def test_nothing_changes_without_land(self):
        data = {"data/test/function/map/go/spawn.mcfunction": b"execute in minecraft:overworld run tp @s 0 64 0\n"}
        self.assertIs(land.land_files(self.of(), {"map": self.info}, data), data)

    def test_map_functions_move_into_the_dimension(self):
        F = lambda name: f"data/test/function/{name}.mcfunction"
        out = self.files({F("map/go/spawn"): b"execute in minecraft:overworld run tp @s 0 64 0\n",
                          F("map/setup"): b"# Once.\nsetworldspawn 0 64 0 180 0\ngamerule advance_time false\ntime set 13000\nforceload add 0 0 9 9\n",
                          F("gate/watch"): b"schedule function test:gate/watch 5t replace\nexecute as @a[tag=test.gate] run function test:gate/leave\n",
                          F("gate/far"): b"execute in minecraft:overworld run tp @s 900 70 900\n",
                          F("own"): b"# land\nexecute in minecraft:overworld run say hi\n",
                          "data/minecraft/tags/function/load.json": b'{"values": ["test:start/load"]}'}, [{**gate("Far", "far"), "id": "far"}])
        self.assertIn("execute in test:spawn run tp @s 0 64 0", self.text(out, "map/go/spawn"))
        self.assertIn("test:land/back", self.text(out, "map/go/spawn").splitlines()[0])              # no way out of a fight through the menu
        setup = self.text(out, "map/setup")
        self.assertIn("execute in test:spawn run setworldspawn", setup)
        self.assertNotRegex(setup, "advance_time|time set")                                          # the land keeps its day
        self.assertIn("execute in test:spawn as @a[tag=test.gate]", self.text(out, "gate/watch"))
        self.assertIn("minecraft:overworld", self.text(out, "gate/far"))
        self.assertIn("minecraft:overworld", self.text(out, "own"))
        self.assertEqual(json.loads(out["data/minecraft/tags/function/load.json"])["values"], ["test:start/load", "test:land/load"])

    def test_functions_are_whole(self):
        out = self.files()
        names = {k.split("/function/")[1].removesuffix(".mcfunction") for k in out if "/function/land/" in k}
        for name in names:
            text = self.text(out, name)
            for line in text.splitlines():
                self.assertFalse("$(" in line and not line.startswith("$"), f"{name}: {line}")
                self.assertFalse(line.startswith("$") and "$(" not in line, f"{name}: {line}")       # the game refuses both
                self.assertFalse(line.startswith("/") or not line.strip(), f"{name}: {line}")
            for called in re.findall(r"function test:(land/\w+)", text):
                self.assertIn(called, names, name)
        for tag in re.findall(r"#test:(land_\w+)", " ".join(self.text(out, n) for n in names)):
            self.assertIn(f"data/test/tags/block/{tag}.json", out)
        known = land.words(self.project)
        for key in re.findall(r'"?translate"?:"(test\.land\.\w+)"', " ".join(self.text(out, n) for n in names)):
            self.assertIn(key, known)
        self.assertTrue(all(v["en"] and v["vi"] for v in known.values()))
        self.assertNotIn("gamerule", " ".join(self.text(out, n) for n in names))                     # on the Mojang server a rule holds for every world

    def test_dimension(self):
        out = self.files()
        kind = json.loads(out["data/test/dimension_type/spawn.json"])
        self.assertTrue(kind["has_fixed_time"] and "timelines" not in kind)
        self.assertEqual(json.loads(out["data/test/worldgen/biome/spawn.json"])["spawners"], {})
        self.assertEqual(kind["attributes"]["minecraft:gameplay/bed_rule"]["can_set_spawn"], "never")
        self.info["time"] = None
        moving = json.loads(self.files()["data/test/dimension_type/spawn.json"])
        self.assertEqual((moving["has_fixed_time"], moving["timelines"]), (False, "#minecraft:in_overworld"))

    def test_hours(self):
        self.assertAlmostEqual(land.sun_turn(6000), 0, 1)
        self.assertAlmostEqual(land.sun_turn(18000), 180, 1)
        light = land.DAY["visual/sky_light_factor"]
        self.assertEqual([land.at_hour(light, h) for h in (6000, 18000, 0)][:2], [1.0, .24])
        self.assertTrue(.24 < land.at_hour(light, 12200) < 1 and .24 < land.at_hour(light, 23900) < 1)
        self.assertEqual(land.at_hour(land.DAY["visual/sky_color"], 6000), "#78a7ff")

    def test_regions_get_the_quiet_biome(self):
        file = next((self.root / "build" / "map" / "region").glob("*.mca"))
        before, after = file.read_bytes(), land.dressed(file.read_bytes(), "test:spawn")
        old, new = dict(land.chunks_of(before)), dict(land.chunks_of(after))
        self.assertEqual(old.keys(), new.keys())
        for i, chunk in new.items():
            self.assertNotIn(b"minecraft:plains", chunk)
            self.assertEqual(chunk.count(b"\x00\x0atest:spawn"), 24)
            self.assertEqual(chunk.replace(b"\x00\x0atest:spawn", b"\x00\x10minecraft:plains"), old[i])      # nothing else changed
        self.assertEqual(land.map_biome(self.project), "plains")
        self.assertEqual(len(after) % 4096, 0)
        self.assertTrue(zlib.decompress(zlib.compress(b"x")) and struct.calcsize(">I") == 4)

    def test_server_folder(self):
        release = self.root / self.project.results / "map" / "test_spawn"
        land.write_world(self.project, release)
        folder = self.root.parent / "server"
        folder.mkdir()
        place = folder / "world_test_spawn" / "dimensions" / "test" / "spawn"
        self.assertIsNone(land.install_world(self.project, folder, "land 1", False, True))
        self.assertTrue(list((place / "region").glob("*.mca")))
        (folder / "world" / "playerdata").mkdir()
        (folder / "world" / "playerdata" / "a.dat").touch()
        (place / "entities").mkdir()
        self.assertIsNone(land.install_world(self.project, folder, "land 1", False, True))
        self.assertTrue((place / "entities").is_dir())
        note = land.install_world(self.project, folder, "land 2", False, True)                      # a new map: the land and its players stay
        self.assertIn("land stays", note)
        self.assertTrue((folder / "world" / "playerdata" / "a.dat").is_file() and (place / "region").is_dir() and not (place / "entities").exists())
        (folder / "world.txt").write_text("an old spawn without land")
        with self.assertRaises(Stop):
            land.install_world(self.project, folder, "land 2", False, True)
        self.assertTrue((folder / "world" / "playerdata" / "a.dat").is_file())

    def test_a_dimension_since_26_1_brings_the_file_that_paper_asks_for(self):
        import gzip
        import map_builder
        file = "dimensions/test/spawn/data/minecraft/world_gen_settings.dat"
        new, old = self.root / "new", self.root / "old"
        project = self.of(land=True)
        project.config["minecraft"] = "1.21.11"
        land.write_world(project, old)
        self.assertFalse(list(self.root.rglob("world_gen_settings.dat")), "older servers do not know it")
        project.config["minecraft"] = "26.3"
        land.write_world(project, new)
        told = map_builder.read_nbt(gzip.decompress((new / file).read_bytes()))
        self.assertEqual((told["DataVersion"], told["data"]["seed"]), (5023, 0))
        self.assertIn("minecraft:overworld", told["data"]["dimensions"])
        folder = self.root / "server"                                       # and the test server gets it with the map
        folder.mkdir()
        shutil.copytree(new, project.root / project.results / "map" / "test_spawn")
        land.install_world(project, folder, "land 1", False, True)
        self.assertTrue((folder / "world" / file).is_file())

    def test_mojang_layout(self):
        world = self.root / "w"
        land.write_world(self.of(land=True, platform="vanilla"), world)
        self.assertTrue(list((world / "dimensions" / "test" / "spawn" / "region").glob("*.mca")))


if __name__ == "__main__":
    unittest.main()
