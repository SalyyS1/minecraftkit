"""server_setup.py without internet and without a real server: small made-up jars, a pretend Minecraft server on 127.0.0.1."""
from __future__ import annotations

import contextlib
import gzip
import hashlib
import io
import json
import os
import re
import shutil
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

DATA = s.table()                                                        # that of a new server
OLD = s.table("1.21.11")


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


class Versions(unittest.TestCase):
    def test_a_new_server_is_26_3_and_the_words_can_say_otherwise(self):
        self.assertEqual(plan("survival for 20 players")["minecraft"], "26.3")
        self.assertEqual(plan("sv sinh tồn bản mới nhất")["minecraft"], "26.3")
        self.assertNotIn("minecraft", plan("mở sv sinh tồn 1.21.11"), "a plan for 1.21.11 looks as it always did")
        self.assertNotIn("minecraft", plan("survival", "--minecraft", "1.21.11"))
        trial = plan("survival 26.4.1")
        self.assertEqual(trial["minecraft"], "26.4.1")
        self.assertTrue(any("for trying only" in n for n in trial["notes"]))
        self.assertTrue(any("CoreProtect" in n and "left out" in n for n in trial["notes"]), "a plugin without a file for it is named")
        self.assertNotIn("coreprotect", trial["plugins"])

    def test_players_with_another_game(self):
        older = plan("sinh tồn cho 10 người, client 1.20.1")
        self.assertEqual(older["minecraft"], "26.3")
        self.assertIn("viabackwards", older["plugins"])
        self.assertEqual(run("plan", "survival", "--minecraft", "abc")[0], 2)

    def test_one_file_per_version(self):
        raw = s.raw_table()
        self.assertEqual(list(raw["versions"]), ["26.3", "1.21.11", "26.4.1"])
        for ident, p in raw["plugins"].items():
            versions = [v for f in p["files"] for v in f["for"]]
            self.assertEqual(len(versions), len(set(versions)), ident)
            self.assertLessEqual(set(versions), set(raw["versions"]), ident)
            for f in p["files"]:
                self.assertRegex(f["day"], r"^20\d\d-\d\d-\d\d$", ident)
        for ident in ("worldguard", "griefprevention", "chunky", "viaversion"):
            self.assertNotEqual(OLD["plugins"][ident]["hash"], DATA["plugins"][ident]["hash"], ident)
        self.assertNotEqual(OLD["paper"]["file"], DATA["paper"]["file"])

    def test_every_kind_can_be_made_for_26_3(self):
        for kind in DATA["kinds"]:
            p = plan("--kind", kind)
            self.assertFalse([n for n in p["notes"] if "left out" in n], kind)

    def test_what_1_21_11_gets_is_what_it_always_got(self):
        """Checksums of everything the tool wrote for 1.21.11 before it knew other versions."""
        want = json.loads((ROOT / "tests" / "fixtures" / "server_setup_1_21_11.json").read_text(encoding="utf-8"))
        for key, sums in want.items():
            kind, language = key.split()
            p = plan("--kind", kind, "--language", language, "--minecraft", "1.21.11", "--name", "Làng: 'Trăng' \"x\"", "--owner", "Boss")
            texts = {**s.own_files(p), **s.start_scripts(p, 25), "server.properties": repr(s.server_properties(p)), "paper": repr(s.paper_settings(p)), "settings": repr(s.settings(p)), "plugins": repr(p["plugins"])}
            self.assertEqual({n: hashlib.sha256(x.encode()).hexdigest()[:16] for n, x in texts.items()}, sums, key)

    def test_the_door_of_26_3_is_open_only_when_meant(self):
        self.assertIs(s.server_properties(plan("survival for 20"))["white-list"][0], False)
        self.assertIs(s.server_properties(plan("--kind", "smp"))["white-list"][0], True)
        self.assertNotIn("white-list", s.server_properties(plan("survival", "--minecraft", "1.21.11")))

    def test_hidden_ores_fit_the_computer(self):
        mode = lambda *a: s.paper_settings(plan("survival for 20", *a))["anticheat/anti-xray/engine-mode"][0]      # noqa: E731
        self.assertEqual((mode(), mode("--memory", "16"), mode("--memory", "16", "--minecraft", "1.21.11")), (1, 2, 1))

    def test_flags_and_java(self):
        new, old = (s.start_scripts(plan("survival", "--minecraft", v), 25)["start.sh"] for v in ("26.3", "1.21.11"))
        self.assertIn("UseCompactObjectHeaders", new)
        self.assertNotIn("UseCompactObjectHeaders", old)

    def test_a_folder_says_which_table_it_needs(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(s.table_of(Path(t))["minecraft"], "1.21.11")
            s.write(Path(t) / s.MARK, json.dumps({"plan": {"minecraft": "26.3"}}))
            self.assertEqual(s.table_of(Path(t))["minecraft"], "26.3")
            s.write(Path(t) / "version_history.json", json.dumps({"currentVersion": "1.20.4-497 (MC: 1.20.4)"}))
            foreign = s.table_of(Path(t))
            self.assertEqual((foreign["minecraft"], foreign["state"]), ("1.20.4", "foreign"))


class WhoComesIn(unittest.TestCase):
    def test_friends_get_a_list_and_strangers_an_open_door(self):
        for words, closed in {"oneblock cho 15 đứa bạn": True, "sv one block cho 15 dua ban choi bang dt": True, "skyblock for me and my friends": True, "survival for 20 players": False,
                              "public skyblock, friends and strangers": False, "skyblock, not only for friends": False, "sv oneblock còn bán rank": False}.items():
            p = plan(words)
            props = s.server_properties(p)
            self.assertIs(props["white-list"][0], closed, words)
            self.assertEqual("enforce-whitelist" in props, closed, words)
            said = " ".join(p["notes"])
            self.assertIn("whitelist add", said, words)
            self.assertRegex(said, r"Cửa đang khóa|door is closed" if closed else r"Cửa đang mở|door is open", words)
        self.assertIn("fwhitelist add", " ".join(plan("oneblock cho đứa bạn", "--bedrock")["notes"]))
        self.assertIs(s.server_properties(plan("oneblock for my friends", "--door", "all"))["white-list"][0], False, "the user decides")
        self.assertIs(s.server_properties(plan("smp for 8 friends", "--door", "all"))["white-list"][0], False)
        self.assertIs(s.server_properties(plan("survival for 20 players", "--door", "friends"))["white-list"][0], True)

    def test_an_old_version_stays_as_it_was(self):
        p = plan("oneblock cho 15 đứa bạn", "--minecraft", "1.21.11")
        self.assertFalse(p.keys() & {"door", "islands", "team", "ask"})
        self.assertNotIn("white-list", s.server_properties(p))
        self.assertNotIn("aoneblock", s.settings(p))


class KindsOfServers(unittest.TestCase):
    """The words are read by server_kinds; this tool builds on what it says and is honest about the rest."""

    def test_the_kind_decides_plugins_and_what_is_missing(self):
        life = plan("lifesteal smp cho 30 người")
        self.assertEqual((life["wish"], life["kind"]), ("lifesteal", "smp"))
        self.assertNotIn("griefprevention", life["plugins"])
        self.assertIn("lifestealz", life["plugins"])
        self.assertTrue(any("Chưa có sẵn" in x for x in life["open"]))
        self.assertFalse(any("cướp tim" in x for x in life["open"]), "what an installed plugin does is not missing")
        self.assertIn("(lifesteal)", run("plan", "lifesteal smp cho 30 người")[1].splitlines()[0])

    def test_unknown_and_impossible_wishes_are_not_answered_with_survival(self):
        code, text = run("plan", "xin chào")
        self.assertEqual(code, 2)
        self.assertIn("--kind survival", text)
        code, text = run("plan", "mở server pixelmon")
        self.assertEqual(code, 2)
        self.assertNotIn("GriefPrevention", text)

    def test_first_protection_without_punishing(self):
        p = plan("survival for 20")
        self.assertLessEqual({"grimac", "word-guard"}, set(p["plugins"]))
        grim = s.settings(p)["grimac"][0][2]
        self.assertEqual(grim["Simulation/immediate-setback-threshold"][0], -1)
        self.assertIs(grim["Reach/block-impossible-hits"][0], False)
        self.assertNotIn("grimac", plan("smp for me and 8 friends")["plugins"], "friends need no police")
        self.assertNotIn("grimac", plan("survival for 20", "--without", "grimac")["plugins"])


class MorePlugins(unittest.TestCase):
    def test_each_has_words_a_licence_and_one_job(self):
        jobs: dict = {}
        for ident, p in s.raw_table()["plugins"].items():
            jobs.setdefault(p["job"], []).append(ident)
            self.assertTrue(p["licence"] and p["why"]["vi"] and p["why"]["en"], ident)
        self.assertEqual({job: ids for job, ids in jobs.items() if len(ids) > 1}, {}, "one plugin per job")
        self.assertGreaterEqual(len(s.raw_table()["plugins"]), 60)

    def test_rights_of_the_new_ones(self):
        everything = plan("survival", *(x for i in ("invsee", "quickshop", "betterrtp", "lifestealz", "evenmorefish", "imageframe", "multiverse", "skinsrestorer", "smartspawner", "catamines", "maintenance") for x in ("--add", i)))
        groups = s.rights(everything)
        names = {g: {n for n in nodes if isinstance(n, str)} for g, nodes in groups.items()}
        self.assertLessEqual({"quickshop.player", "betterrtp.use", "lifestealz.withdraw", "emf.shop"}, names["default"])
        self.assertIn("grim.alerts", names["mod"])
        self.assertIn("invseeplusplus.invsee.view", names["mod"])
        self.assertIn("invseeplusplus.invsee.edit", names["admin"])
        for group in ("default", "vip"):
            self.assertFalse([n for n in names[group] if s.SHARP.match(n) or s.BROAD.match(n) or "admin" in n])

    def test_the_shop_is_written_whole_in_the_layout_of_its_version(self):
        """Half a folder, or the names of the other layout, and the plugin refuses to run at the second start."""
        def files(minecraft):
            return {target.split("EconomyShopGUI/")[1]: (source, values) for target, source, values in s.settings(plan("sv sinh tồn", "--minecraft", minecraft))["economyshopgui"]}
        new, old = files("26.3"), files("1.21.11")
        sections = [f for f in new if f.startswith("sections/")]
        self.assertEqual(len(sections), 28)
        for file in sections:
            source, values = new[file]
            self.assertEqual(source, "2-" + file)
            self.assertEqual(new[file.replace("sections/", "shops/")][0], "261-" + file.replace("sections/", "shops/"))
            self.assertEqual(values["enable"][0], not re.search("(?i)magic|enchant|potion|spawner|spawn_egg|music|Everything", file), file)
        self.assertEqual(new["sections/building.yml"][1]["item/displayname"][0], "&a&lKhối xây dựng")
        self.assertIsNone(new["shops/mobs.yml"][1]["pages/page1/items/spawner"][0], "no button that leads to a closed page")
        self.assertEqual({v[0].split("/")[0] for f, v in old.items() if f != "config.yml"}, {"1-sections"})
        self.assertEqual(len(old), 17)
        with tempfile.TemporaryDirectory() as tmp:                          # None takes a setting out of the file
            table = {"plugins": {"x": {"file": "x.jar"}}}
            jar(Path(tmp) / "plugins" / "x.jar", None, **{"a.yml": "items:\n  one:\n    material: DIRT\n    slot: 1\n  two:\n    slot: 2\nlast: 1\n"})
            with mock.patch.object(s, "settings", lambda plan: {"x": [("plugins/X/a.yml", "a.yml", {"items/one": (None, ""), "last": (3, "")})]}):
                self.assertEqual(s.configure(Path(tmp), table, {}), {"plugins/X/a.yml": {"last": [3, ""]}})
            self.assertEqual((Path(tmp) / "plugins/X/a.yml").read_text(encoding="utf-8"), "items:\n  two:\n    slot: 2\nlast: 3\n")

    def test_a_line_that_a_language_file_does_not_have(self):
        """lang-vi.yml of the shop has no "Page: 1/2", so players read it in English. The line is added, and set when a later version brings it."""
        file, source, values = s.settings(plan("sv sinh tồn"))["economyshopgui"][1]
        self.assertEqual((file, source), ("plugins/EconomyShopGUI/LanguageFiles/lang-vi.yml", "LanguageFiles/lang-vi.yml"))
        self.assertIn("+current-page", values)
        self.assertFalse(any("LanguageFiles" in f for f, _, _ in s.settings(plan("survival"))["economyshopgui"]))
        with tempfile.TemporaryDirectory() as tmp:
            for shipped in ("next: Sau\n", "current-page: 'Page %page%'\nnext: Sau\n"):
                jar(Path(tmp) / "plugins" / "x.jar", None, **{"a.yml": shipped})
                with mock.patch.object(s, "settings", lambda plan: {"x": [("plugins/X/a.yml", "a.yml", {"+current-page": ("&7Trang: %page%", "")})]}):
                    kept = s.configure(Path(tmp), {"plugins": {"x": {"file": "x.jar"}}}, {})
                self.assertEqual(kept, {"plugins/X/a.yml": {"current-page": ["&7Trang: %page%", ""]}})
                self.assertEqual(s.not_kept(Path(tmp), kept), [])
                text = (Path(tmp) / "plugins/X/a.yml").read_text(encoding="utf-8")
                self.assertEqual((text.count("current-page"), s.yaml_problems(text)), (1, []))

    def test_everybody_may_use_the_random_place(self):
        self.assertIn("betterrtp.world.world", s.rights(plan("lifesteal smp", "--add", "betterrtp"))["default"])

    def test_settings_in_two_languages(self):
        for language in ("en", "vi"):
            p = plan("survival", "--language", language, *(x for i in s.raw_table()["plugins"] if i in DATA["plugins"] and i not in ("towny", "plotme") for x in ("--add", i)))
            for ident, files in s.settings(p).items():
                for _, _, values in files:
                    for name, (_, why) in values.items():
                        self.assertTrue(not why or why in s.WHY_VI, f"{ident} {name}: {why}")
        self.assertEqual(s.settings(p)["maintenance"][0][2]["language"][0], "vi")
        self.assertIs(s.settings(p)["betterrtp"][0][2]["Settings/Respect/GriefPrevention"][0], True)


class Guard(unittest.TestCase):
    def test_watch_act_and_the_list(self):
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t)
            default = "\n".join(s.to_yaml(s.nest({k: (True if k.startswith("Reach") else 0.1 if "immediate" in k else 5) for k in s.GRIM_WATCH}))) + "\n"
            jar(folder / "plugins" / "grim.jar", "name: GrimAC\nversion: 2\nmain: a.Main\n", config__en_yml=default)
            file = folder / "plugins" / "GrimAC" / "config.yml"
            self.assertEqual(run("guard", t, "watch")[0], 0)
            self.assertEqual(s.read_yaml(file.read_text())["Phase/setbackvl"], "-1")
            code, text = run("guard", t, "act")
            self.assertIn("throws nobody out", text)
            self.assertEqual(s.read_yaml(file.read_text()), s.read_yaml(default))
            s.write(folder / "logs" / "latest.log", "[10:00:00 INFO]: Grim » Kid failed Simulation (x12) 0.4\n[10:00:01 INFO]: Grim » Kid failed Timer (x1)\n[10:00:02 INFO]: Grim » Bob failed Timer (x1)\n")
            (folder / "logs" / "2026-12-22-1.log.gz").write_bytes(gzip.compress(b"[10:00:00 INFO]: Grim \xc2\xbb Kid failed Simulation (x3) 0.4\n"))
            code, text = run("guard", t)
            self.assertRegex(text, r"Kid: 3 +\(Simulation 2x, Timer 1x\)")
            self.assertLess(text.index("Kid"), text.index("Bob"))
            (folder / "plugins" / "grim.jar").unlink()
            self.assertEqual(run("guard", t)[0], 2)


