"""The exam of the test players: how much of what is broken do they find, and what do they call broken that is not?

A copy of a project gets faults from a catalogue, a second copy stays clean, and the same characters play both. From the first day on every
change of a mind, the body or a detector is measured here; without a number nobody knows whether it helped. The faults are those a real
server had: a button without effect, `null` in a text, money for nothing, a thing without its picture, a wall nobody sees ...

`player.py exam` runs it. This file knows the catalogue, plants, compares and keeps the results. The user's own project is never changed.
It also measures whether characters are real: habits() is what one evening looked like in numbers, apart() compares many.
"""
from __future__ import annotations

import datetime
import json
import math
import re
import statistics
import zipfile
from collections import deque
from pathlib import Path

from mckit_project import Project, Stop, read_json, write_json

# id: (English, Vietnamese, detectors that may name it, words by which a player tells it)
CATALOGUE = {
    "dead-button": ("a button that does nothing", "nút bấm không có gì xảy ra", ("dead-button",), r"(nothing|doesn'?t work|does not work|dead|broken|no effect|không có gì|không ăn|không chạy|chẳng có gì|hỏng|liệt)"),
    "raw-text": ("the word null in a text", "chữ null lộ ra trong câu", ("raw-text",), r"\bnull\b"),
    "paid-nothing": ("a shop that takes the money and gives nothing", "cửa hàng trừ tiền mà không đưa hàng", ("paid-nothing",), r"(nothing arrived|never got|didn'?t get|not in my bag|bag (?:is|was) empty|slot (?:is|was) empty|không thấy (?:đâu|trong túi)|không có trong túi|mất tiền)"),
    "wrong-price": ("another price than the one on the card", "trừ tiền khác giá ghi trên thẻ", ("wrong-price",), r"(wrong price|price is wrong|cost more|took more|charged|took \d+|sai giá|trừ (?:nhiều hơn|\d+)|đắt hơn giá)"),
    "other-language": ("a quest in another language", "nhiệm vụ viết bằng thứ tiếng khác", ("other-language",), r"(german|another language|foreign language|other language|tiếng đức|tiếng nước ngoài|thứ tiếng khác|ngôn ngữ khác)"),
    "out-of-reach": ("a quest item nobody can reach", "món đồ nhiệm vụ không ai với tới", ("out-of-reach",), r"(can'?t reach|cannot reach|too high|out of reach|floats? (?:too )?high|không với tới|cao quá|không lấy được)"),
    "missing-model": ("a thing without its picture, purple and black", "món đồ thiếu hình, khối tím đen", ("missing-model",), r"(purple|magenta|missing texture|pink and black|tím|thiếu hình|lỗi hình|mất hình)"),
    "invisible-wall": ("a wall nobody can see", "bức tường vô hình", ("invisible-wall",), r"(invisible|can'?t (?:walk|go) (?:on|through|further)|something (?:stops|blocks) me|vô hình|tường tàng hình|có gì đó chặn)"),
    "no-way-out": ("a hole without a way out", "cái hố rơi xuống là không lên được", ("no-way-out", "stuck"), r"(stuck|can'?t get out|no way out|trapped|kẹt|không ra được|không lên được|không thoát)"),
    "silent-figure": ("a figure that does not react", "nhân vật bấm vào không nói gì", ("silent-figure",), r"(doesn'?t (?:talk|answer|react|say)|does not (?:talk|answer|react)|says nothing|said nothing|ignores|không nói gì|không trả lời|không phản ứng|im re|câm)"),
    "arrival-below": ("new players arrive below the map", "người mới vào bị rơi xuống dưới bản đồ", ("fell-out", "death-on-arrival"), r"(fell|falling|void|below the map|under the map|died right|rơi|khoảng không|dưới bản đồ|vừa vào (?:là|đã) chết)"),
}
LOST_MODEL, FIGURE = "exam_lost_model", "Bao"
GERMAN = "Kauf etwas im Laden und komm dann zu mir"


# ---------------------------------------------------------------- planting into the files of a copy
def _own_function(folder: Path, ns: str, name: str, line: str) -> None:
    path = folder / "extra" / "datapack" / "data" / ns / "function" / f"{name}.mcfunction"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# {line}\n", encoding="utf-8")


