#!/usr/bin/env python3
"""Build the download of the Moc pixel font: two resource packs, four font files for other programs, this README.

    python3 -B showcase/font/make.py --out site/downloads/moc-font.zip        needs Pillow, and fontTools for the .ttf files
"""
import argparse
import io
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
import pixel_font  # noqa: E402


def zipped(folder: Path) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for file in sorted(p for p in folder.rglob("*") if p.is_file()):
            z.writestr(zipfile.ZipInfo(file.relative_to(folder).as_posix(), (2026, 1, 1, 0, 0, 0)), file.read_bytes(), zipfile.ZIP_DEFLATED)
    return out.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = HERE.parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for name, about, replace in (("moc-everywhere", "Moc pixel font: chat, menus, signs", True), ("moc-extra", "Moc pixel font: moc:text, moc:bold, moc:display, moc:heavy", False)):
            pack = tmp / name
            pack.mkdir()
            (pack / "pack.mcmeta").write_text(json.dumps({"pack": {"description": about, "min_format": [75, 0], "max_format": 75}}, indent=1) + "\n", encoding="utf-8")
            for cut in pixel_font.CUTS:
                pixel_font.pack(pack, f"moc:{cut}", cut, replace and cut == "text")
            pixel_font.picture("Aấ", "display", "#F7C95C", "#28223A", zoom=2).resize((64, 64), 0).save(pack / "pack.png")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED) as z:
            def put(name, data):
                z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
            for name in ("moc-everywhere", "moc-extra"):
                put(f"{name}.zip", zipped(tmp / name))
            for cut in pixel_font.CUTS:
                put(f"fonts/moc-{cut}.ttf", pixel_font.ttf(tmp / f"{cut}.ttf", cut).read_bytes())
            put("README.md", (HERE / "README.md").read_bytes())
            put("LICENSE-ASSETS", (root / "LICENSE-ASSETS").read_bytes())
    print(args.out, args.out.stat().st_size // 1024, "KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
