"""Summer: a harbour town around a shell fountain. A lagoon with a reef and a moored ship, huts on stilts, a terraced
quarter under the lighthouse, a market square, a beach, and a smugglers' cave."""

from island import *

SAND = mix(("sand", 9), ("sandstone", .5), size=4)
SEA = GROUND - 2
ROCK = d.strata(("sandstone", 3), ("stone", 5), ("smooth_sandstone", 1), ("andesite", 3), ("stone", 3), ("granite", 1.4), ("tuff", 2), seed=23)
ROADS = {
    "beach": ([(0, 18), (0, 28), (0, 40), (1, 50)], 7),
    "hill": ([(-15, -9), (-22, -14), (-26, -20), (-33, -23), (-39, -27)], 4),
    "market": ([(-18, 4), (-26, 10), (-34, 15)], 5),
    "town": ([(2, -18), (3, -25), (0, -30), (-8, -31), (12, -32), (22, -33)], 5),
    "quay": ([(16, 9), (18, 18), (19, 28), (17, 36), (4, 40)], 4),
    "portals": ([(-3, 41), (-14, 42), (-23, 42)], 5),
    "north": ([(17, -8), (22, -14), (24, -24), (21, -32)], 4),
}


def build():
    m = Map(SIZE, HEIGHT, SIZE, seed=23)
    m.biome = "minecraft:beach"
    bay = np.hypot((m.gx - 34) / 26, (m.gz - 12) / 29) + value_noise(m.gx / 9, m.gz / 9, seed=5) * .13

    def shape(edge, top):                                                     # the eastern third drops into a lagoon with a reef rim
        top = np.where(bay < 1.5, np.minimum(top, GROUND + (top - GROUND) * smooth(1.1, 1.5, bay)), top)
        top = np.where(bay < 1, SEA + 1 - 9 * np.sqrt(np.clip(1 - bay, 0, 1)), top)
        rim = (edge < 6) & (edge > 0) & (bay < 1.3)
        return edge, np.where(rim | (edge > 0) & (bay >= 1) & (top < SEA + 1.2), np.maximum(top, SEA + 1.2 + 1.4 * smooth(6, 1, edge) * (value_noise(m.gx / 5, m.gz / 5, seed=8) > -.2)), top)
    roads = list(ROADS.values())
    inside, edge, top = island(
        m, [(SAND, 3), ("sandstone", 2)], ROCK, 62, 7, hills=[(-39, -38, 25, 14), (30, -46, 17, 6)],
        pads=[(-39, -38, 9, 9, 64), (-36, 20, 11, 9, 53), (-9, -39, 8, 6, 54), (10, -42, 8, 6, 54), (26, -40, 8, 6, 54), (-24, -28, 5, 5, 58), (-23, 45, 12, 5, 52), (22, 47, 8, 4, 52)], roads=roads, shape=shape)
    inland = smooth(1.35, 1.9, bay) * smooth(8, 20, edge) * smooth(20, 25, np.hypot(m.gx, m.gz)) + value_noise(m.gx / 6, m.gz / 6, seed=6) * .25 > .5
    z, x = np.nonzero(inland & inside)
    y = m.surface()[z, x]
    for k, b in ((1, mix(("grass_block", 6), ("moss_block", 1), size=4)), (2, "dirt"), (3, "dirt")):
        m.paint(y - k, z + m.z0, x + m.x0, b)
    hz, hx = np.nonzero(inside & (bay < 1.02) & (np.round(top) < SEA))
    bed = np.round(top[hz, hx]).astype(int)
    for h in range(SEA - 10, SEA + 1):
        wet = bed < h                                                         # only above the bed: the island is thin here
        m.paint(np.full(wet.sum(), h), hz[wet] + m.z0, hx[wet] + m.x0, "water", keep=True)
    d.dress_cliffs(m, GROUND - 6, moss=("moss_block", "sandstone"), lamps=6)
    m.fill_pits()

    # ---------------------------------------------------------------- plaza
    floor = mix(("smooth_sandstone", 4), ("cut_sandstone", 1.6), ("sandstone", 1), size=2)
    plaza(m, 19, [(19, "prismarine_bricks"), (18, floor), (15.2, "cut_copper"), (14.4, floor), (12.4, "dark_prismarine"), (11.4, floor), (7.4, "prismarine_bricks")])
    compass(m)
    fountain(m)
    for x, z, look in around(8, 16.6, math.pi / 8):
        d.bench(m, x, z, look, "oak", y=GROUND + 1, back=True)
    for x, z, look in around(12, 18.2, math.pi / 12):
        if abs(x) > 5 or z < -3:
            d.lamp_post(m, x, z, look, "hook" if x < 14 else "top", "birch_fence", base="sandstone_wall", y=GROUND + 1)
    for i, (x, z, _) in enumerate(around(4, 19.5, math.pi / 4)):              # palms in stone tubs
        m.disc(x, GROUND + 1, z, 2, "smooth_sandstone_slab")
        m.disc(x, GROUND, z, 1.6, "dirt")
        m.disc(x, GROUND + 1, z, 1, "moss_block")
        d.palm(m, x, GROUND + 2, z, .85, turn=math.atan2(z, x), seed=i)
        for dx, dz in DIRS.values():
            m.set(x + dx, GROUND + 2, z + dz, ("orange_tulip", "blue_orchid", "fern")[(i + dx) % 3], keep=True)

    # ---------------------------------------------------------------- roads
    walk = mix(("smooth_sandstone", 3), ("cut_sandstone", 1), ("sandstone", 1), size=2)
    loose = mix(("sand", 3), ("sandstone", 1.4), ("smooth_sandstone", 1), ("gravel", .6), size=2)
    for i, (pts, width) in enumerate(roads):
        d.road(m, pts, width, walk, loose, curb=mix(("sandstone_slab", 1), ("smooth_sandstone_slab", 1)), stairs="sandstone", seed=i)

    for z in range(20, 58):                                                   # sea-green inlay along the road to the plaza
        for x in (-3, 3):
            y = m.ground(x, z) - 1
            if z % 4 and m.name(x, y, z) in ("smooth_sandstone", "cut_sandstone", "sandstone", "sand"):
                m.set(x, y, z, "prismarine_bricks" if z % 4 != 2 else "dark_prismarine")
        if z % 8 == 2:
            for x in (-1, 0, 1):
                m.set(x, m.ground(x, z) - 1, z, "cut_copper" if x else "sea_lantern")

    # ---------------------------------------------------------------- districts
    lighthouse(m)
    town(m)
    harbour(m)
    market(m)
    beach(m)
    portals(m)
    cave(m)
    reef(m)
    d.leaderboard(m, -9, 31, "east", "Top anglers", ("1. -", "2. -", "3. -", "4. -", "5. -"), "stripped_oak_log", "light_blue_concrete", "warped", y=m.ground(-9, 31))
    d.notice_board(m, 8, 33, "west", "Harbour news", (("Ship leaves", "when the wind", "turns."), ("Huts: north-east", "Portals: west"), ("Lost: one map.", "Reward: half of", "what it shows.")), "oak", "warped", y=m.ground(8, 33))
    for x, look, name in ((-10, "east", "Vote"), (10, "west", "Daily")):
        d.crate_stand(m, x, 24, look, "barrel[facing=@]" if x > 0 else "ender_chest[facing=@]", stone="smooth_sandstone", glow="verdant_froglight", label=name)

    # ---------------------------------------------------------------- nature
    dist = road_distance(m, roads)
    wild = inside & (dist > 4.5) & (np.hypot(m.gx, m.gz) > 21) & (edge > 4) & (bay > 1.08)
    wild &= ~((np.abs(m.gx) < 9) & (m.gz > 18) & (m.gz < 44))                  # keep the view from the arrival point open
    palms = [(-12, 30), (13, 41), (-20, -10), (9, -25), (-48, 4), (-54, 24), (47, -34), (-14, 50), (-56, -12), (30, 45), (18, -25), (42, 44), (-29, 36), (-5, 52), (36, -33), (-44, 38), (26, 37), (57, -16), (-34, 6), (0, -49)]
    d.grove(m, palms, lambda m, x, y, z, i: d.palm(m, x, y, z, (1.1, .9, 1.25, 1)[i % 4], seed=i), 1)
    d.grove(m, [(-20, -40), (-54, -28), (-50, -8), (-30, -10), (-42, 6)], lambda m, x, y, z, i: d.grand_tree(m, x, y, z, "jungle", (.8, .7, .65, .55, .6)[i], seed=i), 1)
    d.dress_slopes(m, inside & (dist > 3) & (edge > 1) & inland)
    for i, (x, z) in enumerate(d.free_spots(m, wild, 52, 7.5, 1, seed=4)):
        green, look = inland[z - m.z0, x - m.x0], ("south", "west", "north", "east")[i % 4]
        if i % 8 == 7:
            d.net_rack(m, x, z, look, "birch")
        elif i % 8 == 6:
            d.blanket(m, x, z, look, ("orange", "cyan", "yellow")[i % 3])
        elif i % 8 == 5 and not green:
            d.rowboat(m, x, m.ground(x, z), z, look, ("oak", "birch", "spruce")[i % 3])
        elif i % 4 == 0:
            d.boulders(m, x, z, 1.4 + rand(x, z) * 1.3, 4, mix(("sandstone", 3), ("stone", 1), ("smooth_sandstone", 1), ("andesite", 1), size=2), seed=i)
        elif green:
            d.flower_bed(m, x, z, 3.5, 2.6, (("orange_tulip", "fern", "blue_orchid"), ("poppy", "sunflower", "dandelion"))[i % 2], None, seed=i)
        elif i % 8 == 3 and edge[z - m.z0, x - m.x0] > 8:
            d.palm(m, x, m.ground(x, z), z, .7, seed=i)
        elif i % 4 == 1:
            driftwood(m, x, z, i)
        else:
            tidepool(m, x, z, i)
    for i, (pts, width) in enumerate(roads):
        for x, z, look in d.beside(pts, 9, width / 2 + 1.3, 5):
            y = m.ground(x, z)
            if y > 0 and m.get(x, y + 1, z) == "air" and np.hypot(x, z) > 20 and m.name(x, y - 1, z) in ("sand", "sandstone", "grass_block", "moss_block", "gravel"):
                d.lamp_post(m, x, z, look, "arm", "birch_fence", base="sandstone_wall")
    for i, (x, z) in enumerate(d.free_spots(m, wild & (dist > 8), 34, 8, 0, seed=9)):
        d.lamp_post(m, x, z, "south", "brazier" if i % 9 == 4 else "top", "bamboo_fence", base="sandstone_wall", height=2)
    m.scatter([("short_grass", 6), ("fern", 3), ("blue_orchid", 1), ("orange_tulip", 1), ("large_fern", 1), ("bush", 2), ("firefly_bush", .4)], .55, inland & wild, cluster=9, seed=1)
    m.scatter([("short_dry_grass", 6), ("tall_dry_grass", 4), ("bush", 1), ("dead_bush", .3)], .30, ~inland & wild, on=("sand", "sandstone"), cluster=7, seed=2)
    m.scatter([("dead_tube_coral_fan[waterlogged=false]", 1), ("dead_horn_coral_fan[waterlogged=false]", 1), ("dead_brain_coral_fan[waterlogged=false]", 1), ("birch_button[face=floor]", 2), ("stone_button[face=floor]", 3), ("turtle_egg[eggs=2]", .3)], .07, ~inland & wild, on=("sand", "sandstone"), cluster=4, seed=12)
    d.drape(m, GROUND - 3, 4, .35, on=("dirt", "stone", "andesite", "tuff", "sandstone"))
    life(m)
    return finish(m)


