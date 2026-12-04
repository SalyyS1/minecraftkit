"""Portable lazy loader for vendored OmniFactory pure-Python studio engines.

Resolves engine modules from ``OMNI_FACTORY_DIR`` when that environment variable
points to an existing directory; otherwise loads directly from this vendored
``scripts/studio_engines/`` package so MinecraftKit remains self-contained.
"""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path
from typing import Any

VENDORED_DIR = Path(__file__).resolve().parent

ENGINE_MODULES: tuple[str, ...] = (
    "omni_blockbench_studio",
    "omni_bb_renderer",
    "omni_corpus",
    "omni_pixelpack",
    "omni_model_judge",
    "omni_anim_engine",
    "omni_voxel_sculptor",
    "omni_prompt_studio",
    "omni_bb_plugin_gen",
    "omni_devtest",
    "omni_server",
    "omni_publish",
    "omni_lint",
    "bbb_publisher",
)


def resolve_engine_dir() -> Path:
    """Return the active studio engine directory (env override or vendored)."""
    env_dir = os.environ.get("OMNI_FACTORY_DIR", "").strip()
    if env_dir:
        candidate = Path(env_dir).expanduser().resolve()
        if candidate.is_dir():
            return candidate
    return VENDORED_DIR


def load_engine(module_name: str) -> Any:
    """Lazily import a studio engine module with actionable missing-dependency errors."""
    engine_dir = str(resolve_engine_dir())
    if engine_dir not in sys.path:
        sys.path.insert(0, engine_dir)
    try:
        return importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        missing = exc.name or str(exc)
        pip_map = {
            "PIL": "pillow",
            "yaml": "pyyaml",
            "numpy": "numpy",
            "nbtlib": "nbtlib",
            "lz4": "lz4",
            "httpx": "httpx",
        }
        pkg = pip_map.get(missing.split(".")[0], missing)
        raise RuntimeError(
            f"Studio engine '{module_name}' requires optional Python dependency '{missing}'. "
            f"Install it with: pip install {pkg}"
        ) from exc
