"""The settings that mckit.py knows: what each one means for items, dialogs, effects and maps. mckit_themes.py picks from them.

words: what people write for it; several words that belong together are joined with _ ("sa_mạc", "wild_west").
Names come from the kits: colours and bases from pack_art, frame styles from dialog_styles, house and tree names from
map_details and map_carve, landmarks and things from mckit_map_starter and mckit_places.
"""
from __future__ import annotations

COLOURS = ("frame", "deep", "accent", "page", "glow")                 # frame metal, dark body, buttons and gems, reading surface, light


def _p(words, base, style, emblem, colours, arms, armour, fx, trinket, npc, land, screen, title):
    return dict(words=words.split(), base=base, style=style, emblem=emblem, colours=dict(zip(COLOURS, colours.split())), arms=arms, armour=armour, fx=fx, trinket=trinket, npc=npc, land=land, screen=screen, title=title)


def _land(house, second, tree, landmark, biome, top, soil, rock, floor, path, trim, glow, wool, goods, tint, lamp="arm", sky="#BED4E8", ground=(), extra=(), things=()):
    return dict(house=house, second=second, tree=tree, landmark=landmark, biome=biome, top=top, soil=soil, rock=rock, floor=floor, path=path, trim=trim, glow=glow, wool=wool, goods=goods, tint=tint, lamp=lamp, sky=sky, ground=list(ground), extra=list(extra), things=list(things))


