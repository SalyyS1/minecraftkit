#!/usr/bin/env python3
"""A pack that loads is not a pack that works. This plays the finished packs of the website on official servers of several versions:
two pretended players kill each other, open a crate, sit down on a chair, watch a cutscene, take the daily gift, change the season.

    pack_plays_e2e.py --accept-eula [--mc 1.21.11,26.3,26.4.1] [--only kill,crate] [--json FILE]

Every play is one function below. It asks the server through commands and scoreboards whether the thing happened, and notes numbers
that have to be the same on every version. Not part of the normal tests: it downloads Mojang's servers and takes a minute per version.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import struct
import sys
import tempfile
import time
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "scripts"))
import mc_proto_client as proto  # noqa: E402
import mc_versions  # noqa: E402
import official_server  # noqa: E402
import pack_port  # noqa: E402
import test_player  # noqa: E402

DOWNLOADS = ROOT / "site" / "downloads"
# name of the play: download, and the place of the data pack in it ("" = the download itself, "x/" = a folder)
PACKS = {
    "kill": ("kill-effects.zip", "kill-effects-datapack.zip"),
    "hands": ("hands.zip", "hands-datapack.zip"),
    "xmas": ("christmas-furniture.zip", "christmas-furniture/christmas-furniture-data.zip"),
    "tour": ("cutscene.zip", "tour-datapack.zip"),
    "cutboss": ("cutscene.zip", "boss-datapack.zip"),
    "dunes": ("desert-pirate-pack.zip", "dunes-data.zip"),
    "seasons": ("four-seasons-pack.zip", "four-seasons-data.zip"),
    "spawns": ("four-seasons-spawns.zip", "four-seasons-spawns/datapack/four-seasons/"),
    "sky": ("sky.zip", "sky-datapack-en.zip"),
    "fields": ("sky.zip", "fields-datapack.zip"),
    "wild": ("wild.zip", "wild-datapack-en.zip"),
    "minimap": ("minimap-waypoints.zip", "minimap-waypoints/datapack/"),
    "wardrobe": ("wardrobe.zip", "wardrobe/datapack/"),
    "crypt": ("pixel-interface.zip", "crypt/crypt-data.zip"),
    "effects": ("server-effects.zip", "server-effects-demo.zip"),
    "shaders": ("four-seasons-shaders.zip", "season-shaders-demo.zip"),
    "khaz": ("khaz-tharn.zip", "khaz-tharn/datapack/khaz-tharn/"),
    "station": ("dialog-themes.zip", "station/station-datapack.zip"),
    "dialogs": ("four-seasons-dialogs.zip", ""),
}
APART = {"dialogs"}                                                     # shares the name "seasons" with other packs: gets a server of its own


def data_pack(name: str) -> dict[str, bytes]:
    download, inside = PACKS[name]
    with zipfile.ZipFile(DOWNLOADS / download) as z:
        if inside.endswith("/"):
            return {n[len(inside):]: z.read(n) for n in z.namelist() if n.startswith(inside) and not n.endswith("/")}
        body = z.read(inside) if inside else (DOWNLOADS / download).read_bytes()
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        return {n: z.read(n) for n in z.namelist() if not n.endswith("/")}


class Actor(test_player.Player):
    """The light player, who also knows which entities stand around him and has a left button for weapons with a piercing hit."""

    def __init__(self, *args, **more):
        self.near: dict[uuid.UUID, int] = {}
        self.told = False
        super().__init__(*args, **more)

    def on_boss_event(self, data: bytes) -> None:
        action, at = proto.decode_varint(data[16:])
        if action in (0, 3):                                            # a new bar, a new name
            self.note("boss bar", " ".join(proto.nbt_strings(data[16 + at:])))

    def on_add_entity(self, data: bytes) -> None:
        number, at = proto.decode_varint(data)
        self.near[uuid.UUID(bytes=data[at:at + 16])] = number

    def send(self, packet: str, payload: bytes = b"") -> None:
        """Since 26.3 a server throws out who tells his place twice within one tick."""
        if packet == "client_tick_end":
            self.told = False
        elif packet.startswith("move_player") and self.packets["protocol"] >= 777:
            if self.told:
                return
            self.told = True
        super().send(packet, payload)

    def hand(self, action: str) -> None:
        """What the hand does goes over the line as a number, and the numbers moved twice: 5 let the button go up to 26.2 and throws the item away since."""
        since = mc_versions.order(self.version)
        names = ["begin", *(["turn"] if since >= mc_versions.order("26.3") else []), "stop", "done", "drop all", "drop", "let go", *(["cancel"] if since >= mc_versions.order("26.4") else []), "swap", "stab"]
        self.clicks += 1
        self.send("player_action", bytes([names.index(action)]) + test_player.block(0, 0, 0) + b"\x00" + proto.encode_varint(self.clicks))

    def let_go(self) -> None:
        """The right button comes up."""
        self.hand("let go")

    def come_back(self) -> None:
        """The button on the death screen."""
        self.send("client_command", b"\x00")

    def stab(self) -> None:
        self.hand("stab")
        self.punch()


class Stage:
    """The server and two players on it. Every question is a command."""

    def __init__(self, server, crowd, lan: Actor, mai: Actor):
        self.server, self.crowd, self.lan, self.mai = server, crowd, lan, mai
        self.facts: dict[str, object] = {}
        self.failed: list[str] = []
        self.name = ""

    def run(self, line: str) -> str:
        return self.server.run(line)

    def sure(self, what: str, happened) -> None:
        self.facts[f"{self.name}: {what}"] = bool(happened)
        if not happened:
            self.failed.append(f"{self.name}: {what}")

    def note(self, what: str, value) -> None:
        self.facts[f"{self.name}: {what}"] = value

    def score(self, who: str, objective: str) -> int | None:
        found = re.search(r" has (-?\d+) \[", self.run(f"scoreboard players get {who} {objective}"))
        return int(found[1]) if found else None

    def count(self, selector: str) -> int:
        found = re.search(r"[Cc]ount: (\d+)", self.run(f"execute if entity {selector}"))
        return int(found[1]) if found else 0

    def has(self, who: str, item: str) -> int:
        found = re.search(r"Found (\d+)", self.run(f"clear {who} {item} 0"))
        return int(found[1]) if found else 0

    def data(self, selector: str, path: str) -> str:
        return self.run(f"data get entity {selector} {path}").partition("data: ")[2]

    def now(self) -> int:
        """The age of the world in ticks."""
        return int(re.search(r"(\d+)", self.run("time query gametime"))[1])

    def until(self, check, seconds: float = 6) -> bool:
        """Waits in the time of the world: on a busy computer a second of the game takes longer than one of the clock."""
        end, last = self.now() + seconds * 20, time.monotonic() + 40 * seconds
        while True:
            if check():
                return True
            if self.now() >= end or time.monotonic() > last:
                return bool(check())
            time.sleep(.04)

    def wait(self, ticks: int) -> None:
        self.until(lambda: False, ticks / 20)

    def shown(self, player: Actor, what: str, words: str = "", seconds: float = 5) -> bool:
        """Did this player get to see it?"""
        return self.until(lambda: any(what == kind and re.search(words, text, re.I) for _, kind, text in player.seen), seconds)

    def forward(self, ticks: int) -> None:
        """The next ticks as fast as this computer can."""
        goal = self.now() + ticks
        self.run(f"tick sprint {ticks}t")
        last = time.monotonic() + 240
        while self.now() < goal and time.monotonic() < last:
            time.sleep(.04)

    def number(self, player: Actor, selector: str) -> int | None:
        """The number under which this player knows an entity."""
        parts = re.findall(r"-?\d+", self.run(f"data get entity {selector} UUID").partition("[I;")[2])
        if len(parts) != 4:
            return None
        who = uuid.UUID(bytes=struct.pack(">4i", *map(int, parts)))
        self.until(lambda: who in player.near, 3)
        return player.near.get(who)

    def fresh(self) -> None:
        """Both players at their places, healthy, with empty hands, and nothing else in the world."""
        for player in (self.lan, self.mai):
            if player.over:
                raise RuntimeError(f"{player.name} is gone: {player.over}")
        for player in (self.lan, self.mai):
            if player.dead:
                player.come_back()
                self.until(lambda: not player.dead)                     # noqa: B023
        self.lan.let_go()
        for line in ("ride Lan dismount", "ride Mai dismount", "kill @e[type=!player]", "kill @e[type=item]", *(f"{line}" for name in ("Lan", "Mai") for line in (f"gamemode survival {name}", f"clear {name}", f"effect clear {name}", f"effect give {name} instant_health 1 5 true")), "time set 6000",
                     "execute in minecraft:overworld run tp Lan 0.5 -60 0.5 0 0", "execute in minecraft:overworld run tp Mai 2.5 -60 0.5 90 0"):
            self.run(line)
        self.lan.sneak(False)
        self.lan.slot(0)
        self.wait(8)
        self.lan.seen.clear()
        self.mai.seen.clear()


# ================================================================ the plays
def kill(s: Stage) -> None:
    """Kill effects: chosen with a trigger, started by a real kill, gone by itself."""
    s.lan.command("trigger kill_effect")
    s.sure("the menu opens", s.until(lambda: any(k == "dialog" for _, k, _ in s.lan.seen)))
    s.lan.command("trigger kill_effect set 1")
    s.sure("the choice is kept", s.until(lambda: s.score("Lan", "kill_effect.pick") == 1))
    s.run("item replace entity Lan weapon.mainhand with netherite_sword")
    s.run("effect give Lan strength 60 40 true")
    s.run("tp Mai 0.5 -60 2.5 180 0")
    s.wait(6)
    s.lan.attack(s.mai.entity)
    s.sure("a kill starts the scene", s.until(lambda: s.count("@e[type=item_display,tag=kill_effect.root]") == 1))
    s.sure("somebody died", s.until(lambda: s.mai.dead, 2))
    s.sure("the fallen player lies in it", s.until(lambda: s.count("@e[type=mannequin,tag=kill_effect.victim]") == 1, 2))
    s.note("displays in it", s.count("@e[type=item_display,tag=kill_effect]"))
    s.forward(400)
    s.sure("it takes itself away", s.until(lambda: s.count("@e[tag=kill_effect]") == 0))
    for name in ("shark", "gate", "lotus", "void", "sword", "cat"):
        s.run(f"execute positioned 6 -60 6 rotated 0 0 run function kill_effect:play/{name}")
        s.forward(40)
        s.note(f"{name} after two seconds", s.count("@e[type=item_display,tag=kill_effect]"))
        s.forward(300)
        s.sure(f"{name} ends", s.until(lambda: s.count("@e[tag=kill_effect]") == 0))
    s.run("function kill_effect:mobs/on")
    s.run("tp Mai 5.5 -60 0.5")
    s.run("item replace entity Lan weapon.mainhand with netherite_sword")
    s.run("effect give Lan strength 60 40 true")
    s.run("summon zombie 0.5 -60 3 {NoAI:1b,Silent:1b}")
    s.wait(6)
    s.lan.attack(s.number(s.lan, "@e[type=zombie,limit=1]"))
    s.sure("a killed monster starts one too", s.until(lambda: s.count("@e[type=item_display,tag=kill_effect.root]") == 1))
    s.run("function kill_effect:mobs/off")
    s.run("function kill_effect:stop_all")
    s.sure("stop_all clears", s.count("@e[tag=kill_effect]") == 0)


def hands(s: Stage) -> None:
    """First person weapons: the shot goes off, hits, uses up a round; the left button reloads. And a crate: key, show, prize."""
    s.run("execute as Lan at @s run function hands:give/pistol")
    s.sure("the pistol is drawn", s.until(lambda: s.score("Lan", "hands.weapon") == 1))
    s.forward(60)
    s.run("summon husk 0.5 -60 6 {NoAI:1b,Silent:1b}")
    s.lan.stab()
    s.until(lambda: (s.score("Lan", "hands.ammo") or 0) > 0, 1)
    s.forward(80)
    rounds, health = s.score("Lan", "hands.ammo"), s.data("@e[type=husk,limit=1]", "Health")
    s.sure("the left button loads it", (rounds or 0) > 0)
    s.note("rounds", rounds)
    s.run("tp Lan 0.5 -60 0.5 0 0")
    s.wait(6)
    s.lan.use()
    s.sure("a shot uses up a round", s.until(lambda: s.score("Lan", "hands.ammo") == (rounds or 0) - 1))
    s.sure("the target is hurt", s.until(lambda: s.data("@e[type=husk,limit=1]", "Health") != health, 3))
    s.note("health of the target", s.data("@e[type=husk,limit=1]", "Health"))
    s.sure("the mark of a hit is shown", s.shown(s.lan, "subtitle", "a", 2))
    # the crate
    s.fresh()
    s.run("execute positioned 0.5 -60 3.5 rotated 180 0 run function crate:place/pier")
    box = "@e[type=interaction,tag=crate.station,limit=1]"
    s.sure("the crate stands", s.count("@e[type=interaction,tag=crate.station]") == 1)
    s.lan.interact(s.number(s.lan, box))
    s.sure("without a key it says so", s.shown(s.lan, "action bar", "key", 4))
    s.lan.attack(s.number(s.lan, box))
    s.sure("the left button shows the chances", s.shown(s.lan, "dialog", "chances", 4))
    s.run("execute as Lan run function crate:key/pier")
    s.lan.interact(s.number(s.lan, box))
    s.sure("the key is taken and a prize is owed", s.until(lambda: (s.score("Lan", "crate.owed") or 0) >= 8) and s.has("Lan", "stick") == 0)
    s.sure("the show runs", s.until(lambda: s.count("@e[type=item_display,tag=crate.root]") == 1))
    s.forward(300)
    s.sure("the prize is paid", s.until(lambda: s.score("Lan", "crate.owed") == 0) and s.has("Lan", "cooked_cod") + s.has("Lan", "nautilus_shell") + s.has("Lan", "trident") > 0)
    s.sure("the show is over", s.until(lambda: s.count("@e[type=item_display,tag=crate.root]") == 0))


def xmas(s: Stage) -> None:
    """Christmas furniture: put down by hand, used by a click, picked up with two blows."""
    s.run("function xmas:admin/unlock")
    s.run("execute as Lan run loot give @s loot xmas:lamp")
    s.sure("the piece is in the bag", s.has("Lan", "item_frame[custom_data~{xmas:\"lamp\"}]") == 1)
    s.run("tp Lan 0.5 -60 0.5 0 60")
    s.wait(6)
    s.lan.use_on(0, -61, 2, 1)
    s.sure("putting it down makes a lamp", s.until(lambda: s.count("@e[type=item_display,tag=xmas.lamp.main]") == 1))
    touch, lamp = "@e[type=interaction,tag=xmas.touch,limit=1]", "@e[type=item_display,tag=xmas.lamp.main,limit=1]"
    before = s.score(lamp, "xmas.on")
    s.lan.interact(s.number(s.lan, touch))
    s.sure("a click switches it", s.until(lambda: s.score(lamp, "xmas.on") != before))
    s.note("light", (before, s.score(lamp, "xmas.on")))
    s.lan.attack(s.number(s.lan, touch))
    s.sure("one blow asks for a second", s.shown(s.lan, "action bar", "once more", 3))
    s.lan.attack(s.number(s.lan, touch))
    s.sure("two blows take it down", s.until(lambda: s.count("@e[tag=xmas.lamp.main]") == 0))
    s.sure("it comes back as an item", s.until(lambda: s.has("Lan", "item_frame[custom_data~{xmas:\"lamp\"}]") + s.count("@e[type=item,nbt={Item:{id:\"minecraft:item_frame\"}}]") == 1, 3))
    s.fresh()
    s.run("execute positioned 0.5 -60 2.5 rotated 180 0 run function xmas:set/chair")
    s.lan.interact(s.number(s.lan, touch))
    s.sure("the chair can be sat on", s.until(lambda: "minecraft:item_display" in s.data("Lan", "RootVehicle.Entity.id")))
    s.run("ride Lan dismount")
    for piece in ("tree", "fireplace", "sleigh", "presents", "globe", "train", "wreath", "table", "nutcracker", "advent"):
        s.run("kill @e[tag=xmas]")
        s.run(f"execute positioned 0.5 -60 3.5 rotated 180 0 run function xmas:set/{piece}")
        if s.count("@e[type=interaction,tag=xmas.touch]"):
            s.lan.interact(s.number(s.lan, touch))
        s.wait(3)
        s.forward(20)
        s.note(f"{piece}: pieces, scores", (s.count("@e[tag=xmas]"), s.score(f"@e[type=item_display,tag=xmas.{piece}.main,limit=1]", "xmas.on"), s.score(f"@e[type=item_display,tag=xmas.{piece}.main,limit=1]", "xmas.c")))


def tour(s: Stage) -> None:
    """A cutscene in another world: asked for with a trigger, skipped by sneaking, and once to the end."""
    s.lan.command("trigger welcome")
    s.sure("the scene takes the player", s.until(lambda: s.count("@a[name=Lan,tag=tour.in,gamemode=spectator]") == 1))
    s.sure("it plays in its own world", s.until(lambda: "seasons:spring" in s.data("Lan", "Dimension"), 12))
    s.sure("the scene moves on", s.until(lambda: (s.score("#time", "tour") or 0) > 15, 25))
    s.lan.sneak()
    s.sure("sneaking ends it", s.until(lambda: s.count("@a[name=Lan,tag=tour.in]") == 0))
    s.lan.sneak(False)
    s.sure("set down at the spawn, in his old mode", s.until(lambda: "seasons:spring" in s.data("Lan", "Dimension") and s.data("Lan", "playerGameType") == "0"))
    s.forward(30)
    s.lan.command("trigger welcome")
    s.until(lambda: (s.score("#time", "tour") or 0) > 5, 25)
    s.forward(700)
    s.sure("it ends by itself", s.until(lambda: s.count("@a[name=Lan,tag=!tour.in,gamemode=survival]") == 1, 20))
    s.sure("nothing of it stays", s.until(lambda: s.count("@e[tag=tour.thing]") == 0))


def cutboss(s: Stage) -> None:
    """The entrance of a boss, with animated actors, for everybody who stands there."""
    s.run("execute as Lan at @s run function boss:play/crescent_horn")
    s.sure("the scene takes the player", s.until(lambda: s.count("@a[name=Lan,tag=boss.in,gamemode=spectator]") == 1))
    s.until(lambda: (s.score("#time", "boss") or 0) > 40, 25)
    s.sure("the boss is there", s.count("@e[type=item_display,tag=boss_m.root]") >= 1)
    s.forward(600)
    s.sure("back in the old mode", s.until(lambda: s.count("@a[name=Lan,tag=!boss.in,gamemode=survival]") == 1, 20))


def armed(s: Stage, space: str, weapon: str, hold: int = 0) -> None:
    """A weapon with an effect: a hit starts it, and so does the held right button."""
    s.fresh()
    s.run(f"execute as Lan at @s run function {space}:give/{weapon}")
    s.run("summon husk 0.5 -60 2.5 {NoAI:1b,Silent:1b,Health:20f}")
    before = s.count("@e[type=item_display]")
    s.lan.attack(s.number(s.lan, "@e[type=husk,limit=1]"))
    s.sure(f"{weapon}: a hit starts the effect", s.until(lambda: s.count("@e[type=item_display]") > before, 3))
    s.forward(80)
    s.sure(f"{weapon}: the effect ends", s.until(lambda: s.count("@e[type=item_display]") == 0, 3))
    if hold:
        s.lan.use()
        s.forward(hold)
        s.sure(f"{weapon}: holding the button starts it too", s.until(lambda: s.count("@e[type=item_display]") > 0, 3))
        s.forward(80)


def dunes(s: Stage) -> None:
    """A weapon pack: effects on a hit, armour, shop windows, HUD."""
    armed(s, "dunes", "dune_reaver", 22)
    armed(s, "dunes", "boarding_axe")
    s.fresh()
    s.run("execute as Lan run function dunes:wear/corsair")
    s.note("armour", s.data("Lan", "equipment.head.components.\"minecraft:trim\"") + s.data("Lan", "equipment.chest.components.\"minecraft:item_model\""))
    s.run("execute positioned 0 -60 2 run function dunes:menu/bazaar")
    s.lan.use_on(0, -60, 2)
    s.sure("the shop opens with its title", s.shown(s.lan, "window", "Bazaar", 4))
    s.lan.close_window()
    s.run("execute as Lan run function dunes:hud/show")
    s.run("scoreboard players set Lan gold 128")
    s.forward(10)
    s.sure("the HUD draws", s.count("@a[name=Lan,tag=dunes.hud]") == 1 or "dunes:hud" in s.run("bossbar list"))
    s.run("execute as Lan run function dunes:hud/hide")
    s.run("setblock 0 -60 2 air")
    s.run("setblock -1 -60 2 air")


def seasons(s: Stage) -> None:
    """Four seasons: weapons, the advancements of the year, the lantern that turns the season, planters, food."""
    armed(s, "seasons", "ember_greatsword", 22)
    won = lambda name: s.count(f"@a[name=Lan,advancements={{seasons:year/{name}=true}}]") == 1      # noqa: E731
    s.sure("somebody new gets the recipes", won("root"))
    winter = tuple(f"winter_{piece}" for piece in ("helmet", "chestplate", "leggings", "boots"))
    for items, prize in ((("spring_key",), "spring_key"), (("autumn_axe",), "autumn_weapon"), (winter, "winter_armour")):
        s.fresh()
        s.run(f"advancement revoke Lan only seasons:year/{prize}")
        for item in items:
            s.run(f"loot give Lan loot seasons:item/{item}")
        s.sure(f"{prize} in the bag counts", s.until(lambda: won(prize)))      # noqa: B023
    s.fresh()
    s.run("advancement revoke Lan only seasons:year/turn")
    s.run("loot give Lan loot seasons:item/season_lantern")
    season = lambda: s.data("Lan", "SelectedItem.components.\"minecraft:custom_model_data\".strings[0]")      # noqa: E731
    for wanted in ("summer", "autumn"):
        s.lan.use()
        s.forward(60)
        s.sure(f"the lantern turns to {wanted}", s.until(lambda: wanted in season(), 3))      # noqa: B023
        s.lan.let_go()
        s.forward(10)
    s.fresh()
    s.run("advancement revoke Lan only seasons:year/courses")
    s.run("effect give Lan hunger 2 200 true")
    s.forward(45)
    s.run("loot give Lan loot seasons:item/sakura_mochi")
    s.lan.use()
    s.forward(50)
    s.sure("eating counts", s.until(lambda: "sakura" in s.run("advancement test Lan seasons:year/courses sakura_mochi") or s.has("Lan", "cookie") == 0, 3))
    s.fresh()
    s.run("loot give Lan loot seasons:item/spring_planter")
    s.run("tp Lan 0.5 -60 0.5 0 60")
    s.wait(6)
    s.lan.use_on(0, -61, 2, 1)
    s.sure("a planter can be put down", s.until(lambda: s.count("@e[type=interaction,tag=seasons.planter]") == 1))
    s.lan.attack(s.number(s.lan, "@e[type=interaction,tag=seasons.planter,limit=1]"))
    s.sure("and picked up again", s.until(lambda: s.count("@e[type=interaction,tag=seasons.planter]") == 0))
    s.fresh()
    s.run("execute as Lan at @s run function seasons:status/show")
    s.forward(10)
    s.note("bars", len(re.findall(r"seasons", s.run("bossbar list"))))
    s.run("execute as Lan at @s run function seasons:status/hide")


def spawns(s: Stage) -> None:
    """Four worlds of their own."""
    for season in ("spring", "summer", "autumn", "winter"):
        s.run(f"execute as Lan run function seasons:{season}")
        s.sure(f"the way to {season}", s.until(lambda: f"seasons:{season}" in s.data("Lan", "Dimension"), 8))
        s.note(f"{season}: biome is its own", s.run(f"execute at Lan if biome ~ ~ ~ seasons:{season}"))


def sky(s: Stage) -> None:
    """The living sky: a mood is a place in a long day that the clock has to reach, and it stays over the days."""
    day = lambda: s.score("#day", "sky.sky")                            # noqa: E731
    s.run("function sky:now/clear_day")
    s.forward(10)
    s.note("clear day", (day(), s.score("#mood", "sky.sky")))
    for mood, number in (("aurora_winter", 4), ("moon_festival", 5), ("monsoon", 2)):
        s.run(f"function sky:now/{mood}")
        s.forward(10)
        s.sure(f"{mood} is there", s.until(lambda: s.score("#mood", "sky.sky") == number, 3))
        s.note(f"{mood}: day of the long clock", day())
        s.sure(f"{mood}: the clock stands where the picture is", day() == s.score("#want", "sky.sky"))
    s.run("function sky:hour/midnight")
    s.forward(700)
    s.sure("midnight comes", s.until(lambda: abs((s.score("#t", "sky.sky") or 0) - 18000) < 1200, 5))
    s.run("function sky:mood/jade_morning")
    s.forward(400)
    s.sure("a mood fades over", s.until(lambda: s.score("#mood", "sky.sky") == 1, 5))
    s.run("function sky:now/clear_day")
    s.run("function sky:clock/game")


def fields(s: Stage) -> None:
    """A biome painted over an area, and taken away again."""
    there = "execute in minecraft:overworld positioned 20 60 0 if biome ~ ~ ~ fields:moon_festival_2030"
    s.run("function fields:area/festival/on")
    s.sure("the area has its light", s.until(lambda: "passed" in s.run(there), 40))
    s.run("function fields:area/festival/off")
    s.sure("and loses it", s.until(lambda: "passed" not in s.run(there), 40))


def wild(s: Stage) -> None:
    """Places in the land: they can be set, hold loot, greet whoever finds them, and their levers open a door."""
    for name, x in (("river_shrine", 400), ("watchtower", 800), ("traders_camp", 1200)):
        s.run(f"execute in minecraft:overworld run forceload add {x - 64} -64 {x + 64} 64")
        s.run(f"execute in minecraft:overworld run tp Lan {x} 10 0")
        s.until(lambda: "passed" in s.run(f"execute in minecraft:overworld if loaded {x} 0 0"), 15)      # noqa: B023
        # In a flat world the land lies too deep for "place structure", so the pieces are set directly.
        s.sure(f"{name} can be set", "Generated" in s.run(f"execute in minecraft:overworld positioned {x} 0 0 run place jigsaw wild:{name}/start wild:anchor 5"))
        s.forward(5)
        s.note(f"{name}: things in it", s.count(f"@e[type=!player,x={x},y=0,z=0,distance=..90]"))
        s.run(f"execute in minecraft:overworld run forceload remove {x - 64} -64 {x + 64} 64")
    s.run("execute in minecraft:overworld run tp Lan 0.5 -60 0.5")
    for table in ("dig/shrine_dig", "chests/shrine_room", "chests/tower_top", "chests/camp"):
        s.sure(f"loot of {table}", "Dropped" in s.run(f"loot spawn 5 -60 5 loot wild:{table}"))


def minimap(s: Stage) -> None:
    """Map and pins on the screen, made of boss bars and marks."""
    s.run("execute in seasons:spring run tp Lan 0.5 60 0.5")
    s.wait(10)
    s.run("execute as Lan at @s run function hudmap:show")
    s.forward(20)
    s.lan.command("trigger hudmap.do set 6")
    s.sure("the menu opens", s.shown(s.lan, "dialog", "", 4))
    name = s.run("bossbar get hudmap:map_1 players") + s.run("data get storage hudmap:v")
    s.sure("the map is sent", "Lan" in name)
    s.lan.command("trigger hudmap.do set 10")
    s.sure("a way can be chosen", s.until(lambda: (s.score("Lan", "hudmap.way") or 0) > 0, 3))
    s.note("score names", s.run("scoreboard players list Lan").count("hudmap"))


def wardrobe(s: Stage) -> None:
    """The wardrobe: pages with a player's own figure, made with macros from his profile."""
    s.run("execute as Lan at @s run function wardrobe:open")
    s.sure("the wardrobe opens", s.shown(s.lan, "dialog", "", 5))
    for page in ("skin", "hat", "cape"):
        s.lan.seen.clear()
        s.run(f"execute as Lan at @s run function wardrobe:page/{page}")
        s.forward(3)
    s.run("execute as Lan at @s run function wardrobe:armour")
    s.note("in armour", s.data("Lan", "equipment.head.id"))
    s.run("execute as Lan run function wardrobe:armour_off")
    s.run("execute as Lan run function wardrobe:close")


