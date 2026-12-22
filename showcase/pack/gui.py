"""Everything that is drawn by the interface: chest menu, boss bar frame, icons, tooltips, advancement tile."""
from PIL import Image

from art import MAIN, RAMPS, SEASONS, SECOND, Sprite
from items import EMBLEM, emblem

MENU_W, MENU_H, PAD_X, PAD_Y = 216, 200, 20, 16         # the art overhangs a 176x168 chest screen on all sides
LETTERS = {  # 5x7 capitals with small serifs; Vietnamese marks are drawn above or below
    "S": ".###.#...##.....###.....##...#.###.", "P": "####.#...##...#####.#....#....##...", "R": "####.#...##...#####.#.#..#..#.##..#", "I": "###.#..#..#..#..#.###", "N": "#...###..##.#.##.#.##..###...##...#",
    "G": ".###.#...##....#.####...##...#.###.", "U": "#...##...##...##...##...##...#.###.", "M": "#...###.###.#.##.#.##...##...##...#", "E": "#####....#....####.#....#....#####"[:5] + "#....#....####.#....#....#####", "A": "..#...#.#..#.#.#...#######...##...#",
    "T": "#####..#....#....#....#....#...###.", "W": "#...##...##...##.#.##.#.###.###...#", "X": "#...##...#.#.#...#...#.#.#...##...#", "H": "#...##...##...#######...##...##...#", "O": ".###.#...##...##...##...##...#.###.", "D": "####.#...##...##...##...##...#####.",
}
MARKS = {"Â": ("A", "hat", None), "Ạ": ("A", None, "dot"), "Ô": ("O", "hat", None), "Đ": ("D", "bar", None)}
NAMES = {"en": {"spring": "SPRING", "summer": "SUMMER", "autumn": "AUTUMN", "winter": "WINTER"}, "vi": {"spring": "XUÂN", "summer": "HẠ", "autumn": "THU", "winter": "ĐÔNG"}}


