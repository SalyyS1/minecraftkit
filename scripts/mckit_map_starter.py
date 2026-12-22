"""Text of map/spawn.py, the map a new project starts with. The file belongs to the user afterwards; the kit never writes it again."""
from __future__ import annotations

import json

import mckit_places as places

LANDMARKS = {
    "tree": '''    """A tree large enough to be the sign of the place, with lanterns in its crown."""
    d.grand_tree(m, x, G + 1, z, LAND["tree"] if LAND["tree"] in d.SPECIES else "oak", 2.0, lanterns=7)
''',
    "temple": '''    """Step pyramid: four terraces, a stair to the top, a shrine there and a treasure room inside."""
    wall, trim = mix(*((b, 3 - i) for i, b in enumerate(LAND["floor"]))), LAND["trim"]
    for step in range(5):
        half, y = 11 - 2 * step, G + 1 + 3 * step
        m.box(x - half, y, z - half, x + half, y + 2, z + half, wall)
        for i in range(-half, half + 1):                                   # a light edge makes every terrace readable
            for dx, dz in ((i, half), (i, -half), (half, i), (-half, i)):
                m.set(x + dx, y + 2, z + dz, d.fam(trim, "slab") + "[type=double]" if (i + step) % 4 else LAND["floor"][-1])
    m.box(x - 6, G + 1, z - 6, x + 6, G + 5, z + 6, "air")                  # the room
    m.box(x - 6, G, z - 6, x + 6, G, z + 6, LAND["floor"][-1])
    m.box(x - 1, G + 1, z + 7, x + 1, G + 3, z + 11, "air")                 # its door, below the stair
    for h in range(15):                                                    # the stair, five wide, from the ground to the shrine
        for dx in range(-3, 4):
            block = d.fam(trim, "stairs") + "[facing=north]" if abs(dx) < 3 else wall
            if h > 3 or abs(dx) > 1:
                m.set(x + dx, G + 1 + h, z + 17 - h, block)
                for y in range(max(G + 1, G + h - 1), G + 1 + h):
                    m.set(x + dx, y, z + 17 - h, wall, keep=True)
    for dx in (-2, 2):
        for dz in (-2, 2):
            m.box(x + dx, G + 16, z + dz, x + dx, G + 19, z + dz, d.fam(trim, "wall"))
    m.box(x - 3, G + 20, z - 3, x + 3, G + 20, z + 3, d.fam(trim, "slab"))
    m.box(x - 2, G + 21, z - 2, x + 2, G + 21, z + 2, d.fam(trim, "slab"))
    m.set(x, G + 16, z, "gold_block"), m.set(x, G + 17, z, f"{LAND['glow']}_stained_glass"), m.set(x, G + 15, z, "sea_lantern")
    for dx in (-5, 5):
        for dz in (-5, 5):
            m.set(x + dx, G + 1, z + dz, "gold_block"), m.set(x + dx, G + 2, z + dz, "lantern")
    d.crate_stand(m, x, z - 3, "south", label="Treasure", y=G + 1)
''',
    "tower": '''    """Watch tower with furnished floors; its light can be seen from everywhere."""
    d.place(m, d.tower(5, 4, LAND["tower"], rooms=("guard", "library", "study", "observatory"), cap="beacon", balcony=True, seed=2), x, z, "south", y=G + 1, name="tower")
''',
    "pagoda": '''    """Pagoda of four stacked roofs with a tea room on the ground floor."""
    d.place(m, d.pagoda(4, 7, "sakura", seed=2), x, z, "south", y=G + 1, name="pagoda")
''',
    "keep": '''    """Castle keep: a square of walls with a gate, corner towers and a tall tower in the middle."""
    for dx in (-9, 9):
        for dz in (-9, 9):
            d.place(m, d.tower(3, 2, LAND["tower"], rooms=("guard",), cap="cone", balcony=False, seed=dx + 2 * dz + 27), x + dx, z + dz, "south", y=G + 1)
    for a, b, look in (((-6, 9), (-3, 9), 0), ((3, 9), (6, 9), 0), ((-9, -6), (-9, 6), 1), ((9, -6), (9, 6), 1), ((-6, -9), (6, -9), 0)):
        m.box(x + a[0], G + 1, z + a[1], x + b[0], G + 7, z + b[1], mix((LAND["floor"][0], 4), (LAND["floor"][1], 1)))
        for i in range(max(abs(a[0] - b[0]), abs(a[1] - b[1])) + 1):
            if i % 2 == 0:
                m.set(x + a[0] + (0 if look else i), G + 8, z + a[1] + (i if look else 0), LAND["floor"][0])
    m.box(x - 2, G + 6, z + 9, x + 2, G + 7, z + 9, LAND["floor"][0])
    d.place(m, d.tower(5, 4, LAND["tower"], rooms=("guard", "dining", "library", "study"), cap="cone", balcony=False, seed=2), x, z - 1, "south", y=G + 1, name="keep")
''',
    "ruin": '''    """A tower that lost its roof a long time ago."""
    d.place(m, d.tower(6, 3, LAND["tower"], rooms=("library", "alchemist", "study"), cap="battlement", balcony=False, seed=2), x, z, "south", y=G + 1, name="ruin")
    c.ruin(m, x - 8, G + 9, z - 8, x + 8, G + 34, z + 8, amount=0.4, seed=3)
    for name in [n for n in m.marks if n.startswith("ruin/")]:
        del m.marks[name]                                                  # its upper floors cannot be reached any more
    for y in range(G + 6, G + 36):                                         # plants and lamps that lost their hold
        for px in range(x - 9, x + 10):
            for pz in range(z - 9, z + 10):
                name, below, above = m.name(px, y, pz), m.name(px, y - 1, pz), m.name(px, y + 1, pz)
                if "lantern" in name and "air" in (below, above) and above != "iron_chain" or name in ("fern", "short_grass", "bush", "moss_carpet", "dead_bush"):
                    m.set(px, y, pz, "air")
''',
    "arena": '''    """Round arena: sand floor, a wall, four rising rows of seats, gates in the south and north."""
    wall, seat = LAND["floor"][0], LAND["trim"]
    m.disc(x, G, z, 12, LAND["floor"][1])
    m.disc(x, G, z, 7, mix(("sand", 3), ("gravel", 1)))
    for dx in range(-13, 14):
        for dz in range(-13, 14):
            r = np.hypot(dx, dz)
            if 7.5 < r <= 12.6:
                row = int(r - 7.5)                                         # 0 is the wall round the sand, then the rows of seats
                high = 2 if row == 0 else row + 1
                m.box(x + dx, G + 1, z + dz, x + dx, G + high, z + dz, wall)
                if row == 0:
                    m.set(x + dx, G + 3, z + dz, d.fam(seat, "slab"))
                elif row == 4 and (dx + dz) % 5 == 0:
                    m.set(x + dx, G + high + 1, z + dz, d.fam(seat, "wall")), m.set(x + dx, G + high + 2, z + dz, "lantern")
    for side in (-1, 1):                                                   # gates
        m.box(x - 1, G + 1, z + min(side * 7, side * 13), x + 1, G + 8, z + max(side * 7, side * 13), "air")
        for dx in (-2, 2):
            m.box(x + dx, G + 1, z + side * 12, x + dx, G + 7, z + side * 12, LAND["floor"][1])
        m.box(x - 2, G + 7, z + side * 12, x + 2, G + 7, z + side * 12, LAND["floor"][1])
    for dx in range(-8, 9, 16):
        m.box(x + dx, G + 3, z, x + dx, G + 8, z, "spruce_fence")
        m.box(x + dx, G + 7, z - 1, x + dx, G + 8, z - 1, LAND["wool"][0] + "_wool")
''',
    "spire": '''    """Glass and metal spire with bands of light and an open hall below."""
    dark, light, glass = LAND["floor"][0], LAND["floor"][1], f"{LAND['glow']}_stained_glass"
    for y in range(34):
        r = 6 if y < 6 else 5 if y < 24 else 3
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                edge, corner = max(abs(dx), abs(dz)) == r, abs(dx) + abs(dz)
                if corner > 2 * r - 2:
                    continue
                if y in (5, 23, 33) or y % 6 == 5 and edge:
                    m.set(x + dx, G + 1 + y, z + dz, light)
                elif edge:
                    m.set(x + dx, G + 1 + y, z + dz, dark if corner > 2 * r - 4 or y < 5 and abs(dx) in (3, 4) else glass)
                elif corner == 2 * r - 6 and y % 6 == 2:
                    m.set(x + dx, G + 1 + y, z + dz, "sea_lantern")
    for look in ((0, 1), (0, -1), (1, 0), (-1, 0)):                        # doors on all four sides
        for side in (-1, 0, 1):
            for h in range(3):
                m.set(x + look[0] * 6 + side * abs(look[1]), G + 1 + h, z + look[1] * 6 + side * abs(look[0]), "air")
    m.box(x - 5, G, z - 5, x + 5, G, z + 5, light)
    for dx, dz in ((-3, -3), (3, -3), (-3, 3), (3, 3)):
        m.set(x + dx, G, z + dz, "sea_lantern")
    m.box(x, G + 35, z, x, G + 41, z, "lightning_rod[facing=up]")
    d.crate_stand(m, x, z - 2, "south", label="Vault", y=G + 1)
''',
    **places.LANDMARKS,
}

