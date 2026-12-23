"""Text of map/spawn.py, the map a new project starts with. The file belongs to the user afterwards; the kit never writes it again.

source() joins three things: a plan from map_plan.LAYOUTS (where), the materials of the setting (what of), and the landmark (what for).
"""
from __future__ import annotations

import json
import zlib

import map_details
import map_plan
from mckit_presets import ANIMALS, HOSTS, LAYOUTS_OF, LAYOUTS_ON

import mckit_places as places

LANDMARKS = {
    "tree": '''    """A tree large enough to be the sign of the place, with lanterns in its crown."""
    kind = LAND.get("tree", "oak")
    d.grand_tree(m, x, G + 1, z, kind if kind in d.SPECIES else "oak", 2.7, lanterns=9)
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
    d.place(m, d.tower(6, 6, d.style_of(LAND["tower"], **LAND.get("dress", {})), rooms=("guard", "dining", "library", "study", "alchemist", "observatory"), cap="beacon", balcony=True, seed=2), x, z, "south", y=G + 1, name="tower")
''',
    "lighthouse": '''    """Lighthouse in white and one colour, furnished; its light can be seen from everywhere."""
    lively.lighthouse(m, x, G + 1, z, colour="@BANDS@", floors=5, radius=5)
''',
    "pagoda": '''    """Pagoda of five stacked roofs with a tea room on the ground floor."""
    d.place(m, d.pagoda(5, 8, d.style_of("sakura", **LAND.get("dress", {})), seed=2), x, z, "south", y=G + 1, name="pagoda")
''',
    "keep": '''    """Castle keep: a square of walls with a gate, corner towers and a tall tower in the middle."""
    for dx in (-9, 9):
        for dz in (-9, 9):
            d.place(m, d.tower(3, 3, d.style_of(LAND["tower"], **LAND.get("dress", {})), rooms=("guard",), cap="cone", balcony=False, seed=dx + 2 * dz + 27), x + dx, z + dz, "south", y=G + 1)
    for a, b, look in (((-6, 9), (-3, 9), 0), ((3, 9), (6, 9), 0), ((-9, -6), (-9, 6), 1), ((9, -6), (9, 6), 1), ((-6, -9), (6, -9), 0)):
        m.box(x + a[0], G + 1, z + a[1], x + b[0], G + 7, z + b[1], mix((LAND["floor"][0], 4), (LAND["floor"][1], 1)))
        for i in range(max(abs(a[0] - b[0]), abs(a[1] - b[1])) + 1):
            if i % 2 == 0:
                m.set(x + a[0] + (0 if look else i), G + 8, z + a[1] + (i if look else 0), LAND["floor"][0])
    m.box(x - 2, G + 6, z + 9, x + 2, G + 7, z + 9, LAND["floor"][0])
    d.place(m, d.tower(5, 6, d.style_of(LAND["tower"], **LAND.get("dress", {})), rooms=("guard", "dining", "library", "study", "bedroom", "observatory"), cap="cone", balcony=False, seed=2), x, z - 1, "south", y=G + 1, name="keep")
''',
    "ruin": '''    """A tower that lost its roof a long time ago."""
    d.place(m, d.tower(6, 3, d.style_of(LAND["tower"], **LAND.get("dress", {})), rooms=("library", "alchemist", "study"), cap="battlement", balcony=False, seed=2), x, z, "south", y=G + 1, name="ruin")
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
    for dx in (-9, 9):                                                      # four banner towers: the arena is seen from far away
        for dz in (-9, 9):
            m.box(x + dx - 1, G + 1, z + dz - 1, x + dx + 1, G + 17, z + dz + 1, wall)
            m.box(x + dx - 1, G + 18, z + dz - 1, x + dx + 1, G + 18, z + dz + 1, d.fam(seat, "slab"))
            m.set(x + dx, G + 18, z + dz, LAND["floor"][1]), m.set(x + dx, G + 19, z + dz, "lantern")
            m.box(x + dx, G + 9, z + dz + 2, x + dx, G + 15, z + dz + 2, LAND["wool"][0] + "_wool")
''',
    "spire": '''    """Glass and metal spire with bands of light and an open hall below."""
    dark, light, glass = LAND["floor"][0], LAND["floor"][1], f"{LAND['glow']}_stained_glass"
    for y in range(46):
        r = 6 if y < 6 else 5 if y < 30 else 3
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                edge, corner = max(abs(dx), abs(dz)) == r, abs(dx) + abs(dz)
                if corner > 2 * r - 2:
                    continue
                if y in (5, 29, 45) or y % 6 == 5 and edge:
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
    m.box(x, G + 47, z, x, G + 55, z, "lightning_rod[facing=up]")
    d.crate_stand(m, x, z - 2, "south", label="Vault", y=G + 1)
''',
    "volcano": '''    """A cone of dark rock with a glowing crater; what runs down looks like lava and burns nobody."""
    scenes.volcano(m, x, G + 1, z, 11.5, 21, rock=("blackstone", "basalt", "tuff"), seed=PLAN.seed)
''',
    **places.LANDMARKS,
}

HIGH = {"tree": 34, "temple": 24, "tower": 48, "lighthouse": 44, "pagoda": 40, "keep": 48, "ruin": 26, "arena": 20, "spire": 55, "mushroom": 27, "cake": 26, "longhouse": 22, "saloon": 18, "covered bridge": 24, "sky gate": 26, "volcano": 23, "holiday tree": 36, "asylum": 24}

