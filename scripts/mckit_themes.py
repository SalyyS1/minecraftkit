"""Theme table of mckit.py: what a word like "jungle temple" means for items, dialogs, effects and maps.

resolve("jungle temple") -> (theme for mckit.json, preset). The theme is what the project stores and every kit receives;
the preset only fills the starter files, so nothing here limits a project later. Names come from the kits:
colours and bases from pack_art, frame styles from dialog_styles, house and tree names from map_details and map_carve.
"""
from __future__ import annotations

import re
import unicodedata

COLOURS = ("frame", "deep", "accent", "page", "glow")                 # frame metal, dark body, buttons and gems, reading surface, light


def _p(words, base, style, emblem, colours, arms, armour, fx, trinket, npc, land, screen, title):
    return dict(words=words.split(), base=base, style=style, emblem=emblem, colours=dict(zip(COLOURS, colours.split())), arms=arms, armour=armour, fx=fx, trinket=trinket, npc=npc, land=land, screen=screen, title=title)


def _land(house, second, tree, landmark, biome, top, soil, rock, floor, path, trim, glow, wool, goods, tint, lamp="arm", sky="#BED4E8"):
    return dict(house=house, second=second, tree=tree, landmark=landmark, biome=biome, top=top, soil=soil, rock=rock, floor=floor, path=path, trim=trim, glow=glow, wool=wool, goods=goods, tint=tint, lamp=lamp, sky=sky)


