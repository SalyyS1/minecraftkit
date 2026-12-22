"""Winter: a lit fir on a star-shaped plaza, a winter market, a street of snowed-in cabins, an observatory on its rock, a
frozen lake with skaters' benches, a hot spring, a sledge run and a crystal cave."""

from island import *

ICE = mix(("packed_ice", 4), ("blue_ice", 2), ("ice", .8), size=3)
ROCK = d.strata(("stone", 4), ("deepslate", 2), ("andesite", 2), ("packed_ice", 1), ("stone", 3), ("tuff", 2), ("calcite", .8), seed=53)
ROADS = {
    "gate": ([(0, 19), (1, 28), (0, 40), (0, 48), (0, 56)], 6),
    "stair": ([(0, -20), (0, -24)], 7),
    "cabins": ([(-19, 4), (-27, 8), (-33, 14), (-38, 22), (-34, 32), (-24, 36), (-10, 39), (-3, 39)], 5),
    "lake": ([(19, 2), (24, 0), (32, -2), (41, -6)], 4),
    "spring": ([(24, -1), (28, -10), (30, -20)], 4),
    "cave": ([(-18, -8), (-26, -13), (-31, -18)], 4),
    "portals": ([(3, 40), (10, 44), (15, 47)], 5),
}


def build():
    m = Map(SIZE, HEIGHT, SIZE, seed=53)
    m.biome = "minecraft:snowy_plains"
    roads = list(ROADS.values())
    inside, edge, _ = island(
        m, [("snow_block", 2), ("andesite", 2)], ROCK, 62, 8, hills=[(0, -48, 26, 16), (-46, -26, 23, 24), (47, -32, 20, 17), (-52, 34, 14, 4)],
        pads=[(-41, 8, 7, 7, 52), (-46, 23, 7, 7, 53), (-32, 43, 8, 7, 52), (46, -8, 8, 7, 52), (18, 49, 11, 6, 52), (30, -26, 6, 6, 53), (-26, 22, 5, 5, 52), (52, 6, 4, 6, 52)], roads=roads)
    high = (m.surface() > GROUND + 11)                                         # bare rock shows on the summits
    z, x = np.nonzero(high & inside & (fbm(m.gx, m.gz, 7, 2, seed=4) > .05))
    m.paint(m.surface()[z, x] - 1, z + m.z0, x + m.x0, ROCK)
    d.dress_cliffs(m, GROUND - 5, moss=("snow_block", "packed_ice", "moss_block"), plants=False, lamps=8)
    icicles(m)
    m.fill_pits()

    # ---------------------------------------------------------------- plaza
    tile = mix(("polished_diorite", 3), ("calcite", 2), size=2)
    plaza(m, 20, [(20, mix(("deepslate_bricks", 4), ("deepslate_tiles", 1))), (19, tile), (15, "polished_deepslate"), (14, tile), (9, "blue_ice"), (8, "polished_deepslate")])
    star_floor(m)
    great_fir(m)
    for x, z, look in around(8, 17.2, math.pi / 8):
        d.bench(m, x, z, look, "spruce", y=GROUND + 1, back=True)
    for x, z, look in around(12, 18.8, math.pi / 12):
        if abs(x) > 5:
            d.lamp_post(m, x, z, look, "arm", "spruce_fence", "lantern", "deepslate_brick_wall", height=5, y=GROUND + 1)

    # ---------------------------------------------------------------- roads
    walk = mix(("deepslate_bricks", 2), ("polished_andesite", 2), ("andesite", 1), size=2)
    slush = mix(("snow_block", 4), ("andesite", 1), ("gravel", 1), ("packed_ice", .6), size=2)
    for i, (pts, width) in enumerate(roads):
        d.road(m, pts, width, walk, slush, curb=mix(("cobbled_deepslate_slab", 1), ("snow[layers=4]", 2)), stairs="cobbled_deepslate", seed=i)

    # ---------------------------------------------------------------- districts
    observatory(m, 0, -44)
    lake(m, 35, 20)
    cabins(m)
    market(m)
    hot_spring(m, 46, -9)
    sledge_run(m)
    crystals(m)
    grotto(m)
    ice_gate(m, 0, 47)
    portals(m)
    d.leaderboard(m, -9, 31, "east", "Snowball kings", ("1. -", "2. -", "3. -", "4. -", "5. -"), "stripped_spruce_log", "blue_concrete", "spruce", y=m.ground(-9, 31))
    d.notice_board(m, 8, 32, "west", "Night news", (("Stars tonight:", "all of them."), ("Observatory:", "north stair", "Lake: east"), ("Someone left", "a light on in", "the ice cave.")), "spruce", "deepslate_tile", y=m.ground(8, 32))
    for x, look, name in ((-14, "east", "Vote"), (14, "west", "Daily")):
        d.crate_stand(m, x, 24, look, "barrel[facing=@]" if x > 0 else "ender_chest[facing=@]", stone="polished_deepslate", glow="pearlescent_froglight", label=name)

    # ---------------------------------------------------------------- nature
    dist = road_distance(m, roads)
    wild = inside & (dist > 4.5) & (np.hypot(m.gx, m.gz) > 22) & (edge > 4) & (np.hypot((m.gx - 35) / 20, (m.gz - 20) / 17) > 1)
    wild &= ~((np.abs(m.gx) < 9) & (m.gz > 18) & (m.gz < 44))                  # keep the view from the arrival point open
    firs = [(-13, 32, .9), (13, 36, .8), (-54, 14, 1.15), (-22, 28, .7), (-52, -2, 1.2), (-20, -24, 1.1), (18, -26, 1.2), (56, 24, .9), (30, 44, 1.0), (-56, 24, .8), (38, -20, .9), (-16, 52, 1.1), (12, 57, .8), (56, -18, 1.0), (-34, -4, .9), (44, 42, 1.1), (-48, 44, 1.0), (22, -14, .7), (-24, 50, .7), (-30, -34, .9), (22, -42, 1.0), (-58, 8, .8), (-18, 22, .6), (27, 40, .7), (50, 34, .7), (-22, -40, .8)]
    d.grove(m, [(x, z) for x, z, _ in firs], lambda m, x, y, z, i: d.fir(m, x, y, z, firs[i][2], snow=.55, seed=i), 1)
    d.dress_slopes(m, inside & (np.hypot(m.gx - 37, m.gz - 7) > 7) & (dist > 3) & (np.hypot(m.gx, m.gz) > 22) & (edge > 1), steep=mix(("stone", 3), ("andesite", 2), ("packed_ice", 1), ("deepslate", 1), size=3), foot=mix(("snow_block", 5), ("gravel", 1), ("andesite", 1), size=3))
    for i, (x, z) in enumerate(d.free_spots(m, wild, 50, 7, 1, seed=4)):
        k, look = i % 9, ("south", "west", "north", "east")[i % 4]
        if k == 5:
            d.fallen_log(m, x, z, look, "spruce_log", 4, "snow[layers=2]")
        elif k == 6:
            snow_fort(m, x, z, look)
        elif k == 7:
            sled(m, x, z, look)
        elif k == 8:
            d.woodpile(m, x, z, look, length=3, height=2)
        elif k == 0:
            d.boulders(m, x, z, 1.4 + rand(x, z) * 1.3, 4, mix(("stone", 2), ("andesite", 1), ("snow_block", 2), ("packed_ice", 1), size=2), seed=i)
        elif k == 1:
            snowman(m, x, z, i)
        elif k == 2:
            berry_bush(m, x, z)
        elif k == 3:
            d.spire(m, x, m.ground(x, z), z, 4 + rand(x, z) * 4, 1.2, ICE, (rand(x) * 2 - 1, rand(z) * 2 - 1))
        else:
            d.fir(m, x, m.ground(x, z), z, .45, snow=.6, seed=i)
    for i, (pts, width) in enumerate(roads):
        for x, z, look in d.beside(pts, 9, width / 2 + 1.3, 5):
            y = m.ground(x, z)
            if y > 0 and m.get(x, y + 1, z) == "air" and np.hypot(x, z) > 21 and m.name(x, y - 1, z) in ("snow_block", "dirt", "gravel", "andesite", "packed_ice", "stone"):
                d.lamp_post(m, x, z, look, "arm" if i % 2 else "hook", "spruce_fence", "lantern", "cobbled_deepslate_wall")
    for i, (x, z) in enumerate(d.free_spots(m, wild & (dist > 7), 44, 7, 0, seed=9)):
        d.lamp_post(m, x, z, "south", "top", "spruce_fence", "soul_lantern" if i % 3 == 0 else "lantern", "cobbled_deepslate_wall", height=2)
    snow_cover(m)
    life(m)
    return finish(m)


