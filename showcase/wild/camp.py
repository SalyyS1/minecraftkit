"""The traders' camp: one big striped umbrella that you see from afar, wagons and tents around it, each on its own bit of ground.

The middle stands level. Four paths follow the ground outwards; every wagon at their ends takes the height it finds there.
"""
import numpy as np
from common import DIRS, Map, d, mb, mix, rand, sign, sk
from tower import _entry, _fill, _ground, G

CLOTH = {"ochre": ("yellow_terracotta", "white_wool"), "red": ("red_terracotta", "white_wool"), "green": ("green_terracotta", "white_wool")}
EARTH = mix(("coarse_dirt", 5), ("grass_block", 3), ("dirt_path", 2), size=2.4)
WOODS = "spruce"


def _emeralds(n):
    return {"id": "minecraft:emerald", "count": mb.Int(n)}


def trader(m, x, y, z, yaw, name, *trades):
    """trades = (price, item, count) or (price, item, count, name)."""
    rows = []
    for price, item, count, *more in trades:
        rows.append({"buy": _emeralds(price), "sell": {"id": f"minecraft:{item}", "count": mb.Int(count), **({"components": {"minecraft:item_name": more[0]}} if more else {})},
                     "maxUses": mb.Int(24), "uses": mb.Int(0), "rewardExp": mb.Byte(1), "xp": mb.Int(1), "priceMultiplier": mb.Float(0), "demand": mb.Int(0), "specialPrice": mb.Int(0)})
    sk.being(m, x, y, z, "wandering_trader", yaw, CustomName=name, DespawnDelay=mb.Int(0), Offers={"Recipes": rows})


def umbrella(m, x, y, z, r, cloth, rise=1.0, seed=0):
    """A cone of eight cloth stripes on one mast, with a soft edge that hangs down. y = lowest cloth layer."""
    a, b = CLOTH[cloth]
    for zz in range(-r - 1, r + 2):
        for xx in range(-r - 1, r + 2):
            q = np.hypot(xx, zz)
            if q > r + .4:
                continue
            h = int((r + .4 - q) * rise * .62)
            stripe = a if int((np.arctan2(zz, xx) + np.pi + .39) / (2 * np.pi) * 8) % 2 else b
            m.set(x + xx, y + h, z + zz, stripe)
            if q <= 1.5:
                m.set(x + xx, y + h, z + zz, a)
            elif q > r - .65 and (xx + zz) % 2:
                m.set(x + xx, y - 1, z + zz, stripe)
    return y + int(r * rise * .62)


