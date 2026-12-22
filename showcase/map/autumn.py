"""Autumn: a harvest village around a clock tower one can climb. Inn, town hall, smithy, watermill, windmill, barn, fields,
orchard, ruined warp gates, and a small graveyard with a crypt."""

from island import *

ROCK = d.strata(("stone", 5), ("granite", 2), ("andesite", 2), ("stone", 3), ("tuff", 2), ("polished_granite", .6), seed=37)
ROADS = {
    "gate": ([(0, 21), (-1, 30), (0, 40), (1, 48), (0, 55)], 6),
    "hall": ([(0, -21), (0, -28)], 6),
    "inn": ([(-15, -15), (-20, -17), (-27, -16)], 4),
    "mill": ([(-20, 1), (-29, 0), (-37, -4)], 4),
    "smith": ([(20, 2), (25, 4)], 4),
    "windmill": ([(16, -13), (25, -12), (33, -18), (40, -25)], 4),
    "barn": ([(17, 13), (24, 20), (30, 28)], 4),
    "fields": ([(-17, 12), (-24, 19), (-31, 24)], 4),
    "portals": ([(3, 41), (12, 43), (20, 44)], 5),
    "orchard": ([(-3, 41), (-12, 42), (-20, 45)], 3),
    "graves": ([(10, -34), (18, -38), (22, -44)], 3),
}
STREAM = [(-41, 51, -31), (-47, 51, -23), (-51, 51, -13), (-51, 51, -3), (-53, 51, 5), (-62, 51, 8), (-71, 51, 8)]


def foliage(which):
    """Oak leaves turn orange in this biome; wool and terracotta specks give single trees their own colour."""
    return {"orange": mix(("oak_leaves", 12), ("orange_wool", .8), size=2.4), "red": mix(("oak_leaves", 3), ("red_wool", 3), ("red_terracotta", 2), ("orange_wool", 1), size=2.2),
            "gold": mix(("yellow_wool", 3), ("yellow_terracotta", 1.6), ("oak_leaves", 2), ("orange_wool", .6), size=2.2)}[which]