# arms: two of (id, kind, options, English, Vietnamese). armour: (id, cloth or metal style, helmet, back, English, Vietnamese).
# fx: (first weapon's effect, second weapon's effect, motif, charge effect). screen: (overlay, title letters effect, sky of a boss fight).
PRESETS = {
    "spring": _p("spring blossom flower garden meadow xuân hoa vườn mùa_xuân vườn_hoa hoa_sen", "spring", "fantasy", "blossom", "petal leaf petal paper leaf",
        (("petal_fan", "fan", {}, "Petal Fan", "Quạt Cánh Hoa"), ("bloom_staff", "staff", {"style": "ring"}, "Bloom Staff", "Trượng Khai Hoa")),
        ("bloom", "leaf", "wreath", "petal", "Bloom", "Khai Hoa"), ("slash", "circle", "petal", "gather"), ("firefly_jar", "Firefly Jar", "Lọ Đom Đóm"),
        ("Mira", dict(kind="elf", hair={"style": "long", "color": "chestnut"}, headwear="flower_crown", clothes={"style": "tunic", "color": "leaf", "trim": "petal"}, background="garden", lashes=True),
         "Careful, the bees are working. Pick a path, and I will pick you a flower.", "Đi khẽ thôi, đàn ong đang làm việc. Bạn chọn đường đi, tôi chọn hoa tặng bạn."),
        _land("garden", "sakura", "cherry", "tree", "cherry_grove", "grass_block", "dirt", ("stone", "andesite", "calcite"), ("stone_bricks", "calcite"), ("cobblestone", "andesite"), "stone_brick", "pink", ("pink", "white"), "flowers", {"grass": "#A7CE72", "leaf": "#7FB069"}),
        ("wipe", "wave", "golden_hour"), ("Spring Garden", "Vườn Xuân")),
    "summer": _p("summer beach tropical island ocean sea coral harbour harbor port ship cảng bến_cảng làng_chài tàu_buồm thuyền_buồm con_tàu hè biển đại_dương bãi_biển mùa_hè dừa cây_dừa nắng_vàng sóng_biển đảo_hoang", "summer", "fantasy", "sun", "sand teal coral paper teal",
        (("tide_trident", "trident", {}, "Tide Trident", "Đinh Ba Thủy Triều"), ("coral_blade", "scimitar", {}, "Coral Blade", "Đao San Hô")),
        ("tide", "scale", "finned", "fin", "Tide", "Thủy Triều"), ("lance", "slash", "drop", "gather"), ("orb", "Tide Pearl", "Ngọc Thủy Triều"),
        ("Koa", dict(skin="tan", hair={"style": "short", "color": "brown"}, headwear="straw_hat", clothes={"style": "plain", "color": "teal", "trim": "sand"}, background="sea"),
         "The tide is coming in. If you want to see the reef today, now is the time.", "Nước đang lên rồi. Muốn ngắm rạn san hô hôm nay thì đi ngay kẻo lỡ."),
        _land("harbour", "reed", "palm", "tower", "beach", "grass_block", "sand", ("sandstone", "stone", "andesite"), ("smooth_sandstone", "cut_sandstone"), ("sandstone", "birch_planks"), "smooth_sandstone", "cyan", ("cyan", "white"), "fish", {"grass": "#8CC85A", "leaf": "#6FB050"}),
        ("wipe", "wave", "golden_hour"), ("Summer Isle", "Đảo Mùa Hạ")),
    "autumn": _p("autumn fall harvest maple pumpkin halloween pumpkins bí_ngô bi_ngo thu mùa_thu mùa_gặt", "autumn", "fantasy", "leaf", "gold autumn autumn paper gold",
        (("harvest_scythe", "scythe", {}, "Harvest Scythe", "Lưỡi Hái Mùa Gặt"), ("maple_bow", "bow", {"style": "longbow"}, "Maple Bow", "Cung Gỗ Phong")),
        ("maple", "leaf", "antlers", "leaf", "Maple", "Lá Phong"), ("slash", "burst", "leaf", "gather"), ("lamp", "Harvest Lamp", "Đèn Mùa Gặt"),
        ("Rowan", dict(kind="dwarf", skin="fair", hair={"style": "wild", "color": "ginger"}, beard="full", clothes={"style": "apron", "color": "wood", "trim": "autumn"}, background="forge"),
         "The forge is warm and the cider is warmer. What shall we make before the frost?", "Lò rèn đang ấm, rượu táo còn ấm hơn. Trước khi sương xuống, ta làm gì nào?"),
        _land("harvest", "farm", "maple", "tree", "savanna", "grass_block", "dirt", ("stone", "granite", "andesite"), ("stone_bricks", "polished_granite"), ("cobblestone", "coarse_dirt"), "stone_brick", "orange", ("orange", "yellow"), "harvest", {"grass": "#C9A24A", "leaf": "#D9662B"}),
        ("wipe", "shine", "ember"), ("Harvest Hollow", "Thung Lũng Mùa Gặt")),
    "winter": _p("winter ice icy icey snow snowy frost frozen glacier đông băng tuyết mùa_đông băng_tuyết", "winter", "fantasy", "flake", "ice night ice paper ice",
        (("frostfang", "greatsword", {"style": "crystal"}, "Frostfang", "Nanh Băng"), ("aurora_wand", "wand", {}, "Aurora Wand", "Đũa Cực Quang")),
        ("frost", "scale", "horned", "crystal", "Frost", "Sương Giá"), ("slash", "circle", "flake", "gather"), ("globe", "Snow Globe", "Quả Cầu Tuyết"),
        ("Isolde", dict(skin="pale", hair={"style": "long", "color": "white"}, clothes={"style": "coat", "color": "night", "trim": "ice"}, background="night", lashes=True),
         "Come closer to the fire. The sky is clear tonight, and the stars have news.", "Lại gần lửa đi. Đêm nay trời quang, và những vì sao có tin cho bạn."),
        _land("nordic", "night", "fir", "tower", "snowy_plains", "snow_block", "dirt", ("stone", "andesite", "calcite"), ("deepslate_tiles", "polished_andesite"), ("cobblestone", "gravel"), "deepslate_brick", "light_blue", ("light_blue", "white"), "gifts", {"grass": "#9FC0B0", "leaf": "#5E8C7A"}),
        ("freeze", "frost", "aurora"), ("Winter Watch", "Đài Quan Sát Mùa Đông")),
    "desert": _p("desert sand oasis egyptian pharaoh arabian dune sa_mạc cát", "desert", "fantasy", "sun", "brass wood teal sand teal",
        (("dune_scimitar", "scimitar", {}, "Dune Scimitar", "Loan Đao Cồn Cát"), ("sun_tome", "spellbook", {}, "Sun Tome", "Sách Mặt Trời")),
        ("dune", "cloth", "turban", "royal", "Dune", "Cồn Cát"), ("slash", "column", "sand", "gather"), ("sundial", "Sun Dial", "Đồng Hồ Mặt Trời"),
        ("Samira", dict(skin="tan", hair={"style": "braids", "color": "black"}, headwear="diadem", clothes={"style": "robe", "color": "teal", "trim": "brass"}, background="rays", lashes=True),
         "Water first, then business. The well is free, the stories cost one coin.", "Uống nước đã, rồi hẵng bàn chuyện. Nước giếng miễn phí, chuyện kể một xu."),
        _land("desert", "oriental", "palm", "temple", "desert", "sand", "sandstone", ("sandstone", "smooth_red_sandstone", "sandstone"), ("smooth_sandstone", "smooth_red_sandstone"), ("smooth_red_sandstone", "sandstone"), "smooth_sandstone", "cyan", ("orange", "white"), "cloth", {"grass": "#BFB755", "leaf": "#8FA84A"}, sky="#F0DFC0"),
        ("void", "shine", "golden_hour"), ("Sun Oasis", "Ốc Đảo Mặt Trời")),
    "pirate": _p("pirate corsair treasure kho_báu cướp_biển hải_tặc one_piece xác_tàu tàu_đắm đắm_tàu shipwreck shipwrecks", "pirate", "parchment", "skull", "brass burgundy verdigris linen gold",
        (("captain_cutlass", "scimitar", {}, "Captain's Cutlass", "Đao Thuyền Trưởng"), ("anchor_maul", "anchor", {}, "Anchor Maul", "Búa Mỏ Neo")),
        ("corsair", "cloth", "tricorne", "cape", "Corsair", "Hải Tặc"), ("slash", "smash", "drop", "gather"), ("compass", "Old Compass", "La Bàn Cũ"),
        ("Bess", dict(skin="tan", hair={"style": "wild", "color": "ginger"}, headwear="bandana", clothes={"style": "coat", "color": "burgundy", "trim": "brass"}, extras=["eyepatch"], background="sea"),
         "You look like someone who can keep a map dry. The tide leaves at midnight. Do you?", "Trông bạn có vẻ biết giữ bản đồ khô ráo. Nửa đêm thủy triều rút. Bạn đi cùng chứ?"),
        _land("harbour", "stone", "palm", "tower", "beach", "grass_block", "sand", ("stone", "andesite", "sandstone"), ("oak_planks", "stone_bricks"), ("gravel", "coarse_dirt"), "stone_brick", "green", ("red", "black"), "fish", {"grass": "#8CBF5A", "leaf": "#6FA850"}),
        ("wipe_ink", "swing", "storm"), ("Corsair Cove", "Vịnh Hải Tặc")),
    "undead": _p("undead crypt grave graveyard skeleton zombie ghost haunted dungeon necromancer mộ ma xương map_ma nghĩa_địa hầm_mộ hầm_ngục ma_cà_rồng vampire vampires tối_tăm tăm_tối u_tối âm_u u_ám", "undead", "stone", "skull", "bone obsidian moss bone moss",
        (("grave_scythe", "scythe", {}, "Grave Scythe", "Lưỡi Hái Nghĩa Địa"), ("bone_staff", "staff", {"style": "crook"}, "Bone Staff", "Trượng Xương")),
        ("grave", "cloth", "skull", "tattered", "Gravekeeper", "Người Giữ Mộ"), ("claw", "circle", "bone", "gather"), ("eyeball", "Watching Eye", "Con Mắt Canh Gác"),
        ("The Keeper", dict(kind="skeleton", headwear="hood", clothes={"style": "robe", "color": "obsidian", "trim": "moss"}, eyes="moss", background="dungeon"),
         "You are early. Most guests arrive after they stop breathing. Mind the candles.", "Bạn đến sớm đấy. Phần lớn khách tới đây khi đã tắt thở. Coi chừng nến."),
        _land("elder", "ruin", "elder", "ruin", "swamp", "podzol", "coarse_dirt", ("deepslate", "tuff", "stone"), ("mossy_stone_bricks", "cracked_stone_bricks"), ("gravel", "coarse_dirt"), "mossy_stone_brick", "lime", ("gray", "green"), "potions", {"grass": "#6A7039", "leaf": "#6A7039"}, sky="#8E99A6"),
        ("vignette", "shake", "blood_moon"), ("Hollow Crypt", "Hầm Mộ Rỗng")),
    "infernal": _p("infernal hell nether fire lava demon volcano dragon lửa quỷ rồng dung_nham nham_thạch hang_rồng dragon_cave dragon_lair núi_lửa địa_ngục", "infernal", "stone", "flame", "steel burgundy magma bone magma",
        (("ember_blade", "greatsword", {"style": "saw"}, "Ember Blade", "Kiếm Tàn Lửa"), ("magma_hammer", "hammer", {}, "Magma Hammer", "Búa Dung Nham")),
        ("ember", "plate", "horned", "bat", "Ember", "Tàn Lửa"), ("slash", "smash", "ember", "gather"), ("flame_jar", "Bottled Flame", "Lọ Lửa"),
        ("Vark", dict(kind="orc", skin="orc", headwear="horns", clothes={"style": "armour", "color": "steel", "trim": "magma"}, background="forge"),
         "Hot in here? That is the mountain saying hello. Take a hammer and say it back.", "Nóng à? Đó là ngọn núi đang chào bạn. Cầm búa lên mà chào lại đi."),
        _land("dwarven", "castle", "rock", "temple", "nether_wastes", "blackstone", "basalt", ("blackstone", "basalt", "deepslate"), ("polished_blackstone_bricks", "red_nether_bricks"), ("basalt", "blackstone"), "red_nether_brick", "orange", ("red", "black"), "tools", {"grass": "#8A7A4A", "leaf": "#8A5A3A"}, sky="#C89A84"),
        ("burn", "fire", "ember"), ("Ember Hold", "Pháo Đài Tàn Lửa")),
    "arcane": _p("arcane magic magical wizard mage witch academy crystal amethyst pha_lê thạch_anh enchanted phép phép_thuật pháp_sư phù_thủy hogwarts", "arcane", "neon", "rune", "violet obsidian violet paper neon",
        (("rune_staff", "staff", {"style": "prongs"}, "Rune Staff", "Trượng Cổ Ngữ"), ("star_tome", "spellbook", {}, "Star Tome", "Sách Tinh Tú")),
        ("rune", "cloth", "wizard", "tattered", "Rune", "Cổ Ngữ"), ("burst", "circle", "spark", "gather"), ("rune", "Loose Rune", "Cổ Ngữ Lạc"),
        ("Orla", dict(kind="elf", hair={"style": "long", "color": "white"}, headwear="wizard_hat", clothes={"style": "robe", "color": "violet", "trim": "neon"}, background="library", lashes=True),
         "Do not touch the floating books. They are shy. Ask me instead.", "Đừng chạm vào những quyển sách đang bay. Chúng nhút nhát lắm. Hỏi tôi này."),
        _land("gothic", "stone", "elder", "tower", "dark_forest", "grass_block", "dirt", ("deepslate", "tuff", "amethyst_block"), ("polished_deepslate", "deepslate_tiles"), ("cobbled_deepslate", "tuff"), "deepslate_brick", "purple", ("purple", "white"), "potions", {"grass": "#5E8C5A", "leaf": "#4F7A5E"}, sky="#B9B2DC"),
        ("void", "rainbow", "void"), ("Rune Academy", "Học Viện Cổ Ngữ")),
    "tech": _p("tech technology steampunk industrial space station scifi sci-fi robot robots modern hiện_đại viễn_tưởng factory mars laboratory lab futuristic galaxy vũ_trụ trạm_vũ_trụ tương_lai space_station trạm_không_gian tàu_không_gian mặt_trăng moon_base", "tech", "tech", "gear", "steel ink neon silver neon",
        (("arc_pistol", "pistol", {}, "Arc Pistol", "Súng Hồ Quang"), ("grav_hammer", "hammer", {}, "Grav Hammer", "Búa Trọng Lực")),
        ("vector", "plate", "visor", None, "Vector", "Véc-tơ"), ("shot", "smash", "spark", "gather"), ("gears", "Spare Gears", "Bánh Răng Dự Phòng"),
        ("ARIA", dict(kind="core", background="bridge"),
         "Hull pressure is stable. Coffee pressure is critical. How can I help?", "Áp suất thân tàu ổn định. Áp suất cà phê báo động. Tôi giúp gì được bạn?"),
        _land("scifi", "modern", "birch", "spire", "plains", "smooth_stone", "stone", ("stone", "deepslate", "andesite"), ("light_gray_concrete", "polished_andesite"), ("gray_concrete", "smooth_stone"), "andesite", "cyan", ("cyan", "gray"), "tools", {"grass": "#86B27A", "leaf": "#6FA07A"}),
        ("wipe_scan", "glitch", "void"), ("Vector Station", "Trạm Véc-tơ")),
    "cyberpunk": _p("cyberpunk cyber neon city synthwave hacker night_city neon_city neon_tokyo tokyo_neon thành_phố_neon đèn_neon", "tech", "neon", "chip", "violet ink #E0357F silver neon",
        (("mono_katana", "katana", {}, "Mono Katana", "Katana Đơn Phân Tử"), ("pulse_pistol", "pistol", {}, "Pulse Pistol", "Súng Xung")),
        ("runner", "plate", "visor", None, "Runner", "Kẻ Chạy Đêm"), ("slash", "shot", "bolt", "gather"), ("lamp", "Neon Tube", "Ống Neon"),
        ("Jax", dict(skin="olive", hair={"style": "wild", "color": "neon"}, headwear="visor", clothes={"style": "coat", "color": "ink", "trim": "#E0357F"}, background="city"),
         "Keep your voice down, the signs are listening. Buying, selling, or lost?", "Nói nhỏ thôi, biển hiệu ở đây biết nghe đấy. Mua, bán, hay đi lạc?"),
        _land("modern", "scifi", "birch", "spire", "plains", "polished_deepslate", "stone", ("deepslate", "stone", "tuff"), ("gray_concrete", "deepslate_tiles"), ("polished_andesite", "light_gray_concrete"), "polished_deepslate", "magenta", ("magenta", "cyan"), "lamps", {"grass": "#5E8C6A", "leaf": "#4E7C6A"}, "top", "#4A3A66"),
        ("wipe_hex", "neon", "void"), ("Neon Market", "Chợ Neon")),
    "royal": _p("royal king queen roman la_mã castle palace medieval knight kingdom vương_quốc vua hoàng_gia lâu_đài hiệp_sĩ cung_điện trung_cổ", "royal", "fantasy", "crown", "gold royal burgundy linen gold",
        (("crown_sword", "sword", {}, "Crown Sword", "Kiếm Vương Miện"), ("guard_halberd", "halberd", {}, "Guard Halberd", "Kích Cận Vệ")),
        ("crown", "plate", "crown", "royal", "Crown", "Vương Miện"), ("slash", "thrust", "star", "gather"), ("medal", "Royal Medal", "Huân Chương"),
        ("Edmund", dict(hair={"style": "short", "color": "brown"}, beard="goatee", clothes={"style": "armour", "color": "silver", "trim": "gold"}, background="library"),
         "Welcome to court. Bow to the king, nod to the cook. The cook matters more.", "Chào mừng đến triều đình. Cúi chào nhà vua, gật đầu với đầu bếp. Đầu bếp quan trọng hơn."),
        _land("castle", "stone", "oak", "keep", "plains", "grass_block", "dirt", ("stone", "andesite", "tuff"), ("stone_bricks", "polished_andesite"), ("cobblestone", "andesite"), "stone_brick", "yellow", ("red", "yellow"), "bread", {"grass": "#8FBF62", "leaf": "#6FA84F"}),
        ("cinematic", "shine", "golden_hour"), ("King's Court", "Triều Đình")),
    "jungle": _p("jungle dinosaur jurassic khủng_long rainforest rain_forest maya mayan aztec inca forest swamp rừng rừng_rậm rừng_già nhiệt_đới", "jungle", "stone", "leaf", "verdigris moss gold linen leaf",
        (("canopy_spear", "spear", {}, "Canopy Spear", "Giáo Tán Rừng"), ("idol_axe", "axe", {"style": "double"}, "Idol Axe", "Rìu Thần Tượng")),
        ("canopy", "leaf", "antlers", "leaf", "Canopy", "Tán Rừng"), ("thrust", "claw", "leaf", "gather"), ("firefly_jar", "Jungle Glow Jar", "Lọ Sáng Rừng Sâu"),
        ("Itzel", dict(skin="deep", hair={"style": "braids", "color": "black"}, headwear="diadem", clothes={"style": "tunic", "color": "moss", "trim": "gold"}, background="forest", lashes=True),
         "The stones remember every footstep. Walk kindly, and they may open for you.", "Đá ở đây nhớ từng bước chân. Đi nhẹ thôi, biết đâu chúng sẽ mở lối cho bạn."),
        _land("reed", "ruin", "jungle", "temple", "jungle", "grass_block", "dirt", ("stone", "tuff", "mossy_cobblestone"), ("mossy_stone_bricks", "stone_bricks"), ("mossy_cobblestone", "coarse_dirt"), "mossy_stone_brick", "lime", ("green", "yellow"), "fruit", {"grass": "#59C93C", "leaf": "#30BB0B"}),
        ("wipe", "swing", "storm"), ("Jungle Temple", "Đền Rừng Sâu")),
    "sakura": _p("sakura japanese anime asian samurai ninja shrine pagoda tea trà hoa_anh_đào cây_anh_đào anh_đào võ_sĩ", "royal", "lacquer", "blossom", "gold burgundy blood paper petal",
        (("blossom_katana", "katana", {}, "Blossom Katana", "Katana Hoa Anh Đào"), ("crane_fan", "fan", {}, "Crane Fan", "Quạt Hạc")),
        ("crane", "scale", "kabuto", "feather", "Crane", "Hạc Trắng"), ("slash", "spin", "petal", "gather"), ("bell", "Shrine Bell", "Chuông Đền"),
        ("Mai", dict(skin="fair", hair={"style": "bun", "color": "black"}, clothes={"style": "kimono", "color": "blood", "trim": "gold"}, background="temple", lashes=True),
         "Come in from the rain. The kettle has just started to sing.", "Mời bạn vào kẻo ướt. Ấm nước vừa reo đấy."),
        _land("sakura", "oriental", "cherry", "pagoda", "cherry_grove", "grass_block", "dirt", ("stone", "andesite", "tuff"), ("polished_andesite", "stone_bricks"), ("gravel", "andesite"), "stone_brick", "pink", ("red", "white"), "gifts", {"grass": "#A7CE72", "leaf": "#7FB069"}, "shrine"),
        ("wipe", "wave", "golden_hour"), ("Blossom Shrine", "Đền Anh Đào")),
    "undersea": _p("atlantis underwater undersea mermaid submerged sunken poseidon neptune aquarium coral reef thủy_cung long_cung tiên_cá nàng_tiên_cá", "summer", "fantasy", "wave", "verdigris #123E63 coral paper teal",
        (("tide_blade", "trident", {}, "Tide Trident", "Đinh Ba Thủy Triều"), ("pearl_staff", "staff", {"style": "ring"}, "Pearl Staff", "Trượng Ngọc Trai")),
        ("abyss", "scale", "finned", "fin", "Abyss", "Vực Sâu"), ("lance", "circle", "drop", "gather"), ("orb", "Sea Pearl", "Ngọc Biển"),
        ("Nerida", dict(kind="elf", skin="frost", hair={"style": "long", "color": "teal"}, headwear="diadem", clothes={"style": "robe", "color": "teal", "trim": "gold"}, background="sea", lashes=True),
         "Mind the glass, it has held the sea back for a thousand years. Will you help us keep it so?", "Cẩn thận tấm kính, nó đã giữ biển ngoài kia cả nghìn năm. Bạn giúp chúng tôi giữ tiếp nhé?"),
        _land("undersea", "sunken", "coral", "temple", "lukewarm_ocean", "sand", "sandstone", ("prismarine", "stone", "dark_prismarine"), ("prismarine_bricks", "smooth_quartz"), ("smooth_sandstone", "sandstone"), "prismarine_brick", "cyan", ("cyan", "white"), "fish", {"grass": "#6FC7A8", "leaf": "#5FB59A", "water": "#3FA7DD"}, "top", "#0E3A5C"),
        ("vignette", "wave", "void"), ("Sunken City", "Thành Phố Dưới Biển")),
    "vietnam": _p("vietnam vietnamese phố_cổ đèn_lồng miền_tây sông_nước chợ_nổi áo_dài cố_đô lantern_town floating_market paper_lanterns chợ_đêm night_market street_food làng_quê_việt_nam tết tết_nguyên_đán hoa_mai hoa_đào trung_thu tết_trung_thu mid_autumn mid_autumn_festival cây_đa giếng_nước", "autumn", "lacquer", "blossom", "wood burgundy blood paper gold",
        (("bamboo_spear", "spear", {}, "Bamboo Spear", "Giáo Tre"), ("lotus_fan", "fan", {}, "Lotus Fan", "Quạt Hoa Sen")),
        ("lotus", "cloth", "conical", "feather", "Lotus", "Hoa Sen"), ("thrust", "spin", "petal", "gather"), ("firefly_jar", "River Lantern", "Hoa Đăng"),
        ("Lan", dict(skin="fair", hair={"style": "long", "color": "black"}, headwear="straw_hat", clothes={"style": "robe", "color": "blood", "trim": "gold"}, background="rays", lashes=True),
         "Every lantern on this river carries somebody's wish. What will yours be?", "Mỗi chiếc hoa đăng trên sông chở một điều ước. Còn bạn, bạn ước gì?"),
        _land("hoian", "hoian", "palm", "covered bridge", "river", "grass_block", "dirt", ("stone", "andesite", "tuff"), ("stone_bricks", "bricks"), ("bricks", "andesite"), "stone_brick", "yellow", ("red", "yellow"), "fruit", {"grass": "#8FBF55", "leaf": "#5FA04A"}, "shrine", "#F3D9B4", extra=("village",), things=("lanterns",)),
        ("wipe", "wave", "golden_hour"), ("Lantern Quay", "Bến Đèn Lồng")),
    "xianxia": _p("xianxia wuxia cultivation immortal sect chinese dynasty murim tu_tiên tiên_hiệp kiếm_hiệp cổ_trang tam_quốc tông_môn võ_lâm giang_hồ tiên_giới môn_phái", "royal", "lacquer", "moon", "gold night teal paper ice",
        (("cloud_sword", "sword", {}, "Cloud Sword", "Vân Kiếm"), ("spirit_brush", "wand", {}, "Spirit Brush", "Linh Bút")),
        ("azure", "cloth", "crown", "drape", "Azure Sect", "Thanh Vân"), ("lance", "circle", "feather", "gather"), ("flask", "Spirit Pill Flask", "Bình Linh Đan"),
        ("Bai", dict(skin="fair", hair={"style": "long", "color": "white"}, beard="long", clothes={"style": "robe", "color": "paper", "trim": "teal"}, background="temple"),
         "Ten thousand steps lead up to the gate. You have taken the first. Breathe.", "Vạn bậc thang mới tới sơn môn. Bạn vừa bước bậc đầu tiên. Hít thở đi."),
        _land("sakura", "elven", "cherry", "pagoda", "cherry_grove", "grass_block", "dirt", ("calcite", "stone", "andesite"), ("polished_diorite", "calcite"), ("calcite", "andesite"), "diorite", "light_blue", ("light_blue", "white"), "potions", {"grass": "#8CC79A", "leaf": "#6FB08A"}, "shrine", "#D3E6EE", ground=("mountain",), things=("floating rocks",)),
        ("wipe", "wave", "aurora"), ("Azure Cloud Sect", "Thanh Vân Tông")),
    "viking": _p("viking vikings norse longship longships longhouse valhalla odin thor ragnarok bắc_âu", "winter", "stone", "anchor", "brass wood blood linen ice",
        (("raider_axe", "axe", {"style": "double"}, "Raider Axe", "Rìu Chiến Binh"), ("thunder_hammer", "hammer", {}, "Thunder Hammer", "Búa Sấm")),
        ("raider", "scale", "horned", "cape", "Raider", "Chiến Binh"), ("spin", "smash", "bolt", "gather"), ("rune", "Rune Stone", "Đá Cổ Tự"),
        ("Astrid", dict(skin="pale", hair={"style": "braids", "color": "blond"}, clothes={"style": "coat", "color": "wood", "trim": "blood"}, extras=["scar"], background="snow", lashes=True),
         "The ship leaves with the tide. Bring an axe, a coat, and one good story.", "Thuyền rời bến theo con nước. Mang theo rìu, áo ấm và một câu chuyện hay."),
        _land("nordic", "farm", "fir", "longhouse", "taiga", "grass_block", "dirt", ("stone", "andesite", "tuff"), ("spruce_planks", "cobblestone"), ("gravel", "coarse_dirt"), "cobblestone", "yellow", ("red", "white"), "fish", {"grass": "#86A66A", "leaf": "#5E8C6A"}, "brazier", "#C3D2DC", ground=("harbour",)),
        ("wipe", "shake", "storm"), ("Longship Bay", "Vịnh Thuyền Rồng")),
    "western": _p("western cowboy cowboys saloon sheriff wild_west outlaw gold_rush ranch texas miền_viễn_tây viễn_tây cao_bồi miền_tây_cao_bồi miền_tây_hoang_dã", "desert", "parchment", "star", "brass wood autumn linen gold",
        (("sheriff_revolver", "pistol", {}, "Sheriff's Revolver", "Súng Cảnh Trưởng"), ("ranch_axe", "axe", {}, "Ranch Axe", "Rìu Nông Trại")),
        ("sheriff", "cloth", "cowboy", "cape", "Sheriff", "Cảnh Trưởng"), ("shot", "slash", "sand", "gather"), ("medal", "Tin Star", "Huy Hiệu Sao"),
        ("Dusty", dict(skin="tan", hair={"style": "short", "color": "brown"}, beard="moustache", headwear="bandana", clothes={"style": "coat", "color": "wood", "trim": "autumn"}, background="rays"),
         "Leave the guns at the door and the dust on the mat. What are you drinking?", "Súng để ngoài cửa, bụi phủi ngoài thềm. Uống gì nào bạn?"),
        _land("western", "western", "saguaro", "saloon", "badlands", "red_sand", "terracotta", ("terracotta", "orange_terracotta", "red_terracotta"), ("spruce_planks", "coarse_dirt"), ("coarse_dirt", "red_sandstone"), "red_sandstone", "orange", ("red", "white"), "tools", {"grass": "#B59C5A", "leaf": "#8F9A4A"}, sky="#F3CFA2"),
        ("wipe", "shine", "golden_hour"), ("Dry Creek", "Suối Khô")),
    "candy": _p("candy candyland sweets sweet lollipop cake cakes gingerbread chocolate donut bakery kawaii kẹo kẹo_ngọt bánh_kẹo bánh_kem bánh_ngọt socola sô_cô_la", "spring", "fantasy", "star", "petal violet petal paper ice",
        (("candy_cane", "staff", {"style": "crook"}, "Candy Cane", "Gậy Kẹo"), ("frosting_blade", "rapier", {}, "Frosting Rapier", "Kiếm Kem Tươi")),
        ("sugar", "cloth", "crown", "petal", "Sugar", "Đường Phèn"), ("burst", "slash", "star", "gather"), ("gem", "Gumdrop", "Kẹo Dẻo"),
        ("Pralina", dict(skin="fair", hair={"style": "curly", "color": "chestnut"}, headwear="crown", clothes={"style": "apron", "color": "petal", "trim": "paper"}, background="plain", lashes=True, blush="petal"),
         "Please do not eat the houses. The fence is fine, I bake a new one every day.", "Xin đừng ăn mấy căn nhà. Hàng rào thì được, ngày nào tôi cũng nướng cái mới."),
        _land("candy", "candy", "lollipop", "cake", "cherry_grove", "pink_wool", "white_wool", ("brown_terracotta", "pink_terracotta", "white_terracotta"), ("white_concrete", "pink_concrete"), ("white_terracotta", "pink_terracotta"), "diorite", "pink", ("pink", "white"), "gifts", {"grass": "#F5A9CF", "leaf": "#F28CC0"}, sky="#FFE3F0"),
        ("wipe", "rainbow", "golden_hour"), ("Sugar Island", "Đảo Kẹo Ngọt")),
    "fairytale": _p("fairytale fairy_tale fairy elf elves elven mushroom mushrooms gnome gnomes smurf storybook wonderland nấm nhà_nấm nấm_lùn cổ_tích thần_tiên xứ_sở_thần_tiên tiên_nữ", "spring", "fantasy", "moon", "wood leaf blood paper gold",
        (("spore_staff", "staff", {"style": "ring"}, "Spore Staff", "Trượng Bào Tử"), ("thorn_dagger", "dagger", {"style": "wave"}, "Thorn Dagger", "Dao Gai")),
        ("spore", "leaf", "wreath", "leaf", "Sporeling", "Bào Tử"), ("circle", "claw", "leaf", "gather"), ("firefly_jar", "Glow Jar", "Lọ Đom Đóm"),
        ("Pip", dict(kind="dwarf", skin="fair", hair={"style": "wild", "color": "white"}, beard="long", headwear="wizard_hat", clothes={"style": "tunic", "color": "leaf", "trim": "blood"}, background="forest"),
         "Knock before you enter. Half of these mushrooms are houses, the other half are lunch.", "Nhớ gõ cửa. Nửa số nấm ở đây là nhà, nửa còn lại là bữa trưa."),
        _land("mushroom", "mushroom", "toadstool", "mushroom", "flower_forest", "grass_block", "dirt", ("stone", "mossy_cobblestone", "andesite"), ("mossy_cobblestone", "moss_block"), ("coarse_dirt", "mossy_cobblestone"), "mossy_cobblestone", "orange", ("red", "white"), "harvest", {"grass": "#7CC94F", "leaf": "#58A83F"}, sky="#CFE8D6"),
        ("wipe", "wave", "golden_hour"), ("Toadstool Glen", "Thung Lũng Nấm")),
    "heaven": _p("heaven heavenly angel angels celestial divine cloud clouds olympus zeus greek thiên_thần thiên_đường thiên_đàng trên_mây mây thiên_giới thần_thánh", "royal", "minimal", "star", "gold ice gold paper gold",
        (("halo_glaive", "glaive", {}, "Halo Glaive", "Thương Hào Quang"), ("dawn_bow", "bow", {"style": "recurve"}, "Dawn Bow", "Cung Bình Minh")),
        ("seraph", "plate", "winged", "feather", "Seraph", "Thiên Sứ"), ("spin", "burst", "feather", "gather"), ("orb", "Drop of Light", "Giọt Ánh Sáng"),
        ("Seraphina", dict(skin="pale", hair={"style": "long", "color": "blond"}, headwear="diadem", clothes={"style": "robe", "color": "paper", "trim": "gold"}, background="rays", lashes=True),
         "Careful at the edge. The clouds are soft, but they do not hold everyone.", "Cẩn thận mép đảo. Mây mềm thật, nhưng không phải ai nó cũng đỡ đâu."),
        _land("cloud", "cloud", "birch", "sky gate", "meadow", "grass_block", "dirt", ("calcite", "diorite", "quartz_block"), ("smooth_quartz", "quartz_bricks"), ("smooth_quartz", "calcite"), "diorite", "light_blue", ("white", "yellow"), "flowers", {"grass": "#A9DDA0", "leaf": "#8FCB8A"}, "top", "#BFE0FA", ground=("island",), things=("clouds",)),
        ("fade", "shine", "aurora"), ("Cloud Haven", "Mây Ngàn")),
    "horror": _p("horror zombie_apocalypse scary creepy nightmare asylum hospital abandoned apocalypse apocalyptic post_apocalyptic wasteland tận_thế backrooms slender kinh_dị ma_ám rùng_rợn đáng_sợ bệnh_viện bỏ_hoang ác_mộng nhà_ma", "undead", "stone", "eye", "steel ink blood bone blood",
        (("bone_saw", "greatsword", {"style": "saw"}, "Bone Saw", "Cưa Xương"), ("old_revolver", "pistol", {}, "Old Revolver", "Súng Lục Cũ")),
        ("patient", "cloth", "hood", "tattered", "Patient Zero", "Bệnh Nhân Số 0"), ("claw", "shot", "smoke", "gather"), ("eyeball", "Glass Eye", "Mắt Thủy Tinh"),
        ("Nurse Vey", dict(kind="undead", hair={"style": "bob", "color": "black"}, clothes={"style": "apron", "color": "bone", "trim": "blood"}, background="dungeon"),
         "Visiting hours ended eleven years ago. You may stay. They all did.", "Giờ thăm bệnh đã hết từ mười một năm trước. Bạn cứ ở lại. Ai cũng ở lại cả."),
        _land("clinic", "ruin", "elder", "asylum", "swamp", "podzol", "coarse_dirt", ("deepslate", "tuff", "stone"), ("cracked_stone_bricks", "tuff_bricks"), ("gravel", "coarse_dirt"), "stone_brick", "red", ("gray", "red"), "potions", {"grass": "#5E6247", "leaf": "#4F5642"}, "hook", "#5F6670"),
        ("vignette", "glitch", "blood_moon"), ("Ward Eleven", "Khoa Số 11")),
    "holiday": _p("christmas xmas santa reindeer holiday holidays giáng_sinh noel ông_già_noel tuần_lộc", "winter", "fantasy", "flake", "gold leaf blood paper gold",
        (("candy_cane", "staff", {"style": "crook"}, "Candy Cane", "Gậy Kẹo"), ("jingle_hammer", "hammer", {}, "Jingle Hammer", "Búa Chuông")),
        ("yule", "cloth", "antlers", "cape", "Yule", "Đêm Đông"), ("burst", "smash", "flake", "gather"), ("bell", "Sleigh Bell", "Chuông Xe Trượt"),
        ("Klaus", dict(skin="fair", hair={"style": "short", "color": "white"}, beard="long", clothes={"style": "coat", "color": "blood", "trim": "paper"}, background="snow"),
         "I checked the list twice. You are on it. Which side, we discuss over cocoa.", "Tôi xem danh sách hai lần rồi, có tên bạn. Tên nằm bên nào thì uống ca cao rồi nói."),
        _land("nordic", "nordic", "fir", "holiday tree", "snowy_plains", "snow_block", "dirt", ("stone", "andesite", "calcite"), ("stone_bricks", "polished_andesite"), ("cobblestone", "gravel"), "stone_brick", "red", ("red", "white"), "gifts", {"grass": "#9FC0B0", "leaf": "#3F7A52"}, extra=("market",)),
        ("freeze", "shine", "aurora"), ("Yule Market", "Chợ Giáng Sinh")),
    "neutral": _p("village town cottage cozy ấm_cúng ấm_áp rustic countryside farm nông_trại trang_trại đồng_quê làng_quê adventure rpg fantasy medieval survival sinh_tồn lobby spawn hub làng", "neutral", "fantasy", "star", "gold ink gold paper gold",
        (("wayfarer_sword", "sword", {}, "Wayfarer Sword", "Kiếm Lữ Khách"), ("oak_bow", "bow", {"style": "recurve"}, "Oak Bow", "Cung Gỗ Sồi")),
        ("wayfarer", "plate", "winged", "cape", "Wayfarer", "Lữ Khách"), ("slash", "burst", "star", "gather"), ("compass", "Pocket Compass", "La Bàn Bỏ Túi"),
        ("Tom", dict(hair={"style": "short", "color": "brown"}, beard="stubble", clothes={"style": "tunic", "color": "wood", "trim": "gold"}, background="garden"),
         "New here? Everyone was, once. The road starts at the gate and ends where you like.", "Mới đến à? Ai cũng từng thế. Đường bắt đầu từ cổng, kết thúc ở đâu tùy bạn."),
        _land("harvest", "stone", "oak", "tree", "plains", "grass_block", "dirt", ("stone", "andesite", "tuff"), ("stone_bricks", "andesite"), ("cobblestone", "gravel"), "stone_brick", "light_blue", ("red", "white"), "bread", {"grass": "#8FBF62", "leaf": "#6FA84F"}),
        ("fade", "shine", "golden_hour"), ("Wayfarer's Rest", "Trạm Lữ Khách")),
}

