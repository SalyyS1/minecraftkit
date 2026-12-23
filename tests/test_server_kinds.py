#!/usr/bin/env python3
"""Does the kit know which server is meant, and does it say what it does not make? data/server-kinds.json, scripts/server_kinds.py, and what
`mckit.py new` and `mckit.py plan "words"` do with them. Offline."""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.dont_write_bytecode = True

import mckit_themes  # noqa: E402
import server_kinds  # noqa: E402

TABLE = json.loads((ROOT / "data" / "server-kinds.json").read_text(encoding="utf-8"))
SETUP = json.loads((ROOT / "data" / "server-setup.json").read_text(encoding="utf-8"))

# The name of the kind stands there, or a famous server: these have to be understood in every spelling.
NAMED = """
friends: mở sv cho mấy đứa bạn chơi chung | smp for me and 8 friends | survival with friends | sinh ton voi ban be
survival: sv sinh tồn kinh tế | public survival with a shop | sv sinh ton cay cuoc
donut: something like donut smp | sv giống donut | eco pvp smp | sv eco sword
lifesteal: lifesteal smp | sv cướp tim | sv cuop tim
powers: smp with abilities | sv mỗi người một năng lực | an smp where everyone wakes up with a different superpower
towny: towny server | sv towny có công thành | lap thi tran
earth: earth smp | sv trái đất | sv ban do the gioi
prison: op prison | sv prison đào mỏ lên rank | dao mo len rank
skyblock: skyblock có minion | u start on skyblock with my cousin | dao tren troi
oneblock: one block server | sky một khối | 1 block
boxpvp: boxpvp server | đào box đánh nhau | sv box dao len do
gens: gens server with rebirths | sv máy tạo tiền
bedwars: bed wars 4 teams | sv phá giường | pha giuong
practice: sv practice 1v1 | đấu tay đôi solo mace | solo pvp
murder: among us trong minecraft | sv ma sói | ma soi
hideseek: prop hunt | trốn tìm | tron tim
survivalgames: hunger games | đấu trường sinh tử | dau truong sinh tu
cultivation: sv tu tiên 30 người | xianxia server | sv tu tien do kiep
rpg: mmorpg server | sv nhập vai cày cấp | sv cay cap
city: gta trong minecraft | sv roleplay thành phố | canh sat bat cuop
school: roleplay trường học | school rp server | roleplay hoc duong
pokemon: pixelmon server | sv pokemon | bat pokemon
modded: all the mods 10 server | sv mod | server with mods
vanilla: vanilla smp | sv chơi gốc | choi goc
creative: creative plots | sv sáng tạo chia đất | sv xay dung
horror: backrooms server | sv kinh dị | map kinh di
network: velocity network | cụm server | cum server
classroom: server for my class | sv cho lớp | sv cho lop
family: safe server for kids | sv cho con chơi | cho con gai
"""
# Nothing but what happens there: said as likely or as a guess, never as sure.
TOLD = """
bedwars: four teams protect their beds on floating islands | teams guard a bed and break the others
murder: one of us is secretly the killer and the rest must find out who
skywars: mỗi người một đảo, lục rương rồi bắc cầu qua giết người khác
spleef: sàn tuyết bị đào thủng, ai rơi xuống là thua
manhunt: i try to beat the ender dragon while my friends hunt me down
fishing: people fish, fill up an album of rare fish and buy a better rod
city: a town where people get jobs, rent a flat and buy motorbikes
survivalgames: thả 20 người vào map, bo thu nhỏ dần, người cuối cùng thắng
"""
# No kind of server is meant, or none the words name.
NOTHING = ("dua sv len host", "viec lam kiem tien", "sv sap tu mo", "share skript", "my project needs shops and ships", "jungle temple", "sv của em bị lag", "đổi icon server", "purple black textures", "back up my world every night",
           "cho nam muoi bot vao xem server co chiu noi khong", "write my homework", "đền rừng rậm có thác nước")


def rows(text: str):
    for line in text.strip().split("\n"):
        kind, sentences = line.split(":", 1)
        for sentence in sentences.split("|"):
            yield kind, sentence.strip()


