"""The drawing toolkit lives in scripts/pack_art.py of MinecraftKit; the source download carries a copy in tools/."""
import sys
from pathlib import Path

for folder in (Path(__file__).resolve().parents[2] / "scripts", Path(__file__).resolve().parent / "tools"):
    if (folder / "pack_art.py").is_file():
        sys.path.insert(0, str(folder))
        break

from pack_art import FACE_LIGHT, GROUPS, RAMPS, Model, Sprite, material, rnd  # noqa: E402, F401

SEASONS = ("spring", "summer", "autumn", "winter")
MAIN = {"spring": "petal", "summer": "teal", "autumn": "autumn", "winter": "ice"}
SECOND = {"spring": "leaf", "summer": "sand", "autumn": "gold", "winter": "night"}
