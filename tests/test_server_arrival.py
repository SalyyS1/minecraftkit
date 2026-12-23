"""What a newcomer finds on a new server: the arrival island, its protection, the first tasks, and whether the plan tells the truth about it.
Without internet and without a real server."""
from __future__ import annotations

import contextlib
import gzip
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mc_versions  # noqa: E402
import server_arrival as arrival  # noqa: E402
import server_setup as s  # noqa: E402

SKY = "mở server skyblock 20 người, có người chơi điện thoại"


def run(*argv: str) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = s.main(list(argv))
    return code, out.getvalue()


def plan(*argv: str) -> dict:
    code, text = run("plan", *argv, "--json")
    if code:
        raise AssertionError(text)
    return json.loads(text)


def server_arrival_game(p: dict) -> str:
    return arrival.game_of(p["plugins"])


def make(folder: Path, *argv: str) -> dict:
    """The folder of a server without its jars and without the settings that come out of them."""
    with mock.patch.object(s, "fetch"), mock.patch.object(s, "configure", return_value={}):
        code, text = run("make", str(folder), *argv)
    if code:
        raise AssertionError(text)
    return json.loads((folder / s.MARK).read_text(encoding="utf-8"))["plan"]


class Pretend:
    """A server that keeps what is typed into its window."""
    def __init__(self, *_):
        self.typed, self.lines, self.island_stands, self.process = [], ["[10:00:00 INFO]: Done (3.1s)!"], None, mock.Mock(returncode=0)

    def type(self, line):
        self.typed.append(line)

    def wait(self, pattern, seconds):
        return re.match(r"(.*)", "64.0")

    def stop(self):
        return True


class Tasks(unittest.TestCase):
    def files(self, *plugins, language="vi") -> dict:
        return {name.split("/database/")[1]: json.loads(text) for name, text in arrival.task_files(["challenges", *plugins], language).items()}

    def test_the_first_six_are_there_and_belong_together(self):
        files = self.files("bskyblock", "level")
        tasks = {f["uniqueId"]: f for name, f in files.items() if name.startswith("Challenge/")}
        steps = sorted((f for name, f in files.items() if name.startswith("ChallengeLevel/")), key=lambda f: f["order"])
        self.assertEqual(len(steps[0]["challenges"]), 6)
        self.assertEqual({c for f in steps for c in f["challenges"]}, set(tasks))
        for name, f in files.items():
            self.assertEqual(name.split("/")[1], f["uniqueId"] + ".json")
            self.assertTrue(f["uniqueId"].startswith("bskyblock_"), "the addon finds the tasks of a world by the beginning of their ids")
        for step in steps:
            self.assertEqual(step["world"], "bskyblock_world")
            self.assertTrue(all(tasks[c]["level"] == step["uniqueId"] for c in step["challenges"]))
            self.assertLess(step["waiverAmount"], len(step["challenges"]))
        self.assertEqual(tasks["bskyblock_first_tree"]["friendlyName"], "&a&lCái cây đầu tiên")
        self.assertEqual(self.files("bskyblock", language="en")["Challenge/bskyblock_first_tree.json"]["friendlyName"], "&a&lThe first tree")

    def test_nothing_is_asked_that_this_server_does_not_have(self):
        block = self.files("aoneblock")
        self.assertIn("Challenge/aoneblock_kitchen.json", block)
        self.assertFalse([n for n in block if "stone_machine" in n or "first_tree" in n], "OneBlock begins without a tree and without a chest")
        self.assertFalse([n for n, f in block.items() if f.get("requirements", {}).get("parameters", {}).get("requiredIslandLevel")], "island levels need the addon Level")
        self.assertEqual(arrival.task_files(["challenges"], "vi"), {})

    def test_names_of_things(self):
        blocks = json.loads((ROOT / "data" / "block-states-1.21.11.json").read_text(encoding="utf-8"))["blocks"]
        spoken = arrival.words()["challenges"]["challenges"]
        for step in arrival.tasks()["steps"]:
            for thing in (step, *step["tasks"]):
                for name in (*thing.get("give", {}), *thing.get("have", {}), *thing.get("near", {})):
                    self.assertIn(name.lower(), spoken["materials"], "without a word for it the Vietnamese window shows English")
                for name in thing.get("near", {}):
                    self.assertIn(name.lower(), blocks)
                for name in thing.get("animals", {}):
                    self.assertIn(name.lower(), spoken["entities"])
                self.assertEqual(len(thing["name"]), 2)
                for line in (x for text in thing.get("text", ()) for x in text):
                    self.assertLessEqual(len(line), 45, line)

    def test_an_old_server_with_an_empty_list(self):
        with tempfile.TemporaryDirectory() as t:
            folder, addons = Path(t), Path(t) / "plugins" / "BentoBox" / "addons"
            addons.mkdir(parents=True)
            (folder / "server.properties").write_text("online-mode=true\n")
            self.assertEqual(run("tasks", t)[0], 2)
            for name in ("BSkyBlock-1.21.0.jar", "Challenges-1.9.0.jar"):
                (addons / name).touch()
            self.assertIn("The list of island tasks is empty", [f.title for f in s.check(folder, 25)])
            code, text = run("tasks", t, "--language", "vi")
            self.assertEqual(code, 0, text)
            self.assertNotIn("The list of island tasks is empty", [f.title for f in s.check(folder, 25)])
            self.assertTrue((folder / "plugins/BentoBox/locales/Challenges/vi.yml").is_file())
            self.assertFalse((folder / "plugins/DeluxeMenus").exists(), "nothing else is written")
            code, text = run("tasks", t)
            self.assertEqual((code, "nothing was changed" in text), (2, True))


