import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

try:
    import numpy as np
    import PIL                                                       # noqa: F401  the menu pictures need it
    import wardrobe_kit as ward
except ImportError as e:
    raise unittest.SkipTest(str(e))
import core_shader_kit as csk


class NumberTest(unittest.TestCase):
    def test_every_choice_has_its_own_bits(self):
        base = ward.look()
        for part, keys in ward.CODE.items():
            for i, key in enumerate(keys):
                if key is None:
                    continue
                other = next(n for n in ward.TABLES[key] if n != base[key])
                changed = ward.code(part, base) ^ ward.code(part, {**base, key: other})
                self.assertEqual(changed & ~(15 << 20 - 4 * i), 0, key)
                self.assertNotEqual(changed, 0, key)

    def test_tables_fit(self):
        for key, names in ward.TABLES.items():
            self.assertEqual(len(names), len(set(names)))
            self.assertIn(len(names), (8, 16), key)
        for table in (ward.SKINS, ward.CLOTH, ward.HAIR):
            self.assertEqual({len(v.split()) for v in table.values()}, {5})

    def test_wrong_choices_are_explained(self):
        for bad in ({"hair": "mohawk"}, {"shirt": "tee"}, {"eyes": 8}):
            with self.assertRaises(ward.WardrobeError):
                ward.look(**bad)
        with self.assertRaises(ward.WardrobeError):
            ward.features({"colour": 1})

    def test_ramps_get_lighter(self):
        for table in (ward.SKINS, ward.CLOTH, ward.HAIR):
            for name, ramp in table.items():
                light = [sum(csk._rgb(c)) for c in ramp.split()]
                self.assertEqual(light, sorted(light), name)


class SheetTest(unittest.TestCase):
    def test_sheet(self):
        s = ward.sheet_codes()
        self.assertEqual(s.shape, (176, 256, 4))
        self.assertEqual(tuple(s[0, 0]), (77, 67, 75, 255))
        for i, name in enumerate(ward.CUTS["hair"]):
            self.assertEqual(s[32:48, 32 * i:32 * i + 32, 3].any(), name != "bald", name)
        self.assertLessEqual(set(np.unique(s[16:, :, 0])), {0, 1, 2, 3, 4, 5})

    def test_every_cut_differs(self):
        icons = ward.icon_table()
        for key, names in ward.CUTS.items():
            seen = {icons[f"{key}_{n}"].tobytes() for n in names}
            self.assertEqual(len(seen), len(names), key)


class PackTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.manifest = ward.build({}, cls.root / "r", cls.root / "d")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_pack_is_complete_and_merges(self):
        self.assertEqual(csk.check(self.root / "r"), [])
        csk.build(out=self.root / "m", **csk.merge([self.root / "r"], {"item_effects": {}}))
        self.assertEqual(csk.check(self.root / "m"), [])
        for part in ward.PARTS:
            self.assertTrue((self.root / f"m/assets/mck/equipment/wardrobe_{part}.json").is_file())

    def test_functions(self):
        root = self.root / "d/data/wardrobe/function"
        names = {f.relative_to(root).with_suffix("").as_posix() for f in root.rglob("*.mcfunction")}
        for f in root.rglob("*.mcfunction"):
            text = f.read_text()
            for name in re.findall(r"function wardrobe:([a-z0-9_/]+)", text):
                self.assertIn(name, names, f.name)
            for row in text.splitlines():
                self.assertEqual("$(" in row, row.startswith("$"), f"{f.name}: {row[:80]}")
            for slot in re.findall(r"\$\((\w+)\)", text) if f.parent.name == "show" else ():
                self.assertRegex(slot, r"^(g[0-4]|[hclf][0-2]|m\d+)$")

    def test_button_labels_fit(self):
        icon, edge, tail = 19, -1, -2                                # a longer label would scroll
        mark = -20 + 21 - 1
        self.assertEqual((icon + edge + tail, mark), (16, 0))
        text = (self.root / "d/data/wardrobe/function/show/top.mcfunction").read_text()
        self.assertEqual(text.count('"width":20'), 56)

    def test_figures_differ_with_the_choice(self):
        import core_shader_gl as gl
        try:
            gl.context()
        except gl.GLUnavailable as e:
            self.skipTest(str(e))
        files = csk._pack_files(self.root / "r")
        self.assertEqual(gl.compile_pack(files), [])

        def draw(choice):
            items = [("figure_front_bare", (255, 255, 255), 255)] + [(f"figure_front_{p}", csk._rgb(ward.code(p, choice)), 255) for p in ("legs", "feet", "chest", "head")]
            return np.frombuffer(gl.render_line(files, items, size=(960, 480), gui_scale=2, background=(0, 0, 0)), np.uint8).reshape(480, 960, 4)[:, :, :3]
        base = draw(ward.look())
        self.assertGreater((base.sum(-1) > 0).sum(), 8000)
        for key, names in ward.TABLES.items():
            if key in ("hat_color", "bottom_accent"):
                continue
            hidden = {"hat": "none"} if key.startswith("hair") else {}
            other = names[(names.index(ward.look()[key]) + 3) % len(names)]
            self.assertTrue((draw(ward.look(**hidden)) != draw(ward.look(**hidden, **{key: other}))).any(), key)


if __name__ == "__main__":
    unittest.main()
