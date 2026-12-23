"""The mind without words and the detectors beside it. Whole evenings in a pretended town, in a fraction of a second each."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import player  # noqa: E402
import player_detect  # noqa: E402
import player_exam  # noqa: E402
from mckit_project import Stop  # noqa: E402
from player_detect import FINDS, language_of, number, odd_text  # noqa: E402
from player_wordless import Wordless, stroller  # noqa: E402
from pretend_mod import rehearsal  # noqa: E402


class Room(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(prefix="mckit-player-")
        self.addCleanup(holder.cleanup)
        self.out, self.count = Path(holder.name), 0

    def stage(self, faults=(), name="control", minutes=6, language="en", character=None, **town):
        self.count += 1
        who = {**player.character(name, language), **(character or {})}
        body, place = rehearsal(who, self.out / str(self.count), tuple(faults), minutes, language=language, **town)
        self.addCleanup(body.close)
        return body, place

    def evening(self, seed=1, **more):
        body, town = self.stage(**more)
        result = Wordless(body, seed).play()
        body.close()
        return body, town, result

    def steps(self, body):
        return [m for m in map(json.loads, (body.out / "timeline.jsonl").read_text(encoding="utf-8").splitlines()) if m["kind"] == "step"]


# ---------------------------------------------------------------- the detectors, each with a planted and a clean example
def press(*words):
    return [("key", {"name": "menu"}), *(("press", {"words": w}) for w in words)]


def talk(who):
    return [("walk", {"where": who}), ("use", {"thing": who}), ("press", {"words": "Goodbye"}), ("walk", {"where": who}), ("use", {"thing": who})]


FORWARD = [("walk", {"where": "forward", "steps": 6})]
WAYS = {                                                                # fault of the town -> (what the detector calls it, acts that meet it)
    "dead-button": ("dead-button", [*press("Places", "Tavern"), ("key", {"name": "escape"}), *press("Places", "Tavern")]),
    "raw-text": ("raw-text", talk("Lan")),
    "paid-nothing": ("paid-nothing", press("Shop", "River Lantern")),
    "wrong-price": ("wrong-price", press("Shop", "Bamboo Spear")),
    "missing-model": ("missing-model", FORWARD),
    "silent-figure": ("silent-figure", talk("Bao")),
    "arrival-below": ("fell-out", [("wait", {"seconds": 3})]),
    "window-stays": ("window-stays", press("Places", "Landmark")),
}


class Detectors(Room):
    def meet(self, fault, acts, planted, start=None, **more):
        body, town = self.stage((fault,) if planted else (), **more)
        if start:
            town.x, town.z, town.yaw = start
            town.y = town.floor()
        body.perceive()
        for verb, args in acts:
            body.act(verb, args)
            body.perceive()
        body.close()
        return {f["what"]: f for f in body.detect.finds.values()}

    def test_every_planted_fault_is_named_and_the_clean_place_is_not(self):
        for fault, (what, acts) in WAYS.items():
            with self.subTest(fault):
                self.assertIn(what, self.meet(fault, acts, True))
                self.assertEqual(self.meet(fault, acts, False), {})

    def test_a_wall_nobody_sees(self):
        acts = [("walk", {"where": "forward", "steps": 10})] * 2
        there = (-9.5, -2.5, 90.0)                                      # he looks along the quay to the west
        found = self.meet("invisible-wall", acts, True, there)
        self.assertTrue(found["invisible-wall"]["sure"])
        self.assertNotIn("invisible-wall", self.meet("invisible-wall", acts, False, there))
        self.assertNotIn("invisible-wall", self.meet("none", [("walk", {"where": "forward", "steps": 10})] * 2, False, (0.5, 18.5, 0.0)))      # a wall of bricks is seen

    def test_a_hole_without_a_way_out(self):
        acts = [("walk", {"where": f"right {turn}" if turn >= 0 else f"left {-turn}", "steps": 5}) for turn in (0, 90, 180, -90, 45, -135)]
        self.assertIn("no-way-out", self.meet("no-way-out", acts, True, (9.5, -5.5, 0.0)))
        self.assertNotIn("no-way-out", self.meet("no-way-out", acts, False, (9.5, -5.5, 0.0)))

    def test_a_quest_item_nobody_can_reach(self):
        def tries(planted):
            body, town = self.stage(("out-of-reach",) if planted else ())
            body.act("key", {"name": "menu"})
            body.act("press", {"words": "Quests"})                      # the page asks for River Lanterns
            body.perceive()
            body.act("key", {"name": "escape"})
            town.x, town.z, town.yaw = (8.5, 14.5, 180.0) if planted else (0.5, -11.5, 180.0)
            for _ in range(3):
                near = [t for t in body.perceive()["around"] if t["what"] == "thing"]
                if near:
                    body.act("walk", {"where": str(near[0]["n"])})
            body.close()
            return {f["what"] for f in body.detect.finds.values()}
        self.assertIn("out-of-reach", tries(True))
        self.assertNotIn("out-of-reach", tries(False))

    def test_one_text_in_another_language(self):
        found = [f for planted in (True, False) for f in [{x["what"]: x for x in self.evening(3, name="achiever", faults=("other-language",) if planted else ())[0].detect.finds.values()}]]
        self.assertIn("German", found[0]["other-language"]["say"]["en"])
        self.assertIn("tiếng Đức", found[0]["other-language"]["say"]["vi"])
        self.assertNotIn("other-language", found[1])

    def test_a_choice_of_languages_is_no_text_in_another_language(self):
        """The kit's own line of a project with two languages was called a mistake, and it was the only thing on the page of the owner."""
        choice = "[ English ] [ Tiếng Việt ]"
        for tongue, name in (("en", "achiever"), ("vi", "newcomer")):
            body, town = self.stage(name=name, language=tongue, minutes=4)
            town.chat(choice)
            moment = body.perceive()
            self.assertIn(choice, " ".join(e["words"] for e in moment["happened"]), "everybody can read the names of languages")
            Wordless(body, 3).play()
            body.close()
            self.assertEqual([f["words"] for f in body.detect.finds.values() if f["what"] == "other-language" and "[" in f["text"]], [])

    def test_who_chooses_another_language_meets_it_and_that_is_no_mistake(self):
        """A player pressed "Tiếng Việt" in the middle of an English evening. What he had read before was then called foreign; what stays English afterwards is a question."""
        before = ("You are at the harbour of the town", "Go to the old tower and look")
        after = ("Bạn đang ở bến cảng của thị trấn", "Mua một món trong cửa hàng rồi quay lại", "Bấm vào nhiệm vụ để được chỉ đường", "Lên tháp cũ mà nhìn cho rõ", "Đây là cửa hàng của bến cảng", "Chào mừng bạn quay trở lại nhé")
        body, town = self.stage(name="talker")
        body.perceive()
        for text in ("[ English ] [ Tiếng Việt ]", *before):
            body.detect.text(text)
        body.act("press", {"words": "Tiếng Việt"})
        for text in (*after, "This is what you get for the quest"):
            body.detect.text(text)
        body.close()
        self.assertEqual([(f["text"], f["sure"]) for f in body.detect.finds.values()], [("This is what you get for the quest", False)])

    def test_nobody_chooses_a_language_he_cannot_read(self):
        for name, tongue, wrong in (("achiever", "en", "Tiếng Việt"), ("newcomer", "vi", "English")):
            body, _ = self.stage(name=name, language=tongue)
            mind = Wordless(body, 1)
            mind.read({"happened": [{"what": "chat", "words": "[ English ] [ Tiếng Việt ] [ Shop ]"}]})
            self.assertIn("link Shop", mind.invited)
            self.assertNotIn(f"link {wrong}", mind.invited)
            window = {"title": "Language", "kind": "menu", "reads": [], "buttons": [{"words": "English"}, {"words": "Tiếng Việt"}], "fields": [], "things": []}
            self.assertNotIn({"words": wrong}, [o[3] for o in mind._in_window({"window": window}, window)])

    def test_a_find_about_a_text_knows_when_and_where_it_was_read(self):
        """It carried the number of the last act of the evening, and its scenario bought flasks to repeat a line of the chat."""
        body, town = self.stage(name="achiever")
        town.chat("Schau dir den Hafen an und komm dann zu mir")
        body.perceive()
        start = body._at()
        for verb, args in [*press("Shop", "Back", "Quests", "Back", "Places"), ("key", {"name": "escape"}), ("walk", {"where": "forward", "steps": 9})]:
            body.act(verb, args)
            body.perceive()
        for text in ("You are at the harbour of the town", "Go to the old tower and look", "This is the shop of the harbour", "Here is a place to stay for you", "The tower is not open for you"):
            body.detect.text(text)
        body.close()
        found = next(f for f in body.detect.finds.values() if f["what"] == "other-language")
        self.assertEqual((found["n"], found["at"]), (0, start))
        self.assertGreater(body.steps, 5)

    def test_what_the_client_complains_about(self):
        for problems, expected in (([{"kind": "model", "message": "Missing model for town:gone\nat x", "files": ["town/models/gone.json"]}], {"client-log"}), ([{"kind": "network", "message": "Lost packet"}], set()), ([], set())):
            body, town = self.stage()
            town.problems = problems
            body.perceive()
            body.close()
            self.assertEqual({f["what"] for f in body.detect.finds.values()}, expected)

    def test_big_letters_that_cover_others(self):
        for pause, expected in ((0.6, {"title-covered"}), (4.0, set())):
            body, town = self.stage()
            body.act("wait", {"seconds": 5})
            town.title("The gate opens")
            body.act("wait", {"seconds": pause})
            body.clock.sleep(max(0, pause - 0.6))
            town.title("Zone: harbour")
            body.act("wait", {"seconds": 1})
            body.close()
            self.assertEqual({f["what"] for f in body.detect.finds.values()}, expected)

    def test_a_text_nobody_reads_to_the_end_is_a_question_and_no_fault(self):
        body, _ = self.stage(character={"reads": 10})
        for verb, args in talk("Lan")[:2]:
            body.act(verb, args)
        body.perceive()
        find = next(f for f in body.detect.finds.values() if f["what"] == "long-text")
        self.assertFalse(find["sure"])
        self.assertEqual({f["what"] for f in self.evening(2)[0].detect.finds.values()}, set())      # who reads 300 letters reads all of them

    def test_a_ledge_is_no_hole(self):
        """Two tries over the edge of a rock were called "nobody gets out of here"; one step back was the way he had come."""
        def tries(end):
            body, _ = self.stage()
            body.detect.ways([{"angle": a, "free": 1.0, "end": end} for a in range(0, 360, 45)])
            for angle in (0, 90):
                body.detect._walked({"verb": "walk", "at": [0, 0.0, 61.0, 0.0, 0, 0], "to": [0, 0.8, 61.0, 0.0, 0, 0], "window": ""}, {"why": "deep", "angle": angle})
            return {f["what"] for f in body.detect.finds.values()}
        self.assertEqual((tries("wall"), tries("drop")), ({"no-way-out"}, set()))

    def test_stuck_for_a_long_time(self):
        def tries(moved):
            body, town = self.stage()
            detect = body.detect
            for i, angle in enumerate((0, 90, 180, 0, 90)):
                body.clock.sleep(6)
                at = [0, moved * i, 61.0, 0.0, 0, 0]
                detect._walked({"verb": "walk", "at": at, "to": [0, moved * (i + 1), 61.0, 0.0, 0, 0], "window": ""}, {"why": "blocked", "angle": angle})
            return {f["what"] for f in detect.finds.values()}
        self.assertEqual(tries(0.0), {"stuck"})
        self.assertEqual(tries(4.0), set())

    def test_water_that_nobody_gets_out_of_soon(self):
        def swims(walled):
            body, town = self.stage()
            town.x, town.z = -10.5, 9.5
            body.perceive()
            if walled:                                                  # a quay without steps
                for x0, z0, x1, z1 in ((-21, 0, -2, 0), (-21, 8, -2, 8), (-21, 0, -21, 8), (-2, 0, -2, 8)):
                    town.fill(x0, z0, x1, z1, "#")
            town.x, town.z = -10.5, 4.5
            town.y = town.floor()
            body.perceive()
            first = body.act("walk", {"where": "ashore"})
            for _ in range(5 if walled else 0):
                body.act("walk", {"where": "back to the shore"})
                body.act("wait", {"seconds": 9})
            if walled:
                town.fill(-21, 8, -2, 8, ".")                           # at last he finds the ladder
                self.assertTrue(first["did"].startswith("You swim and look"), first)
                self.assertTrue(body.act("walk", {"where": "ashore"})["did"].startswith("You are out of the water"))
            else:
                self.assertTrue(first["did"].startswith("You are out of the water"), first)
            body.perceive()
            body.close()
            return {f["what"]: f for f in body.detect.finds.values()}
        found = swims(True)
        self.assertEqual(set(found), {"hard-ashore"})
        self.assertFalse(found["hard-ashore"]["sure"])                  # a wild lake is allowed to be wild
        self.assertEqual(found["hard-ashore"]["at"][1:4], [-10.5, 61.0, 9.5])
        self.assertEqual(swims(False), {})

    def test_a_game_that_was_closed_is_no_fault_of_the_place_but_a_crash_is(self):
        from player_body import Gone
        for told, finds in (("", set()), ("Rendering screen / java.lang.NullPointerException", {"crash"})):
            body, _ = self.stage()
            body.act("wait", {"seconds": 1})
            body.game.crashed = lambda told=told: told

            def gone():
                raise Gone("No client with the MCKit Eyes mod answers.", "")
            body.game.senses = gone
            body._live()                                                # the thread of the reflexes; it ends because the evening does
            self.assertEqual(body.over, "game closed")
            self.assertEqual(body.broke, None if told else 1)
            body.close()
            self.assertEqual({f["what"] for f in body.detect.finds.values()}, finds)

    def test_a_phone_that_never_gets_to_the_menu_is_a_fault_with_its_repair(self):
        """47 acts on a phone without menu, shop or quest, and the page of the owner said nothing."""
        def walks(device="phone", opens=False, promise=True, minutes=4):
            body, town = self.stage(name="newcomer", language="vi", minutes=minutes, character={"device": device}, empty=not promise)
            if promise:
                town.chat("[ Mở menu ] Hoặc gõ /trigger town.menu bất cứ lúc nào. Có cửa hàng và nhiệm vụ.")
            body.perceive()
            if opens:
                town.open("home")
                body.perceive()
                body.act("key", {"name": "escape"})
            for i in range(24):
                body.act("walk", {"where": ("right 90", "left 90")[i % 2], "steps": 4})
                body.act("wait", {"seconds": 5})
            body.close()
            return {f["what"]: f for f in body.detect.finds.values()}
        found = walks()
        self.assertIn("no-way-in", found)
        self.assertTrue(found["no-way-in"]["sure"])
        self.assertIn("menu, cửa hàng hay nhiệm vụ", found["no-way-in"]["words"])
        self.assertIn("chạm vào là mở menu", found["no-way-in"]["words"])
        for more in ({"device": "computer"}, {"opens": True}, {"promise": False}):
            self.assertNotIn("no-way-in", walks(**more), more)

    def test_a_sign_that_says_touch_here_is_touched(self):
        body, town = self.stage(name="newcomer", language="vi")
        mind = Wordless(body, 1)
        moment = body.perceive()
        moment |= {"window": None, "around": [{"n": 1, "what": "words", "words": "Chạm vào đây để mở menu", "side": "ahead", "steps": 4, "height": "same"}, {"n": 2, "what": "words", "words": "Bến cảng", "side": "ahead", "steps": 4, "height": "same"}]}
        verbs = {args.get("thing") or args.get("where"): verb for _, key, verb, args in mind._outside(moment) if key.startswith("words ")}
        self.assertEqual(verbs, {"1": "use", "2": "walk"})

    def test_every_kind_of_find_has_words_in_both_languages_and_an_example_here(self):
        import re
        shown = {w for w, _ in WAYS.values()} | {"invisible-wall", "no-way-out", "out-of-reach", "other-language", "client-log", "no-way-in", "title-covered", "long-text", "stuck", "death-on-arrival", "hard-ashore", "crash"}
        self.assertEqual(set(FINDS), shown)
        for what, (en, vi) in FINDS.items():
            self.assertEqual(set(re.findall(r"\{(\w+)\}", en)), set(re.findall(r"\{(\w+)\}", vi)), what)

    def test_death_right_after_the_arrival(self):
        self.assertIn("death-on-arrival", self.meet("arrival-below", [("wait", {"seconds": 6})] * 2, True))
        body, town = self.stage()
        body.act("wait", {"seconds": 14})
        town.die("Guest_1 was slain by Zombie")                         # he has been here for a while: that is a part of the game
        body.act("wait", {"seconds": 2})
        self.assertEqual(body.detect.finds, {})

    def test_texts_that_were_meant_for_the_computer(self):
        odd = ("make a wish, null.", "Hello %player_name%", "Price: ${price}", "block.minecraft.stone", "You have $(coins) coins", "<red>Danger</red>", "§cRed", "&aGreen text", "minecraft:diamond_sword", "town:item/lantern/big", '{"text":"Hi"}',
               "Welcome {player}!", "[object Object]", "undefined coins", "gui.menu.shop.title", "Score NaN")
        fine = ("Nothing to see here", "50% off today!", "Tom & Jerry", "Visit play.example.com", "mc.example.net:25565", "Version 1.21.11", "3/5 found", "Nullpunkt", "Das kostet null Euro und ist nicht viel", "R&D", "a:b", "10:30", "Any work for me?", "Giảm giá 50%",
                "{ }", "discord.gg/abc", "Press G", "<Lan> hello", "Chào mừng!", "I <3 you", "store.example.com/vip", "...")
        for text in odd:
            self.assertTrue(odd_text(text), text)
        for text in fine:
            self.assertEqual(odd_text(text), "", text)

    def test_languages_are_told_apart(self):
        for text, tongue in (("Buy one thing in the shop and come back", "en"), ("Mua một món trong cửa hàng rồi quay lại", "vi"), ("Kauf etwas im Laden und komm dann zu mir", "de"), ("Chào mừng", "vi"), ("Ruby Sword", ""), ("Привет", "ru"), ("こんにちは", "ja"), ("250", ""),
                             ("Achète quelque chose dans la boutique et reviens me voir", "fr"), ("OK", ""),
                             ("[ English ] [ Tiếng Việt ]", ""), ("中文 | English | Deutsch | Français", ""), ("Ngôn ngữ: English | Tiếng Việt", "vi"), ("Welcome to Bến Hoa Đăng, have fun", ""), ("You have joined Thanh Vân Môn and this is the gate", "en"),
                             ("Sang giai đoạn 2", "vi")):
            self.assertEqual(language_of(text), tongue, text)

    def test_numbers_of_money(self):
        self.assertEqual([number(t) for t in ("60 coins", "1.250 xu", "12,5", "0/5", "none", "2 for 1")], [60, 1250, 12.5, None, None, None])
        self.assertEqual(player_detect.paid(["250 coins", "Lost 3"], ["190 coins", "Lost 1"], 60), 60)
        self.assertEqual(player_detect.paid(["250 coins"], ["250 coins"], 60), 0)


