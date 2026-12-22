"""Material frames, big icons, title letters, chest screens and replaced interface sprites."""
from __future__ import annotations

import io
import json
import sys
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import dialog_kit  # noqa: E402
import dialog_styles  # noqa: E402
import pack_art as art  # noqa: E402
import pack_check  # noqa: E402,F401
import pack_frames as frames  # noqa: E402
import pack_icons as icons  # noqa: E402
import pack_kit  # noqa: E402
import pack_screens as screens  # noqa: E402
import pack_skin as skin  # noqa: E402
from mckit_presets import PRESETS  # noqa: E402

VANILLA = {"hud/hotbar": (182, 22), "hud/hotbar_selection": (24, 23), "hud/hotbar_offhand_left": (29, 24), "hud/hotbar_offhand_right": (29, 24), "hud/hotbar_attack_indicator_progress": (18, 18), "hud/heart/full": (9, 9), "hud/heart/container": (9, 9),
           "hud/armor_half": (9, 9), "hud/food_empty": (9, 9), "hud/air_bursting": (9, 9), "hud/experience_bar_progress": (182, 5), "hud/jump_bar_cooldown": (182, 5), "boss_bar/red_background": (182, 5), "boss_bar/notched_20_progress": (182, 5),
           "toast/advancement": (160, 32), "toast/recipe": (160, 32), "toast/tutorial": (160, 32), "toast/system": (160, 64), "container/slot_highlight_front": (24, 24)}


def read(kit, path):
    return Image.open(io.BytesIO(kit.res[path])).convert("RGBA")


class Frames(unittest.TestCase):
    def test_every_setting_has_a_family(self):
        self.assertEqual(set(frames.SETTINGS), set(PRESETS))
        self.assertEqual(set(frames.SETTINGS.values()), set(frames.FAMILIES))
        for name, p in PRESETS.items():
            self.assertEqual(frames.for_project({"style": p["style"]}, {**p, "name": name}), frames.SETTINGS[name])
            self.assertEqual(frames.for_project({"style": "tech" if p["style"] != "tech" else "stone"}, {**p, "name": name}), "hull" if p["style"] != "tech" else "ruin")   # the owner of a project may ask for another

    def test_families_have_silhouettes_of_their_own(self):
        shapes = {}
        for fam in frames.FAMILIES:
            s = frames.frame(120, 80, "neutral", fam, "page")
            self.assertEqual((s.w, s.h), (120 + 2 * frames.MARGIN, 80 + 2 * frames.MARGIN))
            shapes[fam] = frozenset(s.px)
            inner = {(x, y) for x in range(12, 108) for y in range(12, 68)}
            self.assertTrue(inner <= {(x - frames.MARGIN, y - frames.MARGIN) for x, y in s.px}, fam)          # no hole where content lies
            self.assertTrue(any(min(x, y) < frames.MARGIN for x, y in s.px), fam)                              # something stands outside
        self.assertEqual(len(set(shapes.values())), len(frames.FAMILIES))
        for a in shapes:                                                                                        # not the same frame in other colours
            for b in shapes:
                if a < b:
                    self.assertGreater(len(shapes[a] ^ shapes[b]), 150, (a, b))

    def test_same_input_same_picture_and_theme_changes_count(self):
        one = frames.frame(90, 60, "winter", "frost").image().tobytes()
        self.assertEqual(one, frames.frame(90, 60, "winter", "frost").image().tobytes())
        self.assertNotEqual(one, frames.frame(90, 60, "infernal", "frost").image().tobytes())
        self.assertNotEqual(frames.button(80, 20, {"base": "neutral", "accent": "#FF0000"}, "candy").image().tobytes(), frames.button(80, 20, {"base": "neutral", "accent": "#00FF00"}, "candy").image().tobytes())

    def test_open_frame_and_small_sizes(self):
        for fam in frames.FAMILIES:
            hollow = frames.frame(160, 100, "neutral", fam, "none")
            self.assertNotIn((frames.MARGIN + 80, frames.MARGIN + 60), hollow.px, fam)
            for w, h in ((24, 24), (40, 30)):
                frames.frame(w, h, "royal", fam)
            self.assertEqual(frames.window(70, 50, "royal", fam).image().size, (70, 50))

    def test_text_colour_reads_on_every_body(self):
        def light(c):
            return sum(v * w for v, w in zip(c, (.299, .587, .114)))
        for name, p in PRESETS.items():
            look = {"base": p["base"], "emblem": p["emblem"], **{k: p["colours"][k] for k in ("frame", "deep", "accent", "page")}}
            fam = frames.SETTINGS[name]
            body, words = frames.BODY[fam], ("paper", 5) if frames.BODY[fam] == "deep" else ("ink", 1)
            paint = frames.surface(fam, look, body)
            for x in range(0, 60, 3):
                for y in range(0, 60, 3):
                    r, level = paint(x, y)
                    self.assertGreater(abs(light(art.ramp(r)[level]) - light(art.ramp(words[0])[words[1]])), 75, name)

    def test_buttons_nine_slice(self):
        for fam in frames.FAMILIES:
            for state in ("normal", "hover", "pressed", "disabled"):
                im = frames.button(200, 20, "autumn", fam, state).image()
                self.assertEqual(len({im.crop((x, 0, x + 1, 20)).tobytes() for x in range(12, 188)}), 1, (fam, state))
            beats = {frames.button(200, 20, "autumn", fam, "hover", beat=i).image().tobytes() for i in range(6)}
            self.assertGreater(len(beats), 2, fam)

    def test_names_are_explained(self):
        for call in (lambda: frames.family("granite"), lambda: frames.slot("neutral", "timber", "shiny"), lambda: frames.tile(30, 30, "neutral", "timber", "blue"), lambda: icons.big("spoon"), lambda: dialog_styles.style("granite")):
            with self.assertRaisesRegex(ValueError, "use "):
                call()
        self.assertEqual(frames.family("stone"), "ruin")
        self.assertEqual(dialog_styles.style("auto", "winter")["frame"], "frost")


