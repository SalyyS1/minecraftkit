"""The gallery: a hall that shows the season collection, and a tour that plays every effect."""
from catalog import ITEMS, argument, say, snbt, stack
from collection import ANIMATED, ARMOUR, EFFECTS, FIRST_FOUR, WEAPONS

NS = "seasons"
MENUS = ("shop", "skills", "quests", "forge", "bank", "crate", "pass")


def show(name, x, y, z, scale, tags="", yaw=180, extra=""):
    """One item floating in the hall."""
    k = f"[{scale}f,{scale}f,{scale}f]"
    shown = {"id": "minecraft:stick", "count": 1, "components": {"minecraft:item_model": f"{NS}:{name}"}}
    return (f'summon minecraft:item_display ~{x} ~{y} ~{z} {{Tags:["seasons.gallery"{tags}],item:{snbt(shown)},item_display:"gui",Rotation:[{yaw}f,0f],brightness:{{sky:15,block:15}},'
            f"transformation:{{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],scale:{k}}}{extra}}}")


def label(text, x, y, z, scale=0.6):
    return (f'summon minecraft:text_display ~{x} ~{y} ~{z} {{Tags:["seasons.gallery"],text:{snbt(text)},billboard:"fixed",background:0,shadow:1b,brightness:{{sky:15,block:15}},'
            f"transformation:{{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],scale:[{scale}f,{scale}f,{scale}f]}}}}")


def armoured(season, x, y, z, yaw, weapon=None, tags=""):
    gear = {slot: stack(f"{season}_{piece}") for piece, slot in (("helmet", "head"), ("chestplate", "chest"), ("leggings", "legs"), ("boots", "feet"))}
    if weapon:
        gear["mainhand"] = stack(weapon)
    return f'summon minecraft:mannequin ~{x} ~{y} ~{z} {{Tags:["seasons.gallery"{tags}],Rotation:[{yaw}f,0f],immovable:true,hide_description:true,equipment:{snbt(gear)}}}'


