"""More landmarks, things and trees for the map a new project starts with. mckit_map_starter.py joins them into map/spawn.py.

Every text is Python that lands in the user's file: it may use m, G, LAND, PLAN, c, d, p, scenes, np and mix, and nothing of the
modules that start with mckit. Landmarks stand on a level circle of radius 12 round x, z; their front is south.
"""
from __future__ import annotations

LANDMARKS = {
    "mushroom": '''    """A toadstool as large as a house: a room in the stem, a lamp under the cap, two small ones beside it."""
    for dx, dz, high, r in ((-9, 5, 7, 4), (9, 4, 9, 5), (0, 0, 15, 11)):
        toadstool(m, x + dx, G + 1, z + dz, high, r, ("brown" if dx < 0 else "red"), seed=dx + 20)
    m.disc(x, G + 1, z, 3.4, "air", height=6), m.disc(x, G, z, 3.4, "spruce_planks"), m.disc(x, G + 7, z, 3.4, "spruce_planks")
    m.box(x - 1, G + 1, z + 3, x + 1, G + 3, z + 6, "air")                  # the door
    m.box(x - 1, G, z + 3, x + 1, G, z + 6, "spruce_planks")
    for dx in (-2, 2):
        m.set(x + dx, G + 2, z + 6, "lantern"), m.set(x + dx, G + 1, z + 6, "spruce_fence")
        m.set(x + dx, G + 6, z, "lantern[hanging=true]")
    d.crate_stand(m, x, z - 1, "south", label="Treasure", y=G + 1)
''',
    "cake": '''    """A birthday cake of four tiers with burning candles, and lollipops round it."""
    for tier, (r, body, cream) in enumerate(((10, "pink_terracotta", "white_concrete"), (8, "white_concrete", "pink_concrete"), (5.6, "pink_concrete", "white_concrete"), (3.2, "white_concrete", "magenta_concrete"))):
        y = G + 1 + tier * 5
        m.disc(x, y, z, r, body, height=5)
        m.disc(x, y + 4, z, r + .5, cream)
        for k in range(int(r * 6.3)):                                       # icing that runs down the side
            a = k / r
            for h in range(1 + (k * 7 + tier) % 3):
                m.set(round(x + np.cos(a) * r), y + 3 - h, round(z + np.sin(a) * r), cream)
        for k in range(6 + 2 * (3 - tier)):                                 # cherries on the edge
            a = k * 6.283 / (6 + 2 * (3 - tier))
            m.set(round(x + np.cos(a) * (r - .8)), y + 5, round(z + np.sin(a) * (r - .8)), "red_concrete" if k % 2 else "shroomlight")
    for dx, dz, colour in ((-1, 0, "light_blue"), (1, 0, "yellow"), (0, -1, "lime"), (0, 1, "magenta")):
        m.box(x + dx, G + 21, z + dz, x + dx, G + 24, z + dz, colour + "_concrete"), m.set(x + dx, G + 25, z + dz, "shroomlight")
    for dx, dz, high, colour in ((-11, 7, 9, "red"), (11, 7, 11, "light_blue"), (-10, -8, 12, "lime"), (10, -8, 10, "orange")):
        lollipop(m, x + dx, G + 1, z + dz, high, colour)
''',
    "longhouse": '''    """The hall of the chieftain: a long steep roof with dragon heads, shields along the wall, fires in front."""
    hall = d.house(5, 3, 1, "nordic", roof="gable", profile="steep", rooms=("dining",), height=5, extras=("wood", "barrels"), seed=4)
    d.place(m, hall, x, z, "south", y=G + 1, name="longhouse")
    m.set(x, G + 1, z, m.get(x, G + 1, z))
    ridge = max(y for y in range(G + 6, G + 26) if m.get(x, y, z) != "air")
    for side in (-1, 1):                                                    # a dragon looks out from both ends of the ridge
        end = next(x + side * k for k in range(16, 0, -1) if m.get(x + side * k, ridge, z) != "air")
        neck = [(end - side, ridge, z), (end + side * 2, ridge + 1, z), (end + side * 3, ridge + 4, z), (end + side * 5, ridge + 5, z)]
        m.tube(neck, (1.0, .7), "stripped_dark_oak_wood")
        m.set(end + side * 6, ridge + 5, z, "stripped_dark_oak_wood"), m.set(end + side * 4, ridge + 6, z, "gold_block")
    for i, dx in enumerate((-8, -5, 5, 8)):                                 # round shields: a boss in a ring of colour
        front = next((z + k for k in range(12, 0, -1) if "air" != m.get(x + dx, G + 3, z + k)), z + 6) + 1
        for u in (-1, 0, 1):
            for h in (-1, 0, 1):
                m.set(x + dx + u, G + 3 + h, front, f"{LAND['wool'][i % 2]}_wool" if u or h else "gold_block")
    for dx in (-6, 6):
        d.campfire_ring(m, x + dx, z + 11, radius=2, y=G + 1)
''',
    "saloon": '''    """Saloon with a false front taller than the house, a porch with a balcony, and the water tower beside it."""
    hall = d.house(4, 3, 2, "western", roof="flat", balcony=True, chimney=False, rooms=("tavern", "bunks"), sign="SALOON", extras=("barrels", "bench"), seed=6)
    d.place(m, hall, x - 2, z, "south", y=G + 1, name="saloon")
    front = next(z + k for k in range(12, 0, -1) if m.get(x - 2, G + 9, z + k) != "air" or m.get(x - 6, G + 7, z + k) != "air")
    for u in range(-9, 10):                                                 # the false front, stepped
        for h in range(10, 17 - (abs(u) > 3) - 2 * (abs(u) > 6)):
            m.set(x - 2 + u, G + h, front, "stripped_spruce_wood" if h % 6 == 4 or abs(u) == 9 else "spruce_planks" if (h + u) % 7 else "oak_planks")
    for u in range(-5, 6):
        m.set(x - 2 + u, G + 13, front + 1, "stripped_birch_wood" if abs(u) < 5 else "shroomlight")
    for dx in (-1, 1):                                                      # water tower
        for dz in (-1, 1):
            m.box(x + 10 + dx * 2, G + 1, z - 5 + dz * 2, x + 10 + dx * 2, G + 9, z - 5 + dz * 2, "spruce_fence")
    m.disc(x + 10, G + 10, z - 5, 3.4, "spruce_planks"), m.disc(x + 10, G + 11, z - 5, 3.4, "stripped_spruce_wood", height=5)
    m.disc(x + 10, G + 13, z - 5, 3.4, "iron_block", ring=1)
    d.Roof(m, G + 16).cone(x + 10, z - 5, 4).build("dark_oak", "spruce")
''',
    "covered bridge": '''    """Covered bridge over a lotus pond, as in an old trading town: red posts, a curved tile roof, a small shrine room."""
    d.pond(m, x, z, 12, 9, depth=3, level=G, seed=4)
    for u in range(-13, 14):
        rise = round(2.2 * (1 - (u / 13) ** 2))
        for v in range(-2, 3):
            block = "dark_oak_planks" if abs(v) < 2 else "stripped_dark_oak_log[axis=x]"
            m.set(x + u, G + rise, z + v, block)
            m.box(x + u, G + 1, z + v, x + u, G + rise + (4 if abs(u) <= 11 else 1) + 1, z + v, "air", only={"lily_pad"})
        if abs(u) in (0, 4, 8, 11):
            for v in (-2, 2):
                m.box(x + u, G - 3, z + v, x + u, G + rise, z + v, "stone_bricks")
                m.box(x + u, G + rise + 1, z + v, x + u, G + 6, z + v, "stripped_mangrove_log")
        elif abs(u) < 11:
            for v in (-2, 2):
                m.set(x + u, G + rise + 1, z + v, "mangrove_fence")
        if abs(u) == 6:
            m.set(x + u, G + 6, z, "ochre_froglight")
    d.Roof(m, G + 7).gable(x - 13, z - 4, x + 13, z + 4, "x").gable(x - 5, z - 5, x + 5, z + 5, "x", lift=2).build("brick", "dark_oak", "dark_oak_planks", lambda px, pz: abs(px - x) < 12 and abs(pz - z) < 3, curl=True)
    for dx in range(-5, 6):                                                 # the shrine room above the middle, so that the bridge is seen from afar
        for dz in range(-3, 4):
            m.set(x + dx, G + 12, z + dz, "dark_oak_planks")
            if abs(dx) == 5 or abs(dz) == 3:
                m.box(x + dx, G + 13, z + dz, x + dx, G + 16, z + dz, "stripped_mangrove_log" if abs(dx) in (1, 5) else "yellow_stained_glass" if abs(dx) % 2 else "ochre_froglight")
    d.Roof(m, G + 16).hip(x - 7, z - 5, x + 7, z + 5).build("brick", "dark_oak", "dark_oak_planks", lambda px, pz: abs(px - x) < 5 and abs(pz - z) < 3, curl=True)
    for u in (-9, -3, 3, 9):
        paper_lantern(m, x + u, G + 5, z + 5, ("red", "yellow", "orange", "magenta")[(u + 9) // 6])
''',
    "sky gate": '''    """A ring of light between two wings on a stair of white stone."""
    for step in range(4):
        m.disc(x, G + 1 + step, z, 11 - 2 * step, "smooth_quartz" if step % 2 else "quartz_bricks")
    for a in np.arange(0, 6.283, .03):
        for r, block in ((6.4, "gold_block"), (7.4, "quartz_block"), (8.2, "quartz_block")):
            for dz in (0, 1):
                m.set(round(x + np.cos(a) * r), round(G + 12 + np.sin(a) * r), z + dz, block)
    zs = [(u, h) for u in range(-6, 7) for h in range(-6, 7) if u * u + h * h < 34]
    for u, h in zs:                                                         # the light inside, brighter to the middle
        m.set(x + u, G + 12 + h, z, "sea_lantern" if u * u + h * h < 5 else "light_blue_stained_glass" if (u + h) % 2 else "white_stained_glass")
    for side in (-1, 1):                                                    # wings: feathers in three rows, longer to the outside
        for k in range(11):
            root = (x + side * (7 + k * .5), G + 12 + k * .7, z + 1)
            tip = (x + side * (11 + k * 1.05), G + 7 + k * 1.75, z - 1)
            m.tube([root, ((root[0] + tip[0]) / 2, (root[1] + tip[1]) / 2 + 2, z), tip], (1.1, .5), "quartz_block" if k % 3 else "smooth_quartz")
            m.set(round(tip[0]), round(tip[1]), round(tip[2]), "gold_block")
    for dx in (-8, 8):
        m.set(x + dx, G + 2, z + 6, "sea_lantern"), m.set(x + dx, G + 3, z + 6, "gold_block")
''',
    "holiday tree": '''    """The tree in the middle of the holiday market: garlands, a star, presents under the boughs."""
    top = d.fir(m, x, G + 1, z, 3.0, snow=.25, lights=("shroomlight", "red_concrete", "gold_block", "sea_lantern"), seed=2)
    top = max(y for y in range(G + 10, m.h) if m.get(x, y, z) != "air")
    for u, h in ((0, 1), (0, 2), (0, 3), (0, 4), (0, 5), (-1, 3), (1, 3), (-2, 3), (2, 3), (-1, 2), (1, 2), (-1, 1), (1, 1)):
        m.set(x + u, top + h, z, "gold_block" if (u, h) != (0, 3) else "ochre_froglight")
    for i in range(16):
        a = i * 2.4
        px, pz, big = round(x + np.cos(a) * (9 + i % 3)), round(z + np.sin(a) * (9 + i % 3)), i % 3 == 0
        y = m.ground(px, pz, G + 6)
        paper, ribbon = (("red", "white"), ("lime", "red"), ("light_blue", "yellow"), ("white", "red"))[i % 4]
        m.box(px, y, pz, px + big, y + big, pz + big, paper + "_wool")
        m.set(px, y + big + 1, pz, ribbon + "_carpet")
''',
    "asylum": '''    """A hospital that was left in a hurry: two floors, a broken roof, boarded windows, one light that still burns."""
    d.place(m, d.house(5, 3, 2, "clinic", roof="hip", chimney=False, canopy=False, windows=("plain", "plain"), rooms=("bunks", "study"), extras=("ivy",), seed=8), x, z, "south", y=G + 1, name="asylum")
    c.ruin(m, x - 13, G + 7, z - 10, x + 13, G + 30, z + 10, amount=0.33, seed=5)
    for name in [n for n in m.marks if n.startswith("asylum/")]:
        del m.marks[name]                                                  # nobody promises that these rooms can still be reached
    for y in range(G + 2, G + 32):                                         # plants, lamps and pictures that lost their hold
        for px in range(x - 13, x + 14):
            for pz in range(z - 10, z + 11):
                name, below, above = m.name(px, y, pz), m.name(px, y - 1, pz), m.name(px, y + 1, pz)
                if "lantern" in name and "air" in (below, above) and above != "iron_chain" or name in ("fern", "short_grass", "bush", "moss_carpet", "dead_bush") and y > G + 2:
                    m.set(px, y, pz, "air")
    for i, (dx, dz) in enumerate(((-11, 9), (-8, 10), (-5, 11), (5, 11), (8, 10), (11, 9))):       # a fence with gaps, stretchers and boxes
        m.box(x + dx, G + 1, z + dz, x + dx + 1, G + 1 + i % 2, z + dz, "iron_bars")
    for dx, dz in ((-7, 8), (6, 9)):
        m.set(x + dx, G + 1, z + dz, "white_wool"), m.set(x + dx + 1, G + 1, z + dz, "white_carpet"), m.set(x + dx - 1, G + 1, z + dz, "redstone_lamp")
    m.set(x + 3, G + 4, z + 8, "soul_lantern"), m.box(x + 3, G + 1, z + 8, x + 3, G + 3, z + 8, "iron_bars")
''',
}

