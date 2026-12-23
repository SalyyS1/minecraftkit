"""Pages that work without a plugin: a gift for every day and skills a player pays for.

`mckit add daily` and `mckit add skills` write extra/NAME/NAME.json. The functions beside it and the page in dialog/menu.json
are made from it, again at every build after the description changed. A page that a person redesigned is left alone.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from mckit_project import GAME_LANGUAGE, Project, Stop, command, digest, read_json, write_json

PAGES = ("daily", "skills")
HOW = ("add_value", "add_multiplied_base", "add_multiplied_total")
DAY = "0.0000115740740741"                                              # one second as a part of a day
TEXTS = {
    "daily.title": ("Daily Gift", "Điểm Danh"), "daily.label": ("Daily gift", "Điểm danh"), "daily.hint": ("One gift a day. Miss a day and it starts again.", "Mỗi ngày một quà, nghỉ một ngày là tính lại."),
    "daily.day": ("Day {0}", "Ngày {0}"), "daily.taken": ("taken", "đã nhận"), "daily.take": ("take it", "nhận quà"), "daily.wait": ("You had today's gift. Come back tomorrow!", "Hôm nay bạn đã nhận quà rồi. Mai quay lại nhé!"),
    "daily.got": ("Gift taken!", "Đã nhận quà!"),
    "skills.title": ("Skills", "Kỹ Năng"), "skills.label": ("Skills", "Kỹ năng"), "skills.coins": (" coins", " xu"), "skills.levels": (" levels", " cấp"), "skills.full": ("full", "tối đa"),
    "skills.max": ("This skill is at its highest level", "Kỹ năng này đã đạt cấp cao nhất"), "skills.poor_coins": ("Not enough coins", "Không đủ xu"), "skills.poor_levels": ("Not enough experience levels", "Không đủ cấp kinh nghiệm"),
    "skills.learned": ("Skill improved!", "Đã nâng cấp kỹ năng!"), "back": ("Back", "Quay lại"), "more": ("More", "Xem tiếp"),
}


def text(project: Project, key: str, *values):
    """One string, or one per language of the project."""
    en, vi = TEXTS[key]
    out = {x: (vi if x == "vi" else en).format(*values) for x in project.languages}
    return out if len(out) > 1 else next(iter(out.values()))


def message(project: Project, key: str, **look) -> str:
    """The text for chat and action bar: plain when the project has one language, otherwise in the language of the player."""
    value = text(project, key)
    body = {"text": value} if isinstance(value, str) else {"translate": f"{project.ns}.{key}", "fallback": value[project.languages[0]]}
    return json.dumps({**body, **look}, ensure_ascii=True, separators=(",", ":"))


# ---------------------------------------------------------------- the descriptions
def starter(project: Project, name: str) -> dict:
    T = lambda en, vi: en if project.languages == ["en"] else vi if project.languages == ["vi"] else {x: vi if x == "vi" else en for x in project.languages}
    money = "pack" in project.parts
    if name == "daily":
        thing = lambda item, count, icon, en, vi: {"item": item, "count": count, "icon": icon, "text": T(f"{count} {en}", f"{count} {vi}")}
        coins = lambda n, icon="coin": {"coins": n, "icon": icon, "text": T(f"{n} coins", f"{n} xu")}
        if money:
            gifts = [coins(20), thing("minecraft:bread", 8, "bread", "bread", "bánh mì"), coins(40, "coins"), thing("minecraft:iron_ingot", 6, "anvil", "iron", "thỏi sắt"), coins(60, "coins"), thing("minecraft:diamond", 2, "gem", "diamonds", "kim cương"),
                     {"coins": 150, "item": "trinket", "icon": "chest", "text": T("150 coins, treasure", "150 xu, bảo vật")} if "trinket" in project.item_names() else coins(150, "chest")]
        else:
            gifts = [thing("minecraft:bread", 8, "bread", "bread", "bánh mì"), thing("minecraft:torch", 16, "flame", "torches", "ngọn đuốc"), thing("minecraft:iron_ingot", 6, "anvil", "iron", "thỏi sắt"), thing("minecraft:golden_carrot", 8, "food", "carrots", "cà rốt"),
                     thing("minecraft:emerald", 4, "gem", "emeralds", "ngọc"), thing("minecraft:diamond", 2, "gem", "diamonds", "kim cương"), thing("minecraft:golden_apple", 3, "crown", "golden apples", "táo vàng")]
        return {"gifts": gifts}
    return {"pay": "coins" if money else "levels", "price": [100, 200, 300] if money else [5, 10, 15], "skills": [
        {"id": "life", "icon": "heart", "title": T("Life", "Sức sống"), "text": T("+2 hearts", "+2 tim"), "attribute": "max_health", "step": 4, "how": "add_value"},
        {"id": "speed", "icon": "bolt", "title": T("Speed", "Nhanh nhẹn"), "text": T("+8% speed", "Chạy nhanh +8%"), "attribute": "movement_speed", "step": 0.08, "how": "add_multiplied_base"},
        {"id": "dig", "icon": "pick", "title": T("Miner", "Thợ mỏ"), "text": T("Digs 20% faster", "Đào nhanh +20%"), "attribute": "block_break_speed", "step": 0.2, "how": "add_multiplied_base"},
        {"id": "strength", "icon": "sword", "title": T("Strength", "Sức mạnh"), "text": T("+1 damage", "+1 sát thương"), "attribute": "attack_damage", "step": 1, "how": "add_value"}]}


def bad(path: Path, where: str, problem: str):
    raise Stop(f"{where} in {path}: {problem}.", "Compare it with the section about pages without a plugin in references/project-workflow.md.")


def read(project: Project, name: str) -> dict:
    path = source(project, name)
    spec = read_json(path, "The description")
    items = project.item_names()
    if name == "daily":
        gifts = spec.get("gifts")
        if not isinstance(gifts, list) or len(gifts) != 7:
            bad(path, "gifts", "needs a list of exactly seven gifts, one per day")
        for i, g in enumerate(gifts, 1):
            where = f"gift {i}"
            if not isinstance(g, dict) or not g.get("text") or not (g.get("coins") or g.get("item")):
                bad(path, where, 'needs "text", and "coins" or "item"')
            if not isinstance(g.get("coins", 1), int) or not isinstance(g.get("count", 1), int) or g.get("coins", 1) < 1 or not 1 <= g.get("count", 1) <= 6400:
                bad(path, where, '"coins" and "count" are whole numbers above 0')
            if g.get("item") and ":" not in g["item"] and g["item"] not in items:
                bad(path, where, f'the pack has no item {g["item"]!r}; vanilla items are written minecraft:bread')
        return spec
    skills, price = spec.get("skills"), spec.get("price")
    if spec.get("pay") not in ("coins", "levels"):
        bad(path, "pay", 'is "coins" or "levels" (experience)')
    if not isinstance(price, list) or not 1 <= len(price) <= 5 or not all(isinstance(p, int) and p > 0 for p in price):
        bad(path, "price", "is a list of one to five whole numbers, the price of every level")
    if not isinstance(skills, list) or not 1 <= len(skills) <= 12:
        bad(path, "skills", "needs a list of one to twelve skills")
    for s in skills:
        where = f"skill {s.get('id')!r}"
        if not re.fullmatch(r"[a-z0-9_]{1,16}", str(s.get("id", ""))) or sum(s["id"] == x.get("id") for x in skills) > 1:
            bad(path, where, "every skill needs an id of its own: a-z 0-9 _, at most 16 characters")
        if not s.get("title") or not s.get("text"):
            bad(path, where, "needs title and text")
        if not re.fullmatch(r"(minecraft:)?[a-z_]+", str(s.get("attribute", ""))) or not isinstance(s.get("step"), (int, float)) or s.get("how", "add_value") not in HOW:
            bad(path, where, f'needs "attribute" (such as max_health), "step" (a number) and "how": {", ".join(HOW)}')
    return spec


# ---------------------------------------------------------------- functions
def pay(ns: str, gift: dict) -> list[str]:
    """What a gift gives."""
    lines = [f"scoreboard players add @s {ns}.coins {gift['coins']}"] if gift.get("coins") else []
    if gift.get("item"):
        lines += [f"give @s {gift['item']} {gift.get('count', 1)}"] if ":" in gift["item"] else [f"function {ns}:give/{gift['item']}"] * min(9, gift.get("count", 1))
    return lines


def daily_functions(project: Project, spec: dict) -> dict[str, list[str]]:
    ns, f, days = project.ns, {}, range(1, 8)
    f["load"] = ["# A data pack does not know the date. The stopwatch counts real time while the server runs, so a new day begins after 24 hours of it.",
                 "# A plugin that writes the date into #date (see the project's plugin) makes it the day of the calendar.",
                 *(f"scoreboard objectives add {ns}.{o} dummy" for o in ("day", "streak", "coins", "wait", *(f"gift_{k}" for k in days))), f"scoreboard players reset #date {ns}.day", f"stopwatch create {ns}:day"]
    f["today"] = [f"execute if score #date {ns}.day matches 1.. run return run scoreboard players operation #day {ns}.day = #date {ns}.day", f"execute store result score #day {ns}.day run stopwatch query {ns}:day {DAY}"]
    f["prepare"] = ["# Before the page opens: which gifts were taken, which one is ready. gift_N is 0 later, 1 ready, 2 taken.", f"function {ns}:daily/today",
                    f"execute unless score @s {ns}.day = @s {ns}.day run scoreboard players set @s {ns}.day -9", f"scoreboard players add @s {ns}.streak 0",
                    f"scoreboard players operation #gap {ns}.day = #day {ns}.day", f"scoreboard players operation #gap {ns}.day -= @s {ns}.day",
                    f"scoreboard players set @s {ns}.wait 0", f"execute if score #gap {ns}.day matches 0 run scoreboard players set @s {ns}.wait 1",
                    "# A missed day or a full week starts again.", f"execute unless score #gap {ns}.day matches 0..1 run scoreboard players set @s {ns}.streak 0", f"execute if score @s {ns}.wait matches 0 if score @s {ns}.streak matches 7.. run scoreboard players set @s {ns}.streak 0"]
    for k in days:
        f["prepare"] += [f"scoreboard players set @s {ns}.gift_{k} 0", f"execute if score @s {ns}.streak matches {k}.. run scoreboard players set @s {ns}.gift_{k} 2", f"execute if score @s {ns}.wait matches 0 if score @s {ns}.streak matches {k - 1} run scoreboard players set @s {ns}.gift_{k} 1"]
    f["claim"] = ["# A click can come at any time, so the day is checked here.", f"function {ns}:daily/prepare", f"execute if score @s {ns}.wait matches 1 run return run title @s actionbar {message(project, 'daily.wait', color='yellow')}",
                  f"scoreboard players add @s {ns}.streak 1", f"scoreboard players operation @s {ns}.day = #day {ns}.day", *(f"execute if score @s {ns}.streak matches {k} run function {ns}:daily/gift_{k}" for k in days),
                  "playsound minecraft:entity.player.levelup player @s ~ ~ ~ 0.7 1.4", f"title @s actionbar {message(project, 'daily.got', color='green')}", f'function {ns}:ui/open {{page:"daily"}}']
    for k, gift in enumerate(spec["gifts"], 1):
        f[f"gift_{k}"] = pay(ns, gift)
    f["next_day"] = ["# For testing: the player who runs it may take the next gift now.", f"scoreboard players remove @s {ns}.day 1"]
    f["reset"] = ["# For testing: from the first day.", f"scoreboard players reset @s {ns}.day", f"scoreboard players reset @s {ns}.streak"]
    return f


def skills_functions(project: Project, spec: dict) -> dict[str, list[str]]:
    ns, f, coins, top = project.ns, {}, spec["pay"] == "coins", len(spec["price"])
    ids = [s["id"] for s in spec["skills"]]
    f["load"] = [*(f"scoreboard objectives add {ns}.{o} dummy" for o in ("coins", "levels", "price", *(f"skill_{i}" for i in ids))), f"scoreboard objectives add {ns}.reborn minecraft.custom:minecraft.time_since_death", f"schedule function {ns}:skills/loop 1s replace"]
    f["loop"] = ["# A player who died comes back without the skills: they are put on again.", f"schedule function {ns}:skills/loop 1s replace", f"execute as @a[scores={{{ns}.reborn=1..60}}] run function {ns}:skills/apply"]
    f["prepare"] = ["# Before the page opens: numbers that are missing become 0.", f"scoreboard players add @s {ns}.coins 0", *(f"scoreboard players add @s {ns}.skill_{i} 0" for i in ids), f"execute store result score @s {ns}.levels run experience query @s levels"]
    purse = "coins" if coins else "levels"
    f["apply"] = ["# Every level is one modifier with a name of its own, so running this again changes nothing."]
    for s in spec["skills"]:
        i, what = s["id"], f"minecraft:{s['attribute'].removeprefix('minecraft:')}"
        f[f"learn_{i}"] = ["# A click can come at any time, so level and price are checked here.", f"function {ns}:skills/prepare", f"execute if score @s {ns}.skill_{i} matches {top}.. run return run title @s actionbar {message(project, 'skills.max', color='yellow')}",
                           *(f"execute if score @s {ns}.skill_{i} matches {n} run scoreboard players set #price {ns}.price {p}" for n, p in enumerate(spec["price"])),
                           f"execute if score @s {ns}.{purse} < #price {ns}.price run return run title @s actionbar {message(project, 'skills.poor_' + purse, color='red')}",
                           *([f"scoreboard players operation @s {ns}.coins -= #price {ns}.price"] if coins else [f"execute if score @s {ns}.skill_{i} matches {n} run experience add @s -{p} levels" for n, p in enumerate(spec["price"])]),
                           f"scoreboard players add @s {ns}.skill_{i} 1", f"function {ns}:skills/apply", "playsound minecraft:entity.player.levelup player @s ~ ~ ~ 0.7 1.2", f"title @s actionbar {message(project, 'skills.learned', color='green')}",
                           f'function {ns}:ui/open {{page:"{page_of(ids, i)}"}}']
        f["apply"] += [f"execute if score @s {ns}.skill_{i} matches {n}.. run attribute @s {what} modifier add {ns}:skill_{i}_{n} {s['step']:.6g} {s.get('how', 'add_value')}" for n in range(1, top + 1)]
    f["reset"] = ["# For testing: all skills away. Nothing is paid back.", *(line for s in spec["skills"] for line in (f"scoreboard players set @s {ns}.skill_{s['id']} 0", *(f"attribute @s minecraft:{s['attribute'].removeprefix('minecraft:')} modifier remove {ns}:skill_{s['id']}_{n}" for n in range(1, 6))))]
    return f


# ---------------------------------------------------------------- pages
def page_of(ids: list[str], skill: str) -> str:
    number = ids.index(skill) // 4
    return "skills" if number == 0 else f"skills_{number + 1}"


def back(project: Project, target: str, width: int = 110) -> dict:
    return {"label": text(project, "back"), "icon": "left", "width": width, "click": {"open": target}}


def line(project: Project, build) -> object:
    """build(language) as one text, or as one per language."""
    out = {x: build(x) for x in project.languages}
    return out if len(set(out.values())) > 1 else next(iter(out.values()))


def daily_pages(project: Project, spec: dict, home: str) -> dict[str, dict]:
    ns, one = project.ns, lambda key, x, *v: project.text(text(project, key, *v), x)
    elements: list = [{"type": "text", "x": 14, "y": 28, "w": 272, "align": "center", "text": text(project, "daily.hint")}]
    for k, gift in enumerate(spec["gifts"], 1):
        first = k <= 4
        w = 64 if k < 7 else 130
        x, y = 19 + 66 * ((k - 1) if first else (k - 5)), 42 if first else 97
        states = []
        for state, (look, icon, extra) in enumerate((("locked", gift.get("icon", "bag"), ""), ("accent", gift.get("icon", "bag"), "daily.take"), ("page", "check", "daily.taken"))):
            say = line(project, lambda q: ("» " if state == 1 else "") + f"{one('daily.day', q, k)}: {project.text(gift['text'], q)}" + (f" ({one(extra, q)})" if extra else ""))
            states.append({"elements": [{"type": "card", "w": w, "h": 53, "look": look}, {"type": "text", "x": 2, "y": 4, "w": w - 4, "align": "center", "font": "pixel", "text": text(project, "daily.day", k)}, {"type": "icon", "icon": icon, "size": 24, "x": w // 2 - 12, "y": 14},
                                        {"type": "text", "x": 1, "y": 40, "w": w - 2, "align": "center", "text": gift["text"]}], "plain": say, **({"click": {"run": f"{ns}:daily/claim"}} if state == 1 else {})})
        elements.append({"type": "state", "x": x, "y": y, "score": f"{ns}.gift_{k}", "states": states, "preview": 2 if k < 3 else 1 if k == 3 else 0})
    return {"daily": {"title": text(project, "daily.title"), "size": [300, 206], "top": 28, "emblem": "calendar", "prepare": f"{ns}:daily/prepare", "elements": elements, "buttons": [back(project, home)]}}


def skills_pages(project: Project, spec: dict, home: str) -> dict[str, dict]:
    ns, coins, top, out = project.ns, spec["pay"] == "coins", len(spec["price"]), {}
    ids, unit = [s["id"] for s in spec["skills"]], "skills.coins" if spec["pay"] == "coins" else "skills.levels"
    strong, best = ("gold:4", "chosen") if dark(project) else ("gold:1", "accent")      # on a light window the chosen card is light too, and its light letters vanish
    for number, start in enumerate(range(0, len(ids), 4)):
        group = spec["skills"][start:start + 4]
        elements: list = [{"type": "live", "id": "purse", "x": 150, "y": 35, "score": f"{ns}.{'coins' if coins else 'levels'}", "font": "pixel", "suffix": text(project, unit), "color": strong, "preview": 250 if coins else 12}]
        for i, s in enumerate(group):
            states = []
            for level in range(top + 1):
                full = level == top
                cost = line(project, lambda q: project.text(text(project, "skills.full"), q) if full else f"{spec['price'][level]}{project.text(text(project, unit), q)}")
                say = line(project, lambda q: ("" if full else "» ") + f"{project.text(s['title'], q)} {level}/{top}: {project.text(s['text'], q)} ({project.text(cost, q)})")
                states.append({"elements": [{"type": "card", "w": 130, "h": 53, "look": best if full else "page"}, {"type": "icon", "icon": s.get("icon", "star"), "size": 24, "x": 6, "y": 14}, {"type": "text", "x": 36, "y": 6, "w": 90, "font": "pixel", "text": s["title"]},
                                            {"type": "text", "x": 36, "y": 17, "w": 90, "text": s["text"]}, {"type": "bar", "x": 36, "y": 29, "w": 84, "h": 7, "value": level / top, "ticks": top, "ramp": "theme_glow"},
                                            {"type": "text", "x": 36, "y": 39, "w": 90, "text": cost}], "plain": say, **({} if full else {"click": {"run": f"{ns}:skills/learn_{s['id']}"}})})
            elements.append({"type": "state", "x": 18 + 134 * (i % 2), "y": 47 + 56 * (i // 2), "score": f"{ns}.skill_{s['id']}", "states": states, "preview": min(top, [1, 0, top, 2][i])})
        name = page_of(ids, group[0]["id"])
        buttons = [back(project, home if number == 0 else page_of(ids, ids[start - 4]))]
        if start + 4 < len(ids):
            buttons.append({"label": text(project, "more"), "icon": "right", "width": 110, "click": {"open": page_of(ids, ids[start + 4])}})
        out[name] = {"title": text(project, "skills.title"), "size": [300, 206], "top": 32, "emblem": "star", "prepare": f"{ns}:skills/prepare", "elements": elements, "columns": len(buttons), "buttons": buttons}
    return out


def dark(project: Project) -> bool:
    import dialog_styles
    spec = read_json(project.source("dialog"), "The dialog description")
    style = spec.get("style", project.theme.get("style"))
    return isinstance(style, str) and dialog_styles.STYLES.get(style, {}).get("window") == "deep"


def way_in(spec: dict, name: str, label, icon: str) -> None:
    """A button on the first page, when nothing opens the page yet."""
    pages = spec["pages"]
    if f'"open": "{name}"' in json.dumps({k: v for k, v in pages.items() if k != name and not k.startswith(f"{name}_")}):
        return
    page = pages[next(k for k in pages if k != name)]
    buttons, across = page.setdefault("buttons", []), page.get("columns", 2)
    width = max((b.get("width", 150) for b in buttons), default=150)
    if across * (max(width, 84) + 2) - 2 <= page.get("size", [300])[0] - 28:      # buttons of one page stand in columns as wide as the widest of them
        width = max(width, 84)
    rows = lambda n: -(-n // max(1, across))
    if buttons and rows(len(buttons) + 1) > rows(len(buttons)) and "size" in page:
        room = 240 - page.get("top", 8) - page["size"][1]               # a window may reach 240 px down; one more row takes 22
        page["size"][1] += max(0, min(22, room))
    from dialog_kit import measure
    longest = max(measure(words, "pixel") for words in (label.values() if isinstance(label, dict) else [label]))
    buttons.append({"label": label, **({"icon": icon} if longest + 12 <= width - 8 else {}), "width": width, "click": {"open": name}})


# ---------------------------------------------------------------- writing
MAKE = {"daily": (daily_functions, daily_pages, "calendar"), "skills": (skills_functions, skills_pages, "star")}


def source(project: Project, name: str) -> Path:
    return project.root / "extra" / name / f"{name}.json"


def stamp(project: Project, name: str) -> str:
    """Everything the functions and the page are made of."""
    return digest(source(project, name).read_bytes(), json.dumps([project.ns, project.languages, project.item_names()], sort_keys=True, ensure_ascii=False), Path(__file__).read_bytes())


def quiet_hud(ns: str, lines: list[str]) -> list[str]:
    """The HUD writes into the action bar five times a second. Before a message of ours it is told to leave the line alone for two seconds.
    Without a HUD the objective does not exist and the game skips the command."""
    out = []
    for line in lines:
        before, word, _ = line.partition("title @s actionbar")
        if word and not line.startswith("#"):
            out.append(f"{before.removesuffix('return run ')}scoreboard players set @s {ns}.hud_pause 8".replace("run run ", "run "))
        out.append(line)
    return out


def write_functions(project: Project, name: str, functions: dict[str, list[str]], texts: dict | None = None, prefix: str | None = None) -> None:
    """extra/NAME/data and its load tag. Functions of an earlier description that are not needed any more go away."""
    folder = project.root / "extra" / name / "data"
    own = folder / project.ns / "function" / name
    for old in own.rglob("*.mcfunction") if own.is_dir() else []:
        old.unlink()
    for key, lines in functions.items():
        path = own / f"{key}.mcfunction"
        lines = quiet_hud(project.ns, lines)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# Made from extra/{name}/{name}.json by mckit. Change that file, not this one.\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    write_json(folder / "minecraft/tags/function/load.json", {"values": [f"{project.ns}:{name}/load"]})
    if len(project.languages) > 1:
        for code in dict.fromkeys([*project.languages[1:], "en", project.languages[0]]):
            read = project.languages[0] if code == "en" else code         # like all texts of the project: the first language for every client
            words = {f"{project.ns}.{key}": (vi if read == "vi" else en) for key, (en, vi) in (texts or TEXTS).items() if key.startswith(f"{prefix or name}.") and "{" not in en}
            write_json(project.root / f"extra/{name}/assets/{project.ns}/lang/{GAME_LANGUAGE[code]}.json", words)


def write(project: Project, name: str, made: dict) -> list[str]:
    """Functions and page from the description. Returns what the user has to know."""
    functions, pages, icon = MAKE[name]
    spec, notes = read(project, name), []
    write_functions(project, name, functions(project, spec))
    path = project.source("dialog")
    menu = read_json(path, "The dialog description")
    have = menu.setdefault("pages", {})
    home = next((k for k in have if k != name and not k.startswith(f"{name}_")), name)
    new = pages(project, spec, home)
    before = made.get("pages", {})
    for key in [k for k in before if k not in new and k in have and digest(json.dumps(have[k])) == before[k]]:
        del have[key]                                                   # a second page that is not needed any more
    for key, page in new.items():
        if key in have and digest(json.dumps(have[key])) != before.get(key):
            notes.append(f"The page {key} in dialog/menu.json has your own changes and stays. Texts and prices on it do not follow extra/{name}/{name}.json by themselves.")
        elif key in have or key not in before:                          # a page that a person deleted does not come back
            have[key] = page
    if name in have and home != name and not before:
        way_in(menu, name, text(project, f"{name}.label"), icon)
    path.write_text(json.dumps(menu, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    same = lambda key: key in have and have[key] == new[key]
    write_json(source(project, name).with_name("made.json"), {"from": stamp(project, name), "pages": {k: digest(json.dumps(v)) if same(k) or k not in have else before.get(k, "") for k, v in new.items()}})
    return notes


def add(project: Project, name: str) -> bool:
    """Write the starter description with everything made from it. False when it is already there."""
    if "dialog" not in project.parts or not project.source("dialog").is_file():
        raise Stop(f"The page {name} belongs to the dialogs, which this project does not have.", f"Add them: {command('add dialog')}")
    path = source(project, name)
    if path.exists():
        return False
    write_json(path, starter(project, name))
    write(project, name, {})
    return True


def refresh(project: Project, note=lambda text: None) -> None:
    """Before a build: make again what was described differently since the last time."""
    for name in PAGES:
        if not source(project, name).is_file() or "dialog" not in project.parts or not project.source("dialog").is_file():
            continue
        file = source(project, name).with_name("made.json")
        made = read_json(file, "The list") if file.is_file() else {}
        if made.get("from") != stamp(project, name):
            for text_ in write(project, name, made):
                note(f"  {name}: {text_}")