def middle(lang, kind):
    m = Map(23, G + 24, 23, seed=60 + len(kind), module=True)
    r = np.hypot(m.gx, m.gz)
    _fill(m, r <= 8.4, G - 1, G - 1, EARTH)
    for h in range(13):
        _fill(m, r <= 8.4, G + h, G + h, "air")
    sk.legs(m, G - 1, G - 1, "dirt", taper=.32, seed=3)
    cloth = {"umbrella": "ochre", "two umbrellas": "red", "old tree": "ochre"}[kind]
    if kind == "umbrella":
        for h in range(15):
            m.set(0, G + h, 0, "stripped_spruce_log[axis=y]" if h < 12 else "spruce_fence")
        umbrella(m, 0, G + 6, 0, 7, cloth)
        for dx, dz in DIRS.values():                                          # stays
            for h in range(3):
                m.set(dx, G + 7 + h, dz, "spruce_fence")
        for sx in (-1, 1):
            for sz in (-1, 1):
                for h in range(6):
                    m.set(sx * 5, G + h, sz * 4, "spruce_fence")
                m.set(sx * 3, G + 7, sz * 2, "lantern[hanging=true]")
        for h, c in ((14, "yellow"), (12, "red")):
            m.set(1, G + h, 0, f"{c}_wall_banner[facing=east]", data=mb.banner_data(("triangle_bottom", "white")))
            m.set(0, G + h, 0, "stripped_spruce_log[axis=y]")
        fire = (0, 4)
    elif kind == "two umbrellas":
        for x, z, h, q, c in ((-3, -1, 11, 5, "red"), (4, 2, 8, 4, "ochre")):
            for k in range(h):
                m.set(x, G + k, z, "stripped_spruce_log[axis=y]" if k < h - 2 else "spruce_fence")
            umbrella(m, x, G + h - 6, z, q, c)
            for k in range(h):
                if m.get(x, G + k, z).endswith(("terracotta", "wool")):
                    m.set(x, G + k, z, "stripped_spruce_log[axis=y]")
            low = next(k for k in range(G + h - 6, G + 24) if m.get(x + 1, k, z) != "air")
            m.set(x + 1, low - 1, z, "lantern[hanging=true]")
        m.set(-2, G + 10, -1, "red_wall_banner[facing=east]", data=mb.banner_data(("triangle_bottom", "white")))
        m.set(-3, G + 10, -1, "stripped_spruce_log[axis=y]")
        fire = (1, -4)
    else:                                                                     # a dead tree hung with lanterns
        m.tube([(0, G - 1, -1), (.4, G + 4, -1), (-.3, G + 8, 0), (0, G + 11, 0)], (1.5, .7), "stripped_oak_wood")
        for ang, y0, n in ((.3, 6, 6), (2.0, 7, 5), (3.5, 5, 6), (4.9, 8, 5), (1.2, 10, 3)):
            pts = [(0, G + y0, 0)] + [(np.cos(ang) * n * t, G + y0 + 3.2 * t ** .7, np.sin(ang) * n * t) for t in (.35, .7, 1)]
            m.tube(pts, .6, "stripped_oak_wood")
            x, y, z = (round(v) for v in pts[-1])
            low = next((h for h in range(y + 1, y - 3, -1) if m.get(x, h, z) != "air"), None)
            if low:
                k = 1 + int(ang * 7) % 3
                for c in range(1, k + 1):
                    m.set(x, low - c, z, "iron_chain")
                m.set(x, low - k - 1, z, "lantern[hanging=true]")
        fire = (0, 4)
    fx, fz = fire
    m.set(fx, G, fz, "campfire[lit=true]")                                    # the fire with a pot, seats on three sides
    m.set(fx, G - 1, fz, "cobblestone")
    for dx, dz in ((-1, 0), (1, 0)):
        m.set(fx + dx, G - 1, fz + dz, "cobblestone")
        m.set(fx + dx, G, fz, "cobblestone_slab")
    for dx, look in ((-3, "west"), (3, "east")):
        for dz in (-1, 0):
            m.set(fx + dx, G, fz + dz, f"spruce_stairs[facing={look}]")
    sk.drop_loose(m, G)
    side = 1 if fz > 0 else -1
    for x, z, b in ((-4, -4, "red_carpet"), (-3, -4, "red_carpet"), (-4, -3, "red_carpet"), (-3, -3, "yellow_carpet"), (-5, -4, "barrel[facing=up]"), (5, -3, "barrel[facing=up]"), (6, -3, "hay_block"), (5, -4, "crafting_table"), (4, -4, "decorated_pot"),
                    (-6, 1, "spruce_log[axis=z]"), (-6, 2, "spruce_log[axis=z]"), (6, 2, "jukebox")):
        if m.get(x, G, z) == "air" and abs(z) > 0:
            m.set(x, G, z, b)
    x, z = next((x, z) for x, z in ((5, -2), (-6, -2), (6, -2), (-6, 4), (6, 4)) if all(m.get(x, G + h, z) == "air" for h in range(4)))
    sk.chest(m, x, G, z, "camp_maps", "west" if x > 0 else "east")            # the way to the shrine is in every camp
    if m.get(-5, G + 1, -4) == "air":
        m.set(-5, G + 1, -4, "lantern")
    m.set(-2, G, 6 * side, "spruce_sign[rotation=%d]" % (8 if side > 0 else 0), data=sign(lang, ("Sit down.", "Soup is free,", "stories are", "one emerald."), ("Ngồi đi.", "Canh miễn phí,", "chuyện kể thì", "một ngọc.")))
    for look, (dx, dz) in DIRS.items():                                       # the ways out
        x, z = dx * 9, dz * 9
        for t in range(-1, 2):
            px, pz = x + (t if dz else 0), z + (t if dx else 0)
            m.set(px, G - 1, pz, "dirt_path")
            m.box(px, G, pz, px, G + 2, pz, "air")
            m.box(px - dx, G, pz - dz, px - dx, G + 2, pz - dz, "air")
            if m.get(px - dx, G, pz - dz) == "air":
                m.set(px - dx, G - 1, pz - dz, "dirt_path")
        sk.joint(m, x, G - 1, z, look, "ways_maps" if look == "north" else "ways", keep="dirt_path", name="out", target="in", first=5 if look == "north" else 0)
    sk.legs(m, G - 1, 9, "dirt", where=np.maximum(np.abs(m.gx), np.abs(m.gz)) == 9)
    m.a[:, np.maximum(np.abs(m.gx), np.abs(m.gz)) > 9] = 0
    m.carved[:, np.maximum(np.abs(m.gx), np.abs(m.gz)) > 9] = False
    sk.anchor(m, 0, G, 0, keep="dirt")
    m.marks["fire"] = (fx, G, fz + (2 if fz < 0 else -1) if kind != "umbrella" else fz + 2)
    return sk.Piece(kind.replace(" ", "_"), m, feet=G)


