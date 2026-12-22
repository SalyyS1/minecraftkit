"""The four season weapons. Each one is drawn upright as a sprite with a thickness per part, then extruded."""
from PIL import Image, ImageDraw

from art import Model, Sprite

BLOSSOM = ["...5.5...", "...555...", "55.454.55", "555242555", ".442C244.", "..2CEC2..", ".454C454.", "5552.2555", ".55...55."]


def display(scale=0.6, grip=0.0, gui=0.36, gui_shift=(0, 0), fixed=1.0, lift=-30):
    """Hand poses for a model that stands upright on the Y axis with its grip near y = -8.
    grip moves the weapon along its own length, so the hand closes around the handle."""
    def pose(rotation, translation, s=scale):
        return {"rotation": rotation, "translation": translation, "scale": [s, s, s]}
    return {
        "thirdperson_righthand": pose([0, -90, 10 + lift], [0, 10 + grip, 2]), "thirdperson_lefthand": pose([0, 90, -10 - lift], [0, 10 + grip, 2]),
        "firstperson_righthand": pose([0, -90, -16], [0.4, 4.6 + grip, 0], scale * 0.52), "firstperson_lefthand": pose([0, 90, 16], [0.4, 4.6 + grip, 0], scale * 0.52),
        "gui": pose([0, 0, -45], [*gui_shift, 0], gui), "fixed": pose([0, 180, -45], [0, 0, 0], fixed),
        "ground": pose([0, 0, 0], [0, 6, 0], 0.4), "head": pose([0, 0, 0], [0, 14, 0], 0.6), "on_shelf": pose([0, 180, -45], [0, 0, 0], 0.5),
    }


def blade(sprite, cx, top, halves, ramp, light, thick=(1, 2, 3)):
    """A leaf-shaped blade: halves = half width per row. Bright cutting edge, dark centre vein, left side catches the light."""
    n = len(halves)
    for i, half in enumerate(halves):
        base = light[0] + (light[1] - light[0]) * i / n
        for dx in range(-half, half + 1):
            edge = half - abs(dx)
            level = base + (0.6 if dx < 0 else -0.4)
            if edge == 0:
                level = base + (1.5 if dx < 0 else 0.7)
            elif dx == 0:
                level = base - 1.2
            elif (abs(dx) + i) % 5 == 0 and abs(dx) < half - 1 and i > 6:
                level -= 0.8                      # side veins climb away from the middle
            sprite.set(cx + dx, top + i, ramp, round(level), thick[min(edge, len(thick) - 1)])


def spring_blade():
    m, s = Model(64), Sprite(25, 48)
    cx = 12
    blade(s, cx, 1, [2, 3, 3, 4, 4, 4, 4, 4, 4, 4, 3, 3, 3, 3, 3, 3, 3, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2], "petal", (4.0, 2.0))
    for x, y in ((cx, 1), (cx, 2), (cx, 3)):      # the notch at the tip is what makes a petal a cherry petal
        s.px.pop((x, y), None)
    s.text(["..5", ".55"], cx, 0, ["petal"] * 4, 1, True)
    # leaf guard
    s.text(["..........de", ".........cde", "........bcd.", ".....cccbc..", "..bcddcbb...", "ccddccbb....", "bccbbba.....", "abba........"],
           cx, 24, ["petal", "leaf", "gold", "wood"], 2, True)
    # stem grip with a gold wire, then a bud
    for y in range(32, 43):
        for dx, lv in ((-1, 3), (0, 2), (1, 1)):
            wire = (y + dx) % 4 == 0
            s.set(cx + dx, y, "gold" if wire else "leaf", lv + wire, 3)
    s.text(["cb.", "dcb", "432", "543", "432", "32.", "1.."], cx, 41, ["petal", "leaf", "gold", "wood"], 4, True)
    m.extrude(s, (8 - 12.5, -16, 8))
    flower = Sprite(9, 9).text(BLOSSOM, 0, 0, ["petal", "leaf", "gold", "wood"], 1)
    for z, side in ((10.2, 1), (5.8, -1)):
        m.extrude(flower, (3.5, 0 - 1.5, z))
    small = Sprite(5, 5).text(["..5..", "55255", ".2C2.", ".525.", "5...5"], 0, 0, ["petal", "leaf", "gold", "wood"], 1)
    m.extrude(small, (9.5, -4.5, 9.2)).extrude(small, (1.5, -5, 6.8))
    return m, display(0.62)


