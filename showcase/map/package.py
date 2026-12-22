"""Zip the finished maps for download:  python package.py"""

import json
import shutil
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "site" / "downloads"
SEASONS = ("spring", "summer", "autumn", "winter")

OUT.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(OUT / "four-seasons-spawns.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    z.write(HERE / "README.md", "four-seasons-spawns/README.md")
    places = {s: {k: v for k, v in json.loads((HERE / "out" / f"{s}.json").read_text())["places"].items()} for s in SEASONS}
    z.writestr("four-seasons-spawns/places.json", "{\n" + ",\n".join(f' "{s}": {{\n' + ",\n".join(f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in p.items()) + "\n }" for s, p in places.items()) + "\n}\n")
    for path in sorted((HERE / "pack").rglob("*")):
        if path.is_file():
            z.write(path, f"four-seasons-spawns/datapack/four-seasons/{path.relative_to(HERE / 'pack')}")
    for season in SEASONS:
        z.write(HERE / "out" / f"{season}.schem", f"four-seasons-spawns/schematics/{season}.schem")
        for path in sorted((HERE / "out" / "regions" / season).glob("*.mca")):
            z.write(path, f"four-seasons-spawns/dimensions/seasons/{season}/region/{path.name}")
for season in SEASONS:
    shutil.copy(HERE / "out" / f"{season}.schem", OUT / f"{season}-spawn.schem")
    (HERE.parents[1] / "site" / "maps").mkdir(exist_ok=True)
    shutil.copy(HERE / "out" / f"{season}.bin", HERE.parents[1] / "site" / "maps" / f"{season}.bin")

with zipfile.ZipFile(OUT / "khaz-tharn.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    z.write(HERE / "khaz-tharn.md", "khaz-tharn/README.md")
    z.write(HERE / "out" / "khaz-tharn.schem", "khaz-tharn/khaz-tharn.schem")
    places = json.loads((HERE / "out" / "khaz-tharn.json").read_text())["places"]
    z.writestr("khaz-tharn/places.json", "{\n" + ",\n".join(f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in places.items()) + "\n}\n")
    z.writestr("khaz-tharn/datapack/khaz-tharn/pack.mcmeta", json.dumps({"pack": {"description": "Figures of Khaz Tharn", "min_format": [94, 0], "max_format": [94, 1]}}, indent=2) + "\n")
    z.write(HERE / "out" / "khaz-tharn-decor.mcfunction", "khaz-tharn/datapack/khaz-tharn/data/khaz_tharn/function/decor.mcfunction")
shutil.copy(HERE / "out" / "khaz-tharn.schem", OUT / "khaz-tharn.schem")
for name in ("khaz-tharn", "khaz-tharn-inside"):
    shutil.copy(HERE / "out" / f"{name}.bin", HERE.parents[1] / "site" / "maps" / f"{name}.bin")