def path(lang, kind, goal="plots"):
    """Trodden ground, three wide; it takes the height of every column. A lantern on a post every few steps."""
    m = Map(9, 6, 11, seed=70 + kind, module=True)
    n = 3 + kind
    for z in range(-n, n + 1):
        bend = 0 if abs(z) > n - 2 or not kind else round(1.3 * np.sin(z * 1.3 + kind))
        for x in range(-2, 3):
            if abs(x) < 2 and rand(x, z, seed=kind) < .9 or rand(x, z, seed=kind) < .25:
                m.set(x + bend, 0, z, ("dirt_path", "dirt_path", "coarse_dirt")[int(rand(z, x, seed=9) * 3)])
    s = 1 if kind % 2 else -1
    m.set(3 * s, 0, 0, "coarse_dirt")
    m.set(3 * s, 1, 0, "spruce_fence")
    m.set(3 * s, 2, 0, "spruce_fence")
    m.set(3 * s, 3, 0, "lantern")
    if kind == 1:
        m.set(-3, 0, 2, "coarse_dirt")
        m.set(-3, 1, 2, "hay_block")
        m.set(-3, 0, 1, "coarse_dirt")
        m.set(-3, 1, 1, "barrel[facing=up]")
    for z in (-n, n):
        m.set(0, 0, z, "dirt_path")
    sk.joint(m, 0, 0, -n, "north", keep="dirt_path", name="in", target="none")
    sk.joint(m, 0, 0, n, "south", goal, keep="dirt_path", name="out", target="in")
    return sk.Piece(f"path_{goal}_{kind + 1}", m, feet=1, follow=True, age="path")


def _wheel(m, x, y, z, look):
    """Two by two boards that stand flat against the wagon."""
    s = d.Side(m, x, y, z, look)
    s(0, 0, 0, "dark_oak_trapdoor[open=true,facing=@]")
    s(-1, 0, 0, "dark_oak_trapdoor[open=true,facing=@]")
    s(0, 1, 0, "dark_oak_trapdoor[open=true,facing=@]")
    s(-1, 1, 0, "dark_oak_trapdoor[open=true,facing=@]")


