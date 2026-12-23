#!/usr/bin/env python3
"""Does the kit hear what people write? Invented wishes in English and Vietnamese and what has to come out of them."""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.dont_write_bytecode = True

import mckit_themes  # noqa: E402
from mckit_presets import ELSEWHERE, IN_PARTS, LAYOUTS_OF, PLACE_LOOK, PLACES, PRESETS, ROOF_OF  # noqa: E402

NO = "you do not want"
LOOK = NO + ", so look for it in the pictures"
# wish: setting, then what has to be true. land keys by name; refused, left, mood and kinds are compared in full, colour is the accent.
WISHES = {
    # -- "no" turns a word round
    "western không có sông": ("western", dict(refused=["sông"], ground=[], layout="street", left=[])),
    "castle without water": ("royal", dict(refused=["water"], landmark="keep", layout="plaza", left=[])),
    "pirate without water": ("pirate", dict(refused=["water"], ground=[], layout="islets")),
    "viking village, no ships": ("viking", dict(refused=["ships"], extra=["village"])),
    "noel không có chợ": ("holiday", dict(refused=["chợ"], extra=[], market=False)),
    "christmas spawn without a market": ("holiday", dict(refused=["market"], market=False)),
    "holiday without christmas tree": ("holiday", dict(refused=["christmas tree"], landmark="tower")),
    "hoi an khong co den long": ("vietnam", dict(refused=["den long"], things=[])),
    "hội an nhưng bỏ đèn lồng, thêm chợ": ("vietnam", dict(refused=["đèn lồng"], things=[], market=True)),
    "tu tiên không có đá bay": ("xianxia", dict(refused=["đá bay"], things=[])),
    "lâu đài chứ không phải đền": ("royal", dict(refused=["đền"], landmark="keep")),
    "không muốn hiện đại, muốn cổ trang": ("xianxia", dict(refused=["hiện đại"])),
    "đừng làm cyberpunk, làm trung cổ đi": ("royal", dict(refused=["cyberpunk"])),
    "not cyberpunk, medieval": ("royal", dict(refused=["cyberpunk"], left=[])),
    "castle, not pink, purple": ("royal", dict(refused=["pink"], colour="violet")),
    "jungle temple and no market or village": ("jungle", dict(refused=["market or village"], extra=[], landmark="temple")),
    "viking no ships no village": ("viking", dict(refused=["ships", "village"], extra=[])),
    "no pvp just a castle by the sea": ("summer", dict(refused=["pvp"], landmark="keep", kinds=[])),
    "no pvp arena, only a winter market": ("winter", dict(refused=["pvp arena"], landmark="tower", market=True)),
    "lâu đài băng không có rồng hay quái vật": ("winter", dict(refused=["rồng hay quái vật"], landmark="keep", left=[])),
    "dont make it look like every other server, cozy autumn village": ("autumn", dict(refused=["make it look like every other server"], left=["cozy"])),
    "sakura ko có mưa": ("sakura", dict(refused=["mưa"], mood=[])),
    "desert w/o temple": ("desert", dict(refused=["temple"], landmark="tree")),
    "spawn sakura, ko cần cài mod": ("sakura", dict(refused=["cài mod"], left=[])),
    "đừng có màu mè kiểu AI, spawn mùa xuân": ("spring", dict(refused=["màu mè kiểu AI"], left=[])),
    # -- words that only look like a "no"
    "bệnh viện bỏ hoang, bỏ sương mù": ("horror", dict(refused=["sương mù"], landmark="asylum", mood=[], left=[])),
    "làm được không ạ mình muốn lâu đài": ("royal", dict(refused=[], landmark="keep", left=[])),
    "co ai lam dc sv kieu anime ko, spawn dao bay": ("sakura", dict(refused=[], ground=["island"])),
    "không gian vũ trụ": ("tech", dict(refused=[], left=[])),
    "vuon co tich nam lun nha nam khong lo": ("fairytale", dict(refused=[], left=[])),
    "sv trung co, menu item y chang luon": ("royal", dict(refused=[], left=[])),
    "winter spawn, there's no menu yet": ("winter", dict(refused=[])),
    "map tuyết trắng xóa không có nhà gỗ": ("winter", dict(refused=["nhà gỗ"], colour="snow", left=[])),
    "noel noel": ("holiday", dict(refused=[])),
    "sua lai cho no dep, lang que viet nam": ("vietnam", dict(refused=[], left=[])),
    "not only a castle but a harbour too, pirates": ("pirate", dict(refused=[], ground=["harbour"], landmark="keep")),
    # -- a place says more than "night" or "market"
    "street food night market, long street, saigon vibe": ("vietnam", dict(landmark="tower", layout="street", market=True, left=[])),
    "chợ đêm sài gòn": ("vietnam", dict(market=True, mood=["night"], sky=mckit_themes.NIGHT_SKY, left=[], layout="street")),
    "cho dem sai gon": ("vietnam", dict(market=True, left=[])),
    "spawn kieu ha noi pho co": ("vietnam", dict(layout="street", landmark="pagoda", left=[])),
    "hà nội có hồ gươm": ("vietnam", dict(layout="ring", landmark="pagoda", left=[])),
    "đà lạt sương mù": ("vietnam", dict(ground=["mountain"], mood=["fog"], tree="fir")),
    "sapa ruộng bậc thang": ("vietnam", dict(layout="terraces", ground=["mountain"], left=[])),
    "hạ long": ("vietnam", dict(ground=["harbour"], left=[])),
    "lobby huế màu tím": ("vietnam", dict(landmark="pagoda", layout="courtyard", colour="violet", left=[])),
    "làng quê việt nam có cây đa giếng nước, ruộng lúa": ("vietnam", dict(layout="village", things=["lanterns", "rice fields"], left=[])),
    "western with a railway": ("western", dict(things=["railway"], left=[])),
    "đảo núi lửa mùa hè": ("summer", dict(landmark="volcano", ground=["island"], left=[])),
    "tokyo night market with rain": ("sakura", dict(market=True, mood=["night", "rain"])),
    "tuyết rơi ở kyoto": ("sakura", dict(top="snow_block", left=["rơi"])),
    "neon tokyo": ("cyberpunk", dict(landmark="spire", left=[])),
    "cyberpunk sài gòn": ("cyberpunk", dict(left=["sài gòn"])),
    "noel hà nội": ("holiday", dict(left=["hà nội"])),
    "ancient egypt": ("desert", dict(left=[])),
    # -- hour, weather and season change a setting, they are not one
    "jungle temple at night": ("jungle", dict(mood=["night"], landmark="temple", sky=mckit_themes.NIGHT_SKY, left=[])),
    "lâu đài ban đêm": ("royal", dict(mood=["night"], sky=mckit_themes.NIGHT_SKY, left=[])),
    "hang động băng ban đêm": ("winter", dict(mood=["night"], ground=["cave"], left=["ban đêm (see references/living-sky.md)"])),
    "snowy pirate harbour": ("pirate", dict(top="snow_block", tree="fir", left=[])),
    "desert oasis at sunset": ("desert", dict(mood=["sunset"])),
    "phố cổ đèn lồng trời mưa": ("vietnam", dict(mood=["rain"], layout="street")),
    "snowy village": ("winter", dict(extra=["village"], left=[])),
    "night city": ("cyberpunk", dict(left=[])),
    # -- colours in every way people say them
    "lobby tông cam": ("neutral", dict(colour="autumn", left=[], known=True)),
    "sakura with an orange tone": ("sakura", dict(colour="autumn", left=[])),
    "khu boxpvp tone đen đỏ": ("neutral", dict(colour="blood", deep="ink", kinds=["PvP"])),
    "lobby tone den do": ("neutral", dict(colour="blood", deep="ink")),
    "spawn màu tím pha lê": ("arcane", dict(colour="violet", left=[])),
    "spawn + hud + kill effects all same purple crystal style thx": ("arcane", dict(colour="violet", landmark="tower")),
    "sv mau hong keo ngot": ("candy", dict(colour="petal", left=[])),
    "lâu đài gam màu xanh ngọc": ("royal", dict(colour="teal", left=[])),
    # -- pvp, boss and kill effects do not move the landmark
    "spawn noel có chợ, kill effect pvp": ("holiday", dict(landmark="holiday tree", market=True, kinds=["PvP"])),
    "giang sinh cho pvp": ("holiday", dict(landmark="holiday tree", kinds=["PvP"])),
    "sakura spawn with a boss": ("sakura", dict(landmark="pagoda")),
    "hải tặc hiệu ứng hạ gục": ("pirate", dict(landmark="tower")),
    "khu pvp sa mạc": ("desert", dict(landmark="arena", left=[])),
    "i need like a desert arena for 1v1s": ("desert", dict(landmark="arena", kinds=["PvP"])),
    "pvp": ("neutral", dict(landmark="arena")),
    # -- slang, no accents, spelling
    "lam cho t cai sv tu tien dep dep xiu nha": ("xianxia", dict(left=[])),
    "mik muon sv kieu cyberpunk, thanh pho neon": ("cyberpunk", dict(left=[])),
    "xay ho t cai lau dai tren nui co tuyet": ("winter", dict(landmark="keep", ground=["mountain"])),
    "ae làm hộ cái sv hải tặc vs menu xịn dc ko": ("pirate", dict(left=[], refused=[])),
    "medival castel": ("royal", dict(landmark="keep", left=[])),
    "jungel tempel pls": ("jungle", dict(landmark="temple", left=[])),
    "cyberpnk city": ("cyberpunk", dict(left=[])),
    "lâu đai tuyết": ("winter", dict(landmark="keep", left=[])),
    "sà mạc có đền": ("desert", dict(landmark="temple", left=[])),
    "thuỷ cung": ("undersea", dict(left=[])),
    "sever sinh tồn mùa thu": ("autumn", dict(kinds=["survival"], left=[])),
    "sv sinh ton sci-fi": ("tech", dict(kinds=["survival"], left=[])),
    "halloween bi ngo": ("autumn", dict(left=[])),
    # -- what the kit does not know is named, in the words of the user
    "sv trường học": ("neutral", dict(known=False, left=["trường học"])),
    "spawn noel có tàu hỏa": ("holiday", dict(things=["railway"], left=[])),
    "jungle cave with dinosaurs and trains": ("jungle", dict(ground=["cave"], things=[], left=["trains"])),
    "western cổng dịch chuyển": ("western", dict(left=["cổng dịch chuyển (see references/server-from-zero.md)"])),
    "vịnh hạ long cướp biển": ("pirate", dict(left=["hạ long"], ground=["harbour"])),
    "make my server look sick": ("neutral", dict(known=False, left=[])),
    "castle with a portcullis": ("royal", dict(left=["portcullis"])),
    "running a small survival server since summer, a cozy autumn feel please": ("autumn", dict(kinds=["survival"], left=["cozy"])),
    # -- "tối" is the evening, but not in "tối thiểu", "tối đa", "mỗi tối"
    "sv sinh tồn cho lớp mình, tối trời đẹp": ("neutral", dict(kinds=["survival"], mood=["night"], sky=mckit_themes.NIGHT_SKY, left=[])),
    "sv sinh ton toi troi dep co qua diem danh": ("neutral", dict(kinds=["survival"], mood=["night"], left=["diem danh"])),
    "làm giúp mình cái sảnh chờ kiểu lâu đài cổ, trời tối có đom đóm": ("royal", dict(mood=["night"], landmark="keep", left=["đom đóm"])),
    "lau dai bang troi toi": ("winter", dict(mood=["night"], landmark="keep", left=[])),
    "làng chài buổi tối, đèn lồng treo khắp nơi": ("summer", dict(mood=["night"], ground=["harbour"], things=["lanterns"], left=[])),
    "dem trang o lang chai": ("summer", dict(mood=["night"], left=[])),
    "tối thiểu 5 người chơi, lâu đài": ("royal", dict(mood=[], left=["tối thiểu"])),
    "tối đa 50 người chơi, spawn nhỏ thôi, kiểu bắc âu": ("viking", dict(mood=[], left=["tối đa"])),
    "toi da 30 nguoi choi, spawn kieu trung co": ("royal", dict(mood=[], left=[])),
    "sv tối ưu, spawn làng nhỏ": ("neutral", dict(mood=[], extra=["village"], left=["tối ưu"])),
    "event mỗi tối lúc 8 giờ, spawn đấu trường la mã": ("royal", dict(mood=[], landmark="arena", left=["event"])),
    "đêm nay cần cái spawn giáng sinh": ("holiday", dict(mood=[], left=[])),
    "toi muon lam map rung ram co den co": ("jungle", dict(mood=[], landmark="temple", left=[])),
    "giao diện màu tối, lobby": ("neutral", dict(mood=[], deep="ink", left=[])),
    "màu tôi thích là xanh ngọc, spawn đảo": ("neutral", dict(colour="teal", deep="ink", ground=["island"], left=[])),
    "lâu đài tối tăm trong rừng": ("undead", dict(mood=[], landmark="keep", extra=["forest"], left=[])),
    "lâu đài ma cà rồng đêm trăng máu": ("undead", dict(mood=["blood moon"], landmark="keep", left=["đêm trăng máu (see references/living-sky.md)"])),
    "castle under a full moon": ("royal", dict(mood=["night"], left=[])),
    "moon base": ("tech", dict(mood=[], left=[])),
    # -- words that were taken for something else, or for nothing
    "spawn trung thu có ông trăng to": ("vietnam", dict(mood=["night"], things=["lanterns"], left=[])),
    "sảnh server phong cách tết nguyên đán, hoa mai hoa đào": ("vietnam", dict(left=[])),
    "mình muốn spawn giống phố đi bộ nguyễn huệ": ("vietnam", dict(layout="street", left=[])),
    "đảo dừa nắng vàng, sóng biển": ("summer", dict(ground=["island"], colour="coral", left=[])),
    "map đảo hoang sau vụ đắm tàu": ("pirate", dict(ground=["island"], left=[])),
    "hang rồng đầy kho báu": ("pirate", dict(ground=["cave"], things=[], left=[])),
    "trạm không gian trên mặt trăng": ("tech", dict(refused=[], mood=[], left=[])),
    "nhà cổ hội an mưa phùn": ("vietnam", dict(mood=["rain"], left=["mưa phùn (see references/living-sky.md)"])),
    "đền chùa trên núi": ("neutral", dict(landmark="pagoda", ground=["mountain"], left=[])),
    "spawn trang trí hoa": ("spring", dict(colour="petal", left=[])),
    "spawn trang trai": ("neutral", dict(known=True, left=[])),
    "khu chợ đêm bán đồ ăn": ("vietnam", dict(market=True, things=["lanterns", "food stalls"], left=[])),
    "rừng nấm ban đêm": ("fairytale", dict(mood=["night"], extra=["forest"], left=[])),
    "thành phố bay trên mây, cầu vồng": ("heaven", dict(ground=["island"], left=["cầu vồng"])),
    "sanh cho kieu nhat ban hoa anh dao roi": ("sakura", dict(left=[])),
    "dao noi giua bien co ngon hai dang": ("summer", dict(ground=["island"], landmark="lighthouse", left=[])),
    "spawn kieu mien tay cao boi": ("western", dict(ground=[], left=[])),
    "cho noi mien tay sang som suong mu": ("vietnam", dict(mood=["morning", "fog"], ground=["harbour"])),
    "khu mo bo hoang duoi long dat": ("horror", dict(ground=["cave"], left=[])),
    "lang ninja tren nui": ("sakura", dict(ground=["mountain"], extra=["village"], left=[])),
    "thien duong tren may mau trang vang": ("heaven", dict(colour="snow", mood=[], left=[])),
    "dia nguc nham thach do ruc": ("infernal", dict(colour="blood", left=[])),
    "spawn giang sinh co ong gia noel va tuyet roi": ("holiday", dict(top="snow_block", left=[])),
    "trụ sở bang hội": ("neutral", dict(known=False, left=["trụ sở bang hội"])),
    "spawn dep nhat server": ("neutral", dict(known=False, left=[])),
    "spawn kieu nhat": ("sakura", dict(left=[])),
    "bua tiec sinh nhat keo ngot": ("candy", dict(left=["bua tiec", "sinh nhat"])),
    "ao lang que co hoa sen": ("spring", dict(extra=["village"], left=[])),
    "hẻm nhỏ sài gòn ban đêm": ("vietnam", dict(layout="street", mood=["night"], left=[])),
    "cung điện dưới biển của nàng tiên cá": ("undersea", dict(landmark="keep", left=[])),
    "map kinh di benh vien ban dem": ("horror", dict(mood=["night"], landmark="asylum", left=[])),
    "lam sv pvp dau truong sa mac": ("desert", dict(landmark="arena", kinds=["PvP"], left=[])),
}
MOON = "the living sky moon_festival, which the starter cannot build: see references/living-sky.md"
# One thing and no server look: thing, its guide, the finished piece without its version.
ONE = {
    "con boss nhện khổng lồ cho sv mình": ("boss", "boss-craft", "BossStage"), "lam con boss ky si den co 3 giai doan": ("boss", "boss-craft", "BossStage"), "thêm boss rồng băng vào sv sinh tồn của mình": ("boss", "boss-craft", "BossStage"),
    "không cần spawn, chỉ cần con boss": ("boss", "boss-craft", "BossStage"), "an ice dragon boss with three phases": ("boss", "boss-craft", "BossStage"), "volcano boss with a health bar": ("boss", "boss-craft", "BossStage"), "a boss for my lobby": ("boss", "boss-craft", "BossStage"),
    "bộ bàn ghế sân vườn bằng gỗ": ("furniture", "models-and-animation", "christmas-furniture"), "lam bo sofa voi ti vi phong khach": ("furniture", "models-and-animation", "christmas-furniture"), "sv của em cần thêm nội thất cho nhà dân": ("furniture", "models-and-animation", "christmas-furniture"),
    "castle furniture": ("furniture", "models-and-animation", "christmas-furniture"), "i have a server, need a christmas sofa": ("furniture", "models-and-animation", "christmas-furniture"),
    "đôi cánh phượng hoàng lửa": ("wings", "resource-and-data-packs", ""), "canh thien than mau trang cho vip": ("wings", "resource-and-data-packs", ""), "angel wings for vips": ("wings", "resource-and-data-packs", ""),
    "hiệu ứng giết người kiểu sét đánh": ("kill effect", "models-and-animation", "kill-effects"), "hieu ung ha guc cho sv pvp": ("kill effect", "models-and-animation", "kill-effects"), "a lotus kill effect": ("kill effect", "models-and-animation", "kill-effects"), "kill effects for my pvp server": ("kill effect", "models-and-animation", "kill-effects"),
    "đoạn phim mở đầu khi người chơi vào sv lần đầu": ("cutscene", "cutscenes", ""), "doan phim gioi thieu bay quanh spawn": ("cutscene", "cutscenes", ""), "cutscene flying over the spawn when players join": ("cutscene", "cutscenes", ""),
    "rương quay thưởng kiểu cổ tích": ("crates", "weapons-in-hand-and-crates", ""), "hom qua may man quay thuong": ("crates", "weapons-in-hand-and-crates", ""), "lam minimap cho sv minh": ("minimap", "minimap-waypoints-wardrobe", "minimap-waypoints"),
    "một con mèo đi theo người chơi": ("pets and mobs", "models-and-animation", "five-npcs"), "con rong cuoi duoc bay tren troi": ("pets and mobs", "models-and-animation", "five-animated-models"), "a wolf pet": ("pets and mobs", "models-and-animation", ""),
    "npc mèo bán cá": ("figure for an NPC", "models-and-animation", "five-npcs"), "bầu trời đêm đẹp cho server": ("sky and weather", "living-sky", "sky"), "beautiful sky for my server": ("sky and weather", "living-sky", "sky"),
}
A_LOOK = ("sv có boss", "lâu đài có boss", "map hầm ngục có boss", "lam map boss", "boss arena", "boss and a spawn to match", "làm con boss rồi làm spawn luôn", "sakura lobby with a boss", "survival server with bosses", "winter spawn, wings, boss",
          "sảnh chờ có nội thất gỗ", "spawn có con rồng to", "hang rồng", "a jungle temple", "bỏ boss đi, làm lâu đài", "furniture shop", "spawn + hud + kill effects all same purple crystal style", "hiệu ứng hạ gục, cánh, boss, minimap cùng một kiểu", "con đường hoa", "tối trời đẹp", "a server for my friends", "")


