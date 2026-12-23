"""Every dialog of the Four Seasons, as one description for scripts/dialog_kit.py. English and Vietnamese.

`spec()` returns the description. Positions are GUI pixels inside a 300 px wide window; see references/dialog-skins.md.
"""
import portraits
import scenery
from pack_art import Sprite, icon

SEASONS = ("spring", "summer", "autumn", "winter")
SHADE = {"spring": "#F29BB2", "summer": "#3CC9C1", "autumn": "#F2B134", "winter": "#9CCBF0"}
NAMES = {"spring": ("Spring", "Mùa Xuân"), "summer": ("Summer", "Mùa Hạ"), "autumn": ("Autumn", "Mùa Thu"), "winter": ("Winter", "Mùa Đông")}
PLACES = {"spring": ("Blossom Garden", "Vườn Hoa Anh Đào", "Cherry trees, a quiet pond and Mira's seedlings.", "Hoa anh đào, hồ nước lặng và vườn ươm của Mira."),
          "summer": ("Turquoise Cove", "Vịnh Ngọc Lam", "Warm sand, palms and Koa's fishing spot.", "Cát ấm, hàng cọ và chỗ câu cá của Koa."),
          "autumn": ("Ember Grove", "Rừng Lá Đỏ", "Falling leaves and the glow of Rowan's forge.", "Lá rơi xào xạc bên lò rèn rực lửa của Rowan."),
          "winter": ("Starfall Peak", "Đỉnh Sao Rơi", "Fresh snow, still ice and Isolde's telescope.", "Tuyết mới, hồ băng và đài thiên văn của Isolde.")}
RIM = {"spring": "petal", "summer": "teal", "autumn": "autumn", "winter": "ice"}
CLOSE = {"close": True}


def T(en, vi):
    return {"en": en, "vi": vi}


def back(to="hub", width=110):
    return {"label": T("Back", "Quay lại"), "icon": "left", "click": {"open": to}, "width": width}


def close(width=110):
    return {"label": T("Close", "Đóng"), "click": CLOSE, "width": width}


def image(picture, x, y, **more):
    return {"type": "image", "image": picture, "x": x, "y": y, **more}


def text(words, x, y, **more):
    return {"type": "text", "text": words, "x": x, "y": y, **more}


def strip(season):
    return image(scenery.strip(season), 12, 14)


def year():
    """The four header landscapes side by side: the header of pages that belong to no season."""
    out = scenery.Canvas(*scenery.STRIP)
    for i, season in enumerate(SEASONS):
        source, start = scenery.strip(season), (16, 172, 126, 190)[i]
        for y in range(out.h):
            for x in range(69):
                cell = source.px.get((start + x, y))
                if cell:
                    out.set(69 * i + x, y, cell[0], cell[1])
        if i:
            out.rect(69 * i - 1, 0, 1, out.h, "ink", 0), out.rect(69 * i, 1, 1, out.h - 2, "gold", 4)
    for x in range(out.w):
        for y, level in ((0, None), (1, 4), (out.h - 2, 2), (out.h - 1, None)):
            out.set(x, y, *(("ink", 0) if level is None else ("gold", level)))
    for y in range(out.h):
        out.set(0, y, "ink", 0), out.set(out.w - 1, y, "ink", 0)
    return image(out, 12, 14)


# ---- menus ------------------------------------------------------------------------------------
def welcome():
    """Opened by the client itself (pause screen, G key), so it cannot know the player's language: it speaks both."""
    flags = []
    for i, (label, line, lang) in enumerate((("English", "Use English here", 1), ("Tiếng Việt", "Dùng tiếng Việt", 2))):
        flags.append({"type": "card", "x": 18 + 136 * i, "y": 112, "w": 128, "h": 34, "click": {"run": "seasons:lib/language {lang:%d}" % lang}, "elements": [
            text(label, 0, 7, w=128, align="center", font="pixel", color="gold:1"), text(line, 0, 19, w=128, align="center", color="ink:3")]})
    return {"title": "Four Seasons", "languages": ["en"], "tags": ["pause_screen_additions", "quick_actions"], "size": [300, 196], "theme": "neutral",
            "external_title": {"text": "", "extra": [{"text": "Four", "color": SHADE["spring"]}, {"text": " Sea", "color": SHADE["summer"]}, {"text": "so", "color": SHADE["autumn"]}, {"text": "ns", "color": SHADE["winter"]}]},
            "elements": [year(), image(scenery.logo(), 130, 30),
                         text("Four islands, one year.", 0, 80, w=300, align="center"), text("Bốn hòn đảo, trọn một năm.", 0, 92, w=300, align="center", color="wood:2"), *flags],
            "buttons": [{"label": "Open the menu  /  Mở menu", "icon": "blossom", "click": {"open": "hub"}, "width": 220}]}


