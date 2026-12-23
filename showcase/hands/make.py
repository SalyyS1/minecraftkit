"""Build the River Guard arms and the crates for vanilla Minecraft 1.21.11: one resource pack, one data pack.

    python3 -B make.py [--out hands.zip] [--keep folder]

weapons.json and crates.json hold all numbers, names, prizes and chances. The models come from site/models/hands_*.bbmodel.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import crate_kit  # noqa: E402
import hands_kit  # noqa: E402
from build_site import LICENSE_NOTE  # noqa: E402
from clip_pack import zipped  # noqa: E402
from names_kit import plain_pack  # noqa: E402


def joined(*packs):
    """Two packs in one: the lists of the shared tags are put together, everything else has its own name."""
    out = {}
    for files in packs:
        for name, body in files.items():
            if name in out and "/tags/" in name: out[name] = {"values": out[name]["values"] + body["values"]}
            elif name in out and name != "pack.mcmeta": raise SystemExit(f"both packs hold {name}")
            else: out[name] = body
    out["pack.mcmeta"]["pack"]["description"] = "River Guard arms and crates"
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=HERE / "hands.zip")
    ap.add_argument("--keep", type=Path, help="also write the two packs as zip files into this folder")
    a = ap.parse_args()
    load = lambda n: json.loads((HERE / n).read_text(encoding="utf-8"))
    arms, crates = hands_kit.build(load("weapons.json"), HERE), crate_kit.build(load("crates.json"), HERE)
    print("\n".join(arms["report"] + crate_kit.table(load("crates.json"), HERE)))
    for kind, pack in (("hands", arms), ("crate", crates)): pack["data"], pack["resources"] = plain_pack(kind, kind, pack["data"], pack["resources"])
    packs = {f"hands-{word}.zip": zipped(joined(arms[key], crates[key])) for word, key in (("resourcepack", "resources"), ("datapack", "data"))}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_bytes(zipped({**packs, **{n: (HERE / n).read_bytes() for n in ("README.md", "weapons.json", "crates.json")}, "LICENSE.txt": LICENSE_NOTE}))
    print(a.out, f"{a.out.stat().st_size // 1024} KB")
    if a.keep:
        a.keep.mkdir(parents=True, exist_ok=True)
        for name, raw in packs.items(): (a.keep / name).write_bytes(raw)


if __name__ == "__main__":
    main()
