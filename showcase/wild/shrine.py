"""The drowned river shrine: a stone turtle carries a bell pavilion, a stair goes down through its shell to the keepers' rooms.

Order of the pieces:  turtle (on the river) -> shaft -> hall -> log room (west), rooms (east), inner door (north) -> the keeper.
The hall and its log room share a code: the pool of the west door depends on the hall that was chosen.
"""
import numpy as np
from common import CODES, COPPER, DARK, DIRS, FLOOR, LAMP, WALL, WOOD, Map, book, code_text, d, doorway, drips, lamp, mb, mix, pillar, rand, room, sign, sk, way_in

W = 20                              # turtle: first free layer above the water
KEY = {"item": "nautilus_shell", "name": {"en": "Sluice Seal", "vi": "Ấn Cửa Cống"}, "color": "aqua", "lore": [{"en": "Opens the vault behind the inner door.", "vi": "Mở két sau cửa trong."}]}
SHELL = mix(("tuff_bricks", 6), ("polished_tuff", 3), ("tuff_bricks", 2), size=2)
SEAM = mix(("mossy_cobblestone", 3), ("moss_block", 4), size=3)


def _stair(m, y, turn_at, low=0):
    """One step of the spiral that hugs the wall of the shaft; turn_at counts cells of the ring, low = lowest layer."""
    ring = [(-2, -2), (-1, -2), (0, -2), (1, -2), (2, -2), (2, -1), (2, 0), (2, 1), (2, 2), (1, 2), (0, 2), (-1, 2), (-2, 2), (-2, 1), (-2, 0), (-2, -1)]
    x, z = ring[turn_at % 16]
    nx, nz = ring[(turn_at + 1) % 16]
    face = next(k for k, v in DIRS.items() if v == (x - nx, z - nz))          # going down along the ring: the step faces back up
    m.set(x, y, z, f"tuff_brick_stairs[facing={face}]")
    if y > low and m.get(x, y - 1, z) == "air":
        m.set(x, y - 1, z, f"tuff_brick_stairs[half=top,facing={mb.OPP[face]}]")


def turtle(lang, kind):
    m = Map(35, 46, 47, seed={"whole": 1, "fallen": 2, "grown": 3}[kind], module=True)
    X, Z = m.gx, m.gz
    deck = W + 3                                                              # floor layer of the pavilion
    # shell: a flattened dome with plates; the seams between the plates are dark
    seeds = [(0, 0), (0, -6), (0, 6), (-6, -3.4), (6, -3.4), (-6, 3.4), (6, 3.4), (-5, -9), (5, -9), (-5, 9.4), (5, 9.4), (-9, 0), (9, 0)]
    far = np.sort(np.stack([np.hypot(X - a, (Z - b) * .95) for a, b in seeds]), 0)
    seam = far[1] - far[0] < 1.0
    for y in range(W - 12, deck + 1):
        up = (y - (W - 2)) / (7.2 if y > W - 2 else 10.5)
        r = np.hypot(X / 9.6, Z / 11.6)
        body = r <= (np.sqrt(max(0, 1 - up * up)) if y > W - 2 else 1 - .02 * (W - 2 - y) ** 1.3)
        z, x = np.nonzero(body)
        m.paint(np.full(len(x), y), z + m.z0, x + m.x0, SHELL)
        z, x = np.nonzero(body & seam)
        m.paint(np.full(len(x), y), z + m.z0, x + m.x0, SEAM)
    _plates(m, deck, far, seam)
    rim = (np.hypot(X / 10.6, Z / 12.6) <= 1) & (np.hypot(X / 9.4, Z / 11.4) > 1)
    for z, x in zip(*np.nonzero(rim)):                                        # the rim of the shell, one block out, at the water
        px, pz = x + m.x0, z + m.z0
        look = ("west" if px > 0 else "east") if abs(px) / 10.6 > abs(pz) / 12.6 else ("north" if pz > 0 else "south")
        m.set(px, W - 1, pz, f"tuff_brick_stairs[facing={look},waterlogged=true]", keep=True)
        m.set(px, W - 2, pz, DARK, keep=True)
        m.set(px, W - 3, pz, f"tuff_brick_stairs[half=top,facing={look},waterlogged=true]", keep=True)
    # neck and head look south; the mouth is a dark line, the eyes are amber
    for k in range(9):
        m.blob(0, W - 2 + k * .42, 9 + k * .75, 2.9 - k * .08, 2.5, 2.2, SHELL)
    m.blob(0, W + 3, 17.4, 3.2, 2.7, 4.3, SHELL)
    for x in range(-2, 3):
        for z in range(18, 23):
            if m.get(x, W + 2, z) != "air":
                m.set(x, W + 2, z, DARK if abs(x) == 2 or z > 20 else "polished_deepslate")
    for s, look in ((-1, "west"), (1, "east")):
        m.box(s * 3, W + 4, 18, s * 3, W + 4, 18, "ochre_froglight")
        m.set(s * 3, W + 5, 18, "tuff_brick_slab")
        m.set(s * 3, W + 5, 17, f"tuff_brick_stairs[facing={mb.OPP[look]}]")
        m.set(s * 3, W + 4, 19, "tuff_bricks")
    for z in (15, 17, 19):
        m.set(0, W + 6, z, "tuff_brick_slab" if z != 17 else "tuff_brick_wall", keep=True)
    m.set(0, W + 5, 21, "tuff_brick_slab", keep=True)
    # flippers, tail
    for s in (-1, 1):
        for k in range(8):
            m.blob(s * (8.5 + k), W - 3 - k * .12, 7 + k * .75, 2.3, 1.6, 2.9 - k * .2, SHELL)
        for k in range(5):
            m.blob(s * (7 + k), W - 3, -9 - k * .8, 1.9, 1.5, 2.1 - k * .15, SHELL)
    for k in range(4):
        m.blob(0, W - 3, -12 - k, 1.6 - k * .3, 1.2, 1, SHELL)
    # deck and the ways up on both sides
    m.box(-5, deck, -5, 5, deck, 5, "polished_tuff")
    m.box(-5, deck + 1, -5, 5, deck + 16, 5, "air")
    for s, look in ((1, "west"), (-1, "east")):
        for z in (-1, 0, 1):
            for k in range(5):                                                # five steps from the water to the deck
                x, y = s * (6 + k), deck - k
                m.box(x, y + 1, z, x, y + 4, z, "air")
                m.set(x, y, z, f"tuff_brick_stairs[facing={look}{',waterlogged=true' if y < W else ''}]")
                m.set(x, y - 1, z, "tuff_bricks")
            m.set(s * 11, W - 2, z, "tuff_bricks")
        for z in (-2, 2):
            for k in range(4):
                m.set(s * (6 + k), deck - k + 1, z, "tuff_brick_wall")
                m.set(s * (6 + k), deck - k, z, "tuff_bricks")
        m.set(s * 9, W + 2, 2, f"{LAMP}[hanging=false]")
    for a in range(-5, 6):                                                    # kerb
        for x, z in ((a, -5), (a, 5), (-5, a), (5, a)):
            if abs(x) == 5 and abs(z) < 2:
                continue
            m.set(x, deck + 1, z, "tuff_brick_wall" if abs(x) == 5 and abs(z) == 5 or a % 5 == 0 else "tuff_brick_slab")
    # the hole with the spiral; the ring around it stays free
    m.box(-2, W - 12, -2, 2, deck, 2, "air")
    m.box(-3, W - 12, -3, 3, deck - 1, -3, WALL)
    for wall in ((-3, -3, 3, -3), (-3, 3, 3, 3), (-3, -3, -3, 3), (3, -3, 3, 3)):
        m.box(wall[0], W - 12, wall[1], wall[2], deck - 1, wall[3], WALL)
    for k in range(deck - (W - 12) + 1):
        _stair(m, deck - k, 13 + k, W - 12)
    for x, z in ((-2, 2), (-1, 2), (0, 2), (1, 2), (2, 2)):                   # rail where one would fall in
        m.set(x, deck + 1, z, f"{WOOD}_fence")
    for x, z in ((2, -2), (2, -1), (2, 0), (2, 1), (-1, -2), (0, -2), (1, -2)):
        m.set(x, deck + 1, z, f"{WOOD}_fence")
    m.box(-2, deck, 2, 2, deck, 2, "polished_tuff")
    m.box(2, deck, -2, 2, deck, 2, "polished_tuff")
    m.box(-1, deck, -2, 2, deck, -2, "polished_tuff")
    _pavilion(m, deck + 1, kind)
    m.set(-4, deck + 1, 3, f"{WOOD}_sign[rotation=12]", data=sign(lang, ("Ring three times,", "then step back", "from the water."), ("Gióng ba tiếng", "rồi lùi xa", "mép nước.")))
    m.set(4, deck + 1, -3, "barrel[facing=up]", data={"@loot": "shrine_small"})
    if kind == "grown":
        _garden(m, deck)
    for s in (-1, 1):
        m.set(s * 7, W - 1, 8, "moss_block")
    m.marks["deck"] = (4, deck + 1, 0)
    sk.anchor(m, 5, W, 0, keep="tuff_bricks")
    sk.joint(m, 0, W - 12, 0, "down", "shaft", keep="air", name="stair", first=9)
    return sk.Piece(f"turtle_{kind}", m, feet=W)


