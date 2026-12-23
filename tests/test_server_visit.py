"""server_setup.py visit without a real server: what the copy looks like, that the original stays as it was, that everything is taken away again, and what the newcomer reports."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import server_setup as s  # noqa: E402
import server_visit as v  # noqa: E402
import test_player as tp  # noqa: E402

MENU = {10: "§aSpawn", 13: "§6Cửa hàng"}


def everything(folder: Path) -> dict[str, str]:
    return {f.relative_to(folder).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(folder.rglob("*")) if f.is_file()}


class Pretend:
    """The copy: looks at its files while it runs, answers the questions of the tour."""
    starts, protected, seen, died = True, True, {}, False

    def __init__(self, folder: Path, java: str, heap: int, port: int, extra: list[str], jar: str = "paper.jar"):
        self.folder, self.heap, self.port, self.lines, self.typed, self.stopped = folder, heap, port, [], [], False
        read = lambda name: (folder / name).read_text(encoding="utf-8")      # noqa: E731
        type(self).seen = {"props": s.read_properties(folder), "geyser": read("plugins/Geyser-Spigot/config.yml"), "login": read("plugins/AuthMe/config.yml"), "files": everything(folder), "heap": heap, "port": port}
        type(self).last = self

    def read(self):
        return []

    def type(self, line: str) -> None:
        self.typed.append(line)

    def wait(self, pattern: str, seconds: float):
        line = self.typed[-1] if self.typed else "start"
        where = "aoneblock:oneblock_world" if "/ob" in Player.said else "minecraft:overworld"
        answer = {"start": "Done (5.1s)!" if self.starts else "", "Dimension": f'entity data: "{where}"', "playerGameType": "entity data: 0", "if block": "Test failed" if self.protected else "Test passed"}
        text = next((a for key, a in answer.items() if key in line), "Changed the block Teleported")
        self.lines.append(text)
        return re.search(pattern, text)

    def stop(self) -> bool:
        self.stopped = True
        return True


class Player:
    """Says what a server would answer; the clicking itself is tested with the real player."""
    said: list[str] = []
    gone = ""

    def __init__(self):
        type(self).said = []
        self.name, self.place, self.over, self.seen, self.window, self.unread, self.dug = v.NAME, (0.5, 65.0, 0.5), "", [(1, "chat", "Chào bạn")], None, "", 0

    __enter__ = lambda self: self                                       # noqa: E731
    __exit__ = lambda self, *_: None                                    # noqa: E731

    def note(self, kind: str, text: str) -> None:
        self.seen.append((2, kind, text))

    def command(self, text: str) -> None:
        self.said.append(text)
        self.over = self.over or self.gone
        if text == "/menu":
            self.window = 1
            self.note("window", "Menu")
        else:
            self.note("chat", "command.unknown.command nope" if text == "/nope" else "Bạn chưa được dùng lệnh này" if text.startswith(("/op", "/lp", "/gamemode")) else "được rồi")

    def speak(self, text: str) -> None:
        self.said.append(text)

    def buttons(self) -> dict[int, str]:
        return MENU

    def click(self, what) -> int:
        found = next((k for k, name in MENU.items() if tp.letters(str(what)) in tp.letters(name)), None)
        if found is None:
            raise ValueError(f"nothing is named {what!r} here. There is: Spawn (10)")
        self.said.append(f"click {found}")
        self.note("window", "Shop")
        return found

    def close_window(self) -> None:
        self.window = None

    def dig(self, *at, seconds: float = 0) -> None:
        self.dug += 1
        self.said.append(f"dig {at}")
        self.note("action bar", f"Khối: {self.dug} / 700")


class Visit(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "server"
        for name, text in {"server.properties": "online-mode=true\nwhite-list=true\nenforce-whitelist=true\nserver-port=25565\nmotd=x\n", "eula.txt": "eula=true\n", "whitelist.json": "[]", "ops.json": "[]", "paper.jar": "x",
                           "plugins/Geyser-Spigot/config.yml": "bedrock:\n  address: 0.0.0.0\n  port: 19132\njava:\n  auth-type: floodgate\n", "world/level.dat": "old", "libraries/a.jar": "x", "logs/latest.log": "x",
                           "plugins/AuthMe/config.yml": "settings:\n  registration:\n    dialog:\n      preJoin:\n        enable: true\n      postJoin:\n        enable: true\n",
                           s.MARK: json.dumps({"plan": {"kind": "skyblock", "minecraft": "26.3", "language": "vi", "heap_mb": 3584, "plugins": ["worldguard", "deluxemenus", "aoneblock", "economyshopgui"]}})}.items():
            s.write(self.folder / name, text)
        with zipfile.ZipFile(self.folder / "plugins/a.jar", "w") as z:
            z.writestr("plugin.yml", "name: A\nversion: 1\nmain: a.Main\n")
        clock = iter(range(10 ** 9))
        for patch in (mock.patch.object(s, "Server", Pretend), mock.patch.object(s, "java_for", return_value="java"), mock.patch.object(s, "java_version", return_value=25), mock.patch.object(s, "free_memory", return_value=0),
                      mock.patch.object(tp, "join", side_effect=lambda *_, **__: Player()), mock.patch.object(v.time, "sleep"), mock.patch.object(v.time, "monotonic", side_effect=lambda: next(clock)),
                      mock.patch.multiple(Pretend, starts=True, protected=True), mock.patch.object(Player, "gone", "")):
            patch.start()
            self.addCleanup(patch.stop)
        self.before = everything(self.folder)

    def visit(self, *more: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = s.main(["visit", str(self.folder), *more])
        self.assertEqual(everything(self.folder), self.before, "the server itself is only read")
        self.assertEqual([x.name for x in self.folder.parent.iterdir()], ["server"], "the copy is gone")
        return code, out.getvalue()

    def test_the_copy_is_open_quiet_and_only_for_this_computer(self) -> None:
        self.assertEqual(self.visit()[0], 0)
        seen = Pretend.seen
        self.assertLessEqual({"online-mode": "false", "white-list": "false", "allow-flight": "true", "difficulty": "peaceful", "server-port": str(seen["port"]), "motd": "x"}.items(), seen["props"].items())
        self.assertNotEqual(seen["port"], 25565)
        self.assertIn("address: 127.0.0.1", seen["geyser"])
        self.assertNotRegex(seen["geyser"], r"port: 191[34]2")
        self.assertNotIn("enable: true", seen["login"], "he cannot fill in the form of the login before he is in the world")
        self.assertIn("libraries/a.jar", seen["files"], "what Paper unpacked goes along, so no internet is needed")
        self.assertNotIn("logs/latest.log", seen["files"])
        self.assertEqual(seen["heap"], v.HEAP, "one visitor needs less than the real server gets")
        self.assertTrue(Pretend.last.stopped)

    def test_the_usual_tour_stands_beside_the_block(self) -> None:
        code, text = self.visit()
        self.assertEqual(code, 0, text)
        for part in ("Chào bạn", "he cannot break the ground", "he cannot change his mode", "/menu", "Spawn (10), Cửa hàng (13)", "/ob brings him to his island in aoneblock:oneblock_world", "breaks the block 3 times", "Khối: 4 / 700", "/shop"):
            self.assertIn(part, text)
        typed = Pretend.last.typed
        stone = next(i for i, x in enumerate(typed) if "setblock 1 64 0" in x)
        self.assertIn("minecraft:tp KhachThu 1.5 65 0.5", typed[stone + 1])
        self.assertEqual(Player.said.count("dig (0, 64, 0)"), 4, "once at the arrival, three times on the island: always the block, never the stone he stands on")

    def test_own_steps(self) -> None:
        code, text = self.visit("--do", "/menu", "--do", "click cua hang", "--do", "say hello", "--do", "click Boots", "--do", "/nope", "--do", "dance")
        self.assertEqual(code, 1)
        self.assertEqual(Player.said, ["/menu", "click 13", "hello", "/nope"])
        for part in ("ok  clicks 'cua hang', place 13", "BAD click Boots: nothing is named 'Boots' here", "BAD /nope: the server does not know this command", "BAD dance: unknown step", "3 things to look at"):
            self.assertIn(part, text)

    def test_faults_are_found(self) -> None:
        with mock.patch.object(Pretend, "protected", False):                # air below his feet: nothing to judge about the ground
            self.assertNotIn("cannot break the ground", self.visit()[1])
        with mock.patch.object(Player, "gone", "kicked: bye"):
            code, text = self.visit("--do", "/menu")
        self.assertEqual(code, 1)
        self.assertIn("BAD he was thrown out: kicked: bye", text)

    def test_nothing_is_left_after_a_failure(self) -> None:
        with mock.patch.object(Pretend, "starts", False):
            code, text = self.visit()
        self.assertEqual(code, 2)
        self.assertIn("did not start", text)
        self.assertTrue(Pretend.last.stopped)
        for error, code in ((ValueError("KhachThu did not get in: refused"), 2), (KeyboardInterrupt(), 130)):
            with mock.patch.object(tp, "join", side_effect=error):
                self.assertEqual(self.visit()[0], code)
            self.assertTrue(Pretend.last.stopped)

    def test_when_it_does_not_begin(self) -> None:
        other = self.folder.with_name("server-visit")
        s.write(other / "mine.txt", "x")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(s.main(["visit", str(self.folder)]), 2)
        self.assertIn("was not made by this tool", out.getvalue())
        self.assertTrue((other / "mine.txt").is_file())
        (other / "mine.txt").unlink()
        other.rmdir()
        with mock.patch.object(v.shutil, "disk_usage", return_value=mock.Mock(free=1000)):
            self.assertIn("Not enough room", self.visit()[1])
        for name, text, word in (("eula.txt", "eula=false\n", "EULA"), ("plugins/LuckPerms/config.yml", "storage-method: mysql\n", "database")):
            s.write(self.folder / name, text)
            self.before = everything(self.folder)
            code, said = self.visit()
            self.assertEqual(code, 2)
            self.assertIn(word, said)
            s.write(self.folder / "eula.txt", "eula=true\n")


if __name__ == "__main__":
    unittest.main()
