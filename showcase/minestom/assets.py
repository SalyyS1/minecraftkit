"""Collects what the server jar carries, into assets/: the map and two resource packs of the other showcases, unchanged, and the pack and
dialogs made for this game. Run it inside the MCKit repository; the source download has the finished folder.

python3 assets.py [folder for preview pictures]            needs Pillow
"""
import io
import json
import shutil
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1]
DOWNLOADS = KIT / "site" / "downloads"
sys.path.insert(0, str(KIT / "scripts"))
sys.path.insert(0, str(KIT / "showcase" / "dialog"))

from PIL import Image  # noqa: E402

import dialog_kit  # noqa: E402
import portraits  # noqa: E402
import scenery  # noqa: E402

BLOSSOM = ["................",
           "......1111......",
           ".....155441.....",
           ".....154441.....",
           "..111154431111..",
           ".15541443144431.",
           ".154441331444431",
           ".1444431gg344431",
           ".144331ggGg13331",
           "..13331gGGg1311.",
           "...1115gggg51...",
           "..15544133144431",
           "..1544431444431.",
           "..144431.144431.",
           "...1331...1331..",
           "....11.....11..."]
COLOURS = {"1": "#8E3B5C", "3": "#D9738F", "4": "#F29BB2", "5": "#FFD3DE", "g": "#F2B134", "G": "#FFE9A8"}


def words(en, vi):
    return {"en": en, "vi": vi}


def rule(y, icon, title, text):
    return {"type": "card", "x": 14, "y": y, "w": 272, "h": 24, "elements": [
        {"type": "icon", "icon": icon, "x": 8, "y": 6},
        {"type": "text", "x": 28, "y": 2, "text": title, "font": "pixel"},
        {"type": "text", "x": 28, "y": 12, "w": 240, "text": text, "color": "wood:2"}]}


MENU = {
    "namespace": "petalrush", "languages": ["en", "vi"], "style": "fantasy", "theme": "spring", "widgets": "spring",
    "pack_description": "Petal Rush: dialogs and blossoms",
    "characters": {"mira": portraits.PEOPLE["mira"]},
    "pages": {"welcome": {
        "title": "Petal Rush", "size": [300, 232],
        "elements": [
            {"type": "image", "image": scenery.strip("spring"), "x": 12, "y": 14},
            {"type": "portrait", "character": "mira", "mood": "happy", "x": 14, "y": 55, "base": "minecraft:pink_tulip"},
            {"type": "bubble", "x": 81, "y": 57, "w": 205, "h": 50},
            {"type": "text", "x": 95, "y": 64, "w": 186, "text": words(
                "The wind took my blossoms again! Bring me as many as you can. The best gatherer wins.",
                "Gió lại cuốn hết hoa của tôi rồi! Nhặt giúp tôi thật nhiều nhé. Ai nhặt được nhiều nhất sẽ thắng.")},
            rule(124, "blossom", words("Gather", "Nhặt hoa"), words("Walk over blossoms. Golden ones count five.", "Chạy qua hoa để nhặt. Hoa vàng tính năm điểm.")),
            rule(150, "bolt", words("Dash", "Lướt gió"), words("Right-click with the fan to ride a gust.", "Cầm quạt, bấm chuột phải để lướt theo gió.")),
            rule(176, "leaf", words("Shake", "Giành hoa"), words("Hit the fox or a rival: they drop blossoms.", "Đánh cáo hoặc đối thủ để họ làm rơi hoa.")),
        ],
        "columns": 2,
        "buttons": [
            {"label": words("I'm ready", "Sẵn sàng"), "icon": "check", "width": 134, "click": {"custom": "petalrush:ready"}},
            {"label": words("Look around first", "Đi dạo đã"), "icon": "eye", "width": 134, "click": {"close": True}}],
    }},
}


def main() -> int:
    out = HERE / "assets"
    shutil.rmtree(out, ignore_errors=True)
    (out / "packs").mkdir(parents=True)
    (out / "dialogs").mkdir()
    shutil.copyfile(DOWNLOADS / "spring-spawn.schem", out / "map.schem")
    (out / "world").mkdir()
    for kind in ("dimension_type", "worldgen/biome"):
        shutil.copyfile(KIT / "showcase/map/pack/data/seasons" / kind / "spring.json", out / "world" / f"{Path(kind).name}.json")
    for order, (archive, inner) in enumerate([("four-seasons-pack.zip", "four-seasons-resources.zip"), ("server-effects.zip", "server-effects-pack.zip")], 1):
        with zipfile.ZipFile(DOWNLOADS / archive) as z:
            (out / "packs" / f"{order}-{inner}").write_bytes(z.read(inner))
    made = dialog_kit.build(MENU)
    for note in made.notes:
        print("check:", note)
    if len(sys.argv) > 1:
        dialog_kit.preview(made, Path(sys.argv[1]), None, (427, 240))
    for language in MENU["languages"]:
        (out / "dialogs" / f"welcome_{language}.json").write_text(json.dumps(made.dialogs[f"{language}/welcome"], ensure_ascii=False), encoding="utf-8")
    picture = Image.new("RGBA", (16, 16))
    for y, row in enumerate(BLOSSOM):
        for x, c in enumerate(row):
            if c != ".":
                picture.putpixel((x, y), tuple(bytes.fromhex(COLOURS[c][1:])) + (255,))
    data = io.BytesIO()
    picture.save(data, "PNG", optimize=True)
    files = {**made.assets,
             "assets/petalrush/textures/item/blossom.png": data.getvalue(),
             "assets/petalrush/models/item/blossom.json": json.dumps({"parent": "minecraft:item/generated", "textures": {"layer0": "petalrush:item/blossom"}}),
             "assets/petalrush/items/blossom.json": json.dumps({"model": {"type": "minecraft:model", "model": "petalrush:item/blossom"}})}
    with zipfile.ZipFile(out / "packs" / "3-petal-rush-resources.zip", "w") as z:
        for name, content in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), content, zipfile.ZIP_DEFLATED, 9)
    for f in sorted(out.rglob("*")):
        if f.is_file():
            print(f"{f.stat().st_size:>8}  {f.relative_to(HERE)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
