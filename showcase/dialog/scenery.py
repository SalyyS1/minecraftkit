"""Header landscapes, the travel map and 24x24 icons of the Four Seasons dialogs, drawn from shapes."""
import math
import random

from pack_art import Sprite, icon
from portrait_kit import Canvas

RIM = {"spring": "petal", "summer": "sand", "autumn": "gold", "winter": "ice"}

STRIP = (276, 36)


def bands(c, levels):
    """Flat colour bands with a dithered seam, the pixel-art way to make a gradient."""
    y = 0
    for (name, level, height), nxt in zip(levels, levels[1:] + [None]):
        c.rect(0, y, c.w, height, name, level)
        y += height
        if nxt:
            for x in range(0, c.w, 2):
                c.set(x + y % 2, y - 1, nxt[0], nxt[1])
    return c


def hills(c, base, height, step, name, level, seed, inside=None):
    r = random.Random(seed)
    a, b = r.random() * 6, r.random() * 6
    for x in range(c.w):
        top = base - height * (0.5 + 0.35 * math.sin(x / step + a) + 0.15 * math.sin(x / step * 2.7 + b))
        for y in range(round(top), c.h):
            c.set(x, y, name, level + (1 if y == round(top) else 0))
    return c


def cherry(c, x, y, r=8):
    c.rect(x - 1, y - 2, 3, r + 2, "wood", 1), c.rect(x - 1, y - 2, 1, r + 2, "wood", 3)
    for dx, dy, s in ((-r * .7, 0, .75), (r * .7, 0, .75), (0, -r * .5, 1)):
        c.ellipse(x + dx, y - r * .7 + dy, r * s, r * s * .75, "petal", 1)
    for dx, dy, s in ((-r * .7, 0, .75), (r * .7, 0, .75), (0, -r * .5, 1)):
        c.ellipse(x + dx - 1, y - r * .7 + dy - 1, r * s - 1, r * s * .75 - 1, "petal", 3)
    for i in range(7):
        c.set(round(x - r + i * r * .33), round(y - r * 1.2 + (i * 5 % 7)), "petal", 5 if i % 2 else 4)


def pine(c, x, y, h=12, snow=True):
    c.rect(x, y - 1, 2, 3, "wood", 1)
    for i in range(h):
        w = (i % 5) + i // 4
        for dx in range(-w, w + 1):
            c.set(x + dx, y - h + i, "snow" if snow and i % 5 < 2 else "leaf", (4 if dx < 0 else 2) if snow and i % 5 < 2 else (2 if dx < 0 else 1))


