#!/usr/bin/env python3
"""Pixel letters for Minecraft and for everything around it: one original drawing, four cuts, every Vietnamese accent.

    python3 scripts/pixel_font.py show out.png "Cửa Hàng" --cut display      a picture of a text
    python3 scripts/pixel_font.py sheet out.png                              all letters
    python3 scripts/pixel_font.py pack FOLDER --id moc:text                  glyph pictures + font JSON for a resource pack
    python3 scripts/pixel_font.py pack FOLDER --replace                      the same, and as the normal font of the game
    python3 scripts/pixel_font.py ttf out.ttf --cut display                  for Photoshop, Figma or a website (needs fontTools)

Cuts:  text     7 pixels high, strokes of one pixel, for lines and buttons
       bold     the same with strokes of two pixels
       display  letters of 14 pixels with cut corners, for titles
       heavy    the same with strokes of three pixels, for logos and one big word

Accents are built, not stretched: marks never make a letter wider, two marks on one letter stand side by side the way
Vietnamese sign painters do it, and capitals keep their height. Letters come from data/pixel-font/moc.json: edit it and
everything follows. From Python: cells("ấ") -> (width, [(x, y), ...]), y = 0 is the cap line, negative is above it.
"""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "pixel-font" / "moc.json"
CAP, BELOW, ABOVE = 7, 2, 5                                                    # rows of the text cut: body, under the baseline, room for marks
GRAVE, ACUTE, HAT, TILDE, BREVE, DOTS, RING, CARON, HOOK, UNDER, CEDILLA, OGONEK, HORN, MACRON, DOT = (
    "\u0300", "\u0301", "\u0302", "\u0303", "\u0306", "\u0308", "\u030a", "\u030c", "\u0309", "\u0323", "\u0327", "\u0328", "\u031b", "\u0304", "\u0307")
# Marks as rows from top to bottom. The last row stands one free row above the letter.
MARKS = {
    ACUTE: [".#", "#."], GRAVE: ["#.", ".#"], HAT: [".#.", "#.#"], CARON: ["#.#", ".#."], TILDE: [".#.#", "#.#."], BREVE: ["#..#", ".##."],
    DOTS: ["#.#"], RING: [".#.", "#.#", ".#."], HOOK: ["##", ".#", "#."], MACRON: ["###"], DOT: ["#"], "\u030b": ["..#.#", ".#.#."],
}
# Two marks on one letter, drawn together: 5 wide, never wider than the letter below.
PAIRS = {
    (HAT, ACUTE): ["....#", "...#.", ".#...", "#.#.."], (HAT, GRAVE): ["#....", ".#...", "...#.", "..#.#"], (HAT, HOOK): ["...##", "....#", ".#...", "#.#.."], (HAT, TILDE): [".#.#.", "#.#..", ".....", "..#..", ".#.#."],
    (BREVE, ACUTE): ["...#.", "..#..", "#...#", ".###."], (BREVE, GRAVE): [".#...", "..#..", "#...#", ".###."], (BREVE, HOOK): ["..##.", "...#.", "#...#", ".###."], (BREVE, TILDE): [".#.#.", "#.#..", ".....", "#...#", ".###."],
}
VIETNAMESE = "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
LATIN = "àáâãäåçèéêëìíîïñòóôõöùúûüýÿąćęłńóśźżčďěňřšťůžāēīōūğışőűøæœß"
CUTS = ("text", "bold", "display", "heavy")


@lru_cache(None)
def letters() -> dict[str, list[str]]:
    out = {}
    for ch, drawn in json.loads(DATA.read_text(encoding="utf-8"))["letters"].items():
        rows = drawn.split("/")
        wide = max(map(len, rows))
        out[ch] = [r.ljust(wide, ".") for r in rows]
    return out


def charset() -> str:
    base = list(letters())
    more = [c for c in dict.fromkeys(VIETNAMESE + VIETNAMESE.upper() + LATIN + LATIN.upper()) if len(c) == 1 and c not in base and known(c)]
    return "".join(base + more)


def known(ch: str) -> bool:
    try:
        cells(ch)
        return True
    except KeyError:
        return False


