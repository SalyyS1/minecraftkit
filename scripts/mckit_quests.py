"""Quests without a plugin: find things on the map, buy or bring something, defeat something.

quests/quests.json describes them; the build adds the functions, a page in the dialogs, a line on the HUD and the texts.
State per player in scores: q_ID 0 running, 1 finished, 2 paid; n_ID the progress. Every click is checked on the server.
"""
from __future__ import annotations

import json
import math
import re

from mckit_presets import LOST
from mckit_project import Project, Stop, command, read_json, slug

KINDS = ("find", "buy", "bring", "defeat")
ENEMY = {"spring": ("silverfish", "silverfish", "bọ bạc"), "summer": ("drowned", "drowned", "xác chết đuối"), "autumn": ("zombie", "zombies", "thây ma"), "winter": ("stray", "strays", "bộ xương băng"), "desert": ("husk", "husks", "xác khô"),
         "pirate": ("pillager", "pillagers", "cướp"), "undead": ("skeleton", "skeletons", "bộ xương"), "infernal": ("wither_skeleton", "wither skeletons", "bộ xương héo"), "arcane": ("vex", "vexes", "yêu tinh"), "tech": ("husk", "rogue machines", "cỗ máy nổi loạn"),
         "cyberpunk": ("vindicator", "gang members", "tên du đãng"), "royal": ("vindicator", "traitors", "kẻ phản nghịch"), "jungle": ("spider", "spiders", "con nhện"), "sakura": ("vindicator", "bandits", "tên cướp"), "undersea": ("drowned", "drowned", "xác chết đuối"), "neutral": ("zombie", "zombies", "thây ma")}


def lost_thing(preset: dict) -> tuple[str, str, str, str]:
    """(id, drawing, English, Vietnamese) of what the first quest hides on the map. It is made for the quest: nobody sells it."""
    draw, en, vi = preset.get("lost") or LOST[preset["name"]]
    return slug(en), draw, en, vi


def starter(project: Project, preset: dict, T, count: int | None = None) -> dict:
    """The first quests. count: how many the wish asks for; without one there are three."""
    mob, en, vi = ENEMY.get(preset["name"], ENEMY["neutral"])
    quests = []
    if "map" in project.parts:
        thing = lost_thing(preset)[0]
        mine = thing in project.item_names()                               # quests that were added to an older pack look for emeralds
        name = lambda x: f"{{item:{thing}}}" if mine else "ngọc lục bảo" if x == "vi" else "emerald"
        quests.append({"id": "find", "icon": "gem", "title": T("Lost treasures", "Kho báu thất lạc"), "text": T(f"Find 5: {name('en')}", f"Tìm 5 món: {name('vi')}"), "hint": T("Follow the sparks, reward 60 coins", "Đi theo đốm sáng, thưởng 60 xu"),
                       "guide": True, "goal": {"find": thing if mine else "minecraft:emerald", "count": 5}, "reward": {"coins": 60}})
    if "pack" in project.parts:
        quests.append({"id": "buy", "icon": "bag", "title": T("First deal", "Khách mở hàng"), "text": T("Buy one thing in the shop", "Mua một món ở cửa hàng"), "hint": T("Press G, then Shop, reward 30 coins", "Bấm G, chọn Cửa hàng, thưởng 30 xu"), "goal": {"buy": 1}, "reward": {"coins": 30}})
    else:
        quests.append({"id": "bring", "icon": "bag", "title": T("A small favour", "Giúp một tay"), "text": T("Bring 3 loaves of bread", "Mang tới 3 ổ bánh mì"), "hint": T("Press G, then Quests, reward 30 coins", "Bấm G, chọn Nhiệm vụ, thưởng 30 xu"), "goal": {"bring": "minecraft:bread", "count": 3}, "reward": {"coins": 30}})
    quests.append({"id": "defeat", "icon": "skull", "title": T("Trouble at the edge", "Rắc rối ngoài rìa"), "text": T(f"Defeat 3 {en}", f"Đánh bại 3 {vi}"), "hint": T("Press G, then Quests to go there, reward 90 coins", "Bấm G, chọn Nhiệm vụ để tới đó, thưởng 90 xu"),
                   "on_click": True, "goal": {"defeat": f"minecraft:{mob}", "count": 3}, "reward": {"coins": 90, **({"item": preset["arms"][1][0]} if "pack" in project.parts else {})}})
    return {"quests": quests[:count or None]}