def wagon(m, z, cloth, broken=False):
    """A covered wagon across the plot, open to the visitor (north). Inside: 7 long, 3 wide. Returns the height of its floor."""
    y = G                                                                     # the bed is a half block above the ground: the counter ends at chest height
    a, b = CLOTH[cloth]
    for x in range(-4, 5):
        for o in (-1, 0, 1):
            m.set(x, y, z + o, "spruce_slab[type=top]")
        for o in (-2, 2):                                                     # side boards
            if o == 2 or abs(x) > 2:
                m.set(x, y + 1, z + o, "spruce_trapdoor[open=true,facing=%s]" % ("south" if o > 0 else "north"))
                m.set(x, y, z + o, "spruce_stairs[half=top,facing=%s]" % ("north" if o > 0 else "south"))
            else:
                m.set(x, y, z + o, "spruce_slab[type=top]")
    for x in range(-4, 5):                                                    # hoops under cloth, two blocks to a stripe
        c = a if (x + 4) // 2 % 2 else b
        m.set(x, y + 2, z + 2, c)
        m.set(x, y + 3, z + 2, c)
        m.set(x, y + 4, z + 1, c)
        m.set(x, y + 5, z, c)
        m.set(x, y + 4, z - 1, c)
        if abs(x) > 2:
            m.set(x, y + 2, z - 2, c)
            m.set(x, y + 3, z - 2, c)
        else:                                                                 # the side is rolled up into an awning
            m.set(x, y + 4, z - 2, c)
            m.set(x, y + 3, z - 2, c)                                         # one block of gap above the counter: seen, but not climbed
            m.set(x, y + 3, z - 3, c)
    for x in (-2, 2):                                                         # posts of the awning
        for h in range(y, y + 3):
            m.set(x, h, z - 3, "spruce_fence")
    for x in range(-1, 2):                                                    # counter
        m.set(x, y + 1, z - 2, "spruce_slab")
    for x in (-2, 2):
        m.set(x, y + 1, z - 2, "barrel[facing=north]" if x < 0 else "stripped_spruce_log[axis=y]")
    for x in (-4, 4):                                                         # ends: one shut, one with a door flap
        for o in (-1, 0, 1):
            for h in (1, 2, 3):
                if x < 0 or o:
                    m.set(x, y + h, z + o, b if h > 1 else "spruce_planks")
        m.set(x, y + 4, z, b)
    for x, side in ((-3, "north"), (4, "north"), (-2, "south"), (3, "south")):
        if broken and (x, side) == (4, "north"):
            continue
        _wheel(m, x, y, z + (-3 if side == "north" else 3), side)
    for o in (-1, 1):                                                         # shafts
        for k in range(3):
            m.set(5 + k, y, z + o, "spruce_fence" if k else "stripped_spruce_log[axis=x]")
    m.set(5, y, z, "spruce_stairs[facing=west]")
    m.set(0, y + 4, z, "lantern[hanging=true]")
    return y + 1


def merchant(lang, kind):
    """Three wagons with three trades. The trader stands behind the counter, the wagon is his bedroom as well."""
    m = Map(23, G + 14, 19, seed=80 + len(kind), module=True)
    _ground(m, 8.4, 6.6, len(kind), EARTH, high=9)
    names = {"cloth": ({"en": "Mai, cloth and dyes", "vi": "Mai, vải và thuốc nhuộm"}, "red"), "herbs": ({"en": "Old Bách, herbs", "vi": "Bác Bách, lá thuốc"}, "green"), "maps": ({"en": "Tư, maps and odd things", "vi": "Tư, bản đồ và đồ lạ"}, "ochre")}
    name, cloth = names[kind]
    y = wagon(m, 1, cloth)
    if kind == "cloth":
        goods = (("loom[facing=east]", -3, 0), ("red_wool", -3, 1), ("yellow_wool", -3, 2))
        trader(m, 0, y, 0, 180, name[lang], (1, "white_wool", 8), (1, "red_dye", 6), (1, "blue_dye", 6), (3, "leather_boots", 1), (5, "saddle", 1), (2, "lead", 2))
        shelf, counter = ("string", "red_dye", "white_dye"), ("potted_red_tulip", "red_carpet", "white_candle[candles=2,lit=true]")
    elif kind == "herbs":
        goods = (("brewing_stand[has_bottle_0=true]", -3, 0), ("water_cauldron[level=2]", -3, 1), ("composter[level=8]", -3, 2))
        trader(m, 0, y, 0, 180, name[lang], (1, "sweet_berries", 8), (1, "brown_mushroom", 6), (2, "honey_bottle", 3), (3, "golden_carrot", 3), (4, "glow_berries", 12), (12, "golden_apple", 1))
        shelf, counter = ("honey_bottle", "sugar", "glass_bottle"), ("potted_fern", "potted_blue_orchid", "green_candle[candles=3,lit=true]")
    else:
        goods = (("cartography_table", -3, 0), ("chiseled_bookshelf[facing=east,slot_0_occupied=true,slot_1_occupied=true,slot_4_occupied=true]", -3, 1), ("bookshelf", -3, 2))
        trader(m, 0, y, 0, 180, name[lang], (2, "compass", 1), (1, "paper", 12), (4, "spyglass", 1), (3, "clock", 1), (6, "name_tag", 1), (8, "ender_pearl", 2))
        shelf, counter = ("compass", "paper", "spyglass"), ("decorated_pot", "potted_dead_bush", "candle[candles=2,lit=true]")
        sk.chest(m, 4, G, -4, "camp_maps", "north")
        m.set(3, G, -4, "spruce_sign[rotation=8]", data=sign(lang, ("The shrine in the", "river. Take one.", "I will not go", "there again."), ("Bản đồ tới đền", "dưới sông.", "Cứ lấy. Tôi không", "quay lại đó đâu.")))
    for b, x, z in goods:
        m.set(x, y, z, b)
    m.set(3, y, 2, f"{'red' if kind != 'herbs' else 'green'}_bed[part=head,facing=south]")
    m.set(3, y, 1, f"{'red' if kind != 'herbs' else 'green'}_bed[part=foot,facing=south]")
    m.set(-3, y + 1, 2, "spruce_shelf[facing=north]", data=mb.shelf_data(*shelf))
    for x, b in zip((-1, 0, 1), counter):
        if x:                                                                 # the middle stays free for the trader
            m.set(x, y, -1, "spruce_slab[type=double]")
            m.set(x, y + 1, -1, b)
    for x, z, look in ((-1, 0, "east"), (1, 0, "east"), (0, 1, "south")):      # one step to stand on: he stays within reach of the customer, and he can jump over anything lower
        m.set(x, y, z, f"spruce_fence_gate[facing={look}]")
    for x, z, b in ((-6, 0, "hay_block"), (-6, 1, "hay_block[axis=x]"), (-6, -1, "barrel[facing=up]"), (-5, -3, "barrel[facing=up]"), (6, -2, "decorated_pot")):
        if m.get(x, G - 1, z) != "air":
            m.set(x, G, z, b)
    m.set(-5, G + 1, -3, "lantern")
    _entry(m, -7)
    m.box(-1, G, -6, 1, G + 2, -4, "air")
    m.box(-1, G - 1, -6, 1, G - 1, -3, "dirt_path")
    m.marks["counter"] = (0, G, -3)
    return sk.Piece(f"merchant_{kind}", m, feet=G)