def compass(m):
    for q, (dx, dz) in DIRS.items():
        for k in range(8, 14):
            w = (14 - k) // 2 if k > 9 else k - 7
            for s in range(-w, w + 1):
                m.set(dx * k + dz * s, GROUND, dz * k + dx * s, ("cut_copper" if s <= 0 else "waxed_oxidized_cut_copper") if q != "north" else "gold_block")
    for sx in (-1, 1):
        for sz in (-1, 1):
            for k in range(6, 9):
                m.set(sx * k, GROUND, sz * k, "warped_planks")


def fountain(m):
    """Three-tier shell fountain with falling water; every basin is closed."""
    y = GROUND
    for r, h in ((6, 0), (3.4, 4), (1.6, 8)):
        if h:
            m.disc(0, y + h, 0, r - 1, "prismarine")
            for k in range(32):
                a = k * math.pi / 16
                px, pz = round(math.cos(a) * r), round(math.sin(a) * r)
                f = ("west" if px > 0 else "east") if abs(px) > abs(pz) else ("north" if pz > 0 else "south")
                m.set(px, y + h, pz, f"prismarine_brick_stairs[half=top,facing={f}]")
        m.disc(0, y + h + 1, 0, r, "water")
        m.disc(0, y + h + 1, 0, r, "smooth_sandstone" if h == 0 else "prismarine_bricks", ring=1.1)
    for k in range(60):                                                       # carved rim of the lower basin
        a = k * math.pi / 30
        px, pz = round(math.cos(a) * 7), round(math.sin(a) * 7)
        f = ("west" if px > 0 else "east") if abs(px) > abs(pz) else ("north" if pz > 0 else "south")
        m.set(px, y + 1, pz, f"smooth_sandstone_stairs[facing={f}]")
    m.box(0, y + 1, 0, 0, y + 11, 0, "dark_prismarine")
    for h in range(2, 4):
        for dx, dz in DIRS.values():
            m.set(dx, y + h, dz, "dark_prismarine")
            m.set(dx, y + 4 + h, dz, "prismarine_wall" if h == 2 else "dark_prismarine")
    for dx, dz in DIRS.values():                                              # shells, jets, lights
        for low, high, r in ((2, 5, 4), (6, 9, 2)):
            for h in range(low, high):
                m.set(dx * r, y + h, dz * r, "water[level=8]", keep=True)
            m.set(dx * r, y + high, dz * r, "water[level=1]")
        m.set(dx * 3, y + 1, dz * 3, "sea_pickle[pickles=4,waterlogged=true]")
        m.set(dx * 2, y, dz * 2, "sea_lantern")
        m.set(dx * 4, y, dz * 4, "sea_lantern")
    m.set(0, y + 12, 0, "sea_lantern")
    m.set(0, y + 13, 0, "prismarine_wall")
    m.set(0, y + 14, 0, "end_rod[facing=up]")


