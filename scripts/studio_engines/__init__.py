"""Portable lazy loader for vendored OmniFactory pure-Python studio engines.

Resolves engine modules from ``OMNI_FACTORY_DIR`` when that environment variable
points to an existing directory; otherwise loads directly from this vendored
``scripts/studio_engines/`` package so MinecraftKit remains self-contained.
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import re
import sys
from pathlib import Path
from typing import Any

VENDORED_DIR = Path(__file__).resolve().parent

ENGINE_MODULES: tuple[str, ...] = (
    "omni_blockbench_studio",
    "omni_bb_renderer",
    "omni_corpus",
    "omni_pixelpack",
    "omni_archetypes_v6",
    "omni_marketplace_v66",
    "omni_hybrid_studio",
    "omni_style_schools",
    "omni_dragon_phoenix_v7",
    "omni_boss_organic_v7",
    "omni_nextgen_v74",
    "omni_feathered_masters_v77",
    "omni_centennial_masters_v79",
    "omni_skin_shader",
    "omni_anatomy_studio",
    "omni_anatomy_limbs_v92",
    "omni_anatomy_torsos_v93",
    "omni_anatomy_wings_v94",
    "omni_clean_humanoids_v95",
    "omni_clean_creatures_v95",
    "omni_material_sculptor_v12",
    "omni_bespoke_anim_v12",
    "omni_v12_exotic_icons_art",
    "omni_v12_exotic_portraits_dialog",
    "omni_v13_vanilla_scale_proofs",
    "omni_mcmodels_pixel_ui_v14",
    "omni_v14_kragan_tonal_and_subdiv",
    "omni_v14_smooth_creatures_6",
    "omni_pixelfx_engine",
    "omni_exotic_pixelfx_vfx",
    "omni_exotic_cinematic_ui",
    "omni_exotic_cinematic_3d",
    "omni_exotic_cinematic_2d",
    "omni_exotic_order_druid",
    "omni_exotic_order_mage",
    "omni_exotic_order_mystic",
    "omni_exotic_order_ranger",
    "omni_exotic_order_rogue",
    "omni_exotic_order_warrior",
    "omni_exotic_icon16_exotic_azure_resonance_vial_16",
    "omni_exotic_icon16_exotic_chronicle_save_scroll_16",
    "omni_exotic_icon16_exotic_crimson_vitality_flask_16",
    "omni_exotic_icon16_exotic_frontier_gate_horn_16",
    "omni_exotic_icon16_exotic_korrin_forged_ingot_16",
    "omni_exotic_icon16_exotic_orin_geode_prism_16",
    "omni_killeffects_scenes",
    "omni_weapon_polish",
    "omni_plugin_ecosystem",
    "omni_model_remaker",
    "omni_anim_craft",
    "omni_commercial_pack",
    "omni_sound_synth",
    "omni_model_judge",
    "omni_anim_engine",
    "omni_voxel_sculptor",
    "omni_sprite2d_fx",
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


# Import name -> pip package, for every third-party module the engines use.
PIP_PACKAGES: dict[str, str] = {
    "numpy": "numpy",
    "PIL": "pillow",
    "yaml": "pyyaml",
    "nbtlib": "nbtlib",
    "lz4": "lz4",
    "httpx": "httpx",
}


def _missing_packages(engine_file: Path) -> list[str]:
    """Return the pip packages that this engine, or an engine it imports, needs but cannot find."""
    needed: set[str] = set()
    seen: set[Path] = set()
    pending = [engine_file]
    while pending:
        path = pending.pop()
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        for name in re.findall(r"^(?:import|from) (\w+)", path.read_text(encoding="utf-8"), re.MULTILINE):
            if name in PIP_PACKAGES:
                needed.add(name)
            else:
                pending.append(path.with_name(f"{name}.py"))
    return [package for name, package in PIP_PACKAGES.items()
            if name in needed and importlib.util.find_spec(name) is None]


def load_engine(module_name: str) -> Any:
    """Import a studio engine on first use; name every missing pip package in one message."""
    engine_dir = str(resolve_engine_dir())
    if engine_dir not in sys.path:
        sys.path.insert(0, engine_dir)
    try:
        return importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        missing = (exc.name or str(exc)).split(".")[0]
        packages = _missing_packages(Path(engine_dir) / f"{module_name}.py") or [PIP_PACKAGES.get(missing, missing)]
        plural = "s" if len(packages) > 1 else ""
        raise RuntimeError(
            f"This tool needs the Python package{plural} {', '.join(packages)}, which the MCP server's Python "
            f"does not have. Install with: pip install {' '.join(packages)}"
        ) from exc
