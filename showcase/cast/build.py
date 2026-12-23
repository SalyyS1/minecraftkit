"""Turn the Christmas furniture of site/src/xmas_set.py into a vanilla resource pack and data pack for 1.21.11.

    python3 -B build.py [--vanilla client.jar] [--keep folder]

Every piece becomes: item displays (one per moving or switching part), interaction entities that catch clicks,
barrier blocks where a player should bump into it, and a light block if it shines. Moving parts replay the
animation clips of the web models: the clip is sampled every few ticks and the client interpolates between.
"""
import argparse
import io
import json
import math
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "site" / "src"), str(ROOT / "scripts")]
import numpy as np  # noqa: E402
from model_kit import RATE, flipbook, item_model, matrix, sheet_png  # noqa: E402
from xmas_set import FILMS, PIECES  # noqa: E402

NS = "xmas"
DATE = (2025, 12, 1, 0, 0, 0)

# parts: name -> bones that move or switch; everything else is the part "base".
# skip: bones that exist only for the web model. films: flipbook parts from xmas_set.FILMS.
# off: which parts change when the light goes out (None = shows nothing). play: clip slice that a right click runs.
# every: ticks between two sampled keys.
GAME = {
    "tree": dict(parts={}, skip=["lights_1", "lights_2", "lights_3"], films=["lights"], off={"lights": "dark"}),
    "fireplace": dict(parts={"embers": ["embers"]}, skip=["fire_1", "fire_2", "fire_3", "candles", "spark_1", "spark_2", "spark_3", "spark_4"],
                      films=["fire"], off={"fire": None, "embers": None}),
    "sleigh": dict(parts={}),
    "presents": dict(parts={"lid": ["lid"], "toy": ["toy"]}, play=(1.0, 3.6), every=3),
    "chair": dict(parts={"rock": ["rock"]}, loop=True, every=6),
    "lamp": dict(parts={"glow": ["glow"]}, off={"glow": None}),
    "globe": dict(parts={}, skip=["snowfall"], films=["snow"]),
    "train": dict(parts={"train": ["train"]}, skip=["smoke_1", "smoke_2", "smoke_3"], loop=True, every=15, start=True),
    "wreath": dict(parts={"bell_r": ["bell_r"], "bell_l": ["bell_l"]}, play=(0, 3.0), every=5),
    "table": dict(parts={}, skip=["flames", "steam_1", "steam_2", "steam_3"], films=["flames"], off={"flames": None}),
    "nutcracker": dict(parts={"jaw": ["jaw"], "arm": ["arm"]}, play=(1.0, 3.5), every=2),
    "advent": dict(parts={"door": ["door"], "treat": ["treat"]}, play=(.7, 3.6), every=3),
}
LORE = {
    "tree": ("Right-click: lights on or off", "Chuột phải: bật hoặc tắt đèn"),
    "fireplace": ("Right-click: light or put out the fire", "Chuột phải: nhóm hoặc tắt lửa"),
    "sleigh": ("Right-click: take a seat", "Chuột phải: lên xe ngồi"),
    "presents": ("Right-click: who is in there?", "Chuột phải: ai trốn trong hộp?"),
    "chair": ("Right-click: sit and rock", "Chuột phải: ngồi đung đưa"),
    "lamp": ("Right-click: light on or off", "Chuột phải: bật hoặc tắt đèn"),
    "globe": ("Right-click: shake up a snowstorm", "Chuột phải: lắc cho tuyết rơi"),
    "train": ("Right-click: start or stop. A tree fits in the middle", "Chuột phải: chạy hoặc dừng. Giữa vòng ray đặt vừa cây thông"),
    "wreath": ("Hang it on a wall. Right-click: ring the bells", "Treo lên tường. Chuột phải: rung chuông"),
    "table": ("Right-click: candles on or off", "Chuột phải: thắp hoặc tắt nến"),
    "nutcracker": ("Right-click: crack a nut", "Chuột phải: kẹp hạt dẻ"),
    "advent": ("Right-click: open door 24", "Chuột phải: mở ô cửa số 24"),
}
TEXT = {
    "pickup": ("Hit twice to pick it up", "Đánh hai lần để nhặt lại"),
    "again": ("Hit once more to pick it up", "Đánh thêm một lần nữa để nhặt lại"),
    "blocked": ("Not enough room here", "Chỗ này không đủ chỗ đặt"),
    "wall": ("The wreath hangs on a wall", "Vòng nguyệt quế phải treo lên tường"),
}
SOUND = {"tree": "block.azalea_leaves.place", "fireplace": "block.stone.place", "globe": "block.glass.place", "lamp": "block.lantern.place",
         "train": "block.chain.place", "wreath": "block.azalea_leaves.place", "presents": "block.wool.place"}