# A working harbour: people, boats and boards, no palms of a holiday island and no pirates nobody asked for. It is the setting "summer" in other
# clothes; mckit_themes.resolve takes it when the wish names a harbour and none of SUMMER_WORDS.
HARBOUR = _p("", "summer", "timber", "anchor", "wood royal coral linen gold",
    (("harbour_trident", "trident", {}, "Harbour Trident", "Đinh Ba Bến Cảng"), ("anchor_maul", "anchor", {}, "Anchor Maul", "Búa Mỏ Neo")),
    ("tide", "scale", "finned", "fin", "Tide", "Thủy Triều"), ("lance", "smash", "drop", "gather"), ("compass", "Pocket Compass", "La Bàn Bỏ Túi"),
    ("Marin", dict(skin="tan", hair={"style": "short", "color": "white"}, beard="full", headwear="cap", clothes={"style": "coat", "color": "royal", "trim": "gold"}, background="sea"),
     "The boats are in and the kettle is on. Take a walk along the quay.", "Thuyền về cả rồi, ấm nước cũng vừa sôi. Dạo một vòng cầu cảng đi!"),
    _land("harbour", "farm", "birch", "lighthouse", "beach", "grass_block", "sand", ("stone", "andesite", "tuff"), ("smooth_sandstone", "stone_bricks"), ("gravel", "coarse_dirt"), "stone_brick", "light_blue", ("light_blue", "white"), "fish", {"grass": "#86BC62", "leaf": "#6BA550"}),
    ("wipe", "wave", "golden_hour"), ("Harbour Town", "Phố Cảng"))
