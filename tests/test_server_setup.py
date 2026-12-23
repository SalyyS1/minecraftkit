"""server_setup.py without internet and without a real server: small made-up jars, a pretend Minecraft server on 127.0.0.1."""
from __future__ import annotations

import contextlib
import gzip
import hashlib
import io
import json
import os
import re
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import server_setup as s  # noqa: E402

DATA = s.table()


def plan(*argv: str) -> dict:
    """The plan for a command line, through the real argument reader."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = s.main(["plan", *argv, "--json"])
    if code:
        raise AssertionError(out.getvalue())
    return json.loads(out.getvalue())


def run(*argv: str) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = s.main(list(argv))
    return code, out.getvalue()


def jar(path: Path, info: str | None, java: int = 21, **files: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        if info is not None:
            z.writestr("plugin.yml", info)
        z.writestr("a/Main.class", b"\xca\xfe\xba\xbe" + struct.pack(">HH", 0, java + 44))
        for name, text in files.items():
            z.writestr(name.replace("__", "/").replace("_yml", ".yml").replace("_json", ".json"), text)
    return path


THREE_FAULTS = """[19:02:12 ERROR]: [ModernPluginLoadingStrategy] Could not load 'plugins/ShopGUIPlus-1.106.1.jar' in folder 'plugins'
org.bukkit.plugin.UnknownDependencyException: Unknown/missing dependency plugins: [Vault]. Please download and install these plugins to run 'ShopGUIPlus'.
\tat io.papermc.paper.plugin.storage.SimpleProviderStorage.enter(SimpleProviderStorage.java:39) ~[paper-1.21.11.jar:1.21.11-133]
[19:02:23 WARN]: [MythicMobs] \u2717 Configuration Error in Mechanic CustomMechanic:NULL
[19:02:23 WARN]: [MythicMobs] --| Skill: Slam | File: /home/container/plugins/MythicMobs/packs/Hell/Skills/lord.yml
[19:02:23 WARN]: [MythicMobs] --| Error Message: Failed to load custom mechanic DAMGE
[19:02:23 WARN]: [MythicMobs] --| Mechanic Line: damge{a=12} @PIR{r=6}
[19:02:31 INFO]: Done (18.402s)! For help, type "help"
[19:05:45 ERROR]: Could not pass event PlayerJoinEvent to JoinTitle v1.4.2
java.lang.NullPointerException: Cannot invoke "org.bukkit.configuration.ConfigurationSection.getString(String)" because "section" is null
\tat JoinTitle.jar/com.example.jointitle.JoinListener.onJoin(JoinListener.java:41) ~[JoinTitle.jar:?]
\tat com.destroystokyo.paper.event.executor.MethodHandleEventExecutor.execute(MethodHandleEventExecutor.java:48) ~[paper-api-1.21.11-R0.1-SNAPSHOT.jar:?]
[19:07:02 WARN]: Can't keep up! Is the server overloaded? Running 5210ms or 104 ticks behind
"""


def watchdog(frame: str = "") -> str:
    """What Paper writes when the server stood still: every line is an ERROR, and other lines stand in between."""
    report = ["-" * 30, "The server has stopped responding! This is (probably) not a Paper bug.", "\t *Especially* if it looks like HTTP or MySQL operations are occurring", "Paper version: 1.21.11-133-55000b1 (MC: 1.21.11)",
              "-" * 30, "Server thread dump (Look for plugins here before reporting to Paper!):", "-" * 30, "Current Thread: Server thread", "\tPID: 61 | Suspended: false | Native: false | State: RUNNABLE", "\tStack:",
              *([frame] if frame else []), "\t\tnet.minecraft.server.MinecraftServer.runServer(MinecraftServer.java:1371)", "-" * 30, "Entire Thread Dump:", "-" * 30, "Current Thread: Thread-9", "\tStack:",
              "\t\tCoreProtect-CE-25.0.jar//net.coreprotect.consumer.Consumer.run(Consumer.java:596)", "-" * 30]
    lines = [f"[10:00:00] [Paper Watchdog Thread/ERROR]: {x}" for x in report]
    return "\n".join([*lines[:8], "[10:00:00] [Server thread/INFO]: Stopping server", *lines[8:]])


def titles(findings) -> str:
    return "\n".join(f"{f.level} {f.title} {f.what}" for f in findings)


class Wish(unittest.TestCase):
    def test_words_in_two_languages(self):
        for words, want in {
            "mở sv sinh tồn cho 20 người, có PE, máy 6gb ram": {"kind": "survival", "players": 20, "bedrock": True, "memory": 6, "language": "vi"},
            "lam cho minh server dao bay 30 nguoi": {"kind": "skyblock", "players": 30, "language": "vi"},
            "smp for me and 8 friends": {"kind": "smp", "players": 8},
            "lobby with bedwars, cracked players": {"kind": "lobby", "offline": True},
            "boxpvp 10-40 players": {"kind": "boxpvp", "players": 40},
        }.items():
            found = s.read_wish(words)
            self.assertEqual({k: found.get(k) for k in want}, want, words)
        self.assertNotIn("offline", s.read_wish("survival for 20 players"))
        self.assertNotIn("language", s.read_wish("survival for 20 players"))

    def test_memory_and_warnings(self):
        small = plan("survival for 40 players", "--memory", "4")
        self.assertLessEqual(small["heap_mb"], 4 * 1024 - 1536)
        self.assertTrue(any("tight" in n for n in small["notes"]))
        self.assertTrue(any(n.startswith("OFFLINE MODE") for n in plan("survival", "--offline")["notes"]))
        self.assertIn("authme", plan("survival", "--offline")["plugins"])
        self.assertIn("viaversion", plan("smp", "--bedrock")["plugins"])

    def test_paid_and_unknown_plugins(self):
        code, text = run("plan", "survival", "--add", "ItemsAdder")
        self.assertEqual(code, 2)
        self.assertIn("paid plugin", text)
        self.assertIn("CraftEngine", text)
        self.assertEqual(run("plan", "survival", "--add", "NoSuchThing")[0], 2)

    def test_plan_is_a_plain_table(self):
        code, text = run("plan", "sinh tồn 20 người")
        self.assertEqual(code, 0)
        self.assertIn("cấp bậc", text)
        self.assertIn("miễn phí", text)


class Table(unittest.TestCase):
    def test_every_plugin_can_be_checked(self):
        self.assertRegex(DATA["checked"], r"^\d{4}-\d\d-\d\d$")
        for ident, p in {**DATA["plugins"], "paper": {**DATA["paper"], "why": {"en": "x", "vi": "x"}, "page": "https://papermc.io", "licence": "x", "needs": []}}.items():
            self.assertTrue(p["url"].startswith("https://"), ident)
            self.assertRegex(p["hash"], r"^(sha256:[0-9a-f]{64}|sha512:[0-9a-f]{128})$", ident)
            self.assertTrue(p["why"]["en"] and p["why"]["vi"] and p["page"].startswith("https://") and p["licence"], ident)
            self.assertGreater(p["size"], 1000, ident)
            self.assertNotIn("/", p["file"], ident)
            self.assertLessEqual(set(p.get("needs", [])), set(DATA["plugins"]), ident)

    def test_the_boss_plugins_are_there(self):
        self.assertEqual(s.with_needs(DATA, [s.find_plugin(DATA, "BossStage")]), ["bettermodel", "bossstage"])
        self.assertEqual(DATA["plugins"]["bettermodel"]["version"], DATA["plugins"]["bettermodel"]["pin"], "newer ones need Java 25")
        for ident in ("bettermodel", "bossstage"):
            self.assertIn("Java 21", DATA["plugins"][ident]["note"])
        own = DATA["plugins"]["bossstage"]
        file = ROOT / "site" / "downloads" / own["file"]
        if file.is_file():                                              # only in the repository; after a new build: server_setup.py refresh
            self.assertEqual("sha256:" + hashlib.sha256(file.read_bytes()).hexdigest(), own["hash"])
            self.assertEqual(s.newest(own, DATA["minecraft"])["size"], own["size"])

    def test_refresh_keeps_a_pinned_version(self):
        version = lambda n: {"version_number": n, "version_type": "release", "files": [{"primary": True, "filename": f"a-{n}.jar", "size": 1, "url": "https://x/a", "hashes": {"sha512": "0"}}]}      # noqa: E731
        with mock.patch.object(s, "ask", return_value=[version("3.0.0"), version("2.2.0")]):
            self.assertEqual(s.newest(DATA["plugins"]["bettermodel"], "1.21.11")["version"], "2.2.0")
            self.assertEqual(s.newest({"name": "A", "source": "modrinth:a"}, "1.21.11")["version"], "3.0.0")

    def test_kinds_have_one_plugin_per_job(self):
        for kind, k in DATA["kinds"].items():
            names = {DATA["plugins"][i]["plugin"] for i in k["plugins"]}
            for job, group in DATA["same_job"].items():
                self.assertLessEqual(len(names & set(group)), 1, f"{kind}: {job}")

    def test_needed_plugins_come_first(self):
        order = s.with_needs(DATA, ["geyser", "essentials-chat"])
        self.assertLess(order.index("vault"), order.index("essentials-chat"))
        self.assertEqual(len(order), len(set(order)))


class Yaml(unittest.TestCase):
    TEXT = "# top\na: 1\nchat:\n  # colour\n  format: '<x>'   # old\n  list:\n  - one\n  - two\n  after: true\n#locale: en\nz:\n    deep:\n        key: 5\n"

    def test_set_keeps_everything_else(self):
        text = s.set_yaml(self.TEXT, "chat/format", "&7{A}: b")
        text = s.set_yaml(text, "chat/list", ["three"])
        text = s.set_yaml(text, "locale", "vi")
        text = s.set_yaml(text, "z/deep/key", False)
        y = s.read_yaml(text)
        self.assertEqual((y["chat/format"], y["chat/list"], y["chat/after"], y["locale"], y["z/deep/key"], y["a"]), ("&7{A}: b", ["three"], "true", "vi", "false", "1"))
        self.assertIn("# colour", text)
        self.assertEqual(s.yaml_problems(text), [])

    def test_long_texts_over_several_lines(self):
        y = s.read_yaml("a:\n  t: 'one, it''s\n    two'\n  u: three\n    four\n  v: \"five \\\n    \\ six\"\n  w: |\n    x: y\n  z: 7\n")
        self.assertEqual((y["a/t"], y["a/u"], y["a/v"], y["a/z"]), ("one, it's two", "three four", "five  six", "7"))

    def test_unknown_setting_stops(self):
        for path in ("chat/formats", "key", "chat/key"):
            with self.assertRaises(s.Stop):
                s.set_yaml(self.TEXT, path, 1)

    def test_problems_with_line(self):
        for text, line, word in (
            ("a:\n\tb: 1\n", 2, "tab"), ("a: 1\nb:2\nc: 3\n", 2, "space"), ("a: 'x\nb: 2\n", 1, "never closed"), ("a: x: y\n", 1, "second colon"),
            ("a: &6Hello\n", 1, "colour"), ("a: 1\nb: 2\na: 3\n", 3, "already"), ("a:\n  b: 1\n    c: 2\n", 3, "stands under"), ("a:\n    b: 1\n  c: 2\n", 3, "line up"), ("a: %x%\n", 1, "quotes"),
        ):
            found = s.yaml_problems(text)
            self.assertTrue(found and found[0][0] == line and word in found[0][1], (text, found))

    def test_good_files_are_silent(self):
        good = "a: 'it''s fine' # x\nurl: http://x.y:80/z\nt: |\n  any: thing: here\n\tx\nl:\n- k: 1\n  v: 2\n- k: 3\n  v: 4\nm: {a: 1, b: 2}\nlong: \"one\n  two\"\ntime: 12:30\nplain: word\n  goes on\nfrench: Bonus\u00a0:\u00a0[number]\n"
        self.assertEqual(s.yaml_problems(good), [])

    def test_every_reason_exists_in_vietnamese(self):
        for kind in DATA["kinds"]:
            for extra in ([], ["--offline", "--bedrock"]):
                p = plan(kind, "--language", "vi", *extra)
                kept = {f: {k: [v, why] for k, (v, why) in values.items()} for files in s.settings(p).values() for f, _, values in files}
                text = s.guide(DATA, p, kept)
                self.assertNotRegex(text, r"no messages in|fits the kind|what matters")

    def test_own_files_are_clean(self):
        for kind in DATA["kinds"]:
            for language in ("en", "vi"):
                p = plan(kind, "--language", language, "--name", "Làng: 'Trăng' \"x\"")
                for name, text in s.own_files(p).items():
                    if name.endswith(".yml"):
                        self.assertEqual(s.yaml_problems(text), [], f"{kind} {name}")


class Rights(unittest.TestCase):
    def test_nobody_gets_everything_and_members_nothing_sharp(self):
        for kind in DATA["kinds"]:
            groups = s.rights(plan(kind))
            for name, nodes in groups.items():
                self.assertFalse([n for n in nodes if isinstance(n, str) and s.BROAD.match(n)], f"{kind} {name}")
            for name in ("default", "vip"):
                self.assertFalse([n for n in groups[name] if isinstance(n, str) and s.SHARP.match(n)], f"{kind} {name}")

    def test_groups_inherit_upwards(self):
        files = s.own_files(plan("survival"))
        for name, parent in (("vip", "default"), ("mod", "vip"), ("admin", "mod")):
            self.assertEqual(s.read_yaml(files[f"plugins/LuckPerms/yaml-storage/groups/{name}.yml"])["parents"], [parent])

    def test_menu_buttons_fit_the_window(self):
        for kind in DATA["kinds"]:
            text = s.own_files(plan(kind)).get("plugins/DeluxeMenus/gui_menus/menu.yml")
            if text:
                y = s.read_yaml(text)
                slots = [int(v) for k, v in y.items() if k.endswith("/slot")]
                self.assertEqual(len(slots), len(set(slots)), kind)
                self.assertLess(max(slots), int(y["size"]))


class Files(unittest.TestCase):
    def test_wrong_checksum_is_not_kept(self):
        with tempfile.TemporaryDirectory() as t:
            target = Path(t) / "x.jar"
            item = {"file": "x.jar", "url": "https://example.invalid/x.jar", "hash": "sha256:" + "0" * 64}
            with mock.patch.object(s.urllib.request, "urlopen", return_value=contextlib.closing(io.BytesIO(b"other"))), self.assertRaises(s.Stop):
                s.fetch(item, target)
            self.assertEqual(list(Path(t).iterdir()), [])
            with self.assertRaises(s.Stop):
                s.fetch({**item, "url": "http://example.invalid/x.jar"}, target)

    def test_ready_file_needs_no_internet(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "store").mkdir()
            (Path(t) / "store" / "x.jar").write_bytes(b"good")
            with mock.patch.object(s.urllib.request, "urlopen", side_effect=AssertionError("internet used")):
                s.fetch({"file": "x.jar", "url": "https://example.invalid", "hash": "sha256:" + hashlib.sha256(b"good").hexdigest()}, Path(t) / "x.jar", Path(t) / "store")
            self.assertEqual((Path(t) / "x.jar").read_bytes(), b"good")

    def test_names_in_server_properties(self):
        self.assertEqual(s.escape("Trăng \\ 🌙"), "Tr\\u0103ng \\u005C \\uD83C\\uDF19")

    def test_start_scripts(self):
        p = plan("survival", "--heap", "2048")
        scripts = s.start_scripts(p, 25)
        self.assertIn("-Xms2048M -Xmx2048M", scripts["start.sh"])
        self.assertIn("\r\n", scripts["start.bat"])
        self.assertNotIn("--accept", "".join(scripts.values()))
        if os.name != "nt":
            self.assertEqual(subprocess.run(["sh", "-n"], input=scripts["start.sh"], text=True, capture_output=True).returncode, 0)
        for name, text in scripts.items():
            text.encode("ascii")                                        # a window shows it before it knows about other letters
            self.assertNotRegex(text, r"@[A-Z]+@", name)
        self.assertEqual(scripts["start.bat"].count("\n"), scripts["start.bat"].count("\r\n"))
        self.assertNotIn("\r", scripts["start.sh"] + scripts["start.command"])
        self.assertRegex(scripts["start.bat"], r"if %1 LSS 25 goto old\r\n.*--list-modules")                   # Windows refuses an old Java too, before the plugins break
        self.assertIn('\r\nif exist "%~dp1..\\lib\\modules" for %%H in', scripts["start.bat"], "a stray java.exe in C:/Windows must not be copied with its folder")
        self.assertIn("-ge 25 ", scripts["start.sh"])

    @unittest.skipIf(os.name == "nt", "small shell scripts stand in for Java")
    def test_the_java_that_is_new_enough_is_taken(self):
        with tempfile.TemporaryDirectory() as t:
            def java(place: str, version: str) -> str:
                file = Path(t, place, "bin", "java")
                file.parent.mkdir(parents=True)
                file.write_text(f"#!/bin/sh\necho 'openjdk version \"{version}\"' >&2\n")
                file.chmod(0o755)
                return str(file)
            old, new = java("home", "21.0.5"), java("path", "25.0.1")
            with mock.patch.dict(os.environ, {"JAVA_HOME": str(Path(t, "home")), "PATH": str(Path(new).parent) + ":" + os.environ["PATH"]}):
                self.assertEqual(s.java_for(Path(t), 25), new)
                self.assertEqual(s.java_for(Path(t), 26), old, "nothing fits: the first one, so that its version can be told")
                self.assertEqual(s.java_for(Path(t, "path").parent / "nothing"), old)

    def test_vietnamese_words_in_a_pipe_of_windows(self):
        run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "server_setup.py"), "plan", "sinh tồn cho 20 người"], capture_output=True, env={**os.environ, "PYTHONIOENCODING": "cp1252"})
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("người", run.stdout.decode("utf-8"))

    def test_make_refuses_a_foreign_folder(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "photo.jpg").write_bytes(b"x")
            code, text = run("make", t, "survival")
            self.assertEqual(code, 2)
            self.assertIn("not empty", text)
            self.assertEqual([p.name for p in Path(t).iterdir()], ["photo.jpg"])

    def test_spawn_is_read_from_the_world(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "world").mkdir()
            (Path(t) / "world" / "level.dat").write_bytes(gzip.compress(b"abc\x0b\x00\x03pos\x00\x00\x00\x03" + struct.pack(">iii", -16, 71, 32) + b"rest"))
            self.assertEqual(s.spawn_of(Path(t)), (-16, 71, 32))

    @unittest.skipIf(os.name == "nt", "signals of Unix")
    def test_server_is_stopped_even_when_two_end_signals_come(self):
        with tempfile.TemporaryDirectory() as t:
            fake = Path(t) / "java"
            (Path(t) / "server.properties").write_text("server-port=25565\nmotd=x\n")
            fake.write_text("#!/bin/sh\necho up\nread line\nsleep 0.6\nexit 0\n")
            fake.chmod(0o755)
            code = ("import sys, signal, pathlib\nsys.path.insert(0, sys.argv[1])\nimport server_setup as s\n"
                    "def leave(*_): raise KeyboardInterrupt\nsignal.signal(signal.SIGTERM, leave)\n"
                    "v = s.Server(pathlib.Path(sys.argv[2]), sys.argv[2] + '/java', 900, 1, [])\nprint(v.process.pid, flush=True)\n"
                    "try: v.wait('never', 20)\nexcept KeyboardInterrupt: pass\nfinally: print(v.stop(), flush=True)\n")
            p = subprocess.Popen([sys.executable, "-B", "-c", code, str(ROOT / "scripts"), t], stdout=subprocess.PIPE, text=True)
            pid = int(p.stdout.readline())
            (Path(t) / "server.properties").write_text("server-ip=127.0.0.1\nserver-port=1\nmotd=x\n")          # as Paper does with --host and --port
            time.sleep(0.3)
            p.send_signal(signal.SIGTERM)
            time.sleep(0.2)
            p.send_signal(signal.SIGTERM)
            self.assertEqual(p.communicate(timeout=15)[0].strip(), "True")
            self.assertEqual((Path(t) / "server.properties").read_text(), "server-ip=\nserver-port=25565\nmotd=x\n")
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)


class Check(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        (self.folder / "server.properties").write_text("online-mode=true\nenforce-secure-profile=true\n")
        self.plugins = self.folder / "plugins"
        jar(self.plugins / "lp.jar", "name: LuckPerms\nversion: 5\nmain: a.Main\napi-version: 1.13\n")

    def look(self, java: int = 25) -> str:
        return titles(s.check(DATA, self.folder, java))

    def test_a_good_folder_is_silent(self):
        self.assertEqual(self.look(), "")

    def test_jars(self):
        jar(self.plugins / "chat.jar", "name: EssentialsChat\nversion: 2\nmain: a.Main\ndepend: [Essentials]\n")
        jar(self.plugins / "new.jar", "name: Newer\nversion: 2\nmain: a.Main\napi-version: '26.1'\n", java=25)
        jar(self.plugins / "mod.jar", None, fabric_mod_json="{}")
        (self.plugins / "mod.jar").unlink()
        with zipfile.ZipFile(self.plugins / "mod.jar", "w") as z:
            z.writestr("fabric.mod.json", "{}")
        (self.plugins / "page.jar").write_text("<html>")
        jar(self.plugins / "lp-old.jar", "name: LuckPerms\nversion: 4\nmain: a.Main\n")
        text = self.look(java=21)
        for part in ("EssentialsChat needs Essentials", "Newer is for a newer Minecraft", "Newer needs Java 25", "is a Fabric mod", "damaged or not a jar", "LuckPerms is there twice", "Vault is missing"):
            self.assertIn(part, text)

    def test_two_plugins_for_one_job(self):
        jar(self.plugins / "a.jar", "name: GriefPrevention\nversion: 2\nmain: a.Main\n")
        jar(self.plugins / "b.jar", "name: Lands\nversion: 2\nmain: a.Main\n")
        self.assertIn("RISK Two plugins for one job: GriefPrevention and Lands", self.look())

    def test_rights_prefix_and_operators(self):
        groups = self.plugins / "LuckPerms" / "yaml-storage" / "groups"
        s.write(groups / "default.yml", "name: default\npermissions:\n- '*'\n- essentials.gamemode\n- bukkit.command.reload:\n    value: false\nprefixes:\n- '&7[Member] ':\n    priority: 1\n")
        s.write(groups / "vip.yml", "name: vip\nparents:\n- admin\n")
        (self.folder / "ops.json").write_text('[{"uuid": "1", "name": "Kid", "level": 4}, {"uuid": "2", "name": "Boss", "level": 4}]')
        s.write(self.folder / s.MARK, json.dumps({"plan": {"owner": "Boss"}}))
        text = self.look()
        for part in ("Group default has *", "Every player may use essentials.gamemode", "vip inherits from admin", "Ranks have a prefix, but nothing shows it", "Kid is operator"):
            self.assertIn(part, text)
        self.assertNotIn("Boss is operator", text)
        self.assertNotIn("bukkit.command.reload", text)

    def test_rights_from_an_export(self):
        base = self.plugins / "LuckPerms"
        base.mkdir()
        self.assertIn("cannot be read", self.look())
        (base / "rights.json.gz").write_bytes(gzip.compress(json.dumps({"groups": {"vip": {"nodes": [{"type": "permission", "key": "essentials.*", "value": True}]}}}).encode()))
        self.assertIn("Group vip has essentials.*", self.look())

    def test_settings_and_offline_mode(self):
        (self.folder / "server.properties").write_text("online-mode=false\nserver-ip=10.0.0.5\nenable-rcon=true\nrcon.password=1234\n")
        s.write(self.plugins / "TAB" / "config.yml", "a: 1\nb:\n\tc: 2\n")
        text = self.look()
        for part in ("plugins/TAB/config.yml, line 3", "Offline mode without a login plugin", "server-ip is 10.0.0.5", "short password"):
            self.assertIn(part, text)
        jar(self.plugins / "am.jar", "name: AuthMe\nversion: 6\nmain: a.Main\n")
        self.assertNotIn("without a login plugin", self.look())

    def test_log(self):
        log = self.folder / "x.log"
        log.write_text("[10:00:00 ERROR]: Unknown/missing dependency plugins: [Vault]. Please\n**** FAILED TO BIND TO PORT!\n[10:00:01 WARN]: Bob moved too quickly! 1,2,3\n")
        code, text = run("check", str(log))
        self.assertEqual(code, 1)
        self.assertIn("[Vault]", text)
        self.assertIn("server-ip", text)
        self.assertIn("NOTE: moved too quickly", text)

    def test_log_names_every_fault(self):
        found = {f.kind: f for f in s.read_log(THREE_FAULTS)}
        self.assertEqual({k: f.level for k, f in found.items()}, {
            "Unknown/missing dependency plugins: [X]": "BREAKS", "Could not pass event E to X": "BREAKS", "Mythic": "BREAKS", "Can't keep up!": "NOTE"})
        vault = found["Unknown/missing dependency plugins: [X]"]
        self.assertIn("add vault", vault.todo)
        self.assertIn("VaultUnlocked", vault.todo)
        self.assertIn("ShopGUIPlus", vault.what)
        self.assertEqual(vault.suspects, [], "the trace of another error is no evidence")
        event = found["Could not pass event E to X"]
        self.assertIn("PlayerJoinEvent to JoinTitle", event.title)
        self.assertIn("settings of JoinTitle", event.todo)
        self.assertEqual(event.suspects, ["com.example.jointitle.JoinListener.onJoin(JoinListener.java:41)"])
        self.assertIn("damage", found["Mythic"].title)
        self.assertIn("lord.yml", found["Mythic"].what)
        self.assertEqual(found["Can't keep up!"].suspects, [])
        for f in found.values():
            self.assertNotRegex(f.title + f.what + f.todo, r"\b[XE]\b", "the real name stands there")

    def test_log_start_error_chat_and_unknown_error(self):
        text = "\n".join((
            "[10:00:00 ERROR]: Error occurred while enabling Homes v2.1 (Is it up to date?)",
            "java.lang.NoClassDefFoundError: com/x/Api", "\tat Homes-2.1.jar//me.a.homes.Homes.onEnable(Homes.java:20) ~[?:?]", "Caused by: java.lang.ClassNotFoundException: com.x.Api",
            "[10:00:01 INFO]: <Bob> it says OutOfMemoryError, what now",
            "[10:00:02 ERROR]: Something nobody knows", "java.lang.IllegalStateException: odd", "\tat Odd.jar//me.b.odd.Odd.run(Odd.java:7) ~[?:?]"))
        found = {f.kind: f for f in s.read_log(text)}
        self.assertIn("enabling Homes", found["Error occurred while enabling X"].title)
        self.assertEqual(found["NoSuchMethodError, NoClassDefFoundError"].suspects, ["me.a.homes.Homes.onEnable(Homes.java:20)"])
        self.assertNotIn("OutOfMemoryError", found)
        self.assertEqual((found["Unknown error"].level, found["Unknown error"].suspects), ("RISK", ["me.b.odd.Odd.run(Odd.java:7)"]))
        self.assertEqual(s.read_log("[10:00:00 INFO]: Done (3.1s)! For help, type \"help\""), [])

    def test_log_names_the_java_a_plugin_needs(self):
        found = s.read_log("[10:00:00 ERROR]: Could not load 'plugins/New.jar' in folder 'plugins'\njava.lang.UnsupportedClassVersionError: a/B has been compiled by a more recent version of the Java Runtime (class file version 69.0), this version only recognizes class file versions up to 65.0")
        self.assertEqual(len(found), 1)
        self.assertIn("needs Java 25", found[0].what)
        self.assertIn("New.jar", found[0].what)

    def test_lag_line_is_a_note_until_it_comes_often(self):
        line = "[10:00:00 WARN]: Can't keep up! Is the server overloaded? Running 2500ms or 50 ticks behind\n"
        self.assertEqual([f.level for f in s.read_log(line)], ["NOTE"])
        self.assertEqual([f.level for f in s.read_log(line * s.OFTEN)], ["RISK"])

    def test_first_start_on_a_busy_computer(self):
        """The report of the watchdog is not counted line by line; a real error next to it still is."""
        class Pretend:
            process, lines = mock.Mock(returncode=0), []
            wait, stop, type = (lambda *_: True), (lambda *_: True), (lambda *_: None)
        s.write(self.folder / s.MARK, json.dumps({"plan": {"plugins": [], "heap_mb": 900}, "kept": {}, "first_start": True}))
        s.write(self.folder / "eula.txt", "eula=true\n")
        for more, errors in (("", "0 errors"), ("\n[10:00:03 ERROR]: Could not pass event A to B v1", "1 errors")):
            Pretend.lines = ["[10:00:00 INFO]: Done (3.1s)!", *(watchdog() + more).splitlines()]
            with mock.patch.object(s, "Server", lambda *_: Pretend()), mock.patch.object(s, "java_version", return_value=99), mock.patch.object(s, "java_for", return_value="java"), mock.patch.object(s.time, "sleep"):
                code, text = run("start", str(self.folder), "--port", "1")
            self.assertEqual(code, 1)
            self.assertIn(errors, text)
            self.assertIn("BAD this computer was too busy", text)
            self.assertIn("run the same command again", text)
            self.assertNotIn("PID", text)

    def test_watchdog_report_is_one_finding(self):
        busy = s.read_log(watchdog())
        self.assertEqual(len(busy), 1, titles(busy))
        self.assertIn("too busy", busy[0].what)
        self.assertIn("try again", busy[0].todo)
        self.assertEqual(busy[0].suspects, [], "CoreProtect only waits in its own thread")
        guilty = s.read_log(watchdog("\t\tWarps-1.2.jar//me.c.warps.Db.load(Db.java:9)"))
        self.assertEqual(guilty[0].suspects, ["me.c.warps.Db.load(Db.java:9)"])
        self.assertIn("Warps", guilty[0].what)
        rest, reports = s.split_reports((watchdog() + "\n[10:00:03 ERROR]: Could not pass event A to B v1").splitlines())
        self.assertEqual((len(rest), len(reports)), (2, 1), "a real error after the report is still seen")

    def test_add_refuses_a_second_plugin_for_a_job(self):
        jar(self.plugins / "a.jar", "name: Lands\nversion: 2\nmain: a.Main\n")
        code, text = run("add", "GriefPrevention", "--folder", str(self.folder))
        self.assertEqual(code, 2)
        self.assertIn("Lands already does this job", text)


    def test_add_writes_settings_but_never_over_existing_ones(self):
        s.write(self.plugins / "Essentials" / "motd.txt", "mine\n")
        source = {"config.yml": "\n".join(s.to_yaml(s.nest({k: 0 for _, _, v in s.settings(plan("survival"))["essentials"] for k in v})) + ["locale: en"])}
        with tempfile.TemporaryDirectory() as store:
            data = json.loads(json.dumps(DATA))
            for ident, info in (("vault", "name: Vault\nversion: 2\nmain: a.Main\n"), ("essentials", "name: Essentials\nversion: 2\nmain: a.Main\n")):
                f = jar(Path(store) / data["plugins"][ident]["file"], info, config_yml=source["config.yml"])
                data["plugins"][ident]["hash"] = "sha256:" + hashlib.sha256(f.read_bytes()).hexdigest()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(s.add(data, self.folder, "essentials", Path(store), "vi"), 0)
        self.assertEqual((self.plugins / "Essentials" / "motd.txt").read_text(), "mine\n")
        self.assertIn("starter", (self.plugins / "Essentials" / "kits.yml").read_text())
        self.assertEqual(s.read_yaml((self.plugins / "Essentials" / "config.yml").read_text(encoding="utf-8"))["locale"], "vi")


class Join(unittest.TestCase):
    def answer(self, protocol: int) -> int:
        """A pretend server that answers the server list once per connection."""
        body = json.dumps({"version": {"name": "Paper 1.21.11", "protocol": protocol}, "players": {"online": 1, "max": 20}}).encode()
        packet = s.number(0) + s.number(len(body)) + body
        listener = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(listener.close)

        def serve():
            with contextlib.suppress(OSError):
                while True:
                    c, _ = listener.accept()
                    with c:
                        c.recv(500)
                        c.sendall(s.number(len(packet)) + packet)
        threading.Thread(target=serve, daemon=True).start()
        return listener.getsockname()[1]

    def test_addresses(self):
        for ip, kind in {"100.70.1.2": "carrier", "192.168.1.5": "home", "10.0.0.1": "home", "8.8.8.8": "public"}.items():
            self.assertEqual(s.address_kind(ip), kind)

    def test_server_answers_but_carrier_nat(self):
        port = self.answer(s.PROTOCOL)
        with mock.patch.object(s, "firewall", return_value=("ok", "no firewall", "")):
            code, text = run("join-help", "--port", str(port), "--router-ip", "100.70.1.2")
        self.assertEqual(code, 1)
        self.assertIn("1 of 20 players", text)
        self.assertRegex(text, r"Most likely reason: .*carrier NAT")

    def test_other_version_whitelist_and_house_address(self):
        port = self.answer(999)
        with tempfile.TemporaryDirectory() as t, mock.patch.object(s, "firewall", return_value=("ok", "no firewall", "")):
            (Path(t) / "server.properties").write_text(f"server-port={port}\nwhite-list=true\n")
            code, text = run("join-help", "--folder", t, "--address", f"127.0.0.1:{port}")
        self.assertIn("only nobody may join", text)
        self.assertIn("not 1.21.11", text)
        self.assertIn("works only inside one house", text)

    def test_nothing_answers(self):
        with socket.create_server(("127.0.0.1", 0)) as free:
            port = free.getsockname()[1]
        with tempfile.TemporaryDirectory() as t, mock.patch.object(s, "firewall", return_value=("ok", "no firewall", "")):
            (Path(t) / "server.properties").write_text(f"server-port={port}\n")
            code, text = run("join-help", "--folder", t)
        self.assertEqual(code, 1)
        self.assertIn("No server answers", text)


class Guide(unittest.TestCase):
    TEXT = (ROOT / "references" / "server-from-zero.md").read_text(encoding="utf-8")

    def test_length_and_error_table(self):
        self.assertLess(len(self.TEXT.splitlines()), 320)
        for title, _, meaning, todo in s.ERRORS:
            self.assertIn(f"| {title} | {meaning} | {todo} |", self.TEXT)

    def test_paid_plugins_and_links(self):
        for p in DATA["paid"]:
            self.assertIn(p["name"], self.TEXT)
        for link in re.findall(r"\]\((?!https)([^)#]+)\)", self.TEXT):
            self.assertTrue((ROOT / "references" / link).is_file(), link)


if __name__ == "__main__":
    unittest.main()