HEAD = '''"""The spawn map of this project. mckit.py calls make(theme) and does the rest: checks, .schem, world folder, pictures.

Guide: references/map-building.md and map-detailing.md of the kit. Coordinates: x and z are 0 in the middle, north is -z,
G is the height of the plaza. This first version is a base to build on: change it, add to it, keep what you like.
"""
import numpy as np

import map_carve as c
import map_details as d
from map_builder import Map, fbm, mix, smooth

G = 60
LAND = @LAND@
SPAWN_YAW = 180                                                        # players arrive looking north; 0 south, 90 west, -90 east
SKY = "@SKY@"                                                          # sky in the pictures only
VIEWS = ["25:22", "205:30", "!spawn", "stand:5:@EYE@:13:155:-12", "stand:-16:@EYE@:2:-120:-14", "top"@VIEWS@]      # what `look` draws; "!spawn" = the eyes of a player who arrives


def landmark(m, x, z):
@LANDMARK@
@EXTRA@
def make(theme):
    m = Map(@SIZE@, seed=7)
    r = np.hypot(m.gx, m.gz)
    edge = 45 + fbm(m.gx, m.gz, 24, 3, seed=1) * 6 - r                       # distance to the rim of the island
@GROUND@    top = G + fbm(m.gx, m.gz, 26, 3, seed=2) * 3 * smooth(18, 30, r)
    roads = {"avenue": [(0, 12), (0, 22), (0, 34)], "west": [(-11, 3), (-18, 5), (-25, 4)], "east": [(11, 3), (18, 5), (25, 4)], "north": [(0, -8), (0, -12), (0, -16)]@ROADS@}
    for pts in roads.values():
        top = d.grade_road(m, top, pts, 5)
    for x, z, rx, rz in ((-28, 0, 8, 7), (28, 0, 8, 7), (0, -23, 13, 13)@PADS@):       # level ground for the buildings
        top = d.level_pad(m, top, x, z, rx, rz, G)
@SHAPE@    top = np.where(r < 14, G, np.where(edge < 7, top - (7 - np.clip(edge, 0, 7)) ** 1.5 * .2, top))
    rock = d.strata(*zip(LAND["rock"], (5, 3, 2)))
    m.terrain(top, [(LAND["top"], 1), (LAND["soil"], 3), (rock, 99)], where=edge > 0, under=d.hanging_rock(m, edge, G - 5, depth=30))
@WATER@    d.dress_cliffs(m, G - 5, lamps=4, plants=LAND["top"] in ("grass_block", "podzol"))

    a, b = LAND["floor"]
    m.disc(0, G, 0, 13, mix((a, 4), (b, 1)))
    m.disc(0, G, 0, 13, LAND["floor"][1], ring=1)
    m.disc(0, G, 0, 8, LAND["floor"][1], ring=1)
    landmark(m, 0, -23)
    pave = mix((LAND["path"][0], 3), (LAND["path"][1], 1))
    loose = mix((LAND["path"][1], 2), (LAND["top"], 1))
    far = np.minimum.reduce([d.road(m, pts, 5, pave, loose, seed=i) for i, pts in enumerate(roads.values())])

    shop = d.house(3, 2, 2, LAND["house"], rooms=("shop", "bedroom"), sign="@SHOP@", seed=3@ROOF@)
    d.place(m, shop, -28, 0, "east", y=G + 1, name="shop")
    home = d.house(3, 2, @FLOORS@, LAND["second"], rooms=("tavern", "bunks")[:@FLOORS@], sign="@INN@", seed=5@ROOF@)
    d.place(m, home, 28, 0, "west", y=G + 1, name="inn")
@BUILT@
    for i, (x, z, look, label) in enumerate(((-12, 20, "east", "@SURVIVAL@"), (12, 20, "west", "@ARENA@"))):
        d.portal_gate(m, x, z, look, "arch", LAND["floor"][0], LAND["trim"], LAND["glow"], label, y=G + 1)
    d.npc_spot(m, 4, 9, "south", theme["npc"], color=LAND["wool"][0], y=G + 1)
    d.notice_board(m, -10, 9, "south", "@TITLE@", (("@HELLO@",), ("@TYPE@ /trigger", "@NS@.menu")), wood=LAND["wood"], y=G + 1)
    colour, second = LAND["wool"]
    for x, z, look in ((-10, -5, "east"), (10, -5, "west")@STALLS@):
        d.market_stall(m, x, z, look, color=colour, second=second, goods=LAND["goods"], wood=LAND["wood"], y=G + 1)
    d.bench(m, -9, 4, "east", LAND["wood"], y=G + 1), d.bench(m, 9, 4, "west", LAND["wood"], y=G + 1)
    for x, z, look in ((-6, 6, "south"), (6, 6, "south"), *d.beside(roads["avenue"], 8, 4), *d.beside(roads["west"], 8, 4), *d.beside(roads["east"], 8, 4)):
        d.lamp_post(m, x, z, look, LAND["lamp"], post=LAND["wood"] + "_fence")

@WILD@@ROOFED@    d.seal_water(m), d.firm_ground(m), d.thin_leaves(m), d.sweep(m, (0, G + 1, 32))
    m.melt()                                                                 # snow and ice that lamps would melt
    m.finish()
    m.marks["spawn"] = (0, m.ground(0, 32, G + 9), 32)                                # where players arrive, looking north
    m.marks["landmark"] = (0, m.ground(0, -4, G + 9), -4)                             # every mark becomes a place players can be sent to
@LAST@    m.biome = "minecraft:@BIOME@"
    return m
'''