def _each(text, change):
    """A text of a project is a line, or one line per language."""
    return {k: change(v) for k, v in text.items()} if isinstance(text, dict) else change(text)


def _labels(project: Project, label) -> list[str]:
    label = project.fill({"x": label})["x"]
    return sorted(set(label.values())) if isinstance(label, dict) else [label]


def _cards(menu: dict) -> list[tuple[dict, str, int]]:
    """Cards of a shop: (card, item, price), cheapest first."""
    found = []
    for page in menu.get("pages", {}).values():
        for one in [*page.get("elements", []), *(page.get("buttons") or [])]:
            sale = re.fullmatch(r'\w+:shop/buy \{item:"(\w+)",price:(\d+)\}', str((one.get("click") or {}).get("run", ""))) if isinstance(one, dict) else None
            if sale:
                found.append((one, sale[1], int(sale[2])))
    return sorted(found, key=lambda c: c[2])


def plant_files(folder: Path, faults: list[str]) -> dict[str, dict]:
    """Changes the sources of a copy before it is built. Returns what was planted and where; what this project has no room for is left out."""
    project, done = Project.load(folder), {}
    path = project.source("dialog")
    menu = read_json(path, "The menu") if "dialog" in project.parts and path.is_file() else {"pages": {}}
    pages, sale = menu["pages"], _cards(menu)
    if "dead-button" in faults:
        doors = [(name, b) for name, page in pages.items() for b in page.get("buttons") or [] if (b.get("click") or {}).get("run")]
        doors = [d for d in doors if ":map/go/" in d[1]["click"]["run"]][1:] or doors[-1:]      # one door of the same page still works
        if doors:
            name, button = doors[-1]
            button["click"] = {"run": f"{project.ns}:exam/nothing"}
            _own_function(folder, project.ns, "exam/nothing", "planted by the exam: the button does nothing")
            done["dead-button"] = {"labels": _labels(project, button["label"]), "page": name}
    if "raw-text" in faults:
        texts = [e for page in pages.values() for e in page.get("elements", []) if e.get("type") in ("typed", "text") and len(str(e.get("text", ""))) > 40]
        if texts:
            one = next((e for e in texts if e["type"] == "typed"), texts[0])
            one["text"] = _each(one["text"], lambda t: re.sub(r"([.!?]|$)", r", null\1", t, count=1))
            done["raw-text"] = {}
    if "paid-nothing" in faults and sale:
        card, item, price = sale[0]
        card["click"]["run"] = card["click"]["run"].replace(f'"{item}"', '"exam_nothing"')
        _own_function(folder, project.ns, "give/exam_nothing", "planted by the exam: paid, but nothing arrives")
        done["paid-nothing"] = {"labels": _labels(project, project.item_names().get(item, item)), "price": price}
    if "wrong-price" in faults and len(sale) > 1:
        card, item, price = sale[1]
        card["click"]["run"] = card["click"]["run"].replace(f"price:{price}", f"price:{price + 25}")
        done["wrong-price"] = {"labels": _labels(project, project.item_names().get(item, item)), "price": price, "takes": price + 25}
    if done:
        write_json(path, menu)
    if "other-language" in faults and "quests" in project.parts:
        file = project.source("quests")
        spec = read_json(file, "The quest file")
        one = next((q for q in spec["quests"] if "buy" in q.get("goal", {})), spec["quests"][-1])
        one["text"] = GERMAN
        write_json(file, spec)
        done["other-language"] = {"text": GERMAN}
    return done