# arms: two of (id, kind, options, English, Vietnamese). armour: (id, cloth or metal style, helmet, back, English, Vietnamese).
# fx: (first weapon's effect, second weapon's effect, motif, charge effect). screen: (overlay, title letters effect, sky of a boss fight).
PRESETS = {
    "spring": _p("spring blossom flower garden meadow fairy xuân hoa vườn", "spring", "fantasy", "blossom", "petal leaf petal paper leaf",
        (("petal_fan", "fan", {}, "Petal Fan", "Quạt Cánh Hoa"), ("bloom_staff", "staff", {"style": "ring"}, "Bloom Staff", "Trượng Khai Hoa")),
        ("bloom", "leaf", "wreath", "petal", "Bloom", "Khai Hoa"), ("slash", "circle", "petal", "gather"), ("firefly_jar", "Firefly Jar", "Lọ Đom Đóm"),
        ("Mira", dict(kind="elf", hair={"style": "long", "color": "chestnut"}, headwear="flower_crown", clothes={"style": "tunic", "color": "leaf", "trim": "petal"}, background="garden", lashes=True),
         "Careful, the bees are working. Pick a path, and I will pick you a flower.", "Đi khẽ thôi, đàn ong đang làm việc. Bạn chọn đường đi, tôi chọn hoa tặng bạn."),
        _land("garden", "sakura", "cherry", "tree", "cherry_grove", "grass_block", "dirt", ("stone", "andesite", "calcite"), ("stone_bricks", "calcite"), ("cobblestone", "andesite"), "stone_brick", "pink", ("pink", "white"), "flowers", {"grass": "#A7CE72", "leaf": "#7FB069"}),
        ("wipe", "wave", "golden_hour"), ("Spring Garden", "Vườn Xuân")),
    "summer": _p("summer beach tropical island ocean sea coral hè biển đảo", "summer", "fantasy", "sun", "sand teal coral paper teal",
        (("tide_trident", "trident", {}, "Tide Trident", "Đinh Ba Thủy Triều"), ("coral_blade", "scimitar", {}, "Coral Blade", "Đao San Hô")),
        ("tide", "scale", "finned", "fin", "Tide", "Thủy Triều"), ("lance", "slash", "drop", "gather"), ("orb", "Tide Pearl", "Ngọc Thủy Triều"),
        ("Koa", dict(skin="tan", hair={"style": "short", "color": "brown"}, headwear="straw_hat", clothes={"style": "plain", "color": "teal", "trim": "sand"}, background="sea"),
         "The tide is coming in. If you want to see the reef today, now is the time.", "Nước đang lên rồi. Muốn ngắm rạn san hô hôm nay thì đi ngay kẻo lỡ."),
        _land("harbour", "reed", "palm", "tower", "beach", "grass_block", "sand", ("sandstone", "stone", "andesite"), ("smooth_sandstone", "cut_sandstone"), ("sandstone", "birch_planks"), "smooth_sandstone", "cyan", ("cyan", "white"), "fish", {"grass": "#8CC85A", "leaf": "#6FB050"}),
        ("wipe", "wave", "golden_hour"), ("Summer Isle", "Đảo Mùa Hạ")),
    "autumn": _p("autumn fall harvest maple pumpkin halloween thu", "autumn", "fantasy", "leaf", "gold autumn autumn paper gold",
        (("harvest_scythe", "scythe", {}, "Harvest Scythe", "Lưỡi Hái Mùa Gặt"), ("maple_bow", "bow", {"style": "longbow"}, "Maple Bow", "Cung Gỗ Phong")),
        ("maple", "leaf", "antlers", "leaf", "Maple", "Lá Phong"), ("slash", "burst", "leaf", "gather"), ("lamp", "Harvest Lamp", "Đèn Mùa Gặt"),
        ("Rowan", dict(kind="dwarf", skin="fair", hair={"style": "wild", "color": "ginger"}, beard="full", clothes={"style": "apron", "color": "wood", "trim": "autumn"}, background="forge"),
         "The forge is warm and the cider is warmer. What shall we make before the frost?", "Lò rèn đang ấm, rượu táo còn ấm hơn. Trước khi sương xuống, ta làm gì nào?"),
        _land("harvest", "farm", "maple", "tree", "savanna", "grass_block", "dirt", ("stone", "granite", "andesite"), ("stone_bricks", "polished_granite"), ("cobblestone", "coarse_dirt"), "stone_brick", "orange", ("orange", "yellow"), "harvest", {"grass": "#C9A24A", "leaf": "#D9662B"}),
        ("wipe", "shine", "ember"), ("Harvest Hollow", "Thung Lũng Mùa Gặt")),
    "winter": _p("winter ice icy snow snowy frost frozen glacier christmas đông băng tuyết", "winter", "fantasy", "flake", "ice night ice paper ice",
        (("frostfang", "greatsword", {"style": "crystal"}, "Frostfang", "Nanh Băng"), ("aurora_wand", "wand", {}, "Aurora Wand", "Đũa Cực Quang")),
        ("frost", "scale", "horned", "crystal", "Frost", "Sương Giá"), ("slash", "circle", "flake", "gather"), ("globe", "Snow Globe", "Quả Cầu Tuyết"),
        ("Isolde", dict(skin="pale", hair={"style": "long", "color": "white"}, clothes={"style": "coat", "color": "night", "trim": "ice"}, background="night", lashes=True),
         "Come closer to the fire. The sky is clear tonight, and the stars have news.", "Lại gần lửa đi. Đêm nay trời quang, và những vì sao có tin cho bạn."),
        _land("nordic", "night", "fir", "tower", "snowy_plains", "snow_block", "dirt", ("stone", "andesite", "calcite"), ("deepslate_tiles", "polished_andesite"), ("cobblestone", "gravel"), "deepslate_brick", "light_blue", ("light_blue", "white"), "gifts", {"grass": "#9FC0B0", "leaf": "#5E8C7A"}),
        ("freeze", "frost", "aurora"), ("Winter Watch", "Đài Quan Sát Mùa Đông")),
    "desert": _p("desert sand oasis egypt pharaoh arabian dune sa mạc cát", "desert", "fantasy", "sun", "brass wood teal sand teal",
        (("dune_scimitar", "scimitar", {}, "Dune Scimitar", "Loan Đao Cồn Cát"), ("sun_tome", "spellbook", {}, "Sun Tome", "Sách Mặt Trời")),
        ("dune", "cloth", "turban", "royal", "Dune", "Cồn Cát"), ("slash", "column", "sand", "gather"), ("sundial", "Sun Dial", "Đồng Hồ Mặt Trời"),
        ("Samira", dict(skin="tan", hair={"style": "braids", "color": "black"}, headwear="diadem", clothes={"style": "robe", "color": "teal", "trim": "brass"}, background="rays", lashes=True),
         "Water first, then business. The well is free, the stories cost one coin.", "Uống nước đã, rồi hẵng bàn chuyện. Nước giếng miễn phí, chuyện kể một xu."),
        _land("desert", "oriental", "palm", "temple", "desert", "sand", "sandstone", ("sandstone", "smooth_red_sandstone", "sandstone"), ("smooth_sandstone", "cut_sandstone"), ("smooth_red_sandstone", "sandstone"), "smooth_sandstone", "cyan", ("orange", "white"), "cloth", {"grass": "#BFB755", "leaf": "#8FA84A"}, sky="#F0DFC0"),
        ("void", "shine", "golden_hour"), ("Sun Oasis", "Ốc Đảo Mặt Trời")),
    "pirate": _p("pirate corsair treasure harbour harbor port ship cướp biển hải tặc cảng", "pirate", "parchment", "skull", "brass burgundy verdigris linen gold",
        (("captain_cutlass", "scimitar", {}, "Captain's Cutlass", "Đao Thuyền Trưởng"), ("anchor_maul", "anchor", {}, "Anchor Maul", "Búa Mỏ Neo")),
        ("corsair", "cloth", "tricorne", "cape", "Corsair", "Hải Tặc"), ("slash", "smash", "drop", "gather"), ("compass", "Old Compass", "La Bàn Cũ"),
        ("Bess", dict(skin="tan", hair={"style": "wild", "color": "ginger"}, headwear="bandana", clothes={"style": "coat", "color": "burgundy", "trim": "brass"}, extras=["eyepatch"], background="sea"),
         "You look like someone who can keep a map dry. The tide leaves at midnight. Do you?", "Trông bạn có vẻ biết giữ bản đồ khô ráo. Nửa đêm thủy triều rút. Bạn đi cùng chứ?"),
        _land("harbour", "stone", "palm", "tower", "beach", "grass_block", "sand", ("stone", "andesite", "sandstone"), ("oak_planks", "stone_bricks"), ("gravel", "coarse_dirt"), "stone_brick", "green", ("red", "black"), "fish", {"grass": "#8CBF5A", "leaf": "#6FA850"}),
        ("wipe_ink", "swing", "storm"), ("Corsair Cove", "Vịnh Hải Tặc")),
    "undead": _p("undead crypt grave graveyard skeleton zombie horror haunted ghost dungeon mộ ma xương hầm", "undead", "stone", "skull", "bone obsidian moss bone moss",
        (("grave_scythe", "scythe", {}, "Grave Scythe", "Lưỡi Hái Nghĩa Địa"), ("bone_staff", "staff", {"style": "crook"}, "Bone Staff", "Trượng Xương")),
        ("grave", "cloth", "skull", "tattered", "Gravekeeper", "Người Giữ Mộ"), ("claw", "circle", "bone", "gather"), ("eyeball", "Watching Eye", "Con Mắt Canh Gác"),
        ("The Keeper", dict(kind="skeleton", headwear="hood", clothes={"style": "robe", "color": "obsidian", "trim": "moss"}, eyes="moss", background="dungeon"),
         "You are early. Most guests arrive after they stop breathing. Mind the candles.", "Bạn đến sớm đấy. Phần lớn khách tới đây khi đã tắt thở. Coi chừng nến."),
        _land("elder", "ruin", "elder", "ruin", "swamp", "podzol", "coarse_dirt", ("deepslate", "tuff", "stone"), ("mossy_stone_bricks", "cracked_stone_bricks"), ("gravel", "coarse_dirt"), "mossy_stone_brick", "lime", ("gray", "green"), "potions", {"grass": "#6A7039", "leaf": "#6A7039"}, sky="#8E99A6"),
        ("vignette", "shake", "blood_moon"), ("Hollow Crypt", "Hầm Mộ Rỗng")),
    "infernal": _p("infernal hell nether fire lava demon volcano dragon lửa quỷ rồng dung nham núi", "infernal", "stone", "flame", "steel burgundy magma bone magma",
        (("ember_blade", "greatsword", {"style": "saw"}, "Ember Blade", "Kiếm Tàn Lửa"), ("magma_hammer", "hammer", {}, "Magma Hammer", "Búa Dung Nham")),
        ("ember", "plate", "horned", "bat", "Ember", "Tàn Lửa"), ("slash", "smash", "ember", "gather"), ("flame_jar", "Bottled Flame", "Lọ Lửa"),
        ("Vark", dict(kind="orc", skin="orc", headwear="horns", clothes={"style": "armour", "color": "steel", "trim": "magma"}, background="forge"),
         "Hot in here? That is the mountain saying hello. Take a hammer and say it back.", "Nóng à? Đó là ngọn núi đang chào bạn. Cầm búa lên mà chào lại đi."),
        _land("dwarven", "castle", "rock", "temple", "nether_wastes", "blackstone", "basalt", ("blackstone", "basalt", "deepslate"), ("polished_blackstone_bricks", "polished_blackstone"), ("basalt", "blackstone"), "polished_blackstone_brick", "orange", ("red", "black"), "tools", {"grass": "#8A7A4A", "leaf": "#8A5A3A"}, sky="#C89A84"),
        ("burn", "fire", "ember"), ("Ember Hold", "Pháo Đài Tàn Lửa")),
    "arcane": _p("arcane magic wizard mage witch academy crystal enchanted phép thuật pháp sư phù thủy", "arcane", "neon", "rune", "violet obsidian violet paper neon",
        (("rune_staff", "staff", {"style": "prongs"}, "Rune Staff", "Trượng Cổ Ngữ"), ("star_tome", "spellbook", {}, "Star Tome", "Sách Tinh Tú")),
        ("rune", "cloth", "wizard", "tattered", "Rune", "Cổ Ngữ"), ("burst", "circle", "spark", "gather"), ("rune", "Loose Rune", "Cổ Ngữ Lạc"),
        ("Orla", dict(kind="elf", hair={"style": "long", "color": "white"}, headwear="wizard_hat", clothes={"style": "robe", "color": "violet", "trim": "neon"}, background="library", lashes=True),
         "Do not touch the floating books. They are shy. Ask me instead.", "Đừng chạm vào những quyển sách đang bay. Chúng nhút nhát lắm. Hỏi tôi này."),
        _land("night", "elven", "elder", "tower", "dark_forest", "grass_block", "dirt", ("deepslate", "tuff", "amethyst_block"), ("polished_deepslate", "deepslate_tiles"), ("cobbled_deepslate", "tuff"), "deepslate_brick", "purple", ("purple", "white"), "potions", {"grass": "#5E8C5A", "leaf": "#4F7A5E"}, sky="#B9B2DC"),
        ("void", "rainbow", "void"), ("Rune Academy", "Học Viện Cổ Ngữ")),
    "tech": _p("tech technology steampunk industrial space station scifi sci-fi robot laboratory lab futuristic galaxy vũ trụ trạm tương lai", "tech", "tech", "gear", "steel ink neon silver neon",
        (("arc_pistol", "pistol", {}, "Arc Pistol", "Súng Hồ Quang"), ("grav_hammer", "hammer", {}, "Grav Hammer", "Búa Trọng Lực")),
        ("vector", "plate", "visor", None, "Vector", "Véc-tơ"), ("shot", "smash", "spark", "gather"), ("gears", "Spare Gears", "Bánh Răng Dự Phòng"),
        ("ARIA", dict(kind="core", background="bridge"),
         "Hull pressure is stable. Coffee pressure is critical. How can I help?", "Áp suất thân tàu ổn định. Áp suất cà phê báo động. Tôi giúp gì được bạn?"),
        _land("scifi", "modern", "birch", "spire", "plains", "smooth_stone", "stone", ("stone", "deepslate", "andesite"), ("light_gray_concrete", "polished_andesite"), ("gray_concrete", "smooth_stone"), "andesite", "cyan", ("cyan", "gray"), "tools", {"grass": "#86B27A", "leaf": "#6FA07A"}),
        ("wipe_scan", "glitch", "void"), ("Vector Station", "Trạm Véc-tơ")),
    "cyberpunk": _p("cyberpunk cyber neon night city arcade synthwave hacker street chợ đêm phố", "tech", "neon", "chip", "violet ink #E0357F silver neon",
        (("mono_katana", "katana", {}, "Mono Katana", "Katana Đơn Phân Tử"), ("pulse_pistol", "pistol", {}, "Pulse Pistol", "Súng Xung")),
        ("runner", "plate", "visor", None, "Runner", "Kẻ Chạy Đêm"), ("slash", "shot", "bolt", "gather"), ("lamp", "Neon Tube", "Ống Neon"),
        ("Jax", dict(skin="olive", hair={"style": "wild", "color": "neon"}, headwear="visor", clothes={"style": "coat", "color": "ink", "trim": "#E0357F"}, background="city"),
         "Keep your voice down, the signs are listening. Buying, selling, or lost?", "Nói nhỏ thôi, biển hiệu ở đây biết nghe đấy. Mua, bán, hay đi lạc?"),
        _land("modern", "scifi", "birch", "spire", "plains", "polished_deepslate", "stone", ("deepslate", "stone", "tuff"), ("gray_concrete", "deepslate_tiles"), ("polished_andesite", "light_gray_concrete"), "polished_deepslate", "magenta", ("magenta", "cyan"), "lamps", {"grass": "#5E8C6A", "leaf": "#4E7C6A"}, "top", "#4A3A66"),
        ("wipe_hex", "neon", "void"), ("Neon Market", "Chợ Neon")),
    "royal": _p("royal king queen castle palace medieval knight kingdom vua hoàng gia lâu đài hiệp sĩ", "royal", "fantasy", "crown", "gold royal burgundy linen gold",
        (("crown_sword", "sword", {}, "Crown Sword", "Kiếm Vương Miện"), ("guard_halberd", "halberd", {}, "Guard Halberd", "Kích Cận Vệ")),
        ("crown", "plate", "crown", "royal", "Crown", "Vương Miện"), ("slash", "thrust", "star", "gather"), ("medal", "Royal Medal", "Huân Chương"),
        ("Edmund", dict(hair={"style": "short", "color": "brown"}, beard="goatee", clothes={"style": "armour", "color": "silver", "trim": "gold"}, background="library"),
         "Welcome to court. Bow to the king, nod to the cook. The cook matters more.", "Chào mừng đến triều đình. Cúi chào nhà vua, gật đầu với đầu bếp. Đầu bếp quan trọng hơn."),
        _land("castle", "stone", "oak", "keep", "plains", "grass_block", "dirt", ("stone", "andesite", "tuff"), ("stone_bricks", "polished_andesite"), ("cobblestone", "andesite"), "stone_brick", "yellow", ("red", "yellow"), "bread", {"grass": "#8FBF62", "leaf": "#6FA84F"}),
        ("cinematic", "shine", "golden_hour"), ("King's Court", "Triều Đình")),
    "jungle": _p("jungle rainforest maya mayan aztec inca forest swamp rừng nhiệt đới", "jungle", "stone", "leaf", "verdigris moss gold linen leaf",
        (("canopy_spear", "spear", {}, "Canopy Spear", "Giáo Tán Rừng"), ("idol_axe", "axe", {"style": "double"}, "Idol Axe", "Rìu Thần Tượng")),
        ("canopy", "leaf", "antlers", "leaf", "Canopy", "Tán Rừng"), ("thrust", "claw", "leaf", "gather"), ("firefly_jar", "Jungle Glow Jar", "Lọ Sáng Rừng Sâu"),
        ("Itzel", dict(skin="deep", hair={"style": "braids", "color": "black"}, headwear="diadem", clothes={"style": "tunic", "color": "moss", "trim": "gold"}, background="forest", lashes=True),
         "The stones remember every footstep. Walk kindly, and they may open for you.", "Đá ở đây nhớ từng bước chân. Đi nhẹ thôi, biết đâu chúng sẽ mở lối cho bạn."),
        _land("reed", "ruin", "jungle", "temple", "jungle", "grass_block", "dirt", ("stone", "tuff", "mossy_cobblestone"), ("mossy_stone_bricks", "stone_bricks"), ("mossy_cobblestone", "coarse_dirt"), "mossy_stone_brick", "lime", ("green", "yellow"), "fruit", {"grass": "#59C93C", "leaf": "#30BB0B"}),
        ("wipe", "swing", "storm"), ("Jungle Temple", "Đền Rừng Sâu")),
    "sakura": _p("sakura japan japanese china chinese asian samurai ninja shrine pagoda tea dynasty nhật trà cổ trang kiếm hiệp", "royal", "lacquer", "blossom", "gold burgundy blood paper petal",
        (("blossom_katana", "katana", {}, "Blossom Katana", "Katana Hoa Anh Đào"), ("crane_fan", "fan", {}, "Crane Fan", "Quạt Hạc")),
        ("crane", "scale", "kabuto", "feather", "Crane", "Hạc Trắng"), ("slash", "spin", "petal", "gather"), ("bell", "Shrine Bell", "Chuông Đền"),
        ("Mai", dict(skin="fair", hair={"style": "bun", "color": "black"}, clothes={"style": "kimono", "color": "blood", "trim": "gold"}, background="temple", lashes=True),
         "Come in from the rain. The kettle has just started to sing.", "Mời bạn vào kẻo ướt. Ấm nước vừa reo đấy."),
        _land("sakura", "oriental", "cherry", "pagoda", "cherry_grove", "grass_block", "dirt", ("stone", "andesite", "tuff"), ("polished_andesite", "stone_bricks"), ("gravel", "andesite"), "stone_brick", "pink", ("red", "white"), "gifts", {"grass": "#A7CE72", "leaf": "#7FB069"}, "shrine"),
        ("wipe", "wave", "golden_hour"), ("Blossom Shrine", "Đền Anh Đào")),
    "undersea": _p("atlantis underwater undersea mermaid submerged sunken poseidon neptune aquarium coral reef thủy cung", "summer", "fantasy", "wave", "verdigris #123E63 coral paper teal",
        (("tide_blade", "trident", {}, "Tide Trident", "Đinh Ba Thủy Triều"), ("pearl_staff", "staff", {"style": "ring"}, "Pearl Staff", "Trượng Ngọc Trai")),
        ("abyss", "scale", "finned", "fin", "Abyss", "Vực Sâu"), ("lance", "circle", "drop", "gather"), ("orb", "Sea Pearl", "Ngọc Biển"),
        ("Nerida", dict(kind="elf", skin="frost", hair={"style": "long", "color": "teal"}, headwear="diadem", clothes={"style": "robe", "color": "teal", "trim": "gold"}, background="sea", lashes=True),
         "Mind the glass, it has held the sea back for a thousand years. Will you help us keep it so?", "Cẩn thận tấm kính, nó đã giữ biển ngoài kia cả nghìn năm. Bạn giúp chúng tôi giữ tiếp nhé?"),
        _land("undersea", "sunken", "coral", "temple", "lukewarm_ocean", "sand", "sandstone", ("prismarine", "stone", "dark_prismarine"), ("prismarine_bricks", "smooth_quartz"), ("smooth_sandstone", "sandstone"), "prismarine_brick", "cyan", ("cyan", "white"), "fish", {"grass": "#6FC7A8", "leaf": "#5FB59A", "water": "#3FA7DD"}, "top", "#0E3A5C"),
        ("vignette", "wave", "void"), ("Sunken City", "Thành Phố Dưới Biển")),
    "neutral": _p("village town adventure rpg fantasy medieval survival lobby spawn hub làng", "neutral", "fantasy", "star", "gold ink gold paper gold",
        (("wayfarer_sword", "sword", {}, "Wayfarer Sword", "Kiếm Lữ Khách"), ("oak_bow", "bow", {"style": "recurve"}, "Oak Bow", "Cung Gỗ Sồi")),
        ("wayfarer", "plate", "winged", "cape", "Wayfarer", "Lữ Khách"), ("slash", "burst", "star", "gather"), ("compass", "Pocket Compass", "La Bàn Bỏ Túi"),
        ("Tom", dict(hair={"style": "short", "color": "brown"}, beard="stubble", clothes={"style": "tunic", "color": "wood", "trim": "gold"}, background="garden"),
         "New here? Everyone was, once. The road starts at the gate and ends where you like.", "Mới đến à? Ai cũng từng thế. Đường bắt đầu từ cổng, kết thúc ở đâu tùy bạn."),
        _land("harvest", "stone", "oak", "tree", "plains", "grass_block", "dirt", ("stone", "andesite", "tuff"), ("stone_bricks", "andesite"), ("cobblestone", "gravel"), "stone_brick", "light_blue", ("red", "white"), "bread", {"grass": "#8FBF62", "leaf": "#6FA84F"}),
        ("fade", "shine", "golden_hour"), ("Wayfarer's Rest", "Trạm Lữ Khách")),
}

