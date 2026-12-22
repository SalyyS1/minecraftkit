"""Server Effects: a resource pack made by core_shader_kit.py and a data pack that plays every effect by command."""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))

import core_shader_kit as kit
from core_shader_kit import snbt

import art
import scene

EMBER, FROST, LEAF = ((0x8C, 0x2A, 0x1E), (0xD9, 0x4B, 0x33), (0xF7, 0x93, 0x6B)), ((0x2B, 0x5C, 0x9A), (0x4C, 0x92, 0xD6), (0xA9, 0xD8, 0xF7)), \
                     ((0x9A, 0x5B, 0x14), (0xF2, 0xB1, 0x34), (0xFF, 0xE5, 0x9A))
FEATURES = {
    "text_effects": {},
    "hud_anchor": {"slots": {"coins": [1, 0, -22, 6], "boss_name": [0.5, 0, 0, 6]}},
    "images": {"images": [{"id": "logo", "art": art.logo(), "slot": "top_left", "offset": [0, 0]}, {"id": "coin", "art": art.PETAL_COIN, "slot": "top_right", "offset": [0, -1]}]},
    "gauges": {"gauges": [
        {"id": "health", "kind": "bar", "slot": "bottom_left", "offset": [0, -11], "size": [92, 9], "art": art.bar(92, 9, EMBER)},
        {"id": "mana", "kind": "bar", "slot": "bottom_left", "offset": [0, 0], "size": [76, 8], "art": art.bar(76, 8, FROST)},
        {"id": "boss", "kind": "bar", "slot": "top", "offset": [0, 13], "size": [182, 9], "art": art.bar(182, 9, LEAF, notches=8)},
        {"id": "dash", "kind": "dial", "slot": "bottom_right", "offset": [0, 0], "size": [24, 24], "color": "#1FA7A0"},
        {"id": "burst", "kind": "dial", "slot": "bottom_right", "offset": [-28, 0], "size": [24, 24], "color": "#F29BB2"}]},
    "overlays": {}, "world_fx": {}, "sky_display": {}, "item_effects": {}, "glow_colors": {}, "sky_moods": {"boss_mood": "blood_moon"},
    "arena_light": {"color": "#FF6A55"}, "clean_sidebar": {}, "hide_hud": {"pieces": ["bossbar_white", "bossbar_yellow"]},
}
ITEM_COLORS = {"rift_blade": 0x35D6E8, "ember_axe": 0xF27A24, "star_orb": 0x9A7BFF, "spirit_mask": 0xFFFFFF, "holo_crystal": 0x7FE6F2, "petal_coin": 0xFFFFFF}
ITEM_NAMES = {"rift_blade": "Rift Blade", "ember_axe": "Ember Axe", "star_orb": "Star Orb", "spirit_mask": "Spirit Mask", "holo_crystal": "Holo Crystal", "petal_coin": "Petal Coin"}
SEASON_COLORS = {"spring": 0xF29BB2, "summer": 0x1FA7A0, "autumn": 0xD9662B, "winter": 0x7FB7E6}
WORLD_COLORS = {"circle": "#FF5A3C", "cone": "#FF5A3C", "lane": "#FFB030", "shockwave": "#F2CC8F", "portal": "#9A5CFF", "shield": "#5AC8FF",
                "runes": "#F2B134", "tech": "#35D6E8", "wall": "#35D6E8", "target": "#FF5A3C", "slash": "#8FE8FF", "aura": "#7FE08A"}
MOOD_LOOK = {  # time of day, sky light colour, sky light strength
    "blood_moon": (18000, "#ff9a88", 0.55), "void": (18000, "#b9a0ff", 0.5), "storm": (6000, "#aab6c8", 0.6),
    "ember": (6000, "#ffb48a", 0.7), "aurora": (18000, "#9ad8ff", 0.45), "golden_hour": (6000, "#ffd9b0", 0.9)}


def split(pic, chars_colors):
    """(pixels without effect, only the effect pixels) of a picture."""
    w, h, px = pic
    a, b = bytearray(px), bytearray(px)
    for i in range(w * h):
        hit = tuple(px[i * 4:i * 4 + 3]) in chars_colors
        (a if hit else b)[i * 4:i * 4 + 4] = bytes(4)
    return (w, h, bytes(a)), (w, h, bytes(b))


