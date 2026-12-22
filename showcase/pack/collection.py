"""The season collection: everything here is described for scripts/pack_kit.py, which draws it and writes both packs.

Almost everything is a name and a few colours. Only the four HUD pictures at the end are drawn by hand.
"""
import math

import art as _path  # noqa: F401  puts scripts/ on the import path
import pack_art as art
from catalog import ARMOUR_NAME, COLOUR, EN, PIECES, VI
from pack_kit import Kit

T = lambda en, vi: {"en_us": en, "vi_vn": vi}

# name: kind, ramp, accent, motif, options. Each weapon has its own effect.
EFFECTS = {
    "petal_arc": ("slash", "petal", "petal", "petal", dict(roll=-24, scale=1.15, sound="minecraft:entity.player.attack.sweep")),
    "fan_gale": ("spin", "petal", "leaf", "petal", dict(sound="minecraft:entity.breeze.wind_burst")),
    "bloom_ring": ("smash", "leaf", "petal", "petal", dict(ticks=2, sound="minecraft:block.cherry_leaves.break")),
    "thorn_shot": ("burst", "leaf", "petal", "petal", dict(sound="minecraft:entity.arrow.hit_player")),
    "rose_cut": ("slash", "petal", "leaf", "leaf", dict(roll=70, scale=1.1, seed=3, sound="minecraft:entity.player.attack.strong")),
    "spray_lunge": ("thrust", "teal", "snow", "drop", dict(sound="minecraft:entity.player.splash.high_speed")),
    "anchor_drop": ("smash", "teal", "snow", "drop", dict(scale=1.15, ticks=2, sound="minecraft:item.mace.smash_ground")),
    "tide_spout": ("column", "teal", "snow", "drop", dict(count=12, ticks=2, sound="minecraft:entity.dolphin.splash")),
    "coral_cross": ("cross", "coral", "sand", "spark", dict(sound="minecraft:entity.player.attack.crit")),
    "wave_arc": ("slash", "teal", "snow", "drop", dict(roll=12, scale=1.2, seed=5, sound="minecraft:entity.player.splash")),
    "harvest_moon": ("spin", "autumn", "gold", "leaf", dict(scale=1.05, sound="minecraft:entity.player.attack.sweep")),
    "ember_arc": ("slash", "autumn", "gold", "ember", dict(roll=-60, scale=1.3, seed=9, sound="minecraft:item.firecharge.use")),
    "forge_slam": ("smash", "autumn", "gold", "ember", dict(ticks=2, seed=11, sound="minecraft:block.anvil.land")),
    "hawk_shot": ("burst", "gold", "autumn", "leaf", dict(sound="minecraft:entity.arrow.hit_player")),
    "leaf_chop": ("slash", "gold", "autumn", "leaf", dict(roll=85, scale=1.1, seed=4, sound="minecraft:entity.player.attack.strong")),
    "glacier_arc": ("slash", "ice", "snow", "flake", dict(roll=35, scale=1.3, seed=2, sound="minecraft:block.glass.break")),
    "crescent_sweep": ("spin", "ice", "gold", "star", dict(scale=1.1, seed=6, sound="minecraft:entity.player.attack.sweep")),
    "polestar": ("column", "ice", "gold", "star", dict(count=12, ticks=2, sound="minecraft:block.beacon.activate")),
    "frost_burst": ("burst", "ice", "snow", "flake", dict(sound="minecraft:entity.player.hurt_freeze")),
    "icicle_lunge": ("thrust", "ice", "snow", "flake", dict(seed=8, sound="minecraft:entity.player.attack.strong")),
    **{f"{s}_circle": ("circle", ramp, accent, motif, dict(count=8, ticks=2, seconds=3, sound="minecraft:block.amethyst_block.resonate")) for s, ramp, accent, motif in (("spring", "petal", "leaf", "petal"), ("summer", "teal", "sand", "drop"), ("autumn", "autumn", "gold", "ember"), ("winter", "ice", "gold", "star"))},
    **{f"{s}_charge": ("gather", ramp, accent, motif, dict(count=12, seconds=1, scale=0.5)) for s, ramp, accent, motif in (("spring", "petal", "leaf", "petal"), ("summer", "teal", "snow", "drop"), ("autumn", "autumn", "gold", "ember"), ("winter", "ice", "snow", "flake"))},
}

