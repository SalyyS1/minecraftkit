"""The one place that knows versions: its numbers, and what a text, a folder, a log, a pack or an address means."""
import gzip
import io
import json
import re
import struct
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mc_versions as mv  # noqa: E402


def level(data_version: int, name: str) -> bytes:
    """A level.dat with nothing in it but the version."""
    word = lambda text: struct.pack(">H", len(text)) + text.encode()
    version = b"\x0a" + word("Version") + b"\x03" + word("Id") + struct.pack(">i", data_version) + b"\x08" + word("Name") + word(name) + b"\0"
    return gzip.compress(b"\x0a" + word("") + b"\x0a" + word("Data") + version + b"\x03" + word("DataVersion") + struct.pack(">i", data_version) + b"\0\0")


class Table(unittest.TestCase):
    def test_numbers_of_the_official_version_files(self):
        """Read out of version.json of each client on 23 December 2026."""
        for version, protocol, world, resource, data, java in (("1.21.11", 774, 4671, [75, 0], [94, 1], 21), ("26.1", 775, 4786, [84, 0], [101, 1], 25), ("26.2", 776, 4903, [88, 0], [107, 1], 25),
                                                               ("26.3", 777, 5023, [97, 1], [121, 0], 25), ("26.4", 778, 5136, [104, 0], [129, 0], 25), ("26.4.1", 779, 5141, [104, 0], [129, 0], 25)):
            r = mv.release(version)
            self.assertEqual((r["protocol"], r["data_version"], r["resource"], r["data"], r["java"]), (protocol, world, resource, data, java), version)

    def test_every_release_has_every_field_and_the_numbers_grow(self):
        last = None
        for version in mv.releases():
            r = mv.release(version)
            for key in ("released", "protocol", "data_version", "resource", "data", "java", "world", "paper", "folia", "server", "breaks", "velocity"):
                self.assertIn(key, r, version)
            self.assertRegex(r["server"]["sha1"], r"^[0-9a-f]{40}$")
            self.assertTrue(r["server"]["url"].startswith("https://piston-data.mojang.com/"))
            self.assertIn(r["paper"]["state"], ("none", "alpha", "beta", "stable"))
            self.assertEqual(r["world"], "dimensions" if version.startswith("26.") else "folders")
            now = (r["released"], r["protocol"], r["data_version"], r["resource"], r["data"], r["java"])
            if last:
                self.assertTrue(all(a <= b for a, b in zip(last, now)), version)
                self.assertGreater(now[2], last[2])
            last = now

    def test_order_and_forms(self):
        self.assertEqual(sorted(["26.4.1", "1.21.11", "26.1", "1.21.4", "26.4"], key=mv.order), ["1.21.4", "1.21.11", "26.1", "26.4", "26.4.1"])
        self.assertEqual(mv.forms(), ["1.21.11", "26.1", "26.2", "26.3", "26.4"])
        self.assertEqual([mv.form(v) for v in ("1.21.10", "1.21.11", "26.1.2", "26.4.1")], [None, "1.21.11", "26.1", "26.4"])
        self.assertEqual(mv.last_of("26.1"), "26.1.2")
        with self.assertRaisesRegex(ValueError, "26.9 is not in data/versions.json"):
            mv.release("26.9")

    def test_generators_draw_the_oldest_form(self):
        self.assertEqual(json.dumps({"description": "x", **mv.drawn("resource")}), '{"description": "x", "min_format": [75, 0], "max_format": 75}')
        self.assertEqual(json.dumps(mv.drawn("data")), '{"min_format": [94, 1], "max_format": 94}')

    def test_no_script_of_the_generators_keeps_a_format_of_its_own(self):
        for name in ("clip_pack", "cutscene_kit", "dialog_kit", "hands_kit", "model_kit", "pack_kit", "crate_kit", "structure_kit", "aseprite_pack_exporter", "datapack_auditor"):
            text = (ROOT / "scripts" / f"{name}.py").read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"m(?:in|ax)_format\"?: *\[?\d|\[75, 0\]|\[94, [01]\]", text), name)


