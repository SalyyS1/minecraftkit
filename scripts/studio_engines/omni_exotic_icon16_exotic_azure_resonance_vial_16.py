#!/usr/bin/env python3
"""Generate 16x16 4-frame Vanilla-Jappa animated icon: exotic_azure_resonance_vial_16.

Produces a 16x64 locked-silhouette vertical animation strip, .png.mcmeta,
256x256 nearest-neighbor White Bento animated GIF, horizontal 4-frame contact
sheet, metrics JSON, and drop-in bundle copies.
"""

from __future__ import annotations

import argparse
import json
import math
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


SPRITE_ID = "exotic_azure_resonance_vial_16"
DISPLAY_NAME = "Azure Resonance Vial"
N_FRAMES = 4
FRAMETIME_TICKS = 2
GIF_SIZE = 256

DEFAULT_STAGE_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v110_exotic_icons16/exotic_azure_resonance_vial_16"
)

DEFAULT_DROPIN_DIR = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/icons_16"
)

RGB = Tuple[int, int, int]

# Jappa hue-shifted dark outlines (zero pure #000000 black pixels)
VIAL_OUTLINES: Dict[str, RGB] = {
    "ice": (30, 40, 70),
    "glass": (33, 45, 70),
    "steel": (33, 38, 65),
    "amethyst": (42, 28, 62),
}

# 16x16 locked silhouette body mask (1px Jappa outline is stamped around this mask)
# K = obsidian-amethyst crystal stopper
# S = silver filigree collar, wing brackets, side clasps, and base foot
# G = crystal glass neck and walls
# V = cyan-azure soul-vein liquid chamber
# R = central glowing resonance rune diamond
VIAL_GRID: Tuple[str, ...] = (
    "................",
    "......KKKK......",
    ".....SSSSSS.....",
    ".......VV.......",
    ".......VV.......",
    "......SVVS......",
    "....SSGVVGSS....",
    "...SGVVRRVVGS...",
    "...SGVRRRRVGS...",
    "...GGVVRRVVGG...",
    "...SGVVVVVVGS...",
    "....SSVVVVSS....",
    ".....SSSSSS.....",
    "......SSSS......",
    "................",
    "................",
)


def _ang_dist(a: float, b: float) -> float:
    """Shortest unsigned angular distance in [0, pi]."""
    return abs(((a - b + math.pi) % (2.0 * math.pi)) - math.pi)


def build_exotic_azure_resonance_vial_16(n_frames: int = N_FRAMES) -> List[np.ndarray]:
    """Render 4 locked-silhouette 16x16 frames for the Azure Resonance Vial."""
    cells = sfx._iter_grid_cells(VIAL_GRID)

    # Obsidian-amethyst stopper cap
    stop_dark = (68, 46, 108)
    stop_mid = (104, 74, 154)
    stop_lit = (148, 114, 198)

    # Forged silver filigree ramp
    sil_dark = (82, 98, 134)
    sil_mid = (120, 140, 176)
    sil_lit = (162, 182, 212)
    sil_spec = (204, 224, 244)

    # Crystal glass bevel walls
    gl_dark = (52, 84, 126)
    gl_mid = (86, 132, 174)
    gl_lit = (142, 190, 222)

    # Returned soul-vein cyan-azure resonance ramp
    az_deep = (28, 72, 152)
    az_mid = (36, 118, 200)
    az_cyan = (54, 174, 228)
    az_glow = (114, 218, 246)
    az_peak = (218, 246, 255)

    cx, cy = 7.5, 8.2
    frames_out: List[np.ndarray] = []

    for f_idx in range(n_frames):
        cv = sfx.SpriteCanvas(16, 16)
        t = f_idx / float(n_frames)
        # Diagonal-quadrant rotating resonance beam maximizes centroid travel and keeps loop seam near 1.0
        beam_ang = -math.pi * 0.75 + 2.0 * math.pi * t

        for x, y, ch in cells:
            dx = x - cx
            dy = y - cy
            ang = math.atan2(dy, dx)
            d_beam = _ang_dist(ang, beam_ang)
            in_core_arc = d_beam <= 0.76
            in_halo_arc = d_beam <= 1.38

            if ch == "K":
                if in_core_arc:
                    col = stop_lit
                elif in_halo_arc or x <= 7:
                    col = stop_mid
                else:
                    col = stop_dark
                cv.set_px(x, y, col, "amethyst")

            elif ch == "S":
                # Silver filigree wings, neck collar, side clasps, and base foot
                if in_core_arc:
                    col = sil_spec if (y in (2, 5, 6, 11, 12)) else sil_lit
                elif in_halo_arc:
                    col = sil_lit if y <= 10 else sil_mid
                elif dx < 0.0 and y <= 10:
                    col = sil_lit if y in (2, 6, 7) else sil_mid
                else:
                    col = sil_mid if y <= 10 else sil_dark
                cv.set_px(x, y, col, "steel")

            elif ch == "G":
                if in_core_arc:
                    col = gl_lit
                elif dx < 0.0:
                    col = gl_lit if y == 6 else gl_mid
                else:
                    col = gl_mid if in_halo_arc else gl_dark
                cv.set_px(x, y, col, "glass")

            elif ch == "R":
                # Central glowing resonance rune diamond inside the phial
                is_heart = (y == 8 and x in (7, 8))
                if in_core_arc:
                    col = az_peak
                elif in_halo_arc:
                    col = az_peak if is_heart else az_glow
                else:
                    col = az_glow if is_heart else az_cyan
                cv.set_px(x, y, col, "ice")

            else:
                # Soul-vein cyan-azure resonance liquid and neck conduit
                if y <= 5:
                    if in_core_arc:
                        col = az_glow
                    elif in_halo_arc:
                        col = az_cyan
                    else:
                        col = az_mid
                elif in_core_arc:
                    col = az_peak if (y in (7, 8, 9) and abs(dx) >= 1.8 and d_beam <= 0.44) else az_glow
                elif in_halo_arc:
                    col = az_cyan
                else:
                    col = az_mid if (y <= 7 or dx < 0.0) else az_deep
                cv.set_px(x, y, col, "ice")

        cv.apply_jappa_outline(VIAL_OUTLINES)
        frames_out.append(cv.rgba)

    return frames_out


