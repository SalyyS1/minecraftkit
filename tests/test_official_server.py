"""What the log of an official server means, and check --deep. No server is started here."""
import contextlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import official_server as official  # noqa: E402
from mckit_project import Stop  # noqa: E402

AT = "\tat java.base/java.util.concurrent.ForkJoinTask.doExec(ForkJoinTask.java:511)\n"
STOPS = f"""[02:58:00] [ServerMain/INFO]: Building unoptimized datafixer
[02:58:01] [Worker-Main-1/ERROR]: No key layers in MapLike[{{}}]
[02:58:02] [Worker-Main-1/ERROR]: Registry loading errors:
> Errors in registry minecraft:root:
>> Errors in element minecraft:timeline:
java.lang.IllegalStateException: Unbound values in registry ResourceKey[minecraft:root / minecraft:timeline]: [sky:mood, sky:lost]
{AT}> Errors in registry minecraft:timeline:
>> Errors in element sky:mood:
java.lang.IllegalStateException: Failed to parse sky:mood from pack file/sky.zip
{AT}Caused by: java.lang.IllegalStateException: No key clock in MapLike[{{"period_ticks":480000}}]
{AT}[02:58:03] [ServerMain/WARN]: Failed to load datapacks, can't proceed with server load. You can either fix your datapacks or reset to vanilla with --safeMode
java.util.concurrent.ExecutionException: java.lang.RuntimeException: Failed to load registries due to errors
"""
DEAD = f"""[02:59:05] [Worker-Main-2/ERROR]: Couldn't parse data file 'boss:sneak' from 'boss:predicate/sneak.json': DataResult.Error['Unknown registry key in ResourceKey[minecraft:root / minecraft:entity_sub_predicate_type]: minecraft:type_specific missed input: {{"a":1}}']
[02:59:05] [ServerMain/ERROR]: Failed to load function boss:skip
java.util.concurrent.CompletionException: java.lang.IllegalArgumentException: Whilst parsing command on line 2: Can't find element 'boss:sneak' in registry 'minecraft:predicate' at position 35: ...boss:sneak<--[HERE]
{AT}Caused by: java.lang.IllegalArgumentException: Whilst parsing command on line 2: Can't find element 'boss:sneak' in registry 'minecraft:predicate' at position 35: ...boss:sneak<--[HERE]
{AT}[02:59:06] [Server thread/WARN]: **** SERVER IS RUNNING IN OFFLINE/INSECURE MODE!
[02:59:06] [Server thread/WARN]: Can't keep up! Is the server overloaded? Running 2100ms or 42 ticks behind
[02:59:07] [RCON Listener #1/INFO]: RCON running on 127.0.0.1:25575
"""


class Log(unittest.TestCase):
    def test_files_that_stop_the_server(self):
        found = official.problems(STOPS)
        self.assertEqual([f["file"] for f in found], ["data/sky/timeline/mood.json", ""])
        first, second = (official.explain(f) for f in found)
        self.assertIn("names the clock", first["sentence"])
        self.assertIn('"clock"', first["do"])
        self.assertIn("sky:lost", second["sentence"])
        self.assertNotIn("sky:mood", second["sentence"], "the broken file itself was named already")

    def test_files_that_are_dead(self):
        found = official.problems(DEAD)
        self.assertEqual([(f["file"], f["line"]) for f in found], [("data/boss/predicate/sneak.json", None), ("data/boss/function/skip.mcfunction", 2)])
        self.assertIn("minecraft:entity_type", official.explain(found[0])["sentence"])
        self.assertIn("boss:sneak", official.explain(found[1])["sentence"])
        self.assertIn("pack_port.py all my.zip", official.explain(found[0], True, "my.zip")["do"])

    def test_a_quiet_log(self):
        self.assertEqual(official.problems("[02:59:07] [RCON Listener #1/INFO]: RCON running on 127.0.0.1:25575\n[1.2s][warning][cds] Skipping x\n"), [])

    def test_every_sentence_fills_its_places(self):
        import re
        for pattern, sentence, repair in official.MEANING:
            groups = re.compile(pattern).groups
            for place in re.findall(r"\{(\d)\}", sentence + repair):
                self.assertLessEqual(int(place), groups, pattern)

    def test_words_nobody_knows_are_passed_on(self):
        told = official.explain({"file": "a", "line": None, "says": "Something new happened"})
        self.assertIn("Something new happened", told["sentence"])
        self.assertTrue(told["do"])


