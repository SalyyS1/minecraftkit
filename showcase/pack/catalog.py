"""One table of every item. Recipes, loot tables, vaults, the menu, the room and the advancements all read it."""
import json

from art import SEASONS

COLOUR = {"spring": "#F29BB2", "summer": "#62D3B6", "autumn": "#F0934A", "winter": "#B6E0F6", None: "#FFD968"}
HOST = {"spring": ("Mira", "gardener", "người làm vườn"), "summer": ("Koa", "fisher", "ngư dân"), "autumn": ("Rowan", "smith", "thợ rèn"), "winter": ("Isolde", "astronomer", "nhà thiên văn")}
VI = {"spring": "Xuân", "summer": "Hạ", "autumn": "Thu", "winter": "Đông"}
EN = {s: s.capitalize() for s in SEASONS}
PIECES = {"helmet": ("head", "Helm", "Mũ giáp"), "chestplate": ("chest", "Chestplate", "Giáp ngực"), "leggings": ("legs", "Leggings", "Giáp chân"), "boots": ("feet", "Boots", "Ủng")}
ARMOUR_NAME = {"spring": ("Petalguard", "Cánh Hoa"), "summer": ("Tidescale", "Vảy Triều"), "autumn": ("Emberleaf", "Lá Than Hồng"), "winter": ("Starfrost", "Sương Sao")}

LANG = {"en_us": {}, "vi_vn": {}}
ITEMS = {}


def say(key, en, vi):
    """Register a translation and return the text component; the fallback is what players without the pack read."""
    LANG["en_us"][key], LANG["vi_vn"][key] = en, vi
    return {"translate": key, "fallback": en}


def item(name, base, season, en, vi, lore_en, lore_vi, **components):
    colour = COLOUR[season]
    rest = {
        "item_model": f"seasons:{name}",
        "item_name": {**say(f"item.seasons.{name}", en, vi), "color": colour},
        "lore": [{**say(f"item.seasons.{name}.lore", lore_en, lore_vi), "color": "#D9CBB8", "italic": False}],
        "custom_data": {"seasons": {"id": name, **({"kind": "planter"} if name.endswith("_planter") else {})}},
    }
    if season:
        rest["tooltip_style"] = f"seasons:{season}"
    rest.update(components)
    ITEMS[name] = {"id": f"minecraft:{base}", "components": {f"minecraft:{k}": v for k, v in rest.items()}}


item("spring_blade", "iron_sword", "spring", "Spring Blade", "Kiếm Xuân", "A single petal, sharpened by the wind.", "Một cánh hoa được gió mài sắc.", rarity="rare")
item("summer_trident", "iron_sword", "summer", "Summer Trident", "Đinh Ba Hạ", "It hums when the tide turns.", "Ngân lên mỗi khi thủy triều đổi hướng.", rarity="rare")
item("autumn_axe", "iron_axe", "autumn", "Autumn Axe", "Rìu Thu", "Cast from the last maple leaf of the year.", "Đúc từ chiếc lá phong cuối cùng của năm.", rarity="rare")
item("winter_spear", "iron_sword", "winter", "Winter Spear", "Thương Đông", "The tip never melts.", "Mũi thương không bao giờ tan.", rarity="rare", enchantments={"seasons:frostbite": 1}, enchantment_glint_override=False)

KEY_LORE = {"spring": ("Opens the vault under the cherry trees.", "Mở hòm báu dưới gốc anh đào."), "summer": ("Warm to the touch, even at night.", "Vẫn ấm tay cả khi đêm xuống."),
            "autumn": ("Smells of smoke and maple syrup.", "Thoang thoảng mùi khói và siro lá phong."), "winter": ("Leaves frost on your glove.", "Để lại sương giá trên găng tay.")}
for s in SEASONS:
    item(f"{s}_key", "tripwire_hook", s, f"{EN[s]} Key", f"Chìa Khóa {VI[s]}", *KEY_LORE[s], max_stack_size=16)

item("petal", "gold_nugget", None, "Petal", "Cánh Hoa", "Money of the Four Seasons.", "Đồng tiền của Bốn Mùa.", max_stack_size=99)


def food(name, base, season, en, vi, lore_en, lore_vi, hunger, saturation, effect, **extra):
    seconds = extra.pop("seconds", 1.2)
    item(name, base, season, en, vi, lore_en, lore_vi, food={"nutrition": hunger, "saturation": saturation, "can_always_eat": True},
         consumable={"consume_seconds": seconds, **extra, "on_consume_effects": [{"type": "minecraft:apply_effects", "effects": [{"id": f"minecraft:{effect[0]}", "duration": effect[1] * 20, "amplifier": 0, "show_icon": True}]}]})