def icicles(m):
    """Ice hangs from the rim instead of vines."""
    top = m.surface()
    for z, x in zip(*np.nonzero(top > 0)):
        X, Z = x + m.x0, z + m.z0
        if rand(X, Z, seed=61) < .07:
            column = np.nonzero(m.a[:, z, x])[0]
            low = int(column.min())
            size = 2 + int(rand(X, Z, seed=62) ** 2 * 7)
            if low > size + 2:
                m.tube([(X, low, Z), (X, low - size, Z)], (.9 if size > 5 else .5, .4), mix(("packed_ice", 2), ("blue_ice", 1), ("ice", 1)))


def star_floor(m):
    for k in range(8):
        a = k * math.pi / 4
        reach = 13.4 if k % 2 == 0 else 10.5
        for t in np.arange(8.4, reach, .4):
            w = (reach - t) * .32
            for s in np.arange(-w, w + .1, .5):
                m.set(math.cos(a) * t - math.sin(a) * s, GROUND, math.sin(a) * t + math.cos(a) * s, "lapis_block" if k % 2 else "gold_block")


def great_fir(m):
    """The landmark: a decorated fir, 34 blocks tall, on a round planter."""
    y = GROUND + 1
    m.disc(0, y, 0, 7, "deepslate_bricks")
    m.disc(0, y, 0, 6, "dirt")
    m.disc(0, y, 0, 7, "deepslate_brick_slab", ring=1)
    m.disc(0, y + 1, 0, 5.6, "snow_block")
    m.tube([(0, y, 0), (0, y + 30, 0)], (1.6, .5), "spruce_log")
    level, step = y + 5, 0
    while level < y + 33:
        f = (level - y - 5) / 28
        for k, shrink in enumerate((1, .8, .58, .36)):
            r = (10.4 * (1 - f) ** .9 + .9) * shrink
            m.disc(0, level + k, 0, r + .4 * math.sin(step * 2.1), mix(("spruce_leaves", 6), ("snow_block", 1 if k else 2.6), size=1.8), keep=True)
        count = max(3, round(2 * math.pi * (10.4 * (1 - f) ** .9) / 5))
        for q in range(count):                                                # lights on the tips of every tier
            a = q * 2 * math.pi / count + step * .7
            r = 10.4 * (1 - f) ** .9 + .9
            px, pz = math.cos(a) * r, math.sin(a) * r
            if "leaves" in m.get(px, level, pz) or m.get(px, level, pz) == "snow_block":
                m.set(px, level, pz, ("glowstone", "sea_lantern", "shroomlight")[(q + step) % 3])
        level, step = level + 4 - (f > .55), step + 1
    m.set(0, y + 34, 0, "spruce_leaves")
    m.set(0, y + 35, 0, "gold_block")
    for dx, dz in DIRS.values():
        m.set(dx, y + 35, dz, "spruce_leaves", keep=True)
    for dx, dy in ((0, 1), (0, 2), (1, 1), (-1, 1), (2, 1), (-2, 1), (1, 0), (-1, 0), (0, 3)):
        m.set(dx, y + 36 + dy - 1, 0, "glowstone" if (dx, dy) == (0, 1) else "gold_block")
    for i, (x, z) in enumerate(((3, 5), (-4, 4), (5, -2), (-5, -3), (1, -5))):
        m.set(x, y + 2, z, ("red_wool", "light_blue_wool", "lime_wool", "yellow_wool", "white_wool")[i])
        m.set(x, y + 3, z, ("white_carpet", "red_carpet", "yellow_carpet", "red_carpet", "blue_carpet")[i])