# Words for the kind of place. They work with every setting: "winter castle", "cyberpunk harbour market".
LANDMARK = {"temple": "temple pyramid ziggurat đền", "keep": "castle keep fortress stronghold palace lâu đài pháo", "tower": "tower lighthouse observatory tháp hải đăng", "ruin": "ruin ruins graveyard crypt",
            "pagoda": "pagoda dojo chùa", "spire": "spire skyscraper reactor", "arena": "arena colosseum coliseum pvp stadium"}
GROUND = {"harbour": "harbour harbor port dock docks marina pier bay cảng bến vịnh", "undersea": "atlantis underwater undersea submerged sunken aquarium thủy đáy", "mountain": "mountain mountains hill hills peak alps núi", "cave": "underground cave cavern caves hầm hang mine", "island": "island islands floating sky skyblock đảo"}
EXTRA = {"market": "market bazaar shop shops chợ", "village": "village town city street làng phố thị trấn", "forest": "forest woods grove garden trees rừng vườn", "quests": "quest quests mission missions"}
# Several words that mean one, as people type them without accents.
PHRASES = {"ben cang": "harbour", "hai cang": "harbour", "lang chai": "harbour", "ben tau": "harbour", "hang dong": "cave", "long dat": "underground", "duoi long dat": "underground", "lau dai": "castle", "dau truong": "arena", "ngon hai dang": "lighthouse", "hai dang": "lighthouse",
           "sa mac": "desert", "cuop bien": "pirate", "hai tac": "pirate", "hoang gia": "royal", "mua dong": "winter", "bang tuyet": "ice", "mua thu": "autumn", "mua he": "summer", "mua xuan": "spring", "phap su": "wizard", "phep thuat": "magic", "phu thuy": "witch",
           "nui lua": "volcano", "nghia dia": "graveyard", "vu tru": "space", "tuong lai": "futuristic", "rung ram": "jungle", "rung nhiet doi": "jungle", "co trang": "dynasty", "kiem hiep": "samurai", "hoa anh dao": "sakura", "thanh pho": "city", "thi tran": "town", "dia nguc": "hell",
           "nhiem vu": "quests", "tren troi": "floating", "duoi bien": "underwater", "duoi day bien": "underwater", "duoi nuoc": "underwater", "day bien": "underwater", "long bien": "underwater", "thuy cung": "atlantis", "long cung": "atlantis", "under the sea": "underwater", "under water": "underwater", "under sea": "underwater", "bay lo lung": "floating", "trung co": "medieval", "night city": "cyberpunk", "sci fi": "scifi"}
