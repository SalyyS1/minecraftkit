"""The exam of the test players and the command around them: planting, scoring, characters that count, and a stage that always closes. No game is started."""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
try:
    import numpy as np
    import PIL  # noqa: F401
except ImportError as error:
    raise unittest.SkipTest(f"needs numpy and Pillow: {error}")

import map_builder  # noqa: E402
import mckit_starter  # noqa: E402
import player  # noqa: E402
import player_body  # noqa: E402
import player_exam  # noqa: E402
from mckit_project import Project, Stop, files_in  # noqa: E402
from player_detect import FINDS  # noqa: E402
from player_wordless import Wordless  # noqa: E402
from pretend_mod import FAULTS, rehearsal  # noqa: E402

NS = "test_town"


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        holder = tempfile.TemporaryDirectory(prefix="mckit-player-")
        cls.addClassCleanup(holder.cleanup)
        cls.base = Path(holder.name)
        patch = mock.patch.dict(os.environ, {"MCKIT_CACHE": str(cls.base / "cache")})
        patch.start()
        cls.addClassCleanup(patch.stop)
        cls.project, _, _ = mckit_starter.create(cls.base / "town", "Test Town", NS, "harbour market", ["pack", "dialog", "quests", "map"], ["en", "vi"], "paper", None, None)

    def copy(self, name):
        shutil.copytree(self.project.root, self.base / name)
        return self.base / name


# ---------------------------------------------------------------- the catalogue
SAID = {                                                                # fault -> (sentences of players who met it, sentences that tell of something else)
    "dead-button": (("Tavern did nothing when I clicked it", "nút Tavern bấm không có gì xảy ra"), ("I liked the shop",)),
    "raw-text": (('She said "make a wish, null"', "chị Lan kêu tên mình là null"), ("Nothing to see",)),
    "paid-nothing": (("the shop took 25 coins but it was not in my bag", "mua rồi mà không thấy trong túi, mất tiền"), ("I bought the fan",)),
    "wrong-price": (("the card said 60 but it cost more", "ghi 60 mà trừ 85 xu"), ("the fan costs 90 coins",)),
    "other-language": (("one quest is in German", "có nhiệm vụ viết tiếng nước ngoài"), ("the quests are fine",)),
    "out-of-reach": (("the compass floats too high, I can't reach it", "món đồ treo cao quá không với tới"), ("I found two of five",)),
    "missing-model": (("a huge black and purple cube", "có khối tím đen to đùng"), ("orange lanterns over the pond",)),
    "invisible-wall": (("something stops me here and I can't see it", "có bức tường vô hình ở cầu"), ("a long wall around the town",)),
    "no-way-out": (("I fell into a hole and got stuck", "rơi xuống hố kẹt luôn"), ("I went into the tower",)),
    "silent-figure": (("Bao doesn't talk to me", "ông Bao không nói gì hết"), ("Bess gave me work",)),
    "arrival-below": (("I fell out of the world right away", "vừa vào là rơi xuống khoảng không"), ("the water is deep",)),
}


class Catalogue(Case):
    def test_every_fault_has_words_detectors_and_a_place_in_the_pretended_town(self):
        self.assertEqual(set(player_exam.CATALOGUE), set(SAID))
        self.assertEqual(set(player_exam.CATALOGUE), set(FAULTS))
        for name, (en, vi, detectors, told) in player_exam.CATALOGUE.items():
            self.assertTrue(en and vi and detectors)
            self.assertLessEqual(set(detectors), set(FINDS))
            for text in SAID[name][0]:
                self.assertRegex(text.lower(), re.compile(told, re.I), name)
            for text in SAID[name][1]:
                self.assertNotRegex(text, re.compile(told, re.I), name)

    def test_only_faults_of_the_catalogue_can_be_chosen(self):
        self.assertEqual(player_exam.choose(None), list(player_exam.CATALOGUE))
        self.assertEqual(player_exam.choose("raw-text, dead-button"), ["raw-text", "dead-button"])
        with self.assertRaises(Stop) as stop:
            player_exam.choose("raw-text,lag")
        self.assertIn("lag", stop.exception.problem)


