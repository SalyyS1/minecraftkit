"""Who lives in a new project, what the first quest hides and what the buttons are called, for every setting. Offline."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.dont_write_bytecode = True
try:
    import numpy  # noqa: F401
    import PIL  # noqa: F401
except ImportError as error:
    raise unittest.SkipTest(f"needs numpy and Pillow: {error}")

import mckit_figures  # noqa: E402
import mckit_map_starter  # noqa: E402
import mckit_quests  # noqa: E402
import mckit_starter  # noqa: E402
import mckit_themes  # noqa: E402
import pack_items  # noqa: E402
import portrait_kit  # noqa: E402
from mckit_presets import ANIMALS, HOSTS, LOST, PRESETS, SIGHTS  # noqa: E402
from mckit_project import Project, slug  # noqa: E402


def project(name: str, parts=("pack", "dialog", "quests", "map"), languages=("en", "vi"), wish: str = "") -> tuple[Project, dict]:
    theme, preset, _ = mckit_themes.resolve(name)
    theme["name"] = wish or name
    return Project(Path("/nowhere"), {"name": "Test", "namespace": "t", "theme": theme, "parts": list(parts), "languages": list(languages), "npc": preset["npc"][0]}), preset


class EverySetting(unittest.TestCase):
    def test_the_first_quest_hides_what_nobody_sells(self) -> None:
        self.assertEqual(set(LOST), set(PRESETS))
        for name, (draw, en, vi) in LOST.items():
            sold = PRESETS[name]["trinket"]
            with self.subTest(name):
                self.assertFalse({draw, en, vi} & set(sold))
                self.assertIn(draw, {**pack_items.DRAWINGS, **pack_items.DIALS})
                self.assertRegex(slug(en), r"^[a-z]+(_[a-z]+){0,2}$")

    def test_everybody_has_a_name_a_face_and_something_to_say(self) -> None:
        self.assertEqual(set(HOSTS), set(PRESETS))
        for name, people in HOSTS.items():
            with self.subTest(name):
                names = [slug(p[0]) for p in people] + [slug(PRESETS[name]["npc"][0])]
                self.assertEqual(len(set(names)), 4)
                self.assertTrue(all(people[0][2:]), "the innkeeper has a line in both languages")
                faces = [mckit_figures.costume(look, PRESETS[name]["base"]).tobytes() for _, look, *_ in people]
                self.assertEqual(len(set(faces)), 3, "two people wear the same")
                for _, look, *_ in people:
                    self.assertLessEqual(set(look), set(portrait_kit.FIELDS))
                    self.assertIn(look["clothes"]["style"], portrait_kit.CLOTHES)
                    self.assertIn(look.get("headwear", "none"), portrait_kit.HEADWEAR)
        self.assertEqual(set(SIGHTS), set(mckit_map_starter.LANDMARKS))
        self.assertTrue(all(len(pair) == 2 for pair in ANIMALS.values()))

    def test_the_map_and_the_pages_know_the_same_people(self) -> None:
        for name in PRESETS:
            with self.subTest(name):
                p, preset = project(name)
                pages = mckit_starter.dialog(p, preset, p.parts)["pages"]
                text = mckit_map_starter.source(preset, "t", "Test")
                keeper, *sellers = HOSTS[name]
                self.assertEqual(pages["inn"]["npc"], keeper[0])
                self.assertEqual(list(pages["shop"]["npc"]), [s[0] for s in sellers])
                for who in (keeper[0], *(s[0] for s in sellers)):
                    self.assertIn(json.dumps(who, ensure_ascii=False), text)


class ThePages(unittest.TestCase):
    def test_a_button_says_what_it_does(self) -> None:
        p, preset = project("vietnam", languages=("vi",))
        pages = mckit_starter.dialog(p, preset, p.parts)["pages"]
        self.assertEqual([b["label"] for b in pages["home"]["buttons"]], ["Hướng dẫn", "Nhiệm vụ", "Cửa hàng", "Địa điểm"])
        self.assertEqual(pages["places"]["buttons"][0]["label"], "Chùa Cầu")

    def test_the_screen_shows_only_what_means_something(self) -> None:
        for wish, bars in (("sakura", ["compass", "coin", "coins"]), ("sakura with a mana bar", ["mana", "compass", "coin", "coins"])):
            p, preset = project("sakura", wish=wish)
            self.assertEqual([x["id"] for x in mckit_starter.pack(p, preset)["hud"]["parts"]], bars)

    def test_a_shop_without_a_map_has_no_people(self) -> None:
        p, preset = project("winter", parts=("pack", "dialog"))
        spec = mckit_starter.dialog(p, preset, p.parts)
        self.assertNotIn("inn", spec["pages"])
        self.assertNotIn("npc", spec["pages"]["shop"])
        self.assertEqual(list(spec["characters"]), ["guide"])


class TheQuests(unittest.TestCase):
    def test_as_many_as_the_wish_says(self) -> None:
        p, preset = project("winter")
        ids = lambda count: [q["id"] for q in mckit_quests.starter(p, preset, mckit_starter.Words(p.languages), count)["quests"]]
        self.assertEqual((ids(1), ids(2), ids(None), ids(7)), (["find"], ["find", "buy"], ["find", "buy", "defeat"], ["find", "buy", "defeat"]))

    def test_every_quest_says_where_and_what_for(self) -> None:
        p, preset = project("winter")
        for q in mckit_quests.starter(p, preset, mckit_starter.Words(p.languages))["quests"]:
            coins = str(q["reward"]["coins"])
            self.assertTrue(coins in q["hint"]["en"] and coins in q["hint"]["vi"], q["id"])
            self.assertLess(max(map(len, q["hint"].values())), 50)

    def test_enemies_wait_for_who_asked_and_far_from_the_stalls(self) -> None:
        p, _ = project("winter", languages=("en",))
        foe = {"id": "foe", "kind": "defeat", "what": "minecraft:stray", "count": 3, "at": None, "places": None, "icon": "skull", "title": "A", "text": "B", "reward": {}}
        facts = {"spots": [[60, 61, 60], [2, 61, 3]], "marks": {"spawn": [0, 61, 0], "shop": [5, 61, 5]}}
        made = mckit_quests.functions(p, [{**foe, "on_click": True}], facts, None)
        self.assertIn("tp @s 60 61 60", made["quest/fight_foe"])
        self.assertIn("scoreboard players set @s t.go_foe 1", made["quest/fight_foe"])
        self.assertTrue(any("if score @s t.go_foe matches 1 if entity @s[x=60," in line for line in made["quest/player"]))
        before = mckit_quests.functions(p, [foe], facts, None)                  # quests of older projects stay as they were
        self.assertIn("tp @s 2 61 3", before["quest/fight_foe"])
        self.assertNotIn("go_foe", json.dumps(before))
        self.assertTrue(mckit_quests.starter(p, project("winter")[1], mckit_starter.Words(["en"]))["quests"][-1]["on_click"])

    def test_quests_written_before_keep_their_one_line(self) -> None:
        p, _ = project("winter", languages=("en",))
        old = {"id": "find", "kind": "find", "what": "minecraft:emerald", "count": 2, "at": None, "places": None, "icon": "gem", "title": "Lost", "text": "Find 2", "reward": {}}
        part = mckit_quests.hud_part(p, [old])
        self.assertEqual({len(s["extra"]) for s in part["states"][1:]}, {2})
        self.assertFalse([k for k in mckit_quests.words(p, [old]) if k.startswith("hint")])
        made = mckit_quests.functions(p, [old], {"spots": [[0, 0, 0], [9, 0, 9]], "marks": {}}, None)
        self.assertNotIn("scoreboard players set @s t.w_find 8", made["quest/begin_find"] + made["quest/player"])
        new = mckit_quests.hud_part(p, [{**old, "hint": "Follow the sparks", "guide": True}])
        self.assertEqual({len(s["extra"]) for s in new["states"][1:]}, {4})


if __name__ == "__main__":
    unittest.main()