class Words(unittest.TestCase):
    def test_vietnamese_for_essentials(self):
        text = arrival.essentials_words()
        text.encode("ascii")                                            # Java reads these files letter by letter
        lines = dict(x.split("=", 1) for x in text.splitlines())
        self.assertIn("d\\u1ECBch chuy\\u1EC3n", lines["tpaCommandDescription"])
        self.assertNotIn("bây giờ", arrival.words()["essentials"]["now"])

    def test_the_window_of_tasks(self):
        text = s.own_files(plan(SKY))["plugins/BentoBox/locales/Challenges/vi.yml"]
        self.assertEqual(s.yaml_problems(text), [])
        self.assertEqual(s.read_yaml(text)["challenges/gui/titles/player-gui"], "<black><bold>Nhiệm vụ đảo")
        self.assertNotIn("plugins/BentoBox/locales/Challenges/vi.yml", s.own_files(plan("skyblock for 20 players")))


class Place(unittest.TestCase):
    def test_the_pack_of_the_empty_world(self):
        files = arrival.pack("26.3")
        meta = json.loads(files["pack.mcmeta"])["pack"]
        self.assertEqual(meta["min_format"], mc_versions.release("26.3")["data"])
        self.assertGreaterEqual(meta["max_format"], mc_versions.release("26.4.1")["data"], "the server starts after an update as well")
        self.assertEqual(json.loads(files["data/minecraft/tags/function/tick.json"]), {"values": ["spawn:catch"]})
        for name in ("build", "catch", "back"):
            self.assertIn(f"data/spawn/function/{name}.mcfunction", files)
        self.assertRegex(files["data/spawn/function/build.mcfunction"].decode(), r"setworldspawn 0 65 0 0 0\n", "since 1.21.9 it wants both angles")
        self.assertEqual(gzip.decompress(files["data/spawn/structure/island.nbt"])[:3], b"\n\0\0")

    def test_a_newcomer_has_ground_under_his_feet(self):
        try:
            import map_builder
        except ImportError:
            self.skipTest("needs numpy")
        found = map_builder.read_nbt(gzip.decompress(arrival.drawing()))
        names = [p["Name"].removeprefix("minecraft:") for p in found["palette"]]
        at = {tuple(b["pos"][i] + arrival.CORNER[i] for i in range(3)): names[b["state"]] for b in found["blocks"]}
        x, y, z = arrival.HERE
        for dx, dz in ((0, 0), (0, 3), (2, 3), (1, 1), (-1, -1)):       # himself, the floating text, the guide
            self.assertIn((x + dx, y - 1, z + dz), at)
            self.assertNotIn((x + dx, y, z + dz), at)
            self.assertNotIn((x + dx, y + 1, z + dz), at)
        self.assertGreater(min(p[1] for p in at), arrival.FALLEN, "nobody is caught while he stands on it")

    def test_make_writes_the_world_only_for_islands(self):
        with tempfile.TemporaryDirectory() as t:
            sky = make(Path(t) / "sky", SKY)
            self.assertIn("worldguard", sky["plugins"])
            props = s.read_properties(Path(t) / "sky")
            self.assertEqual(props["level-type"], "minecraft:flat")
            self.assertEqual(json.loads(props["generator-settings"])["layers"][0]["block"], "minecraft:air")
            self.assertTrue((Path(t) / "sky/world/datapacks/spawn/data/spawn/structure/island.nbt").is_file())
            self.assertTrue((Path(t) / "sky/plugins/BentoBox/database/Challenge/bskyblock_first_tree.json").is_file())
            make(Path(t) / "sky", SKY)                                  # again before the first start: the pack alone is no world
            make(Path(t) / "land", "survival for 20")
            self.assertFalse((Path(t) / "land/world").exists())
            old = make(Path(t) / "old", SKY, "--minecraft", "1.21.11")
            self.assertFalse((Path(t) / "old/world").exists())
            self.assertTrue(any("chưa ai bảo vệ" in n for n in old["notes"]), "where it is ordinary land, the plan says so")

    def start(self, folder: Path) -> tuple[Pretend, str]:
        s.write(folder / "eula.txt", "eula=true\n")
        server = Pretend()
        with mock.patch.object(s, "Server", lambda *_: server), mock.patch.object(s, "java_version", return_value=99), mock.patch.object(s, "java_for", return_value="java"), mock.patch.object(s.time, "sleep"), \
                mock.patch.object(s, "spawn_of", return_value=(100, 70, -40)), mock.patch.object(s, "free_memory", return_value=0):
            _, text = run("start", str(folder), "--port", "1")
        return server, text

    def test_the_first_start_builds_and_protects(self):
        with tempfile.TemporaryDirectory() as t:
            make(Path(t) / "sky", SKY)
            server, text = self.start(Path(t) / "sky")
            self.assertIn("function spawn:build", server.typed)
            self.assertIn("rg flag -w world __global__ passthrough deny", server.typed)
            self.assertIn("ok  the arrival island stands", text)
            self.assertIn("ok  the island tasks are there", text)
            self.assertIn("BAD the arrival place in world is not protected", text, "nobody wrote the region down here")
            s.write(Path(t) / "sky/plugins/WorldGuard/worlds/world/regions.yml", "regions:\n    __global__:\n        flags: {passthrough: deny}\n")
            server, text = self.start(Path(t) / "sky")
            self.assertEqual(server.typed, [], "later starts change nothing")
            self.assertIn("ok  the arrival place in world is protected", text)
            hologram = (Path(t) / "sky/plugins/DecentHolograms/holograms/welcome.yml").read_text(encoding="utf-8")
            self.assertIn("/island", hologram)

    def test_a_spawn_that_came_later_is_protected_at_the_next_start(self):
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t) / "sky"
            make(folder, SKY)
            self.start(folder)
            props = (folder / "server.properties").read_text()
            (folder / "server.properties").write_text(props.replace("gamemode=survival", "gamemode=adventure") + "level-name=market_spawn\n")          # as mckit.py deploy does
            self.assertIn("rg flag -w market_spawn __global__ passthrough deny", self.start(folder)[0].typed)
            self.assertEqual(s.read_properties(folder)["gamemode"], "survival", "people take the mode of the spawn to their islands")
            self.assertEqual(self.start(folder)[0].typed, [])
            mark = json.loads((folder / s.MARK).read_text(encoding="utf-8"))
            del mark["protected"]
            s.write(folder / s.MARK, json.dumps(mark))
            self.assertEqual(self.start(folder)[0].typed, [], "a server of an older kit stays as it is")

    def test_worldguard_may_come_later(self):
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t) / "smp"
            make(folder, "--kind", "smp")
            self.assertFalse([x for x in self.start(folder)[0].typed if x.startswith("rg ")])
            mark = json.loads((folder / s.MARK).read_text(encoding="utf-8"))
            mark["plan"]["plugins"] += ["worldedit", "worldguard"]      # as add does
            s.write(folder / s.MARK, json.dumps(mark))
            self.assertIn("rg define -w world spawn", self.start(folder)[0].typed)
            make(Path(t) / "plots", "creative server with plots for 10 players")
            for _ in range(2):
                self.assertFalse([x for x in self.start(Path(t) / "plots")[0].typed if x.startswith("rg ")], "a region would close the first plots")

    def test_natural_land_is_protected_around_the_arrival_point(self):
        with tempfile.TemporaryDirectory() as t:
            make(Path(t) / "land", "sv sinh tồn 20 người")
            typed = self.start(Path(t) / "land")[0].typed
            self.assertIn("//pos1 80,-64,-60", typed)
            self.assertIn("//pos2 120,319,-20", typed)
            self.assertIn("rg define -w world spawn", typed)
            self.assertTrue(any("deny-message" in x and "Quanh spawn" in x for x in typed))
            self.assertFalse([x for x in typed if "__global__" in x])
            make(Path(t) / "box", "boxpvp 20 players")
            typed = self.start(Path(t) / "box")[0].typed
            self.assertFalse([x for x in typed if " pvp " in x], "fighting is the game there")


