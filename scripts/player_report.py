#!/usr/bin/env python3
"""One page for the owner from the evenings of all test players, and everything the assistant needs to repair what they found.

  player_report.py EVENING [EVENING ...] --to FOLDER [--language vi] [--project FOLDER] [--before OLD/report.json] [--mind claude | --no-model]

  report.html       for the owner: the players' own words under their own pictures, what to repair beside what was fun
  report.txt        the same in plain text, for the chat
  report.json       for the assistant: place, window, button and the steps before every finding
  scenarios/*.txt   each repeats one finding: ai_client.py play FILE --server localhost --project FOLDER. It fails as long as the fault is there.

Findings of several evenings and players are put together, first by rules, then by one cheap question to a model that also writes the lines
in the owner's language. A line that names something neither player nor record named is thrown away.
"""
from __future__ import annotations

import argparse
import base64
import datetime
import html
import json
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_client import read_scenario  # noqa: E402
from mckit_project import Stop, say, slug  # noqa: E402
from player_body import in_numbers  # noqa: E402
from player_engine import Mind, judge  # noqa: E402
from player_mcp import small  # noqa: E402
from player_witness import LANGUAGES, Evening, loose, quoted, tokens  # noqa: E402

TROUBLE = ("broken", "confusing", "ugly", "boring")                     # in this order they hurt
MOST_TROUBLE, MOST_FUN = 8, 6                                           # one page; the rest stands in report.json
TESTER = "MCKitEyes"                                                    # the usual name of the scripted client
OURS = "It has to fail before the repair and to pass after it."         # stands in every scenario of this file
# What a detector's find means for the owner. The others are faults.
SOFT_FINDS = {"long-text": "confusing", "title-covered": "ugly", "stuck": "confusing", "other-language": "confusing", "window-stays": "confusing", "out-of-reach": "confusing", "hard-ashore": "confusing"}

T = {
    "en": {
        "title": "Strangers played {name}", "server": "your server", "lead": "{evenings} by test players on {date}. No real person has played yet.", "evening": ("One evening", "{n} evenings"), "repair_n": ("one thing to repair", "{n} things to repair"),
        "fun_n": ("one thing that was fun", "{n} things that were fun"), "repair": "To repair", "fun": "Fun, keep it", "none_repair": "Nobody met a fault. That does not mean there is none: one evening meets only a part.",
        "none_fun": "Nobody named anything that was fun.", "no_opinion": "The player without words has no opinion. Whether it is fun is told by a player who thinks.", "less": "{n} smaller points", "broken": "BROKEN", "confusing": "CONFUSING", "ugly": "UGLY", "boring": "BORING", "seen": "checked: true", "impression": "impression", "rule": "noticed by the program", "doubt": "noticed by the program, which is not sure", "years": "{n} years old", "played": "played {minutes} minutes",
        "time": "second time", "nth": "time {n}", "wordless": "the player without words", "wordless_line": "The player without words has no opinion and tries everything. He {numbers}",
        "stayed": "{who} never left the spot where he arrived, so nobody has looked at the map yet. Let him play again, a few minutes longer.",
        "cut": "The evening of {who} was cut off from outside before he could tell how it was. What he had done and written until then counts.", "cut_wordless": "The evening of {who} was cut off from outside. What he had done until then counts.", "last": "The last thing he said:",
        "in_window": "He is looking at \"{window}\".", "in_menu": "He is looking at a menu.", "at_first": "This is what he saw when he arrived.", "outside": "On his way, after {time} minutes.",
        "thinks": "Takes it for: {text}", "wanted": "Wanted by himself: {text}", "back": "Back tomorrow?", "yes": "yes", "maybe": "maybe", "no": "no", "unknown": "did not say", "translated": "translated", "more": "{n} smaller points stand in {file}.",
        "gone": "Named last time, not met this time: {list}. Only its scenario proves that it is repaired.", "dropped": "{n} sentences of the players did not agree with the record and were left out.", "by_builder": "Played by the assistant that builds the server, so not by a stranger.",
        "part": "One evening meets only a part of the faults. \"Not found\" does not mean \"not there\".", "cost": "Cost: {cost}.", "free": "nothing", "plan": "part of your plan, worth {usd} at the price list", "usd": "{usd}", "about": "about {usd}", "unknown_cost": "not counted: the evening of {who}, which was cut off",
        "picture": "picture", "all": "All evenings", "why": {"left": "left by himself", "bored": "had enough", "time": "time was over", "steps": "steps were used up", "money": "money limit", "plan": "limit of the plan", "stopped": "stopped by you", "thrown out": "the server sent him away", "not let back in": "left and was not let back in", "server gone": "the test server was gone", "game closed": "his game was closed"}, "ended": "ended early",
        "gone_killed": "The test server stopped without a goodbye while {who} played: the computer ended it, mostly for lack of memory. That is no fault of your server. Close other programs and let him play again.",
        "gone_crash": "The test server crashed while {who} played: {line}. This has to be repaired first.", "gone_stopped": "Somebody stopped the test server while {who} played. What he had done until then counts.",
        "closed": "The computer closed the game of {who} in the middle, mostly for lack of memory. That is no fault of your server, and what he said about that moment is left out. Let him play again.",
        "slowly": "While {who} played, the computer was overloaded. What he says about boredom and monsters counts for little.",
        "slow": "While {who} played, the computer was overloaded: up to {n} seconds for one decision. What he says about boredom and monsters counts for little.",
        "slow_wordless": "While {who} played, the computer was overloaded and stood still for {n} seconds. What this evening shows about speed and difficulty does not count. Close other programs and let him play again.",
        "details": "Pictures and details: {file}",
    },
    "vi": {
        "title": "Người lạ chơi thử {name}", "server": "server của bạn", "lead": "{evenings} của người chơi thử, ngày {date}. Chưa có người thật nào chơi.", "evening": ("Một buổi", "{n} buổi"), "repair_n": ("một chỗ cần sửa", "{n} chỗ cần sửa"),
        "fun_n": ("một điều vui", "{n} điều vui"), "repair": "Cần sửa", "fun": "Vui, nên giữ", "none_repair": "Chưa ai gặp lỗi nào. Nhưng thế không có nghĩa là không có lỗi: mỗi buổi chơi chỉ gặp một phần.",
        "none_fun": "Chưa ai kể ra được điều gì vui.", "no_opinion": "Người chơi máy không có ý kiến. Muốn biết có vui không thì cho một người chơi biết suy nghĩ vào chơi.", "less": "Còn {n} điều nhỏ hơn", "broken": "HỎNG", "confusing": "KHÓ HIỂU", "ugly": "XẤU", "boring": "CHÁN", "seen": "đã kiểm tra: đúng", "impression": "cảm nhận", "rule": "máy tự nhận ra", "doubt": "máy ngờ vậy, chưa chắc", "years": "{n} tuổi", "played": "chơi {minutes} phút",
        "time": "lần 2", "nth": "lần {n}", "wordless": "người chơi máy", "wordless_line": "Người chơi máy không có ý kiến, cái gì cũng thử: {numbers}",
        "stayed": "{who} đứng mãi ở chỗ vừa vào, nên cả bản đồ chưa được xem. Hãy cho chơi lại, lâu hơn vài phút.",
        "cut": "Buổi chơi của {who} bị ngắt ngang trước khi kịp kể lại. Những gì đã làm và đã viết đến lúc đó vẫn được tính.", "cut_wordless": "Buổi chơi của {who} bị ngắt ngang. Những gì đã làm đến lúc đó vẫn được tính.", "last": "Câu cuối cùng ghi lại được:",
        "in_window": "Đang xem bảng \"{window}\".", "in_menu": "Đang xem một bảng chọn.", "at_first": "Cảnh nhìn thấy lúc vừa vào.", "outside": "Đang đi dạo, sau {time} phút.",
        "thinks": "Tưởng đây là: {text}", "wanted": "Tự muốn: {text}", "back": "Mai quay lại?", "yes": "có", "maybe": "có thể", "no": "không", "unknown": "không nói", "translated": "dịch", "more": "Còn {n} điều nhỏ hơn, xem trong {file}.",
        "gone": "Lần trước có nhắc, lần này không ai gặp lại: {list}. Muốn chắc là đã sửa thì chạy lại kịch bản của lỗi đó.", "dropped": "{n} câu của người chơi không khớp với bản ghi nên đã bỏ ra.", "by_builder": "Do chính trợ lý đang xây server chơi, nên không phải người lạ.",
        "part": "Mỗi buổi chơi chỉ gặp một phần lỗi. \"Không thấy\" không có nghĩa là \"không có\".", "cost": "Tốn: {cost}.", "free": "không tốn gì", "plan": "nằm trong gói của bạn, tính theo bảng giá là {usd}", "usd": "{usd}", "about": "khoảng {usd}", "unknown_cost": "chưa tính được buổi bị ngắt ngang của {who}",
        "picture": "ảnh", "all": "Các buổi chơi", "why": {"left": "tự nghỉ", "bored": "chán nên nghỉ", "time": "hết giờ", "steps": "hết lượt", "money": "chạm mức tiền", "plan": "chạm mức của gói", "stopped": "bạn dừng", "thrown out": "bị server đẩy ra", "not let back in": "thoát ra rồi không vào lại được", "server gone": "server thử không còn chạy", "game closed": "game bị tắt"}, "ended": "dừng sớm",
        "gone_killed": "Server thử tắt ngang khi {who} đang chơi: máy tính đã đóng nó, thường là do thiếu bộ nhớ. Đó không phải lỗi của server bạn. Hãy tắt bớt chương trình khác rồi cho chơi lại.",
        "gone_crash": "Server thử bị sập khi {who} đang chơi: {line}. Phải sửa chỗ này trước.", "gone_stopped": "Có người tắt server thử khi {who} đang chơi. Những gì đã làm đến lúc đó vẫn được tính.",
        "closed": "Game của {who} bị máy tính tắt ngang giữa chừng, thường là do thiếu bộ nhớ. Đó không phải lỗi của server, và lời nói về lúc đó đã được bỏ ra. Cho chơi lại là được.",
        "slowly": "Lúc {who} chơi thì máy bị quá tải. Lời chê chán hay quái mạnh trong buổi đó chưa đáng tin.",
        "slow": "Lúc {who} chơi thì máy bị quá tải, có lúc {n} giây mới quyết định xong một việc. Lời chê chán hay quái mạnh trong buổi đó chưa đáng tin.",
        "slow_wordless": "Lúc {who} chơi thì máy tính bị quá tải, đứng hình mất {n} giây. Buổi này chưa nói lên được gì về độ mượt hay độ khó. Hãy tắt bớt chương trình khác rồi cho chơi lại.",
        "details": "Ảnh và chi tiết: {file}",
    },
}


