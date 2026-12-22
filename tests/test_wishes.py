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
}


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
        self.assertTrue(any("survival" in k and "nothing" in k for k in heard), heard)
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