def _plates(m, deck, far, seam):
    """Rounds the visible shell with half blocks and lifts every plate a little in its middle."""
    X, Z = m.gx, m.gz
    r = np.hypot(X / 9.8, Z / 11.8)
    h = W - 2 + 6.6 * np.sqrt(np.clip(1 - r ** 2.2, 0, 1)) + np.where(seam, -.5, .45 - far[0] * .06)
    for z, x in zip(*np.nonzero((r < 1) & (h > W - 1))):
        px, pz, top = x + m.x0, z + m.z0, min(float(h[z, x]), deck + .5)
        m.box(px, W - 2, pz, px, deck + 2, pz, "air")
        dark = seam[z, x]
        for y in range(W - 2, int(top) + 1):
            m.set(px, y, pz, SEAM if dark else SHELL)
        if top - int(top) >= .5:
            m.set(px, int(top) + 1, pz, "mossy_cobblestone_slab" if dark else "tuff_brick_slab" if m.name(px, int(top), pz) == "tuff_bricks" else "polished_tuff_slab")


def _horns(m, y, r, seen=lambda x, z: True):
    """Lifted roof corners, thick enough to read from the river bank."""
    for a in (-1, 1):
        for b in (-1, 1):
            if not seen(a * r, b * r):
                continue
            m.set(a * r, y, b * r, f"{COPPER}_slab[type=double]")
            m.set(a * (r + 1), y, b * r, f"{COPPER}_slab[type=top]")
            m.set(a * r, y, b * (r + 1), f"{COPPER}_slab[type=top]")
            m.set(a * (r + 1), y, b * (r + 1), f"{COPPER}_slab[type=double]")
            m.set(a * (r + 1), y + 1, b * (r + 1), f"{COPPER}_slab[type=bottom]")


