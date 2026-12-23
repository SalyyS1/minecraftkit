"""The pretended newcomer of mckit try --smoke, on a pretended server: he passes everything where all is well, and notices each fault. Offline."""
from __future__ import annotations

import re
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import numpy  # noqa: F401
    import PIL  # noqa: F401
except ImportError as error:
    raise unittest.SkipTest(f"needs numpy and Pillow: {error}")

import mc_proto_client as proto  # noqa: E402
import mckit_quests  # noqa: E402
import mckit_visit  # noqa: E402
import test_player  # noqa: E402
from mckit_project import Project  # noqa: E402

HOME, SHOP, LAN = (.5, 61, 40.5), (20.5, 61, 3.5), uuid.UUID(int=77)
FUNCTIONS = {"ui/do": ["execute if score #do t.ui_tmp matches 1 run return run function t:map/go/shop", 'execute if score #do t.ui_tmp matches 2 run return run function t:shop/buy {item:"lamp",price:25}', "execute if score #do t.ui_tmp matches 3 run return run function t:quest/way_find"],
             "ui/tick": ["scoreboard players enable @a t.ui"], "start/first": ['title @s title {"text":"Town"}'], "map/go/shop": ["function t:ui/close", "execute in minecraft:overworld run tp @s 20.5 61 3.5"],
             "npc/lan/hit": ["tellraw @s ..."],
             "quest/player": ["execute if score @s t.q_find matches 0 if score @s t.f_find_1 matches 0 if entity @s[x=5.5,y=61,z=9.5,distance=..2.4] run function t:quest/found_find_1"]}


class Server:
    """Rcon and light player in one: it answers the lines the newcomer asks, as Paper does. `broken` names what goes wrong."""

    def __init__(self, broken: str = ""):
        self.broken, self.place, self.seen, self.scores, self.things, self.over = broken, list(HOME), [(0, "title", "Town"), (0, "chat", "hi")], {}, 0, ""
        self.joined = self.arrived = True
        self.respawns, self.mode, self.entities = 0, 2, {LAN: 9}
        if broken == "arrives below":
            self.place[1] = -63

    def tell(self, *kinds):
        self.seen += [(0, k, k) for k in kinds]

    def command(self, line: str) -> None:
        number = int(line.split(" set ")[1]) if " set " in line else 0
        if not number:
            return self.tell("dialog")
        if number == 1:
            self.place = list(SHOP)
            return None if self.broken == "menu stays" else self.tell("dialog closed")
        if number == 2:
            self.scores["coins"] -= 25
            self.things += self.broken != "gives nothing"
            return self.tell("dialog")
        return self.tell("dialog closed", "chat")

    def interact(self, number: int) -> None:
        if self.broken != "silent figure":
            self.tell("dialog")

    def attack(self, number: int) -> None:
        if self.broken != "numb figure":
            self.tell("chat")

    def run(self, line: str) -> str:
        if found := re.fullmatch(r"scoreboard players set \S+ t\.(\S+) (\d+)", line):
            self.scores[found[1]] = int(found[2])
        elif found := re.fullmatch(r"scoreboard players get \S+ t\.(\S+)", line):
            if found[1] == "n_find":
                return f"Newcomer has {int(all(abs(a - b) < 2.4 for a, b in zip(self.place, (5.5, 61, 9.5))))} [t.n_find]"
            return f"Newcomer has {self.scores.get(found[1], 0)} [t.{found[1]}]"
        elif found := re.fullmatch(r"tp \S+ (\S+) (\S+) (\S+)", line):
            self.place = [float(v) for v in found.groups()]
        elif line.startswith("kill Newcomer"):
            self.respawns += 1
            self.place = [HOME[0], -63 if self.broken == "respawns below" else HOME[1], HOME[2]]
        elif "if items entity" in line:
            return f"Test passed. Count: {self.things}" if self.things else "Test failed"
        elif "playerGameType" in line:
            return f"Newcomer has the following entity data: {self.mode}"
        elif "Dimension" in line:
            return 'Newcomer has the following entity data: "minecraft:overworld"'
        elif "UUID" in line:
            return "Lan has the following entity data: [I; 0, 0, 0, 77]"
        return ""