class Letters(unittest.TestCase):
    def test_title_letters_know_vietnamese(self):
        for ch in art.VIETNAMESE + "ĐđABCXYZ0123456789!?.,:'-+/&":
            width, cells = icons.big_letter(ch)
            self.assertTrue(all(0 <= x < width and 0 <= y < icons.TITLE_UP + icons.TITLE_BODY + icons.TITLE_DOWN for x, y in cells), ch)
        seen = {}
        for ch in {c.upper() for c in art.VIETNAMESE}:
            shape = frozenset(icons.big_letter(ch)[1])
            self.assertNotIn(shape, seen, (ch, seen.get(shape)))
            seen[shape] = ch
        self.assertFalse(icons.can_write("茶"))
        self.assertEqual(icons.title("ĐẢO", "gold").w, icons.title_width("ĐẢO"))

    def test_icons(self):
        for name in icons.names():
            s = icons.big(name)
            self.assertEqual((s.w, s.h), (24, 24), name)
            self.assertGreater(len(s.px), 60 if name not in ("pip", "arrow_up", "arrow_down") else 5, name)
            icons.medium(name)
        with self.assertRaisesRegex(ValueError, "part of the kit"):
            icons.add_big_icon("sword", {"parts": []})


class Screens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kit = pack_kit.build({"namespace": "demo", "style": "auto", "menus": {s: {"screen": s, "theme": "winter"} for s in screens.SCREENS}, "interface": {"theme": "autumn", "hud": "orbs"},
                                  "bosses": {"king": {"title": {"en_us": "King", "vi_vn": "Vua"}}},
                                  "hud": {"theme": "autumn", "parts": [{"id": "quest", "tracker": 110, "title": "Hunt", "x": -60, "top": 30, "source": "score:demo.q", "steps": [{"text": "Find it", "share": 0, "count": "0/1"}, {"text": "Done"}]}]}})
        cls.kit.finish()

    def test_screens_fit_the_vanilla_grid(self):
        for name, menu in self.kit.strings["menus"].items():
            self.assertIn(menu["rows"], (5, 6), name)
            self.assertTrue(all(0 <= int(k) < menu["size"] for k in menu["cells"]), name)
            for provider in self.kit.gui_font.providers[1:]:
                self.assertLessEqual(provider["height"], 256)
                self.assertLessEqual(provider["ascent"], provider["height"])
        self.assertEqual(self.kit.strings["menus"]["shop"]["title"]["fallback"], "Shop")

    def test_background_has_no_net_width(self):
        g = self.kit.gui_font
        back = {c: n for n, c in g.spaces.items()}
        for menu in self.kit.strings["menus"].values():
            for part in menu["title"]["with"]:
                self.assertEqual(sum(back.get(c, g.width.get(c, 0)) for c in part["text"]), 0)

    def test_words_follow_the_language(self):
        lang = json.loads(self.kit.res["assets/demo/lang/vi_vn.json"])
        self.assertIn("Đang làm", lang.values())
        one = pack_kit.Kit("demo")
        one.menu("s", screen="settings", title="Cài Đặt", words="vi_vn")
        self.assertTrue(all("en_us" == k for k in one.lang if one.lang[k]))
        self.assertIn("Nhạc nền", one.lang["en_us"].values())

    def test_every_screen_fits_in_every_language(self):
        import pack_screens
        for words in ("vi_vn", "en_us"):
            for screen in pack_screens.SCREENS:
                with self.subTest(words=words, screen=screen):
                    pack_kit.Kit("demo").menu("s", screen=screen, title="Menu", words=words)      # too long a word on a button stops here

    def test_head_of_the_player(self):
        lines = self.kit.dat["data/demo/function/menu/profile.mcfunction"].decode()
        self.assertIn("container.11 {function:\"minecraft:fill_player_head\"", lines)
        self.assertIn("~-1 ~ ~ container.11", lines)

    def test_invisible_items_are_not_given_away(self):
        self.assertTrue(self.kit.ghosts)
        self.assertFalse(set(self.kit.ghosts) & set(self.kit.items))
        self.assertNotIn("ghost", self.kit.dat["data/demo/function/give/all.mcfunction"].decode())

    def test_interface_sprites_have_the_size_of_the_game(self):
        for hud in skin.LOOKS:
            done = skin.sprites("winter", "auto", hud)
            for name, size in VANILLA.items():
                im, meta = done[name]
                beat = (meta or {}).get("animation")
                self.assertEqual((beat["width"], beat["height"]) if beat else im.size, size, name)
                if beat:
                    self.assertEqual(im.height % beat["height"], 0)
            self.assertEqual(sum(k.startswith("hud/heart/") for k in done), 47)
            self.assertEqual(bool(done["hud/heart/full"][0].getchannel("A").getextrema()[1]), hud == "hearts")

    def test_only_what_was_asked_for_is_replaced(self):
        kit = pack_kit.build({"namespace": "demo", "style": "timber", "menus": {"m": {"rows": 3, "title": "Box"}}})
        kit.finish()
        self.assertFalse([p for p in kit.res if p.startswith("assets/minecraft/textures")])
        some = pack_kit.build({"namespace": "demo", "interface": {"theme": "tech", "parts": ["hotbar"]}})
        some.finish()
        self.assertTrue(all("/hud/hotbar" in p for p in some.res if "/sprites/" in p and p.endswith(".png")))

    def test_yellow_bars_stay_free_for_the_hud(self):
        self.assertEqual(read(self.kit, "assets/minecraft/textures/gui/sprites/boss_bar/yellow_progress.png").getchannel("A").getextrema(), (0, 0))
        self.assertGreater(read(self.kit, "assets/minecraft/textures/gui/sprites/boss_bar/red_progress.png").getchannel("A").getextrema()[1], 0)

    def test_look_parts_and_sources(self):
        draw = self.kit.dat["data/demo/function/hud/draw.mcfunction"].decode()
        self.assertIn("attribute @s minecraft:armor get", draw)
        self.assertEqual(len(self.kit.strings["hud"]["look_life"]["glyphs"]), 31)
        self.assertIn("data/demo/function/boss/king/show.mcfunction", self.kit.dat)

    def test_example(self):
        kit = pack_kit.build(pack_kit.example("interface"))
        kit.finish()
        self.assertEqual(len(kit.strings["menus"]), 8)
        self.assertIn("lucky_coin", kit.strings["menus"]["shop"]["cells"].values())

    def test_mistakes_are_explained(self):
        for bad, message in (({"screen": "bank"}, "unknown screen"), ({"screen": "shop", "goods": [{}] * 7}, "room for 6"), ({"screen": "shop", "gods": []}, "unknown option"), ({"screen": "daily", "day": 9}, "day from 1 to 7"),
                             ({"rows": 3, "widgets": [{"card": [0, 0, 20, 20]}]}, "needs a frame family"), ({"screen": "quests", "quests": [{"name": "A quest with a very long name"}]}, "room for 64")):
            with self.assertRaisesRegex(pack_kit.KitError, message):
                pack_kit.build({"namespace": "demo", "menus": {"m": bad}})
        with self.assertRaisesRegex(pack_kit.KitError, "is not one of"):
            pack_kit.build({"namespace": "demo", "interface": {"hud": "stars"}})


