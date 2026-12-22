"""The hill watchtower: one tower, four fates. It was built to light a fire when the shrine's bell rings; the wood is still there.

standing  whole up to the fire bowl            split    one side has come down, you look into the rooms
toppled   a stump; the head lies down the hill   grown    an oak has grown through it
"""
import numpy as np
from common import DIRS, Map, book, d, mb, mix, rand, sign, sk

F = 12                                       # first free layer; below it is foundation
STONE = mix(("stone_bricks", 7), ("cobblestone", 3), ("polished_andesite", 1), size=2.2)
BASE = mix(("cobblestone", 5), ("mossy_cobblestone", 2), ("stone_bricks", 2), size=2)
FLOORS = 3
H = 5                                        # from floor to floor
TOP = F + FLOORS * H                         # floor layer of the lookout
RAGS = "red"


def _round(m, half):
    """Square with cut corners."""
    return (np.maximum(np.abs(m.gx), np.abs(m.gz)) <= half) & (np.abs(m.gx) + np.abs(m.gz) <= half * 2 - 2)


def _inside(m):
    return (np.maximum(np.abs(m.gx), np.abs(m.gz)) <= 3) & (np.abs(m.gx) + np.abs(m.gz) <= 5)


def _fill(m, mask, y1, y2, block):
    z, x = np.nonzero(mask)
    for y in range(y1, y2 + 1):
        m.paint(np.full(len(x), y), z + m.z0, x + m.x0, block)


def body(seed, floors=FLOORS):
    m = Map(27, TOP + 16, 27, seed=seed, module=True)
    out, inner = _round(m, 4), _inside(m)
    _fill(m, _round(m, 5), 0, F - 1, BASE)
    _fill(m, _round(m, 5) & ~out, F, F, BASE)
    top = F + floors * H
    _fill(m, out & ~inner, F, top - 1, STONE)
    _fill(m, inner, F, top - 1, "air")
    _fill(m, inner, F - 1, F - 1, mix(("cobblestone", 4), ("polished_andesite", 2), size=2))
    for y in range(F, F + 3):                                                 # buttress steps at the foot
        for look, (dx, dz) in DIRS.items():
            for t in (-3, 3):
                x, z = (dx * 5 + (t if dz else 0)), (dz * 5 + (t if dx else 0))
                m.set(x, y, z, "cobblestone" if y < F + 2 else f"cobblestone_stairs[facing={mb.OPP[look]}]")
    for k in range(1, floors + 1):                                            # floors with a hole for the flight
        y = F + k * H - 1
        _fill(m, inner, y, y, "spruce_planks")
        for x in range(-3, 4):
            if m.get(x, y, 0) != "air":
                m.set(x, y - 1 if k <= floors else y, 0, "stripped_spruce_log[axis=x]")
    for k in range(floors):
        _flight(m, F + k * H, k % 2)
        for look in ("north", "east", "south", "west"):                       # slits
            s = d.Side(m, DIRS[look][0] * 4, F + k * H, DIRS[look][1] * 4, look)
            if k == 0 and look == "south":
                continue
            u = 0 if (k + ("north", "east", "south", "west").index(look)) % 2 else (1 if look in ("north", "south") else 0)
            s.fill(u, 1, 0, u, 2, 0, "air")
            s(u, 0, 1, "cobblestone_stairs[half=top,facing=!]") if k else None
    s = d.Side(m, 0, F, 4, "south")                                           # door
    s.fill(-1, 0, 0, 1, 2, 0, "air")
    s(-1, 2, 0, "stone_brick_stairs[half=top,facing=<]")
    s(1, 2, 0, "stone_brick_stairs[half=top,facing=>]")
    s(0, 2, 0, "air")
    for u in (-2, 2):
        s.fill(u, 0, 0, u, 3, 0, "stone_bricks")
    s.fill(-1, 3, 0, 1, 3, 0, "chiseled_stone_bricks")
    s.fill(-1, 0, 1, 1, 2, 1, "air")
    s.fill(-1, -1, 1, 1, -1, 1, "cobblestone")
    _rooms(m, floors)
    m.marks["guard room"] = (0, F, 0)
    return m


