"""Spring: a hanami garden town around a giant cherry tree. Torii avenue, tea garden, artisans' lane, gardener's yard,
hill shrine, pagoda, and a mountain stream that crosses the island and falls over its rim."""

from island import *

ROCK = d.strata(("stone", 5), ("andesite", 3), ("tuff", 2), ("stone", 3), ("calcite", 1), ("andesite", 2), seed=11)
ROADS = {
    "avenue": ([(0, 20), (0, 28), (0, 40), (1, 48), (0, 56)], 6),
    "tea": ([(18, 6), (26, 8), (31, 13)], 4),
    "garden": ([(-18, 5), (-28, 8), (-35, 14)], 4),
    "shrine": ([(-4, -19), (-5, -26), (-5, -34)], 5),
    "pagoda": ([(14, -14), (24, -18), (34, -21), (42, -22)], 4),
    "artisans": ([(3, 38), (14, 38), (28, 38), (42, 36)], 5),
    "portals": ([(-3, 40), (-12, 41), (-22, 42)], 5),
    "summit": ([(-13, -46), (-20, -48), (-26, -45), (-28, -41)], 3),
    "west": ([(-35, 14), (-40, 2), (-38, -10), (-30, -15)], 3),
    "east": ([(42, 36), (46, 29), (44, 22)], 3),
}
STREAM = [(-27, 51, -15), (-28, 51, -4), (-25, 51, 8), (-21, 51, 19), (-12, 51, 27), (0, 51, 29), (12, 51, 28), (24, 51, 29), (36, 51, 30), (48, 51, 31), (58, 51, 32), (68, 51, 32)]