RECIPES = {  # three rows, then what the letters mean
    "tree": (" g ", "sls", " p ", dict(g="gold_ingot", s="spruce_sapling", l="glowstone_dust", p="flower_pot")),
    "fireplace": ("bpb", "bcb", "bbb", dict(b="bricks", p="spruce_planks", c="campfire")),
    "sleigh": ("  l", "rwr", "ggg", dict(l="lantern", r="red_wool", w="spruce_planks", g="gold_ingot")),
    "presents": (" s ", "pcp", "ppp", dict(s="string", p="paper", c="chest")),
    "chair": ("p  ", "pwp", "s s", dict(p="spruce_planks", w="red_wool", s="stick")),
    "lamp": ("ss ", " sl", " i ", dict(s="sugar", l="lantern", i="iron_ingot")),
    "globe": (" g ", "gsg", " p ", dict(g="glass", s="snowball", p="spruce_planks")),
    "train": ("rmr", "r r", "rrr", dict(r="rail", m="minecart")),
    "wreath": ("lbl", "l l", "lrl", dict(l="spruce_leaves", b="sweet_berries", r="red_dye")),
    "table": ("fcf", "ppp", "s s", dict(f="bread", c="candle", p="spruce_planks", s="stick")),
    "nutcracker": (" b ", "rwr", " w ", dict(b="blue_wool", r="red_wool", w="spruce_planks")),
    "advent": ("sss", "pcp", "ppp", dict(s="snowball", p="spruce_planks", c="chest")),
}


# ================================================================ resource pack
def centre_of(m):
    """Middle of the whole piece in height. All parts share it, so one inventory icon can stack them."""
    model, _ = item_model(m, scale=1.0)
    low = min(min(e["from"][1], e["to"][1]) for e in model["elements"])
    high = max(max(e["from"][1], e["to"][1]) for e in model["elements"])
    return (0.0, round((low + high) - 16) / 2, 0.0)


def display_of(factor, key):
    """How the piece sits in a slot, in the hand and on the ground."""
    big = {"lamp": 1.1, "nutcracker": 1.12, "chair": 1.5, "globe": 2.4, "presents": 1.9, "wreath": 2.1, "advent": 1.02, "tree": .95,
           "table": .86, "fireplace": .86, "sleigh": .86, "train": .92}[key] * .36 * min(1.0, factor)
    turn = {"wreath": [0, 180, 0], "train": [38, 205, 0], "advent": [14, 205, 0]}.get(key, [22, 208, 0])

    def shape(k, r, t=(0, 0, 0)):
        return {"rotation": r, "translation": list(t), "scale": [round(big * k, 3)] * 3}
    return {"gui": shape(1, turn), "ground": shape(.7, [0, 0, 0], (0, 3, 0)), "fixed": shape(1.1, [0, 0, 0]),
            "thirdperson_righthand": shape(.6, [60, 200, 0], (0, 3, 1)), "thirdperson_lefthand": shape(.6, [60, 200, 0], (0, 3, 1)),
            "firstperson_righthand": shape(.5, [0, 215, 0], (0, 3, 0)), "firstperson_lefthand": shape(.5, [0, 215, 0], (0, 3, 0))}