def crypt(s: Stage) -> None:
    """Windows drawn in a skin: every page comes up, the boss bar and the HUD too."""
    for page in ("hero", "home", "shop", "quests", "skills", "daily", "settings", "profile", "places", "talk"):
        s.lan.seen.clear()
        s.run(f"execute as Lan at @s run function crypt:show/{page}")
        s.note(f"page {page}", sorted({k for _, k, _ in s.lan.seen if k in ("dialog", "window")}) if s.until(lambda: any(k in ("dialog", "window") for _, k, _ in s.lan.seen), 1.5) else [])
        s.lan.close_window()
    s.run("execute as Lan at @s run function crypt:show/hud")
    s.run("execute as Lan at @s run function crypt:show/boss")
    s.forward(10)
    s.note("bars", len(re.findall(r"crypt", s.run("bossbar list"))))


def effects(s: Stage) -> None:
    """Drawn effects: letters, screen corners, things in the world. The pictures are the work of the resource pack; the marks that carry them have to be there."""
    names = sorted(m[1] for n in data_pack("effects") if (m := re.fullmatch(r"data/seasons/function/fx/world/([a-z0-9_]+)\.mcfunction", n)))
    seen = {}
    for name in names:
        s.run(f"execute as Lan at @s positioned ~ ~ ~4 run function seasons:fx/world/{name}")
        seen[name] = s.count("@e[type=!player,type=!item]")
        s.run("kill @e[type=!player]")
    s.note("carriers per effect", seen)
    for name in ("frost", "blood", "vignette"):
        s.lan.seen.clear()
        s.run(f"execute as Lan at @s run function seasons:fx/overlay/{name}")
        s.forward(2)
        s.note(f"overlay {name}", sorted({k for _, k, _ in s.lan.seen if k in ("title", "subtitle", "action bar")}))


