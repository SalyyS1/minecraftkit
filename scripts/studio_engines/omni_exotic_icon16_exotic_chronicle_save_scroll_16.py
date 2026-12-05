#!/usr/bin/env python3
"""Generate 16x16 4-frame Vanilla-Jappa animated icon: exotic_chronicle_save_scroll_16.

Chronicle Profiles rolled parchment scroll bound with a golden Returned wax seal
and sweeping cyan arcane shimmer. Produces a 16x64 vertical strip, .png.mcmeta,
256x256 nearest-neighbor animated GIF, 4-frame horizontal contact sheet, and
judge metrics JSON, plus drop-in bundle copies.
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


SLUG = "exotic_chronicle_save_scroll_16"
DISPLAY_NAME = "Chronicle Save Scroll"

DEFAULT_OUT_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v110_exotic_icons16/exotic_chronicle_save_scroll_16"
)
DEFAULT_DROPIN_DIR = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/icons_16"
)

RGB = Tuple[int, int, int]

# Jappa dark hue-shifted outlines (zero pure #000000 black)
SCROLL_OUTLINES: Dict[str, RGB] = {
    "parchment": (64, 38, 24),
    "gold": (56, 30, 22),
    "cyan": (20, 44, 58),
}

# 16x16 silhouette grid (y=0..15, x=0..15).
# 1px outer margin reserved for 4-connected Jappa outline at y=1..14, x=1..14.
# T: top parchment roll, B: bottom parchment roll, K: gold spindle knobs,
# P: parchment body, G: gold binding band, S: golden Returned wax seal.
SCROLL_GRID: Tuple[str, ...] = (
    "................",
    "................",
    "...TTTTTTTTTT...",
    "..KTTTTTTTTTTK..",
    "....PPPPPPPP....",
    "....PPPPPPPP....",
    "....PPPPPPPP....",
    "....PPPSSPPP....",
    "....GGSSSSGG....",
    "....PPSSSSPP....",
    "....PPPSSPPP....",
    "....PPPPPPPP....",
    "..KBBBBBBBBBBK..",
    "...BBBBBBBBBB...",
    "................",
    "................",
)

# Chronicle ink coordinates on the parchment face (clean horizontal script lines)
CHRONICLE_RUNE_CELLS = frozenset(
    {
        (5, 5), (6, 5), (8, 5), (9, 5),
        (5, 6), (6, 6), (9, 6),
        (5, 11), (6, 11), (8, 11), (9, 11),
    }
)

WAX_SEAL_CORE_CELLS = frozenset(
    {
        (7, 8), (8, 8),
        (7, 9), (8, 9),
    }
)


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def _wrap_dist(a: float, b: float) -> float:
    d = abs(a - b) % 1.0
    return min(d, 1.0 - d)


def build_chronicle_save_scroll_16(n_frames: int = 4) -> List[np.ndarray]:
    """Render 4 locked-silhouette 16x16 frames of the Chronicle Save Scroll."""
    # Warm parchment Oklab ramp (L <= 0.84 so only active shimmer peaks enter specular)
    parch_deep: RGB = (146, 108, 64)
    parch_mid: RGB = (190, 152, 96)
    parch_lit: RGB = (222, 190, 132)
    parch_curl: RGB = (238, 214, 162)

    # Golden Returned wax seal & binding band Oklab ramp
    gold_deep: RGB = (122, 66, 22)
    gold_mid: RGB = (182, 116, 34)
    gold_lit: RGB = (228, 174, 54)
    gold_spec: RGB = (254, 232, 136)

    # Arcane cyan shimmer Oklab ramp
    ink_muted: RGB = (122, 128, 116)
    cyan_deep: RGB = (42, 134, 170)
    cyan_mid: RGB = (64, 186, 218)
    cyan_bright: RGB = (128, 226, 244)
    cyan_peak: RGB = (224, 250, 255)

    cells = sfx._iter_grid_cells(SCROLL_GRID)
    frames_out: List[np.ndarray] = []

    wave_centers = (0.14, 0.38, 0.62, 0.86)

    for f_idx in range(n_frames):
        cv = sfx.SpriteCanvas(16, 16)
        u_wave = wave_centers[f_idx % len(wave_centers)]

        for x, y, ch in cells:
            # Non-wrapping diagonal-vertical coordinate along the scroll [0.04 .. 0.96]
            u_coord = 0.04 + 0.92 * _clamp01(
                0.35 * ((x - 2.0) / 11.0) + 0.65 * ((y - 2.0) / 11.0)
            )
            d_wave = abs(u_coord - u_wave)

            if ch == "K":
                # Gold spindle knobs on top and bottom scroll ends
                if d_wave <= 0.14:
                    col = gold_spec
                elif x < 8:
                    col = gold_lit
                else:
                    col = gold_mid
                cv.set_px(x, y, col, "gold")

            elif ch in ("T", "B"):
                # Top & bottom rolled parchment cylinders
                is_upper_lip = (ch == "T" and y == 2) or (ch == "B" and y == 12)
                is_inner_roll = 4 <= x <= 11
                if d_wave <= 0.10 and is_inner_roll:
                    col = cyan_peak if is_upper_lip else cyan_bright
                    mat = "parchment"
                elif d_wave <= 0.18 and is_inner_roll:
                    col = cyan_bright if is_upper_lip else cyan_mid
                    mat = "parchment"
                else:
                    if is_upper_lip:
                        if x <= 6:
                            col = parch_curl
                        elif x <= 10:
                            col = parch_lit
                        else:
                            col = parch_mid
                    else:
                        if x <= 5:
                            col = parch_mid
                        else:
                            col = parch_deep
                    mat = "parchment"
                cv.set_px(x, y, col, mat)

            elif ch == "G":
                # Golden binding ribbon hugging the parchment waist
                if d_wave <= 0.14:
                    col = gold_spec
                elif d_wave <= 0.24 or x < 8:
                    col = gold_lit
                else:
                    col = gold_mid
                cv.set_px(x, y, col, "gold")

            elif ch == "S":
                # Golden Returned wax seal with pulsing cyan-gold Returned core gleam
                in_core = (x, y) in WAX_SEAL_CORE_CELLS
                if in_core:
                    if d_wave <= 0.14:
                        col = cyan_peak
                        mat = "cyan"
                    elif d_wave <= 0.24:
                        col = gold_spec
                        mat = "gold"
                    else:
                        col = gold_lit
                        mat = "gold"
                else:
                    if d_wave <= 0.11 and (x + y <= 16):
                        col = gold_spec
                    elif d_wave <= 0.22:
                        col = gold_lit
                    elif x <= 7 and y <= 8:
                        col = gold_lit
                    elif x >= 9 or y >= 10:
                        col = gold_deep
                    else:
                        col = gold_mid
                    mat = "gold"
                cv.set_px(x, y, col, mat)

            else:
                # Parchment sheet body with Chronicle runes + crisp cyan shimmer wave
                is_rune = (x, y) in CHRONICLE_RUNE_CELLS
                is_cast_shadow = y == 4
                is_edge_col = x in (4, 11)
                if d_wave <= 0.085 and not is_edge_col:
                    col = cyan_peak if is_rune else cyan_bright
                    mat = "cyan"
                elif d_wave <= 0.155:
                    col = cyan_bright if is_rune else cyan_mid
                    mat = "parchment" if is_edge_col else "cyan"
                elif d_wave <= 0.215 and is_rune:
                    col = cyan_mid
                    mat = "cyan"
                elif is_rune:
                    col = ink_muted
                    mat = "parchment"
                else:
                    if is_cast_shadow:
                        col = parch_deep if x >= 8 else parch_mid
                    elif x <= 5:
                        col = parch_curl if y in (5, 11) else parch_lit
                    elif x <= 8:
                        col = parch_lit if ((x + y) % 3 != 0) else parch_mid
                    elif x <= 10:
                        col = parch_mid
                    else:
                        col = parch_deep
                    mat = "parchment"
                cv.set_px(x, y, col, mat)

        cv.apply_jappa_outline(SCROLL_OUTLINES)
        frames_out.append(cv.rgba)

    return frames_out


def _save_horizontal_bento_sheet(
    frames_rgba: Sequence[np.ndarray],
    out_path: Path,
    cell_size: int = 128,
) -> None:
    """Save a 4-frame horizontal White Bento contact sheet at integer 6x nearest-neighbor scale."""
    n = len(frames_rgba)
    gap = 8
    pad = 12
    total_w = pad * 2 + n * cell_size + max(0, n - 1) * gap
    total_h = pad * 2 + cell_size
    sheet = Image.new("RGB", (total_w, total_h), (244, 244, 246))
    draw = ImageDraw.Draw(sheet)
    spr_sz = 96  # exact 6x integer scale of 16x16
    for idx, fr in enumerate(frames_rgba):
        x0 = pad + idx * (cell_size + gap)
        y0 = pad
        draw.rectangle(
            [x0, y0, x0 + cell_size - 1, y0 + cell_size - 1],
            fill=(255, 255, 255),
            outline=(216, 220, 226),
            width=1,
        )
        spr_img = Image.fromarray(fr, mode="RGBA").resize(
            (spr_sz, spr_sz), resample=Image.Resampling.NEAREST
        )
        ox = x0 + (cell_size - spr_sz) // 2
        oy = y0 + (cell_size - spr_sz) // 2
        sheet.paste(spr_img, (ox, oy), mask=spr_img.split()[3])
    sheet.save(out_path, format="PNG", optimize=True)


def generate_chronicle_save_scroll_16(
    out_dir: Union[str, Path] = DEFAULT_OUT_DIR,
    dropin_dir: Optional[Union[str, Path]] = DEFAULT_DROPIN_DIR,
    frames: int = 4,
    frametime: int = 3,
    gif_size: int = 256,
) -> Dict[str, Any]:
    """Generate strip, mcmeta, preview GIF, horizontal sheet, metrics JSON, and drop-in copies."""
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    n_frames = max(4, int(frames))
    ft = max(1, int(frametime))

    frames_rgba = build_chronicle_save_scroll_16(n_frames=n_frames)
    strip_rgba = np.concatenate(frames_rgba, axis=0)
    strip_img = Image.fromarray(strip_rgba, mode="RGBA")

    png_path = out_root / f"{SLUG}.png"
    png_bytes = sfx._encode_lossless_png_bytes(strip_img)
    png_path.write_bytes(png_bytes)

    mcmeta_path = out_root / f"{SLUG}.png.mcmeta"
    mcmeta_doc = {"animation": {"frametime": ft, "interpolate": False}}
    mcmeta_path.write_text(json.dumps(mcmeta_doc, indent=2) + "\n", encoding="utf-8")

    gif_path = out_root / f"{SLUG}_preview.gif"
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

    sheet_path = out_root / f"{SLUG}_sheet.png"
    _save_horizontal_bento_sheet(frames_rgba, sheet_path, cell_size=128)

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
        "slug": SLUG,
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
        "judge": judge_report,
    }
    metrics_path = out_root / f"{SLUG}_metrics.json"
    metrics_path.write_text(
        json.dumps(metrics_doc, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    metrics_doc["metrics_path"] = str(metrics_path)
    return metrics_doc


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=f"omni_exotic_icon16_{SLUG}",
        description="Generate 16x16 4-frame Vanilla-Jappa animated icon exotic_chronicle_save_scroll_16.",
    )
    parser.add_argument("--out", default=str(DEFAULT_OUT_DIR), help="Output sprite directory.")
    parser.add_argument("--dropin", default=str(DEFAULT_DROPIN_DIR), help="Drop-in icons_16 directory.")
    parser.add_argument("--frames", type=int, default=4, help="Animation frame count (default: 4).")
    parser.add_argument("--frametime", type=int, default=3, help="mcmeta frametime ticks (default: 3).")
    parser.add_argument("--gif-size", type=int, default=256, help="GIF preview size in pixels (default: 256).")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    doc = generate_chronicle_save_scroll_16(
        out_dir=args.out,
        dropin_dir=args.dropin,
        frames=args.frames,
        frametime=args.frametime,
        gif_size=args.gif_size,
    )
    j = doc["judge"]
    summary = {
        "slug": doc["slug"],
        "metrics_path": doc["metrics_path"],
        "score": j["score"],
        "grade": j["grade"],
        "subscores": j["subscores"],
        "metrics": j["metrics"],
        "prescriptions": j["prescriptions"],
        "dropin_paths": doc["dropin_paths"],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