# name: (season, kind, drawing options, glowing ramps, effect, names, lore)
WEAPONS = {
    "blossom_katana": ("spring", "katana", dict(blade="petal", metal="gold", grip="leaf", gem="petal"), ["petal"], "petal_arc", T("Blossom Katana", "Katana Hoa Rơi"), T("Draw it slowly. The petals are listening.", "Rút kiếm thật chậm. Hoa đang lắng nghe.")),
    "petal_fan": ("spring", "fan", dict(blade="petal", metal="leaf", grip="wood", gem="coral"), None, "fan_gale", T("Petal Fan", "Quạt Cánh Hoa"), T("One wave clears a garden path.", "Phẩy một cái, lối vườn sạch lá.")),
    "gardener_crook": ("spring", "staff", dict(style="crook", grip="wood", metal="leaf", blade="petal", gem="petal", emblem="blossom"), ["petal"], "bloom_ring", T("Gardener's Crook", "Gậy Người Làm Vườn"), T("Mira leans on it, and things grow.", "Mira tựa vào đâu, nơi ấy cây lên.")),
    "willow_bow": ("spring", "bow", dict(style="recurve", blade="leaf", grip="wood", metal="petal", gem="petal"), None, "thorn_shot", T("Willow Bow", "Cung Liễu"), T("Bends like a branch in the rain.", "Dẻo như cành liễu trong mưa.")),
    "surf_rapier": ("summer", "rapier", dict(blade="teal", metal="sand", grip="coral", gem="snow"), ["teal"], "spray_lunge", T("Surf Rapier", "Kiếm Sóng"), T("Thin as the line where sea meets sky.", "Mảnh như đường chân trời trên biển.")),
    "anchor_maul": ("summer", "anchor", dict(blade="teal", metal="gold", grip="coral", gem="coral", emblem="sun"), None, "anchor_drop", T("Anchor Maul", "Búa Mỏ Neo"), T("It held a ship. Now it holds a grudge.", "Từng giữ một con tàu, giờ giữ một mối thù.")),
    "tide_staff": ("summer", "staff", dict(style="ring", grip="sand", metal="gold", blade="teal", gem="snow", emblem="pearl"), ["snow", "teal"], "tide_spout", T("Tide Staff", "Trượng Thủy Triều"), T("The pearl knows when the water turns.", "Viên ngọc biết lúc nào nước đổi dòng.")),
    "coral_dagger": ("summer", "dagger", dict(style="wave", blade="coral", metal="sand", grip="teal", gem="gold"), ["coral"], "coral_cross", T("Coral Dagger", "Dao San Hô"), T("Two cuts before the ripple closes.", "Hai nhát trước khi gợn nước khép lại.")),
    "harvest_scythe": ("autumn", "scythe", dict(blade="autumn", metal="gold", grip="wood", gem="gold", emblem="leaf"), ["gold"], "harvest_moon", T("Harvest Scythe", "Lưỡi Hái Mùa Gặt"), T("The last field falls in one round.", "Một vòng quét, cánh đồng cuối ngả rạp.")),
    "ember_greatsword": ("autumn", "greatsword", dict(style="saw", blade="autumn", metal="ink", grip="wood", gem="gold", emblem="gem"), ["autumn"], "ember_arc", T("Ember Greatsword", "Đại Kiếm Tàn Lửa"), T("Rowan never let it cool.", "Rowan chưa từng để nó nguội.")),
    "copper_hammer": ("autumn", "hammer", dict(blade="autumn", metal="gold", grip="wood", gem="gold", emblem="sun"), None, "forge_slam", T("Forge Hammer", "Búa Lò Rèn"), T("Every dent in it is a finished sword.", "Mỗi vết lõm là một thanh kiếm đã rèn xong.")),
    "hunter_bow": ("autumn", "bow", dict(blade="autumn", grip="wood", metal="gold", gem="gold"), None, "hawk_shot", T("Hunter's Bow", "Cung Thợ Săn"), T("Strung with a hawk's patience.", "Căng bằng sự kiên nhẫn của chim ưng.")),
    "glacier_blade": ("winter", "greatsword", dict(style="crystal", blade="ice", metal="night", grip="night", gem="gold", emblem="flake", sweep=2.4), ["ice", "snow"], "glacier_arc", T("Glacier Blade", "Kiếm Sông Băng"), T("It moves an inch a year, or all at once.", "Mỗi năm nhích một gang, hoặc ập tới trong chớp mắt.")),
    "moon_glaive": ("winter", "glaive", dict(blade="ice", metal="gold", grip="night", gem="gold", emblem="moon"), ["ice", "gold"], "crescent_sweep", T("Moon Glaive", "Nguyệt Đao"), T("Hang it by the window on clear nights.", "Đêm quang mây, hãy treo nó bên cửa sổ.")),
    "polestar_staff": ("winter", "staff", dict(grip="night", metal="gold", blade="ice", gem="gold"), ["ice"], "polestar", T("Polestar Staff", "Trượng Sao Bắc Đẩu"), T("Isolde points it up to find the way down.", "Isolde chỉ nó lên trời để tìm lối xuống.")),
    "frost_wand": ("winter", "wand", dict(grip="night", metal="silver", blade="ice", gem="gold", emblem="star"), ["ice", "gold"], "frost_burst", T("Frost Wand", "Đũa Sương"), T("Keep away from soup.", "Đừng để gần bát canh.")),
}
FIRST_FOUR = {"spring_blade": "rose_cut", "summer_trident": "wave_arc", "autumn_axe": "leaf_chop", "winter_spear": "icicle_lunge"}      # the 3D weapons get effects too