NATURE = '''    wild = (edge > 5) & (r > 17) & (far > 5) & (np.hypot(m.gx, m.gz + 23) > 18)       # open ground, clear of roads and of the landmark
    for i, (x, z) in enumerate(@SPOTS@):
        size = .8 if z < 8 else .62                                           # smaller in front, so that nothing hides the landmark
        if i % 4 == 3:
            d.boulders(m, x, z, 1.6, seed=i)
        else:
            @TREE@
@SCATTER@
'''
TREES = {**places.TREES, "rock": "d.spire(m, x, m.ground(x, z), z, 7 + i % 5, 2.4, mix((LAND[\"rock\"][0], 4), (\"magma_block\", 1)))", "palm": "d.palm(m, x, m.ground(x, z), z, size, seed=i)", "fir": "d.fir(m, x, m.ground(x, z), z, size, snow=.6, seed=i)"}
CITY = '''    plots = [(-18, -25, 24), (18, -25, 19), (-29, -17, 16), (30, -18, 27), (-9, -37, 21), (10, -38, 15), (-37, -8, 12), (37, -9, 13), (-37, 12, 18), (38, 11, 9), (-27, 17, 9), (27, 17, 14), (-17, 29, 8), (18, 30, 10), (-28, 28, 13), (29, 27, 7)]
    for i, (x, z, high) in enumerate(plots):                                  # x, z, height: lower in front, so that the landmark stays visible
        if edge[z - m.z0, x - m.x0] > 4@PLOTS@:
            block(m, x, z, high, i)
    for name in ("avenue", "west", "east"):                                   # light strips along the kerb
        for x, z, _ in d.beside(roads[name], 3, 3, both=True, start=2):
            y = m.ground(x, z) - 1
            if y > 0:
                m.set(x, y, z, "sea_lantern")

'''
BLOCK = '''
def block(m, x, z, high, seed):
    """One closed city building: dark walls, lit window bands, a coloured sign down the front."""
    y0, half = G - 2, 3
    wall = LAND["floor"][seed % 2]
    colour = LAND["wool"][seed % 2]
    front = -1 if z > 0 else 1                                                # signs look at the plaza
    m.box(x - half, y0, z - half, x + half, G + high, z + half, wall)
    for y in range(G + 2, G + high - 1):
        if (y - G) % 3:                                                       # two rows of glass, one of wall
            for i in range(-half + 1, half):
                for dx, dz in ((i, half), (i, -half), (half, i), (-half, i)):
                    lit = (i * 7 + y * 5 + seed * 3) % 5 < 2
                    m.set(x + dx, y, z + dz, "sea_lantern" if lit else f"{colour}_stained_glass" if (i + y) % 3 else "light_gray_stained_glass")
    for y in range(G + 3, G + high + 2):
        m.set(x - half, y, z + front * (half + 1), f"{colour}_concrete" if (y + seed) % 4 else "pearlescent_froglight")
    m.box(x - half, G + high, z - half, x + half, G + high, z + half, LAND["floor"][1])
    m.box(x - 1, G + high + 1, z - 1, x + 1, G + high + 2, z + 1, wall)
    for h in range(3, 6):
        m.set(x, G + high + h, z, "lightning_rod[facing=up]")

'''