# Words that say nothing about the look.
IDLE = set("""pretty cute beautiful awesome epic amazing amazin sick fancy simple super quality thing things stuff lots lot many more few bit so also too be have has had can u ur r pls plz gimme im i'm id me people friends players kids play playing fun full whole where when who there inside around under above near between
xíu chút tí dưới trên trong ngoài gần bên có sẵn thêm nữa luôn với cùng và hoặc nhiều ít hết cả mọi nào này kia đó đây ấy ạ nhá giúp hộ xin ơi bác anh chị em tớ cậu chủ đề phong nền giống hệt siêu cực ngầu xịn xinh dễ thương chất lung linh huyền ảo vui vẻ mấy đứa người chơi game mới cũ hay hơn cho thật sự lắm quá thì mà để được không ko k dc đc vs r rồi
a an and the of in on with for to from by at or my me our your make made build create new nice cool good big small little server spawn lobby hub map world minecraft theme themed style like kind some please want need i it is that this very really old ancient lost hidden
và với cho của trong ở một cái kiểu có như là làm mình tôi tao bạn máy chủ sv khu cảnh nhỏ to lớn đẹp cổ xưa nha nhé đi thật rất phong cách duoi tren trong ngoai them nua xiu chut nhieu co the voi va vui ve xinh ngau xin chu de giong tao mk minh ban be nguoi choi moi dep deo hoac cung voi cho cua mot cai kieu co nhu la lam minh may chu nho dep nha nhe rat khu""".split())
MISTAKEN = {"cat", "thu", "hang", "co", "dong", "port"}                 # without accents these mean something else in English or in Vietnamese


