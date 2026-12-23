"""Builds everything a visitor gets: the data pack in English and Vietnamese, the 3D views of the web page.

    python3 make.py            data packs and views -> site/downloads/wild.zip, site/media/wild/*.bin
    python3 make.py packs      data packs only
"""
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import places
from common import ROOT, Map, sk

SITE = ROOT / "site"
HERE = Path(__file__).resolve().parent
VIEWS = {"shrine": ("river_shrine", "turtle_whole", "flat"), "tower-whole": ("watchtower", "standing", "hill"), "tower-split": ("watchtower", "split", "slope"), "tower-fallen": ("watchtower", "fallen_head", "slope"),
         "tower-grown": ("watchtower", "grown", "hill"), "camp": ("traders_camp", "umbrella", "bumps")}
TINT = {"grass": "#7FA85A", "leaf": "#5F8F45", "water": "#4A7FA8"}


def packs():
    goal = SITE / "downloads" / "wild.zip"
    draft = goal.with_suffix(".part")                                         # a build that is stopped halfway must not leave an empty download
    with zipfile.ZipFile(draft, "w", zipfile.ZIP_DEFLATED) as out, tempfile.TemporaryDirectory() as folder:
        for lang in ("en", "vi"):
            kit = places.kit(lang)
            kit.write(Path(folder) / lang)
            out.writestr(zipfile.ZipInfo(f"wild-datapack-{lang}.zip", sk.DATE), (Path(folder) / lang / "wild.zip").read_bytes())
        out.writestr(zipfile.ZipInfo("README.md", sk.DATE), (HERE / "README.md").read_text(encoding="utf-8"), zipfile.ZIP_DEFLATED)
    draft.replace(goal)
    print("wild.zip", goal.stat().st_size // 1024, "KB")


def _slice(m, low, high=None):
    """Only the layers that a visitor should see, as a map of its own."""
    out = Map(m.w, (high or m.h) - low, m.d)
    out.palette, out._ids, out.a = m.palette, m._ids, m.a[low:high].copy()
    return out


def views():
    kit = places.kit("en")
    (SITE / "media" / "wild").mkdir(parents=True, exist_ok=True)
    for name, (place, piece, ground) in VIEWS.items():
        p = kit.places[place]
        for seed in range(80):                                                # the first copy that shows this variant
            names = [q.piece.name for q in sk.assemble(p, seed, lambda x, z: 60, 60 if p.ground == "water" else None)]
            if piece in names and (place != "traders_camp" or {"repair", "cook", "pen"} & set(names)):
                break
        site = sk.raise_site(p, seed, ground, rest=True)
        if place == "river_shrine":
            shown = _slice(site.m, site.water - 11)
            rooms = np.where(site.owner >= 0, site.m.a, 0)                    # the same shrine without earth and ceilings
            site.m.a = rooms
            floor = next(q for q in site.puts if q.piece.name.startswith("hall")).at[1] + 2
            _slice(site.m, floor - 4, floor + 5).save_preview(SITE / "media/wild/shrine-inside.bin", TINT)
        else:
            shown = _slice(site.m, max(0, int(site.top.min()) - 2))
        half = 34 if place != "traders_camp" else 40                          # cut the empty land around it
        mask = np.maximum(np.abs(shown.gx), np.abs(shown.gz)) > half
        shown.a[:, mask] = 0
        shown.save_preview(SITE / "media/wild" / f"{name}.bin", TINT)
        print(name, seed, (SITE / "media/wild" / f"{name}.bin").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    packs()
    if "packs" not in sys.argv:
        views()
