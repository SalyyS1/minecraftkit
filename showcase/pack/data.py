"""The datapack: recipes, loot, advancements, enchantments, vaults, planters, the lantern, the HUD and the show room."""
from art import SEASONS
from catalog import ARMOUR_NAME, COLOUR, EN, HOST, ITEMS, LANG, PIECES, VI, argument, say, snbt, stack
from collection import ANIMATED, WEAPONS
from gallery import gallery

NS = "seasons"
FONT = f"{NS}:gui"
GLYPH = {"left": "\ue001", "after_menu": "\ue002", "nudge": "\ue003", "gap": "\ue004", "menu": "\ue010", **{f"bar_{lang}_{s}": chr(0xE020 + 4 * k + i) for k, lang in enumerate(("en", "vi")) for i, s in enumerate(SEASONS)},
         **{f"icon_{n}": chr(0xE040 + i) for i, n in enumerate((*SEASONS, "petals", "heart", "clock"))}}
MATERIAL = {"spring": "pink_petals", "summer": "prismarine_shard", "autumn": "leaf_litter", "winter": "packed_ice"}
RECIPES = {
    "spring_blade": (["P", "P", "S"], {"P": "pink_petals", "S": "iron_sword"}), "summer_trident": (["PPP", " S "], {"P": "prismarine_shard", "S": "iron_sword"}),
    "autumn_axe": (["LL", "LA"], {"L": "leaf_litter", "A": "iron_axe"}), "winter_spear": (["I", "I", "S"], {"I": "packed_ice", "S": "iron_spear"}),
    "sakura_mochi": (["PSW"], {"P": "pink_petals", "S": "sugar", "W": "wheat"}), "citrus_ice": (["SIS", " T "], {"S": "sugar", "I": "ice", "T": "stick"}),
    "maple_pie": (["LHL", "WWW"], {"L": "leaf_litter", "H": "honey_bottle", "W": "wheat"}), "star_cocoa": (["G", "C", "B"], {"G": "glowstone_dust", "C": "cocoa_beans", "B": "bowl"}),
    "gardener_hat": ([" P ", "WWW"], {"P": "pink_petals", "W": "wheat"}), "almanac": (["LPS", " C ", "I  "], {"L": "leaf_litter", "P": "pink_petals", "S": "prismarine_shard", "I": "packed_ice", "C": "clock"}),
    "season_lantern": (["GPG", "LTS", "GIG"], {"G": "gold_ingot", "P": "pink_petals", "S": "prismarine_shard", "L": "leaf_litter", "I": "packed_ice", "T": "lantern"}),
    **{f"{s}_key": ([" G", "MA"], {"G": "gold_ingot", "M": MATERIAL[s], "A": "amethyst_shard"}) for s in SEASONS},
    **{f"{s}_{p}": (["M", "A"], {"M": MATERIAL[s], "A": f"iron_{p}"}) for s in SEASONS for p in PIECES},
    **{f"{s}_planter": (["M", "S", "F"], {"M": MATERIAL[s], "S": "oak_sapling", "F": "flower_pot"}) for s in SEASONS},
    **{f"{s}_painting": (["M", "P"], {"M": MATERIAL[s], "P": "painting"}) for s in SEASONS},
}


def holds(name):
    """Item predicate for one of our items. Base items are shared with vanilla, so the custom_data tag decides."""
    return {"items": ITEMS[name]["id"], "predicates": {"minecraft:custom_data": f'{{seasons:{{id:"{name}"}}}}'}}


