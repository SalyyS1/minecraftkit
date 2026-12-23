"""Plans of maps, the finished server, and what is joined from other packs."""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
from project_case import Case, call, names  # noqa: E402,I001  first: it skips the file where numpy or Pillow is missing

import mckit  # noqa: E402
import mckit_build  # noqa: E402
import mckit_project  # noqa: E402
import mckit_themes  # noqa: E402
import mckit_try  # noqa: E402
import mckit_version  # noqa: E402


class MapPlans(Case):
    """The step before the first block: which layout a project gets, how it is drawn, how it is changed."""

    def test_words_choose_the_layout(self) -> None:
        for text, layout, unused in (("phố đèn lồng", "street", []), ("a street in the desert", "street", []), ("bậc thang hoa anh đào", "terraces", []), ("sakura terraces", "terraces", []), ("ven hồ mùa thu", "ring", []),
                                     ("winter lake", "ring", []), ("canyon của cao bồi", "canyon", []), ("thung lũng khủng long", "canyon", []), ("castle courtyard", "courtyard", []), ("candy islets", "islets", []),
                                     ("thành phố neon", None, []), ("pirate harbour street", "harbour", []), ("jungle temple", None, [])):
            with self.subTest(text=text):
                found = mckit_themes.resolve(text)[1]
                self.assertEqual((found["land"].get("layout"), found["unused"]), (layout, unused))

    def test_same_wish_other_name_other_map_but_always_the_same_for_one_project(self) -> None:
        import map_plan
        import mckit_map_starter as starter
        from mckit_presets import LAYOUTS_OF, LAYOUTS_ON, PRESETS
        self.assertEqual(set(LAYOUTS_OF), set(PRESETS))
        for name, fits in {**LAYOUTS_OF, **LAYOUTS_ON}.items():
            self.assertTrue(set(fits) <= set(map_plan.LAYOUTS), name)
        preset = mckit_themes.resolve("sakura")[1]
        chosen = [starter.choose(preset, f"server {i}") for i in range(30)]
        self.assertEqual(set(chosen), set(LAYOUTS_OF["sakura"]))
        self.assertEqual(max(set(chosen), key=chosen.count), LAYOUTS_OF["sakura"][0])
        self.assertEqual(starter.source(preset, "one", "One"), starter.source(preset, "one", "One"))
        for name in PRESETS:                                            # every setting on its own ground with all its layouts
            preset = mckit_themes.resolve(name)[1]
            for layout in starter.suits(preset):
                with self.subTest(setting=name, layout=layout):
                    self.assertEqual(map_plan.check(starter.plan_of(preset, "x/X", layout)), [])

    def test_plan_is_drawn_changed_and_started_again(self) -> None:
        folder = self.fresh("Planned", "--theme", "school", "--as", "royal terraces", "--parts", "map", "--no-build")
        spawn = folder / "map/spawn.py"
        self.assertIn('PLAN = Plan("terraces"', spawn.read_text(encoding="utf-8"))
        code, out, err = call("plan", "--project", str(folder))
        self.assertEqual(code, 0, out + err)
        self.assertGreater((folder / "look/plan.png").stat().st_size, 20_000)
        text = spawn.read_text(encoding="utf-8")
        broken = re.sub(r'(Zone\("inn", "inn", -?\d+, )24', r"\g<1>-60", text)
        self.assertNotEqual(text, broken)
        spawn.write_text(broken, encoding="utf-8")
        code, out, _ = call("plan", "--project", str(folder))
        self.assertEqual(code, 1)
        self.assertIn("inn cannot be reached", out)
        self.assertEqual(call("plan", "--options", "--project", str(folder))[0], 0)
        self.assertTrue((folder / "look/plans.png").is_file())
        self.assertEqual(call("plan", "--use", "ring", "--project", str(folder))[0], 0)
        self.assertIn('PLAN = Plan("ring"', spawn.read_text(encoding="utf-8"))
        self.assertEqual((folder / "map/spawn-before.py").read_text(encoding="utf-8"), broken)
        self.assertIn("What to do", call("plan", "--use", "maze", "--project", str(folder))[2])

    def test_options_show_the_small_one_and_never_send_back_to_the_layout_that_is_there(self) -> None:
        """A project with the layout harbour was offered nothing but harbour."""
        folder = self.fresh("Options", "--theme", "bến cảng", "--parts", "map", "--no-build")
        for now, others in (("harbour", ("cove", "ring")), ("cove", ("harbour", "ring"))):
            self.assertEqual(call("plan", "--use", now, "--project", str(folder))[0], 0)
            code, out, err = call("plan", "--options", "--project", str(folder))
            self.assertEqual(code, 0, err)
            self.assertRegex(out, rf"  {now} +\d+ x \d+, the map has it now")
            for other in others:
                self.assertRegex(out, rf"  {other} +\d+ x \d+: ")
            self.assertNotIn(f"plan --use {now}", out)
        import mckit_map_starter
        for wish, small in (("jungle temple", "yard"), ("viking", "cove"), ("winter", "yard")):
            self.assertIn(small, mckit_map_starter.offers(mckit_themes.resolve(wish)[1]))

    def test_maps_made_before_plans_still_build(self) -> None:
        folder = self.fresh("Old Map", "--theme", "winter", "--parts", "map", "--no-build")
        (folder / "map/spawn.py").write_text("from map_builder import Map\n\n\ndef make(theme):\n    m = Map(24, 20, 24)\n    m.box(-9, 4, -9, 9, 5, 9, 'stone')\n    m.marks['spawn'] = (0, 6, 5)\n    return m\n", encoding="utf-8")
        code, out, err = call("build", "--project", str(folder))
        self.assertEqual(code, 0, out + err)
        self.assertFalse((folder / "build/map/plan.png").exists())
        code, _, err = call("plan", "--project", str(folder))
        self.assertEqual(code, 2)
        self.assertIn("has no PLAN", err)


