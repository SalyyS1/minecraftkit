"""Pages, sounds and figures that work without a plugin, finished pieces, and what `plan --use` keeps. Offline; no server is started."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import struct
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
import mckit_figures  # noqa: E402
import mckit_finished  # noqa: E402
import mckit_look  # noqa: E402
import mckit_pages  # noqa: E402
import mckit_scene  # noqa: E402
import mckit_starter  # noqa: E402
from mckit_project import Project, Stop  # noqa: E402

MAP = "from map_builder import Map\n\n\ndef make(theme):\n    m = Map(24, 20, 24)\n    m.box(-9, 4, -9, 9, 5, 9, 'stone')\n    m.marks['spawn'] = (0, 6, 5)\n    m.marks['inn'] = (3, 6, -4)\n    return m\n"


def call(*args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = mckit.main(list(args))
    return code, out.getvalue(), err.getvalue()


def ogg(seconds: float, rate: int = 44100) -> bytes:
    """The two pages of an Ogg Vorbis file that its length is read from."""
    first = b"OggS\x00\x02" + bytes(20) + b"\x01\x1e" + b"\x01vorbis" + struct.pack("<IBI", 0, 1, rate) + bytes(14)
    return first + b"OggS\x00\x04" + struct.pack("<q", int(seconds * rate)) + bytes(13)


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.base = Path(cls.temp.name)
        patch = mock.patch.dict(os.environ, {"MCKIT_CACHE": str(cls.base / "cache")})
        patch.start()
        cls.addClassCleanup(patch.stop)

    def run_it(self, folder: Path, *args: str, code: int = 0) -> str:
        got, out, err = call(*args, "--project", str(folder))
        self.assertEqual(got, code, out + err)
        return out + err

    def fresh(self, name: str, *more: str) -> Path:
        folder = self.base / name.replace(" ", "")
        code, out, err = call("new", name, "--folder", str(folder), *more)
        self.assertEqual(code, 0, out + err)
        return folder

    def files(self, folder: Path, kind: str = "data") -> dict[str, str]:
        with zipfile.ZipFile(next((folder / "release").glob(f"*-{kind}.zip"))) as z:
            return {n: z.read(n).decode("utf-8", "replace") for n in z.namelist() if n.endswith((".json", ".mcfunction"))}


class PlanKeepsEverything(Case):
    def test_no_backup_is_written_over(self) -> None:
        folder = self.fresh("Many Plans", "--theme", "royal", "--parts", "map", "--no-build")
        spawn = folder / "map/spawn.py"
        mine = spawn.read_text(encoding="utf-8") + "\n# my own line\n"
        spawn.write_text(mine, encoding="utf-8")
        for layout in ("ring", "terraces", "canyon"):
            before = spawn.read_text(encoding="utf-8")
            out = self.run_it(folder, "plan", "--use", layout)
            named = re.search(r"The old file is map/(\S+\.py)\.", out)[1]
            self.assertEqual((folder / "map" / named).read_text(encoding="utf-8"), before)
        kept = [f.read_text(encoding="utf-8") for f in (folder / "map").glob("spawn-before*.py")]
        self.assertEqual(len(kept), 3)
        self.assertIn(mine, kept)


class WorkingPages(Case):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.folder = cls.base / "nova"
        code, out, err = call("new", "Trạm Nova", "--folder", str(cls.folder), "--theme", "trạm vũ trụ có điểm danh và kỹ năng", "--languages", "vi", "--parts", "pack,dialog")
        assert code == 0, out + err
        cls.said = out

    def test_the_wish_is_heard_and_nothing_breaks(self) -> None:
        self.assertIn("added because the wish names it: daily, skills", self.said)
        self.assertNotRegex(self.said, r"not in it yet:.*(điểm|danh|kỹ|năng)")
        self.assertIn("Ready", self.run_it(self.folder, "check"))
        menu = json.loads((self.folder / "dialog/menu.json").read_text(encoding="utf-8"))
        ways = [b["click"].get("open") for b in menu["pages"]["home"]["buttons"]]
        self.assertTrue({"daily", "skills"} <= set(ways))

    def test_every_function_that_is_called_exists_and_speaks_vietnamese(self) -> None:
        files = self.files(self.folder)
        have = {re.sub(r"data/([^/]+)/function/(.+)\.mcfunction", r"\1:\2", n) for n in files if n.endswith(".mcfunction")}
        own = {n: t for n, t in files.items() if "/function/daily/" in n or "/function/skills/" in n}
        self.assertGreater(len(own), 20)
        for name, text in own.items():
            for wanted in re.findall(r"function (tram_nova:[a-z0-9_/]+)", text):
                self.assertIn(wanted, have, name)
            self.assertNotIn("Not enough", text)
        self.assertIn("tram_nova:daily/load", files["data/minecraft/tags/function/load.json"])

    def test_a_click_is_checked_before_anything_is_given(self) -> None:
        files = self.files(self.folder)
        claim = files["data/tram_nova/function/daily/claim.mcfunction"].splitlines()
        stop = next(i for i, line in enumerate(claim) if ".wait matches 1 run return" in line)
        self.assertLess(stop, next(i for i, line in enumerate(claim) if "daily/gift_1" in line))
        learn = files["data/tram_nova/function/skills/learn_life.mcfunction"].splitlines()
        poor = next(i for i, line in enumerate(learn) if "< #price" in line and "return" in line)
        self.assertLess(poor, next(i for i, line in enumerate(learn) if "-= #price" in line))

    def test_a_new_description_changes_functions_and_page_but_not_a_page_made_by_hand(self) -> None:
        folder = self.folder
        path, menu = folder / "extra/daily/daily.json", folder / "dialog/menu.json"
        spec = json.loads(path.read_text(encoding="utf-8"))
        spec["gifts"][0].update(coins=77, text="77 xu")
        path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        self.run_it(folder, "build")
        self.assertIn("coins 77", self.files(folder)["data/tram_nova/function/daily/gift_1.mcfunction"])
        pages = json.loads(menu.read_text(encoding="utf-8"))
        self.assertIn("77 xu", json.dumps(pages, ensure_ascii=False))
        pages["pages"]["daily"]["title"] = "Quà Của Tôi"
        menu.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
        spec["gifts"][0].update(coins=88, text="88 xu")
        path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        self.assertIn("has your own changes and stays", self.run_it(folder, "build"))
        self.assertIn("Quà Của Tôi", menu.read_text(encoding="utf-8"))
        self.assertIn("coins 88", self.files(folder)["data/tram_nova/function/daily/gift_1.mcfunction"])

    def test_mistakes_are_named(self) -> None:
        project = Project.load(self.folder)
        for name, change, wanted in (("daily", {"gifts": []}, "seven"), ("skills", {"pay": "gold"}, "coins"), ("skills", {"price": []}, "price"), ("skills", {"skills": [{"id": "Big One"}]}, "id of its own")):
            path = mckit_pages.source(project, name)
            good = path.read_text(encoding="utf-8")
            self.addCleanup(path.write_text, good, encoding="utf-8")
            path.write_text(json.dumps({**json.loads(good), **change}), encoding="utf-8")
            with self.assertRaises(Stop) as stopped:
                mckit_pages.read(project, name)
            self.assertIn(wanted, stopped.exception.problem)
            path.write_text(good, encoding="utf-8")

    def test_figures_can_be_placed_without_a_map(self) -> None:
        files = self.files(self.folder)
        place = files["data/tram_nova/function/npc/aria/place.mcfunction"]
        self.assertIn("summon minecraft:mannequin", place)
        self.assertIn("tram_nova:figure/aria", place)
        self.assertIn('"tram_nova_npc_aria"', place)
        self.assertIn("tram_nova_here_aria", files["data/tram_nova/function/npc/aria/remove.mcfunction"])
        self.assertIn('page:"talk"', files["data/tram_nova/function/npc/aria.mcfunction"])
        with zipfile.ZipFile(next((self.folder / "release").glob("*-resources.zip"))) as z:
            self.assertIn("assets/tram_nova/equipment/figure/aria.json", z.namelist())

    def test_a_robot_has_no_leather_trousers(self) -> None:
        project = Project.load(self.folder)
        import pack_kit
        pack_kit.extend(project.kit_theme())
        robot, human = (mckit_figures.costume({"kind": kind, "clothes": {"style": "tunic"}}, "project").convert("RGBA") for kind in ("robot", "human"))
        brown = lambda im: sum(r > b + 30 for r, _, b, a in (im.getpixel((x, y)) for x in range(16) for y in range(20, 32)) if a)
        self.assertGreater(brown(human), 40)
        self.assertEqual(brown(robot), 0)


class TwoLanguages(Case):
    def test_messages_follow_the_language_and_start_with_the_first(self) -> None:
        folder = self.fresh("Two Tongues", "--theme", "winter", "--languages", "vi,en", "--parts", "dialog")
        self.run_it(folder, "add", "daily,skills")
        self.run_it(folder, "check")
        with zipfile.ZipFile(next((folder / "release").glob("*-resources.zip"))) as z:
            words = {code: json.loads(z.read(f"assets/two_tongues/lang/{code}.json")) for code in ("vi_vn", "en_us")}
        self.assertIn("Mai quay lại", words["vi_vn"]["two_tongues.daily.wait"])
        self.assertIn("Mai quay lại", words["en_us"]["two_tongues.daily.wait"])
        gift = json.loads((folder / "extra/daily/daily.json").read_text(encoding="utf-8"))["gifts"][0]
        self.assertEqual(set(gift["text"]), {"vi", "en"})
        self.assertNotIn("coins", gift)                                    # no shop, so nothing to spend coins on
        self.assertIn("experience add @s -5 levels", self.files(folder)["data/two_tongues/function/skills/learn_life.mcfunction"])


class Scene(Case):
    def test_music_sounds_and_things_at_places_of_the_map(self) -> None:
        folder = self.fresh("Small Isle", "--theme", "winter", "--parts", "dialog,map", "--no-build")
        (folder / "map/spawn.py").write_text(MAP, encoding="utf-8")
        self.run_it(folder, "add", "music")
        spec = json.loads((folder / "extra/scene/scene.json").read_text(encoding="utf-8"))
        self.assertEqual([s["at"] for s in spec["sounds"]], ["inn"])       # only places this map has
        (folder / "extra/scene/market.ogg").write_bytes(ogg(90.4))
        spec["music"]["tracks"] = ["market.ogg", "cat"]
        spec["things"] = [{"at": "inn", "move": [1, 0, 0], "look": 90, "run": "small_isle:npc/isolde/place"}, {"at": [5, 70, 5], "run": "a:b", "keep": "bear"}]
        (folder / "extra/scene/scene.json").write_text(json.dumps(spec), encoding="utf-8")
        self.assertIn("function a:b not found", self.run_it(folder, "check", code=1))     # a piece that is not in the project
        files, sounds = self.files(folder), self.files(folder, "resources")
        loop, song = (files[f"data/small_isle/function/scene/{n}.mcfunction"] for n in ("loop", "next_song"))
        self.assertIn("positioned 4.5 6 -3.5 rotated 90 0", loop)
        self.assertIn("unless entity @e[tag=bear,distance=..4] run function a:b", loop)
        self.assertIn(f"small_isle.song {91 + 20}", song)
        self.assertIn(f"small_isle.song {185 + 20}", song)
        events = json.loads(sounds["assets/small_isle/sounds.json"])
        self.assertEqual([e["sounds"][0]["name"] for e in events.values()], ["small_isle:scene/market", "minecraft:records/cat"])
        self.assertTrue(all(e["sounds"][0]["stream"] for e in events.values()))
        self.assertEqual(json.loads(sounds["assets/minecraft/sounds.json"])["music.game"], {"replace": True, "sounds": []})
        self.assertIn("scene/music", (folder / "dialog/menu.json").read_text(encoding="utf-8"))
        # a place that moved takes its sound with it, in the same build
        (folder / "map/spawn.py").write_text(MAP.replace("(3, 6, -4)", "(-6, 6, 2)"), encoding="utf-8")
        steps = len(list((folder / "history").glob("*.json")))
        self.run_it(folder, "build")
        self.assertIn("positioned -4.5 6 2.5 rotated 90 0", self.files(folder)["data/small_isle/function/scene/loop.mcfunction"])
        self.assertEqual(len(list((folder / "history").glob("*.json"))), steps + 1)     # one change is one step back
        self.run_it(folder, "undo")
        self.assertIn("positioned 4.5 6 -3.5 rotated 90 0", self.files(folder)["data/small_isle/function/scene/loop.mcfunction"])
        spec["sounds"][0]["at"] = "pub"
        (folder / "extra/scene/scene.json").write_text(json.dumps(spec), encoding="utf-8")
        self.assertIn("no place 'pub'", self.run_it(folder, "build", code=2))

    def test_only_real_ogg_files(self) -> None:
        path = self.base / "song.ogg"
        path.write_bytes(ogg(61.5, 48000))
        self.assertAlmostEqual(mckit_scene.ogg_seconds(path), 61.5, 2)
        path.write_bytes(b"ID3" + bytes(500))
        with self.assertRaises(Stop) as stopped:
            mckit_scene.ogg_seconds(path)
        self.assertIn("ffmpeg", stopped.exception.do)


class Finished(Case):
    def test_the_list_agrees_with_the_downloads(self) -> None:
        listed = mckit_finished.table()
        self.assertGreater(len(listed), 10)
        for name, (sha1, *_) in listed.items():
            file = ROOT / "site/downloads" / name
            if file.parent.is_dir():                                       # not part of an installed kit
                self.assertTrue(file.is_file() and hashlib.sha1(file.read_bytes()).hexdigest() == sha1, f"{name}: run python3 scripts/mckit_finished.py, it corrects the list")

    def test_a_piece_goes_to_its_place_and_a_wrong_file_nowhere(self) -> None:
        folder = self.fresh("Shelf", "--theme", "winter", "--parts", "dialog", "--no-build")
        store = self.base / "store"
        store.mkdir(exist_ok=True)

        def zipped(files: dict[str, bytes]) -> bytes:
            body = io.BytesIO()
            with zipfile.ZipFile(body, "w") as z:
                for name, data in files.items():
                    z.writestr(name, data)
            return body.getvalue()
        body = zipped({"a/moc-extra.zip": zipped({"assets/moc/x.json": b"{}"}), "a/moc-everywhere.zip": zipped({"assets/moc/x.json": b"[]"}), "a/README.md": b"hello"})
        (store / "moc-font.zip").write_bytes(body)
        self.assertIn("SHA-1 is different", self.run_it(folder, "get", "moc-font", "--from", str(store), code=2))
        self.assertFalse(list(folder.glob("extra/*.zip")))
        with mock.patch.object(mckit_finished, "table", lambda: {"moc-font.zip": (hashlib.sha1(body).hexdigest(), "letters", "joins")}):
            self.run_it(folder, "get", "moc-font", "--from", str(store))
        self.assertEqual([f.name for f in folder.glob("extra/*.zip")], ["moc-extra.zip"])
        self.assertIn("does not go into a project", self.run_it(folder, "get", "wardrobe", code=2))


class ShopNeedsBothParts(Case):
    """The page of the shop is a dialog and its goods are in the pack: with one of them alone the functions would call what is not there."""
    SHOP = "extra/datapack/data/{}/function/shop/"

    def shop(self, folder: Path) -> list[str]:
        return sorted(f.name for f in folder.glob("extra/datapack/data/*/function/shop/*.mcfunction"))

    def test_the_pack_alone_passes_its_own_check(self) -> None:
        folder = self.fresh("Oak Friends", "--theme", "forest", "--parts", "pack")
        self.assertEqual(self.shop(folder), [])
        self.assertIn("Ready", self.run_it(folder, "check"))
        self.run_it(folder, "add", "dialog")
        self.assertEqual(self.shop(folder), ["answer.mcfunction", "buy.mcfunction"])
        self.run_it(folder, "build")
        self.assertIn("Ready", self.run_it(folder, "check"))

    def test_the_pack_may_come_second_and_own_changes_stay(self) -> None:
        folder = self.fresh("Pine Friends", "--theme", "forest", "--parts", "dialog", "--no-build")
        self.assertEqual(self.shop(folder), [])
        mine = folder / self.SHOP.format("pine_friends") / "buy.mcfunction"
        mine.parent.mkdir(parents=True)
        mine.write_text("# my own shop\n", encoding="utf-8")
        self.run_it(folder, "add", "pack")
        self.assertEqual(self.shop(folder), ["answer.mcfunction", "buy.mcfunction"])
        self.assertEqual(mine.read_text(encoding="utf-8"), "# my own shop\n")


class Wish(Case):
    def test_survival_in_a_fishing_village_at_night(self) -> None:
        folder = self.base / "wish"
        code, said, err = call("new", "Làng Chài", "--folder", str(folder), "--theme", "sv sinh tồn làng chài, tối trời đẹp, có quà điểm danh", "--parts", "pack,dialog")
        self.assertEqual(code, 0, said + err)
        left = said.split("not in it yet", 1)[1].splitlines()[0]
        for word in ("quà", "tối", "điểm"):
            self.assertNotIn(word, left)
        with_map = self.fresh("Bến Cá", "--theme", "sv sinh tồn làng chài", "--parts", "map", "--no-build")
        self.assertTrue(json.loads((with_map / "mckit.json").read_text(encoding="utf-8"))["land"])

    def test_one_thing_is_no_server(self) -> None:
        folder = self.base / "one"
        code, said, err = call("new", "Rồng", "--folder", str(folder), "--theme", "con boss rồng lửa cho sv mình")
        self.assertEqual(code, 2)
        self.assertIn("references/boss-craft.md", said + err)
        self.assertIn("BossStage-1.1.0.jar", said + err)
        self.assertFalse(folder.exists())


class SmallThings(Case):
    def test_no_evening_sun_over_a_night_map(self) -> None:
        for wish, sky in (("tối trời đẹp, lâu đài", "aurora"), ("lâu đài", "golden_hour"), ("horror village at night", "blood_moon")):
            folder = self.fresh("Sky " + sky, "--theme", wish, "--parts", "map", "--no-build")
            self.assertEqual(json.loads((folder / "mckit.json").read_text(encoding="utf-8"))["welcome"]["sky"], sky)

    def test_labels_titles_and_the_next_step(self) -> None:
        wide = lambda text: len(text) * 6
        self.assertEqual(mckit_look.wrap("Old Keep: medieval castle courtyard", 180, wide), ["Old Keep: medieval castle", "courtyard"])
        self.assertTrue(mckit_look.wrap("one two three four five six seven eight nine", 90, wide)[-1].endswith("..."))
        folder = self.fresh("Only Map", "--theme", "winter", "--parts", "map", "--no-build")
        (folder / "map/spawn.py").write_text(MAP + "\n\nVIEWS = ['!spawn!night', 'top']\n", encoding="utf-8")
        self.run_it(folder, "look", "--only", "map")
        titles = [p["title"] for p in json.loads((folder / "look/state.json").read_text(encoding="utf-8"))["pictures"]["map"]]
        self.assertEqual(titles[:2], ["What a player sees on arrival", "From above"])
        self.assertIn("check", self.run_it(folder, "status").rsplit("Next:", 1)[1])

    def test_the_plugin_writes_the_date_for_the_daily_page(self) -> None:
        folder = self.fresh("Dated", "--theme", "winter", "--parts", "dialog,plugin", "--no-build")
        java = next(folder.rglob("*.java")).read_text(encoding="utf-8")
        self.assertIn('getObjective("dated.day")', java)
        self.assertEqual(java.count("{"), java.count("}"))

    def test_words_of_a_wish(self) -> None:
        self.assertEqual(set(mckit.asked_for("server có nhạc nền và điểm danh")), {"scene", "daily"})
        self.assertEqual(mckit.asked_for("a calm island without music"), {})
        self.assertEqual(mckit.without("nhạc nền (see a guide)", {"nhac", "nen"}), "")
        self.assertEqual(mckit.without("nhạc trống (see a guide)", {"nhac"}), "trống (see a guide)")

    def test_the_guides_stay_short_and_link_the_craft_check(self) -> None:
        for name in ("project-workflow.md", "resource-and-data-packs.md"):
            self.assertLess(len((ROOT / "references" / name).read_text(encoding="utf-8").splitlines()), 350)
        guide = (ROOT / "references/project-workflow.md").read_text(encoding="utf-8")
        self.assertIn("(craft-check.md)", guide)
        for link in set(re.findall(r"\]\(([a-z0-9-]+\.md)\)", guide)):
            self.assertTrue((ROOT / "references" / link).is_file(), link)


if __name__ == "__main__":
    unittest.main()
