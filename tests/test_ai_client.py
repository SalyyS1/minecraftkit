"""The AI test client without a game: a pretend mod on 127.0.0.1 speaks the protocol, and nothing is downloaded."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import socketserver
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


class FakeMod:
    """Answers like the mod. `screen` opens with the command /shop; every request is kept."""

    def __init__(self, folder: Path):
        self.requests, self.shop, self.problems = [], False, []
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
                        self.send({"ok": False, "error": error.args[0]})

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

    def test_only_processes_of_ours_are_ended(self):
        with mock.patch.object(ai_client.os, "kill") as kill:
            ai_client.end(os.getpid(), "a mark that no process has")
        kill.assert_not_called()


class Jar(unittest.TestCase):
    """What the kit hands out."""
    PATH = ROOT / "site" / "downloads" / ai_client.MOD_NAME

    @unittest.skipUnless(PATH.is_file(), "an installed kit has no downloads")
    def test_the_mod_is_the_expected_one_and_has_no_file_of_the_game(self):
        self.assertEqual(ai_client.digest(self.PATH, "sha256"), ai_client.MOD_SHA256)
        with zipfile.ZipFile(self.PATH) as jar:
            names = [n for n in jar.namelist() if not n.endswith("/")]
            about = json.loads(jar.read("fabric.mod.json"))
        self.assertEqual((about["id"], about["depends"]["minecraft"]), ("mckit_eyes", ai_client.GAME))
        self.assertTrue(all(n.startswith(("com/salyvn/mckit/eyes/", "META-INF/", "fabric.mod.json", "mckit_eyes.")) for n in names), names)

    @unittest.skipUnless((ROOT / "client-mod").is_dir(), "an installed kit has no sources")
    def test_every_command_of_the_launcher_exists_in_the_mod(self):
        source = (ROOT / "client-mod/src/main/java/com/salyvn/mckit/eyes/Commands.java").read_text(encoding="utf-8")
        for name in ai_client.GRAMMAR:
            self.assertIn(f'"{name}"', source)


if __name__ == "__main__":
    unittest.main()
