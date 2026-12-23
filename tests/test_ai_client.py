"""The AI test client without a game: a pretend mod on 127.0.0.1 speaks the protocol, and nothing is downloaded."""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import ai_client  # noqa: E402

TOKEN = "t" * 48
STATE = {"in_world": True, "server": "localhost", "player": "MCKitEyes", "gamemode": "creative", "world": "minecraft:overworld", "x": 0.5, "y": 64.0, "z": 0.5, "yaw": 0.0, "pitch": 10.0,
         "on_ground": True, "health": 20.0, "max_health": 20.0, "food": 20, "level": 3, "slot": 1, "held": {"item": "minecraft:diamond_sword", "name": "Frost Blade", "model": "seasons:frost"},
         "bossbars": [{"text": "Forest Spirit", "progress": 0.4, "color": "pink", "style": "progress"}], "scoreboard": {"title": "Spring", "lines": ["Coins  120"]},
         "tab": {"players": ["MCKitEyes (1 ms)"]}, "messages": [{"kind": "chat", "text": "Xin chào", "seconds_ago": 1.0}]}
SHOP = {"open": True, "kind": "container", "title": "Shop", "gui_width": 427, "gui_height": 240, "gui_scale": 3, "slots": 27,
        "items": [{"slot": 11, "x": 100, "y": 80, "item": "minecraft:emerald", "count": 5, "name": "Emerald", "lore": ["", "Price: 10"], "model_missing": True}]}


ZOMBIE = {"type": "zombie", "id": 7, "x": 0.5, "y": 64.0, "z": 7.5, "distance": 7.0, "side": "ahead", "angle": 0, "steps": 7, "up": 0.0, "height": "same", "in_view": True, "seen": 0.4, "hostile": True}
LAN = {"type": "mannequin", "id": 9, "name": "Lan", "x": 5.5, "y": 67.0, "z": 0.5, "distance": 5.8, "side": "right", "angle": 90, "steps": 5, "up": 3.0, "height": "above", "in_view": False, "seen": 1.0, "name_shown": True}
SIGN = {"type": "block", "block": "oak_sign", "kind": "sign", "text": "Shop / this way", "x": 1, "y": 64, "z": 4, "distance": 4.0, "side": "ahead", "angle": -10, "steps": 4, "up": 0.0, "height": "same", "in_view": True, "seen": 1.0}
AROUND = {"x": 0.5, "y": 64.0, "z": 0.5, "yaw": 0.0, "things": [SIGN, LAN, ZOMBIE], "hidden": 2, "way": {side: 30 if side == "behind" else 4 for side in ai_client.SIDES},
          "way_ends": {side: "hole" if side == "left" else "wall" for side in ai_client.SIDES if side != "behind"}, "holes": [{"what": "hole", "side": "left", "angle": -90, "steps": 5, "deep": None}],
          "water": [{"what": "water", "side": "right", "angle": 88, "steps": 6, "deep": 3}], "dangers": [{"what": "lava", "side": "ahead", "angle": 2, "steps": 6}], "ms": 1.2}
EVENTS = [{"n": 4, "what": "window_opened", "kind": "dialog", "title": "Quests", "ago": 3.0},
          {"n": 5, "what": "hurt", "hearts": 1.5, "health": 17.0, "cause": "mob_attack", "by": {"type": "zombie", "id": 7, "side": "ahead left", "angle": -40, "steps": 2, "up": 0.0}, "ago": 1.0},
          {"n": 6, "what": "sound", "text": "Zombie groans", "id": "entity.zombie.ambient", "side": "behind", "angle": 170, "steps": 9, "ago": 0.5}]