food("sakura_mochi", "cookie", "spring", "Sakura Mochi", "Mochi Anh Đào", "Wrapped in a salted cherry leaf.", "Gói trong lá anh đào muối.", 5, 6.0, ("regeneration", 6))
food("citrus_ice", "cookie", "summer", "Citrus Ice", "Kem Cam Chanh", "Eat it before the sun does.", "Ăn nhanh kẻo nắng ăn mất.", 4, 3.0, ("speed", 30))
food("maple_pie", "cookie", "autumn", "Maple Pie", "Bánh Nướng Lá Phong", "Rowan bakes it on the forge.", "Rowan nướng bánh ngay trên lò rèn.", 8, 9.0, ("resistance", 20))
food("star_cocoa", "cookie", "winter", "Star Cocoa", "Ca Cao Ngôi Sao", "Two marshmallows, one constellation.", "Hai viên kẹo dẻo, một chòm sao.", 4, 6.0, ("night_vision", 60),
     animation="drink", sound="minecraft:entity.generic.drink", has_consume_particles=False, seconds=1.6)

item("gardener_hat", "leather_helmet", "spring", "Mira's Straw Hat", "Nón Rơm Của Mira", "Keeps the sun off and the petals on.", "Che được nắng, giữ được hoa.", equippable={"slot": "head", "equip_sound": "minecraft:item.armor.equip_leather"},
     attribute_modifiers=[{"type": "minecraft:armor", "id": "seasons:hat", "amount": 1.0, "operation": "add_value", "slot": "head"}])


def lantern(season):
    return {"minecraft:custom_model_data": {"strings": [season]}, "minecraft:tooltip_style": f"seasons:{season}"}


item("season_lantern", "stick", "spring", "Season Lantern", "Đèn Lồng Bốn Mùa", "Hold use to turn the year.", "Giữ chuột phải để chuyển mùa.", max_stack_size=1, rarity="epic", custom_model_data={"strings": ["spring"]},
     consumable={"consume_seconds": 3600, "animation": "none", "sound": "minecraft:block.amethyst_block.chime", "has_consume_particles": False}, use_effects={"speed_multiplier": 0.6, "can_sprint": False})
item("almanac", "clock", None, "Pocket Almanac", "Niên Lịch Bỏ Túi", "Shows the season of the land you stand on.", "Chỉ mùa của vùng đất bạn đang đứng.", max_stack_size=1)

for s in SEASONS:
    item(f"{s}_painting", "painting", s, f"The Same Tree: {EN[s]}", f"Vẫn Cây Ấy: {VI[s]}", "Hangs three blocks wide, four tall.", "Tranh rộng ba khối, cao bốn khối.", **{"painting/variant": f"seasons:same_tree_{s}"})
    item(f"{s}_planter", "item_frame", s, f"{EN[s]} Planter", f"Chậu Cây Mùa {VI[s]}", "Place it on the ground. Hit it to pick it up.", "Đặt xuống đất. Đánh vào để nhặt lại.",
         entity_data={"id": "minecraft:item_frame", "Tags": ["seasons.new_planter", f"seasons.planter.{s}"], "Invisible": True, "Invulnerable": True, "Silent": True})


def adopt(kit, effects):
    """Join the items made by pack_kit with the ones above. effects: {older weapon: effect name}, which gives those weapons a skill too."""
    for name, effect in effects.items():
        parts = ITEMS[name]["components"]
        season = name.split("_")[0]
        parts["minecraft:custom_data"]["seasons"].update(effect=effect, charge=f"{season}_charge", ticks=20)
        parts["minecraft:consumable"] = {"consume_seconds": 3600, "animation": "none", "sound": "minecraft:intentionally_empty", "has_consume_particles": False}
        parts["minecraft:use_effects"] = {"speed_multiplier": 0.6, "can_sprint": False}
        parts["minecraft:max_stack_size"] = 1
        kit.items[name] = ITEMS[name]
        kit.function(f"give/{name}", [f"give @s {argument(name)}"])
    ITEMS.update(kit.items)


def stack(name, count=1, **extra):
    """An item stack as it is written in block and entity data."""
    entry = ITEMS[name]
    return {"id": entry["id"], "count": count, "components": {**entry["components"], **{f"minecraft:{k}": v for k, v in extra.items()}}}


def argument(name, count=None):
    """An item stack as a command argument."""
    entry = ITEMS[name]
    body = ",".join(f"{k}={snbt(v)}" for k, v in entry["components"].items())
    return f"{entry['id']}[{body}]" + (f" {count}" if count else "")


def snbt(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