SMALL_MAP = '''"""A small square with a shop."""
from map_builder import Map

SKY = "#141A2E"
AFTER_SETUP = ["own:furniture/place"]


def make(theme):
    m = Map(40, 24, 40)
    m.box(-19, 0, -19, 19, 8, 19, "stone")
    m.box(-19, 9, -19, 19, 9, 19, "grass_block")
    m.box(8, 10, 8, 12, 10, 12, "oak_planks")
    m.marks.update(spawn=(0, 10, 0), shop=(10, 11, 10), landmark=(-10, 10, -10), inn=(-10, 10, 10))
    return m
'''


def packed(files: dict) -> bytes:
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w") as z:
        for name, value in files.items():
            z.writestr(name, value if isinstance(value, (bytes, str)) else json.dumps(value))
    return body.getvalue()


def model_pack(shape: int) -> bytes:
    """As BetterModel writes it: the models lie only in an overlay folder."""
    from PIL import Image
    skin = io.BytesIO()
    Image.new("RGBA", (16, 16), "#446688").save(skin, "PNG")
    formats = {"pack_format": 75, "description": "models", "supported_formats": [34, 75], "min_format": 34, "max_format": 75}
    model = {"elements": [{"from": [0, 0, 0], "to": [shape, 8, 8], "faces": {"up": {"texture": "#0"}}}], "textures": {"0": "beast:item/skin"}}
    return packed({"pack.mcmeta": {"pack": formats, "overlays": {"entries": [{"formats": [34, 45], "directory": "old", "min_format": 34, "max_format": 45}, {"formats": [46, 99], "directory": "modern", "min_format": 46, "max_format": 99}]}},
                   "old/assets/beast/items/dragon.json": {"model": {"type": "model", "model": "beast:item/legacy"}},
                   "modern/assets/beast/items/dragon.json": {"model": {"type": "model", "model": "beast:item/dragon"}}, "modern/assets/beast/models/item/dragon.json": model,
                   "assets/beast/textures/item/skin.png": skin.getvalue()})