def load(project: Project) -> list[dict]:
    """The checked quests with their texts per language."""
    path = project.source("quests")
    if "quests" not in project.parts or not path.is_file():
        return []
    spec = project.fill(read_json(path, "The quest file"))
    quests, seen = spec.get("quests"), set()

    def bad(where, problem):
        raise Stop(f"{where} in {path}: {problem}", "Compare it with the quest section of references/project-workflow.md.")
    if not isinstance(quests, list) or not quests:
        bad("quests", "needs a list with at least one quest")
    if len(quests) > 9:
        bad("quests", "at most nine at a time")
    out = []
    for q in quests:
        where = f"quest {q.get('id')!r}"
        if not re.fullmatch(r"[a-z0-9_]{1,16}", str(q.get("id", ""))) or q["id"] in seen:
            bad(where, "every quest needs an id of its own: a-z 0-9 _, at most 16 characters")
        seen.add(q["id"])
        goal = q.get("goal") or {}
        kind = next((k for k in KINDS if k in goal), None)
        if kind is None or set(goal) - {kind, "count", "at", "places"}:
            bad(where, f"goal has one of {', '.join(KINDS)}, with count and, for the place, at or places")
        count = goal.get("count", goal[kind] if kind == "buy" else 1)
        if not isinstance(count, int) or not 1 <= count <= (8 if kind == "find" else 64):
            bad(where, f"count is a number from 1 to {8 if kind == 'find' else 64}")
        if kind == "defeat" and not re.fullmatch(r"(minecraft:)?[a-z_]+", str(goal[kind])):
            bad(where, "defeat takes the id of a mob, such as minecraft:zombie")
        for key in ("title", "text"):
            if not q.get(key):
                bad(where, f"has no {key}")
        out.append({"id": q["id"], "kind": kind, "what": goal[kind], "count": count, "at": goal.get("at"), "places": goal.get("places"), "icon": q.get("icon", "quest"), "title": q["title"], "text": q["text"], "hint": q.get("hint"), "guide": bool(q.get("guide")) and kind == "find", "on_click": bool(q.get("on_click")) and kind == "defeat", "reward": q.get("reward", {})})
    if "dialog" not in project.parts:
        raise Stop("Quests need the dialog part: the quest page and the rewards are there.", f"Add it: {command('add dialog')}")
    if any(q["kind"] == "find" for q in out) and "map" not in project.parts:
        raise Stop("A find quest needs the map part, because the things lie on the map.", f"Add it with {command('add map')}, or use buy, bring or defeat.")
    return out


