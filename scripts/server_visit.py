#!/usr/bin/env python3
"""A light test newcomer visits a finished server, on a copy. People use it through server_setup.py:

    server_setup.py visit FOLDER                                      the usual tour: arrival, forbidden things, menu, island, shop
    server_setup.py visit FOLDER --do "/menu" --do "click Shop"       your own steps after the arrival

The server that people play on is only read. The copy gets offline mode, a port of its own, no whitelist, a quiet Geyser, less
memory, and listens on this computer alone; at the end it is stopped and deleted, also after an error.

The newcomer is scripts/test_player.py: no window, no gravity, no walking. He reads what the server sends, types, breaks a block and
clicks in chest windows by the name of the thing. How something looks, the forms of the game (dialogs), walking and falling need a
real client or the player with a mind of his own.
"""
from __future__ import annotations

import json
import re
import shutil
import signal
import time
from pathlib import Path

import server_arrival
import server_setup as setup
import server_upgrade as upgrade
import test_player
from server_setup import Stop, say

NOTE = "visit.json"                                                     # in the copy: made by this tool, so it may be deleted
AGAIN = ("cache", "libraries", "versions")                              # what Paper unpacked: with it the copy needs no internet
NAME = "KhachThu"
HEAP = 2048                                                             # enough for one visitor
STEPS = ("/COMMAND", "say TEXT", "click NAME or place", "close", "break [TIMES]", "wait SECONDS", "console LINE")
UNKNOWN = re.compile(r"unknown (?:or incomplete )?command|command\.unknown|lệnh không (?:tồn tại|xác định)", re.I)
HIDDEN = {"window closed"}