def registries():
    out = {}
    for name, entry in ITEMS.items():
        if "/" in name or name == "blank":                             # menu buttons are not loot
            continue
        out[f"loot_table/item/{name}"] = {"type": "minecraft:generic", "pools": [{"rolls": 1, "entries": [drop(name)]}]}
    for name, (pattern, keys) in RECIPES.items():
        out[f"recipe/{name}"] = {"type": "minecraft:crafting_shaped", "category": "equipment" if any(p in name for p in (*PIECES, "blade", "trident", "axe", "spear")) else "misc", "group": f"seasons_{name.split('_', 1)[-1]}",
                                 "pattern": pattern, "key": {k: f"minecraft:{v}" for k, v in keys.items()}, "result": stack(name)}
    foods = dict(zip(SEASONS, ("sakura_mochi", "citrus_ice", "maple_pie", "star_cocoa")))
    weapon = dict(zip(SEASONS, ("spring_blade", "summer_trident", "autumn_axe", "winter_spear")))
    for s in SEASONS:
        out[f"loot_table/vault/{s}"] = {"type": "minecraft:chest", "pools": [
            {"rolls": 1, "entries": [drop(n, 2) for n in (weapon[s], *(w for w, v in WEAPONS.items() if v[0] == s))] + [drop(f"{s}_{p}", 3) for p in PIECES]},
            {"rolls": 1, "entries": [drop("petal", 1, (12, 32))]},
            {"rolls": 1, "entries": [drop(n) for n, v in ANIMATED.items() if v[2] == s]},
            {"rolls": 1, "entries": [drop(foods[s], 3, (1, 3)), drop(f"{s}_planter", 2), drop(f"{s}_painting", 1)]}]}
        out[f"painting_variant/same_tree_{s}"] = {"asset_id": f"{NS}:same_tree_{s}", "width": 3, "height": 4, "title": {**say(f"painting.seasons.same_tree_{s}.title", f"The Same Tree: {EN[s]}", f"Vẫn Cây Ấy: {VI[s]}"), "color": COLOUR[s]},
                                                  "author": {**say("painting.seasons.author", "MinecraftKit", "MinecraftKit"), "color": "gray"}}
    out["enchantment/petal_step"] = {
        "description": {**say("enchantment.seasons.petal_step", "Petal Step", "Bước Chân Hoa"), "color": COLOUR["spring"]}, "supported_items": "#minecraft:enchantable/foot_armor", "weight": 2, "max_level": 3, "anvil_cost": 4,
        "min_cost": {"base": 10, "per_level_above_first": 10}, "max_cost": {"base": 25, "per_level_above_first": 10}, "slots": ["feet"],
        "effects": {
            "minecraft:attributes": [{"id": "seasons:petal_step", "attribute": "minecraft:movement_speed", "operation": "add_multiplied_base", "amount": {"type": "minecraft:linear", "base": 0.08, "per_level_above_first": 0.06}}],
            "minecraft:tick": [{"effect": {"type": "minecraft:spawn_particles", "particle": {"type": "minecraft:cherry_leaves"}, "horizontal_position": {"type": "in_bounding_box"}, "vertical_position": {"type": "entity_position", "offset": 0.3}, "horizontal_velocity": {"movement_scale": -0.2}, "vertical_velocity": {"base": 0.05}, "speed": 1.0},
                                "requirements": {"condition": "minecraft:entity_properties", "entity": "this", "predicate": {"flags": {"is_on_ground": True}, "movement": {"horizontal_speed": {"min": 0.01}}, "periodic_tick": 4}}}]}}
    out["enchantment/frostbite"] = {
        "description": {**say("enchantment.seasons.frostbite", "Frostbite", "Tê Cóng"), "color": COLOUR["winter"]}, "supported_items": "#minecraft:enchantable/melee_weapon", "weight": 2, "max_level": 2, "anvil_cost": 4, "exclusive_set": "minecraft:fire_aspect",
        "min_cost": {"base": 10, "per_level_above_first": 20}, "max_cost": {"base": 60, "per_level_above_first": 20}, "slots": ["mainhand"],
        "effects": {"minecraft:post_attack": [{"enchanted": "attacker", "affected": "victim", "requirements": {"condition": "minecraft:damage_source_properties", "predicate": {"is_direct": True}}, "effect": {"type": "minecraft:all_of", "effects": [
            {"type": "minecraft:apply_mob_effect", "to_apply": "minecraft:slowness", "min_duration": 2.0, "max_duration": {"type": "minecraft:linear", "base": 3.0, "per_level_above_first": 1.5}, "min_amplifier": 1.0, "max_amplifier": 1.0},
            {"type": "minecraft:spawn_particles", "particle": {"type": "minecraft:snowflake"}, "horizontal_position": {"type": "in_bounding_box"}, "vertical_position": {"type": "in_bounding_box"}, "horizontal_velocity": {}, "vertical_velocity": {"base": 0.1}, "speed": 1.0}]}}]}}
    for s in SEASONS:
        out[f"item_modifier/lantern_{s}"] = {"function": "minecraft:set_components", "components": {"minecraft:custom_model_data": {"strings": [s]}, "minecraft:tooltip_style": f"{NS}:{s}"}}
    out.update(advancements(foods, weapon))
    return {f"data/{NS}/{k}.json": v for k, v in out.items()} | {
        "data/minecraft/tags/enchantment/non_treasure.json": {"values": [f"{NS}:petal_step", f"{NS}:frostbite"]},
        "data/minecraft/tags/function/load.json": {"values": [f"{NS}:load", f"{NS}:kit/load"]}}


