"""Which Minecraft version a project is for, where its worlds lie, and the way to another version and back. Offline; no server is started."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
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

import mc_versions  # noqa: E402
import mckit_build  # noqa: E402
import mckit_deploy  # noqa: E402
import mckit_history  # noqa: E402
import mckit_land  # noqa: E402
import mckit_ship  # noqa: E402
import mckit_try  # noqa: E402
import mckit_version  # noqa: E402
import world_folders  # noqa: E402
from mckit_project import Project, Stop  # noqa: E402

OLD, NEW, TRIAL = "1.21.11", "26.3", "26.4.1"
AFTER_AN_UPDATE = '{"oldVersion":"1.21.11-133-55000b1 (MC: 1.21.11)","currentVersion":"26.3-277-1f0289c (MC: 26.3)"}'


def quiet(call, *args, **more):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        answer = call(*args, **more)
    return answer, out.getvalue()


class Case(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def project(self, version: str | None = NEW, **more) -> Project:
        folder = self.base / "town"
        folder.mkdir(exist_ok=True)
        config = {"name": "Old Town", "namespace": "town", **({"minecraft": version} if version else {}), "languages": ["en"], "theme": {"name": "x", "base": "autumn"}, "parts": ["dialog"], **more}
        (folder / "mckit.json").write_text(json.dumps(config), encoding="utf-8")
        return Project.load(folder)

    def file(self, path: str, text: str = "x") -> Path:
        target = self.base / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target


class Finding(Case):
    """The version is found and never asked."""

    def test_the_wish_names_it(self) -> None:
        for wish, version, rest in (("sv sinh tồn 26.3", NEW, "sv sinh tồn"), ("lantern town for minecraft 1.21.11", OLD, "lantern town"), ("spawn hải tặc bản mới nhất", mc_versions.newest()["version"], "spawn hải tặc"), ("pirate harbour", None, "pirate harbour")):
            self.assertEqual(mckit_version.in_words(wish), (version, rest), wish)

    def test_a_number_that_is_no_version_stays_a_word(self) -> None:
        for wish in ("map for 20 players", "5 đảo nhỏ", "castle 12x12", "server 24/7"):
            self.assertEqual(mckit_version.in_words(wish), (None, wish))

    def test_order_of_what_counts(self) -> None:
        self.file("sv/server.properties")
        self.file("sv/.paper/version_history.json", AFTER_AN_UPDATE)
        folder = str(self.base / "sv")
        self.assertEqual(mckit_version.choose("pirate harbour")[0], NEW)                             # most servers run it
        self.assertEqual(mckit_version.choose("pirate harbour 1.21.11")[:1], (OLD,))
        self.assertEqual(mckit_version.choose("pirate harbour 1.21.11", None, folder)[:1], (NEW,))   # the server is the fact, the wish a word
        self.assertEqual(mckit_version.choose("pirate harbour", OLD, folder)[:1], (OLD,))            # said on purpose
        self.assertEqual(mckit_version.choose("pirate harbour 26.3")[2], "pirate harbour")
        self.assertIn("a trial", mckit_version.choose("pirate harbour 26.4.1")[1])

    def test_a_version_the_kit_has_no_form_for_gets_the_next_one_with_a_reason(self) -> None:
        for named, version in (("26.2", NEW), ("26.1.2", NEW), ("1.20.4", OLD), ("1.21.8", OLD), ("26.4", TRIAL)):
            got, why = mckit_version.fitting(named)
            self.assertEqual(got, version, named)
            self.assertIn(named, why)
        self.assertEqual(mckit_version.fitting(NEW), (NEW, ""))
        with self.assertRaises(Stop):
            mckit_version.choose("x", "seventeen")

    def test_a_folder_that_says_nothing_is_a_question_with_an_answer(self) -> None:
        (self.base / "empty").mkdir()
        for where in (str(self.base / "empty"), str(self.base / "nowhere")):
            with self.assertRaises(Stop) as stop:
                mckit_version.of_server(where)
            self.assertTrue(stop.exception.do)

    def test_old_projects_stay_what_they_are(self) -> None:
        self.assertEqual(mckit_version.of(self.project(None)), OLD)
        self.assertEqual(mckit_version.of(self.project(NEW)), NEW)
        with self.assertRaises(Stop) as stop:
            self.project("1.20.1")
        self.assertIn(OLD, stop.exception.do)


class Folders(Case):
    """The same world in the folders of both times."""

    def test_names(self) -> None:
        there = lambda version, name=world_folders.OVERWORLD: world_folders.dimension(version, name)
        self.assertEqual([there(OLD), there(NEW), there(TRIAL)], ["world", "world/dimensions/minecraft/overworld", "world/dimensions/minecraft/overworld"])
        self.assertEqual([there(OLD, world_folders.NETHER), there(NEW, world_folders.NETHER)], ["world_nether/DIM-1", "world/dimensions/minecraft/the_nether"])
        self.assertEqual([there(OLD, "town:spawn"), there(NEW, "town:spawn")], ["world_town_spawn/dimensions/town/spawn", "world/dimensions/town/spawn"])
        self.assertEqual(world_folders.dimension(OLD, "town:spawn", mojang=True), "world/dimensions/town/spawn")
        self.assertEqual([world_folders.players(OLD), world_folders.players(NEW)], ["world/playerdata", "world/players/data"])

    def test_every_dimension_is_found_and_a_backup_is_none(self) -> None:
        for name in ("a/world/region", "a/world_nether/DIM-1/region", "a/world_town_spawn/dimensions/town/spawn/region", "a/world_backup/region", "b/world/dimensions/minecraft/overworld/region", "b/world/dimensions/town/spawn/region"):
            (self.base / name).mkdir(parents=True)
        self.assertEqual(sorted(world_folders.every(self.base / "a/world")), ["minecraft:overworld", "minecraft:the_nether", "town:spawn"])
        self.assertEqual(sorted(world_folders.every(self.base / "b/world")), ["minecraft:overworld", "town:spawn"])

    def test_who_was_there_and_what_the_server_ran_last(self) -> None:
        self.file("a/world/playerdata/one.dat")
        self.file("b/world/players/data/two.dat")
        self.assertEqual([f.name for w in "ab" for f in world_folders.visitors(self.base / w / "world")], ["one.dat", "two.dat"])
        self.file("b/version_history.json", '{"currentVersion":"1.21.11-133-55000b1 (MC: 1.21.11)"}')      # an updated server keeps the old file
        self.assertEqual(world_folders.server_version(self.base / "b"), OLD)
        self.file("b/.paper/version_history.json", AFTER_AN_UPDATE)
        self.assertEqual(world_folders.server_version(self.base / "b"), NEW)

    def test_the_map_of_a_land_lies_where_the_version_looks(self) -> None:
        for version, place in ((OLD, "world_town_spawn/dimensions/town/spawn"), (NEW, "world/dimensions/town/spawn")):
            self.assertEqual(mckit_land.map_folder(self.project(version), self.base / "world"), self.base / place)


class TestServer(Case):
    """What mckit try writes for each version."""

    def install(self, version: str, **more):
        project = self.project(version, parts=["dialog", "map"])
        results = project.root / project.results
        self.file(f"town/{project.results}/map/{world_folders.dimension(version, world='town_spawn')}/region/r.0.0.mca", "region")
        for name in ("data", "resources"):
            self.file(f"town/{project.results}/town-{name}.zip")
        (project.root / "server").mkdir(exist_ok=True)
        self.assertTrue(results.is_dir())
        return project, mckit_try.install(project, {"parts": {"map": {}}}, project.root / "server", False, **more)

    def test_regions_go_where_the_version_reads_them(self) -> None:
        for version, region in ((OLD, "world/region/r.0.0.mca"), (NEW, "world/dimensions/minecraft/overworld/region/r.0.0.mca")):
            with self.subTest(version):
                mckit_try.shutil.rmtree(self.base / "town", ignore_errors=True)
                project, (new, note) = self.install(version)
                self.assertTrue(new)
                self.assertTrue((project.root / "server" / region).is_file())
                self.assertTrue((project.root / "server/world/datapacks/town-data.zip").is_file())

    def test_a_visit_has_worlds_of_its_own(self) -> None:
        project, _ = self.install(NEW)
        played = self.file("town/server/world/players/data/me.dat")
        _, (new, _) = self.install(NEW, visit=True)
        self.assertTrue(new and played.is_file())
        self.file("town/server/visit/world/players/data/stranger.dat")
        _, (new, _) = self.install(NEW, visit=True)
        self.assertTrue(new)
        self.assertEqual(world_folders.visitors(project.root / "server/visit/world"), [])            # every evening is a first visit

    def test_the_test_world_goes_forth_with_a_copy_and_the_copy_comes_back(self) -> None:
        project, _ = self.install(OLD)
        self.file("town/server/version_history.json", '{"currentVersion":"1.21.11-133-55000b1 (MC: 1.21.11)"}')
        self.file("town/server/world/built.txt", "a house")
        _, (new, note) = self.install(NEW)
        self.assertFalse(new)                                                                        # the server itself moves the folders at its start
        self.assertIn("old-worlds/1", note)
        self.assertEqual((project.root / "server/old-worlds/1/world/built.txt").read_text(), "a house")
        self.file("town/server/.paper/version_history.json", AFTER_AN_UPDATE)
        self.file("town/server/world/built.txt", "a castle")
        _, (new, note) = self.install(OLD)
        self.assertEqual((project.root / "server/world/built.txt").read_text(), "a house")
        self.assertIn("is back", note)
        self.assertEqual((project.root / "server/old-worlds/2/world/built.txt").read_text(), "a castle")      # nothing is lost on the way back

    def test_settings(self) -> None:
        state = {"parts": {"map": {}}, "facts": {"sha1": "a" * 40}}
        lines = {v: mckit_deploy.lines_of(mckit_try.properties(self.project(v, parts=["dialog", "map"]), state, 1, 2, "p", 3, True)) for v in (OLD, NEW, TRIAL)}
        self.assertNotIn("white-list", lines[OLD])                                                   # the file for 1.21.11 stays as it was
        self.assertEqual([lines[v]["white-list"] for v in (NEW, TRIAL)], ["false", "false"])         # since 26.3 a new server lets nobody in
        self.assertEqual({k: v for k, v in lines[NEW].items() if k != "white-list"}, lines[OLD])
        guest = mckit_deploy.lines_of(mckit_try.properties(self.project(NEW, parts=["dialog", "map"]), state, 1, 2, "p", 3, True, True))
        self.assertEqual((guest["gamemode"], lines[NEW]["gamemode"]), ("adventure", "creative"))

    def test_the_settings_file_of_paper_since_26_4(self) -> None:
        for version, files, limit in ((OLD, ["bukkit.yml", "spigot.yml"], "timeout-time: 600"), (NEW, ["bukkit.yml", "spigot.yml"], "timeout-time: 600"), (TRIAL, ["config/paper-global.yml"], "timeout-seconds: 600")):
            folder = self.base / f"server-{version}"
            folder.mkdir()
            mckit_try.paper_settings(self.project(version), folder)
            self.assertEqual(sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.yml")), files)
            self.assertIn("connection-throttle: -1", (folder / files[0]).read_text())
            self.assertIn(limit, (folder / files[-1]).read_text())                                   # a computer that is busy is no server that hangs
            if version == NEW:                                                                      # what the user changed there stays
                (folder / "spigot.yml").write_text("settings:\n  timeout-time: 99\n")
                mckit_try.paper_settings(self.project(version), folder)
                self.assertIn("99", (folder / "spigot.yml").read_text())

    def test_a_computer_that_was_busy_is_no_fault_of_the_project(self) -> None:
        stood = ["[05:18:47 ERROR]: --- DO NOT REPORT THIS TO PAPER - THIS IS NOT A BUG OR A CRASH  - 26.3-277-1f0289c (MC: 26.3) ---", "[05:18:47 ERROR]: The server has not responded for 10 seconds! Creating thread dump",
                 "[05:18:47 ERROR]: ------------------------------", "[05:18:47 ERROR]: \t\tjava.base@25/java.lang.Object.wait(Native Method)"]
        self.assertEqual(mckit_try.troubles(stood), [])
        self.assertEqual(mckit_try.troubles(["[10:56:19 ERROR]: Failed to request yggdrasil public key"]), [], "no internet is no fault of the project")
        self.assertEqual(len(mckit_try.troubles([*stood, "[05:18:48 ERROR]: Failed to load function town:start/first"])), 1)


class AServerThatDies(Case):
    def test_the_reason_is_named_when_the_system_ended_it(self) -> None:
        self.assertIn("ran out of memory", mckit_try.died(-9, Path("console.log"), "while it was starting")[0])
        self.assertIn("console.log", mckit_try.died(1, Path("console.log"), "in the middle of the test")[1])


class Moving(Case):
    """mckit version 26.3, and back."""

    def test_there_and_back(self) -> None:
        project = self.project(None)
        with mock.patch.object(mckit_history, "keep", return_value=4):
            moved, said = quiet(mckit_version.move, project, NEW)
            self.assertTrue(moved)
            self.assertIn("version 4", said)
            self.assertEqual(json.loads((project.root / "mckit.json").read_text())["minecraft"], NEW)
            self.assertFalse(quiet(mckit_version.move, Project.load(project.root), NEW)[0])          # it is there already
            self.assertTrue(quiet(mckit_version.move, Project.load(project.root), OLD)[0])
        self.assertEqual(mckit_version.of(Project.load(project.root)), OLD)

    def test_a_pack_of_the_old_version_is_not_touched(self) -> None:
        files = {"pack.mcmeta": b'{"pack": {"min_format": [94, 1], "max_format": 94, "description": "x"}}', "data/town/function/a.mcfunction": b"say hi\n"}
        self.assertIs(mckit_version.translated(files, "data", OLD), files)

    def test_each_version_reads_its_own_words_from_one_zip(self) -> None:
        body = b'execute if predicate {condition:"minecraft:entity_properties",entity:"this",predicate:{flags:{is_on_ground:true}}} run say hi\n'
        files = {"pack.mcmeta": b'{"pack": {"min_format": [94, 1], "max_format": 94, "description": "x"}}', "data/town/function/a.mcfunction": body, "data/town/function/b.mcfunction": b"say same\n"}
        out = mckit_version.translated(files, "data", NEW)
        project = self.project(NEW)
        for name in ("data", "resources"):
            (project.root / project.results).mkdir(exist_ok=True)
            with zipfile.ZipFile(project.root / project.results / f"town-{name}.zip", "w") as z:
                for path, content in out.items():
                    z.writestr(path, content)
        new = mckit_version.finished(project, "data")
        self.assertIn(b'type:"minecraft:entity_properties"', new["data/town/function/a.mcfunction"].replace(b" ", b""))
        self.assertEqual(new["data/town/function/b.mcfunction"], b"say same\n")
        project.config["minecraft"] = OLD
        import pack_port
        self.assertEqual(pack_port.view(out, "data", OLD)["data/town/function/a.mcfunction"], body)

    def test_deploy_knows_which_servers_fit(self) -> None:
        for mine, theirs, good in ((OLD, OLD, True), (NEW, NEW, True), (NEW, TRIAL, True), (OLD, NEW, False), (NEW, OLD, False), (OLD, "1.20.4", False), (NEW, None, True)):
            project = self.project(mine)
            if good:
                self.assertIsInstance(mckit_deploy.fits(project, theirs, "sv"), str)
                continue
            with self.assertRaises(Stop) as stop:
                mckit_deploy.fits(project, theirs, "sv")
            self.assertIn(theirs, stop.exception.problem)
            if theirs in (OLD, NEW):
                self.assertIn(f"version {theirs}", stop.exception.do)                                 # the way out is one command

    def test_a_finished_server_goes_forth_with_a_copy_and_back_to_it(self) -> None:
        folder = self.base / "town-server"
        self.file("town-server/.made-by-mckit")
        self.file("town-server/world/level.dat")
        self.file("town-server/version_history.json", '{"currentVersion":"1.21.11-133-55000b1 (MC: 1.21.11)"}')
        self.assertIsNone(mckit_ship.other_version(folder, OLD))
        said = mckit_ship.other_version(folder, NEW)
        self.assertIn("town-server-1.21.11", said)
        self.assertTrue((self.base / "town-server-1.21.11/world/level.dat").is_file())
        self.file("town-server/.paper/version_history.json", AFTER_AN_UPDATE)
        self.file("town-server/world/new.txt")
        self.assertIn("is back", mckit_ship.other_version(folder, OLD))
        self.assertFalse((folder / "world/new.txt").exists())
        self.assertTrue((self.base / "town-server-26.3/world/new.txt").is_file())

    def test_start_files_ask_for_the_right_java(self) -> None:
        for version, need in ((OLD, 21), (NEW, 25), (TRIAL, 25)):
            self.assertEqual(mckit_version.java(version), need)
            for text in (mckit_ship.START_SH, mckit_ship.START_BAT):
                made = text.format(ns="town", port=1, java=need)
                self.assertIn(f"version={need}", made)
                self.assertNotIn("java}", made)


class PacksOfOthers(Case):
    """extra/ may hold a pack that only newer versions can read. It keeps its form and lies on top, for the versions it names."""
    META = lambda self, low, high: json.dumps({"pack": {"description": "x", "min_format": low, "max_format": high}}).encode()

    def test_a_pack_for_newer_versions_lies_on_top_for_those(self) -> None:
        import pack_port
        tag = lambda *names: json.dumps({"values": list(names)}).encode()
        ours = mckit_version.translated({"pack.mcmeta": self.META([94, 1], 94), "data/minecraft/tags/function/load.json": tag("town:load"), "data/town/function/load.mcfunction": b"say town\n"}, "data", NEW)
        theirs = {"pack.mcmeta": self.META([121, 0], 200), "data/minecraft/tags/function/load.json": tag("new:load"), "data/new/function/load.mcfunction": b"posteffect add @a new:dream\n"}
        self.assertTrue(mckit_build.only_newer(theirs))
        self.assertFalse(mckit_build.only_newer({"pack.mcmeta": self.META(75, 200), "data/a": b""}))
        out = mckit_build.lay_over(ours, "data", [("extra/new.zip", theirs)], NEW)
        for version, names in ((OLD, ["town:load"]), (NEW, ["town:load", "new:load"]), (TRIAL, ["town:load", "new:load"])):
            seen = pack_port.view(out, "data", version)
            self.assertEqual(json.loads(seen["data/minecraft/tags/function/load.json"])["values"], names, version)
            self.assertEqual("data/new/function/load.mcfunction" in seen, version != OLD, version)
            self.assertEqual(seen["data/town/function/load.mcfunction"], b"say town\n")

    def test_two_answers_to_one_question_stop_the_build(self) -> None:
        ours = {"pack.mcmeta": self.META([94, 1], 129), "data/town/function/load.mcfunction": b"say one\n"}
        theirs = {"pack.mcmeta": self.META([121, 0], 129), "data/town/function/load.mcfunction": b"say two\n"}
        with self.assertRaises(Stop) as stop:
            mckit_build.lay_over(ours, "data", [("extra/new.zip", theirs)], NEW)
        self.assertIn("extra/new.zip", stop.exception.problem)


class TheCommand(Case):
    def test_new_try_and_version_know_their_words(self) -> None:
        import mckit
        with mock.patch.dict(os.environ, {"MCKIT_CACHE": str(self.base / "cache")}):
            self.project(None)
            code, out = quiet(mckit.main, ["version", "--project", str(self.base / "town")])
        self.assertEqual(code, 0)
        self.assertIn(OLD, out)
        self.assertIn(NEW, out)
        for words in (["try", "--guest", "Nam", "--fresh-copy", "--smoke"], ["new", "X", "--minecraft", "26.3", "--server", "localhost"]):
            with contextlib.redirect_stderr(io.StringIO()) as said, contextlib.redirect_stdout(io.StringIO()), mock.patch.dict(os.environ, {"MCKIT_CACHE": str(self.base / "cache")}):
                try:
                    mckit.main([*words, "--project", str(self.base / "nowhere")] if words[0] == "try" else [*words, "--no-build", "--folder", str(self.base / "y"), "--nonsense"])
                except SystemExit:
                    pass
            self.assertNotIn(words[1], [w for line in said.getvalue().splitlines() if "unrecognized" in line for w in line.split()])

    def test_guest_and_player_are_two_people(self) -> None:
        project = self.project(NEW)
        ask = argparse.Namespace(accept_eula=True, smoke=False, player="Nam", guest="nam", fresh_copy=False, memory="1G", port=1, paper=None, fresh=False, offline=True)
        with self.assertRaises(Stop) as stop:
            mckit_try.run(project, ask)
        self.assertIn("two names", stop.exception.do)


if __name__ == "__main__":
    unittest.main()