def _pavilion(m, y, kind):
    """Two roofs of green copper on eight red posts, the bell between them."""
    posts = [(x, z) for x in (-4, 4) for z in (-4, 4)]
    high = 6
    if kind == "grown":                                                       # only the posts are left
        for i, (x, z) in enumerate(posts):
            for h in range((5, 2, 4, 1)[i]):
                m.set(x, y + h, z, "chiseled_tuff_bricks" if h == 0 else f"stripped_{WOOD}_log[axis=y]")
        m.set(-3, y, -4, f"stripped_{WOOD}_log[axis=x]")
        m.set(-2, y, -4, f"stripped_{WOOD}_log[axis=x]")
        for x, z, s in ((4, -1, "north"), (3, 4, "east"), (-4, 4, "south")):
            m.set(x, y, z, f"{COPPER}_stairs[facing={s}]", keep=True)
        m.set(-4, y, -1, "bell[attachment=floor,facing=east]")
        return
    for x, z in posts:
        for h in range(high):
            m.set(x, y + h, z, "chiseled_tuff_bricks" if h == 0 else f"stripped_{WOOD}_log[axis=y]")
    for a in range(-4, 5):                                                    # ring beam
        for x, z, ax in ((a, -4, "x"), (a, 4, "x"), (-4, a, "z"), (4, a, "z")):
            if (x, z) not in posts:
                m.set(x, y + high - 1, z, f"stripped_{WOOD}_log[axis={ax}]")
    for x, z, look in ((-3, 4, "west"), (3, 4, "east"), (-3, -4, "west"), (3, -4, "east")):
        m.set(x, y + high - 2, z, f"{WOOD}_trapdoor[half=top,open=false,facing={look}]")
    for z, x, look in ((-3, 4, "north"), (3, 4, "south"), (-3, -4, "north"), (3, -4, "south")):
        m.set(x, y + high - 2, z, f"{WOOD}_trapdoor[half=top,open=false,facing={look}]")
    low = d.Roof(m, y + high - 1)
    low.hip(-6, -6, 6, 6, (1, 1, 1, 2, 2))
    low.t[(np.abs(m.gx) < 3) & (np.abs(m.gz) < 3)] = -1                       # open in the middle: the bell loft
    low.build(COPPER, COPPER)
    _horns(m, y + high - 1, 6, lambda x, z: kind == "whole" or x < 0 or z < 0)
    loft = y + high + 2
    m.box(-2, y + high - 1, -2, 2, loft + 2, 2, "air")
    for x in (-3, 3):
        for z in (-3, 3):
            for h in range(3):
                m.set(x, loft - 1 + h, z, f"stripped_{WOOD}_log[axis=y]")
    for a in range(-2, 3):
        for x, z in ((a, -3), (a, 3), (-3, a), (3, a)):
            m.set(x, loft - 1, z, "chiseled_tuff_bricks")
            m.set(x, loft, z, f"{WOOD}_fence")
    m.box(-3, loft + 2, 0, 3, loft + 2, 0, f"stripped_{WOOD}_log[axis=x]")
    def posts_up():                                                           # the posts end in the roof, not below it
        for x, z in ((-3, -3), (3, -3), (-3, 3), *([(3, 3)] if kind == "whole" else [])):
            for h in range(loft + 1, loft + 5):
                if m.get(x, h, z) != "air" and f"{WOOD}_log" not in m.get(x, h, z):
                    break
                if any(m.get(x, k, z) != "air" for k in range(h, loft + 7)):
                    m.set(x, h, z, f"stripped_{WOOD}_log[axis=y]")
    if kind == "whole":
        top = d.Roof(m, loft + 2)
        top.hip(-5, -5, 5, 5, (1, 1, 2, 2, 3))
        top.build(COPPER, COPPER)
        _horns(m, loft + 2, 5)
        posts_up()
        ridge = top.top(0, 0)
        m.set(0, ridge, 0, "waxed_oxidized_chiseled_copper")
        m.set(0, ridge + 1, 0, "waxed_oxidized_lightning_rod[facing=up]")
        m.set(0, loft + 1, 0, "bell[attachment=ceiling,facing=north]")
        m.set(-7, y + high - 2, -7, f"{LAMP}[hanging=true]")
        m.set(7, y + high - 2, 7, f"{LAMP}[hanging=true]")
    else:                                                                     # the upper roof slid into the river
        top = d.Roof(m, loft + 2)
        top.hip(-5, -5, 5, 5, (1, 1, 2, 2, 3))
        top.t[(m.gx + m.gz * .6 + 2 * mb.value_noise(m.gx / 2.3, m.gz / 2.3, seed=5)) > -1.5] = -1
        top.build(COPPER, COPPER)
        posts_up()
        m.set(0, loft + 1, 0, "bell[attachment=ceiling,facing=north]")
        m.box(3, loft, 3, 3, loft + 1, 3, "air")
        low_hole = (m.gx - 6) ** 2 + (m.gz - 6) ** 2 < 14                     # and took a corner of the lower one along
        for yy, zz, xx in np.argwhere(np.isin(m.a, [i for i, p in enumerate(m.palette) if p.startswith(COPPER)])).tolist():
            if low_hole[zz, xx] and yy < loft:
                m.a[yy, zz, xx] = 0
        for x, yy, z, s in ((8, W - 1, 6, "west"), (9, W - 1, 7, "north"), (7, W, 7, "east")):
            m.set(x, yy, z, f"{COPPER}_stairs[facing={s}{',waterlogged=true' if yy < W else ''}]")


def _garden(m, deck):
    """Nothing is left of the pavilion; a mangrove has taken the shell."""
    d.grand_tree(m, -7, m.ground(-7, -6), -6, "oak", .62, leaves="mangrove_leaves", seed=4)
    for a, z, s in ((5, -4, 3), (-6, 6, 4), (6, 7, 5)):
        y = m.ground(a, z)
        d.shrub(m, a, z, "flowering_azalea_leaves" if s == 4 else "azalea_leaves", 1.5, seed=s)
    top = m.surface()
    for z in range(-10, 11):
        for x in range(-9, 10):
            y = int(top[z - m.z0, x - m.x0])
            if y > W and abs(x) + abs(z) > 7 and m.get(x, y, z) == "air" and m.name(x, y - 1, z) in ("tuff_bricks", "polished_tuff", "deepslate_tiles", "moss_block", "mossy_cobblestone") and rand(x, z, seed=8) < .5:
                m.set(x, y - 1, z, "moss_block")
                r = rand(z, x, seed=9)
                if r < .45:
                    m.set(x, y, z, "moss_carpet" if r < .2 else "short_grass" if r < .35 else "azalea")


def shaft(lang, kind):
    """The stair from the shell down to the rooms. Marks on the wall tell how high the river stood."""
    deep = 16
    m = Map(7, deep + 6, 7, seed=6 + kind, module=True)
    floor = 1
    m.box(-3, 0, -3, 3, floor + deep, 3, WALL)
    m.box(-2, floor + 1, -2, 2, floor + deep, 2, "air")
    m.box(-2, floor, -2, 2, floor, 2, FLOOR)
    start = 13 + (W + 3 - (W - 12)) + 1                                       # the spiral goes on where the turtle ends
    for k in range(deep):
        y = floor + deep - k
        if y > floor:
            _stair(m, y, start + k)
    for i, (h, en, vi) in enumerate(((5, ("Water mark", "year 3"), ("Vạch nước", "năm thứ 3")), (9, ("Water mark", "year 11"), ("Vạch nước", "năm thứ 11")), (13, ("Water mark", "year 12", "day 40"), ("Vạch nước", "năm thứ 12", "ngày 40")))):
        for x in range(-3, 4):
            for z in range(-3, 4):
                if max(abs(x), abs(z)) == 3 and m.get(x, floor + h, z) != "air":
                    m.set(x, floor + h, z, "waxed_oxidized_cut_copper")
        for side, (x, z) in (("south", (0, -2)), ("east", (-2, 0)), ("north", (0, 2)), ("west", (2, 0))):
            if m.get(x, floor + h, z) == "air":
                m.set(x, floor + h, z, f"{WOOD}_wall_sign[facing={side}]", data=sign(lang, en, vi))
                break
    for side, (x, z), h in (("south", (1, -2), 7), ("north", (-1, 2), 3), ("south", (-1, -2), 11)):
        if m.get(x, floor + h, z) == "air" and m.get(x, floor + h - 1, z) == "air":
            m.set(x, floor + h, z, f"copper_wall_torch[facing={side}]")
    if kind == 0:                                                             # the river leaks in and is caught in a basin
        m.set(0, floor, 0, "water")
    doorway(m, 0, floor, -3, "north", "hall", first=9)
    m.set(-2, floor + 1, 2, "barrel[facing=up]" if kind else "decorated_pot[facing=east]", data=None)
    sk.joint(m, 0, floor + deep, 0, "up", "", keep="air", name="stair")
    m.marks["foot"] = (0, floor + 1, 1)
    return sk.Piece(f"shaft_{kind + 1}", m, feet=floor + 1)