# A small island carries no tower for a large one. For the layouts of map_plan.SMALL: ([(text of the landmark, smaller text)], its height). The whole
# landmark stands in the first picture of a player who arrives and looks straight ahead.
SMALLER = {"tree": ([("2.7, lanterns=9", "1.75, lanterns=6")], 24), "tower": ([("d.tower(6, 6, ", "d.tower(4, 3, ")], 31), "pagoda": ([("five stacked", "four stacked"), ("d.pagoda(5, 8, ", "d.pagoda(4, 7, ")], 31),
           "lighthouse": ([("floors=5, radius=5", "floors=3")], 32), "keep": ([("d.tower(5, 6, ", "d.tower(4, 3, ")], 31), "holiday tree": ([("G + 1, z, 3.0,", "G + 1, z, 2.1,")], 27),
           "spire": ([("range(46)", "range(27)"), ("y < 30", "y < 20"), ("(5, 29, 45)", "(5, 19, 26)"), ("G + 47, z, x, G + 55", "G + 28, z, x, G + 32")], 33)}

HEAD = '''"""The spawn map of this project. mckit.py calls make(theme) and does the rest: checks, .schem, world folder, pictures.

PLAN says where everything is, LAND what it is made of, make() builds it in named steps. Work in this order:
  1. change PLAN, run "mckit.py plan" and look at the drawing (one second, tells what cannot be reached or seen);
  2. build and look; 3. change or add steps below. The file is yours, this first version is a base.
Guide: references/map-building.md. x and z are 0 in the middle, north is -z; level 0 of the plan is block height G.
"""
import json
from pathlib import Path

import numpy as np

import map_carve as c
import map_details as d
@LIVELY@import map_plan as p
import map_scenes as scenes
from map_builder import fbm, mix
from map_plan import Plan, Route, Zone

@PLAN@
G = PLAN.G
LAND = @LAND@
@TREES@INNKEEPER = @INNKEEPER@
SELLERS = @SELLERS@      # behind the first stalls; a click opens the shop
ANIMALS = @ANIMALS@
SPAWN_YAW = PLAN.yaw                                                   # 180 = players arrive looking north
SKY = "@SKY@"                                                        # sky in the pictures only
VIEWS = [@VIEWS@]      # what `look` draws; "!spawn" = the eyes of a player who arrives


def make(theme):
    m = PLAN.new_map(@HEIGHT@)
@AIR@    site = p.shape(m, PLAN)                                                # heights of the plan, free ground, sight line
    # 1. massing: rock, soil, water, walls that hold the levels, roads and floors
    p.raise_ground(m, PLAN, site, LAND@SNOW@)
    p.hold_levels(m, PLAN, site, LAND)
    p.pave(m, PLAN, site, LAND)
    scenes.fill(m, PLAN, site, LAND)                                       # zones with the role arena or field
    # 2. the landmark, then the buildings
    q = PLAN.zone("landmark")
    landmark(m, q.x, q.z, G + q.level)
    buildings(m)
@WALLS?@    # 3. what a server needs, and what makes a place lived in
    places(m, site, theme)
    furniture(m, site)
@THINGS?@    # 4. nature, from large to small
    nature(m, site)
@ROOFED?@    # 5. light, then repairs and the places players can be sent to
    m.marks["spawn"] = PLAN.at("arrival")
    for find in (p.lamps, p.dark_places):                                  # along the ways first, then where it is still dark
        for x, z, look in find(m, PLAN, site):
            d.lamp_post(m, x, z, look, LAND["lamp"], post=LAND["wood"] + "_fence", y=p.plan_feet(site, m, x, z))      # on the ground, not on a roof above it
    m.close_traps(m.marks["spawn"], most=60, rounds=1)                     # pits among the crags that nobody could leave
    p.clear_bridges(m, PLAN), p.close_holes(m, LAND)                       # boughs over the deck, holes at the rim
    p.ways_out(m, PLAN, site, LAND)                                        # steps and ladders out of the water
    d.seal_water(m), d.firm_ground(m), d.thin_leaves(m), d.sweep(m, m.marks["spawn"], 24)
    m.melt(), d.tidy(m)                                                    # snow that lamps would melt, plants that lost their ground
    m.finish()
    m.marks["landmark"] = (q.x, G + q.level + 1, round(q.z + q.rz - 1))       # every mark becomes a place players can be sent to
    clear_marks(m)
@LAST@    m.biome = "minecraft:@BIOME@"
    return m


def landmark(m, x, z, G):
@LANDMARK@

@BUILDINGS@

def places(m, site, theme):
    """Gates, guide, board, crates, stalls. Their positions are PLAN.spots."""
    feet = lambda x, z: p.plan_feet(site, m, x, z)
    for (x, z, look), label in zip(PLAN.spots["portal"], ("@SURVIVAL@", "@ARENA@")):
        d.portal_gate(m, x, z, look, "@PORTAL@", LAND["floor"][0], LAND["trim"], LAND["glow"], label, y=feet(x, z))
    for i, (x, z, look, *who) in enumerate(PLAN.spots["npc"]):                # (x, z, "south") or (x, z, "south", "Name", "what they do")
        name, role = (*who, None, None)[:2]
        d.npc_spot(m, x, z, look, name or theme["npc"], color=LAND["wool"][i % 2], role=role or (None if name else "@GUIDE@"), y=feet(x, z))
    d.host(m, "inn/tavern", *INNKEEPER, pet="@PET@")                         # in the taproom; the names are those of the pages in dialog/menu.json
    config = Path(__file__).resolve().parents[1] / "mckit.json"               # the board names the menu only when this project has one
    menu = config.is_file() and "dialog" in json.loads(config.read_text(encoding="utf-8-sig"))["parts"]
    for x, z, look in PLAN.spots["board"]:
        lines = ((@TOUCH@), ("@TYPE@ /trigger", "@NS@.menu")) if menu else (("@HELLO@",), (@FOLLOW@))
        d.notice_board(m, x, z, look, "@TITLE@", lines, wood=LAND["wood"], y=feet(x, z), run="function @NS@:start/menu" if menu else "")      # a touch opens the menu: a phone has no key for it
    for i, (x, z, look) in enumerate(PLAN.spots["stall"]):
        d.market_stall(m, x, z, look, color=LAND["wool"][i % 2], second=LAND["wool"][1 - i % 2], goods=LAND["goods"], wood=LAND["wood"], y=feet(x, z))
        if i < len(SELLERS):
            d.stall_keeper(m, x, z, look, *SELLERS[i], y=feet(x, z), robe=(0x5B7A4A, 0x8A5A3A)[i % 2])
        side = d.Side(m, x, feet(x, z), z, look)                             # an animal beside the counter
        ax, ay, az = side.at((-4, 4)[i % 2], 0, 1)
        if i < 4 and m.name(ax, ay, az) == m.name(ax, ay + 1, az) == "air" and m.is_solid(ax, ay - 1, az):
            d.lively(m, ax, ay, az, ANIMALS[i % 2], yaw=i * 100)
    for x, z, look in PLAN.spots["crate"]:
        d.crate_stand(m, x, z, look, label="@CRATE@", y=feet(x, z))


def furniture(m, site):
    """Benches, the gate that frames the first view@FURNITURE@."""
    for x, z, look in PLAN.spots["bench"]:
        d.bench(m, x, z, look, LAND["wood"], y=p.plan_feet(site, m, x, z))
    for x, z, wide in PLAN.spots["gate"]:
        d.gateway(m, x, z, "south", wide, "@GATE@", frame=LAND["floor"][0], trim=LAND["trim"], wood=LAND["wood"], color=LAND["wool"][0], y=p.plan_feet(site, m, x, z))
@EXTRAS@@YARD@    for i, (x, z, rx, rz) in enumerate(p.beds(PLAN)):                          # green on wide floors
        d.planter(m, x, z, rx, rz, d.fam(LAND["trim"], "slab"), @BED@, seed=i)
    for q in PLAN.of("garden"):                                               # four beds round a birdbath
        for i, (u, v) in enumerate(((-.5, -.45), (.5, .45), (.55, -.5), (-.55, .5))):
            d.@GARDEN@
        d.birdbath(m, round(q.x), round(q.z), LAND["trim"], y=G + q.level + 1)
    for q in PLAN.of("view"):
        d.campfire_ring(m, round(q.x), round(q.z), radius=2, y=G + q.level + 1)

@WALLS@@THINGS@def nature(m, site):
@NATURE@

@ROOFED@
def clear_marks(m):
    """No plant or stone on a tile where players are set down."""
    for x, y, z in m.marks.values():
        for h in (0, 1):
            if m.is_solid(x, y + h, z) and m.name(x, y + h, z).endswith(("_leaves", "_log", "_wall", "_fence")):
                m.set(x, y + h, z, "air")
@HELPERS@'''