def resources():
    """All files of the resource pack, what the data pack must know about each piece, and the English texts."""
    files, facts, en, vi = {}, {}, {}, {}
    for key, info in PIECES.items():
        g, m = GAME[key], info["build"]()
        centre = centre_of(m)
        moving = [b for bones in g["parts"].values() for b in bones]
        _, factor = item_model(m, center=centre, texture=f"{NS}:item/{key}")
        shown, names = display_of(factor, key), []
        for part, bones in {"base": None, **g["parts"]}.items():
            skip = g.get("skip", []) + (moving if bones is None else [])
            try:
                model, _ = item_model(m, bones=bones, texture=f"{NS}:item/{key}", center=centre, scale=factor, display=shown, skip=skip)
            except ValueError:
                continue                                  # the chair has no part that stands still
            files[f"assets/{NS}/models/item/{key}_{part}.json"] = model
            names.append(part)
        used = {t for n in names for t in files[f"assets/{NS}/models/item/{key}_{n}.json"]["textures"].values()}
        for layer, name in enumerate((key, f"{key}_e")):
            if f"{NS}:item/{name}" in used:
                files[f"assets/{NS}/textures/item/{name}.png"] = sheet_png(m, layer)
        for film, (build, frames, ticks) in FILMS.get(key, {}).items():
            n = f"{key}_{film}"
            model, _, png, meta = flipbook(build, frames, f"{NS}:item/{n}", ticks, center=centre, scale=factor, display=shown)
            files[f"assets/{NS}/models/item/{n}.json"] = model
            files[f"assets/{NS}/textures/item/{n}.png"] = png
            if frames > 1:
                files[f"assets/{NS}/textures/item/{n}.png.mcmeta"] = meta
        names += g.get("films", [])
        plain = lambda n: {"type": "minecraft:model", "model": f"{NS}:item/{key}_{n}"}
        for part in names + [f for f in FILMS.get(key, {}) if f not in names]:
            files[f"assets/{NS}/items/{key}_{part}.json"] = {"model": plain(part)}
        files[f"assets/{NS}/items/{key}.json"] = {"model": {"type": "minecraft:composite", "models": [plain(n) for n in names if n != "toy"]}}
        en[f"item.{NS}.{key}"], vi[f"item.{NS}.{key}"] = info["en"], info["vi"]
        en[f"item.{NS}.{key}.use"], vi[f"item.{NS}.{key}.use"] = LORE[key]
        facts[key] = dict(m=m, centre=centre, factor=factor, parts=names)
    files[f"assets/{NS}/items/empty.json"] = {"model": {"type": "minecraft:empty"}}
    for k, (a, b) in TEXT.items():
        en[f"text.{NS}.{k}"], vi[f"text.{NS}.{k}"] = a, b
    files[f"assets/{NS}/lang/en_us.json"], files[f"assets/{NS}/lang/vi_vn.json"] = en, vi
    files["pack.mcmeta"] = {"pack": {"description": "Christmas furniture", "min_format": [75, 0], "max_format": 75}}
    return files, facts, en


# ================================================================ transforms
FLIP = np.diag([-1.0, 1.0, -1.0])          # an item display draws its model turned by half a circle


def quat(r):
    """Rotation matrix to (x, y, z, w)."""
    w = math.sqrt(max(0, 1 + r[0, 0] + r[1, 1] + r[2, 2])) / 2
    x = math.copysign(math.sqrt(max(0, 1 + r[0, 0] - r[1, 1] - r[2, 2])) / 2, r[2, 1] - r[1, 2])
    y = math.copysign(math.sqrt(max(0, 1 - r[0, 0] + r[1, 1] - r[2, 2])) / 2, r[0, 2] - r[2, 0])
    z = math.copysign(math.sqrt(max(0, 1 - r[0, 0] - r[1, 1] + r[2, 2])) / 2, r[1, 0] - r[0, 1])
    return x, y, z, w


def pose(fact, bone=None, t=0.0):
    """Transformation of the item display that shows `bone` (or the still base) as the clip has it at time t."""
    c, m = np.array(fact["centre"]), fact["m"]
    if bone is None:
        move, r, size = c, np.eye(3), np.ones(3)
    else:
        clip = next(iter(m.clips.values()))                # every piece has one clip
        M, r, p = clip.world(bone, min(clip.n, round(t * RATE)))
        size = np.linalg.norm(M, axis=0)
        chain, q = [], bone                                # rest place of the pivot: the part was exported in that pose
        while q:
            chain.append(q)
            q = clip.up[q]
        P0, R0, last = np.zeros(3), np.eye(3), np.zeros(3)
        for b in reversed(chain):
            o = np.array(m.bones[b]["origin"], float)
            P0 = P0 + R0 @ (o - last)
            R0, last = R0 @ matrix(m.bones[b]["rotation"]), o
        r = r @ R0.T
        move = p + r @ (size * (c - P0))
    n = lambda v: ",".join((f"{x + 0:.4f}".rstrip("0").rstrip(".") or "0").replace("-0f", "0f") + "f" for x in v)
    return (f"transformation:{{translation:[{n(FLIP @ move / 16)}],left_rotation:[{n(quat(FLIP @ r @ FLIP))}],"
            f"scale:[{n(size * fact['factor'])}],right_rotation:[0f,0f,0f,1f]}}")


# ================================================================ data pack
def local(x, y, z):
    """Model axes to ^left ^up ^forward of a piece that looks along the current rotation."""
    n = lambda v: "" if abs(v) < 1e-4 else f"{v:.4g}"
    return f"^{n(-x)} ^{n(y)} ^{n(-z)}"


