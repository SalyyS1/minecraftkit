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
            self.assertLessEqual(len(names), 16, key)                    # 4 bits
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
        self.assertEqual(s.shape, (240, 256, 4))
        self.assertEqual(tuple(s[0, 0]), (77, 67, 75, 255))
        for i, name in enumerate(ward.CUTS["hair"]):
            x, y = 32 * (i % 8), 32 + 16 * (i // 8)
            self.assertEqual(s[y:y + 16, x:x + 32, 3].any(), name != "bald", name)
        self.assertLessEqual(set(np.unique(s[16:, :, 0])), {0, 1, 2, 3, 4, 5})

    def test_clothes_stay_inside_the_boxes_of_the_game(self):
        """The upper edge cannot stand off further than the game inflates the box; what is below must fit into the bytes of the sheet."""
        limit = {"hat": 0.45, "hair": 0.45, "body": 0.55, "sleeve": 0.55, "waist": 0.12, "leg": 0.12, "shoes": 0.35}
        for kind, table in ward.FLARE.items():
            for name, (top, low) in table.items():
                self.assertLessEqual(top, limit[kind], f"{kind} {name}")
                self.assertTrue(-0.2 <= low <= 8, f"{kind} {name}")
                self.assertTrue(any(name in c for c in ward.CUTS.values()), name)
        self.assertLessEqual(set(ward.LONG), set(ward.CUTS["bottom"]))

    def test_every_cut_differs(self):
        icons = ward.icon_table()
        for key, names in ward.CUTS.items():
            seen = {icons[f"{key}_{n}"].tobytes() for n in names}
            self.assertEqual(len(seen), len(names), key)


class ThemeTest(unittest.TestCase):
    def data(self, **spec):
        with tempfile.TemporaryDirectory() as tmp:
            kit = csk.Kit(ward.build(spec, tmp))
            return {k.split("/function/")[1].removesuffix(".mcfunction"): v for k, v in ward.data_pack(kit, spec).items() if "/function/" in k and k.endswith(".mcfunction")}

    def test_every_theme_is_complete_and_wears_what_it_offers(self):
        for name, theme in ward.THEMES.items():
            done = ward._spec(ward.example(name))
            self.assertEqual(len(done["looks"]), 3, name)
            for choice in done["looks"].values():
                self.assertEqual(ward.look(**choice), choice)
            for key, cut in next(iter(done["looks"].values())).items():
                if key in ward.CUTS:
                    self.assertIn(cut, done["cuts"][key], f"{name}: the first look must be in the menu")

    def test_a_theme_decides_the_list_the_first_look_and_the_random_one(self):
        f = self.data(theme="cultivation", looks={"monk": {"top_color": "orange", "hair": "bald"}, "fairy": {}})
        self.assertIn("function wardrobe:look/monk", f["open"])
        self.assertNotIn("Overalls", f["show/top"])
        self.assertIn("Robe", f["show/top"])
        robe, tops = ward.CUTS["top"].index("robe"), [ward.CUTS["top"].index(n) for n in ward._spec({"theme": "cultivation"})["cuts"]["top"]]
        self.assertIn(f"matches 11 run scoreboard players set @s wardrobe.6 {robe}", f["do"])
        picked = {int(v) for v in re.findall(r"set @s wardrobe\.6 (\d+)", f["look/random"])}
        self.assertEqual(picked, set(tops) - {0})
        self.assertNotIn("show/top_2", f)
        self.assertEqual({len(re.findall(r'"width":20', v)) for k, v in f.items() if k.startswith("show/")}, {56})

    def test_more_than_eight_cuts_get_a_second_page(self):
        f = self.data()
        self.assertIn("trigger wardrobe.do set 71", f["show/top_2"])
        self.assertIn("press again for more", f["show/top"])
        for i, name in enumerate(ward.CUTS["top"]):
            self.assertIn(f"matches {i + (11 if i < 8 else 63)} run scoreboard players set @s wardrobe.6 {i}\n", f["do"] + "\n", name)
        self.assertNotIn("matches 5 run", f["tab"])
        self.assertIn("run function wardrobe:page/top_2", f["draw"])

    def test_wrong_wishes_are_explained(self):
        for bad in ({"theme": "xianxia"}, {"cuts": {"top": ["toga"]}}, {"cuts": {"tops": []}}, {"looks": ["nobody"]}, {"looks": {"a": {"top": "toga"}}}, {"looks": {"random": {}}}, {"frame": "gold leaf"}, {"frame": {"board": "nope"}}):
            with self.assertRaises(ward.WardrobeError, msg=str(bad)):
                ward._spec(bad)

    def test_long_skirt_hangs_over_the_shoes(self):
        choice = ward.look(**ward.PRESETS["fairy"])
        n = ward.code("feet", choice)
        self.assertEqual((n >> 4 & 15, n & 15, n >> 20), (ward.CUTS["bottom"].index("longskirt"), list(ward.CLOTH).index("rose"), list(ward.CLOTH).index("snow")))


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
                self.assertRegex(slot, r"^(g[0-4]|n[0-4]|[hclf][0-2]|m\d+)$")

    def fn(self, name):
        return (self.root / f"d/data/wardrobe/function/{name}.mcfunction").read_text()

    def test_armour_with_its_own_look_is_covered_and_gets_it_back(self):
        put, back = self.fn("over/put"), self.fn("over/back")
        self.assertIn("wardrobe_over.equippable set from storage wardrobe:o e", put)
        self.assertIn("wardrobe_over.dyed_color set from storage wardrobe:o i.", put)
        self.assertLess(put.index("wardrobe_over.equippable set from storage wardrobe:o e"), put.index("function wardrobe:over/set"))
        self.assertIn("e set from storage wardrobe:o i.components.\"minecraft:custom_data\".wardrobe_over.equippable", back)
        self.assertIn("data remove storage wardrobe:o i.components.\"minecraft:custom_data\".wardrobe_over", back)
        for p in ward.PARTS:                                         # neither a dye nor an own look keeps a piece from being covered
            rows = [r for r in self.fn("dress").splitlines() if f"over/put {{p:\"{p}\"}}" in r]
            self.assertEqual(len(rows), 1)
            self.assertNotIn("dyed_color", rows[0])

    def test_a_covered_piece_is_changed_by_single_commands(self):
        for name in ("over/put", "over/back"):                       # a failure in between must leave the piece as it was
            self.assertNotIn("item modify", self.fn(name))
            self.assertNotIn("item replace", self.fn(name))
        self.assertEqual(self.fn("over/set").count("\n"), 1)

    def test_every_way_out_of_the_slot_is_watched(self):
        self.assertRegex(self.fn("tick"), r"as @a\[scores=\{wardrobe\.over=1\}\] run function wardrobe:over/watch")
        for why in ("died", "drop"):
            self.assertIn(f"wardrobe.{why}=1..", self.fn("tick"))
            self.assertIn(f"scoreboard players set @s wardrobe.{why} 0", self.fn("over/dropped"))
            self.assertIn(f"scoreboard objectives remove wardrobe.{why}", self.fn("remove"))
        for slot in [f"container.{i}" for i in range(36)] + ["weapon.offhand", "player.cursor"] + [f"player.crafting.{i}" for i in range(4)]:
            self.assertIn(f"{{slot:\"{slot}\"}}", self.fn("over/loose"))
        self.assertIn("as @e[type=item] if items entity @s contents", self.fn("over/find"))
        self.assertIn("function wardrobe:over/find", self.fn("remove"))
        for p in ward.PARTS:
            self.assertIn(f"{{slot:\"armor.{p}\"}}", self.fn("over/worn"))

    def test_the_menu_names_what_is_not_covered(self):
        for p in ward.PARTS:
            self.assertIn(ward.WORDS[p] + ": " + ward.WORDS["keeps"], self.fn("note"))
        self.assertIn("function wardrobe:note", self.fn("draw"))
        for page in ("skin", "top", "top_2"):
            self.assertIn("$(n4)", self.fn(f"show/{page}"))
            self.assertIn("$(n0)$(n1)$(n2)$(n3)", self.fn(f"show/{page}"))

    def test_plain_looks(self):
        looks = ward._plain_looks()
        self.assertEqual(len(looks), 7 * 4 + 1)
        self.assertEqual(looks["minecraft:golden_boots"], {"slot": "feet", "asset_id": "minecraft:gold", "equip_sound": "minecraft:item.armor.equip_gold"})
        self.assertEqual(looks["minecraft:turtle_helmet"]["asset_id"], "minecraft:turtle_scute")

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

        drawn = {}

        def draw(choice):
            if (key := tuple(choice.items())) not in drawn:
                drawn[key] = paint(choice)
            return drawn[key]

        def paint(choice):
            items = [("figure_front_bare", (255, 255, 255), 255)] + [(f"figure_front_{p}", csk._rgb(ward.code(p, choice)), 255) for p in ("legs", "feet", "chest", "head")]
            return np.frombuffer(gl.render_line(files, items, size=(960, 480), gui_scale=2, background=(0, 0, 0)), np.uint8).reshape(480, 960, 4)[:, :, :3]
        base = draw(ward.look())
        self.assertGreater((base.sum(-1) > 0).sum(), 8000)
        for key, names in ward.TABLES.items():
            hidden = {"hat": "none"} if key.startswith("hair") else {"shoes": "none", "bottom": "stripes"} if key == "bottom_accent" else {}
            other = names[(names.index(ward.look()[key]) + 3) % len(names)]
            self.assertTrue((draw(ward.look(**hidden)) != draw(ward.look(**{**hidden, key: other}))).any(), key)

        def width(choice, y0, y1):                                      # widest row in window pixels
            seen = draw(choice)[y0:y1].sum(-1) > 0
            return max(int(np.ptp(np.nonzero(row)[0])) for row in seen if row.any())
        plain, robe = ward.look(top="shirt", hat="none", hair="crop", bottom="jeans", shoes="none"), ward.look(top="robe", hat="none", hair="crop", bottom="longskirt", shoes="none")
        self.assertGreater(width(robe, 100, 480), width(plain, 100, 480))
        self.assertGreater(width(robe, 370, 420), width(plain, 370, 420) + 4)     # the skirt is wider at the ground

    def test_worn_clothes_widen_like_the_figure(self):
        """The armour shader on the boxes of the game: sleeves, skirts and brims stand off, plain clothes stay as narrow as before."""
        import core_shader_gl as gl
        try:
            gl.context()
        except gl.GLUnavailable as e:
            self.skipTest(str(e))
        files = csk._pack_files(self.root / "r")

        def rows(**choice):                                             # width of the clothes in each row, from a corner
            codes = [ward.code(p, ward.look(**{"skin": "own", "hair": "bald", "hat": "none", "top": "none", "bottom": "none", "shoes": "none", **choice})) for p in ward.PARTS]
            raw = gl.render_armour(files, codes, yaw=40, pitch=0, size=(330, 480), background=(0, 0, 0))
            seen = np.frombuffer(raw, np.uint8).reshape(480, 330, 4)[..., :3].sum(-1) > 0
            return [int(np.ptp(np.nonzero(r)[0])) + 1 if r.any() else 0 for r in seen]
        pixel = 480 / 38
        skirt, trousers = rows(bottom="longskirt"), rows(bottom="stripes")
        low = max(i for i, w in enumerate(skirt) if w) - 8
        self.assertAlmostEqual(trousers[low - 40] / pixel, 9.5, delta=0.8)         # seen from a corner
        self.assertGreater(skirt[low], trousers[low - 40] + 2 * pixel)
        self.assertGreater(skirt[low], skirt[low - 80] + pixel)
        hat = [w for w in rows(hat="bamboo") if w]
        self.assertGreater(max(hat), max(w for w in rows(hat="beanie")) + pixel)
        self.assertLess(len(hat), 9 * pixel)                              # nothing hangs down below the brim
        self.assertGreater(max(rows(top="robe")), max(rows(top="shirt")) + pixel)


if __name__ == "__main__":
    unittest.main()
