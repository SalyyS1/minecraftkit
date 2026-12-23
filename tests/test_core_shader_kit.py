import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
os.environ.setdefault("GALLIVM_PERF", "nopt")                        # small pictures: the software renderer need not optimise its programs, that takes longer than drawing

import core_shader_kit as kit
from core_shader_kit import EFFECTS, FEATURES, KitError, SLOTS, SOURCES, Kit, build, check, compose, trigger

ART = (12, 10, bytes((200, 120, 60, 255)) * 120)
FULL = {**{f: {} for f in FEATURES}, "hide_hud": {"pieces": ["hearts", "xp_level", "bossbar_white"]},
        "gauges": {"gauges": [{"id": "hp", "kind": "bar", "size": [60, 7]}, {"id": "dash", "kind": "dial", "slot": "bottom_right"}]},
        "images": {"images": [{"id": "logo", "art": ART, "slot": "top"}]}}
VANILLA = "000000 0000AA 00AA00 00AAAA AA0000 AA00AA FFAA00 AAAAAA 555555 5555FF 55FF55 55FFFF FF5555 FF55FF FFFF55 FFFFFF".split()


def pick(names):
    return {n: FULL[n] for n in names}


class SheetTest(unittest.TestCase):
    """The drawings behind the effects, and drawings of your own."""

    def png(self, folder, name="mine.png", size=(64, 64), colour=(204, 204, 204, 255)):
        path = Path(folder) / name
        path.write_bytes(kit.write_png(*size, bytes(colour) * (size[0] * size[1])))
        return str(path)

    def test_default_sheets_are_small_pixel_art(self):
        for name in sorted(set(kit.SHEET_OF.values())):
            w, h, px = kit.read_png(kit.DATA / "sheets" / f"{name}.png")
            colours = {bytes(px[i:i + 4]) for i in range(0, len(px), 4)}
            self.assertLessEqual({c[3] for c in colours}, {0, 255}, name)
            self.assertLessEqual(len(colours), 20, name)
            self.assertEqual(kit.load_sheet(name)[:2], (256, 254))

    def test_sheets_match_the_drawing_script(self):
        try:
            import effect_sheets
        except ImportError as e:
            self.skipTest(str(e))
        with tempfile.TemporaryDirectory() as tmp:
            for name in effect_sheets.SHEETS:
                effect_sheets.save(name, Path(tmp))
                for f in Path(tmp).glob(f"{name}*"):
                    self.assertEqual(f.read_bytes(), (kit.DATA / "sheets" / f.name).read_bytes(), f.name)

    def test_your_own_sheet_from_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.png(tmp)
            mark = {"sheet": "mine.png", "tint": "#336699", "pieces": {p: {"box": [0, 0, 64, 16]} for p in kit.SHEET_PIECES["mark"]}}
            config = Path(tmp) / "pack.json"
            config.write_text(json.dumps({"features": {
                "overlays": {"sheets": {"freeze": {"sheet": "mine.png", "pieces": {"corner": {"box": [0, 0, 64, 64], "slot": "bottom_right"}}},
                                        "wipe": {"sheet": "mine.png", "pieces": {p: {"box": [0, 0, 32, 32]} for p in kit.SHEET_PIECES["petals"]}}}},
                "world_fx": {"sheets": {"circle": mark, "portal": {"sheet": "mine.png", "pieces": {p: {"box": [0, 0, 32, 32]} for p in kit.SHEET_PIECES["portal"]}}}}}}))
            loaded = kit._load_config(config)
            files, manifest = compose(loaded["features"])
            self.assertEqual(check(files), [])
            plain, _ = compose(["overlays", "world_fx"])
            differs = {g for g, v in manifest["glyphs"].items() if files[f"assets/mck/textures/{v['texture']}"] != plain[f"assets/mck/textures/{v['texture']}"]}
            self.assertEqual(differs, {"freeze", "freeze_break", "wipe", "wipe_out", "circle", "portal"})
            self.assertNotIn(tmp, json.dumps(manifest))
            build(loaded["features"], Path(tmp) / "a.zip")
            build(["hud_anchor"], Path(tmp) / "b.zip")
            build(**kit.merge([Path(tmp) / "a.zip", Path(tmp) / "b.zip"]), out=Path(tmp) / "all.zip")
            path = f"assets/mck/textures/{manifest['glyphs']['circle']['texture']}"
            self.assertEqual(kit._pack_files(Path(tmp) / "all.zip")[path], files[path])

    def test_wrong_sheets_are_explained(self):
        with tempfile.TemporaryDirectory() as tmp:
            for spec, words in (({"sheet": self.png(tmp, "wide.png", (300, 20))}, "at most 256"), ({"sheet": self.png(tmp), "pieces": {"rim": {"box": [0, 0, 64, 16]}}}, "missing pieces"),
                                ({"sheet": self.png(tmp), "pieces": {p: {"box": [0, 0, 99, 16]} for p in kit.SHEET_PIECES["mark"]}}, "does not fit"), ({"picture": 1}, "it knows")):
                with self.assertRaisesRegex(KitError, words):
                    compose({"world_fx": {"sheets": {"circle": spec}}})
            with self.assertRaisesRegex(KitError, "not a drawn effect"):
                compose({"world_fx": {"sheets": {"shield": {}}}})

    def test_two_halves(self):
        k = Kit(compose(["overlays"])[1])
        for name in ("freeze", "wipe"):
            (first, start), (later, end) = k.sequence(name)
            self.assertEqual(first, 0)
            self.assertGreater(later, 20)
            self.assertIn("title @s times", start[0])
            self.assertNotEqual(start[-1], end[-1])
        with self.assertRaises(KitError):
            k.sequence("burn")