def say(en, key, **more):
    return {"translate": key, "fallback": en[key], **more}


def stack(key, en):
    """Components of the item in the inventory. The invisible item frame it places only marks the spot."""
    return {"minecraft:item_model": f"{NS}:{key}", "minecraft:item_name": say(en, f"item.{NS}.{key}"), "minecraft:rarity": "uncommon", "minecraft:max_stack_size": 16,
            "minecraft:lore": [say(en, f"item.{NS}.{key}.use", color="gray", italic=False), say(en, f"text.{NS}.pickup", color="dark_gray", italic=False)],
            "minecraft:custom_data": {f"{NS}_piece": True, NS: key},
            "minecraft:entity_data": {"id": "minecraft:item_frame", "Tags": [f"{NS}.new", f"{NS}.new.{key}"], "Invisible": True, "Invulnerable": True, "Silent": True}}


ME = "score @s xmas.id = #id xmas.id"


def part(key, name):
    return f"@e[type=minecraft:item_display,tag={NS}.{key}.{name},distance=..3]"


def show(key, name, model):
    return f'execute as {part(key, name)} if {ME} run data modify entity @s item.components."minecraft:item_model" set value "{NS}:{model}"'


def tags(*names):
    return "Tags:" + json.dumps([NS, f"{NS}.fresh", *(f"{NS}.{n}" for n in names)])


def set_down(key, info, fact, g):
    """The function that puts a piece into the world."""
    b = [f"# {info['en']}. Runs at the middle of the block, rotated to where the piece looks. Also callable by hand:",
         f"# execute positioned 0.5 64 0.5 rotated 180 0 run function {NS}:set/{key}"]
    b += [f"execute unless block {local(*s)} #minecraft:replaceable run return run function {NS}:refuse/{key}" for s in info["solids"]]
    b.append("scoreboard players add #next xmas.id 1")
    for i, name in enumerate(fact["parts"]):
        bones = g["parts"].get(name)
        main = ["main", f"{key}.main", *(["busy"] if g.get("start") else [])] if i == 0 else []
        b.append(f'summon minecraft:item_display ~ ~ ~ {{{tags(f"{key}.{name}", *main)},item:{{id:"minecraft:item_frame",count:1,components:{{"minecraft:item_model":"{NS}:{key}_{name}"}}}},'
                 f'{pose(fact, bones[0] if bones else None)},view_range:1.5f,width:4f,height:4f}}')
    b += [f"summon minecraft:interaction {local(x, y, z)} {{{tags('touch')},width:{w}f,height:{hh}f,response:1b}}" for x, y, z, w, hh in info["hit"]]
    for s in info["solids"]:
        b += [f"setblock {local(*s)} minecraft:barrier", f"summon minecraft:marker {local(*s)} {{{tags('solid')}}}"]
    if info.get("light"):
        x, y, z, level = info["light"]
        b += [f"summon minecraft:marker {local(x, y, z)} {{{tags('light', f'{key}.light')}}}",
              f"execute if block {local(x, y, z)} minecraft:air run setblock {local(x, y, z)} minecraft:light[level={level}]"]
    if info.get("seat"):
        b.append(f"summon minecraft:item_display {local(*info['seat'])} {{{tags('seat')}}}")
    b += [f"execute as @e[tag={NS}.fresh,distance=..6] run function {NS}:place/adopt", f"playsound minecraft:{SOUND.get(key, 'block.wood.place')} block @a ~ ~ ~ 1 0.9"]
    return b


