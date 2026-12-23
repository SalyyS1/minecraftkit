"""What gives a small map life: a lighthouse, a moored boat, a quay or a square with work on it, a beach, and the broad rock below a small island.

    import map_lively as lively
    lively.lighthouse(m, x, G + 1, z, colour="red")          slim, banded, a lamp on top; furnished, with a stair inside
    lively.boat(m, x, G - 2, z, "south", sail="white")       15 long with one mast; y = height of the water surface block
    lively.quay(m, PLAN, site, LAND)                         boards along the water, worn stone, a compass, bollards, nets, fish, crates
    lively.square(m, PLAN, site, LAND)                       the same for a yard without water: a fountain, a cart, crates, green
    lively.beach(m, PLAN, site)                              sand where low ground meets the water
    python map_lively.py out.schem                           one of each, to look at

y is the first free block above the ground, like everywhere in map_details. LAND is the material table of a spawn.py.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import map_details as d  # noqa: E402
from map_builder import Map, fbm, grow, mix, rand, smooth, value_noise  # noqa: E402


# ---------------------------------------------------------------- the rock below
def broad_rock(m: Map, edge, level, depth=15, seed=0):
    """Underside of a small floating island: a wide bowl in ledges with a few blunt knobs, no spike. Returns the lowest block per column."""
    reach = float(edge.max())
    core = np.clip(edge / reach, 0, 1)
    low = 3 + depth * core ** .62 + fbm(m.gx, m.gz, 12, 3, seed=m.seed + seed + 20) * 4 * core ** .3
    low += 5 * smooth(.35, .75, value_noise(m.gx / 9, m.gz / 9, seed=m.seed + seed + 4)) * smooth(.15, .5, core)      # knobs
    low += 1.6 * np.sin(low * .95 + value_noise(m.gx / 8, m.gz / 8, seed=m.seed + seed + 9) * 3)                       # broken into ledges
    lip = level + 5 * (1 - smooth(0, 8, edge))                                 # the rim gets thin instead of ending in a wall
    return np.clip(lip - low, 1, level + 5)


def lights_below(m: Map, below, where, gap=8, seed=0) -> int:
    """Lanterns on chains and glowing stones under an island. Daylight does not get there, and without them the underside is a black hole."""
    solid = m.a > 0
    under = solid.copy()
    under[1:] &= ~solid[:-1]
    spots = np.argwhere(under[4:below - 1] & where) + (4, 0, 0)
    out: list[tuple] = []
    for y, z, x in spots[np.argsort(rand(spots[:, 2], spots[:, 1], seed=m.seed + seed))].tolist():
        if any(abs(x - a) + abs(z - b) < gap * 1.4 for a, b in out):
            continue
        X, Z = x + m.x0, z + m.z0
        if len(out) % 3 == 2:
            m.blob(X, y, Z, 1.5, 1.8, 1.5, mix(("ochre_froglight", 2), ("calcite", 2), ("amethyst_block", 1), size=1.5), rough=.4)
        else:
            for k in range(1, 1 + (len(out) * 5) % 4):
                m.set(X, y - k, Z, "iron_chain[axis=y]")
            m.set(X, y - 1 - (len(out) * 5) % 4 if len(out) * 5 % 4 else y - 1, Z, "lantern[hanging=true]")
        out.append((x, z))
    return len(out)


# ---------------------------------------------------------------- lighthouse and boat
def lighthouse(m: Map, x, y, z, look="south", colour="red", floors=3, radius=4, name="lighthouse"):
    """A slim round tower in white and one colour, about 30 high with three floors and 42 with five. The lamp shines."""
    H = 6
    walls = d.bands(("smooth_quartz", H - 1), (f"{colour}_concrete", H - 1), ("white_concrete", H), (f"{colour}_concrete", H - 1), ("white_concrete", 99), y0=4)
    style = d.style_of("harbour", base=mix(("stone_bricks", 3), ("andesite", 1), ("cobblestone", 1)), wall=walls, roof=mix(("mangrove", 1)), trim="stone_brick", wood="dark_oak", frame="stripped_dark_oak_log", floor="spruce_planks")
    d.place(m, d.tower(radius, floors, style, rooms=("storage", "guard", "study"), cap="beacon", balcony=True, taper=.035, seed=2), x, z, look, y=y, name=name)


def boat(m: Map, x, y, z, look="south", sail="white", stripe="red", wood="spruce", dark="dark_oak"):
    """A fishing sailer 15 long with one mast: y = height of the water surface block, bow towards `look`. One can walk on deck."""
    s, n = d.Side(m, x, y, z, look), 7
    wide = lambda o: 2.6 * (1 - max(0, (o - 1) / 7.5) ** 2) if o > 1 else 2.6 - max(0, -o - 5) * .5      # noqa: E731
    for o in range(-n, n + 1):
        w = wide(o)
        rise = int(o > 4) + int(o > 6) + int(o < -5)
        for u in range(-3, 4):
            if abs(u) > w + .35:
                continue
            side = abs(u) > w - .65 or abs(o) == n
            for h in range(-9, 0):                                             # weeds that reach up to the hull would be cut off and leave a hole in the water
                if s.get(u, h, o).partition("[")[0] in ("kelp", "kelp_plant", "seagrass", "tall_seagrass"):
                    s(u, h, o, "water")
            s(u, -2, o, f"{dark}_planks") if abs(u) <= w * .4 else None
            s(u, -1, o, f"{dark}_planks") if abs(u) <= w * .85 else None
            s(u, 0, o, f"{dark}_planks")
            s(u, 1, o, f"{stripe}_terracotta" if side else f"{wood}_planks")
            s(u, 2, o, f"{dark}_planks" if side else "air")
            for h in range(3, 7):
                s(u, h, o, "air")
            for h in range(1, rise + 1):                                     # bow and stern are higher
                s(u, 2 + h, o, f"{dark}_planks" if side else "air")
            if side:
                s(u, 3 + rise, o, f"{dark}_slab")
    for o in (-1, 0):                                                          # an open side to step ashore on both sides
        for u in (-3, 3):
            s(u, 2, o, "air"), s(u, 3, o, "air")
    for u in (-1, 0, 1):                                                       # the cabin at the stern
        for o in range(-5, -2):
            for h in (2, 3):
                rim = abs(u) == 1 or o == -5
                s(u, h, o, ("glass_pane" if h == 3 and o == -4 else f"{wood}_planks") if rim else "air")
            s(u, 4, o, f"{dark}_slab")
    s(0, 2, -5, "barrel[facing=@]"), s(0, 3, -5, "lantern")
    s(1, 2, 4, "barrel[facing=up]"), s(-1, 2, 4, "composter[level=8]"), s(1, 2, -2, "chest[facing=@]")
    for h in range(2, 16):                                                     # mast, sail with two bands, a pennant
        s(0, h, 1, f"stripped_{dark}_log[axis=y]")
    for low, high, half in ((5, 10, 4), (11, 14, 2)):
        for u in range(-half, half + 1):
            s(u, high, 1, f"stripped_{wood}_log[axis=>]")
            for h in range(low, high):
                belly = 1 + round(1.4 * math.sin((h - low + .6) / (high - low) * math.pi) * (1 - (u / (half + 1)) ** 2))
                s(u, h, 1 + belly, f"{stripe if (h - low) in (2, 3) and half == 4 else sail}_wool")
    s(0, 16, 1, f"{dark}_fence"), s(1, 16, 1, f"{stripe}_wool"), s(2, 16, 1, f"{stripe}_wool")
    for k in range(3):                                                         # the bowsprit
        s(0, 5 + k // 2, n + k, f"{dark}_fence" if k else f"{dark}_planks")
    s(0, 4, n, f"{dark}_planks")
    return s


# ---------------------------------------------------------------- work on the quay
def bollard(m, x, z, y=None):
    """A mooring post with its rope."""
    y = m.ground(x, z) if y is None else y
    m.set(x, y, z, "polished_blackstone_wall"), m.set(x, y + 1, z, "polished_blackstone_slab")


def fish_rack(m, x, z, look="south", y=None):
    """Fish drying on a pole, a barrel of salt below."""
    s = d.spot(m, x, z, look, y)
    if not s:
        return
    for u in (-2, 2):
        s(u, 0, 0, "spruce_fence"), s(u, 1, 0, "spruce_fence"), s(u, 2, 0, "spruce_fence")
    for u in (-1, 0, 1):
        s(u, 2, 0, "spruce_fence")
    for u, what in ((-1, "cod"), (0, "salmon"), (1, "cod")):
        d.item(m, *s.at(u, 1, 0), what, yaw=0 if look in ("south", "north") else 90, scale=.8, flat=False)
    s(0, 0, 0, "barrel[facing=up]")


def lobster_pots(m, x, z, look="south", y=None):
    """Traps in a pile with a buoy."""
    s = d.spot(m, x, z, look, y)
    if not s:
        return
    s(0, 0, 0, "scaffolding"), s(1, 0, 0, "scaffolding"), s(0, 1, 0, "scaffolding")
    s(1, 1, 0, "red_carpet"), s(0, 0, 1, "white_wool"), s(0, 1, 1, "red_carpet")


def crane(m, x, z, look="south", y=None, wood="dark_oak"):
    """A wooden crane that holds a crate over the water in front of it."""
    s = d.spot(m, x, z, look, y)
    if not s:
        return
    for u, o in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        s(u, 0, o, f"{wood}_stairs[facing={'<' if u > 0 else '>' if u < 0 else '@' if o < 0 else '!'}]")
    for h in range(7):
        s(0, h, 0, f"stripped_{wood}_log[axis=y]")
    for o in range(-2, 5):
        s(0, 7, o, f"stripped_{wood}_log[axis=@]")
    s(0, 6, 1, f"{wood}_stairs[facing=!,half=top]"), s(0, 6, -1, f"{wood}_stairs[facing=@,half=top]")
    s(0, 6, -2, "barrel[facing=up]")
    for h in (6, 5, 4):
        s(0, h, 4, "iron_chain[axis=y]")
    s(0, 3, 4, "barrel[facing=up]")


def anchor(m, x, z, look="south", y=None):
    """An old anchor on a stone foot: the sign of the place."""
    s = d.spot(m, x, z, look, y)
    if not s:
        return
    for u in (-1, 0, 1):
        for o in (-1, 0, 1):
            s(u, 0, o, "polished_andesite_slab" if u or o else "polished_andesite")
    for h in range(1, 6):
        s(0, h, 0, "iron_block" if h == 1 else "polished_deepslate_wall")
    for u, h in ((-1, 1), (1, 1), (-2, 2), (2, 2)):
        s(u, h, 0, "polished_deepslate_wall" if abs(u) == 2 else "polished_deepslate")
    for u in (-1, 1):
        s(u, 4, 0, "polished_deepslate_wall")


def compass(m, x, y, z, light="smooth_quartz", dark="dark_prismarine", rim="polished_andesite", r=4):
    """A compass rose in the floor: y is the height of the floor block itself."""
    for u in range(-r, r + 1):
        for o in range(-r, r + 1):
            far, a, b = math.hypot(u, o), abs(u), abs(o)
            if far > r + .3:
                continue
            m.set(x + u, y, z + o, light if min(a, b) == 0 or max(a, b) == 1 else dark if a == b or far > r - .7 else rim)
    m.set(x, y, z, "sea_lantern")


def _free(m, x, y, z, r=1) -> bool:
    """Level, empty ground of this height round x, z?"""
    return all(m.is_solid(x + u, y - 1, z + o) and not m.is_solid(x + u, y, z + o) and not m.is_solid(x + u, y + 1, z + o) for u in range(-r, r + 1) for o in range(-r, r + 1))


def worn_floors(m: Map, plan, site, land) -> None:
    """Bare paving gets a history: boards along the water, joints, patches where the stone was mended or sank."""
    from map_plan import away
    wood, wet, first = land["wood"], site.water, land["floor"][0]
    old = {"smooth_sandstone": mix(("cut_sandstone", 3), ("sandstone", 3), ("polished_andesite", 1), size=1.4), "gray_concrete": mix(("light_gray_concrete", 1), ("polished_andesite", 1), ("gray_concrete_powder", 2), size=1.4),
           "oak_planks": mix(("spruce_planks", 3), ("stripped_oak_wood", 2), size=1.4)}.get(first, mix((land["path"][0], 3), (land["floor"][1], 2), (land["path"][1], 1), size=1.4))
    near, shoreline = wet, np.zeros(wet.shape, int)                            # blocks to the water, 1 or 2
    for k in (1, 2):
        near = grow(near, 1)
        shoreline[(shoreline == 0) & near & ~wet] = k
    n = value_noise(m.gx / 3.2, m.gz / 3.2, seed=m.seed + 61)
    paved = [i for i, s in enumerate(m.palette) if s.partition("[")[0] in {first, *d.AGED.get(first, ())}]
    for q in plan.of("plaza", "pier", "view", "portals", "arrival", "landmark"):
        y, inside = plan.G + q.level, (away(q.form, m.gx, m.gz) <= np.where(shoreline == 1, 1.6, .5)) & (site.edge > 0) & ~wet      # with the edge of the wall that holds the quay
        for iz, ix in np.argwhere(inside & np.isin(m.a[y], paved) | inside & (shoreline > 0) & (m.a[y] > 0)).tolist():
            x, z = ix + m.x0, iz + m.z0
            if shoreline[iz, ix] and q.role != "landmark":
                m.set(x, y, z, f"stripped_{wood}_log[axis={'x' if q.rx >= q.rz else 'z'}]" if shoreline[iz, ix] == 1 else f"{wood}_planks")
            elif n[iz, ix] > .18:
                m.set(x, y, z, d.pick(old, x, y, z))
            elif q.shape == "box" and (x % 7 == 3 or z % 6 == 2) and n[iz, ix] > -.75:      # joints, broken where the ground sank
                m.set(x, y, z, land["floor"][1])


def set_down(m: Map, plan, q, things, taken, wet=None) -> int:
    """Puts things on the rim of a zone, in order: [(free blocks round it, "water" when it needs water in front, call(x, y, z, look)), ...]. Never on a way,
    before a door, in the view, or beside another thing. taken: places in use, made longer. Returns how many found a place."""
    from map_plan import along, away
    one = lambda form, x, z: float(away(form, np.float64(x), np.float64(z)))   # noqa: E731
    a, b, y, count = plan.zone("arrival"), plan.zone("landmark"), plan.G + q.level + 1, 0
    doors = [(o.x + {"east": o.rx + 1, "west": -o.rx - 1}.get(o.look, 0), o.z + {"south": o.rz + 1, "north": -o.rz - 1}.get(o.look, 0)) for o in plan.of("shop", "inn", "house")]

    def fits(x, z, r) -> bool:
        return _free(m, x, y, z, r) and all(math.hypot(x - u, z - v) >= 4.5 for u, v in taken) and all(math.hypot(x - u, z - v) >= 5 for u, v in doors) \
            and all(one(k.form, x, z) > 1.5 for k in plan.routes) and float(along([(a.x, a.z), (b.x, b.z)], np.array([float(x)]), np.array([float(z)]))[0][0]) > 5
    rim = [(x, z) for x in range(round(q.x - q.rx) + 2, round(q.x + q.rx) - 1) for z in range(round(q.z - q.rz) + 2, round(q.z + q.rz) - 1) if -4 <= one(q.form, x, z) <= -1]
    rim.sort(key=lambda v: float(rand(v[0], v[1], seed=m.seed + 8)))
    for room, where, build in things:
        for x, z in rim:
            if where == "water" and (wet is None or not wet[max(0, z - m.z0):z - m.z0 + 5, x - m.x0].any()):
                continue
            if fits(x, z, room):
                build(x, y, z, "south" if q.shape == "box" else ("west" if x > q.x else "east") if abs(x - q.x) > abs(z - q.z) else "north" if z > q.z else "south")
                taken.append((x, z))
                count += 1
                break
    return count


def _taken(m, plan) -> list:
    from map_plan import occupied
    return [*occupied(plan), *((v[0], v[2]) for v in m.marks.values())]


def quay(m: Map, plan, site, land) -> int:
    """Turns bare paving beside the water into a working quay: worn floors, a compass, bollards, a crane, nets, fish, crates, green. Call it after the
    houses and stalls. Returns how many things were set down."""
    worn_floors(m, plan, site, land)
    wood, taken, count = land["wood"], _taken(m, plan), 0
    green = (1, "", lambda x, y, z, look: d.planter(m, x, z, 1, 1, d.fam(land["trim"], "slab"), "grass_block", "azalea_leaves", y=y))
    for q in plan.of("plaza"):
        y = plan.G + q.level + 1
        if min(q.rx, q.rz) >= 5:                                               # the rose where one steps off the pier
            compass(m, round(q.x), y - 1, round(q.z))
        from map_plan import away
        for iz, ix in sorted(np.argwhere((away(q.form, m.gx, m.gz) <= 1.6) & grow(site.water, 1) & ~site.water).tolist()):
            x, z = ix + m.x0, iz + m.z0
            if (x + z) % 5 == 0 and _free(m, x, y, z, 0) and all(math.hypot(x - u, z - v) >= 4 for u, v in taken) and all(float(away(r.form, np.float64(x), np.float64(z))) > 1 for r in plan.routes):
                bollard(m, x, z, y)
                taken.append((x, z))
        count += set_down(m, plan, q, [(2, "water", lambda x, y, z, look: crane(m, x, z, look, y)), (2, "", lambda x, y, z, look: d.net_rack(m, x, z, look, wood, y)), (2, "", lambda x, y, z, look: fish_rack(m, x, z, look, y)), green,
                                       (1, "", lambda x, y, z, look: lobster_pots(m, x, z, look, y)), (1, "", lambda x, y, z, look: d.crates(m, x, z, look, y=y)), green,
                                       (1, "", lambda x, y, z, look: d.crates(m, x, z, "north", ("barrel[facing=up]", "barrel[facing=up]", "scaffolding", "composter[level=8]"), y=y))], taken, site.water)
    for q in plan.of("portals"):
        count += set_down(m, plan, q, [(1, "", lambda x, y, z, look: anchor(m, x, z, look, y)), green], taken)
    return count


def fountain(m: Map, x, y, z, land) -> None:
    """A low round basin with a light in the middle; ice or embers where the setting has no water. One sees over it."""
    trim, inside = land["trim"], {"ember": "shroomlight", "ice": "packed_ice"}.get(land.get("liquid"), "water")
    for u in range(-3, 4):
        for o in range(-3, 4):
            far = math.hypot(u, o)
            if far > 3.4:
                continue
            m.set(x + u, y - 1, z + o, land["floor"][1])
            if far > 2.4:
                look = ("west" if u > 0 else "east") if abs(u) > abs(o) else ("north" if o > 0 else "south")
                m.set(x + u, y, z + o, d.fam(trim, "stairs") + f"[facing={look}]" if abs(u) != abs(o) else d.fam(trim, "slab"))
            else:
                m.set(x + u, y, z + o, inside if u or o else d.fam(trim))
    m.set(x, y + 1, z, d.fam(trim, "wall")), m.set(x, y + 2, z, f"{land['glow']}_stained_glass"), m.set(x, y + 3, z, d.fam(trim, "slab"))
    for u, o in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        m.set(x + u, y - 1, z + o, "sea_lantern")


def square(m: Map, plan, site, land) -> int:
    """The same for a yard without water: worn floors, a fountain in the middle, and what people leave standing about. Returns how many things were set down."""
    worn_floors(m, plan, site, land)
    wood, taken, count = land["wood"], _taken(m, plan), 0
    for q in plan.of("plaza"):
        if min(q.rx, q.rz) >= 8 and _free(m, round(q.x), plan.G + q.level + 1, round(q.z), 3):
            fountain(m, round(q.x), plan.G + q.level + 1, round(q.z), land)
            taken.append((q.x, q.z))
        green = (1, "", lambda x, y, z, look: d.planter(m, x, z, 1, 1, d.fam(land["trim"], "slab"), land["top"] if land["top"] in ("grass_block", "podzol") else "moss_block", "azalea_leaves", y=y))
        count += set_down(m, plan, q, [green, (2, "", lambda x, y, z, look: d.cart(m, x, z, look, wood, y=y)), (1, "", lambda x, y, z, look: d.crates(m, x, z, look, y=y)), green, (2, "", lambda x, y, z, look: d.woodpile(m, x, z, look, y=y)), green], taken)
    return count


def ladders(m: Map, plan) -> None:
    """Ladders on both sides of the pier: who falls into the water while he looks at the boats gets out where he fell in."""
    for r in plan.routes:
        (x1, z1, l1), (x2, z2, l2) = r.points[0], r.points[-1]
        if r.name != "pier" or x1 != x2 or l1 != l2:
            continue
        low, high, y = round(min(z1, z2)), round(max(z1, z2)), plan.G + round(l1)
        for side, look in ((-1, "west"), (1, "east")):
            for part in (.3, .7):
                z, x = round(low + (high - low) * part), round(x1) + side * (int(r.width // 2) + 1)
                if m.name(x, y - 2, z) != "water" or m.get(x, y, z) != "air":
                    continue
                bed = next((h for h in range(y - 3, max(1, y - 12), -1) if m.name(x, h, z) not in ("water", "seagrass", "tall_seagrass", "kelp", "kelp_plant")), y - 4)
                for h in range(bed + 1, y + 1):                               # down to the bed: whoever dives finds it too, and nobody swims past below it
                    if h < y:
                        m.set(x - side, h, z, "stripped_spruce_log[axis=y]")
                    m.set(x, h, z, f"ladder[facing={look}{',waterlogged=true' if h <= y - 2 else ''}]")
                m.set(x - side, y + 1, z, "air")


def beach(m: Map, plan, site, wide=6) -> None:
    """Sand from the water up to the first grass, with shells of light stone. Built places keep their floor."""
    wet, far = site.water, np.full(site.water.shape, 99)
    near = wet
    for k in range(1, wide + 1):
        grown = grow(near, 1)
        far[grown & ~near] = k
        near = grown
    n = value_noise(m.gx / 5, m.gz / 5, seed=m.seed + 71)
    here = (far <= wide - 1 + n * 3) & ~site.built & (site.near > 0) & (site.edge > 2) & (site.top <= plan.G + 3)
    sand = mix(("sand", 7), ("smooth_sandstone", 1), ("sandstone", 1), size=3)
    z, x = np.nonzero(here)
    for k in range(3):
        m.paint(site.top[z, x].astype(int) - k, z + m.z0, x + m.x0, sand if k == 0 else "sandstone")


def main() -> None:
    m = Map(70, 60, 60)
    m.box(-34, 0, -29, 33, 9, 28, "stone"), m.box(-34, 10, -29, 33, 10, 28, "sand"), m.box(-10, 5, 0, 30, 10, 24, "water")
    lighthouse(m, -20, 11, -12)
    boat(m, 8, 10, 12, "east")
    for i, thing in enumerate((crane, anchor, fish_rack, lobster_pots)):
        thing(m, -8 + 10 * i, -10, "south")
    m.finish()
    m.save_schem(sys.argv[1] if len(sys.argv) > 1 else "lively.schem")


if __name__ == "__main__":
    main()