HOUSES = '''def dressed(style):
    """A house style in the colour of the wish, when it named one."""
    return d.style_of(style, **LAND.get("dress", {}))


def buildings(m):
    """One house for every zone with the role shop, inn or house. No two have the same roof, height and windows."""
    for i, q in enumerate(PLAN.of("shop", "inn", "house")):
        floors = 1 + (q.role == "inn" or i % 3 == 2)
        rooms = {"shop": ("shop", "bedroom"), "inn": ("tavern", "bunks")}.get(q.role, (("living", "bedroom"), ("workshop", "study"), ("kitchen", "bedroom"), ("library", "bedroom"))[i % 4])
        house = d.house(3, 2, floors, dressed(LAND["house"] if i % 3 != 1 else LAND["second"]), roof=LAND["roofs"][i % len(LAND["roofs"])], profile=("straight", "steep", "bell")[i % 3], jetty=floors > 1 and i % 2 == 0,
                        dormers=1 if i % 4 == 1 else 0, balcony=floors > 1 and i % 2 == 1, windows=(("shutter", "box"), ("bay", "shutter"), ("box", "arch"))[i % 3], rooms=rooms[:floors],
                        sign={"shop": "@SHOP@", "inn": "@INN@"}.get(q.role), seed=3 + i@ROOF@)
        d.place(m, house, q.x, q.z, q.look, y=G + q.level + 1, name=q.name)
'''
CITY = '''def buildings(m):
    """Shop and inn can be entered; the other houses of the plan and the free ground behind them carry closed towers."""
    for i, q in enumerate(PLAN.of("shop", "inn")):
        house = d.house(3, 2, 2, LAND[("house", "second")[i]], rooms=(("shop", "bedroom"), ("tavern", "bunks"))[i], sign=("@SHOP@", "@INN@")[i], seed=3 + i@ROOF@)
        d.place(m, house, q.x, q.z, q.look, y=G + q.level + 1, name=q.name)
    for i, q in enumerate(PLAN.of("house")):
        block(m, q.x, q.z, G + q.level + 14 + i * 5 % 13, i)

'''
CITY_NATURE = '''    """The nature of a city: towers on free ground, lower towards the arrival, and light strips along the kerbs."""
    behind = PLAN.zone("arrival").z
    far = site.wild & p.off_bridges(PLAN, m) & (site.near > 5) & (site.edge > 5) & (site.sight > 13)
    for i, (x, z) in enumerate(d.free_spots(m, far, 34, 9, radius=2, slope=5, clear=8, soil=[LAND["top"], *LAND["rock"]])):
        block(m, x, z, m.ground(x, z) + 9 + round((behind - z) * .22) + i * 7 % 9, i)
    for r in PLAN.routes:
        if r.kind == "road":
            for x, z, _ in d.beside([v[:2] for v in r.points], 3, r.width / 2 - .5, both=True, start=2):
                y = m.ground(x, z) - 1
                if y > 0 and m.name(x, y, z) in LAND["path"] + LAND["floor"]:
                    m.set(x, y, z, "sea_lantern")
'''
NATURE = '''    """Free ground is what the plan leaves over: no road, no house, no water. The view to the landmark stays open."""
    q = PLAN.zone("landmark")
    wild, alone = site.wild & p.off_bridges(PLAN, m), p.away(q.form, m.gx, m.gz) > 11                 # no tree competes with the landmark
    area = int((wild & (site.near > 3)).sum())
    for i, (x, z) in enumerate(d.free_spots(m, wild & alone & (site.near > 5) & (site.sight > 18), int(area * TREES) // @BIG@, 17, slope=3, clear=9, soil=[LAND["top"]])):        # a few giants
        y = m.ground(x, z)
        size = min(1.25 + i % 3 * .25, (m.h - y - 8) / 22)
        @TREE@
    for i, (x, z) in enumerate(d.free_spots(m, wild & (alone | (site.near > 8)) & (site.near > 3) & (site.sight > 12), int(area * TREES) // @MIDDLE@, 9, slope=2, clear=7, seed=1, soil=[LAND["top"]])):       # the woods between them
        size = .55 + i * 5 % 7 * .07
        y = m.ground(x, z)
        if i % 5 == 3:
            d.boulders(m, x, z, 1.4 + i % 3 * .5, seed=i)
@OTHER@        else:
            @TREE@
@SCATTER@'''
SCATTER = '''    d.undergrowth(m, wild & (site.sight > 5), @SHRUBS@, share=.03)
    d.dress_slopes(m, wild)
    for i, (x, z) in enumerate(d.free_spots(m, wild & (site.near < 9), 9, 9, clear=4, seed=2)):                      # small scenes beside the ways
        (lambda: d.flower_bed(m, x, z, 2.6, 2), lambda: d.fallen_log(m, x, z), lambda: d.boulders(m, x, z, 1.2, seed=i), lambda: d.crates(m, x, z))[i % 4]()
    m.scatter(@PLANTS@, .55, wild)
'''

