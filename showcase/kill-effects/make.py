"""Build the kill effects for vanilla Minecraft 1.21.11 out of all models site/models/kill_effect_*.bbmodel.

    python3 -B make.py [--out kill-effects.zip] [--only shark,gate] [--keep folder] [--no-shader]

The zip holds the resource pack, the data pack and the README. Names, sounds, particles and the number of each effect are
in effects.json. A model that is not listed there works too: it gets the next free number, its id as name and no sound.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_site import LICENSE_NOTE  # noqa: E402
from clip_pack import build, kill_films, short, tell, zipped  # noqa: E402
from names_kit import plain_pack  # noqa: E402

NS = "kill_effect"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=HERE / "kill-effects.zip")
    ap.add_argument("--only", help="ids, comma separated")
    ap.add_argument("--keep", type=Path, help="also write the two packs as folders, to read them")
    ap.add_argument("--no-shader", action="store_true", help="no core shader: use it when another pack brings its own item shader")
    a = ap.parse_args()
    effects = json.loads((HERE / "effects.json").read_text(encoding="utf-8"))
    models = sorted((ROOT / "site/models").glob("kill_effect_*.bbmodel"))
    if a.only: models = [m for m in models if short(m) in a.only.split(",")]
    missing = [e["id"] for e in effects if e["id"] not in {short(m) for m in models}]
    if missing: print("no model yet for:", ", ".join(missing))
    packs = build(kill_films(models, effects), NS, kill=True, shader=not a.no_shader)
    tell(packs.report)
    data, resources = plain_pack("clip", NS, packs.data, packs.resources)
    parts = {"kill-effects-resourcepack": resources, "kill-effects-datapack": data}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_bytes(zipped({**{f"{n}.zip": zipped(files) for n, files in parts.items()}, "README.md": (HERE / "README.md").read_bytes(), "LICENSE.txt": LICENSE_NOTE}))
    print(a.out, f"{a.out.stat().st_size // 1024} KB")
    if a.keep:
        for n, files in parts.items():
            for name, body in files.items():
                p = a.keep / n / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(body if isinstance(body, bytes) else body.encode() if isinstance(body, str) else json.dumps(body, ensure_ascii=False, indent=1).encode())


if __name__ == "__main__":
    main()