def shaders(s: Stage) -> None:
    """The four rooms that show the skies."""
    for season in ("spring", "winter"):
        s.run(f"execute as Lan at @s run function seasons:shader/{season}")
        s.sure(f"the room of {season}", s.until(lambda: "seasons:" in s.data("Lan", "Dimension"), 6))


def khaz(s: Stage) -> None:
    """Khaz Tharn: one function that goes there."""
    s.note("answer", bool(s.run("execute as Lan at @s run function khaz_tharn:" + next(m[1] for n in data_pack("khaz") if (m := re.fullmatch(r"data/khaz_tharn/function/(.+)\.mcfunction", n))))))


def station(s: Stage) -> None:
    """A dialog theme: opened by a trigger, a button leads to the next page, the text writes itself."""
    s.lan.command("trigger station.ui set 2")
    s.sure("the page opens", s.shown(s.lan, "dialog", "", 5))
    s.lan.seen.clear()
    for number in (1, 2, 3):
        s.lan.command(f"trigger station.ui set {number}")
        s.wait(4)
    s.forward(40)
    s.note("answers to three buttons", min(3, sum(k in ("dialog", "dialog closed") for _, k, _ in s.lan.seen)))


def dialogs(s: Stage) -> None:
    """The talking people of the four seasons: a click, a gift a day, the shop, the way to an island."""
    s.run("execute as Lan at @s run function seasons:admin/reset") if "seasons:admin/reset" in s.names else None
    s.run("scoreboard players set Lan seasons.petals 100")
    gifts = lambda: s.score("Lan", "seasons.gifts") or 0                # noqa: E731
    was = gifts()
    s.run("execute as Lan at @s run function seasons:daily/claim")
    s.sure("the gift of the day is given", s.until(lambda: gifts() == was + 1))
    s.run("execute as Lan at @s run function seasons:daily/claim")
    s.wait(4)
    s.sure("not twice on one day", gifts() == was + 1)
    s.run("time add 24000")
    s.run("execute as Lan at @s run function seasons:daily/claim")
    s.sure("again on the next day", s.until(lambda: gifts() == was + 2))
    petals = s.score("Lan", "seasons.petals")
    s.run("execute as Lan at @s run function seasons:shop/buy {ware:4,price:30}")
    s.sure("the shop takes the price and hands the ware over", s.until(lambda: s.score("Lan", "seasons.petals") == (petals or 0) - 30 and s.has("Lan", "spyglass") == 1))
    s.shown(s.lan, "dialog", "", 2)
    for who in ("mira", "rowan", "isolde", "koa"):
        s.fresh()
        s.run(f"execute positioned 0.5 -60 2.5 run summon interaction ~ ~ ~ {{Tags:[\"seasons.npc_{who}\"],width:1f,height:2f,response:1b}}")
        s.lan.interact(s.number(s.lan, "@e[type=interaction,limit=1]"))
        s.sure(f"{who} answers a click", s.shown(s.lan, "dialog", "", 5))