BLOCK = '''
def block(m, x, z, top, seed):
    """One closed city tower: dark walls with a setback, lit window bands, a coloured sign down the front, masts on the roof."""
    low, half = min(m.ground(x + u, z + v) for u in (-3, 3) for v in (-3, 3)) - 2, 3 + seed % 2
    wall, colour = LAND["floor"][seed % 2], LAND["wool"][seed % 2]
    front, step = 1 if z < PLAN.zone("arrival").z else -1, low + round((top - low) * (.55 + seed % 3 * .12))     # signs look at the arrival
    for a, b, r in ((low, step, half), (step, top, half - 1)):
        m.box(x - r, a, z - r, x + r, b, z + r, wall)
        for y in range(a + 4 if a == low else a + 2, b - 1):
            if (y - a) % 4:                                                   # three rows of glass, one of wall
                for i in range(-r + 1, r):
                    for dx, dz in ((i, r), (i, -r), (r, i), (-r, i)):
                        lit = (i * 7 + y * 5 + seed * 3) % 5 < 2
                        m.set(x + dx, y, z + dz, "sea_lantern" if lit else f"{colour}_stained_glass" if (i + y) % 3 else "light_gray_stained_glass")
        m.box(x - r, b, z - r, x + r, b, z + r, LAND["floor"][1])
        for dx in (-r, r):
            for dz in (-r, r):
                m.set(x + dx, b + 1, z + dz, d.fam(LAND["trim"], "wall"))
    side = -1 if seed % 2 else 1
    for y in range(low + 7, step + 1):                                        # the sign: two wide, with a glowing frame
        m.set(x + side * half, y, z + front * (half + 1), f"{colour}_concrete" if (y + seed) % 5 else "pearlescent_froglight")
        m.set(x + side * (half - 1), y, z + front * (half + 1), "black_concrete" if (y * 3 + seed) % 4 else f"{colour}_stained_glass")
    m.box(x - 1, top + 1, z - 1, x + 1, top + 2, z + 1, wall)
    for h in range(3, 6 + seed % 4):
        m.set(x, top + h, z, "lightning_rod[facing=up]")

'''


