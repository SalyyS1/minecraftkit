"""The body of a test player: what one person at the screen can notice and do, and nothing more. The mind behind it can be exchanged.

    body = Body(game, character, out, minutes=6)     game: an adapter such as player_minecraft.MinecraftGame
    body.start()                                     reflexes run from now on, also while the mind thinks
    moment  = body.perceive(eyes=False)              what he notices: happened, window, around, way, self, hud, feeling, picture
    outcome = body.act("press", {"words": "Shop"}, "a list of things to buy")      did, changed, stopped_by, seconds
    body.tell(moment, outcome)                       the same in plain words of the player's language
    body.stop("why"); body.news; body.over; body.close()

The body knows places, ids, files and errors and tells none of them. A player hears of nothing behind a wall, reads as far as his character
reads, and learns no name that is not written somewhere. What must not be left to a mind is counted here: reflexes, feelings
(player_needs.py), the time of the evening, and the record in timeline.jsonl. player_detect.py watches everything that passes through.
Nothing in this file knows Minecraft; class Game says what an adapter has to answer.
"""
from __future__ import annotations

import contextlib
import json
import math
import queue
import re
import threading
import time
from collections import deque
from pathlib import Path

from mckit_project import Stop
from player_detect import Detectors, language_of
from player_needs import Needs

SIDES = ("ahead", "ahead to the right", "to the right", "behind to the right", "behind you", "behind to the left", "to the left", "ahead to the left")
VERBS = ("look", "walk", "turn", "use", "hit", "press", "write", "say", "key", "wait", "stroll", "remember")
OWN_WORDS = ("wish", "diary", "leave")                                  # of the mind; they cost no time in the game
KEYS = ("menu", "bag", "escape", "jump", "sneak", "drop", "swap", "players", *"123456789")            # and "rejoin": leaves the server and comes back at once
LONGEST_LINE = 200                                                      # letters in one line of the chat
DONE = re.compile(r"\b(quest|mission|task|challenge)\b.{0,40}\b(finished|completed?|done)\b|\b(level up|you (?:have )?won|victory|well done|congratulations|achievement)\b|(nhiệm vụ|thử thách).{0,40}(hoàn thành|xong)|\bhoàn thành\b|chiến thắng|lên cấp|chúc mừng", re.I)
ASHORE = re.compile(r"(?i)\s*(?:to |the |back )*(?:ashore|shore|out of the water|land|(?:vào |lên |tới )?bờ)\s*")
LONG_THOUGHT = 12                                                       # seconds a thought may take before it is the computer that is slow
THROWN = 12                                                             # seconds outside of the world after which nobody believes in a slow gate any more
BACK_IN = 90                                                            # seconds a player gives his own coming back; on a slow computer it takes half a minute
HOLD = {"hurt": 3, "died": 3, "fell out": 3, "gone": 3, "moved": 3, "opened": 2, "title": 2, "spoken to": 2, "enemy": 2}

EN = {
    "since": "Since your last move:", "window": 'A window is open: "{title}".', "untitled": "A window without a title is open.", "death_screen": "You died. This is the death screen.",
    "reads": "You read: {list}", "buttons": "You can press: {list}", "grey": "(grey, cannot be pressed)", "field": 'a field to write in: "{words}"', "in_it": "Things in it: {list}", "bag": "Your bag: {list}", "empty": "nothing",
    "self": "You have {hearts} of {of} hearts. In your hand: {hand}.", "named": 'You are at "{name}".', "known": "You have been here before.", "fresh": "You have never been here before.", "steps": "{n} steps",
    "above": " (high above you)", "below": " (below you)", "way": "Free way: {list}.", "unseen": "You have not been there yet: {list}.", "hud": "On the screen all the time: {list}", "feeling": "You feel: {list}.",
    "soon": "It is getting late, you have to stop in about a minute.", "now": "Your time is up. Finish what you are doing, a few more moves, then you have to go.", "over": "The evening is over, you have stopped playing.",
    "enough": "You have had enough of this place.", "special": "Nothing special.", "cut": "... (long text, you stopped reading)", "foreign": "... (you do not understand this language)",
    "feel_afraid": "afraid, you want to get away from here", "feel_uneasy": "uneasy", "feel_annoyed": "annoyed, things keep not working", "feel_bored": "bored, nothing new for {seconds} seconds", "feel_proud": "proud of yourself",
    "feel_unheard": "nobody answers you", "feel_lonely": "alone, you would like to meet somebody", "feel_leaving": "you want to do something else with your evening", "feel_fading": "your interest is fading", "feel_fine": "fine", "feel_keen": "keen",
    "hurt": "Ouch! You lost {n} hearts.", "hurt_one": "Ouch! You lost a heart.", "hurt_by": "Ouch! {who} hits you, you lost {n} hearts.", "healed": "You feel healthy again.", "chat": 'The chat says: "{text}"', "title": 'Big letters appear: "{text}"',
    "subtitle": 'Letters appear: "{text}"', "line": 'A line above the bar says: "{text}"', "sound": "You hear: {text}", "spoke": '{who} says: "{text}"', "moved": "You are suddenly somewhere else.",
    "moved_window": "You are suddenly somewhere else. You notice it although the window is still open.", "falling": "You are falling, and there is no ground below you!", "died": "You died.", "died_of": 'You died: "{text}"',
    "scare": "You remember what happened to you here.",
    "end_water": "then water", "end_lava": "then lava", "end_fire": "then fire", "end_drop": "then it goes down deep", "end_door": "then a door",
    "alive": "You pressed the button to come back. You are alive again.", "gone": "You are not in the game any more.", "water": "You are in the water.", "swim": "Your head is under water. You swim up without thinking.",
    "closed": "The game program of the player was closed by the computer. That has nothing to do with the place.", "is_open": "It is open now.", "is_shut": "It is closed now.", "ashore": "You are out of the water again.", "still_wet": "You swim and look for a way out of the water, and find none yet.", "dry": "You are not in the water.",
    "enemy": "{who} comes toward you!", "flee": "You run away from {who} without thinking.", "strike": "You hit back at {who} without thinking.", "opened": 'A window opened by itself: "{title}".', "shut": "The window closed by itself.",
    "shut_pain": "You closed the window without thinking, because something hurts you.", "got": "You got {what}.", "idle": "While you were thinking you looked around a little.",
    "pressed": 'You pressed "{words}".', "same": "Nothing you can see has changed.", "closed": "The window closed.", "inside": "Something in the window changed.", "new_window": 'Now you see "{title}".', "no_button": 'There is no "{words}" to press.',
    "is_grey": '"{words}" is grey and cannot be pressed.', "no_window": "No window is open, there is nothing to press.", "close_first": "A window is open. Close it first.", "walked": "You walked {steps} steps {side}.", "walked_to": "You walked to {what}.",
    "on_way": "On the way to {what}: {why}.", "then": "Then: {why}.", "blocked": "there is no way on, something stops you", "deep": "it goes down deep there", "opens": "a window opened", "far": "it is further than you thought", "pain": "something hurts you",
    "letters": "big letters appear", "somebody": "somebody speaks to you", "something": "something happens", "lost": "You do not see that any more. Look again.", "no_place": 'You know no place called "{name}".', "looked": "You look there now.",
    "used": "You used {what}.", "hit": "You hit {what}.", "nothing_happens": "Nothing happens.", "air": "There is nothing within reach.", "unreached": "You cannot reach {what}.", "typed": 'You typed "{words}".', "wrote": 'You wrote "{words}" into the field.',
    "no_field": "There is nothing you could write into.", "breath": "Not so fast: one line in two seconds.", "no_key_phone": "Your phone has no such key.", "no_command_phone": "On your phone you do not know how to type commands.",
    "no_key": "A player of this game has no use for the key {name}. Keys: {keys}.", "key": "You pressed the key {name}.", "held": "You hold {what} now.", "shut_it": "You closed the window.", "none_open": "No window was open.", "waited": "You waited.",
    "waited_event": "You waited, then something happened.", "strolled": "You strolled around for {seconds} seconds.", "remembered": 'You will remember this place as "{name}".', "not_done": "That did not work.", "no_verb": "You cannot do that here.",
    "wished": "You keep that in mind.", "written": "Written.", "left": "You left the game.", "front": "what is in front of you", "rejoined": "You left the server and came back.", "step": "1 step",
    "figure": "a figure", "player": "a player", "monster": "a monster", "animal": "an animal", "words": "floating words", "thing": "a floating thing", "item": "a thing on the ground", "touch": "something you can touch", "block": "a block",
}
VI = {
    "since": "Từ lúc nãy đến giờ:", "window": 'Đang mở một bảng: "{title}".', "untitled": "Đang mở một bảng không có tên.", "death_screen": "Bạn chết rồi, đang ở màn hình chết.",
    "reads": "Bạn đọc được: {list}", "buttons": "Bấm được: {list}", "grey": "(màu xám, không bấm được)", "field": 'một ô để gõ chữ: "{words}"', "in_it": "Đồ ở trong: {list}", "bag": "Túi đồ của bạn: {list}", "empty": "không có gì",
    "self": "Bạn còn {hearts}/{of} tim. Trên tay: {hand}.", "named": 'Bạn đang ở "{name}".', "known": "Chỗ này bạn đã đi qua rồi.", "fresh": "Chỗ này bạn chưa tới bao giờ.", "steps": "{n} bước",
    "above": " (ở trên cao)", "below": " (ở dưới thấp)", "way": "Lối đi trống: {list}.", "unseen": "Chưa đi thử: {list}.", "hud": "Trên màn hình lúc nào cũng có: {list}", "feeling": "Cảm giác: {list}.",
    "soon": "Muộn rồi, khoảng một phút nữa là phải nghỉ.", "now": "Hết giờ rồi. Làm nốt việc đang dở, vài bước nữa là phải nghỉ.", "over": "Hết buổi chơi, bạn đã nghỉ rồi.",
    "enough": "Bạn chán chỗ này rồi.", "special": "Không có gì đặc biệt.", "cut": "... (chữ dài quá, bạn không đọc nữa)", "foreign": "... (bạn không hiểu thứ tiếng này)",
    "feel_afraid": "sợ, muốn tránh xa chỗ này", "feel_uneasy": "hơi ghê", "feel_annoyed": "bực, làm gì cũng không được", "feel_bored": "chán, {seconds} giây rồi chẳng có gì mới", "feel_proud": "thấy mình giỏi",
    "feel_unheard": "chẳng ai trả lời mình", "feel_lonely": "một mình hơi buồn, muốn gặp ai đó", "feel_leaving": "muốn đi làm việc khác rồi", "feel_fading": "bắt đầu hết hứng", "feel_fine": "bình thường", "feel_keen": "đang hứng",
    "hurt": "Á! Bạn mất {n} tim.", "hurt_one": "Á! Bạn mất 1 tim.", "hurt_by": "Á! {who} đánh bạn, mất {n} tim.", "healed": "Bạn thấy khỏe lại rồi.", "chat": 'Trong khung chat: "{text}"', "title": 'Chữ to hiện lên: "{text}"',
    "subtitle": 'Dòng chữ hiện lên: "{text}"', "line": 'Dòng chữ trên thanh đồ: "{text}"', "sound": "Bạn nghe thấy: {text}", "spoke": '{who} nói: "{text}"', "moved": "Tự nhiên bạn đang ở chỗ khác.",
    "moved_window": "Tự nhiên bạn đang ở chỗ khác. Bạn nhận ra dù cái bảng vẫn còn mở.", "falling": "Bạn đang rơi, bên dưới không có gì cả!", "died": "Bạn chết rồi.", "died_of": 'Bạn chết rồi: "{text}"',
    "scare": "Bạn nhớ lại chuyện lúc nãy ở chỗ này.",
    "end_water": "rồi tới nước", "end_lava": "rồi tới dung nham", "end_fire": "rồi tới lửa", "end_drop": "rồi tới chỗ rất sâu", "end_door": "rồi tới cửa",
    "alive": "Bạn bấm nút hồi sinh và sống lại.", "gone": "Bạn không còn ở trong game nữa.", "water": "Bạn đang ở dưới nước.", "swim": "Đầu bạn chìm dưới nước, bạn tự bơi lên.",
    "closed": "Game của người chơi bị máy tính tắt ngang. Chuyện này không liên quan gì tới server.", "is_open": "Nó mở ra rồi.", "is_shut": "Nó đóng lại rồi.", "ashore": "Bạn đã lên bờ.", "still_wet": "Bạn bơi quanh tìm chỗ lên bờ mà chưa thấy.", "dry": "Bạn đâu có ở dưới nước.",
    "enemy": "{who} đang lao tới bạn!", "flee": "Bạn bỏ chạy khỏi {who} theo phản xạ.", "strike": "Bạn đánh trả {who} theo phản xạ.", "opened": 'Tự nhiên hiện ra một bảng: "{title}".', "shut": "Cái bảng tự đóng lại.",
    "shut_pain": "Đau quá nên bạn tắt luôn cái bảng theo phản xạ.", "got": "Bạn nhận được {what}.", "idle": "Trong lúc nghĩ, bạn ngó quanh một chút.",
    "pressed": 'Bạn bấm "{words}".', "same": "Không thấy gì thay đổi cả.", "closed": "Cái bảng đóng lại.", "inside": "Trong bảng có gì đó thay đổi.", "new_window": 'Bây giờ hiện ra "{title}".', "no_button": 'Không có chỗ nào ghi "{words}" để bấm.',
    "is_grey": 'Nút "{words}" màu xám, bấm không được.', "no_window": "Không có bảng nào đang mở để bấm.", "close_first": "Đang mở một bảng. Phải tắt nó trước đã.", "walked": "Bạn đi {steps} bước {side}.", "walked_to": "Bạn đi tới chỗ {what}.",
    "on_way": "Trên đường tới {what}: {why}.", "then": "Rồi: {why}.", "blocked": "không đi tiếp được, có gì đó chặn lại", "deep": "phía đó sâu lắm", "opens": "một cái bảng hiện ra", "far": "xa hơn bạn tưởng", "pain": "có gì đó làm bạn đau",
    "letters": "chữ to hiện lên", "somebody": "có người nói với bạn", "something": "có chuyện xảy ra", "lost": "Không còn thấy cái đó nữa. Nhìn lại đi.", "no_place": 'Bạn không biết chỗ nào tên "{name}".', "looked": "Bạn nhìn sang đó.",
    "used": "Bạn thử dùng {what}.", "hit": "Bạn đánh {what}.", "nothing_happens": "Không có gì xảy ra.", "air": "Không với tới cái gì cả.", "unreached": "Bạn không với tới {what}.", "typed": 'Bạn gõ "{words}".', "wrote": 'Bạn gõ "{words}" vào ô.',
    "no_field": "Không có ô nào để gõ chữ.", "breath": "Từ từ thôi: hai giây mới được gửi một dòng.", "no_key_phone": "Điện thoại của bạn không có phím đó.", "no_command_phone": "Trên điện thoại bạn không biết gõ lệnh.",
    "no_key": "Game này không dùng phím {name}. Các phím: {keys}.", "key": "Bạn bấm phím {name}.", "held": "Giờ bạn cầm {what}.", "shut_it": "Bạn tắt cái bảng.", "none_open": "Có bảng nào đang mở đâu.", "waited": "Bạn đứng chờ.",
    "waited_event": "Đang chờ thì có chuyện xảy ra.", "strolled": "Bạn đi loanh quanh {seconds} giây.", "remembered": 'Bạn nhớ chỗ này là "{name}".', "not_done": "Không được.", "no_verb": "Ở đây không làm vậy được.",
    "wished": "Bạn ghi nhớ điều đó.", "written": "Đã viết.", "left": "Bạn thoát game.", "front": "thứ ngay trước mặt", "rejoined": "Bạn thoát server rồi vào lại.", "step": "1 bước",
    "figure": "một nhân vật", "player": "một người chơi", "monster": "một con quái", "animal": "một con vật", "words": "dòng chữ lơ lửng", "thing": "một món đồ lơ lửng", "item": "một món đồ dưới đất", "touch": "thứ gì đó chạm được", "block": "một khối",
    **dict(zip(SIDES, ("phía trước", "phía trước bên phải", "bên phải", "phía sau bên phải", "sau lưng", "phía sau bên trái", "bên trái", "phía trước bên trái"))),
}
WORDS = {"en": EN, "vi": VI}