def right_click(key, info, g, fn):
    """What a click does. Runs as and at the main display; the player carries the tag xmas.user."""
    busy = f"execute if entity @s[tag={NS}.busy] run return "
    kind = info["action"]
    if kind == "light":
        level = info["light"][3]
        lamp = f"execute as @e[type=minecraft:marker,tag={NS}.{key}.light,distance=..4] if {ME} at @s "
        chime = "playsound minecraft:block.amethyst_block.chime block @a ~ ~ ~ 1 1.4" if key == "tree" else "playsound minecraft:item.flintandsteel.use block @a ~ ~ ~ 0.7 1.2"
        fn[f"use/{key}_on"] = ["scoreboard players set @s xmas.on 1", *(show(key, n, f"{key}_{n}") for n in g["off"]),
                               lamp + f"if block ~ ~ ~ minecraft:air run setblock ~ ~ ~ minecraft:light[level={level}]", chime]
        fn[f"use/{key}_off"] = ["scoreboard players set @s xmas.on 0", *(show(key, n, f"{key}_{dark}" if dark else "empty") for n, dark in g["off"].items()),
                                lamp + "if block ~ ~ ~ minecraft:light run setblock ~ ~ ~ minecraft:air", "playsound minecraft:block.candle.extinguish block @a ~ ~ ~ 1 0.8"]
        return [f"execute if score @s xmas.on matches 1 run return run function {NS}:use/{key}_off", f"function {NS}:use/{key}_on"]
    if kind == "sit":
        mount = f"execute as @e[type=minecraft:item_display,tag={NS}.seat,distance=..3] if {ME} unless function {NS}:taken run ride @p[tag={NS}.user] mount @s"
        if key == "chair":
            return [mount, f"tag @s add {NS}.busy", "playsound minecraft:block.wood.hit block @a ~ ~ ~ 0.5 0.7"]
        return [mount, "playsound minecraft:block.bell.use block @a ~ ~ ~ 0.5 1.8"]
    if kind == "train":
        fn["use/train_stop"] = [f"tag @s remove {NS}.busy", "playsound minecraft:block.fire.extinguish block @a ~ ~ ~ 0.4 1.6"]
        return [busy + f"run function {NS}:use/train_stop", f"tag @s add {NS}.busy", "playsound minecraft:block.note_block.flute block @a ~ ~ ~ 1 1.6"]
    glass = ["playsound minecraft:block.glass.hit block @a ~ ~ ~ 1 1.4"] if kind == "shake" else []
    return [busy + "0", f"tag @s add {NS}.busy", "scoreboard players set @s xmas.c 0", *glass]


def play(key, fact, g):
    """The web clip as display keyframes: every `every` ticks the next pose, the client fills the gap."""
    clip, step = next(iter(fact["m"].clips.values())), g["every"]
    start, end = g.get("play", (0, clip.length))
    n, p, before = round((end - start) * RATE), [], {}
    for i in range(0, n, step):
        for name, bones in g["parts"].items():
            shape = pose(fact, bones[0], start + (i + step) / RATE)
            if before.get(name, pose(fact, bones[0], start)) == shape:
                continue
            before[name] = shape
            p.append(f"execute if score @s xmas.c matches {i + 1} as {part(key, name)} if {ME} run data merge entity @s {{start_interpolation:0,interpolation_duration:{step},{shape}}}")
    p += EXTRA.get(key, [])
    last = f"execute if score @s xmas.c matches {n}.. "
    if key == "chair":
        p.append(last + f"unless function {NS}:occupied run return run function {NS}:use/chair_rest")
    if g.get("loop"):
        p.append(last + "run scoreboard players set @s xmas.c 0")
    else:
        p.append(f"execute if score @s xmas.c matches {n + step}.. run tag @s remove {NS}.busy")
    return p


