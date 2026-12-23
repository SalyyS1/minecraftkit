"""Builds the two example scenes and the download: a tour for new players and the entrance of a boss.

    python3 -B make.py [--out cutscene.zip]

The zip holds the ready packs, the JSON files to change, the skin, the README and the licence.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from build_site import LICENSE_NOTE  # noqa: E402
from cutscene_kit import build, tell, zipped  # noqa: E402
from names_kit import plain_pack  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=HERE / "cutscene.zip")
    a = ap.parse_args()
    files = {n: (HERE / n).read_bytes() for n in ("README.md", "tour.json", "boss.json", "mira.png")}
    files["LICENSE.txt"] = LICENSE_NOTE.encode()
    files["boss.json"] = files["boss.json"].replace(b"../../site/models/", b"")
    files["boss_beast.bbmodel"] = (HERE.parents[1] / "site/models/boss_beast.bbmodel").read_bytes()
    for name in ("tour", "boss"):
        packs = build(HERE / f"{name}.json")
        for r in packs.report: tell(r)
        files[f"{name}-datapack.zip"], files[f"{name}-resourcepack.zip"] = map(zipped, plain_pack("cutscene", packs.spec.ns, packs.data, packs.resources, {f"{packs.spec.ns}_m": "clip"}))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_bytes(zipped(files))
    print(a.out, f"{a.out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