# Functions a file needs when its landmark, trees or extras call them.
HELPERS = {
    "toadstool": '''
def toadstool(m, x, y, z, high, r, colour="red", seed=0):
    """Mushroom with a round cap: thick stem, spots, and light from below."""
    m.tube([(x, y - 2, z), (x, y + high, z)], (max(1, r * .45), max(.8, r * .36)), "mushroom_stem")
    for px in range(int(x - r - 1), int(x + r + 2)):
        for pz in range(int(z - r - 1), int(z + r + 2)):
            out = np.hypot(px - x, pz - z) / (r + .3)
            if out < 1:
                crown = y + high + round(r * .62 * np.sqrt(1 - out ** 2))
                rim = y + high - (1 if out > .72 else 0) - (1 if out > .88 else 0)
                spot = colour == "red" and np.sin(px * 1.15 + seed) * np.cos(pz * 1.05 + seed * 2) > .62 and out < .93
                m.box(px, rim, pz, px, crown, pz, "white_wool" if spot else colour + "_mushroom_block")
                if .3 < out < .62 and (px + pz) % 3 == 0:
                    m.set(px, rim - 1, pz, "shroomlight")

''',
    "lollipop": '''
def lollipop(m, x, y, z, high, colour="red"):
    """A round sweet with a spiral on a white stick."""
    r = 2.6 + high * .1
    m.box(x, y - 2, z, x, y + high, z, "white_concrete")
    for u in range(-5, 6):
        for h in range(-5, 6):
            out = np.hypot(u, h)
            if out <= r:
                turn = (np.arctan2(h, u) / 6.283 + out / 3.2) % .5
                m.box(x + u, round(y + high + r) + h, z, x + u, round(y + high + r) + h, z + 1, (colour if turn < .25 else "white") + "_concrete")

''',
    "saguaro": '''
def saguaro(m, x, y, z, high, seed=0):
    """Desert cactus with two arms."""
    m.box(x, y - 1, z, x, y + high, z, "green_terracotta")
    for side in (-1, 1):
        at = y + 2 + (seed + side) % 3
        m.box(x + side, at, z, x + side * 2, at, z, "green_terracotta"), m.box(x + side * 2, at, z, x + side * 2, at + 2 + seed % 2, z, "green_terracotta")

''',
    "paper_lantern": '''
def paper_lantern(m, x, y, z, colour):
    """Large silk lantern on a chain below whatever is above it: colour outside, light inside."""
    m.set(x, y, z, "shroomlight" if colour in ("red", "orange") else "ochre_froglight" if colour == "yellow" else "pearlescent_froglight")
    for u, v in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        m.set(x + u, y, z + v, colour + "_stained_glass")
    m.set(x, y - 1, z, colour + "_wool"), m.set(x, y + 1, z, colour + "_wool")
    for h in range(2, 9):
        if m.get(x, y + h, z) != "air":
            break
    else:
        return
    m.box(x, y + 2, z, x, y + h - 1, z, "iron_chain[axis=y]")

''',
}