def data(facts, en):
    files, fn = {}, {}
    actionbar = lambda k, colour: f"title @a[tag={NS}.user] actionbar " + json.dumps(say(en, f"text.{NS}.{k}", color=colour))
    fn["load"] = [f"scoreboard objectives add xmas.{n} dummy" for n in ("id", "t", "c", "on", "hit")]
    fn["tick"] = [f"execute as @e[type=minecraft:item_display,tag={NS}.busy] at @s run function {NS}:busy"]
    fn["busy"] = ["# Runs as and at the main display of a piece that is moving.", "scoreboard players add @s xmas.c 1", "scoreboard players operation #id xmas.id = @s xmas.id"]
    fn["busy"] += [f"execute if entity @s[tag={NS}.{k}.main] run return run function {NS}:play/{k}" for k, g in GAME.items() if "every" in g or k == "globe"]

    # hidden advancements turn a player's action into a function call, so nothing has to scan the players
    def hook(name, trigger, conditions):
        files[f"data/{NS}/advancement/hook/{name}.json"] = {"criteria": {"hook": {"trigger": trigger, "conditions": conditions}}, "rewards": {"function": f"{NS}:hook/{name}"}}
    hook("place", "minecraft:item_used_on_block", {"location": [{"condition": "minecraft:match_tool", "predicate": {"items": "minecraft:item_frame", "predicates": {"minecraft:custom_data": f"{{{NS}_piece:1b}}"}}}]})
    touch = {"entity": {"type": "minecraft:interaction", "nbt": f'{{Tags:["{NS}.touch"]}}'}}
    hook("click", "minecraft:player_interacted_with_entity", touch)
    hook("strike", "minecraft:player_hurt_entity", touch)

    # ------------------------------------------------ placing: an invisible item frame marks the spot and is replaced
    fn["hook/place"] = [f"advancement revoke @s only {NS}:hook/place", f"tag @s add {NS}.user", "execute store result score #yaw xmas.t run data get entity @s Rotation[0]",
                        f"execute as @e[type=minecraft:item_frame,tag={NS}.new,distance=..10] at @s run function {NS}:place/start", f"tag @s remove {NS}.user"]
    fn["place/start"] = ["# Runs as and at the item frame. #dir: 0 south, 1 west, 2 north, 3 east; the piece looks at the player.",
                         "scoreboard players set #90 xmas.t 90", "scoreboard players set #4 xmas.t 4", "scoreboard players operation #dir xmas.t = #yaw xmas.t",
                         "scoreboard players add #dir xmas.t 585", "scoreboard players operation #dir xmas.t /= #90 xmas.t", "scoreboard players operation #dir xmas.t %= #4 xmas.t",
                         "scoreboard players set #wall xmas.t 0",
                         *(f"execute if entity @s[nbt={{Facing:{f}b}}] run scoreboard players set #wall xmas.t {i}" for i, f in enumerate((3, 4, 2, 5), 1)),
                         f"tag @s remove {NS}.new",
                         *(f"execute if entity @s[tag={NS}.new.{k}] align xyz positioned ~.5 ~ ~.5 run function {NS}:place/{k}" for k in PIECES), "kill @s"]
    fn["place/adopt"] = ["scoreboard players operation @s xmas.id = #next xmas.id", "scoreboard players set @s xmas.c 0", "scoreboard players set @s xmas.on 1",
                         "scoreboard players set @s xmas.hit -100", "rotate @s ~ ~", f"tag @s remove {NS}.fresh"]
    for key, info in PIECES.items():
        fact, g = facts[key], GAME[key]
        back = f"execute as @a[tag={NS}.user,gamemode=!creative,limit=1] run loot give @s loot {NS}:{key}"
        turned = lambda score, d, add: f"execute if score {score} xmas.t matches {d + add} rotated {90 * d} 0 run return run function {NS}:set/{key}"
        if info.get("wall"):
            fn[f"place/{key}"] = [f"execute if score #wall xmas.t matches 0 run return run function {NS}:refuse/{key}", *(turned("#wall", d, 1) for d in range(4))]
        else:
            fn[f"place/{key}"] = [turned("#dir", d, 0) for d in range(4)]
        fn[f"refuse/{key}"] = [back, actionbar("wall" if info.get("wall") else "blocked", "red"), f"playsound minecraft:block.note_block.bass block @a[tag={NS}.user] ~ ~ ~ 0.6 0.6"]
        fn[f"set/{key}"] = set_down(key, info, fact, g)
        fn[f"use/{key}"] = right_click(key, info, g, fn)
        if "every" in g:
            fn[f"play/{key}"] = play(key, fact, g)
    fn["use/chair_rest"] = [f"tag @s remove {NS}.busy", "scoreboard players set @s xmas.c 0"]
    fn["taken"] = ["# As a seat: succeeds when somebody sits on it.", "execute on passengers run return 1", "return fail"]
    fn["occupied"] = ["# As a piece: succeeds while its seat is taken.", f"execute as @e[type=minecraft:item_display,tag={NS}.seat,distance=..3] if {ME} on passengers run return 1", "return fail"]
    when = lambda t: f"execute if score @s xmas.c matches {t} "
    fn["play/globe"] = [when("1") + "run " + show("globe", "snow", "globe_storm"), when("1..60") + "run particle minecraft:snowflake ~ ~1.1 ~ 0.35 0.2 0.35 0.02 1",
                        when("100..") + "run " + show("globe", "snow", "globe_snow"), when("100..") + f"run tag @s remove {NS}.busy"]

    # ------------------------------------------------ click and strike
    for name, field, then in (("click", "interaction", "touched"), ("strike", "attack", "struck")):
        fn[f"hook/{name}"] = [f"advancement revoke @s only {NS}:hook/{name}", f"tag @s add {NS}.user",
                              f"execute as @e[type=minecraft:interaction,tag={NS}.touch,distance=..12] if data entity @s {field} at @s run function {NS}:{then}", f"tag @s remove {NS}.user"]
    main = f"@e[type=minecraft:item_display,tag={NS}.main,distance=..4]"
    fn["touched"] = ["data remove entity @s interaction", "scoreboard players operation #id xmas.id = @s xmas.id", f"execute as {main} if {ME} at @s run function {NS}:use"]
    fn["use"] = [f"execute if entity @s[tag={NS}.{k}.main] run return run function {NS}:use/{k}" for k in PIECES]
    fn["struck"] = [f"# The first blow only knocks, a second one within a second and a half takes it down. Pieces with the tag {NS}.locked stay.",
                    "data remove entity @s attack", f"execute if entity @s[tag={NS}.locked] run return 0", "scoreboard players operation #id xmas.id = @s xmas.id",
                    "execute store result score #now xmas.t run time query gametime", "scoreboard players operation #gap xmas.t = #now xmas.t", "scoreboard players operation #gap xmas.t -= @s xmas.hit",
                    f"execute if score #gap xmas.t matches 0..30 run return run function {NS}:take", "scoreboard players operation @s xmas.hit = #now xmas.t",
                    "playsound minecraft:block.wood.hit block @a ~ ~ ~ 1 0.8", actionbar("again", "gold")]
    fn["take"] = [f"execute unless entity @a[tag={NS}.user,gamemode=creative] as {main} if {ME} at @s run function {NS}:drop",
                  "particle minecraft:poof ~ ~0.5 ~ 0.4 0.4 0.4 0.02 12", "playsound minecraft:block.wood.break block @a ~ ~ ~ 1 0.9", f"execute as @e[tag={NS},distance=..7] if {ME} at @s run function {NS}:clear"]
    fn["drop"] = [f"execute if entity @s[tag={NS}.{k}.main] run return run loot spawn ~ ~0.5 ~ loot {NS}:{k}" for k in PIECES]
    fn["clear"] = [f"execute if entity @s[tag={NS}.solid] if block ~ ~ ~ minecraft:barrier run setblock ~ ~ ~ minecraft:air",
                   f"execute if entity @s[tag={NS}.light] if block ~ ~ ~ minecraft:light run setblock ~ ~ ~ minecraft:air", "kill @s"]
    nearest = f"scoreboard players operation #id xmas.id = @e[type=minecraft:interaction,tag={NS}.touch,distance=..8,sort=nearest,limit=1] xmas.id"
    for word, verb in (("lock", "add"), ("unlock", "remove")):
        fn[f"admin/{word}"] = ["# For the nearest piece.", nearest, f"execute as @e[type=minecraft:interaction,tag={NS}.touch,distance=..12] if {ME} run tag @s {verb} {NS}.locked"]
    fn["admin/remove_nearest"] = [nearest, f"execute as @e[tag={NS},distance=..16] if {ME} at @s run function {NS}:clear"]
    fn["give/all"] = [f"loot give @s loot {NS}:{k}" for k in PIECES]
    for key in PIECES:
        item = stack(key, en)
        fn[f"give/{key}"] = [f"loot give @s loot {NS}:{key}"]
        files[f"data/{NS}/loot_table/{key}.json"] = {"type": "minecraft:generic", "pools": [{"rolls": 1, "entries": [{"type": "minecraft:item", "name": "minecraft:item_frame", "functions": [{"function": "minecraft:set_components", "components": item}]}]}]}
        *rows, letters = RECIPES[key]
        files[f"data/{NS}/recipe/{key}.json"] = {"type": "minecraft:crafting_shaped", "category": "building", "group": NS, "pattern": rows, "key": {k: f"minecraft:{i}" for k, i in letters.items()},
                                                 "result": {"id": "minecraft:item_frame", "count": 1, "components": item}}
        has = {i: {"trigger": "minecraft:inventory_changed", "conditions": {"items": [{"items": f"minecraft:{i}"}]}} for i in letters.values()}
        files[f"data/{NS}/advancement/recipes/{key}.json"] = {"parent": "minecraft:recipes/root", "criteria": {"known": {"trigger": "minecraft:recipe_unlocked", "conditions": {"recipe": f"{NS}:{key}"}}, **has},
                                                             "requirements": [["known", *has]], "rewards": {"recipes": [f"{NS}:{key}"]}}
    for name, lines in fn.items():
        files[f"data/{NS}/function/{name}.mcfunction"] = "\n".join(lines) + "\n"
    files["data/minecraft/tags/function/load.json"] = {"values": [f"{NS}:load"]}
    files["data/minecraft/tags/function/tick.json"] = {"values": [f"{NS}:tick"]}
    files["pack.mcmeta"] = {"pack": {"description": "Christmas furniture", "min_format": [94, 1], "max_format": 94}}
    return files