def hall(lang, code):
    """The door hall. Four levers under one, two, three and four candles; only the right set opens the inner door."""
    m = Map(23, 16, 23, seed=ord(code), module=True)
    y, r = 2, 6
    room(m, -r, y, -r, r, r, 8)
    for x in (-5, 5):                                                         # far out, so that all four levers are in sight from the entrance
        for z in (-3, 3):
            pillar(m, x, y + 1, z, 8)
    for a in range(-r, r + 1):                                                # ribs from post to post, sunken fields between
        for b in (-1, 1):
            m.set(a, y + 8, b * 3, f"stripped_{WOOD}_log[axis=x]")
            m.set(b * 5, y + 8, a, f"stripped_{WOOD}_log[axis=z]")
    for z in range(-r, r + 1):                                                # a gutter leads to the inner door
        m.set(0, y, z, "waxed_oxidized_copper_grate" if z % 3 else "chiseled_tuff_bricks")
    m.disc(0, y, 0, 2, "waxed_oxidized_cut_copper", ring=1)
    m.set(0, y, 0, "waxed_oxidized_chiseled_copper")
    for x, z in ((-2, 3), (2, 3), (0, 0)):
        lamp(m, x, y + 9 - bool(x), z, 1 if x else 2)
    # north wall: frame, door, levers
    s = d.Side(m, 0, y, -r, "south")
    s.fill(-6, 1, 0, 6, 1, 0, DARK)
    for u in (-6, 6):
        s.fill(u, 1, 0, u, 7, 0, "tuff_bricks")
    s.fill(-6, 1, 0, 6, 7, 0, "air")
    m.box(-7, y + 1, -8, 7, y + 7, -r - 1, WALL)
    for u in (-2, 2):
        s.fill(u, 1, 0, u, 5, 0, "tuff_bricks")
        s(u, 2, 0, "chiseled_tuff_bricks")
        s(u, 5, 0, "chiseled_tuff_bricks")
    s.fill(-2, 5, 0, 2, 5, 0, DARK)
    s(-1, 5, 0, "tuff_brick_stairs[half=top,facing=<]")
    s(1, 5, 0, "tuff_brick_stairs[half=top,facing=>]")
    s.fill(-2, 6, 0, 2, 6, 0, "waxed_oxidized_cut_copper")
    s(0, 6, 0, "waxed_oxidized_chiseled_copper")
    m.box(-1, y + 1, -8, 1, y + 4, -7, "air")
    m.box(-1, y + 4, -8, 1, y + 4, -8, DARK)
    for o in (-7,):
        m.set(-1, y + 4, o, "tuff_brick_stairs[half=top,facing=west]")
        m.set(1, y + 4, o, "tuff_brick_stairs[half=top,facing=east]")
        m.set(0, y + 4, o, "tuff_brick_slab[type=top]")
    m.box(-1, y, -8, 1, y, -7, "polished_tuff")
    levers = []
    for i, u in enumerate((-5, -3, 3, 5)):
        for h in range(1, 6):
            m.set(u, y + h, -7, "waxed_oxidized_cut_copper" if h != 2 else "polished_deepslate")
        s(u, 2, 0, "lever[face=wall,facing=@]")
        s(u, 4, 0, "mangrove_slab[type=top]")
        s(u, 5, 0, f"candle[candles={i + 1},lit=true]")
        levers.append(s.at(u, 2, 0))
    for u in (-4, 4):                                                         # a lamp under the shelf shows both levers beside it
        s(u, 4, 0, "mangrove_slab[type=top]")
        s(u, 3, 0, f"{LAMP}[hanging=true]")
    sk.lock(m, 0, y + 1, -4, levers, CODES[code], (-1, y + 1, -8, 1, y + 3, -8), "waxed_oxidized_copper_grate")
    m.box(-1, y + 1, -8, 1, y + 3, -8, "chiseled_tuff_bricks")
    m.set(0, y + 2, -8, "waxed_oxidized_chiseled_copper")
    way_in(m, 0, y, -8, "north", "keeper", 9)
    doorway(m, 0, y, r + 1, "south")
    doorway(m, -r - 1, y, 0, "west", f"log_{code}", first=8)
    doorway(m, r + 1, y, 0, "east", "ways", first=5)
    # things people left in a hurry
    for x, z, b in ((-6, 6, "barrel[facing=up]"), (-5, 6, "decorated_pot[facing=north]"), (6, 6, f"{WOOD}_fence"), (6, 5, "barrel[facing=west]"), (-6, 5, "waxed_oxidized_copper_grate")):
        m.set(x, y + 1, z, b, data={"@loot": "shrine_small"} if b.startswith("barrel[facing=w") else None)
    m.set(6, y + 2, 6, f"{LAMP}[hanging=false]")
    drips(m, (-r, y + 1, -r + 1, r, y + 7, r), seed=ord(code))
    m.marks["door"] = (0, y + 1, -8)
    return sk.Piece(f"hall_{code}", m, feet=y + 1)


def log_room(lang, code):
    """The watch room with the water log. Its shape changes with the code, its content is the clue."""
    m = Map(17, 14, 17, seed=20 + ord(code), module=True)
    y = 2
    x2, z2 = {"a": (3, 3), "b": (4, 3), "c": (3, 4)}[code]
    room(m, -x2, y, -z2, x2, z2, 5)
    doorway(m, x2 + 1, y, 0, "east")
    s = d.Side(m, -x2, y + 1, 0, "east")
    s(0, 0, 0, f"lectern[facing=@,has_book=true]", data=book(lang, {"en": "Water log", "vi": "Sổ nước"}, "Lành",
        {"en": code_text(CODES[code], "en"), "vi": code_text(CODES[code], "vi")},
        {"en": "Year 12, day 40.\n\nThe river stands at the third mark. I sent the young ones over in the boat.", "vi": "Năm thứ 12, ngày 40.\n\nNước tới vạch thứ ba. Tôi cho mấy đứa nhỏ xuống thuyền sang bờ rồi."},
        {"en": "Day 41.\n\nIf nobody holds the wheels, the village goes under. I told Thức on the hill: three strokes of the bell, then light your fire.", "vi": "Ngày 41.\n\nKhông ai giữ cống thì cả làng ngập. Tôi dặn ông Thức trên đồi: nghe ba tiếng chuông thì đốt lửa."},
        {"en": "Day 42.\n\nI rang. Three times, then three times more.\n\nThere is no fire on the hill.", "vi": "Ngày 42.\n\nTôi đã gióng chuông. Ba tiếng, rồi thêm ba tiếng nữa.\n\nTrên đồi không có lửa."}))
    for i, c in enumerate(CODES[code]):                                       # the same clue without words: lit means pulled
        u = (-3, -2, 2, 3)[i] if x2 > 9 else (-2, -1, 1, 2)[i]
        s(u, 2, -1, f"waxed_copper_bulb[lit={'true' if c == '1' else 'false'}]")
        s(u, 1, 0, "mangrove_slab[type=top]")
        s(u, 2, 0, f"candle[candles={i + 1},lit=true]")
    d.furnish(m, -x2, y + 1, -z2, x2, z2, "study", "stone", keep_free=[(-x2 + 1, 0), (-x2 + 1, 1), (-x2 + 1, -1), (0, 0)], seed=ord(code), lights=False)
    _mangrove(m)
    sk.chest(m, x2, y + 1, z2, "shrine_small", "west")
    m.set(x2, y + 2, z2, "air")
    lamp(m, 0, y + 6, 0, 1)
    drips(m, (-x2, y + 1, -z2, x2, y + 4, z2), .08, seed=ord(code))
    m.marks["log"] = (-x2 + 1, y + 1, 0)
    return sk.Piece(f"log_{code}", m, feet=y + 1)