def observatory(m, x, z):
    """Domed observatory of Isolde, with a telescope and a terrace, at the top of a stair."""
    y = GROUND + 17
    for h in range(17):                                                       # rugged rock that carries the terrace
        reach = 14.4 + (16 - h) * .26 + value_noise(m.gx / 3.6, np.full(m.gx.shape, h / 2.6), m.gz / 3.6, seed=54) * 1.9
        hz, hx = np.nonzero((np.hypot(m.gx - x, m.gz - z) <= np.maximum(reach, 15.4 if h > 15 else 0)) & (m.surface() > 0))
        m.paint(np.full(len(hx), y - 17 + h), hz + m.z0, hx + m.x0, ROCK, keep=True)
    m.disc(x, y, z, 15, "air", height=30)
    m.disc(x, y - 1, z, 15, "deepslate_bricks")
    m.disc(x, y - 1, z, 13.6, mix(("polished_diorite", 3), ("calcite", 1)))
    m.disc(x, y, z, 15, "deepslate_brick_wall", ring=1)
    wall = mix(("deepslate_bricks", 4), ("deepslate_tiles", 1.5), ("cracked_deepslate_bricks", .7), size=2)
    for k in range(9):
        m.disc(x, y + k, z, 9.4, wall, ring=1.4)
    for q in range(12):
        a = q * math.pi / 6
        px, pz = x + math.cos(a) * 10, z + math.sin(a) * 10
        m.box(px, y, pz, px, y + 8, pz, "polished_diorite")
        m.set(px, y + 9, pz, "polished_diorite_slab")
        a += math.pi / 12
        px, pz = x + math.cos(a) * 9, z + math.sin(a) * 9
        for k in (3, 4, 5):
            m.set(px, y + k, pz, "light_blue_stained_glass")
    m.disc(x, y + 9, z, 10.4, "polished_deepslate", ring=2)
    ys, zs, xs = np.mgrid[0:11, -10:11, -10:11]                               # copper dome with an open slit
    r = np.sqrt(xs ** 2 + (ys * 1.02) ** 2 + zs ** 2)
    shell = (r <= 9.6) & (r > 8.4)
    slit = (np.abs(xs) <= 1) & (zs > -2)
    hit = shell & ~slit
    m.paint(ys[hit] + y + 10, zs[hit] + z, xs[hit] + x, mix(("waxed_weathered_cut_copper", 3), ("waxed_oxidized_cut_copper", 3), size=3))
    ribs = hit & ((np.abs(np.abs(xs) - 2) < .5) & (zs > -2))
    m.paint(ys[ribs] + y + 10, zs[ribs] + z, xs[ribs] + x, "gold_block")
    m.disc(x, y - 1, z, 7.8, "dark_oak_planks")
    m.disc(x, y - 1, z, 5, "blue_wool")
    m.disc(x, y - 1, z, 2, "gold_block")
    m.disc(x, y, z, 1.6, "polished_deepslate", height=2)
    m.box(x, y + 2, z, x, y + 6, z, "polished_blackstone")
    m.tube([(x, y + 6, z - 2), (x, y + 15, z + 7)], 1.1, "waxed_copper_block")
    m.blob(x, y + 15.6, z + 8, 1.5, block="tinted_glass")
    m.set(x, y + 5.4, z - 3, "sea_lantern")
    for dx in (-1, 0, 1):                                                     # doorway to the south
        for k in range(4 if dx == 0 else 3):
            for dz in (7, 8, 9, 10, 11):
                m.set(x + dx, y + k, z + dz, "air")
    study(m, x, y, z)
    for dx in (-3, 3):
        m.set(x + dx, y, z + 12, "soul_lantern")
    for q in range(24):                                                       # inlaid ring, benches and tubs on the terrace
        a = q * math.pi / 12
        m.set(x + math.cos(a) * 12, y - 1, z + math.sin(a) * 12, "lapis_block" if q % 2 else "polished_deepslate")
        if q % 6 == 3:
            px, pz = round(x + math.cos(a) * 13), round(z + math.sin(a) * 13)
            m.set(px, y, pz, "spruce_leaves")
            m.set(px, y + 1, pz, "lantern")
    for q in (1, 2, 4, 5):
        a = q * math.pi / 3
        px, pz = round(x + math.cos(a) * 12.6), round(z + math.sin(a) * 12.6)
        d.bench(m, px, pz, "south" if pz > z else "north", "dark_oak", y=y)
    # grand stair from the plaza path
    m.box(x - 2, y, z + 13, x + 2, y + 1, z + 15, "air")
    for k in range(0, 24):
        h, pz = y - 1 - k, z + 15 + k
        if h < GROUND:
            break
        for dx in range(-3, 4):
            m.box(x + dx, GROUND - 2, pz, x + dx, h - 1, pz, mix(("deepslate_bricks", 3), ("deepslate_tiles", 1)))
            m.set(x + dx, h, pz, "deepslate_bricks" if abs(dx) == 3 else "polished_andesite_stairs[facing=north]")
            for q in range(1, 6):
                m.set(x + dx, h + q, pz, "air")
        for dx in (-3, 3):
            m.set(x + dx, h + 1, pz, "deepslate_brick_wall")
            if k % 5 == 2:
                m.set(x + dx, h + 2, pz, "soul_lantern")
    m.marks["observatory"] = (x, y, z + 12)