def resource_pack(modules=()):
    files, _ = kit.compose(FEATURES, modules=modules)
    out = dict(files)
    v = kit.VERSIONS["1.21.11"]["resource_pack"]
    out["pack.mcmeta"] = {"pack": {"description": "Server Effects - driven by commands and plugins (1.21.11)", "min_format": v, "max_format": v}}
    base = "assets/seasons/"

    def animated(name, picture, effect):
        png = kit.stamp_item(kit.write_png(*picture), effect, animated=True)
        out[f"{base}textures/item/{name}.png"] = png
        out[f"{base}textures/item/{name}.png.mcmeta"] = {"animation": {"frametime": 20, "width": picture[0], "height": picture[1]}}
    for name, (picture, effect, chars) in art.ITEMS.items():
        layers, tints = {}, []
        if chars:                                                    # plain part and effect part in two layers, only the second is tinted
            plain, marked = split(picture, art.TINTED)
            out[f"{base}textures/item/fx_{name}.png"] = kit.write_png(*plain)
            animated(f"fx_{name}_glow", marked, effect)
            layers = {"layer0": f"seasons:item/fx_{name}", "layer1": f"seasons:item/fx_{name}_glow"}
            tints = [{"type": "minecraft:constant", "value": -1}]
        else:
            animated(f"fx_{name}", picture, effect)
            layers = {"layer0": f"seasons:item/fx_{name}"}
        tints.append({"type": "minecraft:custom_model_data", "index": 0, "default": ITEM_COLORS[name]})
        parent = "minecraft:item/handheld" if name in ("rift_blade", "ember_axe") else "minecraft:item/generated"
        out[f"{base}models/item/fx_{name}.json"] = {"parent": parent, "textures": layers}
        out[f"{base}items/fx_{name}.json"] = {"model": {"type": "minecraft:model", "model": f"seasons:item/fx_{name}", "tints": tints}}
    # armour: undyed plate below, dyed runes above
    for kind, legs in (("humanoid", False), ("humanoid_leggings", True)):
        plate, runes = art.armor(legs)
        out[f"{base}textures/entity/equipment/{kind}/fx_rune_plate.png"] = kit.write_png(64, 32, plate)
        out[f"{base}textures/entity/equipment/{kind}/fx_rune_glow.png"] = kit.stamp_item(kit.write_png(64, 32, runes), "energy")
    layer = [{"texture": "seasons:fx_rune_plate"}, {"texture": "seasons:fx_rune_glow", "dyeable": {"color_when_undyed": 0x7FB7E6}}]
    out[f"{base}equipment/fx_rune.json"] = {"layers": {"humanoid": layer, "humanoid_leggings": layer}}
    for piece in ("helmet", "chestplate", "leggings", "boots"):
        out[f"{base}textures/item/fx_rune_{piece}.png"] = kit.write_png(*art.armor_icon(piece))
        out[f"{base}models/item/fx_rune_{piece}.json"] = {"parent": "minecraft:item/generated", "textures": {"layer0": f"seasons:item/fx_rune_{piece}"}}
        out[f"{base}items/fx_rune_{piece}.json"] = {"model": {"type": "minecraft:model", "model": f"seasons:item/fx_rune_{piece}"}}
    return out


# --- demo data pack ---
KIT = kit.Kit(kit.compose(FEATURES)[1])