def words_for(language: str) -> dict:
    return T.get(language, T["en"])


def plural(pair: tuple[str, str], n: int) -> str:
    return pair[0] if n == 1 else pair[1].format(n=n)


def number(value: float, language: str) -> str:
    text = f"{value:.1f}".removesuffix(".0")
    return text.replace(".", ",") if language in ("vi", "de", "fr", "es", "pt", "pl", "ru") else text


# ---------------------------------------------------------------- everything that was said and measured
def who(evenings: list[Evening], index: int, language: str) -> str:
    """Name of a player; the second evening of the same one says so."""
    t, e = words_for(language), evenings[index]
    name = e.name if e.speaks else t["wordless"]
    before = sum(1 for other in evenings[:index] if other.speaks == e.speaks and (other.name == e.name or not e.speaks))
    return name + (f" ({t['time'] if before == 1 else t['nth'].format(n=before + 1)})" if before else "")


def items(evenings: list[Evening], language: str) -> list[dict]:
    """One entry per judged sentence and per find of a detector, all in the same form."""
    out = []
    for index, e in enumerate(evenings):
        mark, name = chr(97 + index % 26), who(evenings, index, language)
        for s in e.judged.get("sentences", []):
            if s["kind"] == "other" or s["class"] not in ("seen", "impression"):
                continue
            step = e.steps.get(s.get("step") or s.get("at_step") or -1, {})
            if e.after_the_end(step) and s["kind"] != "fun":
                continue                                                # his game was gone; that is no fault of the place
            if e.choked and s["kind"] == "boring" and step.get("verb", "wait") in ("look", "wait"):
                continue                                                # he was waiting for the computer
            own = s.get("part") or s["words"]                           # a sentence that tells of three things must not make one finding of them
            words = " ".join([own, s.get("line", ""), s.get("thing", "")])
            button = step.get("button", "") if step.get("button") and tokens(step["button"]) & tokens(words) else ""
            thing = (step.get("thing") or {}) if step.get("verb") in ("use", "hit") else {}
            out.append({"id": f"{mark}{len(out) + 1}", "evening": index, "who": name, "kind": s["kind"], "sure": s["class"] == "seen", "line": "" if s.get("line_is_loose") else s.get("line", ""), "words": own, "topic": s.get("thing", ""), "what": "",
                        "step": step.get("n"), "picture": s.get("picture") or s.get("glued") if s.get("picture") or s.get("from") == "diary" else None, "window": step.get("window", ""), "button": button, "thing": thing.get("words", ""),
                        "at": step.get("to") or step.get("at") or [], "odd": "", "from": s.get("from", "")})
        for f in e.finds:
            f = {**f, "n": 0} if f.get("what") == "client-log" else f    # the pack complains while it loads: nothing he did later belongs to it
            line = (f.get("say") or {}).get(language) or f.get("words", "")
            photo = int(re.sub(r"\D", "", f.get("picture") or "") or 0) or None
            out.append({"id": f"{mark}{len(out) + 1}", "evening": index, "who": name, "kind": SOFT_FINDS.get(f.get("what", ""), "broken" if f.get("sure") else "confusing"), "sure": bool(f.get("sure")), "line": line, "words": "", "topic": "", "what": f.get("what", ""),
                        "step": f.get("n"), "picture": photo, "window": f.get("window", ""), "button": f.get("button", ""), "thing": str(f.get("thing") or f.get("name") or ""), "at": f.get("at") or [], "odd": str(f.get("odd") or ""), "text": str(f.get("text") or ""), "from": "rule",
                        "times": f.get("times", 1)})
    return out