# sounds and particles on top of the sampled movement: tick -> what happens at the piece
def at(ticks, command):
    return [f"execute if score @s xmas.c matches {t} run {command}" for t in ticks]


def noise(name, volume=1.0, pitch=1.0):
    return f"playsound minecraft:{name} block @a ~ ~ ~ {volume} {pitch}"


def puff(k):
    """Smoke above the chimney of the engine, k eighths of the circle after the start."""
    a = math.radians(k * 45 + 11)
    return f"particle minecraft:white_smoke {local(-18.5 / 16 * math.sin(a), .8, -18.5 / 16 * math.cos(a))} 0.03 0.05 0.03 0.01 3"


EXTRA = {
    "presents": at((1, 8), noise("block.wool.hit", 1, 1.3)) + at((14,), noise("entity.fox.sniff", 1, 1.5)) + at((18,), "particle minecraft:end_rod ~ ~1.2 ~ 0.35 0.15 0.35 0.02 4") + at((42,), noise("block.barrel.close", .8, 1.5)),
    "chair": at((12, 36), noise("block.wood.step", .25, .6)),
    "train": [line for k in range(8) for line in at((k * 15 + 1,), puff(k))] + at(range(1, 120, 15), noise("block.sand.step", .25, 1.9)),
    "wreath": at((1, 11, 21, 31), noise("block.note_block.bell", .8, 1.6)) + at((6, 16, 26), noise("block.note_block.bell", .6, 1.9)),
    "nutcracker": at((5, 11, 17), noise("block.nether_wood.hit", 1, 1.7)) + at((17,), noise("entity.turtle.egg_crack", 1, 1.2))
    + at((17,), 'particle minecraft:item{item:"minecraft:cocoa_beans"} ^ ^1.9 ^0.4 0.05 0.05 0.05 0.08 14') + at((37, 45), noise("block.wood.place", .8, .7)),
    "advent": at((2,), noise("block.wooden_trapdoor.open", .8, 1.4)) + at((14,), noise("block.amethyst_block.chime", 1, 1.3))
    + at((14,), "particle minecraft:end_rod ^ ^1.2 ^0.6 0.3 0.3 0.2 0.01 4") + at((50,), noise("block.wooden_trapdoor.close", .8, 1.4)),
}


