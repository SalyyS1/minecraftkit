"""The pixel letters: complete, one pixel size, and marks that never pull a word apart."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import pixel_font as pf  # noqa: E402


class PixelFontTest(unittest.TestCase):
    def test_every_vietnamese_letter(self):
        for ch in pf.VIETNAMESE + pf.VIETNAMESE.upper():
            w, px = pf.cells(ch)
            self.assertTrue(px, ch)
            self.assertTrue(all(0 <= x < w for x, _ in px), f"{ch} stays inside its width")
            self.assertGreaterEqual(min(y for _, y in px), -pf.ABOVE, ch)
            self.assertLessEqual(max(y for _, y in px), pf.CAP + pf.BELOW + 1, ch)

    def test_marks_do_not_widen_a_letter(self):
        for ch in "ấầẩẫậắằẳẵặếềểễệốồổỗộáàảãạéèẻẽẹóòỏõọúùủũụýỳỷỹỵ":
            for form in (ch, ch.upper()):
                base = __import__("unicodedata").normalize("NFD", form)[0]
                self.assertEqual(pf.cells(form)[0], pf.cells(base)[0], form)

    def test_no_two_letters_look_the_same(self):
        seen = {}
        for ch in pf.VIETNAMESE + "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
            shape = pf.cells(ch)[0], tuple(sorted(pf.cells(ch)[1]))
            self.assertNotIn(shape, seen, f"{ch} and {seen.get(shape)}")
            seen[shape] = ch

    def test_hat_and_tone_are_separate(self):
        for ch in "ấầếềốồ":                                                    # the hat and the tone must not touch, not even at a corner
            px = {(x, y) for x, y in pf.cells(ch)[1] if y < 2}
            groups = 0
            while px:
                groups += 1
                todo = [px.pop()]
                while todo:
                    x, y = todo.pop()
                    for n in [(x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]:
                        if n in px:
                            px.remove(n), todo.append(n)
            self.assertEqual(groups, 2, ch)

    def test_display_cut_is_twice_as_large(self):
        for ch in "AgS8ộ":
            self.assertEqual(pf.display(ch)[0], 2 * pf.cells(ch)[0])

    def test_pack(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("needs Pillow")
        with tempfile.TemporaryDirectory() as folder:
            made = pf.pack(Path(folder), "demo:text", replace=True)
            font = json.loads(made[1].read_text(encoding="utf-8"))["providers"][1]
            picture = Image.open(made[0])
            self.assertEqual(picture.width % 16, 0)
            self.assertEqual(picture.height, font["height"] * len(font["chars"]))
            self.assertTrue(all(len(r) == 16 for r in font["chars"]))
            self.assertLessEqual(font["ascent"], font["height"])
            self.assertTrue(made[2].as_posix().endswith("minecraft/font/default.json"))


if __name__ == "__main__":
    unittest.main()
