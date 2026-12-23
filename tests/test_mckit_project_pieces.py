"""The words of a wish, the settings behind them, and three starter maps to walk through."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
from project_case import WalkTheMap  # noqa: E402,I001  first: it skips the file where numpy or Pillow is missing

import mckit  # noqa: E402
import mckit_themes  # noqa: E402
import mckit_try  # noqa: E402


class Pieces(WalkTheMap):
    def test_mixed_phrases(self) -> None:
        for text, setting, landmark, ground, extra, unused in (
            ("cyberpunk harbour market", "cyberpunk", "spire", ["harbour"], ["market"], []),
            ("ben cang cuop bien", "pirate", "tower", ["harbour"], [], []),
            ("hang dong phap su", "arcane", "tower", ["cave"], [], []),
            ("snowy mountain village", "winter", "tower", ["mountain"], ["village"], []),
            ("nui tuyet co lau dai", "winter", "keep", ["mountain"], [], []),
            ("dau truong sa mac", "desert", "arena", [], [], []),
            ("haunted forest castle", "undead", "keep", [], ["forest"], []),
            ("neon cave city with trains", "cyberpunk", "spire", ["cave"], ["village"], ["trains"]),
            ("floating sakura islands with a dragon", "sakura", "pagoda", ["island"], [], ["dragon"]),
            ("đền rừng rậm có chợ", "jungle", "temple", [], ["market"], []),
            ("lam cho minh cai server duoi day bien dep xiu", "undersea", "temple", ["undersea"], [], []),
            ("thủy cung", "undersea", "temple", ["undersea"], [], []),
            ("a pretty cool underwater city pls", "undersea", "temple", ["undersea"], ["village"], []),
            ("cyberpunk underwater", "cyberpunk", "spire", ["undersea"], [], []),
        ):
            with self.subTest(text=text):
                _, found, known = mckit_themes.resolve(text)
                land = found["land"]
                self.assertEqual((known, found["name"], land["landmark"], land["ground"], land["extra"], found["unused"]), (True, setting, landmark, ground, extra, unused))
        for text, setting, landmark, ground, things, unused in (                 # wishes as people wrote them; these once became a neon city or a palace
            ("sv sinh tồn kiểu tu tiên trung quốc có tông môn", "xianxia", "pagoda", ["mountain"], ["floating rocks"], []),
            ("miền tây sông nước chợ nổi", "vietnam", "covered bridge", ["harbour"], ["lanterns", "floating market"], []),
            ("hoi an pho co den long", "vietnam", "covered bridge", [], ["lanterns"], []),
            ("miền viễn tây", "western", "saloon", [], [], []),
            ("sv kinh dị bệnh viện bỏ hoang", "horror", "asylum", [], [], []),
            ("skyblock spawn trên mây có thiên thần", "heaven", "sky gate", ["island"], ["clouds"], []),
            ("bedwars lobby kẹo ngọt màu hồng", "candy", "cake", [], [], ["bedwars"]),
            ("vuon co tich nam lun nha nam khong lo", "fairytale", "mushroom", [], [], []),
            ("noel có ông già noel", "holiday", "holiday tree", [], [], []),
            ("viking village with longships", "viking", "longhouse", ["harbour"], [], []),
            ("server pokemon với gym", "neutral", "arena", [], [], ["pokemon"]),
            ("sv làng quê việt nam", "vietnam", "covered bridge", [], ["lanterns"], []),
            ("fantasy elf forest", "fairytale", "mushroom", [], [], []),
            ("thành phố bay steampunk", "tech", "spire", ["island"], [], []),
            ("chợ", "neutral", "tree", [], [], []),
        ):
            with self.subTest(text=text):
                _, found, _ = mckit_themes.resolve(text)
                land = found["land"]
                self.assertEqual((found["name"], land["landmark"], land["ground"], land["things"], found["unused"]), (setting, landmark, ground, things, unused))
        self.assertEqual(mckit_themes.resolve("lobby mau tim den")[0]["colors"] | {"frame": ""}, {"frame": "", "deep": "ink", "accent": "violet", "page": "paper", "glow": "gold"})
        theme, found, known = mckit_themes.resolve("qwertz")
        self.assertEqual((found["name"], known, found["unused"]), ("neutral", False, ["qwertz"]))
        self.assertEqual(mckit_themes.resolve("cave harbour")[1]["unused"], ["harbour"], "one closed cave or open land")
        self.assertEqual(mckit_themes.resolve("winter", palette=["#112233"])[0]["colors"]["accent"], "#112233")

    def test_maps_of_heaven_horror_and_the_sect(self) -> None:
        self.walk_the_map(("thiên đường", "landmark", "white_wool", 80), ("bệnh viện bỏ hoang", "landmark", "podzol", 70), ("tu tiên", "landmark", "cherry_leaves", 95))

    def test_every_preset_names_things_the_kits_know(self) -> None:
        import dialog_styles
        import map_carve  # noqa: F401  adds its house styles
        import map_details
        import pack_armour
        import pack_art
        import pack_items
        import pack_vfx
        import pack_weapons
        from mckit_map_starter import LANDMARKS, source
        for name, p in mckit_themes.PRESETS.items():
            with self.subTest(theme=name):
                self.assertIn(p["base"], pack_art.THEMES)
                self.assertIn(p["style"], dialog_styles.STYLES)
                self.assertIn(p["emblem"], pack_art.ICON_NAMES)
                self.assertTrue({a[1] for a in p["arms"]} <= set(pack_weapons.TYPES))
                self.assertIn(p["armour"][2], pack_armour.HELMETS)
                self.assertTrue({p["fx"][0], p["fx"][1], p["fx"][3]} <= set(pack_vfx.KINDS))
                self.assertIn(p["trinket"][0], {**pack_items.DRAWINGS, **pack_items.DIALS})
                self.assertTrue({p["land"]["house"], p["land"]["second"]} <= set(map_details.STYLES))
                self.assertIn(p["land"]["landmark"], LANDMARKS)
                self.assertIn(p["land"]["goods"], map_details.GOODS)
                compile(source({**p, "land": {**p["land"], "market": True}}, "ns", 'A "quoted" name'), name, "exec")

    def test_log_reader_keeps_real_problems_only(self) -> None:
        lines = ["[08:00:00 WARN]: **** SERVER IS RUNNING IN OFFLINE/INSECURE MODE!", "[08:00:01 INFO]: Done (3.2s)!", "[08:00:02 ERROR]: Failed to load function demo:give/x", "[08:00:02 ERROR]: Failed to load function demo:give/x"]
        self.assertEqual(mckit_try.troubles(lines), ["ERROR: Failed to load function demo:give/x"])

    def test_long_console_replies_are_read_to_the_end(self) -> None:
        import socket
        import struct
        import threading
        ours, theirs = socket.socketpair()

        def pack(text):
            body = struct.pack("<ii", 2, 0) + text.encode() + b"\0\0"
            return struct.pack("<i", len(body)) + body

        def server():
            for reply in ("x" * 4096, None, "second"):
                if reply is None:
                    theirs.sendall(pack("tail"))
                    continue
                theirs.recv(4096)
                theirs.sendall(pack(reply))
        threading.Thread(target=server, daemon=True).start()
        rcon = mckit_try.Rcon.__new__(mckit_try.Rcon)
        rcon.sock = ours
        self.assertEqual(rcon.run("a"), "x" * 4096 + "tail")
        self.assertEqual(rcon.run("b"), "second")
        ours.close(), theirs.close()

    def test_script_runs_from_any_folder(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/mckit.py"), "themes"], cwd=folder, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("cyberpunk", run.stdout)


if __name__ == "__main__":
    unittest.main()
