"""dialog_kit, dialog_render and the skin checks of dialog_validator. No network, no display, no game files."""
import copy
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

try:
    from PIL import Image
except ImportError:                                                             # the rest of the kit works without Pillow
    raise unittest.SkipTest("Pillow is not installed")

import dialog_kit as kit  # noqa: E402
import dialog_render as render  # noqa: E402
import dialog_validator as validator  # noqa: E402
import dialog_styles as styles  # noqa: E402
import portrait_kit as portraits  # noqa: E402


def page(**fields):
    return {"title": "Test", "size": [260, 200], "elements": [], "buttons": [{"label": "Close", "click": {"close": True}, "width": 100}], **fields}


def build(languages=("en",), **pages):
    return kit.build({"namespace": "t", "languages": list(languages), "quiet_chat": False, "pages": pages})


def errors(result):
    with tempfile.TemporaryDirectory() as folder:
        result.write(Path(folder))
        found = validator.validate_path(Path(folder) / "datapack", pack=Path(folder) / "resourcepack")
    return [(f["level"], f["code"], f["message"]) for f in found if f["level"] != "note"]


def widget(result, name, kind, index=0, gui=(427, 240)):
    fonts = render.Fonts(result.assets)
    return [w for w in render.arrange(result.dialogs[name], fonts, gui).widgets if w.kind == kind][index], fonts