def repair(lang):
    """The fourth wagon did not make it: the wheel lies in the grass, the load stands next to it."""
    m = Map(23, G + 14, 19, seed=88, module=True)
    _ground(m, 8.4, 6.6, 6, EARTH, high=9)
    y = wagon(m, 1, "green", broken=True)
    for x in (-1, 1):
        m.set(x, y, 0, "barrel[facing=up]")
    m.set(0, y, 2, "chest[facing=north]", data={"@loot": "camp"})
    for x, z, b in ((4, -4, "dark_oak_trapdoor[half=bottom]"), (5, -4, "dark_oak_trapdoor[half=bottom]"), (4, -3, "dark_oak_trapdoor[half=bottom]"), (5, -3, "dark_oak_trapdoor[half=bottom]")):
        m.set(x, G, z, b)
    for x, z, b in ((-4, -3, "smithing_table"), (-5, -3, "grindstone[face=floor,facing=north]"), (-6, 0, "spruce_log[axis=z]"), (-6, 1, "spruce_log[axis=z]"), (-5, -2, "barrel[facing=up]"), (6, -1, "hay_block")):
        m.set(x, G, z, b)
    m.set(-6, G + 1, 0, "spruce_log[axis=z]")
    m.set(4, G, -2, "cobblestone")                                            # the axle rests on stones
    m.set(3, G, -2, "cobblestone")
    _entry(m, -7)
    m.box(-1, G, -6, 1, G + 2, -4, "air")
    m.box(-1, G - 1, -6, 1, G - 1, -3, "dirt_path")
    m.marks["work place"] = (0, G, -3)
    return sk.Piece("repair", m, feet=G)