def _flight(m, y, turn):
    """Five steps along the west wall (turn 0) or the east wall, up to the next floor."""
    x = -3 if turn == 0 else 3
    for k in range(H):
        z = (2 - k) if turn == 0 else (-2 + k)
        look = "north" if turn == 0 else "south"
        m.set(x, y + k, z, f"spruce_stairs[facing={look}]")
        if k:
            m.set(x, y + k - 1, z, f"spruce_stairs[half=top,facing={mb.OPP[look]}]")
        for h in range(1, 4):
            if y + k + h <= y + H - 1 + 3:
                m.set(x, y + k + h, z, "air")


def _rooms(m, floors):
    y = F                                                                     # guard room
    for x, z, b in ((3, -2, "barrel[facing=up]"), (3, -1, "barrel[facing=west]"), (2, -3, "grindstone[face=floor,facing=south]"), (1, -3, "spruce_shelf[facing=south]"), (2, 3, "composter[level=6]"), (-1, -3, "spruce_slab[type=top]")):
        m.set(x, y, z, b, data=mb.shelf_data("iron_sword", None, "bow") if "shelf" in b else {"@loot": "tower_small"} if "west" in b else None)
    m.set(-1, y + 1, -3, "candle[candles=2,lit=false]")
    m.set(3, y + 1, -2, "lantern")
    if floors < 2:
        return
    y = F + H                                                                 # sleeping room: two beds for a watch of three, the third one stands upstairs
    for x, z, look in ((-1, -3, "north"), (1, -3, "north")):
        m.set(x, y, z, f"red_bed[part=head,facing={look}]")
        m.set(x, y, z + 1, f"red_bed[part=foot,facing={look}]")
    m.set(0, y, -3, "barrel[facing=up]")
    m.set(0, y + 1, -3, "candle[candles=1,lit=false]")
    sk.chest(m, -2, y, 3, "tower_room", "north")
    m.set(-1, y + 1, 3, "spruce_shelf[facing=north]", data=mb.shelf_data("leather_boots", "bowl", None))
    m.set(0, y, 3, "spruce_slab[type=top]")
    m.set(1, y, 3, "spruce_stairs[facing=east]")
    m.set(0, y + 1, 3, "flower_pot")
    if floors < 3:
        return
    y = F + 2 * H                                                             # store: wood that never got upstairs
    for x, z, b in ((2, -3, "spruce_log[axis=x]"), (1, -3, "spruce_log[axis=x]"), (0, -3, "spruce_log[axis=x]"), (3, -2, "hay_block"), (0, 3, "barrel[facing=up]"), (1, 3, "barrel[facing=north]")):
        m.set(x, y, z, b, data={"@loot": "tower_small"} if b == "barrel[facing=north]" else None)
    m.set(1, y + 1, -3, "spruce_log[axis=x]")
    m.set(2, y + 1, -3, "spruce_log[axis=x]")
    m.set(1, y + 1, 3, "decorated_pot")
    m.set(0, y + 1, 3, "lantern")


