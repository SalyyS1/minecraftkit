#!/usr/bin/env python3
"""Turn builds into places that generate in the world: one vanilla data pack for Minecraft 1.21.11, no mod, no plugin.

    structure_kit.py one mill.schem OUT --name "Old Mill" --where plains --every 500      one build, ready in a minute
    structure_kit.py example > places.json                                                a small complete description
    structure_kit.py check places.json [--seeds 8] [--picture out.jpg]                    builds them on test ground, finds mistakes
    structure_kit.py make places.json OUT [--lang vi]                                     writes OUT/NAMESPACE/ and OUT/NAMESPACE.zip
    structure_kit.py visit places.json WORLD/region [--most 10]                           examines the copies that generated there
    structure_kit.py cut WORLD/region x1 y1 z1 x2 y2 z2 out.schem                         reads a piece of a saved world

places.json may also be a Python file with a function `kit(lang)` that returns a Kit; the large example is showcase/wild.

Words. A PLACE is what players find. It is put together from PIECES (one build each) that are chosen from POOLS. A JOINT is a
jigsaw block: "here another piece from pool X is attached". Every piece knows its `feet`: the height where a player stands
on the ground outside. Blocks a piece does not contain leave the world as it is; "air" on purpose clears the world.

Python: kit = Kit("wild"); kit.place("mill", "Old Mill", [Piece("mill", m, feet=6)], where="plains"); kit.write(OUT)
Guide with the format, numbers and pitfalls: references/wild-structures.md
"""
from __future__ import annotations

import argparse
import difflib
import gzip
import importlib.util
import json
import math
import random
import re
import struct
import sys
import zipfile
import zlib
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import map_builder as mb  # noqa: E402
import mc_versions  # noqa: E402
from map_builder import DIRS, OPP, Byte, Float, Int, Map  # noqa: E402

DATE = (2025, 12, 1, 0, 0, 0)
SEA = 63                                     # first free block above the water of a normal overworld
CLOCKWISE = {"north": "east", "east": "south", "south": "west", "west": "north", "up": "up", "down": "down"}

# Where a place may generate. A list of biomes or tags works as well.
WHERE = {
    "hills": ["windswept_hills", "windswept_forest", "windswept_gravelly_hills", "windswept_savanna", "savanna_plateau", "meadow", "cherry_grove", "grove"],
    "mountains": ["#minecraft:is_mountain"], "plains": ["plains", "sunflower_plains", "savanna", "meadow"], "savanna": ["savanna", "savanna_plateau"],
    "forest": ["forest", "birch_forest", "flower_forest", "old_growth_birch_forest", "dark_forest"], "taiga": ["#minecraft:is_taiga"], "jungle": ["#minecraft:is_jungle"],
    "desert": ["desert"], "badlands": ["#minecraft:is_badlands"], "swamp": ["swamp", "mangrove_swamp"], "snow": ["snowy_plains", "snowy_taiga", "ice_spikes"],
    "river": ["river"], "beach": ["beach"], "ocean": ["#minecraft:is_ocean"], "nether": ["#minecraft:is_nether"], "end": ["#minecraft:is_end"], "anywhere": ["#minecraft:is_overworld"]}

# Ageing done by the game, different for every copy: (block, share, becomes). Whole blocks only, a rule cannot keep the facing of stairs.
AGES = {
    "stone": [("stone_bricks", .22, "mossy_stone_bricks"), ("stone_bricks", .2, "cracked_stone_bricks"), ("cobblestone", .35, "mossy_cobblestone")],
    "tuff": [("tuff_bricks", .14, "polished_tuff"), ("tuff_bricks", .05, "chiseled_tuff"), ("polished_tuff", .14, "tuff_bricks"), ("deepslate_bricks", .2, "cracked_deepslate_bricks"), ("deepslate_tiles", .2, "cracked_deepslate_tiles")],
    "sand": [("sandstone", .2, "smooth_sandstone"), ("cut_sandstone", .15, "sandstone")],
    "path": [("dirt_path", .16, "coarse_dirt"), ("dirt_path", .08, "gravel"), ("gravel", .12, "coarse_dirt")]}

# Placeholders for blocks that may be missing in a copy; the game swaps them back or leaves a gap.
LEG = 16                                     # how far legs reach down from the ground layer
LOOSE = ["infested_" + n for n in ("cobblestone", "stone_bricks", "mossy_stone_bricks", "cracked_stone_bricks", "chiseled_stone_bricks", "stone", "deepslate")]
ENTITY = {"jigsaw": "jigsaw", "spawner": "mob_spawner", "trial_spawner": "trial_spawner", "vault": "vault", "suspicious_gravel": "brushable_block", "suspicious_sand": "brushable_block"}
CHESTS = ("chest", "trapped_chest")
VEINS = {"stone", "granite", "diorite", "andesite", "tuff", "deepslate"}      # ores, gravel and dirt patches are made after the structures and eat into these
TEXT = {
    "en": {"blocks": "blocks", "none": "nothing near", "wait": "The trail is cold. Ask again in a moment.", "head": "Places you may find",
           "dirs": ["south", "south-west", "west", "north-west", "north", "north-east", "east", "south-east"]},
    "vi": {"blocks": "block", "none": "quanh đây không có", "wait": "Chưa có tin gì mới. Lát nữa hãy hỏi lại.", "head": "Những nơi bạn có thể tìm thấy",
           "dirs": ["nam", "tây nam", "tây", "tây bắc", "bắc", "đông bắc", "đông", "đông nam"]}}
_MATERIAL = "wooden stone copper iron golden diamond netherite".split()
_ITEMS = set(mb.BLOCKS) | {f"{a}_{b}" for a in _MATERIAL for b in ("sword", "axe", "pickaxe", "shovel", "hoe", "spear")} \
    | {f"{a}_{b}" for a in ("leather", "chainmail", "copper", "iron", "golden", "diamond", "netherite") for b in ("helmet", "chestplate", "leggings", "boots", "horse_armor")} \
    | {f"{k}_ingot" for k in ("iron", "gold", "copper", "netherite")} | {f"{k}_nugget" for k in ("iron", "gold", "copper")} | {f"raw_{k}" for k in ("iron", "gold", "copper")} \
    | {f"{p}{k}" for k in ("beef", "chicken", "cod", "mutton", "porkchop", "rabbit", "salmon") for p in ("", "cooked_")} | set(
    "amethyst_shard apple armor_stand arrow baked_potato beetroot beetroot_seeds beetroot_soup blaze_powder blaze_rod bone bone_meal book bow bowl bread breeze_rod brick brush bucket carrot "
    "charcoal chorus_fruit clay_ball clock coal cocoa_beans compass cookie crossbow diamond dragon_breath dried_kelp echo_shard egg elytra emerald enchanted_book enchanted_golden_apple ender_eye "
    "ender_pearl experience_bottle feather fermented_spider_eye fire_charge firework_rocket fishing_rod flint flint_and_steel ghast_tear glass_bottle glistering_melon_slice glow_berries "
    "glow_ink_sac glow_item_frame glowstone_dust goat_horn golden_apple golden_carrot gunpowder heart_of_the_sea honey_bottle honeycomb ink_sac item_frame knowledge_book lapis_lazuli lava_bucket "
    "lead leather mace magma_cream map melon_seeds melon_slice milk_bucket minecart mushroom_stew name_tag nautilus_shell nether_brick nether_star netherite_scrap ominous_bottle "
    "ominous_trial_key painting paper phantom_membrane pitcher_pod poisonous_potato popped_chorus_fruit potato potion powder_snow_bucket prismarine_crystals prismarine_shard pufferfish pumpkin_pie "
    "pumpkin_seeds quartz rabbit_foot rabbit_hide rabbit_stew recovery_compass redstone resin_brick rotten_flesh saddle shears shield shulker_shell slime_ball snowball spectral_arrow spider_eye "
    "splash_potion spyglass stick string sugar suspicious_stew sweet_berries tipped_arrow torchflower_seeds totem_of_undying trial_key trident tropical_fish turtle_helmet turtle_scute "
    "water_bucket wheat_seeds wind_charge wolf_armor writable_book written_book".split())
_ITEM_FAMILY = re.compile(r"(_spawn_egg|_smithing_template|_pottery_sherd|_banner_pattern|_boat|_raft|_dye|_harness|bundle|_nautilus_armor)$|^music_disc_|^lingering_potion$|_bucket$")


class PlaceError(ValueError):
    """Something in the description cannot work; the text says what and where."""


def _id(name: str, what: str) -> str:
    if not re.fullmatch(r"[a-z0-9_./-]+", name or ""):
        raise PlaceError(f"{what} {name!r}: use small letters, numbers and _ only, for example old_mill")
    return name


def _full(state: str) -> str:
    return "minecraft:" + mb.canonical(state)


# ================================================================ things written into a build
def joint(m: Map, x, y, z, look, pool="", keep=None, name="way", target=None, first=0, roll=False):
    """A jigsaw block at x y z that points to `look`. pool = where the next piece comes from, "" = other pieces attach here only.
    keep = the block that stays there afterwards (default: what stands there now). Joints meet when target and name are equal.
    look may be up or down; the upper piece then keeps its turn in the lower one (stairs go on) unless roll is True.
    Pieces that lie on one level join at equal heights; next to a `follow` piece (a path) the joint is set on the ground itself."""
    now = m.get(x, y, z)
    keep = keep or ("air" if now.startswith("jigsaw") else now)
    top = "up" if look in DIRS else "north"
    m.set(x, y, z, f"jigsaw[orientation={look}_{top}]", data={"@pool": pool, "@name": name, "@target": target or name, "final_state": _full(keep), "joint": "rollable" if roll else "aligned",
                                                               "placement_priority": Int(first), "selection_priority": Int(first)})


def chest(m: Map, x, y, z, table, look="south", block="chest"):
    """A container filled from one of the kit's loot tables when a player opens it."""
    extra = f"[facing={look}]" if "facing" in mb.BLOCKS[block][0] else ""
    m.set(x, y, z, block + extra, data={"@loot": table})


def spawner(m: Map, x, y, z, mob, near=4, every=(200, 600), at_once=2, player=12, **tags):
    """The classic monster spawner. Calm numbers by default."""
    m.set(x, y, z, "spawner", data={"SpawnData": {"entity": {"id": _mob(mob), **tags}}, "SpawnPotentials": [], "Delay": mb.Short(20), "MinSpawnDelay": mb.Short(every[0]), "MaxSpawnDelay": mb.Short(every[1]),
                                    "SpawnCount": mb.Short(at_once), "MaxNearbyEntities": mb.Short(near), "RequiredPlayerRange": mb.Short(player), "SpawnRange": mb.Short(4)})


def trial(m: Map, x, y, z, fight, player=12, rest=36000):
    """A trial spawner that runs kit.fight(fight): it wakes when a player is seen, counts players, pays each of them, then rests."""
    m.set(x, y, z, "trial_spawner", data={"@fight": fight, "required_player_range": Int(player), "target_cooldown_length": Int(rest)})


def vault(m: Map, x, y, z, table, key, look="south"):
    """A vault: every player can open it once. key = item as a dict, equal to the item that a fight pays out."""
    m.set(x, y, z, f"vault[facing={look}]", data={"@vault": table, "@key": key})


def lock(m: Map, x, y, z, levers, right, door, block="tuff_bricks"):
    """A puzzle door. levers = [(x, y, z), ...] of levers already set, right = "101..." (1 = pulled), door = box (x1, y1, z1, x2, y2, z2).
    The door rises row by row once all levers are right and stays open. x y z = any air block near, a marker lives there."""
    if len(levers) != len(right) or set(right) - {"0", "1"}:
        raise PlaceError(f"lock: {len(levers)} levers need a code of {len(levers)} digits 0 or 1, not {right!r}")
    if "1" not in right:
        raise PlaceError("lock: the code 000 is the state in which the place generates; the door would stand open")
    for lx, ly, lz in levers:
        if m.name(lx, ly, lz) != "lever":
            raise PlaceError(f"lock: no lever at {lx} {ly} {lz}")
    x1, y1, z1, x2, y2, z2 = door
    m.box(*door, block)
    here = [round(x), round(y), round(z)]
    key = "l%08x" % zlib.crc32(repr((sorted(levers), right, door, here)).encode())
    m.__dict__.setdefault("locks", {})[key] = {"levers": [[a - b for a, b in zip(p, here)] for p in levers], "right": right, "door": [a - b for a, b in zip(door, here * 2)], "box": tuple(door)}
    m.entities.append((x, y + .5, z, 0, "marker", {"Tags": ["@lock", f"@lock.{key}"]}))