def palm(c, x, y, h=14):
    for i in range(h):
        c.rect(round(x + math.sin(i / h * 1.4) * 4), y - i, 2, 1, "wood", 4 if i % 3 else 2)
    tx, ty = round(x + math.sin(1.4) * 4), y - h
    for dx, dy in ((-9, 3), (-7, -3), (0, -5), (7, -3), (9, 3)):
        c.line([(tx, ty), (tx + dx // 2, ty + dy // 2 - 2), (tx + dx, ty + dy)], "leaf", 2), c.line([(tx, ty - 1), (tx + dx // 2, ty + dy // 2 - 3), (tx + dx, ty + dy - 1)], "leaf", 4)
    c.rect(tx, ty + 1, 2, 2, "wood", 2)


def maple(c, x, y, r=7, tone="autumn"):
    c.rect(x - 1, y - 3, 2, r + 1, "wood", 1)
    for dx, dy, s in ((-r * .6, 0, .7), (r * .6, .5, .7), (0, -r * .6, .9)):
        c.ellipse(x + dx, y - r + dy, r * s, r * s * .8, tone, 1)
    for dx, dy, s in ((-r * .6, 0, .7), (r * .6, .5, .7), (0, -r * .6, .9)):
        c.ellipse(x + dx - 1, y - r + dy - 1, r * s - 1, r * s * .8 - 1, tone, 3)
    for i in range(4):
        c.set(round(x - r * .7 + i * r * .4), round(y - r * 1.4 + i % 2 * 2), tone, 5)


def framed(c, season):
    for x in range(c.w):
        c.set(x, 0, "ink", 0), c.set(x, c.h - 1, "ink", 0), c.set(x, 1, RIM[season], 4), c.set(x, c.h - 2, RIM[season], 2)
    for y in range(c.h):
        c.set(0, y, "ink", 0), c.set(c.w - 1, y, "ink", 0)
        if 0 < y < c.h - 1:
            c.set(1, y, RIM[season], 4), c.set(c.w - 2, y, RIM[season], 2)
    return c


def strip(season, w=STRIP[0], h=STRIP[1]):
    c, r = Canvas(w, h), random.Random(season)
    if season == "spring":
        bands(c, [("ice", 4, 9), ("ice", 5, 9), ("petal", 5, 30)])
        for x, y in ((40, 7), (150, 5), (222, 9)):
            c.ellipse(x, y, 11, 2, "snow", 5).ellipse(x + 5, y - 2, 6, 2, "snow", 5)
        hills(c, 26, 10, 21, "leaf", 4, 3), hills(c, 31, 8, 15, "leaf", 3, 5)
        c.ellipse(138, 33, 34, 4, "ice", 2).ellipse(138, 33, 32, 3, "ice", 4), c.line([(120, 32), (132, 32)], "snow", 5), c.line([(144, 34), (158, 34)], "snow", 5)
        for x, y, s in ((22, 27, 8), (52, 30, 6), (84, 28, 7), (190, 28, 8), (222, 30, 6), (254, 26, 9)):
            cherry(c, x, y, s)
        for _ in range(26):
            c.set(r.randrange(w), r.randrange(6, h - 4), "petal", r.choice((3, 4)))
    elif season == "summer":
        bands(c, [("teal", 4, 8), ("teal", 5, 11), ("gold", 5, 3), ("teal", 3, 14)])
        c.ellipse(206, 16, 9, 9, "gold", 5).ellipse(206, 16, 7, 7, "gold", 4).rect(190, 22, 34, 14, "teal", 3)
        for i, y in enumerate(range(23, 34, 2)):
            for x in range((i * 7) % 11, w, 17):
                c.rect(x, y, 5 + i % 3, 1, "teal", 4 if i % 2 else 2)
            c.rect(202 - i, y, 9 + i, 1, "gold", 5)
        c.polygon([(110, 22), (134, 22), (130, 27), (114, 27)], "wood", 2).line([(110, 22), (134, 22)], "wood", 4).rect(121, 7, 1, 15, "wood", 1).polygon([(123, 8), (133, 19), (123, 19)], "paper", 5).polygon([(119, 10), (113, 19), (119, 19)], "coral", 3)
        c.ellipse(24, 39, 60, 12, "sand", 3).ellipse(22, 38, 57, 10, "sand", 4).ellipse(266, 40, 40, 10, "sand", 3).ellipse(268, 40, 38, 9, "sand", 4)
        palm(c, 26, 31, 17), palm(c, 50, 32, 12), palm(c, 250, 33, 15)
        c.dots([".3.", "343", "3.3"], 70, 30, ["coral"])
    elif season == "autumn":
        bands(c, [("autumn", 1, 7), ("autumn", 2, 8), ("autumn", 4, 7), ("gold", 4, 14)])
        c.ellipse(60, 20, 8, 8, "gold", 5)
        hills(c, 27, 12, 24, "autumn", 1, 8), hills(c, 32, 7, 17, "wood", 2, 4)
        c.polygon([(140, 32), (140, 19), (172, 19), (172, 32)], "wood", 1).polygon([(136, 20), (146, 10), (168, 10), (177, 20)], "blood", 1).line([(137, 19), (146, 10), (167, 10)], "blood", 3)
        c.rect(162, 4, 5, 8, "steel", 1).rect(162, 4, 1, 8, "steel", 3).rect(150, 23, 9, 10, "gold", 3).rect(152, 25, 5, 8, "gold", 5).rect(143, 23, 4, 4, "gold", 4).rect(164, 23, 4, 4, "gold", 4)
        for i, (x, y) in enumerate(((165, 3), (169, 2), (174, 3), (179, 2))):
            c.ellipse(x, y, 2 + i * .5, 1.5, "ink", 4)
        for x, y, s, t in ((18, 30, 7, "autumn"), (40, 32, 6, "gold"), (88, 31, 8, "autumn"), (112, 32, 6, "gold"), (200, 31, 7, "gold"), (226, 32, 6, "autumn"), (254, 30, 8, "autumn")):
            maple(c, x, y, s, t)
        for _ in range(30):
            c.set(r.randrange(w), r.randrange(6, h - 3), *r.choice((("gold", 4), ("autumn", 4), ("gold", 5))))
    else:
        bands(c, [("night", 1, 10), ("night", 2, 10), ("night", 3, 8), ("night", 4, 10)])
        for x in range(20, 190):                              # aurora
            top = 9 + 3 * math.sin(x / 13) + 2 * math.sin(x / 5.3)
            for i in range(9):
                if (x + i) % 3 or i < 4:
                    c.set(x, round(top + i), *(("teal", 4) if i < 2 else ("teal", 3) if i < 5 else ("violet", 2)))
        for _ in range(34):
            c.set(r.randrange(w), r.randrange(2, 18), "snow", r.choice((3, 5)))
        for x, top in ((30, 13), (78, 17), (128, 12), (176, 18), (262, 15)):
            c.polygon([(x - 30, 34), (x, top), (x + 30, 34)], "night", 4).polygon([(x, top), (x + 30, 34), (x + 4, 34)], "night", 2)
            c.polygon([(x - 8, top + 7), (x, top), (x + 8, top + 7), (x + 3, top + 5), (x, top + 8), (x - 4, top + 5)], "snow", 4)
        hills(c, 33, 5, 26, "snow", 4, 2)
        c.rect(206, 20, 22, 12, "steel", 3).rect(206, 20, 4, 12, "steel", 4).ellipse(217, 20, 11, 9, "steel", 3).ellipse(214, 17, 6, 5, "steel", 4).rect(206, 21, 23, 1, "gold", 3).rect(214, 25, 6, 8, "gold", 4)
        c.line([(219, 17), (230, 6)], "gold", 2), c.line([(220, 18), (231, 7)], "gold", 4), c.line([(221, 18), (232, 8)], "gold", 3)
        for x, y, s in ((14, 33, 12), (54, 34, 10), (102, 33, 13), (152, 34, 11), (192, 33, 12), (246, 33, 13), (266, 34, 10)):
            pine(c, x, y, s)
        for _ in range(20):
            c.set(r.randrange(w), r.randrange(4, h - 2), "snow", 5)
    return framed(c, season)


# ---- travel map --------------------------------------------------------------------------------
MAP = (276, 168)
SPOTS = {"spring": (62, 66), "summer": (206, 60), "autumn": (84, 122), "winter": (218, 120)}   # island centres on the map


def island(c, cx, cy, rx, ry, shore, ground, cliff, seed):
    r = random.Random(seed)
    wobble = [r.uniform(.86, 1.06) for _ in range(24)]

    def blob(dx, dy, k, name, level):
        points = []
        for i in range(24):
            a = i / 24 * math.tau
            points.append((round(cx + dx + math.cos(a) * rx * k * wobble[i]), round(cy + dy + math.sin(a) * ry * k * wobble[i])))
        c.polygon(points, name, level)
    blob(0, 5, 1.22, "teal", 3), blob(0, 5, 1.12, "teal", 4), blob(0, 5, 1.0, *cliff), blob(0, 2, 1.0, cliff[0], cliff[1] + 1)
    blob(0, 0, 1.0, *shore), blob(-1, -1, .88, ground[0], ground[1] - 1), blob(-1, -2, .82, *ground)


def travel_map():
    c = Canvas(*MAP)
    c.rect(0, 0, *MAP, "teal", 2)
    r = random.Random(7)
    for _ in range(95):
        x, y = r.randrange(4, MAP[0] - 12), r.randrange(6, MAP[1] - 6)
        c.set(x, y, "teal", 3).set(x + 1, y - 1, "teal", 3).set(x + 2, y - 1, "teal", 3).set(x + 3, y, "teal", 3)
        c.set(x + 1, y + 1, "teal", 1).set(x + 2, y + 1, "teal", 1)
    names = list(SPOTS)
    for a, b in ((0, 1), (1, 3), (3, 2), (2, 0)):                # dotted ferry routes
        (x1, y1), (x2, y2) = SPOTS[names[a]], SPOTS[names[b]]
        mx, my = (x1 + x2) / 2 + (y2 - y1) * .18, (y1 + y2) / 2 - (x2 - x1) * .10
        for i in range(0, 60, 3):
            t = i / 60
            x, y = (1 - t) ** 2 * x1 + 2 * t * (1 - t) * mx + t * t * x2, (1 - t) ** 2 * y1 + 2 * t * (1 - t) * my + t * t * y2 + 4
            c.set(round(x), round(y), "paper", 5).set(round(x) + 1, round(y), "paper", 4)
    (sx, sy), (ux, uy), (ax, ay), (wx, wy) = SPOTS.values()
    island(c, sx, sy, 38, 20, ("sand", 4), ("leaf", 4), ("wood", 2), 11)
    c.ellipse(sx + 10, sy + 4, 11, 4, "ice", 2).ellipse(sx + 10, sy + 3, 10, 3, "ice", 4)
    for dx, dy, s in ((-22, -3, 8), (-4, -9, 7), (20, -6, 7), (-10, 6, 6)):
        cherry(c, sx + dx, sy + dy, s)
    island(c, ux, uy, 40, 18, ("sand", 5), ("sand", 4), ("sand", 1), 23)
    c.ellipse(ux - 4, uy - 1, 20, 7, "leaf", 4)
    palm(c, ux - 22, uy + 3, 17), palm(c, ux + 14, uy + 1, 19), palm(c, ux - 2, uy + 8, 13)
    c.polygon([(ux + 24, uy + 1), (ux + 29, uy - 5), (ux + 34, uy + 1)], "coral", 3).rect(ux + 28, uy + 1, 2, 5, "wood", 3)
    island(c, ax, ay, 40, 19, ("wood", 4), ("gold", 3), ("wood", 1), 31)
    for dx, dy, s, t in ((-26, 0, 7, "autumn"), (-12, -7, 7, "gold"), (22, 1, 7, "autumn"), (-6, 9, 6, "autumn"), (30, -4, 5, "gold")):
        maple(c, ax + dx, ay + dy, s, t)
    c.rect(ax + 1, ay - 10, 14, 9, "wood", 1).polygon([(ax - 2, ay - 10), (ax + 4, ay - 17), (ax + 13, ay - 17), (ax + 18, ay - 10)], "blood", 2).line([(ax - 1, ay - 11), (ax + 4, ay - 17), (ax + 12, ay - 17)], "blood", 4)
    c.rect(ax + 6, ay - 6, 5, 5, "gold", 5).rect(ax + 10, ay - 21, 3, 6, "steel", 1)
    island(c, wx, wy, 38, 20, ("ice", 4), ("snow", 4), ("night", 3), 47)
    c.polygon([(wx - 28, wy + 2), (wx - 10, wy - 24), (wx + 10, wy + 2)], "night", 4).polygon([(wx - 10, wy - 24), (wx + 10, wy + 2), (wx - 6, wy + 2)], "night", 3)
    c.polygon([(wx - 17, wy - 14), (wx - 10, wy - 24), (wx - 3, wy - 14), (wx - 7, wy - 16), (wx - 10, wy - 12), (wx - 13, wy - 16)], "snow", 5)
    c.rect(wx + 13, wy - 7, 13, 9, "steel", 3).ellipse(wx + 19, wy - 7, 6.5, 6, "steel", 4).rect(wx + 13, wy - 6, 13, 1, "gold", 3).line([(wx + 20, wy - 9), (wx + 27, wy - 16)], "gold", 4).rect(wx + 18, wy - 3, 3, 5, "gold", 4)
    pine(c, wx - 24, wy + 9, 11), pine(c, wx + 6, wy + 11, 11), pine(c, wx + 31, wy + 6, 9)
    x, y = 143, 92                                               # compass rose
    c.ellipse(x, y, 11, 11, "teal", 1).ellipse(x, y, 10, 10, "paper", 4).ellipse(x, y, 8, 8, "paper", 5)
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        for i in range(12):
            wide = (12 - i) // 4
            for j in range(-wide, wide + 1):
                c.set(x + dx * i + dy * j, y + dy * i + dx * j, "blood" if (dx, dy) == (0, -1) else "gold", 3 if j <= 0 else 1)
    for px, py in ((132, 34), (262, 150), (20, 150)):            # whale, cloud, boat: small life on the sea
        c.dots(["..44...4", ".4444.44", "44444444", ".5555544"], px, py, ["night"])
    for y in range(MAP[1]):                                      # torn paper edge around the sea
        for x in range(MAP[0]):
            d = min(x, y, MAP[0] - 1 - x, MAP[1] - 1 - y)
            if d == 0:
                c.set(x, y, "wood", 1)
            elif d == 1:
                c.set(x, y, "sand", 3)
            elif d == 2:
                c.set(x, y, "teal", 0)
    return c


# ---- 24x24 pictures ----------------------------------------------------------------------------
def blossom(c, x, y, r=3, ramp="petal"):
    for i in range(5):
        a = -math.pi / 2 + i * math.tau / 5
        c.ellipse(x + math.cos(a) * r, y + math.sin(a) * r, r * .72, r * .72, ramp, 3 if i in (1, 2) else 4)
    c.set(x, y, "gold", 3).set(x - 1, y, "gold", 4).set(x, y - 1, "gold", 5)


def picture(name):
    def draw(c):
        if name == "crown":
            c.ellipse(12, 14, 9, 5, "leaf", 1).ellipse(12, 13, 9, 5, "leaf", 3)
            for y in range(24):
                for x in range(24):
                    if ((x - 12) / 6) ** 2 + ((y - 14) / 2.6) ** 2 <= 1:
                        c.clear(x, y)
            for x, y, r, k in ((5, 10, 2.6, "petal"), (12, 7, 3.2, "petal"), (19, 10, 2.6, "petal"), (8, 18, 2.4, "snow"), (16, 18, 2.6, "petal")):
                blossom(c, x, y, r, k)
        elif name == "rod":
            c.line([(3, 21), (19, 3)], "wood", 2), c.line([(3, 20), (18, 3)], "wood", 4), c.line([(3, 22), (6, 19)], "coral", 2), c.line([(2, 21), (5, 18)], "coral", 4)
            c.line([(19, 3), (21, 9), (21, 15)], "snow", 5), c.ellipse(8, 17, 2.4, 2.4, "steel", 3), c.set(7, 16, "steel", 5)
            c.dots(["..44..4", ".44544.", "4454333", ".44333.", "..33..3"], 15, 16, ["teal"])
        elif name == "pick":
            c.line([(4, 21), (16, 9)], "wood", 1), c.line([(4, 20), (16, 8)], "wood", 3), c.line([(3, 20), (15, 8)], "wood", 5)
            c.polygon([(5, 4), (12, 3), (18, 7), (21, 12), (21, 19), (18, 13), (13, 8)], "gold", 3), c.line([(5, 4), (12, 3), (18, 7), (21, 12)], "gold", 5), c.line([(12, 8), (17, 12), (20, 18)], "autumn", 2)
            for x, y in ((8, 9), (22, 7), (17, 18), (3, 11)):
                c.set(x, y, "autumn", 4)
        elif name == "glass":
            for i in range(17):
                w = 1 if i < 6 else 2 if i < 11 else 3
                for j in range(-w, w + 1):
                    c.set(4 + i - j // 2 * 0 + (j if j > 0 else 0), 20 - i + (j if j < 0 else 0) + 0, "gold" if i in (0, 1, 5, 6, 10, 11, 15, 16) else "night", 4 - max(0, j) if i in (0, 1, 5, 6, 10, 11, 15, 16) else 4 - max(0, j))
            c.ellipse(20, 3, 2, 2, "ice", 4), c.set(19, 2, "snow", 5)
            c.dots(["..5..", "..4..", "55455", "..4..", "..5.."], 3, 3, ["gold"])
        elif name == "map":
            c.polygon([(2, 6), (8, 3), (15, 6), (21, 3), (21, 18), (15, 21), (8, 18), (2, 21)], "paper", 4), c.polygon([(8, 3), (15, 6), (15, 21), (8, 18)], "paper", 3)
            c.ellipse(7, 10, 3, 2, "leaf", 3), c.ellipse(17, 14, 3, 2, "leaf", 3), c.line([(7, 14), (10, 15), (13, 11)], "blood", 3), c.dots(["33.33", ".333.", "..3..", ".333.", "33.33"], 13, 6, ["blood"])
        elif name == "bag":
            c.ellipse(12, 15, 8, 7, "wood", 3).ellipse(10, 13, 5, 4, "wood", 4).ellipse(16, 18, 4, 3, "wood", 2, "wood").polygon([(8, 3), (16, 3), (14, 8), (10, 8)], "wood", 3).rect(8, 8, 9, 2, "gold", 3)
            blossom(c, 12, 15, 2.6)
        elif name == "quests":
            c.rect(5, 3, 15, 18, "paper", 4).rect(5, 3, 1, 18, "paper", 5).rect(19, 4, 1, 17, "paper", 2).ellipse(5, 4, 2, 2, "paper", 3).ellipse(20, 20, 2, 2, "paper", 3)
            for i, (w, ok) in enumerate(((8, 1), (6, 1), (8, 0))):
                c.rect(11, 7 + i * 4, w - 1, 1, "wood", 2), c.dots(["..4", "4.4", ".4."], 7, 6 + i * 4, ["leaf"]) if ok else c.rect(7, 6 + i * 4, 3, 3, "gold", 3)
        elif name == "card":
            c.rect(2, 5, 20, 15, "ice", 2).rect(3, 6, 18, 13, "ice", 4).rect(3, 6, 18, 3, "night", 3).rect(5, 10, 6, 7, "paper", 4).ellipse(8, 12, 1.6, 1.6, "fair", 3).rect(6, 15, 5, 2, "coral", 3)
            for y in (11, 13, 15):
                c.rect(13, y, 7 if y != 15 else 4, 1, "night", 4)
        elif name == "gift":
            c.rect(3, 10, 18, 11, "coral", 2).rect(3, 10, 8, 11, "coral", 3).rect(2, 7, 20, 4, "coral", 3).rect(2, 7, 20, 1, "coral", 5).rect(10, 7, 4, 14, "gold", 4).rect(13, 8, 1, 13, "gold", 2)
            c.ellipse(8, 5, 3.4, 2.4, "gold", 4).ellipse(16, 5, 3.4, 2.4, "gold", 3).ellipse(8, 5, 1.4, .8, "gold", 1).ellipse(16, 5, 1.4, .8, "gold", 1)
        elif name == "stars":
            pts = [(4, 18), (9, 12), (7, 4), (16, 7), (20, 15)]
            c.ellipse(12, 12, 10, 10, "night", 1).ellipse(11, 11, 8, 8, "night", 2), c.line(pts, "ice", 2)
            for x, y in pts:
                c.set(x, y, "snow", 5), [c.set(x + a, y + b, "ice", 4) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        elif name == "guide":
            c.polygon([(2, 5), (11, 7), (11, 20), (2, 18)], "paper", 4).polygon([(21, 5), (12, 7), (12, 20), (21, 18)], "paper", 3).line([(2, 19), (11, 21), (12, 21), (21, 19)], "blood", 2).rect(11, 7, 2, 14, "blood", 1)
            for y in (9, 12, 15):
                c.line([(4, y - 1), (9, y)], "wood", 2), c.line([(14, y), (19, y - 1)], "wood", 2)
        elif name == "world":
            c.ellipse(12, 12, 9, 9, "teal", 2).ellipse(11, 11, 7, 7, "teal", 3, "teal").ellipse(8, 9, 3, 3, "leaf", 3, "teal").ellipse(16, 15, 3, 3, "leaf", 2, "teal").ellipse(15, 6, 2, 1.4, "leaf", 4, "teal"), c.set(7, 6, "teal", 5), c.set(8, 5, "teal", 5)
        else:
            raise ValueError(name)

    def sized(c):
        draw(c)
    c = Canvas(24, 24)
    sized(c)
    return c.outline("ink")


def logo():
    """The mark of the server for the ESC menu: four quarters, one season each, in a gold ring."""
    c = Canvas(41, 41)
    c.ellipse(20, 20, 20, 20, "ink", 0).ellipse(20, 20, 19, 19, "gold", 2).ellipse(19, 19, 18, 18, "gold", 4, "gold").ellipse(20, 20, 16, 16, "ink", 0)
    for y in range(41):
        for x in range(41):
            if (x - 20) ** 2 + (y - 20) ** 2 <= 15 ** 2:
                season = ("petal", 2) if x < 20 and y < 20 else ("teal", 2) if y < 20 else ("autumn", 2) if x < 20 else ("night", 3)
                c.set(x, y, *(("gold", 3) if x == 20 or y == 20 else season))
    for name, x, y in (("blossom", 9, 9), ("sun", 23, 9), ("leaf", 9, 23), ("flake", 23, 23)):
        c.paste(Sprite(11, 11).paste(icon(name), 1, 1).outline("ink"), x - 1, y - 1)
    return c
