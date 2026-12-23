from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

try:
    import numpy  # noqa: F401
    from PIL import Image
except ImportError:
    raise unittest.SkipTest("pack_kit needs Pillow and numpy")

import pack_armour  # noqa: E402
import pack_art as art  # noqa: E402
import pack_check  # noqa: E402
import pack_items  # noqa: E402
import pack_kit  # noqa: E402
import pack_screens  # noqa: E402
import pack_skin  # noqa: E402
import pixel_lint  # noqa: E402
import pack_vfx  # noqa: E402
import pack_weapons  # noqa: E402
from pack_kit import Kit, KitError  # noqa: E402


def loads(kit, path):
    return json.loads(kit.res.get(path) or kit.dat[path])


def advance(glyphs, text):
    """Cursor movement of a string, the way the game adds it up."""
    spaces = {c: n for n, c in glyphs.spaces.items()}
    return sum(spaces[c] if c in spaces else glyphs.width[c] for c in text)


class ArtTests(unittest.TestCase):
    def test_ramp_from_one_colour_keeps_it_and_gets_lighter(self):
        steps = art.make_ramp("#D9662B")
        self.assertEqual(steps[3], (0xD9, 0x66, 0x2B))
        light = [0.3 * r + 0.6 * g + 0.1 * b for r, g, b in steps]
        self.assertEqual(light, sorted(light))

    def test_bad_names_are_explained(self):
        for call in (lambda: art.ramp("pink"), lambda: art.theme("lava"), lambda: art.icon("unicorn"), lambda: art.button(20, 20, state="on"), lambda: pack_weapons.weapon("spoon"),
                     lambda: pack_weapons.weapon("sword", colour="red"), lambda: pack_vfx.frames("boom"), lambda: pack_vfx.frames("slash", count=2), lambda: pack_armour.helmet("bucket"), lambda: pack_armour.wings("jet"), lambda: pack_items.draw("sock")):
            with self.assertRaises(ValueError) as caught:
                call()
            self.assertGreater(len(str(caught.exception)), 15)

    def test_font_knows_vietnamese_and_has_no_double(self):
        self.assertEqual(len(art.CHARSET), len(set(art.CHARSET)))
        text = "Cửa Hàng Đẫm ưỡn NGHIỆP ỹ"
        self.assertTrue(set(text) - {" "} <= set(art.CHARSET))
        for ch in art.CHARSET:
            width, cells = art.letter(ch)
            self.assertTrue(all(0 <= x < pack_kit.LETTER_W and 0 <= y < art.FONT_ROWS for x, y in cells), ch)
            self.assertLessEqual(max(x for x, _ in cells) + 1, width, ch)

    def test_every_widget_draws(self):
        for name in art.THEMES:
            self.assertEqual(art.sheet(name, 1).size, (330, 214))
        image, meta = art.nine_slice("winter")
        self.assertEqual((meta["gui"]["scaling"]["width"], image.width), (32, 32))

    def test_weapons_stay_inside_the_picture(self):
        for kind in pack_weapons.TYPES:
            image = pack_weapons.weapon(kind).image()
            self.assertEqual(image.size, (32, 32))
            self.assertGreater(sum(1 for a in image.getchannel("A").tobytes() if a), 60, kind)

    def test_effects_have_three_alpha_steps_and_end_empty(self):
        for kind in pack_vfx.KINDS:
            frames = pack_vfx.frames(kind, motif="spark")
            self.assertLessEqual({a for f in frames for a in f.getchannel("A").tobytes()}, {0, 110, 190, 255})
            solid = [sum(1 for a in f.getchannel("A").tobytes() if a) for f in frames]
            if kind not in pack_vfx.LOOPS:
                self.assertLess(solid[-1], max(solid) / 2, kind)
        self.assertEqual([f.tobytes() for f in pack_vfx.frames("slash")], [f.tobytes() for f in pack_vfx.frames("slash")])

    def test_helmets_fit_the_model_box(self):
        for kind in pack_armour.HELMETS:
            model, display = pack_armour.helmet(kind)                  # Model.add raises outside -16..32
            self.assertTrue(model.elements)
            self.assertEqual(display["head"]["scale"], [1.6] * 3)


