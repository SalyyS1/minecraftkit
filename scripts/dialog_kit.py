#!/usr/bin/env python3
"""Compile a small description into skinned native dialogs: a datapack plus the matching resource pack.

    dialog_kit.py example > menu.json                      # a complete small description to start from
    dialog_kit.py build menu.json OUT [--preview] [--client client.jar] [--gui 427x240]
    dialog_kit.py layout                                   # the fixed screen geometry the kit relies on

OUT receives datapack/, resourcepack/, paper/ (the same pages as JSON for plugins) and, with --preview,
preview/<language>/<page>.png plus the plain version that players without the resource pack see.

How it works: the window, frames and icons are bitmap glyphs inside the dialog title, which the client draws first
and never clips. Text, cards and live numbers are glyphs in one body message on top. Every skinned text travels as
{"translate": KEY, "fallback": "%2$s", "with": [skinned, plain]}: only the resource pack knows KEY, so a player who
declined the pack sees the plain version of the same dialog. Full field list: references/dialog-skins.md.
Python: build(spec, base_dir) -> Result with .data, .assets, .paper, .notes. Needs Pillow.
"""
from __future__ import annotations

import argparse
import copy
import difflib
import hashlib
import io
import json
import math
import re
import sys
import unicodedata
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mc_versions  # noqa: E402
import pack_art as art  # noqa: E402
import dialog_styles as styles  # noqa: E402
import pack_frames as frames  # noqa: E402
import pack_icons as icons  # noqa: E402
import pixel_font  # noqa: E402
from dialog_render import vanilla_width  # noqa: E402

SMALLEST = (320, 240)              # the smallest GUI the client uses at automatic scale
TITLE_Y, BODY_Y = 11, 63           # top of the title line and of a page that fits
FOOTER, NO_FOOTER = 33, 5
BLEED = 12                         # art may stick out of the window by this much
KEY = "@@SKIN@@"                   # replaced by a key that contains a hash of the font
SPACES = [1, 2, 4, 8, 16, 32, 64, 128, 256]
TITLE_KINDS = {"notice", "confirmation", "multi_action"}
FIELDS = {
    "page": {"type", "theme", "size", "top", "title", "window", "ribbon", "elements", "buttons", "columns", "inputs", "exit", "escape", "action",
             "yes", "no", "style", "after_action", "tags", "prepare", "external_title", "languages", "warning", "text_size", "rows_at", "margin", "pause", "can_close_with_escape", "emblem", "external_icon"},
    "element": {"type", "x", "y", "w", "h", "text", "align", "color", "font", "shadow", "bold", "leading", "plain", "click", "tooltip", "theme",
                "body", "icon", "ramps", "scale", "image", "state", "ramp", "value", "ticks", "elements", "score", "storage", "prefix", "suffix",
                "states", "max", "steps", "effect", "tint", "strength", "character", "mood", "speaking", "animated", "behind", "style", "preview", "options", "id", "base", "base_model", "frames", "frametime", "studs", "tail", "look", "offset", "label", "size", "tabs", "chosen", "emblem"},
    "button": {"label", "size", "icon", "width", "click", "tooltip", "theme", "ramp", "style", "state"},
    "top": {"namespace", "languages", "language_score", "trigger", "theme", "style", "pages", "widgets", "escape", "font", "typing_speed", "typing_sound", "pack_description",
            "data_description", "characters", "extend", "quiet_chat", "text_size", "items"},
    "escape": {"theme", "style", "body", "title", "background", "labels", "icons", "elements", "panel", "image", "at", "logo", "news", "left", "right"},
}


class SpecError(ValueError):
    """The description cannot be built; the message names the page and element."""


def even(value: float) -> int:
    return int(value) // 2 * 2


def colour(value: str | None, default: str = "ink:1") -> str:
    """'#RRGGBB' or 'ramp:level' (0 dark .. 5 light) from pack_art."""
    value = value or default
    if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return value.upper()
    name, _, level = value.partition(":")
    try:
        return art.hexcode(name, int(level or 3))
    except (KeyError, ValueError, IndexError) as error:
        raise SpecError(f"colour {value!r}: use #RRGGBB or ramp:level such as petal:3") from error


def calm(value: str) -> str:
    """core_shader_kit reads the last hex digit of a text colour as a command (1-8 and D). Keep ordinary text clear of it."""
    return value[:-1] + ("0" if value[-1] in "12345678" else "C" if value[-1] == "D" else value[-1])


def effect_colour(e: dict, where: str) -> str:
    """The colour that makes core_shader_kit's `text_effects` animate the text. Without that shader it is just a colour."""
    try:
        import core_shader_kit
        return core_shader_kit.trigger(e.get("tint", "white"), e["effect"], e.get("strength", 0))
    except ImportError as error:
        raise SpecError(f"{where}: `effect` needs scripts/core_shader_kit.py") from error
    except ValueError as error:
        raise SpecError(f"{where}: {error}") from error


def argb(value: str) -> int:
    number = 0xFF000000 | int(value[1:], 16)
    return number - (1 << 32)


def holder(score: str) -> str:
    return score if " " in score else f"@s {score}"


FONT_KEYS = {"body": "b", "pixel": "p", "thick": "t", "large": "l"}            # letters of the game, heading letters, with strokes of 2 px, twice as high
CUTS = {"thick": "bold", "large": "display"}                                   # their names in pixel_font.py


# ---- glyphs ----------------------------------------------------------------------------------
class Glyphs:
    """Collects pictures and writes the fonts that place them."""

    def __init__(self, namespace: str, name: str = "dialog", first: int = 0xE100):
        self.ns, self.name, self.next = namespace, name, first
        self.warn = lambda message: None                                        # set by the kit
        self.pictures: dict[str, bytes] = {}
        self.providers: list[dict] = []
        self.known: dict[tuple, tuple[str, int]] = {}
        self.drops: dict[str, dict[int, set[str]]] = {kind: {} for kind in FONT_KEYS}   # font -> drop -> letters used

    @property
    def font(self) -> str:
        return f"{self.ns}:{self.name}"

    def picture(self, image: Image.Image) -> str:
        data = io.BytesIO()
        image.save(data, "PNG", optimize=True)
        digest = hashlib.sha1(image.tobytes() + str(image.size).encode()).hexdigest()[:10]
        self.pictures[f"assets/{self.ns}/textures/font/{self.name}/{digest}.png"] = data.getvalue()
        return f"{self.ns}:font/{self.name}/{digest}.png"

    def glyph(self, image: Image.Image, top: int) -> tuple[str, int]:
        """(character, advance) of a picture whose upper edge is `top` pixels below the top of its text line."""
        if image.width > 256 or image.height > 256:
            raise SpecError(f"a glyph may be 256x256 at most, this picture is {image.width}x{image.height}")
        ascent = 7 - top
        if ascent > image.height:                                   # the game rejects ascent > height: pad below
            taller = Image.new("RGBA", (image.width, ascent))
            taller.paste(image)
            image = taller
        key = (hashlib.sha1(image.tobytes()).hexdigest(), image.size, ascent)
        if key not in self.known:
            box = image.getchannel("A").getbbox()
            char = chr(self.next)
            self.next += 1
            if self.next == 0xF800:
                raise SpecError("more than 5800 glyphs in one font; build two kits with different `font` names")
            self.providers.append({"type": "bitmap", "file": self.picture(image), "height": image.height, "ascent": ascent, "chars": [char]})
            self.known[key] = (char, (box[2] if box else 0) + 1)
        return self.known[key]

    @staticmethod
    def space(pixels: int) -> str:
        """Characters that move the cursor by a whole number of pixels, also to the left."""
        base, rest, out = 0xF810 if pixels < 0 else 0xF800, abs(pixels), []
        for i in reversed(range(len(SPACES))):
            while rest >= SPACES[i]:
                out.append(chr(base + i))
                rest -= SPACES[i]
        return "".join(out)

    @staticmethod
    def advances() -> dict[str, int]:
        return {chr(base + i): sign * s for base, sign in ((0xF800, 1), (0xF810, -1)) for i, s in enumerate(SPACES)}

    def letters(self, kind: str, drop: int, text: str | None = None) -> str:
        """Font id for text that sits `drop` pixels lower than its line. text=None: any letter may come (live values)."""
        if kind not in self.drops:
            raise SpecError(f"unknown font {kind!r}; use {', '.join(FONT_KEYS)}")
        highest = LOWEST.get(kind, -1)                                             # ascent may not exceed the height of the letters
        if drop < highest:
            raise SpecError(f"{kind} text cannot sit {-drop} px above its line; the header line is at window y {TITLE_Y - 8} (top 8), move the text down")
        self.drops[kind].setdefault(drop, set()).update("\0" if text is None else text)
        return f"{self.font}_{FONT_KEYS[kind]}{drop}".replace("-", "m")

    def files(self) -> dict[str, bytes | str]:
        out: dict[str, Any] = dict(self.pictures)
        folder = f"assets/{self.ns}/font/{self.name}"
        out[f"{folder}.json"] = dump({"providers": [{"type": "space", "advances": self.advances()}, *self.providers]})
        for drop, used in sorted(self.drops["body"].items()):
            out[f"{folder}_b{drop}.json".replace("-", "m")] = dump({"providers": vanilla_letters(drop, used)})
        for kind, top, space in (("pixel", art.FONT_BODY, 4), ("thick", pixel_font.ABOVE, 4), ("large", pixel_font.ABOVE * 2, 8)):
            if not self.drops[kind]:
                continue
            sheet, rows, height = pixel_sheet() if kind == "pixel" else cut_sheet(kind)
            file = self.picture(sheet)
            out.update(self.pictures)
            for drop in sorted(self.drops[kind]):
                out[f"{folder}_{FONT_KEYS[kind]}{drop}.json".replace("-", "m")] = dump({"providers": [
                    {"type": "space", "advances": {" ": space}},
                    {"type": "bitmap", "file": file, "height": height, "ascent": 7 + top - drop, "chars": rows}]})
        return out


def vanilla_letters(drop: int, used: set[str] = frozenset("\0")) -> list[dict]:
    """The default font moved down. It refers to the textures every client has, so nothing of the game is copied."""
    ascii_rows = ["\0" * 16] * 2 + ["".join(chr(c) for c in range(r, r + 16)).replace("\x7f", "\0").replace(" ", "\0") for r in range(32, 128, 16)] + ["\0" * 16] * 8
    tables = [("accented", 12, 10, ACCENTED.split("|")), ("ascii", 8, 7, ascii_rows), ("nonlatin_european", 8, 7, NONLATIN.split("|"))]
    out: list[dict] = [{"type": "space", "advances": {" ": 4}}]
    for name, height, ascent, rows in tables:                                   # each table costs memory per font: only what is needed
        if "\0" in used or used & (set("".join(rows)) - {"\0"}):
            out.append({"type": "bitmap", "file": f"minecraft:font/{name}.png", "height": height, "ascent": ascent - drop, "chars": rows})
    return [*out, {"type": "reference", "id": "minecraft:include/unifont"}]


# Order of the letters in the game's accented.png (75 rows of 16).
ACCENTED = (
    "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏ|ÐÑÒÓÔÕÖÙÚÛÜÝàáâã|äåæçìíîïñòóôõöùú|ûüýÿĀāĂăĄąĆćĈĉĊċ|ČčĎďĐđĒēĔĕĖėĘęĚě|ĜĝḠḡĞğĠġĢģĤĥĦħĨĩ|ĪīĬĭĮįİıĴĵĶķĹĺĻļ|ĽľĿŀŁłŃńŅņŇňŊŋŌō|ŎŏŐő"
    "ŒœŔŕŖŗŘřŚśŜŝ|ŞşŠšŢţŤťŦŧŨũŪūŬŭ|ŮůŰűŲųŴŵŶŷŸŹźŻżŽ|žǼǽǾǿȘșȚțΆΈΉΊΌΎΏ|ΐΪΫάέήίΰϊϋόύώЀЁЃ|ЇЌЍЎЙйѐёђѓїћќѝўџ|ҐґḂḃḊḋḞḟḢḣḰḱṀṁṖṗ|ṠṡṪṫẀẁẂẃẄẅỲỳèéêë|ŉǧǫЏḍḥṛṭ"
    "ẒỊịỌọỤụ№|ȇƔɣʃ⁇ǱǲǳǄǅǆǇǈǊǋǌ|ℹᵫꜲꜳꜴꜵꜶꜷꜸꜺꜼꜽꝎꝏꝠꝡ|ﬄﬆᚡᚵƠơƯưẮắẤấẾếốỚ|ớỨứẰằẦầỀềồỜờỪừẢả|ẲẳẨẩẺẻổỞỂểỈỉỎỏỔở|ỦủỬửỶỷẠạẶặẬậẸẹỆệ|ỘộỢợỰựỴỵỐƕẪẫỖỗữ☞|☜☮ẴẵẼẽỄễỒỠỡỮ"
    "ỸỹҘҙ|ҠҡҪҫǶ⚠⓪①②③④⑤⑥⑦⑧⑨|⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳ⒶⒷⒸⒹⒺ|ⒻⒼⒽⒾⒿⓀⓁⓂⓃⓄⓅⓆⓇⓈⓉⓊ|ⓋⓌⓍⓎⓏⓐⓑⓒⓓⓔⓕⓖⓗⓘⓙⓚ|ⓛⓜⓝⓞⓟⓠⓡⓢⓣⓤⓥⓦⓧⓨⓩ̧|ʂʐɶǍǎǞǟǺǻȂȃȦȧǠǡḀ|ḁȀȁḆḇḄḅᵬḈḉḐḑḒḓḎḏ|ḌᵭḔḕḖḗḘḙḜḝȨȩḚḛȄȅ"
    "|ȆᵮǴǵǦḦḧḨḩḪḫȞȟḤẖḮ|ḯȊȋǏǐȈȉḬḭǰȷǨǩḲḳḴ|ḵḺḻḼḽḶḷḸḹⱢḾḿṂṃᵯṄ|ṅṆṇṊṋǸǹṈṉᵰǬǭȬȭṌṍ|ṎṏṐṑṒṓȎȏȪȫǑǒȮȯȰȱ|ȌȍǪṔṕᵱȒȓṘṙṜṝṞṟȐȑ|ṚᵳᵲṤṥṦṧṢṣṨṩᵴṰṱṮṯ|ṬẗᵵṲṳṶṷṸṹṺṻǓǔǕǖǗ|ǘǙǚ"
    "ǛǜṴṵȔȕȖṾṿṼṽẆẇ|ẈẉẘẌẍẊẋȲȳẎẏẙẔẕẐẑ|ẓᵶǮǯẛꜾꜿǢǣᵺỻᴂᴔꭣȸʣ|ʥʤʩʪʫȹʨʦʧꭐꭑ₧Ỻאַאָƀ|ƂƃƇƈƊƋƌƓǤǥƗƖɩƘƙƝ|ƤƥɽƦƬƭƫƮȗƱƜƳƴƵƶƢ|ƣȢȣʭʮʯﬔﬕﬗﬖﬓӐӑӒӓӶ|ӷҔҕӖӗҼҽҾҿӚӛӜӝӁӂӞ|ӟӢӣӤӥӦӧ"
    "ӪӫӰӱӮӯӲӳӴ|ӵӸӹӬӭѶѷӔӺԂꚂꚀꚈԪԬꚄ|ԄԐӠԆҊӃҞҜԞԚӅԮԒԠԈԔ|ӍӉԨӇҤԢԊҨԤҦҎԖԌꚐҬꚊ|ꚌԎҲӼӾԦꚔҴꚎҶӋҸꚒꚖꚆҌ|ԘԜӕӻԃꚃꚁꚉԫԭꚅԅԑӡԇҋ|ӄҟҝԟԛӆԯԓԡԉԕӎӊԩӈҥ|ԣԋҩԥҧҏԗԍꚑҭꚋꚍԏҳӽӿ|ԧꚕҵꚏҷӌҹꚓꚗꚇҍ"
    "ԙԝἈἀἉ|ἁἊἂἋἃἌἄἍἅἎἆἏἇᾺὰᾸ|ᾰᾹᾱΆάᾈᾀᾉᾁᾊᾂᾋᾃᾌᾄᾍ|ᾅᾎᾆᾏᾇᾼᾴᾶᾷᾲᾳἘἐἙἑἚ|ἒἛἓἜἔἝἕῈΈὲέἨἠῊὴἩ|ἡἪἢἫἣἬἤἭἥἮἦἯἧᾘᾐᾙ|ᾑᾚᾒᾛᾓᾜᾔᾝᾕᾞᾖᾟᾗΉήῌ|ῃῂῄῆῇῚὶΊίἸἰἹἱἺἲἻ|ἳἼἴἽἵἾἶἿἷῘῐῙῑῒΐ"
    "ῖ|ῗῸὸΌόὈὀὉὁὊὂὋὃὌὄὍ|ὅῬῤῥῪὺΎύὙὑὛὓὝὕὟὗ|ῨῠῩῡϓϔῢΰῧὐὒὔῦὖῺὼ|ΏώὨὠὩὡὪὢὫὣὬὤὭὥὮὦ|Ὧὧᾨᾠᾩᾡᾪᾢᾫᾣᾬᾤᾭᾥᾮᾦ|ᾯᾧῼῳῲῴῶῷ☯☐☑☒ƍƺⱾȿ|ⱿɀᶀꟄꞔᶁᶂᶃꞕᶄᶅᶆᶇᶈᶉᶊ|ᶋᶌᶍꟆᶎᶏᶐᶒᶓᶔᶕᶖᶗᶘᶙᶚ|ẚ⅒"
    "⅘₨₯\0\0\0\0\0\0\0\0\0\0\0")


