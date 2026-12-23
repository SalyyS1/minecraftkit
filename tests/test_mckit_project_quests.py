"""Quests of a project: understood, complete, and found in the menu."""
from __future__ import annotations

import json
import re
import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
from project_case import Case, call, names  # noqa: E402,I001  first: it skips the file where numpy or Pillow is missing

import mckit_project  # noqa: E402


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

    def test_what_the_quest_hides_is_nothing_the_shop_sells(self) -> None:
        quest = json.loads((self.folder / "quests/quests.json").read_text(encoding="utf-8"))["quests"][0]
        sold = re.findall(r"shop/buy \{item:.?\"(\w+)", json.dumps(json.loads((self.folder / "dialog/menu.json").read_text(encoding="utf-8"))).replace("\\\"", '"'))
        self.assertGreater(len(sold), 2)
        self.assertNotIn(quest["goal"]["find"], sold)
        names = mckit_project.Project.load(self.folder).item_names()
        self.assertNotIn(names[quest["goal"]["find"]], [names[x] for x in sold])

    def test_people_live_there_and_notice_a_hit(self) -> None:
        made = self.state["parts"]["map"]["result"]
        self.assertEqual(made["npcs"], ["Nerida", "Marlo", "Perla", "Dorian"])                      # guide, innkeeper, two behind the stalls
        self.assertIn('ui/open {page:"inn"}', self.function("npc/marlo"))
        self.assertIn('ui/open {page:"shop"}', self.function("npc/perla"))
        self.assertIn("player_hurt_entity", self.data["data/atlantis/advancement/npc/marlo/hit.json"])
        hit, calm = self.function("npc/marlo/hit"), self.function("npc/marlo/calm")
        self.assertEqual((hit.count("tellraw @s"), "facing entity @s eyes" in hit, "schedule function atlantis:npc/marlo/calm 3s" in hit), (3, True, True))
        self.assertIn("advancement revoke @a only atlantis:npc/marlo/hit", calm)

    def test_the_line_on_the_screen_says_where_to_look_and_what_it_brings(self) -> None:
        with zipfile.ZipFile(self.folder / "release/atlantis-resources.zip") as z:
            words = json.loads(z.read("assets/atlantis/lang/vi_vn.json"))
        self.assertEqual((words["atlantis.track.1"], words["atlantis.hint.find"]), ("Kho báu thất lạc  0/5", "Đi theo đốm sáng, thưởng 60 xu"))
        self.assertIn("atlantis.w_find 8", self.function("quest/begin_find"))                         # sparks at once, without a click
        self.assertRegex(self.function("quest/player"), r"w_find matches \.\.-\d+ run scoreboard players set @s atlantis\.w_find 8")
        hud = json.loads((self.folder / "pack/pack.json").read_text(encoding="utf-8"))["hud"]["parts"]
        self.assertEqual([p["id"] for p in hud], ["compass", "coin", "coins"], "a bar that nothing fills is left out")
        self.assertNotIn("atlantis.mana", "".join(self.data.values()))

    def test_players_are_set_down_below_the_dome(self) -> None:
        made = self.state["parts"]["map"]["result"]
        self.assertGreater(made["roof"], made["spawn"][1] + 20)
        x, y, z = made["spawn"]
        self.assertIn(f"run tp @s {x}.5 {y} {z}.5 180 0", self.function("map/arrive"))
        self.assertIn("minecraft.custom:minecraft.time_since_death", self.function("map/arrive_load"))
        self.assertIn("atlantis:map/arrive_watch", self.data["data/minecraft/tags/function/tick.json"])

    def test_nobody_falls_out_of_the_world_on_arrival(self) -> None:
        """In adventure mode the game puts players at the bottom of the world while the arrival point is not loaded."""
        x, y, z = self.state["parts"]["map"]["result"]["spawn"]
        lift = next(line for line in self.function("map/arrive").splitlines() if f"y=-128,z={z}," in line)
        self.assertIn(f"@s[x={x},y=-128,z={z},dx=0,dy={y + 126},dz=0] run tp @s {x}.5 {y} {z}.5", lift)     # up to two blocks below the arrival point
        setup = [line for line in self.function("map/setup_figures").splitlines() if "forceload" in line]
        self.assertEqual(setup[-1], f"forceload add {x} {z}")                                                  # after the area went to sleep again

    def test_one_place_for_a_name(self) -> None:
        self.assertEqual((self.folder / "dialog/menu.json").read_text(encoding="utf-8").count("Ngọc Biển"), 0)
        self.assertIn("La Bàn Đáy Biển", self.function("quest/found_find_1") + json.dumps(self.state["parts"]["quests"], ensure_ascii=False))
        self.assertEqual((self.folder / "quests/quests.json").read_text(encoding="utf-8").count("La Bàn Đáy Biển"), 0)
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
        self.assertEqual(json.loads((folder / "quests/quests.json").read_text(encoding="utf-8"))["quests"][0]["goal"]["find"], "temple_jade")
        code, out, err = call("build", "--project", str(folder))
        self.assertEqual(code, 0, out + err)
        self.assertIn("My own words", menu.read_text(encoding="utf-8"))
        with zipfile.ZipFile(folder / "release/later-data.zip") as z:
            pages = z.read("data/later/function/ui/load.mcfunction").decode()
            kit = z.read("data/later/function/start/kit.mcfunction").decode()
        self.assertIn("later:give/trinket", kit)
        self.assertNotIn("temple_jade", kit, "a thing of the quest in the bag looks as if it was found")
        self.assertIn('pages."en/quests"', pages)
        self.assertIn("Any work for me?", pages)
        broken = json.loads((folder / "quests/quests.json").read_text(encoding="utf-8"))
        broken["quests"][0]["goal"] = {"dance": 3}
        (folder / "quests/quests.json").write_text(json.dumps(broken), encoding="utf-8")
        code, _, err = call("build", "--project", str(folder))
        self.assertEqual(code, 2)
        self.assertIn("find, buy, bring, defeat", err)


if __name__ == "__main__":
    unittest.main()
