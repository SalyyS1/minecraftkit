#!/usr/bin/env python3
"""Builds site/downloads/mythic-bosses.zip: the five bosses of showcase/bosses as a pack for MythicMobs and ModelEngine.

    python3 -B showcase/mythic/build.py [--keep FOLDER]      # --keep also writes the files to a folder, for a test server
"""
import argparse
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import mythic_kit as kit  # noqa: E402
import names_kit  # noqa: E402

BOSSES = ("tempest", "ancient", "modern", "beast", "yule")
PACK = "MCKitBosses"
BASE = f"plugins/MythicMobs/packs/{PACK}"
DAY = (2026, 1, 1, 0, 0, 0)            # a fixed date, so the same input gives the same zip


def bosses(lang) -> dict:
    marks, files = kit.Marks(), {}
    for name in BOSSES:
        data = json.loads((ROOT / f"showcase/bosses/data/boss_{name}.json").read_text(encoding="utf-8"))
        model = json.loads((ROOT / f"site/models/boss_{name}.bbmodel").read_text(encoding="utf-8"))
        files.update(kit.boss(data, model, lang, PACK, marks))
    files.update(marks.files(BASE))
    files[f"{BASE}/packinfo.yml"] = kit.pack_info("MCKit Bosses", "Five bosses with six skills each, a second form and marks on the ground")
    return names_kit.plain_mythic(files, PACK)


def everything() -> dict:
    files = bosses("en")
    for name, text in bosses("vi").items():                  # only what differs: names, titles, loot
        if files.get(name) != text:
            files[name.replace("plugins/MythicMobs/packs", "tieng-viet/plugins/MythicMobs/packs")] = text
    files["README.md"] = (HERE / "PACK-README.md").read_text(encoding="utf-8")
    files["HUONG-DAN.md"] = (HERE / "PACK-HUONG-DAN.md").read_text(encoding="utf-8")
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--keep", type=Path)
    a = parser.parse_args()
    files = everything()
    if a.keep:
        kit.write(files, a.keep)
        findings = kit.Checker([a.keep / "plugins"]).found
        print("\n".join(map(str, findings)) or "check: nothing to complain about")
    target = ROOT / "site/downloads/mythic-bosses.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, content in sorted(files.items()):
            info = zipfile.ZipInfo(f"mythic-bosses/{name}", DAY)
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, content)
    print(f"{target.relative_to(ROOT)}: {len(files)} files, {target.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