def drop(name, weight=1, count=None):
    entry = ITEMS[name]
    functions = [{"function": "minecraft:set_components", "components": entry["components"]}]
    if count:
        functions.append({"function": "minecraft:set_count", "count": {"min": count[0], "max": count[1]}})
    return {"type": "minecraft:item", "name": entry["id"], "weight": weight, "functions": functions}


def advancements(foods, weapon):
    out = {}

    def add(path, parent, icon, en, vi, about_en, about_vi, criteria, frame="task", requirements=None, **extra):
        key = f"advancements.seasons.{path.replace('/', '.')}"
        shown = {"icon": stack(icon), "title": say(key + ".title", en, vi), "description": say(key + ".description", about_en, about_vi), "frame": frame}
        if parent is None:
            shown.update(background=f"{NS}:gui/advancements/backgrounds/seasons", show_toast=False, announce_to_chat=False)
        entry = {"display": shown, "criteria": criteria, **extra}
        if parent:
            entry["parent"] = f"{NS}:{parent}"
        if requirements:
            entry["requirements"] = requirements
        out[f"advancement/{path}"] = entry

    has = lambda *names: {"trigger": "minecraft:inventory_changed", "conditions": {"items": [holds(n) for n in names]}}
    add("year/root", None, "almanac", "Four Seasons", "Bốn Mùa", "One year, four lands.", "Một năm, bốn miền đất.", {"tick": {"trigger": "minecraft:tick"}}, rewards={"recipes": [f"{NS}:{r}" for r in RECIPES]})
    for s in SEASONS:
        host = HOST[s][0]
        name = ITEMS[weapon[s]]["components"]["minecraft:item_name"]["fallback"]
        add(f"year/{s}_key", "year/root", f"{s}_key", f"{EN[s]} Unlocked", f"Mở Cửa Mùa {VI[s]}", f"Hold the {s} key.", f"Cầm chìa khóa mùa {VI[s].lower()}.", {"key": has(f"{s}_key")})
        add(f"year/{s}_weapon", f"year/{s}_key", weapon[s], name, LANG["vi_vn"][f"item.seasons.{weapon[s]}"], f"Earn the weapon {host} keeps.", f"Nhận vũ khí {host} cất giữ.", {"weapon": has(weapon[s])}, "goal")
        add(f"year/{s}_armour", f"year/{s}_weapon", f"{s}_chestplate", f"{ARMOUR_NAME[s][0]} Set", f"Bộ Giáp {ARMOUR_NAME[s][1]}", "Own all four pieces.", "Sở hữu đủ bốn món.", {p: has(f"{s}_{p}") for p in PIECES}, "goal")
    add("year/courses", "year/root", "maple_pie", "Four Courses", "Bốn Món Ăn", "Taste every season.", "Nếm đủ món của bốn mùa.", {s: {"trigger": "minecraft:consume_item", "conditions": {"item": holds(foods[s])}} for s in SEASONS})
    add("year/garden", "year/root", "spring_planter", "Window Garden", "Vườn Bên Cửa Sổ", "Place a planter.", "Đặt một chậu cây.", {"place": {"trigger": "minecraft:impossible"}})
    add("year/turn", "year/root", "season_lantern", "Turn the Year", "Chuyển Mùa", "Use the lantern to bring every season.", "Dùng đèn lồng gọi về cả bốn mùa.", {s: {"trigger": "minecraft:impossible"} for s in SEASONS}, "goal")
    add("year/circle", "year/turn", "almanac", "Full Circle", "Trọn Một Vòng", "Carry all four season weapons at once.", "Mang cùng lúc cả bốn vũ khí mùa.", {"all": has(*weapon.values())}, "challenge", rewards={"experience": 100})
    # hidden, no display: these only turn a player's action into a function call, so nothing has to run every tick
    hidden = {
        "place_planter": {"trigger": "minecraft:item_used_on_block", "conditions": {"location": [{"condition": "minecraft:match_tool", "predicate": {"items": "minecraft:item_frame", "predicates": {"minecraft:custom_data": '{seasons:{kind:"planter"}}'}}}]}},
        "hit_planter": {"trigger": "minecraft:player_hurt_entity", "conditions": {"entity": {"type": "minecraft:interaction", "nbt": '{Tags:["seasons.planter"]}'}}},
        "hold_lantern": {"trigger": "minecraft:using_item", "conditions": {"item": holds("season_lantern")}}}
    for name, criterion in hidden.items():
        out[f"advancement/hook/{name}"] = {"criteria": {"hook": criterion}, "rewards": {"function": f"{NS}:hook/{name}"}}
    return out