def lighthouse(m):
    s = d.style_of("harbour", base=mix(("stone_bricks", 3), ("andesite", 1)), wall=d.bands(("white_concrete", 6), ("red_concrete", 6), y0=0), roof="red_nether_brick", trim="stone_brick", wood="spruce", floor="spruce_planks", glass="glass")
    d.place(m, d.tower(6, 5, s, rooms=("storage", "study", "guard"), taper=.055, cap="beacon", seed=1), -39, -38, "south", y=65, name="lighthouse", rail="stone_brick_wall")
    d.place(m, d.house(2, 2, 1, d.style_of("harbour", roof="cut_copper"), profile="steep", rooms=("living",), sign="Keeper", seed=2), -24, -29, "south", y=59, name="keeper's cottage", base="sandstone", stairs="sandstone")
    d.fence_line(m, [(-47, -30), (-48, -40), (-44, -47), (-34, -47)], "birch_fence", "sandstone_wall")
    d.lamp_post(m, -31, -31, "west", "double", "spruce_fence")
    d.bench(m, -32, -40, "east", "oak", back=True)


def town(m):
    """Three houses on a terrace, with washing, awnings and a stair of plant pots."""
    d.place(m, d.house(3, 2, 2, "harbour", profile="straight", dormers=2, balcony=True, windows=("shutter", "box", "arch"), rooms=("tavern", "bunks"), sign=("The Salty", "Parrot"), seed=11), -9, -39, "south", y=55, name="tavern", base="sandstone", stairs="sandstone")
    d.place(m, d.house(3, 2, 2, d.style_of("harbour", wall=mix(("yellow_terracotta", 1), ("smooth_sandstone", 5), size=4), wood="oak", color="orange"), roof="hip", windows=("arch", "shutter"), rooms=("shop", "study"), sign=("Maps", "and compasses"), seed=12), 10, -42, "south", y=55, name="map maker", base="sandstone", stairs="sandstone")
    d.place(m, d.house(3, 2, 1, d.style_of("harbour", wall=mix(("light_blue_terracotta", 1), ("calcite", 4), size=4), roof="cut_copper", trim="oak"), profile="bell", wing=3, windows=("box", "wide"), rooms=("kitchen",), sign="Fish hall", seed=13), 27, -41, "south", y=55, name="fish hall", base="sandstone", stairs="sandstone")
    d.laundry(m, 1, -37, "south", ("white", "light_blue", "yellow"))
    d.market_stall(m, 16, -28, "south", "cyan", "white", "fish", "oak", "slope")
    d.cart(m, -3, -27, "east", "oak", ["barrel[facing=up]", "melon", "composter[level=8]", "sponge", "barrel[facing=up]"])
    d.crates(m, 33, -34, "south", ("barrel[facing=up]", "barrel[facing=@]", "cyan_glazed_terracotta", "barrel[facing=@]"))
    d.banner_row(m, [(-16, -31), (5, -34)], "cyan", (("stripe_bottom", "white"), ("circle", "yellow")), "birch_fence")