class KitTests(unittest.TestCase):
    def test_example_is_clean_for_pack_check(self):
        with tempfile.TemporaryDirectory() as folder:
            pack_kit.build(copy.deepcopy(pack_kit.EXAMPLE), folder)
            for first, second in (("resources", "data"), ("data", "resources")):
                report = pack_check.check(Path(folder) / f"demo-{first}.zip", Path(folder) / f"demo-{second}.zip")
                self.assertEqual((report["errors"], report["warnings"]), (0, 0), report["findings"])
            commands = (Path(folder) / "commands.txt").read_text(encoding="utf-8")
            self.assertIn("/function demo:give/frostfang", commands)
            self.assertIn("boss_bar/yellow_progress.png", commands)
            strings = json.loads((Path(folder) / "strings.json").read_text(encoding="utf-8"))
            self.assertEqual(strings["menus"]["shop"]["size"], 27)
            self.assertTrue((Path(folder) / "preview.png").is_file())

    def test_same_input_gives_same_zip(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("a", "b"):
                pack_kit.build(copy.deepcopy(pack_kit.EXAMPLE), Path(folder) / name)
            self.assertEqual((Path(folder) / "a/demo-resources.zip").read_bytes(), (Path(folder) / "b/demo-resources.zip").read_bytes())

    def test_shift_and_net_width(self):
        kit = Kit("demo")
        for n in (0, 1, -1, 37, -189, 511, -700):
            self.assertEqual(advance_spaces(kit.gui_font, kit.gui_font.shift(n)), n)
        char = kit.gui_font.add("dot", art.icon("star"), 8)[0]
        self.assertEqual(advance(kit.gui_font, kit.gui_font.at(char, -33)), 0)

    def test_menu_background_sits_on_the_screen(self):
        for rows in range(1, 7):
            kit = Kit("demo")
            kit.menu("m", rows, "Shop")
            provider = kit.gui_font.providers[1]
            self.assertLessEqual(provider["height"], 256)
            self.assertEqual(provider["ascent"], 13 + 14)
            text = kit.strings["menus"]["m"]["background"]
            self.assertEqual(advance(kit.gui_font, text), 0)           # the readable title starts where vanilla puts it
            self.assertEqual(kit.gui_font.spaces[-16], text[0])

    def test_menu_is_readable_without_the_pack(self):
        kit = Kit("demo")
        name = kit.menu("m", 3, {"en_us": "Shop", "vi_vn": "Cửa Hàng"})
        self.assertEqual(name["fallback"], "Shop")
        kit.finish()
        self.assertEqual(loads(kit, "assets/demo/lang/en_us.json")["menu.demo.m"], "%1$s")
        self.assertEqual(loads(kit, "assets/demo/lang/vi_vn.json")["menu.demo.m"], "%2$s")

    def test_double_chest_halves(self):
        kit = Kit("demo")
        kit.item("coin", "coin")
        kit.menu("m", 6, "Bank", items={"0": "coin", "53": ["coin", 5]})
        lines = kit.dat["data/demo/function/menu/m.mcfunction"].decode().splitlines()
        east, west = lines[1], lines[2]
        self.assertIn("type=left", east)
        self.assertIn('"Slot":26', east)
        self.assertTrue(west.startswith("setblock ~-1") and "type=right" in west and '"Slot":0' in west)
        self.assertTrue(east.endswith("strict") and west.endswith("strict"))

    def test_hud_channels_have_zero_width(self):
        kit = Kit("demo")
        kit.hud([{"id": "hp", "gauge": [60, 8], "x": -80, "bottom": 50, "source": "health"}, {"id": "gold", "number": 3, "x": 20, "bottom": 40, "source": "score:gold"}, {"id": "way", "compass": 100, "x": -50, "top": 3, "source": "yaw"}])
        for parts in kit._hud.values():
            for pid, before, char, after in parts:
                gauge = kit._gauges[pid]
                shown = (gauge["chars"][3] + kit.hud_font.shift(-1)) * gauge["places"] if gauge.get("number") else gauge["chars"][3]
                self.assertEqual(advance(kit.hud_font, before + shown + after), 0, pid)
        kit.finish()
        providers = loads(kit, "assets/demo/font/hud.json")["providers"][1:]
        self.assertEqual(providers[0]["ascent"], 50 - 65)
        self.assertEqual(providers[2]["ascent"], 10 - 3)
        self.assertIn("data/demo/function/hud/show.mcfunction", kit.dat)

    def test_corner_parts_bring_the_shader(self):
        kit = Kit("demo")
        kit.hud([{"id": "map", "frame": [48, 48], "corner": "top_right"}, {"id": "gold", "number": 3, "corner": "bottom_right", "offset": [-4, -4], "source": "score:gold"}])
        kit.finish()
        self.assertIn("assets/minecraft/shaders/core/rendertype_text.vsh", kit.res)
        for pid, before, char, after in kit._hud["actionbar"]:
            shown = char or "".join(s[2] + kit.hud_font.shift(-1) for s in kit._gauges[pid]["sets"])
            self.assertEqual(advance(kit.hud_font, before + shown + after), 0, pid)

    def test_animation_packs_equal_frames(self):
        kit = Kit("demo")
        a, b = art.icon("star"), art.icon("coin")
        kit.model("blink", [art.Sprite(16, 16).paste(x, 3, 3) for x in (a, a, a, b)], ticks=2)
        meta = loads(kit, "assets/demo/textures/item/blink.png.mcmeta")["animation"]
        self.assertEqual(meta["frames"], [{"index": 0, "time": 6}, 1])
        with Image.open(io.BytesIO(kit.res["assets/demo/textures/item/blink.png"])) as strip:
            self.assertEqual(strip.size, (16, 32))

    def test_looks(self):
        look = pack_kit.Looks("demo")
        dial = look({"by": "compass", "frames": ["a", "b", "c", "d"]})
        self.assertEqual([e["threshold"] for e in dial["entries"]], [0.5, 1.5, 2.5, 3.5])
        self.assertEqual(dial["entries"][-1]["model"]["model"], "demo:item/a")
        held = look({"by": "use", "idle": "a", "steps": [[0, "b"], [0.5, "c"]]})
        self.assertEqual((held["on_true"]["property"], held["on_true"]["scale"]), ("minecraft:use_duration", 0.05))
        with self.assertRaises(KitError):
            look({"by": "mood"})

    def test_effect_functions(self):
        kit = Kit("demo")
        kit.effect("cut", "slash", count=8, ticks=2, roll=90)
        kit.finish()
        start = kit.dat["data/demo/function/fx/cut/start.mcfunction"].decode()
        self.assertIn("left_rotation:[0.1349f,-0.1349f,0.6941f,0.6941f]", start)          # 22 degrees down after 90 degrees of roll
        self.assertIn("scoreboard players set @s demo.fx_end 16", start)
        self.assertEqual(len(loads(kit, "assets/demo/items/fx/cut.json")["model"]["entries"]), 8)
        self.assertIn("schedule function demo:fx/tick 1t", kit.dat["data/demo/function/fx/tick.mcfunction"].decode())

    def test_bow_plays_its_effect_on_the_target(self):
        kit = Kit("demo")
        kit.effect("pop", "burst")
        kit.weapon("longbow", "bow", effect="pop")
        kit.weapon("club", "hammer", effect="pop")
        kit.finish()
        self.assertIn("nbt={HurtTime:10s}", kit.dat["data/demo/function/hook/shot.mcfunction"].decode())
        self.assertIn('effect:"pop"', kit.dat["data/demo/function/hook/hit.mcfunction"].decode())
        self.assertEqual(kit.items["longbow"]["id"], "minecraft:bow")
        self.assertNotIn("minecraft:consumable", kit.items["longbow"]["components"])

    def test_armour_techniques(self):
        kit = Kit("demo")
        kit.armour("frost", helmet="crown", wings="crystal", glow="snow")
        helmet = kit.items["frost_helmet"]["components"]["minecraft:equippable"]
        self.assertNotIn("asset_id", helmet)                          # otherwise the model is not drawn on the head
        self.assertIn("assets/demo/textures/trims/entity/wings/frost_glow_demo.png", kit.res)      # the game draws trims on wings too
        self.assertIn("wings", loads(kit, "assets/demo/equipment/frost_winged.json")["layers"])
        sources = loads(kit, "assets/minecraft/atlases/armor_trims.json")["sources"]
        self.assertIn({"type": "minecraft:single", "resource": "demo:trims/entity/humanoid/frost_glow_demo"}, sources)

    def test_lean_pose_keeps_the_total_rotation(self):
        def matrix(r):
            x, y, z = (numpy.radians(v) for v in r)
            rx = numpy.array([[1, 0, 0], [0, numpy.cos(x), -numpy.sin(x)], [0, numpy.sin(x), numpy.cos(x)]])
            ry = numpy.array([[numpy.cos(y), 0, numpy.sin(y)], [0, 1, 0], [-numpy.sin(y), 0, numpy.cos(y)]])
            rz = numpy.array([[numpy.cos(z), -numpy.sin(z), 0], [numpy.sin(z), numpy.cos(z), 0], [0, 0, 1]])
            return rx @ ry @ rz
        for pose in ([0, -90, 55], [0, 0, 0], [-80, 260, -40], [0, 180, 0], [18, 205, 0]):
            leaned = pack_kit.lean_pose(pose, 50)
            self.assertTrue(numpy.allclose(matrix(leaned), matrix(pose) @ matrix([50, 0, 0]), atol=1e-3), pose)

    def test_mistakes_are_explained(self):
        cases = [({}, "namespace"), ({"namespace": "Demo"}, "a-z"), ({"namespace": "demo", "swords": {}}, "unknown key"), ({"namespace": "demo", "menus": {"m": {"rows": 7}}}, "1 to 6 rows"),
                 ({"namespace": "demo", "menus": {"m": {"widgets": [{"slots": [8, 0, 2, 1]}]}}}, "leave the 9x3 grid"), ({"namespace": "demo", "weapons": {"w": {"effect": "x"}}}, "make the effect"),
                 ({"namespace": "demo", "hud": {"parts": [{"id": "a", "frame": [20, 20]}]}}, "top"), ({"namespace": "demo", "hud": {"parts": [{"id": "a", "gauge": [40, 8], "top": 3, "source": "luck"}]}}, "unknown source"),
                 ({"namespace": "demo", "buttons": {"b": {"text": "Far too long a label", "width": 1}}}, "has room for"), ({"namespace": "demo", "animated": {"Bad Name": {"image": "coin", "make": "spin"}}}, "a-z 0-9"),
                 ({"namespace": "demo", "weapons": {"w": {"kind": "sword", "wobble": 1}}}, "wobble"), ({"namespace": "demo", "menus": {"m": {"items": {"0": "ghost"}}}}, "make the item first")]
        for description, part in cases:
            with self.assertRaises(ValueError) as caught:
                pack_kit.build(description)
            self.assertIn(part, str(caught.exception))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            text = io.StringIO()
            with contextlib.redirect_stdout(text):
                self.assertEqual(pack_kit.main(["example"]), 0)
            source = Path(folder) / "p.json"
            source.write_text(text.getvalue(), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(pack_kit.main(["build", str(source), folder]), 0)
                self.assertEqual(pack_kit.main(["kinds"]), 0)
            self.assertIn("katana", out.getvalue())
            source.write_text("{", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(pack_kit.main(["build", str(source), folder]), 1)
            self.assertIn("error:", err.getvalue())


class ReadyHudTests(unittest.TestCase):
    """HUD parts whose text another tool has made."""

    PARTS = [{"id": "hp", "states": [{"text": str(i), "font": "x:bars"} for i in range(5)], "channel": "bossbar0", "source": "health"}, {"id": "logo", "component": {"text": "L", "font": "x:logo"}},
             {"id": "gold", "digits": [["_", *"0123456789"], ["-", *"abcdefghij"]], "style": {"font": "x:n", "color": "gold"}, "before": "<", "after": ">", "source": "score:gold"}]

    def test_ready_parts_need_no_resource_pack(self):
        kit = Kit("demo")
        kit.hud(self.PARTS, plain={"bossbar0": {"text": "HP"}}, skin_key="mck.skin")
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(set(kit.write(folder)), {"datapack"})
            self.assertFalse((Path(folder) / "resourcepack").exists())
            report = pack_check.check(Path(folder) / "demo-data.zip")
            self.assertEqual((report["errors"], report["warnings"]), (0, 0), report["findings"])
        self.assertEqual(kit.res, {})
        bar = kit.dat["data/demo/function/hud/bars.mcfunction"].decode()
        self.assertIn('{"translate":"mck.skin","fallback":"%2$s","with":[{"text":"","extra":[{"nbt":"view.hp","storage":"demo:hud","interpret":true}]},{"text":"HP"}]}', bar)
        draw = kit.dat["data/demo/function/hud/draw.mcfunction"].decode()
        self.assertIn('"extra":[{"text":"L","font":"x:logo"},{"text":"","font":"x:n","color":"gold","extra":[{"text":"<"},{"nbt":"view.gold","storage":"demo:hud"},{"text":">"}]}]', draw)
        self.assertIn("Health 40", draw)                               # four steps, ten times finer, divided by the player's own maximum
        load = kit.dat["data/demo/function/hud/load.mcfunction"].decode()
        self.assertIn('glyph.gold_1 set value ["-","a"', load)
        self.assertIn('view.gold set value "_-"', load)

    def test_own_parts_keep_their_font_beside_ready_ones(self):
        kit = Kit("demo")
        kit.hud([{"id": "bar", "gauge": [40, 8], "x": 0, "bottom": 50, "source": "food"}, self.PARTS[1]], plain={"actionbar": {"text": "Food"}})
        kit.finish()
        line = kit.hud_component("actionbar")
        self.assertEqual((line["translate"], loads(kit, "assets/demo/lang/en_us.json")["demo.skin"]), ("demo.skin", "%1$s"))
        inner = line["with"][0]
        self.assertNotIn("font", inner)
        self.assertEqual(inner["extra"][0]["font"], "demo:hud")
        self.assertEqual(inner["extra"][-1], {"text": "L", "font": "x:logo"})

    def test_ready_part_mistakes(self):
        for parts, text in (([{"id": "a", "states": [{"text": "x"}]}], "at least two"), ([{"id": "a", "digits": [["x"]]}], "11 strings"), ([{"id": "a", "component": {"text": ""}, "channel": "title"}], "channel is"),
                            ([{"id": "a", "component": {"text": ""}, "x": 4}], "unknown option x"), ([self.PARTS[1], self.PARTS[1]], "exists twice")):
            with self.assertRaises(KitError) as caught:
                Kit("demo").hud(parts)
            self.assertIn(text, str(caught.exception))
        with self.assertRaises(KitError):
            Kit("demo").hud([self.PARTS[1]], plain={"bossbar0": {"text": "x"}})


class ThemeTests(unittest.TestCase):
    """Any theme from the description alone."""

    def test_dark_ramps_keep_their_colour(self):
        for name, warm in (("#7E2A33", 0), ("#5A1020", 0), ("#1C3A2A", 1), ("#22304F", 2), ("#2B1747", 2)):
            steps = art.make_ramp(name)
            base, top = steps[3], steps[5]
            self.assertEqual(max(range(3), key=lambda i: top[i]), warm, f"{name} ends in another hue: {top}")
            self.assertLess(max(top), 215, f"{name} jumps to a pastel: {top}")
            self.assertGreater(sum(steps[4]), sum(base) + 25)
        self.assertGreater(min(art.make_ramp("#D9662B")[5]), 150)      # bright colours still reach a light step

    def test_every_kind_takes_an_emblem_or_says_why(self):
        for kind in pack_weapons.TYPES:
            plain, marked = pack_weapons.weapon(kind).image(), pack_weapons.weapon(kind, emblem="skull").image()
            self.assertNotEqual(plain.tobytes(), marked.tobytes(), kind)
        for options in ({"kind": "sword", "style": "wave"}, {"kind": "staff", "style": "ringed"}, {"kind": "sword", "motif": "coin"}, {"kind": "axe", "sweep": 2}, {"kind": "dagger", "pull": 2}):
            with self.assertRaises(ValueError):
                pack_weapons.weapon(**options)

    def test_charge_effect_stays_where_it_belongs(self):
        kit = Kit("demo")
        kit.effect("ring", "circle")
        kit.effect("motes", "gather")
        kit.effect("beam", "column")
        for name in ("ring", "motes", "beam"):
            kit.weapon(f"staff_{name}", "staff", effect="beam", charge=name)
        kit.finish()
        lines = kit.dat["data/demo/function/hook/hold.mcfunction"].decode().splitlines()
        moves = {n: next(line for line in lines if f"demo.fx.{n}," in line) for n in ("ring", "motes", "beam")}
        self.assertIn("rotated ~ 0 positioned ^0 ^0.06 ^0 run tp", moves["ring"])
        self.assertIn("rotated ~ 0 positioned", moves["beam"])
        self.assertIn("anchored eyes positioned ^0 ^-0.25 ^1.6 run tp", moves["motes"])

    def test_commands_name_every_shared_file(self):
        with tempfile.TemporaryDirectory() as folder:
            kit = Kit("demo")
            kit.armour("plate", glow="gold")
            kit.hud([{"id": "gold", "number": 3, "corner": "bottom_right", "source": "score:gold"}])
            kit.write(folder)
            text = (Path(folder) / "commands.txt").read_text(encoding="utf-8")
            shared = [p for p in kit.res if p.startswith("assets/minecraft/")]
            self.assertGreater(len(shared), 3)
            for path in shared:
                self.assertIn(path, text)
            self.assertIn("/scoreboard players set <player> gold", text)
        self.assertIn("scoreboard objectives add gold dummy", kit.dat["data/demo/function/hud/load.mcfunction"].decode())
        self.assertIn("scoreboard players add @s gold 0", kit.dat["data/demo/function/hud/show.mcfunction"].decode())

    def test_extend_from_json(self):
        with tempfile.TemporaryDirectory() as folder:
            blade = Image.new("RGBA", (32, 32))
            for i in range(4, 28):
                blade.putpixel((i, 31 - i), (40, 220, 200, 255))
                blade.putpixel((i, 30 - i), (60, 60, 70, 255))
            blade.save(Path(folder) / "blade.png")
            kit = pack_kit.build({
                "namespace": "demo",
                "extend": {"ramps": {"t_dusk": ["#200A20", "#401030", "#702040", "#A04050", "#D07060", "#F0B080"], "t_mint": "#66CCAA"}, "themes": {"t_dusk": {"base": "royal", "frame": "t_dusk"}},
                           "icons": {"t_dot": ["454", "343", "232"]}, "emblems": {"t_x": {"rows": ["5.5", ".5.", "5.5"], "ramps": ["t_mint"]}}, "motifs": {"t_grain": ["5.4", ".5."]},
                           "weapons": {"t_club": {"pose": "heavy", "emblem_at": [22, 0], "parts": [{"rod": {"from": 1, "to": 20}}, {"ball": {"at": [22, 0], "size": 6, "ramp": "blade"}}]}, "t_png": {"png": "blade.png"}},
                           "helmets": {"t_cap": {"base": "shell", "parts": [{"box": [7, 13, 7, 2, 3, 2], "ramp": "gem", "glow": 9}, {"sprite": {"icon": "skull"}, "at": [12.4, 8, 5], "plane": "side", "both": True}]}},
                           "wings": {"t_flag": {"rows": ["0123" * 3] * 12, "emblem_row": 6}}, "drawings": {"t_lamp": {"frames": [["454", "343", "232"], ["545", "434", "323"]], "ticks": 5}}},
                "effects": {"puff": {"kind": "burst", "ramp": "t_dusk", "motif": "t_grain"}},
                "weapons": {"club": {"kind": "t_club", "emblem": "t_x", "effect": "puff"}, "saber": {"kind": "t_png", "glow": ["#28DCC8"]}, "import": {"image": "blade.png", "kind": "katana", "glow": "bright"}},
                "armour": {"scout": {"helmet": "t_cap", "wings": "t_flag", "emblem": "skull", "main": "t_dusk"}},
                "animated": {"lamp": {"draw": "t_lamp"}}, "icons": {"mark": {"image": {"rows": ["454", "343"], "ramps": ["t_mint"]}}},
                "menus": {"m": {"theme": "t_dusk", "widgets": [{"icon": "t_dot", "x": 9, "y": 20}, {"picture": {"map": [60, 40], "marks": [{"icon": "t_dot", "x": 20, "y": 20}]}, "x": 60, "y": 20}], "items": {"0": "club"}}},
                "shader_features": {"hide_hud": {"pieces": ["hearts"]}}}, Path(folder) / "out", folder)
            report = pack_check.check(Path(folder) / "out/demo-resources.zip", Path(folder) / "out/demo-data.zip")
            self.assertEqual((report["errors"], report["warnings"]), (0, 0), report["findings"])
        self.assertEqual(loads(kit, "assets/demo/textures/item/lamp.png.mcmeta")["animation"]["frametime"], 5)
        self.assertIn("assets/demo/models/item/saber_glow_a.json", kit.res)
        with Image.open(io.BytesIO(kit.res["assets/demo/textures/item/saber_glow.png"])) as light:
            self.assertEqual(light.crop((0, 0, 32, 32)).getpixel((10, 21))[3], 255)
            self.assertEqual(light.crop((0, 0, 32, 32)).getpixel((10, 20))[3], 0)      # the grey back stays dark
        self.assertIn("assets/minecraft/textures/gui/sprites/hud/heart/full.png", kit.res)

    def test_extend_mistakes_are_explained(self):
        cases = [({"ramps": {"gold": "#112233"}}, "part of the kit"), ({"ramps": {"t_r": ["#112233"] * 5}}, "six"), ({"shapes": {}}, "unknown key"), ({"icons": {"t_i": ["45", "4"]}}, "same length"), ({"icons": {"t_i": ["4?"]}}, "unknown characters"),
                 ({"icons": {"t_i": "nowhere.png"}}, "not found"), ({"motifs": {"t_m": ["5a"]}}, "0-5"), ({"weapons": {"t_w": {"parts": [{"blade": {"from": 3}}]}}}, "needs from, to, width"), ({"weapons": {"t_w": {"parts": [{"spike": {}}]}}}, "needs one of"),
                 ({"weapons": {"t_w": {"rows": ["5"], "pose": "limp"}}}, "unknown pose"), ({"helmets": {"t_h": {"parts": [{"box": [0, 0, 0, 40, 1, 1]}]}}}, "-16..32"), ({"helmets": {"t_h": {"parts": [{"box": [0, 0, 0, 1, 1, 1], "colour": "x"}]}}}, "colour"),
                 ({"wings": {"t_c": {"rows": ["33333"]}}}, "24 wide"), ({"themes": {"t_t": {"edge": "gold"}}}, "use base")]
        for section, part in cases:
            with self.assertRaises(ValueError) as caught:
                pack_kit.build({"namespace": "demo", "extend": section})
            self.assertIn(part, str(caught.exception))
        for description, part in (({"weapons": {"w": {"kind": "sword", "glow": ["petal"]}}}, "matches nothing"), ({"menus": {"m": {"widgets": [{"icon": "star", "x": 1, "y": 1, "ramp": "gold"}]}}}, "unknown option ramp"),
                                  ({"hud": {"parts": [{"id": "a", "gauge": [40, 8], "top": 3, "colour": "gold"}]}}, "unknown option colour"), ({"armour": {"a": {"wings": "fin", "emblem": "skull"}}}, "no room for an emblem")):
            with self.assertRaises(ValueError) as caught:
                pack_kit.build({"namespace": "demo", **description})
            self.assertIn(part, str(caught.exception))

    def test_registration_from_python(self):
        pack_weapons.register("t_stick", lambda c: art.Sprite(32, 32).rect(4, 4, 4, 24, c["blade"], 3), "pole")
        pack_vfx.register("t_blink", lambda n, count, motif, rng: [pack_vfx.Frame(n).put(pack_vfx.Frame(n).r < 0.5, 4, 1) for _ in range(count)], "camera", 16)
        pack_armour.register_helmet("t_block", lambda m, main, trim, gem: m.box([4, 12, 4], (8, 2, 8), art.material(main)))
        pack_items.register("t_square", lambda ramp="gold", cap="gold", accent="teal": [art.Sprite(16, 16).rect(4, 4, 8, 8, ramp, 3)])
        kit = Kit("demo")
        kit.effect("blink", "t_blink")
        kit.weapon("stick", "t_stick", effect="blink")
        kit.armour("block", helmet="t_block")
        kit.animated("square", draw="t_square")
        kit.finish()
        self.assertIn("assets/demo/textures/item/fx/blink.png", kit.res)
        with self.assertRaises(ValueError):
            pack_weapons.register("sword", lambda c: None)

    def test_cape_is_drawn_as_seen_from_behind(self):
        back = pack_armour.cape_back("cape", "blood", "gold", "teal", "skull")
        for (x, y), cell in back.px.items():
            self.assertEqual(back.px.get((23 - x, y), (None,))[0], cell[0], (x, y))
        texture = pack_armour.wings("cape", "blood", "gold", "teal", "skull")
        self.assertEqual(texture.size, (256, 128))
        flat = pack_armour.humanoid(), pack_armour.leggings()
        seen = pack_armour.worn(*flat, texture, None, "back", (240, 320), 7).convert("RGB")
        ink, bone = art.ramp("ink")[1], art.ramp("bone")[5]
        light = 0.92
        dark = [(x, y) for x in range(240) for y in range(320) if all(abs(p - round(q * light)) < 3 for p, q in zip(seen.getpixel((x, y)), bone))]
        self.assertGreater(len(dark), 300)                             # the skull is one piece in the middle, not two halves
        left, right = min(x for x, _ in dark), max(x for x, _ in dark)
        self.assertLess(right - left, 90)
        self.assertEqual(len(ink), 3)

    def test_desert_pirate_needs_no_python(self):
        with tempfile.TemporaryDirectory() as folder:
            kit = pack_kit.build(pack_kit.example("desert-pirate"), folder)
            for first, second in (("resources", "data"), ("data", "resources")):
                report = pack_check.check(Path(folder) / f"dunes-{first}.zip", Path(folder) / f"dunes-{second}.zip")
                self.assertEqual((report["errors"], report["warnings"]), (0, 0), report["findings"])
        self.assertEqual(set(kit.preview), set(pack_kit.SECTIONS))
        self.assertEqual(len(kit.preview["effects"][0][1]), 6)
        self.assertGreaterEqual(len(kit.preview["armour"][0][1]), 2)   # front and back
        with self.assertRaises(KitError):
            pack_kit.example("lunar")


def advance_spaces(glyphs, text):
    return advance(glyphs, text)


class HudLifeTests(unittest.TestCase):
    """The HUD of the looks that hide the hearts of the game: it has to be there, whole and readable, for everybody and always."""

    @staticmethod
    def kit(hud):
        kit = Kit("demo")
        kit.interface("autumn", hud=hud)
        return kit.finish()

    def test_hud_survives_an_empty_server(self):
        for hud in ("cells", "orbs"):
            kit = self.kit(hud)
            text = lambda name: kit.dat[f"data/demo/function/hud/{name}.mcfunction"].decode()
            loop = text("loop").splitlines()
            self.assertEqual(loop[0], "schedule function demo:hud/loop 20t replace")            # without any condition
            self.assertIn("schedule function demo:hud/loop 1t replace", text("load"))
            self.assertIn("function demo:hud/load", kit.dat["data/demo/function/load.mcfunction"].decode())
            self.assertIn("execute as @a[tag=!demo.hud,tag=!demo.hud_off] at @s run function demo:hud/show", loop)
            self.assertIn("tag @s add demo.hud_off", text("hide"))
            self.assertIn("tag @s remove demo.hud_off", text("show"))

    def test_the_hud_makes_way_for_a_message(self):
        kit = self.kit("cells")
        draw, load = (kit.dat[f"data/demo/function/hud/{n}.mcfunction"].decode() for n in ("draw", "load"))
        self.assertIn("scoreboard players set @s demo.hud_pause 8", kit.dat["data/demo/function/hud/pause.mcfunction"].decode())
        self.assertIn("execute unless score @s demo.hud_pause matches 1.. run title @s actionbar", draw)
        self.assertIn("scoreboard players remove @s demo.hud_pause 1", draw)
        self.assertIn("scoreboard objectives add demo.hud_pause dummy", load)

    def test_a_hud_beside_the_hearts_waits_for_show(self):
        kit = Kit("demo")
        kit.hud([{"id": "mana", "gauge": [60, 8], "x": 0, "bottom": 60, "source": "score:mana"}])
        loop = kit.finish().dat["data/demo/function/hud/loop.mcfunction"].decode()
        self.assertTrue(loop.startswith("schedule function demo:hud/loop 20t replace"))
        self.assertNotIn("hud/show", loop)

    def test_more_than_ten_hearts_and_golden_hearts_can_be_seen(self):
        for hud in ("cells", "orbs"):
            kit = self.kit(hud)
            draw = kit.dat["data/demo/function/hud/draw.mcfunction"].decode()
            self.assertIn("attribute @s minecraft:max_health get 10", draw)
            self.assertIn("data get entity @s AbsorptionAmount", draw)
            life, extra = kit._gauges["look_life"], kit._gauges["look_extra"]
            self.assertGreater(len(extra["chars"]), 10)
            self.assertEqual(kit.strings["hud"]["look_life"]["before"], kit.strings["hud"]["look_extra"]["before"])
        nothing, some = (pack_skin.cells(82, 13, v, "gold", overlay=True, icon="heart") for v in (0, .4))
        self.assertFalse(nothing.px)
        self.assertTrue(some.px)

    def test_level_number_has_a_place_of_its_own(self):
        """The game writes up to three digits in the middle: 11 px to both sides stay free of bars that reach down to it."""
        for hud in ("cells", "orbs"):
            for part in pack_skin.look_parts(hud, "autumn", "timber"):
                w, h = part["cells"] if "cells" in part else (part["orb"] + 12,) * 2
                if part["bottom"] - max(h, 13) < 36:                      # the number stands 27 to 36 px above the edge
                    self.assertTrue(part["x"] + w <= -11 or part["x"] >= 11, part)

    def test_vietnamese_compass(self):
        north = [pack_kit.compass(120, 180, "autumn", letters) for letters in ("NESW", "BĐNT")]
        self.assertNotEqual(north[0].image().tobytes(), north[1].image().tobytes())
        with self.assertRaises(KitError):
            pack_kit.compass(120, 0, "autumn", "NS")


class ColourTests(unittest.TestCase):
    def test_every_ramp_climbs_in_steps_that_can_be_seen(self):
        made = {c: art.make_ramp(c) for c in ("#E8641B", "#FFA02E", "#F2B134", "#FFD968", "#F5F5F5", "#C9C92E", "#2B6CB0", "#8A5A2B")}
        for name, steps in {**art.RAMPS, **made}.items():
            light = [art._oklab(c)[0] for c in steps]
            for a, b in zip(light, light[1:]):
                self.assertGreater(b - a, 0.053, f"{name}: {steps}")

    def test_orange_goes_to_brown_and_red_stays_red(self):
        for colour in ("#E8641B", "#F08A24", "#FFA02E", "#F2B134"):
            for r, g, b in art.make_ramp(colour)[:3]:
                self.assertGreater(g, b, f"{colour} turns to wine red")
                self.assertGreater(g, .25 * r, f"{colour} turns to wine red")
        r, g, b = art.make_ramp("#C8102E")[1]
        self.assertGreater(b, g)

    def test_a_light_colour_is_in_its_ramp(self):
        for colour in ("#FFD968", "#F5F5F5", "#E8641B"):
            self.assertIn(tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5)), art.make_ramp(colour))


class ScreenTextTests(unittest.TestCase):
    BIG = {"shop": {"goods": [{"item": "minecraft:bread", "price": 999999, "rarity": r} for r in ("common", "uncommon", "rare", "epic", "legendary", "mythic")], "purse": 999999},
           "profile": {"level": 999, "stats": [[i, n, .5, 99999] for i, n in (("heart", "Health"), ("sword", "Attack"), ("shield", "Armour"), ("stamina", "Speed"), ("star", "Mana"))]}, "skills": {"points": 999999}, "crate": {"keys": 999999}}

    def test_words_keep_clear_of_frames_neighbours_and_the_slot_highlight(self):
        for more in ({}, self.BIG):
            kit = Kit("demo")
            for name in pack_screens.SCREENS:
                kit.menu(name, screen=name, theme="undead", style="bone", **more.get(name, {}))
            for menu, words in kit.words.items():
                rows = kit.strings["menus"][menu]["rows"]
                for i, (lang, text, x0, y0, x1, y1) in enumerate(words):
                    self.assertTrue(6 <= x0 and x1 <= 170, f"{menu}: {text} {x0}..{x1} runs into the frame")
                    in_cell = (y0 - 17) % 18
                    if 17 <= y0 < 17 + 18 * rows and not (menu == "quests" and x0 == 98):          # a paragraph runs across the cells
                        self.assertTrue(2 <= in_cell <= 9, f"{menu}: {text} lies under the slot highlight ({in_cell})")
                    for lang2, other, a, b, c, d in words[i + 1:]:
                        if lang == lang2 or not lang or not lang2:
                            self.assertFalse(x0 < c + 1 and a < x1 + 1 and y0 < d + 1 and b < y1 + 1, f"{menu}: {text} touches {other}")

    def test_no_slot_or_medallion_lies_on_the_rim_of_a_card_or_under_a_button(self):
        """A card holds a slot completely or keeps away from it, and a button never covers the picture of the row above."""
        for menu, make in pack_screens.SCREENS.items():
            _, widgets, items, _ = make(Kit("demo"), menu, {"_body": "page", "theme": "autumn", "style": "timber"})
            slots = [(7 + 18 * c, 17 + 18 * r, 7 + 18 * (c + w), 17 + 18 * (r + h)) for c, r, w, h in (x["slots"] for x in widgets if "slots" in x)]
            nodes = [(4 + 18 * c, 12 + 18 * r, 28 + 18 * c, 112 + 18 * (r - 4)) for c, r in (x["node"] for x in widgets if "node" in x)]
            cards = [(x, y, x + w, y + h) for x, y, w, h in (x["card"] for x in widgets if "card" in x)]
            pushes = [(x, y, x + w, y + h) for x, y, w, h in (x["push"] for x in widgets if "push" in x)]
            for key, item in items.items():
                if isinstance(item, str) and item.startswith("button/"):
                    pushes.append((8 + 18 * (int(key) % 9), 18 + 18 * (int(key) // 9), 60 + 18 * (int(key) % 9), 34 + 18 * (int(key) // 9)))
            apart = lambda a, b: a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]
            for card in cards:
                for slot in slots:
                    slot = (slot[0] + 1, slot[1] + 1, slot[2] - 1, slot[3] - 1)            # the 16x16 of the item; its own rim may touch
                    inside = card[0] <= slot[0] and card[1] <= slot[1] and slot[2] <= card[2] and slot[3] <= card[3] - 4      # its lower rim is up to 4 px high
                    self.assertTrue(apart(card, slot) or inside, f"{menu}: slot {slot} lies on the rim of card {card}")
            for push in pushes:
                for other in [*slots, *nodes, *cards]:
                    self.assertTrue(apart(push, other), f"{menu}: the button {push} covers {other}")

    def test_prices_are_shortened_only_when_long(self):
        self.assertEqual([pack_screens.short_number(v) for v in (5, 2500, 12500, 12000, 125000, 999999, 1250000, "free")], ["5", "2500", "12.5K", "12K", "125K", "999K", "1.2M", "free"])

    def test_one_language_has_no_words_of_another(self):
        kit = Kit("demo")
        for name in pack_screens.SCREENS:
            kit.menu(name, screen=name, theme="autumn", style="auto", words="vi_vn")
        kit.finish()
        self.assertEqual([p for p in kit.res if "/lang/" in p], ["assets/demo/lang/en_us.json"])
        texts = json.loads(kit.res["assets/demo/lang/en_us.json"])
        self.assertEqual(texts["menu.demo.skills_node1"], "Lưỡi kiếm sắc")
        english = {en for en, _ in pack_screens.WORDS.values()} | set(pack_screens.VIETNAMESE)
        self.assertEqual({k: v for k, v in texts.items() if v in english}, {})


class ToolTests(unittest.TestCase):
    def test_examples_can_be_written_by_a_western_windows_console(self):
        for tool, more in (("pack_kit.py", ("--theme", "interface")), ("pack_kit.py", ()), ("dialog_kit.py", ("teahouse",))):
            run = subprocess.run([sys.executable, "-B", str(Path(pack_kit.__file__).parent / tool), "example", *more], capture_output=True, env={**os.environ, "PYTHONIOENCODING": "cp1252"})
            self.assertEqual(run.returncode, 0, run.stderr[-300:])
            json.loads(run.stdout.decode("utf-8"))

    def test_the_letters_of_the_game_can_follow(self):
        kit = Kit("demo")
        kit.interface("autumn", letters=True)
        font = json.loads(kit.res["assets/minecraft/font/default.json"])
        self.assertIn("demo:font/game_letters.png", [p.get("file") for p in font["providers"]])
        self.assertIn("assets/demo/textures/font/game_letters.png", kit.res)

    def test_one_item_as_a_picture(self):
        pack = {"weapons": {"blade": {"kind": "sword", "effect": "hit"}}, "armour": {"set": {"style": "plate", "helmet": "crown"}}, "animated": {"orb": {"draw": "orb"}}}
        self.assertEqual([pack_kit.item_picture(pack, n).size for n in ("blade", "set_helmet", "set_boots", "orb")], [(32, 32), (24, 24), (16, 16), (16, 16)])
        with self.assertRaisesRegex(KitError, "no item 'hat'; it has blade, set_helmet"):
            pack_kit.item_picture(pack, "hat")

    def test_a_pixel_artist_finds_nothing_bad(self):
        with tempfile.TemporaryDirectory() as folder:
            pack_kit.build(pack_kit.example("interface"), folder)
            results = pixel_lint.examine([Path(folder) / "resourcepack"])[0]
        self.assertEqual([(r["name"], f) for r in results for f in r["findings"] if f["level"] == "bad"], [])


if __name__ == "__main__":
    unittest.main()