@lru_cache(None)
def cells(ch: str) -> tuple[int, tuple[tuple[int, int], ...]]:
    """Width and set pixels of a letter in the text cut. Raises KeyError for a letter that nobody has drawn."""
    table = letters()
    if ch in table:
        return len(table[ch][0]), tuple((x, y) for y, r in enumerate(table[ch]) for x, c in enumerate(r) if c == "#")
    base, *marks = unicodedata.normalize("NFD", ch)
    if HORN in marks:                                                          # ơ and ư are letters of their own
        base = {"o": "ơ", "O": "Ơ", "u": "ư", "U": "Ư"}[base]
        marks.remove(HORN)
    if not marks:
        raise KeyError(ch)
    small = base.islower()
    rows = table[base]
    top = 2 if small else 0                                                    # row in which the body starts
    dots = {"i": 1, "j": 1}
    if base in dots and any(m not in (UNDER, OGONEK, CEDILLA) for m in marks):
        rows = ["." * len(r) if y < 2 else r for y, r in enumerate(rows)]
    if small and base in "dbhklt" and marks:
        top = 0
    body = [(x, y) for y, r in enumerate(rows) for x, c in enumerate(r) if c == "#"]
    wide = len(rows[0])
    centre = {"ơ": 5, "Ơ": 5, "ư": 5, "Ư": 5}.get(base, wide)                  # marks stand over the letter, not over its horn
    low = [m for m in marks if m in (UNDER, CEDILLA, OGONEK)]
    high = tuple(m for m in marks if m not in low)
    drawn = PAIRS.get(high) or (MARKS[high[0]] if len(high) == 1 else None)
    if high and drawn is None:
        raise KeyError(ch)
    shift = 0
    if high:
        if centre < 3 and high == (TILDE,):
            drawn = [".##", "##."]                                             # ĩ: a short one, or the word falls apart
        gap = 1 if len(drawn) < (7 if small else 5) else 0                     # only the tallest tower stands directly on a capital
        across = max(map(len, drawn))
        left = (centre - across + (1 if high[0] in (ACUTE, HOOK) and len(high) == 1 else 0)) // 2
        if centre < across:                                                    # i, l: the letter moves, the mark stays whole
            shift = (across - centre) // 2
            left = 0
        for y, r in enumerate(drawn):
            body_y = top - gap - len(drawn) + y
            body += [(left + x - shift, body_y) for x, c in enumerate(r) if c == "#"]
        wide = max(wide + 2 * shift, across if centre < across else 0) if shift or centre < across else wide
    out = [(x + shift, y) for x, y in body]
    middle = shift + (centre - 1) // 2
    if UNDER in low:
        out.append((middle, CAP + 1 + (1 if base in "gyqp" else 0)))
        if base in "y":                                                        # the tail of y ends left: the dot goes to its right
            out[-1] = (middle + 1, CAP + 3)
    if CEDILLA in low:
        out += [(middle, CAP), (middle + 1, CAP + 1), (middle, CAP + 2)]
    if OGONEK in low:
        out += [(centre - 2 + shift, CAP), (centre - 1 + shift, CAP + 1)]
    return wide, tuple(dict.fromkeys(out))


def bold(ch: str) -> tuple[int, tuple[tuple[int, int], ...]]:
    """Strokes two pixels wide; counters stay open because upright strokes grow outwards."""
    w, px = cells(ch)
    on = set(px)
    more = [(x + 1, y) for x, y in px if (x + 1, y) in on or (x + 2, y) not in on]                    # a gap of one pixel stays open: m, w, G
    return w + 1, tuple(dict.fromkeys([*px, *more]))


def display(ch: str) -> tuple[int, tuple[tuple[int, int], ...]]:
    """Twice as large, with the inner stairs filled and the outer corners cut, so that it reads as drawn, not as scaled."""
    w, px = cells(ch)
    on = set(px)
    out = {(2 * x + i, 2 * y + j) for x, y in on for i in (0, 1) for j in (0, 1)}
    for x, y in on:
        for dx in (-1, 1):
            for dy in (-1, 1):
                if (x + dx, y + dy) in on and (x + dx, y) not in on and (x, y + dy) not in on:        # a diagonal step: fill the inside
                    out.add((2 * x + (dx > 0) + dx, 2 * y + (dy > 0)))
                    out.add((2 * x + (dx > 0), 2 * y + (dy > 0) + dy))
    cut = set()
    for x, y in on:
        for dx in (-1, 1):
            for dy in (-1, 1):
                free = all((x + a, y + b) not in on for a, b in ((dx, 0), (0, dy), (dx, dy)))
                if free and (x - dx, y) in on and (x, y - dy) in on:                                 # an outer corner of a bend
                    cut.add((2 * x + (dx > 0), 2 * y + (dy > 0)))
    return 2 * w, tuple(sorted(out - cut))