def build():
    m = Map(SIZE, HEIGHT, SIZE, seed=11)
    m.biome = "minecraft:cherry_grove"
    roads = list(ROADS.values())
    inside, edge, _ = island(
        m, [("grass_block", 1), ("dirt", 3)], ROCK, 64, 7, hills=[(-37, -36, 25, 24), (-8, -52, 20, 12), (42, -30, 21, 9)],
        pads=[(41, 13, 11, 9, 52), (-42, 21, 7, 7, 52), (-46, 4, 5, 8, 52), (-5, -45, 9, 9, 61), (42, -32, 10, 10, 60), (18, 46, 7, 5, 52), (32, 43, 6, 5, 52), (-23, 45, 11, 5, 52), (28, -4, 8, 6, 52)],
        roads=roads, canals=[([(x, z) for x, _, z in STREAM[:-2]], 9, 52)])
    d.dress_cliffs(m, GROUND - 5, lamps=7)
    m.fill_pits()

    # ---------------------------------------------------------------- water
    d.pond(m, -27, -19, 7, 6, depth=3, level=51, seed=5)
    y = 71
    d.pond(m, -36, -33, 5, 4, depth=2, level=y, seed=8)
    for z in range(-31, -24):                                                 # channel from the tarn to the lip
        for x in range(-34, -31):
            for h in range(y + 1, y + 6):
                m.set(x, h, z, "air")
            m.box(x, 48, z, x, y - 1, z, ROCK)
            m.set(x, y, z, "water")
        for x in (-35, -31):
            m.box(x, 48, z, x, y, z, ROCK)
            m.set(x, y + 1, z, "moss_block" if z % 2 else "mossy_cobblestone_slab")
    d.waterfall(m, -33, -24, "south", top=y, bottom=51, width=3, rock=ROCK)
    d.hollow(m, [(-33, 53, -26), (-34, 53, -30), (-38, 53, -34)], 2.7, floor=mix(("stone", 2), ("mossy_cobblestone", 1)))
    m.box(-36, 52, -36, -35, 52, -35, "pearlescent_froglight")
    m.box(-34, 52, -26, -32, 54, -25, "air")
    m.box(-34, 51, -26, -32, 51, -25, "mossy_cobblestone")
    for x, h, z, b in ((-40, 53, -35, "chest[facing=east]"), (-40, 53, -34, "decorated_pot"), (-39, 53, -36, "amethyst_block"), (-39, 54, -36, "amethyst_cluster"), (-38, 53, -36, "pink_candle[candles=3,lit=true]"), (-40, 53, -33, "moss_block"), (-40, 54, -33, "flowering_azalea")):
        m.box(x, 52, z, x, 52, z, "stone")
        m.set(x, h, z, b)
    m.marks["secret/behind the water"] = (-38, 53, -34)
    for x in range(-35, -30):                                                 # splash pool joins the lower pond
        for z in range(-23, -18):
            if abs(x + 33) < 2 or z > -22:
                m.box(x, 49, z, x, 50, z, "gravel")
                m.set(x, 51, z, "water")
                m.box(x, 52, z, x, 58, z, "air")
    rim = rim_east(inside, m, 32)
    d.islet(m, rim + 5, 36, 32, 7, basin=True, rock=ROCK, seed=2)
    d.stream(m, STREAM, 4, within=inside, fall=30, seed=3)

    # ---------------------------------------------------------------- plaza and landmark
    calcite = mix(("calcite", 5), ("diorite", 1), size=2.5)
    plaza(m, 20, [(20, mix(("stone_bricks", 4), ("mossy_stone_bricks", 1), ("andesite", 1))), (19, calcite), (15.8, "polished_andesite"), (14.8, mix(("cherry_planks", 1)))])
    for k in range(16):                                                       # petals laid into the stone
        a = k * math.pi / 8 + math.pi / 16
        for r, b in ((16.6, "pink_terracotta"), (17.4, "pink_concrete"), (18.2, "pink_terracotta")):
            m.set(math.cos(a) * r, GROUND, math.sin(a) * r, b)
    d.pond(m, 0, 0, 12, 12, depth=3, rim="smooth_stone", level=GROUND, seed=1)
    m.disc(0, GROUND, 0, 13.4, "smooth_stone", ring=1.5)
    m.blob(0, GROUND - 1, 0, 6.4, 3.4, 6.4, mix(("moss_block", 4), ("mossy_cobblestone", 1)), rough=.2)
    m.box(-2, GROUND - 3, -2, 2, GROUND, 2, "dirt")
    great_tree(m, 0, GROUND + 2, 0)
    for s in (1, -1):
        d.bridge(m, (0, GROUND + 1, 14 * s), (0, GROUND + 2, 5 * s), 3, 1.6, "cherry_planks", "cherry_slab", "cherry_fence", arch=False)
    for x, z, look in around(8, 17.4, math.pi / 8):
        d.bench(m, x, z, look, "cherry", y=GROUND + 1, back=True)
    for x, z, look in around(12, 19.4, math.pi / 12):
        if abs(x) > 5.5 or z < 0:
            d.lamp_post(m, x, z, look, "arm", "cherry_fence", y=GROUND + 1)
    for x, z, look in around(4, 18, math.pi / 4):
        d.flower_bed(m, x * 1.12, z * 1.12, 3.4, 2.6, ("pink_tulip", "white_tulip", "lily_of_the_valley", "allium"), "stone_brick_slab", seed=x)

    # ---------------------------------------------------------------- roads
    pave = mix(("stone_bricks", 3), ("mossy_stone_bricks", 1), ("andesite", 1.5), size=2)
    loose = mix(("gravel", 2), ("coarse_dirt", 1.4), ("grass_block", 1.4), ("moss_block", 1), ("andesite", 1), size=2)
    for i, (name, (pts, width)) in enumerate(ROADS.items()):
        d.road(m, pts, width, pave if width > 3 else mix(("dirt_path", 3), ("gravel", 1)), loose, curb=mix(("stone_button[face=floor]", 1), ("mossy_cobblestone_slab", 1)), stairs="stone_brick", seed=i)
    d.bridge(m, (0, GROUND + 1, 34), (0, GROUND + 1, 24), 5, .5, "stone_bricks", "stone_brick_slab", "stone_brick_wall", lamp="lantern")
    d.bridge(m, (45, GROUND + 1, 36), (46, GROUND + 1, 25), 3, 1.6, "mangrove_planks", "mangrove_slab", "mangrove_fence")
    d.bridge(m, (-22, GROUND + 1, 7), (-31, GROUND + 1, 10), 3, 1.4, "cherry_planks", "cherry_slab", "cherry_fence")
    torii(m, 0, 20.5, 6, 9)
    torii(m, 0, 46, 4, 7)
    torii(m, 0, 51, 4, 6)

    # ---------------------------------------------------------------- districts
    tea_garden(m)
    gardener(m)
    shrine(m)
    d.place(m, d.pagoda(4, 7, rooms=("tea", "library", "study", "alchemist"), seed=4), 42, -33, "south", y=61, name="pagoda", rail="stone_brick_wall")
    d.place(m, d.house(3, 2, 2, "sakura", profile="bell", jetty=True, over=2, windows=("lattice", "box"), rooms=("shop", "bedroom"), sign=("Lanterns", "and kites"), seed=21), 18, 46, "north", y=53, name="lantern maker")
    d.place(m, d.house(2, 2, 1, d.style_of("sakura", roof="mangrove", color="magenta"), profile="steep", over=2, windows=("round", "box"), rooms=("kitchen",), sign="Sweets", chimney=True, seed=22), 32, 43, "north", y=53, name="sweet shop")
    for x, z, look, color, goods, roof in ((11, 33, "south", "magenta", "lamps", "gable"), (18, 33, "south", "pink", "flowers", "slope"), (25, 34, "south", "lime", "bread", "gable")):
        d.market_stall(m, x, z, look, color, "white", goods, "cherry", roof)
    portals(m)
    d.leaderboard(m, -8, 32, "east", "Top gardeners", ("1. -", "2. -", "3. -", "4. -", "5. -"), "stripped_cherry_log", "calcite", "cherry", y=GROUND + 1)
    d.notice_board(m, 6, 36, "west", "Welcome", (("Follow the", "stone path to", "the great tree"), ("Shops: east", "Portals: west"), ("Be kind.", "Do not pick", "the shrine's", "flowers.")), "cherry", "dark_oak", y=GROUND + 1)
    for x, look, name in ((-13, "east", "Vote"), (13, "west", "Daily")):
        d.crate_stand(m, x, 23, look, "waxed_copper_chest[facing=@]" if x > 0 else "ender_chest[facing=@]", glow="pearlescent_froglight", label=name)
    islets(m)

    # ---------------------------------------------------------------- nature
    cherry = lambda size, seed=0, lamps=0: (lambda m, x, y, z, i: d.grand_tree(m, x, y, z, "cherry", size[i % len(size)], lanterns=lamps, seed=seed + i))  # noqa: E731
    d.grove(m, [(-10, 48), (9, 53), (-13, 33), (15, 21), (50, 2), (-52, -8), (22, -30), (-22, -8), (-52, 32), (52, 44), (-32, 34), (30, -46), (55, 18), (14, -46), (-12, 57)], cherry((.85, .7, .65, .7, 1.1, 1.0, 1.1, .8, .8, .8), lamps=2), 1)
    d.grove(m, [(-20, -2), (-13, -27), (54, -14), (-55, 14), (26, 20), (12, -34)], lambda m, x, y, z, i: d.grand_tree(m, x, y, z, ("willow", "birch", "birch", "oak", "willow", "birch")[i], .75, seed=i), 1)
    bamboo(m, 53, 6, 5)
    bamboo(m, 30, -11, 4)
    dist = road_distance(m, roads)
    wild = inside & (dist > 4.5) & (np.hypot(m.gx, m.gz) > 22) & (edge > 3)
    wild &= ~((np.abs(m.gx) < 9) & (m.gz > 18) & (m.gz < 44))                  # keep the view from the arrival point open
    d.dress_slopes(m, inside & (dist > 3) & (np.hypot(m.gx, m.gz) > 22) & (edge > 1))
    d.shore(m, 51, seed=2)
    for i, (x, z) in enumerate(d.free_spots(m, wild, 44, 8, 1, seed=4)):
        look = ("south", "west", "north", "east")[i % 4]
        k = i % 8
        if k == 0:
            d.boulders(m, x, z, 1.5 + rand(x, z) * 1.2, 4, seed=i)
        elif k == 2:
            d.blanket(m, x, z, look, ("pink", "lime", "magenta")[i // 8 % 3])
        elif k == 4:
            d.birdbath(m, x, z)
        elif k == 5:
            d.fallen_log(m, x, z, look, "cherry_log")
        elif k == 6:
            d.bench(m, x, z, look, "cherry", back=True)
        elif k in (1, 7):
            d.flower_bed(m, x, z, 3.5, 2.5, (("pink_tulip", "peony", "allium"), ("azure_bluet", "white_tulip", "lilac"), ("cornflower", "oxeye_daisy", "lily_of_the_valley"))[i // 4 % 3], None, seed=i)
        else:
            d.grand_tree(m, x, m.ground(x, z), z, "cherry", .5, seed=i)
    for i, (pts, width) in enumerate(roads):
        for x, z, look in d.beside(pts, 9, width / 2 + 1.4, 5):
            y = m.ground(x, z)
            if y > 0 and m.get(x, y + 1, z) == "air" and np.hypot(x, z) > 21 and m.name(x, y - 1, z) in ("grass_block", "dirt", "gravel", "coarse_dirt", "moss_block", "podzol"):
                d.lamp_post(m, x, z, look, "shrine" if i in (0, 3, 1) else "arm", "cherry_fence")
    for x, z in d.free_spots(m, wild & (dist > 9), 34, 8, 0, seed=9):
        d.lamp_post(m, x, z, "south", "shrine")
    m.scatter([("pink_petals[flower_amount=4]", 4), ("pink_petals[flower_amount=2]", 3), ("short_grass", 6), ("pink_tulip", 1), ("white_tulip", .8), ("allium", .5), ("wildflowers[flower_amount=3]", 1), ("peony", .2), ("lilac", .1), ("firefly_bush", .35)], .5, np.hypot(m.gx, m.gz) > 21, cluster=11, seed=1)
    m.scatter([("azalea", 1), ("flowering_azalea", 1.4), ("fern", 2), ("bush", 2)], .035, wild, seed=2)
    m.scatter([("pink_petals[flower_amount=3]", 1)], .5, np.hypot(m.gx, m.gz) < 7, seed=3)
    m.scatter([("pink_petals[flower_amount=2]", 1)], .10, (np.hypot(m.gx, m.gz) < 20) & (np.hypot(m.gx, m.gz) > 13.5), on=("calcite", "diorite", "cherry_planks", "polished_andesite", "stone_bricks"), seed=6)
    d.drape(m, GROUND - 3, 4, .5, on=("dirt", "stone", "andesite", "tuff", "calcite", "grass_block"))
    life(m)
    return finish(m)


def great_tree(m, x, y, z):
    """Hand-shaped landmark tree: buttress roots, a twisting trunk and layered cloud foliage."""
    bark = "cherry_wood"
    for k in range(8):
        a = k * 2 * math.pi / 8 + .3
        m.tube([(x + math.cos(a) * 1.2, y + 5, z + math.sin(a) * 1.2), (x + math.cos(a) * 3, y + 1.2, z + math.sin(a) * 3), (x + math.cos(a + .35) * 6, y - 1.8, z + math.sin(a + .35) * 6)], (1.2, .5), bark)
    m.tube([(x, y - 2, z), (x + 1, y + 7, z - .6), (x - 1.4, y + 15, z + .6), (x + .6, y + 23, z)], (3, 1.5), bark)
    leaf = mix(("cherry_leaves", 14), ("flowering_azalea_leaves", .4), size=6)
    limbs = [(.2, 9, 15, 7), (1.35, 11, 16, 6), (2.5, 8, 14, 8), (3.6, 12, 17, 5.5), (4.7, 10, 15, 7), (5.7, 13, 14, 6), (.8, 17, 9, 7), (2.9, 18, 9, 7), (5, 19, 9, 6.5)]
    for i, (a, start, reach, rise) in enumerate(limbs):
        p0 = (x + math.cos(a), y + start, z + math.sin(a))
        p1 = (x + math.cos(a) * reach * .5, y + start + rise * .8, z + math.sin(a) * reach * .5)
        p2 = (x + math.cos(a + .25) * reach, y + start + rise, z + math.sin(a + .25) * reach)
        m.tube([p0, p1, p2], (1.3, .6), bark)
        for s, f in ((1.3, 5), (-1.2, 5)):                                    # side twigs under the clouds
            m.tube([p1, (p2[0] + math.cos(a + s) * f * .8, p2[1] - .5, p2[2] + math.sin(a + s) * f * .8)], (.8, .4), bark)
        for dx, dy, dz, r in ((0, 1, 0, 5.8), (math.cos(a + 1.3) * 5.4, 0, math.sin(a + 1.3) * 5.4, 4.3), (math.cos(a - 1.2) * 5.4, .6, math.sin(a - 1.2) * 5.4, 4.1), (math.cos(a) * 4, 2.8, math.sin(a) * 4, 3.4)):
            d.pad(m, p2[0] + dx, p2[1] + dy, p2[2] + dz, r, .5, leaf, .3, seed=i * 5 + round(dx))
        for b in np.linspace(0, 6.2, 12):                                    # blossom strands under each cloud
            q = 4.6 + 1.1 * math.sin(b * 3 + i)
            for j in range(1, 2 + int(3.6 * rand(i, round(b * 9), seed=4))):
                m.set(p2[0] + math.cos(b) * q, p2[1] - j, p2[2] + math.sin(b) * q, "cherry_leaves", keep=True)
    d.pad(m, x, y + 27, z, 8, .5, leaf, .3, seed=77)
    d.pad(m, x + 2, y + 31, z - 1, 5, .55, leaf, .3, seed=78)
    for k in range(14):                                                       # lanterns under the canopy
        a, r = k * 2.4, 5 + (k * 1.7) % 10
        px, pz = round(x + math.cos(a) * r), round(z + math.sin(a) * r)
        hit = next((h for h in range(y + 30, y + 6, -1) if m.get(px, h, pz) == "air" and "leaves" in m.get(px, h + 1, pz) and all(m.get(px, h - q, pz) == "air" for q in range(6))), None)
        if hit:
            for h in range(2 + k % 3):
                m.set(px, hit - h, pz, "iron_chain")
            m.set(px, hit - 2 - k % 3, pz, "lantern[hanging=true]")
    s = d.Side(m, x, y, z + 3, "south")                                       # shrine niche between the roots, with the story book
    for h in range(0, 3):
        s(0, h, 0, "air")
    s(0, 0, 0, "lectern[facing=@,has_book=true]", data=book_data("The First Spring", "Mira", "Before the islands had names, a gardener planted one seed in the dark between them.", "The tree grew roots around the rock and held it together. That is why nobody here cuts a cherry.", "They say the gardener left three gifts: one behind the water, one on the summit, one on the rock you can only jump to."))
    s(0, 3, 0, "cherry_wood")
    s(0, 2, 0, "lantern[hanging=true]")


def torii(m, x, z, w, h):
    z = round(z)
    y = max(m.ground(x - w, z), m.ground(x + w, z), GROUND + 1)
    red, dark = "stripped_mangrove_log", "dark_oak"
    for s in (-1, 1):
        px = x + s * w
        g = m.ground(px, z)
        for k in range(g - 1, y + h):
            m.set(px, k, z, red if k > g else "polished_deepslate")
        for dx, dz, f in ((0, 1, "north"), (0, -1, "south"), (s, 0, "west" if s > 0 else "east")):
            m.set(px + dx, m.ground(px + dx, z + dz), z + dz, f"polished_deepslate_stairs[facing={f}]")
        m.set(px, y + h - 1, z, "polished_deepslate")
        m.set(px - s, y + h - 2, z, f"{dark}_stairs[facing={'east' if s > 0 else 'west'},half=top]")
        m.set(px - s * 2, y + h - 4, z, "lantern[hanging=true]")
    for k in range(-w - 1, w + 2):
        m.set(x + k, y + h - 3, z, red + "[axis=x]")
    for k in range(-w - 2, w + 3):
        m.set(x + k, y + h, z, red + "[axis=x]")
        for dz, f in ((-1, "south"), (1, "north")):
            m.set(x + k, y + h + 1, z + dz, f"{dark}_stairs[facing={f}]")
        m.set(x + k, y + h + 1, z, f"{dark}_planks")
        m.set(x + k, y + h + 2, z, f"{dark}_slab")
    for s in (-1, 1):
        f = "west" if s > 0 else "east"
        m.set(x + s * (w + 3), y + h + 1, z, f"{dark}_stairs[facing={f},half=top]")
        m.set(x + s * (w + 3), y + h + 2, z, f"{dark}_slab")
        m.set(x + s * (w + 4), y + h + 2, z, f"{dark}_slab[type=top]")
    m.box(x, y + h - 2, z, x, y + h - 1, z, "gold_block")
    m.set(x, y + h - 2, z + 1, "dark_oak_wall_sign[facing=south]", data=sign_text("", "Spring", color="pink", glow=True))


def tea_garden(m):
    """Tea house on a deck over raked gravel, a koi basin, stone lanterns."""
    hall = d.house(4, 3, 1, "sakura", roof="pagoda", over=2, door="wide", windows=("lattice", "round", "lattice"), rooms=("tea",), chimney=False, canopy=False, extras=(), height=5, seed=31)
    y = 53
    m.box(30, y - 1, 3, 53, y - 1, 23, mix(("grass_block", 4), ("moss_block", 2), size=4), only={"grass_block", "dirt"})
    d.place(m, hall, 42, 14, "west", y=y, name="tea house")
    for x in range(31, 53):                                                   # veranda around the hall
        for z in range(3, 26):
            ring = max(abs(x - 42) - 7, abs(z - 14) - 9)
            if 0 < ring <= 2 and m.get(x, y, z) in ("air",) or 0 < ring <= 2 and "stairs" in m.get(x, y, z):
                if x < 34 and abs(z - 14) < 2:
                    continue
                m.set(x, y, z, "spruce_slab[type=top]")
                m.set(x, y + 1, z, "spruce_fence") if ring == 2 and (x + z) % 2 == 0 or ring == 2 and (abs(x - 42) == 9 and abs(z - 14) == 11) else None
    for z in (9, 19):
        d.hang_lamp(m, 34, 54, z, low=2)
    for x in range(21, 36):                                                   # raked gravel north of it
        for z in range(-9, 2):
            r = np.hypot((x - 28) / 7.4, (z + 4) / 5.4)
            if r > 1 or m.ground(x, z) != 53:
                continue
            ripple = min(np.hypot(x - 26, z + 5), np.hypot(x - 31, z + 2))
            m.set(x, 52, z, "stone_bricks" if r > .86 else "white_concrete" if int(ripple * 1.02) % 2 else "light_gray_concrete")
            m.box(x, 53, z, x, 54, z, "air")
    for x, z, r in ((26, -5, 1.7), (31, -2, 1.2), (28, -6, .8)):
        m.blob(x, 53, z, r, r * .9, r, mix(("stone", 2), ("mossy_cobblestone", 1), ("andesite", 1)), rough=.3)
    d.grand_tree(m, 24, 53, -2, "cherry", .55, seed=3)
    d.bench(m, 28, 3, "north", "spruce", y=53, back=True)
    m.marks["afk/tea house"] = (40, 54, 10)
    d.npc_spot(m, 36, 16, "west", "Hana", "pink", y=54, role="Tea master", robe=0xF29BB2, skin="slim/alex")


def gardener(m):
    """Mira's cottage, glass house, beds, bees and compost."""
    d.place(m, d.house(3, 2, 2, "garden", roof="cross", profile="steep", windows=("bay", "shutter", "box"), rooms=("florist", "bedroom"), sign=("Mira", "Gardener"), seed=41), -43, 22, "east", y=53, name="gardener's cottage")
    d.place(m, d.greenhouse(3), -47, 4, "south", y=53, name="greenhouse")
    for i, (x, z) in enumerate(((-39, 6), (-39, 1), (-35, 21))):
        for dx in range(-2, 3):
            for dz in range(-1, 2):
                rim = abs(dx) == 2 or abs(dz) == 1
                g = m.ground(x + dx, z + dz)
                if g == 53:
                    m.set(x + dx, 53, z + dz, "spruce_slab" if rim else "air")
                    m.set(x + dx, 52, z + dz, "coarse_dirt" if rim else "farmland[moisture=7]")
                    if not rim:
                        m.set(x + dx, 53, z + dz, ("carrots[age=7]", "beetroots[age=3]", "wheat[age=7]")[i])
    d.beehives(m, -53, 13, "east", 3, "cherry")
    d.cart(m, -34, 26, "east", "cherry", ["flowering_azalea", "moss_block", "potted_pink_tulip", "azalea", "composter[level=5]"])
    d.crates(m, -37, 27, "east")
    d.well(m, -33, 4, style="garden")
    d.pergola(m, -30, 21, "south", 8, 3, "cherry")
    d.npc_spot(m, -34, 16, "east", "Mira", "lime", role="Spring gardener", robe=0x7FB069, hold="shears", skin="slim/ari")
    d.laundry(m, -52, 27, "east")


def shrine(m):
    """Red hill shrine at the end of a stair with small gates; a cellar below holds the second gift."""
    s = d.style_of("sakura", frame="stripped_mangrove_log", wall="calcite", roof="dark_prismarine", trim="dark_oak", color="red", wood="mangrove", floor="mangrove_planks")
    d.place(m, d.house(3, 3, 1, s, profile="bell", door="gate", canopy=False, over=2, chimney=False, windows=("lattice", "round"), rooms=("",), extras=(), height=5, seed=51), -5, -46, "south", y=62, name="shrine", rail="stone_brick_wall")
    c = d.Side(m, -5, 63, -49, "south")
    for u in (-2, -1, 0, 1, 2):
        c(u, 0, 0, "polished_deepslate" if u % 2 else "gold_block")
        c(u, 1, 0, ("red_candle[candles=4,lit=true]", "decorated_pot", "bell", "decorated_pot", "red_candle[candles=4,lit=true]")[u + 2])
        c(u, 0, 1, "polished_deepslate_stairs[facing=!]")
    for u in (-3, 3):
        c(u, 0, 0, "potted_cherry_sapling")
        c(u, 0, 3, "stone_brick_wall")
        c(u, 1, 3, "lantern")
        c(u, 0, 5, "red_carpet")
    for o in range(2, 7):
        c(0, 0, o, "red_carpet")
    for x in (-8, -2):
        d.hang_lamp(m, x, 63, -46)
    # small gates over the stair
    for z in (-34, -31, -28):
        y = m.ground(-5, z)
        for sx in (-8, -2):
            g = m.ground(sx, z)
            for h in range(g, y + 5):
                m.set(sx, h, z, "stripped_mangrove_log")
        m.box(-9, y + 5, z, -1, y + 5, z, "stripped_mangrove_log[axis=x]")
        m.box(-8, y + 4, z, -2, y + 4, z, "mangrove_slab[type=top]")
        m.box(-10, y + 6, z, 0, y + 6, z, "dark_oak_slab")
    d.grand_tree(m, 9, m.ground(9, -45), -45, "cherry", 1.0, seed=5, lanterns=2)


def portals(m):
    """Four moon gates in an arc around a paved court."""
    y = GROUND + 1
    for x in range(-34, -10):
        for z in range(38, 53):
            r = np.hypot((x + 22) / 11.5, (z - 45) / 7)
            if r < 1 and m.ground(x, z) > 0:
                m.set(x, GROUND, z, mix(("stone_bricks", 3), ("mossy_stone_bricks", 1), ("andesite", 1)) if r > .85 else "calcite" if (x + z) % 4 else "polished_andesite")
                m.box(x, y, z, x, y + 3, z, "air")
    for x, z, look, glow, text in ((-29, 50, "north", "pink", "Survival"), (-18, 50, "north", "light_blue", "Skyblock"), (-35, 42, "east", "lime", "Creative")):
        d.portal_gate(m, x, z, look, "moon", mix(("stone_bricks", 3), ("mossy_stone_bricks", 1)), "stone_brick", glow, text, y=y)
    d.lamp_post(m, -23, 50, "north", "shrine", y=y)
    d.signpost(m, -12, 43, "east", ("Portals", "<Tree", "<Shops"), "cherry")


def bamboo(m, x, z, r):
    for px in range(x - r, x + r + 1):
        for pz in range(z - r, z + r + 1):
            if np.hypot(px - x, pz - z) < r and rand(px, pz, seed=3) < .42:
                y = m.ground(px, pz)
                if y > 0 and m.get(px, y, pz) == "air" and m.name(px, y - 1, pz) in ("grass_block", "moss_block", "dirt"):
                    h = 6 + int(rand(px, pz, seed=4) * 6)
                    m.set(px, y - 1, pz, "podzol")
                    for k in range(h):
                        m.set(px, y + k, pz, f"bamboo[age=1,leaves={'large' if k > h - 3 else 'small' if k == h - 3 else 'none'}]", keep=True)


def islets(m):
    """Rocks around the island: one catches the stream, one is the end of the jump course."""
    d.islet(m, -61, 58, -45, 6, rock=ROCK, seed=3)
    d.grand_tree(m, -62, 59, -46, "cherry", .7, seed=8)
    start = next((x, m.ground(x, -40), -40) for x in range(-66, -30) if m.ground(x, -40) > 0)
    d.parkour(m, (start[0] + 1, m.ground(start[0] + 1, -40), -40), [(-58, 60, -44)], ("moss_block", "stripped_cherry_log", "calcite"), 3)
    m.set(-59, 59, -48, "chest[facing=south]")
    summit = (-28, -40)                                                       # hermit's camp above the tarn
    d.campfire_ring(m, *summit, seats="stripped_cherry_log")
    d.bench(m, summit[0] + 5, summit[1] + 2, "south", "cherry", back=True)
    m.set(summit[0] - 2, m.ground(summit[0] - 2, summit[1] - 4), summit[1] - 4, "chest[facing=south]")
    m.marks["secret/summit"] = (summit[0], m.ground(summit[0], summit[1] + 2), summit[1] + 2)
    d.islet(m, 60, 47, -52, 5, rock=ROCK, seed=4)
    d.grand_tree(m, 60, 48, -52, "birch", .6, seed=9)


def life(m):
    """Animals and small displays; stories told without text."""
    for x, z, kind, yaw, tags in ((-3, 8, "cat", 140, {"variant": "minecraft:calico", "Sitting": 1}), (34, 24, "fox", 60, {"Sleeping": 1}), (-50, 14, "bee", 90, {}), (-44, 10, "bee", 10, {}), (-24, -14, "frog", 200, {}), (26, -34, "rabbit", 30, {}), (29, -33, "rabbit", 210, {})):
        d.creature(m, x + .5, m.ground(x, z, GROUND + 5 if abs(z) < 50 and z > -25 else None) + (1.4 if kind == "bee" else 0), z + .5, kind, yaw, **{k: d.Byte(v) if isinstance(v, int) else v for k, v in tags.items()})