def bar_title(season):
    """One key, a different glyph per language file: that is how a drawn word gets translated."""
    text = say(f"hud.seasons.{season}", GLYPH[f"bar_en_{season}"] + GLYPH["nudge"], GLYPH[f"bar_vi_{season}"] + GLYPH["nudge"])
    return {"translate": text["translate"], "fallback": EN[season], "font": FONT, "color": "white", "shadow_color": 0}


def menu_title():
    return {"text": "", "extra": [{"text": GLYPH["left"] + GLYPH["menu"] + GLYPH["after_menu"], "font": FONT, "color": "white"}, {**say("menu.seasons.title", "Season Almanac", "Niên Lịch Bốn Mùa"), "color": "#6F4639"}]}


MENU = [  # rows of nine: spring x2, summer x2, middle, autumn x2, winter x2
    "spring_blade spring_helmet summer_trident summer_helmet season_lantern autumn_axe autumn_helmet winter_spear winter_helmet",
    "spring_key spring_chestplate summer_key summer_chestplate almanac autumn_key autumn_chestplate winter_key winter_chestplate",
    "sakura_mochi spring_planter citrus_ice summer_planter petal maple_pie autumn_planter star_cocoa winter_planter"]
PARTICLE = {"spring": "cherry_leaves", "summer": "splash", "autumn": 'dust{color:[0.94,0.58,0.29],scale:1.6}', "winter": "snowflake"}


