"""A mind without a language model: curious by numbers, free of charge, about a tenth of a second per decision.

It gets the same moments as every other mind and uses the same verbs, so it knows no more than a player. Every possible act gets a worth
from what this character likes, what is new, what a quest asks for and how often it was done; then dice decide, weighted by the worth.
Two evenings are never the same, and two characters do different things. It has no opinion and understands nothing: what is broken is
found by player_detect.py, what is confusing or ugly by a mind with words or a person.
"""
from __future__ import annotations

import math
import random
import re
from collections import Counter

from mckit_project import Stop
from player_body import SIDES, in_numbers, recorded, tally
from player_detect import CURRENCY, is_language

AWAY = re.compile(r"disconnect|\bquit\b|leave server|leave game|title screen|report|options|statistics|open to lan|advancements|thoát|rời|báo cáo|tùy chọn|màn hình chính", re.I)
BACK = re.compile(r"^(back|goodbye|bye|close|done|cancel|no|exit|quay lại|trở lại|đóng|tạm biệt|hủy|không|xong|zurück)\b", re.I)
CLAIM = re.compile(r"claim|reward|collect|free|gift|nhận|thưởng|quà|miễn phí", re.I)
SHOP = re.compile(r"shop|store|market|buy|merchant|trade|cửa hàng|tiệm|chợ|mua|bán", re.I)
WANTS = {
    "fight": re.compile(r"\b(defeat|kill|slay|hunt|beat|fight)\b|đánh bại|tiêu diệt|\bgiết\b|\bhạ\b", re.I),
    "buy": re.compile(r"\b(buy|purchase)\b|\bmua\b", re.I),
    "find": re.compile(r"\b(find|collect|search|gather|bring)\b|\btìm\b|thu thập|\bnhặt\b|\bmang\b", re.I),
    "talk": re.compile(r"\b(talk|speak|ask|visit|meet)\b|nói chuyện|\bgặp\b|\bhỏi\b", re.I),
    "go": re.compile(r"\b(go to|reach|explore|travel|climb)\b|khám phá|\bleo\b|đi tới|đi đến", re.I),
}
PRICE = re.compile(r"\d[\d.,]*\s*\D{0,8}")
COMMAND = re.compile(r"(?<![\w<./])/([a-z][\w.-]*(?::[\w.-]+)?(?: [a-z][\w.]*)?)")
LETTER = re.compile(r"(?:[Pp]ress|[Hh]it|[Bb]ấm|[Nn]hấn)(?: the| on)?(?: key| phím)? \[?([A-Z])\b")
LINK = re.compile(r"(?<!<--)\[ ?([^\]\[]{3,40}?) ?\]|([Cc]lick here|[Bb]ấm vào đây|[Nn]hấn vào đây|[Bb]ấm đây)")
TOUCH = re.compile(r"\b(touch|tap|click)\b|chạm vào|bấm vào|nhấn vào|nhấp vào", re.I)      # what a sign says that does something
SMALL = re.compile(r" (at|to|for|and|or|in|if|the|any|để|và|hoặc|khi)$")
AIR = 4                                                                 # acts under the open sky before the next menu tempts him again
VISIT = 40                                                              # seconds after which any menu gets dull; on a slow computer that is a handful of acts
USUAL = {"figure": 9.0, "player": 6.0, "touch": 6.0, "item": 6.0, "thing": 4.5, "words": 3.5, "animal": 3.0, "monster": 1.0, "block": 3.0}


