#!/usr/bin/env python3
"""Wave v11.0 16x16 4-frame Vanilla-Jappa animated icon: exotic_crimson_vitality_flask_16.

Generates the Infirmary Apothecary Lyra ruby-red healing elixir flask with gold
stopper and rising internal bubble sheen as a locked-silhouette 16x64 vertical
animation strip, .png.mcmeta, 256x256 nearest-neighbor animated GIF preview,
horizontal 4-frame White Bento contact sheet, metrics JSON, and drop-in bundle
copies.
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


SPRITE_ID = "exotic_crimson_vitality_flask_16"
DISPLAY_NAME = "Crimson Vitality Flask"
FRAME_COUNT = 4
FRAMETIME_TICKS = 3
GIF_SIZE = 256

DEFAULT_STAGE_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v110_exotic_icons16"
    "/exotic_crimson_vitality_flask_16"
)

DEFAULT_DROPIN_DIR = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/icons_16"
)

RGB = Tuple[int, int, int]

FLASK_OUTLINES: Dict[str, RGB] = {
    "gold": sfx.JAPPA_OUTLINE_PALETTE["gold"],
    "glass": sfx.JAPPA_OUTLINE_PALETTE["glass"],
    "crimson": sfx.JAPPA_OUTLINE_PALETTE["crimson"],
}

# Locked 16x16 body grid (1px Jappa 4-connected outline expands into rows 1..14, cols 2..13).
# G = gold stopper/collar, C = crystal glass vessel, R = ruby healing elixir interior.
FLASK_GRID: Tuple[str, ...] = (
    "................",
    "................",
    "......GGGG......",
    "......GGGG......",
    ".....GGGGGG.....",
    "......CCCC......",
    ".....CCCCCC.....",
    "....CCRRRRCC....",
    "...CRRRRRRRRC...",
    "...CRRRRRRRRC...",
    "...CRRRRRRRRC...",
    "...CRRRRRRRRC...",
    "....CRRRRRRC....",
    ".....CCCCCC.....",
    "................",
    "................",
)


def build_exotic_crimson_vitality_flask_16(n_frames: int = FRAME_COUNT) -> List[np.ndarray]:
    """Render 4 locked-silhouette 16x16 frames of the Crimson Vitality Flask."""
    cells = sfx._iter_grid_cells(FLASK_GRID)

    # Gold stopper Oklab-stepped ramp (warm honey-gold to sunlit peak)
    gold_dark: RGB = (138, 84, 28)
    gold_mid: RGB = (194, 136, 42)
    gold_light: RGB = (238, 190, 72)
    gold_spec: RGB = (255, 240, 166)

    # Crystal glass Oklab-stepped ramp (cool sapphire shadow to crisp white-cyan highlight)
    glass_dark: RGB = (66, 94, 128)
    glass_mid: RGB = (108, 146, 180)
    glass_light: RGB = (166, 204, 230)
    glass_spec: RGB = (232, 248, 255)

    # Ruby healing elixir Oklab-stepped ramp (deep garnet-plum to luminous rose bubble core)
    ruby_deep: RGB = (108, 18, 44)
    ruby_dark: RGB = (154, 24, 52)
    ruby_mid: RGB = (204, 40, 62)
    ruby_light: RGB = (238, 78, 86)
    ruby_sheen: RGB = (252, 146, 150)
    ruby_bubble: RGB = (255, 226, 228)

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = sfx.SpriteCanvas(16, 16)
        u_rise = (f_idx + 0.5) / float(n_frames)

        # Buoyant primary healing bubble winding gently upward through the ruby core
        bub_y = 11.8 - 4.4 * u_rise
        bub_x = 7.5 - 1.2 * math.sin(2.0 * math.pi * u_rise)

        for x, y, ch in cells:
            # Map vertical flask coordinate into [0.10, 0.90] so top stopper and bottom bulb stay phase-separated
            v_norm = sfx._clamp01((13.0 - y) / 11.0 + (7.5 - x) * 0.020)
            u_pos = 0.10 + 0.80 * v_norm
            d_wave = sfx._wrap_dist(u_pos, u_rise)

            if ch == "G":
                if d_wave <= 0.11 and x <= 8:
                    col = gold_spec
                elif d_wave <= 0.19 or (x == 6 and y <= 4):
                    col = gold_light
                elif x <= 8:
                    col = gold_mid
                else:
                    col = gold_dark
                cv.set_px(x, y, col, "gold")
            elif ch == "C":
                is_left_rim = x <= 6
                if d_wave <= 0.11 and x <= 7:
                    col = glass_spec
                elif d_wave <= 0.19:
                    col = glass_light if is_left_rim else glass_mid
                elif is_left_rim and y in (5, 6, 7, 8, 9, 10, 11):
                    col = glass_light if x <= 5 else glass_mid
                elif x >= 10 or y == 13:
                    col = glass_dark
                else:
                    col = glass_mid
                cv.set_px(x, y, col, "glass")
            else:
                # Ruby healing elixir interior with rising bubble sheen and top-left lighting
                d_bub = math.hypot((x - bub_x) * 1.0, (y - bub_y) * 1.05)
                lit_bias = (7.5 - x) * 0.06 + (9.5 - y) * 0.04

                if d_bub <= 0.78:
                    col = ruby_bubble
                elif d_bub <= 1.38:
                    col = ruby_sheen
                elif d_wave <= 0.10:
                    col = ruby_sheen if lit_bias >= -0.04 else ruby_light
                elif d_wave <= 0.18:
                    col = ruby_light if lit_bias >= -0.10 else ruby_mid
                elif lit_bias >= 0.16:
                    col = ruby_light
                elif lit_bias >= -0.04:
                    col = ruby_mid
                elif lit_bias >= -0.22:
                    col = ruby_dark
                else:
                    col = ruby_deep
                cv.set_px(x, y, col, "crimson")

        cv.apply_jappa_outline(FLASK_OUTLINES)
        frames_out.append(cv.rgba)
    return frames_out


def _composite_bento_tile_16(frame_rgba: np.ndarray, size: int = GIF_SIZE) -> Image.Image:
    """Composite one 16x16 frame via integer nearest-neighbor onto a White Bento card."""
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


def _save_horizontal_sheet(
    frames_rgba: Sequence[np.ndarray],
    out_path: Path,
    cell_size: int = 128,
) -> None:
    """Save a crisp 4-frame horizontal White Bento contact strip for visual QA."""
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
        h, w = int(fr.shape[0]), int(fr.shape[1])
        base = max(1, max(w, h))
        scale = max(1, (cell_size - 16) // base)
        spr_w, spr_h = w * scale, h * scale
        spr_img = Image.fromarray(fr, mode="RGBA").resize(
            (spr_w, spr_h), resample=Image.Resampling.NEAREST
        )
        ox = x0 + (cell_size - spr_w) // 2
        oy = y0 + (cell_size - spr_h) // 2
        sheet.paste(spr_img, (ox, oy), mask=spr_img.split()[3])
    sheet.save(out_path, format="PNG", optimize=True)


def export_crimson_vitality_flask_16(
    stage_dir: Union[str, Path] = DEFAULT_STAGE_DIR,
    dropin_dir: Optional[Union[str, Path]] = DEFAULT_DROPIN_DIR,
    frames: int = FRAME_COUNT,
    frametime: int = FRAMETIME_TICKS,
    gif_size: int = GIF_SIZE,
) -> Dict[str, Any]:
    """Generate all required outputs, run Judge QA assertions, and copy drop-in assets."""
    out_root = Path(stage_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    n_frames = max(4, int(frames))
    ft = max(1, int(frametime))

    frames_rgba = build_exotic_crimson_vitality_flask_16(n_frames=n_frames)
    strip_rgba = np.concatenate(frames_rgba, axis=0)
    strip_img = Image.fromarray(strip_rgba, mode="RGBA")

    png_path = out_root / f"{SPRITE_ID}.png"
    png_bytes = sfx._encode_lossless_png_bytes(strip_img)
    png_path.write_bytes(png_bytes)

    mcmeta_path = out_root / f"{SPRITE_ID}.png.mcmeta"
    mcmeta_doc = {"animation": {"frametime": ft, "interpolate": False}}
    mcmeta_path.write_text(json.dumps(mcmeta_doc, indent=2) + "\n", encoding="utf-8")

    gif_path = out_root / f"{SPRITE_ID}_preview.gif"
    gif_frames = [_composite_bento_tile_16(fr, size=int(gif_size)) for fr in frames_rgba]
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
    _save_horizontal_sheet(frames_rgba, sheet_path, cell_size=128)

    judge_report = omj.judge_2d_sprite_animation(png_path, mcmeta_path=mcmeta_path)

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

    copied_dropin: List[str] = []
    if dropin_dir is not None:
        drop_root = Path(dropin_dir)
        drop_root.mkdir(parents=True, exist_ok=True)
        for src in (png_path, mcmeta_path, gif_path):
            dst = drop_root / src.name
            shutil.copy2(src, dst)
            copied_dropin.append(str(dst))

    metrics_doc: Dict[str, Any] = {
        "sprite_id": SPRITE_ID,
        "display_name": DISPLAY_NAME,
        "design_theme": "Infirmary Apothecary Lyra ruby-red healing elixir flask with gold stopper and rising internal bubble sheen",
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
        "pure_black_pixels": pure_black_px,
        "min_silhouette_iou": round(float(min(ious)), 4),
        "locked_silhouette": bool(min(ious) == 1.0),
        "judge": judge_report,
    }
    metrics_path = out_root / f"{SPRITE_ID}_metrics.json"
    metrics_path.write_text(json.dumps(metrics_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    metrics_doc["metrics_path"] = str(metrics_path)
    return metrics_doc


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_exotic_icon16_exotic_crimson_vitality_flask_16",
        description="Generate 16x16 4-frame Vanilla-Jappa animated Crimson Vitality Flask icon.",
    )
    parser.add_argument("--out", default=str(DEFAULT_STAGE_DIR), help="Staging output directory.")
    parser.add_argument("--dropin", default=str(DEFAULT_DROPIN_DIR), help="Drop-in bundle icons_16 directory.")
    parser.add_argument("--frames", type=int, default=FRAME_COUNT, help="Animation frame count (default: 4).")
    parser.add_argument("--frametime", type=int, default=FRAMETIME_TICKS, help="mcmeta frametime ticks (default: 3).")
    parser.add_argument("--gif-size", type=int, default=GIF_SIZE, help="Preview GIF pixel size (default: 256).")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    doc = export_crimson_vitality_flask_16(
        stage_dir=args.out,
        dropin_dir=args.dropin,
        frames=args.frames,
        frametime=args.frametime,
        gif_size=args.gif_size,
    )
    j = doc["judge"]
    m = j["metrics"]

    assert float(j["score"]) >= 98.0, f"Judge score {j['score']} < 98.0"
    assert str(j["grade"]) == "S", f"Judge grade {j['grade']} != S"
    assert len(j["prescriptions"]) == 0, f"Expected 0 prescriptions, got {j['prescriptions']}"
    assert float(m["pure_black_outline_ratio"]) == 0.0, f"Pure black ratio {m['pure_black_outline_ratio']}"
    assert float(m["mean_silhouette_iou"]) == 1.0, f"IoU {m['mean_silhouette_iou']} != 1.0"
    assert float(m["interior_motion_ratio"]) >= 0.40, f"interior_motion_ratio {m['interior_motion_ratio']} < 0.40"

    print(json.dumps(doc, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
