"""The body of the test player: senses, hands, reflexes, limits and the record, against a pretended game that answers like the mod."""
from __future__ import annotations

import json
import re
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import player  # noqa: E402
import player_body  # noqa: E402
import player_minecraft  # noqa: E402
from ai_client import Stop  # noqa: E402
from player_needs import Needs  # noqa: E402
from pretend_mod import GROUND, PretendMod, Town, rehearsal  # noqa: E402

NAM = {"id": "nam", "name": "Nam", "patience": 80, "speaks": "en", "tongues": ["en"], "reads": 200, "courage": 0.7}


class Room(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(prefix="mckit-player-")
        self.addCleanup(holder.cleanup)
        self.out = Path(holder.name)

    def body(self, faults=(), character=None, minutes=6, language="en", **town):
        body, place = rehearsal({**NAM, **(character or {})}, self.out, tuple(faults), minutes, language=language, **town)
        self.addCleanup(body.close)
        return body, place

    def record(self, kind=None):
        lines = [json.loads(line) for line in (self.out / "timeline.jsonl").read_text(encoding="utf-8").splitlines()]
        return [m for m in lines if kind in (None, m["kind"])]


class Moments(Room):
    def test_a_moment_has_the_agreed_parts(self):
        body, _ = self.body()
        m = body.perceive()
        self.assertEqual({"happened", "window", "around", "way", "been", "self", "hud", "feeling", "mood", "enough", "late", "over"} - set(m), set())
        lan = next(t for t in m["around"] if t["words"] == "Lan")
        self.assertEqual((lan["what"], lan["height"]), ("figure", "same"))
        self.assertIn(lan["side"], player_body.SIDES)
        self.assertEqual(m["self"]["hearts"], 10)
        self.assertIsNone(m["window"])
        self.assertEqual({e["what"] for e in m["happened"]} & {"title", "chat"}, {"title", "chat"})
        json.dumps(m)                                                   # an engine sends it over a wire

    def test_a_window_reads_like_a_page_and_a_card_carries_its_price(self):
        body, _ = self.body()
        body.act("key", {"name": "menu"})
        body.act("press", {"words": "Shop"}, "things to buy")
        w = body.perceive()["window"]
        self.assertEqual((w["title"], w["kind"]), ("Shop", "menu"))
        self.assertIn("250 coins", w["reads"])
        spear = next(b for b in w["buttons"] if b["words"] == "Bamboo Spear")
        self.assertEqual(spear["more"], ["60"])
        self.assertNotIn("60", w["reads"])                              # the price belongs to the card and is not read twice
        self.assertFalse(any("custom screen" in b["words"] for b in w["buttons"]))

    def test_words_betray_no_place_number_file_or_id(self):
        """Whatever the body can say in an evening: no coordinates, no ids, no names of files, nothing a player could not see."""
        for language in ("en", "vi"):
            body, town = self.body(("missing-model", "out-of-reach"), language=language)
            said = []
            for verb, args in (("look", {}), ("walk", {"where": "Lan"}), ("use", {"thing": "Lan"}), ("press", {"words": "Any work"}), ("key", {"name": "escape"}), ("turn", {"where": "left"}), ("walk", {"where": "forward", "steps": 9}), ("use", {}), ("hit", {"thing": "9"}),
                               ("remember", {"name": "the quay"}), ("walk", {"where": "right 40", "steps": 12}), ("walk", {"where": "the quay"}), ("say", {"words": "/spawn"}), ("key", {"name": "bag"})):
                outcome = body.act(verb, args)
                said.append(body.tell(body.perceive(), outcome))
            text = "\n".join(said)
            for wrong in ("minecraft:", "town:", "item_display", "mannequin", "interaction", "text_display", "overworld", ".json", "/root", "/tmp", "Paper", "model", "yaw"):
                self.assertNotIn(wrong, text)
            for value in (f"{town.x:.1f}", f"{town.z:.1f}", str(GROUND)):
                self.assertNotRegex(text, rf"(?<![\d.]){re.escape(value)}(?![\d.])")

    def test_he_sees_where_a_way_ends_but_not_a_wall_nobody_can_see(self):
        body, town = self.body(("invisible-wall",))
        town.x, town.z, town.yaw = 5.5, -1.5, 0.0                       # the water begins two steps to the south
        m = body.perceive()
        self.assertEqual((m["way"]["ahead"], m["ends"]["ahead"]), (2, "water"))
        self.assertIn("ahead 2 (then water)", body.tell(m))
        town.x, town.z, town.yaw = -9.5, -2.5, 90.0
        m = body.perceive()
        self.assertNotIn("ahead", m["ends"])
        self.assertGreaterEqual(m["way"]["ahead"], 12)
        self.assertNotIn("invisible", body.tell(m))
        town.x, town.z = 5.5, 3.5
        body._beat()
        self.assertIn("You are in the water.", body.tell(body.perceive()))

    def test_nothing_behind_a_wall_and_nothing_silent_behind_the_back(self):
        body, town = self.body()
        town.x, town.z, town.yaw = -24.5, -10.5, -90.0                  # a house stands between him and Bao
        body.perceive()
        self.assertNotIn("Bao", json.dumps(body.perceive()["around"]))
        town.x, town.z, town.yaw = 5.5, 0.5, 0.0                        # Lan stands close behind him; he has not seen her in this place
        body._memory.clear()
        names = [t["words"] for t in body.perceive()["around"]]
        self.assertNotIn("Lan", names)
        body.act("turn", {"where": "back"})
        self.assertIn("Lan", [t["words"] for t in body.perceive()["around"]])
        body.act("turn", {"where": "back"})
        self.assertIn("Lan", [t["words"] for t in body.perceive()["around"]])      # now he remembers that she stands there

    def test_the_first_version_of_the_mod_still_works(self):
        body, town = self.body(modern=False)
        m = body.perceive()
        self.assertNotIn("way", m)
        self.assertIn("Lan", [t["words"] for t in m["around"]])
        body.act("key", {"name": "menu"})
        r = body.act("press", {"words": "Shop"})
        self.assertTrue(r["changed"])
        self.assertTrue(any("Bamboo Spear" in text for text in body.perceive()["window"]["reads"]))
        body.act("key", {"name": "escape"})
        self.assertEqual(body.act("walk", {"where": "forward", "steps": 8})["stopped_by"], "arrived")
        self.assertFalse(body.game.can_halt)

    def test_a_character_reads_only_so_far(self):
        body, _ = self.body(character={"reads": 10})
        body.act("use", {"thing": "2"})
        body.act("walk", {"where": "Lan"})
        body.act("use", {"thing": "Lan"})
        text = " ".join(body.perceive()["window"]["reads"])
        self.assertIn("you stopped reading", text)
        self.assertNotIn("make a wish", text)
        self.assertIn("Choose a lantern and make a wish", json.dumps(self.record("unread")))      # the whole text stays in the record

    def test_a_language_he_does_not_know_stops_him(self):
        body, _ = self.body(character={"tongues": ["vi"]}, language="vi")
        body.act("walk", {"where": "Lan"})
        body.act("use", {"thing": "Lan"})
        text = body.tell(body.perceive())
        self.assertIn("bạn không hiểu thứ tiếng này", text)

    def test_both_languages_have_the_same_words(self):
        self.assertEqual(set(player_body.EN) - set(player_body.VI), set())
        self.assertEqual(set(player_body.VI) - set(player_body.EN), set(player_body.SIDES))
        for key, text in player_body.EN.items():
            fields = lambda t: set(re.findall(r"\{(\w+)\}", t))         # noqa: E731
            self.assertEqual(fields(text), fields(player_body.VI[key]), key)

    def test_a_phone_has_no_menu_key_no_commands_and_shows_nothing_under_the_mouse(self):
        body, town = self.body(character={"device": "phone"})
        self.assertIn("no such key", body.act("key", {"name": "menu"})["did"])
        self.assertIn("do not know how to type", body.act("say", {"words": "/trigger town.menu"})["did"])
        self.assertIsNone(town.page)
        body.perceive(eyes=True)
        self.assertEqual(next(a for c, a in town.requests if c == "shot")["zoom"], 0.75)


class Acts(Room):
    def test_the_step_in_the_record_can_be_checked_and_repeated(self):
        body, _ = self.body()
        body.act("key", {"name": "menu"})
        body.act("press", {"words": "Shop"}, "a shop")
        step = self.record("step")[-1]
        self.assertEqual((step["verb"], step["expect"], step["window"], step["window_after"], step["button"], step["n"]), ("press", "a shop", "Where to?", "Shop", "Shop", 2))
        self.assertEqual(step["client"], [["click", "Shop"]])
        self.assertEqual(len(step["at"]), 6)
        self.assertEqual({"did", "changed", "stopped_by", "seconds", "thought", "will", "to", "args", "thing"} - set(step), set())

    def test_nothing_changed_is_said_and_costs_patience(self):
        body, _ = self.body(("dead-button",))
        body.act("key", {"name": "menu"})
        body.act("press", {"words": "Places"})
        before = body.needs.will
        r = body.act("press", {"words": "Tavern"})
        self.assertFalse(r["changed"])
        self.assertIn("Nothing you can see has changed", r["did"])
        first = before - body.needs.will
        before = body.needs.will
        body.act("press", {"words": "Tavern"})
        self.assertGreater(before - body.needs.will, first)             # the same failure again annoys more

    def test_a_jump_behind_an_open_window_is_a_change(self):
        body, town = self.body()
        body.act("key", {"name": "menu"})
        body.act("press", {"words": "Places"})
        town.pressed = lambda what: setattr(town, "x", 28.0) or setattr(town, "z", -18.0)
        r = body.act("press", {"words": "Landmark"})
        self.assertTrue(r["changed"])
        self.assertIn("moved", [e["what"] for e in body.perceive()["happened"]])

    def test_a_chest_is_opened_by_hand_and_what_he_takes_is_told(self):
        body, town = self.body()
        town.x, town.z, town.yaw = 20.5, 9.5, -90.0
        chest = next(t for t in body.perceive()["around"] if t["what"] == "touch")
        self.assertEqual((chest["looks"], chest["words"]), ("a chest", ""))
        self.assertEqual(body.act("use", {"thing": str(chest["n"])}, "something in it")["stopped_by"], "window")
        w = body.perceive()["window"]
        self.assertEqual((w["kind"], [t["words"] for t in w["things"]]), ("chest", ["Dried Fish", "Old Map"]))
        self.assertTrue(body.act("press", {"words": "Dried Fish"})["changed"])
        m = body.perceive()
        self.assertIn("You got Dried Fish x3.", [e["words"] for e in m["happened"]])
        self.assertEqual([t["words"] for t in m["window"]["bag"]], ["Dried Fish"])

    def test_a_card_is_pressed_although_its_name_stands_on_the_hud_too(self):
        """On a real server the hand clicked the quest line behind the window, twice, and the page called a good button dead."""
        body, town = self.body()
        town.quests["find"], town.tracker, town.offer = 5, "Lost treasures  5/5", "Quest finished! Click here for your reward."
        body.act("key", {"name": "menu"})
        body.act("press", {"words": "Quests"})
        window = body.perceive()["window"]
        names = [b["words"] for b in window["buttons"]]
        self.assertIn("Lost treasures", names)
        self.assertNotIn(town.offer, names, "a line of the chat behind the window is no button of the window")
        coins = town.coins
        self.assertTrue(body.act("press", {"words": "Lost treasures"})["changed"])
        self.assertEqual(town.coins, coins + 60)
        self.assertEqual(body.game.done, [["click", "--at", "120", "60"]])

    def test_he_can_click_a_line_of_the_chat(self):
        body, town = self.body()
        self.assertTrue(body.act("press", {"words": "Open the menu"})["changed"])
        self.assertEqual(town.page, "home")

    def test_a_place_with_a_name_is_found_again_without_a_coordinate(self):
        body, town = self.body()
        body.act("walk", {"where": "Lan"})
        body.act("remember", {"name": "Lan's quay"})
        there = (town.x, town.z)
        body.act("walk", {"where": "left 90", "steps": 14})
        body.act("walk", {"where": "back", "steps": 9})
        self.assertGreater(abs(town.x - there[0]) + abs(town.z - there[1]), 8)
        r = body.act("walk", {"where": "Lan's quay"})
        self.assertEqual(r["stopped_by"], "arrived")
        self.assertLess(abs(town.x - there[0]) + abs(town.z - there[1]), 4)
        self.assertEqual(body.perceive()["self"]["place"], "Lan's quay")
        self.assertIn("no place", body.act("walk", {"where": "the moon"})["did"])

    def test_directions_count_from_the_last_look(self):
        body, town = self.body()
        body.perceive()
        looked = town.yaw
        town.yaw += 70                                                  # he looked around while he was thinking
        body.act("walk", {"where": "forward", "steps": 6})
        self.assertAlmostEqual((town.yaw - looked + 180) % 360 - 180, 0, delta=25)

    def test_own_words_cost_no_time_and_stand_in_the_record(self):
        body, town = self.body()
        body.perceive()
        now = body.clock.now()
        body.act("wish", {"words": "find the tower", "why": "it is tall"})
        body.act("diary", {"words": "Lanterns everywhere!"})
        self.assertLess(body.clock.now() - now, 0.2)
        self.assertEqual(json.loads((self.out / "diary.jsonl").read_text(encoding="utf-8"))["wish"], "find the tower")
        self.assertEqual(body.act("leave", {"why": "bed time"})["stopped_by"], "over")
        self.assertEqual((body.over, body.act("walk", {"where": "forward"})["stopped_by"]), ("left", "over"))
        self.assertEqual([m["kind"] for m in self.record() if m["kind"] in ("wish", "diary", "leave")], ["wish", "diary", "leave"])

    def test_the_chat_is_limited(self):
        body, town = self.body()
        body.act("say", {"words": "a" * 500})
        now = body.clock.now()
        body.act("say", {"words": "again"})
        self.assertGreaterEqual(body.clock.now() - now, 1.2)            # one line in two seconds
        self.assertEqual(max(len(a["text"]) for c, a in town.requests if c == "chat"), 200)


class Limits(Room):
    def test_the_end_is_soft(self):
        body, _ = self.body(minutes=1)
        body.perceive()
        body.act("wish", {"words": "look into the bag"})
        body.clock.sleep(50)
        self.assertEqual(body.perceive()["late"], "soon")
        body.clock.sleep(12)
        m = body.perceive()
        self.assertEqual((m["late"], m["over"]), ("now", ""))
        self.assertNotEqual(body.act("key", {"name": "bag"})["stopped_by"], "over")      # the look into the bag that a hard end once cut off
        for _ in range(8):
            body.act("turn", {"where": "left"})
            body.perceive()
        self.assertEqual(body.over, "time")

    def test_he_leaves_a_place_where_nothing_happens(self):
        body, _ = self.body(character={"patience": 60, "drain": 0.12}, empty=True, minutes=30)
        while not body.over and body.clock.now() < 1500:
            body.act("wait", {"seconds": 5})
            body.perceive()
        self.assertEqual(body.over, "bored")
        self.assertLess(body.clock.now(), 400)

    def test_an_operator_does_not_play(self):
        body, town = self.body()
        town.permission = 4
        with self.assertRaises(Stop) as stop:
            body.start()
        self.assertIn("operator rights", stop.exception.problem)

    def test_a_finished_quest_makes_him_proud_and_a_beaten_place_makes_him_careful(self):
        body, town = self.body(monsters=False)
        body.perceive()
        self.assertEqual(body.perceive()["mood"]["pride"], 0)
        town.chat("Quest finished! Click here for your reward.")
        m = body.perceive()
        self.assertGreater(m["mood"]["pride"], 25)
        self.assertIn("proud", m["feeling"])
        town.health = 14.0
        body.perceive()
        start = (town.x, town.z)
        town.health = 20.0
        body.act("walk", {"where": "right 90", "steps": 12})
        body.clock.sleep(30)
        town.x, town.z = start
        body._beat()
        self.assertIn("scare", [e["what"] for e in body.perceive()["happened"]])

    def test_a_file_named_stop_ends_the_evening(self):
        body, _ = self.body()
        (self.out / "stop").write_text("")
        self.assertEqual(body.perceive()["over"], "stopped")


class Feelings(unittest.TestCase):
    def test_the_tenth_lantern_is_no_news(self):
        needs = Needs({})
        worth = [needs.wonder("thing", f"lantern {i}") for i in range(10)]
        self.assertGreater(worth[0], 2 * worth[9])
        self.assertEqual(needs.wonder("thing", "lantern 0"), 0)

    def test_time_without_news_tires_more_and_more(self):
        needs = Needs({"patience": 80, "drain": 0.1})
        wills = [needs.will]
        for t in range(10, 101, 10):
            needs.passed(t)
            wills.append(needs.will)
        self.assertGreater(wills[-2] - wills[-1], 2 * (wills[0] - wills[1]))
        self.assertIn("feel_bored", [k for k, _ in needs.feelings()])

    def test_fear_company_and_pride(self):
        shy, brave = Needs({"courage": 0.1}), Needs({"courage": 1.0})
        shy.hurt(3), brave.hurt(3)
        self.assertGreater(shy.fear, brave.fear)
        shy.passed(30), shy.passed(60)
        self.assertLess(shy.fear, 45)
        talker = Needs({"likes": {"talk": 2.4}})
        talker.said(0)
        talker.passed(15), talker.passed(30)
        self.assertEqual(talker.unheard, 1)
        lonely = talker.company
        talker.spoken_to()
        self.assertLess(talker.company, lonely)
        talker.proud()
        self.assertGreater(talker.pride, 0)

    def test_a_place_that_hurt_him_is_remembered(self):
        needs = Needs({"courage": 0.3})
        needs.scared()
        self.assertGreater(needs.fear, 20)
        self.assertIn("feel_uneasy", [k for k, _ in needs.feelings()])

    def test_dying_again_and_again_makes_him_leave(self):
        needs = Needs({"patience": 80, "temper": 4})
        for _ in range(5):
            needs.died()
        self.assertTrue(needs.enough())


class Alive(Room):
    """With a real socket and the real thread: this is where the first trial failed."""

    def live(self, speed=12.0, faults=(), character=None, **more):
        clock = player_body.Clock(speed)
        town = Town(clock, faults, **more)
        mod = PretendMod(self.out, town)
        self.addCleanup(mod.close)
        game = player_minecraft.MinecraftGame(mod.control, "localhost", clock=clock)
        self.addCleanup(game.close_lines)
        body = player_body.Body(game, {**NAM, **(character or {})}, self.out / "evening", 6, "en", clock)
        self.addCleanup(body.close)
        body.start()
        return body, town

    def lines(self, kind):
        return [m for m in map(json.loads, (self.out / "evening" / "timeline.jsonl").read_text(encoding="utf-8").splitlines()) if m["kind"] == kind]

    def until(self, true, seconds=6.0):
        end = time.time() + seconds
        while time.time() < end and not true():
            time.sleep(0.02)
        return true()

    def test_reflexes_run_while_the_mind_thinks(self):
        """A mind that thought for 22 seconds was once killed by a zombie from 17 steps away."""
        body, town = self.live()
        body.perceive()
        with town.lock:
            town.add("zombie", town.x + 6, town.z)
        self.assertTrue(self.until(lambda: any(r["what"] in ("strike", "flee") for r in self.lines("reflex"))))      # nobody called act()
        self.assertTrue(self.until(lambda: not any(e["type"] == "zombie" for e in list(town.entities.values())) or town.health < 20))
        self.assertGreater(town.health, 0)
        words = " ".join(e["words"] for e in body.perceive()["happened"])
        self.assertIn("zombie", words)
        self.assertIn("without thinking", words)

    def test_a_coward_runs(self):
        body, town = self.live(character={"courage": 0.1})
        body.perceive()
        with town.lock:
            zombie = town.add("zombie", town.x + 4, town.z)
        self.assertTrue(self.until(lambda: any(r["what"] == "flee" for r in self.lines("reflex"))))
        self.assertIn(zombie, town.entities)

    def test_bad_news_reaches_a_thinking_mind(self):
        body, town = self.live()
        body.perceive()
        with town.lock:
            town.health = 11.0
        event = body.news.get(timeout=5)
        self.assertEqual((event["what"], event["weight"]), ("hurt", 3))
        self.assertIn("hurt", [e["what"] for e in body.perceive()["happened"]])      # and it is told with the next moment too

    def test_a_walk_ends_early_when_something_happens(self):
        body, town = self.live()
        body.perceive()
        result = {}
        walk = threading.Thread(target=lambda: result.update(body.act("walk", {"where": "forward", "steps": 30})))
        walk.start()
        self.assertTrue(self.until(lambda: body._acting == "walk"))
        time.sleep(0.1)
        with town.lock:
            town.health -= 5
        walk.join(8)
        self.assertEqual(result["stopped_by"], "hurt")
        self.assertIn("something hurts you", result["did"])

    def test_after_a_death_he_comes_back_by_himself(self):
        body, town = self.live()
        body.perceive()
        with town.lock:
            town.die("Guest_1 was slain by Zombie")
        self.assertTrue(self.until(lambda: town.health > 0))
        self.assertTrue(self.until(lambda: "alive" in [m["what"] for m in self.lines("event")]))
        m = body.perceive()
        self.assertEqual([e["what"] for e in m["happened"] if e["what"] in ("died", "alive")], ["died", "alive"])
        self.assertEqual(body.deaths, 1)

    def test_under_water_he_swims_up(self):
        body, town = self.live()
        body.perceive()
        town.under = True
        self.assertTrue(self.until(lambda: not town.under))             # nobody told him to
        self.assertIn("swim", [r["what"] for r in self.lines("reflex")])

    def test_a_slow_computer_is_not_boredom(self):
        body, town = self.body(minutes=4)
        body.act("wait", {"seconds": 1})
        will, body._thinking, began = body.needs.will, True, body.clock.now()
        for _ in range(200):                                            # one thought of 200 seconds on a choked computer
            body.clock.sleep(1)
            body._beat()
        self.assertGreater(body.needs.will, will - 15)
        self.assertEqual(body.over, "")
        self.assertAlmostEqual(body.lost, body.clock.now() - began - player_body.LONG_THOUGHT, delta=2)
        for _ in range(400):
            body.clock.sleep(1)
            body._beat()
        self.assertEqual(body.lost, 240)                                # at most as long again
        self.assertEqual(body.over, "time")

    def test_the_evening_begins_with_his_first_act(self):
        body, _ = self.live(speed=400.0)                                # his program needs minutes to start on a choked computer
        will = body.needs.will
        self.assertTrue(self.until(lambda: body.clock.now() > 500))
        self.assertEqual(body.over, "")
        self.assertGreater(body.needs.will, will - 3)
        body.act("look", {})
        self.assertGreater(body.lost_before, 400)
        self.assertEqual(body.over, "")

    def test_glances_do_not_change_what_forward_means(self):
        body, town = self.body()
        body.perceive()
        view = town.yaw
        town.yaw, body._glanced = view + 130, True                      # a reflex turned his head while he thought
        body._beat()
        body.act("say", {"words": "hello"})
        self.assertAlmostEqual((town.yaw - view + 180) % 360 - 180, 0, delta=1)
        self.assertFalse(body._glanced)

    def test_a_door_answers_without_a_word(self):
        body, town = self.body()
        door = {"id": "5.5 61 -3.5", "at": (town.x, town.y, town.z - 1.5), "angle": 0, "far": 1.5, "up": 0, "seen": True, "view": True, "words": "", "what": "touch", "block": True, "open": False, "looks": {"en": "a door", "vi": "một cánh cửa"}, "type": "oak_door", "enemy": False, "loud": False, "broken": False}
        body.game.things = lambda: [dict(door)]
        body.game.touch = lambda thing, hit=False: door.update(open=not door["open"]) or {"on": "oak door"}
        n = next(t["n"] for t in body.perceive()["around"] if t["words"] == "a door" or t.get("looks") == "a door")
        first = body.act("use", {"thing": str(n)})
        self.assertTrue(first["did"].endswith("It is open now."), first)
        self.assertTrue(first["changed"])

    def test_he_looks_at_whoever_speaks_to_him(self):
        body, town = self.live()
        with town.lock:
            town.add("player", town.x + 6, town.z, name="Lan_99")
        body.perceive()
        town.chat("<Lan_99> hello, are you new here?")
        self.assertTrue(self.until(lambda: abs((town.yaw + 90 + 180) % 360 - 180) < 15))      # she stands to his east
        e = next(e for e in body.perceive()["happened"] if e["what"] == "spoken to")
        self.assertEqual(e["words"], 'Lan_99 says: "hello, are you new here?"')
        self.assertLess(body.needs.company, 20)

    def test_stop_from_another_thread(self):
        body, town = self.live(speed=4.0)
        body.perceive()
        result = {}
        walk = threading.Thread(target=lambda: result.update(body.act("walk", {"where": "forward", "steps": 40})))
        walk.start()
        self.assertTrue(self.until(lambda: body._acting == "walk"))
        body.stop("the friend calls")
        walk.join(6)
        self.assertFalse(walk.is_alive())
        self.assertLess(result["seconds"], 8)

    def test_he_looks_around_while_the_mind_takes_its_time(self):
        body, town = self.live(speed=40.0, monsters=False)
        body.perceive()
        looked = town.yaw
        self.assertTrue(self.until(lambda: abs(town.yaw - looked) > 10))
        self.assertTrue(self.until(lambda: "idle" in [m["what"] for m in self.lines("event")]))


class Characters(unittest.TestCase):
    def test_nine_files_complete_in_both_languages(self):
        known = player.characters()
        self.assertEqual(sorted(known), ["achiever", "cheat", "child", "control", "explorer", "fighter", "newcomer", "talker", "veteran"])
        for name, c in known.items():
            with self.subTest(name):
                self.assertEqual(c["id"], name)
                for key in ("kind", "name", "nick", "who", "knows", "does_not_know", "understands", "tongues", "says"):
                    self.assertEqual(set(c[key]), {"en", "vi"}, key)
                for language in ("en", "vi"):
                    one = player.character(name, language)
                    self.assertRegex(one["nick"], r"^\w{3,16}$")
                    self.assertTrue(isinstance(one["who"], str) and len(one["who"]) > 40)
                    self.assertEqual(one["speaks"], language)
                self.assertTrue(20 <= c["patience"] <= 100 and 0 < c["drain"] <= 0.3 and 30 <= c["reads"] <= 600 and 0 <= c["courage"] <= 1)
                self.assertEqual(set(c["likes"]) - {"violence"}, {"fight", "things", "windows", "wander", "talk", "commands", "goal", "greed"})
                for pattern in c["tastes"]:
                    re.compile(pattern)

    def test_nothing_in_a_character_speaks_of_tests_or_faults(self):
        for name, c in player.characters().items():
            text = json.dumps([c["who"], c["knows"], c["does_not_know"]], ensure_ascii=False).lower()
            for word in ("test", "bug", "fault", "report", "kiểm tra", "báo cáo", "lỗi hệ thống", "mckit"):
                self.assertNotIn(word, text, name)


if __name__ == "__main__":
    unittest.main()