HARBOUR["lost"] = ("bell", "Ship Bell", "Chuông Tàu")
SUMMER_WORDS = "summer beach tropical coral hè mùa_hè bãi_biển dừa cây_dừa nắng_vàng sóng_biển đảo_hoang"

# What the first quest lets players look for: (drawing of pack_items, English, Vietnamese). Never the thing the shop sells under "trinket":
# a player who bought four of those wondered why the quest still said 0 of 5.
LOST = {
    "spring": ("feather", "Songbird Feather", "Lông Chim Sẻ"), "summer": ("hourglass", "Sand Glass", "Đồng Hồ Cát"), "autumn": ("bell", "Cow Bell", "Chuông Bò"), "winter": ("feather", "Snow Owl Feather", "Lông Cú Tuyết"),
    "desert": ("gem", "Desert Ruby", "Hồng Ngọc Sa Mạc"), "pirate": ("gem", "Stolen Ruby", "Viên Ngọc Bị Cướp"), "undead": ("hourglass", "Stopped Hourglass", "Đồng Hồ Cát Đã Ngừng"), "infernal": ("rune", "Fire Stone", "Đá Khắc Lửa"),
    "arcane": ("tome", "Runaway Book", "Sách Bỏ Trốn"), "tech": ("orb", "Power Cell", "Pin Năng Lượng"), "cyberpunk": ("orb", "Data Core", "Lõi Dữ Liệu"), "royal": ("gem", "Crown Jewel", "Ngọc Vương Miện"),
    "jungle": ("gem", "Temple Jade", "Ngọc Bích Cổ"), "sakura": ("scroll", "Prayer Scroll", "Cuộn Giấy Cầu An"), "undersea": ("compass", "Sunken Compass", "La Bàn Đáy Biển"), "vietnam": ("bell", "Bronze Bell", "Chuông Đồng"),
    "xianxia": ("scroll", "Torn Sword Manual", "Kiếm Phổ Rách"), "viking": ("feather", "Raven Feather", "Lông Quạ"), "western": ("gem", "Gold Nugget", "Cục Vàng"), "candy": ("heart", "Candy Heart", "Kẹo Trái Tim"),
    "fairytale": ("bell", "Fairy Bell", "Chuông Tiên"), "heaven": ("feather", "Angel Feather", "Lông Thiên Sứ"), "horror": ("tome", "Patient File", "Bệnh Án"), "holiday": ("globe", "Snow Globe", "Quả Cầu Tuyết"),
    "neutral": ("tome", "Travel Diary", "Nhật Ký Lữ Khách"),
}