class Table(unittest.TestCase):
    def test_every_kind_is_complete_and_names_things_that_exist(self) -> None:
        self.assertGreaterEqual(len(TABLE["kinds"]), 60)
        helpers, plugins = TABLE["helpers"], SETUP["plugins"]
        for ident, kind in TABLE["kinds"].items():
            with self.subTest(ident):
                for field in ("title", "loop"):
                    self.assertTrue(kind[field]["en"] and kind[field]["vi"])
                self.assertEqual((len(kind["first"]["en"]), len(kind["first"]["vi"])), (3, 3))
                self.assertIn(kind["support"], TABLE["support"])
                self.assertLessEqual({*kind["ready"], *kind["missing"]}, set(TABLE["features"]))
                self.assertFalse(set(kind["ready"]) & set(kind["missing"]))
                self.assertTrue(kind["missing"], "nobody makes everything")
                self.assertIn(kind.get("base"), {*SETUP["kinds"], None})
                self.assertLessEqual({*kind.get("add", ()), *kind.get("without", ())}, {*plugins, *helpers})
                self.assertLessEqual(set(kind.get("helpers", ())), set(helpers))
                self.assertGreater(kind["players"], 0)
                for question in kind.get("ask", ()):
                    self.assertTrue(all(question["default"][x] and question[x] for x in ("en", "vi")))
                self.assertEqual("instead" in kind, kind["support"] == "none")

    def test_the_look_of_every_kind_is_known_to_the_look_reader(self) -> None:
        for ident, kind in TABLE["kinds"].items():
            with self.subTest(ident):
                self.assertEqual(mckit_themes.resolve(kind["look"])[1]["unused"], [])

    def test_features_say_what_is_missing_of_them_and_where_to_read(self) -> None:
        for ident, feature in TABLE["features"].items():
            with self.subTest(ident):
                self.assertIn(feature["have"], ("yes", "partly", "no"))
                self.assertEqual("note" in feature, feature["have"] == "partly")
                self.assertTrue(feature["en"] and feature["vi"])
                if "where" in feature:
                    self.assertTrue((ROOT / feature["where"]).is_file(), feature["where"])
                if by := feature.get("by"):
                    self.assertEqual("note" in by, by["have"] == "partly")
        for ident, helper in TABLE["helpers"].items():
            with self.subTest(ident):
                self.assertTrue(helper["licence"] and re.match(r"(modrinth|github|hangar):", helper["source"]))

    def test_no_word_names_two_kinds(self) -> None:
        owner: dict[str, str] = {}
        for ident, kind in TABLE["kinds"].items():
            for word in kind["words"]:
                self.assertIn(owner.setdefault(word.rstrip("$=!"), ident), (ident,), word)


class Reading(unittest.TestCase):
    def test_a_name_is_understood_in_every_spelling(self) -> None:
        for kind, sentence in rows(NAMED):
            with self.subTest(sentence):
                found = server_kinds.read(sentence)
                self.assertEqual(found["kind"], kind, found["kinds"])
                self.assertNotEqual(found["how_sure"], "unknown")

    def test_a_game_that_is_only_told_is_a_guess(self) -> None:
        for kind, sentence in rows(TOLD):
            with self.subTest(sentence):
                found = server_kinds.read(sentence)
                self.assertEqual((found["kind"], found["sure"]), (kind, False), found["kinds"])

    def test_other_sentences_name_no_kind(self) -> None:
        for sentence in NOTHING:
            with self.subTest(sentence):
                found = server_kinds.read(sentence)
                self.assertIsNone(found["kind"], found["kinds"])

    def test_real_words_are_no_typing_mistakes(self) -> None:
        self.assertEqual([server_kinds._spelled(w) for w in ("project", "ships", "cannot", "share", "action", "thung", "nghiep")], ["project", "ships", "cannot", "share", "action", "thung", "nghiep"])
        self.assertEqual([server_kinds._spelled(w) for w in ("prisson", "farmin", "parkur", "surviaval")], ["prison", "farming", "parkour", "survival"])

    def test_no_turns_a_word_round(self) -> None:
        self.assertEqual(server_kinds.read("không muốn prison, làm skyblock đi")["kind"], "skyblock")
        self.assertIsNone(server_kinds.read("a castle, no pvp")["kind"])

    def test_two_games_are_two_worlds_and_a_list_behind_one_address_is_a_network(self) -> None:
        self.assertEqual(server_kinds.read("sv skyblock và bedwars")["several"], ["skyblock", "bedwars"])
        self.assertEqual(server_kinds.read("một IP vào sảnh rồi chọn skyblock, sinh tồn hay minigame")["kind"], "network")

    def test_who_plays_is_not_what_is_played(self) -> None:
        found = server_kinds.read("lifesteal smp for me and my 3 friends")
        self.assertEqual((found["kind"], found["second"]), ("lifesteal", "friends"))

    def test_numbers_and_circumstances(self) -> None:
        options = server_kinds.read("sv towny 30-40 người, pe chơi chung pc, máy 8gb, 26.3, có crack")["options"]
        self.assertEqual(options, {"players": 40, "memory": 8, "phones": True, "cracked": True, "version": "26.3"})

    def test_how_large_the_map_is_and_how_many_quests(self) -> None:
        for wish, size, quests in (("tu tiên server, small map, one quest", "small", 1), ("sv sinh ton ban do nho 1 nhiem vu", "small", 1), ("map nhỏ thôi, hai nhiệm vụ", "small", 2), ("a tiny spawn with a quest", "small", 1),
                                   ("the map should be small", "small", None), ("lobby be be", "small", None), ("huge jungle map", "large", None), ("map to cho 50 người", "large", None), ("10 quests", None, 10),
                                   ("a map to explore", None, None), ("minimap góc màn hình, bản đồ nhỏ ở góc", None, None), ("mỗi ngày một nhiệm vụ", None, None), ("không cần bản đồ nhỏ", None, None), ("a small server", None, None)):
            with self.subTest(wish):
                options = server_kinds.options(wish)
                self.assertEqual((options.get("map"), options.get("quests")), (size, quests))
        self.assertEqual(server_kinds.without_size("sv towny, bản đồ nhỏ, đèn lồng"), "sv towny, bản đồ, đèn lồng")
        self.assertNotIn("minimap", [f["id"] for f in server_kinds.read("làm server bản đồ nhỏ cho bạn bè")["features"]])

    def test_a_phone_in_slang_is_a_phone(self) -> None:
        for wish in ("server cho bạn bè, có đứa chơi đt", "sv co dua choi dt", "chơi bằng dt được không", "ai có đt cũng vào"):
            self.assertTrue(server_kinds.options(wish).get("phones"), wish)
            self.assertEqual(server_kinds.read(wish)["not_understood"], [], wish)
        self.assertNotIn("phones", server_kinds.options("đổi tên sv thành DT Craft"))

    def test_numbers_of_places_are_not_followed_and_said(self) -> None:
        self.assertEqual(server_kinds.not_counted("a tiny castle with 3 shops and 1 arena"), [("tiny castle", False), ("3 shops", True)])
        self.assertEqual(server_kinds.not_counted("a small village map for 20 players"), [])

    def test_nobody_is_left_without_an_answer(self) -> None:
        found = server_kinds.read("ko biết làm sv gì, gợi ý đi")
        self.assertTrue(found["wants_ideas"])
        self.assertIn("SkyBlock", server_kinds.sentence(found, "vi"))
        self.assertIn("blorbix", server_kinds.sentence(server_kinds.read("sv blorbix"), "en"))