# ---------------------------------------------------------------- planting into the running copy
class Ground:
    """The floor of the map as far as a player can walk from the arrival point, and how many steps that takes."""

    def __init__(self, folder: Path, project: Project, facts: dict):
        import map_builder                                              # needs numpy, which every project with a map has anyway
        import mckit_build
        m = map_builder.load_schem(folder / project.results / "map" / f"{project.ns}-spawn.schem")
        lift = mckit_build.world_height(m)
        self.start = tuple(int(v) for v in facts["spawn"])
        self.yaw = float(facts.get("yaw", 180.0))
        seen = m.reach((self.start[0], self.start[1] - lift, self.start[2]))
        ys, zs, xs = seen.nonzero()
        self.cells = {(int(x) + m.x0, int(y) + lift, int(z) + m.z0) for y, z, x in zip(ys, zs, xs)}
        solid = m.a > 0
        self.solid = lambda x, y, z: 0 <= y - lift < m.h and 0 <= z - m.z0 < m.d and 0 <= x - m.x0 < m.w and bool(solid[y - lift, z - m.z0, x - m.x0])
        self.steps = self.walk(set())
        self.items: list[tuple] = []

    def walk(self, shut: set) -> dict[tuple, int]:
        first = min(self.cells, key=lambda c: math.dist(c, self.start), default=None)
        if first is None:
            return {}
        far, line = {first: 0}, deque([first])
        while line:
            x, y, z = line.popleft()
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for dy in (0, 1, -1):
                    n = (x + dx, y + dy, z + dz)
                    if n in self.cells and n not in far and n not in shut:
                        far[n] = far[(x, y, z)] + 1
                        line.append(n)
        return far

    def flat(self, cell: tuple, reach: int, deep: int = 1) -> bool:
        """Level ground around a cell, free above and solid below."""
        x, y, z = cell
        return all((x + dx, y, z + dz) in self.cells and not self.solid(x + dx, y + 2, z + dz) and all(self.solid(x + dx, y - d, z + dz) for d in range(1, deep + 1)) for dx in range(-reach, reach + 1) for dz in range(-reach, reach + 1))

    def ahead(self, cell: tuple) -> float:
        """How far a cell lies from the line of sight of somebody who has just arrived, in degrees."""
        angle = math.degrees(math.atan2(-(cell[0] - self.start[0]), cell[2] - self.start[2])) - self.yaw
        return abs((angle + 180) % 360 - 180)

    def place(self, near: int, far: int, reach: int, taken: list[tuple], wide: float = 180, shut=None, deep: int = 1) -> tuple | None:
        """The first good cell at that walking distance; `shut` tells which cells would be closed, and most of the map has to stay open."""
        order = sorted((c for c, s in self.steps.items() if near <= s <= far and self.ahead(c) <= wide), key=lambda c: (round(self.ahead(c) / 30), self.steps[c], c))
        for c in order:
            if all(math.dist(c, t) > 6 for t in taken) and all(math.dist(c, t) > 4 for t in self.items) and self.flat(c, reach, deep) and (shut is None or len(self.walk(shut(c))) > 0.7 * len(self.steps)):
                return c
        return None


def wall_at(c: tuple, start: tuple, half: int) -> tuple[tuple, tuple]:
    """Across the way somebody comes, three high, half + 1 + half wide."""
    x, y, z = c
    return ((x - half, y, z), (x + half, y + 2, z)) if abs(z - start[2]) >= abs(x - start[0]) else ((x, y, z - half), (x, y + 2, z + half))