class Newcomer(unittest.TestCase):
    def evening(self, broken: str = "") -> dict[str, bool]:
        server = Server(broken)
        state = {"parts": {"map": {"result": {"spawn": [0, 61, 40], "npcs": ["Lan"]}}, "dialog": {}}, "facts": {"gates": []}}
        project = SimpleNamespace(ns="t", config={}, parts=["dialog", "map"], root=Path("."), results="release")
        crowd = SimpleNamespace(host="", port=1, address="", version="26.3", players=[], tell=print, close=lambda: None)
        with mock.patch.object(mckit_visit, "functions", return_value=FUNCTIONS), mock.patch.object(test_player, "Crowd", return_value=crowd), mock.patch.object(mckit_visit.Evening, "join", lambda self, slow: setattr(self, "guest", server) or ""), \
                mock.patch.object(mckit_visit.time, "sleep"), mock.patch.object(mckit_visit.time, "monotonic", side_effect=iter(range(10**6)).__next__), mock.patch.object(mckit_visit.mckit_land, "wanted", return_value=False):
            return {text: good for good, text in mckit_visit.evening(project, state, server, 1, "26.3")}

    def test_where_all_is_well_he_passes_everything(self) -> None:
        checks = self.evening()
        self.assertEqual([text for text, good in checks.items() if not good], [])
        self.assertEqual(len(checks), 13, checks)

    def test_he_notices_every_fault_and_only_that_one(self) -> None:
        for broken, words in {"menu stays": "menu closes", "gives nothing": "shop takes 25 coins", "silent figure": "click on Lan", "numb figure": "when he is hit", "arrives below": "arrives at the arrival point", "respawns below": "comes back to the arrival point"}.items():
            with self.subTest(broken):
                bad = [text for text, good in self.evening(broken).items() if not good]
                self.assertEqual(len(bad), 1, bad)
                self.assertIn(words, bad[0])

    def test_the_next_visit_is_a_first_one_again(self) -> None:
        number = proto.offline_player_uuid(mckit_visit.NAME)
        with tempfile.TemporaryDirectory() as folder:
            world = Path(folder)
            for path in (f"playerdata/{number}.dat", f"players/data/{number}.dat", f"players/advancements/{number}.json", "players/data/somebody.dat"):
                (world / path).parent.mkdir(parents=True, exist_ok=True)
                (world / path).write_text("x")
            mckit_visit.forget(world)
            self.assertEqual([f.name for f in world.rglob("*") if f.is_file()], ["somebody.dat"])

    def test_the_lines_he_reads_are_those_the_quests_write(self) -> None:
        """He looks for places in the functions of the build; when their form changes, he has to change too."""
        with tempfile.TemporaryDirectory() as folder:
            project = Project(Path(folder), {"name": "T", "namespace": "t", "theme": {"base": "autumn"}, "parts": ["dialog", "map", "quests"]})
            quests = [{"id": "find", "kind": "find", "what": "minecraft:emerald", "count": 1, "at": None, "places": None, "icon": "gem", "title": "A", "text": "B", "reward": {}},
                      {"id": "foe", "kind": "defeat", "what": "minecraft:husk", "count": 3, "at": None, "places": None, "icon": "skull", "title": "A", "text": "B", "reward": {}}]
            made = mckit_quests.functions(project, quests, {"spots": [[5.5, 61, 9.5], [30.5, 61, 2.5]], "marks": {"spawn": [0, 61, 0]}}, None)
        out = []
        look = mckit_visit.Evening.__new__(mckit_visit.Evening)
        look.functions, look.ns = made, "t"
        with mock.patch.object(mckit_visit.Evening, "say", lambda self, passed, text, wrong="": out.append(text)), mock.patch.object(mckit_visit.Evening, "teleport", lambda *a: None), \
                mock.patch.object(mckit_visit.Evening, "until", return_value=True), mock.patch.object(mckit_visit.Evening, "at", return_value=""):
            look.quests()
        self.assertEqual(out, ["walking to a hidden thing counts for the quest find", "the enemies of the quest foe appear"])


if __name__ == "__main__":
    unittest.main()