def functions():
    f = {}
    f["kit/load"] = """# Runs on every reload. Bars and scores are only created, never reset.
scoreboard objectives add seasons.petals dummy
scoreboard objectives add seasons.charge dummy
scoreboard objectives add seasons.last dummy
scoreboard objectives add seasons.hud dummy
""" + "".join(f"scoreboard objectives add seasons.{n} dummy\n" for n in ("mana", "quest", "mira", "koa", "rowan")) + "".join(f"bossbar add {NS}:{s} {snbt(bar_title(s))}\nbossbar set {NS}:{s} name {snbt(bar_title(s))}\nbossbar set {NS}:{s} color white\nbossbar set {NS}:{s} max 24000\n" for s in SEASONS) + f"schedule function {NS}:hud/loop 1s replace\n"
    f["kit"] = f"# Everything in one go. Run it as a player: /function {NS}:kit\nfunction {NS}:kit/tools\nfunction {NS}:kit/food\nfunction {NS}:kit/decor\nfunction {NS}:kit/armour\nfunction {NS}:hud/show\n"
    give = lambda names: "".join(f"loot give @s loot {NS}:item/{n}\n" for n in names)
    f["kit/arsenal"] = "# The sixteen flat weapons. Hold use to charge, or hit something.\n" + "".join(f"function {NS}:give/{n}\n" for n in WEAPONS)
    f["kit/curios"] = "# Everything that moves by itself, and the two bells with a cooldown.\n" + "".join(f"function {NS}:give/{n}\n" for n in (*ANIMATED, "lucky_petal", "frost_bell", "sun_bell"))
    f["kit/tools"] = give(["spring_blade", "summer_trident", "autumn_axe", "winter_spear", "season_lantern", "almanac", "gardener_hat"] + [f"{s}_key" for s in SEASONS])
    f["kit/food"] = give(["sakura_mochi", "citrus_ice", "maple_pie", "star_cocoa"]) + f"give @s {argument('petal', 64)}\n"
    f["kit/decor"] = give([f"{s}_{k}" for k in ("planter", "painting") for s in SEASONS])
    f["kit/armour"] = give([f"{s}_{p}" for s in SEASONS for p in PIECES])
    f["kit/wear"] = f"# /function {NS}:kit/wear {{season:\"spring\"}}\n" + "".join(f"$loot replace entity @s armor.{slot} loot {NS}:item/$(season)_{piece}\n" for piece, (slot, _, _) in PIECES.items())

    # HUD: boss bar with a drawn frame, action bar with drawn icons
    f["hud/show"] = f"tag @s add seasons.hud\nexecute unless score @s seasons.hud matches 1..4 run scoreboard players set @s seasons.hud 1\nfunction {NS}:hud/update\n"
    f["hud/hide"] = f"tag @s remove seasons.hud\n" + "".join(f"bossbar set {NS}:{s} players @a[tag=seasons.hud,scores={{seasons.hud={i}}}]\n" for i, s in enumerate(SEASONS, 1))
    f["hud/loop"] = "".join(f"execute store result bossbar {NS}:{s} value run time query daytime\n" for s in SEASONS) + f"execute as @a[tag=seasons.hud] run function {NS}:hud/line\nschedule function {NS}:hud/loop 1s replace\n"
    f["hud/update"] = "".join(f"bossbar set {NS}:{s} players @a[tag=seasons.hud,scores={{seasons.hud={i}}}]\n" for i, s in enumerate(SEASONS, 1)) + f"function {NS}:hud/line\n"
    icon = lambda n: {"text": GLYPH[f"icon_{n}"], "font": FONT, "color": "white", "shadow_color": 0}
    f["hud/line"] = "# Petals carried right now, shown with the drawn icon.\nexecute store result score @s seasons.petals run clear @s *[minecraft:custom_data~{seasons:{id:\"petal\"}}] 0\n" + "".join(
        f"execute if score @s seasons.hud matches {i} run title @s actionbar " + snbt([{"text": ""}, icon("petals"), {"text": " "}, {"score": {"name": "@s", "objective": "seasons.petals"}, "color": "#FFD968"}, {"text": "   "}, icon(s), {"text": " "},
                                                                                       {**say(f"hud.seasons.{s}.greeting", {"spring": "The gardens are open", "summer": "The tide is high", "autumn": "The forge is lit", "winter": "The sky is clear"}[s], {"spring": "Vườn đã mở cửa", "summer": "Triều đang lên", "autumn": "Lò rèn đỏ lửa", "winter": "Trời đêm trong vắt"}[s]), "color": COLOUR[s]}]) + "\n"
        for i, s in enumerate(SEASONS, 1))

    # lantern: the using_item trigger fires once per tick while the button is held
    f["hook/hold_lantern"] = f"""advancement revoke @s only {NS}:hook/hold_lantern
execute store result score #now seasons.last run time query gametime
scoreboard players operation #gap seasons.last = #now seasons.last
scoreboard players operation #gap seasons.last -= @s seasons.last
execute unless score #gap seasons.last matches 0..2 run scoreboard players set @s seasons.charge 0
scoreboard players operation @s seasons.last = #now seasons.last
scoreboard players add @s seasons.charge 1
execute if score @s seasons.charge matches 50 run function {NS}:lantern/turn
"""
    f["lantern/turn"] = "# The season in the hand decides which one comes next. \"=\" compares the component; \"~\" would only ask whether it exists.\n" + "".join(
        f'execute if items entity @s weapon.* *[minecraft:custom_model_data={{strings:["{s}"]}},minecraft:custom_data~{{seasons:{{id:"season_lantern"}}}}] run return run function {NS}:lantern/to_{n}\n' for s, n in zip(SEASONS, SEASONS[1:] + SEASONS[:1]))
    for i, s in enumerate(SEASONS, 1):
        f[f"lantern/to_{s}"] = "".join(f'execute if items entity @s {slot} *[minecraft:custom_data~{{seasons:{{id:"season_lantern"}}}}] run item modify entity @s {slot} {NS}:lantern_{s}\n' for slot in ("weapon.mainhand", "weapon.offhand")) + f"""scoreboard players set @s seasons.hud {i}
tag @s add seasons.hud
function {NS}:hud/update
advancement grant @s only {NS}:year/turn {s}
execute at @s anchored eyes run particle minecraft:{PARTICLE[s]} ^ ^0.2 ^1.5 1.6 1.0 1.6 0.05 90
execute at @s run playsound minecraft:block.amethyst_block.resonate player @a ~ ~ ~ 1 {(1.2, 1.5, 0.9, 0.7)[i - 1]}
"""

    # planters: a real barrier for collision, an item_display for the look, an interaction for the click
    f["hook/place_planter"] = f"advancement revoke @s only {NS}:hook/place_planter\nexecute as @e[type=minecraft:item_frame,tag=seasons.new_planter,distance=..8] at @s run function {NS}:planter/convert\n"
    f["planter/convert"] = "# Runs as and at the placed item frame. Only an upward-facing frame becomes a planter; others are given back.\n" + "".join(
        f"execute if entity @s[tag=seasons.planter.{s},nbt={{Facing:1b}}] align xyz positioned ~.5 ~ ~.5 run function {NS}:planter/build_{s}\nexecute if entity @s[tag=seasons.planter.{s}] unless entity @s[nbt={{Facing:1b}}] run loot spawn ~ ~ ~ loot {NS}:item/{s}_planter\n" for s in SEASONS) + "kill @s\n"
    for s in SEASONS:
        f[f"planter/build_{s}"] = f"""setblock ~ ~ ~ minecraft:barrier
{planter(s)}
playsound minecraft:block.decorated_pot.place block @a ~ ~ ~
execute as @p run advancement grant @s only {NS}:year/garden
"""
    f["hook/hit_planter"] = f"advancement revoke @s only {NS}:hook/hit_planter\nexecute as @e[type=minecraft:interaction,tag=seasons.planter,distance=..8] if data entity @s attack at @s run function {NS}:planter/pick_up\n"
    f["planter/pick_up"] = "# Runs as and at the interaction that was hit.\n" + "".join(f"execute if entity @s[tag=seasons.planter.{s}] run loot spawn ~ ~.4 ~ loot {NS}:item/{s}_planter\n" for s in SEASONS) + """execute positioned ~ ~.1 ~ align xyz positioned ~.5 ~.5 ~.5 run kill @e[type=minecraft:item_display,tag=seasons.planter,distance=..0.4]
execute if block ~ ~.1 ~ minecraft:barrier run setblock ~ ~.1 ~ minecraft:air
playsound minecraft:block.decorated_pot.break block @a ~ ~ ~
kill @s
"""
    f["menu/place"] = "# Puts the drawn menu here as a barrel. The background lives in the container name.\n" + barrel("~ ~ ~", "up")
    f.update(room())
    f.update(gallery())
    return {f"data/{NS}/function/{k}.mcfunction": v if v.startswith("#") else f"# Written by build.py.\n{v}" for k, v in f.items()}