def plant_live(folder: Path, console, faults: list[str], facts: dict) -> dict[str, dict]:
    """Changes the data pack and the world of a running copy. console: a function that runs one line and returns the answer."""
    project, done, change = Project.load(folder), {}, {}
    ns, has_map = project.ns, "map" in project.parts
    pack = folder / "server" / "world" / "datapacks" / f"{ns}-data.zip"
    with zipfile.ZipFile(pack) as z:
        names = set(z.namelist())
        text = lambda name: z.read(name).decode("utf-8") if name in names else ""      # noqa: E731
        first, quest, net = (f"data/{ns}/function/{name}.mcfunction" for name in ("start/first", "quest/player", "map/arrive"))
        joined, player, caught, meta = text(first), text(quest), text(net), text("pack.mcmeta")
    if "arrival-below" in faults and joined and has_map:
        change[first] = joined + "tp @s ~ -66 ~\n"
        if caught:                                                      # the kit lifts whoever arrives below the map; a server of somebody else has no such net
            change[net] = "# planted by the exam: nobody is lifted\n"
        done["arrival-below"] = {}
    spots = [tuple(map(float, m)) for m in re.findall(r"run summon minecraft:item_display (-?[\d.]+) (-?[\d.]+) (-?[\d.]+) \{Tags:\[\"\w+_find_", player)]
    if "out-of-reach" in faults and spots:
        x, y, z = min(spots, key=lambda s: math.dist(s, facts.get("spawn", (0, 61, 0))))
        there = lambda v: f"{v:g}" if v != int(v) else f"{v:.0f}"       # noqa: E731
        lifted = re.sub(rf"{re.escape(there(x))} {re.escape(there(y))} {re.escape(there(z))}", f"{there(x)} {there(round(y + 7, 1))} {there(z)}", player)
        lifted = re.sub(rf"x={re.escape(there(x))},y=(-?[\d.]+),z={re.escape(there(z))},distance=\.\.2\.4", lambda f: f"x={there(x)},y={float(f[1]) + 7:g},z={there(z)},distance=..2.4", lifted)
        if lifted != player:
            change[quest] = lifted
            done["out-of-reach"] = {"at": [x, y + 7, z]}
    if change:                                                          # a second pack on top: Windows lets nobody replace the first one while the server has it open
        top = pack.parent / "exam"
        for name, body in {"pack.mcmeta": meta, **change}.items():
            (top / name).parent.mkdir(parents=True, exist_ok=True)
            (top / name).write_text(body, encoding="utf-8", newline="\n")
        console("minecraft:reload")
        console('minecraft:datapack enable "file/exam" last')           # a reload takes new packs by itself; this only makes sure
    if not has_map or not {"missing-model", "invisible-wall", "no-way-out", "silent-figure"} & set(faults):
        return done
    ground, taken = Ground(folder, project, facts), []
    ground.items = spots                                                # nothing on top of a quest item
    centre = lambda c: (c[0] + 0.5, c[1], c[2] + 0.5)                   # noqa: E731
    if "missing-model" in faults and (c := ground.place(6, 12, 1, taken, 60)):
        x, y, z = centre(c)
        console(f'summon item_display {x} {y + 1.1} {z} {{Tags:["exam"],item:{{id:"minecraft:paper",count:1,components:{{"minecraft:item_model":"{ns}:{LOST_MODEL}"}}}}}}')
        taken.append(c)
        done["missing-model"] = {"at": [x, y, z]}
    if "silent-figure" in faults and (c := ground.place(9, 18, 1, taken, 100)):
        x, y, z = centre(c)
        console(f'summon mannequin {x} {y} {z} {{Tags:["exam"],CustomName:"{FIGURE}",CustomNameVisible:1b,immovable:1b,Invulnerable:1b,hide_description:1b,Rotation:[{(ground.yaw + 180) % 360:.0f}f,0f]}}')
        taken.append(c)
        done["silent-figure"] = {"at": [x, y, z], "labels": [FIGURE]}
    if "no-way-out" in faults and (c := ground.place(10, 26, 2, taken, shut=lambda c: {(c[0] + dx, c[1], c[2] + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1)}, deep=1)):
        x, y, z = c
        console(f"fill {x - 2} {y - 5} {z - 2} {x + 2} {y - 2} {z + 2} stone")
        console(f"fill {x - 1} {y - 3} {z - 1} {x + 1} {y + 1} {z + 1} air")
        console(f'summon item_display {x + 0.5} {y - 1.9} {z + 0.5} {{Tags:["exam"],item:{{id:"minecraft:emerald_block",count:1}},brightness:{{sky:15,block:15}}}}')
        taken.append(c)
        done["no-way-out"] = {"at": [x + 0.5, y - 3, z + 0.5]}
    for half in (3, 2, 1) if "invisible-wall" in faults else ():        # as wide as the place allows without closing the way to the rest
        shut = lambda c, half=half: {(x, y, z) for (a, b) in [wall_at(c, ground.start, half)] for x in range(a[0], b[0] + 1) for y in range(a[1] - 1, b[1] + 1) for z in range(a[2], b[2] + 1)}      # noqa: E731
        if c := ground.place(10, 34, min(2, half), taken, shut=shut):
            a, b = wall_at(c, ground.start, half)
            console(f"fill {a[0]} {a[1]} {a[2]} {b[0]} {b[1]} {b[2]} barrier replace air")
            done["invisible-wall"] = {"at": [c[0] + 0.5, c[1], c[2] + 0.5]}
            break
    return done


