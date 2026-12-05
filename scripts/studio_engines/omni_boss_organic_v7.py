#!/usr/bin/env python3
"""Wave v6.9.5 De-Boxified Organic Boss Sculptor & Unique Signature Choreographies.

Replaces monolithic blocky boss torsos/heads/abdomens with multi-facet chamfered
15-45 deg organic armor plates, curved multi-layer pauldrons, sculpted horned
masks/helms, and flowing alpha-cutout drapes (max_single_cube_volume_share <= 8.5%,
rotated_cubes_pct >= 55%, 0/0 OBB SAT with socket hinges).

Each of the 7 bosses ships full 5-state non-duplicate commercial animations
(idle, walk, attack, skill_cast, death) with zero idle VFX leaks and an
unmistakably unique non-slash signature action choreography (SIG-04..SIG-10):
  1. abyssal_sovereign_boss      - SIG-04: abyssal_cataclysm_ground_impale
  2. soul_reaper_wraith          - SIG-06: phantom_sink_reap_vortex
  3. clockwork_titan_boss        - SIG-08: steam_furnace_overdrive_barrage
  4. crystal_colossus_boss       - SIG-05: seismic_tectonic_double_fissure
  5. abyssal_arachnid_queen      - SIG-10: arachnid_wall_rearing_venom_barrage
  6. shogun_samurai_boss         - SIG-07: phantom_iaido_blink_sheathe
  7. oni_shogun_overlord_hybrid  - SIG-06b: demon_whirlwind_sky_cleave
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_bb_renderer as bb_renderer
import omni_blockbench_studio as obs
import omni_corpus
import omni_hybrid_studio as ohs
import omni_model_judge as omj


DEFAULT_STAGING_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v695_organic_bosses"
)

KfTrack = List[Tuple[str, float, Tuple[float, float, float], str]]
AnimTracks = Dict[str, KfTrack]


@dataclass(frozen=True)
class OrganicBossSpec:
    asset_id: str
    title: str
    archetype: str
    signature_id: str
    action_clip: str
    action_label: str
    default_yaw: float
    default_pitch: float
    prompt_hints: str


ORGANIC_BOSS_SPECS: Dict[str, OrganicBossSpec] = {
    "abyssal_sovereign_boss": OrganicBossSpec(
        asset_id="abyssal_sovereign_boss",
        title="Abyssal Sovereign Boss",
        archetype="biped_boss",
        signature_id="SIG-04",
        action_clip="attack",
        action_label="abyssal_cataclysm_ground_impale",
        default_yaw=34.0,
        default_pitch=15.0,
        prompt_hints="cinematic_boss abyssal obsidian dark void sovereign warlord",
    ),
    "soul_reaper_wraith": OrganicBossSpec(
        asset_id="soul_reaper_wraith",
        title="Soul Reaper Wraith",
        archetype="wraith",
        signature_id="SIG-06",
        action_clip="attack",
        action_label="phantom_sink_reap_vortex",
        default_yaw=32.0,
        default_pitch=16.0,
        prompt_hints="cinematic_boss wraith spectral reaper soul scythe dark",
    ),
    "clockwork_titan_boss": OrganicBossSpec(
        asset_id="clockwork_titan_boss",
        title="Clockwork Titan Boss",
        archetype="biped_boss",
        signature_id="SIG-08",
        action_clip="attack",
        action_label="steam_furnace_overdrive_barrage",
        default_yaw=34.0,
        default_pitch=14.0,
        prompt_hints="cinematic_boss clockwork brass steampunk titan furnace golem",
    ),
    "crystal_colossus_boss": OrganicBossSpec(
        asset_id="crystal_colossus_boss",
        title="Crystal Colossus Boss",
        archetype="biped_boss",
        signature_id="SIG-05",
        action_clip="attack",
        action_label="seismic_tectonic_double_fissure",
        default_yaw=34.0,
        default_pitch=16.0,
        prompt_hints="cinematic_boss crystal amethyst basalt colossus juggernaut",
    ),
    "abyssal_arachnid_queen": OrganicBossSpec(
        asset_id="abyssal_arachnid_queen",
        title="Abyssal Arachnid Queen",
        archetype="biped_boss",
        signature_id="SIG-10",
        action_clip="attack",
        action_label="arachnid_wall_rearing_venom_barrage",
        default_yaw=38.0,
        default_pitch=22.0,
        prompt_hints="cinematic_boss abyssal arachnid spider queen chitin venom dark",
    ),
    "shogun_samurai_boss": OrganicBossSpec(
        asset_id="shogun_samurai_boss",
        title="Shogun Samurai Boss",
        archetype="biped_boss",
        signature_id="SIG-07",
        action_clip="attack",
        action_label="phantom_iaido_blink_sheathe",
        default_yaw=34.0,
        default_pitch=15.0,
        prompt_hints="cinematic_boss shogun samurai kabuto menpo sode kusazuri katana",
    ),
    "oni_shogun_overlord_hybrid": OrganicBossSpec(
        asset_id="oni_shogun_overlord_hybrid",
        title="Oni Shogun Overlord Hybrid",
        archetype="biped_boss",
        signature_id="SIG-06b",
        action_clip="attack",
        action_label="demon_whirlwind_sky_cleave",
        default_yaw=34.0,
        default_pitch=14.0,
        prompt_hints="cinematic_boss oni shogun samurai kabuto menpo sode kusazuri katana",
    ),
}


# ---------------------------------------------------------------------------
# Reusable Sculptural & Animation Helpers (0/0 OBB SAT Verified)
# ---------------------------------------------------------------------------


def _xw(sgn: float, a: float, b: float) -> Tuple[float, float]:
    """Return ordered [x0, x1] interval for mirrored left (+1) / right (-1) parts."""
    p0, p1 = a * sgn, b * sgn
    return (p0, p1) if p0 <= p1 else (p1, p0)


def _hide_vfx_tracks(vfx_bones: Sequence[str], length: float) -> AnimTracks:
    """Force scale=[0, 0, 0] across the full clip for every combat VFX bone."""
    out: AnimTracks = {}
    mid = round(length * 0.5, 3)
    for b in vfx_bones:
        out[b] = [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", mid, (0.0, 0.0, 0.0), "linear"),
            ("scale", round(length, 3), (0.0, 0.0, 0.0), "linear"),
        ]
    return out


def _pulse_vfx_track(
    t_on: float,
    t_peak: float,
    t_hold: float,
    t_off: float,
    length: float,
    peak_scale: Tuple[float, float, float] = (1.35, 1.35, 1.35),
    rot_start: Optional[Tuple[float, float, float]] = None,
    rot_end: Optional[Tuple[float, float, float]] = None,
    pos_start: Optional[Tuple[float, float, float]] = None,
    pos_peak: Optional[Tuple[float, float, float]] = None,
) -> KfTrack:
    """Build a crisp 0 -> peak -> 0 scale pulse with optional rotation/translation."""
    kfs: KfTrack = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("scale", round(max(0.02, t_on - 0.04), 3), (0.0, 0.0, 0.0), "linear"),
        ("scale", round(t_peak, 3), peak_scale, "catmullrom"),
        ("scale", round(t_hold, 3), peak_scale, "catmullrom"),
        ("scale", round(min(length - 0.02, t_off), 3), (0.0, 0.0, 0.0), "linear"),
        ("scale", round(length, 3), (0.0, 0.0, 0.0), "linear"),
    ]
    if rot_start is not None and rot_end is not None:
        mid_rot = (
            0.5 * (rot_start[0] + rot_end[0]),
            0.5 * (rot_start[1] + rot_end[1]),
            0.5 * (rot_start[2] + rot_end[2]),
        )
        kfs.extend(
            [
                ("rotation", 0.0, rot_start, "linear"),
                ("rotation", round(t_on, 3), rot_start, "catmullrom"),
                ("rotation", round(0.5 * (t_peak + t_hold), 3), mid_rot, "catmullrom"),
                ("rotation", round(t_off, 3), rot_end, "catmullrom"),
                ("rotation", round(length, 3), rot_end, "linear"),
            ]
        )
    if pos_start is not None and pos_peak is not None:
        kfs.extend(
            [
                ("position", 0.0, pos_start, "linear"),
                ("position", round(t_on, 3), pos_start, "catmullrom"),
                ("position", round(t_peak, 3), pos_peak, "catmullrom"),
                ("position", round(t_hold, 3), pos_peak, "catmullrom"),
                ("position", round(t_off, 3), pos_start, "linear"),
                ("position", round(length, 3), pos_start, "linear"),
            ]
        )
    return kfs


def _add_chamfered_v_torso(
    asm: obs.StudioAssembler,
    parent_bone: str,
    y_waist: float,
    plate_mat: str,
    dark_mat: str,
    accent_mat: str,
    cloth_mat: str,
    gem_mat: str,
    prefix: str = "torso",
    detail_plate: str = "armor_plate",
    detail_core: str = "magma_core",
) -> None:
    """Build a 13-cube chamfered V-tapered torso with ZERO monolithic chest blocks & 0/0 OBB."""
    asm.add_bone("torso", [0.0, y_waist, 0.0], parent=parent_bone, rotation=[4.0, 0.0, 0.0])

    # Waist band socketed cleanly into pelvis (0.5v embed, smaller footprint than pelvis_core -> 0 z-fight)
    asm.add_cube(
        "torso", f"{prefix}_waist_band",
        [-3.8, y_waist - 0.45, -2.35], [3.8, y_waist + 2.0, 2.35],
        material=cloth_mat,
    )
    asm.add_inflate_trim(
        "torso", f"{prefix}_waist_trim",
        [-3.8, y_waist - 0.45, -2.35], [3.8, y_waist + 2.0, 2.35],
        inflate=0.22, material=accent_mat,
    )
    asm.add_cube(
        "torso", f"{prefix}_belt_buckle",
        [-1.7, y_waist + 0.1, -3.95], [1.7, y_waist + 1.85, -3.15],
        origin=[0.0, y_waist + 1.0, -3.55], rotation=[-14.0, 0.0, 0.0],
        material=accent_mat,
    )

    # Split narrow inner structural spine ABOVE waist_band (2 compact cores <= 4.5% volume each)
    asm.add_cube(
        "torso", f"{prefix}_spine_low",
        [-2.7, y_waist + 2.35, -1.75], [2.7, y_waist + 6.1, 1.75],
        material=dark_mat, detail=detail_plate,
    )
    asm.add_cube(
        "torso", f"{prefix}_spine_high",
        [-2.8, y_waist + 6.3, -1.8], [2.8, y_waist + 12.2, 1.8],
        material=dark_mat, detail=detail_plate,
    )

    # Chamfered V-prow pectorals, oblique ribs, clavicle shelves, and dorsal armor wings (clean clearances!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        px0, px1 = _xw(sgn, 2.0, 6.8)
        asm.add_cube(
            "torso", f"{prefix}_pectoral_{tag}",
            [px0, y_waist + 6.9, -4.95], [px1, y_waist + 11.4, -3.25],
            origin=[4.4 * sgn, y_waist + 9.1, -4.1],
            rotation=[-14.0, 18.0 * sgn, -12.0 * sgn],
            material=plate_mat, detail=detail_plate,
        )
        rx0, rx1 = _xw(sgn, 3.85, 6.15)
        asm.add_cube(
            "torso", f"{prefix}_oblique_{tag}",
            [rx0, y_waist + 2.75, -2.55], [rx1, y_waist + 5.75, 2.25],
            origin=[5.0 * sgn, y_waist + 4.25, -0.15],
            rotation=[0.0, 14.0 * sgn, -18.0 * sgn],
            material=plate_mat, detail=detail_plate,
        )
        lx0, lx1 = _xw(sgn, 4.1, 7.25)
        asm.add_cube(
            "torso", f"{prefix}_clavicle_{tag}",
            [lx0, y_waist + 11.8, -2.65], [lx1, y_waist + 13.7, 2.45],
            origin=[5.65 * sgn, y_waist + 12.75, -0.1],
            rotation=[12.0, -12.0 * sgn, 16.0 * sgn],
            material=accent_mat, detail="armor_trim",
        )
        bx0, bx1 = _xw(sgn, 2.15, 6.65)
        asm.add_cube(
            "torso", f"{prefix}_dorsal_{tag}",
            [bx0, y_waist + 6.9, 3.15], [bx1, y_waist + 11.6, 4.55],
            origin=[4.4 * sgn, y_waist + 9.2, 3.85],
            rotation=[16.0, -16.0 * sgn, 12.0 * sgn],
            material=plate_mat, detail=detail_plate,
        )

    # Sternum gorge collar plate (+24 deg pitch) + dorsal spine ridge (clear of dorsal_l/r)
    asm.add_cube(
        "torso", f"{prefix}_gorget_front",
        [-3.0, y_waist + 12.6, -4.3], [3.0, y_waist + 14.1, -2.85],
        origin=[0.0, y_waist + 13.35, -3.55], rotation=[22.5, 0.0, 0.0],
        material=accent_mat,
    )
    asm.add_cube(
        "torso", f"{prefix}_spine_crest",
        [-1.0, y_waist + 5.2, 3.3], [1.0, y_waist + 11.6, 4.55],
        origin=[0.0, y_waist + 8.4, 3.9], rotation=[14.0, 0.0, 0.0],
        material=accent_mat,
    )

    # Recessed glowing chest core emblem on dedicated socketed bone + MEG ef_ anchor
    asm.add_bone("chest_core", [0.0, y_waist + 8.9, -2.0], parent="torso")
    asm.add_cube(
        "chest_core", f"{prefix}_core_frame",
        [-1.85, y_waist + 7.2, -3.75], [1.85, y_waist + 10.6, -1.55],
        origin=[0.0, y_waist + 8.9, -2.65], rotation=[0.0, 0.0, 45.0],
        material=accent_mat,
    )
    asm.add_cube(
        "chest_core", f"{prefix}_core_gem",
        [-1.15, y_waist + 7.9, -4.55], [1.15, y_waist + 9.9, -3.95],
        origin=[0.0, y_waist + 8.9, -4.25], rotation=[0.0, 0.0, 45.0],
        material=gem_mat, detail=detail_core,
    )
    asm.add_bone("ef_chest_core", [0.0, y_waist + 8.9, -4.75], parent="chest_core")


def _add_curved_pauldron(
    asm: obs.StudioAssembler,
    bone_name: str,
    parent_bone: str,
    sgn: float,
    shx: float,
    shy: float,
    plate_mat: str,
    accent_mat: str,
    horn_mat: str,
    drape_mat: str,
    prefix: str = "pld",
    with_horn: bool = True,
    with_drape: bool = True,
) -> None:
    """Build a 4-6 sub-cube curved multi-layer pauldron with deeply welded sockets and 0/0 OBB."""
    tag = "l" if sgn > 0 else "r"
    ax = abs(shx)
    asm.add_bone(bone_name, [shx, shy, 0.0], parent=parent_bone, rotation=[0.0, 0.0, -12.0 * sgn])

    # Inner socket bridge tucking 1.2v into torso clavicle for clean socket hinge
    bx0, bx1 = _xw(sgn, ax - 2.6, ax + 0.4)
    asm.add_cube(
        bone_name, f"{prefix}_bridge_{tag}",
        [bx0, shy - 0.7, -1.6], [bx1, shy + 1.2, 1.6],
        material=accent_mat,
    )
    # Primary arched dome plate socket-welded -0.6v onto bridge
    dome_bone = f"{bone_name}_dome"
    asm.add_bone(dome_bone, [(ax + 2.2) * sgn, shy + 1.0, 0.0], parent=bone_name)
    dx0, dx1 = _xw(sgn, ax - 0.3, ax + 4.9)
    asm.add_cube(
        dome_bone, f"{prefix}_dome_{tag}",
        [dx0, shy + 0.1, -2.9], [dx1, shy + 2.1, 2.9],
        origin=[(ax + 2.3) * sgn, shy + 1.1, 0.0],
        rotation=[0.0, 0.0, -22.0 * sgn],
        material=plate_mat, detail="armor_plate",
    )
    # Upper overlapping crest lamella deeply welded -0.55v into dome
    crest_bone = f"{bone_name}_crest"
    asm.add_bone(crest_bone, [(ax + 2.0) * sgn, shy + 2.1, 0.0], parent=dome_bone)
    cx0, cx1 = _xw(sgn, ax + 0.2, ax + 4.1)
    asm.add_cube(
        crest_bone, f"{prefix}_crest_{tag}",
        [cx0, shy + 1.55, -2.2], [cx1, shy + 3.05, 2.2],
        origin=[(ax + 2.15) * sgn, shy + 2.3, 0.0],
        rotation=[0.0, 12.0 * sgn, -32.0 * sgn],
        material=accent_mat, detail="armor_trim",
    )
    # Lower flared outer skirt plate socket-welded -0.55v under outer dome rim
    skirt_bone = f"{bone_name}_skirt"
    asm.add_bone(skirt_bone, [(ax + 4.8) * sgn, shy - 0.3, 0.0], parent=dome_bone)
    sx0, sx1 = _xw(sgn, ax + 4.25, ax + 6.15)
    asm.add_cube(
        skirt_bone, f"{prefix}_skirt_{tag}",
        [sx0, shy - 3.6, -2.3], [sx1, shy + 0.55, 2.3],
        origin=[(ax + 5.2) * sgn, shy - 1.5, 0.0],
        rotation=[0.0, 0.0, 16.0 * sgn],
        material=plate_mat,
    )
    if with_horn:
        horn_bone = f"{bone_name}_horn"
        asm.add_bone(horn_bone, [(ax + 2.8) * sgn, shy + 2.5, 0.0], parent=crest_bone)
        hx0, hx1 = _xw(sgn, ax + 1.85, ax + 3.95)
        asm.add_cube(
            horn_bone, f"{prefix}_horn_base_{tag}",
            [hx0, shy + 2.38, -1.1], [hx1, shy + 5.25, 1.1],
            origin=[(ax + 2.9) * sgn, shy + 2.95, 0.0],
            rotation=[-14.0, 0.0, -22.0 * sgn],
            material=horn_mat,
        )
        tip_bone = f"{bone_name}_horn_tip"
        asm.add_bone(tip_bone, [(ax + 3.45) * sgn, shy + 4.35, 0.1], parent=horn_bone)
        tx0, tx1 = _xw(sgn, ax + 2.85, ax + 4.15)
        asm.add_cube(
            tip_bone, f"{prefix}_horn_tip_{tag}",
            [tx0, shy + 3.72, -0.65], [tx1, shy + 6.50, 0.65],
            origin=[(ax + 3.5) * sgn, shy + 4.50, 0.0],
            rotation=[-18.0, 0.0, -26.0 * sgn],
            material=accent_mat,
        )
    if with_drape:
        drape_bone = f"{bone_name}_drape"
        asm.add_bone(drape_bone, [(ax + 6.6) * sgn, shy - 3.4, 0.0], parent=skirt_bone)
        asm.add_cutout_plane(
            drape_bone, f"{prefix}_drape_{tag}",
            [(ax + 6.6) * sgn, shy - 7.5, -2.0],
            [(ax + 6.6) * sgn, shy - 3.2, 2.0],
            plane_axis="x", profile="tattered_shroud", material=drape_mat,
            origin=[(ax + 6.6) * sgn, shy - 3.2, 0.0],
            rotation=[0.0, 0.0, 16.0 * sgn],
            thickness=0.05,
        )


def _add_sculpted_horned_helm(
    asm: obs.StudioAssembler,
    parent_bone: str,
    y_neck: float,
    helm_mat: str,
    plate_mat: str,
    accent_mat: str,
    horn_mat: str,
    gem_mat: str,
    prefix: str = "helm",
    with_crest_wings: bool = True,
) -> None:
    """Build a 10-cube sculpted horned visor-helm with 0/0 OBB and zero raw Steve-head box."""
    asm.add_bone("neck", [0.0, y_neck, 0.0], parent=parent_bone)
    asm.add_cube(
        "neck", f"{prefix}_neck_core",
        [-2.1, y_neck - 1.5, -1.65], [2.1, y_neck + 2.0, 1.65],
        material=helm_mat,
    )

    yh = y_neck + 1.6
    asm.add_bone("h_head", [0.0, yh, 0.0], parent="neck", rotation=[-3.0, 0.0, 0.0])
    # Compact inner cranium core (<= 3.8% volume) socketed onto neck_core
    asm.add_cube(
        "h_head", f"{prefix}_cranium",
        [-2.5, yh - 0.45, -2.5], [2.5, yh + 5.7, 2.5],
        material=helm_mat, detail="visor_face",
    )
    # Visor/cheek/chin sub-assembly deeply welded -0.55v into cranium
    asm.add_bone(f"{prefix}_visor_grp", [0.0, yh + 2.5, -2.3], parent="h_head")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ex0, ex1 = _xw(sgn, 0.55, 1.95)
        asm.add_cube(
            f"{prefix}_visor_grp", f"{prefix}_eye_{tag}",
            [ex0, yh + 2.25, -2.85], [ex1, yh + 3.2, -2.0],
            origin=[1.25 * sgn, yh + 2.7, -2.4], rotation=[0.0, 12.0 * sgn, -10.0 * sgn],
            material=gem_mat,
        )
        # Angled V-brow visor welded solidly onto upper cranium
        bx0, bx1 = _xw(sgn, 0.35, 3.05)
        asm.add_cube(
            f"{prefix}_visor_grp", f"{prefix}_brow_{tag}",
            [bx0, yh + 3.4, -3.45], [bx1, yh + 4.45, -2.05],
            origin=[1.7 * sgn, yh + 3.92, -2.75],
            rotation=[-14.0, 12.0 * sgn, -10.0 * sgn],
            material=plate_mat, detail="armor_trim",
        )
        # Beveled cheek/jaw guard welded solidly into cranium flanks
        cx0, cx1 = _xw(sgn, 2.15, 3.25)
        asm.add_cube(
            f"{prefix}_visor_grp", f"{prefix}_cheek_{tag}",
            [cx0, yh + 1.0, -1.95], [cx1, yh + 3.9, 1.45],
            origin=[2.7 * sgn, yh + 2.45, -0.25],
            rotation=[0.0, 12.0 * sgn, 8.0 * sgn],
            material=plate_mat,
        )
    # Pointed chin guard welded solidly into lower front cranium
    asm.add_cube(
        f"{prefix}_visor_grp", f"{prefix}_chin",
        [-1.5, yh + 0.15, -3.35], [1.5, yh + 1.6, -2.0],
        origin=[0.0, yh + 0.88, -2.65], rotation=[16.0, 0.0, 0.0],
        material=accent_mat,
    )
    # Crown band + concentric positive-inflate trim welded -0.6v into cranium top
    crown_bone = f"{prefix}_crown_grp"
    asm.add_bone(crown_bone, [0.0, yh + 5.6, 0.0], parent="h_head")
    asm.add_cube(
        crown_bone, f"{prefix}_crown_band",
        [-2.9, yh + 5.15, -2.9], [2.9, yh + 6.75, 2.9],
        material=accent_mat,
    )
    asm.add_inflate_trim(
        crown_bone, f"{prefix}_crown_trim",
        [-2.9, yh + 5.15, -2.9], [2.9, yh + 6.75, 2.9],
        inflate=0.20, material=accent_mat,
    )
    ridge_bone = f"{prefix}_ridge_grp"
    asm.add_bone(ridge_bone, [0.0, yh + 6.6, 0.0], parent=crown_bone)
    asm.add_cube(
        ridge_bone, f"{prefix}_crown_ridge",
        [-0.8, yh + 6.25, -2.0], [0.8, yh + 8.85, 2.2],
        origin=[0.0, yh + 7.55, 0.1], rotation=[-12.0, 0.0, 0.0],
        material=accent_mat,
    )
    # Curved 3-segment swept horns deeply welded at every socket with thick bronze/horn base
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        hb_bone = f"{prefix}_horn_base_grp_{tag}"
        asm.add_bone(hb_bone, [2.75 * sgn, yh + 6.2, -0.25], parent=crown_bone)
        h0x, h0x1 = _xw(sgn, 2.2, 3.85)
        asm.add_cube(
            hb_bone, f"{prefix}_horn_base_{tag}",
            [h0x, yh + 5.85, -1.05], [h0x1, yh + 8.45, 0.55],
            origin=[3.05 * sgn, yh + 6.5, -0.25],
            rotation=[-16.0, -14.0 * sgn, -22.0 * sgn],
            material=horn_mat,
        )
        hm_bone = f"{prefix}_horn_mid_grp_{tag}"
        asm.add_bone(hm_bone, [3.8 * sgn, yh + 8.0, 0.15], parent=hb_bone)
        h1x, h1x1 = _xw(sgn, 3.25, 4.55)
        asm.add_cube(
            hm_bone, f"{prefix}_horn_mid_{tag}",
            [h1x, yh + 7.55, -0.4], [h1x1, yh + 10.45, 0.9],
            origin=[3.9 * sgn, yh + 8.1, 0.25],
            rotation=[-24.0, -14.0 * sgn, -20.0 * sgn],
            material=horn_mat,
        )
        ht_bone = f"{prefix}_horn_tip_grp_{tag}"
        asm.add_bone(ht_bone, [4.6 * sgn, yh + 9.2, 0.65], parent=hm_bone)
        h2x, h2x1 = _xw(sgn, 4.1, 5.15)
        asm.add_cube(
            ht_bone, f"{prefix}_horn_tip_{tag}",
            [h2x, yh + 8.65, 0.15], [h2x1, yh + 11.25, 1.15],
            origin=[4.65 * sgn, yh + 9.2, 0.65],
            rotation=[-28.0, -14.0 * sgn, -18.0 * sgn],
            material=accent_mat,
        )
    if with_crest_wings:
        for tag, sgn in (("l", 1.0), ("r", -1.0)):
            cx0, cx1 = _xw(sgn, 1.35, 4.85)
            asm.add_cutout_plane(
                ridge_bone, f"{prefix}_crest_wing_{tag}",
                [cx0, yh + 6.45, -2.85], [cx1, yh + 11.05, -2.85],
                plane_axis="z", profile="kabuto_crescent", material=accent_mat,
                flip_u=(sgn < 0), thickness=0.05,
            )


def _add_armored_biped_legs(
    asm: obs.StudioAssembler,
    parent_bone: str,
    y_hip: float,
    hip_x: float,
    thigh_mat: str,
    greave_mat: str,
    accent_mat: str,
    boot_mat: str,
    prefix: str = "leg",
) -> None:
    """Build grounded 2-segment armored legs socketed cleanly into pelvis (feet y=0.0, 0/0 OBB)."""
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        cx = hip_x * sgn
        th = f"leg_{tag}_thigh"
        sh = f"leg_{tag}_shin"
        y_knee = round(y_hip * 0.62, 2)

        asm.add_bone(th, [cx, y_hip, 0.0], parent=parent_bone, rotation=[-5.0, 6.0 * sgn, 5.0 * sgn])
        asm.add_cube(
            th, f"{prefix}_thigh_{tag}",
            [cx - 2.25, y_knee - 0.3, -2.35], [cx + 2.25, y_hip + 0.3, 2.35],
            material=thigh_mat, detail="armor_plate",
        )
        # Outer bevel plate with clean clearance from thigh
        bx0, bx1 = (cx + 2.95, cx + 3.75) if sgn > 0 else (cx - 3.75, cx - 2.95)
        asm.add_cube(
            th, f"{prefix}_thigh_bevel_{tag}",
            [bx0, y_knee + 1.0, -1.75], [bx1, y_hip - 0.9, 1.75],
            origin=[cx + 3.35 * sgn, 0.5 * (y_knee + y_hip), 0.0],
            rotation=[0.0, 0.0, 16.0 * sgn],
            material=accent_mat,
        )
        asm.add_cube(
            th, f"{prefix}_knee_{tag}",
            [cx - 1.75, y_knee + 0.1, -3.85], [cx + 1.75, y_knee + 2.2, -2.95],
            origin=[cx, y_knee + 1.15, -3.4], rotation=[-16.0, 0.0, 0.0],
            material=accent_mat,
        )

        asm.add_bone(sh, [cx, y_knee, 0.0], parent=th, rotation=[7.0, 0.0, -4.0 * sgn])
        asm.add_cube(
            sh, f"{prefix}_greave_{tag}",
            [cx - 2.0, 3.15, -2.1], [cx + 2.0, y_knee + 0.85, 2.1],
            material=greave_mat, detail="armor_plate",
        )
        asm.add_cube(
            sh, f"{prefix}_greave_crest_{tag}",
            [cx - 1.15, 4.4, -3.65], [cx + 1.15, y_knee - 0.6, -2.9],
            origin=[cx, 0.5 * (4.4 + y_knee - 0.6), -3.25], rotation=[14.0, 0.0, 0.0],
            material=accent_mat,
        )
        asm.add_cube(
            sh, f"{prefix}_sabaton_{tag}",
            [cx - 2.55, 0.0, -3.95], [cx + 2.55, 2.95, 2.85],
            material=boot_mat, detail="armor_plate",
        )
        asm.add_cube(
            sh, f"{prefix}_toecap_{tag}",
            [cx - 1.85, 0.35, -5.55], [cx + 1.85, 1.95, -4.65],
            origin=[cx, 1.15, -5.1], rotation=[18.0, 0.0, 0.0],
            material=accent_mat,
        )


def _add_flowing_cape_3seg(
    asm: obs.StudioAssembler,
    parent_bone: str,
    y_top: float,
    z_back: float,
    upper_mat: str,
    mid_mat: str,
    hem_mat: str,
    accent_mat: str,
    emissive_hem: bool = False,
) -> None:
    """Build a 3-segment socketed flowing cape with 9+ alpha-cutout drapes and 0 air gaps."""
    asm.add_bone("cape_top", [0.0, y_top, z_back], parent=parent_bone, rotation=[-8.0, 0.0, 0.0])
    asm.add_cube(
        "cape_top", "cape_clasp",
        [-5.0, y_top - 1.0, z_back - 1.2], [5.0, y_top + 0.5, z_back + 0.7],
        material=accent_mat,
    )
    asm.add_cube(
        "cape_top", "cape_upper_panel",
        [-5.2, y_top - 8.4, z_back + 0.25], [5.2, y_top - 1.15, z_back + 1.15],
        material=upper_mat,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        cx0, cx1 = _xw(sgn, 6.2, 8.6)
        asm.add_cutout_plane(
            "cape_top", f"cape_mantle_{tag}",
            [cx0, y_top - 9.0, z_back + 0.9], [cx1, y_top - 0.8, z_back + 0.9],
            plane_axis="z", profile="tattered_shroud", material=upper_mat,
            origin=[7.4 * sgn, y_top - 4.9, z_back + 0.9],
            rotation=[14.0, -18.0 * sgn, 14.0 * sgn],
            flip_u=(sgn < 0), thickness=0.05,
        )

    y_mid = y_top - 8.0
    asm.add_bone("cape_mid", [0.0, y_mid, z_back + 0.7], parent="cape_top", rotation=[-6.0, 0.0, 0.0])
    asm.add_cube(
        "cape_mid", "cape_mid_panel",
        [-4.8, y_mid - 7.8, z_back + 0.4], [4.8, y_mid + 0.55, z_back + 1.0],
        material=mid_mat,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        mx0, mx1 = _xw(sgn, 5.7, 8.3)
        asm.add_cutout_plane(
            "cape_mid", f"cape_wing_mid_{tag}",
            [mx0, y_mid - 7.8, z_back + 1.0], [mx1, y_mid - 0.2, z_back + 1.0],
            plane_axis="z", profile="tattered_shroud", material=mid_mat,
            origin=[7.0 * sgn, y_mid - 4.0, z_back + 1.0],
            rotation=[18.0, -16.0 * sgn, 12.0 * sgn],
            flip_u=(sgn < 0), thickness=0.05,
        )

    y_hem = y_mid - 7.4
    asm.add_bone("cape_hem", [0.0, y_hem, z_back + 0.7], parent="cape_mid", rotation=[-6.0, 0.0, 0.0])
    asm.add_cube(
        "cape_hem", "cape_hem_bar",
        [-5.2, y_hem - 1.3, z_back + 0.2], [5.2, y_hem + 0.55, z_back + 1.2],
        material=accent_mat,
    )
    asm.add_cutout_plane(
        "cape_hem", "cape_tatter_l",
        [2.0, max(2.0, y_hem - 8.6), z_back + 0.7], [7.4, y_hem - 1.45, z_back + 0.7],
        plane_axis="z", profile="tattered_shroud", material=hem_mat,
        origin=[4.7, y_hem - 5.0, z_back + 0.7], rotation=[20.0, -14.0, 0.0],
        thickness=0.05,
    )
    asm.add_cutout_plane(
        "cape_hem", "cape_tatter_c",
        [-2.2, max(2.5, y_hem - 8.0), z_back + 1.05], [2.2, y_hem - 1.45, z_back + 1.05],
        plane_axis="z", profile="tattered_shroud", material=mid_mat,
        origin=[0.0, y_hem - 4.7, z_back + 1.05], rotation=[22.0, 0.0, 0.0],
        emissive_tip=emissive_hem, thickness=0.05,
    )
    asm.add_cutout_plane(
        "cape_hem", "cape_tatter_r",
        [-7.4, max(2.0, y_hem - 8.6), z_back + 0.7], [-2.0, y_hem - 1.45, z_back + 0.7],
        plane_axis="z", profile="tattered_shroud", material=hem_mat,
        origin=[-4.7, y_hem - 5.0, z_back + 0.7], rotation=[20.0, 14.0, 0.0],
        flip_u=True, thickness=0.05,
    )


def _add_vfx_radial_ring(
    asm: obs.StudioAssembler,
    bone_name: str,
    parent_bone: str,
    origin_xyz: Sequence[float],
    radius: float,
    y_plane: float,
    material: str,
    profile: str = "slash_crescent_ribbon",
    n_petals: int = 4,
    span_scale: float = 0.34,
    emissive_tip: bool = True,
) -> None:
    """Build a zero-overlap radial VFX shockwave ring cleanly outside the boss silhouette."""
    asm.add_bone(bone_name, list(origin_xyz), parent=parent_bone)
    ox, _, oz = float(origin_xyz[0]), float(origin_xyz[1]), float(origin_xyz[2])
    span = round(radius * span_scale, 2)
    for idx in range(n_petals):
        ang = (360.0 / float(n_petals)) * idx + 45.0
        rad = math.radians(ang)
        px = ox + math.sin(rad) * radius
        pz = oz + math.cos(rad) * radius
        y_off = y_plane + idx * 0.16
        asm.add_cutout_plane(
            bone_name,
            f"{bone_name}_arc_{idx + 1}",
            [px - span, y_off, pz - span * 0.42],
            [px + span, y_off, pz + span * 0.42],
            plane_axis="y",
            profile=profile,
            material=material,
            origin=[px, y_off, pz],
            rotation=[0.0, ang, 0.0],
            flip_u=(idx % 2 == 1),
            emissive_tip=emissive_tip,
            thickness=0.05,
        )


def _add_vfx_spire_chevron(
    asm: obs.StudioAssembler,
    bone_name: str,
    parent_bone: str,
    cx: float,
    y0: float,
    cz: float,
    width: float,
    height: float,
    material: str,
    profile: str = "vortex_flame_plume",
    tilt_x: float = 0.0,
    tilt_z: float = 0.0,
    emissive_tip: bool = True,
    flip_v: bool = False,
) -> None:
    """Build a 3D V-chevron VFX spire from two guaranteed non-intersecting thin alpha planes."""
    asm.add_bone(bone_name, [cx, y0, cz], parent=parent_bone)
    hw = width * 0.5
    sep = round(hw * math.sin(math.radians(22.5)) + 0.42, 3)
    asm.add_cutout_plane(
        bone_name, f"{bone_name}_blade_a",
        [cx - hw, y0, cz - sep], [cx + hw, y0 + height, cz - sep],
        plane_axis="z", profile=profile, material=material,
        origin=[cx, y0 + height * 0.5, cz - sep],
        rotation=[tilt_x, 22.5, tilt_z],
        flip_v=flip_v, emissive_tip=emissive_tip, thickness=0.05,
    )
    asm.add_cutout_plane(
        bone_name, f"{bone_name}_blade_b",
        [cx - hw, y0, cz + sep], [cx + hw, y0 + height, cz + sep],
        plane_axis="z", profile=profile, material=material,
        origin=[cx, y0 + height * 0.5, cz + sep],
        rotation=[tilt_x, -22.5, tilt_z],
        flip_u=True, flip_v=flip_v, emissive_tip=emissive_tip, thickness=0.05,
    )


def _biped_idle_tracks(
    vfx_bones: Sequence[str],
    pauldron_names: Tuple[str, str] = ("pauldron_l", "pauldron_r"),
    core_bone: Optional[str] = "chest_core",
    weapon_bone: Optional[str] = None,
    extra_tracks: Optional[AnimTracks] = None,
    has_cape: bool = True,
) -> AnimTracks:
    """Grounded breathing idle with full child-chain phase lag and zero VFX leaks."""
    tr: AnimTracks = {
        "pelvis": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (1.0, 2.5, 1.0), "catmullrom"),
            ("rotation", 1.2, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (-1.0, -2.5, -1.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.6, (0.0, 0.45, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, 0.05, 0.0), "catmullrom"),
            ("position", 1.8, (0.0, -0.32, 0.0), "catmullrom"),
            ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (-3.5, 3.2, 1.8), "catmullrom"),
            ("rotation", 1.32, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.92, (2.6, -3.2, -1.8), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "neck": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.84, (2.2, -2.5, 1.0), "catmullrom"),
            ("rotation", 1.44, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.04, (-1.8, 2.5, -1.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.96, (-4.5, -6.5, 2.0), "catmullrom"),
            ("rotation", 1.56, (1.5, 2.5, -1.0), "catmullrom"),
            ("rotation", 2.12, (-3.0, 6.0, -2.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        pauldron_names[0]: [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.84, (0.0, 0.0, -4.5), "catmullrom"),
            ("rotation", 1.44, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.04, (0.0, 0.0, 3.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        pauldron_names[1]: [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.84, (0.0, 0.0, 4.5), "catmullrom"),
            ("rotation", 1.44, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.04, (0.0, 0.0, -3.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.78, (-6.0, 0.0, 4.5), "catmullrom"),
            ("rotation", 1.38, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.98, (5.0, 0.0, -3.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.94, (-9.0, 0.0, 3.0), "catmullrom"),
            ("rotation", 1.54, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.12, (6.5, 0.0, -2.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.78, (5.5, 0.0, -4.5), "catmullrom"),
            ("rotation", 1.38, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.98, (-6.5, 0.0, 4.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.94, (8.0, 0.0, -3.0), "catmullrom"),
            ("rotation", 1.54, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.12, (-8.5, 0.0, 2.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    if core_bone:
        tr[core_bone] = [
            ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 0.85, (1.08, 1.08, 1.08), "catmullrom"),
            ("scale", 1.65, (0.96, 0.96, 0.96), "catmullrom"),
            ("scale", 2.4, (1.0, 1.0, 1.0), "catmullrom"),
        ]
    if weapon_bone:
        tr[weapon_bone] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.08, (6.5, 0.0, -3.0), "catmullrom"),
            ("rotation", 1.72, (-5.0, 0.0, 2.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
    if has_cape:
        tr["cape_top"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (8.5, 0.0, 2.5), "catmullrom"),
            ("rotation", 1.32, (1.5, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.92, (-5.5, 0.0, -2.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        tr["cape_mid"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (13.0, 0.0, 3.5), "catmullrom"),
            ("rotation", 1.5, (2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.08, (-8.5, 0.0, -3.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        tr["cape_hem"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.08, (17.5, 0.0, 4.5), "catmullrom"),
            ("rotation", 1.68, (3.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.24, (-11.0, 0.0, -4.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
    tr.update(_hide_vfx_tracks(vfx_bones, 2.4))
    if extra_tracks:
        tr.update(extra_tracks)
    return tr


def _biped_walk_tracks(
    vfx_bones: Sequence[str],
    pauldron_names: Tuple[str, str] = ("pauldron_l", "pauldron_r"),
    extra_tracks: Optional[AnimTracks] = None,
    has_cape: bool = True,
) -> AnimTracks:
    """Heavy boss stride cycle with pelvis weight shift, knee phase lag, and zero VFX."""
    tr: AnimTracks = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.35, (0.65, 1.1, 0.0), "catmullrom"),
            ("position", 0.7, (0.0, -0.3, 0.0), "catmullrom"),
            ("position", 1.05, (-0.65, 1.1, 0.0), "catmullrom"),
            ("position", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (4.0, -7.0, -3.0), "catmullrom"),
            ("rotation", 0.35, (2.0, 0.0, 3.0), "catmullrom"),
            ("rotation", 0.7, (4.0, 7.0, 3.0), "catmullrom"),
            ("rotation", 1.05, (2.0, 0.0, -3.0), "catmullrom"),
            ("rotation", 1.4, (4.0, -7.0, -3.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (5.0, 8.0, 2.5), "catmullrom"),
            ("rotation", 0.35, (7.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 0.7, (5.0, -8.0, -2.5), "catmullrom"),
            ("rotation", 1.05, (7.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 1.4, (5.0, 8.0, 2.5), "catmullrom"),
        ],
        "neck": [
            ("rotation", 0.0, (-1.5, -3.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (-1.5, 3.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (-1.5, -3.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (-3.0, -6.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (-5.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (-3.0, 6.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (-5.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (-3.0, -6.0, 0.0), "catmullrom"),
        ],
        pauldron_names[0]: [
            ("rotation", 0.0, (6.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 0.7, (-6.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 1.4, (6.0, 0.0, -4.0), "catmullrom"),
        ],
        pauldron_names[1]: [
            ("rotation", 0.0, (-6.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 0.7, (6.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 1.4, (-6.0, 0.0, 4.0), "catmullrom"),
        ],
        "leg_l_thigh": [
            ("rotation", 0.0, (-26.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (-26.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_shin": [
            ("rotation", 0.0, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (34.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (10.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_thigh": [
            ("rotation", 0.0, (24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (-26.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (24.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_shin": [
            ("rotation", 0.0, (34.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (34.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (22.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 0.35, (0.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 0.7, (-24.0, 0.0, 5.0), "catmullrom"),
            ("rotation", 1.05, (0.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 1.4, (22.0, 0.0, 4.0), "catmullrom"),
        ],
        "arm_l_fore": [
            ("rotation", 0.0, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.48, (-24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.84, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.18, (-24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (-12.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (-22.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 0.35, (0.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 0.7, (24.0, 0.0, -5.0), "catmullrom"),
            ("rotation", 1.05, (0.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 1.4, (-22.0, 0.0, -4.0), "catmullrom"),
        ],
        "arm_r_fore": [
            ("rotation", 0.0, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.48, (-24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.84, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.18, (-22.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (-10.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    if has_cape:
        tr["cape_top"] = [
            ("rotation", 0.0, (8.0, -3.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (14.0, 0.0, 2.5), "catmullrom"),
            ("rotation", 0.7, (8.0, 3.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (14.0, 0.0, -2.5), "catmullrom"),
            ("rotation", 1.4, (8.0, -3.0, 0.0), "catmullrom"),
        ]
        tr["cape_mid"] = [
            ("rotation", 0.0, (6.0, -4.0, 0.0), "catmullrom"),
            ("rotation", 0.48, (12.0, 0.0, 3.0), "catmullrom"),
            ("rotation", 0.82, (6.0, 4.0, 0.0), "catmullrom"),
            ("rotation", 1.18, (12.0, 0.0, -3.0), "catmullrom"),
            ("rotation", 1.4, (6.0, -4.0, 0.0), "catmullrom"),
        ]
        tr["cape_hem"] = [
            ("rotation", 0.0, (6.0, -5.0, 0.0), "catmullrom"),
            ("rotation", 0.58, (10.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 0.94, (6.0, 5.0, 0.0), "catmullrom"),
            ("rotation", 1.26, (10.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 1.4, (6.0, -5.0, 0.0), "catmullrom"),
        ]
    tr.update(_hide_vfx_tracks(vfx_bones, 1.4))
    if extra_tracks:
        tr.update(extra_tracks)
    return tr


def _biped_death_tracks(
    vfx_bones: Sequence[str],
    extra_tracks: Optional[AnimTracks] = None,
    has_cape: bool = True,
) -> AnimTracks:
    """Dramatic stagger, knee-drop, and forward-sideways collapse with zero VFX."""
    tr: AnimTracks = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.45, (0.0, -4.0, 2.0), "catmullrom"),
            ("position", 1.05, (0.0, -10.0, 6.0), "linear"),
            ("position", 1.8, (0.0, -10.8, 6.5), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-16.0, 12.0, -8.0), "catmullrom"),
            ("rotation", 1.05, (76.0, 18.0, -14.0), "linear"),
            ("rotation", 1.8, (82.0, 18.0, -16.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-20.0, 8.0, -6.0), "catmullrom"),
            ("rotation", 1.15, (28.0, 10.0, -8.0), "catmullrom"),
            ("rotation", 1.8, (32.0, 10.0, -8.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.5, (-28.0, -12.0, 10.0), "catmullrom"),
            ("rotation", 1.25, (38.0, 16.0, -18.0), "catmullrom"),
            ("rotation", 1.8, (42.0, 18.0, -20.0), "catmullrom"),
        ],
        "leg_l_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-52.0, 0.0, 10.0), "catmullrom"),
            ("rotation", 1.15, (-22.0, 0.0, 16.0), "catmullrom"),
            ("rotation", 1.8, (-18.0, 0.0, 18.0), "catmullrom"),
        ],
        "leg_l_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (76.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.15, (42.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (36.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-46.0, 0.0, -12.0), "catmullrom"),
            ("rotation", 1.15, (-16.0, 0.0, -14.0), "catmullrom"),
            ("rotation", 1.8, (-14.0, 0.0, -16.0), "catmullrom"),
        ],
        "leg_r_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (70.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.15, (34.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (30.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.5, (-34.0, 0.0, 42.0), "catmullrom"),
            ("rotation", 1.25, (-72.0, 18.0, 56.0), "catmullrom"),
            ("rotation", 1.8, (-76.0, 20.0, 58.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.5, (-28.0, 0.0, -45.0), "catmullrom"),
            ("rotation", 1.25, (-68.0, -22.0, -58.0), "catmullrom"),
            ("rotation", 1.8, (-72.0, -24.0, -60.0), "catmullrom"),
        ],
    }
    if has_cape:
        tr["cape_top"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.35, (-14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (-18.0, 0.0, 0.0), "catmullrom"),
        ]
        tr["cape_mid"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (36.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.45, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (-14.0, 0.0, 0.0), "catmullrom"),
        ]
        tr["cape_hem"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (42.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.55, (-6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (-10.0, 0.0, 0.0), "catmullrom"),
        ]
    tr.update(_hide_vfx_tracks(vfx_bones, 1.8))
    if extra_tracks:
        tr.update(extra_tracks)
    return tr


# ---------------------------------------------------------------------------
# Boss 1: Abyssal Sovereign Boss (SIG-04: abyssal_cataclysm_ground_impale)
# ---------------------------------------------------------------------------


def build_abyssal_sovereign_boss(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """De-boxified dark-obsidian Sovereign with V-tapered cuirass & SIG-04 vertical impale."""
    asm = obs.StudioAssembler(
        "abyssal_sovereign_boss",
        accent_material="royal_gold",
        gem_material="amethyst_glow",
        palette_override=palette_override,
        use_physics_anim=False,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-14.0, 0.0, -14.0], [14.0, 52.0, 14.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 23.0, 0.0], parent="root")

    # Pelvis + angled flared hip tassets + front loincloth tabard
    asm.add_bone("pelvis", [0.0, 17.2, 0.0], parent="root")
    asm.add_cube("pelvis", "pelvis_core", [-4.6, 15.6, -2.9], [4.6, 17.6, 2.9], material="obsidian", detail="armor_plate")
    asm.add_inflate_trim("pelvis", "pelvis_trim", [-4.6, 15.6, -2.9], [4.6, 17.6, 2.9], inflate=0.22, material="royal_gold")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        tx0, tx1 = _xw(sgn, 5.4, 6.7)
        asm.add_cube(
            "pelvis", f"tasset_upper_{tag}",
            [tx0, 13.0, -2.7], [tx1, 17.3, 2.7],
            origin=[5.6 * sgn, 17.1, 0.0], rotation=[0.0, 0.0, 22.0 * sgn],
            material="abyssal_plate", detail="armor_trim",
        )
        asm.add_cutout_plane(
            "pelvis", f"tasset_drape_{tag}",
            [7.3 * sgn, 8.2, -2.2], [7.3 * sgn, 12.9, 2.2],
            plane_axis="x", profile="tattered_shroud", material="dark_cloak",
            origin=[7.3 * sgn, 12.9, 0.0], rotation=[0.0, 0.0, 18.0 * sgn],
            thickness=0.05,
        )
    asm.add_cutout_plane(
        "pelvis", "tabard_front",
        [-2.2, 8.8, -4.2], [2.2, 15.8, -4.2],
        plane_axis="z", profile="tattered_shroud", material="crimson_cloth",
        origin=[0.0, 15.8, -4.2], rotation=[16.0, 0.0, 0.0],
        thickness=0.05,
    )

    _add_armored_biped_legs(
        asm, "pelvis", y_hip=16.0, hip_x=4.1,
        thigh_mat="obsidian", greave_mat="abyssal_plate",
        accent_mat="royal_gold", boot_mat="dark_steel", prefix="sov",
    )
    _add_chamfered_v_torso(
        asm, "pelvis", y_waist=17.4,
        plate_mat="abyssal_plate", dark_mat="obsidian",
        accent_mat="royal_gold", cloth_mat="velvet",
        gem_mat="amethyst_glow", prefix="sov",
    )
    _add_flowing_cape_3seg(
        asm, "torso", y_top=31.0, z_back=4.7,
        upper_mat="dark_cloak", mid_mat="velvet", hem_mat="dark_cloak",
        accent_mat="royal_gold", emissive_hem=False,
    )
    _add_sculpted_horned_helm(
        asm, "torso", y_neck=30.8,
        helm_mat="obsidian", plate_mat="abyssal_plate",
        accent_mat="royal_gold", horn_mat="bronze_dark",
        gem_mat="amethyst_glow", prefix="sov",
    )

    # Curved multi-layer pauldrons with thickened bronze-to-gold horns + socketed articulated arms
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        _add_curved_pauldron(
            asm, f"pauldron_{tag}", "torso", sgn, shx=8.2 * sgn, shy=29.8,
            plate_mat="abyssal_plate", accent_mat="royal_gold",
            horn_mat="bronze_dark", drape_mat="velvet", prefix="sov_pld",
        )
        up = f"arm_{tag}_upper"
        fo = f"arm_{tag}_fore"
        asm.add_bone(up, [8.6 * sgn, 26.8, 0.0], parent="torso", rotation=[10.0, 0.0, 14.0 * sgn])
        jx0, jx1 = _xw(sgn, 2.2, 7.6)
        asm.add_cube(up, f"arm_socket_{tag}", [jx0, 25.0, -1.35], [jx1, 27.2, 1.35], material="obsidian")
        ux0, ux1 = _xw(sgn, 8.9, 11.4)
        asm.add_cube(
            up, f"bicep_{tag}", [ux0, 19.6, -1.75], [ux1, 26.4, 1.75],
            origin=[10.15 * sgn, 23.0, 0.0], rotation=[0.0, 0.0, 12.0 * sgn],
            material="abyssal_plate", detail="armor_plate",
        )

        asm.add_bone(fo, [10.1 * sgn, 19.8, 0.0], parent=up, rotation=[-18.0, 0.0, -6.0 * sgn])
        fx0, fx1 = _xw(sgn, 8.6, 11.6)
        asm.add_cube(fo, f"vambrace_{tag}", [fx0, 14.6, -1.85], [fx1, 20.5, 1.85], material="dark_steel", detail="armor_plate")
        asm.add_cube(fo, f"vambrace_cuff_base_{tag}", [fx0, 12.7, -1.85], [fx1, 14.3, 1.85], material="dark_steel")
        asm.add_inflate_trim(fo, f"vambrace_cuff_{tag}", [fx0, 12.7, -1.85], [fx1, 14.3, 1.85], inflate=0.22, material="royal_gold")
        gx0, gx1 = _xw(sgn, 8.9, 11.3)
        asm.add_cube(
            fo, f"gauntlet_fist_{tag}", [gx0, 9.7, -1.55], [gx1, 12.1, 1.55],
            origin=[10.1 * sgn, 10.9, 0.0], rotation=[-12.0, 0.0, 0.0],
            material="obsidian",
        )

    # Colossal Rune Greatsword poised in regal vertical-diagonal right-hand guard stance (zero thigh/crotch clip)
    asm.add_bone("greatsword", [-10.1, 10.7, -1.6], parent="arm_r_fore", rotation=[78.0, 22.0, 14.0])
    asm.add_cube("greatsword", "gs_pommel", [-10.9, 9.8, 2.2], [-9.3, 11.4, 3.8], origin=[-10.1, 10.6, 3.0], rotation=[0.0, 0.0, 45.0], material="royal_gold")
    asm.add_cube("greatsword", "gs_grip", [-10.65, 10.1, -2.0], [-9.55, 11.2, 2.0], material="velvet")
    asm.add_cube("greatsword", "gs_guard_c", [-13.1, 9.7, -3.35], [-7.1, 11.5, -2.2], material="royal_gold")
    asm.add_cube("greatsword", "gs_guard_l", [-6.6, 10.1, -4.75], [-5.5, 11.2, -3.15], origin=[-6.05, 10.65, -3.95], rotation=[0.0, -24.0, 0.0], material="royal_gold")
    asm.add_cube("greatsword", "gs_guard_r", [-14.7, 10.1, -4.75], [-13.6, 11.2, -3.15], origin=[-14.15, 10.65, -3.95], rotation=[0.0, 24.0, 0.0], material="royal_gold")
    asm.add_cube("greatsword", "gs_blade_base", [-11.8, 10.1, -13.2], [-8.4, 11.1, -3.55], material="dark_steel", detail="rune_metal")
    asm.add_cube("greatsword", "gs_blade_rune", [-10.8, 9.85, -21.2], [-9.4, 11.35, -13.4], material="amethyst_glow", detail="magma_core")
    asm.add_cube("greatsword", "gs_blade_mid", [-11.35, 10.15, -23.6], [-8.85, 11.05, -21.4], material="abyssal_plate")
    asm.add_cube("greatsword", "gs_blade_taper", [-10.95, 10.22, -26.0], [-9.25, 10.98, -23.7], material="dark_steel")
    asm.add_cube("greatsword", "gs_blade_apex", [-10.55, 10.30, -28.2], [-9.65, 10.90, -26.1], material="abyssal_plate")
    asm.add_cube("greatsword", "gs_blade_point", [-10.28, 10.40, -29.8], [-9.92, 10.80, -28.3], material="royal_gold")
    asm.add_cutout_plane(
        "greatsword", "gs_blade_edge_l",
        [-8.2, 10.6, -23.8], [-6.8, 10.6, -5.2],
        plane_axis="y", profile="blade_razor_edge", material="abyssal_plate",
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "greatsword", "gs_blade_edge_r",
        [-13.4, 10.6, -23.8], [-12.0, 10.6, -5.2],
        plane_axis="y", profile="blade_razor_edge", material="abyssal_plate",
        flip_u=True, emissive_tip=True, thickness=0.05,
    )
    asm.add_bone("ef_sword_tip", [-10.1, 10.6, -30.0], parent="greatsword")

    # Signature VFX: Radial Violet-Obsidian Ground Fissure + 4 Tapered Multi-Tier Void Spires
    _add_vfx_radial_ring(
        asm, "vfx_fissure_ring", "root", [0.0, 0.7, 0.0],
        radius=15.5, y_plane=0.7, material="obsidian",
        profile="slash_crescent_ribbon", n_petals=4, span_scale=0.30, emissive_tip=True,
    )
    ob_specs = [
        ("vfx_obelisk_1", -15.5, -14.5, -14.0, 20.0),
        ("vfx_obelisk_2", 15.5, -14.5, -14.0, -20.0),
        ("vfx_obelisk_3", -17.5, 6.5, 14.0, 22.0),
        ("vfx_obelisk_4", 17.5, 6.5, 14.0, -22.0),
    ]
    for ob_name, ox, oz, tx, tz in ob_specs:
        asm.add_bone(ob_name, [ox, 0.4, oz], parent="root", rotation=[tx, 0.0, tz])
        for tier_idx, (ty0, ty1, tw, tmat, em_tip) in enumerate((
            (0.4, 6.8, 1.35, "obsidian", False),
            (6.95, 12.6, 0.85, "abyssal_plate", True),
            (12.75, 16.4, 0.45, "amethyst_glow", True),
        )):
            sep = round(tw * 0.45 + 0.24, 3)
            asm.add_cutout_plane(
                ob_name, f"{ob_name}_t{tier_idx}_a",
                [ox - tw, ty0, oz - sep], [ox + tw, ty1, oz - sep],
                plane_axis="z", profile="vortex_flame_plume", material=tmat,
                origin=[ox, ty0, oz - sep], rotation=[0.0, 20.0, 0.0],
                emissive_tip=em_tip, thickness=0.05,
            )
            asm.add_cutout_plane(
                ob_name, f"{ob_name}_t{tier_idx}_b",
                [ox - tw, ty0, oz + sep], [ox + tw, ty1, oz + sep],
                plane_axis="z", profile="vortex_flame_plume", material=tmat,
                origin=[ox, ty0, oz + sep], rotation=[0.0, -20.0, 0.0],
                flip_u=True, emissive_tip=em_tip, thickness=0.05,
            )

    vfx_bones = ["vfx_fissure_ring", "vfx_obelisk_1", "vfx_obelisk_2", "vfx_obelisk_3", "vfx_obelisk_4"]

    # 1. idle (2.4s)
    asm.add_animation("idle", "loop", 2.4, _biped_idle_tracks(vfx_bones, weapon_bone="greatsword"))
    # 2. walk (1.4s)
    asm.add_animation("walk", "loop", 1.4, _biped_walk_tracks(vfx_bones))

    # 3. attack = SIG-04: abyssal_cataclysm_ground_impale (3.0s)
    atk: AnimTracks = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.85, (0.0, 11.0, -3.0), "catmullrom"),
            ("position", 1.25, (0.0, -1.2, 6.5), "linear"),
            ("position", 2.15, (0.0, -1.2, 6.5), "catmullrom"),
            ("position", 2.65, (0.0, 1.5, 2.0), "catmullrom"),
            ("position", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (-14.0, -16.0, 0.0), "catmullrom"),
            ("rotation", 1.25, (14.0, 10.0, 0.0), "linear"),
            ("rotation", 1.75, (14.0, 10.0, 4.0), "catmullrom"),
            ("rotation", 2.15, (12.0, 8.0, -4.0), "catmullrom"),
            ("rotation", 2.65, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (-14.0, -12.0, 0.0), "catmullrom"),
            ("rotation", 1.25, (18.0, 8.0, 0.0), "linear"),
            ("rotation", 2.15, (15.0, 6.0, 3.0), "catmullrom"),
            ("rotation", 2.6, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "neck": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.92, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.32, (-8.0, 0.0, 0.0), "linear"),
            ("rotation", 2.68, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.0, (-16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.38, (-16.0, 0.0, 0.0), "linear"),
            ("rotation", 2.2, (-14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.72, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "pauldron_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.94, (0.0, 0.0, -18.0), "catmullrom"),
            ("rotation", 1.34, (0.0, 0.0, 14.0), "linear"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "pauldron_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.94, (0.0, 0.0, 18.0), "catmullrom"),
            ("rotation", 1.34, (0.0, 0.0, -14.0), "linear"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (18.0, 0.0, 10.0), "catmullrom"),
            ("rotation", 1.25, (-38.0, 0.0, 12.0), "linear"),
            ("rotation", 2.15, (-36.0, 0.0, 12.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.94, (28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.34, (48.0, 0.0, -6.0), "linear"),
            ("rotation", 2.22, (46.0, 0.0, -6.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (16.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 1.25, (18.0, 0.0, -12.0), "linear"),
            ("rotation", 2.15, (16.0, 0.0, -12.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.94, (22.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.34, (36.0, 0.0, 6.0), "linear"),
            ("rotation", 2.22, (34.0, 0.0, 6.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (-54.0, 32.0, 24.0), "catmullrom"),
            ("rotation", 1.25, (-56.0, -14.0, 28.0), "linear"),
            ("rotation", 2.15, (-52.0, -12.0, 26.0), "catmullrom"),
            ("rotation", 2.65, (-24.0, -10.0, 42.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.98, (-34.0, 18.0, 0.0), "catmullrom"),
            ("rotation", 1.36, (-20.0, 0.0, 0.0), "linear"),
            ("rotation", 2.28, (-22.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.62, (-76.0, -10.0, -34.0), "catmullrom"),
            ("rotation", 1.15, (-108.0, -8.0, -38.0), "catmullrom"),
            ("rotation", 1.62, (-46.0, 14.0, -24.0), "linear"),
            ("rotation", 2.30, (-44.0, 14.0, -22.0), "catmullrom"),
            ("rotation", 2.70, (-24.0, 8.0, -28.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.70, (-14.0, 0.0, 8.0), "catmullrom"),
            ("rotation", 1.20, (-14.0, 0.0, 12.0), "catmullrom"),
            ("rotation", 1.68, (14.0, 0.0, -6.0), "linear"),
            ("rotation", 2.34, (12.0, 0.0, -6.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "greatsword": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (14.0, 16.0, 24.0), "catmullrom"),
            ("rotation", 1.18, (22.0, 22.0, 34.0), "catmullrom"),
            ("rotation", 1.68, (86.0, -16.0, -8.0), "linear"),
            ("rotation", 2.34, (82.0, -16.0, -8.0), "catmullrom"),
            ("rotation", 2.74, (20.0, -6.0, -4.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "cape_top": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.92, (16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.34, (4.0, 0.0, 0.0), "linear"),
            ("rotation", 2.22, (6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "cape_mid": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.04, (12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.48, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.34, (5.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "cape_hem": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.16, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.62, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.46, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "chest_core": [
            ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 1.32, (1.35, 1.35, 1.35), "linear"),
            ("scale", 2.2, (1.28, 1.28, 1.28), "catmullrom"),
            ("scale", 3.0, (1.0, 1.0, 1.0), "catmullrom"),
        ],
        "vfx_fissure_ring": _pulse_vfx_track(
            1.22, 1.38, 2.2, 2.55, 3.0,
            peak_scale=(1.4, 1.15, 1.4),
            rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, 180.0, 0.0),
        ),
        "vfx_obelisk_1": _pulse_vfx_track(1.26, 1.42, 2.18, 2.52, 3.0, peak_scale=(1.35, 1.55, 1.35), pos_start=(0.0, -7.0, 0.0), pos_peak=(0.0, 2.0, 0.0)),
        "vfx_obelisk_2": _pulse_vfx_track(1.34, 1.50, 2.22, 2.56, 3.0, peak_scale=(1.35, 1.55, 1.35), pos_start=(0.0, -7.0, 0.0), pos_peak=(0.0, 2.0, 0.0)),
        "vfx_obelisk_3": _pulse_vfx_track(1.42, 1.58, 2.26, 2.60, 3.0, peak_scale=(1.25, 1.45, 1.25), pos_start=(0.0, -7.0, 0.0), pos_peak=(0.0, 1.5, 0.0)),
        "vfx_obelisk_4": _pulse_vfx_track(1.50, 1.66, 2.30, 2.64, 3.0, peak_scale=(1.25, 1.45, 1.25), pos_start=(0.0, -7.0, 0.0), pos_peak=(0.0, 1.5, 0.0)),
    }
    asm.add_animation("attack", "once", 3.0, atk)

    # 4. skill_cast = Abyssal Void Dominion (2.8s - regal levitating invocation, zero helicopter spin)
    cast: AnimTracks = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.7, (0.0, 8.5, 0.0), "catmullrom"),
            ("position", 1.8, (0.0, 9.5, 0.0), "catmullrom"),
            ("position", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (-10.0, -24.0, 0.0), "catmullrom"),
            ("rotation", 1.85, (-12.0, 24.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (-16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.9, (-18.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (-108.0, 0.0, 34.0), "catmullrom"),
            ("rotation", 1.9, (-104.0, 0.0, 38.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (-108.0, 0.0, -34.0), "catmullrom"),
            ("rotation", 1.9, (-104.0, 0.0, -38.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_fissure_ring": _pulse_vfx_track(0.65, 0.95, 2.05, 2.55, 2.8, peak_scale=(1.45, 1.0, 1.45), rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, -360.0, 0.0)),
        "vfx_obelisk_1": _pulse_vfx_track(0.8, 1.05, 2.0, 2.45, 2.8, peak_scale=(1.15, 1.3, 1.15)),
        "vfx_obelisk_2": _pulse_vfx_track(0.8, 1.05, 2.0, 2.45, 2.8, peak_scale=(1.15, 1.3, 1.15)),
        "vfx_obelisk_3": _pulse_vfx_track(0.8, 1.05, 2.0, 2.45, 2.8, peak_scale=(1.15, 1.3, 1.15)),
        "vfx_obelisk_4": _pulse_vfx_track(0.8, 1.05, 2.0, 2.45, 2.8, peak_scale=(1.15, 1.3, 1.15)),
    }
    asm.add_animation("skill_cast", "once", 2.8, cast)
    # 5. death (1.8s)
    asm.add_animation("death", "hold_on_last_frame", 1.8, _biped_death_tracks(vfx_bones))
    return asm


# ---------------------------------------------------------------------------
# Boss 2: Soul Reaper Wraith (SIG-06: phantom_sink_reap_vortex)
# ---------------------------------------------------------------------------


def build_soul_reaper_wraith(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """De-boxified hooded ribcage Wraith with tattered shroud wisps & SIG-06 720-deg cyclone."""
    asm = obs.StudioAssembler(
        "soul_reaper_wraith",
        accent_material="mithril_silver",
        gem_material="teal_glow",
        palette_override=palette_override,
        use_physics_anim=False,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-12.0, 0.0, -12.0], [12.0, 48.0, 12.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 24.0, 0.0], parent="root")

    # Floating spectral ribcage torso (ZERO square torso!)
    asm.add_bone("body", [0.0, 20.0, 0.0], parent="root", rotation=[6.0, 0.0, 0.0])
    asm.add_cube("body", "spine_sacrum", [-1.6, 17.6, -1.4], [1.6, 22.8, 1.4], material="bone")
    asm.add_cube("body", "spine_thoracic", [-1.5, 23.1, -1.35], [1.5, 29.8, 1.35], material="bone")
    asm.add_cube("body", "spine_clavicle", [-4.4, 30.1, -1.9], [4.4, 31.6, 1.9], material="wraith_shroud")
    asm.add_inflate_trim("body", "collar_trim", [-4.4, 30.1, -1.9], [4.4, 31.6, 1.9], inflate=0.22, material="mithril_silver")

    # 3 Pairs of Curved Skeletal Ribs wrapping recessed glowing soul phylactery heart
    rib_ys = [23.6, 26.2, 28.6]
    rib_ws = [4.5, 5.2, 5.6]
    for idx, (ry, rw) in enumerate(zip(rib_ys, rib_ws)):
        for tag, sgn in (("l", 1.0), ("r", -1.0)):
            fx0, fx1 = _xw(sgn, 2.0, rw)
            asm.add_cube(
                "body", f"rib_front_{idx + 1}_{tag}",
                [fx0, ry - 0.5, -3.55], [fx1, ry + 0.5, -2.35],
                origin=[(2.0 + rw) * 0.5 * sgn, ry, -2.95],
                rotation=[0.0, 22.0 * sgn, -14.0 * sgn],
                material="bone",
            )
            sx0, sx1 = _xw(sgn, rw - 0.4, rw + 0.65)
            asm.add_cube(
                "body", f"rib_side_{idx + 1}_{tag}",
                [sx0, ry - 0.45, -1.35], [sx1, ry + 0.45, 2.0],
                origin=[(rw + 0.1) * sgn, ry, 0.3],
                rotation=[0.0, -16.0 * sgn, -12.0 * sgn],
                material="bone",
            )

    # Recessed glowing teal soul-fire phylactery heart inside ribcage
    asm.add_bone("soul_heart", [0.0, 26.2, -1.4], parent="body")
    asm.add_cube(
        "soul_heart", "heart_crystal",
        [-1.15, 24.7, -2.55], [1.15, 27.7, -0.25],
        origin=[0.0, 26.2, -1.4], rotation=[18.0, 45.0, 22.0],
        material="teal_glow", detail="magma_core",
    )
    asm.add_bone("ef_soul_heart", [0.0, 26.2, -2.8], parent="soul_heart")

    # Sculpted curved spectral shoulder cowl + tattered mantle wisps (clean clearance from clavicle & head!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        mx0, mx1 = _xw(sgn, 5.75, 9.6)
        asm.add_cube(
            "body", f"cowl_shoulder_{tag}",
            [mx0, 30.6, -2.7], [mx1, 32.4, 2.7],
            origin=[7.65 * sgn, 31.5, 0.0], rotation=[0.0, 14.0 * sgn, -26.0 * sgn],
            material="wraith_shroud",
        )
        asm.add_cutout_plane(
            "body", f"mantle_wisp_{tag}",
            [11.4 * sgn, 21.0, -2.2], [11.4 * sgn, 29.4, 2.2],
            plane_axis="x", profile="tattered_shroud", material="dark_cloak",
            origin=[11.4 * sgn, 29.4, 0.0], rotation=[0.0, 0.0, 16.0 * sgn],
            thickness=0.05,
        )

    # 3-Tier Flowing Tattered Spectral Shroud Skirt (13 alpha-cutout wisps, 0 overlap!)
    asm.add_bone("shroud_upper", [0.0, 18.2, 0.0], parent="body", rotation=[6.0, 0.0, 0.0])
    asm.add_cube("shroud_upper", "shroud_belt", [-2.9, 16.9, -2.1], [2.9, 18.7, 2.1], material="wraith_shroud")
    asm.add_inflate_trim("shroud_upper", "shroud_belt_trim", [-2.9, 16.9, -2.1], [2.9, 18.7, 2.1], inflate=0.20, material="mithril_silver")
    for idx, ang in enumerate((0.0, 60.0, 120.0, 180.0, 240.0, 300.0)):
        rad = math.radians(ang)
        r_rad = 5.1
        px = math.sin(rad) * r_rad
        pz = math.cos(rad) * r_rad
        asm.add_cutout_plane(
            "shroud_upper", f"shroud_tier1_{idx + 1}",
            [px - 1.6, 10.6, pz], [px + 1.6, 16.5, pz],
            plane_axis="z", profile="tattered_shroud", material="wraith_shroud",
            origin=[px, 16.5, pz], rotation=[16.0, ang, 0.0],
            flip_u=(idx % 2 == 1), thickness=0.05,
        )

    asm.add_bone("shroud_mid", [0.0, 12.6, 0.2], parent="shroud_upper", rotation=[8.0, 0.0, 0.0])
    asm.add_cube("shroud_mid", "shroud_core_mid", [-1.9, 11.4, -1.4], [1.9, 17.0, 1.4], material="dark_cloak")
    for idx, ang in enumerate((30.0, 120.0, 210.0, 300.0)):
        rad = math.radians(ang)
        r_rad = 5.4
        px = math.sin(rad) * r_rad
        pz = math.cos(rad) * r_rad
        asm.add_cutout_plane(
            "shroud_mid", f"shroud_tier2_{idx + 1}",
            [px - 2.1, 4.8, pz], [px + 2.1, 10.6, pz],
            plane_axis="z", profile="tattered_shroud", material="dark_cloak",
            origin=[px, 10.6, pz], rotation=[20.0, ang, 0.0],
            thickness=0.05,
        )

    asm.add_bone("shroud_hem", [0.0, 7.2, 0.4], parent="shroud_mid", rotation=[10.0, 0.0, 0.0])
    asm.add_cube("shroud_hem", "shroud_core_hem", [-1.4, 5.4, -1.0], [1.4, 11.2, 1.0], material="wraith_shroud")
    for idx, ang in enumerate((0.0, 120.0, 240.0)):
        rad = math.radians(ang)
        r_rad = 4.6
        px = math.sin(rad) * r_rad
        pz = math.cos(rad) * r_rad
        asm.add_cutout_plane(
            "shroud_hem", f"shroud_tier3_{idx + 1}",
            [px - 1.8, 1.4, pz], [px + 1.8, 6.2, pz],
            plane_axis="z", profile="tattered_shroud", material="dark_cloak",
            origin=[px, 6.2, pz], rotation=[24.0, ang, 0.0],
            emissive_tip=True, thickness=0.05,
        )

    # Curved Wraith Hood & Horned Skeletal Skull (compact cranium <= 6.5% volume, 0 overlap!)
    asm.add_bone("neck", [0.0, 31.6, 0.0], parent="body")
    asm.add_cube("neck", "neck_vertebrae", [-1.3, 31.0, -1.3], [1.3, 33.4, 1.3], material="bone")

    asm.add_bone("h_head", [0.0, 33.2, 0.0], parent="neck", rotation=[6.0, 0.0, 0.0])
    asm.add_cube("h_head", "wraith_skull", [-2.1, 33.0, -2.1], [2.1, 37.8, 2.0], material="bone", detail="visor_face")
    asm.add_cube("h_head", "wraith_jaw", [-1.5, 32.0, -3.1], [1.5, 33.1, -2.25], origin=[0.0, 32.55, -2.65], rotation=[14.0, 0.0, 0.0], material="bone")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ex0, ex1 = _xw(sgn, 0.45, 1.65)
        asm.add_cube("h_head", f"soul_eye_{tag}", [ex0, 34.9, -2.85], [ex1, 35.85, -2.35], origin=[1.05 * sgn, 35.4, -2.6], rotation=[0.0, 12.0 * sgn, -12.0 * sgn], material="teal_glow")
        hx0, hx1 = _xw(sgn, 3.35, 4.25)
        asm.add_cube("h_head", f"hood_cheek_{tag}", [hx0, 33.2, -2.4], [hx1, 38.0, 2.1], origin=[3.8 * sgn, 35.6, -0.15], rotation=[0.0, 18.0 * sgn, 12.0 * sgn], material="wraith_shroud")
        ha_bone = f"wraith_horn_a_grp_{tag}"
        hb_bone = f"wraith_horn_b_grp_{tag}"
        asm.add_bone(ha_bone, [3.3 * sgn, 38.0, -0.2], parent="h_head")
        hr0, hr1 = _xw(sgn, 2.75, 4.15)
        asm.add_cube(ha_bone, f"wraith_horn_a_{tag}", [hr0, 37.5, -0.95], [hr1, 41.0, 0.55], origin=[3.45 * sgn, 38.2, -0.2], rotation=[-18.0, -14.0 * sgn, -24.0 * sgn], material="dark_steel")
        asm.add_bone(hb_bone, [4.25 * sgn, 40.3, 0.2], parent=ha_bone)
        ht0, ht1 = _xw(sgn, 3.75, 4.9)
        asm.add_cube(hb_bone, f"wraith_horn_b_{tag}", [ht0, 39.8, -0.3], [ht1, 42.9, 0.85], origin=[4.32 * sgn, 40.5, 0.25], rotation=[-26.0, -14.0 * sgn, -22.0 * sgn], material="teal_glow")
    asm.add_cube("h_head", "hood_brow_peak", [-2.9, 38.5, -4.1], [2.9, 39.8, -2.35], origin=[0.0, 39.15, -3.2], rotation=[-20.0, 0.0, 0.0], material="wraith_shroud")
    asm.add_cube("h_head", "hood_crown_rear", [-2.7, 38.6, -1.6], [2.7, 40.3, 3.0], origin=[0.0, 39.45, 0.7], rotation=[18.0, 0.0, 0.0], material="dark_cloak")
    asm.add_cube("h_head", "hood_tail_tip", [-1.9, 36.2, 3.6], [1.9, 39.0, 5.8], origin=[0.0, 37.6, 4.7], rotation=[34.0, 0.0, 0.0], material="wraith_shroud")

    # Skeletal Articulated Arms + Tattered Sleeve Drapes (clean clearance from mantle wisps)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        up = f"arm_{tag}_upper"
        fo = f"arm_{tag}_fore"
        up_rot = [10.0, 0.0, -16.0] if sgn < 0 else [12.0, 0.0, 16.0]
        fo_rot = [-18.0, 0.0, 6.0] if sgn < 0 else [-20.0, 0.0, -8.0]
        asm.add_bone(up, [7.6 * sgn, 29.0, 0.0], parent="body", rotation=up_rot)
        jx0, jx1 = _xw(sgn, 5.2, 7.25)
        asm.add_cube(up, f"wraith_sh_joint_{tag}", [jx0, 27.6, -1.1], [jx1, 29.6, 1.1], material="mithril_silver")
        ux0, ux1 = _xw(sgn, 8.2, 9.9)
        asm.add_cube(up, f"humerus_{tag}", [ux0, 21.4, -1.05], [ux1, 28.4, 1.05], origin=[9.05 * sgn, 24.9, 0.0], rotation=[0.0, 0.0, 12.0 * sgn], material="bone")

        asm.add_bone(fo, [9.05 * sgn, 21.6, 0.0], parent=up, rotation=fo_rot)
        fx0, fx1 = _xw(sgn, 8.0, 10.1)
        asm.add_cube(fo, f"forearm_bone_{tag}", [fx0, 16.8, -1.15], [fx1, 22.1, 1.15], material="bone")
        asm.add_cube(fo, f"bracer_base_{tag}", [fx0, 14.8, -1.15], [fx1, 16.4, 1.15], material="dark_steel")
        asm.add_inflate_trim(fo, f"bracer_trim_{tag}", [fx0, 14.8, -1.15], [fx1, 16.4, 1.15], inflate=0.22, material="mithril_silver")
        asm.add_cutout_plane(
            fo, f"sleeve_fore_{tag}",
            [10.8 * sgn, 11.6, -2.0], [10.8 * sgn, 19.4, 2.0],
            plane_axis="x", profile="tattered_shroud", material="dark_cloak",
            thickness=0.05,
        )

    # Crescent Soul-Scythe offset cleanly outward (+3.5v) in right hand (vertical reaper stance, zero ribcage clip)
    asm.add_bone("soul_scythe", [-12.55, 15.6, -1.3], parent="arm_r_fore", rotation=[76.0, 18.0, -12.0])
    asm.add_cube("soul_scythe", "scythe_hand_brace", [-11.88, 15.1, -1.8], [-9.35, 16.1, -0.8], material="dark_steel")
    asm.add_cube("soul_scythe", "scythe_shaft_low", [-13.15, 15.0, -3.5], [-11.95, 16.2, 11.5], material="horn_dark")
    asm.add_cube("soul_scythe", "scythe_shaft_high", [-13.20, 14.95, -18.2], [-11.90, 16.25, -3.7], material="dark_steel")
    asm.add_cube("soul_scythe", "scythe_collar_base", [-13.25, 14.9, -20.2], [-11.85, 16.3, -18.4], material="dark_steel")
    asm.add_inflate_trim("soul_scythe", "scythe_collar", [-13.25, 14.9, -20.2], [-11.85, 16.3, -18.4], inflate=0.22, material="mithril_silver")
    asm.add_cube("soul_scythe", "scythe_collar_gem", [-13.50, 14.8, -22.2], [-11.60, 16.4, -20.4], origin=[-12.55, 15.6, -21.3], rotation=[0.0, 0.0, 45.0], material="teal_glow")

    # 4 welded overlapping crescent spine + razor edge segments sweeping outward (-X) clear of ribcage
    scythe_segs = (
        ("scythe_seg_1", "soul_scythe", -12.70, -16.95, -12.35, 1.05, 1.55, 8.0, "mithril_silver", "teal_glow"),
        ("scythe_seg_2", "scythe_seg_1", -16.35, -20.75, -15.95, 0.92, 1.45, 18.0, "mithril_silver", "teal_glow"),
        ("scythe_seg_3", "scythe_seg_2", -20.15, -24.35, -19.75, 0.78, 1.25, 22.0, "dark_steel", "teal_glow"),
        ("scythe_seg_4", "scythe_seg_3", -23.75, -27.35, -23.35, 0.62, 0.95, 24.0, "teal_glow", "mithril_silver"),
    )
    for idx_s, (bname, pbone, px, x0, x1, h_y, d_z, ry_deg, spine_mat, edge_mat) in enumerate(scythe_segs):
        asm.add_bone(bname, [px, 15.6, -21.3], parent=pbone, rotation=[0.0, ry_deg, 0.0])
        asm.add_cube(
            bname, f"{bname}_spine",
            [x0, round(15.6 - h_y * 0.5, 3), round(-21.3 - d_z * 0.6, 3)],
            [x1, round(15.6 + h_y * 0.5, 3), round(-21.3 + d_z * 0.4, 3)],
            material=spine_mat,
        )
        eb = f"{bname}_edge"
        ex0 = round(x0 + (0.35 if idx_s == 3 else 1.15), 3)
        ex1 = round(x1 - (1.65 if idx_s == 0 else 1.15), 3)
        asm.add_bone(eb, [round(0.5 * (ex0 + ex1), 3), 15.6, -20.5], parent=bname)
        asm.add_cube(
            eb, f"{bname}_bevel",
            [ex0, round(15.6 - h_y * 0.28, 3), round(-21.3 + d_z * 0.05, 3)],
            [ex1, round(15.6 + h_y * 0.28, 3), round(-21.3 + d_z * 0.95 + 0.75, 3)],
            material=edge_mat,
        )
    asm.add_bone("ef_scythe_tip", [-27.15, 15.6, -20.6], parent="scythe_seg_4")

    # Signature VFX: Rising Vertical Spectral Soul-Flame Wisps + 720-deg Cyclone Tornado Ribbons
    asm.add_bone("vfx_shadow_pool", [0.0, 1.0, 0.0], parent="root")
    for wi in range(6):
        ang = wi * 60.0 + 15.0
        rad = math.radians(ang)
        wr = 12.6 + (1.2 if wi % 2 == 0 else -0.6)
        wx = round(math.sin(rad) * wr, 3)
        wz = round(math.cos(rad) * wr, 3)
        wh = 5.4 if wi % 2 == 0 else 4.8
        asm.add_cutout_plane(
            "vfx_shadow_pool", f"vfx_soul_wisp_{wi + 1}",
            [wx - 2.2, 1.2, wz], [wx + 2.2, 1.2 + wh, wz],
            plane_axis="z", profile="vortex_flame_plume",
            material="wraith_shroud" if wi % 2 == 0 else "teal_glow",
            origin=[wx, 1.2, wz], rotation=[14.0, ang, 0.0],
            flip_u=(wi % 2 == 1), emissive_tip=True, thickness=0.05,
        )
    _add_vfx_radial_ring(
        asm, "vfx_soul_cyclone_a", "root", [0.0, 15.0, 0.0],
        radius=15.0, y_plane=15.0, material="wraith_shroud",
        profile="slash_crescent_ribbon", n_petals=4, span_scale=0.30, emissive_tip=True,
    )
    _add_vfx_radial_ring(
        asm, "vfx_soul_cyclone_b", "root", [0.0, 24.5, 0.0],
        radius=17.0, y_plane=24.5, material="wraith_shroud",
        profile="slash_crescent_ribbon", n_petals=4, span_scale=0.28, emissive_tip=True,
    )
    vfx_bones = ["vfx_shadow_pool", "vfx_soul_cyclone_a", "vfx_soul_cyclone_b"]

    # 1. idle (2.4s)
    idle: AnimTracks = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.6, (0.0, 2.2, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, 0.4, 0.0), "catmullrom"),
            ("position", 1.8, (0.0, -1.6, 0.0), "catmullrom"),
            ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (-4.0, 5.0, 3.0), "catmullrom"),
            ("rotation", 1.32, (2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.92, (4.0, -5.0, -3.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "neck": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.84, (-2.5, -3.5, 1.5), "catmullrom"),
            ("rotation", 1.96, (2.5, 3.5, -1.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.96, (-5.0, -8.0, 4.0), "catmullrom"),
            ("rotation", 1.56, (2.0, 4.0, -2.0), "catmullrom"),
            ("rotation", 2.12, (-4.0, 7.0, -4.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "soul_heart": [
            ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 0.9, (1.14, 1.14, 1.14), "catmullrom"),
            ("scale", 1.7, (0.94, 0.94, 0.94), "catmullrom"),
            ("scale", 2.4, (1.0, 1.0, 1.0), "catmullrom"),
        ],
        "shroud_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.78, (10.0, 4.0, 3.0), "catmullrom"),
            ("rotation", 1.4, (2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (-8.0, -4.0, -3.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "shroud_mid": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.94, (16.0, 6.0, 4.0), "catmullrom"),
            ("rotation", 1.56, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.14, (-12.0, -6.0, -4.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "shroud_hem": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.1, (22.0, 8.0, 5.0), "catmullrom"),
            ("rotation", 1.72, (6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.26, (-16.0, -8.0, -5.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.76, (-8.0, 0.0, 8.0), "catmullrom"),
            ("rotation", 1.48, (4.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.94, (-10.0, 0.0, 5.0), "catmullrom"),
            ("rotation", 1.66, (6.0, 0.0, -3.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.76, (7.0, 0.0, -7.0), "catmullrom"),
            ("rotation", 1.48, (-6.0, 0.0, 5.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.94, (10.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 1.66, (-8.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "soul_scythe": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.1, (7.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 1.82, (-6.0, 0.0, 3.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    idle.update(_hide_vfx_tracks(vfx_bones, 2.4))
    asm.add_animation("idle", "loop", 2.4, idle)

    # 2. walk (1.4s)
    walk: AnimTracks = {
        "body": [
            ("position", 0.0, (0.0, 1.5, 0.0), "catmullrom"),
            ("position", 0.35, (0.8, 3.0, 0.0), "catmullrom"),
            ("position", 0.7, (0.0, 1.2, 0.0), "catmullrom"),
            ("position", 1.05, (-0.8, 3.0, 0.0), "catmullrom"),
            ("position", 1.4, (0.0, 1.5, 0.0), "catmullrom"),
            ("rotation", 0.0, (18.0, -6.0, -4.0), "catmullrom"),
            ("rotation", 0.7, (22.0, 6.0, 4.0), "catmullrom"),
            ("rotation", 1.4, (18.0, -6.0, -4.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (-14.0, 4.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (-18.0, -4.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (-14.0, 4.0, 0.0), "catmullrom"),
        ],
        "shroud_upper": [
            ("rotation", 0.0, (24.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 0.7, (32.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 1.4, (24.0, 0.0, -4.0), "catmullrom"),
        ],
        "shroud_mid": [
            ("rotation", 0.0, (30.0, 0.0, -6.0), "catmullrom"),
            ("rotation", 0.82, (40.0, 0.0, 6.0), "catmullrom"),
            ("rotation", 1.4, (30.0, 0.0, -6.0), "catmullrom"),
        ],
        "shroud_hem": [
            ("rotation", 0.0, (36.0, 0.0, -8.0), "catmullrom"),
            ("rotation", 0.94, (48.0, 0.0, 8.0), "catmullrom"),
            ("rotation", 1.4, (36.0, 0.0, -8.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (24.0, 0.0, 16.0), "catmullrom"),
            ("rotation", 0.7, (14.0, 0.0, 22.0), "catmullrom"),
            ("rotation", 1.4, (24.0, 0.0, 16.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (26.0, 0.0, -18.0), "catmullrom"),
            ("rotation", 0.7, (16.0, 0.0, -24.0), "catmullrom"),
            ("rotation", 1.4, (26.0, 0.0, -18.0), "catmullrom"),
        ],
    }
    walk.update(_hide_vfx_tracks(vfx_bones, 1.4))
    asm.add_animation("walk", "loop", 1.4, walk)

    # 3. attack = SIG-06: hovering two-handed diagonal scythe cleave + billowing cloak (3.2s)
    atk: AnimTracks = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.65, (0.0, -2.0, -2.5), "catmullrom"),
            ("position", 1.18, (0.0, 5.5, 5.0), "linear"),
            ("position", 1.92, (0.0, 8.2, 8.0), "catmullrom"),
            ("position", 2.55, (0.0, 4.8, 3.5), "catmullrom"),
            ("position", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (-12.0, -34.0, -8.0), "catmullrom"),
            ("rotation", 1.18, (18.0, 52.0, 12.0), "linear"),
            ("rotation", 1.92, (12.0, -48.0, -10.0), "catmullrom"),
            ("rotation", 2.55, (-8.0, 14.0, 4.0), "catmullrom"),
            ("rotation", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "neck": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (8.0, 14.0, 0.0), "catmullrom"),
            ("rotation", 1.26, (-10.0, -18.0, 0.0), "linear"),
            ("rotation", 2.02, (-8.0, 18.0, 0.0), "catmullrom"),
            ("rotation", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.78, (10.0, 20.0, -4.0), "catmullrom"),
            ("rotation", 1.32, (-14.0, -24.0, 6.0), "linear"),
            ("rotation", 2.08, (-12.0, 24.0, -6.0), "catmullrom"),
            ("rotation", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (-96.0, -38.0, -14.0), "catmullrom"),
            ("rotation", 1.18, (-22.0, 38.0, 18.0), "linear"),
            ("rotation", 1.92, (-48.0, -20.0, 24.0), "catmullrom"),
            ("rotation", 2.55, (-28.0, 10.0, 16.0), "catmullrom"),
            ("rotation", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.74, (-34.0, -16.0, 0.0), "catmullrom"),
            ("rotation", 1.28, (12.0, 12.0, 8.0), "linear"),
            ("rotation", 2.02, (-22.0, -10.0, 8.0), "catmullrom"),
            ("rotation", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (-90.0, -28.0, -44.0), "catmullrom"),
            ("rotation", 1.18, (-28.0, 24.0, -22.0), "linear"),
            ("rotation", 1.92, (-56.0, -38.0, -34.0), "catmullrom"),
            ("rotation", 2.55, (-34.0, 8.0, -18.0), "catmullrom"),
            ("rotation", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.74, (-16.0, 0.0, -16.0), "catmullrom"),
            ("rotation", 1.28, (14.0, 12.0, -8.0), "linear"),
            ("rotation", 2.02, (-18.0, -14.0, -12.0), "catmullrom"),
            ("rotation", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "soul_scythe": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (10.0, -18.0, 28.0), "catmullrom"),
            ("rotation", 1.22, (-46.0, 14.0, 16.0), "linear"),
            ("rotation", 1.98, (-32.0, -26.0, -22.0), "catmullrom"),
            ("rotation", 2.60, (-12.0, 8.0, 6.0), "catmullrom"),
            ("rotation", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "shroud_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (22.0, -12.0, 0.0), "catmullrom"),
            ("rotation", 1.28, (44.0, 18.0, 8.0), "linear"),
            ("rotation", 2.05, (48.0, -18.0, -8.0), "catmullrom"),
            ("rotation", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "shroud_mid": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.86, (26.0, -14.0, 0.0), "catmullrom"),
            ("rotation", 1.42, (46.0, 20.0, 10.0), "catmullrom"),
            ("rotation", 2.20, (50.0, -20.0, -10.0), "catmullrom"),
            ("rotation", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "shroud_hem": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.00, (30.0, -16.0, 0.0), "catmullrom"),
            ("rotation", 1.56, (52.0, 24.0, 12.0), "catmullrom"),
            ("rotation", 2.36, (54.0, -24.0, -12.0), "catmullrom"),
            ("rotation", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_shadow_pool": _pulse_vfx_track(
            0.35, 0.75, 1.85, 2.45, 3.2,
            peak_scale=(1.38, 1.0, 1.38),
            rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, -240.0, 0.0),
        ),
        "vfx_soul_cyclone_a": _pulse_vfx_track(
            0.95, 1.18, 2.25, 2.75, 3.2,
            peak_scale=(1.35, 1.2, 1.35),
            rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, 480.0, 0.0),
            pos_start=(0.0, -2.0, 0.0), pos_peak=(0.0, 6.0, 5.0),
        ),
        "vfx_soul_cyclone_b": _pulse_vfx_track(
            1.05, 1.32, 2.32, 2.82, 3.2,
            peak_scale=(1.42, 1.25, 1.42),
            rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, -480.0, 0.0),
            pos_start=(0.0, 0.0, 0.0), pos_peak=(0.0, 9.0, 5.0),
        ),
    }
    asm.add_animation("attack", "once", 3.2, atk)

    # 4. skill_cast = Soul Harvest Singularity (2.8s)
    cast: AnimTracks = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.8, (0.0, 8.0, -6.0), "catmullrom"),
            ("position", 1.7, (0.0, 10.0, 10.0), "linear"),
            ("position", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (-16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.75, (20.0, 0.0, 0.0), "linear"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "soul_heart": [
            ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 1.2, (1.55, 1.55, 1.55), "catmullrom"),
            ("scale", 2.2, (1.45, 1.45, 1.45), "catmullrom"),
            ("scale", 2.8, (1.0, 1.0, 1.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (-120.0, 0.0, 24.0), "catmullrom"),
            ("rotation", 1.8, (-74.0, 0.0, 18.0), "linear"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (-120.0, 0.0, -24.0), "catmullrom"),
            ("rotation", 1.8, (-74.0, 0.0, -18.0), "linear"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_shadow_pool": _pulse_vfx_track(0.5, 0.9, 2.0, 2.5, 2.8, peak_scale=(1.35, 1.0, 1.35), rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, 240.0, 0.0)),
        "vfx_soul_cyclone_a": _pulse_vfx_track(0.7, 1.1, 2.1, 2.55, 2.8, peak_scale=(1.25, 1.2, 1.25), rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, 360.0, 0.0)),
        "vfx_soul_cyclone_b": _hide_vfx_tracks(["vfx_soul_cyclone_b"], 2.8)["vfx_soul_cyclone_b"],
    }
    asm.add_animation("skill_cast", "once", 2.8, cast)

    # 5. death (1.8s)
    death: AnimTracks = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.6, (0.0, 4.0, 0.0), "catmullrom"),
            ("position", 1.3, (0.0, -14.0, 0.0), "linear"),
            ("position", 1.8, (0.0, -16.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (-22.0, 90.0, 0.0), "catmullrom"),
            ("rotation", 1.35, (48.0, 270.0, 18.0), "linear"),
            ("rotation", 1.8, (64.0, 310.0, 24.0), "catmullrom"),
            ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 1.25, (0.72, 0.45, 0.72), "linear"),
            ("scale", 1.8, (0.55, 0.28, 0.55), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (-32.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (44.0, 20.0, -18.0), "catmullrom"),
            ("rotation", 1.8, (50.0, 24.0, -22.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (-45.0, 0.0, 62.0), "catmullrom"),
            ("rotation", 1.8, (32.0, 0.0, 74.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (-45.0, 0.0, -62.0), "catmullrom"),
            ("rotation", 1.8, (32.0, 0.0, -74.0), "catmullrom"),
        ],
    }
    death.update(_hide_vfx_tracks(vfx_bones, 1.8))
    asm.add_animation("death", "hold_on_last_frame", 1.8, death)
    return asm


# ---------------------------------------------------------------------------
# Boss 3: Clockwork Titan Boss (SIG-08: steam_furnace_overdrive_barrage)
# ---------------------------------------------------------------------------


def build_clockwork_titan_boss(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """De-boxified rounded octagonal boiler-dome Titan with blast-doors & SIG-08 overdrive."""
    asm = obs.StudioAssembler(
        "clockwork_titan_boss",
        accent_material="brass",
        gem_material="magma_glow",
        palette_override=palette_override,
        use_physics_anim=False,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-15.0, 0.0, -15.0], [15.0, 50.0, 15.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 24.0, 0.0], parent="root")

    # Tapered Hydraulic Piston Waist / Pelvis
    asm.add_bone("pelvis", [0.0, 16.6, 0.0], parent="root")
    asm.add_cube("pelvis", "pelvis_hub", [-4.4, 15.0, -2.9], [4.4, 17.2, 2.9], material="bronze_dark", detail="armor_plate")
    asm.add_inflate_trim("pelvis", "pelvis_brass_band", [-4.4, 15.0, -2.9], [4.4, 17.2, 2.9], inflate=0.22, material="brass")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        px0, px1 = _xw(sgn, 5.55, 6.75)
        asm.add_cube(
            "pelvis", f"hip_piston_{tag}",
            [px0, 14.2, -1.35], [px1, 17.8, 1.35],
            origin=[6.15 * sgn, 16.0, 0.0], rotation=[0.0, 0.0, 20.0 * sgn],
            material="steel",
        )

    _add_armored_biped_legs(
        asm, "pelvis", y_hip=15.6, hip_x=4.3,
        thigh_mat="bronze_dark", greave_mat="iron",
        accent_mat="brass", boot_mat="dark_steel", prefix="clk",
    )

    # Rounded Octagonal Boiler-Dome Torso (8 angled 45-deg barrel staves - ZERO square box!)
    asm.add_bone("torso", [0.0, 17.2, 0.0], parent="pelvis", rotation=[3.0, 0.0, 0.0])
    asm.add_cube("torso", "waist_piston_core", [-2.6, 16.7, -2.3], [2.6, 19.35, 2.3], material="iron")

    # Recessed glowing molten furnace core inside octagonal drum
    asm.add_bone("furnace_core", [0.0, 25.4, -1.6], parent="torso")
    asm.add_cube("furnace_core", "molten_heart", [-2.3, 22.8, -3.5], [2.3, 28.0, 0.6], material="magma_glow", detail="magma_core")
    asm.add_bone("ef_furnace_core", [0.0, 25.4, -3.8], parent="furnace_core")

    # 8 Octagonal Barrel Staves around radius 5.3v (clean vertical & angular separation!)
    stave_specs = [
        ("stave_n_l", 3.5, -4.55, 22.5, "brass"),
        ("stave_n_r", -3.5, -4.55, -22.5, "brass"),
        ("stave_e_f", 5.85, -2.2, 45.0, "bronze_dark"),
        ("stave_w_f", -5.85, -2.2, -45.0, "bronze_dark"),
        ("stave_e_b", 5.85, 2.4, -45.0, "iron"),
        ("stave_w_b", -5.85, 2.4, 45.0, "iron"),
        ("stave_s_l", 2.9, 5.15, -22.5, "bronze_dark"),
        ("stave_s_r", -2.9, 5.15, 22.5, "bronze_dark"),
    ]
    for sname, sx, sz, syaw, smat in stave_specs:
        asm.add_cube(
            "torso", sname,
            [sx - 1.45, 21.8, sz - 0.8], [sx + 1.45, 29.5, sz + 0.8],
            origin=[sx, 25.65, sz], rotation=[0.0, syaw, 0.0],
            material=smat, detail="armor_plate",
        )

    # Top & Bottom Beveled Octagonal Boiler Dome Caps (clean separation above/below staves & piston)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        dx0, dx1 = _xw(sgn, 0.45, 4.8)
        asm.add_cube(
            "torso", f"boiler_dome_top_{tag}",
            [dx0, 30.2, -3.5], [dx1, 31.8, 3.5],
            origin=[2.6 * sgn, 31.0, 0.0], rotation=[0.0, 0.0, -14.0 * sgn],
            material="brass", detail="armor_trim",
        )
        bx0, bx1 = _xw(sgn, 0.45, 4.0)
        asm.add_cube(
            "torso", f"boiler_dome_bot_{tag}",
            [bx0, 20.15, -3.0], [bx1, 21.45, 3.0],
            origin=[2.2 * sgn, 20.8, 0.0], rotation=[0.0, 0.0, 14.0 * sgn],
            material="bronze_dark",
        )
        asm.add_cutout_plane(
            "torso", f"boiler_tassel_{tag}",
            [7.4 * sgn, 14.0, -1.9], [7.4 * sgn, 19.4, 1.9],
            plane_axis="x", profile="tattered_shroud", material="crimson_cloth",
            origin=[7.4 * sgn, 19.4, 0.0], rotation=[0.0, 0.0, 18.0 * sgn],
            thickness=0.05,
        )

    # Recessed rotating front brass cogwheel mounted onto furnace_core behind blast doors
    asm.add_bone("front_cog", [0.0, 25.4, -3.72], parent="furnace_core")
    asm.add_cube("front_cog", "front_cog_hub", [-0.90, 24.50, -4.10], [0.90, 26.30, -3.30], material="bronze_dark")
    for gi in range(6):
        ang = gi * 60.0
        rad = math.radians(ang)
        gx = math.cos(rad) * 1.66
        gy = 25.4 + math.sin(rad) * 1.66
        asm.add_cube(
            "front_cog", f"front_cog_tooth_{gi + 1}",
            [round(gx - 0.36, 3), round(gy - 0.36, 3), -3.98],
            [round(gx + 0.36, 3), round(gy + 0.36, 3), -3.42],
            origin=[round(gx, 3), round(gy, 3), -3.70],
            rotation=[0.0, 0.0, ang + 22.5],
            material="gold" if (gi % 2 == 0) else "brass",
        )

    # Articulated Hinged Furnace Blast-Doors with raised brass rivets & cross-straps
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        db = f"furnace_door_{tag}"
        hx = 2.65 * sgn
        asm.add_bone(db, [hx, 25.4, -4.7], parent="torso")
        dx0, dx1 = _xw(sgn, 0.35, 2.75)
        asm.add_cube(db, f"blast_door_{tag}", [dx0, 22.5, -5.55], [dx1, 28.3, -4.45], material="dark_steel", detail="armor_plate")
        asm.add_inflate_trim(db, f"blast_door_rim_{tag}", [dx0, 22.5, -5.55], [dx1, 28.3, -4.45], inflate=0.18, material="brass")
        sx0, sx1 = _xw(sgn, 0.55, 2.55)
        asm.add_cube(db, f"blast_strap_top_{tag}", [sx0, 26.70, -6.48], [sx1, 27.65, -5.82], origin=[1.55 * sgn, 27.18, -6.15], rotation=[-14.0, 0.0, 0.0], material="brass")
        asm.add_cube(db, f"blast_strap_bot_{tag}", [sx0, 23.15, -6.48], [sx1, 24.10, -5.82], origin=[1.55 * sgn, 23.62, -6.15], rotation=[14.0, 0.0, 0.0], material="brass")
        rx0, rx1 = _xw(sgn, 1.12, 1.98)
        asm.add_cube(db, f"blast_rivet_mid_{tag}", [rx0, 24.97, -6.50], [rx1, 25.83, -5.82], origin=[1.55 * sgn, 25.4, -6.16], rotation=[0.0, 0.0, 45.0], material="gold")

    # Twin Spinning Dorsal Clockwork Gears (gear_main & gear_sub)
    asm.add_bone("gear_main", [2.8, 26.8, 6.2], parent="torso")
    asm.add_cube("gear_main", "gear_main_hub", [1.6, 25.6, 5.2], [4.0, 28.0, 6.8], material="brass")
    for gi in range(6):
        ang = gi * 60.0
        rad = math.radians(ang)
        gx = 2.8 + math.cos(rad) * 2.9
        gy = 26.8 + math.sin(rad) * 2.9
        asm.add_cube(
            "gear_main", f"gear_main_tooth_{gi + 1}",
            [gx - 0.65, gy - 0.65, 5.8], [gx + 0.65, gy + 0.65, 6.6],
            origin=[gx, gy, 6.2], rotation=[0.0, 0.0, ang + 22.5],
            material="gold",
        )

    asm.add_bone("gear_sub", [-3.5, 23.4, 6.2], parent="torso")
    asm.add_cube("gear_sub", "gear_sub_hub", [-4.4, 22.5, 5.2], [-2.6, 24.3, 6.7], material="bronze_dark")
    for gi in range(4):
        ang = gi * 90.0 + 22.5
        rad = math.radians(ang)
        gx = -3.5 + math.cos(rad) * 2.1
        gy = 23.4 + math.sin(rad) * 2.1
        asm.add_cube(
            "gear_sub", f"gear_sub_tooth_{gi + 1}",
            [gx - 0.55, gy - 0.55, 5.85], [gx + 0.55, gy + 0.55, 6.55],
            origin=[gx, gy, 6.2], rotation=[0.0, 0.0, ang],
            material="brass",
        )

    # Twin Angled Dorsal Steam Exhaust Smokestacks + Tapered Flame Plume VFX seated cleanly into nozzles
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        exb = f"exhaust_{tag}"
        asm.add_bone(exb, [3.9 * sgn, 31.4, 3.6], parent="torso", rotation=[20.0, 0.0, -18.0 * sgn])
        sx0, sx1 = _xw(sgn, 3.0, 4.8)
        asm.add_cube(exb, f"stack_pipe_{tag}", [sx0, 30.6, 2.7], [sx1, 38.0, 4.5], material="bronze_dark")
        asm.add_cube(exb, f"stack_cap_{tag}", [sx0 - 0.25, 38.04, 2.45], [sx1 + 0.25, 39.25, 4.75], material="brass")
        _add_vfx_spire_chevron(
            asm, f"vfx_exhaust_{tag}", exb, cx=3.9 * sgn, y0=39.32, cz=3.6,
            width=2.5, height=7.4, material="fire_mid", profile="vortex_flame_plume",
            tilt_x=0.0, tilt_z=0.0, emissive_tip=True, flip_v=True,
        )

    # Sculpted Brass Automaton Helm with Glowing Molten Visor (steampunk silhouette, no knight crest wings)
    _add_sculpted_horned_helm(
        asm, "torso", y_neck=31.6,
        helm_mat="bronze_dark", plate_mat="brass",
        accent_mat="gold", horn_mat="bronze_dark",
        gem_mat="magma_glow", prefix="clk", with_crest_wings=False,
    )

    # Arched Curved Brass Pauldrons + Hydraulic Piston Arms + Siege Hammer Gauntlets
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        _add_curved_pauldron(
            asm, f"pauldron_{tag}", "torso", sgn, shx=8.2 * sgn, shy=29.8,
            plate_mat="brass", accent_mat="gold",
            horn_mat="bronze_dark", drape_mat="crimson_cloth", prefix="clk_pld",
        )
        up = f"arm_{tag}_upper"
        fo = f"arm_{tag}_fore"
        asm.add_bone(up, [8.6 * sgn, 26.8, 0.0], parent="torso", rotation=[10.0, 0.0, 14.0 * sgn])
        jx0, jx1 = _xw(sgn, 2.4, 7.6)
        asm.add_cube(up, f"piston_joint_{tag}", [jx0, 25.1, -1.4], [jx1, 27.3, 1.4], material="iron")
        ux0, ux1 = _xw(sgn, 8.9, 11.4)
        asm.add_cube(
            up, f"arm_piston_{tag}", [ux0, 19.6, -1.75], [ux1, 26.4, 1.75],
            origin=[10.15 * sgn, 23.0, 0.0], rotation=[0.0, 0.0, 12.0 * sgn],
            material="bronze_dark", detail="armor_plate",
        )
        asm.add_bone(fo, [10.1 * sgn, 19.8, 0.0], parent=up, rotation=[-18.0, 0.0, -6.0 * sgn])
        fx0, fx1 = _xw(sgn, 8.2, 12.0)
        asm.add_cube(fo, f"siege_gauntlet_{tag}", [fx0, 14.4, -2.15], [fx1, 20.5, 2.15], material="iron", detail="armor_plate")
        asm.add_cube(fo, f"gauntlet_cuff_base_{tag}", [fx0, 11.6, -2.15], [fx1, 14.0, 2.15], material="bronze_dark")
        asm.add_inflate_trim(fo, f"gauntlet_brass_{tag}", [fx0, 11.6, -2.15], [fx1, 14.0, 2.15], inflate=0.22, material="brass")
        asm.add_cube(
            fo, f"knuckle_ram_{tag}",
            [fx0 + 0.35, 11.6, -3.75], [fx1 - 0.35, 14.6, -2.85],
            origin=[10.1 * sgn, 13.1, -3.3], rotation=[-16.0, 0.0, 0.0],
            material="magma_glow",
        )

    # Continuous 8-Segment Glowing Cracked-Magma Seismic Shockwave Ring + Forward Furnace Blast
    _add_vfx_radial_ring(
        asm, "vfx_steam_ring", "root", [0.0, 2.0, 0.0],
        radius=15.6, y_plane=1.4, material="magma_glow",
        profile="slash_crescent_ribbon", n_petals=8, span_scale=0.45, emissive_tip=True,
    )
    for idx in range(8):
        ang = 45.0 * idx + 22.5
        rad = math.radians(ang)
        px = math.sin(rad) * 11.4
        pz = math.cos(rad) * 11.4
        y_in = 3.1 + idx * 0.14
        asm.add_cutout_plane(
            "vfx_steam_ring",
            f"vfx_magma_fissure_{idx + 1}",
            [px - 4.8, y_in, pz - 1.85],
            [px + 4.8, y_in, pz + 1.85],
            plane_axis="y",
            profile="solar_halo_arc",
            material="fire_mid",
            origin=[px, y_in, pz],
            rotation=[0.0, ang, 0.0],
            flip_u=(idx % 2 == 0),
            emissive_tip=True,
            thickness=0.05,
        )
    _add_vfx_spire_chevron(
        asm, "vfx_furnace_blast", "torso", cx=0.0, y0=22.0, cz=-13.5,
        width=4.6, height=9.5, material="fire_mid",
        profile="vortex_flame_plume", tilt_x=-78.0, tilt_z=0.0, emissive_tip=True, flip_v=True,
    )

    vfx_bones = ["vfx_exhaust_l", "vfx_exhaust_r", "vfx_steam_ring", "vfx_furnace_blast"]
    gear_idle: AnimTracks = {
        "front_cog": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 1.2, (0.0, 0.0, -180.0), "linear"),
            ("rotation", 2.4, (0.0, 0.0, -360.0), "linear"),
        ],
        "gear_main": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 1.2, (0.0, 0.0, 90.0), "linear"),
            ("rotation", 2.4, (0.0, 0.0, 180.0), "linear"),
        ],
        "gear_sub": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 1.2, (0.0, 0.0, -135.0), "linear"),
            ("rotation", 2.4, (0.0, 0.0, -270.0), "linear"),
        ],
        "furnace_door_l": [
            ("rotation", 0.0, (0.0, 14.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (0.0, 26.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 14.0, 0.0), "catmullrom"),
        ],
        "furnace_door_r": [
            ("rotation", 0.0, (0.0, -14.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (0.0, -26.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, -14.0, 0.0), "catmullrom"),
        ],
        "exhaust_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (5.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "exhaust_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (5.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
    }

    # 1. idle (2.4s)
    asm.add_animation("idle", "loop", 2.4, _biped_idle_tracks(vfx_bones, core_bone="furnace_core", extra_tracks=gear_idle, has_cape=False))
    # 2. walk (1.4s)
    asm.add_animation("walk", "loop", 1.4, _biped_walk_tracks(vfx_bones, has_cape=False))

    # 3. attack = SIG-08: grounded steam-vented piston-hook (f15) + overhead furnace windup (f22) + twin-fist slam (f29) (3.4s)
    atk: AnimTracks = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.64, (0.0, -1.0, 2.2), "catmullrom"),
            ("position", 1.30, (0.0, -1.1, -5.5), "linear"),
            ("position", 1.98, (0.0, 2.2, -3.2), "catmullrom"),
            ("position", 2.62, (0.0, -1.3, -8.2), "linear"),
            ("position", 3.16, (0.0, -0.3, -2.0), "catmullrom"),
            ("position", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.64, (8.0, 14.0, 0.0), "catmullrom"),
            ("rotation", 1.30, (12.0, -18.0, 0.0), "linear"),
            ("rotation", 1.98, (-10.0, -8.0, 0.0), "catmullrom"),
            ("rotation", 2.62, (16.0, 0.0, 0.0), "linear"),
            ("rotation", 3.16, (2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.66, (10.0, 16.0, 4.0), "catmullrom"),
            ("rotation", 1.30, (16.0, -22.0, -8.0), "linear"),
            ("rotation", 1.98, (-16.0, -10.0, 0.0), "catmullrom"),
            ("rotation", 2.62, (20.0, 0.0, 0.0), "linear"),
            ("rotation", 3.18, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "neck": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (-4.0, 12.0, 0.0), "catmullrom"),
            ("rotation", 1.34, (-8.0, -16.0, 0.0), "catmullrom"),
            ("rotation", 2.02, (8.0, -4.0, 0.0), "catmullrom"),
            ("rotation", 2.66, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.24, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.78, (-6.0, 16.0, 0.0), "catmullrom"),
            ("rotation", 1.36, (-10.0, -20.0, 0.0), "catmullrom"),
            ("rotation", 2.06, (10.0, -6.0, 0.0), "catmullrom"),
            ("rotation", 2.68, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.26, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "pauldron_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.30, (0.0, 0.0, 14.0), "catmullrom"),
            ("rotation", 1.98, (0.0, 0.0, -24.0), "catmullrom"),
            ("rotation", 2.64, (0.0, 0.0, 16.0), "linear"),
            ("rotation", 3.24, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "pauldron_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.30, (0.0, 0.0, -20.0), "catmullrom"),
            ("rotation", 1.98, (0.0, 0.0, 24.0), "catmullrom"),
            ("rotation", 2.64, (0.0, 0.0, -16.0), "linear"),
            ("rotation", 3.24, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "furnace_door_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.48, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.88, (0.0, 86.0, 0.0), "linear"),
            ("rotation", 2.78, (0.0, 86.0, 0.0), "catmullrom"),
            ("rotation", 3.24, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "furnace_door_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.48, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.88, (0.0, -86.0, 0.0), "linear"),
            ("rotation", 2.78, (0.0, -86.0, 0.0), "catmullrom"),
            ("rotation", 3.24, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "furnace_core": [
            ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 1.84, (1.42, 1.42, 1.42), "linear"),
            ("scale", 2.76, (1.38, 1.38, 1.38), "catmullrom"),
            ("scale", 3.22, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 3.4, (1.0, 1.0, 1.0), "catmullrom"),
        ],
        "front_cog": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.56, (0.0, 0.0, -360.0), "catmullrom"),
            ("rotation", 2.84, (0.0, 0.0, -1080.0), "linear"),
            ("rotation", 3.4, (0.0, 0.0, -1080.0), "catmullrom"),
        ],
        "gear_main": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.52, (0.0, 0.0, 360.0), "catmullrom"),
            ("rotation", 2.82, (0.0, 0.0, 1080.0), "linear"),
            ("rotation", 3.4, (0.0, 0.0, 1080.0), "catmullrom"),
        ],
        "gear_sub": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.54, (0.0, 0.0, -540.0), "catmullrom"),
            ("rotation", 2.84, (0.0, 0.0, -1440.0), "linear"),
            ("rotation", 3.4, (0.0, 0.0, -1440.0), "catmullrom"),
        ],
        "exhaust_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.84, (12.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 2.80, (12.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 3.24, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "exhaust_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.84, (12.0, 0.0, 10.0), "catmullrom"),
            ("rotation", 2.80, (12.0, 0.0, 10.0), "catmullrom"),
            ("rotation", 3.24, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.64, (-22.0, 0.0, 12.0), "catmullrom"),
            ("rotation", 1.30, (-34.0, 0.0, 14.0), "linear"),
            ("rotation", 1.98, (-12.0, 0.0, 12.0), "catmullrom"),
            ("rotation", 2.62, (-42.0, 0.0, 16.0), "linear"),
            ("rotation", 3.22, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (30.0, 0.0, -8.0), "catmullrom"),
            ("rotation", 1.36, (44.0, 0.0, -10.0), "linear"),
            ("rotation", 2.04, (18.0, 0.0, -8.0), "catmullrom"),
            ("rotation", 2.68, (54.0, 0.0, -10.0), "linear"),
            ("rotation", 3.26, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.64, (-24.0, 0.0, -12.0), "catmullrom"),
            ("rotation", 1.30, (16.0, 0.0, -12.0), "linear"),
            ("rotation", 1.98, (-14.0, 0.0, -12.0), "catmullrom"),
            ("rotation", 2.62, (-40.0, 0.0, -16.0), "linear"),
            ("rotation", 3.22, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (32.0, 0.0, 8.0), "catmullrom"),
            ("rotation", 1.36, (28.0, 0.0, 8.0), "linear"),
            ("rotation", 2.04, (20.0, 0.0, 8.0), "catmullrom"),
            ("rotation", 2.68, (52.0, 0.0, 10.0), "linear"),
            ("rotation", 3.26, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.64, (-58.0, 14.0, 18.0), "catmullrom"),
            ("rotation", 1.30, (38.0, -14.0, 24.0), "linear"),
            ("rotation", 1.98, (-122.0, -16.0, -32.0), "catmullrom"),
            ("rotation", 2.62, (-64.0, -12.0, 16.0), "linear"),
            ("rotation", 3.24, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.70, (-48.0, 0.0, 8.0), "catmullrom"),
            ("rotation", 1.34, (-62.0, 0.0, 10.0), "linear"),
            ("rotation", 2.02, (-18.0, 0.0, -14.0), "catmullrom"),
            ("rotation", 2.66, (-14.0, 0.0, 6.0), "linear"),
            ("rotation", 3.28, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.64, (42.0, 14.0, -22.0), "catmullrom"),
            ("rotation", 1.30, (-104.0, -18.0, -10.0), "linear"),
            ("rotation", 1.98, (-122.0, 16.0, 32.0), "catmullrom"),
            ("rotation", 2.62, (-64.0, 12.0, -16.0), "linear"),
            ("rotation", 3.24, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.70, (-62.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 1.34, (-6.0, 0.0, -4.0), "linear"),
            ("rotation", 2.02, (-18.0, 0.0, 14.0), "catmullrom"),
            ("rotation", 2.66, (-14.0, 0.0, -6.0), "linear"),
            ("rotation", 3.28, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_exhaust_l": _pulse_vfx_track(0.55, 0.92, 2.75, 3.16, 3.4, peak_scale=(1.22, 1.32, 1.22), pos_start=(0.0, -3.6, 0.0), pos_peak=(0.0, -3.6, 0.0)),
        "vfx_exhaust_r": _pulse_vfx_track(0.55, 0.92, 2.75, 3.16, 3.4, peak_scale=(1.22, 1.32, 1.22), pos_start=(0.0, -3.6, 0.0), pos_peak=(0.0, -3.6, 0.0)),
        "vfx_steam_ring": _pulse_vfx_track(2.25, 2.52, 2.95, 3.22, 3.4, peak_scale=(1.28, 1.08, 1.28), rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, -240.0, 0.0), pos_start=(0.0, -0.4, -5.0), pos_peak=(0.0, -0.4, -7.2)),
        "vfx_furnace_blast": _pulse_vfx_track(1.68, 1.94, 2.72, 3.12, 3.4, peak_scale=(1.35, 1.50, 1.35)),
    }
    asm.add_animation("attack", "once", 3.4, atk)

    # 4. skill_cast = Piston Pressure Surge (2.8s - steam-vault surge + blast vent)
    cast: AnimTracks = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.65, (0.0, -1.4, -3.5), "catmullrom"),
            ("position", 1.25, (0.0, 10.5, -9.5), "linear"),
            ("position", 1.95, (0.0, -1.4, -10.5), "linear"),
            ("position", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (-24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.35, (-12.0, 0.0, 0.0), "linear"),
            ("rotation", 1.85, (-26.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "furnace_door_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (0.0, -76.0, 0.0), "linear"),
            ("rotation", 2.2, (0.0, -76.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "furnace_door_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (0.0, 76.0, 0.0), "linear"),
            ("rotation", 2.2, (0.0, 76.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "gear_main": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.2, (0.0, 0.0, -720.0), "linear"),
            ("rotation", 2.8, (0.0, 0.0, -760.0), "catmullrom"),
        ],
        "vfx_exhaust_l": _pulse_vfx_track(0.6, 1.0, 2.0, 2.5, 2.8, peak_scale=(1.2, 1.45, 1.2), pos_start=(0.0, -1.6, 0.0), pos_peak=(0.0, -1.6, 0.0)),
        "vfx_exhaust_r": _pulse_vfx_track(0.6, 1.0, 2.0, 2.5, 2.8, peak_scale=(1.2, 1.45, 1.2), pos_start=(0.0, -1.6, 0.0), pos_peak=(0.0, -1.6, 0.0)),
        "vfx_furnace_blast": _pulse_vfx_track(0.8, 1.1, 2.1, 2.55, 2.8, peak_scale=(1.45, 1.65, 1.45)),
        "vfx_steam_ring": _hide_vfx_tracks(["vfx_steam_ring"], 2.8)["vfx_steam_ring"],
    }
    asm.add_animation("skill_cast", "once", 2.8, cast)
    # 5. death (1.8s)
    asm.add_animation("death", "hold_on_last_frame", 1.8, _biped_death_tracks(vfx_bones, has_cape=False))
    return asm


# ---------------------------------------------------------------------------
# Boss 4: Crystal Colossus Boss (SIG-05: seismic_tectonic_double_fissure)
# ---------------------------------------------------------------------------


def build_crystal_colossus_boss(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """De-boxified faceted crystalline geode Colossus with orbiting shards & SIG-05 eruption."""
    asm = obs.StudioAssembler(
        "crystal_colossus_boss",
        accent_material="amethyst_glow",
        gem_material="cyan_glow",
        palette_override=palette_override,
        use_physics_anim=False,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-15.0, 0.0, -15.0], [15.0, 50.0, 15.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 23.0, 0.0], parent="root")

    # Faceted Basalt & Crystal Pelvis
    asm.add_bone("pelvis", [0.0, 16.8, 0.0], parent="root")
    asm.add_cube("pelvis", "pelvis_stone", [-4.5, 15.0, -2.9], [4.5, 17.3, 2.9], material="basalt_carved", detail="armor_plate")
    asm.add_inflate_trim("pelvis", "pelvis_rune_trim", [-4.5, 15.0, -2.9], [4.5, 17.3, 2.9], inflate=0.22, material="obsidian")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        gx0, gx1 = _xw(sgn, 6.1, 7.3)
        asm.add_cube(
            "pelvis", f"hip_geode_{tag}",
            [gx0, 13.6, -2.2], [gx1, 17.5, 2.2],
            origin=[6.7 * sgn, 15.55, 0.0], rotation=[0.0, 14.0 * sgn, 20.0 * sgn],
            material="basalt",
        )
        asm.add_cutout_plane(
            "pelvis", f"hip_crystal_veil_{tag}",
            [8.0 * sgn, 9.4, -1.9], [8.0 * sgn, 13.8, 1.9],
            plane_axis="x", profile="tattered_shroud", material="obsidian",
            origin=[8.0 * sgn, 13.8, 0.0], rotation=[0.0, 0.0, 18.0 * sgn],
            thickness=0.05,
        )

    _add_armored_biped_legs(
        asm, "pelvis", y_hip=15.6, hip_x=4.3,
        thigh_mat="basalt", greave_mat="basalt_carved",
        accent_mat="obsidian", boot_mat="stone", prefix="col",
    )

    # Jagged Multi-Faceted Crystalline Geode Torso (12 angled 18-42 deg shards - ZERO square box!)
    asm.add_bone("torso", [0.0, 17.2, 0.0], parent="pelvis", rotation=[4.0, 0.0, 0.0])
    asm.add_cube("torso", "geode_spine_low", [-2.7, 16.75, -1.8], [2.7, 22.8, 1.8], material="obsidian")
    asm.add_cube("torso", "geode_spine_high", [-2.8, 23.1, -1.85], [2.8, 29.8, 1.85], material="basalt_carved")

    # Recessed glowing amethyst-cyan fissure core
    asm.add_bone("geode_core", [0.0, 25.8, -2.1], parent="torso")
    asm.add_cube("geode_core", "core_amethyst", [-1.75, 23.9, -3.6], [1.75, 27.7, -1.5], origin=[0.0, 25.8, -2.55], rotation=[16.0, 0.0, 45.0], material="amethyst_glow")
    asm.add_cube("geode_core", "core_cyan_spark", [-0.9, 24.9, -4.85], [0.9, 26.7, -4.3], origin=[0.0, 25.8, -4.55], rotation=[0.0, 0.0, 45.0], material="cyan_glow")
    asm.add_bone("ef_geode_core", [0.0, 25.8, -5.05], parent="geode_core")

    # 12 Angled Geode Facet Shards wrapping chest, obliques, dorsal back & asymmetric shoulder crags
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        px0, px1 = _xw(sgn, 2.2, 7.1)
        asm.add_cube(
            "torso", f"geode_chest_upper_{tag}",
            [px0, 24.4, -4.9], [px1, 29.3, -3.2],
            origin=[4.65 * sgn, 26.85, -4.05],
            rotation=[-16.0, 20.0 * sgn, -14.0 * sgn],
            material="basalt_carved", detail="armor_plate",
        )
        rx0, rx1 = _xw(sgn, 3.85, 6.25)
        asm.add_cube(
            "torso", f"geode_rib_lower_{tag}",
            [rx0, 19.6, -2.6], [rx1, 23.6, 2.3],
            origin=[5.05 * sgn, 21.6, -0.15],
            rotation=[0.0, 16.0 * sgn, -20.0 * sgn],
            material="basalt",
        )
        bx0, bx1 = _xw(sgn, 2.1, 6.7)
        asm.add_cube(
            "torso", f"geode_back_slab_{tag}",
            [bx0, 23.4, 3.15], [bx1, 29.2, 4.65],
            origin=[4.4 * sgn, 26.3, 3.9],
            rotation=[18.0, -18.0 * sgn, 14.0 * sgn],
            material="basalt_carved",
        )
        # Welded asymmetric protruding dorsal geode crystal crags on socketed child bones (0 floating cubes!)
        crag_h = 9.2 if sgn > 0 else 6.8
        ds_bone = f"dorsal_shard_grp_{tag}"
        asm.add_bone(ds_bone, [4.2 * sgn, 28.6, 2.9], parent="torso")
        cx0, cx1 = _xw(sgn, 3.1, 5.2)
        asm.add_cube(
            ds_bone, f"dorsal_shard_{tag}",
            [cx0, 28.0, 1.8], [cx1, 28.6 + crag_h, 3.9],
            origin=[4.15 * sgn, 29.2, 2.85],
            rotation=[22.0, -16.0 * sgn, -22.0 * sgn],
            material="obsidian" if sgn > 0 else "basalt_carved",
        )
        ds_sub = f"dorsal_shard_sub_{tag}"
        asm.add_bone(ds_sub, [4.8 * sgn, 31.4, 3.2], parent=ds_bone)
        sx0, sx1 = _xw(sgn, 4.1, 5.5)
        asm.add_cube(
            ds_sub, f"dorsal_shard_tip_{tag}",
            [sx0, 30.8, 2.5], [sx1, 30.8 + (5.2 if sgn > 0 else 3.8), 3.9],
            origin=[4.8 * sgn, 31.6, 3.2],
            rotation=[28.0, -14.0 * sgn, -30.0 * sgn],
            material="arachnid_plum" if sgn > 0 else "frost_ice",
        )

    # Asymmetric Jagged Crystalline Monolith Head (breaks generic 3-prong knight crown silhouette!)
    asm.add_bone("neck", [0.0, 29.8, 0.0], parent="torso")
    asm.add_cube("neck", "col_neck_core", [-2.4, 28.4, -1.9], [2.4, 31.8, 1.9], material="obsidian")
    yh = 31.4
    asm.add_bone("h_head", [0.0, yh, 0.0], parent="neck", rotation=[-3.0, 0.0, 0.0])
    asm.add_cube("h_head", "col_cranium", [-2.8, yh - 0.5, -2.7], [2.8, yh + 5.6, 2.7], material="basalt_carved", detail="armor_plate")
    asm.add_inflate_trim("h_head", "col_cranium_trim", [-2.8, yh - 0.5, -2.7], [2.8, yh + 5.6, 2.7], inflate=0.18, material="obsidian")
    asm.add_bone("col_visor_grp", [0.0, yh + 2.4, -2.4], parent="h_head")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ex0, ex1 = _xw(sgn, 0.55, 2.15)
        asm.add_cube(
            "col_visor_grp", f"col_eye_{tag}",
            [ex0, yh + 2.1, -3.15], [ex1, yh + 3.05, -2.1],
            origin=[1.35 * sgn, yh + 2.55, -2.6], rotation=[0.0, 14.0 * sgn, -12.0 * sgn],
            material="cyan_glow",
        )
        bx0, bx1 = _xw(sgn, 0.35, 3.25)
        asm.add_cube(
            "col_visor_grp", f"col_brow_{tag}",
            [bx0, yh + 3.3, -3.6], [bx1, yh + 4.45, -2.1],
            origin=[1.8 * sgn, yh + 3.85, -2.85], rotation=[-16.0, 14.0 * sgn, -12.0 * sgn],
            material="obsidian",
        )
        cx0, cx1 = _xw(sgn, 2.35, 3.55)
        asm.add_cube(
            "col_visor_grp", f"col_cheek_{tag}",
            [cx0, yh + 0.8, -2.0], [cx1, yh + 4.1, 1.6],
            origin=[2.95 * sgn, yh + 2.45, -0.2], rotation=[0.0, 16.0 * sgn, 10.0 * sgn],
            material="basalt",
        )
    asm.add_cube("col_visor_grp", "col_jaw_monolith", [-1.9, yh - 0.1, -3.45], [1.9, yh + 1.5, -2.0], origin=[0.0, yh + 0.7, -2.7], rotation=[18.0, 0.0, 0.0], material="obsidian")

    # Asymmetric 4-spire jagged crystalline monolith crest welded onto cranium (focused crystal shading)
    crest_spires = (
        ("col_crest_tall_l", 2.15, yh + 5.15, -0.45, 1.75, 8.8, 1.75, (-12.0, 14.0, -28.0), "basalt_carved", "arachnid_plum"),
        ("col_crest_mid_c", -0.15, yh + 5.35, -0.85, 1.85, 7.2, 1.75, (-6.0, -8.0, 6.0), "obsidian", "frost_ice"),
        ("col_crest_jag_r", -2.35, yh + 5.10, -0.35, 1.55, 5.4, 1.55, (-10.0, -18.0, 34.0), "basalt", "arachnid_plum"),
        ("col_crest_back", 0.45, yh + 5.10, 1.85, 1.65, 6.2, 1.55, (28.0, 10.0, -12.0), "obsidian", "fin_blue"),
    )
    for cname, cx_s, cy_s, cz_s, cw, ch, cd, crot, base_m, tip_m in crest_spires:
        asm.add_bone(cname, [cx_s, cy_s, cz_s], parent="h_head")
        asm.add_cube(
            cname, f"{cname}_base",
            [cx_s - cw * 0.5, cy_s - 0.5, cz_s - cd * 0.5],
            [cx_s + cw * 0.5, cy_s + ch * 0.62, cz_s + cd * 0.5],
            origin=[cx_s, cy_s, cz_s], rotation=list(crot), material=base_m,
        )
        tbone = f"{cname}_tip_grp"
        asm.add_bone(tbone, [cx_s, cy_s + ch * 0.52, cz_s], parent=cname)
        asm.add_cube(
            tbone, f"{cname}_tip",
            [cx_s - cw * 0.36, cy_s + ch * 0.44, cz_s - cd * 0.36],
            [cx_s + cw * 0.36, cy_s + ch, cz_s + cd * 0.36],
            origin=[cx_s, cy_s, cz_s], rotation=list(crot), material=tip_m,
        )

    # +25% Enlarged Asymmetric Crystal Shoulder Spires & Oversized Faceted Gauntlets
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        is_left = sgn > 0.0
        sh_scale = 1.32 if is_left else 1.22
        pb = f"pauldron_{tag}"
        ax = 8.0
        shy = 29.7
        asm.add_bone(pb, [ax * sgn, shy, 0.0], parent="torso", rotation=[0.0, 0.0, (-10.0 if is_left else -16.0) * sgn])
        bx0, bx1 = _xw(sgn, 5.1, ax + 0.6)
        asm.add_cube(pb, f"col_pld_bridge_{tag}", [bx0, shy - 2.3, -3.55], [bx1, shy + 1.15, -1.35], material="obsidian")

        dome_b = f"{pb}_dome"
        asm.add_bone(dome_b, [(ax + 2.5) * sgn, shy + 1.2, 0.0], parent=pb)
        dx0, dx1 = _xw(sgn, ax - 0.4, ax + 6.2 * sh_scale / 1.25)
        asm.add_cube(
            dome_b, f"col_pld_dome_{tag}",
            [dx0, shy - 0.1, -3.5], [dx1, shy + 2.6, 3.5],
            origin=[(ax + 2.9) * sgn, shy + 1.25, 0.0],
            rotation=[0.0, (10.0 if is_left else -8.0) * sgn, (-20.0 if is_left else -26.0) * sgn],
            material="basalt_carved", detail="armor_plate",
        )
        asm.add_inflate_trim(
            dome_b, f"col_pld_dome_trim_{tag}",
            [dx0, shy - 0.1, -3.5], [dx1, shy + 2.6, 3.5],
            inflate=0.18,
            origin=[(ax + 2.9) * sgn, shy + 1.25, 0.0],
            rotation=[0.0, (10.0 if is_left else -8.0) * sgn, (-20.0 if is_left else -26.0) * sgn],
            material="obsidian",
        )
        # Towering asymmetric shoulder crystal spires welded directly into shoulder dome
        sp1_b = f"{pb}_spire_main"
        sp1_h = 8.4 if is_left else 5.8
        asm.add_bone(sp1_b, [(ax + 2.8) * sgn, shy + 2.1, -0.3], parent=dome_b)
        s1x0, s1x1 = _xw(sgn, ax + 1.4, ax + 4.3)
        asm.add_cube(
            sp1_b, f"col_pld_spire_base_{tag}",
            [s1x0, shy + 1.5, -1.6], [s1x1, shy + 1.8 + sp1_h * 0.65, 1.3],
            origin=[(ax + 2.85) * sgn, shy + 2.2, -0.15],
            rotation=[-14.0, 12.0 * sgn, (-24.0 if is_left else -32.0) * sgn],
            material="basalt",
        )
        sp1_t = f"{pb}_spire_tip"
        asm.add_bone(sp1_t, [(ax + 3.4) * sgn, shy + 1.5 + sp1_h * 0.58, -0.1], parent=sp1_b)
        t1x0, t1x1 = _xw(sgn, ax + 2.2, ax + 4.2)
        asm.add_cube(
            sp1_t, f"col_pld_spire_crystal_{tag}",
            [t1x0, shy + 1.4 + sp1_h * 0.56, -1.1], [t1x1, shy + 1.8 + sp1_h, 0.9],
            origin=[(ax + 3.2) * sgn, shy + 2.2, -0.15],
            rotation=[-16.0, 12.0 * sgn, (-26.0 if is_left else -34.0) * sgn],
            material="amethyst_glow" if is_left else "frost_ice",
        )
        if is_left:
            sp2_b = f"{pb}_spire_side"
            asm.add_bone(sp2_b, [(ax + 4.4) * sgn, shy + 3.4, 1.2], parent=sp1_b)
            s2x0, s2x1 = _xw(sgn, ax + 3.4, ax + 5.5)
            asm.add_cube(
                sp2_b, "col_pld_spire_extra_l",
                [s2x0, shy + 3.2, 0.2], [s2x1, shy + 7.6, 2.3],
                origin=[(ax + 4.45) * sgn, shy + 3.6, 1.25],
                rotation=[18.0, -14.0, -34.0],
                material="fin_blue",
            )
        skirt_b = f"{pb}_skirt"
        asm.add_bone(skirt_b, [(ax + 6.0) * sgn, shy - 0.5, 0.0], parent=dome_b)
        sk0, sk1 = _xw(sgn, ax + 5.5, ax + 7.6)
        asm.add_cube(
            skirt_b, f"col_pld_skirt_{tag}",
            [sk0, shy - 4.0, -2.7], [sk1, shy + 0.6, 2.7],
            origin=[(ax + 6.55) * sgn, shy - 1.7, 0.0],
            rotation=[0.0, 0.0, 22.0 * sgn],
            material="basalt_carved",
        )

        up = f"arm_{tag}_upper"
        fo = f"arm_{tag}_fore"
        asm.add_bone(up, [8.6 * sgn, 26.6, 0.0], parent="torso", rotation=[10.0, 0.0, 16.0 * sgn])
        jx0, jx1 = _xw(sgn, 2.2, 7.8)
        asm.add_cube(up, f"col_arm_socket_{tag}", [jx0, 24.7, -1.5], [jx1, 27.1, 1.5], material="obsidian")
        ux0, ux1 = _xw(sgn, 8.8, 11.9)
        asm.add_cube(
            up, f"col_bicep_{tag}", [ux0, 19.0, -2.1], [ux1, 26.4, 2.1],
            origin=[10.35 * sgn, 22.7, 0.0], rotation=[0.0, 0.0, 12.0 * sgn],
            material="basalt", detail="armor_plate",
        )
        asm.add_bone(fo, [10.35 * sgn, 19.2, 0.0], parent=up, rotation=[-18.0, 0.0, -6.0 * sgn])
        # +25% Enlarged asymmetrical crusher gauntlets
        gw_in = 7.7 if is_left else 8.0
        gw_out = 13.0 if is_left else 12.5
        fx0, fx1 = _xw(sgn, gw_in, gw_out)
        asm.add_cube(fo, f"col_gauntlet_{tag}", [fx0, 13.6, -2.75], [fx1, 19.55, 2.75], material="basalt_carved", detail="armor_plate")
        asm.add_cube(fo, f"col_gauntlet_base_{tag}", [fx0, 10.4, -2.75], [fx1, 13.2, 2.75], material="basalt")
        asm.add_inflate_trim(fo, f"col_gauntlet_rim_{tag}", [fx0, 10.4, -2.75], [fx1, 13.2, 2.75], inflate=0.22, material="obsidian")
        kn_b = f"col_knuckle_grp_{tag}"
        asm.add_bone(kn_b, [10.35 * sgn, 13.4, -3.2], parent=fo)
        kx0, kx1 = _xw(sgn, 8.6, 12.1)
        asm.add_cube(
            kn_b, f"col_shard_knuckle_{tag}",
            [kx0, 11.4, -4.6], [kx1, 15.8, -2.5],
            origin=[10.35 * sgn, 13.6, -3.55], rotation=[-20.0, 14.0 * sgn, 0.0],
            material="amethyst_glow" if is_left else "cyan_glow",
        )
        sp_f = f"col_fore_spike_grp_{tag}"
        asm.add_bone(sp_f, [12.9 * sgn, 16.2, 0.4], parent=fo)
        fs0, fs1 = _xw(sgn, 12.35, 14.3 if is_left else 13.8)
        asm.add_cube(
            sp_f, f"col_fore_crystal_{tag}",
            [fs0, 14.2, -1.1], [fs1, 19.6 if is_left else 18.6, 1.3],
            origin=[13.1 * sgn, 16.5, 0.1], rotation=[18.0, 0.0, -24.0 * sgn],
            material="frost_ice" if is_left else "arachnid_plum",
        )

    # 4 Slanted Faceted Spire Shards anchored tight near dorsal crystal vents (0 OBB overlap)
    asm.add_bone("vfx_orbit_ring", [0.0, 23.0, 0.0], parent="root")
    for oi in range(4):
        ang = oi * 90.0 + 45.0
        rad = math.radians(ang)
        ox = round(math.sin(rad) * 12.0, 3)
        oz = round(math.cos(rad) * 12.0, 3)
        c_bone = f"vfx_orbit_crystal_{oi + 1}"
        oy = 23.4 + (0.9 if oi % 2 == 0 else -0.7)
        tz_tilt = 28.0 if oi % 2 == 0 else -28.0
        c_mat = "cyan_glow" if oi % 2 == 0 else "amethyst_glow"
        tip_mat = "fin_blue" if oi % 2 == 0 else "arachnid_plum"
        asm.add_bone(c_bone, [ox, oy, oz], parent="vfx_orbit_ring", rotation=[32.0, ang, tz_tilt])
        asm.add_cube(
            c_bone, f"vfx_prism_base_{oi + 1}",
            [ox - 0.85, oy - 2.60, oz - 0.85], [ox + 0.85, oy - 0.80, oz + 0.85],
            origin=[ox, oy - 1.70, oz], rotation=[0.0, 45.0, 0.0], material="basalt_carved",
        )
        asm.add_cube(
            c_bone, f"vfx_prism_core_{oi + 1}",
            [ox - 0.72, oy - 0.72, oz - 0.72], [ox + 0.72, oy + 1.55, oz + 0.72],
            origin=[ox, oy + 0.42, oz], rotation=[0.0, 22.5, 0.0], material=c_mat,
        )
        asm.add_cube(
            c_bone, f"vfx_prism_tip_{oi + 1}",
            [ox - 0.42, oy + 1.63, oz - 0.42], [ox + 0.42, oy + 3.65, oz + 0.42],
            origin=[ox, oy + 2.64, oz], rotation=[0.0, 45.0, 0.0],
            material=tip_mat,
        )
        asm.add_cube(
            c_bone, f"vfx_prism_needle_{oi + 1}",
            [ox - 0.20, oy + 3.72, oz - 0.20], [ox + 0.20, oy + 4.95, oz + 0.20],
            origin=[ox, oy + 4.34, oz], rotation=[0.0, 22.5, 0.0],
            material=c_mat,
        )

    # 5 Sequential Forward Erupting Amethyst-Cyan Floor Crystal Spires (compact rest, 1.8x eruption!)
    spire_coords = [
        ("vfx_spire_1", 0.0, -12.5, 6.2, -14.0, 0.0),
        ("vfx_spire_2", -6.2, -17.5, 7.2, -18.0, -16.0),
        ("vfx_spire_3", 6.2, -17.5, 7.2, -18.0, 16.0),
        ("vfx_spire_4", -3.4, -23.5, 8.2, -22.0, -12.0),
        ("vfx_spire_5", 3.4, -23.5, 8.2, -22.0, 12.0),
    ]
    for sname, sx, sz, sh, tx, tz in spire_coords:
        _add_vfx_spire_chevron(
            asm, sname, "root", cx=sx, y0=0.4, cz=sz,
            width=2.1, height=sh, material="basalt_carved",
            profile="vortex_flame_plume", tilt_x=tx, tilt_z=tz, emissive_tip=True,
        )

    vfx_bones = [
        "vfx_orbit_ring",
        "vfx_orbit_crystal_1", "vfx_orbit_crystal_2", "vfx_orbit_crystal_3", "vfx_orbit_crystal_4",
        "vfx_spire_1", "vfx_spire_2", "vfx_spire_3", "vfx_spire_4", "vfx_spire_5",
    ]
    col_idle_extra: AnimTracks = {
        bn: [
            ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 1.1, (1.03, 1.05, 1.03), "catmullrom"),
            ("scale", 2.4, (1.0, 1.0, 1.0), "catmullrom"),
        ]
        for bn in (
            "dorsal_shard_grp_l", "dorsal_shard_grp_r",
            "dorsal_shard_sub_l", "dorsal_shard_sub_r",
            "col_crest_tall_l", "col_crest_mid_c", "col_crest_jag_r", "col_crest_back",
            "col_crest_tall_l_tip_grp", "col_crest_mid_c_tip_grp", "col_crest_jag_r_tip_grp", "col_crest_back_tip_grp",
            "pauldron_l_spire_main", "pauldron_r_spire_main",
            "pauldron_l_spire_tip", "pauldron_r_spire_tip", "pauldron_l_spire_side",
            "col_knuckle_grp_l", "col_knuckle_grp_r",
            "col_fore_spike_grp_l", "col_fore_spike_grp_r",
            "col_visor_grp",
        )
    }

    # 1. idle (2.4s)
    asm.add_animation("idle", "loop", 2.4, _biped_idle_tracks(vfx_bones, core_bone="geode_core", extra_tracks=col_idle_extra, has_cape=False))
    # 2. walk (1.4s)
    asm.add_animation("walk", "loop", 1.4, _biped_walk_tracks(vfx_bones, has_cape=False))

    # 3. attack = SIG-05: seismic_tectonic_double_fissure (3.4s, torso pitch capped <= +16 deg with wide knee bend)
    atk: AnimTracks = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.75, (0.0, 3.2, -2.0), "catmullrom"),
            ("position", 1.1, (0.0, -1.2, 2.0), "linear"),
            ("position", 1.5, (0.0, 4.5, 0.0), "catmullrom"),
            ("position", 1.85, (0.0, -1.3, 6.0), "linear"),
            ("position", 2.55, (0.0, -1.3, 6.0), "catmullrom"),
            ("position", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.75, (-8.0, -14.0, -10.0), "catmullrom"),
            ("rotation", 1.15, (10.0, 10.0, 4.0), "linear"),
            ("rotation", 1.85, (14.0, 0.0, 0.0), "linear"),
            ("rotation", 2.55, (12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.75, (-10.0, -10.0, -8.0), "catmullrom"),
            ("rotation", 1.45, (-16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.85, (16.0, 0.0, 0.0), "linear"),
            ("rotation", 2.55, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "neck": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.52, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.94, (-8.0, 0.0, 0.0), "linear"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (-14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.02, (-14.0, 0.0, 0.0), "linear"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "pauldron_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.52, (0.0, 0.0, -22.0), "catmullrom"),
            ("rotation", 1.94, (0.0, 0.0, 12.0), "linear"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "pauldron_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.52, (0.0, 0.0, 22.0), "catmullrom"),
            ("rotation", 1.94, (0.0, 0.0, -12.0), "linear"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (-54.0, 0.0, -12.0), "catmullrom"),
            ("rotation", 1.08, (6.0, 0.0, -10.0), "linear"),
            ("rotation", 1.85, (-38.0, 0.0, -14.0), "linear"),
            ("rotation", 2.55, (-36.0, 0.0, -14.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.82, (48.0, 0.0, 6.0), "catmullrom"),
            ("rotation", 1.16, (10.0, 0.0, 6.0), "linear"),
            ("rotation", 1.94, (52.0, 0.0, 10.0), "linear"),
            ("rotation", 2.64, (50.0, 0.0, 10.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.85, (-34.0, 0.0, 14.0), "linear"),
            ("rotation", 2.55, (-32.0, 0.0, 14.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.94, (48.0, 0.0, -10.0), "linear"),
            ("rotation", 2.64, (46.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.42, (-142.0, 0.0, 22.0), "catmullrom"),
            ("rotation", 1.85, (-62.0, 8.0, 14.0), "linear"),
            ("rotation", 2.55, (-58.0, 8.0, 14.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.54, (-26.0, 0.0, 10.0), "catmullrom"),
            ("rotation", 1.96, (-14.0, 0.0, 6.0), "linear"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.42, (-142.0, 0.0, -22.0), "catmullrom"),
            ("rotation", 1.85, (-62.0, -8.0, -14.0), "linear"),
            ("rotation", 2.55, (-58.0, -8.0, -14.0), "catmullrom"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.54, (-26.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 1.96, (-14.0, 0.0, -6.0), "linear"),
            ("rotation", 3.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "geode_core": [
            ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 1.85, (1.45, 1.45, 1.45), "linear"),
            ("scale", 2.6, (1.35, 1.35, 1.35), "catmullrom"),
            ("scale", 3.4, (1.0, 1.0, 1.0), "catmullrom"),
        ],
        "vfx_orbit_ring": _pulse_vfx_track(
            0.35, 0.85, 2.55, 3.05, 3.4,
            peak_scale=(1.15, 1.18, 1.15),
            rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, 540.0, 0.0),
            pos_start=(0.0, 0.0, 0.0), pos_peak=(0.0, 3.8, 1.0),
        ),
        "vfx_orbit_crystal_1": _pulse_vfx_track(0.35, 0.85, 2.55, 3.05, 3.4, peak_scale=(1.25, 1.3, 1.25)),
        "vfx_orbit_crystal_2": _pulse_vfx_track(0.35, 0.85, 2.55, 3.05, 3.4, peak_scale=(1.25, 1.3, 1.25)),
        "vfx_orbit_crystal_3": _pulse_vfx_track(0.35, 0.85, 2.55, 3.05, 3.4, peak_scale=(1.25, 1.3, 1.25)),
        "vfx_orbit_crystal_4": _pulse_vfx_track(0.35, 0.85, 2.55, 3.05, 3.4, peak_scale=(1.25, 1.3, 1.25)),
        "vfx_spire_1": _pulse_vfx_track(1.80, 1.94, 2.65, 3.0, 3.4, peak_scale=(1.35, 1.55, 1.35), pos_start=(0.0, -7.0, 0.0), pos_peak=(0.0, 1.5, 0.0)),
        "vfx_spire_2": _pulse_vfx_track(1.92, 2.06, 2.72, 3.06, 3.4, peak_scale=(1.4, 1.6, 1.4), pos_start=(0.0, -7.0, 0.0), pos_peak=(0.0, 2.0, 0.0)),
        "vfx_spire_3": _pulse_vfx_track(1.96, 2.10, 2.75, 3.10, 3.4, peak_scale=(1.4, 1.6, 1.4), pos_start=(0.0, -7.0, 0.0), pos_peak=(0.0, 2.0, 0.0)),
        "vfx_spire_4": _pulse_vfx_track(2.06, 2.22, 2.82, 3.16, 3.4, peak_scale=(1.45, 1.65, 1.45), pos_start=(0.0, -8.0, 0.0), pos_peak=(0.0, 2.5, 0.0)),
        "vfx_spire_5": _pulse_vfx_track(2.10, 2.26, 2.86, 3.20, 3.4, peak_scale=(1.45, 1.65, 1.45), pos_start=(0.0, -8.0, 0.0), pos_peak=(0.0, 2.5, 0.0)),
    }
    asm.add_animation("attack", "once", 3.4, atk)

    # 4. skill_cast = Prismatic Geode Resonance (2.8s)
    cast: AnimTracks = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.9, (0.0, 10.5, -3.0), "catmullrom"),
            ("position", 1.85, (0.0, 4.0, 9.0), "linear"),
            ("position", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (-18.0, -30.0, 0.0), "catmullrom"),
            ("rotation", 1.85, (14.0, 30.0, 0.0), "linear"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_orbit_ring": _pulse_vfx_track(0.35, 0.75, 2.1, 2.55, 2.8, peak_scale=(1.35, 1.35, 1.35), rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, -540.0, 0.0)),
        "vfx_orbit_crystal_1": _pulse_vfx_track(0.35, 0.75, 2.1, 2.55, 2.8, peak_scale=(1.3, 1.3, 1.3)),
        "vfx_orbit_crystal_2": _pulse_vfx_track(0.35, 0.75, 2.1, 2.55, 2.8, peak_scale=(1.3, 1.3, 1.3)),
        "vfx_orbit_crystal_3": _pulse_vfx_track(0.35, 0.75, 2.1, 2.55, 2.8, peak_scale=(1.3, 1.3, 1.3)),
        "vfx_orbit_crystal_4": _pulse_vfx_track(0.35, 0.75, 2.1, 2.55, 2.8, peak_scale=(1.3, 1.3, 1.3)),
        "vfx_spire_1": _pulse_vfx_track(1.6, 1.85, 2.25, 2.55, 2.8, peak_scale=(1.2, 1.35, 1.2)),
    }
    for sp_off in ("vfx_spire_2", "vfx_spire_3", "vfx_spire_4", "vfx_spire_5"):
        cast[sp_off] = _hide_vfx_tracks([sp_off], 2.8)[sp_off]
    asm.add_animation("skill_cast", "once", 2.8, cast)
    # 5. death (1.8s)
    asm.add_animation("death", "hold_on_last_frame", 1.8, _biped_death_tracks(vfx_bones, has_cape=False))
    return asm


# ---------------------------------------------------------------------------
# Boss 5: Abyssal Arachnid Queen (SIG-10: arachnid_wall_rearing_venom_barrage)
# ---------------------------------------------------------------------------


def build_abyssal_arachnid_queen(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """De-boxified smooth multi-tier teardrop spider Queen with 8x3 curved legs & SIG-10."""
    asm = obs.StudioAssembler(
        "abyssal_arachnid_queen",
        accent_material="arachnid_plum",
        gem_material="emerald_glow",
        palette_override=palette_override,
        use_physics_anim=False,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-20.0, 0.0, -20.0], [20.0, 28.0, 20.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 12.0, 0.0], parent="root")

    # Sculpted Angled Cephalothorax (split into 2 compact cores so max_single_cube <= 7.0%!)
    asm.add_bone("body", [0.0, 10.6, -2.5], parent="root")
    asm.add_cube("body", "thorax_front", [-3.0, 8.9, -5.8], [3.0, 11.9, -2.55], material="arachnid_chitin")
    asm.add_inflate_trim("body", "thorax_front_trim", [-3.0, 8.9, -5.8], [3.0, 11.9, -2.55], inflate=0.18, material="arachnid_plum")
    asm.add_cube("body", "thorax_back", [-2.9, 8.9, -2.0], [2.9, 11.9, 1.2], material="arachnid_chitin")
    asm.add_inflate_trim("body", "thorax_back_trim", [-2.9, 8.9, -2.0], [2.9, 11.9, 1.2], inflate=0.18, material="arachnid_plum")
    asm.add_cube("body", "thorax_crown_dorsal", [-2.2, 13.1, -4.6], [2.2, 14.2, 0.2], origin=[0.0, 13.65, -2.2], rotation=[14.0, 0.0, 0.0], material="arachnid_plum")
    asm.add_inflate_trim("body", "thorax_crown_trim", [-2.2, 13.1, -4.6], [2.2, 14.2, 0.2], inflate=0.18, origin=[0.0, 13.65, -2.2], rotation=[14.0, 0.0, 0.0], material="obsidian")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        sx0, sx1 = _xw(sgn, 4.25, 5.25)
        asm.add_cube(
            "body", f"thorax_flank_{tag}",
            [sx0, 11.6, -4.6], [sx1, 13.3, 0.3],
            origin=[4.75 * sgn, 12.45, -2.15], rotation=[0.0, 14.0 * sgn, -20.0 * sgn],
            material="arachnid_chitin",
        )
        asm.add_cutout_plane(
            "body", f"thorax_web_fringe_{tag}",
            [6.15 * sgn, 13.2, -4.4], [6.15 * sgn, 16.0, 0.3],
            plane_axis="x", profile="chitin_web_fringe", material="arachnid_plum",
            origin=[6.15 * sgn, 13.2, -2.05], rotation=[0.0, 0.0, -24.0 * sgn],
            thickness=0.05,
        )

    # Smooth Multi-Bevel 2-Bone Arched Teardrop Spider Abdomen (faceted amethyst-obsidian carapace plates)
    asm.add_bone("abdomen", [0.0, 11.2, 1.3], parent="body", rotation=[18.0, 0.0, 0.0])
    asm.add_cube("abdomen", "abdomen_front_low", [-2.2, 8.6, 0.85], [2.2, 11.0, 6.2], material="arachnid_chitin")
    asm.add_cube("abdomen", "abdomen_front_high", [-3.8, 12.1, 1.9], [3.8, 14.4, 6.2], origin=[0.0, 13.25, 4.05], rotation=[14.0, 0.0, 0.0], material="arachnid_plum")
    asm.add_cube("abdomen", "abdomen_dorsal_crest", [-2.3, 15.4, 2.6], [2.3, 16.6, 6.4], origin=[0.0, 16.0, 4.5], rotation=[18.0, 0.0, 0.0], material="obsidian")
    asm.add_inflate_trim("abdomen", "abdomen_crest_trim", [-2.3, 15.4, 2.6], [2.3, 16.6, 6.4], inflate=0.18, origin=[0.0, 16.0, 4.5], rotation=[18.0, 0.0, 0.0], material="arachnid_plum")
    # Restrained faceted emerald spine crystal seated cleanly on dark obsidian dorsal crest
    asm.add_cube(
        "abdomen", "abdomen_crystal_front",
        [-0.75, 17.35, 3.65], [0.75, 18.25, 5.15],
        origin=[0.0, 17.8, 4.4], rotation=[18.0, 45.0, 0.0], material="emerald_glow",
    )
    asm.add_cube("abdomen", "abdomen_venom_sac", [-1.9, 6.8, 2.2], [1.9, 7.9, 6.0], origin=[0.0, 7.35, 4.1], rotation=[-12.0, 0.0, 0.0], material="arachnid_plum")
    asm.add_bone("ef_venom_sac", [0.0, 7.2, 4.5], parent="abdomen")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ax0, ax1 = _xw(sgn, 4.7, 5.95)
        asm.add_cube(
            "abdomen", f"abdomen_shell_front_{tag}",
            [ax0, 11.6, 3.6], [ax1, 14.5, 6.9],
            origin=[5.3 * sgn, 13.05, 5.25], rotation=[0.0, -14.0 * sgn, -22.0 * sgn],
            material="arachnid_plum",
        )
        # Faceted dark obsidian dorsal-flank armor chevron framing the amethyst shell
        cx0, cx1 = _xw(sgn, 3.35, 4.65)
        asm.add_cube(
            "abdomen", f"abdomen_carapace_plate_{tag}",
            [cx0, 15.1, 2.8], [cx1, 16.3, 6.2],
            origin=[4.0 * sgn, 15.7, 4.5], rotation=[16.0, -12.0 * sgn, -28.0 * sgn],
            material="obsidian",
        )
        asm.add_cutout_plane(
            "abdomen", f"abdomen_silk_drape_{tag}",
            [6.75 * sgn, 6.4, 4.1], [6.75 * sgn, 11.0, 7.6],
            plane_axis="x", profile="chitin_web_fringe", material="arachnid_belly",
            origin=[6.75 * sgn, 11.0, 5.85], rotation=[0.0, -14.0 * sgn, 24.0 * sgn],
            thickness=0.05,
        )

    # Second Arched Abdomen Segment (split into compact mid_bulb + mid_aft so max_single_cube <= 7.2%!)
    asm.add_bone("abdomen_rear", [0.0, 12.0, 6.0], parent="abdomen", rotation=[-22.0, 0.0, 0.0])
    asm.add_cube("abdomen_rear", "abdomen_mid_bulb", [-2.2, 10.3, 5.6], [2.2, 13.5, 9.6], material="arachnid_chitin")
    asm.add_inflate_trim("abdomen_rear", "abdomen_mid_trim", [-2.2, 10.3, 5.6], [2.2, 13.5, 9.6], inflate=0.18, material="arachnid_plum")
    asm.add_cube("abdomen_rear", "abdomen_mid_aft", [-2.0, 10.4, 10.05], [2.0, 13.4, 11.8], material="arachnid_chitin")
    asm.add_cube("abdomen_rear", "abdomen_rear_dome", [-1.95, 14.7, 7.2], [1.95, 16.0, 11.5], origin=[0.0, 15.35, 9.35], rotation=[-20.0, 0.0, 0.0], material="obsidian")
    asm.add_cube(
        "abdomen_rear", "abdomen_crystal_rear",
        [-0.68, 16.65, 8.6], [0.68, 17.45, 9.96],
        origin=[0.0, 17.05, 9.28], rotation=[-20.0, 45.0, 0.0], material="venom_glow",
    )
    asm.add_cube("abdomen_rear", "abdomen_taper_cone", [-1.6, 10.6, 12.55], [1.6, 13.3, 15.8], origin=[0.0, 11.95, 14.15], rotation=[-24.0, 0.0, 0.0], material="arachnid_chitin")
    asm.add_cube("abdomen_rear", "abdomen_spinneret_tip", [-1.0, 10.8, 16.3], [1.0, 12.5, 18.5], origin=[0.0, 11.65, 17.4], rotation=[-30.0, 0.0, 0.0], material="obsidian")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        rx0, rx1 = _xw(sgn, 4.15, 5.4)
        asm.add_cube(
            "abdomen_rear", f"abdomen_shell_rear_{tag}",
            [rx0, 10.6, 7.4], [rx1, 13.6, 11.8],
            origin=[4.75 * sgn, 12.1, 9.6], rotation=[-14.0, -22.0 * sgn, -18.0 * sgn],
            material="arachnid_plum",
        )
        gx0, gx1 = _xw(sgn, 2.35, 3.55)
        asm.add_cube(
            "abdomen_rear", f"abdomen_carapace_rear_{tag}",
            [gx0, 16.25, 7.8], [gx1, 17.05, 11.2],
            origin=[2.95 * sgn, 16.65, 9.5], rotation=[-16.0, 16.0 * sgn, -22.0 * sgn],
            material="arachnid_plum",
        )
        asm.add_cutout_plane(
            "abdomen_rear", f"abdomen_rear_web_{tag}",
            [6.0 * sgn, 7.2, 7.8], [6.0 * sgn, 11.0, 13.4],
            plane_axis="x", profile="chitin_web_fringe", material="arachnid_belly",
            origin=[6.0 * sgn, 11.0, 10.6], rotation=[0.0, -22.0 * sgn, 24.0 * sgn],
            thickness=0.05,
        )

    # 6-Eyed Glowing Emerald Mandible Head (crisp dark chitin brow framing eyes, zero magenta bloom)
    asm.add_bone("h_head", [0.0, 10.6, -5.6], parent="body", rotation=[8.0, 0.0, 0.0])
    asm.add_cube("h_head", "spider_cranium", [-2.6, 8.9, -9.4], [2.6, 12.4, -5.2], material="arachnid_chitin")
    asm.add_cube("h_head", "spider_brow_crest", [-2.2, 13.2, -9.0], [2.2, 14.3, -6.1], origin=[0.0, 13.75, -7.55], rotation=[-18.0, 0.0, 0.0], material="obsidian")
    asm.add_inflate_trim("h_head", "spider_crown_trim", [-2.2, 13.2, -9.0], [2.2, 14.3, -6.1], inflate=0.18, origin=[0.0, 13.75, -7.55], rotation=[-18.0, 0.0, 0.0], material="arachnid_chitin")
    eye_specs = [
        ("eye_main_l", 0.5, 1.55, 10.6, 11.65, -10.05, "emerald_glow"),
        ("eye_main_r", -1.55, -0.5, 10.6, 11.65, -10.05, "emerald_glow"),
        ("eye_side_l", 1.75, 2.5, 11.0, 11.75, -10.0, "emerald_glow"),
        ("eye_side_r", -2.5, -1.75, 11.0, 11.75, -10.0, "emerald_glow"),
        ("eye_top_l", 0.75, 1.45, 11.9, 12.45, -10.0, "cyan_glow"),
        ("eye_top_r", -1.45, -0.75, 11.9, 12.45, -10.0, "cyan_glow"),
    ]
    for ename, ex0, ex1, ey0, ey1, ez, emat in eye_specs:
        asm.add_cube("h_head", ename, [ex0, ey0, ez], [ex1, ey1, ez + 0.42], material=emat)

    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        mb = f"mandible_{tag}"
        asm.add_bone(mb, [1.5 * sgn, 9.2, -9.0], parent="h_head", rotation=[18.0, -14.0 * sgn, 0.0])
        mx0, mx1 = _xw(sgn, 0.9, 2.1)
        asm.add_cube(mb, f"chelicera_{tag}", [mx0, 7.2, -11.0], [mx1, 9.7, -8.7], material="obsidian")
        fx0, fx1 = _xw(sgn, 1.1, 1.85)
        asm.add_cube(mb, f"fang_{tag}", [fx0, 5.2, -11.4], [fx1, 6.9, -10.3], origin=[1.48 * sgn, 6.05, -10.85], rotation=[22.0, 0.0, -14.0 * sgn], material="emerald_glow")

    # 8 Articulated 3-Bone Curved Arachnid Legs with sculpted amethyst-obsidian knee caps (24 leg bones)
    leg_z_offsets = [-4.6, -2.7, -0.8, 1.0]
    leg_yaws = [36.0, 14.0, -14.0, -36.0]
    for leg_i, (lz, lyaw) in enumerate(zip(leg_z_offsets, leg_yaws), start=1):
        for tag, sgn in (("l", 1.0), ("r", -1.0)):
            b_coxa = f"leg_{tag}{leg_i}_coxa"
            b_fem = f"leg_{tag}{leg_i}_femur"
            b_tib = f"leg_{tag}{leg_i}_tibia"

            asm.add_bone(b_coxa, [3.3 * sgn, 9.6, lz], parent="body", rotation=[0.0, lyaw * sgn, 0.0])
            cx0, cx1 = _xw(sgn, 2.4, 5.8)
            asm.add_cube(b_coxa, f"coxa_{tag}{leg_i}", [cx0, 9.0, lz - 0.65], [cx1, 10.3, lz + 0.65], material="arachnid_chitin")

            asm.add_bone(b_fem, [5.6 * sgn, 9.7, lz], parent=b_coxa, rotation=[0.0, 0.0, 34.0 * sgn])
            fx0, fx1 = _xw(sgn, 5.0, 13.4)
            asm.add_cube(b_fem, f"femur_{tag}{leg_i}", [fx0, 9.1, lz - 0.58], [fx1, 10.35, lz + 0.58], material="arachnid_plum")
            # Faceted obsidian dorsal femur ridge armor
            rx0, rx1 = _xw(sgn, 7.2, 11.4)
            asm.add_cube(
                b_fem, f"femur_ridge_{tag}{leg_i}",
                [rx0, 10.75, lz - 0.36], [rx1, 11.40, lz + 0.36],
                origin=[9.3 * sgn, 11.08, lz], rotation=[0.0, 0.0, 4.0 * sgn],
                material="obsidian",
            )

            # Tibia reaches y = 0.0 in rest pose + sculpted amethyst-obsidian knee cap spur at joint
            asm.add_bone(b_tib, [13.0 * sgn, 9.7, lz], parent=b_fem, rotation=[0.0, 0.0, -34.0 * sgn])
            kx0, kx1 = _xw(sgn, 12.45, 14.35)
            asm.add_cube(
                b_tib, f"knee_cap_{tag}{leg_i}",
                [kx0, 10.65, lz - 0.62], [kx1, 11.85, lz + 0.62],
                origin=[13.4 * sgn, 11.25, lz], rotation=[0.0, 0.0, -24.0 * sgn],
                material="obsidian",
            )
            tx0, tx1 = _xw(sgn, 12.45, 13.75)
            asm.add_cube(b_tib, f"tibia_{tag}{leg_i}", [tx0, -2.25, lz - 0.48], [tx1, 10.3, lz + 0.48], material="arachnid_chitin")
            tc0, tc1 = _xw(sgn, 12.60, 13.62)
            asm.add_cube(b_tib, f"tarsus_cuff_{tag}{leg_i}", [tc0, -2.95, lz - 0.42], [tc1, -2.42, lz + 0.42], material="arachnid_plum")
            cl0, cl1 = _xw(sgn, 12.78, 13.48)
            asm.add_cube(b_tib, f"claw_{tag}{leg_i}", [cl0, -3.75, lz - 0.32], [cl1, -3.12, lz + 0.32], material="emerald_glow")

    # Signature VFX: Crisp Forward-Spraying 0.0v Silk-Web Snare Fan (f08) + Wide Silk-Web Barrage Fan (f22)
    asm.add_bone("vfx_silk_strand", [0.0, 7.6, -12.2], parent="h_head")
    for si, sang in enumerate((-20.0, 0.0, 20.0)):
        srad = math.radians(sang)
        sx = math.sin(srad) * 7.8
        sz = -12.2 - math.cos(srad) * 7.8
        asm.add_cutout_plane(
            "vfx_silk_strand", f"silk_snare_ribbon_{si + 1}",
            [sx - 1.55, 7.4 + si * 0.14, sz - 5.4],
            [sx + 1.55, 7.4 + si * 0.14, sz + 5.4],
            plane_axis="y", profile="koi_silk_veil",
            material="snow_fur" if si == 1 else "arachnid_belly",
            origin=[sx, 7.4 + si * 0.14, sz], rotation=[14.0, -sang, 0.0],
            flip_v=True, emissive_tip=True, thickness=0.05,
        )
    asm.add_bone("vfx_venom_fan", [0.0, 11.0, -12.4], parent="h_head")
    for vi, vang in enumerate((-38.0, -19.0, 0.0, 19.0, 38.0)):
        rad = math.radians(vang)
        vx = math.sin(rad) * 11.2
        vz = -12.4 - math.cos(rad) * 11.2
        is_silk = (vi % 2 == 0)
        asm.add_cutout_plane(
            "vfx_venom_fan", f"venom_ribbon_{vi + 1}",
            [vx - 2.15, 10.8 + vi * 0.18, vz - 6.8],
            [vx + 2.15, 10.8 + vi * 0.18, vz + 6.8],
            plane_axis="y", profile="koi_silk_veil" if is_silk else "chitin_web_fringe",
            material="snow_fur" if is_silk else "arachnid_plum",
            origin=[vx, 10.8 + vi * 0.18, vz], rotation=[10.0, -vang, 0.0],
            flip_v=True, emissive_tip=True, thickness=0.05,
        )

    vfx_bones = ["vfx_silk_strand", "vfx_venom_fan"]

    # 1. idle (2.4s - grounded breathing body, arched pulsing abdomen, quivering mandibles)
    idle: AnimTracks = {
        "body": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (-2.5, 3.0, 1.5), "catmullrom"),
            ("rotation", 1.25, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.85, (2.0, -3.0, -1.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "abdomen": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.78, (6.5, -3.5, 0.0), "catmullrom"),
            ("rotation", 1.4, (1.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (-4.5, 3.5, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "abdomen_rear": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.94, (9.0, -4.5, 0.0), "catmullrom"),
            ("rotation", 1.56, (1.5, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.14, (-6.0, 4.5, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (-5.0, 8.0, 2.0), "catmullrom"),
            ("rotation", 1.6, (4.0, -8.0, -2.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "mandible_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (8.0, 14.0, 0.0), "catmullrom"),
            ("rotation", 1.28, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.88, (10.0, 16.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "mandible_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (8.0, -14.0, 0.0), "catmullrom"),
            ("rotation", 1.28, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.88, (10.0, -16.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    idle.update(_hide_vfx_tracks(vfx_bones, 2.4))
    asm.add_animation("idle", "loop", 2.4, idle)

    # 2. walk (1.2s - alternating 4-4 arachnid tripod scuttle gait, zero VFX)
    walk: AnimTracks = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.3, (0.6, 0.9, 0.0), "catmullrom"),
            ("position", 0.6, (0.0, -0.15, 0.0), "catmullrom"),
            ("position", 0.9, (-0.6, 0.9, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, -5.0, -4.0), "catmullrom"),
            ("rotation", 0.6, (0.0, 5.0, 4.0), "catmullrom"),
            ("rotation", 1.2, (0.0, -5.0, -4.0), "catmullrom"),
        ],
        "abdomen": [
            ("rotation", 0.0, (4.0, 6.0, 3.0), "catmullrom"),
            ("rotation", 0.6, (4.0, -6.0, -3.0), "catmullrom"),
            ("rotation", 1.2, (4.0, 6.0, 3.0), "catmullrom"),
        ],
        "abdomen_rear": [
            ("rotation", 0.0, (6.0, 8.0, 4.0), "catmullrom"),
            ("rotation", 0.72, (6.0, -8.0, -4.0), "catmullrom"),
            ("rotation", 1.2, (6.0, 8.0, 4.0), "catmullrom"),
        ],
    }
    for leg_i in range(1, 5):
        for tag, sgn in (("l", 1.0), ("r", -1.0)):
            phase_a = (leg_i + (0 if tag == "l" else 1)) % 2 == 0
            s_y = 14.0 if phase_a else -14.0
            s_z = 16.0 if phase_a else -4.0
            walk[f"leg_{tag}{leg_i}_coxa"] = [
                ("rotation", 0.0, (0.0, s_y * sgn, 0.0), "catmullrom"),
                ("rotation", 0.6, (0.0, -s_y * sgn, 0.0), "catmullrom"),
                ("rotation", 1.2, (0.0, s_y * sgn, 0.0), "catmullrom"),
            ]
            walk[f"leg_{tag}{leg_i}_femur"] = [
                ("rotation", 0.0, (0.0, 0.0, s_z * sgn), "catmullrom"),
                ("rotation", 0.3, (0.0, 0.0, (6.0 if phase_a else 18.0) * sgn), "catmullrom"),
                ("rotation", 0.6, (0.0, 0.0, -s_z * 0.4 * sgn), "catmullrom"),
                ("rotation", 0.9, (0.0, 0.0, (18.0 if phase_a else 6.0) * sgn), "catmullrom"),
                ("rotation", 1.2, (0.0, 0.0, s_z * sgn), "catmullrom"),
            ]
            walk[f"leg_{tag}{leg_i}_tibia"] = [
                ("rotation", 0.0, (0.0, 0.0, -s_z * 0.55 * sgn), "catmullrom"),
                ("rotation", 0.72, (0.0, 0.0, s_z * 0.55 * sgn), "catmullrom"),
                ("rotation", 1.2, (0.0, 0.0, -s_z * 0.55 * sgn), "catmullrom"),
            ]
    walk.update(_hide_vfx_tracks(vfx_bones, 1.2))
    asm.add_animation("walk", "loop", 1.2, walk)

    # 3. attack = SIG-10: arachnid_wall_rearing_venom_barrage (3.0s)
    atk: AnimTracks = {
        "body": [
            ("position", 0.0, (0.0, 14.0, -6.0), "catmullrom"),
            ("position", 0.65, (0.0, 0.5, -3.0), "linear"),
            ("position", 1.35, (0.0, 5.5, -4.0), "catmullrom"),
            ("position", 1.95, (0.0, 6.0, -3.0), "catmullrom"),
            ("position", 2.45, (0.0, 13.5, 16.0), "linear"),
            ("position", 2.75, (0.0, 0.0, 16.0), "linear"),
            ("position", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 1.3, (-48.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.95, (-44.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.45, (20.0, 0.0, 0.0), "linear"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "abdomen": [
            ("rotation", 0.0, (-20.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.38, (32.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (36.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.52, (-14.0, 0.0, 0.0), "linear"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 1.55, (1.16, 1.16, 1.16), "catmullrom"),
            ("scale", 2.1, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 3.0, (1.0, 1.0, 1.0), "catmullrom"),
        ],
        "abdomen_rear": [
            ("rotation", 0.0, (-14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.48, (24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.12, (28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.62, (-12.0, 0.0, 0.0), "linear"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (-16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.42, (28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.02, (24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.52, (-16.0, 0.0, 0.0), "linear"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "mandible_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.48, (-18.0, 34.0, 0.0), "catmullrom"),
            ("rotation", 1.92, (12.0, 10.0, 0.0), "linear"),
            ("rotation", 2.48, (-16.0, 32.0, 0.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "mandible_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.48, (-18.0, -34.0, 0.0), "catmullrom"),
            ("rotation", 1.92, (12.0, -10.0, 0.0), "linear"),
            ("rotation", 2.48, (-16.0, -32.0, 0.0), "catmullrom"),
            ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_silk_strand": _pulse_vfx_track(0.04, 0.16, 0.62, 0.85, 3.0, peak_scale=(1.1, 1.35, 1.1)),
        "vfx_venom_fan": _pulse_vfx_track(
            1.32, 1.52, 2.15, 2.55, 3.0,
            peak_scale=(1.35, 1.15, 1.45),
            rot_start=(0.0, -22.0, 0.0), rot_end=(0.0, 22.0, 0.0),
        ),
    }
    for leg_i in (1, 2):
        for tag, sgn in (("l", 1.0), ("r", -1.0)):
            atk[f"leg_{tag}{leg_i}_coxa"] = [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.3, (-22.0, 36.0 * sgn, 0.0), "catmullrom"),
                ("rotation", 1.95, (-18.0, 28.0 * sgn, 0.0), "catmullrom"),
                ("rotation", 2.45, (14.0, 10.0 * sgn, 0.0), "linear"),
                ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
            ]
            atk[f"leg_{tag}{leg_i}_femur"] = [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.38, (0.0, 0.0, 48.0 * sgn), "catmullrom"),
                ("rotation", 1.72, (0.0, 0.0, 28.0 * sgn), "catmullrom"),
                ("rotation", 2.02, (0.0, 0.0, 52.0 * sgn), "catmullrom"),
                ("rotation", 2.52, (0.0, 0.0, 14.0 * sgn), "linear"),
                ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
            ]
            atk[f"leg_{tag}{leg_i}_tibia"] = [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.46, (0.0, 0.0, -32.0 * sgn), "catmullrom"),
                ("rotation", 2.58, (0.0, 0.0, 18.0 * sgn), "linear"),
                ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
            ]
    for leg_i in (3, 4):
        for tag, sgn in (("l", 1.0), ("r", -1.0)):
            atk[f"leg_{tag}{leg_i}_coxa"] = [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.3, (8.0, -10.0 * sgn, 0.0), "catmullrom"),
                ("rotation", 2.45, (-12.0, 8.0 * sgn, 0.0), "linear"),
                ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
            ]
            atk[f"leg_{tag}{leg_i}_femur"] = [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.38, (0.0, 0.0, 16.0 * sgn), "catmullrom"),
                ("rotation", 2.52, (0.0, 0.0, 30.0 * sgn), "linear"),
                ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
            ]
            atk[f"leg_{tag}{leg_i}_tibia"] = [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.48, (0.0, 0.0, -18.0 * sgn), "catmullrom"),
                ("rotation", 2.6, (0.0, 0.0, -24.0 * sgn), "linear"),
                ("rotation", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
            ]
    asm.add_animation("attack", "once", 3.0, atk)

    # 4. skill_cast = Silk Cocoon Ambush (2.8s)
    cast: AnimTracks = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.7, (0.0, 1.5, 0.0), "catmullrom"),
            ("position", 1.8, (0.0, 7.0, 4.0), "linear"),
            ("position", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.1, (-18.0, 120.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (-22.0, 240.0, 0.0), "linear"),
            ("rotation", 2.8, (0.0, 360.0, 0.0), "catmullrom"),
        ],
        "abdomen": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_venom_fan": _pulse_vfx_track(0.75, 1.1, 2.05, 2.5, 2.8, peak_scale=(1.35, 1.15, 1.35), rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, 180.0, 0.0)),
        "vfx_silk_strand": _hide_vfx_tracks(["vfx_silk_strand"], 2.8)["vfx_silk_strand"],
    }
    asm.add_animation("skill_cast", "once", 2.8, cast)

    # 5. death (1.8s)
    death: AnimTracks = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.7, (0.0, 3.0, 0.0), "catmullrom"),
            ("position", 1.3, (0.0, -4.0, 0.0), "linear"),
            ("position", 1.8, (0.0, -4.4, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (-22.0, 0.0, 35.0), "catmullrom"),
            ("rotation", 1.35, (14.0, 0.0, 165.0), "linear"),
            ("rotation", 1.8, (16.0, 0.0, 175.0), "catmullrom"),
        ],
        "abdomen": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.3, (-34.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (-38.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    for leg_i in range(1, 5):
        for tag, sgn in (("l", 1.0), ("r", -1.0)):
            death[f"leg_{tag}{leg_i}_femur"] = [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.35, (0.0, 0.0, -48.0 * sgn), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, -54.0 * sgn), "catmullrom"),
            ]
            death[f"leg_{tag}{leg_i}_tibia"] = [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.35, (0.0, 0.0, -56.0 * sgn), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, -62.0 * sgn), "catmullrom"),
            ]
    death.update(_hide_vfx_tracks(vfx_bones, 1.8))
    asm.add_animation("death", "hold_on_last_frame", 1.8, death)
    return asm


# ---------------------------------------------------------------------------
# Boss 6: Shogun Samurai Boss (SIG-07: phantom_iaido_blink_sheathe)
# ---------------------------------------------------------------------------


def build_shogun_samurai_boss(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """De-boxified lamellar do-maru Shogun Samurai with kabuto/menpo/sode & SIG-07 Iaido blink."""
    asm = obs.StudioAssembler(
        "shogun_samurai_boss",
        accent_material="shogun_gold",
        gem_material="crimson_glow",
        palette_override=palette_override,
        use_physics_anim=False,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-14.0, 0.0, -14.0], [14.0, 52.0, 14.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 23.0, 0.0], parent="root")

    # Pelvis + Flared Kusazuri Hip Tassets + Left-Hip Saya Scabbard (clear of thighs & waist!)
    asm.add_bone("pelvis", [0.0, 17.2, 0.0], parent="root")
    asm.add_cube("pelvis", "obi_pelvis_core", [-4.5, 15.6, -2.9], [4.5, 17.6, 2.9], material="shogun_cloth")
    asm.add_inflate_trim("pelvis", "obi_pelvis_trim", [-4.5, 15.6, -2.9], [4.5, 17.6, 2.9], inflate=0.22, material="shogun_gold")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        kx0, kx1 = _xw(sgn, 5.45, 6.65)
        asm.add_cube(
            "pelvis", f"kusazuri_side_{tag}",
            [kx0, 12.8, -2.6], [kx1, 17.2, 2.6],
            origin=[5.65 * sgn, 17.0, 0.0], rotation=[0.0, 0.0, 22.0 * sgn],
            material="shogun_lacquer", detail="armor_plate",
        )
        asm.add_cutout_plane(
            "pelvis", f"kusazuri_tassel_{tag}",
            [7.3 * sgn, 8.2, -2.1], [7.3 * sgn, 12.7, 2.1],
            plane_axis="x", profile="tattered_shroud", material="shogun_cloth",
            origin=[7.3 * sgn, 12.7, 0.0], rotation=[0.0, 0.0, 18.0 * sgn],
            thickness=0.05,
        )
    asm.add_cube(
        "pelvis", "kusazuri_front",
        [-3.2, 12.6, -4.4], [3.2, 16.5, -3.5],
        origin=[0.0, 16.5, -3.95], rotation=[18.0, 0.0, 0.0],
        material="shogun_lacquer",
    )
    asm.add_cutout_plane(
        "pelvis", "obi_ribbon_front",
        [-1.9, 8.4, -4.85], [1.9, 12.4, -4.85],
        plane_axis="z", profile="tattered_shroud", material="shogun_gold",
        origin=[0.0, 12.4, -4.85], rotation=[16.0, 0.0, 0.0],
        thickness=0.05,
    )

    # Angled Left-Hip Scabbard (saya_mount, socketed cleanly onto pelvis above left thigh!)
    asm.add_bone("saya_mount", [7.6, 17.2, 2.0], parent="pelvis", rotation=[24.0, 16.0, 0.0])
    asm.add_cube("saya_mount", "saya_mount_ring", [5.7, 16.85, 1.1], [7.7, 17.7, 2.4], material="shogun_gold")
    asm.add_cube("saya_mount", "saya_sheath", [7.85, 16.55, -1.8], [9.05, 17.85, 13.8], material="shogun_lacquer")
    asm.add_cube("saya_mount", "saya_kojiri", [7.75, 16.45, 14.0], [9.15, 17.95, 15.4], material="shogun_gold")
    asm.add_cutout_plane(
        "saya_mount", "saya_sakura_cord",
        [8.45, 12.85, 6.0], [8.45, 16.45, 10.2],
        plane_axis="x", profile="sakura_blossom_sprig", material="shogun_cloth",
        emissive_tip=True, thickness=0.05,
    )

    _add_armored_biped_legs(
        asm, "pelvis", y_hip=16.0, hip_x=4.1,
        thigh_mat="shogun_lacquer", greave_mat="shogun_lacquer",
        accent_mat="shogun_gold", boot_mat="obsidian", prefix="shg",
    )
    _add_chamfered_v_torso(
        asm, "pelvis", y_waist=17.4,
        plate_mat="shogun_lacquer", dark_mat="obsidian",
        accent_mat="shogun_gold", cloth_mat="shogun_cloth",
        gem_mat="gold_glow", prefix="do_maru",
    )
    _add_flowing_cape_3seg(
        asm, "torso", y_top=31.0, z_back=4.7,
        upper_mat="shogun_cloth", mid_mat="crimson_cloth", hem_mat="velvet",
        accent_mat="shogun_gold", emissive_hem=False,
    )

    # Sculpted Horned Golden-Crest Kabuto + Red Menpo Demon Mask (0/0 OBB!)
    asm.add_bone("neck", [0.0, 30.8, 0.0], parent="torso")
    asm.add_cube("neck", "nodowa_neck", [-2.1, 29.3, -1.65], [2.1, 32.8, 1.65], material="shogun_cloth")

    yh = 32.4
    asm.add_bone("h_head", [0.0, yh, 0.0], parent="neck", rotation=[-3.0, 0.0, 0.0])
    asm.add_cube("h_head", "kabuto_cranium", [-2.5, yh - 0.45, -2.5], [2.5, yh + 5.7, 2.5], material="shogun_lacquer", detail="visor_face")
    asm.add_cube("h_head", "menpo_mask_jaw", [-2.15, yh + 0.1, -4.2], [2.15, yh + 2.1, -3.2], origin=[0.0, yh + 1.1, -3.7], rotation=[16.0, 0.0, 0.0], material="shogun_cloth")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ex0, ex1 = _xw(sgn, 0.55, 1.95)
        asm.add_cube("h_head", f"menpo_eye_{tag}", [ex0, yh + 2.5, -3.35], [ex1, yh + 3.4, -2.8], origin=[1.25 * sgn, yh + 2.95, -3.05], rotation=[0.0, 12.0 * sgn, -10.0 * sgn], material="crimson_glow")
        bx0, bx1 = _xw(sgn, 0.35, 3.25)
        asm.add_cube("h_head", f"kabuto_mabisashi_{tag}", [bx0, yh + 3.9, -4.65], [bx1, yh + 5.1, -3.45], origin=[1.8 * sgn, yh + 4.5, -4.05], rotation=[-20.0, 16.0 * sgn, -14.0 * sgn], material="shogun_gold")
        fx0, fx1 = _xw(sgn, 3.7, 4.6)
        asm.add_cube("h_head", f"kabuto_fukigaeshi_{tag}", [fx0, yh + 0.8, -2.2], [fx1, yh + 4.2, 1.4], origin=[4.15 * sgn, yh + 2.5, -0.4], rotation=[0.0, 20.0 * sgn, 14.0 * sgn], material="shogun_lacquer")
        cx0, cx1 = _xw(sgn, 1.8, 6.2)
        asm.add_cutout_plane(
            "h_head", f"maedate_horn_{tag}",
            [cx0, yh + 7.4, -4.0], [cx1, yh + 13.0, -4.0],
            plane_axis="z", profile="kabuto_crescent", material="shogun_gold",
            flip_u=(sgn < 0), thickness=0.05,
        )
    asm.add_cube("h_head", "kabuto_dome_ring", [-2.95, yh + 6.0, -2.95], [2.95, yh + 7.15, 2.95], material="shogun_lacquer")
    asm.add_inflate_trim("h_head", "kabuto_dome_gold", [-2.95, yh + 6.0, -2.95], [2.95, yh + 7.15, 2.95], inflate=0.20, material="shogun_gold")
    asm.add_cube("h_head", "kabuto_shikoro", [-3.8, yh + 0.6, 3.4], [3.8, yh + 4.2, 4.4], origin=[0.0, yh + 4.2, 3.4], rotation=[-22.0, 0.0, 0.0], material="shogun_lacquer")
    asm.add_cube("h_head", "maedate_mon", [-1.1, yh + 6.2, -4.6], [1.1, yh + 8.4, -3.7], origin=[0.0, yh + 7.3, -4.15], rotation=[0.0, 0.0, 45.0], material="gold_glow")

    # Flared Multi-Plate Sode Pauldrons + Articulated Kote Arms
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        _add_curved_pauldron(
            asm, f"sode_{tag}", "torso", sgn, shx=8.2 * sgn, shy=29.8,
            plate_mat="shogun_lacquer", accent_mat="shogun_gold",
            horn_mat="shogun_gold", drape_mat="shogun_cloth", prefix="sode",
            with_horn=False, with_drape=True,
        )
        up = f"arm_{tag}_upper"
        fo = f"arm_{tag}_fore"
        up_rot = [14.0, 0.0, -14.0] if sgn < 0 else [10.0, 0.0, 14.0]
        fo_rot = [-16.0, 0.0, 4.0] if sgn < 0 else [-18.0, 0.0, -6.0]
        asm.add_bone(up, [8.6 * sgn, 26.8, 0.0], parent="torso", rotation=up_rot)
        jx0, jx1 = _xw(sgn, 2.2, 7.6)
        asm.add_cube(up, f"kote_joint_{tag}", [jx0, 25.0, -1.35], [jx1, 27.2, 1.35], material="obsidian")
        ux0, ux1 = _xw(sgn, 8.9, 11.4)
        asm.add_cube(
            up, f"kote_upper_{tag}", [ux0, 19.6, -1.7], [ux1, 26.4, 1.7],
            origin=[10.15 * sgn, 23.0, 0.0], rotation=[0.0, 0.0, 12.0 * sgn],
            material="shogun_lacquer", detail="armor_plate",
        )
        asm.add_bone(fo, [10.1 * sgn, 19.8, 0.0], parent=up, rotation=fo_rot)
        fx0, fx1 = _xw(sgn, 8.6, 11.6)
        asm.add_cube(fo, f"kote_fore_{tag}", [fx0, 14.6, -1.8], [fx1, 20.5, 1.8], material="shogun_lacquer", detail="armor_plate")
        asm.add_cube(fo, f"kote_cuff_base_{tag}", [fx0, 12.7, -1.8], [fx1, 14.3, 1.8], material="shogun_lacquer")
        asm.add_inflate_trim(fo, f"kote_cuff_{tag}", [fx0, 12.7, -1.8], [fx1, 14.3, 1.8], inflate=0.20, material="shogun_gold")
        gx0, gx1 = _xw(sgn, 8.9, 11.3)
        asm.add_cube(fo, f"kote_hand_{tag}", [gx0, 9.8, -1.55], [gx1, 12.1, 1.55], material="obsidian")

    # Curved Samurai Katana in crisp diagonal right-hand guard stance clear of thighs
    asm.add_bone("katana", [-10.1, 10.8, -1.6], parent="arm_r_fore", rotation=[68.0, 28.0, 14.0])
    asm.add_cube("katana", "katana_tsuka", [-10.6, 10.25, -1.8], [-9.6, 11.35, 4.4], material="shogun_cloth")
    asm.add_cube("katana", "katana_tsuba", [-11.6, 9.8, -3.0], [-8.6, 11.8, -2.05], origin=[-10.1, 10.8, -2.5], rotation=[0.0, 0.0, 45.0], material="shogun_gold")
    asm.add_cube("katana", "katana_blade_a", [-10.5, 10.35, -13.8], [-9.7, 11.25, -3.2], material="mithril_silver")
    asm.add_cube("katana", "katana_blade_b", [-10.45, 10.65, -23.6], [-9.75, 11.45, -14.0], origin=[-10.1, 11.05, -18.8], rotation=[6.0, 0.0, 0.0], material="mithril_silver")
    asm.add_cutout_plane(
        "katana", "katana_hamon_edge",
        [-10.1, 12.15, -25.4], [-10.1, 13.8, -3.4],
        plane_axis="x", profile="blade_razor_edge", material="shogun_cloth",
        emissive_tip=True, thickness=0.05,
    )
    asm.add_bone("ef_katana_tip", [-10.1, 12.6, -25.6], parent="katana")

    # Signature VFX: Curved Crimson-Gold Blink Speed Trail (behind z=+14..+28) + Delayed Cross-Slash (front z=-15)
    asm.add_bone("vfx_blink_trail", [0.0, 20.0, 21.0], parent="root")
    for ti, y_off in enumerate((15.0, 21.0, 27.0)):
        asm.add_cutout_plane(
            "vfx_blink_trail", f"blink_streak_{ti + 1}",
            [-7.5, y_off, 14.5], [7.5, y_off, 28.0],
            plane_axis="y", profile="slash_crescent_ribbon",
            material="shogun_cloth",
            origin=[0.0, y_off, 21.25], rotation=[0.0, 0.0, (ti - 1) * 18.0],
            emissive_tip=True, thickness=0.05,
        )
    asm.add_bone("vfx_iaido_cross", [0.0, 20.0, -25.0], parent="root")
    asm.add_cutout_plane(
        "vfx_iaido_cross", "iaido_arc_a",
        [-11.5, 15.5, -24.0], [11.5, 24.5, -24.0],
        plane_axis="z", profile="slash_crescent_ribbon", material="shogun_cloth",
        origin=[0.0, 20.0, -24.0], rotation=[0.0, 0.0, 32.0],
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_iaido_cross", "iaido_arc_b",
        [-11.5, 15.5, -26.4], [11.5, 24.5, -26.4],
        plane_axis="z", profile="slash_crescent_ribbon", material="shogun_gold",
        origin=[0.0, 20.0, -26.4], rotation=[0.0, 0.0, -32.0],
        flip_u=True, emissive_tip=True, thickness=0.05,
    )
    vfx_bones = ["vfx_blink_trail", "vfx_iaido_cross"]

    saya_idle: AnimTracks = {
        "saya_mount": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (4.0, 3.0, 0.0), "catmullrom"),
            ("rotation", 1.9, (-3.0, -2.5, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    # 1. idle (2.4s)
    asm.add_animation(
        "idle", "loop", 2.4,
        _biped_idle_tracks(vfx_bones, pauldron_names=("sode_l", "sode_r"), weapon_bone="katana", extra_tracks=saya_idle),
    )
    # 2. walk (1.4s)
    asm.add_animation("walk", "loop", 1.4, _biped_walk_tracks(vfx_bones, pauldron_names=("sode_l", "sode_r")))

    # 3. attack = SIG-07: front-3/4 phantom Iaido dash & X-slash (2.8s, pelvis yaw strictly within -35..+45 deg)
    atk: AnimTracks = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.58, (0.0, -1.8, 2.5), "catmullrom"),
            ("position", 1.09, (0.0, 2.0, -7.5), "linear"),
            ("position", 1.63, (0.0, 0.6, -8.5), "catmullrom"),
            ("position", 2.18, (0.0, 0.0, -5.8), "catmullrom"),
            ("position", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.58, (18.0, -22.0, 0.0), "catmullrom"),
            ("rotation", 1.09, (12.0, -18.0, 0.0), "linear"),
            ("rotation", 1.63, (10.0, -26.0, 0.0), "catmullrom"),
            ("rotation", 2.18, (4.0, -10.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.60, (18.0, -18.0, 0.0), "catmullrom"),
            ("rotation", 1.09, (12.0, -14.0, 0.0), "linear"),
            ("rotation", 1.63, (10.0, -20.0, 0.0), "catmullrom"),
            ("rotation", 2.18, (4.0, -8.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "neck": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.66, (-10.0, 14.0, 0.0), "catmullrom"),
            ("rotation", 1.15, (-6.0, -14.0, 0.0), "linear"),
            ("rotation", 1.70, (-6.0, 12.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (-14.0, 24.0, 0.0), "catmullrom"),
            ("rotation", 1.20, (-10.0, -24.0, 0.0), "linear"),
            ("rotation", 1.74, (-8.0, 20.0, 0.0), "catmullrom"),
            ("rotation", 2.24, (-4.0, -12.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "sode_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (0.0, 0.0, -16.0), "catmullrom"),
            ("rotation", 1.16, (0.0, 0.0, 18.0), "linear"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "sode_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (0.0, 0.0, 16.0), "catmullrom"),
            ("rotation", 1.16, (0.0, 0.0, -24.0), "linear"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "saya_mount": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.66, (-14.0, -12.0, 0.0), "catmullrom"),
            ("rotation", 1.16, (16.0, 10.0, 0.0), "linear"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.58, (-44.0, 0.0, 14.0), "catmullrom"),
            ("rotation", 1.09, (22.0, 0.0, 8.0), "linear"),
            ("rotation", 1.63, (-34.0, 0.0, 12.0), "catmullrom"),
            ("rotation", 2.18, (-12.0, 0.0, 8.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.66, (56.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.16, (22.0, 0.0, 0.0), "linear"),
            ("rotation", 1.72, (46.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.58, (24.0, 0.0, -14.0), "catmullrom"),
            ("rotation", 1.09, (-42.0, 0.0, -10.0), "linear"),
            ("rotation", 1.63, (18.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 2.18, (8.0, 0.0, -6.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.66, (44.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.16, (52.0, 0.0, 0.0), "linear"),
            ("rotation", 1.72, (28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.58, (-28.0, 34.0, 14.0), "catmullrom"),
            ("rotation", 1.09, (22.0, -14.0, 28.0), "linear"),
            ("rotation", 1.63, (-18.0, 18.0, 22.0), "catmullrom"),
            ("rotation", 2.18, (8.0, 10.0, 16.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (-26.0, 14.0, 0.0), "catmullrom"),
            ("rotation", 1.18, (10.0, -10.0, 0.0), "linear"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.58, (32.0, 16.0, -26.0), "catmullrom"),
            ("rotation", 1.09, (-66.0, 12.0, -28.0), "linear"),
            ("rotation", 1.63, (-60.0, -34.0, -40.0), "catmullrom"),
            ("rotation", 2.18, (-26.0, -18.0, -26.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.66, (-24.0, 12.0, -8.0), "catmullrom"),
            ("rotation", 1.16, (10.0, 8.0, -8.0), "linear"),
            ("rotation", 1.70, (14.0, -18.0, -12.0), "catmullrom"),
            ("rotation", 2.24, (6.0, 0.0, -6.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "katana": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.64, (-14.0, 10.0, -12.0), "catmullrom"),
            ("rotation", 1.14, (34.0, 8.0, -22.0), "linear"),
            ("rotation", 1.68, (36.0, -30.0, 18.0), "catmullrom"),
            ("rotation", 2.22, (12.0, -8.0, -6.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "cape_top": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.18, (22.0, 0.0, 0.0), "linear"),
            ("rotation", 1.74, (18.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.28, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "cape_mid": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.80, (12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.32, (18.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.88, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.40, (8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "cape_hem": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.92, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.44, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.02, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.50, (6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_blink_trail": _pulse_vfx_track(0.76, 1.02, 1.42, 1.78, 2.8, peak_scale=(1.25, 1.15, 1.4)),
        "vfx_iaido_cross": _pulse_vfx_track(
            1.14, 1.38, 2.22, 2.58, 2.8,
            peak_scale=(1.42, 1.42, 1.2),
            rot_start=(0.0, 0.0, -16.0), rot_end=(0.0, 0.0, 16.0),
            pos_start=(0.0, 0.0, 6.0), pos_peak=(0.0, 0.0, 3.0),
        ),
    }
    asm.add_animation("attack", "once", 2.8, atk)

    # 4. skill_cast = Tempest Iaido Lotus (2.6s)
    cast: AnimTracks = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.7, (0.0, 11.0, 0.0), "catmullrom"),
            ("position", 1.75, (0.0, 11.0, 4.0), "catmullrom"),
            ("position", 2.6, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (12.0, 180.0, 0.0), "linear"),
            ("rotation", 1.75, (12.0, 360.0, 0.0), "linear"),
            ("rotation", 2.6, (0.0, 360.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (-16.0, 0.0, -78.0), "linear"),
            ("rotation", 1.8, (-16.0, 0.0, -78.0), "catmullrom"),
            ("rotation", 2.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_iaido_cross": _pulse_vfx_track(0.6, 0.95, 1.9, 2.35, 2.6, peak_scale=(1.45, 1.25, 1.45), rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, 360.0, 0.0)),
        "vfx_blink_trail": _hide_vfx_tracks(["vfx_blink_trail"], 2.6)["vfx_blink_trail"],
    }
    asm.add_animation("skill_cast", "once", 2.6, cast)
    # 5. death (1.8s)
    asm.add_animation("death", "hold_on_last_frame", 1.8, _biped_death_tracks(vfx_bones))
    return asm


# ---------------------------------------------------------------------------
# Boss 7: Oni Shogun Overlord Hybrid (SIG-06b: demon_whirlwind_sky_cleave)
# ---------------------------------------------------------------------------


def build_oni_shogun_overlord_hybrid(
    palette_override: Optional[Mapping[str, str]] = None,
) -> ohs.HybridStudioAssembler:
    """De-boxified Hybrid Oni Shogun with 3D-pixel Oni mask, dual odachi & SIG-06b whirlwind."""
    asm = ohs.HybridStudioAssembler(
        "oni_shogun_overlord_hybrid",
        accent_material="shogun_gold",
        gem_material="shogun_flame_glow",
        palette_override=palette_override,
        px_per_voxel=2.0,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-16.0, 0.0, -16.0], [16.0, 44.0, 16.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 22.0, 0.0], parent="root")

    # Pelvis & gold-trimmed waist armor + hanging articulated kusazuri tasset plates
    asm.add_bone("pelvis", [0.0, 15.2, 0.0], parent="root")
    asm.add_cube("pelvis", "pelvis_armor", [-4.6, 13.6, -2.9], [4.6, 15.8, 2.9], material="shogun_lacquer", detail="shogun_lacquer")
    asm.add_cube("pelvis", "obi_belt_base", [-4.8, 16.0, -3.1], [4.8, 17.3, 3.1], material="shogun_crimson")
    asm.add_inflate_trim("pelvis", "obi_belt_gold_trim", [-4.8, 16.0, -3.1], [4.8, 17.3, 3.1], inflate=0.22, material="shogun_gold")
    asm.add_cube("pelvis", "belt_mon_buckle", [-1.6, 15.5, -4.35], [1.6, 17.2, -3.65], origin=[0.0, 16.35, -4.0], rotation=[-14.0, 0.0, 0.0], material="shogun_gold")

    asm.add_bone("kusazuri_front", [0.0, 14.6, -3.1], parent="pelvis", rotation=[-22.0, 0.0, 0.0])
    asm.add_cube("kusazuri_front", "kusazuri_plate_f", [-2.8, 12.0, -4.3], [2.8, 14.7, -3.4], material="shogun_lacquer", detail="shogun_lacquer")
    asm.add_cube("kusazuri_front", "kusazuri_bar_f", [-2.8, 10.9, -4.3], [2.8, 11.75, -3.4], material="shogun_lacquer")
    asm.add_inflate_trim("kusazuri_front", "kusazuri_trim_f", [-2.8, 10.9, -4.3], [2.8, 11.75, -3.4], inflate=0.18, material="shogun_gold")
    asm.add_cutout_plane(
        "kusazuri_front", "kusazuri_fringe_f", [-1.9, 9.7, -5.05], [1.9, 10.65, -5.05],
        plane_axis="z", profile="shrine_sleeve_ribbon", material="shogun_crimson",
        thickness=0.05,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        kb = f"kusazuri_{tag}"
        asm.add_bone(kb, [5.45 * sgn, 14.8, 0.0], parent="pelvis", rotation=[0.0, 0.0, 24.0 * sgn])
        stx0, stx1 = _xw(sgn, 4.45, 5.55)
        asm.add_cube(kb, f"kusazuri_strap_{tag}", [stx0, 15.35, -1.5], [stx1, 16.05, 1.5], material="shogun_gold")
        kx0, kx1 = _xw(sgn, 5.85, 6.75)
        asm.add_cube(kb, f"kusazuri_plate_{tag}", [kx0, 11.5, -2.7], [kx1, 15.0, 2.7], material="shogun_lacquer", detail="shogun_lacquer")
        asm.add_cube(kb, f"kusazuri_bar_{tag}", [kx0, 10.2, -2.7], [kx1, 11.2, 2.7], material="shogun_lacquer")
        asm.add_inflate_trim(kb, f"kusazuri_trim_{tag}", [kx0, 10.2, -2.7], [kx1, 11.2, 2.7], inflate=0.18, material="shogun_gold")
        asm.add_cutout_plane(
            kb, f"kusazuri_fringe_{tag}", [7.05 * sgn, 7.6, -2.3], [7.05 * sgn, 10.0, 2.3],
            plane_axis="x", profile="shrine_sleeve_ribbon", material="shogun_crimson",
            thickness=0.05,
        )

    # 2-Segment Heavy Armored Samurai Legs (grounded cleanly at y=0.0, 0/0 OBB!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        hx = 3.5 * sgn
        th_b = f"leg_{tag}_thigh"
        sh_b = f"leg_{tag}_shin"
        ft_b = f"leg_{tag}_foot"
        asm.add_bone(th_b, [hx, 14.2, 0.0], parent="pelvis", rotation=[-5.0, 6.0 * sgn, 5.0 * sgn])
        tx0, tx1 = _xw(sgn, 1.65, 5.25)
        asm.add_cube(th_b, f"haidate_thigh_{tag}", [tx0, 8.2, -2.0], [tx1, 14.5, 2.0], material="shogun_iron", detail="shogun_lacquer")
        asm.add_cube(
            th_b, f"knee_poleyn_{tag}", [tx0 + 0.3, 8.4, -3.55], [tx1 - 0.3, 10.6, -2.7],
            origin=[hx, 9.5, -3.1], rotation=[-16.0, 0.0, 0.0], material="shogun_gold",
        )

        asm.add_bone(sh_b, [hx, 8.2, 0.0], parent=th_b, rotation=[8.0, 0.0, -4.0 * sgn])
        sx0, sx1 = _xw(sgn, 1.8, 5.1)
        asm.add_cube(sh_b, f"suneate_shin_{tag}", [sx0, 2.5, -1.9], [sx1, 7.2, 1.9], material="shogun_lacquer", detail="shogun_lacquer")
        asm.add_cube(sh_b, f"suneate_cuff_base_{tag}", [sx0, 7.5, -1.9], [sx1, 8.7, 1.9], material="shogun_lacquer")
        asm.add_inflate_trim(sh_b, f"suneate_trim_{tag}", [sx0, 7.5, -1.9], [sx1, 8.7, 1.9], inflate=0.20, material="shogun_gold")

        asm.add_bone(ft_b, [hx, 2.6, 0.0], parent=sh_b, rotation=[-3.0, 5.0 * sgn, -1.0 * sgn])
        fx0, fx1 = _xw(sgn, 1.45, 5.45)
        asm.add_cube(ft_b, f"waraji_boot_{tag}", [fx0, 0.0, -3.1], [fx1, 2.9, 2.5], material="shogun_lacquer")
        asm.add_cube(ft_b, f"boot_toecap_{tag}", [fx0 + 0.3, 0.35, -4.55], [fx1 - 0.3, 1.85, -3.7], origin=[hx, 1.1, -4.1], rotation=[16.0, 0.0, 0.0], material="shogun_gold")

    # De-Boxified Chamfered Dark-Iron/Crimson/Gold Warlord Torso (clean contrast for Oni mask!)
    asm.add_bone("torso", [0.0, 17.0, 0.0], parent="pelvis", rotation=[4.0, 0.0, 0.0])
    asm.add_cube("torso", "oni_spine_low", [-2.55, 16.6, -1.75], [2.55, 21.8, 1.75], material="shogun_iron")
    asm.add_cube("torso", "oni_spine_high", [-2.65, 22.1, -1.8], [2.65, 28.4, 1.8], material="shogun_iron")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        px0, px1 = _xw(sgn, 1.85, 6.45)
        asm.add_cube(
            "torso", f"oni_pectoral_{tag}",
            [px0, 22.6, -4.8], [px1, 27.3, -3.15],
            origin=[4.15 * sgn, 24.95, -3.95],
            rotation=[-14.0, 18.0 * sgn, -12.0 * sgn],
            material="shogun_iron",
        )
        rx0, rx1 = _xw(sgn, 3.65, 5.95)
        asm.add_cube(
            "torso", f"oni_oblique_{tag}",
            [rx0, 18.6, -2.4], [rx1, 21.9, 2.2],
            origin=[4.8 * sgn, 20.25, -0.1],
            rotation=[0.0, 14.0 * sgn, -18.0 * sgn],
            material="shogun_iron",
        )
        lx0, lx1 = _xw(sgn, 3.85, 6.75)
        asm.add_cube(
            "torso", f"oni_clavicle_{tag}",
            [lx0, 27.9, -2.5], [lx1, 29.6, 2.3],
            origin=[5.3 * sgn, 28.75, -0.1],
            rotation=[12.0, -12.0 * sgn, 16.0 * sgn],
            material="shogun_lacquer",
        )
        bx0, bx1 = _xw(sgn, 1.9, 6.25)
        asm.add_cube(
            "torso", f"oni_dorsal_{tag}",
            [bx0, 22.5, 3.05], [bx1, 27.6, 4.4],
            origin=[4.05 * sgn, 25.05, 3.7],
            rotation=[16.0, -16.0 * sgn, 12.0 * sgn],
            material="shogun_iron",
        )
        asm.add_cutout_plane(
            "torso", f"agemaki_tassel_{tag}",
            [3.2 * sgn - 1.3, 19.6, 5.25], [3.2 * sgn + 1.3, 25.4, 5.25],
            plane_axis="z", profile="shrine_sleeve_ribbon", material="shogun_crimson",
            thickness=0.05,
        )
    asm.add_cube("torso", "oni_chest_crest", [-1.75, 23.3, -5.0], [1.75, 26.5, -4.35], origin=[0.0, 24.9, -4.65], rotation=[0.0, 0.0, 45.0], material="shogun_crimson")
    asm.add_cube("torso", "oni_ember_core", [-0.95, 24.1, -5.55], [0.95, 25.7, -5.15], origin=[0.0, 24.9, -5.35], rotation=[0.0, 0.0, 45.0], material="shogun_flame_glow")
    asm.add_bone("ef_chest_core", [0.0, 24.9, -5.7], parent="torso")

    # Tall Waving Back Sashimono War Banner (thickened >= 1.25 vox bronze-gold pole -> clearly anchored!)
    asm.add_bone("sashimono_pole", [0.0, 25.5, 4.3], parent="torso", rotation=[14.0, 0.0, 0.0])
    asm.add_cube("sashimono_pole", "banner_socket", [-1.35, 24.0, 3.5], [1.35, 27.4, 6.4], material="shogun_gold")
    asm.add_cube("sashimono_pole", "banner_vertical_pole", [-0.65, 27.48, 5.25], [0.65, 41.18, 6.50], material="shogun_gold")
    asm.add_cube("sashimono_pole", "banner_crossbar", [-3.9, 41.25, 5.25], [3.9, 42.05, 6.50], material="shogun_gold")
    asm.add_bone("sashimono_flag_top", [0.0, 41.3, 6.25], parent="sashimono_pole", rotation=[-12.0, 0.0, 0.0])
    asm.add_cube("sashimono_flag_top", "banner_top_rod", [-3.5, 40.95, 6.0], [3.5, 41.65, 6.55], material="shogun_gold")
    asm.add_cutout_plane(
        "sashimono_flag_top", "sashimono_cloth_top",
        [-3.7, 34.4, 6.6], [3.7, 40.9, 6.6],
        plane_axis="z", profile="sashimono_banner", material="shogun_banner_cloth",
        emissive_tip=True, thickness=0.05,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        asm.add_cutout_plane(
            "sashimono_flag_top", f"pennant_streamer_{tag}",
            [4.15 * sgn - 0.9, 34.8, 6.7], [4.15 * sgn + 0.9, 41.1, 6.7],
            plane_axis="z", profile="shrine_sleeve_ribbon", material="shogun_crimson",
            thickness=0.05,
        )
    asm.add_bone("sashimono_flag_bot", [0.0, 34.5, 6.6], parent="sashimono_flag_top", rotation=[-10.0, 0.0, 0.0])
    asm.add_cutout_plane(
        "sashimono_flag_bot", "sashimono_cloth_bot",
        [-3.5, 28.0, 6.65], [3.5, 34.65, 6.65],
        plane_axis="z", profile="shrine_sleeve_ribbon", material="shogun_banner_cloth",
        thickness=0.05,
    )

    # Neck + Sculpted Kabuto + 3D-PIXEL HORNED ONI WAR MASK!
    asm.add_bone("neck", [0.0, 28.6, 0.0], parent="torso")
    asm.add_cube("neck", "nodowa_gorget", [-2.2, 28.1, -2.1], [2.2, 30.2, 2.1], material="shogun_iron")

    asm.add_bone("h_head", [0.0, 29.8, 0.0], parent="neck", rotation=[-3.0, 0.0, 0.0])
    asm.add_cube("h_head", "kabuto_helm", [-3.2, 29.5, -3.2], [3.2, 34.4, 3.2], material="shogun_lacquer", detail="shogun_lacquer")
    asm.add_cube("h_head", "kabuto_crown_base", [-3.2, 34.7, -3.2], [3.2, 35.8, 3.2], material="shogun_lacquer")
    asm.add_inflate_trim("h_head", "kabuto_gold_ribs", [-3.2, 34.7, -3.2], [3.2, 35.8, 3.2], inflate=0.18, material="shogun_gold")
    asm.add_cube(
        "h_head", "kabuto_shikoro", [-4.2, 29.6, 3.65], [4.2, 32.9, 4.65],
        origin=[0.0, 32.9, 3.65], rotation=[-22.0, 0.0, 0.0], material="shogun_lacquer", detail="shogun_lacquer",
    )
    asm.add_cutout_plane(
        "h_head", "maedate_crest", [-6.2, 35.4, -4.1], [6.2, 40.8, -4.1],
        plane_axis="z", profile="kabuto_crescent", material="shogun_gold",
        thickness=0.05,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        asm.add_cutout_plane(
            "h_head", f"kabuto_ear_wing_{tag}",
            [3.85 * sgn, 30.2, -2.6], [3.85 * sgn, 34.4, 1.4],
            plane_axis="x", profile="shrine_sleeve_ribbon", material="shogun_gold",
            thickness=0.05,
        )

    asm.add_bone("menpo_oni_mask", [0.0, 32.2, -3.1], parent="h_head")
    oni_mask_canvas = ohs._sculpt_oni_war_mask_canvas()
    asm.add_voxel_sculpt(
        "menpo_oni_mask", "menpo_oni", oni_mask_canvas,
        anchor_bb=[0.0, 29.42, -3.08], voxel_scale=0.45,
        pivot_voxel=[7.0, 0.0, 5.0], texels_per_voxel=1,
    )

    # Curved Angled Horned Sode Pauldrons + Articulated Arms (socketed into torso -> 0 air gap!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        _add_curved_pauldron(
            asm, f"sode_pauldron_{tag}", "torso", sgn, shx=7.6 * sgn, shy=28.8,
            plate_mat="shogun_lacquer", accent_mat="shogun_gold",
            horn_mat="shogun_crimson", drape_mat="shogun_crimson", prefix="oni_sode",
            with_horn=True, with_drape=True,
        )
        up_b = f"arm_{tag}_upper"
        fo_b = f"arm_{tag}_fore"
        ha_b = f"arm_{tag}_hand"

        asm.add_bone(up_b, [8.2 * sgn, 25.4, 0.0], parent="torso", rotation=[14.0, 0.0, 16.0 * sgn])
        jx0, jx1 = _xw(sgn, 3.6, 7.5)
        asm.add_cube(up_b, f"shoulder_socket_{tag}", [jx0, 23.6, -1.35], [jx1, 25.5, 1.35], material="shogun_iron")
        ux0, ux1 = _xw(sgn, 8.5, 10.9)
        asm.add_cube(up_b, f"kote_upper_{tag}", [ux0, 19.2, -1.6], [ux1, 25.2, 1.6], origin=[9.7 * sgn, 22.2, 0.0], rotation=[0.0, 0.0, 12.0 * sgn], material="shogun_iron", detail="shogun_lacquer")

        asm.add_bone(fo_b, [9.65 * sgn, 19.4, 0.0], parent=up_b, rotation=[18.0, 0.0, 4.0 * sgn])
        fx0, fx1 = _xw(sgn, 8.2, 11.1)
        asm.add_cube(fo_b, f"kote_forearm_{tag}", [fx0, 15.3, -1.7], [fx1, 19.9, 1.7], material="shogun_lacquer", detail="shogun_lacquer")
        asm.add_cube(fo_b, f"kote_cuff_base_{tag}", [fx0, 13.6, -1.7], [fx1, 14.95, 1.7], material="shogun_lacquer")
        asm.add_inflate_trim(fo_b, f"kote_cuff_{tag}", [fx0, 13.6, -1.7], [fx1, 14.95, 1.7], inflate=0.20, material="shogun_gold")

        asm.add_bone(ha_b, [9.65 * sgn, 13.8, 0.0], parent=fo_b, rotation=[6.0, 0.0, 0.0])
        gx0, gx1 = _xw(sgn, 8.4, 10.9)
        asm.add_cube(ha_b, f"gauntlet_hand_{tag}", [gx0, 11.0, -1.55], [gx1, 14.3, 1.55], material="shogun_iron")

    # Dual 3D-Pixel Beveled Odachi (right) & Katana (left) flared cleanly outward away from head!
    asm.add_bone("katana_r", [-9.75, 11.45, -1.95], parent="arm_r_hand", rotation=[-58.0, -24.0, 62.0])
    odachi_r = ohs._sculpt_beveled_katana_canvas(total_h=46, curve_dir=1.0)
    asm.add_voxel_sculpt(
        "katana_r", "odachi_r", odachi_r,
        anchor_bb=[-9.75, 11.45, -1.95], voxel_scale=0.52,
        pivot_voxel=[4.0, 5.0, 2.5], texels_per_voxel=1,
    )
    asm.add_bone("katana_l", [9.65, 11.75, -1.45], parent="arm_l_hand", rotation=[-68.0, 20.0, -44.0])
    katana_l = ohs._sculpt_beveled_katana_canvas(total_h=36, curve_dir=-1.0)
    asm.add_voxel_sculpt(
        "katana_l", "katana_l", katana_l,
        anchor_bb=[9.65, 11.75, -1.45], voxel_scale=0.52,
        pivot_voxel=[4.0, 5.0, 2.5], texels_per_voxel=1,
    )

    # Signature VFX: Twin X-Scissor Demon-Fire Ribbons + Radial Flame Shockwave Ring (clean clearance!)
    asm.add_bone("vfx_cross_slash", [0.0, 17.5, -14.5], parent="root")
    asm.add_cutout_plane(
        "vfx_cross_slash", "cross_slash_a",
        [-11.5, 12.5, -13.4], [11.5, 22.5, -13.4],
        plane_axis="z", profile="slash_crescent_ribbon", material="shogun_flame_glow",
        origin=[0.0, 17.5, -13.4], rotation=[0.0, 0.0, 30.0],
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_cross_slash", "cross_slash_b",
        [-11.5, 12.5, -15.6], [11.5, 22.5, -15.6],
        plane_axis="z", profile="slash_crescent_ribbon", material="shogun_ember_gold",
        origin=[0.0, 17.5, -15.6], rotation=[0.0, 0.0, -30.0],
        flip_u=True, emissive_tip=True, thickness=0.05,
    )
    _add_vfx_radial_ring(
        asm, "vfx_flame_ring", "root", [0.0, 1.2, 0.0],
        radius=16.5, y_plane=1.2, material="shogun_flame_glow",
        profile="slash_crescent_ribbon", n_petals=4, span_scale=0.28, emissive_tip=True,
    )
    vfx_bones = ["vfx_cross_slash", "vfx_flame_ring"]

    oni_idle_extra: AnimTracks = {
        "sashimono_pole": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (4.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 1.8, (-3.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "sashimono_flag_top": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.84, (12.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 1.56, (-4.0, 0.0, -3.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "sashimono_flag_bot": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.0, (18.0, 0.0, 6.0), "catmullrom"),
            ("rotation", 1.72, (-6.0, 0.0, -5.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "kusazuri_front": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (5.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "kusazuri_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (0.0, 0.0, 5.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "kusazuri_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (0.0, 0.0, -5.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_hand": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.08, (-6.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_hand": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.08, (6.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "katana_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (5.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "katana_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (-5.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
    }

    # 1. idle (2.4s)
    asm.add_animation(
        "idle", "loop", 2.4,
        _biped_idle_tracks(
            vfx_bones, pauldron_names=("sode_pauldron_l", "sode_pauldron_r"),
            core_bone=None, extra_tracks=oni_idle_extra, has_cape=False,
        ),
    )
    # 2. walk (1.4s)
    asm.add_animation(
        "walk", "loop", 1.4,
        _biped_walk_tracks(vfx_bones, pauldron_names=("sode_pauldron_l", "sode_pauldron_r"), has_cape=False),
    )

    # 3. attack = SIG-06b: grounded/low-leap front dual-katana X-cleave (3.1s, pelvis y <= 3.6, arms z <= 44 deg)
    atk: AnimTracks = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.60, (0.0, -1.6, 2.4), "catmullrom"),
            ("position", 1.21, (0.0, 3.2, -4.6), "catmullrom"),
            ("position", 1.56, (0.0, 2.8, -5.2), "catmullrom"),
            ("position", 1.78, (0.0, -1.2, -10.4), "linear"),
            ("position", 2.41, (0.0, -0.6, -7.2), "catmullrom"),
            ("position", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.60, (12.0, -20.0, -4.0), "catmullrom"),
            ("rotation", 1.21, (-8.0, -18.0, 4.0), "catmullrom"),
            ("rotation", 1.56, (-6.0, -22.0, 4.0), "catmullrom"),
            ("rotation", 1.78, (18.0, -12.0, 0.0), "linear"),
            ("rotation", 2.41, (10.0, -24.0, 0.0), "catmullrom"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.60, (14.0, -16.0, 0.0), "catmullrom"),
            ("rotation", 1.21, (-12.0, -14.0, 0.0), "catmullrom"),
            ("rotation", 1.56, (-14.0, -16.0, 0.0), "catmullrom"),
            ("rotation", 1.78, (22.0, -8.0, 0.0), "linear"),
            ("rotation", 2.41, (10.0, -14.0, 0.0), "catmullrom"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "neck": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.28, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.90, (10.0, 0.0, 0.0), "linear"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.32, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.94, (14.0, 0.0, 0.0), "linear"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "sode_pauldron_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.26, (0.0, 0.0, -22.0), "linear"),
            ("rotation", 1.88, (0.0, 0.0, 14.0), "linear"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "sode_pauldron_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.26, (0.0, 0.0, 22.0), "linear"),
            ("rotation", 1.88, (0.0, 0.0, -14.0), "linear"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.60, (-40.0, 0.0, 14.0), "catmullrom"),
            ("rotation", 1.21, (-26.0, 0.0, 12.0), "linear"),
            ("rotation", 1.81, (-44.0, 0.0, 14.0), "linear"),
            ("rotation", 2.41, (-20.0, 0.0, 10.0), "catmullrom"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (52.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.28, (36.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.88, (54.0, 0.0, 0.0), "linear"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_foot": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.78, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.00, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.60, (-34.0, 0.0, -14.0), "catmullrom"),
            ("rotation", 1.21, (22.0, 0.0, -12.0), "linear"),
            ("rotation", 1.81, (26.0, 0.0, -14.0), "linear"),
            ("rotation", 2.41, (14.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (46.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.88, (46.0, 0.0, 0.0), "linear"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_foot": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.78, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.00, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.60, (-20.0, 18.0, 40.0), "catmullrom"),
            ("rotation", 1.21, (-54.0, 24.0, 44.0), "catmullrom"),
            ("rotation", 1.56, (-58.0, 26.0, 44.0), "catmullrom"),
            ("rotation", 1.78, (-38.0, -16.0, 34.0), "linear"),
            ("rotation", 2.41, (-30.0, 16.0, 40.0), "catmullrom"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (-16.0, 0.0, 14.0), "catmullrom"),
            ("rotation", 1.84, (14.0, 0.0, 16.0), "linear"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_hand": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.28, (14.0, 0.0, 16.0), "catmullrom"),
            ("rotation", 1.88, (22.0, 0.0, 18.0), "linear"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.60, (-20.0, -18.0, -40.0), "catmullrom"),
            ("rotation", 1.21, (-54.0, -24.0, -44.0), "catmullrom"),
            ("rotation", 1.56, (-58.0, -26.0, -44.0), "catmullrom"),
            ("rotation", 1.78, (-38.0, 16.0, -34.0), "linear"),
            ("rotation", 2.41, (-30.0, -16.0, -40.0), "catmullrom"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (-16.0, 0.0, -14.0), "catmullrom"),
            ("rotation", 1.84, (14.0, 0.0, -16.0), "linear"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_hand": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.28, (14.0, 0.0, -16.0), "catmullrom"),
            ("rotation", 1.88, (22.0, 0.0, -18.0), "linear"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "katana_l": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.26, (-10.0, 14.0, -28.0), "catmullrom"),
            ("rotation", 1.82, (32.0, 0.0, -24.0), "linear"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "katana_r": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.26, (-10.0, -14.0, 28.0), "catmullrom"),
            ("rotation", 1.82, (32.0, 0.0, 24.0), "linear"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "sashimono_pole": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.26, (12.0, 0.0, 6.0), "linear"),
            ("rotation", 1.92, (16.0, 0.0, -6.0), "catmullrom"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "sashimono_flag_top": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.36, (32.0, 0.0, 10.0), "linear"),
            ("rotation", 2.02, (48.0, 0.0, -8.0), "catmullrom"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "sashimono_flag_bot": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.48, (42.0, 0.0, 14.0), "catmullrom"),
            ("rotation", 2.16, (58.0, 0.0, -12.0), "catmullrom"),
            ("rotation", 3.1, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_cross_slash": _pulse_vfx_track(
            1.52, 1.76, 2.48, 2.86, 3.1,
            peak_scale=(1.38, 1.38, 1.25),
            pos_start=(0.0, 1.0, -6.0), pos_peak=(0.0, -1.5, -10.5),
        ),
        "vfx_flame_ring": _pulse_vfx_track(
            1.56, 1.82, 2.58, 2.94, 3.1,
            peak_scale=(1.42, 1.15, 1.42),
            rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, 360.0, 0.0),
            pos_start=(0.0, 0.0, -4.0), pos_peak=(0.0, 0.0, -8.5),
        ),
    }
    asm.add_animation("attack", "once", 3.1, atk)

    # 4. skill_cast = Oni War-Banner Roar (2.6s)
    cast: AnimTracks = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.7, (0.0, -1.5, 0.0), "catmullrom"),
            ("position", 1.6, (0.0, 2.5, 0.0), "catmullrom"),
            ("position", 2.6, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (-14.0, 180.0, 0.0), "catmullrom"),
            ("rotation", 1.9, (-16.0, 180.0, 0.0), "catmullrom"),
            ("rotation", 2.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (-112.0, 0.0, 44.0), "catmullrom"),
            ("rotation", 1.9, (-108.0, 0.0, 48.0), "catmullrom"),
            ("rotation", 2.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (-112.0, 0.0, -44.0), "catmullrom"),
            ("rotation", 1.9, (-108.0, 0.0, -48.0), "catmullrom"),
            ("rotation", 2.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_flame_ring": _pulse_vfx_track(0.55, 0.95, 1.95, 2.35, 2.6, peak_scale=(1.45, 1.2, 1.45), rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, -360.0, 0.0)),
        "vfx_cross_slash": _hide_vfx_tracks(["vfx_cross_slash"], 2.6)["vfx_cross_slash"],
    }
    asm.add_animation("skill_cast", "once", 2.6, cast)
    # 5. death (1.8s)
    asm.add_animation("death", "hold_on_last_frame", 1.8, _biped_death_tracks(vfx_bones, has_cape=False))
    return asm


ORGANIC_BOSS_BUILDERS: Dict[str, Callable[..., Any]] = {
    "abyssal_sovereign_boss": build_abyssal_sovereign_boss,
    "soul_reaper_wraith": build_soul_reaper_wraith,
    "clockwork_titan_boss": build_clockwork_titan_boss,
    "crystal_colossus_boss": build_crystal_colossus_boss,
    "abyssal_arachnid_queen": build_abyssal_arachnid_queen,
    "shogun_samurai_boss": build_shogun_samurai_boss,
    "oni_shogun_overlord_hybrid": build_oni_shogun_overlord_hybrid,
}


# ---------------------------------------------------------------------------
# Export, Render, Judge v6.5 Audit & Staging Pipeline
# ---------------------------------------------------------------------------


def generate_organic_boss(
    asset_id: str,
    out_dir: Path | str,
    render_gifs: bool = True,
    gif_size: int = 480,
    gif_frames: int = 36,
    backdrop: str = "auto",
    run_judge: bool = True,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Build, export, OBB-audit, render, and Judge v6.5 evaluate one organic boss."""
    if asset_id not in ORGANIC_BOSS_BUILDERS:
        raise KeyError(f"Unknown organic boss '{asset_id}'; valid: {sorted(ORGANIC_BOSS_BUILDERS)}")

    spec = ORGANIC_BOSS_SPECS[asset_id]
    base_dir = Path(out_dir)
    base_dir.mkdir(parents=True, exist_ok=True)

    asm = ORGANIC_BOSS_BUILDERS[asset_id](palette_override=palette_override)
    bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()
    obb = omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel")

    bb_path = base_dir / f"{asset_id}.bbmodel"
    albedo_path = base_dir / f"{asset_id}.png"
    emissive_path = base_dir / f"{asset_id}_e.png"

    bb_path.write_text(json.dumps(bb_dict, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    albedo_path.write_bytes(albedo_bytes)
    emissive_path.write_bytes(emissive_bytes)

    result: Dict[str, Any] = {
        "asset_id": asset_id,
        "title": spec.title,
        "archetype": spec.archetype,
        "signature_id": spec.signature_id,
        "action_clip": spec.action_clip,
        "action_label": spec.action_label,
        "bbmodel_path": str(bb_path),
        "albedo_png_path": str(albedo_path),
        "emissive_png_path": str(emissive_path),
        "obb_audit": obb,
    }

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
            backdrop=backdrop,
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
            backdrop=backdrop,
        )
        result["render"] = {"turntable": tt_info, "action": act_info}

    if run_judge:
        result["judge"] = omj.judge_model(
            bb_path,
            archetype=spec.archetype,
            prompt_hints=spec.prompt_hints,
            target_style_school="cinematic_boss",
            strict_commercial=True,
        )

    return result


def stage_v695_organic_bosses(
    out_dir: Path | str = DEFAULT_STAGING_DIR,
    gif_size: int = 480,
    gif_frames: int = 36,
    backdrop: str = "auto",
) -> Dict[str, Any]:
    """Generate, render, Judge v6.5 audit, and stage all 7 Wave v6.9.5 organic bosses."""
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    entries: List[Dict[str, Any]] = []

    for asset_id in ORGANIC_BOSS_SPECS:
        res = generate_organic_boss(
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
        v64 = jrep.get("v64_style_commercial") or {}
        v65 = jrep.get("v65_organic_choreography") or {}
        axes = jrep.get("subscores") or {}
        entries.append(
            {
                "asset_id": asset_id,
                "title": res["title"],
                "archetype": res["archetype"],
                "signature_id": res["signature_id"],
                "action_clip": res["action_clip"],
                "action_label": res["action_label"],
                "bbmodel_path": res["bbmodel_path"],
                "albedo_png": res["albedo_png_path"],
                "emissive_png": res["emissive_png_path"],
                "turntable_gif": str(target_dir / f"{asset_id}_turntable.gif"),
                "action_gif": str(target_dir / f"{asset_id}_action.gif"),
                "contact_png": str(target_dir / f"{asset_id}_contact.png"),
                "backdrop": backdrop,
                "size": gif_size,
                "obb_interpenetrating_pairs": int(obb.get("interpenetrating_pairs", 0)),
                "obb_coplanar_zfight_pairs": int(obb.get("coplanar_zfight_pairs", 0)),
                "socket_hinge_pairs": int(obb.get("socket_hinge_pairs", 0)),
                "joint_air_gap_pairs": int(gap_au.get("air_gap_pairs", 0)),
                "alpha_cutout_plane_count": int(obb.get("alpha_cutout_plane_count", 0)),
                "inflate_nonzero_count": int((obb.get("inflate_stats") or {}).get("nonzero_count", 0)),
                "rotated_cubes_pct": float(v64.get("rotated_cubes_pct", 0.0)),
                "max_single_cube_volume_share": float(v65.get("max_single_cube_volume_share", 0.0)),
                "largest_cube_name": str(v65.get("largest_cube_name", "")),
                "chamfer_facet_ratio": float(v65.get("chamfer_facet_ratio", 0.0)),
                "choreography_variety_score": float(v65.get("choreography_variety_score", 0.0)),
                "choreography_metrics": dict(v65.get("choreography_metrics") or {}),
                "commercial_anim_ready": bool((v64.get("commercial_anim_states") or {}).get("commercial_ready", False)),
                "judge_version": str(jrep.get("judge_version", "")),
                "judge_score": float(jrep.get("score", 0.0)),
                "judge_grade": str(jrep.get("grade", "")),
                "axis_scores": {k: float(v) for k, v in axes.items()},
                "prescription_codes": [str(p.get("code", "")) for p in (jrep.get("prescriptions") or [])],
            }
        )

    scores = [e["judge_score"] for e in entries]
    manifest = {
        "wave": "v6.9.5",
        "title": "Wave v6.9.5 De-Boxified Organic Bosses & Signature Choreographies",
        "judge_version": omj.JUDGE_VERSION,
        "staging_dir": str(target_dir),
        "asset_count": len(entries),
        "mean_judge_score": round(sum(scores) / max(1, len(scores)), 2),
        "min_judge_score": round(min(scores), 2) if scores else 0.0,
        "all_grade_s": all(e["judge_grade"] == "S" and e["judge_score"] >= 94.0 for e in entries),
        "all_obb_zero_zero": all(
            e["obb_interpenetrating_pairs"] == 0 and e["obb_coplanar_zfight_pairs"] == 0
            for e in entries
        ),
        "all_deboxified": all(e["max_single_cube_volume_share"] <= 0.085 for e in entries),
        "all_rotated_55pct": all(e["rotated_cubes_pct"] >= 55.0 for e in entries),
        "assets": entries,
    }
    manifest_path = target_dir / "manifest_v695_organic_bosses.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Build, render, and audit Wave v6.9.5 organic bosses.")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_STAGING_DIR)
    ap.add_argument("--size", type=int, default=480)
    ap.add_argument("--frames", type=int, default=36)
    ap.add_argument("--backdrop", type=str, default="auto")
    ap.add_argument("--only", type=str, default="", help="Optional single asset_id to build")
    ap.add_argument("--no-gifs", action="store_true")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    if args.only:
        res = generate_organic_boss(
            args.only,
            args.out_dir,
            render_gifs=not args.no_gifs,
            gif_size=args.size,
            gif_frames=args.frames,
            backdrop=args.backdrop,
            run_judge=True,
        )
        print(json.dumps({"asset_id": args.only, "obb": res["obb_audit"], "judge": res.get("judge")}, indent=2))
        return 0
    manifest = stage_v695_organic_bosses(
        out_dir=args.out_dir,
        gif_size=args.size,
        gif_frames=args.frames,
        backdrop=args.backdrop,
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