def lookout(m, lang, y=TOP, roof=1.0, seed=0):
    """The wooden head: a gallery on brackets, the fire bowl in the middle with dry wood in it, half a roof."""
    ring = _round(m, 6)
    _fill(m, ring, y - 1, y - 1, "spruce_planks")
    _fill(m, _round(m, 4), y - 1, y - 1, STONE)
    _fill(m, ring, y, y + 4, "air")
    for look, (dx, dz) in DIRS.items():                                       # brackets
        s = d.Side(m, dx * 5, y - 2, dz * 5, look)
        for u in (-3, 0, 3):
            s(u, 0, 0, "spruce_stairs[half=top,facing=!]")
            s(u, 0, 1, "spruce_trapdoor[half=top,open=false,facing=@]")
        for u in range(-4, 5):
            s(u, 2, 1, "spruce_fence")
    for a in (-1, 1):
        for b in (-1, 1):
            for x, z in ((4, 6), (5, 5), (6, 4)):
                m.set(a * x, y, b * z, "spruce_fence")
            for h in range(4):
                m.set(a * 5, y + h, b * 5, "stripped_spruce_log[axis=y]")
    top = d.Roof(m, y + 3)
    top.hip(-6, -6, 6, 6, (2, 2, 2, 2))
    top.t[(np.maximum(np.abs(m.gx), np.abs(m.gz)) < 3)] = -1                  # the smoke needs a way out
    hole = mb.value_noise(m.gx / 2.4, m.gz / 2.4, seed=seed + 3) * .7 + (m.gx - m.gz) / 14
    if roof < 1:
        top.t[hole > roof - .45] = -1
    top.build("dark_oak", "spruce")
    # the fire that was never lit
    m.box(-1, y, -1, 1, y, 1, "cobblestone")
    for look, (dx, dz) in DIRS.items():
        m.set(dx * 2, y, dz * 2, f"cobblestone_stairs[facing={mb.OPP[look]}]")
    for x, z, b in ((0, 0, "hay_block"), (1, 0, "spruce_log[axis=z]"), (-1, 0, "spruce_log[axis=z]"), (0, 1, "campfire[lit=false,facing=north]"), (0, -1, "campfire[lit=false,facing=south]"), (1, 1, "cobblestone_wall"), (-1, 1, "cobblestone_wall"), (1, -1, "cobblestone_wall"), (-1, -1, "cobblestone_wall")):
        m.set(x, y + 1, z, b)
    m.set(0, y + 2, 0, "spruce_log[axis=x]")
    # Thuc pulled his bed next to it
    m.set(-4, y, -3, "red_bed[part=head,facing=north]")
    m.set(-4, y, -2, "red_bed[part=foot,facing=north]")
    m.set(-3, y, -4, "barrel[facing=up]")
    m.set(-3, y + 1, -4, "candle[candles=1,lit=false]")
    m.set(0, y, -5, "lectern[facing=south,has_book=true]", data=watch_book(lang))
    sk.chest(m, 4, y, -4, "tower_top", "south")
    # the flight comes up through the floor
    for z in range(-2, 3):
        m.set(-3, y - 1, z, "spruce_stairs[facing=north]" if z == -2 else "air")
    for z in range(-1, 3):
        m.set(-2, y, z, "spruce_fence")
    m.set(-3, y, 3, "spruce_fence")
    m.box(-3, y, -2, -3, y + 2, 2, "air")


def watch_book(lang):
    return book(lang, {"en": "Watch order", "vi": "Lệnh canh"}, "Thức",
        {"en": "When the bell at the river rings three times, light the fire.\n\nThe village needs one hour to climb the hill.", "vi": "Nghe chuông dưới sông gióng ba tiếng thì đốt lửa.\n\nDân làng cần một giờ để lên tới đồi."},
        {"en": "Night 40.\n\nNine days without relief. The other two went down for bread.", "vi": "Đêm 40.\n\nChín ngày không ai lên thay. Hai người kia xuống mua bánh."},
        {"en": "Night 42.\n\nI only closed my eyes for a moment.\n\nWas that a bell?", "vi": "Đêm 42.\n\nTôi chỉ mới chợp mắt một chút.\n\nHình như có tiếng chuông?"})


def _flag(m, x, y, z, high=6):
    for h in range(high):
        m.set(x, y + h, z, "spruce_fence")
    for h in (high - 1, high - 3):
        m.set(x + 1, y + h, z, f"{RAGS}_wall_banner[facing=east]", data=mb.banner_data(("triangles_bottom", "black"), ("stripe_center", "white")))


def _rubble(m, x, z, r, seed=0, high=2.2):
    """A heap of fallen stone that lies on the ground layer."""
    for zz in range(-r, r + 1):
        for xx in range(-r, r + 1):
            h = high * (1 - (xx * xx + zz * zz) ** .5 / (r + .6)) + rand(x + xx, z + zz, seed=seed) * 1.2 - .5
            X, Z = x + xx, z + zz
            for k in range(int(max(0, h) + .5)):
                if m.get(X, F + k, Z) == "air":
                    last = k == int(max(0, h) + .5) - 1
                    pick = rand(X, k, Z, seed=seed + 1)
                    m.set(X, F + k, Z, ("cobblestone_slab" if pick < .35 else "stone_brick_stairs[facing=north]" if pick < .5 else "mossy_cobblestone") if last else "cobblestone")
                    if m.get(X, F - 1, Z) == "air":
                        m.set(X, F - 1, Z, "coarse_dirt")


def _ends(m, lang, pool="yard"):
    """Ground in front of the door, where the path starts."""
    for x in range(-1, 2):
        for z in (5, 6):
            m.set(x, F - 1, z, "coarse_dirt" if (x + z) % 3 else "gravel")
            for h in range(3):
                m.set(x, F + h, z, "air")
    sk.joint(m, 0, F - 1, 6, "south", pool, keep="gravel", name="out", target="in")
    sk.legs(m, F - 1, 8, "dirt", where=(m.gz == 6) | (np.abs(m.gx) > 5))
    sk.anchor(m, 0, F, 0, keep="cobblestone")