class Geometry(unittest.TestCase):
    def test_example_is_clean(self):
        result = kit.build(kit.EXAMPLE)
        self.assertEqual(errors(result), [])
        self.assertEqual(result.notes, [])

    def test_window_and_text_stay_together_on_every_gui_size(self):
        result = build(a=page(elements=[{"type": "card", "x": 20, "y": 70, "w": 60, "h": 30, "click": {"close": True}}]))
        for gui in ((320, 240), (427, 240), (480, 270), (640, 360), (641, 361), (853, 480), (400, 300)):
            fonts = render.Fonts(result.assets)
            screen = render.arrange(result.dialogs["en/a"], fonts, gui)
            title = next(w for w in screen.widgets if w.kind == "title")
            text = next(w for w in screen.widgets if w.kind == "text")
            line, x, y = render.text_lines(title, fonts)[0]
            glyph = next(g for g in line.glyphs if g.glyph and g.glyph.image)
            window = x + g_left(glyph) , y + glyph.glyph.top
            line, x, y = render.text_lines(text, fonts)[0]
            card = next(g for g in line.glyphs if g.glyph and g.glyph.image)
            self.assertEqual((x + card.x - window[0], y + card.glyph.top - window[1]), (20 + kit.BLEED - 0, 70 + kit.BLEED), gui)

    def test_body_height_is_not_inflated_by_zero_width_lines(self):
        result = build(a=page(elements=[{"type": "text", "x": 20, "y": 80, "text": "Hello"}]))
        fonts = render.Fonts(result.assets)
        body = result.dialogs["en/a"]["body"][0]
        lines = render.lay_out(body["contents"], fonts, body["width"] - 8)
        self.assertEqual(render.message_lines(body["contents"], fonts, body["width"] - 8), len(lines))
        self.assertEqual(max(line.width for line in lines), body["width"] - 8)
        self.assertTrue(all(line.width == 0 for line in lines[:-1]))

    def test_live_value_stays_centred(self):
        result = build(a=page(elements=[{"type": "live", "x": 90, "y": 90, "score": "coins"}]))
        path = json.loads(result.paper["en/a.json"])["live"]["0"]["skin"]
        for value in ("7", "1234567"):
            dialog = copy.deepcopy(result.dialogs["en/a"])
            node = dialog
            for step in path.replace("]", "").replace("[", ".").split("."):
                node = node[int(step)] if step.isdigit() else node[step]
            node["text"] = value
            fonts = render.Fonts(result.assets)
            text = next(w for w in render.arrange(dialog, fonts).widgets if w.kind == "text")
            line, x, _ = next(entry for entry in render.text_lines(text, fonts) if any(g.char == value[0] for g in entry[0].glyphs))
            digits = [g for g in line.glyphs if g.char.isdigit()]
            middle = x + (digits[0].x + digits[-1].x + digits[-1].glyph.advance) / 2
            self.assertAlmostEqual(middle, 427 // 2 - 130 + 90, delta=1)

    def test_too_much_content_is_refused(self):
        many = [{"label": str(i), "click": {"close": True}} for i in range(16)]
        with self.assertRaisesRegex(kit.SpecError, "px of content"):
            build(a=page(buttons=many))

    def test_clickable_art_outside_the_scrolling_part_is_refused(self):
        with self.assertRaisesRegex(kit.SpecError, "scrolling part"):
            build(a=page(elements=[{"type": "card", "x": 20, "y": 20, "w": 60, "h": 30, "click": {"close": True}}]))

    def test_glyphs_respect_the_limits_of_the_game(self):
        result = build(a=page(size=[300, 226], elements=[{"type": "icon", "icon": "coin", "x": 5, "y": 5}, {"type": "text", "x": 20, "y": 8, "text": "up"}]))
        for name, body in result.assets.items():
            if "/font/" in name and name.endswith(".json"):
                for provider in json.loads(body)["providers"]:
                    if provider["type"] == "bitmap":
                        self.assertLessEqual(provider["ascent"], provider["height"], name)
                        if provider["file"].startswith("t:"):
                            image = Image.open(io.BytesIO(result.assets[f"assets/t/textures/{provider['file'][2:]}"]))
                            self.assertLessEqual(max(image.width // len(provider["chars"][0]), image.height // len(provider["chars"])), 256)

    def test_spaces(self):
        for n in (-300, -1, 0, 5, 511):
            self.assertEqual(sum(kit.Glyphs.advances()[c] for c in kit.Glyphs.space(n)), n)


def g_left(placed):
    return placed.x


class Text(unittest.TestCase):
    def test_vietnamese_has_a_glyph_in_both_fonts(self):
        words = "Ẫ ễ ỗ ặ ợ ữ Đường về đảo Ẩm Ỹ"
        for font in ("body", "pixel"):
            result = build(a=page(elements=[{"type": "text", "x": 20, "y": 80, "text": words, "font": font}]))
            self.assertEqual(errors(result), [])
        rows = kit.ACCENTED.split("|")
        self.assertEqual((len(rows), {len(r) for r in rows}), (75, {16}))

    def test_languages_and_missing_language(self):
        result = build(("en", "vi"), a=page(title={"en": "Shop", "vi": "Tiệm"}))
        self.assertIn("Tiệm", render.plain_text(result.dialogs["vi/a"]["title"]))
        with self.assertRaisesRegex(kit.SpecError, "no 'vi'"):
            build(("en", "vi"), a=page(title={"en": "Shop"}))

    def test_every_language_falls_back_to_vanilla_letters(self):
        words = {"de": "Schließen", "ru": "Закрыть меню", "pl": "Zażółć gęślą", "ja": "メニューを閉じる"}
        result = build(tuple(words), a=page(title=words, elements=[{"type": "text", "x": 20, "y": 80, "text": words, "font": "pixel"}, {"type": "text", "x": 20, "y": 101, "text": words}],
                                            buttons=[{"label": words, "click": {"close": True}, "width": 120}]))
        self.assertEqual(errors(result), [])
        self.assertEqual(result.notes, [])
        self.assertEqual({len(r) for r in kit.NONLATIN.split("|")}, {16})

    def test_overflow_is_noted(self):
        result = build(a=page(elements=[{"type": "text", "x": 200, "y": 80, "text": "much too long for this place"}], buttons=[{"label": "A very long label", "width": 40, "click": {"close": True}}]))
        self.assertTrue(any("leaves the window" in n for n in result.notes))
        self.assertTrue(any("the button has" in n for n in result.notes))

    def test_ordinary_colours_do_not_trigger_shader_effects(self):
        for name in kit.art.RAMPS:
            for level in range(6):
                self.assertNotIn(kit.calm(kit.colour(f"{name}:{level}"))[-1], "12345678D")

    def test_plain_version_needs_no_pack(self):
        result = build(a=page(elements=[{"type": "card", "x": 20, "y": 70, "w": 90, "h": 30, "click": {"close": True}, "elements": [{"type": "text", "x": 5, "y": 5, "text": "Buy it"}]}]))
        bare = render.Fonts()
        text = render.plain_text(result.dialogs["en/a"]["body"][0]["contents"], bare)
        self.assertEqual(text, "» Buy it")
        runs = list(render.flatten(result.dialogs["en/a"]["body"][0]["contents"], bare))
        self.assertTrue(all("font" not in style for _, style in runs))
        self.assertTrue(any("click_event" in style for _, style in runs))


class Functions(unittest.TestCase):
    def test_routes_and_pages(self):
        result = build(a=page(buttons=[{"label": "Run", "click": {"run": "t:shop/buy {ware:1}"}}, {"label": "Next", "click": {"open": "b"}}]),
                       b=page(elements=[{"type": "live", "x": 100, "y": 90, "score": "coins"}]))
        self.assertIn("data/t/dialog/en/a.json", result.data)
        self.assertNotIn("data/t/dialog/en/b.json", result.data)                 # live pages wait in storage
        code = result.codes["t:shop/buy {ware:1}"]
        self.assertIn(f"matches {code} run return run function t:shop/buy {{ware:1}}", result.data["data/t/function/ui/do.mcfunction"])
        self.assertEqual(result.codes["t:ui/close"], 1)

    def test_state_and_bar(self):
        states = [{"elements": [{"type": "card", "w": 30, "h": 20}], "plain": f"state {i}", "click": {"close": True}} for i in range(3)]
        result = build(a=page(elements=[{"type": "state", "x": 20 + 40 * n, "y": 80, "score": f"#s{n} tmp", "states": states} for n in range(5)]
                                       + [{"type": "bar", "x": 20, "y": 110, "w": 100, "h": 8, "score": "hp", "max": 40, "steps": 10}]))
        self.assertEqual(errors(result), [])
        body = result.data["data/t/function/ui/en/a.mcfunction"]
        self.assertIn("scoreboard players get #s3 tmp", body)
        self.assertIn("matches 3.. run scoreboard players set #i t.ui_tmp 2", body)
        load = result.data["data/t/function/ui/load.mcfunction"]
        line = next(x for x in load.splitlines() if 'states."en/a.5"' in x)
        self.assertEqual(len(json.loads(line.split("set value ")[1])), 11)

    def test_typed_text_never_changes_width(self):
        spec = page(elements=[{"type": "typed", "x": 20, "y": 80, "w": 200, "text": "One two three four five six seven eight nine ten eleven"}], exit={"label": "Bye", "click": {"close": True}})
        result = build(a=spec)
        self.assertEqual(errors(result), [])
        self.assertIn("data/t/function/ui/en/type/a.mcfunction", result.data)
        fonts, widths = render.Fonts(result.assets), []
        for cut in (0, 3):
            dialog = copy.deepcopy(result.dialogs["en/a"])
            runs = dialog["body"][0]["contents"]["with"][0]["extra"]
            i = next(i for i, r in enumerate(runs) if r["text"].startswith("One"))
            whole = runs[i]["text"]
            runs[i]["text"], runs[i + 1]["text"] = whole[:cut], whole[cut:]
            widths.append([line.width for line in render.lay_out(dialog["body"][0]["contents"], fonts)])
        self.assertEqual(*widths)
        with self.assertRaisesRegex(kit.SpecError, "exit"):
            build(a={k: v for k, v in spec.items() if k != "exit"})

    def test_tag_pages_must_be_static(self):
        with self.assertRaisesRegex(kit.SpecError, "tag pages"):
            build(a=page(tags=["quick_actions"], elements=[{"type": "live", "x": 100, "y": 90, "score": "coins"}]))

    def test_unknown_fields_and_pages(self):
        with self.assertRaisesRegex(kit.SpecError, "unknown field 'colour'"):
            build(a=page(elements=[{"type": "text", "x": 1, "y": 80, "text": "a", "colour": "red"}]))
        for element, message in (({"type": "text", "x": "1", "y": 80, "text": "a"}, "x must be a whole number"), ({"type": "state", "score": "a"}, "needs `states`"), ({"type": "image", "image": "none.png"}, "none.png")):
            with self.assertRaisesRegex(kit.SpecError, message):
                build(a=page(elements=[element]))
        with self.assertRaisesRegex(kit.SpecError, "unknown theme"):
            build(a=page(theme="sprng"))
        with self.assertRaisesRegex(kit.SpecError, "no page 'nowhere'"):
            build(a=page(buttons=[{"label": "x", "click": {"open": "nowhere"}}]))


class Assets(unittest.TestCase):
    def test_animated_item_keeps_the_vanilla_look_as_fallback(self):
        frames = [Image.new("RGBA", (64, 64), (i * 60, 0, 0, 255)) for i in range(3)]
        result = build(a=page(size=[300, 200], elements=[{"type": "item", "frames": frames, "frametime": [30, 2, 3], "x": 10, "y": 56, "base": "minecraft:pink_tulip"}]))
        item = json.loads(result.assets["assets/minecraft/items/pink_tulip.json"])
        self.assertTrue(item["oversized_in_gui"])
        self.assertEqual(item["model"]["fallback"]["model"], "minecraft:item/pink_tulip")
        model = json.loads(next(v for k, v in result.assets.items() if "/models/item/" in k))
        self.assertTrue(all(abs(v) <= 80 for v in model["display"]["gui"]["translation"]))
        self.assertLessEqual(max(model["display"]["gui"]["scale"]), 4)
        self.assertTrue(all(-16 <= v <= 32 for v in model["elements"][0]["from"] + model["elements"][0]["to"]))
        meta = json.loads(next(v for k, v in result.assets.items() if k.endswith(".png.mcmeta")))
        self.assertEqual([f["time"] for f in meta["animation"]["frames"]], [30, 2, 3])

    def test_escape_menu(self):
        result = kit.build({"namespace": "t", "languages": ["en", "vi"], "widgets": "winter", "pages": {"a": page()},
                            "escape": {"title": "", "labels": {"back": {"en": "Back", "vi": "Quay lại"}, "options": {"en": "Options", "vi": "Tùy chọn"}}, "icons": {"options": "anvil"}, "background": ["ink", 1, 150]}})
        self.assertEqual(errors(result), [])
        words = json.loads(result.assets["assets/minecraft/lang/vi_vn.json"])
        self.assertTrue(words["menu.returnToGame"].endswith("Quay lại"))
        self.assertEqual(words["menu.game"], "")
        fonts = render.Fonts(result.assets)
        for text in words.values():
            self.assertTrue(all(0xE800 <= ord(c) <= 0xE8FF for c in text if validator.private(c)))
            self.assertTrue(all(fonts.glyph(c, render.DEFAULT_FONT) for c in text))
        line = render.lay_out(words["menu.returnToGame"], fonts)[0]
        self.assertEqual(line.width, render.text_width("Quay lại"))               # the panel adds no width, so the label stays centred
        self.assertIn("assets/minecraft/textures/gui/sprites/widget/button_highlighted.png", result.assets)

    def test_same_input_same_bytes(self):
        a, b = (kit.build(copy.deepcopy(kit.EXAMPLE)) for _ in range(2))
        self.assertEqual((a.assets, a.data), (b.assets, b.data))

    def test_merge(self):
        tag = "data/minecraft/tags/function/load.json"
        out = kit.merge({tag: kit.dump({"values": ["a:x"]})}, {tag: kit.dump({"values": ["b:x"]})})
        self.assertEqual(json.loads(out[tag])["values"], ["a:x", "b:x"])
        with self.assertRaises(kit.SpecError):
            kit.merge({"a.txt": "1"}, {"a.txt": "2"})


class Portraits(unittest.TestCase):
    def test_face_is_closed_and_neck_is_narrow(self):
        """The chin has an outline above the neck, and the neck is about half as wide as the head."""
        for face in portraits.FACES:
            skin, chin = "fair", int(portraits.FACES[face][-1][0])
            c = portraits.Canvas().paste(portraits.layer(portraits.neck(skin, face), None), 0, 0).paste(portraits.layer(portraits.head(skin, face), None), 0, 0)
            self.assertTrue(any(c.px[32, y][1] == 0 for y in (chin, chin + 1)), face)
            widths = [[x for x in range(64) if (x, y) in c.px] for y in (28, chin + 4)]
            head, neck = (row[-1] - row[0] + 1 for row in widths)
            self.assertTrue(.38 <= neck / head <= .62, (face, neck, head))

    def test_every_option_draws_and_every_mood_differs(self):
        for key, options in (("hair", [*portraits.HAIR, "bald"]), ("headwear", portraits.HEADWEAR), ("clothes", portraits.CLOTHES), ("background", portraits.BACKGROUNDS), ("skin", portraits.SKINS), ("face", portraits.FACES),
                             ("beard", ("stubble", "goatee", "moustache", "full", "long"))):
            for option in options:
                self.assertEqual(portraits.portrait({key: option}).size, (64, 64), option)
        for kind in portraits.KINDS:
            faces = {portraits.portrait({"kind": kind}, m, 0, t).tobytes() for m in portraits.MOODS for t in (0, 1)} | {portraits.portrait({"kind": kind}, "calm", 2).tobytes()}
            self.assertGreaterEqual(len(faces), 9, kind)
        for name in portraits.EXTRAS:
            portraits.portrait({"extras": [name]})
        looks = {portraits.portrait(portraits.EXAMPLE | {"beard": "none"}, m, 0, t).tobytes() for m in portraits.MOODS for t in (0, 1)}
        self.assertGreaterEqual(len(looks), 9)
        pictures, times = portraits.frames(portraits.EXAMPLE)
        self.assertEqual(len(pictures), len(times))

    def test_mistakes_name_the_choices(self):
        for character, message in (({"hair": "mohawk"}, "unknown hair style 'mohawk'"), ({"colour": 1}, "unknown character field"), ({"skin": "purplish"}, "purplish")):
            with self.assertRaisesRegex(ValueError, message):
                portraits.portrait(character)

    def test_in_a_dialog(self):
        elements = [{"type": "portrait", "character": "smith", "mood": "happy", "x": 10, "y": 56}, {"type": "portrait", "character": {"skin": "orc"}, "animated": False, "x": 100, "y": 70}]
        result = kit.build({"namespace": "t", "characters": {"smith": portraits.EXAMPLE}, "pages": {"a": page(size=[300, 200], elements=elements)}})
        self.assertEqual(result.dialogs["en/a"]["body"][0]["type"], "minecraft:item")
        image = render.draw(result.dialogs["en/a"], render.Fonts(result.assets), (427, 240))
        left, top = 427 // 2 - 150 + 10, 8 + 56
        self.assertEqual(image.getpixel((left + 32, top + 30)), portraits.portrait(portraits.EXAMPLE, "happy", 0, 1).getpixel((32, 30)))   # the preview shows the picture in its place
        with self.assertRaisesRegex(kit.SpecError, "no character 'nobody'"):
            build(a=page(elements=[{"type": "portrait", "character": "nobody"}]))


class Rules(unittest.TestCase):
    def test_columns_grow_until_the_page_fits(self):
        buttons = [{"label": str(i), "click": {"close": True}, "width": 60} for i in range(16)]
        self.assertEqual(build(a=page(size=[300, 226], buttons=buttons)).dialogs["en/a"]["columns"], 3)
        self.assertEqual(build(a=page(buttons=buttons[:4])).dialogs["en/a"]["columns"], 2)

    def test_finished_pages_are_checked_like_in_the_client(self):
        broken = kit.Kit(copy.deepcopy(kit.EXAMPLE))
        result = broken.build()
        body = result.dialogs["en/bank"]["body"][0]["contents"]["with"][0]
        body["extra"] = body["extra"][:-1]                                       # without the full-width line
        with self.assertRaisesRegex(kit.SpecError, "page en/bank: the client reserves"):
            broken.verify()

    def test_long_plain_text_is_noted(self):
        result = build(a=page(elements=[{"type": "icon", "icon": "coin", "x": 20, "y": 60}, {"type": "text", "x": 20, "y": 80, "text": "Short", "plain": "word " * 400}]))
        self.assertTrue(any("must scroll" in n for n in result.notes))


class Styles(unittest.TestCase):
    def test_every_style_draws_every_part_with_every_theme_family(self):
        for name in styles.STYLES:
            for look in ("tech", "undead", {"base": "royal", "accent": "#12CB9F"})[:1 if name in styles.MATERIALS else 3]:   # tests/test_pack_frames.py has the rest
                self.assertGreater(styles.sheet(name, look, 1).width, 300)
            result = build(a=page(style=name, elements=[{"type": "bubble", "x": 20, "y": 70, "w": 120, "h": 40}, {"type": "card", "x": 150, "y": 70, "w": 60, "h": 30, "click": {"close": True}}]))
            self.assertEqual(errors(result), [], name)
            for state in ("normal", "hover", "pressed", "disabled"):             # nine-slicing keeps corners of 4 px
                image = styles.button(200, 20, "tech", name, state)
                self.assertEqual(len({image.crop((x, 0, x + 1, 20)).tobytes() for x in range(4, 196)}), 1, (name, state))

    def test_parts_and_mistakes(self):
        self.assertEqual(styles.style({"base": "tech", "ribbon": "tab"})["ribbon"], "tab")
        plain, gems = (styles.window(80, 60, "tech", {"base": "tech", "studs": s}).tobytes() for s in (False, True))
        self.assertNotEqual(plain, gems)
        for bad, message in (("steampunk", "unknown style"), ({"base": "tech", "hat": 1}, "unknown style part"), ({"ribbon": "bow"}, "is not one of")):
            with self.assertRaisesRegex(kit.SpecError, message):
                build(a=page(style=bad))

    def test_typed_text_takes_the_colour_of_its_bubble(self):
        def hidden(**more):
            result = build(a=page(size=[260, 199], exit={"label": "x", "click": {"close": True}}, **more))
            runs = result.dialogs["en/a"]["body"][0]["contents"]["with"][0]["extra"]
            return next(runs[i + 1]["color"] for i, r in enumerate(runs) if r["text"] == "Hello")
        bubble = {"type": "bubble", "x": 20, "y": 60, "w": 200, "h": 50}
        typed = {"type": "typed", "x": 36, "y": 70, "w": 150, "text": "Hello"}
        for look in ("fantasy", "tech"):
            shade = build(a=page(style=look, elements=[bubble])).assets
            color = hidden(style=look, elements=[bubble, typed])
            pixels = {"#%02X%02X%02X" % p[1][:3] for k, v in shade.items() if "textures/font" in k for p in Image.open(io.BytesIO(v)).convert("RGBA").getcolors(99999)}
            self.assertIn(color, pixels)
        self.assertEqual(hidden(elements=[bubble, {**typed, "behind": "#123456"}]), "#123456")   # JSON users may set it


class Gaps(unittest.TestCase):
    def test_escape_labels_are_measured(self):
        spec = {"namespace": "t", "languages": ["vi"], "quiet_chat": False, "pages": {"a": page()}, "escape": {"labels": {"advancements": {"vi": "Hồ sơ phi hành đoàn"}, "back": {"vi": "Quay lại trạm không gian"}}}}
        notes = kit.build(spec).notes
        self.assertEqual(len([n for n in notes if "escape advancements (vi)" in n and "shows 94" in n]), 1)
        self.assertFalse(any("escape back" in n for n in notes))
        with self.assertRaisesRegex(kit.SpecError, "unknown button 'achievements'"):
            kit.build({**spec, "escape": {"labels": {"achievements": {"vi": "x"}}}})

    def test_bar_tells_the_real_number_without_the_pack(self):
        result = build(a=page(elements=[{"type": "bar", "x": 20, "y": 80, "w": 100, "h": 8, "score": "air", "max": 100, "steps": 10, "label": "Air"}]))
        self.assertEqual(render.plain_text(result.dialogs["en/a"]["body"][0]["contents"], render.Fonts()), "Air 0 / 100")
        body = result.data["data/t/function/ui/en/a.mcfunction"].splitlines()
        copied = next(i for i, x in enumerate(body) if ".text set string storage t:ui n" in x)
        self.assertLess(copied, next(i for i, x in enumerate(body) if "operation #i" in x))   # before it is rounded to a step
        path = body[copied].split(" page.")[1].split(" set ")[0]
        self.assertEqual(kit.follow(result.dialogs["en/a"], path.removesuffix(".text"))["text"], "0")
        self.assertIn("Air 66 / 100", render.plain_text(result.samples["en/a"]["body"][0]["contents"], render.Fonts()))

    def test_quiet_chat_reaches_every_world(self):
        spec = {"namespace": "t", "pages": {"a": page()}}
        self.assertTrue(any("quiet_chat" in n for n in kit.build(spec).notes))
        result = kit.build({**spec, "quiet_chat": True})
        self.assertIn("execute at @a run gamerule minecraft:send_command_feedback false", result.data["data/t/function/ui/quiet_chat.mcfunction"])
        self.assertIn("function t:ui/quiet_chat", result.data["data/t/function/ui/load.mcfunction"])

    def test_rebuild_keeps_files_of_others(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            build(old=page()).write(out)
            shader = out / "resourcepack/assets/minecraft/shaders/core/x.vsh"
            shader.parent.mkdir(parents=True)
            shader.write_text("mine")
            build(new=page()).write(out)
            self.assertTrue(shader.exists())
            self.assertTrue((out / "datapack/data/t/dialog/en/new.json").exists())
            self.assertFalse((out / "datapack/data/t/dialog/en/old.json").exists())

    def test_extend_shares_the_registry_of_the_pack_kit(self):
        section = {"ramps": {"dk_rust": "#A8512A"}, "themes": {"dk_waste": {"base": "desert", "accent": "dk_rust"}}, "icons": {"dk_wrench": ["4.4", ".4.", ".3."]}}
        result = kit.build({"namespace": "t", "quiet_chat": False, "extend": section, "theme": "dk_waste", "pages": {"a": page(elements=[{"type": "icon", "icon": "dk_wrench", "x": 20, "y": 80}])}})
        self.assertEqual(errors(result), [])
        with self.assertRaisesRegex(kit.SpecError, "extend.icons.star"):
            kit.build({"namespace": "t", "extend": {"icons": {"star": ["4"]}}, "pages": {}})

    def test_examples_without_art_are_clean(self):
        names = sorted(p.stem for p in kit.EXAMPLES.glob("*.json"))
        self.assertEqual(names, ["crypt", "station", "teahouse"])
        for name in names:
            spec = json.loads((kit.EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
            self.assertNotIn(".png", json.dumps(spec))
            result = kit.build(spec)
            self.assertEqual(result.notes, [], name)
            found = [m for m in errors(result) if "missing-function" not in m and "does not exist" not in m[2]]
            self.assertEqual(found, [], name)

    def test_previews_show_bars_and_the_escape_menu(self):
        with tempfile.TemporaryDirectory() as folder:
            spec = json.loads((kit.EXAMPLES / "station.json").read_text(encoding="utf-8"))
            result = kit.build(spec)
            kit.preview(result, Path(folder))
            self.assertTrue((Path(folder) / "escape-en.png").exists())
            self.assertNotEqual(render.draw(result.samples["en/hub"], render.Fonts(result.assets)).tobytes(), render.draw(result.dialogs["en/hub"], render.Fonts(result.assets)).tobytes())


class SkinChecks(unittest.TestCase):
    def setUp(self):
        self.result = kit.build(kit.EXAMPLE)
        self.dialog = copy.deepcopy(self.result.dialogs["en/hub"])

    def codes(self, assets=None):
        return {f["code"] for f in validator.check_skin(self.dialog, "x.json", "", render.Fonts(assets or self.result.assets), render.Fonts())}

    def test_clean(self):
        self.assertEqual(self.codes(), set())

    def test_missing_glyph(self):
        self.dialog["body"][0]["contents"]["with"][0]["extra"][1]["text"] += "\ue999"
        self.assertIn("missing-glyph", self.codes())

    def test_missing_font(self):
        self.assertIn("missing-font", self.codes({k: v for k, v in self.result.assets.items() if "_p" not in k}))

    def test_art_wider_than_the_body(self):
        self.dialog["body"][0]["width"] = 120
        self.assertIn("art-clipped", self.codes())

    def test_label_overflow_and_sliding_window(self):
        self.dialog["actions"] += [{"label": "x" * 40, "width": 100}] * 8
        self.assertLessEqual({"label-overflow", "window-slides"}, self.codes())

    def test_no_fallback(self):
        self.dialog["title"] = self.dialog["title"]["with"][0]
        self.assertIn("no-fallback", self.codes())

    def test_bad_font(self):
        assets = dict(self.result.assets)
        font = json.loads(assets["assets/demo/font/dialog.json"])
        font["providers"][1]["ascent"] = 999
        font["providers"][2]["chars"] = ["ab", "c"]
        assets["assets/demo/font/dialog.json"] = json.dumps(font)
        found = validator.check_fonts(render.Files(assets))
        self.assertEqual([f["code"] for f in found], ["bad-font", "bad-font"])


class CommandLine(unittest.TestCase):
    def run_kit(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = kit.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_example_build_preview(self):
        with tempfile.TemporaryDirectory() as folder:
            spec = Path(folder) / "menu.json"
            spec.write_text(self.run_kit("example")[1], encoding="utf-8")
            code, text, _ = self.run_kit("build", str(spec), str(Path(folder) / "out"), "--preview", "--zip", "demo")
            self.assertEqual(code, 0, text)
            for name in ("datapack/pack.mcmeta", "resourcepack/pack.mcmeta", "paper/en/bank.json", "preview/en/hub.png", "preview/en/hub-plain.png", "demo-resourcepack.zip"):
                self.assertTrue((Path(folder) / "out" / name).exists(), name)

    def test_errors_are_short(self):
        with tempfile.TemporaryDirectory() as folder:
            spec = Path(folder) / "menu.json"
            spec.write_text(json.dumps({"pages": {"a": {"elements": [{"type": "blob"}]}}}), encoding="utf-8")
            code, _, err = self.run_kit("build", str(spec), folder)
            self.assertEqual(code, 2)
            self.assertIn("unknown element type 'blob'", err)
            self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
