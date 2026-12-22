import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

try:
    import numpy as np
    import hud_map
    import map_builder as mb
except ImportError as e:
    raise unittest.SkipTest(str(e))
import core_shader_kit as csk


def island():
    """40 x 40 blocks of grass in the void with a wall that has one gap, a pond and a lamp."""
    m = mb.Map(48, 20, 48)
    xs, zs = np.meshgrid(np.arange(-18, 19), np.arange(-18, 19))
    m.paint(np.full(xs.shape, 5), zs, xs, "grass_block")
    m.paint([5] * 4, [10, 10, 11, 11], [10, 11, 10, 11], "water")
    for y in (6, 7, 8):
        m.paint([y] * 33, [0] * 33, list(range(-18, 15)), "stone")
    m.paint([6], [12], [0], "lantern")
    return m


SPEC = {"maps": [{"id": "isle", "map": None, "title": "Đảo Mùa Xuân", "spawn": [0, 6, 15]}],
        "places": [{"id": "shop", "name": "Chợ nổi", "icon": "shop", "color": "gold", "at": [0, 6, -12]}],
        "areas": [{"name": "North", "box": [-18, -18, 18, -1]}]}


def spec(**more):
    out = json.loads(json.dumps(SPEC))
    out["maps"][0]["map"] = island()
    return {**out, **more}


class PictureTest(unittest.TestCase):
    def test_picture_shows_land_water_lamp_and_void(self):
        art = hud_map.picture(island())
        self.assertEqual(art.shape, (48, 48, 4))
        at = lambda x, z: art[z + 24, x + 24]
        self.assertGreater(int(at(-10, 10)[1]), int(at(-10, 10)[2]))                  # grass
        self.assertGreater(int(at(10, 10)[2]), int(at(10, 10)[0]))                    # water
        self.assertEqual(at(0, 12)[3], 250)                                           # lamp stays bright
        self.assertEqual(tuple(at(-23, -23)[:3]), hud_map.VOID)

    def test_route_walks_around_the_wall(self):
        way = hud_map.route(island(), (0, 6, 15), (0, 6, -12))
        crossing = min(way, key=lambda p: abs(p[2]))
        self.assertGreater(crossing[0], 13)
        self.assertTrue(all(p[1] == 6.0 for p in way))
        steps = [np.hypot(b[0] - a[0], b[2] - a[2]) for a, b in zip(way, way[1:])]
        self.assertLess(max(steps), 1.3)

    def test_no_way_is_said(self):
        m = island()
        for y in (6, 7, 8):
            m.paint([y] * 37, [0] * 37, list(range(-18, 19)), "stone")
        with self.assertRaises(hud_map.HudMapError):
            hud_map.route(m, (0, 6, 15), (0, 6, -12))

    def test_every_drawing_is_square(self):
        for name, rows in hud_map.ICONS.items():
            self.assertEqual({len(r) for r in rows} | {len(rows)}, {11}, name)


class NumberTest(unittest.TestCase):
    def test_shift_goes_there_and_back(self):
        value = hud_map.line_value(-90, 12, 1234567, 2, True)
        there, back = hud_map.shift(value)
        self.assertEqual(sum(csk.SHIFT[c] for c in there), value)
        self.assertEqual(sum(csk.SHIFT[c] for c in there + back), 0)
        self.assertEqual(value & 1023, 768)
        self.assertEqual(value >> 17 & 7, 1234567 % 8)
        self.assertEqual((value >> 20 & 3, value >> 22), (1, 1))

    def test_targets(self):
        self.assertEqual(hud_map.target_color(-1, 5), "#FFF005")
        self.assertEqual((hud_map.target_opacity(64) & 255) * 2 - 32 - 64, 64)

    def test_wrong_specs_are_explained(self):
        for bad in ({"maps": []}, {"colour": 1}, {"places": [{"id": "A B", "at": [0, 0, 0]}]}, {"places": [{"id": "a", "at": [0, 0, 0], "icon": "nope"}]}, {"minimap": {"frame": "oval"}}):
            with self.assertRaises(csk.KitError):
                hud_map.glyphs(spec(**bad))


class PackTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.manifest = hud_map.build(spec(), cls.root / "r", cls.root / "d")
        cls.kit = csk.Kit(cls.manifest)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_pack_is_complete(self):
        self.assertEqual(csk.check(self.root / "r"), [])
        self.assertTrue((self.root / "r/assets/mck/waypoint_style/shop.json").is_file())

    def test_functions_exist_and_are_plain(self):
        root = self.root / "d/data/hudmap/function"
        names = {f.relative_to(root).with_suffix("").as_posix() for f in root.rglob("*.mcfunction")}
        text = "\n".join(f.read_text() for f in root.rglob("*.mcfunction"))
        for name in re.findall(r"function hudmap:([a-z0-9_/]+)", text):
            self.assertIn(name, names)
        for f in root.rglob("*.mcfunction"):
            for row in f.read_text().splitlines():
                self.assertEqual("$(" in row, row.startswith("$"), f"{f.name}: {row[:80]}")
                self.assertFalse(row.startswith("/"))

    def test_the_line_has_no_width(self):
        def width(node):
            if "with" in node:
                node = node["with"][0]
            own = {g["char"]: g["advance"] for g in self.kit.glyphs.values()}
            return csk.text_width(node.get("text", ""), glyphs={**own, **csk.SHIFT}) + sum(width(n) for n in node.get("extra", []))
        for world in (False, True):
            self.assertEqual(width(self.kit.minimap(33, "isle", world=world, track="shop", pins=[("mob", 3, -5)], area="North")), 0)

    def test_everything_has_a_plain_look(self):
        self.assertEqual(hud_map.carrier_text(self.kit, "shop")["fallback"], "%2$s")

    def test_merge_keeps_the_map(self):
        out = csk.build(out=self.root / "m", **csk.merge([self.root / "r"], {"text_effects": {}}))
        self.assertEqual(csk.check(self.root / "m"), [])
        self.assertEqual({k: (g["char"], g.get("ext")) for k, g in self.manifest["glyphs"].items()}, {k: (g["char"], g.get("ext")) for k, g in out["glyphs"].items()})


class DrawnTest(unittest.TestCase):
    """The real shaders on the local OpenGL driver."""

    @classmethod
    def setUpClass(cls):
        import core_shader_gl as gl
        try:
            gl.context()
        except gl.GLUnavailable as e:
            raise unittest.SkipTest(str(e))
        cls.gl = gl
        cls.tmp = tempfile.TemporaryDirectory()
        cls.kit = csk.Kit(hud_map.build(spec(), cls.tmp.name))
        cls.files = csk._pack_files(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def draw(self, items, size=(640, 360), scale=2, **more):
        raw = self.gl.render_line(self.files, items, size=size, gui_scale=scale, background=(0, 0, 0), **more)
        return np.frombuffer(raw, np.uint8).reshape(size[1], size[0], 4)[..., :3].astype(int)

    def test_map_follows_the_camera_and_turns(self):
        items = [("isle_0_0", (255, 255, 255), 255)]
        north = self.draw(items, shift=hud_map.line_value(180, 0, 0, 1, True), camera=(10.5, 8, 10.5))
        middle = (20 + 82, 640 - 12 - 8 - 82)                                         # slot top_right 4 + 6 pixels from the edge, scale 2
        pond = north[middle[0], middle[1]]
        self.assertGreater(pond[2], pond[0])
        south = self.draw(items, shift=hud_map.line_value(0, 0, 0, 1, True), camera=(10.5, 8, 18.5))
        north2 = self.draw(items, shift=hud_map.line_value(180, 0, 0, 1, True), camera=(10.5, 8, 18.5))
        row, col = middle
        self.assertGreater(north2[row - 14, col][2], north2[row - 14, col][0])        # 7 blocks north, up on the map
        self.assertGreater(south[row + 14, col][2], south[row + 14, col][0])          # the same pond behind the player

    def test_marker_is_ahead_or_at_the_edge(self):
        items = [("way_shop", (255, 255, 255), 255)]
        seen = lambda yaw: np.argwhere(self.draw(items, camera=(0.5, 8, 15.5, yaw, 0), scale=1).sum(-1) > 60)
        ahead, behind = seen(180), seen(0)
        self.assertLess(abs(ahead[:, 1].mean() - 320), 12)
        self.assertGreater(behind[:, 0].mean(), 250)                                  # waits at the lower edge
        self.assertGreater(seen(120)[:, 1].mean(), 500)                               # on the side to turn to
        self.assertEqual(len(np.argwhere(self.draw(items, camera=(0.5, 8, -11.5, 180, 0), scale=1).sum(-1) > 60)), 0)   # near: gone

    def test_every_shader_compiles(self):
        self.assertEqual(self.gl.compile_pack(self.files), [])


if __name__ == "__main__":
    unittest.main()