def _mangrove(m):
    """furnish() works with oak and stone names of its style; the shrine has one wood and one stone."""
    swap = [("spruce_", "mangrove_"), ("dark_oak_", "mangrove_"), ("oak_", "mangrove_"), ("stone_brick", "tuff_brick"), ("chiseled_stone_bricks", "chiseled_tuff_bricks"), ("polished_andesite", "polished_tuff")]
    for i, p in enumerate(m.palette):
        for a, b in swap:
            if p.startswith(a) and p.replace(a, b, 1).partition("[")[0] in mb.BLOCKS:
                try:
                    m.palette[i] = mb.canonical(p.replace(a, b, 1))
                    break
                except ValueError:
                    pass
        if p.startswith("lantern["):
            m.palette[i] = p.replace("lantern[", LAMP + "[", 1)
    m._ids = {}
    for i, p in enumerate(m.palette):
        m._ids.setdefault(p, i)


def way(lang, kind):
    """Corridors: straight, or a corner in both directions. Niches hold what the keepers used every day."""
    m = Map(19, 10, 17, seed=31, module=True)
    y = 1
    if kind == "straight":
        room(m, -3, y, -1, 3, 1, 4)
        doorway(m, -4, y, 0, "west", frame=False)
        doorway(m, 4, y, 0, "east", "rooms", frame=False)
        m.box(-1, y + 1, -2, 1, y + 2, -2, "air")
        m.set(-1, y + 1, -2, "decorated_pot[facing=south]")
        m.set(1, y + 1, -2, f"{LAMP}[hanging=false]")
        m.box(-1, y + 1, -3, 1, y + 3, -3, "tuff_bricks")
    else:
        s = 1 if kind == "right" else -1
        room(m, -7, y, -1, 1, 1, 4)
        z1, z2 = (0, 3) if s > 0 else (-3, 0)
        room(m, -1, y, z1, 1, z2, 4)
        m.box(-7, y + 1, -1, 1, y + 3, 1, "air")
        m.box(-1, y + 1, z1, 1, y + 3, z2, "air")
        for x in range(-7, 2):
            for z in (-1, 0, 1):
                m.set(x, y + 4, z, "air")
        for z in range(z1, z2 + 1):
            for x in (-1, 0, 1):
                m.set(x, y + 4, z, "air")
        doorway(m, -8, y, 0, "west", frame=False)
        doorway(m, 0, y, 4 * s, "south" if s > 0 else "north", "rooms", frame=False)
        m.set(1, y + 1, -s, "decorated_pot[facing=west]")
        lamp(m, 0, y + 5, 0, 0)
    drips(m, (-3, y + 1, -3, 3, y + 4, 3), .1)
    m.marks["way"] = (0, y + 1, 0)
    return sk.Piece(f"way_{kind}", m, feet=y + 1)


def _exit(m, y, x2, z2, side):
    """A second door that leads on, in the wall opposite to the entry or beside it."""
    if side == "east":
        doorway(m, x2 + 1, y, 0, "east", "ways_far")
    elif side == "north":
        doorway(m, 0, y, -z2 - 1, "north", "ways_far")
    elif side == "south":
        doorway(m, 0, y, z2 + 1, "south", "ways_far")


def bunks(lang, kind):
    """Five beds. Four are made; one is bare, and a packed chest stands before it."""
    m = Map(19, 13, 17, seed=40 + kind, module=True)
    y, x2, z2 = 2, 5, 3
    room(m, -x2, y, -z2, x2, z2, 5)
    doorway(m, -x2 - 1, y, 0, "west")
    _exit(m, y, x2, z2, "east" if kind == 0 else None)
    for i, x in enumerate((-4, -2, 2, 4)):
        m.set(x, y + 1, -z2, "cyan_bed[part=head,facing=north]")
        m.set(x, y + 1, -z2 + 1, "cyan_bed[part=foot,facing=north]")
        m.set(x + (1 if x < 0 else -1), y + 1, -z2, "barrel[facing=up]")
        m.set(x + (1 if x < 0 else -1), y + 2, -z2, f"candle[candles={1 + i % 3},lit={'true' if i % 2 else 'false'}]")
    for z in (z2, z2 - 1):                                                    # the bare frame
        m.set(0, y + 1, z, f"{WOOD}_slab")
    m.set(-1, y + 1, z2, "tuff_brick_wall")
    m.set(-1, y + 2, z2, "candle[candles=1,lit=false]")
    sk.chest(m, 1, y + 1, z2 - 1, "shrine_room", "west")
    m.set(2, y + 1, z2, f"{WOOD}_shelf[facing=north]", data=mb.shelf_data("leather_boots", None, "fishing_rod"))
    m.set(2, y + 2, z2, f"{WOOD}_shelf[facing=north]", data=mb.shelf_data("bread", "honey_bottle", None))
    m.set(-4, y + 1, z2, f"{WOOD}_sign[rotation=8]", data=sign(lang, ("Lành: go.", "There is room", "in the boat."), ("Lành ơi đi đi.", "Thuyền còn", "một chỗ.")))
    m.set(4, y + 1, z2, "decorated_pot[facing=north]")
    for x in range(-1, 2):
        for z in range(-1, 2):
            m.set(x, y + 1, z, "cyan_carpet" if x or z else "white_carpet")
    lamp(m, -2, y + 6, 0)
    lamp(m, 2, y + 6, 0)
    drips(m, (-x2, y + 1, -z2, x2, y + 4, z2), .08, seed=kind)
    m.marks["beds"] = (0, y + 1, 0)
    return sk.Piece(f"bunks_{kind + 1}", m, feet=y + 1)