def summer_trident():
    m, s = Model(64), Sprite(23, 48)
    cx, ramps = 11, ["teal", "sand", "coral", "gold"]
    s.text(["5", "54", "54", "543", "543", "543", "543", "443", "443", "43", "43", "43", "43", "43", "33", "33", "32", "32", "32", "22"], cx, 0, ramps, 2, True)
    for y in range(3, 20):
        s.set(cx, y, "teal", 1 if y > 5 else 2, 3)
    # outer prongs: two breaking waves
    s.text([".......5.", ".......54.", ".......54.", ".......54.", "......543.", "......5432", "......5432", ".......543", ".......543", ".......543", "......5432", "......5432",
            ".....54321", "...554321.", "555544321.", "44433321..", "3322211..."], cx, 6, ramps, 2, True)
    # sand-gold collar, the pearl sits on it
    s.text(["yx.", "zyxw", "yxwv", "xwv.", "yx.", "xw."], cx, 23, ramps, 4, True)
    # driftwood shaft with a teal rope binding
    for y in range(29, 45):
        for dx, lv in ((-1, 4), (0, 3), (1, 2)):
            rope = 33 <= y <= 40
            twist = (y + dx) % 3 == 0
            s.set(cx + dx, y, "teal" if rope else "sand", (lv - 1 + twist) if rope else lv - ((y * 7 + dx) % 5 == 0), 3)
    s.text(["yx", "xwv", "BC.", "CB", "B"], cx, 43, ramps, 4, True)
    m.extrude(s, (8 - 11.5, -16, 8))
    pearl = Sprite(5, 5).text([".45.", "4554", "3544", ".33."], 0, 0, ["snow"] * 4, 1)
    pearl.text([".44..", "45544", "45543", "34432", ".322."], 0, 0, ["snow"] * 4, 7)
    m.extrude(pearl, (5.5, 4, 8))
    # a sprig of coral on each side of the collar, across the drawing plane
    coral = Sprite(13, 8).text(["C.........C..", "C.D.....D.C.D", "CC.D...D.CC.C", ".C.C...C..CC.", "..CC...CCC...", "...BB.BB.....", "....BBB......", ".....B......."], 0, 0, ramps, 1)
    m.extrude(coral, (8, 3, 1.5), "zy")
    return m, display(0.62)