def harbour(m):
    """Quay, pier, fishing deck, ship, rowing boats and three huts on stilts."""
    y = GROUND
    d.dock(m, 17, -1, 45, 2, y, "spruce")
    d.dock(m, 41, -5, 50, 6, y, "spruce", rail=False)
    m.box(41, y + 1, -1, 41, y + 1, 2, "air")
    m.box(45, y + 1, 5, 47, y + 2, 7, "air")
    d.market_stall(m, 46, -3, "south", "cyan", "white", "fish", "spruce", "flat", y=y + 1)
    d.crates(m, 49, 4, "west", ("barrel[facing=up]", "barrel[facing=@]", "cyan_glazed_terracotta", "barrel[facing=@]"), y=y + 1)
    d.npc_spot(m, 43, 4, "west", "Koa", "cyan", y=y + 1, role="Summer fisher", robe=0x1FA7A0, hold="fishing_rod", skin="wide/kai")
    m.marks["pier"] = (43, y + 1, 1)
    d.ship(m, 38, SEA, 22, "south", 23, "spruce", "dark_oak", "white", "cyan")
    d.dock(m, 41, 7, 43, 20, y, "spruce", rail=False, lamp="lantern")
    m.box(41, y + 1, 7, 43, y + 2, 7, "air")
    for k, (x, h) in enumerate(((42, 53), (41, 53))):                          # gangway up to the deck
        for z in (17, 18):
            m.set(x, h, z, "spruce_stairs[facing=west]" if k == 0 else "spruce_slab[type=top]")
            for q in (1, 2, 3):
                m.set(x, h + q, z, "air")
    for z in (17, 18):
        m.set(41, 53, z, "spruce_planks")
        m.set(40, 53, z, "spruce_slab[type=top]")
        m.box(40, 54, z, 41, 57, z, "air")
    m.marks["ship"] = (38, 53, 18)
    d.rowboat(m, 24, SEA, 5, "east", "oak")
    d.rowboat(m, 47, SEA, 11, "south", "birch")
    d.rowboat(m, 27, SEA, 32, "west", "oak")
    d.creature(m, 25.5, SEA + 1, 10.5, "oak_boat", 40, still=False)
    for i, (x, z, look, room, name) in enumerate(((24, -13, "south", "workshop", "net maker"), (37, -17, "south", "bunks", "fisher hut"), (49, -14, "west", "kitchen", "smoke house"))):
        s = d.style_of("reed", color=("orange", "cyan", "yellow")[i])
        deck = 5
        d.dock(m, x - deck, z - deck, x + deck, z + deck, y, "jungle", rail=True)
        d.place(m, d.house(2, 2, 1, s, roof=("hip", "gable", "hip")[i], profile=("bell", "steep", "straight")[i], over=2, stilts=True, canopy=False, chimney=False, windows=("wide", "shutter"), rooms=(room,), extras=(), seed=20 + i), x, z, look, y=y + 1, name=name, clear=False, stairs="jungle", base="jungle_planks")
        for dx, dz in ((-4, 5), (4, 5)):
            m.set(x + dx, y + 1, z + dz, "barrel[facing=up]" if dx < 0 else "composter[level=6]")
    d.dock(m, 24, -8, 26, -2, y, "jungle", rail=False)
    d.dock(m, 29, -15, 32, -13, y, "jungle", rail=False)
    d.dock(m, 42, -15, 44, -13, y, "jungle", rail=False)
    d.dock(m, 36, -12, 38, -2, y, "jungle", rail=False)
    for x1, z1, x2, z2 in ((24, -8, 26, -7), (29, -15, 29, -13), (32, -15, 32, -13), (42, -15, 42, -13), (44, -15, 44, -13), (36, -12, 38, -11), (24, -2, 26, -1), (36, -2, 38, -1)):
        m.box(x1, y + 1, z1, x2, y + 3, z2, "air")
    for x, z in ((29, -14), (42, -14), (25, -8), (37, -12)):                    # keep the joints of the walkways open
        m.box(x - 1, y + 1, z - 1, x + 1, y + 2, z + 1, "air")
    d.boulders(m, 55, 24, 2.4, 4, mix(("sandstone", 2), ("stone", 2)), seed=3)