class Truth(unittest.TestCase):
    """What the plan and the page for the owner say is what is made."""

    def test_every_kind_says_where_people_arrive(self):
        for kind in s.table()["kinds"]:
            for language in ("en", "vi"):
                first = plan("--kind", kind, "--language", language)["notes"][0]
                self.assertRegex(first, "Người chơi|Cửa" if language == "vi" else "layers arrive|door", kind)

    def test_the_menu_has_only_buttons_that_do_something(self):
        def menu(*words):
            return s.own_files(plan(*words))["plugins/DeluxeMenus/gui_menus/menu.yml"]
        block = menu("sv oneblock 20 người")
        self.assertIn('"[player] ob<delay=2>"', block)
        self.assertNotIn("island level", block, "there is no Level on that server")
        sky = menu(SKY)
        self.assertIn('"[player] island challenges<delay=2>"', sky)
        self.assertNotIn("challenges", menu("--kind", "skyblock"))
        self.assertNotIn("bw autojoin", menu("cụm server có sảnh chờ, nhiều chế độ", "--kind", "network"))
        self.assertIn("/t new", menu("server towny 20 người"))

    def test_one_island_for_all_or_each_his_own(self):
        """The question is asked, the answer is done, and the plan says which it is."""
        def size(p):
            return s.settings(p)[server_arrival_game(p)][0][2]
        ask = plan("sv oneblock cho 15 đứa bạn")
        self.assertEqual((ask["islands"], ask["team"], size(ask)["island/max-team-size"][0]), ("own", 4, 4))
        self.assertIn("--islands one", ask["ask"][0])
        self.assertIn("mời thêm được 3 bạn", ask["notes"][0])
        self.assertIn("Cần hỏi:", run("plan", "sv oneblock cho 15 đứa bạn")[1])
        for answer in ("sv oneblock cho 15 đứa bạn, cả nhóm chung một khối", "sv oneblock cho 15 đứa bạn", "skyblock for 15 friends, all share one island"):
            one = plan(answer, *([] if "chung" in answer or "share" in answer else ["--islands", "one"]))
            self.assertEqual((one["team"], size(one)["island/max-team-size"][0], size(one)["world/max-islands"][0]), (16, 16, 1), answer)
            self.assertNotIn("ask", one)
            self.assertIn("16", one["notes"][0])
            files = s.own_files(one)
            for text in (files["plugins/Essentials/motd.txt"], s.TEXTS[one["language"]]["hologram_shared"][1]):
                self.assertNotRegex(text, "đảo riêng|of your own")
            self.assertTrue(any("too-many-islands" in text for text in files.values()), "who types the command second is told what to do")
        for answer in ("sv oneblock cho 15 đứa bạn, mỗi người một khối", "skyblock for 15 friends, each his own island", "skyblock, không chung đảo, mỗi đứa một đảo"):
            own = plan(answer)
            self.assertEqual((own["islands"], own["team"]), ("own", 4), answer)
            self.assertNotIn("ask", own)
            self.assertNotIn("world/max-islands", size(own))
        for words in ("one block for the boys", "Mỗi người một đảo, hay cả nhóm chung một đảo? sv skyblock"):
            self.assertIn("ask", plan(words), "a question or the name of the kind is no answer")
        self.assertNotIn("ask", plan("survival for 15 friends"))

    def test_how_to_invite_stands_where_people_look(self):
        for words, command in (("sv oneblock 20 người", "ob"), (SKY, "island")):
            p = plan(words)
            files = s.own_files(p)
            self.assertIn(f"/{command} team invite TÊN", files["plugins/Essentials/help.txt"])
            self.assertIn(f"/{command} team invite TÊN", files["plugins/DeluxeMenus/gui_menus/menu.yml"])
            self.assertIn(f"/{command} team invite TÊN", s.guide(s.table(), p, {}).split("## Cấp bậc")[0])
            self.assertNotIn("{", files["plugins/DeluxeMenus/gui_menus/menu.yml"].split("items:")[1])
            english = s.own_files(plan(words, "--language", "en"))
            self.assertIn(f"/{command} team invite NAME", english["plugins/Essentials/help.txt"])

    def test_vietnamese_names_for_oneblock_and_no_english_heads(self):
        p = plan("sv oneblock 20 người")
        phases = {target.rsplit("/", 1)[1]: values for target, _, values in s.settings(p)["aoneblock"][1:]}
        self.assertEqual(phases["0_plains.yml"]["0/name"][0], "Đồng cỏ")
        self.assertEqual(len([f for f in phases if f.endswith("_chests.yml")]), 21, "the addon copies its own files only into an empty folder, so the chests come too")
        self.assertIn("16000_goto_0.yml", phases)
        for file, values in phases.items():
            for name, (text, _) in values.items():
                self.assertNotRegex(text, r"\b[Tt]he (?!End)|[A-Za-z]+ Cave", file)
        files = s.own_files(p)
        bar = s.read_yaml(files["plugins/BentoBox/locales/AOneBlock/vi.yml"])["aoneblock/actionbar/status"]
        self.assertTrue(bar.replace("</yellow>", "").endswith("[phase-name]"), "empty before the first block: nothing may stand behind or before it")
        self.assertNotIn("Giai đoạn", bar)
        self.assertIn("no-permission-subcommands=", files["plugins/LuckPerms/translations/custom/en.properties"])
        messages = files["plugins/Essentials/messages/messages_vi.properties"]
        self.assertNotIn("{2}", re.search(r"^infoPages=(.*)$", messages, re.M)[1], "EssentialsX puts the English name of the command there")
        self.assertTrue(files["plugins/Essentials/help.txt"].startswith("&6Các lệnh"))
        english = s.own_files(plan("oneblock for 20 players"))
        self.assertNotIn("plugins/LuckPerms/translations/custom/en.properties", english)
        self.assertEqual(len(s.settings(plan("oneblock for 20 players"))["aoneblock"]), 1)

    def test_plots_have_a_world(self):
        with_plots = plan("creative server with plots for 10 players")
        self.assertIn("plotme", with_plots["plugins"])
        files = s.own_files(with_plots)
        self.assertEqual(s.read_yaml(files["bukkit.yml"])["worlds/world/generator"], "PlotMe")
        self.assertIn("/plotme auto", files["plugins/Essentials/motd.txt"])
        self.assertIn("plotme.use", s.rights(with_plots)["default"])
        self.assertFalse(any("PlotMe" in x for x in with_plots["open"]), "it is no work that is left")
        self.assertNotIn("bukkit.yml", s.own_files(plan("--kind", "creative")))

    def test_help_names_only_what_is_there(self):
        def page(*words):
            return s.own_files(plan(*words))["plugins/Essentials/help.txt"]
        sky = page(SKY)
        for part in ("/menu", "/island challenges", "/island level", "/tpa TÊN", "/shop"):
            self.assertIn(part, sky)
        self.assertNotIn("/claim", sky)
        self.assertNotIn("{", sky)
        self.assertIn("/claim 5", page("survival for 20 players"))
        self.assertNotIn("/home", page("sv bedwars cho 16 người"))
        block = page("sv oneblock 20 người")
        self.assertIn("&e/ob&f", block)
        self.assertNotIn("/ob level", block)
        self.assertNotIn("plugins/Essentials/help.txt", s.own_files(plan("survival", "--minecraft", "1.21.11")))

    def test_the_rule_of_the_hearts_is_told(self):
        self.assertIn("/hearts", s.own_files(plan("sv lifesteal 20 người"))["plugins/Essentials/motd.txt"])

    def test_the_mines_of_a_box(self):
        self.assertTrue(any("CataMines" in x for x in plan("boxpvp 20 players")["open"]))
        self.assertTrue(any("add catamines" in x for x in plan("--kind", "boxpvp")["open"]))
        self.assertTrue(any("CataMines" in x for x in plan("sv prison 20 người")["open"]), "a prison without its mines is said to be one")
        self.assertEqual(plan("--kind", "survival")["open"], [])

    def test_extras_are_no_work_to_do(self):
        code, text = run("plan", SKY)
        self.assertIn("\n- Có thể thêm, miễn phí:", text)
        self.assertNotIn("Còn phải làm: Có thể", text)

    def test_the_owner_reads_how_phones_join_and_the_first_word_to_type(self):
        p = plan(SKY)
        page = s.guide(s.table(), p, {})
        self.assertIn("Thêm máy chủ", page)
        self.assertIn("`19132`", page)
        self.assertLess(page.index("/island"), page.index("## Cấp bậc"))
        self.assertNotIn("guard FOLDER", page)
        self.assertNotIn("{", page.split("## Plugin")[0])
        self.assertNotIn("19132", s.guide(s.table(), plan("skyblock for 20 players"), {}))
        self.assertIn("/island", s.own_files(p)["plugins/Essentials/motd.txt"])