def _host(name, hair, cloth, *line, **more):
    """hair and cloth as "style colour" and "style colour trim"."""
    (cut, shade), (style, colour, trim) = hair.split(), cloth.split()
    return name, dict(hair={"style": cut, "color": shade}, clothes={"style": style, "color": colour, "trim": trim}, **more), *line


# Who else lives there: the innkeeper with a line of his own, and two people behind the stalls who open the shop.
HOSTS = {
    "spring": (_host("Linnea", "bun blond", "apron leaf paper", "Tea is on the table, beds are up the stairs. The cat sleeps in all of them.", "Trà trên bàn, giường trên lầu. Con mèo nằm giường nào cũng được, bạn thì chọn một thôi."),
               _host("Basil", "short brown", "apron wood leaf", beard="stubble"), _host("Poppy", "braids ginger", "tunic petal leaf", lashes=True)),
    "summer": (_host("Lani", "long black", "plain coral sand", "Shoes off, feet up. In the beds upstairs you hear the sea all night.", "Bỏ dép ra, gác chân lên. Ngủ phòng trên lầu nghe sóng cả đêm.", skin="tan", lashes=True),
               _host("Nalu", "curly black", "plain sand teal", skin="tan"), _host("Finn", "wild blond", "plain teal paper", headwear="cap")),
    "autumn": (_host("Hazel", "bun chestnut", "apron pumpkin paper", "The soup is on and the bread is cut. Beds are upstairs, mind the third step.", "Súp đang nóng, bánh mì vừa cắt. Giường trên lầu, coi chừng bậc thứ ba.", lashes=True),
               _host("Alder", "short ginger", "coat wood autumn", beard="full"), _host("Wren", "bob brown", "scarf autumn wood", lashes=True)),
    "winter": (_host("Halla", "braids blond", "coat blood paper", "Shake off the snow and sit by the fire. The beds upstairs are warm already.", "Phủi tuyết đi rồi ngồi cạnh bếp lửa. Giường trên lầu ấm sẵn rồi.", skin="pale", lashes=True),
               _host("Eirik", "wild ginger", "coat wood ice", beard="full"), _host("Nils", "short brown", "scarf ice night", headwear="hood")),
    "desert": (_host("Omar", "short black", "robe sand brass", "Sit. Nobody here talks business before the second cup.", "Ngồi đi. Ở đây chưa cạn chén trà thứ hai thì chưa ai bàn chuyện làm ăn.", skin="tan", beard="full"),
               _host("Layla", "long black", "robe burgundy brass", skin="tan", lashes=True), _host("Yusuf", "short black", "robe teal sand", skin="deep", beard="goatee")),
    "pirate": (_host("Ned", "wild white", "apron wood paper", "No swords on the tables, no songs after midnight. Nobody keeps either rule.", "Không để gươm lên bàn, không hát sau nửa đêm. Chẳng ai giữ điều nào cả.", beard="full"),
               _host("Rosa", "curly black", "coat teal brass", skin="tan", headwear="bandana", lashes=True), _host("Jory", "short ginger", "plain linen blood", headwear="cap")),
    "undead": (_host("Morwen", "long white", "robe ink bone", "The beds upstairs are quiet. Very quiet. Breakfast is for those who still eat.", "Giường trên lầu yên tĩnh lắm. Rất yên tĩnh. Bữa sáng chỉ dành cho ai còn ăn được.", kind="undead", lashes=True),
               _host("Silas", "short black", "coat obsidian bone", kind="undead"), _host("Agnes", "bun white", "robe moss bone", kind="undead", lashes=True)),
    "infernal": (_host("Brakka", "braids black", "apron wood magma", "The stew is hot, the chairs are hotter. Do not lean on the wall.", "Món hầm nóng, ghế còn nóng hơn. Đừng dựa vào tường nhé.", kind="orc", skin="orc", lashes=True),
                 _host("Dorn", "wild ginger", "apron steel magma", kind="dwarf", beard="full"), _host("Grisha", "short black", "armour obsidian magma", kind="orc", skin="orc")),
    "arcane": (_host("Fennel", "curly ginger", "apron teal gold", "The kettle fills itself. Do not thank it, it gets proud.", "Ấm trà tự đầy lại. Đừng khen, nó lại làm cao.", headwear="wizard_hat"),
               _host("Tobias", "short white", "robe night gold", beard="long"), _host("Ivy", "bob black", "robe verdigris paper", lashes=True)),
    "tech": (_host("Mika", "ponytail black", "suit steel neon", "Real coffee, not the printed kind. The bunks are one deck up.", "Cà phê thật, không phải loại in ra. Giường ở tầng trên.", lashes=True),
             ("Bolt", dict(kind="robot", skin="steel", clothes={"style": "plain", "color": "steel", "trim": "gold"})), _host("Teo", "short brown", "spacesuit paper autumn", headwear="headset")),
    "cyberpunk": (_host("Nox", "bob neon", "suit ink violet", "Phones off, hoods down. What is said at this bar stays at this bar.", "Tắt máy, bỏ mũ xuống. Chuyện nói ở quầy này thì ở lại quầy này.", lashes=True),
                  _host("Rin", "ponytail black", "coat violet neon", headwear="goggles", lashes=True), _host("Dex", "short white", "coat night coral", headwear="visor")),
    "royal": (_host("Martha", "bun chestnut", "apron burgundy paper", "The guards eat on the left, the gossip sits on the right. Take your pick.", "Lính gác ăn bên trái, chuyện phiếm ngồi bên phải. Bạn chọn đi.", lashes=True),
              _host("Walter", "short white", "tunic royal gold", beard="moustache"), _host("Elinor", "long blond", "tunic leaf gold", lashes=True)),
    "jungle": (_host("Nayeli", "long black", "tunic blood gold", "Cocoa, hot and bitter. It keeps even the mosquitoes polite.", "Ca cao nóng và đắng. Uống vào thì muỗi cũng phải lịch sự.", skin="deep", lashes=True),
               _host("Mateo", "short black", "tunic wood leaf", skin="deep"), _host("Citlali", "braids black", "robe teal gold", skin="deep", lashes=True)),
    "sakura": (_host("Hana", "bun black", "kimono petal paper", "Shoes by the door, please. When the kettle stops singing, the tea is ready.", "Bạn để giày ngoài cửa nhé. Ấm nước hết reo là có trà.", lashes=True),
               _host("Kenji", "short black", "kimono night paper", headwear="bandana"), _host("Aki", "ponytail black", "kimono leaf gold", lashes=True)),
    "undersea": (_host("Marlo", "short white", "apron teal paper", "Everything in here is dry, even my jokes. Sit down.", "Trong này cái gì cũng khô, kể cả chuyện cười của tôi. Ngồi đi.", beard="full"),
                 _host("Perla", "long violet", "robe coral gold", kind="elf", skin="frost", lashes=True), _host("Dorian", "short teal", "robe royal silver", kind="elf", skin="frost")),
    "vietnam": (_host("Hạnh", "bun black", "robe leaf paper", "Sit down, the iced tea is free. There is an empty bed upstairs.", "Ngồi đi, trà đá miễn phí. Trên lầu còn giường trống.", lashes=True),
                _host("Tâm", "short black", "tunic wood paper", headwear="straw_hat"), _host("Thu", "long black", "robe violet paper", headwear="straw_hat", lashes=True)),
    "xianxia": (_host("Liên", "bun black", "robe petal paper", "Tea first, meditation later. Nobody reaches heaven on an empty stomach.", "Uống trà đã, tu luyện sau. Bụng đói thì chẳng lên được cõi nào.", lashes=True),
                _host("Trần", "short black", "robe wood gold", beard="moustache"), _host("Yến", "long black", "robe teal silver", lashes=True)),
    "viking": (_host("Sigrid", "bun blond", "apron wood paper", "Axes on the wall, boots by the fire. Who tells a story eats for free.", "Rìu treo lên tường, giày để cạnh bếp lửa. Ai kể chuyện thì được ăn miễn phí.", skin="pale", lashes=True),
               _host("Orm", "wild ginger", "coat steel blood", beard="full"), _host("Leif", "short blond", "tunic night wood")),
    "western": (_host("Mabel", "bun ginger", "apron paper blood", "Beans tonight. Beans tomorrow. There is a bed upstairs, if you like beans.", "Tối nay ăn đậu. Mai cũng đậu. Ai thích đậu thì trên lầu còn giường.", lashes=True),
                _host("Hank", "short brown", "plain linen wood", beard="full"), _host("Clara", "braids blond", "tunic teal paper", lashes=True)),
    "candy": (_host("Toffi", "curly ginger", "apron gold paper", "The chairs are biscuit, so sit down gently. The cocoa is real.", "Ghế làm bằng bánh quy, ngồi nhẹ thôi. Ca cao thì thật đấy.", blush="petal"),
              _host("Bonny", "ponytail blond", "apron coral paper", headwear="cap", lashes=True, blush="petal"), _host("Nugget", "short brown", "tunic violet petal")),
    "fairytale": (_host("Tilda", "bun white", "apron petal leaf", "The stairs are for small feet, the soup is for large spoons. Come in.", "Cầu thang cho chân nhỏ, súp thì cho thìa to. Vào đi.", kind="dwarf", lashes=True),
                  _host("Bramble", "wild chestnut", "tunic moss gold", kind="dwarf", beard="full"), _host("Nettle", "braids ginger", "tunic autumn leaf", kind="dwarf", lashes=True)),
    "heaven": (_host("Aurel", "short blond", "robe gold paper", "Rest as long as you like. Up here nobody rings a bell.", "Bạn nghỉ bao lâu cũng được. Trên này chẳng ai rung chuông giục đâu."),
               _host("Celeste", "long white", "robe ice silver", lashes=True), _host("Elio", "curly blond", "robe paper teal")),
    "horror": (_host("Hale", "short white", "apron paper blood", "Dinner is served. Please do not ask what it was.", "Bữa tối dọn rồi. Xin đừng hỏi nó từng là gì.", kind="undead"),
               _host("Marta", "wild black", "coat bone ink", kind="undead", lashes=True), _host("Otto", "short black", "apron steel blood", kind="undead")),
    "holiday": (_host("Nora", "curly chestnut", "apron leaf paper", "Cocoa on the left, biscuits on the right, elves under the table. Sit.", "Ca cao bên trái, bánh quy bên phải, yêu tinh dưới gầm bàn. Ngồi đi.", lashes=True),
                _host("Fritz", "short brown", "scarf blood leaf", headwear="cap", beard="moustache"), _host("Lotte", "braids blond", "coat leaf paper", lashes=True)),
    "neutral": (_host("Greta", "bun brown", "apron leaf paper", "There is soup, bread and a bed upstairs. Most journeys start better after that.", "Có súp, bánh mì và giường trên lầu. Ăn ngủ xong rồi đi đâu cũng dễ.", lashes=True),
                _host("Paul", "short brown", "apron wood paper", beard="stubble"), _host("Ella", "ponytail blond", "tunic royal paper", lashes=True)),
}
# Two kinds of animals for the market. They stay where they are, look round and make their noises.
ANIMALS = {"summer": ("parrot", "cat"), "pirate": ("parrot", "cat"), "jungle": ("parrot", "frog"), "undersea": ("turtle", "cat"), "fairytale": ("frog", "rabbit"), "heaven": ("rabbit", "parrot"), "winter": ("rabbit", "cat"), "holiday": ("rabbit", "cat"),
           "western": ("chicken", "armadillo"), "desert": ("cat", "rabbit"), "candy": ("rabbit", "cat"), "tech": ("cat", "cat"), "cyberpunk": ("cat", "cat"), "infernal": ("cat", "armadillo"), "undead": ("cat", "frog"), "horror": ("cat", "frog"), "xianxia": ("rabbit", "cat")}