def being(m: Map, x, y, z, kind, yaw=0, **tags):
    """A creature that belongs to the place. It never despawns."""
    m.entities.append((x, y, z, yaw, _mob(kind).removeprefix("minecraft:"), {"PersistenceRequired": Byte(1), **tags}))


def _mob(name):
    return name if ":" in name else "minecraft:" + _id(name, "creature")


def deepen(m: Map, rows: int) -> Map:
    """The same build with `rows` empty layers added below. Everything moves up by `rows`, also marks and joints."""
    out = Map(m.w, m.h + rows, m.d, seed=m.seed, module=True)
    out.palette, out._ids = m.palette, m._ids
    out.a[rows:] = m.a
    if m.carved is not None:
        out.carved[rows:] = m.carved
    out.data = {(x, y + rows, z): v for (x, y, z), v in m.data.items()}
    out.entities = [(x, y + rows, z, *rest) for x, y, z, *rest in m.entities]
    out.marks = {k: (p[0], p[1] + rows, p[2]) for k, p in m.marks.items()}
    if hasattr(m, "locks"):
        out.locks = {k: {**v, "box": tuple(c + (rows if i in (1, 4) else 0) for i, c in enumerate(v["box"]))} for k, v in m.locks.items()}
    return out


def _layers(m: Map, low: int, high: int) -> Map:
    """The same build with only the layers low..high-1; nothing moves."""
    out = Map(m.w, m.h, m.d, seed=m.seed, module=True)
    out.palette, out._ids, out.a[low:high] = m.palette, m._ids, m.a[low:high]
    if m.carved is not None:
        out.carved[low:high] = m.carved[low:high]
    out.data = {k: v for k, v in m.data.items() if low <= k[1] < high}
    out.entities = [e for e in m.entities if low <= e[1] < high]
    out.marks = {k: v for k, v in m.marks.items() if low <= v[1] < high}
    out.loose = getattr(m, "loose", {})
    out.locks = {k: v for k, v in getattr(m, "locks", {}).items() if low <= v["box"][1] < high}
    return out


def _taller(m: Map, high: int) -> Map:
    """The same build with room up to layer high-1."""
    out = Map(m.w, high, m.d, seed=m.seed, module=True)
    out.palette, out._ids, out.a[:m.h] = m.palette, m._ids, m.a
    out.carved[:m.h] = m.carved
    for name in ("data", "entities", "marks", "loose", "locks"):
        setattr(out, name, getattr(m, name))
    return out


def legs(m: Map, y, depth, block=None, taper=0.0, where=None, seed=0) -> int:
    """Support down to the ground: every solid column of layer y grows `depth` blocks down in its own material (or `block`).
    taper = blocks lost per block of depth at the rim, so that the foot looks like earth and not like a box."""
    names = [p.partition("[")[0] for p in m.palette]
    solid = np.array([i > 0 and (mb.is_full(n) or n in ("dirt_path", "farmland")) for i, n in enumerate(names)])[m.a[y]]
    if where is not None:
        solid &= where
    inner, away = np.zeros(solid.shape), solid.copy()
    while taper and away.any():                                               # distance to the rim
        inner += away
        big = np.pad(away, 1)
        away &= big[:-2, 1:-1] & big[2:, 1:-1] & big[1:-1, :-2] & big[1:-1, 2:]
    count = 0
    for z, x in zip(*np.nonzero(solid)):
        X, Z = x + m.x0, z + m.z0
        material = m.name(X, y, Z)
        if material == "jigsaw":
            material = mb.parse(m.data[(X, y, Z)]["final_state"])[0]
        material = {"dirt_path": "dirt", "farmland": "dirt", "grass_block": "dirt", "air": "dirt"}.get(material, material)
        for k in range(1, depth + 1):
            if y - k < 0 or taper and inner[z, x] + .8 + (mb.rand(X, Z, seed=seed) - .5) * 1.2 <= k * taper or m.a[y - k, z, x]:
                break
            m.set(X, y - k, Z, block or material)
            count += 1
    return count


def loosen(m: Map, share=.35, where=None, seed=0) -> int:
    """Mark blocks on broken edges as "may be missing". Every generated copy then has other gaps. Only blocks that carry
    nothing are taken, so the build is sound with all of them gone. where(x, y, z) limits the area."""
    table = m.__dict__.setdefault("loose", {})
    names = [p.partition("[")[0] for p in m.palette]
    count = 0
    for y, z, x in np.argwhere(np.array([i > 0 and mb.is_full(n) and "[" not in m.palette[i] and n != "jigsaw" for i, n in enumerate(names)])[m.a]).tolist():
        X, Z = x + m.x0, z + m.z0
        if where and not where(X, y, Z) or mb.rand(X, y, Z, seed=seed) > share or m.get(X, y + 1, Z) != "air":
            continue
        sides = [m.name(X + a, y + b, Z + c) for a, b, c in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0))]
        if sides[4] == "air" or any(re.search(r"wall_|ladder|lantern|chain|lever|button|torch|vine|lichen|jigsaw|sign|bell|infested|stairs|slab|trapdoor|carpet|_fence", n) for n in sides):
            continue
        if any(m.get(X + a, y, Z + c) != "air" and m.get(X + a, y - 1, Z + c) == "air" for a, c in DIRS.values()):
            continue                                                          # a neighbour without ground below may hang on this one
        real = m.name(X, y, Z)
        if real not in table and len(table) == len(LOOSE):
            continue
        m.set(X, y, Z, table.setdefault(real, LOOSE[len(table)]))
        count += 1
    return count


def drop_loose(m: Map, feet: int) -> int:
    """After breaking a build: removes everything that no longer hangs together with the ground layer, also when all blocks
    marked by loosen() are missing. Returns the number of blocks removed."""
    names = [p.partition("[")[0] for p in m.palette]
    maybe = np.array([n in LOOSE for n in names])[m.a]
    solid = (m.a > 0) & ~maybe & ~np.array([n in ("water", "lava") for n in names])[m.a]
    seen = _connected(solid, solid & (np.arange(m.h)[:, None, None] < feet))
    lost = solid & ~seen | maybe & ~_beside(seen)
    m.a[lost] = 0
    if m.carved is not None:
        m.carved |= lost
    return int(lost.sum())


def _beside(mask):
    """Cells that share a face or an edge with the mask. Edges count because the rows of a stair roof meet there."""
    big, near = np.pad(mask, 1), mask.copy()
    for y, z, x in ((y, z, x) for y in (-1, 0, 1) for z in (-1, 0, 1) for x in (-1, 0, 1) if 0 < abs(y) + abs(z) + abs(x) < 3):
        near |= big[1 + y:1 + y + mask.shape[0], 1 + z:1 + z + mask.shape[1], 1 + x:1 + x + mask.shape[2]]
    return near


def _connected(solid, seen):
    while True:
        more = _beside(seen) & solid & ~seen
        if not more.any():
            return seen
        seen = seen | more


def hollow(m: Map, feet: int):
    """For builds without marked air (a .schem): air below a roof and 3 blocks above every floor becomes air on purpose,
    so that no hill or water fills the rooms. Air outside stays "leave the world as it is"."""
    if m.carved is None:
        m.carved = np.zeros(m.a.shape, bool)
    full = m.a > 0
    roof = np.flip(np.logical_or.accumulate(np.flip(full, 0), 0), 0)
    below = np.zeros_like(full)
    for k in (1, 2, 3):
        below[k:] |= full[:-k]
    below[:feet], below[feet + 4:] = False, False                             # no need to clear the sky above a roof
    m.carved |= ~full & (roof & np.logical_or.accumulate(full, 0) | below)


# ================================================================ pieces, places, the kit
@dataclass
class Piece:
    """One build. feet = map height where a player's feet are on the ground outside. follow = every column sinks or rises
    with the ground (paths; keep such pieces one or two blocks high). age overrides the ageing of the place."""
    name: str
    m: Map
    feet: int = 1
    weight: int = 1
    follow: bool = False
    age: object = None
    legs: dict = field(default_factory=dict)  # (x, z) -> blocks from the ground layer downwards, made by Kit.place

    def __post_init__(self):
        _id(self.name, "piece")
        self.m.finish()
        ys, zs, xs = np.nonzero((self.m.a > 0) | (self.m.carved if self.m.carved is not None else False))
        if not len(ys):
            raise PlaceError(f"piece {self.name}: there are no blocks in it")
        low, high = (min(int(ys.min()), self.feet - 1) if not self.follow else int(ys.min())), int(ys.max())
        self.box = (int(xs.min()) + self.m.x0, low, int(zs.min()) + self.m.z0, int(xs.max()) + self.m.x0, high, int(zs.max()) + self.m.z0)
        self.see_joints()

    def see_joints(self):
        self.joints = [((x, y, z), mb.parse(self.m.get(x, y, z))[1]["orientation"].partition("_")[0], d) for (x, y, z), d in sorted(self.m.data.items()) if self.m.name(x, y, z) == "jigsaw"]

    def size(self):
        b = self.box
        return b[3] - b[0] + 1, b[4] - b[1] + 1, b[5] - b[2] + 1


@dataclass
class Place:
    id: str
    name: object
    pools: dict
    hint: object = ""
    where: object = "plains"
    every: int = 450
    ground: object = "surface"
    size: int = 6
    reach: int = 80
    terrain: str = "beard_thin"
    dry: bool = True
    age: object = ()
    gaps: float = .5
    chests: str | None = None
    dig: dict | None = None
    icon: str = "compass"
    needs: tuple = ()
    ends: dict = field(default_factory=dict)
    find: bool = True
    apart: str | None = None
    land: bool | None = None                  # keep off water and coasts; None = yes for places on the surface of the overworld


