"""A pretended newcomer on the test server of a project: the same list of checks for every Minecraft version.

`mckit try --smoke` lets him in. He has no rights and finds the server as players of the finished one do: nobody is there, the mode is
adventure. He arrives, opens the menu, lets a button take him to a place, buys, picks up a thing of the first quest, clicks the figure,
steps into a gate, dies and takes his time before he comes back. Every check is (passed, sentence).

A pack that loads is not a pack that works: on 26.2 conditions of the old form load and never come true, without a word in the log.
Only somebody who triggers each thing notices. What things LOOK like needs eyes: ai_client.py and player.py.
"""
from __future__ import annotations

import re
import struct
import time
import uuid
from pathlib import Path

import mc_proto_client as proto
import mckit_land
import mckit_version
import test_player
from mckit_project import Project, slug

NAME = "Newcomer"
SLOW = 15                                                               # seconds on the death screen. After eleven without anybody near, the ground at the arrival point is unloaded


class Guest(test_player.Player):
    """The light player, who also remembers which entities stand around him."""

    def __init__(self, *args, **more):
        self.entities: dict[uuid.UUID, int] = {}
        super().__init__(*args, **more)

    def on_add_entity(self, data: bytes) -> None:
        number, at = proto.decode_varint(data)
        self.entities[uuid.UUID(bytes=data[at:at + 16])] = number


def functions(project: Project) -> dict[str, list[str]]:
    """Name -> lines of every function of the project, as its version reads them from the finished data pack."""
    files = mckit_version.finished(project, "data")
    return {found[1]: body.decode("utf-8").splitlines() for name, body in files.items() if (found := re.fullmatch(rf"data/{project.ns}/function/(.+)\.mcfunction", name))}