class Names(unittest.TestCase):
    def test_blocks_of_a_version(self):
        old, new, newest = mv.blocks("1.21.11"), mv.blocks("26.3"), mv.blocks("26.4.1")
        self.assertEqual((len(old), len(new), len(newest)), (1166, 1286, 1311))
        self.assertFalse(set(old) - set(newest), "no block was ever removed")
        self.assertEqual((old["oak_sign"][1]["rotation"], new["oak_sign"][1]["rotation"]), ("0", "8"))
        self.assertIn("poplar_planks", new)
        self.assertNotIn("poplar_planks", mv.blocks("26.2"))
        self.assertEqual(mv.blocks(), new)

    def test_since_when_a_name_exists(self):
        kinds = lambda name: {f["kind"]: (f["since"], f["until"]) for f in mv.since(name)}      # noqa: E731
        self.assertEqual(kinds("minecraft:poplar_planks"), {"block": ("26.3", None), "item": ("26.3", None)})
        self.assertEqual(kinds("swing_animation"), {"data_component_type": ("1.21.11", "26.3")})
        self.assertEqual(kinds("intentionally_empty"), {"sound_event": ("1.21.11", "26.4")})
        self.assertEqual(kinds("stone")["block"], ("1.21.11", None))
        self.assertEqual(mv.since("poplr"), [])

    def test_the_files_can_be_written_again(self):
        """The reports of a server that has one block more and one sound less."""
        import shutil

        import sync_minecraft_versions as sync
        with tempfile.TemporaryDirectory() as folder:
            data, reports = Path(folder) / "data", Path(folder) / "reports"
            data.mkdir()
            reports.mkdir()
            for name in ("block-states-1.21.11.json", "sound-names-1.21.11.json", "names-by-version.json"):
                shutil.copy(ROOT / "data" / name, data / name)
            now = mv.names("26.4")
            blocks = {f"minecraft:{n}": {"properties": p, "states": [{"id": 1, "properties": d, "default": True}]} for n, (p, d) in mv.blocks("26.4").items()}
            blocks["minecraft:sift_stone"] = {"states": [{"id": 1, "default": True}]}
            now["block"].add("sift_stone")
            now["sound_event"].discard("ambient.cave")
            (reports / "blocks.json").write_text(json.dumps(blocks))
            (reports / "registries.json").write_text(json.dumps({f"minecraft:{k}": {"entries": {f"minecraft:{n}": {} for n in names}} for k, names in now.items()}))
            self.assertIn("sift_stone", sync.write_names(reports, "27.1", data))
            entry = json.loads((data / "names-by-version.json").read_text())["versions"]["27.1"]
            self.assertEqual(entry, {"new": {"block": ["sift_stone"]}, "gone": {"sound_event": ["ambient.cave"]}})
            before = (data / "names-by-version.json").read_bytes()
            sync.write_names(reports, "27.1", data)
            self.assertEqual((data / "names-by-version.json").read_bytes(), before)

    def test_clients_are_counted(self):
        import sync_minecraft_versions as sync
        body = io.BytesIO()
        with zipfile.ZipFile(body, "w") as z:
            z.writestr("version.json", json.dumps({"protocol_version": 777, "java_version": 25, "pack_version": {"resource_major": 97, "resource_minor": 1, "data_major": 121, "data_minor": 0}}))
            z.writestr("assets/minecraft/shaders/core/text.vsh", "x")
            z.writestr("assets/minecraft/items/stick.json", "{}")
            z.writestr("assets/minecraft/font/default.json", json.dumps({"providers": [{"type": "minecraft:bitmap"}]}))
            z.writestr("data/minecraft/dialog/server_links.json", "{}")
        url = "https://piston-data.mojang.com/client.jar"
        catalog = {"versions": [{"id": "26.3", "url": "https://piston-meta.mojang.com/26.3.json"}], "details": {"26.3": {"downloads": {"client": {"sha1": "a" * 40, "url": url}}}}}

        class Answer(io.BytesIO):
            headers = {"Content-Length": str(len(body.getvalue()))}

        def opener(request, timeout=0):
            part = request.get_header("Range")
            first, last = (int(x) for x in part.removeprefix("bytes=").split("-")) if part else (0, -1)
            return Answer(body.getvalue()[first:last + 1])
        found = sync.profile("26.3", catalog, opener)
        self.assertEqual((found["protocol"], found["resource_pack"], found["data_pack"]), (777, {"major": 97, "minor": 1}, {"major": 121, "minor": 0}))
        self.assertEqual({k: v for k, v in found["vanilla_inventory"].items() if v}, {"core_shader_files": 1, "item_definition_entries": 1, "built_in_dialog_ids": ["server_links"], "built_in_font_json_files": 1, "observed_font_provider_kinds": ["bitmap"]})