class Tour:
    """One newcomer on the running copy, and what he found."""

    def __init__(self, server: setup.Server, player: test_player.Player, plan: dict, tell=say):
        self.server, self.player, self.plan, self.tell, self.bad, self.block = server, player, plan, tell, [], None

    def ok(self, good: bool, text: str) -> bool:
        self.tell(f"  {'ok ' if good else 'BAD'} {text}")
        if not good:
            self.bad.append(text)
        return good

    def heard(self, since: int, seconds: float, until: str = "") -> list[tuple[str, str]]:
        """What the newcomer was told or shown since then. Ends early when something of the kind `until` came."""
        end = time.monotonic() + seconds
        while time.monotonic() < end and not self.player.over:
            if until and any(kind == until for _, kind, _ in self.player.seen[since:]):
                time.sleep(0.6)                                         # what belongs to it
                break
            time.sleep(0.1)
        out: list[tuple[str, str]] = []
        for _, kind, text in self.player.seen[since:]:
            if kind == "action bar":                                    # it changes all the time: the last one counts
                out = [x for x in out if x[0] != kind]
            if kind not in HIDDEN and (kind, text) not in out:
                out.append((kind, text))
        return out

    def show(self, found: list[tuple[str, str]], most: int = 14) -> None:
        for kind, text in found[:most]:
            self.tell(f"        {kind}: {' '.join(setup.COLOUR.sub('', text).split())[:220]}")
        if len(found) > most:
            self.tell(f"        and {len(found) - most} more")
        if self.player.window is not None and any(kind == "window" for kind, _ in found):
            there = {place: setup.COLOUR.sub("", name).strip() for place, name in self.player.buttons().items()}
            names, plain = [f"{name} ({place})" for place, name in there.items() if name], sum(not name for name in there.values())
            self.tell("        in it: " + (", ".join(names[:30]) or "nothing with a name") + (f", {plain} without a name" if plain else "") + (f". Not all could be read: {self.player.unread}" if self.player.unread else ""))

    def console(self, line: str, pattern: str = "", seconds: float = 5) -> re.Match | None:
        self.server.read()
        self.server.type(line)
        return self.server.wait(pattern, seconds) if pattern else None

    def world(self) -> str:
        found = self.console(f"data get entity {self.player.name} Dimension", r'entity data: "([\w:./-]+)"')
        return found[1] if found else "minecraft:overworld"

    def below(self) -> tuple[int, int, int]:
        x, y, z = self.player.place
        return int(x // 1), int((y - 0.01) // 1), int(z // 1)

    def is_air(self, world: str, at: tuple[int, int, int]) -> bool:
        found = self.console(f"execute in {world} if block {at[0]} {at[1]} {at[2]} minecraft:air", r"Test (passed|failed)")
        return bool(found) and found[1] == "passed"

    # ------------------------------------------------------------ steps
    def step(self, text: str) -> None:
        """One line of --do. What cannot be done is a BAD line, and the visit goes on."""
        word, _, rest = text.strip().partition(" ")
        player, since = self.player, len(self.player.seen)
        if player.over:
            return
        try:
            if text.startswith("/"):
                player.close_window()
                player.command(text)
                found = self.heard(since, 4)
                lost = [t for k, t in found if k == "chat" and UNKNOWN.search(t)]
                self.ok(not lost and bool(found), f"{text}" + (": the server does not know this command" if lost else "" if found else ": no answer at all"))
                self.show(found)
            elif word == "say":
                player.speak(rest)
                self.ok(True, f"says {rest!r}")
                self.show(self.heard(since, 2))
            elif word == "click":
                place = player.click(int(rest) if rest.strip().isdigit() else rest.strip())
                self.ok(True, f"clicks {rest!r}, place {place}")
                self.show(self.heard(since, 4))
            elif word == "close":
                player.close_window()
            elif word == "break":
                self.dig(int(rest or 1))
            elif word == "wait":
                time.sleep(min(float(rest or 1), 300))
                self.show(self.heard(since, 0))
            elif word == "console":
                self.server.read()
                before = len(self.server.lines)
                self.server.type(rest)
                time.sleep(1.5)
                self.server.read()
                self.ok(True, f"console: {rest}")
                for line in self.server.lines[before:][:8]:
                    self.tell(f"        {bare(line)[:220]}")
            else:
                raise ValueError(f"unknown step. Steps: {'; '.join(STEPS)}")
        except ValueError as error:
            self.ok(False, f"{text}: {error}")

    def dig(self, times: int) -> None:
        """Breaks the block of a OneBlock island, or the one under the feet."""
        since, at, world = len(self.player.seen), self.block or self.below(), self.world()
        for _ in range(times):
            self.player.dig(*at, seconds=2.5)
            time.sleep(0.6)
        found = self.heard(since, 1.5)
        if self.block:
            bar = next((t for k, t in reversed(found) if k == "action bar"), "")
            self.ok(bool(bar), f"breaks the block {times} times" + ("" if bar else ", and the bar does not count"))
        else:
            self.ok(True, f"digs at {' '.join(map(str, at))}: {'the block is gone' if self.is_air(world, at) else 'the block stays'}")
        self.show(found, 6)

    # ------------------------------------------------------------ the tour
    def arrival(self) -> None:
        found = self.heard(0, 5)
        self.ok(True, f"{self.player.name} is in the world, at {' '.join(f'{x:.0f}' for x in self.player.place)}, in {self.world().removeprefix('minecraft:')}")
        self.show(found)

    def forbidden(self) -> None:
        """What a stranger must not be able to do."""
        name, at, world, plan, since = self.player.name, self.below(), self.world(), self.plan, len(self.player.seen)
        if "worldguard" in plan.get("plugins", []) and not self.is_air(world, at):
            self.player.dig(*at, seconds=2.5)
            time.sleep(2)
            self.ok(not self.is_air(world, at), "he cannot break the ground where he arrives")
        mode = self.console(f"data get entity {name} playerGameType", r"entity data: (\d)")
        for line in ("/gamemode creative", f"/op {name}", f"/lp user {name} parent set admin", "/stop"):
            self.player.command(line)
            time.sleep(1.2)
        now = self.console(f"data get entity {name} playerGameType", r"entity data: (\d)")
        try:
            operators = [x.get("name") for x in json.loads((self.server.folder / "ops.json").read_text(encoding="utf-8"))]
        except (OSError, ValueError):
            operators = []
        self.ok(bool(mode and now and mode[1] == now[1]) and name not in operators and not self.player.over, "he cannot change his mode or his rank, nor stop the server")
        self.show(self.heard(since, 0))

    def island(self, command: str) -> None:
        since = len(self.player.seen)
        self.player.command(f"/{command}")
        until = time.monotonic() + 40
        while time.monotonic() < until and not self.player.over and self.world() in ("minecraft:overworld", ""):
            time.sleep(1)
        time.sleep(3)
        world = self.world()
        self.ok(world != "minecraft:overworld", f"/{command} brings him to his island" + f" in {world.removeprefix('minecraft:')}, at {' '.join(f'{x:.0f}' for x in self.player.place)}")
        self.show(self.heard(since, 0))
        if command == "ob" and world != "minecraft:overworld":
            self.beside(world)
            self.dig(3)
        if "challenges" in self.plan.get("plugins", []):
            self.step(f"/{command} challenges")

    def beside(self, world: str) -> None:
        """He has no gravity: on the block itself he would hang in the air as soon as it breaks. So he gets a stone beside it to stand on."""
        x, y, z = self.block = self.below()
        self.console(f"execute in {world} run setblock {x + 1} {y} {z} minecraft:smooth_stone", r"Changed the block|Could not set", 5)
        self.console(f"execute in {world} run minecraft:tp {self.player.name} {x + 1}.5 {y + 1} {z}.5 90 30", r"Teleported", 5)
        time.sleep(1.5)

    def usual(self) -> None:
        has, command = self.plan.get("plugins", []), server_arrival.island_command(self.plan.get("plugins", []))
        self.forbidden()
        self.step("/help")
        if "deluxemenus" in has:
            self.step("/menu")
        if command:
            self.island(command)
        elif "plotme" in has:
            self.step("/plotme auto")
        if "economyshopgui" in has:
            self.step("/shop")


def bare(line: str) -> str:
    """A line of the server window without its time and colours."""
    return re.sub(r"^\[.*?\]: ?", "", setup.COLOUR.sub("", line))


def prepare(folder: Path, copy: Path, port: int) -> None:
    """The copy, changed so that it cannot disturb the real server and lets a player without an account in."""
    upgrade.copy_server(folder, copy)
    setup.write(copy / NOTE, json.dumps({"of": folder.name}) + "\n")
    for name in AGAIN:
        if (folder / name).is_dir():
            shutil.copytree(folder / name, copy / name, symlinks=True)
    upgrade.hush(copy)
    upgrade.change_properties(copy, {"server-port": str(port), "allow-flight": "true", "difficulty": "peaceful", "spawn-protection": "0"})
    geyser = copy / "plugins" / "Geyser-Spigot" / "config.yml"
    if geyser.is_file():                                                # its port in the copy is a fixed one: another copy may run
        geyser.write_text(re.sub(r"(?m)^( +port: )19142\b", rf"\g<1>{upgrade.free_port()}", geyser.read_text(encoding="utf-8")), encoding="utf-8")
    login = copy / "plugins" / "AuthMe" / "config.yml"
    if login.is_file():                                                 # he cannot fill in a form before he is in the world
        text = login.read_text(encoding="utf-8")
        for name in ("settings/registration/dialog/preJoin/enable", "settings/registration/dialog/postJoin/enable"):
            try:
                text = setup.set_yaml(text, name, False)
            except Stop:
                pass
        login.write_text(text, encoding="utf-8")


def remove(copy: Path) -> None:
    """Only a folder that this tool made."""
    if (copy / NOTE).is_file():
        shutil.rmtree(copy, ignore_errors=True)
        if copy.exists():
            time.sleep(2)                                               # Windows lets go of files a little later
            shutil.rmtree(copy, ignore_errors=True)


def main(folder: Path, a) -> int:
    if not (folder / "server.properties").is_file() or not (folder / "plugins").is_dir():
        raise Stop(f"{folder} is no server folder.", "Name the folder that holds server.properties and plugins.")
    version = setup.minecraft_of(folder)
    if version not in test_player.versions():
        raise Stop(f"The test player speaks Minecraft {', '.join(test_player.versions())}; this server runs {version or 'an unknown version'}.", "For another version join with the game itself.")
    if not (folder / "eula.txt").is_file() or "eula=true" not in (folder / "eula.txt").read_text(encoding="utf-8", errors="replace"):
        raise Stop("This server never started: its owner has not accepted the Minecraft EULA here.", "First: start FOLDER --accept-eula, after a yes of the user.")
    if shared := upgrade.shared_databases(folder):
        raise Stop(f"{', '.join(shared)} keeps its data in a database outside the folder, and the copy would write into it.", "Try it on a server whose data lies in its own folder.")
    try:
        plan = json.loads((folder / setup.MARK).read_text(encoding="utf-8"))["plan"]
    except (OSError, ValueError, KeyError):
        plan = {"kind": "", "plugins": server_arrival.addons(folder) + [i for i, p in setup.raw_table()["plugins"].items() if p["plugin"] in {x["name"] for x in setup.installed(folder)}]}
    wanted = setup.table_of(folder)["java"]
    java = setup.java_for(folder, wanted)
    if setup.java_version(java) < wanted:
        raise Stop(f"Java {wanted} is needed.", f"server_setup.py java {folder}")
    copy = folder.with_name(f"{folder.name}-visit")
    if copy.exists() and not (copy / NOTE).is_file():
        raise Stop(f"{copy} is there already and was not made by this tool.", "Move it away first.")
    remove(copy)
    need = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) + (300 << 20)
    free = shutil.disk_usage(folder).free
    if free < need:
        raise Stop(f"Not enough room for the copy: {need / 1e9:.1f} GB are needed, {free / 1e9:.1f} GB are free.", "Delete old backups and logs first.")
    heap = setup.room_for(a.heap or min(setup.heap_of(folder) or HEAP, HEAP), bool(a.heap))
    if upgrade.running(folder):
        say("The real server is running. It goes on untouched; what was built in the last minutes may be missing in the copy.")

    def leave(*_):
        raise KeyboardInterrupt
    old, server, tour = signal.signal(signal.SIGTERM, leave), None, None
    try:
        port = upgrade.free_port()
        say(f"Copying {folder.name} to {copy.name}, which is deleted afterwards ...")
        prepare(folder, copy, port)
        say("Starting the copy, half a minute to three minutes ...")
        jar = upgrade.jar_name(folder)
        server = setup.Server(copy, java, heap, port, [], jar if (copy / jar).is_file() else "paper.jar")
        if not server.wait(r"Done \([\d.]+s\)!", a.seconds):
            last = next((bare(x) for x in reversed(server.lines) if x.strip()), "nothing")
            raise Stop(f"The copy did not start. Its last line: {last[:200]}", "Run check on the server folder, and look at the free memory.")
        time.sleep(3)
        with test_player.join(NAME, f"127.0.0.1:{port}", version=version, seconds=60) as player:
            tour = Tour(server, player, plan)
            if "authme" in plan.get("plugins", []):
                player.command("/register Thu-nghiem-1 Thu-nghiem-1")
            tour.arrival()
            for step in a.steps or []:
                tour.step(step)
            if not a.steps:
                tour.usual()
            time.sleep(1)
            if player.over:
                tour.ok(False, f"he was thrown out: {player.over}")
    except ValueError as error:                                         # the test player says why he could not get in
        raise Stop(f"The newcomer could not come in: {error}", "Run check on the server folder.") from None
    finally:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        if server:
            server.stop()
        remove(copy)
        signal.signal(signal.SIGTERM, old or signal.SIG_DFL)
    faults = [f for f in setup.read_log("\n".join(server.lines), setup.table_of(folder)) if f.level == "BREAKS"]
    tour.ok(not faults, "the log has no errors of plugins" if not faults else "errors in the log: " + "; ".join(f"{f.title}. {f.what[:200]}" for f in faults[:4]))
    say(f"\n{'Everything he tried worked.' if not tour.bad else f'{len(tour.bad)} things to look at.'} The copy is gone, {folder.name} is as it was. Not seen by him: how it looks, dialogs, walking and falling, phones, real accounts.")
    return 1 if tour.bad else 0
