#!/usr/bin/env python3
"""Build RPG resource packs for Minecraft Java 1.21.11 from a short description: weapons with effects, armour, animated items, menus, HUD.

    python pack_kit.py example > my-pack.json          # a small description
    python pack_kit.py build my-pack.json out          # writes resource pack, data pack, commands.txt, strings.json, preview.png
    python pack_kit.py example --theme interface       # shop, profile, skills, crate, quests, calendar, settings, HUD in pixel frames
    python pack_kit.py example --theme desert-pirate   # a complete pack with shapes of its own
    python pack_kit.py kinds                           # every weapon, effect, helmet, wing, widget, look and source

From Python:  kit = Kit("demo"); kit.weapon("frostfang", "greatsword", blade="ice"); kit.write("out")

The tool computes font ascents, advances and negative spaces; you give pixel positions on the screen.
commands.txt has ready commands. strings.json has the same for plugins: title strings, glyphs per step, advances.
Needs Pillow and numpy. Nothing is read from the game and no vanilla file is written, except the few that are named in the output.
Check the result with pack_check.py. Guide: references/gui-hud-and-vfx.md.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import re
import shutil
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageEnhance

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mc_versions  # noqa: E402
import pack_art as art  # noqa: E402
import pack_armour as wear  # noqa: E402
import pack_frames as frames  # noqa: E402
import pack_icons as icons  # noqa: E402
import pack_items as props  # noqa: E402
import pack_screens as screens  # noqa: E402
import pack_skin as skin  # noqa: E402
import pack_vfx as vfx  # noqa: E402
import pack_weapons as arms  # noqa: E402

RESOURCE_FORMAT, DATA_FORMAT = (mc_versions.drawn(k)["min_format"] for k in ("resource", "data"))
NAME = re.compile(r"[a-z0-9_]+(/[a-z0-9_]+)*\Z")


class KitError(ValueError):
    """A description that cannot work; the message says what to change."""


_FOLDER = [Path(".")]                                                 # where relative PNG paths of a description start


def picture(value) -> Image.Image:
    """Anything a description may use as a picture: PNG path, icon name, typed rows, a ready item drawing or a small map."""
    if isinstance(value, art.Sprite):
        return value.image()
    if isinstance(value, Image.Image):
        return value.convert("RGBA")
    if isinstance(value, dict):
        if "rows" in value:                                            # typed as text; padded to 16x16 and outlined unless told otherwise
            s = art.drawing({k: v for k, v in value.items() if k in ("rows", "ramps")})
            page = art.Sprite(value.get("w", max(16, s.w)), value.get("h", max(16, s.h)))
            page.paste(s, value.get("x", (page.w - s.w) // 2), value.get("y", (page.h - s.h) // 2))
            return (page.outline() if value.get("outline", True) else page).image()
        if "png" in value:
            return art.drawing(value, base=_FOLDER[0]).image()
        if "draw" in value:
            return props.draw(value["draw"], **value.get("colours", {}))[0].image()
        if "map" in value:
            size, options = value["map"], {k: v for k, v in value.items() if k != "map"}
            try:
                return art.land_map(*size, **options).image()
            except TypeError as problem:
                raise KitError(f"map picture: {problem}") from None
    if isinstance(value, str) and value in art.ICON_NAMES:
        return art.Sprite(16, 16).paste(art.icon(value), 3, 3).outline().image()
    path = _FOLDER[0] / str(value)
    if not isinstance(value, str) or not path.is_file():
        raise KitError(f"picture {value!r}: give a PNG file, an icon name ({', '.join(art.ICON_NAMES)}), {{\"rows\": [...], \"ramps\": [...]}}, {{\"draw\": name}} or {{\"map\": [w, h]}}")
    with Image.open(path) as im:
        return im.convert("RGBA")


def snbt(value) -> str:
    """JSON is valid SNBT, so components can be pasted into commands. Non-ASCII stays readable."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


# ---- frame makers: one drawing in, a loop of frames out ------------------------------------------------------
def shine(image, count=12, colour=(255, 255, 255), rest=8):
    """A glint runs across the item; `rest` more frames hold it still, so it does not flicker."""
    image, out = picture(image), []
    span = image.width + image.height
    for i in range(count):
        f, at = image.copy(), (i + 0.5) / count * (span + 6) - 3
        for x in range(f.width):
            for y in range(f.height):
                r, g, b, a = f.getpixel((x, y))
                d = abs(x + y - at)
                if a and d < 2.2 and max(r, g, b) > 70:
                    k = 0.62 if d < 1 else 0.3
                    f.putpixel((x, y), (*(round(c + (w - c) * k) for c, w in zip((r, g, b), colour)), a))
        out.append(f)
    return out + [image.copy()] * rest


def pulse(image, count=8, strength=0.45):
    """The whole drawing breathes between its own colour and a brighter one."""
    image, out = picture(image), []
    alpha = image.getchannel("A")
    for i in range(count):
        k = (1 - math.cos(2 * math.pi * i / count)) / 2
        f = ImageEnhance.Brightness(image).enhance(1 + strength * round(k * 3) / 3)
        f.putalpha(alpha)
        out.append(f)
    return out