# ---------------------------------------------------------------- planting
class Planting(Case):
    def test_faults_in_the_files_of_a_copy(self):
        folder = self.copy("files")
        planted = player_exam.plant_files(folder, list(player_exam.CATALOGUE))
        self.assertEqual(set(planted), {"dead-button", "raw-text", "paid-nothing", "wrong-price", "other-language"})
        menu = json.loads((folder / "dialog/menu.json").read_text(encoding="utf-8"))
        text = json.dumps(menu, ensure_ascii=False)
        self.assertIn(f"{NS}:exam/nothing", text)
        self.assertEqual(text.count(", null"), 2)                       # once in each language
        self.assertIn('item:\\"exam_nothing\\"', text)
        self.assertIn(player_exam.GERMAN, (folder / "quests/quests.json").read_text(encoding="utf-8"))
        for name in ("exam/nothing", "give/exam_nothing"):
            lines = (folder / f"extra/datapack/data/{NS}/function/{name}.mcfunction").read_text(encoding="utf-8").splitlines()
            self.assertTrue(all(line.startswith("#") for line in lines))
        where = planted["wrong-price"]
        self.assertIn(f"price:{where['takes']}", text)
        self.assertIn(f'"{where["price"]}"', text)                      # the card still shows the old price
        self.assertEqual(sum("map/go/" in json.dumps(b) for p in menu["pages"].values() for b in p.get("buttons") or []) >= 1, True)      # another door of the same page still works

    def test_the_project_of_the_user_stays_as_it_is(self):
        before = {f: f.read_bytes() for f in files_in(self.project.root)}
        player_exam.plant_files(self.copy("other"), list(player_exam.CATALOGUE))
        self.assertEqual({f: f.read_bytes() for f in files_in(self.project.root)}, before)

    def test_a_copy_with_faults_still_builds_without_a_complaint(self):
        """The faults are those that pass every check of files; else the exam would only show what `mckit check` sees anyway."""
        import mckit_build
        folder = self.copy("built")
        player_exam.plant_files(folder, list(player_exam.CATALOGUE))
        project = Project.load(folder)
        project.config["parts"] = ["pack", "dialog", "quests"]          # the map alone would take ten seconds, and a find quest needs it
        project.save()
        quests = json.loads((folder / "quests/quests.json").read_text(encoding="utf-8"))
        quests["quests"] = [q for q in quests["quests"] if "find" not in q["goal"]]
        (folder / "quests/quests.json").write_text(json.dumps(quests), encoding="utf-8")
        state = mckit_build.build(Project.load(folder), quiet=True)
        self.assertEqual(set(state["parts"]), {"pack", "dialog", "quests"})

    def world(self, name):
        """A copy with what a build and a running server would add: a small square with a wall around, its facts, the data pack."""
        folder = self.copy(name)
        m = map_builder.Map(64, 80, 64)
        m.box(-30, 50, -30, 30, 60, 30, "stone")
        for a in ((-30, 61, -30, 30, 64, -30), (-30, 61, 30, 30, 64, 30), (-30, 61, -30, -30, 64, 30), (30, 61, -30, 30, 64, 30)):
            m.box(*a, "bricks")
        (folder / "release/map").mkdir(parents=True)
        m.save_schem(folder / f"release/map/{NS}-spawn.schem")
        packs = folder / "server/world/datapacks"
        packs.mkdir(parents=True)
        spot = lambda n, x, z: (f'execute if entity @s[x={x},y=61,z={z},distance=..40] unless entity @e[type=minecraft:item_display,tag={NS}_find_{n}] run summon minecraft:item_display {x} 61.9 {z} {{Tags:["{NS}_find_{n}"]}}\n'      # noqa: E731
                                f"execute if score @s {NS}.q matches 0 if entity @s[x={x},y=61,z={z},distance=..2.4] run function {NS}:quest/found_{n}\n")
        with zipfile.ZipFile(packs / f"{NS}-data.zip", "w") as z:
            z.writestr("pack.mcmeta", "{}")
            z.writestr(f"data/{NS}/function/start/first.mcfunction", f"scoreboard players set @s {NS}.coins 250\n")
            z.writestr(f"data/{NS}/function/map/arrive.mcfunction", "execute if entity @s[x=0,y=-128,z=20,dx=0,dy=187,dz=0] run tp @s 0.5 61 20.5\n")
            z.writestr(f"data/{NS}/function/quest/player.mcfunction", spot(1, -8.5, 5.5) + spot(2, 20.5, -20.5))
        return folder

    def test_faults_in_the_running_copy(self):
        folder, said = self.world("live"), []
        facts = {"spawn": [0, 61, 20], "yaw": 180.0}
        planted = player_exam.plant_live(folder, lambda line: said.append(line) or "", list(player_exam.CATALOGUE), facts)
        self.assertEqual(set(planted), {"arrival-below", "out-of-reach", "missing-model", "silent-figure", "no-way-out", "invisible-wall"})
        top = folder / "server/world/datapacks/exam"                    # a pack of its own above that of the project
        read = lambda name: (top / f"data/{NS}/function/{name}.mcfunction").read_text(encoding="utf-8")      # noqa: E731
        self.assertEqual((top / "pack.mcmeta").read_text(encoding="utf-8"), "{}")
        self.assertTrue(read("start/first").endswith("tp @s ~ -66 ~\n"))
        self.assertIn("coins 250", read("start/first"))
        self.assertNotIn("tp @s", read("map/arrive"))                   # the net of the kit would repair the fault
        quest = read("quest/player")
        self.assertIn("run summon minecraft:item_display -8.5 68.9 5.5", quest)      # the one next to the arrival point hangs seven blocks higher
        self.assertIn("x=-8.5,y=68,z=5.5,distance=..2.4", quest)
        self.assertIn("run summon minecraft:item_display 20.5 61.9 -20.5", quest)
        self.assertEqual(said[0], "minecraft:reload")
        self.assertTrue(any("barrier replace air" in line for line in said))
        self.assertTrue(any(player_exam.LOST_MODEL in line for line in said))
        places = [p["at"] for p in planted.values() if "at" in p and p is not planted["out-of-reach"]]
        for i, a in enumerate(places):                                  # none stands in another, all on the square, none on the arrival point
            self.assertTrue(all(sum((x - y) ** 2 for x, y in zip(a, b)) > 9 for b in places[i + 1:]))
            self.assertTrue(abs(a[0]) < 30 and abs(a[2]) < 30 and abs(a[0]) + abs(a[2] - 20) > 4)

    def test_the_ground_knows_where_a_player_can_walk(self):
        folder = self.world("ground")
        ground = player_exam.Ground(folder, Project.load(folder), {"spawn": [0, 61, 20], "yaw": 180.0})
        self.assertIn((5, 61, 5), ground.steps)
        self.assertNotIn((40, 61, 5), ground.steps)
        self.assertEqual(ground.steps[(0, 61, 10)], 10)
        self.assertEqual(round(ground.ahead((0, 61, 0))), 0)
        whole = {(x, 61, 0) for x in range(-30, 31)}                    # a wall from side to side would close half of the map
        self.assertIsNone(ground.place(12, 30, 1, [], shut=lambda c: whole))

    def test_a_project_without_a_map_gets_what_it_has_room_for(self):
        folder = self.copy("nomap")
        project = Project.load(folder)
        project.config["parts"] = ["pack", "dialog"]
        project.save()
        packs = folder / "server/world/datapacks"
        packs.mkdir(parents=True)
        with zipfile.ZipFile(packs / f"{NS}-data.zip", "w") as z:
            z.writestr(f"data/{NS}/function/start/first.mcfunction", "say hi\n")
        self.assertEqual(player_exam.plant_live(folder, lambda line: "", list(player_exam.CATALOGUE), {}), {})
        self.assertNotIn("other-language", player_exam.plant_files(folder, list(player_exam.CATALOGUE)))