def _cut(m, keep, low):
    """Everything above the surface keep(x, z) is gone; plants, beds and lamps that lose their support go as well."""
    for y in range(low, m.h):
        for z in range(m.z0, m.z0 + m.d):
            for x in range(m.x0, m.x0 + m.w):
                if m.get(x, y, z) != "air" and y > keep(x, z):
                    m.set(x, y, z, "air")
                    m.data.pop((x, y, z), None)
    for (y, z, x) in np.argwhere(np.isin(m.a, [i for i, p in enumerate(m.palette) if "_bed[" in p])).tolist():
        name, p = mb.parse(m.palette[m.a[y, z, x]])                           # no half beds
        dx, dz = DIRS[p["facing"]] if p["part"] == "foot" else DIRS[mb.OPP[p["facing"]]]
        if m.name(x + m.x0 + dx, y, z + m.z0 + dz) != name:
            m.a[y, z, x] = 0
            m.carved[y, z, x] = True
    d.tidy(m)


def standing(lang):
    m = body(3)
    lookout(m, lang, roof=.75, seed=1)
    _flag(m, 5, TOP + 6, -5, 6)
    for h in range(4, 6):
        m.set(5, TOP + h, -5, "spruce_fence", keep=True)
    m.marks["fire bowl"] = (3, TOP, 0)
    sk.loosen(m, .5, lambda x, y, z: F + 2 < y < TOP - 2 and max(abs(x), abs(z)) == 4)
    _ends(m, lang)
    return sk.Piece("standing", m, feet=F)


def split(lang):
    m = body(5)
    lookout(m, lang, roof=.5, seed=4)
    def keep(x, z):                                                           # a slanting break, open to the east
        edge = 2.6 + 1.6 * float(mb.value_noise(z / 2.1, x / 3.0, seed=6))
        return 99 if x < edge - 3.6 else F + 3 + (4.6 - x) * 3.4 + 2.6 * float(mb.value_noise(x / 1.8, z / 1.8, seed=9))
    _cut(m, keep, F + 3)
    sk.drop_loose(m, F)
    _rubble(m, 7, 0, 4, seed=2, high=3)
    _rubble(m, 3, -5, 3, seed=5, high=1.8)
    m.set(3, F, 2, "air")
    sk.spawner(m, -2, F, -2, "skeleton", near=3)
    m.set(-2, F + 1, -2, "cobweb")
    m.marks["sleeping room"] = (-1, F + H, 0)
    sk.loosen(m, .6, lambda x, y, z: y > F + 3)
    sk.drop_loose(m, F)
    _ends(m, lang)
    return sk.Piece("split", m, feet=F)


def toppled(lang):
    m = body(7, 2)
    keep = lambda x, z: F + 5.4 + (4 - x) * .8 + 2.8 * float(mb.value_noise(x / 1.7, z / 1.7, seed=3))  # noqa: E731
    _cut(m, keep, F + 4)
    sk.drop_loose(m, F)
    _rubble(m, 7, 2, 3, seed=8, high=2.2)
    m.box(-1, F, 5, 1, F + 2, 6, "air")
    m.marks["sleeping room"] = (0, F + H, 1)
    sk.loosen(m, .6, lambda x, y, z: y > F + 3)
    sk.drop_loose(m, F)
    _ends(m, lang, "fall_line")
    return sk.Piece("toppled", m, feet=F)


def grown(lang):
    m = body(9, 3)
    keep = lambda x, z: F + 9 + 3 * float(mb.value_noise(x / 2.4, z / 2.4, seed=13)) + (z < 0) * 2  # noqa: E731
    _cut(m, keep, F + 6)
    sk.drop_loose(m, F)
    m.box(0, F, -1, 2, F + 12, 1, "air")
    m.box(0, F - 1, -1, 2, F - 1, 1, "rooted_dirt")
    d.grand_tree(m, 1, F, -1, "oak", .74, seed=6)
    for y, z, x in np.argwhere(np.isin(m.a, [i for i, p in enumerate(m.palette) if "_leaves" in p])).tolist():
        if z + m.z0 > 6:                                                      # nothing may stick out over the joint of the path
            m.a[y, z, x] = 0
    for y in range(F, F + 14):                                                # the crown stays out of the rooms
        for z in range(-3, 4):
            for x in range(-3, 4):
                if y < F + 9 and m.name(x, y, z).endswith("_leaves"):
                    m.set(x, y, z, "air")
    d.drape(m, F + 5, 4, .4, length=(2, 6), where=(np.maximum(np.abs(m.gx), np.abs(m.gz)) == 5), seed=2)
    for x, z in ((2, 2), (-2, 2), (2, -2)):
        if m.get(x, F, z) == "air":
            m.set(x, F, z, "azalea" if x > 0 else "fern", keep=True)
            m.set(x, F - 1, z, "moss_block")
    for x in range(-6, 7):                                                    # roots that push out through the foot
        for z in (-6, 6):
            if abs(x) in (4,):
                m.set(x, F, z, "oak_log[axis=z]")
                m.set(x, F - 1, z, "rooted_dirt")
    sk.chest(m, -2, F, 3, "tower_room", "east")
    m.set(3, F, 0, "lectern[facing=west,has_book=true]", data=watch_book(lang))
    m.marks["sleeping room"] = (-2, F + H, -1)
    _ends(m, lang)
    return sk.Piece("grown", m, feet=F)


