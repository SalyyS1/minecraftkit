"""mckit deploy against a pretend panel: files in a temporary folder, the client API of Pterodactyl on 127.0.0.1. No real panel is involved."""
from __future__ import annotations

import argparse
import contextlib
import http.server
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.parse
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import numpy  # noqa: F401
    import PIL  # noqa: F401
except ImportError as error:
    raise unittest.SkipTest(f"needs numpy and Pillow: {error}")

import mckit  # noqa: E402
import mckit_deploy  # noqa: E402

KEY = "ptlc_" + "k" * 40


class FakePanel:
    """One server. It 'starts' when its main world has the data pack, unless told to fail."""

    def __init__(self, root: Path):
        self.root, self.state, self.fails, self.commands, self.requests = root, "running", False, [], []
        panel = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def answer(self, code=200, value=None, raw=None):
                body = raw if raw is not None else json.dumps(value).encode() if value is not None else b""
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def handle_all(self):
                url = urllib.parse.urlparse(self.path)
                query = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                panel.requests.append((self.command, url.path))
                if url.path == "/upload":                              # the signed address of the node: no key must arrive here
                    assert "Authorization" not in self.headers
                    name = re.search(rb'filename="([^"]+)"', body)[1].decode()
                    content = body.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n--", 1)[0]
                    (panel.at(query["directory"]) / name).write_bytes(content)
                    return self.answer()
                if self.headers.get("Authorization") != f"Bearer {KEY}":
                    return self.answer(403, {"errors": [{"detail": "no"}]})
                path = url.path.removeprefix("/api/client")
                if path == "":
                    return self.answer(value={"data": [{"attributes": {"identifier": "abc", "name": "Survival"}}]})
                path = path.removeprefix("/servers/abc")
                data = json.loads(body) if body and self.headers.get("Content-Type") == "application/json" else None
                if path == "":
                    return self.answer(value={"attributes": {"name": "Survival", "feature_limits": {"backups": 1}}})
                if path == "/resources":
                    return self.answer(value={"attributes": {"current_state": panel.state}})
                if path == "/power":
                    panel.power(data["signal"])
                    return self.answer(204)
                if path == "/command":
                    panel.command(data["command"])
                    return self.answer(204)
                if path == "/backups":
                    return self.answer(value={"data": []} if self.command == "GET" else {"attributes": {"uuid": "b1"}})
                if path == "/backups/b1":
                    return self.answer(value={"attributes": {"completed_at": "now", "is_successful": True}})
                if path == "/files/list":
                    folder = panel.at(query["directory"])
                    if not folder.is_dir():
                        return self.answer(404, {})
                    return self.answer(value={"data": [{"attributes": {"name": f.name, "is_file": f.is_file(), "size": f.stat().st_size}} for f in folder.iterdir()]})
                if path == "/files/contents":
                    file = panel.at(query["file"])
                    return self.answer(raw=file.read_bytes()) if file.is_file() else self.answer(404, {})
                if path == "/files/write":
                    panel.at(query["file"]).write_bytes(body)
                    return self.answer(204)
                if path == "/files/upload":
                    return self.answer(value={"attributes": {"url": f"http://127.0.0.1:{panel.port}/upload?token=x"}})
                if path == "/files/create-folder":
                    (panel.at(data["root"]) / data["name"]).mkdir()
                    return self.answer(204)
                if path == "/files/rename":
                    for f in data["files"]:
                        panel.at(f["from"]).rename(panel.at(f["to"]))
                    return self.answer(204)
                if path == "/files/decompress":
                    with zipfile.ZipFile(panel.at(data["root"]) / data["file"]) as z:
                        z.extractall(panel.at(data["root"]))
                    return self.answer(204)
                if path == "/files/delete":
                    for f in data["files"]:
                        (panel.at(data["root"]) / f).unlink()
                    return self.answer(204)
                return self.answer(404, {"path": path})
            do_GET = do_POST = do_PUT = handle_all
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_port
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def at(self, path: str) -> Path:
        found = (self.root / path.lstrip("/")).resolve()
        assert found == self.root or self.root in found.parents, path
        return found

    def log(self, text: str) -> None:
        with (self.root / "logs/latest.log").open("a") as f:
            f.write(text + "\n")

    def power(self, signal: str) -> None:
        self.state = {"start": "running", "stop": "offline"}[signal]
        if signal == "start":
            (self.root / "logs/latest.log").write_text("")
            self.log("[10:00:00 ERROR]: Failed to load function harbour_town:give/x" if self.fails else "[10:00:00 INFO]: ok")
            self.log('[10:00:01 INFO]: Done (3.1s)! For help, type "help"')

    def command(self, line: str) -> None:
        self.commands.append(line)
        if line.startswith("datapack list"):
            world = re.search(r"^level-name=(.*)$", (self.root / "server.properties").read_text(), re.M)[1]
            packs = ", ".join(f"[file/{f.name} (world)]" for f in (self.root / world / "datapacks").glob("*.zip"))
            self.log(f"[10:00:02 INFO]: There are 2 data pack(s) enabled: [vanilla (built-in)], {packs}")