ARMOUR = {"spring": dict(style="leaf", main="petal", trim="leaf", gem="gold", helmet="wreath", wings="petal", glow="gold"), "summer": dict(style="scale", main="teal", trim="sand", gem="coral", helmet="finned", wings="fin", glow="snow"),
          "autumn": dict(style="plate", main="autumn", trim="gold", gem="coral", helmet="antlers", wings="leaf", glow="gold"), "winter": dict(style="cloth", main="night", trim="ice", gem="gold", helmet="star", wings="crystal", glow="ice")}

ANIMATED = {
    "spring_flask": ("flask", dict(ramp="petal", cap="leaf"), "spring", T("Flask of Spring", "Bình Mùa Xuân"), T("Tastes like the first warm day.", "Vị như ngày ấm đầu tiên.")),
    "summer_flask": ("flask", dict(ramp="teal", cap="sand"), "summer", T("Flask of Summer", "Bình Mùa Hạ"), T("Still salty at the rim.", "Miệng bình còn vương vị mặn.")),
    "autumn_flask": ("flask", dict(ramp="autumn", cap="gold"), "autumn", T("Flask of Autumn", "Bình Mùa Thu"), T("Warm cider, sort of.", "Rượu táo ấm, đại khái vậy.")),
    "winter_flask": ("flask", dict(ramp="ice", cap="silver"), "winter", T("Flask of Winter", "Bình Mùa Đông"), T("Do not lick the glass.", "Đừng liếm vào thành bình.")),
    "bloom_heart": ("heart", dict(ramp="petal"), "spring", T("Bloom Heart", "Trái Tim Hoa"), T("It beats twice, then waits for you.", "Đập hai nhịp rồi đợi bạn.")),
    "tide_orb": ("orb", dict(ramp="teal", cap="sand"), "summer", T("Tide Orb", "Cầu Thủy Triều"), T("The current inside never rests.", "Dòng nước bên trong không bao giờ ngủ.")),
    "firefly_jar": ("firefly_jar", {}, "summer", T("Firefly Jar", "Lọ Đom Đóm"), T("Let them out before dawn.", "Nhớ thả chúng trước bình minh.")),
    "ember_jar": ("flame_jar", {}, "autumn", T("Ember Jar", "Lọ Tàn Lửa"), T("A piece of Rowan's forge to take home.", "Mang một chút lò rèn của Rowan về nhà.")),
    "phoenix_quill": ("feather", {}, "autumn", T("Phoenix Quill", "Lông Phượng Hoàng"), T("Writes in smoke.", "Viết bằng khói.")),
    "snow_globe": ("globe", {}, "winter", T("Snow Globe", "Cầu Tuyết"), T("Somebody very small lives in there.", "Có ai đó tí hon đang sống trong này.")),
    "star_tome": ("tome", dict(ramp="night", cap="gold", accent="ice"), "winter", T("Star Tome", "Sách Sao"), T("The rune breathes while you read.", "Cổ tự thở theo nhịp bạn đọc.")),
    "frost_gem": ("gem", dict(ramp="ice"), "winter", T("Frost Gem", "Ngọc Sương"), T("Cut from the first frost.", "Cắt ra từ đợt sương đầu mùa.")),
    "season_hourglass": ("hourglass", {}, None, T("Season Hourglass", "Đồng Hồ Cát Bốn Mùa"), T("Three months, very fast.", "Ba tháng trôi trong chớp mắt.")),
    "way_compass": ("compass", dict(ramp="night", cap="gold"), None, T("Homeward Compass", "La Bàn Hồi Hương"), T("Points to the world spawn.", "Chỉ về điểm hồi sinh của thế giới.")),
    "sky_dial": ("sundial", {}, None, T("Sky Dial", "Đĩa Trời"), T("Shows the sun and the moon where they are now.", "Cho biết mặt trời, mặt trăng đang ở đâu.")),
    "season_crate": ("crate", dict(accent="gold"), None, T("Season Crate", "Rương Bốn Mùa"), T("Hold use to lift the lid.", "Giữ chuột phải để mở nắp.")),
}
SKILLS = [("skill_bloom", "petal", "blossom", "spring"), ("skill_growth", "leaf", "plus", "spring"), ("skill_tide", "teal", "drop", "summer"), ("skill_sun", "coral", "sun", "summer"), ("skill_ember", "autumn", "leaf", "autumn"), ("skill_guard", "wood", "shield", "autumn"),
          ("skill_frost", "ice", "flake", "winter"), ("skill_star", "night", "star", "winter"), ("skill_blade", "blood", "sword", None), ("skill_haste", "gold", "bolt", None), ("skill_locked", "ink", "lock", None)]