class Asking(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(official.wanted(None), ["26.3"])
        self.assertEqual(official.wanted("all"), ["1.21.11", "26.3", "26.4.1"])
        self.assertEqual(official.wanted("26.3, 1.21.11,26.3"), ["26.3", "1.21.11"])
        with self.assertRaises(Stop):
            official.wanted("banana")

    def test_the_yes_is_asked_once(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, {"MCKIT_CACHE": folder}):
            with self.assertRaises(Stop) as stopped:
                official.agreed()
            self.assertIn("aka.ms/MinecraftEULA", stopped.exception.problem)
            official.agreed(True)
            official.agreed()


class Fake:
    """Stands in for the server: its console is a text."""
    said = DEAD
    asked: list = []

    def __init__(self, version, packs, **more):
        self.version, self.packs, self.seconds = version, packs, 12.0
        Fake.asked.append((version, [Path(p).name for p in packs]))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def start(self):
        return "RCON running" in self.said

    def run(self, line):
        return "There are 2 data pack(s) enabled: [vanilla (built-in)], " + ", ".join(f"[file/{Path(p).name} (world)]" for p in self.packs)

    def problems(self):
        return official.problems(self.said)


class Deep(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        root = Path(self.dir.name)
        (root / "release").mkdir()
        (root / "extra/datapack/data/boss/function").mkdir(parents=True)
        (root / "extra/datapack/data/boss/function/skip.mcfunction").write_text("say a\n")
        with zipfile.ZipFile(root / "release" / "my-data.zip", "w") as z:
            z.writestr("pack.mcmeta", json.dumps({"pack": {"description": "x", "min_format": [94, 1], "max_format": 94}}))
            z.writestr("data/boss/function/skip.mcfunction", "say a\n")
        self.project = types.SimpleNamespace(root=root, results="release", ns="my", config={"minecraft": "26.3"})
        Fake.asked = []

    def deep(self, said, *more, **words):
        import mckit_check
        with mock.patch.object(official, "Official", Fake), mock.patch.object(Fake, "said", said), mock.patch.dict(os.environ, {"MCKIT_CACHE": str(self.project.root / "cache")}), contextlib.redirect_stdout(io.StringIO()):
            return mckit_check.deep(self.project, *more, **words)

    def test_needs_the_yes(self):
        with self.assertRaises(Stop):
            self.deep(DEAD)
        (self.project.root / "server").mkdir()
        (self.project.root / "server/eula.txt").write_text("eula=true\n")      # said in mckit try
        self.deep(DEAD)

    def test_each_complaint_has_a_file_to_change(self):
        found, answers = self.deep(DEAD, accept=True)
        self.assertEqual(Fake.asked, [("26.3", ["my-data.zip"])])
        self.assertEqual(answers["26.3"], {"starts": True, "seconds": 12.0, "complaints": 2})
        mine = next(f for f in found if "skip.mcfunction" in f["problem"])
        self.assertEqual((mine["part"], mine["file"], mine["level"]), ("extra", "extra/datapack/data/boss/function/skip.mcfunction", "error"))
        self.assertTrue(all(f["fix"] and "PACK" not in f["fix"] for f in found))
        self.assertIn("chapter 5", next(f for f in found if "sneak.json" in f["problem"])["fix"])
        found, _ = self.deep(DEAD, "26.4.1", True)
        self.assertIn("version 26.4.1", next(f for f in found if "sneak.json" in f["problem"])["fix"])

    def test_a_server_that_does_not_start_and_one_that_is_content(self):
        found, answers = self.deep(STOPS, "26.4.1", accept=True)
        self.assertFalse(answers["26.4.1"]["starts"])
        self.assertTrue(all("does not start" in f["problem"] for f in found))
        found, answers = self.deep("[02:59:07] [RCON Listener #1/INFO]: RCON running on 127.0.0.1:25575\n", "all", True)
        self.assertEqual((found, list(answers)), ([], ["1.21.11", "26.3", "26.4.1"]))


if __name__ == "__main__":
    unittest.main()
