#!/usr/bin/env python3
"""Crate opening as a 3D scene for vanilla Minecraft 1.21.11: writes a resource pack and a data pack, no mod, no plugin.

    crate_kit.py new crates.json                 a working example to change
    crate_kit.py check crates.json               prizes with their chances, and what a player pays on average
    crate_kit.py pack crates.json OUT            OUT/crate-resourcepack.zip and OUT/crate-datapack.zip

In the game: /function crate:key/ID gives a key, /function crate:place/ID puts up a station where you stand.
Right click with the key opens, left click on the station (or a sneaking right click with the key in the air) shows all chances.
Sneaking during the show skips to the prize.

Fair by construction: the prize is drawn and written down in the same moment the key is taken. It is paid 2 seconds after it has
landed, or, if the player left, died or the server stopped, as soon as he is back. The note is removed before the prize is given.

Model contract (default: hands_crate.bbmodel): clips `open` and `short`, or your own words with "clips": {"open": "unlock"} in the crate; bones `prize`, `other_1` .. `other_4` are replaced by the
real items, bones named tint_* take the colour of the rarity, everything else keeps its own.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clip_pack  # noqa: E402
import mc_versions  # noqa: E402
import names_kit  # noqa: E402
from clip_pack import Film, Rig, ticks_of, zipped  # noqa: E402
from hands_kit import boxed, fitted, frame, matrix, reach, snbt  # noqa: E402

KIT = Path(__file__).resolve().parents[1]
RARITIES = {"common": {"name": {"en": "Common", "vi": "Thường"}, "color": "#C9D3D6"}, "rare": {"name": {"en": "Rare", "vi": "Hiếm"}, "color": "#4FA3E0"},
            "epic": {"name": {"en": "Epic", "vi": "Sử thi"}, "color": "#B06BE0"}, "legendary": {"name": {"en": "Legendary", "vi": "Huyền thoại"}, "color": "#F2B134", "announce": True}}
WORDS = {"use": ("Right click: open. Sneak + right click: chances.", "Chuột phải: mở. Ngồi + chuột phải: xem tỉ lệ."), "nokey": ("You need the key: %s", "Bạn cần chìa khóa: %s"), "busy": ("Somebody is opening here", "Đang có người mở ở đây"),
         "one": ("Your last crate is still open", "Rương trước của bạn vẫn đang mở"), "won": ("You got: %s", "Bạn nhận được: %s"), "all": ("%1$s got %2$s from %3$s", "%1$s nhận được %2$s từ %3$s"), "late": ("Your prize from last time: %s", "Phần thưởng lần trước của bạn: %s"),
         "chances": ("Every key opens one crate. These are the real chances.", "Mỗi chìa mở được một rương. Đây là tỉ lệ thật."), "close": ("Close", "Đóng"), "skip": ("Sneak to skip", "Ngồi xuống để bỏ qua"), "station": ("Right click with the key, left click for the chances", "Cầm chìa bấm chuột phải, chuột trái xem tỉ lệ")}
HOLD = 40                          # ticks the landed prize floats before it jumps into the hand: long enough to see it and to read its name
FULL = 100_000                     # draws are whole numbers from 1 to this: a step is a thousandth of a percent


class Bad(ValueError):
    """A mistake in the settings, told in plain words."""


def gap(width):
    """Empty space of exactly this many pixels: a space of the game's font is 4 wide, a bold one 5. Works for every width from 12 on."""
    bold = next(b for b in range(4) if (width - 5 * b) % 4 == 0)
    return [{"text": " " * ((width - 5 * bold) // 4)}, {"text": " " * bold, "bold": True}]


def both(v, what):
    if isinstance(v, str): return {"en": v, "vi": v}
    if isinstance(v, dict) and "en" in v: return {"en": v["en"], "vi": v.get("vi", v["en"])}
    raise Bad(f"{what}: write a name as text or as {{\"en\": ..., \"vi\": ...}}")


def block_names():
    """Blocks of the newest version, which has all the older ones too: the name of a block is translated under another key than that of an item."""
    return set(mc_versions.blocks(mc_versions.releases()[-1]))


def shares(crate, prizes):
    """Upper bounds of the draw. Either every prize has a chance in percent and they add up to 100, or every prize has a weight."""
    name = crate["id"]
    by = {k for p in prizes for k in ("chance", "weight") if k in p}
    if len(by) != 1 or any(not (by & set(p)) for p in prizes): raise Bad(f"crate {name}: give every prize a chance in percent, or every prize a weight, not a mix")
    key = by.pop()
    values = []
    for k, p in enumerate(prizes, 1):
        v = p[key]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0: raise Bad(f"crate {name}, prize {k}: {key} must be a number above 0")
        values.append(Fraction(str(v)))
    total = sum(values)
    if key == "chance":
        if total != 100: raise Bad(f"crate {name}: the chances add up to {float(total):g} %, {'missing' if total < 100 else 'too much'}: {abs(float(100 - total)):g} %")
        steps = [v * FULL / 100 for v in values]
        for k, s in enumerate(steps, 1):
            if s.denominator != 1: raise Bad(f"crate {name}, prize {k}: at most three digits after the point")
        parts = [int(s) for s in steps]
    else:                                                          # weights: largest remainders, so the parts fill the range exactly
        exact = [v / total * FULL for v in values]
        parts = [int(x) for x in exact]
        for k in sorted(range(len(exact)), key=lambda k: parts[k] - exact[k])[:FULL - sum(parts)]: parts[k] += 1
        if min(parts) < 1: raise Bad(f"crate {name}: one weight is so small that it could never be drawn")
    return parts


def settle(settings, folder):
    """Checks the whole file. Returns (namespace, rarities, crates); prizes are numbered through all crates."""
    ns = settings.get("namespace", "crate")
    if not re.fullmatch(r"[a-z0-9_]+", ns): raise Bad("the namespace may hold a-z, 0-9 and _")
    for k in settings:
        if k not in ("namespace", "rarities", "crates"): raise Bad(f"unknown setting {k!r} at the top; allowed are namespace, rarities, crates")
    rar = {k: {**v, "name": both(v.get("name", k), f"rarity {k}")} for k, v in {**RARITIES, **settings.get("rarities", {})}.items()}
    for k, v in rar.items():
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", v.get("color", "")): raise Bad(f"rarity {k}: color must look like #F2B134")
    blocks, crates, number = block_names(), [], 0
    if not settings.get("crates"): raise Bad("the settings need a list called crates")
    for raw in settings["crates"]:
        c = {"open": "here", **raw}
        if not re.fullmatch(r"[a-z0-9_]+", str(c.get("id", ""))): raise Bad(f"crate id {c.get('id')!r}: use a-z, 0-9 and _")
        for k in c:
            if k not in ("id", "name", "key", "open", "prizes", "model", "clips"): raise Bad(f"crate {c['id']}: unknown setting {k!r}")
        c["name"], c["key"] = both(c.get("name", c["id"]), f"crate {c['id']}"), both(c.get("key", {"en": f"Key: {both(c.get('name', c['id']), '')['en']}", "vi": f"Chìa khóa: {both(c.get('name', c['id']), '')['vi']}"}), "key")
        if c["open"] not in ("here", "station"): raise Bad(f"crate {c['id']}: open is \"here\" (the key works everywhere) or \"station\" (only at a placed station)")
        if not 2 <= len(c.get("prizes", [])) <= 100: raise Bad(f"crate {c['id']}: 2 to 100 prizes, please")
        parts, low, prizes = shares(c, c["prizes"]), 1, []
        for k, (p, n) in enumerate(zip(c["prizes"], parts), 1):
            where = f"crate {c['id']}, prize {k}"
            for x in p:
                if x not in ("item", "count", "components", "command", "show", "name", "rarity", "chance", "weight"): raise Bad(f"{where}: unknown setting {x!r}")
            if p.get("rarity", "common") not in rar: raise Bad(f"{where}: rarity {p['rarity']!r} is not one of {', '.join(rar)}")
            if "item" not in p and "command" not in p: raise Bad(f"{where}: needs an item or a command")
            if "command" in p and "item" not in p and not ("show" in p and "name" in p): raise Bad(f"{where}: a prize that is only a command needs \"show\" (an item to look at) and a name")
            for x in ("item", "show"):
                if x in p and not re.fullmatch(r"([a-z0-9_.-]+:)?[a-z0-9_/.-]+", p[x]): raise Bad(f"{where}: {x} {p[x]!r} is not an item id")
            count = p.get("count", 1)
            if not isinstance(count, int) or not 1 <= count <= 640: raise Bad(f"{where}: count must be 1 to 640")
            number += 1
            item = p.get("item", p.get("show")).removeprefix("minecraft:")
            names = both(p["name"], where) if "name" in p else None
            title = {"translate": f"{ns}.prize.{number}", "fallback": names["en"]} if names else {"translate": f"{'block' if item in blocks else 'item'}.minecraft.{item}"}
            look = {} if "item" in p and "show" in p else p.get("components", {})      # with both, the components belong to the real item
            stack = lambda v, comps: f"{v}[{','.join(f'{a}={snbt(b)}' for a, b in comps.items())}]" if comps else v
            prizes.append({"number": number, "low": low, "high": low + n - 1, "percent": n * 100 / FULL, "rarity": p.get("rarity", "common"), "count": count, "names": names, "title": title,
                           "show": stack(p.get("show", p.get("item")), look), "give": stack(p["item"], p.get("components", {})) if "item" in p else None,
                           "raw": (p.get("show", p.get("item")), look), "command": p.get("command")})
            low += n
        c["prizes"] = prizes
        name = c.get("model", "hands_crate.bbmodel")
        c["path"] = next((f for f in (Path(folder) / name, KIT / "site/models" / name) if f.is_file()), None)
        if c["path"] is None: raise Bad(f"crate {c['id']}: model {name} not found next to the settings or in site/models")
        crates.append(c)
    if len({c["id"] for c in crates}) < len(crates): raise Bad("two crates have the same id")
    return ns, rar, crates


# ================================================================ the scene
OPEN_SOUNDS = [(0.05, "entity.breeze.slide", .5, .7), (.4, "block.anvil.land", .35, .6), (.4, "block.barrel.close", 1.2, .6), (.6, "block.barrel.close", .6, .8), (1.15, "block.chest.locked", .7, .9), (1.65, "block.chest.locked", .9, 1.0), (2.15, "block.chest.locked", 1.1, 1.15),
               (2.6, "entity.firework_rocket.large_blast", .8, .9), (2.6, "block.barrel.open", 1.2, .7), (2.65, "entity.zombie.break_wooden_door", .25, 1.4), (2.75, "block.amethyst_block.resonate", .8, 1.2),
               *((t, "block.note_block.hat", .5, 1.2 + k * .05) for k, t in enumerate((2.95, 3.05, 3.15, 3.27, 3.42, 3.6, 3.82, 4.1))), (5.0, "block.anvil.land", .18, 1.5), (7.25, "block.barrel.close", .7, 1.0)]
SHORT_SOUNDS = [(.05, "block.barrel.close", .8, .9), (.3, "entity.firework_rocket.large_blast", .7, 1.0), (.3, "block.barrel.open", 1.0, .8), (.9, "block.anvil.land", .18, 1.5), (3.15, "block.barrel.close", .6, 1.0)]
# small slow sparks out of the open chest when the prize lands; firework sparks are large white crosses and lay over the name
GLITTER = ("end_rod", 1.0, [.35, .05, .2], .02, 7)
OPEN_PARTICLES = [(.4, "dust_plume", .1, [.7, .05, .7], .08, 22), (2.6, "crit", 1.0, [.4, .1, .4], .5, 16), (5.0, *GLITTER)]
SHORT_PARTICLES = [(.3, "crit", 1.0, [.4, .1, .4], .5, 14), (.9, *GLITTER)]


def landing(rig, clip):
    """Tick at which the prize has landed: the ring bursts open, else the last third of the clip."""
    u, n, poses = rig.find("tint_ring"), ticks_of(rig.clips[clip]), rig.poses(rig.clips[clip])
    if u:
        for t in range(n):
            if np.linalg.norm(poses[u][t][0], axis=0).mean() > .1: return t
    return n * 2 // 3


def films(crates):
    out, land, used = [], {}, {}
    for c in crates:
        key = str(c["path"]) + json.dumps(c.get("clips", {}), sort_keys=True)
        if key not in used:
            rig = Rig(c["path"])
            try: clip_pack.called(rig, c.get("clips", {}), f"crate {c['id']}")
            except ValueError as e: raise Bad(str(e)) from None
            for clip in ("open", "short"):
                if clip not in rig.clips: raise Bad(f"{c['path'].name}: the model needs a clip named {clip}, or say which one it is: \"clips\": {{\"{clip}\": \"its name\"}}")
            if rig.find("prize") is None: raise Bad(f"{c['path'].name}: the model needs a bone named prize")
            base = f"show{len(used) + 1}"
            used[key] = base
            for clip, sounds, parts in (("open", OPEN_SOUNDS, OPEN_PARTICLES), ("short", SHORT_SOUNDS, SHORT_PARTICLES)):
                f = Film(rig, clip, f"{base}/{clip}", skip=("web_*",), light=9, sounds=[dict(at=a, sound=f"minecraft:{s}", volume=v, pitch=p) for a, s, v, p in sounds], particles=[dict(at=a, particle=f"minecraft:{p}", y=y, spread=sp, speed=v, count=n) for a, p, y, sp, v, n in parts])
                out.append(f); land[f.id] = landing(rig, clip)
        c["film"] = used[key]
    return out, land


def tinted(files, ns):
    """Bones named tint_*: every face takes the first colour stored on the item."""
    for path, body in files.items():
        m = re.fullmatch(rf"assets/{ns}/(models/item|items)/(.+/tint_[a-z0-9_]+)\.json", path)
        if not m: continue
        if m[1] == "items": body["model"]["tints"] = [{"type": "minecraft:custom_model_data", "index": 0, "default": 0xFFFFFF}]
        else:
            for e in body["elements"]:
                for f in e["faces"].values(): f["tintindex"] = 0


def key_model(ns, files):
    rig = Rig(KIT / "site/models/hands_key.bbmodel")
    els = frame(rig, rig.poses(rig.clips["idle"]), 0)
    k = max(1, reach(els) / 23)
    slot = matrix((0, 0, 45)) @ matrix((-62, 0, 0)) @ matrix((0, -90, 0))
    files[f"assets/{ns}/textures/item/key.png"] = rig.textures[0]["png"]
    files[f"assets/{ns}/models/item/key.json"] = {"textures": {"0": f"{ns}:item/key", "particle": f"{ns}:item/key"}, "elements": boxed(els, k), "gui_light": "front", "display": {
        "gui": fitted(els, slot, k), "fixed": fitted(els, matrix((0, 180, 0)) @ slot, k), "ground": {"rotation": [0, 0, 90], "translation": [0, 3, 0], "scale": [.4] * 3}, "thirdperson_righthand": {"rotation": [75, 0, 0], "translation": [0, 2, 0], "scale": [.5] * 3},
        "firstperson_righthand": {"rotation": [48, 24, 0], "translation": [-3, 6, -2], "scale": [.6] * 3}}}
    files[f"assets/{ns}/items/key.json"] = {"model": {"type": "minecraft:model", "model": f"{ns}:item/key"}}


# ================================================================ putting it together
def build(settings, folder=Path(".")):
    ns, rar, crates = settle(settings, folder)
    shots, land = films(crates)
    packs = clip_pack.build(shots, ns, shader=False)
    res, dat = packs.resources, packs.data
    tinted(res, ns); key_model(ns, res)
    S = lambda x: f"@s {ns}.{x}"
    say = lambda key, *more, **style: {"translate": f"{ns}.{key}", "fallback": WORDS[key][0], **({"with": list(more)} if more else {}), **style}
    cname = lambda c: {"translate": f"{ns}.crate.{c['id']}", "fallback": c["name"]["en"]}
    kname = lambda c: {"translate": f"{ns}.key.{c['id']}", "fallback": c["key"]["en"]}
    prize_text = lambda p: {"text": f"{p['count']} x " if p["count"] > 1 else "", "color": rar[p["rarity"]]["color"], "extra": [p["title"]]}
    colour = lambda p: int(rar[p["rarity"]]["color"][1:], 16)
    J = lambda v: json.dumps(v, ensure_ascii=False)
    root = f"@e[type=minecraft:item_display,tag={ns}.root]"
    # how clip_pack names the tag of a part is its own business: read it from the start function it wrote
    start = dat[f"data/{ns}/function/film/{shots[0].id}/start.mcfunction"]
    part = re.search(rf'"({ns}\.[a-z.]*)prize"', start)[1]
    everything = [p for c in crates for p in c["prizes"]]
    fn = {}
    en, vi = ({f"{ns}.{k}": w[i] for k, w in WORDS.items()} for i in (0, 1))
    for d, l in ((en, "en"), (vi, "vi")):
        for c in crates: d[f"{ns}.crate.{c['id']}"], d[f"{ns}.key.{c['id']}"] = c["name"][l], c["key"][l]
        for k, r in rar.items(): d[f"{ns}.rarity.{k}"] = r["name"][l]
        for p in everything:
            if p["names"]: d[f"{ns}.prize.{p['number']}"] = p["names"][l]
    res[f"assets/{ns}/lang/en_us.json"], res[f"assets/{ns}/lang/vi_vn.json"] = en, vi

    for k, c in enumerate(crates, 1):
        cid, here = c["id"], f"custom_data~{{{ns}:{{key:\"{c['id']}\"}}}}"
        comps = {"item_model": f"{ns}:key", "item_name": {**kname(c), "italic": False}, "lore": [say("use" if c["open"] == "here" else "station", color="gray", italic=False)], "custom_data": {ns: {"key": cid}}, "max_stack_size": 64,
                 "consumable": {"consume_seconds": 100000, "animation": "none", "has_consume_particles": False, "sound": "minecraft:intentionally_empty"}, "use_effects": {"can_sprint": True, "speed_multiplier": 1.0, "interact_vibrations": False}}
        fn[f"key/{cid}"] = [f"give @s minecraft:stick[{','.join(f'{a}={snbt(b)}' for a, b in comps.items())}]"]
        # ---- opening. The caller is the player; the place and turn of the command are the place of the chest
        fn[f"open/{cid}"] = [f"# As the player, at the place of the chest, turned the way its front shall look.", f"execute if score {S('owed')} matches 1.. run return run title @s actionbar {J(say('one', color='gray'))}",
                             f"execute if entity @e[type=minecraft:item_display,tag={ns}.root,distance=..1.6] run return run title @s actionbar {J(say('busy', color='gray'))}", f"execute if score #live {ns}.t matches 16.. run return run title @s actionbar {J(say('busy', color='gray'))}",
                             f"execute store result score #paid {ns}.t run clear @s minecraft:stick[{here}] 1", f"execute if score #paid {ns}.t matches 0 run return run title @s actionbar {J(say('nokey', kname(c), color='gray'))}",
                             "# From here on the prize is his, whatever happens.", f"execute store result score #roll {ns}.t run random value 1..{FULL}", *(f"execute if score #roll {ns}.t matches {p['low']}..{p['high']} run scoreboard players set {S('owed')} {p['number']}" for p in c["prizes"]),
                             f"scoreboard players add #next {ns}.id 1", f"scoreboard players operation {S('id')} = #next {ns}.id", f"scoreboard players operation #win {ns}.t = {S('owed')}", f"title @s actionbar {J(say('skip', color='gray'))}",
                             f"function {ns}:film/{c['film']}/open/start", f"execute as @e[type=minecraft:item_display,tag={ns}.root,distance=..1] unless score @s {ns}.id matches 1.. run function {ns}:claim"]
        body = [{"type": "minecraft:plain_message", "contents": say("chances", color="gray"), "width": 260}]
        number = lambda p: f"{p['percent']:.3f}".rstrip("0").rstrip(".")
        before = lambda p: 6 * len(number(p).split(".")[0])                        # pixels in front of the point
        after = lambda p: sum(2 if ch == "." else 6 for ch in number(p)) - before(p)
        wide, deep = max(map(before, c["prizes"])), max(map(after, c["prizes"]))
        for p in sorted(c["prizes"], key=lambda p: -p["percent"]):
            # A dialog centres every line and knows no columns. The run of spaces at the end is longer than the line: the game cuts it
            # exactly at the border, so all lines have the same width and the numbers stand under each other, whatever the names are.
            line = {"text": "", "extra": [*gap(12 + wide - before(p)), {"text": number(p) + " %", "color": "white"}, *gap(12 + deep - after(p)), prize_text(p),
                                          {"text": "  "}, {"translate": f"{ns}.rarity.{p['rarity']}", "fallback": rar[p["rarity"]]["name"]["en"], "color": "gray"}, {"text": " " * 52}]}
            item, extra = p["raw"]
            body.append({"type": "minecraft:item", "item": {"id": item if ":" in item else f"minecraft:{item}", "count": min(p["count"], 64), **({"components": {a if ":" in a else f"minecraft:{a}": b for a, b in extra.items()}} if extra else {})}, "description": {"contents": line, "width": 230}, "show_tooltip": True})
        fn[f"preview/{cid}"] = [f"dialog show @s {snbt({'type': 'minecraft:notice', 'title': cname(c), 'body': body, 'can_close_with_escape': True, 'pause': False, 'action': {'label': say('close'), 'width': 120}})}"]
        # ---- station: a stand to click on, with the chest name above it
        fn[f"place/{cid}"] = ["# Where the caller stands, front towards the way he looks from.", f"execute align xyz positioned ~0.5 ~ ~0.5 rotated ~180 0 run summon minecraft:interaction ~ ~ ~ {{Tags:[\"{ns}.station\",\"{ns}.is_{cid}\"],width:1.9f,height:1.8f,response:1b}}",
                              f"execute align xyz positioned ~0.5 ~ ~0.5 rotated ~180 0 as @e[type=minecraft:interaction,tag={ns}.station,distance=..0.5,sort=nearest,limit=1] run function {ns}:station/{cid}"]
        fn[f"station/{cid}"] = ["rotate @s ~ 0", f'summon minecraft:item_display ~ ~ ~ {{Tags:["{ns}.stand","{ns}.stand_chest"],item:{{id:"minecraft:stick",count:1,components:{{"minecraft:item_model":"{ns}:stand_{c["film"]}"}}}},brightness:{{sky:15,block:9}}}}',
                                f"execute as @e[type=minecraft:item_display,tag={ns}.stand_chest,distance=..0.5] run rotate @s ~ 0", f'summon minecraft:text_display ~ ~1.75 ~ {{Tags:["{ns}.stand"],billboard:"center",background:0,shadow:1b,text:{snbt({**cname(c), "color": "#F2D9A0"})}}}']
        fn[f"use/{cid}"] = [f"execute if predicate {ns}:sneaking run return run function {ns}:preview/{cid}",
                            *([f"execute rotated ~ 0 positioned ^ ^ ^3.5 if block ~ ~ ~ #{ns}:open if block ~ ~1 ~ #{ns}:open rotated ~180 0 run return run function {ns}:ground/{cid}", f"execute rotated ~ 0 positioned ^ ^ ^2.2 rotated ~180 0 run function {ns}:ground/{cid}"] if c["open"] == "here" else [f"title @s actionbar {J(say('station', color='gray'))}"])]
        fn[f"ground/{cid}"] = ["# Down to the floor, three blocks at most, so the chest never hangs in the air on a slope.", *(f"execute if block ~ ~-{d} ~ #{ns}:open unless block ~ ~-{d + 1} ~ #{ns}:open align y positioned ~ ~-{d} ~ run return run function {ns}:open/{cid}" for d in (1, 2, 3)), f"function {ns}:open/{cid}"]
    # ---- the still chest of a station
    done = set()
    for c in crates:
        if c["film"] in done: continue
        done.add(c["film"])
        film = next(f for f in shots if f.id == f"{c['film']}/open")
        rig = film.rig
        calm = rig.poses({"length": .05, "tracks": {}})
        els = frame(rig, calm, 0, skip=("prize", "other_*", "tint_*", "shine", "chip*", "fp_*"))
        q = max(1, reach(els) / 23.5)
        res[f"assets/{ns}/models/item/stand_{c['film']}.json"] = {"textures": {**{str(i): f"{ns}:item/{film.id}_{i}" for i in sorted({int(f['texture'][1:]) for e in els for f in e['faces'].values()})}, "particle": f"{ns}:item/{film.id}_0"}, "elements": boxed(els, q), "display": {"fixed": {"scale": [round(q, 4)] * 3}}}
        res[f"assets/{ns}/items/stand_{c['film']}.json"] = {"model": {"type": "minecraft:model", "model": f"{ns}:item/stand_{c['film']}"}}
        for f in ("open", "short"): res.setdefault(f"assets/{ns}/textures/item/{c['film']}/{f}_0.png", rig.textures[0]["png"])
        for name in [n for n in fn if n.startswith("station/") and f"stand_{c['film']}" in "\n".join(fn[n])]: fn[name][1] = fn[name][1].replace('brightness:', f'item_display:"fixed",brightness:')

    # ---- the root of a running show
    fn["claim"] = ["# As the root of a new show: whose it is and what is in it.", f"scoreboard players operation {S('id')} = #next {ns}.id", f"scoreboard players operation {S('win')} = #win {ns}.t", f"function {ns}:dress"]
    fn["dress"] = [f"scoreboard players operation #show {ns}.t = {S('win')}", f"execute on passengers if entity @s[tag={part}prize] run function {ns}:show", f"execute on passengers run function {ns}:tint"]
    for c in crates:
        nums = [p["number"] for p in c["prizes"]]
        a, n = nums[0], len(nums)
        fn["dress"] += [f"execute if score {S('win')} matches {a}..{nums[-1]} run function {ns}:others/{c['id']}"]
        o = [f"execute store result score #step {ns}.t run random value 0..{n - 2}"]
        for k in range(1, 5):
            who = f"execute on passengers if entity @s[tag={part}other_{k}] run"
            if k > n - 1: o.append(f"{who} item replace entity @s contents with minecraft:air"); continue
            # counting on from the winner over all the rest: never the winner, never one twice
            o += [f"scoreboard players operation #show {ns}.t = {S('win')}", f"scoreboard players remove #show {ns}.t {a}", f"scoreboard players set #far {ns}.t {k - 1}", f"scoreboard players operation #far {ns}.t += #step {ns}.t", f"scoreboard players set #n {ns}.t {n - 1}", f"scoreboard players operation #far {ns}.t %= #n {ns}.t",
                  f"scoreboard players add #far {ns}.t 1", f"scoreboard players operation #show {ns}.t += #far {ns}.t", f"scoreboard players set #n {ns}.t {n}", f"scoreboard players operation #show {ns}.t %= #n {ns}.t", f"scoreboard players add #show {ns}.t {a}", f"{who} function {ns}:show"]
        fn[f"others/{c['id']}"] = o
    fn["show"] = ["# As one display: puts on the prize with the number #show."] + [f"execute if score #show {ns}.t matches {p['number']} run item replace entity @s contents with {p['show']}" for p in everything] + ['data merge entity @s {item_display:"gui"}']
    tints = sorted({n for f in shots for part in f.parts if (n := part.name).startswith("tint_")})
    fn["tint"] = [f"execute if entity @s[tag={part}{t}] run function {ns}:paint" for t in tints]
    by_colour = {}
    for p in everything: by_colour.setdefault(colour(p), []).append(p["number"])
    fn["paint"] = [f"execute if score #paint {ns}.t matches {n} run data modify entity @s item.components.\"minecraft:custom_model_data\" set value {{colors:[{col}]}}" for col, ns_ in by_colour.items() for n in ns_]
    fn["dress"].insert(1, f"scoreboard players operation #paint {ns}.t = {S('win')}")
    fn["land"] = ["# As the root, in the moment the prize lands.", *(f"execute if score {S('win')} matches {p['number']} run function {ns}:name/{p['number']}" for p in everything),
                  f"execute as @e[type=minecraft:text_display,tag={ns}.fresh,distance=..4] run ride @s mount @e[type=minecraft:item_display,tag={ns}.here,limit=1]", f"tag @s remove {ns}.here", f"tag @e[type=minecraft:text_display,tag={ns}.fresh] remove {ns}.fresh"]
    fn["reward"] = [f"# As the root, {HOLD} ticks after the landing. Paid at once, a weapon would jump into the hand and cover its own prize scene.",
                    "# Picture and name go in the same tick: the prize is in the hand now, and the hotbar says its name.",
                    f"execute on passengers if entity @s[tag={ns}.name] run kill @s", f"execute on passengers if entity @s[tag={part}prize] run item replace entity @s contents with minecraft:air",
                    f"scoreboard players operation #id {ns}.id = {S('id')}", f"execute as @a[scores={{{ns}.owed=1..}}] if score {S('id')} = #id {ns}.id at @s run function {ns}:pay"]
    fn["land"].insert(1, f"tag @s add {ns}.here")
    for c in crates:
        for p in c["prizes"]:
            r = rar[p["rarity"]]
            text = {"text": "", "extra": [prize_text(p), {"text": "\n"}, {"translate": f"{ns}.rarity.{p['rarity']}", "fallback": r["name"]["en"], "color": r["color"]}]}
            fn[f"name/{p['number']}"] = [f'summon minecraft:text_display ~ ~ ~ {{Tags:["{ns}","{ns}.part","{ns}.fresh","{ns}.name"],billboard:"center",background:0,shadow:1b,brightness:{{sky:15,block:15}},transformation:{{translation:[0f,3.15f,0f],left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],scale:[1.1f,1.1f,1.1f]}},text:{snbt(text)}}}',
                                         f"playsound minecraft:{r.get('sound', 'ui.toast.challenge_complete' if r.get('announce') else 'entity.player.levelup')} player @a ~ ~1 ~ {.7 if r.get('announce') else .5} {1 if r.get('announce') else 1.3}"]
            # near the crate the name already floats above the prize: no second line that says the same
            pay = [f"execute unless score #late {ns}.t matches 1 unless entity @e[type=minecraft:item_display,tag={ns}.root,distance=..16] run title @s actionbar {J(say('won', prize_text(p)))}"]
            pay.append(f"execute if score #late {ns}.t matches 1 run tellraw @s {J(say('late', prize_text(p), color='gray'))}")
            if p["give"]: pay.append(f"give @s {p['give']} {p['count']}")
            if p["command"]: pay.append(p["command"].lstrip("/"))
            if r.get("announce"): pay += [f"tag @s add {ns}.me", f"tellraw @a[tag=!{ns}.me] {J(say('all', {'selector': '@s'}, prize_text(p), cname(c), color='gray'))}", f"tag @s remove {ns}.me"]
            fn[f"pay/{p['number']}"] = pay
    # ---- paying: the note goes away first, then the prize is given. There is no way to come here twice.
    fn["pay"] = ["# As a player who has a prize to come. The dead wait: what a dead player gets is lost.", "execute if entity @s[nbt={Health:0.0f}] run return 0", f"scoreboard players operation #pay {ns}.t = {S('owed')}", f"scoreboard players set {S('owed')} 0"] + \
                [f"execute if score #pay {ns}.t matches {p['number']} run return run function {ns}:pay/{p['number']}" for p in everything]
    fn["late"] = [f"scoreboard players set #late {ns}.t 1", f"function {ns}:pay", f"scoreboard players set #late {ns}.t 0"]
    fn["owner"] = ["# As a player who still waits for a prize.", f"scoreboard players operation #id {ns}.id = {S('id')}", f"scoreboard players set #age {ns}.t -99", f"execute as {root} if score {S('id')} = #id {ns}.id run function {ns}:seen",
                   "# No show any more (he left, the server stopped, a reload): pay now.", f"execute if score #age {ns}.t matches -99 run return run function {ns}:late",
                   *(f"execute if predicate {ns}:sneaking if score #film {ns}.film matches {f.number} if score #age {ns}.t matches 10..{land[f.id] - 12} run return run function {ns}:skip/{f.number}" for f in shots if f.clip == "open")]
    fn["seen"] = [f"scoreboard players operation #age {ns}.t = {S('t')}", f"execute if score #age {ns}.t matches -99 run scoreboard players set #age {ns}.t 0", f"scoreboard players operation #film {ns}.film = {S('film')}"]
    for f in shots:
        if f.clip != "open": continue
        fn[f"skip/{f.number}"] = [f"scoreboard players operation #win {ns}.t = {S('owed')}", f"execute as {root} if score {S('id')} = #id {ns}.id at @s run function {ns}:swap/{f.number}"]
        fn[f"swap/{f.number}"] = ["# As the long show: the short one takes its place.", f"function {ns}:clear", f"function {ns}:film/{f.id.replace('/open', '/short')}/start", f"execute as @e[type=minecraft:item_display,tag={ns}.root,distance=..1] unless score {S('id')} matches 1.. run function {ns}:heir"]
        fn["heir"] = [f"scoreboard players operation {S('id')} = #id {ns}.id", f"scoreboard players operation {S('win')} = #win {ns}.t", f"function {ns}:dress"]
    # ---- buttons
    fn["using"] = ["# Every tick while the right button is held with a key: only the first one counts.", f"advancement revoke @s only {ns}:using", f"scoreboard players operation #gap {ns}.t = {S('last')}", f"execute store result score {S('last')} run time query gametime", f"scoreboard players operation #gap {ns}.t -= {S('last')}",
                   f"execute if score #gap {ns}.t matches -4..0 run return 0", *(f"execute if items entity @s weapon.* *[custom_data~{{{ns}:{{key:\"{c['id']}\"}}}}] run return run function {ns}:use/{c['id']}" for c in crates)]
    fn["touch"] = ["# Right click on a station.", f"advancement revoke @s only {ns}:touch", f"tag @s add {ns}.me", f"execute as @e[type=minecraft:interaction,tag={ns}.station,distance=..8] at @s if data entity @s interaction run function {ns}:touched", f"tag @s remove {ns}.me"]
    fn["touched"] = ["data remove entity @s interaction", *(f"execute if entity @s[tag={ns}.is_{c['id']}] rotated as @s as @a[tag={ns}.me,limit=1] run function {ns}:open/{c['id']}" for c in crates)]
    fn["poke"] = ["# Left click on a station.", f"advancement revoke @s only {ns}:poke", f"tag @s add {ns}.me", f"execute as @e[type=minecraft:interaction,tag={ns}.station,distance=..8] at @s if data entity @s attack run function {ns}:poked", f"tag @s remove {ns}.me"]
    fn["poked"] = ["data remove entity @s attack", *(f"execute if entity @s[tag={ns}.is_{c['id']}] as @a[tag={ns}.me,limit=1] run function {ns}:preview/{c['id']}" for c in crates)]
    fn["remove"] = ["# Takes the nearest station away.", f"execute as @e[type=minecraft:interaction,tag={ns}.station,distance=..6,sort=nearest,limit=1] at @s run function {ns}:unplace"]
    fn["unplace"] = [f"kill @e[tag={ns}.stand,distance=..2.2]", "kill @s"]
    # while a show runs on a station its still chest is out of sight
    fn["stands"] = [f"execute as @e[type=minecraft:item_display,tag={ns}.stand_chest] at @s run function {ns}:stand"]
    fn["stand"] = [f"execute if entity @e[type=minecraft:item_display,tag={ns}.root,distance=..0.6] run return run data merge entity @s {{view_range:0f}}", "data merge entity @s {view_range:1f}"]
    who = [{"condition": "minecraft:entity_properties", "entity": "this", "predicate": {"type": "minecraft:interaction", "nbt": f'{{Tags:["{ns}.station"]}}'}}]
    dat[f"data/{ns}/advancement/using.json"] = {"criteria": {"use": {"trigger": "minecraft:using_item", "conditions": {"item": {"predicates": {"minecraft:custom_data": f"{{{ns}:{{}}}}"}}}}}, "rewards": {"function": f"{ns}:using"}}
    dat[f"data/{ns}/advancement/touch.json"] = {"criteria": {"touch": {"trigger": "minecraft:player_interacted_with_entity", "conditions": {"entity": who}}}, "rewards": {"function": f"{ns}:touch"}}
    dat[f"data/{ns}/advancement/poke.json"] = {"criteria": {"poke": {"trigger": "minecraft:player_hurt_entity", "conditions": {"entity": who}}}, "rewards": {"function": f"{ns}:poke"}}
    dat[f"data/{ns}/predicate/sneaking.json"] = {"condition": "minecraft:entity_properties", "entity": "this", "predicate": {"flags": {"is_sneaking": True}}}
    dat[f"data/{ns}/tags/block/open.json"] = {"values": ["#minecraft:air", "#minecraft:flowers", "#minecraft:wool_carpets", *(f"minecraft:{b}" for b in ("short_grass", "tall_grass", "fern", "large_fern", "dead_bush", "bush", "leaf_litter", "vine", "light", "snow", "water", "torch"))]}
    for name, lines in fn.items(): dat[f"data/{ns}/function/{name}.mcfunction"] = "\n".join(lines) + "\n"
    # ---- into the functions that clip_pack wrote
    for f in shots:
        p = f"data/{ns}/function/film/{f.id}/run.mcfunction"
        if land[f.id] + HOLD >= ticks_of(f.rig.clips[f.clip]): raise Bad(f"{f.id}: the prize lands too late in the clip {f.clip}, it needs {HOLD} ticks and a little more after the landing")
        dat[p] = f"execute if score @s {ns}.t matches {land[f.id]} run function {ns}:land\nexecute if score @s {ns}.t matches {land[f.id] + HOLD} run function {ns}:reward\n" + dat[p]
    for o in ("owed", "win", "last", "id"): dat[f"data/{ns}/function/load.mcfunction"] = f"scoreboard objectives add {ns}.{o} dummy\n" + dat[f"data/{ns}/function/load.mcfunction"]
    dat[f"data/{ns}/function/tick.mcfunction"] += f"execute as @a[scores={{{ns}.owed=1..}}] at @s run function {ns}:owner\nexecute store result score #ten {ns}.t run time query gametime\nscoreboard players operation #ten {ns}.t %= #4 {ns}.t\nexecute if score #ten {ns}.t matches 0 run function {ns}:stands\n"
    dat[f"data/{ns}/function/load.mcfunction"] += f"scoreboard players set #4 {ns}.t 4\n"
    dat["pack.mcmeta"]["pack"]["description"] = res["pack.mcmeta"]["pack"]["description"] = f"Crates of {ns}"
    return {"resources": res, "data": dat, "report": packs.report, "crates": crates, "land": land, "rarities": rar, "namespace": ns}


def table(settings, folder=Path("."), openings=0, seed=1):
    """What a server owner wants to see before he sells a key."""
    _, rar, crates = settle(settings, folder)
    lines, dice = [], random.Random(seed)
    for c in crates:
        lines.append(f"{c['id']}: {c['name']['en']}, {len(c['prizes'])} prizes, opens {'anywhere' if c['open'] == 'here' else 'at a station'}")
        drawn = [0] * len(c["prizes"])
        for _ in range(openings):
            r = dice.randint(1, FULL)
            drawn[next(k for k, p in enumerate(c["prizes"]) if p["low"] <= r <= p["high"])] += 1
        for k, p in sorted(enumerate(c["prizes"]), key=lambda x: -x[1]["percent"]):
            name = p["names"]["en"] if p["names"] else p["raw"][0].removeprefix("minecraft:")
            lines.append(f"  {p['percent']:7.3f} %  {p['rarity']:<10} {p['count']:>3} x {name}   about 1 in {100 / p['percent']:.0f}" + (f", {drawn[k]} of {openings} tries" if openings else ""))
    return lines


EXAMPLE = {"namespace": "crate", "crates": [{"id": "river", "name": {"en": "River Crate", "vi": "Rương Bến Sông"}, "key": {"en": "River Key", "vi": "Chìa Khóa Bến Sông"}, "open": "here", "prizes": [
    {"item": "minecraft:bread", "count": 16, "rarity": "common", "chance": 40}, {"item": "minecraft:iron_ingot", "count": 12, "rarity": "common", "chance": 30}, {"item": "minecraft:golden_apple", "count": 2, "rarity": "rare", "chance": 17},
    {"item": "minecraft:diamond", "count": 4, "rarity": "rare", "chance": 8}, {"item": "minecraft:totem_of_undying", "rarity": "epic", "chance": 4}, {"item": "minecraft:heavy_core", "rarity": "legendary", "chance": 1}]}]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new", help="write a working example"); p.add_argument("out", type=Path)
    p = sub.add_parser("check", help="prizes and chances"); p.add_argument("settings", type=Path); p.add_argument("--openings", type=int, default=0, help="also draw this many times")
    p = sub.add_parser("pack", help="settings to resource pack and data pack"); p.add_argument("settings", type=Path); p.add_argument("out", type=Path)
    p.add_argument("--names", choices=("auto", "plain", "keep"), default="auto", help="inner names of the pack: auto keeps those of a pack that is there already, plain writes the new ones, keep the old ones")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "new":
            if a.out.exists(): raise Bad(f"{a.out} exists already")
            a.out.write_text(json.dumps(EXAMPLE, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            return print(a.out)
        settings = json.loads(a.settings.read_text(encoding="utf-8"))
        print("\n".join(table(settings, a.settings.parent, getattr(a, "openings", 0))))
        if a.cmd == "check": return None
        packs = build(settings, a.settings.parent)
    except json.JSONDecodeError as e: raise SystemExit(f"crate_kit: {a.settings} is not valid JSON, line {e.lineno}: {e.msg}")
    except (ValueError, OSError, KeyError) as e: raise SystemExit(f"crate_kit: {e}")
    a.out.mkdir(parents=True, exist_ok=True)
    data, resources = names_kit.export("crate", packs["namespace"], packs["data"], packs["resources"], a.out / f"{packs['namespace']}-datapack.zip", a.names)
    for word, files in (("resourcepack", resources), ("datapack", data)):
        target = a.out / f"{packs['namespace']}-{word}.zip"
        target.write_bytes(zipped(files))
        print(target, f"{target.stat().st_size // 1024} KB")
    first = packs["crates"][0]["id"]
    print(f"/reload, then /function {packs['namespace']}:key/{first} and right click")


if __name__ == "__main__":
    main()
