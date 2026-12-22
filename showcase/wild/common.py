"""Shared words of the three places: materials, doors, lamps, rooms, and the one story they tell."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import map_builder as mb  # noqa: E402
import map_details as d  # noqa: E402
import structure_kit as sk  # noqa: E402
from map_builder import DIRS, Map, mix, rand, sign_text  # noqa: E402,F401

# The river shrine: five materials, one light.
WALL = mix(("tuff_bricks", 8), ("polished_tuff", 2), ("chiseled_tuff", 1), size=2)
DARK = "deepslate_tiles"
COPPER = "waxed_oxidized_cut_copper"
WOOD = "mangrove"
LAMP = "waxed_oxidized_copper_lantern"
FLOOR = mix(("polished_tuff", 7), ("tuff_bricks", 3), size=2.4)


def pages(lang, *texts):
    """Pages of a book, each text as {"en": ..., "vi": ...}."""
    return [t[lang] for t in texts]


def book(lang, title, author, *texts):
    return mb.book_data(title[lang], author, *pages(lang, *texts))


def sign(lang, en, vi, **words):
    return sign_text(*{"en": en, "vi": vi}[lang], **words)


def room(m, x1, y, z1, x2, z2, high, wall=WALL, floor=FLOOR, top="deepslate_tiles"):
    """A closed room. x1..x2, z1..z2 = inner floor, y = the floor layer, high = free height. Dark foot, stepped cornice."""
    m.box(x1 - 1, y - 1, z1 - 1, x2 + 1, y - 1, z2 + 1, "tuff_bricks")
    m.box(x1 - 1, y, z1 - 1, x2 + 1, y + high + 1, z2 + 1, wall)
    m.box(x1 - 1, y + high + 2, z1 - 1, x2 + 1, y + high + 2, z2 + 1, "tuff_bricks")
    m.box(x1, y, z1, x2, y, z2, floor)
    m.box(x1, y + 1, z1, x2, y + high, z2, "air")
    m.box(x1 - 1, y + 1, z1 - 1, x2 + 1, y + 1, z2 + 1, DARK, only={"tuff_bricks", "polished_tuff"})
    m.box(x1, y + high + 1, z1, x2, y + high + 1, z2, top)
    for x in range(x1, x2 + 1):
        m.set(x, y + high, z1, "deepslate_tile_stairs[half=top,facing=north]")
        m.set(x, y + high, z2, "deepslate_tile_stairs[half=top,facing=south]")
    for z in range(z1, z2 + 1):
        m.set(x1, y + high, z, "deepslate_tile_stairs[half=top,facing=west]")
        m.set(x2, y + high, z, "deepslate_tile_stairs[half=top,facing=east]")


def doorway(m, x, y, z, look, pool="", first=0, frame=True, deep=1):
    """An opening three wide and three high in a wall whose outer layer lies at x z; y = floor layer. The joint sits in its threshold."""
    s = d.Side(m, x, y, z, look)
    for o in range(0, -deep, -1):
        for u in (-1, 0, 1):
            s(u, 0, o, "polished_tuff")
            for h in (1, 2, 3):
                s(u, h, o, "air")
        s(-1, 3, o, "tuff_brick_stairs[half=top,facing=<]")
        s(1, 3, o, "tuff_brick_stairs[half=top,facing=>]")
    if frame:
        for u in (-2, 2):
            for h in (1, 2, 3):
                s(u, h, 1 - deep, DARK)
        for u in (-1, 0, 1):
            s(u, 4, 1 - deep, "chiseled_tuff_bricks" if u == 0 else DARK)
    way_in(m, *s.at(0, 0, 0), look, pool, first)


def way_in(m, x, y, z, look, pool="", first=0):
    """Doors that lead on and doors that let in have different names: otherwise a room could be hung up by its exit."""
    sk.joint(m, x, y, z, look, pool, keep="polished_tuff", name="out" if pool else "in", target="in" if pool else "none", first=first)


def pillar(m, x, y, z, high, foot=2):
    """Mangrove post on a stone foot, with a small capital."""
    for h in range(high):
        m.set(x, y + h, z, "chiseled_tuff_bricks" if h == foot - 1 else "tuff_bricks" if h < foot else f"stripped_{WOOD}_log[axis=y]" if h < high - 1 else DARK)
    for look, (dx, dz) in DIRS.items():
        m.set(x + dx, y + high - 1, z + dz, f"tuff_brick_stairs[half=top,facing={mb.OPP[look]}]", keep=True)


def lamp(m, x, y, z, chain=1):
    """Lantern under a ceiling; y = the ceiling layer."""
    for k in range(1, chain + 1):
        m.set(x, y - k, z, "waxed_oxidized_copper_chain")
    m.set(x, y - chain - 1, z, f"{LAMP}[hanging=true]")


def drips(m, box, share=.12, seed=0):
    """Water has been here: patches of moss that grow out from the walls, roots from the ceiling. box = (x1, y1, z1, x2, y2, z2) of the free space."""
    x1, y1, z1, x2, y2, z2 = box
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if m.get(x, y1, z) == "air" and mb.is_full(m.name(x, y1 - 1, z)) and mb.value_noise(x / 2.6, z / 2.6, seed=seed) + (.35 if x in (x1, x2) or z in (z1, z2) else -.1) > .75 - share * 2:
                m.set(x, y1, z, "moss_carpet")
            if m.get(x, y2, z) == "air" and mb.is_full(m.name(x, y2 + 1, z)) and rand(z, x, seed=seed + 1) < share * .7:
                m.set(x, y2, z, "hanging_roots")


# The code of the inner door. Every shrine takes one of these, together with the matching log room.
CODES = {"a": "1010", "b": "0110", "c": "1101"}


def code_text(code, lang):
    up = [str(i + 1) for i, c in enumerate(code) if c == "1"]
    down = [str(i + 1) for i, c in enumerate(code) if c == "0"]
    join = {"en": " and ", "vi": " và "}[lang]
    a, b = (", ".join(v[:-1]) + join + v[-1] if len(v) > 1 else v[0] for v in (up, down))
    return {"en": f"Inner door:\n\npull {a},\nleave {b}.\n\nDo not write this down anywhere.", "vi": f"Cửa trong:\n\ngạt cần {a},\nđể yên {b}.\n\nĐừng ghi lại ở đâu cả."}[lang]
