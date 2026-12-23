"""The small words of a wish: size, quests, phones, and the honest list of what was not used. 160 wishes in tests/wishes_small_words.txt."""
from __future__ import annotations

import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.dont_write_bytecode = True

import mckit_themes  # noqa: E402
import mckit_wish  # noqa: E402
import server_kinds  # noqa: E402

ROWS = [line.partition(" | ") for line in (ROOT / "tests" / "wishes_small_words.txt").read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]
WISHES = [(wish, dict(re.findall(r"(\w+)=(.*?)(?= \w+=|$)", want))) for wish, _, want in ROWS]
SAID = {"japan": "sakura", "halloween": "autumn", "medieval": "royal", "space": "tech", "mushroom": "fairytale", "food": "food stalls", "ring": "ring", "forest": "forest|jungle"}


class Reading(unittest.TestCase):
    def test_size_phone_quests_and_kind_of_every_wish(self) -> None:
        self.assertEqual(len(WISHES), 160)
        for wish, want in WISHES:
            with self.subTest(wish):
                found = server_kinds.read(wish)
                options = found["options"]
                if want["size"] == "?":
                    self.assertTrue(options.get("map") == "small" or server_kinds.not_counted(wish) or want.get("stop"), "a size that nobody follows has to be named")
                else:
                    self.assertEqual(options.get("map", "-"), want["size"])
                self.assertEqual((bool(options.get("phones")), str(options.get("quests", "-"))), (want["phone"] == "1", want["q"]))
                self.assertNotRegex(" ".join(found["not_understood"]), r"\b(bang|bằng)\b")
                if "kind" in want:
                    self.assertEqual(found["kind"], want["kind"])

    def test_the_look_of_every_wish(self) -> None:
        for wish, want in WISHES:
            heard = "; ".join(mckit_themes.resolve(mckit_wish.look_text(wish))[1]["heard"])
            with self.subTest(wish):
                for label in filter(None, want.get("hear", "").split(",")):
                    self.assertRegex(heard, SAID.get(label, label))
                for label in filter(None, want.get("not", "").split(",")):
                    self.assertNotRegex(heard, label, "\"bằng\" is no ice")

    def test_what_a_size_belongs_to(self) -> None:
        for wish, sizes in (("spawn bến cảng to, có 1 con tàu nhỏ", [("large", "map"), ("small", "thing")]), ("sv cho mấy đứa nhỏ chơi", []), ("map cho bé gái, vườn hoa", []), ("làm map vườn nho", []), ("a small server", [("small", "server")]),
                            ("my little brother wants a castle", []), ("bo thu nhỏ dần", []), ("a map to download", []), ("bac thang be tong", []), ("map đừng to quá", [("small", "map")]), ("không cần bản đồ nhỏ", []), ("mở rộng đảo", []),
                            ("you start on a tiny island", []), ("game nhỏ", []), ("spawn to bằng cái sân bóng", [("as large as", "thing")]), ("lang co nho", [("small", "map")]), ("make a harbour but keep it small", [("small", "map")])):
            with self.subTest(wish):
                self.assertEqual([(s.name, s.about) for s in mckit_wish.sizes(wish)], sizes)

    def test_bang_is_ice_only_beside_a_place(self) -> None:
        for wish, ice in (("đảo băng nhỏ", True), ("lobby dao bang", True), ("nui bang tuyet", True), ("lau dai bang troi toi", True), ("choi bang dt", False), ("lam bang go", False), ("cong bang", False), ("co bang xep hang", False), ("may tinh bang", False),
                          ("sv bang hoi", False), ("bang ten nguoi khac", False)):
            with self.subTest(wish):
                self.assertEqual("winter setting" in mckit_themes.resolve(wish)[1]["heard"], ice)

    def test_a_harbour_is_no_nest_of_pirates(self) -> None:
        for wish, emblem in (("bến cảng", "anchor"), ("lang chai nho", "anchor"), ("a harbour with a ship", "anchor"), ("bến cảng cướp biển", "skull"), ("pirate harbour", "skull"), ("bãi biển có bến tàu", "sun"), ("summer harbour", "sun")):
            with self.subTest(wish):
                self.assertEqual(mckit_themes.resolve(wish)[1]["emblem"], emblem)
        old = {"name": "bến cảng", "base": "pirate", "emblem": "skull"}
        self.assertEqual(mckit_themes.of_project(old)["name"], "pirate", "a project of an earlier version stays what it is")


class New(unittest.TestCase):
    """What `mckit.py new` says about the words."""

    @classmethod
    def setUpClass(cls) -> None:
        try:
            import numpy  # noqa: F401
            import PIL  # noqa: F401
        except ImportError as error:
            raise unittest.SkipTest(f"needs numpy and Pillow: {error}")

    def new(self, wish: str) -> tuple[int, str]:
        import mckit
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = mckit.main(["new", "Test", "--folder", str(Path(folder) / "p"), "--theme", wish, "--no-build"])
        return code, out.getvalue()

    def test_every_word_was_used_is_only_said_when_it_is_true(self) -> None:
        for wish, open_ in (("đảo hải tặc nhỏ, ba nhiệm vụ, hai cửa hàng", "hai cửa hàng"), ("spawn thien duong tren may, nho xinh, co cho cau ca", "cau ca"), ("làm cái đảo bé xíu, con mình thích khủng long", "khủng long"), ("map vườn nho màu tím", "nho"),
                            ("co cai ao nho voi cay cau, spawn lang", "cay cau"), ("lost jungle temple", "lost"), ("bến cảng to có thác nước", "thác nước")):
            with self.subTest(wish):
                code, said = self.new(wish)
                self.assertEqual(code, 0, said)
                self.assertNotIn("every word was used", said)
                self.assertIn(open_, next((line for line in said.splitlines() if "not in it yet" in line), ""))
        for wish in ("ben cang nho, 1 nv", "a small harbour, a single quest", "map đền cổ bé bé thôi, chơi bằng điện thoại"):
            with self.subTest(wish):
                self.assertIn("nothing, every word was used", self.new(wish)[1])

    def test_a_guess_that_was_dropped_stops_nobody_with_an_error(self) -> None:
        code, said = self.new("lobby nho, co ho ca koi va cay anh dao")         # ended in KeyError: 'title'
        self.assertEqual(code, 0, said)
        self.assertRegex(said, "heard .*sakura setting")


if __name__ == "__main__":
    unittest.main()