class FakeMod:
    """Answers like the mod. `screen` opens with the command /shop; every request is kept."""

    def __init__(self, folder: Path):
        self.requests, self.shop, self.problems, self.blocked = [], False, [], None
        mod = self

        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                for raw in self.rfile:
                    request = json.loads(raw)
                    if request.get("token") != TOKEN:
                        return self.send({"ok": False, "error": "wrong token"})
                    mod.requests.append((request["cmd"], request["args"]))
                    try:
                        self.send({"ok": True, "result": mod.answer(request["cmd"], request["args"], self)})
                    except LookupError as error:
                        self.send({"ok": False, "error": error.args[0], **({"why": error.args[1]} if len(error.args) > 1 else {})})

            def send(self, value):
                self.wfile.write((json.dumps(value) + "\n").encode())

        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        (folder / "mckit-eyes.json").write_text(json.dumps({"port": self.server.server_address[1], "token": TOKEN, "pid": 1, "version": "1.0.0"}))

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def answer(self, cmd, args, handler):
        if cmd == "state":
            return STATE | {"screen": "container: Shop" if self.shop else None}
        if cmd == "screen":
            return SHOP if self.shop else {"open": False}
        if cmd == "command":
            self.shop = self.shop or args["text"] == "/shop"
            return {"sent": args["text"]}
        if cmd == "click":
            if not self.shop:
                raise LookupError("no screen is open")
            return {"clicked": args.get("text"), "kind": "slot 11", "x": 100.0, "y": 80.0, "screen": "container: Shop"}
        if cmd == "around":
            return AROUND
        if cmd == "watch":
            wanted = [e for e in EVENTS if e["n"] > args.get("since", 6) and (not args["kinds"] or e["what"] in args["kinds"])]
            for event in wanted:
                handler.send({"event": event})
            handler.send({"event": {"what": "quiet", "n": 6}})
            return {"last": 6, "events": len(wanted)}
        if cmd == "at_picture":
            return {"picture": "a.jpg", "on": "world", "what": "block", "block": "red_nether_bricks", "x": 9.5, "y": 70.0, "z": 30.5, "distance": 31.0, "side": "ahead left", "angle": -17, "steps": 31, "up": 6.0,
                    "height": "above", "reach": args["x"] < 100, "walk_to": [8.5, 64.0, 27.5], "gap": 6.8, "way": 41}
        if cmd == "words":
            return {"screen": "dialog: Shop", "words": [{"text": "Lotus Fan", "x": 90, "y": 50, "width": 40, "height": 8, "click": True, "card": 1, "tooltip": "A light weapon", "part": "window"},
                                                        {"text": "Hello", "x": 20, "y": 10, "width": 20, "height": 8, "part": "window"}],
                    "cards": [{"card": 1, "words": ["Lotus Fan", "1,250"], "x": 90, "y": 55, "width": 60, "height": 30, "does": "run command"}]}
        if cmd == "pointer":
            return {"x": 90.0, "y": 50.0, "screen": "dialog: Shop", "over": "word", "text": "Lotus Fan", "card": ["Lotus Fan", "1,250"], "tooltip": ["A light weapon"], "click": True,
                    "bag": [{"item": "minecraft:stone", "count": 3, "name": "Stone", "place": "hotbar 1"}]}
        if cmd in ("stop", "halt"):
            return {"stopped": ["walk_to"], "x": 0.5, "y": 64.0, "z": 3.5}
        if cmd == "walk_to":
            if self.blocked:
                raise LookupError(*self.blocked)
            return {"x": 0.5, "y": 64.0, "z": 9.5, "stopped_by": "arrived", "walked": 9.0, "left": 0.2}
        if cmd == "wait_for" and {"seen", "event", "sound"} & set(args):
            if args.get("seen") != "Lan" and args.get("sound") != "Zombie":
                raise LookupError("waited 0 s for it")
            return {"seconds": 0.0}
        if cmd == "wait_for":
            words = args.get("text") or args.get("screen") or args.get("gone")
            there = self.shop and words in ("Shop", "Emerald")
            if there == ("gone" in args):
                raise LookupError(f"waited 3 s for the text \"{words}\"")
            return {"seconds": 0.1}
        if cmd in ("shot", "sheet"):
            Path(args["file"]).write_bytes(b"jpg")
            return {"file": args["file"], "width": 1280, "height": 720, "bytes": 3}
        if cmd == "film":
            handler.send({"event": "recording"})
            for i in range(3):
                Path(args["folder"], f"{i:05}.jpg").write_bytes(b"jpg")
            return {"folder": args["folder"], "frames": 3, "fps": args["fps"], "width": 1280, "height": 720, "server_ticks_per_second": 8.0}
        if cmd == "log":
            return {"problems": self.problems, "kinds": {"texture": len(self.problems)}, "hidden_routine_lines": 2}
        if cmd == "mark":
            return {"number": 7}
        if cmd == "connect":
            if args["server"] == "newer":
                raise LookupError('the server refused or closed the connection. Open screen: disconnected "Failed to connect" Outdated client! Please use 26.3 [Back to Server List]')
            return {"server": args["server"], "player": "MCKitEyes", "seconds": 1.0, "packs": {"0" * 36: "successfully_loaded"}}
        return {}