# Kinds of ground. Each is a few lines at fixed places of make(), so that they can be combined.
HARBOUR = {
    "GROUND": '''    bay = 1 - np.hypot((m.gx + 60) / 24, m.gz / 28)                          # over 0 is the harbour basin, west of the island
    edge = np.maximum(edge, 34 * (bay + .32))                                # the land reaches round it and holds the water
''',
    "ROADS": ', "quay": [(-14, 7), (-22, 11), (-36, 12)]',
    "SHAPE": '''    top = np.where(bay > -.32, np.maximum(top, G) * (bay <= 0) + (G - 2 - 9 * smooth(0, .3, bay)) * (bay > 0), top)
''',
    "WATER": '''    sea = (bay > 0) & (edge > 3)
    for y in range(G - 12, G):                                               # the surface lies one block below the quay
        zs, xs = np.nonzero(sea)
        m.paint(np.full(len(xs), y), zs + m.z0, xs + m.x0, "water", keep=True)
    d.plant_water(m, sea, G - 1, density=.12, lilies=0, seed=4)
''',
    "BUILT": '''    for z in (12, -10):                                                      # two piers, a ship between them, boats and nets
        d.dock(m, -52, z - 1, -35, z + 1, G, lamp="lantern")
    d.ship(m, -56, G - 1, 1, "south", 21, sail=LAND["wool"][1], stripe=LAND["wool"][0])
    d.rowboat(m, -44, G - 1, 8, "west"), d.rowboat(m, -45, G - 1, -14, "south")
    d.net_rack(m, -33, 17, "west"), d.crates(m, -33, 7, "west")
    m.marks["harbour"] = (-38, G + 1, 12)
''',
    "VIEWS": ', "300:26:2.4:-48:62:2", "stand:-40:61:12:120:-10"'}