def build():
    m = Map(SIZE, HEIGHT, SIZE, seed=37)
    m.biome = "minecraft:wooded_badlands"
    roads = list(ROADS.values())
    inside, edge, _ = island(
        m, [("grass_block", 1), ("dirt", 3)], ROCK, 62, 8, hills=[(43, -36, 22, 13), (-42, -40, 21, 13), (-32, 50, 14, 4)],
        pads=[(0, -39, 13, 9, 53), (-29, -26, 9, 9, 52), (-29, 10, 7, 6, 52), (33, 4, 8, 8, 52), (43, -33, 8, 8, 63), (41, 31, 9, 9, 52), (-42, 30, 12, 10, 52), (-42, -6, 6, 6, 52), (22, 46, 12, 6, 52), (24, -49, 7, 6, 53), (28, -14, 5, 3, 53)],
        roads=roads, canals=[([(x, z) for x, _, z in STREAM[1:-1]], 9, 52)])
    d.dress_cliffs(m, GROUND - 5, lamps=6)
    m.fill_pits()
    d.pond(m, -40, -33, 6, 5, depth=3, level=51, seed=5)
    rim = min(np.nonzero(inside[8 - m.z0])[0]) + m.x0
    d.islet(m, rim - 5, 38, 8, 6, basin=True, rock=ROCK, seed=2)
    d.stream(m, STREAM, 4, within=inside, fall=30, seed=3)

    # ---------------------------------------------------------------- square
    cobble = mix(("cobblestone", 3), ("andesite", 2), ("stone_bricks", 2), ("mossy_cobblestone", .8), size=2)
    plaza(m, 21, [(21, mix(("stone_bricks", 3), ("mossy_stone_bricks", 1))), (20, cobble), (13.6, "polished_granite"), (12.6, cobble), (8.4, "bricks")])
    for k in range(12):                                                       # hour stones around the tower
        a = k * math.pi / 6
        for r in (10, 11, 12) if k % 3 == 0 else (11,):
            m.set(math.sin(a) * r, GROUND, -math.cos(a) * r, "gold_block" if k % 3 == 0 and r == 11 else "chiseled_stone_bricks")
    clock_tower(m, 0, 0)
    for x, z, look in around(8, 17.4, math.pi / 8):
        d.bench(m, x, z, look, "dark_oak", y=GROUND + 1, back=True)
    for x, z, look in around(12, 19.6, math.pi / 12):
        if abs(x) > 5 or z < 0:
            d.lamp_post(m, x, z, look, "arm", "dark_oak_fence", y=GROUND + 1, height=5)
    for x, z, look, color, second, goods, roof in ((-12, 12, "north", "orange", "yellow", "harvest", "gable"), (12, 12, "north", "red", "white", "fruit", "slope"), (13, -11, "south", "brown", "orange", "bread", "gable"), (-13, -11, "south", "yellow", "white", "cloth", "slope")):
        d.market_stall(m, x, z, look, color, second, goods, "dark_oak", roof, y=GROUND + 1)
    d.well(m, 16, 1, style="harvest", y=GROUND + 1)

    # ---------------------------------------------------------------- roads and houses
    road = mix(("cobblestone", 2), ("andesite", 1), ("dirt_path", 3), ("gravel", 1), size=2.2)
    soil = mix(("coarse_dirt", 2), ("podzol", 1), ("grass_block", 1.4), ("gravel", .8), size=2)
    for i, (pts, width) in enumerate(roads):
        d.road(m, pts, width, road, soil, curb=mix(("mossy_cobblestone_slab", 1), ("cobblestone_slab", 1)), stairs="cobblestone", seed=i)
    h = lambda **kw: d.style_of("harvest", **kw)  # noqa: E731
    d.place(m, d.house(5, 3, 2, h(base=mix(("stone_bricks", 4), ("andesite", 1)), wall=mix(("bricks", 6), ("granite", 1), size=2), upper="white_terracotta", roof="deepslate_tile", color="red"), profile="steep", jetty=False, dormers=3, balcony=True, windows=("arch", "wide"),
                       rooms=(("library", "study"), "dining"), sign=("Town hall",), seed=11), 0, -40, "south", y=54, name="town hall")
    d.place(m, d.house(4, 3, 2, "harvest", profile="straight", jetty=True, dormers=2, windows=("shutter", "bay", "box"), rooms=("tavern", ("bunks", "bedroom")), sign=("The Golden", "Pumpkin", "Inn"), seed=12), -28, -27, "south", y=53, name="inn")
    d.place(m, d.house(3, 2, 2, h(roof=mix(("spruce", 5), ("oak", 1), size=1.2), wall="yellow_terracotta", upper=mix(("smooth_sandstone", 4), ("white_terracotta", 1))), roof="cross", profile="steep", windows=("box", "shutter"), rooms=("kitchen", "bedroom"), seed=13), -30, 10, "east", y=53, name="farmhouse")
    d.place(m, d.house(2, 2, 2, h(roof="brick", wall=mix(("mud_bricks", 3), ("packed_mud", 1)), color="yellow"), profile="steep", jetty=True, windows=("box", "arch"), rooms=("kitchen", "bedroom"), sign="Bakery", seed=14), 28, -17, "south", y=54, name="bakery")
    smithy(m)
    d.place(m, d.house(4, 3, 1, "farm", profile="gambrel", door="gate", canopy=False, chimney=False, windows=("slit", "shutter"), rooms=("stable",), height=5, seed=15), 42, 31, "west", y=53, name="barn")
    watermill(m)
    windmill(m, 43, -34)
    fields(m, -42, 30)
    orchard(m)
    graveyard(m)
    portals(m)
    gate(m, 0, 48)
    d.leaderboard(m, -9, 31, "east", "Best harvest", ("1. -", "2. -", "3. -", "4. -", "5. -"), "stripped_dark_oak_log", "brown_terracotta", "dark_oak", y=m.ground(-9, 31))
    d.notice_board(m, 7, 34, "west", "Village news", (("Harvest feast", "tonight at", "the clock."), ("Smith: east", "Mill: west"), ("The crypt is", "NOT haunted.", "- the mayor")), "spruce", "dark_oak", y=m.ground(7, 34))
    for x, look, name in ((-14, "east", "Vote"), (14, "west", "Daily")):
        d.crate_stand(m, x, 25, look, "barrel[facing=@]" if x > 0 else "ender_chest[facing=@]", stone="polished_granite", glow="ochre_froglight", label=name)

    # ---------------------------------------------------------------- nature
    dist = road_distance(m, roads)
    wild = inside & (dist > 4.5) & (np.hypot(m.gx, m.gz) > 23) & (edge > 4)
    wild &= ~((np.abs(m.gx) < 9) & (m.gz > 18) & (m.gz < 44))                  # keep the view from the arrival point open
    spots = [(-12, 33, "red", 1.0), (15, 35, "gold", .8), (-52, -20, "orange", .9), (-15, -30, "red", .8), (30, -44, "orange", .95), (54, -14, "gold", .9), (-54, 16, "red", .85), (14, -30, "gold", .7), (56, 12, "red", .9), (30, 14, "orange", .7), (50, 45, "orange", .8), (-20, -44, "gold", .9), (54, 20, "gold", .7), (4, 54, "orange", .7), (-14, 53, "red", .9), (-52, 44, "orange", .7), (36, 46, "red", .8), (-22, -4, "gold", .65), (8, -53, "red", .8)]
    d.grove(m, [(x, z) for x, z, *_ in spots], lambda m, x, y, z, i: d.grand_tree(m, x, y, z, "birch" if spots[i][2] == "gold" else "maple", spots[i][3], leaves=foliage(spots[i][2]), seed=i, lanterns=i % 2), 1)
    d.dress_slopes(m, inside & (dist > 3) & (np.hypot(m.gx, m.gz) > 22) & (edge > 1))
    d.shore(m, 51, seed=2)
    for i, (x, z) in enumerate(d.free_spots(m, wild, 50, 7.5, 1, seed=4)):
        look = ("south", "west", "north", "east")[i % 4]
        if i % 9 == 8:
            d.leaf_pile(m, x, z, foliage(("orange", "red", "gold")[i % 3]))
        elif i % 9 == 7:
            d.fallen_log(m, x, z, look, "dark_oak_log")
        elif i % 9 == 6:
            d.blanket(m, x, z, look, "orange")
        elif i % 9 == 5:
            d.hay_stack(m, x, z)
        elif i % 9 == 4:
            d.garden_plot(m, x, z, look, ("carrots[age=7]", "beetroots[age=3]", "potatoes[age=7]")[i % 3])
        elif i % 4 == 0:
            d.boulders(m, x, z, 1.4 + rand(x, z) * 1.3, 4, mix(("stone", 2), ("granite", 1), ("mossy_cobblestone", 2), ("moss_block", 1), size=2), seed=i)
        elif i % 4 == 1:
            patch(m, x, z, i)
        elif i % 4 == 2:
            stump(m, x, z, i)
        else:
            d.flower_bed(m, x, z, 3.2, 2.4, (("orange_tulip", "oxeye_daisy", "fern"), ("red_tulip", "sweet_berry_bush[age=3]", "bush"))[i // 4 % 2], None, "podzol", seed=i)
    for i, (pts, width) in enumerate(roads):
        for x, z, look in d.beside(pts, 9, width / 2 + 1.3, 5):
            y = m.ground(x, z)
            if y > 0 and m.get(x, y + 1, z) == "air" and np.hypot(x, z) > 22 and m.name(x, y - 1, z) in ("grass_block", "dirt", "coarse_dirt", "podzol", "gravel"):
                d.lamp_post(m, x, z, look, "arm" if i % 3 else "hook", "dark_oak_fence", base="cobblestone_wall")
    for i, (x, z) in enumerate(d.free_spots(m, wild & (dist > 8), 36, 8, 0, seed=9)):
        if i % 3:
            d.lamp_post(m, x, z, "south", "top", "spruce_fence", base="mossy_cobblestone_wall", height=2)
        else:
            m.set(x, m.ground(x, z), z, f"jack_o_lantern[facing={'north' if z > 0 else 'south'}]")
    m.scatter([("leaf_litter[segment_amount=4]", 4), ("leaf_litter[segment_amount=2]", 4), ("short_grass", 5), ("fern", 1), ("orange_tulip", .4), ("oxeye_daisy", .3), ("brown_mushroom", .3), ("bush", .9), ("firefly_bush", .35)], .62, np.hypot(m.gx, m.gz) > 22, cluster=9, seed=1, on=("grass_block", "podzol", "coarse_dirt", "moss_block"))
    m.scatter([("leaf_litter[segment_amount=1]", 2), ("leaf_litter[segment_amount=3]", 1)], .10, (np.hypot(m.gx, m.gz) < 21) & (np.hypot(m.gx, m.gz) > 8), on=("cobblestone", "andesite", "stone_bricks", "mossy_cobblestone", "bricks"), seed=6)
    d.drape(m, GROUND - 3, 4, .4, on=("dirt", "stone", "andesite", "tuff", "granite"))
    life(m)
    return finish(m)


def clock_tower(m, x, z):
    """Landmark: three arches below, stairs along the walls, a room with the clockwork, a belfry on top."""
    y = GROUND + 1
    stone = d.gradient(mix(("cobblestone", 2), ("mossy_stone_bricks", 1), ("stone_bricks", 2)), mix(("stone_bricks", 5), ("cracked_stone_bricks", 1), ("andesite", 1)), mix(("stone_bricks", 4), ("polished_andesite", 1)), y0=y, y1=y + 24)
    m.box(x - 7, y, z - 7, x + 7, y, z + 7, "stone_brick_slab")
    m.box(x - 6, y, z - 6, x + 6, y, z + 6, "stone_bricks")
    m.box(x - 4, y, z - 4, x + 4, y + 26, z + 4, stone, hollow=True)
    m.box(x - 3, y, z - 3, x + 3, y, z + 3, "polished_granite")
    for cx in (-1, 1):                                                        # buttresses that step back twice
        for cz in (-1, 1):
            for out, high in ((6, 6), (5, 25)):
                m.box(x + cx * 4, y, z + cz * out, x + cx * 5, y + high, z + cz * out, stone)
                m.box(x + cx * out, y, z + cz * 4, x + cx * out, y + high, z + cz * 5, stone)
            m.box(x + cx * 4, y, z + cz * 4, x + cx * 5, y + 26, z + cz * 5, "polished_andesite")
            for k in (4, 5):
                m.set(x + cx * k, y + 7, z + cz * 6, f"stone_brick_stairs[facing={'north' if cz > 0 else 'south'}]")
                m.set(x + cx * 6, y + 7, z + cz * k, f"stone_brick_stairs[facing={'west' if cx > 0 else 'east'}]")
    for look, (dx, dz) in DIRS.items():
        s = d.Side(m, x + dx * 4, y, z + dz * 4, look, {"g": "orange_stained_glass_pane"})
        if look != "west":
            s.fill(-1, 1, -1, 1, 4, 1, "air")
            s(0, 5, 0, "air")
            s(0, 5, 1, "air")
            for u, f in ((-1, "<"), (1, ">")):
                s(u, 5, 0, f"stone_brick_stairs[half=top,facing={f}]")
                s(u, 4, 1, "stone_brick_wall")
        else:
            s.fill(-1, 1, 1, 1, 1, 1, "stone_brick_stairs[facing=!]")
            s(0, 2, 1, "potted_orange_tulip")
        for u in (-2, -1, 0, 1, 2):
            s(u, 6, 1, "stone_brick_stairs[half=top,facing=!]")
            s(u, 7, 1, "stone_brick_slab")
            s(u, 14, 1, "stone_brick_stairs[half=top,facing=!]")
        for h in (9, 10, 11):
            s(0, h, 0, "{g}")
        for u in (-1, 1):
            s(u, 9, 1, "stone_brick_slab[type=top]")
            s(u, 11, 1, f"stone_brick_stairs[half=top,facing={'<' if u < 0 else '>'}]")
        s(0, 8, 1, "potted_red_tulip")
        s(0, 7, 1, "stone_bricks")
        for u in range(-3, 4):                                                # clock face
            for h in range(-3, 4):
                r = math.hypot(u, h)
                if r < 3.7:
                    s(u, 19 + h, 1, "dark_oak_planks" if r > 2.9 else "smooth_quartz")
                    s(u, 19 + h, 0, "stone_bricks")
        for u, h in ((0, 0), (0, 1), (0, 2), (1, 0)):
            s(u, 19 + h, 1, "black_concrete")
        for u, h in ((0, 3), (0, -3), (3, 0), (-3, 0)):
            s(u, 19 + h, 1, "gold_block")
        for u in range(-3, 4):
            s(u, 23, 1, "stone_brick_stairs[half=top,facing=!]")
            s(u, 24, 1, "stone_brick_slab")
    m.box(x - 6, y + 25, z - 6, x + 6, y + 25, z + 6, "dark_oak_planks")
    for u in range(-6, 7):
        for a, b, f in ((u, 6, "north"), (u, -6, "south"), (6, u, "west"), (-6, u, "east")):
            m.set(x + a, y + 24, z + b, f"dark_oak_stairs[half=top,facing={f}]", keep=True)
    m.box(x - 6, y + 26, z - 6, x + 6, y + 26, z + 6, "dark_oak_fence", hollow=True)
    m.box(x - 5, y + 26, z - 5, x + 5, y + 32, z + 5, "air")
    end = d.wall_stair(m, x, z, 3, y, y + 25, "dark_oak")
    m.marks["belfry"] = end
    m.box(x - 1, y + 17, z - 1, x + 2, y + 17, z + 2, "dark_oak_planks")            # clockwork on a gallery
    m.box(x - 2, y + 17, z - 2, x + 2, y + 17, z + 2, "dark_oak_slab[type=top]", keep=True)
    m.box(x, y + 18, z, x, y + 24, z, "iron_chain")
    for a, b, c in ((0, 0, "copper_block"), (1, 0, "iron_block"), (0, 1, "cut_copper"), (-1, 0, "gold_block")):
        m.set(x + a, y + 18, z + b, c)
    m.set(x, y + 19, z, "waxed_copper_bulb[lit=true]")
    m.set(x + 1, y + 19, z, "iron_trapdoor")
    for h in (8, 16):
        d.hang_lamp(m, x, y + h - 7, z, low=5, most=26) if h == 8 else m.set(x, y + 16, z, "lantern[hanging=true]")
    m.marks["clockwork"] = (x + 2, y + 18, z + 2)
    for cx in (-5, 5):
        for cz in (-5, 5):
            m.box(x + cx, y + 26, z + cz, x + cx, y + 31, z + cz, "stripped_dark_oak_log")
            m.set(x + cx, y + 26, z + cz, "polished_andesite")
            for q, f in (((cx - np.sign(cx), cz), "east" if cx > 0 else "west"), ((cx, cz - np.sign(cz)), "south" if cz > 0 else "north")):
                m.set(x + q[0], y + 31, z + q[1], f"dark_oak_stairs[half=top,facing={f}]")
    m.box(x - 5, y + 32, z - 5, x + 5, y + 32, z + 5, "dark_oak_planks")
    r = d.Roof(m, y + 32)
    r.hip(x - 7, z - 7, x + 7, z + 7, (1, 1, 2, 4, 4, 4, 6, 6)).build(mix(("deepslate_tile", 6), ("cobbled_deepslate", 1), size=1.2), "deepslate_tile")
    for look, (dx, dz) in DIRS.items():                                       # little dormers with lamps
        s = d.Side(m, x + dx * 5, y + 35, z + dz * 5, look)
        s(0, 0, 0, "dark_oak_planks")
        s(0, 1, 0, "ochre_froglight")
        s(0, 2, 0, "deepslate_tile_slab")
        for u, f in ((-1, ">"), (1, "<")):
            s(u, 1, 0, f"deepslate_tile_stairs[facing={f}]")
            s(u, 0, 0, "dark_oak_planks")
    peak = m.ground(x, z)
    m.set(x, peak, z, "gold_block")
    m.set(x, peak + 1, z, "lightning_rod")
    m.box(x - 1, y + 31, z, x + 1, y + 31, z, "dark_oak_log[axis=x]")
    m.set(x, y + 30, z, "bell[attachment=ceiling]")
    for sx, sz in ((-3, -3), (3, 3)):
        m.set(x + sx, y + 31, z + sz, "lantern[hanging=true]")
    for look, (dx, dz) in DIRS.items():
        if look != "west":
            s = d.Side(m, x + dx * 7, y, z + dz * 7, look)
            for u in range(-2, 3):
                s(u, 0, 0, "stone_brick_stairs[facing=!]")


def smithy(m):
    """Rowan's forge: a stone shop with an open yard, coal heap and tool racks."""
    s = d.style_of("stone", roof=mix(("deepslate_tile", 6), ("cobbled_deepslate", 1), size=1.2), wall=mix(("cobblestone", 2), ("stone_bricks", 3), ("andesite", 1), size=2), color="gray")
    d.place(m, d.house(3, 3, 1, s, profile="straight", door="wide", canopy=True, windows=("slit", "shutter"), rooms=("smithy",), sign=("Rowan", "Smith"), extras=("barrels", "wood"), height=5, seed=21), 35, 4, "west", y=53, name="smithy")
    for x in range(26, 31):
        for z in range(9, 14):
            if m.ground(x, z) == 53:
                m.set(x, 52, z, mix(("gravel", 2), ("cobblestone", 1), ("coarse_dirt", 1)))
                m.box(x, 53, z, x, 54, z, "air")
    for x, y, z, b in ((27, 53, 12, "coal_block"), (28, 53, 12, "coal_block"), (27, 54, 12, "coal_block"), (28, 53, 13, "raw_iron_block"), (30, 53, 11, "anvil[facing=north]"), (26, 53, 10, "water_cauldron[level=3]"), (30, 53, 13, "grindstone[face=floor]"), (29, 53, 9, "smithing_table")):
        m.set(x, y, z, b)
    d.cart(m, 25, -4, "north", "spruce", ["coal_block", "raw_iron_block", "coal_block", None, None])
    d.npc_spot(m, 27, 7, "west", "Rowan", "gray", y=53, role="Autumn smith", robe=0x8C3B1E, hold="iron_axe", skin="wide/sunny")


def watermill(m):
    d.place(m, d.house(2, 3, 2, d.style_of("harvest", wall=mix(("cobblestone", 3), ("stone_bricks", 1), ("andesite", 1), size=2), upper=mix(("spruce_planks", 4), ("stripped_spruce_wood", 1))), ridge="z", profile="steep", windows=("shutter", "slit"), rooms=("storage", "workshop"), extras=(), seed=31), -42, -7, "east", y=53, name="watermill")
    cx, cy, cz = -49, 53, -7                                                  # wheel in the stream, axle to the house
    m.box(cx, cy, cz, -47, cy, cz, "stripped_dark_oak_log[axis=x]")
    for q in range(32):
        a = q * math.pi / 16
        for r in (4, 3.2):
            m.set(cx, cy + math.sin(a) * r, cz + math.cos(a) * r, "dark_oak_planks" if r > 3.5 else "spruce_planks")
    for q in range(8):
        a = q * math.pi / 4
        for r in (1, 2, 3):
            m.set(cx, cy + math.sin(a) * r, cz + math.cos(a) * r, "stripped_spruce_log[axis=x]")
        for side in (-1, 1):
            m.set(cx + side, cy + math.sin(a) * 4.4, cz + math.cos(a) * 4.4, "dark_oak_slab", keep=True)
    m.set(cx, cy, cz, "dark_oak_log[axis=x]")
    d.bridge(m, (-46, 53, 3), (-57, 53, 2), 3, 1.2, "spruce_planks", "spruce_slab", "spruce_fence")
    d.crates(m, -37, 1, "east", ("hay_block", "barrel[facing=@]", "composter[level=8]", "barrel[facing=up]"))


def windmill(m, x, z):
    s = d.style_of("harvest", base=mix(("cobblestone", 2), ("stone_bricks", 2), ("andesite", 1)), wall=d.bands(("white_terracotta", 5), ("stripped_dark_oak_wood", 1), y0=3), roof="dark_oak", trim="spruce")
    d.place(m, d.tower(6, 3, s, rooms=("storage", "guard", "storage"), taper=.04, height=5, seed=3), x, z, "south", y=64, name="windmill", rail="cobblestone_wall")
    hub = (x, 78, z + 6)
    m.box(x, 78, z + 5, x, 78, z + 7, "stripped_dark_oak_log[axis=z]")
    for q in range(4):
        a = math.pi / 4 + q * math.pi / 2 + .22
        ux, uy = math.cos(a), math.sin(a)
        for k in np.arange(1, 13.5, .5):
            m.set(hub[0] + ux * k, hub[1] + uy * k, z + 8, "dark_oak_wood")
            if k > 3:
                for w in (1, 2, 3):
                    lattice = round(k * 2) % 6 == 0 or w == 3
                    m.set(hub[0] + ux * k - uy * w, hub[1] + uy * k + ux * w, z + 8, "spruce_planks" if lattice else "white_wool")
    m.set(hub[0], hub[1], z + 9, "gold_block")
    m.set(hub[0], hub[1], z + 8, "dark_oak_log[axis=z]")
    d.hay_stack(m, x - 8, z + 7)
    d.crates(m, x + 7, z + 6, "south", ("barrel[facing=up]", "hay_block", "composter[level=8]", "barrel[facing=@]"))


def fields(m, x, z):
    """Pumpkins, wheat, beetroot and a scarecrow, fenced, with sealed water channels."""
    y = GROUND
    for px in range(-10, 11):
        for pz in range(-8, 9):
            X, Z = x + px, z + pz
            if m.ground(X, Z) < 1:
                continue
            m.box(X, y + 1, Z, X, y + 6, Z, "air")
            m.box(X, y - 3, Z, X, y, Z, "dirt")
            if abs(px) == 10 or abs(pz) == 8:
                m.set(X, y, Z, "grass_block")
                m.set(X, y + 1, Z, "spruce_fence" if not (px == 10 and abs(pz + 4) < 1) else "spruce_fence_gate[facing=east]")
            elif pz % 5 == 0 and abs(px) < 9:
                m.set(X, y, Z, "water" if abs(px) < 8 else "stripped_spruce_log[axis=x]")
            elif px in (-2, 4) or abs(px) == 9:
                m.set(X, y, Z, "dirt_path")
            else:
                m.set(X, y, Z, "farmland[moisture=7]")
                u = rand(px, pz, seed=5)
                crop = ("wheat[age=7]" if u < .85 else "wheat[age=5]") if px < -2 else ("pumpkin" if u < .26 else "pumpkin_stem[age=7]" if u < .6 else "air") if px > 4 else ("beetroots[age=3]" if u < .8 else "carrots[age=7]")
                if crop == "pumpkin":
                    m.set(X, y, Z, "dirt")
                m.set(X, y + 1, Z, crop)
    X, Z = x + 4, z + 2                                                       # scarecrow
    m.box(X, y + 1, Z, X, y + 2, Z, "spruce_fence")
    m.set(X, y + 3, Z, "hay_block")
    for s in (-1, 1):
        m.set(X + s, y + 3, Z, "spruce_fence")
    m.set(X, y + 4, Z, "carved_pumpkin[facing=east]")
    for a, b in ((-10, -8), (10, -8), (-10, 8), (10, 8)):
        if m.ground(x + a, z + b) > 0:
            m.set(x + a, y + 2, z + b, "lantern")
    d.cart(m, x + 14, z - 1, "south", "spruce", ["pumpkin", "hay_block", "carved_pumpkin[facing=@]", "hay_block", "melon"])
    m.marks["fields"] = (x + 12, m.ground(x + 12, z - 4), z - 4)


def orchard(m):
    """Apple trees in rows with a ladder, baskets and a picnic cloth."""
    leaf = mix(("oak_leaves", 8), ("red_wool", .5), ("azalea_leaves", 1), size=1.2)
    d.grove(m, [(-17, 40), (-24, 40), (-24, 47), (-31, 41), (-17, 49), (-31, 48)], lambda m, x, y, z, i: d.grand_tree(m, x, y, z, "oak", .5 + .04 * i, leaves=leaf, seed=i), 1)
    d.picnic(m, -21, 44, "south", "oak")
    for x, z in ((-20, 40), (-27, 44)):
        d.crates(m, x, z, "south", ("composter[level=8]", "barrel[facing=up]", "composter[level=6]", "barrel[facing=@]"))
    d.beehives(m, -28, 52, "north", 3, "oak")
    m.marks["afk/orchard"] = (-21, m.ground(-21, 46), 46)
    m.marks["orchard"] = (-21, m.ground(-21, 47), 47)


def graveyard(m):
    """Low wall, old stones, a chapel ruin whose stair leads to a lit crypt."""
    x0, z0, x1, z1 = 17, -55, 31, -43
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            g = m.ground(x, z)
            if g < 1:
                continue
            rim = x in (x0, x1) or z in (z0, z1)
            if rim and not (z == z1 and abs(x - 22) < 2) and rand(x, z) < .88:
                m.set(x, g, z, "mossy_stone_brick_wall" if rand(x, z, seed=2) < .5 else "stone_brick_wall")
            elif not rim and rand(x, z, seed=3) < .3:
                m.set(x, g - 1, z, "podzol")
    for i, (x, z) in enumerate(((19, -46), (19, -49), (19, -52), (24, -46), (29, -46), (29, -49), (29, -52))):
        g = m.ground(x, z)
        if g < 1:
            continue
        m.set(x, g, z, ("stone_brick_wall", "chiseled_stone_bricks", "mossy_stone_brick_stairs[facing=north]", "stone_brick_slab[type=double]")[i % 4])
        if m.ground(x, z + 1) > 0:
            m.set(x, m.ground(x, z + 1) - 1, z + 1, "coarse_dirt")
            m.set(x, m.ground(x, z + 1), z + 1, ("red_tulip", "candle[candles=2,lit=true]", "wither_rose", "leaf_litter[segment_amount=4]")[i % 4])
    # crypt
    y = m.ground(24, -50)
    m.box(20, y - 7, -54, 28, y - 2, -48, mix(("stone_bricks", 3), ("mossy_stone_bricks", 2), ("cracked_stone_bricks", 1)))
    m.box(21, y - 6, -53, 27, y - 3, -49, "air")
    for k in range(6):                                                        # stair down from the ruin's door
        X = 30 - k
        for z in (-51, -50):
            m.box(X, y - k, z, X, y + 2 - k, z, "air") if k else m.box(X, y, z, X, y + 2, z, "air")
            m.set(X, y - 1 - k, z, "stone_brick_stairs[facing=east]")
            m.box(X, y - 3 - k, z, X, y - 2 - k, z, "stone_bricks")
        for z in (-52, -49):
            m.box(X, y - 1 - k, z, X, y - 1, z, "mossy_stone_bricks") if k else None
    m.box(24, y - 5, -51, 25, y - 4, -50, "air")
    for z in (-52, -49):                                                      # ruined porch around the stair
        for x in (26, 28, 31):
            for h in range(2 + int(rand(x, z) * 3)):
                m.set(x, y + h, z, "mossy_stone_bricks" if h % 2 else "stone_bricks")
    for x, h, z, b in ((21, 0, -51, "chest[facing=east]"), (21, 0, -53, "bookshelf"), (21, 0, -52, "lectern[facing=east,has_book=true]"), (21, 0, -49, "decorated_pot"), (23, 0, -53, "polished_andesite"), (24, 0, -53, "polished_andesite"), (23, 1, -53, "white_candle[candles=4,lit=true]"), (26, 0, -53, "red_candle[candles=3,lit=true]"), (22, 0, -49, "cobweb"), (27, 3, -53, "cobweb")):
        m.set(x, y - 6 + h, z, b, data=book_data("Not Haunted", "The Mayor", "There is no ghost. I have asked it several times.", "It says the third bell stroke at sunset opens nothing at all, and to please stop bringing pumpkins.") if b.startswith("lectern") else None)
    d.hang_lamp(m, 24, y - 6, -51, "soul_lantern", low=2)
    d.grand_tree(m, 27, m.ground(27, -54), -54, "maple", .55, leaves=foliage("gold"), seed=4) if m.ground(27, -54) > 0 else None
    m.marks["secret/crypt"] = (23, y - 6, -51)


def portals(m):
    """Overgrown stone gates in a clearing."""
    y = GROUND + 1
    for x in range(9, 36):
        for z in range(38, 54):
            r = np.hypot((x - 22) / 12, (z - 46) / 6.6) + value_noise(x / 3, z / 3, seed=3) * .12
            if r < 1 and m.ground(x, z) > 0:
                m.box(x, y, z, x, y + 3, z, "air")
                m.set(x, GROUND, z, mix(("mossy_cobblestone", 2), ("stone_bricks", 2), ("mossy_stone_bricks", 2), ("grass_block", 1), size=2))
    old = mix(("stone_bricks", 3), ("mossy_stone_bricks", 2), ("cracked_stone_bricks", 1), ("mossy_cobblestone", 1), size=1.6)
    for x, z, look, glow, text in ((17, 51, "north", "orange", "Survival"), (27, 51, "north", "yellow", "Skyblock"), (34, 44, "west", "red", "Dungeons")):
        d.portal_gate(m, x, z, look, "ruin", old, "mossy_stone_brick", glow, text, y=y)
    d.statue(m, 22, 45, "north", "polished_andesite", ("mossy_cobblestone_wall", "chiseled_stone_bricks", "jack_o_lantern[facing=@]"), ("To the first", "to walk", "through"), y=y)
    d.signpost(m, 13, 47, "west", ("Portals", ">Village", "<Barn"), "spruce")


def gate(m, x, z):
    """Village gate with a small walkway roof and harvest garlands."""
    stone = mix(("stone_bricks", 3), ("cobblestone", 1), ("mossy_stone_bricks", 1), size=2)
    for s in (-6, 6):
        g = m.ground(x + s, z)
        m.box(x + s - 1, g - 3, z - 1, x + s + 1, g + 6, z + 1, stone)
        for look, (dx, dz) in DIRS.items():
            f = d.Side(m, x + s + dx * 2, g, z + dz * 2, look)
            for u in (-1, 0, 1):
                f(u, 0, 0, "stone_brick_stairs[facing=!]")
                f(u, 6, 0, "stone_brick_stairs[half=top,facing=!]")
        d.Roof(m, g + 7).hip(x + s - 2, z - 2, x + s + 2, z + 2, "steep").build("dark_oak", "spruce")
        m.set(x + s, g + 3, z + 2, "lantern[hanging=true]")
        m.set(x + s, g + 4, z + 2, "dark_oak_trapdoor[half=bottom,facing=south]")
        m.set(x + s, g + 3, z - 2, "orange_wall_banner[facing=north]", data=banner_data(("stripe_bottom", "red"), ("rhombus", "yellow")))
    g = m.ground(x, z)
    m.box(x - 4, g + 5, z - 1, x + 4, g + 5, z + 1, "stripped_dark_oak_log[axis=x]")
    d.Roof(m, g + 6).gable(x - 4, z - 2, x + 4, z + 2, "x", "straight").build("dark_oak", "spruce")
    for k in range(-3, 4):
        m.set(x + k, g + 4, z + 1, ("oak_leaves", "orange_wool", "oak_leaves", "hay_block", "oak_leaves", "red_wool", "oak_leaves")[k + 3])
    for s, f in ((-4, "west"), (4, "east")):
        m.set(x + s, g + 4, z, f"dark_oak_stairs[half=top,facing={f}]")
    m.set(x, g + 4, z, "lantern[hanging=true]")


def patch(m, x, z, i):
    """Wild pumpkins between leaves."""
    for k in range(4):
        a = k * 1.7 + i
        px, pz = round(x + math.cos(a) * (1 + k * .7)), round(z + math.sin(a) * (1 + k * .7))
        y = m.ground(px, pz)
        if y > 0 and m.get(px, y, pz) in ("air",) or y > 0 and "grass" in m.get(px, y, pz):
            m.set(px, y, pz, ("pumpkin", "carved_pumpkin[facing=south]", "pumpkin", "jack_o_lantern[facing=west]")[k])


def stump(m, x, z, i):
    """Felled tree with an axe mark, mushrooms and a log to sit on."""
    y = m.ground(x, z)
    m.set(x, y, z, "dark_oak_log")
    m.set(x, y + 1, z, ("red_mushroom", "brown_mushroom", "moss_carpet")[i % 3])
    for k in range(2, 6):
        g = m.ground(x + k, z + 1)
        if abs(g - y) < 2 and g > 0:
            m.set(x + k, g, z + 1, "dark_oak_log[axis=x]" if k % 3 else "stripped_dark_oak_log[axis=x]")
    for dx, dz in ((1, 0), (0, 1), (-1, 0)):
        g = m.ground(x + dx, z + dz)
        if g == y:
            m.set(x + dx, g, z + dz, ("brown_mushroom", "fern", "leaf_litter[segment_amount=4]")[(dx + 1 + i) % 3])


def life(m):
    for x, y, z, what, yaw in ((30.5, 54, 11.5, "iron_sword", 30), (29.5, 54, 9.5, "iron_ingot", 70), (27.5, 55, 12.5, "iron_pickaxe", 200)):
        d.item(m, x, y, z, what, yaw)
    for x, z, kind, yaw, tags in ((-24, 33, "chicken", 60, {}), (-27, 30, "chicken", 200, {}), (39, 24, "cow", 100, {}), (35, 37, "sheep", 40, {"Color": d.Byte(1)}), (33, 24, "horse", 300, {"Variant": 3}), (-9, 27, "fox", 220, {"Sitting": d.Byte(1)}), (8, -9, "cat", 40, {"variant": "minecraft:red", "Sitting": d.Byte(1)}), (-33, -14, "rabbit", 0, {})):
        d.creature(m, x + .5, m.ground(x, z, GROUND + 5 if abs(z) < 50 and z > -25 else None), z + .5, kind, yaw, **tags)
