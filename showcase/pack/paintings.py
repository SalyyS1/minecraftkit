"""Four paintings of the same tree. Each is 48x64 pixels, 3x4 blocks; side by side the horizon and the sun's path continue."""
import math
import random

from art import SEASONS, Sprite

W, H, GROUND = 48, 64, 45
LOOK = {
    "spring": dict(sky=[("teal", 4), ("teal", 5), ("sand", 5), ("petal", 4)], sun=(39, 23, 4, "sand"), sea=("teal", 3), hill="leaf", leaves="petal", ground=("leaf", 3)),
    "summer": dict(sky=[("teal", 3), ("teal", 4), ("teal", 4), ("teal", 5)], sun=(33, 10, 5, "gold"), sea=("teal", 2), hill="teal", leaves="leaf", ground=("leaf", 2)),
    "autumn": dict(sky=[("petal", 2), ("coral", 3), ("autumn", 4), ("gold", 4)], sun=(13, 21, 5, "gold"), sea=("coral", 1), hill="autumn", leaves="autumn", ground=("gold", 2)),
    "winter": dict(sky=[("night", 0), ("night", 1), ("night", 2), ("night", 3)], sun=(10, 11, 4, "snow"), sea=("night", 1), hill="night", leaves="snow", ground=("snow", 3)),
}


