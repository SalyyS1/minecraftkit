"""Flat 16x16 items and the three cuboid models: hat, lantern, planter."""
import math

from art import MAIN, SEASONS, SECOND, Model, Sprite, material

EMBLEM = {  # 9x9 season signs, used on keys, dials, armour and in the icon font
    "spring": (["...5.5...", "...454...", "54.454.45", "443242344", ".432A234.", "..2ABA2..", ".434A434.", "4442.2444", ".44...44."], ["petal", "gold", "leaf", "gold"]),
    "summer": (["....C....", ".C.BCB.C.", "..45554..", ".B54445B.", "CC54443CC", ".B44433B.", "..34332..", ".C.BCB.C.", "....C...."], ["gold", "teal", "coral", "gold"]),
    "autumn": (["....4....", ".3..4..3.", ".44.5.43.", "..45543..", "444354333", ".4435333.", "..43c32..", ".33.c.22.", "....b...."], ["autumn", "gold", "gold", "gold"]),
    "winter": (["....5....", "..5.4.5..", ".54.4.45.", "...454...", "544555445", "...353...", ".43.4.34.", "..4.3.4..", "....4...."], ["ice", "night", "gold", "snow"]),
}


def emblem(season):
    rows, ramps = EMBLEM[season]
    return Sprite(9, 9).text(rows, 0, 0, ramps)


def key(season):
    s = Sprite(16, 16)
    metal = SECOND[season] if season != "winter" else "gold"
    ramps = [metal] * 4
    s.text(["43", "43", "42", "43"], 7, 9, ramps)
    s.text(["4333", "42..", "4322", "21.."], 7, 11, ramps)
    out = s.outline()
    return out.paste(boxed(emblem(season)), 3, 0)


def boxed(sprite):
    """An emblem with room for its own outline."""
    return Sprite(sprite.w + 2, sprite.h + 2).paste(sprite, 1, 1).outline()


def disc(s, cx, cy, r, ramp, rim=None):
    for y in range(s.h):
        for x in range(s.w):
            d = math.hypot(x - cx, y - cy)
            if d <= r:
                light = 3 - round((x - cx + y - cy) / r * 0.9)
                edge = d > r - 1.1
                s.set(x, y, rim if edge and rim else ramp, light + (1 if edge and x + y < cx + cy else -1 if edge else 0))
    return s


def coin():
    s = disc(Sprite(), 7.5, 7.5, 6.3, "gold", "gold")
    s.text(["..5.5..", ".55.55.", "554D445", ".4DDD3.", "544D344", "44.4.33", ".4...3."], 4, 5, ["petal", "leaf", "gold", "gold"])
    return s.outline()


def small_coin(s, x, y):
    s.text([".fee..", "fe4dd.", "e454dc", "dd4dcc", ".dccb."], x, y, ["petal", "gold", "gold", "gold"])


def coins_few():
    s = Sprite()
    for x, y in ((2, 9), (8, 8), (5, 3)):
        small_coin(s, x, y)
    return s.outline()


def coins_pouch():
    s = Sprite()
    s.text(["....dd.dd.....", "..ddeddedd....", "...cdddcd.....", "....2332......", "....e33e......", "...443332.....", "..44333332....", ".4443333322...", ".4433553322...", ".4335445322...",
            ".3333553222...", "..33333222....", "...222221....."], 1, 1, ["petal", "gold", "leaf", "gold"])
    small_coin(s, 9, 10)
    return s.outline()


FOOD = {
    "sakura_mochi": (["..............", "....45554.....", "..4555555443..", ".455555444433.", ".45554444c333.", "455444cddcb332", "4444cdedcbba32", "344cdedcbbba22", ".3bdedcbbaaa2.", ".1bcdcbba.a11.", "..11bbaa111..."], ["petal", "leaf", "gold", "gold"], (1, 3)),
    "citrus_ice": (["....fedd...", "...feddddc.", "..feBBBBdcc", "..eBDCDCBcc", "..eBCECDBcb", "..eBDCDCBcb", "..eeBBBBccb", "..45444433.", "..45444332.", "..45444332.", "....vw.....", "....vw.....", "....uw....."], ["coral", "teal", "gold", "sand"], (3, 1)),
    "maple_pie": (["...........ee.", "........eeedd.", ".....eeedcddc.", "..eeedd3cdccb.", "eedd44c334c3b.", "dccccccccccc2.", "2333343333332.", "2234333343322.", ".122222222221.", "..dcdcdcdcdc..", "...bbbbbbbb..."], ["autumn", "gold", "gold", "gold"], (1, 3)),
    "star_cocoa": (["...yz..zy.....", "..zzyyzzzy....", ".cxzzyCxyxc...", ".dBCCBBBBcb...", ".dcccccccbbdd.", ".dcc5cccbba.c.", ".dc555ccbba.c.", ".dcc5cccbbacb.", ".cccccc5bbab..", ".cccccccbba...", "..cbbbbbba...."], ["gold", "night", "wood", "snow"], (1, 3)),
}