def bell_tent(lang, kind):
    """A round tent with a real room: beds in a ring, a rug, one chest. Two cloths, two layouts."""
    m = Map(17, G + 14, 17, seed=90 + kind, module=True)
    _ground(m, 6.4, 6.6, 9 + kind, EARTH, high=9)
    r = np.hypot(m.gx, m.gz)
    a, b = CLOTH[("red", "green")[kind]]
    ang = ((np.arctan2(m.gz, m.gx) + np.pi + .2) / (2 * np.pi) * 10).astype(int) % 2
    for h, q in ((0, 4.4), (1, 4.4), (2, 4.0), (3, 3.1), (4, 2.2), (5, 1.3), (6, .5)):
        ring = (r <= q) & (r > q - 1.15)
        for z, x in zip(*np.nonzero(ring)):
            m.set(x + m.x0, G + h, z + m.z0, a if ang[z, x] else b)
    for h in range(8):
        m.set(0, G + h, 0, "spruce_fence")
    m.set(0, G + 6, 0, a)
    m.box(-1, G, -5, 1, G + 1, -3, "air")                                     # the flap
    m.set(0, G + 2, -4, "air")
    for x in (-2, 2):
        m.set(x, G, -5, "spruce_fence")
        m.set(x, G + 1, -5, "lantern")
    for x in range(-3, 4):
        for z in range(-3, 4):
            if m.get(x, G, z) == "air" and np.hypot(x, z) < 3.4:
                m.set(x, G, z, "white_carpet" if (x + z) % 4 == 0 else ("red_carpet", "green_carpet")[kind])
    c = ("red", "green")[kind]
    for x, z, look in (((-3, 0, "west"), (3, 0, "east"), (0, 3, "south")) if kind == 0 else ((-3, 1, "west"), (3, 1, "east"))):
        dx, dz = DIRS[look]
        m.set(x, G, z, f"{c}_bed[part=head,facing={look}]")
        m.set(x - dx, G, z - dz, f"{c}_bed[part=foot,facing={look}]")
    if kind == 0:
        sk.chest(m, -2, G, 2, "camp", "east")
        m.set(2, G, 2, "barrel[facing=up]")
    else:
        sk.chest(m, 0, G, 3, "camp", "north")
        m.set(1, G, 3, "decorated_pot")
        m.set(-1, G, 3, "barrel[facing=up]")
        m.set(-1, G + 1, 3, "candle[candles=2,lit=true]")
    m.set(1, G + 3, 0, "air")
    m.set(5, G, 1, "spruce_fence")
    m.set(5, G, 3, "hay_block")
    m.set(-5, G, 2, "campfire[lit=false]")
    m.marks["bed"] = (1, G, 1)
    _entry(m, -7)
    m.box(-1, G, -6, 1, G + 2, -5, "air")
    m.box(-1, G - 1, -6, 1, G - 1, -4, "dirt_path")
    return sk.Piece(f"tent_{kind + 1}", m, feet=G)


def pen(lang):
    """The animals of the caravan: a fence, hay, water, two llamas."""
    m = Map(17, G + 12, 17, seed=96, module=True)
    _ground(m, 6.6, 6.6, 12, mix(("coarse_dirt", 4), ("grass_block", 5), ("podzol", 1), size=2.4), high=8)
    pts = [(-4, -3), (4, -3), (5, 0), (4, 4), (-4, 4), (-5, 0)]
    for x in range(-4, 5):
        for z in (-3, 4):
            m.set(x, G, z, "spruce_fence")
    for z in range(-3, 5):
        for x in (-4, 4):
            m.set(x, G, z, "spruce_fence")
    m.set(0, G, -3, "spruce_fence_gate[facing=north]")
    for x, z in pts[:2]:
        m.set(x, G + 1, z, "lantern")
    for x in range(-3, 0):
        m.set(x, G, 3, "hay_block" if x < -1 else "hay_block[axis=x]")
        m.set(x, G + 3, 3, "spruce_slab")
        m.set(x, G + 3, 2, "spruce_slab")
    for x in (-4, 0):
        for h in range(3):
            m.set(x, G + h, 4 if x else 3, "spruce_fence")
    for h in range(1, 3):
        m.set(-4, G + h, 3, "spruce_fence")
        m.set(-4, G + h, 2, "spruce_fence")
        m.set(0, G + h, 3, "spruce_fence")
    m.set(-4, G + 3, 2, "spruce_slab")
    m.set(-4, G + 3, 3, "spruce_slab")
    m.set(0, G + 3, 3, "spruce_slab")
    m.set(0, G + 3, 2, "spruce_slab")
    m.set(-3, G + 1, 3, "hay_block")
    m.set(3, G, 3, "water_cauldron[level=3]")
    m.set(3, G, -2, "composter[level=4]")
    for x, z, yaw, v, c in ((1, 0, 40, 0, "red_carpet"), (-2, 0, 200, 3, "yellow_carpet")):
        sk.being(m, x, G, z, "llama", yaw, Variant=mb.Int(v), Tame=mb.Byte(1), Strength=mb.Int(3), equipment={"body": {"id": f"minecraft:{c}", "count": mb.Int(1)}})
    m.marks["gate"] = (0, G, -5)
    _entry(m, -7)
    m.box(-1, G, -6, 1, G + 2, -4, "air")
    m.box(-1, G - 1, -6, 1, G - 1, -4, "dirt_path")
    return sk.Piece("pen", m, feet=G)