def arena():
    """A round duel ground on a floating rock, 56 x 40 x 56."""
    size, height, ground, b = 56, 40, 24, {}
    c = size / 2 - 0.5
    for x in range(size):
        for z in range(size):
            dx, dz = x - c, z - c
            r, a = math.hypot(dx, dz), math.atan2(dz, dx)
            rim = 24.5 + 2.4 * (scene.noise(x, z, 7, 5) - 0.5)
            if r > rim:
                continue
            depth = int((1 - (r / rim) ** 2) * 17 + 4 * scene.noise(x, z, 5, 9)) + 2
            for y in range(max(0, ground - depth), ground):
                n = scene.noise(x + y * 3, z - y * 2, 4, 21)
                b[x, y, z] = "stone" if n < 0.45 else "andesite" if n < 0.6 else "tuff" if n < 0.85 else "mossy_cobblestone"
            seasons = int(((a + math.pi / 4) % math.tau) // (math.pi / 2))
            if r < 18.6:
                spoke = abs(((a % (math.pi / 4)) - math.pi / 8)) * r
                ring = int(r)
                if r < 3.2:
                    top = "chiseled_deepslate" if r < 1 else "polished_deepslate"
                elif ring in (7, 12, 18):
                    top = "polished_blackstone_bricks"
                elif spoke < 0.75 and r < 18:
                    top = ("pink_terracotta", "cyan_terracotta", "orange_terracotta", "light_blue_terracotta")[seasons]
                else:
                    top = ("deepslate_tiles", "deepslate_bricks", "cracked_deepslate_tiles")[int(scene._hash(x, z, 3) * 2.25)]
            else:
                top = ("moss_block", "grass_block", "coarse_dirt", "snow_block")[seasons] if r < rim - 1 else "stone"
                if r < rim - 1.5 and scene._hash(x, z, 8) < 0.22:
                    b[x, ground + 1, z] = ("pink_petals[facing=north,flower_amount=4]", "short_grass", "leaf_litter[facing=north,segment_amount=3]", "snow[layers=2]")[seasons]
            b[x, ground, z] = top
    for i in range(8):                                                 # pillars, every second one broken
        a = math.tau * (i + 0.5) / 8
        px, pz = round(c + 20.6 * math.cos(a)), round(c + 20.6 * math.sin(a))
        tall = 9 if i % 2 == 0 else 5
        for x in range(px - 1, px + 2):
            for z in range(pz - 1, pz + 2):
                corner = abs(x - px) + abs(z - pz) == 2
                b[x, ground + 1, z] = "polished_deepslate"
                if not corner:
                    b[x, ground + 2, z] = "deepslate_brick_wall[up=true]" if (x, z) != (px, pz) else "polished_deepslate"
                if i % 2 == 0:
                    b[x, ground + tall, z] = "polished_deepslate"
        for y in range(ground + 2, ground + tall):
            b[px, y, pz] = "chiseled_deepslate" if y == ground + 4 else "deepslate_bricks"
        b[px, ground + tall + (1 if i % 2 == 0 else 0), pz] = "soul_campfire[lit=true,signal_fire=false,facing=north,waterlogged=false]" if i % 2 == 0 else "deepslate_brick_slab[type=bottom,waterlogged=false]"
        for x, z in ((px + 1, pz), (px - 1, pz), (px, pz + 1), (px, pz - 1)) if i % 2 == 0 else ():
            b[x, ground + tall - 1, z] = "lantern[hanging=true,waterlogged=false]"
    for x in range(size):                                              # air above, so an old arena is replaced cleanly
        for z in range(size):
            for y in range(ground + 1, height):
                b.setdefault((x, y, z), "air")
    return b, (size, height, size)


def component(*parts):
    return snbt(["", *parts]) if len(parts) > 1 else snbt(parts[0])


def data_pack():
    v = kit.VERSIONS["1.21.11"]["data_pack"]
    out = {"pack.mcmeta": {"pack": {"description": "Server Effects demo - /function seasons:fx/menu (1.21.11)", "min_format": v, "max_format": v}}}
    menu = {}

    def function(name, lines, group=None):
        out[f"data/seasons/function/fx/{name}.mcfunction"] = "\n".join(lines) + "\n"
        if group:
            menu.setdefault(group, []).append(name)

    # --- text
    for e in list(kit.EFFECTS)[1:]:
        tint = {"rainbow": "white", "glitch": "aqua", "frost": "winter", "fire": "gold", "neon": "light_purple", "gradient": "yellow", "bounce": "leaf", "wave": "summer", "swing": "spring"}.get(e, "amber")
        second = "dark_red" if e == "gradient" else None
        lines = ["title @s times 20 50 20" if e == "type" else "title @s times 5 60 15",
                 "title @s title " + snbt(KIT.text(e.upper(), e, tint, second, "title")),
                 "title @s subtitle " + snbt(KIT.text("the same in a subtitle", e, tint, second, "subtitle"))]
        if e != "type":
            lines.append("tellraw @s " + component({"text": "[Mira] ", "color": "gray"}, KIT.text("and in a chat line", e, tint, second)))
        function(f"text/{e}", lines, "Text")

    # --- overlays
    looks = {"fade": "#26365E", "wipe": "#F29BB2", "iris": "#1E1A24", "wipe_hex": "#1FA7A0", "wipe_blocks": "#7A5A3A", "wipe_scan": "#35D6E8", "wipe_ink": "#1E1A24"}
    for name in kit.OVERLAYS:
        if name in looks:
            lines = ["title @s times 25 10 25", "title @s subtitle \"\"", "title @s title " + snbt(KIT.overlay(name, color=looks[name], plain=True))]
        elif name == "hurt":
            lines = ["# The third and fourth digit of the colour are the angle: 00 front, 40 right, 80 behind, C0 left.",
                     "title @s times 2 12 10", "title @s subtitle \"\"", "title @s title " + snbt(KIT.overlay("hurt", 1, 64, plain="Hit from the right!"))]
        else:
            lines = ["title @s times 15 70 25", "title @s subtitle \"\"", "title @s title " + snbt(KIT.overlay(name, 0.55 if name == "burn" else 0.75, plain=True))]
        function(f"overlay/{name}", lines, "Overlay")
    for s, color in SEASON_COLORS.items():
        function(f"overlay/wipe_{s}", ["title @s times 25 10 25", "title @s subtitle \"\"", "title @s title " + snbt(KIT.overlay("wipe", color="#%06X" % color, plain=True))])
    for name, base, strength, tint in (("low_oxygen", "vignette", 0.8, "#101828"), ("radiation", "vignette", 0.7, "#7AC943"), ("sandstorm", "void", 0.7, "#C8A060"), ("mana_low", "low_health", 0.7, "#35D6E8")):
        function(f"overlay/{name}", [f"# {base} in another colour", "title @s times 15 70 25", "title @s subtitle \"\"", "title @s title " + snbt(KIT.overlay(base, strength, tint=tint, plain=name.replace("_", " ").capitalize()))], "Overlay")
    function("overlay/off", ["title @s clear"], "Overlay")

    # --- world effects: summon, let the client see the start value, then play and clean up
    ticks = {"circle": 40, "cone": 35, "lane": 35, "shockwave": 14, "portal": 40, "shield": 15, "runes": 50, "tech": 40, "wall": 12, "target": 30, "slash": 7, "aura": 20}
    stay = {"portal": 200, "shield": 140, "wall": 140, "tech": 160, "runes": 160, "aura": 140}
    for name in kit.WORLD:
        upright, tag, size = name in ("portal", "shield", "slash", "wall"), f"seasons_fx_{name}", (5, 3) if name == "wall" else None
        radius = {"portal": 1.6, "shield": 2.0, "slash": 2.2, "aura": 1.6, "shockwave": 6}.get(name, 4)
        where = {"portal": "^ ^1.6 ^5", "shield": "^ ^1.6 ^4", "wall": "^ ^1.5 ^5", "slash": "^ ^1.3 ^2.6", "aura": "^ ^0.03 ^3"}.get(name, "^ ^0.03 ^7")
        function(f"world/{name}", [f"kill @e[type=text_display,tag={tag}]", "# A display in front of you that faces you, then two ticks for the client to draw the start value.",
                                   f"execute at @s rotated ~ 0 positioned {where} summon text_display run function seasons:fx/world/new_{name}",
                                   f"schedule function seasons:fx/world/play_{name} 3t"], "World")
        function(f"world/new_{name}", ["data merge entity @s " + KIT.world_nbt(name, WORLD_COLORS[name], radius, not upright, tag, size=size), "rotate @s ~180 0"])
        function(f"world/play_{name}", [f"data merge entity @n[type=text_display,tag={tag}] {{start_interpolation:0,interpolation_duration:{ticks[name]},text_opacity:-1}}",
                                       f"schedule function seasons:fx/world/end_{name} {ticks[name] + stay.get(name, 3)}t"])
        function(f"world/end_{name}", [f"kill @e[type=text_display,tag={tag}]"])
    # a sky for whoever is near the display: fades in over three seconds, at once and without a restart
    sky = "seasons_fx_sky"
    for name in kit.MOODS:
        function(f"sky/{name}", [f"kill @e[type=text_display,tag={sky}]", "execute at @s run " + KIT.world(f"sky_{name}", "#FFFFFF", 1, False, "~ ~ ~", sky)[0].replace("background:0", "view_range:50f,background:0"),
                                 "schedule function seasons:fx/sky/play 3t"], "Sky")
    function("sky/play", [f"execute as @e[type=text_display,tag={sky}] run data merge entity @s {{start_interpolation:0,interpolation_duration:59,text_opacity:-1}}"])
    function("sky/off", [f"execute as @e[type=text_display,tag={sky}] run data merge entity @s {{start_interpolation:0,interpolation_duration:59,text_opacity:-128}}", "schedule function seasons:fx/sky/end 65t"], "Sky")
    function("sky/end", [f"kill @e[type=text_display,tag={sky}]"])
    # a boss attack made of three of them
    slam = "seasons_fx_slam"
    function("world/boss_slam", [f"kill @e[type=text_display,tag={slam}]", "execute at @s rotated ~ 0 positioned ^ ^0.03 ^7 run " + KIT.world("circle", "#FF5A3C", 5, at="~ ~ ~", tag=slam)[0],
                                 "schedule function seasons:fx/world/boss_slam_2 3t"], "World")
    function("world/boss_slam_2", [f"data merge entity @n[type=text_display,tag={slam}] {{start_interpolation:0,interpolation_duration:35,text_opacity:-1}}",
                                   "schedule function seasons:fx/world/boss_slam_3 36t"])
    function("world/boss_slam_3", [f"execute at @e[type=text_display,tag={slam}] run " + KIT.world("shockwave", "#FFD9A0", 8, at="~ ~ ~", tag=slam + "_wave")[0],
                                   f"execute at @e[type=text_display,tag={slam}] run particle minecraft:block{{block_state:\"minecraft:deepslate_tiles\"}} ~ ~0.3 ~ 1.8 0.2 1.8 0.1 160",
                                   f"execute at @e[type=text_display,tag={slam}] run playsound minecraft:entity.warden.sonic_boom hostile @a ~ ~ ~ 1 0.6",
                                   f"kill @e[type=text_display,tag={slam}]", "schedule function seasons:fx/world/boss_slam_4 2t"])
    function("world/boss_slam_4", [f"data merge entity @n[type=text_display,tag={slam}_wave] {{start_interpolation:0,interpolation_duration:14,text_opacity:-1}}",
                                   "schedule function seasons:fx/world/boss_slam_5 18t"])
    function("world/boss_slam_5", [f"kill @e[type=text_display,tag={slam}_wave]"])

    # --- items and armour
    for name, (_, effect, _c) in art.ITEMS.items():
        base = "iron_sword" if name == "rift_blade" else "iron_axe" if name == "ember_axe" else "paper"
        data = f'item_model="seasons:fx_{name}",item_name={snbt({"text": ITEM_NAMES[name], "color": "#F2B134"})},lore=[{snbt({"text": "effect: " + effect, "color": "gray", "italic": False})}]'
        data += f",custom_model_data={{colors:[{0 if name == 'spirit_mask' else ITEM_COLORS[name]}]}}"
        function(f"item/{name}", [f"give @s minecraft:{base}[{data}]"], "Item")
    out["data/seasons/function/fx/item/dissolve_at.mcfunction"] = (
        "# with {color: red * 65536 + green * 256 + blue}. Red is the progress, green and blue tint the burning edge.\n"
        '$item modify entity @s weapon.mainhand {function:"minecraft:set_custom_model_data",colors:{values:[$(color)],mode:"replace_all"}}\n')
    steps = 24
    function("item/dissolve", ["# Dissolves the Spirit Mask in your main hand.", "tag @s add seasons_fx_dissolve"]
             + [f"schedule function seasons:fx/item/dissolve_{i} {1 + i * 2}t append" for i in range(steps + 1)], "Item")
    for i in range(steps + 1):
        color = (round(255 * i / steps) << 16) | (0x9B << 8) | 0xE0 if i < steps else 0
        lines = [f"execute as @a[tag=seasons_fx_dissolve] run function seasons:fx/item/dissolve_at {{color:{color}}}"]
        function(f"item/dissolve_{i}", lines + (["tag @a remove seasons_fx_dissolve"] if i == steps else []))
    for s, color in SEASON_COLORS.items():
        lines = []
        for piece, slot in (("helmet", "head"), ("chestplate", "chest"), ("leggings", "legs"), ("boots", "feet")):
            lines.append(f'item replace entity @s armor.{slot} with minecraft:leather_{piece}'
                         f'[item_model="seasons:fx_rune_{piece}",dyed_color={color},equippable={{slot:"{slot}",asset_id:"seasons:fx_rune"}},item_name={snbt({"text": f"Rune {piece} ({s})", "color": "#%06X" % color})}]')
        function(f"armor/{s}", lines, "Armour")

    # --- glowing teams
    for color, look in kit.GLOW_TEAMS.items():
        function(f"glow/{color}", [f"team add seasons_{color}", f"team modify seasons_{color} color {color}", f"team join seasons_{color} @s",
                                   "effect give @s minecraft:glowing 60 0 true", "tellraw @s " + snbt({"text": f"You glow for a minute ({look}). Press F5 to look.", "color": "gray"})], "Glow")

    # --- a HUD that a function updates
    # core_shader_kit.live_hud writes the functions; the demo only moves the scores.
    hud = {"namespace": "seasons_fx", "every": 2, "plain": "Health {score:seasons_fx.hp}  Mana {score:seasons_fx.mana}  Petals {score:seasons_fx.petals}", "parts": [
        {"glyph": "logo"}, {"glyph": "coin"}, *({"gauge": g, "source": f"score:seasons_fx.{o}", "max": 100, "ghost": ghost} for g, o, ghost in (("health", "hp", 0.08), ("mana", "mana", 0.08), ("dash", "dash", 0), ("burst", "burst", 0))),
        {"id": "petals", "number": 5, "slot": "coins", "source": "score:seasons_fx.petals", "tint": "amber", "effect": "shine", "after": " petals"},
        {"id": "low", "overlay": "low_health", "source": "score:seasons_fx.hp", "max": 100, "from": 30, "to": 0, "strength": 0.9},
        {"gauge": "boss", "source": "score:seasons_fx.boss", "max": 100, "ghost": 0.05, "channel": "bossbar0"},
        {"id": "boss_name", "text": "Rowan, Keeper of Embers", "slot": "boss_name", "tint": "autumn", "effect": "fire", "channel": "bossbar0"}]}
    out.update(kit.live_hud(KIT, hud) | {"pack.mcmeta": out["pack.mcmeta"]})
    function("hud/on", ["scoreboard objectives add seasons_fx.t dummy", "scoreboard players set @s seasons_fx.t 0", "scoreboard players set @s seasons_fx.petals 1250", "tag @s add seasons_fx_demo",
                        "function seasons_fx:hud/show", "schedule function seasons:fx/hud/tick 1t replace"], "HUD")
    function("hud/off", ["tag @s remove seasons_fx_demo", "function seasons_fx:hud/hide"], "HUD")
    function("hud/tick", ["# Demo values, 0 to 100. On your server these scores come from your own functions.", "execute as @a[tag=seasons_fx_demo] run function seasons:fx/hud/step",
                          "execute if entity @a[tag=seasons_fx_demo] run schedule function seasons:fx/hud/tick 2t replace"])
    function("hud/step", ["scoreboard players add @s seasons_fx.t 1", "execute if score @s seasons_fx.t matches 201.. run scoreboard players set @s seasons_fx.t 0", "scoreboard objectives add seasons_fx.k dummy", "scoreboard players set #2 seasons_fx.k 2",
                          "scoreboard players set #100 seasons_fx.k 100", "scoreboard players operation @s seasons_fx.k = @s seasons_fx.t", "scoreboard players operation @s seasons_fx.k /= #2 seasons_fx.k",
                          *[f"scoreboard players operation @s seasons_fx.{o} = @s seasons_fx.k" for o in ("mana", "dash")], "scoreboard players operation @s seasons_fx.burst = @s seasons_fx.t", "scoreboard players operation @s seasons_fx.burst %= #100 seasons_fx.k",
                          *[l for o in ("hp", "boss") for l in (f"scoreboard players set @s seasons_fx.{o} 100", f"scoreboard players operation @s seasons_fx.{o} -= @s seasons_fx.k")], "scoreboard players add @s seasons_fx.petals 1"])

    # --- arena with moods. The biomes carry the signal, /fillbiome changes it while the server runs.
    blocks, size = arena()
    tmp = HERE / ".arena.nbt"
    scene.write_structure(tmp, blocks, size, 4671)
    out["data/seasons/structure/fx/arena.nbt"] = tmp.read_bytes()
    tmp.unlink()
    fogs = {"blood_moon": "#4d0a0f", "void": "#0f051c", "storm": "#4d5761", "ember": "#9e3812", "aurora": "#0a1c2e", "golden_hour": "#f5ad70"}
    for mood, (time, light, strength) in MOOD_LOOK.items():
        out[f"data/seasons/worldgen/biome/fx_{mood}.json"] = {
            "has_precipitation": False, "temperature": 0.6, "downfall": 0.4, "effects": {"water_color": "#3f76e4"},
            "attributes": {**kit.mood_attributes(mood), "minecraft:visual/fog_color": fogs[mood], "minecraft:visual/sky_color": fogs[mood],
                           "minecraft:visual/sky_light_color": light, "minecraft:visual/sky_light_factor": strength},
            "carvers": [], "spawners": {}, "spawn_costs": {}, "features": []}
        arena_cmd = "execute in seasons:fx_arena run "
        function(f"mood/{mood}", [f"# Only inside the arena. fog_end_distance = {kit.MOOD_BASE + kit.MOOD_STEP * kit.MOODS[mood]} is the signal.",
                                  *[arena_cmd + f"fillbiome {x} {y} {z} {x + 31} {y + 31} {z + 31} seasons:fx_{mood}" for x in range(-64, 64, 32) for z in range(-64, 64, 32) for y in (32, 64)],
                                  arena_cmd + f"time set {time}"], "Mood")
    out["data/seasons/dimension_type/fx_arena.json"] = {
        "ambient_light": 0.0, "coordinate_scale": 1.0, "has_ceiling": False, "has_skylight": True, "height": 256, "logical_height": 256, "min_y": 0,
        "infiniburn": "#minecraft:infiniburn_overworld", "monster_spawn_block_light_limit": 0, "monster_spawn_light_level": 0, "timelines": "#minecraft:in_overworld",
        "attributes": {"minecraft:visual/cloud_color": "#00ffffff", "minecraft:visual/fog_start_distance": 0.0}}
    out["data/seasons/dimension/fx_arena.json"] = {"type": "seasons:fx_arena", "generator": {"type": "minecraft:flat", "settings": {
        "biome": "seasons:fx_golden_hour", "features": False, "lakes": False, "structure_overrides": [], "layers": [{"block": "minecraft:air", "height": 1}]}}}
    function("arena", ["execute in seasons:fx_arena run forceload add -32 -32 31 31", "execute in seasons:fx_arena run gamerule advance_time false", "schedule function seasons:fx/arena_build 2s", "tag @s add seasons_fx_go",
                       "tellraw @s " + snbt({"text": "Building the arena...", "color": "gray"})], "Mood")
    function("arena_build", ["execute in seasons:fx_arena unless loaded -28 40 -28 run return run schedule function seasons:fx/arena_build 1s",
                             "execute in seasons:fx_arena unless loaded 27 40 27 run return run schedule function seasons:fx/arena_build 1s",
                             "execute in seasons:fx_arena run place template seasons:fx/arena -28 40 -28", "execute in seasons:fx_arena run time set 6000",
                             "execute in seasons:fx_arena as @a[tag=seasons_fx_go] run tp @s 0.0 65 14.0 180 0", "tag @a remove seasons_fx_go"])

    # --- menu and tour
    lines = ["tellraw @s " + component({"text": "\nServer Effects ", "color": "#F2B134", "bold": True}, {"text": "click to play", "color": "gray"})]
    for group, names in menu.items():
        parts = [{"text": f"{group}: ", "color": "#7FB7E6"}]
        for n in names:
            parts.append({"text": f"[{n.split('/')[-1]}] ", "color": "white", "click_event": {"action": "run_command", "command": f"/function seasons:fx/{n}"}})
        lines.append("tellraw @s " + component(*parts))
    function("menu", lines)
    return out
