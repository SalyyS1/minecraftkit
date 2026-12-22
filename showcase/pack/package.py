"""Build, check and put the downloads in site/downloads (season pack, its source, the desert pirate example):  python3 package.py [client.jar]"""
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT, OUT = HERE.parents[1], HERE / "out"
DOWNLOADS = ROOT / "site" / "downloads"
SOURCES = ("README.md", "PACK-README.md", "PIRATE-README.md", "build.py", "art.py", "weapons.py", "items.py", "paintings.py", "gui.py", "catalog.py", "collection.py", "gallery.py", "data.py")
TOOLS = ("pack_kit.py", "pack_art.py", "pack_weapons.py", "pack_vfx.py", "pack_items.py", "pack_armour.py", "pack_check.py", "core_shader_kit.py")

EXAMPLE = "pack-example-desert-pirate.json"
subprocess.run([sys.executable, "-B", str(HERE / "build.py")], check=True)
subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "pack_kit.py"), "build", str(ROOT / "data" / EXAMPLE), str(OUT / "pirate")], check=True)
seasons, dunes = ([str(OUT / f"{name}-{n}.zip") for n in ("resources", "data")] for name in ("four-seasons", "pirate/dunes"))
for first, second in (seasons, seasons[::-1], dunes, dunes[::-1]):
    command = [sys.executable, "-B", str(ROOT / "scripts" / "pack_check.py"), first, "--with", second]
    subprocess.run(command + (["--vanilla", sys.argv[1]] if len(sys.argv) > 1 else []), check=True)
DOWNLOADS.mkdir(parents=True, exist_ok=True)
shutil.copy(OUT / "four-seasons-pack.zip", DOWNLOADS)
with zipfile.ZipFile(DOWNLOADS / "desert-pirate-pack.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for name, source in (("dunes-resources.zip", dunes[0]), ("dunes-data.zip", dunes[1]), ("README.md", HERE / "PIRATE-README.md"), ("desert-pirate.json", ROOT / "data" / EXAMPLE)):
        z.writestr(zipfile.ZipInfo(name, (2025, 12, 9, 0, 0, 0)), Path(source).read_bytes(), zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(DOWNLOADS / "four-seasons-pack-source.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    shaders = ROOT / "data" / "core-shader-kit"                        # what core_shader_kit.py composes from
    glsl = sorted(f.relative_to(shaders).as_posix() for f in shaders.rglob("*") if f.is_file())
    for folder, names, inside in ((HERE, SOURCES, ""), (ROOT / "scripts", TOOLS, "tools/"), (shaders, glsl, "data/core-shader-kit/"), (ROOT / "data", [EXAMPLE], "data/")):
        for name in names:
            z.writestr(zipfile.ZipInfo(f"four-seasons-pack-source/{inside}{name}", (2025, 12, 9, 0, 0, 0)), (folder / name).read_bytes(), zipfile.ZIP_DEFLATED)
shutil.rmtree(OUT)
