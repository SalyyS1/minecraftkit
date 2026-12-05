#!/usr/bin/env python3
"""Wave v6.1 Structurally Distinct Blockbench Boss Archetypes.

Provides four clean-room articulated ModelEngine v4 boss archetypes with
zero-overlap/zero-zfight OBB geometry, multi-joint organic rest poses,
authentic borderless organic materials, and physics-driven animations:
  1. celestial_serpent_dragon  (9-segment S-coil Eastern Serpent Dragon)
  2. crimson_phoenix_boss      (Flame Phoenix with 3-seg wings + 5x3 ribbon tails)
  3. shogun_samurai_boss       (Kabuto/Menpo/Sode Shogun + curved Katana Iaido)
  4. abyssal_arachnid_queen    (8-leg 24-bone spider boss with 4-4 tripod gait)
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import omni_anim_engine as anim_engine


# ---------------------------------------------------------------------------
# Extra Material Definitions & Custom Face Detail Painters for Wave v6.1
# ---------------------------------------------------------------------------

V61_MATERIAL_DEFS: Dict[str, Tuple[str, bool, bool, str, str, str]] = {
    # Eastern Serpent Dragon organic scales & golden imperial mane
    "jade_scale": ("#159A72", False, False, "cloth_vibrant", "borderless", "scale_drake"),
    "jade_deep_scale": ("#0E6E54", False, False, "cloth_vibrant", "borderless", "scale_drake"),
    "jade_belly": ("#E8D296", False, False, "ivory_light", "borderless", "scale_drake"),
    "imperial_gold_mane": ("#F5C242", True, False, "metal_bright", "borderless", "fur_tuft"),
    # Crimson Phoenix layered flame plumage
    "phoenix_crimson": ("#D62839", False, False, "cloth_vibrant", "borderless", "feather_barb"),
    "phoenix_vermilion": ("#F25C2A", False, False, "cloth_vibrant", "borderless", "feather_barb"),
    "phoenix_gold": ("#F9B732", True, False, "metal_bright", "borderless", "feather_barb"),
    "phoenix_breast": ("#F2B950", False, False, "warm_fur", "borderless", "feather_barb"),
    # Shogun Samurai urushi lacquer, brushed gold & crimson silk
    "shogun_lacquer": ("#262C3D", True, False, "metal_dark", "borderless", "metal_brushed"),
    "shogun_gold": ("#F5C242", True, False, "metal_bright", "borderless", "metal_brushed"),
    "shogun_cloth": ("#C82333", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    # Abyssal Arachnid sculpted obsidian-violet chitin & venom emissives
    "arachnid_chitin": ("#2C223D", False, False, "metal_dark", "borderless", "scale_drake"),
    "arachnid_plum": ("#5A3B7E", False, False, "cloth_vibrant", "borderless", "scale_drake"),
    "arachnid_belly": ("#7C59A3", False, False, "cloth_vibrant", "borderless", "scale_drake"),
    "ruby_eye_glow": ("#E6193C", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "venom_glow": ("#B855FF", False, True, "emissive_vivid", "borderless", "energy_pulse"),
}

V61_ASSET_ARCHETYPES: Dict[str, str] = {
    "celestial_serpent_dragon": "dragon",
    "crimson_phoenix_boss": "dragon",
    "shogun_samurai_boss": "biped_boss",
    "abyssal_arachnid_queen": "biped_boss",
}


def paint_v61_detail(
    set_px: Callable[[int, int, Tuple[int, int, int], bool], None],
    face_name: str,
    fw: int,
    fh: int,
    detail: str,
    ramp: Sequence[Tuple[int, int, int]],
    accent_ramp: Sequence[Tuple[int, int, int]],
    gem_ramp: Sequence[Tuple[int, int, int]],
) -> None:
    """Paint specialized v6.1 boss face and rune details onto an atlas patch."""
    g_hi = gem_ramp[-1]
    g_mid = gem_ramp[max(0, len(gem_ramp) - 3)]
    a_hi = accent_ramp[min(5, len(accent_ramp) - 1)]
    dark = ramp[0]

    if detail == "eastern_dragon_head":
        if face_name in ("east", "west") and fw >= 5 and fh >= 4:
            eye_x = fw // 2 - 1 if face_name == "west" else fw // 2
            eye_y = max(1, fh // 2 - 1)
            set_px(eye_x, eye_y, (255, 255, 255), False)
            set_px(min(fw - 1, eye_x + 1), eye_y, g_hi, True)
            if eye_y + 1 < fh:
                set_px(eye_x, eye_y + 1, g_mid, True)
            set_px(eye_x, max(0, eye_y - 1), (18, 16, 22), False)
            set_px(min(fw - 1, eye_x + 1), max(0, eye_y - 1), a_hi, False)
        elif face_name == "north" and fw >= 5 and fh >= 4:
            ey = max(1, fh // 2 - 1)
            set_px(1, ey, g_hi, True)
            set_px(fw - 2, ey, g_hi, True)
            if fw >= 6:
                set_px(2, ey, (255, 255, 255), False)
                set_px(fw - 3, ey, (255, 255, 255), False)
            set_px(fw // 2, 1, a_hi, False)
            if fw >= 6:
                set_px(fw // 2 - 1, 1, a_hi, False)
    elif detail == "phoenix_head":
        if face_name in ("east", "west") and fw >= 4 and fh >= 4:
            eye_x = 1 if face_name == "west" else fw - 2
            eye_y = max(1, fh // 2 - 1)
            set_px(eye_x, eye_y, (255, 255, 255), False)
            if eye_y + 1 < fh:
                set_px(eye_x, eye_y + 1, g_hi, True)
            set_px(eye_x, max(0, eye_y - 1), (24, 14, 18), False)
            if fw >= 5:
                nxt = min(fw - 1, eye_x + 1) if face_name == "west" else max(0, eye_x - 1)
                set_px(nxt, eye_y, g_mid, True)
                set_px(nxt, max(0, eye_y - 1), a_hi, False)
        elif face_name == "north" and fw >= 4 and fh >= 4:
            ey = max(1, fh // 2 - 1)
            set_px(1, ey, (255, 255, 255), False)
            set_px(fw - 2, ey, (255, 255, 255), False)
            if ey + 1 < fh:
                set_px(1, ey + 1, g_hi, True)
                set_px(fw - 2, ey + 1, g_hi, True)
            set_px(fw // 2, 1, a_hi, False)
    elif detail == "menpo_face" and face_name == "north" and fw >= 6 and fh >= 6:
        for ly in range(1, fh // 2):
            for lx in range(1, fw - 1):
                set_px(lx, ly, (20, 22, 32), False)
        # Fierce glowing crimson-gold slit eyes with crisp 1px white catchlights inside visor slot
        eye_y = max(1, fh // 2 - 2) if fh >= 8 else max(1, fh // 2 - 1)
        set_px(1, eye_y, g_hi, True)
        set_px(2, eye_y, (255, 255, 255), False)
        set_px(fw - 2, eye_y, g_hi, True)
        set_px(fw - 3, eye_y, (255, 255, 255), False)
        if eye_y + 1 < fh // 2:
            set_px(1, eye_y + 1, a_hi, True)
            set_px(2, eye_y + 1, g_mid, True)
            set_px(fw - 2, eye_y + 1, a_hi, True)
            set_px(fw - 3, eye_y + 1, g_mid, True)
        crimson_mask = (196, 36, 52)
        for ly in range(fh // 2, fh - 1):
            for lx in range(1, fw - 1):
                set_px(lx, ly, crimson_mask, False)
        for lx in range(1, fw - 1):
            set_px(lx, fh // 2, a_hi, False)
        set_px(2, fh - 2, (242, 236, 224), False)
        set_px(fw - 3, fh - 2, (242, 236, 224), False)
        set_px(fw // 2, fh - 2, dark, False)
    elif detail == "arachnid_face" and face_name == "north" and fw >= 6 and fh >= 4:
        cy = max(1, fh // 2 - 1)
        set_px(fw // 2 - 1, cy, (255, 255, 255), False)
        set_px(fw // 2, cy, g_hi, True)
        set_px(1, cy, g_mid, True)
        set_px(fw - 2, cy, g_mid, True)
        set_px(2, min(fh - 1, cy + 1), g_hi, True)
        set_px(fw - 3, min(fh - 1, cy + 1), g_hi, True)
    elif detail == "venom_abdomen" and face_name == "up" and fw >= 6 and fh >= 6:
        cx = fw // 2
        for ly in range(2, fh - 2):
            set_px(cx, ly, g_hi, True)
            if cx - 1 >= 1:
                set_px(cx - 1, ly, g_mid, True)
        for dx in (-2, 1):
            if 1 <= cx + dx < fw - 1:
                set_px(cx + dx, 2, g_mid, True)
                set_px(cx + dx, fh - 3, g_mid, True)


def _xw(sgn: float, a: float, b: float) -> Tuple[float, float]:
    return (a, b) if sgn > 0 else (-b, -a)


# ---------------------------------------------------------------------------
# Archetype 1: Celestial Serpent Dragon (Eastern Long Than)
# ---------------------------------------------------------------------------


def build_celestial_serpent_dragon(
    assembler_cls: type,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Any:
    """Build a 9-segment undulating S-coil Eastern Serpent Dragon with antlers, whiskers, and breath."""
    asm = assembler_cls(
        "celestial_serpent_dragon",
        accent_material="imperial_gold_mane",
        gem_material="gold_glow",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-22.0, 0.0, -22.0], [22.0, 44.0, 22.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 19.0, -6.0], parent="root")

    # Central chest hub in majestic elevated floating aerial cloud-coil posture (y = 10..28v!)
    by = 23.0
    asm.add_bone("body", [0.0, by, -6.5], parent="root", rotation=[8.0, 0.0, 0.0])
    asm.add_cube("body", "chest_core", [-3.7, by - 3.2, -10.4], [3.7, by + 3.2, -3.2], material="jade_scale", detail="dragon_body")
    asm.add_cube("body", "chest_belly", [-2.6, by - 4.4, -10.0], [2.6, by - 3.35, -3.6], material="jade_belly")
    asm.add_cube("body", "chest_collar", [-3.4, by - 2.6, -11.7], [3.4, by + 2.6, -10.55], material="jade_deep_scale")
    asm.add_cube(
        "body", "chest_collar_trim", [-3.4, by - 2.6, -11.7], [3.4, by + 2.6, -10.55],
        inflate=0.18, material="imperial_gold_mane",
    )

    # Lush dorsal & shoulder imperial golden mane + jade crest (structural imperial_mane + MEG ef_ anchor)
    asm.add_bone("imperial_mane", [0.0, by + 3.0, -6.8], parent="body")
    asm.add_cube(
        "imperial_mane", "chest_mane_base", [-1.2, by + 2.6, -9.8], [1.2, by + 4.0, -4.0],
        material="imperial_gold_mane",
    )
    asm.add_cutout_plane(
        "imperial_mane", "chest_mane_front", [0.0, by + 4.05, -10.2], [0.0, by + 8.4, -3.6],
        plane_axis="x", profile="dorsal_fin_crest", material="imperial_gold_mane", emissive_tip=True,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        x0, x1 = _xw(sgn, 3.85, 6.8)
        asm.add_cutout_plane(
            "imperial_mane", f"shoulder_mane_{tag}", [x0, by - 0.2, -7.2], [x1, by + 3.8, -7.2],
            plane_axis="z", profile="fur_cheek_ruff", material="imperial_gold_mane",
            origin=[3.85 * sgn, by + 1.8, -7.2], rotation=[0.0, 14.0 * sgn, -12.0 * sgn],
            flip_u=(sgn < 0), emissive_tip=True,
        )
    asm.add_bone("ef_imperial_mane", [0.0, by + 4.2, -6.8], parent="imperial_mane")

    # Rising S-curved Eastern Dragon Neck (2 socketed segments tucked cleanly into parent)
    asm.add_bone("neck_1", [0.0, by + 0.4, -11.4], parent="body", rotation=[24.0, 0.0, 0.0])
    asm.add_cube("neck_1", "neck_1_seg", [-3.0, by - 1.7, -17.8], [3.0, by + 2.9, -10.9], material="jade_scale", detail="dragon_body")
    asm.add_cube("neck_1", "neck_1_belly", [-2.1, by - 2.8, -17.4], [2.1, by - 1.82, -12.2], material="jade_belly")
    asm.add_cutout_plane(
        "neck_1", "neck_1_mane", [0.0, by + 2.96, -17.2], [0.0, by + 6.9, -13.4],
        plane_axis="x", profile="dorsal_fin_crest", material="imperial_gold_mane", emissive_tip=True,
    )

    asm.add_bone("neck_2", [0.0, by + 0.8, -17.5], parent="neck_1", rotation=[16.0, 0.0, 0.0])
    asm.add_cube("neck_2", "neck_2_seg", [-2.55, by - 1.25, -23.6], [2.55, by + 2.75, -16.9], material="jade_scale", detail="dragon_body")
    asm.add_cube("neck_2", "neck_2_belly", [-1.8, by - 2.3, -23.1], [1.8, by - 1.38, -18.2], material="jade_belly")
    asm.add_cutout_plane(
        "neck_2", "neck_2_mane", [0.0, by + 2.82, -22.9], [0.0, by + 6.5, -19.5],
        plane_axis="x", profile="dorsal_fin_crest", material="imperial_gold_mane", emissive_tip=True,
    )

    # Antlered Eastern Dragon Head (socketed into neck_2)
    asm.add_bone("h_head", [0.0, by + 0.9, -23.3], parent="neck_2", rotation=[-40.0, 0.0, 0.0])
    asm.add_cube("h_head", "skull_main", [-3.5, by - 1.4, -31.2], [3.5, by + 4.5, -22.8], material="jade_scale", detail="eastern_dragon_head")
    asm.add_cube(
        "h_head", "snout_upper", [-2.3, by + 0.3, -37.8], [2.3, by + 3.2, -31.5],
        origin=[0.0, by + 3.0, -31.5], rotation=[-5.0, 0.0, 0.0], material="jade_scale", detail="dragon_snout_upper",
    )
    asm.add_cube("h_head", "snout_ridge", [-1.25, by + 3.4, -37.4], [1.25, by + 4.5, -32.4], material="imperial_gold_mane")
    asm.add_cube("h_head", "upper_fang_l", [1.2, by - 1.6, -37.1], [2.0, by - 0.4, -36.0], material="ivory")
    asm.add_cube("h_head", "upper_fang_r", [-2.0, by - 1.6, -37.1], [-1.2, by - 0.4, -36.0], material="ivory")

    # Golden brow crests, cutout cheek ruffs, and majestic branched antlers
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        bx0, bx1 = _xw(sgn, 1.4, 3.6)
        asm.add_cube(
            "h_head", f"brow_{tag}", [bx0, by + 4.85, -31.0], [bx1, by + 5.95, -27.2],
            origin=[2.5 * sgn, by + 4.85, -27.2], rotation=[10.0, 8.0 * sgn, -10.0 * sgn],
            material="imperial_gold_mane",
        )
        cx0, cx1 = _xw(sgn, 3.85, 6.8)
        asm.add_cutout_plane(
            "h_head", f"cheek_mane_{tag}", [cx0, by - 1.0, -28.0], [cx1, by + 3.2, -28.0],
            plane_axis="z", profile="fur_cheek_ruff", material="imperial_gold_mane",
            origin=[3.85 * sgn, by + 1.1, -28.0], rotation=[0.0, 18.0 * sgn, -10.0 * sgn],
            flip_u=(sgn < 0), emissive_tip=True,
        )
        ax0, ax1 = _xw(sgn, 1.8, 3.0)
        asm.add_cube(
            "h_head", f"antler_{tag}_stem", [ax0, by + 5.5, -26.4], [ax1, by + 11.4, -25.0],
            origin=[2.4 * sgn, by + 5.5, -25.7], rotation=[-24.0, 12.0 * sgn, -16.0 * sgn],
            material="ivory", detail="horn_carved",
        )
        tx0, tx1 = _xw(sgn, 4.0, 5.1)
        asm.add_cube(
            "h_head", f"antler_{tag}_tine", [tx0, by + 9.6, -28.2], [tx1, by + 13.6, -27.0],
            origin=[4.55 * sgn, by + 9.6, -27.6], rotation=[20.0, 8.0 * sgn, -22.0 * sgn],
            material="royal_gold",
        )
        ux0, ux1 = _xw(sgn, 4.1, 5.2)
        asm.add_cube(
            "h_head", f"antler_{tag}_tip", [ux0, by + 11.0, -23.6], [ux1, by + 17.0, -22.3],
            origin=[4.65 * sgn, by + 11.0, -22.95], rotation=[-32.0, 16.0 * sgn, -22.0 * sgn],
            material="ivory", detail="horn_carved",
        )

    # Hinged fanged jaw (socketed into skull_main) & golden imperial beard
    asm.add_bone("jaw", [0.0, by - 1.3, -30.5], parent="h_head", rotation=[-10.0, 0.0, 0.0])
    asm.add_cube("jaw", "lower_jaw", [-2.1, by - 3.3, -37.0], [2.1, by - 1.1, -29.8], material="jade_belly", detail="dragon_snout_lower")
    asm.add_cube(
        "jaw", "dragon_beard", [-1.45, by - 6.1, -35.8], [1.45, by - 3.9, -32.2],
        origin=[0.0, by - 3.9, -34.0], rotation=[16.0, 0.0, 0.0], material="imperial_gold_mane",
    )

    # Flowing 2-segment socketed golden dragon whiskers (whisker_l/r_1..2)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        w1 = f"whisker_{tag}_1"
        w2 = f"whisker_{tag}_2"
        asm.add_bone(w1, [2.15 * sgn, by + 1.0, -36.4], parent="h_head", rotation=[-10.0, -28.0 * sgn, -12.0 * sgn])
        wx0, wx1 = _xw(sgn, 1.8, 9.4)
        asm.add_cube(w1, f"{w1}_cube", [wx0, by + 0.45, -37.0], [wx1, by + 1.55, -35.8], material="imperial_gold_mane")

        asm.add_bone(w2, [9.2 * sgn, by + 1.0, -36.4], parent=w1, rotation=[-8.0, -24.0 * sgn, 20.0 * sgn])
        w2x0, w2x1 = _xw(sgn, 8.8, 15.8)
        asm.add_cube(w2, f"{w2}_cube", [w2x0, by + 0.55, -36.9], [w2x1, by + 1.45, -35.9], material="royal_gold")

    # 9-Segment Socketed Elevated Floating Aerial Cloud-Coil Spine (spine_1..spine_9, y=10..28v vertical S-wave!)
    spine_specs = [
        # (w, h, len, tuck, rx, ry, rz, has_fin, has_belly)
        (6.4, 5.6, 5.8, -0.10, 28.0, 16.0, 3.0, True, True),    # spine_1: dives smoothly from elevated chest into cloud trough
        (5.9, 5.1, 5.6, 0.35, 10.0, 14.0, 3.0, True, True),     # spine_2: graceful floating lower trough (~y=13v, clear of ground!)
        (5.4, 4.7, 5.5, 0.15, -46.0, -16.0, -3.0, True, True),  # spine_3: sweeps cleanly upward out of lower trough
        (4.9, 4.3, 5.3, 0.15, -40.0, -18.0, -3.0, True, True),  # spine_4: soars steeply up toward aerial cloud arch
        (4.4, 3.9, 5.1, 0.35, -10.0, -16.0, -2.0, True, True),  # spine_5: ascends toward high floating rear peak (~y=25v)
        (3.9, 3.5, 4.9, 0.25, 28.0, 14.0, 2.0, True, True),     # spine_6: crests majestically at high aerial arch (~y=28v)
        (3.4, 3.1, 4.7, 0.25, 38.0, 18.0, 2.0, True, False),    # spine_7: cascades smoothly into tail sweep
        (2.85, 2.65, 4.4, 0.30, -28.0, 14.0, -2.0, True, False),# spine_8: upturned celestial tail whip
        (2.3, 2.2, 4.1, 0.35, -18.0, -14.0, 0.0, False, False), # spine_9: high floating imperial tail fan
    ]
    z_cursor = -3.15
    prev_bone = "body"
    spine_3_z_mid = 0.0

    for idx, (sw, sh, slen, stuck, rx, ry, rz, has_fin, has_belly) in enumerate(spine_specs, start=1):
        bname = f"spine_{idx}"
        joint_z = z_cursor - 0.15
        asm.add_bone(bname, [0.0, by, joint_z], parent=prev_bone, rotation=[rx, ry, rz])
        y0 = by - sh * 0.5
        y1 = by + sh * 0.5
        z0 = z_cursor - stuck
        z1 = z_cursor + slen - stuck
        if idx == 3:
            spine_3_z_mid = 0.5 * (z0 + z1)
        mat_s = "jade_scale" if idx % 2 == 1 else "jade_deep_scale"
        asm.add_cube(bname, f"{bname}_seg", [-sw * 0.5, y0, z0], [sw * 0.5, y1, z1], material=mat_s, detail="dragon_body")
        if has_belly:
            bw = sw * 0.70
            asm.add_cube(bname, f"{bname}_belly", [-bw * 0.5, y0 - 0.92, z0 + 1.05], [bw * 0.5, y0 - 0.12, z1 - 0.35], material="jade_belly")
        if has_fin:
            fin_h = max(2.6, 4.4 - idx * 0.18)
            asm.add_cutout_plane(
                bname, f"{bname}_fin", [0.0, y1 + 0.08, z0 + 1.05], [0.0, y1 + 0.08 + fin_h, z1 - 0.25],
                plane_axis="x", profile="dorsal_fin_crest",
                material="imperial_gold_mane" if idx != 5 else "emerald_glow",
                emissive_tip=True,
            )
        if idx == 9:
            asm.add_cutout_plane(
                bname, "tail_fan_center", [0.0, by - 1.8, z1 + 0.12], [0.0, by + 2.4, z1 + 8.6],
                plane_axis="x", profile="tail_flame_tuft", material="imperial_gold_mane", emissive_tip=True,
            )
            asm.add_cutout_plane(
                bname, "tail_fan_left", [0.9, by, z1 + 0.25], [4.6, by, z1 + 7.6],
                plane_axis="y", profile="tail_flame_tuft", material="royal_gold",
                origin=[0.9, by, z1 + 0.25], rotation=[-8.0, 18.0, -10.0], emissive_tip=True,
            )
            asm.add_cutout_plane(
                bname, "tail_fan_right", [-4.6, by, z1 + 0.25], [-0.9, by, z1 + 7.6],
                plane_axis="y", profile="tail_flame_tuft", material="royal_gold",
                origin=[-0.9, by, z1 + 0.25], rotation=[-8.0, -18.0, 10.0], flip_u=True, emissive_tip=True,
            )
        prev_bone = bname
        z_cursor = z1

    # 4 Sleek Socketed Cloud-Riding Clawed Legs tucked dynamically in aerial flight (NOT standing flat on floor!)
    front_legs = [
        ("fl", 1.0, "body", 3.6, by - 1.4, -6.8),
        ("fr", -1.0, "body", -3.6, by - 1.4, -6.8),
    ]
    for tag, sgn, parent_b, hx, hy, hz in front_legs:
        up_b = f"leg_{tag}_upper"
        cl_b = f"leg_{tag}_claw"
        asm.add_bone(up_b, [hx, hy, hz], parent=parent_b, rotation=[-44.0, -14.0 * sgn, 28.0 * sgn])
        ux0, ux1 = _xw(sgn, 3.1, 5.3)
        asm.add_cube(up_b, f"{tag}_arm", [ux0, hy - 4.8, hz - 1.0], [ux1, hy + 0.4, hz + 1.0], material="jade_scale")
        asm.add_cutout_plane(
            up_b, f"{tag}_mane", [5.45 * sgn, hy - 4.2, hz - 0.6], [5.45 * sgn, hy - 0.4, hz + 2.4],
            plane_axis="x", profile="fur_cheek_ruff", material="imperial_gold_mane", emissive_tip=True,
        )
        asm.add_bone(cl_b, [4.2 * sgn, hy - 4.6, hz], parent=up_b, rotation=[56.0, 0.0, -18.0 * sgn])
        fx0, fx1 = _xw(sgn, 3.35, 5.05)
        asm.add_cube(cl_b, f"{tag}_fore", [fx0, hy - 9.2, hz - 0.85], [fx1, hy - 4.0, hz + 0.85], material="jade_deep_scale")
        asm.add_cube(cl_b, f"{tag}_talon_1", [fx0, hy - 10.3, hz - 2.3], [fx0 + 0.78, hy - 9.3, hz - 0.5], material="ivory")
        asm.add_cube(cl_b, f"{tag}_talon_2", [fx1 - 0.78, hy - 10.3, hz - 2.3], [fx1, hy - 9.3, hz - 0.5], material="ivory")

    rear_legs = [
        ("bl", 1.0, "spine_3", 2.6, by - 1.0, spine_3_z_mid),
        ("br", -1.0, "spine_3", -2.6, by - 1.0, spine_3_z_mid),
    ]
    for tag, sgn, parent_b, hx, hy, hz in rear_legs:
        up_b = f"leg_{tag}_upper"
        cl_b = f"leg_{tag}_claw"
        asm.add_bone(up_b, [hx, hy, hz], parent=parent_b, rotation=[34.0, 16.0 * sgn, 26.0 * sgn])
        ux0, ux1 = _xw(sgn, 2.15, 4.25)
        asm.add_cube(up_b, f"{tag}_thigh", [ux0, hy - 4.4, hz - 0.95], [ux1, hy + 0.35, hz + 0.95], material="jade_scale")
        asm.add_bone(cl_b, [3.2 * sgn, hy - 4.2, hz], parent=up_b, rotation=[-46.0, 0.0, -16.0 * sgn])
        fx0, fx1 = _xw(sgn, 2.35, 4.05)
        asm.add_cube(cl_b, f"{tag}_shin", [fx0, hy - 8.6, hz - 0.8], [fx1, hy - 3.6, hz + 0.8], material="jade_deep_scale")
        asm.add_cube(cl_b, f"{tag}_talon_1", [fx0, hy - 9.7, hz - 2.2], [fx0 + 0.75, hy - 8.7, hz - 0.45], material="ivory")
        asm.add_cube(cl_b, f"{tag}_talon_2", [fx1 - 0.75, hy - 9.7, hz - 2.2], [fx1, hy - 8.7, hz - 0.45], material="ivory")

    # VFX: Alpha-Cutout Celestial Dragon Orb Aura + Tapered Swirling Jade Vortex Breath (0.05v cross-planes!)
    py_c = by - 5.2
    pz_c = -19.5
    asm.add_bone("vfx_dragon_pearl", [0.0, py_c, pz_c], parent="body")
    asm.add_cutout_plane(
        "vfx_dragon_pearl", "dragon_orb_ring_a", [-3.2, py_c - 3.2, pz_c - 0.35], [3.2, py_c + 3.2, pz_c - 0.35],
        plane_axis="z", profile="solar_halo_arc", material="gold_glow", emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_dragon_pearl", "dragon_orb_ring_b", [-3.0, py_c - 3.0, pz_c + 0.35], [3.0, py_c + 3.0, pz_c + 0.35],
        plane_axis="z", profile="solar_halo_arc", material="emerald_glow",
        origin=[0.0, py_c, pz_c + 0.35], rotation=[0.0, 0.0, 180.0], emissive_tip=True, thickness=0.05,
    )

    breath_specs = [
        ("vfx_breath_1", -38.6, -45.2, 2.2, "gold_glow", "emerald_glow"),
        ("vfx_breath_2", -45.4, -53.2, 3.2, "emerald_glow", "spirit_fire_cyan"),
        ("vfx_breath_3", -53.4, -61.8, 4.1, "spirit_fire_cyan", "emerald_glow"),
    ]
    for b_idx, (vname, z_near, z_far, rad, mat_h, mat_v) in enumerate(breath_specs):
        asm.add_bone(vname, [0.0, by + 0.2, z_near], parent="h_head")
        asm.add_cutout_plane(
            vname, f"{vname}_h", [-rad, by + 0.2, z_far], [rad, by + 0.2, z_near],
            plane_axis="y", profile="vortex_flame_plume", material=mat_h,
            flip_v=True, emissive_tip=True, thickness=0.05,
        )
        asm.add_cutout_plane(
            vname, f"{vname}_vu", [0.0, by + 0.32, z_far], [0.0, by + 0.2 + rad, z_near],
            plane_axis="x", profile="vortex_flame_plume", material=mat_v,
            flip_u=True, emissive_tip=True, thickness=0.05,
        )
        asm.add_cutout_plane(
            vname, f"{vname}_vd", [0.0, by + 0.2 - rad, z_far], [0.0, by + 0.08, z_near],
            plane_axis="x", profile="vortex_flame_plume", material=mat_h,
            flip_u=True, flip_v=True, emissive_tip=True, thickness=0.05,
        )

    asm.add_animation("idle", "loop", 2.0, {"body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")]})
    asm.add_animation("attack", "once", 2.0, {"body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")]})
    return asm


# ---------------------------------------------------------------------------
# Archetype 2: Crimson Phoenix Boss (Flame Bird / Phuong Hoang Lua)
# ---------------------------------------------------------------------------


def build_crimson_phoenix_boss(
    assembler_cls: type,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Any:
    """Build a soaring Flame Phoenix with 3-seg swept flame wings and 5x3 flowing tail ribbons."""
    asm = assembler_cls(
        "crimson_phoenix_boss",
        accent_material="phoenix_gold",
        gem_material="gold_glow",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-26.0, 0.0, -26.0], [26.0, 42.0, 26.0], is_hitbox=True)
    asm.add_bone("ob_body", [0.0, 17.0, 0.0], parent="root")

    # Arched Avian Chest & Keel with flush breast plumage and recessed diamond solar medallion (<= 0.45v proud!)
    by = 17.5
    asm.add_bone("body", [0.0, by, 0.0], parent="root", rotation=[10.0, 0.0, 0.0])
    asm.add_cube("body", "chest_main", [-4.4, by - 3.6, -6.5], [4.4, by + 4.4, 3.4], material="phoenix_crimson", detail="dragon_body")
    asm.add_cube(
        "body", "breast_keel", [-2.6, by - 2.3, -7.42], [2.6, by + 2.5, -6.58],
        material="phoenix_vermilion",
    )
    asm.add_cube(
        "body", "back_mantle", [-3.8, by + 5.2, -5.4], [3.8, by + 6.9, 4.0],
        origin=[0.0, by + 5.2, -0.7], rotation=[6.0, 0.0, 0.0], material="phoenix_vermilion",
    )
    asm.add_cube("body", "rump_core", [-3.5, by - 2.4, 3.8], [3.5, by + 3.4, 9.2], material="phoenix_crimson")

    # Radiant Faceted Diamond Solar Chest Medallion tucked cleanly flush against breast plumage (<= 0.43v proud!)
    asm.add_bone("solar_crest", [0.0, by + 0.1, -7.35], parent="body")
    asm.add_cube(
        "solar_crest", "solar_core", [-1.05, by - 0.95, -7.85], [1.05, by + 1.15, -7.10],
        origin=[0.0, by + 0.1, -7.48], rotation=[0.0, 0.0, 45.0], material="magma_glow",
    )
    asm.add_inflate_trim(
        "solar_crest", "solar_core_shell", [-1.05, by - 0.95, -7.85], [1.05, by + 1.15, -7.10],
        inflate=0.10, origin=[0.0, by + 0.1, -7.48], rotation=[0.0, 0.0, 45.0], material="phoenix_gold",
    )
    asm.add_bone("ef_solar_crest", [0.0, by + 0.1, -7.95], parent="solar_crest")

    # Curved Socketed Avian Neck (2 segments tucked cleanly into chest & each other)
    asm.add_bone("neck_1", [0.0, by + 4.0, -6.5], parent="body", rotation=[20.0, 0.0, 0.0])
    asm.add_cube("neck_1", "neck_1_seg", [-2.5, by + 2.8, -12.8], [2.5, by + 6.9, -6.0], material="phoenix_crimson")
    asm.add_cutout_plane(
        "neck_1", "neck_1_hackle", [0.0, by + 6.98, -12.0], [0.0, by + 10.1, -7.8],
        plane_axis="x", profile="feather_covert", material="phoenix_vermilion", emissive_tip=True,
    )

    asm.add_bone("neck_2", [0.0, by + 4.4, -12.4], parent="neck_1", rotation=[14.0, 0.0, 0.0])
    asm.add_cube("neck_2", "neck_2_seg", [-2.1, by + 2.9, -18.4], [2.1, by + 6.6, -11.9], material="phoenix_vermilion")
    asm.add_cutout_plane(
        "neck_2", "neck_2_plume", [0.0, by + 6.68, -17.8], [0.0, by + 9.6, -13.6],
        plane_axis="x", profile="feather_covert", material="phoenix_gold", emissive_tip=True,
    )

    # Crested Phoenix Head (socketed into neck_2) with Hooked Royal-Gold Beak & Triple Swept Crest Plumes
    asm.add_bone("h_head", [0.0, by + 4.7, -18.0], parent="neck_2", rotation=[-40.0, 0.0, 0.0])
    asm.add_cube("h_head", "head_skull", [-2.8, by + 2.7, -25.4], [2.8, by + 7.9, -17.5], material="phoenix_crimson", detail="phoenix_head")
    asm.add_cube(
        "h_head", "beak_upper", [-1.5, by + 4.5, -29.4], [1.5, by + 6.8, -25.6],
        origin=[0.0, by + 6.5, -25.6], rotation=[-8.0, 0.0, 0.0], material="phoenix_gold",
    )
    asm.add_cube(
        "h_head", "beak_hook", [-1.1, by + 2.7, -31.1], [1.1, by + 5.4, -29.8],
        origin=[0.0, by + 5.4, -29.8], rotation=[-22.0, 0.0, 0.0], material="royal_gold",
    )
    asm.add_cutout_plane(
        "h_head", "crest_center", [0.0, by + 9.0, -24.0], [0.0, by + 18.8, -19.8],
        plane_axis="x", profile="feather_primary", material="phoenix_gold",
        origin=[0.0, by + 9.0, -21.9], rotation=[-24.0, 0.0, 0.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "h_head", "crest_left", [2.1, by + 9.0, -23.4], [2.1, by + 16.2, -19.8],
        plane_axis="x", profile="feather_covert", material="phoenix_vermilion",
        origin=[2.1, by + 9.0, -21.6], rotation=[-22.0, 14.0, -22.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "h_head", "crest_right", [-2.1, by + 9.0, -23.4], [-2.1, by + 16.2, -19.8],
        plane_axis="x", profile="feather_covert", material="phoenix_vermilion",
        origin=[-2.1, by + 9.0, -21.6], rotation=[-22.0, -14.0, 22.0], flip_u=True, emissive_tip=True,
    )

    asm.add_bone("jaw", [0.0, by + 3.9, -24.6], parent="h_head", rotation=[-10.0, 0.0, 0.0])
    asm.add_cube("jaw", "beak_lower", [-1.2, by + 2.7, -28.5], [1.2, by + 4.1, -24.4], material="phoenix_gold")

    # Slender Feathered Avian Raptor Legs + Golden Talons (tapered thighs + feathered leg plumes, grounded at y=0.2)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        cx = 2.9 * sgn
        th = f"leg_{tag}_thigh"
        tl = f"leg_{tag}_talon"
        asm.add_bone(th, [cx, 13.4, 0.4], parent="root", rotation=[14.0, 6.0 * sgn, 6.0 * sgn])
        asm.add_cube(th, f"thigh_{tag}", [cx - 1.05, 8.2, -0.65], [cx + 1.05, 13.45, 1.45], material="phoenix_crimson")
        asm.add_cutout_plane(
            th, f"thigh_plume_{tag}", [cx, 7.2, 1.52], [cx, 13.0, 4.1],
            plane_axis="x", profile="feather_covert", material="phoenix_vermilion", emissive_tip=True, thickness=0.05,
        )

        asm.add_bone(tl, [cx, 8.4, 0.4], parent=th, rotation=[-16.0, 0.0, -5.0 * sgn])
        asm.add_cube(tl, f"tarsus_{tag}", [cx - 0.68, 1.4, -0.32], [cx + 0.68, 8.9, 1.08], material="phoenix_gold")
        asm.add_cube(tl, f"talon_{tag}_c", [cx - 0.40, 0.2, -3.4], [cx + 0.40, 1.2, -0.45], material="royal_gold")
        asm.add_cube(
            tl, f"talon_{tag}_in", [cx - 1.90 * sgn - 0.36, 0.2, -3.1], [cx - 1.90 * sgn + 0.36, 1.2, -0.6],
            origin=[cx - 1.90 * sgn, 0.7, -0.6], rotation=[0.0, -24.0 * sgn, 0.0], material="royal_gold",
        )
        asm.add_cube(
            tl, f"talon_{tag}_out", [cx + 1.90 * sgn - 0.36, 0.2, -3.1], [cx + 1.90 * sgn + 0.36, 1.2, -0.6],
            origin=[cx + 1.90 * sgn, 0.7, -0.6], rotation=[0.0, 24.0 * sgn, 0.0], material="royal_gold",
        )

    # HUGE 3-Segment Socketed Continuous Feathered Flame Wings (dense overlapping covert + primary plumage, ZERO rear slits!)
    wy = by + 3.4
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        wr = f"wing_{tag}_root"
        wm = f"wing_{tag}_mid"
        wt = f"wing_{tag}_tip"

        asm.add_bone(wr, [4.2 * sgn, wy, -2.6], parent="body", rotation=[10.0, -10.0 * sgn, 24.0 * sgn])
        sx0, sx1 = _xw(sgn, 3.6, 15.0)
        asm.add_cube(wr, f"{wr}_spar", [sx0, wy - 1.0, -3.8], [sx1, wy + 1.2, -1.4], material="phoenix_crimson")
        # Wide overlapping scalloped covert planes completely sealing inner wing from rear view
        for fi, (fxa, fxb, fz1, fmat, frot, fy_off) in enumerate((
            (3.8, 10.6, 9.2, "phoenix_crimson", 10.0, 0.32),
            (9.2, 15.2, 10.6, "phoenix_vermilion", 12.0, -0.22),
        )):
            cx0, cx1 = _xw(sgn, fxa, fxb)
            asm.add_cutout_plane(
                wr, f"{wr}_cov_{fi}", [cx0, wy + fy_off, -1.35], [cx1, wy + fy_off, fz1],
                plane_axis="y", profile="feather_covert", material=fmat,
                origin=[0.5 * (cx0 + cx1), wy + fy_off, -1.35], rotation=[frot, 0.0, 0.0],
                flip_u=(sgn < 0), emissive_tip=True,
            )

        asm.add_bone(wm, [14.8 * sgn, wy, -2.6], parent=wr, rotation=[4.0, -10.0 * sgn, -10.0 * sgn])
        mx0, mx1 = _xw(sgn, 14.2, 25.4)
        asm.add_cube(wm, f"{wm}_spar", [mx0, wy - 0.85, -3.6], [mx1, wy + 1.0, -1.6], material="phoenix_vermilion")
        # Continuous upper covert blanket overlapping secondary flight feathers (eliminates rear feather slits!)
        mcx0, mcx1 = _xw(sgn, 14.4, 25.3)
        asm.add_cutout_plane(
            wm, f"{wm}_cov_top", [mcx0, wy + 0.42, -1.55], [mcx1, wy + 0.42, 6.8],
            plane_axis="y", profile="feather_covert", material="phoenix_vermilion",
            origin=[0.5 * (mcx0 + mcx1), wy + 0.42, -1.55], rotation=[12.0, 0.0, 0.0],
            flip_u=(sgn < 0), emissive_tip=False,
        )
        for fi, (fxa, fxb, fz1, fmat, frot, fy_off) in enumerate((
            (14.3, 20.6, 12.2, "phoenix_vermilion", 14.0, -0.05),
            (19.4, 25.4, 13.4, "phoenix_gold", 16.0, -0.45),
        )):
            cx0, cx1 = _xw(sgn, fxa, fxb)
            asm.add_cutout_plane(
                wm, f"{wm}_sec_{fi}", [cx0, wy + fy_off, -1.55], [cx1, wy + fy_off, fz1],
                plane_axis="y", profile="feather_primary", material=fmat,
                origin=[0.5 * (cx0 + cx1), wy + fy_off, -1.55], rotation=[frot, -2.0 * sgn, 0.0],
                flip_u=(sgn < 0), emissive_tip=True,
            )

        asm.add_bone(wt, [25.2 * sgn, wy, -2.6], parent=wm, rotation=[-6.0, -12.0 * sgn, -16.0 * sgn])
        tx0, tx1 = _xw(sgn, 24.6, 35.4)
        asm.add_cube(wt, f"{wt}_spar", [tx0, wy - 0.65, -3.4], [tx1, wy + 0.75, -1.8], material="phoenix_gold")
        for fi, (fxa, fxb, fz0, fz1, fmat, fy_off, ry_fan) in enumerate((
            (24.8, 37.6, -1.75, 5.2, "phoenix_gold", 0.24, -6.0),
            (24.8, 35.6, 4.2, 11.4, "fire_mid", -0.24, -16.0),
        )):
            px0, px1 = _xw(sgn, fxa, fxb)
            asm.add_cutout_plane(
                wt, f"{wt}_pinion_{fi}", [px0, wy + fy_off, fz0], [px1, wy + fy_off, fz1],
                plane_axis="y", profile="feather_primary", material=fmat,
                origin=[24.8 * sgn, wy + fy_off, 0.5 * (fz0 + fz1)], rotation=[0.0, ry_fan * sgn, 0.0],
                flip_u=(sgn < 0), emissive_tip=True,
            )

    # 5 Dramatic Arching Socketed Ribbon Tail Streamers (tail_ribbon_0..4, 3 segments each = 15 bones!)
    ribbon_cfgs = [
        (0, -3.25, -42.0, 7.2, 7.4, 7.2, -14.0),
        (1, -1.55, -20.0, 8.2, 8.6, 8.0, -18.0),
        (2, 0.0, 0.0, 9.2, 9.8, 9.0, -22.0),
        (3, 1.55, 20.0, 8.2, 8.6, 8.0, -18.0),
        (4, 3.25, 42.0, 7.2, 7.4, 7.2, -14.0),
    ]
    for r_idx, rx_off, ry_fan, lb, lm, lt, rx_lift in ribbon_cfgs:
        rb = f"tail_ribbon_{r_idx}_base"
        rm = f"tail_ribbon_{r_idx}_mid"
        rt = f"tail_ribbon_{r_idx}_tip"
        z_start = 8.7
        y_base = by + 1.6 - abs(r_idx - 2) * 0.45

        asm.add_bone(rb, [rx_off, y_base, z_start], parent="body", rotation=[rx_lift, ry_fan, 0.0])
        asm.add_cube(rb, f"{rb}_cube", [rx_off - 0.52, y_base - 0.46, z_start - 0.35], [rx_off + 0.52, y_base + 0.46, z_start + lb], material="phoenix_crimson")

        zm0 = z_start + lb - 0.15
        asm.add_bone(rm, [rx_off, y_base, zm0], parent=rb, rotation=[-14.0, 0.0, 0.0])
        asm.add_cube(rm, f"{rm}_cube", [rx_off - 0.44, y_base - 0.38, zm0 - 0.45], [rx_off + 0.44, y_base + 0.38, zm0 + lm], material="phoenix_vermilion")
        if r_idx in (0, 2, 4):
            asm.add_cutout_plane(
                rm, f"{rm}_vane", [rx_off, y_base + 0.44, zm0 + 0.6], [rx_off, y_base + 2.6, zm0 + lm - 0.4],
                plane_axis="x", profile="dorsal_fin_crest", material="phoenix_gold", emissive_tip=True, thickness=0.05,
            )

        zt0 = zm0 + lm - 0.15
        asm.add_bone(rt, [rx_off, y_base, zt0], parent=rm, rotation=[20.0, 0.0, 0.0])
        asm.add_cube(rt, f"{rt}_plume", [rx_off - 0.72, y_base - 0.32, zt0 - 0.45], [rx_off + 0.72, y_base + 0.32, zt0 + lt * 0.52], material="phoenix_gold")
        asm.add_cutout_plane(
            rt, f"{rt}_eye", [rx_off - 1.85, y_base, zt0 + lt * 0.56], [rx_off + 1.85, y_base, zt0 + lt * 1.30],
            plane_axis="y", profile="tail_flame_tuft",
            material="fire_mid" if r_idx % 2 == 0 else "magma_glow",
            emissive_tip=True, thickness=0.05,
        )

    # VFX: Blazing Feathered Solar Halo Nova Ring (0.05v alpha-cutout solar_halo_arc planes, ZERO chunky bricks!)
    asm.add_bone("vfx_solar_ring", [0.0, by + 4.0, -13.0], parent="root")
    for k in range(6):
        ang_deg = k * 60.0
        ang_rad = math.radians(ang_deg)
        rad = 13.8
        px = rad * math.cos(ang_rad)
        py = by + 4.0 + rad * math.sin(ang_rad)
        z_off = -13.0 + (0.25 if k % 2 == 0 else -0.25)
        asm.add_cutout_plane(
            "vfx_solar_ring",
            f"solar_arc_{k}",
            [px - 5.2, py - 2.4, z_off],
            [px + 5.2, py + 2.4, z_off],
            plane_axis="z",
            profile="solar_halo_arc",
            material="fire_mid" if k % 2 == 0 else "gold_glow",
            origin=[px, py, z_off],
            rotation=[0.0, 0.0, ang_deg - 90.0],
            emissive_tip=True,
            thickness=0.05,
        )

    asm.add_animation("idle", "loop", 2.0, {"body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")]})
    asm.add_animation("attack", "once", 1.8, {"body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.8, (0, 0, 0), "catmullrom")]})
    return asm


# ---------------------------------------------------------------------------
# Archetype 3: Shogun Samurai Boss (Kabuto, Menpo, Sode, Curved Katana)
# ---------------------------------------------------------------------------


def build_shogun_samurai_boss(
    assembler_cls: type,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Any:
    """Build an authentic Japanese Shogun Samurai Boss with kuwagata kabuto and curved katana."""
    asm = assembler_cls(
        "shogun_samurai_boss",
        accent_material="shogun_gold",
        gem_material="crimson_glow",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-14.0, 0.0, -14.0], [14.0, 56.0, 14.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 22.0, 0.0], parent="root")

    # 2-Segment Socketed Dynamic Wide Samurai Warrior Stance Legs (haidate + suneate + waraji on y=0.0)
    for tag, sgn in (("r", 1.0), ("l", -1.0)):
        cx = 4.9 * sgn
        th = f"leg_{tag}_thigh"
        sh = f"leg_{tag}_shin"
        asm.add_bone(th, [cx, 17.0, 0.0], parent="root", rotation=[-8.0, -10.0 * sgn, 8.0 * sgn])
        asm.add_cube(th, f"haidate_{tag}", [cx - 2.6, 10.8, -2.8], [cx + 2.6, 16.8, 2.8], material="shogun_lacquer")
        asm.add_cube(
            th, f"knee_cap_{tag}", [cx - 2.0, 11.1, -4.15], [cx + 2.0, 13.7, -3.15],
            origin=[cx, 12.4, -3.65], rotation=[-12.0, 0.0, 0.0], material="shogun_gold",
        )

        asm.add_bone(sh, [cx, 11.0, 0.0], parent=th, rotation=[10.0, 0.0, -6.0 * sgn])
        asm.add_cube(sh, f"suneate_{tag}", [cx - 2.25, 3.0, -2.45], [cx + 2.25, 11.7, 2.45], material="shogun_lacquer")
        asm.add_cube(sh, f"suneate_lace_{tag}", [cx - 1.5, 4.2, -3.35], [cx + 1.5, 9.2, -2.65], material="shogun_cloth")
        asm.add_cube(sh, f"waraji_{tag}", [cx - 3.0, 0.0, -4.4], [cx + 3.0, 2.95, 3.3], material="shogun_lacquer")

    # Layered Shogun Torso (terraced o-yoroi lamellar cuirass with inflate trims, crimson obi, kusazuri skirts)
    asm.add_bone("body", [0.0, 17.6, 0.0], parent="root")
    asm.add_cube("body", "obi_sash", [-6.6, 17.6, -4.2], [6.6, 20.5, 4.2], material="shogun_cloth")
    asm.add_inflate_trim("body", "obi_sash_trim", [-6.6, 17.6, -4.2], [6.6, 20.5, 4.2], inflate=0.20, material="shogun_gold")
    asm.add_cube("body", "obi_knot", [-2.2, 18.1, -5.2], [2.2, 20.3, -4.45], material="shogun_gold")

    asm.add_cube(
        "body", "kusazuri_front", [-5.4, 12.4, -5.4], [5.4, 17.4, -4.3],
        origin=[0.0, 17.4, -4.3], rotation=[16.0, 0.0, 0.0], material="shogun_lacquer",
    )
    asm.add_cube(
        "body", "kusazuri_back", [-5.4, 12.4, 4.3], [5.4, 17.4, 5.4],
        origin=[0.0, 17.4, 4.3], rotation=[-16.0, 0.0, 0.0], material="shogun_lacquer",
    )
    asm.add_cube(
        "body", "kusazuri_left", [7.9, 12.6, -3.5], [9.1, 18.8, 3.5],
        origin=[7.9, 18.8, 0.0], rotation=[0.0, 0.0, 16.0], material="shogun_lacquer",
    )
    asm.add_cube(
        "body", "kusazuri_right", [-9.1, 12.6, -3.5], [-7.9, 18.8, 3.5],
        origin=[-7.9, 18.8, 0.0], rotation=[0.0, 0.0, -16.0], material="shogun_lacquer",
    )

    asm.add_cube("body", "do_lower", [-7.5, 21.05, -4.6], [7.5, 23.6, 4.6], material="shogun_lacquer")
    asm.add_inflate_trim("body", "do_lower_trim", [-7.5, 21.05, -4.6], [7.5, 23.6, 4.6], inflate=0.20, material="shogun_lacquer")
    asm.add_cube("body", "do_rib_low", [-7.8, 23.95, -4.85], [7.8, 25.0, 4.85], material="shogun_gold")
    asm.add_cube("body", "do_upper", [-7.7, 25.2, -4.75], [7.7, 31.8, 4.75], material="shogun_lacquer")
    asm.add_inflate_trim("body", "do_upper_trim", [-7.7, 25.2, -4.75], [7.7, 31.8, 4.75], inflate=0.24, material="shogun_lacquer")
    asm.add_cube("body", "do_rib_high", [-8.0, 32.15, -5.0], [8.0, 33.4, 5.0], material="shogun_gold")
    asm.add_cube("body", "collar_nodowa", [-5.4, 33.6, -4.4], [5.4, 35.3, 4.4], material="shogun_cloth")

    # Imperial Shogun Chest Mon Emblem (structural shogun_mon + MEG ef_ anchor + concentric inflate frame)
    asm.add_bone("shogun_mon", [0.0, 28.4, -4.75], parent="body")
    asm.add_cube("shogun_mon", "mon_disc", [-2.4, 26.0, -6.1], [2.4, 30.8, -4.5], material="gold_glow")
    asm.add_inflate_trim(
        "shogun_mon", "mon_disc_rim", [-2.4, 26.0, -6.1], [2.4, 30.8, -4.5],
        inflate=0.18, material="shogun_gold",
    )
    asm.add_bone("ef_shogun_mon", [0.0, 28.4, -6.2], parent="shogun_mon")

    # Authentic Angled Left-Hip Scabbard (saya_mount on -X left hip, +24 deg slant along left waist!)
    asm.add_bone("saya_mount", [-8.2, 18.6, 2.4], parent="body", rotation=[24.0, -14.0, 0.0])
    asm.add_cube("saya_mount", "saya_body", [-9.8, 17.7, 1.8], [-8.4, 19.3, 15.8], material="shogun_lacquer")
    asm.add_cube("saya_mount", "saya_cap", [-9.9, 17.6, 15.95], [-8.3, 19.4, 17.4], material="shogun_gold")
    asm.add_cutout_plane(
        "saya_mount", "saya_sakura_tassel", [-9.1, 13.8, 7.6], [-9.1, 17.55, 11.8],
        plane_axis="x", profile="sakura_blossom_sprig", material="shogun_cloth", emissive_tip=True,
    )
    asm.add_cutout_plane(
        "body", "obi_tassel_front", [-2.2, 12.6, -5.85], [2.2, 17.5, -5.85],
        plane_axis="z", profile="tattered_shroud", material="shogun_gold",
        origin=[0.0, 17.5, -5.85], rotation=[16.0, 0.0, 0.0], emissive_tip=True,
    )

    # 3-Segment Socketed Flowing Crimson Haori Cape + Alpha-Cutout Tattered Banner Hem
    asm.add_bone("cape_top", [0.0, 32.8, 4.9], parent="body", rotation=[-10.0, 0.0, 0.0])
    asm.add_cube("cape_top", "haori_cord", [-6.6, 31.8, 4.4], [6.6, 33.1, 6.2], material="shogun_gold")
    asm.add_cube("cape_top", "haori_upper", [-7.2, 22.4, 5.2], [7.2, 31.7, 6.4], material="shogun_cloth")

    asm.add_bone("cape_mid", [0.0, 22.6, 5.8], parent="cape_top", rotation=[-6.0, 0.0, 0.0])
    asm.add_cube("cape_mid", "haori_mid", [-6.9, 13.0, 5.4], [6.9, 23.1, 6.2], material="crimson_cloth")

    asm.add_bone("cape_hem", [0.0, 13.2, 5.8], parent="cape_mid", rotation=[-6.0, 0.0, 0.0])
    asm.add_cube("cape_hem", "haori_hem_bar", [-6.6, 12.2, 5.5], [6.6, 13.7, 6.1], material="shogun_gold")
    asm.add_cutout_plane(
        "cape_hem", "haori_tail_l", [2.1, 3.8, 5.8], [7.2, 12.15, 5.8],
        plane_axis="z", profile="tattered_shroud", material="velvet",
    )
    asm.add_cutout_plane(
        "cape_hem", "haori_tail_r", [-7.2, 3.8, 5.8], [-2.1, 12.15, 5.8],
        plane_axis="z", profile="tattered_shroud", material="velvet", flip_u=True,
    )
    asm.add_cutout_plane(
        "cape_hem", "haori_tail_c", [-1.95, 5.2, 5.85], [1.95, 12.15, 5.85],
        plane_axis="z", profile="tattered_shroud", material="shogun_gold", emissive_tip=True,
    )

    # Iconic Wide Crescent-Moon Kabuto Helmet & Oni Menpo (socketed into collar_nodowa)
    asm.add_bone("h_head", [0.0, 35.1, 0.0], parent="body")
    asm.add_cube("h_head", "head_menpo", [-4.3, 34.6, -4.3], [4.3, 43.8, 4.3], material="shogun_lacquer", detail="menpo_face")
    asm.add_cube("h_head", "menpo_jaw_guard", [-3.8, 35.2, -5.05], [3.8, 38.4, -4.45], material="shogun_cloth")
    asm.add_cube("h_head", "kabuto_bowl", [-4.9, 44.0, -4.9], [4.9, 46.8, 4.9], material="shogun_lacquer")
    asm.add_inflate_trim("h_head", "kabuto_bowl_trim", [-4.9, 44.0, -4.9], [4.9, 46.8, 4.9], inflate=0.22, material="shogun_lacquer")
    asm.add_cube("h_head", "kabuto_top", [-3.4, 47.15, -3.4], [3.4, 48.3, 3.4], material="shogun_gold")

    asm.add_cube(
        "h_head", "shikoro_back", [-5.4, 37.0, 4.8], [5.4, 43.4, 6.0],
        origin=[0.0, 43.4, 4.8], rotation=[-24.0, 0.0, 0.0], material="shogun_lacquer",
    )
    asm.add_cube(
        "h_head", "shikoro_l", [4.9, 37.8, -3.4], [6.1, 43.6, 3.8],
        origin=[4.9, 43.6, 0.2], rotation=[0.0, 0.0, 26.0], material="shogun_lacquer",
    )
    asm.add_cube(
        "h_head", "shikoro_r", [-6.1, 37.8, -3.4], [-4.9, 43.6, 3.8],
        origin=[-4.9, 43.6, 0.2], rotation=[0.0, 0.0, -26.0], material="shogun_lacquer",
    )

    # Iconic Sweeping Royal-Gold Kuwagata Crescent-Moon Horns (socketed into kabuto_bowl + cutout crescents!)
    asm.add_bone("kabuto_crest", [0.0, 45.8, -4.8], parent="h_head")
    asm.add_cube("kabuto_crest", "maedate_sun", [-2.1, 45.4, -6.2], [2.1, 49.8, -4.4], material="gold_glow")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        kx0, kx1 = _xw(sgn, 2.2, 10.6)
        asm.add_cutout_plane(
            "kabuto_crest", f"kuwagata_{tag}_crescent", [kx0, 46.4, -5.65], [kx1, 59.8, -5.65],
            plane_axis="z", profile="kabuto_crescent", material="shogun_gold",
            origin=[2.2 * sgn, 46.4, -5.65], rotation=[-8.0, 0.0, -10.0 * sgn],
            flip_u=(sgn < 0), emissive_tip=True,
        )

    # 2-Segment Socketed Articulated Arms (true right arm at +X holds katana, left arm at -X guards saya!)
    for tag, sgn, r_up, r_fa in (
        ("r", 1.0, (10.0, -8.0, 12.0), (18.0, -6.0, -4.0)),
        ("l", -1.0, (12.0, 6.0, -12.0), (22.0, 8.0, 6.0)),
    ):
        u_b = f"arm_{tag}_upper"
        f_b = f"arm_{tag}_kote"
        asm.add_bone(u_b, [8.2 * sgn, 31.2, 0.0], parent="body", rotation=list(r_up))
        s1x0, s1x1 = _xw(sgn, 8.4, 15.4)
        asm.add_cube(
            u_b, f"sode_{tag}_top", [s1x0, 32.2, -4.4], [s1x1, 35.6, 4.4],
            origin=[8.4 * sgn, 33.9, 0.0], rotation=[0.0, 0.0, -18.0 * sgn],
            material="shogun_lacquer",
        )
        asm.add_inflate_trim(
            u_b, f"sode_{tag}_trim", [s1x0, 32.2, -4.4], [s1x1, 35.6, 4.4],
            inflate=0.22, origin=[8.4 * sgn, 33.9, 0.0], rotation=[0.0, 0.0, -18.0 * sgn],
            material="shogun_lacquer",
        )
        s2x0, s2x1 = _xw(sgn, 13.8, 16.2)
        asm.add_cube(
            u_b, f"sode_{tag}_low", [s2x0, 26.0, -4.0], [s2x1, 29.7, 4.0],
            origin=[13.8 * sgn, 29.7, 0.0], rotation=[0.0, 0.0, -14.0 * sgn],
            material="shogun_cloth",
        )
        ax0, ax1 = _xw(sgn, 7.2, 12.4)
        asm.add_cube(u_b, f"arm_{tag}_bicep", [ax0, 22.8, -2.4], [ax1, 30.4, 2.4], material="shogun_lacquer")

        asm.add_bone(f_b, [10.4 * sgn, 23.0, -2.0], parent=u_b, rotation=list(r_fa))
        kx0, kx1 = _xw(sgn, 8.6, 12.2)
        asm.add_cube(f_b, f"kote_{tag}", [kx0, 15.4, -2.2], [kx1, 23.6, 2.2], material="shogun_lacquer")
        asm.add_cube(f_b, f"kote_trim_{tag}", [kx0 - 0.1, 15.6, -3.1], [kx1 + 0.1, 17.6, -2.35], material="shogun_gold")

    # Authentic Right-Hand Curved Katana Blade (socketed in +X arm_r_kote fist, clears kabuto & torso cleanly!)
    asm.add_bone("weapon_katana", [10.4, 17.4, -2.0], parent="arm_r_kote", rotation=[-18.0, -14.0, 0.0])
    asm.add_cube("weapon_katana", "katana_pommel", [9.4, 16.4, 2.5], [11.4, 18.4, 4.4], material="shogun_gold")
    asm.add_cube("weapon_katana", "katana_tsuka", [9.6, 16.6, -9.2], [11.2, 18.2, -0.5], material="shogun_cloth", detail="grip_wrap")
    asm.add_cube("weapon_katana", "katana_tsuba", [8.3, 15.2, -10.6], [12.5, 19.6, -9.35], material="shogun_gold")
    asm.add_cube("weapon_katana", "katana_blade_1", [9.9, 16.8, -21.4], [10.9, 18.2, -10.8], material="mithril_silver")
    asm.add_cutout_plane(
        "weapon_katana", "katana_edge_1", [10.4, 15.3, -21.4], [10.4, 16.75, -10.8],
        plane_axis="x", profile="blade_razor_edge", material="mithril_silver", emissive_tip=True,
    )
    asm.add_cube(
        "weapon_katana", "katana_blade_2", [9.95, 17.0, -31.8], [10.85, 18.3, -21.6],
        origin=[10.4, 17.65, -21.6], rotation=[6.0, 0.0, 0.0], material="steel",
    )
    asm.add_cutout_plane(
        "weapon_katana", "katana_edge_2", [10.4, 15.5, -31.8], [10.4, 16.95, -21.6],
        plane_axis="x", profile="blade_razor_edge", material="mithril_silver",
        origin=[10.4, 17.65, -21.6], rotation=[6.0, 0.0, 0.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "weapon_katana", "katana_blade_3", [10.4, 16.2, -41.0], [10.4, 19.6, -32.0],
        plane_axis="x", profile="blade_razor_edge", material="mithril_silver",
        origin=[10.4, 18.6, -32.0], rotation=[14.0, 0.0, 0.0], emissive_tip=True,
    )

    # VFX: Sweeping Curved Crescent Katana-Slash Arc (deep 2:1 semicircular ribbons tilted to camera!)
    asm.add_bone("vfx_iaido_arc", [0.0, 24.5, -14.0], parent="root")
    asm.add_cutout_plane(
        "vfx_iaido_arc", "iaido_ribbon_main", [-19.0, 24.2, -38.0], [19.0, 24.2, -16.0],
        plane_axis="y", profile="slash_crescent_ribbon", material="crimson_glow",
        origin=[0.0, 24.2, -27.0], rotation=[-16.0, 0.0, 8.0], emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_iaido_arc", "iaido_ribbon_echo", [-15.5, 27.4, -35.5], [15.5, 27.4, -18.5],
        plane_axis="y", profile="slash_crescent_ribbon", material="gold_glow",
        origin=[0.0, 27.4, -27.0], rotation=[-16.0, 0.0, 8.0], flip_u=True, emissive_tip=False, thickness=0.05,
    )

    asm.add_animation("idle", "loop", 2.0, {"body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")]})
    asm.add_animation("attack", "once", 1.8, {"body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.8, (0, 0, 0), "catmullrom")]})
    return asm


# ---------------------------------------------------------------------------
# Archetype 4: Abyssal Arachnid Queen (8-Leg 24-Bone Spider Boss)
# ---------------------------------------------------------------------------


def build_abyssal_arachnid_queen(
    assembler_cls: type,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Any:
    """Build an 8-legged Abyssal Arachnid Queen with 24 articulated leg bones and 6 ruby eyes."""
    asm = assembler_cls(
        "abyssal_arachnid_queen",
        accent_material="arachnid_belly",
        gem_material="ruby_eye_glow",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-24.0, 0.0, -24.0], [24.0, 26.0, 24.0], is_hitbox=True)
    asm.add_bone("ob_body", [0.0, 11.5, -2.0], parent="root")

    # Armored Cephalothorax (body) with sleek swept-back carapace ridges (zero vertical forehead cylinder nubs!)
    asm.add_bone("body", [0.0, 11.2, -4.0], parent="root")
    asm.add_cube("body", "ceph_main", [-5.4, 7.8, -10.0], [5.4, 14.6, 1.4], material="arachnid_chitin", detail="dragon_body")
    asm.add_inflate_trim("body", "ceph_main_ridge", [-5.4, 7.8, -10.0], [5.4, 14.6, 1.4], inflate=0.22, material="arachnid_plum")
    asm.add_cube("body", "ceph_crown", [-4.0, 15.0, -8.8], [4.0, 16.5, 0.6], material="arachnid_plum")
    asm.add_inflate_trim("body", "ceph_crown_shell", [-4.0, 15.0, -8.8], [4.0, 16.5, 0.6], inflate=0.20, material="arachnid_belly")
    asm.add_cube("body", "ceph_belly", [-4.2, 6.2, -9.2], [4.2, 7.4, 0.8], material="arachnid_belly")
    # Narrow pinched petiole waist separating cephalothorax from bulbous teardrop abdomen
    asm.add_cube("body", "petiole_waist", [-3.1, 9.0, 1.6], [3.1, 13.4, 4.0], material="arachnid_chitin")

    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        rx0, rx1 = _xw(sgn, 4.55, 5.45)
        asm.add_cutout_plane(
            "body", f"ceph_crest_{tag}", [rx0, 15.8, -7.8], [rx1, 18.8, 0.2],
            plane_axis="x", profile="chitin_web_fringe", material="arachnid_plum",
            origin=[5.0 * sgn, 15.8, -3.8], rotation=[0.0, 0.0, -24.0 * sgn],
            flip_u=(sgn < 0), emissive_tip=True, thickness=0.05,
        )

    # Anterior Head Plate (socketed into ceph_main) + 6 Physical Glowing Ruby Eyes + Snapping Mandibles
    asm.add_bone("h_head", [0.0, 11.2, -9.8], parent="body")
    asm.add_cube("h_head", "head_prosoma", [-4.4, 8.2, -14.8], [4.4, 14.0, -9.2], material="arachnid_chitin", detail="arachnid_face")
    asm.add_inflate_trim("h_head", "head_prosoma_ridge", [-4.4, 8.2, -14.8], [4.4, 14.0, -9.2], inflate=0.20, material="arachnid_plum")
    asm.add_cube("h_head", "eye_center_l", [0.55, 11.4, -16.0], [2.15, 13.1, -15.1], material="ruby_eye_glow")
    asm.add_cube("h_head", "eye_center_r", [-2.15, 11.4, -16.0], [-0.55, 13.1, -15.1], material="ruby_eye_glow")
    asm.add_cube(
        "h_head", "eye_mid_l", [2.5, 11.6, -16.25], [3.8, 12.9, -15.35],
        origin=[3.15, 12.25, -15.8], rotation=[0.0, -14.0, 0.0], material="ruby_eye_glow",
    )
    asm.add_cube(
        "h_head", "eye_mid_r", [-3.8, 11.6, -16.25], [-2.5, 12.9, -15.35],
        origin=[-3.15, 12.25, -15.8], rotation=[0.0, 14.0, 0.0], material="ruby_eye_glow",
    )
    asm.add_cube(
        "h_head", "eye_low_l", [2.1, 9.7, -16.15], [3.3, 10.9, -15.3],
        origin=[2.7, 10.3, -15.7], rotation=[0.0, -10.0, 0.0], material="ruby_eye_glow",
    )
    asm.add_cube(
        "h_head", "eye_low_r", [-3.3, 9.7, -16.15], [-2.1, 10.9, -15.3],
        origin=[-2.7, 10.3, -15.7], rotation=[0.0, 10.0, 0.0], material="ruby_eye_glow",
    )

    # Articulated Socketed Snapping Mandibles / Fangs (fang_l, fang_r) with inflate trims
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        fb = f"fang_{tag}"
        asm.add_bone(fb, [2.2 * sgn, 8.8, -14.5], parent="h_head", rotation=[-10.0, -12.0 * sgn, -8.0 * sgn])
        cx0, cx1 = _xw(sgn, 1.3, 3.2)
        asm.add_cube(fb, f"chelicera_{tag}", [cx0, 6.8, -17.4], [cx1, 9.3, -14.0], material="arachnid_plum")
        asm.add_inflate_trim(fb, f"chelicera_{tag}_trim", [cx0, 6.8, -17.4], [cx1, 9.3, -14.0], inflate=0.18, material="arachnid_belly")
        fx0, fx1 = _xw(sgn, 1.5, 2.7)
        asm.add_cube(
            fb, f"fang_tip_{tag}", [fx0, 4.2, -18.8], [fx1, 6.45, -17.2],
            origin=[2.1 * sgn, 6.45, -17.6], rotation=[22.0, 0.0, 16.0 * sgn], material="venom_glow",
        )

    # Sculpted 3-Tier Bulbous Teardrop Broodmother Abdomen (narrow petiole -> wide domed mid-abdomen -> tapered spinneret tip!)
    asm.add_bone("abdomen_1", [0.0, 11.4, 3.8], parent="body", rotation=[-14.0, 0.0, 0.0])
    asm.add_cube("abdomen_1", "abd_front", [-8.4, 8.6, 3.5], [8.4, 20.8, 15.6], material="arachnid_plum", detail="dragon_body")
    asm.add_inflate_trim("abdomen_1", "abd_front_ridge", [-8.4, 8.6, 3.5], [8.4, 20.8, 15.6], inflate=0.24, material="arachnid_chitin")
    asm.add_cube("abdomen_1", "abd_dome_top", [-6.2, 21.2, 5.2], [6.2, 24.0, 14.0], material="arachnid_chitin", detail="venom_abdomen")
    asm.add_inflate_trim("abdomen_1", "abd_dome_rune_plate", [-6.2, 21.2, 5.2], [6.2, 24.0, 14.0], inflate=0.22, material="venom_glow")
    asm.add_cube("abdomen_1", "abd_under_1", [-5.8, 6.8, 5.4], [5.8, 8.2, 14.6], material="arachnid_belly")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        rx0, rx1 = _xw(sgn, 9.5, 12.5)
        asm.add_cutout_plane(
            "abdomen_1", f"abd_rib_{tag}", [rx0, 11.4, 10.6], [rx1, 18.0, 10.6],
            plane_axis="z", profile="chitin_web_fringe", material="arachnid_chitin",
            origin=[9.5 * sgn, 14.7, 10.6], rotation=[0.0, 18.0 * sgn, -12.0 * sgn],
            flip_u=(sgn < 0), emissive_tip=True,
        )

    # Glowing Amethyst Venom Glands perched on domed crown (structural venom_glands + MEG ef_ anchor)
    asm.add_bone("venom_glands", [0.0, 24.2, 9.6], parent="abdomen_1")
    asm.add_cube("venom_glands", "venom_sac_c", [-2.2, 23.6, 6.4], [2.2, 26.2, 12.6], material="venom_glow")
    asm.add_cube("venom_glands", "venom_sac_l", [2.9, 23.6, 7.2], [5.0, 25.5, 11.8], material="amethyst_glow")
    asm.add_cube("venom_glands", "venom_sac_r", [-5.0, 23.6, 7.2], [-2.9, 25.5, 11.8], material="amethyst_glow")
    asm.add_bone("ef_venom_glands", [0.0, 26.4, 9.6], parent="venom_glands")

    # Tier 3: Tapered conical teardrop rear dome & narrow arched spinneret tip
    asm.add_bone("abdomen_2", [0.0, 14.6, 15.4], parent="abdomen_1", rotation=[18.0, 0.0, 0.0])
    asm.add_cube("abdomen_2", "abd_rear", [-5.8, 10.6, 15.0], [5.8, 19.6, 22.8], material="arachnid_chitin", detail="venom_abdomen")
    asm.add_inflate_trim("abdomen_2", "abd_rear_ridge", [-5.8, 10.6, 15.0], [5.8, 19.6, 22.8], inflate=0.20, material="arachnid_plum")
    asm.add_cutout_plane(
        "abdomen_2", "abd_rune_ridge", [0.0, 20.0, 16.0], [0.0, 23.6, 22.2],
        plane_axis="x", profile="chitin_web_fringe", material="venom_glow", emissive_tip=True,
    )
    asm.add_cube("abdomen_2", "abd_tail_cap", [-3.1, 12.2, 23.2], [3.1, 17.4, 26.8], material="arachnid_plum")
    asm.add_cutout_plane(
        "abdomen_2", "spinneret_l", [0.9, 14.2, 27.6], [3.8, 14.2, 32.0],
        plane_axis="y", profile="chitin_web_fringe", material="horn_dark",
        origin=[0.9, 14.2, 27.6], rotation=[12.0, 16.0, 0.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "abdomen_2", "spinneret_r", [-3.8, 14.2, 27.6], [-0.9, 14.2, 32.0],
        plane_axis="y", profile="chitin_web_fringe", material="horn_dark",
        origin=[-0.9, 14.2, 27.6], rotation=[12.0, -16.0, 0.0], flip_u=True, emissive_tip=True,
    )

    # 8 Articulated Radially Fanned (+-18..54 deg) 3-Bone Spider Legs with Heavy Armored Femurs Tapering to Sharp Tarsus Spikes!
    leg_rows = [
        (1, -8.8, 52.0),
        (2, -6.0, 22.0),
        (3, -3.4, -18.0),
        (4, -1.2, -36.0),
    ]
    hip_y = 10.6
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        for idx, z_pos, yaw_base in leg_rows:
            coxa_b = f"leg_{side}{idx}_coxa"
            femur_b = f"leg_{side}{idx}_femur"
            tibia_b = f"leg_{side}{idx}_tibia"

            asm.add_bone(coxa_b, [6.6 * sgn, hip_y, z_pos], parent="root", rotation=[0.0, yaw_base * sgn, 0.0])
            cx0, cx1 = _xw(sgn, 6.85, 10.6)
            asm.add_cube(coxa_b, f"{coxa_b}_seg", [cx0, hip_y - 1.25, z_pos - 1.15], [cx1, hip_y + 1.25, z_pos + 1.15], material="arachnid_chitin")

            asm.add_bone(femur_b, [10.4 * sgn, hip_y, z_pos], parent=coxa_b, rotation=[0.0, 0.0, 54.0 * sgn])
            fx0, fx1 = _xw(sgn, 9.8, 21.0)
            asm.add_cube(femur_b, f"{femur_b}_seg", [fx0, hip_y - 1.22, z_pos - 1.12], [fx1, hip_y + 1.22, z_pos + 1.12], material="arachnid_plum")

            asm.add_bone(tibia_b, [20.8 * sgn, hip_y, z_pos], parent=femur_b, rotation=[0.0, 0.0, -122.0 * sgn])
            tx0, tx1 = _xw(sgn, 20.2, 32.4)
            asm.add_cube(tibia_b, f"{tibia_b}_upper", [tx0, hip_y - 0.72, z_pos - 0.68], [tx1, hip_y + 0.72, z_pos + 0.68], material="arachnid_chitin")
            tx2, tx3 = _xw(sgn, 32.6, 39.8)
            asm.add_cube(tibia_b, f"{tibia_b}_claw", [tx2, hip_y - 0.42, z_pos - 0.42], [tx3, hip_y + 0.42, z_pos + 0.42], material="arachnid_belly" if idx % 2 == 1 else "horn_dark")

    # VFX: Splattering Toxic Venom Stream Ribbon (0.05v alpha-cutout cross-planes, ZERO cuboid blocks!)
    asm.add_bone("vfx_venom_bolt", [0.0, 10.2, -19.2], parent="h_head")
    asm.add_cutout_plane(
        "vfx_venom_bolt", "venom_stream_h", [-4.6, 10.2, -35.8], [4.6, 10.2, -19.2],
        plane_axis="y", profile="venom_stream_ribbon", material="venom_glow",
        flip_v=True, emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_venom_bolt", "venom_stream_vu", [0.0, 10.32, -35.8], [0.0, 14.6, -19.2],
        plane_axis="x", profile="venom_stream_ribbon", material="amethyst_glow",
        flip_u=True, emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_venom_bolt", "venom_stream_vd", [0.0, 5.8, -35.8], [0.0, 10.08, -19.2],
        plane_axis="x", profile="venom_stream_ribbon", material="venom_glow",
        flip_u=True, flip_v=True, emissive_tip=True, thickness=0.05,
    )

    asm.add_animation("idle", "loop", 2.0, {"body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")]})
    asm.add_animation("attack", "once", 1.8, {"body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.8, (0, 0, 0), "catmullrom")]})
    return asm


# ---------------------------------------------------------------------------
# Bespoke Wave v6.1 Physics-Driven Animations (S-Wave, Wing/Ribbon, Iaido, 4-4 Gait)
# ---------------------------------------------------------------------------


def _keep_ef_bones_visible(
    bb_out: Dict[str, Any],
    bones: Mapping[str, Mapping[str, Any]],
    patch_clip_fn: Callable[..., None],
) -> None:
    """Keep structural ef_* emblem/mane/gland bones permanently visible at scale ~1.0."""
    ef_names = [b for b in bones if b.lower().startswith("ef_")]
    if not ef_names:
        return
    for anim in bb_out.get("animations") or []:
        cname = str(anim.get("name") or "")
        dur = float(anim.get("length") or 1.8)
        ef_tracks: Dict[str, List[Dict[str, Any]]] = {}
        for ef_b in ef_names:
            if cname == "attack":
                ef_tracks[ef_b] = [
                    anim_engine.make_keyframe("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom", f"{cname}:{ef_b}:s0"),
                    anim_engine.make_keyframe("scale", dur * 0.42, (1.07, 1.07, 1.07), "catmullrom", f"{cname}:{ef_b}:s1"),
                    anim_engine.make_keyframe("scale", dur, (1.0, 1.0, 1.0), "catmullrom", f"{cname}:{ef_b}:s2"),
                ]
            else:
                ef_tracks[ef_b] = [
                    anim_engine.make_keyframe("scale", 0.0, (1.0, 1.0, 1.0), "linear", f"{cname}:{ef_b}:s0"),
                    anim_engine.make_keyframe("scale", dur, (1.0, 1.0, 1.0), "linear", f"{cname}:{ef_b}:s1"),
                ]
        patch_clip_fn(bb_out, bones, cname, ef_tracks)


def apply_v61_physics_animations(
    bb_out: Dict[str, Any],
    bones: Mapping[str, Mapping[str, Any]],
    asset_id: str,
    patch_clip_fn: Callable[..., None],
    hide_vfx_fn: Callable[..., None],
) -> None:
    """Apply tailored physics animations and strict idle/walk VFX hiding for v6.1 bosses."""
    _keep_ef_bones_visible(bb_out, bones, patch_clip_fn)
    vfx_names = [b for b in bones if b.lower().startswith("vfx_")]
    if vfx_names:
        hide_vfx_fn(bb_out, bones, vfx_names, clips=("idle", "walk", "death"))

    if asset_id == "celestial_serpent_dragon":
        spine_chain = [f"spine_{i}" for i in range(1, 10)]
        neck_chain = ["neck_1", "neck_2", "h_head"]
        for cname, dur, freq, base_a, tip_a in (
            ("idle", 2.0, 1.0, 8.0, 20.0),
            ("walk", 1.4, 2.0, 12.0, 26.0),
        ):
            tracks: Dict[str, List[Dict[str, Any]]] = {}
            tracks = anim_engine.merge_bone_tracks(
                tracks,
                anim_engine.generate_traveling_wave_chain(
                    spine_chain,
                    duration=dur,
                    freq_cycles=freq,
                    base_amp_deg=base_a,
                    tip_amp_deg=tip_a,
                    phase_lag_deg=38.0,
                    axis="y",
                    secondary_axis="x",
                    secondary_scale=0.20,
                    samples=13,
                    initial_phase_deg=-38.0,
                    anim_name=cname,
                ),
            )
            tracks = anim_engine.merge_bone_tracks(
                tracks,
                anim_engine.generate_traveling_wave_chain(
                    neck_chain,
                    duration=dur,
                    freq_cycles=freq,
                    base_amp_deg=5.0,
                    tip_amp_deg=11.0,
                    phase_lag_deg=40.0,
                    axis="x",
                    secondary_axis="y",
                    secondary_scale=0.45,
                    samples=13,
                    initial_phase_deg=-42.0,
                    anim_name=cname,
                ),
            )
            for tag, sgn in (("l", 1.0), ("r", -1.0)):
                w_tr = anim_engine.generate_traveling_wave_chain(
                    [f"whisker_{tag}_1", f"whisker_{tag}_2"],
                    duration=dur,
                    freq_cycles=freq,
                    base_amp_deg=10.0 * sgn,
                    tip_amp_deg=20.0 * sgn,
                    phase_lag_deg=44.0,
                    axis="y",
                    secondary_axis="z",
                    secondary_scale=0.40,
                    samples=13,
                    initial_phase_deg=-80.0,
                    anim_name=cname,
                )
                tracks = anim_engine.merge_bone_tracks(tracks, w_tr)
            patch_clip_fn(bb_out, bones, cname, tracks, duration=dur)

        atk_dur = 2.0
        atk_tracks: Dict[str, List[Dict[str, Any]]] = {}
        body_rot = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.24, strike_frac=0.14, hitstop_frac=0.22,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(-8.0, -18.0, 4.0),
            strike_rot=(8.0, 20.0, -4.0), overshoot_deg=4.0, settle_rot=(0.0, 0.0, 0.0),
            bone_name="body", anim_name="attack",
        )
        body_pos = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.24, strike_frac=0.14, hitstop_frac=0.22,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(0.5, 2.0, 2.0),
            strike_rot=(-0.5, 2.8, -3.0), overshoot_deg=0.6, settle_rot=(0.0, 0.0, 0.0),
            channel="position", bone_name="body", anim_name="attack",
        )
        atk_tracks["body"] = body_rot + body_pos
        atk_tracks.update(
            anim_engine.generate_traveling_wave_chain(
                spine_chain,
                duration=atk_dur,
                freq_cycles=1.0,
                base_amp_deg=12.0,
                tip_amp_deg=26.0,
                phase_lag_deg=38.0,
                axis="y",
                secondary_axis="x",
                secondary_scale=0.18,
                samples=13,
                initial_phase_deg=-40.0,
                anim_name="attack",
            )
        )
        atk_tracks["jaw"] = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.22, strike_frac=0.14, hitstop_frac=0.24,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(-5.0, 0.0, 0.0),
            strike_rot=(38.0, 0.0, 0.0), overshoot_deg=5.0, settle_rot=(0.0, 0.0, 0.0),
            bone_name="jaw", anim_name="attack",
        )
        orb_sc = anim_engine.generate_vfx_pulse_keyframes(
            t_on=0.20, t_peak=0.65, t_off=1.72, peak_scale=1.22, duration=atk_dur,
            bone_name="vfx_dragon_pearl", anim_name="attack",
        )
        orb_rot = [
            anim_engine.make_keyframe("rotation", 0.0, (0.0, 0.0, 0.0), "linear", "serp:orb:r0"),
            anim_engine.make_keyframe("rotation", 1.0, (0.0, 360.0, 180.0), "linear", "serp:orb:r1"),
            anim_engine.make_keyframe("rotation", atk_dur, (0.0, 720.0, 360.0), "linear", "serp:orb:r2"),
        ]
        atk_tracks["vfx_dragon_pearl"] = orb_sc + orb_rot
        for idx, (vname, t_on, t_pk, t_off) in enumerate((
            ("vfx_breath_1", 0.42, 0.72, 1.48),
            ("vfx_breath_2", 0.50, 0.84, 1.58),
            ("vfx_breath_3", 0.58, 0.96, 1.68),
        )):
            sc = anim_engine.generate_vfx_pulse_keyframes(
                t_on=t_on, t_peak=t_pk, t_off=t_off, peak_scale=1.50, duration=atk_dur,
                bone_name=vname, anim_name="attack",
            )
            shimmer = anim_engine.generate_traveling_wave_chain(
                [vname], duration=atk_dur, freq_cycles=2.0, base_amp_deg=6.0, tip_amp_deg=6.0,
                phase_lag_deg=36.0, axis="z", secondary_axis="x", secondary_scale=0.3,
                samples=9, initial_phase_deg=-idx * 40.0, anim_name="attack",
            )[vname]
            atk_tracks[vname] = sc + shimmer
        patch_clip_fn(bb_out, bones, "attack", atk_tracks, duration=atk_dur)

    elif asset_id == "crimson_phoenix_boss":
        wing_map = {
            "left": ["wing_l_root", "wing_l_mid", "wing_l_tip"],
            "right": ["wing_r_root", "wing_r_mid", "wing_r_tip"],
        }
        for cname, dur, w_amp, t_base, t_tip, freq in (
            ("idle", 2.0, 20.0, 9.0, 22.0, 1.0),
            ("walk", 1.2, 34.0, 13.0, 30.0, 2.0),
        ):
            tracks: Dict[str, List[Dict[str, Any]]] = {}
            tracks = anim_engine.merge_bone_tracks(
                tracks,
                anim_engine.generate_wing_flap_chain(
                    wing_map, duration=dur, flap_amp_deg=w_amp, fold_lag_deg=44.0,
                    sweep_amp_deg=12.0, samples=13, anim_name=cname,
                ),
            )
            for r_idx in range(5):
                r_chain = [f"tail_ribbon_{r_idx}_base", f"tail_ribbon_{r_idx}_mid", f"tail_ribbon_{r_idx}_tip"]
                r_tr = anim_engine.generate_traveling_wave_chain(
                    r_chain, duration=dur, freq_cycles=freq, base_amp_deg=t_base, tip_amp_deg=t_tip,
                    phase_lag_deg=42.0, axis="y", secondary_axis="x", secondary_scale=0.35,
                    samples=13, initial_phase_deg=-42.0 - r_idx * 24.0, anim_name=cname,
                )
                tracks = anim_engine.merge_bone_tracks(tracks, r_tr)
            if cname == "idle":
                for tag in ("l", "r"):
                    th = f"leg_{tag}_thigh"
                    tl = f"leg_{tag}_talon"
                    tracks[th] = anim_engine.generate_traveling_wave_chain(
                        [th], duration=dur, freq_cycles=1.0, base_amp_deg=0.4, tip_amp_deg=0.4,
                        phase_lag_deg=40.0, axis="x", secondary_axis=None, secondary_scale=0.0,
                        samples=9, initial_phase_deg=-40.0, anim_name=cname,
                    )[th]
                    tracks[tl] = anim_engine.generate_traveling_wave_chain(
                        [tl], duration=dur, freq_cycles=1.0, base_amp_deg=0.4, tip_amp_deg=0.4,
                        phase_lag_deg=40.0, axis="x", secondary_axis=None, secondary_scale=0.0,
                        samples=9, initial_phase_deg=-80.0, anim_name=cname,
                    )[tl]
            patch_clip_fn(bb_out, bones, cname, tracks, duration=dur)

        atk_dur = 1.8
        atk_tracks: Dict[str, List[Dict[str, Any]]] = {}
        body_rot = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.26, strike_frac=0.14, hitstop_frac=0.16,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(12.0, -14.0, 4.0),
            strike_rot=(-10.0, 16.0, -4.0), overshoot_deg=5.0, settle_rot=(0.0, 0.0, 0.0),
            bone_name="body", anim_name="attack",
        )
        body_pos = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.26, strike_frac=0.14, hitstop_frac=0.16,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(0.4, 2.2, 1.8),
            strike_rot=(-0.4, 3.0, -2.6), overshoot_deg=0.5, settle_rot=(0.0, 0.0, 0.0),
            channel="position", bone_name="body", anim_name="attack",
        )
        atk_tracks["body"] = body_rot + body_pos
        for tag in ("l", "r"):
            th = f"leg_{tag}_thigh"
            tl = f"leg_{tag}_talon"
            atk_tracks[th] = anim_engine.generate_combat_arc_keyframes(
                duration=atk_dur, anticipation_frac=0.26, strike_frac=0.14, hitstop_frac=0.16,
                start_rot=(0.0, 0.0, 0.0), windup_rot=(-16.0, 0.0, 0.0),
                strike_rot=(-24.0, 0.0, 0.0), overshoot_deg=4.0, settle_rot=(0.0, 0.0, 0.0),
                bone_name=th, anim_name="attack",
            ) + anim_engine.generate_combat_arc_keyframes(
                duration=atk_dur, anticipation_frac=0.26, strike_frac=0.14, hitstop_frac=0.16,
                start_rot=(0.0, 0.0, 0.0), windup_rot=(0.0, 2.4, 0.0),
                strike_rot=(0.0, 3.2, 0.0), overshoot_deg=0.4, settle_rot=(0.0, 0.0, 0.0),
                channel="position", bone_name=th, anim_name="attack",
            )
            atk_tracks[tl] = anim_engine.generate_combat_arc_keyframes(
                duration=atk_dur, anticipation_frac=0.30, strike_frac=0.14, hitstop_frac=0.16,
                start_rot=(0.0, 0.0, 0.0), windup_rot=(14.0, 0.0, 0.0),
                strike_rot=(20.0, 0.0, 0.0), overshoot_deg=3.0, settle_rot=(0.0, 0.0, 0.0),
                bone_name=tl, anim_name="attack",
            )
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            chain = [f"wing_{side}_root", f"wing_{side}_mid", f"wing_{side}_tip"]
            lead = anim_engine.generate_combat_arc_keyframes(
                duration=atk_dur, anticipation_frac=0.26, strike_frac=0.14, hitstop_frac=0.16,
                start_rot=(0.0, 0.0, 0.0), windup_rot=(12.0, -16.0 * sgn, 34.0 * sgn),
                strike_rot=(-10.0, 20.0 * sgn, -34.0 * sgn), overshoot_deg=8.0, settle_rot=(0.0, 0.0, 0.0),
                bone_name=chain[0], anim_name="attack",
            )
            sp = anim_engine.simulate_damped_spring_chain(
                lead, chain[1:], duration=atk_dur, stiffness=42.0, damping=6.8, gain=0.95, anim_name="attack"
            )
            atk_tracks[chain[0]] = lead
            atk_tracks.update(sp)
        for r_idx in range(5):
            r_chain = [f"tail_ribbon_{r_idx}_base", f"tail_ribbon_{r_idx}_mid", f"tail_ribbon_{r_idx}_tip"]
            r_tr = anim_engine.generate_traveling_wave_chain(
                r_chain, duration=atk_dur, freq_cycles=1.0, base_amp_deg=14.0, tip_amp_deg=30.0,
                phase_lag_deg=42.0, axis="y", secondary_axis="x", secondary_scale=0.28,
                samples=13, initial_phase_deg=-42.0 - r_idx * 24.0, anim_name="attack",
            )
            atk_tracks = anim_engine.merge_bone_tracks(atk_tracks, r_tr)
        ring_sc = anim_engine.generate_vfx_pulse_keyframes(
            t_on=0.38, t_peak=0.72, t_off=1.46, peak_scale=1.22, duration=atk_dur,
            bone_name="vfx_solar_ring", anim_name="attack",
        )
        ring_rot = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.24, strike_frac=0.20, hitstop_frac=0.16,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(0.0, 0.0, -30.0),
            strike_rot=(0.0, 0.0, 240.0), overshoot_deg=14.0, settle_rot=(0.0, 0.0, 360.0),
            bone_name="vfx_solar_ring", anim_name="attack",
        )
        atk_tracks["vfx_solar_ring"] = ring_sc + ring_rot
        patch_clip_fn(bb_out, bones, "attack", atk_tracks, duration=atk_dur)

    elif asset_id == "shogun_samurai_boss":
        idle_legs: Dict[str, List[Dict[str, Any]]] = {}
        for side in ("l", "r"):
            th = f"leg_{side}_thigh"
            sh = f"leg_{side}_shin"
            idle_legs[th] = anim_engine.generate_traveling_wave_chain(
                [th], duration=2.0, freq_cycles=1.0, base_amp_deg=0.4, tip_amp_deg=0.4,
                phase_lag_deg=40.0, axis="x", secondary_axis=None, secondary_scale=0.0,
                samples=9, initial_phase_deg=-40.0, anim_name="idle",
            )[th]
            idle_legs[sh] = anim_engine.generate_traveling_wave_chain(
                [sh], duration=2.0, freq_cycles=1.0, base_amp_deg=0.4, tip_amp_deg=0.4,
                phase_lag_deg=40.0, axis="x", secondary_axis=None, secondary_scale=0.0,
                samples=9, initial_phase_deg=-80.0, anim_name="idle",
            )[sh]
        patch_clip_fn(bb_out, bones, "idle", idle_legs)

        atk_dur = 1.8
        crouch_curve = [
            (0.0, 0.0, 0.0),
            (0.36, -1.2, 0.8),
            (0.54, -0.4, 0.2),
            (0.82, 0.6, -1.2),
            (1.16, 0.2, -0.4),
            (1.8, 0.0, 0.0),
        ]
        biped_ik = anim_engine.generate_biped_stance_ik_tracks(
            pelvis_y_curve=crouch_curve,
            leg_chains={
                "left": {"thigh": "leg_l_thigh", "shin": "leg_l_shin", "hip_pos": (4.5, 17.4, 0.0), "upper_len": 9.2, "lower_len": 9.4},
                "right": {"thigh": "leg_r_thigh", "shin": "leg_r_shin", "hip_pos": (-4.5, 17.4, 0.0), "upper_len": 9.2, "lower_len": 9.4},
            },
            hip_height=17.4, upper_len=9.2, lower_len=9.4, duration=atk_dur, ground_y=0.0, anim_name="attack",
        )
        atk_tracks: Dict[str, List[Dict[str, Any]]] = {}
        for bname, kfs in biped_ik.items():
            out_k: List[Dict[str, Any]] = []
            for idx, kf in enumerate(kfs):
                v = anim_engine._kf_vec3(kf)
                s_x = max(-14.0, min(14.0, float(v[0]) * 0.28))
                out_k.append(anim_engine.make_keyframe("rotation", float(kf["time"]), (s_x, 0.0, 0.0), "catmullrom", f"shog:ik:{bname}:{idx}"))
                if bname.endswith("_thigh"):
                    out_k.append(anim_engine.make_keyframe("position", float(kf["time"]), (0.0, max(0.0, abs(s_x) * 0.06), 0.0), "catmullrom", f"shog:ikp:{bname}:{idx}"))
            atk_tracks[bname] = out_k

        # Authentic right-hand katana draw & wide horizontal front-sweep Iaido cleave (0 helmet/torso self-clipping!)
        body_rot = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.28, strike_frac=0.11, hitstop_frac=0.16,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(6.0, 22.0, -3.0),
            strike_rot=(-5.0, -36.0, 4.0), overshoot_deg=6.0, settle_rot=(0.0, 0.0, 0.0),
            bone_name="body", anim_name="attack",
        )
        body_pos = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.28, strike_frac=0.11, hitstop_frac=0.16,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(0.4, -0.8, 1.4),
            strike_rot=(-0.6, 0.6, -2.6), overshoot_deg=0.4, settle_rot=(0.0, 0.0, 0.0),
            channel="position", bone_name="body", anim_name="attack",
        )
        atk_tracks["body"] = body_rot + body_pos
        # Right arm stays extended forward & sweeps wide horizontally outward (+X), keeping blade >= 10v below kabuto
        arm_r_lead = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.28, strike_frac=0.11, hitstop_frac=0.16,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(24.0, 22.0, 8.0),
            strike_rot=(20.0, -52.0, 26.0), overshoot_deg=8.0, settle_rot=(0.0, 0.0, 0.0),
            bone_name="arm_r_upper", anim_name="attack",
        )
        arm_r_kote_tr = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.30, strike_frac=0.11, hitstop_frac=0.16,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(10.0, 10.0, 4.0),
            strike_rot=(6.0, -18.0, 8.0), overshoot_deg=4.0, settle_rot=(0.0, 0.0, 0.0),
            bone_name="arm_r_kote", anim_name="attack",
        )
        katana_tr = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.30, strike_frac=0.12, hitstop_frac=0.16,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(-20.0, 8.0, 0.0),
            strike_rot=(-18.0, -16.0, -10.0), overshoot_deg=4.0, settle_rot=(0.0, 0.0, 0.0),
            bone_name="weapon_katana", anim_name="attack",
        )
        atk_tracks["arm_r_upper"] = arm_r_lead
        atk_tracks["arm_r_kote"] = arm_r_kote_tr
        atk_tracks["weapon_katana"] = katana_tr
        # Crisp curved crescent slash peaking at f15 (0.72s) and cleanly zero-culled by 0.90s (zero f22 speck!)
        slash_sc = [
            anim_engine.make_keyframe("scale", 0.0, (0.0, 0.0, 0.0), "linear", "shog:slash:s0"),
            anim_engine.make_keyframe("scale", 0.46, (0.0, 0.0, 0.0), "linear", "shog:slash:s1"),
            anim_engine.make_keyframe("scale", 0.62, (1.12, 1.12, 1.12), "catmullrom", "shog:slash:s2"),
            anim_engine.make_keyframe("scale", 0.74, (1.24, 1.24, 1.24), "catmullrom", "shog:slash:s3"),
            anim_engine.make_keyframe("scale", 0.84, (0.92, 0.92, 0.92), "linear", "shog:slash:s4"),
            anim_engine.make_keyframe("scale", 0.90, (0.0, 0.0, 0.0), "linear", "shog:slash:s5"),
            anim_engine.make_keyframe("scale", atk_dur, (0.0, 0.0, 0.0), "linear", "shog:slash:s6"),
        ]
        slash_rot = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.28, strike_frac=0.12, hitstop_frac=0.15,
            start_rot=(0.0, 36.0, 0.0), windup_rot=(0.0, 44.0, 0.0),
            strike_rot=(0.0, -38.0, 0.0), overshoot_deg=6.0, settle_rot=(0.0, -34.0, 0.0),
            bone_name="vfx_iaido_arc", anim_name="attack",
        )
        atk_tracks["vfx_iaido_arc"] = slash_sc + slash_rot
        patch_clip_fn(bb_out, bones, "attack", atk_tracks, duration=atk_dur)

    elif asset_id == "abyssal_arachnid_queen":
        idle_tracks: Dict[str, List[Dict[str, Any]]] = {}
        for side in ("l", "r"):
            for idx in range(1, 5):
                coxa_b = f"leg_{side}{idx}_coxa"
                femur_b = f"leg_{side}{idx}_femur"
                tibia_b = f"leg_{side}{idx}_tibia"
                idle_tracks[coxa_b] = anim_engine.generate_traveling_wave_chain(
                    [coxa_b], duration=2.0, freq_cycles=1.0, base_amp_deg=0.6, tip_amp_deg=0.6,
                    phase_lag_deg=40.0, axis="y", secondary_axis=None, secondary_scale=0.0,
                    samples=9, initial_phase_deg=-40.0 - idx * 12.0, anim_name="idle",
                )[coxa_b]
                idle_tracks[femur_b] = anim_engine.generate_traveling_wave_chain(
                    [femur_b], duration=2.0, freq_cycles=1.0, base_amp_deg=0.35, tip_amp_deg=0.35,
                    phase_lag_deg=40.0, axis="z", secondary_axis=None, secondary_scale=0.0,
                    samples=9, initial_phase_deg=-76.0 - idx * 12.0, anim_name="idle",
                )[femur_b]
                idle_tracks[tibia_b] = anim_engine.generate_traveling_wave_chain(
                    [tibia_b], duration=2.0, freq_cycles=1.0, base_amp_deg=0.35, tip_amp_deg=0.35,
                    phase_lag_deg=40.0, axis="z", secondary_axis=None, secondary_scale=0.0,
                    samples=9, initial_phase_deg=-112.0 - idx * 12.0, anim_name="idle",
                )[tibia_b]
        idle_tracks.update(
            anim_engine.generate_traveling_wave_chain(
                ["abdomen_1", "abdomen_2"], duration=2.0, freq_cycles=1.0,
                base_amp_deg=4.5, tip_amp_deg=9.0, phase_lag_deg=44.0,
                axis="x", secondary_axis="y", secondary_scale=0.35,
                samples=13, initial_phase_deg=-44.0, anim_name="idle",
            )
        )
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            idle_tracks[f"fang_{side}"] = anim_engine.generate_traveling_wave_chain(
                [f"fang_{side}"], duration=2.0, freq_cycles=2.0, base_amp_deg=8.0 * sgn, tip_amp_deg=8.0 * sgn,
                phase_lag_deg=40.0, axis="y", secondary_axis="x", secondary_scale=0.5,
                samples=13, initial_phase_deg=-60.0, anim_name="idle",
            )[f"fang_{side}"]
        patch_clip_fn(bb_out, bones, "idle", idle_tracks, duration=2.0)

        walk_dur = 1.2
        walk_samples = 13
        walk_tracks: Dict[str, List[Dict[str, Any]]] = {}
        group_a = {("l", 1), ("r", 2), ("l", 3), ("r", 4)}
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            for idx in range(1, 5):
                phase = 0.0 if (side, idx) in group_a else math.pi
                coxa_b = f"leg_{side}{idx}_coxa"
                femur_b = f"leg_{side}{idx}_femur"
                tibia_b = f"leg_{side}{idx}_tibia"
                c_kfs: List[Dict[str, Any]] = []
                f_kfs: List[Dict[str, Any]] = []
                t_kfs: List[Dict[str, Any]] = []
                for s_i in range(walk_samples):
                    u = s_i / float(walk_samples - 1)
                    t_s = u * walk_dur
                    th = 2.0 * math.pi * u + phase
                    yaw_sw = 14.0 * math.sin(th) * sgn
                    lift = max(0.0, math.cos(th))
                    fem_z = 16.0 * lift * sgn
                    tib_z = -12.0 * max(0.0, math.cos(th - 0.65)) * sgn
                    c_kfs.append(anim_engine.make_keyframe("rotation", t_s, (0.0, yaw_sw, 0.0), "catmullrom", f"sp:w:{coxa_b}:{s_i}"))
                    f_kfs.append(anim_engine.make_keyframe("rotation", t_s, (0.0, 0.0, fem_z), "catmullrom", f"sp:w:{femur_b}:{s_i}"))
                    t_kfs.append(anim_engine.make_keyframe("rotation", t_s, (0.0, 0.0, tib_z), "catmullrom", f"sp:w:{tibia_b}:{s_i}"))
                walk_tracks[coxa_b] = c_kfs
                walk_tracks[femur_b] = f_kfs
                walk_tracks[tibia_b] = t_kfs
        patch_clip_fn(bb_out, bones, "walk", walk_tracks, duration=walk_dur)

        atk_dur = 1.8
        atk_tracks: Dict[str, List[Dict[str, Any]]] = {}
        body_rot = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.26, strike_frac=0.14, hitstop_frac=0.16,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(18.0, 0.0, 0.0),
            strike_rot=(-10.0, 0.0, 0.0), overshoot_deg=4.0, settle_rot=(0.0, 0.0, 0.0),
            bone_name="body", anim_name="attack",
        )
        body_pos = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.26, strike_frac=0.14, hitstop_frac=0.16,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(0.0, 2.2, 1.8),
            strike_rot=(0.0, 1.0, -3.2), overshoot_deg=0.5, settle_rot=(0.0, 0.0, 0.0),
            channel="position", bone_name="body", anim_name="attack",
        )
        atk_tracks["body"] = body_rot + body_pos
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            c1 = f"leg_{side}1_coxa"
            f1 = f"leg_{side}1_femur"
            t1 = f"leg_{side}1_tibia"
            c1_kfs = anim_engine.generate_combat_arc_keyframes(
                duration=atk_dur, anticipation_frac=0.26, strike_frac=0.14, hitstop_frac=0.16,
                start_rot=(0.0, 0.0, 0.0), windup_rot=(0.0, 16.0 * sgn, 24.0 * sgn),
                strike_rot=(0.0, -14.0 * sgn, 8.0 * sgn), overshoot_deg=5.0, settle_rot=(0.0, 0.0, 0.0),
                bone_name=c1, anim_name="attack",
            )
            atk_tracks[c1] = c1_kfs
            atk_tracks.update(
                anim_engine.simulate_damped_spring_chain(
                    c1_kfs, [f1, t1], duration=atk_dur, stiffness=44.0, damping=7.2, gain=0.45, anim_name="attack"
                )
            )
            for idx in (2, 3, 4):
                cb = f"leg_{side}{idx}_coxa"
                fb = f"leg_{side}{idx}_femur"
                tb = f"leg_{side}{idx}_tibia"
                atk_tracks[cb] = anim_engine.generate_combat_arc_keyframes(
                    duration=atk_dur, anticipation_frac=0.26, strike_frac=0.14, hitstop_frac=0.16,
                    start_rot=(0.0, 0.0, 0.0), windup_rot=(0.0, -5.0 * sgn, 2.5 * sgn),
                    strike_rot=(0.0, 6.0 * sgn, 4.0 * sgn), overshoot_deg=2.0, settle_rot=(0.0, 0.0, 0.0),
                    bone_name=cb, anim_name="attack",
                )
                atk_tracks[fb] = anim_engine.generate_combat_arc_keyframes(
                    duration=atk_dur, anticipation_frac=0.30, strike_frac=0.14, hitstop_frac=0.16,
                    start_rot=(0.0, 0.0, 0.0), windup_rot=(0.0, 0.0, 4.0 * sgn),
                    strike_rot=(0.0, 0.0, 6.0 * sgn), overshoot_deg=1.5, settle_rot=(0.0, 0.0, 0.0),
                    bone_name=fb, anim_name="attack",
                )
                atk_tracks[tb] = anim_engine.generate_combat_arc_keyframes(
                    duration=atk_dur, anticipation_frac=0.34, strike_frac=0.14, hitstop_frac=0.16,
                    start_rot=(0.0, 0.0, 0.0), windup_rot=(0.0, 0.0, -3.0 * sgn),
                    strike_rot=(0.0, 0.0, -4.0 * sgn), overshoot_deg=1.0, settle_rot=(0.0, 0.0, 0.0),
                    bone_name=tb, anim_name="attack",
                )
            atk_tracks[f"fang_{side}"] = anim_engine.generate_combat_arc_keyframes(
                duration=atk_dur, anticipation_frac=0.24, strike_frac=0.12, hitstop_frac=0.16,
                start_rot=(0.0, 0.0, 0.0), windup_rot=(-18.0, -26.0 * sgn, -16.0 * sgn),
                strike_rot=(14.0, 22.0 * sgn, 14.0 * sgn), overshoot_deg=6.0, settle_rot=(0.0, 0.0, 0.0),
                bone_name=f"fang_{side}", anim_name="attack",
            )
        atk_tracks.update(
            anim_engine.simulate_damped_spring_chain(
                body_rot, ["abdomen_1", "abdomen_2"], duration=atk_dur,
                stiffness=38.0, damping=6.5, gain=0.95, anim_name="attack",
            )
        )
        bolt_sc = anim_engine.generate_vfx_pulse_keyframes(
            t_on=0.44, t_peak=0.72, t_off=1.34, peak_scale=1.24, duration=atk_dur,
            bone_name="vfx_venom_bolt", anim_name="attack",
        )
        bolt_pos = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.25, strike_frac=0.22, hitstop_frac=0.14,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(0.0, 0.0, 0.0),
            strike_rot=(0.0, 0.0, -14.0), overshoot_deg=2.0, settle_rot=(0.0, 0.0, -18.0),
            channel="position", bone_name="vfx_venom_bolt", anim_name="attack",
        )
        atk_tracks["vfx_venom_bolt"] = bolt_sc + bolt_pos
        patch_clip_fn(bb_out, bones, "attack", atk_tracks, duration=atk_dur)


V61_BUILDERS: Dict[str, Callable[[type, Optional[Mapping[str, str]]], Any]] = {
    "celestial_serpent_dragon": build_celestial_serpent_dragon,
    "crimson_phoenix_boss": build_crimson_phoenix_boss,
    "shogun_samurai_boss": build_shogun_samurai_boss,
    "abyssal_arachnid_queen": build_abyssal_arachnid_queen,
}
