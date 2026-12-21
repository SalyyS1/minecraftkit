from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from bbmodel_writer import CLEAR, Model, wave  # noqa: E402
from model_craft_check import measure  # noqa: E402

RED, BLUE = (200, 40, 30, 255), (40, 60, 200, 255)


def build() -> dict:
    model = Model("probe")
    model.bone("body", (0, 0, 0))
    model.bone("arm", (4, 6, 0), "body", (0, 0, 15))
    model.cube("body", "box", (-4, 0, -4), (4, 8, 4), lambda face, p, u, v, w, h: RED if p[0] > 0 else BLUE)
    model.cube("arm", "flame", (3, 5, 0), (9, 9, 0), lambda face, p, u, v, w, h: RED if v else CLEAR, glow=True)
    model.clip("idle", 2, "loop", {"arm": {"rotation": wave(2, (10, 20, 30)), "position": [(0, (1, 2, 3))]}})
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "probe.bbmodel"
        model.save(str(path))
        return json.loads(path.read_text(encoding="utf-8"))


class WriterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = build()

    def test_legacy_format_signs(self) -> None:
        self.assertLess(float(self.data["meta"]["format_version"]), 5)
        (animator,) = self.data["animations"][0]["animators"].values()
        peak = next(k for k in animator["keyframes"] if k["channel"] == "rotation" and k["time"] == 0.5)["data_points"][0]
        self.assertEqual([peak[a] for a in "xyz"], [-10, -20, 30])
        shift = next(k for k in animator["keyframes"] if k["channel"] == "position")["data_points"][0]
        self.assertEqual([shift[a] for a in "xyz"], [-1, 2, 3])

    def test_glow_layer_and_plane_faces(self) -> None:
        self.assertEqual([t["render_mode"] for t in self.data["textures"]], ["default", "emissive"])
        flame = next(e for e in self.data["elements"] if e["name"] == "flame")
        self.assertEqual({n for n, f in flame["faces"].items() if f["texture"] is not None}, {"north", "south"})
        self.assertEqual(flame["faces"]["north"]["texture"], 1)

    def test_loop_closes_and_density_is_even(self) -> None:
        metrics = measure(self.data)
        self.assertEqual(metrics["clips"][0]["open_tracks"], 0)
        self.assertEqual(metrics["density_match"], 1.0)
        self.assertEqual(metrics["texel_density"], 2.0)


@unittest.skipUnless((ROOT / "site").is_dir(), "the website is not part of release archives")
class SiteTests(unittest.TestCase):
    def test_local_links_exist(self) -> None:
        for page in (ROOT / "site").glob("*.html"):
            text = page.read_text(encoding="utf-8")
            for link in re.findall(r'(?:href|src|data-model)="([^"#:]+)"', text):
                if not link.startswith("/"):
                    self.assertTrue((ROOT / "site" / link).is_file(), f"{page.name}: {link}")

    def test_both_languages_are_present(self) -> None:
        for name in ("index.html", "docs.html", "showcase.html"):
            text = (ROOT / "site" / name).read_text(encoding="utf-8")
            self.assertEqual(text.count('<span lang="vi">'), text.count('<span lang="en">'), name)


if __name__ == "__main__":
    unittest.main()