# ---------------------------------------------------------------- around the tower: paths follow the ground, scenes stand level
def track(lang, kind):
    m = Map(7, 5, 11, seed=11 + kind, module=True)
    for z in range(-5, 5):
        mid = round(1.2 * np.sin(z / 2.6)) if kind else 0
        mid = 0 if z in (-5, -4, 3, 4) else mid
        for x in range(-1, 2):
            if rand(x, z, seed=kind) < .86:
                m.set(mid + x, 0, z, ("gravel", "coarse_dirt", "coarse_dirt", "dirt_path")[int(rand(z, x, seed=3 + kind) * 4)])
    if kind:
        m.set(3, 0, 0, "coarse_dirt")
        m.set(3, 1, 0, "cobblestone_wall")
        m.set(-3, 0, 3, "coarse_dirt")
        m.set(-3, 1, 3, "cobblestone_slab")
    m.set(0, 0, -5, "gravel")
    m.set(0, 0, 4, "gravel")
    sk.joint(m, 0, 0, -5, "north", keep="gravel", name="in", target="none")
    sk.joint(m, 0, 0, 4, "south", "scenes", keep="gravel", name="out", target="in")
    return sk.Piece(f"track_{kind + 1}", m, feet=1, follow=True, age="path")


def fall_line(lang):
    """Stones that broke off on the way down the hill; the head of the tower lies at the end."""
    m = Map(9, 5, 13, seed=17, module=True)
    for z in range(-6, 6):
        for x in range(-4, 5):
            r = rand(x, z, seed=21)
            if abs(x) <= 1 and r < .7 or r < .22:
                m.set(x, 0, z, "gravel" if r < .1 else "coarse_dirt")
                if r < (.16 if abs(x) > 1 else .08) and z not in (-6, 5):
                    m.set(x, 1, z, "mossy_cobblestone" if r < .06 else "cobblestone_slab" if r < .12 else "stone_brick_stairs[facing=west]")
    for z in (-6, 5):
        m.set(0, 0, z, "gravel")
    m.set(0, 1, -5, "air")
    sk.joint(m, 0, 0, -6, "north", keep="gravel", name="in", target="none")
    sk.joint(m, 0, 0, 5, "south", "fallen_head", keep="gravel", name="out", target="in")
    return sk.Piece("fall_line", m, feet=1, follow=True, age="path")


G = 12                                       # first free layer of the level scenes


def _ground(m, rx, rz, seed=0, soil=None, high=6):
    """A level patch that ends softly: round, on a foot of earth, with the air above it cleared like a bowl."""
    r = np.hypot(m.gx / rx, m.gz / rz) + mb.value_noise(m.gx / 2.7, m.gz / 2.7, seed=seed) * .12
    _fill(m, r <= 1, G - 1, G - 1, soil or mix(("grass_block", 6), ("coarse_dirt", 2), ("podzol", 1), size=2.5))
    for h in range(high):
        _fill(m, r <= 1 + h * .05, G + h, G + h, "air")
    sk.legs(m, G - 1, G - 1, "dirt", taper=.32, seed=seed)
    return r


def _entry(m, z):
    """Path pieces set the height: the joint stands on the ground, in the first free layer."""
    m.set(0, G - 1, z, "coarse_dirt")
    m.set(0, G, z, "air")
    m.a[:, :z - m.z0], m.carved[:, :z - m.z0] = 0, False                      # nothing sticks out behind the joint
    sk.joint(m, 0, G, z, "north", keep="air", name="in", target="none")
    sk.legs(m, G - 1, 8, "dirt", where=(m.gz == z))