SKILL_NAMES = {"skill_bloom": T("Bloom", "Nở Hoa"), "skill_growth": T("Growth", "Sinh Trưởng"), "skill_tide": T("Tidecall", "Gọi Triều"), "skill_sun": T("High Noon", "Chính Ngọ"), "skill_ember": T("Emberleaf", "Lá Than"), "skill_guard": T("Oakguard", "Khiên Sồi"), "skill_frost": T("First Frost", "Sương Đầu"),
               "skill_star": T("Starfall", "Sao Rơi"), "skill_blade": T("Swift Cut", "Nhát Chém"), "skill_haste": T("Quickstep", "Bước Nhanh"), "skill_locked": T("Locked", "Chưa Mở")}


def slots(*pairs):
    """{"slot": item} from (row, column, item) or (row, column, item, count)."""
    return {str(r * 9 + c): (what[0] if len(what) == 1 else list(what)) for r, c, *what in pairs}


def build() -> Kit:
    kit = Kit("seasons", "Four Seasons Pack for 1.21.11", fonts=("menus", "status"))
    for name, (kind, ramp, accent, motif, more) in EFFECTS.items():
        kit.effect(name, kind, ramp, accent, motif, **more)
    for name, (season, kind, look, glow, effect, title, lore) in WEAPONS.items():
        kit.weapon(name, kind, glow=glow, effect=effect, charge=None if kind == "bow" else f"{season}_charge", title=title, lore=lore, tooltip=season, colour=COLOUR[season], rarity="rare", **look)
    for season, look in ARMOUR.items():
        sound = {"spring": "leather", "summer": "turtle", "autumn": "copper", "winter": "diamond"}[season]
        name = ARMOUR_NAME[season]
        kit.armour(season, tooltip=season, colour=COLOUR[season], names={p: T(f"{name[0]} {en}", f"{vi} {name[1]}") for p, (_, en, vi) in PIECES.items()}, equip_sound=f"minecraft:item.armor.equip_{sound}",
                   lore=T(f"Part of the {EN[season].lower()} set.", f"Một phần của bộ giáp mùa {VI[season].lower()}."), extra={"boots": {"enchantments": {"seasons:petal_step": 1}, "enchantment_glint_override": False}} if season == "spring" else None, **look)
    for name, (drawing, colours, season, title, lore) in ANIMATED.items():
        more = {"tooltip": season, "colour": COLOUR[season]} if season else {"tooltip": "almanac", "colour": "#FFD968"}
        kit.animated(name, draw=drawing, colours=colours, title=title, lore=lore, **more)
    kit.cooldown_item("frost_bell", draw="bell", colours=dict(ramp="ice", cap="night", accent="gold"), effect="winter_circle", seconds=6, sound="minecraft:block.bell.use", title=T("Frost Bell", "Chuông Sương"), lore=T("Ring it, then wait for the echo.", "Rung lên rồi chờ tiếng vọng."), tooltip="winter", colour=COLOUR["winter"])
    kit.cooldown_item("sun_bell", draw="bell", colours=dict(ramp="gold", cap="coral", accent="coral"), effect="summer_circle", seconds=6, sound="minecraft:block.bell.use", title=T("Noon Bell", "Chuông Trưa"), lore=T("Loud enough for the whole beach.", "Vang khắp cả bãi biển."), tooltip="summer", colour=COLOUR["summer"])
    kit.animated("lucky_petal", image="coin", make="spin", title=T("Lucky Petal", "Cánh Hoa May Mắn"), lore=T("Heads, tails, or spring.", "Sấp, ngửa, hay mùa xuân."), tooltip="almanac", colour="#FFD968")
    kit.tooltip("almanac", "neutral")
    for name, ramp, sign, season in SKILLS:
        kit.item(name, draw="rune", colours=dict(ramp=ramp, cap="ink" if name == "skill_locked" else "gold", accent=sign), title=SKILL_NAMES[name], tooltip=season or "almanac", colour=COLOUR.get(season, "#FFD968" if name != "skill_locked" else "#A79BAC"))
    kit.item("quest_scroll", draw="scroll", title=T("Quest: Four Petals", "Nhiệm Vụ: Bốn Cánh Hoa"), lore=T("Bring one petal from every season.", "Mang về mỗi mùa một cánh hoa."), tooltip="almanac", colour="#FFD968")
    buttons(kit), menus(kit), hud(kit)
    return kit


