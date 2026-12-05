#!/usr/bin/env python3
"""Wave v11.0 Agent 11: 16x16 4-frame Vanilla-Jappa animated icon for Orin Geode Prism.

Generates exotic_orin_geode_prism_16 (16x64 vertical strip, .png.mcmeta, 256x256
nearest-neighbor animated preview GIF, horizontal contact sheet, and metrics JSON)
plus drop-in copies under rnd_lab/exotic_cinematic_dropin_bundle/icons_16/.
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
from PIL import Image, ImageDraw

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_model_judge as omj
import omni_sprite2d_fx as sfx


SPRITE_ID = "exotic_orin_geode_prism_16"
DISPLAY_NAME = "Orin Geode Prism"
WAVE_ID = "v11.0_exotic_icons16"

STAGE_ICON_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v110_exotic_icons16/exotic_orin_geode_prism_16"
)
DROPIN_ICONS16_DIR = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/icons_16"
)

RGB = Tuple[int, int, int]

# Curated Jappa cool-hue-shifted dark outlines (zero pure #000000 black).
ORIN_OUTLINES: Dict[str, RGB] = {
    "ice": (24, 34, 62),
    "sapphire": (26, 30, 60),
    "amethyst": (36, 23, 54),
    "obsidian": (34, 22, 50),
    "gold": (56, 30, 22),
}

# 16x16 faceted geode prism silhouette (1px border left free for Jappa outline).
# C: crown upper-left facet, L: left prism bevel, M: central prism table,
# R: right shadow facet, S: flanking crystal shard, G: Orin gold clasp, B: geode matrix.
PRISM_GRID: Tuple[str, ...] = (
    "................",
    "................",
    ".......CC.......",
    "......CCMM......",
    ".....LLCMMR.....",
    "....LLCCMMRR....",
    "...LLLCCMMRRR...",
    "...LLLMMMMRRR...",
    "...SLLMMMMRRS...",
    "...SSGGGGGGSS...",
    "....BBBBBBBB....",
    ".....BBBBBB.....",
    "......MMMM......",
    ".......MM.......",
    "................",
    "................",
)


def _ang_wrap_dist(a: float, b: float) -> float:
    return abs(((a - b + math.pi) % (2.0 * math.pi)) - math.pi)


def build_exotic_orin_geode_prism_16(n_frames: int = 4) -> List[np.ndarray]:
    """Build 4 locked-silhouette 16x16 frames of Orin's faceted sapphire-cyan geode prism."""
    cells = sfx._iter_grid_cells(PRISM_GRID)

    # Sapphire-cyan prism ramp (Oklab L from 0.34 to 0.97, cool-to-aqua hue shift).
    sap_deep = (34, 54, 134)
    sap_mid = (42, 92, 178)
    cyan_mid = (46, 138, 202)
    cyan_bright = (72, 176, 214)
    cyan_glow = (104, 202, 228)
    prism_lilac = (154, 136, 226)
    prism_peak = (238, 252, 255)

    # Orin merchant gold bezel clasp (warm shadow-to-highlight contrast).
    gold_dark = (138, 86, 32)
    gold_mid = (192, 136, 46)
    gold_bright = (232, 190, 84)

    # Volcanic obsidian geode cradle.
    obs_dark = (48, 38, 72)
    obs_mid = (74, 62, 106)
    obs_lit = (108, 98, 144)

    cx, cy = 7.5, 7.5
    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = sfx.SpriteCanvas(16, 16)
        # 4-quadrant angular prismatic sweep around prism center (7.5, 7.5).
        sweep_ang = -math.pi * 0.75 + (2.0 * math.pi * f_idx) / float(n_frames)

        for x, y, ch in cells:
            dx = x - cx
            dy = y - cy
            ang = math.atan2(dy, dx)
            d_ang = _ang_wrap_dist(ang, sweep_ang)
            r_dist = math.hypot(dx, dy)

            in_core = d_ang <= 0.38 and r_dist >= 1.4
            in_beam = d_ang <= 0.82
            in_wake = d_ang <= 1.25

            if ch == "C":
                if in_core and r_dist <= 4.2:
                    col = prism_peak
                elif in_beam:
                    col = cyan_glow
                elif in_wake:
                    col = cyan_bright
                else:
                    col = cyan_mid
                cv.set_px(x, y, col, "ice")

            elif ch == "L":
                if in_core and x in (4, 5) and y in (5, 6, 7):
                    col = prism_peak
                elif in_beam:
                    col = cyan_glow
                elif in_wake:
                    col = cyan_bright
                else:
                    col = cyan_mid
                cv.set_px(x, y, col, "ice")

            elif ch == "M":
                if in_core and ((x in (7, 8) and y in (4, 5)) or (x == 7 and y in (12, 13))):
                    col = prism_peak
                elif in_beam:
                    col = cyan_glow if y <= 9 else prism_lilac
                elif in_wake:
                    col = cyan_bright if x <= 7 else prism_lilac
                else:
                    col = sap_mid if y >= 7 else cyan_mid
                cv.set_px(x, y, col, "sapphire")

            elif ch == "R":
                if in_core and x == 9 and y in (6, 7):
                    col = prism_peak
                elif in_beam:
                    col = prism_lilac
                elif in_wake:
                    col = sap_mid
                else:
                    col = sap_deep
                cv.set_px(x, y, col, "sapphire")

            elif ch == "S":
                if in_beam:
                    col = cyan_glow if x < 7 else prism_lilac
                elif x < 7:
                    col = cyan_bright
                else:
                    col = sap_mid
                cv.set_px(x, y, col, "sapphire")

            elif ch == "G":
                if in_beam:
                    col = gold_bright
                elif x <= 7:
                    col = gold_mid
                else:
                    col = gold_dark
                cv.set_px(x, y, col, "gold")

            else:
                if in_beam:
                    col = obs_lit
                elif x <= 7:
                    col = obs_mid
                else:
                    col = obs_dark
                cv.set_px(x, y, col, "obsidian")

        cv.apply_jappa_outline(ORIN_OUTLINES)
        frames_out.append(cv.rgba)
    return frames_out