def cook(lang):
    """The kitchen: an awning, two smokers, a long table with a pot of soup."""
    m = Map(17, G + 12, 17, seed=99, module=True)
    _ground(m, 6.6, 6.4, 14, EARTH, high=8)
    for x in (-4, 4):
        for z in (0, 4):
            for h in range(3 if z else 4):
                m.set(x, G + h, z, "spruce_fence")
    a, b = CLOTH["ochre"]
    for x in range(-5, 6):
        c = a if (x + 5) // 2 % 2 else b
        for z, h in ((-1, 3), (0, 4), (1, 4), (2, 4), (3, 3), (4, 3), (5, 2)):
            m.set(x, G + h, z, c)
    for x, b_ in ((-3, "smoker[facing=north,lit=true]"), (-2, "barrel[facing=north]"), (-1, "smoker[facing=north,lit=true]"), (0, "water_cauldron[level=3]"), (1, "barrel[facing=up]"), (2, "crafting_table"), (3, "composter[level=6]")):
        m.set(x, G, 3, b_, data={"@loot": "camp_food"} if b_ == "barrel[facing=north]" else None)
    m.set(1, G + 1, 3, "cake")
    m.set(-2, G + 1, 3, "spruce_shelf[facing=north]", data=mb.shelf_data("bread", "cooked_mutton", "carrot"))
    for x in range(-2, 3):
        m.set(x, G, 0, "spruce_slab[type=top]")
    for x in (-2, 1, 2):
        m.set(x, G, -1, "spruce_stairs[facing=south]")
    for x, b_ in ((-2, "flower_pot"), (0, "candle[candles=3,lit=true]"), (2, "decorated_pot")):
        m.set(x, G + 1, 0, b_)
    m.set(0, G + 3, 1, "lantern[hanging=true]")
    m.set(-5, G, 2, "spruce_log[axis=z]")
    m.set(-5, G, 1, "spruce_log[axis=z]")
    m.marks["table"] = (0, G, 1)
    _entry(m, -7)
    m.box(-1, G, -6, 1, G + 2, -4, "air")
    m.box(-1, G - 1, -6, 1, G - 1, -3, "dirt_path")
    return sk.Piece("cook", m, feet=G)


def camp(kit, lang):
    kit.loot("camp", ["bread 1-4 *5", "leather 1-4 *3", "string 2-6 *3", "emerald 1-3 *3", "apple 1-3 *3", "white_wool 1-4 *2", "lead *2", "saddle *1"], rolls="3-5")
    kit.loot("camp_food", ["bread 1-3 *4", "carrot 2-5 *3", "potato 2-5 *3", "cooked_mutton 1-2 *2", "honey_bottle *1"], rolls="2-3")
    kit.loot("camp_maps", ["paper 2-5 *3", "compass *1", "emerald *1", "feather 1-3 *2"], rolls="2", always=[{"map_to": "river_shrine", "name": {"en": "The shrine in the river", "vi": "Ngôi đền dưới sông"}, "color": "aqua"}])
    kit.place("traders_camp", {"en": "The Traders' Camp", "vi": "Trại Buôn Dọc Đường"}, {
        "start": [middle(lang, k) for k in ("umbrella", "two umbrellas", "old tree")], "ways_maps": [path(lang, 0, "maps"), path(lang, 1, "maps")], "ways": [path(lang, k) for k in range(3)], "maps": [merchant(lang, "maps")],
        "plots": [merchant(lang, "cloth"), merchant(lang, "herbs"), repair(lang), bell_tent(lang, 0), bell_tent(lang, 1), pen(lang), cook(lang)]}, hint={"en": "Soup is free, stories cost an emerald", "vi": "Canh miễn phí, chuyện kể một viên ngọc"},
        where="plains", every=480, size=4, reach=48, age=(), chests="camp", icon="bell", needs=("plots",))
