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


class NamesTest(unittest.TestCase):
    def test_letters_of_other_languages_are_replaced_or_named(self):
        for name, wanted in (("Marktplätze Straße", "Strass"), ("Łódź rynek", "L"), ("Forêt cœur", "coeur"), ("Mañana ¿sí?", "s"), ("Lobby – VIP", "Lobby - VIP"), ("Рынок", "Rynok"), ("Lobby ★ 2", "Lobby 2"), ("Chợ nổi", "Chợ nổi")):
            self.assertIn(wanted, hud_map.writable(name), name)
        with self.assertRaisesRegex(hud_map.HudMapError, "place shop.*市 場"):
            hud_map._spec(spec(places=[{"id": "shop", "name": "市場", "at": [0, 6, 0]}]))
        done = hud_map._spec(spec(places=[{"id": "shop", "name": "市場", "label": "Market", "at": [0, 6, 0]}]))
        self.assertEqual((done["places"][0]["name"], done["places"][0]["label"]), ("市場", "Market"))
        self.assertEqual(len(hud_map.replaced(done)), 1)
        self.assertEqual(hud_map.replaced(hud_map._spec(spec())), [])

    def test_the_configuration_of_the_caller_stays_as_it_is(self):
        mine = spec()
        hud_map._spec(mine)
        self.assertNotIn("label", mine["places"][0])