MOUNTAIN = {
    "GROUND": '''    edge = np.maximum(edge, 50 - np.hypot(m.gx * .8, m.gz + 34) + fbm(m.gx, m.gz, 20, 3, seed=5) * 4)     # more land in the north
    peaks = c.ledges(c.ridge(m, [(-46, -34, 20), (-24, -54, 40), (4, -60, 48), (30, -52, 34), (46, -34, 18)], slope=1.7), seed=3)
''',
    "SHAPE": '''    top = np.maximum(top, G + peaks * smooth(1, 12, edge) * smooth(13, 20, np.hypot(m.gx, m.gz + 23)))    # behind the landmark, never on it
''',
    "WATER": '''    d.dress_slopes(m, (edge > 2) & (peaks > 1), steep=rock, foot=mix(("gravel", 2), (LAND["path"][0], 1)))
''',
    "VIEWS": ', "-20:12"'}
CAVE = {
    "GROUND": '''    edge = np.maximum(edge, 58 - r)                                          # the floor reaches under the walls, nobody falls out
''',
    "ROOFED": '''    near = (m.gx / 50) ** 2 + (m.gz / 50) ** 2 + fbm(m.gx, m.gz, 15, 3, seed=9) * .1
    ceiling = rock
    for y in range(G - 12, m.h):                                             # the vault: a shell of rock over everything
        e = near + ((y - G) / 48) ** 2
        zs, xs = np.nonzero((e > 1) & (e < 1.3))
        m.paint(np.full(len(xs), y), zs + m.z0, xs + m.x0, ceiling, keep=True)
        glow = (e > .97) & (e <= 1) & (fbm(m.gx, m.gz + y * 3, 6, 2, seed=y // 5) > .55) if y > G + 8 else np.zeros_like(near, bool)
        zs, xs = np.nonzero(glow)                                            # veins that light the hall
        m.paint(np.full(len(xs), y), zs + m.z0, xs + m.x0, "shroomlight" if y % 3 else "ochre_froglight", keep=True)
    c.brighten(m, (0, G + 1, 32), target=7, spacing=8)                       # lamps where the paths are still dark
''',
    "VIEWS": ', "30:38:1.1!cut=78!bright"'}