JAVA = shutil.which("java")
WORDS = next((p for p in (ROOT / "site" / "downloads" / "WordGuard-1.0.0.jar", ROOT.parent / "wg" / "WordGuard-1.0.0.jar") if p.is_file()), None)


@unittest.skipUnless(JAVA and WORDS and s.java_version(JAVA) >= 21, "needs Java 21 and the plugin, which lies in the repository only")
class Words(unittest.TestCase):
    """The filter itself, taken out of the plugin that servers get."""
    LINES = json.loads((ROOT / "tests" / "fixtures" / "word_guard_lines.json").read_text(encoding="utf-8"))

    def read(self, lines: list[str], *more: str) -> list[list[str]]:
        with tempfile.TemporaryDirectory() as t:
            with zipfile.ZipFile(WORDS) as z:
                (Path(t) / "words.txt").write_bytes(z.read("words.txt"))
            done = subprocess.run([JAVA, "-XX:TieredStopAtLevel=1", "-cp", str(WORDS), "io.github.salyys1.wordguard.Filter", str(Path(t) / "words.txt"), *more], input="\n".join(lines) + "\n", capture_output=True, encoding="utf-8")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return [x.split("\t") for x in done.stdout.splitlines()]

    def test_harmless_sentences_stay_and_bad_ones_are_found(self):
        free = [*self.LINES["free_vi"], *(s.plain(x) for x in self.LINES["free_vi"]), *self.LINES["free_en"]]
        bad = self.LINES["bad"]
        out = self.read(free + bad)
        wrong = [x for x, o in zip(free, out) if o[0] == "BAD"]
        missed = [x for x, o in zip(bad, out[len(free):]) if o[0] == "ok"]
        self.assertGreaterEqual(len(free), 300)
        self.assertGreaterEqual(len(bad), 100)
        self.assertLess(len(wrong), len(free) / 100, wrong)
        self.assertLess(len(missed), len(bad) / 20, missed)

    def test_only_the_word_is_hidden(self):
        clean = [o[1] for o in self.read(["các bạn ơi, đ.ị.t mẹ nó", "you are a b1tch, my friend", "mua lon nước"])]
        self.assertEqual(clean, ["các bạn ơi, ***** mẹ nó", "you are a *****, my friend", "mua lon nước"])

    def test_weak_words_only_when_asked(self):
        self.assertEqual([o[0] for o in self.read(["wtf is this"]) + self.read(["wtf is this"], "mild")], ["ok", "BAD"])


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
        self.assertEqual(s.with_needs(OLD, [s.find_plugin(OLD, "BossStage")]), ["bettermodel", "bossstage"])
        self.assertEqual(OLD["plugins"]["bettermodel"]["version"], OLD["plugins"]["bettermodel"]["pin"]["1.21.11"], "newer ones need Java 25")
        for ident in ("bettermodel", "bossstage"):
            self.assertIn("Java 21", OLD["plugins"][ident]["note"])
        own = OLD["plugins"]["bossstage"]
        file = ROOT / "site" / "downloads" / own["file"]
        if file.is_file():                                              # only in the repository; after a new build: server_setup.py refresh
            self.assertEqual("sha256:" + hashlib.sha256(file.read_bytes()).hexdigest(), own["hash"])
            self.assertEqual(s.newest(s.raw_table()["plugins"]["bossstage"], "1.21.11")["size"], own["size"])

    def test_refresh_keeps_a_pinned_version(self):
        version = lambda n: {"version_number": n, "version_type": "release", "date_published": "2026-12-01T00:00:00Z", "files": [{"primary": True, "filename": f"a-{n}.jar", "size": 1, "url": "https://x/a", "hashes": {"sha512": "0"}}]}      # noqa: E731
        with mock.patch.object(s, "ask", return_value=[version("3.0.0"), version("2.2.0")]):
            self.assertEqual(s.newest(OLD["plugins"]["bettermodel"], "1.21.11")["version"], "2.2.0")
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

    def test_lists_in_braces_over_several_lines(self):
        """The way WorldGuard and every other program with SnakeYAML saves: the line ends where 80 letters are full."""
        good = ("flags: {deny-message: §eChỗ này không xây hay phá được., creeper-explosion: deny,\n    fall-damage: deny, use: allow,\n    tnt: deny}\nowners: {}\ntype: global\n",
                "a: [one, 'two: three',\n  \"four, # no: comment\", it's]      # a: b: c\nb: 1\n", "l:\n- {a: 1,\n   b: [x: 1, y]}\n- {}\n", 'j: {"a":"b: c: d", "e":[1,\n2]}\n',
                "k: [Server] hello\nt: {time: 12:30, page: http://x.y:80/z}\n", "v: '<green>Giai đoạn\n    Khối: </green>'\nw: 1\n")
        for text in good:
            self.assertEqual(s.yaml_problems(text), [], text)
        for text, line, word in (("a:\n  b: {c: d,\n    e: f\n  g: h\n", 4, "second colon"), ("a: [x,\n  y\nb\n", 1, "never closed"), ("a: {b: c,\n  d: e: f}\n", 2, "second colon"), ("a: {b: 1]\n", 1, "closed with"),
                                 ("a: {b: 1,\n  c: 2}\nd: x: y\n", 3, "second colon"), ("a:\n  t: 'x\n  b: 2\n", 2, "never closed")):
            found = s.yaml_problems(text)
            self.assertTrue(found and found[0][0] == line and word in found[0][1], (text, found))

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
        return titles(s.check(self.folder, java))

    def test_a_good_folder_is_silent(self):
        self.assertEqual(self.look(), "")

    def test_a_new_server_is_healthy_before_and_after_its_first_start(self):
        """make for every kind, then the files that WorldGuard writes at the first start: nothing BREAKS, exit code 0. One broken line in them is found."""
        region = "regions:\n    {name}:\n        members: {{}}\n        flags: {{deny-message: §eQuanh spawn không xây hay phá được, creeper-explosion: deny,\n            use: allow, interact: allow, enderman-grief: deny,\n            tnt: deny, pvp: deny}}\n        owners: {{}}\n        type: {kind}\n        priority: 0\n"
        for kind in DATA["kinds"]:
            for language in ("en", "vi"):
                with tempfile.TemporaryDirectory() as t, mock.patch.object(s, "fetch"), mock.patch.object(s, "configure", return_value={}):
                    folder = Path(t) / "server"
                    self.assertEqual(run("make", str(folder), "--kind", kind, "--language", language)[0], 0)
                    (folder / "plugins").mkdir(exist_ok=True)
                    self.assertEqual(run("check", str(folder))[0], 0, f"{kind} after make")
                    saved = folder / "plugins/WorldGuard/worlds/world/regions.yml"
                    s.write(saved, region.format(name="spawn", kind="cuboid") if kind == "survival" else region.format(name="__global__", kind="global"))
                    code, text = run("check", str(folder))
                    self.assertEqual(code, 0, f"{kind} after start: {text}")
                    saved.write_text(saved.read_text(encoding="utf-8").replace("pvp: deny}", "pvp: deny"), encoding="utf-8")
                    code, text = run("check", str(folder))
                    self.assertEqual(code, 1, kind)
                    self.assertIn("regions.yml, line", text)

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

    def test_files_that_paper_26_4_does_not_read(self):
        s.write(self.folder / "spigot.yml", "settings:\n  bungeecord: false\n")
        self.assertNotIn("not read any more", self.look())
        s.write(self.folder / "version_history.json", json.dumps({"currentVersion": "26.4.1-83 (MC: 26.4.1)"}))
        self.assertIn("NOTE spigot.yml: not read any more", self.look())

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
        for more, errors in (("", "0 errors"), ("\n[10:00:03 ERROR]: Could not pass event A to B v1", "1 error,")):
            Pretend.lines = ["[10:00:00 INFO]: Done (3.1s)!", *(watchdog() + more).splitlines()]
            with mock.patch.object(s, "Server", lambda *_: Pretend()), mock.patch.object(s, "java_version", return_value=99), mock.patch.object(s, "java_for", return_value="java"), mock.patch.object(s, "free_memory", return_value=0), mock.patch.object(s.time, "sleep"):
                code, text = run("start", str(self.folder), "--port", "1")
            self.assertEqual(code, 1)
            self.assertIn(errors, text)
            self.assertIn("BAD this computer was too busy", text)
            self.assertIn("run the same command again", text)
            self.assertNotIn("PID", text)

    def test_which_plugins_never_woke_up(self):
        log = ["[LuckPerms] Enabling LuckPerms v5.5.95", "[BentoBox] Enabling AOneBlock (1.30.0)...", "[Vault] Enabling Vault v2.21.1", "[InvSeePlusPlus] Enabling InvSeePlusPlus v0.31", "[Floodgate] was enabled in 200 ms"]
        self.assertEqual(s.not_enabled(["LuckPerms", "BentoBox-AOneBlock", "Vault", "InvSeePlusPlus", "Floodgate", "TAB"], log), ["TAB"])

    def test_a_world_that_was_made_only_half(self):
        import world_folders
        with tempfile.TemporaryDirectory() as tmp:
            world = Path(tmp) / "world"
            self.assertEqual(world_folders.heal(world), [])
            for name in ("minecraft/overworld", "minecraft/the_nether", "minecraft/the_end", "town/spawn"):
                (world / "dimensions" / name / "data").mkdir(parents=True)
            land = world / "dimensions" / "town" / "spawn" / "region" / "r.0.0.mca"
            land.parent.mkdir()
            land.write_bytes(b"land")
            self.assertEqual(world_folders.heal(world), ["minecraft:the_end", "minecraft:the_nether"])
            self.assertEqual(sorted(p.name for p in (world / "dimensions/minecraft").iterdir()), ["overworld"], "empty ones are made anew by the server")
            good = world / "dimensions" / "minecraft" / "overworld" / world_folders.GEN_FILE
            good.parent.mkdir()
            good.write_bytes(b"seed")
            self.assertEqual(world_folders.heal(world), ["town:spawn"], "land is never taken away")
            self.assertEqual((land.read_bytes(), (world / "dimensions/town/spawn" / world_folders.GEN_FILE).read_bytes()), (b"land", b"seed"))
            (world / "dimensions/minecraft/the_nether/data").mkdir(parents=True)
            (world / "level.dat").touch()
            self.assertEqual(world_folders.heal(world), [], "a world that was finished is not touched")
        said = s.read_log("[11:06:25 ERROR]: Encountered an unexpected exception\njava.lang.IllegalStateException: Unable to read or access the world gen settings file for dimension minecraft:the_nether. ./world/dimensions/minecraft/the_nether/data/minecraft/world_gen_settings.dat\n\tat io.papermc.paper.world.PaperWorldLoader.loadInitialWorld(PaperWorldLoader.java:151)\n")
        self.assertIn("made only half", titles(said))

    def test_a_plugin_that_died_while_waking_up_is_not_enabled(self):
        log = ["[EconomyShopGUI] Enabling EconomyShopGUI v7.4.0", "Error occurred while enabling EconomyShopGUI v7.4.0 (Is it up to date?)", "[TAB] Enabling TAB v6.3.0"]
        self.assertEqual(s.not_enabled(["EconomyShopGUI", "TAB"], log), ["EconomyShopGUI"])
        for line, red in (("[EconomyShopGUI] [ERROR]: Không thể tạo mục", True), ("[Foo] ERROR: x", True), ("[Foo] [WARN]: x", False), ("[Foo] No errors found", False), ("[Foo] Error log is off", False)):
            self.assertEqual(bool(s.OWN_ERROR.match(line)), red, line)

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
    def answer(self, protocol: int, name: str = "Paper 1.21.11") -> int:
        """A pretend server that answers the server list once per connection."""
        body = json.dumps({"version": {"name": name, "protocol": protocol}, "players": {"online": 1, "max": 20}}).encode()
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
        port = self.answer(s.protocol_of("1.21.11"))
        with mock.patch.object(s, "firewall", return_value=("ok", "no firewall", "")):
            code, text = run("join-help", "--port", str(port), "--router-ip", "100.70.1.2")
        self.assertEqual(code, 1)
        self.assertIn("1 of 20 players", text)
        self.assertRegex(text, r"Most likely reason: .*carrier NAT")

    def test_other_version_whitelist_and_house_address(self):
        port = self.answer(s.protocol_of("26.3"), "Paper 26.3")
        with tempfile.TemporaryDirectory() as t, mock.patch.object(s, "firewall", return_value=("ok", "no firewall", "")):
            (Path(t) / "server.properties").write_text(f"server-port={port}\nwhite-list=true\n")
            code, text = run("join-help", "--folder", t, "--address", f"127.0.0.1:{port}")
        self.assertIn("only nobody may join", text)
        self.assertIn("runs 26.3, but this folder is for 1.21.11", text)
        self.assertIn("Players need exactly Minecraft 26.3", text)
        self.assertIn("works only inside one house", text)

    def test_the_version_of_a_server_comes_from_name_or_number(self):
        for name, protocol, want in (("Paper 26.3", 777, "26.3"), ("My Network 1.8 - 26.4", 779, "26.4.1"), ("Velocity 1.7.2-26.4.1", 774, "1.21.11"), ("odd", 1, "")):
            self.assertEqual(s.runs_version({"version": {"name": name, "protocol": protocol}}), want, name)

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