class DataTest(unittest.TestCase):
    """Awkward places, chunks and channels, read from the finished functions."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.places = [{"id": i, "name": n, "at": at} for i, n, at in (("stop", "Bus stop", [3, 6, -12]), ("arrived", 'Quán "Cũ" \\', [-0.5, 6, -12]), ("follow", "F", [40, 6, 5]), ("quest", "Board", [2, 6, 9]))]
        cls.spec = spec(places=cls.places)
        cls.kit = csk.Kit(hud_map.build(cls.spec, cls.root / "r"))
        cls.data = hud_map.data_pack(cls.kit, cls.spec)
        cls.fn = staticmethod(lambda name: cls.data[f"data/hudmap/function/{name}.mcfunction"])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_a_place_never_replaces_a_function_of_the_pack(self):
        self.assertNotIn("way/stop", self.fn("way/stop"))
        for p in self.places:
            self.assertIn("function hudmap:way/new", self.fn(f"way/to/{p['id']}"))
            self.assertIn("summon text_display", self.fn("way/new"))
        self.assertIn("way_quest_place", self.kit.glyphs)
        self.assertIn("way_quest", self.kit.glyphs)

    def test_quotes_in_a_name_stay_inside_the_text(self):
        row = next(r for r in self.fn(f"way/arrived/{self.places[1]['id']}").splitlines() if "subtitle" in r)
        self.assertEqual(json.loads(re.search(r'text"?:\s*("(?:[^"\\]|\\.)*")', row)[1]), 'Quán "Cũ" \\')
        self.assertFalse(row.startswith("$"))

    def test_a_lost_marker_is_made_again_and_the_old_one_goes(self):
        self.assertRegex(self.fn("way/follow"), r"#found hudmap matches 0 run return run function hudmap:way/new")
        self.assertIn("function hudmap:way/check", self.fn("tick"))
        self.assertIn("run kill @s", self.fn("way/check"))
        born = self.fn("way/new/follow").splitlines()
        self.assertEqual(born[0], "scoreboard players operation @s hudmap.mark = #last hudmap.mark")

    def test_the_chunk_of_the_view_is_never_given_back_by_the_locator(self):
        on, off = self.fn("locator/on"), self.fn("locator/off")
        self.assertNotRegex(off, r"forceload remove 0 0\b")
        self.assertRegex(on, r"forceload add -16 -16\b")                              # x -0.5 lies in the chunk below zero
        self.assertEqual(sorted(re.findall(r"forceload add (.+)", on)), sorted(re.findall(r"forceload remove (.+)", off)))
        self.assertRegex(self.fn("remove"), r"forceload remove 0 0\b")

    def test_channel(self):
        self.assertIn("hide_hud", self.kit.m["features"])
        self.assertNotIn("actionbar", self.fn("player"))
        self.assertTrue(self.fn("bar/draw/isle").startswith("$bossbar set hudmap:map_$(id) name "))
        old = hud_map.data_pack(self.kit, {**self.spec, "channel": "actionbar"})
        self.assertIn("title @s actionbar", old["data/hudmap/function/player.mcfunction"])
        self.assertNotIn("data/hudmap/function/bar/show.mcfunction", old)
        self.assertNotIn("hide_hud", hud_map.features({**self.spec, "channel": "actionbar"}))


    def test_bars_of_players_who_left_are_removed(self):
        self.assertIn("run function hudmap:bar/cleanup", self.fn("tick"))
        self.assertIn("if score #bars hudmap > #on hudmap run function hudmap:bar/next", self.fn("bar/cleanup"))   # nothing to do while everybody is here
        self.assertIn("#steps hudmap 20", self.fn("bar/cleanup"))
        self.assertIn("matches 0 run function hudmap:bar/remove with storage hudmap:v bar", self.fn("bar/next"))
        self.assertIn("bars list append value $(id)", self.fn("bar/show"))
        self.assertIn("function hudmap:bar/setup", self.fn("load"))
        self.assertIn("data remove storage hudmap:bars list", self.fn("remove"))
        old = hud_map.data_pack(self.kit, {**self.spec, "channel": "actionbar"})
        self.assertFalse([k for k, v in old.items() if "hudmap:bar" in v])


class SharedFolderTest(unittest.TestCase):
    """The minimap and the wardrobe with the lines of the guide, one after the other into the same folders."""

    def test_both_tools_share_the_folders_in_either_order(self):
        import wardrobe_kit
        kinds = lambda m: {i: (g["char"], g.get("ext"), g["slot"]) for i, g in m["glyphs"].items()}
        for first in ("map", "clothes"):
            with tempfile.TemporaryDirectory() as tmp:
                r, d = Path(tmp) / "r", Path(tmp) / "d"
                steps = {"map": lambda: hud_map.build(spec(), r, d), "clothes": lambda: wardrobe_kit.build({}, r, d)}
                (d / "data/minecraft/tags/function").mkdir(parents=True)
                (d / "data/minecraft/tags/function/tick.json").write_text('{"values": ["mine:tick"]}')
                steps[first]()
                steps[next(k for k in steps if k != first)]()
                both = steps[first]()                                                 # building again changes nothing
                self.assertLessEqual({"minimap", "waypoints", "wardrobe"}, set(both["features"]))
                self.assertEqual(csk.check(r), [])
                self.assertEqual(sorted(json.loads((d / "data/minecraft/tags/function/tick.json").read_text())["values"]), ["hudmap:tick", "mine:tick", "wardrobe:tick"])
                self.assertEqual(sorted(json.loads((d / "data/minecraft/tags/function/load.json").read_text())["values"]), ["hudmap:load", "wardrobe:load"])
                with tempfile.TemporaryDirectory() as other:
                    alone = {**kinds(hud_map.build(spec(), Path(other) / "a")), **kinds(wardrobe_kit.build({}, Path(other) / "b"))}
                self.assertEqual(kinds(both), alone)
                hud_map.build(spec(places=[]), r, d)                                  # a place that is gone leaves nothing behind
                self.assertFalse((d / "data/hudmap/function/way/to/shop.mcfunction").exists())
                self.assertIn("figure_turn_head", csk.Kit(r).glyphs)
                self.assertNotIn("pin_shop", csk.Kit(r).glyphs)

    def test_the_area_name_keeps_its_slot_when_packs_are_joined(self):
        """The finished data pack of the minimap names the slot by number, so a pack with slots of its own must not shift it."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            csk.build({"hud_anchor": {"slots": {"above_hotbar": [0.5, 1, 0, -60], "side": [0, 0.5, 9, 9]}}}, root / "own")
            alone = csk.Kit(hud_map.build(spec(), root / "map"))
            for order in (["own", "map"], ["map", "own"]):
                both = csk.Kit(csk.build(out=root / "both", **csk.merge([root / p for p in order])))
                self.assertEqual(both.hud("North", "map_text", "bar"), alone.hud("North", "map_text", "bar"))
                self.assertEqual(both.hud("x", "above_hotbar"), csk.Kit(root / "own").hud("x", "above_hotbar"))
                self.assertEqual(csk.check(root / "both"), [])

    def test_a_hud_that_hides_the_same_bar_can_be_joined(self):
        """pack_kit hides the yellow bar with an empty picture of its own size; a drawn bar is a real conflict."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hud_map.build(spec(), root / "map")
            bar = root / "hud/assets/minecraft/textures/gui/sprites/boss_bar/yellow_background.png"
            bar.parent.mkdir(parents=True)
            (root / "hud/pack.mcmeta").write_text("{}")
            bar.write_bytes(csk.write_png(182, 5, bytes(182 * 5 * 4)))
            for parts in (["map", "hud"], ["hud", "map"]):
                csk.build(out=root / "both", **csk.merge([root / p for p in parts]))
            bar.write_bytes(csk.write_png(182, 5, b"\xff" * (182 * 5 * 4)))
            with self.assertRaises(csk.KitError):
                csk.build(out=root / "both", **csk.merge([root / "map", root / "hud"]))

    def test_another_build_does_not_remove_a_part_silently(self):
        with tempfile.TemporaryDirectory() as tmp:
            csk.build(["text_effects"], tmp)
            hud_map.build(spec(), tmp)
            self.assertIn("text_effects", csk.Kit(tmp).m["features"])
            with self.assertRaisesRegex(csk.KitError, "--merge"):
                csk.build(["text_effects"], tmp)

    def test_a_changed_map_is_noticed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, m = Path(tmp), island()
            m.save_schem(root / "isle.schem")
            conf = {**json.loads(json.dumps(SPEC))}
            conf["maps"][0]["map"] = "isle.schem"
            (root / "hud.json").write_text(json.dumps(conf))
            hud_map.build_file(root / "hud.json", root / "r", root / "d")
            self.assertEqual(hud_map.stale(root / "r"), [])
            before = (root / "r/assets/mck/textures/font/isle_0_0.png").read_bytes()
            m.paint([6] * 9, [-5] * 3 + [-6] * 3 + [-7] * 3, [5, 6, 7] * 3, "red_concrete")
            m.save_schem(root / "isle.schem")
            self.assertEqual(hud_map.main(["check", str(root / "r")]), 1)
            self.assertEqual(hud_map.refresh(root / "r"), ["isle.schem"])
            self.assertNotEqual((root / "r/assets/mck/textures/font/isle_0_0.png").read_bytes(), before)
            self.assertEqual(hud_map.stale(root / "r"), [])

    def test_a_map_without_a_file_is_explained(self):
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "hud.json"
            conf.write_text('{"maps": [{"id": "spawn"}]}')
            self.assertEqual(hud_map.main(["build", str(conf), tmp + "/r"]), 2)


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

    def test_the_area_name_finds_its_slot_in_any_bar(self):
        """The source `bar` moves a line exactly like the source of the bar it hangs in: action bar and the first four boss bars."""
        source = (csk.DATA / "include/hud_anchor_vertex.glsl").read_text(encoding="utf-8").replace("#version 330\n", "")
        fragment = """#version 330