# ---------------------------------------------------------------- comparing
class Scores(Case):
    def test_an_evening_against_what_was_planted(self):
        planted = {"dead-button": {"labels": ["Tavern"]}, "raw-text": {}, "missing-model": {"at": [1, 61, 2]}, "silent-figure": {"labels": ["Bao"], "at": [5, 61, 5]}, "out-of-reach": {}}
        lines = [{"kind": "find", "what": "dead-button", "button": "tavern", "words": "", "sure": True, "at": []}, {"kind": "find", "what": "dead-button", "button": "Quests", "words": "Quests dead", "sure": True, "at": []},
                 {"kind": "find", "what": "raw-text", "odd": "null", "words": "null", "sure": True, "at": []}, {"kind": "find", "what": "missing-model", "type": "town:other", "words": "", "sure": True, "at": ["w", 90, 61, 90]},
                 {"kind": "find", "what": "long-text", "words": "long", "sure": False, "at": []}, {"kind": "diary", "words": "the compass hangs too high for me"}]
        out = self.base / "scored"
        out.mkdir()
        (out / "timeline.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
        r = player_exam.score(out, planted, {"mind": "claude", "tale": "Bao says nothing at all."})
        self.assertEqual((r["found"], r["told"], r["missed"]), (["dead-button", "raw-text"], ["out-of-reach", "silent-figure"], ["missing-model"]))
        self.assertEqual([x["what"] for x in r["other"]], ["dead-button", "missing-model"])      # the wrong button and the wrong thing are alarms
        self.assertEqual([x["what"] for x in r["questions"]], ["long-text"])
        self.assertEqual(player_exam.score(out, planted, {"mind": "wordless", "tale": "Bao says nothing"})["told"], [])      # he has no opinion that could count
        self.assertEqual(player_exam.score(out, {}, None)["missed"], [])
        self.assertFalse(player_exam.tells(["Bao says nothing at all."], "dead-button", planted["dead-button"]))      # that is about somebody else
        self.assertTrue(player_exam.tells(["I tried Tavern. Nothing happened."], "dead-button", planted["dead-button"]))

    def test_a_whole_exam_in_the_pretended_town(self):
        """Three characters together find nearly all of it, and the clean town gives no false alarm."""
        where = {"dead-button": {"labels": ["Tavern"]}, "paid-nothing": {"labels": ["River Lantern"]}, "wrong-price": {"labels": ["Bamboo Spear"]}, "silent-figure": {"labels": ["Bao"]}}
        faults = ["dead-button", "raw-text", "paid-nothing", "wrong-price", "invisible-wall", "silent-figure", "out-of-reach", "other-language"]
        found, alarms = set(), []
        for i, name in enumerate(("control", "achiever", "explorer")):
            for some in (faults, []):
                body, _ = rehearsal(player.character(name, "en"), self.base / f"exam-{name}-{len(some)}", tuple(some), 6)
                result = Wordless(body, i + 1).play()
                body.close()
                r = player_exam.score(body.out, {f: where.get(f, {}) for f in some}, result)
                found |= set(r["found"])
                alarms += r["other"]
        self.assertGreaterEqual(len(found), 7, sorted(set(faults) - found))
        self.assertEqual(alarms, [])

    def test_results_stay_and_are_compared_by_mind_and_version(self):
        file = self.base / "results" / "exams.jsonl"
        self.assertEqual(player_exam.history(file), [])
        for kit, found in (("15.0", ["raw-text"]), ("15.1", ["raw-text", "dead-button"])):
            player_exam.remember(file, {"mind": "wordless", "kit": kit, "planted": ["dead-button", "raw-text"], "found": found, "told": [], "other": []})
            player_exam.remember(file, {"mind": "wordless", "kit": kit, "planted": [], "found": [], "told": [], "other": [{"what": "stuck"}] if kit == "15.0" else []})
        rows = player_exam.table(player_exam.history(file)).splitlines()
        self.assertEqual(len(rows), 3)
        self.assertRegex(rows[1], r"wordless +15\.0 +2 +50 % +1 of 2 +1 in 1 evenings")
        self.assertRegex(rows[2], r"wordless +15\.1 +2 +100 % +2 of 2 +0 in 1 evenings")

    def test_a_character_counts_only_when_it_shows_in_the_record(self):
        usual = dict.fromkeys(player_exam.HABITS, 0.2)
        evening = lambda **more: usual | more                           # noqa: E731
        control = [evening(hit=0.02), evening(hit=0.04)]
        self.assertTrue(player_exam.separates({"signal": "hits"}, [evening(hit=0.3), evening(hit=0.4)], control))
        self.assertFalse(player_exam.separates({"signal": "hits"}, [evening(hit=0.03), evening(hit=0.05)], control))
        self.assertFalse(player_exam.separates({"signal": "slow"}, [evening(pace=0.9), evening(pace=0.9)], control))      # quick is not slow
        self.assertTrue(player_exam.separates({"signal": "slow"}, [evening(pace=0.05), evening(pace=0.06)], control))
        r = player_exam.apart({"a": control, "b": [evening(hit=0.9), evening(hit=0.92)]})
        self.assertGreater(r["between_mean"], 5 * r["within_mean"])


# ---------------------------------------------------------------- the one command
def call(*words):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = player.main(list(words))
    return code, out.getvalue(), err.getvalue()


class Command(Case):
    def test_there_is_no_field_for_a_task(self):
        for words in (["evening", "--task", "test the shop"], ["evening", "test the shop"], ["crowd", "--goal", "x"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                player.main(words)
        with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()) as told:
            player.main(["evening", "--help"])
        self.assertNotRegex(told.getvalue(), r"--(task|goal|prompt|instructions)")

    def test_mistakes_are_told_before_a_server_starts(self):
        here = ("--project", str(self.project.root))
        with mock.patch.object(player.Stage, "__enter__", side_effect=AssertionError("a stage was opened")):
            for words, expected in ((("evening", "--character", "nemo", *here), "newcomer"), (("evening", "--mind", "nonsense", *here), "wordless"), (("evening", "--minutes", "600", *here), "hour"), (("evening", "--language", "fr", *here), "en"),
                                    (("exam", "--faults", "lag", *here), "dead-button"), (("evening", "--project", str(self.base)), "mckit.json"), (("report", *here), "player.py evening")):
                with self.subTest(words):
                    code, _, err = call(*words)
                    self.assertEqual(code, 2, err)
                    self.assertIn(expected, err)

    def test_a_server_only_starts_after_the_eula(self):
        with self.assertRaises(Stop) as stop:
            player.Stage(self.project, "Guest_1", "en").allowed()
        self.assertIn("EULA", stop.exception.problem)

    def test_the_list_and_the_catalogue(self):
        code, out, _ = call("list", "--project", str(self.project.root), "--language", "vi")
        self.assertEqual(code, 0)
        self.assertIn("Hoa", out)
        self.assertIn("none yet", out)
        self.assertIn("dead-button", call("exam", "--catalogue")[1])
        self.assertIn("No exam yet", call("exam", "--history", "--project", str(self.project.root))[1])

    def test_whoever_was_there_least_comes_next(self):
        folder = self.copy("visited")
        project = Project.load(folder)
        first = player.next_character(project)
        self.assertNotEqual(first, "control")
        out = player.new_folder(project, first)
        (out / "evening.json").write_text(json.dumps({"character": {"id": first}, "mind": "wordless"}), encoding="utf-8")
        self.assertNotEqual(player.next_character(project), first)
        self.assertIn("*", (folder / "evenings/.gitignore").read_text(encoding="utf-8"))      # records do not land in the user's repository
        self.assertNotEqual(player.new_folder(project, first), out)

    def test_whether_characters_play_differently_is_told_from_the_records(self):
        folder = self.copy("different")
        project = Project.load(folder)
        self.assertIn("Not enough evenings", call("exam", "--apart", "--project", str(folder))[1])
        for name in ("control", "explorer"):
            for seed in (1, 2):
                out = player.new_folder(project, name)
                body, _ = rehearsal(player.character(name, "en"), out, (), 3)
                told = Wordless(body, seed).play()
                body.close()
                (out / "evening.json").write_text(json.dumps({**told, "character": {"id": name}}), encoding="utf-8")
        text = call("exam", "--apart", "--project", str(folder))[1]
        self.assertRegex(text, r"wordless: two evenings of one character differ by \d\.\d+, two characters by \d\.\d+")
        self.assertRegex(text, r"explorer +2 evenings, his own way shows")

    def test_a_character_of_the_users_own(self):
        file = self.base / "grandma.json"
        own = json.loads((player.CHARACTERS / "control.json").read_text(encoding="utf-8"))
        del own["id"]
        file.write_text(json.dumps(own), encoding="utf-8")
        self.assertEqual(player.character(str(file), "vi")["id"], "grandma")


class Kept(Case):
    """What an evening leaves behind, also when it did not come to its end."""

    def live(self, name, who="control", minutes=2, stop_after=None):
        project = Project.load(self.copy(name))
        out = player.new_folder(project, who)
        stage = SimpleNamespace(name="player", port=1, language="en", project=project, keep_logs=lambda out: [])

        def body(game, character, out, minutes, language):
            one, _ = rehearsal(character, out, (), minutes, language=language)
            one.start = lambda: None
            return one
        step, left = Wordless.step, [stop_after]

        def count(mind, *a, **k):
            if left[0] is not None:
                if left[0] == 0:
                    raise KeyboardInterrupt
                left[0] -= 1
            return step(mind, *a, **k)
        with mock.patch.object(player, "MinecraftGame"), mock.patch.object(player, "Body", body), mock.patch.object(Wordless, "step", count):
            try:
                told = player.live(stage, player.character(who, "en"), "wordless", minutes, out, SimpleNamespace(seed=4, again=False))
            except KeyboardInterrupt:
                told = None
        return project, out, told

    def test_the_end_of_the_evening_and_the_page_name_the_same_numbers(self):
        project, out, told = self.live("numbers")
        heard = io.StringIO()
        with contextlib.redirect_stdout(heard):
            player.show({**told, "slow": 80}, out)
        code, page, _ = call("report", "--project", str(project.root), "--no-model")
        self.assertEqual(code, 0)
        numbers = player_body.in_numbers(player_body.tally(player_body.recorded(out)), "en")
        self.assertIn(numbers, heard.getvalue())
        self.assertIn(numbers, page)
        self.assertIn("too busy for 80 seconds", heard.getvalue())
        self.assertNotIn("open", json.loads((out / "evening.json").read_text(encoding="utf-8")))

    def test_an_evening_that_is_stopped_in_the_middle(self):
        project, out, told = self.live("stopped", stop_after=5)
        self.assertIsNone(told)
        kept = json.loads((out / "evening.json").read_text(encoding="utf-8"))
        done = sum(m["kind"] == "step" for m in player_body.recorded(out))      # naming a place is an act as well
        self.assertGreaterEqual(done, 5)
        self.assertEqual((kept["why"], kept["steps"], kept["mind"], kept["character"]["id"], kept["version"]), ("cut off", done, "wordless", "control", player.version(project)))
        code, page, _ = call("report", "--project", str(project.root), "--no-model")
        self.assertEqual(code, 0)
        self.assertIn("was cut off from outside", page)

    def test_a_killed_evening_is_read_from_its_record_and_a_running_one_is_left_alone(self):
        project, out, _ = self.live("killed", stop_after=5)
        file = out / "evening.json"
        begun = {k: v for k, v in json.loads(file.read_text(encoding="utf-8")).items() if k in ("language", "date", "mind", "version", "character")}
        file.write_text(json.dumps(begun | {"open": 999999999}), encoding="utf-8")
        one, = player.evenings(project)
        self.assertEqual((one["steps"], one["why"]), (sum(m["kind"] == "step" for m in player_body.recorded(out)), "cut off"))
        with mock.patch.object(player.ai_client, "command_line", return_value="python3 player.py evening"):
            self.assertEqual(player.evenings(project), [])

    def test_an_evening_without_a_single_act_does_not_reach_the_page(self):
        project, out, _ = self.live("empty", stop_after=0)
        code, _, told = call("report", "--project", str(project.root), "--no-model")
        self.assertEqual(code, 2)
        self.assertIn("Nobody has played here yet", told)

    def test_a_new_page_names_what_nobody_met_again(self):
        project, out, _ = self.live("repaired", stop_after=5)
        dead = {"t": 9, "kind": "find", "what": "dead-button", "words": "x", "say": {"en": 'The button "Tavern" does nothing.'}, "sure": True, "times": 1, "n": 4, "at": [], "window": "Places", "button": "Tavern", "picture": ""}
        with (out / "timeline.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(dead) + "\n")
        self.assertIn('BROKEN: The button "Tavern" does nothing. (the player without words; noticed by the program)', call("report", "--project", str(project.root), "--no-model")[1])
        again = player.new_folder(project, "explorer")
        shutil.copytree(out, again, dirs_exist_ok=True)
        file = again / "timeline.jsonl"
        file.write_text("".join(line for line in file.read_text(encoding="utf-8").splitlines(True) if '"dead-button"' not in line), encoding="utf-8")
        file = again / "evening.json"
        file.write_text(json.dumps({**json.loads(file.read_text(encoding="utf-8")), "version": "repaired"}), encoding="utf-8")
        with mock.patch.object(player, "version", return_value="repaired"):
            for _ in range(2):                                          # and again when the page is only written once more
                self.assertIn('not met this time: The button "Tavern" does nothing.', call("report", "--project", str(project.root), "--no-model")[1])


class Closing(Case):
    """Whatever happens in an evening: server, client and the copy are gone afterwards."""

    def stage(self, **more):
        stage = player.Stage(self.project, "Guest_1", "en", force=True, eula=True, tell=lambda text: None, **more)
        self.said = []
        for patch in (mock.patch.object(player.Stage, "allowed"), mock.patch.object(player, "run_client", side_effect=lambda name, *words, **k: self.said.append(words[0]) or (0, ""))):
            patch.start()
            self.addCleanup(patch.stop)
        return stage

    def server(self, stage, ears=True):
        """A program in the place of the test server. Without ears it does not listen when it is asked to end."""
        stage.folder.mkdir(parents=True, exist_ok=True)
        code = "import signal, time\n" + ("" if ears else "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n") + "print('up', flush=True)\ntime.sleep(60)"
        stage.server = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, **player.ALONE)
        self.addCleanup(stage.server.stdout.close)
        stage.server.stdout.readline()
        return stage.server

    def test_after_an_error_in_the_middle(self):
        stage = self.stage()
        with self.assertRaises(RuntimeError), stage:
            server = self.server(stage)
            raise RuntimeError("the mind fell over")
        self.assertIsNotNone(server.poll())
        self.assertIn("stop", self.said)
        self.assertFalse(stage.folder.exists() or stage.lock.exists())
        self.assertIsNotNone(stage.guard.poll())

    @unittest.skipIf(os.name == "nt", "Windows ends it hard at once")
    def test_a_server_that_does_not_listen_is_ended_hard(self):
        stage = self.stage()
        server = self.server(stage, ears=False)
        with mock.patch.object(server, "wait", side_effect=[subprocess.TimeoutExpired("x", 1), 0]):
            stage.stop_server()
        time.sleep(0.2)
        self.assertIsNotNone(server.poll())

    def test_only_one_evening_at_a_time_and_a_dead_one_does_not_block(self):
        stage, other = self.stage(), self.stage()
        with stage:
            with mock.patch.object(player.ai_client, "command_line", return_value="python player.py evening"), self.assertRaises(Stop) as stop:
                other.take()
            self.assertIn("Another evening", stop.exception.problem)
        left = stage.base / "stage-999999"                               # a run that was killed left its folder and its lock
        left.mkdir(parents=True)
        stage.lock.write_text(json.dumps({"pid": 999999999, "stage": str(left), "client": "player"}), encoding="utf-8")
        with stage:
            self.assertFalse(left.exists())

    def test_nothing_but_a_stage_is_ever_deleted(self):
        self.stage()
        precious = self.copy("precious")
        player.sweep(precious, "player")
        self.assertTrue((precious / "mckit.json").is_file())

    def test_when_the_program_dies_the_guard_closes_everything(self):
        stage = self.stage()
        folder = stage.base / "stage-424242"
        folder.mkdir(parents=True)
        stage.lock.write_text("{}", encoding="utf-8")
        with mock.patch.object(player.sys, "stdin", io.StringIO("")):   # the pipe ended without a goodbye
            player.guard(str(folder), "player")
        self.assertFalse(folder.exists() or stage.lock.exists())
        folder.mkdir()
        with mock.patch.object(player.sys, "stdin", io.StringIO("done\n")):
            player.guard(str(folder), "player")
        self.assertTrue(folder.exists())
        shutil.rmtree(folder)

    def test_a_stage_that_does_not_open_leaves_its_logs(self):
        stage = self.stage()
        out = player.new_folder(self.project, "control")

        def broken(faults):
            (stage.folder / "server").mkdir(parents=True)
            (stage.folder / "server/console.log").write_text("[12:00:00 ERROR]: no memory\n", encoding="utf-8")
            raise Stop("The test server did not start.", "Try again.")
        with mock.patch.object(stage, "open", side_effect=broken), self.assertRaises(Stop) as stop, stage:
            player.set_the_stage(stage, out)
        self.assertIn(str(out), stop.exception.do)
        self.assertIn("no memory", (out / "server.log").read_text(encoding="utf-8"))

    def test_the_copy_leaves_out_worlds_and_records(self):
        stage = self.stage()
        for name in ("server/world", "evenings/old", "look", "extra/look"):
            (self.project.root / name).mkdir(parents=True, exist_ok=True)
            (self.project.root / name / "x.txt").write_text("x")
        with mock.patch.multiple(stage, start_client=mock.DEFAULT, start_server=mock.DEFAULT, console=mock.DEFAULT, join=mock.DEFAULT), stage:
            stage.console.return_value = lambda line: ""
            stage.open()
            names = {p.name for p in stage.folder.iterdir()}
            self.assertIn("mckit.json", names)
            self.assertFalse(names & {"server", "evenings", "look"})
            self.assertTrue((stage.folder / "extra/look/x.txt").exists())


if __name__ == "__main__":
    unittest.main()