def market(m):
    """Square with five stalls, a well and a shade sail."""
    y = 54
    for x in range(-48, -23):
        for z in range(10, 31):
            r = np.hypot((x + 36) / 11.5, (z - 20) / 9.5)
            if r < 1 and m.ground(x, z) > 0:
                g = m.ground(x, z)
                m.set(x, g - 1, z, "cut_sandstone" if r > .86 else mix(("smooth_sandstone", 4), ("sandstone", 1), ("birch_planks", .5)))
    d.well(m, -36, 20, style="harbour", y=y)
    for x, z, look, color, goods, roof in ((-43, 14, "south", "orange", "fruit", "gable"), (-34, 12, "south", "cyan", "fish", "slope"), (-45, 23, "east", "yellow", "bread", "gable"), (-40, 28, "north", "red", "cloth", "slope"), (-31, 28, "north", "lime", "tools", "gable")):
        d.market_stall(m, x, z, look, color, "white", goods, "oak", roof, y=m.ground(x, z))
    d.hay_stack(m, -49, 18)
    d.crates(m, -27, 24, "west", ("barrel[facing=up]", "composter[level=8]", "melon", "barrel[facing=@]"))
    d.npc_spot(m, -34, 17, "south", "Lani", "orange", role="Fruit seller", robe=0xF2A03D, hold="melon_slice", skin="slim/makena")
    d.signpost(m, -29, 13, "east", ("Market", ">Plaza", "<Lighthouse"), "oak")
    m.marks["market"] = (-36, m.ground(-36, 24), 24)