def lettering(word, ramp, shade):
    out, x = Sprite(96, 13), 0
    for ch in word:
        base, top, below = MARKS.get(ch, (ch, None, None))
        bits = LETTERS[base]
        w = len(bits) // 7
        for i, bit in enumerate(bits):
            if bit == "#":
                out.set(x + 1 + i % w, 3 + i // w, ramp, 5 if i // w < 4 else 4)
        if top == "hat":
            out.set(x + 2, 1, ramp, 5), out.set(x + 3, 0, ramp, 5), out.set(x + 4, 1, ramp, 5)
        if top == "bar":
            out.set(x, 6, ramp, 5), out.set(x + 2, 6, ramp, 5)
        if below:
            out.set(x + 3, 11, ramp, 5)
        x += w + 1
    out.w = x + 1
    return out.outline(shade, 0)


class Canvas(Sprite):
    def rect(self, x, y, w, h, ramp, level):
        for i in range(w):
            for j in range(h):
                self.set(x + i, y + j, ramp, level)

    def inset(self, x, y, w, h, ramp, fill, low=-2, high=1):
        """A pressed-in panel: dark top-left rim, light bottom-right rim."""
        self.rect(x, y, w, h, ramp, fill)
        for i in range(w):
            self.set(x + i, y, ramp, fill + low), self.set(x + i, y + h - 1, ramp, fill + high)
        for j in range(h):
            self.set(x, y + j, ramp, fill + low), self.set(x + w - 1, y + j, ramp, fill + high)


SPRIG = {
    "spring": ["...........5.5....", "....5.5...55.55...", "...55.55..554554..", "...554455bb4A45...", "....4A4.bb.545....", "...55455b..5.5..e.", "....5.5bb......de.", "......bb.....cdd..", ".5.5.bb..bbbcdc...", "5545bb.bbb..cc....", ".4A4bbbb..........", "5545bb......5.5...", ".5.bb......55455..", "...b........4A4...", "..bb.......55455..", "..b.........5.5..."],
    "summer": ["......b...b.......", ".b....bb.bb....b..", "..bb...cc....bb...", "...bbccddddccb....", "....cdeeeeedc.....", "bbb.deeffeeed..bbb", "..bcdeffffeedcbb..", "...cdeffffeedc....", "..bcdeeffeeedcbb..", "bbb.deeeeeed..bbb.", "....cdeeeedc......", "...bbccddccbb.....", "..bb...cc...bb....", ".b....bb.bb...b...", "......b...b......."],
    "autumn": ["........4.........", ".......44.4.......", "...4...454.....4..", "...43.4454..4.44..", "..44543454344543..", "...4454c5434c43...", ".444354cc4cc343...", "..34454ccc433344..", "...333cc33343.....", ".....3c..33...4...", "..4..c.......444..", ".444.c.....4454c4.", "4454cc......43c3..", ".43c3......3c.4...", "..c........c......"],
    "winter": ["........5.........", ".....5..4..5......", "......4.4.4.......", ".......454........", "..5....444....5...", "...4.5..4..5.4....", "....444.4.444.....", ".5444444544444445.", "....444.4.444.....", "...4.5..4..5.4....", "..5....444....5...", ".......454........", "......4.4.4.......", ".....5..4..5......", "........5........."],
}
SPRIG_RAMPS = {"spring": ["petal", "wood", "gold", "gold"], "summer": ["teal", "gold", "gold", "gold"], "autumn": ["autumn", "wood", "gold", "gold"], "winter": ["ice", "night", "gold", "gold"]}


def sprig(season):
    ramps = list(SPRIG_RAMPS[season])
    s = Sprite(20, 18).text(SPRIG[season], 1, 1, ramps)
    if season == "spring":                       # leaves share letters with wood in the drawing: the light ones are green
        s.px = {p: ("leaf", l, d) if r == "wood" and l > 1 else (r, l, d) for p, (r, l, d) in s.px.items()}
    return s.outline()


def menu():
    """Background for a three-row chest. Slot (column, row) sits at 8+18*column, 18+18*row inside the screen."""
    c = Canvas(MENU_W, MENU_H)
    ox, oy = PAD_X, PAD_Y
    x0, y0, w, h = ox - 6, oy - 6, 188, 180
    c.rect(x0, y0, w, h, "wood", 0)                                        # wooden frame, three tones and pegs
    c.rect(x0 + 1, y0 + 1, w - 2, h - 2, "wood", 3)
    for i in range(w - 2):
        c.set(x0 + 1 + i, y0 + 1, "wood", 4 + (i % 9 == 0)), c.set(x0 + 1 + i, y0 + h - 2, "wood", 2)
        c.set(x0 + 1 + i, y0 + 3, "wood", 3 - (i % 13 < 5)), c.set(x0 + 1 + i, y0 + h - 4, "wood", 3 - (i % 11 < 6))
    for j in range(h - 2):
        c.set(x0 + 1, y0 + 1 + j, "wood", 4), c.set(x0 + w - 2, y0 + 1 + j, "wood", 2)
        c.set(x0 + 3, y0 + 1 + j, "wood", 3 - (j % 12 < 5)), c.set(x0 + w - 4, y0 + 1 + j, "wood", 3 - (j % 10 < 5))
    c.rect(ox - 1, oy - 1, 178, 170, "wood", 0)
    c.rect(ox, oy, 176, 168, "paper", 4)
    for x, y in ((ox, oy), (ox + 175, oy), (ox, oy + 167), (ox + 175, oy + 167)):
        c.set(x, y, "wood", 0)
    for i in range(176):                                                    # paper edge
        c.set(ox + i, oy, "paper", 5), c.set(ox + i, oy + 167, "paper", 2)
    c.rect(ox + 6, oy + 15, 164, 1, "paper", 2)
    # four season cards, two columns each, with the middle column between them
    for n, season in enumerate(SEASONS):
        col = (0, 2, 5, 7)[n]
        ramp = {"winter": "ice"}.get(season, MAIN[season])
        x, y = ox + 7 + 18 * col, oy + 17
        c.rect(x, y, 36, 54, ramp, 2)
        for cx in range(2):
            for cy in range(3):
                c.inset(x + 18 * cx, y + 18 * cy, 18, 18, ramp, 1, -1, 2)
                for k in range(16):                                         # a dark well with a lit floor: every item stands out
                    c.set(x + 18 * cx + 1 + k, y + 18 * cy + 16, ramp, 2)
                mark = Sprite(5, 5).text([".4.4.", "44444", ".444.", "44.44", "....."] if season == "spring" else ["..4..", ".444.", "44444", ".444.", "..4.."] if season == "summer" else ["..4..", "4.4.4", ".444.", "..4..", "..4.."] if season == "autumn" else ["4.4.4", ".444.", "44444", ".444.", "4.4.4"], 0, 0, [ramp] * 4)
                mark.px = {p: (r, 2, d) for p, (r, _, d) in mark.px.items()}
                c.paste(mark, x + 18 * cx + 6, y + 18 * cy + 6)
    for cy in range(3):
        c.inset(ox + 7 + 72, oy + 17 + 18 * cy, 18, 18, "wood", 2, -1, 2)
    for row in range(3):                                                    # player inventory and hotbar
        for col in range(9):
            c.inset(ox + 7 + 18 * col, oy + 85 + 18 * row, 18, 18, "paper", 3)
    for col in range(9):
        c.inset(ox + 7 + 18 * col, oy + 143, 18, 18, "sand", 3)
    for season, at in {"spring": (0, 0), "summer": (MENU_W - 20, 0), "autumn": (MENU_W - 20, MENU_H - 18), "winter": (0, MENU_H - 18)}.items():
        c.paste(sprig(season), *at)
    return c.image()


BAR_W, BAR_H = 218, 24


def bar_frame(season, lang):
    """Sits over the vanilla boss bar: rows 12..16 stay open so the real progress bar shows through."""
    main, second = MAIN[season], SECOND[season]
    frame = {"spring": "leaf", "summer": "sand", "autumn": "gold", "winter": "night"}[season]
    c = Canvas(BAR_W, BAR_H)
    left = (BAR_W - 182) // 2
    c.rect(left - 3, 9, 188, 11, frame, 0), c.rect(left - 2, 10, 186, 9, frame, 3)
    for i in range(186):
        c.set(left - 2 + i, 10, frame, 4), c.set(left - 2 + i, 18, frame, 1 if season != "winter" else 2)
    c.rect(left - 1, 11, 184, 7, frame, 0)
    for x in range(left, left + 182):
        for y in range(12, 17):
            c.px.pop((x, y), None)
    word = lettering(NAMES[lang][season], "paper", main if season != "winter" else "night")
    half = word.w // 2 + 9
    for y in range(0, 12):                                                  # name plate with cut corners
        reach = half - (y in (0, 11)) * 2 - (y in (1, 10))
        for x in range(BAR_W // 2 - reach, BAR_W // 2 + reach):
            edge = y in (0, 11) or x in (BAR_W // 2 - reach, BAR_W // 2 + reach - 1)
            c.set(x, y, main, 0 if edge else (3 if y < 3 else 2 if y < 9 else 1) if season != "winter" else 2)
    c.paste(word, BAR_W // 2 - word.w // 2, 0)
    sign = Sprite(11, 11).paste(emblem(season), 1, 1).outline()
    c.paste(sign, left - 13, 9), c.paste(sign, left + 182 + 2, 9)
    return c.image()


def bar(progress):
    """182x5 track for the white boss bar: neutral ivory and gold so it fits every season."""
    c = Canvas(182, 5)
    for x in range(182):
        for y in range(5):
            if progress:
                c.set(x, y, "gold", (4, 5, 4, 3, 2)[y] - (x % 26 == 25))
            else:
                c.set(x, y, "ink", (1, 2, 2, 3, 3)[y] + (x % 26 == 25))
    return c.image()


def tooltip(season):
    """Background and frame for the tooltip_style component, both nine-sliced from 48x48 with a 16 px border.
    The game draws them 12 px outside the text box; the outer 6 px stay clear for ornaments."""
    dark = {"spring": ("petal", 0), "summer": ("teal", 0), "autumn": ("autumn", 0), "winter": ("night", 1)}[season]
    line = {"spring": "petal", "summer": "teal", "autumn": "gold", "winter": "ice"}[season]
    size = 48
    back = Image.new("RGBA", (size, size))
    low, high = RAMPS[dark[0]][dark[1]], RAMPS["ink"][0]
    for y in range(7, size - 7):
        for x in range(7, size - 7):
            t = min(1, (y - 7) / 10)
            back.putpixel((x, y), tuple(round(a * (0.8 - 0.35 * t) + b * (0.2 + 0.35 * t)) for a, b in zip(low, high)) + (244,))
    f = Canvas(size, size)
    a, b = 7, size - 8
    for i in range(a, b + 1):
        f.set(i, a, line, 4), f.set(i, b, line, 2), f.set(a, i, line, 4 if i < 20 else 3), f.set(b, i, line, 3 if i < 28 else 2)
    for i in range(a + 1, b):
        f.set(i, a - 1, dark[0], 0), f.set(i, b + 1, dark[0], 0), f.set(a - 1, i, dark[0], 0), f.set(b + 1, i, dark[0], 0)
    sign = Sprite(11, 11).paste(emblem(season), 1, 1).outline()
    f.paste(sign, 2, 2)
    bead = Sprite(5, 5).text([".4.", "453", ".3."], 1, 1, [line] * 4).outline()
    for x, y in ((b - 2, a - 2), (a - 2, b - 2), (b - 2, b - 2)):
        f.paste(bead, x, y)
    return back, f.image()


def tile():
    """Seamless 16x16 background of the advancement screen: night cloth with one small sign per season."""
    s = Canvas(16, 16)
    s.rect(0, 0, 16, 16, "night", 1)
    for x in range(16):
        for y in range(16):
            if (x + y) % 8 == 0 or (x - y) % 8 == 0:
                s.set(x, y, "night", 2)
    for (x, y), ramp in {(4, 0): "petal", (12, 0): "teal", (4, 8): "autumn", (12, 8): "ice"}.items():
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            s.set((x + dx) % 16, (y + dy) % 16, ramp, 3 if (dx, dy) == (0, 0) else 1)
    return s.image()


ICONS = {"spring": None, "summer": None, "autumn": None, "winter": None,
         "petals": (["..5.5....", ".554455..", "554C4455.", ".54C4454.", "..55455..", "...5.5...", "........."], ["petal", "gold", "gold", "gold"]),
         "heart": ([".44.33...", "4544333..", "4443332..", ".44332...", "..332....", "...2.....", "........."], ["coral"] * 4),
         "clock": ([".fee.....", "e4c4d....", "f4c4d....", "e4ccd....", "d444c....", ".dcc.....", "........."], ["paper", "gold", "gold", "gold"])}


def icon(name):
    if ICONS[name] is None:
        return emblem(name).image()
    rows, ramps = ICONS[name]
    return Sprite(9, 9).text(rows, 0, 1, ramps).image()