REEF = '''TINT = {"grass": "#6FC7A8", "leaf": "#5FB59A", "water": "#3FA7DD"}


def coral(m, x, y, z, colour, size, seed):
    """Coral of wool and terracotta (real coral turns grey out of the water): a fan, a brain or a branching bush."""
    body = mix((f"{colour}_wool", 3), (f"{colour}_terracotta", 1), size=1.4)
    if seed % 3 == 0:
        m.blob(x, y + size * .8, z, 2 * size, 1.5 * size, 1.8 * size, body, rough=.3, seed=seed)
    elif seed % 3 == 1:
        m.box(x, y, z, x, y + round(2 * size), z, body)
        m.disc(x, y + round(2 * size) + 1, z, 2.4 * size, body)
        m.disc(x + 1, y + round(3.4 * size) + 1, z, 1.4 * size, body)
        m.box(x, y + 2, z, x, y + round(3.4 * size), z, body, keep=True)
    else:
        for k in range(5):
            turn, high = seed + k * 1.26, (3 + (seed * 7 + k * 5) % 4) * size
            tip = (x + np.cos(turn) * 2.2 * size, y + high, z + np.sin(turn) * 2.2 * size)
            m.tube([(x, y - 1, z), (x + np.cos(turn) * size, y + high * .5, z + np.sin(turn) * size), tip], (.8, .5), body)
            m.set(round(tip[0]), round(tip[1]) + 1, round(tip[2]), "pearlescent_froglight", keep=True)


def broken_column(m, x, y, z, high, seed):
    """What is left of a drowned temple: a column, whole or broken, with its drum beside it."""
    stone = mix((LAND["floor"][0], 3), ("mossy_stone_bricks", 1), ("cracked_stone_bricks", 1), size=1.5)
    m.box(x - 1, y - 1, z - 1, x + 1, y, z + 1, stone)
    for h in range(1, high + 1):
        m.set(x, y + h, z, stone)
        for k, (u, v) in enumerate(((1, 0), (0, 1), (-1, 0), (0, -1))):
            if h < high - (seed + k * 3) % 4:
                m.set(x + u, y + h, z + v, stone)
    if high < 9:
        m.tube([(x + 3, y, z + 2), (x + 5, y, z + 3)], .8, stone)

'''
UNDERSEA = {
    "GROUND": '''    edge = np.maximum(edge, 59 - r)                                          # the sea bed reaches under the dome
''',
    "SHAPE": '''    top = np.where(r > 46, G, top)                                           # flat where the glass stands
''',
    "ROOFED": '''    open_floor = (r > 17) & (r < 46) & (far > 4) & ((m.gz < 12) | (abs(m.gx) > 11)) & (np.hypot(m.gx, m.gz + 23) > 18)
    for i in range(64):                                                      # reef and ruins on rings around the plaza
        ring, turn = (23, 30, 37, 43)[i % 4], i * 2.4
        x, z = round(ring * np.cos(turn)), round(ring * np.sin(turn))
        y = m.ground(x, z, G + 9)
        if open_floor[z - m.z0, x - m.x0] and all(np.hypot(x - q[0], z - q[2]) > 6 for q in m.marks.values()) and all(m.get(x + u, y + h, z + v) in ("air", "dead_bush") for u in (-2, 0, 2) for v in (-2, 0, 2) for h in (0, 2, 4)):
            if i % 5 == 0:
                broken_column(m, x, y, z, 4 + i % 9, i)
            else:
                coral(m, x, y, z, ("pink", "orange", "magenta", "yellow", "purple", "red")[i % 6], .8 + (i % 3) * .25, i)
    floor_y = m.surface()
    tufts = np.random.default_rng(5).random(r.shape) < .06                    # sea grass: twisting vines need no water
    for iz, ix in zip(*np.nonzero(open_floor & tufts)):
        x, z, y = ix + m.x0, iz + m.z0, int(floor_y[iz, ix])
        if 0 < y < G + 9 and m.name(x, y - 1, z) in (LAND["top"], LAND["soil"]):
            for k in range(1 + (ix * 7 + iz) % 4):
                m.set(x, y + k, z, "twisting_vines_plant" if k < (ix * 7 + iz) % 4 else "twisting_vines[age=25]", keep=True)
    R, H = 50, 48                                                            # the dome: glass, three blocks of real sea, glass
    ys, zs, xs = np.mgrid[G + 1:m.h, m.z0:m.z0 + m.d, m.x0:m.x0 + m.w]
    far_out = np.sqrt(xs ** 2 + zs ** 2 + ((ys - G) * R / H) ** 2)
    for low, high, pane in ((R, R + 1.7, "glass"), (R + 1.7, R + 4.7, "water"), (R + 4.7, R + 6.4, "light_blue_stained_glass")):
        hit = (far_out >= low) & (far_out < high)
        m.paint(ys[hit], zs[hit], xs[hit], pane)
    for i in range(14):                                                      # fish between the panes
        turn, up, out = i * 2.4, .2 + .07 * (i % 6), R + 3.2
        d.creature(m, out * np.cos(turn) * np.cos(up), G + out * np.sin(up) * H / R, out * np.sin(turn) * np.cos(up), ("tropical_fish", "squid", "tropical_fish", "cod")[i % 4], yaw=i * 40, still=False)
''',
    "LAST": '''    for x in range(-50, 51, 5):                                              # the sea swallows daylight: invisible lights keep the city bright
        for z in range(-50, 51, 5):
            for y in range(G + 4, G + 48, 6):
                if np.sqrt(x * x + z * z + ((y - G) * 50 / 48) ** 2) < 48:
                    m.set(x, y, z, "light[level=15]", keep=True)
''',
    "VIEWS": ', "205:18"'}