def words_of(text: str) -> list[str]:
    return re.findall(r"\w+(?:-\w+)*", unicodedata.normalize("NFC", text).lower())


def plain(word: str) -> str:
    """Without accents: people type "den rung ram" for "đền rừng rậm"."""
    return "".join(c for c in unicodedata.normalize("NFD", word.replace("đ", "d")) if not unicodedata.combining(c))


def known_word(word: str, group) -> bool:
    return word in group or len(word) > 2 and word.isascii() and word not in MISTAKEN and any(plain(g) == word for g in group if not g.isascii())


def tokens(text: str) -> list[tuple[str, str]]:
    """[(as written, meaning), ...]: phrases become one word, words without a meaning for the look are left out."""
    words, out, i = words_of(text), [], 0
    while i < len(words):
        for size in (3, 2):
            meant = PHRASES.get(" ".join(map(plain, words[i:i + size]))) if i + size <= len(words) else None
            if meant:
                out.append((" ".join(words[i:i + size]), meant))
                i += size
                break
        else:
            if not known_word(words[i], IDLE):
                out.append((words[i], words[i]))
            i += 1
    return out


def find(meaning: str, table: dict[str, str]) -> str | None:
    return next((name for name, group in table.items() if meaning == name or known_word(meaning, group.split())), None)