def beach(m):
    """Umbrellas, surf shack, volleyball, sandcastle and a camp fire."""
    for x, z, c in ((20, 46, "red"), (27, 49, "yellow"), (13, 48, "cyan"), (34, 47, "orange"), (-8, 45, "lime")):
        d.umbrella(m, x, z, c)
    d.place(m, d.house(2, 2, 1, d.style_of("reed", color="lime"), roof="gable", profile="steep", over=2, door="wide", canopy=False, chimney=False, windows=("wide", "shutter"), rooms=("shop",), sign="Surf shack", seed=31), -13, 52, "north", name="surf shack", base="jungle_planks", stairs="jungle")
    for i, c in enumerate(("orange", "light_blue", "magenta")):                  # surf boards in the sand
        x = -20 + i * 2
        y = m.ground(x, 49)
        if y > 0:
            for h in range(4):
                m.set(x, y + h, 49, f"{c}_concrete" if h != 2 else "white_concrete")
    x, z = 8, 45                                                                  # sand castle
    y = m.ground(x, z)
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            corner = abs(dx) == 2 and abs(dz) == 2
            if corner or max(abs(dx), abs(dz)) == 2:
                m.set(x + dx, y, z + dz, "smooth_sandstone" if corner else "sandstone_wall")
            if corner:
                m.set(x + dx, y + 1, z + dz, "sandstone_wall")
    m.box(x, y, z, x, y + 1, z, "cut_sandstone")
    m.set(x, y + 2, z, "red_banner[rotation=8]")
    d.campfire_ring(m, -28, 32, "stripped_jungle_log")
    for x in range(23, 32):                                                       # volleyball net
        g = m.ground(x, 42)
        if g > 0 and x in (23, 31):
            m.box(x, g, 42, x, g + 3, 42, "birch_fence")
        elif g > 0:
            m.box(x, g + 2, 42, x, g + 3, 42, "white_stained_glass_pane")
    m.marks["afk/camp fire"] = (-28, m.ground(-28, 34), 34)
    m.marks["beach"] = (17, m.ground(17, 45), 45)