out vec4 result;
const int MCK_SLOT_COUNT = 1; const vec4 MCK_SLOTS[1] = vec4[](vec4(1.0, 0.0, -51.0, 107.0));
bool mck_gui = true, mck_relocated = false; int mck_index = 0, mck_effect = 0; vec2 mck_screen = vec2(427.0, 240.0); vec3 mck_pos = vec3(0.0); vec4 Color = vec4(0.0);
""" + source + """
vec2 moved(int code, vec2 at) { mck_pos = vec3(at, 0.0); Color = vec4(0.0, 0.0, float(code) / 255.0, 1.0); mck_hud_anchor_vertex(); return mck_pos.xy; }
void main() {
    int n = int(gl_FragCoord.x), code = int[5](1, 4, 6, 7, 8)[n];
    float top = float[5](168.0, 3.0, 22.0, 41.0, 60.0)[n];
    bool same = true;
    for (int y = -1; y <= 10; y++) same = same && moved(code, vec2(200.0, top + float(y))) == moved(9, vec2(200.0, top + float(y)));
    result = vec4(same ? 1.0 : 0.0, moved(9, vec2(213.0, top)).y / 255.0, 0.0, 1.0);
}"""
        raw = self.gl.evaluate(fragment, 5, 1)
        self.assertEqual([(raw[4 * i], raw[4 * i + 1]) for i in range(5)], [(255, 107)] * 5)

    def test_every_shader_compiles(self):
        self.assertEqual(self.gl.compile_pack(self.files), [])


if __name__ == "__main__":
    unittest.main()