VILLAGE = {
    "PADS": ", (-30, -22, 6, 6), (31, -22, 6, 6), (27, 22, 6, 6)",
    "BUILT": '''    for i, (x, z, look, room) in enumerate(((-30, -22, "south", "living"), (31, -22, "south", "kitchen"), (27, 22, "north", "bedroom"))):
        d.place(m, d.house(2, 2, 1 + i % 2, (LAND["second"], LAND["house"])[i % 2], rooms=(room, "bedroom")[:1 + i % 2], seed=11 + i), x, z, look, y=G + 1, name=f"home {i + 1}")
'''}


def source(preset: dict, namespace: str, title: str, language: str = "en") -> str:
    look = preset["land"]
    land = {k: (list(v) if isinstance(v, tuple) else v) for k, v in look.items() if k in ("house", "second", "tree", "top", "soil", "rock", "floor", "path", "trim", "glow", "wool", "goods", "lamp")}
    land["wood"] = look.get("wood", "warped" if look["house"] == "undersea" else "spruce")
    land["tower"] = {"nordic": "night", "harbour": "stone", "reed": "stone", "modern": "scifi", "hoian": "harbour", "western": "stone", "candy": "elven", "mushroom": "stone", "cloud": "elven", "clinic": "ruin"}.get(land["house"], land["house"])
    city, green = look["landmark"] == "spire", look["top"] in ("grass_block", "podzol", "snow_block")
    plants = '[("dead_bush", 1)]' if look["top"] == "sand" else '[("fern", 4), ("short_grass", 4), ("large_fern", 1)]' if look["tree"] in ("jungle", "elder") else '[("short_grass", 6), ("oxeye_daisy", 1), ("fern", 1)]'
    nature = NATURE.replace("@TREE@", TREES.get(look["tree"], 'd.grand_tree(m, x, m.ground(x, z), z, LAND["tree"], size, seed=i)'))
    ring = "[(round(a * np.cos(b)), round(a * np.sin(b))) for a in (24, 34) for b in np.arange(.2, 6.3, .55) if wild[round(a * np.sin(b)) - m.z0, round(a * np.cos(b)) - m.x0] and all(np.hypot(a * np.cos(b) - q[0], a * np.sin(b) - q[2]) > 8 for q in m.marks.values())]"
    if look["tree"] == "coral":                                               # the reef comes with the sea
        nature = nature[:nature.index("    for i, (x, z)")]
    nature = nature.replace("@SPOTS@", ring if look["tree"] in ("rock", "lollipop") else "d.free_spots(m, wild, @COUNT@)")
    nature = nature.replace("@SCATTER@", f"    m.scatter({plants}, .5, wild)\n" if green or look["top"] == "sand" else "")
    grounds = [g for g in look.get("ground", []) if g != "island"]
    chosen = [{"harbour": HARBOUR, "mountain": MOUNTAIN, "cave": CAVE, "undersea": UNDERSEA}[g] for g in grounds] + ([VILLAGE] if "village" in look.get("extra", []) and not city else [])
    joined = {k: "".join(c.get(k, "") for c in chosen) for k in ("GROUND", "ROADS", "PADS", "SHAPE", "WATER", "BUILT", "ROOFED", "LAST", "VIEWS")}
    things = look.get("things", [])
    joined["ROOFED"] = "".join(places.FEATURES[t]["ROOFED"] for t in things if t in places.FEATURES) + joined["ROOFED"]
    if "floating market" in things and "harbour" in grounds:
        joined["BUILT"] = joined["BUILT"].replace(HARBOUR["BUILT"], places.FLOATING_MARKET)
    joined["PLOTS"] = " and (x > -33 or abs(z) > 20)" if "harbour" in grounds else ""
    size = "118, 118, 118" if "undersea" in grounds else f"{184 if 'harbour' in grounds else 108}, 118, {184 if 'mountain' in grounds else 108}"
    out = HEAD
    called = LANDMARKS[look["landmark"]] + joined["ROOFED"] + (nature if not city else "")
    helpers = "".join(code for name, code in places.HELPERS.items() if name + "(" in called)
    plots = joined.pop("PLOTS")
    for key, value in {**joined, "SIZE": size, "LAND": "{\n" + "".join(f'    "{k}": {json.dumps(v)},\n' for k, v in land.items()) + "}", "SKY": look["sky"], "EYE": "61", "LANDMARK": LANDMARKS[look["landmark"]], "EXTRA": (REEF if "undersea" in grounds else "") + (BLOCK if city else "") + helpers,
                       "WILD": CITY if city else nature, "ROOF": ', roof="flat", parapet="glass", chimney=False, extras=()' if city else "", "FLOORS": "2" if city else "1", **dict(zip(("SHOP", "INN", "SURVIVAL", "ARENA", "HELLO", "TYPE"), ("Cửa Hàng", "Quán Trọ", "Sinh Tồn", "Đấu Trường", "Chào mừng!", "Gõ") if language == "vi" else ("Shop", "Tavern", "Survival", "Arena", "Welcome!", "Type"))),
                       "TITLE": title.replace('"', "'")[:14], "NS": namespace, "BIOME": "lukewarm_ocean" if "undersea" in grounds else look["biome"],
                       "STALLS": ', (-10, 13, "east"), (10, 13, "west"), (-19, -9, "south"), (19, -9, "south")' if look["market"] else "", "PLOTS": plots, "COUNT": "38, 6" if "forest" in look.get("extra", []) else "20, 8"}.items():
        out = out.replace(f"@{key}@", value)
    if "undersea" in grounds:                                                # look into the dome, and once at it
        out = out.replace('"25:22", "205:30"', '"25:48:1.15!cut=80", "205:48:1.15!cut=80"').replace('-14", "top"', '-14", "top!cut=84"')
    if "cave" in grounds:                                                    # from outside a closed vault shows only rock
        out = out.replace('"25:22", "205:30"', '"25:30!cut=88!bright", "205:35!cut=88!bright"').replace(', "30:38:1.1!cut=78!bright"', "").replace('-14", "top"', '-14!bright", "plan:75"').replace('"!spawn", ', '"!spawn!bright", ').replace(':-12", ', ':-12!bright", ')
    return out
