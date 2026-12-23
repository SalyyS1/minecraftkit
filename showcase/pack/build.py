#!/usr/bin/env python3
"""Build Four Seasons Pack: python3 build.py [output folder]. Needs Python 3.10+ and Pillow."""
import json
import shutil
import sys
import zipfile
from pathlib import Path

from PIL import Image

import collection
import gui
import items
import paintings
from art import MAIN, SEASONS, Sprite
from catalog import LANG, adopt
from data import GLYPH, functions, registries
from weapons import WEAPONS

HERE = Path(__file__).resolve().parent
NS = "seasons"
RESOURCE, DATA = [75, 0], [94, 1]          # what 1.21.11 reports in version.json


class Pack:
    def __init__(self, folder):
        self.folder = folder
        shutil.rmtree(folder, ignore_errors=True)

    def json(self, path, value):
        self.text(path, json.dumps(value, ensure_ascii=False, indent=1) + "\n")

    def text(self, path, value):
        target = self.folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(value, encoding="utf-8")

    def image(self, path, image):
        target = self.folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        image.save(target, optimize=True)

    def zip(self, target):
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for f in sorted(p for p in self.folder.rglob("*") if p.is_file()):
                info = zipfile.ZipInfo(f.relative_to(self.folder).as_posix(), (2025, 12, 9, 0, 0, 0))     # fixed date: same input, same bytes
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, f.read_bytes())


def meta(text, low):
    """min_format is exact, max_format as a plain number means "any minor version of it"."""
    return {"pack": {"description": {"text": text, "color": "#F29BB2"}, "min_format": low, "max_format": low[0]}}


def model(name):
    return {"type": "minecraft:model", "model": f"{NS}:item/{name}"}