def tree(root: Path) -> dict:
    return {f.relative_to(root).as_posix(): f.read_bytes() for f in root.rglob("*") if f.is_file() and "logs" not in f.parts and not any(p.startswith("mckit-before") for p in f.parts)}


class Deploy(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.base = Path(cls.temp.name).resolve()
        for patch in (mock.patch.dict(os.environ, {"MCKIT_CACHE": str(cls.base / "cache"), "MCKIT_PRIVATE_DIR": str(cls.base / "private")}), mock.patch.object(mckit_deploy, "WAIT", 0.01)):
            patch.start()
            cls.addClassCleanup(patch.stop)
        for name in ("MCKIT_PANEL_TOKEN", "MCKIT_SFTP_PASSWORD", "DISPLAY", "WAYLAND_DISPLAY"):
            os.environ.pop(name, None)
        cls.project = cls.base / "project"
        cls.call("new", "Harbour Town", "--theme", "summer harbour", "--folder", str(cls.project))

    def setUp(self) -> None:
        shutil.rmtree(self.base / "private", ignore_errors=True)
        root = self.base / "server"
        shutil.rmtree(root, ignore_errors=True)
        for folder in ("logs", "plugins", "world/region"):
            (root / folder).mkdir(parents=True)
        (root / "server.properties").write_text("# mine\nmotd=My server\nlevel-name=world\nlevel-type=minecraft\\:normal\ndifficulty=hard\nresource-pack=\n")
        (root / "world/region/r.0.0.mca").write_bytes(b"old world")
        (root / "version_history.json").write_text('{"currentVersion": "1.21.11-133-abc (MC: 1.21.11)"}')
        self.panel = FakePanel(root)
        self.addCleanup(self.panel.httpd.server_close)
        self.addCleanup(self.panel.httpd.shutdown)
        self.root = root

    @classmethod
    def call(cls, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = mckit.main(list(args))
        return code, out.getvalue()

    def deploy(self, *args: str) -> tuple[int, str]:
        code, text = self.call("deploy", "--project", str(self.project), *args)
        self.assertNotIn(KEY, text, "the key is never printed")
        return code, text

    def with_key(self) -> None:
        code, text = self.deploy("--key")
        self.assertEqual(code, 0)
        self.assertIn("Do not paste the key into the chat", text)
        file = self.base / "private/harbour_town.key.txt"
        self.assertTrue(file.is_file())
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o600)
        file.write_text(KEY + "\n")

    def plan(self, *args: str) -> str:
        before = tree(self.root)
        code, text = self.deploy("--panel", f"http://127.0.0.1:{self.panel.port}", *args)
        self.assertEqual(code, 0, text)
        self.assertEqual(tree(self.root), before, "a plan changes nothing")
        self.assertEqual({m for m, _ in self.panel.requests}, {"GET"})
        return re.search(r"--yes (\w+)", text)[1]

    def test_plan_then_yes_then_rollback(self) -> None:
        self.assertIn("--key", self.deploy("--panel", f"http://127.0.0.1:{self.panel.port}")[1])
        self.with_key()
        before = tree(self.root)
        code = self.plan()
        self.assertEqual(self.deploy("--yes", "000000")[0], 2, "only the code of the present plan works")
        self.assertEqual(tree(self.root), before)
        result, text = self.deploy("--yes", code)
        self.assertEqual(result, 0, text)
        text = (self.root / "server.properties").read_text()
        self.assertIn("level-name=harbour_town_spawn\n", text)
        for untouched in ("# mine\n", "motd=My server\n", "difficulty=hard\n", "resource-pack=\n"):
            self.assertIn(untouched, text)
        self.assertEqual((self.root / "world/region/r.0.0.mca").read_bytes(), b"old world")
        self.assertTrue((self.root / "harbour_town_spawn/datapacks/harbour_town-data.zip").is_file())
        self.assertFalse((self.root / "harbour_town_spawn.zip").exists())
        self.assertIn("function harbour_town:map/setup", self.panel.commands)
        self.assertEqual(self.panel.state, "running")
        # a second time the world stays, because people may have built in it
        (self.root / "harbour_town_spawn/region/played.mca").write_bytes(b"new house")
        self.panel.requests.clear()
        self.assertEqual(self.deploy("--yes", self.plan())[0], 0)
        self.assertEqual((self.root / "harbour_town_spawn/region/played.mca").read_bytes(), b"new house")
        self.assertEqual(self.deploy("--rollback")[0], 0)
        self.assertTrue((self.root / "harbour_town_spawn/region/played.mca").is_file())

    def test_plugins_with_their_settings_go_up_and_come_back(self) -> None:
        extra = self.project / "extra/plugins"
        for name, body in {"Boss.jar": b"jar", "Boss/config.yml": b"new", "Known/config.yml": b"new", "Known/more/a.yml": b"new"}.items():
            (extra / name).parent.mkdir(parents=True, exist_ok=True)
            (extra / name).write_bytes(body)
        self.addCleanup(shutil.rmtree, extra)
        (self.root / "plugins/Known").mkdir()
        (self.root / "plugins/Known/config.yml").write_bytes(b"theirs")
        self.with_key()
        before = tree(self.root)
        self.assertEqual(self.deploy("--yes", self.plan())[0], 0)
        for name, body in {"Boss.jar": b"jar", "Boss/config.yml": b"new", "Known/config.yml": b"new", "Known/more/a.yml": b"new"}.items():
            self.assertEqual((self.root / "plugins" / name).read_bytes(), body, name)
        self.assertIn("gamemode=adventure\n", (self.root / "server.properties").read_text())
        self.assertEqual(self.deploy("--rollback")[0], 0)
        after = {k: v for k, v in tree(self.root).items() if not k.startswith("mckit-before-")}
        self.assertEqual({k: v for k, v in after.items() if k.startswith("plugins")}, {k: v for k, v in before.items() if k.startswith("plugins")})

    def local(self, *args: str, **more) -> tuple[int, str]:
        """deploy --folder, straight at the module."""
        given = {"key": False, "panel": None, "server": None, "sftp": None, "folder": str(self.root), "pack_url": None, "keep_world": False, "new_map": False, "yes": None, "stopped": False, "rollback": False, **more}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                code = mckit_deploy.deploy(mckit_deploy.Project.find(str(self.project)), argparse.Namespace(**given))
            except mckit_deploy.Stop as e:
                code, _ = 2, print(str(e))
        return code, out.getvalue()

    def test_server_folder_on_this_computer(self) -> None:
        (self.root / "server.properties").write_bytes("# mine\nmotd=\u00a7aHi\nlevel-name=world\nserver-port=1\n".encode("latin-1"))
        before = tree(self.root)
        code, text = self.local()
        self.assertEqual(code, 0, text)
        self.assertEqual(tree(self.root), before, "a plan changes nothing")
        self.assertIn("offline", text)
        self.assertEqual(self.local(yes="000000")[0], 2)
        yes = re.search(r"--yes (\w+)", text)[1]
        with mock.patch.object(mckit_deploy.Folder, "running", return_value=True):
            code, text = self.local(yes=yes)
        self.assertEqual((code, tree(self.root)), (2, before))
        self.assertIn("still running", text)
        code, text = self.local(yes=yes, folder=None)                   # the folder is remembered
        self.assertEqual(code, 0, text)
        self.assertIn("server_setup.py", text)
        self.assertTrue((self.root / "harbour_town_spawn/datapacks/harbour_town-data.zip").is_file())
        self.assertFalse((self.root / "harbour_town_spawn.zip").exists())
        now = (self.root / "server.properties").read_bytes()
        self.assertIn(b"motd=\xa7aHi\n", now)
        self.assertIn(b"level-name=harbour_town_spawn\n", now)
        other = self.base / "other"
        other.mkdir(exist_ok=True)
        self.assertIn("not the server of the last deploy", self.local(rollback=True, folder=str(other))[1])
        self.assertEqual(self.local(rollback=True)[0], 0)
        self.assertEqual(tree(self.root), before)

    def test_server_folder_refusals(self) -> None:
        self.assertIn("no folder", self.local(folder=str(self.base / "nothing"))[1])
        self.assertIn("inside the project", self.local(folder=str(self.project / "extra"))[1])
        self.assertIn("two servers", self.local(sftp="a@b:22")[1])

    @unittest.skipIf(os.name == "nt", "the lock of another process is made with fcntl here")
    def test_a_running_server_is_recognised_by_its_open_world(self) -> None:
        lock = self.root / "world/session.lock"
        lock.write_bytes(b"x")
        self.assertFalse(mckit_deploy.is_locked(lock))
        code = "import fcntl,sys;f=open(sys.argv[1],'r+b');fcntl.lockf(f,fcntl.LOCK_EX);print('ready',flush=True);sys.stdin.read()"
        with subprocess.Popen([sys.executable, "-c", code, str(lock)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as holder:
            holder.stdout.readline()
            self.assertTrue(mckit_deploy.is_locked(lock))
            holder.stdin.close()
        self.assertFalse(mckit_deploy.is_locked(lock))

    def test_a_server_that_does_not_start_well_is_put_back(self) -> None:
        self.with_key()
        code = self.plan()
        before = tree(self.root)
        self.panel.fails = True
        result, text = self.deploy("--yes", code)
        self.assertEqual(result, 2)
        self.assertIn("Failed to load function", text)
        self.assertIn("as it was before", text)
        self.assertEqual(tree(self.root), before)
        self.assertEqual(self.panel.state, "running")

    def test_only_the_data_pack_into_the_present_world(self) -> None:
        self.with_key()
        self.assertEqual(self.deploy("--keep-world", "--yes", self.plan("--keep-world"))[0], 0)
        self.assertTrue((self.root / "world/datapacks/harbour_town-data.zip").is_file())
        self.assertIn("level-name=world\n", (self.root / "server.properties").read_text())

    def test_wrong_version_wrong_key_and_open_address_stop_early(self) -> None:
        (self.root / "version_history.json").write_text('{"currentVersion": "(MC: 1.20.4)"}')
        self.with_key()
        address = ("--panel", f"http://127.0.0.1:{self.panel.port}")
        self.assertIn("1.20.4", self.deploy(*address)[1])
        (self.base / "private/harbour_town.key.txt").write_text("ptlc_wrong")
        self.assertIn("refused the key", self.deploy(*address)[1])
        self.assertIn("https://", self.deploy("--panel", "http://panel.example.com")[1])

    def test_pack_link_has_to_be_the_present_pack(self) -> None:
        self.with_key()
        shutil.copyfile(self.project / "release/harbour_town-resources.zip", self.root / "pack.zip")
        served = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: http.server.SimpleHTTPRequestHandler(*a, directory=str(self.root)))
        threading.Thread(target=served.serve_forever, daemon=True).start()
        self.addCleanup(served.server_close)
        self.addCleanup(served.shutdown)
        link = f"http://127.0.0.1:{served.server_port}/pack.zip"
        with mock.patch.object(http.server.SimpleHTTPRequestHandler, "log_message", lambda *a: None):
            self.assertEqual(self.deploy("--pack-url", link, "--yes", self.plan("--pack-url", link))[0], 0)
            self.assertIn(f"resource-pack=http\\://127.0.0.1:{served.server_port}/pack.zip\n", (self.root / "server.properties").read_text())
            (self.root / "pack.zip").write_bytes(b"another file")
            self.assertIn("not the resource pack of this build", self.deploy()[1])


if __name__ == "__main__":
    unittest.main()