def _save_horizontal_strip_sheet(
    frames_rgba: Sequence[np.ndarray],
    out_path: Path,
    cell_size: int = 128,
) -> None:
    """Save a crisp horizontal nearest-neighbor strip sheet on minimalist White Bento tiles."""
    n = len(frames_rgba)
    gap = 8
    pad = 12
    total_w = pad * 2 + n * cell_size + max(0, n - 1) * gap
    total_h = pad * 2 + cell_size
    sheet = Image.new("RGB", (total_w, total_h), (244, 244, 246))
    draw = ImageDraw.Draw(sheet)

    for idx, fr in enumerate(frames_rgba):
        x0 = pad + idx * (cell_size + gap)
        y0 = pad
        draw.rectangle(
            [x0, y0, x0 + cell_size - 1, y0 + cell_size - 1],
            fill=(255, 255, 255),
            outline=(216, 220, 226),
            width=1,
        )
        fh, fw = int(fr.shape[0]), int(fr.shape[1])
        scale = max(1, (cell_size - 16) // max(fw, fh))
        spr_w, spr_h = fw * scale, fh * scale
        spr_img = Image.fromarray(fr, mode="RGBA").resize(
            (spr_w, spr_h), resample=Image.Resampling.NEAREST
        )
        ox = x0 + (cell_size - spr_w) // 2
        oy = y0 + (cell_size - spr_h) // 2
        sheet.paste(spr_img, (ox, oy), mask=spr_img.split()[3])

    sheet.save(out_path, format="PNG", optimize=True)


def export_orin_geode_prism_16(
    stage_dir: Union[str, Path] = STAGE_ICON_DIR,
    dropin_dir: Optional[Union[str, Path]] = DROPIN_ICONS16_DIR,
    frames: int = 4,
    frametime: int = 2,
    gif_size: int = 256,
) -> Dict[str, Any]:
    """Export strip, mcmeta, 256x256 GIF, horizontal sheet, metrics JSON, and drop-in copies."""
    out_root = Path(stage_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    n_frames = max(4, int(frames))
    ft = max(1, int(frametime))

    frames_rgba = build_exotic_orin_geode_prism_16(n_frames=n_frames)
    strip_rgba = np.concatenate(frames_rgba, axis=0)
    strip_img = Image.fromarray(strip_rgba, mode="RGBA")

    png_path = out_root / f"{SPRITE_ID}.png"
    png_bytes = sfx._encode_lossless_png_bytes(strip_img)
    png_path.write_bytes(png_bytes)

    mcmeta_path = out_root / f"{SPRITE_ID}.png.mcmeta"
    mcmeta_doc = {"animation": {"frametime": ft, "interpolate": False}}
    mcmeta_path.write_text(
        json.dumps(mcmeta_doc, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )

    gif_path = out_root / f"{SPRITE_ID}_preview.gif"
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

    sheet_path = out_root / f"{SPRITE_ID}_sheet.png"
    _save_horizontal_strip_sheet(frames_rgba, sheet_path, cell_size=128)

    base_mask = frames_rgba[0][:, :, 3] >= 128
    ious: List[float] = []
    pure_black_pixels = 0
    for fr in frames_rgba:
        op = fr[:, :, 3] >= 128
        inter = int((base_mask & op).sum())
        union = int((base_mask | op).sum())
        ious.append(float(inter / max(1, union)))
        if np.any(op):
            rgb = fr[op][:, :3]
            blk = (rgb[:, 0] <= 8) & (rgb[:, 1] <= 8) & (rgb[:, 2] <= 8)
            pure_black_pixels += int(blk.sum())

    judge_report = omj.judge_2d_sprite_animation(png_path, mcmeta_path=mcmeta_path)

    copied_dropin: List[str] = []
    if dropin_dir is not None:
        drop_root = Path(dropin_dir)
        drop_root.mkdir(parents=True, exist_ok=True)
        for src in (png_path, mcmeta_path, gif_path):
            dst = drop_root / src.name
            shutil.copy2(src, dst)
            copied_dropin.append(str(dst))

    metrics_doc: Dict[str, Any] = {
        "wave": WAVE_ID,
        "sprite_id": SPRITE_ID,
        "display_name": DISPLAY_NAME,
        "frame_size": [16, 16],
        "strip_size": [16, 16 * n_frames],
        "frame_count": n_frames,
        "frametime_ticks": ft,
        "png_path": str(png_path),
        "mcmeta_path": str(mcmeta_path),
        "preview_gif_path": str(gif_path),
        "sheet_path": str(sheet_path),
        "dropin_paths": copied_dropin,
        "png_bytes": len(png_bytes),
        "gif_bytes": gif_path.stat().st_size,
        "pure_black_pixels": pure_black_pixels,
        "silhouette_iou_min": round(float(min(ious)), 4),
        "locked_silhouette": bool(min(ious) == 1.0),
        "score": judge_report["score"],
        "grade": judge_report["grade"],
        "prescriptions_count": len(judge_report.get("prescriptions", [])),
        "judge": judge_report,
    }
    metrics_path = out_root / f"{SPRITE_ID}_metrics.json"
    metrics_path.write_text(
        json.dumps(metrics_doc, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    metrics_doc["metrics_path"] = str(metrics_path)
    return metrics_doc


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_exotic_icon16_exotic_orin_geode_prism_16",
        description="Generate 16x16 4-frame Vanilla-Jappa animated Orin Geode Prism icon.",
    )
    parser.add_argument("--out", default=str(STAGE_ICON_DIR), help="Output directory.")
    parser.add_argument("--dropin", default=str(DROPIN_ICONS16_DIR), help="Drop-in icons_16 directory.")
    parser.add_argument("--frames", type=int, default=4, help="Frame count (default: 4).")
    parser.add_argument("--frametime", type=int, default=2, help="Mcmeta frametime ticks (default: 2).")
    parser.add_argument("--gif-size", type=int, default=256, help="GIF preview size (default: 256).")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    res = export_orin_geode_prism_16(
        stage_dir=args.out,
        dropin_dir=args.dropin,
        frames=args.frames,
        frametime=args.frametime,
        gif_size=args.gif_size,
    )
    summary = {
        "sprite_id": res["sprite_id"],
        "strip_size": res["strip_size"],
        "score": res["score"],
        "grade": res["grade"],
        "subscores": res["judge"]["subscores"],
        "silhouette_iou": res["judge"]["metrics"]["mean_silhouette_iou"],
        "interior_motion_ratio": res["judge"]["metrics"]["interior_motion_ratio"],
        "pure_black_outline_ratio": res["judge"]["metrics"]["pure_black_outline_ratio"],
        "prescriptions": res["judge"]["prescriptions"],
        "metrics_path": res["metrics_path"],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
