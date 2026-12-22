#!/usr/bin/env python3
"""Wardrobe demo: python3 build.py [folder for both packs] [--zip]      --zip writes site/downloads/wardrobe.zip"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import core_shader_kit as csk
import wardrobe_kit


def main():
    args = [a for a in sys.argv[1:] if a != "--zip"]
    out = Path(args[0]) if args else HERE / "out"
    spec = json.loads((HERE / "wardrobe.json").read_text(encoding="utf-8"))
    wardrobe_kit.build(spec, out / "resourcepack", out / "datapack")
    print(out)
    if "--zip" in sys.argv:
        files = {f"wardrobe/{part}/{k}": v for part in ("resourcepack", "datapack") for k, v in csk._pack_files(out / part).items()}
        files["wardrobe/README.md"] = (HERE / "README.md").read_bytes()
        files["wardrobe/wardrobe.json"] = (HERE / "wardrobe.json").read_bytes()
        csk.write_zip(ROOT / "site/downloads/wardrobe.zip", files)


if __name__ == "__main__":
    main()
