#!/usr/bin/env python3
"""Wave v6.6a High-Demand Minecraft Marketplace 3D Content Families.

Provides four clean-room, zero-overlap/zero-zfight Blockbench and Minecraft 3D
marketplace showcase assets built on StudioAssembler, omni_bb_renderer,
omni_corpus, and omni_model_judge:
  1. celestial_runestone_portal  (Animated Boss-Arena Dungeon Portal & Waystone)
  2. clockwork_titan_boss        (Steampunk Clockwork Golem Boss)
  3. lunar_lotus_crop            (Multi-Stage 3D Fantasy Crop stage_0..3 + .bbmodel)
  4. aqua_slime_spirit_pet       (Chibi Elemental Ocean-Slime Companion Pet)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

import omni_anim_engine as anim_engine
import omni_bb_renderer as bb_renderer
import omni_blockbench_studio as obs
import omni_corpus as omni_corpus
import omni_model_judge as model_judge
import omni_pixelpack as pp


DEFAULT_STAGING_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v66_marketplace"
)

NAMESPACE = obs.NAMESPACE


# ---------------------------------------------------------------------------
# Wave v6.6a Material Palette & Custom Face Detail Painters
# ---------------------------------------------------------------------------

V66_MATERIAL_DEFS: Dict[str, Tuple[str, bool, bool, str, str, str]] = {
    # 1. Celestial Runestone Portal
    "portal_obsidian": ("#27223B", False, False, "metal_dark", "borderless", "stone_chisel"),
    "portal_slate": ("#424660", False, False, "stone_mineral", "borderless", "stone_chisel"),
    "portal_gold": ("#F5C344", True, False, "metal_bright", "borderless", "metal_brushed"),
    "portal_bronze": ("#C98E3E", True, False, "metal_bright", "borderless", "metal_brushed"),
    "celestial_azure": ("#38BDF8", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "celestial_indigo_glow": ("#6366F1", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "star_gold_glow": ("#FACC15", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    # 2. Clockwork Titan Boss
    "clockwork_brass": ("#D8A43E", True, False, "metal_bright", "borderless", "metal_brushed"),
    "clockwork_copper": ("#C86D3B", True, False, "metal_bright", "borderless", "metal_brushed"),
    "clockwork_iron": ("#3A4254", True, False, "metal_dark", "borderless", "metal_brushed"),
    "clockwork_steel": ("#748299", True, False, "metal_bright", "borderless", "metal_brushed"),
    "furnace_amber_glow": ("#FF9B26", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "furnace_core_glow": ("#FFE26A", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "steam_mist": ("#DCE6F2", False, False, "snow_fur", "borderless", "fur_tuft"),
    # 3. Lunar Lotus Crop
    "fertile_moss": ("#2F6642", False, False, "foliage_organic", "borderless", "foliage_leaf"),
    "lotus_pad_green": ("#3CA05A", False, False, "foliage_organic", "borderless", "foliage_leaf"),
    "lotus_pad_jade": ("#277D52", False, False, "foliage_organic", "borderless", "foliage_leaf"),
    "lotus_stalk_gold": ("#CFA13E", False, False, "wood_organic", "borderless", "wood_plank"),
    "lotus_sapphire": ("#3B82F6", False, False, "crystal_translucent", "borderless", "crystal_facet"),
    "lotus_sky_petal": ("#7DD3FC", False, False, "crystal_translucent", "borderless", "crystal_facet"),
    "lotus_pollen_glow": ("#FDE047", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "lunar_cyan_glow": ("#38BDF8", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    # 4. Aqua Slime Spirit Pet
    "aqua_shell": ("#38B6FF", False, False, "crystal_translucent", "borderless", "crystal_facet"),
    "aqua_deep": ("#1D7EC4", False, False, "cloth_vibrant", "borderless", "crystal_facet"),
    "seafoam_core_glow": ("#5EF2D6", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "slime_cheek_coral": ("#FF8FA3", False, False, "organic_skin", "borderless", "fur_tuft"),
    "coral_gem": ("#FF5E78", False, False, "crystal_translucent", "borderless", "crystal_facet"),
    "droplet_cyan_glow": ("#72E6FF", False, True, "emissive_vivid", "borderless", "crystal_facet"),
}


@dataclass(frozen=True)
class MarketplaceAssetSpec:
    asset_id: str
    family: str
    title: str
    action_clip: str
    action_label: str
    archetype: str
    has_bbmodel: bool = True
    has_mc_json: bool = False
    is_multi_stage: bool = False
    default_yaw: float = 34.0
    default_pitch: float = 16.0
    default_backdrop: str = "dark_slate"
    prompt_hints: str = ""


MARKETPLACE_V66_CATALOG: Dict[str, MarketplaceAssetSpec] = {
    "celestial_runestone_portal": MarketplaceAssetSpec(
        asset_id="celestial_runestone_portal",
        family="dungeon_portals",
        title="Celestial Runestone Portal",
        action_clip="portal_surge",
        action_label="portal_surge",
        archetype="furniture_chest",
        has_bbmodel=True,
        has_mc_json=True,
        is_multi_stage=False,
        default_yaw=28.0,
        default_pitch=14.0,
        default_backdrop="dark_slate",
        prompt_hints="celestial obsidian gold rune portal shrine altar astrolabe rings",
    ),
    "clockwork_titan_boss": MarketplaceAssetSpec(
        asset_id="clockwork_titan_boss",
        family="steampunk_bosses",
        title="Clockwork Titan Boss",
        action_clip="piston_overdrive",
        action_label="piston_overdrive",
        archetype="biped_boss",
        has_bbmodel=True,
        has_mc_json=False,
        is_multi_stage=False,
        default_yaw=34.0,
        default_pitch=14.0,
        default_backdrop="dark_slate",
        prompt_hints="steampunk clockwork brass copper golem titan boss gear furnace piston",
    ),
    "lunar_lotus_crop": MarketplaceAssetSpec(
        asset_id="lunar_lotus_crop",
        family="fantasy_crops",
        title="Lunar Lotus Crop",
        action_clip="attack",
        action_label="growth_cycle",
        archetype="crop_plant",
        has_bbmodel=True,
        has_mc_json=True,
        is_multi_stage=True,
        default_yaw=36.0,
        default_pitch=22.0,
        default_backdrop="dark_slate",
        prompt_hints="lunar crystal lotus fantasy crop sapphire gold flower blossom",
    ),
    "aqua_slime_spirit_pet": MarketplaceAssetSpec(
        asset_id="aqua_slime_spirit_pet",
        family="elemental_pets",
        title="Aqua Slime Spirit Pet",
        action_clip="slime_bounce",
        action_label="slime_bounce",
        archetype="aquatic_fish",
        has_bbmodel=True,
        has_mc_json=False,
        is_multi_stage=False,
        default_yaw=26.0,
        default_pitch=16.0,
        default_backdrop="dark_slate",
        prompt_hints="cute chibi ocean aqua slime spirit companion pet seafoam crown",
    ),
}


def paint_v66_detail(
    set_px: Callable[[int, int, Tuple[int, int, int], bool], None],
    face_name: str,
    fw: int,
    fh: int,
    detail: str,
    ramp: Sequence[Tuple[int, int, int]],
    accent_ramp: Sequence[Tuple[int, int, int]],
    gem_ramp: Sequence[Tuple[int, int, int]],
) -> None:
    """Paint specialized Wave v6.6a architectural, clockwork, botanical, and chibi eye details."""
    g_hi = gem_ramp[-1]
    g_mid = gem_ramp[max(0, len(gem_ramp) - 3)]
    a_hi = accent_ramp[min(6, len(accent_ramp) - 1)]
    a_mid = accent_ramp[min(4, len(accent_ramp) - 1)]
    dark = ramp[0]
    hi = ramp[-1]

    if detail == "portal_rune_obelisk":
        if face_name in ("north", "south", "east", "west") and fw >= 3 and fh >= 6:
            cx = fw // 2
            for ly in range(1, fh - 1):
                if ly % 3 == 1:
                    set_px(cx, ly, g_hi, True)
                    if fw >= 4 and cx - 1 >= 1:
                        set_px(cx - 1, ly, g_mid, True)
                elif ly % 3 == 2:
                    set_px(cx, ly, a_hi, False)
                    if fw >= 4 and cx + 1 < fw - 1:
                        set_px(cx + 1, ly, a_mid, False)
                else:
                    set_px(cx, ly, g_mid, True)
            set_px(cx, 1, a_hi, False)
            set_px(cx, fh - 2, a_hi, False)
    elif detail == "portal_plinth_rune":
        if face_name == "up" and fw >= 6 and fh >= 6:
            cx = fw // 2
            cy = fh // 2
            for dx in range(-2, 3):
                if 1 <= cx + dx < fw - 1:
                    set_px(cx + dx, 1, a_hi, False)
                    set_px(cx + dx, fh - 2, a_hi, False)
            for dy in range(-1, 2):
                if 1 <= cy + dy < fh - 1:
                    set_px(cx, cy + dy, g_hi, True)
            if cx - 1 >= 1:
                set_px(cx - 1, cy, g_mid, True)
            if cx + 1 < fw - 1:
                set_px(cx + 1, cy, g_mid, True)
        elif face_name in ("north", "south", "east", "west") and fw >= 4 and fh >= 2:
            for lx in range(1, fw - 1, 2):
                set_px(lx, fh // 2, a_hi, False)
    elif detail == "clockwork_visor":
        if face_name == "north" and fw >= 5 and fh >= 5:
            # Recessed dark-iron optical slit with glowing amber lenses and 1px white catchlights
            slit_y0 = max(1, fh // 2 - 1)
            slit_y1 = min(fh - 2, slit_y0 + 1)
            for ly in range(slit_y0, slit_y1 + 1):
                for lx in range(1, fw - 1):
                    set_px(lx, ly, (18, 22, 32), False)
            lx_eye = 1 if fw <= 6 else 2
            rx_eye = fw - 2 if fw <= 6 else fw - 3
            set_px(lx_eye, slit_y0, (255, 255, 255), False)
            set_px(rx_eye, slit_y0, (255, 255, 255), False)
            if lx_eye + 1 < fw - 1:
                set_px(lx_eye + 1, slit_y0, g_hi, True)
            if rx_eye - 1 >= 1:
                set_px(rx_eye - 1, slit_y0, g_hi, True)
            if slit_y1 != slit_y0:
                set_px(lx_eye, slit_y1, g_hi, True)
                set_px(rx_eye, slit_y1, g_hi, True)
                if lx_eye + 1 < fw - 1:
                    set_px(lx_eye + 1, slit_y1, g_mid, True)
                if rx_eye - 1 >= 1:
                    set_px(rx_eye - 1, slit_y1, g_mid, True)
            # Riveted brass brow highlight and lower ventilator grille
            for lx in range(1, fw - 1):
                set_px(lx, max(0, slit_y0 - 1), a_hi, False)
            if fh >= 6:
                grill_y = fh - 2
                for lx in range(1, fw - 1):
                    set_px(lx, grill_y, dark if lx % 2 == 1 else a_mid, False)
        elif face_name in ("east", "west") and fw >= 4 and fh >= 4:
            set_px(1, 1, a_hi, False)
            set_px(fw - 2, 1, a_hi, False)
            set_px(1, fh - 2, a_hi, False)
            set_px(fw - 2, fh - 2, a_hi, False)
    elif detail == "clockwork_rivet_plate":
        if fw >= 4 and fh >= 4:
            set_px(1, 1, a_hi, False)
            set_px(fw - 2, 1, a_hi, False)
            set_px(1, fh - 2, a_hi, False)
            set_px(fw - 2, fh - 2, a_hi, False)
            if fw >= 6 and fh >= 6:
                set_px(fw // 2, 1, hi, False)
                set_px(fw // 2, fh - 2, hi, False)
    elif detail == "clockwork_furnace_grate":
        if face_name == "north" and fw >= 4 and fh >= 4:
            for ly in range(1, fh - 1):
                for lx in range(1, fw - 1):
                    if lx % 2 == 0:
                        set_px(lx, ly, g_hi if ly == fh // 2 else g_mid, True)
                    else:
                        set_px(lx, ly, (28, 30, 40), False)
    elif detail == "lotus_petal_vein":
        if fw >= 2 and fh >= 3:
            cx = fw // 2
            for ly in range(1, fh - 1):
                set_px(cx, ly, g_mid if ly > 1 else g_hi, True)
            set_px(cx, 0, g_hi, True)
    elif detail == "aqua_slime_face":
        if face_name == "north" and fw >= 6 and fh >= 5:
            # Big expressive deep-navy chibi eyes with crisp 1px white specular catchlights
            navy_dark = (14, 24, 54)
            navy_mid = (24, 46, 98)
            cheek_col = (255, 146, 168)
            ey_top = max(1, fh // 2 - 1)
            ey_bot = min(fh - 2, ey_top + 1)
            lx0 = 1 if fw <= 7 else 2
            rx0 = fw - 3 if fw <= 7 else fw - 4
            # Left eye (2x2 deep navy + upper-left crisp 1px white catchlight + lower seafoam sheen)
            set_px(lx0, ey_top, (255, 255, 255), False)
            set_px(lx0 + 1, ey_top, navy_dark, False)
            set_px(lx0, ey_bot, navy_mid, False)
            set_px(lx0 + 1, ey_bot, g_hi, True)
            # Right eye (2x2 mirrored)
            set_px(rx0, ey_top, (255, 255, 255), False)
            set_px(rx0 + 1, ey_top, navy_dark, False)
            set_px(rx0, ey_bot, navy_mid, False)
            set_px(rx0 + 1, ey_bot, g_hi, True)
            # Cute rosy coral cheeks below outer eye corners
            cy = min(fh - 1, ey_bot + 1)
            if cy < fh:
                set_px(max(0, lx0 - 1), cy, cheek_col, False)
                set_px(min(fw - 1, rx0 + 2), cy, cheek_col, False)
            # Subtle happy mouth pixel in center
            if fw >= 7 and ey_bot < fh - 1:
                set_px(fw // 2, ey_bot, navy_mid, False)


class MarketplaceAssembler(obs.StudioAssembler):
    """StudioAssembler subclass with Wave v6.6a materials and custom detail painters."""

    def _build_studio_ramps(
        self,
    ) -> Tuple[
        Dict[str, List[Tuple[int, int, int]]],
        set[str],
        Dict[str, Tuple[str, str]],
    ]:
        ramps, emissive_set, surface_meta = super()._build_studio_ramps()
        for mat_name, (hex_col, metallic, emissive, surface_mode, border_mode, surface_grain) in V66_MATERIAL_DEFS.items():
            eff_hex = self.palette_override.get(mat_name, hex_col)
            ramp = self.engine.build_voxel_ramp_8(
                eff_hex,
                metallic=metallic,
                emissive=emissive,
                surface_mode=surface_mode,
            )
            if emissive:
                tuned: List[Tuple[int, int, int]] = []
                for idx, rgb in enumerate(ramp):
                    lv, cv, hv = pp.rgb_to_oklch(rgb)
                    if idx >= 5:
                        lv = min(lv, 0.84)
                        cv = max(cv, 0.135)
                    tuned.append(pp.clip_oklch_to_srgb(lv, cv, hv))
                ramp = tuned
                emissive_set.add(mat_name)
            ramps[mat_name] = ramp
            surface_meta[mat_name] = (border_mode, surface_grain)
        return ramps, emissive_set, surface_meta

    def _paint_studio_detail(
        self,
        atlas: np.ndarray,
        emissive_atlas: np.ndarray,
        uv: Tuple[int, int, int, int],
        face_name: str,
        ramp: List[Tuple[int, int, int]],
        accent_ramp: List[Tuple[int, int, int]],
        gem_ramp: List[Tuple[int, int, int]],
        detail: str,
        seed: int,
        force_emissive: bool,
        outline_col: Optional[Tuple[int, int, int]] = None,
        border_mode: str = "auto",
        surface_grain: str = "auto",
    ) -> None:
        v66_details = {
            "portal_rune_obelisk",
            "portal_plinth_rune",
            "clockwork_visor",
            "clockwork_rivet_plate",
            "clockwork_furnace_grate",
            "lotus_petal_vein",
            "aqua_slime_face",
        }
        base_detail = "plain" if detail in v66_details else detail
        super()._paint_studio_detail(
            atlas=atlas,
            emissive_atlas=emissive_atlas,
            uv=uv,
            face_name=face_name,
            ramp=ramp,
            accent_ramp=accent_ramp,
            gem_ramp=gem_ramp,
            detail=base_detail,
            seed=seed,
            force_emissive=force_emissive,
            outline_col=outline_col,
            border_mode=border_mode,
            surface_grain=surface_grain,
        )
        if detail not in v66_details:
            return
        u1, v1, u2, v2 = uv
        fw = u2 - u1
        fh = v2 - v1
        if fw <= 0 or fh <= 0:
            return

        def set_px(lx: int, ly: int, rgb: Tuple[int, int, int], glow: bool = False) -> None:
            if 0 <= lx < fw and 0 <= ly < fh:
                atlas[v1 + ly, u1 + lx, :3] = rgb
                atlas[v1 + ly, u1 + lx, 3] = 255
                if glow:
                    emissive_atlas[v1 + ly, u1 + lx, :3] = rgb
                    emissive_atlas[v1 + ly, u1 + lx, 3] = 255

        paint_v66_detail(set_px, face_name, fw, fh, detail, ramp, accent_ramp, gem_ramp)


def _xw(sgn: float, a: float, b: float) -> Tuple[float, float]:
    return (a, b) if sgn > 0 else (-b, -a)


def _hide_vfx_track(length: float) -> List[Tuple[str, float, Tuple[float, float, float], str]]:
    return [
        ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("scale", round(length * 0.5, 3), (0.0, 0.0, 0.0), "linear"),
        ("scale", round(length, 3), (0.0, 0.0, 0.0), "linear"),
    ]


# ---------------------------------------------------------------------------
# Asset 1: Celestial Runestone Portal (Animated Boss-Arena Dungeon Portal)
# ---------------------------------------------------------------------------


def build_celestial_runestone_portal(
    palette_override: Optional[Mapping[str, str]] = None,
) -> MarketplaceAssembler:
    """Build an animated obsidian-and-gold runestone boss portal with counter-rotating astrolabe rings."""
    asm = MarketplaceAssembler(
        "celestial_runestone_portal",
        accent_material="portal_gold",
        gem_material="celestial_azure",
        palette_override=palette_override,
        force_square_atlas=True,
        use_physics_anim=False,
    )

    # All coordinates centered around x=8, z=8 and strictly within vanilla [-16, 32]
    cx, cz = 8.0, 8.0
    asm.add_bone("root", [cx, 0.0, cz])

    # Stepped octagonal stone shrine plinth (bone name includes 'shrine' for clean archetype inference)
    asm.add_bone("shrine_plinth", [cx, 0.0, cz], parent="root")
    asm.add_cube(
        "shrine_plinth", "plinth_base_center", [-5.0, 0.0, 3.2], [21.0, 1.8, 12.8],
        material="portal_slate", detail="portal_plinth_rune",
    )
    asm.add_cube(
        "shrine_plinth", "plinth_oct_n", [-1.6, 0.0, 1.5], [17.6, 1.5, 3.12],
        material="portal_slate",
    )
    asm.add_cube(
        "shrine_plinth", "plinth_oct_s", [-1.6, 0.0, 12.88], [17.6, 1.5, 14.5],
        material="portal_slate",
    )
    asm.add_cube(
        "shrine_plinth", "plinth_step_lower", [-2.4, 1.86, 4.4], [18.4, 2.35, 11.6],
        material="portal_obsidian",
    )
    asm.add_cube(
        "shrine_plinth", "plinth_step_upper", [-2.2, 2.62, 4.6], [18.2, 3.35, 11.4],
        material="portal_obsidian", detail="portal_plinth_rune",
    )
    asm.add_inflate_trim(
        "shrine_plinth", "plinth_gold_collar", [-2.2, 2.62, 4.6], [18.2, 3.35, 11.4],
        inflate=0.18, material="portal_gold",
    )
    asm.add_cube(
        "shrine_plinth", "threshold_rune_inlay", [3.0, 3.60, 6.2], [13.0, 4.05, 9.8],
        material="celestial_azure", detail="magma_core",
    )

    # Twin carved dark-obsidian and royal-gold rune obelisk arches
    asm.add_bone("arch_frame", [cx, 3.60, cz], parent="shrine_plinth")
    for tag, sgn in (("l", -1.0), ("r", 1.0)):
        px = cx + sgn * 7.6
        # Stepped pillar plinth block with exact concentric gold collar
        asm.add_cube(
            "arch_frame", f"obelisk_base_{tag}",
            [px - 2.1, 3.82, cz - 2.1], [px + 2.1, 6.0, cz + 2.1],
            material="portal_slate",
        )
        asm.add_inflate_trim(
            "arch_frame", f"obelisk_base_collar_{tag}",
            [px - 2.1, 3.82, cz - 2.1], [px + 2.1, 6.0, cz + 2.1],
            inflate=0.18, material="portal_gold",
        )
        # Split carved obsidian rune shaft around mid-height royal-gold rune collar
        asm.add_cube(
            "arch_frame", f"obelisk_shaft_low_{tag}",
            [px - 1.75, 6.26, cz - 1.85], [px + 1.75, 11.15, cz + 1.85],
            material="portal_obsidian", detail="portal_rune_obelisk",
        )
        asm.add_cube(
            "arch_frame", f"obelisk_band_{tag}",
            [px - 1.92, 11.42, cz - 2.02], [px + 1.92, 12.95, cz + 2.02],
            material="portal_bronze",
        )
        asm.add_inflate_trim(
            "arch_frame", f"obelisk_band_trim_{tag}",
            [px - 1.92, 11.42, cz - 2.02], [px + 1.92, 12.95, cz + 2.02],
            inflate=0.18, material="portal_gold",
        )
        asm.add_cube(
            "arch_frame", f"obelisk_shaft_high_{tag}",
            [px - 1.75, 13.22, cz - 1.85], [px + 1.75, 18.25, cz + 1.85],
            material="portal_obsidian", detail="portal_rune_obelisk",
        )
        # Flared obelisk capital with concentric gold collar
        asm.add_cube(
            "arch_frame", f"obelisk_cap_{tag}",
            [px - 2.1, 18.54, cz - 2.1], [px + 2.1, 20.4, cz + 2.1],
            material="portal_slate",
        )
        asm.add_inflate_trim(
            "arch_frame", f"obelisk_cap_trim_{tag}",
            [px - 2.1, 18.54, cz - 2.1], [px + 2.1, 20.4, cz + 2.1],
            inflate=0.18, material="portal_gold",
        )
        # Angled arch haunch curving inward toward apex keystone (single-axis +-22.5 deg)
        hx0 = px - 1.25 if sgn > 0 else px - 1.35
        hx1 = px + 1.35 if sgn > 0 else px + 1.25
        asm.add_cube(
            "arch_frame", f"arch_haunch_{tag}",
            [hx0, 21.18, cz - 1.5], [hx1, 24.45, cz + 1.5],
            origin=[px, 21.18, cz], rotation=[0.0, 0.0, 22.5 * sgn],
            material="portal_obsidian", detail="portal_rune_obelisk",
        )
        # Outward sweeping rune horn spire (single-axis +-22.5 deg)
        sx_out = px + sgn * 2.95
        asm.add_cube(
            "arch_frame", f"arch_spire_{tag}",
            [sx_out - 0.62, 19.8, cz - 0.62], [sx_out + 0.62, 24.2, cz + 0.62],
            origin=[sx_out, 19.8, cz], rotation=[0.0, 0.0, -22.5 * sgn],
            material="portal_gold",
        )
        # Flanking plinth rune waystone brazier cleanly on outer plinth wing
        bx = cx + sgn * 11.45
        asm.add_cube(
            "arch_frame", f"brazier_post_{tag}",
            [bx - 0.85, 1.88, cz - 0.85], [bx + 0.85, 5.4, cz + 0.85],
            material="portal_obsidian",
        )
        asm.add_cube(
            "arch_frame", f"brazier_gem_{tag}",
            [bx - 0.62, 5.52, cz - 0.62], [bx + 0.62, 6.85, cz + 0.62],
            origin=[bx, 6.18, cz], rotation=[0.0, 45.0, 0.0],
            material="celestial_azure",
        )

    # Carved arch keystone lintel spanning top of pillars
    asm.add_cube(
        "arch_frame", "arch_lintel",
        [cx - 4.7, 22.55, cz - 1.9], [cx + 4.7, 24.85, cz + 1.9],
        material="portal_obsidian", detail="portal_plinth_rune",
    )
    asm.add_inflate_trim(
        "arch_frame", "arch_lintel_trim",
        [cx - 4.7, 22.55, cz - 1.9], [cx + 4.7, 24.85, cz + 1.9],
        inflate=0.18, material="portal_gold",
    )
    asm.add_cube(
        "arch_frame", "arch_keystone_crest",
        [cx - 1.4, 25.12, cz - 1.15], [cx + 1.4, 26.45, cz + 1.15],
        material="portal_gold",
    )

    # Portal center hub for concentric counter-rotating astrolabe rings & vortex veil
    # Rings and veil sit on clean staggered Z planes so they never intersect in rest or motion
    py_c = 13.3

    # Counter-rotating Outer Brass/Gold Astrolabe Rune Ring (ring_outer -> astrolabe_outer_band)
    asm.add_bone("ring_outer", [cx, py_c, cz], parent="root")
    asm.add_bone("astrolabe_outer_band", [cx, py_c, cz], parent="ring_outer")
    r_out = 5.15
    seg_len = 2.9
    seg_t = 0.84
    z_o0, z_o1 = cz - 0.42, cz + 0.42
    asm.add_cube("astrolabe_outer_band", "out_top", [cx - seg_len * 0.5, py_c + r_out - seg_t * 0.5, z_o0], [cx + seg_len * 0.5, py_c + r_out + seg_t * 0.5, z_o1], material="portal_gold")
    asm.add_cube("astrolabe_outer_band", "out_bot", [cx - seg_len * 0.5, py_c - r_out - seg_t * 0.5, z_o0], [cx + seg_len * 0.5, py_c - r_out + seg_t * 0.5, z_o1], material="portal_gold")
    asm.add_cube("astrolabe_outer_band", "out_l", [cx - r_out - seg_t * 0.5, py_c - seg_len * 0.5, z_o0], [cx - r_out + seg_t * 0.5, py_c + seg_len * 0.5, z_o1], material="portal_gold")
    asm.add_cube("astrolabe_outer_band", "out_r", [cx + r_out - seg_t * 0.5, py_c - seg_len * 0.5, z_o0], [cx + r_out + seg_t * 0.5, py_c + seg_len * 0.5, z_o1], material="portal_gold")
    diag_r = r_out * 0.7071
    diag_len = 2.65
    for dtag, sx_d, sy_d, ang in (("tl", -1.0, 1.0, 45.0), ("tr", 1.0, 1.0, -45.0), ("bl", -1.0, -1.0, -45.0), ("br", 1.0, -1.0, 45.0)):
        dcx = cx + sx_d * diag_r
        dcy = py_c + sy_d * diag_r
        asm.add_cube(
            "astrolabe_outer_band", f"out_diag_{dtag}",
            [dcx - diag_len * 0.5, dcy - 0.38, z_o0 + 0.04],
            [dcx + diag_len * 0.5, dcy + 0.38, z_o1 - 0.04],
            origin=[dcx, dcy, cz], rotation=[0.0, 0.0, ang],
            material="portal_bronze",
        )

    # Counter-rotating Inner Star-Gold Astrolabe Ring (staggered forward in Z: cz+0.55..cz+1.35)
    asm.add_bone("ring_inner", [cx, py_c, cz + 0.95], parent="root")
    asm.add_bone("astrolabe_inner_band", [cx, py_c, cz + 0.95], parent="ring_inner")
    r_in = 3.55
    in_len = 2.0
    in_t = 0.76
    z_i0, z_i1 = cz + 0.57, cz + 1.33
    asm.add_cube("astrolabe_inner_band", "in_top", [cx - in_len * 0.5, py_c + r_in - in_t * 0.5, z_i0], [cx + in_len * 0.5, py_c + r_in + in_t * 0.5, z_i1], material="star_gold_glow")
    asm.add_cube("astrolabe_inner_band", "in_bot", [cx - in_len * 0.5, py_c - r_in - in_t * 0.5, z_i0], [cx + in_len * 0.5, py_c - r_in + in_t * 0.5, z_i1], material="star_gold_glow")
    asm.add_cube("astrolabe_inner_band", "in_l", [cx - r_in - in_t * 0.5, py_c - in_len * 0.5, z_i0], [cx - r_in + in_t * 0.5, py_c + in_len * 0.5, z_i1], material="star_gold_glow")
    asm.add_cube("astrolabe_inner_band", "in_r", [cx + r_in - in_t * 0.5, py_c - in_len * 0.5, z_i0], [cx + r_in + in_t * 0.5, py_c + in_len * 0.5, z_i1], material="star_gold_glow")
    diag_ri = r_in * 0.7071
    diag_ilen = 1.72
    for dtag, sx_d, sy_d, ang in (("tl", -1.0, 1.0, 45.0), ("tr", 1.0, 1.0, -45.0), ("bl", -1.0, -1.0, -45.0), ("br", 1.0, -1.0, 45.0)):
        dcx = cx + sx_d * diag_ri
        dcy = py_c + sy_d * diag_ri
        asm.add_cube(
            "astrolabe_inner_band", f"in_diag_{dtag}",
            [dcx - diag_ilen * 0.5, dcy - 0.36, z_i0 + 0.04],
            [dcx + diag_ilen * 0.5, dcy + 0.36, z_i1 - 0.04],
            origin=[dcx, dcy, cz + 0.95], rotation=[0.0, 0.0, ang],
            material="portal_gold",
        )

    # Shimmering multi-plane alpha-cutout celestial azure vortex veil (staggered behind outer ring)
    asm.add_bone("portal_veil", [cx, py_c, cz - 0.70], parent="root")
    asm.add_cutout_plane(
        "portal_veil", "veil_outer_indigo",
        [cx - 4.75, py_c - 4.75, cz - 0.90], [cx + 4.75, py_c + 4.75, cz - 0.90],
        plane_axis="z", profile="solar_halo_arc", material="celestial_indigo_glow",
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "portal_veil", "veil_mid_azure",
        [cx - 4.15, py_c - 4.15, cz - 0.72], [cx + 4.15, py_c + 4.15, cz - 0.72],
        plane_axis="z", profile="solar_halo_arc", material="celestial_azure",
        flip_u=True, emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "portal_veil", "veil_core_star",
        [cx - 2.55, py_c - 2.55, cz - 0.54], [cx + 2.55, py_c + 2.55, cz - 0.54],
        plane_axis="z", profile="vortex_flame_plume", material="star_gold_glow",
        emissive_tip=True, thickness=0.05,
    )

    # Floating apex crystal capstone + phase-lagged hovering glyph shards (parented under root)
    asm.add_bone("apex_capstone", [cx, 28.9, cz], parent="root")
    asm.add_cube(
        "apex_capstone", "capstone_crystal",
        [cx - 1.25, 27.65, cz - 1.25], [cx + 1.25, 30.15, cz + 1.25],
        origin=[cx, 28.9, cz], rotation=[0.0, 0.0, 45.0],
        material="celestial_azure", detail="magma_core",
    )
    asm.add_cube(
        "apex_capstone", "capstone_tip_top",
        [cx - 0.58, 30.98, cz - 0.58], [cx + 0.58, 31.95, cz + 0.58],
        material="star_gold_glow",
    )
    asm.add_inflate_trim(
        "apex_capstone", "capstone_filigree",
        [cx - 1.25, 27.65, cz - 1.25], [cx + 1.25, 30.15, cz + 1.25],
        inflate=0.16, origin=[cx, 28.9, cz], rotation=[0.0, 0.0, 45.0],
        material="portal_gold",
    )

    for gtag, sgn in (("l", -1.0), ("r", 1.0)):
        gx = cx + sgn * 4.4
        gy = 28.4
        gbone = f"hover_glyph_{gtag}"
        asm.add_bone(gbone, [gx, gy, cz], parent="root")
        asm.add_cube(
            gbone, f"glyph_tablet_{gtag}",
            [gx - 0.82, gy - 1.4, cz - 0.52], [gx + 0.82, gy + 1.4, cz + 0.52],
            origin=[gx, gy, cz], rotation=[0.0, 0.0, -22.5 * sgn],
            material="portal_gold",
        )
        asm.add_cube(
            gbone, f"glyph_gem_{gtag}",
            [gx - 0.52, gy - 0.55, cz - 1.32], [gx + 0.52, gy + 0.55, cz - 0.60],
            material="celestial_azure",
        )

    # Surge Combat/Action VFX (strictly scale=[0,0,0] in idle; cleanly in front of archway on Z)
    asm.add_bone("vfx_portal_surge", [cx, py_c, cz - 2.55], parent="root")
    for s_idx, rot_z in enumerate((0.0, 45.0)):
        z_vfx = cz - 2.48 - s_idx * 0.20
        asm.add_cutout_plane(
            "vfx_portal_surge", f"surge_burst_{s_idx}",
            [cx - 5.6, py_c - 5.6, z_vfx],
            [cx + 5.6, py_c + 5.6, z_vfx],
            plane_axis="z", profile="slash_crescent_ribbon", material="celestial_azure",
            origin=[cx, py_c, z_vfx], rotation=[0.0, 0.0, rot_z],
            emissive_tip=True, thickness=0.05,
        )

    # Animations: idle (expressive smooth harmonic ease-in/out counter-rotation + capstone bob)
    idle_tracks = {
        "ring_outer": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.5, (0.0, 0.0, 42.0), "catmullrom"),
            ("rotation", 1.1, (0.0, 0.0, 172.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 312.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 360.0), "catmullrom"),
        ],
        "ring_inner": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (0.0, 0.0, -58.0), "catmullrom"),
            ("rotation", 1.2, (0.0, 0.0, -196.0), "catmullrom"),
            ("rotation", 1.85, (0.0, 0.0, -328.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, -360.0), "catmullrom"),
        ],
        "portal_veil": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (0.0, 0.0, 18.0), "catmullrom"),
            ("rotation", 1.25, (0.0, 0.0, 26.0), "catmullrom"),
            ("rotation", 1.85, (0.0, 0.0, 8.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("scale", 0.0, (0.96, 0.96, 1.0), "catmullrom"),
            ("scale", 0.7, (1.06, 1.06, 1.0), "catmullrom"),
            ("scale", 1.35, (0.94, 0.94, 1.0), "catmullrom"),
            ("scale", 1.9, (1.03, 1.03, 1.0), "catmullrom"),
            ("scale", 2.4, (0.96, 0.96, 1.0), "catmullrom"),
        ],
        "apex_capstone": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.55, (0.0, 1.10, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, 0.25, 0.0), "catmullrom"),
            ("position", 1.8, (0.0, 0.90, 0.0), "catmullrom"),
            ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (0.0, 52.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (0.0, 188.0, 0.0), "catmullrom"),
            ("rotation", 1.85, (0.0, 315.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 360.0, 0.0), "catmullrom"),
        ],
        "hover_glyph_l": [
            ("position", 0.0, (0.0, -0.35, 0.0), "catmullrom"),
            ("position", 0.75, (0.0, 0.95, 0.0), "catmullrom"),
            ("position", 1.45, (0.0, -0.65, 0.0), "catmullrom"),
            ("position", 2.0, (0.0, 0.45, 0.0), "catmullrom"),
            ("position", 2.4, (0.0, -0.35, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, -6.0), "catmullrom"),
            ("rotation", 0.8, (0.0, 0.0, 10.0), "catmullrom"),
            ("rotation", 1.5, (0.0, 0.0, -9.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, -6.0), "catmullrom"),
        ],
        "hover_glyph_r": [
            ("position", 0.0, (0.0, 0.45, 0.0), "catmullrom"),
            ("position", 0.85, (0.0, -0.75, 0.0), "catmullrom"),
            ("position", 1.65, (0.0, 0.95, 0.0), "catmullrom"),
            ("position", 2.1, (0.0, -0.15, 0.0), "catmullrom"),
            ("position", 2.4, (0.0, 0.45, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 6.0), "catmullrom"),
            ("rotation", 0.9, (0.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 1.7, (0.0, 0.0, 9.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 6.0), "catmullrom"),
        ],
        "vfx_portal_surge": _hide_vfx_track(2.4),
    }

    surge_tracks = {
        "ring_outer": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (0.0, 0.0, -32.0), "catmullrom"),
            ("rotation", 0.78, (0.0, 0.0, 310.0), "catmullrom"),
            ("rotation", 1.25, (0.0, 0.0, 635.0), "catmullrom"),
            ("rotation", 1.68, (0.0, 0.0, 705.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 720.0), "catmullrom"),
        ],
        "ring_inner": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (0.0, 0.0, 44.0), "catmullrom"),
            ("rotation", 0.78, (0.0, 0.0, -480.0), "catmullrom"),
            ("rotation", 1.25, (0.0, 0.0, -960.0), "catmullrom"),
            ("rotation", 1.68, (0.0, 0.0, -1055.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, -1080.0), "catmullrom"),
        ],
        "portal_veil": [
            ("scale", 0.0, (0.95, 0.95, 1.0), "catmullrom"),
            ("scale", 0.35, (0.76, 0.76, 1.0), "catmullrom"),
            ("scale", 0.78, (1.28, 1.28, 1.0), "catmullrom"),
            ("scale", 1.32, (1.14, 1.14, 1.0), "catmullrom"),
            ("scale", 1.72, (0.98, 0.98, 1.0), "catmullrom"),
            ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.4, (0.0, 0.0, -18.0), "catmullrom"),
            ("rotation", 0.95, (0.0, 0.0, 210.0), "catmullrom"),
            ("rotation", 1.55, (0.0, 0.0, 338.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 360.0), "catmullrom"),
        ],
        "apex_capstone": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.35, (0.0, -0.65, 0.0), "catmullrom"),
            ("position", 0.82, (0.0, 3.4, 0.0), "catmullrom"),
            ("position", 1.38, (0.0, 2.3, 0.0), "catmullrom"),
            ("position", 1.75, (0.0, 0.4, 0.0), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.4, (0.0, -24.0, 0.0), "catmullrom"),
            ("rotation", 0.95, (0.0, 420.0, 0.0), "catmullrom"),
            ("rotation", 1.55, (0.0, 680.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 720.0, 0.0), "catmullrom"),
        ],
        "hover_glyph_l": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.45, (-0.35, -0.45, 0.0), "catmullrom"),
            ("position", 0.98, (-2.1, 2.4, 0.0), "catmullrom"),
            ("position", 1.52, (-0.9, 1.1, 0.0), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "hover_glyph_r": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.45, (0.35, -0.45, 0.0), "catmullrom"),
            ("position", 0.98, (2.1, 2.4, 0.0), "catmullrom"),
            ("position", 1.52, (0.9, 1.1, 0.0), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_portal_surge": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.42, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.68, (1.22, 1.22, 1.0), "catmullrom"),
            ("scale", 1.15, (1.38, 1.38, 1.0), "catmullrom"),
            ("scale", 1.52, (0.45, 0.45, 1.0), "catmullrom"),
            ("scale", 1.72, (0.0, 0.0, 0.0), "linear"),
            ("scale", 2.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 0.42, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.98, (0.0, 0.0, 125.0), "catmullrom"),
            ("rotation", 1.52, (0.0, 0.0, 210.0), "catmullrom"),
        ],
    }

    asm.add_animation("idle", "loop", 2.4, idle_tracks)
    asm.add_animation("portal_surge", "once", 2.0, surge_tracks)
    asm.add_animation("attack", "once", 2.0, surge_tracks)
    return asm


# ---------------------------------------------------------------------------
# Asset 2: Clockwork Titan Boss (Steampunk Clockwork Golem Boss)
# ---------------------------------------------------------------------------


def build_clockwork_titan_boss(
    palette_override: Optional[Mapping[str, str]] = None,
) -> MarketplaceAssembler:
    """Build a towering steampunk brass/copper/iron clockwork golem boss with rotating gear furnace."""
    asm = MarketplaceAssembler(
        "clockwork_titan_boss",
        accent_material="clockwork_brass",
        gem_material="furnace_amber_glow",
        palette_override=palette_override,
        use_physics_anim=False,
    )

    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-16.0, 0.0, -16.0], [16.0, 38.0, 16.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 21.0, 0.0], parent="root")

    # Pelvis chassis (y=13.2..16.8, split cleanly so brass belt is exact concentric inflate)
    asm.add_bone("pelvis", [0.0, 14.8, 0.0], parent="root")
    asm.add_cube(
        "pelvis", "pelvis_core", [-5.2, 13.2, -3.5], [5.2, 15.1, 3.5],
        material="clockwork_iron", detail="clockwork_rivet_plate",
    )
    asm.add_cube(
        "pelvis", "pelvis_belt_base", [-5.4, 15.38, -3.6], [5.4, 16.65, 3.6],
        material="clockwork_iron",
    )
    asm.add_inflate_trim(
        "pelvis", "pelvis_brass_belt", [-5.4, 15.38, -3.6], [5.4, 16.65, 3.6],
        inflate=0.22, material="clockwork_brass",
    )
    asm.add_cube(
        "pelvis", "belt_buckle", [-1.6, 14.8, -4.62], [1.6, 16.9, -3.92],
        material="clockwork_copper",
    )

    # Secondary hanging copper front tasset plate (socketed to pelvis)
    asm.add_bone("tasset_front", [0.0, 14.0, -3.6], parent="pelvis", rotation=[-8.0, 0.0, 0.0])
    asm.add_cube(
        "tasset_front", "tasset_plate", [-2.4, 9.6, -4.1], [2.4, 14.4, -3.15],
        material="clockwork_copper", detail="clockwork_rivet_plate",
    )

    # 2-segment heavy articulated piston legs (thigh -> shin -> foot, grounded cleanly at y=0.0)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        hx = 3.8 * sgn
        thigh_b = f"leg_{tag}_thigh"
        shin_b = f"leg_{tag}_shin"
        foot_b = f"leg_{tag}_foot"

        asm.add_bone(thigh_b, [hx, 13.8, 0.0], parent="pelvis", rotation=[-6.0, 6.0 * sgn, 4.0 * sgn])
        tx0, tx1 = _xw(sgn, 1.8, 5.8)
        asm.add_cube(
            thigh_b, f"thigh_main_{tag}", [tx0, 9.85, -2.1], [tx1, 14.2, 2.1],
            material="clockwork_iron", detail="clockwork_rivet_plate",
        )
        asm.add_cube(
            thigh_b, f"knee_base_{tag}", [tx0 + 0.1, 7.6, -2.0], [tx1 - 0.1, 9.52, 2.0],
            material="clockwork_iron",
        )
        asm.add_inflate_trim(
            thigh_b, f"knee_cuff_{tag}", [tx0 + 0.1, 7.6, -2.0], [tx1 - 0.1, 9.52, 2.0],
            inflate=0.22, material="clockwork_copper",
        )
        # External bright steel hydraulic piston rod cleanly clear of knee cuff
        px0, px1 = _xw(sgn, 6.08, 6.95)
        asm.add_cube(
            thigh_b, f"thigh_piston_{tag}", [px0, 9.2, -0.6], [px1, 13.8, 0.6],
            material="clockwork_steel",
        )

        asm.add_bone(shin_b, [hx, 7.8, 0.0], parent=thigh_b, rotation=[8.0, 0.0, -3.0 * sgn])
        sx0, sx1 = _xw(sgn, 2.0, 5.6)
        asm.add_cube(
            shin_b, f"shin_main_{tag}", [sx0, 2.4, -1.95], [sx1, 8.3, 1.95],
            material="clockwork_brass", detail="clockwork_rivet_plate",
        )
        asm.add_cube(
            shin_b, f"shin_greave_{tag}", [sx0 + 0.3, 3.0, -3.15], [sx1 - 0.3, 7.7, -2.42],
            origin=[hx, 5.4, -2.75], rotation=[-8.0, 0.0, 0.0],
            material="clockwork_copper",
        )

        asm.add_bone(foot_b, [hx, 2.6, 0.0], parent=shin_b, rotation=[-2.0, 4.0 * sgn, -1.0 * sgn])
        fx0, fx1 = _xw(sgn, 1.5, 6.2)
        asm.add_cube(
            foot_b, f"foot_boot_{tag}", [fx0, 0.0, -3.4], [fx1, 2.9, 2.6],
            material="clockwork_iron", detail="clockwork_rivet_plate",
        )
        asm.add_cube(
            foot_b, f"foot_toecap_{tag}", [fx0 + 0.35, 0.2, -4.3], [fx1 - 0.35, 2.1, -3.46],
            material="clockwork_brass",
        )

    # Towering Boiler Torso with Recessed Chest Furnace (socketed into pelvis)
    asm.add_bone("torso", [0.0, 16.5, 0.0], parent="pelvis", rotation=[4.0, 0.0, 0.0])
    # Lower boiler abdomen (tucked cleanly into pelvis_belt_base)
    asm.add_cube(
        "torso", "torso_abdomen", [-4.8, 16.2, -3.1], [4.8, 19.2, 3.1],
        material="clockwork_iron", detail="clockwork_rivet_plate",
    )
    # Recessed chest furnace housing (rear backplate + left/right boiler walls + top collar)
    asm.add_cube(
        "torso", "furnace_back_chassis", [-7.2, 19.26, -1.15], [7.2, 29.4, 4.6],
        material="clockwork_iron", detail="clockwork_rivet_plate",
    )
    asm.add_cube(
        "torso", "furnace_glow_plate", [-4.15, 20.1, -1.95], [4.15, 27.55, -1.24],
        material="furnace_core_glow", detail="clockwork_furnace_grate",
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        wx0, wx1 = _xw(sgn, 4.5, 7.6)
        asm.add_cube(
            "torso", f"chest_wall_low_{tag}", [wx0, 19.26, -5.2], [wx1, 21.1, -1.48],
            material="clockwork_brass",
        )
        asm.add_cube(
            "torso", f"chest_wall_{tag}", [wx0, 21.4, -5.2], [wx1, 27.3, -1.48],
            material="clockwork_brass", detail="clockwork_rivet_plate",
        )
        asm.add_inflate_trim(
            "torso", f"chest_strap_{tag}", [wx0, 21.4, -5.2], [wx1, 27.3, -1.48],
            inflate=0.20, material="clockwork_copper",
        )
    asm.add_cube(
        "torso", "chest_top_arch", [-7.5, 27.62, -5.25], [7.5, 29.45, -1.24],
        material="clockwork_copper", detail="clockwork_rivet_plate",
    )
    asm.add_cube(
        "torso", "chest_bottom_sill", [-4.3, 19.26, -5.1], [4.3, 20.02, -2.02],
        material="clockwork_brass",
    )
    # Rear boiler pressure dome with concentric brass pressure band
    asm.add_cube(
        "torso", "rear_boiler_drum", [-4.7, 20.4, 4.92], [4.7, 28.0, 7.8],
        material="clockwork_copper", detail="clockwork_rivet_plate",
    )
    asm.add_inflate_trim(
        "torso", "rear_boiler_band", [-4.7, 20.4, 4.92], [4.7, 28.0, 7.8],
        inflate=0.22, material="clockwork_brass",
    )

    # Interlocking Rotating Brass Gear Core mounted on axles socketed into furnace_glow_plate!
    g1x, g1y, g1z = 1.25, 24.1, -3.55
    asm.add_bone("gear_main", [g1x, g1y, g1z], parent="torso")
    asm.add_cube(
        "gear_main", "gear_main_hub", [g1x - 1.0, g1y - 1.0, g1z - 0.55], [g1x + 1.0, g1y + 1.0, -1.75],
        material="clockwork_steel",
    )
    for t_idx in range(8):
        ang = t_idx * 45.0
        rad = math.radians(ang)
        tx = g1x + math.cos(rad) * 1.95
        ty = g1y + math.sin(rad) * 1.95
        asm.add_cube(
            "gear_main", f"gear_main_tooth_{t_idx}",
            [tx - 0.50, ty - 0.40, g1z - 0.34], [tx + 0.50, ty + 0.40, g1z + 0.34],
            origin=[tx, ty, g1z], rotation=[0.0, 0.0, ang],
            material="clockwork_brass",
        )

    g2x, g2y, g2z = -2.2, 22.1, -4.35
    asm.add_bone("gear_sub", [g2x, g2y, g2z], parent="torso")
    asm.add_cube(
        "gear_sub", "gear_sub_hub", [g2x - 0.72, g2y - 0.72, g2z - 0.42], [g2x + 0.72, g2y + 0.72, -1.75],
        material="furnace_amber_glow",
    )
    for t_idx in range(6):
        ang = t_idx * 60.0
        rad = math.radians(ang)
        tx = g2x + math.cos(rad) * 1.38
        ty = g2y + math.sin(rad) * 1.38
        asm.add_cube(
            "gear_sub", f"gear_sub_tooth_{t_idx}",
            [tx - 0.38, ty - 0.32, g2z - 0.26], [tx + 0.38, ty + 0.32, g2z + 0.26],
            origin=[tx, ty, g2z], rotation=[0.0, 0.0, ang],
            material="clockwork_copper",
        )

    # Twin back brass smokestacks with alpha-cutout rising steam/ember plumes
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        st_b = f"smokestack_{tag}"
        pl_b = f"stack_plume_{tag}"
        sx = 4.2 * sgn
        asm.add_bone(st_b, [sx, 27.6, 5.2], parent="torso", rotation=[-14.0, 0.0, -12.0 * sgn])
        stx0, stx1 = _xw(sgn, 3.1, 5.3)
        asm.add_cube(
            st_b, f"stack_pipe_{tag}", [stx0, 26.8, 4.1], [stx1, 33.4, 6.3],
            material="clockwork_brass", detail="clockwork_rivet_plate",
        )
        asm.add_cube(
            st_b, f"stack_cap_base_{tag}", [stx0, 33.75, 4.1], [stx1, 35.3, 6.3],
            material="clockwork_brass",
        )
        asm.add_inflate_trim(
            st_b, f"stack_cap_{tag}", [stx0, 33.75, 4.1], [stx1, 35.3, 6.3],
            inflate=0.22, material="clockwork_copper",
        )
        asm.add_cube(
            st_b, f"stack_ember_{tag}", [stx0 + 0.35, 35.62, 4.45], [stx1 - 0.35, 36.02, 5.95],
            material="furnace_amber_glow",
        )
        asm.add_bone(pl_b, [sx, 36.0, 5.2], parent=st_b)
        # Dual parallel staggered alpha-cutout steam planes (zero self-intersection!)
        asm.add_cutout_plane(
            pl_b, f"plume_a_{tag}", [sx - 1.8, 36.08, 4.95], [sx + 1.8, 42.0, 4.95],
            plane_axis="z", profile="vortex_flame_plume", material="steam_mist",
            emissive_tip=True, thickness=0.05,
        )
        asm.add_cutout_plane(
            pl_b, f"plume_b_{tag}", [sx - 1.5, 36.2, 5.45], [sx + 1.5, 41.6, 5.45],
            plane_axis="z", profile="vortex_flame_plume", material="steam_mist",
            flip_u=True, emissive_tip=True, thickness=0.05,
        )

    # Socketed neck piston & Expressive Brass Visor Head (>= 7 sculpted head parts!)
    asm.add_bone("neck_piston", [0.0, 29.0, -0.5], parent="torso")
    asm.add_cube(
        "neck_piston", "neck_column", [-2.2, 28.4, -2.5], [2.2, 30.8, 1.5],
        material="clockwork_steel",
    )

    asm.add_bone("h_head", [0.0, 30.5, -0.6], parent="neck_piston", rotation=[-4.0, 0.0, 0.0])
    asm.add_cube(
        "h_head", "head_cranium", [-3.3, 30.3, -4.0], [3.3, 36.2, 2.6],
        material="clockwork_brass", detail="clockwork_visor",
    )
    asm.add_cube(
        "h_head", "head_brow_hood", [-3.6, 34.4, -5.25], [3.6, 36.1, -4.25],
        origin=[0.0, 35.2, -4.75], rotation=[12.0, 0.0, 0.0],
        material="clockwork_copper",
    )
    asm.add_cube(
        "h_head", "head_crown_crest", [-0.85, 36.52, -3.4], [0.85, 38.45, 2.0],
        material="clockwork_copper",
    )
    asm.add_inflate_trim(
        "h_head", "head_crest_trim", [-0.85, 36.52, -3.4], [0.85, 38.45, 2.0],
        inflate=0.18, material="clockwork_brass",
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ex0, ex1 = _xw(sgn, 0.85, 2.45)
        asm.add_cube(
            "h_head", f"optical_lens_{tag}", [ex0, 32.3, -4.58], [ex1, 33.7, -4.08],
            material="furnace_amber_glow",
        )
        dx0, dx1 = _xw(sgn, 3.36, 4.35)
        asm.add_cube(
            "h_head", f"ear_dial_{tag}", [dx0, 32.0, -1.7], [dx1, 34.4, 0.7],
            origin=[3.85 * sgn, 33.2, -0.5], rotation=[22.5, 0.0, 0.0],
            material="clockwork_copper",
        )
    asm.add_bone("jaw", [0.0, 30.6, -2.8], parent="h_head")
    asm.add_cube(
        "jaw", "jaw_vent_grille", [-2.4, 30.05, -4.72], [2.4, 31.45, -3.2],
        material="clockwork_iron", detail="clockwork_furnace_grate",
    )

    # 2-Segment Articulated Piston Arms & Heavy Riveted Gauntlets (broad heroic stance!)
    # Dedicated torso-mounted pauldron bones flare cleanly during overhead slam without flipping!
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        pld_b = f"pauldron_{tag}"
        up_b = f"arm_{tag}_upper"
        fo_b = f"arm_{tag}_fore"
        ga_b = f"arm_{tag}_gauntlet"
        shx = 9.8 * sgn

        asm.add_bone(pld_b, [shx, 28.6, -0.2], parent="torso", rotation=[0.0, 0.0, -8.0 * sgn])
        px0, px1 = _xw(sgn, 7.6, 14.4)
        asm.add_cube(
            pld_b, f"boiler_pauldron_{tag}", [px0, 27.4, -3.6], [px1, 31.8, 3.2],
            origin=[shx, 29.6, -0.2], rotation=[0.0, 0.0, -8.0 * sgn],
            material="clockwork_copper", detail="clockwork_rivet_plate",
        )
        asm.add_inflate_trim(
            pld_b, f"pauldron_trim_{tag}", [px0, 27.4, -3.6], [px1, 31.8, 3.2],
            inflate=0.22, origin=[shx, 29.6, -0.2], rotation=[0.0, 0.0, -8.0 * sgn],
            material="clockwork_brass",
        )

        asm.add_bone(up_b, [shx, 26.0, -0.2], parent="torso", rotation=[-8.0, 0.0, 12.0 * sgn])
        # Steel shoulder ball-joint axle socketed directly into torso boiler wall (0 air gap!)
        jx0, jx1 = _xw(sgn, 7.0, 9.2)
        asm.add_cube(
            up_b, f"shoulder_socket_{tag}", [jx0, 23.6, -1.45], [jx1, 25.8, 1.25],
            material="clockwork_steel",
        )
        # Upper piston arm cylinder cleanly clear below pauldron & clear of torso
        ux0, ux1 = _xw(sgn, 9.26, 12.1)
        asm.add_cube(
            up_b, f"upper_arm_{tag}", [ux0, 18.8, -1.65], [ux1, 25.6, 1.55],
            material="clockwork_iron", detail="clockwork_rivet_plate",
        )
        prx0, prx1 = _xw(sgn, 12.18, 13.0)
        asm.add_cube(
            up_b, f"upper_piston_{tag}", [prx0, 19.6, -0.55], [prx1, 24.8, 0.45],
            material="clockwork_steel",
        )

        # Socketed heavy forearm with split concentric copper inflate armor cuff
        asm.add_bone(fo_b, [10.2 * sgn, 19.2, -0.1], parent=up_b, rotation=[-16.0, 0.0, 4.0 * sgn])
        fx0, fx1 = _xw(sgn, 8.4, 12.0)
        asm.add_cube(
            fo_b, f"forearm_top_{tag}", [fx0, 16.5, -1.9], [fx1, 19.7, 1.7],
            material="clockwork_brass", detail="clockwork_rivet_plate",
        )
        asm.add_cube(
            fo_b, f"forearm_cuff_base_{tag}", [fx0, 12.8, -1.9], [fx1, 16.15, 1.7],
            material="clockwork_brass",
        )
        asm.add_inflate_trim(
            fo_b, f"forearm_cuff_{tag}", [fx0, 12.8, -1.9], [fx1, 16.15, 1.7],
            inflate=0.24, material="clockwork_copper",
        )
        asm.add_cube(
            fo_b, f"forearm_wrist_{tag}", [fx0 + 0.15, 11.6, -1.75], [fx1 - 0.15, 12.48, 1.55],
            material="clockwork_iron",
        )

        # Massive riveted crushing gauntlet (socketed into forearm)
        asm.add_bone(ga_b, [10.2 * sgn, 12.0, -0.1], parent=fo_b, rotation=[-8.0, 0.0, 4.0 * sgn])
        gx0, gx1 = _xw(sgn, 8.0, 12.4)
        asm.add_cube(
            ga_b, f"gauntlet_fist_{tag}", [gx0, 7.4, -2.5], [gx1, 12.4, 2.1],
            material="clockwork_iron", detail="clockwork_rivet_plate",
        )
        asm.add_cube(
            ga_b, f"gauntlet_knuckles_{tag}", [gx0 + 0.3, 7.8, -3.18], [gx1 - 0.3, 11.8, -2.58],
            material="clockwork_brass",
        )
        asm.add_cube(
            ga_b, f"gauntlet_vent_{tag}", [gx0 + 0.8, 9.0, 2.18], [gx1 - 0.8, 11.0, 2.58],
            material="furnace_amber_glow",
        )

    # Overdrive Combat VFX (strictly scale=[0,0,0] in idle/walk; cleanly clear of body in rest pose)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        vb = f"vfx_steam_burst_{tag}"
        vx = 4.2 * sgn
        asm.add_bone(vb, [vx, 42.4, 5.2], parent=f"smokestack_{tag}")
        asm.add_cutout_plane(
            vb, f"steam_jet_{tag}", [vx - 3.0, 42.3, 5.2], [vx + 3.0, 50.5, 5.2],
            plane_axis="z", profile="vortex_flame_plume", material="furnace_amber_glow",
            emissive_tip=True, thickness=0.05,
        )
    asm.add_bone("vfx_piston_shockwave", [0.0, 1.8, -10.8], parent="root")
    asm.add_cutout_plane(
        "vfx_piston_shockwave", "shockwave_arc_h", [-12.0, 1.6, -15.8], [12.0, 1.6, -6.0],
        plane_axis="y", profile="slash_crescent_ribbon", material="furnace_amber_glow",
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_piston_shockwave", "shockwave_arc_v", [-10.5, 2.0, -16.4], [10.5, 10.8, -16.4],
        plane_axis="z", profile="slash_crescent_ribbon", material="furnace_core_glow",
        emissive_tip=True, thickness=0.05,
    )

    # Animations: idle (heavy breathing + continuous counter-rotating gears + phase-lagged limbs)
    idle_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.6, (0.0, -0.45, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, 0.15, 0.0), "catmullrom"),
            ("position", 1.8, (0.0, -0.35, 0.0), "catmullrom"),
            ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, -2.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (1.5, 2.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, -2.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (3.2, 2.5, 1.0), "catmullrom"),
            ("rotation", 1.4, (-1.8, -2.5, -1.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "gear_main": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 1.2, (0.0, 0.0, 180.0), "linear"),
            ("rotation", 2.4, (0.0, 0.0, 360.0), "linear"),
        ],
        "gear_sub": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 1.2, (0.0, 0.0, -270.0), "linear"),
            ("rotation", 2.4, (0.0, 0.0, -540.0), "linear"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, -4.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (2.5, 5.0, 1.5), "catmullrom"),
            ("rotation", 1.65, (-2.0, -6.0, -1.5), "catmullrom"),
            ("rotation", 2.4, (0.0, -4.0, 0.0), "catmullrom"),
        ],
        "jaw": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.0, (4.5, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "tasset_front": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (-5.5, 0.0, 1.5), "catmullrom"),
            ("rotation", 1.65, (3.5, 0.0, -1.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "stack_plume_l": [
            ("scale", 0.0, (0.92, 0.88, 0.92), "catmullrom"),
            ("scale", 1.2, (1.12, 1.18, 1.12), "catmullrom"),
            ("scale", 2.4, (0.92, 0.88, 0.92), "catmullrom"),
            ("rotation", 0.0, (-4.0, 0.0, -3.0), "catmullrom"),
            ("rotation", 1.2, (5.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 2.4, (-4.0, 0.0, -3.0), "catmullrom"),
        ],
        "stack_plume_r": [
            ("scale", 0.0, (1.08, 1.12, 1.08), "catmullrom"),
            ("scale", 1.2, (0.90, 0.86, 0.90), "catmullrom"),
            ("scale", 2.4, (1.08, 1.12, 1.08), "catmullrom"),
            ("rotation", 0.0, (4.0, 0.0, 3.0), "catmullrom"),
            ("rotation", 1.2, (-5.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 2.4, (4.0, 0.0, 3.0), "catmullrom"),
        ],
        "vfx_steam_burst_l": _hide_vfx_track(2.4),
        "vfx_steam_burst_r": _hide_vfx_track(2.4),
        "vfx_piston_shockwave": _hide_vfx_track(2.4),
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        idle_tracks[f"leg_{tag}_thigh"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (-4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (1.5, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (-3.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"leg_{tag}_shin"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (7.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.32, (-2.5, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.92, (5.5, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"leg_{tag}_foot"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (-3.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.32, (1.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"arm_{tag}_upper"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (-6.0 * sgn, 0.0, -3.5 * sgn), "catmullrom"),
            ("rotation", 1.35, (6.0 * sgn, 0.0, 2.5 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"arm_{tag}_fore"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (-8.5 * sgn, 0.0, 2.0 * sgn), "catmullrom"),
            ("rotation", 1.55, (7.5 * sgn, 0.0, -2.0 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"arm_{tag}_gauntlet"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (-7.0 * sgn, 0.0, 3.0 * sgn), "catmullrom"),
            ("rotation", 1.75, (6.0 * sgn, 0.0, -3.0 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]

    # Walk animation (heavy mechanical gait)
    walk_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.2, 0.0), "catmullrom"),
            ("position", 0.35, (0.0, -0.6, 0.0), "catmullrom"),
            ("position", 0.70, (0.0, 0.2, 0.0), "catmullrom"),
            ("position", 1.05, (0.0, -0.6, 0.0), "catmullrom"),
            ("position", 1.40, (0.0, 0.2, 0.0), "catmullrom"),
            ("rotation", 0.0, (2.0, -5.0, -2.0), "catmullrom"),
            ("rotation", 0.70, (2.0, 5.0, 2.0), "catmullrom"),
            ("rotation", 1.40, (2.0, -5.0, -2.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (4.0, 6.0, 2.0), "catmullrom"),
            ("rotation", 0.70, (4.0, -6.0, -2.0), "catmullrom"),
            ("rotation", 1.40, (4.0, 6.0, 2.0), "catmullrom"),
        ],
        "gear_main": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 1.4, (0.0, 0.0, 360.0), "linear"),
        ],
        "gear_sub": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 1.4, (0.0, 0.0, -540.0), "linear"),
        ],
        "vfx_steam_burst_l": _hide_vfx_track(1.4),
        "vfx_steam_burst_r": _hide_vfx_track(1.4),
        "vfx_piston_shockwave": _hide_vfx_track(1.4),
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        walk_tracks[f"leg_{tag}_thigh"] = [
            ("rotation", 0.0, (-18.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (18.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (-18.0 * sgn, 0.0, 0.0), "catmullrom"),
        ]
        walk_tracks[f"leg_{tag}_shin"] = [
            ("rotation", 0.0, (12.0 if sgn > 0 else 24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (24.0 if sgn > 0 else 12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (12.0 if sgn > 0 else 24.0, 0.0, 0.0), "catmullrom"),
        ]
        walk_tracks[f"arm_{tag}_upper"] = [
            ("rotation", 0.0, (16.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (-16.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (16.0 * sgn, 0.0, 0.0), "catmullrom"),
        ]
        walk_tracks[f"arm_{tag}_fore"] = [
            ("rotation", 0.0, (10.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.82, (-14.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (10.0 * sgn, 0.0, 0.0), "catmullrom"),
        ]

    # Action clip: piston_overdrive (IK knee coil -> rapid gear spin -> twin piston gauntlet slam + steam burst!)
    overdrive_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.42, (0.0, -1.35, 0.6), "catmullrom"),
            ("position", 0.78, (0.0, 0.1, -1.0), "catmullrom"),
            ("position", 1.02, (0.0, -1.55, -1.4), "catmullrom"),
            ("position", 1.48, (0.0, -0.7, -0.3), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.02, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-18.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.96, (28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.36, (20.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "gear_main": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (0.0, 0.0, 120.0), "catmullrom"),
            ("rotation", 1.10, (0.0, 0.0, 840.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 1080.0), "catmullrom"),
        ],
        "gear_sub": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (0.0, 0.0, -180.0), "catmullrom"),
            ("rotation", 1.10, (0.0, 0.0, -1260.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, -1620.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.48, (-14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "jaw": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.50, (16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.15, (20.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "tasset_front": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.55, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.15, (-22.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.65, (8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_steam_burst_l": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.35, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.62, (1.15, 1.35, 1.15), "catmullrom"),
            ("scale", 1.18, (1.35, 1.55, 1.35), "catmullrom"),
            ("scale", 1.55, (0.0, 0.0, 0.0), "linear"),
            ("scale", 2.0, (0.0, 0.0, 0.0), "linear"),
        ],
        "vfx_steam_burst_r": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.35, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.62, (1.15, 1.35, 1.15), "catmullrom"),
            ("scale", 1.18, (1.35, 1.55, 1.35), "catmullrom"),
            ("scale", 1.55, (0.0, 0.0, 0.0), "linear"),
            ("scale", 2.0, (0.0, 0.0, 0.0), "linear"),
        ],
        "vfx_piston_shockwave": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.88, (0.0, 0.0, 0.0), "linear"),
            ("scale", 1.02, (1.18, 1.18, 1.18), "catmullrom"),
            ("scale", 1.28, (1.42, 1.28, 1.42), "catmullrom"),
            ("scale", 1.38, (0.70, 0.65, 0.70), "linear"),
            ("scale", 1.44, (0.0, 0.0, 0.0), "linear"),
            ("scale", 2.0, (0.0, 0.0, 0.0), "linear"),
        ],
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        # IK knee bend during coil and impact (boots remain solidly grounded at y >= 0)
        overdrive_tracks[f"leg_{tag}_thigh"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (-20.0, 0.0, 3.0 * sgn), "catmullrom"),
            ("rotation", 0.78, (-6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.02, (-24.0, 0.0, 4.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        overdrive_tracks[f"leg_{tag}_shin"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (38.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.78, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.02, (42.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        overdrive_tracks[f"leg_{tag}_foot"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (-16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.02, (-18.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        # Pauldrons flare dramatically upward during overhead windup and settle on slam!
        overdrive_tracks[f"pauldron_{tag}"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.46, (-14.0, 0.0, 24.0 * sgn), "catmullrom"),
            ("rotation", 0.72, (-18.0, 0.0, 28.0 * sgn), "catmullrom"),
            ("rotation", 1.02, (12.0, 0.0, -10.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        # Twin piston arms rear overhead -> explosive forward slam with whip lag
        overdrive_tracks[f"arm_{tag}_upper"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.46, (-118.0, 0.0, -18.0 * sgn), "catmullrom"),
            ("rotation", 0.72, (-132.0, 0.0, -12.0 * sgn), "catmullrom"),
            ("rotation", 0.98, (-38.0, -12.0 * sgn, 14.0 * sgn), "catmullrom"),
            ("rotation", 1.38, (-46.0, -8.0 * sgn, 10.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        overdrive_tracks[f"arm_{tag}_fore"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.56, (-34.0, 0.0, 8.0 * sgn), "catmullrom"),
            ("rotation", 1.08, (22.0, 0.0, -8.0 * sgn), "catmullrom"),
            ("rotation", 1.50, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        overdrive_tracks[f"arm_{tag}_gauntlet"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.64, (-22.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.16, (26.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.58, (-6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]

    asm.add_animation("idle", "loop", 2.4, idle_tracks)
    asm.add_animation("walk", "loop", 1.4, walk_tracks)
    asm.add_animation("piston_overdrive", "once", 2.0, overdrive_tracks)
    asm.add_animation("attack", "once", 2.0, overdrive_tracks)
    return asm


# ---------------------------------------------------------------------------
# Asset 3: Lunar Lotus Crop (Multi-Stage 3D Fantasy Crop stage_0..3)
# ---------------------------------------------------------------------------


def build_lunar_lotus_crop_stage(
    stage: int,
    palette_override: Optional[Mapping[str, str]] = None,
) -> MarketplaceAssembler:
    """Build stage 0..3 of the 3D Lunar Crystal Lotus crop (valid vanilla MC JSON + .bbmodel)."""
    st = max(0, min(3, int(stage)))
    asm = MarketplaceAssembler(
        f"lunar_lotus_crop_stage_{st}",
        accent_material="lotus_stalk_gold",
        gem_material="lotus_pollen_glow",
        palette_override=palette_override,
        force_square_atlas=True,
        use_physics_anim=False,
    )

    cx, cz = 8.0, 8.0
    asm.add_bone("root", [cx, 0.0, cz])

    # Dark fertile moss bed (grounded at y=0.0, strictly inside [0.5..15.5])
    asm.add_bone("moss_bed", [cx, 0.0, cz], parent="root")
    asm.add_cube(
        "moss_bed", "moss_base", [1.0, 0.0, 1.0], [15.0, 1.6, 15.0],
        material="fertile_moss",
    )
    asm.add_cube(
        "moss_bed", "moss_mound", [3.0, 1.65, 3.0], [13.0, 2.2, 13.0],
        material="lotus_pad_jade",
    )
    asm.add_cube("moss_bed", "rim_stone_nw", [1.2, 1.65, 1.2], [2.9, 2.35, 2.9], material="portal_slate")
    asm.add_cube("moss_bed", "rim_stone_se", [13.1, 1.65, 13.1], [14.8, 2.35, 14.8], material="portal_slate")

    asm.add_bone("plant", [cx, 2.25, cz], parent="root")

    if st == 0:
        # Stage 0: Emerging emerald lily-pad sprout + tiny sapphire bud
        asm.add_cube("plant", "sprout_stalk", [7.3, 2.26, 7.3], [8.7, 5.2, 8.7], material="lotus_stalk_gold")
        asm.add_cube(
            "plant", "sprout_pad_l", [8.8, 3.4, 6.8], [11.8, 4.1, 9.2],
            origin=[8.8, 3.75, 8.0], rotation=[0.0, 0.0, 22.5], material="lotus_pad_green",
        )
        asm.add_cube(
            "plant", "sprout_pad_r", [4.2, 3.4, 6.8], [7.2, 4.1, 9.2],
            origin=[7.2, 3.75, 8.0], rotation=[0.0, 0.0, -22.5], material="lotus_pad_green",
        )
        asm.add_cube(
            "plant", "sapphire_bud", [7.1, 5.28, 7.1], [8.9, 7.1, 8.9],
            origin=[8.0, 6.2, 8.0], rotation=[0.0, 45.0, 0.0],
            material="lotus_sapphire", detail="lotus_petal_vein",
        )
    elif st == 1:
        # Stage 1: Spreading overlapping lily-pad leaves + rising golden stalk & closed lotus bud
        asm.add_cube("plant", "stalk_s1", [7.15, 2.26, 7.15], [8.85, 8.8, 8.85], material="lotus_stalk_gold")
        asm.add_cube(
            "plant", "pad_n", [5.6, 2.8, 1.6], [10.4, 3.45, 6.8],
            origin=[8.0, 3.1, 6.8], rotation=[22.5, 0.0, 0.0], material="lotus_pad_green",
        )
        asm.add_cube(
            "plant", "pad_s", [5.6, 2.8, 9.2], [10.4, 3.45, 14.4],
            origin=[8.0, 3.1, 9.2], rotation=[-22.5, 0.0, 0.0], material="lotus_pad_green",
        )
        asm.add_cube(
            "plant", "pad_e", [9.2, 4.15, 5.8], [14.4, 4.8, 10.2],
            origin=[9.2, 4.45, 8.0], rotation=[0.0, 0.0, 22.5], material="lotus_pad_jade",
        )
        asm.add_cube(
            "plant", "pad_w", [1.6, 4.15, 5.8], [6.8, 4.8, 10.2],
            origin=[6.8, 4.45, 8.0], rotation=[0.0, 0.0, -22.5], material="lotus_pad_jade",
        )
        asm.add_cube("plant", "bud_calyx", [6.6, 8.86, 6.6], [9.4, 10.0, 9.4], material="lotus_pad_green")
        asm.add_cube(
            "plant", "bud_core", [6.7, 10.06, 6.7], [9.3, 12.8, 9.3],
            origin=[8.0, 11.4, 8.0], rotation=[0.0, 45.0, 0.0],
            material="lotus_sapphire", detail="lotus_petal_vein",
        )
        asm.add_cube("plant", "bud_tip", [7.35, 12.88, 7.35], [8.65, 14.1, 8.65], material="lotus_sky_petal")
    elif st == 2:
        # Stage 2: Half-opening layered sapphire petals + glowing gold center beginning to emerge
        asm.add_cube("plant", "stalk_s2", [7.0, 2.26, 7.0], [9.0, 9.6, 9.0], material="lotus_stalk_gold")
        asm.add_cube(
            "plant", "pad_n", [5.0, 2.7, 0.8], [11.0, 3.4, 6.7],
            origin=[8.0, 3.05, 6.7], rotation=[22.5, 0.0, 0.0], material="lotus_pad_green",
        )
        asm.add_cube(
            "plant", "pad_s", [5.0, 2.7, 9.3], [11.0, 3.4, 15.2],
            origin=[8.0, 3.05, 9.3], rotation=[-22.5, 0.0, 0.0], material="lotus_pad_green",
        )
        asm.add_cube(
            "plant", "pad_e", [9.3, 4.35, 5.4], [15.2, 5.05, 10.6],
            origin=[9.3, 4.7, 8.0], rotation=[0.0, 0.0, 22.5], material="lotus_pad_jade",
        )
        asm.add_cube(
            "plant", "pad_w", [0.8, 4.35, 5.4], [6.7, 5.05, 10.6],
            origin=[6.7, 4.7, 8.0], rotation=[0.0, 0.0, -22.5], material="lotus_pad_jade",
        )
        asm.add_cube("plant", "calyx_cup", [6.2, 9.66, 6.2], [9.8, 10.9, 9.8], material="lotus_pad_green")
        # 4 half-opening outer sapphire petals (tilted +-22.5 deg)
        asm.add_cube(
            "plant", "petal_n", [6.4, 10.98, 4.8], [9.6, 15.2, 6.0],
            origin=[8.0, 11.0, 6.0], rotation=[-22.5, 0.0, 0.0],
            material="lotus_sapphire", detail="lotus_petal_vein",
        )
        asm.add_cube(
            "plant", "petal_s", [6.4, 10.98, 10.0], [9.6, 15.2, 11.2],
            origin=[8.0, 11.0, 10.0], rotation=[22.5, 0.0, 0.0],
            material="lotus_sapphire", detail="lotus_petal_vein",
        )
        asm.add_cube(
            "plant", "petal_e", [10.0, 10.98, 6.4], [11.2, 15.2, 9.6],
            origin=[10.0, 11.0, 8.0], rotation=[0.0, 0.0, -22.5],
            material="lotus_sapphire", detail="lotus_petal_vein",
        )
        asm.add_cube(
            "plant", "petal_w", [4.8, 10.98, 6.4], [6.0, 15.2, 9.6],
            origin=[6.0, 11.0, 8.0], rotation=[0.0, 0.0, 22.5],
            material="lotus_sapphire", detail="lotus_petal_vein",
        )
        # Emerging golden pollen heart
        asm.add_cube(
            "plant", "pollen_bud", [6.9, 11.1, 6.9], [9.1, 13.8, 9.1],
            material="lotus_pollen_glow", detail="magma_core",
        )
    else:
        # Stage 3: Full radiant multi-tier blooming Lunar Crystal Lotus (12+ petals + pollen core + stardust!)
        asm.add_cube("plant", "pad_hub", [6.6, 2.26, 6.6], [9.4, 2.8, 9.4], material="lotus_pad_jade")
        asm.add_cube(
            "plant", "pad_n", [4.4, 2.75, 0.2], [11.6, 3.45, 6.4],
            origin=[8.0, 3.1, 6.4], rotation=[22.5, 0.0, 0.0], material="lotus_pad_green",
        )
        asm.add_cube(
            "plant", "pad_s", [4.4, 2.75, 9.6], [11.6, 3.45, 15.8],
            origin=[8.0, 3.1, 9.6], rotation=[-22.5, 0.0, 0.0], material="lotus_pad_green",
        )
        asm.add_cube(
            "plant", "pad_e", [9.6, 4.65, 4.8], [15.8, 5.35, 11.2],
            origin=[9.6, 5.0, 8.0], rotation=[0.0, 0.0, 22.5], material="lotus_pad_jade",
        )
        asm.add_cube(
            "plant", "pad_w", [0.2, 4.65, 4.8], [6.4, 5.35, 11.2],
            origin=[6.4, 5.0, 8.0], rotation=[0.0, 0.0, -22.5], material="lotus_pad_jade",
        )

        # Articulated golden stalk & emerald calyx (split for clean concentric inflate collar)
        asm.add_bone("lotus_stalk", [cx, 2.86, cz], parent="plant")
        asm.add_cube("lotus_stalk", "stalk_main", [6.95, 2.86, 6.95], [9.05, 8.4, 9.05], material="lotus_stalk_gold")
        asm.add_cube("lotus_stalk", "stalk_collar_base", [6.95, 8.68, 6.95], [9.05, 10.0, 9.05], material="lotus_stalk_gold")
        asm.add_inflate_trim(
            "lotus_stalk", "stalk_gold_collar", [6.95, 8.68, 6.95], [9.05, 10.0, 9.05],
            inflate=0.18, material="portal_gold",
        )
        asm.add_cube("lotus_stalk", "calyx_base", [6.0, 10.26, 6.0], [10.0, 11.35, 10.0], material="lotus_pad_green")
        # 4 emerald calyx sepals angled gently downward below the outer petals
        asm.add_cube("lotus_stalk", "sepal_n", [6.8, 8.9, 3.4], [9.2, 9.6, 5.9], origin=[8.0, 9.25, 5.9], rotation=[-22.5, 0.0, 0.0], material="lotus_pad_jade")
        asm.add_cube("lotus_stalk", "sepal_s", [6.8, 8.9, 10.1], [9.2, 9.6, 12.6], origin=[8.0, 9.25, 10.1], rotation=[22.5, 0.0, 0.0], material="lotus_pad_jade")
        asm.add_cube("lotus_stalk", "sepal_e", [10.1, 8.9, 6.8], [12.6, 9.6, 9.2], origin=[10.1, 9.25, 8.0], rotation=[0.0, 0.0, -22.5], material="lotus_pad_jade")
        asm.add_cube("lotus_stalk", "sepal_w", [3.4, 8.9, 6.8], [5.9, 9.6, 9.2], origin=[5.9, 9.25, 8.0], rotation=[0.0, 0.0, 22.5], material="lotus_pad_jade")

        # Radiant Multi-Tier Lotus Bloom (12+ angled outer & inner sapphire-and-gold petals!)
        asm.add_bone("lotus_bloom", [cx, 11.4, cz], parent="lotus_stalk")

        # Tier 1: 4 Broad Outer Cardinal Sapphire Petals (tilted +-45 deg outward)
        asm.add_cube(
            "lotus_bloom", "outer_petal_n", [5.9, 11.45, 4.1], [10.1, 17.6, 5.2],
            origin=[8.0, 11.45, 5.2], rotation=[-45.0, 0.0, 0.0],
            material="lotus_sapphire", detail="lotus_petal_vein",
        )
        asm.add_cube(
            "lotus_bloom", "outer_petal_s", [5.9, 11.45, 10.8], [10.1, 17.6, 11.9],
            origin=[8.0, 11.45, 10.8], rotation=[45.0, 0.0, 0.0],
            material="lotus_sapphire", detail="lotus_petal_vein",
        )
        asm.add_cube(
            "lotus_bloom", "outer_petal_e", [10.8, 11.45, 5.9], [11.9, 17.6, 10.1],
            origin=[10.8, 11.45, 8.0], rotation=[0.0, 0.0, -45.0],
            material="lotus_sapphire", detail="lotus_petal_vein",
        )
        asm.add_cube(
            "lotus_bloom", "outer_petal_w", [4.1, 11.45, 5.9], [5.2, 17.6, 10.1],
            origin=[5.2, 11.45, 8.0], rotation=[0.0, 0.0, 45.0],
            material="lotus_sapphire", detail="lotus_petal_vein",
        )

        # Tier 2: 4 Diagonal Outer Gold-Trimmed Sapphire Petals (at intercardinal corners, single-axis Y=45)
        diag_corners = [
            ("ne", 11.8, 4.2, -45.0),
            ("nw", 4.2, 4.2, 45.0),
            ("se", 11.8, 11.8, 45.0),
            ("sw", 4.2, 11.8, -45.0),
        ]
        for ctag, dx, dz, yang in diag_corners:
            asm.add_cube(
                "lotus_bloom", f"diag_petal_{ctag}",
                [dx - 1.45, 11.6, dz - 0.52], [dx + 1.45, 15.8, dz + 0.52],
                origin=[dx, 13.7, dz], rotation=[0.0, yang, 0.0],
                material="lotus_sapphire", detail="lotus_petal_vein",
            )
            asm.add_cube(
                "lotus_bloom", f"diag_tip_{ctag}",
                [dx - 0.85, 15.9, dz - 0.56], [dx + 0.85, 17.3, dz + 0.56],
                origin=[dx, 16.6, dz], rotation=[0.0, yang, 0.0],
                material="lotus_stalk_gold",
            )

        # Tier 3: 4 Inner Luminous Sky-Azure Petals (tilted +-22.5 deg cupping the core)
        asm.add_cube(
            "lotus_bloom", "inner_petal_n", [6.4, 12.1, 5.5], [9.6, 16.9, 6.4],
            origin=[8.0, 12.1, 6.4], rotation=[-22.5, 0.0, 0.0],
            material="lotus_sky_petal", detail="lotus_petal_vein",
        )
        asm.add_cube(
            "lotus_bloom", "inner_petal_s", [6.4, 12.1, 9.6], [9.6, 16.9, 10.5],
            origin=[8.0, 12.1, 9.6], rotation=[22.5, 0.0, 0.0],
            material="lotus_sky_petal", detail="lotus_petal_vein",
        )
        asm.add_cube(
            "lotus_bloom", "inner_petal_e", [9.6, 12.1, 6.4], [10.5, 16.9, 9.6],
            origin=[9.6, 12.1, 8.0], rotation=[0.0, 0.0, -22.5],
            material="lotus_sky_petal", detail="lotus_petal_vein",
        )
        asm.add_cube(
            "lotus_bloom", "inner_petal_w", [5.5, 12.1, 6.4], [6.4, 16.9, 9.6],
            origin=[6.4, 12.1, 8.0], rotation=[0.0, 0.0, 22.5],
            material="lotus_sky_petal", detail="lotus_petal_vein",
        )

        # Delicate parallel alpha-cutout lunar blossom shimmer petals cleanly above pollen core
        asm.add_cutout_plane(
            "lotus_bloom", "shimmer_frond_a", [5.6, 14.8, 7.65], [10.4, 18.8, 7.65],
            plane_axis="z", profile="sakura_blossom_sprig", material="lunar_cyan_glow",
            emissive_tip=True, thickness=0.05,
        )
        asm.add_cutout_plane(
            "lotus_bloom", "shimmer_frond_b", [5.8, 14.8, 8.35], [10.2, 18.6, 8.35],
            plane_axis="z", profile="sakura_blossom_sprig", material="lotus_pollen_glow",
            flip_u=True, emissive_tip=True, thickness=0.05,
        )
        asm.add_cutout_plane(
            "lotus_bloom", "shimmer_frond_c", [5.8, 14.8, 7.20], [10.2, 18.2, 7.20],
            plane_axis="z", profile="dorsal_fin_crest", material="lotus_sky_petal",
            emissive_tip=True, thickness=0.05,
        )
        asm.add_cutout_plane(
            "lotus_bloom", "shimmer_frond_d", [5.8, 14.8, 8.80], [10.2, 18.2, 8.80],
            plane_axis="z", profile="dorsal_fin_crest", material="lotus_sky_petal",
            flip_u=True, emissive_tip=True, thickness=0.05,
        )

        # Glowing Celestial Pollen Core & concentric lunar halo
        asm.add_cube(
            "lotus_bloom", "pollen_core", [6.8, 11.55, 6.8], [9.2, 14.25, 9.2],
            material="lotus_pollen_glow", detail="magma_core",
        )
        asm.add_inflate_trim(
            "lotus_bloom", "pollen_core_halo", [6.8, 11.55, 6.8], [9.2, 14.25, 9.2],
            inflate=0.18, material="lunar_cyan_glow",
        )

        # Floating Stardust Gem above the lotus (parented to root for clean hover)
        asm.add_bone("float_stardust", [cx, 20.6, cz], parent="root")
        asm.add_cube(
            "float_stardust", "stardust_gem",
            [cx - 1.15, 19.45, cz - 1.15], [cx + 1.15, 21.75, cz + 1.15],
            origin=[cx, 20.6, cz], rotation=[0.0, 0.0, 45.0],
            material="lotus_pollen_glow", detail="magma_core",
        )
        asm.add_cube(
            "float_stardust", "stardust_mote_l",
            [cx - 3.3, 19.8, cz - 0.50], [cx - 2.3, 20.8, cz + 0.50],
            origin=[cx - 2.8, 20.3, cz], rotation=[0.0, 45.0, 0.0],
            material="lunar_cyan_glow",
        )
        asm.add_cube(
            "float_stardust", "stardust_mote_r",
            [cx + 2.3, 20.4, cz - 0.50], [cx + 3.3, 21.4, cz + 0.50],
            origin=[cx + 2.8, 20.9, cz], rotation=[0.0, 45.0, 0.0],
            material="lunar_cyan_glow",
        )

        # Harvest pulse VFX (strictly scale=[0,0,0] in idle; positioned cleanly above petals)
        asm.add_bone("vfx_pollen_burst", [cx, 19.0, cz], parent="lotus_bloom")
        asm.add_cutout_plane(
            "vfx_pollen_burst", "bloom_halo_plane",
            [cx - 5.2, 19.0, cz - 5.2], [cx + 5.2, 19.0, cz + 5.2],
            plane_axis="y", profile="solar_halo_arc", material="lotus_pollen_glow",
            emissive_tip=True, thickness=0.05,
        )

    # Animations on combined .bbmodel
    if st == 3:
        asm.add_animation(
            "idle", "loop", 2.4,
            {
                "plant": [
                    ("rotation", 0.0, (0.0, 0.0, -2.5), "catmullrom"),
                    ("rotation", 0.55, (1.0, 0.0, 3.8), "catmullrom"),
                    ("rotation", 1.20, (-1.0, 0.0, -3.2), "catmullrom"),
                    ("rotation", 1.85, (0.6, 0.0, 2.2), "catmullrom"),
                    ("rotation", 2.4, (0.0, 0.0, -2.5), "catmullrom"),
                ],
                "lotus_stalk": [
                    ("rotation", 0.0, (1.5, 0.0, -2.0), "catmullrom"),
                    ("rotation", 0.75, (-2.2, 0.0, 5.2), "catmullrom"),
                    ("rotation", 1.45, (2.4, 0.0, -4.6), "catmullrom"),
                    ("rotation", 2.05, (-1.0, 0.0, 2.4), "catmullrom"),
                    ("rotation", 2.4, (1.5, 0.0, -2.0), "catmullrom"),
                ],
                "lotus_bloom": [
                    ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    ("rotation", 0.85, (2.0, 14.0, 5.5), "catmullrom"),
                    ("rotation", 1.55, (-2.0, -8.0, -4.5), "catmullrom"),
                    ("rotation", 2.1, (1.0, 4.0, 1.5), "catmullrom"),
                    ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
                    ("scale", 0.0, (0.98, 0.98, 0.98), "catmullrom"),
                    ("scale", 0.75, (1.06, 1.06, 1.06), "catmullrom"),
                    ("scale", 1.45, (0.96, 0.96, 0.96), "catmullrom"),
                    ("scale", 2.0, (1.03, 1.03, 1.03), "catmullrom"),
                    ("scale", 2.4, (0.98, 0.98, 0.98), "catmullrom"),
                ],
                "float_stardust": [
                    ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    ("position", 0.55, (0.0, 1.45, 0.0), "catmullrom"),
                    ("position", 1.25, (0.0, 0.25, 0.0), "catmullrom"),
                    ("position", 1.85, (0.0, 1.05, 0.0), "catmullrom"),
                    ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
                    ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    ("rotation", 0.6, (0.0, 54.0, 0.0), "catmullrom"),
                    ("rotation", 1.2, (0.0, 192.0, 0.0), "catmullrom"),
                    ("rotation", 1.85, (0.0, 318.0, 0.0), "catmullrom"),
                    ("rotation", 2.4, (0.0, 360.0, 0.0), "catmullrom"),
                ],
                "vfx_pollen_burst": _hide_vfx_track(2.4),
            },
        )
        asm.add_animation(
            "attack", "once", 2.0,
            {
                "plant": [
                    ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    ("rotation", 0.35, (0.0, 0.0, -5.0), "catmullrom"),
                    ("rotation", 0.78, (0.0, 0.0, 7.5), "catmullrom"),
                    ("rotation", 1.38, (0.0, 0.0, -3.5), "catmullrom"),
                    ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
                ],
                "lotus_stalk": [
                    ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    ("rotation", 0.45, (-3.0, 0.0, -6.5), "catmullrom"),
                    ("rotation", 0.92, (4.0, 0.0, 9.0), "catmullrom"),
                    ("rotation", 1.52, (-2.0, 0.0, -4.0), "catmullrom"),
                    ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
                ],
                "lotus_bloom": [
                    ("scale", 0.0, (0.96, 0.94, 0.96), "catmullrom"),
                    ("scale", 0.32, (0.86, 0.84, 0.86), "catmullrom"),
                    ("scale", 0.72, (1.20, 1.18, 1.20), "catmullrom"),
                    ("scale", 1.28, (1.05, 1.06, 1.05), "catmullrom"),
                    ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
                    ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    ("rotation", 0.55, (0.0, -18.0, 0.0), "catmullrom"),
                    ("rotation", 1.05, (0.0, 32.0, 0.0), "catmullrom"),
                    ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
                ],
                "float_stardust": [
                    ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    ("position", 0.35, (0.0, -0.6, 0.0), "catmullrom"),
                    ("position", 0.82, (0.0, 3.4, 0.0), "catmullrom"),
                    ("position", 1.45, (0.0, 1.4, 0.0), "catmullrom"),
                    ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
                    ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    ("rotation", 0.38, (0.0, -30.0, 0.0), "catmullrom"),
                    ("rotation", 0.92, (0.0, 440.0, 0.0), "catmullrom"),
                    ("rotation", 1.55, (0.0, 680.0, 0.0), "catmullrom"),
                    ("rotation", 2.0, (0.0, 720.0, 0.0), "catmullrom"),
                ],
                "vfx_pollen_burst": [
                    ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
                    ("scale", 0.35, (0.0, 0.0, 0.0), "linear"),
                    ("scale", 0.72, (1.28, 1.28, 1.28), "catmullrom"),
                    ("scale", 1.32, (1.42, 1.42, 1.42), "catmullrom"),
                    ("scale", 1.68, (0.0, 0.0, 0.0), "linear"),
                    ("scale", 2.0, (0.0, 0.0, 0.0), "linear"),
                ],
            },
        )
    else:
        asm.add_animation(
            "idle", "loop", 2.0,
            {
                "plant": [
                    ("rotation", 0.0, (0.0, 0.0, -2.5), "catmullrom"),
                    ("rotation", 1.0, (0.0, 0.0, 2.5), "catmullrom"),
                    ("rotation", 2.0, (0.0, 0.0, -2.5), "catmullrom"),
                ]
            },
        )
        asm.add_animation(
            "attack", "once", 1.6,
            {
                "plant": [
                    ("scale", 0.0, (0.95, 0.92, 0.95), "catmullrom"),
                    ("scale", 0.7, (1.10, 1.12, 1.10), "catmullrom"),
                    ("scale", 1.6, (1.0, 1.0, 1.0), "catmullrom"),
                ]
            },
        )
    return asm


# ---------------------------------------------------------------------------
# Asset 4: Aqua Slime Spirit Pet (Chibi Elemental Ocean-Slime Companion Pet)
# ---------------------------------------------------------------------------


def build_aqua_slime_spirit_pet(
    palette_override: Optional[Mapping[str, str]] = None,
) -> MarketplaceAssembler:
    """Build an adorable domed ocean-slime companion pet with squash-and-stretch bounce."""
    asm = MarketplaceAssembler(
        "aqua_slime_spirit_pet",
        accent_material="portal_gold",
        gem_material="seafoam_core_glow",
        palette_override=palette_override,
        use_physics_anim=False,
    )

    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-10.0, 0.0, -10.0], [10.0, 18.0, 10.0], is_hitbox=True)
    asm.add_bone("ob_body", [0.0, 6.0, 0.0], parent="root")

    # Bottom-anchored pelvis/squash root at y=0.0; tucked tightly to torso so no shelf gap forms under bounce!
    asm.add_bone("pelvis", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube(
        "pelvis", "slime_cushion_base", [-5.65, 0.0, -5.25], [5.65, 2.52, 5.25],
        material="aqua_deep",
    )
    asm.add_inflate_trim(
        "pelvis", "slime_base_gloss", [-5.65, 0.0, -5.25], [5.65, 2.52, 5.25],
        inflate=0.15, material="aqua_deep",
    )

    # Domed multi-layer ocean-azure slime mantle + luminous seafoam inner nucleus
    asm.add_bone("slime_body", [0.0, 2.52, 0.0], parent="pelvis")
    asm.add_cube(
        "slime_body", "mantle_lower", [-5.5, 2.86, -5.1], [5.5, 8.15, 5.1],
        material="aqua_shell",
    )
    asm.add_inflate_trim(
        "slime_body", "mantle_gloss_outer", [-5.5, 2.86, -5.1], [5.5, 8.15, 5.1],
        inflate=0.18, material="aqua_shell",
    )
    asm.add_cube(
        "slime_body", "mantle_upper_dome", [-4.2, 8.55, -3.9], [4.2, 10.65, 3.9],
        material="aqua_deep",
    )
    asm.add_inflate_trim(
        "slime_body", "mantle_dome_gloss", [-4.2, 8.55, -3.9], [4.2, 10.65, 3.9],
        inflate=0.18, material="aqua_shell",
    )
    # Inner luminous seafoam nucleus heart pulsing inside the chest/belly & back windows
    asm.add_bone("nucleus_core", [0.0, 5.2, 0.0], parent="slime_body")
    asm.add_cube(
        "nucleus_core", "seafoam_heart", [-1.9, 3.05, -6.10], [1.9, 4.10, -5.38],
        material="seafoam_core_glow", detail="magma_core",
    )
    asm.add_cube(
        "nucleus_core", "seafoam_dorsal_core", [-2.3, 5.4, 5.38], [2.3, 7.6, 6.10],
        material="seafoam_core_glow", detail="magma_core",
    )

    # Expressive Chibi Face Subtree (head_face with >= 6 sculpted parts + crisp 1px white catchlights!)
    asm.add_bone("head_face", [0.0, 6.8, -5.3], parent="slime_body")
    asm.add_cube(
        "head_face", "face_plate", [-4.3, 4.25, -6.15], [4.3, 9.05, -5.36],
        material="aqua_shell", detail="aqua_slime_face",
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        cx0, cx1 = _xw(sgn, 2.6, 4.0)
        asm.add_cube(
            "head_face", f"rosy_cheek_{tag}", [cx0, 4.5, -6.92], [cx1, 5.6, -6.26],
            origin=[3.3 * sgn, 5.05, -6.59], rotation=[0.0, 10.0 * sgn, -6.0 * sgn],
            material="slime_cheek_coral",
        )
        bx0, bx1 = _xw(sgn, 1.5, 3.0)
        asm.add_cube(
            "head_face", f"brow_sheen_{tag}", [bx0, 8.38, -6.82], [bx1, 8.98, -6.22],
            origin=[2.25 * sgn, 8.68, -6.52], rotation=[-8.0, 0.0, -8.0 * sgn],
            material="aqua_deep",
        )
    asm.add_cube(
        "head_face", "forehead_wave_curl", [-1.1, 9.28, -6.28], [1.1, 10.35, -5.42],
        origin=[0.0, 9.8, -5.85], rotation=[-14.0, 0.0, 8.0],
        material="droplet_cyan_glow",
    )

    # Tiny tilted Royal-Gold & Coral Crown (high-contrast royal gold + bright coral jewel!)
    asm.add_bone("royal_tiara", [0.8, 11.0, -0.2], parent="slime_body", rotation=[5.0, -10.0, -14.0])
    asm.add_cube(
        "royal_tiara", "crown_band", [-1.3, 10.75, -2.3], [2.9, 12.05, 1.9],
        material="portal_bronze",
    )
    asm.add_inflate_trim(
        "royal_tiara", "crown_band_trim", [-1.3, 10.75, -2.3], [2.9, 12.05, 1.9],
        inflate=0.16, material="portal_gold",
    )
    asm.add_cube("royal_tiara", "crown_prong_f", [0.20, 12.30, -2.28], [1.40, 14.05, -1.48], material="portal_gold")
    asm.add_cube("royal_tiara", "crown_prong_b", [0.20, 12.30, 1.08], [1.40, 13.85, 1.88], material="portal_gold")
    asm.add_cube("royal_tiara", "crown_prong_l", [2.10, 12.30, -0.85], [2.88, 13.75, 0.45], material="portal_gold")
    asm.add_cube("royal_tiara", "crown_prong_r", [-1.28, 12.30, -0.85], [-0.50, 13.75, 0.45], material="portal_gold")
    asm.add_bone("tiara_coral_gem", [0.8, 11.6, -2.52], parent="royal_tiara")
    asm.add_cube(
        "tiara_coral_gem", "coral_center_gem", [0.22, 11.05, -3.28], [1.38, 12.20, -2.54],
        origin=[0.8, 11.62, -2.91], rotation=[0.0, 0.0, 45.0],
        material="coral_gem",
    )

    # 2-Segment Cute Side Water-Fin Nubs (fin_l_1 -> fin_l_2, fin_r_1 -> fin_r_2)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        f1 = f"fin_{tag}_1"
        f2 = f"fin_{tag}_2"
        asm.add_bone(f1, [5.5 * sgn, 4.9, 0.0], parent="slime_body", rotation=[0.0, -14.0 * sgn, -20.0 * sgn])
        fx0, fx1 = _xw(sgn, 5.1, 8.2)
        asm.add_cube(
            f1, f"fin_nub_{tag}", [fx0, 3.8, -1.4], [fx1, 5.9, 1.4],
            material="aqua_deep",
        )
        asm.add_bone(f2, [8.0 * sgn, 4.85, 0.0], parent=f1, rotation=[0.0, -16.0 * sgn, -16.0 * sgn])
        tx0, tx1 = _xw(sgn, 7.6, 10.6)
        asm.add_cube(
            f2, f"fin_tip_core_{tag}", [tx0, 4.2, -0.85], [tx1, 5.45, 0.85],
            material="aqua_shell",
        )
        vx0, vx1 = _xw(sgn, 10.72, 13.3)
        asm.add_cutout_plane(
            f2, f"fin_veil_{tag}", [vx0, 3.1, 0.0], [vx1, 6.5, 0.0],
            plane_axis="z", profile="dorsal_fin_crest", material="lotus_sky_petal",
            flip_u=(sgn < 0), emissive_tip=True, thickness=0.05,
        )

    # 3-Segment Playful Back Ocean-Tail Fin (cleanly above pelvis cushion!)
    asm.add_bone("tail_1", [0.0, 4.2, 5.2], parent="slime_body", rotation=[18.0, 0.0, 0.0])
    asm.add_cube("tail_1", "tail_seg_1", [-2.0, 3.2, 4.8], [2.0, 5.3, 8.2], material="aqua_deep")
    asm.add_bone("tail_2", [0.0, 4.3, 8.0], parent="tail_1", rotation=[22.0, 0.0, 0.0])
    asm.add_cube("tail_2", "tail_seg_2", [-1.4, 3.4, 7.6], [1.4, 5.2, 10.6], material="aqua_shell")
    asm.add_bone("tail_3", [0.0, 4.3, 10.4], parent="tail_2", rotation=[16.0, 0.0, 0.0])
    asm.add_cube("tail_3", "tail_seg_3", [-0.85, 3.65, 10.1], [0.85, 4.95, 12.2], material="lotus_sky_petal")
    asm.add_cutout_plane(
        "tail_3", "tail_fin_fan", [0.0, 2.2, 12.32], [0.0, 6.6, 16.4],
        plane_axis="x", profile="tail_flame_tuft", material="lotus_sky_petal",
        emissive_tip=True, thickness=0.05,
    )

    # Floating Orbiting Water-Droplet Halo (halo_carousel -> hover_droplet_*, trails with spring lag!)
    asm.add_bone("halo_carousel", [0.0, 14.0, 0.0], parent="root", rotation=[10.0, 0.0, -8.0])
    droplet_coords = [
        ("droplet_n", 0.0, 14.2, -6.2, 22.5),
        ("droplet_s", 0.0, 13.8, 6.2, -22.5),
        ("droplet_e", 6.2, 14.4, 0.0, 45.0),
        ("droplet_w", -6.2, 13.6, 0.0, -45.0),
    ]
    for dname, dx, dy, dz, ang in droplet_coords:
        asm.add_bone(f"hover_{dname}", [dx, dy, dz], parent="halo_carousel")
        asm.add_cube(
            f"hover_{dname}", f"{dname}_body",
            [dx - 0.72, dy - 0.72, dz - 0.72], [dx + 0.72, dy + 0.72, dz + 0.72],
            origin=[dx, dy, dz], rotation=[0.0, 0.0, ang],
            material="droplet_cyan_glow", detail="magma_core",
        )
        asm.add_cube(
            f"hover_{dname}", f"{dname}_tip",
            [dx - 0.44, dy + 1.12, dz - 0.44], [dx + 0.44, dy + 1.88, dz + 0.44],
            material="lotus_sky_petal",
        )

    # Hop Splash VFX (curved ocean water-arc crescent ribbons fanning around landing ring, zero stick rays!)
    asm.add_bone("vfx_water_splash", [0.0, 1.0, 0.0], parent="root")
    asm.add_cutout_plane(
        "vfx_water_splash", "splash_wave_f", [-9.2, 1.2, -12.6], [9.2, 1.2, -7.2],
        plane_axis="y", profile="slash_crescent_ribbon", material="aqua_shell",
        origin=[0.0, 1.2, -9.9], rotation=[-26.0, 0.0, 0.0],
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_water_splash", "splash_wave_b", [-8.8, 1.4, 15.8], [8.8, 1.4, 20.8],
        plane_axis="y", profile="slash_crescent_ribbon", material="lotus_sky_petal",
        origin=[0.0, 1.4, 18.3], rotation=[22.0, 0.0, 0.0],
        flip_u=True, emissive_tip=False, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_water_splash", "splash_wave_l", [13.8, 1.4, -6.2], [18.4, 1.4, 6.2],
        plane_axis="y", profile="slash_crescent_ribbon", material="aqua_shell",
        origin=[13.8, 1.4, 0.0], rotation=[0.0, 0.0, 26.0],
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_water_splash", "splash_wave_r", [-18.4, 1.4, -6.2], [-13.8, 1.4, 6.2],
        plane_axis="y", profile="slash_crescent_ribbon", material="lotus_sky_petal",
        origin=[-13.8, 1.4, 0.0], rotation=[0.0, 0.0, -26.0],
        flip_u=True, emissive_tip=False, thickness=0.05,
    )

    # Animations: idle (cute gelatinous breathing squash + fin/tail flutter + smooth droplet orbit)
    idle_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 0.5, (1.06, 0.93, 1.06), "catmullrom"),
            ("scale", 1.0, (0.96, 1.05, 0.96), "catmullrom"),
            ("scale", 1.5, (1.04, 0.95, 1.04), "catmullrom"),
            ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 1.0, (0.0, 0.25, 0.0), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "slime_body": [
            ("rotation", 0.0, (0.0, 0.0, -2.5), "catmullrom"),
            ("rotation", 1.0, (2.0, 0.0, 2.5), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, -2.5), "catmullrom"),
        ],
        "head_face": [
            ("rotation", 0.0, (0.0, -3.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (2.5, 4.0, 2.0), "catmullrom"),
            ("rotation", 1.4, (-2.0, -4.0, -2.0), "catmullrom"),
            ("rotation", 2.0, (0.0, -3.0, 0.0), "catmullrom"),
        ],
        "royal_tiara": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.65, (0.0, -0.32, 0.0), "catmullrom"),
            ("position", 1.20, (0.0, 0.42, 0.0), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 1.15, (0.0, 0.0, 5.5), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, -4.0), "catmullrom"),
        ],
        "halo_carousel": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.5, (0.0, 68.0, 0.0), "catmullrom"),
            ("rotation", 1.0, (0.0, 188.0, 0.0), "catmullrom"),
            ("rotation", 1.5, (0.0, 305.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 360.0, 0.0), "catmullrom"),
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 1.0, (0.0, 0.75, 0.0), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "tail_1": [
            ("rotation", 0.0, (0.0, -10.0, 0.0), "catmullrom"),
            ("rotation", 1.0, (4.0, 10.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, -10.0, 0.0), "catmullrom"),
        ],
        "tail_2": [
            ("rotation", 0.0, (0.0, -6.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (0.0, -14.0, 0.0), "catmullrom"),
            ("rotation", 1.25, (6.0, 14.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, -6.0, 0.0), "catmullrom"),
        ],
        "tail_3": [
            ("rotation", 0.0, (0.0, 4.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (0.0, -16.0, 0.0), "catmullrom"),
            ("rotation", 1.45, (8.0, 16.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 4.0, 0.0), "catmullrom"),
        ],
        "vfx_water_splash": _hide_vfx_track(2.0),
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        idle_tracks[f"fin_{tag}_1"] = [
            ("rotation", 0.0, (0.0, 0.0, -8.0 * sgn), "catmullrom"),
            ("rotation", 1.0, (0.0, 0.0, 12.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, -8.0 * sgn), "catmullrom"),
        ]
        idle_tracks[f"fin_{tag}_2"] = [
            ("rotation", 0.0, (0.0, 0.0, 6.0 * sgn), "catmullrom"),
            ("rotation", 0.3, (0.0, 0.0, -14.0 * sgn), "catmullrom"),
            ("rotation", 1.3, (0.0, 0.0, 16.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 6.0 * sgn), "catmullrom"),
        ]

    # Action clip: slime_bounce (squash anticipate -> tall stretch launch -> apex wiggle -> gelatinous wobble!)
    bounce_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.00, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.32, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.68, (0.0, 7.6, -0.8), "catmullrom"),
            ("position", 0.96, (0.0, 9.2, -1.0), "catmullrom"),
            ("position", 1.24, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 1.54, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.00, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.32, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (-9.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 0.96, (0.0, 12.0, -4.0), "catmullrom"),
            ("rotation", 1.28, (5.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
            ("scale", 0.00, (1.00, 1.00, 1.00), "catmullrom"),
            ("scale", 0.32, (1.16, 0.80, 1.16), "catmullrom"),
            ("scale", 0.62, (0.87, 1.21, 0.87), "catmullrom"),
            ("scale", 0.96, (1.03, 0.97, 1.03), "catmullrom"),
            ("scale", 1.24, (1.18, 0.78, 1.18), "catmullrom"),
            ("scale", 1.46, (0.94, 1.08, 0.94), "catmullrom"),
            ("scale", 1.64, (1.04, 0.96, 1.04), "catmullrom"),
            ("scale", 1.80, (1.00, 1.00, 1.00), "catmullrom"),
        ],
        "slime_body": [
            # Keep slime_body tightly unified with pelvis base skirt during airborne stretch (zero shelf gap!)
            ("position", 0.00, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.68, (0.0, -0.35, 0.0), "catmullrom"),
            ("position", 1.24, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.00, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.32, (3.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (-2.5, 0.0, 2.0), "catmullrom"),
            ("rotation", 0.96, (0.0, 4.0, -2.0), "catmullrom"),
            ("rotation", 1.28, (3.5, 0.0, 2.0), "catmullrom"),
            ("rotation", 1.56, (-2.0, 0.0, -1.5), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "royal_tiara": [
            # Crown trails behind launch and overshoots playfully on apex & landing!
            ("position", 0.00, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.38, (0.0, 0.35, 0.0), "catmullrom"),
            ("position", 0.68, (0.0, -1.05, 0.0), "catmullrom"),
            ("position", 1.05, (0.0, 1.45, 0.0), "catmullrom"),
            ("position", 1.32, (0.0, -0.85, 0.0), "catmullrom"),
            ("position", 1.58, (0.0, 0.55, 0.0), "catmullrom"),
            ("position", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.00, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (-14.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 1.05, (10.0, 0.0, 12.0), "catmullrom"),
            ("rotation", 1.36, (-8.0, 0.0, -8.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "halo_carousel": [
            # Droplet halo trails downward during upward launch and catches up at apex!
            ("position", 0.00, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.36, (0.0, -0.55, 0.0), "catmullrom"),
            ("position", 0.76, (0.0, 5.2, -0.6), "catmullrom"),
            ("position", 1.10, (0.0, 10.6, -1.0), "catmullrom"),
            ("position", 1.40, (0.0, 0.9, 0.0), "catmullrom"),
            ("position", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.00, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.90, (0.0, 360.0, 0.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 720.0, 0.0), "catmullrom"),
        ],
        "tail_1": [
            ("rotation", 0.00, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.36, (18.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.74, (-26.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.28, (22.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "tail_2": [
            ("rotation", 0.00, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.46, (22.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.86, (-30.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.38, (24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "tail_3": [
            ("rotation", 0.00, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.56, (20.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.98, (-28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.48, (22.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_water_splash": [
            ("scale", 0.00, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.28, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.44, (1.15, 1.05, 1.15), "catmullrom"),
            ("scale", 0.64, (0.0, 0.0, 0.0), "linear"),
            ("scale", 1.16, (0.0, 0.0, 0.0), "linear"),
            ("scale", 1.30, (1.30, 1.18, 1.30), "catmullrom"),
            ("scale", 1.56, (0.0, 0.0, 0.0), "linear"),
            ("scale", 1.80, (0.0, 0.0, 0.0), "linear"),
        ],
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        bounce_tracks[f"fin_{tag}_1"] = [
            ("rotation", 0.00, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.32, (0.0, 0.0, 26.0 * sgn), "catmullrom"),
            ("rotation", 0.68, (0.0, 0.0, -34.0 * sgn), "catmullrom"),
            ("rotation", 1.04, (0.0, 0.0, 18.0 * sgn), "catmullrom"),
            ("rotation", 1.30, (0.0, 0.0, 28.0 * sgn), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        bounce_tracks[f"fin_{tag}_2"] = [
            ("rotation", 0.00, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.44, (0.0, 0.0, 24.0 * sgn), "catmullrom"),
            ("rotation", 0.80, (0.0, 0.0, -32.0 * sgn), "catmullrom"),
            ("rotation", 1.42, (0.0, 0.0, 22.0 * sgn), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ]

    asm.add_animation("idle", "loop", 2.0, idle_tracks)
    asm.add_animation("slime_bounce", "once", 1.8, bounce_tracks)
    asm.add_animation("attack", "once", 1.8, bounce_tracks)
    return asm


# ---------------------------------------------------------------------------
# Generation, Verification, Rendering & Staging Pipeline
# ---------------------------------------------------------------------------


_SINGLE_BUILDERS: Dict[str, Callable[[Optional[Mapping[str, str]]], MarketplaceAssembler]] = {
    "celestial_runestone_portal": build_celestial_runestone_portal,
    "clockwork_titan_boss": build_clockwork_titan_boss,
    "aqua_slime_spirit_pet": build_aqua_slime_spirit_pet,
}


def _normalize_audit(audit: Mapping[str, Any]) -> Dict[str, Any]:
    out = dict(audit)
    out["z_fighting_pairs"] = int(audit.get("coplanar_zfight_pairs", 0))
    return out


def generate_marketplace_asset(
    asset_id: str,
    out_dir: Path | str,
    palette_override: Optional[Mapping[str, str]] = None,
    render_gifs: bool = True,
    gif_size: int = 480,
    gif_frames: int = 36,
    backdrop: Optional[str] = None,
    run_judge: bool = True,
) -> Dict[str, Any]:
    """Generate, geometry-audit, optionally render and judge one Wave v6.6a marketplace asset."""
    if asset_id not in MARKETPLACE_V66_CATALOG:
        valid = ", ".join(sorted(MARKETPLACE_V66_CATALOG.keys()))
        raise KeyError(f"Unknown v6.6a asset_id '{asset_id}'. Available: {valid}")

    spec = MARKETPLACE_V66_CATALOG[asset_id]
    base_dir = Path(out_dir)
    base_dir.mkdir(parents=True, exist_ok=True)
    eff_backdrop = backdrop if backdrop is not None else spec.default_backdrop

    if spec.is_multi_stage:
        stage_json_paths: List[Path] = []
        stage_audits: List[Dict[str, Any]] = []
        final_bb_path = base_dir / f"{asset_id}.bbmodel"
        final_bb_audit: Dict[str, Any] = {}

        for st in range(4):
            asm = build_lunar_lotus_crop_stage(st, palette_override=palette_override)
            bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()
            bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel"))
            if bb_audit["interpenetrating_pairs"] != 0 or bb_audit["coplanar_zfight_pairs"] != 0:
                raise RuntimeError(
                    f"OBB geometry defect in {asset_id} stage {st}: {obs.diagnose_obb_defects(bb_dict)[:8]}"
                )
            tex_name = f"{asset_id}_stage_{st}"
            (base_dir / f"{tex_name}.png").write_bytes(albedo_bytes)
            (base_dir / f"{tex_name}_e.png").write_bytes(emissive_bytes)
            mc_doc = asm.build_mc_json_dict(
                texture_ref=f"{NAMESPACE}:item/{tex_name}",
                display_transforms=obs.CROP_DISPLAY_TRANSFORMS,
            )
            mc_val = obs.validate_mc_json_constraints(mc_doc, label=tex_name)
            if not mc_val["ok"]:
                raise RuntimeError(f"MC JSON validation failed for {tex_name}: {mc_val['errors']}")
            jp = base_dir / f"{tex_name}.json"
            jp.write_text(json.dumps(mc_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
            stage_json_paths.append(jp)
            stage_audits.append(mc_val["obb_audit"])
            if st == 3:
                final_bb_path.write_text(json.dumps(bb_dict, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
                (base_dir / f"{asset_id}.png").write_bytes(albedo_bytes)
                (base_dir / f"{asset_id}_e.png").write_bytes(emissive_bytes)
                final_bb_audit = bb_audit

        render_info: Dict[str, Any] = {}
        if render_gifs:
            tt_gif = base_dir / f"{asset_id}_turntable.gif"
            act_gif = base_dir / f"{asset_id}_action.gif"
            contact_png = base_dir / f"{asset_id}_contact.png"
            render_info["turntable"] = bb_renderer.render_turntable_gif(
                final_bb_path,
                tt_gif,
                clip="idle",
                frames=gif_frames,
                fps=18,
                size=gif_size,
                pitch_deg=spec.default_pitch,
                start_yaw_deg=spec.default_yaw,
                backdrop=eff_backdrop,
            )
            render_info["action"] = bb_renderer.render_multi_stage_gif(
                stage_json_paths,
                act_gif,
                frames_per_stage=max(6, gif_frames // 4),
                fps=12,
                size=gif_size,
                rotate_360=True,
                pitch_deg=spec.default_pitch,
                start_yaw_deg=spec.default_yaw,
                contact_png=contact_png,
                backdrop=eff_backdrop,
            )

        judge_report: Optional[Dict[str, Any]] = None
        if run_judge:
            judge_report = model_judge.judge_model(
                final_bb_path,
                archetype=spec.archetype,
                prompt_hints=spec.prompt_hints,
            )

        return {
            "asset_id": asset_id,
            "family": spec.family,
            "title": spec.title,
            "action_label": spec.action_label,
            "archetype": spec.archetype,
            "bbmodel_path": str(final_bb_path),
            "stage_json_paths": [str(p) for p in stage_json_paths],
            "obb_audit": final_bb_audit,
            "stage_obb_audits": stage_audits,
            "render": render_info,
            "judge": judge_report,
            "ok": True,
        }

    # Standard 3D Asset (.bbmodel + optional MC 3D .json)
    asm = _SINGLE_BUILDERS[asset_id](palette_override)
    bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()
    bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel"))
    if bb_audit["interpenetrating_pairs"] != 0 or bb_audit["coplanar_zfight_pairs"] != 0:
        raise RuntimeError(
            f"OBB geometry defect in {asset_id}: overlap={bb_audit['interpenetrating_pairs']} "
            f"zfight={bb_audit['coplanar_zfight_pairs']} details={obs.diagnose_obb_defects(bb_dict)[:8]}"
        )

    bb_path = base_dir / f"{asset_id}.bbmodel"
    bb_path.write_text(json.dumps(bb_dict, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    (base_dir / f"{asset_id}.png").write_bytes(albedo_bytes)
    (base_dir / f"{asset_id}_e.png").write_bytes(emissive_bytes)

    result: Dict[str, Any] = {
        "asset_id": asset_id,
        "family": spec.family,
        "title": spec.title,
        "action_label": spec.action_label,
        "archetype": spec.archetype,
        "bbmodel_path": str(bb_path),
        "obb_audit": bb_audit,
        "ok": True,
    }

    if spec.has_mc_json:
        tex_ref = f"{NAMESPACE}:item/{asset_id}"
        mc_doc = asm.build_mc_json_dict(
            texture_ref=tex_ref,
            display_transforms=obs.FURNITURE_DISPLAY_TRANSFORMS,
        )
        mc_val = obs.validate_mc_json_constraints(mc_doc, label=asset_id)
        if not mc_val["ok"]:
            raise RuntimeError(f"MC 3D JSON validation failed for {asset_id}: {mc_val['errors']}")
        mc_path = base_dir / f"{asset_id}.json"
        mc_path.write_text(json.dumps(mc_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
        result["mc_json_path"] = str(mc_path)
        result["mc_obb_audit"] = mc_val["obb_audit"]

    if render_gifs:
        tt_gif = base_dir / f"{asset_id}_turntable.gif"
        act_gif = base_dir / f"{asset_id}_action.gif"
        contact_png = base_dir / f"{asset_id}_contact.png"
        tt_info = bb_renderer.render_turntable_gif(
            bb_path,
            tt_gif,
            clip="idle",
            frames=gif_frames,
            fps=18,
            size=gif_size,
            pitch_deg=spec.default_pitch,
            start_yaw_deg=spec.default_yaw,
            backdrop=eff_backdrop,
        )
        act_info = bb_renderer.render_action_gif(
            bb_path,
            act_gif,
            clip=spec.action_clip,
            frames=gif_frames,
            fps=20,
            size=gif_size,
            yaw_deg=spec.default_yaw,
            pitch_deg=spec.default_pitch,
            yaw_pan_deg=16.0,
            contact_png=contact_png,
            backdrop=eff_backdrop,
        )
        result["render"] = {"turntable": tt_info, "action": act_info}

    if run_judge:
        result["judge"] = model_judge.judge_model(
            bb_path,
            archetype=spec.archetype,
            prompt_hints=spec.prompt_hints,
        )

    return result


def stage_v66_marketplace_showcase(
    out_dir: Path | str = DEFAULT_STAGING_DIR,
    gif_size: int = 480,
    gif_frames: int = 36,
    backdrop: str = "dark_slate",
) -> Dict[str, Any]:
    """Generate, render, judge, and stage all 4 Wave v6.6a marketplace showcase assets."""
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    entries: List[Dict[str, Any]] = []

    for asset_id in MARKETPLACE_V66_CATALOG:
        res = generate_marketplace_asset(
            asset_id,
            target_dir,
            render_gifs=True,
            gif_size=gif_size,
            gif_frames=gif_frames,
            backdrop=backdrop,
            run_judge=True,
        )
        jrep = res.get("judge") or {}
        obb = res.get("obb_audit") or {}
        gap_au = obb.get("joint_air_gap_audit") or {}
        axes = jrep.get("subscores") or {}
        entries.append(
            {
                "asset_id": asset_id,
                "family": res["family"],
                "title": res["title"],
                "action_label": res["action_label"],
                "archetype": res["archetype"],
                "bbmodel_path": res["bbmodel_path"],
                "mc_json_path": res.get("mc_json_path"),
                "stage_json_paths": res.get("stage_json_paths"),
                "turntable_gif": str(target_dir / f"{asset_id}_turntable.gif"),
                "action_gif": str(target_dir / f"{asset_id}_action.gif"),
                "contact_png": str(target_dir / f"{asset_id}_contact.png"),
                "backdrop": backdrop,
                "size": gif_size,
                "obb_interpenetrating_pairs": int(obb.get("interpenetrating_pairs", 0)),
                "obb_coplanar_zfight_pairs": int(obb.get("coplanar_zfight_pairs", 0)),
                "joint_air_gap_pairs": int(gap_au.get("air_gap_pairs", 0)),
                "socket_hinge_pairs": int(obb.get("socket_hinge_pairs", 0)),
                "alpha_cutout_plane_count": int(obb.get("alpha_cutout_plane_count", 0)),
                "inflate_nonzero_count": int((obb.get("inflate_stats") or {}).get("nonzero_count", 0)),
                "judge_score": float(jrep.get("score", 0.0)),
                "judge_grade": str(jrep.get("grade", "")),
                "axis_scores": {
                    k: float(v["score"] if isinstance(v, dict) else v)
                    for k, v in axes.items()
                },
                "prescription_codes": [str(p.get("code", "")) for p in (jrep.get("prescriptions") or [])],
            }
        )

    scores = [e["judge_score"] for e in entries]
    mean_score = round(sum(scores) / max(1, len(scores)), 2)
    min_score = round(min(scores), 2) if scores else 0.0
    manifest = {
        "wave": "v6.6a",
        "title": "Wave v6.6a High-Demand Minecraft Marketplace Content Families",
        "staging_dir": str(target_dir),
        "asset_count": len(entries),
        "mean_judge_score": mean_score,
        "min_judge_score": min_score,
        "all_grade_s": all(e["judge_grade"] == "S" and e["judge_score"] >= 90.0 for e in entries),
        "all_obb_zero_zero": all(
            e["obb_interpenetrating_pairs"] == 0 and e["obb_coplanar_zfight_pairs"] == 0
            for e in entries
        ),
        "assets": entries,
    }
    manifest_path = target_dir / "manifest_v66_market.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Wave v6.6a High-Demand Marketplace 3D Content Families")
    p.add_argument("--stage", action="store_true", help="Build, render, judge, and stage all 4 marketplace assets.")
    p.add_argument("--out-dir", default=str(DEFAULT_STAGING_DIR), help="Output directory for staged assets.")
    p.add_argument("--size", type=int, default=480, help="Square render resolution in pixels.")
    p.add_argument("--frames", type=int, default=36, help="Frame count per turntable/action GIF.")
    p.add_argument("--backdrop", default="dark_slate", choices=("auto", "light", "dark_slate"))
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    if args.stage:
        manifest = stage_v66_marketplace_showcase(
            out_dir=Path(args.out_dir),
            gif_size=int(args.size),
            gif_frames=int(args.frames),
            backdrop=str(args.backdrop),
        )
        print(json.dumps(manifest, indent=2, ensure_ascii=True))
        return 0
    print("Catalog:", ", ".join(MARKETPLACE_V66_CATALOG.keys()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