def buttons(kit):
    for name, text, vi, sign, width, look, ramp in (("prev", "", "Trang Trước", "left", 1, "spring", None), ("next", "", "Trang Sau", "right", 1, "spring", None), ("sell", "Sell", "Bán", "coin", 3, "spring", "leaf"), ("deposit", "Deposit", "Gửi", None, 3, "summer", "leaf"), ("withdraw", "Withdraw", "Rút", None, 3, "summer", "coral"),
                                                   ("forge", "Forge", "Rèn", "anvil", 3, "autumn", "autumn"), ("spin", "Open", "Mở", "star", 3, "summer", "coral"), ("claim", "Claim", "Nhận", "check", 3, "autumn", "leaf"), ("reset", "", "Đặt Lại", "cross", 1, "winter", "blood"), ("close", "", "Đóng", "cross", 1, "neutral", "blood")):
        kit.button(name, text, sign, width, look, ramp, title=T(text or name.capitalize(), vi), tooltip={"neutral": "almanac"}.get(look, look))


def menus(kit):
    b = lambda n: f"button/{n}"
    goods = ["spring_flask", "summer_flask", "autumn_flask", "winter_flask", "firefly_jar", "ember_jar", "snow_globe", "bloom_heart", "tide_orb", "phoenix_quill", "star_tome", "frost_gem", "season_hourglass", "way_compass", "sky_dial", "season_crate", "frost_bell", "sun_bell"]
    kit.menu("shop", 6, T("Petal Market", "Chợ Cánh Hoa"), "spring", widgets=[{"slots": [0, 0, 1, 4], "state": "accent"}, {"panel": [27, 15, 146, 76], "body": "deep"}, {"slots": [2, 0, 6, 4]}, {"icon": "petals", "x": 156, "y": 24}, {"icon": "petals", "x": 156, "y": 42, "ramps": ["teal"]}, {"icon": "petals", "x": 156, "y": 60, "ramps": ["gold"]}, {"icon": "petals", "x": 156, "y": 78, "ramps": ["ice"]}, {"line": [8, 98, 160]}, {"slots": [0, 5], "state": "accent"}, {"slots": [3, 5, 3, 1]}, {"slots": [8, 5], "state": "accent"}], slots="none",
             items=slots((0, 0, "spring_flask"), (1, 0, "blossom_katana"), (2, 0, "spring_chestplate"), (3, 0, "season_crate"), *[(i // 6, 2 + i % 6, n) for i, n in enumerate(goods)], (5, 0, b("prev")), (5, 3, b("sell")), (5, 8, b("next"))))
    tree = {(4, 5): "skill_blade", (2, 4): "skill_haste", (6, 4): "skill_guard", (2, 2): "skill_bloom", (0, 1): "skill_growth", (4, 3): "skill_ember", (6, 2): "skill_tide", (8, 1): "skill_locked", (4, 1): "skill_frost", (2, 0): "skill_locked", (6, 0): "skill_locked"}
    links = [((4, 5), (2, 4), 1), ((4, 5), (6, 4), 1), ((4, 5), (4, 3), 1), ((2, 4), (2, 2), 1), ((6, 4), (6, 2), 1), ((2, 2), (0, 1), 1), ((2, 2), (2, 0), 0), ((6, 2), (8, 1), 0), ((6, 2), (6, 0), 0), ((4, 3), (4, 1), 1)]
    kit.menu("skills", 6, T("Star Map", "Bản Đồ Sao"), "winter", "deep", slots="none", widgets=[*[{"link": [a, z], "on": bool(on)} for a, z, on in links], *[{"slots": [c, r], "state": "locked" if n == "skill_locked" else "chosen"} for (c, r), n in tree.items()], {"icon": "star", "x": 12, "y": 111}, {"label": "7", "x": 24, "y": 112, "ramp": "gold"}, {"slots": [8, 5], "state": "accent"}],
             items=slots(*[(r, c, n) for (c, r), n in tree.items()], (5, 8, b("reset"))))
    kit.menu("quests", 6, T("Quest Log", "Nhật Ký Nhiệm Vụ"), "autumn", slots="none", widgets=[{"slots": [0, 0, 2, 6]}, {"panel": [47, 15, 124, 74], "body": "page"}, {"slots": [3, 0], "state": "accent"}, {"line": [84, 27, 78]}, *[w for i, (sign, fill, ramp) in enumerate((("blossom", 1, "petal"), ("sun", 0.6, "teal"), ("leaf", 0.35, "autumn"), ("flake", 0.1, "ice"))) for w in ({"icon": sign, "x": 58, "y": 38 + 12 * i}, {"bar": [72, 39 + 12 * i, 78, 7], "fill": fill, "ramp": ramp}, {"icon": "check" if fill == 1 else "clock", "x": 154, "y": 38 + 12 * i})], {"slots": [3, 4, 5, 1], "state": "accent"}, {"slots": [5, 5, 3, 1]}],
             items=slots(*[(r, c, "quest_scroll") for r, c in ((0, 0), (0, 1), (1, 0), (1, 1), (2, 0))], (0, 3, "quest_scroll"), (4, 3, "lucky_petal", 12), (4, 4, "autumn_flask"), (4, 5, "ember_jar"), (5, 5, b("claim"))))
    kit.menu("forge", 3, T("Rowan's Forge", "Lò Rèn Của Rowan"), "autumn", "deep", slots="none", widgets=[{"slots": [1, 0], "state": "accent"}, {"slots": [1, 2], "state": "accent"}, {"slots": [3, 1], "state": "accent"}, {"link": [[1, 0], [3, 0]], "on": True}, {"link": [[1, 2], [3, 2]], "on": True}, {"link": [[3, 0], [3, 2]], "on": True}, {"slots": [1, 0], "state": "accent"}, {"slots": [1, 2], "state": "accent"}, {"slots": [3, 1], "state": "accent"}, {"bar": [82, 40, 40, 8], "fill": 0.65, "ramp": "gold"}, {"icon": "anvil", "x": 97, "y": 26}, {"slots": [7, 1], "state": "chosen"}, {"slots": [6, 2, 3, 1]}],
             items=slots((0, 1, "ember_jar"), (2, 1, "phoenix_quill"), (1, 3, "frost_gem"), (1, 7, "ember_greatsword"), (2, 6, b("forge"))))
    kit.menu("bank", 6, T("Harbour Bank", "Ngân Hàng Bến Cảng"), "summer", slots="none", widgets=[{"slots": [0, 0, 9, 4]}, {"panel": [7, 91, 162, 14], "body": "deep"}, {"icon": "petals", "x": 14, "y": 94}, {"bar": [28, 94, 132, 8], "fill": 0.72, "ramp": "petal", "ticks": 4}, {"slots": [0, 5, 3, 1]}, {"slots": [4, 5], "state": "accent"}, {"slots": [6, 5, 3, 1]}],
             items=slots(*[(i // 9, i % 9, n) for i, n in enumerate(["surf_rapier", "anchor_maul", "tide_staff", "coral_dagger", "summer_helmet", "summer_chestplate", "summer_leggings", "summer_boots", "tide_orb", "summer_flask", "firefly_jar"])], (5, 0, b("deposit")), (5, 4, "lucky_petal", 64), (5, 6, b("withdraw"))))
    kit.menu("crate", 3, T("Season Crate", "Rương Bốn Mùa"), "summer", "deep", slots="none", widgets=[{"slots": [0, 1, 9, 1], "state": "accent"}, {"slots": [4, 1], "state": "chosen"}, {"icon": "star", "x": 84, "y": 21}, {"slots": [3, 2, 3, 1]}, *[{"icon": n, "x": x, "y": 21} for n, x in (("blossom", 12), ("sun", 40), ("leaf", 128), ("flake", 156))]],
             items=slots(*[(1, i, n) for i, n in enumerate(["spring_flask", "petal_fan", "frost_gem", "harvest_scythe", "glacier_blade", "tide_orb", "ember_jar", "star_tome", "moon_glaive"])], (2, 3, b("spin"))))
    kit.menu("pass", 6, T("Year Pass", "Thẻ Mùa"), "neutral", "deep", slots="none", widgets=[{"slots": [0, 0, 9, 1]}, {"slots": [0, 0, 5, 1], "state": "chosen"}, {"bar": [7, 40, 162, 9], "fill": 0.55, "ramp": "gold", "ticks": 9}, {"slots": [0, 2, 9, 1], "state": "accent"}, {"line": [8, 76, 160]}, {"icon": "crown", "x": 12, "y": 84}, {"bar": [28, 84, 138, 8], "fill": 0.3, "ramp": "violet"}, *[{"icon": n, "x": x, "y": 98} for n, x in (("blossom", 30), ("sun", 66), ("leaf", 102), ("flake", 138))], {"slots": [8, 5], "state": "accent"}],
             items=slots(*[(0, i, n) for i, n in enumerate(["lucky_petal", "spring_flask", "firefly_jar", "sun_bell", "summer_flask", "ember_jar", "autumn_flask", "snow_globe", "winter_flask"])], *[(2, i, n) for i, n in enumerate(["bloom_heart", "blossom_katana", "spring_helmet", "tide_staff", "summer_chestplate", "harvest_scythe", "autumn_helmet", "moon_glaive", "winter_chestplate"])], (5, 8, b("close"))))


def hud(kit):
    """Bottom: health, stamina, mana. Top: compass and quest line. These are placed from the middle of the screen and need no shader.
    The companions, the region map and the petals sit in the corners; for those pack_kit adds the files of core_shader_kit.py."""
    friends = [("mira", "Mira", "blossom", "petal"), ("koa", "Koa", "sun", "teal"), ("rowan", "Rowan", "leaf", "autumn")]
    parts = [
        {"id": "health", "gauge": [82, 9], "icon": "heart", "ramp": "blood", "x": -92, "bottom": 52, "source": "health", "ticks": 4},
        {"id": "stamina", "gauge": [82, 9], "icon": "bolt", "ramp": "leaf", "mirror": True, "x": 1, "bottom": 52, "source": "food", "ticks": 4},
        {"id": "mana", "gauge": [130, 7], "icon": "drop", "ramp": "ice", "x": -70, "bottom": 63, "source": "score:seasons.mana", "max": 100},
        {"id": "compass", "compass": 132, "x": -66, "top": 3, "source": "yaw"},
        {"id": "quest_back", "picture": quest_plate(), "x": -66, "top": 21},
        {"id": "quest", "gauge": [92, 6], "ramp": "petal", "x": -32, "top": 27, "source": "score:seasons.quest", "max": 4, "steps": 4},
        {"id": "quest_count", "number": 1, "x": -45, "top": 26, "source": "score:seasons.quest"},
        {"id": "purse", "picture": purse_plate(), "corner": "bottom_right"},
        {"id": "petals", "number": 4, "corner": "bottom_right", "offset": [-6, -5], "source": "score:seasons.petals", "ramp": "gold"},
        {"id": "map", "picture": region_map(), "corner": "top_right"},
        {"id": "arrow", "picture": arrows(), "wrap": True, "corner": "top_right", "offset": [-27, 27], "source": "yaw"}]
    for i, (name, shown, sign, ramp) in enumerate(friends):
        parts += [{"id": f"{name}_plate", "picture": companion(shown, sign), "corner": "top_left", "offset": [0, 26 * i]},
                  {"id": name, "gauge": [58, 6], "ramp": ramp, "steps": 20, "corner": "top_left", "offset": [24, 13 + 26 * i], "source": f"score:seasons.{name}", "max": 20}]
    kit.hud(folder="status", theme="neutral", every=4, parts=parts, on_show=["function seasons:hud/hide"],
            on_draw=["# Petals carried right now.", 'execute store result score @s seasons.petals run clear @s *[minecraft:custom_data~{seasons:{id:"petal"}}] 0'])


def quest_plate():
    """A small dark plate with a quest mark; the bar and the count are drawn on top of it."""
    s = art.panel(132, 18, "neutral", "deep", studs=False, border=4)
    return s.paste(art.Sprite(11, 11).paste(art.icon("quest"), 1, 1).outline("ink"), 7, 4)


def purse_plate():
    s = art.panel(50, 18, "spring", "deep", studs=False, border=4)
    return s.paste(art.Sprite(11, 11).paste(art.icon("petals"), 1, 1).outline("ink"), 7, 4)


def companion(name, sign):
    """Round portrait with the season sign, name plate beside it."""
    s = art.Sprite(88, 24)
    s.paste(art.panel(68, 21, "neutral", "deep", studs=False, border=3), 18, 1)
    for x in range(24):
        for y in range(24):
            d = math.hypot(x - 11.5, y - 11.5)
            if d <= 11.6:
                s.set(x, y, *(("ink", 0) if d > 10.6 else ("gold", 4 if x + y < 22 else 2) if d > 9 else ("ink", 1) if d > 8 else ("night", 2 if y < 12 else 1)))
    s.paste(art.Sprite(11, 11).paste(art.icon(sign), 1, 1).outline("ink"), 7, 7)
    return art.write(s, 27, 4, name, "paper", 5, ("ink", 0))


def region_map():
    """The island of the region as a picture. The arrow on it shows where the player looks; it does not track the position."""
    s = art.Sprite(66, 66)
    noise = lambda a: 1 + 0.16 * math.sin(3 * a + 1) + 0.1 * math.sin(5 * a + 2.2) + 0.05 * math.sin(11 * a)
    for x in range(4, 62):
        for y in range(4, 62):
            dx, dy = x - 33, y - 33
            d = math.hypot(dx, dy) / noise(math.atan2(dy, dx))
            ripple = (x + 2 * (y % 3)) % 9 == 0 and y % 3 == 0
            s.set(x, y, *(("leaf", 3 if (x * 7 + y * 3) % 11 else 4) if d < 18 else ("sand", 3) if d < 20.5 else ("teal", 3) if d < 22.5 else ("teal", 2 + ripple)))
    for i in range(12, 52):                                            # a path through the middle and a pond
        y = 33 + round(3 * math.sin(i / 5))
        if s.px[i, y][0] == "leaf":
            s.set(i, y, "sand", 2)
    for x, y in ((24, 24), (28, 21), (21, 29), (42, 42), (38, 45), (45, 38), (40, 24)):
        s.text([".45.", "4433", "3322", ".vu."], x - 2, y - 2, ["petal", "leaf", "gold", "wood"])
    for x in range(26, 33):
        for y in range(42, 47):
            if math.hypot((x - 29) / 1.4, y - 44) < 2.4:
                s.set(x, y, "teal", 4)
    s.text(["..1..", ".121.", "12321", ".5a5.", ".5a5."], 35, 14, ["autumn", "ink"])
    s.paste(art.panel(66, 66, "neutral", "none"), 0, 0)
    return s


def arrows():
    """A heading arrow in 16 directions. Yaw 0 looks south, and the map has north at the top."""
    out = []
    for i in range(16):
        s, a = art.Sprite(13, 13), math.radians(i * 22.5 + 180)
        for x in range(13):
            for y in range(13):
                dx, dy = x - 6, y - 6
                along, side = dx * math.sin(a) - dy * math.cos(a), dx * math.cos(a) + dy * math.sin(a)
                if -4 <= along <= 5 and abs(side) <= (5 - along) * 0.42 and not (along < -1.5 and abs(side) < (-1.5 - along) * 0.9):
                    s.set(x, y, "blood", 5 if side < 0 else 3)
        out.append(s.outline("snow", 5))
    return out