class Honest(unittest.TestCase):
    def test_what_is_missing_is_said_first_when_the_wish_names_it(self) -> None:
        found = server_kinds.read("sv tu tiên có đấu giá")
        gaps = server_kinds.missing(found["kind"], found["features"])
        self.assertEqual(gaps[0], "auction")
        self.assertIn("realms", gaps)
        self.assertIn("chợ đấu giá", server_kinds.sentence(found, "vi"))

    def test_a_plugin_of_the_checked_table_closes_a_gap(self) -> None:
        for there, state in (({}, "no"), ({"towny": {"name": "Towny"}}, "yes")):
            with self.subTest(there), mock.patch.object(server_kinds, "rows", lambda there=there: there):
                self.assertEqual(server_kinds.have("towns"), state)
                self.assertEqual("towns" in server_kinds.missing("towny"), state == "no")
                self.assertEqual(server_kinds.setup("towny")["add"], list(there))
                self.assertEqual(server_kinds.support("lifesteal"), "look")

    def test_a_famous_name_never_becomes_the_look(self) -> None:
        for wish, look in (("donut smp", "neutral street market"), ("sv prison", "neutral courtyard tower"), ("sv tu tiên", "tu tiên"), ("kitpvp samurai", "samurai, arena"), ("towny viking, no ships", "viking, no ships, village street")):
            with self.subTest(wish):
                self.assertEqual(server_kinds.look_words(wish, server_kinds.read(wish))[0], look)