def resource_pack(p):
    a = f"assets/{NS}"
    p.json("pack.mcmeta", meta("Four Seasons Pack for 1.21.11", RESOURCE))
    define = lambda name, tree, **extra: p.json(f"{a}/items/{name}.json", {"model": tree, **extra})

    def flat(name, sprite, parent="minecraft:item/generated"):
        p.image(f"{a}/textures/item/{name}.png", sprite if isinstance(sprite, Image.Image) else sprite.image())
        p.json(f"{a}/models/item/{name}.json", {"parent": parent, "textures": {"layer0": f"{NS}:item/{name}"}})

    def solid(name, built, texture=None, **extra):
        shape, display = built
        if texture is None:
            p.image(f"{a}/textures/item/{name}.png", shape.sheet)
        p.json(f"{a}/models/item/{name}.json", shape.json(f"{NS}:item/{texture or name}", display, **extra))

    for name, draw in WEAPONS.items():
        solid(name, draw(), gui_light="front")
        define(name, model(name))
    for s in SEASONS:
        flat(f"{s}_key", items.key(s), "minecraft:item/handheld")
        define(f"{s}_key", model(f"{s}_key"))
        solid(f"{s}_planter", items.planter(s))
        define(f"{s}_planter", model(f"{s}_planter"))
        big = paintings.painting(s)
        p.image(f"{a}/textures/painting/same_tree_{s}.png", big)
        small = Image.new("RGBA", (16, 16))
        small.paste(big.resize((12, 16), Image.NEAREST), (2, 0))
        flat(f"{s}_painting", small)
        define(f"{s}_painting", model(f"{s}_painting"))
        back, frame = gui.tooltip(s)
        for part, image in (("background", back), ("frame", frame)):
            p.image(f"{a}/textures/gui/sprites/tooltip/{s}_{part}.png", image)
            p.json(f"{a}/textures/gui/sprites/tooltip/{s}_{part}.png.mcmeta", {"gui": {"scaling": {"type": "nine_slice", "width": 48, "height": 48, "border": 16, "stretch_inner": True}}})
    for name in items.FOOD:
        flat(name, items.food(name))
        define(name, model(name))
    solid("gardener_hat", items.hat())
    define("gardener_hat", model("gardener_hat"))

    # one item, several looks: how many there are ...
    for name, draw in (("petal", items.coin), ("petal_few", items.coins_few), ("petal_pouch", items.coins_pouch)):
        flat(name, draw())
    define("petal", {"type": "minecraft:range_dispatch", "property": "minecraft:count", "normalize": False, "fallback": model("petal"), "entries": [{"threshold": 8, "model": model("petal_few")}, {"threshold": 32, "model": model("petal_pouch")}]})
    # ... where you stand, and on a server without season worlds, which month it is ...
    for s in SEASONS:
        flat(f"almanac_{s}", items.dial(s))
    months = {"spring": ["03", "04", "05"], "summer": ["06", "07", "08"], "autumn": ["09", "10", "11"], "winter": ["12", "01", "02"]}
    define("almanac", {"type": "minecraft:select", "property": "minecraft:context_dimension", "cases": [{"when": f"{NS}:{s}", "model": model(f"almanac_{s}")} for s in SEASONS],
                       "fallback": {"type": "minecraft:select", "property": "minecraft:local_time", "pattern": "MM", "cases": [{"when": months[s], "model": model(f"almanac_{s}")} for s in SEASONS], "fallback": model("almanac_spring")}})
    # ... which season is written on it, whether it is being used, and for how long
    cases = []
    lantern = lambda s, stage: f"lantern_{s}" + (f"_{stage + 1}" if stage else "")
    for s in SEASONS:
        for stage in range(4):
            solid(lantern(s, stage), items.lantern(s, stage))
        cases.append({"when": s, "model": {"type": "minecraft:condition", "property": "minecraft:using_item", "on_false": model(lantern(s, 0)), "on_true": {
            "type": "minecraft:range_dispatch", "property": "minecraft:use_duration", "scale": 0.05, "fallback": model(lantern(s, 1)), "entries": [{"threshold": 0.8, "model": model(lantern(s, 2))}, {"threshold": 1.7, "model": model(lantern(s, 3))}]}}})
    define("season_lantern", {"type": "minecraft:select", "property": "minecraft:custom_model_data", "index": 0, "cases": cases, "fallback": model("lantern_spring")}, hand_animation_on_swap=False)

    # interface
    p.image(f"{a}/textures/font/menu.png", gui.menu())
    providers = [{"type": "space", "advances": {GLYPH["left"]: -8 - gui.PAD_X, GLYPH["after_menu"]: 8 + gui.PAD_X - (gui.MENU_W + 1), GLYPH["nudge"]: -1, GLYPH["gap"]: 4}},
                 {"type": "bitmap", "file": f"{NS}:font/menu.png", "height": gui.MENU_H, "ascent": 13 + gui.PAD_Y, "chars": [GLYPH["menu"]]}]
    for lang in ("en", "vi"):
        sheet = Image.new("RGBA", (gui.BAR_W, gui.BAR_H * 4))
        for i, s in enumerate(SEASONS):
            sheet.paste(gui.bar_frame(s, lang), (0, i * gui.BAR_H))
        p.image(f"{a}/textures/font/bar_{lang}.png", sheet)
        providers.append({"type": "bitmap", "file": f"{NS}:font/bar_{lang}.png", "height": gui.BAR_H, "ascent": 10, "chars": [GLYPH[f"bar_{lang}_{s}"] for s in SEASONS]})
    sheet = Image.new("RGBA", (9 * len(gui.ICONS), 9))
    for i, name in enumerate(gui.ICONS):
        sheet.paste(gui.icon(name), (9 * i, 0))
    p.image(f"{a}/textures/font/icons.png", sheet)
    providers.append({"type": "bitmap", "file": f"{NS}:font/icons.png", "height": 9, "ascent": 8, "chars": ["".join(GLYPH[f"icon_{n}"] for n in gui.ICONS)]})
    p.json(f"{a}/font/gui.json", {"providers": providers})
    p.image(f"{a}/textures/gui/advancements/backgrounds/seasons.png", gui.tile())
    for name, filled in (("background", False), ("progress", True)):          # the only files outside our namespace
        p.image(f"assets/minecraft/textures/gui/sprites/boss_bar/white_{name}.png", gui.bar(filled))

    icon = Image.new("RGBA", (128, 128), (30, 26, 36, 255))
    for i, s in enumerate(SEASONS):
        sign = Sprite(16, 16).paste(items.boxed(items.emblem(s)), 2, 2).image().resize((64, 64), Image.NEAREST)
        icon.paste(sign, (i % 2 * 64, i // 2 * 64), sign)
    p.image("pack.png", icon)


def join(kit, resources, data):
    """Files of pack_kit beside our own. Both sides may only meet in the language files, which are merged."""
    for files, pack in ((kit.res, resources), (kit.dat, data)):
        for path, body in files.items():
            name = Path(path)
            if name.name == "pack.mcmeta" or path.startswith("data/minecraft/tags/function/"):
                continue
            if path.startswith(f"assets/{NS}/lang/"):
                LANG[name.stem].update({k: v for k, v in json.loads(body).items() if k not in LANG[name.stem]})
                continue
            target = pack.folder / path
            if target.exists():
                raise SystemExit(f"both halves write {path}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)


def main():
    out = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / "out"
    resources, data = Pack(out / "resourcepack"), Pack(out / "datapack")
    kit = collection.build()
    adopt(kit, collection.FIRST_FOUR)
    kit.finish()
    resource_pack(resources)
    data.json("pack.mcmeta", meta("Four Seasons Pack: items, vaults, planters, HUD", DATA))
    shutil.copy(resources.folder / "pack.png", data.folder / "pack.png")
    for path, value in registries().items():
        data.json(path, value)
    for path, value in functions().items():
        data.text(path, value)
    join(kit, resources, data)
    for lang, table in LANG.items():                                          # last: the tables above register their texts
        resources.json(f"assets/{NS}/lang/{lang}.json", dict(sorted(table.items())))
    resources.zip(out / "four-seasons-resources.zip")
    data.zip(out / "four-seasons-data.zip")
    with zipfile.ZipFile(out / "four-seasons-pack.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("four-seasons-resources.zip", "four-seasons-data.zip"):
            z.writestr(zipfile.ZipInfo(name, (2025, 12, 9, 0, 0, 0)), (out / name).read_bytes())
        z.writestr(zipfile.ZipInfo("README.md", (2025, 12, 9, 0, 0, 0)), (HERE / "PACK-README.md").read_bytes())
    print("built", *(f"{f.name} {f.stat().st_size // 1024} KB" for f in sorted(out.glob("*.zip"))))


if __name__ == "__main__":
    main()