# ---------------------------------------------------------------- the mind
class Mind(Room):
    def test_the_same_dice_give_the_same_evening_and_others_do_not(self):
        lines = lambda seed: [(m["verb"], json.dumps(m["args"])) for m in self.steps(self.evening(seed)[0])]      # noqa: E731
        first, again, other = lines(5), lines(5), lines(6)
        self.assertEqual(first, again)
        self.assertNotEqual(first[:12], other[:12])
        shared = len(set(first) & set(other)) / len(set(first) | set(other))
        self.assertLess(shared, 0.7)                                    # the wordless one of the trial shared 54 %

    def test_he_gets_around_and_tries_what_he_is_offered(self):
        total = Counter()
        for seed in (1, 2):
            body, town, r = self.evening(seed, minutes=8)
            total += Counter(places=r["places"], windows=r["windows"], pressed=r["pressed"], figures=r["figures"])
            self.assertLessEqual(len(r["not_pressed"]), 6, r)
        self.assertGreater(total["places"], 2 * 25)
        self.assertGreater(total["pressed"], 2 * 9)
        self.assertGreater(total["figures"], 2)

    def test_a_few_minutes_on_a_slow_computer_are_not_spent_in_one_menu(self):
        """Seventeen acts in three minutes, all of them in one shop, and the same flask four times: nobody had seen the map."""
        again = 0
        for name in ("achiever", "veteran", "newcomer"):
            for seed in (1, 2, 3):
                body, town = self.stage(name=name, minutes=3)
                act = body.act

                def slow(verb, *args, **more):
                    body.clock.sleep(8 if verb not in ("wish", "leave") else 0)
                    return act(verb, *args, **more)
                body.act = slow
                r = Wordless(body, seed).play()
                body.close()
                with self.subTest(name=name, seed=seed):
                    self.assertFalse(r["stayed"], r["tale"])
                    self.assertGreater(r["walked"], 5)
                    self.assertGreater(r["windows"], 0)
                    inside = [bool(m["window"]) for m in self.steps(body)]
                    again += sum(b and not a for a, b in zip(inside, inside[1:])) + inside[0] > 1
        self.assertGreaterEqual(again, 6, "and mostly he comes back to the menus")

    def test_one_of_each_is_enough(self):
        goods, most = ("river lantern", "bamboo spear", "paper fan"), Counter()
        for name in ("achiever", "cheat", "control"):
            for seed in (1, 2):
                body, _, _ = self.evening(seed, name=name)
                bought = Counter(m["button"].casefold() for m in self.steps(body) if m["verb"] == "press" and m["changed"] and m["button"].casefold() in goods)
                most.update(bought.keys())
                self.assertLessEqual(max(bought.values(), default=0), 1, (name, seed, bought))
        self.assertGreater(len(most), 1, "but he does buy")

    def test_he_follows_signs_and_quests_without_understanding_them(self):
        done = Counter()
        for seed in range(3):
            body, town, _ = self.evening(seed, name="fighter")
            verbs = [m["verb"] for m in self.steps(body)]
            done["menu"] += any(m["verb"] == "key" and m["args"].get("name") == "menu" or "trigger" in str(m["args"]) or m["verb"] == "press" and "menu" in str(m["args"]) for m in self.steps(body))
            done["hit"] += "hit" in verbs
            done["bought"] += town.quests["buy"]
            done["found"] += town.quests["find"] > 0
        self.assertEqual(done["menu"], 3)                               # "Press G for the menu" stands on a sign, the command in the chat
        self.assertGreaterEqual(done["hit"], 2)                         # "Defeat 3 zombies"
        self.assertGreaterEqual(done["bought"], 2)
        self.assertGreaterEqual(done["found"], 2)

    def test_the_death_screen_is_no_menu(self):
        """In the trial he closed it 200 times, because its button is grey for a moment."""
        body, town = self.stage(minutes=3)
        mind = Wordless(body, 3)
        mind.step()
        town.die("Guest_1 was slain by Zombie")
        for _ in range(12):
            mind.step()
        self.assertGreater(town.health, 0)
        on_it = [m["verb"] for m in self.steps(body) if m["window"].startswith("You Died")]
        self.assertEqual(set(on_it), {"wait"})
        self.assertLess(len(on_it), 6)

    def test_a_game_that_stands_still_for_a_while_does_not_end_the_evening(self):
        for times, survives in ((2, True), (9, False)):
            body, town = self.stage(minutes=1)
            plain, left = body.game.window, [times]

            def window():
                if left[0] and body.now.get("window") is not None:
                    left[0] -= 1
                    raise Stop("the game did not react for 75 s", "")
                return plain()
            body.game.window = window
            town.open("home")
            mind = Wordless(body, 1)
            if survives:
                self.assertEqual(mind.play()["why"], "time")
            else:
                with self.assertRaises(Stop):
                    mind.play()

    def test_he_leaves_a_dull_place_by_himself(self):
        body, _, r = self.evening(1, name="child", empty=True, minutes=30)
        self.assertEqual(r["why"], "bored")
        self.assertLess(r["seconds"], 600)

    def test_the_summary_in_the_language_of_the_player(self):
        for language, word in (("en", "without words"), ("vi", "không lời")):
            body, _, r = self.evening(1, minutes=2, language=language)
            self.assertIn(word, r["tale"])
            self.assertEqual((r["mind"], r["seed"], r["steps"]), ("wordless", 1, body.steps))
            presses = sum(m["verb"] == "press" and (bool(m["button"]) or m["changed"]) for m in self.steps(body))
            self.assertEqual((r["presses"], r["deaths"], r["places"]), (presses, body.deaths, len(body.places.cells)))
            json.dumps(r)

    def test_the_stroll_of_another_mind_presses_nothing(self):
        body, town = self.stage()
        body.autopilot = stroller(body, 4)
        body.perceive()
        r = body.act("stroll", {"seconds": 20}, "to see more of the place")
        self.assertIn("stroll", r["did"])
        verbs = {m["verb"] for m in self.steps(body) if m["by"] == "stroll"}
        self.assertLessEqual(verbs, {"walk", "turn", "wait"})
        self.assertTrue(verbs)


class Characters(Room):
    def test_they_differ_from_each_other_more_than_each_from_himself_and_call_nothing_broken(self):
        evenings: dict[str, list] = {}
        for name in player.characters():
            for seed in (1, 8, 15):
                body, _, _ = self.evening(seed, name=name, minutes=4)
                evenings.setdefault(name, []).append(player_exam.habits(body.out))
                self.assertEqual([f["words"] for f in body.detect.finds.values() if f["sure"]], [], name)      # the town is clean
        r = player_exam.apart(evenings)
        self.assertGreater(r["between_mean"], 2 * r["within_mean"], r)
        control = evenings.pop("control")
        weak = [name for name, own in evenings.items() if not player_exam.separates(player.characters()[name], own, control)]
        self.assertLessEqual(len(weak), 1, weak)                        # each has a signal of his own against the player without habits


if __name__ == "__main__":
    unittest.main()