def pick(text: str) -> tuple[str, bool]:
    """(preset name, known). The setting with the most matching words wins, the first word breaks a tie."""
    if text.lower().strip() in PRESETS:
        return text.lower().strip(), True
    words = [w for _, w in tokens(text)]
    place = {w for w in words if any(find(w, t) for t in (LANDMARK, GROUND, EXTRA))}     # "castle" says less about the setting than "ice" does
    fits = lambda w, n: w == n or known_word(w, PRESETS[n]["words"])
    score = {n: (sum(fits(w, n) * (.5 if w in place else 1) for w in words), -min((i for i, w in enumerate(words) if fits(w, n)), default=99)) for n in PRESETS}
    best = max(score, key=lambda n: score[n])
    return (best, True) if score[best][0] else ("neutral", False)


def resolve(text: str = "", style: str | None = None, palette: list[str] | None = None) -> tuple[dict, dict, bool]:
    """(theme block for mckit.json, preset, known). preset["heard"] and preset["unused"] say what became of the words."""
    name, known = pick(text or "neutral")
    preset = {**PRESETS[name], "name": name}
    land = {**preset["land"], "ground": [], "extra": []}
    heard, unused = {}, []
    for written, word in tokens(text):
        used = word == name or known_word(word, preset["words"])
        if used:
            heard.setdefault(f"{name} setting", []).append(written)
        landmark, ground, extra = find(word, LANDMARK), find(word, GROUND), find(word, EXTRA)
        if landmark and (land.get("asked") in (None, landmark)):
            land["landmark"] = land["asked"] = landmark
            heard.setdefault(f"landmark {landmark}", []).append(written)
        elif landmark and not used:
            unused.append(written)
        for kind, found in (("ground", ground), ("extra", extra)):
            if found and found not in land[kind]:
                if kind == "ground" and set(land[kind]) - {"island"} and {found, *land[kind]} & {"cave", "undersea"}:
                    unused.append(written)                              # one cave or open land, not both
                    continue
                land[kind].append(found)
                heard.setdefault({"ground": f"{found} as the ground", "extra": "quests" if found == "quests" else f"{found} on the map"}[kind], []).append(written)
        if not (used or landmark or ground or extra):
            unused.append(written)
    if name == "undersea" and not land["ground"]:
        land["ground"].append("undersea")
    land["market"] = "market" in land["extra"]
    preset["land"] = land
    preset["heard"], preset["unused"] = heard, list(dict.fromkeys(unused))
    mine = dict(preset["colours"])
    mine.update(zip(("accent", "deep", "frame", "glow", "page"), palette or []))
    theme = {"name": text.strip() or name, "base": preset["base"], "style": style or preset["style"], "emblem": preset["emblem"], "colors": mine}
    return theme, preset, known