# ---------------------------------------------------------------- the same thing, told twice
def alike(a: set, b: set, least: float) -> bool:
    return bool(a and b) and len(a & b) / len(a | b) >= least


def near(a: list, b: list, blocks: float = 6) -> bool:
    return len(a) >= 4 and len(b) >= 4 and a[0] == b[0] and math.dist(a[1:4], b[1:4]) <= blocks


def names_odd(item: dict, odd: str) -> bool:
    return bool(odd) and (item["odd"].casefold() == odd.casefold() or bool(re.search(rf"(?<!\w){re.escape(odd)}(?!\w)", item["words"] + " " + item["line"], re.I)))


def same(a: dict, b: dict) -> bool:
    """Certain cases only; what is doubtful is left to the question below, or stays two findings."""
    if (a["kind"] == "fun") != (b["kind"] == "fun"):
        return False
    if a["kind"] == "fun":
        return alike(tokens(a["topic"]), tokens(b["topic"]), 0.6) or alike(tokens(a["line"]), tokens(b["line"]), 0.6)
    if a["odd"] and names_odd(b, a["odd"]) or b["odd"] and names_odd(a, b["odd"]):
        return True
    if a["button"] and a["button"].casefold() == b["button"].casefold() and (a["window"] == b["window"] or not a["window"] or not b["window"]):
        return a["what"] == b["what"] or not a["what"] or not b["what"]
    if a["what"] and a["what"] == b["what"] and near(a["at"], b["at"]):
        return True
    return alike(tokens(a["topic"]), tokens(b["topic"]), 0.7) or alike(tokens(a["line"]), tokens(b["line"]), 0.6)


def together(entries: list[dict]) -> list[list[dict]]:
    groups: list[list[dict]] = []
    for one in entries:
        fitting = [g for g in groups if any(same(one, other) for other in g)]
        merged = [one]
        for g in fitting:
            merged = g + merged
            groups.remove(g)
        groups.append(merged)
    return groups


EDITOR = """You edit the one-page report about a game server for its owner, who is no programmer. You get observations of test players that were already checked. You add nothing of your own."""
EDIT = """OBSERVATIONS (id, kind, who, what was noted)
{list}

1. Put observations together that tell of the same thing: the same cause, the same button, the same sight. Two players name the same thing differently; when both noted it at the same spot and the words fit, it is one thing. When you are not sure, keep them apart. Never put joy and trouble together.
2. Write one line for each group in {language}: one short sentence, at most 90 letters, what is so and where, natural, the way a friend would say it. Keep names of buttons, windows and places exactly as noted, in quotes. No technical words, no players' names, nothing that is not in the observations.
3. Order the groups: first what hurts a new player most. Leave out nothing.
Answer with one JSON object and nothing else: {{"groups": [{{"of": ["a3", "b1"], "kind": "broken|confusing|ugly|boring|fun", "line": "..."}}]}}"""


def edited(groups: list[list[dict]], editor: Mind | None, language: str) -> tuple[list[dict], float | None]:
    """Findings with their line, ordered. The model may join groups and word them; which observations exist is not its business."""
    usd = None
    by_id = {g[0]["id"]: g for g in groups}
    plan: list[dict] = []
    # One says "next to Lan", the other "next to the bridge": the record knows that both stood in front of the same thing.
    spots = {k: [i["at"] for i in g] for k, g in by_id.items() if kind_of(g) != "fun" and not any(i["window"] or i["button"] for i in g)}
    beside = {k: [o for o in spots if o != k and any(near(a, b, 8) for a in spots[k] for b in spots[o])] for k in spots}
    if editor and len(groups) > 1:
        lines = []
        for key, g in by_id.items():
            notes = dict.fromkeys(x for i in sorted(g, key=lambda i: not i["sure"]) for x in (i["line"], i["words"]) if x)
            lines.append(f"{key} [{kind_of(g)}] {', '.join(dict.fromkeys(i['who'] for i in g))}: " + " | ".join(list(notes)[:4])[:420] + (f" (noted at the same spot: {', '.join(beside[key][:5])})" if beside.get(key) else ""))
        try:
            raw, usd = editor.ask(EDITOR, EDIT.format(list="\n".join(lines), language=LANGUAGES.get(language, "English")))
            plan = json.loads(raw[raw.index("{"):raw.rindex("}") + 1]).get("groups", [])
        except (Stop, ValueError, AttributeError):
            plan = []                                                   # the rules alone already give a report
    out, used = [], set()
    for p in plan:
        keys = [k for k in dict.fromkeys(p.get("of") or []) if k in by_id and k not in used] if isinstance(p, dict) else []
        fun = {kind_of(by_id[k]) == "fun" for k in keys}
        if not keys or len(fun) > 1:
            continue
        used |= set(keys)
        out.append(finding([i for k in keys for i in by_id[k]], str(p.get("line") or ""), language, str(p.get("kind") or "")))
    rest = [finding(g, "", language) for k, g in by_id.items() if k not in used]
    if not out:
        rest.sort(key=lambda f: (TROUBLE.index(f["kind"]) if f["kind"] in TROUBLE else 9, not f["sure"], -len(f["who"]), -f["said"]))
    return out + rest, usd


def kind_of(group: list[dict]) -> str:
    """What a rule measured is certain; otherwise what most say, and in doubt the worse."""
    ruled = [i["kind"] for i in group if i["what"] and i["sure"]]
    count = Counter(ruled or [i["kind"] for i in group if i["sure"]] or [i["kind"] for i in group])
    return max(count, key=lambda k: (count[k], -TROUBLE.index(k) if k in TROUBLE else 0))