class Words(unittest.TestCase):
    def means(self, text, version, **more):
        found = mv.read(text)
        self.assertEqual(found and found["version"], version, text)
        for key, value in more.items():
            self.assertEqual(found.get(key), value, text)

    def test_wishes(self):
        for text, version in (("sv 26.3", "26.3"), ("mở sv sinh tồn 1.21.11 cho 10 người", "1.21.11"), ("java 25 với mc 26.4.1", "26.4.1"), ("luckperms 5.5.17 cho server 26.3", "26.3"),
                              ("lên 26.3 rồi mà không vào được", "26.3"), ("1,21,11", "1.21.11"), ("server mc 1.20.1 forge", "1.20.1"), ("ver 1.21", "1.21.11"), ("minecraft 26", "26.3")):
            self.means(text, version)

    def test_what_is_no_version_of_the_game(self):
        for text in ("worldguard 7.0.22", "mình có 26 người chơi", "port 25565", "cập nhật plugin giúp mình", "update the plugin to 3.2", "lùi về bản cũ", ""):
            self.assertIsNone(mv.read(text), text)

    def test_newest_is_the_one_a_server_can_live_on(self):
        for text in ("cập nhật lên bản mới giúp mình", "bản mới nhất", "the latest version", "upgrade my server"):
            self.means(text, "26.3")
            self.assertIn("26.4.1", mv.read(text)["how"])

    def test_a_move_has_two_ends(self):
        self.means("server 1.21.11 muốn lên 26.3", "26.3", **{"from": "1.21.11"})
        self.means("from 26.3 to 26.4.1", "26.4.1", **{"from": "26.3"})
        self.means("đang ở 1.21.4 muốn lên bản mới", "26.3", **{"from": "1.21.4"})
        self.assertIn("cannot go back", mv.read("lùi từ 26.3 về bản 1.21.11")["how"])

    def test_guesses_are_marked(self):
        self.means("ver 1.21", "1.21.11", sure=False)
        self.means("mc 26.5", "26.5", sure=False)
        self.assertIn("Update the kit", mv.read("mc 26.5")["how"])
        self.assertIsNone(mv.read("mc 26.0")["version"])

    def test_logs_and_errors(self):
        self.means("[10:00:00 INFO]: This server is running Paper version 26.3-277-1f0289c (MC: 26.3) (Implementing API version 26.3.build.277-stable)", "26.3", software="paper")
        self.means("[main/INFO]: Starting minecraft server version 26.4.1", "26.4.1")
        self.means("[main/INFO]: Loading Minecraft 1.21.1 with Fabric Loader 0.16.10", "1.21.1")
        self.means("Outdated client! Please use 26.3", "26.3")
        self.assertIn("older", mv.read("Outdated client! Please use 26.3")["how"])
        self.assertIn("newer", mv.read("Outdated server! I'm still on 1.21.11")["how"])
        java = mv.read("compiled by a more recent version of the Java Runtime (class file version 69.0), this version of the Java Runtime only recognizes class file versions up to 65.0")
        self.assertEqual((java["version"], java["java"]), (None, 25))
        self.assertIn("Java 21 was started", java["how"])
        world = mv.read("Attempted to load chunk saved with newer version of minecraft! 5023 > 4671")
        self.assertEqual((world["version"], world["server"]), ("26.3", "1.21.11"))
        self.means("protocol 777", "26.3")
        self.means("Data version: 4671", "1.21.11")
        self.means("data pack format 121", "26.3")
        self.means("resource pack format 97.1", "26.3")