def study(m, x, y, z):
    """Interior of the dome: shelves in the curve of the wall, star maps, desks, a sleeping corner and a gallery of lamps."""
    for q in range(28):
        a = q * 2 * math.pi / 28
        px, pz = round(x + math.cos(a) * 7), round(z + math.sin(a) * 7)
        if abs(px - x) < 3 and pz > z or m.get(px, y, pz) != "air":
            continue
        look = ("west" if px > x else "east") if abs(px - x) > abs(pz - z) else ("north" if pz > z else "south")
        kind = q % 7
        if kind in (0, 1, 4):
            for h in range(4 if kind else 3):
                m.set(px, y + h, pz, "bookshelf" if (h + q) % 3 else f"chiseled_bookshelf[facing={look},slot_0_occupied=true,slot_2_occupied=true,slot_3_occupied=true,slot_5_occupied=true]")
            m.set(px, y + 4 if kind else y + 3, pz, ("lantern", "decorated_pot")[q % 2])
        elif kind == 2:
            m.set(px, y, pz, "cartography_table")
            m.set(px, y + 1, pz, "candle[candles=3,lit=true]")
        elif kind == 3:
            m.set(px, y, pz, f"lectern[facing={look}]")
        elif kind == 5:
            m.set(px, y, pz, f"chest[facing={look}]")
            m.set(px, y + 2, pz, f"dark_oak_shelf[facing={look}]", data=shelf_data("spyglass", "clock", "compass")) if m.name(px - d.DIRS[look][0], y + 2, pz - d.DIRS[look][1]) != "air" else None
        else:
            m.set(px, y, pz, "barrel[facing=up]")
            m.set(px, y + 1, pz, "potted_blue_orchid")
    m.set(x - 4, y, z + 3, "enchanting_table")
    for dx, dz in ((4, 3), (4, 2)):
        m.set(x + dx, y, z + dz, "dark_oak_slab[type=top]")
    m.set(x + 4, y + 1, z + 3, "blue_candle[candles=4,lit=true]")
    m.set(x + 3, y, z + 2, "dark_oak_stairs[facing=west]")
    m.set(x - 5, y, z - 3, "blue_bed[part=foot,facing=north]")
    m.set(x - 5, y, z - 4, "blue_bed[part=head,facing=north]")
    for dx, dz in ((-4, 0), (4, 0), (0, -5)):
        m.set(x + dx, y - 1, z + dz, "sea_lantern")
        m.set(x + dx, y, z + dz, "blue_carpet")