class Kit:
    """Collects places and writes the data pack.

    lang: every text may be a string or {"en": ..., "vi": ...}; one pack holds one language, because a data pack alone cannot
    translate for each player. discover: "title" shows the name on the screen at the first visit, "toast" the usual advancement
    message, "both", "none". A player also finds the visited places in the advancement screen."""

    def __init__(self, namespace="wild", title="Wild Places", icon="spyglass", lang="en", discover="title", background="block/moss_block"):
        self.ns, self.title, self.icon, self.lang, self.discover, self.background = _id(namespace, "namespace"), title, icon, lang, discover, background
        self.places: dict[str, Place] = {}
        self.tables: dict[str, dict] = {}
        self.fights: dict[str, dict] = {}
        self.functions: dict[str, str] = {}
        self.loop: list[str] = []
        self.extra: dict[str, object] = {}

    def t(self, text) -> str:
        return text if isinstance(text, str) else text.get(self.lang) or text["en"]

    # ------------------------------------------------------------ describing
    def place(self, id, name, pools, **words) -> Place:
        """pools = a list of pieces (one is chosen), or {"start": [...], "rooms": [...]} for places made of several pieces.
        ground: "surface", "water" (feet are the water surface at sea level), or a fixed height. every = average distance in blocks.
        reach = how far pieces may lie from the middle. needs = pools that must appear. ends = {pool: pool used when nothing fits}."""
        _id(id, "place")
        unknown = set(words) - set(Place.__dataclass_fields__)
        if unknown:
            raise PlaceError(f"place {id}: unknown word {sorted(unknown)[0]!r}; known are {', '.join(sorted(set(Place.__dataclass_fields__) - {'id', 'name', 'pools'}))}")
        p = Place(id, name, pools if isinstance(pools, dict) else {"start": list(pools)}, **words)
        if "start" not in p.pools or not p.pools["start"]:
            raise PlaceError(f"place {id}: a pool named 'start' with at least one piece is needed")
        if isinstance(p.where, str) and p.where not in WHERE:
            raise PlaceError(f"place {id}: where={p.where!r} is unknown; use {', '.join(WHERE)} or a list of biomes")
        if p.every < 64:
            raise PlaceError(f"place {id}: every={p.every} blocks is too dense; 64 is the least, 300 to 900 feels right")
        limit = 116 if p.terrain != "none" else 128
        if not 1 <= p.reach <= limit:
            raise PlaceError(f"place {id}: reach={p.reach} must be 1 to {limit}")
        for pool, pieces in p.pools.items():
            for piece in pieces:
                for _, _, d in piece.joints:
                    if d["@pool"] and d["@pool"] not in p.pools:
                        raise PlaceError(f"place {id}, piece {piece.name}: a joint asks for the pool {d['@pool']!r}, but the place has only {', '.join(p.pools)}")
        deep = {q.feet - q.box[1] for q in p.pools["start"]}
        if len(deep) > 1:                                                     # the start height belongs to the place, not to the piece
            for q in p.pools["start"]:
                q.box = (q.box[0], q.feet - max(deep), *q.box[2:])
        self._legs(p)
        self.places[id] = p
        return p

    def _legs(self, p: Place):
        """The game bends new ground to the lowest layer of a piece, so a foundation inside of the piece would dig a pit around it.
        Therefore the piece ends with its ground layer, and the columns below become legs: a second template that the game stands
        on the ground, column by column, before it sets the building over it. They reach the ground on every slope."""
        for pieces in p.pools.values() if p.terrain.startswith("beard") else ():
            for i, q in enumerate(pieces):
                m, y = q.m, q.feet - 1
                if q.follow or y - q.box[1] < 1:
                    continue
                below = m.a[:y]
                if m.carved is not None and m.carved[:y].any() or any(k[1] < y for k in m.data):
                    raise PlaceError(f"place {p.id}, piece {q.name}: there are rooms below the ground layer. Use terrain=\"none\", or make the cellar a piece of its own with a joint that looks down")
                high = max(LEG, y - q.box[1] + 1)
                columns, solid = {}, below[y - 1] > 0
                for z, x in np.argwhere(solid).tolist():
                    states = [m.palette[v] for v in below[:, z, x][::-1].tolist() if v]
                    full = [t for t in states if mb.is_full(t.partition("[")[0])] or ["dirt"]
                    columns[(x + m.x0, z + m.z0)] = [full[min(k, len(full) - 1)] for k in range(high)]
                top = _layers(m, y, m.h)
                if y + high + 6 > m.h:                                        # room for the air above
                    top = _taller(top, y + high + 6)
                for (x, z) in columns:                                        # uphill the legs start higher: the building clears what sticks out
                    for h in range(y + 1, y + high + 5):
                        if not top.a[h, z - m.z0, x - m.x0] and not top.carved[h, z - m.z0, x - m.x0]:
                            top.carved[h, z - m.z0, x - m.x0] = True
                pieces[i] = Piece(q.name, top, q.feet, q.weight, q.follow, q.age)
                pieces[i].legs = columns
        for q in p.pools["start"]:                                            # /function NS:place/ID needs a point to hold on to
            if not any(d["@name"] == "anchor" for _, _, d in q.joints):
                _set_anchor(q.m, q.feet)
                q.see_joints()

    def loot(self, id, items=(), rolls="3-6", always=()):
        """items = ["bread 1-3 *5", ...]: id, count, weight after the star; or a dict, see _entry(). always = given every time."""
        self.tables[_id(id, "loot table")] = {"items": list(items), "rolls": rolls, "always": list(always)}

    def fight(self, id, mob, total=3, at_once=2, more=(1, .5), pay=None, pause=30, spread=4, **tags):
        """A fight for trial spawners. more = extra creatures per extra player (total, at once). pay = loot table for every player.
        tags = data of the creature, for example CustomName, attributes, equipment."""
        self.fights[_id(id, "fight")] = {"mob": _mob(mob), "total": total, "at_once": at_once, "more": more, "pay": pay, "pause": pause, "spread": spread, "tags": tags}

    # ------------------------------------------------------------ loot
    def _range(self, text, where):
        a, _, b = str(text).partition("-")
        try:
            a, b = float(a), float(b or a)
        except ValueError:
            raise PlaceError(f"{where}: {text!r} is not a number or a range such as 2-5") from None
        return a if a == b else {"type": "minecraft:uniform", "min": a, "max": b}

    def _entry(self, table, item) -> dict:
        """"bread 1-3 *5" or {"item", "count", "weight", "name", "lore", "enchant": {id: level}, "wear": [.3, .8], "map_to": place, "components"}."""
        where = f"loot table {table}"
        if isinstance(item, str):
            bits = item.split()
            item = {"item": bits[0]}
            for b in bits[1:]:
                item["weight" if b.startswith("*") else "count"] = b.lstrip("*")
        name = str(item.get("item", "map" if "map_to" in item else "")).removeprefix("minecraft:")
        if name not in _ITEMS and not _ITEM_FAMILY.search(name):
            close = difflib.get_close_matches(name, _ITEMS, 1)
            raise PlaceError(f"{where}: there is no item {name!r}" + (f"; did you mean {close[0]}?" if close else ""))
        todo = []
        if "count" in item:
            todo.append({"function": "minecraft:set_count", "count": self._range(item["count"], where)})
        if "wear" in item:
            todo.append({"function": "minecraft:set_damage", "damage": {"type": "minecraft:uniform", "min": float(item["wear"][0]), "max": float(item["wear"][1])}})
        if "enchant" in item:
            todo.append({"function": "minecraft:set_enchantments", "enchantments": {f"minecraft:{k}": float(v) for k, v in item["enchant"].items()}})
        if "map_to" in item:
            if item["map_to"] not in self.places:
                raise PlaceError(f"{where}: map_to {item['map_to']!r} is not one of the places")
            todo.append({"function": "minecraft:exploration_map", "destination": f"{self.ns}:map/{item['map_to']}", "decoration": "minecraft:red_x", "zoom": 2, "search_radius": 50, "skip_existing_chunks": False})
        if "name" in item:
            todo.append({"function": "minecraft:set_name", "target": "item_name", "name": {"text": self.t(item["name"]), "color": item.get("color", "white")}})
        if "lore" in item:
            todo.append({"function": "minecraft:set_lore", "mode": "append", "lore": [{"text": self.t(line), "color": "gray", "italic": False} for line in item["lore"]]})
        if "components" in item:
            todo.append({"function": "minecraft:set_components", "components": item["components"]})
        out = {"type": "minecraft:item", "name": f"minecraft:{name}"}
        if "weight" in item:
            out["weight"] = int(float(item["weight"]))
        return {**out, **({"functions": todo} if todo else {})}

    def _table(self, id, kind="minecraft:chest") -> dict:
        t = self.tables[id]
        pools = [{"rolls": 1, "entries": [self._entry(id, i)]} for i in t["always"]]
        if t["items"]:
            pools.append({"rolls": self._range(t["rolls"], f"loot table {id}"), "entries": [self._entry(id, i) for i in t["items"]]})
        if not pools:
            raise PlaceError(f"loot table {id} is empty")
        return {"type": kind, "pools": pools}

    def key_item(self, key: dict) -> dict:
        """A key as an item stack, equal to what a loot table with the same description gives."""
        parts = {}
        if "name" in key:
            parts["minecraft:item_name"] = {"text": self.t(key["name"]), "color": key.get("color", "white")}
        if "lore" in key:
            parts["minecraft:lore"] = [{"text": self.t(line), "color": "gray", "italic": Byte(0)} for line in key["lore"]]
        return {"id": "minecraft:" + key["item"], "count": Int(1), **({"components": {**parts, **key.get("components", {})}} if parts or key.get("components") else {})}

    # ------------------------------------------------------------ blocks to .nbt
    def _data(self, place: Place, piece: Piece, name: str, tags: dict) -> dict:
        """Block entity content with the short words (@loot, @pool ...) replaced by real ids."""
        ns, out = self.ns, {k: v for k, v in tags.items() if not k.startswith("@")}
        if "@pool" in tags:
            out["pool"] = f"{ns}:{place.id}/{tags['@pool']}" if tags["@pool"] else "minecraft:empty"
            out["name"], out["target"] = f"{ns}:{tags['@name']}", f"{ns}:{tags['@target']}"
        table = tags.get("@loot") or (place.chests if name in CHESTS and not tags else None)
        if table:
            if table not in self.tables:
                raise PlaceError(f"piece {piece.name}: a chest wants the loot table {table!r}, which does not exist")
            out["LootTable"] = f"{ns}:chests/{table}"
        if "@fight" in tags:
            if tags["@fight"] not in self.fights:
                raise PlaceError(f"piece {piece.name}: the fight {tags['@fight']!r} does not exist")
            out["normal_config"] = out["ominous_config"] = f"{ns}:{tags['@fight']}"
        if "@vault" in tags:
            if tags["@vault"] not in self.tables:
                raise PlaceError(f"piece {piece.name}: a vault wants the loot table {tags['@vault']!r}, which does not exist")
            out["config"] = {"loot_table": f"{ns}:chests/{tags['@vault']}", "key_item": self.key_item(tags["@key"]), "activation_range": 4.0, "deactivation_range": 4.5}
        return out

    def template(self, place: Place, piece: Piece, first=False) -> bytes:
        """The piece as a structure file."""
        m, (x1, y1, z1, x2, y2, z2) = piece.m, piece.box
        x0, z0 = x1 - m.x0, z1 - m.z0
        cut = (slice(max(0, y1), y2 + 1), slice(z0, z2 - m.z0 + 1), slice(x0, x2 - m.x0 + 1))
        shift = max(0, y1) - y1
        a, carved = m.a[cut], m.carved[cut] if m.carved is not None else np.zeros(m.a[cut].shape, bool)
        used = sorted(set(np.unique(a[a > 0]).tolist()) | ({0} if (carved & (a == 0)).any() else set()))
        table = {v: i for i, v in enumerate(used)}
        blocks = []
        for y, z, x in np.argwhere((a > 0) | carved).tolist():
            v, at = int(a[y, z, x]), (x + x1, y + max(0, y1), z + z1)
            entry = {"pos": [Int(x), Int(y + shift), Int(z)], "state": Int(table[v])}
            name = m.palette[v].partition("[")[0]
            kind = ENTITY.get(name) or mb.block_entity(name)
            if kind:
                entry["nbt"] = {"id": f"minecraft:{kind}", **self._data(place, piece, name, m.data.get(at, {}))}
            blocks.append(entry)
        entities = [self._entity(e, piece) for e in m.entities]
        if first and place.find:                                              # lets the pack notice copies set with /place as well
            entities.append(self._entity(((x1 + x2) // 2, piece.feet, (z1 + z2) // 2, 0, "marker", {"Tags": ["@place", f"@place.{place.id}"]}), piece))
        body = {"size": [Int(v) for v in piece.size()], "palette": [mb._state_nbt(m.palette[v]) for v in used], "blocks": blocks, "entities": entities, "DataVersion": Int(mb.DATA_VERSION)}
        return gzip.compress(mb.nbt(body), 9, mtime=0)

    def legs_template(self, place: Place, piece: Piece) -> bytes:
        """The columns below a piece, written upwards from 0. The game asks only this first template of the pair for joints,
        so it repeats those of the piece, without a trace in the world."""
        m, (x1, y1, z1, *_rest) = piece.m, piece.box
        table, cells = {}, {}
        for (x, z), states in piece.legs.items():
            for k, state in enumerate(reversed(states)):
                cells[(x - x1, k, z - z1)] = (state, None)
        for (x, y, z), _look, data in piece.joints:
            cells[(x - x1, y - y1, z - z1)] = (m.get(x, y, z), {"id": "minecraft:jigsaw", **self._data(place, piece, "jigsaw", data), "final_state": "minecraft:structure_void"})
        blocks = [{"pos": [Int(v) for v in at], "state": Int(table.setdefault(state, len(table))), **({"nbt": data} if data else {})} for at, (state, data) in cells.items()]
        body = {"size": [Int(v) for v in piece.size()], "palette": [mb._state_nbt(t) for t in table], "blocks": blocks, "entities": [], "DataVersion": Int(mb.DATA_VERSION)}
        return gzip.compress(mb.nbt(body), 9, mtime=0)

    def _entity(self, e, piece):
        x, y, z, yaw, kind, tags = e
        at = [float(x - piece.box[0] + .5), float(y - piece.box[1]), float(z - piece.box[2] + .5)]
        tags = {**tags, "id": f"minecraft:{kind}", "Rotation": [Float(yaw), Float(0)]}
        if "Tags" in tags:
            tags["Tags"] = [self.ns + "." + t[1:] if t.startswith("@") else t for t in tags["Tags"]]
        return {"pos": at, "blockPos": [Int(math.floor(v)) for v in at], "nbt": tags}

    # ------------------------------------------------------------ everything else
    def _ageing(self, place: Place, piece: Piece) -> list:
        """Processor list of one piece."""
        always = {"predicate_type": "minecraft:always_true"}

        def rules(rows):
            return {"processor_type": "minecraft:rule", "rules": [
                {"input_predicate": {"predicate_type": "minecraft:random_block_match", "block": f"minecraft:{a}", "probability": float(p)} if p < 1 else {"predicate_type": "minecraft:block_match", "block": f"minecraft:{a}"},
                 "location_predicate": always, "output_state": _state(b)} for a, p, b in rows]}
        out, loose = [], getattr(piece.m, "loose", {})
        if loose:
            out.append(rules([r for real, stand in loose.items() for r in ((stand, place.gaps, "air"), (stand, 1, real))]))
        age = place.age if piece.age is None else piece.age
        rows = []
        for step in ([age] if isinstance(age, str) else age):
            if isinstance(step, str):
                if step not in AGES:
                    raise PlaceError(f"place {place.id}: ageing {step!r} is unknown; use {', '.join(AGES)} or rows of [block, share, becomes]")
                rows += AGES[step]
            else:
                rows.append(step)
        for a, p, b in rows:
            for n in (a, b):
                if n not in mb.BLOCKS:
                    raise PlaceError(f"place {place.id}: ageing names an unknown block {n!r}")
        if rows:
            out.append(rules(rows))
        if piece.follow:                                                      # a path over water becomes a plank bridge
            out.append({"processor_type": "minecraft:rule", "rules": [{"input_predicate": {"predicate_type": "minecraft:block_match", "block": f"minecraft:{b}"}, "location_predicate": {"predicate_type": "minecraft:block_match", "block": "minecraft:water"},
                                                                       "output_state": _state("spruce_planks")} for b in ("dirt_path", "coarse_dirt", "gravel", "rooted_dirt", "cobblestone", "mossy_cobblestone")]})
        if place.dig:
            soil = place.dig.get("in", "gravel")
            if soil not in ("gravel", "sand"):
                raise PlaceError(f"place {place.id}: dig works in gravel or sand, not in {soil!r}")
            if place.dig.get("loot") not in self.tables:
                raise PlaceError(f"place {place.id}: dig needs the name of a loot table")
            out.append({"processor_type": "minecraft:capped", "limit": int(place.dig.get("count", 2)), "delegate": {"processor_type": "minecraft:rule", "rules": [
                {"input_predicate": {"predicate_type": "minecraft:block_match", "block": f"minecraft:{soil}"}, "location_predicate": always, "output_state": _state(f"suspicious_{soil}"),
                 "block_entity_modifier": {"type": "minecraft:append_loot", "loot_table": f"{self.ns}:dig/{place.dig['loot']}"}}]}})
        return out

    def files(self) -> dict:
        """path -> dict, text or bytes of the whole data pack."""
        if not self.places:
            raise PlaceError("there are no places in this kit")
        ns, out = self.ns, {}
        d = f"data/{ns}"
        low = mc_versions.drawn("data")["min_format"]
        out["pack.mcmeta"] = {"pack": {"description": self.t(self.title), "min_format": [low[0], 0], "max_format": low}}
        for p in self.places.values():
            names = set()
            for pool, pieces in p.pools.items():
                elements = []
                for q in pieces:
                    if q.name in names:
                        raise PlaceError(f"place {p.id}: two pieces are called {q.name}")
                    names.add(q.name)
                    at = f"{p.id}/{q.name}"
                    out[f"{d}/structure/{at}.nbt"] = self.template(p, q, pool == "start")
                    ageing = self._ageing(p, q)
                    if ageing:
                        out[f"{d}/worldgen/processor_list/{at}.json"] = {"processors": ageing}
                    one = {"element_type": "minecraft:single_pool_element", "location": f"{ns}:{at}", "projection": "terrain_matching" if q.follow else "rigid",
                           "processors": f"{ns}:{at}" if ageing else "minecraft:empty", **({"override_liquid_settings": "ignore_waterlogging"} if p.dry else {})}
                    if q.legs:
                        out[f"{d}/structure/{at}_legs.nbt"] = self.legs_template(p, q)
                        down = {"processor_type": "minecraft:gravity", "heightmap": "OCEAN_FLOOR", "offset": -1}
                        out[f"{d}/worldgen/processor_list/{at}_legs.json"] = {"processors": [down, *(a for a in ageing if a["processor_type"] == "minecraft:rule")]}
                        one = {"element_type": "minecraft:list_pool_element", "projection": "rigid", "elements": [{**one, "location": f"{ns}:{at}_legs", "processors": f"{ns}:{at}_legs"}, one]}
                    elements.append({"weight": q.weight, "element": one})
                end = p.ends.get(pool)
                if end and end not in p.pools:
                    raise PlaceError(f"place {p.id}: ends names the pool {end!r}, which does not exist")
                out[f"{d}/worldgen/template_pool/{p.id}/{pool}.json"] = {"fallback": f"{ns}:{p.id}/{end}" if end else "minecraft:empty", "elements": elements}
            depth = p.pools["start"][0].feet - p.pools["start"][0].box[1]
            spot = {"start_height": {"absolute": 1 - depth}, "project_start_to_heightmap": "WORLD_SURFACE_WG",
                    **({"dimension_padding": {"bottom": SEA + 1 + 64, "top": 0}} if self._on_land(p) else {})} if p.ground == "surface" \
                else {"start_height": {"absolute": (SEA if p.ground == "water" else int(p.ground)) + 1 - depth}}
            out[f"{d}/worldgen/structure/{p.id}.json"] = {"type": "minecraft:jigsaw", "biomes": f"#{ns}:has_structure/{p.id}", "step": "surface_structures", "spawn_overrides": {}, "terrain_adaptation": p.terrain,
                                                          "start_pool": f"{ns}:{p.id}/start", "size": p.size, **spot, "max_distance_from_center": p.reach, "use_expansion_hack": False,
                                                          **({"liquid_settings": "ignore_waterlogging"} if p.dry else {})}
            space = max(3, round(p.every / 16))
            out[f"{d}/worldgen/structure_set/{p.id}.json"] = {"structures": [{"structure": f"{ns}:{p.id}", "weight": 1}],
                                                             "placement": {"type": "minecraft:random_spread", "spacing": space, "separation": max(1, int(space * .4)), "salt": zlib.crc32(f"{ns}:{p.id}".encode()) & 0x7FFFFFFF,
                                                                           **({"exclusion_zone": {"other_set": p.apart if ":" in p.apart else f"{ns}:{p.apart}", "chunk_count": 6}} if p.apart else {})}}
            biomes = WHERE[p.where] if isinstance(p.where, str) else p.where
            out[f"{d}/tags/worldgen/biome/has_structure/{p.id}.json"] = {"values": [b if ":" in b else f"minecraft:{b}" for b in biomes]}
            out[f"{d}/tags/worldgen/structure/map/{p.id}.json"] = {"values": [f"{ns}:{p.id}"]}
            if p.dig:
                out[f"{d}/loot_table/dig/{p.dig['loot']}.json"] = self._table(p.dig["loot"], "minecraft:archaeology")
        out[f"{d}/tags/worldgen/structure/all.json"] = {"values": [f"{ns}:{i}" for i in self.places]}
        for id in self.tables:
            out[f"{d}/loot_table/chests/{id}.json"] = self._table(id)
        for id, f in self.fights.items():
            if f["pay"] and f["pay"] not in self.tables:
                raise PlaceError(f"fight {id}: the loot table {f['pay']!r} does not exist")
            out[f"{d}/trial_spawner/{id}.json"] = {"spawn_range": f["spread"], "total_mobs": float(f["total"]), "simultaneous_mobs": float(f["at_once"]), "total_mobs_added_per_player": float(f["more"][0]),
                                                   "simultaneous_mobs_added_per_player": float(f["more"][1]), "ticks_between_spawn": f["pause"], "spawn_potentials": [{"weight": 1, "data": {"entity": {"id": f["mob"], **f["tags"]}}}],
                                                   **({"loot_tables_to_eject": [{"weight": 1, "data": f"{ns}:chests/{f['pay']}"}]} if f["pay"] else {"loot_tables_to_eject": []})}
        self._advancements(out)
        self._functions(out)
        out.update({(k if k.startswith("data/") else f"{d}/{k}"): v for k, v in self.extra.items()})
        return out

    @staticmethod
    def _on_land(p: Place) -> bool:
        """The game has no word for "not on water". But a structure may not start below a given height, and nothing of it may lie
        lower: with a limit just above the sea, whatever would stand on a lake, river or coast is left out."""
        if p.land is not None:
            return p.land
        wet = isinstance(p.where, str) and p.where in ("ocean", "beach", "river", "swamp", "nether", "end")
        return p.terrain.startswith("beard") and not wet

    def _advancements(self, out):
        ns, d = self.ns, f"data/{self.ns}/advancement"
        out[f"{d}/root.json"] = {"display": {"icon": {"id": f"minecraft:{self.icon}"}, "title": self.t(self.title), "description": "", "background": f"minecraft:{self.background}", "show_toast": False, "announce_to_chat": False},
                                 "criteria": {"found": {"trigger": "minecraft:impossible"}}}
        for p in self.places.values():
            out[f"{d}/{p.id}.json"] = {"parent": f"{ns}:root", "display": {"icon": {"id": f"minecraft:{p.icon}"}, "title": self.t(p.name), "description": self.t(p.hint), "show_toast": self.discover in ("toast", "both"), "announce_to_chat": False},
                                       "criteria": {"generated": {"trigger": "minecraft:location", "conditions": {"player": [{"condition": "minecraft:entity_properties", "entity": "this", "predicate": {"location": {"structures": f"{ns}:{p.id}"}}}]}},
                                                    "placed": {"trigger": "minecraft:impossible"}},
                                       "requirements": [["generated", "placed"]], "rewards": {"function": f"{ns}:found/{p.id}"}}

    def _functions(self, out):
        ns, d, words = self.ns, f"data/{self.ns}/function", TEXT[self.lang if self.lang in TEXT else "en"]
        say = lambda v: json.dumps(v, ensure_ascii=False)  # noqa: E731
        near = [p for p in self.places.values() if p.find]
        load = [f"scoreboard objectives add {ns} dummy", f"scoreboard objectives add {ns}_find trigger", f"schedule function {ns}:loop 10t replace"]
        loop = [f"schedule function {ns}:loop 10t replace", f"scoreboard players add #beat {ns} 1"]
        locks = {k: v for p in self.places.values() for pieces in p.pools.values() for q in pieces for k, v in getattr(q.m, "locks", {}).items()}
        doors = {}                                                             # a function is called like the piece with the door; the tag in the world keeps its key
        for k, piece in sorted(((k, q.name) for p in self.places.values() for pieces in p.pools.values() for q in pieces for k in getattr(q.m, "locks", {})), key=lambda x: (x[1], x[0])):
            if k not in doors:
                same = sum(name == piece or name.startswith(f"{piece}_door") for name in doors.values())
                doors[k] = piece + (f"_door{same + 1}" if same or piece in ("look", "open", "row") else "")
        if locks:
            loop.append(f"execute as @e[type=marker,tag={ns}.lock] at @s if entity @a[distance=..32] run function {ns}:lock/look")
            out[f"{d}/lock/look.mcfunction"] = [f"execute if entity @s[tag={ns}.lock.{k}] run return run function {ns}:lock/{doors[k]}" for k in sorted(locks)]
        for k, v in sorted(locks.items()):
            test = " ".join(f"if block ^{a} ^{b} ^{c} minecraft:lever[powered={'true' if r == '1' else 'false'}]" for (a, b, c), r in zip(v["levers"], v["right"]))
            x1, y1, z1, x2, y2, z2 = v["door"]
            lines = [f"execute if entity @s[tag=!{ns}.open] {test} run function {ns}:lock/open", f"execute unless entity @s[tag={ns}.open] run return 0", f"scoreboard players add @s {ns} 1"]
            for i, y in enumerate(range(y1, y2 + 1), 2):                      # one row for each beat, from the ground up
                lines += [f"execute if score @s {ns} matches {i} positioned ^{(x1 + x2) / 2:g} ^{y} ^{z1} run function {ns}:lock/row", f"execute if score @s {ns} matches {i} run fill ^{x1} ^{y} ^{z1} ^{x2} ^{y} ^{z2} air"]
            out[f"{d}/lock/{doors[k]}.mcfunction"] = [*lines, f"execute if score @s {ns} matches {y2 - y1 + 3}.. run kill @s"]
        if locks:
            out[f"{d}/lock/open.mcfunction"] = [f"tag @s add {ns}.open", f"scoreboard players set @s {ns} 0", "playsound minecraft:block.iron_door.open block @a ~ ~ ~ 1.2 0.5", "playsound minecraft:block.trial_spawner.open_shutter block @a ~ ~ ~ 1 0.6"]
            out[f"{d}/lock/row.mcfunction"] = ["playsound minecraft:block.piston.extend block @a ~ ~ ~ 1.2 0.5", "playsound minecraft:block.grindstone.use block @a ~ ~ ~ 0.8 0.5", "particle minecraft:falling_dust{block_state:\"minecraft:tuff_bricks\"} ~ ~1 ~ 1 0.2 0.3 0 24"]
        loop += self.loop
        if near:
            loop.append(f"execute if score #beat {ns} matches 4.. as @a[gamemode=!spectator] at @s run function {ns}:near")
            out[f"{d}/near.mcfunction"] = [f"execute if entity @s[advancements={{{ns}:{p.id}=false}}] if entity @e[type=marker,tag={ns}.place.{p.id},distance=..14] run advancement grant @s only {ns}:{p.id} placed" for p in near]
        loop += [f"execute if score #beat {ns} matches 4.. run scoreboard players set #beat {ns} 0", f"execute as @a[scores={{{ns}_find=1..}}] at @s run function {ns}:find/ask", f"scoreboard players enable @a {ns}_find"]
        out["data/minecraft/tags/function/load.json"] = {"values": [f"{ns}:load"]}
        out[f"{d}/load.mcfunction"], out[f"{d}/loop.mcfunction"] = load, loop
        for p in self.places.values():
            head = [f"advancement grant @s only {ns}:root"]
            if self.discover in ("title", "both"):
                head += ["title @s times 10 50 25", f"title @s subtitle {say({'text': self.t(p.hint), 'color': 'gray'})}", f"title @s title {say({'text': self.t(p.name), 'color': 'white'})}", "playsound minecraft:block.bell.resonate ambient @s ~ ~ ~ 0.5 0.8"]
            out[f"{d}/found/{p.id}.mcfunction"] = head
            out[f"{d}/place/{p.id}.mcfunction"] = [f"# stand where the place belongs, then: /function {ns}:place/{p.id}", f"place jigsaw {ns}:{p.id}/start {ns}:anchor {max(1, p.size)} ~ ~ ~"]
        # /trigger NAMESPACE_find: three measured distances give the direction, because /locate tells a function only how far it is
        ask = [f"scoreboard players set @s {ns}_find 0", f"execute store result score #now {ns} run time query gametime", f"execute if score @s {ns} > #now {ns} run return run tellraw @s {say({'text': words['wait'], 'color': 'gray'})}",
               f"scoreboard players operation @s {ns} = #now {ns}", f"scoreboard players add @s {ns} 600", f"tellraw @s {say({'text': words['head'], 'color': 'gray'})}"]
        for p in self.places.values():
            ask.append(f"function {ns}:find/{p.id}")
            where, score = f"run locate structure {ns}:{p.id}", lambda n: {"score": {"name": n, "objective": ns}, "color": "white"}  # noqa: E731
            lines = [f"scoreboard players set #east {ns} 0", f"execute store result score #east {ns} {where}",
                     f"execute if score #east {ns} matches ..0 run return run tellraw @s {say(['', {'text': '  ' + self.t(p.name) + '  '}, {'text': words['none'], 'color': 'gray'}])}",
                     f"execute positioned ~64 ~ ~ store result score #x {ns} {where}", f"execute positioned ~ ~ ~64 store result score #z {ns} {where}"]
            lines += [f"scoreboard players operation #distance {ns} = #east {ns}", *(f"scoreboard players operation #{v} {ns} *= #{v} {ns}" for v in ("east", "x", "z")), f"scoreboard players operation #south {ns} = #east {ns}",
                      f"scoreboard players operation #east {ns} -= #x {ns}", f"scoreboard players operation #south {ns} -= #z {ns}", f"scoreboard players add #east {ns} 4096", f"scoreboard players add #south {ns} 4096", f"function {ns}:find/side"]
            for i, name in enumerate(words["dirs"]):
                lines.append(f"execute if score #direction {ns} matches {i} run return run tellraw @s {say(['', {'text': '  ' + self.t(p.name) + '  '}, score('#distance'), {'text': ' ' + words['blocks'] + ', ' + name, 'color': 'gray'}])}")
            out[f"{d}/find/{p.id}.mcfunction"] = lines
        out[f"{d}/find/ask.mcfunction"] = ask
        # #east and #south say how far the place lies that way. A side counts as slanted when the smaller part is above 2/5 of the larger one.
        out[f"{d}/find/side.mcfunction"] = [f"scoreboard players set #five {ns} 5", f"scoreboard players set #two {ns} 2", f"scoreboard players set #less {ns} -1", f"scoreboard players set #direction {ns} 0"] + [
            line for v in ("east", "south") for line in (f"scoreboard players operation #{v}_part {ns} = #{v} {ns}", f"execute if score #{v}_part {ns} matches ..-1 run scoreboard players operation #{v}_part {ns} *= #less {ns}",
                                                                   f"scoreboard players operation #{v}_size {ns} = #{v}_part {ns}", f"scoreboard players operation #{v}_part {ns} *= #two {ns}", f"scoreboard players operation #{v}_size {ns} /= #two {ns}",
                                                                   f"scoreboard players operation #{v}_part {ns} /= #five {ns}", f"scoreboard players operation #{v}_size {ns} *= #two {ns}")] + [
            f"execute if score #east_size {ns} > #south_part {ns} if score #south_size {ns} > #east_part {ns} run return run function {ns}:find/slant", f"execute if score #east_size {ns} >= #south_size {ns} if score #east {ns} matches 0.. run return run scoreboard players set #direction {ns} 6",
            f"execute if score #east_size {ns} >= #south_size {ns} run return run scoreboard players set #direction {ns} 2", f"execute if score #south {ns} matches ..-1 run scoreboard players set #direction {ns} 4"]
        out[f"{d}/find/slant.mcfunction"] = [f"execute if score #south {ns} matches 0.. if score #east {ns} matches 0.. run scoreboard players set #direction {ns} 7", f"execute if score #south {ns} matches 0.. if score #east {ns} matches ..-1 run scoreboard players set #direction {ns} 1",
                                             f"execute if score #south {ns} matches ..-1 if score #east {ns} matches ..-1 run scoreboard players set #direction {ns} 3", f"execute if score #south {ns} matches ..-1 if score #east {ns} matches 0.. run scoreboard players set #direction {ns} 5"]
        out[f"{d}/remove.mcfunction"] = [f"# run this before you take the pack out of the world", f"schedule clear {ns}:loop", f"kill @e[type=marker,tag={ns}.lock]", f"kill @e[type=marker,tag={ns}.place]",
                                         f"scoreboard objectives remove {ns}", f"scoreboard objectives remove {ns}_find"]
        for name, body in self.functions.items():
            out[f"{d}/{name}.mcfunction"] = body

    def write(self, folder) -> dict:
        """Writes folder/NAMESPACE/ (data pack) and folder/NAMESPACE.zip. Returns {path: size}."""
        folder = Path(folder)
        files = {}
        for path, body in self.files().items():
            if isinstance(body, dict):
                body = json.dumps(body, ensure_ascii=False, indent=1) + "\n"
            elif isinstance(body, list):
                body = "\n".join(body) + "\n"
            files[path] = body.encode() if isinstance(body, str) else body
        base = folder / self.ns
        old = [q for q in base.rglob("*") if q.is_file()] if (base / "pack.mcmeta").is_file() else []
        for q in old:                                                         # files of an earlier run that are no longer written
            if q.relative_to(base).as_posix() not in files:
                q.unlink()
        for path, body in files.items():
            (base / path).parent.mkdir(parents=True, exist_ok=True)
            (base / path).write_bytes(body)
        with zipfile.ZipFile(folder / f"{self.ns}.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted(files):
                z.writestr(zipfile.ZipInfo(path, DATE), files[path], zipfile.ZIP_DEFLATED)
        return {k: len(v) for k, v in files.items()}


def _state(block: str) -> dict:
    return mb._state_nbt(mb.canonical(block))


def anchor(m: Map, x, feet, z, keep=None):
    """The point that lands on you with /function NAMESPACE:place/ID. Pieces without one get it near their middle."""
    joint(m, x, feet - 1, z, "up", "", keep=keep, name="anchor")


# ================================================================ putting a place together without the game
@dataclass
class Put:
    """A piece at its position: turn clockwise, then move by at."""
    piece: Piece
    turn: int
    at: tuple
    pool: str
    box: tuple = ()
    boss: "Put | None" = None                 # the piece it was attached to, when it lies inside that piece


def _spin(x, z, turn):
    for _ in range(turn % 4):
        x, z = -z, x
    return x, z


def _boxed(piece, turn, at):
    x1, y1, z1, x2, y2, z2 = piece.box
    a, b = _spin(x1, z1, turn), _spin(x2, z2, turn)
    return (min(a[0], b[0]) + at[0], y1 + at[1], min(a[1], b[1]) + at[2], max(a[0], b[0]) + at[0], y2 + at[1], max(a[1], b[1]) + at[2])


def _meet(a, b):
    return all(a[i] <= b[i + 3] and b[i] <= a[i + 3] for i in range(3))


def _within(a, b):
    return all(a[i] >= b[i] and a[i + 3] <= b[i + 3] for i in range(3))


def assemble(place: Place, seed: int, ground, water=None) -> list[Put]:
    """The jigsaw of the game in short: same rules for joints, turns, room and heights, other random numbers.
    ground(x, z) = first free block of the land; water = first free block above the water, if there is any."""
    rng = random.Random(seed)

    def surface(x, z):
        return max(ground(x, z), water) if water is not None else ground(x, z)

    def shuffled(pool):
        pieces = [p for p in place.pools.get(pool, ()) for _ in range(p.weight)]
        rng.shuffle(pieces)
        return list({id(p): p for p in pieces}.values())
    first = shuffled("start")[0]
    turn = rng.randrange(4)
    flat = _boxed(first, turn, (0, 0, 0))
    mid = (flat[0] + flat[3]) // 2, (flat[2] + flat[5]) // 2
    y = surface(0, 0) if place.ground == "surface" else (water if water is not None else 0)
    at = (-mid[0], y - first.feet, -mid[1])
    puts = [Put(first, turn, at, "start", _boxed(first, turn, at))]
    queue = deque([(puts[0], 0)])
    while queue:
        up, depth = queue.popleft()
        order = list(up.piece.joints)
        rng.shuffle(order)
        for (jx, jy, jz), look, data in sorted(order, key=lambda j: -j[2]["selection_priority"]):
            pool = data["@pool"]
            if not pool:
                continue
            for _ in range(up.turn):
                look = CLOCKWISE[look]
            x, z = _spin(jx, jz, up.turn)
            here = (x + up.at[0], jy + up.at[1], z + up.at[2])
            step = (*DIRS[look], 0) if look in DIRS else (0, 0, 1 if look == "up" else -1)
            goal = (here[0] + step[0], here[1] + step[2], here[2] + step[1])
            inside = all(up.box[i] <= goal[i] <= up.box[i + 3] for i in range(3))
            choice = (shuffled(pool) if depth < place.size else []) + shuffled(place.ends.get(pool, ""))
            done = False
            for q in choice:
                for turn in rng.sample(range(4), 4):
                    for (qx, qy, qz), face, other in q.joints:
                        for _ in range(turn):
                            face = CLOCKWISE[face]
                        if face != (OPP.get(look) or {"up": "down", "down": "up"}[look]) or other["@name"] != data["@target"] or look not in DIRS and data["joint"] == "aligned" and turn != up.turn:
                            continue
                        sx, sz = _spin(qx, qz, turn)
                        high = goal[1] if not (up.piece.follow or q.follow) else surface(here[0], here[2])
                        at = (goal[0] - sx, high - qy, goal[2] - sz)
                        box = _boxed(q, turn, at)
                        far = max(abs(box[0]), abs(box[2]), abs(box[3]), abs(box[5])) > place.reach
                        if far or inside and not _within(box, up.box) or any(_meet(box, o.box) for o in puts if not (inside and o is up) and not (o.boss and o.boss is not up and _within(o.box, o.boss.box) and inside)):
                            continue
                        put = Put(q, turn, at, pool, box, up if inside else None)
                        puts.append(put)
                        queue.append((put, depth + 1))
                        done = True
                        break
                    if done:
                        break
                if done:
                    break
    return puts


GROUNDS = ("flat", "slope", "hill", "bumps")


def test_ground(kind: str, seed: int, level: int):
    """Height functions for tests: flat, slope (1 in 5), hill (a dome 14 high), bumps, river (a bed 7 deep, banks on both sides)."""
    way = seed * 2.399

    def at(x, z):
        u, v = x * math.cos(way) + z * math.sin(way), z * math.cos(way) - x * math.sin(way)
        rough = float(mb.value_noise(x / 17, z / 17, seed=seed))
        if kind == "slope":
            return level + round(u * .2 + rough)
        if kind == "hill":
            return level + round(14 * (math.exp(-((u + 9) ** 2 + v * v) / 1400) - .94) + rough)
        if kind == "bumps":
            return level + round(3.2 * rough)
        if kind == "river":
            bend = 5 * math.sin(v / 26)
            return level - 7 + round(9 * float(mb.smooth(9, 17, abs(u + bend))) + rough * .8)
        return level
    return at


def raise_site(place: Place, seed=0, ground="flat", spread=None, rest=False) -> "Site":
    """Builds one copy of the place on test ground. rest=True keeps the blocks that may be missing, otherwise all are gone."""
    wet = place.ground == "water"
    level = max(q.feet - q.box[1] for ps in place.pools.values() for q in ps) + 30
    land = test_ground("river" if wet else ground, seed, level)
    puts = assemble(place, seed, land, level if wet else None)
    x1, z1 = min(p.box[0] for p in puts) - 8, min(p.box[2] for p in puts) - 8
    x2, z2 = max(p.box[3] for p in puts) + 8, max(p.box[5] for p in puts) + 8
    half = max(-x1, x2, -z1, z2) + 1
    top = np.array([[land(x, z) for x in range(-half, half + 1)] for z in range(-half, half + 1)])
    m = Map(2 * half + 1, int(max(max(p.box[4] for p in puts), top.max())) + 6, 2 * half + 1, seed=seed)
    m.terrain(top - 1, [("grass_block", 1), ("dirt", 3), ("stone", 999)] if not wet else [("gravel", 1), ("dirt", 2), ("stone", 999)])
    if wet:
        m.a[(m.a == 0) & (np.arange(m.h)[:, None, None] < level)] = m.id("water")
        shore = (top >= level)
        m.a[top[shore] - 1, *np.nonzero(shore)] = m.id("grass_block")
    bare, owner = m.a.copy(), np.full(m.a.shape, -1, np.int16)
    clash = []
    for i, p in enumerate(puts):
        _stamp(m, p, surface_of(m, bare) if p.piece.follow else None, owner, i, clash, top)
    site = Site(place, m, puts, bare, owner, clash, top, level if wet else None)
    site.finish(rest)
    return site


def surface_of(m, a):
    solid = a > 0
    return np.where(solid.any(0), m.h - np.argmax(solid[::-1], 0), 0)


def _stamp(m: Map, p: Put, follow, owner, number, clash, firm=None):
    """Write one piece the way the game does: air on purpose clears, path pieces take the height of each column.
    firm = first free block above the solid ground of each column, for the legs."""
    src = p.piece.m
    cells = (src.a > 0) | (src.carved if src.carved is not None else False)
    for (x, y, z), data in src.data.items():                                  # joints that leave no trace
        if str(data.get("final_state")).endswith("structure_void"):
            cells[y, z - src.z0, x - src.x0] = False
    ys, zs, xs = np.nonzero(cells)
    X, Z = xs + src.x0, zs + src.z0
    for _ in range(p.turn):
        X, Z = -Z, X
    X, Z = X + p.at[0] - m.x0, Z + p.at[2] - m.z0
    Y = ys + p.at[1] if follow is None else follow[np.clip(Z, 0, m.d - 1), np.clip(X, 0, m.w - 1)] - 1 + ys - p.piece.box[1]
    ok = (X >= 0) & (X < m.w) & (Z >= 0) & (Z < m.d) & (Y >= 0) & (Y < m.h)
    table = np.array([m.id(mb.rotate(s, p.turn) if not s.startswith("jigsaw") else mb.parse(s)[0]) for s in src.palette], np.uint16)
    i = (Y[ok], Z[ok], X[ok])
    v = table[src.a[ys[ok], zs[ok], xs[ok]]]
    both = (owner[i] >= 0) & (m.a[i] > 0) & (v != m.a[i])
    if both.any():
        a, b, c = (int(q[both][0]) for q in i)
        clash.append(f"{p.piece.name} cuts {int(both.sum())} blocks of another piece at {c + m.x0} {a} {b + m.z0}")
    m.a[i], owner[i] = v, number
    for (x, z), states in p.piece.legs.items():                               # legs: from the ground layer down to the first solid block
        x, z = _spin(x, z, p.turn)
        x, z, y = x + p.at[0] - m.x0, z + p.at[2] - m.z0, p.piece.feet - 1 + p.at[1]
        for k, state in enumerate(states if firm is not None and 0 <= x < m.w and 0 <= z < m.d else ()):
            if y - 1 - k < firm[z, x]:
                break
            m.a[y - 1 - k, z, x], owner[y - 1 - k, z, x] = m.id(state), number
    for (x, y, z), data in src.data.items():
        x, z = _spin(x, z, p.turn)
        x, z = x + p.at[0], z + p.at[2]
        y = y + p.at[1] if follow is None else int(follow[z - m.z0, x - m.x0]) - 1 + y - p.piece.box[1]
        if "final_state" in data:
            if not data["final_state"].endswith("structure_void"):
                m.set(x, y, z, _turned(data["final_state"], p.turn))
        else:
            m.data[(x, y, z)] = data


def _turned(state, turn):
    return mb.rotate(mb.canonical(state), turn)


@dataclass
class Site:
    """One copy of a place on test ground, with the questions one asks about it."""
    place: Place
    m: Map
    puts: list
    bare: np.ndarray
    owner: np.ndarray
    clash: list
    top: np.ndarray
    water: int | None = None
    dry: np.ndarray | None = None             # visit(): cells that were built as air
    lost: tuple | None = None                 # visit(): (wrong blocks, all blocks, example)

    def spot(self, put: Put, p) -> tuple:
        x, z = _spin(p[0], p[2], put.turn)
        x, z = round(x + put.at[0]), round(z + put.at[2])
        return (x, round(p[1] + put.at[1]), z)

    def finish(self, rest):
        m = self.m
        for p in self.puts:
            for real, stand in getattr(p.piece.m, "loose", {}).items():
                hit = (self.owner == self.puts.index(p)) & np.isin(m.a, [i for i, s in enumerate(m.palette) if s == stand])
                m.a[hit] = m.id(real) if rest else 0
            for v in getattr(p.piece.m, "locks", {}).values():                # doors count as open
                a, b = self.spot(p, v["box"][:3]), self.spot(p, v["box"][3:])
                m.box(*a, *b, "air")

    def report(self) -> list[str]:
        """What is wrong with this copy, in words. Empty = fine."""
        m, out = self.m, [f"overlap: {c}" for c in self.clash]
        names = {p.pool for p in self.puts}
        out += [f"missing: no piece of the pool {n!r} found room" for n in self.place.needs if n not in names]
        out += self._floating() + self._hanging() + self._rooms() + self._chests() + self._flooded()
        out += [p for p in m.problems() if not self._natural(p) and not p.startswith("open to the void")]
        return out

    def _natural(self, text):
        """Problems of the test ground itself, not of the place."""
        at = re.search(r"at (-?\d+) (\d+) (-?\d+)$", text)
        return at and self.owner[int(at[2]), int(at[3]) - self.m.z0, int(at[1]) - self.m.x0] < 0 or text.endswith("in total")

    def _floating(self):
        m = self.m
        fluid = np.array([i == 0 or s.startswith(("water", "lava")) for i, s in enumerate(m.palette)])
        solid = ~fluid[m.a]
        seen = _connected(solid, solid & (self.owner < 0))
        lost = np.argwhere(solid & ~seen)
        return [f"floating: {len(lost)} blocks touch nothing that stands on the ground, one is {m.name(x + m.x0, y, z + m.z0)} at {x + m.x0} {y} {z + m.z0} ({self.puts[self.owner[y, z, x]].piece.name})" for y, z, x in lost[:1].tolist()]

    def _hanging(self, most=4):
        """Floors whose foundation ends above the ground."""
        out, m = [], self.m
        void = np.array([k == 0 or t.startswith(("water", "lava")) or bool(mb._PLANTS.search(t.partition("[")[0])) for k, t in enumerate(m.palette)])
        hollow_ = void[m.a]                                                   # a cave under the ground is no gap: only air that daylight reaches counts
        seen = hollow_ & ~np.flip(np.logical_or.accumulate(np.flip(~hollow_, 0), 0), 0)
        for _ in range(3):
            big = np.pad(seen, ((0, 0), (1, 1), (1, 1)))
            seen = seen | hollow_ & (big[:, :-2, 1:-1] | big[:, 2:, 1:-1] | big[:, 1:-1, :-2] | big[:, 1:-1, 2:])
        for i, p in enumerate(self.puts):
            floor = p.piece.feet - 1 + p.at[1]
            if p.piece.follow or not 0 < floor < m.h or self.place.ground not in ("surface", "water") or self.place.ground == "water" and p.pool != "start":
                continue
            low, deep, at = 0, 0, None
            for z, x in np.argwhere((self.owner[floor] == i) & (m.a[floor] > 0)).tolist():
                y = floor
                while y > 0 and self.owner[y, z, x] >= 0 and not void[m.a[y, z, x]]:
                    y -= 1
                gap = 0
                while y - gap > 0 and seen[y - gap, z, x]:
                    gap += 1
                if gap:
                    low += 1
                    if gap > deep:
                        deep, at = gap, (x + m.x0, floor, z + m.z0)
            share = low / max(1, int(((self.owner[floor] == i) & (m.a[floor] > 0)).sum()))
            if low > most and (self.water is None or share > .7):              # things in a river may stick out over the bed
                out.append(f"hanging: the foundation of {p.piece.name} ends above the ground in {low} columns, {deep} blocks at {at[0]} {at[1]} {at[2]}; give it longer legs()")
        return out

    def _rooms(self):
        """Every mark of every piece has to be reachable on foot from outside."""
        goals = {f"{p.piece.name}/{k}": self.spot(p, v) for p in self.puts for k, v in p.piece.m.marks.items() if k not in ("feet",)}
        for p in self.puts:                                                   # marks of path pieces lie on the ground
            if p.piece.follow:
                for k in p.piece.m.marks:
                    x, _, z = goals[f"{p.piece.name}/{k}"]
                    goals[f"{p.piece.name}/{k}"] = (x, int(self.top[z - self.m.z0, x - self.m.x0]), z)
        if not goals:
            return []
        b, ok = max((p.box for p in self.puts), key=lambda b: (b[3] - b[0]) * (b[5] - b[2])), {}
        for x, z in (((b[0] + b[3]) // 2, b[5] + 4), (b[3] + 4, (b[2] + b[5]) // 2), ((b[0] + b[3]) // 2, b[2] - 4), (b[0] - 4, (b[2] + b[5]) // 2)):
            if self.water:                                                    # swimmers start at the surface of the river
                if self.m.get(x, self.water - 1, z) != "water[level=0]":
                    continue
                start = (x, self.water - 1, z)
            else:
                start = (x, int(self.top[z - self.m.z0, x - self.m.x0]), z)
            self.seen = self.m.reach(start)
            for k, v in goals.items():
                ok[k] = ok.get(k) or self.m._feet(self.seen, v) is not None
            if ok and all(ok.values()):
                break
        for k in [k for k, good in ok.items() if not good]:         # a cliff may part a place: it is enough when a way leads out of the picture
            seen = self.m.reach(goals[k])
            ok[k] = bool(seen[:, 0].any() or seen[:, -1].any() or seen[:, :, 0].any() or seen[:, :, -1].any())
        return [f"closed: nobody can walk to {k} at {goals[k][0]} {goals[k][1]} {goals[k][2]}" for k, good in ok.items() if not good]

    def _flooded(self):
        """Only for copies from a real world: rooms that ought to be dry, and blocks that are missing."""
        m, out = self.m, []
        wet = np.array([t.startswith(("water", "lava")) for t in m.palette])[m.a]
        if self.dry is not None and int((wet & self.dry).sum()) > 0:
            y, z, x = np.argwhere(wet & self.dry)[0].tolist()
            out.append(f"flooded: {int((wet & self.dry).sum())} cells that were built as air hold water, one at {x + m.x0} {y} {z + m.z0} ({self.puts[self.owner[y, z, x]].piece.name})")
        if self.lost:
            out.append(f"damaged: {self.lost[0]} of {self.lost[1]} blocks are not what was built, for example {self.lost[2]}")
        return out

    def _chests(self):
        out = []
        for y, z, x in np.argwhere(np.isin(self.m.a, [i for i, s in enumerate(self.m.palette) if s.startswith(("chest[", "trapped_chest["))]) & (self.owner >= 0)).tolist():
            X, Z = x + self.m.x0, z + self.m.z0
            data = self.m.data.get((X, y, Z), {})
            if not (data.get("@loot") or data.get("LootTable") or data.get("Items") or self.place.chests):
                out.append(f"empty: the chest at {X} {y} {Z} has no loot; set chests= for the place or use chest()")
            if mb.is_full(self.m.name(X, y + 1, Z)) and self.m.get(X, y + 1, Z) != "air":
                out.append(f"stuck: the chest at {X} {y} {Z} cannot open under {self.m.name(X, y + 1, Z)}")
        return out


def check(kit: Kit, seeds=8, only=None) -> tuple[dict, dict]:
    """Assemble every place `seeds` times on different ground. Returns {place: [problems]} and {place: counts}."""
    kit.files()                                                               # finds wrong names before the slow part
    bad, count = {}, {}
    for id, place in kit.places.items():
        if only and id != only:
            continue
        lines, used = {}, {}
        for seed in range(seeds):
            site = raise_site(place, seed, GROUNDS[seed % len(GROUNDS)])
            for line in site.report():
                kind = re.sub(r" at -?\d+ -?\d+ -?\d+|\d+", "", line)
                lines.setdefault(kind, f"{line}  (copy {seed}, {'river' if place.ground == 'water' else GROUNDS[seed % len(GROUNDS)]})")
            for p in site.puts:
                used[p.piece.name] = used.get(p.piece.name, 0) + 1
        notes = sorted({n for ps in place.pools.values() for q in ps for i in np.unique(q.m.a).tolist() if (n := q.m.palette[i]) in VEINS})
        never = [q.name for ps in place.pools.values() for q in ps if q.name not in used]
        bad[id], count[id] = list(lines.values()), {"pieces": sum(used.values()) / seeds, "used": used, "never": never, "veins": notes}
    return bad, count


# ================================================================ reading a saved world
def cut(region, x1, y1, z1, x2, y2, z2) -> Map:
    """A box out of a saved world as a Map (its centre column is 0, 0 and its lowest layer 0). region = folder with .mca files."""
    m = Map(x2 - x1 + 1, y2 - y1 + 1, z2 - z1 + 1)
    region = Path(region)
    if not list(region.glob("r.*.mca")):
        raise PlaceError(f"{region}: no region files (r.0.0.mca ...) in this folder; it is usually WORLD/region")
    for cx in range(x1 >> 4, (x2 >> 4) + 1):
        for cz in range(z1 >> 4, (z2 >> 4) + 1):
            chunk = _chunk(region, cx, cz)
            if not chunk:
                continue
            for s in chunk["sections"]:
                base = s["Y"] * 16
                states = s.get("block_states")
                if not states or base > y2 or base + 15 < y1:
                    continue
                ids = []
                for p in states["palette"]:
                    n = p["Name"].removeprefix("minecraft:")
                    if n in ("air", "cave_air", "void_air"):
                        ids.append(0)
                        continue
                    props = p.get("Properties", {})
                    try:
                        ids.append(m.id(n + (f"[{','.join(f'{k}={v}' for k, v in props.items())}]" if props else "")))
                    except ValueError:
                        ids.append(m.id("stone"))
                bits = max(4, (len(ids) - 1).bit_length())
                if "data" in states:
                    raw = np.array(states["data"], np.int64).astype(np.uint64)
                    per = 64 // bits
                    v = (raw[:, None] >> (np.arange(per, dtype=np.uint64) * np.uint64(bits)) & np.uint64((1 << bits) - 1)).ravel()[:4096].astype(int)
                else:
                    v = np.zeros(4096, int)
                block = np.array(ids, np.uint16)[v].reshape(16, 16, 16)
                ax, ay, az = max(x1, cx * 16), max(y1, base), max(z1, cz * 16)
                bx, by, bz = min(x2, cx * 16 + 15), min(y2, base + 15), min(z2, cz * 16 + 15)
                m.a[ay - y1:by - y1 + 1, az - z1:bz - z1 + 1, ax - x1:bx - x1 + 1] = block[ay - base:by - base + 1, az - cz * 16:bz - cz * 16 + 1, ax - cx * 16:bx - cx * 16 + 1]
            for e in chunk.get("block_entities", []):
                if x1 <= e["x"] <= x2 and y1 <= e["y"] <= y2 and z1 <= e["z"] <= z2:
                    m.data[(e["x"] - x1 + m.x0, e["y"] - y1, e["z"] - z1 + m.z0)] = {k: v for k, v in e.items() if k not in ("x", "y", "z", "id", "keepPacked")}
    return m


def _chunk(region: Path, cx, cz):
    file = region / f"r.{cx >> 5}.{cz >> 5}.mca"
    if not file.is_file():
        return None
    with file.open("rb") as f:
        f.seek(((cx & 31) + (cz & 31) * 32) * 4)
        where = struct.unpack(">I", f.read(4))[0]
        if not where:
            return None
        f.seek((where >> 8) * 4096)
        size, kind = struct.unpack(">IB", f.read(5))
        raw = f.read(size - 1)
    data = mb.read_nbt(zlib.decompress(raw) if kind == 2 else gzip.decompress(raw) if kind == 1 else raw)
    return data if data.get("sections") else None


_TURNS = {"NONE": 0, "CLOCKWISE_90": 1, "CLOCKWISE_180": 2, "180": 2, "COUNTERCLOCKWISE_90": 3}


def visit(kit: Kit, region, most=10) -> list[dict]:
    """Looks at the copies that the game itself has generated in a saved world: compares every block with the plan and asks the
    same questions as check(), now on real ground. Copies whose chunks are not finished yet are left out."""
    region, found = Path(region), []
    pieces = {f"{kit.ns}:{p.id}/{q.name}": (pool, q) for p in kit.places.values() for pool, ps in p.pools.items() for q in ps}
    count = {}
    for file in sorted(region.glob("r.*.mca")):
        rx, rz = (int(v) for v in file.name.split(".")[1:3])
        for i in range(1024):
            chunk = _chunk(region, rx * 32 + i % 32, rz * 32 + i // 32)
            for id, start in ((chunk or {}).get("structures", {}).get("starts") or {}).items():
                name = id.partition(":")[2]
                if not id.startswith(kit.ns + ":") or name not in kit.places or start.get("id") == "INVALID" or count.get(name, 0) >= most:
                    continue
                puts = []
                for c in start.get("Children", []):
                    part = c["pool_element"]
                    at = str(part["elements"][-1]["location"] if "elements" in part else part.get("location"))
                    if at in pieces:
                        (pool, q), turn = pieces[at], _TURNS[c["rotation"].upper()]
                        flat = _boxed(q, turn, (0, 0, 0))
                        puts.append(Put(q, turn, (c["BB"][0] - flat[0], c["BB"][1] - q.box[1], c["BB"][2] - flat[2]), pool, tuple(c["BB"])))
                site = _dug_up(kit.places[name], puts, region)
                if site:
                    count[name] = count.get(name, 0) + 1
                    found.append({"place": name, "at": [puts[0].box[0], puts[0].box[1], puts[0].box[2]], "pieces": [p.piece.name for p in puts], "problems": site.report(), "site": site})
    return found


def _dug_up(place: Place, puts: list, region) -> Site | None:
    """The finished copy out of the region files as a Site; coordinates are shifted so that the box starts at height 0."""
    x1, y1, z1 = (min(p.box[i] for p in puts) - (8, 4, 8)[i] for i in range(3))
    x2, y2, z2 = (max(p.box[i + 3] for p in puts) + (8, 6, 8)[i] for i in range(3))
    for cx in range(x1 >> 4, (x2 >> 4) + 1):
        for cz in range(z1 >> 4, (z2 >> 4) + 1):
            chunk = _chunk(region, cx, cz)
            if not chunk or chunk.get("Status") != "minecraft:full":
                return None
    m = cut(region, x1, y1, z1, x2, y2, z2)
    dx, dy, dz = m.x0 - x1, -y1, m.z0 - z1
    puts = [Put(p.piece, p.turn, (p.at[0] + dx, p.at[1] + dy, p.at[2] + dz), p.pool, tuple(v + (dx, dy, dz)[i % 3] for i, v in enumerate(p.box))) for p in puts]
    owner, dry, wrong, total, example = np.full(m.a.shape, -1, np.int16), np.zeros(m.a.shape, bool), 0, 0, ""
    soft = np.array([i == 0 or bool(mb._PLANTS.search(s.partition("[")[0])) or s.startswith(("water", "snow")) or "_leaves" in s or "_log" in s for i, s in enumerate(m.palette)])
    solid = ~soft[m.a]
    top = np.where(solid.any(0), m.h - np.argmax(solid[::-1], 0), 0)
    for number, p in enumerate(puts):
        plan = Map(m.w, m.h, m.d, module=True)
        mine = np.full(m.a.shape, -1, np.int16)
        _stamp(plan, p, top if p.piece.follow else None, mine, number, [])
        here = mine >= 0
        owner[here] = number
        dry &= ~here
        if p.piece.follow:
            continue
        dry |= here & (plan.a == 0)
        names, real = np.array([s.partition("[")[0] for s in plan.palette]), np.array([s.partition("[")[0] for s in m.palette])
        may = _may_become(place, p.piece)
        for v in np.unique(plan.a[here]).tolist():
            if not v:
                continue
            cells = here & (plan.a == v)
            ok = np.array([n in may.get(names[v], {names[v]}) for n in real])
            bad = cells & ~ok[m.a]
            total += int(cells.sum())
            if bad.any():
                y, z, x = np.argwhere(bad)[0].tolist()
                wrong += int(bad.sum())
                example = example or f"{real[m.a[y, z, x]]} instead of {names[v]} at {x - dx + m.x0} {y - dy} {z - dz + m.z0} ({p.piece.name})"
    level = SEA + dy if place.ground == "water" else None
    site = Site(place, m, puts, None, owner, [], top, level, dry, (wrong, total, example) if wrong > max(3, total * .002) else None)
    for p in puts:
        for v in getattr(p.piece.m, "locks", {}).values():
            m.box(*site.spot(p, v["box"][:3]), *site.spot(p, v["box"][3:]), "air")
    m.a[((owner < 0) | dry) & np.array(["_leaves" in t for t in m.palette])[m.a]] = 0      # nobody is stopped by a tree in front of a door
    return site


def _may_become(place, piece) -> dict:
    """Block name -> names it may have after ageing, grass growth and falling."""
    out = {}
    for real, stand in getattr(piece.m, "loose", {}).items():
        out[stand] = {real, "air"}
    age = place.age if piece.age is None else piece.age
    rows = [r for step in ([age] if isinstance(age, str) else age) for r in (AGES[step] if isinstance(step, str) else [step])]
    for _ in range(3):
        for a, _p, b in rows:
            out.setdefault(a, {a}).update(out.get(b, {b}))
            for stand in [k for k, v in out.items() if a in v]:
                out[stand] |= out[a]
    natural = {"dirt", "grass_block", "podzol", "mycelium", "moss_block", "pale_moss_block", "coarse_dirt", "rooted_dirt", "sand", "gravel", "clay", "dirt_path"}
    for a in ("grass_block", "dirt", "coarse_dirt", "rooted_dirt", "podzol"):
        out.setdefault(a, {a}).update(natural)                                # later features sow and dig in soil
    for a, b in (("grass_block", "dirt"), ("dirt", "grass_block"), ("dirt_path", "dirt"), ("gravel", "suspicious_gravel"), ("water", "bubble_column"), ("grass_block", "dirt_path"), ("coarse_dirt", "dirt")):
        out.setdefault(a, {a}).add(b)
    return out


# ================================================================ descriptions as JSON, command line
EXAMPLE = {
    "namespace": "myplaces", "title": "My Places",
    "places": {
        "lonely_farm": {
            "name": "Lonely Farm", "hint": "Somebody still sweeps the yard", "where": "plains", "every": 450, "chests": "farm", "age": "stone",
            "pieces": [{"house": {"bays_x": 3, "style": "harvest", "rooms": ["living"]}, "variants": 3}]},
        "wayside_shrine": {
            "name": "Wayside Shrine", "hint": "Leave a flower, take a rest", "where": ["forest", "birch_forest", "taiga"], "every": 350, "chests": "farm",
            "pieces": [{"ground": 1, "legs": 5, "key": {"#": "stone_bricks", "s": "stone_brick_slab", "|": "stone_brick_wall", "l": "lantern", "c": "chest[facing=south]", ".": "air"},
                        "layers": [["#####", "#####", "#####", "#####"], ["|...|", ".c.l.", ".....", "....."], ["|...|", ".....", ".....", "....."], ["sssss", ".....", ".....", "....."]]}]}},
    "loot": {"farm": {"rolls": "3-5", "items": ["bread 1-3 *5", "wheat 2-6 *4", "carrot 1-4 *3", "iron_nugget 2-5 *2", "emerald *1"]}}}


def _piece(spec: dict, name: str, folder: Path) -> list[Piece]:
    kinds = [k for k in ("file", "layers", "house", "tower") if k in spec]
    if len(kinds) != 1:
        raise PlaceError(f"piece {name}: give exactly one of file, layers, house, tower")
    known = {"file", "layers", "house", "tower", "key", "ground", "legs", "weight", "follow", "variants", "joints", "name", "age"}
    if set(spec) - known:
        raise PlaceError(f"piece {name}: unknown word {sorted(set(spec) - known)[0]!r}; known are {', '.join(sorted(known))}")
    out, count = [], int(spec.get("variants", 1))
    if count > 1 and kinds[0] in ("file", "layers"):
        raise PlaceError(f"piece {name}: variants works with house and tower; for your own builds list several pieces")
    for i in range(count):
        if kinds[0] in ("house", "tower"):
            import map_details as d
            words = {k: tuple(v) if isinstance(v, list) else v for k, v in spec[kinds[0]].items()}
            try:
                m = getattr(d, kinds[0])(**{**words, "seed": words.get("seed", 0) + i * 7 + 1})
            except (TypeError, KeyError) as error:
                raise PlaceError(f"piece {name}: {kinds[0]} does not know {error}") from None
            deep = int(spec.get("legs", 6))
            m, feet = deepen(m, deep), d.F + deep
            legs(m, deep, deep)
            x, y, z = m.marks.pop("door", (0, feet + 1, m.d // 2 - 6))
            for k in range(5):                                                # steps from the door, one block down for each block out
                for u in range(-1, 2):                                        # on flat ground only the first one shows
                    if z + k < m.z0 + m.d:
                        m.box(x + u, feet + (not k), z + k, x + u, feet + 2, z + k, "air", only={"air"})
                        m.set(x + u, feet - k, z + k, "stone_bricks" if k else "stone_brick_stairs[facing=north]", keep=not k)
        elif kinds[0] == "file":
            file = folder / spec["file"]
            if not file.is_file():
                raise PlaceError(f"piece {name}: the file {file} does not exist")
            m, feet, deep = mb.load_schem(file), int(spec.get("ground", 1)), int(spec.get("legs", 8))
            m, feet = deepen(m, deep), feet + deep
            hollow(m, feet)
            legs(m, deep, deep)
        else:
            rows, key = spec["layers"], spec.get("key", {})
            w, h = max(len(r) for layer in rows for r in layer), max(len(layer) for layer in rows)
            deep, feet = int(spec.get("legs", 0)), int(spec.get("ground", 1))
            m, feet = Map(w, len(rows) + deep, h, module=True), feet + deep
            for y, layer in enumerate(rows):
                for z, row in enumerate(layer):
                    for x, c in enumerate(row):
                        if c == " ":
                            continue
                        if c not in key:
                            raise PlaceError(f"piece {name}: layer {y + 1} uses the sign {c!r}, which is not in key (a space leaves the world as it is)")
                        try:
                            m.set(x + m.x0, y + deep, z + m.z0, key[c])
                        except ValueError as error:
                            raise PlaceError(f"piece {name}: {error}") from None
            if deep:
                legs(m, deep, deep)
        for j in spec.get("joints", ()):
            x, y, z = j["at"]
            joint(m, x + m.x0, y + deep, z + m.z0, j["look"], j.get("pool", ""), j.get("keep"), j.get("name", "way"), j.get("target"))
        out.append(Piece(name + (f"_{i + 1}" if count > 1 else ""), m, feet, int(spec.get("weight", 1)), bool(spec.get("follow")), spec.get("age")))
    return out


def _set_anchor(m: Map, feet):
    """An anchor for pieces without one: the full block of the ground layer that lies nearest to the middle."""
    layer = m.a[feet - 1] if 0 < feet <= m.h else np.zeros((1, 1))
    full = np.array([i > 0 and mb.is_full(n := p.partition("[")[0]) and n != "jigsaw" and not mb.block_entity(n) for i, p in enumerate(m.palette)])
    spots = np.argwhere(full[layer.astype(int)])
    if len(spots):
        z, x = min(spots.tolist(), key=lambda s: (s[0] - m.d // 2) ** 2 + (s[1] - m.w // 2) ** 2)
        anchor(m, x + m.x0, feet, z + m.z0)


def from_json(spec: dict, folder=Path("."), lang="en") -> Kit:
    for word in spec:
        if word not in ("namespace", "title", "icon", "discover", "background", "places", "loot", "fights"):
            raise PlaceError(f"unknown word {word!r} at the top; known are namespace, title, icon, discover, background, places, loot, fights")
    kit = Kit(spec.get("namespace", "places"), spec.get("title", "Wild Places"), spec.get("icon", "spyglass"), lang, spec.get("discover", "title"), spec.get("background", "block/moss_block"))
    for id, t in spec.get("loot", {}).items():
        kit.loot(id, **t)
    for id, f in spec.get("fights", {}).items():
        kit.fight(id, **f)
    if not spec.get("places"):
        raise PlaceError("places is missing: describe at least one, see `structure_kit.py example`")
    for id, p in spec["places"].items():
        p = dict(p)
        pools = p.pop("pools", None) or {"start": p.pop("pieces", None) or []}
        made = {}
        for pool, pieces in pools.items():
            made[pool] = [q for i, one in enumerate(pieces) for q in _piece(one, one.get("name") or f"{pool}_{i + 1}", Path(folder))]
        kit.place(id, p.pop("name", id.replace("_", " ").title()), made, **p)
    return kit


def load(path, lang="en") -> Kit:
    path = Path(path)
    if path.suffix == ".py":
        spec = importlib.util.spec_from_file_location("places_" + path.stem, path)
        module = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(path.resolve().parent))
        spec.loader.exec_module(module)
        return module.kit(lang)
    try:
        return from_json(json.loads(path.read_text(encoding="utf-8")), path.resolve().parent, lang)
    except json.JSONDecodeError as error:
        raise PlaceError(f"{path}: this is not valid JSON, line {error.lineno}: {error.msg}") from None


def picture(kit: Kit, out, seeds=1, views=("30:28", "210:24"), only=None, size=(640, 400)):
    """Contact sheet: every place on test ground, drawn without the game."""
    import io

    from PIL import Image

    import map_render
    tiles = []
    for id, place in kit.places.items():
        for seed in range(seeds if not only or id == only else 0):
            site = raise_site(place, seed, GROUNDS[seed % len(GROUNDS)], rest=True)
            low = max(0, int(site.top.min()) - 4)                             # a thin slice of ground is enough
            m = Map(site.m.w, site.m.h - low, site.m.d)
            m.palette, m._ids, m.a = site.m.palette, site.m._ids, site.m.a[low:]
            draw = map_render.Renderer(m)
            tiles += [draw.picture(v, size=size) for v in views]
    tiles = [t if isinstance(t, Image.Image) else Image.fromarray(np.asarray(t)) for t in tiles]
    wide = min(len(tiles), 2 if len(views) == 2 else 3)
    sheet = Image.new("RGB", (size[0] * wide, size[1] * -(-len(tiles) // wide)))
    for i, t in enumerate(tiles):
        sheet.paste(t.convert("RGB"), (i % wide * size[0], i // wide * size[1]))
    for quality in (88, 78, 66, 52):                                          # small enough to look at
        box = io.BytesIO()
        sheet.save(box, "JPEG", quality=quality)
        if box.tell() < 190_000:
            break
    Path(out).write_bytes(box.getvalue())


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="do", required=True)
    p = sub.add_parser("one", help="one .schem file becomes a data pack")
    p.add_argument("schem", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--name", required=True)
    p.add_argument("--hint", default="")
    p.add_argument("--where", default="plains", help=", ".join(WHERE) + ", or biomes separated by commas")
    p.add_argument("--every", type=int, default=450, help="average distance in blocks")
    p.add_argument("--ground", type=int, default=1, help="how many layers of the file belong into the ground (default 1)")
    p.add_argument("--legs", type=int, default=8, help="how far the foundation reaches down on slopes (default 8)")
    p.add_argument("--age", default="", choices=["", *AGES])
    p.add_argument("--namespace", default="myplaces")
    sub.add_parser("example", help="print a description to start from")
    for name in ("check", "make"):
        p = sub.add_parser(name)
        p.add_argument("file", type=Path)
        if name == "make":
            p.add_argument("out", type=Path)
        p.add_argument("--lang", default="en")
        p.add_argument("--seeds", type=int, default=8 if name == "check" else 4)
        p.add_argument("--only")
        p.add_argument("--picture", type=Path)
    p = sub.add_parser("visit", help="examine the copies in a saved world")
    p.add_argument("file", type=Path)
    p.add_argument("region", type=Path, help="folder with the .mca files, usually WORLD/region")
    p.add_argument("--most", type=int, default=10, help="copies of each place")
    p.add_argument("--lang", default="en")
    p = sub.add_parser("cut", help="copy a box out of a saved world")
    p.add_argument("region", type=Path)
    p.add_argument("corners", type=int, nargs=6)
    p.add_argument("out", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.do == "example":
            print(json.dumps(EXAMPLE, indent=1))
            return 0
        if args.do == "cut":
            x1, y1, z1, x2, y2, z2 = args.corners
            m = cut(args.region, min(x1, x2), min(y1, y2), min(z1, z2), max(x1, x2), max(y1, y2), max(z1, z2))
            m.save_schem(args.out)
            print(f"{args.out}: {m.w} x {m.h} x {m.d}, {int((m.a > 0).sum())} blocks")
            return 0
        if args.do == "visit":
            seen = visit(load(args.file, args.lang), args.region, args.most)
            for v in seen:
                print(f"{v['place']} at {' '.join(str(c) for c in v['at'])}, {len(v['pieces'])} pieces: {'fine' if not v['problems'] else ''}")
                for line in v["problems"]:
                    print("  -", line)
            print(f"{len(seen)} copies examined, {sum(not v['problems'] for v in seen)} without a problem")
            return 0
        if args.do == "one":
            id = re.sub(r"[^a-z0-9]+", "_", args.name.lower()).strip("_") or "place"
            spec = {"namespace": args.namespace, "title": args.name, "places": {id: {"name": args.name, "hint": args.hint, "where": args.where if args.where in WHERE else args.where.split(","), "every": args.every, "age": [args.age] if args.age else [],
                    "chests": "chest", "pieces": [{"file": str(args.schem.resolve()), "ground": args.ground, "legs": args.legs}]}},
                    "loot": {"chest": {"rolls": "3-6", "items": ["bread 1-4 *5", "coal 2-6 *4", "iron_ingot 1-3 *3", "emerald 1-2 *2", "golden_apple *1"]}}}
            kit, seeds, only, shot = from_json(spec), 4, None, None
        else:
            kit, seeds, only, shot = load(args.file, args.lang), args.seeds, args.only, args.picture
        bad, count = check(kit, seeds, only)
        for id, lines in bad.items():
            print(f"{id}: {'fine' if not lines else str(len(lines)) + ' to look at'}; {count[id]['pieces']:.1f} pieces per copy, {seeds} copies tried" + (f"; never used: {', '.join(count[id]['never'])}" if count[id]["never"] else ""))
            for line in lines:
                print("  -", line)
            if count[id]["veins"]:
                print(f"  note: {', '.join(count[id]['veins'])} can turn into gravel, dirt or ore while the chunk is made; polished or cobbled stone stays")
        if shot:
            picture(kit, shot, only=only)
            print(shot)
        if args.do == "check":
            return 1 if any(bad.values()) else 0
        files = kit.write(args.out)
        print(f"{args.out / kit.ns}.zip: {len(files)} files, {sum(files.values()) // 1024} KB before packing. Put it into WORLD/datapacks and restart the server; new chunks then hold the places.")
        for id in kit.places:
            print(f"  /locate structure {kit.ns}:{id}      /function {kit.ns}:place/{id}")
        return 0
    except PlaceError as error:
        print(f"structure_kit: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