PLAYS = {f.__name__: f for f in (kill, hands, xmas, tour, cutboss, dunes, seasons, spawns, sky, fields, wild, minimap, wardrobe, crypt, effects, shaders, khaz, station, dialogs)}


# ================================================================ putting it on
def evening(version: str, names: list[str], folder: Path, *, start=None, between=None, after=None) -> tuple[dict, list[str], list[dict]]:
    """(facts, what failed, complaints of the server) of one version with these packs. between(stage) runs before each play, after(stage) at the end."""
    packs = []
    for name in names:
        out = data_pack(name)
        if not json.loads(out["pack.mcmeta"].decode("utf-8-sig")).get("overlays"):      # a download that was not translated yet
            out, _ = pack_port.bundle(out, "data")
        packs.append(folder / f"{name}.zip")
        pack_port.write(out, packs[-1])
    with (start or official_server.Official)(version, packs, properties={"generator-settings": "{}"}) as server:      # the usual flat world: grass to stand on
        if not server.start():
            return {}, [f"the server {version} does not start"], server.problems()
        crowd = test_player.Crowd(f"127.0.0.1:{server.port}", version)
        test_player_class, test_player.Player = test_player.Player, Actor
        test_player.JOIN_SECONDS = test_player.SILENCE_SECONDS = 240       # a busy computer
        try:
            lan, mai = crowd.join("Lan", 240), crowd.join("Mai", 240)
            stage = Stage(server, crowd, lan, mai)
            stage.names = {f"{m[1]}:{m[2]}" for name in names for n in data_pack(name) if (m := re.fullmatch(r"data/([^/]+)/function/(.+)\.mcfunction", n))}
            for line in ("gamerule spawn_mobs false", "gamerule advance_weather false", "gamerule immediate_respawn true", "difficulty normal", "scoreboard objectives add gold dummy", "scoreboard objectives add mana dummy"):
                stage.run(line)
            stage.wait(70)                                              # a newcomer cannot be hurt for three seconds
            for _ in range(4):                                          # the cutscene pack greets everybody once, one after the other
                if stage.count("@a[tag=mck.scene]"):
                    stage.forward(700)
            for name in names:
                if between:
                    between(stage)
                stage.name, began = name, time.monotonic()
                try:
                    stage.fresh()
                    PLAYS[name](stage)
                except (ValueError, TypeError, OSError, RuntimeError, AttributeError, StopIteration) as error:
                    stage.sure(f"the play ran to its end ({type(error).__name__}: {error})", False)
                print(f"  {version} {name}: {time.monotonic() - began:.1f} s", flush=True)
                shown = [text for _, kind, text in lan.seen if kind in ("boss bar", "action bar", "title", "subtitle")]
                stage.sure("no text in quotation marks", not any('"' in text for text in shown))      # since 26.1 the game puts them around text from a storage
                for player in ("Lan", "Mai"):                           # out of whatever is still going on
                    stage.run(f"gamemode survival {player}")
            if after:
                after(stage)
        finally:
            test_player.Player = test_player_class
            crowd.close()
        return stage.facts, stage.failed, server.problems()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mc", default="all")
    parser.add_argument("--only", default="", help=", ".join(PLAYS))
    parser.add_argument("--accept-eula", action="store_true")
    parser.add_argument("--json", type=Path)
    a = parser.parse_args()
    chosen = [n for n in PLAYS if not a.only or n in a.only.split(",")]
    official_server.agreed(a.accept_eula)
    all_facts, bad = {}, 0
    with tempfile.TemporaryDirectory() as folder:
        for version in official_server.wanted(a.mc):
            facts, failed = {}, []
            for group in ([n for n in chosen if n not in APART], [n for n in chosen if n in APART]):
                if group:
                    (Path(folder) / version).mkdir(exist_ok=True)
                    more, wrong, complaints = evening(version, group, Path(folder) / version)
                    facts |= more
                    failed += wrong + [f"the server says: {c['file']} {c['says'][:300]}" for c in complaints]
            all_facts[version] = facts
            print(f"{version}: {sum(v is True for v in facts.values())} things happened, {len(failed)} did not")
            for f in failed:
                print(f"  NOT  {f}")
            bad += len(failed)
    first = next(iter(all_facts))
    for version, facts in all_facts.items():
        for what in facts:
            if facts[what] != all_facts[first].get(what):
                bad += 1
                print(f"  {what}: {first} {all_facts[first].get(what)!r}, {version} {facts[what]!r}")
    if a.json:
        a.json.write_text(json.dumps(all_facts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