def finding(group: list[dict], line: str, language: str, kind: str = "") -> dict:
    sources = [x for i in group for x in (i["line"], i["words"], i["window"], i["button"], i["thing"], i["topic"])]
    if not line or loose(line, sources) or len(line) > 200:
        best = sorted(group, key=lambda i: (not i["line"], not i["sure"], i["from"] != "rule", len(i["line"])))[0]
        line = best["line"] or best["words"]
    measured = kind_of(group)
    kind = kind if kind in TROUBLE and measured in TROUBLE and not any(i["what"] and i["sure"] for i in group) else measured
    proof = sorted(group, key=lambda i: (not i["sure"], i["from"] != "rule", i["step"] is None, i["picture"] is None))[0]
    photo = next((i for i in [proof, *group] if i["picture"]), None)
    return {"kind": kind, "line": line.strip(), "sure": any(i["sure"] for i in group), "who": list(dict.fromkeys(i["who"] for i in group)), "said": sum(1 for i in group if i["words"]), "proof": proof, "photo": (photo["evening"], photo["picture"]) if photo else None, "items": group}


# ---------------------------------------------------------------- a scenario that repeats it
def client_words(step: dict) -> list[list[str]]:
    """The commands of ai_client.py play for one step: what the body wrote down, or the nearest thing for an older record."""
    if step.get("client"):
        out = []
        for command in step["client"]:
            words = [str(w) for w in command]
            if len(words) == 2 and re.fullmatch(r"-?\d+(?:\.\d+)?(?: -?\d+(?:\.\d+)?){1,2}", words[1]):
                words = [words[0], *words[1].split()]
            out.append(words)
        return out
    a, verb = step.get("args", {}), step.get("verb")
    text = str(a.get("words") or "")
    to = step.get("to") or []
    if verb == "press" and text:
        return [["click", text]]
    if verb == "say" and text:
        return [["command" if text.startswith("/") else "chat", text]]
    if verb == "write" and text:
        return [["type", text]]
    if verb == "walk" and len(to) >= 4:
        return [["walk_to", *(f"{v:.1f}" for v in to[1:4])]]
    if verb == "key":
        name = str(a.get("name", "")).lower()
        return [["select", name]] if name.isdigit() else [["key", {"menu": "g", "bag": "inventory", "escape": "esc", "jump": "space"}.get(name, name)]] if name else []
    return []


def shell_word(word: str) -> str:
    return word if re.fullmatch(r"[\w./:,+-]+", word) else '"' + word.replace("\\", "\\\\").replace('"', '\\"') + '"'


def expectation(f: dict) -> list[str]:
    """What has to be true once it is repaired. Where only a person can tell, a comment says so."""
    p = f["proof"]
    what, window, button = next((i["what"] for i in f["items"] if i["what"]), ""), p["window"], p["button"]
    odd = next((i["odd"] for i in f["items"] if i["odd"]), "") or next((q for i in f["items"] for q in quoted(i["words"]) if re.fullmatch(r"null|undefined|NaN|\$\{.*|%\w+%", q)), "")
    if odd:
        return [f"expect no text {shell_word(odd)}"]
    if what == "paid-nothing" and button:
        return ["close", "key inventory", f"expect item {shell_word(button)}"]
    if what in ("fell-out", "death-on-arrival"):
        y = (p["at"] or [0, 0, 60])[2]
        return ["pause 3", "expect value health >= 1", f"expect value y >= {max(-60, math.floor(y) - 6)}" if y > -50 else "expect value y >= 0"]
    if what == "other-language":
        text = next((i["text"] for i in f["items"] if i.get("text")), "")
        return [f"expect no text {shell_word(text[:60].rsplit(' ', 1)[0] if len(text) > 60 else text)}"] if text else ["# Look for the text on the picture."]
    if what == "no-way-in":
        return ["# A phone has no key and no command. Touch the figure or the sign beside the arrival (use), then a page has to be open.", "# expect screen \"TITLE OF THE PAGE\""]
    if what in ("missing-model", "client-log"):
        return ["expect no problems", "# A missing model is written into no log: look at the picture as well."]
    if (what in ("dead-button", "window-stays") or button and f["kind"] == "broken") and window:
        return [f"expect no screen {shell_word(window)}", "# This fails as long as the window stays as it was. When the button should do something else, write that here."]
    return ["# Only the picture can tell: look at it."]


def scenario(evening: Evening, f: dict, file: str) -> str:
    """The way to a finding, from the last moment without a window, as a file for `ai_client.py play`. Empty when the record has no step for it."""
    last = f["proof"]["step"]
    if last == 0 and f["proof"]["from"] == "rule":                      # it was there before his first act
        head = [f"# {f['line']}", f"# Seen by {', '.join(f['who'])} right after joining; some of it comes only at the very first join, so start the test server with --fresh-copy. {OURS}", f"name: {file}", f"player: {TESTER}", ""]
        return "\n".join([*head, "wait_for world", "pause 3", "shot after", *expectation(f)]) + "\n"
    if not last or last not in evening.steps:
        return ""
    known = sorted(n for n in evening.steps if n <= last)
    first = len(known) - 1
    while first > 0 and evening.steps[known[first]].get("window") and len(known) - first < 10:
        first -= 1
    if not evening.steps[last].get("window"):
        first = max(0, len(known) - 3)
    way = [evening.steps[n] for n in known[first:]]
    lines = [f"# {f['line']}", f"# Seen by {', '.join(f['who'])}, step {last}. {OURS}", f"name: {file}", f"player: {TESTER}", ""]
    at = way[0].get("at") or []
    if len(at) >= 6:
        lines += [f"console execute in {at[0]} run tp {TESTER} " + " ".join(f"{v:g}" for v in at[1:6]), "wait_for world"]
    for s in way:
        for words in client_words(s):
            lines.append(" ".join([words[0], *(shell_word(w) for w in words[1:])]))
        opened = s.get("window_after")
        if opened and opened not in (s.get("window"), "death", "without a title") and s is not way[-1]:
            lines.append(f"wait_for screen {shell_word(opened)}")
    lines += ["shot after", *expectation(f)]
    text = "\n".join(lines) + "\n"
    try:
        read_scenario(None, text)                                       # the client's own grammar decides whether it can be played
    except Stop:
        good = []
        for line in lines:
            try:
                if line and not line.startswith(("#", "name:", "player:")):
                    read_scenario(None, line)
                good.append(line)
            except Stop:
                good.append(f"# not playable: {line}")
        text = "\n".join(good) + "\n"
    return text