class Commands(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        try:
            import numpy  # noqa: F401
            import PIL  # noqa: F401
        except ImportError as error:
            raise unittest.SkipTest(f"needs numpy and Pillow: {error}")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.base = Path(cls.temp.name)

    def call(self, *args: str) -> tuple[int, str, str]:
        import mckit
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = mckit.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def new(self, folder: str, theme: str, *more: str) -> tuple[int, str, str]:
        return self.call("new", "Test", "--folder", str(self.base / folder), "--theme", theme, "--no-build", *more)

    def test_a_kind_gets_its_place_its_land_and_the_honest_list(self) -> None:
        code, said, err = self.new("donut", "donut smp")
        self.assertEqual(code, 0, err)
        config = json.loads((self.base / "donut" / "mckit.json").read_text(encoding="utf-8"))
        self.assertEqual((config["kind"], config["land"], config["theme"]["base"], config["theme"]["as"]), ("donut", True, "neutral", "neutral street market"))
        self.assertIn("/ah: an auction house", said)
        self.assertNotIn("every word was used", said)

    def test_a_look_alone_is_fine(self) -> None:
        code, said, err = self.new("jungle", "jungle temple")
        self.assertEqual(code, 0, err)
        self.assertIn("every word was used", said)
        self.assertNotIn("  kind", said)

    def test_nothing_is_written_when_the_kind_is_not_known_or_not_made(self) -> None:
        for folder, wish, words in (("a", "sv blorbix", "blorbix"), ("b", "server pokemon", "Cobblemon"), ("c", "ko biết làm sv gì", "SkyBlock")):
            with self.subTest(wish):
                code, _, err = self.new(folder, wish)
                self.assertEqual(code, 2)
                self.assertIn(words, err)
                self.assertFalse((self.base / folder).exists())
        code, said, err = self.new("d", "sv blorbix", "--kind", "towny", "--as", "royal village")
        self.assertEqual(code, 0, err)
        self.assertIn("kind    towny", said)

    def test_the_next_session_finds_the_kit_and_own_notes_stay(self) -> None:
        folder = self.base / "notes"
        folder.mkdir()
        (folder / "CLAUDE.md").write_text("My own rule.\n", encoding="utf-8")
        code, _, err = self.new("notes", "winter castle")
        self.assertEqual(code, 0, err)
        import mckit_project
        agents = (folder / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("`minecraftkit`", agents)
        self.assertLess(len(agents), 900)
        self.assertEqual((folder / "CLAUDE.md").read_text(encoding="utf-8"), "My own rule.\n\n@AGENTS.md\n")
        self.assertEqual(mckit_project.Project.load(folder).notes(), [])
        self.assertEqual((folder / "AGENTS.md").read_text(encoding="utf-8"), agents)

    def test_small_map_and_one_quest_are_made(self) -> None:
        code, said, err = self.new("small", "tu tiên server, small map, one quest, có đứa chơi đt")
        self.assertEqual(code, 0, err)
        self.assertIn('PLAN = Plan("yard"', (self.base / "small/map/spawn.py").read_text(encoding="utf-8"))
        quests = json.loads((self.base / "small/quests/quests.json").read_text(encoding="utf-8"))["quests"]
        self.assertEqual([q["id"] for q in quests], ["find"])
        self.assertIn("a small map", said)
        self.assertIn("1 quest (one quest)", said)
        self.assertRegex(said, r"tools .*plugins and phone players comes from server_setup\.py make")
        self.assertRegex(said, r"server_setup\.py make FOLDER .* --kind cultivation")
        self.assertEqual(json.loads((self.base / "small/mckit.json").read_text(encoding="utf-8"))["theme"]["name"], "tu tiên server, small map, one quest, có đứa chơi đt")

    def test_what_is_not_made_is_never_called_used(self) -> None:
        for folder, wish, open_ in (("large", "huge sakura map", "huge"), ("many", "winter castle, 10 quests", "10 quests (three are written"), ("count", "jungle temple with 3 shops", "3 shops"), ("tiny", "a tiny jungle temple", "tiny jungle temple"),
                                    ("street", "small street map in the desert", "street"), ("mana", "sakura with a mana bar", "mana (the bar is there")):
            with self.subTest(wish):
                code, said, err = self.new(folder, wish)
                self.assertEqual(code, 0, err)
                self.assertNotIn("every word was used", said)
                self.assertIn(open_, next(line for line in said.splitlines() if "not in it yet" in line))

    def test_plan_says_which_tool_makes_what(self) -> None:
        said = self.call("plan", "mở server skyblock 20 người chơi, có người chơi điện thoại")[1]
        for line in (r"Two tools: .*plugins and phone players.*server_setup\.py make.*mckit\.py new", r"Next: .*server_setup\.py make FOLDER", r"its look: .*mckit\.py new"):
            self.assertRegex(said, line)
        said = self.call("plan", "jungle temple")[1]
        self.assertRegex(said, r"Next: .*mckit\.py new")
        self.assertNotIn("server_setup.py", said)

    def test_plan_with_words_needs_no_project(self) -> None:
        code, said, err = self.call("plan", "op prison for 40 players")
        self.assertEqual(code, 0, err)
        for line in ("kind     prison", "  missing .*a pickaxe that grows", "  size     40 players", "  ask ", "  say "):
            self.assertRegex(said, line)


if __name__ == "__main__":
    unittest.main()