def portals(m):
    """Three coral gates on a paved bay."""
    y = GROUND + 1
    for x in range(-36, -10):
        for z in range(37, 53):
            r = np.hypot((x + 23) / 12, (z - 45) / 7)
            if r < 1 and m.ground(x, z) > 0:
                m.box(x, y, z, x, y + 3, z, "air")
                m.set(x, GROUND, z, "prismarine_bricks" if r > .86 else mix(("smooth_sandstone", 3), ("cut_sandstone", 1)))
                m.set(x, GROUND - 1, z, "sandstone")
    coral = lambda a, b: mix((f"{a}_wool", 2), (f"{b}_terracotta", 1), ("prismarine", 1), size=1.5)  # noqa: E731  (real coral dies out of water)
    for x, z, look, stone, glow, text in ((-30, 50, "north", coral("blue", "light_blue"), "light_blue", "Survival"), (-20, 50, "north", coral("red", "orange"), "orange", "Skyblock"), (-36, 42, "east", coral("pink", "magenta"), "magenta", "Minigames")):
        d.portal_gate(m, x, z, look, "arch", stone, "prismarine_brick", glow, text, y=y)
    d.signpost(m, -13, 45, "east", ("Portals", "<Plaza", "<Lagoon"), "oak")


def cave(m):
    """Smugglers' cave under the lighthouse hill."""
    line = [(-26, 54, -13), (-31, 53, -17), (-37, 53, -24), (-42, 53, -29)]
    g = m.ground(-25, -12)
    line[0] = (-25, g, -12)
    d.hollow(m, line, 2.7, floor=mix(("sandstone", 2), ("gravel", 1), ("stone", 1)))
    m.blob(-43, 54, -31, 5, 3.4, 5, "air")
    m.disc(-43, 52, -31, 5, mix(("sand", 1), ("sandstone", 3)))
    for x, y, z, b in ((-46, 53, -30, "chest[facing=east]"), (-46, 53, -32, "barrel[facing=up]"), (-46, 54, -32, "lantern"), (-44, 53, -34, "gold_block"), (-43, 53, -34, "raw_gold_block"), (-43, 54, -34, "candle[candles=3,lit=true]"), (-41, 53, -34, "barrel[facing=south]"), (-40, 53, -29, "red_carpet"), (-45, 53, -34, "decorated_pot")):
        m.set(x, y, z, b)
    s = d.Side(m, -41, 53, -33, "south")
    s(0, 0, 0, "lectern[facing=@,has_book=true]", data=book_data("Log of the Wet Sock", "Captain Ines", "Day 9. Hid the chest where the light is always above us and never on us.", "Day 12. Dropped the second chest beside the blue coral. Swim down from the bow.", "Day 13. Cannot swim."))
    d.hang_lamp(m, -43, 53, -31, low=2)
    m.marks["secret/smugglers' cave"] = (-43, 53, -31)


def driftwood(m, x, z, i):
    y = m.ground(x, z)
    for k in range(3 + i % 3):
        g = m.ground(x + k, z)
        if abs(g - y) < 2:
            m.set(x + k, g, z, "stripped_birch_wood[axis=x]" if k % 3 else "birch_wood[axis=x]")
    m.set(x + 1, m.ground(x + 1, z + 1), z + 1, "dead_tube_coral_fan[waterlogged=false]") if m.ground(x + 1, z + 1) > 0 else None


