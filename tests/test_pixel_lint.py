"""The eye for pixel art: hand-made sprites pass, the usual tells are named."""
import io
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import numpy as np
    from PIL import Image, ImageFilter
except ImportError as error:
    raise unittest.SkipTest(f"needs numpy and Pillow: {error}")

import pixel_lint as lint  # noqa: E402

GEM = ["................", "......5555......", "....55444455....", "...5444433335...", "..544443333325..", "..544433332225..", ".54444333322225.", ".54443333222115.",
       ".53433332221115.", "..533332221115..", "..533322221115..", "...5322211115...", "....53221115....", ".....521115.....", "......5555......", "................"]
RAMP = {"1": (38, 30, 92), "2": (52, 74, 156), "3": (64, 132, 206), "4": (142, 214, 232), "5": (24, 18, 48)}


def gem() -> Image.Image:
    m = Image.new("RGBA", (16, 16))
    for y, row in enumerate(GEM):
        for x, c in enumerate(row):
            if c != ".":
                m.putpixel((x, y), (*RAMP[c], 255))
    return m


def rules(image, name="item/thing.png"):
    return {f["rule"] for f in lint.look(name, image)["findings"] if f["level"] != "note"}


class PixelLintTest(unittest.TestCase):
    def test_a_hand_made_gem_is_fine(self):
        self.assertEqual(rules(gem()), set())

    def test_the_kits_own_drawings_pass(self):
        import pack_art
        for theme in ("spring", "winter", "undead", "tech"):
            self.assertFalse(rules(pack_art.nine_slice(theme)[0].convert("RGBA")) & {"scaled", "soft", "noise", "smooth"}, theme)

    def test_saved_too_large(self):
        self.assertIn("scaled", rules(gem().resize((128, 128), Image.NEAREST)))

    def test_smoothed_rim(self):
        soft = gem().resize((64, 64), Image.BICUBIC)
        self.assertIn("soft", rules(soft))
        self.assertIn("colours", rules(soft))

    def test_noise(self):
        rng = np.random.default_rng(1)
        a = np.full((16, 16, 4), 255, np.uint8)
        a[..., :3] = (120, 80, 60) + rng.integers(-30, 30, (16, 16, 1))
        found = rules(Image.fromarray(a))
        self.assertIn("noise", found)
        self.assertNotIn("noise", rules(Image.fromarray(a), "textures/block/red_sand.png"))

    def test_gradient(self):
        a = np.full((32, 32, 4), 255, np.uint8)
        a[..., 0] = np.arange(32) * 5 + 40
        a[..., 1] = 60
        a[..., 2] = 200
        self.assertIn("smooth", rules(Image.fromarray(a)))

    def test_pillow_shading(self):
        y, x = np.mgrid[:24, :24]
        r = np.hypot(x - 11.5, y - 11.5)
        a = np.zeros((24, 24, 4), np.uint8)
        for i, (limit, c) in enumerate(((11.5, 60), (9.5, 100), (7, 150), (4.5, 200), (2.2, 245))):
            a[r < limit] = (c, c // 2, 40, 255)
        self.assertIn("pillow", rules(Image.fromarray(a)))

    def test_data_for_shaders_is_left_alone(self):
        rng = np.random.default_rng(2)
        self.assertEqual(rules(Image.fromarray(rng.integers(0, 255, (5, 64, 4), np.uint8)), "assets/mck/textures/font/route_inn.png"), set())

    def test_zip_report_and_sheet(self):
        with tempfile.TemporaryDirectory() as folder:
            pack, picture = Path(folder) / "pack.zip", Path(folder) / "worst.png"
            with zipfile.ZipFile(pack, "w") as z:
                for name, image in (("a", gem()), ("b", gem().resize((128, 128), Image.NEAREST))):
                    data = io.BytesIO()
                    image.save(data, "PNG")
                    z.writestr(f"assets/x/textures/item/{name}.png", data.getvalue())
            text = io.StringIO()
            with redirect_stdout(text):
                code = lint.main([str(pack), "--strict", "--sheet", str(picture)])
            self.assertEqual(code, 1)
            self.assertIn("b.png", text.getvalue())
            self.assertNotIn("a.png", text.getvalue())
            self.assertTrue(picture.is_file())


if __name__ == "__main__":
    unittest.main()