# What people call the landmark on the button that takes them there.
SIGHTS = {"tree": ("Old tree", "Cây cổ thụ"), "temple": ("Temple", "Ngôi đền"), "tower": ("Tower", "Ngọn tháp"), "lighthouse": ("Lighthouse", "Ngọn hải đăng"), "pagoda": ("Pagoda", "Tháp chùa"), "keep": ("Castle", "Lâu đài"), "ruin": ("Ruined tower", "Tháp hoang"), "arena": ("Arena", "Đấu trường"),
          "spire": ("High tower", "Tòa tháp cao"), "volcano": ("Volcano", "Núi lửa"), "mushroom": ("Big mushroom", "Cây nấm lớn"), "cake": ("Birthday cake", "Bánh sinh nhật"), "longhouse": ("Longhouse", "Nhà dài"), "saloon": ("Saloon", "Quán rượu"),
          "covered bridge": ("Covered bridge", "Chùa Cầu"), "sky gate": ("Sky gate", "Cổng trời"), "holiday tree": ("Christmas tree", "Cây thông"), "asylum": ("Old hospital", "Bệnh viện cũ")}
IN_VIETNAMESE = {"Bai": "Bạch", "The Keeper": "Người Gác Mộ", "Nurse Vey": "Y tá Vey"}      # names that are words, or that Vietnamese write another way