def hub():
    entries = [("map", T("Travel", "Du hành"), {"open": "travel"}, T("Sail to one of the four islands", "Đi thuyền đến một trong bốn hòn đảo")),
               ("bag", T("Petal shop", "Tiệm hoa"), {"open": "shop"}, T("Spend your petals", "Tiêu những cánh hoa bạn có")),
               ("quests", T("Quest log", "Nhiệm vụ"), {"open": "quests"}, T("What you have done and what is next", "Việc đã làm và việc tiếp theo")),
               ("card", T("Season card", "Thẻ mùa"), {"open": "card"}, T("Title, petal trail, speed and badge", "Danh hiệu, vệt hoa, tốc độ và số huy hiệu")),
               ("gift", T("Daily gifts", "Quà mỗi ngày"), {"open": "daily"}, T("One gift for every day you come back", "Mỗi ngày quay lại là một phần quà")),
               ("stars", T("Star chart", "Bản đồ sao"), {"open": "stars"}, T("Learn what the seasons teach", "Học điều bốn mùa truyền dạy"))]
    cards = []
    for i, (art, label, click, tip) in enumerate(entries):
        cards.append({"type": "card", "x": 12 + 94 * (i % 3), "y": 59 + 61 * (i // 3), "w": 88, "h": 57, "click": click, "tooltip": tip, "elements": [
            image(scenery.picture(art), 32, 8), text(label, 0, 40, w=88, align="center", font="pixel")]})
    return {"title": T("The Almanac", "Niên Lịch Bốn Mùa"), "theme": "neutral", "elements": [year(), *cards],
            "buttons": [{"label": T("How it works", "Hướng dẫn"), "icon": "book", "click": {"open": "help"}, "width": 92},
                        {"label": T("Tiếng Việt", "English"), "click": T({"run": "seasons:lib/language {lang:2}"}, {"run": "seasons:lib/language {lang:1}"}), "width": 90}, close(90)], "columns": 3}


def guide():
    return {"title": T("How it works", "Hướng dẫn"), "theme": "winter", "size": [300, 206], "elements": [
        strip("winter"), image(scenery.picture("guide"), 16, 62),
        text(T("Talk to the four people of the islands: right-click them. Mira pays in petals when you help her.",
               "Hãy trò chuyện với bốn cư dân trên đảo: bấm chuột phải vào họ. Giúp Mira, bạn sẽ được trả công bằng cánh hoa."), 48, 62, w=236),
        text(T("Spend petals in the shop. New islands and finished quests give stars for the star chart.",
               "Dùng cánh hoa để mua đồ trong tiệm. Đến đảo mới và xong nhiệm vụ thì được thêm sao cho bản đồ sao."), 48, 102, w=236),
        text(T("Open this menu with Esc or the Quick Actions key (G by default).", "Mở menu bằng phím Esc hoặc phím Thao Tác Nhanh (mặc định là G)."), 48, 142, w=236, color="wood:2")],
        "buttons": [back()]}


def travel():
    parts = [image(scenery.travel_map(), 12, 17)]
    for season, (x, y) in scenery.SPOTS.items():
        en, vi, tip_en, tip_vi = PLACES[season]
        left, top = 12 + x - 48, 17 + y
        parts.append({"type": "card", "x": left, "y": top + 22, "w": 96, "h": 14, "elements": [text(T(en, vi), 0, 4, w=96, align="center", font="pixel", plain=False)]})
        parts.append({"type": "hotspot", "x": left, "y": max(59, top - 22), "w": 96, "h": top + 36 - max(59, top - 22), "color": SHADE[season], "plain": T(f"» {en}", f"» {vi}"),
                      "click": {"run": 'seasons:travel/go {season:"%s"}' % season}, "tooltip": T({"text": tip_en}, {"text": tip_vi})})
    return {"title": T("Travel", "Du hành"), "theme": "neutral", "margin": 7, "elements": parts, "buttons": [back(width=120)]}


# ---- people -----------------------------------------------------------------------------------
PEOPLE = {"mira": ("spring", T("Mira, the gardener", "Mira, người làm vườn"), "pink_tulip"), "koa": ("summer", T("Koa, the fisher", "Koa, người đánh cá"), "tropical_fish"),
          "rowan": ("autumn", T("Rowan, the smith", "Rowan, thợ rèn"), "iron_ingot"), "isolde": ("winter", T("Isolde, the astronomer", "Isolde, nhà thiên văn"), "amethyst_shard")}