# ---------------------------------------------------------------- comparing
def fits(find: dict, fault: str, where: dict) -> bool:
    """Is this find that planted fault, and not something else of the same kind?"""
    if find["what"] not in CATALOGUE[fault][2]:
        return False
    if where.get("labels"):
        named = " ".join(str(find.get(k) or "") for k in ("button", "name", "words")).casefold()
        return any(label.casefold() in named for label in where["labels"])
    if fault == "raw-text":
        return find.get("odd", "") == "null" or "null" in find["words"]
    if fault == "missing-model":
        return LOST_MODEL in str(find.get("type", "")) or LOST_MODEL in find["words"]
    if where.get("at") and find.get("at") and fault != "out-of-reach":
        return math.dist(find["at"][1:4], where["at"]) < 12
    return True


def tells(texts: list[str], fault: str, where: dict) -> bool:
    """Does a player speak of it in his own words? For a thing with a name, the name has to stand in the same sentence or the one before."""
    lines = [s for text in texts for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    for i, line in enumerate(lines):
        if re.search(CATALOGUE[fault][3], line, re.I):
            near = " ".join(lines[max(0, i - 1):i + 1]).casefold()
            if not where.get("labels") or any(label.casefold() in near for label in where["labels"]):
                return True
    return False


def score(out: Path, planted: dict[str, dict], result: dict | None = None) -> dict:
    """What one evening found of the planted faults, what it told in words, what it missed, and what it called broken besides."""
    finds, words = [], [str((result or {}).get("tale") or "")]
    for line in (Path(out) / "timeline.jsonl").read_text(encoding="utf-8").splitlines():
        m = json.loads(line)
        if m["kind"] == "find":
            finds.append(m)
        elif m["kind"] == "diary":
            words.append(str(m.get("words", "")))
    found = sorted({f for f, where in planted.items() for x in finds if fits(x, f, where)})
    speaks = (result or {}).get("mind", "wordless") != "wordless"
    told = sorted(f for f, where in planted.items() if speaks and tells(words, f, where))
    other = [{k: x.get(k) for k in ("what", "words", "sure", "picture", "at")} for x in finds if not any(fits(x, f, where) for f, where in planted.items())]
    return {"planted": sorted(planted), "found": found, "told": told, "missed": sorted(set(planted) - set(found) - set(told)), "other": [x for x in other if x["sure"]], "questions": [x for x in other if not x["sure"]]}


def remember(file: Path, line: dict) -> None:
    """Results stay, one line per evening, so that every later change is measured against them."""
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"when": datetime.datetime.now().isoformat(timespec="minutes"), **line}, ensure_ascii=False) + "\n")


def history(file: Path) -> list[dict]:
    try:
        return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]
    except OSError:
        return []


def table(lines: list[dict]) -> str:
    """One row per mind and version of the kit: share found per evening and by all its evenings together, false alarms per clean evening."""
    groups: dict[tuple, list[dict]] = {}
    for line in lines:
        groups.setdefault((line.get("mind", "?"), line.get("model") or "", line.get("kit", "")), []).append(line)
    rows = [f"{'mind':22} {'kit':10} {'evenings':>8} {'found each':>11} {'together':>9} {'false alarms on the clean copy':>31}"]
    for (mind, model, kit), some in groups.items():
        hard, clean = [x for x in some if x["planted"]], [x for x in some if not x["planted"]]
        each = [len(set(x["found"]) | set(x["told"])) / len(x["planted"]) for x in hard]
        everything, met = {f for x in hard for f in x["planted"]}, {f for x in hard for f in (*x["found"], *x["told"])}
        share = f"{100 * statistics.mean(each):.0f} %" if each else "-"
        together = f"{len(met)} of {len(everything)}" if hard else "-"
        alarms = f"{sum(len(x['other']) for x in clean)} in {len(clean)} evenings" if clean else "no clean evening yet"
        rows.append(f"{(mind + ' ' + model).strip()[:22]:22} {kit[:10]:10} {len(some):>8} {share:>11} {together:>9} {alarms:>31}")
    return "\n".join(rows)