def heavy(ch: str) -> tuple[int, tuple[tuple[int, int], ...]]:
    """The display cut grown by one pixel to the right and down."""
    w, px = display(ch)
    return w + 1, tuple(sorted({(x + i, y + j) for x, y in px for i in (0, 1) for j in (0, 1)}))


def glyph(ch: str, cut: str = "text"):
    return {"text": cells, "bold": bold, "display": display, "heavy": heavy}[cut](ch)


def scale(cut: str) -> int:
    return 2 if cut in ("display", "heavy") else 1


def width(text: str, cut: str = "text", space: int = 3) -> int:
    k = scale(cut)
    return sum((space * k if c == " " else glyph(c, cut)[0]) + k for c in text) - k if text else 0


def layout(text: str, cut: str = "text", space: int = 3) -> tuple[int, int, list[tuple[int, int]]]:
    """Size and set pixels of one line. Row 0 is the top of the highest mark that the font can have."""
    k, x, out = scale(cut), 0, []
    for ch in unicodedata.normalize("NFC", text):
        if ch == " ":
            x += (space + 1) * k
            continue
        w, px = glyph(ch, cut)
        out += [(x + a, b + ABOVE * k) for a, b in px]
        x += w + k
    return max(0, x - k), (ABOVE + CAP + BELOW + 1) * k, out


def picture(text: str, cut: str = "text", ink="#F4EFE0", ground=None, shadow=None, zoom: int = 1):
    from PIL import Image, ImageColor
    lines = [layout(t, cut) for t in text.split("\n")]
    high = lines[0][1]
    m = Image.new("RGBA", (max(w for w, _, _ in lines) + 2, high * len(lines) + 1), ImageColor.getrgb(ground) if ground else (0, 0, 0, 0))
    for i, (_, _, px) in enumerate(lines):
        for colour, d in ((shadow, scale(cut)), (ink, 0)):
            if colour:
                for x, y in px:
                    if x + d < m.width and y + d + i * high < m.height:
                        m.putpixel((x + d, y + d + i * high), (*ImageColor.getrgb(colour)[:3], 255))
    return m.resize((m.width * zoom, m.height * zoom), Image.NEAREST)