def tidepool(m, x, z, i):
    y = m.ground(x, z)
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            r = math.hypot(dx, dz)
            if r < 2.6 and m.ground(x + dx, z + dz) == y:
                m.set(x + dx, y - 1, z + dz, "water" if r < 1.5 else "sandstone")
                m.set(x + dx, y - 2, z + dz, "sandstone")
                if r < 1.5 and (dx + dz) % 2:
                    m.set(x + dx, y - 1, z + dz, ("sea_pickle[pickles=3,waterlogged=true]", "tube_coral_fan[waterlogged=true]", "seagrass")[(i + dx) % 3])


def reef(m):
    """Coral gardens, kelp, a wreck with its chest, and light on the lagoon floor."""
    kinds = ("tube", "brain", "bubble", "fire", "horn")
    for x, z, r in ((22, 14, 2.6), (30, 6, 2), (52, 16, 2.6), (47, 28, 3), (32, 34, 2.4), (24, 24, 2.2), (54, 4, 2.2)):
        c = kinds[(x + z) % 5]
        g = m.ground(x, z, SEA)
        if 0 < g <= SEA - 1:
            m.blob(x, g, z, r, r * .9, r, mix((f"{c}_coral_block", 4), (f"{kinds[(x + z + 2) % 5]}_coral_block", 1), ("stone", 1), size=1.6), rough=.45, only={"water"})
    for z in range(-22, 46):
        for x in range(4, 66):
            y = m.ground(x, z, SEA)
            if y < 1 or y > SEA or m.get(x, y, z) != "water[level=0]":
                continue
            u, c, deep = rand(x, z, seed=31), kinds[int((value_noise(x / 5, z / 5, seed=32) + 1) * 2.49)], SEA - y
            if u < .10:
                m.set(x, y, z, f"{c}_coral[waterlogged=true]")
            elif u < .17:
                m.set(x, y, z, f"{c}_coral_fan[waterlogged=true]")
            elif u < .33:
                m.set(x, y, z, "seagrass")
            elif u < .37 and deep >= 4:
                for k in range(deep - 1):
                    m.set(x, y + k, z, "kelp_plant")
                m.set(x, y + deep - 1, z, "kelp")
            elif u < .40:
                m.set(x, y, z, "sea_pickle[pickles=3,waterlogged=true]")
            elif u > .985:
                m.set(x, y - 1, z, "sea_lantern")
    x, z = 50, 21                                                                 # broken rowing boat with the second chest
    y = m.ground(x, z, SEA)
    for k in range(-3, 4):
        for s in (-2, 2):
            if (k + s) % 3:
                m.set(x + k, y, z + s, "dark_oak_planks")
                m.set(x + k, y + 1, z + s, "dark_oak_slab[waterlogged=true]")
        m.set(x + k, y, z, "dark_oak_slab[waterlogged=true]") if k % 2 else None
    m.set(x, y, z + 1, "chest[facing=south,waterlogged=true]")
    m.set(x + 1, y, z + 1, "sea_lantern")


def life(m):
    for i, what in enumerate(("cod", "salmon", "tropical_fish", "cod")):        # the morning catch, laid out on the pier
        d.item(m, 45.5 + i * .8, GROUND + 1, 4.4, what, 20 * i - 30, .7)
    for x, y, z, kind, yaw, tags in ((-9.5, None, -29.5, "parrot", 200, {"Variant": 0}), (8.5, None, -33, "cat", 20, {"variant": "minecraft:ginger", "Sitting": d.Byte(1)}), (34.5, None, 43.5, "turtle", 130, {}), (43.5, 53, 5.2, "parrot", 160, {"Variant": 3}), (-36.5, None, 32.5, "parrot", 0, {"Variant": 1})):
        d.creature(m, x, m.ground(x, z, GROUND + 4) if y is None else y, z, kind, yaw, **tags)
    for x, z, what in ((30, 14, "tropical_fish"), (44, 24, "tropical_fish"), (26, 20, "pufferfish"), (52, 9, "tropical_fish"), (36, 2, "tropical_fish")):
        d.creature(m, x + .5, SEA - 3, z + .5, what, x * 7 % 360, still=False)
