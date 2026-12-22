"""Build the seasonal spawns:  python build.py [spring summer autumn winter] [--regions] [--report]

Writes out/<season>.schem, out/<season>.bin (web preview), out/<season>.json (places, checks, measurements), the decoration
function of the datapack and, with --regions, the region files of the dimension.
"""

import importlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
TINT = {"spring": {"grass": "#A7CE72", "leaf": "#7FB069", "water": "#5DB7EF"}, "summer": {"grass": "#6FC04B", "leaf": "#4FA83A", "water": "#35C7C9"},
        "autumn": {"grass": "#C8A24A", "leaf": "#D9662B", "water": "#3F7FA8"}, "winter": {"grass": "#8AB7A4", "leaf": "#6E9A86", "water": "#4A77C9"}}


def main():
    OUT.mkdir(exist_ok=True)
    for season in [a for a in sys.argv[1:] if a in TINT] or TINT:
        t = time.time()
        m = importlib.import_module(season).build()
        import map_details as d
        x, y, z = m.marks["spawn"]
        m.save_schem(OUT / f"{season}.schem", anchor=(x, y, z))
        head = m.save_preview(OUT / f"{season}.bin", TINT[season])
        goals = {k: v for k, v in m.marks.items() if k != "spawn" and "parkour" not in k}
        measured = d.detail_report(m, (x, y, z))
        places = {k: [round(float(c), 1) for c in v] for k, v in sorted(m.marks.items())}
        report = {**m.stats(), "spawn": [x, y, z], "places": places, "problems": m.problems(), "unreachable": [k for k, ok in m.walkable((x, y, z), goals).items() if not ok],
                  "measured": {k: v for k, v in measured.items() if k not in ("findings", "room_list")}, "work_list": measured["findings"]}
        (OUT / f"{season}.json").write_text(json.dumps(report, indent=1))
        m.save_entities(HERE / f"pack/data/seasons/function/decor/{season}.mcfunction", (x, y, z), f"decor_{season}", f"Animals, stand-ins and displays of the {season} spawn")
        print(season, report["blocks"], "blocks", report["kinds"], "kinds", len(m.entities), "entities", sum(q["quads"] for q in head["layers"]) if head else "", "quads", round((OUT / f"{season}.bin").stat().st_size / 1e6, 2), "MB", round(time.time() - t, 1), "s")
        for line in report["problems"][:25]:
            print("  !", line)
        print("  unreachable:", report["unreachable"])
        if "--report" in sys.argv:
            print(d.report_text(measured))
        if "--regions" in sys.argv:
            m.biome = f"seasons:{season}"
            m.save_regions(OUT / "regions" / season)


if __name__ == "__main__":
    main()