def kitchen(lang, kind):
    """The table is laid for five, one bowl has been used."""
    m = Map(17, 13, 17, seed=50 + kind, module=True)
    y, x2, z2 = 2, 4, 4
    room(m, -x2, y, -z2, x2, z2, 5)
    doorway(m, -x2 - 1, y, 0, "west")
    _exit(m, y, x2, z2, ("north", "south")[kind])
    side = -1 if kind else 1                                                  # the hearth stands where no door is
    h = d.Side(m, 0, y + 1, z2 * side, "north" if side > 0 else "south")
    for u, b in ((-3, "smoker[facing=@,lit=false]"), (-2, "tuff_bricks"), (-1, "tuff_bricks"), (0, "campfire[facing=@,lit=true]"), (1, "tuff_bricks"), (2, "water_cauldron[level=2]"), (3, "barrel[facing=@]")):
        h(u, 0, 0, b, data={"@loot": "shrine_small"} if b.startswith("barrel") else None)
    for u in (-1, 1):
        h.fill(u, 1, 0, u, 2, 0, "tuff_bricks")
    h(0, 2, 0, "tuff_brick_stairs[half=top,facing=!]")
    h.fill(-1, 3, 0, 1, 3, 0, DARK)
    h(-2, 1, 0, "decorated_pot[facing=@]")
    h(-3, 1, 0, f"{WOOD}_shelf[facing=@]", data=mb.shelf_data("cod", "salmon", "dried_kelp"))
    for x in range(-1, 3):
        m.set(x, y + 1, 0, f"{WOOD}_slab[type=top]")
        m.set(x, y + 2, 0, ("candle[candles=2,lit=true]", "flower_pot", "potted_fern", "candle[candles=1,lit=false]")[x + 1])
        for z, f in ((-1, "north"), (1, "south")):
            if (x + z) % 2:
                m.set(x, y + 1, z, f"{WOOD}_stairs[facing={f}]")
    m.set(4, y + 1, -4 * side, "barrel[facing=up]")
    m.set(4, y + 2, -4 * side, "barrel[facing=west]", data={"@loot": "shrine_small"})
    m.set(3, y + 1, -4 * side, "composter[level=5]")
    lamp(m, 0, y + 6, 0)
    m.set(0, y + 4, 0, f"{LAMP}[hanging=true]")
    drips(m, (-x2, y + 1, -z2, x2, y + 4, z2), .08, seed=9 + kind)
    m.marks["table"] = (-2, y + 1, 0)
    return sk.Piece(f"kitchen_{kind + 1}", m, feet=y + 1)


def cistern(lang, kind):
    """A flooded store: a walk on both sides, water between, drowned in it."""
    m = Map(19, 14, 17, seed=60 + kind, module=True)
    y, x2, z2 = 4, 5, 4
    room(m, -x2, y, -z2, x2, z2, 5)
    m.box(-x2 - 1, 0, -z2 - 1, x2 + 1, y - 1, z2 + 1, "tuff_bricks")
    m.box(-2, y - 2, -z2 + 1, x2 - 1, y - 1, z2 - 1, "water")
    m.box(-2, y, -z2 + 1, x2 - 1, y, z2 - 1, "water")
    m.box(-2, y, 0, x2 - 1, y, 0, f"{WOOD}_slab[type=top,waterlogged=true]")
    if kind:                                                                  # here the planks are gone in the middle
        m.box(0, y, 0, 1, y, 0, "water")
    for x, z, b in ((-1, -2, "barrel[facing=up]"), (3, 2, "chest[facing=west]"), (1, 2, "seagrass"), (2, -3, "seagrass"), (0, 3, "tuff_bricks")):
        m.set(x, y - 2, z, b + ("" if "chest" not in b else ""), data={"@loot": "shrine_room"} if "chest" in b else None)
    m.set(3, y - 2, 2, "chest[facing=west,waterlogged=true]", data={"@loot": "shrine_room"})
    doorway(m, -x2 - 1, y, 0, "west")
    _exit(m, y, x2, z2, "east" if not kind else None)
    sk.spawner(m, 1, y - 2, -3, "drowned", near=3, at_once=1)
    for z in (-z2, z2):
        for x in range(-x2, x2 + 1, 5):
            m.set(x, y + 1, z, "waxed_oxidized_copper_grate")
            m.set(x, y + 2, z, "candle[candles=2,lit=true]" if x else "decorated_pot")
    lamp(m, 1, y + 6, 0, 1)
    drips(m, (-x2, y + 1, -z2, x2, y + 4, z2), .14, seed=3 + kind)
    m.marks["walk"] = (-4, y + 1, 0)
    if not kind:
        m.marks["far side"] = (x2, y + 1, 0)
    return sk.Piece(f"cistern_{kind + 1}", m, feet=y + 1)


def altar(lang):
    """A small prayer room: offerings for the river, five lights, four of them out."""
    m = Map(15, 14, 15, seed=71, module=True)
    y, r = 2, 3
    room(m, -r, y, -r, r, r, 6)
    doorway(m, -r - 1, y, 0, "west")
    s = d.Side(m, r, y + 1, 0, "west")
    s.fill(-2, 0, 0, 2, 0, 0, "polished_deepslate")
    s.fill(-1, 1, 0, 1, 1, 0, "chiseled_tuff_bricks")
    s.fill(-1, 2, 0, 1, 4, 0, DARK)
    s(0, 2, 0, "heavy_core")
    s(0, 3, 0, "air")
    s(0, 4, 0, "tuff_brick_stairs[half=top,facing=!]")
    s(0, 3, -1, "waxed_oxidized_chiseled_copper")
    for u in (-2, 2):
        s(u, 1, 0, "candle[candles=%d,lit=false]" % (3 if u < 0 else 2))
    s(0, 0, 1, "tuff_brick_slab")
    s(0, 1, 1, "air")
    s(-1, 0, 1, "decorated_pot[facing=@]")
    s(1, 0, 1, "decorated_pot[facing=@]")
    for z in (-2, 2):
        pillar(m, 0, y + 1, z * 1, 6)
    sk.chest(m, -r, y + 1, r, "shrine_room", "north")
    for x in (-1, 0, 1):
        m.set(x, y + 1, 0, "red_carpet")
    lamp(m, -2, y + 7, 0)
    drips(m, (-r, y + 1, -r, r, y + 5, r), .12)
    m.marks["altar"] = (0, y + 1, 0)
    return sk.Piece("altar", m, feet=y + 1)


def caved_in(lang, kind):
    """Where the river won: rubble, mud, and something to dig out with a brush."""
    m = Map(13, 11, 13, seed=80 + kind, module=True)
    y, r = 2, 2 + kind
    room(m, -r, y, -r, r, r, 4)
    doorway(m, -r - 1, y, 0, "west", frame=False)
    for x in range(-r, r + 1):
        for z in range(-r, r + 1):
            h = int((x + r) * (.95 if kind == 0 else .7) - .6 + rand(x, z, seed=kind) * 1.3 + abs(z) * .25)
            for k in range(min(h, 5)):
                m.set(x, y + 1 + k, z, "gravel" if k == 0 or rand(x, k, z, seed=4) < .5 else "mud" if rand(x, z, k, seed=5) < .5 else "mossy_cobblestone")
    d.firm_ground(m)
    m.set(-r, y + 1, r, f"{LAMP}[hanging=false]")
    m.marks["end"] = (-r, y + 1, 0)
    return sk.Piece(f"caved_in_{kind + 1}", m, feet=y + 1)


def cap(lang):
    """A walled-up door, for joints where nothing else fits."""
    m = Map(5, 6, 1, module=True)
    m.box(-2, 0, 0, 2, 4, 0, "tuff_bricks")
    m.box(-1, 1, 0, 1, 3, 0, "mossy_cobblestone")
    sk.joint(m, 0, 0, 0, "south", keep="tuff_bricks", name="in", target="none")
    return sk.Piece("walled_up", m, feet=1)


