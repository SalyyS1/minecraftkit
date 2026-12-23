"""server_setup.py upgrade without internet and without a real server: small made-up jars, a pretend server that says what Paper says."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import server_setup as s  # noqa: E402
import server_upgrade as u  # noqa: E402

PACK = {"pack": {"description": "x", "min_format": [94, 1], "max_format": [94, 1]}}


def jar(path: Path, name: str, version: str = "1", **files: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("plugin.yml", f"name: {name}\nversion: '{version}'\nmain: a.Main\n")
        for file, text in files.items():
            z.writestr(file.replace("__", "/"), text)
    return path


def everything(folder: Path) -> dict[str, str]:
    return {f.relative_to(folder).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(folder.rglob("*")) if f.is_file()}


class Pretend:
    """A server that starts, lists its packs and stops. It moves the world into the new folders as Paper does."""
    lines: list[str] = []
    starts = True
    folders: list[Path] = []
    process = mock.Mock(returncode=0)

    def __init__(self, folder: Path, java: str, heap: int, port: int, extra: list[str], jar: str = "paper.jar"):
        assert (folder / jar).is_file(), jar
        self.folder = folder
        type(self).folders.append(folder)
        old, new = folder / "world" / "region", folder / "world" / "dimensions" / "minecraft" / "overworld" / "region"
        if old.is_dir():
            new.parent.mkdir(parents=True)
            old.rename(new)
        names = [p.stem for p in (folder / "plugins").glob("*.jar")]
        self.lines = ["[10:00:00 INFO]: Done (5.1s)! For help, type \"help\"", *(f"[10:00:00 INFO]: [{n}] Enabling {s.describe(folder / 'plugins' / (n + '.jar'))['name']} v1.0" for n in names)] if self.starts else ["[10:00:00 ERROR]: Failed to load registries"]

    def wait(self, pattern: str, seconds: float):
        import re
        text = "\n".join([*self.lines, "There are 2 data pack(s) enabled: [vanilla (built-in)], [file/gates.zip (world)]", "Saved the game"])
        return re.search(pattern, text) if self.starts else None

    def type(self, line: str) -> None:
        pass

    def stop(self) -> bool:
        return True


class Upgrade(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        disk = mock.patch.object(u.shutil, "disk_usage", lambda _folder: mock.Mock(free=50_000_000_000))   # not the disk of whoever runs the tests
        disk.start()
        self.addCleanup(disk.stop)
        self.folder = Path(self.temp.name) / "my server"
        self.store = Path(self.temp.name) / "store"
        f = self.folder
        s.write(f / "server.properties", "level-name=world\nonline-mode=true\nserver-port=25565\nenable-rcon=true\nresource-pack=https://example.com/pack.zip\n")
        s.write(f / "version_history.json", json.dumps({"currentVersion": "1.21.11-133 (MC: 1.21.11)"}))
        s.write(f / "start.sh", "#!/bin/sh\njava -Xmx2G -jar server.jar nogui\n")
        (f / "server.jar").write_bytes(b"old paper")
        s.write(f / "logs" / "latest.log", "old\n")
        s.write(f / "plugins" / "Homemade" / "logs" / "deaths.txt", "Bob\n")
        head = struct.pack(">1024I", *([1] * 7 + [0] * 1017))
        for name in ("r.0.0.mca", "r.0.1.mca"):
            (f / "world" / "region").mkdir(parents=True, exist_ok=True)
            (f / "world" / "region" / name).write_bytes(head + b"land")
        (f / "world" / "playerdata").mkdir()
        (f / "world" / "playerdata" / "a.dat").write_bytes(b"x")
        (f / "world" / "datapacks").mkdir()
        with zipfile.ZipFile(f / "world" / "datapacks" / "gates.zip", "w") as z:
            z.writestr("pack.mcmeta", json.dumps(PACK))
            z.writestr("data/gates/predicate/near.json", json.dumps({"condition": "minecraft:random_chance", "chance": 0.5}))
        jar(f / "plugins" / "LuckPerms-old.jar", "LuckPerms", "5.4")
        jar(f / "plugins" / "vote.jar", "Votifier", "3")
        jar(f / "plugins" / "homemade.jar", "Homemade", "0.1")
        s.write(f / "plugins" / "DiscordSRV" / "config.yml", "BotToken: \"secret\"\nother: 1\n")
        # files of the new version, with checksums that fit them
        raw = json.loads(json.dumps(s.raw_table()))
        self.store.mkdir()
        entry = next(x for x in raw["plugins"]["luckperms"]["files"] if "26.3" in x["for"])
        made = jar(self.store / entry["file"], "LuckPerms", "5.5")
        entry["hash"] = "sha256:" + hashlib.sha256(made.read_bytes()).hexdigest()
        paper = raw["versions"]["26.3"]["paper"]
        (self.store / paper["file"]).write_bytes(b"new paper")
        paper["hash"] = "sha256:" + hashlib.sha256(b"new paper").hexdigest()
        self.asked: dict = {}
        Pretend.starts, Pretend.folders, self.free = True, [], 0
        for target, name, value in ((s, "raw_table", lambda: raw), (s, "Server", Pretend), (u, "ask_modrinth", lambda files, to: self.asked), (s, "java_version", lambda java: 25), (s, "free_memory", lambda: self.free), (s, "java_for", lambda folder, wanted=0: "java"),
                                    (u, "visit", lambda port, version: {"joined": True, "place": [0, 70, 0], "health": 20, "why": ""}), (u.time, "sleep", lambda seconds: None), (u, "running", lambda folder: False)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def run_tool(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = s.main(["upgrade", str(self.folder), "--to", "26.3", "--store", str(self.store), *argv])
        return code, out.getvalue()

    def test_too_little_disk_is_said_before_anything_is_copied(self):
        before = everything(self.folder)
        with mock.patch.object(u.shutil, "disk_usage", lambda _folder: mock.Mock(free=1_000_000)):
            code, text = self.run_tool("--accept-eula")
        self.assertEqual(code, 2)
        self.assertIn("Not enough room", text)
        self.assertEqual(everything(self.folder), before)

    def test_too_little_memory_is_said_before_anything_is_copied(self):
        self.free = 900
        before = everything(self.folder)
        code, text = self.run_tool("--accept-eula")
        self.assertEqual(code, 2)
        self.assertIn("Only 900 MB", text)
        self.assertEqual((everything(self.folder), Pretend.folders), (before, []))
        self.assertEqual([p.name for p in self.folder.parent.iterdir() if p.name.startswith(self.folder.name + "-")], [])

    def test_the_look_changes_nothing_and_names_every_plugin(self):
        before = everything(self.folder)
        code, text = self.run_tool()
        self.assertEqual(code, 0)
        self.assertEqual(everything(self.folder), before)
        self.assertRegex(text, r"LuckPerms +5\.4 +v?5\.\S+ +new file")
        self.assertRegex(text, r"Votifier +3 +no file for 26\.3 yet")
        self.assertRegex(text, r"Homemade +0\.1 +not found at Modrinth")
        for part in ("gates.zip: made for 1.21.11", "example.com", "never go back", "14 pieces of land, 1 players", "enough"):
            self.assertIn(part, text)
        self.assertIn("Chưa có gì bị thay đổi", self.run_tool("--language", "vi")[1])

    def test_a_plugin_that_modrinth_knows(self):
        digest = hashlib.sha512((self.folder / "plugins" / "homemade.jar").read_bytes()).hexdigest()
        self.asked = {digest: {"version": "0.2", "file": "homemade-0.2.jar", "size": 5000, "url": "https://x/y", "hash": "sha512:0"}}
        self.assertRegex(self.run_tool()[1], r"Homemade +0\.1 +0\.2 +new file \(from Modrinth\)")

    def test_trial_swap_and_way_back(self):
        before = everything(self.folder)
        code, text = self.run_tool("--accept-eula")
        self.assertEqual(code, 0, text)
        self.assertEqual(everything(self.folder), before, "the real server is not touched by a trial")
        copy = self.folder.with_name("my server-trial-26.3")
        self.assertEqual((copy / "server.jar").read_bytes(), b"new paper", "under the name that the start script of the owner uses")
        self.assertEqual(sorted(p.name for p in (copy / "plugins").glob("*.jar")), sorted([next(self.store.glob("LuckPerms*.jar")).name, "homemade.jar", "vote.jar"]))
        self.assertNotIn("secret", (copy / "plugins" / "DiscordSRV" / "config.yml").read_text())
        props = s.read_properties(copy)
        self.assertEqual((props["online-mode"], props["white-list"], props["enable-rcon"]), ("false", "false", "false"))
        self.assertFalse((copy / "logs").exists())
        self.assertTrue((copy / "plugins" / "Homemade" / "logs" / "deaths.txt").is_file(), "a folder of the same name inside a plugin is data")
        with zipfile.ZipFile(copy / "world" / "datapacks" / "gates.zip") as z:
            self.assertIn("type", json.loads(z.read("data/gates/predicate/near.json")))
        for part in ("A test player joined", "The world is complete: 14 pieces of land, before 14", "gates.zip: translated and loaded", "3 of 3 plugins work"):
            self.assertIn(part, text)

        code, text = self.run_tool("--swap")
        self.assertEqual(code, 0, text)
        kept = self.folder.with_name("my server-before-26.3")
        self.assertEqual(everything(kept), before, "the way back is the untouched old folder")
        self.assertFalse(copy.exists())
        self.assertIn("secret", (self.folder / "plugins" / "DiscordSRV" / "config.yml").read_text())
        now = s.read_properties(self.folder)
        self.assertEqual((now["online-mode"], now["enable-rcon"], now["white-list"]), ("true", "true", "false"), "26.3 would shut the door without this line")
        self.assertEqual(Pretend.folders[-1], self.folder)

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(s.main(["upgrade", str(self.folder), "--back"]), 0)
        self.assertEqual(everything(self.folder), before)
        self.assertTrue(self.folder.with_name("my server-with-26.3").is_dir())

    def test_swap_needs_a_good_trial_of_the_same_plugins(self):
        self.assertIn("no trial yet", self.run_tool("--swap")[1])
        self.run_tool("--accept-eula")
        jar(self.folder / "plugins" / "later.jar", "Later")
        self.assertIn("have changed since the trial", self.run_tool("--swap")[1])
        (self.folder / "plugins" / "later.jar").unlink()
        with mock.patch.object(u, "running", lambda folder: True):
            self.assertIn("still running", self.run_tool("--swap")[1])
        self.assertTrue((self.folder / "server.jar").is_file())

    def test_a_start_that_fails_brings_the_old_server_back(self):
        self.run_tool("--accept-eula")
        before = everything(self.folder)
        Pretend.starts = False
        code, text = self.run_tool("--swap")
        self.assertEqual(code, 1)
        self.assertIn("old server is back", text)
        self.assertEqual(everything(self.folder), before)
        self.assertEqual([p.name for p in self.folder.parent.iterdir() if p.name.startswith("my server")], ["my server"])

    def test_a_trial_that_fails_says_why(self):
        Pretend.starts = False
        code, text = self.run_tool("--accept-eula")
        self.assertEqual(code, 1)
        self.assertIn("BAD It does not start with 26.3", text)
        self.assertIn("Failed to load registries", text)
        self.assertIn("real server was not touched", text)
        self.assertIn("The trial had problems", self.run_tool("--swap")[1])

    def test_a_database_outside_the_folder_is_not_shared_in_silence(self):
        s.write(self.folder / "plugins" / "LuckPerms" / "config.yml", "server: x\nstorage-method: MySQL\n")
        self.assertIn("database outside the folder", self.run_tool()[1])
        code, text = self.run_tool("--accept-eula")
        self.assertEqual(code, 2)
        self.assertIn("--database-saved", text)
        self.assertEqual(self.run_tool("--accept-eula", "--database-saved")[0], 0)

    def test_not_backwards_and_not_twice(self):
        s.write(self.folder / "version_history.json", json.dumps({"currentVersion": "26.3-277 (MC: 26.3)"}))
        code, text = self.run_tool()
        self.assertEqual(code, 2)
        self.assertIn("runs 26.3 already", text)

    def test_a_server_of_ours_gets_its_new_start_files(self):
        plan = {"kind": "smp", "name": "A", "players": 5, "host_gb": None, "heap_mb": 1500, "bedrock": False, "offline": False, "language": "vi", "owner": "", "plugins": ["luckperms"], "notes": [], "open": []}
        s.write(self.folder / s.MARK, json.dumps({"made_with": "server_setup.py", "plan": plan, "kept": {}, "first_start": True}))
        (self.folder / "server.jar").rename(self.folder / "paper.jar")
        for name, text in s.start_scripts(plan, 25).items():
            (self.folder / name).write_text(text, newline="")
        code, text = self.run_tool("--accept-eula")
        self.assertEqual(code, 0, text)
        self.assertIn("Người chơi thử đã vào được", text)
        copy = self.folder.with_name("my server-trial-26.3")
        self.assertIn("UseCompactObjectHeaders", (copy / "start.sh").read_text())
        self.assertIn("-Xmx1500M", (copy / "start.sh").read_text())
        self.assertEqual(json.loads((copy / s.MARK).read_text(encoding="utf-8"))["plan"]["minecraft"], "26.3")


class Quiet(unittest.TestCase):
    def test_nobody_outside_reaches_the_copy_with_a_phone(self):
        with tempfile.TemporaryDirectory() as t:
            file = Path(t) / "plugins/Geyser-Spigot/config.yml"
            s.write(file, "bedrock:\n  # the address 0.0.0.0 means all\n  address: 0.0.0.0\n  port: 19132\njava:\n  address: auto\n")
            s.write(Path(t) / "server.properties", "online-mode=true\n")
            u.hush(Path(t))
            self.assertEqual(file.read_text(encoding="utf-8"), "bedrock:\n  # the address 0.0.0.0 means all\n  address: 127.0.0.1\n  port: 19142\njava:\n  address: auto\n")
            self.assertEqual(s.read_properties(Path(t))["online-mode"], "false")


class Counting(unittest.TestCase):
    def test_land_is_counted_in_old_and_new_folders(self):
        with tempfile.TemporaryDirectory() as t:
            for place, n in (("world/region", 3), ("world_nether/DIM-1/region", 2), ("world/dimensions/minecraft/the_end/region", 5), ("world/entities", 9)):
                (Path(t) / place).mkdir(parents=True)
                (Path(t) / place / "r.0.0.mca").write_bytes(struct.pack(">1024I", *([7] * n + [0] * (1024 - n))))
            self.assertEqual(u.chunks(Path(t)), 10)

    @unittest.skipIf(sys.platform == "win32", "the lock of Unix")
    def test_a_running_server_holds_its_world(self):
        import subprocess
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "world").mkdir()
            lock = Path(t) / "world" / "session.lock"
            lock.write_bytes(b"\xe2\x98\x83")
            self.assertFalse(u.running(Path(t)))
            other = subprocess.Popen([sys.executable, "-c", "import fcntl,sys\nf=open(sys.argv[1],'r+b'); fcntl.lockf(f, fcntl.LOCK_EX); print('held', flush=True); sys.stdin.read()", str(lock)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            other.stdout.readline()
            self.assertTrue(u.running(Path(t)))
            other.communicate(b"")
            self.assertFalse(u.running(Path(t)))


if __name__ == "__main__":
    unittest.main()