class DemoTest(unittest.TestCase):
    def test_selftest_shows_every_effect(self):
        folder = Path(__file__).resolve().parents[1] / "showcase" / "shader"
        if not (folder / "effects.py").exists():
            self.skipTest("no showcase in this copy")
        sys.path.insert(0, str(folder))
        try:
            import effects
        except ImportError as e:
            self.skipTest(str(e))
        finally:
            sys.path.remove(str(folder))
        pack = effects.data_pack()
        base = "data/seasons/function/fx/"
        steps, n = "", 1
        while f"{base}selftest/{n}.mcfunction" in pack:
            steps, n = steps + pack[f"{base}selftest/{n}.mcfunction"], n + 1
        self.assertGreater(n, 60)
        for name in [f"text/{e}" for e in list(EFFECTS)[1:]] + [f"overlay/{o}" for o in kit.OVERLAYS if o not in ("freeze_break", "wipe_out")] + [f"world/{w}" for w in kit.WORLD] + [f"mood/{m}" for m in kit.MOODS]:
            self.assertIn(f"run function seasons:fx/{name}\n", steps)
            self.assertIn(f"{base}{name}.mcfunction", pack)
        self.assertNotIn("schedule function seasons:fx/selftest", pack[f"{base}selftest/{n - 1}.mcfunction"])


class PortabilityTest(unittest.TestCase):
    def test_finds_what_mesa_forgives(self):
        vertex = "#version 330\nout vec2 a;\nout ivec2 b;\nout vec3 c;\nvoid main() { a = vec2(0.0); b = ivec2(0); }\n"
        fragment = "#version 330\nin vec3 a;\nin vec2 d;\nout vec4 color;\nvoid main() { }\n"
        found = "\n".join(kit.portability(vertex, fragment, {"x.glsl": """float f(float x, vec3 v) {
    float sample = smoothstep(1.0, 0.0, x) + pow(x, 2.0) + atan(x, x) + sqrt(x);
    if (v == vec3(1.0)) { if (x > 0.0) { x = dFdx(x); } }
    return length(normalize(v));
}"""}))
        for words in ("b needs flat", "output c is never written", "output color is never written", "reads a as vec3", "sends nothing", "smoothstep(1.0, 0.0", "pow()", "atan(y, x)", "sqrt()",
                      "normalize()", "sample is a reserved word", "derivative inside a branch", "compared exactly"):
            self.assertIn(words, found)


def compiled(names, only=None):
    """For a process of its own: what the driver says about these features."""
    from core_shader_gl import compile_pack
    return compile_pack(compose(pick(names))[0], only)