def pack(folder: Path, name: str = "moc:text", cut: str = "text", replace: bool = False, shift: int = 0) -> list[Path]:
    """Glyph sheet and font file below folder/assets. The game reads the width of a letter from its last set column."""
    from PIL import Image
    space, _, path = name.partition(":")
    k, chars = scale(cut), charset()
    cols = 16
    w = max(glyph(c, cut)[0] for c in chars)
    h = (ABOVE + CAP + BELOW + 1) * k
    rows = [chars[i:i + cols].ljust(cols, "\0") for i in range(0, len(chars), cols)]
    m = Image.new("RGBA", (cols * w, len(rows) * h))
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch != "\0":
                for x, y in glyph(ch, cut)[1]:
                    m.putpixel((i * w + x, j * h + y + ABOVE * k), (255, 255, 255, 255))
    sheet = folder / "assets" / space / "textures" / "font" / f"{path}.png"
    sheet.parent.mkdir(parents=True, exist_ok=True)
    m.save(sheet, optimize=True)
    provider = {"type": "bitmap", "file": f"{space}:font/{path}.png", "height": h, "ascent": (ABOVE + CAP) * k + shift, "chars": rows}
    font = folder / "assets" / space / "font" / f"{path}.json"
    font.parent.mkdir(parents=True, exist_ok=True)
    spaces = {"type": "space", "advances": {" ": 4 * k, "\u200c": 0}}
    font.write_text(json.dumps({"providers": [spaces, provider]}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    made = [sheet, font]
    if replace:                                                                # first provider wins, everything else still comes from the game
        normal = folder / "assets" / "minecraft" / "font" / "default.json"
        normal.parent.mkdir(parents=True, exist_ok=True)
        game = [{"type": "reference", "id": "minecraft:include/space"}, {"type": "reference", "id": "minecraft:include/default", "filter": {"uniform": False}}, {"type": "reference", "id": "minecraft:include/unifont"}]
        ours = {**provider, "filter": {"uniform": False}}                      # who switched on "Force Unicode Font" keeps it
        normal.write_text(json.dumps({"providers": [game[0], ours, *game[1:]]}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        made.append(normal)
    return made


def ttf(out: Path, cut: str = "text", family: str = "Moc Pixel") -> Path:
    """A font file made of squares. Use it at multiples of its pixel height, or it looks blurred: 16 px, 32 px, 48 px."""
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    k = scale(cut)
    unit = 128 // k                                                            # 16 rows of the text cut are one em
    chars = [" ", "\u00a0", *charset()]
    names = {c: f"u{ord(c):04X}" for c in chars}

    def outline(px):
        pen, on = TTGlyphPen(None), set(px)
        done = set()
        for x, y in sorted(on, key=lambda p: (p[1], p[0])):                    # runs instead of single squares: smaller, no seams
            if (x, y) in done:
                continue
            end = x
            while (end + 1, y) in on and (end + 1, y) not in done:
                end += 1
            low = y
            while all((i, low + 1) in on and (i, low + 1) not in done for i in range(x, end + 1)):
                low += 1
            done.update((i, j) for i in range(x, end + 1) for j in range(y, low + 1))
            x0, x1, y1, y0 = x * unit, (end + 1) * unit, (CAP * k - y) * unit, (CAP * k - low - 1) * unit
            pen.moveTo((x0, y0)), pen.lineTo((x0, y1)), pen.lineTo((x1, y1)), pen.lineTo((x1, y0)), pen.closePath()
        return pen.glyph()
    blank = TTGlyphPen(None).glyph()
    glyphs, metrics = {".notdef": outline([(x, y) for x in range(5 * k) for y in range(CAP * k) if x in (0, 5 * k - 1) or y in (0, CAP * k - 1)])}, {".notdef": (6 * k * unit, 0)}
    for c in chars:
        if c in " \u00a0":
            glyphs[names[c]], metrics[names[c]] = blank, (4 * k * unit, 0)
        else:
            w, px = glyph(c, cut)
            glyphs[names[c]], metrics[names[c]] = outline(px), ((w + k) * unit, 0)
    style = {"text": "Regular", "bold": "Bold", "display": "Display", "heavy": "Heavy"}[cut]
    b = FontBuilder(16 * 128, isTTF=True)
    b.setupGlyphOrder([".notdef", *(names[c] for c in chars)])
    b.setupCharacterMap({ord(c): names[c] for c in chars})
    b.setupGlyf(glyphs)
    b.setupHorizontalMetrics({n: (a, min((p[0] for p in glyphs[n].coordinates), default=0) if glyphs[n].numberOfContours else 0) for n, (a, _) in metrics.items()})
    up, down = (CAP + ABOVE) * 128, (BELOW + 2) * 128
    b.setupHorizontalHeader(ascent=up, descent=-down)
    b.setupNameTable({"familyName": f"{family}{'' if style in ('Regular', 'Bold') else ' ' + style}", "styleName": "Bold" if style == "Bold" else "Regular", "copyright": "MCKit by SalyVn / Salyyy, https://github.com/SalyyS1/minecraftkit", "licenseDescription": "CC BY-NC 4.0 with an additional permission for servers, see LICENSE-ASSETS"})
    b.setupOS2(sTypoAscender=up, sTypoDescender=-down, usWinAscent=up, usWinDescent=down, sxHeight=5 * 128, sCapHeight=CAP * 128, usWeightClass=700 if style == "Bold" else 400)
    b.setupPost()
    out.parent.mkdir(parents=True, exist_ok=True)
    b.save(out)
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="do", required=True)
    for name in ("show", "sheet", "pack", "ttf"):
        s = sub.add_parser(name)
        s.add_argument("out", type=Path)
        s.add_argument("--cut", choices=CUTS, default="text")
        if name == "show":
            s.add_argument("text")
            s.add_argument("--ink", default="#F4EFE0"), s.add_argument("--ground"), s.add_argument("--shadow"), s.add_argument("--zoom", type=int, default=1)
        if name == "pack":
            s.add_argument("--id", default="moc:text"), s.add_argument("--replace", action="store_true", help="also as the normal font of the game")
    a = parser.parse_args(argv)
    if a.do == "show":
        picture(a.text, a.cut, a.ink, a.ground, a.shadow, a.zoom).save(a.out)
    elif a.do == "sheet":
        chars = charset()
        step = 32 if scale(a.cut) == 1 else 20
        picture("\n".join(" ".join(chars[i:i + step]) for i in range(0, len(chars), step)), a.cut, ground="#28223A", zoom=3 if scale(a.cut) == 1 else 2).save(a.out)
    elif a.do == "pack":
        for f in pack(a.out, a.id, a.cut, a.replace):
            print(f)
    else:
        print(ttf(a.out, a.cut))
    return 0


if __name__ == "__main__":
    sys.exit(main())