def pages(project: Project, quests: list[dict], spec: dict) -> None:
    """Quest pages for the dialog description, three quests on each, and a way to them when the description has none."""
    from dialog_kit import measure
    ns, T = project.ns, lambda en, vi: {x: vi if x == "vi" else en for x in project.languages}
    have = spec.setdefault("pages", {})
    groups = [quests[i:i + 3] for i in range(0, len(quests), 3)]
    word = {0: T("active", "đang làm"), 1: T("CLAIM", "NHẬN"), 2: T("done", "xong")}
    for n, group in enumerate(groups):
        name = "quests" if n == 0 else f"quests_{n + 1}"
        if name in have:
            continue
        elements = []
        if any(q["kind"] in ("find", "defeat") for q in group):          # both lie somewhere on the map, and nobody else says where
            elements.append({"type": "text", "x": 18, "y": 43, "w": 264, "align": "center", "text": T("Click a quest: it shows you the way", "Bấm vào nhiệm vụ để được chỉ đường")})
        for i, q in enumerate(group):
            y = 60 + 36 * i
            click = {"find": {"run": f"{ns}:quest/way_{q['id']}"}, "buy": {"open": "shop"} if "shop" in have else None, "bring": {"run": f"{ns}:quest/bring_{q['id']}"}, "defeat": {"run": f"{ns}:quest/fight_{q['id']}"}}.get(q["kind"])
            coins = q["reward"].get("coins", 0)
            states = []
            for state, look in enumerate(("page", "accent", "locked")):
                line = {x: f"{project.text(q['text'], x)}" + (f"  +{coins}" if coins else "") for x in project.languages}
                go = click if state == 0 else {"run": f"{ns}:quest/claim_{q['id']}"} if state == 1 else None
                states.append({"elements": [{"type": "card", "w": 264, "h": 32, "look": look}, {"type": "icon", "icon": q["icon"], "x": 9, "y": 10}, {"type": "text", "x": 27, "y": 6, "w": 160, "font": "pixel", "text": q["title"]},
                                            {"type": "text", "x": 27, "y": 18, "w": 230, "text": line}, {"type": "text", "x": 188, "y": 6, "w": 68, "align": "right", "font": "pixel", "text": word[state]}],
                               "plain": {x: f"» {project.text(q['title'], x)}: {line[x]} ({word[state][x]})" for x in project.languages}, **({"click": go} if go else {})})
            elements.append({"type": "state", "x": 18, "y": y, "score": f"{ns}.q_{q['id']}", "states": states, "preview": min(i, 1)})
            end = 45 + max(measure(project.text(q["title"], x), "pixel") for x in project.languages)
            start = max(128, end + 5)                                    # behind the title, in front of the word at the right
            wide = min(58, 269 - max(measure(w, "pixel") for state in word.values() for w in state.values()) - start)
            if q["count"] > 1 and wide >= 20:
                elements.append({"type": "bar", "x": start, "y": y + 7, "w": wide, "h": 6, "score": f"{ns}.n_{q['id']}", "max": q["count"], "steps": q["count"], "ramp": "theme_glow", "plain": False, "preview": min(2, q["count"])})
        buttons = [{"label": T("Back", "Quay lại"), "icon": "left", "width": 110, "click": {"open": next(iter(have), "quests") if n == 0 else "quests"}}]
        if n + 1 < len(groups):
            buttons.append({"label": T("More", "Xem tiếp"), "icon": "right", "width": 110, "click": {"open": f"quests_{n + 2}"}})
        have[name] = {"title": T("Quests", "Nhiệm Vụ"), "size": [300, 206], "elements": elements, "columns": len(buttons), "buttons": buttons}
    if '"open": "quests"' not in json.dumps({k: v for k, v in have.items() if not k.startswith("quests")}):
        page = next((p for k, p in have.items() if any(e.get("type") == "portrait" for e in p.get("elements", [])) and len(p.get("buttons", [])) < 2), None)
        page = page or next(p for k, p in have.items() if not k.startswith("quests"))
        width = max((b.get("width", 150) for b in page.get("buttons", [])), default=150)
        page.setdefault("buttons", []).insert(0, {"label": T("Any work for me?", "Có nhiệm vụ gì không?"), "icon": "quest", "width": width, "click": {"open": "quests"}})


def track_lines(project: Project, quests: list[dict]) -> list[dict]:
    """HUD line per value of the score track: 0 nothing, then for each quest its progress 0..count and "finished"."""
    out = [{x: "" for x in project.languages}]
    for q in quests:
        out += [{x: f"{project.text(q['title'], x)}  {n}/{q['count']}" for x in project.languages} for n in range(q["count"] + 1)]
        out.append({x: f"{project.text(q['title'], x)}: " + ("nhận thưởng" if x == "vi" else "get your reward") for x in project.languages})
    return out


def hint_lines(project: Project, quests: list[dict]) -> list[dict]:
    """The second line for the same values: where to look and what it brings. A quest without "hint" has none."""
    out = [{x: "" for x in project.languages}]
    for q in quests:
        out += [{x: project.text(q["hint"], x) if q.get("hint") else "" for x in project.languages}] * (q["count"] + 1)
        out.append({x: ("Bấm G, chọn Nhiệm vụ" if x == "vi" else "Press G, then Quests") if q.get("hint") else "" for x in project.languages})
    return out


SECOND_LINE = {"quest_hint": [0, 0, 4, 18]}                             # a place of its own in the shader, below the line at the top left