def fallen_head(lang):
    """The lookout in the grass, on its side: ribs of the roof, the fire wood scattered, the chest still shut."""
    m = Map(21, G + 12, 21, seed=19, module=True)
    _ground(m, 8, 9, 2)
    for z in range(-4, 6):                                                    # the shaft, lying: a broken tube
        for x in range(-4, 5):
            for h in range(-1, 7):
                r = max(abs(x), abs(h - 2.5))
                if 3 < r + .6 <= 4.2 and abs(x) + abs(h - 2.5) < 6.6:
                    if h > 2 + 3.2 * float(mb.value_noise(x / 2.2, z / 2.2, seed=31)) + (z + 4) * .25:
                        continue
                    m.set(x, G + h, z, STONE)
                elif r + .6 <= 3 and h >= 0:
                    m.set(x, G + h, z, "air")
    for x in range(-3, 4):
        for z in (-1, 4):                                                     # floor planks that now stand upright
            if rand(x, z, seed=4) < .7:
                for h in range(int(1 + rand(x, z, seed=6) * 3)):
                    m.set(x, G + h, z, "spruce_planks")
    m.box(-1, G, -4, 1, G + 2, 5, "air")
    for x, z, h in ((-6, 3, 1), (-6, 4, 2), (-5, 6, 1), (6, 2, 1), (6, 3, 3), (5, 6, 2), (3, 7, 1), (-2, 7, 2)):
        for k in range(h):
            m.set(x, G + k, z, "stripped_spruce_log[axis=y]" if k == 0 and h > 1 else f"dark_oak_stairs[facing={'east' if x < 0 else 'west'}]" if k == h - 1 else "spruce_fence")
    for x, z, b in ((3, 6, "spruce_log[axis=x]"), (-4, 6, "spruce_log[axis=z]"), (0, 7, "campfire[lit=false]"), (-1, 6, "hay_block[axis=x]"), (2, 7, "spruce_fence")):
        m.set(x, G, z, b)
    m.set(2, G, 5, "lectern[facing=west,has_book=true]", data=watch_book(lang))
    sk.chest(m, -2, G, 4, "tower_top", "east")
    m.set(2, G, 3, "red_bed[part=head,facing=north]")
    m.set(2, G, 4, "red_bed[part=foot,facing=north]")
    m.box(-2, G + 1, 4, 2, G + 3, 5, "air")
    m.marks["head"] = (0, G, 2)
    sk.loosen(m, .6, lambda x, y, z: y > G + 1)
    sk.drop_loose(m, G)
    _entry(m, -9)
    return sk.Piece("fallen_head", m, feet=G)


