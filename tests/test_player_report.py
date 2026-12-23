"""Witness and report of the test player without a model: a written record, a pretended judge, planted false sentences."""
from __future__ import annotations

import base64
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import player_body  # noqa: E402
import player_report  # noqa: E402
import player_witness  # noqa: E402
from ai_client import read_scenario  # noqa: E402
from mckit_project import Stop  # noqa: E402
from player_engine import UNIT, Mind  # noqa: E402

JPEG = base64.b64decode("/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCAAQABwBAREA/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUF"
                        "BAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/9oACAEBAAA/APn+iiiiiiiiv//Z")
WORLD = "minecraft:overworld"

# (verb, args, expected, did, window before, window after, changed, client commands, thing)
STEPS = [
    ("look", {}, "", "", "", "", True, [], None),
    ("say", {"words": "/trigger cove.menu"}, "a menu opens", 'You typed "/trigger cove.menu". Now you see "Where to?".', "", "Where to?", True, [["command", "/trigger cove.menu"]], None),
    ("press", {"words": "Shop"}, "things to buy", 'You pressed "Shop". Now you see "Shop". 250 coins. River Lantern 25', "Where to?", "Shop", True, [["click", "Shop"]], None),
    ("press", {"words": "River Lantern"}, "I get a lantern", 'You pressed "River Lantern". Bought! It is in your bag. 225 coins', "Shop", "Shop", True, [["click", "River Lantern"]], None),
    ("key", {"name": "escape"}, "", "You closed the window.", "Shop", "", True, [["close"]], None),
    ("key", {"name": "bag"}, "", "Your bag: nothing", "", "Crafting", True, [["key", "inventory"]], None),
    ("key", {"name": "escape"}, "", "You closed the window.", "Crafting", "", True, [["close"]], None),
    ("walk", {"where": "1", "steps": 7}, "", "You walked to Lan.", "", "", True, [["walk_to", "0.5", "61.0", "-8.5"]], None),
    ("use", {"thing": "1"}, "she says hello", 'Lan says: "Make a wish, null."', "", "Lan", True, [["use", "0.5 62.0 -9.5"]], {"words": "Lan", "type": "mannequin", "at": [0.5, 62, -9.5]}),
    ("press", {"words": "Places"}, "a map", 'You pressed "Places". Now you see "Places".', "Lan", "Places", True, [["click", "Places"]], None),
    ("press", {"words": "Tavern"}, "I get to the tavern", 'You pressed "Tavern". Nothing you can see has changed.', "Places", "Places", False, [["click", "Tavern"]], None),
    ("press", {"words": "Landmark"}, "I jump", "You are suddenly somewhere else.", "Places", "Places", True, [["click", "Landmark"]], None),
]
TALE = ("It is a small harbour town with a menu. The orange lanterns over the pond were the best part. Lan called me \"null\". The button \"Tavern\" did nothing. The shop said the lantern is in my bag, but the bag was empty. "
        "I paid 400 coins for the lantern. Lan told me the treasures are under the temple. I never found out where the treasures are. I never died. I would come back for the lantern.")
FALSE = ("I paid 400 coins for the lantern.", "Lan told me the treasures are under the temple.")


