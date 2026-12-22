"""The project workflow of scripts/mckit.py, from new to ship. Offline; no server is started here."""
from __future__ import annotations

import contextlib
import hashlib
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
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import numpy  # noqa: F401
    import PIL  # noqa: F401
except ImportError as error:
    raise unittest.SkipTest(f"needs numpy and Pillow: {error}")

import mckit  # noqa: E402
import mckit_build  # noqa: E402
import mckit_history  # noqa: E402
import mckit_look  # noqa: E402
import mckit_project  # noqa: E402
import mckit_themes  # noqa: E402
import mckit_try  # noqa: E402


def call(*args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = mckit.main(list(args))
    return code, out.getvalue(), err.getvalue()


def names(path: Path) -> set[str]:
    with zipfile.ZipFile(path) as z:
        return set(z.namelist())


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.base = Path(cls.temp.name)
        patch = mock.patch.dict(os.environ, {"MCKIT_CACHE": str(cls.base / "cache")})
        patch.start()
        cls.addClassCleanup(patch.stop)

    def fresh(self, name: str, *more: str) -> Path:
        folder = self.base / name
        code, out, err = call("new", name, "--folder", str(folder), *more)
        self.assertEqual(code, 0, out + err)
        return folder


class WholeWay(Case):
    """new, build, check, ship for two themes that have no ready example."""

    def walk(self, title: str, theme: str) -> tuple[Path, dict]:
        folder = self.fresh(title, "--theme", theme, "--languages", "en,vi")
        code, out, err = call("check", "--project", str(folder))
        self.assertEqual(code, 0, out + err)
        self.assertIn("Ready", out)
        code, out, err = call("ship", "--project", str(folder))
        self.assertEqual(code, 0, out + err)
        return folder, json.loads((folder / "build/state.json").read_text(encoding="utf-8"))

    def test_jungle_temple(self) -> None:
        folder, state = self.walk("Jungle Temple", "jungle temple")
        dist = folder / "release"
        resources = dist / "jungle_temple-resources.zip"
        sha1 = hashlib.sha1(resources.read_bytes()).hexdigest()
        self.assertEqual(state["facts"]["sha1"], sha1)
        self.assertEqual((dist / "jungle_temple-resources.sha1").read_text().strip(), sha1)
        self.assertIn(f"resource-pack-sha1={sha1}", (dist / "server.properties.txt").read_text(encoding="utf-8"))
        inside = names(resources)
        for wanted in ("pack.mcmeta", "pack.png", "assets/jungle_temple/items/canopy_spear.json", "assets/jungle_temple/font/dialog.json", "assets/minecraft/shaders/core/rendertype_text.fsh", "assets/jungle_temple/lang/vi_vn.json"):
            self.assertIn(wanted, inside)
        functions = names(dist / "jungle_temple-data.zip")
        for wanted in ("start/menu", "start/first", "start/kit", "ui/open", "hud/show", "map/setup", "map/go/landmark", "shop/buy", "effect/overlay_freeze"):
            self.assertIn(f"data/jungle_temple/function/{wanted}.mcfunction", functions)
        self.assertTrue(list((dist / "map/jungle_temple_spawn/region").glob("*.mca")))
        self.assertTrue((dist / "map/jungle_temple_spawn/datapacks/jungle_temple-data.zip").is_file())
        self.assertIn("level-name=jungle_temple_spawn", (dist / "server.properties.txt").read_text(encoding="utf-8"))
        self.assertTrue((dist / "map/jungle_temple-spawn.schem").is_file())
        english, vietnamese = ((dist / n).read_text(encoding="utf-8") for n in ("INSTALL.md", "INSTALL.vi.md"))
        self.assertIn("This build was not started on a server yet", english)
        self.assertIn("Chưa kiểm thử", vietnamese)
        self.assertIn("SalyVn / Salyyy", english)
        self.assertIn("jungle_temple/INSTALL.md", names(dist / "jungle_temple-1.21.11.zip"))

    def test_a_project_only_in_vietnamese(self) -> None:
        root = self.fresh("Tiệm Trà", "--theme", "hội an phố cổ", "--languages", "vi", "--parts", "pack,dialog", "--style", "bough")
        self.assertTrue(list((root / "release").glob("*-resources.zip")))
        code, out, err = call("check", "--project", str(root))
        self.assertEqual(code, 0, out + err)

    def test_cyberpunk_market_with_a_plugin_that_waits(self) -> None:
        folder, state = self.walk("Neon Market", "cyberpunk market")
        self.assertEqual(call("add", "plugin", "--project", str(folder))[0], 0)
        code, out, _ = call("build", "--project", str(folder))
        self.assertEqual(code, 0)
        self.assertIn("not compiled yet", out)
        code, out, _ = call("check", "--project", str(folder))
        self.assertEqual(code, 0)
        self.assertIn("The plugin is not compiled", out)
        source = (folder / "map/spawn.py").read_text(encoding="utf-8")
        self.assertIn("def block(", source)
        self.assertGreater(source.count("d.market_stall"), 0)
        self.assertGreater(len(state["parts"]["map"]["result"]["marks"]), 8)


class Rebuild(Case):
    def test_only_what_changed_is_built_and_undo_brings_it_back(self) -> None:
        folder = self.fresh("Little One", "--theme", "winter", "--parts", "pack,dialog,shader")
        first = (folder / "release/little_one-resources.zip").read_bytes()
        self.assertIn("Nothing changed", call("build", "--project", str(folder))[1])
        # deterministic: the same sources give the same bytes
        call("build", "--all", "--project", str(folder))
        self.assertEqual(first, (folder / "release/little_one-resources.zip").read_bytes())

        menu = folder / "dialog/menu.json"
        before = menu.read_text(encoding="utf-8")
        menu.write_text(before.replace("Come closer to the fire", "Sit down"), encoding="utf-8")
        note = folder / "note.txt"
        note.write_text("mine", encoding="utf-8")
        built = []
        with mock.patch.dict(mckit_build.BUILDERS, {k: (lambda p, o, k=k, f=f: built.append(k) or f(p, o)) for k, f in mckit_build.BUILDERS.items()}):
            code, out, _ = call("build", "--project", str(folder))
            self.assertEqual((code, built), (0, ["dialog"]))
            self.assertIn("pack    unchanged", out)
            config = json.loads((folder / "mckit.json").read_text(encoding="utf-8"))
            config["theme"]["colors"]["accent"] = "#12CB9F"
            (folder / "mckit.json").write_text(json.dumps(config), encoding="utf-8")
            built.clear()
            call("build", "--project", str(folder))
            self.assertEqual(built, ["pack", "dialog", "shader"], "one colour reaches every part")

        self.assertEqual(call("undo", "--project", str(folder))[0], 0)
        self.assertNotIn("#12CB9F", (folder / "mckit.json").read_text(encoding="utf-8"))
        self.assertIn("Sit down", menu.read_text(encoding="utf-8"))
        self.assertEqual(call("undo", "--project", str(folder))[0], 0)
        self.assertEqual(menu.read_text(encoding="utf-8"), before)
        self.assertEqual(first, (folder / "release/little_one-resources.zip").read_bytes())
        # Nothing is lost: the newest version is still in the list, and the note as well
        newest = max(n for n, s in mckit_history.steps(mckit_project.Project.load(folder)) if "note.txt" in s["files"])
        call("undo", "--to", str(newest), "--project", str(folder))
        self.assertEqual(note.read_text(encoding="utf-8"), "mine")
        code, _, err = call("undo", "--to", "999", "--project", str(folder))
        self.assertEqual(code, 2)
        self.assertIn("undo --list", err)

    def test_a_project_made_with_dist_keeps_it(self) -> None:
        folder = self.fresh("Older", "--theme", "royal", "--parts", "shader")
        (folder / "release").rename(folder / "dist")
        (folder / "shader/effects.json").write_text('{"features": {"overlays": {}}}', encoding="utf-8")
        code, out, _ = call("ship", "--project", str(folder))
        self.assertEqual(code, 0)
        self.assertTrue((folder / "dist/INSTALL.md").is_file())
        self.assertFalse((folder / "release").exists())

    def test_own_files_and_foreign_packs_are_joined_and_conflicts_named(self) -> None:
        folder = self.fresh("Joined", "--theme", "royal", "--parts", "pack")
        with zipfile.ZipFile(folder / "extra/friend.zip", "w") as z:
            z.writestr("assets/friend/textures/item/a.png", b"x")
            z.writestr("assets/friend/lang/en_us.json", "{}")
        self.assertEqual(call("build", "--project", str(folder))[0], 0)
        self.assertIn("assets/friend/textures/item/a.png", names(folder / "release/joined-resources.zip"))
        own = folder / "extra/mine/data/joined/function/give/crown_sword.mcfunction"
        own.parent.mkdir(parents=True)
        own.write_text("say hi\n", encoding="utf-8")
        code, _, err = call("build", "--project", str(folder))
        self.assertEqual(code, 2)
        self.assertIn("extra/mine", err)
        self.assertIn("give/crown_sword", err)


class Looking(Case):
    def test_page_is_self_contained_and_the_picture_small_enough_to_read(self) -> None:
        folder = self.fresh("Seen", "--theme", "sakura", "--parts", "pack,dialog", "--languages", "en,vi")
        project = mckit_project.Project.load(folder)
        self.assertFalse(mckit_look.looked(project, project.state()))
        code, out, err = call("look", "--project", str(folder))
        self.assertEqual(code, 0, out + err)
        self.assertTrue(mckit_look.looked(project, project.state()))
        page = (folder / "look/preview.html").read_text(encoding="utf-8")
        self.assertNotRegex(page, r'(?:src|href)="(?!data:|#)')
        self.assertIn('data-plain="1"', page)
        self.assertLess((folder / "look/sheet.jpg").stat().st_size, 200_000)


class Quests(Case):
    """The sentence of a real first message: under the sea, a shop and quests, in Vietnamese without accents."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.folder = cls.base / "atlantis"
        cls.said = call("new", "Atlantis", "--theme", "chu de duoi bien kieu atlantis co shop voi nhiem vu xiu dep", "--languages", "vi,en", "--folder", str(cls.folder))
        with zipfile.ZipFile(cls.folder / "release/atlantis-data.zip") as z:
            cls.data = {n: z.read(n).decode("utf-8", "replace") for n in z.namelist() if not n.endswith(".png")}
        cls.state = json.loads((cls.folder / "build/state.json").read_text(encoding="utf-8"))

    def function(self, name: str) -> str:
        return self.data[f"data/atlantis/function/{name}.mcfunction"]

    def test_the_words_are_understood_and_nothing_breaks(self) -> None:
        self.assertEqual(self.said[0], 0, self.said[2])
        self.assertIn("every word was used", self.said[1])
        code, out, _ = call("check", "--project", str(self.folder))
        self.assertEqual(code, 0, out)
        self.assertNotIn("LOOK AT", out)

    def test_three_kinds_of_quests_are_complete(self) -> None:
        quests = self.state["parts"]["quests"]["result"]["quests"]
        self.assertEqual([q["kind"] for q in quests], ["find", "buy", "defeat"])
        self.assertEqual(self.function("quest/player").count("quest/found_find_"), 5)
        self.assertIn("minecraft.killed:minecraft.drowned", self.function("quest/load"))
        self.assertIn("atlantis.bought 1", self.function("shop/buy"))
        for name in ("quest/claim_find", "quest/fight_defeat", "quest/foes_defeat", "quest/reset", "npc/nerida"):
            self.assertTrue(self.function(name))
        self.assertIn("unless score @s atlantis.q_buy matches 1 run return", self.function("quest/claim_buy"))
        self.assertIn('ui/open {page:"talk"}', self.function("npc/nerida"))
        for text in self.data.values():                                 # every function that is called exists
            for name in re.findall(r"function atlantis:([a-z0-9_/]+[a-z0-9_])(?![a-z0-9_/$(])", text):
                self.assertIn(f"data/atlantis/function/{name}.mcfunction", self.data)
        inside = names(self.folder / "release/atlantis-resources.zip")
        self.assertIn("assets/atlantis/textures/entity/equipment/humanoid/figure/nerida.png", inside)

    def test_players_are_set_down_below_the_dome(self) -> None:
        made = self.state["parts"]["map"]["result"]
        self.assertGreater(made["roof"], made["spawn"][1] + 20)
        x, y, z = made["spawn"]
        self.assertIn(f"run tp @s {x}.5 {y} {z}.5 180 0", self.function("map/arrive"))
        self.assertIn("minecraft.custom:minecraft.time_since_death", self.function("map/arrive_load"))
        self.assertIn("atlantis:map/arrive_watch", self.data["data/minecraft/tags/function/tick.json"])

    def test_one_place_for_a_name(self) -> None:
        self.assertEqual((self.folder / "dialog/menu.json").read_text(encoding="utf-8").count("Ngọc Biển"), 0)
        self.assertIn("Ngọc Biển", self.function("quest/found_find_1") + json.dumps(self.state["parts"]["quests"], ensure_ascii=False))
        project = mckit_project.Project.load(self.folder)
        self.assertEqual(project.fill("{item:trinket} / {npc}"), {"vi": "Ngọc Biển / Nerida", "en": "Sea Pearl / Nerida"})
        with self.assertRaises(mckit_project.Stop):
            project.fill("{item:nothing}")

    def test_quests_are_added_to_a_project_and_find_their_way_into_the_menu(self) -> None:
        folder = self.fresh("Later", "--theme", "jungle", "--parts", "pack,dialog,map", "--no-build")
        menu = folder / "dialog/menu.json"
        own = json.loads(menu.read_text(encoding="utf-8"))
        own["pages"]["home"]["elements"][0]["text"] = "My own words"
        menu.write_text(json.dumps(own), encoding="utf-8")
        self.assertIn("quests/quests.json", call("add", "quests", "--project", str(folder))[1])
        code, out, err = call("build", "--project", str(folder))
        self.assertEqual(code, 0, out + err)
        self.assertIn("My own words", menu.read_text(encoding="utf-8"))
        with zipfile.ZipFile(folder / "release/later-data.zip") as z:
            pages = z.read("data/later/function/ui/load.mcfunction").decode()
        self.assertIn('pages."en/quests"', pages)
        self.assertIn("Any work for me?", pages)
        broken = json.loads((folder / "quests/quests.json").read_text(encoding="utf-8"))
        broken["quests"][0]["goal"] = {"dance": 3}
        (folder / "quests/quests.json").write_text(json.dumps(broken), encoding="utf-8")
        code, _, err = call("build", "--project", str(folder))
        self.assertEqual(code, 2)
        self.assertIn("find, buy, bring, defeat", err)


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

    def test_maps_made_before_plans_still_build(self) -> None:
        folder = self.fresh("Old Map", "--theme", "winter", "--parts", "map", "--no-build")
        (folder / "map/spawn.py").write_text("from map_builder import Map\n\n\ndef make(theme):\n    m = Map(24, 20, 24)\n    m.box(-9, 4, -9, 9, 5, 9, 'stone')\n    m.marks['spawn'] = (0, 6, 5)\n    return m\n", encoding="utf-8")
        code, out, err = call("build", "--project", str(folder))
        self.assertEqual(code, 0, out + err)
        self.assertFalse((folder / "build/map/plan.png").exists())
        code, _, err = call("plan", "--project", str(folder))
        self.assertEqual(code, 2)
        self.assertIn("has no PLAN", err)


class UndoOnePiece(Case):
    def test_old_colours_come_back_and_the_rest_stays(self) -> None:
        folder = self.fresh("Blue", "--theme", "winter", "--parts", "pack,shader")
        config, effects = folder / "mckit.json", folder / "shader/effects.json"
        first = json.loads(config.read_text(encoding="utf-8"))["theme"]["colors"]
        changed = json.loads(config.read_text(encoding="utf-8"))
        changed["theme"]["colors"]["deep"] = "#050510"
        config.write_text(json.dumps(changed), encoding="utf-8")
        call("build", "--project", str(folder))
        effects.write_text('{"features": {"overlays": {}}}', encoding="utf-8")      # added since
        call("build", "--project", str(folder))
        code, out, err = call("undo", "--only", "colors", "--project", str(folder))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(config.read_text(encoding="utf-8"))["theme"]["colors"], first)
        self.assertEqual(effects.read_text(encoding="utf-8"), '{"features": {"overlays": {}}}')
        self.assertEqual(call("undo", "--only", "shader", "--project", str(folder))[0], 0)
        self.assertIn("text_effects", effects.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(config.read_text(encoding="utf-8"))["theme"]["colors"], first)
        self.assertIn("colors, theme, pack", call("undo", "--only", "weather", "--project", str(folder))[2])


class Messages(Case):
    def stop(self, *args: str) -> str:
        code, _, err = call(*args)
        self.assertEqual(code, 2, err)
        self.assertIn("What to do:", err)
        return err

    def test_every_stop_says_what_to_do(self) -> None:
        empty = self.base / "empty"
        empty.mkdir()
        self.assertIn("No mckit.json", self.stop("status", "--project", str(empty)))
        self.assertIn("--namespace", self.stop("new", "???", "--folder", str(self.base / "q")))
        self.assertIn("Unknown language", self.stop("new", "A", "--languages", "xx", "--folder", str(self.base / "q")))
        self.assertIn("theme.colors.accent", self.stop("new", "A", "--colors", "nocolour", "--folder", str(self.base / "q")))
        self.assertFalse((self.base / "q").exists(), "a failed start leaves nothing behind")

        folder = self.fresh("Talk", "--theme", "pirate", "--parts", "dialog", "--no-build")
        self.assertIn("already a project", self.stop("new", "Talk", "--folder", str(folder)))
        self.assertIn("EULA", self.stop("try", "--project", str(folder)))
        good = (folder / "mckit.json").read_text(encoding="utf-8")
        for change, wanted in (({"minecraft": "1.20.4"}, "1.21.11"), ({"platform": "folia"}, "paper"), ({"parts": ["magic"]}, "Unknown part"), ({"namespace": "Not Good"}, "namespace")):
            (folder / "mckit.json").write_text(json.dumps({**json.loads(good), **change}), encoding="utf-8")
            self.assertIn(wanted, self.stop("status", "--project", str(folder)))
        (folder / "mckit.json").write_text(good[:-3], encoding="utf-8")
        self.assertIn("line", self.stop("status", "--project", str(folder)))
        (folder / "mckit.json").write_text(good, encoding="utf-8")

        call("build", "--project", str(folder))
        result = folder / "release"
        (result / ".made-by-mckit").unlink()
        (result / "mine.txt").write_text("keep me", encoding="utf-8")
        (folder / "dialog/menu.json").write_text((folder / "dialog/menu.json").read_text(encoding="utf-8") + "\n", encoding="utf-8")
        self.assertIn("was not made by mckit", self.stop("build", "--project", str(folder)))
        self.assertEqual((result / "mine.txt").read_text(encoding="utf-8"), "keep me")

    def test_a_mistake_in_the_map_script_names_its_line(self) -> None:
        folder = self.fresh("Lines", "--theme", "desert", "--parts", "map", "--no-build")
        (folder / "map/spawn.py").write_text("import numpy\n\ndef make(theme):\n    return 1 / 0\n", encoding="utf-8")
        self.assertIn("line 4: ZeroDivisionError", self.stop("build", "--project", str(folder)))
        (folder / "map/spawn.py").write_text("def make(theme):\n    return 5\n", encoding="utf-8")
        self.assertIn("instead of the Map", self.stop("build", "--project", str(folder)))

    def test_unknown_words_are_handed_to_the_assistant(self) -> None:
        folder = self.base / "school"
        code, _, err = call("new", "School", "--folder", str(folder), "--theme", "sv trường học", "--no-build")
        self.assertEqual(code, 2)
        self.assertIn("--as", err)
        self.assertIn("xianxia", err)
        self.assertFalse(folder.exists(), "nothing was written")
        code, out, err = call("new", "School", "--folder", str(folder), "--theme", "sv trường học", "--as", "royal arena red", "--parts", "map", "--no-build")
        self.assertEqual(code, 0, out + err)
        theme = json.loads((self.base / "school" / "mckit.json").read_text(encoding="utf-8"))["theme"]
        self.assertEqual((theme["name"], theme["as"], theme["colors"]["accent"]), ("sv trường học", "royal arena red", "blood"))
        self.assertIn("Round arena", (self.base / "school" / "map" / "spawn.py").read_text(encoding="utf-8"))
        self.assertEqual(mckit_themes.of_project(theme)["land"]["landmark"], "arena")

    def test_status_names_one_next_step(self) -> None:
        folder = self.fresh("Steps", "--theme", "tech", "--parts", "shader", "--no-build")
        self.assertRegex(call("status", "--project", str(folder))[1], r"Next: .* build ")
        call("build", "--project", str(folder))
        self.assertRegex(call("status", "--project", str(folder))[1], r"Next: .* look ")


class Pieces(unittest.TestCase):
    def test_mixed_phrases(self) -> None:
        for text, setting, landmark, ground, extra, unused in (
            ("cyberpunk harbour market", "cyberpunk", "spire", ["harbour"], ["market"], []),
            ("ben cang cuop bien", "pirate", "tower", ["harbour"], [], []),
            ("hang dong phap su", "arcane", "tower", ["cave"], [], []),
            ("snowy mountain village", "winter", "tower", ["mountain"], ["village"], []),
            ("nui tuyet co lau dai", "winter", "keep", ["mountain"], [], []),
            ("dau truong sa mac", "desert", "arena", [], [], []),
            ("haunted forest castle", "undead", "keep", [], ["forest"], []),
            ("neon cave city with trains", "cyberpunk", "spire", ["cave"], ["village"], ["trains"]),
            ("floating sakura islands with a dragon", "sakura", "pagoda", ["island"], [], ["dragon"]),
            ("đền rừng rậm có chợ", "jungle", "temple", [], ["market"], []),
            ("lam cho minh cai server duoi day bien dep xiu", "undersea", "temple", ["undersea"], [], []),
            ("thủy cung", "undersea", "temple", ["undersea"], [], []),
            ("a pretty cool underwater city pls", "undersea", "temple", ["undersea"], ["village"], []),
            ("cyberpunk underwater", "cyberpunk", "spire", ["undersea"], [], []),
        ):
            with self.subTest(text=text):
                _, found, known = mckit_themes.resolve(text)
                land = found["land"]
                self.assertEqual((known, found["name"], land["landmark"], land["ground"], land["extra"], found["unused"]), (True, setting, landmark, ground, extra, unused))
        for text, setting, landmark, ground, things, unused in (                 # wishes as people wrote them; these once became a neon city or a palace
            ("sv sinh tồn kiểu tu tiên trung quốc có tông môn", "xianxia", "pagoda", ["mountain"], ["floating rocks"], []),
            ("miền tây sông nước chợ nổi", "vietnam", "covered bridge", ["harbour"], ["lanterns", "floating market"], []),
            ("hoi an pho co den long", "vietnam", "covered bridge", [], ["lanterns"], []),
            ("miền viễn tây", "western", "saloon", [], [], []),
            ("sv kinh dị bệnh viện bỏ hoang", "horror", "asylum", [], [], []),
            ("skyblock spawn trên mây có thiên thần", "heaven", "sky gate", ["island"], ["clouds"], []),
            ("bedwars lobby kẹo ngọt màu hồng", "candy", "cake", [], [], ["bedwars"]),
            ("vuon co tich nam lun nha nam khong lo", "fairytale", "mushroom", [], [], []),
            ("noel có ông già noel", "holiday", "holiday tree", [], [], []),
            ("viking village with longships", "viking", "longhouse", ["harbour"], [], []),
            ("server pokemon với gym", "neutral", "arena", [], [], ["pokemon"]),
            ("sv làng quê việt nam", "vietnam", "covered bridge", [], ["lanterns"], []),
            ("fantasy elf forest", "fairytale", "mushroom", [], [], []),
            ("thành phố bay steampunk", "tech", "spire", ["island"], [], []),
            ("chợ", "neutral", "tree", [], [], []),
        ):
            with self.subTest(text=text):
                _, found, _ = mckit_themes.resolve(text)
                land = found["land"]
                self.assertEqual((found["name"], land["landmark"], land["ground"], land["things"], found["unused"]), (setting, landmark, ground, things, unused))
        self.assertEqual(mckit_themes.resolve("lobby mau tim den")[0]["colors"] | {"frame": ""}, {"frame": "", "deep": "ink", "accent": "violet", "page": "paper", "glow": "gold"})
        theme, found, known = mckit_themes.resolve("qwertz")
        self.assertEqual((found["name"], known, found["unused"]), ("neutral", False, ["qwertz"]))
        self.assertEqual(mckit_themes.resolve("cave harbour")[1]["unused"], ["harbour"], "one closed cave or open land")
        self.assertEqual(mckit_themes.resolve("winter", palette=["#112233"])[0]["colors"]["accent"], "#112233")

    def walk_the_map(self, *wishes) -> None:
        import importlib.util
        import mckit_map_starter
        for text, name, block, height in wishes:
            with self.subTest(text=text), tempfile.TemporaryDirectory() as folder:
                _, preset, _ = mckit_themes.resolve(text)
                file = Path(folder) / "spawn.py"
                file.write_text(mckit_map_starter.source(preset, "ns", "Name"), encoding="utf-8")
                spec = importlib.util.spec_from_file_location("spawn_" + name, file)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                m = module.make({"npc": "Guide"})
                self.assertIn(name, m.marks)
                self.assertGreater(int((m.a == m.id(block)).sum()), 100)
                self.assertGreater(int(m.a.any((1, 2)).nonzero()[0].max()), height)
                self.assertEqual(m.problems(), [])
                self.assertEqual([k for k, ok in m.walkable(m.marks["spawn"], m.marks).items() if not ok], [])

    def test_places_really_change_the_map(self) -> None:
        self.walk_the_map(("cyberpunk harbour", "harbour", "water", 0), ("winter mountain", "landmark", "snow_block", 95), ("arcane cave", "spawn", "shroomlight", 0), ("atlantis", "spawn", "water", 100))

    def test_maps_of_sweets_toadstools_lanterns_and_boats(self) -> None:
        self.walk_the_map(("candy", "landmark", "pink_wool", 80), ("fairytale", "landmark", "red_mushroom_block", 75), ("hội an", "landmark", "bricks", 0), ("chợ nổi", "harbour", "dark_oak_planks", 0))

    def test_maps_of_the_west_the_north_and_the_holidays(self) -> None:
        self.walk_the_map(("wild west", "landmark", "green_terracotta", 75), ("viking", "harbour", "water", 0), ("noel", "landmark", "spruce_leaves", 90))

    def test_maps_of_heaven_horror_and_the_sect(self) -> None:
        self.walk_the_map(("thiên đường", "landmark", "white_wool", 80), ("bệnh viện bỏ hoang", "landmark", "podzol", 70), ("tu tiên", "landmark", "cherry_leaves", 95))

    def test_every_preset_names_things_the_kits_know(self) -> None:
        import dialog_styles
        import map_carve  # noqa: F401  adds its house styles
        import map_details
        import pack_armour
        import pack_art
        import pack_items
        import pack_vfx
        import pack_weapons
        from mckit_map_starter import LANDMARKS, source
        for name, p in mckit_themes.PRESETS.items():
            with self.subTest(theme=name):
                self.assertIn(p["base"], pack_art.THEMES)
                self.assertIn(p["style"], dialog_styles.STYLES)
                self.assertIn(p["emblem"], pack_art.ICON_NAMES)
                self.assertTrue({a[1] for a in p["arms"]} <= set(pack_weapons.TYPES))
                self.assertIn(p["armour"][2], pack_armour.HELMETS)
                self.assertTrue({p["fx"][0], p["fx"][1], p["fx"][3]} <= set(pack_vfx.KINDS))
                self.assertIn(p["trinket"][0], {**pack_items.DRAWINGS, **pack_items.DIALS})
                self.assertTrue({p["land"]["house"], p["land"]["second"]} <= set(map_details.STYLES))
                self.assertIn(p["land"]["landmark"], LANDMARKS)
                self.assertIn(p["land"]["goods"], map_details.GOODS)
                compile(source({**p, "land": {**p["land"], "market": True}}, "ns", 'A "quoted" name'), name, "exec")

    def test_log_reader_keeps_real_problems_only(self) -> None:
        lines = ["[08:00:00 WARN]: **** SERVER IS RUNNING IN OFFLINE/INSECURE MODE!", "[08:00:01 INFO]: Done (3.2s)!", "[08:00:02 ERROR]: Failed to load function demo:give/x", "[08:00:02 ERROR]: Failed to load function demo:give/x"]
        self.assertEqual(mckit_try.troubles(lines), ["ERROR: Failed to load function demo:give/x"])

    def test_long_console_replies_are_read_to_the_end(self) -> None:
        import socket
        import struct
        import threading
        ours, theirs = socket.socketpair()

        def pack(text):
            body = struct.pack("<ii", 2, 0) + text.encode() + b"\0\0"
            return struct.pack("<i", len(body)) + body

        def server():
            for reply in ("x" * 4096, None, "second"):
                if reply is None:
                    theirs.sendall(pack("tail"))
                    continue
                theirs.recv(4096)
                theirs.sendall(pack(reply))
        threading.Thread(target=server, daemon=True).start()
        rcon = mckit_try.Rcon.__new__(mckit_try.Rcon)
        rcon.sock = ours
        self.assertEqual(rcon.run("a"), "x" * 4096 + "tail")
        self.assertEqual(rcon.run("b"), "second")
        ours.close(), theirs.close()

    def test_script_runs_from_any_folder(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/mckit.py"), "themes"], cwd=folder, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("cyberpunk", run.stdout)


if __name__ == "__main__":
    unittest.main()