class Wishes(unittest.TestCase):
    maxDiff = None

    def test_there_are_enough_of_them_in_both_languages(self) -> None:
        self.assertGreaterEqual(len(WISHES), 80)
        self.assertGreater(sum(not w.isascii() for w in WISHES), 30)

    def test_every_wish_is_heard(self) -> None:
        for text, (setting, wanted) in WISHES.items():
            with self.subTest(wish=text):
                theme, found, known = mckit_themes.resolve(text)
                have = {**found["land"], "refused": found["refused"], "left": found["unused"], "mood": found["mood"], "kinds": found["kinds"], "colour": theme["colors"]["accent"], "deep": theme["colors"]["deep"], "known": known}
                self.assertEqual((found["name"], {k: have.get(k) for k in wanted}), (setting, wanted), found["heard"])

    def test_no_word_is_lost_or_claimed_twice(self) -> None:
        """Every written word is an idle one, was heard, is refused, or stands in the list of what is missing."""
        for text in WISHES:
            _, found, _ = mckit_themes.resolve(text)
            told = " ".join([*(w for ws in found["heard"].values() for w in ws), *found["unused"], *found["refused"]]).lower()
            for t in mckit_themes.tokens(text):
                with self.subTest(wish=text, word=t.written):
                    self.assertTrue(t.written.lower() in told or t.meaning in ("fantasy", "adventure"), told)
            heard = {w for what, ws in found["heard"].items() for w in ws if not what.startswith(NO)}
            self.assertFalse(heard & set(found["unused"]), text)

    def test_what_a_guide_covers_names_the_guide(self) -> None:
        _, found, _ = mckit_themes.resolve("sakura lobby with a boss, a minimap and kill effects, rainy")
        told = " ".join(found["unused"])
        for words, guide in (("boss", "boss-craft"), ("minimap", "minimap-waypoints-wardrobe"), ("kill effects", "models-and-animation"), ("rainy", "living-sky")):
            self.assertIn(f"{words} (see references/{guide}.md)", told)
        for name, (_, guide) in ELSEWHERE.items():                             # a guide that is missing is not promised
            for shown in re.findall(r"\(see (.+?)\)", " ".join(mckit_themes.resolve("sakura " + ELSEWHERE[name][0].split()[0].replace("_", " "))[1]["unused"])):
                self.assertTrue((ROOT / shown).is_file(), shown)

    def test_a_search_finds_the_guide(self) -> None:
        for need, guide in (("minimap", "minimap-waypoints-wardrobe"), ("tủ đồ", "minimap-waypoints-wardrobe"), ("lotus kill effect", "models-and-animation"), ("camera flight cutscene", "cutscenes"), ("mở hòm", "weapons-in-hand-and-crates"),
                            ("tao rank vip luckperms", "server-from-zero"), ("sương mù buổi sáng", "living-sky"), ("mythicmobs boss", "mythic-suite")):
            with self.subTest(need=need):
                self.assertIn(f"references/{guide}.md", [g["guide"] for g in mckit_themes.guides_for(need)])
        self.assertEqual(mckit_themes.guides_for("jungle temple without a boss"), [])

    def test_furniture_keeps_its_names(self) -> None:
        left = mckit_themes.resolve("spawn noel có lò sưởi, cây thông, ghế bập bênh")[1]["unused"]
        self.assertEqual([x.split(" (")[0] for x in left], ["lò sưởi", "ghế bập bênh"])

    def test_heard_says_what_is_really_there(self) -> None:
        heard = mckit_themes.resolve("chợ noel")[1]["heard"]
        self.assertEqual(heard["market on the map"], ["chợ"])
        heard = mckit_themes.resolve("sci-fi sinh tồn")[1]["heard"]
        self.assertTrue(any("survival" in k and "nothing" not in k for k in heard), "a survival server has a land: " + str(heard))
        heard = mckit_themes.resolve("viking, no ships, no market")[1]["heard"]
        self.assertEqual((heard[LOOK], heard[NO]), (["ships"], ["market"]))

    def test_weapons_are_claimed_only_when_the_setting_has_them(self) -> None:
        self.assertIn("two weapons in the part pack", mckit_themes.resolve("sakura katana")[1]["heard"])
        self.assertIn("crossbow", " ".join(mckit_themes.resolve("sakura crossbow")[1]["unused"]))

    def test_colour_of_the_wish_reaches_the_buildings(self) -> None:
        import map_carve  # noqa: F401  adds its house styles
        import map_details
        for dye, family in ROOF_OF.items():
            for shape in ("stairs", "slab"):
                self.assertIn(map_details.fam(family, shape), map_details.BLOCKS, (dye, shape))
        self.assertEqual(mckit_themes.resolve("purple lobby")[1]["land"]["dress"], {"roof": "purpur", "color": "purple"})
        self.assertNotIn("dress", mckit_themes.resolve("sakura")[1]["land"])
        for house in ("house", "second"):
            self.assertFalse(map_details.STYLES[PRESETS["arcane"]["land"][house]].snow, "no snow on the roofs of the arcane setting")

    def test_tables_fit_together(self) -> None:
        self.assertLessEqual(set(PLACES), set(PRESETS))
        vocabulary = mckit_themes._vocabulary()
        for words, change in PLACE_LOOK:
            self.assertLessEqual(set(words.split()), vocabulary)
            self.assertLessEqual(set(change), {"landmark", "layout", "ground", "things", "tree"})
            self.assertIn(change.get("landmark", "tower"), mckit_themes.LANDMARK)
        idle = {w for w in IN_PARTS if not w.split()[-1]}
        self.assertFalse(idle)
        self.assertEqual(set(LAYOUTS_OF), set(PRESETS))

    def test_the_list_for_the_assistant_can_be_typed_back(self) -> None:
        plus = mckit_themes.menu().splitlines()[-1]
        for group in re.split(r"; layouts: |; colours: ", plus.replace("plus", "").strip()):
            for word in group.split(", "):
                self.assertEqual(mckit_themes.resolve(f"sakura {word}")[1]["unused"], [], word)