class WithMod(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(prefix="mckit-eyes-")
        self.addCleanup(holder.cleanup)
        self.folder = Path(holder.name)
        self.mod = FakeMod(self.folder)
        self.addCleanup(self.mod.close)

    def run_client(self, *words) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ai_client.main(["--game-dir", str(self.folder), *map(str, words)])
        return code, out.getvalue(), err.getvalue()

    def play(self, text: str, name="test.txt", *more):
        path = self.folder / name
        path.write_text(text, encoding="utf-8")
        return self.run_client("play", path, "--out", self.folder / "report", *more)


class Talking(WithMod):
    def test_state_is_told_in_words(self):
        code, out, _ = self.run_client("state")
        self.assertEqual(code, 0)
        for part in ("Frost Blade", "model seasons:frost", "Boss bar: Forest Spirit 40 %", "Coins  120", "chat: Xin chào", "at 0.5 64 0.5"):
            self.assertIn(part, out)

    def test_json_works_before_and_behind_the_command(self):
        self.assertEqual(json.loads(self.run_client("--json", "state")[1])["level"], 3)
        self.assertEqual(json.loads(self.run_client("state", "--json")[1])["level"], 3)

    def test_screen_names_the_missing_model_and_the_lore(self):
        self.mod.shop = True
        out = self.run_client("screen")[1]
        self.assertIn('container "Shop" (27 slots)', out)
        self.assertIn("slot 11  Emerald x5  [emerald]  MODEL MISSING IN THE PACK  | Price: 10", out)

    def test_a_refusal_is_an_error_with_the_words_of_the_mod(self):
        code, out, err = self.run_client("click", "Shop")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("no screen is open", err)

    def test_a_server_of_another_version_names_the_way_out(self):
        code, _, err = self.run_client("connect", "newer")
        self.assertEqual(code, 2)
        self.assertIn("runs Minecraft 26.3", err)
        self.assertIn("start --server newer --game 26.3", err)

    def test_wrong_token_and_no_client(self):
        card = json.loads((self.folder / "mckit-eyes.json").read_text())
        (self.folder / "mckit-eyes.json").write_text(json.dumps(card | {"token": "x"}))
        self.assertIn("wrong token", self.run_client("state")[2])
        (self.folder / "mckit-eyes.json").unlink()
        code, _, err = self.run_client("state")
        self.assertEqual(code, 2)
        self.assertIn("ai_client.py start", err)

    def test_film_runs_the_second_command_when_the_recording_starts(self):
        with mock.patch.object(ai_client.shutil, "which", return_value=None):
            code, out, _ = self.run_client("film", self.folder / "boss.mp4", "2", "--do", "command /shop")
        self.assertEqual(code, 0)
        self.assertIn(("command", {"text": "/shop"}), self.mod.requests)
        self.assertIn("ffmpeg is not installed", out)
        self.assertIn("8 ticks per second", out)
        self.assertEqual(len(list((self.folder / "boss-frames").glob("*.jpg"))), 3)
        self.assertTrue((self.folder / "boss-sheet.jpg").is_file())


class Senses(WithMod):
    """What a player notices, for programs and in words."""

    def link(self) -> ai_client.Link:
        link = ai_client.Link(self.folder / "mckit-eyes.json")
        self.addCleanup(link.close)
        return link

    def test_around_is_told_from_where_the_player_looks(self):
        code, out, _ = self.run_client("around", "--radius", 20)
        self.assertEqual((code, self.mod.requests[-1]), (0, ("around", {"radius": 20.0})))
        for part in ('  ahead, 4 steps: oak sign "Shop / this way"', '  right, 5 steps, 3 above: mannequin #9 "Lan"', "(not in the picture)", "(hostile, 40 % visible)", "2 more near by, but hidden",
                     "ahead 4 (wall)", "behind 30+", "left 4 (hole)", "Hole: left, 5 steps, no ground at all", "Water: right, 6 steps, 3 deep", "Danger: lava, ahead, 6 steps"):
            self.assertIn(part, out)
        self.assertEqual(ai_client.around(self.link(), everything=True), AROUND)
        self.assertEqual(self.mod.requests[-1], ("around", {"radius": 32, "all": True, "limit": 60}))

    def test_events_come_while_they_happen_and_as_a_list(self):
        heard = []
        found = ai_client.watch(self.link(), heard.append, seconds=0, since=0)
        self.assertEqual((found["last"], found["list"], heard), (6, EVENTS, EVENTS))                    # the sign of life is not told
        code, out, _ = self.run_client("watch", 0, "--since", 4)
        self.assertEqual(code, 0)
        self.assertIn("hurt: 1.5 hearts by zombie ahead left, 2 steps, 8.5 left", out)
        self.assertIn("you hear: Zombie groans (behind, 9 steps)", out)
        self.assertIn("watch --since 6", out)
        self.assertNotIn("Quests", out)
        lines = [json.loads(line) for line in self.run_client("--json", "watch", 0, "--since", 0, "--only", "hurt,sound")[1].splitlines()]
        self.assertEqual([line.get("what") for line in lines], ["hurt", "sound", None])

    def test_an_event_nobody_knows_is_named_before_anything_is_asked(self):
        for words in (("watch", 5, "--only", "hurts"), ("wait_for", "event", "hurts")):
            with self.subTest(words):
                code, _, err = self.run_client(*words)
                self.assertEqual(code, 2)
                self.assertIn("window_opened", err)
        self.assertEqual(self.mod.requests, [])

    def test_every_kind_of_event_has_a_sentence(self):
        more = {"hurt": {"hearts": 1, "health": 3.0}, "got": {"item": "Gem", "count": 2}, "lost": {"item": "Gem", "count": 1}, "jump": {"blocks": 38.2, "x": 0, "y": 1, "z": 2}, "pulled": {"blocks": 0.7}, "fell": {"deep": 6},
                "respawn": {"x": 0, "y": -64, "z": 0, "seconds": 3.2, "ground": False}, "window_opened": {"kind": "dialog", "title": "Shop"}, "window_changed": {"title": "Shop", "changes": ["+ Sold out"]},
                "window_closed": {"by": "server"}, "effect": {"name": "Speed", "level": 2}, "effect_gone": {"name": "Speed"}, "xp": {"level": 3, "change": 3}, "sidebar": {"lines": ["Coins 5"]}, "sound": {"id": "a.b"}}
        for kind in ai_client.EVENTS:
            with self.subTest(kind):
                self.assertGreater(len(ai_client.event_text({"n": 1, "what": kind, **more.get(kind, {"text": "words"})}).split()), 1)
        self.assertIn("NO GROUND BELOW", ai_client.event_text({"n": 1, "what": "respawn", **more["respawn"]}))

    def test_a_walk_says_how_it_ended(self):
        self.assertEqual(ai_client.walk(self.link(), (0.5, 64, 9.5))["stopped_by"], "arrived")
        self.assertEqual(self.mod.requests[-1][1], {"careful": True, "sees": True, "sprint": False, "timeout": 30, "at": [0.5, 64, 9.5]})
        self.mod.blocked = ("did not arrive: the way is blocked by something invisible", {"stopped_by": "blocked", "by": {"block": "barrier", "invisible": True}})
        ended = ai_client.walk(self.link(), "Lan", careful=False)
        self.assertEqual((ended["stopped_by"], ended["by"]["block"]), ("blocked", "barrier"))
        self.assertIn("something invisible", ended["words"])
        self.mod.blocked = ('no entity "Lan" within 64 blocks',)
        with self.assertRaises(ai_client.Refused):
            ai_client.walk(self.link(), "Lan")
        self.assertEqual(self.run_client("walk_to", 1, 2, 3, "--careful", "--sees")[0], 2)

    def test_halt_ends_a_walk_and_stop_ends_the_client(self):
        self.assertIn("Stopped: walk_to", self.run_client("halt")[1])
        self.assertEqual(ai_client.halt(self.link())["stopped"], ["walk_to"])
        self.assertEqual([cmd for cmd, _ in self.mod.requests], ["halt", "stop"])                       # the mod knows both names

    def test_a_point_of_a_picture_leads_to_a_place(self):
        self.assertIn("red nether bricks, ahead left, 31 steps, 6 above. One can walk there: walk_to 8.5 64 27.5  (41 steps)", self.run_client("at_picture", 50, 60)[1])
        self.assertIn("One cannot get there on foot", self.run_client("at-picture", 500, 60, "--of", "768x432")[1])
        self.assertEqual(self.mod.requests[-1], ("at_picture", {"x": 500.0, "y": 60.0, "of": "768x432"}))

    def test_words_and_the_thing_under_the_mouse(self):
        out = self.run_client("words")[1]
        self.assertIn("Lotus Fan  [card 1]  | A light weapon", out)
        self.assertIn("card 1: Lotus Fan, 1,250  at 90 55", out)
        out = self.run_client("pointer")[1]
        self.assertIn("price: 1250  (1,250)", out)
        self.assertIn("hotbar 1: Stone x3", out)
        self.assertEqual(ai_client.pointer(self.link())["price"], {"text": "1,250", "number": 1250})

    def test_prices(self):
        for line, number in (("Price: 1.250 coins", 1250), ("Giá: 90 xu", 90), ("Costs 2.5k gems", 2500), ("$3.50", 3.5), ("Buy 5 for 40 coins", 5), ("12 emeralds", 12)):
            with self.subTest(line):
                self.assertEqual(ai_client.price_of({"tooltip": ["A fine thing", line]})["number"], number)
        for line in ("Damage 12", "Level 3 needed", "+7 Attack Damage", "coins"):
            with self.subTest(line):
                self.assertIsNone(ai_client.price_of({"tooltip": [line], "card": ["Lotus Fan"]}))


class Versions(unittest.TestCase):
    """One launcher for several versions of the game."""

    def choose(self, found, asked=None, server="localhost"):
        with mock.patch("mc_versions.of_address", side_effect=found if isinstance(found, Exception) else None, return_value=found):
            return ai_client.choose_game(asked, server)

    def test_the_server_decides(self):
        self.assertEqual(self.choose({"version": "26.3", "sure": True, "protocol": 777}), "26.3")
        self.assertEqual(self.choose({"version": "1.21.11", "sure": True, "protocol": 774}), "1.21.11")
        self.assertEqual(self.choose({"version": None, "sure": False, "protocol": 777}), "26.3")          # it hides its name, the protocol is enough
        self.assertEqual(self.choose({"version": "1.21.11", "sure": True, "protocol": 774}, asked="26.3"), "26.3")

    def test_without_an_answer_it_is_the_usual_version(self):
        for found in (None, {"version": None, "sure": False}, OSError("refused"), TimeoutError()):
            with self.subTest(found):
                self.assertEqual(self.choose(found), ai_client.GAME)
        self.assertEqual(ai_client.choose_game(None, None), ai_client.GAME)

    def test_a_busy_server_is_asked_again(self):
        with mock.patch("mc_versions.of_address", side_effect=[None, TimeoutError(), {"version": "26.3", "sure": True, "protocol": 777}]) as asked:
            self.assertEqual(ai_client.choose_game(None, "localhost:25811"), "26.3")
        self.assertEqual(asked.call_count, 3)

    def test_a_version_without_a_client_is_said_at_once(self):
        with self.assertRaises(ai_client.Stop) as stopped:
            self.choose({"version": "26.1", "sure": True, "protocol": 775})
        self.assertIn("26.1", stopped.exception.problem)
        with self.assertRaises(ai_client.Stop):
            self.choose(None, asked="1.8.9")

    def test_every_version_is_known_to_the_kit_and_keeps_its_own_folder(self):
        from mc_versions import release
        folder = Path("run")
        self.assertEqual(ai_client.home(folder, ai_client.GAME), folder)                                # as before there was a second version
        for game in ai_client.GAMES:
            with self.subTest(game):
                self.assertIn(release(game)["java"], (21, 25))
                self.assertTrue(game == ai_client.GAME or ai_client.home(folder, game) == folder / game)
                self.assertRegex(ai_client.GAMES[game].files[1], r"^[0-9a-f]{40}$")
                self.assertIn(ai_client.GAMES[game].files[1], ai_client.GAMES[game].files[0])

    def test_each_java_gets_its_own_words(self):
        a = ai_client.argparse.Namespace(size="854x480", memory=1200, name="default", idle_exit=30, invisible=True, sounds=False, player="Tester", game="1.21.11")
        old = ai_client.java_command(a, Path("run"), "java", [Path("a.jar")])
        self.assertNotIn("-XX:+UseCompactObjectHeaders", old)
        for name, there in (("linux", True), ("windows", False), ("osx", False)):                       # only there does Java know how to give native memory back
            with self.subTest(name), mock.patch.object(ai_client, "system", return_value=name):
                self.assertEqual("-XX:TrimNativeHeapInterval=10000" in ai_client.java_command(a, Path("run"), "java", [Path("a.jar")]), there)
        self.assertEqual(old[old.index("--version") + 1], "1.21.11")
        a.game = "26.3"
        new = ai_client.java_command(a, Path("run"), "java", [Path("a.jar")])
        self.assertIn("-XX:+UseCompactObjectHeaders", new)
        self.assertEqual((new[new.index("--gameDir") + 1], new[new.index("--assetIndex") + 1]), (str(Path("run") / "26.3"), "mckit-26.3"))
        self.assertIn(f"-Dmckit.eyes.card={Path('run') / 'mckit-eyes.json'}", new)                      # programs find every version at the same place


class Requests(unittest.TestCase):
    def test_words_become_the_arguments_of_the_mod(self):
        cases = {
            "look_at -5 64 3.5": ("look_at", {"at": [-5.0, 64.0, 3.5]}),
            "use Shop Keeper": ("use", {"entity": "Shop Keeper"}),
            "attack --seconds 2": ("attack", {"seconds": 2.0}),
            'click "Cửa hàng" --right --nth 2': ("click", {"text": "Cửa hàng", "button": "right", "nth": 2}),
            "click --slot 0": ("click", {"slot": 0}),
            "click --at -5 7": ("click", {"at": [-5.0, 7.0]}),
            "command /give @s stone --x": ("command", {"text": "/give @s stone --x"}),
            'wait-for screen "The Shop" world --timeout 4': ("wait_for", {"screen": "The Shop", "world": True, "timeout": 4.0}),
            'shot a.jpg --no-hud --camera "1 2 3 4 5" --gui-scale 2': ("shot", {"file": "a.jpg", "hud": False, "camera": "1 2 3 4 5", "gui_scale": 2}),
            "packs --use a.zip b": ("packs", {"use": ["a.zip", "b"]}),
            "packs --use": ("packs", {"use": []}),
            "walk-to 1 2 3 --careful --sees": ("walk_to", {"at": [1.0, 2.0, 3.0], "careful": True, "sees": True}),
            "wait_for seen Lan event hurt": ("wait_for", {"seen": "Lan", "event": "hurt"}),
            "state --bag": ("state", {"bag": True}),
            "at_picture 10 20 --picture b.jpg": ("at_picture", {"x": 10.0, "y": 20.0, "picture": "b.jpg"}),
            "scroll -2": ("scroll", {"amount": -2.0}),
        }
        for line, wanted in cases.items():
            with self.subTest(line):
                self.assertEqual(ai_client.to_request(ai_client.split(line))[:2], wanted)

    def test_mistakes_are_named(self):
        for line in ("fly", "wait_for screen", "wait_for colour red", "select x", "command", 'click "a'):
            with self.subTest(line), self.assertRaises(ai_client.Stop):
                ai_client.to_request(ai_client.split(line))


class Scenarios(WithMod):
    GOOD = """
        name: Shop look
        server: localhost:25565
        # the menu
        command /shop
        expect screen "Shop"
        click "Emerald"
        shot shop
        expect value held.name contains frost
        expect value health >= 20
        expect value scoreboard.lines.0 contains 120
        expect no text "Error"
        expect no problems
    """

    def test_a_good_run_leaves_a_report_and_a_sheet(self):
        code, out, err = self.play(self.GOOD)
        self.assertEqual((code, err), (0, ""), out)
        self.assertIn("PASSED: 10 of 10", out)
        report = json.loads((self.folder / "report" / "report.json").read_text(encoding="utf-8"))
        self.assertTrue(report["passed"])
        self.assertEqual(report["name"], "Shop look")
        self.assertTrue((self.folder / "report" / "shop.jpg").is_file())
        self.assertTrue((self.folder / "report" / "sheet.jpg").is_file())
        self.assertEqual(self.mod.requests[0][0], "connect")

    def test_what_a_player_notices_can_be_expected(self):
        code, out, _ = self.play("expect seen Lan\nexpect no seen Boss\nexpect no event death\nexpect sound Zombie\naround\nwatch 0 --since 0\n")
        self.assertEqual(code, 0, out)
        self.assertIn("Zombie groans", (self.folder / "report" / "report.txt").read_text(encoding="utf-8"))
        self.assertEqual(self.play("expect no seen Lan")[0], 1)
        self.assertEqual(self.play("expect event hurts")[0], 2)

    def test_json_says_the_same(self):
        code, out, _ = self.play(json.dumps({"name": "j", "steps": ["command /shop", ["click", "Emerald"], "expect text Emerald"]}), "test.json")
        self.assertEqual(code, 0, out)

    def test_a_failed_expectation_goes_on_and_takes_a_picture(self):
        code, out, _ = self.play("expect text Shop\ncommand /shop\nexpect text Shop\n")
        self.assertEqual(code, 1)
        self.assertIn("FAILED: 2 of 3", out)
        self.assertTrue((self.folder / "report" / "failed-step-1.jpg").is_file())

    def test_a_failed_action_stops_the_run(self):
        code, out, _ = self.play("click Emerald\ncommand /shop\n")
        self.assertEqual(code, 1)
        self.assertNotIn("command", [cmd for cmd, _ in self.mod.requests])
        self.assertIn("were not run", (self.folder / "report" / "report.txt").read_text(encoding="utf-8"))
        self.assertIn("stopped before the last 1", out)

    def test_problems_of_the_pack_fail_the_run(self):
        self.mod.problems = [{"kind": "texture", "level": "warn", "count": 1, "files": ["a:b"], "message": "Missing textures in model a:b"}]
        self.assertEqual(self.play("expect no problems")[0], 1)
        self.assertEqual(self.play("expect no problems shader")[0], 0)
        self.assertEqual(self.play("expect problems texture")[0], 0)

    def test_typing_mistakes_are_found_before_anything_runs(self):
        for text in ("command /shop\nclikc x", "expect colour red", "pause soon", "expect value health > 3", "", "{", "expect no chat hello"):
            with self.subTest(text):
                self.assertEqual(self.play(text)[0], 2)
        self.assertEqual(self.mod.requests, [])

    def test_console_needs_a_server(self):
        with mock.patch.dict(os.environ, {"MCKIT_EYES_RCON": ""}):
            code, out, _ = self.play("console say hi")
        self.assertEqual(code, 1)
        self.assertIn("--project", out)


class Preparing(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(prefix="mckit-eyes-")
        self.addCleanup(holder.cleanup)
        self.folder = Path(holder.name)
        patch = mock.patch.dict(os.environ, {"MCKIT_CACHE": str(self.folder / "cache"), "HOME": str(self.folder)})
        patch.start()
        self.addCleanup(patch.stop)
        never = mock.patch.object(ai_client.urllib.request, "urlopen", side_effect=AssertionError("no network in tests"))
        never.start()
        self.addCleanup(never.stop)

    def quiet(self, *words):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            return ai_client.main(list(words)), out.getvalue(), err.getvalue()

    def test_start_without_preparation_says_what_to_do(self):
        code, _, err = self.quiet("start")
        self.assertEqual(code, 2)
        self.assertIn("ai_client.py prepare", err)
        self.assertEqual(self.quiet("status")[0], 1)
        self.assertIn("No client was running", self.quiet("stop")[1])

    def test_rules_and_natives_choose_the_files_of_this_system(self):
        with mock.patch.object(ai_client, "system", return_value="osx"), mock.patch.object(ai_client.platform, "machine", return_value="arm64"):
            self.assertFalse(ai_client.allowed([{"action": "allow", "os": {"name": "linux"}}]))
            self.assertFalse(ai_client.allowed([{"action": "allow"}, {"action": "disallow", "os": {"name": "osx"}}]))
            self.assertTrue(ai_client.fitting("org.lwjgl:lwjgl:3.3.3:natives-macos-arm64"))
            self.assertTrue(ai_client.fitting("com.mojang:jtracy:1.0.37:natives-macos"))
        with mock.patch.object(ai_client, "system", return_value="windows"), mock.patch.object(ai_client.platform, "machine", return_value="AMD64"):
            self.assertTrue(ai_client.fitting("org.lwjgl:lwjgl:3.3.3:natives-windows"))
            self.assertFalse(ai_client.fitting("org.lwjgl:lwjgl:3.3.3:natives-windows-arm64"))
            self.assertFalse(ai_client.fitting("org.lwjgl:lwjgl:3.3.3:natives-windows-x86"))

    def test_small_set_of_assets(self):
        small = lambda name: ai_client.wanted_asset(name, False, {"en_us", "vi_vn"})  # noqa: E731
        self.assertFalse(small("minecraft/sounds/music/game/a.ogg"))
        self.assertFalse(small("minecraft/lang/de_de.json"))
        self.assertTrue(small("minecraft/lang/vi_vn.json") and small("minecraft/font/unifont.zip"))
        self.assertTrue(ai_client.wanted_asset("minecraft/sounds.json", True, set()))

    def test_files_of_another_launcher_are_used_only_when_they_are_right(self):
        data = b"library"
        file = ai_client.File(ai_client.root() / "libraries" / "a" / "a.jar", "https://example.invalid/a.jar", len(data), "sha1", hashlib.sha1(data).hexdigest(), "x")
        place = self.folder / "old" / "libraries" / "a"
        place.mkdir(parents=True)
        (place / "a.jar").write_bytes(b"changed")
        self.assertIsNone(ai_client.twin(file, [self.folder / "old"]))
        (place / "a.jar").write_bytes(data)
        self.assertEqual(ai_client.twin(file, [self.folder / "old"]), place / "a.jar")

    def test_options_keep_what_the_user_changed(self):
        ai_client.write_options(self.folder, {"resourcePacks": '["vanilla"]'})
        path = self.folder / "options.txt"
        path.write_text(path.read_text().replace("guiScale:3", "guiScale:2").replace("pauseOnLostFocus:false", "pauseOnLostFocus:true"))
        ai_client.write_options(self.folder, {})
        text = path.read_text()
        self.assertIn("guiScale:2\n", text)
        self.assertIn("pauseOnLostFocus:false\n", text)

    def test_the_game_does_not_choose_a_far_view_by_itself(self):
        file = self.folder / "options.txt"
        ai_client.write_options(self.folder, {})
        self.assertIn('graphicsPreset:"custom"', file.read_text(encoding="utf-8"))                      # without it the game takes "fancy" and 16 chunks
        file.write_text('graphicsPreset:"fancy"\nrenderDistance:16\nguiScale:2\n', encoding="utf-8")        # what older versions of the kit left behind
        ai_client.write_options(self.folder, {})
        text = file.read_text(encoding="utf-8")
        self.assertTrue("renderDistance:8\n" in text and "guiScale:2\n" in text, text)
        file.write_text('graphicsPreset:"fabulous"\nrenderDistance:16\n', encoding="utf-8")                # chosen by a person
        ai_client.write_options(self.folder, {})
        self.assertIn("renderDistance:16\n", file.read_text(encoding="utf-8"))

    def test_only_processes_of_ours_are_ended(self):
        with mock.patch.object(ai_client.os, "kill") as kill:
            ai_client.end(os.getpid(), "a mark that no process has")
        kill.assert_not_called()


class Jar(unittest.TestCase):
    """What the kit hands out."""
    PLACE = ROOT / "site" / "downloads"

    @unittest.skipUnless((PLACE / ai_client.MOD_NAME).is_file(), "an installed kit has no downloads")
    def test_every_mod_is_the_expected_one_and_has_no_file_of_the_game(self):
        for game in ai_client.GAMES.values():
            with self.subTest(game.name):
                name, check = game.mod
                self.assertEqual(ai_client.digest(self.PLACE / name, "sha256"), check)
                with zipfile.ZipFile(self.PLACE / name) as jar:
                    names = [n for n in jar.namelist() if not n.endswith("/")]
                    about = json.loads(jar.read("fabric.mod.json"))
                self.assertEqual((about["id"], about["depends"]["minecraft"]), ("mckit_eyes", game.name))
                self.assertTrue(all(n.startswith(("com/salyvn/mckit/eyes/", "META-INF/", "fabric.mod.json", "mckit_eyes.")) for n in names), names)

    @unittest.skipUnless((ROOT / "client-mod").is_dir(), "an installed kit has no sources")
    def test_every_command_of_the_launcher_exists_in_the_mod(self):
        source = (ROOT / "client-mod/src/main/java/com/salyvn/mckit/eyes/Commands.java").read_text(encoding="utf-8")
        for name in ai_client.GRAMMAR:
            self.assertIn(f'"{name}"', source)


@unittest.skipUnless((ROOT / "client-mod").is_dir(), "an installed kit has no sources")
class Sources(unittest.TestCase):
    """The parts of the mod that belong to one version of the game. Whether they fit the game itself says client-mod/targets.py."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("targets", ROOT / "client-mod" / "targets.py")
        cls.targets = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.targets)

    def files(self, game, pattern):
        return [f for folder in self.targets.folders(game) for f in folder.glob("src/**/" + pattern)]

    def test_every_version_of_the_launcher_has_all_its_parts(self):
        settings = (ROOT / "client-mod" / "settings.gradle.kts").read_text(encoding="utf-8")
        for game in ai_client.GAMES:
            with self.subTest(game):
                self.assertIn(f'"{game}"', settings)
                self.assertIn(f"minecraft:{game}", (ROOT / "client-mod" / f"mc-{game}" / "build.gradle.kts").read_text(encoding="utf-8").replace('"', ""))
                [config] = self.files(game, "mckit_eyes.mixins.json")
                named = json.loads(config.read_text(encoding="utf-8"))["client"]
                self.assertEqual(sorted(named), sorted(f.stem for f in self.files(game, "*Mixin.java")))       # one that is not named does nothing, without a word
                [opened] = self.files(game, "*.accesswidener")
                self.assertEqual(opened.read_text(encoding="utf-8").split()[:3], ["accessWidener", "v2", "named" if ai_client.GAMES[game].old_names else "official"])
                self.assertEqual(len(self.files(game, "Port.java")), 1)

    @unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "needs a JDK")
    def test_a_hit_waits_for_its_health_and_ends_with_the_life(self):
        """hit@0 = the hit is told at 0 ms, tick@50 = a tick at 50 ms, health = the new health came. Answer: the ticks at which it "took nothing"."""
        program = """package com.salyvn.mckit.eyes;
            public class Try { public static void main(String[] lines) { for (String line : lines) { Blow blow = new Blow(); String said = "";
                for (String step : line.split(" ")) { String[] part = step.split("@"); long at = part.length > 1 ? Long.parseLong(part[1]) : 0;
                    if (part[0].equals("hit")) blow.hit(at); else if (part[0].equals("health") || part[0].equals("respawn")) blow.forget(); else if (blow.tookNothing(at)) said += at + " "; }
                System.out.println(said.strip()); } } }"""
        cases = {"hit@0 tick@1 tick@2 tick@3 tick@4 tick@5 tick@6 health tick@1500": "",                          # a burst of ticks before the health is read
                 "hit@0 tick@0 respawn tick@3000 tick@3050 tick@3100 tick@3150 tick@3200": "",                    # died before the health came
                 "hit@0 tick@50 tick@100 tick@150 tick@200 tick@1000 tick@1050": "1000",                         # it took nothing, told once
                 "hit@0 tick@2000 tick@2001 tick@2002 tick@2003 tick@2004": "2003",                               # one long picture is no reason either
                 "hit@0 tick@400 hit@500 tick@500 tick@900 hit@1000 tick@1000 tick@1050": "1000"}                 # many hits in a row are not silent for ever
        with tempfile.TemporaryDirectory(prefix="mckit-blow-") as folder:
            Path(folder, "Try.java").write_text(program, encoding="utf-8")
            blow = ROOT / "client-mod/src/main/java/com/salyvn/mckit/eyes/Blow.java"
            subprocess.run(["javac", "-J-Xmx128m", "-d", folder, str(blow), str(Path(folder, "Try.java"))], check=True, capture_output=True, timeout=60)
            told = subprocess.run(["java", "-Xmx32m", "-cp", folder, "com.salyvn.mckit.eyes.Try", *cases], check=True, capture_output=True, text=True, timeout=60).stdout.split("\n")
        self.assertEqual(told[:len(cases)], list(cases.values()))

    def test_the_checker_reads_mixins(self):
        self.assertEqual(self.targets.simple("(ILjava/lang/String;[FLnet/x/Timer$Fast;J)V"), ["int", "String", "float[]", "Fast", "long"])
        for file in self.files(ai_client.GAME, "*Mixin.java"):
            with self.subTest(file.name):
                self.assertRegex(self.targets.target_of(file.read_text(encoding="utf-8")), r"^(?:net/minecraft|com/mojang)/[\w/$]+$")


if __name__ == "__main__":
    unittest.main()
