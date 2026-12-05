#!/usr/bin/env python3
"""Exotic: The Returned - 16x16 4-frame Vanilla-Jappa animated icon: Korrin Forged Ingot.

Generates a locked-silhouette 16x64 vertical strip, .png.mcmeta, 256x256 nearest-neighbor
White Bento preview GIF, horizontal 4-frame contact sheet, metrics JSON, and copies the
drop-in assets to the Exotic bundle icons_16 directory.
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


SPRITE_SLUG = "exotic_korrin_forged_ingot_16"
DISPLAY_NAME = "Korrin Forged Ingot"
DEFAULT_STAGE_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v110_exotic_icons16"
    "/exotic_korrin_forged_ingot_16"
)
DEFAULT_DROPIN_DIR = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/icons_16"
)

RGB = Tuple[int, int, int]

# Jappa hue-shifted dark Oklab outlines (zero pure #000000 black)
OUTLINE_STEEL_COOL: RGB = (28, 32, 56)
OUTLINE_STEEL_RIM: RGB = (38, 44, 72)
OUTLINE_EMBER_WARM: RGB = (58, 26, 30)

# Cool anvil-forged steel ramp (indigo-slate shadow -> neutral steel -> silver specular)
STEEL_RAMP: Tuple[RGB, ...] = (
    (52, 60, 88),    # 0: deep forged shadow wall
    (74, 86, 118),   # 1: mid shadow wall
    (102, 118, 148), # 2: base anvil steel
    (132, 150, 178), # 3: lit top face steel
    (168, 184, 208), # 4: crisp bevel edge
    (208, 222, 238), # 5: bright steel rim gleam
    (242, 248, 255), # 6: sharp specular peak
)

# Korrin white-hot ember forge ramp (cherry crimson -> amber -> gold -> white-hot)
EMBER_RAMP: Tuple[RGB, ...] = (
    (148, 42, 34),   # 0: quenched cherry ember
    (196, 74, 34),   # 1: forge orange-red
    (232, 124, 42),  # 2: molten amber
    (250, 178, 66),  # 3: incandescent gold
    (255, 226, 134), # 4: white-hot core
    (255, 250, 220), # 5: incandescent spark
)

# 16x16 locked diagonal isometric forged ingot bar (1px Jappa outline added outside):
# R = top-left anvil rim bevel
# T = upper forged steel bevel face
# E = central white-hot ember forge fuller channel
# B = front-top chamfered bevel ridge
# L = left/heel chamfered end wall
# F = front-right forged side wall
# V = ember quench-vent along the front bevel wall
INGOT_GRID: Tuple[str, ...] = (
    "................",
    "................",
    "........RRR.....",
    ".......RTTTB....",
    "......RTTEETBF..",
    ".....RTTEEETBF..",
    "....RTTEEETBFF..",
    "...RTTEEETBVF...",
    "..LRTTEETBVFF...",
    "..LLTTTBBVFF....",
    "..LLLFFFFFF.....",
    "...LLFFFF.......",
    "....LFF.........",
    "................",
    "................",
    "................",
)


def _composite_white_bento_tile(frame_rgba: np.ndarray, size: int = 256) -> Image.Image:
    """Composite a 16x16 frame via integer nearest-neighbor onto a White Bento card."""
    canvas = Image.new("RGB", (size, size), (244, 244, 246))
    draw = ImageDraw.Draw(canvas)
    pad = max(12, size // 16)
    draw.rectangle(
        [pad // 2, pad // 2, size - pad // 2 - 1, size - pad // 2 - 1],
        fill=(255, 255, 255),
        outline=(216, 220, 226),
        width=1,
    )
    h, w = int(frame_rgba.shape[0]), int(frame_rgba.shape[1])
    base = max(1, max(w, h))
    scale = max(1, (size - 2 * pad) // base)
    spr_w, spr_h = w * scale, h * scale
    spr_img = Image.fromarray(frame_rgba, mode="RGBA").resize(
        (spr_w, spr_h), resample=Image.Resampling.NEAREST
    )
    ox = (size - spr_w) // 2
    oy = (size - spr_h) // 2
    canvas.paste(spr_img, (ox, oy), mask=spr_img.split()[3])
    return canvas


def build_exotic_korrin_forged_ingot_16(n_frames: int = 4) -> List[np.ndarray]:
    """Build locked-silhouette 16x16 frames of Blacksmith Korrin's glowing forged ingot."""
    cells = sfx._iter_grid_cells(INGOT_GRID)
    frames_out: List[np.ndarray] = []

    cx, cy = 6.9, 6.9
    for f_idx in range(n_frames):
        cv = sfx.SpriteCanvas(16, 16)
        theta = math.radians(150.0 + 90.0 * f_idx)
        hx = cx + 4.8 * math.cos(theta)
        hy = cy + 4.2 * math.sin(theta)
        # Ember pulse focal coordinate gliding along the central fuller spine
        ex_pts = (4.2, 5.6, 8.2, 6.4)
        ey_pts = (8.6, 7.2, 5.0, 6.8)
        ex = ex_pts[f_idx % 4]
        ey = ey_pts[f_idx % 4]

        for x, y, ch in cells:
            dist = math.hypot(x - hx, y - hy)
            edist = math.hypot(x - ex, y - ey)

            if ch == "E":
                # Recessed white-hot ember forge fuller with traveling incandescent core
                if edist <= 1.35:
                    stop = 5
                elif edist <= 2.25:
                    stop = 4
                elif edist <= 3.30:
                    stop = 3
                elif edist <= 4.40:
                    stop = 2
                else:
                    stop = 1
                cv.set_px(x, y, EMBER_RAMP[stop], "ember")

            elif ch == "V":
                # Front-wall quench-vent glowing warmly as the heat pulse passes
                if dist <= 3.10:
                    stop = 4
                elif dist <= 4.80:
                    stop = 2
                else:
                    stop = 1
                cv.set_px(x, y, EMBER_RAMP[stop], "ember")

            elif ch == "R":
                # Crisp top-left anvil rim bevel with traveling specular steel glint
                if dist <= 2.55:
                    col = STEEL_RAMP[6]
                elif dist <= 4.20:
                    col = STEEL_RAMP[5]
                else:
                    col = STEEL_RAMP[4]
                cv.set_px(x, y, col, "steel_rim")

            elif ch == "B":
                # Front-top chamfered bevel ridge catching warm/cool dual reflection
                if dist <= 2.25:
                    col = STEEL_RAMP[6]
                    mat = "steel"
                elif dist <= 3.85:
                    col = STEEL_RAMP[5]
                    mat = "steel"
                elif dist <= 5.40:
                    col = STEEL_RAMP[4]
                    mat = "steel"
                else:
                    col = STEEL_RAMP[3]
                    mat = "steel"
                cv.set_px(x, y, col, mat)

            elif ch == "T":
                # Upper forged steel face surrounding the glowing ember fuller
                if dist <= 2.40:
                    col = EMBER_RAMP[3] if y >= 5 else STEEL_RAMP[5]
                    mat = "ember" if y >= 5 else "steel"
                elif dist <= 4.10:
                    col = STEEL_RAMP[4]
                    mat = "steel"
                elif dist <= 5.80:
                    col = STEEL_RAMP[3]
                    mat = "steel"
                else:
                    col = STEEL_RAMP[2]
                    mat = "steel"
                cv.set_px(x, y, col, mat)

            elif ch == "L":
                # Left chamfered heel wall with soft anvil gleam
                if dist <= 2.65:
                    col = STEEL_RAMP[4]
                elif dist <= 4.35:
                    col = STEEL_RAMP[3]
                elif y <= 9:
                    col = STEEL_RAMP[2]
                else:
                    col = STEEL_RAMP[1]
                cv.set_px(x, y, col, "steel")

            else:
                # Front-right shadowed forged side wall with travelling metallic sheen
                if dist <= 2.85:
                    col = STEEL_RAMP[3]
                elif dist <= 4.65:
                    col = STEEL_RAMP[2]
                elif y <= 9:
                    col = STEEL_RAMP[1]
                else:
                    col = STEEL_RAMP[0]
                cv.set_px(x, y, col, "steel")

        # Deterministic selective 1px Jappa dark hue-shifted outline (locked silhouette)
        cv.apply_jappa_outline(
            {
                "steel": OUTLINE_STEEL_COOL,
                "steel_rim": OUTLINE_STEEL_RIM,
                "ember": OUTLINE_EMBER_WARM,
            }
        )
        frames_out.append(cv.rgba)

    return frames_out