# ================================================================ zips
def pack(files):
    """Fixed dates and order: the same input gives the same hash."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(files):
            body = files[name]
            raw = body if isinstance(body, bytes) else body.encode() if isinstance(body, str) else json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
            z.writestr(zipfile.ZipInfo(name, DATE), raw, zipfile.ZIP_DEFLATED)
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vanilla", help="client.jar for pack_check.py")
    ap.add_argument("--keep", help="also leave the two packs in this folder")
    a = ap.parse_args()
    res, facts, en = resources()
    dat = data(facts, en)
    out = Path(a.keep or HERE / "out")
    out.mkdir(parents=True, exist_ok=True)
    r, d = out / "christmas-furniture-resources.zip", out / "christmas-furniture-data.zip"
    r.write_bytes(pack(res))
    d.write_bytes(pack(dat))
    for x, y in ((r, d), (d, r)):
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "pack_check.py"), str(x), "--with", str(y), *(["--vanilla", a.vanilla] if a.vanilla else [])], check=True)
    models, src, tools = ROOT / "site" / "models", ROOT / "site" / "src", [ROOT / "scripts" / n for n in ("model_kit.py", "bbmodel_writer.py", "names_kit.py")]
    bundles = {
        "christmas-furniture": {"README.md": HERE / "FURNITURE-README.md", r.name: r, d.name: d, **{f"models/{f.name}": f for f in sorted(models.glob("xmas_*.bbmodel"))},
                                **{f"source/{f.name}": f for f in (src / "xmas_set.py", HERE / "build.py", *tools)}},
        "five-npcs": {"README.md": HERE / "NPC-README.md", **{f"models/{f.name}": f for f in sorted(models.glob("npc_*.bbmodel"))}, **{f"source/{f.name}": f for f in (*sorted(src.glob("npc_*.py")), src / "rig.py", *tools)}},
    }
    for name, content in bundles.items():
        target = ROOT / "site" / "downloads" / f"{name}.zip"
        target.write_bytes(pack({f"{name}/{k}": f.read_bytes() for k, f in content.items()}))
        print(target.name, target.stat().st_size)
    if not a.keep:
        shutil.rmtree(out)


if __name__ == "__main__":
    main()