def food(name):
    rows, ramps, at = FOOD[name]
    return Sprite().text(rows, *at, ramps).outline()


def dial(season):
    """A pocket almanac: the face shows the season, the small bead on the rim walks one quarter further each time."""
    s = disc(Sprite(), 7.5, 8, 7.2, "gold", "gold")
    face = Sprite()
    disc(face, 7.5, 8, 5.4, {"spring": "leaf", "summer": "teal", "autumn": "wood", "winter": "night"}[season])
    for (x, y), (r, l, d) in face.px.items():
        s.set(x, y, r, 1 + (l > 3), d)
    s.paste(emblem(season), 3, 4)
    i = SEASONS.index(season)
    x, y = ((7, 1), (13, 7), (7, 14), (1, 7))[i]
    s.text(["54", "43"], x, y, [MAIN[season]] * 4)
    return s


def hat():
    """Mira's straw hat. In the "head" pose one unit is one skin pixel, so the head fills 4..12 on each axis."""
    m = Model(64)
    weave = lambda x, y, face: 1 if (x + 2 * y) % 4 == 0 else (-1 if (x + 2 * y) % 4 == 2 else 0)
    straw = material("straw", 3, weave)
    m.box([1, 9, 1], (14, 1, 14), straw).box([-1, 8.4, 3], (2.4, 1, 10), straw).box([14.6, 8.4, 3], (2.4, 1, 10), straw)
    m.box([3, 8.4, -1], (10, 1, 2.4), straw).box([3, 8.4, 14.6], (10, 1, 2.4), straw)
    m.box([3.4, 10, 3.4], (9.2, 2, 9.2), material("petal", 2, lambda x, y, f: 1 if y == 0 else 0, False), skip=("up", "down"))
    m.box([3.6, 10, 3.6], (8.8, 4, 8.8), straw, skip=("down",)).box([4.6, 13.6, 4.6], (6.8, 1.4, 6.8), straw, skip=("down",))
    flower = Sprite(5, 5).text(["..5..", "55255", ".2C2.", ".525.", "5...5"], 0, 0, ["petal", "leaf", "gold", "gold"])
    leaf = Sprite(5, 3).text([".ddc.", "eddcb", ".cb.."], 0, 0, ["petal", "leaf", "gold", "gold"])
    tilt = lambda a: {"origin": [6, 11, 3], "axis": "z", "angle": a}
    m.extrude(leaf, (8, 10.4, 2.9), rotation=tilt(-20)).extrude(leaf, (1.6, 10, 2.9), rotation=tilt(25))
    m.extrude(flower, (4, 9.2, 2.4)).extrude(Sprite(3, 3).text([".5.", "5C5", ".5."], 0, 0, ["petal", "leaf", "gold", "gold"]), (8.6, 9.7, 2.3))
    pose = lambda r, t, k: {"rotation": r, "translation": t, "scale": [k, k, k]}
    return m, {"head": pose([0, 0, 0], [0, 0, 0], 1.6), "gui": pose([28, 200, 0], [0, -2, 0], 0.82), "ground": pose([0, 0, 0], [0, 2, 0], 0.5),
               "fixed": pose([-50, 0, 0], [0, -1, -3], 0.95), "on_shelf": pose([0, 180, 0], [0, -2, 0], 0.9), "thirdperson_righthand": pose([70, 0, 0], [0, 2, 2], 0.5), "firstperson_righthand": pose([10, 150, 10], [0, 2, 0], 0.42)}


