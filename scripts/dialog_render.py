#!/usr/bin/env python3
"""Lay out and draw native dialogs the way the 1.21.11 client does, without a client.

    dialog_render.py DATAPACK_OR_JSON --pack RESOURCEPACK [--page seasons:en/shop] [--gui 427x240] [--scale 3]
                     [--client client.jar] [--plain] -o out.png

Used by dialog_kit.py (previews) and dialog_validator.py (missing glyphs, clipped art, overflowing text).
Fonts are read from the resource pack. Vanilla letters are measured with the table below; they are only drawn
exactly when you point --client at your own client.jar, otherwise the kit's pixel font stands in for them.
--plain shows what a player without the resource pack sees. Animated art shows its first frame, other items are grey
boxes. Needs Pillow.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

# Advance of every letter of the vanilla default font that is not 6 px wide (measured from the 1.21.11 textures).
_WIDTHS = {
    1: "\u00ad", 2: "!',.:;i|¡¦·ıǀǃị", 3: "l´ìíįĺļ‘’•`", 4: "\"()*I[]t{}¨¹ÌÍÎÏîïĪīĮİľŀţŧſƖƗƚƫƭǁǏǐțȴỈỉỊ ",
    5: "<>fkª°²³ºĨĩĬĭĳķĸłťƙǩȊȋȶ“”", 7: "@~«¶»ÐĐđħŁƀƄƅƇƈƉƑƓƝƬƳǤǥȽɃɇɈɉɊɋɌɍ–₫€✔",
    8: "¤©®¼½¾ďĦŉƁƊƠơƢƣƤƯưƴǉȡȵɄɎɏỚớỜờỞởỠỡỢợỨứỪừỬửỮữỰự…←→★☆", 9: "ƕǶ—", 10: "ÆæŒœǄǅǆǇǈǊǋǌǢǣǱǲǳǼǽȸȹ",
}
WIDTHS = {c: w for w, chars in _WIDTHS.items() for c in chars}
SIX = re.compile("[\u0021-\u007e\u00a1-\u024f\u0391-\u045f\u1ea0-\u1ef9↑↓◆♥]")
DEFAULT_FONT = "minecraft:default"
STYLE_KEYS = ("color", "font", "bold", "italic", "underlined", "shadow_color", "click_event", "hover_event")


def full_id(value: str) -> str:
    return value if ":" in value else f"minecraft:{value}"


def vanilla_width(char: str) -> int | None:
    """Advance of one character in the default font, None when it falls back to the wide Unicode font."""
    return WIDTHS.get(char) or (6 if SIX.fullmatch(char) else None)


def text_width(text: str, bold: bool = False) -> int:
    return sum((vanilla_width(c) or 9) + bold for c in text)


# ---- files -----------------------------------------------------------------------------------
class Files:
    """Read-only view of a folder, a zip/jar, or a dict of path -> bytes/str."""

    def __init__(self, source: Any):
        self.zip = None
        if isinstance(source, dict):
            self.names = {k: v.encode() if isinstance(v, str) else v for k, v in source.items()}
            return
        path = Path(source)
        if path.is_dir():
            self.names = {p.relative_to(path).as_posix(): p for p in path.rglob("*") if p.is_file()}
        elif path.is_file() and zipfile.is_zipfile(path):
            self.zip = zipfile.ZipFile(path)
            self.names = dict.fromkeys(self.zip.namelist())
        else:
            raise FileNotFoundError(f"{path} is not a folder or zip")

    def __contains__(self, name: str) -> bool:
        return name in self.names

    def read(self, name: str) -> bytes:
        if self.zip:
            return self.zip.read(name)
        value = self.names[name]
        return value.read_bytes() if isinstance(value, Path) else value

    def json(self, name: str) -> Any:
        return json.loads(self.read(name).decode("utf-8-sig"))


@dataclass
class Glyph:
    advance: float
    image: Image.Image | None = None
    top: float = 0                 # relative to the top of the 9 px text line
    vanilla: str = ""              # a vanilla letter whose picture is not available

    @property
    def height(self) -> float:
        return self.image.height if self.image else 9


class Fonts:
    """The fonts of one resource pack on top of the vanilla default font."""

    def __init__(self, pack: Any = None, client: Any = None, lang: str = "en_us"):
        self.pack = None if pack is None else pack if isinstance(pack, Files) else Files(pack)
        self.client = None if client is None else Files(client)
        self.lang: dict[str, str] = {}
        if self.pack:
            for name in self.pack.names:
                if re.fullmatch(r"assets/[^/]+/lang/en_us\.json", name):
                    self.lang.update(self.pack.json(name))
            for name in self.pack.names:
                if lang != "en_us" and re.fullmatch(rf"assets/[^/]+/lang/{lang}\.json", name):
                    self.lang.update(self.pack.json(name))
        self._fonts: dict[str, dict[str, Glyph] | None] = {}
        self._pictures: dict[str, Image.Image | None] = {}

    def picture(self, file: str) -> Image.Image | None:
        if file not in self._pictures:
            namespace, path = full_id(file).split(":", 1)
            name, found = f"assets/{namespace}/textures/{path}", None
            for source in (self.pack, self.client):
                if source and name in source:
                    found = Image.open(io.BytesIO(source.read(name))).convert("RGBA")
                    break
            self._pictures[file] = found
        return self._pictures[file]

    def font(self, font_id: str) -> dict[str, Glyph] | None:
        """All glyphs a font defines; None when the pack has no such font."""
        font_id = full_id(font_id)
        if font_id not in self._fonts:
            self._fonts[font_id] = None
            namespace, path = font_id.split(":", 1)
            name = f"assets/{namespace}/font/{path}.json"
            if self.pack and name in self.pack:
                self._fonts[font_id] = self._read(self.pack.json(name))
        return self._fonts[font_id]

    def _read(self, data: dict) -> dict[str, Glyph]:
        out: dict[str, Glyph] = {}
        for provider in data.get("providers", []):
            kind = provider.get("type", "").removeprefix("minecraft:")
            if kind == "space":
                for char, advance in provider.get("advances", {}).items():
                    out.setdefault(char, Glyph(advance))
            elif kind == "bitmap":
                self._bitmap(provider, out)
            elif kind == "reference":
                target = full_id(provider["id"])
                nested = self.font(target)
                if nested is None and target in ("minecraft:include/unifont", "minecraft:default", "minecraft:uniform"):
                    out[""] = Glyph(0)                                          # the font also has everything the vanilla fallback has
                for char, glyph in (nested or {}).items():
                    out.setdefault(char, glyph)
        return out

    def _bitmap(self, provider: dict, out: dict[str, Glyph]) -> None:
        rows, height, ascent = provider["chars"], provider.get("height", 8), provider["ascent"]
        image = self.picture(provider["file"])
        for y, row in enumerate(rows):
            for x, char in enumerate(row):
                if char == "\0" or char in out:
                    continue
                if image is None:
                    out[char] = Glyph(vanilla_width(char) or 9, None, 7 - ascent + (3 if height == 12 else 0), char)
                    continue
                w, h = image.width // len(row), image.height // len(rows)
                cell = image.crop((x * w, y * h, x * w + w, y * h + h))
                box = cell.getchannel("A").getbbox()
                scale = height / h
                advance = int(0.5 + (box[2] if box else 0) * scale) + 1
                if scale != 1:
                    cell = cell.resize((max(1, round(w * scale)), height), Image.NEAREST)
                out[char] = Glyph(advance, cell, 7 - ascent)

    def glyph(self, char: str, font_id: str) -> Glyph | None:
        """None = the client would draw the missing-character box."""
        own = self.font(font_id)
        if own and char in own:
            return own[char]
        if full_id(font_id) != DEFAULT_FONT and "" not in (own or {}):
            return None
        width = vanilla_width(char)
        if ord(char) in range(0xE000, 0xF900) or ord(char) >= 0xF0000:
            return None
        if self.client:
            vanilla = self._vanilla().get(char)
            if vanilla:
                return vanilla
        return Glyph(width or 9, None, 0, char)

    def _vanilla(self) -> dict[str, Glyph]:
        if "" not in self._fonts:
            self._fonts[""] = self._read(self.client.json("assets/minecraft/font/include/default.json"))
            self._fonts[""][" "] = Glyph(4)
        return self._fonts[""] or {}


# ---- text ------------------------------------------------------------------------------------
@dataclass
class Placed:
    char: str
    glyph: Glyph | None
    x: float
    style: dict


@dataclass
class Line:
    glyphs: list[Placed] = field(default_factory=list)
    width: float = 0
    wrapped: bool = False

    def extent(self) -> tuple[float, float]:
        """Leftmost and rightmost drawn pixel, relative to the start of the line."""
        spans = []
        for g in self.glyphs:
            if g.glyph is None:
                spans.append((g.x, g.x + 6))
            elif g.glyph.image:
                box = g.glyph.image.getchannel("A").point(lambda a: 255 if a > 25 else 0).getbbox()
                if box:
                    spans.append((g.x + box[0], g.x + box[2]))
            elif g.glyph.vanilla and g.char != " ":
                spans.append((g.x, g.x + g.glyph.advance - 1))
        return (min(a for a, _ in spans), max(b for _, b in spans)) if spans else (0, 0)


def flatten(component: Any, fonts: Fonts, style: dict | None = None) -> Iterator[tuple[str, dict]]:
    """(text, style) runs of a component; translations use the pack's language file or the fallback."""
    style = dict(style or {})
    if isinstance(component, (str, int, float)):
        yield str(component), style
        return
    if isinstance(component, list):
        if component:
            head = component[0]
            if isinstance(head, dict):
                yield from flatten({k: v for k, v in head.items() if k != "extra"} | {"extra": head.get("extra", []) + component[1:]}, fonts, style)
            else:
                yield from flatten({"text": str(head), "extra": component[1:]}, fonts, style)
        return
    if not isinstance(component, dict):
        return
    style.update({k: component[k] for k in STYLE_KEYS if k in component})
    if isinstance(component.get("text"), (str, int, float)):
        yield str(component["text"]), style
    elif "translate" in component:
        pattern = fonts.lang.get(component["translate"], component.get("fallback", component["translate"]))
        args, count = component.get("with", []), 0
        for part in re.split(r"(%(?:\d+\$)?s|%%)", str(pattern)):
            match = re.fullmatch(r"%(?:(\d+)\$)?s", part)
            if match:
                index = int(match.group(1)) - 1 if match.group(1) else count
                count += not match.group(1)
                if index < len(args):
                    yield from flatten(args[index], fonts, style)
            elif part:
                yield part.replace("%%", "%"), style
    elif "sprite" in component or "player" in component:
        yield "\ufffc", style
    for part in component.get("extra", []) or []:
        yield from flatten(part, fonts, style)