class Evening:
    """One visit. `run` goes through the list and returns the checks."""

    def __init__(self, project: Project, state: dict, rcon, port: int, version: str, patience: float = 1):
        self.patience = patience                                        # a computer that is slow at starting is slow at everything
        self.project, self.ns, self.parts, self.rcon = project, project.ns, state["parts"], rcon
        self.functions, self.out = functions(project), []
        self.gates = state["facts"].get("gates", [])
        self.land = mckit_land.wanted(project)
        self.crowd = test_player.Crowd(f"127.0.0.1:{port}", version)
        self.guest: Guest | None = None

    # ------------------------------------------------------------ help
    def say(self, passed: bool, text: str, wrong: str = "") -> bool:
        self.out.append((bool(passed), text if passed or not wrong else f"{text}: {wrong}"))
        return bool(passed)

    def join(self, slow: float) -> str:
        """Lets him in; "" or why he did not get in."""
        c = self.crowd
        self.guest = Guest(NAME, c.host, c.port, c.address, version=c.version, respawn=slow, tell=c.tell)
        self.guest.crowd = c
        c.players.append(self.guest)
        until = time.monotonic() + test_player.JOIN_SECONDS
        while not self.guest.joined and not self.guest.over and time.monotonic() < until:
            time.sleep(.05)
        return "" if self.guest.joined else self.guest.over or "nothing happened"

    def until(self, true, seconds: float) -> bool:
        end = time.monotonic() + seconds * self.patience
        while time.monotonic() < end:
            if true():
                return True
            time.sleep(.1)
        return bool(true())

    def near(self, spot, reach: float = 1.2) -> bool:
        return all(abs(a - b) <= r for a, b, r in zip(self.guest.place, spot, (reach, max(reach, 1.5), reach)))

    def where(self) -> str:
        return " ".join(f"{v:.0f}" for v in self.guest.place)

    def data(self, path: str) -> str:
        """One value of him as the server keeps it."""
        answer = self.rcon.run(f"data get entity {NAME} {path}")
        return answer.split("entity data: ", 1)[-1].strip().strip('"')

    def score(self, name: str) -> int | None:
        found = re.search(r"has (-?\d+) ", self.rcon.run(f"scoreboard players get {NAME} {self.ns}.{name}"))
        return int(found[1]) if found else None

    def things(self) -> int:
        """How many things he carries."""
        found = re.search(r"[Cc]ount: (\d+)", self.rcon.run(f"execute if items entity {NAME} container.* *"))
        return int(found[1]) if found else 0

    def codes(self) -> dict[int, str]:
        """What the buttons and cards of the menu send -> the function that answers."""
        return {int(m[1]): m[2] for line in self.functions.get("ui/do", []) if (m := re.search(r" matches (\d+) run return run function (.+)$", line))}

    def press(self, code: int) -> None:
        trigger = next((m[1] for line in self.functions.get("ui/tick", []) if (m := re.search(r"scoreboard players enable @a (\S+)", line))), f"{self.ns}.ui")
        self.guest.command(f"trigger {trigger} set {code}")

    def shown(self, since: int, *kinds: str) -> str | None:
        return next((text or kind for _, kind, text in self.guest.seen[since:] if kind in kinds), None)

    # ------------------------------------------------------------ the evening
    def run(self) -> list[tuple[bool, str]]:
        try:
            trouble = self.join(SLOW)
            if not self.say(not trouble, "a new player gets in", trouble):
                return self.out
            for step in (self.arrives, self.welcome, self.menu, self.board, self.place, self.shop, self.quests, self.figure, self.gate, self.death):
                step()
                if self.guest.over:
                    self.say(False, "he stays until the end", self.guest.over)
                    break
            return self.out
        finally:
            self.crowd.close()

    def arrival(self) -> list[float] | None:
        info = self.parts.get("map", {}).get("result")
        return [info["spawn"][0] + .5, info["spawn"][1], info["spawn"][2] + .5] if info else None

    def at_home(self) -> tuple[bool, str]:
        there, mode = self.data("Dimension"), self.data("playerGameType")
        home = mckit_land.dimension(self.project) if self.land else "minecraft:overworld"
        good = self.near(self.arrival()) and there == home and mode == "2"
        return good, f"he stands at {self.where()} in {there}, mode {mode}; the arrival point is {' '.join(f'{v:.0f}' for v in self.arrival())} in {home}, mode 2"

    def arrives(self) -> None:
        if self.arrival():
            self.until(lambda: self.near(self.arrival()), 3)
            time.sleep(.6)                                              # whoever falls is somewhere else by now
            self.say(*self.fold(self.at_home(), "nobody is there and he arrives at the arrival point, in adventure mode"))

    @staticmethod
    def fold(found: tuple[bool, str], text: str) -> tuple[bool, str, str]:
        return found[0], text, found[1]

    def welcome(self) -> None:
        if "start/first" in self.functions:
            wanted = any("title @s title" in line for line in self.functions["start/first"])
            self.say(self.until(lambda: self.shown(0, "title") if wanted else self.shown(0, "chat"), 4), "he is welcomed")

    def menu(self) -> None:
        if "dialog" not in self.parts:
            return
        since = len(self.guest.seen)
        self.guest.command(f"trigger {self.ns}.menu")
        self.say(self.until(lambda: self.shown(since, "dialog"), 4), f"/trigger {self.ns}.menu opens the menu")

    def board(self) -> None:
        """A sign that opens the menu when it is touched: for guests on a phone, who have neither key nor command."""
        signs = self.parts.get("map", {}).get("result", {}).get("touch") or []
        if not signs or "dialog" not in self.parts:
            return
        x, y, z, dx, dz = signs[0]
        self.teleport(x + .5 + 2 * dx, self.arrival()[1], z + .5 + 2 * dz)
        since = len(self.guest.seen)
        self.guest.use_on(x, y, z, {(1, 0): 5, (-1, 0): 4, (0, 1): 3, (0, -1): 2}[dx, dz])
        self.say(self.until(lambda: self.shown(since, "dialog"), 4), "a touch on the board opens the menu")

    def place(self) -> None:
        """A button that leads somewhere: he is there, and the window is closed."""
        found = next(((code, target) for code, target in self.codes().items() if target.startswith(f"{self.ns}:map/go/")), None)
        if not found:
            return
        lines = self.functions.get(found[1].split(":", 1)[1], [])
        spot = next((tuple(map(float, m.groups())) for line in lines if (m := re.search(r"run tp @s (\S+) (\S+) (\S+)", line))), None)
        since = len(self.guest.seen)
        self.press(found[0])
        there = spot and self.until(lambda: self.near(spot, 2), 3)
        self.say(there, "a button of the menu takes him to a place", f"he stands at {self.where()}, not at {spot}")
        if there:
            self.say(self.until(lambda: self.shown(since, "dialog closed"), 2), "the menu closes when he is there")

    def shop(self) -> None:
        goods = [(int(m[2]), code, m[1]) for code, target in self.codes().items() if (m := re.search(r'shop/buy \{item:"([^"]+)",price:(\d+)\}', target))]
        if not goods:
            return
        price, code, item = min(goods)
        self.rcon.run(f"scoreboard players set {NAME} {self.ns}.coins {price + 7}")
        had, since = self.things(), len(self.guest.seen)
        self.press(code)
        paid = self.until(lambda: self.score("coins") == 7, 3)
        got = self.until(lambda: self.things() > had, 2)
        self.say(paid and got, f"the shop takes {price} coins and gives {item}", "" if paid and got else f"{self.score('coins')} of {price + 7} coins left, {self.things() - had} new things")
        self.say(self.until(lambda: self.shown(since, "dialog"), 2), "the shop answers on its page")

    def quests(self) -> None:
        player = self.functions.get("quest/player", [])
        way = next(((code, target) for code, target in self.codes().items() if ":quest/way_" in target), None)
        if way:
            since = len(self.guest.seen)
            self.press(way[0])
            self.say(self.until(lambda: self.shown(since, "dialog closed") and self.shown(since, "chat"), 3), f"a click on the quest {way[1].rsplit('_', 1)[1]} shows the way")
        found = next((m for line in player if (m := re.search(r"n?q_(\w+) matches 0 if score \S+ \S+\.f_\1_1 matches 0 if entity @s\[x=([\d.-]+),y=([\d.-]+),z=([\d.-]+),distance=\.\.[\d.]+\] run", line))), None)
        if found:
            self.teleport(*map(float, found.groups()[1:]))
            self.say(self.until(lambda: (self.score(f"n_{found[1]}") or 0) >= 1, 4), f"walking to a hidden thing counts for the quest {found[1]}")
        foe = next((m for line in player if (m := re.search(r"if entity @s\[x=([\d.-]+),y=([\d.-]+),z=([\d.-]+),distance=\.\.\d+\] unless entity @e\[tag=(\w+_foe_(\w+)),", line))), None)
        if foe:
            if go := next((code for code, target in self.codes().items() if target.endswith(f":quest/fight_{foe[5]}")), None):      # some enemies wait until he asks for the fight
                self.press(go)
                time.sleep(.5)
            self.teleport(*map(float, foe.groups()[:3]))
            tag = foe[4]
            here = self.until(lambda: "passed" in self.at(f"execute if entity @e[tag={tag}]").lower(), 4)
            self.at(f"kill @e[tag={tag}]")
            self.say(here, f"the enemies of the quest {foe[5]} appear")

    def at(self, line: str) -> str:
        """The console speaks for the overworld; the map of a project with a land is another one."""
        return self.rcon.run(f"execute in {mckit_land.dimension(self.project)} run {line}" if self.land else line)

    def teleport(self, x: float, y: float, z: float) -> None:
        self.at(f"tp {NAME} {x} {y} {z}")
        self.until(lambda: self.near((x, y, z), 1), 3)

    def figure(self) -> None:
        """A click on the figure that has something to say. On newer versions this hangs on a condition that can fail silently."""
        info = self.parts.get("map", {}).get("result", {})
        for name in info.get("npcs", []):
            tag = f"{self.ns}_npc_{slug(name)}"
            if spot := info.get("marks", {}).get(f"npc_{slug(name)}"):      # only near a player the ground is there, and with it the figure
                self.teleport(spot[0] + 1.5, spot[1], spot[2])
            self.until(lambda: "entity data" in self.at(f"data get entity @e[tag={tag},limit=1] UUID"), 10)
            self.at(f"execute at @e[tag={tag},limit=1] run tp {NAME} ~1.5 ~ ~")
            numbers = ""

            def seen() -> bool:
                nonlocal numbers
                numbers = self.at(f"data get entity @e[tag={tag},limit=1] UUID")
                parts = re.search(r"\[I; ([\d, -]+)\]", numbers)
                self.box = uuid.UUID(bytes=struct.pack(">4i", *map(int, parts[1].split(",")))) if parts else None
                return self.box in self.guest.entities
            there = self.until(seen, 5)
            since = len(self.guest.seen)
            if there:
                self.guest.interact(self.guest.entities[self.box])
            self.say(there and self.until(lambda: self.shown(since, "dialog"), 4), f"a click on {name} opens the talk", "" if there else "the figure is not there")
            if there and f"npc/{slug(name)}/hit" in self.functions:
                since = len(self.guest.seen)
                self.guest.attack(self.guest.entities[self.box])
                self.say(self.until(lambda: self.shown(since, "chat"), 4), f"{name} says something when he is hit")
            return

    def gate(self) -> None:
        """The first gate that leads somewhere on this server; without one the first that says it is not open."""
        ways = {"land": 0, "place": 1, "open": 2}
        known = sorted((g for g in self.gates if g["kind"] in ways), key=lambda g: ways[g["kind"]])
        if not known:
            return
        g = known[0]
        x, y, z, dx, _, dz = g["box"]
        since, start = len(self.guest.seen), (x + dx / 2, y, z + dz / 2)
        self.at(f"tp {NAME} {start[0]:.2f} {start[1]:.2f} {start[2]:.2f}")
        if g["kind"] == "open":
            self.say(self.until(lambda: self.shown(since, "chat"), 4), f"the gate {g['label']} says that it is not open yet")
        elif g["kind"] == "place":
            self.say(self.until(lambda: self.near(g["at"], 2), 4), f"the gate {g['label']} leads to {g['target']}", f"he stands at {self.where()}")
        else:
            there = self.until(lambda: self.data("Dimension") == mckit_land.LAND and self.data("playerGameType") == "0", 25)
            self.say(there, f"the gate {g['label']} leads into the survival land, in survival mode", f"{self.data('Dimension')}, mode {self.data('playerGameType')}")

    def death(self) -> None:
        if not self.arrival():
            return
        self.rcon.run(f"clear {NAME}")
        before = self.guest.respawns
        self.rcon.run(f"kill {NAME}")
        back = self.until(lambda: self.guest.respawns > before and self.guest.arrived, SLOW + 10)
        if back:
            self.until(lambda: self.near(self.arrival()), 3)
            time.sleep(.6)
        good, wrong = self.at_home()
        self.say(back and good, f"after {SLOW} seconds on the death screen he comes back to the arrival point", wrong)


def evening(project: Project, state: dict, rcon, port: int, version: str, patience: float = 1) -> list[tuple[bool, str]]:
    """The whole list. A player who does not get in is one failed check, no crash."""
    try:
        return Evening(project, state, rcon, port, version, patience).run()
    except (OSError, ValueError) as error:
        return [(False, f"a new player gets in: {error}")]


def forget(world: Path, rcon=None) -> None:
    """Takes him out of the scores (while the server runs) or his files out of the world (when it is off): the next visit is a first one again."""
    if rcon:
        rcon.run(f"scoreboard players reset {NAME}")
        return
    number = str(proto.offline_player_uuid(NAME))
    for file in (f for place in ("players", "playerdata", "stats", "advancements") for f in (world / place).rglob(f"{number}.*")):
        file.unlink()