def scene(lang, kind):
    m = Map(17, G + 12, 17, seed=40 + len(kind), module=True)
    _ground(m, 5.6, 5.8, len(kind))
    if kind == "woodshed":                                                    # dry wood, stacked down here
        for x in (-3, 0, 3):
            for z in (0, 3):
                for h in range(3 if z else 2):
                    m.set(x, G + h, z, "stripped_spruce_log[axis=y]")
        for x in range(-4, 5):
            for z, h, b in ((-1, 2, "spruce_slab"), (0, 2, "spruce_slab[type=top]"), (1, 3, "spruce_slab"), (2, 3, "spruce_slab[type=top]"), (3, 3, "spruce_slab[type=top]"), (4, 4, "spruce_slab")):
                if (x, z) not in ((3, 1), (4, 1), (4, 2), (3, 2), (4, 0)):
                    m.set(x, G + h, z, b)
        for x in (-2, -1, 1, 2):
            for h in range(3 if x < 0 else 2 if x == 1 else 1):
                m.set(x, G + h, 3, "spruce_log[axis=z]")
                if h < 2 and x != 2:
                    m.set(x, G + h, 2, "spruce_log[axis=z]")
        m.set(3, G, -2, "spruce_log[axis=y]")
        m.set(4, G, -2, "spruce_log[axis=x]")
        m.set(-3, G, -1, "barrel[facing=up]", data={"@loot": "tower_small"})
        m.marks["shed"] = (0, G, 1)
    elif kind == "grave":                                                     # somebody came back and dug it
        m.box(-1, G - 1, 0, 1, G - 1, 2, "coarse_dirt")
        for z in (0, 1, 2):
            m.set(0, G - 1, z, "gravel")
        m.set(0, G, 3, "chiseled_stone_bricks")
        m.set(0, G + 1, 3, "stone_brick_slab")
        m.set(0, G, 2, "spruce_sign[rotation=8]", data=sign(lang, ("Thức", "He was tired."), ("Thức", "Ông ấy mệt.")))
        m.set(-1, G, 3, "poppy")
        m.set(1, G, 3, "candle[candles=2,lit=true]")
        m.set(1, G - 1, 3, "cobblestone")
        d.grand_tree(m, -3, G, 1, "birch", .55, seed=3)
        m.set(3, G, 1, "spruce_stairs[facing=east]")
        m.set(3, G, 2, "spruce_stairs[facing=east]")
        m.marks["grave"] = (1, G, 1)
    elif kind == "well":
        with m.level(G + 9):
            d.well(m, 0, 1, "north", "stone", y=G)
        m.box(-7, 0, -7, 7, m.h - 1, 7, "polished_andesite", only={"andesite"})
        m.set(3, G, 0, "water_cauldron[level=2]")
        m.set(-3, G, 2, "barrel[facing=up]", data={"@loot": "tower_small"})
        m.marks["well"] = (2, G, -2)
    else:                                                                     # a cart that was on its way down for bread
        d.cart(m, 0, 1, "north", "spruce", ["barrel[facing=up]", "hay_block", None, "barrel[facing=north]", None], y=G)
        m.set(3, G, 2, "spruce_trapdoor[half=bottom]")
        m.set(3, G, 3, "hay_block")
        m.set(-3, G, 2, "composter[level=3]")
        sk.chest(m, -3, G, 1, "tower_small", "east")
        m.marks["cart"] = (2, G, -1)
    for x, z, b in ((-4, -2, "short_grass"), (4, 3, "fern"), (2, -4, "short_grass"), (-2, 4, "short_grass"), (4, -1, "oxeye_daisy")):
        if m.get(x, G, z) == "air" and m.name(x, G - 1, z) in ("grass_block", "podzol"):
            m.set(x, G, z, b)
    _entry(m, -7)
    m.box(-1, G, -6, 1, G + 2, -3, "air")
    for z in range(-6, -2):
        m.set(0, G - 1, z, "coarse_dirt")
    return sk.Piece(kind, m, feet=G)


def tower(kit, lang):
    kit.loot("tower_small", ["bread 1-2 *5", "arrow 2-8 *4", "stick 1-4 *3", "string 1-2 *2", "flint *2", "iron_nugget 2-6 *3", "candle *1"], rolls="2-3")
    kit.loot("tower_room", ["bread 1-3 *4", "arrow 4-12 *4", "iron_ingot 1-3 *3", "leather 1-3 *3", "emerald 1-2 *2", {"item": "iron_sword", "weight": 2, "wear": [.2, .6]}, {"item": "shield", "weight": 1, "wear": [.3, .8]}, "compass *1"], rolls="3-5")
    kit.loot("tower_top", ["flint_and_steel *3", "emerald 2-4 *3", "spyglass *2", "golden_carrot 1-2 *2", "iron_ingot 2-4 *3", "goat_horn *1"], rolls="2-3", always=[
        {"map_to": "traders_camp", "name": {"en": "The way to the traders", "vi": "Đường tới trại buôn"}, "color": "gold"}])
    kit.loot("tower_dig", ["arrow 1-2 *3", "danger_pottery_sherd *2", "archer_pottery_sherd *2", "iron_nugget 1-3 *3", "sentry_armor_trim_smithing_template *1"], rolls=1)
    kit.place("watchtower", {"en": "The Unlit Tower", "vi": "Tháp Không Lửa"}, {
        "start": [standing(lang), split(lang), toppled(lang), grown(lang)], "yard": [track(lang, 0), track(lang, 1)], "fall_line": [fall_line(lang)], "fallen_head": [fallen_head(lang)],
        "scenes": [scene(lang, k) for k in ("woodshed", "grave", "well", "cart")]}, hint={"en": "The wood is dry. Nobody ever lit it", "vi": "Củi vẫn khô, chưa ai từng đốt"}, where=[*sk.WHERE["hills"], "taiga"], every=400, size=4, reach=60, age="stone", chests="tower_room",
        dig={"in": "gravel", "loot": "tower_dig", "count": 2}, icon="campfire")
