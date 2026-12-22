"""Pack the ready-made themes of the dialog kit (data/dialog-examples) into one download: package_examples.py"""
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = """Dialog themes made from one JSON file each

station: a space station terminal (computer that talks, supplies, contracts, crew, ESC menu)
crypt:   a stone crypt with a skeleton keeper and a relic hunt

Minecraft Java 1.21.11. Install one theme:
1. Put NAME-datapack.zip into world/datapacks and restart the server
2. Give players NAME-resourcepack.zip (server.properties or your resource pack)
3. Open a page for a player:
   /execute as PLAYER run function station:ui/open {page:"hub"}
   /execute as PLAYER run function crypt:ui/open {page:"keeper"}
   The station also has a button in the ESC menu.
The pages show and store values; what a purchase or a contract does is up to your server.
Players without the resource pack get plain readable dialogs.

NAME.json is the whole source. Change it and build again with MinecraftKit:
python scripts/dialog_kit.py build NAME.json OUT --preview --zip NAME
"""


def main() -> None:
    target = ROOT / "site" / "downloads" / "dialog-themes.zip"
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
            def add(name, data):
                z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
            add("README.txt", README)
            for name in ("station", "crypt"):
                spec, out = ROOT / "data" / "dialog-examples" / f"{name}.json", Path(tmp) / name
                subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "dialog_kit.py"), "build", str(spec), str(out), "--zip", name], check=True, stdout=subprocess.DEVNULL)
                add(f"{name}/{name}.json", spec.read_bytes())
                for f in sorted(out.rglob(f"{name}-*.zip")):
                    add(f"{name}/{f.name}", f.read_bytes())
    print(target.name, target.stat().st_size)


if __name__ == "__main__":
    main()
