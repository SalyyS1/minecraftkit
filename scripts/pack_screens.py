#!/usr/bin/env python3
"""Chest menus with a layout: shop, profile, skills, crate, quests, daily, settings. Drawn with the frames of pack_frames.py.

In a pack_kit description, everything but "screen" may be left out:
    "menus": {"shop": {"screen": "shop", "style": "auto", "theme": "winter", "title": {"en_us": "Shop", "vi_vn": "Cửa Hàng"},
                       "goods": [{"item": "frostfang", "price": 60, "rarity": "epic"}, {"item": "minecraft:bread", "price": 5}]}}

A screen is only a shortcut: make() turns it into the widgets, items and buttons that pack_kit.menu() knows, so you can also write
these yourself. Slots are the vanilla grid; the art puts them on cards, medallions and shelves. Cells without an item of their own
get an invisible one with a name, which gives the tooltip and the click. strings.json tells a plugin which slot means what.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_art as art  # noqa: E402
import pack_frames as frames  # noqa: E402
import pack_icons as icons  # noqa: E402
from pack_art import Sprite  # noqa: E402

PX, TOP, BOTTOM = 16, 14, 16                        # what a material menu draws beyond the vanilla screen
WORDS = {"buy": ("Buy", "Mua"), "open": ("Open", "Mở"), "claim": ("Claim", "Nhận"), "back": ("Back", "Về"), "reset": ("Reset", "Đặt lại"), "points": ("Points", "Điểm"), "day": ("Day", "Ngày"), "streak": ("Streak", "Chuỗi"), "level": ("Level", "Cấp"),
         "stock": ("Fresh every day", "Hàng mới mỗi ngày"), "prizes": ("Possible prizes", "Phần thưởng"), "keys": ("Keys", "Chìa"), "reward": ("Reward", "Thưởng"), "on": ("ON", "BẬT"), "off": ("OFF", "TẮT")}
VIETNAMESE = {"Offers": "Ưu đãi", "Gear": "Trang bị", "Potions": "Thuốc", "Health": "Máu", "Attack": "Công", "Armour": "Giáp", "Speed": "Tốc", "Luck": "May mắn", "Bag": "Túi đồ", "Skills": "Kỹ năng", "Quests": "Nhiệm vụ", "Friends": "Bạn bè", "Active": "Đang làm", "Daily": "Hằng ngày", "Done": "Đã xong",
              "Awakening": "Thức tỉnh", "Sharp blade": "Lưỡi kiếm sắc", "Herb lore": "Hiểu biết thảo dược", "Heavy hand": "Nặng đòn", "Guard": "Phòng thủ", "Fire storm": "Bão lửa", "Spring water": "Nước suối", "Roots": "Bộ rễ", "World tree": "Cây thế giới", "Master": "Bậc thầy",
              "First harvest": "Vụ mùa đầu", "Old bridge": "Cây cầu cũ", "Lost lantern": "Đèn lạc", "Bring 12 sheaves to the mill.": "Mang 12 bó lúa đến cối xay.", "Repair the bridge in the north.": "Sửa cây cầu phía bắc.", "Find the lantern in the cave.": "Tìm chiếc đèn trong hang.",
              "Music": "Nhạc nền", "Damage numbers": "Số sát thương", "Other players": "Người chơi khác", "Private messages": "Tin nhắn riêng", "Particles": "Hiệu ứng hạt", "Shop": "Cửa Hàng", "Profile": "Hồ Sơ", "Skill Tree": "Kỹ Năng", "Crate": "Rương Báu", "Quest Log": "Nhiệm Vụ", "Daily Gift": "Điểm Danh", "Settings": "Cài Đặt"}


_ONLY = [None]                                      # "words" of the menu being made: vi_vn or en_us alone, None = both


def both(text):
    """Words of the kit in the two languages it knows; anything else stays as it is."""
    if isinstance(text, str) and text in VIETNAMESE:
        return _pair(text, VIETNAMESE[text])
    return text


def _pair(en, vi):
    return {"en_us": en, "vi_vn": vi} if _ONLY[0] is None else vi if _ONLY[0].startswith("vi") else en


def word(key):
    return _pair(*WORDS[key])


def said(value, lang: str) -> str:
    """One text in one language; the first one when that language is missing."""
    if isinstance(value, dict):
        short = {"en_us": "en", "vi_vn": "vi"}.get(lang, lang)
        return str(value.get(lang, value.get(short, next(iter(value.values()), ""))))
    return str(value)


def wrap(text: str, width: int) -> list[str]:
    lines = [""]
    for part in text.split():
        longer = f"{lines[-1]} {part}".strip()
        if art.text_width(longer) <= width or not lines[-1]:
            lines[-1] = longer
        else:
            lines.append(part)
    return lines


def short_number(value, room: int = 999) -> str:
    """A number that keeps to its card: 2500, 12.5K, 125K, 1.2M; without the decimal when `room` px are not enough."""
    text = str(value)
    if not text.isdigit() or len(text) < 5:
        return text
    number, size, letter = int(text), *((10 ** 9, "B") if len(text) > 9 else (10 ** 6, "M") if len(text) > 6 else (1000, "K"))
    tenth = number * 10 // size
    whole, exact = f"{tenth // 10}{letter}", f"{tenth // 10}.{tenth % 10}{letter}"
    return whole if tenth % 10 == 0 or tenth >= 1000 or art.text_width(exact) > room else exact


# ---- the background ----------------------------------------------------------------------------------
class Canvas:
    """The picture behind a chest screen, plus one layer of words per language."""

    def __init__(self, rows: int, texts: dict, look, fam: str, body: str, emblem=""):
        self.rows, self.look, self.fam, self.body = rows, look, fam, body
        self.t, self.h = art.theme(look), 114 + 18 * rows
        self.w, self.height = 176 + 2 * PX, self.h + TOP + BOTTOM
        self.langs = list(texts) or ["en_us"]
        self.s = Sprite(self.w, self.height)
        self.over = {lang: Sprite(self.w, self.height) for lang in self.langs}
        self.words: list[tuple[str, str, int, int, int, int]] = []         # (language, text, x0, y0, x1, y1) of all letters, for the tests
        self.put(frames.frame(184, self.h + 8, look, fam, body), -4 - frames.MARGIN, -4 - frames.MARGIN)
        self.signs = {lang: frames.sign(text, look, fam, emblem, 172) for lang, text in texts.items() if text}
        mat = frames.material(fam, look)
        cut = 17 + 18 * rows
        for x in range(4, 172):                                             # a thin rail between the menu and the player's own things
            for j, level in enumerate((4, 2)):
                self.put(Sprite(1, 1).set(0, 0, mat, level), x, cut + j - 1)
        if body == "deep":                                                  # the client writes "Inventory" in dark grey: give it a light label
            self.put(frames.tile(58, 13, look, fam, "page"), 5, cut + 1)
        for r in range(3):
            for c in range(9):
                self.put(frames.slot(look, fam, surface=body), 7 + 18 * c, self.h - 83 + 18 * r)
        for c in range(9):
            self.put(frames.slot(look, fam, surface=body), 7 + 18 * c, self.h - 25)

    def put(self, sprite, x, y):
        self.s.paste(sprite, x + PX, y + TOP)

    def write(self, x, y, value, name=None, level=None, align="left", big=False, width=0, limit=9):
        """Words on the picture. A dict of languages goes to the layer of each language."""
        dark = self.body == "deep"
        name, level = name or ("paper" if dark else "ink"), level if level is not None else (5 if dark else 1)
        shadow = ("ink", 0) if level > 2 and dark else None                    # on light paper a shadow doubles every letter
        targets = [(self.s, said(value, self.langs[0]))] if not isinstance(value, dict) or len({said(value, x) for x in self.langs}) == 1 else [(self.over[x], said(value, x)) for x in self.langs]
        for sprite, text in targets:
            if big and icons.can_write(text):
                word_ = icons.title(text, name)
                sprite.paste(word_, x + PX - {"left": 0, "centre": word_.w // 2, "right": word_.w}[align], y + TOP - icons.TITLE_UP - 1)
                continue
            lang = next((x for x in self.langs if self.over[x] is sprite), "")
            lines = wrap(text, width) if width else [text]
            if len(lines) > limit:
                raise ValueError(f"{text!r} needs {len(lines)} lines of {width} px, there is room for {limit}")
            for i, line in enumerate(lines):
                art.write(sprite, x + PX, y + TOP + 10 * i, line, name, level, shadow, align)
                left = x - {"left": 0, "centre": art.text_width(line) // 2, "right": art.text_width(line)}[align]
                self.words.append((lang, line, left, y + 10 * i, left + art.text_width(line), y + 10 * i + 7))

    def finish(self):
        """(background, {language: picture with the sign and its words})."""
        out = {}
        for lang in self.langs:
            s = Sprite(self.w, self.height).paste(self.over[lang], 0, 0)
            if lang in self.signs:
                s.paste(self.signs[lang], self.w // 2 - self.signs[lang].w // 2, 1)
            out[lang] = s
        return self.s, out


def node(look, fam: str, icon: str | None, state: str = "open") -> Sprite:
    """A medallion of the skill tree, 30x30 around one slot. state: done, open, locked."""
    if state not in ("done", "open", "locked"):
        raise ValueError(f"node state {state!r}: use done, open or locked")
    t, mat = art.theme(look), frames.material(fam, look)
    ring = {"done": "gold", "open": mat, "locked": "ink"}[state]
    fill = {"done": (t.accent, 2), "open": (frames.deep(fam, look), 2), "locked": ("ink", 1)}[state]
    s = Sprite(30, 30)
    disc = lambda a, b: icons._cells("disc", [a, a, b, b], 1, 30, 30)
    icons.shade(s, disc(1, 28), ring, 3 if state != "locked" else 2)
    icons.shade(s, disc(3, 26), fill[0], fill[1], "f")
    for x, y in disc(3, 26) - disc(4, 27):
        s.set(x, y, fill[0], max(0, fill[1] - 1))
    if state != "locked":
        for x, y in ((14, 0), (14, 27), (0, 14), (27, 14)):
            s.paste(Sprite(3, 3).text([".5.", "543", ".3."], 0, 0, [t.accent if state == "open" else "gold"]), x, y)
    s.outline("ink")
    if icon:
        one = icons.big(icon)
        if state == "locked":
            one = one.recolour({c[0]: "ink" for c in one.px.values()})
            one.px = {p: (r, l if l == 0 else min(4, l), d) for p, (r, l, d) in one.px.items()}
        s.paste(one, 3, 3)
    if state == "locked":
        s.paste(icons.medium("lock"), 19, 19)
    return s


def link(canvas: Canvas, a, b, on: bool):
    """A thick line between two cells; first sideways, then up or down."""
    (x0, y0), (x1, y1) = ((16 + 18 * c, 26 + 18 * r) for c, r in (a, b))
    cells = {(x, y0 + j) for x in range(min(x0, x1), max(x0, x1) + 1) for j in (-1, 0, 1)} | {(x1 + j, y) for y in range(min(y0, y1), max(y0, y1) + 1) for j in (-1, 0, 1)}
    line = Sprite(canvas.w, canvas.height)
    for x, y in cells:
        flow = (x + y) % 6 < 2
        line.set(x + PX, y + TOP, "gold" if on else "ink", (5 if flow else 3) if on else 3 if flow else 2)
    canvas.s.paste(line.outline("ink"), 0, 0)


def figure(look, fam: str) -> Sprite:
    """A body on a stand, 52x72. The head is left out: a player head item stands there."""
    t, mat = art.theme(look), frames.material(fam, look)
    s = frames.tile(52, 72, look, fam, "deep")
    glow = frames.deep(fam, look)
    for x, y in icons._cells("disc", [6, 6, 45, 60], 1, 52, 72):
        s.set(x, y, glow, min(5, t.deep_level + 2))
    for x, y in icons._cells("disc", [11, 11, 40, 54], 1, 52, 72):
        s.set(x, y, glow, min(5, t.deep_level + 3))
    body = [("disc", [7, 56, 44, 67], mat, 3), ("disc", [10, 55, 41, 64], mat, 4), ("poly", [20, 48, 24, 48, 24, 60, 18, 60], "wood", 2), ("poly", [27, 48, 31, 48, 33, 60, 27, 60], "wood", 2),
            ("poly", [18, 33, 13, 36, 11, 48, 15, 49, 19, 40], t.accent, 3), ("poly", [33, 33, 38, 36, 40, 48, 36, 49, 32, 40], t.accent, 2), ("poly", [18, 32, 33, 32, 34, 50, 17, 50], t.accent, 3), ("box", [17, 44, 18, 3], "wood", 3), ("box", [24, 43, 4, 5], "gold", 4), ("disc", [11, 47, 15, 51], "straw", 4, "o"), ("disc", [36, 47, 40, 51], "straw", 3, "o")]
    return s.paste(icons.drawn(body, 52, 72), 0, 0)


KINDS = {"card": ("face", "mark"), "tabs": ("names", "icons", "chosen"), "title": ("x", "y", "ramp", "align"), "node": ("icon", "state"), "push": ("icon", "text"), "figure": (), "paragraph": ("x", "y", "width", "lines", "ramp", "level", "align"), "stamp": ("x", "y"), "rays": ("ramp",)}


def widget(canvas: Canvas, w: dict, kind: str) -> None:
    """The widgets that only material menus know; the older ones are drawn by pack_kit."""
    look, fam, t = canvas.look, canvas.fam, canvas.t
    if kind == "card":
        x, y, cw, ch = w["card"]
        mark = w.get("mark")
        canvas.put(frames.tile(cw, ch, look, fam, w.get("face") or canvas.body, frames.RARITY.get(mark, mark)), x, y)
    elif kind == "tabs":
        x, y, tw, th = w["tabs"]
        names, signs = w.get("names", []), w.get("icons", [])
        n = max(len(names), len(signs), 1)
        each = tw // n
        if names and signs and any(18 + art.text_width(said(name, x)) + 5 > each for name in names for x in canvas.langs):
            signs = []                                                         # long names: the words matter more than the little pictures
        for i in range(n):
            on = i == w.get("chosen", 0)
            canvas.put(frames.tab(each - 1, th, look, fam, on, canvas.body), x + i * each, y)
            if i < len(signs):
                canvas.put(icons.medium(signs[i]), x + i * each + (5 if names else (each - 11) // 2), y + (th - 10) // 2 + (not on))
            if i < len(names):
                canvas.write(x + i * each + (18 if i < len(signs) else each // 2), y + (th - 6) // 2 + (not on), names[i], None if on or canvas.body == "page" else "ink", None if on else 5 if canvas.body == "deep" else 3, "left" if i < len(signs) else "centre")
    elif kind == "title":
        canvas.write(w["x"], w["y"], w["title"], w.get("ramp", "gold"), 4, w.get("align", "left"), big=True)
    elif kind == "paragraph":
        canvas.write(w["x"], w["y"], w["paragraph"], w.get("ramp"), w.get("level"), w.get("align", "left"), width=w.get("width", 80), limit=w.get("lines", 9))
    elif kind == "node":
        c, r = w["node"]
        canvas.put(node(look, fam, w.get("icon"), w.get("state", "open")), 7 + 18 * c - 6, 17 + 18 * r - 6)
    elif kind == "push":                                                       # a low button of any size, part of the picture: it ends below a medallion of the row above
        x, y, bw, bh = w["push"]
        canvas.put(frames.button(bw, bh, look, fam, rich=False), x, y)
        canvas.put(icons.medium(w["icon"]), x + 3, y + (bh - 11) // 2)
        canvas.write(x + (bw + 13) // 2, y + (bh - 7) // 2, w["text"], "paper", 5, "centre")
    elif kind == "figure":
        canvas.put(figure(look, fam), *w["figure"][:2])
    elif kind == "stamp":
        canvas.put(icons.big("check"), w["x"], w["y"])
    elif kind == "rays":                                                       # light behind a prize
        import math
        x, y, rw, rh = w["rays"]
        s, ramp, (cx, cy) = Sprite(rw, rh), w.get("ramp", "gold"), ((rw - 1) / 2, (rh - 1) / 2)
        for j in range(rh):
            for i in range(rw):
                turn, far = math.atan2(j - cy, i - cx) / math.pi * 8, math.hypot((i - cx) / rw, (j - cy) / rh) * 2
                if int(turn + 16.5) % 2 == 0 and far < 1 and (far < .6 or (i + j) % 2):
                    s.set(i, j, ramp, 4 if far < .4 else 3 if far < .75 else 2)
        canvas.put(s, x, y)


# ---- screens ---------------------------------------------------------------------------------------
def _style(spec):
    return {"theme": spec.get("theme", "neutral"), "style": spec.get("style", "auto")}


def _ghost(kit, name, title, lore=None):
    """An invisible item: it carries the tooltip and takes the click where the picture shows something."""
    key = f"ghost/{name}"
    if not kit.ghosts:
        kit.define("ghost", {"empty": True})
    line = f"menu.{kit.ns}.{name.replace('/', '.')}"
    parts = {"minecraft:item_model": f"{kit.ns}:ghost", "minecraft:item_name": {**kit.say(line, title), "color": "#FFE9A8"}}
    if lore:
        texts = lore if isinstance(lore, dict) else {"en_us": lore}
        rows = {k: wrap(v, 150) for k, v in texts.items()}
        parts["minecraft:lore"] = [{**kit.say(f"{line}.{i}", {k: v[i] if i < len(v) else "" for k, v in rows.items()}), "color": "#C9BBA8", "italic": False} for i in range(max(map(len, rows.values())))]
    kit.ghosts[key] = {"id": "minecraft:stick", "components": parts}
    return key


def _push(kit, menu, key, text, icon, width, spec):
    """A button item; the words are those of the first language, because a picture cannot be translated."""
    name = f"{menu}_{key}"
    lang = next(iter(spec["title"])) if isinstance(spec.get("title"), dict) else "en_us"
    kit.button(name, said(text, lang), icon, width, theme=spec.get("theme", "neutral"), style=spec.get("style", "auto"), title=text if isinstance(text, dict) else {"en_us": text})
    if "blank" not in kit.items:
        raise ValueError("no blank item")
    return f"button/{name}"


def _fill(items, first, key, width):
    items[str(first)] = key
    for i in range(1, width):
        items[str(first + i)] = "blank"


def _short(value, room: int, what: str):
    """Words that must stay on their card."""
    for text in value.values() if isinstance(value, dict) else [value]:
        if art.text_width(str(text)) > room:
            raise ValueError(f"{what}: {text!r} is {art.text_width(str(text))} px wide, there is room for {room}")
    return value


def shop(kit, name, spec):
    """goods: up to 6 of {item, price, rarity, count}; categories: up to 3 of [icon, name]; chosen; purse: number; note: text."""
    goods = spec.get("goods") or [{"item": f"minecraft:{i}", "price": p, "rarity": r} for i, p, r in (("bread", 5, "common"), ("iron_sword", 60, "uncommon"), ("golden_apple", 90, "rare"), ("ender_pearl", 40, "rare"), ("totem_of_undying", 800, "legendary"), ("elytra", 2500, "mythic"))]
    groups = spec.get("categories", [["star", "Offers"], ["sword", "Gear"], ["potion", "Potions"]])
    if len(goods) > 6 or len(groups) > 3:
        raise ValueError("a shop page has room for 6 goods and 3 categories; make a second menu for more")
    widgets, items = [], {}
    for i, (icon, title) in enumerate(groups):
        on = i == spec.get("chosen", 0)
        widgets += [{"card": [6, 16 + 36 * i, 38 if on else 34, 35], "face": "accent" if on else None}, {"icon": icon, "size": 24, "x": 11, "y": 21 + 36 * i}]
        for c, r in ((0, 2 * i), (1, 2 * i), (0, 2 * i + 1), (1, 2 * i + 1)):
            items[str(9 * r + c)] = _ghost(kit, f"{name}_group{i}", both(title))
    for i, g in enumerate(goods):
        c, r = 3 + 2 * (i % 3), 2 * (i // 3)
        x, y, rare = 60 + 36 * (i % 3), 16 + 36 * (i // 3), g.get("rarity", "common")
        price = short_number(g["price"])
        coin = art.text_width(price) + 14 <= 36 - 4 - 4                      # card less its rim and 2 px of air on both sides
        widgets += [{"card": [x, y, 36, 35], "mark": rare}, {"slots": [c, r, 1, 1], "state": rare}, *([{"icon": "coin", "x": x + 5, "y": y + 23}, {"label": price, "x": x + 16, "y": y + 24}] if coin else [{"label": price, "x": x + 18, "y": y + 24, "align": "centre"}])]
        stars = list(frames.RARITY).index(rare) + 1 if rare in frames.RARITY else 1
        for k in range(min(5, stars)):                                       # rarity in dots, for those who cannot tell the colours apart
            widgets.append({"icon": "pip", "x": x + 22 + 4 * (k % 3), "y": y + 5 + 5 * (k // 3), "ramps": [frames.RARITY.get(rare, "silver")]})
        items[str(9 * r + c)] = [g["item"], g.get("count", 1)]
        for a, b in ((1, 0), (0, 1), (1, 1)):
            items[str(9 * (r + b) + c + a)] = _ghost(kit, f"{name}_price{i}", _pair(f"{g['price']} coins", f"{g['price']} xu"))
    widgets += [{"card": [60, 89, 108, 16], "face": None}, {"icon": "bell", "x": 64, "y": 93}, {"label": _short(spec.get("note", word("stock")), 88, "note"), "x": 77, "y": 94}, {"card": [60, 107, 52, 17], "face": "locked"}, {"icon": "coin", "x": 64, "y": 111}, {"label": short_number(spec.get("purse", 250)), "x": 77, "y": 112, "ramp": "gold", "level": 4}]
    _fill(items, 51, _push(kit, name, "buy", word("buy"), "check", 3, spec), 3)
    return 6, widgets, items, "Shop"


def profile(kit, name, spec):
    """stats: up to 5 of [icon, name, share 0..1, value]; rank: text; shortcuts: up to 4 of [icon, name]."""
    stats = spec.get("stats", [["heart", "Health", .9, 90], ["sword", "Attack", .55, 42], ["shield", "Armour", .7, 61], ["stamina", "Speed", .4, 24], ["star", "Luck", .25, 12]])
    shortcuts = spec.get("shortcuts", [["bag", "Bag"], ["star", "Skills"], ["scroll", "Quests"], ["friends", "Friends"]])
    if len(stats) > 5 or len(shortcuts) > 4:
        raise ValueError("a profile has room for 5 stats and 4 shortcuts")
    ramps = ["blood", "autumn", "ice", "leaf", "violet"]
    if not getattr(kit, "figure_head", False):                               # the vanilla head is tiny and looks aside; this one stands on the shoulders
        kit.figure_head = True
        kit.json("models/item/figure_head.json", {"parent": "minecraft:item/template_skull", "display": {"gui": {"rotation": [12, 24, 0], "translation": [0, 5, 0], "scale": [2.2, 2.2, 2.2]}}})
        kit.json("items/figure_head.json", {"oversized_in_gui": True, "model": {"type": "minecraft:special", "base": f"{kit.ns}:item/figure_head", "model": {"type": "minecraft:player_head"}}})
    widgets = [{"slots": [0, 0, 1, 4]}, {"figure": [26, 17]}, {"slots": [4, 0, 1, 2], "state": "accent"}, {"slots": [4, 2, 1, 2]}, {"card": [6, 90, 92, 17], "face": "accent"}, {"icon": "crown", "x": 11, "y": 94}, {"label": spec.get("rank", word("level")), "x": 25, "y": 95, "ramp": "paper", "level": 5}, {"label": str(spec.get("level", 27)), "x": 92, "y": 95, "ramp": "gold", "level": 4, "align": "right"}]
    items = {str(9 * i): f"minecraft:iron_{part}" for i, part in enumerate(("helmet", "chestplate", "leggings", "boots"))}
    items |= {"11": ["player_head", 1, {"item_model": f"{kit.ns}:figure_head"}], "4": "minecraft:iron_sword", "13": "minecraft:shield"}
    for i, (icon, title, share, value) in enumerate(stats):
        y, wide = 17 + 18 * i, max(art.text_width(str(t)) for t in (both(title).values() if isinstance(both(title), dict) else [title]))
        value = short_number(value, 48 - wide)
        widgets += [{"icon": icon, "x": 104, "y": y + 4}, {"label": both(title), "x": 117, "y": y + 2}, {"label": value, "x": 167, "y": y + 2, "align": "right", "ramp": "gold" if spec["_body"] == "deep" else "autumn", "level": 4 if spec["_body"] == "deep" else 1}, {"bar": [116, y + 10, 52, 7], "fill": share, "ramp": ramps[i % 5]}]
    for i, (icon, title) in enumerate(shortcuts):
        widgets += [{"button": [2 * i + (i > 1), 5, 2], "icon": icon}]
        for k in (0, 1):
            items[str(45 + 2 * i + (i > 1) + k)] = _ghost(kit, f"{name}_go{i}", both(title))
    return 6, widgets, items, "Profile"


def skills(kit, name, spec):
    """nodes: {"at": [column, row], "icon", "name", "lore", "state": done | open | locked, "from": index}; two cells apart, columns 1 to 7: a medallion
    in column 0 or 8 lies on the frame. points: number."""
    nodes = spec.get("nodes") or [
        {"at": [4, 4], "icon": "star", "name": "Awakening", "state": "done"}, {"at": [2, 4], "icon": "sword", "name": "Sharp blade", "state": "done", "from": 0}, {"at": [6, 4], "icon": "potion", "name": "Herb lore", "state": "done", "from": 0},
        {"at": [3, 2], "icon": "axe", "name": "Heavy hand", "state": "open", "from": 1}, {"at": [1, 2], "icon": "shield", "name": "Guard", "state": "open", "from": 1}, {"at": [1, 0], "icon": "flame", "name": "Fire storm", "state": "locked", "from": 4},
        {"at": [5, 2], "icon": "drop", "name": "Spring water", "state": "done", "from": 2}, {"at": [7, 2], "icon": "leaf", "name": "Roots", "state": "open", "from": 2}, {"at": [7, 0], "icon": "tree", "name": "World tree", "state": "locked", "from": 7}, {"at": [4, 0], "icon": "crown", "name": "Master", "state": "locked", "from": 3}]
    widgets, items = [], {}
    for n in nodes:
        if n["at"][1] > 4 or not 0 <= n["at"][0] <= 8:
            raise ValueError(f"skill {n.get('name')}: at is [column 0-8, row 0-4]; the last row holds the buttons")
        if "from" in n:
            widgets.append({"link": [nodes[n["from"]]["at"], n["at"]], "on": n.get("state") == "done"})
    for i, n in enumerate(nodes):
        widgets.append({"node": n["at"], "icon": n.get("icon"), "state": n.get("state", "open")})
        items[str(9 * n["at"][1] + n["at"][0])] = _ghost(kit, f"{name}_node{i}", both(n["name"]) if "name" in n else _pair(f"Skill {i + 1}", f"Kỹ năng {i + 1}"), both(n.get("lore")))
    widgets += [{"card": [6, 112, 82, 12], "face": "locked"}, {"icon": "gem", "x": 11, "y": 113}, {"label": word("points"), "x": 25, "y": 114, "ramp": "paper", "level": 5}, {"label": short_number(spec.get("points", 3)), "x": 82, "y": 114, "ramp": "gold", "level": 4, "align": "right"}]
    widgets.append({"push": [115, 112, 53, 12], "icon": "left", "text": word("reset")})
    for slot in (51, 52, 53):
        items[str(slot)] = _ghost(kit, f"{name}_reset", word("reset"))
    return 6, widgets, items, "Skill Tree"


def crate(kit, name, spec):
    """reel: 7 of [item, rarity], the 4th is the prize; prizes: up to 7 of [item, rarity]; keys: number."""
    reel = spec.get("reel") or [["minecraft:bread", "common"], ["minecraft:arrow", "uncommon"], ["minecraft:ender_pearl", "rare"], ["minecraft:totem_of_undying", "legendary"], ["minecraft:gold_ingot", "uncommon"], ["minecraft:diamond", "epic"], ["minecraft:coal", "common"]]
    prizes = spec.get("prizes") or [["minecraft:bread", "common"], ["minecraft:arrow", "uncommon"], ["minecraft:gold_ingot", "uncommon"], ["minecraft:ender_pearl", "rare"], ["minecraft:diamond", "epic"], ["minecraft:totem_of_undying", "legendary"], ["minecraft:elytra", "mythic"]]
    if len(reel) != 7 or len(prizes) > 7:
        raise ValueError("a crate has a reel of 7 and up to 7 prizes")
    won = reel[3][1]
    widgets = [{"card": [6, 20, 164, 46], "face": "locked"}, {"rays": [61, 23, 54, 40], "ramp": frames.RARITY[won]}, *({"slots": [i + 1, 1, 1, 1], "state": rare} for i, (_, rare) in enumerate(reel)), {"card": [78, 32, 20, 24], "mark": "gold"}, {"slots": [4, 1, 1, 1], "state": won},
               {"icon": "arrow_down", "x": 84, "y": 22}, {"icon": "arrow_up", "x": 84, "y": 57}, {"card": [6, 68, 164, 19], "face": None}, {"label": word("prizes"), "x": 88, "y": 74, "align": "centre"}]      # it ends above the prizes, which stand in row 4
    items = {str(9 + 1 + i): item for i, (item, _) in enumerate(reel)}
    left = 1 + (7 - len(prizes)) // 2
    for i, (item, rare) in enumerate(prizes):
        widgets.append({"slots": [left + i, 4, 1, 1], "state": rare}), items.update({str(36 + left + i): item})
    widgets += [{"icon": "key", "x": 128, "y": 112}, *([{"label": word("keys"), "x": 141, "y": 113}] if len(str(spec.get("keys", 2))) < 2 else []), {"label": short_number(spec.get("keys", 2)), "x": 167, "y": 113, "align": "right", "ramp": "gold" if spec["_body"] == "deep" else "autumn", "level": 4 if spec["_body"] == "deep" else 1}]
    _fill(items, 45 + 3, _push(kit, name, "open", word("open"), "key", 3, spec), 3)
    return 6, widgets, items, "Crate"


def quests(kit, name, spec):
    """tabs: 3 of [icon, name]; tab: chosen one; quests: up to 5 of {icon, name, text, share, count, rewards}; quest: the one shown on the right."""
    tabs = spec.get("tabs", [["scroll", "Active"], ["sun", "Daily"], ["check", "Done"]])
    many = spec.get("quests") or [{"icon": "leaf", "name": "First harvest", "text": "Bring 12 sheaves to the mill.", "share": .66, "count": "8/12", "rewards": ["minecraft:emerald", "minecraft:bread", "minecraft:experience_bottle"]},
                                  {"icon": "hammer", "name": "Old bridge", "text": "Repair the bridge in the north.", "share": .2, "count": "1/5"}, {"icon": "lantern", "name": "Lost lantern", "text": "Find the lantern in the cave.", "share": 0, "count": "0/1"}]
    if len(many) > 5:
        raise ValueError("a quest log shows 5 quests on a page; make a second menu for more")
    at = spec.get("quest", 0)
    here = many[at]
    widgets = [{"tabs": [7, 14, 162, 20], "names": [both(t[1]) for t in tabs], "icons": [t[0] for t in tabs], "chosen": spec.get("tab", 0)}, {"line": [5, 34, 166]}]
    items = {}
    for i in range(3 * len(tabs)):
        items[str(i)] = _ghost(kit, f"{name}_tab{i // 3}", both(tabs[i // 3][1]))
    for i, q in enumerate(many):
        widgets += [{"card": [6, 36 + 18 * i, 86 if i == at else 82, 17], "face": "accent" if i == at else None}, {"icon": q.get("icon", "quest"), "x": 10, "y": 40 + 18 * i}, {"label": _short(both(q["name"]), 64, f"quest {i + 1}"), "x": 23, "y": 41 + 18 * i, **({"ramp": "paper", "level": 5} if i == at else {})}]
        for c in range(5):
            items[str(9 * (i + 1) + c)] = _ghost(kit, f"{name}_quest{i}", both(q["name"]), both(q.get("text")))
    widgets += [{"card": [92, 36, 78, 51 if here.get("rewards") else 70]}, {"paragraph": both(here.get("text", "")), "x": 98, "y": 42, "width": 68, "lines": 3 if here.get("rewards") else 5}, {"bar": [97, 74, 40, 9], "fill": here.get("share", 0), "ramp": "leaf"}, {"label": here.get("count", ""), "x": 165, "y": 75, "align": "right"}]
    for i, reward in enumerate(here.get("rewards", [])[:3]):
        widgets.append({"slots": [5 + i, 4, 1, 1], "state": "accent"}), items.update({str(36 + 5 + i): reward})
    _fill(items, 45 + 5, _push(kit, name, "claim", word("claim"), "check", 3, spec), 3)
    return 6, widgets, items, "Quest Log"


def daily(kit, name, spec):
    """rewards: 7 items, the last one is the big prize; day: today, 1 to 7."""
    rewards, day = spec.get("rewards") or ["minecraft:bread", "minecraft:arrow", "minecraft:gold_ingot", "minecraft:ender_pearl", "minecraft:emerald", "minecraft:diamond", "minecraft:totem_of_undying"], spec.get("day", 3)
    if len(rewards) != 7 or not 1 <= day <= 7:
        raise ValueError("a daily calendar has 7 rewards and a day from 1 to 7")
    widgets, items = [], {}
    for i in range(6):
        c, r = 2 * (i % 3), 2 * (i // 3)
        x, y, now, past = 6 + 36 * (i % 3), 16 + 36 * (i // 3), i + 1 == day, i + 1 < day
        widgets += [{"card": [x, y, 35, 35], "face": "chosen" if now else "locked" if not past else None, **({"mark": "gold"} if now else {})}, {"slots": [c, r, 1, 1], "state": "chosen" if now else "normal" if past else "locked"}]
        items[str(9 * r + c)] = rewards[i]
        for a, b in ((1, 0), (0, 1), (1, 1)):
            items[str(9 * (r + b) + c + a)] = _ghost(kit, f"{name}_day{i + 1}", _pair(f"Day {i + 1}", f"Ngày {i + 1}"))
        if past:
            widgets.append({"stamp": [x, y], "x": x + 10, "y": y + 12})
        elif now:
            widgets.append({"icon": "gift", "size": 24, "x": x + 8, "y": y + 13})
        else:
            widgets.append({"icon": "lock", "x": x + 13, "y": y + 22})
        widgets.append({"label": str(i + 1), "x": x + 26, "y": y + 6, **({"ramp": "gold", "level": 4 if spec["_body"] == "deep" else 1} if now else {} if past else {"ramp": "ink", "level": 5})})
    widgets += [{"card": [115, 16, 55, 71], "face": "accent", "mark": "gold"}, {"rays": [119, 24, 47, 56]}, {"icon": "chest", "size": 24, "x": 131, "y": 28}, {"slots": [7, 2, 1, 1], "state": "legendary"}, {"title": "7", "x": 142, "y": 73, "align": "centre"}]
    items["25"] = rewards[6]
    widgets += [{"card": [6, 89, 106, 17], "face": None}, {"icon": "flame", "x": 10, "y": 93}, {"label": word("streak"), "x": 23, "y": 94}, {"bar": [56, 93, 52, 9], "fill": day / 7, "ramp": "autumn", "ticks": 7}]
    _fill(items, 36 + 6, _push(kit, name, "claim", word("claim"), "gift", 3, spec), 3)
    return 5, widgets, items, "Daily Gift"


def settings(kit, name, spec):
    """options: up to 5 of [icon, name, on or off]."""
    options = spec.get("options", [["bell", "Music", True], ["sword", "Damage numbers", True], ["friends", "Other players", False], ["mail", "Private messages", True], ["star", "Particles", False]])
    if len(options) > 5:
        raise ValueError("a settings page has room for 5 switches")
    widgets, items = [], {}
    kit.toggle("switch", theme=spec.get("theme", "neutral"), style=spec.get("style", "auto"), title=_pair("Switch", "Bật hoặc tắt")) if "toggle/switch" not in kit.items else None
    for i, (icon, title, on) in enumerate(options):
        y = 17 + 18 * i
        widgets += [{"card": [6, y, 124, 17], "face": None}, {"icon": icon, "x": 11, "y": y + 4}, {"label": _short(both(title), 100, f"option {i + 1}"), "x": 26, "y": y + 5}]
        items[str(9 * i + 7)] = ["toggle/switch", 1, {"custom_model_data": {"strings": ["on" if on else "off"]}}]
        items[str(9 * i + 8)] = "blank"
        for c in range(7):
            items[str(9 * i + c)] = _ghost(kit, f"{name}_option{i}", both(title))
    _fill(items, 45 + 3, _push(kit, name, "back", word("back"), "left", 3, spec), 3)
    return 6, widgets, items, "Settings"


SCREENS = {"shop": shop, "profile": profile, "skills": skills, "crate": crate, "quests": quests, "daily": daily, "settings": settings}
OPTIONS = {"shop": ("goods", "categories", "chosen", "purse", "note"), "profile": ("stats", "rank", "level", "shortcuts"), "skills": ("nodes", "points"), "crate": ("reel", "prizes", "keys"), "quests": ("tabs", "tab", "quests", "quest"), "daily": ("rewards", "day"), "settings": ("options",)}


def make(kit, name: str, screen: str, spec: dict) -> dict:
    """The options of kit.menu() for a screen; items and buttons are added to the kit on the way."""
    if screen not in SCREENS:
        raise ValueError(f"menu {name}: unknown screen {screen!r}; use {', '.join(SCREENS)}")
    strange = set(spec) - {*OPTIONS[screen], "title", "theme", "style", "body", "items", "widgets", "emblem", "words"}
    if strange:
        raise ValueError(f"menu {name}: unknown option {', '.join(sorted(strange))}; a {screen} takes {', '.join(OPTIONS[screen])}, title, theme, style, body, items, widgets, emblem, words")
    fam = frames.family(spec.get("style", "auto"), spec.get("theme", "neutral"))
    body, _ONLY[0] = spec.get("body", frames.BODY[fam]), spec.get("words")
    try:
        rows, widgets, items, title = SCREENS[screen](kit, name, {**spec, "_body": body})
    except (KeyError, IndexError, TypeError) as problem:
        raise ValueError(f"menu {name}: the {screen} description lacks or misplaces {problem}; {SCREENS[screen].__doc__}") from None
    heading = both(title)
    _ONLY[0] = None
    return {"rows": rows, "title": spec.get("title", heading), "theme": spec.get("theme", "neutral"), "style": spec.get("style", "auto"), "body": body, "slots": "none", "emblem": spec.get("emblem", {"shop": "coins", "profile": "player", "skills": "star", "crate": "chest", "quests": "scroll", "daily": "calendar", "settings": "gear"}[screen]),
            "widgets": [*widgets, *spec.get("widgets", [])], "items": {**items, **spec.get("items", {})}}