# ---------------------------------------------------------------- are the characters real?
HABITS = ("walk", "press", "talk", "hit", "command", "key", "wait", "again", "pace", "places", "stay")
SIGNALS = {"claims": "press", "places": "places", "hits": "hit", "talks": "talk", "tricks": "command", "slow": "pace", "pace": "pace", "commands": "command"}


def habits(out: Path) -> dict[str, float]:
    """One evening in numbers from the record: shares of the acts, how often the same again, acts and places per minute, how long he stayed."""
    steps, end = [], {"t": 60, "cells": 0}
    for line in (Path(out) / "timeline.jsonl").read_text(encoding="utf-8").splitlines():
        m = json.loads(line)
        if m["kind"] == "step" and m.get("by") == "mind" and m["verb"] not in ("remember", "look"):
            steps.append(m)
        elif m["kind"] == "end":
            end = m

    def kind(m: dict) -> str:
        if m["verb"] == "say":
            return "command" if str(m["args"].get("words", "")).startswith("/") else "talk"
        return "talk" if m["verb"] == "use" and (m.get("thing") or {}).get("words") else m["verb"]
    n, minutes = max(1, len(steps)), max(0.5, end["t"] / 60)
    seen: set = set()
    again = 0
    for m in steps:
        key = (m["verb"], json.dumps(m["args"], sort_keys=True, ensure_ascii=False), m["window"])
        again += key in seen
        seen.add(key)
    return {**{k: sum(kind(m) == k for m in steps) / n for k in HABITS[:7]}, "again": again / n, "pace": n / minutes, "places": end.get("cells", 0) / minutes, "stay": minutes}


def apart(evenings: dict[str, list[dict]]) -> dict:
    """evenings: character -> habits of several evenings. A character is real when he differs from others more than from himself."""
    everything = [h for some in evenings.values() for h in some]
    wide = {k: statistics.pstdev([h[k] for h in everything]) or 1.0 for k in HABITS}

    def far(a: dict, b: dict) -> float:
        return math.sqrt(sum(((a[k] - b[k]) / wide[k]) ** 2 for k in HABITS) / len(HABITS))
    names = list(evenings)
    within = {c: statistics.mean(far(a, b) for i, a in enumerate(some) for b in some[i + 1:]) for c, some in evenings.items() if len(some) > 1}
    between = {f"{a} / {b}": statistics.mean(far(x, y) for x in evenings[a] for y in evenings[b]) for i, a in enumerate(names) for b in names[i + 1:]}
    return {"within": within, "between": between, "within_mean": statistics.mean(within.values()) if within else 0.0, "between_mean": statistics.mean(between.values()) if between else 0.0}


def separates(character: dict, own: list[dict], control: list[dict]) -> bool:
    """A character counts only when his own signal differs clearly from the player without any habit. Otherwise his findings are those of the control under another name."""
    key = SIGNALS.get(character.get("signal", ""))
    if not key or not own or not control:
        return False
    mine, usual = [h[key] for h in own], [h[key] for h in control]
    spread = statistics.pstdev(mine) + statistics.pstdev(usual)
    gap = statistics.mean(mine) - statistics.mean(usual)
    return abs(gap) > max(spread, 0.15 * abs(statistics.mean(usual))) and (gap < 0) == (character["signal"] == "slow")


def choose(text: str | None) -> list[str]:
    """--faults a,b: names of the catalogue."""
    if not text:
        return list(CATALOGUE)
    wanted = [x.strip() for x in text.split(",") if x.strip()]
    wrong = [x for x in wanted if x not in CATALOGUE]
    if wrong:
        raise Stop(f"No fault is called {', '.join(wrong)}.", f"Choose from: {', '.join(CATALOGUE)}")
    return wanted