def export_exotic_korrin_forged_ingot_16(
    stage_dir: Union[str, Path] = DEFAULT_STAGE_DIR,
    dropin_dir: Optional[Union[str, Path]] = DEFAULT_DROPIN_DIR,
    frames: int = 4,
    frametime: int = 3,
    gif_size: int = 256,
) -> Dict[str, Any]:
    """Export strip, .mcmeta, preview GIF, horizontal sheet, metrics JSON, and drop-in copies."""
    out_dir = Path(stage_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    n_frames = max(4, int(frames))
    ft = max(1, int(frametime))

    frames_rgba = build_exotic_korrin_forged_ingot_16(n_frames=n_frames)
    strip_rgba = np.concatenate(frames_rgba, axis=0)
    strip_img = Image.fromarray(strip_rgba, mode="RGBA")

    png_path = out_dir / f"{SPRITE_SLUG}.png"
    png_bytes = sfx._encode_lossless_png_bytes(strip_img)
    png_path.write_bytes(png_bytes)

    mcmeta_path = out_dir / f"{SPRITE_SLUG}.png.mcmeta"
    mcmeta_doc = {"animation": {"frametime": ft, "interpolate": False}}
    mcmeta_path.write_text(json.dumps(mcmeta_doc, indent=2) + "\n", encoding="utf-8")

    gif_path = out_dir / f"{SPRITE_SLUG}_preview.gif"
    gif_frames = [_composite_white_bento_tile(fr, size=int(gif_size)) for fr in frames_rgba]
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

    sheet_path = out_dir / f"{SPRITE_SLUG}_sheet.png"
    sfx._save_bento_contact_sheet(frames_rgba, sheet_path, cell_size=128)

    judge_report = omj.judge_2d_sprite_animation(png_path, mcmeta_path=mcmeta_path)

    # Verify strict 100% locked silhouette and zero pure-black opaque pixels
    base_mask = frames_rgba[0][:, :, 3] >= 128
    ious: List[float] = []
    pure_black_opaque_px = 0
    for fr in frames_rgba:
        op = fr[:, :, 3] >= 128
        inter = int((base_mask & op).sum())
        union = int((base_mask | op).sum())
        ious.append(float(inter / max(1, union)))
        if np.any(op):
            rgb = fr[op][:, :3]
            blk = (rgb[:, 0] <= 8) & (rgb[:, 1] <= 8) & (rgb[:, 2] <= 8)
            pure_black_opaque_px += int(blk.sum())

    metrics_doc: Dict[str, Any] = {
        "sprite_id": SPRITE_SLUG,
        "display_name": DISPLAY_NAME,
        "frame_size": [16, 16],
        "strip_size": [16, 16 * n_frames],
        "frame_count": n_frames,
        "frametime_ticks": ft,
        "locked_silhouette": bool(min(ious) == 1.0),
        "silhouette_iou_min": round(float(min(ious)), 4),
        "pure_black_opaque_pixels": pure_black_opaque_px,
        "png_path": str(png_path),
        "mcmeta_path": str(mcmeta_path),
        "preview_gif_path": str(gif_path),
        "sheet_path": str(sheet_path),
        "png_bytes": len(png_bytes),
        "gif_bytes": gif_path.stat().st_size,
        "judge": judge_report,
    }

    metrics_path = out_dir / f"{SPRITE_SLUG}_metrics.json"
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

    return metrics_doc


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_exotic_icon16_exotic_korrin_forged_ingot_16",
        description="Generate 16x16 4-frame animated Korrin Forged Ingot icon.",
    )
    parser.add_argument("--out", default=str(DEFAULT_STAGE_DIR), help="Output directory.")
    parser.add_argument("--dropin", default=str(DEFAULT_DROPIN_DIR), help="Drop-in bundle directory.")
    parser.add_argument("--frames", type=int, default=4, help="Animation frames (default: 4).")
    parser.add_argument("--frametime", type=int, default=3, help="mcmeta frametime ticks (default: 3).")
    parser.add_argument("--gif-size", type=int, default=256, help="GIF tile size (default: 256).")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    result = export_exotic_korrin_forged_ingot_16(
        stage_dir=args.out,
        dropin_dir=args.dropin,
        frames=args.frames,
        frametime=args.frametime,
        gif_size=args.gif_size,
    )
    j = result["judge"]
    metrics = j["metrics"]
    assert float(j["score"]) >= 98.0, f"Judge score below 98.0: {j['score']}"
    assert str(j["grade"]) == "S", f"Expected Grade S, got {j['grade']}"
    assert len(j.get("prescriptions", [])) == 0, f"Prescriptions found: {j['prescriptions']}"
    assert float(metrics["pure_black_outline_ratio"]) == 0.0, (
        f"Pure black outline ratio != 0.0: {metrics['pure_black_outline_ratio']}"
    )
    assert float(metrics["mean_silhouette_iou"]) == 1.0, (
        f"Silhouette IoU != 1.0: {metrics['mean_silhouette_iou']}"
    )
    assert float(metrics["interior_motion_ratio"]) >= 0.40, (
        f"Interior motion ratio < 0.40: {metrics['interior_motion_ratio']}"
    )
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