class ComposeTest(unittest.TestCase):
    def test_every_combination_is_complete_and_has_no_duplicate_symbol(self):
        # Text features share generated files, so all of their combinations are tried; the others are independent
        # of the text files and are tried in all combinations among themselves.
        late = [n for n in FEATURES if n in ("minimap", "waypoints", "wardrobe")]          # these only add files: alone, together, and beside everything else
        text = [n for n in FEATURES if n in kit.TEXT_FEATURES and n not in late]
        added = [(*rest, *names) for names in kit.all_combinations(late) for rest in ((), tuple(text))]
        other = [n for n in FEATURES if n not in kit.TEXT_FEATURES]
        for names in [*kit.all_combinations(text), *kit.all_combinations(other), *added, tuple(FEATURES)]:
            files, _ = compose(pick(names))
            self.assertEqual(check(files), [], names)

    def test_checker_sees_what_it_should_see(self):
        files, _ = compose(["text_effects"])
        name = kit.INCLUDE + "text_effects_fragment.glsl"
        twice = {**files, name: files[name] + b"\nfloat mck_hash(ivec2 p) { return 0.0; }\n"}
        self.assertTrue(any("mck_hash is defined twice" in p for p in check(twice)))
        gone = {k: v for k, v in files.items() if not k.endswith("base.glsl")}
        self.assertTrue(any("base.glsl" in p for p in check(gone)))
        odd = {**files, name: files[name].replace(b"mck_soft_hue(", b"mck_soft_huh(")}
        self.assertTrue(any("mck_soft_huh is used but never defined" in p for p in check(odd)))

    def test_output_is_deterministic_and_independent_of_the_order(self):
        a, b = compose(FULL)[0], compose(dict(reversed(list(FULL.items()))))[0]
        self.assertEqual(a, b)
        self.assertEqual(list(a), list(compose(FULL)[0]))

    def test_unknown_requests_are_refused(self):
        for bad in (["wavy"], [], {"hud_anchor": {"slotz": {}}}, {"hide_hud": {"pieces": ["moon"]}}, {"hide_hud": {}},
                    {"gauges": {"gauges": [{"id": "a", "slot": "nowhere"}]}}, {"sky_moods": {"boss_mood": "party"}}):
            with self.assertRaises(KitError, msg=bad):
                compose(bad)
        with self.assertRaises(KitError):
            compose(["text_effects"], mc="1.20.1")
        with self.assertRaisesRegex(KitError, "share their first hex digits"):
            compose(["text_effects"], palette={"brand": "#FFFFF0"})

    def test_no_mojang_text_in_the_shaders(self):
        for path, data in compose(FULL)[0].items():
            if path.endswith((".glsl", ".vsh", ".fsh")):
                self.assertNotIn(b"minecraft_sample_lightmap", data)
                self.assertTrue(data.startswith(b"#version 330"), path)
                self.assertLess(data.count(b"\n"), 400)