def talk(who, mood, words, *choices):
    season, title, base = PEOPLE[who]
    return {"title": title, "theme": season, "size": [300, 199], "elements": [
        strip(season), {"type": "portrait", "character": who, "mood": mood, "x": 12, "y": 57, "base": f"minecraft:{base}"},
        {"type": "bubble", "x": 79, "y": 57, "w": 209, "h": 72}, text({"en": who.capitalize(), "vi": who.capitalize()}, 95, 61, font="pixel", color=f"{RIM[season]}:1", plain=False), {"type": "hotspot", "x": 86, "y": 70, "w": 200, "h": 56, "click": {"run": "seasons:ui/skip"}},
        {"type": "typed", "x": 95, "y": 73, "w": 186, "h": 52, "text": words}],
        "columns": 1, "buttons": [{"label": label, "icon": mark, "click": click, "width": 276} for label, click, mark in choices],
        "exit": {"label": T("Goodbye", "Tạm biệt"), "click": CLOSE, "width": 120}}


def go(page):
    return {"open": page}


def run(function):
    return {"run": f"seasons:{function}"}


def conversations():
    shop = (T("Visit the shop", "Ghé tiệm hoa"), go("shop"), "petals")
    return {
        "mira/greet": talk("mira", "calm", T("Oh, a visitor! Careful, the soil is still soft. I planted a seed last autumn and it simply refuses to wake up.",
                                             "Ồ, có khách! Cẩn thận nhé, đất còn mềm lắm. Mùa thu năm ngoái tôi gieo một hạt giống mà nó nhất quyết không chịu thức dậy."),
                           (T("Can I help?", "Tôi giúp được gì không?"), go("mira/offer"), "quest"), (T("Who are you?", "Cô là ai?"), go("mira/who"), "blossom")),
        "mira/who": talk("mira", "happy", T("I'm Mira. I look after everything that blooms here. Koa has his fish, Rowan has his forge, Isolde has her stars. I have dirt under my nails.",
                                            "Tôi là Mira, chăm mọi thứ biết nở hoa ở đây. Koa có đàn cá, Rowan có lò rèn, Isolde có những vì sao. Còn tôi thì có đất dính đầy móng tay."),
                         (T("And that sleepy seed?", "Thế còn hạt giống ngủ quên?"), go("mira/offer"), "quest")),
        "mira/offer": talk("mira", "worried", T("Three fallen blossoms still hold some morning light. Bring them to me and we can wake the seed together. I pay up to 40 petals.",
                                                "Có ba bông hoa rụng vẫn còn giữ chút nắng sớm. Mang chúng về đây, chúng ta sẽ cùng đánh thức hạt giống. Tôi trả tới 40 cánh hoa."),
                           (T("I'll find them", "Để tôi đi tìm"), run("mira/accept"), "check"), (T("Let me think", "Để tôi nghĩ đã"), go("mira/greet"), "left")),
        "mira/accepted": talk("mira", "happy", T("Wonderful! Look for three pink sparkles around the garden and right-click them. I'll warm up the soil.",
                                                 "Tuyệt quá! Hãy tìm ba chỗ lấp lánh màu hồng quanh vườn rồi bấm chuột phải. Tôi sẽ ủ ấm đất trước."),
                              (T("On my way", "Tôi đi đây"), CLOSE, "right")),
        "mira/progress": talk("mira", "calm", T("Still looking? They sparkle pink, and one of them loves the water. Your quest log knows how many you have.",
                                                "Vẫn đang tìm à? Chúng lấp lánh màu hồng, có một bông rất thích nước. Sổ nhiệm vụ ghi sẵn bạn đã tìm được mấy bông rồi đấy."),
                              (T("Open the quest log", "Mở sổ nhiệm vụ"), go("quests"), "book"), (T("Keep looking", "Tìm tiếp"), CLOSE, "right")),
        "mira/plant": talk("mira", "happy", T("All three! Look, the seed is stirring. You carried the light, so you choose: where should it grow?",
                                              "Đủ cả ba! Nhìn kìa, hạt giống đang cựa mình. Bạn mang nắng về nên bạn được chọn: gieo nó ở đâu đây?"),
                           (T("By the quiet pond (40 petals)", "Bên hồ nước lặng (40 cánh hoa)"), run("mira/finish_pond"), "drop"),
                           (T("On the windy hill (25 petals and a sapling)", "Trên đồi lộng gió (25 cánh hoa và cây con)"), run("mira/finish_hill"), "leaf")),
        "mira/end_pond": talk("mira", "happy", T("It will drink the moonlight there. Thank you, friend. Here are 40 petals, and a star for your chart. Come back to see it bloom!",
                                                 "Ở đó nó sẽ được uống ánh trăng. Cảm ơn bạn nhé. Đây là 40 cánh hoa và một ngôi sao cho bản đồ của bạn. Nhớ quay lại xem nó nở!"), shop),
        "mira/end_hill": talk("mira", "happy", T("Brave little seed! The wind will tell everyone about it. Take 25 petals, a star and this cherry sapling to plant at home.",
                                                 "Hạt giống dũng cảm! Gió sẽ kể cho mọi người nghe về nó. Tặng bạn 25 cánh hoa, một ngôi sao và cây anh đào con này để trồng ở nhà."), shop),
        "mira/after_pond": talk("mira", "calm", T("Shh. The sapling by the pond grew a new leaf last night. The frogs are very proud.",
                                                  "Suỵt. Đêm qua cây con bên hồ vừa nhú thêm một chiếc lá. Mấy chú ếch tự hào lắm."), shop),
        "mira/after_hill": talk("mira", "calm", T("Did you see it from the path? Our tree waves at every ship that passes the island.",
                                                  "Đứng từ lối đi bạn có thấy không? Cây của chúng ta vẫy chào mọi con tàu đi ngang đảo."), shop),
        "koa/greet": talk("koa", "happy", T("Hey hey! The tide brings something new every day. I keep the best finds for people who come back.",
                                            "Chào chào! Ngày nào thủy triều cũng mang tới món mới. Tôi để dành đồ tốt nhất cho ai chịu quay lại."),
                          (T("What did the tide bring?", "Hôm nay có gì nào?"), go("daily"), "star"), (T("Any fishing advice?", "Có mẹo câu cá nào không?"), go("koa/tip"), "drop")),
        "koa/tip": talk("koa", "calm", T("Fish when it rains, and leave the sky open above the water. And never tell Rowan where the good spot is. He sings.",
                                         "Câu lúc trời mưa, và để mặt nước thoáng, đừng che trời. Còn nữa, đừng chỉ cho Rowan chỗ câu ngon. Ổng hay hát lắm."),
                        (T("Your secret is safe", "Tôi sẽ giữ kín"), go("koa/greet"), "check")),
        "rowan/greet": talk("rowan", "calm", T("Mind the sparks. I forge, Mira sells, everybody is happy. Except the anvil. The anvil is never happy.",
                                               "Coi chừng tàn lửa. Tôi rèn, Mira bán, ai cũng vui. Trừ cái đe. Cái đe thì chẳng bao giờ vui cả."),
                            (T("Show me the goods", "Cho tôi xem hàng"), go("shop"), "bag"), (T("Why so grumpy, anvil?", "Sao cái đe lại buồn?"), go("rowan/anvil"), "anvil")),
        "rowan/anvil": talk("rowan", "worried", T("Hit one thing ten thousand times and see how it looks at you. I bake it a pumpkin pie every autumn. It helps a little.",
                                                  "Cứ đập một thứ mười ngàn lần thử xem nó nhìn mình thế nào. Mùa thu nào tôi cũng nướng cho nó cái bánh bí ngô. Cũng đỡ được chút."),
                            (T("That is oddly kind", "Dễ thương ghê"), go("rowan/greet"), "heart")),
        "isolde/greet": talk("isolde", "calm", T("Quiet, please, the comets are shy. You carry a few stars of your own, did you know? I can show you what they are for.",
                                                 "Khẽ thôi, sao chổi nhát lắm. Bạn cũng đang mang vài ngôi sao đấy, biết không? Để tôi chỉ cho bạn chúng dùng làm gì."),
                             (T("Read my stars", "Xem sao cho tôi"), go("stars"), "star"), (T("Shy comets?", "Sao chổi mà nhát?"), go("isolde/comet"), "flake")),
        "isolde/comet": talk("isolde", "happy", T("Three came by last winter. Each left when someone sneezed. I have named the last one after you, just in case you come back.",
                                                  "Mùa đông trước có ba ngôi ghé qua. Ngôi nào cũng bỏ đi vì có người hắt hơi. Tôi đặt tên ngôi cuối theo tên bạn, lỡ đâu bạn quay lại."),
                             (T("I am honoured", "Thật vinh hạnh"), go("isolde/greet"), "star")),
    }