class FinishedServer(Case):
    """Extra plugins and packs, minimap, wardrobe and night as parts of one project, up to the server that starts by double click."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        code, out, err = call("new", "Vân Long", "--folder", str(cls.base / "p"), "--theme", "xianxia", "--languages", "vi,en", "--no-build")
        cls.root = cls.base / "p"
        (cls.root / "map/spawn.py").write_text(SMALL_MAP, encoding="utf-8")
        config = json.loads((cls.root / "mckit.json").read_text(encoding="utf-8"))
        (cls.root / "mckit.json").write_text(json.dumps({**config, "minimap": True, "wardrobe": True, "land": False}), encoding="utf-8")      # one world only, whatever the wish is heard as
        plugins = cls.root / "extra/plugins"
        for name, body in {"Boss.jar": packed({"plugin.yml": "name: BossStage\nmain: x.Y\n"}), "BossStage/config.yml": b"health: 10\n", "BetterModel/build.zip": model_pack(8)}.items():
            (plugins / name).parent.mkdir(parents=True, exist_ok=True)
            (plugins / name).write_bytes(body)
        own = cls.root / "extra/own/data/own/function/furniture/place.mcfunction"
        own.parent.mkdir(parents=True)
        own.write_text("say placed\n")
        cls.first = call("ship", "--project", str(cls.root))
        cls.project = mckit_project.Project.find(str(cls.root))
        cls.ns = cls.project.ns

    def setUp(self) -> None:
        self.assertEqual(self.first[0], 0, self.first)

    def function(self, name: str) -> str:
        with zipfile.ZipFile(self.root / f"release/{self.ns}-data.zip") as z:
            return z.read(f"data/{self.ns}/function/{name}.mcfunction").decode()

    def test_one_pack_with_overlay_models_minimap_and_wardrobe(self) -> None:
        with zipfile.ZipFile(self.root / f"release/{self.ns}-resources.zip") as z:
            self.assertEqual(json.loads(z.read("assets/beast/items/dragon.json"))["model"]["model"], "beast:item/dragon", "the overlay of this version, not the old one")
            self.assertIn("assets/beast/models/item/dragon.json", z.namelist())
            self.assertFalse([n for n in z.namelist() if n.startswith(("modern/", "old/"))])
            self.assertLessEqual({"minimap", "waypoints", "wardrobe", "text_effects"}, set(json.loads(z.read("assets/mck/core-shader-kit.json"))["features"]))
        self.assertIn("_map:show", self.function("start/first"))
        self.assertIn("0 errors", (self.root / "release/INSTALL.md").read_text(encoding="utf-8"))

    def test_the_test_kit_leaves_room_for_the_wardrobe(self) -> None:
        kit = self.function("start/kit")
        self.assertNotIn(":wear/", kit)
        self.assertEqual(kit.count("give @s minecraft:iron_"), 4)

    def test_sample_markers_go_away(self) -> None:
        self.assertIn('"mck_fx"', self.function("effect/waypoint_shop"))
        self.assertIn(f"schedule function {self.ns}:effect/clear", self.function("effect/waypoint_shop"))

    def test_the_first_language_counts_for_english_clients_and_without_the_pack(self) -> None:
        with zipfile.ZipFile(self.root / f"release/{self.ns}-resources.zip") as z:
            words = json.loads(z.read(f"assets/{self.ns}/lang/en_us.json"))
            vietnamese = json.loads(z.read(f"assets/{self.ns}/lang/vi_vn.json"))
            self.assertEqual({k: v for k, v in words.items() if f"{self.ns}.skin." not in k}, vietnamese)      # skin.*: only tells whether the pack is there
        self.assertEqual(words[f"{self.ns}.start.menu"], "[ Mở menu ]")
        self.assertIn('"fallback":"[ M\\u1edf menu ]"', self.function("start/first"))
        self.assertIn("vật phẩm", json.loads(mckit_try.pack_question(self.project))["text"])

    def test_a_dark_sky_is_night_and_the_first_start_places_everything(self) -> None:
        self.assertIn("time set 18000", self.function("map/setup"))
        self.assertIn("run function own:furniture/place", self.function("map/setup_figures"))
        with zipfile.ZipFile(self.root / f"release/map/{self.ns}_spawn/datapacks/{self.ns}-first-start.zip") as z:
            self.assertIn(f"run function {self.ns}:map/setup", z.read(f"data/{self.ns}/function/map/first_start.mcfunction").decode())
        self.assertNotIn(f"data/{self.ns}/function/map/first_start.mcfunction", names(self.root / f"release/{self.ns}-data.zip"), "a world of their own keeps its arrival point")

    def test_the_plugins_and_the_protection_are_in_the_package(self) -> None:
        inside = names(self.root / f"release/{self.ns}-26.3.zip")
        self.assertLessEqual({f"{self.ns}/plugins/Boss.jar", f"{self.ns}/plugins/BossStage/config.yml"}, inside)
        self.assertNotIn(f"{self.ns}/plugins/BetterModel/build.zip", inside)
        for file, word in (("INSTALL.md", "protected"), ("INSTALL.vi.md", "bảo vệ")):
            text = (self.root / "release" / file).read_text(encoding="utf-8")
            self.assertIn("Boss.jar", text)
            self.assertIn(word, text)
        self.assertIn("\ngamemode=adventure\n", (self.root / "release/server.properties.txt").read_text(encoding="utf-8"))

    def test_the_finished_server_keeps_what_people_did(self) -> None:
        import mckit_ship
        paper = self.base / "paper"
        paper.mkdir()
        (paper / "paper.jar").write_bytes(b"paper")
        state = self.project.state()
        with mock.patch.object(mckit_try, "paper", return_value=(paper, "paper")), mock.patch.object(mckit_version, "java_tool", return_value=("java", 25)), contextlib.redirect_stdout(io.StringIO()) as out:
            folder = mckit_ship.make_server(self.project, state)
            for name in ("paper.jar", "start.bat", "start.sh", "start.command", "START-HERE.txt", "BAT-DAU.txt", "pack/pack.zip", "plugins/Boss.jar", "plugins/BossStage/config.yml", f"world/datapacks/{self.ns}-first-start.zip", "world/dimensions/minecraft/overworld/region/r.0.0.mca"):
                self.assertTrue((folder / name).is_file(), name)
            settings = (folder / "server.properties").read_text()
            for line in ("gamemode=adventure", "online-mode=true", "level-name=world"):
                self.assertIn(line + "\n", settings)
            self.assertNotIn("rcon", settings)
            self.assertFalse((folder / "eula.txt").exists(), "the user says yes to the EULA, not the kit")
            self.assertTrue((folder / "start.bat").read_bytes().startswith(b"@echo off\r\n"))
            if os.name != "nt":
                self.assertEqual(subprocess.run(["sh", "-n", str(folder / "start.sh")]).returncode, 0)
            # later: somebody played, changed settings, and the map is another one
            (folder / "world/players/data").mkdir(parents=True)
            (folder / "world/players/data/a.dat").write_bytes(b"player")
            (folder / "world.txt").write_text("another map")
            (folder / "plugins/BossStage/config.yml").write_text("health: 99\n")
            (folder / "server.properties").write_text(settings.replace("max-players=20", "max-players=50"))
            (folder / "start.bat").write_bytes((folder / "start.bat").read_bytes().replace(b"MEMORY=2G", b"MEMORY=6G"))
            mckit_ship.make_server(self.project, state)
        self.assertIn("stays as it is", out.getvalue())
        self.assertTrue((folder / "world/players/data/a.dat").is_file())
        self.assertEqual((folder / "plugins/BossStage/config.yml").read_text(), "health: 99\n")
        self.assertIn("max-players=50\n", (folder / "server.properties").read_text())
        self.assertIn(b"\r\nset MEMORY=6G\r\n", (folder / "start.bat").read_bytes())

    def test_try_learns_the_models_of_a_plugin(self) -> None:
        server = self.base / "server"
        made = server / "plugins/BetterModel/build.zip"
        made.parent.mkdir(parents=True)
        made.write_bytes(model_pack(8))
        kept = self.root / "extra/plugins/BetterModel/build.zip"
        before = kept.read_bytes()
        self.assertEqual(mckit_try.model_packs(self.project, server), [], "the same content is no news")
        made.write_bytes(model_pack(9))
        self.assertEqual(mckit_try.model_packs(self.project, server), ["BetterModel"])
        self.assertEqual(kept.read_bytes(), made.read_bytes())
        kept.write_bytes(before)
        self.assertEqual(mckit_try.plugin_names(self.root / "release/plugins"), ["BossStage"])


class Joining(unittest.TestCase):
    def test_overlays_in_every_way_to_write_them(self) -> None:
        base = {"assets/a/x.json": b"base", "data/a/x.json": b"base"}
        for entry, wins in (({"formats": [60, 80]}, True), ({"formats": 75}, True), ({"formats": {"min_inclusive": 60, "max_inclusive": 74}}, False), ({"min_format": [75, 0], "max_format": 75}, True), ({"min_format": 76, "max_format": 80}, False)):
            with self.subTest(entry=entry):
                pack = {**base, "pack.mcmeta": json.dumps({"overlays": {"entries": [{"directory": "top", **entry}]}}).encode(), "top/assets/a/x.json": b"top"}
                out = mckit_build.without_overlays(pack, "x")
                self.assertEqual(out["assets/a/x.json"], b"top" if wins else b"base")
                self.assertNotIn("top/assets/a/x.json", out)

    def test_shaders_of_two_packs(self) -> None:
        path = "assets/minecraft/shaders/core/sky.fsh"
        one, two = {path: b"1", "assets/a/x.json": b""}, {path: b"2"}
        self.assertEqual(mckit_build.foreign_shaders([("one", one)]), {path: ("one", b"1")})
        with self.assertRaisesRegex(mckit_project.Stop, "one and two both change the shader core/sky.fsh"):
            mckit_build.foreign_shaders([("one", one), ("two", two)])

    def test_a_foreign_shader_joins_and_a_forgotten_jar_is_named(self) -> None:
        import mckit_check
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "p"
            self.assertEqual(call("new", "Pack", "--folder", str(root), "--theme", "tech", "--parts", "shader", "--minecraft", "1.21.11", "--no-build")[0], 0)
            sky = "assets/minecraft/shaders/core/panorama.vsh"
            (root / "extra").mkdir(exist_ok=True)
            (root / "extra/other.zip").write_bytes(packed({"pack.mcmeta": {"pack": {"description": "", "min_format": 75, "max_format": 75}}, sky: "#version 330\nvoid main() {}\n"}))
            code, out, err = call("build", "--project", str(root))
            self.assertEqual(code, 0, out + err)
            self.assertIn(sky, names(root / "release/pack-resources.zip"))
            project = mckit_project.Project.find(str(root))
            found, _ = mckit_check.findings(project, project.state())
            self.assertEqual([(f["level"], f["file"]) for f in found if sky in f["problem"]], [("warning", "extra/other.zip")])
            text = "assets/minecraft/shaders/core/rendertype_text.vsh"      # the effects of the kit live in this one
            (root / "extra/other.zip").write_bytes(packed({text: "#version 330\n"}))
            code, _, err = call("build", "--project", str(root))
            self.assertEqual((code, "extra/other.zip brings its own version" in err), (2, True), err)
            (root / "extra/other.zip").unlink()
            (root / "extra/Boss.jar").write_bytes(b"")
            self.assertIn("Move it into extra/plugins/", call("build", "--project", str(root))[2])

    def test_a_newer_drawing_script_builds_again(self) -> None:
        for part, scripts in {"dialog": ("dialog_kit", "pack_frames", "pack_icons", "portrait_kit"), "shader": ("core_shader_kit", "hud_map", "wardrobe_kit"), "pack": ("pack_kit", "pack_art"), "map": ("map_builder", "map_plan")}.items():
            self.assertLessEqual(set(scripts), {f.stem for f in mckit_build.tool_files(part)}, part)

    def test_the_hour_of_a_map(self) -> None:
        project = mock.Mock(config={})
        hour = lambda **values: mckit_build.map_time(project, mock.Mock(spec=list(values), **values))
        self.assertEqual([hour(TIME="night"), hour(TIME=5), hour(SKY="#10142A"), hour(SKY="#BED4E8"), hour(SKY="#10142A", TIME="cycle"), hour()], [18000, 5, 18000, None, None, None])
        with self.assertRaises(mckit_project.Stop):
            hour(TIME="teatime")

    def test_an_open_rule_of_the_plan_is_named_by_check(self) -> None:
        import mckit_check
        info = {"problems": [], "unreachable": [], "plan": ["shop cannot be reached: end a route inside it"]}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "release").mkdir()
            for kind, side, numbers in (("resources", "assets/a/lang/en_us.json", mckit_build.RESOURCE_META), ("data", "data/a/function/x.mcfunction", mckit_build.DATA_META)):
                (root / f"release/a-{kind}.zip").write_bytes(packed({"pack.mcmeta": {"pack": {"description": "", **numbers}}, side: "{}" if kind == "resources" else "say x\n"}))
            project = mckit_project.Project(root, {"name": "A", "namespace": "a", "theme": {}, "parts": ["map"]})
            found, _ = mckit_check.findings(project, {"parts": {"map": {"result": info}}, "facts": {"size": 1}})
            self.assertEqual([(f["level"], f["file"]) for f in found], [("warning", "map/spawn.py")])
            self.assertFalse(__import__("mckit_ship").needs_pack(project), "a map alone needs no resource pack")


if __name__ == "__main__":
    unittest.main()