# Order of the letters in the game's nonlatin_european.png (Greek, Cyrillic and others).
NONLATIN = (
    "¡‰\u00ad·₴≠¿×ØÞһðøþΑΒ|ΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣ|ΤΥΦΧΨΩαβγδεζηθικ|λμνξοπρςστυφχψωЂ|ЅІЈЉЊЋАБВГДЕЖЗИК|ЛМНОПРСТУФХЦЧШЩЪ|ЫЬЭЮЯабвгдежзикл|мнопрс"
    "туфхцчшщъы|ьэюяєѕіјљњ–—‘’“”|„…⁊←↑→↓⇄＋ƏəɛɪҮүӨ|өʻˌ;ĸẞß₽€ѢѣѴѵӀѲѳ|⁰¹³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁱ™|ʔʕ⧈⚔☠ҚқҒғҰұӘәҖҗҢ|ңҺ\u05d0\u05d1\u05d2\u05d3\u05d4"
    "\u05d5\u05d6\u05d7\u05d8\u05d9\u05db\u05dc\u05de\u05dd|\u05e0\u05df\u05e1\u05e2\u05e4\u05e3\u05e6\u05e5\u05e7\u05e8¢¤¥©®µ|¶¼½¾·‐‚†"
    "‡•‱′″‴‵‶|‷‹›※‼‽⁂⁈⁉⁋⁎⁏⁑⁒⁗℗|−∓∞☀☁☈Є☲☵☽♀♂⚥♠♣♥|♦♩♪♫♬♭♮♯⚀⚁⚂⚃⚄⚅ʬ⚡|⛏✔❄❌❤⭐⸘⸮⸵⸸⹁⹋⥝ᘔƐ\u07c8|ϛㄥⱯᗺƆᗡƎℲ⅁ꞰꞀԀꝹᴚ⟘∩|Ʌ⅄ɐɔǝɟᵷɥᴉɾʞꞁɯɹʇʌ|ʍʎԱԲԳԴԶԷԹԺԻԼԽԾ"
    "ԿՀ|ՁՂՃՄՅՆՇՈՉՋՌՍՎՏՐՑ|ՒՓՔՕՖՙաբգդեզէըթժ|իլխծկհձղճմյնշոչպ|ջռսվտրցւփքօֆև\u05e9\u05eaԸ|՚՛՜՝՞՟ՠֈ֏¯ſƷʒǷƿȜ|ȝȤȥ˙Ꝛꝛ‑⅋⏏⏩⏪⏭⏮⏯⏴⏵|⏶⏷⏸⏹⏺⏻⏼⏽⭘▲▶▼◀●◦"
    "◘|⚓⛨ĲĳǉꜨꜩꜹꜻﬀﬁﬂﬃﬅ�Ե|Պᚠᚢᚣᚤᚥᚦᚧᚨᚩᚪᚫᚬᚭᚮᚯ|ᚰᚱᚲᚳᚴᚶᚷᚸᚹᚺᚻᚼᚽᚾᚿᛀ|ᛁᛂᛃᛄᛅᛆᛇᛈᛉᛊᛋᛌᛍᛎᛏᛐ|ᛑᛒᛓᛔᛕᛖᛗᛘᛙᛚᛛᛜᛝᛞᛟᛠ|ᛡᛢᛣᛤᛥᛦᛧᛨᛩᛪ᛫᛬᛭ᛮᛯᛰ|ᛱᛲᛳᛴᛵᛶᛷᛸ☺☻¦☹\u05da\u05f3"
    "\u05f4\u05f0|\u05f1\u05f2\u05be\u05c3\u05c6´¨ᴀʙᴄᴅᴇꜰɢʜᴊ|ᴋʟᴍɴᴏᴘꞯʀꜱᴛᴜᴠᴡʏᴢ§|ɱɳɲʈɖɡʡɕʑɸʝʢɻʁɦʋ|ɰɬɮʘǀǃǂǁɓɗᶑʄɠʛɧɫ|ɨʉʊɘɵɤɜɞɑɒɚɝƁƉƑƩ|ƲႠႡႢႣႤႥ"
    "ႦႧႨႩႪႫႬႭႮ|ႯႰႱႲႳႴႵႶႷႸႹႺႻႼႽႾ|ႿჀჁჂჃჄჅჇჍაბგდევზ|თიკლმნოპჟრსტუფქღ|ყშჩცძწჭხჯჰჱჲჳჴჵჶ|ჷჸჹჺ჻ჼჽჾჿתּשׂפֿפּכּײַיִ|וֹוּבֿבּꜧꜦɺⱱʠʗʖɭɷɿʅʆ|ʓʚ₪₾֊ⴀⴁⴂⴃⴄⴅⴆⴡⴇⴈⴉ|ⴊ"
    "ⴋⴌⴢⴍⴎⴏⴐⴑⴒⴣⴓⴔⴕⴖⴗ|ⴘⴙⴚⴛⴜⴝⴞⴤⴟⴠⴥ⅛⅜⅝⅞⅓|⅔✉☂☔☄⛄☃⌛⌚⚐✎❣♤♧♡♢|⛈☰☱☳☴☶☷↔⇒⇏⇔⇵∀∃∄∉|∋∌⊂⊃⊄⊅∧∨⊻⊼⊽∥≢⋆∑⊤|⊥⊢⊨≔∁∴∵∛∜∂⋃⊆⊇□△▷|▽◁◆◇○◎☆★✘₀₁₂₃₄₅₆|₇₈₉₊₋₌₍₎∫∮∝⌀"
    "⌂⌘〒ɼ|ƄƅẟȽƚƛȠƞƟƧƨƪƸƹƻƼ|ƽƾȡȴȵȶȺⱥȻȼɆɇȾⱦɁɂ|ɃɄɈɉɊɋɌɍɎɏẜẝỼỽỾỿ|Ꞩꞩ𐌰𐌱𐌲𐌳𐌴𐌵𐌶𐌷𐌸𐌹𐌺𐌻𐌼𐌽|𐌾𐌿𐍀𐍁𐍂𐍃𐍄𐍅𐍆𐍇𐍈𐍉𐍊🌧🔥🌊|⅐⅑⅕⅖⅗⅙⅚⅟↉🗡🏹🪓🔱🎣🧪⚗|⯪⯫Ɑ🛡✂🍖🪣🔔⏳⚑₠₡₢₣₤₥|₦₩₫₭₮₰"
    "₱₲₳₵₶₷₸₹₺₻|₼₿\0\0\0\0\0\0\0\0\0\0\0\0\0\0")