def lay_out(component: Any, fonts: Fonts, width: float = 1e9) -> list[Line]:
    """Split like StringSplitter: at line breaks, and at the last space when a line grows past `width`."""
    lines, line, x, space = [Line()], None, 0.0, None
    line = lines[0]
    for text, style in flatten(component, fonts):
        for char in text:
            if char == "\n":
                line.width = x
                line = Line()
                lines.append(line)
                x, space = 0.0, None
                continue
            glyph = Glyph(8, Image.new("RGBA", (8, 8), (150, 150, 150, 255)), -1) if char == "\ufffc" else fonts.glyph(char, style.get("font", DEFAULT_FONT))
            advance = (glyph.advance if glyph else 6) + (1 if style.get("bold") else 0)
            if x + advance > width and line.glyphs:
                line.wrapped = True
                fresh = Line(wrapped=True)
                if space is not None:
                    moved = line.glyphs[space + 1:]
                    line.width = line.glyphs[space].x
                    del line.glyphs[space:]
                    start = moved[0].x if moved else x
                    fresh.glyphs = [Placed(g.char, g.glyph, g.x - start, g.style) for g in moved]
                    x -= start
                else:
                    line.width, x = x, 0.0
                lines.append(fresh)
                line, space = fresh, None
            if char == " ":
                space = len(line.glyphs)
            line.glyphs.append(Placed(char, glyph, x, style))
            x += advance
    line.width = x
    return lines