# One tree of each kind. x, y, z and i are its place and number, size goes from .5 (garden) to 1.75 (giant).
TREES = {"lollipop": 'lollipop(m, x, y, z, round(3 + size * 6) + i % 3, ("red", "light_blue", "lime", "orange", "magenta")[i % 5])',
         "toadstool": 'toadstool(m, x, y, z, round(3 + size * 7), 2.2 + size * 3.2, ("red", "red", "brown")[i % 3], seed=i)',
         "saguaro": "saguaro(m, x, y, z, round(3 + size * 4), seed=i)",
         "rock": 'd.spire(m, x, y, z, 5 + round(size * 9), 1.6 + size, mix((LAND["rock"][0], 4), ("magma_block", 1)))',
         "fir": 'd.any_tree(m, x, y, z, LAND["tree"], size, snow=.6 if LAND["top"] == "snow_block" else 0, seed=i)'}

# Things on the map that are not buildings. ROOFED runs after the trees, over everything that stands; AIR widens the map for it.
# PLACE is a zone of its own (the arguments of map_plan.add_place), and YARD what stands there, built before the trees.
FEATURES = {
    "railway": {"PLACE": ("railway", "free", 27, 6), "YARD": '''    q = PLAN.zone("railway")                                                  # track, train and platform
    scenes.station(m, q.x, G + q.level + 1, q.z, q.rx, q.rz, PLAN.route("way to the railway").points[0][:2], LAND["wool"][0] if LAND["wool"][0] != "white" else "red", LAND["wood"], LAND["trim"])
'''},
    "rice fields": {"PLACE": ("rice fields", "field", 17, 12)},
    "food stalls": {"PLACE": ("food court", "free", 11, 9), "YARD": '''    q = PLAN.zone("food court")                                              # street kitchens with low tables
    scenes.food_court(m, q.x, G + q.level + 1, q.z, q.rx, q.rz, LAND["wool"], LAND["wood"])
'''},
    "lanterns": {"ROOFED": '''    wide = [[v[:2] for v in r.points] for r in PLAN.routes if r.kind == "road" and r.width >= 5]     # silk lanterns over the wide roads
    for i, (x, z, look) in enumerate(v for points in wide for v in d.beside(points, 8, 0, start=4)):
        if look in ("north", "south") or site.near[z - m.z0, x - m.x0] > 1:
            continue                                                         # only over roads that run north and south
        y, half = p.plan_feet(site, m, x, z) + 9, 5
        while half < 9 and (site.road[z - m.z0, x + half - m.x0] < .5 or m.get(x + half, y - 5, z) != "air" or m.get(x - half, y - 5, z) != "air"):
            half += 1                                                        # the posts stand beside the road and outside the eaves
        if all(m.get(x + side, h, z) == "air" for side in (-half, half) for h in range(p.plan_feet(site, m, x + side, z) + 1, y)):
            for side in (-half, half):
                m.box(x + side, p.plan_feet(site, m, x + side, z), z, x + side, y, z, LAND["wood"] + "_fence")
            m.box(x - half, y, z, x + half, y, z, LAND["wood"] + "_fence", keep=True)
            for k, u in enumerate((-half + 1, half - 1)):                    # the middle stays open: players see the landmark
                paper_lantern(m, x + u, y - 2 - (i + k) % 2, z, ("red", "yellow", "orange", "magenta", "light_blue")[(i * 2 + k) % 5])
'''},
    "floating rocks": {"AIR": 14, "ROOFED": '''    outside = (site.edge < -6) & (abs(m.gx) < m.w / 2 - 6) & (abs(m.gz) < m.d / 2 - 6) & (site.sight > 16)
    for i, (z, x) in enumerate(np.argwhere(outside)[np.argsort(np.random.default_rng(PLAN.seed).random(outside.sum()))][:60:6].tolist()):
        x, z, y, r = x + m.x0, z + m.z0, G + 6 + (i * 11) % 30, 2.8 + i % 3      # rocks that hang in the air round the island
        d.islet(m, x, y, z, r, top=LAND["top"], soil=LAND["soil"], rock=d.strata(*zip(LAND["rock"], (5, 3, 2))), depth=r * 2.6, seed=i)
        if i % 2:
            d.grand_tree(m, x, y + 1, z, LAND.get("tree") if LAND.get("tree") in d.SPECIES else "cherry", .5, seed=i)
        else:
            d.lamp_post(m, x, z, "south", "shrine", y=y + 1)
'''},
    "clouds": {"AIR": 14, "ROOFED": '''    rim = (site.edge < -2) & (site.edge > -11) & (abs(m.gx) < m.w / 2 - 6) & (abs(m.gz) < m.d / 2 - 6)
    for i, (z, x) in enumerate(np.argwhere(rim)[np.argsort(np.random.default_rng(PLAN.seed).random(rim.sum()))][:44].tolist()):
        y = G + 34 + i % 9 if i % 7 == 0 and site.sight[z, x] > 14 else G - 15 - i % 8     # banks of cloud under the rim, and a few above
        turn = i * 2.4
        for k in range(4):
            m.blob(x + m.x0 + (k - 1.5) * 3.4 * np.sin(turn), y + (k % 2), z + m.z0 - (k - 1.5) * 3.4 * np.cos(turn), 4.4 - abs(k - 1.5) * .7, 2.2, 3.8, "white_wool" if k % 2 else "snow_block", keep=True, seed=i + k)
'''},
}
# What stands in the yard of the layout "village".
VILLAGE = '''    for x, z, look in PLAN.spots.get("tree", []):                            # the yard under the old tree
        scenes.old_tree(m, x, p.plan_feet(site, m, x, z), z, 1.8, LAND.get("tree") if LAND.get("tree") in d.SPECIES else "oak", seed=PLAN.seed)
    for x, z, look in PLAN.spots.get("well", []):
        d.well(m, x, z, look, y=p.plan_feet(site, m, x, z))
    for i, (x, z, look) in enumerate(PLAN.spots.get("table", [])):
        scenes.low_table(m, x, z, y=p.plan_feet(site, m, x, z), seed=i)
'''