def gallery():
    """Relative to the block the player stands in, looking north. 27 x 8 x 17 blocks."""
    L = ["fill ~-13 ~-1 ~-10 ~13 ~6 ~6 minecraft:air", "fill ~-13 ~-1 ~-10 ~13 ~-1 ~6 minecraft:polished_deepslate", "fill ~-12 ~-1 ~-7 ~12 ~-1 ~5 minecraft:spruce_planks", "fill ~-1 ~-1 ~-7 ~1 ~-1 ~5 minecraft:stripped_spruce_wood",
         "fill ~-13 ~ ~-10 ~13 ~6 ~-10 minecraft:deepslate_tiles", "fill ~-12 ~1 ~-10 ~12 ~5 ~-10 minecraft:stripped_dark_oak_wood"]
    for x in (-13, 0, 13):
        L.append(f"fill ~{x} ~ ~-9 ~{x} ~6 ~-9 minecraft:deepslate_tile_wall")
    for i, name in enumerate(WEAPONS):                                  # two rows of eight, a season after the other
        x = -10.9 + (i % 8) * 3.2 + (0.4 if i % 8 > 3 else 0)
        L.append(show(name, round(x, 2), 4.6 - 2.1 * (i // 8), -8.9, 1.7))
    curios = [*ANIMATED, "lucky_petal", "frost_bell"]
    for i, name in enumerate(curios):                                   # animated items on two low shelves
        x = -11.5 + (i % 9) * 2.875
        z = -7 if i < 9 else -5
        L += [f"setblock ~{round(x - .5)} ~ ~{z} minecraft:polished_blackstone_slab", show(name, round(x - .5) + .5, 1.15, z + .5, 0.8, ',"seasons.turning"')]
    for i, season in enumerate(ARMOUR):
        x, z, yaw = ((-12, -3, -70), (-12, 0, -70), (12, 0, 70), (12, -3, 70))[i]
        L += [f"setblock ~{x} ~ ~{z} minecraft:chiseled_deepslate", armoured(season, x + .5, 1, z + .5, yaw, dict(zip(ARMOUR, ("blossom_katana", "tide_staff", "harvest_scythe", "moon_glaive")))[season])]
    for i, name in enumerate(MENUS):                                    # containers with the drawn menus, open them
        x = -11 + 4 * i - (i > 3)
        L += [f"execute positioned ~{x} ~ ~3 run function {NS}:menu/{name}", label(say(f"gallery.seasons.{name}", name.capitalize(), {"shop": "Cửa hàng", "skills": "Kỹ năng", "quests": "Nhiệm vụ", "forge": "Lò rèn", "bank": "Ngân hàng", "crate": "Rương", "pass": "Thẻ mùa"}[name]), x + (0 if name not in ("forge", "crate") else .5), 1.25, 3.5)]
    for x in (-12, -6, 6, 12):
        L += [f"setblock ~{x} ~ ~5 minecraft:deepslate_tile_wall", f"setblock ~{x} ~1 ~5 minecraft:lantern"]
    L.append(f"tellraw @s {snbt({**say('gallery.seasons.ready', 'The gallery is ready. Open the chests. /function seasons:demo/effects plays every effect.', 'Phòng trưng bày đã sẵn sàng. Hãy mở các rương. /function seasons:demo/effects sẽ diễn mọi hiệu ứng.'), 'color': '#FFD968'})}")
    out = {"gallery/build": f"# Builds the gallery around you. Stand on open ground: 27 x 8 x 17 blocks are replaced.\nfunction {NS}:gallery/clear\nexecute align xyz run function {NS}:gallery/blocks\n", "gallery/blocks": "\n".join(L) + "\n",
           "gallery/clear": "# Removes the gallery. Run it from the block where it was built.\nexecute align xyz run kill @e[tag=seasons.gallery,distance=..40]\nfill ~-13 ~-1 ~-10 ~13 ~6 ~6 minecraft:air strict\nkill @e[type=minecraft:item,distance=..30]\n"}
    out.update(tour())
    return out


def tour():
    """A mannequin with the right weapon performs every effect, one each 1.6 seconds. Scheduled functions, so nothing runs afterwards."""
    acts = [(v[0], n, v[4]) for n, v in WEAPONS.items()] + [(n.split("_")[0], n, e) for n, e in FIRST_FOUR.items()]
    acts.sort(key=lambda a: list(ARMOUR).index(a[0]))
    out = {"demo/effects": f'# Plays every weapon effect in front of you. /function {NS}:demo/stop ends it.\nfunction {NS}:demo/stop\nexecute rotated ~ 0 positioned ^ ^ ^5 summon minecraft:mannequin run function {NS}:demo/actor\nfunction {NS}:demo/0\n',
           "demo/actor": 'data merge entity @s {Tags:["seasons.actor"],immovable:true,hide_description:true}\nrotate @s ~180 0\n',
           "demo/stop": "kill @e[tag=seasons.actor]\n" + "".join(f"schedule clear {NS}:demo/{i}\n" for i in range(len(acts) + 1))}
    season = None
    for i, (now, weapon, effect) in enumerate(acts):
        lines = []
        if now != season:
            lines += [f"item replace entity @e[tag=seasons.actor] armor.{slot} with {argument(f'{now}_{piece}')}" for piece, slot in (("helmet", "head"), ("chestplate", "chest"), ("leggings", "legs"), ("boots", "feet"))]
            season = now
        name = ITEMS[weapon]["components"]["minecraft:item_name"]
        lines += [f"item replace entity @e[tag=seasons.actor] weapon.mainhand with {argument(weapon)}", f"title @a[distance=..40] actionbar {snbt(name)}", f"execute as @e[tag=seasons.actor] at @s run function {NS}:fx/{effect}", f"schedule function {NS}:demo/{i + 1} 32t replace"]
        out[f"demo/{i}"] = "\n".join(lines) + "\n"
    out[f"demo/{len(acts)}"] = f"function {NS}:demo/stop\n"
    out["demo/circles"] = "# The four floor circles, one beside the other.\n" + "".join(f"execute rotated ~ 0 positioned ^{4.5 - 3 * i} ^ ^4 run function {NS}:fx/{s}_circle\n" for i, s in enumerate(ARMOUR))
    out["demo/status"] = f"""# Fills the scores that the HUD shows and switches it on.
scoreboard players set @s seasons.mana 64
scoreboard players set @s seasons.quest 3
scoreboard players set @s seasons.mira 17
scoreboard players set @s seasons.koa 11
scoreboard players set @s seasons.rowan 6
function {NS}:status/show
"""
    assert {a[2] for a in acts} <= set(EFFECTS)
    return out
