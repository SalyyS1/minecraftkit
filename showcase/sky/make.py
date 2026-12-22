#!/usr/bin/env python3
"""Build the living sky of the showcase: python3 -B make.py [--out FILE.zip]

sky.json holds nine moods for the overworld, areas.json two areas for a world with a normal day. Change either and run again.
The big sky is written twice, with a Vietnamese and with an English menu; a server takes one of the two.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sky_art  # noqa: E402
import sky_kit as kit  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", type=Path, default=ROOT / "site" / "downloads" / "sky.zip")
a = ap.parse_args()

files = {"README.md": (HERE / "README.md").read_text("utf-8")}
for name in ("sky", "areas"):
    text = (HERE / f"{name}.json").read_text("utf-8")
    files[f"{name}.json"] = text
    for language in kit.LANGUAGES if name == "sky" else ("vi",):
        plan, data, pack = kit.build({**json.loads(text), "language": language})
        files[f"sky-datapack-{language}.zip" if name == "sky" else f"{plan.ns}-datapack.zip"] = kit.zipped(data)
        if name == "sky" and language == "en":
            files["sky-resourcepack.zip"] = kit.zipped(pack)
            files["preview.png"] = kit.png(sky_art.strips(plan.moods, plan.sun))
a.out.parent.mkdir(parents=True, exist_ok=True)
a.out.write_bytes(kit.zipped(files))
print(f"{a.out}: {a.out.stat().st_size / 1024:.0f} KB")