# Kinds of ground. Each is a few lines at fixed places of make().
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
HARBOUR = '''    for x, z, look in PLAN.spots.get("ship", []) if PLAN.water else []:       # what makes water a harbour
        @SHIP@
    for x, z, look in PLAN.spots.get("boat", []) if PLAN.water else []:
        d.rowboat(m, x, G - 2, z, look)
    lively.ladders(m, PLAN)
    lively.beach(m, PLAN, site)
    lively.quay(m, PLAN, site, LAND)                                      # boards, worn stone, nets, fish: a place where people work
    m.marks["harbour"] = PLAN.at("quay")
'''
BOATS = '''    for x, z, look in PLAN.spots["boat"] if PLAN.water else []:
        d.rowboat(m, x, G - 2, z, look)
'''
CAVE = '''    high = PLAN.top() - G + 6                                               # the vault: a shell of rock over everything
    ceiling = high * np.sqrt(1 - (1 - np.clip(site.edge / 17, 0, 1)) ** 2) + fbm(m.gx, m.gz, 13, 3, seed=9) * 5 * np.clip(site.edge / 17, 0, 1)
    upper = ceiling.copy()
    for _ in range(3):                                                       # thick enough where it falls steeply
        upper = np.maximum.reduce([np.roll(upper, k, axis) for axis in (0, 1) for k in (-1, 0, 1)])
    rock = d.strata(*zip(LAND["rock"], (5, 3, 2, 1.5, 1)))
    for y in range(G - 12, m.h):
        shell = (site.edge > -4) & (y - G > ceiling) & (y - G < upper + 4) & ~site.water
        zs, xs = np.nonzero(shell)
        m.paint(np.full(len(xs), y), zs + m.z0, xs + m.x0, rock, keep=True)
        glow = shell & (y - G < ceiling + 1.5) & (fbm(m.gx, m.gz + y * 3, 6, 2, seed=y // 5) > .5) if y > G + 8 else shell & False
        zs, xs = np.nonzero(glow)                                            # veins that light the hall
        m.paint(np.full(len(xs), y), zs + m.z0, xs + m.x0, "shroomlight" if y % 3 else "ochre_froglight", only={v.partition("[")[0] for v in LAND["rock"]})
    c.brighten(m, PLAN.at("arrival"), target=7, spacing=8)                   # lamps where the paths are still dark
'''
UNDERSEA = '''    R = min(PLAN.reach()) - 9                                                # reef and ruins, then the dome over them
    r = np.hypot(m.gx, m.gz)
    open_floor = site.wild & (site.near > 4) & (r < R - 5)
    for i, (x, z) in enumerate(d.free_spots(m, open_floor & (site.sight > 9), 44, 6, slope=3, clear=7)):
        y = m.ground(x, z)
        if i % 5 == 0:
            broken_column(m, x, y, z, 4 + i % 9, i)
        else:
            coral(m, x, y, z, ("pink", "orange", "magenta", "yellow", "purple", "red")[i % 6], .9 + i % 4 * .3, i)
    floor_y, tufts = m.surface(), np.random.default_rng(5).random(r.shape) < .07      # sea grass: twisting vines need no water
    for iz, ix in zip(*np.nonzero(open_floor & tufts)):
        x, z, y = ix + m.x0, iz + m.z0, int(floor_y[iz, ix])
        if 0 < y and m.name(x, y - 1, z) in (LAND["top"], LAND["soil"]) and m.get(x, y, z) == "air":
            for k in range(1 + (ix * 7 + iz) % 4):
                m.set(x, y + k, z, "twisting_vines_plant" if k < (ix * 7 + iz) % 4 else "twisting_vines[age=25]", keep=True)
    H = m.h - G - 10                                                         # the dome: glass, three blocks of real sea, glass
    ys, zs, xs = np.mgrid[G + 1:m.h, m.z0:m.z0 + m.d, m.x0:m.x0 + m.w]
    far_out = np.sqrt(xs ** 2 + zs ** 2 + ((ys - G) * R / H) ** 2)
    for low, high, pane in ((R, R + 1.7, "glass"), (R + 1.7, R + 4.7, "water"), (R + 4.7, R + 6.4, "light_blue_stained_glass")):
        hit = (far_out >= low) & (far_out < high)
        m.paint(ys[hit], zs[hit], xs[hit], pane)
    for i in range(18):                                                      # fish between the panes
        turn, up, out = i * 2.4, .2 + .07 * (i % 6), R + 3.2
        d.creature(m, out * np.cos(turn) * np.cos(up), G + out * np.sin(up) * H / R, out * np.sin(turn) * np.cos(up), ("tropical_fish", "squid", "tropical_fish", "cod")[i % 4], yaw=i * 40, still=False)
'''
UNDERSEA_LIGHT = '''    R, H = min(PLAN.reach()) - 9, m.h - G - 10                               # the sea swallows daylight: invisible lights keep the city bright
    for x in range(-R, R + 1, 5):
        for z in range(-R, R + 1, 5):
            for y in range(G + 4, G + H - 3, 6):
                if np.sqrt(x * x + z * z + ((y - G) * R / H) ** 2) < R - 2:
                    m.set(x, y, z, "light[level=15]", keep=True)
'''
WALLS = '''    stone = c.order_of("castle", body=mix((LAND["floor"][0], 5), (LAND["floor"][1], 1)), dark=LAND["floor"][1], edge=LAND["trim"], floor=LAND["floor"][0], light="sea_lantern", bars="iron_bars")
    for a, b, level in PLAN.walls:                                           # the wall round the compound, one gate in the south
        c.curtain_wall(m, [a, b], 7, order=stone, gate=(0, a[1]) if a[1] == b[1] > 0 else None, base=G + level + 1)
        if a[1] == b[1]:
            for x, z in (a, b):                                              # a tower on every corner
                d.place(m, d.tower(4, 2, d.style_of(LAND["tower"], **LAND.get("dress", {})), rooms=("guard", "storage"), cap="cone", balcony=False, seed=abs(x) + 5), x, z, "north" if z > 0 else "south", y=G + level + 1)
'''
LIQUID = {"infernal": "ember", "winter": "ice", "holiday": "ice"}
GATE = {"sakura": "torii", "oriental": "arch", "hoian": "tamquan", "modern": "pylon", "scifi": "pylon", "undersea": "pylon", "nordic": "beam", "harvest": "beam", "western": "beam", "reed": "beam", "garden": "beam", "mushroom": "beam", "harbour": "beam"}
ROOFS = {"sakura": ("pagoda", "hip", "pagoda"), "desert": ("flat", "gable"), "oriental": ("flat", "hip"), "cloud": ("hip", "gable"), "castle": ("gable", "hip", "cross"), "western": ("gable", "flat", "gable")}
SHRUBS = {"cherry": ("cherry_leaves", "azalea_leaves", "flowering_azalea_leaves"), "maple": ("oak_leaves", "dark_oak_leaves"), "fir": ("spruce_leaves", "spruce_leaves"), "palm": ("jungle_leaves", "azalea_leaves"), "jungle": ("jungle_leaves", "azalea_leaves", "oak_leaves"), "elder": ("dark_oak_leaves", "pale_oak_leaves"),
          "toadstool": ("azalea_leaves", "flowering_azalea_leaves", "oak_leaves"), "birch": ("birch_leaves", "azalea_leaves")}