class Memory(unittest.TestCase):
    def test_java_does_not_begin_without_room(self):
        with mock.patch.object(s, "free_memory", return_value=2400), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(s.room_for(1500, True), 1500)
            self.assertEqual(s.room_for(4096, False), 1900, "without a wish it takes what is there")
            self.assertIn("1900 MB instead of 4096", out.getvalue())
            with self.assertRaises(s.Stop) as stop:
                s.room_for(4096, True)
            self.assertIn("--heap 1900", stop.exception.todo)
        with mock.patch.object(s, "free_memory", return_value=900), self.assertRaises(s.Stop) as stop:
            s.room_for(4096, False)
        self.assertNotIn("--heap", stop.exception.todo, "nothing fits, so nothing is offered")
        with mock.patch.object(s, "free_memory", return_value=0):
            self.assertEqual(s.room_for(4096, False), 4096, "an unknown system is not held up")

    def test_start_asks_first(self):
        with tempfile.TemporaryDirectory() as t:
            make(Path(t) / "x", "survival for 20")
            s.write(Path(t) / "x" / "eula.txt", "eula=true\n")
            with mock.patch.object(s, "free_memory", return_value=800), mock.patch.object(s, "java_version", return_value=99), mock.patch.object(s, "java_for", return_value="java"), mock.patch.object(s, "Server", side_effect=AssertionError("Java began")):
                code, text = run("start", str(Path(t) / "x"), "--port", "1")
            self.assertEqual(code, 2)
            self.assertIn("Only 800 MB", text)

    @unittest.skipUnless(Path("/proc/meminfo").is_file(), "Linux")
    def test_the_number_of_this_computer(self):
        self.assertGreater(s.free_memory(), 0)
        self.assertLess(s.free_memory(), s.memory_of_machine())


if __name__ == "__main__":
    unittest.main()