class Night(unittest.TestCase):
    def test_a_fine_night_points_to_the_moon_sky(self) -> None:
        for wish in ("tối trời đẹp", "đêm trăng", "lâu đài buổi tối, bầu trời đẹp", "castle at night with a pretty sky", "lễ hội trung thu"):
            with self.subTest(wish=wish):
                preset = mckit_themes.resolve(wish)[1]
                self.assertEqual((preset["mood"], preset["land"]["sky"]), (["night"], mckit_themes.NIGHT_SKY))
                self.assertIn(MOON, preset["heard"])
        self.assertTrue((ROOT / "references/living-sky.md").read_text(encoding="utf-8").count("`moon_festival`"))

    def test_other_skies_keep_their_own(self) -> None:
        for wish in ("lâu đài buổi tối", "spawn mùa xuân trời đẹp", "đêm trăng máu", "đêm đầy sao, bầu trời đẹp", "hang động đêm trăng"):
            with self.subTest(wish=wish):
                self.assertNotIn(MOON, mckit_themes.resolve(wish)[1]["heard"])
        self.assertIn("trời đẹp (see references/living-sky.md)", mckit_themes.resolve("spawn mùa xuân trời đẹp")[1]["unused"])


class OneThing(unittest.TestCase):
    maxDiff = None

    def test_it_is_recognised_with_its_guide_and_finished_piece(self) -> None:
        import mckit_finished
        listed = mckit_finished.table()
        for wish, (thing, guide, piece) in ONE.items():
            with self.subTest(wish=wish):
                found = mckit_themes.one_thing(wish)
                self.assertIsNotNone(found)
                self.assertEqual((found["thing"], found["guide"], found["also"]), (thing, f"references/{guide}.md", []))
                self.assertTrue((ROOT / found["guide"]).is_file())
                self.assertEqual(re.split(r"-\d|\.zip", found["piece"])[0], piece)
                if piece:
                    self.assertEqual((found["shows"], found["in_project"]), listed[found["piece"]][1:])

    def test_a_server_look_is_none(self) -> None:
        for wish in (*A_LOOK, *(w for w in WISHES if w != "hải tặc hiệu ứng hạ gục")):
            with self.subTest(wish=wish):
                self.assertIsNone(mckit_themes.one_thing(wish))

    def test_two_things_that_belong_together(self) -> None:
        found = mckit_themes.one_thing("cutscene boss xuất hiện")
        self.assertEqual((found["thing"], [x["thing"] for x in found["also"]]), ("cutscene", ["boss"]))

    def test_every_piece_and_guide_of_the_table_exists(self) -> None:
        import mckit_finished
        from mckit_presets import ONE_THING, SHOWN
        for name, (_, guide, pieces) in ONE_THING.items():
            self.assertTrue((ROOT / guide).is_file(), name)
            for piece in pieces:
                self.assertTrue(any(f == piece or f.startswith(piece + "-") for f in mckit_finished.table()), piece)
        self.assertLessEqual(set(SHOWN), set(mckit_finished.table()))