def suits(preset: dict) -> tuple:
    """Layouts for a setting, the usual one first. The ground decides before the setting does, and "a small map" before both."""
    if preset.get("small"):
        return ("cove",) if "harbour" in preset["land"]["ground"] else ("yard",)
    return next((v for k, v in LAYOUTS_ON.items() if k in preset["land"]["ground"]), None) or LAYOUTS_OF.get(preset.get("name"), LAYOUTS_OF["neutral"])


def offers(preset: dict, now: str | None = None) -> list[str]:
    """Every layout worth showing for this project: the one it has, the usual ones, a lake for a harbour, and the small one."""
    grounds = preset["land"]["ground"]
    usual = suits({**preset, "small": False})
    wet = "harbour" in grounds or usual == ("harbour",)
    return list(dict.fromkeys([*([now] if now in map_plan.LAYOUTS else []), *suits(preset), *usual, *(("cove", "ring") if wet else ("yard",))]))


def choose(preset: dict, key: str) -> str:
    """What the wish names; otherwise one of suits(), by a number made from the project's name, the usual one twice as often."""
    fits, asked = suits(preset), preset["land"].get("layout")
    if preset.get("small"):
        return fits[0]
    said = {w.lower() for words in preset.get("heard", {}).values() for w in words}
    if asked == "terraces" and said & {"stairs", "stairway", "bậc thang", "bac thang"}:       # a stair to climb, not a hillside of fields
        return "stairway"
    rural = any(w.startswith(("làng quê", "lang que", "nông thôn", "nong thon")) for w in said) and asked in (None, "plaza")
    if (rural or not asked and said & {"village", "làng", "lang"}) and not {"harbour", "undersea", "cave", "island"} & set(preset["land"]["ground"]):
        return "village"
    return asked or (fits[0], *fits)[zlib.crc32(key.encode()) % (len(fits) + 1)]


def plan_of(preset: dict, key: str, layout: str | None = None) -> map_plan.Plan:
    land = preset["land"]
    seed = zlib.crc32(f"{key}/{preset.get('name')}".encode()) % 9973
    plan = map_plan.make(layout or choose(preset, key), seed, mountain="mountain" in land["ground"], closed="undersea" in land["ground"], village="village" in land["extra"], market=bool(land.get("market")))
    plan.zone("landmark").high = SMALLER[land["landmark"]][1] if plan.layout in map_plan.SMALL and land["landmark"] in SMALLER else HIGH[land["landmark"]]
    for thing in land.get("things", []):
        if place := places.FEATURES.get(thing, {}).get("PLACE"):
            map_plan.add_place(plan, *place)
    if plan.spots.get("npc") and (beside := map_plan.greeter(plan)):
        plan.spots["npc"] = [(*beside, *plan.spots["npc"][0][3:]), *plan.spots["npc"][1:]]
    if land["landmark"] == "spire":                                             # a city has towers where others have crags
        plan.rocks = [(form, round(high * .35)) for form, high in plan.rocks]
    return plan