def lake(m, x, z):
    """Frozen lake with a skating ring, pressure ridges and a fishing hole."""
    mask, level = d.pond(m, x, z, 18, 15, depth=4, plants=False, bed="gravel", rim=mix(("snow_block", 2), ("packed_ice", 1)), level=GROUND, seed=9)
    hz, hx = np.nonzero(mask & (m.a[level] > 0))
    cells = np.array([m.palette[m.a[level, a, b]] == "water[level=0]" for a, b in zip(hz, hx)], bool)
    hz, hx = hz[cells], hx[cells]
    crack = np.abs(value_noise(hx / 6, hz / 6, seed=12)) < .055
    m.paint(np.full(len(hx), level), hz + m.z0, hx + m.x0, mix(("packed_ice", 6), ("blue_ice", 1), size=5))
    m.paint(np.full(crack.sum(), level), hz[crack] + m.z0, hx[crack] + m.x0, "blue_ice")
    m.set(x + 8, level, z - 4, "water")
    m.set(x + 8, level - 1, z - 4, "packed_ice")                              # nobody gets trapped under the ice
    for q, (dx, dz) in DIRS.items():
        m.set(x + 8 + dx, level, z - 4 + dz, "packed_ice")
    m.set(x + 10, level + 1, z - 4, "spruce_stairs[facing=east]")
    m.set(x + 9, level + 1, z - 6, "barrel[facing=up]")
    m.set(x + 9, level + 2, z - 6, "lantern")
    for ax, az, w, h in ((-9, 4, 5, 9), (0, 9, 6, 12), (9, 5, 4, 7)):    # ice arches
        pts = [(x + ax - w, level - 1, z + az), (x + ax - w * .7, level + h * .75, z + az + 1), (x + ax, level + h, z + az), (x + ax + w * .75, level + h * .65, z + az - 1), (x + ax + w, level - 1, z + az)]
        m.tube(pts, (1.9, 1.2), ICE)
        for t in range(3):
            q = curve(pts)[len(curve(pts)) // 2 + t * 3 - 3]
            for k in range(1, 3 + t % 2):
                m.set(q[0], q[1] - 1.2 - k, q[2], "ice")
    for bx, bz, look in ((x - 16, z - 9, "south"), (x - 8, z + 16, "north"), (x + 12, z - 14, "south")):
        d.bench(m, bx, bz, look, "spruce", back=True)
    for q in range(8):                                                        # lamps frozen into the rink
        a = q * math.pi / 4 + .3
        m.set(x + math.cos(a) * 12, level, z + math.sin(a) * 9, "sea_lantern")
    igloo(m, x + 2, z - 13)
    d.tent(m, x + 12, z - 6, "west", "red", "white", y=level + 1)
    m.marks["lake"] = (x - 14, level + 1, z - 2)


def igloo(m, x, z):
    """Snow house with a bed, a lamp and a rug; its tunnel looks to the lake."""
    y = m.ground(x, z)
    m.disc(x, y - 1, z, 4, "snow_block")
    ys, zs, xs = np.mgrid[0:6, -5:6, -5:6]
    r = np.sqrt(xs ** 2 + (ys * 1.05) ** 2 + zs ** 2)
    shell, room = (r <= 4.5) & (r > 3.4), r <= 3.4
    m.paint(ys[room] + y, zs[room] + z, xs[room] + x, "air")
    m.paint(ys[shell] + y, zs[shell] + z, xs[shell] + x, mix(("snow_block", 5), ("packed_ice", 1), size=1.5))
    for k in range(3, 7):
        for u in (-1, 0, 1):
            for h in range(0, 3):
                m.set(x + u, y + h, z + k, "air" if u == 0 and h < 2 else "snow_block")
    s = d.Side(m, x, y, z, "south")
    for u, h, o, b in ((-2, 0, -1, "red_bed[part=head,facing=!]"), (-2, 0, 0, "red_bed[part=foot,facing=!]"), (2, 0, -1, "chest[facing=<]"), (0, 0, -3, "furnace[facing=@,lit=true]"), (0, 0, -1, "red_carpet"), (0, 0, 0, "white_carpet"), (1, 0, -2, "barrel[facing=up]"), (1, 1, -2, "potted_spruce_sapling"), (0, 3, 0, "lantern[hanging=true]")):
        s(u, h, o, b)
    m.marks["igloo"] = (x, y, z)


def crystals(m):
    """Ice spires that grow out of the western slope."""
    for i, (x, z, h, r, tx, tz) in enumerate(((-46, -20, 24, 3.4, -3, 2), (-40, -14, 15, 2.4, 3, 4), (-51, -13, 13, 2.2, -4, 3), (-38, -25, 17, 2.4, 5, -1), (44, -26, 20, 3, 3, 2), (39, -31, 13, 2.1, -3, -2), (49, -20, 12, 2, 3, 4))):
        y = m.ground(x, z)
        m.tube([(x, y - 4, z), (x + tx * .4, y + h * .5, z + tz * .4), (x + tx, y + h, z + tz)], (r, .4), mix(("packed_ice", 3), ("blue_ice", 2), ("light_blue_stained_glass", 1), size=3))
        m.set(x, y + 1, z, "sea_lantern")
        for q in range(4):
            a = q * 1.7 + i
            gx, gz = x + math.cos(a) * (r + 1), z + math.sin(a) * (r + 1)
            g = m.ground(gx, gz)
            if g > 0:
                m.set(gx, g, gz, "amethyst_cluster[facing=up]")


def ice_gate(m, x, z):
    for s in (-1, 1):
        g = m.ground(x + s * 6, z)
        m.box(x + s * 6 - 1, g - 2, z - 1, x + s * 6 + 1, g, z + 1, "deepslate_bricks")
        m.tube([(x + s * 6, g, z), (x + s * 6.6, g + 6, z), (x + s * 3.4, g + 11, z), (x + s * .3, g + 12.6, z)], (1.5, .9), ICE)
        m.tube([(x + s * 6.6, g + 5, z), (x + s * 9, g + 10, z)], (.9, .4), "blue_ice")
        m.set(x + s * 5, g + 1, z + 1, "soul_lantern")
    g = m.ground(x, z)
    m.set(x, g + 11, z, "blue_ice")
    for k in range(2):
        m.set(x, g + 10 - k, z, "iron_chain")
    m.set(x, g + 8, z, "sea_lantern")


def snow_cover(m):
    """Thin snow on open ground, with drifts against walls and trees."""
    top = m.surface()
    drift = fbm(m.gx, m.gz, 8, 3, seed=71)
    for z, x in zip(*np.nonzero((top > 0) & (np.hypot(m.gx, m.gz) > 20.5))):
        y = top[z, x]
        if y >= m.h or m.a[y, z, x]:
            continue
        ground = m.palette[m.a[y - 1, z, x]].partition("[")[0]
        if ground in ("packed_ice", "blue_ice") and y == GROUND + 1 and drift[z, x] > .16:      # wind-blown snow on the lake
            m.a[y, z, x] = m.id(f"snow[layers={1 + int(drift[z, x] > .38)}]")
        elif ground in ("snow_block", "stone", "andesite", "tuff", "gravel"):
            m.a[y, z, x] = m.id(f"snow[layers={int(np.clip(1.5 + drift[z, x] * 4 + rand(x, z, seed=72), 1, 5))}]")


def cabins(m):
    """Three homes with different trades around the western lane."""
    n = lambda **kw: d.style_of("nordic", **kw)  # noqa: E731
    d.place(m, d.house(4, 3, 2, n(upper=mix(("spruce_planks", 4), ("stripped_spruce_wood", 1))), profile="steep", dormers=2, balcony=True, windows=("box", "shutter"), rooms=("tavern", ("bunks", "study")), sign=("Bear's Rest", "Lodge"), seed=11), -43, 9, "east", y=53, name="lodge")
    d.place(m, d.house(3, 2, 1, n(color="lime"), profile="bell", wing=3, windows=("shutter", "wide"), rooms=("workshop",), sign=("Toys", "and sledges"), seed=12), -47, 24, "east", y=54, name="toy maker")
    d.place(m, d.house(3, 2, 2, n(wall=mix(("cobblestone", 2), ("cobbled_deepslate", 1), ("andesite", 1), size=2), upper="spruce_log[axis=>]", color="orange", hearth="brick"), roof="cross", profile="steep", windows=("box", "arch"), rooms=("kitchen", "bedroom"), sign="Bakery", seed=13), -31, 44, "north", y=53, name="bakery")
    d.woodpile(m, -34, 2, "east", length=5)
    d.woodpile(m, -39, 31, "south", length=4)
    d.campfire_ring(m, -27, 23)
    d.cart(m, -30, 28, "west", "spruce", ["spruce_log[axis=x]", "spruce_log[axis=x]", "spruce_log[axis=x]", "spruce_leaves", "barrel[facing=up]"])
    sled(m, -36, 18, "south")


def market(m):
    """Winter market on the northern half of the plaza; the southern half stays open for events."""
    for x, z, look, color, goods in ((-13, -9, "south", "red", "gifts"), (13, -9, "south", "lime", "bread"), (-6, -15, "south", "light_blue", "lamps"), (7, -15, "south", "red", "cloth")):
        d.market_stall(m, x, z, look, color, "white", goods, "spruce", "gable", y=GROUND + 1)


def hot_spring(m, x, z):
    """Steaming pool with a bath house."""
    d.pond(m, x + 4, z + 8, 7, 5, depth=2, bed=mix(("magma_block", 1), ("stone", 2), ("gravel", 1)), rim=mix(("stone", 2), ("andesite", 1), ("mossy_cobblestone", 1)), level=52, plants=False, seed=7)
    d.place(m, d.house(3, 2, 1, d.style_of("nordic", color="light_blue", roof="spruce", trim="dark_oak"), roof="pagoda", over=2, windows=("lattice", "shutter"), rooms=("tea",), sign="Bath house", chimney=True, seed=21), x, z - 2, "south", y=53, name="bath house")
    for dx, dz in ((-1, 5), (8, 4)):
        d.lamp_post(m, x + dx, z + dz, "south", "shrine")
    d.bench(m, x + 4, z + 14, "north", "spruce")
    m.marks["afk/hot spring"] = (x, 53, z + 4)
    m.set(x + 1, 52, z + 8, "campfire[waterlogged=true,lit=false]") if m.name(x + 1, 52, z + 8) == "water" else None


def sledge_run(m):
    """Ice run from the eastern summit down to the lake, with a starting hut and a lift cable."""
    line = [(46, -33), (38, -31), (31, -27), (27, -20), (27, -13)]
    for x, _, z in curve([(a, 0, b) for a, b in line], .5):
        for dx in range(-2, 3):
            for dz in range(-2, 3):
                g = m.ground(x + dx, z + dz)
                r = math.hypot(dx, dz)
                if g > 0 and r < 2.4 and m.name(x + dx, g - 1, z + dz) in ("snow_block", "stone", "andesite", "dirt", "packed_ice", "deepslate", "tuff", "calcite", "blue_ice"):
                    m.set(x + dx, g - 1, z + dz, "packed_ice" if r < 1.6 else "snow_block")
    y = m.ground(48, -34)
    for px in (45, 51):
        for pz in (-37, -32):
            for h in range(max(1, m.ground(px, pz)), y + 4):
                m.set(px, h, pz, "stripped_spruce_log")
    m.box(45, y - 1, -37, 51, y - 1, -32, "spruce_planks")
    m.box(46, y, -36, 50, y + 3, -33, "air")
    d.Roof(m, y + 4).gable(44, -38, 52, -31, "x", "straight").build("spruce", "dark_oak", snow=True)
    m.box(46, y, -37, 50, y + 1, -37, "spruce_planks")
    m.set(46, y, -36, "chest[facing=south]")
    m.set(50, y, -36, "barrel[facing=up]")
    m.set(50, y + 1, -36, "lantern")
    m.marks["sledge hut"] = (48, y, -34)
    sled(m, 44, -33, "west")


def sled(m, x, z, look):
    s = d.spot(m, x, z, look)
    if s:
        for o in (-1, 0, 1):
            s(0, 0, o, "spruce_slab[type=bottom]")
            for u in (-1, 1):
                s(u, 0, o, f"dark_oak_trapdoor[open=true,facing={'>' if u < 0 else '<'}]")
        s(0, 0, 2, "spruce_stairs[facing=!]")
        s(0, 1, -1, "red_carpet")


def grotto(m):
    """Crystal cave in the western mountain, lit by froglights under the ice."""
    line = [(-30, m.ground(-30, -17), -17), (-35, 53, -21), (-41, 53, -25), (-46, 53, -27)]
    m.blob(-46, 54, -28, 7.6, 6, 7, ROCK, keep=True)
    d.hollow(m, line, 2.8, floor=mix(("packed_ice", 2), ("snow_block", 1), ("stone", 1)), light="soul_lantern")
    m.blob(-46, 54, -28, 6, 4.4, 5.4, "air")
    m.disc(-46, 52, -28, 6, mix(("packed_ice", 2), ("blue_ice", 1), ("snow_block", 1)))
    for x, z, h in ((-50, -30, 3), (-44, -32, 3), (-50, -25, 3), (-41, -30, 2)):
        d.spire(m, x, 53, z, h, 1.1, mix(("amethyst_block", 2), ("blue_ice", 1), ("packed_ice", 1)), (.6, -.4))
        m.set(x, 52, z, "pearlescent_froglight")
    for x, z in ((-48, -27), (-44, -29), (-46, -25)):
        m.set(x, 52, z, "pearlescent_froglight")
        m.set(x + 1, 53, z + 1, "amethyst_cluster[facing=up]", keep=True)
    s = d.Side(m, -47, 53, -31, "south")
    s(0, 0, 0, "lectern[facing=@,has_book=true]", data=book_data("The Light in the Ice", "Isolde", "I built the great telescope to find the star that fell on this island. I looked up for eleven years.", "It was down here the whole time.", "Take what is in the chest. Leave the lamp on for the next one."))
    s(1, 0, 0, "chest[facing=@]")
    s(-1, 0, 0, "polished_deepslate")
    s(-1, 1, 0, "lantern")
    m.marks["secret/crystal cave"] = (-45, 53, -28)


def portals(m):
    """Three ice gates by the southern path."""
    y = GROUND + 1
    for x in range(7, 32):
        for z in range(42, 56):
            r = np.hypot((x - 18) / 11, (z - 49) / 6.4)
            if r < 1 and m.ground(x, z) > 0:
                m.box(x, y, z, x, y + 3, z, "air")
                m.set(x, GROUND, z, "polished_deepslate" if r > .85 else mix(("polished_diorite", 3), ("calcite", 1), ("packed_ice", 1), size=2))
    for x, z, look, glow, text in ((14, 54, "north", "light_blue", "Survival"), (24, 53, "north", "purple", "Skyblock"), (30, 46, "west", "blue", "Bosses")):
        d.portal_gate(m, x, z, look, "moon", mix(("packed_ice", 3), ("blue_ice", 2), size=2), "polished_diorite", glow, text, light="soul_lantern", y=y)
    d.signpost(m, 9, 47, "west", ("Portals", "<Plaza", ">Cabins"), "spruce")


def snowman(m, x, z, i):
    y = m.ground(x, z)
    m.set(x, y, z, "snow_block")
    m.set(x, y + 1, z, "white_wool")                                          # two snow blocks and a pumpkin would come alive when pasted
    look = ("south", "west", "east", "north")[i % 4]
    m.set(x, y + 2, z, f"carved_pumpkin[facing={look}]")
    m.set(x + 1, y, z, "snow[layers=3]", keep=True)


def snow_fort(m, x, z, look):
    """Half ring of packed snow with a pile of balls and a flag."""
    s = d.spot(m, x, z, look)
    if not s:
        return
    for u, o, h in ((-2, 0, 1), (-2, 1, 2), (-1, 2, 2), (0, 2, 1), (1, 2, 2), (2, 1, 2), (2, 0, 1)):
        for q in range(h):
            s(u, q, o, "snow_block")
    s(0, 0, 0, "snow[layers=4]")
    s(-1, 0, 0, "barrel[facing=up]")
    s(2, 2, 1, "red_banner[rotation=@]")


def berry_bush(m, x, z):
    for k in range(5):
        px, pz = x + (k * 2) % 3 - 1, z + k % 3 - 1
        y = m.ground(px, pz)
        if y > 0 and m.get(px, y, pz) == "air":
            m.set(px, y - 1, pz, "grass_block[snowy=true]")
            m.set(px, y, pz, "sweet_berry_bush[age=3]" if k % 2 else "fern")


def life(m):
    for x, z, what, yaw in ((4.5, -41.5, "filled_map", 80), (4.3, -42.0, "spyglass", 20)):
        d.item(m, x, 70, z, what, yaw, .5)
    for x, z, kind, yaw, tags in ((-24, 26, "wolf", 130, {"Sitting": d.Byte(1), "variant": "minecraft:snowy"}), (17, 32, "fox", 60, {"Type": "snow", "Sleeping": d.Byte(1)}), (-20, 34, "rabbit", 40, {"RabbitType": 1}), (56, 12, "goat", 100, {}), (40, 6, "polar_bear", 220, {}), (43, 9, "polar_bear", 200, {"Age": -24000})):
        d.creature(m, x + .5, m.ground(x, z, GROUND + 5 if abs(z) < 50 and z > -25 else None), z + .5, kind, yaw, **tags)
    d.npc_spot(m, 3, -31, "south", "Isolde", "blue", y=69, role="Winter astronomer", robe=0x26365E, hold="spyglass", skin="slim/zuri")
