"""Pictures of the eight layouts of map_plan.py, each in another setting, built exactly as `mckit.py new` writes them.

    python showcase/map/layouts/layouts.py WORKFOLDER [layout ...]      builds and draws; finished parts in WORKFOLDER are kept
    python showcase/map/layouts/layouts.py WORKFOLDER --sheet           joins them into site/media/map/layouts-*.webp

The maps are the unchanged first version of a project: a wish, a layout, no hand work. Needs numpy and Pillow, no game.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import map_plan  # noqa: E402
import mckit_map_starter as starter  # noqa: E402
import mckit_themes  # noqa: E402
from map_render import Renderer  # noqa: E402

MEDIA = ROOT / "site" / "media" / "map"
SETTINGS = {                                                            # layout: wish, view from the air
    "street": ("phố cổ hội an đèn lồng", "28:32:1.14"),
    "terraces": ("xianxia mountain", "24:26:1.08"),
    "ring": ("candy", "25:36:1.12"),
    "harbour": ("pirate", "30:33:1.12"),
    "canyon": ("jungle temple", "18:40:1.14"),
    "courtyard": ("castle", "32:38:1.14"),
    "islets": ("heaven", "25:32:1.12"),
    "plaza": ("holiday", "22:30:1.08"),
}
SINGLES = ("street", "ring", "terraces", "harbour")                       # also as large pictures


def sky(text: str) -> tuple:
    return tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))


def build(layout: str, out: Path) -> None:
    wish, air = SETTINGS[layout]
    _, preset, _ = mckit_themes.resolve(wish)
    file = out / f"{layout}.py"
    file.write_text(starter.source(preset, "layouts", layout.title(), layout=layout), encoding="utf-8", newline="\n")
    spec = importlib.util.spec_from_file_location(f"layout_{layout}", file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    m = module.make({"npc": "Guide"})
    start = m.marks["spawn"]
    wrong = m.problems() + [k for k, ok in m.walkable(start, m.marks).items() if not ok]
    if wrong:
        raise SystemExit(f"{layout}: {wrong}")
    draw, back = Renderer(m, preset["land"]["tint"]), sky(module.SKY)
    x, y, z = start
    draw.picture(air, (1120, 760), back).save(out / f"{layout}-air.png")
    draw.picture(f"stand:{x}:{y}:{z}:{module.SPAWN_YAW}:-2", (1120, 660), back).save(out / f"{layout}-arrival.png")
    if layout in SINGLES:
        draw.picture(air, (1920, 1080), back).save(out / f"{layout}-large.png")
    map_plan.draw(module.PLAN, 1100, f"{layout}: {wish}").save(out / f"{layout}-plan.png")
    print(layout, m.a.shape, "fine", flush=True)


def sheet(out: Path) -> None:
    """Two layouts per row: from the air, below it the first view and the plan."""
    wide, gap, across = 1536, 12, 2
    w = (wide - gap * (across + 1)) // across
    air, low, head = round(w * 760 / 1120), 250, 34
    tall = head + air + 6 + low + gap
    rows = -(-len(SETTINGS) // across)
    paper = Image.new("RGB", (wide, gap + rows * tall), "#17181D")
    draw = ImageDraw.Draw(paper)
    for i, layout in enumerate(SETTINGS):
        x, y = gap + (i % across) * (w + gap), gap + (i // across) * tall
        draw.text((x + 2, y + 2), layout, fill="#F4EFE4", font=ImageFont.load_default(24))
        paper.paste(Image.open(out / f"{layout}-air.png").resize((w, air), Image.LANCZOS), (x, y + head))
        first = Image.open(out / f"{layout}-arrival.png")
        fw = round(low * first.width / first.height)
        paper.paste(first.resize((fw, low), Image.LANCZOS), (x, y + head + air + 6))
        plan = Image.open(out / f"{layout}-plan.png").convert("RGB")
        plan = plan.crop((0, 0, plan.width - 330, plan.height - 210))         # the drawing without legend and section
        room = w - fw - 6
        k = min(room / plan.width, low / plan.height)
        small = plan.resize((round(plan.width * k), round(plan.height * k)), Image.LANCZOS)
        box = Image.new("RGB", (room, low), "#F6F7F9")
        box.paste(small, ((room - small.width) // 2, (low - small.height) // 2))
        paper.paste(box, (x + fw + 6, y + head + air + 6))
    MEDIA.mkdir(parents=True, exist_ok=True)
    paper.save(MEDIA / "layouts-sheet.webp", quality=84, method=6)
    for layout in SINGLES:
        Image.open(out / f"{layout}-large.png").resize((1536, 864), Image.LANCZOS).save(MEDIA / f"layouts-{layout}.webp", quality=86, method=6)
    Image.open(out / "terraces-plan.png").convert("RGB").save(MEDIA / "layouts-plan.webp", quality=86, method=6)


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    if "--sheet" in sys.argv:
        return sheet(out)
    for layout in sys.argv[2:] or SETTINGS:
        if not (out / f"{layout}-plan.png").exists():
            build(layout, out)


if __name__ == "__main__":
    main()