class Dialogs(unittest.TestCase):
    PAGE = {"title": "Đảo", "size": [300, 180], "elements": [{"type": "icon", "icon": "chest", "size": 24, "x": 20, "y": 26}, {"type": "tabs", "x": 20, "y": 58, "w": 200, "tabs": [{"label": "One", "icon": "star"}, {"label": "Two", "click": {"open": "a"}}]}, {"type": "title", "text": "Big", "x": 60, "y": 24}],
            "buttons": [{"label": "Go", "click": {"close": True}}]}

    def build(self, page=None, **more):
        return dialog_kit.build({"namespace": "t", "quiet_chat": True, "style": "auto", "theme": "winter", "pages": {"a": page or self.PAGE}, **more})

    def test_sign_tabs_and_big_icons(self):
        result = self.build()
        self.assertEqual(result.notes, [])
        self.assertNotIn("Đảo", json.dumps(result.dialogs["en/a"]["title"]["with"][0], ensure_ascii=False))      # painted on the sign
        self.assertIn("Đảo", json.dumps(result.dialogs["en/a"]["title"]["with"][1], ensure_ascii=False))         # still a word without the pack

    def test_letters_the_sign_does_not_know(self):
        result = self.build({**self.PAGE, "title": "茶"})
        self.assertIn("茶", json.dumps(result.dialogs["en/a"]["title"]["with"][0], ensure_ascii=False))

    def test_hovering_a_button_moves(self):
        result = self.build(widgets="winter")
        meta = json.loads(result.assets["assets/minecraft/textures/gui/sprites/widget/button_highlighted.png.mcmeta"])
        im = Image.open(io.BytesIO(result.assets["assets/minecraft/textures/gui/sprites/widget/button_highlighted.png"]))
        self.assertEqual((im.size, meta["animation"]["height"], meta["gui"]["scaling"]["height"]), ((200, 120), 20, 20))
        label = result.dialogs["en/a"]["actions"][0]["label"]["with"][0]
        self.assertEqual("".join(r["text"] for r in label["extra"]).strip("\uf800\uf801\uf802\uf803\uf804\uf805\uf806\uf810\uf811\uf812\uf813\uf814\uf815\uf816"), "Go")   # no face over the sprite

    def test_the_head_of_the_player_is_filled_in_by_the_server(self):
        result = self.build({**self.PAGE, "elements": [{"type": "player", "x": 70, "y": 60, "size": 40}, {"type": "live", "storage": "t:ui me", "x": 90, "y": 110}]})
        text = "".join(v for k, v in result.data.items() if k.endswith("ui/en/a.mcfunction"))
        self.assertLess(text.index("fill_player_head"), text.index("storage t:ui me\n") if "storage t:ui me\n" in text else len(text))
        self.assertIn("minecraft:profile", text)
        with self.assertRaisesRegex(dialog_kit.SpecError, "80 px from the middle"):
            self.build({**self.PAGE, "elements": [{"type": "player", "x": 10, "y": 60}]})

    def test_escape_menu_with_boards(self):
        both = {"en": "Double XP", "vi": "Nhân đôi XP"}
        result = self.build(languages=["en", "vi"], widgets="winter", escape={"theme": "winter", "logo": "ISLE", "news": both, "left": {"icon": "star", "title": both, "lines": ["One"]}})
        words = json.loads(result.assets["assets/minecraft/lang/vi_vn.json"])
        self.assertTrue(words["menu.disconnect"].endswith("Ngắt kết nối"))
        self.assertTrue(all(any(0xE800 <= ord(c) <= 0xE8FF for c in v) for k, v in words.items() if k != "menu.game"))
        with self.assertRaisesRegex(dialog_kit.SpecError, "need a material style"):
            dialog_kit.build({"namespace": "t", "quiet_chat": True, "pages": {"a": {**self.PAGE, "elements": []}}, "escape": {"logo": "ISLE"}})


if __name__ == "__main__":
    unittest.main()