class Files(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.at = Path(self.dir.name)
        self.addCleanup(self.dir.cleanup)

    def put(self, path, body):
        file = self.at / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(body if isinstance(body, bytes) else body.encode())
        return file

    def test_paper_folder_after_an_update(self):
        self.put("version_history.json", '{"currentVersion": "1.21.11-133-55000b1 (MC: 1.21.11)"}')
        self.assertEqual(mv.of_folder(self.at)["version"], "1.21.11")
        self.put(".paper/version_history.json", '{"oldVersion": "1.21.11-133-55000b1 (MC: 1.21.11)", "currentVersion": "26.3-277-1f0289c (MC: 26.3)"}')
        found = mv.of_folder(self.at)
        self.assertEqual((found["version"], found["software"], found["sure"]), ("26.3", "paper", True))

    def test_log_jar_and_loader_folders(self):
        self.assertIsNone(mv.of_folder(self.at))
        jar = self.at / "server.jar"
        with zipfile.ZipFile(jar, "w") as z:
            z.writestr("version.json", json.dumps({"id": "26.4.1", "world_version": 5141}))
        self.assertEqual(mv.of_folder(self.at)["version"], "26.4.1")
        self.put("logs/latest.log", "[12:00:00] [Server thread/INFO]: Starting minecraft server version 26.3\n")
        self.assertEqual(mv.of_folder(self.at)["version"], "26.3")
        self.assertEqual(mv.of_jar(self.put("paper-1.21.11-133.jar", "x"))["version"], "1.21.11")
        with tempfile.TemporaryDirectory() as other:
            (Path(other) / "libraries/net/neoforged/neoforge/21.1.200").mkdir(parents=True)
            found = mv.of_folder(Path(other))
            self.assertEqual((found["version"], found["software"]), ("1.21.1", "neoforge"))

    def test_a_world_that_is_newer_than_the_server(self):
        self.put("version_history.json", '{"currentVersion": "git-Paper-133 (MC: 1.21.11)"}')
        self.put("world/level.dat", level(5023, "26.3"))
        found = mv.of_folder(self.at)
        self.assertIn("cannot open that world", found["warning"])
        self.assertEqual(found["world"]["saved_by"], "26.3")

    def test_a_world_before_its_big_move(self):
        self.put("version_history.json", '{"currentVersion": "26.3-277-1f0289c (MC: 26.3)"}')
        self.put("world/level.dat", level(4671, "1.21.11"))
        found = mv.of_folder(self.at)
        self.assertIn("make a copy first", found["warning"])
        self.assertEqual(found["world"]["layout"], "folders")
        (self.at / "world/dimensions/minecraft/overworld").mkdir(parents=True)
        self.assertNotIn("warning", mv.of_folder(self.at))

    def test_packs_old_and_new_notation(self):
        for meta, kind, fits in (({"pack_format": 94}, "data", ["1.21.11"]), ({"min_format": [94, 1], "max_format": 129}, "data", ["1.21.11", "26.1", "26.1.1", "26.1.2", "26.2", "26.3", "26.4", "26.4.1"]),
                                 ({"pack_format": 75}, "resource", ["1.21.11"]), ({"pack_format": 46, "supported_formats": [46, 64]}, "resource", ["1.21.4", "1.21.5", "1.21.6", "1.21.7", "1.21.8"]),
                                 ({"min_format": [97, 0], "max_format": [97, 1]}, "resource", ["26.3"])):
            with tempfile.TemporaryDirectory() as folder:
                (Path(folder) / ("data" if kind == "data" else "assets")).mkdir()
                (Path(folder) / "pack.mcmeta").write_text(json.dumps({"pack": meta}))
                found = mv.of_pack(Path(folder))
                self.assertEqual((found["kind"], found["fits"]), (kind, fits))

    def test_which_takes_anything(self):
        self.assertEqual(mv.which("sv 26.3")["version"], "26.3")
        self.assertEqual(mv.which(str(self.put("console.log", "Running Paper version 1.21.11-133 (MC: 1.21.11)")))["version"], "1.21.11")
        self.assertEqual(mv.which(str(self.put("w/level.dat", level(4790, "26.1.2"))))["version"], "26.1.2")


class Address(unittest.TestCase):
    def answer(self, version):
        """A server that answers one ping of the server list."""
        import socket

        import mc_proto_client as proto
        listen = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(listen.close)

        def serve():
            try:
                with listen.accept()[0] as sock:
                    sock.settimeout(5)
                    sock.recv(4096)
                    body = proto.encode_mc_string(json.dumps({"version": version, "players": {"max": 5, "online": 0}, "description": "x"}))
                    sock.sendall(proto.encode_varint(len(body) + 1) + b"\0" + body)
                    sock.recv(4096)
            except OSError:
                pass
        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        return mv.which(f"127.0.0.1:{listen.getsockname()[1]}")

    def test_by_name_by_number_and_a_proxy(self):
        self.assertEqual(self.answer({"name": "Paper 26.3", "protocol": 777})["version"], "26.3")
        found = self.answer({"name": "My Server", "protocol": 773})
        self.assertEqual((found["version"], found["sure"]), ("1.21.10", False))
        self.assertIsNone(self.answer({"name": "Velocity 1.7.2-26.4.1", "protocol": 777})["version"])


class Needs(unittest.TestCase):
    def test_sentences_for_the_way_up(self):
        told = mv.needs("26.3")
        text = "\n".join(told["needs"])
        for part in ("Java 25", "Paper is stable", "dimensions/minecraft/overworld", "cannot go back", "121.0", "97.1", "Velocity"):
            self.assertIn(part, text)
        self.assertEqual([line.split(":")[0] for line in told["breaks"]], ["26.1", "26.2", "26.3"])
        self.assertEqual(mv.needs("1.21.11")["breaks"], [])
        self.assertIn("only for trying", "\n".join(mv.needs("26.4.1")["needs"]))


if __name__ == "__main__":
    unittest.main()