# The way each setting lays out its map: the usual one first, then others that suit it. See map_plan.LAYOUTS.
LAYOUTS_OF = {
    "spring": ("terraces", "ring", "plaza"), "summer": ("harbour", "ring", "islets"), "autumn": ("street", "ring", "terraces"), "winter": ("terraces", "ring", "canyon"),
    "desert": ("courtyard", "canyon", "street"), "pirate": ("harbour", "islets"), "undead": ("canyon", "courtyard", "islets"), "infernal": ("canyon", "islets", "ring"),
    "arcane": ("islets", "terraces", "courtyard"), "tech": ("islets", "street", "ring"), "cyberpunk": ("street", "canyon", "islets"), "royal": ("courtyard", "terraces", "plaza"),
    "jungle": ("canyon", "ring", "terraces"), "sakura": ("terraces", "ring", "courtyard"), "undersea": ("plaza", "ring"), "vietnam": ("street", "village", "harbour", "terraces"),
    "xianxia": ("terraces", "islets", "canyon"), "viking": ("harbour",), "western": ("street", "canyon"), "candy": ("ring", "islets", "plaza"),
    "fairytale": ("ring", "plaza", "terraces"), "heaven": ("islets", "courtyard", "terraces"), "horror": ("courtyard", "canyon", "street"), "holiday": ("plaza", "street", "ring"),
    "neutral": ("plaza", "street", "terraces"),
}
# A ground that the wish names decides before the setting does. On water and below it only these work.
LAYOUTS_ON = {"harbour": ("harbour",), "undersea": ("plaza", "ring"), "cave": ("ring", "plaza"), "mountain": ("terraces", "canyon", "courtyard")}

# Names of real places. They say more than "night" or "market" do, and less than "cyberpunk" or "christmas" (GENRE).
PLACES = {
    "vietnam": "việt_nam vietnam vn hội_an hoian sài_gòn saigon hcm tphcm hồ_chí_minh hà_nội hanoi hồ_gươm hồ_tây đà_lạt dalat sa_pa sapa hạ_long halong huế đà_nẵng danang nha_trang phú_quốc vũng_tàu cần_thơ bến_tre tây_nguyên phố_đi_bộ_nguyễn_huệ nguyễn_huệ",
    "sakura": "nhật nhật_bản japan tokyo kyoto osaka nara hokkaido", "xianxia": "trung_quốc china beijing bắc_kinh thượng_hải shanghai", "desert": "ai_cập egypt cairo dubai morocco", "summer": "hawaii maldives bali", "royal": "rome", "heaven": "hy_lạp greece athens santorini",
}
GENRE = "cyberpunk cyber synthwave steampunk neon_tokyo tokyo_neon neon_city thành_phố_neon christmas xmas noel giáng_sinh halloween kinh_dị horror hải_tặc cướp_biển pirate viking tu_tiên tiên_hiệp kiếm_hiệp cổ_trang xianxia wuxia trung_thu tết_trung_thu mid_autumn mid_autumn_festival".split()
# What such a place changes on the map, as long as the wish does not say otherwise.
PLACE_LOOK = [
    ("sài_gòn saigon hcm tphcm hồ_chí_minh nguyễn_huệ phố_đi_bộ_nguyễn_huệ", {"landmark": "tower", "layout": "street"}), ("hà_nội hanoi hồ_gươm hồ_tây", {"landmark": "pagoda", "layout": "ring"}), ("huế cố_đô", {"landmark": "pagoda", "layout": "courtyard"}),
    ("đà_lạt dalat", {"ground": ["mountain"], "tree": "fir"}), ("sa_pa sapa", {"ground": ["mountain"], "layout": "terraces"}), ("hạ_long halong nha_trang phú_quốc vũng_tàu đà_nẵng danang", {"ground": ["harbour"]}),
    ("cần_thơ bến_tre", {"ground": ["harbour"], "things": ["floating market"]}), ("tokyo osaka", {"layout": "street"}), ("làng_quê làng_quê_việt_nam nông_thôn", {"layout": "village"}),
]
# Hour, weather and season colour a setting, they do not replace it. Snow the starter can lay; the rest is named together with the guide.
MODIFIERS = {
    "night": "night nights midnight nighttime đêm ban_đêm về_đêm đêm_tối tối buổi_tối trời_tối tối_trời ban_tối tối_om tối_thui", "sunset": "sunset dusk evening hoàng_hôn chiều_tà chiều_tối", "morning": "dawn sunrise bình_minh buổi_sáng sáng_sớm", "rain": "rain rainy raining mưa trời_mưa mưa_phùn mưa_rào monsoon",
    "moon": "moon full_moon moonlight moonlit trăng ánh_trăng ông_trăng trăng_sáng trăng_tròn trăng_rằm đêm_rằm đêm_trăng tối_trời_đẹp đêm_trời_đẹp trung_thu tết_trung_thu mid_autumn mid_autumn_festival", "fine sky": "trời_đẹp bầu_trời bầu_trời_đẹp beautiful_sky pretty_sky nice_sky", "blood moon": "trăng_máu đêm_trăng_máu blood_moon",
    "storm": "storm stormy thunder bão giông sấm_sét", "fog": "fog foggy mist misty sương sương_mù", "aurora": "aurora northern_lights cực_quang", "stars": "stars starry trời_sao đầy_sao", "snow": "snow snowy tuyết",
}
SKY_GUIDE = "references/living-sky.md"
MOON_SKY = "moon_festival"                                              # the living sky for a night with a moon or a fine sky; sky_moods.py has it
# These hold "tối" and have nothing to do with the hour. They stay together and are named as they were written.
NOT_THE_HOUR = {"a limit or a plain style": "tối_thiểu tối_đa tối_ưu tối_giản tối_tân tối_cao"}
# Roofs and cloth in the colour of the wish: family of blocks by dye.
ROOF_OF = {"pink": "cherry", "red": "mangrove", "orange": "acacia", "yellow": "bamboo", "lime": "waxed_oxidized_cut_copper", "light_blue": "dark_prismarine", "cyan": "warped", "purple": "purpur", "white": "smooth_quartz", "black": "polished_blackstone_brick", "light_gray": "deepslate_tile", "brown": "spruce", "gray": "deepslate_tile"}

