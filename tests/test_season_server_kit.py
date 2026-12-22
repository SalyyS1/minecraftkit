"""Backup, restore, deploy and rollback of showcase/ops against a small fake server on 127.0.0.1."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import socket
import struct
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "showcase" / "ops" / "seasons.py"
if not SOURCE.is_file():
    raise unittest.SkipTest("showcase/ops is not part of this copy of the kit")
SPEC = importlib.util.spec_from_file_location("season_server_kit", SOURCE)
kit_module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(kit_module)
Refused = kit_module.Refused


class FakeServer:
    """Answers the server list ping and RCON; `up` follows start and stop."""

    def __init__(self, root: Path):
        self.root, self.up, self.commands, self.broken_plugin, self.broken_world = root, True, [], None, None
        self.save_reply = "Saved the game"
        self.sockets = [socket.create_server(("127.0.0.1", 0)) for _ in range(2)]
        self.port, self.rcon_port = (s.getsockname()[1] for s in self.sockets)
        for sock, handler in zip(self.sockets, (self.ping, self.rcon)):
            threading.Thread(target=self.serve, args=(sock, handler), daemon=True).start()

    def serve(self, sock, handler) -> None:
        while True:
            try:
                connection = sock.accept()[0]
            except OSError:
                return
            with connection:
                if self.healthy():
                    try:
                        handler(connection)
                    except (OSError, struct.error):
                        pass

    def healthy(self) -> bool:
        return self.up and not (self.broken_world and (self.root / "data" / "world" / self.broken_world).exists())

    def ping(self, c) -> None:
        c.recv(64)
        c.sendall(b"\x40\x00\x3e" + json.dumps({"version": {"name": "Paper"}, "players": {"online": 0, "max": 5}}).encode())
        c.recv(1)

    def rcon(self, c) -> None:
        while True:
            head = c.recv(4)
            if not head:
                return
            data = c.recv(struct.unpack("<i", head)[0])
            ident, kind = struct.unpack("<ii", data[:8])
            body = data[8:-2].decode()
            reply = ""
            if kind == 3:
                ident = ident if body == "secret" else -1
            else:
                self.commands.append(body)
                if body.startswith("save-all"):
                    (self.root / "data" / "world" / "level.dat").write_bytes(b"level")
                    reply = self.save_reply
                if body == "plugins":
                    names = [kit_module.plugin_info(p)[0] for p in (self.root / "data" / "plugins").glob("*.jar")]
                    reply = "Plugins: " + ", ".join(n for n in names if n != self.broken_plugin)
            payload = struct.pack("<ii", ident, 0) + reply.encode() + b"\0\0"
            c.sendall(struct.pack("<i", len(payload)) + payload)

    def close(self) -> None:
        for s in self.sockets:
            s.close()


def plugin(path: Path, name: str, version: str) -> Path:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("plugin.yml", f"name: {name}\nversion: '{version}'\nmain: a.B\n")
    return path


class SeasonServerKitTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.server = FakeServer(self.root)
        self.addCleanup(self.server.close)
        (self.root / "seasons.conf").write_text(f"# test\nMODE=docker\nPORT={self.server.port}\nRCON_PORT={self.server.rcon_port}\nHEALTH_TIMEOUT=2\nKEEP_RECENT=2\nKEEP_DAILY=0\nKEEP_WEEKLY=0\n")
        self.lines: list[str] = []
        self.kit = kit_module.Kit(self.root, say=self.lines.append)
        self.kit.own = lambda path: None
        self.kit.control = lambda action: setattr(self.server, "up", action == "start")
        self.kit.init()
        self.kit.password_file.write_text("secret\n")
        world = self.root / "data" / "world"
        (world / "region").mkdir(parents=True)
        (world / "level.dat").write_bytes(b"level")
        (world / "region" / "r.0.0.mca").write_bytes(b"old blocks")
        (self.root / "data" / "logs").mkdir()
        (self.root / "data" / "logs" / "latest.log").write_text("fine\n")

    def test_backup_freezes_saves_and_leaves_out_rebuildable_folders(self) -> None:
        archive = self.kit.backup()
        self.assertEqual(self.server.commands, ["save-off", "save-all flush", "save-on"])
        with kit_module.tarfile.open(archive) as tar:
            names = tar.getnames()
        self.assertIn("data/world/region/r.0.0.mca", names)
        self.assertFalse([n for n in names if "logs" in n])
        self.kit.check_sum(archive)

    def test_first_backup_of_a_new_server_works_before_level_dat_exists(self) -> None:
        (self.root / "data" / "world" / "level.dat").unlink()
        self.assertTrue(self.kit.backup().is_file())
        (self.root / "data" / "world" / "level.dat").unlink()
        self.server.up = False
        with self.assertRaisesRegex(Refused, "no world"):
            self.kit.backup()

    def test_failed_save_turns_saving_on_again_and_leaves_no_file(self) -> None:
        self.server.save_reply = ""
        with self.assertRaisesRegex(Refused, "did not confirm"):
            self.kit.backup()
        self.assertEqual(self.server.commands[-1], "save-on")
        self.assertEqual(list(self.kit.backups.iterdir()), [])

    def test_restore_brings_back_the_old_world_and_keeps_the_replaced_one(self) -> None:
        archive = self.kit.backup()
        region = self.root / "data" / "world" / "region" / "r.0.0.mca"
        region.write_bytes(b"griefed")
        with self.assertRaisesRegex(Refused, "add --yes"):
            self.kit.restore("latest", yes=False)
        self.assertEqual(region.read_bytes(), b"griefed")
        self.kit.restore(archive.name, yes=True)
        self.assertEqual(region.read_bytes(), b"old blocks")
        replaced = next(self.root.glob("data.before-restore-*"))
        self.assertEqual((replaced / "world/region/r.0.0.mca").read_bytes(), b"griefed")
        self.assertTrue(self.server.up)

    def test_restore_refuses_a_damaged_backup(self) -> None:
        archive = self.kit.backup()
        archive.write_bytes(archive.read_bytes()[:-9])
        with self.assertRaisesRegex(Refused, "checksum"):
            self.kit.restore("latest", yes=True)

    def test_restore_undoes_itself_when_the_server_stays_down(self) -> None:
        marker = self.root / "data" / "world" / "poison"
        marker.touch()
        archive = self.kit.backup()
        marker.unlink()
        self.server.broken_world = "poison"
        with self.assertRaisesRegex(Refused, "up again with the previous data"):
            self.kit.restore(archive.name, yes=True)
        self.assertFalse(marker.exists())
        self.assertTrue(self.server.healthy())

    def test_rotation_keeps_recent_daily_and_weekly_files(self) -> None:
        names = [f"seasons-202601{day:02d}-{hour:02d}0000.tar.gz" for day in range(1, 29) for hour in (0, 12)]
        kept = sorted(kit_module.keep([*names, "notes.txt"], recent=3, daily=3, weekly=3))
        self.assertEqual(kept, [f"seasons-202601{t}0000.tar.gz" for t in ("18-12", "25-12", "26-12", "27-12", "28-00", "28-12")])

    def test_deploy_dry_run_and_checksum_change_nothing(self) -> None:
        jar = plugin(self.root / "new.jar", "Greeter", "2")
        self.kit.deploy(jar, None, dry_run=True)
        with self.assertRaisesRegex(Refused, "checksum mismatch"):
            self.kit.deploy(jar, "0" * 64, dry_run=False)
        self.assertEqual(list((self.root / "data/plugins").iterdir()), [])
        self.assertTrue(self.server.up)

    def test_deploy_replaces_the_jar_with_the_same_plugin_name(self) -> None:
        plugins = self.root / "data" / "plugins"
        plugin(plugins / "greeter-1.0.jar", "Greeter", "1")
        jar = plugin(self.root / "new.jar", "Greeter", "2")
        self.kit.deploy(jar, hashlib.sha256(jar.read_bytes()).hexdigest(), dry_run=False)
        self.assertEqual([p.name for p in plugins.glob("*.jar")], ["Greeter.jar"])
        self.kit.rollback()
        self.assertEqual([p.name for p in plugins.glob("*.jar")], ["greeter-1.0.jar"])

    def test_deploy_rolls_back_when_the_plugin_does_not_run(self) -> None:
        plugins = self.root / "data" / "plugins"
        plugin(plugins / "greeter-1.0.jar", "Greeter", "1")
        (plugins / "Greeter").mkdir()
        (plugins / "Greeter" / "config.yml").write_text("season: spring\n")
        control = self.kit.control

        def start_and_break(action: str) -> None:
            control(action)
            if action == "start" and (plugins / "Greeter.jar").exists():
                (plugins / "Greeter" / "config.yml").write_text("season: migrated\n")
                (self.root / "data/logs/latest.log").write_text("[ERROR]: Error occurred while enabling Greeter v2 (Is it up to date?)\n")
            elif action == "start":
                (self.root / "data/logs/latest.log").write_text("fine\n")

        self.kit.control = start_and_break
        with self.assertRaisesRegex(Refused, "rolled back"):
            self.kit.deploy(plugin(self.root / "new.jar", "Greeter", "2"), None, dry_run=False)
        self.assertEqual([p.name for p in plugins.glob("*.jar")], ["greeter-1.0.jar"])
        self.assertEqual((plugins / "Greeter" / "config.yml").read_text(), "season: spring\n")

    def test_shipped_settings_file_is_readable_and_pins_paper(self) -> None:
        shipped = kit_module.Kit(SOURCE.parent, say=self.lines.append)
        self.assertEqual(shipped.conf["EULA"], "false")
        self.assertRegex(shipped.conf["PAPER_SHA256"], r"^[0-9a-f]{64}$")
        self.assertIn(shipped.conf["PAPER_SHA256"], shipped.conf["PAPER_URL"])

    def test_paper_download_with_a_wrong_checksum_is_thrown_away(self) -> None:
        (self.root / "download").write_bytes(b"not paper")
        (self.root / "paper.jar").write_bytes(b"current")
        self.kit.conf.update(PAPER_URL=(self.root / "download").as_uri(), PAPER_SHA256="0" * 64)
        with self.assertRaisesRegex(Refused, "nothing was replaced"):
            self.kit.fetch_paper()
        self.assertEqual((self.root / "paper.jar").read_bytes(), b"current")

    def test_lock_refuses_a_second_operator(self) -> None:
        with self.kit.lock(), self.assertRaisesRegex(Refused, "another seasons.py"):
            with self.kit.lock():
                pass

    def test_wrong_password_is_named(self) -> None:
        self.kit.password_file.write_text("wrong\n")
        with self.assertRaisesRegex(Refused, "refused the password"):
            self.kit.rcon("list")


if __name__ == "__main__":
    unittest.main()