class TriggerTest(unittest.TestCase):
    def every(self):
        for tint in kit.PALETTE:
            for effect in EFFECTS:
                for param in range(16):
                    yield (tint, effect, param, None, None), trigger(tint, effect, param)
                for slot in SLOTS:
                    for source in SOURCES:
                        try:
                            yield (tint, effect, 0, slot, source), trigger(tint, effect, 0, slot, source)
                        except KitError:
                            continue

    def test_reserved_colours_never_collide(self):
        seen = {}
        for meaning, color in self.every():
            self.assertNotIn(color, seen, (meaning, seen.get(color)))
            seen[color] = meaning
        reserved = {*(f"#{v}" for v in VANILLA), *kit.PALETTE.values()}
        reserved |= {kit._hex(c // 4 for c in kit._rgb(v)) for v in reserved}          # and their automatic shadows
        self.assertFalse(reserved & set(seen))

    def test_a_trigger_looks_like_its_tint(self):
        for (tint, *_), color in self.every():
            self.assertTrue(all(abs(a - b) <= 15 for a, b in zip(kit._rgb(color), kit._rgb(kit.PALETTE[tint]))))

    def test_shader_table_matches_python(self):
        source = compose(["text_effects", "hud_anchor"])[0][kit.INCLUDE + "palette.glsl"].decode()
        keys = [int(v) for v in re.search(r"MCK_PALETTE_KEY.*?\((.*?)\)", source)[1].split(",")]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(len(keys), len(kit.PALETTE))
        self.assertIn(f"low.b == {kit.EFFECT_DIGIT}", source)
        self.assertNotIn(kit.EFFECT_DIGIT, SOURCES.values())
        self.assertFalse({0, 5, 10, 15} & {kit.EFFECT_DIGIT, *SOURCES.values()})

    def test_clear_errors(self):
        for args in (("pink",), ("white", "wobble"), ("white", "wave", 16), ("white", "none", 0, "attic"), ("white", "none", 0, "top", "chat")):
            with self.assertRaises(KitError):
                trigger(*args)


class TextTest(unittest.TestCase):
    def setUp(self):
        self.kit = Kit(compose(FULL)[1])

    def test_hud_lines_have_zero_width(self):
        for slot in SLOTS:
            for text in ("120 petals", "Tiếng Việt", "i"):
                parts = self.kit.hud(text, slot)["extra"]
                self.assertEqual(sum(kit.text_width(p["text"]) for p in parts), 0)
                self.assertNotIn("font", next(p for p in parts if p["text"] == text))      # readable without the pack
        parts = self.kit.hud("Bold", "right", bold=True)["extra"]
        self.assertEqual(sum(kit.text_width(p["text"], p.get("bold", False)) for p in parts), 0)

    def test_spaces(self):
        for n in (-1023, -37, 0, 5, 700):
            self.assertEqual(kit.text_width(kit.space(n)), n)
        self.assertEqual(kit.text_width("Hello!"), 6 + 6 + 3 + 3 + 6 + 2)

    def test_components(self):
        c = self.kit.gauge("hp", 0.5, 0.75)
        self.assertEqual((c["color"], c["shadow_color"], c["font"]), ("#80BF00", 0, "mck:hud"))
        self.assertEqual(self.kit.overlay("hurt", 1, 64)["color"], "#FF4000")
        typed = self.kit.text("Hello", "type")["extra"]
        self.assertEqual(len({p["color"] for p in typed}), 5)
        with self.assertRaises(KitError):
            Kit(compose(["text_effects"])[1]).overlay("fade")
        summon, play = self.kit.world("circle", radius=4, ticks=30)
        self.assertIn("text_opacity:-128b", summon)               # a signed byte: the clock must not pass zero
        self.assertIn("scale:[8f,8f,8f]", summon)
        self.assertIn("interpolation_duration:30,text_opacity:-1", play)
        for _, command in self.kit.commands():
            self.assertTrue(command.isascii())


class GlyphTest(unittest.TestCase):
    def test_stamp_keeps_the_art_and_writes_all_corners(self):
        w, h, png = kit.stamp(ART, "image", 3, 0, (-5, 9), (300, 20))
        rw, rh, px = kit.read_png(png)
        self.assertEqual((w, h, rw, rh), (12, 12, 12, 12))
        self.assertEqual(bytes(px[w * 4:-w * 4]), ART[2])
        for row in (0, h - 1):
            for start, step in ((0, 1), (w - 1, -1)):
                got = [tuple(px[(row * w + start + i * step) * 4:(row * w + start + i * step) * 4 + 4]) for i in range(4)]
                self.assertEqual(got, [(77, 67, 75, 5), (1, 3, 0, 5), (123, 137, 0, 5), (300 & 255, 20, 1 << 4, 5)])

    def test_limits(self):
        for art, args in (((300, 4, bytes(4800)), {}), (ART, {"offset": (200, 0)}), (ART, {"size": (5000, 5)}), ((4, 4, bytes(64)), {"size": (9, 9)})):
            with self.assertRaises(KitError):
                kit.stamp(art, **args)

    def test_code_points_are_unique(self):
        with self.assertRaisesRegex(KitError, "both use"):
            compose({"images": {"images": [{"id": "a", "art": ART, "char": "\ue9a0"}, {"id": "b", "art": ART, "char": "\ue9a0"}]}})
        glyphs = compose(FULL)[1]["glyphs"]
        self.assertEqual(len({g["char"] for g in glyphs.values()}), len(glyphs))

    def test_item_marks(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "sword.png"
            src = kit.write_png(2, 1, bytes((10, 20, 30, 255, 1, 2, 3, 0)))
            kit.stamp_item(src, "energy", out, animated=True)
            self.assertEqual(kit.read_png(out)[2], bytearray((10, 20, 30, 251, 1, 2, 3, 0) * 2))
            self.assertIn("animation", json.loads(Path(f"{out}.mcmeta").read_text()))
        with self.assertRaises(KitError):
            kit.stamp_item(src, "sparkle")


class BuildTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_rebuild_removes_old_files_and_keeps_yours(self):
        build(FULL, self.dir, standalone=True)
        mine = self.dir / "assets/me/models/a.json"
        mine.parent.mkdir(parents=True)
        mine.write_text("{}")
        build(["text_effects"], self.dir)
        self.assertTrue(mine.exists())
        self.assertFalse((self.dir / kit.CORE / "core/sky.fsh").exists())
        self.assertEqual(check(self.dir), [])
        self.assertEqual(json.loads((self.dir / "pack.mcmeta").read_text())["pack"]["min_format"], [75, 0])

    def test_foreign_core_shader_is_refused(self):
        f = self.dir / kit.CORE / "core/rendertype_text.fsh"
        f.parent.mkdir(parents=True)
        f.write_text("#version 330\n")
        with self.assertRaisesRegex(KitError, "not from this kit"):
            build(["text_effects"], self.dir)

    def test_merge(self):
        a, b, c = self.dir / "a", self.dir / "b", self.dir / "c"
        build({"hud_anchor": {"slots": {"shop": [0.5, 0, 0, 40]}}, "gauges": {"gauges": [{"id": "hp", "slot": "shop"}]}}, a, palette={"brand": "#12CB9F"})
        build({"hud_anchor": {"slots": {"mine": [1, 0, 0, 40]}}, "images": {"images": [{"id": "logo", "art": ART, "slot": "mine"}]}, "text_effects": {}}, b)
        m = build(out=c, **kit.merge([a, b]))
        self.assertEqual(check(c), [])
        self.assertEqual(set(m["glyphs"]), {"hp", "logo"})
        self.assertEqual(set(m["features"]), {"text_effects", "hud_anchor", "images", "gauges"})
        self.assertEqual(m["palette"]["brand"], "#12CB9F")
        px = kit.read_png(c / "assets/mck/textures" / m["glyphs"]["logo"]["texture"])[2]
        self.assertEqual(px[5], list(m["slots"]).index("mine"))
        self.assertTrue(check(a, against=[b]))

    def test_merge_joins_whole_packs_in_any_order(self):
        mcmeta = json.dumps({"pack": {"description": "x", "min_format": [75, 0], "max_format": [75, 0]}})
        plain, fx = self.dir / "dialogs", self.dir / "fx"
        for path, text in {"pack.mcmeta": mcmeta, "assets/a/lang/en_us.json": '{"a.x": "X"}', "assets/minecraft/font/default.json": '{"providers": [{"type": "space", "advances": {"q": 1}}]}'}.items():
            (plain / path).parent.mkdir(parents=True, exist_ok=True)
            (plain / path).write_text(text)
        build(["text_effects"], fx, standalone=True)
        for path, text in {"assets/a/lang/en_us.json": '{"a.y": "Y"}', "assets/minecraft/font/default.json": '{"providers": [{"type": "space", "advances": {"z": 2}}]}'}.items():
            (fx / path).parent.mkdir(parents=True, exist_ok=True)
            (fx / path).write_text(text)
        for order in ([plain, fx], [fx, plain]):
            out = self.dir / f"out_{order[0].name}"
            for _ in range(2):                                           # running the line again changes nothing
                build(out=out, **kit.merge(order, {"overlays": {}}))
            self.assertEqual(check(out), [])
            self.assertEqual(json.loads((out / "assets/a/lang/en_us.json").read_text()), {"a.x": "X", "a.y": "Y"})
            self.assertEqual(len(json.loads((out / "assets/minecraft/font/default.json").read_text())["providers"]), 2)
            again = kit.merge([out])                                     # a joined pack can be a part again
            self.assertIn("assets/a/lang/en_us.json", again["files"])
            self.assertEqual(set(again["features"]), {"text_effects", "overlays", "hud_anchor"} & set(again["features"]) | {"text_effects", "overlays"})
        (fx / "assets/a/lang/en_us.json").write_text('{"a.x": "other"}')
        with self.assertRaisesRegex(KitError, "both define 'a.x'"):
            kit.merge([plain, fx])
        with self.assertRaisesRegex(KitError, "not a resource pack"):
            kit.merge([self.dir])

    def test_modules(self):
        module = {"name": "tint", "sky": "me_sky", "sky_import": "me:sky.glsl",
                  "files": {"assets/me/shaders/include/sky.glsl": "#version 330\nvec3 me_sky(vec3 c, vec3 d) { return c; }\n"}}
        for features in (["text_effects"], ["sky_moods"]):
            files, manifest = compose(features, modules=[module])
            self.assertEqual(check(files), [])
            self.assertEqual(manifest["modules"], ["tint"])
        clash = {"name": "x", "files": {kit.CORE + "core/entity.fsh": "#version 330\nvoid main() {}\n"}}
        with self.assertRaisesRegex(KitError, "different versions"):
            compose(["item_effects"], modules=[clash])

    def test_command_line(self):
        out, err = io.StringIO(), io.StringIO()
        config = self.dir / "kit.json"
        config.write_text(json.dumps(kit.EXAMPLE))
        with redirect_stdout(out):
            self.assertEqual(kit.main(["build", str(self.dir / "example"), "--config", str(config)]), 0)
        self.assertEqual(check(self.dir / "example"), [])
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(kit.main(["list"]), 0)
            self.assertEqual(kit.main(["build", str(self.dir), "--features", "text_effects,overlays"]), 0)
            self.assertEqual(kit.main(["check", str(self.dir)]), 0)
            self.assertEqual(kit.main(["commands", str(self.dir)]), 0)
            self.assertEqual(kit.main(["trigger", "--effect", "wave"]), 0)
            self.assertEqual(kit.main(["build", str(self.dir), "--features", "nope"]), 2)
        self.assertIn("#F1F0FD", out.getvalue())
        self.assertIn("unknown feature 'nope'", err.getvalue())


class PlainTest(unittest.TestCase):
    """What players without the pack get."""

    def setUp(self):
        self.files, manifest = compose(FULL)
        self.kit = Kit(manifest)

    def test_either(self):
        c = self.kit.either([self.kit.glyph("logo"), self.kit.gauge("hp", 1)], "HP 20")
        self.assertEqual((c["translate"], c["fallback"], c["with"][1]), (kit.PLAIN_KEY, "%2$s", {"text": "HP 20"}))
        self.assertEqual(json.loads(self.files["assets/mck/lang/en_us.json"]), {kit.PLAIN_KEY: "%1$s"})

    def test_world_effects_have_a_plain_look_of_the_same_size(self):
        for name in kit.WORLD:
            lines = kit.PLAIN_WORLD.get(name, kit._RING)
            self.assertEqual(len(lines), 4)
            self.assertLessEqual(max(map(kit.text_width, lines)), 42, name)
            nbt = self.kit.world_nbt(name)
            self.assertIn(kit.PLAIN_KEY, nbt)
            self.assertNotIn(kit.PLAIN_KEY, self.kit.world_nbt(name, plain=None))
        self.assertIn("translation:[0f,-1.5f,0f]", self.kit.world_nbt("wall", flat=False, size=(5, 3)))
        self.assertIn("scale:[5f,3f,3f]", self.kit.world_nbt("wall", flat=False, size=(5, 3)))


class OverlayTest(unittest.TestCase):
    def setUp(self):
        self.kit = Kit(compose(FULL)[1])

    def test_tint_and_old_colours(self):
        self.assertEqual(self.kit.overlay("low_health", 1)["color"], "#FF0000")                  # 0 = its own colour, as before
        self.assertEqual(self.kit.overlay("vignette", 1, tint="#FF0000")["color"], "#FFF800")
        self.assertEqual(self.kit.overlay("void", 0, tint="#000000")["color"], "#000001")        # black is a tint too
        self.assertEqual(self.kit.overlay("wipe_hex", color="#123456", plain=True)["with"][1], {"text": ""})
        with self.assertRaisesRegex(KitError, "has no tint"):
            self.kit.overlay("hurt", tint="#FF0000")

    def test_characters_stay_where_they_were(self):
        for name, char in (("fade", 0xE920), ("void", 0xE92A), ("circle", 0xE940), ("aura", 0xE948), ("sky_blood_moon", 0xE950)):
            self.assertEqual(ord(self.kit.glyphs[name]["char"]), char)

    def test_module_overlay(self):
        module = {"name": "dust", "overlays": {"dust": {"import": "me:dust.glsl", "function": "me_dust"}},
                  "files": {"assets/me/shaders/include/dust.glsl": "#version 330\nvec4 me_dust(vec2 pixel, vec2 screen, vec4 color) { return color; }\n"}}
        files, manifest = compose(["overlays"], modules=[module])
        self.assertEqual(check(files), [])
        self.assertIn("me_dust(pixel, size, mck_raw)", files[kit.INCLUDE + "module_overlays.glsl"].decode())
        self.assertEqual(Kit(manifest).overlay("dust", color="#010203")["text"][0], chr(0xE938))
        with self.assertRaisesRegex(KitError, "feature overlays"):
            compose(["text_effects"], modules=[module])


class LiveHudTest(unittest.TestCase):
    def setUp(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("Pillow is not installed")
        self.kit = Kit(compose(kit.EXAMPLE["features"], palette=kit.EXAMPLE["palette"])[1])

    def test_example(self):
        files = kit.live_hud(self.kit, kit.EXAMPLE_HUD)
        self.assertFalse([f for f in files if f.startswith("assets/")])
        draw = files["data/station/function/hud/draw.mcfunction"].decode()
        self.assertIn('"translate":"mck.skin"', draw.replace(" ", ""))
        self.assertIn("station.health run data get entity @s Health", draw)
        self.assertIn("scoreboard objectives add station.o2 dummy", files["data/station/function/hud/load.mcfunction"].decode())

    def test_lines_stay_centred(self):
        import unittest.mock as mock
        import pack_kit
        with mock.patch.object(pack_kit.Kit, "hud", autospec=True) as hud:
            kit.live_hud(self.kit, kit.EXAMPLE_HUD)
        advance = {g["char"]: g["advance"] for g in self.kit.glyphs.values()}
        width = lambda c: kit.text_width(c["text"], glyphs=advance) + sum(map(width, c.get("extra", [])))
        for part in hud.call_args.args[1]:
            for state in part.get("states", [part["component"]] if "component" in part else []):
                self.assertEqual(width(state), 0, part["id"])
            if "digits" in part:
                self.assertEqual(kit.text_width(part["before"] + part["after"]) + 6 * len(part["digits"]), 0)
                self.assertEqual({kit.text_width(c) for place in part["digits"] for c in place}, {6})

    def test_clear_errors(self):
        for part in ({"id": "x"}, {"id": "x", "gauge": "nope", "source": "health"}, {"id": "x", "number": 3}, {"id": "x", "number": 9, "source": "health"},
                     {"id": "x", "alert": "a", "source": "health"}, {"id": "x", "text": "a", "colour": "red"}):
            with self.assertRaises(KitError, msg=part):
                kit.live_hud(self.kit, {"namespace": "a", "parts": [part]})


class DimensionTest(unittest.TestCase):
    def test_template(self):
        for mood in kit.MOODS:
            files = kit.dimension("orbit:nebula", mood)
            kind = json.loads(files["data/orbit/dimension_type/nebula.json"])
            self.assertEqual(kind["attributes"]["minecraft:visual/fog_end_distance"], 1152 + 16 * kit.MOODS[mood])
            self.assertIn("minecraft:visual/fog_color", kind["attributes"])
            self.assertEqual(json.loads(files["data/orbit/dimension/nebula.json"])["generator"]["settings"]["biome"], "orbit:nebula")
            self.assertIn("data/orbit/worldgen/biome/nebula.json", files)
        with self.assertRaises(KitError):
            kit.dimension("Nebula")


class CompileTest(unittest.TestCase):
    """Runs only where EGL and an OpenGL 3.3 driver exist (Mesa's software renderer is enough)."""

    def setUp(self):
        import core_shader_gl
        self.gl = core_shader_gl
        try:
            core_shader_gl.context()
        except core_shader_gl.GLUnavailable as e:
            self.skipTest(str(e))

    def test_every_feature_alone_and_all_together_compile(self):
        # Without Mesa's cache of earlier runs this is a minute of work, most of it for the four text programs with everything in them. Four processes share it.
        programs = sorted({p[len(kit.CORE):-4] for p in compose(pick(tuple(FEATURES)))[0] if p.startswith(kit.CORE + "core/")}, key=lambda n: "text" not in n)
        jobs = [*((list(FEATURES), [n]) for n in programs), *(([n], None) for n in sorted(FEATURES, key=lambda n: n not in ("wardrobe", "overlays", "world_fx")))]
        run = "import json, sys; sys.path.insert(0, sys.argv[1]); import test_core_shader_kit as t; print(json.dumps([t.compiled(*job) for job in json.loads(sys.argv[2])]))"
        shares = [jobs[i::4] for i in range(4)]
        workers = [subprocess.Popen([sys.executable, "-B", "-c", run, str(Path(__file__).parent), json.dumps(share)], stdout=subprocess.PIPE, text=True) for share in shares]
        for worker, share in zip(workers, shares):
            said = worker.communicate()[0]
            self.assertEqual(worker.returncode, 0, "a compiling process ended early")
            for job, problems in zip(share, json.loads(said), strict=True):
                self.assertEqual(problems, [], job)

    def test_triggers_survive_rounding(self):
        # A driver may hand over 170/255 a little too high or too low. Half a step is the most that can happen.
        import core_shader_gl
        manifest_colors = [kit._rgb(trigger(t, "wave", 1)) for t in kit.PALETTE] + [kit._rgb(trigger(t, "none", 0, "top", "title")) for t in kit.PALETTE]
        others = [tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) for c in VANILLA]
        colors = manifest_colors + others
        files, _ = compose({"text_effects": {}, "hud_anchor": {}, "glow_colors": {}})
        stub = {**files, kit.CORE + "core/probe.fsh": f"""#version 330
#moj_import <minecraft:globals.glsl>
#moj_import <mck:base.glsl>
#moj_import <mck:palette.glsl>
#moj_import <mck:glow_colors.glsl>
const ivec3 COLORS[{len(colors)}] = ivec3[]({", ".join("ivec3(%d, %d, %d)" % c for c in colors)});
const float NUDGE[5] = float[](0.0, 0.45, -0.45, 0.2, -0.2);
out vec4 result;
void main() {{
    ivec2 at = ivec2(gl_FragCoord.xy);
    vec3 color = (vec3(COLORS[at.x]) + NUDGE[at.y]) / 255.0;
    result = vec4(float(mck_find_trigger(color) + 1) / 255.0, mck_glow_color(color) == color ? 0.0 : 1.0, 0.0, 1.0);
}}
""".encode()}
        raw = core_shader_gl.evaluate(kit.flatten(stub, kit.CORE + "core/probe.fsh"), len(colors), 5)
        rows = [raw[i * len(colors) * 4:(i + 1) * len(colors) * 4] for i in range(5)]
        for row in rows[1:]:
            self.assertEqual(row, rows[0])
        found = list(rows[0][0::4])
        self.assertEqual(found[:len(kit.PALETTE)], list(range(1, len(kit.PALETTE) + 1)))
        self.assertEqual(found[len(manifest_colors):], [0] * 16)
        self.assertEqual([VANILLA[i] for i, v in enumerate(rows[0][1::4][len(manifest_colors):]) if v], ["000000", "0000AA", "555555"])

    def test_drawings_survive_rounding(self):
        import core_shader_gl
        files, _ = compose(["overlays", "world_fx"])
        with tempfile.TemporaryDirectory() as tmp:
            for gid, color in (("freeze", (0xC0, 0, 0)), ("low_health", (0xE0, 0, 0x1F)), ("circle", (232, 97, 58)), ("portal", (242, 155, 178))):
                pictures = []
                for nudge in (0.0, 0.3, -0.3):
                    out = Path(tmp) / "x.png"
                    core_shader_gl.render_glyph(files, gid, out, color, 200, size=(640, 360), nudge=nudge)
                    pictures.append(kit.read_png(out)[2])
                for other in pictures[1:]:
                    far = sum(abs(a - b) > 3 for a, b in zip(pictures[0], other))
                    self.assertLess(far, len(other) * 0.01, gid)

    def test_errors_are_reported(self):
        files, _ = compose(["glow_colors"])
        path = kit.CORE + "core/rendertype_outline.fsh"
        self.assertTrue(self.gl.compile_pack({**files, path: files[path].replace(b"vec4(mck", b"vec9(mck")}))

    def test_overlay_covers_the_screen(self):
        files, _ = compose(["overlays"])
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "x.png"
            self.gl.render_glyph(files, "fade", out, (10, 200, 30), size=(320, 180))
            w, h, px = kit.read_png(out)
            self.assertEqual((w, h), (320, 180))
            self.assertEqual(set(zip(px[0::4], px[1::4], px[2::4])), {(10, 200, 30)})


if __name__ == "__main__":
    unittest.main()