BOATS_AT = "((-9, 24), (-14, 14), (-10, 5), (9, 7), (15, 14), (9, 22), (19, 26), (-19, 27), (-20, 18), (12, 33), (-11, 34), (21, 9))"
# Instead of the ship of a harbour: a market on boats. It lies in the water of the layout "harbour".
FLOATING_MARKET = '''    goods = (("melon", "pumpkin"), ("hay_block", "melon"), ("orange_wool", "lime_wool"), ("red_wool", "yellow_wool"), ("moss_block", "pumpkin"))
    for i, (x, z) in enumerate(@BOATS@ if PLAN.water else ()):
        look = ("west", "east", "south", "south", "east")[i % 5]
        s = d.Side(m, x, G - 2, z, look)                                     # sellers in their boats, on both sides of the pier
        for o in range(-3, 4):                                               # long narrow hull, both ends raised
            s(0, 0, o, "dark_oak_planks")
            for u in (-1, 1):
                if abs(o) < 3:
                    s(u, 1, o, f"dark_oak_trapdoor[open=true,facing={'>' if u < 0 else '<'}]"), s(u, 0, o, f"dark_oak_stairs[half=top,facing={'>' if u < 0 else '<'}]")
        s(0, 1, 3, "dark_oak_stairs[facing=!]"), s(0, 1, -3, "dark_oak_stairs[facing=@]")
        s(0, 1, 2, goods[i % 5][0]), s(0, 1, 1, goods[i % 5][1]), s(0, 2, 2, goods[i % 5][1])
        for h in range(1, 6):                                                # the pole that shows from afar what is sold here
            s(0, h, -2, "bamboo_fence")
        s(0, 6, -2, goods[i % 5][0]), s(0, 6, -1, "bamboo_fence"), s(0, 5, -1, "lantern[hanging=true]")
    m.marks["harbour"] = PLAN.at("quay")
'''.replace("@BOATS@", BOATS_AT)