def keeper(lang):
    """The sluice chamber: a dry rim, a basin that floods, the great wheel, and Lành, who never left."""
    m = Map(27, 20, 29, seed=90, module=True)
    X, Z = m.gx, m.gz
    y, R = 3, 9                                                               # y = floor of the rim, the basin lies one lower
    dist = np.hypot(X, Z)
    hall_ = dist <= R + 1.6
    z, x = np.nonzero(hall_)
    for h in range(0, y + 14):
        m.paint(np.full(len(x), h), z + m.z0, x + m.x0, WALL)
    for h in range(1, 12):                                                    # a wall eight high, then a shallow dome
        r = R + .35 if h <= 8 else R + .35 - (0, 1.6, 3.6, 6.2)[h - 8]
        z, x = np.nonzero(dist <= r)
        m.paint(np.full(len(x), y + h), z + m.z0, x + m.x0, "air")
    z, x = np.nonzero(dist <= R + .35)
    m.paint(np.full(len(x), y), z + m.z0, x + m.x0, FLOOR)
    z, x = np.nonzero(dist <= 6.35)
    m.paint(np.full(len(x), y), z + m.z0, x + m.x0, "air")
    m.paint(np.full(len(x), y - 1), z + m.z0, x + m.x0, "dark_prismarine")
    z, x = np.nonzero((dist <= 7.35) & (dist > 6.35))
    m.paint(np.full(len(x), y), z + m.z0, x + m.x0, "waxed_oxidized_cut_copper")
    m.disc(0, y - 1, 0, 3.4, "prismarine_bricks", ring=1)
    for u in range(4, 7):                                                     # gutters in four directions
        for dx, dz in DIRS.values():
            m.set(dx * u, y - 1, dz * u, "prismarine_bricks")
    for k in range(8):                                                        # eight posts carry the ring beam
        a = (k + .5) * np.pi / 4
        px, pz = round(8.6 * np.sin(a)), round(8.6 * np.cos(a))
        pillar(m, px, y + 1, pz, 8)
        lx, lz = round(7.4 * np.sin(a)), round(7.4 * np.cos(a))
        if m.get(lx, y + 1, lz) == "air" and m.get(lx, y, lz) != "air":        # a lantern at the foot of every post, on the rim
            m.set(lx, y + 1, lz, f"{LAMP}[hanging=false]")
    for k in (1, 3, 5, 7):
        a = k * np.pi / 4
        lx, lz = round(5.2 * np.sin(a)), round(5.2 * np.cos(a))
        top = next(h for h in range(y + 5, m.h) if m.get(lx, h, lz) != "air")
        lamp(m, lx, top, lz, 2)
    # south: the inner door from the hall
    m.box(-1, y + 1, R, 1, y + 3, R + 2, "air")
    m.box(-2, y - 1, R + 1, 2, y + 5, R + 2, WALL)
    m.box(-1, y + 1, R, 1, y + 3, R + 2, "air")
    m.box(-1, y, R, 1, y, R + 2, "polished_tuff")
    way_in(m, 0, y, R + 2, "south")
    # north: alcove with the vault under the wheel
    m.box(-4, y - 1, -R - 4, 4, y + 6, -R, WALL)
    m.box(-3, y + 1, -R - 3, 3, y + 4, -R + 1, "air")
    m.box(-3, y, -R - 3, 3, y, -R, "polished_tuff")
    m.box(-1, y + 1, -R - 3, 1, y + 1, -R - 3, "polished_deepslate")
    sk.vault(m, 0, y + 2, -R - 3, "shrine_vault", KEY, "south")
    m.set(-1, y + 2, -R - 3, "candle[candles=3,lit=true]")
    m.set(1, y + 2, -R - 3, "candle[candles=4,lit=true]")
    for x in (-2, 2):
        m.set(x, y + 4, -R - 2, f"{LAMP}[hanging=true]")
    sk.chest(m, 3, y + 1, -R - 3, "shrine_room", "west")
    m.set(-3, y + 1, -R - 3, "cyan_bed[part=head,facing=north]")
    m.set(-3, y + 1, -R - 2, "cyan_bed[part=foot,facing=north]")
    m.set(3, y + 1, -R - 1, "lectern[facing=west,has_book=true]", data=book(lang, {"en": "Day 43", "vi": "Ngày 43"}, "Lành",
        {"en": "Day 43.\n\nI closed the inner door from this side. It is dry here. I can hear the river on the roof.", "vi": "Ngày 43.\n\nTôi đóng cửa trong từ phía này. Ở đây khô ráo. Tôi nghe tiếng nước chảy trên mái."},
        {"en": "The wheel holds. The village is safe.\n\nWhoever reads this: do not let go of it.", "vi": "Bánh cống vẫn giữ được. Làng yên rồi.\n\nAi đọc được dòng này: đừng buông tay."}))
    wheel = y + 8
    for a in np.linspace(0, 2 * np.pi, 72, endpoint=False):                   # the great wheel hangs above the alcove
        px, py = round(3.6 * np.sin(a)), round(wheel + 3.1 * np.cos(a))
        if py > y + 4:
            m.set(px, py, -R + 1, f"stripped_{WOOD}_wood", keep=False)
    m.box(-4, y + 5, -R, 4, y + 11, -R, WALL)
    for k in range(-3, 4):
        m.set(k, wheel, -R + 1, f"stripped_{WOOD}_log[axis=x]")
        if y + 4 < wheel + k <= wheel + 3:
            m.set(0, wheel + k, -R + 1, f"stripped_{WOOD}_log[axis=y]")
    m.set(0, wheel, -R + 1, "waxed_oxidized_chiseled_copper")
    m.set(0, wheel, -R + 2, "waxed_oxidized_lightning_rod[facing=south]")
    # the fight
    sk.trial(m, 0, y, 0, "keeper", player=11)
    m.box(-1, y - 1, -1, 1, y - 1, 1, "waxed_oxidized_cut_copper")
    for s in (-1, 1):
        sk.trial(m, s * 5, y, -4, "drowned", player=9)
    m.entities.append((0, y + .1, 0, 0, "marker", {"Tags": ["@basin"]}))
    for x, z, b in ((-8, 0, "barrel[facing=up]"), (8, 1, "decorated_pot[facing=west]"), (8, 0, "decorated_pot[facing=west]")):
        m.set(x, y + 1, z, b)
    m.marks["basin"] = (2, y, 0)
    m.marks["vault"] = (0, y + 1, -R - 2)
    return sk.Piece("keeper", m, feet=y + 1)


BASIN = "dark_prismarine prismarine_bricks waxed_oxidized_cut_copper".split()