def spin(image, count=8):
    """A coin or gem that turns around its vertical axis."""
    image, out = picture(image), []
    for i in range(count):
        c = math.cos(2 * math.pi * i / count)
        w = max(2, round(image.width * abs(c)))
        w -= w % 2
        f = image.resize((max(2, w), image.height), Image.NEAREST)
        if c < 0:
            f = f.transpose(Image.FLIP_LEFT_RIGHT)
        if abs(c) < 0.9:
            f = Image.composite(ImageEnhance.Brightness(f).enhance(0.82 if i < count / 2 else 1.08), f, f.getchannel("A"))
        page = Image.new("RGBA", image.size)
        page.paste(f, ((image.width - f.width) // 2, 0))
        out.append(page)
    return out


def bob(image, count=8, height=1):
    """Floats up and down by whole pixels. Leave an empty row at the top and bottom."""
    image, out = picture(image), []
    for i in range(count):
        page = Image.new("RGBA", image.size)
        page.paste(image, (0, -round(height * math.sin(2 * math.pi * i / count))))
        out.append(page)
    return out


def cooldown_frames(image, steps=8):
    """Dark clock sweep for the cooldown look: frame 0 is almost ready, the last one has just been used."""
    image, out = picture(image), []
    c = (image.width - 1) / 2
    for i in range(1, steps + 1):
        f = image.copy()
        for x in range(f.width):
            for y in range(f.height):
                r, g, b, a = f.getpixel((x, y))
                turn = (math.degrees(math.atan2(x - c, c - y)) + 360) % 360
                if a and turn >= 360 * (1 - i / steps):
                    grey = (r * 3 + g * 5 + b * 2) // 10
                    f.putpixel((x, y), (*(round((grey * 0.6 + v * 0.4) * 0.45) for v in (r, g, b)), a))
        out.append(f)
    return out


MAKERS = {"shine": shine, "pulse": pulse, "spin": spin, "bob": bob}


def lean_pose(rotation, degrees, left=False):
    """Item pose rotation (the game applies z, then y, then x) with one more turn around the model's own x axis before it."""
    flip = -1 if left else 1                                          # the game negates y and z of left-hand poses
    a, b, c, d = (math.radians(v) for v in (rotation[0], rotation[1] * flip, rotation[2] * flip, degrees))
    ca, sa, cb, sb, cc, sc, cd, sd = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c), math.cos(d), math.sin(d)
    m = [[cb * cc, -cb * sc, sb], [ca * sc + sa * sb * cc, ca * cc - sa * sb * sc, -sa * cb], [sa * sc - ca * sb * cc, sa * cc + ca * sb * sc, ca * cb]]
    m = [[r[0], r[1] * cd + r[2] * sd, -r[1] * sd + r[2] * cd] for r in m]
    y = math.asin(max(-1, min(1, m[0][2])))
    if abs(m[0][2]) < 0.99999:
        x, z = math.atan2(-m[1][2], m[2][2]), math.atan2(-m[0][1], m[0][0])
    else:                                                             # looking along the axis: x and z turn the same way
        x, z = math.atan2(m[2][1], m[1][1]), 0.0
    return [round(math.degrees(x), 3), round(math.degrees(y) * flip, 3), round(math.degrees(z) * flip, 3)]


# ---- item definition nodes ---------------------------------------------------------------------------------
class Looks:
    """Turns {"by": ...} into an item definition tree. Every look accepts other looks inside it."""

    KINDS = ("use", "count", "damage", "cooldown", "text", "number", "flag", "selected", "view", "daytime", "compass", "month", "world", "layers", "empty")

    def __init__(self, ns):
        self.ns = ns

    def __call__(self, spec):
        if isinstance(spec, str):
            return {"type": "minecraft:model", "model": spec if ":" in spec else f"{self.ns}:item/{spec}"}
        if not isinstance(spec, dict):
            raise KitError(f"a look is a model name or an object, got {spec!r}")
        if "type" in spec:
            return spec                                              # already an item definition node
        if "layers" in spec:
            return {"type": "minecraft:composite", "models": [self(s) for s in spec["layers"]]}
        if spec.get("empty"):
            return {"type": "minecraft:empty"}
        kind = spec.get("by")
        if kind not in self.KINDS:
            raise KitError(f"unknown look {kind!r}; use one of {', '.join(self.KINDS)}")
        return getattr(self, "_" + kind)(spec)

    def _steps(self, spec, prop, **extra):
        steps = sorted(spec["steps"], key=lambda s: s[0])
        first = spec.get("idle", steps[0][1])
        return {"type": "minecraft:range_dispatch", "property": f"minecraft:{prop}", **extra, "fallback": self(first), "entries": [{"threshold": t, "model": self(m)} for t, m in steps]}

    def _use(self, spec):
        """steps in seconds since the button went down."""
        held = self._steps({"steps": spec["steps"], "idle": spec["steps"][0][1]}, "use_duration", scale=0.05)
        return {"type": "minecraft:condition", "property": "minecraft:using_item", "on_false": self(spec["idle"]), "on_true": held}

    def _count(self, spec):
        return self._steps(spec, "count", normalize=False)

    def _damage(self, spec):
        return self._steps(spec, "damage", normalize=True)

    def _cooldown(self, spec):
        """steps: part of the cooldown that is left, 0 (ready) to 1 (just used)."""
        return self._steps({**spec, "idle": spec["ready"]}, "cooldown")

    def _text(self, spec):
        return {"type": "minecraft:select", "property": "minecraft:custom_model_data", "index": spec.get("index", 0), "cases": [{"when": k, "model": self(v)} for k, v in spec["cases"].items()], "fallback": self(spec["fallback"])}

    def _number(self, spec):
        return self._steps(spec, "custom_model_data", index=spec.get("index", 0))

    def _flag(self, spec):
        return {"type": "minecraft:condition", "property": "minecraft:custom_model_data", "index": spec.get("index", 0), "on_true": self(spec["on"]), "on_false": self(spec["off"])}

    def _selected(self, spec):
        return {"type": "minecraft:condition", "property": "minecraft:selected", "on_true": self(spec["on"]), "on_false": self(spec["off"])}

    def _view(self, spec):
        """gui: slots, ground, frames and shelves. hand: everything else. head: worn."""
        cases = [{"when": ["gui", "ground", "fixed", "on_shelf"], "model": self(spec["gui"])}]
        if "head" in spec:
            cases.append({"when": "head", "model": self(spec["head"])})
        return {"type": "minecraft:select", "property": "minecraft:display_context", "cases": cases, "fallback": self(spec["hand"])}

    def _dial(self, frames, **node):
        n = len(frames)
        entries = [{"threshold": i - 0.5, "model": self(frames[i % n])} for i in range(1, n + 1)]
        return {"type": "minecraft:range_dispatch", **node, "scale": n, "fallback": self(frames[0]), "entries": entries}

    def _daytime(self, spec):
        """source: daytime, moon_phase or random."""
        return self._dial(spec["frames"], property="minecraft:time", source=spec.get("source", "daytime"), wobble=False)

    def _compass(self, spec):
        return self._dial(spec["frames"], property="minecraft:compass", target=spec.get("target", "spawn"), wobble=spec.get("wobble", True))

    def _month(self, spec):
        """cases: {"03,04,05": look}. Uses the clock of the player's computer."""
        return {"type": "minecraft:select", "property": "minecraft:local_time", "pattern": "MM", "cases": [{"when": k.split(","), "model": self(v)} for k, v in spec["cases"].items()], "fallback": self(spec["fallback"])}

    def _world(self, spec):
        return {"type": "minecraft:select", "property": "minecraft:context_dimension", "cases": [{"when": k, "model": self(v)} for k, v in spec["cases"].items()], "fallback": self(spec["fallback"])}


# ---- glyphs and spaces -------------------------------------------------------------------------------------
WIDGET_KEYS = {"slots": ("state", "theme"), "label": ("x", "y", "ramp", "level", "align"), "icon": ("x", "y", "ramps", "size"), "panel": ("theme", "body", "studs"), "line": (), "bar": ("fill", "ramp", "ticks"),
               "button": ("text", "icon", "state", "ramp"), "link": ("on",), "picture": ("x", "y"), **screens.KINDS}
HUD_KEYS = {"gauge": ("icon", "ramp", "ticks", "mirror", "steps", "source", "max"), "compass": ("steps", "source", "letters"), "number": ("ramp", "source"), "frame": ("body", "studs", "border"), "label": ("ramp", "level"), "picture": ("wrap", "source", "max"),
            "states": ("source", "max", "wrap"), "digits": ("style", "before", "after", "source"), "component": (), "orb": ("overlay", "ramp", "source", "max", "mark"), "cells": ("overlay", "ramp", "icon", "count", "mirror", "source", "max", "hide_full"), "tracker": ("title", "steps", "icon", "source")}


class Glyphs:
    """One font file. Pictures get private-use characters; shift(n) moves the cursor by any whole number of pixels."""

    POWERS = (1, 2, 4, 8, 16, 32, 64, 128, 256)

    def __init__(self, kit, font):
        self.kit, self.font, self.next, self.providers = kit, font, 0xE100, []
        self.width: dict[str, int] = {}
        self.spaces = {}
        for i, p in enumerate(self.POWERS):
            self.spaces[p], self.spaces[-p] = chr(0xE010 + i), chr(0xE020 + i)
        self.providers.append({"type": "space", "advances": {**{c: n for n, c in self.spaces.items()}, " ": 4}})

    def shift(self, pixels: int) -> str:
        pixels = int(pixels)
        sign, left, out = (1 if pixels > 0 else -1), abs(pixels), ""
        for p in reversed(self.POWERS):
            while left >= p:
                out, left = out + self.spaces[sign * p], left - p
        return out

    def add(self, name: str, images, ascent: int, columns: int | None = None) -> list[str]:
        """Images of one size become one sheet. Returns one character per image. A blank image is not allowed:
        the game measures the drawn width, so every picture gets the same advance from an invisible-looking corner pixel."""
        images = [picture(i) for i in (images if isinstance(images, (list, tuple)) else [images])]
        w, h = images[0].size
        if any(i.size != (w, h) for i in images):
            raise KitError(f"glyph sheet {name}: all pictures must have the same size")
        if w > 256 or h > 256:
            raise KitError(f"glyph {name} is {w}x{h}; the game accepts 256x256 at most, split it")
        if ascent > h:
            raise KitError(f"glyph {name}: its top would be {ascent} px above the text line, but the picture is only {h} px high. Add {ascent - h} empty rows below it")
        columns = columns or max(1, min(len(images), 1024 // w))
        rows = math.ceil(len(images) / columns)
        sheet = Image.new("RGBA", (w * columns, h * rows))
        chars = []
        for i, im in enumerate(images):
            im = im.copy()
            if im.getchannel("A").crop((w - 1, 0, w, h)).getextrema()[1] == 0:
                im.putpixel((w - 1, h - 1), (0, 0, 0, 1))              # alpha 1 of 255: keeps the advance at w + 1
            sheet.paste(im, (w * (i % columns), h * (i // columns)))
            chars.append(chr(self.next + i))
        self.next += columns * rows
        self.kit.image(f"textures/font/{name}.png", sheet)
        grid = ["".join(chars[r * columns + c] if r * columns + c < len(chars) else "\0" for c in range(columns)) for r in range(rows)]
        self.providers.append({"type": "bitmap", "file": f"{self.kit.ns}:font/{name}.png", "height": h, "ascent": ascent, "chars": grid})
        self.width.update({c: w + 1 for c in chars})
        return chars

    def at(self, char: str, x: int) -> str:
        """Draw one glyph x pixels from the cursor and come back to the same cursor."""
        return self.shift(x) + char + self.shift(-x - self.width[char])

    def write_file(self):
        self.kit.json(f"font/{self.font}.json", {"providers": self.providers})


LETTER_W = 8
SLOTS = {"helmet": "head", "chestplate": "chest", "leggings": "legs", "boots": "feet"}
DIGITS = {"1": ["..#.", ".##.", "..#.", "..#.", "..#.", "..#.", ".###"]}                       # as wide as the other digits


class Kit:
    """Collects both packs in memory. Every method can be called from Python; build() calls them from a JSON description."""

    def __init__(self, namespace: str, title: str = "Made with pack_kit", fonts=("gui", "hud")):
        if not re.fullmatch(r"[a-z0-9_.-]+", namespace):
            raise KitError("the namespace may only use a-z 0-9 _ - .")
        self.ns, self.title = namespace, title
        self.res: dict[str, bytes] = {}
        self.dat: dict[str, bytes] = {}
        self.look = Looks(namespace)
        self.commands: list[tuple[str, str]] = []
        self.strings: dict = {"namespace": namespace, "fonts": {}, "menus": {}, "hud": {}, "effects": {}, "items": {}}
        self.lang: dict[str, dict[str, str]] = {"en_us": {}}
        self.items: dict[str, dict] = {}
        self.ghosts: dict[str, dict] = {}                              # invisible items of menus: a name to read and a place to click
        self._look = None                                              # parts that a HUD look of interface() brings
        self.style = None                                              # frames of menus and buttons that do not say it themselves; None = the flat ones
        self.skin: dict = {}                                           # replaced vanilla sprites, for the HUD preview
        self.effects: dict[str, dict] = {}
        self._place: dict[str, tuple] = {}                             # where each effect belongs, seen from the player
        self.preview: dict[str, list] = {}                             # section: [(name, pictures)]
        self.words: dict[str, list] = {}                               # menu: every piece of text with its place
        self.thumbs: dict[str, Image.Image] = {}                       # what an item looks like in a slot
        self.gui_font, self.hud_font = Glyphs(self, fonts[0]), Glyphs(self, fonts[1])
        self._rows: dict[int, str] = {}
        self._hud: dict[str, list] = {}
        self._gauges: dict[str, dict] = {}
        self._screen: list = []
        self._hud_folder, self._plain, self._skin_key = "hud", {}, None
        self.shader_features: dict = {}                                # wishes for core_shader_kit.py; add your own before write()

    # -- files
    def _put(self, half, path, body: bytes):
        if half.get(path, body) != body:
            raise KitError(f"two different things want to write {path}; rename one of them")
        half[path] = body

    def json(self, path, value, half="res", ns=None):
        side = "assets" if half == "res" else "data"
        self._put(getattr(self, half), f"{side}/{ns or self.ns}/{path}", (json.dumps(value, ensure_ascii=False, indent=1) + "\n").encode())

    def image(self, path, image, ns=None):
        raw = io.BytesIO()
        picture(image).save(raw, "PNG", optimize=True)
        self._put(self.res, f"assets/{ns or self.ns}/{path}", raw.getvalue())

    def function(self, name, lines):
        text = "\n".join(lines) if isinstance(lines, (list, tuple)) else lines
        self._put(self.dat, f"data/{self.ns}/function/{name}.mcfunction", (text.rstrip("\n") + "\n").encode())

    @staticmethod
    def _only(what, given, allowed):
        """No option is ignored in silence."""
        if set(given) - set(allowed):
            raise KitError(f"{what}: unknown option {', '.join(sorted(set(given) - set(allowed)))}; use {', '.join(sorted(allowed))}")

    def _show(self, section, name, pictures):
        pictures = [picture(p) for p in pictures]
        self.preview.setdefault(section, []).append((name, pictures))
        first = pictures[0]
        if section == "buttons":
            self.thumbs[f"button/{name}"] = first
        elif section in ("weapons", "items"):
            self.thumbs[name] = first if first.width <= 16 else first.resize((16, 16), Image.BOX)

    def _name(self, name):
        if not NAME.match(name):
            raise KitError(f"name {name!r}: use a-z 0-9 _ and / only")
        return name

    def say(self, key, texts):
        """Register one text per language ({"en_us": .., "vi_vn": ..} or a plain string) and return the text component."""
        texts = {"en_us": texts} if isinstance(texts, str) else texts
        for lang, value in texts.items():
            self.lang.setdefault(lang, {})[key] = value
        return {"translate": key, "fallback": texts.get("en_us") or next(iter(texts.values()))}

    # -- items
    def define(self, name, look, **options):
        """Item definition. Options are the top-level ones: oversized_in_gui, hand_animation_on_swap, swap_animation_scale."""
        self.json(f"items/{self._name(name)}.json", {"model": self.look(look), **options})

    def model(self, name, texture_images, pose=None, ticks=2, interpolate=False, order=None):
        """A flat item model that the game gives thickness. Several images become an animated texture."""
        frames = [picture(i) for i in (texture_images if isinstance(texture_images, (list, tuple)) else [texture_images])]
        self._name(name)
        w, h = frames[0].size
        if any(f.size != (w, h) for f in frames):
            raise KitError(f"{name}: all frames must have the same size")
        if w != h:
            raise KitError(f"{name}: item pictures are square, this one is {w}x{h}")
        unique, index = [], []                                        # equal frames share one place on the strip
        for f in frames:
            raw = f.tobytes()
            if raw not in unique:
                unique.append(raw)
            index.append(unique.index(raw))
        index = [index[i] for i in order] if order else index
        strip = Image.new("RGBA", (w, h * len(unique)))
        for i, raw in enumerate(unique):
            strip.paste(Image.frombytes("RGBA", (w, h), raw), (0, h * i))
        self.image(f"textures/item/{name}.png", strip)
        if len(unique) > 1:
            packed, i = [], 0
            while i < len(index):                                     # runs of one frame become one entry with a longer time
                j = i
                while j < len(index) and index[j] == index[i]:
                    j += 1
                packed.append(index[i] if j - i == 1 else {"index": index[i], "time": ticks * (j - i)})
                i = j
            self.json(f"textures/item/{name}.png.mcmeta", {"animation": {"frametime": ticks, **({"interpolate": True} if interpolate else {}), "frames": packed}})
        body = {"parent": "minecraft:item/generated", "textures": {"layer0": f"{self.ns}:item/{name}"}}
        if pose:
            body["display"] = arms.POSES[pose] if isinstance(pose, str) else pose
        self.json(f"models/item/{name}.json", body)

    def glow_model(self, name, frames, pose="tool", ticks=3):
        """Sheets in front of and behind the item that ignore darkness, as two models <name>_a and <name>_b.
        Items are shaded by the axis their faces point to. The sheet is an "up" face, the brightest one, leaning by 40 degrees
        in the model and by the other 50 in the pose, so it ends parallel to the item and keeps the light of an up face."""
        frames = [picture(f) for f in frames]
        w = frames[0].width
        strip = Image.new("RGBA", (w, w * len(frames)))
        for i, f in enumerate(frames):
            strip.paste(f, (0, w * i))
        self.image(f"textures/item/{name}.png", strip)
        if len(frames) > 1:
            self.json(f"textures/item/{name}.png.mcmeta", {"animation": {"frametime": ticks}})
        display = arms.POSES[pose] if isinstance(pose, str) else pose
        for side, lean, uv in (("a", 1, [0, 0, 16, 16]), ("b", -1, [0, 16, 16, 0])):
            turned = {k: {**v, "rotation": lean_pose(v["rotation"], 50 * lean, k.endswith("lefthand"))} for k, v in display.items()}
            self.json(f"models/item/{name}_{side}.json", {"textures": {"t": f"{self.ns}:item/{name}", "particle": f"{self.ns}:item/{name}"}, "gui_light": "front", "display": turned,
                                                          "elements": [{"from": [0, 8.6, 0], "to": [16, 8.6, 16], "rotation": {"origin": [8, 8, 8], "axis": "x", "angle": 40 * lean}, "shade": False, "light_emission": 15, "faces": {"up": {"uv": uv, "texture": "#t"}}}]})
        return [f"{name}_a", f"{name}_b"]

    def register(self, name, base="stick", title=None, lore=None, tooltip=None, colour="#FFFFFF", data=None, **components):
        """Remember how the item is given and write give/<name>. components are item components without "minecraft:"."""
        title = title or name.split("/")[-1].replace("_", " ").title()
        body = {"item_model": f"{self.ns}:{name}", "item_name": {**self.say(f"item.{self.ns}.{name.replace('/', '.')}", title), "color": colour}}
        if lore:
            body["lore"] = [{**self.say(f"item.{self.ns}.{name.replace('/', '.')}.lore", lore), "color": "#C9BBA8", "italic": False}]
        if tooltip:
            body["tooltip_style"] = f"{self.ns}:{tooltip}"
        body["custom_data"] = {self.ns: {"id": name, **(data or {})}}
        body.update(components)
        self.items[name] = {"id": f"minecraft:{base}", "components": {f"minecraft:{k}": v for k, v in body.items()}}
        argument = f"minecraft:{base}[" + ",".join(f"{k}={snbt(v)}" for k, v in body.items()) + "]"
        self.function(f"give/{name}", [f"give @s {argument}"])
        self.commands.append(("give", f"/function {self.ns}:give/{name}"))
        self.strings["items"][name] = {"material": base.upper(), "item_model": f"{self.ns}:{name}"}
        return argument

    def stack(self, name, count=1, **extra):
        """An item as it is written in block or entity data."""
        if name.startswith("minecraft:") or name == "player_head":        # any vanilla item; player_head becomes the one who opens the menu
            return {"id": name if ":" in name else "minecraft:player_head", "count": count, **({"components": {f"minecraft:{k}": v for k, v in extra.items()}} if extra else {})}
        e = self.items.get(name) or self.ghosts[name]
        return {"id": e["id"], "count": count, "components": {**e["components"], **{f"minecraft:{k}": v for k, v in extra.items()}}}

    def animated(self, name, image=None, make=None, frames=None, draw=None, colours=None, ticks=None, interpolate=False, order=None, pose=None, base="stick", look=None, **give):
        """An item whose picture moves by itself. One of: draw="flask" with colours={"ramp": ..}, image + make (shine, pulse, spin, bob), frames=[...].
        The dials (compass, sundial) and the crate get their own look: direction, time of day, held use button."""
        if draw:
            frames = props.draw(draw, **(colours or {}))
            if draw in props.DIALS or draw == "crate":
                for i, f in enumerate(frames):
                    self.model(f"{name}_{i}", f, pose)
                models = [f"{name}_{i}" for i in range(len(frames))]
                self.define(name, look or ({"by": "compass", "frames": models} if draw == "compass" else {"by": "daytime", "frames": models} if draw == "sundial" else {"by": "use", "idle": models[0], "steps": [[0.3 * i, m] for i, m in enumerate(models)]}))
                self._show("items", name, [frames[len(frames) // 2]])
                if draw == "crate":
                    give.setdefault("consumable", {"consume_seconds": 3600, "animation": "none", "sound": "minecraft:block.chest.open", "has_consume_particles": False})
                return self.register(name, base, **give)
        ticks = ticks or props.TICKS.get(draw, 2)
        if frames is None:
            if make not in MAKERS:
                raise KitError(f"{name}: give frames, or make = one of {', '.join(MAKERS)}")
            frames = MAKERS[make](image)
        self.model(name, frames, pose, ticks, interpolate, order)
        self.define(name, look or name)
        self._show("items", name, [frames[0]])
        return self.register(name, base, **give)

    def item(self, name, image=None, draw=None, colours=None, pose=None, base="stick", **give):
        """One still picture as an item: skill icons, currency, materials."""
        image = props.draw(draw, **(colours or {}))[0] if draw else image
        self.model(name, image, pose)
        self.define(name, name)
        self._show("items", name, [image])
        return self.register(name, base, **give)

    def cooldown_item(self, name, image=None, draw=None, colours=None, effect=None, seconds=5, steps=8, base="stick", use_seconds=0.05, look=None, **give):
        """An item that is used with the right button and then darkens like a clock until it is ready again.
        The game starts the cooldown only when the item was really used up, so the data pack hands it back (see give/)."""
        if effect and effect not in self.effects:
            raise KitError(f"cooldown item {name}: make the effect {effect!r} first")
        image = props.draw(draw, **(colours or {}))[0] if draw else image
        self.model(name, image)
        shades = cooldown_frames(image, steps)
        for i, f in enumerate(shades, 1):
            self.model(f"{name}_cd{i}", f)
        swept = {"by": "cooldown", "ready": look or name, "steps": [[0.001 if i == 0 else i / steps, f"{name}_cd{i + 1}"] for i in range(steps)]}
        self.define(name, {"by": "view", "gui": swept, "hand": look or name})
        self._show("items", name, [image, shades[steps // 2]])
        argument = self.register(name, base, consumable={"consume_seconds": use_seconds, "animation": "none", "has_consume_particles": False, "sound": give.pop("sound", "minecraft:block.amethyst_block.chime")},
                                 use_cooldown={"seconds": seconds, "cooldown_group": f"{self.ns}:{name.replace('/', '_')}"}, **give)
        self.json(f"advancement/hook/used_{name.replace('/', '_')}.json", {"criteria": {"used": {"trigger": "minecraft:consume_item", "conditions": {"item": {"predicates": {"minecraft:custom_data": "{%s:{id:\"%s\"}}" % (self.ns, name)}}}}}, "rewards": {"function": f"{self.ns}:hook/used_{name.replace('/', '_')}"}}, "dat")
        self.function(f"hook/used_{name.replace('/', '_')}", [f"advancement revoke @s only {self.ns}:hook/used_{name.replace('/', '_')}", f"execute unless entity @s[gamemode=creative] run function {self.ns}:give/{name}", f"function {self.ns}:fx/{effect}" if effect else "# Your skill goes here."])
        return argument

    def weapon(self, name, kind="sword", glow=None, pose=None, effect=None, charge=None, charge_ticks=20, base=None, image=None, **options):
        """A 2D weapon with a hand pose. glow: ramps that shine in the dark. effect: played on each hit and after charging.
        charge: effect shown while the right button is held for charge_ticks."""
        give = {k: options.pop(k) for k in ("title", "lore", "tooltip", "colour", "rarity", "attribute_modifiers", "enchantments", "enchantment_glint_override") if k in options}
        pose = pose or arms.POSE_OF.get(kind, "tool")
        for used in (effect, charge):
            if used and used not in self.effects:
                raise KitError(f"weapon {name}: make the effect {used!r} first")
        if glow and (kind in arms.FRAMES and image is None or kind == "shield"):
            raise KitError(f"weapon {name}: glow does not work for {kind}, whose model changes while it is used")
        if image is not None:
            colours = {k: options.pop(k) for k in arms.DEFAULTS if k in options}
            if options:
                raise KitError(f"weapon {name}: a picture cannot use {', '.join(sorted(options))}")
            if isinstance(image, art.Sprite):
                sprite = image
            elif isinstance(image, Image.Image):
                sprite = art.Sprite.from_image(image)
            else:
                sprite = art.drawing(image, list(arms.DEFAULTS), {**arms.DEFAULTS, **colours}, _FOLDER[0])
            side = max(16, sprite.w, sprite.h)
            sprite = art.Sprite(side, side).paste(sprite, (side - sprite.w) // 2, (side - sprite.h) // 2)
        else:
            sprite = arms.weapon(kind, **options)
        frames = arms.FRAMES.get(kind, 1) if image is None else 1
        if frames > 1:
            stages = [sprite] + [arms.weapon(kind, pull=i, **options) for i in range(1, frames)]
            for i, stage in enumerate(stages):
                self.model(name if i == 0 else f"{name}_pull{i}", stage, pose)
            if kind == "bow":
                self.define(name, {"by": "use", "idle": name, "steps": [[0, f"{name}_pull1"], [0.65, f"{name}_pull2"], [0.9, f"{name}_pull3"]]})
            else:
                drawn = {"type": "minecraft:range_dispatch", "property": "minecraft:crossbow/pull", "fallback": self.look(name), "entries": [{"threshold": t, "model": self.look(f"{name}_pull{k}")} for t, k in ((0.3, 1), (0.7, 2))]}
                self.define(name, {"type": "minecraft:select", "property": "minecraft:charge_type", "cases": [{"when": ["arrow", "rocket"], "model": self.look(f"{name}_pull3")}],
                                   "fallback": {"type": "minecraft:condition", "property": "minecraft:using_item", "on_false": self.look(name), "on_true": drawn}})
        else:
            self.model(name, sprite, pose)
            look = name
            if glow:
                light = arms.glow(sprite, [glow] if isinstance(glow, str) else glow)
                fades = []
                for a in (255, 215, 160, 110, 80, 110, 160, 215):
                    f = light.copy()
                    f.putalpha(light.getchannel("A").point(lambda v, a=a: a if v else 0))
                    fades.append(f)
                look = {"layers": [name, *self.glow_model(f"{name}_glow", fades, pose)]}
            if kind == "shield" and pose == "shield":                  # raised in front of the body while the button is held
                self.json(f"models/item/{name}_up.json", {"parent": f"{self.ns}:item/{name}", "display": arms.POSES["shield_up"]})
                look = {"by": "use", "idle": name, "steps": [[0, f"{name}_up"]]}
            self.define(name, look)
        self._show("weapons", name, [sprite])
        data, extra, shoots = {}, {}, kind in arms.FRAMES
        if effect:
            data["effect"] = effect
            if shoots:
                data["shot"] = True                                    # played on the target instead of in front of the player
        if charge and (shoots or kind == "shield" or not effect):
            raise KitError(f"weapon {name}: charge needs an effect and a weapon whose use button is free, not a {kind}")
        if effect and not shoots and kind != "shield":
            data["charge"], data["ticks"] = charge or "", charge_ticks
            extra["consumable"] = {"consume_seconds": 3600, "animation": "none", "sound": "minecraft:intentionally_empty", "has_consume_particles": False}
            extra["use_effects"] = {"speed_multiplier": 0.6, "can_sprint": False}
        return self.register(name, base or {"bow": "bow", "crossbow": "crossbow", "shield": "shield"}.get(kind, "iron_sword"), data=data, max_stack_size=1, **{**extra, **give})

    # -- effects
    def effect(self, name, kind="slash", ramp="ice", accent=None, motif="none", count=10, ticks=1, size=None, scale=None, roll=0, tilt=None, seconds=None, offset=None, sound=None, seed=7, images=None, plane=None):
        """Sprite-sheet effect on an item display. The server only sends one number per frame; nothing runs while no effect is alive.
        roll: a flat cut leans to one side by this many degrees. tilt: its far edge drops, so that the player sees it from above (default 22). seconds: how long a looping effect stays. offset: [left, up, forward] from the eyes (floor: from the feet)."""
        self._name(name)
        frames = [picture(i) for i in images] if images else vfx.frames(kind, ramp, accent, motif, count, size, seed)
        plane = plane or (vfx.KINDS[kind][1] if kind in vfx.KINDS else "camera")
        n, count = frames[0].width, len(frames)
        columns = max(1, min(count, 512 // n))
        self.image(f"textures/item/fx/{name}.png", vfx.strip(frames, columns))
        sheet_w, sheet_h = n * columns, n * math.ceil(count / columns)
        ref = f"{self.ns}:item/fx/{name}"
        for i in range(count):
            u, v = 16 * n * (i % columns) / sheet_w, 16 * n * (i // columns) / sheet_h
            u1, v1 = u + 16 * n / sheet_w, v + 16 * n / sheet_h
            face, sheet = {"uv": [u, v, u1, v1], "texture": "#t"}, {"from": [0, 8, 0], "to": [16, 8, 16]}
            under = {"uv": [u, v1, u1, v], "texture": "#t"}
            lean = lambda axis, angle: {"rotation": {"origin": [8, 8, 8], "axis": axis, "angle": angle}}
            if plane in ("flat", "floor"):
                parts = [{**sheet, "faces": {"up": face, "down": under}}]
            elif plane == "facing":
                parts = [{**sheet, **lean("x", 40), "faces": {"up": face, "down": under}}]
            else:                                                      # see glow_model: an "up" face is lit best, the display turns it upright
                parts = [{**sheet, **lean("x", -40), "faces": {"up": {"uv": [u1, v1, u, v], "texture": "#t"}}}]
            self.json(f"models/item/fx/{name}/{i}.json", {"textures": {"t": ref, "particle": ref}, "elements": [{**e, "shade": False, "light_emission": 15} for e in parts]})
        self.define(f"fx/{name}", {"by": "number", "steps": [[i, f"fx/{name}/{i}"] for i in range(count)]})
        loop = kind in vfx.LOOPS if images is None else bool(seconds)
        life = round((seconds or (3 if kind == "circle" else 1)) * 20) if loop else count * ticks
        scale = scale or (0.6 if kind == "burst" and images is None else 1)
        k = round(scale * n / 16, 3)
        stab = kind in vfx.STABS and images is None
        if stab and offset is None:                                    # below the eye and sloping down, so that one looks onto the blade of light
            offset = [0, -0.62, round(k / 2 + 0.1, 3)]
        elif plane == "flat" and offset is None:    # 0.8 blocks away from the eye, measured across the sheet; closer looks like a line
            lean, side = math.radians(22 if tilt is None else tilt), math.radians(roll)
            offset = [round(v, 3) for v in (0.8 * math.sin(side), -0.8 * math.cos(side) * math.cos(lean), 0.7 - 0.8 * math.cos(side) * math.sin(lean))]
        x, y, z = offset or {"flat": (0, -0.45, 0.35), "floor": (0, 0.06, 0), "camera": (0, -0.25, 1.6), "upright": (0, n / 32 * scale, 2.2), "facing": (0, -0.2, 1.5)}[plane]
        turned = {"camera": 50, "upright": 50, "facing": -50}.get(plane, 0) + ((12 if stab else 22) if tilt is None else tilt if plane == "flat" else 0) * (plane == "flat")
        a, b = math.radians(turned) / 2, math.radians(roll) / 2
        quaternion = (math.sin(a) * math.cos(b), -math.sin(a) * math.sin(b), math.cos(a) * math.sin(b), math.cos(a) * math.cos(b))
        shown = {"id": "minecraft:stick", "count": 1, "components": {"minecraft:item_model": f"{self.ns}:fx/{name}", "minecraft:custom_model_data": {"floats": [0.0]}}}
        turn = {"camera": "center", "upright": "vertical"}.get(plane, "fixed")
        tags = [f"{self.ns}.fx", f"{self.ns}.fx.{name.replace('/', '.')}"]
        entity = (f'{{Tags:{snbt(tags)},item:{snbt(shown)},item_display:"none",billboard:"{turn}",brightness:{{sky:15,block:15}},view_range:1f,teleport_duration:1,'
                  f"transformation:{{left_rotation:[{','.join(f'{q:.4f}f' for q in quaternion)}],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],scale:[{k}f,{k}f,{k}f]}}}}")
        floor = plane in ("floor", "upright")
        place = f"rotated ~ 0 positioned ^{x} ^{y} ^{z}" if floor else f"anchored eyes positioned ^{x} ^{y} ^{z}"
        self._place[name] = place, floor
        self.function(f"fx/{name}", [f"# Plays the effect for whoever runs it: /function {self.ns}:fx/{name}", f"execute {place} summon minecraft:item_display run function {self.ns}:fx/{name}/start"]
                      + ([f"playsound {sound} player @a ~ ~ ~"] if sound else []))
        self.function(f"fx/{name}/start", ["# Runs as the new display; the rotation is still the one of the player.", f"data merge entity @s {entity}", f"rotate @s ~ {'0' if floor else '~'}", f"scoreboard players set @s {self.ns}.fx 0",
                                           f"scoreboard players set @s {self.ns}.fx_end {life}", f"scoreboard players set @s {self.ns}.fx_step {ticks}", f"scoreboard players set @s {self.ns}.fx_count {count}", f"schedule function {self.ns}:fx/tick 1t replace"])
        self.effects[name] = {"frames": count, "ticks": ticks, "life": life, "loop": loop, "scale": k, "plane": plane, "item_model": f"{self.ns}:fx/{name}"}
        self.strings["effects"][name] = {**self.effects[name], "offset": [x, y, z], "left_rotation": [round(q, 4) for q in quaternion], "billboard": turn, "sound": sound}
        self.commands.append(("effect", f"/function {self.ns}:fx/{name}"))
        self._show("effects", name, [frames[round(i * (count - 2) / 5)] for i in range(6)] if not loop else [frames[i * count // 6] for i in range(6)])
        return self.effects[name]

    def particle(self, particle: str, name: str, kind="burst", ramp="ice", accent=None, motif="none", count=8, size=32, seed=7):
        """Give a vanilla particle new frames. One /particle command, no entity, smooth on every client, but it changes that
        particle everywhere. Good candidates are particles with an age-based strip that you do not need: sonic_boom, sweep_attack, gust."""
        frames = vfx.frames(kind, ramp, accent, motif, count, size, seed)
        for i, f in enumerate(frames):
            self.image(f"textures/particle/{name}_{i}.png", f)
        self.json(f"particles/{particle}.json", {"textures": [f"{self.ns}:{name}_{i}" for i in range(count)]}, ns="minecraft")
        self.commands.append(("particle", f"/particle minecraft:{particle} ^ ^1.4 ^1.5"))

    # -- armour
    def armour(self, name, style="plate", main="silver", trim="gold", gem="coral", helmet=None, wings=None, emblem=None, glow=None, pieces=("helmet", "chestplate", "leggings", "boots"), base="iron", title=None, names=None, extra=None, equip_sound=None, tooltip=None, colour="#FFFFFF", **give):
        """A worn set. names: {"boots": text or {"en_us": .., "vi_vn": ..}}, extra: {"boots": {"enchantments": ..}}. helmet: 3D shape for the head. wings: shape on the wings layer, real 3D that follows the body;
        emblem: an icon in the middle of a cape.
        glow: ramp for a moving light line; it uses an animated armour-trim sprite, so it needs no shader."""
        self._name(name)
        look = {"style": style, "main": main, "trim": trim, "gem": gem}
        if emblem and not wings:
            raise KitError(f"armour {name}: the emblem sits on a cape; give wings: {', '.join(sorted(wear._EMBLEM_ROOM))}")
        plain, legs = wear.humanoid(helmet=helmet is None, **look), wear.leggings(**look)
        back = wear.wings(wings, main, trim, gem, emblem) if wings else None
        hat = wear.helmet(helmet, main, trim, gem)[0] if helmet else None
        self._show("armour", name, [wear.worn(plain, legs, back, hat, "front"), wear.worn(plain, legs, back, hat, "back"), *([wear.helmet_preview(hat, size=46, scale=1.7)] if hat else [])])
        self.image(f"textures/entity/equipment/humanoid/{name}.png", plain)
        self.image(f"textures/entity/equipment/humanoid_leggings/{name}.png", legs)
        layers = {"humanoid": [{"texture": f"{self.ns}:{name}"}], "humanoid_leggings": [{"texture": f"{self.ns}:{name}"}]}
        self.json(f"equipment/{name}.json", {"layers": layers})
        if wings:
            self.image(f"textures/entity/equipment/wings/{name}.png", back)
            self.json(f"equipment/{name}_winged.json", {"layers": {**layers, "wings": [{"texture": f"{self.ns}:{name}"}]}})
        shine_trim = {}
        if glow:
            shine_trim = self._armour_glow(name, glow, look, wings)
        for piece in pieces:
            slot = SLOTS[piece]
            item = f"{name}_{piece}"
            equip = {"slot": slot, "asset_id": f"{self.ns}:{name}_winged" if wings and piece == "chestplate" else f"{self.ns}:{name}"}
            if equip_sound:
                equip["equip_sound"] = equip_sound
            icon = wear.icon(piece, **look)
            if piece == "helmet" and helmet:
                del equip["asset_id"]                                 # without it the game draws the item model on the head
                shape, display = wear.helmet(helmet, main, trim, gem)
                self.image(f"textures/item/{item}_3d.png", shape.sheet)
                self.json(f"models/item/{item}_3d.json", shape.json(f"{self.ns}:item/{item}_3d", display))
                self.define(item, f"{item}_3d")
                self.thumbs[item] = wear.helmet_preview(shape, size=16, scale=1.5)
            else:
                self.model(item, icon)
                self.define(item, item)
                self.thumbs[item] = picture(icon)
            word = {"helmet": "Helm", "chestplate": "Chestplate", "leggings": "Leggings", "boots": "Boots"}[piece]
            more = {**give, **({} if piece == "helmet" and helmet else shine_trim), **(extra or {}).get(piece, {})}
            self.register(item, f"{base}_{piece}", title=(names or {}).get(piece) or f"{title or name.replace('_', ' ').title()} {word}", tooltip=tooltip, colour=colour, equippable=equip, **more)
        self.function(f"wear/{name}", [f"item replace entity @s armor.{SLOTS[p]} with " + self._argument(f"{name}_{p}") for p in pieces])
        self.commands.append(("armour", f"/function {self.ns}:wear/{name}"))

    def _argument(self, name):
        e = self.items[name]
        return f"{e['id']}[" + ",".join(f"{k}={snbt(v)}" for k, v in e["components"].items()) + "]"

    def _armour_glow(self, name, glow, look, wings=None):
        """Trim sprites live in an atlas, and atlas sprites may be animated. That gives worn armour a moving layer."""
        layers = {"humanoid": wear.humanoid_glow(glow, look["style"]), "humanoid_leggings": wear.leggings_glow(glow, look["style"])}
        if wings:                                                      # a trimmed chestplate draws its trim on the wings too; without this sprite they turn magenta
            layers["wings"] = wear.wings_glow(wings, glow)
        for layer, frames in layers.items():
            strip = Image.new("RGBA", (frames[0].width, frames[0].height * len(frames)))
            for i, f in enumerate(frames):
                strip.paste(f, (0, f.height * i))
            path = f"trims/entity/{layer}/{name}_glow_{self.ns}"
            self.image(f"textures/{path}.png", strip)
            self.json(f"textures/{path}.png.mcmeta", {"animation": {"frametime": 2, "width": frames[0].width, "height": frames[0].height}})
        atlas = "assets/minecraft/atlases/armor_trims.json"
        sources = json.loads(self.res[atlas])["sources"] if atlas in self.res else []
        sources += [{"type": "minecraft:single", "resource": f"{self.ns}:trims/entity/{layer}/{name}_glow_{self.ns}"} for layer in layers]
        self.res[atlas] = (json.dumps({"sources": sources}, indent=1) + "\n").encode()
        self.json("trim_material/glow.json", {"asset_name": self.ns, "description": {"text": "Light"}}, "dat")
        self.json(f"trim_pattern/{name}_glow.json", {"asset_id": f"{self.ns}:{name}_glow", "decal": False, "description": {"text": "Light"}}, "dat")
        return {"trim": {"material": f"{self.ns}:glow", "pattern": f"{self.ns}:{name}_glow"}, "tooltip_display": {"hidden_components": ["minecraft:trim"]}}

    # -- text
    def text_font(self, drop: int = 0) -> str:
        """The kit's pixel font, `drop` pixels lower than normal text. Needed because a component cannot be moved vertically."""
        if drop not in self._rows:
            chars, columns = art.CHARSET, 24
            rows = [chars[i:i + columns] for i in range(0, len(chars), columns)]
            ascent = 7 + art.FONT_BODY - drop
            cell = max(art.FONT_ROWS, ascent)                          # the game wants ascent <= height, so raised text gets taller cells
            sheet = art.Sprite(LETTER_W * columns, cell * len(rows))
            for r, row in enumerate(rows):
                for c, ch in enumerate(row):
                    for x, y in art.letter(ch)[1]:
                        sheet.set(c * LETTER_W + x, r * cell + y, "snow", 5)
            self.image(f"textures/font/letters_{cell}.png", sheet)
            name = "text" if drop == 0 else f"text_{'down' if drop > 0 else 'up'}{abs(drop)}"
            self.json(f"font/{name}.json", {"providers": [{"type": "space", "advances": {" ": 4}}, {"type": "bitmap", "file": f"{self.ns}:font/letters_{cell}.png", "height": cell, "ascent": ascent, "chars": [r.ljust(columns, "\0") for r in rows]}]})
            self._rows[drop] = f"{self.ns}:{name}"
        return self._rows[drop]

    # -- menus
    def tooltip(self, name, theme="neutral", style=None):
        if isinstance(theme, dict) and "style" in theme:
            style, theme = theme["style"], theme.get("theme") or {k: v for k, v in theme.items() if k != "style"}
        style = style or self.style
        back, frame, meta = frames.tooltip(theme, style) if style else art.tooltip(theme)
        for part, im in (("background", back), ("frame", frame)):
            self.image(f"textures/gui/sprites/tooltip/{name}_{part}.png", im)
            self.json(f"textures/gui/sprites/tooltip/{name}_{part}.png.mcmeta", meta)
        self.commands.append(("tooltip", f'tooltip_style="{self.ns}:{name}"'))

    def menu(self, name, rows=None, title=None, theme="neutral", body=None, widgets=(), slots="all", ribbon=True, items=None, style=None, emblem="", screen=None, **screen_options):
        """Background for a chest screen with 1 to 6 rows. Positions of widgets are pixels from the top left of the vanilla
        screen; slots count from column 0, row 0. items: {slot number: item name or [name, count]} to fill 3 and 6 row menus.
        style: a frame family of pack_frames.py or "auto"; without it the menu gets the flat frame. screen: a ready layout of pack_screens.py.
        Returns the container name as a text component."""
        style = style or self.style
        if screen:
            given = {k: v for k, v in (("title", title), ("body", body), ("widgets", list(widgets)), ("items", items), ("emblem", emblem)) if v}
            if rows is not None:
                raise KitError(f"menu {name}: a screen brings its own number of rows")
            return self.menu(name, **screens.make(self, name, screen, {**screen_options, **given, "theme": theme, "style": style or "auto"}))
        if screen_options:
            raise KitError(f"menu {name}: unknown option {', '.join(sorted(screen_options))}")
        rows, fam = 3 if rows is None else rows, frames.family(style, theme) if style else None
        body = body or ("page" if not fam else frames.BODY[fam])
        if not 1 <= rows <= 6:
            raise KitError(f"menu {name}: a chest has 1 to 6 rows, not {rows}")
        look = art.theme(theme)
        texts = {"en_us": title} if isinstance(title, str) else title or {}
        if slots == "all":
            widgets = [{"slots": [0, 0, 9, rows]}, *widgets]
        if fam:
            component, drawn, shown = self._material_menu(name, rows, texts if ribbon else {}, texts, look, fam, body, widgets, emblem)
            px, top = screens.PX, screens.TOP
        else:
            component, drawn, shown, px, top = self._flat_menu(name, rows, texts, look, body, widgets, ribbon)
        return self._menu_done(name, rows, component, items, drawn, shown, px, top)

    def _material_menu(self, name, rows, signs, texts, look, fam, body, widgets, emblem):
        """One picture for the frame and one per language with the sign and the words."""
        canvas = screens.Canvas(rows, signs, look, fam, body, emblem)
        for w in widgets:
            self._menu_widget(name, w, canvas.s, canvas.put, look, body, rows, canvas)
        back, layers = canvas.finish()
        self.words[name] = canvas.words
        g, whole = self.gui_font, 8 + screens.PX
        char = g.add(f"menu_{name}", back.image(), 13 + screens.TOP)[0]
        base, parts = g.shift(-whole) + char + g.shift(whole - g.width[char]), {}
        style = {"font": f"{self.ns}:{g.font}", "color": "white"}
        for lang, layer in layers.items():
            over = g.add(f"menu_{name}_{lang}", layer.image(), 13 + screens.TOP)[0] if layer.px else ""
            parts[lang] = [{"text": base + (g.shift(-whole) + over + g.shift(whole - g.width[over]) if over else ""), **style}]
        component = self.packed(f"menu.{self.ns}.{name}", texts.get("en_us") or next(iter(texts.values()), name), parts)
        self.strings["menus"][name] = {"rows": rows, "size": rows * 9, "title": component, "background": base, "font": f"{self.ns}:{g.font}"}
        first = layers[next(iter(layers))]
        return component, back.image(), Image.alpha_composite(back.image(), first.image())

    def _flat_menu(self, name, rows, texts, look, body, widgets, ribbon):
        px, top, bottom = 8, 14, 8
        height = 114 + 18 * rows
        W, H = 176 + 2 * px, height + top + bottom
        s = art.Sprite(W, H)
        s.paste(art.panel(W - 4, height + 7, look, "page"), 2, top - 6)
        cut = top + 17 + 18 * rows                                     # the client writes "Inventory" 3 px below the last row, so the divider is thin
        for x in range(7, W - 7):
            for y in range(top - 1, cut) if body == "deep" else ():
                s.set(x, y, look.deep, look.deep_level)
            s.set(x, cut, look.frame, 4), s.set(x, cut + 1, look.frame, 1)
        put = lambda sprite, x, y: s.paste(sprite, x + px, y + top)
        for r in range(3):
            for c in range(9):
                put(art.slot(look), 7 + 18 * c, height - 83 + 18 * r)
        for c in range(9):
            put(art.slot(look, "accent" if body == "none" else "normal"), 7 + 18 * c, height - 25)
        for w in widgets:
            self._menu_widget(name, w, s, put, look, body, rows)
        if ribbon and texts:
            wide = max(art.text_width(t) for t in texts.values()) + 34
            wide += wide % 2
            put(art.ribbon(max(72, wide), look, 17), 88 - max(72, wide) // 2, -13)
        drawn = s.image()
        char = self.gui_font.add(f"menu_{name}", drawn, 13 + top)[0]
        base = self.gui_font.shift(-8 - px) + char + self.gui_font.shift(8 + px - self.gui_font.width[char])
        parts = {}
        for lang, text in (texts or {"en_us": ""}).items():
            x = 88 - art.text_width(text) // 2 - 8 if ribbon else 0
            back = self.gui_font.shift(-x - art.text_width(text) - 1) if text else ""
            words = {"text": text, "font": self.text_font(-15 if ribbon else 0), "color": "#FFF8EC" if ribbon or body == "deep" else art.hexcode("wood", 1)}
            parts[lang] = [{"text": base + self.gui_font.shift(x), "font": f"{self.ns}:{self.gui_font.font}", "color": "white"}, words, {"text": back, "font": f"{self.ns}:{self.gui_font.font}"}] if text else [{"text": base, "font": f"{self.ns}:{self.gui_font.font}", "color": "white"}]
        component = self.packed(f"menu.{self.ns}.{name}", texts.get("en_us", name), parts)
        self.strings["menus"][name] = {"rows": rows, "size": rows * 9, "title": component, "background": base, "font": f"{self.ns}:{self.gui_font.font}"}
        shown = drawn.copy()
        if texts:
            words, page = next(iter(texts.values())), art.Sprite(W, H)
            shown.alpha_composite(art.write(page, px + 88, top - 9, words, "paper", 5, ("ink", 0), "centre").image() if ribbon else art.write(page, px + 8, top + 6, words, "paper" if body == "deep" else "wood", 4 if body == "deep" else 1).image())
        return component, drawn, shown, px, top

    def _menu_done(self, name, rows, component, items, drawn, shown, px, top):
        """Fill the container, write its function and the preview."""
        heads = [int(k) for k, v in (items or {}).items() if (v if isinstance(v, str) else v[0]) == "player_head"]

        def filled(first):
            body = {"CustomName": component}
            chosen = {int(k) - first: v if isinstance(v, (list, tuple)) else [v, 1] for k, v in (items or {}).items() if first <= int(k) < first + 27}
            if chosen:
                body["Items"] = [{"Slot": k, **self.stack(v[0], v[1] if len(v) > 1 else 1, **(v[2] if len(v) > 2 else {}))} for k, v in sorted(chosen.items())]
            return snbt(body)
        for k, v in (items or {}).items():
            wanted = v if isinstance(v, str) else v[0]
            if wanted not in self.items and wanted not in self.ghosts and wanted != "player_head" and not re.fullmatch(r"minecraft:[a-z0-9_]+", wanted) or not 0 <= int(k) < 9 * rows:
                raise KitError(f"menu {name}: slot {k} asks for {wanted!r}; make the item first and use slots 0 to {9 * rows - 1}")
        if rows == 6:                                                  # strict: a lone half would turn into a single chest
            self.function(f"menu/{name}", ["# A double chest: this block and the one to the west.", f"setblock ~ ~ ~ minecraft:chest[facing=south,type=left]{filled(27)} strict", f"setblock ~-1 ~ ~ minecraft:chest[facing=south,type=right]{filled(0)} strict", *self._heads(heads, 27)])
        elif rows == 3:
            self.function(f"menu/{name}", [f"setblock ~ ~ ~ minecraft:barrel{filled(0)}", *self._heads(heads, 27)])
        if items:                                                      # what each cell means, for a plugin
            self.strings["menus"][name]["cells"] = {str(k): (v if isinstance(v, str) else v[0]) for k, v in items.items()}
        self.commands.append(("menu", f"/function {self.ns}:menu/{name}" if rows in (3, 6) else f"{name}: vanilla has no {rows}-row container; open it from a plugin with the title in strings.json"))
        for k, v in (items or {}).items():
            wanted = v if isinstance(v, str) else v[0]
            icon = self.thumbs.get(wanted)
            if isinstance(v, (list, tuple)) and len(v) > 2 and "custom_model_data" in v[2]:
                icon = self.thumbs.get(f"{wanted}:{v[2]['custom_model_data']['strings'][0]}", icon)
            if icon is None and ":" in wanted:                               # the pictures of the game are not here: a grey stand-in
                icon = Image.new("RGBA", (16, 16))
                icon.paste((150, 150, 158, 255), (3, 3, 13, 13)), icon.paste((112, 112, 122, 255), (4, 4, 13, 13))
            if icon is not None:
                shown.alpha_composite(icon, (px + 8 + 18 * (int(k) % 9), top + 18 + 18 * (int(k) // 9)))
        self._show("menus", name, [shown])
        return component

    def _heads(self, slots, half):
        """Vanilla has a loot function that puts the profile of a player into a head: the one who runs the command."""
        if not slots:
            return []
        return [f"# The head of the player who runs this."] + [f'item modify block {"~ ~ ~" if k >= half else "~-1 ~ ~"} container.{k % half} {{function:"minecraft:fill_player_head",entity:"this"}}' for k in slots]

    WIDGETS = ("slots", "label", "panel", "line", "bar", "button", "link", "picture", *screens.KINDS, "icon")

    def _menu_widget(self, menu, w, s, put, look, body, rows, canvas=None):
        kind = next((k for k in self.WIDGETS if k in w), None)
        if kind is None:
            raise KitError(f"menu {menu}: widget {w} needs one of the keys {', '.join(self.WIDGETS)}")
        cell = lambda c, r: (7 + 18 * c, 17 + 18 * r)
        self._only(f"menu {menu}: widget {kind}", w, {kind, *WIDGET_KEYS[kind]})
        if kind in screens.KINDS and canvas is None:
            raise KitError(f"menu {menu}: {kind} needs a frame family, for example \"style\": \"auto\"")
        if canvas is not None and self._material_widget(canvas, menu, w, kind, look, body):
            return
        if kind == "slots":
            c, r, cols, lines = [*w["slots"], 1, 1][:4]
            if c < 0 or r < 0 or c + cols > 9 or r + lines > rows:
                raise KitError(f"menu {menu}: slots {w['slots']} leave the 9x{rows} grid")
            for i in range(cols):
                for j in range(lines):
                    slot = frames.slot(w.get("theme", look), canvas.fam, w.get("state", "normal"), surface=body) if canvas else art.slot(w.get("theme", look), w.get("state", "normal"), surface=body)
                    put(slot, *cell(c + i, r + j))
        elif kind == "label":
            font_ramp = w.get("ramp", "paper" if body == "deep" else "wood")
            t = art.Sprite(s.w, s.h)
            art.write(t, 8 + w["x"], 14 + w["y"], w["label"], font_ramp, w.get("level", 4 if body == "deep" else 1), ("ink", 0) if body == "deep" else None, w.get("align", "left"))
            s.paste(t, 0, 0)
        elif kind == "icon":
            put(art.Sprite(11, 11).paste(art.icon(w["icon"], *w.get("ramps", [])), 1, 1).outline("ink"), w["x"] - 1, w["y"] - 1)
        elif kind == "panel":
            x, y, pw, ph = w["panel"]
            put(art.panel(pw, ph, w.get("theme", look), w.get("body", "deep" if body == "page" else "page"), studs=w.get("studs", False), border=4), x, y)
        elif kind == "line":
            x, y, length = w["line"]
            for i in range(length):
                put(art.Sprite(1, 2).set(0, 0, *(("paper", 2) if body == "page" else (look.deep, look.deep_level + 1))).set(0, 1, *(("paper", 5) if body == "page" else ("ink", 0))), x + i, y)
        elif kind == "bar":
            x, y, bw, bh = w["bar"]
            put(art.bar(bw, bh, w.get("fill", 0.5), w.get("ramp", look.accent), look, w.get("ticks", 0)), x, y)
        elif kind == "button":
            c, r, cols = [*w["button"], 1][:3]
            b = art.button(18 * cols, 18, look, w.get("state", "normal"), w.get("ramp"))
            if w.get("text"):
                art.write(b, 9 * cols, 6, w["text"], "paper", 5, ("ink", 0), "centre")
            put(b, *cell(c, r))
        elif kind == "link":
            (c0, r0), (c1, r1) = w["link"]
            on = w.get("on", False)
            x0, y0, x1, y1 = 16 + 18 * c0, 26 + 18 * r0, 16 + 18 * c1, 26 + 18 * r1
            path = [(x, y0) for x in range(min(x0, x1), max(x0, x1) + 1)] + [(x1, y) for y in range(min(y0, y1), max(y0, y1) + 1)]
            line = art.Sprite(s.w, s.h)
            for x, y in path:
                for k, (dx, dy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
                    line.set(x + dx - 1, y + dy - 1, "gold" if on else "ink", 4 - (k == 3) if on else 3)
            put(line.outline("ink"), 0, 0)
        elif kind == "picture":
            im = picture(w["picture"])
            put(art.Sprite.from_image(im), w["x"], w["y"])

    def _material_widget(self, canvas, menu, w, kind, look, body):
        """Widgets drawn in the material of the frame. True when this did it."""
        try:
            if kind in screens.KINDS:
                screens.widget(canvas, w, kind)
            elif kind == "label":
                canvas.write(w["x"], w["y"], w["label"], w.get("ramp"), w.get("level"), w.get("align", "left"))
            elif kind == "icon":
                big = w.get("size", 9) == 24
                canvas.put((icons.big if big else icons.medium)(w["icon"], *w.get("ramps", [])), w["x"] - (not big), w["y"] - (not big))
            elif kind == "bar":
                x, y, bw, bh = w["bar"]
                canvas.put(frames.bar(bw, bh, w.get("fill", 0.5), look, canvas.fam, w.get("ramp", look.accent), w.get("ticks", 0)), x, y)
            elif kind == "panel":
                x, y, pw, ph = w["panel"]
                canvas.put(frames.tile(pw, ph, look, canvas.fam, w.get("body", "deep" if body == "page" else "page")), x, y)
            elif kind == "link":
                screens.link(canvas, *w["link"], w.get("on", False))
            elif kind == "button":
                c, r, cols = [*w["button"], 1][:3]
                b = frames.button(18 * cols, 18, look, canvas.fam, w.get("state", "normal"), w.get("ramp"), rich=not w.get("icon"))
                if w.get("icon"):
                    b.paste(icons.medium(w["icon"]), (4 if w.get("text") else 9 * cols - 5), 3)
                canvas.put(b, 7 + 18 * c, 17 + 18 * r)
                if w.get("text"):
                    canvas.write(7 + 18 * c + 9 * cols + (5 if w.get("icon") else 0), 21 + 18 * r, w["text"], "paper", 5, "centre")
            else:
                return False
        except (KeyError, TypeError) as problem:
            raise KitError(f"menu {menu}: widget {w} lacks or misplaces {problem}") from None
        except ValueError as problem:
            raise KitError(f"menu {menu}: {problem}") from None
        return True

    def packed(self, key, fallback, parts: dict):
        """A component that shows glyphs with the pack and plain text without it. The language file of the pack contains only
        "%1$s"; a client without the pack has no such key and shows the fallback."""
        langs, args = list(parts), []
        for i, lang in enumerate(langs):
            self.lang.setdefault(lang, {})[key] = f"%{i + 1}$s"
            args.append({"text": "", "extra": parts[lang], "shadow_color": 0} if len(parts[lang]) > 1 else {**parts[lang][0], "shadow_color": 0})
        return {"translate": key, "fallback": fallback, "with": args}

    def button(self, name, text="", icon=None, width=1, theme="neutral", ramp=None, base="stick", style=None, **give):
        """A menu button as an item, `width` slots wide. Its state is custom_model_data strings[0]: normal, hover, pressed, disabled.
        Put it into the leftmost slot and kit item `blank` into the others."""
        if not 1 <= width <= 3:
            raise KitError(f"button {name}: 1 to 3 slots wide; the game limits an item to four times its size")
        w, h, style = 18 * width - 2, 16, style or self.style
        fam, pictures = frames.family(style, theme) if style else None, []
        for state in ("normal", "hover", "pressed", "disabled"):
            b = frames.button(w, h, theme, fam, state, ramp, rich=width > 1 and not icon) if fam else art.button(w, h, theme, state, ramp)
            pictures.append(b)
            down, dim = state == "pressed", state == "disabled"
            x = w // 2
            if icon:
                x = x + 5 if text else x
                put = icons.medium(icon) if fam else art.icon(icon)
                put = put.recolour({c[0]: "ink" for c in put.px.values()}) if dim else put
                b.paste(put, (4 if text else (w - 9) // 2) - bool(fam), (2 if fam else 3) + down - bool(fam))
            if text:
                art.write(b, x, (3 if fam else 4) + down, text, "ink" if dim else "paper", 4 if dim else 5, ("ink", 0), "centre")
            if text and art.text_width(text) > w - (18 if icon else 6):
                raise KitError(f"button {name}: {text!r} is {art.text_width(text)} px wide, a {width}-slot button has room for {w - (18 if icon else 6)}")
            self.image(f"textures/item/button/{name}_{state}.png", b)
            ref = f"{self.ns}:item/button/{name}_{state}"
            self.json(f"models/item/button/{name}_{state}.json", {"gui_light": "front", "textures": {"t": ref, "particle": ref}, "elements": [{"from": [0, 0, 8], "to": [16, 16, 8], "shade": False, "faces": {"south": {"uv": [0, 0, 16, 16], "texture": "#t"}}}],
                                                                      "display": {"gui": {"rotation": [0, 0, 0], "translation": [9 * (width - 1), 0, 0], "scale": [w / 16, 1, 1]}}})
        self._blank()
        self.define(f"button/{name}", {"by": "text", "cases": {st: f"button/{name}_{st}" for st in ("hover", "pressed", "disabled")}, "fallback": f"button/{name}_normal"}, oversized_in_gui=True)
        self._show("buttons", name, pictures)
        return self.register(f"button/{name}", base, title=give.pop("title", text or name), custom_model_data={"strings": ["normal"]}, **give)

    def _blank(self):
        if "blank" not in self.items:
            self.define("blank", {"empty": True})
            self.register("blank", tooltip_display={"hide_tooltip": True}, title=" ")

    def toggle(self, name, theme="neutral", style=None, base="stick", **give):
        """A switch two slots wide. custom_model_data strings[0] is on or off."""
        fam, look, pictures = frames.family(style or self.style or "auto", theme), art.theme(theme), []
        mat = frames.material(fam, look)
        for on in (True, False):
            s = art.Sprite(34, 16)
            for y in range(2, 14):
                for x in range(1, 33):
                    e, c = min(x - 1, 32 - x), min(y - 2, 13 - y)
                    if e + c < 3:
                        continue
                    s.set(x, y, *(("ink", 0) if e == 0 or c == 0 or e + c == 3 else ("leaf" if on else "ink", 2 if c == 1 else 3)))
            knob = icons.drawn([("disc", [1, 1, 14, 14], mat, 4, "o")], 16, 16)
            s.paste(knob, 18 if on else 0, 0)
            s.paste(icons.medium("check" if on else "cross"), 5 if on else 18, 3)
            pictures.append(s)
            state = "on" if on else "off"
            self.image(f"textures/item/toggle/{name}_{state}.png", s)
            ref = f"{self.ns}:item/toggle/{name}_{state}"
            self.json(f"models/item/toggle/{name}_{state}.json", {"gui_light": "front", "textures": {"t": ref, "particle": ref}, "elements": [{"from": [0, 0, 8], "to": [16, 16, 8], "shade": False, "faces": {"south": {"uv": [0, 0, 16, 16], "texture": "#t"}}}],
                                                                  "display": {"gui": {"rotation": [0, 0, 0], "translation": [9, 0, 0], "scale": [34 / 16, 1, 1]}}})
            self.thumbs[f"toggle/{name}:{state}"] = s.image()
        self._blank()
        self.define(f"toggle/{name}", {"by": "text", "cases": {"off": f"toggle/{name}_off"}, "fallback": f"toggle/{name}_on"}, oversized_in_gui=True)
        self._show("buttons", f"toggle/{name}", pictures)
        return self.register(f"toggle/{name}", base, title=give.pop("title", {"en_us": "Switch", "vi_vn": "Bật hoặc tắt"}), custom_model_data={"strings": ["on"]}, **give)

    # -- HUD
    SOURCES = ("health", "absorption", "food", "armor", "air", "xp", "level", "yaw", "score:<objective>")

    def interface(self, theme="neutral", style="auto", hud="hearts", life=None, food=None, armour=None, parts=skin.PARTS, second=None, letters=False):
        """Replace the sprites of the vanilla interface, for everybody who has the pack. hud: hearts, orbs or cells.
        parts: any of hud hotbar xp boss_bars toasts tooltip cursor. second: what the right globe or plate shows instead of food.
        letters: the pixel letters of the kit become the normal font of the game, so "Inventory", stack counts and tooltips look like the menus.
        Not together with the ESC window of dialog_kit.py, which is placed by the widths of the vanilla letters."""
        if self.skin:
            raise KitError("interface can be set once")
        try:
            fam = frames.family(style, theme)
            self.skin = skin.sprites(theme, fam, hud, life, food, armour, parts)
            extra = skin.look_parts(hud, theme, fam, second) if "hud" in parts else []
        except (ValueError, TypeError) as problem:
            raise KitError(f"interface: {problem}") from None
        if letters:
            import tempfile
            import pixel_font
            with tempfile.TemporaryDirectory(prefix="mckit-") as temp:
                for file in pixel_font.pack(Path(temp), f"{self.ns}:game_letters", replace=True):
                    self._put(self.res, file.relative_to(temp).as_posix(), file.read_bytes())
        if extra:
            self._look = {"parts": extra, "theme": theme, "style": fam}
        self._show("interface", "hotbar", [skin.on_screen(self.skin, 260, 60, ground=(0, 0, 0, 0))])

    def boss(self, name, title=None, icon="skull", color="red", notches=10, theme="neutral", style="auto"):
        """A boss bar in a setting of its own: functions boss/<name>/show and /hide; strings.json has the name for a plugin."""
        if color not in skin.BOSS or color == "yellow":
            raise KitError(f"boss {name}: color is one of {', '.join(c for c in skin.BOSS if c != 'yellow')}")
        if notches not in (0, 6, 10, 12, 20):
            raise KitError(f"boss {name}: notches is 0, 6, 10, 12 or 20")
        texts = {"en_us": title or name.replace("_", " ").title()} if not isinstance(title, dict) else title
        g, parts = self.gui_font, {}
        for lang, text in texts.items():
            picture_ = skin.boss_frame(theme, style, icon, text).image()
            char = g.add(f"boss_{self._name(name)}_{lang}", picture_, 10)[0]
            parts[lang] = [{"text": char + g.shift(-1), "font": f"{self.ns}:{g.font}", "color": "white"}]
            self._show("interface", f"{name} {lang}", [picture_])
        component, bar = self.packed(f"boss.{self.ns}.{name}", next(iter(texts.values())), parts), f"{self.ns}:boss_{name}"
        self.strings.setdefault("bosses", {})[name] = {"name": component, "color": color.upper(), "overlay": f"NOTCHED_{notches}" if notches else "PROGRESS"}
        self.function(f"boss/{name}/show", [f"bossbar add {bar} {snbt(component)}", f"bossbar set {bar} color {color}", f"bossbar set {bar} style {f'notched_{notches}' if notches else 'progress'}", f"bossbar set {bar} max 100", f"bossbar set {bar} value 100", f"bossbar set {bar} players @a"])
        self.function(f"boss/{name}/hide", [f"bossbar remove {bar}"])
        self.commands += [("boss", f"/function {self.ns}:boss/{name}/show"), ("boss", f"/bossbar set {bar} value 60")]
        return component

    def _hud_place(self, part, h):
        """Turn a screen position into (ascent, x, channel). x counts from the middle of the screen."""
        if [k in part for k in ("top", "bottom", "corner")].count(True) != 1:
            raise KitError(f"HUD part {part.get('id')}: give one of top (pixels from the upper screen edge), bottom (pixels from the lower edge to the TOP of the picture) or corner (a slot name, needs the shader)")
        if "corner" in part:
            return 8, part.get("channel", "actionbar")
        if "top" in part:
            line = part.get("line", 0)
            return 3 + 19 * line + 7 - part["top"], f"bossbar{line}"
        return part["bottom"] - 65, "actionbar"

    def _corner(self, part, images, dx=0):
        """Stamp the shader kit's marker pixels into the pictures: they then sit in a screen corner at every window size."""
        import core_shader_kit as shaders
        slot = part["corner"]
        if slot not in shaders.SLOTS:
            raise KitError(f"HUD part {part['id']}: unknown corner {slot!r}; use one of {', '.join(shaders.SLOTS)}")
        self.shader_features["images"] = {"images": []}
        x, y = part.get("offset", [0, 0])
        out = []
        for im in images:
            im = picture(im)
            if im.width < 8:
                raise KitError(f"HUD part {part['id']}: a corner picture must be at least 8 px wide")
            raw = io.BytesIO()
            im.save(raw, "PNG")
            out.append(Image.open(io.BytesIO(shaders.stamp(raw.getvalue(), "image", list(shaders.SLOTS).index(slot), offset=(x + dx, y))[2])).convert("RGBA"))
            out[-1].stamped = True
        return out

    def _corner_spot(self, corner, offset, size, width, height):
        """Where the shader puts a picture; used for the preview only."""
        import core_shader_kit as shaders
        fx, fy, px, py = shaders.SLOTS[corner]
        return round(fx * width + px + offset[0] - fx * size[0]), round(fy * height + py + offset[1] - fy * size[1])

    def hud(self, parts=(), theme="neutral", every=5, folder="hud", on_show=(), on_draw=(), plain=None, skin_key=None, style=None):
        """parts: list of {"id", "x" and "top" | "bottom", or "corner" and "offset", one of picture | frame | gauge | number | compass | label, "source"}.
        Bottom parts travel in the action bar, top parts in the name of an invisible boss bar. Both are centred on the screen and need
        no shader. A list of pictures is a gauge with one picture per step; wrap: true makes it go round (a turning arrow with source yaw).
        Ready text of other tools (own font, total width 0) goes in with "channel" and one of: states = one component per step;
        digits = [[blank, 0 .. 9], ...] strings per place with style, before, after; component = one that never changes.
        plain: {"actionbar": component}: what players without the pack read instead of the glyphs. skin_key: a translation key that some pack
        already defines as "%1$s"; without it this kit defines its own. on_draw: commands that run as the player before each update, for example to fill a score. A corner (top_left, top_right, left, bottom_right ...) works through core_shader_kit.py, whose files are then added."""
        g, look, style = self.hud_font, art.theme(theme), style or self.style
        fam, own = frames.family(style, theme) if style else None, self._look or {}
        self._look, self._hud_always = None, bool(own)                 # the look hides the hearts of the game, so nobody may be left without the HUD
        for part in [*own.get("parts", ()), *parts]:
            if own and part in own["parts"]:
                look, fam = art.theme(own["theme"]), own["style"]
            else:
                look, fam = art.theme(theme), frames.family(style, theme) if style else None
            pid = self._name(part.get("id") or "")
            sort = next((k for k in HUD_KEYS if k in part), None)
            if sort in ("states", "digits", "component"):
                self._only(f"HUD part {pid} ({sort})", part, {sort, *HUD_KEYS[sort], "id", "channel"})
                self._hud_ready(pid, sort, part)
                continue
            if sort:
                self._only(f"HUD part {pid} ({sort})", part, {sort, *HUD_KEYS[sort], "id", "x", "top", "bottom", "line", "corner", "offset", "channel"})
            x, steps, images = part.get("x", 0), None, None
            if "gauge" in part:
                w, h = part["gauge"]
                steps = part.get("steps", min(w - 4, 40))
                images = [self._gauge(part, w, h, i / steps, look, fam) for i in range(steps + 1)]
            elif "orb" in part:
                size, steps = part["orb"], 30
                images = [skin.globe(size, i / steps, part.get("ramp", "blood"), look, fam or "auto", part.get("mark"), part.get("overlay", False)) for i in range(steps + 1)]
            elif "cells" in part:
                (w, h), count = part["cells"], part.get("count", 10)
                steps = count * 2
                images = [skin.cells(w, h, i / steps, part.get("ramp", "blood"), look, fam or "auto", part.get("icon"), count, part.get("mirror", False), part.get("overlay", False)) for i in range(steps + 1)]
                if part.get("hide_full"):                               # breath: nothing to see on dry land
                    images[-1] = art.Sprite(images[-1].w, images[-1].h)
            elif "tracker" in part:
                rows = [{**s, "text": screens.said(s.get("text", ""), "en_us")} for s in part.get("steps", [])]
                if len(rows) < 1:
                    raise KitError(f"HUD part {pid}: a tracker needs steps: [{{text, share, count}}, ...], one per value of its score")
                made = [skin.tracker(part["tracker"], part.get("title", "Quest"), s, part.get("icon", "scroll"), look, fam or "auto") for s in rows]
                high = max(m.h for m in made)
                images = [_pad(m.image(), high) for m in made]
                steps = max(1, len(images) - 1) if len(images) > 1 else None
                part = {**part, "max": steps}
            elif "compass" in part:
                w, steps = part["compass"], part.get("steps", 72)
                images = [compass(w, 360 * i / steps, art.Theme(**{**look.__dict__, "frame": frames.material(fam, look)}) if fam else look, part.get("letters", "NESW")) for i in range(steps)]
            elif "number" in part:
                self._hud_number(part, look)
                continue
            elif "frame" in part:
                w, h = part["frame"]
                images = [frames.tile(w, h, look, fam, part.get("body", "deep"))] if fam else [art.panel(w, h, look, part.get("body", "none"), studs=part.get("studs", True), border=part.get("border", 5))]
            elif "label" in part:
                w = art.text_width(part["label"]) + 2
                images = [art.write(art.Sprite(w, 14), 0, 4, part["label"], part.get("ramp", "paper"), part.get("level", 5), ("ink", 0))]
            elif "picture" in part:
                images = [picture(p) for p in (part["picture"] if isinstance(part["picture"], list) else [part["picture"]])]
                steps = len(images) - (not part.get("wrap")) if len(images) > 1 else None
            else:
                raise KitError(f"HUD part {pid}: needs one of {', '.join(HUD_KEYS)}")
            im = picture(images[0])
            ascent, channel = self._hud_place(part, im.height)
            if "corner" in part:
                images = self._corner(part, images)
            elif ascent > im.height:                                    # legal position above the text line: grow the picture downwards
                images = [_pad(picture(i), ascent) for i in images]
            chars = g.add(f"hud_{pid}", images, ascent)
            if not part.get("overlay"):                                 # seen only while it has something to say
                self._screen.append((im if len(images) == 1 else picture(images[len(images) * 2 // 3]), x, part))
            self._hud_add(channel, pid, x, chars, steps, part.get("source"), part.get("max"), "compass" in part or part.get("wrap", False))
        self._hud_every, self._hud_folder, self._on_show, self._on_draw = every, folder, list(on_show), list(on_draw)
        self._plain, self._skin_key = dict(plain or {}), skin_key
        if set(self._plain) - set(self._hud):
            raise KitError(f"plain text for {', '.join(sorted(set(self._plain) - set(self._hud)))}, but the HUD has no part there; its channels are {', '.join(self._hud)}")

    def _hud_ready(self, pid, sort, part):
        """Parts whose text somebody else has made. No picture, no font and no shader of this kit is involved."""
        channel = part.get("channel", "actionbar")
        if not re.fullmatch(r"actionbar|bossbar[0-7]", channel):
            raise KitError(f"HUD part {pid}: channel is actionbar or bossbar0 to bossbar7, not {channel!r}")
        self._hud_check(pid, part.get("source"))
        entry = {"channel": channel}
        if sort == "component":
            self._hud.setdefault(channel, []).append((pid, "", part["component"], ""))
            entry["component"] = part["component"]
        elif sort == "states":
            states = part["states"]
            if len(states) < 2:
                raise KitError(f"HUD part {pid}: states needs at least two components")
            self._gauges[pid] = {"chars": states, "steps": len(states) - (not part.get("wrap")), "source": part.get("source"), "max": part.get("max"), "wrap": part.get("wrap", False), "ready": True}
            self._hud.setdefault(channel, []).append((pid, "", {"interpret": True}, ""))
            entry["states"] = states
        else:
            sets = part["digits"]
            if not 1 <= len(sets) <= 8 or any(len(one) != 11 or any(not isinstance(c, str) for c in one) for one in sets):
                raise KitError(f"HUD part {pid}: digits is a list of 1 to 8 places, each with 11 strings: blank, 0 to 9")
            self._gauges[pid] = {"chars": sets[0], "sets": sets, "places": len(sets), "source": part.get("source"), "number": True, "max": None, "between": ""}
            self._hud.setdefault(channel, []).append((pid, part.get("before", ""), {"style": part.get("style", {})}, part.get("after", "")))
            entry.update(before=part.get("before", ""), digits_per_place=sets, blank_first=True, between="", places=len(sets), after=part.get("after", ""), style=part.get("style", {}))
        self.strings["hud"][pid] = entry

    def _hud_check(self, pid, source):
        if pid in self._gauges or any(pid == e[0] for v in self._hud.values() for e in v):
            raise KitError(f"HUD part {pid!r} exists twice")
        if source and not re.fullmatch(r"health|absorption|food|armor|air|xp|level|yaw|score:[A-Za-z0-9_.+-]+", source):
            raise KitError(f"HUD part {pid}: unknown source {source!r}; use one of {', '.join(self.SOURCES)}")

    def _hud_add(self, channel, pid, x, chars, steps, source, most, wrap):
        g = self.hud_font
        self._hud_check(pid, source)
        if len(chars) > 1:
            self._gauges[pid] = {"chars": chars, "steps": steps, "source": source, "max": most, "wrap": wrap}
        self._hud.setdefault(channel, []).append((pid, g.shift(x), chars[0] if len(chars) == 1 else None, g.shift(-x - g.width[chars[0]])))
        self.strings["hud"][pid] = {"channel": channel, "before": g.shift(x), "glyphs": chars, "after": g.shift(-x - g.width[chars[0]]), "font": f"{self.ns}:{self.hud_font.font}"}

    def _gauge(self, part, w, h, fill, look, fam=None):
        s = frames.bar(w, h, fill, look, fam, part.get("ramp", "blood"), part.get("ticks", 0)) if fam and h >= 6 else art.bar(w, h, fill, part.get("ramp", "blood"), look, part.get("ticks", 0))
        if part.get("mirror"):                                        # fills from right to left
            m = art.Sprite(w, h)
            m.px = {(w - 1 - x, y): c for (x, y), c in s.px.items()}
            s = m
        if not part.get("icon"):
            return s
        out, y = art.Sprite(w + 9, max(h, 11)), max(0, (11 - h) // 2)
        side = part.get("mirror")
        out.paste(s, 0 if side else 9, y)
        return out.paste(icons.medium(part["icon"]) if fam else art.Sprite(11, 11).paste(art.icon(part["icon"]), 1, 1).outline("ink"), w - 2 if side else 0, 0)

    def _hud_number(self, part, look):
        """A right-aligned number with a fixed count of places, so the rest of the HUD never moves."""
        places, pid = part["number"], part["id"]
        g, x, corner = self.hud_font, part.get("x", 0), "corner" in part
        self._hud_check(pid, part.get("source"))
        wide = 8 if corner else 6
        images = [art.Sprite(wide, 9)] + [art.Sprite(wide, 9).paste(self._digit(str(d), part.get("ramp", "paper")), corner, 0) for d in range(10)]
        ascent, channel = self._hud_place(part, 9)
        if corner:                                                    # every place has glyphs of its own, because the picture carries its position
            right = part["corner"].endswith("right")
            sets = [g.add(f"hud_{pid}_{i}", self._corner(part, images, 6 * i - (6 * (places - 1) if right else 0)), ascent) for i in range(places)]
        else:
            sets = [g.add(f"hud_{pid}", [_pad(picture(i), max(9, ascent)) for i in images], ascent)] * places
        self._gauges[pid] = {"chars": sets[0], "sets": sets, "places": places, "source": part.get("source"), "number": True, "max": None}
        for i in range(places):
            self._screen.append((picture(images[2 + i % 9]), x + 6 * i, {**part, "shift": 6 * i - (6 * (places - 1) if corner and right else 0)}))
        total = places * (g.width[sets[0][0]] - 1)                    # each digit is followed by a step of one pixel back
        self._hud.setdefault(channel, []).append((pid, g.shift(x), None, g.shift(-x - total)))
        self.strings["hud"][pid] = {"channel": channel, "before": g.shift(x), "digits_per_place": sets if corner else [sets[0]], "blank_first": True, "between": g.shift(-1), "places": places, "after": g.shift(-x - total), "font": f"{self.ns}:{self.hud_font.font}"}

    def _digit(self, d, ramp):
        s = art.Sprite(6, 9)
        rows = DIGITS.get(d) or art._FONT[d].split("/")
        for y, r in enumerate(rows):
            for x, c in enumerate(r):
                if c == "#":
                    s.set(x + 1, y + 1, ramp, 5 if y < 4 else 4)
        return s.outline("ink")

    def _hud_functions(self):
        ns, st, own = self.ns, f"{self.ns}:{self._hud_folder}", f"{self.ns}.{self._hud_folder}"
        if not self._hud:
            return
        scores = sorted({w["source"][6:] for w in self._gauges.values() if (w["source"] or "").startswith("score:")})
        load = [f"scoreboard objectives add {own} dummy", f"scoreboard objectives add {own}_id dummy", *(f"scoreboard objectives add {o} dummy" for o in scores)]
        draw = ["# Runs as one player.", *self._on_draw]
        for pid, w in self._gauges.items():
            if w.get("number"):
                load += [f"data modify storage {st} glyph.{pid}_{i} set value {snbt(chars)}" for i, chars in enumerate(w["sets"])]
                load.append(f"data modify storage {st} view.{pid} set value {snbt(''.join(c[0] + w.get('between', self.hud_font.shift(-1)) for c in w['sets']))}")
            else:
                load.append(f"data modify storage {st} glyph.{pid} set value {snbt(w['chars'])}")
                load.append(f"data modify storage {st} view.{pid} set value {snbt(w['chars'][0])}")
            src = w["source"]
            if not src:
                continue
            v = f"#value {own}"
            if w.get("number"):
                self._number_functions(pid, w)
                if src.startswith("score:"):
                    draw += [f"scoreboard players set {v} 0", f"scoreboard players operation {v} = @s {src[6:]}"]
                else:
                    draw.append(f"execute store result score {v} run {self._source(src)} 1")
                draw.append(f"function {ns}:{self._hud_folder}/number/{pid}")
                continue
            steps = w["steps"]
            if src.startswith("score:"):
                most = w["max"] or 100
                draw += [f"scoreboard players set {v} 0", f"scoreboard players operation {v} = @s {src[6:]}", f"scoreboard players set #divisor {own} {steps}", f"scoreboard players operation {v} *= #divisor {own}",
                         f"scoreboard players set #divisor {own} {most}", f"scoreboard players operation {v} /= #divisor {own}"]
            elif src == "health" and not w["max"]:                      # more than ten hearts: the bar is full at the player's own maximum; rounded up like the hearts of the game
                draw += [f"execute store result score {v} run {self._source(src)} {steps * 10}", f"execute store result score #divisor {own} run attribute @s minecraft:max_health get 10", f"execute if score #divisor {own} matches ..0 run scoreboard players set #divisor {own} 1",
                         f"scoreboard players operation {v} += #divisor {own}", f"scoreboard players remove {v} 1", f"scoreboard players operation {v} /= #divisor {own}"]
            else:
                most = w["max"] or {"health": 20, "absorption": 20, "food": 20, "air": 300, "xp": 1, "yaw": 360, "armor": 20, "level": 100}[src]
                draw.append(f"execute store result score {v} run {self._source(src)} {steps / most:.6f}")
            if w["wrap"]:
                draw += [f"scoreboard players set #divisor {own} {steps}", f"scoreboard players operation {v} %= #divisor {own}"]
            else:
                draw += [f"execute if score {v} matches ..-1 run scoreboard players set {v} 0", f"execute if score {v} matches {steps + 1}.. run scoreboard players set {v} {steps}"]
            draw += [f"execute store result storage {st} arg.v int 1 run scoreboard players get {v}", f"function {ns}:{self._hud_folder}/pick/{pid} with storage {st} arg"]
            self.function(f"{self._hud_folder}/pick/{pid}", ["# Macro: v is the step to show.", f"$data modify storage {st} view.{pid} set from storage {st} glyph.{pid}[$(v)]"])
        bars = sorted(c for c in self._hud if c.startswith("bossbar"))
        if "actionbar" in self._hud:
            draw += [f"execute unless score @s {own}_pause matches 1.. run title @s actionbar {snbt(self.hud_component('actionbar'))}", f"execute if score @s {own}_pause matches 1.. run scoreboard players remove @s {own}_pause 1"]
            load.insert(2, f"scoreboard objectives add {own}_pause dummy")
            self.function(f"{self._hud_folder}/pause", ["# Run as a player right before a message of your own in the action bar: the HUD leaves that line alone for two seconds.", f"scoreboard players set @s {own}_pause {max(1, 40 // self._hud_every)}"])
        if bars:
            draw += [f"execute store result storage {st} arg.id int 1 run scoreboard players get @s {own}_id", f"function {ns}:{self._hud_folder}/bars with storage {st} arg"]
            lines = ["# Macro: every player has bars of their own, because a bar's name is the same for all who see it."]
            for b in range(int(bars[-1][7:]) + 1):
                name = f"{ns}:{self._hud_folder}_$(id)_{b}"
                lines += [f"$bossbar set {name} name {snbt(self.hud_component(f'bossbar{b}'))}"]
            self.function(f"{self._hud_folder}/bars", lines)
            many = range(int(bars[-1][7:]) + 1)
            self.function(f"{self._hud_folder}/bars_add", ["# Macro. Yellow is the colour whose bar the pack makes invisible."] + [x for b in many for x in (f'$bossbar add {ns}:{self._hud_folder}_$(id)_{b} ""', f"$bossbar set {ns}:{self._hud_folder}_$(id)_{b} color yellow", f"$bossbar set {ns}:{self._hud_folder}_$(id)_{b} players @s")])
            self.function(f"{self._hud_folder}/bars_remove", ["# Macro."] + [f"$bossbar remove {ns}:{self._hud_folder}_$(id)_{b}" for b in many])
            clear = Image.new("RGBA", (182, 5))
            for part in ("background", "progress") if self.hud_font.width else ():      # a HUD made only of ready parts leaves the sprite to its maker
                self.image(f"textures/gui/sprites/boss_bar/yellow_{part}.png", clear, ns="minecraft")
        ident = [f"execute unless score @s {own}_id matches 1.. run scoreboard players add #next {own}_id 1", f"execute unless score @s {own}_id matches 1.. run scoreboard players operation @s {own}_id = #next {own}_id",
                 f"execute store result storage {st} arg.id int 1 run scoreboard players get @s {own}_id"]
        load.append(f"schedule function {ns}:{self._hud_folder}/loop 1t replace")
        self.function(f"{self._hud_folder}/load", load)
        self.function(f"{self._hud_folder}/draw", draw)
        away = [f"tag @s remove {own}_off"] if self._hud_always else []
        self.function(f"{self._hud_folder}/show", ["# Run as a player.", *self._on_show, *ident, *([f"function {ns}:{self._hud_folder}/bars_remove with storage {st} arg", f"function {ns}:{self._hud_folder}/bars_add with storage {st} arg"] if bars else []), *(f"scoreboard players add @s {o} 0" for o in scores), f"tag @s add {own}", *away, f"schedule function {ns}:{self._hud_folder}/loop 1t replace"])
        self.function(f"{self._hud_folder}/hide", ["# Run as a player.", f"tag @s remove {own}", *([f"tag @s add {own}_off"] if self._hud_always else []), *ident, *([f"function {ns}:{self._hud_folder}/bars_remove with storage {st} arg"] if bars else []), 'title @s actionbar ""'])
        # The loop never ends: it would not come back when the last player has left. hud/load starts it with the server.
        self.function(f"{self._hud_folder}/loop", [f"schedule function {ns}:{self._hud_folder}/loop 20t replace", f"execute if entity @a[tag={own}] run schedule function {ns}:{self._hud_folder}/loop {self._hud_every}t replace",
                                                   *([f"execute as @a[tag=!{own},tag=!{own}_off] at @s run function {ns}:{self._hud_folder}/show"] if self._hud_always else []), f"execute as @a[tag={own}] at @s run function {ns}:{self._hud_folder}/draw"])
        self.commands += [("hud", f"/function {ns}:{self._hud_folder}/show"), ("hud", f"/function {ns}:{self._hud_folder}/hide")]

    def _source(self, src):
        return {"health": "data get entity @s Health", "absorption": "data get entity @s AbsorptionAmount", "food": "data get entity @s foodLevel", "air": "data get entity @s Air", "xp": "data get entity @s XpP", "yaw": "data get entity @s Rotation[0]", "armor": "attribute @s minecraft:armor get", "level": "data get entity @s XpLevel"}[src]

    def _number_functions(self, pid, w):
        st, own, n = f"{self.ns}:{self._hud_folder}", f"{self.ns}.{self._hud_folder}", w["places"]
        ns = self.ns
        lines = ["# Splits #value into digits. Leading places stay blank.", f"scoreboard players set #divisor {own} 10", f"execute if score #value {own} matches {10 ** n}.. run scoreboard players set #value {own} {10 ** n - 1}", f"execute if score #value {own} matches ..-1 run scoreboard players set #value {own} 0"]
        for i in range(n):                                            # from the last digit to the first
            key = "abcdefgh"[n - 1 - i]
            lines += [f"scoreboard players operation #digit {own} = #value {own}", f"scoreboard players operation #digit {own} %= #divisor {own}", f"scoreboard players add #digit {own} 1"]
            if i:
                lines.append(f"execute if score #value {own} matches 0 run scoreboard players set #digit {own} 0")
            lines += [f"execute store result storage {st} digit.{key} int 1 run scoreboard players get #digit {own}", f"scoreboard players operation #value {own} /= #divisor {own}"]
        lines += [f"data modify storage {st} digit.s set value {snbt(w.get('between', self.hud_font.shift(-1)))}", f"function {ns}:{self._hud_folder}/number/{pid}_pick with storage {st} digit", f"function {ns}:{self._hud_folder}/number/{pid}_join with storage {st} digit"]
        self.function(f"{self._hud_folder}/number/{pid}", lines)
        keys = "abcdefgh"[:n]
        self.function(f"{self._hud_folder}/number/{pid}_pick", ["# Macro."] + [f"$data modify storage {st} digit.{k}{k} set from storage {st} glyph.{pid}_{i}[$({k})]" for i, k in enumerate(keys)])
        self.function(f"{self._hud_folder}/number/{pid}_join", ["# Macro.", f'$data modify storage {st} view.{pid} set value "' + "".join(f"$({k}{k})$(s)" for k in keys) + '"'])

    def hud_component(self, channel) -> dict:
        """The text of one channel. Changing parts are read from storage <ns>:<folder> view.<id>, so the command never changes."""
        parts, storage = self._hud.get(channel, []), f"{self.ns}:{self._hud_folder}"
        own = {"font": f"{self.ns}:{self.hud_font.font}", "color": "white", "shadow_color": 0}
        mixed = any(isinstance(char, dict) for _, _, char, _ in parts)       # ready parts must not inherit our font, so ours is set per piece
        look = own if mixed else {}
        extra, run = [], ""

        def flush():
            nonlocal run
            if run:
                extra.append({"text": run, **look})
            run = ""
        for pid, before, char, after in parts:
            value = {"nbt": f"view.{pid}", "storage": storage}
            if isinstance(char, dict):
                flush()
                if char.get("interpret") is True and len(char) == 1:
                    extra.append({**value, "interpret": True})
                elif set(char) == {"style"}:
                    pieces = [{"text": before}] * bool(before) + [value] + [{"text": after}] * bool(after)
                    extra.append({"text": "", **char["style"], "extra": pieces})
                else:
                    extra.append(char)
                continue
            run += before
            if char:
                run += char
            else:
                flush()
                extra.append({**value, **look})
            run += after
        flush()
        line = {"text": "", **({} if mixed else own), "extra": extra}
        if channel not in self._plain:
            return line
        return {"translate": self._skin(), "fallback": "%2$s", "with": [line, self._plain[channel]]}

    def _skin(self):
        """A key that means "show the first argument" to clients with the pack; others use the fallback, the second argument."""
        if self._skin_key:
            return self._skin_key
        if "assets/mck/lang/en_us.json" in self.res:                    # the shader files bring one
            return "mck.skin"
        self.lang["en_us"][f"{self.ns}.skin"] = "%1$s"
        return f"{self.ns}.skin"

    # -- output
    def finish(self):
        """Write the files that depend on everything else. Safe to call once, write() does it."""
        if getattr(self, "_done", False):
            return self
        self._done = True
        ns = self.ns
        if self._look:                                                 # a HUD look without other parts
            self.hud()
        hidden = any(c.startswith("bossbar") for c in self._hud) and bool(self.hud_font.width)
        for path, (im, meta) in self.skin.items():
            if hidden and path.startswith("boss_bar/yellow"):           # the HUD hangs on invisible yellow bars
                continue
            self.image(f"textures/gui/sprites/{path}.png", im, ns="minecraft")
            if meta:
                self.json(f"textures/gui/sprites/{path}.png.mcmeta", meta, ns="minecraft")
        if self.gui_font.width:
            self.gui_font.write_file()
        if self.hud_font.width:
            self.hud_font.write_file()
        if self.shader_features:
            import core_shader_kit as shaders
            self.res.update(shaders.compose(self.shader_features)[0])
        self._hud_functions()
        load = []
        if self.effects:
            load += [f"scoreboard objectives add {ns}.{o} dummy" for o in ("fx", "fx_end", "fx_step", "fx_count", "hold", "seen")]
            self.function("fx/tick", ["# Runs only while an effect is alive.", f"execute as @e[type=minecraft:item_display,tag={ns}.fx] run function {ns}:fx/step", f"execute if entity @e[type=minecraft:item_display,tag={ns}.fx] run schedule function {ns}:fx/tick 1t replace"])
            self.function("fx/step", [f"scoreboard players add @s {ns}.fx 1", f"execute if score @s {ns}.fx >= @s {ns}.fx_end run return run kill @s", f"scoreboard players operation #frame {ns}.fx = @s {ns}.fx", f"scoreboard players operation #frame {ns}.fx /= @s {ns}.fx_step",
                                      f"scoreboard players operation #frame {ns}.fx %= @s {ns}.fx_count", f'execute store result entity @s item.components."minecraft:custom_model_data".floats[0] float 1 run scoreboard players get #frame {ns}.fx'])
            armed = {n: e for n, e in self.items.items() if e["components"].get("minecraft:custom_data", {}).get(ns, {}).get("effect")}
            if armed:
                self._skill_hooks(armed)
        if self._hud:
            load.append(f"function {ns}:{self._hud_folder}/load")
        if load:
            self.function("load", load)
            self.json("tags/function/load.json", {"values": [f"{ns}:load"]}, "dat", ns="minecraft")
        if self.items:
            self.function("give/all", [f"function {ns}:give/{n}" for n in self.items if n != "blank"])
        for lang, table in self.lang.items():
            if table:
                merged = {**self.lang["en_us"], **table}
                self.json(f"lang/{lang}.json", dict(sorted(merged.items())))
        meta = lambda low: (json.dumps({"pack": {"description": self.title, "min_format": low, "max_format": low[0]}}, ensure_ascii=False, indent=1) + "\n").encode()
        if self.res:
            self.res.setdefault("pack.mcmeta", meta(RESOURCE_FORMAT))
        if self.dat:
            self.dat.setdefault("pack.mcmeta", meta(DATA_FORMAT))
        self.strings["fonts"] = {f.font: {"file": f"{ns}:{f.font}", "space": {str(k): v for k, v in f.spaces.items()}, "advance": f.width} for f in (self.gui_font, self.hud_font) if f.width}
        return self

    def _skill_hooks(self, armed):
        """Two hidden advancements turn a hit and a held button into function calls. Nothing polls the players."""
        ns = self.ns
        tag = lambda key: "{%s:{%s}}" % (ns, key)
        notes = [e["components"]["minecraft:custom_data"][ns] for e in armed.values()]
        used, shot = {d["effect"] for d in notes if not d.get("shot")}, {d["effect"] for d in notes if d.get("shot")}
        if shot:
            self.json("advancement/hook/shot.json", {"criteria": {"hit": {"trigger": "minecraft:player_hurt_entity", "conditions": {"damage": {"type": {"tags": [{"id": "minecraft:is_projectile", "expected": True}]}}}}}, "rewards": {"function": f"{ns}:hook/shot"}}, "dat")
            self.function("hook/shot", ["# The entity hurt in this very tick still has HurtTime 10.", f"advancement revoke @s only {ns}:hook/shot"]
                          + ["execute if items entity @s weapon.mainhand *[minecraft:custom_data~%s] at @e[distance=0.1..80,nbt={HurtTime:10s},sort=nearest,limit=1] positioned ^ ^ ^-1.6 run function %s:fx/%s" % (tag("effect:" + snbt(e)), ns, e) for e in sorted(shot)])
        self.json("advancement/hook/hit.json", {"criteria": {"hit": {"trigger": "minecraft:player_hurt_entity", "conditions": {"damage": {"type": {"is_direct": True}}}}}, "rewards": {"function": f"{ns}:hook/hit"}}, "dat")
        self.function("hook/hit", [f"advancement revoke @s only {ns}:hook/hit"] + ["execute if items entity @s weapon.mainhand *[minecraft:custom_data~%s] at @s run function %s:fx/%s" % (tag("effect:" + snbt(e)), ns, e) for e in sorted(used)])
        self.json("advancement/hook/hold.json", {"criteria": {"hold": {"trigger": "minecraft:using_item", "conditions": {"item": {"predicates": {"minecraft:custom_data": "{%s:{}}" % ns}}}}}, "rewards": {"function": f"{ns}:hook/hold"}}, "dat")
        lines = ["# Fires once per tick while the button is held. A gap in game time means a new press.", f"advancement revoke @s only {ns}:hook/hold", f"execute store result score #now {ns}.seen run time query gametime", f"scoreboard players operation #gap {ns}.seen = #now {ns}.seen",
                 f"scoreboard players operation #gap {ns}.seen -= @s {ns}.seen", f"execute unless score #gap {ns}.seen matches 0..2 run scoreboard players set @s {ns}.hold 0", f"scoreboard players operation @s {ns}.seen = #now {ns}.seen", f"scoreboard players add @s {ns}.hold 1"]
        seen = set()
        for e in armed.values():
            d = e["components"]["minecraft:custom_data"][ns]
            if "ticks" not in d or (d["effect"], d["charge"], d["ticks"]) in seen:
                continue
            seen.add((d["effect"], d["charge"], d["ticks"]))
            wanted = tag("effect:%s,ticks:%d" % (snbt(d["effect"]), d["ticks"]))
            here = f"execute if items entity @s weapon.mainhand *[minecraft:custom_data~{wanted}]"
            if d["charge"]:
                lines.append(f"{here} if score @s {ns}.hold matches 2 at @s run function {ns}:fx/{d['charge']}")
                place, floor = self._place[d["charge"]]                # the effect follows the player at its own place: a circle on the floor, motes before the eyes
                lines.append(f"{here} if score @s {ns}.hold matches 3..{d['ticks']} at @s {place} run tp @e[type=minecraft:item_display,tag={ns}.fx.{d['charge'].replace('/', '.')},distance=..3,sort=nearest,limit=1] ~ ~ ~" + ("" if floor else " ~ ~"))
            lines.append(f"{here} if score @s {ns}.hold matches {d['ticks']} at @s run function {ns}:fx/{d['effect']}")
        self.function("hook/hold", lines)

    def screen(self, width=427, height=240, scale=2, ground=(96, 118, 104, 255)) -> Image.Image:
        """The HUD on an empty screen of the size that 1280x720 has at GUI scale 3. Grey boxes are vanilla's hotbar, hearts and food.
        ground: colour behind it; (0, 0, 0, 0) gives a layer that can be put on a picture of a map."""
        out = skin.on_screen(self.skin, width, height, ground=ground) if "hud/hotbar" in self.skin else Image.new("RGBA", (width, height), ground)
        for x, y, w, h in () if "hud/hotbar" in self.skin else ((-91, 22, 182, 22), (-91, 39, 81, 9), (10, 39, 81, 9), (-91, 29, 182, 5)):
            out.paste((70, 74, 82, 255), (width // 2 + x, height - y, width // 2 + x + w, height - y + h))
        for im, x, part in self._screen:
            if "corner" in part:
                off = part.get("offset", [0, 0])
                spot = self._corner_spot(part["corner"], (off[0] + part.get("shift", 0), off[1]), im.size, width, height)
            else:
                spot = width // 2 + x, part["top"] if "top" in part else height - part["bottom"]
            out.alpha_composite(im, (max(0, spot[0]), max(0, spot[1])))
        return out.resize((width * scale, height * scale), Image.NEAREST)

    def write(self, out, zips=True) -> dict:
        self.finish()
        out = Path(out)
        report = {}
        for half, folder, name in ((self.res, "resourcepack", f"{self.ns}-resources.zip"), (self.dat, "datapack", f"{self.ns}-data.zip")):
            if not half:
                continue
            shutil.rmtree(out / folder, ignore_errors=True)
            for path, body in half.items():
                target = out / folder / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(body)
            if zips:
                write_zip(out / name, half)
            report[folder] = len(half)
        out.mkdir(parents=True, exist_ok=True)
        lines, last = ["# Ready commands. Replace nothing; positions and glyphs are already computed.", ""], None
        for kind, line in self.commands:
            if kind != last:
                lines, last = [*lines, f"## {kind}"], kind
            lines.append(line)
        shared = sorted(p for p in self.res if p.startswith("assets/minecraft/"))
        if shared:
            added = ("assets/minecraft/atlases/", "assets/minecraft/lang/")
            lines += ["", "## files outside your namespace: these change the game for everybody who has the pack", *(p + ("   (added to the vanilla list, not replaced)" if p.startswith(added) else "") for p in shared)]
        scores = sorted({w["source"][6:] for w in self._gauges.values() if (w["source"] or "").startswith("score:")})
        if scores:
            lines += ["", "## scores the HUD reads; hud/load creates them, your functions or plugin fill them", *(f"/scoreboard players set <player> {o} <number>" for o in scores)]
        (out / "commands.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        (out / "strings.json").write_text(json.dumps(self.strings, ensure_ascii=True, indent=1) + "\n", encoding="utf-8")
        if self.preview:
            contact_sheet(self.preview).save(out / "preview.png")
        if self._screen:
            self.screen().save(out / "hud.png")
        return report


def _pad(image, height):
    if image.height >= height:
        return image
    out = Image.new("RGBA", (image.width, height))
    out.paste(image, (0, 0))
    return out


def compass(width, facing, look, letters="NESW"):
    """The strip of a compass bar for one direction. facing is Minecraft yaw: 0 south, 90 west, 180 north, 270 east.
    letters: north, east, south, west, for example "BĐNT" in Vietnamese."""
    if len(letters) != 4:
        raise KitError(f"compass letters: north, east, south and west, four in all, not {letters!r}")
    t, h = art.theme(look), 16
    s = art.Sprite(width, h)
    for x in range(width):
        for y in range(2, 14):
            if art._cut(x, y - 2, width, 12, 2):
                continue
            edge = y in (2, 13) or x in (0, width - 1)
            s.set(x, y, "ink" if edge else t.frame if y in (3, 12) else "ink", 0 if edge else (4 if y == 3 else 2) if y in (3, 12) else 1)
    per = 180 / (width - 8)                                           # half a turn is visible
    for a in range(0, 360, 15):
        d = (a - facing + 180) % 360 - 180
        x = round(width / 2 + d / per)
        if not 5 <= x <= width - 6:
            continue
        name = {0: letters[2], 90: letters[3], 180: letters[0], 270: letters[1]}.get(a)
        if name:
            w = art.text_width(name)
            if x - w // 2 >= 4 and x + w // 2 <= width - 5:
                art.write(s, x, 4, name, "blood" if a == 180 else "paper", 4 if a == 180 else 5, align="centre")
        else:
            for y in range(6 if a % 45 == 0 else 7, 10 if a % 45 == 0 else 9):
                s.set(x, y, t.frame if a % 45 == 0 else "ink", 4)
    mid = width // 2
    for dx, y in ((-1, 14), (0, 14), (1, 14), (0, 13), (-1, 1), (0, 1), (1, 1), (0, 2)):
        s.set(mid + dx, y, "gold", 5)
    return s


def write_zip(target, files: dict):
    """Same input, same bytes: fixed dates and order."""
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(files):
            info = zipfile.ZipInfo(path, (2025, 12, 9, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, files[path])


SECTIONS = ("weapons", "items", "armour", "effects", "buttons", "menus")


def contact_sheet(preview: dict, scale=3, limit=420) -> Image.Image:
    """Everything that was drawn, with its name, on the grey of a vanilla slot, so weak silhouettes show."""
    letters = set(art.CHARSET) | {" "}
    label = lambda text: "".join(c if c in letters else "?" for c in text.replace("_", " "))
    y, spots = 4, []
    for section in [*SECTIONS, *(k for k in preview if k not in SECTIONS)]:
        if not preview.get(section):
            continue
        spots.append((None, 4, y, section.capitalize(), 4))
        y, x, row = y + 15, 4, 0
        for name, pictures in preview[section]:
            wide = max(sum(p.width + 2 for p in pictures), art.text_width(label(name)) + 2)
            if x > 4 and x + wide > limit:
                x, y, row = 4, y + row + 4, 0
            across = x
            for p in pictures:
                spots.append((p, across, y, None, 0))
                across += p.width + 2
            high = max(p.height for p in pictures)
            spots.append((None, x, y + high + 2, name, 5))
            x, row = x + wide + 6, max(row, high + 13)
        y += row + 8
    out = Image.new("RGBA", (max([limit, *(x + p.width for p, x, *_ in spots if p)]) + 4, y), (92, 92, 100, 255))
    words = art.Sprite(*out.size)
    for p, x, y, text, level in spots:
        if p:
            out.alpha_composite(p, (x, y))
        else:
            art.write(words, x, y, label(text), "gold" if level == 4 else "paper", level, ("ink", 0))
    out.alpha_composite(words.image())
    return out.resize((out.width * scale, out.height * scale), Image.NEAREST)


EXAMPLE = {
    "namespace": "demo", "title": "Demo pack", "style": "auto",
    "effects": {"frost_cut": {"kind": "slash", "ramp": "ice", "accent": "snow", "motif": "flake", "roll": 20, "sound": "minecraft:entity.player.attack.sweep"}, "frost_charge": {"kind": "gather", "ramp": "ice", "motif": "flake"}},
    "weapons": {"frostfang": {"kind": "greatsword", "style": "crystal", "blade": "ice", "metal": "night", "grip": "night", "gem": "gold", "emblem": "flake", "glow": ["ice"], "effect": "frost_cut", "charge": "frost_charge", "title": "Frostfang", "tooltip": "winter"}},
    "armour": {"frost": {"style": "scale", "main": "ice", "trim": "gold", "gem": "coral", "helmet": "horned", "wings": "crystal", "glow": "snow", "tooltip": "winter"}},
    "animated": {"lucky_coin": {"image": "coin", "make": "spin", "ticks": 2, "title": "Lucky Coin"}},
    "tooltips": {"winter": "winter"},
    "menus": {"shop": {"rows": 3, "title": {"en_us": "Shop", "vi_vn": "Cửa Hàng"}, "theme": "winter", "slots": "none", "widgets": [{"slots": [0, 0, 7, 3]}, {"slots": [8, 0, 1, 3], "state": "accent"}]}},
    "buttons": {"buy": {"text": "Buy", "icon": "coin", "width": 3, "theme": "winter"}},
    "hud": {"theme": "winter", "parts": [
        {"id": "health", "gauge": [80, 8], "icon": "heart", "ramp": "blood", "x": -91, "bottom": 52, "source": "health"},
        {"id": "food", "gauge": [80, 8], "icon": "stamina", "ramp": "leaf", "mirror": True, "x": 2, "bottom": 52, "source": "food"},
        {"id": "compass", "compass": 120, "x": -60, "top": 4, "source": "yaw"}]},
}


EXTEND = {"ramps": art.add_ramp, "themes": art.add_theme, "icons": art.add_icon, "big_icons": icons.add_big_icon, "emblems": arms.add_emblem, "motifs": vfx.add_motif, "weapons": arms.add_weapon, "helmets": wear.add_helmet, "wings": wear.add_wings, "drawings": props.add_drawing}


def extend(section: dict) -> None:
    """Teach the kit names of your own; the order above lets a weapon use a ramp or an emblem from the same description."""
    if set(section) - set(EXTEND):
        raise KitError(f"extend: unknown key {sorted(set(section) - set(EXTEND))}; use {', '.join(EXTEND)}")
    for key, add in EXTEND.items():
        for name, spec in section.get(key, {}).items():
            try:
                add(name, spec) if key in ("ramps", "themes") else add(name, spec, _FOLDER[0])
            except (TypeError, KeyError) as problem:
                raise KitError(f"extend.{key}.{name}: {problem}") from None
            except ValueError as problem:
                raise KitError(f"extend.{key}: {problem}") from None


KEYS = ("namespace", "title", "extend", "effects", "particles", "weapons", "armour", "animated", "cooldown_items", "icons", "buttons", "tooltips", "style", "interface", "bosses", "menus", "hud", "shader_features")


def build(description: dict, out=None, folder=".") -> Kit:
    """Build from a description. Its keys: see KEYS. PNG paths in it start at `folder`."""
    if set(description) - set(KEYS):
        raise KitError(f"unknown key {sorted(set(description) - set(KEYS))}; use {', '.join(KEYS)}")
    if "namespace" not in description:
        raise KitError('the description needs a "namespace"')
    _FOLDER[0] = Path(folder)
    extend(description.get("extend", {}))
    kit = Kit(description["namespace"], description.get("title", "Made with pack_kit"))
    if description.get("style"):
        try:
            frames.family(description["style"])
        except ValueError as problem:
            raise KitError(f"style: {problem}") from None
        kit.style = description["style"]
    if description.get("interface"):
        given = description["interface"]
        kit.interface(**({"theme": given} if isinstance(given, str) else given))
    for key, method in (("bosses", kit.boss), ("effects", kit.effect), ("particles", kit.particle), ("weapons", kit.weapon), ("armour", kit.armour), ("animated", kit.animated), ("cooldown_items", kit.cooldown_item), ("icons", kit.item), ("buttons", kit.button), ("menus", kit.menu)):
        for name, options in description.get(key, {}).items():
            try:
                method(name, **options)
            except TypeError as problem:
                raise KitError(f"{key}.{name}: {str(problem).split(') ')[-1]}") from None
            except ValueError as problem:
                raise KitError(str(problem) if isinstance(problem, KitError) else f"{key}.{name}: {problem}") from None
    for name, look in description.get("tooltips", {}).items():
        kit.tooltip(name, look)
    if description.get("hud"):
        kit.hud(**description["hud"])
    kit.shader_features.update(description.get("shader_features", {}))
    if out is not None:
        kit.write(out)
    return kit


def item_picture(description: dict, name: str, folder=".") -> Image.Image:
    """One item of a description as a flat picture, for menus: weapons 32x32, everything else 16x16, a 3D helmet seen from the front."""
    _FOLDER[0] = Path(folder)
    for section in ("weapons", "armour", "animated", "cooldown_items", "icons"):
        for key, spec in description.get(section, {}).items():
            if name != key and not (section == "armour" and name in {f"{key}_{piece}" for piece in SLOTS}):
                continue
            try:
                extend(description.get("extend", {}))
                if section == "weapons" and "image" not in spec:
                    skip = ("title", "lore", "tooltip", "colour", "rarity", "attribute_modifiers", "enchantments", "enchantment_glint_override", "glow", "pose", "effect", "charge", "charge_ticks", "base")
                    return arms.weapon(**{k: v for k, v in spec.items() if k not in skip}).image()
                kit = Kit("picture")
                {"weapons": kit.weapon, "armour": kit.armour, "animated": kit.animated, "cooldown_items": kit.cooldown_item, "icons": kit.item}[section](key, **{k: v for k, v in spec.items() if k not in ("effect", "charge")})
                if section == "armour" and name.endswith("_helmet") and spec.get("helmet"):
                    return wear.helmet_preview(wear.helmet(spec["helmet"], spec.get("main", "silver"), spec.get("trim", "gold"), spec.get("gem", "coral"))[0], size=24, scale=1.6)
                return kit.thumbs[name]
            except TypeError as problem:
                raise KitError(f"{section}.{key}: {str(problem).split(') ')[-1]}") from None
    known = [*description.get("weapons", {}), *(f"{k}_{piece}" for k in description.get("armour", {}) for piece in SLOTS), *(k for section in ("animated", "cooldown_items", "icons") for k in description.get(section, {}))]
    raise KitError(f"the pack has no item {name!r}; it has {', '.join(known) or 'none'}")


EXAMPLES = Path(__file__).resolve().parents[1] / "data"


def example(theme=None) -> dict:
    if theme in (None, "winter"):
        return EXAMPLE
    path = EXAMPLES / f"pack-example-{theme}.json"
    if not path.is_file():
        raise KitError(f"no example {theme!r}; use {', '.join(['winter', *sorted(p.stem[13:] for p in EXAMPLES.glob('pack-example-*.json'))])}")
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):                              # a Windows console may use a code page without Vietnamese letters
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="build both packs from a JSON description")
    b.add_argument("description"), b.add_argument("out")
    e = sub.add_parser("example", help="print a description to start from")
    e.add_argument("--theme", help="winter (small, default), interface (all menus and HUD in pixel frames) or desert-pirate (complete, with its own shapes)")
    sub.add_parser("kinds", help="list every name a description may use")
    a = p.parse_args(argv)
    try:
        if a.command == "example":
            path = EXAMPLES / f"pack-example-{a.theme}.json"
            print(path.read_text(encoding="utf-8").rstrip() if a.theme and path.is_file() else json.dumps(example(a.theme), ensure_ascii=False, indent=1))
        elif a.command == "kinds":
            for title, names in (("weapon kinds", arms.TYPES), *((f"  {k} styles", v) for k, v in arms.STYLES.items() if v), ("emblems", arms.SMALL), ("hand poses", arms.POSES), ("effect kinds", vfx.KINDS), ("effect motifs", vfx.MOTIFS),
                                 ("armour styles", wear.STYLES), ("3D helmets", wear.HELMETS), ("wings", [*wear.WINGS, *wear.CAPES]), ("  with room for an emblem", sorted(wear._EMBLEM_ROOM)), ("frame makers", MAKERS), ("looks", Looks.KINDS), ("menu widgets", Kit.WIDGETS), ("HUD sources", Kit.SOURCES),
                                 ("frame families (style)", frames.FAMILIES), ("menu screens", screens.SCREENS), ("rarities", frames.RARITY), ("interface looks", skin.LOOKS), ("interface parts", skin.PARTS), ("big icons", icons.names()), ("themes", art.THEMES), ("ramps", sorted(art.RAMPS)), ("item drawings", [*props.DRAWINGS, *props.DIALS]), ("icons", art.ICON_NAMES), ("extend", EXTEND)):
                print(f"{title}: {', '.join(names)}")
        else:
            source = Path(a.description)
            kit = build(json.loads(source.read_text(encoding="utf-8")), a.out, source.parent)
            print(f"{len(kit.res)} resource files, {len(kit.dat)} data files in {a.out}; commands in commands.txt, plugin strings in strings.json, art in preview.png")
    except (OSError, ValueError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