# ---------------------------------------------------------------- the report
def report(folders: list[Path], to: Path, language: str = "en", project=None, engine: str | Mind | None = "claude", model: str | None = None, before: Path | None = None) -> Path:
    """Writes the page, its text, report.json and the scenarios; returns the path of the page."""
    evenings = [Evening(f) for f in folders]
    if not evenings:
        raise Stop("No evening was named.", "player_report.py EVENING --to FOLDER")
    to = Path(to).absolute()
    (to / "scenarios").mkdir(parents=True, exist_ok=True)
    for old in (to / "scenarios").glob("*.txt"):                       # those of the last report; a file somebody else put there stays
        if OURS in old.read_text(encoding="utf-8", errors="replace"):
            old.unlink()
    editor = engine if isinstance(engine, Mind) else judge(engine, model, "sonnet") if any(e.speaks for e in evenings) else None
    found, usd = edited(together(items(evenings, language)), editor, language)
    trouble, fun = [f for f in found if f["kind"] != "fun"], [f for f in found if f["kind"] == "fun"]
    names: Counter = Counter()
    for n, f in enumerate(trouble, 1):
        base = slug(f["proof"]["button"] or f["proof"]["odd"] or f["proof"]["what"] or f["proof"]["thing"] or f["proof"]["topic"] or f["kind"])[:32] or f["kind"]
        names[base] += 1
        file = f"{n}-{base.replace('_', '-')}" + (f"-{names[base]}" if names[base] > 1 else "")
        text = scenario(evenings[f["proof"]["evening"]], f, file)
        f["scenario"] = f"scenarios/{file}.txt" if text else ""
        if text:
            (to / f["scenario"]).write_text(text, encoding="utf-8")
    name = getattr(project, "name", "") or project_name(project)
    gone = not_met_again(before, trouble)
    data = {"name": name, "language": language, "evenings": [about(e, i, evenings, language, to) for i, e in enumerate(evenings)], "trouble": [for_assistant(f, evenings, to) for f in trouble], "fun": [for_assistant(f, evenings, to) for f in fun],
            "not_met_again": gone, "not_believed": [{"who": who(evenings, i, language), "words": s.get("part") or s["words"], "class": s["class"], "proof": s.get("quote", ""), "step": s.get("step")} for i, e in enumerate(evenings) for s in e.judged.get("sentences", []) if refused(s)],
            "editor_usd": usd, "how_to_go_on": "Play the scenario of a finding (it has to fail), repair the cause, play it again (it has to pass), then a NEW evening of the same player. A finding is closed when its scenario passes and the new player does not name it."}
    (to / "report.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (to / "report.txt").write_text(as_text(evenings, trouble, fun, gone, name, language, usd), encoding="utf-8")
    page = to / "report.html"
    page.write_text(as_page(evenings, trouble, fun, gone, name, language, usd), encoding="utf-8")
    return page


def project_name(project) -> str:
    root = Path(project) if project and not hasattr(project, "root") else None
    if root:
        try:
            return json.loads((root / "mckit.json").read_text(encoding="utf-8")).get("name", "")
        except (OSError, ValueError):
            return ""
    return ""


def for_assistant(f: dict, evenings: list[Evening], to: Path) -> dict:
    p = f["proof"]
    e = evenings[p["evening"]]
    before = [n for n in sorted(e.steps) if p["step"] and n <= p["step"]][-8:]
    photo = e.picture(p["picture"]) if p["picture"] else None
    return {"kind": f["kind"], "line": f["line"], "sure": f["sure"], "who": f["who"], "rule": next((i["what"] for i in f["items"] if i["what"]), ""), "evening": relative(e.folder, to), "step": p["step"], "picture": relative(photo, to) if photo else "", "at": p["at"],
            "window": p["window"], "button": p["button"], "thing": p["thing"], "steps_before": [{"n": n, "verb": e.steps[n]["verb"], "args": e.steps[n].get("args", {}), "expected": e.steps[n].get("expect", ""), "did": e.steps[n].get("did", "")} for n in before],
            "said": [{"who": i["who"], "words": i["words"], "topic": i["topic"]} for i in f["items"] if i["words"]], "scenario": f.get("scenario", "")}


def relative(path: Path, to: Path) -> str:
    return Path(os.path.relpath(path, to)).as_posix()


def about(e: Evening, index: int, evenings: list[Evening], language: str, to: Path) -> dict:
    a = e.about
    return {"folder": relative(e.folder, to), "who": who(evenings, index, language), "character": a.get("character"), "mind": a.get("mind", "wordless"), "model": a.get("model", ""), "why": a.get("why") or e.end.get("why", ""), "steps": len(e.steps), "minutes": minutes(e), "date": a.get("date", ""),
            "independent": a.get("independent", True), "back": e.judged.get("back"), "usd": a.get("usd"), "witness_usd": e.judged.get("usd"), "decide": a.get("decide"), "plan": a.get("plan"), "judged": e.judged.get("counts"), "tale": e.tale}


def not_met_again(before: Path | None, trouble: list[dict]) -> list[str]:
    """Findings of an older report that nobody names any more. That is a hint, not a proof."""
    if not before:
        return []
    try:
        old = json.loads(Path(before).read_text(encoding="utf-8"))["trouble"]
    except (OSError, ValueError, KeyError):
        raise Stop(f"{before} is no report.json.", "Give the report.json of the evenings before the repair.") from None
    blank = {"what": "", "odd": "", "topic": "", "words": "", "at": [], "thing": ""}
    now = [i for f in trouble for i in f["items"]] + [{**blank, "kind": f["kind"], "line": f["line"], "window": "", "button": ""} for f in trouble]
    out = []
    for o in old:
        was = [{**blank, "kind": o["kind"], "line": o["line"], "window": o["window"], "button": o["button"], "what": o.get("rule", ""), "at": o.get("at") or [], "words": s["words"], "topic": s.get("topic", "")} for s in o["said"] or [{"words": ""}]]
        if not any(same(w, i) for w in was for i in now):
            out.append(o["line"])
    return out


def minutes(e: Evening) -> float:
    last = max((s.get("t", 0) for s in e.steps.values()), default=0)
    return round(e.about.get("minutes") or last / 60, 1)


def day(evenings: list[Evening], language: str) -> str:
    date = next((e.about["date"] for e in evenings if e.about.get("date")), "")[:10] or datetime.date.fromtimestamp((evenings[0].folder / "timeline.jsonl").stat().st_mtime).isoformat()
    y, m, d = date.split("-")
    return f"{int(d)}/{int(m)}/{y}" if language == "vi" else date


def cost(evenings: list[Evening], language: str, editor: float | None = None) -> str:
    t = words_for(language)
    usd = sum((e.about.get("usd") or 0) + (e.judged.get("usd") or 0) for e in evenings) + (editor or 0)
    text = f"{usd:.2f} $" if usd >= 0.01 else "0.01 $"
    open_ = [who(evenings, i, language) for i, e in enumerate(evenings) if e.speaks and e.about.get("why") == "cut off" and e.about.get("usd") is None]
    rest = f"; {t['unknown_cost'].format(who=', '.join(open_))}" if open_ else ""
    if not usd:
        return rest.removeprefix("; ") or t["free"]
    text = text.replace(".", ",") if language == "vi" else text
    text = t["about"].format(usd=text) if any(e.about.get("usd_about") and e.about.get("usd") for e in evenings) else text
    return (t["plan"] if any(e.about.get("mind") in ("claude", "codex", "antigravity") for e in evenings) else t["usd"]).format(usd=text) + rest


def best_words(e: Evening, language: str, most: int) -> list[dict]:
    """The player's own sentences for the page, each with the picture that belongs to it: {"words", "original", "picture"}."""
    said: dict[int, dict] = {}
    for s in e.judged.get("sentences", []):                             # of several entries for one sentence the first with a picture
        if e.after_the_end(e.steps.get(s.get("step") or -1, {})):
            continue
        if s["n"] not in said or s.get("picture") and not said[s["n"]].get("picture"):
            said[s["n"]] = s
    chosen = [(said[q["n"]], q.get("say", "")) for q in e.judged.get("quotes", []) if q["n"] in said]
    if not chosen:
        chosen = [(s, "") for s in said.values() if s["class"] != "contradicted"][-most:]
    out, used = [], set()
    for s, translated in chosen[:most]:
        translated = "" if e.language == language else translated        # he spoke the owner's language: his own words, not smoothed ones
        photo = next((p for p in (s.get("picture"), e.picture_near(s["step"]) if s.get("step") else None, s.get("glued")) if p and p not in used and e.picture(p)), None)
        used.add(photo)
        out.append({"words": translated or s["words"], "original": s["words"] if translated else "", "picture": photo})
    left = [p["number"] for p in e.pictures if p["number"] not in used and e.picture(p["number"])]
    for one in out:                                                     # a quote without a picture of its own gets one of the evening
        if one["picture"] is None and left:
            one["picture"] = left.pop(len(left) // 2)
    return out


def sights(e: Evening, language: str, most: int = 3) -> list[dict]:
    """Pictures of an evening nobody tells about, evenly over its time and every sight once, each with a line about when it was taken: {"words", "picture"}."""
    t, out = words_for(language), []
    for p in [p for p in e.pictures if e.picture(p["number"])]:
        step = e.steps.get(p["n"], {})
        window = step.get("window_after", "") if step else ""
        menu = window or step.get("stopped_by") == "window"
        words = t["in_window"].format(window=window) if window else t["in_menu"] if menu else t["at_first"] if p["n"] <= 1 else t["outside"].format(time=number(max(0.1, step.get("t", 0) / 60), language))
        if words not in [o["words"] for o in out]:
            out.append({"words": words, "picture": p["number"]})
    return out if len(out) <= most else [out[round(i * (len(out) - 1) / (most - 1))] for i in range(most)]


def label(f: dict, language: str) -> str:
    """Who noted it, and how much that is worth. "Checked" is said only of what a witness has compared with the record; a rule may be wrong about what it saw."""
    t, judged = words_for(language), [i for i in f["items"] if i["from"] != "rule"]
    proof = "seen" if any(i["sure"] for i in judged) else ("rule" if f["sure"] else "doubt") if any(i["from"] == "rule" for i in f["items"]) else "impression"
    return f"{', '.join(f['who'])}; {t[proof]}"


def back_line(e: Evening, language: str) -> str:
    t, back = words_for(language), e.judged.get("back") or {}
    reason = (back.get("line") or "").strip().rstrip(".")
    return t[back.get("answer", "unknown")] + (f". {reason[:1].upper()}{reason[1:]}" if reason else "")


def refused(sentence: dict) -> bool:
    """The witness looked and found no proof or the opposite. A sentence it forgot is no lie."""
    return sentence["class"] in ("contradicted", "no evidence") and not sentence.get("not_judged")


def notices(evenings: list[Evening], language: str) -> list[str]:
    """What makes an evening worth less than it looks. Stands above everything else."""
    t, out = words_for(language), []
    slow = [i for i, e in enumerate(evenings) if e.choked]
    for i, e in enumerate(evenings):
        name = who(evenings, i, language)
        begins = name[:1].upper() + name[1:]
        end = e.about.get("server_end") or {}
        if end:
            out.append(t["gone_" + end["kind"]].format(who=name, line=end.get("line", "").rstrip(".")))
        elif e.about.get("broke") is not None:
            out.append(t["closed"].format(who=name))
        out += [t["cut" if e.speaks else "cut_wordless"].format(who=name)] if e.about.get("why") == "cut off" else []
        out += [t["stayed"].format(who=begins)] if e.steps and e.numbers["stayed"] and not e.speaks else []
        longest = (e.about.get("decide") or {}).get("longest") or 0
        if i in slow and not e.speaks:
            out.append(t["slow_wordless"].format(who=name, n=round((e.about.get("slow") or 0) + (e.about.get("lost") or 0))))
            slow.remove(i)
        elif longest > 30 and len(slow) == 1 and i in slow:
            out.append(t["slow"].format(who=name, n=round(longest)))
            slow.remove(i)                                              # said already, with its number
    return out + ([t["slowly"].format(who=", ".join(who(evenings, i, language) for i in slow))] if slow else [])


def small_print(evenings: list[Evening], gone: list[str], language: str, editor: float | None = None) -> list[str]:
    t = words_for(language)
    left_out = len({(i, s["n"]) for i, e in enumerate(evenings) for s in e.judged.get("sentences", []) if refused(s)})
    out = [t["gone"].format(list="; ".join(line.rstrip(".") for line in gone))] if gone else []
    out += [t["by_builder"]] if any(e.about.get("independent") is False for e in evenings) else []
    silent = [(who(evenings, i, language), in_numbers(e.numbers, language)) for i, e in enumerate(evenings) if not e.speaks]
    out += [t["wordless_line"].format(numbers=silent[0][1])] if silent else []
    out += [f"{name[:1].upper()}{name[1:]}: {numbers}" for name, numbers in silent[1:]]
    out.append(t["part"] + (" " + t["dropped"].format(n=left_out) if left_out else ""))
    ended = lambda e: t["why"].get(e.about.get("why") or e.end.get("why", ""), t["ended"])      # noqa: E731
    out.append(f"{t['all']}: " + "; ".join(f"{who(evenings, i, language)}, {t['played'].format(minutes=number(minutes(e), language))}, {ended(e)}" for i, e in enumerate(evenings)) + ". " + t["cost"].format(cost=cost(evenings, language, editor)))
    return out


def as_text(evenings: list[Evening], trouble: list[dict], fun: list[dict], gone: list[str], name: str, language: str, editor: float | None = None) -> str:
    t = words_for(language)
    lines = [t["title"].format(name=name or t["server"]), t["lead"].format(evenings=plural(t["evening"], len(evenings)), date=day(evenings, language)), *notices(evenings, language), ""]
    for i, e in enumerate(evenings):
        if e.speaks:
            age = (e.about.get("character") or {}).get("age")
            quotes = " ... ".join(f"\"{q['words']}\"" for q in best_words(e, language, 2))
            lines += [f"{who(evenings, i, language)}{', ' + t['years'].format(n=age) if age else ''}, {t['played'].format(minutes=number(minutes(e), language))}: {quotes}"]
            lines += [f"  {t['wanted'].format(text=e.judged['wanted'])}"] if e.judged.get("wanted") else []
            lines += [f"  {t['last']} \"{e.about['last_words']}\""] if e.about.get("last_words") else []
    lines += ["", t["repair"].upper()] if lines[-1] else [t["repair"].upper()]
    lines += [f"{n}. {t[f['kind']]}: {f['line']} ({label(f, language)})" for n, f in enumerate(trouble[:MOST_TROUBLE], 1)] or [t["none_repair"]]
    lines += [t["more"].format(n=len(trouble) - MOST_TROUBLE, file="report.html")] if len(trouble) > MOST_TROUBLE else []
    lines += ["", t["fun"].upper()]
    lines += [f"- {f['line']} ({', '.join(f['who'])})" for f in fun[:MOST_FUN]] or [t["none_fun" if any(e.speaks for e in evenings) else "no_opinion"]]
    speaking = [(i, e) for i, e in enumerate(evenings) if e.speaks]
    lines += ["", f"{t['back']} " + " ".join(f"{who(evenings, i, language)}: {back_line(e, language)}." for i, e in speaking)] if speaking else []
    return "\n".join([*lines, "", *small_print(evenings, gone, language, editor), t["details"].format(file="report.html")]) + "\n"


STYLE = """
:root{color-scheme:light dark;--paper:#fbfaf7;--ink:#1d1b18;--soft:#5f5a52;--line:#dcd7cd;--broken:#b3261e;--confusing:#8a5a00;--ugly:#7a3f86;--boring:#4a5a68;--fun:#1f6b46;--gap:1.5rem}
@media (prefers-color-scheme:dark){:root{--paper:#161513;--ink:#efebe3;--soft:#aba498;--line:#38342e;--broken:#ff8a7e;--confusing:#f0b84a;--ugly:#d9a3e6;--boring:#a9bccb;--fun:#7fd1a4}}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:1rem/1.55 system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans",sans-serif}
main{max-width:72rem;margin:0 auto;padding:2.25rem 1.25rem 3rem}
h1{font-size:1.9rem;line-height:1.2;margin:0;letter-spacing:-.01em;text-wrap:balance}
h2{font-size:1.2rem;line-height:1.3;margin:0}
p{margin:0}
a{color:inherit;text-underline-offset:.2em}
.lead{margin:.5rem 0 0;color:var(--soft);max-width:62ch}
.lead a{color:var(--ink);font-weight:600}
.notice{margin:.9rem 0 0;padding-left:.9rem;border-left:3px solid var(--confusing);max-width:68ch}
.players{display:grid;gap:var(--gap) 2.25rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,26rem),1fr));margin:1.75rem 0 2.25rem}
.many{grid-template-columns:repeat(auto-fit,minmax(min(100%,18rem),1fr))}
.players header p{color:var(--soft);font-size:.92rem}
.shots{display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin:.75rem 0 .75rem}
.shots:has(figure:only-child){grid-template-columns:minmax(0,1fr)}
.silent .shots{grid-template-columns:repeat(auto-fit,minmax(min(100%,12rem),1fr))}
figure{margin:0}
img{display:block;width:100%;height:auto;background:var(--line)}
figcaption{margin-top:.5rem;font-size:1rem;line-height:1.45}
figcaption small{color:var(--soft)}
.about{font-size:.92rem;color:var(--soft)}
.about b{color:var(--ink);font-weight:600}
.lists{display:grid;gap:2.25rem;grid-template-columns:minmax(0,3fr) minmax(0,2fr);border-top:2px solid var(--ink);padding-top:1.25rem}
ol,ul{list-style:none;margin:.5rem 0 0;padding:0}
li{display:grid;grid-template-columns:1.6rem minmax(0,1fr) 8.5rem;gap:0 .9rem;padding:.8rem 0;border-bottom:1px solid var(--line)}
li:last-child{border-bottom:0}
ul li{grid-template-columns:minmax(0,1fr) 8.5rem}
.n{color:var(--soft);font-variant-numeric:tabular-nums}
.kind{font-weight:700;margin-right:.35rem}
.broken .kind{color:var(--broken)}.confusing .kind{color:var(--confusing)}.ugly .kind{color:var(--ugly)}.boring .kind{color:var(--boring)}
#fun h2{color:var(--fun)}
.who{display:block;margin-top:.15rem;color:var(--soft);font-size:.88rem}
details{align-self:start}
summary{cursor:zoom-in;list-style:none}
summary::-webkit-details-marker{display:none}
summary:focus-visible,a:focus-visible{outline:3px solid var(--fun);outline-offset:2px}
li:has(details[open]) details{grid-column:1/-1;margin-top:.75rem}
details[open] summary{cursor:zoom-out}
.less summary{cursor:pointer;padding:.8rem 0;color:var(--soft);text-decoration:underline;text-underline-offset:.2em}
footer{margin-top:2rem;border-top:1px solid var(--line);padding-top:1rem;color:var(--soft);font-size:.88rem;max-width:80ch}
footer p+p{margin-top:.4rem}
@media (max-width:52rem){.lists{grid-template-columns:minmax(0,1fr)}h1{font-size:1.55rem}main{padding-top:1.5rem}}
@media (max-width:30rem){li{grid-template-columns:1.4rem minmax(0,1fr) 5.5rem}ul li{grid-template-columns:minmax(0,1fr) 5.5rem}}
@media print{:root{--paper:#fff;--ink:#000}main{padding:0}}
""".strip()


def as_page(evenings: list[Evening], trouble: list[dict], fun: list[dict], gone: list[str], name: str, language: str, editor: float | None = None) -> str:
    """One file that opens anywhere: no script, nothing from outside, the pictures inside."""
    t, e_ = words_for(language), html.escape
    kept: dict[tuple, str] = {}

    def image(index: int, number_: int, words: str) -> str:
        path = evenings[index].picture(number_)
        if path is None:
            return ""
        if (index, number_) not in kept:
            kept[index, number_] = base64.b64encode(small(path)).decode()
        return f'<img alt="{e_(words[:160], quote=True)}" src="data:image/jpeg;base64,{kept[index, number_]}">'

    speaking = [i for i, e in enumerate(evenings) if e.speaks]
    players = []
    for i in speaking:
        e = evenings[i]
        age = (e.about.get("character") or {}).get("age")
        shots = "".join(f"<figure>{image(i, q['picture'], q['words']) if q['picture'] else ''}<figcaption>“{e_(q['words'])}”" + (f' <small lang="{e.language}" title="{e_(q["original"], quote=True)}">({t["translated"]})</small>' if q["original"] else "") + "</figcaption></figure>"
                        for q in best_words(e, language, 2 if len(speaking) <= 2 else 1))
        facts = [f"<p>{e_(t[key].format(text=e.judged[key]))}</p>" for key in ("thinks", "wanted") if e.judged.get(key)]
        facts += [f"<p>{e_(t['last'])} “{e_(e.about['last_words'])}”</p>"] if e.about.get("last_words") else []
        title = e_(who(evenings, i, language)) + (f", {t['years'].format(n=age)}" if age else "")
        players.append(f'<article><header><h2>{title}</h2><p>{e_((e.about.get("character") or {}).get("kind") or "")}{", " if (e.about.get("character") or {}).get("kind") else ""}{t["played"].format(minutes=number(minutes(e), language))}</p></header>'
                       f'<div class="shots">{shots}</div><div class="about">{"".join(facts)}<p><b>{t["back"]}</b> {e_(back_line(e, language))}.</p></div></article>')

    silent = []
    for i in [i for i, e in enumerate(evenings) if not e.speaks]:
        shown, called = sights(evenings[i], language), who(evenings, i, language)
        if shown:
            shots = "".join(f"<figure>{image(i, s['picture'], s['words'])}<figcaption>{e_(s['words'])}</figcaption></figure>" for s in shown)
            silent.append(f'<article class="silent"><header><h2>{e_(called[:1].upper() + called[1:])}</h2><p>{t["played"].format(minutes=number(minutes(evenings[i]), language))}</p></header><div class="shots">{shots}</div></article>')

    def entry(f: dict, n: int | None) -> str:
        shot = image(*f["photo"], f["line"]) if f["photo"] else ""
        kind = f'<span class="kind">{t[f["kind"]]}</span>' if n else ""
        return (f'<li class="{f["kind"]}">' + (f'<span class="n">{n}</span>' if n else "") + f'<div>{kind}{e_(f["line"])}<span class="who">{e_(label(f, language) if n else ", ".join(f["who"]))}</span></div>'
                + (f'<details><summary aria-label="{t["picture"]}">{shot}</summary></details>' if shot else "") + "</li>")
    repair = "".join(entry(f, n) for n, f in enumerate(trouble[:MOST_TROUBLE], 1))
    joy = "".join(entry(f, None) for f in fun[:MOST_FUN])
    rest = "".join(entry(f, n) for n, f in enumerate(trouble[MOST_TROUBLE:], MOST_TROUBLE + 1))
    more = f'<details class="less"><summary>{t["less"].format(n=len(trouble) - MOST_TROUBLE)}</summary><ol>{rest}</ol></details>' if rest else ""
    title = t["title"].format(name=name or t["server"])
    counts = [(where, plural(t[words], len(some))) for where, words, some in (("repair", "repair_n", trouble), ("fun", "fun_n", fun)) if some]
    first = ", ".join(f'<a href="#{where}">{words if n else words[:1].upper() + words[1:]}</a>' for n, (where, words) in enumerate(counts))
    lead = (first + ". " if first else "") + e_(t["lead"].format(evenings=plural(t["evening"], len(evenings)), date=day(evenings, language)))
    above = "".join(f'<p class="notice">{e_(line)}</p>' for line in notices(evenings, language))
    return "\n".join([
        "<!doctype html>", f'<html lang="{language}">', f'<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e_(title)}</title><style>{STYLE}</style></head>', "<body><main>",
        f'<header><h1>{e_(title)}</h1><p class="lead">{lead}</p>{above}</header>', f'<section class="players{" many" if len(players) > 2 else ""}">{"".join(players)}</section>' if players else "", f'<section class="players">{"".join(silent)}</section>' if silent else "",
        f'<div class="lists"><section id="repair"><h2>{t["repair"]}</h2>' + (f"<ol>{repair}</ol>{more}" if repair else f'<p class="about">{e_(t["none_repair"])}</p>') + "</section>",
        f'<section id="fun"><h2>{t["fun"]}</h2>' + (f"<ul>{joy}</ul>" if joy else f'<p class="about">{e_(t["none_fun" if speaking else "no_opinion"])}</p>') + "</section></div>",
        "<footer>" + "".join(f"<p>{e_(line)}</p>" for line in small_print(evenings, gone, language, editor)) + "</footer>", "</main></body></html>"]) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="player_report.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("evening", nargs="+", help="folders of evenings, the witness should have seen them")
    parser.add_argument("--to", required=True, metavar="FOLDER")
    parser.add_argument("--language", default="en")
    parser.add_argument("--project", metavar="FOLDER", help="for the name on the page")
    parser.add_argument("--before", metavar="REPORT.JSON", help="the report before the repair: says what nobody met again")
    parser.add_argument("--mind", default="claude")
    parser.add_argument("--model", default=None, help="default: sonnet for claude")
    parser.add_argument("--no-model", action="store_true", help="put together by rules only")
    a = parser.parse_args(argv)
    try:
        page = report([Path(f) for f in a.evening], Path(a.to), a.language, a.project, None if a.no_model else a.mind, a.model, Path(a.before) if a.before else None)
        say((page.parent / "report.txt").read_text(encoding="utf-8"))
        say(str(page))
        return 0
    except Stop as error:
        print(error.problem + (f"\n  -> {error.do}" if error.do else ""), file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
