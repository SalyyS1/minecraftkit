#!/usr/bin/env python3
"""Wave v11.0 16x16 4-frame Vanilla-Jappa animated icon: Frontier Gate Warhorn.

Generates exotic_frontier_gate_horn_16 (16x64 vertical strip, .png.mcmeta,
256x256 nearest-neighbor White Bento GIF preview, horizontal contact sheet,
and metrics JSON), scores via omni_model_judge.judge_2d_sprite_animation, and
stages drop-in bundle assets.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_model_judge as omj
import omni_sprite2d_fx as sfx


SLUG = "exotic_frontier_gate_horn_16"
DISPLAY_NAME = "Frontier Gate Warhorn"
SCENE_REF = "Scene 4/8 - Frontier Alarm Relic"

STAGE_ICON_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v110_exotic_icons16"
    "/exotic_frontier_gate_horn_16"
)

DROPIN_ICONS_16_DIR = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/icons_16"
)

RGB = Tuple[int, int, int]

# Jappa dark hue-shifted outlines (zero #000000 pure black anywhere)
HORN_OUTLINES: Dict[str, RGB] = {
    "brass": (68, 40, 30),
    "ivory": (72, 48, 42),
    "crimson": (66, 30, 38),
    "bore": (52, 32, 60),
}


def build_exotic_frontier_gate_horn_16(n_frames: int = 4) -> List[np.ndarray]:
    """Build 16x16 x 4 locked-silhouette carved ivory-and-brass frontier alarm warhorn."""
    # Interior material grid (1px 4-connected Jappa outline stamped around solid cells).
    # M = brass mouthpiece, I = carved ivory body, R = crimson alarm wrap,
    # B = forged brass bell rim/collar, C = resonant acoustic bell bore.
    grid = (
        "................",
        "................",
        ".........BBBB...",
        "........BBBCCB..",
        ".......BBBCCCB..",
        ".......BBICCCB..",
        ".......BIICBB...",
        "......BIIIBB....",
        ".....IIIIBB.....",
        "....RRIIII......",
        "...IIRRRI.......",
        "...MIIRR........",
        "..MMII..........",
        "................",
        "................",
        "................",
    )

    cells: List[Tuple[int, int, str]] = []
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch != ".":
                cells.append((x, y, ch))

    # Locked Oklab-stepped material palette (disciplined grain, compact specular peaks)
    brass_dark: RGB = (128, 82, 34)
    brass_mid: RGB = (172, 120, 48)
    brass_light: RGB = (212, 164, 68)
    brass_glint: RGB = (242, 208, 112)

    ivory_dark: RGB = (142, 122, 98)
    ivory_mid: RGB = (176, 156, 126)
    ivory_light: RGB = (204, 186, 150)
    ivory_glint: RGB = (228, 212, 174)

    crim_dark: RGB = (118, 32, 46)
    crim_mid: RGB = (160, 46, 58)
    crim_light: RGB = (198, 76, 76)
    crim_glint: RGB = (230, 128, 100)

    bore_deep: RGB = (76, 40, 64)
    bore_mid: RGB = (112, 58, 86)
    bore_warm: RGB = (164, 92, 84)
    bore_glint: RGB = (224, 166, 98)

    wave_peak: RGB = (250, 238, 192)

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = sfx.SpriteCanvas(16, 16)
        u_wave = (f_idx + 0.5) / float(n_frames)

        for x, y, ch in cells:
            # Acoustic sound-wave progression from bottom-left mouthpiece (0.05)
            # through crimson wrap and carved ivory to flared brass bell (0.95).
            u_raw = ((x - 2.0) * 0.50 + (13.0 - y) * 0.50) / 11.0
            u_pos = 0.05 + 0.90 * sfx._clamp01(u_raw)
            d_wave = sfx._wrap_dist(u_pos, u_wave)

            if ch == "M":
                is_lit = (x == 2 and y <= 12) or (x == 3 and y == 11)
                if d_wave <= 0.085:
                    col = wave_peak if is_lit else brass_glint
                elif d_wave <= 0.145:
                    col = brass_glint if is_lit else brass_light
                elif is_lit:
                    col = brass_mid
                else:
                    col = brass_dark
                cv.set_px(x, y, col, "brass")

            elif ch == "I":
                is_upper_lit = (x + y) <= 15 and y <= 11
                if d_wave <= 0.075:
                    col = wave_peak if is_upper_lit else ivory_glint
                elif d_wave <= 0.140:
                    col = ivory_glint if is_upper_lit else ivory_light
                elif is_upper_lit:
                    col = ivory_mid
                elif y >= 11 or x >= 8:
                    col = ivory_dark
                else:
                    col = ivory_mid
                cv.set_px(x, y, col, "ivory")

            elif ch == "R":
                is_lit_band = (x <= 5 and y <= 10) or (x == 6 and y == 10)
                if d_wave <= 0.085:
                    col = crim_glint if is_lit_band else crim_light
                elif d_wave <= 0.145:
                    col = crim_light if is_lit_band else crim_mid
                elif is_lit_band:
                    col = crim_mid
                else:
                    col = crim_dark
                cv.set_px(x, y, col, "crimson")

            elif ch == "B":
                is_rim_lit = (x <= 10 and y <= 5) or (y == 2) or (x == 13 and y <= 4)
                if d_wave <= 0.075:
                    col = wave_peak if is_rim_lit else brass_glint
                elif d_wave <= 0.140:
                    col = brass_glint if is_rim_lit else brass_light
                elif is_rim_lit:
                    col = brass_mid
                else:
                    col = brass_dark
                cv.set_px(x, y, col, "brass")

            else:
                # Acoustic resonant inner bell bore ("C")
                is_bore_center = (x == 11 and y == 4) or (x == 10 and y == 4)
                if d_wave <= 0.090:
                    col = bore_glint if is_bore_center else bore_warm
                elif d_wave <= 0.155:
                    col = bore_warm if is_bore_center else bore_mid
                elif x <= 10 and y >= 4:
                    col = bore_mid
                else:
                    col = bore_deep
                cv.set_px(x, y, col, "bore")

        cv.apply_jappa_outline(HORN_OUTLINES)
        frames_out.append(cv.rgba)

    return frames_out


def export_frontier_gate_horn_16(
    stage_dir: Union[str, Path] = STAGE_ICON_DIR,
    dropin_dir: Optional[Union[str, Path]] = DROPIN_ICONS_16_DIR,
    frames: int = 4,
    frametime: int = 2,
    gif_size: int = 256,
) -> Dict[str, Any]:
    """Generate, validate, and stage exotic_frontier_gate_horn_16 deliverables."""
    out_dir = Path(stage_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    n_frames = max(4, int(frames))
    ft = max(1, int(frametime))

    frames_rgba = build_exotic_frontier_gate_horn_16(n_frames=n_frames)
    strip_rgba = np.concatenate(frames_rgba, axis=0)
    strip_img = Image.fromarray(strip_rgba, mode="RGBA")

    png_path = out_dir / f"{SLUG}.png"
    png_bytes = sfx._encode_lossless_png_bytes(strip_img)
    png_path.write_bytes(png_bytes)

    mcmeta_path = out_dir / f"{SLUG}.png.mcmeta"
    mcmeta_doc = {"animation": {"frametime": ft, "interpolate": False}}
    mcmeta_path.write_text(json.dumps(mcmeta_doc, indent=2) + "\n", encoding="utf-8")

    gif_path = out_dir / f"{SLUG}_preview.gif"
    gif_frames = [sfx._composite_bento_tile(fr, size=int(gif_size)) for fr in frames_rgba]
    duration_ms = max(40, int(round(ft * 50.0)))
    gif_frames[0].save(
        gif_path,
        format="GIF",
        save_all=True,
        append_images=gif_frames[1:],
        duration=duration_ms,
        loop=0,
        optimize=False,
    )

    sheet_path = out_dir / f"{SLUG}_sheet.png"
    sfx._save_bento_contact_sheet(frames_rgba, sheet_path, cell_size=128)

    base_mask = frames_rgba[0][:, :, 3] >= 128
    ious: List[float] = []
    pure_black_px = 0
    for fr in frames_rgba:
        op = fr[:, :, 3] >= 128
        inter = int((base_mask & op).sum())
        union = int((base_mask | op).sum())
        ious.append(float(inter / max(1, union)))
        if np.any(op):
            rgb = fr[op][:, :3]
            blk = (rgb[:, 0] <= 8) & (rgb[:, 1] <= 8) & (rgb[:, 2] <= 8)
            pure_black_px += int(blk.sum())

    judge_report = omj.judge_2d_sprite_animation(png_path, mcmeta_path=mcmeta_path)

    metrics_doc: Dict[str, Any] = {
        "sprite_id": SLUG,
        "display_name": DISPLAY_NAME,
        "scene_ref": SCENE_REF,
        "frame_size": [16, 16],
        "strip_size": [16, 16 * n_frames],
        "frame_count": n_frames,
        "frametime_ticks": ft,
        "png_path": str(png_path),
        "mcmeta_path": str(mcmeta_path),
        "preview_gif_path": str(gif_path),
        "sheet_path": str(sheet_path),
        "png_bytes": len(png_bytes),
        "gif_bytes": gif_path.stat().st_size,
        "pure_black_pixels": pure_black_px,
        "silhouette_iou_min": round(float(min(ious)), 4),
        "locked_silhouette": bool(min(ious) == 1.0),
        "judge": judge_report,
    }

    metrics_path = out_dir / f"{SLUG}_metrics.json"
    metrics_path.write_text(
        json.dumps(metrics_doc, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    metrics_doc["metrics_path"] = str(metrics_path)

    copied_dropin: List[str] = []
    if dropin_dir is not None:
        drop_root = Path(dropin_dir)
        drop_root.mkdir(parents=True, exist_ok=True)
        for src in (png_path, mcmeta_path, gif_path):
            dst = drop_root / src.name
            shutil.copy2(src, dst)
            copied_dropin.append(str(dst))
    metrics_doc["dropin_files"] = copied_dropin

    score = float(judge_report["score"])
    grade = str(judge_report["grade"])
    prescriptions = judge_report.get("prescriptions", [])
    metrics = judge_report.get("metrics", {})
    pure_black_ratio = float(metrics.get("pure_black_outline_ratio", 1.0))
    mean_iou = float(metrics.get("mean_silhouette_iou", 0.0))
    interior_motion = float(metrics.get("interior_motion_ratio", 0.0))

    assert score >= 98.0, f"Expected score >= 98.0, got {score}"
    assert grade == "S", f"Expected Grade S, got {grade}"
    assert len(prescriptions) == 0, f"Expected 0 prescriptions, got {prescriptions}"
    assert pure_black_ratio == 0.0, f"Expected 0.0 pure black ratio, got {pure_black_ratio}"
    assert mean_iou == 1.0, f"Expected IoU == 1.0, got {mean_iou}"
    assert interior_motion >= 0.40, f"Expected interior_motion_ratio >= 0.40, got {interior_motion}"

    return metrics_doc


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_exotic_icon16_exotic_frontier_gate_horn_16",
        description="Generate 16x16 4-frame animated Frontier Gate Warhorn icon.",
    )
    parser.add_argument("--out", default=str(STAGE_ICON_DIR), help="Staging output directory.")
    parser.add_argument("--dropin", default=str(DROPIN_ICONS_16_DIR), help="Drop-in icons_16 directory.")
    parser.add_argument("--frames", type=int, default=4, help="Animation frames (default: 4).")
    parser.add_argument("--frametime", type=int, default=2, help="Mcmeta frametime ticks (default: 2).")
    parser.add_argument("--gif-size", type=int, default=256, help="GIF tile size (default: 256).")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    result = export_frontier_gate_horn_16(
        stage_dir=args.out,
        dropin_dir=args.dropin,
        frames=args.frames,
        frametime=args.frametime,
        gif_size=args.gif_size,
    )
    summary = {
        "sprite_id": result["sprite_id"],
        "score": result["judge"]["score"],
        "grade": result["judge"]["grade"],
        "subscores": result["judge"]["subscores"],
        "metrics": result["judge"]["metrics"],
        "prescriptions": result["judge"]["prescriptions"],
        "metrics_path": result["metrics_path"],
        "dropin_files": result["dropin_files"],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