class Wordless:
    def __init__(self, body, seed: int | None = None, by: str = "mind"):
        self.body, self.c, self.by = body, body.character, by
        self.seed = seed if seed is not None else random.randrange(1 << 30)
        self.dice = random.Random(self.seed)
        self.likes = {"fight": 0.7, "things": 1.0, "windows": 1.0, "wander": 1.0, "talk": 0.8, "commands": 0.6, "goal": 1.0, "greed": 0.2, **(self.c.get("likes") or {})}
        self.tried: Counter = Counter()                                 # how often each act was done
        self.dull: Counter = Counter()                                  # how often it brought nothing
        self.tired: dict[str, float] = {}                               # of one kind of act: variety is a need too
        self.offered: dict[str, str] = {}                               # what can be pressed somewhere -> its window
        self.leads: dict[str, str] = {}                                 # act -> the window it opened
        self.wishes: set[str] = set()
        self.invited: dict[str, tuple[str, dict]] = {}                  # what the texts of the place ask a player to do
        self.wants: dict[str, set[str]] = {}                            # kind of task -> words of the text that asks for it
        self.corners: dict[str, int] = {}                               # places he named, with the number of ways he did not take there
        self.met: set[str] = set()
        self.window = ""
        self.inside, self.entered, self.outside = 0, 0.0, AIR           # acts in the open window and since when; acts since the last one was closed
        self.bought: set[str] = set()                                   # one of each is enough: he once spent an evening buying the same flask
        self.count = 0
        self.last: dict = {}

    # ------------------------------------------------------------ what the texts say
    def read(self, moment: dict) -> None:
        """Nobody has to understand a text to try what it invites to: '/spawn', 'press G', '[ Open the menu ]', 'Defeat 3 zombies'."""
        window = moment.get("window") or {}
        chat = [e["words"] for e in moment["happened"] if e["what"] in ("chat", "spoken to", "title", "subtitle")]
        near = [t["words"] for t in moment.get("around", []) if t["what"] == "words"]
        cards = [" ".join([b["words"], *b.get("more", [])]) for b in window.get("buttons", []) if b.get("more")]
        for text in chat + near + window.get("reads", []) + cards + moment.get("hud", []):
            for command in COMMAND.findall(text):
                line = "/" + SMALL.sub("", command).rstrip(".")
                self.invited.setdefault(f"say {line}", ("say", {"words": line}))
            for letter in LETTER.findall(text):
                name = {"G": "menu", "E": "bag", "Q": "drop", "F": "swap"}.get(letter)
                if name:
                    self.invited.setdefault(f"key {name}", ("key", {"name": name}))
            for kind, words in WANTS.items():
                if words.search(text) and len(text) < 160 and not re.search(r"\b(done|finished|xong)\b", text, re.I):
                    self.wants.setdefault(kind, set()).update(w for w in re.findall(r"[^\W\d_]{4,}", text.casefold()))
        for text in chat:
            for found in LINK.findall(text):
                words = next(w for w in found if w)
                if not self._speaks(words):
                    continue
                if words.lower() == "click here" or not found[0]:
                    self.tried[f"link {words}"] = 0                     # a new reward is waiting
                self.invited[f"link {words}"] = ("press", {"words": words})

    def _speaks(self, button: str) -> bool:
        """Nobody chooses a language he cannot read. Every other button is fine."""
        return is_language(button) in ("", *(self.c.get("tongues") or [self.c.get("speaks", "en")]))

    def taste(self, text: str) -> float:
        return sum(v for word, v in (self.c.get("tastes") or {}).items() if re.search(word, text, re.I))

    def once_more(self, key: str) -> float:
        """Nothing happened: everybody tries that a second time before he believes it."""
        return 11.0 if self.dull[key] == 1 and self.tried[key] == 1 else 0.0

    def wanted(self, text: str) -> float:
        """How well something fits what a quest asks for."""
        words = set(re.findall(r"[^\W\d_]{4,}", text.casefold()))
        return self.likes["goal"] * min(2, sum(len(words & asked) for asked in self.wants.values()))

    # ------------------------------------------------------------ what could I do now, and what is it worth
    def options(self, m: dict) -> list[tuple[float, str, str, dict]]:
        """(worth, name of the act for the memory, verb, arguments)"""
        return self._in_window(m, m["window"]) if m.get("window") else self._outside(m)

    def _in_window(self, m: dict, w: dict) -> list[tuple]:
        like, out, title = self.likes, [], w["title"] or w["kind"]
        dull = max(0.0, self.inside - 2 - 4 * like["windows"], (self.body.clock.now() - self.entered - VISIT) / 5 if self.inside > 2 else 0)       # the map outside is waiting
        if w["kind"] == "death":                                        # its button is grey for a moment, and the reflexes press it
            return [(1.0, "wait", "wait", {"seconds": 1.0})]
        fresh = 0
        for b in w["buttons"]:
            words = b["words"]
            if b.get("grey") or AWAY.search(words) or not self._speaks(words):
                continue
            more = " ".join(b.get("more", []))
            key, priced = f"press {title} > {words}", self._priced(b)
            if priced and words.casefold() in self.bought:
                continue
            back = 4.0 if BACK.search(words) else 0.0
            if not back:
                self.offered.setdefault(key, title)
            behind = self._left(self.leads[key]) if key in self.leads and self.leads[key] != title else 0
            fresh += not back and (not self.tried[key] or behind > 0)
            worth = 6 * like["windows"] + self.taste(words) + 1.5 * self.wanted(words) + (5 * like["goal"] if CLAIM.search(f"{words} {more}") else 0) - max(1.6, 4 - 2 * like["greed"] * priced) * self.tried[key] - 3 * self.dull[key] - back + self.once_more(key)
            worth += (3 + 1.2 * min(4, behind)) * min(1.2, like["windows"]) if behind else 0      # behind it are things he never pressed
            if priced:
                worth += 2 * like["things"] + (3 * like["goal"] if "buy" in self.wants else 0)
            elif "buy" in self.wants and SHOP.search(words):
                worth += 3 * like["goal"]
            out.append((worth, key, "press", {"words": words}))
        for i in w["things"][:30]:
            key = f"press {title} > {i['words']}"
            if i["words"].casefold() in self.bought:
                continue
            self.offered.setdefault(key, title)
            fresh += not self.tried[key]
            out.append((5 * like["windows"] + self.taste(i["words"]) + self.wanted(i["words"]) - 4 * self.tried[key] - 3 * self.dull[key], key, "press", {"words": i["words"]}))
        for f in w["fields"]:
            key = f"write {title} > {f['words']}"
            text = self.dice.choice(self.c.get("writes") or ["hello", self.c.get("name", "me"), "123"])
            out.append((4 * like["windows"] - 4 * self.tried[key], key, "write", {"words": text, "field": f["words"] or None}))
        seen = self.tried[f"window {title}"]
        out.append((1.0 + min(3.0, 0.8 * seen) + (3.5 if not fresh else 0) + (2 if w["kind"] in ("bag", "pause", "other") else 0) + 1.5 * dull, "close", "key", {"name": "escape"}))
        return out

    def _outside(self, m: dict) -> list[tuple]:
        like, out, me, mood = self.likes, [], m["self"], m.get("mood", {})
        afraid = mood.get("fear", 0) / 100
        monsters = [t for t in m.get("around", []) if t["what"] == "monster"]
        for t in m.get("around", []):
            name = t["words"] or t.get("looks", "")
            key = f"{t['what']} {name or (me['place'], t['side'], t['steps'] // 3)}"
            worth, verb, far = USUAL.get(t["what"], 3.0), "use", t["steps"] / 8 + (1.5 if t["height"] != "same" else 0)
            if t["what"] == "monster":
                verb = "hit"
                worth = 9 * like["fight"] + (4 * like["goal"] if "fight" in self.wants else 0) - 9 * afraid * (1 - self.c.get("courage", 0.6))
                far, key = t["steps"] / 6, f"fight {name}"
            elif t["what"] in ("figure", "player"):
                worth = worth * (0.45 + 0.55 * like["talk"]) + (3 * like["goal"] if "talk" in self.wants else 0) + mood.get("company", 0) / 25 * like["talk"]
                verb = "hit" if self.dice.random() < like.get("violence", 0) else "use"
            else:                                                       # a chest or a lever is there for the hand; a floating thing is tried when standing beside it brought nothing
                verb = "use" if t["what"] == "touch" or t["what"] == "thing" and self.tried[key] else "walk"
                if t["what"] == "words" and TOUCH.search(name):         # "Touch here for the menu": a hand on it instead of a walk to it
                    verb, worth = "use", 7.0 * max(like["windows"], 0.7)
                worth = worth * like["things" if t["what"] in ("thing", "item", "touch") else "wander"] + (5 * like["goal"] if "find" in self.wants and t["what"] in ("thing", "item") else 0)
            again = 1.2 if t["what"] == "monster" else 4.5 - 2.2 * min(1.0, like["talk"] - 0.8) * (t["what"] == "figure")
            args = {"where": str(t["n"])} if verb == "walk" else {"thing": str(t["n"]), **({"seconds": 2.5} if verb == "hit" else {})}
            out.append((worth + self.taste(name) + self.wanted(name) - far - again * self.tried[key] - 3 * self.dull[key] + (self.once_more(key) if verb == "use" else 0), key, verb, args))
        if me.get("water"):                                             # nobody explores a harbour from below
            out.append((10 - 1.5 * self.tried["ashore"], "ashore", "walk", {"where": "ashore"}))
        else:
            self.tried["ashore"] = 0
        # -- where have I not been yet
        way, been = m.get("way"), m.get("been", {})
        for i, side in enumerate(SIDES):
            free = way.get(side, 0) if way else 9
            if free < 3:
                continue
            turn = (i * 45 + 180) % 360 - 180 + self.dice.choice((-15, 0, 0, 15))
            worth = 5.5 * like["wander"] * (1 - been.get(side, 0)) + (1.2 * like["goal"] if {"find", "fight", "go"} & set(self.wants) else 0) + min(free, 20) / 14 - abs(turn) / 120
            worth -= 2.5 * self.dull[f"way {me['place']} {side}"] + (6 * afraid if any(t["side"] == side for t in monsters) else 0)
            steps = min(self.dice.choice((6, 9, 14, 18)), free if m.get("ends", {}).get(side) in ("lava", "fire", "drop") else max(4, free))
            out.append((worth, "walk", "walk", {"where": f"right {turn}" if turn >= 0 else f"left {-turn}", "steps": steps}))
        if way and all(v < 3 for v in way.values()):                    # shut in: try the walls
            for turn in (0, 90, 180, -90, 45, -135):
                out.append((3 - 0.8 * self.tried[f"push {turn}"], f"push {turn}", "walk", {"where": f"right {turn}" if turn >= 0 else f"left {-turn}", "steps": 5}))
        fresh = sum(1 for side in SIDES if been.get(side, 1) < 0.34 and (not way or way.get(side, 0) >= 6))
        self._corner(m, fresh)
        for name, left in self.corners.items():                         # back to a place where a way was left out
            if name != me["place"]:
                out.append((1.8 * like["wander"] + 0.5 * left + (2.5 if not fresh else 0) - 2.2 * self.tried[f"back {name}"] - 2 * self.dull[f"back {name}"], f"back {name}", "walk", {"where": name}))
        # -- what somebody told him to try, and what this character always tries
        fresh_air = 3.0 * max(0, AIR - self.outside)                    # he has just come out of a window: first a look at the place
        for key, (verb, args) in self.invited.items():
            reward = key.startswith("link") and (CLAIM.search(key) or re.search(r"here|đây", key, re.I))
            out.append(((3 if is_language(key.removeprefix("link ")) else 7) * max(like["windows"], like["goal"] if reward else 0) - fresh_air - 5 * self.tried[key] - 3 * self.dull[key], key, verb, args))
        for line in self.c.get("commands") or []:
            out.append((3.5 * like["commands"] - 6 * self.tried[f"say {line}"], f"say {line}", "say", {"words": line}))
        lonely = mood.get("company", 0) / 100
        for line in self.c.get("says") or []:
            people = any(t["what"] in ("player", "figure") for t in m.get("around", []))
            out.append((5 * like["talk"] * (0.4 * people + lonely) - 5 * self.tried[f"say {line}"], f"say {line}", "say", {"words": line}))
        unseen = self._left()
        menu = "key menu"
        for key in [k for k in self.invited if self.tried[k] and not k.startswith("link")] or [menu]:
            verb, args = self.invited.get(key, ("key", {"name": "menu"}))
            out.append((min(7.0, 1.2 + 1.3 * unseen) * like["windows"] - fresh_air - (0.4 if unseen else 0.9) * self.tried[key] - 3 * self.dull[key], key, verb, args))
        out.append(((3.0 if self.last.get("bought") else 1.6) * like["things"] - 1.5 * self.tried["key bag"] + (4 if self.last.get("bought") else 0), "key bag", "key", {"name": "bag"}))
        if me["hand"]:
            out.append((3.2 * like["things"] - 4 * self.tried[f"try {me['hand']}"], f"try {me['hand']}", "use", {}))
            out.append((6 * like["greed"] - 5 * self.tried["drop"] - 1, "drop", "key", {"name": "drop"}))
        else:
            out.append((1.2 * like["things"] - 1.1 * self.tried["hold"], "hold", "key", {"name": str(1 + self.tried["hold"] % 4)}))
        out.append((5 * like["greed"] - 6 * self.tried["rejoin"] - 2, "rejoin", "key", {"name": "rejoin"}))
        out.append((0.4 + 1.4 * self.c.get("pause", 0.3) + self.dice.random(), "wait", "wait", {"seconds": 1.5 + self.c.get("pause", 0.3)}))
        out.append((0.5 + 0.6 * like["wander"] - 0.5 * self.tired.get("turn", 0), "turn", "turn", {"where": self.dice.choice(("left 70", "right 70", "back", "up 25"))}))
        return out

    def _left(self, window: str | None = None) -> int:
        """How much was offered (in this window, or anywhere) and never pressed."""
        return sum(1 for k, title in self.offered.items() if not self.tried[k] and window in (None, title))

    @staticmethod
    def _priced(thing: dict) -> bool:
        """A button with a price beside it, or an item in a chest whose lines name one."""
        return any(PRICE.fullmatch(x) for x in thing.get("more", [])) or any(re.search(r"\d", x) and (CURRENCY.search(x) or SHOP.search(x)) for x in thing.get("lore", []))

    def _wish(self, key: str, m: dict) -> None:
        """Says what he is after, once per thing: it stands in the record, and the end of the evening waits for it."""
        page = m.get("window") or {}
        goods = [b["words"] for b in [*page.get("buttons", []), *page.get("things", [])] if self._priced(b)]
        after = key.split(" > ", 1)[-1].removeprefix("fight ")
        kind = "fight" if key.startswith("fight") else "buy" if after in goods else ""
        cards = [" ".join([b["words"], *b.get("more", [])]) for b in page.get("buttons", []) if b.get("more") and b["words"] not in goods]
        text = next((r for r in ([] if goods else page.get("reads", [])) + cards if any(w.search(r) for w in WANTS.values()) and not re.search(r"\b(done|xong)\b", r)), "") if not kind else after if kind in self.wants else ""
        if text and text not in self.wishes:
            self.wishes.add(text)
            self.body.act("wish", {"words": text})

    def _corner(self, m: dict, fresh: int) -> None:
        """Gives a name to places worth coming back to: a figure, a sign, or a crossing with ways he did not take.
        Not while he strolls for another mind: those names would be told to somebody who never gave them."""
        me = m["self"]
        if self.by != "mind":
            return
        if me["place"]:
            if me["place"] in self.corners:
                self.corners[me["place"]] = fresh
            return
        near = next((t["words"] for t in m.get("around", []) if t["words"] and t["steps"] <= 5 and t["what"] in ("figure", "words")), "")
        if near and near not in self.met or fresh >= 3 and len(self.corners) < 14:
            name = near[:40] if near and near not in self.met else f"corner {len(self.corners) + 1}"
            self.met.add(near)
            self.corners[name] = fresh
            self.body.act("remember", {"name": name}, by=self.by)
            me["place"] = name

    # ------------------------------------------------------------ one decision
    def decide(self, m: dict, only: set[str] | None = None) -> tuple[float, str, str, dict]:
        self.read(m)
        found = [(v - self.tired.get(verb, 0), key, verb, args) for v, key, verb, args in self.options(m) if not only or verb in only]
        if not found:
            return 0.0, "wait", "wait", {"seconds": 1.0}
        heat = max(0.05, float(self.c.get("whim", 1.2)))
        top = max(v for v, *_ in found)
        return self.dice.choices(found, [math.exp(max(-40.0, (v - top) / heat)) for v, *_ in found])[0]

    def step(self, moment: dict | None = None, only: set[str] | None = None) -> dict:
        m = moment or self.body.perceive(eyes=self.count % 6 == 1)
        self.count += 1
        self.tired = {k: v * 0.8 for k, v in self.tired.items()}
        if "self" not in m and not m.get("window"):                     # he is not in the world: nothing can be decided, the body finds out why
            self.body.clock.sleep(1)
            return {"key": "wait", "worth": 0.0, "verb": "wait", "args": {}, "did": "", "changed": False, "stopped_by": "over" if self.body.over else "", "seconds": 1.0}
        w = m.get("window")
        if w:
            title = w["title"] or w["kind"]
            if title != self.window:
                self.tried[f"window {title}"] += 1
            self.window = title
            self.entered = self.entered if self.inside else self.body.clock.now()
            self.inside, self.outside = self.inside + 1, 0
        else:
            self.window = ""
            self.inside, self.outside = 0, self.outside + 1
        value, key, verb, args = self.decide(m, only)
        expect = {"press": "it does something", "use": "it answers", "hit": "I hit it", "say": "somebody answers"}.get(verb, "")
        if self.by == "mind":
            self._wish(key, m)
        r = self.body.act(verb, args, expect, by=self.by)
        self.tried[key] += 1
        after = self.body.now.get("window")
        if r["stopped_by"] == "window" and after:
            self.leads[key] = after
        if verb == "press" and self.by == "mind":
            self.last = {"bought": r["changed"] and any(b["words"] == args["words"] and self._priced(b) for b in [*(w or {}).get("buttons", []), *(w or {}).get("things", [])])}
            self.bought |= {args["words"].casefold()} if self.last["bought"] else set()
        if key.startswith("link") and not r["changed"]:                 # the line has left the chat
            self.invited.pop(key, None)
        if not r["changed"] or r["stopped_by"] == "blocked":
            self.dull[key if verb != "walk" or not key == "walk" else f"way {(m.get('self') or {}).get('place', '')} {self._side(args)}"] += 1
        if verb != "press":
            self.tired[verb] = self.tired.get(verb, 0) + (0.7 if verb == "walk" else 1.3) * (0.4 if verb == "hit" else 1)
        return {"key": key, "worth": round(value, 1), "verb": verb, "args": args, **r}

    @staticmethod
    def _side(args: dict) -> str:
        words = str(args.get("where", "")).split()
        turn = (float(words[1]) if len(words) > 1 and re.fullmatch(r"\d+(\.\d+)?", words[1]) else 0) * (-1 if words and words[0] == "left" else 1)
        return SIDES[int(((turn % 360) + 22.5) // 45) % 8]

    # ------------------------------------------------------------ an evening
    def play(self) -> dict:
        """Lives until the body ends the evening. Returns the same summary the other minds write."""
        body = self.body
        body.note("mind", name="wordless", seed=self.seed)
        pause = float(self.c.get("pause", 0.3))
        silent = 0
        while not body.over:
            try:
                m = body.perceive(eyes=self.count % 6 == 1)
                silent = 0
            except Stop as error:                                       # a game that stands still for a while is no reason to break off
                body.note("trouble", words=error.problem[:300])
                silent += 1
                if silent > 3:
                    raise
                body.clock.sleep(3)
                continue
            if m["over"]:
                break
            if m["enough"]:
                body.act("leave", {"why": body.words("enough")})
                break
            self.step(m)
            body.clock.sleep(pause * (0.6 + 0.8 * self.dice.random()))
        why = "bored" if body.needs.enough() and body.over == "left" else body.over
        return self.summary(why)

    def summary(self, why: str) -> dict:
        """The numbers come from the record, as those on the page of the owner do."""
        body = self.body
        left = sorted({k.split(" > ", 1)[1] for k in self.offered if not self.tried[k]})
        facts = {**tally(recorded(body.out)), "not_pressed": left[:20]}
        if body.language == "vi":
            numbers = in_numbers(facts, "vi")
            tale = f"(Người chơi thử không lời: chỉ đếm, không có ý kiến.) {numbers[:1].upper()}{numbers[1:]}" + (" Bạn ấy đứng mãi ở chỗ vừa vào, nên cả bản đồ chưa được xem." if facts["stayed"] else "")
        else:
            tale = f"(The player without words: he counts and has no opinion.) He {in_numbers(facts, 'en')}" + (" He never left the spot where he arrived, so nobody has looked at the map." if facts["stayed"] else "")
        return {"mind": "wordless", "seed": self.seed, "why": why, "tale": tale, "steps": body.steps, "seconds": round(body.clock.now()), **facts}


def stroller(body, seed: int | None = None):
    """The autopilot of another mind: walks and looks until something is worth a thought. It opens and presses nothing."""
    mind = Wordless(body, seed, by="stroll")

    def stroll(body, toward: str, seconds: float) -> str:
        until, first = body.clock.now() + seconds, True
        while body.clock.now() < until and not body.over:
            m = body.perceive()
            if m.get("window"):
                return "window"
            events = [e for e in m["happened"] if e["weight"] >= 2 and e["what"] not in ("alive",)]
            if events and not first:
                return {"hurt": "hurt", "enemy": "hurt", "title": "title", "spoken to": "spoken to", "opened": "window"}.get(events[-1]["what"], events[-1]["what"])
            if not first and any(t["what"] in ("figure", "player", "monster") and t["words"] and t["words"] not in mind.met for t in m.get("around", [])):
                mind.met |= {t["words"] for t in m["around"]}
                return "somebody"
            if toward:
                goal = next((t for t in m.get("around", []) if t["words"] and toward.casefold() in t["words"].casefold()), None)
                r = body.act("walk", {"where": str(goal["n"]) if goal else toward}, by="stroll") if goal or body.places.find(toward) else mind.step(m, {"walk", "turn"})
                if goal and r["stopped_by"] in ("arrived", ""):
                    return "arrived"
            else:
                if first:
                    mind.met |= {t["words"] for t in m.get("around", [])}
                mind.step(m, {"walk", "turn"})
            first = False
        return "over" if body.over else "time"
    return stroll