def painting(season):
    look, s, rng = LOOK[season], Sprite(W, H), random.Random("tree")      # the same seed: the same tree
    index = SEASONS.index(season)
    horizon = 36
    for y in range(horizon):                                             # sky in four bands with ordered dithering between them
        for x in range(W):
            band = y / horizon * 4 - 0.5
            n = max(0, min(3, int(band)))
            if n < 3 and band - n > (0.35, 0.85, 0.95, 0.6)[(x % 2) + 2 * (y % 2)]:
                n += 1
            s.set(x, y, *look["sky"][n])
    cx, cy, r, ramp = look["sun"]
    for y in range(H):
        for x in range(W):
            d = math.hypot(x - cx, y - cy)
            if d <= r:
                s.set(x, y, ramp, 5 if d < r - 1 else 4)
            elif d <= r + 1.6 and (x + y) % 2 == 0 and y < horizon:
                s.set(x, y, ramp, 4 if season != "winter" else 1)
    if season == "winter":
        for x, y in ((4, 24), (20, 4), (27, 9), (41, 6), (44, 17), (30, 2), (7, 3), (36, 21), (2, 15)):
            s.set(x, y, "snow", 5 if x % 2 else 3)
        for x, y in ((8, 10), (9, 10), (11, 12), (9, 13), (12, 9)):        # craters
            s.set(x, y, "snow", 2)
    else:
        for bx, by, bw in ((5, 9, 9), (26, 16, 11), (40, 5, 7)) if season != "autumn" else ((24, 8, 12), (2, 14, 7), (38, 15, 9)):
            for x in range(bw):
                hump = round(1.6 * math.sin(math.pi * (x + 0.5) / bw))
                for y in range(-hump, 1):
                    s.set(bx + x, by + y, "paper" if season != "autumn" else "petal", 5 if y == -hump else 4)
    for x in range(W):                                                   # far hills run on from panel to panel
        wx = x + index * W
        top = horizon - 3 - round(2.2 * math.sin(wx / 11) + 1.6 * math.sin(wx / 5.3 + 1))
        for y in range(top, horizon):
            s.set(x, y, look["hill"], (2 if y == top else 1) + (season in ("spring", "autumn")))
    for y in range(horizon, H):                                          # water with the light's reflection
        for x in range(W):
            ramp, level = look["sea"]
            wave = (x * 3 + y * 7 + (y // 2) * 5) % 13 == 0
            s.set(x, y, ramp, level + wave)
            if abs(x - cx) <= 1 + (y - horizon) // 5 and (y + x // 3) % 3 == 0:
                s.set(x, y, look["sun"][3], 4)
    gr, gl = look["ground"]                                              # the island
    for x in range(3, 45):
        edge = abs(x - 24) / 21
        top = GROUND + round(3.5 * edge ** 2) - (14 < x < 30)
        bottom = GROUND + round(13 * (1 - edge ** 1.7)) + (x * 7 % 3)
        for y in range(top, bottom + 1):
            deep = y - top
            if deep < 3 - (x % 5 == 0):
                s.set(x, y, gr, gl + (deep == 0) + (x < 20 and deep < 2) - (deep == 2))
            else:
                s.set(x, y, "wood", 3 - (x > 28) - (deep > 7) - ((x * 5 + y * 3) % 9 == 0))
    for y in range(22, GROUND):                                          # trunk leans a little, roots spread
        lean = 24 - round((GROUND - y) / 9)
        wide = 1 + (y > 33) + (y > GROUND - 3) * 2
        for x in range(lean - wide, lean + wide + 1):
            s.set(x, y, "wood", 3 if x < lean else 2 if x < lean + wide else 1)
    for (x0, y0, x1, y1) in ((23, 31, 12, 23), (23, 29, 35, 21), (22, 26, 17, 14), (22, 25, 28, 13), (13, 24, 7, 21), (34, 22, 40, 20)):
        n = max(abs(x1 - x0), abs(y1 - y0))
        for i in range(n + 1):
            s.set(x0 + round((x1 - x0) * i / n), y0 + round((y1 - y0) * i / n), "wood", 2 if i % 3 else 3)
    clumps = [(23, 11, 8), (13, 16, 7), (33, 15, 7), (8, 22, 5), (40, 21, 5), (22, 19, 7), (30, 23, 5), (15, 24, 4)]
    if season == "winter":                                               # bare crown: snow lies on the branches
        bark = {p for p, cell in s.px.items() if cell[0] == "wood" and p[1] < GROUND - 1}
        for x, y in bark:
            if (x, y - 1) not in bark:
                s.set(x, y - 1, "snow", 5)
    else:
        for bx, by, br in clumps:
            br -= season == "autumn" and br > 4
            for y in range(by - br, by + br + 1):
                for x in range(bx - br, bx + br + 1):
                    d = math.hypot(x - bx, (y - by) * 1.25)
                    if d <= br - rng.random() * 1.4:
                        lit = ((bx - x) + 1.3 * (by - y)) / br
                        level = 3 + (lit > 0.35) + (lit > 1.15) - (lit < -0.5) - (lit < -1.25)
                        s.set(x, y, look["leaves"], level - (season == "summer"))
    fall = {"spring": ("petal", 5), "summer": ("gold", 4), "autumn": ("autumn", 4), "winter": ("snow", 5)}[season]
    for _ in range({"spring": 16, "summer": 5, "autumn": 20, "winter": 30}[season]):
        x, y = rng.randrange(3, 45), rng.randrange(26 if season != "winter" else 3, 50)
        s.set(x, y, *fall)
    for y, row in enumerate((".....33......", "....3443.....", "...344332....", "..34433222...", "..1dc111c1...", "..1dc1ee11...", "..1dc1ee11...")):   # the gardener's hut
        for x, ch in enumerate(row):
            if ch != ".":
                roof = {"spring": "coral", "summer": "coral", "autumn": "wood", "winter": "snow"}[season]
                s.set(30 + x, GROUND - 6 + y, *{"1": ("wood", 1), "c": ("wood", 2), "d": ("wood", 4), "e": ("gold", 5)}.get(ch, (roof, int(ch) if ch.isdigit() else 0)))
    for x in range(W):                                                   # painted frame
        for y in range(H):
            rim = min(x, y, W - 1 - x, H - 1 - y)
            if rim < 2:
                light = (x <= y and x <= H - 1 - y) or y < 2
                s.set(x, y, "wood", (3 if light else 1) + (rim == 0 and light))
    return s.image()