def export_exotic_azure_resonance_vial_16(
    stage_dir: Union[str, Path] = DEFAULT_STAGE_DIR,
    dropin_dir: Optional[Union[str, Path]] = DEFAULT_DROPIN_DIR,
    n_frames: int = N_FRAMES,
    frametime: int = FRAMETIME_TICKS,
    gif_size: int = GIF_SIZE,
) -> Dict[str, Any]:
    """Export strip, .mcmeta, 256x256 GIF, horizontal sheet, metrics JSON, and drop-in copies."""
    out_dir = Path(stage_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    frames_count = max(4, int(n_frames))
    ft = max(1, int(frametime))

    frames_rgba = build_exotic_azure_resonance_vial_16(n_frames=frames_count)
    strip_rgba = np.concatenate(frames_rgba, axis=0)
    strip_img = Image.fromarray(strip_rgba, mode="RGBA")

    png_path = out_dir / f"{SPRITE_ID}.png"
    png_bytes = sfx._encode_lossless_png_bytes(strip_img)
    png_path.write_bytes(png_bytes)

    mcmeta_path = out_dir / f"{SPRITE_ID}.png.mcmeta"
    mcmeta_doc = {"animation": {"frametime": ft, "interpolate": False}}
    mcmeta_path.write_text(json.dumps(mcmeta_doc, indent=2) + "\n", encoding="utf-8")

    gif_path = out_dir / f"{SPRITE_ID}_preview.gif"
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

    sheet_path = out_dir / f"{SPRITE_ID}_sheet.png"
    sfx._save_bento_contact_sheet(frames_rgba, sheet_path, cell_size=128)

    # Measure strict silhouette lock and pure #000000 outline pixels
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
        "sprite_id": SPRITE_ID,
        "display_name": DISPLAY_NAME,
        "frame_size": [16, 16],
        "strip_size": [16, 16 * frames_count],
        "frame_count": frames_count,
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

    metrics_path = out_dir / f"{SPRITE_ID}_metrics.json"
    metrics_path.write_text(json.dumps(metrics_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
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

    return metrics_doc


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_exotic_icon16_exotic_azure_resonance_vial_16",
        description="Generate 16x16 4-frame Vanilla-Jappa animated icon exotic_azure_resonance_vial_16.",
    )
    parser.add_argument("--out", default=str(DEFAULT_STAGE_DIR), help="Stage output directory.")
    parser.add_argument("--dropin", default=str(DEFAULT_DROPIN_DIR), help="Drop-in icons_16 directory.")
    parser.add_argument("--frames", type=int, default=N_FRAMES, help="Frame count (default: 4).")
    parser.add_argument("--frametime", type=int, default=FRAMETIME_TICKS, help="mcmeta frametime ticks.")
    parser.add_argument("--gif-size", type=int, default=GIF_SIZE, help="GIF tile size (default: 256).")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    res = export_exotic_azure_resonance_vial_16(
        stage_dir=args.out,
        dropin_dir=args.dropin,
        n_frames=args.frames,
        frametime=args.frametime,
        gif_size=args.gif_size,
    )
    print(json.dumps(res, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