# ---- shop -------------------------------------------------------------------------------------
PRICES = (15, 20, 30, 45)
WARES = [("crown", "spring", T("Blossom Crown", "Vương Miện Hoa"), T("Smells of April.", "Thơm mùi tháng Tư."), "flowering_azalea", {"equippable": {"slot": "head"}, "max_stack_size": 1}),
         ("rod", "summer", T("Koa's Lucky Rod", "Cần Câu May Mắn"), T("Lure III, Luck of the Sea III.", "Nhử Mồi III, May Mắn III."), "fishing_rod", {"enchantments": {"minecraft:lure": 3, "minecraft:luck_of_the_sea": 3}}),
         ("pick", "autumn", T("Rowan's Ember Pick", "Cuốc Than Hồng"), T("Efficiency V, never breaks.", "Hiệu Suất V, không bao giờ hỏng."), "golden_pickaxe", {"enchantments": {"minecraft:efficiency": 5}, "unbreakable": {}}),
         ("glass", "winter", T("Isolde's Star Glass", "Ống Nhòm Sao"), T("It found three comets.", "Từng thấy ba ngôi sao chổi."), "spyglass", {"enchantment_glint_override": True})]


def ware(lang, i):
    """The item exactly as the shop hands it out, so the tooltip in the dialog is the real one."""
    _, season, name, blurb, kind, extra = WARES[i]
    parts = {"item_name": {"text": name[lang], "color": SHADE[season]}, "lore": [{"text": blurb[lang], "color": "#C9C3D6", "italic": False}], **extra}
    return {"id": f"minecraft:{kind}", "count": 1, "components": {f"minecraft:{k}": v for k, v in parts.items()}}