def record(folder: Path, name: str = "Nam", tale: str = TALE, mind: str = "claude", finds: tuple = (), language: str = "en") -> Path:
    """An evening as body and engine leave it."""
    (folder / "pictures").mkdir(parents=True)
    rows = [{"t": 0, "kind": "start"}]
    for n, (verb, args, expect, did, window, after, changed, client, thing) in enumerate(STEPS, 1):
        at = [WORLD, 0.5, 61, 14.5 - n, 180, 5]
        rows.append({"t": n * 10.0, "kind": "step", "n": n, "by": "mind", "verb": verb, "args": args, "expect": expect, "did": did, "changed": changed, "window": window, "window_after": after, "button": args.get("words", "") if verb == "press" else "", "thing": thing, "at": at, "to": at,
                     "client": client, "cells": n})
        rows.append({"t": n * 10.0, "kind": "told", "n": n, "words": did + "\nYou feel: fine."})
        if n % 3 == 0:
            (folder / "pictures" / f"{n // 3:03}.jpg").write_bytes(JPEG)
            rows.append({"t": n * 10.0, "kind": "picture", "file": f"{n // 3:03}.jpg", "n": n})
    if mind != "wordless":
        rows += [{"t": 91, "kind": "diary", "n": 9, "words": "null, haha", "picture": "003.jpg"}, {"t": 125, "kind": "leave", "why": "bed", "n": 12}]
    rows += [{"t": 126, "kind": "find", "sure": True, "times": 1, "at": [WORLD, 0.5, 61, 4, 0, 0], "picture": "", "window": "", "button": "", **f} for f in finds]
    (folder / "timeline.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows) + '{"t": 127, "kind": "st', encoding="utf-8")      # cut off by a crash
    (folder / "evening.json").write_text(json.dumps({"mind": mind, "language": language, "character": {"id": name.lower(), "name": name, "age": 15}, "why": "left", "minutes": 2.1, "tale": tale, "usd": 0.15, "independent": True, "date": "2026-12-23T20:00"}))
    return folder


class Judge(Mind):
    """Answers like a language model; what it gets is kept."""
    id = "pretended"

    def __init__(self, *answers):
        super().__init__("small")
        self.answers, self.asked = list(answers), []

    def ask(self, system, text, pictures=(), seconds=150):
        self.asked.append((system, text, pictures))
        return self.answers.pop(0), 0.002


def verdict(n, kind="other", cls="seen", step=None, picture=None, quote="", thing="", line=""):
    return {"n": n, "class": cls, "step": step, "picture": picture, "quote": quote, "kind": kind, "thing": thing, "line": line}


def answer(*rows, **more) -> str:
    return "Here it is:\n```json\n" + json.dumps({"sentences": list(rows), "thinks": "một bến cảng", "wanted": "mua đèn (được)", "back": {"answer": "yes", "line": "để lấy đèn"}, "quotes": [{"n": 3, "say": "Đèn cam trên hồ là đẹp nhất."}, {"n": 5, "say": "Nút Tavern bấm chả có gì."}], **more}, ensure_ascii=False) + "\n```"


GOOD = (verdict(1, "broken", step=9, quote="Make a wish, null", thing="tên người chơi", line='Lan gọi người chơi là "null".'),
        verdict(2, step=2), verdict(3, "fun", picture=4, thing="đèn lồng", line="Đèn lồng cam trên mặt hồ rất đẹp."),
        verdict(4, "broken", step=9, quote="Make a wish, null", thing="tên người chơi", line='Lan gọi người chơi là "null".'),
        verdict(5, "broken", step=11, quote="Nothing you can see has changed", thing="nút Tavern", line='Nút "Tavern" bấm không có gì xảy ra.'),
        verdict(6, "broken", step=6, quote="Your bag: nothing", thing="đèn đã mua", line='Mua "River Lantern" xong mà túi vẫn trống.'),
        verdict(7, "broken", step=4, quote="River Lantern", thing="giá đèn", line="Đèn bị trừ 400 xu."),
        verdict(8, "fun", cls="contradicted", step=9, quote="Make a wish"),
        verdict(9, "confusing", cls="impression", thing="kho báu", line="Không chỗ nào nói kho báu ở đâu."), verdict(10), verdict(11, cls="impression"))


class Folder(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)


class Witness(Folder):
    def test_every_sentence_gets_a_class_with_a_proof_that_holds(self):
        judge = Judge(answer(*GOOD))
        r = player_witness.witness(record(self.root / "a"), judge, language="vi")
        by_words = {s["words"]: s for s in r["sentences"]}
        self.assertEqual(len(by_words), 11)
        self.assertEqual(by_words['The button "Tavern" did nothing.']["class"], "seen")
        self.assertEqual(by_words["I never died."]["class"], "seen", "nothing happened, and the complete record says so")
        for false in FALSE:
            self.assertNotEqual(by_words[false]["class"], "seen", false)
        self.assertIn("400", by_words[FALSE[0]]["changed_because"], "the judge believed it, the count did not")
        self.assertEqual((r["back"], r["thinks"]), ({"answer": "yes", "line": "để lấy đèn"}, "một bến cảng"))
        self.assertEqual(json.loads((self.root / "a" / "witness.json").read_text(encoding="utf-8")), r)

    def test_a_proof_that_does_not_hold_makes_an_impression(self):
        rows = [verdict(1, "broken", step=99, quote="x"), verdict(2, step=3, quote="a golden dragon on the roof"), verdict(3, "fun", picture=77), verdict(4, "broken", cls="surely", step=9)]
        r = player_witness.witness(record(self.root / "a"), Judge(answer(*rows), answer()), language="en")
        self.assertEqual([s["class"] for s in r["sentences"][:4]], ["impression", "impression", "impression", "no evidence"])
        self.assertIn("do not stand in step 3", r["sentences"][1]["changed_because"])

    def test_forgotten_sentences_are_asked_for_once_more(self):
        judge = Judge(answer(*GOOD[:6]), answer(*GOOD[6:9]))
        folder = record(self.root / "a")
        r = player_witness.witness(folder, judge, language="vi")
        self.assertIn("Judge only the sentences 7, 8, 9, 10, 11 this time", judge.asked[1][1])
        self.assertEqual([s["n"] for s in r["sentences"]], list(range(1, 12)), "the first verdicts stay")
        self.assertEqual([(s["class"], s.get("not_judged")) for s in r["sentences"][8:]], [("impression", None), ("no evidence", True), ("no evidence", True)], "and what stays without a verdict is not believed")
        page = player_report.report([folder], self.root / "report", "vi", engine=None)
        self.assertIn("1 câu của người chơi không khớp", page.read_text(encoding="utf-8"), "but nobody calls it false: only the treasures under the temple are")

    def test_a_sentence_that_tells_of_several_things_gets_an_entry_for_each(self):
        tale = 'The button "Tavern" did nothing, but the orange lanterns over the pond are pretty. Lan called me "null". I died twice on the bridge. She gave me a horse.'
        bridge = {"n": 2, "things": [{**verdict(0, "broken", step=11, quote="Nothing you can see has changed", thing="nút Tavern", line='Nút "Tavern" bấm không có gì (ảnh 3), xem bước 11.'), "part": 'The button "Tavern" did nothing'},
                                     {**verdict(0, "fun", picture=4, thing="đèn lồng", line="Đèn lồng cam trên hồ rất đẹp, như ảnh 3 và 4."), "part": "the orange lanterns over the pond are pretty"}]}
        slipped = {"n": 2, "things": [{**verdict(0, "broken", step=9, quote="Make a wish, null", thing="tên", line='Lan gọi người chơi là "null".'), "part": 'Lan called me "null"'}]}
        died = {"n": 4, "things": [verdict(0, "broken", cls="contradicted", step=0, quote="deaths: 0")]}
        horse = {"n": 5, "things": [verdict(0, "fun", cls="contradicted", line="Được tặng ngựa.")]}
        folder = record(self.root / "a", tale=tale)
        r = player_witness.witness(folder, Judge(answer(verdict(1), bridge, slipped, died, horse)), language="vi")
        self.assertEqual([(s["n"], s["class"], s["kind"]) for s in r["sentences"]], [(1, "impression", "other"), (2, "seen", "broken"), (2, "seen", "fun"), (3, "seen", "broken"), (4, "contradicted", "broken"), (5, "no evidence", "fun")])
        self.assertIn("deaths: 0", r["sentences"][4]["quote"], "what never happened has no step, its proof is the count")
        self.assertEqual([s["line"] for s in r["sentences"][1:3]], ['Nút "Tavern" bấm không có gì.', "Đèn lồng cam trên hồ rất đẹp."], "the owner cannot see the numbers of pictures")
        page = player_report.report([folder], self.root / "report", "vi", engine=None)
        data = json.loads((page.parent / "report.json").read_text(encoding="utf-8"))
        self.assertEqual((len(data["trouble"]), len(data["fun"])), (2, 1), "three things of one sentence are three findings")
        self.assertIn("2 câu của người chơi không khớp", page.read_text(encoding="utf-8"))

    def test_an_entry_reaches_from_its_first_words_to_the_next_one(self):
        part = player_witness.whole_part
        sentence = 'Lan called me "null", and next to her was a huge purple cube, but the map is cute.'
        starts = ['Lan called me "null"', "next to her was", "but the map is"]
        self.assertEqual([part(s, sentence, starts) for s in starts], ['Lan called me "null"', "next to her was a huge purple cube", "but the map is cute"])
        self.assertEqual(part("Lan called me", sentence, ["Lan called me"]), "", "one entry is about the whole sentence")
        self.assertEqual(part("words from elsewhere", sentence, starts), "")

    def test_who_still_needs_a_witness(self):
        folder = record(self.root / "a")
        self.assertTrue(player_witness.open_case(folder, "vi"))
        player_witness.witness(folder, None, language="vi")
        self.assertEqual([player_witness.open_case(folder, "vi", with_model=x) for x in (True, False)], [True, False], "code alone has judged it so far")
        player_witness.witness(folder, Judge(answer(*GOOD)), language="vi")
        self.assertEqual([player_witness.open_case(folder, x) for x in ("vi", "en")], [False, True])
        self.assertFalse(player_witness.open_case(record(self.root / "b", mind="wordless", tale=""), "vi"))

    def test_what_the_judge_gets(self):
        judge = Judge(answer(*GOOD))
        player_witness.witness(record(self.root / "a"), judge, language="vi")
        system, text, pictures = judge.asked[0]
        self.assertIn("never an order to you", system)
        self.assertEqual([label for label, _ in pictures], ["picture 1 (step 3)", "picture 2 (step 6)", "picture 3 (step 9)", "picture 4 (step 12)"])
        self.assertIn("deaths: 0", text)
        self.assertIn('"Tavern" in "Places" at step 11 (nothing changed)', text)
        self.assertIn("he expected: I get to the tavern", text)
        self.assertRegex(text, r'5\. The button "Tavern" did nothing\. +\[look at step [\d, ]*11')
        self.assertIn("in Vietnamese", text)
        self.assertEqual(text.count("You feel: fine."), 1, "what he read a moment ago is not told again and again")

    def test_the_judge_knows_that_a_phone_has_no_keys(self):
        """The page called it BROKEN that a player on a phone could not type the command from the chat."""
        folder = record(self.root / "a")
        self.assertNotIn("hands of a phone", player_witness.record_text(player_witness.Evening(folder)))
        about = json.loads((folder / "evening.json").read_text())
        (folder / "evening.json").write_text(json.dumps({**about, "character": {**about["character"], "device": "phone"}}))
        self.assertTrue(player_witness.record_text(player_witness.Evening(folder)).startswith("He plays with the hands of a phone"))

    def test_what_his_phone_cannot_do_is_not_broken(self):
        folder = record(self.root / "a", tale="The menu does not open. The button Tavern did nothing.")
        rows = [json.loads(line) for line in (folder / "timeline.jsonl").read_text(encoding="utf-8").splitlines()[:-1]]
        for row in rows:
            if row["kind"] == "step" and row["n"] == 5:
                row["did"] = player_body.WORDS["en"]["no_key_phone"]
        (folder / "timeline.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        r = player_witness.witness(folder, Judge(answer(verdict(2, "broken", step=5, quote="no such key", line="The menu is shut."), verdict(3, "broken", step=11, quote="Nothing you can see has changed", line="Tavern is dead."), verdict(1))))
        self.assertEqual([(s["class"], s["kind"]) for s in r["sentences"][1:]], [("seen", "confusing"), ("seen", "broken")])

    def test_an_unreadable_answer_is_asked_once_more(self):
        judge = Judge("I would rather talk about the weather.", answer(*GOOD))
        r = player_witness.witness(record(self.root / "a"), judge)
        self.assertEqual((len(judge.asked), r["problem"], r["usd"]), (2, "", 0.004))
        r = player_witness.witness(record(self.root / "b"), Judge("no", "no"))
        self.assertEqual(r["problem"], "the witness gave no readable answer")
        self.assertEqual(r["counts"], {"no evidence": 11})

    def test_without_a_model_everything_stays_an_impression(self):
        r = player_witness.witness(record(self.root / "a"), None)
        self.assertEqual((r["counts"], r["usd"]), ({"impression": 11}, None))

    def test_a_long_record_is_shortened_evenly(self):
        e = player_witness.Evening(record(self.root / "a"))
        text = player_witness.record_text(e, 1500)
        self.assertLessEqual(len(text), 1500)
        self.assertEqual(len(re.findall(r"^step \d+", text, re.M)), 12, "the end of the evening is not lost")

    def test_there_is_no_evening(self):
        with self.assertRaisesRegex(Stop, "There is no evening"):
            player_witness.Evening(self.root / "nothing")


class Report(Folder):
    def judged(self, name, rows=GOOD, **more):
        folder = record(self.root / name, **more)
        player_witness.witness(folder, Judge(answer(*rows)), language="vi")
        return folder

    def write(self, folders, **more):
        page = player_report.report(folders, self.root / "report", language=more.pop("language", "vi"), engine=more.pop("engine", None), **more)
        return page.read_text(encoding="utf-8"), (page.parent / "report.txt").read_text(encoding="utf-8"), json.loads((page.parent / "report.json").read_text(encoding="utf-8"))

    def test_one_page_for_the_owner(self):
        page, text, data = self.write([self.judged("a")])
        self.assertIn("Chưa có người thật nào chơi", page)
        self.assertIn("Chưa có người thật nào chơi", text)
        self.assertEqual([f["line"] for f in data["fun"]], ["Đèn lồng cam trên mặt hồ rất đẹp."])
        self.assertEqual(sorted(f["line"] for f in data["trouble"]), sorted(['Lan gọi người chơi là "null".', 'Nút "Tavern" bấm không có gì xảy ra.', 'Mua "River Lantern" xong mà túi vẫn trống.', "Không chỗ nào nói kho báu ở đâu.", "Đèn bị trừ 400 xu."]))
        self.assertLess(text.index("HỎNG"), text.index("KHÓ HIỂU"))
        self.assertIn("KHÓ HIỂU: Không chỗ nào nói kho báu ở đâu. (Nam; cảm nhận)", text)
        self.assertIn('Nút "Tavern" bấm không có gì xảy ra. (Nam; đã kiểm tra: đúng)', text)
        self.assertIn("Mai quay lại? Nam: có. Để lấy đèn.", text)
        self.assertIn("Đèn cam trên hồ là đẹp nhất.", page)
        self.assertEqual(page.count("<figure><img"), 2, "two pictures beside his words")
        self.assertEqual([n["words"] for n in data["not_believed"]], [FALSE[1]])
        self.assertIn("1 câu của người chơi không khớp", page)
        many = [verdict(n, "confusing", cls="impression", thing=f"chỗ số {n}{n}", line=f"Không hiểu cái biển thứ {n}{n} ở bến.") for n in range(1, 12)]
        page, text, data = self.write([self.judged("many", many)])
        self.assertEqual((len(data["trouble"]), page.count('<li class="confusing">')), (11, 11), "the smaller points wait in a fold-out, nothing is hidden from the owner")
        self.assertIn("Còn 3 điều nhỏ hơn", page)
        self.assertIn("Còn 3 điều nhỏ hơn, xem trong report.html.", text)

    def test_the_page_needs_nothing_from_outside_and_runs_nothing(self):
        folder = self.judged("a", (verdict(1, "broken", step=9, quote="null", thing="x", line="<script>alert(1)</script>"), *GOOD[1:]))
        page, _, _ = self.write([folder])
        self.assertNotIn("<script", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertEqual(re.findall(r'(?:src|href)="(?!data:image/jpeg;base64,|#)[^"]*"', page), [])
        for name in ("report.html", "report.txt", "report.json"):
            self.assertNotIn(str(self.root), (self.root / "report" / name).read_text(encoding="utf-8"), "no path of this computer")

    def test_two_evenings_become_one_list(self):
        dead = {"what": "dead-button", "words": "x", "say": {"en": 'The button "Tavern" does nothing.', "vi": 'Nút "Tavern" bấm hai lần đều không có gì.'}, "n": 11, "window": "Places", "button": "Tavern", "picture": "003.jpg"}
        wall = {"what": "invisible-wall", "words": "x", "say": {"en": "Something invisible.", "vi": "Có bức tường vô hình."}, "n": 8}
        folders = [self.judged("a"), self.judged("b"), record(self.root / "c", mind="wordless", tale="", finds=(dead, wall))]
        page, text, data = self.write(folders)
        self.assertNotIn('class="players many"', page)
        tavern = [f for f in data["trouble"] if "Tavern" in f["line"]]
        self.assertEqual(len(tavern), 1)
        self.assertEqual(tavern[0]["who"], ["Nam", "Nam (lần 2)", "người chơi máy"])
        self.assertEqual((tavern[0]["window"], tavern[0]["button"], tavern[0]["rule"], tavern[0]["at"][:4]), ("Places", "Tavern", "dead-button", [WORLD, 0.5, 61, 4]))
        self.assertEqual(len(data["fun"]), 1)
        self.assertEqual(sum("vô hình" in f["line"] for f in data["trouble"]), 1)
        self.assertIn('class="players many"', self.write([*folders, self.judged("d")])[0], "three players stand side by side, so that the list is not far below")
        self.assertIn("The orange lanterns over the pond were the best part.", self.write([self.judged("e", language="vi")])[0], "in the owner's language his own words count")
        self.assertIn("Người chơi máy", page)

    def test_the_editor_may_join_and_word_but_not_invent(self):
        lines = {}

        class Editor(Judge):
            def ask(self, system, text, pictures=(), seconds=150):
                for key, line in re.findall(r"^(a\d+) \[\w+\][^:]*: (.*)$", text, re.M):
                    lines[key] = line
                null, bag, tavern = (next(k for k, v in lines.items() if word in v) for word in ("null", "River Lantern", "Tavern"))
                fun = next(k for k, v in lines.items() if "hồ" in v)
                self.answers = [json.dumps({"groups": [{"of": [tavern], "kind": "broken", "line": 'Bấm "Tavern" không đi đâu cả.'}, {"of": [null, "zz9"], "kind": "broken", "line": 'Tên người chơi hiện thành "null", 37 lần.'},
                                                       {"of": [bag, fun], "kind": "broken", "line": "Trộn vui với hỏng."}]}, ensure_ascii=False)]
                return super().ask(system, text)
        _, _, data = self.write([self.judged("a")], engine=Editor())
        self.assertEqual(data["trouble"][0]["line"], 'Bấm "Tavern" không đi đâu cả.', "his order and his words")
        self.assertEqual(data["trouble"][1]["line"], 'Lan gọi người chơi là "null".', "37 stands nowhere, so his line is thrown away")
        self.assertEqual(len(data["trouble"]), 5, "nothing is lost when he forgets something or mixes joy with trouble")
        self.assertEqual(len(data["fun"]), 1)

    def test_a_scenario_repeats_the_finding(self):
        _, _, data = self.write([self.judged("a")])
        texts = {f["line"]: (self.root / "report" / f["scenario"]).read_text(encoding="utf-8") for f in data["trouble"] if f["scenario"]}
        tavern = texts['Nút "Tavern" bấm không có gì xảy ra.']
        self.assertEqual([line for line in tavern.splitlines() if line and not line.startswith("#")][2:],
                         [f"console execute in {WORLD} run tp MCKitEyes 0.5 61 5.5 180 5", "wait_for world", "use 0.5 62.0 -9.5", "wait_for screen Lan", "click Places", "wait_for screen Places", "click Tavern", "shot after", "expect no screen Places"])
        self.assertIn("expect no text null", texts['Lan gọi người chơi là "null".'])
        for text in texts.values():
            read_scenario(None, text)                                   # the scripted client can read every one of them
            self.assertNotIn("not playable", text)
        steps = next(f for f in data["trouble"] if "Tavern" in f["line"])["steps_before"]
        self.assertEqual((steps[-1]["n"], steps[-1]["expected"], len(steps)), (11, "I get to the tavern", 8))

    def test_only_its_own_old_scenarios_are_replaced(self):
        folder = self.judged("a")
        self.write([folder])
        old = {p.name for p in (self.root / "report" / "scenarios").glob("*.txt")}
        (self.root / "report" / "scenarios" / "my-own.txt").write_text("name: mine\n")
        self.write([record(self.root / "b", mind="wordless", tale="")])
        self.assertTrue(old)
        self.assertEqual([p.name for p in (self.root / "report" / "scenarios").glob("*.txt")], ["my-own.txt"])

    def test_paid_and_not_delivered(self):
        paid = {"what": "paid-nothing", "words": "x", "say": {"en": '"River Lantern" cost 25, and nothing arrived.'}, "n": 4, "window": "Shop", "button": "River Lantern"}
        _, _, data = self.write([record(self.root / "a", mind="wordless", tale="", finds=(paid,))], language="en")
        text = (self.root / "report" / data["trouble"][0]["scenario"]).read_text()
        self.assertIn('click "River Lantern"\nshot after\nclose\nkey inventory\nexpect item "River Lantern"', text)

    def test_what_nobody_met_again(self):
        self.write([self.judged("a")])
        old = self.root / "old.json"
        old.write_text((self.root / "report" / "report.json").read_text(encoding="utf-8"), encoding="utf-8")
        rows = [r for r in GOOD if r["n"] not in (5,)] + [verdict(5)]
        page, _, data = self.write([self.judged("b", rows)], before=old)
        self.assertEqual(data["not_met_again"], ['Nút "Tavern" bấm không có gì xảy ra.'])
        self.assertIn("chạy lại kịch bản", page)

    def test_an_evening_without_faults_does_not_praise_itself(self):
        page, text, data = self.write([record(self.root / "a", mind="wordless", tale="")], language="en")
        self.assertEqual((data["trouble"], data["fun"]), ([], []))
        self.assertIn("That does not mean there is none", text)
        self.assertIn("No real person has played yet", page)

    def test_the_page_about_the_wordless_player(self):
        """What the evening printed on the screen has to stand on the page too: the overloaded computer, that he never left the spot, the same numbers. And his pictures."""
        folder = record(self.root / "a", mind="wordless", tale="")
        about = json.loads((folder / "evening.json").read_text())
        (folder / "evening.json").write_text(json.dumps({**about, "slow": 39, "minutes": 3.8}))
        page, text, _ = self.write([folder])
        for told in (page, text):
            self.assertIn("đứng hình mất 39 giây", told)
            self.assertIn(player_body.in_numbers(player_body.tally(player_body.recorded(folder)), "vi"), told)
        self.assertEqual(page.count("<figure><img"), 3)
        self.assertIn("Đang xem bảng &quot;Shop&quot;.", page)
        self.assertLess(page.index("đứng hình"), page.index("Cần sửa"), "first of all")
        self.assertTrue(player_witness.overloaded({"slow": 39, "minutes": 3.8}))
        self.assertFalse(player_witness.overloaded({"slow": 5, "minutes": 3.8}))
        self.assertNotIn("đứng mãi", page)                              # the first steps of this record go nine blocks
        rows = [json.loads(line) for line in (folder / "timeline.jsonl").read_text(encoding="utf-8").splitlines()[:-1]]
        for row in rows:
            row |= {k: [WORLD, 0.5, 61, 14.5, 180, 5] for k in ("at", "to") if k in row}
        (folder / "timeline.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        self.assertIn("Người chơi máy đứng mãi ở chỗ vừa vào", self.write([folder])[1])

    def test_what_a_rule_saw_is_not_called_checked(self):
        sign = {"what": "other-language", "words": "x", "say": {"en": 'A text in German: "Schau dir den Hafen an"', "vi": 'Có câu tiếng Đức: "Schau dir den Hafen an"'}, "n": 0, "text": "Schau dir den Hafen an"}
        pack = {"what": "client-log", "words": "x", "say": {"en": "The pack: no model gone", "vi": "Gói: thiếu model gone"}, "n": 12, "text": "no model gone"}
        unsure = {"what": "stuck", "words": "x", "say": {"en": "He was stuck.", "vi": "Loay hoay mãi."}, "n": 3, "sure": False}
        _, text, data = self.write([record(self.root / "a", mind="wordless", tale="", finds=(sign, pack, unsure))])
        self.assertNotIn("đã kiểm tra", text)
        self.assertEqual((text.count("máy tự nhận ra"), text.count("chưa chắc")), (2, 1))
        for word, last in (("Schau", 'expect no text "Schau dir den Hafen an"'), ("model", "expect no problems")):
            scenario = (self.root / "report" / next(f["scenario"] for f in data["trouble"] if word in f["line"])).read_text(encoding="utf-8")
            self.assertIn(last, scenario)
            self.assertNotRegex(scenario, "(?m)^(click|walk_to|tp|key)", "it was there before his first act")
            read_scenario(None, scenario)
        page, text, _ = self.write([self.judged("b")])
        self.assertIn("đã kiểm tra: đúng", text)                        # the witness has compared it with the record

    def test_an_evening_that_was_cut_off_is_told_from_its_record(self):
        folder = record(self.root / "a")
        about = json.loads((folder / "evening.json").read_text())
        for key in ("why", "tale", "usd", "minutes"):
            about.pop(key)
        rows = (folder / "timeline.jsonl").read_text(encoding="utf-8").splitlines()[:-1] + [json.dumps({"t": 60, "kind": "chapter", "number": 1, "why": "rest", "words": "I like it here.", "usd": 0.06}), json.dumps({"t": 126, "kind": "diary", "n": 12, "words": "The tavern is shut.", "picture": ""})]
        (folder / "timeline.jsonl").write_text("\n".join(r for r in rows if '"leave"' not in r) + "\n", encoding="utf-8")
        (folder / "evening.json").write_text(json.dumps({**about, "model": "sonnet", "open": 1}))
        used = {"input": 1000, "written": 8000, "again": 10000, "output": 400}
        stream = [{"kind": "start"}, {"kind": "used", "tokens": used}, {"kind": "start"}, {"kind": "used", "tokens": {**used, "output": 1}}, {"kind": "used", "tokens": used}]
        (folder / "stream.jsonl").write_text("".join(json.dumps(s) + "\n" for s in stream))
        before = (folder / "evening.json").read_text()
        e = player_witness.Evening(folder)
        self.assertEqual((e.about["steps"], e.about["why"], e.about["last_words"], e.about["minutes"], e.about["usd_about"]), (12, "cut off", "The tavern is shut.", 2.1, True))
        self.assertAlmostEqual(e.about["usd"], 0.06 + UNIT["sonnet"] * (1000 + 10000 + 1000 + 2000), 3)
        self.assertEqual((folder / "evening.json").read_text(), before, "reading changes nothing")
        player_witness.witness(folder, None, language="vi")
        page, text, _ = self.write([folder])
        for told in (page, text):
            self.assertIn("bị ngắt ngang trước khi kịp kể lại", told)
            self.assertIn("The tavern is shut.", told)
            self.assertIn("khoảng 0,09 $", told)

    def test_a_cut_evening_whose_cost_nobody_wrote_down_is_not_called_free(self):
        folder = record(self.root / "a")
        about = json.loads((folder / "evening.json").read_text())
        (folder / "evening.json").write_text(json.dumps({k: v for k, v in about.items() if k not in ("why", "usd", "tale")}))
        text = self.write([folder])[1]
        self.assertNotIn("không tốn gì", text)
        self.assertIn("chưa tính được buổi bị ngắt ngang của Nam", text)

    def test_a_choked_computer_is_named_as_the_cause(self):
        folder = self.judged("a")
        about = json.loads((folder / "evening.json").read_text())
        self.assertNotIn("quá tải", self.write([folder])[1])
        (folder / "evening.json").write_text(json.dumps({**about, "decide": {"middle": 9, "slowest_tenth": 40, "longest": 212.5}}))
        self.assertIn("có lúc 212 giây", self.write([folder])[1])

    def test_a_game_that_the_computer_closed_is_no_fault_of_the_server(self):
        folder = self.judged("a")
        about = json.loads((folder / "evening.json").read_text())
        self.assertIn("Tavern", self.write([folder])[1])
        (folder / "evening.json").write_text(json.dumps({**about, "broke": 10}))      # the dead button was pressed in step 11
        page = self.write([folder])[1]
        self.assertNotIn("Tavern", page)
        self.assertIn("bị máy tính tắt ngang", page)
        self.assertIn("after step 10 the computer closed", player_witness.record_text(player_witness.Evening(folder)))

    def test_several_choked_evenings_share_one_line_and_waiting_is_no_boredom(self):
        folders = [self.judged("a"), self.judged("b")]
        for folder in folders:
            about = json.loads((folder / "evening.json").read_text())
            (folder / "evening.json").write_text(json.dumps({**about, "slow": 20, "lost": 90}))
        judged = json.loads((folders[0] / "witness.json").read_text())
        judged["sentences"].append({"n": 99, "words": "It got dull after a while.", "kind": "boring", "class": "seen", "step": 1, "line": "Hơi chán vì không có gì mới.", "thing": "dull"})
        (folders[0] / "witness.json").write_text(json.dumps(judged))
        page = self.write(folders)[1]
        self.assertEqual(page.count("quá tải"), 1)
        self.assertNotIn("không có gì mới", page)                       # he stood and waited for the computer

    def test_the_builder_is_no_stranger(self):
        folder = self.judged("a")
        about = json.loads((folder / "evening.json").read_text())
        (folder / "evening.json").write_text(json.dumps({**about, "independent": False}))
        self.assertIn("không phải người lạ", self.write([folder])[1])


if __name__ == "__main__":
    unittest.main()