def planter(season, extra=""):
    tags = f'["seasons.planter","seasons.planter.{season}"{extra}]'
    shown = {"id": "minecraft:item_frame", "count": 1, "components": {"minecraft:item_model": f"{NS}:{season}_planter"}}
    return (f"summon minecraft:item_display ~ ~.5 ~ {{Tags:{tags},item:{snbt(shown)},item_display:\"none\"}}\n"
            f"summon minecraft:interaction ~ ~-.01 ~ {{Tags:{tags},width:1.02f,height:1.02f,response:1b}}")


def barrel(pos, facing):
    names = " ".join(MENU).split()
    items = [{"Slot": i, **stack(n, 24 if n == "petal" else 1)} for i, n in enumerate(names)]
    return f"setblock {pos} minecraft:barrel[facing={facing}]{{CustomName:{snbt(menu_title())},Items:{snbt(items)}}}\n"


def hang(kind, x, y, z, body):
    """Frames and paintings want their absolute block_pos, or the server logs an error for each one.
    The game compares block_pos with Pos while it still reads the data, so both are written.
    A marker finds the position and a macro fills it in."""
    whole = body + ',Tags:["seasons.room"]'
    return (f"data modify storage {NS}:room hang set value {{kind:\"{kind}\",body:{snbt(whole)}}}\n"
            f"execute positioned ~{x} ~{y} ~{z} summon minecraft:marker run function {NS}:room/hang")


