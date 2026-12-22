"""Khaz Tharn: a dwarven hold inside a mountain, built almost only from parts of the kit (scripts/map_carve.py).
North is -Z. Everything stands on ground block y = 40; the mine lies 23 blocks lower."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import map_carve as c  # noqa: E402
import map_details as d  # noqa: E402
from map_builder import Map, banner_data, book_data, fbm, mix, smooth, value_noise  # noqa: E402

G, SPAWN = 41, (0, 41, 50)
ROCK = d.strata(("stone", 5), ("andesite", 3), ("tuff", 3), ("deepslate", 2), ("stone", 3), ("cobbled_deepslate", 1), seed=3)
BANNER = banner_data(("triangles_bottom", "black"), ("rhombus", "orange"), ("border", "black"))
DESCENT = [(-39, 41, -42), (-50, 37, -37), (-53, 30, -22), (-40, 23, -15), (-27, 18, -21), (-20, 18, -27)]


def build():
    m = Map(128, 128, 128, seed=11)
    x, z = m.gx, m.gz
    # ---------------------------------------------------------------- 1 mountain, cut straight where the gate wall stands
    land = c.landform(m, "mountain", G - 1, rough=2.4, seed=1, slope=1.5, ridges=[[(-60, -36, 34), (-40, -26, 58), (-22, -32, 50), (-4, -38, 78), (16, -38, 52), (36, -30, 66), (60, -40, 34)], [(-30, 2, 44), (0, 0, 52), (30, 0, 44)], [(-4, -38, 78), (0, 0, 52)]])
    cliff = 10 + fbm(x, z * 0, 13, 2, seed=2) * 6 * smooth(24, 32, np.abs(x)) + 12 * smooth(34, 60, np.abs(x))
    plain = G - 1 + fbm(x, z, 24, 3, seed=4) * 2 * smooth(7, 16, np.abs(x))
    land.top = np.where(z > cliff, plain + 5 * smooth(5, 0, z - cliff) * (np.abs(x) > 27), land.top)
    land.top = d.level_pad(m, land.top, -31, 38, 11, 7, G - 1)

    # ---------------------------------------------------------------- 2 rooms: described first, sheltered, cut together
    dig = c.Dig(m)
    dig.tunnel("gate", [(0, G, 13), (0, G, -3)], 9, 7, "pointed", order="dwarven", rise=5, thick=2)
    dig.hall("great hall", -16, -40, 16, -4, G, 10, "groin", 10, bay=9, axis="z")
    dig.tunnel("royal stair", [(0, G, -39), (0, G + 5, -47)], 7, 7, order="dwarven", stairs="waxed_cut_copper")
    dig.hall("throne room", -10, -60, 10, -46, G + 5, 7, "dome", 7)
    dig.tunnel("market street", [(15, G, -13), (28, G, -13)], 7, 5, order="dwarven")
    dig.hall("market", 26, -26, 50, -2, G, 7, "groin", 6, bay=8)
    dig.tunnel("cellar door", [(38, G, -25), (38, G, -36)], 5, 4, order="dwarven")
    dig.hall("brewery", 25, -50, 49, -35, G, 6, "barrel", 5, bay=8)
    dig.tunnel("home road", [(-15, G, -13), (-24, G, -13)], 5, 5, order="dwarven")
    dig.cave("Hearthrow", -40, -11, 21, 14, G, 15, rough=.22, lining=ROCK)
    dig.tunnel("mine road", [(-15, G, -31), (-24, G, -37)], 5, 4, "rough", lining=ROCK)
    dig.cave("mine head", -32, -44, 12, 11, G, 11, lining=ROCK)
    dig.tunnel("descent", DESCENT, 5, 5, "rough", lining=ROCK, stairs="cobbled_deepslate")
    dig.cave("ore cave", -14, -30, 15, 12, 18, 11, rough=.34, lining=ROCK, seed=4)
    dig.shelter(land, 6, skip=("gate",))
    land.top = np.where((z > cliff) & (np.abs(x) < 27), plain, land.top)
    c.raise_land(m, land, rock=ROCK, calm=(np.abs(x) < 25) & (np.abs(z - 9) < 7) | (np.abs(x) < 8) & (z > 9), snow=G - 6, seed=2)
    for line in dig.cut():
        print("  rock:", line)

    # ---------------------------------------------------------------- 3 gate wall and forecourt
    front = c.gate_front(24, 42, "dwarven", gate=(4, 8), emblem="hammer")
    front.carve(m, 0, G, 11, "south", back=4, front=12)
    for side, tool in ((-1, "hammer"), (1, "axe")):
        c.colossus(m, side * front.statues[0], G, 15, "south", tool=tool)
    road = [(0, 10), (0, 30), (0, 56)]
    d.road(m, road, 9, c.ORDERS["dwarven"].floor, mix(("snow_block", 3), ("andesite", 1), ("gravel", 1)), stairs="polished_andesite")
    for px, pz, look in d.beside(road, 9, 6.5, 14, both=True):
        c.brazier(m, px, m.ground(px, pz), pz, large=pz < 30) if m.ground(px, pz) > 0 else None
    for i, (name, glow) in enumerate((("Survival", "orange"), ("Skyblock", "yellow"), ("Dungeons", "red"))):
        d.portal_gate(m, -39 + i * 9, 32, "south", "arch", c.ORDERS["dwarven"].dark, "polished_deepslate", glow, name, y=G)
    d.leaderboard(m, 13, 34, "west", "Deepest diggers", frame="stripped_spruce_log", trim="spruce", y=G)
    d.notice_board(m, -11, 42, "east", "Khaz Tharn", (("Portals: west", "Hall: through", "the gate"), ("Mind the lava.", "The lava does", "not mind you."), ("Mine: left of", "the great forge")), "spruce", "deepslate_tile", y=G)

    # ---------------------------------------------------------------- 4 great hall and throne
    dig.columns("great hall", inset=6, r=2)
    c.great_forge(m, 0, G, -22, 6)
    for px, pz, r in ((0, -9, 4), (0, -35, 4), (-12, -13, 2), (12, -13, 2), (-12, -31, 2), (12, -31, 2)):
        c.chandelier(m, px, G + (12 if r > 2 else 9), pz, r, 2)
    for side, look in ((-1, "east"), (1, "west")):
        for pz in (-22, -31 if side > 0 else -22):
            c.lava_fall(m, side * 16, G, pz, look, 7)
        wall = c.Relief(5, 9, "dwarven").pier(4, 0, 8, 2, 1).niche(0, 2, 1, 4)
        wall.carve(m, side * 17, G, -7, look, back=1, front=1)
        d.crate_stand(m, side * 12, -8, look, "ender_chest[facing=@]" if side < 0 else "barrel[facing=@]", "polished_deepslate", label="Vote" if side < 0 else "Daily", y=G)
    back = c.Relief(9, 13, "dwarven").pier(4, 0, 12, 2, 2).niche(7, 2, 0, 5, deep=1).emblem(8, "sun", 3, 1)
    back.carve(m, 0, G + 5, -61, "south", back=1, front=2)
    t = d.Side(m, 0, G + 5, -57, "south")
    for k in range(3):
        t.fill(-5 + k, k, -3, 5 - k, k, 2 - k, "polished_deepslate")
        t.fill(-4 + k, k, 2 - k, 4 - k, k, 2 - k, "waxed_cut_copper_stairs[facing=!]")
    t.fill(-1, 3, -2, 1, 7, -2, "polished_deepslate")
    t(0, 3, -1, "waxed_cut_copper_stairs[facing=!]")
    for u in (-1, 1):
        t(u, 3, -1, "polished_deepslate")
        t(2 * u, 3, -2, "polished_deepslate_wall")
        t(2 * u, 4, -2, "lantern")
        c.brazier(m, u * 7, G + 5, -50)
    t(0, 6, -1, "red_wall_banner[facing=@]", data=BANNER)
    c.chandelier(m, 0, G + 14, -51, 3)
    m.set(5, G + 5, -52, "lectern[facing=south,has_book=true]", data=book_data("Annals of Khaz Tharn", "Orrik", "Tharn struck the first vein where the mountain sings. We built the forge above it, so that he can hear us work.", "The deepest gallery is not on the maps. Follow the rails until they stop, then listen."))

    # ---------------------------------------------------------------- 5 market, brewery
    for px, pz, look, color, goods, roof in ((31, -22, "south", "red", "tools", "gable"), (45, -22, "south", "orange", "lamps", "slope"), (31, -5, "north", "yellow", "bread", "slope"), (45, -5, "north", "red", "potions", "gable")):
        d.market_stall(m, px, pz, look, color, "white", goods, "spruce", roof, y=G)
    d.well(m, 38, -13, "south", "dwarven", y=G)
    for px, pz in ((32, -13), (44, -13)):
        c.chandelier(m, px, G + 8, pz, 3)
    d.furnish(m, 26, G, -26, 50, -2, "storage", "dwarven", [(px, pz) for px in range(26, 51) for pz in range(-24, -3)], lights=False)
    for px in (28, 34, 40, 46):
        c.cask(m, px, G, -46, "south", 2, 5)
    for px in (29, 45):
        c.still(m, px, G, -38)
    d.furnish(m, 25, G, -50, 49, -35, "tavern", "dwarven", [(px, pz) for px in range(25, 50) for pz in (-50, -49, -48, -47, -36, -35)], lights=False)

    # ---------------------------------------------------------------- 6 Hearthrow: homes in a cave
    with m.level(G + 7):
        d.road(m, [(-22, -13), (-34, -10), (-54, -10)], 4, c.ORDERS["dwarven"].floor, mix(("gravel", 1), ("coarse_dirt", 1), ("moss_block", 1)))
        for i, (px, pz, look, rooms) in enumerate(((-32, -19, "south", ("smithy",)), (-46, -18, "south", ("living", "bedroom")), (-38, -3, "north", ("kitchen", "bunks")))):
            d.place(m, d.house(2, 2, len(rooms), "dwarven", profile="straight", height=3, canopy=False, chimney=False, windows=("shutter", "slit"), rooms=rooms, seed=30 + i), px, pz, look, y=G, name=("Durin's forge house", "Hearth of Brana", "Miners' lodge")[i], rail=None)
        m.scatter([("brown_mushroom", 2), ("red_mushroom", 1), ("fern", 1), ("moss_carpet", 3)], .5, (np.hypot((x + 40) / 20, (z + 11) / 13) < 1), on=("stone", "andesite", "tuff", "deepslate", "moss_block", "coarse_dirt"))
        d.crates(m, -25, -9, "west")

    # ---------------------------------------------------------------- 7 mine
    c.headframe(m, -30, G, -48, 8)
    c.mine_frames(m, DESCENT, 5, 1, 4, track=False)
    with m.level(26):
        ore = mix(("iron_ore", 3), ("copper_ore", 3), ("gold_ore", 1), ("coal_ore", 2), size=2)
        y, zz, xx = np.nonzero((m.a > 0) & (np.arange(m.h)[:, None, None] > 17) & (np.arange(m.h)[:, None, None] < 30) & (np.hypot(x + 14, z + 30) < 19)[None] & (value_noise(*np.mgrid[0:m.h, 0:m.d, 0:m.w] / 3.2, seed=8) > .42))
        m.paint(y, zz + m.z0, xx + m.x0, ore, only={"stone", "andesite", "tuff", "deepslate", "cobbled_deepslate"})
        pool = np.hypot((x + 7) / 5, (z + 34) / 3.6) + value_noise(x / 3, z / 3, seed=2) * .2
        for zi, xi in np.argwhere((pool < 1.3) & (m.a[17] > 0)):
            m.set(xi + m.x0, 17, zi + m.z0, "lava" if pool[zi, xi] < 1 else "magma_block")
            m.set(xi + m.x0, 16, zi + m.z0, "deepslate")
        d.cart(m, -16, -24, "east", "spruce", ["raw_iron_block", "raw_copper_block", "raw_gold_block", None, "coal_block"])
        d.crates(m, -22, -33, "east", ("chest[facing=@]", "barrel[facing=up]", "raw_copper_block", "barrel[facing=@]"))
        m.marks["secret/singing vein"] = (-14, 18, -33)

    # ---------------------------------------------------------------- 8 outside, people, light
    wild = (z > cliff + 3) & (np.abs(x) > 17) & (np.minimum(64 - np.abs(x), 64 - np.abs(z)) > 4)
    scenes = (lambda px, pz: d.fir(m, px, m.ground(px, pz), pz, .75, snow=.5, seed=px), lambda px, pz: d.boulders(m, px, pz, 1.8, 4, ROCK, seed=px), lambda px, pz: d.fir(m, px, m.ground(px, pz), pz, 1.0, snow=.5, seed=px), lambda px, pz: d.woodpile(m, px, pz, "east"), lambda px, pz: d.fir(m, px, m.ground(px, pz), pz, .55, snow=.5, seed=px),
              lambda px, pz: d.campfire_ring(m, px, pz), lambda px, pz: d.cart(m, px, pz, "south", "spruce", ["raw_iron_block", "coal_block", "raw_copper_block", None, "barrel[facing=up]"]), lambda px, pz: d.fallen_log(m, px, pz, "east", "spruce_log", 4, "snow[layers=2]"), lambda px, pz: d.tent(m, px, pz, "south", "red", "gray"))
    for i, (px, pz) in enumerate(d.free_spots(m, wild, 30, 9, seed=4)):
        scenes[i % len(scenes)](px, pz)
    for px, pz in d.free_spots(m, wild, 60, 6, 0, seed=9):
        d.lamp_post(m, px, pz, "south", "top", "spruce_fence", base="cobbled_deepslate_wall", height=2)
    peaks = (z < cliff - 4) & (m.surface() > G + 14)
    for i, (px, pz) in enumerate(d.free_spots(m, peaks, 34, 6, slope=2, seed=6)):
        d.fir(m, px, m.ground(px, pz), pz, .5 + .1 * (i % 3), snow=.6, seed=i)
    for px, py, pz, look, name, role, hold in ((4, G + 5, -50, "south", "Orrik", "King under the mountain", "golden_axe"), (4, G, -14, "south", "Brokk", "Forge master", "mace"), (38, G, -9, "south", "Hild", "Trader", "emerald"), (36, G, -41, "south", "Magni", "Brewer", "potion"), (-31, G, -41, "south", "Dvalin", "Mine warden", "iron_pickaxe")):
        d.npc_spot(m, px, pz, look, name, "red", y=py, role=role, robe=0x7A2E1D, hold=hold, skin="wide/efe", scale=.78)
    for px, pz in d.free_spots(m, peaks, 30, 7, slope=2, seed=12):
        d.lamp_post(m, px, pz, "south", "top", "spruce_fence", base="cobbled_deepslate_wall", height=2)
    print("  lamps:", c.brighten(m, SPAWN, 8))
    d.seal_water(m)
    d.firm_ground(m)
    print("  traps closed:", m.close_traps(SPAWN))
    m.melt()
    d.sweep(m, SPAWN)
    dig.refresh()
    m.marks["spawn"] = SPAWN
    return m.finish()


def main():
    """Write out/khaz-tharn.schem, the two web previews, the places and the decoration function."""
    import json
    out = Path(__file__).resolve().parent / "out"
    out.mkdir(exist_ok=True)
    m = build()
    m.save_schem(out / "khaz-tharn.schem", anchor=SPAWN)
    tint = {"grass": "#8AB7A4", "leaf": "#6E9A86", "water": "#4A77C9"}
    m.save_preview(out / "khaz-tharn.bin", tint)
    m.save_preview(out / "khaz-tharn-inside.bin", tint, without=np.broadcast_to(np.arange(m.h)[:, None, None] > G + 7, m.a.shape))
    m.save_entities(out / "khaz-tharn-decor.mcfunction", SPAWN, "decor_khaz_tharn", "People of Khaz Tharn; run it standing on the arrival point")
    report = d.detail_report(m, SPAWN, kind="underground")
    places = {k: [round(float(v), 1) for v in p] for k, p in sorted(m.marks.items())}
    (out / "khaz-tharn.json").write_text(json.dumps({"spawn": SPAWN, "places": places, "problems": m.problems(), "unreachable": [k for k, ok in m.walkable(SPAWN, m.marks).items() if not ok], "measured": {k: v for k, v in report.items() if k not in ("findings", "room_list")}}, indent=1))
    print(m.problems(), [k for k, ok in m.walkable(SPAWN, m.marks).items() if not ok])
    print(d.report_text(report))


if __name__ == "__main__":
    main()
