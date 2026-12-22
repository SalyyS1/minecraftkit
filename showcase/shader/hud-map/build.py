#!/usr/bin/env python3
"""Minimap, world map and waypoints for the four season islands: python3 build.py [folder for both packs] [--zip]

Everything a server owner would change is in the tables below. hud.json next to this file is the same configuration for the command line
(python scripts/hud_map.py build hud.json RESOURCES DATAPACK); --zip writes it again together with site/downloads/minimap-waypoints.zip.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import core_shader_kit as csk
import hud_map

MAPS = {  # title, grass, leaves, water, colour around the island
    "spring": ("Spring Isle", "#A7CE72", "#7FB85E", "#5DB7EF", "#9CC4E0"), "summer": ("Summer Isle", "#6FC04B", "#5FAE4A", "#2FA9C9", "#7CC3D8"),
    "autumn": ("Autumn Isle", "#B9973F", "#D9662B", "#3F7FA8", "#9FB3C6"), "winter": ("Winter Isle", "#8AB7A4", "#5F8F7C", "#5F86E0", "#8FA9CC")}
PLACES = {  # id: name, icon, colour, x, y, z
    "spring": {"pagoda": ("Pagoda", "tower", "red", 42, 62, -20), "greenhouse": ("Greenhouse", "tree", "green", -47, 53, 14), "teahouse": ("Tea house", "food", "teal", 36, 54, 16),
               "lanterns": ("Lantern maker", "shop", "gold", 18, 53, 40), "shrine": ("Hill shrine", "star", "violet", -4, 62, -30), "spring_gate": ("Portals", "portal", "blue", -29, 54, 48)},
    "summer": {"lighthouse": ("Lighthouse", "tower", "red", -39, 65, -26), "harbour": ("Harbour", "boat", "blue", 43, 53, 2), "tavern": ("Tavern", "food", "gold", -9, 55, -28),
               "market": ("Market", "shop", "pink", -34, 54, 20), "smugglers": ("Smugglers' cave", "cave", "violet", -43, 53, -31), "summer_gate": ("Portals", "portal", "teal", -30, 53, 48)},
    "autumn": {"townhall": ("Town hall", "flag", "red", 0, 54, -26), "smithy": ("Smithy", "shop", "gold", 25, 53, 5), "inn": ("Inn", "bed", "teal", -24, 53, -14),
               "windmill": ("Windmill", "tower", "blue", 43, 64, -22), "orchard": ("Orchard", "tree", "green", -21, 53, 46), "autumn_gate": ("Portals", "portal", "violet", 27, 53, 49)},
    "winter": {"observatory": ("Observatory", "star", "violet", 0, 69, -30), "lodge": ("Lodge", "bed", "red", -32, 53, 8), "igloo": ("Igloo", "house", "blue", 37, 53, 9),
               "toymaker": ("Toy maker", "crate", "gold", -36, 54, 25), "crystal": ("Crystal cave", "cave", "teal", -44, 53, -28), "winter_gate": ("Portals", "portal", "pink", 23, 54, 51)}}
AREAS = {  # name and x1 z1 x2 z2, small ones first
    "spring": [("Great cherry", -22, -20, 22, 20), ("Pagoda hill", 28, -44, 60, -8), ("Gardener's corner", -62, 0, -26, 32), ("Red gate avenue", -8, 21, 8, 60), ("Sweet row", 9, 28, 50, 56)],
    "summer": [("Shell fountain", -18, -18, 18, 18), ("Harbour", 20, -16, 62, 38), ("Tavern terrace", -20, -52, 42, -20), ("Lighthouse hill", -60, -48, -21, -12), ("Beach", -44, 34, 40, 64)],
    "autumn": [("Clock square", -18, -18, 18, 18), ("Town hall yard", -20, -52, 18, -19), ("Forge lane", 19, -16, 48, 14), ("Orchard", -36, 30, -4, 64), ("Fields", -56, 14, -20, 40)],
    "winter": [("Winter market", -20, -20, 20, 20), ("Observatory rock", -18, -62, 18, -21), ("Frozen lake", 18, 2, 62, 42), ("Lodge", -58, -14, -22, 20), ("Sledge run", 28, -60, 62, -8)]}


def spec() -> dict:
    maps = [{"id": s, "map": str(ROOT / f"showcase/map/out/{s}.schem"), "dimension": f"seasons:{s}", "title": t, "spawn": [0, 53, 38], "void": void,
             "tint": {"grass": grass, "leaf": leaf, "water": water}} for s, (t, grass, leaf, water, void) in MAPS.items()]
    places = [{"id": pid, "map": s, "name": name, "icon": icon, "color": color, "at": [x, y, z]} for s, rows in PLACES.items() for pid, (name, icon, color, x, y, z) in rows.items()]
    areas = [{"map": s, "name": name, "box": box} for s, rows in AREAS.items() for name, *box in rows]
    return {"namespace": "hudmap", "maps": maps, "minimap": {"slot": "top_right", "size": 82, "frame": "round", "look": "wood"}, "places": places, "areas": areas}


def main():
    args = [a for a in sys.argv[1:] if a != "--zip"]
    out = Path(args[0]) if args else HERE / "out"
    hud_map.build(spec(), out / "resourcepack", out / "datapack")
    print(out)
    if "--zip" in sys.argv:
        plain = spec()
        for m in plain["maps"]:
            m["map"] = f"../../map/out/{m['id']}.schem"
        (HERE / "hud.json").write_text(json.dumps(plain, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        files = {f"minimap-waypoints/{part}/{k}": v for part in ("resourcepack", "datapack") for k, v in csk._pack_files(out / part).items()}
        files["minimap-waypoints/README.md"] = (HERE / "README.md").read_bytes()
        files["minimap-waypoints/hud.json"] = (HERE / "hud.json").read_bytes()
        csk.write_zip(ROOT / "site/downloads/minimap-waypoints.zip", files)


if __name__ == "__main__":
    main()