def pixel_sheet() -> tuple[Image.Image, list[str], int]:
    chars, columns = "".join(dict.fromkeys(art.CHARSET)), 16
    cells = {c: art.letter(c)[1] for c in chars}
    width = max(x for points in cells.values() for x, _ in points) + 1
    rows = [chars[i:i + columns].ljust(columns, "\0") for i in range(0, len(chars), columns)]
    height = art.FONT_ROWS + 6                                               # room for text above its line: ascent <= height
    sheet = Image.new("RGBA", (width * columns, height * len(rows)))
    for i, char in enumerate(chars):
        for x, y in cells[char]:
            if y < art.FONT_ROWS:
                sheet.putpixel((i % columns * width + x, i // columns * height + y), (255, 255, 255, 255))
    return sheet, rows, height


def cut_sheet(kind: str) -> tuple[Image.Image, list[str], int]:
    """The thick or large letters of pixel_font.py; between large ones stay 2 px."""
    chars, columns, cut = pixel_font.charset(), 16, CUTS[kind]
    k = pixel_font.scale(cut)
    width = max(pixel_font.glyph(c, cut)[0] for c in chars) + k
    rows = [chars[i:i + columns].ljust(columns, "\0") for i in range(0, len(chars), columns)]
    height = k * (pixel_font.ABOVE + pixel_font.CAP + pixel_font.BELOW + 1) + 6    # room for text above its line, see pixel_sheet
    sheet = Image.new("RGBA", (width * columns, height * len(rows)))
    for i, char in enumerate(chars):
        left, top = i % columns * width, i // columns * height
        wide, points = pixel_font.glyph(char, cut)
        sheet.putpixel((left + wide + k - 2, top), (255, 255, 255, 1))         # counts for the width and is not drawn: the game adds one px only
        for x, y in points:
            sheet.putpixel((left + x, top + k * pixel_font.ABOVE + y), (255, 255, 255, 255))
    return sheet, rows, height


def measure(text: str, font: str = "body", bold: bool = False) -> int:
    """Width in GUI pixels including the gap after the last letter."""
    total = 0
    for char in text:
        if font in CUTS:
            k = pixel_font.scale(CUTS[font])
            total += 4 * k if char == " " else pixel_font.glyph(char, CUTS[font])[0] + k
        elif font == "pixel":
            if char == " ":
                total += 4
            else:
                try:
                    total += max(x for x, _ in art.letter(char)[1]) + 2
                except ValueError as error:
                    raise SpecError(f"the pixel font has no {char!r}; use font body for this text") from error
        else:
            total += vanilla_width(char) or 9
        total += bold
    return total


PIXEL = set(art.CHARSET) | {" "}
LARGE = set(pixel_font.charset()) | {" "}


LEADING = {"body": 10, "pixel": 10, "thick": 10, "large": 20}                              # from one line to the next


LOWEST = {"pixel": -9, "thick": -9, "large": -18}                              # how far letters can stand above their text line; the vanilla ones cannot


def usable(font: str, *texts: str) -> str:
    """The heading font covers Latin with Vietnamese. Anything else falls back to the vanilla letters, which cover every language."""
    known = {"pixel": PIXEL, "large": LARGE, "thick": LARGE}.get(font)
    return "body" if known and any(set(text) - known - {"\n"} for text in texts) else font


def ink(text: str, font: str) -> tuple[int, int]:
    """First and last row of the drawn letters, counted from the top of the capitals."""
    if font in CUTS:
        rows = [y for c in text if c != " " for _, y in pixel_font.glyph(c, CUTS[font])[1]]
    elif font == "pixel":
        rows = [y - art.FONT_BODY for c in text if c != " " for _, y in art.letter(c)[1]]
    else:                                                                      # the letters of the game are not here: accents stand 3 rows above, tails 1 below
        rows = [-3 if any(unicodedata.normalize("NFD", c)[1:] for c in text) else 0, 7 if set(text) & set("gjpqy,;") else 6]
    return min(rows, default=0), max(rows, default=0)


def fixed_height(text: str) -> bool:
    """Chinese, Japanese, Korean and other letters of the Unicode font cannot be moved up or down inside their line."""
    return any(vanilla_width(char) is None and char not in "\u200b" for char in text)


def wrap(text: str, width: int, font: str = "body", bold: bool = False) -> list[str]:
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split(" "):
            trial = f"{line} {word}" if line else word
            if line and measure(trial, font, bold) - 1 > width:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
    return lines


# ---- runs of text ----------------------------------------------------------------------------
class Run(dict):
    """One styled piece of text. `tag` marks pieces that a function changes later; they are never merged."""

    def __init__(self, component: dict, tag: tuple | None = None):
        super().__init__(component)
        self.tag = tag


class Cursor:
    """Writes runs while keeping track of the pen position, in pixels from the start of the line."""

    def __init__(self, glyphs: Glyphs):
        self.glyphs, self.x, self.runs = glyphs, 0, []

    def add(self, text: str, tag: tuple | None = None, **style) -> None:
        style = {k: v for k, v in style.items() if v is not None}
        if self.runs and tag is None and self.runs[-1].tag is None and {k: v for k, v in self.runs[-1].items() if k != "text"} == style:
            self.runs[-1]["text"] += text
        elif text or tag:
            self.runs.append(Run({"text": text, **style}, tag))

    def move(self, x: int) -> None:
        if x != self.x:
            self.add(self.glyphs.space(x - self.x), font=self.glyphs.font, shadow_color=0)
            self.x = x

    def image(self, image: Image.Image, x: int, top: int, **style) -> None:
        for i in range(0, image.width, 256):
            for j in range(0, image.height, 256):
                part = image.crop((i, j, min(i + 256, image.width), min(j + 256, image.height)))
                if part.getchannel("A").getbbox():
                    char, advance = self.glyphs.glyph(part, top + j)
                    self.move(x + i)
                    self.add(char, font=self.glyphs.font, shadow_color=0, color="#FFFFFF", **style)
                    self.x += advance

    def text(self, text: str, x: int, drop: int, look: dict, tag: tuple | None = None, **style) -> None:
        if drop and fixed_height(text):
            self.glyphs.warn(f"{text!r}: Chinese, Japanese and Korean letters stay on their 9 px line, here {drop} px too high; use `text` elements inside the page")
        self.move(x)
        self.add(text, tag, font=self.glyphs.letters(look["font"], drop, None if tag and tag[0] == "live" else text), color=look["color"], shadow_color=look["shadow"], bold=look["bold"] or None, **style)
        self.x += measure(text, look["font"], look["bold"])


def component(runs: list[Run]) -> dict:
    return {"text": "", "extra": [dict(r) for r in runs] or [{"text": ""}]}


def either(skin: dict, plain: Any) -> dict:
    """Skinned text for players with the pack, plain text for everybody else."""
    return {"translate": KEY, "fallback": "%2$s", "with": [skin, plain if isinstance(plain, dict) else {"text": str(plain)}]}


def dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=1) + "\n"


def compact(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


# ---- result ----------------------------------------------------------------------------------
@dataclass
class Result:
    data: dict[str, Any] = field(default_factory=dict)      # datapack files
    assets: dict[str, Any] = field(default_factory=dict)    # resource pack files
    paper: dict[str, Any] = field(default_factory=dict)     # dialogs for plugins
    dialogs: dict[str, dict] = field(default_factory=dict)  # "en/shop" -> dialog, also for pages kept in storage
    notes: list[str] = field(default_factory=list)
    codes: dict[str, int] = field(default_factory=dict)     # trigger codes
    samples: dict[str, dict] = field(default_factory=dict)  # dialogs with example values, for previews

    def write(self, out: Path, zips: str | None = None) -> None:
        """Replaces the files of the last build. Files that somebody else put into the folders stay."""
        listing = out / ".dialog-kit-files.json"
        for old in json.loads(listing.read_text(encoding="utf-8")) if listing.is_file() else []:
            if ".." not in Path(old).parts and not Path(old).is_absolute():
                (out / old).unlink(missing_ok=True)
        out.mkdir(parents=True, exist_ok=True)
        parts = (("datapack", self.data), ("resourcepack", self.assets), ("paper", self.paper))
        listing.write_text(json.dumps(sorted(f"{name}/{path}" for name, files in parts for path in files)), encoding="utf-8")
        for name, files in parts:
            for path, body in files.items():
                file = out / name / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(body if isinstance(body, bytes) else body.encode("utf-8"))
            if zips and name != "paper":
                write_zip(out / f"{zips}-{name}.zip", files)


def write_zip(path: Path, files: dict[str, Any]) -> None:
    """Same input, same bytes."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            archive.writestr(info, files[name])


def merge(*parts: dict[str, Any]) -> dict[str, Any]:
    """Join file sets. Function and dialog tags, language files and fonts are combined, other files must not collide."""
    out: dict[str, Any] = {}
    for part in parts:
        for path, body in part.items():
            if path in out and out[path] != body:
                try:
                    old, new = json.loads(out[path]), json.loads(body)
                except ValueError as error:
                    raise SpecError(f"two different files called {path}") from error
                if "/tags/" in path:
                    old["values"] += [v for v in new["values"] if v not in old["values"]]
                elif "/lang/" in path:
                    old.update(new)
                elif "/font/" in path:
                    old["providers"] += [p for p in new["providers"] if p not in old["providers"]]
                elif path != "pack.mcmeta":
                    raise SpecError(f"two different files called {path}")
                body = dump(old)
            out[path] = body
    return out


# ---- painting --------------------------------------------------------------------------------
OTHER_NAMES = {"close": "cross", "exit": "door", "cancel": "cross", "ok": "check", "yes": "check", "no": "cross", "money": "coin", "back": "left", "next": "right", "settings": "gear", "clothes": "shirt", "warp": "compass", "health": "heart"}


def unknown_icon(name: str) -> str:
    near = [OTHER_NAMES[name]] if OTHER_NAMES.get(name) in icons.names() else difflib.get_close_matches(name, icons.names(), 3, .55)
    return f"there is no icon {name!r}" + (f"; did you mean {' or '.join(near)}?" if near else "") + f" All icons: {', '.join(icons.names())}"


def known_icon(name: Any) -> str:
    if name not in icons.names():
        raise ValueError(unknown_icon(str(name)))
    return name


class Painter:
    """Turns art elements into pictures. Everything comes from pack_art or from the user's own PNG files."""

    def __init__(self, base: Path, theme: Any, style: dict | None = None, body: str = "page"):
        self.base, self.theme, self.style, self.body, self.items = base, theme, style or styles.style(None), body, None   # items: name of an item of the pack -> its picture

    def paint(self, e: dict, where: str) -> Image.Image:
        kind, look = e["type"], e.get("theme", self.theme)
        w, h = e.get("w"), e.get("h")
        try:
            own = {k: e["studs"] for k in ("studs",) if k in e}
            style = styles.style(e["style"]) if "style" in e else self.style
            style = {**style, **own}
            if kind == "panel":
                return styles.window(w, h, look, style, e.get("body", "page"))
            if kind == "card":
                return self.card(w, h, look, self.face(e)) if style["card"] == "fantasy" else styles.card(w, h, look, style, self.face(e))
            if kind == "title":                                                  # a word in the big letters of the header
                return icons.title(e["text"], e.get("ramp", "gold"), 1, e.get("scale", 1)).image()
            if kind == "tabs":
                return self.tabs(e, w, h or 20, look, style)
            if kind == "ribbon":
                if style["ribbon"] == "swallow":
                    return art.ribbon(w, look).image()
                flat = {**style, "ribbon": "tab" if style["ribbon"] == "tab" else "flat"}
                return styles.header(w + 60, w - (30 if flat["ribbon"] == "tab" else 24), look, flat, "deep")["image"]
            if kind == "plate":
                return styles.button(w, h, look, style, e.get("state", "normal"), e.get("ramp"))
            if kind == "slot" and styles.material(style["frame"]):
                return frames.slot(look, styles.material(style["frame"]), e.get("state", "normal"), e.get("w", 18), e.get("body", self.body)).image()
            if kind == "slot":
                return art.slot(look, e.get("state", "normal"), e.get("w", 18), e.get("body", "page")).image()
            if kind == "icon":
                known_icon(e["icon"])
                if e.get("size", 9) not in (9, 24):
                    raise ValueError("icon size is 9 (small) or 24 (big)")
                icon = (icons.big if e.get("size", 9) == 24 else icons.medium)(e["icon"], *e.get("ramps", [])).image()
                return self.scaled(icon, e.get("scale", 1))
            if kind == "bar" and styles.material(style["frame"]) and w >= 16 and (h or 8) >= 6:
                return frames.bar(w, h or 8, e.get("value", 1), look, styles.material(style["frame"]), e.get("ramp", "leaf"), e.get("ticks", 0)).image()
            if kind == "bar":
                return art.bar(w, h or 8, e.get("value", 1), e.get("ramp", "leaf"), look, e.get("ticks", 0)).image()
            if kind == "line":
                return self.line(w, look) if style["frame"] == "fantasy" else styles.divider(w, look, style)
            if kind == "bubble":
                body = e.get("body", "page" if style["bubble"] == "speech" else self.body)
                return self.bubble(w, h, look, e.get("tail", "left")) if style["bubble"] == "speech" and body == "page" else styles.bubble(w, h, look, style, e.get("tail", "left"), body)
            if kind == "map":
                return art.land_map(w, h, look=look, **e.get("options", {})).image()
            if kind == "image":
                return self.scaled(self.load(e["image"]), e.get("scale", 1))
        except (TypeError, KeyError) as error:
            raise SpecError(f"{where}: a {kind} needs another field ({error})") from error
        except (OSError, ValueError) as error:
            raise SpecError(f"{where}: {error}") from error
        raise SpecError(f"{where}: unknown element type {kind!r}")

    def tabs(self, e: dict, w: int, h: int, look: Any, style: dict) -> Image.Image:
        """A row of riders; the chosen one is open below. The page expands the element, so this draws the art only."""
        family, row = styles.material(style["frame"]) or frames.for_theme(look), Image.new("RGBA", (w, h))
        each = w // len(e["tabs"])
        for i, entry in enumerate(e["tabs"]):
            on = i == e.get("chosen", 0)
            row.alpha_composite(frames.tab(each - 1, h, look, family, on, self.body).image(), (i * each, 0))
            if entry.get("icon"):
                row.alpha_composite(icons.medium(entry["icon"]).image(), (i * each + (6 if entry.get("label") else (each - 11) // 2), h // 2 - (5 if on else 4)))
        return row

    def face(self, e: dict) -> str:
        """Cards on a dark window are dark unless they say otherwise."""
        return e.get("look", "deep" if self.body == "deep" else "page")

    def load(self, source: Any) -> Image.Image:
        if isinstance(source, Image.Image):
            return source.convert("RGBA")
        if isinstance(source, art.Sprite):
            return source.image()
        if isinstance(source, str) and source.startswith("item:") and self.items:
            return self.items(source[5:])
        if isinstance(source, str) and not (self.base / source).is_file():
            raise SpecError(f"there is no picture {source!r} in {self.base}" + ("" if "." in source or "/" in source else f", and {unknown_icon(source)}"))
        return Image.open(self.base / source).convert("RGBA")

    @staticmethod
    def scaled(image: Image.Image, scale: int) -> Image.Image:
        return image if scale == 1 else image.resize((image.width * scale, image.height * scale), Image.NEAREST)

    @staticmethod
    def card(w: int, h: int, look: Any, style: str) -> Image.Image:
        """A raised tile on the page. style: page, deep, accent, chosen, locked."""
        t, s = art.theme(look), art.Sprite(w, h)
        face = {"page": (t.page, 5), "deep": (t.deep, t.deep_level), "accent": (t.accent, 2), "chosen": (t.page, 5), "locked": ("ink", 2)}.get(style)
        if face is None:
            raise ValueError(f"unknown card look {style!r}; use page, deep, accent, chosen or locked")
        rim = {"page": ("paper", 1), "locked": ("ink", 1), "chosen": ("gold", 1)}.get(style, ("ink", 0))
        for y in range(h):
            for x in range(w):
                d, corner = min(x, y, w - 1 - x, h - 1 - y), min(x, w - 1 - x) + min(y, h - 1 - y)
                if corner < 2:
                    continue
                name, level = face
                if d == 0 or corner == 2:
                    name, level = rim
                elif d == 1 and style == "chosen":
                    name, level = "gold", 4 if y == 1 or x == 1 else 3
                elif d == 1:
                    level = min(5, level + 1) if y == 1 or x == 1 else max(0, level - (2 if style == "page" else 1))
                s.set(x, y, name, level)
        return s.image()

    @staticmethod
    def line(w: int, look: Any) -> Image.Image:
        t, s = art.theme(look), art.Sprite(w, 5)
        for x in range(w):
            if abs(x - w // 2) > 4:
                s.set(x, 2, t.accent, 2 if 6 < min(x, w - 1 - x) else 3)
        s.text(["..4..", ".432.", "43321", ".321.", "..1.."], w // 2 - 2, 0, [t.accent])
        for x in (0, w - 1):
            s.set(x, 1, t.accent, 3), s.set(x, 3, t.accent, 2)
        return s.image()

    @staticmethod
    def bubble(w: int, h: int, look: Any, tail: str) -> Image.Image:
        """Speech bubble; the 7 px tail is part of the width (left, right) or absent (none)."""
        t = art.theme(look)
        pad = 7 if tail in ("left", "right") else 0
        inner, s = w - pad, art.Sprite(w, h)
        for y in range(h):
            for x in range(inner):
                d, corner = min(x, y, inner - 1 - x, h - 1 - y), min(x, inner - 1 - x) + min(y, h - 1 - y)
                if corner < 3:
                    continue
                edge = d == 0 or corner == 3
                s.set(x + (pad if tail == "left" else 0), y, *(("ink", 0) if edge else (t.accent, 3 if y == 1 or x == 1 else 2) if d == 1 or corner == 4 else (t.page, 5)))
        if pad:
            for i in range(7):
                for j in range(-i, i + 1):
                    x, y = (i, 16 + j) if tail == "left" else (w - 1 - i, 16 + j)
                    s.set(x, y, *(("ink", 0) if abs(j) == i else (t.accent, 3 if j < 0 else 2) if abs(j) >= i - 1 else (t.page, 5)))
            for j in range(-4, 5):
                for i in (7, 8):
                    s.set(i if tail == "left" else w - 1 - i, 16 + j, t.page, 5)
        return s.image()


def hotspot(w: int, h: int) -> Image.Image:
    """Invisible but clickable: alpha 1 counts for the width and is discarded when drawn."""
    image = Image.new("RGBA", (w, h))
    image.putpixel((w - 1, 0), (255, 255, 255, 1))
    return image


NEEDS = {"map": ("w", "h"), "panel": ("w", "h"), "card": ("w", "h"), "ribbon": ("w",), "plate": ("w", "h"), "icon": ("icon",), "bar": ("w",), "line": ("w",), "bubble": ("w", "h"), "image": ("image",), "title": ("text",), "tabs": ("tabs", "w"), "player": (),
         "hotspot": ("w", "h", "click"), "text": ("text",), "state": ("states",), "typed": ("text", "w"), "item": ("frames",), "portrait": ("character",)}
ART = {"map", "title", "tabs", "panel", "card", "ribbon", "plate", "slot", "icon", "bar", "line", "bubble", "image"}


# ---- what lies where ---------------------------------------------------------------------------
GROUNDS = {"card": 2, "panel": 4, "bubble": 2, "plate": 2}                      # things that carry text, and the width of their rim


def boxes(page: "Page", elements: list[dict], dx: int = 0, dy: int = 0, path: str = "", group: str = "") -> list[dict]:
    """Every element with the pixels it covers, in window coordinates: texts by their drawn letters, live numbers with six digits."""
    out = []
    for i, e in enumerate(elements):
        kind, here = e.get("type"), f"{path}elements[{i}]"
        x, y, w, h = e.get("x", 0) + dx, e.get("y", 0) + dy, e.get("w", 0), e.get("h", 0)
        record = {"e": e, "path": here, "group": group or here, "kind": "thing", "dx": dx, "dy": dy}
        if kind in ("text", "live", "typed"):
            if kind == "live":
                number = str(e.get("preview", "")) if "score" not in e else max(str(e.get("preview", "")), "888888", key=len)
                text = f"{page.tr(e.get('prefix', ''))}{number}{page.tr(e.get('suffix', ''))}"
            else:
                text = page.tr(e["text"])
            if not isinstance(text, str) or not text.strip():
                continue
            font, bold = usable(page.font_of(e), text), e.get("bold", False)
            lines = wrap(text, w, font, bold) if w and kind != "live" else text.split("\n")
            wide, step = max(measure(line, font, bold) for line in lines) - 1, e.get("leading", LEADING[font])
            align = "middle" if kind == "live" else e.get("align", "left") if w else "left"
            left = x + {"left": 0, "middle": -wide // 2, "center": (w - wide) // 2, "right": w - wide}[align]
            box = [left, y + ink(lines[0], font)[0], left + wide, y + (len(lines) - 1) * step + ink(lines[-1], font)[1] + 1]
            out.append({**record, "kind": "text", "text": text, "lines": len(lines), "box": box})
        elif kind == "title" and icons.can_write(e.get("text", "")):
            k = e.get("scale", 1)
            out.append({**record, "kind": "text", "text": e["text"], "lines": 1, "box": [x, y + 9 * k, x + icons.title_width(e["text"]) * k, y + 19 * k]})
        elif kind == "state":
            for n, state in enumerate(e.get("states", [])):
                out += boxes(page, state.get("elements", []), x, y, f"{here}.states[{n}].", here)
            continue
        elif kind in GROUNDS and w and h:
            tail = 7 if kind == "bubble" and e.get("tail", "left") == "left" else 0
            out.append({**record, "kind": "ground", "rim": GROUNDS[kind], "box": [x + tail, y, x + w - (7 if kind == "bubble" and e.get("tail") == "right" else 0), y + h]})
        elif kind == "icon":
            size = e.get("size", 9) * e.get("scale", 1)
            out.append({**record, "box": [x, y, x + size + (2 if size == 9 else 0), y + size + (2 if size == 9 else 0)]})
        elif kind == "bar":
            out.append({**record, "box": [x, y, x + w, y + (h or 8)]})
        elif kind in ("portrait", "player", "slot"):
            size = {"portrait": 64, "player": e.get("size", 48)}.get(kind, w or 18)
            out.append({**record, "box": [x, y, x + size, y + size]})
        elif kind == "tabs":
            out.append({**record, "box": [x, y, x + w, y + (h or 20)]})
        elif kind == "image":
            size = page.paint.load(e["image"]).size
            if max(size) <= 48:                                                 # larger ones are backgrounds
                out.append({**record, "box": [x, y, x + size[0] * e.get("scale", 1), y + size[1] * e.get("scale", 1)]})
        if e.get("elements") and kind != "state":
            out += boxes(page, e["elements"], x, y, f"{here}.", group)
    if not path and page.kind == "multi_action" and page.spec.get("buttons"):   # the rows of buttons at the lower edge
        many = page.spec["buttons"]
        rows = -(-len(many) // page.spec.get("columns", min(2, len(many))))
        top = page.spec.get("rows_at", page.h - page.spec.get("margin", 10) - 22 * rows)
        out.append({"e": {"type": "button"}, "path": "the buttons", "group": "buttons", "kind": "thing", "box": [0, top, page.w, top + 22 * rows]})
    return out


def around(ground: dict, box: list[int]) -> bool:
    x, y, g = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, ground["box"]
    return g[0] <= x <= g[2] and g[1] <= y <= g[3]


def ground_of(page: "Page", record: dict, records: list[dict]) -> dict:
    """The smallest card, bubble or window that carries a text."""
    under = [g for g in records if g["kind"] == "ground" and around(g, record["box"])]
    window = {"path": "the window", "rim": styles.INSET.get(page.shape["frame"], 4), "box": [0, 0, page.w, page.h]}
    return min(under, key=lambda g: (g["box"][2] - g["box"][0]) * (g["box"][3] - g["box"][1]), default=window)


def touch(a: list[int], b: list[int], gap: int = 0) -> bool:
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


def problems(page: "Page", elements: list[dict]) -> list[str]:
    """Texts that cover each other, lie on a picture or cross the edge of their card. In this language, with these words."""
    records, out = boxes(page, elements), {}
    texts = [r for r in records if r["kind"] == "text"]
    for n, t in enumerate(texts):
        short = t["text"] if len(t["text"]) < 40 else t["text"][:37] + "..."
        for other in [*texts[n + 1:], *(r for r in records if r["kind"] == "thing" or r["kind"] == "ground" and not around(r, t["box"]))]:
            if t["group"] == other["group"] and "states" in t["path"]:
                continue
            if touch(t["box"], other["box"]):
                what = repr(other["text"][:40]) if other["kind"] == "text" else f"the {other['e']['type']}"
                out.setdefault((t["group"], other["group"], t["text"]), f"{t['path']}: {short!r} (x {t['box'][0]} to {t['box'][2]}, y {t['box'][1]} to {t['box'][3]}) covers {what} of {other['path']} (x {other['box'][0]} to {other['box'][2]}, y {other['box'][1]} to {other['box'][3]})")
        g = ground_of(page, t, records)
        rim, (x0, y0, x1, y1), (a, b, c, d) = g["rim"], g["box"], t["box"]
        over = max(x0 + rim - a, y0 + rim - b, c - x1 + rim, d - y1 + rim)
        if over > 0:
            out.setdefault((t["group"], g["path"], t["text"]), f"{t['path']}: {short!r} runs {over} px into the edge of {g['path']}")
    return list(out.values())                                                   # one line for all looks of a state


def enlarge(page: "Page", elements: list[dict]) -> list[dict]:
    """`text_size` large: texts get the large letters where these touch nothing, and thick ones where they do. Texts of one kind, such as
    the names on a row of cards, change together or not at all. A text that names a size or is bold already stays as it is."""
    new = copy.deepcopy(elements)
    records, kinds = boxes(page, new), {}
    for t in records:
        e = t["e"]
        if t["kind"] == "text" and e["type"] in ("text", "live", "typed") and not {"size", "scale", "bold", "effect"} & set(e) and e.get("font") not in CUTS and usable("large", t["text"]) == "large":
            kinds.setdefault((re.sub(r"\d+", "", t["path"]), e["type"], e.get("font"), e.get("w"), e.get("color")), []).append(t)
    for key, group in list(kinds.items()):                                      # two lines of the page itself are not a list
        if len(group) == 2 and "." not in group[0]["path"]:
            kinds[key], kinds[(*key, 2)] = group[:1], group[1:]

    def fits(t: dict, change: dict, gap: int, new_ones: dict) -> dict | None:
        """The text with this change, when it stays clear of everything else."""
        e, g = t["e"], ground_of(page, t, records)
        got = boxes(page, [{**e, **change}], t["dx"], t["dy"], "x.")[0]
        rim, (x0, y0, x1, y1), (a, b, c, d) = g["rim"] + 2, g["box"], got["box"]
        room = e.get("w") if e["type"] != "live" else None
        if min(a - x0, b - y0, x1 - c, y1 - d) < rim or room and c - a > room or e.get("h") and d - b > e["h"] or "size" not in change and got["lines"] > t["lines"] + 1:
            return None
        for r in records:
            if r is t or r["group"] == t["group"] and "states" in t["path"] or r["kind"] == "ground" and around(r, t["box"]):
                continue
            if touch(got["box"], new_ones.get(id(r), r)["box"], gap):
                return None
        return got
    for group in kinds.values():
        for change, gap in (({"size": "large", "up": 3}, 2), ({"size": "large", "up": 0}, 2), ({"size": "large", "up": 6}, 2), ({"font": "thick"}, 1)):
            done: dict[int, dict] = {}
            changes = []
            for t in group:
                own = {**{k: v for k, v in change.items() if k != "up"}, **({"y": t["e"].get("y", 0) - change["up"]} if change.get("up") else {})}
                got = None if change.get("up") and t["e"]["type"] != "text" else fits(t, own, gap, done)      # live and typed text cannot stand higher
                if got is None:
                    break
                done[id(t)] = got
                changes.append((t, own, got))
            if len(changes) == len(group):
                for t, own, got in changes:
                    t["e"].update(own)
                    t["box"], t["lines"] = got["box"], got["lines"]
                break
    return new


# ---- one page in one language ----------------------------------------------------------------
class Page:
    def __init__(self, kit: "Kit", name: str, spec: dict, lang: str):
        self.kit, self.name, self.spec, self.lang = kit, name, spec, lang
        try:
            wanted = spec.get("theme", kit.spec.get("theme"))
            self.shape = styles.style(spec.get("style", kit.spec.get("style")), wanted)
        except (ValueError, TypeError, KeyError) as error:
            raise SpecError(f"{self.at()}: {error}") from error
        self.theme = wanted if wanted is not None else self.shape["theme"]
        try:
            self.look = art.theme(self.theme)
        except (ValueError, TypeError, KeyError) as error:
            raise SpecError(f"{self.at()}: {error}") from error
        size = spec.get("size", [300, 226])
        self.w, self.h, self.top = even(size[0]), int(size[1]), spec.get("top", 8)
        self.window = spec.get("window", self.shape["window"])
        if self.window not in ("page", "deep", "none", False):
            raise SpecError(f"{self.at()}: window is page, deep, none or false")
        self.paint = Painter(kit.base, self.theme, self.shape, "deep" if self.window in ("deep", "none", False) and self.shape["frame"] != "fantasy" or self.window == "deep" else "page")
        self.paint.items = kit.item_picture
        self.large = spec.get("text_size", kit.spec.get("text_size", "normal")) == "large"
        if spec.get("text_size", kit.spec.get("text_size", "normal")) not in ("normal", "large"):
            raise SpecError(f"{self.at()}: text_size is normal or large")
        self.art = Image.new("RGBA", (self.w + 2 * BLEED, self.h + 2 * BLEED))
        self.above: list[tuple[int, int, str, dict]] = []       # static text of the title layer: x, y, text, look
        self.body_art: list[tuple] = []
        self.body_text: list[tuple] = []
        self.live: list[dict] = []
        self.plain: list[dict] = []
        self.items: list[dict] = []
        self.typed: dict | None = None
        self.patches: list[dict] = []
        self.kind = spec.get("type", "multi_action")
        self.footer = FOOTER if self.kind != "multi_action" or "exit" in spec else NO_FOOTER
        if self.w > SMALLEST[0]:
            raise SpecError(f"{self.at()}: windows wider than {SMALLEST[0]} px are cut off on small GUIs")
        if self.h + self.top > SMALLEST[1]:
            raise SpecError(f"{self.at()}: top {self.top} + height {self.h} is more than the {SMALLEST[1]} px of the smallest GUI")

    # helpers
    def at(self, path: str = "") -> str:
        return f"page {self.name} ({self.lang}){' ' + path if path else ''}"

    def tr(self, value: Any) -> str:
        if isinstance(value, dict) and not {"text", "translate", "extra"} & set(value):
            if self.lang not in value:
                raise SpecError(f"{self.at()}: text has no {self.lang!r} version: {value}")
            value = value[self.lang]
        return value if isinstance(value, dict) else str(value)

    def font_of(self, e: dict) -> str:
        """`size` "large" (or scale 2) means letters twice as high. There is nothing between: a pixel cannot be cut."""
        size, scale = e.get("size", "normal"), e.get("scale", 1)
        if size not in ("normal", "large") or scale not in (1, 2):
            raise SpecError(f"{self.at()}: text {e.get('text', e.get('id'))!r}: size is normal or large (scale 1 or 2), got {scale if size == 'normal' else size!r}")
        return "large" if size == "large" or scale == 2 else e.get("font", "body")

    def text_look(self, e: dict, surface: str | None = None) -> dict:
        """Colours follow the surface: ink on paper and light cards, paper with a shadow on dark ones."""
        dark = (surface or self.window or "deep") in ("deep", "accent", "locked")
        ink = effect_colour(e, self.at()) if "effect" in e else calm(colour(e.get("color"), "paper:5" if dark else "ink:1"))
        shadow = e.get("shadow", dark)
        if "effect" in e:                                                      # the shadow must carry the same command, or it stays behind
            return {"font": self.font_of(e), "color": ink, "bold": e.get("bold", False), "shadow": argb(effect_colour({**e, "tint": "shadow"}, self.at())) if shadow else 0}
        return {"font": self.font_of(e), "color": ink, "bold": e.get("bold", False),
                "shadow": argb(colour(shadow if isinstance(shadow, str) else "ink:0")) if shadow else 0}

    def accent(self) -> str:
        return art.hexcode(self.look.accent, 4) if self.look.accent != "ink" else art.hexcode("gold", 4)

    def plain_piece(self, text: Any, e: dict, **more) -> dict:
        shade = e.get("color")
        own = colour(shade) if shade else None
        if own and sum(int(own[i:i + 2], 16) for i in (1, 3, 5)) < 384:          # ink is unreadable on the blurred world
            own = None
        piece = dict(text) if isinstance(text, dict) else {"text": str(text)}
        return {**piece, "color": piece.get("color") or own or art.hexcode("paper", 5), **more}

    def style(self, e: dict, where: str) -> dict:
        out = {}
        if "click" in e:
            out["click_event"] = self.kit.click_event(e["click"], self, where)
        if "tooltip" in e:
            tip = e["tooltip"]
            if isinstance(tip, dict) and "item" in tip:                        # the real tooltip of an item stack, per language
                stack = tip["item"].get(self.lang, tip["item"])
                out["hover_event"] = {"action": "show_item", **stack}
            else:
                out["hover_event"] = {"action": "show_text", "value": self.tooltip(tip)}
        return out

    def tooltip(self, value: Any) -> Any:
        text = self.tr(value)
        return text if isinstance(text, dict) else {"text": text}

    # elements
    def collect(self) -> None:
        spec = self.spec
        title = self.tr(spec["title"]) if "title" in spec else ""
        self.title_text = title if isinstance(title, str) else title.get("text", "")
        if self.window:
            family = styles.material(self.shape["frame"])
            if family:                                                          # leaves, horns and lanterns stand outside the window
                self.stamp(frames.frame(self.w, self.h, self.theme, family, self.window).image(), -frames.MARGIN, -frames.MARGIN)
            else:
                self.stamp(styles.window(self.w, self.h, self.theme, self.shape, self.window), 0, 0)
            if self.title_text and spec.get("ribbon", True):
                self.header(self.title_text)
        elements = spec.get("elements", [])
        if self.large:
            elements = enlarge(self, elements)
        for i, e in enumerate(elements):
            self.element(e, 0, 0, f"elements[{i}]", {})
        for problem in problems(self, elements):
            self.kit.note(f"{self.at()} {problem}")

    def header(self, title: str) -> None:
        font = usable("pixel", title)
        size, shape = measure(title, font), self.shape
        if shape["ribbon"] == "sign":
            if font == "pixel":                                                 # the sign carries its words in big letters
                plate = frames.sign(title, self.theme, styles.material(shape["frame"]) or "auto", self.spec.get("emblem", ""), self.w - 44).image()
                if plate.width > self.w - 20:
                    self.kit.note(f"{self.at()}: the title is {size} px wide, its sign has {self.w - 70}")
                return self.stamp(plate, (self.w - plate.width) // 2, -9)
            shape = {**shape, "ribbon": "flat"}
        head = styles.header(self.w, size, self.theme, shape, "deep" if self.window == "none" else self.window)
        y = head["text_y"]
        if font == "body":                                                      # vanilla letters cannot sit higher than the title line
            y = max(y, TITLE_Y - self.top) if not fixed_height(title) else TITLE_Y - self.top
        lift = max(0, y - head["text_y"])
        if head["image"]:
            self.stamp(head["image"], head["x"], head["y"] + (lift if head["y"] < 0 else 0))
        self.above.append((head["text_x"], y, title, {"font": font, "color": colour("{}:{}".format(*head["color"])), "bold": False, "shadow": argb(colour("ink:0")) if head["shadow"] else 0}))
        if size > head["room"]:
            self.kit.note(f"{self.at()}: the title is {size} px wide, its header has {head['room']}")

    def stamp(self, image: Image.Image, x: int, y: int) -> None:
        if x < -BLEED or y < -BLEED or x + image.width > self.w + BLEED or y + image.height > self.h + BLEED:
            self.kit.note(f"{self.at()}: art of {image.width}x{image.height} at {x},{y} is cut off at the window edge")
        layer = Image.new("RGBA", self.art.size)
        layer.paste(image, (x + BLEED, y + BLEED))
        self.art.alpha_composite(layer)

    def element(self, e: dict, dx: int, dy: int, path: str, inherited: dict, surface: str | None = None, surface_box: int = 0) -> None:
        where = self.at(path)
        kind = e.get("type")
        for key in e:
            if key not in FIELDS["element"]:
                raise SpecError(f"{where}: unknown field {key!r}")
        for key in ("x", "y", "w", "h", "scale", "max", "steps", "leading"):
            if key in e and (isinstance(e[key], bool) or not isinstance(e[key], int)):
                raise SpecError(f"{where}: {key} must be a whole number, got {e[key]!r}")
        for key in NEEDS.get(kind, ()):
            if key not in e:
                raise SpecError(f"{where}: a {kind} needs `{key}`")
        if kind == "portrait":
            e = self.kit.portrait(e, where)
            kind = e["type"]
        if kind == "tabs":
            return self.tabs(e, dx, dy, path, inherited)
        if kind == "player":
            self.items.append({**e, "x": e.get("x", 0) + dx, "y": e.get("y", 0) + dy, "where": where})
            return None
        x, y = e.get("x", 0) + dx, e.get("y", 0) + dy
        if kind in ART:
            style = {**inherited, **self.style(e, where)}
            image = self.paint.paint(e, where)
            if self.is_live(e):
                return self.live_bar(e, x, y, where)
            if style and style != inherited or inherited and kind != "icon":
                self.body_art.append((image, x, y, style, where))
            elif inherited:
                self.body_art.append((image, x, y, {}, where))
            else:
                self.stamp(image, x, y)
            before = len(self.plain)
            for i, child in enumerate(e.get("elements", [])):
                self.element({**child, "plain": child.get("plain", False) if "plain" in e else child.get("plain")} if "plain" in e else child,
                             x, y, f"{path}.elements[{i}]", style or inherited, self.surface(e) or surface, y + image.height)
            self.plain_group(e, before, style)
        elif kind == "hotspot":
            style = self.style(e, where)
            self.body_art.append((hotspot(e["w"], e["h"]), x, y, style, where))
            if e.get("plain"):
                self.plain.append(self.plain_piece(self.tr(e["plain"]), e, **style))
        elif kind == "text":
            if surface is None and not inherited:                               # not inside a card: look at what lies under the text
                under = self.ground(x, y, min(e.get("w", 40), 40), 8) if "w" not in e or e.get("align", "left") == "left" else self.ground(x + e["w"] // 2 - 10, y, 20, 8)
                if under:
                    surface = "deep" if sum(int(under[i:i + 2], 16) for i in (1, 3, 5)) < 384 else "page"
            self.text(e, x, y, where, inherited, surface, surface_box)
        elif kind == "live":
            look = self.text_look(e, surface)
            look["font"] = usable(look["font"], self.tr(e.get("prefix", "")), self.tr(e.get("suffix", "")))
            self.live.append({"kind": "live", "e": e, "x": x, "y": y, "look": look, "where": where})
            if e.get("plain", True) is not False:
                parts = [self.plain_piece(self.tr(e.get("plain") if isinstance(e.get("plain"), (str, dict)) else e.get("prefix", "")), {}), self.plain_piece("0", e, bold=True), self.plain_piece(self.tr(e.get("suffix", "")), {})]
                self.plain.append({"text": "", "extra": parts, "@live": (len(self.live) - 1, 1)})
        elif kind == "state":
            self.live.append({"kind": "state", "e": e, "x": x, "y": y, "where": where, "states": [self.state(e, s, f"{path}.states[{i}]") for i, s in enumerate(e["states"])]})
            if any(s[1] for s in self.live[-1]["states"]):
                self.plain.append({"text": "", "@state": len(self.live) - 1})
        elif kind == "typed":
            self.type_text(e, x, y, where)
        elif kind == "item":
            self.items.append({**e, "x": x, "y": y, "where": where})
        else:
            raise SpecError(f"{where}: unknown element type {kind!r}; use {', '.join(sorted(ART | {'text', 'live', 'state', 'typed', 'item', 'portrait', 'hotspot'}))}")

    def tabs(self, e: dict, dx: int, dy: int, path: str, inherited: dict) -> None:
        """Riders as one picture, an invisible button on each closed one, and the words."""
        x, y, h, each = e.get("x", 0), e.get("y", 0), e.get("h", 20), e["w"] // max(1, len(e["tabs"]))
        self.stamp(self.paint.paint(e, self.at(path)), x + dx, y + dy)
        for i, entry in enumerate(e["tabs"]):
            on = i == e.get("chosen", 0)
            if entry.get("click") and not on:
                self.element({"type": "hotspot", "x": x + i * each, "y": y + 2, "w": each - 1, "h": h - 2, "click": entry["click"], "plain": entry.get("label")}, dx, dy, f"{path}.tabs[{i}]", inherited)
            if entry.get("label"):
                left = 20 if entry.get("icon") else 0
                self.element({"type": "text", "x": x + i * each + left, "y": y + h // 2 - 4 + (not on), "w": each - 4 - left, "align": "left" if left else "center", "text": entry["label"], "font": "pixel", "plain": False,
                              **({} if on or self.window == "page" else {"color": "ink:5"})}, dx, dy, f"{path}.tabs[{i}]", inherited)

    def surface(self, e: dict) -> str | None:
        return {"card": self.paint.face(e) if self.shape["card"] == "fantasy" or self.paint.face(e) != "chosen" else "deep", "panel": e.get("body", "page"),
                "bubble": e.get("body", "page" if self.shape["bubble"] == "speech" else self.paint.body), "slot": "deep", "plate": "accent", "ribbon": "accent"}.get(e.get("type", ""))

    @staticmethod
    def is_live(e: dict) -> bool:
        return e["type"] == "bar" and ("score" in e or "storage" in e)

    def plain_group(self, e: dict, before: int, style: dict) -> None:
        """A card reads as one line without the pack: its own `plain` text, or the texts inside it."""
        inside = self.plain[before:]
        if "plain" in e:
            del self.plain[before:]
            if e["plain"]:
                self.plain.append(self.plain_piece(self.tr(e["plain"]), {}, **style))
        elif style and inside:
            if any(k.startswith("@") for piece in inside for k in piece):
                raise SpecError(f"{self.at()}: a clickable card with live content needs its own `plain` text")
            del self.plain[before:]
            joined = [p for i, piece in enumerate(inside) for p in ([{"text": "  "}] if i else []) + [piece]]
            if "click_event" in style:                                         # without a frame a link must look like one
                joined.insert(0, {"text": "» "})
            self.plain.append({"text": "", "color": self.accent(), "extra": joined, **style})

    def text(self, e: dict, x: int, y: int, where: str, inherited: dict, surface: str | None = None, surface_box: int = 0) -> None:
        look, text = self.text_look(e, surface), self.tr(e["text"])
        if isinstance(text, dict):
            raise SpecError(f"{where}: skinned text is a string or one string per language")
        look["font"] = usable(look["font"], text)
        style = {**{k: v for k, v in inherited.items() if k}, **self.style(e, where)}
        width, leading = e.get("w"), e.get("leading", LEADING[look["font"]])
        lines = wrap(text, width, look["font"], look["bold"]) if width else text.split("\n")
        for i, line in enumerate(lines):
            size = measure(line, look["font"], look["bold"]) - 1
            if width and size > width:
                self.kit.note(f"{where}: {line!r} is {size} px wide, the box has {width}")
            at = {"left": x, "center": x + ((width or 0) - size) // 2, "right": x + (width or 0) - size}[e.get("align", "left")]
            if at < 4 or at + size > self.w - 4:
                self.kit.note(f"{where}: {line!r} leaves the window ({at}..{at + size} of {self.w})")
            self.body_text.append((at, y + i * leading, line, look, style, where))
        if surface_box and y + (len(lines) - 1) * leading + (16 if look["font"] == "large" else 8) > surface_box:
            self.kit.note(f"{where}: {text!r} takes {len(lines)} lines and runs out of its card")
        if e.get("h") and len(lines) * leading > e["h"] + leading - 8:
            self.kit.note(f"{where}: {len(lines)} lines need {len(lines) * leading} px, the box is {e['h']} px high")
        plain = e.get("plain", True)
        if plain is not False:
            derived = plain in (True, None)
            mark = "» " if derived and "click_event" in style and not inherited else ""
            self.plain.append(self.plain_piece(mark + text if derived else self.tr(plain), e, **style))

    def state(self, e: dict, state: dict, path: str) -> tuple[dict, dict | None]:
        """One look of a state element: (elements to place, plain component)."""
        style = self.style(state, self.at(path))
        pieces, surface = [], None
        for i, child in enumerate(state.get("elements", [])):
            if child["type"] in ART:
                pieces.append(("art", self.paint.paint(child, self.at(f"{path}.elements[{i}]")), child.get("x", 0), child.get("y", 0)))
                surface = self.surface(child) or surface
            elif child["type"] == "hotspot":
                pieces.append(("art", hotspot(child["w"], child["h"]), child.get("x", 0), child.get("y", 0)))
            elif child["type"] == "text":
                look, text = self.text_look(child, surface), self.tr(child["text"])
                look["font"] = usable(look["font"], text)
                for n, line in enumerate(wrap(text, child["w"], look["font"], look["bold"]) if "w" in child else text.split("\n")):
                    size = measure(line, look["font"], look["bold"]) - 1
                    at = child.get("x", 0) + {"left": 0, "center": (child.get("w", 0) - size) // 2, "right": child.get("w", 0) - size}[child.get("align", "left")]
                    pieces.append(("text", line, at, child.get("y", 0) + n * child.get("leading", LEADING[look["font"]]), look))
            else:
                raise SpecError(f"{self.at(path)}: a state may contain art, hotspots and text only")
        plain = self.plain_piece(self.tr(state["plain"]), state, **style) if state.get("plain") else None
        return {"pieces": pieces, "style": style}, plain

    def live_bar(self, e: dict, x: int, y: int, where: str) -> None:
        steps, top = e.get("steps", min(e.get("max", 10), 20)), e.get("max", 10)
        states = []
        for i in range(steps + 1):
            image = self.paint.paint({**e, "value": i / steps}, where)
            states.append(({"pieces": [("art", image, 0, 0)], "style": {}}, None))
        self.live.append({"kind": "state", "e": {**e, "max": top, "steps": steps}, "x": x, "y": y, "where": where, "states": states})
        if e.get("plain") is not False:                                         # the real number, not the step of the picture
            label = self.tr(e.get("label", ""))
            parts = [self.plain_piece(f"{label} " if label else "", {}), self.plain_piece("0", {}, bold=True), self.plain_piece(f" / {top}", {})]
            self.plain.append({"text": "", "extra": parts, "@number": (len(self.live) - 1, 1)})

    def type_text(self, e: dict, x: int, y: int, where: str) -> None:
        if self.typed:
            raise SpecError(f"{where}: one typed text per page")
        if self.footer == NO_FOOTER:
            raise SpecError(f"{where}: a page with typed text needs an `exit` button; Escape runs it and tells the server to stop typing")
        text = self.tr(e["text"])
        font = usable(self.font_of(e), text)
        e = {"leading": LEADING[font], **e}
        lines = wrap(text, e["w"], font)
        self.typed = {"e": e, "x": x, "y": y, "look": None, "font": font, "lines": lines, "behind": None, "where": where}
        if e.get("h") and len(lines) * e.get("leading", 10) > e["h"] + 2:
            self.kit.note(f"{where}: {len(lines)} lines do not fit into {e['h']} px")
        self.plain.append(self.plain_piece(text, {}))

    def ground(self, x: int, y: int, w: int, h: int) -> str | None:
        """The colour that fills most of a box of the still art."""
        box = self.art.crop((x + BLEED, y + BLEED, x + BLEED + w, y + BLEED + h))
        count, pixel = max(box.getcolors(max(1, w * h)) or [(0, (0, 0, 0, 0))])
        return "#%02X%02X%02X" % pixel[:3] if pixel[3] == 255 else None

    def typed_colours(self) -> None:
        """Letters that are still to come are painted in the colour behind them, taken from the bubble unless `behind` names one."""
        typed = self.typed
        e = typed["e"]
        behind = colour(e["behind"]) if "behind" in e else self.ground(typed["x"], typed["y"], e["w"], len(typed["lines"]) * e.get("leading", 10))
        if behind is None:
            raise SpecError(f"{typed['where']}: typed text needs one plain colour behind it; put it on a bubble, card or window, or set `behind`")
        dark = sum(int(behind[i:i + 2], 16) for i in (1, 3, 5)) < 384
        typed["behind"], typed["look"] = behind, {**self.text_look(e, "deep" if dark else "page"), "shadow": 0, "font": typed["font"]}

    # assembly
    def build(self) -> dict:
        self.collect()
        if self.typed:
            self.typed_colours()
        spec, kit = self.spec, self.kit
        inputs = [self.input(i, n) for n, i in enumerate(spec.get("inputs", []))]
        buttons = [self.button(b, f"buttons[{i}]") for i, b in enumerate(spec.get("buttons", []))]
        columns = spec.get("columns", self.fitting_columns(buttons))
        if self.kind == "multi_action" and not buttons:
            raise SpecError(f"{self.at()}: the client needs at least one button; add a Close or Back button")
        rows = -(-len(buttons) // columns) if self.kind == "multi_action" else 0
        below = sum(h + 10 for h in (self.input_height(i) for i in spec.get("inputs", []))) + (22 * rows - 2 + 10 if rows else 0)
        head = 11 * len(self.items)                                            # each item is a 1 px row plus the gap
        self.canvas_y = BODY_Y + head - self.top                               # in window coordinates
        limit = SMALLEST[1] - self.footer - BODY_Y
        bottom = min(self.h - spec.get("margin", 10), limit + BODY_Y - self.top)
        room = spec["rows_at"] - 10 - self.canvas_y if "rows_at" in spec else bottom - below - self.canvas_y
        count = (room - 8) // 9
        content = head + count * 9 + 8 + below
        least = 2 if self.body_art or self.live or self.typed or any(y >= self.canvas_y + 4 and y + 9 <= self.canvas_y + count * 9 + 8 for _, y, *_ in self.body_text) else 1
        if count < least or content > limit:
            raise SpecError(f"{self.at()}: {content if count >= least else head + 9 * least + 8 + below} px of content, but only {limit} px keep the text on the art "
                            f"(items {head}, inputs and buttons {below}); use fewer button rows or inputs{'' if self.footer == NO_FOOTER else ', or drop the footer (exit button)'}")
        self.rows_y = self.canvas_y + count * 9 + 18
        width = even(min(self.w - 4, 310))
        canvas, runs = self.canvas(count, width), None
        plain = self.plain_component()
        body: list[dict] = [self.item(i, n) for n, i in enumerate(self.items)]
        index = len(body)
        body.append({"type": "minecraft:plain_message", "contents": either(component(canvas), plain), "width": width})
        self.find_patches(canvas, plain, index)
        dialog: dict[str, Any] = {"type": f"minecraft:{self.kind}", "title": self.title(), "external_title": self.external(), "pause": spec.get("pause", False),
                                  "after_action": spec.get("after_action", "none"), "body": body}
        if "can_close_with_escape" in spec:
            dialog["can_close_with_escape"] = spec["can_close_with_escape"]
        if inputs:
            dialog["inputs"] = inputs
        if self.kind == "multi_action":
            dialog["columns"], dialog["actions"] = columns, buttons
            if "exit" in spec:
                dialog["exit_action"] = self.button(spec["exit"], "exit")
        elif self.kind == "notice":
            dialog["action"] = self.button(spec["action"], "action")
        else:
            dialog["yes"], dialog["no"] = self.button(spec["yes"], "yes"), self.button(spec["no"], "no")
        self.input_patches()
        return dialog

    def fitting_columns(self, buttons: list[dict]) -> int:
        """Two columns, or as many as it takes to keep the page short enough for the art and the text to stay together."""
        usual = max(1, min(len(buttons), 2))
        if self.kind != "multi_action":
            return usual
        fixed = 11 * len(self.items) + sum(self.input_height(i) + 10 for i in self.spec.get("inputs", [])) + 26 + 10
        limit = SMALLEST[1] - self.footer - BODY_Y
        wanted = max([y + im.height for im, _, y, _, _ in self.body_art] + [0]) - (BODY_Y - self.top)   # clickable art must fit above the buttons
        fixed = max(fixed, 11 * len(self.items) + wanted + 18 + sum(self.input_height(i) + 10 for i in self.spec.get("inputs", []))) if wanted > 0 else fixed
        for columns in range(usual, len(buttons) + 1):
            widest = max(sum(b["width"] for b in buttons[i:i + columns]) + 2 * (columns - 1) for i in range(0, len(buttons), columns))
            if widest > self.w - 16:
                break
            if fixed + 22 * -(-len(buttons) // columns) - 2 <= limit:
                return columns
        return usual

    def title(self) -> dict:
        """The window picture and the header text. Its width decides where the warning button lands."""
        inset = self.spec.get("warning", -8)
        width = even(self.w - 30 - 2 * inset)
        if width < 0:
            raise SpecError(f"{self.at()}: window too narrow for the warning button")
        cursor, origin = Cursor(self.kit.glyphs), (width + 30) // 2 - self.w // 2   # cursor position of window x = 0
        cursor.image(self.art, origin - BLEED, self.top - BLEED - TITLE_Y)
        for x, y, text, look in self.above:
            cursor.text(text, origin + x, self.top + y - TITLE_Y, look)
        cursor.move(width)
        plain = {"text": self.title_text or self.name, "color": art.hexcode(self.look.accent, 4), "bold": True}
        return either(component(cursor.runs), plain)

    def external(self) -> Any:
        value = self.spec.get("external_title")
        if value is None:
            return {"text": self.title_text or self.name}
        text = self.tr(value)
        text = text if isinstance(text, dict) else {"text": text}
        if "external_icon" in self.spec:                                       # a picture at the left end of the button in the ESC menu
            cursor, icon, size = Cursor(self.kit.glyphs), self.paint.paint({"type": "icon", "icon": self.spec["external_icon"], "size": 24}, f"{self.at()} external_icon"), measure(text.get("text", ""))
            at, shift, room = beside(icon, text.get("text", ""))
            if size - 1 > room:
                self.kit.note(f"{self.at()}: external_title {text.get('text')!r} is {size - 1} px wide, beside its icon the button on the ESC menu has room for {room}; use a shorter word")
            cursor.image(icon, at + (shift + size) // 2, -8)
            cursor.move(shift)
            return either(component([*cursor.runs, Run(text)]), text)
        return text

    def canvas(self, count: int, width: int) -> list[Run]:
        """All body art and text on `count` centred lines that each start and end at the middle of the window."""
        glyphs, middle, first = self.kit.glyphs, self.w // 2, self.canvas_y + 4
        lines = [Cursor(glyphs) for _ in range(count - 1)]                      # the last line is the ruler, see below
        taken: set[int] = set()
        floor = 0                                                              # art line: static text must come after it
        bottom = self.canvas_y + count * 9 + 8

        def line_for(y: int, own: bool, where: str, font: str = "") -> int:
            start = min(count - 2, (y - first) // 9)
            if own and start in taken and start + 1 <= count - 2 and start + 1 not in taken and y - first - 9 * (start + 1) >= LOWEST.get(font, 0) and y >= first:
                taken.add(start + 1)                                           # the letters of the kit can also hang above their line
                return start + 1
            for i in range(start, -1, -1):
                if i not in taken and not (own and lines[i].runs) and (own or i >= floor):
                    if own:
                        taken.add(i)
                    return i
            low = max(start + 1, floor)
            if not own and y >= first and low < count - 1 and low not in taken and y - first - 9 * low >= LOWEST.get(font, 0):
                return low
            if y < first:
                raise SpecError(f"{where}: y={y} is above the scrolling part of this page; live, typed and clickable content starts at y {first}")
            free = next((first + 9 * i for i in range(max(start, 0), count - 1) if i not in taken and i >= (0 if own else floor)), None)
            users = [f"{item['where'].split(' ', 3)[-1]} ({item['e'].get('id') or item['e'].get('score') or item['e'].get('storage') or 'live'}, y {item['y']})" for item in self.live if item["kind"] == "live"]
            raise SpecError(f"{where}: no free text line left at y={y}. Every `live` value keeps the line at its height for itself, and those lines belong to {', '.join(users) or 'nothing'}. "
                            + (f"There is room again at y {free}: move one of them there" if free else "Move a live value to another height") + ", or give the live value \"font\": \"pixel\", which needs less room")

        for number, item in enumerate(self.live):
            if item["kind"] == "live":
                i = line_for(item["y"], True, item["where"], item["look"]["font"])
                self.live_line(lines[i], item, item["y"] - first - 9 * i, middle)
        floor = next((i for i in range(count - 1) if i not in taken), 0)
        for image, x, y, style, where in self.body_art:
            if y < self.canvas_y or y + image.height > bottom + 1 or x < middle - width // 2 - 10 or x + image.width > middle + width // 2 + 10:
                raise SpecError(f"{where}: clickable art must stay inside the scrolling part: y {self.canvas_y}..{bottom}, "
                                f"x {middle - width // 2 - 10}..{middle + width // 2 + 10}; it covers {x},{y} to {x + image.width},{y + image.height}")
            lines[floor].image(image, x - middle, y - first - 9 * floor, **{k: v for k, v in style.items() if k})
        for number, item in enumerate(self.live):                              # states end where they start, so they can share a line
            if item["kind"] == "state":
                fonts = {piece[4]["font"] for look, _ in item["states"] for piece in look["pieces"] if piece[0] == "text"}
                i = line_for(item["y"], False, item["where"], "" if "body" in fonts else "pixel")
                item["skins"] = [self.state_component(s, item, item["y"] - first - 9 * i, middle) for s, _ in item["states"]]
                lines[i].move(0)
                lines[i].runs.append(Run(item["skins"][0], ("state", number)))
        if self.typed:
            self.typed_lines(lines, taken, line_for, middle, first)
        for x, y, text, look, style, where in self.body_text:
            high = 18 if look["font"] == "large" else 9
            inside = count > 1 and first <= y and y + high <= bottom
            if not inside:
                if style:
                    raise SpecError(f"{where}: clickable text must stay between y {first} and {bottom - high}")
                self.above.append((x, y, text, look))
                continue
            size = measure(text, look["font"], look["bold"])
            covered = any(ax < x + size and x < ax + im.width and ay < y + high and y < ay + im.height for im, ax, ay, _, _ in self.body_art if im.getchannel("A").getextrema()[1] > 1)
            start = min(count - 2, (y - first) // 9)
            if not style and not covered and all(i in taken for i in range(floor, start + 1)):
                self.above.append((x, y, text, look))                          # live values took the lines; the title layer has room
                continue
            i = line_for(y, False, where, look["font"])
            if fixed_height(text):
                y = first + 9 * i
            lines[i].text(text, x - middle, y - first - 9 * i, look, **style)
        out: list[Run] = []
        for i, line in enumerate(lines):
            if i not in taken:
                line.move(0)
            if i:
                out.append(Run({"text": "\n"}))
            out.extend(line.runs)
        # The client wraps the message a second time at the width of its widest line to get the height. Lines that end
        # where they start have no width, so without one full-width line everything would count as wrapped.
        ruler = Cursor(glyphs)
        ruler.move(width - 8)
        return [*out, *([Run({"text": "\n"})] if lines else []), *ruler.runs]

    def live_line(self, line: Cursor, item: dict, drop: int, middle: int) -> None:
        """The client centres each line, so a line that holds only the value stays centred at x for any value."""
        e, look = item["e"], item["look"]
        line.move(2 * (item["x"] - middle))
        prefix, suffix = self.tr(e.get("prefix", "")), self.tr(e.get("suffix", ""))
        if prefix:
            line.text(prefix, line.x, drop, look)
        line.text("0", line.x, drop, look, ("live", self.live.index(item)))
        if suffix:
            line.text(suffix, line.x, drop, look)

    def state_component(self, state: dict, item: dict, drop: int, middle: int) -> dict:
        cursor = Cursor(self.kit.glyphs)
        x0 = item["x"] - middle
        for piece in state["pieces"]:
            if piece[0] == "art":
                cursor.image(piece[1], x0 + piece[2], drop + piece[3], **state["style"])
            else:
                cursor.text(piece[1], x0 + piece[2], drop + piece[3], piece[4], **state["style"])
        cursor.move(0)
        return component(cursor.runs)

    def typed_lines(self, lines: list[Cursor], taken: set[int], line_for: Any, middle: int, first: int) -> None:
        """Each line is split into a visible and a paper-coloured part; its width never changes, so nothing jumps."""
        t = self.typed
        for n, text in enumerate(t["lines"]):
            y = t["y"] + n * t["e"].get("leading", 10)
            i = line_for(y, False, t["where"])
            drop, x = y - first - 9 * i, t["x"] - middle
            lines[i].text(text, x, drop, t["look"], ("typed", n, "a"))
            lines[i].text("", lines[i].x, drop, {**t["look"], "color": t["behind"]}, ("typed", n, "b"))

    def plain_component(self) -> dict:
        extra = []
        for piece in self.plain:
            if extra:
                extra.append({"text": "\n"})
            extra.append(piece)
        return {"text": "", "extra": extra or [{"text": ""}]}

    def find_patches(self, canvas: list[Run], plain: dict, index: int) -> None:
        base = f"body[{index}].contents.with"
        skin: dict[Any, str] = {}
        for i, run in enumerate(canvas):
            if run.tag:
                skin[run.tag] = f"{base}[0].extra[{i}]"
        plains: dict[Any, str] = {}
        for i, piece in enumerate(plain["extra"]):
            if "@live" in piece:
                number, part = piece.pop("@live")
                plains["live", number] = f"{base}[1].extra[{i}].extra[{part}]"
            if "@number" in piece:
                number, part = piece.pop("@number")
                plains["number", number] = f"{base}[1].extra[{i}].extra[{part}]"
            if "@state" in piece:
                number = piece.pop("@state")
                plains["state", number] = f"{base}[1].extra[{i}]"
                first = self.live[number]["states"][0][1]
                piece.update(first or {})
        for number, item in enumerate(self.live):
            tag = (item["kind"], number)
            self.patches.append({"kind": item["kind"], "e": item["e"], "skin": skin[tag], "plain": plains.get(tag), "count": plains.get(("number", number)), "number": number,
                                 "skins": item.get("skins"), "plains": [p or {"text": ""} for _, p in item["states"]] if item["kind"] == "state" else None})
        if self.typed:
            self.typed["paths"] = [(skin["typed", n, "a"], skin["typed", n, "b"]) for n in range(len(self.typed["lines"]))]

    # widgets
    def button(self, b: Any, path: str) -> dict:
        if not isinstance(b, dict) or "label" not in b:
            raise SpecError(f"{self.at(path)}: a button needs a label")
        for key in b:
            if key not in FIELDS["button"]:
                raise SpecError(f"{self.at(path)}: unknown field {key!r}")
        where, text = self.at(path), self.tr(b["label"])
        width = even(b.get("width", 150))
        out: dict[str, Any] = {"width": width}
        plain = text if isinstance(text, dict) else {"text": text}
        if isinstance(text, dict):
            out["label"] = text
        else:
            cursor, style = Cursor(self.kit.glyphs), b.get("style", "art")
            state = b.get("state", "normal")
            if style == "art" and self.kit.dressed == (self.theme, self.shape["button"]) and state == "normal" and not {"ramp", "theme"} & set(b) and not self.plain_ends():
                pass                                                            # the widget sprite is this very button, and it moves when touched
            elif style == "art":
                face = styles.button(width - 2, 18, b.get("theme", self.theme), self.shape, state, b.get("ramp"), rich=not self.plain_ends())
                cursor.image(face, 1 - width // 2, -5)
            elif style != "widget":
                raise SpecError(f"{where}: style is art or widget")
            font = usable("pixel", text)
            if b.get("size", "normal") not in ("normal", "large"):
                raise SpecError(f"{where}: size is normal or large")
            thick = b.get("size") == "large"                                    # a button is 20 px high in every game: larger means thicker here
            free = width - (24 if styles.material(self.shape["button"]) and not self.plain_ends() else 8)      # nails and gems sit in the last 10 px of both ends
            thick = thick or "size" not in b and self.thick_buttons()
            font = usable("thick", text) if thick else font
            look = {"font": font, "color": colour("paper:5" if state != "disabled" else "paper:2"), "bold": False, "shadow": argb(colour("ink:0"))}
            size = measure(text, font) - 1 if text else 0
            icon = self.face_icon(b["icon"], f"{where} {text!r}") if b.get("icon") else None
            total = size + ((icon.width + (3 if text else 0)) if icon else 0)
            if total > free:
                self.kit.note(f"{where}: label {text!r} needs {total} px, the button has room for {free}; make it wider, shorten the words or leave the icon out")
            x = -(total // 2)
            if icon:
                cursor.image(icon, x, 4 - icon.height // 2)
                x += icon.width + 3
            if text:
                cursor.text(text, x, 0, look)
            cursor.move(0)
            out["label"] = either(component(cursor.runs), plain)
        if "tooltip" in b:
            out["tooltip"] = self.tooltip(b["tooltip"])
        if "click" in b:
            out["action"] = self.kit.action(b["click"], self, where)
        return out

    def labels(self) -> list[tuple[str, bool, int]]:
        """(words, has an icon, width) of every button of the page."""
        own = [b for b in [*self.spec.get("buttons", []), *(self.spec[k] for k in ("exit", "yes", "no", "action") if k in self.spec)] if isinstance(b, dict) and "label" in b]
        return [(self.tr(b["label"]), bool(b.get("icon")), even(b.get("width", 150))) for b in own if isinstance(self.tr(b["label"]), str)]

    def plain_ends(self) -> bool:
        """Buttons too narrow for words between nails or gems: the page gets faces without them, all of them, so that a row stays one row."""
        return styles.material(self.shape["button"]) is not None and any(measure(text, usable("pixel", text)) - 1 + 14 * icon > width - 24 for text, icon, width in self.labels())

    def thick_buttons(self) -> bool:
        """`text_size` large: thick letters on all buttons of the page, or on none when a label has no room for them."""
        rim = 24 if styles.material(self.shape["button"]) and not self.plain_ends() else 8
        return self.large and all(measure(text, usable("thick", text)) + 14 * icon <= width - rim for text, icon, width in self.labels())

    def face_icon(self, icon: Any, where: str) -> Image.Image:
        """The picture on a button: the name of an icon, a PNG file or a picture."""
        if isinstance(icon, str) and "." not in icon and "/" not in icon and ":" not in icon:
            return self.paint.paint({"type": "icon", "icon": icon}, where)
        return self.paint.paint({"type": "image", "image": icon}, where)

    @staticmethod
    def input_height(i: dict) -> int:
        kind = i.get("type", "").removeprefix("minecraft:")
        if kind == "boolean":
            return 17
        if kind == "text":
            multi = i.get("multiline")
            return (multi.get("height", 9 * multi.get("max_lines", 4) + 8) if multi else 20) + (13 if i.get("label_visible", True) else 0)
        return 20

    def input(self, i: dict, n: int) -> dict:
        """Vanilla input with per-language labels. `initial_score` fills the saved value in when the page opens."""
        out = {k: v for k, v in i.items() if k != "initial_score"}
        out["type"] = "minecraft:" + out["type"].removeprefix("minecraft:")
        look = self.text_look(i)
        on_widget = out["type"].endswith(("single_option", "number_range"))      # these labels sit on the widget itself

        def dress(value: Any, wide: bool = on_widget) -> Any:
            text = self.tr(value)
            if isinstance(text, dict):
                return text
            cursor = Cursor(self.kit.glyphs)
            cursor.text(text, 0, 0, {**look, "color": colour("paper:5"), "shadow": argb(colour("ink:0"))} if wide else look)
            return either(component(cursor.runs), text)
        out["label"] = dress(i["label"])
        if "options" in out:
            out["options"] = [{**o, "display": dress(o["display"])} if isinstance(o, dict) and "display" in o else o for o in out["options"]]
        return out

    def input_patches(self) -> None:
        for n, i in enumerate(self.spec.get("inputs", [])):
            if "initial_score" in i:
                self.patches.append({"kind": "input", "input": i, "index": n})

    def item(self, e: dict, n: int) -> dict:
        """A picture of up to 64x64 (or a strip of animation frames) drawn by an item model in a 1 px high row."""
        if e["type"] == "player":
            return self.head(e, n)
        where, frames = e["where"], [self.paint.load(f) for f in e["frames"]]
        size = frames[0].size
        if size[0] != size[1] or any(f.size != size for f in frames) or size[0] > 64:
            raise SpecError(f"{where}: frames must be equal squares of 64 px or less, got {[f.size for f in frames]}")
        dx = e["x"] + size[0] / 2 - self.w / 2
        dy = BODY_Y + 11 * n + 8 - (self.top + e["y"] + size[1] / 2)
        reach = 80 + size[0]                                                   # translation plus moved geometry
        if abs(dx) > reach or abs(dy) > reach:
            raise SpecError(f"{where}: the centre of animated art of this size can be {reach} px from the middle of the window at most (now {dx:.0f}, {dy:.0f})")
        half = even(min(self.w - 4, 310)) / 2 + 10
        if self.top + e["y"] < BODY_Y or abs(dx) + size[0] / 2 > half:
            raise SpecError(f"{where}: animated art must start at y {BODY_Y - self.top} or lower, the scrolling part clips it above")
        return self.kit.item_model(e, frames, dx, dy, where)


    def head(self, e: dict, n: int) -> dict:
        """The head of the player who opened the page. The server puts the profile in; without the pack it is a small head."""
        size = e.get("size", 48)
        dx, dy = e["x"] + size / 2 - self.w / 2, BODY_Y + 11 * n + 8 - (self.top + e["y"] + size / 2)
        if abs(dx) > 80 * 1 or abs(dy) > 80:
            raise SpecError(f"{e['where']}: the middle of a player's head can be 80 px from the middle of the window at most (now {dx:.0f}, {dy:.0f})")
        self.patches.append({"kind": "player", "path": f"body[{n}]", "number": len(self.patches), "e": e})
        return self.kit.head_model(size, dx, dy)


# ---- the whole kit ---------------------------------------------------------------------------
class Kit:
    def __init__(self, spec: dict, base: Path | str = "."):
        self.spec, self.base, self.result = spec, Path(base), Result()
        self.ns = spec.get("namespace", "menu")
        if not re.fullmatch(r"[a-z0-9_.-]+", self.ns):
            raise SpecError(f"namespace {self.ns!r}: lower case letters, digits, _ - . only")
        self.languages = spec.get("languages", ["en"])
        self.trigger = spec.get("trigger", f"{self.ns}.ui")
        self.language_score = spec.get("language_score", f"{self.ns}.lang")
        for key in spec:
            if key not in FIELDS["top"]:
                raise SpecError(f"unknown field {key!r}; use {', '.join(sorted(FIELDS['top']))}")
        self.extend(spec.get("extend", {}))
        self.glyphs = Glyphs(self.ns, spec.get("font", "dialog"))
        self.glyphs.warn = self.note
        self.pages: dict[str, dict] = spec.get("pages", {})
        self.compiled: dict[tuple[str, str], tuple[Page, dict]] = {}
        self.codes: dict[str, int] = {}
        self.models: dict[str, dict[str, Any]] = {}
        self.portraits: dict[str, tuple] = {}
        self.item_pictures: dict[str, Image.Image] = {}
        self.files: dict[str, Any] = {}
        for name, page in self.pages.items():
            if not re.fullmatch(r"[a-z0-9_./-]+", name):
                raise SpecError(f"page name {name!r}: lower case letters, digits, _ - . / only")
            for key in page:
                if key not in FIELDS["page"]:
                    raise SpecError(f"page {name}: unknown field {key!r}")
            if page.get("type", "multi_action") not in TITLE_KINDS:
                raise SpecError(f"page {name}: type is one of {', '.join(sorted(TITLE_KINDS))}")

    def extend(self, section: dict) -> None:
        """Ramps, themes and icons of your own, in the format of pack_kit's `extend`; other parts of that block are ignored."""
        for kind, add in (("ramps", art.add_ramp), ("themes", art.add_theme), ("icons", art.add_icon), ("big_icons", icons.add_big_icon)):
            for name, spec in section.get(kind, {}).items():
                try:
                    add(name, spec, self.base) if kind.endswith("icons") else add(name, spec)
                except (ValueError, TypeError, KeyError) as error:
                    raise SpecError(f"extend.{kind}.{name}: {error}") from error

    def note(self, text: str) -> None:
        if text not in self.result.notes:
            self.result.notes.append(text)

    # clicks
    def is_static(self, name: str) -> bool:
        """Static pages are registry files the client can open by itself; the others need the server."""
        def live(e: dict) -> bool:
            return e.get("type") in ("live", "state", "typed", "player") or e.get("type") == "bar" and ("score" in e or "storage" in e) or any(live(c) for c in e.get("elements", []))
        page = self.pages[name]
        return not any(live(e) for e in page.get("elements", [])) and not any("initial_score" in i for i in page.get("inputs", [])) and "prepare" not in page

    def is_typed(self, name: str) -> bool:
        return any(e.get("type") == "typed" for e in self.pages[name].get("elements", []))

    def code(self, target: str) -> int:
        return self.codes.setdefault(target, len(self.codes) + 1)

    def action(self, click: Any, page: Page, where: str) -> dict:
        """Short forms: {"open": page} {"run": "ns:function {args}"} {"close": true} {"url": ...} {"command": ...}
        {"template": ...} {"custom": id, "payload": ...}; anything with "type" is passed through."""
        if not isinstance(click, dict):
            raise SpecError(f"{where}: click must be an object")
        if page.lang in click:                                                 # one click per language, like texts
            click = click[page.lang]
        if "type" in click:
            return click
        if "open" in click:
            target = click["open"]
            if target not in self.pages:
                raise SpecError(f"{where}: there is no page {target!r}")
            if self.is_static(target) and not self.is_typed(page.name):
                return {"type": "minecraft:show_dialog", "dialog": f"{self.ns}:{self.language_for(target, page.lang)}/{target}"}
            return self.pull(f"{self.ns}:ui/open {{page:\"{target}\"}}")
        if "run" in click:
            return self.pull(click["run"])
        if click.get("close"):
            return self.pull(f"{self.ns}:ui/close")
        if "url" in click:
            return {"type": "minecraft:open_url", "url": click["url"]}
        if "command" in click:
            return {"type": "minecraft:run_command", "command": click["command"].removeprefix("/")}
        if "template" in click:
            return {"type": "minecraft:dynamic/run_command", "template": click["template"]}
        if "custom" in click:
            kind = "dynamic/custom" if click.get("inputs") else "custom"
            extra = {"additions" if click.get("inputs") else "payload": click["payload"]} if "payload" in click else {}
            return {"type": f"minecraft:{kind}", "id": click["custom"], **extra}
        raise SpecError(f"{where}: unknown click {click}")

    def pull(self, target: str) -> dict:
        return {"type": "minecraft:run_command", "command": f"trigger {self.trigger} set {self.code(target)}"}

    def click_event(self, click: Any, page: Page, where: str) -> dict:
        action = self.action(click, page, where)
        kind = action["type"].removeprefix("minecraft:")
        if kind.startswith("dynamic/"):
            raise SpecError(f"{where}: cards and text cannot read inputs; use a button for {kind}")
        return {"action": kind, **{k: v for k, v in action.items() if k != "type"}}

    def language_for(self, name: str, lang: str) -> str:
        own = self.pages[name].get("languages", self.languages)
        return lang if lang in own else own[0]

    # items of the pack
    def item_picture(self, name: str) -> Image.Image:
        """{"image": "item:frostfang"}: the item as the pack of the same project draws it. `items` names the description, usually ../pack/pack.json."""
        if name not in self.item_pictures:
            file = self.base / self.spec.get("items", "../pack/pack.json")
            if not file.is_file():
                raise SpecError(f"item:{name} needs the description of the pack; {file} does not exist. Name it in the top-level field `items`")
            import pack_kit
            try:
                self.item_pictures[name] = pack_kit.item_picture(json.loads(file.read_text(encoding="utf-8")), name, file.parent)
            except (ValueError, OSError) as error:
                raise SpecError(f"item:{name}: {error}") from error
        return self.item_pictures[name]

    # portraits and animated art
    def portrait(self, e: dict, where: str) -> dict:
        """A character of portrait_kit.py as an animated item, or as a still picture with "animated": false."""
        import portrait_kit
        who = e["character"]
        if isinstance(who, str):
            if who not in self.spec.get("characters", {}):
                raise SpecError(f"{where}: no character {who!r} in `characters`")
            who = self.spec["characters"][who]
        mood, speaking = e.get("mood", "calm"), e.get("speaking", True)
        key = json.dumps([who, mood, speaking], sort_keys=True)
        rest = {k: v for k, v in e.items() if k not in ("character", "mood", "speaking", "animated")}
        try:
            if e.get("animated", True):
                if key not in self.portraits:
                    self.portraits[key] = portrait_kit.frames(who, mood, speaking)
                pictures, times = self.portraits[key]
                return {**rest, "type": "item", "frames": pictures, "frametime": times}
            return {**rest, "type": "image", "image": portrait_kit.portrait(who, mood)}
        except ValueError as error:
            raise SpecError(f"{where}: {error}") from error

    def item_model(self, e: dict, frames: list[Image.Image], dx: float, dy: float, where: str) -> dict:
        base = e.get("base", "minecraft:paper").removeprefix("minecraft:")
        size = frames[0].width
        strip = Image.new("RGBA", (size, size * len(frames)))
        for i, frame in enumerate(frames):
            strip.paste(frame, (0, i * size))
        digest = hashlib.sha1(strip.tobytes() + f"{size}{dx}{dy}{e.get('frametime')}".encode()).hexdigest()[:10]
        path, data = f"assets/{self.ns}/textures/item/{self.glyphs.name}/{digest}.png", io.BytesIO()
        strip.save(data, "PNG", optimize=True)
        self.files[path] = data.getvalue()
        if len(frames) > 1:
            self.files[path + ".mcmeta"] = dump({"animation": {"frametime": e.get("frametime", 4) if isinstance(e.get("frametime", 4), int) else 1,
                                                 **({"frames": [{"index": i, "time": t} for i, t in enumerate(e["frametime"])]} if isinstance(e.get("frametime"), list) else {})}})
        scale, shift = size / 16, [0, 0]                                         # the display may move 80 px; the rest is moved geometry
        for axis, value in enumerate((dx, dy)):
            if abs(value) > 80:
                shift[axis] = math.ceil((abs(value) - 80) / scale) * (1 if value > 0 else -1)
        (sx, sy), dx, dy = shift, dx - shift[0] * scale, dy - shift[1] * scale
        self.files[f"assets/{self.ns}/models/item/{self.glyphs.name}/{digest}.json"] = dump({
            "textures": {"art": f"{self.ns}:item/{self.glyphs.name}/{digest}", "particle": f"{self.ns}:item/{self.glyphs.name}/{digest}"}, "gui_light": "front",
            "elements": [{"from": [sx, sy, 8], "to": [16 + sx, 16 + sy, 8], "shade": False, "faces": {"south": {"uv": [0, 0, 16, 16], "texture": "#art"}}}],
            "display": {"gui": {"rotation": [0, 0, 0], "translation": [dx, dy, 0], "scale": [scale] * 3}}})
        self.models.setdefault(base, {"fallback": e.get("base_model", f"minecraft:item/{base}"), "cases": {}})["cases"][digest] = f"{self.ns}:item/{self.glyphs.name}/{digest}"
        return {"type": "minecraft:item", "item": {"id": f"minecraft:{base}", "count": 1, "components": {"minecraft:custom_model_data": {"strings": [f"{self.ns}:{digest}"]}}},
                "show_tooltip": False, "show_decorations": False, "width": 16, "height": 1}

    def head_model(self, size: int, dx: float, dy: float) -> dict:
        """A vanilla player head, enlarged and moved. Skulls draw at about 60 % of their box in the gui, hence the factor."""
        digest = hashlib.sha1(f"head{size}{dx}{dy}".encode()).hexdigest()[:10]
        path = f"{self.ns}:item/{self.glyphs.name}/head_{digest}"
        scale = round(size / 9.4, 3)
        self.files[f"assets/{self.ns}/models/item/{self.glyphs.name}/head_{digest}.json"] = dump({"parent": "minecraft:item/template_skull", "display": {"gui": {"rotation": [16, 26, 0], "translation": [dx, dy + size * .24, 0], "scale": [min(4, scale)] * 3}}})
        head = {"type": "minecraft:special", "base": path, "model": {"type": "minecraft:player_head"}}
        self.models.setdefault("player_head", {"fallback": {**head, "base": "minecraft:item/template_skull"}, "cases": {}})["cases"][digest] = head
        return {"type": "minecraft:item", "item": {"id": "minecraft:player_head", "count": 1, "components": {"minecraft:custom_model_data": {"strings": [f"{self.ns}:{digest}"]}}},
                "show_tooltip": False, "show_decorations": False, "width": 16, "height": 1}

    # output
    def build(self) -> Result:
        self.dressed = None                                                    # theme and button style of the widget sprites, when a page may rely on them
        if self.spec.get("widgets"):
            skin, theme = self.spec["widgets"], self.spec.get("theme")
            try:
                shape = styles.style(skin.get("style", self.spec.get("style")) if isinstance(skin, dict) else self.spec.get("style"), theme)
            except (ValueError, TypeError, KeyError) as error:
                raise SpecError(f"style: {error}") from error
            if styles.material(shape["button"]):
                self.dressed = ((shape["theme"] if theme is None else theme) if skin is True else {k: v for k, v in skin.items() if k != "style"} if isinstance(skin, dict) else skin, shape["button"])
        self.code(f"{self.ns}:ui/close")
        for name, spec in self.pages.items():
            for lang in spec.get("languages", self.languages):
                page = Page(self, name, spec, lang)
                self.compiled[name, lang] = (page, page.build())
        if "escape" in self.spec or "widgets" in self.spec:
            self.files.update(escape_menu(self.spec.get("escape"), self.spec.get("widgets"), self.base, self.languages, self.spec.get("style"), self.note))
        for base, model in self.models.items():
            self.files[f"assets/minecraft/items/{base}.json"] = dump({"oversized_in_gui": True, "model": {
                "type": "minecraft:select", "property": "minecraft:custom_model_data", "index": 0,
                "cases": [{"when": f"{self.ns}:{k}", "model": v if isinstance(v, dict) else {"type": "minecraft:model", "model": v}} for k, v in sorted(model["cases"].items())],
                "fallback": model["fallback"] if isinstance(model["fallback"], dict) else {"type": "minecraft:model", "model": model["fallback"]}}})
        self.assets()
        self.data()
        self.name_pictures()
        self.verify()
        self.hints()
        self.result.codes = dict(self.codes)
        return self.result

    def name_pictures(self) -> None:
        """While a page is made, every picture is called by a hash of its content. In the finished files it gets the name of its page."""
        import names_kit
        result, pages = self.result, {}
        for key, dialog in result.dialogs.items():
            pages[key.split("/", 1)[1]] = pages.get(key.split("/", 1)[1], "") + json.dumps(dialog, ensure_ascii=False)
        names = names_kit.plain_pictures(result.assets, pages)
        if not names:
            return
        hashes = re.compile("|".join(names))
        better = lambda text: hashes.sub(lambda m: names[m[0]], text)
        for files in (result.assets, result.data, result.paper):
            renamed = {better(k): better(v) if isinstance(v, str) else v for k, v in files.items()}
            files.clear()
            files.update(renamed)
        for made in (result.dialogs, result.samples):
            for key, dialog in made.items():
                made[key] = json.loads(better(json.dumps(dialog, ensure_ascii=False)))

    def hints(self) -> None:
        if "quiet_chat" not in self.spec:
            self.note('every click prints a "Triggered" line in the player\'s chat; "quiet_chat": true hides it (with the feedback of other commands), false keeps it and this hint away')
        for name, spec in self.pages.items():
            if "pause_screen_additions" in spec.get("tags", []):
                for lang in spec.get("languages", self.languages):
                    label = self.compiled[name, lang][0].external()
                    size = sum(measure(t) for t, _ in flatten_plain(label)) - 1
                    if size > 94:
                        self.note(f"page {name} ({lang}): external_title is {size} px wide, the button on the ESC menu shows 94")

    def sample(self, page: Page, dialog: dict) -> dict:
        """The dialog with example values: bars two thirds full, states one after the other, numbers instead of 0."""
        out = json.loads(compact(dialog).replace(KEY, self.key))
        shared = {p["e"].get("score"): p["e"].get("preview", p["e"]["max"] * 2 // 3) for p in page.patches if p["kind"] == "state" and p["e"]["type"] == "bar"}   # one score, one value
        for n, patch in enumerate(p for p in page.patches if p["kind"] not in ("input", "player")):
            e = patch["e"]
            if patch["kind"] == "live":
                for path in (patch["skin"], patch["plain"]):
                    if path:
                        follow(out, path)["text"] = str(e.get("preview", 120))
                continue
            last = len(patch["skins"]) - 1
            value = e.get("preview", shared.get(e.get("score"), n % (last + 1)))
            step = max(0, min(last, value * e["steps"] // e["max"] if e["type"] == "bar" else value))
            for path, looks in ((patch["skin"], patch["skins"]), (patch["plain"], patch["plains"])):
                if path:
                    node = follow(out, path)
                    node.clear()
                    node.update(looks[step])
            if patch["count"]:
                follow(out, patch["count"])["text"] = str(value)
        return out

    def verify(self) -> None:
        """Lay out every finished page like the client. A page whose text would leave its art is an error, not a hint."""
        from dialog_render import Fonts, arrange
        from dialog_validator import check_skin
        fonts, bare = Fonts(self.result.assets), Fonts()
        for name, dialog in self.result.dialogs.items():
            for f in check_skin(dialog, name, "", fonts, bare):
                text = f"page {name}: {f['message']}"
                if f["level"] == "error" or f["code"] in ("window-slides", "skin-wraps", "inflated-height"):
                    raise SpecError(text)
                self.note(text)
            screen = arrange(dialog, bare, SMALLEST)
            if screen.content > screen.room:
                self.note(f"page {name}: without the resource pack it has {screen.content} px of content for {screen.room} px, so those players must scroll; shorten the `plain` texts")

    def assets(self) -> None:
        out = merge(self.glyphs.files(), self.files)
        fonts = "".join(str(out[k]) for k in sorted(out) if "/font/" in k and k.endswith(".json"))
        self.key = f"{self.ns}.skin.{hashlib.sha1(fonts.encode()).hexdigest()[:8]}"
        out[f"assets/{self.ns}/lang/en_us.json"] = dump({self.key: "%1$s"})
        about = self.spec.get("pack_description", f"{self.ns}: dialog skins")
        out["pack.mcmeta"] = dump({"pack": {"description": about, **mc_versions.drawn("resource"), "max_format": mc_versions.drawn("resource")["min_format"]}})
        self.result.assets = out

    def data(self) -> None:
        ns, tmp, out, functions = self.ns, f"{self.ns}.ui_tmp", self.result.data, {}
        store, lang_score = f"{ns}:ui", self.language_score
        typed_pages = [n for n in self.pages if self.is_typed(n)]
        load = ["# Written by dialog_kit.py. Runs on every start and /reload.", f"scoreboard objectives add {self.trigger} trigger",
                f"scoreboard objectives add {tmp} dummy", f"scoreboard objectives add {lang_score} dummy",
                f"scoreboard objectives add {ns}.ui_type dummy", f"scoreboard objectives add {ns}.ui_page dummy"]
        tags: dict[str, list[str]] = {}
        if self.spec.get("quiet_chat"):                                          # Paper keeps game rules per world, so every world with a player gets it
            load.append(f"function {ns}:ui/quiet_chat")
            functions["ui/quiet_chat"] = ["# Hides command feedback in every world that has a player. Vanilla has one rule for all worlds, Paper one per world.",
                                          "gamerule minecraft:send_command_feedback false", "execute at @a run gamerule minecraft:send_command_feedback false",
                                          f"schedule function {ns}:ui/quiet_chat 40t"]
        for (name, lang), (page, dialog) in self.compiled.items():
            dialog = json.loads(compact(dialog).replace(KEY, self.key))
            key = f"{lang}/{name}"
            self.result.dialogs[key] = dialog
            self.result.samples[key] = self.sample(page, dialog)
            self.result.paper[f"{key}.json"] = dump({"dialog": dialog, "live": {p["e"].get("id", str(p["number"])): {k: p[k] for k in ("skin", "plain") if p.get(k)} for p in page.patches if p["kind"] not in ("input", "player")}})
            body = [f"scoreboard players set @s {ns}.ui_type -1"]
            if self.is_static(name):
                out[f"data/{ns}/dialog/{key}.json"] = dump(dialog)
                body.append(f"dialog show @s {ns}:{key}")
            else:
                load.append(f'data modify storage {store} pages."{key}" set value {compact(dialog)}')
                compose = [*([f"function {page.spec['prepare']}"] if "prepare" in page.spec else []), f'data modify storage {store} page set from storage {store} pages."{key}"']
                for patch in sorted(page.patches, key=lambda p: p["kind"] != "player"):   # the head first: it also tells the name
                    compose += self.patch(patch, key, load)
                if page.typed:
                    number = typed_pages.index(name) + 1
                    body = [f"scoreboard players set @s {ns}.ui_type 0", f"scoreboard players set @s {ns}.ui_page {number}", f"function {ns}:ui/{lang}/type/{name}"]
                    functions[f"ui/{lang}/type/{name}"] = self.typing(page, key, compose, load)
                else:
                    body += [*compose, f"function {ns}:ui/show with storage {store}"]
            functions[f"ui/{lang}/{name}"] = body
            for tag in page.spec.get("tags", []):
                if not self.is_static(name):
                    raise SpecError(f"page {name}: the client opens tag pages by itself, so they cannot hold live content")
                tags.setdefault(tag, [])
                if lang == page.spec.get("languages", self.languages)[0]:
                    tags[tag].append(f"{ns}:{key}")
        single = {n: p.get("languages", self.languages) for n, p in self.pages.items()}
        for name, own in single.items():
            for lang in self.languages:
                if lang not in own:
                    functions[f"ui/{lang}/{name}"] = [f"function {ns}:ui/{own[0]}/{name}"]
        functions["ui/load"] = load
        functions["ui/show"] = ["# The whole dialog is one macro value, so $(...) inside its templates survives.", "$dialog show @s $(page)"]
        functions["ui/open"] = ['# function %s:ui/open {page:"name"} opens a page in the player\'s language.' % ns,
                                *(f"$execute if score @s {lang_score} matches {i} run return run function {ns}:ui/{lang}/$(page)" for i, lang in enumerate(self.languages, 1) if i > 1),
                                f"$function {ns}:ui/{self.languages[0]}/$(page)"]
        functions["ui/close"] = [f"scoreboard players set @s {ns}.ui_type -1", "dialog clear @s"]
        functions["ui/state"] = ['# Picks one look of a state element for skinned and plain players.',
                                 f'$data modify storage {store} page.$(a) set from storage {store} states."$(k)"[$(i)].a']
        functions["ui/state_plain"] = [f'$data modify storage {store} page.$(b) set from storage {store} states."$(k)"[$(i)].b']
        functions["ui/cut"] = ["# Splits one typed line after n characters.", f'$data modify storage {store} page.$(a) set string storage {store} typed."$(k)"[$(j)] 0 $(n)',
                               f'$data modify storage {store} page.$(b) set string storage {store} typed."$(k)"[$(j)] $(n)']
        tick = [f"execute as @a[scores={{{self.trigger}=1..}}] at @s run function {ns}:ui/do", f"scoreboard players enable @a {self.trigger}"]
        if typed_pages:
            tick += [f"scoreboard players add #clock {tmp} 1", f"execute if score #clock {tmp} matches 2.. as @a[scores={{{ns}.ui_type=0..}}] at @s run function {ns}:ui/type",
                     f"execute if score #clock {tmp} matches 2.. run scoreboard players set #clock {tmp} 0"]
            step = [f"scoreboard players add @s {ns}.ui_type {self.spec.get('typing_speed', 3)}"]
            for i, name in enumerate(typed_pages, 1):
                for j, lang in reversed(list(enumerate(self.languages, 1))):
                    test = f"if score @s {lang_score} matches {j} " if j > 1 else ""
                    step.append(f"execute if score @s {ns}.ui_page matches {i} {test}run return run function {ns}:ui/{self.language_for(name, lang)}/type/{name}")
            functions["ui/type"] = step
            functions["ui/skip"] = ["# Shows the rest of a typed text at once.", f"execute if score @s {ns}.ui_type matches 0.. run scoreboard players set @s {ns}.ui_type 9999"]
        functions["ui/tick"] = tick
        functions["ui/do"] = ["# Every button arrives here as a number. A player can type any number by hand: each function must check",
                              "# money, distance and quest state itself.", f"scoreboard players operation #do {tmp} = @s {self.trigger}", f"scoreboard players set @s {self.trigger} 0",
                              *(f"execute if score #do {tmp} matches {code} run return run function {target}" for target, code in sorted(self.codes.items(), key=lambda c: c[1]))]
        for name, lines in functions.items():
            out[f"data/{ns}/function/{name}.mcfunction"] = "\n".join(lines).replace(KEY, self.key) + "\n"
        for tag, values in tags.items():
            out[f"data/minecraft/tags/dialog/{tag}.json"] = dump({"values": values})
        for tag in ("load", "tick"):
            out[f"data/minecraft/tags/function/{tag}.json"] = dump({"values": [f"{ns}:ui/{tag}"]})
        out["pack.mcmeta"] = dump({"pack": {"description": self.spec.get("data_description", f"{ns}: dialogs"), **mc_versions.drawn("data")}})

    def source(self, e: dict, into: str) -> str:
        """A command that writes the value of a live element to `into` as a whole number."""
        if "score" in e:                                                       # "objective" of the player, or "#holder objective"
            return f"execute store result {into} run scoreboard players get {holder(e['score'])}"
        if "storage" in e:
            return f"execute store result {into} run data get storage {e['storage']}"
        raise SpecError("live element without score or storage")

    def patch(self, patch: dict, key: str, load: list[str]) -> list[str]:
        ns, tmp, store = self.ns, f"{self.ns}.ui_tmp", f"{self.ns}:ui"
        if patch["kind"] == "input":
            return self.patch_input(patch, tmp, store)
        if patch["kind"] == "player":                                           # an item in a helper entity is the only place where a function can ask for a profile
            helper = f"@e[type=minecraft:item_display,tag={ns}.ui_head,limit=1]"
            return [f'summon minecraft:item_display ~ ~ ~ {{Tags:["{ns}.ui_head"],item:{{id:"minecraft:player_head",count:1}}}}',
                    f'item modify entity {helper} contents {{function:"minecraft:fill_player_head",entity:"this"}}',
                    f'data modify storage {store} page.{patch["path"]}.item.components."minecraft:profile" set from entity {helper} item.components."minecraft:profile"',
                    f'data modify storage {store} me set from entity {helper} item.components."minecraft:profile".name', f"kill {helper}"]
        e, paths = patch["e"], [p for p in (patch["skin"], patch["plain"]) if p]
        if patch["kind"] == "live":
            if "score" in e:
                return [self.source(e, f"storage {store} n int 1"), *(f"data modify storage {store} page.{p}.text set string storage {store} n" for p in paths)]
            if "storage" in e:
                return [f"data modify storage {store} page.{p}.text set string storage {e['storage']}" for p in paths]
            return []                                                            # filled in by a plugin
        name = f"{key}.{patch['number']}"
        load.append(f'data modify storage {store} states."{name}" set value {compact([{"a": a, "b": b} for a, b in zip(patch["skins"], patch["plains"])])}')
        if "score" not in e and "storage" not in e:
            return []
        last, out = len(patch["skins"]) - 1, [self.source(e, f"score #value {tmp}")]
        if e.get("offset"):
            out.append(f"scoreboard players {'remove' if e['offset'] > 0 else 'add'} #value {tmp} {abs(e['offset'])}")
        if e["type"] == "bar":
            out += [f"execute if score #value {tmp} matches {e['max'] + 1}.. run scoreboard players set #value {tmp} {e['max']}"]
            if e["steps"] != e["max"]:
                out += [f"scoreboard players set #divisor {tmp} {e['steps']}", f"scoreboard players operation #value {tmp} *= #divisor {tmp}", f"scoreboard players set #divisor {tmp} {e['max']}", f"scoreboard players operation #value {tmp} /= #divisor {tmp}"]
        out += [f"execute if score #value {tmp} matches ..-1 run scoreboard players set #value {tmp} 0", f"execute if score #value {tmp} matches {last + 1}.. run scoreboard players set #value {tmp} {last}",
                f'data modify storage {store} m set value {{k:"{name}",a:"{patch["skin"]}",b:"{patch["plain"] or ""}"}}', f"execute store result storage {store} m.i int 1 run scoreboard players get #value {tmp}",
                f"function {ns}:ui/state with storage {store} m"]
        if patch["count"]:
            out[1:1] = [f"execute store result storage {store} n int 1 run scoreboard players get #value {tmp}", f"data modify storage {store} page.{patch['count']}.text set string storage {store} n"]
        if patch["plain"]:
            out.append(f"function {ns}:ui/state_plain with storage {store} m")
        return out

    @staticmethod
    def patch_input(patch: dict, tmp: str, store: str) -> list[str]:
        i, n = patch["input"], patch["index"]
        who, kind = holder(i["initial_score"]), i["type"].removeprefix("minecraft:")
        if kind == "boolean":
            return [f"execute if score {who} matches 1.. run data modify storage {store} page.inputs[{n}].initial set value true"]
        if kind == "single_option":
            return [f"execute if score {who} matches {o['id']} run data modify storage {store} page.inputs[{n}].options[{j}].initial set value true" for j, o in enumerate(i["options"])]
        if kind == "number_range":
            return [f"execute if score {who} matches {min(i['start'], i['end'])}..{max(i['start'], i['end'])} store result storage {store} page.inputs[{n}].initial int 1 run scoreboard players get {who}"]
        return [f"execute if score {who} matches 0.. store result storage {store} n int 1 run scoreboard players get {who}",
                f"execute if score {who} matches 0.. run data modify storage {store} page.inputs[{n}].initial set string storage {store} n"]

    def typing(self, page: Page, key: str, compose: list[str], load: list[str]) -> list[str]:
        ns, tmp, store, t = self.ns, f"{self.ns}.ui_tmp", f"{self.ns}:ui", page.typed
        load.append(f'data modify storage {store} typed."{key}" set value {compact(t["lines"])}')
        out, offset = list(compose), 0
        for j, (line, (a, b)) in enumerate(zip(t["lines"], t["paths"])):
            out += [f"scoreboard players operation #letters {tmp} = @s {ns}.ui_type", *([f"scoreboard players remove #letters {tmp} {offset}"] if offset else []),
                    f"execute if score #letters {tmp} matches ..-1 run scoreboard players set #letters {tmp} 0", f"execute if score #letters {tmp} matches {len(line) + 1}.. run scoreboard players set #letters {tmp} {len(line)}",
                    f'data modify storage {store} m set value {{k:"{key}",j:{j},a:"{a}.text",b:"{b}.text"}}', f"execute store result storage {store} m.n int 1 run scoreboard players get #letters {tmp}",
                    f"function {ns}:ui/cut with storage {store} m"]
            offset += len(line)
        sound = self.spec.get("typing_sound")
        return [*out, f"function {ns}:ui/show with storage {store}", *([f"playsound {sound} master @s ~ ~ ~ 0.25 1.6"] if sound else []),
                f"execute if score @s {ns}.ui_type matches {offset}.. run scoreboard players set @s {ns}.ui_type -1"]


# ---- ESC menu and global widgets -------------------------------------------------------------
PAUSE = {"grid": (204, 116), "rows": 5, "row": 24}   # five rows of 20 px buttons, 4 px apart; the first is "Back to Game"
MENU_KEYS = {"back": "menu.returnToGame", "advancements": "gui.advancements", "stats": "gui.stats", "feedback": "menu.feedback", "options": "menu.options",
             "reporting": "menu.playerReporting", "lan": "menu.shareToLan", "disconnect": "menu.disconnect", "quit": "menu.returnToMenu"}
PAUSE_ICONS = {"back": "right", "advancements": "trophy", "stats": "stats", "feedback": "talk", "options": "gear", "reporting": "flag", "lan": "friends", "disconnect": "door", "quit": "door"}
PAUSE_WORDS = {"back": ("Back to Game", "Quay lại trò chơi"), "advancements": ("Advancements", "Tiến trình"), "stats": ("Statistics", "Thống kê"), "feedback": ("Feedback...", "Phản hồi..."), "options": ("Options...", "Tùy chọn..."),
               "reporting": ("Report", "Báo cáo"), "disconnect": ("Disconnect", "Ngắt kết nối")}
LANG_FILES = {"en": ["en_us", "en_gb", "en_au", "en_ca", "en_nz"], "vi": ["vi_vn"], "de": ["de_de", "de_at", "de_ch"], "fr": ["fr_fr", "fr_ca"], "es": ["es_es", "es_mx", "es_ar"], "pt": ["pt_br", "pt_pt"], "pl": ["pl_pl"], "ru": ["ru_ru"],
              "zh": ["zh_cn", "zh_tw", "zh_hk"], "ja": ["ja_jp"], "ko": ["ko_kr"]}
OTHER_FILES = ["it_it", "nl_nl", "tr_tr", "id_id", "th_th", "uk_ua", "cs_cz", "sv_se", "hu_hu"]


def beside(icon: Image.Image, text: str) -> tuple[int, int, int]:
    """Where icon and words go on a short button (98 px) of the ESC menu: (left edge of the icon, width added before the words, room for the words).
    The words stand in the middle between the picture and the nail or gem at the right end, 2 px away from both."""
    at, end = -57, 49 - 10 - 2
    begin = at + icon.getchannel("A").getbbox()[2] + 2
    return at, begin + end, end - begin


def escape_menu(spec: dict | None, widgets: Any, base: Path, languages: list[str], style: Any = None, note: Any = lambda text: None) -> dict[str, Any]:
    """Files that change the pause screen and, with `widgets`, the look of every vanilla button, slider and text field."""
    out: dict[str, Any] = {}
    if widgets:
        out.update(widget_sprites(widgets, style))
    if not spec:
        return out
    for key in spec:
        if key not in FIELDS["escape"]:
            raise SpecError(f"escape: unknown field {key!r}; use {', '.join(sorted(FIELDS['escape']))}")
    for name in {**spec.get("labels", {}), **spec.get("icons", {})}:
        if name not in MENU_KEYS:
            raise SpecError(f"escape: unknown button {name!r}; use {', '.join(MENU_KEYS)}")
    try:
        look = styles.style(spec.get("style", style), spec.get("theme"))
        glyphs, painter = Glyphs("minecraft", "esc", 0xE810), Painter(base, spec.get("theme", look["theme"]), look, spec.get("body", look["window"] if styles.material(look["frame"]) else "deep"))
        art.theme(painter.theme)
    except ValueError as error:
        raise SpecError(f"escape: {error}") from error
    glyphs.space = lambda n: "".join(c for c in Glyphs.space(n).translate({0xF800 + i: 0xE8E0 + i for i in range(9)} | {0xF810 + i: 0xE8F0 + i for i in range(9)}))  # type: ignore[method-assign]
    solid = styles.material(look["frame"]) is not None                          # thick frames bring big icons that stand at the left end of a button
    signs = {**(PAUSE_ICONS if solid else {}), **spec.get("icons", {})}
    pictures = {k: painter.paint({"type": "icon", "icon": v, "size": 24 if solid else 9}, "escape icon") for k, v in signs.items() if v}
    if solid:                                                                    # every vanilla label that a button may show is dressed, also those without a text of your own
        spec = {**spec, "labels": {name: {**({"en": en, "vi": vi}), **spec.get("labels", {}).get(name, {})} for name, (en, vi) in PAUSE_WORDS.items()}}
    said: dict[str, dict] = {}
    for lang in languages:
        panel = pause_panel(spec, painter, lang)
        words = {}
        for name, key in MENU_KEYS.items():
            text = spec.get("labels", {}).get(name, {}).get(lang)
            if text is None:
                continue
            piece = ""
            if name in pictures and solid:
                wide = name in ("back", "disconnect", "quit", "lan")
                char, advance = glyphs.glyph(pictures[name], -8)
                left, shift, free = (-108, 0, 200) if wide else beside(pictures[name], text)
                size = shift + measure(text)
                start = -(size // 2)
                at = left - start
                if measure(text) - 1 > free:
                    note(f"escape {name} ({lang}): {text!r} is {measure(text) - 1} px wide, beside its icon the button has room for {free}; use a shorter word")
                piece = glyphs.space(at) + char + glyphs.space(shift - at - advance)
            elif name in pictures:
                char, advance = glyphs.glyph(pictures[name], -2)
                piece = char + glyphs.space(2)
                size = advance + 2 + measure(text)
            else:
                size = measure(text)
            room = 200 if name in ("back", "disconnect", "quit") else 94
            if size - 1 > room:
                note(f"escape {name} ({lang}): {text!r} is {size - 1} px wide{' with its icon' if name in pictures else ''}, the button shows {room}; it will scroll sideways")
            if name == "back" and panel:                       # drawn after the first button and before all others
                image, px, py = panel
                move, start = "", -(size // 2)
                pen = start
                for i in range(0, image.width, 256):
                    part = image.crop((i, 0, min(i + 256, image.width), image.height))
                    char, advance = glyphs.glyph(part, py - 6)
                    move += glyphs.space(px - 102 + i - pen) + char
                    pen = px - 102 + i + advance
                piece = move + glyphs.space(start - pen) + piece
            words[key] = piece + text
        if "title" in spec:
            words["menu.game"] = spec["title"].get(lang, "") if isinstance(spec["title"], dict) else spec["title"]
        for file in LANG_FILES.get(lang, [lang]):
            out[f"assets/minecraft/lang/{file}.json"] = dump(words)
        said[lang] = words
    # The window is part of a label, and labels come from the language the player chose in the game. Everybody else gets the window too,
    # English players with the words of the first language, the others with the English ones when there are some.
    for file in [*(f for files in LANG_FILES.values() for f in files), *OTHER_FILES]:
        out.setdefault(f"assets/minecraft/lang/{file}.json", dump(said.get("en", said[languages[0]])))
    if glyphs.next > 0xE8E0:
        raise SpecError("the ESC menu uses more glyphs than its reserved range U+E810..U+E8DF")
    advances = {chr((0xE8E0 if n > 0 else 0xE8F0) + SPACES.index(abs(n))): n for n in glyphs.advances().values()}
    out.update(glyphs.pictures)
    out["assets/minecraft/font/default.json"] = dump({"providers": [{"type": "space", "advances": advances}, *glyphs.providers]})
    if "background" in spec:
        name, level, alpha = spec["background"]
        for file in ("menu_background", "inworld_menu_background"):
            tile = Image.new("RGBA", (16, 16), (*art.ramp(name)[level], alpha))
            for i in range(0, 16, 8):
                for x, y in ((i, i), (i + 1, i)):
                    tile.putpixel((x, y), (*art.ramp(name)[min(5, level + 1)], alpha))
            out[f"assets/minecraft/textures/gui/{file}.png"] = png(tile)
    return out


def board(e: dict, painter: Painter, lang: str, w: int, h: int, where: str) -> Image.Image:
    """A notice board of the ESC menu: icon, heading and lines in small letters, hung up on two chains."""
    if set(e) - {"icon", "title", "lines", "text"}:
        raise SpecError(f"{where}: use icon, title and lines")
    say = lambda v: v.get(lang, next(iter(v.values()))) if isinstance(v, dict) else v
    look, family = painter.theme, styles.material(painter.style["frame"])
    t, dark = art.theme(look), painter.body == "deep"
    if "text" not in e:                                                          # as high as its words need
        rows = sum(10 * len(wrap(say(line), w - 12, "pixel")) + 3 for line in e.get("lines", []))
        h = min(h, 32 - 8 + 13 * ("title" in e) + rows + 6 - 17 * ("icon" not in e))
    s = art.Sprite(w, h + 8)
    for x in (10, w - 15):
        for i in range(4):
            s.paste(art.Sprite(5, 5).text([".43.", "4..2", ".32."], 0, 0, ["steel"]).outline("ink"), x, 3 * i - 3)
    s.paste(frames.tile(w, h, look, family, "deep" if dark else "page"), 0, 8)
    ink = ("paper", 5, ("ink", 0)) if dark else ("ink", 1, None)
    y, left = 15, 6
    if "text" in e:                                                              # one line, for news
        words = say(e["text"])
        need = art.text_width(words) + 28
        if usable("pixel", words) != "pixel" or need > w - 8:
            raise SpecError(f"{where}: {words!r} needs {need} px of Latin letters, the board has {w - 8}")
        s.paste(icons.big(e.get("icon", "news")), 4, 6)
        art.write(s, 32, 8 + (h - 8) // 2, words, *ink)
        return s.image()
    if "icon" in e:
        s.paste(icons.big(e["icon"]), (w - 24) // 2, 4)
        y = 32
    if "title" in e:
        art.write(s, w // 2, y, say(e["title"]), "gold" if dark else t.accent, 4 if dark else 1, ("ink", 0) if dark else None, "centre")
        y += 13
    for line in e.get("lines", []):
        for part in wrap(say(line), w - 2 * left, "pixel"):
            if y > h - 3:
                raise SpecError(f"{where}: more lines than the board of {h} px holds")
            art.write(s, w // 2, y, part, *ink, "centre")
            y += 10
        y += 3
    return s.image()


def pause_panel(spec: dict, painter: Painter, lang: str = "en") -> tuple[Image.Image, int, int] | None:
    """The window behind the pause buttons with a hole for the first one: (picture, x, y) relative to that button."""
    if not spec.get("panel", True):
        return None
    family = styles.material(painter.style["frame"])
    if family is None and {"logo", "news", "left", "right"} & set(spec):
        raise SpecError(f"escape: logo, news, left and right need a material style such as {styles.MATERIALS[0]} or auto")
    if family and "image" not in spec:
        w, h, m = 244, 186, frames.MARGIN
        side = 76 if {"left", "right"} & set(spec) else 0
        image = Image.new("RGBA", (w + 2 * m + 2 * side, h + 2 * m + (22 if "news" in spec else 0)))
        for key, x in (("left", 0), ("right", image.width - 78)):
            if key in spec:
                image.alpha_composite(board(spec[key], painter, lang, 78, 118, f"escape {key}"), (x, m + 26))
        image.alpha_composite(frames.frame(w, h, painter.theme, family, painter.body).image(), (side, 0))
        if "news" in spec:
            image.alpha_composite(board({"text": spec["news"]} if isinstance(spec["news"], str) or "text" not in spec["news"] else spec["news"], painter, lang, 228, 24, "escape news"), (side + m + 8, h + m - 1))
        if spec.get("logo"):
            logo = {"text": spec["logo"]} if isinstance(spec["logo"], str) else spec["logo"]
            words = logo["text"]
            if not icons.can_write(words):
                raise SpecError(f"escape logo: {words!r} has letters the title font does not know; draw it as an image element")
            scale = 2 if icons.title_width(words) * 2 + 4 <= w - 12 else 1
            word = icons.title(words, logo.get("ramp", "gold" if painter.body == "deep" else art.theme(painter.theme).accent), 1 + scale, scale).image()
            word = word.crop((0, 0, min(word.width, w), word.height))
            image.alpha_composite(word, (side + m + (w - word.width) // 2, m + (3 if scale == 2 else 12)))
        for i, e in enumerate(spec.get("elements", [])):
            layer, words = Image.new("RGBA", image.size), e.get("type") == "text"
            layer.paste(caption(e, f"escape elements[{i}]") if words else painter.paint(e, f"escape elements[{i}]"), (side + m + e.get("x", 0), m + e.get("y", 0) - words * art.FONT_BODY * e.get("scale", 1)))
            image.alpha_composite(layer)
        left, top = -20 - m - side, -58 - m
        image.paste((0, 0, 0, 0), (-left, -top, -left + 204, -top + 20))
        return image, left, top
    if "image" in spec:
        image, (left, top) = painter.load(spec["image"]), spec["at"]
    else:
        left, top, w, h = -20, -58, 244, 186
        image = styles.window(w, h, painter.theme, painter.style, painter.body)
        for i, e in enumerate(spec.get("elements", [])):
            layer = Image.new("RGBA", image.size)
            words = e.get("type") == "text"                             # y is the top of the letters; accents stand above it
            layer.paste(caption(e, f"escape elements[{i}]") if words else painter.paint(e, f"escape elements[{i}]"), (e.get("x", 0), e.get("y", 0) - words * art.FONT_BODY * e.get("scale", 1)))
            image.alpha_composite(layer)
    image.paste((0, 0, 0, 0), (-left, -top, -left + 204, -top + 20))
    return image, left, top


def caption(e: dict, where: str) -> Image.Image:
    """Text that becomes part of the ESC window, such as the name of the server. One string for all languages."""
    text, scale = e.get("text"), e.get("scale", 1)
    if not isinstance(text, str) or usable("pixel", text) != "pixel":
        raise SpecError(f"{where}: text is one string of Latin letters; draw other letters as an image")
    size = measure(text, "pixel") + 1
    s = art.Sprite(max(size, e.get("w", 0) // scale), art.FONT_ROWS + 2)
    shade = {"paper": 5} if "color" not in e else None
    name, level = ("paper", 5) if shade else (e["color"].partition(":")[0], int(e["color"].partition(":")[2] or 3)) if not e["color"].startswith("#") else (e["color"], 3)
    x = {"left": 0, "center": (s.w - size) // 2, "right": s.w - size}[e.get("align", "left")]
    art.write(s, x, art.FONT_BODY, text, name, level, ("ink", 0))
    return Painter.scaled(s.image(), scale)


def flatten_plain(component: Any) -> list[tuple[str, dict]]:
    from dialog_render import Fonts, flatten
    return list(flatten(component, Fonts()))


def follow(node: Any, path: str) -> Any:
    """The part of a dialog that a storage path such as body[0].contents.with[1] names."""
    for step in path.replace("]", "").replace("[", ".").split("."):
        node = node[int(step)] if step.isdigit() else node[step]
    return node


def png(image: Image.Image) -> bytes:
    data = io.BytesIO()
    image.save(data, "PNG", optimize=True)
    return data.getvalue()


def widget_sprites(theme: Any, style: Any = None) -> dict[str, Any]:
    """The sprites behind every vanilla button, slider, checkbox and text field, and the dialog warning button."""
    if isinstance(theme, dict) and "style" in theme:                             # {"style": "tech", "accent": ...}: a style of its own
        style, theme = theme["style"], {k: v for k, v in theme.items() if k != "style"}
    try:
        style = styles.style(style, None if theme is True or theme == {} else theme)
        if theme is True or theme == {}:
            theme = style["theme"]
        t = art.theme(theme)
    except ValueError as error:
        raise SpecError(f"widgets: {error}") from error
    out, root = {}, "assets/minecraft/textures/gui/sprites/"
    rim_ramp = t.accent if style["button"] in ("tech", "neon") else t.frame

    def put(name: str, image: Image.Image, border: Any = None) -> None:
        out[f"{root}{name}.png"] = png(image)
        if border:
            out[f"{root}{name}.png.mcmeta"] = dump(art.sprite_meta(image.width, image.height, border))

    edge, family = {"left": 4, "top": 4, "right": 4, "bottom": 5}, styles.material(style["button"])
    for name, state in (("button", "normal"), ("button_highlighted", "hover"), ("button_disabled", "disabled")):
        if family:                                                               # nails and gems at the ends; under the mouse the arrows move
            beats = 6 if state == "hover" else 1
            strip = Image.new("RGBA", (200, 20 * beats))
            for i in range(beats):
                strip.paste(styles.button(200, 20, theme, style, state, None, True, i), (0, 20 * i))
            put(f"widget/{name}", strip)
            out[f"{root}widget/{name}.png.mcmeta"] = dump(frames.button_meta(frames=beats))
            continue
        put(f"widget/{name}", styles.button(200, 20, theme, style, state), edge)
    for name, rim in (("slider", 2), ("slider_highlighted", 4)):
        put(f"widget/{name}", box(200, 20, (rim_ramp, rim), ("ink", 2), ("ink", 1)), 3)
    for name, state in (("slider_handle", "normal"), ("slider_handle_highlighted", "hover")):
        put(f"widget/{name}", styles.button(8, 20, theme, style, state, rim_ramp), {"left": 3, "top": 4, "right": 3, "bottom": 5})
    for name, rim in (("text_field", 2), ("text_field_highlighted", 4)):
        put(f"widget/{name}", box(200, 20, (rim_ramp, rim), ("ink", 1), ("ink", 0)), 3)
    for selected in (False, True):
        for lit in (False, True):
            image = box(17, 17, (rim_ramp, 4 if lit else 2), ("ink", 2), ("ink", 1))
            if selected:
                image.alpha_composite(art.Sprite(11, 11).paste(art.icon("check"), 1, 1).outline("ink").image(), (3, 3))
            put("widget/checkbox" + ("_selected" if selected else "") + ("_highlighted" if lit else ""), image)
    put("widget/scroller", styles.button(6, 32, theme, style, "normal", rim_ramp), {"left": 2, "top": 4, "right": 2, "bottom": 5})
    put("widget/scroller_background", box(6, 32, ("ink", 1), ("ink", 0), ("ink", 0)), 1)
    mark = art.Sprite(13, 12).text(["......4......", ".....454.....", ".....453.....", "....45543....", "....4BB43....", "...45BB443...", "...45BB443...", "..455BB4443..",
                                    "..4555544433.".replace("5554", "5544"), ".4555BB44433.", ".4444BB43333.", "3333333333333"], 0, 0, ["gold", "gold", "ink"])
    for name, state in (("warning_button", "normal"), ("warning_button_highlighted", "hover"), ("warning_button_disabled", "disabled")):
        image = styles.button(20, 20, theme, style, state, "ink")
        image.alpha_composite(mark.image(), (4, 3))
        put(f"dialog/{name}", image)
    return out


def box(w: int, h: int, rim: tuple, fill: tuple, inner: tuple) -> Image.Image:
    s = art.Sprite(w, h)
    for y in range(h):
        for x in range(w):
            d = min(x, y, w - 1 - x, h - 1 - y)
            s.set(x, y, *(("ink", 0) if d == 0 else rim if d == 1 else inner if d == 2 and (y == 2 or x == 2) else fill))
    return s.image()


# ---- command line ----------------------------------------------------------------------------
def build(spec: dict, base: Path | str = ".") -> Result:
    return Kit(spec, base).build()


EXAMPLES = Path(__file__).resolve().parents[1] / "data" / "dialog-examples"
EXAMPLE: dict[str, Any] = {
    "namespace": "demo", "languages": ["en"], "quiet_chat": True, "style": "auto", "theme": "autumn", "widgets": "autumn",
    "pages": {
        "hub": {"title": "Guild Hall", "size": [260, 200], "tags": ["quick_actions"], "elements": [
            {"type": "card", "x": 14, "y": 60, "w": 112, "h": 44, "click": {"open": "bank"}, "tooltip": "See your coins", "elements": [
                {"type": "icon", "icon": "coin", "x": 8, "y": 8}, {"type": "text", "x": 24, "y": 9, "text": "Bank", "font": "pixel"},
                {"type": "text", "x": 8, "y": 26, "text": "Coins and savings", "color": "wood:2", "w": 100}]},
            {"type": "text", "x": 14, "y": 26, "w": 232, "align": "center", "text": "Welcome back, traveller."}],
            "buttons": [{"label": "Close", "click": {"close": True}, "width": 100}]},
        "bank": {"title": "Bank", "size": [220, 170], "elements": [
            {"type": "bar", "x": 30, "y": 90, "w": 160, "h": 8, "score": "demo.coins", "max": 100, "steps": 20, "ramp": "gold", "label": "Savings"},
            {"type": "live", "id": "coins", "x": 110, "y": 74, "score": "demo.coins", "suffix": " coins", "font": "pixel"}],
            "buttons": [{"label": "Back", "icon": "left", "click": {"open": "hub"}, "width": 100}]}}}

LAYOUT = """All numbers are GUI pixels (window size divided by GUI scale). The smallest GUI is 320x240.
title line        y 11, centred together with the 20x20 warning button 10 px to its right
page content      starts at y 63 when it is at most 172 px high (144 px with a footer button); taller pages slide up
kit window        top 8, height 226 at most, width 300; window y = screen y - 8
scrolling part    clips everything outside y 63.. and 10 px beside the widest element; the title is never clipped
buttons           20 px high, 22 px per row, 10 px between elements; a card may have any size
glyph             256x256 at most, ascent <= height; the kit splits larger pictures
animated item     64x64 at most, centre at most 80 px + its size from the middle of the window"""


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):                                      # a Windows console may use a code page without Vietnamese letters
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog="Themes: " + ", ".join(art.THEMES) + ". Icons: " + ", ".join(art.ICON_NAMES))
    commands = parser.add_subparsers(dest="command", required=True)
    b = commands.add_parser("build", help="compile a description")
    b.add_argument("spec"), b.add_argument("out")
    b.add_argument("--preview", action="store_true", help="also draw every page, with and without the resource pack")
    b.add_argument("--client", help="your own client.jar, to draw vanilla letters exactly in previews")
    b.add_argument("--gui", default="427x240"), b.add_argument("--zip", metavar="NAME", help="also write NAME-datapack.zip and NAME-resourcepack.zip")
    x = commands.add_parser("example", help="print a description to start from")
    x.add_argument("name", nargs="?", default="small", help="small, or one of data/dialog-examples: " + ", ".join(sorted(p.stem for p in EXAMPLES.glob("*.json"))))
    commands.add_parser("layout", help="print the screen geometry")
    args = parser.parse_args(argv)
    if args.command == "example":
        file = EXAMPLES / f"{args.name}.json"
        if args.name != "small" and not file.is_file():
            print(f"error: no example {args.name!r}; use small, {', '.join(sorted(p.stem for p in EXAMPLES.glob('*.json')))}", file=sys.stderr)
            return 2
        print(dump(EXAMPLE) if args.name == "small" else file.read_text(encoding="utf-8"), end="")
        return 0
    if args.command == "layout":
        print(LAYOUT)
        return 0
    try:
        path, out = Path(args.spec), Path(args.out)
        result = build(json.loads(path.read_text(encoding="utf-8")), path.parent)
        result.write(out, args.zip)
        if args.preview:
            preview(result, out / "preview", args.client, tuple(int(v) for v in args.gui.split("x")))
    except (SpecError, OSError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for note in result.notes:
        print(f"check: {note}")
    print(f"{len(result.dialogs)} pages, {len(result.data)} datapack files, {len(result.assets)} resource pack files -> {out}")
    return 0


def preview(result: Result, folder: Path, client: str | None = None, gui: tuple[int, int] = (427, 240), scale: int = 2) -> None:
    from dialog_render import Fonts, draw, draw_pause
    skinned, plain = Fonts(result.assets, client), Fonts(None, client)
    for name in result.dialogs:
        dialog = result.samples.get(name, result.dialogs[name])
        for fonts, suffix in ((skinned, ""), (plain, "-plain")):
            file = folder / f"{name}{suffix}.png"
            file.parent.mkdir(parents=True, exist_ok=True)
            image = draw(dialog, fonts, gui)
            image.resize((image.width * scale, image.height * scale), Image.NEAREST).convert("RGB").save(file)
    for lang in sorted({n.split("/")[0] for n in result.dialogs}):              # the ESC menu, when the pack changes it
        file = LANG_FILES.get(lang, [lang])[0]
        if f"assets/minecraft/lang/{file}.json" in result.assets:
            tag = json.loads(result.data.get("data/minecraft/tags/dialog/pause_screen_additions.json", '{"values": []}'))["values"]
            own = result.dialogs[tag[0].split(":", 1)[1]]["external_title"] if tag else None
            image = draw_pause(Fonts(result.assets, client, lang=file), gui, own)
            image.resize((image.width * scale, image.height * scale), Image.NEAREST).convert("RGB").save(folder / f"escape-{lang}.png")


if __name__ == "__main__":
    raise SystemExit(main())