def message_lines(component: Any, fonts: Fonts, width: float) -> int:
    """Lines the client reserves room for: it splits a second time at the width of the widest line of the first split."""
    widest = max(line.width for line in lay_out(component, fonts, width))
    return len(lay_out(component, fonts, min(width, max(0, widest))))


def plain_text(component: Any, fonts: Fonts | None = None) -> str:
    return "".join(t for t, _ in flatten(component, fonts or Fonts()))


# ---- screen ----------------------------------------------------------------------------------
@dataclass
class Widget:
    kind: str                      # title, warning, text, item, button, input
    x: int
    y: int
    w: int
    h: int
    where: str
    data: Any = None
    clipped: bool = True           # inside the scrolling part


@dataclass
class Screen:
    width: int
    height: int
    widgets: list[Widget]
    area: tuple[int, int, int, int]  # the scissor box of the scrolling part: x, y, w, h
    content: int                   # height of everything in it
    room: int                      # height available


def _short(value: Any) -> str:
    return str(value).removeprefix("minecraft:")


def _centre(room: float, size: float) -> int:
    return int((room - size) * 0.5)


def arrange(dialog: dict, fonts: Fonts, gui: tuple[int, int] = (427, 240)) -> Screen:
    """Positions of all widgets in GUI pixels, following DialogScreen and HeaderAndFooterLayout."""
    width, height = gui
    kind, widgets = _short(dialog["type"]), []
    title = int(-(-sum(line.width for line in lay_out(dialog["title"], fonts)) // 1))
    left = _centre(width, title + 30)
    widgets.append(Widget("title", left, 11, title, 9, "/title", dialog["title"], False))
    wx, wy = left + title + 10, 6
    if wx < 0 or wx > width - 20:
        wx, wy = max(0, width - 40), 5
    widgets.append(Widget("warning", wx, wy, 20, 20, "/title", None, False))

    rows: list[list[tuple[Widget, int, int]]] = []  # one entry per element: widgets with offsets
    sizes: list[tuple[int, int]] = []

    def add(parts: list[tuple[Widget, int, int]], w: int, h: int) -> None:
        rows.append(parts), sizes.append((w, h))

    body = dialog.get("body", [])
    for i, part in enumerate(body if isinstance(body, list) else [body]):
        where = f"/body/{i}" if isinstance(body, list) else "/body"
        if _short(part.get("type")) == "plain_message":
            w = part.get("width", 200)
            h = 9 * message_lines(part["contents"], fonts, w - 8) + 8
            add([(Widget("text", 0, 0, w, h, where + "/contents", part["contents"]), 0, 0)], w, h)
        else:
            w, h = part.get("width", 16), part.get("height", 16)
            parts, full = [(Widget("item", 0, 0, w, h, where, part.get("item")), 0, 0)], (w, h)
            text = part.get("description")
            if text is not None:
                contents, tw = (text["contents"], text.get("width", 200)) if isinstance(text, dict) and "contents" in text else (text, 200)
                th = 9 * message_lines(contents, fonts, tw - 8) + 8
                tall = max(h, th)
                parts = [(parts[0][0], 0, _centre(tall, h)), (Widget("text", 0, 0, tw, th, where + "/description", contents), w + 2, _centre(tall, th))]
                full = (w + 2 + tw, tall)
            add(parts, *full)
    for i, part in enumerate(dialog.get("inputs", [])):
        sort, w, h = _short(part.get("type")), part.get("width", 200), 20
        if sort == "boolean":
            w, h = 21 + int(sum(line.width for line in lay_out(part.get("label", ""), fonts))), 17
        elif sort == "text":
            multi = part.get("multiline")
            if multi is not None:
                h = multi.get("height", min(9 * multi.get("max_lines", 4) + 8, 512))
            h += 13 if part.get("label_visible", True) else 0
        add([(Widget("input", 0, 0, w, h, f"/inputs/{i}", part), 0, 0)], w, h)

    footer: list[tuple[dict, str]] = []
    if kind == "notice":
        footer = [(dialog.get("action", {"label": {"translate": "gui.ok", "fallback": "OK"}}), "/action")]
    elif kind == "confirmation":
        footer = [(dialog[k], f"/{k}") for k in ("yes", "no")]
    elif "exit_action" in dialog:
        footer = [(dialog["exit_action"], "/exit_action")]
    if kind == "multi_action":
        actions, columns = dialog.get("actions", []), dialog.get("columns", 2)
        full = len(actions) // columns * columns
        widths = [max([a.get("width", 150) for a in actions[:full][c::columns]] or [0]) for c in range(columns)]
        rest = actions[full:]
        last = sum(a.get("width", 150) for a in rest) + 2 * max(0, len(rest) - 1)
        grid = sum(widths) + 2 * (columns - 1)
        if last > grid:                                   # a wide last row stretches the columns
            extra = last - grid
            widths = [v + extra // columns + (c < extra % columns) for c, v in enumerate(widths)]
            grid = last
        parts = []
        for i, action in enumerate(actions):
            w, y = action.get("width", 150), i // columns * 22
            if i < full:
                x = sum(widths[:i % columns]) + 2 * (i % columns) + _centre(widths[i % columns], w)
            else:
                x = _centre(grid, last) + sum(a.get("width", 150) + 2 for a in rest[:i - full])
            parts.append((Widget("button", 0, 0, w, 20, f"/actions/{i}", action), x, y))
        add(parts, grid, 22 * -(-len(actions) // columns) - 2)

    content = sum(h for _, h in sizes) + 10 * max(0, len(sizes) - 1)
    wide = max([w for w, _ in sizes] or [0])
    foot = 33 if footer else 5
    room = height - 33 - foot
    shown = min(content, room)
    top = min(63, height - foot - shown)
    x0 = _centre(width, wide + 20)
    y = top
    for parts, (w, h) in zip(rows, sizes):
        for widget, dx, dy in parts:
            widget.x, widget.y = x0 + 10 + _centre(wide, w) + dx, y + dy
            widgets.append(widget)
        y += h + 10
    if footer:
        total = sum(a.get("width", 150) for a, _ in footer) + 8 * (len(footer) - 1)
        x = _centre(width, total)
        for action, where in footer:
            widgets.append(Widget("button", x, height - 33 + 6, action.get("width", 150), 20, where, action, False))
            x += action.get("width", 150) + 8
    return Screen(width, height, widgets, (x0, top, wide + 20, shown), content, room)


def text_lines(widget: Widget, fonts: Fonts) -> list[tuple[Line, int, int]]:
    """(line, start x, top y) of a title, text or button label."""
    if widget.kind == "title":
        return [(line, widget.x, widget.y) for line in lay_out(widget.data, fonts)[:1]]
    if widget.kind == "text":
        out = []
        for i, line in enumerate(lay_out(widget.data, fonts, widget.w - 8)):
            out.append((line, widget.x + widget.w // 2 - int(-(-line.width // 1) / 2), widget.y + 4 + 9 * i))
        return out
    line = lay_out(widget.data.get("label", ""), fonts)[0]
    width = int(-(-line.width // 1))
    if width > widget.w - 4:
        return [(line, widget.x + 2, widget.y + 6)]
    return [(line, widget.x + widget.w // 2 - int(width / 2), widget.y + 6)]


# ---- drawing ---------------------------------------------------------------------------------
def _rgb(value: Any, default=(255, 255, 255)) -> tuple[int, int, int]:
    names = {"white": 0xFFFFFF, "black": 0, "gray": 0xAAAAAA, "dark_gray": 0x555555, "red": 0xFF5555, "gold": 0xFFAA00, "yellow": 0xFFFF55,
             "green": 0x55FF55, "aqua": 0x55FFFF, "blue": 0x5555FF, "light_purple": 0xFF55FF}
    if isinstance(value, str):
        value = int(value[1:], 16) if value.startswith("#") else names.get(value)
    return default if value is None else (value >> 16 & 255, value >> 8 & 255, value & 255)


def _letter(char: str) -> tuple[Image.Image, int]:
    """Stand-in picture for a vanilla letter: the kit's pixel font."""
    from pack_art import FONT_BODY, FONT_ROWS, letter
    try:
        w, cells = letter({"»": ">", "«": "<", "·": "•"}.get(char, char))
    except ValueError:
        w, cells = 5, [(x, y) for x in range(5) for y in range(4, 11) if x in (0, 4) or y in (4, 10)]
    image = Image.new("RGBA", (w + 1, FONT_ROWS))
    for x, y in cells:
        if 0 <= y < FONT_ROWS:
            image.putpixel((x, y), (255, 255, 255, 255))
    return image, -FONT_BODY


def draw_line(canvas: Image.Image, line: Line, x: int, y: int, clip: tuple[int, int, int, int] | None = None) -> None:
    layer = canvas if clip is None else Image.new("RGBA", canvas.size)
    for g in line.glyphs:
        if g.char == " ":
            continue
        if g.glyph is None:
            ImageDraw.Draw(layer).rectangle((x + g.x, y, x + g.x + 4, y + 7), outline=(255, 0, 80, 255))
            continue
        image, top = g.glyph.image, g.glyph.top
        if image is None:
            if not g.glyph.vanilla:
                continue
            image, lift = _letter(g.glyph.vanilla)
            top += lift
        colour, shadow = _rgb(g.style.get("color")), g.style.get("shadow_color")
        passes = [((0, 0), colour)]
        if shadow is None:
            passes.insert(0, ((1, 1), tuple(c // 4 for c in colour)))
        elif isinstance(shadow, int) and shadow & 0xFFFFFFFF and (shadow >> 24) & 255:
            passes.insert(0, ((1, 1), _rgb(shadow & 0xFFFFFF)))
        for (dx, dy), tint in passes:
            r, gr, b, a = image.split()
            tinted = Image.merge("RGBA", [c.point(lambda v, t=t: v * t // 255) for c, t in zip((r, gr, b), tint)] + [a.point(lambda v: 0 if v < 26 else v)])
            for step in ((0, 1) if g.style.get("bold") else (0,)):
                _over(layer, tinted, int(x + g.x + dx + step), int(y + top + dy))
    if clip is not None:
        cx, cy, cw, ch = clip
        box = (max(0, cx), max(0, cy), min(canvas.width, cx + cw), min(canvas.height, cy + ch))
        if box[2] > box[0] and box[3] > box[1]:
            canvas.alpha_composite(layer.crop(box), box[:2])


def _over(canvas: Image.Image, image: Image.Image, x: int, y: int) -> None:
    box = (max(0, -x), max(0, -y), min(image.width, canvas.width - x), min(image.height, canvas.height - y))
    if box[2] > box[0] and box[3] > box[1]:
        canvas.alpha_composite(image.crop(box), (x + box[0], y + box[1]))


def _sprite(fonts: Fonts, name: str, w: int, h: int) -> Image.Image:
    """A widget sprite of the pack (nine-sliced), or a grey box like the vanilla one."""
    path = f"assets/minecraft/textures/gui/sprites/{name}.png"
    if not fonts.pack or path not in fonts.pack:
        image = Image.new("RGBA", (w, h), (0, 0, 0, 255))
        image.paste((111, 111, 111, 255), (1, 1, w - 1, h - 1))
        return image
    source = Image.open(io.BytesIO(fonts.pack.read(path))).convert("RGBA")
    border = 0
    if path + ".mcmeta" in fonts.pack:
        beat = fonts.pack.json(path + ".mcmeta").get("animation")
        if beat:                                                                # the first frame of a moving sprite
            source = source.crop((0, 0, beat.get("width", source.width), beat.get("height", source.width)))
        border = fonts.pack.json(path + ".mcmeta").get("gui", {}).get("scaling", {}).get("border", 0)
    b = {k: border for k in ("left", "top", "right", "bottom")} if isinstance(border, int) else border
    if not any(b.values()) or source.size == (w, h):
        return source.resize((w, h), Image.NEAREST)
    out = Image.new("RGBA", (w, h))
    xs, ys = (0, b["left"], source.width - b["right"], source.width), (0, b["top"], source.height - b["bottom"], source.height)
    xd, yd = (0, b["left"], w - b["right"], w), (0, b["top"], h - b["bottom"], h)
    for i in range(3):
        for j in range(3):
            size = xd[i + 1] - xd[i], yd[j + 1] - yd[j]
            if min(size) > 0 and xs[i + 1] > xs[i] and ys[j + 1] > ys[j]:
                out.paste(source.crop((xs[i], ys[j], xs[i + 1], ys[j + 1])).resize(size, Image.NEAREST), (xd[i], yd[j]))
    return out


def _item(fonts: Fonts, stack: Any) -> tuple[Image.Image, float, float] | None:
    """First frame of a flat custom model behind `custom_model_data`: (picture, x, y) relative to the 16x16 icon."""
    try:
        kind = full_id(stack["id"]).split(":")[1]
        if kind == "player_head":                                                # nobody's head is known here: a stand-in of the same size
            return _head(fonts, stack)
        wanted = stack["components"]["minecraft:custom_model_data"]["strings"][0]
        case = next(c for c in fonts.pack.json(f"assets/minecraft/items/{kind}.json")["model"]["cases"] if c["when"] == wanted)
        namespace, path = case["model"]["model"].split(":")
        model = fonts.pack.json(f"assets/{namespace}/models/{path}.json")
        texture, gui, start = fonts.picture(model["textures"]["art"] + ".png"), model["display"]["gui"], model["elements"][0]["from"]
        size = round(16 * gui["scale"][0])
        frame = texture.crop((0, 0, texture.width, texture.width)).resize((size, size), Image.NEAREST)
        return frame, 8 + gui["translation"][0] + (start[0] - 8) * gui["scale"][0], 8 - gui["translation"][1] - (start[1] + 8) * gui["scale"][1]
    except (KeyError, TypeError, AttributeError, StopIteration, IndexError, ValueError):
        return None


def _head(fonts: Fonts, stack: dict) -> tuple[Image.Image, float, float]:
    from pack_icons import big
    wanted = stack["components"]["minecraft:custom_model_data"]["strings"][0]
    case = next(c for c in fonts.pack.json("assets/minecraft/items/player_head.json")["model"]["cases"] if c["when"] == wanted)
    namespace, path = case["model"]["base"].split(":")
    gui = fonts.pack.json(f"assets/{namespace}/models/{path}.json")["display"]["gui"]
    size = round(9.4 * gui["scale"][0])
    face = big("player").image().crop((5, 1, 20, 16)).resize((size, size), Image.NEAREST)
    return face, 8 + gui["translation"][0] - size / 2, 8 - (gui["translation"][1] - size * .24) - size / 2


def draw(dialog: dict, fonts: Fonts, gui: tuple[int, int] = (427, 240), backdrop: Image.Image | None = None) -> Image.Image:
    screen = arrange(dialog, fonts, gui)
    canvas = backdrop.convert("RGBA").resize(gui) if backdrop else Image.new("RGBA", gui, (72, 88, 84, 255))
    for widget in screen.widgets:
        clip = screen.area if widget.clipped else None
        if widget.kind == "warning":
            _over(canvas, _sprite(fonts, "dialog/warning_button", 20, 20), widget.x, widget.y)
        elif widget.kind in ("title", "text"):
            for line, x, y in text_lines(widget, fonts):
                draw_line(canvas, line, x, y, clip)
        elif widget.kind == "item":
            picture = _item(fonts, widget.data)
            if picture:
                _over(canvas, picture[0], round(widget.x + picture[1]), round(widget.y + picture[2]))
            else:
                _over(canvas, Image.new("RGBA", (16, 16), (160, 160, 160, 160)), widget.x, widget.y)
        elif widget.kind == "button":
            _over(canvas, _sprite(fonts, "widget/button", widget.w, 20), widget.x, widget.y)
            for line, x, y in text_lines(widget, fonts):
                draw_line(canvas, line, x, y, clip)
        elif widget.kind == "input":
            data, sort = widget.data, _short(widget.data["type"])
            y, h = widget.y, widget.h
            label = lay_out(data.get("label", ""), fonts)[0]
            if sort == "boolean":
                _over(canvas, _sprite(fonts, "widget/checkbox_selected" if data.get("initial") else "widget/checkbox", 17, 17), widget.x, y)
                draw_line(canvas, label, widget.x + 21, y + 4, clip)
                continue
            if sort == "text" and data.get("label_visible", True):
                draw_line(canvas, label, widget.x, y, clip)
                y, h = y + 13, h - 13
            _over(canvas, _sprite(fonts, {"text": "widget/text_field", "number_range": "widget/slider"}.get(sort, "widget/button"), widget.w, h), widget.x, y)
            if sort != "text":
                shown = data.get("initial", "") if sort == "number_range" else next((o.get("display", o["id"]) for o in data["options"] if isinstance(o, dict) and o.get("initial")), "")
                line = lay_out({"text": "", "extra": [data.get("label", ""), ": ", shown if isinstance(shown, dict) else str(shown)]}, fonts)[0]
                draw_line(canvas, line, widget.x + widget.w // 2 - int(line.width) // 2, y + 6, clip)
    return canvas


PAUSE_BUTTONS = (("menu.returnToGame", "Back to Game"), ("gui.advancements", "Advancements"), ("gui.stats", "Statistics"), ("menu.feedback", "Feedback..."), (None, "Report Bugs"),
                 ("menu.options", "Options..."), ("menu.playerReporting", "Player Reporting"), ("menu.disconnect", "Disconnect"))


def draw_pause(fonts: Fonts, gui: tuple[int, int] = (427, 240), extra: Any = None) -> Image.Image:
    """The pause screen of a multiplayer game. extra = external_title of the dialog in pause_screen_additions."""
    canvas = Image.new("RGBA", gui, (40, 46, 48, 255))
    middle, top = gui[0] // 2, int((gui[1] - 166) * 0.25) + 50
    title = lay_out(fonts.lang.get("menu.game", "Game Menu"), fonts)[0]
    slots = [(-102, 0, 204)] + [(x, y, 98) for y in (24, 48, 72) for x in (-102, 4)] + [(-102, 96, 204)]
    for (key, text), (x, y, w) in zip(PAUSE_BUTTONS, slots):
        label = fonts.lang.get(key, text) if key else extra or text
        _over(canvas, _sprite(fonts, "widget/button", w, 20), middle + x, top + y)
        line = lay_out(label, fonts)[0]
        draw_line(canvas, line, middle + x + w // 2 - int(line.width) // 2, top + y + 6)
    draw_line(canvas, title, middle - int(title.width) // 2, 40)
    return canvas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("source", help="datapack folder, datapack zip or one dialog .json")
    parser.add_argument("--pack", help="resource pack folder or zip")
    parser.add_argument("--client", help="your own 1.21.11 client.jar, to draw vanilla letters exactly")
    parser.add_argument("--page", help="dialog id; without it the ids are listed")
    parser.add_argument("--gui", default="427x240"), parser.add_argument("--scale", type=int, default=3)
    parser.add_argument("--plain", action="store_true", help="draw it without the resource pack")
    parser.add_argument("-o", "--out", default="dialog.png")
    args = parser.parse_args(argv)
    try:
        if args.source.endswith(".json"):
            dialog = json.loads(Path(args.source).read_text(encoding="utf-8"))
        else:
            files = Files(args.source)
            ids = {f"{m[1]}:{m[2]}": n for n in files.names if (m := re.fullmatch(r"data/([^/]+)/dialog/(.+)\.json", n))}
            if args.page not in ids:
                print("\n".join(sorted(ids)))
                return 0 if args.page is None else 2
            dialog = files.json(ids[args.page])
        gui = tuple(int(v) for v in args.gui.split("x"))
        image = draw(dialog, Fonts(None if args.plain else args.pack, args.client), gui)
    except (OSError, ValueError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    image.resize((image.width * args.scale, image.height * args.scale), Image.NEAREST).convert("RGB").save(args.out)
    print(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