def side(angle: float) -> str:
    """The word for a direction; the angle is measured from where he looks, to the right."""
    return SIDES[int(((angle % 360) + 22.5) // 45) % 8]


def leapt(was: tuple, at: tuple, seconds: float, still: bool) -> bool:
    """Was he taken to another place? Nobody runs that far in this time, and nobody walks while a window is open (still). Falling is no leap."""
    most = 5 if still else 9 + 9 * seconds
    return was[0] != at[0] or math.hypot(at[1] - was[1], at[3] - was[3]) > most or at[2] - was[2] > most


def swims(s: dict) -> bool:
    """In water and not only with the feet: a basin one can stand in is no harbour."""
    return bool(s.get("water")) and (bool(s.get("under")) or not s.get("ground", True))


def short(number: float) -> str:
    return f"{number:.1f}".rstrip("0").rstrip(".")


class Clock:
    """The time of an evening. Rehearsals with a pretended game run faster than real time."""

    def __init__(self, speed: float = 1.0):
        self.speed, self.zero = speed, time.monotonic()

    def now(self) -> float:
        return (time.monotonic() - self.zero) * self.speed

    def sleep(self, seconds: float) -> None:
        if seconds > 0:
            time.sleep(seconds / self.speed)


class Gone(Stop):
    """The program of the game has ended: closed by somebody, crashed, or taken by a computer that was short of memory."""


class Game:
    """What an adapter has to answer. Points are (x, y, z) in steps of a person; only the body and the detectors ever see them."""
    name = ""
    can_halt = False                                                    # True when `halt` ends a walk at once

    def senses(self) -> dict:
        """Quick, several times a second: there, at (world, x, y, z), facing, pitch, ground, water, under (or None), below (left the world downwards), hearts, of, hand
        {name, count, broken} or None, window (title or None), kind, dead, heard [{kind, text, who}], hud [lines], me, power (True for operator rights), bag [{name, count, broken}] or None."""
        raise NotImplementedError

    def things(self) -> list[dict]:
        """What stands around: id, what, words (only what is written there), at, angle, far, up, seen (True, False, None when unknown), enemy, loud, broken, type (for the record only)."""
        raise NotImplementedError

    def ways(self) -> list[dict] | None:
        """Eight directions clockwise from ahead: {angle, free, end}; None when the game cannot tell."""
        return None

    def reachable(self) -> bool:
        """Does the place itself still answer? Asked when the player finds himself outside of it."""
        return True

    def window(self) -> dict | None:
        """The open window: title, kind, reads, buttons [{words, grey, price}], fields, things, bag, texts (everything raw), shape (to compare two readings)."""
        raise NotImplementedError

    # hands and feet: go, halt, face, ahead, touch, press, link, write, say, key, select, close, picture, blocker, troubles


# ---------------------------------------------------------------- what he remembers of the way
class Places:
    """Where he has been. The positions stay in here; the mind hears names and "you have been here before"."""

    def __init__(self, size: float = 4.0):
        self.size, self.cells, self.links, self.names = size, {}, {}, {}
        self.scares: dict[tuple, float] = {}
        self.here: tuple | None = None
        self.dry: tuple | None = None                                   # the last point with ground under the feet and no water
        self.trail: deque = deque(maxlen=8)                             # the last ones, some steps apart

    def cell(self, at: tuple) -> tuple:
        return (at[0], *(int(v // self.size) for v in at[1:4]))

    def enter(self, at: tuple, now: float, walked: bool = True) -> bool:
        """True when he stands there for the first time."""
        cell, before = self.cell(at), self.here
        fresh = cell not in self.cells
        if fresh:
            self.cells[cell] = {"first": now, "at": at, "times": 1}
        elif cell != before:
            self.cells[cell]["times"] += 1
        if before and walked and before != cell:
            self.links.setdefault(before, set()).add(cell)
            self.links.setdefault(cell, set()).add(before)
        self.here = cell
        return fresh

    def known(self, at: tuple, now: float) -> bool:
        one = self.cells.get(self.cell(at))
        return bool(one and (one["times"] > 1 or now - one["first"] > 20))

    def been(self, points: list[tuple]) -> float:
        """How much of these points he has walked, one floor higher or lower included."""
        hit = 0
        for at in points:
            world, x, y, z = self.cell(at)
            hit += any((world, x, y + d, z) in self.cells for d in (0, -1, 1))
        return hit / max(1, len(points))

    def call(self, name: str, at: tuple) -> None:
        self.names[name] = at

    def name(self, at: tuple, reach: float = 9.0) -> str:
        near = [(math.dist(p[1:4], at[1:4]), n) for n, p in self.names.items() if p[0] == at[0]]
        return min(near)[1] if near and min(near)[0] <= reach else ""

    def find(self, words: str) -> str:
        fold = lambda t: " ".join(re.sub(r"\b(the|a|an|to|cái|chỗ)\b", " ", str(t).casefold()).split())      # noqa: E731
        wanted = fold(words)
        return next((n for n in self.names if fold(n) == wanted), "") or next((n for n in self.names if wanted and (wanted in fold(n) or fold(n) in wanted)), "")

    def route(self, goal: tuple) -> list[tuple]:
        """Points to walk one after the other along ways he has already gone; empty when he never walked there from here."""
        start, end = self.here, self.cell(goal)
        if start is None or end not in self.cells:
            return []
        came, line = {start: None}, deque([start])
        while line and end not in came:
            cell = line.popleft()
            for other in self.links.get(cell, ()):
                if other not in came:
                    came[other] = cell
                    line.append(other)
        if end not in came:
            return []
        path = []
        while end is not None:
            path.append(self.cells[end]["at"])
            end = came[end]
        path.reverse()
        return [*path[3:-1:4], goal]                                    # every fourth cell is enough, the feet find the way in between


# ---------------------------------------------------------------- the record
class Record:
    """timeline.jsonl: one line for everything that happens, with its second. Reports are checked against it."""

    def __init__(self, out: Path, clock: Clock):
        self.out, self.clock, self.lock = out, clock, threading.Lock()
        self.file = (out / "timeline.jsonl").open("a", encoding="utf-8")

    def write(self, kind: str, **more) -> None:
        line = json.dumps({"t": round(self.clock.now(), 2), "kind": kind, **more}, ensure_ascii=False, default=str)
        with self.lock:
            if not self.file.closed:
                self.file.write(line + "\n")
                self.file.flush()

    def close(self) -> None:
        with self.lock:
            self.file.close()


def recorded(folder: Path, name: str = "timeline.jsonl") -> list[dict]:
    """The lines of a record. The last one of an evening that was cut off may be half a line."""
    out = []
    with contextlib.suppress(OSError):
        for raw in (Path(folder) / name).read_text(encoding="utf-8", errors="replace").splitlines():
            with contextlib.suppress(ValueError):
                out.append(json.loads(raw))
    return [m for m in out if isinstance(m, dict)]


def tally(rows: list[dict]) -> dict:
    """What he did, in numbers. Everybody who tells of an evening counts with this one: the end of the evening and the page once named different numbers.
    walked: steps on his own feet. windows: those of the place, by their title. pressed: different buttons, presses: how often in all."""
    steps = [m for m in rows if m.get("kind") == "step"]
    walked, start, far = 0.0, None, 0.0
    for s in steps:
        at, to = s.get("at") or [], s.get("to") or []
        if len(at) < 4 or len(to) < 4:
            continue
        start = start or at
        way = math.dist(at[1:4], to[1:4])
        if s["verb"] in ("walk", "use", "hit") and at[0] == to[0] and way <= 3 + 9 * max(1.0, s.get("seconds", 1)):
            walked += way
        far = max(far, math.dist(start[1:4], to[1:4]) if start[0] == to[0] else 999)
    presses = [(s.get("window", ""), (s.get("button") or str(s.get("args", {}).get("words", ""))).casefold()) for s in steps if s["verb"] == "press" and (s.get("button") or s.get("changed"))]
    figures = {(s["thing"].get("words"), s["thing"].get("type")) for s in steps if s["verb"] in ("use", "hit") and s.get("thing") and s["thing"].get("what", "figure" if s["thing"].get("words") else "") in ("figure", "player")}
    end = next((m for m in reversed(rows) if m.get("kind") == "end"), {})
    return {"walked": round(walked), "places": max([end.get("cells", 0), *(s.get("cells", 0) for s in steps)]), "windows": len({m.get("window", "") for m in rows if m.get("kind") == "seen" and m.get("what") not in ("bag", "death", "pause")}), "pressed": len(set(presses)), "presses": len(presses),
            "figures": len(figures), "deaths": sum(m.get("kind") == "event" and m.get("what") == "died" for m in rows), "stayed": bool(steps) and far < 6}


def in_numbers(t: dict, language: str) -> str:
    """The same as a sentence without its first words, for the end of the evening and for the page."""
    if language == "vi":
        return ((f"đi bộ khoảng {t['walked']} bước, qua {t['places']} chỗ" if t["walked"] else "không đi bước nào") + f", mở {t['windows']} bảng, bấm {t['pressed']} nút" + (f" (tổng cộng {t['presses']} lần)" if t["presses"] > t["pressed"] else "")
                + (f", tìm đến {t['figures']} nhân vật" if t["figures"] else ", chưa gặp nhân vật nào") + (f", chết {t['deaths']} lần." if t["deaths"] else ", không chết lần nào."))
    some = lambda n, one, more="": f"{n} {one if n == 1 else more or one + 's'}"       # noqa: E731
    return ((f"walked about {some(t['walked'], 'step')} through {some(t['places'], 'place')}" if t["walked"] else "did not take a step") + f", opened {some(t['windows'], 'window')}, pressed {some(t['pressed'], 'button')}" + (f" ({t['presses']} times in all)" if t["presses"] > t["pressed"] else "")
            + (f", went to {some(t['figures'], 'figure')}" if t["figures"] else ", met no figure") + (f" and died {some(t['deaths'], 'time')}." if t["deaths"] else " and never died."))


class Body:
    def __init__(self, game: Game, character: dict, out: Path, minutes: float = 6, language: str | None = None, clock: Clock | None = None, stopfile: Path | None = None):
        self.game, self.character, self.out = game, character, Path(out).absolute()
        (self.out / "pictures").mkdir(parents=True, exist_ok=True)
        self.language = language if language in WORDS else character.get("speaks") if character.get("speaks") in WORDS else "en"
        self.clock, self.minutes = clock or Clock(), minutes
        self.stopfile = stopfile or self.out / "stop"
        self.record = Record(self.out, self.clock)
        self.needs = Needs(character, self.clock.now())
        self.places = Places()
        self.news: queue.Queue = queue.Queue()                          # weight 3 only, and only what comes while the mind thinks
        self.phone = character.get("device") == "phone"
        self.steps, self.shots, self.over, self.wish = 0, 0, "", ""
        self.numbers: dict[int, dict] = {}                              # the numbers the mind may use -> what stands there
        self.now: dict = {}                                             # the last reading of the senses
        self._glanced = False                                           # a reflex has turned his head since the last moment
        self.view = 0.0                                                 # where he looked in the last moment: "right" means right of that
        self.autopilot = None                                           # (body, toward, seconds) -> None: the wordless mind, for `stroll` and long thoughts
        self.idles = True
        self._happened: list[dict] = []
        self._guard = threading.RLock()                                 # events and readings
        self._hands = threading.RLock()                                 # one owner of the hands at a time
        self._owner = ""
        self._acting = ""                                               # the verb that runs now
        self._wake = ""                                                 # why the running act has to end early
        self._urgent = False                                            # a reflex waits for the hands
        self._strolled: list[dict] | None = None
        self._last_event: dict[str, float] = {}
        self._own_window = False                                        # the mind itself is opening or closing something
        self._beats = threading.Condition()
        self._begun = self._done = 0
        self._thread: threading.Thread | None = None
        self._closed = False
        self._rested = self.clock.now()                                 # when the last act ended
        self._thinking = False
        self._spoke = -9.0
        self._heard_lines: dict[str, float] = {}
        self._enemies: list[dict] = []
        self._looked_for_enemies = self._last_reflex = self._warned = self._idled = -99.0
        self._fall_from: float | None = None
        self._sunk = 0.0
        self._memory: dict = {}                                         # things seen a moment ago are still known when he turns his head
        self._soft_until: float | None = None
        self._soft_acts = 0
        self._late = ""
        self._told_window = None
        self._gone_since: float | None = None
        self._leaving = False                                           # he has pressed rejoin himself: outside of the world is where he wants to be now
        self._born = self.clock.now()                                   # joined or came back to life
        self._grey_death = 0.0
        self.deaths = 0
        self.lag, self.slow = 0.0, 0.0                                  # seconds one reading takes now; seconds lost because the computer was too busy
        self.broke: int | None = None                                   # the number of acts before the game itself was gone; what comes after says nothing about the place
        self._waiting: float | None = None                              # since when he is expected; None: he plays
        self.lost_before = 0.0                                          # seconds until his first act
        self.lost = 0.0                                                 # seconds of overlong thoughts: they count neither as boredom nor as time of the evening
        self.detect = Detectors(self)
        self.record.write("start", character=character.get("id") or character.get("name"), language=self.language, minutes=minutes, game=game.name)

    # ------------------------------------------------------------ life
    def start(self) -> None:
        """The first look decides whether an evening may begin at all, then the reflexes run by themselves."""
        self._beat()
        if not self.now.get("there"):
            raise Stop("The player is not in the game.", "Look at the picture of the client: ai_client.py shot now.jpg")
        if self.now.get("power"):
            raise Stop("This player has operator rights. A guest must not have them: he could change the server, and he would see things no guest sees.", "Let him join under another name, or take the rights away: deop NAME")
        self._waiting = self.clock.now()
        self._thread = threading.Thread(target=self._live, name="reflexes", daemon=True)
        self._thread.start()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._thread:
            self._thread.join(10)
        self.detect.end()
        self.record.write("end", why=self.over or "closed", steps=self.steps, cells=len(self.places.cells), deaths=self.deaths, will=round(self.needs.will, 1), slow=round(self.slow), course=self.needs.course)
        self.record.close()

    def note(self, kind: str, **more) -> None:
        self.record.write(kind, **more)

    swims = staticmethod(swims)

    def words(self, key: str, /, **values) -> str:
        return WORDS[self.language].get(key, EN.get(key, key)).format(**values)

    def _end(self, why: str) -> None:
        if not self.over:
            self.over = why
            self._wake = self._wake or "over"
            self.record.write("event", what="over", words=why, weight=3)

    def _outside_for_good(self, why: str) -> None:
        """He is not in the world and does not get back. When the server itself is gone, that says nothing about the place."""
        if self.over:
            return
        if not self.game.reachable():
            why, self.broke = "server gone", self.steps
        self._end(why)

    # ------------------------------------------------------------ senses: one thread reads them, over and over
    def _live(self) -> None:
        trouble = gone = 0
        while not self._closed:
            try:
                self._beat()
                self._react()
                trouble = gone = 0
                self.broke = self.broke if self.over == "server gone" else None
            except Stop as error:
                trouble, gone = trouble + 1, gone + isinstance(error, Gone)
                if gone == 1:
                    self.broke = self.steps
                if gone >= 4 and not self.over:
                    crash = getattr(self.game, "crashed", str)()
                    if crash:
                        self.broke = None                               # this one belongs to the place: its pack or its server made the game fall over
                        self.detect.find("crash", text=crash)
                    else:
                        self.record.write("event", what="game closed", words=self.words("closed"), weight=3)
                    self._end("game closed")
                    break
                if trouble == 1 or trouble % 20 == 0:
                    self.record.write("trouble", words=error.problem[:300])
                if trouble > 40:
                    self._end("the game does not answer")
                self.clock.sleep(0.5)
            except Exception as error:                                  # noqa: BLE001  one bad reading must not switch the reflexes off
                self.record.write("trouble", words=f"{type(error).__name__}: {error}"[:300])
                self.clock.sleep(0.5)
            self.clock.sleep(0.12 if self._acting or self._enemies else 0.25)

    def _fresh(self) -> None:
        """Waits for a reading that began after now, so that a moment never tells old news. Without the thread (rehearsals) it reads by itself."""
        if self._thread is None or threading.current_thread() is self._thread or not self._thread.is_alive():
            self._beat()
            if self._thread is None and not self._acting:
                self._react()
            return
        with self._beats:
            wanted = self._begun + 1
            self._beats.wait_for(lambda: self._done >= wanted or self._closed, timeout=20)

    def _beat(self) -> None:
        with self._beats:
            self._begun += 1
            number = self._begun
        began = self.clock.now()
        try:
            s = self.game.senses()
            took = self.clock.now() - began
            self.lag = max(took, 0.7 * self.lag)
            self.slow += took if took > 1.5 else 0
            with self._guard:
                old, self.now = self.now, s
                self._notice(old, s)
        finally:
            with self._beats:
                self._done = number
                self._beats.notify_all()

    def _happen(self, what: str, weight: int, key: str = "", /, **values) -> None:
        """An event in words of the player's language. Weight 3 is for what nobody can overlook."""
        event = {"what": what, "words": self.words(key or what, **values), "weight": weight}
        with self._guard:
            self._happened.append(event)
            self._last_event[what] = self.clock.now()
        self.record.write("event", **event, at=self._at())
        if self._acting:
            if HOLD.get(what, 0) >= 2 or weight >= 3:
                self._wake = self._wake or what
                self.game.halt()
        elif weight >= 3 and self._thinking:
            self.news.put(event)

    def _at(self) -> list:
        s = self.now
        return [s["at"][0], *(round(v, 1) for v in s["at"][1:4]), round(s.get("facing", 0)), round(s.get("pitch", 0))] if s.get("at") else []

    def _notice(self, old: dict, s: dict) -> None:
        """Turns the difference of two readings into events."""
        now = self.clock.now()
        if self._waiting is not None:                                   # the evening begins with his first act, however long his program takes to start
            self.lost_before += now - self._waiting
            self._waiting = self.needs.last = now
        elif self._thinking and not self._acting and now - self._rested > LONG_THOUGHT:      # the computer is slow, the player is not bored
            self.lost = min(self.minutes * 60, self.lost + now - max(self.needs.last, self._rested + LONG_THOUGHT))      # at most as long again
            self.needs.last = now
        self.needs.passed(now)
        self._watch_clock(now)
        if not s.get("there"):
            if self._leaving:
                return
            if self._gone_since is None:
                self._gone_since = now
                self._happen("gone", 3)
            elif now - self._gone_since > THROWN:
                self._outside_for_good("thrown out")
            return
        self._gone_since = None
        at, was = s["at"], old.get("at")
        first = not was
        passed = max(0.05, now - old.get("when", now))
        s["when"] = now
        jumped = bool(was) and leapt(was, at, passed, old.get("window") is not None) and not (s.get("below") and was[0] == at[0])
        s["jumped"] = jumped
        before, cell = self.places.here, self.places.cell(at)
        if self.places.enter(at, now, walked=not jumped and not first) and s.get("ground"):
            self.needs.wonder("place", str(cell))
        if cell != before and 20 < now - self.places.scares.get(cell, now) < 300:
            self.places.scares[cell] = now
            self.needs.scared()
            self._happen("scare", 0)
        if s.get("ground") and not s.get("water"):
            self.places.dry = at
            if not self.places.trail or math.dist(self.places.trail[-1][1:4], at[1:4]) > 3 or self.places.trail[-1][0] != at[0]:
                self.places.trail.append(at)
        # -- alive
        hearts, before = s.get("hearts", 10), old.get("hearts", s.get("hearts", 10))
        if s.get("dead"):
            if not old.get("dead"):
                self.deaths += 1
                self._grey_death = now
                last = next((h["text"] for h in reversed(s.get("heard", [])) if h["kind"] == "chat" and s.get("me") and s["me"] in h["text"]), "")
                self.places.scares[self.places.cell(was or at)] = now
                self.needs.died()
                self._happen("died", 3, "died_of" if last else "died", text=last)
                self.detect.died(now - self._born, s)
        elif old.get("dead"):
            self._born = now
            jumped = s["jumped"] = False
            self._happen("alive", 2)
        elif hearts < before - 0.2:
            lost, enemy = before - hearts, self._attacker(s.get("by"))
            self.needs.hurt(lost)
            self.places.scares[self.places.cell(at)] = now
            self._happen("hurt", 3, "hurt_by" if enemy else "hurt_one" if abs(lost - 1) < 0.05 else "hurt", n=short(lost), who=self._called(enemy) if enemy else "")
        elif hearts > before + 1.5:
            self._happen("healed", 1)
        # -- the ground
        if s.get("below") and not old.get("below"):
            self._happen("fell out", 3, "falling")
            self.detect.fell(s)
        if jumped and not s.get("dead"):
            self.needs.wonder("travel", str(self.places.cell(at)))
            self._happen("moved", 3 if not self._own_window and not self._acting else 2, "moved_window" if s.get("window") and s.get("window") == old.get("window") else "moved")
        if s.get("water") and not old.get("water"):
            self._happen("water", 1)
        # -- what is written and said
        for m in s.get("heard", []):
            self._hear(m, now)
        self._bag(old, s)
        # -- windows that nobody asked for
        if not first and s.get("window") != old.get("window") and not self._own_window and not s.get("dead") and not old.get("dead"):
            if s.get("window") is not None:
                self._happen("opened", 2, title=self._read(s["window"]) or "?")
            elif old.get("window") is not None:
                self._happen("shut", 1)
        self.detect.beat(old, s)

    def _hear(self, m: dict, now: float) -> None:
        text, kind, who = m["text"].strip(), m["kind"], m.get("who", "")
        if not text:
            return
        again = now - self._heard_lines.get(f"{kind}:{text}", -999) < (60 if kind in ("line", "sound") else 1.0)
        self._heard_lines[f"{kind}:{text}"] = now
        if not who:                                                     # what players write is no text of the server
            self.detect.heard(kind, text)
        if again:
            return
        self.needs.wonder("sound" if kind == "sound" else "words", text)
        if not who and kind != "sound" and DONE.search(text):
            self.needs.proud()
        if who and who != self.now.get("me"):
            self.needs.spoken_to()
            self._happen("spoken to", 2, "spoke", who=who, text=self._read(text))
            self._turn_to(who)
        elif not who or kind != "chat":
            self._happen("sound near" if kind == "sound" and m.get("near") else kind, {"title": 2, "chat": 1}.get(kind, 0), kind, text=self._read(text))

    def _bag(self, old: dict, s: dict) -> None:
        """New things in the bag are noticed, when the game tells what is in it."""
        if s.get("bag") is None or old.get("bag") is None:
            return
        count = lambda bag: {name: sum(i.get("count", 1) for i in bag if i["name"] == name) for name in {i["name"] for i in bag}}      # noqa: E731
        had, has = count(old["bag"]), count(s["bag"])
        for name, n in has.items():
            if n > had.get(name, 0):
                self.needs.wonder("got", name)
                self._happen("got", 1, what=name + (f" x{n - had.get(name, 0)}" if n - had.get(name, 0) > 1 else ""))

    def _watch_clock(self, now: float) -> None:
        """The end is soft: a warning, then a few more acts for the wish that is running. It once cut off the best moment of an evening."""
        if self.over:
            return
        if self.stopfile.exists():
            return self._end("stopped")
        left = self.minutes * 60 - (now - self.lost - self.lost_before)
        if left <= 0 and self._late != "now":
            self._late, self._soft_until, self._soft_acts = "now", now + 45, 5 if self.wish else 3
        elif left > 0 and self.needs.enough() and self._late != "enough":
            self._late, self._soft_until, self._soft_acts = "enough", now + 40, 2
        elif left > 0 and not self.needs.enough():
            self._late, self._soft_until = "soon" if left <= min(60, self.minutes * 12) else "", None
        if self._soft_until is not None and (now > self._soft_until or self._soft_acts <= 0):
            self._end("time" if self._late == "now" else "bored")

    # ------------------------------------------------------------ reflexes: quicker than any thought
    def _attacker(self, by: dict | None) -> dict | None:
        """The game may know who it was; else it is the enemy beside him."""
        self._look_for_enemies(force=True)
        return next((e for e in self._enemies if by and e["id"] == by.get("id")), None) or next((e for e in self._enemies if e["far"] < 5.5), None)

    def _look_for_enemies(self, force: bool = False) -> None:
        now = self.clock.now()
        if not force and now - self._looked_for_enemies < (0.5 if self._enemies else 1.5):
            return
        self._looked_for_enemies = now
        try:
            self._enemies = sorted((t for t in self.game.things() if t.get("enemy") and t["far"] < 12 and t.get("seen") is not False), key=lambda t: t["far"])
        except Stop:
            self._enemies = []

    @contextlib.contextmanager
    def _own(self, who: str):
        """Whoever moves the hands owns them alone."""
        with self._hands:
            before, self._owner = self._owner, who
            try:
                yield
            finally:
                self._owner = before

    def _grab(self, who: str) -> bool:
        """For reflexes: never waits, because their thread also reads the senses the running act may be waiting for. The act ends early,
        the next one waits a moment, and the reflex asks again in the next round."""
        if self._hands.acquire(blocking=False):
            self._owner = who
            return True
        self._urgent, self._wake = True, self._wake or "hurt"
        self.game.halt()
        return False

    def _let_go(self) -> None:
        self._owner = ""
        self._hands.release()

    def _react(self) -> None:
        """What a person does before he thinks. Runs in the reflex thread after every reading."""
        s, now = self.now, self.clock.now()
        self._urgent = False
        if self.over or not s.get("there"):
            return
        if s.get("dead"):
            if now - self._grey_death > 2.6 and self._grab("reflex"):   # the button is grey for a moment, and nobody presses it at once
                try:
                    if self.game.revive():
                        self.record.write("reflex", what="alive", words=self.words("alive"))
                        self._grey_death = now + 3
                finally:
                    self._let_go()
            return
        if s.get("under") or (s.get("water") and s.get("under") is None and not self._acting):
            if now - self._sunk > 1.2 and self._grab("reflex"):
                self._sunk = now
                try:
                    if s.get("under"):
                        self._reflex("swim", 1)
                    self.game.swim(1.0)
                    if self.places.dry and now - self._rested > 5:
                        self.game.go(self.places.dry[1:4], 1.0, 2.5, False)
                finally:
                    self._let_go()
            return
        if s.get("window") is None or self._recently("hurt", 6):
            self._look_for_enemies()
        close = next((e for e in self._enemies if e["far"] < 8), None)
        if close and now - self._warned > 15:
            self._warned = now
            self.needs.wonder("monster", close.get("words") or close.get("type", ""))
            self._happen("enemy", 2, who=self._called(close))
        danger = close and close["far"] < (3.4 if self._recently("hurt", 4) else 2.6)
        if danger and now - self._last_reflex > 1.3 and (self._acting != "hit" or s.get("hearts", 10) <= 3.5):
            if self._grab("reflex"):
                try:
                    self._defend(close, s)
                finally:
                    self._let_go()
        elif self._thinking and not self._acting and self.idles and now - self._rested > 8 and now - self._idled > 5 and s.get("window") is None and self._grab("idle"):
            try:
                self._idled, self._glanced = now, True
                self.game.face(angle=(35, -70, 60, -25)[int(now) % 4])
                if not self._recently("idle", 60):
                    self._happen("idle", 0)
            finally:
                self._let_go()

    def _recently(self, what: str, seconds: float) -> bool:
        return self.clock.now() - self._last_event.get(what, -999) < seconds

    def _reflex(self, what: str, weight: int = 2, /, **values) -> None:
        self.record.write("reflex", what=what, words=self.words(what, **values))
        self._happen(what, weight, **values)

    def _defend(self, enemy: dict, s: dict) -> None:
        """Run or hit back. A player who stands still while he thinks is killed by a zombie and then complains about the zombie."""
        hearts, who = s.get("hearts", 10), self._called(enemy)
        if s.get("window") is not None:
            self._own_window = True
            self.game.close()
            self._reflex("shut_pain", 1)
        if hearts <= 4 or self.needs.courage < 0.45:
            self._reflex("flee", who=who)
            self.game.go(self.game.ahead(enemy["angle"] + 180, 9), 1.2, 2.6, True)
        else:
            self._reflex("strike", who=who)
            for _ in range(2):
                if not self.game.touch(enemy, hit=True).get("on"):
                    break
                self.clock.sleep(0.45)
        self._own_window = False
        self._last_reflex = self.clock.now()

    def _turn_to(self, who: str) -> None:
        """Looks at whoever speaks, when he can see him and has his hands free."""
        if self._acting or self.now.get("window") is not None:
            return
        try:
            found = next((t for t in self.game.things() if t.get("words", "").casefold() == who.casefold()), None)
            if found and self._hands.acquire(blocking=False):
                try:
                    self.game.face(point=found["at"])
                finally:
                    self._hands.release()
        except Stop:
            pass

    def _called(self, thing: dict | None) -> str:
        """How a player would call it: what is written on it, else what it looks like."""
        if not thing:
            return ""
        return self._read(thing.get("words") or "") or thing.get("looks", {}).get(self.language) or self.words(thing.get("what", "thing"))

    # ------------------------------------------------------------ reading
    def _read(self, text: str) -> str:
        """As far as this character reads, and only what he understands."""
        text, limit = " ".join(str(text).split()), int(self.character.get("reads", 400))
        speaks = self.character.get("tongues") or [self.character.get("speaks", "en")]
        tongue = language_of(text)
        if tongue and tongue not in speaks and len(text.split()) > 4:
            head = " ".join(text.split()[:4])
            self.detect.unread(text, "language", tongue)
            return head + self.words("foreign")
        if len(text) > limit + 20:
            self.detect.unread(text, "long", tongue)
            return text[:limit].rsplit(" ", 1)[0] + self.words("cut")
        return text

    def _window(self) -> dict | None:
        """Reads the open window. Letters that are still being typed out are waited for, as a reader does."""
        raw = self.game.window()
        if raw and raw.get("kind") not in ("death",) and raw.get("shape") != self._told_window:
            size = sum(len(t) for t in raw.get("reads", []))
            for _ in range(8):
                self.clock.sleep(0.3)
                more = self.game.window()
                if not more or more.get("title") != raw.get("title"):
                    raw = more
                    break
                raw, grown = more, sum(len(t) for t in more.get("reads", []))
                if grown <= size:
                    break
                size = grown
        self._told_window = raw.get("shape") if raw else None
        if raw:
            self.detect.window(raw)
        return raw

    def _plain_window(self, raw: dict) -> dict:
        title = self._read(raw.get("title") or "")
        out = {"title": title, "kind": raw.get("kind", "other"), "reads": [], "buttons": [], "fields": [], "things": [], "bag": []}
        if self.needs.wonder("window", raw.get("name") or f"{raw.get('kind')}:{title}:{'|'.join(b['words'] for b in raw.get('buttons', []))[:80]}"):
            self.record.write("seen", what=out["kind"], window=title, reads=raw.get("reads", []), buttons=[b["words"] for b in raw.get("buttons", [])], things=[t.get("words") for t in raw.get("things", [])])
        letters, most = 0, int(self.character.get("reads", 400)) * 5
        for text in raw.get("reads", []):
            if letters > most:
                out["reads"].append(self.words("cut"))
                break
            one = self._read(text)
            letters += len(one)
            self.needs.wonder("words", text)
            out["reads"].append(one)
        for b in raw.get("buttons", []):
            out["buttons"].append({"words": self._read(b["words"]), **({"grey": True} if b.get("grey") else {}), **({"more": b["more"]} if b.get("more") else {})})
        out["fields"] = [{"words": self._read(f["words"]), "value": f.get("value", "")} for f in raw.get("fields", [])]
        for key in ("things", "bag"):
            for i in raw.get(key, [])[:40]:
                lore = [] if self.phone else [self._read(x) for x in i.get("lore", [])[:6] if x]      # a phone shows no text under the mouse
                out[key].append({"words": self._read(i["words"]), **({"count": i["count"]} if i.get("count", 1) > 1 else {}), **({"lore": lore} if lore else {})})
        return out

    def _around(self) -> list[dict]:
        """In front first; behind his back only what makes noise or what he saw a moment ago."""
        now, out, seen = self.clock.now(), [], set()
        things = self.game.things()
        self.detect.things(things)
        self.numbers = {}
        for t in things:
            inside = t["view"] or t["far"] < 2 if t.get("view") is not None else abs(t["angle"]) <= 62 or t["far"] < 2
            if t.get("seen") is False:
                continue
            if inside:
                self._memory[t["id"]] = now
            elif not (t.get("loud") and t["far"] < 9 or now - self._memory.get(t["id"], -99) < 15 and t["far"] < 9):
                continue
            words = self._read(t.get("words") or "")
            key = (t["what"], words, round(t["at"][0]), round(t["at"][2]))
            if key in seen:
                continue
            seen.add(key)
            out.append((t["far"] + abs(t["angle"]) / 12, t, words))
        out.sort(key=lambda o: o[0])
        lines = []
        for n, (_, t, words) in enumerate(out[:12], 1):
            self.numbers[n] = t
            self.needs.wonder("figure" if t["what"] in ("figure", "player") else "monster" if t["what"] == "monster" else "words" if t["what"] == "words" else "thing", words or f"{t['what']} {t.get('type')} {[round(v / 6) for v in t['at']]}")
            looks = t.get("looks", {}).get(self.language)
            lines.append({"n": n, "what": t["what"], "words": words, **({"looks": looks} if looks else {}), "side": side(t["angle"]), "steps": max(1, round(t["far"])), "height": "above" if t["up"] > 3.5 else "below" if t["up"] < -3 else "same"})
        return lines

    def _ways(self) -> dict:
        s, been, out = self.now, {}, {}
        for i, name in enumerate(SIDES):
            been[name] = round(self.places.been([(s["at"][0], *self.game.ahead(i * 45, d)) for d in (6, 11, 16)]), 2)
        out["been"] = been
        ways = self.game.ways()
        if ways:
            # What stops him there cannot be seen, so nobody tells him: he has to walk into it like everybody else.
            out["way"] = {side(w["angle"]): round(w["free"]) if w.get("end") != "invisible" else max(12, round(w["free"])) for w in ways}
            out["ends"] = {side(w["angle"]): w["end"] for w in ways if w.get("end") in ("water", "lava", "fire", "drop", "door")}
            self.detect.ways(ways)
        return out

    def picture(self) -> str:
        """A photo of what is on the screen; returns its name in pictures/."""
        self.shots += 1
        name = f"{self.shots:03}.jpg"
        try:
            self.game.picture(self.out / "pictures" / name)
        except Stop as error:
            self.record.write("trouble", words=error.problem[:300])
            return ""
        self.record.write("picture", file=name, n=self.steps)
        return name

    # ------------------------------------------------------------ one moment
    def perceive(self, eyes: bool = False) -> dict:
        """Everything he notices without doing anything."""
        self._thinking = False
        if not self.over:
            self._fresh()
        s = self.now
        moment: dict = {"happened": []}
        window = None
        if s.get("there") and not self.over:
            if s.get("window") is not None:
                raw = self._window()
                window = self._plain_window(raw) if raw else None
            if window:
                moment["window"] = window
                self.numbers = {}
            else:
                moment["window"] = None
                moment["around"] = self._around()
                moment |= self._ways()
            hand = s.get("hand")
            moment["self"] = {"hearts": round(s.get("hearts", 10), 1), "of": round(s.get("of", 10), 1), "hand": self._read(hand["name"]) if hand else "", "count": hand.get("count", 1) if hand else 0,
                              "place": self.places.name(s["at"]), "known": self.places.known(s["at"], self.clock.now()), "name": s.get("me", ""), "water": swims(s)}
            moment["hud"] = [self._read(line) for line in s.get("hud", [])][:18]
            self.view = s.get("facing", 0.0)
        with self._guard:
            sounds = [h for h in self._happened if h["what"].startswith("sound")][:-3]       # the last three are enough
            moment["happened"], self._happened = [h for h in self._happened if h not in sounds][-14:], []
            if self._strolled is not None:                              # the autopilot looked, but the mind has to hear of it too
                self._strolled += moment["happened"]
        moment["feeling"] = ", ".join(self.words(k, **v) for k, v in self.needs.feelings())
        moment["mood"] = self.needs.mood()
        moment["enough"] = self.needs.enough()
        moment["late"] = "over" if self.over else self._late if self._late != "enough" else ""
        moment["over"] = self.over
        if eyes and s.get("there") and not self.over:
            moment["picture"] = self.picture()
        self._thinking = True
        return moment

    def tell(self, moment: dict, outcome: dict | None = None) -> str:
        """A moment as a person would say it to himself."""
        w, lines = self.words, []
        name = lambda text: WORDS[self.language].get(text, text)        # noqa: E731
        if outcome and outcome.get("did"):
            lines.append(outcome["did"])
        if moment["happened"]:
            lines += [w("since")] + [f"- {e['words']}" for e in moment["happened"]]
        window, me = moment.get("window"), moment.get("self")
        if window:
            lines.append(w("death_screen") if window["kind"] == "death" else w("window", title=window["title"]) if window["title"] else w("untitled"))
            if window["reads"]:
                lines.append(w("reads", list=" // ".join(window["reads"])))
            press = [f'"{b["words"]}"' + (f" ({', '.join(b['more'])})" if b.get("more") else "") + (" " + w("grey") if b.get("grey") else "") for b in window["buttons"]]
            press += [w("field", words=f["words"]) + (f' = "{f["value"]}"' if f.get("value") else "") for f in window["fields"]]
            if press:
                lines.append(w("buttons", list=", ".join(press)))
            for key, word in (("things", "in_it"), ("bag", "bag")):
                if window[key] or key == "bag" and window["kind"] == "bag":
                    lines.append(w(word, list=", ".join(i["words"] + (f" x{i['count']}" if i.get("count") else "") + (f" ({' / '.join(i['lore'])})" if i.get("lore") else "") for i in window[key]) or w("empty")))
        elif me:
            lines.append(w("self", hearts=short(me["hearts"]), of=short(me["of"]), hand=(me["hand"] + (f" x{me['count']}" if me["count"] > 1 else "")) or w("empty")) + " " + (w("named", name=me["place"]) if me["place"] else w("known") if me["known"] else ""))
            for t in moment.get("around", []):
                what = t.get("looks") or (w(t["what"]) if t["what"] in EN else t["what"])
                lines.append(f"  [{t['n']}] {what}" + (f' "{t["words"]}"' if t["words"] else "") + f", {name(t['side'])}, {w('steps', n=t['steps']) if t['steps'] > 1 else w('step')}" + (w(t["height"]) if t["height"] != "same" else ""))
            if me.get("water"):
                lines.append(w("water"))
            if moment.get("way"):
                ends = moment.get("ends", {})
                ways = [f"{name(k)} {v}" + (f" ({w('end_' + ends[k])})" if k in ends else "") for k, v in moment["way"].items() if v >= 2 or ends.get(k) in ("lava", "fire", "drop")]
                lines.append(w("way", list=", ".join(ways) or w("empty")))
            unseen = [name(k) for k, v in moment.get("been", {}).items() if v < 0.3 and (not moment.get("way") or moment["way"].get(k, 0) >= 4)]
            if unseen and len(unseen) < 8:
                lines.append(w("unseen", list=", ".join(unseen)))
        if moment.get("hud"):
            lines.append(w("hud", list=" | ".join(f'"{line}"' for line in moment["hud"])))
        if moment.get("late") in ("soon", "now", "over"):
            lines.append(w(moment["late"]))
        elif moment.get("enough"):
            lines.append(w("enough"))
        if moment.get("feeling") and not moment.get("over"):
            lines.append(w("feeling", list=moment["feeling"]))
        return "\n".join(line.rstrip() for line in lines) or w("special")

    # ------------------------------------------------------------ one act
    def stop(self, why: str = "stopped") -> None:
        """Ends the running act at once; from any thread."""
        self._wake = self._wake or why
        self.game.halt()

    def act(self, verb: str, args: dict | None = None, expect: str = "", by: str = "mind") -> dict:
        """Does one thing. It ends early when something happens; stopped_by says what."""
        args = {k: v for k, v in (args or {}).items() if v is not None}
        if verb in OWN_WORDS:
            return self._own_word(verb, args)
        if verb not in VERBS:
            return {"did": self.words("no_verb"), "changed": False, "stopped_by": "", "seconds": 0.0}
        if self.over:
            return {"did": self.words("over"), "changed": False, "stopped_by": "over", "seconds": 0.0}
        if verb == "stroll":
            return self._stroll(str(args.get("where") or args.get("toward") or ""), float(args.get("seconds") or 20), expect)
        began = self.clock.now()
        with self._guard:
            self._waiting = None
        thought = began - self._rested
        self._thinking = False
        while self._urgent and self.clock.now() - began < 5 and self._thread and self._thread.is_alive():
            self.clock.sleep(0.05)                                      # a reflex comes first
        with self._own(by):
            self._wake, self._acting = "", verb
            if self._glanced and by == "mind":                          # back to what he was thinking about; else "forward" is another way after the next act
                self._glanced = False
                try:
                    if self.now.get("window") is None and not self.now.get("dead"):
                        self.game.face(angle=self._angle("forward"))
                        self._fresh()
                except Stop:
                    pass
            before = dict(self.now)
            at, self.game.done = self._at(), []
            try:
                did, stopped, more = getattr(self, f"_do_{verb}")(args)
            except Stop as error:                                       # the game refused; a player only sees that it did not work
                self.record.write("trouble", words=error.problem[:300], verb=verb)
                did, stopped, more = self.words("not_done"), "blocked", {"failed": True}
            finally:
                self._acting = ""
            self._fresh()
            after = dict(self.now)
        seconds = self.clock.now() - began
        if self._soft_until is not None and by == "mind":
            self._soft_acts -= 1
        with self._guard:
            events = [h["what"] for h in self._happened]
        changed = more.get("changed", self._differs(before, after) or any(e in ("chat", "title", "spoken to", "got", "sound", "subtitle") for e in events))
        failed = more.get("failed", False)
        key = f"{verb} {args.get('words') or args.get('where') or args.get('thing') or args.get('name') or ''} @{before.get('window') or ''}"
        if verb in ("press", "use", "hit", "walk", "say", "key", "write"):
            self.needs.failed(key) if failed else self.needs.worked()
        if by == "mind" or by == "stroll":
            self.steps += 1
        step = {"n": self.steps, "by": by, "verb": verb, "args": args, "expect": expect, "did": did, "changed": bool(changed), "stopped_by": stopped or self._short_wake(), "seconds": round(seconds, 2), "thought": round(thought, 2),
                "will": round(self.needs.will, 1), "mood": self.needs.mood(), "at": at, "to": self._at(), "window": before.get("window") or "", "window_after": after.get("window") or "", "button": more.get("button", ""), "thing": more.get("thing"),
                "client": self.game.done, "cells": len(self.places.cells), "place": self.places.name(after["at"]) if after.get("at") else ""}
        self.record.write("step", **step)
        self.detect.acted(step, before, after, events, more)
        self._rested = self.clock.now()
        self._thinking = by == "mind"
        return {"did": did, "changed": bool(changed), "stopped_by": step["stopped_by"], "seconds": round(seconds, 2)}

    def _short_wake(self) -> str:
        return {"opened": "window", "enemy": "hurt", "moved": "", "fell out": "hurt", "gone": "over"}.get(self._wake, self._wake)

    @staticmethod
    def _differs(a: dict, b: dict) -> bool:
        """Can a player see that something is different? A small step or a new number on the HUD counts."""
        if not a.get("at") or not b.get("at"):
            return a.get("there") != b.get("there")
        return a["at"][0] != b["at"][0] or math.dist(a["at"][1:4], b["at"][1:4]) > 0.7 or any(a.get(k) != b.get(k) for k in ("window", "hand", "hud", "hearts", "dead"))

    @staticmethod
    def _answers(a: dict, b: dict) -> bool:
        """Did something react? His own step is no answer."""
        return any(a.get(k) != b.get(k) for k in ("window", "hand", "bag", "hud", "dead")) or bool(b.get("jumped"))

    def _own_word(self, verb: str, args: dict) -> dict:
        text, now = str(args.get("words") or args.get("why") or "").strip(), round(self.clock.now(), 1)
        if verb == "wish":
            self.wish = text
            self.record.write("wish", words=text, why=str(args.get("why") or ""), n=self.steps)
        elif verb == "diary":
            shot = self.picture() if args.get("photo") and not self.over else f"{self.shots:03}.jpg" if self.shots else ""
            entry = {"t": now, "n": self.steps, "words": text, "picture": shot, "will": round(self.needs.will), "wish": self.wish}
            with (self.out / "diary.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            self.record.write("diary", **{k: v for k, v in entry.items() if k != "t"})
        else:
            self.record.write("leave", why=text, will=round(self.needs.will), n=self.steps)
            self._end("left")
        return {"did": self.words({"wish": "wished", "diary": "written", "leave": "left"}[verb]), "changed": False, "stopped_by": "over" if verb == "leave" else "", "seconds": 0.0}

    # -- feet
    def _go(self, point: tuple, seconds: float, near: float, run: bool) -> str:
        """Walks until he is there or something happens: "", blocked, deep, window, far, or the event that stopped him."""
        until = self.clock.now() + seconds
        while True:
            left = until - self.clock.now()
            if self._wake:
                return self._wake
            if left <= 0.1:
                return "far"
            why = self.game.go(point, near, left if self.game.can_halt else min(left, 1.6), run)
            if why == "halted" and not self._wake:                      # the feet stopped before the senses knew why
                self._fresh()
            if self._wake:
                return self._wake
            if why not in ("far", "halted"):
                return why

    def _why(self, why: str) -> str:
        return self.words({"blocked": "blocked", "deep": "deep", "window": "opens", "opened": "opens", "far": "far", "hurt": "pain", "enemy": "something", "title": "letters", "spoken to": "somebody", "died": "pain"}.get(why, "something"))

    def _do_walk(self, a: dict) -> tuple[str, str, dict]:
        s, where = self.now, str(a.get("where", "forward")).strip()
        if s.get("window") is not None:
            return self.words("close_first"), "window", {"failed": True, "changed": False}
        if ASHORE.fullmatch(where):
            return self._ashore()
        steps = max(1.0, min(40.0, float(a.get("steps") or 8)))
        thing, name = self._meant(where), ""
        if thing is None and not re.match(r"(?i)\s*(forward|ahead|back|left|right|trước|sau|trái|phải)", where) and not re.fullmatch(r"\[?\d+\]?", where):
            name = self.places.find(where)
            if not name:
                return self.words("no_place", name=where), "", {"failed": True, "changed": False}
        elif thing is None and re.fullmatch(r"\[?\d+\]?", where):
            return self.words("lost"), "", {"failed": True, "changed": False}
        start = s["at"]
        if thing:
            what = self._called(thing)
            why = self._go(thing["at"], min(25, 5 + thing["far"] / 3), 2.3, thing["far"] > 12)
            text = self.words("walked_to", what=what) if not why else self.words("on_way", what=what, why=self._why(why))
            return text, self._outcome(why), {"failed": why in ("blocked", "deep"), "why": why, "goal": thing, "thing": self._about(thing), "blocker": self._in_the_way(why, s["facing"] + thing["angle"])}
        if name:
            goal, why = self.places.names[name], "far"
            legs = self.places.route(goal) or [goal]
            until = self.clock.now() + 40
            for leg in legs:
                why = self._go(leg[1:4], min(14, until - self.clock.now()), 1.8 if leg is goal else 3.0, True)
                if why:
                    break
            text = self.words("walked_to", what=f'"{name}"') if not why else self.words("on_way", what=f'"{name}"', why=self._why(why))
            return text, self._outcome(why), {"failed": why in ("blocked", "deep"), "why": why}
        angle = self._angle(where)
        why = self._go(self.game.ahead(angle, steps), min(15, 3 + steps / 3.3), 1.2, steps > 14)
        self._fresh()
        done = math.dist((start[1], start[3]), (self.now["at"][1], self.now["at"][3])) if self.now.get("at") else 0
        text = self.words("walked", steps=round(done), side=WORDS[self.language].get(side(self._turned(where)), side(self._turned(where)))) + (" " + self.words("then", why=self._why(why)) if why else "")
        return text, self._outcome(why), {"failed": why in ("blocked", "deep") and done < 2, "why": why, "done": done, "angle": s["facing"] + angle, "wanted": steps, "blocker": self._in_the_way(why, s["facing"] + angle)}

    def _ashore(self) -> tuple[str, str, dict]:
        """Out of the water, to where he last stood dry. The feet look for steps or a ladder by themselves, as anybody does who swims along a wall."""
        if not self.now.get("water") or not self.places.dry:
            return self.words("dry"), "", {"failed": True, "changed": False}
        why, until, here = "far", self.clock.now() + 25, self.now["at"]
        goals = [p for p in (self.places.dry, *reversed(self.places.trail)) if p[0] == here[0]]
        for goal in goals[:4]:                                          # the edge he fell from first; when it is too high from below, the ground he came over before
            why = "far"
            while why == "far" and self.now.get("water") and self.clock.now() < until:
                why = self._go(goal[1:4], min(6, until - self.clock.now()), 0.5, True)
                self._fresh()
            if not self.now.get("water") or why not in ("", "blocked", "deep"):
                break
        out = not self.now.get("water")
        return self.words("ashore" if out else "still_wet"), "" if out else self._outcome(why or "blocked"), {"failed": not out, "why": "" if out else why or "blocked"}

    def _in_the_way(self, why: str, facing: float) -> dict:
        """For the detectors: is there anything to see where the feet were stopped?"""
        look = getattr(self.game, "blocker", None)
        if why != "blocked" or not look or not self.now.get("at"):
            return {}
        return look(facing - self.now.get("facing", facing)) or {}

    def _outcome(self, why: str) -> str:
        return {"": "arrived", "far": "time", "deep": "blocked", "opened": "window"}.get(why, why)

    def _turned(self, where: str) -> float:
        """'right 30' is 30, 'left' is -90: the angle from where he looked in the last moment."""
        words = str(where).lower().split() or ["forward"]
        usual = {"back": 180, "backward": 180, "backwards": 180, "around": 180, "behind": 180, "sau": 180, "right": 90, "phải": 90, "left": -90, "trái": -90}.get(words[0], 0)
        number = next((float(x) for x in words[1:] if re.fullmatch(r"-?\d+(\.\d+)?", x)), None)
        if number is None or usual == 180:
            return usual
        return -number if usual < 0 else number

    def _angle(self, where: str) -> float:
        """The same from where he looks now: he may have looked around while he was thinking."""
        return self._turned(where) + (self.view - self.now.get("facing", self.view))

    def _meant(self, words: str) -> dict | None:
        """A number of the last moment, or something by the words on it, at the place where it is now."""
        words = str(words or "").strip()
        number = re.fullmatch(r"\[?(\d+)\]?", words)
        same = lambda t: words and (t.get("words") or "").casefold() == words.casefold()      # noqa: E731
        old = self.numbers.get(int(number[1])) if number else next(filter(same, self.numbers.values()), None)
        if number and not old:
            return None
        return next((t for t in self.game.things() if (t["id"] == old["id"] if old else same(t) and t.get("seen") is not False)), None)

    @staticmethod
    def _about(thing: dict | None) -> dict | None:
        return {"what": thing.get("what", ""), "words": thing.get("words", ""), "type": thing.get("type", ""), "at": [round(v, 1) for v in thing["at"]]} if thing else None

    def _do_turn(self, a: dict) -> tuple[str, str, dict]:
        where = str(a.get("where", "right"))
        if self.now.get("window") is not None:
            return self.words("close_first"), "window", {"failed": True, "changed": False}
        thing, words = self._meant(where), where.lower().split() or ["right"]
        if thing:
            self.game.face(point=thing["at"])
        elif words[0] in ("up", "down", "lên", "xuống"):
            number = next((float(x) for x in words[1:] if re.fullmatch(r"\d+(\.\d+)?", x)), None)
            self.game.face(angle=self.view - self.now.get("facing", self.view), pitch=-(number or 35) if words[0] in ("up", "lên") else number or 45)
        elif re.fullmatch(r"\[?\d+\]?", where.strip()):
            return self.words("lost"), "", {"failed": True, "changed": False}
        else:
            turn = self._turned(where)
            self.game.face(angle=(60 if turn == 90 and len(words) == 1 else -60 if turn == -90 and len(words) == 1 else turn) + self.view - self.now.get("facing", self.view))
        return self.words("looked"), "", {"changed": True}

    # -- hands
    def _do_use(self, a: dict, hit: bool = False) -> tuple[str, str, dict]:
        if self.now.get("window") is not None:
            return self.words("close_first"), "window", {"failed": True, "changed": False}
        asked, thing = str(a.get("thing") or "").strip(), None
        if asked:
            thing = self._meant(asked)
            if not thing:
                return self.words("lost"), "", {"failed": True, "changed": False}
            if thing["far"] > 3.0:
                why = self._go(thing["at"], min(14, 4 + thing["far"] / 3), 2.2, thing["far"] > 12)
                if why:
                    return self.words("on_way", what=self._called(thing), why=self._why(why)), self._outcome(why), {"failed": why in ("blocked", "deep"), "why": why, "goal": thing, "thing": self._about(thing)}
                thing = self._meant(asked) or thing
        what, until = self._called(thing) if thing else self.words("front"), self.clock.now() + min(8.0, float(a.get("seconds") or 0))
        self._fresh()                                                   # after the walk: only what comes from now on is an answer
        before = dict(self.now)
        with self._guard:
            heard = len(self._happened)
        self._own_window = True
        try:
            while True:
                r = self.game.touch(thing, hit=hit)
                if not hit or self._wake or self.clock.now() >= until or not r.get("on"):
                    break
                self.clock.sleep(0.55)
                thing = self._meant(asked) if asked else None
                if asked and not thing:                                 # it is gone: beaten, or run away
                    if hit:
                        self.needs.proud(20)
                    break
            if not r.get("on"):
                return self.words("unreached", what=what) if asked else self.words("air"), "", {"failed": True, "changed": False, "thing": self._about(thing)}
            for _ in range(6):                                          # an answer of the server takes a moment
                self._fresh()
                if self._answers(before, self.now) or self._wake:
                    break
                self.clock.sleep(0.15)
        finally:
            self._own_window = False
        opened = self.now.get("window") is not None
        with self._guard:
            silent = not opened and not self._answers(before, self.now) and not any(h["what"] in ("chat", "title", "spoken to", "got", "subtitle", "line", "moved") or h["what"] == "sound near" for h in self._happened[heard:])
        turned = ""
        if silent and thing and thing.get("open") is not None:          # a door answers without a word
            after = next((t for t in self.game.things() if t["id"] == thing["id"]), None)
            if after and after.get("open") is not None and after["open"] != thing["open"]:
                silent, turned = False, " " + self.words("is_open" if after["open"] else "is_shut")
        text = self.words("hit" if hit else "used", what=what if asked else r.get("words") or what) + turned
        text += " " + self.words("new_window", title=self._read(self.now["window"]) or "?") if opened else " " + self.words("nothing_happens") if silent and not hit else ""
        return text, "window" if opened else "", {"changed": not silent, "silent": silent, "goal": thing, "thing": self._about(thing), "hit": hit}

    def _do_hit(self, a: dict) -> tuple[str, str, dict]:
        return self._do_use({**a, "seconds": a.get("seconds") or 1.2}, hit=True)

    def _do_press(self, a: dict) -> tuple[str, str, dict]:
        words, before = str(a.get("words", "")).strip(), self.game.window()
        card = next((b for b in (before or {}).get("buttons", []) if words and words.casefold() in b["words"].casefold()), {})
        if before and (before.get("things") or any(re.search(r"\d", x) for x in [words, *card.get("more", [])])):
            self.game.bag_now = True                                    # something may be paid: what is in the bag before and after
            self._fresh()
        s = dict(self.now)
        with self._guard:
            heard = len(self._happened)
        self._own_window = True
        self.detect.presses(words)
        try:
            if not before:
                if self.phone or not self.game.link(words):             # a line of the chat that can be clicked
                    return self.words("no_window"), "", {"failed": True, "changed": False}
                r = {"on": words}
            else:
                r = self.game.press(words)
                if r.get("grey"):
                    return self.words("is_grey", words=words), "", {"failed": True, "changed": False, "button": words}
                if not r.get("on"):
                    return self.words("no_button", words=words), "", {"failed": True, "changed": False}
            after = None
            for _ in range(9 + round(8 * min(3.0, self.lag))):          # 1.4 s, longer on a busy computer: a slow server is no dead button
                self.clock.sleep(0.15)
                after = self.game.window()
                if (after or {}).get("shape") != (before or {}).get("shape"):
                    self.clock.sleep(0.15)
                    after = self.game.window()
                    break
            self.game.bag_now = True
            self._fresh()
        finally:
            self._own_window = False
        same = (after or {}).get("shape") == (before or {}).get("shape")
        with self._guard:
            told = any(h["what"] in ("chat", "title", "spoken to", "got", "moved", "subtitle", "sound near") for h in self._happened[heard:])
        seen = not same or told or self._differs(s, self.now)
        text = self.words("pressed", words=words)
        if not seen:
            text += " " + self.words("same")
        elif before and not after:
            text += " " + self.words("closed")
        elif not same and after and before and after.get("title") == before.get("title"):
            text += " " + self.words("inside")
        elif not same and after:
            text += " " + (self.words("new_window", title=self._read(after["title"])) if after.get("title") else self.words("inside"))
        return text, "window" if after and not same else "", {"failed": not seen, "changed": seen, "button": r.get("on") or words, "asked": words, "before": before, "after": after}

    def _do_write(self, a: dict) -> tuple[str, str, dict]:
        words = str(a.get("words", ""))[:LONGEST_LINE]
        if self.now.get("window") is None or not self.game.write(words, a.get("field")):
            return self.words("no_field"), "", {"failed": True, "changed": False}
        return self.words("wrote", words=words), "", {"changed": True}

    def _do_say(self, a: dict) -> tuple[str, str, dict]:
        words, now = " ".join(str(a.get("words", "")).split())[:LONGEST_LINE], self.clock.now()
        if not words:
            return self.words("not_done"), "", {"failed": True, "changed": False}
        if now - self._spoke < 2:
            self.clock.sleep(2 - (now - self._spoke))
        if words.startswith("/") and self.phone:
            return self.words("no_command_phone"), "", {"failed": True, "changed": False}
        self._own_window = True
        try:
            before = dict(self.now)
            self.game.say(words)
            self._spoke = self.clock.now()
            if not words.startswith("/"):
                self.needs.said(self.clock.now())
            for _ in range(6):
                self.clock.sleep(0.15)
                self._fresh()
                if self._differs(before, self.now) or self._wake:
                    break
        finally:
            self._own_window = False
        opened = self.now.get("window") is not None and before.get("window") is None
        return self.words("typed", words=words) + (" " + self.words("new_window", title=self._read(self.now["window"]) or "?") if opened else ""), "window" if opened else "", {}

    def _do_key(self, a: dict) -> tuple[str, str, dict]:
        name = str(a.get("name", "")).strip().lower()
        name = {"g": "menu", "e": "bag", "esc": "escape", "q": "drop", "f": "swap", "tab": "players", "space": "jump", "shift": "sneak", "inventory": "bag"}.get(name, name)
        if name == "rejoin":
            self._own_window = self._leaving = True
            back, until = False, self.clock.now() + BACK_IN
            try:
                back = self.game.rejoin()
            except Stop as error:
                self.record.write("trouble", words=error.problem[:300], verb="rejoin")
            try:
                self._fresh()
                while not self.now.get("there") and not self.over and self.clock.now() < until and self.game.reachable():      # the gate may be slow
                    self.clock.sleep(0.5)
                    self._fresh()
                self._born = self.clock.now()
                if not self.now.get("there") and not self.over:
                    self._outside_for_good("not let back in")
                back = bool(back or self.now.get("there")) and not self.over
            finally:
                self._own_window = self._leaving = False
            return self.words("rejoined" if back else "not_done"), "", {"failed": not back, "changed": back}
        if name not in KEYS:
            return self.words("no_key", name=name, keys=", ".join(KEYS)), "", {"failed": True, "changed": False}
        if self.phone and name in ("menu", "swap", "players"):
            return self.words("no_key_phone"), "", {"failed": True, "changed": False}
        if name.isdigit():
            held = self.game.select(int(name))
            return self.words("held", what=self._read(held["name"]) if held else self.words("empty")), "", {"changed": True}
        before = self.now.get("window")
        self._own_window = True
        try:
            if name == "escape":
                shut = self.game.close()
                self._fresh()
                return self.words("shut_it" if shut else "none_open"), "", {"changed": bool(shut)}
            self.game.key(name)
            for _ in range(5):
                self._fresh()
                if self.now.get("window") != before:
                    break
                self.clock.sleep(0.12)
        finally:
            self._own_window = False
        opened = self.now.get("window") is not None and self.now.get("window") != before
        return self.words("key", name=name) + (" " + self.words("new_window", title=self._read(self.now["window"]) or "?") if opened else ""), "window" if opened else "", {"changed": True, "failed": name == "menu" and not opened}

    # -- the rest
    def _do_look(self, a: dict) -> tuple[str, str, dict]:
        return "", "", {"changed": False}

    def _do_wait(self, a: dict) -> tuple[str, str, dict]:
        until = self.clock.now() + max(0.5, min(15.0, float(a.get("seconds") or 3)))
        with self._guard:
            known = len(self._happened)
        while self.clock.now() < until and not self._wake:
            if self._thread is None:
                self._beat()
            with self._guard:
                if any(h["weight"] >= 1 for h in self._happened[known:]):
                    return self.words("waited_event"), self._short_wake(), {}
            self.clock.sleep(0.2)
        return self.words("waited_event" if self._wake else "waited"), self._short_wake(), {}

    def _do_remember(self, a: dict) -> tuple[str, str, dict]:
        name = " ".join(str(a.get("name") or a.get("words") or "").split())[:60]
        if not name or not self.now.get("at"):
            return self.words("not_done"), "", {"failed": True, "changed": False}
        self.places.call(name, self.now["at"])
        self.record.write("place", name=name, at=self._at())
        (self.out / "places.json").write_text(json.dumps({n: [p[0], *(round(v, 1) for v in p[1:4])] for n, p in self.places.names.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
        return self.words("remembered", name=name), "", {"changed": False}

    def _stroll(self, toward: str, seconds: float, expect: str) -> dict:
        """The wordless mind walks and tries things until something is worth a thought."""
        began, steps = self.clock.now(), self.steps
        self._thinking = False
        if self.autopilot is None:
            import player_wordless                                      # only here: a mind in words may never need it
            self.autopilot = player_wordless.stroller(self)
        with self._guard:
            self._strolled = []
        try:
            why = self.autopilot(self, toward, max(3.0, min(40.0, seconds))) or ""
        finally:
            with self._guard:
                self._happened[:0], self._strolled = self._strolled, None
        spent = self.clock.now() - began
        self.record.write("stroll", where=toward, expect=expect, seconds=round(spent, 1), acts=self.steps - steps, stopped_by=why)
        self._rested, self._thinking = self.clock.now(), True
        return {"did": self.words("strolled", seconds=round(spent)), "changed": self.steps > steps, "stopped_by": "" if why == "somebody" else why, "seconds": round(spent, 2)}