class Skills(unittest.TestCase):
    """The texts an assistant reads to decide which guide to open."""

    def files(self):
        return [ROOT / "SKILL.md", *sorted((ROOT / "skill-wrappers").glob("*/SKILL.md"))]

    def test_descriptions_are_short_enough_and_start_with_what_people_want(self) -> None:
        for file in self.files():
            text = file.read_text(encoding="utf-8")
            description = re.search(r'^description: (.+)$', text, re.M).group(1).strip('"')
            with self.subTest(skill=file.parent.name):
                self.assertLessEqual(len(description), 1024)
                self.assertRegex(description[:130], r"(?i)minecraft|SalyyS1")
                self.assertNotIn('"', description)
                self.assertLess(len(text.splitlines()), 300)

    def test_every_file_they_name_exists(self) -> None:
        for file in self.files():
            text = file.read_text(encoding="utf-8")
            for name in re.findall(r"(?<![\w/.-])((?:references|scripts|data)/[\w.-]+\.(?:md|py|json))", text):
                with self.subTest(skill=file.parent.name, file=name):
                    self.assertTrue((ROOT / name).is_file(), name)


class MisreadWords(unittest.TestCase):
    """Words that were taken for something else when real sentences were tried."""

    def test_small_words_with_two_meanings(self) -> None:
        import mckit_themes
        for wish, setting, ground in (("rồng băng làm boss, bay được", "winter", []), ("nhiem vu hang ngay kieu giet 20 zombie", "neutral", []), ("sv đảo bay", "neutral", ["island"]),
                                      ("Ha Long bay with lanterns", "vietnam", ["harbour"]), ("a pirate bay", "pirate", ["harbour"]), ("map ma", "undead", [])):
            with self.subTest(wish=wish):
                preset = mckit_themes.resolve(wish)[1]
                self.assertEqual((preset["name"], preset["land"]["ground"]), (setting, ground))

    def test_free_is_not_a_wardrobe(self) -> None:
        import mckit
        self.assertNotIn("wardrobe", mckit.asked_for("sv sinh tồn tự do cho anh em"))
        self.assertIn("wardrobe", mckit.asked_for("có tủ đồ cho người chơi"))
        self.assertIn("minimap", mckit.asked_for("them minimap nha"))


if __name__ == "__main__":
    unittest.main()