def room():
    """The show room. Everything is relative to the block the player stands in, looking north."""
    x0, x1, z0, z1 = -13, 13, -9, 9
    wall = {"spring": ("cherry_planks", "stripped_cherry_wood", "pink_petals[flower_amount=4]"), "summer": ("smooth_sandstone", "prismarine_bricks", "candle[candles=4,lit=true]"), "autumn": ("waxed_cut_copper", "dark_oak_planks", "leaf_litter[segment_amount=4]"), "winter": ("packed_ice", "polished_deepslate", "snow[layers=1]")}
    L = [f"# Builds the show room around you. Stand on open ground or in the air; {x1 - x0 + 1} x 9 x {z1 - z0 + 1} blocks are replaced.",
         f"fill ~{x0} ~-1 ~{z0} ~{x1} ~7 ~{z1} minecraft:air", f"fill ~{x0} ~-1 ~{z0} ~{x1} ~-1 ~{z1} minecraft:dark_oak_planks", f"fill ~{x0 + 1} ~-1 ~-3 ~{x1 - 1} ~-1 ~{z1 - 1} minecraft:birch_planks",
         f"fill ~-1 ~-1 ~-3 ~1 ~-1 ~{z1 - 1} minecraft:stripped_birch_wood"]
    centres = dict(zip(SEASONS, (-9, -3, 3, 9)))
    for s, cx in centres.items():
        main, dark, litter = wall[s]
        L += [f"fill ~{cx - 3} ~ ~{z0} ~{cx + 3} ~7 ~{z0} minecraft:{main}", f"fill ~{cx - 3} ~ ~{z0} ~{cx + 3} ~ ~{z0} minecraft:{dark}", f"fill ~{cx - 3} ~7 ~{z0} ~{cx + 3} ~7 ~{z0} minecraft:{dark}",
              f"fill ~{cx - 2} ~-1 ~{z0 + 1} ~{cx + 2} ~-1 ~-4 minecraft:{main}"]
        for dx, dz in ((-2, -8), (2, -8), (-2, -6), (2, -7), (-1, -6)):
            if s == "spring":                                         # petals need soil below them
                L.append(f"setblock ~{cx + dx} ~-1 ~{dz} minecraft:moss_block")
            L.append(f"setblock ~{cx + dx} ~ ~{dz} minecraft:{litter}")
        key = stack(f"{s}_key")
        L += [f"setblock ~{cx} ~ ~-5 minecraft:{dark}", f"setblock ~{cx - 2} ~ ~-4 minecraft:vault[facing=south]{{config:{{loot_table:\"{NS}:vault/{s}\",key_item:{snbt(key)},activation_range:4.0d,deactivation_range:4.5d}}}}"]
        gear = {slot: stack(f"{s}_{piece}") for piece, (slot, _, _) in PIECES.items()}
        gear["mainhand"] = stack({"spring": "spring_blade", "summer": "summer_trident", "autumn": "autumn_axe", "winter": "winter_spear"}[s])
        L.append(f'summon minecraft:mannequin ~{cx + .5} ~1 ~-4.5 {{Tags:["seasons.room"],Rotation:[0f,0f],immovable:true,hide_description:true,equipment:{snbt(gear)}}}')
        L.append(hang("painting", cx, 3, z0 + 1, f'variant:"{NS}:same_tree_{s}",facing:0b'))
        L.append(f"execute positioned ~{cx + 2.5} ~ ~-3.5 run function {NS}:planter/build_{s}")
        L.append(f"execute positioned ~{cx + 2.5} ~ ~-3.5 as @e[tag=seasons.planter,distance=..1.5] run tag @s add seasons.room")
    for x in (-12, -6, 0, 6, 12):
        L += [f"fill ~{x} ~ ~{z0 + 1} ~{x} ~6 ~{z0 + 1} minecraft:quartz_pillar", f"setblock ~{x} ~6 ~{z0 + 2} minecraft:lantern[hanging=true]", f"setblock ~{x} ~7 ~{z0 + 2} minecraft:dark_oak_planks"]
    # side walls with item frames
    pieces = lambda *seasons: [f"{s}_{p}" for s in seasons for p in PIECES]
    shelves = {x0: (5, x0 + 1, [(4, ["spring_blade", "", "summer_trident", "", "autumn_axe", "", "winter_spear", ""]), (2, [f"{s}_key" for s in SEASONS] + ["sakura_mochi", "citrus_ice", "maple_pie", "star_cocoa"])]),
               x1: (4, x1 - 1, [(4, ["season_lantern", "gardener_hat", "almanac", "petal"] + [f"{s}_planter" for s in SEASONS]), (3, pieces("spring", "summer")), (2, pieces("autumn", "winter"))])}
    for x, (facing, fx, rows) in shelves.items():
        L += [f"fill ~{x} ~ ~{z0} ~{x} ~5 ~{z1 - 1} minecraft:quartz_bricks", f"fill ~{x} ~ ~-3 ~{x} ~5 ~6 minecraft:dark_oak_planks", f"fill ~{x} ~1 ~-2 ~{x} ~4 ~5 minecraft:stripped_dark_oak_wood"]
        for row, names in rows:
            for i, n in enumerate(names):                                # read from left to right when facing the wall
                if n:
                    L.append(hang("glow_item_frame", fx, row, 5 - i if facing == 5 else -2 + i, f"Facing:{facing}b,Fixed:1b,Invisible:{int(row == 4 and facing == 5)}b,Item:{snbt(stack(n))}"))
        L += [f"setblock ~{x} ~6 ~{z} minecraft:lantern" for z in (-3, 6)]
    L += [barrel("~ ~ ~1", "up").strip(), "setblock ~-1 ~ ~1 minecraft:lantern", "setblock ~1 ~ ~1 minecraft:lantern",
          f"execute positioned ~.5 ~ ~7.5 as @p run function {NS}:hud/show", f"tellraw @s {snbt({**say('room.seasons.ready', 'The show room is ready. Open the barrel, try the vaults, take a planter.', 'Phòng trưng bày đã sẵn sàng. Mở thùng, thử hòm báu, mang về một chậu cây.'), 'color': COLOUR['spring']})}"]
    hanging = "# Runs as a fresh marker: stores its block position, then summons the frame or painting there.\n" + "".join(
        f"execute store result storage {NS}:room hang.{a} int 1 run data get entity @s Pos[{i}]\n" for i, a in enumerate("xyz")) + f"function {NS}:room/hang_at with storage {NS}:room hang\nkill @s\n"
    clear = [f"# Removes the show room. Run it from the same block as room/build.", f"kill @e[tag=seasons.room,distance=..40]", f"kill @e[type=minecraft:item,distance=..30]", f"fill ~{x0} ~-1 ~{z0} ~{x1} ~7 ~{z1} minecraft:air"]
    return {"room/hang": hanging, "room/hang_at": "# Macro: called only by room/hang.\n$summon minecraft:$(kind) $(x) $(y) $(z) {Pos:[$(x)d,$(y)d,$(z)d],block_pos:[I;$(x),$(y),$(z)],$(body)}\n",
            "room/build": "\n".join([L[0], f"execute align xyz run function {NS}:room/blocks"]) + "\n", "room/blocks": "\n".join(L[1:]) + "\n", "room/clear": "\n".join([clear[0], "execute align xyz run " + clear[1], *clear[2:]]) + "\n"}