def toll(kit):
    """The keeper's one trick. Every eight seconds the bell tolls and water runs from the middle outwards; whoever still stands
    in the basin when it arrives is thrown and slowed. The rim is one step up: there it is safe."""
    ns = kit.ns
    kit.extra["tags/block/basin.json"] = {"values": ["minecraft:" + b for b in BASIN[:2]]}
    kit.loop.append(f"execute as @e[type=minecraft:drowned,tag={ns}.keeper] at @s if entity @a[distance=..24,gamemode=!spectator] run function {ns}:keeper/beat")
    at = f"execute at @e[type=marker,tag={ns}.basin,distance=..24,sort=nearest,limit=1] run function {ns}:keeper/"
    kit.functions["keeper/beat"] = [f"scoreboard players add @s {ns} 1"] + [f"execute if score @s {ns} matches {12 + k} {at[8:]}ring_{k + 1}" for k in range(4)] + [
        f"execute if score @s {ns} matches 16.. {at[8:]}hit", f"execute if score @s {ns} matches 16.. run scoreboard players set @s {ns} 0"]
    for k, r in enumerate((1.5, 3, 4.5, 6)):
        n = int(r * 7)
        ring = [f"particle minecraft:splash ~{r * np.sin(a):.2f} ~0.15 ~{r * np.cos(a):.2f} 0.12 0.05 0.12 0.1 5" for a in np.linspace(0, 2 * np.pi, n, endpoint=False)]
        ring += [f"particle minecraft:dust{{color:[0.33,0.78,0.72],scale:1.4}} ~{r * np.sin(a):.2f} ~0.12 ~{r * np.cos(a):.2f} 0 0 0 0 1" for a in np.linspace(0, 2 * np.pi, n * 2, endpoint=False)]
        kit.functions[f"keeper/ring_{k + 1}"] = [f"playsound minecraft:block.bell.use hostile @a[distance=..24] ~ ~ ~ 1.6 {.5 + k * .08:.2f}", *ring]
    test = f"unless block ~ ~-0.6 ~ #{ns}:basin unless block ~ ~-1.5 ~ #{ns}:basin run return 0"
    kit.functions["keeper/hit"] = ["particle minecraft:splash ~ ~0.4 ~ 3 0.5 3 0.6 400", "particle minecraft:bubble_pop ~ ~0.8 ~ 3 0.6 3 0.05 80", "playsound minecraft:entity.player.splash.high_speed hostile @a[distance=..24] ~ ~ ~ 1.4 0.6",
                                   f"execute as @a[distance=..8,gamemode=!spectator,gamemode=!creative] at @s run function {ns}:keeper/struck"]
    kit.functions["keeper/struck"] = [f"execute {test}", "damage @s 6 minecraft:drown", "effect give @s minecraft:levitation 1 5 true", "effect give @s minecraft:slowness 3 1 true"]


def shrine(kit, lang):
    small = ["dried_kelp 1-4 *5", "cod 1-3 *4", "string 1-3 *3", "candle 1-2 *3", "clay_ball 2-5 *3", "copper_nugget 3-8 *3", "prismarine_shard 1-3 *2", "emerald *1"]
    kit.loot("shrine_small", small, rolls="2-3")
    kit.loot("shrine_room", ["bread 1-3 *4", "copper_ingot 2-5 *4", "prismarine_crystals 1-3 *3", "iron_ingot 1-4 *3", "honey_bottle *2", "emerald 1-3 *2", {"item": "fishing_rod", "weight": 2, "wear": [.4, .9]},
                             "experience_bottle 1-2 *1"], rolls="3-5")
    kit.loot("shrine_dig", ["brick *3", "copper_nugget 1-3 *3", "angler_pottery_sherd *2", "sheaf_pottery_sherd *2", "emerald *1"], rolls=1)
    kit.loot("shrine_seal", always=[KEY], items=())
    kit.loot("shrine_vault", ["emerald 4-9 *4", "diamond 1-3 *3", "heart_of_the_sea *1", "golden_apple *2", "tide_armor_trim_smithing_template *1", "copper_block 2-4 *2"], rolls="3-4", always=[
        {"item": "trident", "name": {"en": "Lành's Boathook", "vi": "Cây Sào Của Lành"}, "color": "aqua", "lore": [{"en": "It has held a gate for a long time.", "vi": "Đã giữ một cánh cống rất lâu."}],
         "enchant": {"loyalty": 2, "impaling": 3, "unbreaking": 2}, "wear": [.7, .95]}])
    kit.fight("keeper", "drowned", total=1, at_once=1, more=(0, 0), pay="shrine_seal", pause=40, spread=2, CustomName={"en": "Lành, the Last Keeper", "vi": "Lành, Người Giữ Cống"}[lang], CustomNameVisible=True, PersistenceRequired=True,
              Tags=[f"{kit.ns}.keeper"], Health=90, attributes=[{"id": "minecraft:max_health", "base": 90}, {"id": "minecraft:attack_damage", "base": 6}, {"id": "minecraft:scale", "base": 1.45}, {"id": "minecraft:knockback_resistance", "base": .6},
                                                               {"id": "minecraft:follow_range", "base": 28}, {"id": "minecraft:movement_speed", "base": .25}],
              equipment={"mainhand": {"id": "minecraft:trident", "count": 1}, "head": {"id": "minecraft:copper_helmet", "count": 1}, "chest": {"id": "minecraft:copper_chestplate", "count": 1}, "feet": {"id": "minecraft:copper_boots", "count": 1}},
              drop_chances={"mainhand": 0, "head": 0, "chest": 0, "feet": 0})
    kit.fight("drowned", "drowned", total=2, at_once=1, more=(1, .5), pause=60, spread=2)
    toll(kit)
    codes = tuple(CODES)
    pools = {"start": [turtle(lang, k) for k in ("whole", "fallen", "grown")], "shaft": [shaft(lang, 0), shaft(lang, 1)], "hall": [hall(lang, c) for c in codes], **{f"log_{c}": [log_room(lang, c)] for c in codes},
             "ways": [way(lang, k) for k in ("straight", "right", "left")], "rooms": [bunks(lang, 0), bunks(lang, 1), kitchen(lang, 0), kitchen(lang, 1), cistern(lang, 0), cistern(lang, 1), altar(lang)],
             "ways_far": [caved_in(lang, 0), caved_in(lang, 1)], "cap": [cap(lang)], "keeper": [keeper(lang)]}
    kit.place("river_shrine", {"en": "The Keepers' Shrine", "vi": "Đền Giữ Nước"}, pools, hint={"en": "Somebody down there still holds the gate", "vi": "Dưới kia vẫn còn người giữ cống"}, where="river", every=560, ground="water", size=7, reach=90,
              terrain="none", age="tuff", chests="shrine_room", dig={"in": "gravel", "loot": "shrine_dig", "count": 2}, icon="nautilus_shell", needs=("shaft", "hall", "keeper", "ways"), ends={"ways": "cap", "rooms": "cap", "ways_far": "cap"})