def hud_part(project: Project, quests: list[dict]) -> dict:
    """Ready text at the top left of the screen, for pack_kit's HUD. Its width is zero in every language: the spaces are translated too."""
    import core_shader_kit as s
    hints = hint_lines(project, quests)
    kit = s.Kit(json.loads(s.compose({"hud_anchor": {"slots": SECOND_LINE} if any(q.get("hint") for q in quests) else {}})[0][s.MANIFEST]))
    looks = [kit._styled("", tint, "none", 0, "top_left", "actionbar") for tint in ("white", "gold")]
    below = {k: v for k, v in kit._styled("", "silver" if "silver" in kit.palette else "gray", "none", 0, "quest_hint", "actionbar").items() if k != "text"} if any(q.get("hint") for q in quests) else {}
    states, step = [{"text": ""}], 1
    for q in quests:
        for n in range(q["count"] + 2):
            look = {k: v for k, v in looks[n == q["count"] + 1].items() if k != "text"}
            states.append({"text": "", "extra": [{"translate": f"{project.ns}.track.{step}", **look}, {"translate": f"{project.ns}.space.{step}", "font": s.FONT},
                                                *([{"translate": f"{project.ns}.hint.{q['id']}{'_done' * (n > q['count'])}", **below}, {"translate": f"{project.ns}.hint_space.{q['id']}{'_done' * (n > q['count'])}", "font": s.FONT}] if any(hints[step].values()) else [])]})
            step += 1
    return {"id": "quest", "channel": "actionbar", "states": states, "source": f"score:{project.ns}.track", "max": len(states) - 1}


def words(project: Project, quests: list[dict]) -> dict[str, dict]:
    """Language keys: titles for the chat and the HUD lines with their widths."""
    if not quests:
        return {}
    import core_shader_kit as s
    out = {"quest.done": {"en": "Quest finished! Click here for your reward.", "vi": "Xong nhiệm vụ! Bấm vào đây để nhận thưởng."}, "quest.not_yet": {"en": "Not finished yet", "vi": "Chưa xong nhiệm vụ này"},
           "quest.missing": {"en": "You do not have enough of it with you", "vi": "Bạn chưa mang đủ"}, "quest.near": {"en": "They are still there", "vi": "Bọn chúng vẫn còn ở đó"},
           "quest.way": {"en": "Follow the sparks. They fly to the nearest one.", "vi": "Hãy đi theo những đốm sáng. Chúng bay về phía món gần nhất."}}
    every = lambda value: {x: project.text(value, x) for x in dict.fromkeys([*project.languages, "en"])}
    for q in quests:
        out[f"quest.{q['id']}"] = every(q["title"])
    for i, line in enumerate(track_lines(project, quests)):
        if i:
            out[f"track.{i}"] = every(line)
            out[f"space.{i}"] = {x: s.space(-s.text_width(t)) for x, t in every(line).items()}
    lines, at = hint_lines(project, quests), 1
    for q in quests:
        for name, line in ((q["id"], lines[at]), (f"{q['id']}_done", lines[at + q["count"] + 1])) if q.get("hint") else ():
            out[f"hint.{name}"] = every(line)
            out[f"hint_space.{name}"] = {x: s.space(-s.text_width(t)) for x, t in every(line).items()}
        at += q["count"] + 2
    return out


PAUSE = 40                                                              # half seconds without sparks between two showings
SPARKS = ["# From the eyes towards the place this was called with.", *(f"particle minecraft:end_rod ^ ^-0.4 ^{1.5 + .8 * k:g} 0 0 0 0 1 force @s" for k in range(9))]


def lead(ns: str, quest: str, places: list[tuple]) -> list[str]:
    """Runs twice a second for a player who asked for the way: which place is the nearest one he has not found, and sparks towards it."""
    n = lambda name: f"#{name} {ns}.tmp"
    lines = ["# Twice a second after a click on the quest. The nearest place is the one with the smallest dx * dx + dz * dz.", f"scoreboard players remove @s {ns}.w_{quest} 1", f"scoreboard players set {n('near')} 0", f"scoreboard players set {n('best')} 2147483647",
             *(f"execute store result score {n('p' + a)} run data get entity @s Pos[{axis}]" for a, axis in (("x", 0), ("z", 2)))]
    for k, (x, _, z) in enumerate(places, 1):
        for a, v in (("x", x), ("z", z)):
            lines += [f"scoreboard players set {n(a)} {int(v // 1)}", f"scoreboard players operation {n(a)} -= {n('p' + a)}", f"scoreboard players operation {n(a)} *= {n(a)}"]
        missing = f"execute if score @s {ns}.f_{quest}_{k} matches 0"
        lines += [f"scoreboard players operation {n('x')} += {n('z')}", f"{missing} if score {n('x')} < {n('best')} run scoreboard players set {n('near')} {k}", f"{missing} run scoreboard players operation {n('best')} < {n('x')}"]
    return lines + [f"execute if score {n('near')} matches {k} anchored eyes facing {x:g} {y:g} {z:g} run function {ns}:quest/sparks" for k, (x, y, z) in enumerate(places, 1)]