def lantern(season, stage):
    """stage 0 = resting, 1..3 = charging. The geometry never changes, only flame and glass textures do."""
    m = Model(64)
    metal = material("gold", 2)
    main = MAIN[season]
    glass_ramp = {"spring": "petal", "summer": "teal", "autumn": "autumn", "winter": "ice"}[season]

    def glass(face, w, h):
        s = Sprite(w, h)
        for y in range(h):
            for x in range(w):
                if x in (0, w - 1) or y in (0, h - 1):
                    s.set(x, y, glass_ramp, 2 + (y == 0) + (x == 0) + (stage > 1))
        for x, y in ((1, 1), (2, 1), (1, 2), (w - 2, h - 2)):
            s.set(x, y, glass_ramp, 5)
        return s

    m.box([4, 0, 4], (8, 1, 8), metal).box([3, 1, 3], (10, 1, 10), metal)
    for x in (3.5, 11.5):
        for z in (3.5, 11.5):
            m.box([x, 2, z], (1, 8, 1), material("gold", 3, bevel=False))
    m.box([4, 2, 4], (8, 8, 8), glass, skip=("up", "down"), glow=(0, 4, 9, 15)[stage])
    m.box([3, 10, 3], (10, 1, 10), metal).box([4, 11, 4], (8, 1, 8), material(SECOND[season], 3)).box([5.5, 12, 5.5], (5, 1, 5), material(SECOND[season], 2))
    m.box([7, 13, 7], (2, 1, 2), material("gold", 4, bevel=False))
    ring = Sprite(4, 3).text([".32.", "4..2", "3..1"], 0, 0, ["gold"] * 4)
    m.extrude(ring, (6, 13.6, 8))
    flame = [(["..3...", ".44...", ".454..", ".343.."], 6, 4), (["..4...", "..44..", ".4554.", ".4554.", "..34.."], 6, 5), (["..4...", ".44.4.", ".4554.", "455554", "455554", ".3443."], 6, 6),
             (["4..5..", ".45.4.", ".4554.", "455554", "455554", "355553", ".3443."], 6, 7)][stage]
    s = Sprite(6, flame[2]).text(flame[0], 0, 0, [main, "gold", "gold", "gold"])
    glow = (9, 12, 15, 15)[stage]
    m.extrude(s, (5, 2, 8), glow=glow).extrude(s, (8, 2, 5), "zy", glow=glow)
    sign = emblem(season)
    pose = lambda r, t, k: {"rotation": r, "translation": t, "scale": [k, k, k]}
    if stage == 3:                                  # fully charged: the season sign hangs on every side
        m.extrude(sign, (3.5, 1.5, 13), glow=15).extrude(sign, (3.5, 1.5, 3), glow=15)
    return m, {"gui": pose([20, 215, 0], [0, 0, 0], 0.78), "ground": pose([0, 0, 0], [0, 2, 0], 0.5), "fixed": pose([0, 180, 0], [0, 0, 0], 0.9), "on_shelf": pose([0, 200, 0], [0, 0, 0], 0.9),
               "head": pose([0, 0, 0], [0, 14, 0], 1), "thirdperson_righthand": pose([80, 0, 0], [0, 1, -3.5], 0.5), "firstperson_righthand": pose([0, 200, 0], [0.2, 2.6, 0], 0.4)}


PLANT = {
    "spring": (["....5.54....", "..554544.5..", ".55A4553545.", ".4544355A44.", "..44bb4443..", ".5.4.b.b43..", "544.bbb.....", ".43..b......", "....bb...d..", ".e...b..dc..", "..dc.bbdc...", "...ccbbc...."], ["petal", "wood", "gold", "gold"], "leaf"),
    "summer": ([".....D......", "...DDEDD....", "..DEBBBED...", ".DEBABABED..", "..DEBBBED...", "...DDEDD.e..", ".....D..ed..", "..e..c.edc..", "..de.cddc...", "...dcccc....", "..eddcc.....", ".ed..cb....."], ["teal", "leaf", "gold", "gold"], "sand"),
    "autumn": (["....4.4.....", "..45.445.4..", ".4D4454443..", "4454334354..", ".443bb3343..", "..34.b.b3.4.", ".4.3bbb..43.", "..3..bb.b3..", "...b.b.b....", "....bbb.....", ".....bb.....", ".....bb....."], ["autumn", "wood", "gold", "gold"], "gold"),
    "winter": ([".....5......", "....545.....", "....dcb.....", "...55455....", "...dccbb....", "..5554455...", "..ddccbbb...", ".555454455..", ".dddccbbba..", "ddcccbbbbaa.", ".....vu.....", ".....vu....."], ["snow", "leaf", "gold", "wood"], "night"),
}


def planter(season):
    """A decorative block: glazed pot with a small season tree. Drawn for item_display, 16 units = 1 block."""
    m = Model(64)
    glaze = {"spring": "petal", "summer": "teal", "autumn": "autumn", "winter": "night"}[season]
    band = SECOND[season] if season != "winter" else "ice"

    def side(face, w, h):
        s = material(glaze, 3)(face, w, h)
        if h > 3:
            for x in range(w):
                if (x % 4) in (1, 2):
                    s.set(x, 1 + ((x % 4) == 1), band, 4)
                s.set(x, h - 2, band, 3)
        return s

    m.box([4, 0, 4], (8, 1, 8), material(glaze, 2)).box([3, 1, 3], (10, 5, 10), side).box([2, 6, 2], (12, 2, 12), material(band, 3))
    m.box([3, 7.4, 3], (10, 0.8, 10), material("wood", 1, lambda x, y, f: (x * 5 + y * 3) % 7 == 0), skip=("down",))
    rows, ramps, _ = PLANT[season]
    plant = Sprite(12, 12).text(rows, 0, 0, ramps)
    for y in (45, -45):
        m.extrude(plant, (2, 8, 8), rotation={"origin": [8, 8, 8], "axis": "y", "angle": y})
    m.extrude(plant, (8, 8, 2), "zy")
    pose = lambda r, t, k: {"rotation": r, "translation": t, "scale": [k, k, k]}
    return m, {"gui": pose([25, 215, 0], [0, -1, 0], 0.66), "ground": pose([0, 0, 0], [0, 3, 0], 0.4), "fixed": pose([0, 180, 0], [0, 0, 0], 1), "on_shelf": pose([0, 180, 0], [0, 0, 0], 0.8),
               "head": pose([0, 0, 0], [0, 14, 0], 1), "thirdperson_righthand": pose([75, 45, 0], [0, 2.5, 0], 0.4), "firstperson_righthand": pose([0, 45, 0], [0, 0, 0], 0.42)}
