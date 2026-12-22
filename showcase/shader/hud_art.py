"""The HUD of Server Effects: one set, cut from the same plank. Dark oak, a brass strap, light from the upper left.

Everything stands on the pixel grid by hand: grain, chips, nails and icons are typed. Ramps come from scripts/pack_art.py.
Pictures are (width, height, RGBA bytes); gauges hold two pictures, the empty one above the full one.
"""
from pack_art import RAMPS

WOOD, BRASS, INK, BLOOD, ICE, LEAF, GOLD, PETAL, PAPER, TEAL = (RAMPS[n] for n in ("wood", "brass", "ink", "blood", "ice", "leaf", "gold", "petal", "paper", "teal"))


class Pic:
    def __init__(self, w, h):
        self.w, self.h, self.px = w, h, {}

    def dot(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[x, y] = c

    def row(self, x, y, text, ramps, clear=False):
        """0-5 steps of the first ramp, a-f of the second, A-F of the third, u-z of the fourth. '.' nothing, '_' a hole."""
        for i, ch in enumerate(text):
            for base, ramp in zip("0aAu", ramps):
                k = ord(ch) - ord(base)
                if 0 <= k < 6:
                    self.dot(x + i, y, ramp[k])
            if ch == "_":
                self.px.pop((x + i, y), None)

    def rows(self, x, y, text, *ramps):
        for j, line in enumerate(text):
            self.row(x, y + j, line, ramps)

    def bytes(self):
        return b"".join(bytes((*self.px[x, y], 255)) if (x, y) in self.px else bytes(4) for y in range(self.h) for x in range(self.w))

    def out(self):
        return self.w, self.h, self.bytes()


def plank(p, x, y, w, h, grain, chips=(), nails=()):
    """A board: lit upper edge, dark lower edge, grain lines (row, from, to), chips (x, 'top' or 'low', length), nails."""
    for j in range(h):
        for i in range(w):
            rim = i in (0, w - 1) or j in (0, h - 1)
            c = 0 if rim else 4 if j == 1 else 1 if j == h - 2 else 3 if i == 1 else 2
            p.dot(x + i, y + j, INK[1] if rim else WOOD[c])
    for j, a, b in grain:
        for i in range(a, b):
            p.dot(x + i, y + j, WOOD[1 if (i - a) not in (0, b - a - 1) else 2])
            if i % 9 == 4:
                p.dot(x + i, y + j - 1, WOOD[3])
    for i, side, n in chips:
        for k in range(n):
            j = 0 if side == "top" else h - 1
            p.px.pop((x + i + k, y + j), None)
            p.dot(x + i + k, y + j + (1 if side == "top" else -1), INK[1])
    for i, j in nails:
        p.dot(x + i, y + j, BRASS[4]), p.dot(x + i + 1, y + j, BRASS[2]), p.dot(x + i, y + j + 1, BRASS[2]), p.dot(x + i + 1, y + j + 1, INK[1])


HEART = ["..11...11..", ".1431.1321.", "144332332211"[:11], "14433333221", "13333333221", ".133333221.", "..1333221..", "...13221...", "....121....", ".....1....."]
DROP = ["....1....", "...141...", "...1431..", "..14331..", "..143321.", ".1433321.", ".1433221.", ".1332221.", "..12221..", "...111..."]


def plate():
    """Shelf at the lower left: a board with two grooves and a carved medallion that overlaps it. 105 x 31, so that it ends before the hotbar on the narrowest screen."""
    p = Pic(105, 31)
    plank(p, 13, 4, 91, 23, ((4, 22, 58), (4, 69, 84), (11, 30, 44), (11, 62, 88), (20, 25, 51), (20, 74, 80)), ((40, "top", 3), (69, "low", 4), (84, "top", 2)), ((86, 3), (86, 18)))
    for x0, y0, w, h in ((30, 9, 68, 6), (30, 18, 54, 5)):              # grooves for the bars
        for j in range(h):
            for i in range(w):
                p.dot(x0 + i, y0 + j, INK[0] if j == 0 or i == 0 else WOOD[0] if j < h - 1 else WOOD[3])
    disc = [(10, 0), (8, 1), (6, 2), (5, 3), (4, 4), (3, 5), (2, 6), (2, 7), (1, 8), (1, 9)] + [(0, k) for k in range(10, 17)] + [(1, 17), (1, 18), (2, 19), (2, 20), (3, 21), (4, 22), (5, 23), (6, 24), (8, 25), (10, 26)]
    for a, y in disc:                                                    # medallion, a slice of the branch with its bark
        for x in range(a, 27 - a):
            d = ((x - 13) ** 2 + (y - 13) ** 2) ** 0.5
            lit = x + y < 23
            p.dot(x, y + 2, INK[1] if x in (a, 26 - a) or y in (0, 26) else WOOD[1 if not lit else 2] if d > 11 else WOOD[4 if lit else 3] if d > 10 else WOOD[3] if d > 6.6 or not 5.6 < d < 6.6 else WOOD[2])
    p.rows(8, 9, HEART, [INK[1], BLOOD[0], BLOOD[2], BLOOD[3], BLOOD[4], BLOOD[5]])
    p.rows(20, 0, ["....55...", "..54453..", ".5443332.", "544333211", ".33322..1"], LEAF)      # one leaf still grows on it
    return p.out()


def liquid(w, h, ramp, lights):
    """Fill of a groove: flat colour, one light row broken by typed gaps, a dark foot. Empty: nothing, the groove shows."""
    p = Pic(w, h * 2)
    for y in range(h):
        for x in range(w):
            p.dot(x, h + y, ramp[4 if y == 0 and not any(a <= x < b for a, b in lights) else 2 if y == h - 1 else 3])
    return p.out()


TAG = ["....11111111....", "...1444444421...", "..144333333221..", ".14333333333221.", ".14333333333221.", ".14333333333221.", ".14333333333221.", ".14333333333221.", ".14333333333221.", ".14333333333221.", ".14333333333221.", ".14333333333221.",
       ".14333333333221.", ".13333333332221.", ".13333333322221.", "..122222222211..", "...1111111111..."]
FEATHER = ["........5.", ".....5544.", "....55443.", "...554433.", "..5544332.", "..544332..", ".544333...", ".5432.....", ".2........", "1........."]
BLOOM = ["...55.....", "..5445.55.", "..5443544.", ".55343443.", "54433a3322", "5443aba332", ".333a3a32.", "..4433443.", ".5443.332.", "..33......"]


def tag(icon, ramp, second):
    """A wooden tag on a cord. While it recharges the icon is only carved, then its colour comes back clockwise. 20 x 24."""
    p = Pic(20, 48)
    for full in (0, 1):
        o = full * 24
        p.rows(8, o, ["1.1", "3.2", ".3.", ".2.", ".2."], [INK[1], PAPER[1], PAPER[2], PAPER[3], PAPER[4], PAPER[5]])
        p.rows(2, o + 5, TAG, [INK[0], INK[1], WOOD[1], WOOD[2] if full else WOOD[1], WOOD[4] if full else WOOD[2], WOOD[5]])
        p.dot(9, o + 7, INK[1]), p.dot(10, o + 7, INK[1])
        if full:
            p.rows(5, o + 9, icon, ramp, second)
        else:
            for j, line in enumerate(icon):
                for i, ch in enumerate(line):
                    if ch != ".":
                        p.dot(5 + i, o + 9 + j, WOOD[0] if ch in "345" else INK[1])
                        if j + 1 < len(icon) and icon[j + 1][i] == ".":
                            p.dot(5 + i, o + 10 + j, WOOD[3])
    return p.out()


HAMMER = ["..1111111111....", ".155444433331...", "15443333333221..", "15433333333221..", "14333333332221..", ".1222222222211..", "..111113311111..", "......1ba1......", "......1ba1......", "......1ba1......", "......1cb1......", "......1ba1......", "......1ba1......", ".......11......."]


def boss_frame():
    """Iron strap over a beam, with Rowan's hammer on it. 196 x 20."""
    p = Pic(196, 20)
    plank(p, 6, 3, 188, 13, ((3, 34, 71), (3, 96, 118), (9, 50, 66), (9, 120, 171)), ((60, "low", 5), (141, "top", 3), (163, "low", 2)))
    for j in range(7):
        for i in range(162):
            p.dot(26 + i, 6 + j, INK[0] if j == 0 or i == 0 else WOOD[0] if j < 6 else WOOD[3])
    for x0 in (20, 187):                                                 # straps
        for j in range(2, 17):
            for i in range(5):
                p.dot(x0 + i, j, INK[1] if i in (0, 4) or j in (2, 16) else BRASS[4 if i == 1 else 3 if j < 12 else 2])
        p.dot(x0 + 2, 5, BRASS[5]), p.dot(x0 + 2, 6, BRASS[1]), p.dot(x0 + 2, 12, BRASS[5]), p.dot(x0 + 2, 13, BRASS[1])
    p.rows(1, 3, HAMMER, [INK[0], INK[1], (0x4A, 0x52, 0x72), (0x7A, 0x86, 0xA6), (0xA9, 0xB6, 0xCC), (0xE6, 0xEC, 0xF4)], [WOOD[4], WOOD[3], WOOD[2]] * 2)
    return p.out()


POUCH = ["....ab.a....", "....1ba1....", "...134321...", "....1221....", "...144321...", "..14433321..", ".1443333221.", ".144ab33221.", ".143bc32221.", ".1333332221.", "..12222211..", "...111111..."]


def pouch():
    p = Pic(12, 12)
    p.rows(0, 0, POUCH, [INK[0], INK[1], WOOD[1], WOOD[3], WOOD[4], WOOD[5]], [GOLD[4], GOLD[3], GOLD[1]] * 2)
    return p.out()


# ---- the sign that Rowan burns into the ground: his hammer over a split oak leaf -----------------------------------------
def rowan_sign(s, x, y):
    """Draws into a sheet of effect_sheets.py, box 80 x 80."""
    from effect_sheets import CHAR, INK as DARK, polygon, stroke
    s.box("sign", x, y, 80, 80)
    leaf = [(40, 4), (45, 13), (54, 10), (53, 21), (64, 22), (59, 32), (70, 38), (60, 44), (64, 55), (52, 55), (49, 66), (42, 60), (39, 72), (35, 60), (27, 65), (27, 54), (15, 55), (20, 45), (9, 40), (19, 33), (14, 22), (26, 23), (25, 11), (34, 14)]
    polygon(s, [(x + a, y + b) for a, b in leaf], CHAR, 0.10)
    polygon(s, [(x + 40 + (a - 40) * 0.86, y + 39 + (b - 39) * 0.86) for a, b in leaf], 1, 0.2)
    for a, b in (((40, 10), (40, 70)), ((40, 24), (51, 17)), ((40, 24), (29, 18)), ((40, 36), (58, 29)), ((40, 36), (20, 31)), ((40, 48), (58, 41)), ((40, 48), (21, 43)), ((40, 57), (52, 51)), ((40, 57), (29, 53))):
        stroke(s, [(x + a[0], y + a[1]), (x + b[0], y + b[1])], (2, 1), DARK, birth=(0.25, 0.4))
    head = [(12, 24), (17, 17), (52, 9), (59, 13), (63, 26), (59, 32), (24, 41), (17, 37)]      # the hammer lies askew over it
    polygon(s, [(x + a + 2, y + b + 2) for a, b in head], DARK, 0.45)
    polygon(s, [(x + a, y + b) for a, b in head], DARK, 0.45)
    polygon(s, [(x + 38 + (a - 38) * 0.88, y + 25 + (b - 25) * 0.84) for a, b in head], 3, 0.5)
    polygon(s, [(x + a, y + b) for a, b in ((17, 22), (52, 13), (56, 15), (57, 18), (20, 28))], 4, 0.52)
    stroke(s, [(x + 20, y + 23), (x + 50, y + 15)], (1, 1), 5, birth=(0.52, 0.6))
    for t, w, c in ((0, 9, DARK), (0, 6, 2), (-1.5, 2.4, 4)):
        stroke(s, [(x + 42 + t, y + 34), (x + 50 + t, y + 56), (x + 55 + t, y + 74)], (w, w, w), c, birth=(0.55, 0.9))
    for a, b in ((47, 47), (51, 58)):                                    # binding on the handle
        stroke(s, [(x + a - 4, y + b + 1), (x + a + 5, y + b - 2)], (2, 2), DARK, birth=(0.9, 0.95))


def rowan_sheet():
    """The kit's rim, ground and dust, and Rowan's own sign."""
    import effect_sheets as sheets
    s = sheets.Sheet()
    sheets.rim(s), sheets.ground(s, 0, 18)
    rowan_sign(s, 0, 84)
    sheets.dust(s)
    return s