def source(preset: dict, namespace: str, title: str, language: str = "en", layout: str | None = None) -> str:
    look = preset["land"]
    grounds, things, name = look.get("ground", []), look.get("things", []), preset.get("name", "")
    preset.setdefault("unused", [])
    plan = plan_of(preset, f"{namespace}/{title}", layout)
    if preset.get("small") and plan.layout in map_plan.SMALL and look.get("layout"):      # a small map has one shape, so say that the street or the lake is not there
        gone = preset.setdefault("heard", {}).pop(f"layout {look['layout']}", [])
        preset["unused"] += [w for w in gone if not any(w in ws for ws in preset["heard"].values())]
    if "village on the map" in preset.setdefault("heard", {}) and plan.layout not in ("village", "plaza") and not {"smith", "farmhouse"} & {q.name for q in plan.zones}:
        preset["unused"] += preset["heard"].pop("village on the map")           # no room for more houses: say so instead of claiming a village
    for t in things:                                                           # the same for a railway or a field without room
        if places.FEATURES.get(t, {}).get("PLACE", ("",))[0] not in ("", *(q.name for q in plan.zones)):
            preset["unused"] += preset["heard"].pop(f"{t} on the map", [])
    city, tree = look["landmark"] == "spire", look["tree"]
    land = {k: (list(v) if isinstance(v, tuple) else v) for k, v in look.items() if k in ("house", "second", "tree", "top", "soil", "rock", "floor", "path", "trim", "glow", "wool", "goods", "lamp", "dress")}
    if city or tree not in (*map_details.SPECIES, "palm", "fir"):
        del land["tree"]                                                        # nothing reads it: these trees are functions of the file
    if "field" in {q.role for q in plan.zones}:
        land["crop"] = "rice" if look["house"] in ("hoian", "oriental", "sakura") else "wheat"
    land["wood"] = look.get("wood", {"undersea": "warped", "cloud": "birch", "candy": "cherry", "hoian": "dark_oak", "clinic": "dark_oak", "night": "dark_oak", "castle": "oak", "dwarven": "dark_oak"}.get(look["house"], "spruce"))
    land["tower"] = {"nordic": "night", "harbour": "stone", "reed": "stone", "modern": "scifi", "hoian": "harbour", "western": "stone", "candy": "elven", "mushroom": "stone", "cloud": "elven", "clinic": "ruin"}.get(look["house"], look["house"])
    land["roofs"] = ["flat"] if city else list(ROOFS.get(look["house"], ("gable", "cross", "hip")))
    bay = plan.layout in ("harbour", "cove")
    land["liquid"] = "water" if bay else LIQUID.get(name, "water")
    if land["liquid"] == "water" and "mountain" in grounds and look["top"] == "snow_block":
        land["liquid"] = "ice"
    land["rock"] += {"stone": ["mossy_cobblestone", "cobblestone"], "sandstone": ["smooth_sandstone", "cut_sandstone"], "deepslate": ["cobbled_deepslate", "smooth_basalt"], "blackstone": ["smooth_basalt", "gilded_blackstone"], "terracotta": ["brown_terracotta", "red_sandstone"], "calcite": ["diorite", "smooth_quartz"], "prismarine": ["prismarine_bricks", "tuff"]}.get(land["rock"][0], [])
    if bay and name != "cyberpunk":
        land["pier"] = "boards"
    if city or land["liquid"] == "ember":
        land["bridges"] = "stone"                                               # otherwise the narrow ones are of wood
    leafy = look["top"] in ("grass_block", "podzol", "snow_block")
    plants = '[("dead_bush", 1)]' if look["top"] in ("sand", "red_sand") else '[("fern", 4), ("short_grass", 4), ("large_fern", 1)]' if tree in ("jungle", "elder") else '[("short_grass", 6), ("fern", 1), ("oxeye_daisy", 1), ("tall_grass", 1), ("azure_bluet", 1)]'
    scatter = SCATTER.replace("@PLANTS@", plants).replace("@SHRUBS@", repr(SHRUBS.get(tree, ("oak_leaves", "azalea_leaves")))) if leafy else f"    m.scatter({plants}, .3, wild, on=(LAND['top'],))\n" if look["top"] in ("sand", "red_sand") else ""
    many = "forest" in look.get("extra", [])
    nature = NATURE.replace("@TREE@", places.TREES.get(tree, 'd.any_tree(m, x, y, z, LAND["tree"], size, seed=i)')).replace("@SCATTER@", scatter).replace("@BIG@", "700" if many else "1300").replace("@MIDDLE@", "140" if many else "330")
    if tree == "coral":
        nature = '    return                                                                 # the reef comes with the sea, below\n'
    if city:
        nature = CITY_NATURE
    late = "".join(places.FEATURES[t].get("ROOFED", "") for t in things if t in places.FEATURES and not (t == "clouds" and {"cave", "undersea"} & set(grounds)))
    late += (CAVE if "cave" in grounds else "") + (UNDERSEA if "undersea" in grounds else "")
    market = places.FLOATING_MARKET if plan.layout == "harbour" else places.FLOATING_MARKET.replace(places.BOATS_AT, "((-8, 23), (9, 12), (-8, 11), (9, 23))")
    boats = market if "floating market" in things and bay else HARBOUR if bay else BOATS if plan.spots.get("boat") and land["liquid"] == "water" else ""
    if "harbour" in grounds and not bay:
        boats += '    m.marks["harbour"] = PLAN.at("north court")\n'
    fall = '''    for x, z, look, top, low in PLAN.spots["fall"]:                           # water from the upper terrace into the pool
        d.waterfall(m, x, z, look, G + top, G + low, 3)
''' if plan.spots.get("fall") and land["liquid"] == "water" else ""
    air = max([places.FEATURES[t].get("AIR", 0) for t in things if t in places.FEATURES] or [0])
    zoom = "1" if plan.layout in map_plan.SMALL else "1.2"
    views = [f'"25:24:{zoom}"', f'"205:32:{zoom}"', '"!spawn"', "*p.views(PLAN)", '"top:.85"']
    if look.get("sky") == "#131B31":                                         # a night of its own: lamps lit, no sun on the houses
        views = ['"25:24:1.2!night"', '"205:32:1.2!night"', '"!spawn!night"', '*[v + "!night" for v in p.views(PLAN)]', '"top:.85!night"']
    if "undersea" in grounds:                                                # look into the dome, and once at it
        views = ['"25:48:1.15!cut=88"', '"205:48:1.15!cut=88"', '"!spawn"', "*p.views(PLAN)", '"top!cut=92"', '"205:18"']
    if "cave" in grounds:                                                    # from outside a closed vault shows only rock
        cut = plan.G + 32
        views = [f'"25:40!cut={cut}!bright"', f'"205:42!cut={cut}!bright"', '"!spawn!bright"', '*[v + "!bright" for v in p.views(PLAN)]', f'"top!cut={cut}!bright"']
    words = ("Cửa Hàng", "Quán Trọ", "Sinh Tồn", "Đấu Trường", "Chào mừng!", "Gõ", "Kho báu") if language == "vi" else ("Shop", "Tavern", "Survival", "Arena", "Welcome!", "Type", "Vote")
    follow = '"Đi theo", "ánh đèn"' if language == "vi" else '"Follow", "the lamps"'
    touch = '"Chạm vào đây", "để mở menu"' if language == "vi" else '"Touch here", "for the menu"'
    vi, (keeper, *sellers), animals = language == "vi", HOSTS.get(name, HOSTS["neutral"]), ANIMALS.get(name, ("cat", "chicken"))
    pairs = lambda rows: "(" + ", ".join(f"({json.dumps(who, ensure_ascii=False)}, {json.dumps(role, ensure_ascii=False)})" for who, role in rows) + ")"
    folk = {"INNKEEPER": pairs([(keeper[0], "Chủ quán trọ" if vi else "Innkeeper")])[1:-1], "SELLERS": pairs([(who[0], "Bán hàng" if vi else "Seller") for who in sellers]), "ANIMALS": json.dumps(animals).replace("[", "(").replace("]", ")"), "PET": "cat", "GUIDE": "Người dẫn đường" if vi else "Guide"}
    leaf = SHRUBS.get(tree, ("oak_leaves", "azalea_leaves"))
    bed = f'"{look["top"]}", "{leaf[-1]}"'
    other = {"cherry": "birch", "oak": "birch", "birch": "oak", "maple": "birch", "jungle": "willow", "elder": "willow", "palm": "jungle", "toadstool": "oak"}.get(tree)      # one tree in five is another kind
    nature = nature.replace("@OTHER@", f'''        elif i % 5 == 1:
            d.grand_tree(m, x, y, z, "{other}", size, seed=i)
''' if other else "")
    sign = LANDMARKS[look["landmark"]]
    if plan.layout in map_plan.SMALL and look["landmark"] in SMALLER:
        for usual, smaller in SMALLER[look["landmark"]][0]:
            sign = sign.replace(usual, smaller)
    called = sign + late + nature
    zones = {q.name for q in plan.zones}
    yard = "".join(places.FEATURES[t]["YARD"] for t in things if "YARD" in places.FEATURES.get(t, ()) and places.FEATURES[t]["PLACE"][0] in zones)
    yard += places.VILLAGE if plan.spots.get("tree") else ""
    square = "    lively.square(m, PLAN, site, LAND)                                     # worn stone, a fountain, what people leave standing about\n" if plan.layout == "yard" else ""
    helpers = "".join(code for key, code in places.HELPERS.items() if key + "(" in called)
    values = {"PLAN": plan.text(), "LAND": "{\n" + "".join(f'    "{k}": {json.dumps(v)},\n' for k, v in land.items()) + "}", "SKY": look["sky"], "VIEWS": ", ".join(views), "HEIGHT": "", "SNOW": ', snow=G + 22' if look["top"] == "snow_block" or "mountain" in grounds and tree == "fir" else "",
              "AIR": "", "WALLS": WALLS if plan.walls else "", "THINGS": boats + fall, "ROOFED": late, "LAST": UNDERSEA_LIGHT if "undersea" in grounds else "", "BIOME": "lukewarm_ocean" if "undersea" in grounds else look["biome"],
              "LANDMARK": sign, "SHIP": 'lively.boat(m, x, G - 2, z, look, sail=LAND["wool"][1], stripe=LAND["wool"][0])' if plan.layout in map_plan.SMALL else 'd.ship(m, x, G - 2, z, look, 21, sail=LAND["wool"][1], stripe=LAND["wool"][0])',
              "BANDS": {"white": "red", "black": "black"}.get(land["wool"][0], land["wool"][0]) if look.get("dress") else "red", "LIVELY": "import map_lively as lively\n" if "lively." in sign + boats + square else "", "BUILDINGS": CITY if city else HOUSES, "ROOF": ', roof="flat", parapet="glass", chimney=False, extras=()' if city else "", "PORTAL": {"torii": "moon", "tamquan": "moon", "beam": "beam"}.get(GATE.get(look["house"]), "arch"), "GATE": GATE.get(look["house"], "arch"),
              "FURNITURE": "", "EXTRAS": square, "YARD": yard, "TREES": "TREES = 1.0                                                            # 2 = twice as many trees and rocks, .5 = half\n" if "TREES" in nature else "", "FOLLOW": follow, "TOUCH": touch, "GARDEN": 'flower_bed(m, q.x + u * q.rx, q.z + v * q.rz, 2.6, 2, seed=i)' if leafy else 'planter(m, round(q.x + u * q.rx), round(q.z + v * q.rz), 2, 2, d.fam(LAND["trim"], "slab"), LAND["top"], "azalea_leaves", seed=i)', "BED": bed, "NATURE": nature, "HELPERS": (REEF if "undersea" in grounds else "") + (BLOCK if city else "") + helpers, "TITLE": title.replace("\\", "").replace('"', "'"), "NS": namespace, **folk, **dict(zip(("SHOP", "INN", "SURVIVAL", "ARENA", "HELLO", "TYPE", "CRATE"), words))}
    for key, name, text, given in (("WALLS", "compound_wall", "The wall round the place, with its gate and towers.", "m"), ("THINGS", "on_the_water", "What makes the water of this map a place of its own.", "m, site"), ("ROOFED", "only_here", "What only this setting has. It runs after the trees, over everything that stands.", "m, site")):
        code = values[key]
        values[key + "?"] = f"    {name}({given})\n" if code else ""
        values[key] = f'def {name}({given}):\n    """{text}"""\n{code}\n\n' if code else ""
    out = HEAD
    if air:
        out = out.replace("PLAN.new_map(@HEIGHT@)", f"PLAN.new_map(air={air})")
    for _ in range(2):                                                       # pieces contain marks of their own
        for key, value in values.items():
            out = out.replace(f"@{key}@", value)
    return out.rstrip() + "\n"