def balance(y, x=150):
    return [{"type": "icon", "icon": "petals", "x": x - 34, "y": y - 3}, {"type": "live", "id": "petals", "x": x + 6, "y": y, "score": "seasons.petals", "font": "pixel",
             "suffix": T(" petals", " cánh hoa"), "color": "petal:1"}]


def shop():
    cards = []
    for i, (art, season, name, blurb, *_) in enumerate(WARES):
        price = PRICES[i]
        cards.append({"type": "card", "x": 12 + 140 * (i % 2), "y": 74 + 53 * (i // 2), "w": 136, "h": 49, "click": go(f"buy/{i + 1}"), "tooltip": {"item": {l: ware(l, i) for l in ("en", "vi")}},
                      "plain": T(f"» {name['en']}: {price} petals", f"» {name['vi']}: {price} cánh hoa"), "elements": [
            {"type": "slot", "x": 6, "y": 10, "w": 30, "theme": season, "state": "accent"}, image(scenery.picture(art), 9, 13),
            text(name, 41, 8, font="pixel", w=92), {"type": "plate", "x": 41, "y": 26, "w": 44, "h": 17, "theme": season}, text(str(price), 60, 31, font="pixel", color="paper:5", shadow=True),
            {"type": "icon", "icon": "petals", "x": 45, "y": 28}]})
    return {"title": T("Petal Shop", "Tiệm Hoa"), "theme": "spring", "elements": [strip("spring"), *balance(61), *cards], "buttons": [back(width=120)], "margin": 8}


def buy(i):
    art, season, name, blurb, *_ = WARES[i]
    return {"title": T("Buy this?", "Mua món này?"), "theme": season, "size": [240, 170], "elements": [
        {"type": "slot", "x": 105, "y": 24, "w": 30, "state": "accent"}, image(scenery.picture(art), 108, 27),
        text(name, 0, 64, w=240, align="center", font="pixel", bold=False), text(blurb, 0, 78, w=240, align="center", color="wood:2"),
        {"type": "line", "x": 40, "y": 92, "w": 160}, {"type": "icon", "icon": "petals", "x": 96, "y": 101}, text(str(PRICES[i]), 112, 104, font="pixel", color="petal:1", plain=T(f"{PRICES[i]} petals", f"{PRICES[i]} cánh hoa"))],
        "columns": 2, "buttons": [{"label": T("Buy", "Mua"), "icon": "check", "ramp": "leaf", "click": run(f"shop/buy {{ware:{i + 1},price:{PRICES[i]}}}"), "width": 100},
                                  {"label": T("Not now", "Để sau"), "click": go("shop"), "width": 100}]}


def notice(title, words, theme, mark, *buttons, with_balance=False):
    return {"title": title, "theme": theme, "size": [260, 160], "elements": [
        {"type": "card", "x": 12, "y": 22, "w": 236, "h": 30, "theme": theme, "look": "deep"}, {"type": "icon", "icon": mark, "x": 124, "y": 31},
        text(words, 20, 74, w=220, align="center"), *(balance(60, 130) if with_balance else [])], "buttons": list(buttons), "columns": 2}


# ---- quests, gifts, stars, card ---------------------------------------------------------------
def quests():
    rows, parts = [("seed", "mira", T("The Sleeping Seed", "Hạt Giống Ngủ Quên"), T("Find 3 blossoms, plant the seed", "Tìm 3 bông hoa rồi gieo hạt"), "#quest_seed", 4, "petal"),
                   ("hopper", "koa", T("Island Hopper", "Vòng Quanh Bốn Đảo"), T("Visit all four islands", "Ghé thăm đủ bốn hòn đảo"), "#quest_isles", 4, "teal"),
                   ("regular", "rowan", T("A Familiar Face", "Gương Mặt Quen"), T("Collect the gifts of 7 days", "Nhận đủ quà của 7 ngày"), "#quest_days", 7, "gold"),
                   ("gazer", "isolde", T("Stargazer", "Người Ngắm Sao"), T("Learn 6 stars", "Học được 6 ngôi sao"), "#quest_stars", 6, "ice")], [strip("autumn")]
    for i, (key, who, name, about, score, goal, ramp) in enumerate(rows):
        y = 55 + 32 * i
        face = portraits.portrait(who).crop((19, 15, 45, 41))
        parts += [{"type": "card", "x": 12, "y": y, "w": 276, "h": 30}, image(face, 15, y + 2), text(name, 46, y + 6, font="pixel", plain=False), text(about, 46, y + 17, color="wood:2", w=172, plain=False),
                  {"type": "bar", "x": 222, "y": y + 17, "w": 60, "h": 8, "score": f"{score} seasons.tmp", "max": goal, "steps": goal, "ramp": ramp, "ticks": goal, "label": {l: name[l] + ":" for l in name}},
                  {"type": "state", "x": 222, "y": y + 4, "score": f"{score} seasons.tmp", "states": [
                      {"elements": [text(f"{n} / {goal}", 0, 1, w=60, align="center", font="pixel", color="ink:2")] if n < goal else [{"type": "icon", "icon": "check", "x": 25, "y": 0}]} for n in range(goal + 1)]}]
    return {"title": T("Quest Log", "Sổ Nhiệm Vụ"), "theme": "autumn", "prepare": "seasons:quests/prepare", "elements": parts, "margin": 6,
            "buttons": [{"label": T("Take me to Mira", "Đến chỗ Mira"), "icon": "blossom", "click": run('travel/go {season:"spring"}'), "width": 130}, back(width=130)]}


GIFTS = (5, 5, 10, 10, 15, 15, 30)


def daily():
    parts = [strip("summer")]
    for i, amount in enumerate(GIFTS):
        day, sun = T(f"Day {i + 1}", f"Ngày {i + 1}"), {"type": "icon", "icon": "petals" if i < 6 else "crown", "x": 12, "y": 22}

        def look(card, shade, extra=()):
            return [{"type": "card", "w": 36, "h": 66, "look": card}, text(day, 0, 7, w=36, align="center", font="pixel", color=shade), sun, *extra]
        parts.append({"type": "state", "x": 12 + 40 * i, "y": 74, "score": f"#gift{i + 1} seasons.tmp", "states": [
            {"elements": look("page", "wood:2", [text(f"+{amount}", 0, 40, w=36, align="center", font="pixel", color="wood:2")]), "plain": T(f"Day {i + 1}: {amount} petals", f"Ngày {i + 1}: {amount} cánh hoa")},
            {"elements": look("chosen", "coral:1", [text(f"+{amount}", 0, 38, w=36, align="center", font="pixel", color="petal:1"), text(T("Take", "Nhận"), 0, 51, w=36, align="center", font="pixel", color="leaf:1")]),
             "plain": T(f"» Day {i + 1}: take {amount} petals", f"» Ngày {i + 1}: nhận {amount} cánh hoa"), "color": SHADE["spring"], "click": run("daily/claim"), "tooltip": T("Click to take it", "Bấm để nhận quà")},
            {"elements": look("page", "ink:3", [{"type": "icon", "icon": "check", "x": 12, "y": 42}]), "plain": T(f"Day {i + 1}: taken", f"Ngày {i + 1}: đã nhận")}]})
    parts.append({"type": "state", "x": 0, "y": 150, "score": "#ready seasons.tmp", "states": [
        {"elements": [text(T("The tide returns with the next Minecraft day.", "Sang ngày Minecraft tiếp theo sẽ có quà mới."), 0, 0, w=300, align="center", color="wood:2")], "plain": T("Come back next Minecraft day.", "Sang ngày Minecraft sau hãy quay lại.")},
        {"elements": [text(T("Something washed ashore for you!", "Có món quà vừa dạt vào bờ cho bạn!"), 0, 0, w=300, align="center", effect="wave", tint="autumn")], "plain": T("A gift is waiting.", "Có quà đang chờ bạn.")}]})
    return {"title": T("Gifts of the Tide", "Quà Của Thủy Triều"), "theme": "summer", "prepare": "seasons:daily/prepare", "size": [300, 206], "elements": [*parts, *balance(61)], "buttons": [back(width=120)]}


STARS = {   # season: three stars, each (name, what it does, attribute, amount, operation)
    "spring": [(T("Green Thumb", "Mát Tay"), T("+1 heart", "+1 trái tim"), "max_health", 2, "add_value"),
               (T("Deep Roots", "Rễ Sâu"), T("Harder to push away", "Khó bị đẩy lùi"), "knockback_resistance", .15, "add_value"), (T("Full Bloom", "Nở Rộ"), T("+2 hearts", "+2 trái tim"), "max_health", 4, "add_value")],
    "summer": [(T("Swift Stroke", "Sải Tay Nhanh"), T("Swim faster", "Bơi nhanh hơn"), "water_movement_efficiency", .25, "add_value"),
               (T("Deep Breath", "Hơi Thở Dài"), T("Breathe longer under water", "Nín thở lâu hơn dưới nước"), "oxygen_bonus", 2, "add_value"), (T("Tide Miner", "Thợ Lặn"), T("Dig faster under water", "Đào nhanh hơn dưới nước"), "submerged_mining_speed", .4, "add_value")],
    "autumn": [(T("Steady Arm", "Tay Vững"), T("Dig 10% faster", "Đào nhanh hơn 10%"), "block_break_speed", .1, "add_multiplied_base"),
               (T("Long Reach", "Với Xa"), T("Reach half a block further", "Với xa thêm nửa khối"), "block_interaction_range", .5, "add_value"), (T("Ember Strike", "Đòn Than Hồng"), T("+1 attack damage", "+1 sát thương"), "attack_damage", 1, "add_value")],
    "winter": [(T("Feather Step", "Bước Nhẹ"), T("Fall 2 blocks further unharmed", "Rơi thêm 2 khối không đau"), "safe_fall_distance", 2, "add_value"),
               (T("Snow Stride", "Bước Tuyết"), T("Walk up full blocks", "Bước thẳng lên khối cao"), "step_height", .4, "add_value"), (T("Star Leap", "Nhảy Sao"), T("Jump higher", "Nhảy cao hơn"), "jump_strength", .08, "add_value")]}
EMBLEM = {"spring": "blossom", "summer": "sun", "autumn": "leaf", "winter": "flake"}
GLOW = {"spring": "petal", "summer": "teal", "autumn": "gold", "winter": "ice"}


def medal(season, state):
    """One star of the chart, 25x25: 0 out of reach, 1 can be learned, 2 learned."""
    c, ramp = scenery.Canvas(25, 25), GLOW[season]
    ring, fill = [(("ink", 3), ("ink", 1)), ((ramp, 3), ("night", 2)), (("gold", 4), (ramp, 1))][state]
    c.ellipse(12, 12, 11, 11, "ink", 0).ellipse(12, 12, 10, 10, *ring).ellipse(12.4, 12.4, 9, 9, ring[0], max(0, ring[1] - 2)).ellipse(12, 12, 8, 8, *fill)
    c.ellipse(12, 12, 8, 8, *fill)
    if state:
        c.line([(6, 7), (9, 5)], fill[0], fill[1] + 1)
        c.paste(Sprite(11, 11).paste(icon(EMBLEM[season]), 1, 1).outline("ink"), 7, 7)
    else:
        c.paste(Sprite(11, 11).paste(icon("lock"), 1, 1).outline("ink"), 7, 7)
    return c.image()


def chart():
    """Links between the stars and a quiet night sky."""
    import random
    c, r = scenery.Canvas(276, 134), random.Random(5)
    for _ in range(70):
        c.set(r.randrange(276), r.randrange(134), "night", r.choice((3, 4, 5)))
    for i in range(4):
        x = 34 + 69 * i
        for a, b in ((24, 38), (58, 72)):
            for y in range(a, b):
                c.set(x, y, "night", 5 if y % 3 else 3), c.set(x + 1, y, "night", 3)
    return image(c, 12, 58)


def stars():
    parts = [strip("winter"), chart(), {"type": "live", "id": "points", "x": 150, "y": 59, "score": "seasons.points", "prefix": T("Stars to spend: ", "Sao còn lại: "), "font": "pixel", "color": "gold:4", "effect": "shine", "tint": "amber"}]
    parts += [text(T(*NAMES[s]), 12 + 69 * i, 173, w=69, align="center", font="pixel", color=f"{GLOW[s]}:3", plain=False) for i, s in enumerate(SEASONS)]
    number = 0
    for i, season in enumerate(SEASONS):
        for j, (name, what, *_) in enumerate(STARS[season]):
            number += 1
            states = []
            for k, (hint_en, hint_vi, shade) in enumerate((("Learn the star above first", "Hãy học ngôi sao phía trên trước", "#A79BAC"), ("Click to learn for 1 star", "Bấm để học, tốn 1 sao", "#FFD968"), ("Learned", "Đã học", "#B4D67C"))):
                tip = {l: {"text": name[l] + "\n", "color": SHADE[season], "extra": [{"text": what[l] + "\n", "color": "#FFF8EC"}, {"text": h, "color": shade}]} for l, h in (("en", hint_en), ("vi", hint_vi))}
                mark = ("· ", "» ", "+ ")[k]
                states.append({"elements": [image(medal(season, k), 0, 0)], "tooltip": tip, "color": SHADE[season] if k else "#A79BAC", "plain": {l: f"{mark}{name[l]}: {what[l]}" for l in ("en", "vi")},
                               **({"click": run("stars/learn_%d" % number)} if k == 1 else {})})
            parts.append({"type": "state", "x": 34 + 69 * i, "y": 70 + 34 * j, "score": f"#star{number} seasons.tmp", "states": states})
    return {"title": T("Star Chart", "Bản Đồ Sao"), "theme": "winter", "window": "deep", "prepare": "seasons:stars/prepare", "margin": 4, "elements": parts, "buttons": [back(width=120)]}


def card():
    return {"title": T("Season Card", "Thẻ Mùa"), "theme": "summer", "size": [260, 230], "margin": 8, "elements": [
        image(scenery.strip("summer", 236), 12, 14), text(T("How others see you", "Cách mọi người nhìn thấy bạn"), 0, 57, w=260, align="center", color="wood:2"), text(T("Badge no.", "Số huy hiệu"), 20, 175, plain=False)],
        "inputs": [
            {"type": "single_option", "key": "season", "label": T("Title", "Danh hiệu"), "width": 220, "initial_score": "seasons.season",
             "options": [{"id": str(i + 1), "display": T(*NAMES[s])} for i, s in enumerate(SEASONS)]},
            {"type": "boolean", "key": "trail", "label": T("Leave a petal trail", "Để lại vệt cánh hoa"), "on_true": "1", "on_false": "0", "initial_score": "seasons.trail"},
            {"type": "number_range", "key": "speed", "label": T("Walking speed", "Tốc độ đi bộ"), "width": 220, "label_format": "%s: %s%%", "start": 100, "end": 150, "initial": 100, "step": 5, "initial_score": "seasons.speed"},
            {"type": "text", "key": "badge", "label": T("Badge number (digits only)", "Số huy hiệu (chỉ nhập số)"), "label_visible": False, "width": 70, "max_length": 4, "initial": "", "initial_score": "seasons.badge"}],
        "buttons": [{"label": T("Save", "Lưu"), "icon": "check", "ramp": "leaf", "click": {"template": "trigger seasons.card set $(season)$(trail)$(speed)$(badge)"}, "width": 106}, back(width=106)]}


def spec():
    pages = {"welcome": welcome(), "hub": hub(), "help": guide(), "travel": travel(), "shop": shop(), "quests": quests(), "daily": daily(), "stars": stars(), "card": card(), **conversations()}
    pages.update({f"buy/{i + 1}": buy(i) for i in range(4)})
    to_shop = {"label": T("Back to the shop", "Về lại tiệm"), "icon": "left", "click": go("shop"), "width": 130}
    pages["receipt"] = notice(T("Thank you!", "Cảm ơn bạn!"), T("It is in your bag.", "Món đồ đã ở trong túi của bạn."), "spring", "check", to_shop, close(90), with_balance=True)
    pages["poor"] = notice(T("Not enough petals", "Chưa đủ cánh hoa"), T("Mira pays well for a little help.", "Giúp Mira một tay, cô ấy trả công hậu lắm."), "autumn", "petals", to_shop, close(90), with_balance=True)
    pages["card/saved"] = notice(T("Card saved", "Đã lưu thẻ"), T("Everyone can see your new season now.", "Giờ ai cũng thấy mùa mới của bạn."), "summer", "check", {**back("card", 100)}, close(100))
    pages["card/invalid"] = notice(T("Not saved", "Chưa lưu được"), T("The badge number may only contain digits.", "Số huy hiệu chỉ được chứa chữ số."), "autumn", "cross", {**back("card", 100)}, close(100))
    pages["travel/missing"] = notice(T("No path yet", "Chưa có đường đi"), T("An operator has not set this destination yet.", "Quản trị viên chưa đặt điểm đến này."), "winter", "pin", back("travel", 120))
    return {"namespace": "seasons", "quiet_chat": False, "languages": ["en", "vi"], "language_score": "seasons.lang", "theme": "neutral", "typing_sound": "minecraft:block.bamboo_wood_button.click_on",
            "widgets": {"base": "neutral", "accent": "night"}, "pack_description": {"text": "Four Seasons: dialog and ESC menu skins", "color": SHADE["spring"]},
            "data_description": {"text": "Four Seasons Dialogs: talk, travel, shop, quests", "color": SHADE["spring"]},
            "characters": portraits.PEOPLE, "pages": pages, "escape": escape()}


def escape():
    banner, wide = scenery.Canvas(232, 38), year()["image"]
    for (x, y), (name, level, _) in wide.px.items():
        if 22 <= x < 254:
            banner.set(x - 22, y + 1, name, level)
    for y in range(1, 37):
        banner.set(0, y, "ink", 0), banner.set(231, y, "ink", 0)
    return {"theme": "neutral", "title": "", "background": ["ink", 1, 150], "elements": [image(banner, 6, 9), image(scenery.logo(), 101, 8)],
            "icons": {"back": "right", "advancements": "star", "stats": "book", "options": "anvil", "disconnect": "cross"},
            "labels": {"back": T("Back to Game", "Quay lại trò chơi"), "advancements": T("Advancements", "Tiến trình"), "stats": T("Statistics", "Thống kê"),
                       "options": T("Options...", "Tùy chọn..."), "disconnect": T("Disconnect", "Ngắt kết nối")}}