def functions(project: Project, quests: list[dict], map_facts: dict | None, pack: dict | None) -> dict[str, list[str]]:
    """Function name -> lines."""
    ns, f = project.ns, {}
    if not quests:
        return f
    spots = (map_facts or {}).get("spots", [])
    marks = (map_facts or {}).get("marks", {})
    where = {}
    free = list(spots)
    for q in quests:
        if q["kind"] == "find":
            wanted = [slug(p) for p in q["places"] or []]
            unknown = [p for p in wanted if p not in marks]
            if unknown:
                raise Stop(f"Quest {q['id']} names places that the map does not have: {', '.join(unknown)}.", 'Set them in map/spawn.py: m.marks["name"] = (x, y, z), or leave "places" out and free spots are used.')
            where[q["id"]] = [marks[p] for p in wanted][:q["count"]] or [free.pop(0) for _ in range(min(q["count"], len(free)))]
            if len(where[q["id"]]) < q["count"]:
                raise Stop(f"Quest {q['id']} wants {q['count']} places, the map has room for {len(where[q['id']])}.", "Use a smaller count, or name places of your own.")
        elif q["kind"] == "defeat" and map_facts:
            if q["at"] and slug(q["at"]) not in marks:
                raise Stop(f"Quest {q['id']} fights at {q['at']!r}, but the map has no such place.", 'Set it in map/spawn.py with m.marks["name"] = (x, y, z), or leave "at" out.')
            if q.get("on_click") and not q["at"] and free:                    # the loneliest place: enemies near the stalls kill newcomers who only look round
                free.sort(key=lambda s: min((math.dist(s, v) for v in marks.values()), default=0))
            where[q["id"]] = [marks[slug(q["at"])]] if q["at"] else [free.pop()] if free else [marks["spawn"]]
    text = lambda key, fallback, **more: {"translate": f"{ns}.{key}", "fallback": fallback, **more}
    js = lambda v: json.dumps(v, ensure_ascii=True, separators=(",", ":"))
    point = lambda v: f"{v[0]:g} {v[1]:g} {v[2]:g}"
    box = lambda v, r: f"x={v[0]:g},y={v[1]:g},z={v[2]:g},distance=..{r}"

    def stack(what):
        """An item for a display or a clear test: (stack as entity data, predicate for clear)."""
        name = str(what)
        stacks = (pack or {}).get("stacks", {})
        if name in stacks:
            return json.dumps(stacks[name]), f"*[minecraft:custom_data~{{{ns}:{{id:{json.dumps(name)}}}}}]"
        if ":" not in name and stacks:
            raise Stop(f"The quests use the item {name!r}, which the pack does not have.", f"Items of the pack: {', '.join(k for k in stacks if '/' not in k)}. Vanilla items are written minecraft:bread.")
        name = name if ":" in name else f"minecraft:{name}"
        return json.dumps({"id": name, "count": 1}), name
    load_lines = [f"scoreboard objectives add {ns}.{o} dummy" for o in ("coins", "bought", "track", "tmp")]
    player = ["# Twice a second for every player."]
    base, track = 1, []
    for q in quests:
        i, n = q["id"], q["count"]
        load_lines += [f"scoreboard objectives add {ns}.q_{i} dummy", f"scoreboard objectives add {ns}.n_{i} dummy"]
        begin = [f"scoreboard players set @s {ns}.q_{i} 0", f"scoreboard players set @s {ns}.n_{i} 0"]
        if q["kind"] == "defeat":
            mob = str(q["what"]).removeprefix("minecraft:")
            load_lines += [f"scoreboard objectives add {ns}.k_{i} minecraft.killed:minecraft.{mob}", f"scoreboard objectives add {ns}.b_{i} dummy"]
            begin += [f"scoreboard players add @s {ns}.k_{i} 0", f"scoreboard players operation @s {ns}.b_{i} = @s {ns}.k_{i}"]
        if q["kind"] == "buy":
            load_lines.append(f"scoreboard objectives add {ns}.b_{i} dummy")
            begin += [f"scoreboard players add @s {ns}.bought 0", f"scoreboard players operation @s {ns}.b_{i} = @s {ns}.bought"]
        f[f"quest/begin_{i}"] = begin
        player.append(f"execute unless score @s {ns}.q_{i} matches 0.. run function {ns}:quest/begin_{i}")
        running = f"execute if score @s {ns}.q_{i} matches 0"
        if q["kind"] == "find":
            shown, _ = stack(q["what"])
            load_lines.append(f"scoreboard objectives add {ns}.w_{i} dummy")
            f[f"quest/way_{i}"] = ["# A click on the quest: for twenty seconds sparks fly to the nearest thing that is still missing.", f"execute unless score @s {ns}.q_{i} matches 0 run return 0", f"function {ns}:ui/close",
                                   f"scoreboard players set @s {ns}.w_{i} 40", "tellraw @s " + js(text("quest.way", "Follow the sparks. They fly to the nearest one.", color=project.colour("glow")))]
            if q.get("guide"):                                                   # four seconds of sparks at once and after every pause, without a click
                begin.append(f"scoreboard players set @s {ns}.w_{i} 8")
                player += [f"{running} if score @s {ns}.w_{i} matches ..0 run scoreboard players remove @s {ns}.w_{i} 1", f"{running} if score @s {ns}.w_{i} matches ..-{PAUSE} run scoreboard players set @s {ns}.w_{i} 8"]
            player.append(f"{running} if score @s {ns}.w_{i} matches 1.. run function {ns}:quest/lead_{i}")
            f[f"quest/lead_{i}"], f["quest/sparks"] = lead(ns, i, [(float(int(v[0] // 1)) + .5, v[1] + .9, float(int(v[2] // 1)) + .5) for v in where[i]]), SPARKS
            for k, v in enumerate(where[i], 1):
                v = (float(int(v[0] // 1)) + .5, v[1], float(int(v[2] // 1)) + .5)
                high = (v[0], v[1] + .9, v[2])
                load_lines.append(f"scoreboard objectives add {ns}.f_{i}_{k} dummy")
                begin.append(f"scoreboard players set @s {ns}.f_{i}_{k} 0")
                tag = f"{ns}_find_{i}_{k}"
                player += [f"execute if entity @s[{box(v, 40)}] unless entity @e[type=minecraft:item_display,tag={tag}] run summon minecraft:item_display {point(high)} {{Tags:[\"{tag}\"],item:{shown},billboard:\"vertical\",brightness:{{sky:15,block:15}},transformation:{{translation:[0f,0f,0f],left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],scale:[0.8f,0.8f,0.8f]}}}}",
                           f"{running} if score @s {ns}.f_{i}_{k} matches 0 run particle minecraft:end_rod {point(high)} 0.25 0.5 0.25 0.01 3 normal @s",
                           f"{running} if score @s {ns}.f_{i}_{k} matches 0 if entity @s[{box(v, 2.4)}] run function {ns}:quest/found_{i}_{k}"]
                f[f"quest/found_{i}_{k}"] = [f"scoreboard players set @s {ns}.f_{i}_{k} 1", f"scoreboard players add @s {ns}.n_{i} 1", "playsound minecraft:block.amethyst_block.chime player @s ~ ~ ~ 1 1.4",
                                             "tellraw @s " + js(["", text(f"quest.{i}", project.text(q["title"]), color=project.colour("glow")), "  ", {"score": {"name": "@s", "objective": f"{ns}.n_{i}"}}, f"/{n}"])]
        elif q["kind"] in ("buy", "defeat"):
            source = "bought" if q["kind"] == "buy" else f"k_{i}"
            player += [f"{running} run scoreboard players operation @s {ns}.n_{i} = @s {ns}.{source}", f"{running} run scoreboard players operation @s {ns}.n_{i} -= @s {ns}.b_{i}"]
        if q["kind"] == "defeat" and i in where:
            v = where[i][0]
            tag = f"{ns}_foe_{i}"
            asked = f" if score @s {ns}.go_{i} matches 1" if q.get("on_click") else ""
            player.append(f"{running}{asked} if entity @s[{box(v, 9)}] unless entity @e[tag={tag},{box(v, 40)}] run function {ns}:quest/foes_{i}")
            if asked:
                load_lines.append(f"scoreboard objectives add {ns}.go_{i} dummy")
            spread = [(3, 0), (-3, 0), (0, -3), (2, 2), (-2, 2), (2, -2)]
            f[f"quest/foes_{i}"] = ["# As many as are still needed, at most six at a time. The button on the head keeps the sun from burning them.",
                                    f"scoreboard players set #left {ns}.tmp {n}", f"scoreboard players operation #left {ns}.tmp -= @s {ns}.n_{i}",
                                    *(f'execute if score #left {ns}.tmp matches {k + 1}.. positioned {point(v)} positioned ~{dx} ~ ~{dz} run summon {"minecraft:" + str(q["what"]).removeprefix("minecraft:")} ~ ~0.2 ~ {{Tags:["{tag}"],PersistenceRequired:1b,equipment:{{head:{{id:"minecraft:stone_button",count:1}}}},drop_chances:{{head:0f}}}}' for k, (dx, dz) in enumerate(spread[:min(6, n)]))]
            f[f"quest/fight_{i}"] = [f"execute unless score @s {ns}.q_{i} matches 0 run return 0", *([f"scoreboard players set @s {ns}.go_{i} 1"] if asked else []), f"function {ns}:ui/close", f"tp @s {point(v)}"]
        elif q["kind"] == "defeat":
            f[f"quest/fight_{i}"] = [f"function {ns}:ui/close"]
        if q["kind"] == "bring":
            _, test = stack(q["what"])
            f[f"quest/bring_{i}"] = ["# Counted and taken by the server in one step.", f"execute unless score @s {ns}.q_{i} matches 0 run return 0", f"execute store result score @s {ns}.tmp run clear @s {test} 0",
                                     f"execute unless score @s {ns}.tmp matches {n}.. run return run tellraw @s " + js(text("quest.missing", "You do not have enough of it with you", color="red")),
                                     f"clear @s {test} {n}", f"scoreboard players set @s {ns}.n_{i} {n}", f"scoreboard players set @s {ns}.q_{i} 1", f"function {ns}:quest/claim_{i}"]
        player += [f"execute if score @s {ns}.n_{i} matches {n + 1}.. run scoreboard players set @s {ns}.n_{i} {n}", f"{running} if score @s {ns}.n_{i} matches {n}.. run function {ns}:quest/done_{i}"]
        f[f"quest/done_{i}"] = [f"scoreboard players set @s {ns}.q_{i} 1", "playsound minecraft:ui.toast.challenge_complete player @s ~ ~ ~ 0.6 1.2",
                                "tellraw @s " + js(text("quest.done", "Quest finished! Click here for your reward.", color=project.colour("glow"), bold=True, click_event={"action": "run_command", "command": f"trigger {ns}.menu set 5"}))]
        reward = q["reward"]
        give = []
        if reward.get("coins"):
            give.append(f"scoreboard players add @s {ns}.coins {int(reward['coins'])}")
        if reward.get("item"):
            stack(reward["item"])
            give.append(f"function {ns}:give/{reward['item']}" if reward["item"] in (pack or {}).get("stacks", {}) else f"give @s {reward['item'] if ':' in reward['item'] else 'minecraft:' + reward['item']} {int(reward.get('count', 1))}")
        f[f"quest/claim_{i}"] = ["# A click can come at any time: only a finished quest that was not paid yet is paid.", f"execute unless score @s {ns}.q_{i} matches 1 run return run tellraw @s " + js(text("quest.not_yet", "Not finished yet", color="red")),
                                 f"scoreboard players set @s {ns}.q_{i} 2", *give, "playsound minecraft:entity.player.levelup player @s ~ ~ ~ 0.7 1.3", f'function {ns}:ui/open {{page:"quests"}}']
        track.append((i, base, n))
        base += n + 2
    player.append(f"scoreboard players set @s {ns}.track 0")
    for i, start, n in reversed(track):                                   # the first quest that is not paid yet ends up on the HUD
        player += [f"execute if score @s {ns}.q_{i} matches 0 run scoreboard players operation @s {ns}.track = @s {ns}.n_{i}", f"execute if score @s {ns}.q_{i} matches 0 run scoreboard players add @s {ns}.track {start}",
                   f"execute if score @s {ns}.q_{i} matches 1 run scoreboard players set @s {ns}.track {start + n + 1}"]
    f["quest/load"] = [*dict.fromkeys(load_lines), f"schedule function {ns}:quest/loop 10t replace"]
    f["quest/loop"] = [f"schedule function {ns}:quest/loop 10t replace", f"execute as @a at @s run function {ns}:quest/player"]
    f["quest/player"] = player
    f["quest/reset"] = ["# For testing: all quests from the start.", *(f"scoreboard players reset @s {ns}.q_{q['id']}" for q in quests)]
    return f