def autumn_axe():
    m, s = Model(64), Sprite(32, 48)
    cx, ramps = 11, ["autumn", "gold", "wood", "ink"]
    # half a maple leaf is the blade; its tips are the cutting edge
    half = [(12, 9), (12, 4), (14, 5), (15, 7), (17, 0), (19, 3), (23, 1), (23, 5), (26, 5), (23, 9), (26, 9), (27, 10), (31, 12)]
    big = half + [(x, 24 - y) for x, y in reversed(half)]
    mask = Image.new("1", (32, 48))
    ImageDraw.Draw(mask).polygon(big, fill=1)
    inside = {(x, y) for x in range(32) for y in range(48) if mask.getpixel((x, y))}
    ring, dist = set(inside), {}
    for step in range(12):
        rim = {(x, y) for x, y in ring if any((x + i, y + j) not in ring for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)))}
        dist.update({p: step for p in rim})
        ring -= rim
    for (x, y) in inside:
        d, glow = dist[x, y], (x - 12) / 19
        level = 1.3 + glow * 2.6 + (0.5 if y < 12 else -0.5) + ((x * 3 + y * 5) % 11 == 0) * 0.6
        ramp = "autumn"
        if d == 0 and x > 14:
            ramp, level = "gold", 3 + (y < 12) + (x > 27)
        elif d == 1 and x > 14:
            level += 1
        s.set(x, y, ramp, round(level), (1, 2, 2, 3)[min(d, 3)])
    veins = Image.new("1", (32, 48))
    pen = ImageDraw.Draw(veins)
    for tip in ((18, 3), (24, 5), (29, 12), (24, 19), (18, 21)):
        pen.line([(13, 12), tip], fill=1)
    for (x, y) in inside:
        if veins.getpixel((x, y)) and dist[x, y] > 0:
            s.set(x, y, "gold", 4 if x > 20 else 3, 4)
    # back spike, a stem curl
    s.text(["......fe", "....eed.", "..eedc..", "deddcb..", "dccbb...", "..ba...."], 2, 9, ramps, 2)
    # haft: dark wood, copper bands, leather wrap
    for y in range(2, 46):
        for dx, lv in ((-1, 4), (0, 3), (1, 2)):
            ramp, level, thick = "wood", lv - ((y * 5 + dx * 3) % 7 == 0), 3
            if 30 <= y <= 42:
                ramp, level = "autumn", lv - 2 + ((y + dx) % 3 == 0)
            s.set(cx + dx, y, ramp, level, thick)
    s.text(["cb.", "edc", "dcb", "cba"], cx, 0, ramps, 4, True)
    for top in (7, 18, 28, 43):
        s.text(["edc", "dcb"], cx, top, ramps, 5, True)
    s.text(["dc", "cb", "b"], cx, 45, ramps, 4, True)
    m.extrude(s, (8 - 11.5, -16, 8))
    leaf = Sprite(5, 5).text(["..4..", "4.5.4", ".454.", "33433", "..2.."], 0, 0, ramps, 1)
    m.extrude(leaf, (6, 0.5, 10.6)).extrude(leaf, (5.5, 0.5, 5.4))
    return m, display(0.6, gui_shift=(-1.2, -1.2))


def winter_spear():
    m, s = Model(64), Sprite(21, 48)
    cx, ramps = 10, ["ice", "night", "gold", "snow"]
    halves = [0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 3, 3, 3, 3, 2, 2, 2, 2, 1, 1]
    for y, half in enumerate(halves):              # one tall crystal with three flat facets
        for dx in range(-half, half + 1):
            level = 5 if dx < 0 and abs(dx) == half else 4 if dx < 0 else 3 if dx == 0 else 2
            if y < 6:
                level += 1
            if (y - dx) in (9, 10):
                level = 5                          # glint running across the facets
            s.set(cx + dx, y, "ice", level - (y > 14), (1, 3, 4, 5)[min(half - abs(dx), 3)])
    # side crystals and a night-blue crescent that holds them
    s.text(["......4", "......43", ".....543", ".....432", "....5432", "....432.", "....321."], cx, 8, ramps, 2, True)
    s.text([".......dc", "......ddc", ".....ddcb", "..AAddcb.", "ABBdccb..", "BBdccb...", "Bccba....", "cba......"], cx, 14, ramps, 3, True)
    for y in range(22, 44):
        for dx, lv in ((-1, 4), (0, 3), (1, 2)):
            star = (y - 23) % 5 == 0 and dx == 0
            wrap = 31 <= y <= 38
            s.set(cx + dx, y, "gold" if star and not wrap else "night", 5 if star and not wrap else lv - (1 if wrap and (y + dx) % 2 else 0) - (0 if wrap else 1), 3)
    s.text(["DC", "CB"], cx, 21, ramps, 4, True)
    s.text(["DC", "CB", "43", "432", "43", "3"], cx, 42, ramps, 4, True)
    m.extrude(s, (8 - 10.5, -16, 8))
    # snowflake across the drawing plane
    flake = Sprite(11, 11).text([".....y.....", "..y.yzy.y..", ".yy..z..yy.", "...z.z.z...", ".y..zzz..y.", "yzzzzCzzzzy", ".y..zzz..y.", "...z.z.z...", ".yy..z..yy.", "..y.yzy.y..", ".....y....."], 0, 0, ramps, 1)
    m.extrude(flake, (2.5, 5.5, 11)).extrude(flake, (2.5, 5.5, 5))
    return m, display(0.64)


WEAPONS = {"spring_blade": spring_blade, "summer_trident": summer_trident, "autumn_axe": autumn_axe, "winter_spear": winter_spear}