# What the starter holds in its other parts (part, words). Special weapons count only when the setting has one of that kind.
IN_PARTS = {
    "a menu in the part dialog": "menu menus gui guis giao_diện esc esc_menu bảng_chọn thực_đơn", "a guide who talks in the part dialog": "npc npcs quest_guy", "two weapons in the part pack": "weapon weapons custom_weapons vũ_khí custom_swords item_riêng item items", "armour in the part pack": "armor armour áo_giáp giáp_trụ",
    "a HUD in the part pack": "hud thanh_máu thanh_mana mana hotbar", "a welcome title in the part shader": "title welcome chào_mừng",
}
ARMS = {"sword": "sword swords kiếm thanh_kiếm", "greatsword": "greatsword đại_kiếm", "katana": "katana katanas", "axe": "axe axes rìu", "hammer": "hammer hammers búa", "bow": "bow bows cung_tên", "crossbow": "crossbow nỏ", "spear": "spear spears giáo", "trident": "trident đinh_ba", "scythe": "scythe lưỡi_hái",
        "staff": "staff gậy_phép trượng", "wand": "wand đũa_phép", "dagger": "dagger daggers dao_găm", "shield": "shield khiên", "pistol": "gun guns pistol súng", "fan": "quạt", "spellbook": "spellbook sách_phép"}
SWORDS = ("sword", "greatsword", "katana", "scimitar", "rapier")
# The kind of server says nothing about its look. It is repeated, so that nobody believes the starter plays that way already.
KINDS = {"survival": "survival sinh_tồn smp", "RPG": "rpg mmorpg nhập_vai", "PvP": "pvp boxpvp box_pvp 1v1 1v1s 2v2 5v5 lifesteal đánh_nhau", "skyblock": "skyblock sky_block", "lobby for several games": "minigame minigames mini_game"}
# Things people ask for that no starter has: words, and the guide that has them. A guide that is not installed is not named.
ELSEWHERE = {
    "kill effect": ("kill_effect kill_effects killeffect killeffects effect_kill hiệu_ứng_kill hiệu_ứng_giết hiệu_ứng_giết_người hiệu_ứng_hạ_gục hiệu_ứng_khi_giết hiệu_ứng_pvp", "references/models-and-animation.md"),
    "boss": ("boss bosses trùm con_boss raid_boss world_boss", "references/boss-craft.md"),
    "minimap": ("minimap mini_map minimaps waypoint waypoints bản_đồ_nhỏ bản_đồ_thu_nhỏ world_map", "references/minimap-waypoints-wardrobe.md"),
    "wardrobe": ("wardrobe outfit outfits skins tủ_đồ tủ_quần_áo quần_áo trang_phục thay_đồ", "references/minimap-waypoints-wardrobe.md"),
    "furniture": ("furniture nội_thất đồ_nội_thất bộ_bàn_ghế bàn_ghế ghế_sofa bộ_sofa ghế bàn chair chairs sofa couch couches lò_sưởi fireplace ghế_bập_bênh rocking_chair giường đèn_bàn", "references/models-and-animation.md"),
    "trains": ("train trains tàu_hỏa xe_lửa", ""),
    "vehicle": ("xe_đạp xe_máy xe_hơi ô_tô car cars", ""),
    "pets and mobs": ("pet pets thú_cưng thú_nuôi vật_nuôi thú_cưỡi mount mounts mèo con_mèo mob mobs quái quái_vật", "references/models-and-animation.md"),
    "cutscene": ("cutscene cutscenes cinematic phim_cắt_cảnh cắt_cảnh camera_bay camera đoạn_phim phim_mở_đầu phim_giới_thiệu đoạn_phim_mở_đầu đoạn_phim_giới_thiệu", "references/cutscenes.md"),
    "crates": ("crate crates gacha loot_box lootbox rương_quà hòm_quà hòm_quà_may_mắn mở_hòm mở_rương quay_thưởng rương_quay_thưởng hòm_quay_thưởng vòng_quay vòng_quay_may_mắn", "references/weapons-in-hand-and-crates.md"),
    "places in the wild": ("structure structures wild_structures công_trình_tự_nhiên", "references/wild-structures.md"),
    "travel": ("cổng_dịch_chuyển dịch_chuyển teleport teleports warp warps", "references/server-from-zero.md"),
    "ready-made plugins": ("luckperms essentials essentialsx rank ranks vip mmoitems itemsadder nexo deluxemenus tab", "references/server-from-zero.md"),
    "MythicMobs": ("mythicmobs mythic mythicmob", "references/mythic-suite.md"),
    "larger letters": ("letters text chữ font phông_chữ chữ_to chữ_to_hơn bigger_text larger_text larger_letters bigger_letters", "references/dialog-skins.md"),
    "size of the map": ("bigger larger taller higher wider huge giant to_hơn lớn_hơn cao_hơn rộng_hơn", "references/map-building.md"),
    "music and sounds": ("music sound sounds nhạc âm_thanh tiếng_nhạc nhạc_nền", "references/resource-and-data-packs.md"),
    "fishing": ("câu_cá fishing", "references/server-from-zero.md"),
    "waterfall": ("waterfall waterfalls thác_nước thác", "references/map-building.md"),
    "bridge": ("bridge bridges cây_cầu cầu_gỗ cầu_đá cầu_treo chiếc_cầu", "references/map-building.md"),
    "pine trees": ("cây_thông rừng_thông pine_trees", ""),
    "wings": ("wings cánh đôi_cánh", "references/resource-and-data-packs.md"),
}
# A wish for one thing and no server look: words that count besides those of ELSEWHERE, the guide, and the file names (without version)
# of finished pieces in the table of references/project-workflow.md. "" is a thing that no finished piece shows.
ONE_THING = {
    "boss": ("", "references/boss-craft.md", ("BossStage", "mythic-bosses.zip")),
    "kill effect": ("", "references/models-and-animation.md", ("kill-effects.zip",)),
    "furniture": ("tủ kệ_sách cái_ghế cái_bàn", "references/models-and-animation.md", ("christmas-furniture.zip",)),
    "wings": ("", "references/resource-and-data-packs.md", ()),
    "cutscene": ("intro_video camera_flight camera_flights", "references/cutscenes.md", ()),
    "crates": ("", "references/weapons-in-hand-and-crates.md", ()),
    "minimap": ("", "references/minimap-waypoints-wardrobe.md", ("minimap-waypoints.zip",)),
    "wardrobe": ("", "references/minimap-waypoints-wardrobe.md", ("wardrobe.zip",)),
    "figure for an NPC": ("npc npcs", "references/models-and-animation.md", ("five-npcs.zip",)),
    "pets and mobs": ("", "references/models-and-animation.md", ()),                       # which piece depends on the animal, see SHOWN
    "places in the wild": ("", "references/wild-structures.md", ("wild.zip",)),
    "sky and weather": ("", SKY_GUIDE, ("sky.zip",)),
}
# Animals and monsters count as one thing behind "con", "a" or "my": "con rồng" is a model, "hang rồng" is a place.
CREATURES = "rồng mèo chó hổ gấu sói thỏ cáo nhện rắn chim ngựa rùa voi sư_tử phượng_hoàng kỳ_lân quái quái_vật dragon cat dog wolf bear fox rabbit spider snake bird horse turtle lion phoenix unicorn monster golem con_mèo"
SHOWN = {"five-animated-models.zip": "rồng dragon", "five-npcs.zip": "mèo con_mèo cat gấu bear thỏ rabbit"}
