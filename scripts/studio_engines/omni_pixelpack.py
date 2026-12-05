#!/usr/bin/env python3
"""Procedural Minecraft pixel-art, ModelEngine v4 .bbmodel, and 1.21.4-26.3+ resource pack compiler."""

from __future__ import annotations

import argparse
import base64
from dataclasses import dataclass, field
import hashlib
import io
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple
import uuid
import zipfile
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import yaml

# ---------------------------------------------------------------------------
# Constants and Bayer Dithering Matrices
# ---------------------------------------------------------------------------

DETERMINISTIC_ZIP_TIME: Tuple[int, int, int, int, int, int] = (2025, 1, 1, 0, 0, 0)
NAMESPACE_RE = re.compile(r"^[a-z0-9_.-]+$")
RESOURCE_PATH_RE = re.compile(r"^[a-z0-9/._-]+$")
PACK_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
BASE_ITEM_RE = re.compile(r"^[a-z0-9_]+$")
HEX_COLOR_RE = re.compile(r"^#?[0-9a-fA-F]{6}$")
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def validate_namespace(namespace: str) -> str:
    if not isinstance(namespace, str) or not NAMESPACE_RE.match(namespace):
        raise ValueError(
            f"Invalid Minecraft namespace '{namespace}': expected ^[a-z0-9_.-]+$"
        )
    return namespace


def validate_pack_name(pack_name: Any, field_name: str = "pack.name") -> str:
    if not isinstance(pack_name, str):
        raise ValueError(
            f"Invalid {field_name} '{pack_name}': expected non-empty string matching ^[A-Za-z0-9._-]+$"
        )
    cleaned = pack_name.strip()
    if (
        not cleaned
        or "/" in cleaned
        or "\\" in cleaned
        or ".." in cleaned
        or cleaned in (".", "..")
        or not PACK_NAME_RE.match(cleaned)
    ):
        raise ValueError(
            f"Invalid {field_name} '{pack_name}': expected ^[A-Za-z0-9._-]+$ without '/', '\\\\', or '..'"
        )
    return cleaned


def validate_base_item(base_item: Any, item_id: str = "") -> str:
    ctx = f" on item '{item_id}'" if item_id else ""
    if not isinstance(base_item, str) or not BASE_ITEM_RE.match(base_item):
        raise ValueError(
            f"Invalid base_item '{base_item}'{ctx}: expected ^[a-z0-9_]+$"
        )
    return base_item


def _validate_int_range(value: Any, name: str, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Invalid {name} '{value}': expected integer in {lo}..{hi}")
    if value < lo or value > hi:
        raise ValueError(f"Invalid {name} {value}: must be in {lo}..{hi}")
    return value


def _check_zip_slip_member(member_name: str) -> Optional[str]:
    """Return a ZIP-SLIP error string if an archive member path is unsafe, else None."""
    if "\x00" in member_name:
        return f"ZIP-SLIP: archive member contains NUL byte: {member_name!r}"
    if member_name.startswith("/") or member_name.startswith("\\"):
        return f"ZIP-SLIP: archive member has absolute/leading separator path: '{member_name}'"
    if "\\" in member_name:
        return f"ZIP-SLIP: archive member contains backslash separator: '{member_name}'"
    segments = re.split(r"[/\\]", member_name)
    if ".." in segments:
        return f"ZIP-SLIP: archive member contains parent traversal ('..'): '{member_name}'"
    return None


def _scan_raw_zip_cd_filenames(zip_path: Path) -> List[bytes]:
    """Read raw untruncated Central Directory entry filenames (Python zipfile truncates at NUL)."""
    data = zip_path.read_bytes()
    eocd_pos = data.rfind(b"PK\x05\x06")
    if eocd_pos < 0 or eocd_pos + 22 > len(data):
        return []
    cd_size = int.from_bytes(data[eocd_pos + 12 : eocd_pos + 16], "little")
    cd_offset = int.from_bytes(data[eocd_pos + 16 : eocd_pos + 20], "little")
    pos = cd_offset
    end = min(len(data), cd_offset + cd_size)
    raw_names: List[bytes] = []
    while pos + 46 <= end and data[pos : pos + 4] == b"PK\x01\x02":
        fname_len = int.from_bytes(data[pos + 28 : pos + 30], "little")
        extra_len = int.from_bytes(data[pos + 30 : pos + 32], "little")
        comment_len = int.from_bytes(data[pos + 32 : pos + 34], "little")
        if pos + 46 + fname_len > end:
            break
        raw_names.append(data[pos + 46 : pos + 46 + fname_len])
        pos += 46 + fname_len + extra_len + comment_len
    return raw_names


@dataclass(frozen=True)
class PngCompressionStats:
    mode: str                 # "P_EXACT_LOSSLESS" | "P_FASTOCTREE" | "RGBA_OPT9"
    unique_rgba: int
    raw_bytes: int
    compressed_bytes: int
    bit_depth: int
    trns_len: int


def _extract_png_trns_len(png_bytes: bytes) -> int:
    """Scan PNG chunks and return the byte length of the tRNS chunk (0 if absent)."""
    pos = 8
    total = len(png_bytes)
    while pos + 12 <= total:
        chunk_len = int.from_bytes(png_bytes[pos : pos + 4], "big")
        chunk_type = png_bytes[pos + 4 : pos + 8]
        if chunk_type == b"tRNS":
            return chunk_len
        if chunk_type == b"IEND":
            break
        pos += 12 + chunk_len
    return 0


def compress_png_rgba(
    img: Image.Image,
    max_colors: int = 256,
    allow_lossy_quantize: bool = True,
    zero_transparent_rgb: bool = False,
) -> Tuple[bytes, PngCompressionStats]:
    """Compress RGBA image via exact lossless P-mode indexing (+ tRNS) with smallest-wins guard."""
    max_colors = _validate_int_range(max_colors, "max_colors", 2, 256)
    rgba_img = img.convert("RGBA")
    arr = np.array(rgba_img, dtype=np.uint8)
    if zero_transparent_rgb:
        arr = arr.copy()
        arr[arr[:, :, 3] == 0, :3] = 0
        rgba_img = Image.fromarray(arr, mode="RGBA")

    h, w, _ = arr.shape
    flat = arr.reshape(-1, 4)
    packed = (
        (flat[:, 0].astype(np.uint32) << 24)
        | (flat[:, 1].astype(np.uint32) << 16)
        | (flat[:, 2].astype(np.uint32) << 8)
        | flat[:, 3].astype(np.uint32)
    )
    unique_packed, inverse = np.unique(packed, return_inverse=True)
    n_unique = int(len(unique_packed))

    buf_rgba = io.BytesIO()
    rgba_img.save(buf_rgba, format="PNG", optimize=True, compress_level=9)
    cand_rgba = buf_rgba.getvalue()

    cand_p: Optional[bytes] = None
    cand_mode = "RGBA_OPT9"
    trns_len = 0

    if 0 < n_unique <= max_colors:
        r = ((unique_packed >> 24) & 0xFF).astype(np.uint8)
        g = ((unique_packed >> 16) & 0xFF).astype(np.uint8)
        b = ((unique_packed >> 8) & 0xFF).astype(np.uint8)
        a = (unique_packed & 0xFF).astype(np.uint8)

        # Canonical (alpha, r, g, b) order keeps bytes deterministic and minimizes tRNS length.
        order = np.lexsort((b, g, r, a))
        inv_remap = np.empty(n_unique, dtype=np.uint8)
        inv_remap[order] = np.arange(n_unique, dtype=np.uint8)
        indices = inv_remap[inverse].reshape((h, w))

        p_img = Image.fromarray(indices, mode="P")
        pal_flat: List[int] = []
        for idx in order:
            pal_flat.extend((int(r[idx]), int(g[idx]), int(b[idx])))
        p_img.putpalette(pal_flat)

        a_sorted = a[order]
        non_opaque = np.where(a_sorted < 255)[0]
        buf_p = io.BytesIO()
        if len(non_opaque) > 0:
            trns_len = int(non_opaque[-1]) + 1
            trns_bytes = bytes(int(x) for x in a_sorted[:trns_len])
            p_img.save(
                buf_p,
                format="PNG",
                optimize=True,
                compress_level=9,
                transparency=trns_bytes,
            )
        else:
            p_img.save(buf_p, format="PNG", optimize=True, compress_level=9)
        cand_p = buf_p.getvalue()
        cand_mode = "P_EXACT_LOSSLESS"

    elif n_unique > max_colors and allow_lossy_quantize:
        q_img = rgba_img.quantize(
            colors=max_colors,
            method=Image.Quantize.FASTOCTREE,
            dither=Image.Dither.NONE,
        )
        buf_q = io.BytesIO()
        q_img.save(buf_q, format="PNG", optimize=True, compress_level=9)
        cand_p = buf_q.getvalue()
        cand_mode = "P_FASTOCTREE"
        trns_len = _extract_png_trns_len(cand_p)

    if cand_p is not None and len(cand_p) <= len(cand_rgba):
        chosen = cand_p
        mode_used = cand_mode
    else:
        chosen = cand_rgba
        mode_used = "RGBA_OPT9"
        trns_len = 0

    bit_depth = int(chosen[24]) if len(chosen) > 24 else 8
    return chosen, PngCompressionStats(
        mode=mode_used,
        unique_rgba=n_unique,
        raw_bytes=len(cand_rgba),
        compressed_bytes=len(chosen),
        bit_depth=bit_depth,
        trns_len=trns_len,
    )


def encode_compressed_png_bytes(
    img: Image.Image,
    max_colors: int = 256,
    allow_lossy_quantize: bool = False,
) -> bytes:
    """Encode an image into lossless indexed 8-bit PNG bytes (or optimized RGBA if >256 colors)."""
    data, _ = compress_png_rgba(
        img,
        max_colors=max_colors,
        allow_lossy_quantize=allow_lossy_quantize,
    )
    return data


def save_compressed_png(
    img: Image.Image,
    path: Path,
    max_colors: int = 256,
    allow_lossy_quantize: bool = False,
) -> PngCompressionStats:
    """Write a lossless compressed PNG to disk and return compression telemetry."""
    data, stats = compress_png_rgba(
        img,
        max_colors=max_colors,
        allow_lossy_quantize=allow_lossy_quantize,
    )
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    return stats

BAYER_2X2: np.ndarray = np.array(
    [
        [0.0 / 4.0, 2.0 / 4.0],
        [3.0 / 4.0, 1.0 / 4.0],
    ],
    dtype=np.float64,
)

BAYER_4X4: np.ndarray = np.array(
    [
        [0.0 / 16.0, 8.0 / 16.0, 2.0 / 16.0, 10.0 / 16.0],
        [12.0 / 16.0, 4.0 / 16.0, 14.0 / 16.0, 6.0 / 16.0],
        [3.0 / 16.0, 11.0 / 16.0, 1.0 / 16.0, 9.0 / 16.0],
        [15.0 / 16.0, 7.0 / 16.0, 13.0 / 16.0, 5.0 / 16.0],
    ],
    dtype=np.float64,
)

BAYER_8X8: np.ndarray = np.array(
    [
        [0, 32, 8, 40, 2, 34, 10, 42],
        [48, 16, 56, 24, 50, 18, 58, 26],
        [12, 44, 4, 36, 14, 46, 6, 38],
        [60, 28, 52, 20, 62, 30, 54, 22],
        [3, 35, 11, 43, 1, 33, 9, 41],
        [51, 19, 59, 27, 49, 17, 57, 25],
        [15, 47, 7, 39, 13, 45, 5, 37],
        [63, 31, 55, 23, 61, 29, 53, 21],
    ],
    dtype=np.float64,
) / 64.0


# ---------------------------------------------------------------------------
# 1. Oklab / Oklch Perceptual Color Engine (Bjorn Ottosson 2021 Exact Matrices)
# ---------------------------------------------------------------------------


def clamp(val: float, lo: float, hi: float) -> float:
    return lo if val < lo else (hi if val > hi else val)


def ang_diff(src_deg: float, dst_deg: float) -> float:
    return ((dst_deg - src_deg + 180.0) % 360.0) - 180.0


def srgb_to_linear(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb(c: float) -> float:
    c = clamp(c, 0.0, 1.0)
    if c <= 0.0031308:
        return 12.92 * c
    return 1.055 * (c ** (1.0 / 2.4)) - 0.055


def linear_srgb_to_oklab(r: float, g: float, b: float) -> Tuple[float, float, float]:
    l_cone = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m_cone = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s_cone = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_root = math.copysign(abs(l_cone) ** (1.0 / 3.0), l_cone)
    m_root = math.copysign(abs(m_cone) ** (1.0 / 3.0), m_cone)
    s_root = math.copysign(abs(s_cone) ** (1.0 / 3.0), s_cone)

    L = 0.2104542553 * l_root + 0.7936177850 * m_root - 0.0040720468 * s_root
    a = 1.9779984951 * l_root - 2.4285922050 * m_root + 0.4505937099 * s_root
    b_val = 0.0259040371 * l_root + 0.7827717662 * m_root - 0.8086757660 * s_root
    return (L, a, b_val)


def oklab_to_linear_srgb(L: float, a: float, b_val: float) -> Tuple[float, float, float]:
    l_root = L + 0.3963377774 * a + 0.2158037573 * b_val
    m_root = L - 0.1055613458 * a - 0.0638541728 * b_val
    s_root = L - 0.0894841775 * a - 1.2914855480 * b_val

    l_cone = l_root * l_root * l_root
    m_cone = m_root * m_root * m_root
    s_cone = s_root * s_root * s_root

    r = 4.0767416621 * l_cone - 3.3077115913 * m_cone + 0.2309699292 * s_cone
    g = -1.2684380046 * l_cone + 2.6097574011 * m_cone - 0.3413193965 * s_cone
    b = -0.0041960863 * l_cone - 0.7034186147 * m_cone + 1.7076147010 * s_cone
    return (r, g, b)


def oklab_to_oklch(L: float, a: float, b_val: float) -> Tuple[float, float, float]:
    C = math.hypot(a, b_val)
    h = math.degrees(math.atan2(b_val, a)) % 360.0
    return (L, C, h)


def oklch_to_oklab(L: float, C: float, h_deg: float) -> Tuple[float, float, float]:
    rad = math.radians(h_deg)
    return (L, C * math.cos(rad), C * math.sin(rad))


def in_srgb_gamut(r: float, g: float, b: float, eps: float = 1e-6) -> bool:
    return (-eps <= r <= 1.0 + eps) and (-eps <= g <= 1.0 + eps) and (-eps <= b <= 1.0 + eps)


def clip_oklch_to_srgb(L: float, C: float, h_deg: float) -> Tuple[int, int, int]:
    """Preserve Oklch lightness and hue exactly while bisecting chroma into sRGB gamut."""
    L = clamp(L, 0.0, 1.0)
    lo = 0.0
    hi = max(0.0, C)
    rgb = oklab_to_linear_srgb(*oklch_to_oklab(L, hi, h_deg))
    if not in_srgb_gamut(*rgb):
        for _ in range(18):
            mid = 0.5 * (lo + hi)
            if in_srgb_gamut(*oklab_to_linear_srgb(*oklch_to_oklab(L, mid, h_deg))):
                lo = mid
            else:
                hi = mid
        rgb = oklab_to_linear_srgb(*oklch_to_oklab(L, lo, h_deg))
    return (
        int(round(linear_to_srgb(rgb[0]) * 255.0)),
        int(round(linear_to_srgb(rgb[1]) * 255.0)),
        int(round(linear_to_srgb(rgb[2]) * 255.0)),
    )


def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    if not isinstance(hex_color, str) or not HEX_COLOR_RE.match(hex_color.strip()):
        raise ValueError(f"Expected 6-digit hex color (e.g. #E8A628), got '{hex_color}'")
    cleaned = hex_color.strip().lstrip("#")
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def rgb_to_oklch(rgb: Tuple[int, int, int]) -> Tuple[float, float, float]:
    lin = (srgb_to_linear(rgb[0] / 255.0), srgb_to_linear(rgb[1] / 255.0), srgb_to_linear(rgb[2] / 255.0))
    return oklab_to_oklch(*linear_srgb_to_oklab(*lin))


@dataclass(frozen=True)
class ThemeSpec:
    name: str
    display_name: str
    primary_hex: str
    accent_hex: str
    gem_hex: str
    grip_hex: str
    primary_metallic: bool = True
    accent_metallic: bool = True


THEME_PRESETS: Dict[str, ThemeSpec] = {
    "volcanic_obsidian": ThemeSpec(
        name="volcanic_obsidian",
        display_name="Volcanic Obsidian",
        primary_hex="#474159",
        accent_hex="#D49535",
        gem_hex="#FF5A1F",
        grip_hex="#543326",
        primary_metallic=True,
        accent_metallic=True,
    ),
    "celestial_diamond": ThemeSpec(
        name="celestial_diamond",
        display_name="Celestial Diamond",
        primary_hex="#46D6E8",
        accent_hex="#AEBDDD",
        gem_hex="#FFE875",
        grip_hex="#333C66",
        primary_metallic=True,
        accent_metallic=True,
    ),
    "emerald_warden": ThemeSpec(
        name="emerald_warden",
        display_name="Emerald Warden",
        primary_hex="#2AC270",
        accent_hex="#C49540",
        gem_hex="#A4FF63",
        grip_hex="#5A3F2B",
        primary_metallic=False,
        accent_metallic=True,
    ),
    "solar_gold": ThemeSpec(
        name="solar_gold",
        display_name="Solar Gold",
        primary_hex="#EBA926",
        accent_hex="#D9572B",
        gem_hex="#FFF3A1",
        grip_hex="#632B24",
        primary_metallic=True,
        accent_metallic=True,
    ),
    "amethyst_void": ThemeSpec(
        name="amethyst_void",
        display_name="Amethyst Void",
        primary_hex="#A14FE3",
        accent_hex="#685A85",
        gem_hex="#FF75F5",
        grip_hex="#312747",
        primary_metallic=False,
        accent_metallic=True,
    ),
    "frost_steel": ThemeSpec(
        name="frost_steel",
        display_name="Frost Steel",
        primary_hex="#6FA8D6",
        accent_hex="#C8DFEE",
        gem_hex="#7DF5FF",
        grip_hex="#2B4259",
        primary_metallic=True,
        accent_metallic=True,
    ),
}


CORPUS_PRIORS_V4: Dict[str, Any] = {
    "schema_version": "4.0",
    "corpus_summary": {
        "packs": 2917,
        "models_3d_total": 225748,
        "bbmodels": 12845,
        "mc_json_3d": 212903,
        "sprites_2d_total": 184355,
        "sprites_2d_clean_rpg": 81168,
    },
    "sprites_2d_clean_rpg": {
        "sample_count": 81168,
        "L_p05": {"p10": 0.1398, "p25": 0.2049, "p50": 0.2716, "p75": 0.3536, "p90": 0.4383},
        "L_p25": {"p10": 0.1981, "p25": 0.2716, "p50": 0.3496, "p75": 0.4622, "p90": 0.5666},
        "L_p50": {"p10": 0.2989, "p25": 0.3771, "p50": 0.4856, "p75": 0.5965, "p90": 0.6922},
        "L_p75": {"p10": 0.4316, "p25": 0.5359, "p50": 0.6427, "p75": 0.7422, "p90": 0.8173},
        "L_p95": {"p10": 0.6301, "p25": 0.7195, "p50": 0.8241, "p75": 0.8953, "p90": 0.9672},
        "dL": {"p10": 0.3448, "p25": 0.4099, "p50": 0.5120, "p75": 0.6279, "p90": 0.7285},
        "C_p50": {"p10": 0.0080, "p25": 0.0331, "p50": 0.0715, "p75": 0.1187, "p90": 0.1542},
        "C_p90": {"p10": 0.0453, "p25": 0.0897, "p50": 0.1398, "p75": 0.1752, "p90": 0.2126},
        "dC": {"p10": 0.0311, "p25": 0.0638, "p50": 0.1112, "p75": 0.1548, "p90": 0.1934},
        "abs_dh_deg": {"p10": 0.0, "p25": 6.422, "p50": 29.350, "p75": 69.819, "p90": 125.940},
        "micro_grain_std": {"p10": 0.0557, "p25": 0.0764, "p50": 0.1081, "p75": 0.1479, "p90": 0.1943},
        "specular_ratio": {"p10": 0.0, "p25": 0.0, "p50": 0.0185, "p75": 0.0879, "p90": 0.1604},
        "max_specular_cluster_px": {"p10": 0.0, "p25": 0.0, "p50": 2.0, "p75": 6.0, "p90": 10.0},
        "unique_colors": {"p10": 5.0, "p25": 7.0, "p50": 11.0, "p75": 16.0, "p90": 28.0},
        "outline_L_mean": {"p10": 0.2168, "p25": 0.2908, "p50": 0.4336, "p75": 0.5683, "p90": 0.6837},
    },
    "bbmodel_textures": {
        "sample_count": 12835,
        "L_p05": {"p10": 0.1911, "p25": 0.2760, "p50": 0.3559, "p75": 0.4967, "p90": 0.6351},
        "L_p50": {"p10": 0.3281, "p25": 0.4448, "p50": 0.5817, "p75": 0.7335, "p90": 0.8528},
        "L_p95": {"p10": 0.5601, "p25": 0.7062, "p50": 0.8602, "p75": 0.9526, "p90": 0.9881},
        "dL": {"p10": 0.1520, "p25": 0.2735, "p50": 0.4173, "p75": 0.5504, "p90": 0.6562},
        "abs_dh_deg": {"p10": 0.747, "p25": 9.771, "p50": 29.913, "p75": 61.904, "p90": 115.531},
        "specular_ratio": {"p10": 0.0, "p25": 0.0012, "p50": 0.0894, "p75": 0.3038, "p90": 0.5246},
        "max_specular_cluster_px": {"p10": 0.0, "p25": 1.0, "p50": 26.0, "p75": 224.0, "p90": 852.0},
        "mean_face_dL": {"p10": 0.0716, "p25": 0.1083, "p50": 0.1600, "p75": 0.2455, "p90": 0.3583},
        "uv_fill_pct": {"p10": 10.147, "p25": 19.570, "p50": 33.276, "p75": 51.071, "p90": 73.714},
        "unique_colors": {"p10": 5.0, "p25": 8.0, "p50": 16.0, "p75": 31.0, "p90": 81.6},
    },
    "bbmodel_geometry": {
        "sample_count": 12845,
        "visible_cube_count": {"p25": 6.0, "p50": 16.0, "p75": 44.0, "p90": 93.0},
        "interpenetrating_pairs": {"p10": 0.0, "p25": 2.0, "p50": 15.0, "p75": 66.0, "p90": 189.0},
        "coplanar_zfight_pairs": {"p10": 0.0, "p25": 0.0, "p50": 2.0, "p75": 8.0, "p90": 36.0},
        "zero_zfight_rate": 0.4039,
        "zero_overlap_rate": 0.1833,
        "uses_inflate_rate": 0.1450,
    },
}


class OklabPaletteEngine:
    """Jappa-style Oklab/Oklch hue-shifted ramp generator, sel-out shader, and Bayer quantizer."""

    COOL_SHADOW_HUE: float = 268.0
    WARM_HIGHLIGHT_HUE: float = 96.0

    def sample_ramp_color(
        self,
        base_oklch: Tuple[float, float, float],
        t: float,
        cool_shift: float = 28.0,
        warm_shift: float = 24.0,
        metallic: bool = False,
        emissive: bool = False,
    ) -> Tuple[int, int, int]:
        L0, C0, h0 = base_oklch
        t = clamp(t, -1.0, 1.0)

        if emissive:
            L = clamp(L0 + 0.24 * t - 0.02 * (t * t), 0.30, 0.98)
            if t < 0.0:
                C = C0 * (1.0 + 0.14 * (-t) - 0.18 * (t * t))
                h = (h0 + (-t) * clamp(ang_diff(h0, self.COOL_SHADOW_HUE) * 0.30, -22.0, 22.0)) % 360.0
            else:
                C = C0 * (1.0 - 0.36 * (t ** 1.4))
                h = (h0 + t * clamp(ang_diff(h0, self.WARM_HIGHLIGHT_HUE) * 0.45, -28.0, 28.0)) % 360.0
            return clip_oklch_to_srgb(L, C, h)

        if metallic:
            L = clamp(L0 + 0.36 * t - 0.03 * (t * t), 0.15, 0.96)
            if t < 0.0:
                C = max(C0 * (1.0 + 0.16 * (-t) - 0.28 * (t * t)), 0.028 * (-t))
                h = (h0 + (-t) * clamp(ang_diff(h0, 260.0) * 0.42, -cool_shift, cool_shift)) % 360.0
            else:
                C = C0 * (1.0 - 0.52 * (t ** 1.30))
                h = (h0 + t * clamp(ang_diff(h0, self.WARM_HIGHLIGHT_HUE) * 0.38, -warm_shift, warm_shift)) % 360.0
            return clip_oklch_to_srgb(L, C, h)

        L = clamp(L0 + 0.33 * t - 0.04 * (t * t), 0.16, 0.95)
        if t < 0.0:
            C = C0 * (1.0 + 0.18 * (-t) - 0.30 * (t * t))
            h = (h0 + (-t) * clamp(ang_diff(h0, self.COOL_SHADOW_HUE) * 0.42, -cool_shift, cool_shift)) % 360.0
        else:
            C = C0 * (1.0 - 0.44 * (t ** 1.35))
            h = (h0 + t * clamp(ang_diff(h0, self.WARM_HIGHLIGHT_HUE) * 0.38, -warm_shift, warm_shift)) % 360.0
        return clip_oklch_to_srgb(L, C, h)

    def build_ramp(
        self,
        base_hex: str,
        stops: int = 5,
        cool_shift: float = 28.0,
        warm_shift: float = 24.0,
        metallic: bool = False,
        emissive: bool = False,
    ) -> List[Tuple[int, int, int]]:
        if stops < 2:
            raise ValueError("Ramp stops must be >= 2")
        base_oklch = rgb_to_oklch(hex_to_rgb(base_hex))
        result: List[Tuple[int, int, int]] = []
        for idx in range(stops):
            t = -1.0 + (2.0 * idx) / float(stops - 1)
            result.append(
                self.sample_ramp_color(
                    base_oklch,
                    t,
                    cool_shift=cool_shift,
                    warm_shift=warm_shift,
                    metallic=metallic,
                    emissive=emissive,
                )
            )
        return result

    def build_theme_ramps(
        self,
        theme_name: str,
        stops: int = 5,
        theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
    ) -> Dict[str, List[Tuple[int, int, int]]]:
        registry = theme_registry if theme_registry is not None else THEME_PRESETS
        if theme_name not in registry:
            valid = ", ".join(sorted(registry.keys()))
            raise KeyError(f"Unknown theme '{theme_name}'. Available: {valid}")
        spec = registry[theme_name]
        return {
            "primary": self.build_ramp(spec.primary_hex, stops=stops, metallic=spec.primary_metallic),
            "accent": self.build_ramp(spec.accent_hex, stops=stops, metallic=spec.accent_metallic),
            "gem": self.build_ramp(spec.gem_hex, stops=stops, emissive=True),
            "grip": self.build_ramp(spec.grip_hex, stops=stops, metallic=False),
        }

    def build_rpg_material_ramps(
        self,
        theme_name: str,
        theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
    ) -> Dict[str, List[Tuple[int, int, int]]]:
        """Build corpus-calibrated multi-material RPG ramps (primary 6, grip 4, accent 4, gem 3)."""
        registry = theme_registry if theme_registry is not None else THEME_PRESETS
        if theme_name not in registry:
            valid = ", ".join(sorted(registry.keys()))
            raise KeyError(f"Unknown theme '{theme_name}'. Available: {valid}")
        spec = registry[theme_name]

        # 1. Primary blade/armor ramp (6 stops): grounded cool shadow -> solid midtone -> crisp highlight -> isolated glint
        pL, pC, ph = rgb_to_oklch(hex_to_rgb(spec.primary_hex))
        l_bias = clamp((pL - 0.56) * 0.10, -0.035, 0.020)
        prim_L = [0.27, 0.40, 0.53, 0.66, 0.79, 0.88]
        prim_C_base = clamp(pC * 0.78, 0.055, 0.125) if spec.primary_metallic else clamp(pC * 0.86, 0.065, 0.138)
        prim_C_scale = [0.68, 0.90, 1.00, 0.92, 0.70, 0.36]
        prim_h_shift = [
            clamp(ang_diff(ph, 265.0) * 0.48, -30.0, 30.0),
            clamp(ang_diff(ph, 265.0) * 0.28, -18.0, 18.0),
            0.0,
            clamp(ang_diff(ph, 92.0) * 0.18, -12.0, 12.0),
            clamp(ang_diff(ph, 92.0) * 0.32, -22.0, 22.0),
            clamp(ang_diff(ph, 92.0) * 0.44, -28.0, 28.0),
        ]
        primary_ramp = [
            clip_oklch_to_srgb(
                clamp(prim_L[i] + (l_bias if i < 5 else 0.0), 0.19, 0.89),
                prim_C_base * prim_C_scale[i],
                (ph + prim_h_shift[i]) % 360.0,
            )
            for i in range(6)
        ]

        # 2. Handle / shaft / leather grip (4 stops): aged mahogany wood or dark slate leather
        _, _, gh = rgb_to_oklch(hex_to_rgb(spec.grip_hex))
        is_cold_grip = 190.0 <= gh <= 325.0
        if is_cold_grip:
            target_h = (gh + clamp(ang_diff(gh, 290.0) * 0.35, -18.0, 18.0)) % 360.0
            grip_L = [0.25, 0.37, 0.50, 0.63]
            grip_C = [0.028, 0.042, 0.052, 0.056]
        else:
            target_h = (gh + clamp(ang_diff(gh, 44.0) * 0.45, -20.0, 20.0)) % 360.0
            grip_L = [0.24, 0.37, 0.50, 0.64]
            grip_C = [0.048, 0.072, 0.088, 0.095]
        grip_h_off = [-14.0, -6.0, 2.0, 10.0]
        grip_ramp = [
            clip_oklch_to_srgb(grip_L[i], grip_C[i], (target_h + grip_h_off[i]) % 360.0)
            for i in range(4)
        ]

        # 3. Forged guard / trim / pommel (4 stops): contrasting antique bronze/gold or forged iron
        _, aC, ah = rgb_to_oklch(hex_to_rgb(spec.accent_hex))
        if abs(ang_diff(ph, ah)) < 26.0:
            ah = 74.0 if (ph > 130.0 or ph < 30.0) else 252.0
        acc_L = [0.28, 0.45, 0.64, 0.80]
        acc_C_base = clamp(aC * 0.84, 0.042, 0.132)
        acc_C_scale = [0.70, 0.96, 1.00, 0.72]
        acc_h_shift = [
            clamp(ang_diff(ah, 265.0) * 0.36, -24.0, 24.0),
            clamp(ang_diff(ah, 265.0) * 0.16, -12.0, 12.0),
            clamp(ang_diff(ah, 92.0) * 0.12, -10.0, 10.0),
            clamp(ang_diff(ah, 92.0) * 0.28, -20.0, 20.0),
        ]
        accent_ramp = [
            clip_oklch_to_srgb(acc_L[i], acc_C_base * acc_C_scale[i], (ah + acc_h_shift[i]) % 360.0)
            for i in range(4)
        ]

        # 4. Focal gem / rune core (3 stops): vivid high-chroma jewel strictly on J/j/k
        _, jC, jh = rgb_to_oklch(hex_to_rgb(spec.gem_hex))
        gem_L = [0.36, 0.60, 0.83]
        gem_C_base = clamp(max(jC, 0.14), 0.13, 0.24)
        gem_C = [gem_C_base * 0.88, gem_C_base * 1.04, gem_C_base * 0.68]
        gem_h = [
            (jh + clamp(ang_diff(jh, 268.0) * 0.25, -18.0, 18.0)) % 360.0,
            jh,
            (jh + clamp(ang_diff(jh, 95.0) * 0.32, -22.0, 22.0)) % 360.0,
        ]
        gem_ramp = [clip_oklch_to_srgb(gem_L[i], gem_C[i], gem_h[i]) for i in range(3)]

        # 5. Deep contact AO shade (L ~ 0.19) for material seams
        ao_col = clip_oklch_to_srgb(
            0.19,
            0.022,
            (ph + clamp(ang_diff(ph, 265.0) * 0.50, -32.0, 32.0)) % 360.0,
        )

        return {
            "primary": primary_ramp,
            "grip": grip_ramp,
            "accent": accent_ramp,
            "gem": gem_ramp,
            "contact_ao": [ao_col],
        }

    def build_voxel_ramp_8(
        self,
        base_hex: str,
        metallic: bool = False,
        emissive: bool = False,
        dark_anchor: float = 0.0,
        min_L: float = 0.18,
        max_L: float = 0.88,
        surface_mode: str = "standard",
    ) -> List[Tuple[int, int, int]]:
        """Build an 8-stop Oklab ramp for 3D .bbmodel textures."""
        L0, C0, h0 = rgb_to_oklch(hex_to_rgb(base_hex))
        mode = surface_mode or "standard"

        if mode == "standard":
            if emissive:
                l_stops = [0.28, 0.38, 0.49, 0.59, 0.69, 0.77, 0.83, min(0.89, max_L)]
                c_base = clamp(max(C0, 0.13), 0.12, 0.24)
                c_scales = [0.80, 0.94, 1.04, 1.08, 1.00, 0.86, 0.68, 0.45]
            else:
                base_stops = [0.20, 0.29, 0.39, 0.49, 0.59, 0.69, 0.79, min(0.88, max_L)]
                auto_bias = clamp((L0 - 0.56) * 0.10, -0.035, 0.020) + dark_anchor
                l_stops = [
                    clamp(lv + (auto_bias if idx < 7 else min(0.0, auto_bias)), min_L, max_L)
                    for idx, lv in enumerate(base_stops)
                ]
                c_base = clamp(C0 * (0.86 if metallic else 0.92), 0.032, 0.155)
                c_scales = [0.65, 0.82, 0.96, 1.02, 0.98, 0.86, 0.68, 0.38]

            result: List[Tuple[int, int, int]] = []
            for idx in range(8):
                t = -1.0 + (2.0 * idx) / 7.0
                if t < 0.0:
                    dh = (-t) * clamp(ang_diff(h0, 265.0) * 0.46, -32.0, 32.0)
                else:
                    dh = t * clamp(ang_diff(h0, 92.0) * 0.38, -26.0, 26.0)
                h = (h0 + dh) % 360.0
                result.append(clip_oklch_to_srgb(l_stops[idx], c_base * c_scales[idx], h))
            return result

        # Albedo-preserving material ramps anchored to true source lightness and chroma.
        if mode in ("snow_fur", "feather_white", "ivory_light"):
            hi_stops = [0.64, 0.71, 0.77, 0.83, 0.88, 0.92, 0.96, 0.985]
            ref_L = 0.96 if mode in ("snow_fur", "feather_white") else 0.90
            shift = clamp((L0 - ref_L) * 0.50, -0.09, 0.025) + dark_anchor * 0.5
            lo_cap = 0.56 if mode == "ivory_light" else 0.62
            hi_cap = max(max_L, 0.985)
            l_stops = [clamp(lv + shift, lo_cap, hi_cap) for lv in hi_stops]
            c_base = clamp(C0, 0.004, 0.035)
            c_scales = [0.90, 0.95, 1.00, 1.00, 0.92, 0.78, 0.58, 0.35]
            shadow_hue = 240.0 if mode == "feather_white" else (275.0 if mode == "snow_fur" else 258.0)
            hi_hue = 232.0 if mode == "feather_white" else 88.0
            result = []
            for idx in range(8):
                t = -1.0 + (2.0 * idx) / 7.0
                if t < 0.0:
                    # Delicate cool-mist or soft-blush shadow tint at tiny chroma.
                    c_eff = clamp(max(c_base * c_scales[idx], 0.014 * (-t)), 0.006, 0.024)
                    if C0 < 0.012:
                        h = shadow_hue
                    else:
                        h = (h0 + (-t) * clamp(ang_diff(h0, shadow_hue) * 0.55, -36.0, 36.0)) % 360.0
                else:
                    c_eff = clamp(c_base * c_scales[idx], 0.003, 0.030)
                    if C0 < 0.008:
                        h = hi_hue
                    else:
                        h = (h0 + t * clamp(ang_diff(h0, hi_hue) * 0.30, -18.0, 18.0)) % 360.0
                result.append(clip_oklch_to_srgb(l_stops[idx], c_eff, h))
            return result

        if mode in ("warm_fur", "organic_skin", "cloth_vibrant"):
            offsets = [-0.25, -0.18, -0.11, -0.05, 0.01, 0.07, 0.13, 0.19]
            anchor = clamp(L0 + dark_anchor * 0.5, 0.24, 0.86)
            eff_max = max(max_L, 0.96)
            l_stops = [clamp(anchor + off, 0.13, eff_max) for off in offsets]
            c_base = clamp(C0 * 0.96, 0.015, 0.22)
            c_scales = [0.76, 0.88, 0.96, 1.02, 1.02, 0.94, 0.80, 0.58]
            shadow_hue, hi_hue, s_max, h_max = 272.0, 84.0, 24.0, 18.0
        elif mode == "wood_organic":
            offsets = [-0.24, -0.17, -0.10, -0.04, 0.02, 0.08, 0.14, 0.20]
            anchor = clamp(L0 + dark_anchor * 0.5, 0.26, 0.78)
            l_stops = [clamp(anchor + off, 0.14, max(max_L, 0.90)) for off in offsets]
            c_base = clamp(C0 * 0.94, 0.020, 0.16)
            c_scales = [0.72, 0.86, 0.96, 1.02, 0.98, 0.88, 0.74, 0.52]
            shadow_hue, hi_hue, s_max, h_max = 260.0, 82.0, 22.0, 18.0
        elif mode == "foliage_organic":
            offsets = [-0.24, -0.17, -0.10, -0.04, 0.02, 0.08, 0.14, 0.21]
            anchor = clamp(L0 + dark_anchor * 0.5, 0.28, 0.80)
            l_stops = [clamp(anchor + off, 0.16, max(max_L, 0.92)) for off in offsets]
            c_base = clamp(C0 * 0.98, 0.028, 0.20)
            c_scales = [0.76, 0.88, 0.98, 1.04, 1.02, 0.92, 0.78, 0.55]
            shadow_hue, hi_hue, s_max, h_max = 220.0, 114.0, 26.0, 20.0
        elif mode == "crystal_translucent":
            offsets = [-0.25, -0.17, -0.09, -0.02, 0.05, 0.11, 0.17, 0.23]
            anchor = clamp(max(L0, 0.58) + dark_anchor * 0.4, 0.44, 0.84)
            l_stops = [clamp(anchor + off, 0.22, max(max_L, 0.97)) for off in offsets]
            c_base = clamp(C0 * 0.98, 0.035, 0.22)
            c_scales = [0.84, 0.95, 1.02, 1.04, 0.96, 0.80, 0.60, 0.34]
            shadow_hue, hi_hue, s_max, h_max = 260.0, 195.0, 24.0, 16.0
        elif mode == "metal_bright":
            offsets = [-0.29, -0.21, -0.12, -0.04, 0.03, 0.10, 0.16, 0.22]
            anchor = clamp(L0 + dark_anchor * 0.4, 0.46, 0.84)
            l_stops = [clamp(anchor + off, 0.20, max(max_L, 0.96)) for off in offsets]
            c_base = clamp(C0 * 0.95, 0.010, 0.19)
            c_scales = [0.74, 0.88, 1.00, 1.06, 1.00, 0.86, 0.64, 0.36]
            shadow_hue, hi_hue, s_max, h_max = 268.0, 92.0, 26.0, 18.0
        elif mode == "metal_dark":
            offsets = [-0.19, -0.13, -0.07, -0.01, 0.06, 0.14, 0.22, 0.31]
            anchor = clamp(L0 + dark_anchor * 0.5, 0.20, 0.56)
            l_stops = [clamp(anchor + off, 0.11, max(max_L, 0.86)) for off in offsets]
            c_base = clamp(C0 * 0.90, 0.008, 0.13)
            c_scales = [0.68, 0.82, 0.94, 1.00, 0.96, 0.84, 0.68, 0.42]
            shadow_hue, hi_hue, s_max, h_max = 264.0, 224.0, 24.0, 18.0
        elif mode == "emissive_vivid" or emissive:
            offsets = [-0.24, -0.16, -0.08, -0.01, 0.06, 0.12, 0.18, 0.23]
            anchor = clamp(max(L0, 0.64), 0.54, 0.82)
            l_stops = [clamp(anchor + off, 0.30, max(max_L, 0.97)) for off in offsets]
            c_base = clamp(max(C0, 0.14), 0.12, 0.25)
            c_scales = [0.82, 0.94, 1.04, 1.08, 1.00, 0.86, 0.66, 0.40]
            shadow_hue, hi_hue, s_max, h_max = 272.0, 96.0, 22.0, 18.0
        else:
            # stone_mineral and fallback calibrated non-standard modes
            offsets = [-0.24, -0.17, -0.10, -0.04, 0.02, 0.08, 0.14, 0.20]
            anchor = clamp(L0 + dark_anchor * 0.5, 0.22, 0.78)
            l_stops = [clamp(anchor + off, 0.13, max(max_L, 0.90)) for off in offsets]
            c_base = clamp(C0 * 0.90, 0.008, 0.12)
            c_scales = [0.68, 0.82, 0.94, 1.00, 0.96, 0.84, 0.68, 0.44]
            shadow_hue, hi_hue, s_max, h_max = 262.0, 90.0, 24.0, 18.0

        result = []
        for idx in range(8):
            t = -1.0 + (2.0 * idx) / 7.0
            if t < 0.0:
                dh = (-t) * clamp(ang_diff(h0, shadow_hue) * 0.42, -s_max, s_max)
            else:
                dh = t * clamp(ang_diff(h0, hi_hue) * 0.34, -h_max, h_max)
            h = (h0 + dh) % 360.0
            result.append(clip_oklch_to_srgb(l_stops[idx], c_base * c_scales[idx], h))
        return result

    def compute_selout_color(
        self,
        interior_rgb: Tuple[int, int, int],
        light_dot: float,
    ) -> Tuple[int, int, int]:
        L_in, C_in, h_in = rgb_to_oklch(interior_rgb)
        if light_dot < 0.0:
            # Grounded deep dark exterior outline on bottom/right silhouette edges
            L_out = clamp(0.16 + 0.05 * clamp(L_in, 0.0, 1.0), 0.16, 0.21)
            C_out = clamp(C_in * 0.26, 0.010, 0.030)
            h_out = (h_in + clamp(ang_diff(h_in, self.COOL_SHADOW_HUE) * 0.45, -28.0, 28.0)) % 360.0
        elif light_dot < 0.45:
            L_out = clamp(0.21 + 0.06 * clamp(L_in, 0.0, 1.0), 0.21, 0.27)
            C_out = clamp(C_in * 0.50, 0.020, 0.052)
            h_out = (h_in + clamp(ang_diff(h_in, self.COOL_SHADOW_HUE) * 0.34, -22.0, 22.0)) % 360.0
        else:
            # Hue-shifted dark contour on top/left lit silhouette edges
            L_out = clamp(0.26 + 0.08 * clamp(L_in, 0.0, 1.0), 0.26, 0.34)
            C_out = clamp(C_in * 0.66, 0.030, 0.072)
            h_out = (h_in + clamp(ang_diff(h_in, self.COOL_SHADOW_HUE) * 0.24, -18.0, 18.0)) % 360.0
        return clip_oklch_to_srgb(L_out, C_out, h_out)

    def apply_selout(
        self,
        rgba: np.ndarray,
        light_vec: Tuple[float, float] = (-0.70710678, -0.70710678),
        prune_corners: bool = True,
    ) -> np.ndarray:
        """Apply directional 1px selective outlining around opaque pixels."""
        h, w, _ = rgba.shape
        out = rgba.copy()
        opaque = rgba[:, :, 3] > 128
        outline_mask = np.zeros((h, w), dtype=bool)
        outline_colors = np.zeros((h, w, 3), dtype=np.uint8)

        cardinal = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        all_eight = [
            (-1, 0), (1, 0), (0, -1), (0, 1),
            (-1, -1), (1, -1), (-1, 1), (1, 1),
        ]
        # Unpruned mode uses 8-connected box outline; pruned mode starts 4-connected
        # (removing outer diagonal corner doubles) and then prunes L-junction doubles.
        neighbor_offsets = cardinal if prune_corners else all_eight

        for y in range(h):
            for x in range(w):
                if opaque[y, x]:
                    continue
                nx_sum = 0.0
                ny_sum = 0.0
                best_luma = -1.0
                best_rgb: Tuple[int, int, int] = (32, 32, 42)
                neighbors = 0
                for dx, dy in neighbor_offsets:
                    ix, iy = x + dx, y + dy
                    if 0 <= ix < w and 0 <= iy < h and opaque[iy, ix]:
                        neighbors += 1
                        nx_sum += float(-dx)
                        ny_sum += float(-dy)
                        pix = (int(rgba[iy, ix, 0]), int(rgba[iy, ix, 1]), int(rgba[iy, ix, 2]))
                        luma = 0.2126 * pix[0] + 0.7152 * pix[1] + 0.0722 * pix[2]
                        if luma > best_luma:
                            best_luma = luma
                            best_rgb = pix
                if neighbors == 0:
                    continue
                mag = math.hypot(nx_sum, ny_sum)
                if mag > 1e-6:
                    nx_sum /= mag
                    ny_sum /= mag
                light_dot = nx_sum * light_vec[0] + ny_sum * light_vec[1]
                col = self.compute_selout_color(best_rgb, light_dot)
                outline_mask[y, x] = True
                outline_colors[y, x] = col

        if prune_corners:
            # Prune redundant L-junction corner doubles in-place so adjacent corners
            # are never both stripped and concave interior elbows (card_opaque >= 2) stay sealed.
            for y in range(h):
                for x in range(w):
                    if not outline_mask[y, x]:
                        continue
                    card_opaque = 0
                    op_x, op_y = -1, -1
                    for dx, dy in cardinal:
                        ix, iy = x + dx, y + dy
                        if 0 <= ix < w and 0 <= iy < h and opaque[iy, ix]:
                            card_opaque += 1
                            op_x, op_y = ix, iy
                    if card_opaque != 1:
                        continue
                    is_l_double = False
                    for hx in (-1, 1):
                        nx = x + hx
                        if not (0 <= nx < w and outline_mask[y, nx]):
                            continue
                        for vy in (-1, 1):
                            ny = y + vy
                            if 0 <= ny < h and outline_mask[ny, x]:
                                is_l_double = True
                                break
                        if is_l_double:
                            break
                    if not is_l_double:
                        continue
                    # Ensure the adjacent opaque pixel retains support from other neighbors.
                    support = 0
                    for dx, dy in cardinal:
                        sx, sy = op_x + dx, op_y + dy
                        if (sx, sy) == (x, y):
                            continue
                        if 0 <= sx < w and 0 <= sy < h and (opaque[sy, sx] or outline_mask[sy, sx]):
                            support += 1
                    if support >= 2:
                        outline_mask[y, x] = False

        for y in range(h):
            for x in range(w):
                if outline_mask[y, x]:
                    out[y, x, 0] = outline_colors[y, x, 0]
                    out[y, x, 1] = outline_colors[y, x, 1]
                    out[y, x, 2] = outline_colors[y, x, 2]
                    out[y, x, 3] = 255
        return out

    def quantize_bayer_oklab(
        self,
        rgba: np.ndarray,
        palette_rgb: Sequence[Tuple[int, int, int]],
        matrix_size: int = 4,
        strength: float = 0.06,
    ) -> np.ndarray:
        """Ordered Bayer dithering + nearest-neighbor quantization in Oklab space."""
        if matrix_size == 2:
            bayer = BAYER_2X2
        elif matrix_size == 4:
            bayer = BAYER_4X4
        elif matrix_size == 8:
            bayer = BAYER_8X8
        else:
            raise ValueError("Bayer matrix_size must be 2, 4, or 8")

        pal_arr = np.array(palette_rgb, dtype=np.uint8)
        pal_lab = np.array(
            [
                linear_srgb_to_oklab(
                    srgb_to_linear(c[0] / 255.0),
                    srgb_to_linear(c[1] / 255.0),
                    srgb_to_linear(c[2] / 255.0),
                )
                for c in palette_rgb
            ],
            dtype=np.float64,
        )

        h, w, _ = rgba.shape
        out = rgba.copy()
        mask_mod = matrix_size - 1
        for y in range(h):
            for x in range(w):
                if rgba[y, x, 3] <= 128:
                    continue
                L, a, b_val = linear_srgb_to_oklab(
                    srgb_to_linear(int(rgba[y, x, 0]) / 255.0),
                    srgb_to_linear(int(rgba[y, x, 1]) / 255.0),
                    srgb_to_linear(int(rgba[y, x, 2]) / 255.0),
                )
                d = (float(bayer[y & mask_mod, x & mask_mod]) - 0.5) * strength
                L_d = L + d
                diff = pal_lab - np.array([L_d, a, b_val], dtype=np.float64)
                idx = int(np.argmin(np.sum(diff * diff, axis=1)))
                out[y, x, 0] = pal_arr[idx, 0]
                out[y, x, 1] = pal_arr[idx, 1]
                out[y, x, 2] = pal_arr[idx, 2]
        return out


def _load_omni_corpus_module() -> Any:
    """Lazy-load sibling omni_corpus module for Oklab texture and 3D OBB SAT audits."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import omni_corpus as oc  # type: ignore[import-not-found]
    return oc


def _range_score(val: float, ideal_lo: float, ideal_hi: float, hard_lo: float, hard_hi: float) -> float:
    """Score a scalar metric on 0..100 with 100 inside [ideal_lo, ideal_hi] and linear decay outside."""
    if ideal_lo <= val <= ideal_hi:
        return 100.0
    if val < ideal_lo:
        if val <= hard_lo or ideal_lo <= hard_lo:
            return 0.0
        return 100.0 * (val - hard_lo) / (ideal_lo - hard_lo)
    if val >= hard_hi or hard_hi <= ideal_hi:
        return 0.0
    return 100.0 * (hard_hi - val) / (hard_hi - ideal_hi)


def score_sprite_realism(
    source: Union[Image.Image, np.ndarray, bytes, bytearray, Path, str],
) -> Dict[str, Any]:
    """Score a 2D pixel-art sprite (0..100) against CORPUS_PRIORS_V4 clean RPG distributions."""
    oc = _load_omni_corpus_module()
    metrics = oc.analyze_texture_image(source)
    if metrics.get("opaque_px", 0) <= 0:
        return {
            "overall_score": 0.0,
            "grade": "D",
            "subscores": {
                "tonal_balance": 0.0,
                "anti_plastic_specular": 0.0,
                "micro_grain": 0.0,
                "outline_grounding": 0.0,
                "color_discipline": 0.0,
            },
            "metrics": metrics,
            "priors_version": CORPUS_PRIORS_V4["schema_version"],
        }

    l_p05 = float(metrics["L_p05"])
    l_p50 = float(metrics["L_p50"])
    l_p95 = float(metrics["L_p95"])
    dL = float(metrics["dL"])
    spec_ratio = float(metrics["specular_ratio"])
    max_spec_px = int(metrics["max_specular_cluster_px"])
    micro_grain = float(metrics["micro_grain_std"])
    abs_dh = float(metrics["abs_dh_deg"])
    uniq_col = int(metrics["unique_colors"])
    dC = float(metrics["dC"])
    out_L = metrics.get("outline_L_mean")
    out_style = metrics.get("outline_style")

    # 1. Tonal balance calibrated to sprites_2d_clean_rpg (L_p05~0.27, L_p50~0.49, L_p95~0.82, dL~0.51)
    s_l05 = _range_score(l_p05, 0.16, 0.34, 0.04, 0.56)
    s_l50 = _range_score(l_p50, 0.36, 0.60, 0.16, 0.84)
    s_l95 = _range_score(l_p95, 0.70, 0.88, 0.45, 0.99)
    s_dl = _range_score(dL, 0.42, 0.68, 0.18, 0.90)
    tonal_balance = 0.25 * s_l05 + 0.30 * s_l50 + 0.20 * s_l95 + 0.25 * s_dl

    # 2. Anti-plastic specular control (specular_ratio <= 0.08, max cluster <= 6 px)
    s_spec_ratio = _range_score(spec_ratio, 0.0, 0.06, -0.01, 0.26)
    s_spec_cluster = _range_score(float(max_spec_px), 0.0, 6.0, -1.0, 24.0)
    anti_plastic_specular = 0.55 * s_spec_ratio + 0.45 * s_spec_cluster

    # 3. Micro-grain & hue-shift richness (micro_grain_std 0.09..0.22, abs_dh_deg >= 18 deg)
    s_grain = _range_score(micro_grain, 0.09, 0.22, 0.02, 0.36)
    s_hue = _range_score(abs_dh, 18.0, 110.0, 0.0, 180.0)
    micro_grain_score = 0.70 * s_grain + 0.30 * s_hue

    # 4. Grounded hybrid RPG outline (outline_L_mean 0.16..0.38, non-washed style)
    if out_L is None:
        outline_grounding = 80.0
    else:
        s_out_l = _range_score(float(out_L), 0.16, 0.38, 0.05, 0.65)
        style_bonus = {
            "hybrid_rpg": 100.0,
            "colored_selout": 96.0,
            "dark_black": 88.0,
            "bright_or_none": 40.0,
        }.get(str(out_style), 65.0)
        outline_grounding = 0.65 * s_out_l + 0.35 * style_bonus

    # 5. Palette discipline & multi-material chroma richness
    s_colors = _range_score(float(uniq_col), 10.0, 24.0, 3.0, 56.0)
    s_chroma = _range_score(dC, 0.05, 0.22, 0.005, 0.34)
    color_discipline = 0.60 * s_colors + 0.40 * s_chroma

    overall = (
        0.25 * tonal_balance
        + 0.25 * anti_plastic_specular
        + 0.20 * micro_grain_score
        + 0.15 * outline_grounding
        + 0.15 * color_discipline
    )
    if overall >= 90.0:
        grade = "S"
    elif overall >= 80.0:
        grade = "A"
    elif overall >= 70.0:
        grade = "B"
    elif overall >= 55.0:
        grade = "C"
    else:
        grade = "D"

    return {
        "overall_score": round(overall, 2),
        "grade": grade,
        "subscores": {
            "tonal_balance": round(tonal_balance, 2),
            "anti_plastic_specular": round(anti_plastic_specular, 2),
            "micro_grain": round(micro_grain_score, 2),
            "outline_grounding": round(outline_grounding, 2),
            "color_discipline": round(color_discipline, 2),
        },
        "metrics": metrics,
        "priors_version": CORPUS_PRIORS_V4["schema_version"],
    }


# ---------------------------------------------------------------------------
# 2. Procedural Minecraft Pixel-Art Sprite Synthesizer (16x16 & 32x32)
# ---------------------------------------------------------------------------

# Semantic template codes (16x16 grids with 1px outer margin reserved for sel-out):
#   . = transparent
#   P/p = pommel bright / dark (accent)
#   G/g = grip bright / dark (grip)
#   T/C/c/D = accent trim highlight / bright / base / dark
#   S/E/B/F = primary specular / bright edge / base / fuller shadow
#   J/j/k = gem core highlight / mid / deep facet

def _mix_seed(seed: int, salt: int) -> int:
    x = ((int(seed) & 0xFFFFFFFF) + (salt * 0x9E3779B9)) & 0xFFFFFFFF
    x = ((x ^ (x >> 16)) * 0x85EBCA6B) & 0xFFFFFFFF
    x = ((x ^ (x >> 13)) * 0xC2B2AE35) & 0xFFFFFFFF
    return (x ^ (x >> 16)) & 0xFFFFFFFF


@dataclass(frozen=True)
class SilhouetteParams:
    primary_style: int      # 0..3
    secondary_style: int    # 0..3
    accent_style: int       # 0..3


SILHOUETTE_NAMED_OVERRIDES: Dict[str, Tuple[str, int]] = {
    # Sword
    "winged_swept": ("primary_style", 0),
    "straight_cruciform": ("primary_style", 1),
    "crescent_horns": ("primary_style", 2),
    "flanged_shield_guard": ("primary_style", 3),
    "broad_claymore": ("secondary_style", 0),
    "serrated_sawtooth": ("secondary_style", 1),
    "rapier_taper": ("secondary_style", 2),
    "flamberge_breaker": ("secondary_style", 3),
    "diamond_gem": ("accent_style", 0),
    "crescent_claw": ("accent_style", 1),
    "hollow_ring": ("accent_style", 2),
    "spiked_teardrop": ("accent_style", 3),
    # Pickaxe
    "curved_twin_tine": ("primary_style", 0),
    "war_pick_hammer": ("primary_style", 1),
    "crystal_bearded": ("primary_style", 2),
    "double_hooked_claw": ("primary_style", 3),
    "diamond_socket": ("secondary_style", 0),
    "crowned_collar": ("secondary_style", 1),
    "spiked_crest": ("secondary_style", 2),
    "rune_ring": ("secondary_style", 3),
    # Axe
    "bearded_battleaxe": ("primary_style", 0),
    "double_bitted_labrys": ("primary_style", 1),
    "halberd_cleaver": ("primary_style", 2),
    "crescent_executioner": ("primary_style", 3),
    # Wand / Staff
    "crescent_moon": ("primary_style", 0),
    "twin_fork_prongs": ("primary_style", 1),
    "halo_ring_cage": ("primary_style", 2),
    "winged_scepter": ("primary_style", 3),
    "round_sphere": ("secondary_style", 0),
    "tall_diamond_crystal": ("secondary_style", 1),
    "star_octagram": ("secondary_style", 2),
    "twin_orbiting_shards": ("secondary_style", 3),
    # Shield
    "heater_pointed": ("primary_style", 0),
    "kite_tall": ("primary_style", 1),
    "round_buckler": ("primary_style", 2),
    "tower_notched": ("primary_style", 3),
}

SILHOUETTE_OVERRIDE_KEYS: Dict[str, str] = {
    "primary_style": "primary_style",
    "guard_style": "primary_style",
    "head_style": "primary_style",
    "cradle_style": "primary_style",
    "crystal_cut": "primary_style",
    "bow_style": "primary_style",
    "frame_style": "primary_style",
    "pauldron_style": "primary_style",
    "horn_style": "primary_style",
    "secondary_style": "secondary_style",
    "blade_profile": "secondary_style",
    "hub_style": "secondary_style",
    "orb_cut": "secondary_style",
    "teeth_pattern": "secondary_style",
    "crest_style": "secondary_style",
    "torso_style": "secondary_style",
    "accent_style": "accent_style",
    "pommel_shape": "accent_style",
    "mount_style": "accent_style",
    "rim_style": "accent_style",
    "shaft_style": "accent_style",
}


def derive_silhouette_params(
    archetype: str,
    seed: int,
    overrides: Optional[Mapping[str, Any]] = None,
) -> SilhouetteParams:
    """Deterministically map seed + optional named overrides into silhouette style axes (0..3)."""
    s = int(seed)
    if 0 <= s <= 3:
        p0 = s % 4
        p1 = s % 4
        p2 = s % 4
    else:
        p0 = _mix_seed(s, 1) % 4
        p1 = _mix_seed(s, 2) % 4
        p2 = _mix_seed(s, 3) % 4

    vals = {"primary_style": p0, "secondary_style": p1, "accent_style": p2}
    if overrides:
        for k, raw_v in overrides.items():
            target_field = SILHOUETTE_OVERRIDE_KEYS.get(str(k).lower().strip())
            if isinstance(raw_v, int) and not isinstance(raw_v, bool):
                if target_field is not None:
                    vals[target_field] = int(raw_v) % 4
            elif isinstance(raw_v, str):
                named = SILHOUETTE_NAMED_OVERRIDES.get(raw_v.lower().strip())
                if named is not None:
                    vals[named[0]] = named[1]
                elif target_field is not None and raw_v.isdigit():
                    vals[target_field] = int(raw_v) % 4
    return SilhouetteParams(vals["primary_style"], vals["secondary_style"], vals["accent_style"])


SPRITE_TEMPLATES_16: Dict[str, List[List[str]]] = {
    "sword": [
        # Variant 0: Broad Volcanic Claymore (clean fuller, winged guard, gem socket)
        [
            "................",
            "............SE..",
            "...........SEB..",
            "..........SEBF..",
            ".........SEBF...",
            "........SEBF....",
            ".......SEBF.....",
            "....T.SEBF......",
            "....CSEBF.......",
            ".....CJB........",
            "....gCCCT.......",
            "...gG..c........",
            "..PG............",
            "..pJ............",
            "................",
            "................",
        ],
        # Variant 1: Serrated Cruciform Greatsword (heavy straight guard + sawtooth edge)
        [
            "................",
            ".............S..",
            "...........SSE..",
            "..........SEBF..",
            ".........SEB.F..",
            "........SEBF....",
            ".......SEB.F....",
            "..TT..SEBF......",
            "...CCSEBF.......",
            "....CCJB........",
            "....gCCCc.......",
            "...gG..CCC......",
            "..PG.....cT.....",
            "..pJ............",
            "................",
            "................",
        ],
        # Variant 2: Needle Rapier with Swept Crescent Guard and Basket Hilt
        [
            "................",
            ".............S..",
            "............SE..",
            "...........SE...",
            "..........SE....",
            ".........SE.....",
            "......T.SE......",
            ".....C.SE.......",
            ".....CSE........",
            "......CJB.......",
            ".....gC.CT......",
            "....gG...C......",
            "..PPGg..c.......",
            "..p.pCc.........",
            "................",
            "................",
        ],
        # Variant 3: Flamberge Wave-Blade with Flanged Kite Guard and Spiked Pommel
        [
            "................",
            "...........SS...",
            "..........SEEB..",
            "..........SEBF..",
            ".........SEBF...",
            "........SEEF....",
            ".......SEBF.....",
            ".....TTSEB......",
            "....TCCJEB......",
            "....CCJCC.......",
            "....gCCC........",
            "...gG.C.........",
            "..PG............",
            ".Pp.............",
            ".p..............",
            "................",
        ],
    ],
    "pickaxe": [
        # Variant 0: Balanced Symmetric Mining Pickaxe with Central Gem Hub
        [
            "................",
            "................",
            ".....EESS.......",
            "....EBBBEET.....",
            "...B.....BCT....",
            ".........CJCC...",
            "........CCFBE...",
            ".......Ggc..BE..",
            "......gGg...BE..",
            ".....Ggg....FB..",
            "....gGg.....FB..",
            "...Ggg......B...",
            "..Pgg......F....",
            "..Pp............",
            "................",
            "................",
        ],
        # Variant 1: War-Pick Hammer (blunt heavy square hammer poll + piercing spike)
        [
            "................",
            "....TTT.........",
            "...TEEEESS......",
            "...EEBBBEET.....",
            "...EEBB..BCT....",
            "....FF...CJCC...",
            "........CCFBE...",
            ".......Ggc..BE..",
            "......gGg....BE.",
            ".....Ggg.....FB.",
            "....gGg.......F.",
            "...Ggg..........",
            "..Pgg...........",
            ".Pp.............",
            "................",
            "................",
        ],
        # Variant 2: Crystal Bearded Pickaxe with Crowned Hub Crest
        [
            "................",
            "..........TT....",
            ".....EESS.TC....",
            "...EEEBBEECT....",
            "..EB....BBJCC...",
            "..B......CJCCB..",
            "........CCF.BE..",
            ".......Ggc..BEE.",
            "......gGg...BFE.",
            ".....Ggg....BF..",
            "....gGg....BBF..",
            "...Ggg.....BF...",
            "..Pgg......F....",
            "..PPp...........",
            "................",
            "................",
        ],
        # Variant 3: Double-Hooked Grappling Pick with Wide Flared Pommel
        [
            "................",
            ".....SSS........",
            "...SSEEEES......",
            "..EB....BEET....",
            "..BF.....BCT....",
            "...B.....CJCC...",
            "........CCFBE...",
            ".......Ggc..BE..",
            "......gGg...BE..",
            ".....Ggg....FB..",
            "....gGg....BF...",
            "...Ggg....BB....",
            "..PGg.....F.....",
            ".PPpP...........",
            "................",
            "................",
        ],
    ],
    "axe": [
        # Variant 0: Bearded Battleaxe (broad curved front blade + rear spike)
        [
            "................",
            ".......SSS......",
            "......SEEEB.....",
            ".....SEBBBFTT...",
            ".....SEBBBCJCT..",
            "......EBBBCCT...",
            ".......FFGgc....",
            "........gGg.....",
            ".......Ggg......",
            "......gGg.......",
            ".....Ggg........",
            "....gGg.........",
            "...PGg..........",
            "..Pp............",
            "................",
            "................",
        ],
        # Variant 1: Double-Bitted Labrys Greataxe (twin symmetric curved blades)
        [
            "................",
            ".......SS.......",
            "......SEEB......",
            ".....SEBBBT.....",
            ".....EBBBCJCC...",
            "......FBBCCEEB..",
            "........GgcBBBF.",
            ".......gGg.BBBF.",
            "......Ggg...EFF.",
            ".....gGg....FF..",
            "....Ggg.........",
            "...gGg..........",
            "..PGg...........",
            "..Pp............",
            "................",
            "................",
        ],
        # Variant 2: Halberd Cleaver with Top Spear Pike
        [
            "................",
            "............S...",
            "...........SE...",
            "......SS..SEB...",
            ".....SEEEBCCT...",
            "....SEBBBCJC....",
            "....SEBBBCCT....",
            "....EBBBBg......",
            ".....FFFgG......",
            ".......gG.......",
            "......gG........",
            ".....gG.........",
            "...PGg..........",
            "..Pp............",
            "................",
            "................",
        ],
        # Variant 3: Executioner Crescent Axe with Hooked Lower Beard
        [
            "................",
            ".....SSSS.......",
            "....SEEEEB......",
            "...SEBBBBFCT....",
            "...SEBB..CJCT...",
            "...EBB....CCT...",
            "...EF...gGc.....",
            "....F..gGg......",
            "......Ggg.......",
            ".....gGg........",
            "....Ggg.........",
            "...gGg..........",
            "..PGg...........",
            ".PPp............",
            "................",
            "................",
        ],
    ],
    "wand": [
        # Variant 0: Arcane Orb Wand (cradled floating glowing crystal sphere)
        [
            "................",
            "..........SJ....",
            ".........SJJj...",
            "........SJJjk...",
            ".......T.jjk.T..",
            ".......C..j..C..",
            "........CCTCc...",
            ".......gC.......",
            "......gG........",
            ".....TC.........",
            "....gG..........",
            "...gG...........",
            "..PG............",
            "..pP............",
            "................",
            "................",
        ],
        # Variant 1: Trident Fork Scepter with Banner Tassel
        [
            "................",
            "........T..SJ...",
            "........C.SJJj..",
            "........C.Jjjk..",
            "........C..jk.T.",
            "........CC..CCC.",
            "........TCCCc...",
            ".......gTC.C....",
            "......gG...c....",
            ".....TC....c....",
            "....gG..........",
            "...gG...........",
            "..PG............",
            "..pJ............",
            "................",
            "................",
        ],
        # Variant 2: Closed Halo Ring Cage Staff with Star Core
        [
            "................",
            ".........TTTT...",
            "........T.SJ.T..",
            ".......T.SJJj.C.",
            ".......C.Jjjk.C.",
            ".......C..jk..C.",
            "........CCTCc...",
            ".......gC.......",
            "......gG........",
            ".....TC.........",
            "....gG..........",
            "...gG...........",
            "..PG............",
            ".Pp.............",
            "................",
            "................",
        ],
        # Variant 3: Winged Scepter with Tall Diamond Spire and Crystal Butt
        [
            "................",
            "...........S....",
            "..........SJJ...",
            ".....TT..SJJj...",
            "....TEEC.Jjjk...",
            ".....BBCC.jk.TT.",
            "........CCCcEFT.",
            ".......gTC..BF..",
            "......gG........",
            ".....TC.........",
            "....gG..........",
            "...gG...........",
            "..PG............",
            ".SJ.............",
            ".j..............",
            "................",
        ],
    ],
    "gem": [
        # Variant 0: Faceted Relic Crystal Shard (classic RPG diamond cut + gold prongs)
        [
            "................",
            ".......S........",
            "......SJJ.......",
            ".....SJJJj......",
            "....SJJJjjk.....",
            "...SJJJjjjkk....",
            "...JJJjjjjkk....",
            "...CjjjjjkkC....",
            "....Tjjjkkc.....",
            "....CTjjkCC.....",
            ".....Cjjkc......",
            "......Ckc.......",
            ".......C........",
            "................",
            "................",
            "................",
        ],
        # Variant 1: Asymmetric Twin-Spur Crystal Cluster
        [
            "................",
            ".......SJ.......",
            "......SJJj......",
            "......JJjk......",
            "...S..JJjk..j...",
            "..SJ..JJjk.jk...",
            "..JJJ.jjjkjjk...",
            "..Jjjjjjjkkjk...",
            "...jjjjjkkkk....",
            "....CjjjkkkC....",
            ".....Cjjkkc.....",
            "......Ckkc......",
            ".......CC.......",
            "................",
            "................",
            "................",
        ],
        # Variant 2: Wide Emerald-Cut Hexagonal Tablet Crystal
        [
            "................",
            "................",
            "....SSSSJJJJ....",
            "...SJJJJjjjjk...",
            "..SJJJSSSSjjkk..",
            "..JJJSJJjjjkkk..",
            "..JJJjjjjjjkkk..",
            "..CjjjjjjjkkkC..",
            "..CTjjjjjkkkCC..",
            "...CTjjjkkkCC...",
            "....Cjjkkkcc....",
            ".....CCCCCC.....",
            "................",
            "................",
            "................",
            "................",
        ],
        # Variant 3: Tri-Spire Crown Crystal Cluster
        [
            "................",
            ".......SJ.......",
            "...S..SJJj..J...",
            "..SJ..SJJj..jk..",
            "..JJ..JJjk..jk..",
            "..JJj.JJjk.jjk..",
            "..JJjjjjjkjjkk..",
            "...jjjjjjjkkk...",
            "...CTjjjjkkCC...",
            "....TTjjkkCC....",
            ".....Cjjkkc.....",
            "......Ckkc......",
            ".......CC.......",
            "................",
            "................",
            "................",
        ],
    ],
    "key": [
        # Variant 0: Ornate Mythic Crate Key (primary gold bow + separated warded teeth)
        [
            "................",
            "............SE..",
            "...........SEB..",
            "..........SEBF..",
            ".........SEB.BF.",
            "........SEB...F.",
            ".......SEB.E....",
            "......SEB..BF...",
            "....TSEB........",
            "...SEJEB........",
            "..SEJjjBF.......",
            "..EBjkBF........",
            "...EBBF.........",
            "....FF..........",
            "................",
            "................",
        ],
        # Variant 1: Hollow Circular Ring Bow Key with Triple Comb Teeth
        [
            "................",
            "............SE..",
            "...........SEB..",
            "..........SEBF..",
            ".........SEB.E..",
            "........SEB..BF.",
            ".......SEB.E....",
            "......TCB..F.E..",
            "....TTCB.....F..",
            "...SE..EB.......",
            "..SE....BF......",
            "..EB....BF......",
            "..EBB..BBF......",
            "...EBBBBF.......",
            "....FFFF........",
            "................",
        ],
        # Variant 2: Trefoil Clover Bow Key with Double-Sided Ward
        [
            "................",
            "...........SE...",
            ".........SSEB...",
            "........E.SEBF..",
            ".........SEB.BF.",
            "........SEB..BF.",
            ".......SEB......",
            "....TTSEB.......",
            "...SE.EB........",
            "..SEJ.JBF.......",
            ".SEJjj.BF.......",
            "..EBjjBBF.......",
            "..EBjBBF........",
            "...EBBF.........",
            "................",
            "................",
        ],
        # Variant 3: Winged Crown Bow Key with Stepped L-Bit
        [
            "................",
            "............SE..",
            "...........SEB..",
            "..........SEBF..",
            ".........SEB.BF.",
            "........SEB..BF.",
            ".......SEB..BBF.",
            "......TCB.......",
            "..TT.TTCB.......",
            ".TSEJJEBB.......",
            "..SEJjjBF.......",
            "...EBjkBF.......",
            "....EBBF........",
            ".....FF.........",
            "................",
            "................",
        ],
    ],
    "badge": [
        # Variant 0: Winged Guild Crest Medallion
        [
            "................",
            "......TTTT......",
            "....TTCCCCCT....",
            "..TTCBBBBBBcCT..",
            ".TEB.BJSJBB.BFT.",
            ".EB..BJJjBB..BF.",
            "..B..BjjkBB..F..",
            "..C..BkkkBB..c..",
            "...C.BBBBBB.c...",
            "....TCBBBBcT....",
            ".....TCCCCc.....",
            "......CJJc......",
            ".......CC.......",
            "................",
            "................",
            "................",
        ],
        # Variant 1: Circular Laurel Wreath Emblem with Twin Ribbons
        [
            "................",
            ".....TTTTTT.....",
            "...TTCCCCCCCT...",
            "..TCBBEEEEBBcT..",
            "..CBBEJSJEEBFc..",
            "..CBBJJjjJJBFc..",
            "..CBBJjjkjJBFc..",
            "..CBBEjkkEEBFc..",
            "..cCBBBBBBBBcC..",
            "...cCCCCCCCCc...",
            "....CC....CC....",
            "...CC......CC...",
            "...C........C...",
            "................",
            "................",
            "................",
        ],
        # Variant 2: 8-Point Radiating Starburst Seal
        [
            "................",
            ".......TT.......",
            "......TCCC......",
            "...T..CBBc..T...",
            "...TC.CBBc.cT...",
            "....TCBSJBCc....",
            ".TTTCBSJJBCcTTT.",
            "..CCCBBjjBBcCC..",
            "....TCBkkBCc....",
            "...TC.CBBc.cT...",
            "...T..CBBc..T...",
            "......CJJc......",
            ".......CC.......",
            "................",
            "................",
            "................",
        ],
        # Variant 3: Crowned Royal Shield Seal
        [
            "................",
            "...T...TT...T...",
            "...TT.TCCC.TT...",
            "...TCCCCCCCCc...",
            "...CBBEEEEBBc...",
            "...CBBESJEBBc...",
            "...CBBJJjjBBc...",
            "...CBBBjjkBBc...",
            "....CBBBBBBc....",
            "....CBBBBBBc....",
            ".....CBBBBc.....",
            "......CJJc......",
            ".......CC.......",
            "................",
            "................",
            "................",
        ],
    ],
    "totem": [
        # Variant 0: Winged Phoenix Totem
        [
            "................",
            "......TTTT......",
            ".....TCCCCc.....",
            "....CBBBBBBc....",
            "....CBJBBJBc....",
            "..TTCBEEEEBcTT..",
            ".TEECBBBBBBCEFT.",
            "..BBCBJJjjBCBF..",
            "....CBjjkkBc....",
            ".....CBBBBc.....",
            ".....CBBBBc.....",
            "......CCCC......",
            ".......CC.......",
            "................",
            "................",
            "................",
        ],
        # Variant 1: Horned Bat-Wing Idol with Clawed Feet
        [
            "................",
            "...T........T...",
            "..TT..TTTT..TT..",
            "..TC.CBBBBc.CT..",
            ".TEECBJBJBCEFT..",
            ".EEBCBBBBBBCEFF.",
            ".BB..BJJjjB..FF.",
            ".....Cjjkkc.....",
            ".....CBBBBc.....",
            ".....CBBBBc.....",
            "....CCBBBBCC....",
            "...CC.CCCC.CC...",
            "...C........C...",
            "................",
            "................",
            "................",
        ],
        # Variant 2: Halo-Ring Floating Arcane Idol
        [
            "................",
            ".....TTTTTT.....",
            "...TT......TT...",
            "..TC..CCCC..CT..",
            "..C..CBJBJc..C..",
            "..C..CBEEBc..C..",
            "..C..CBJjc...C..",
            "..c...CBBc...c..",
            "...c..CBBc..c...",
            "....ccCCCCcc....",
            "......CBBc......",
            ".......SJ.......",
            ".......jk.......",
            "................",
            "................",
            "................",
        ],
        # Variant 3: Carved Pillar Totem with Wide Altar Plinth
        [
            "................",
            ".....TTTTTT.....",
            "....TCCCCCCc....",
            "....CBBBBBBc....",
            "....CBJBBJBc....",
            "...TCBEEEEBcT...",
            "...TCBJJjjBcT...",
            "...CCBjjkkBcC...",
            "....CCBBBBcC....",
            "....CBBBBBBc....",
            "...TCBBBBBBcT...",
            "..TTCCCCCCCCcT..",
            "..CCCCCCCCCCCc..",
            "................",
            "................",
            "................",
        ],
    ],
    "shield": [
        # Variant 0: Classic Pointed Heater Shield
        [
            "................",
            "....TTTTTTTT....",
            "...TCCCCCCCCc...",
            "...CEEEBBBBFc...",
            "...CEEBSJBBFc...",
            "...CEEBJJjBFc...",
            "...CBBBjjkBFc...",
            "...CBBBBBBBFc...",
            "....CBBBBBFc....",
            "....CBBBBBFc....",
            ".....CBBBFc.....",
            "......CCcc......",
            ".......cc.......",
            "................",
            "................",
            "................",
        ],
        # Variant 1: Tall Elongated Kite Shield
        [
            "................",
            ".....TTTTTT.....",
            "....TCCCCCCc....",
            "....CEEBJBBc....",
            "....CEEBJBBc....",
            "....CJJJJJJc....",
            "....CBBBjBBc....",
            "....CBBBkBBc....",
            ".....CBBBBc.....",
            ".....CBBBBc.....",
            ".....CBBBBc.....",
            "......CBBc......",
            "......CBBc......",
            ".......CC.......",
            ".......cc.......",
            "................",
        ],
        # Variant 2: Round Studded Buckler Shield
        [
            "................",
            "................",
            ".....TTTTTT.....",
            "...TTCCCCCCcT...",
            "..TCBEEEEEEBFc..",
            "..CBBEJSJJEBFc..",
            "..CBBJJjjJJBFc..",
            "..CBBJjjkjJBFc..",
            "..CBBEjkkEEBFc..",
            "..cCBBBBBBBBcC..",
            "...cCCCCCCCCc...",
            ".....cccccc.....",
            "................",
            "................",
            "................",
            "................",
        ],
        # Variant 3: Wide Notched Tower Shield with Corner Spikes
        [
            "................",
            "..TT..TTTT..TT..",
            "..TCCCCCCCCCCc..",
            "..CEEEBBBBBBFc..",
            "...CEEBSJBBFc...",
            "...CEEBJJjBFc...",
            "..CEEEBjjkBBFc..",
            "..CBBBBBBBBBFc..",
            "..CBBBBBBBBBFc..",
            "..CBBBBBBBBBFc..",
            "..CBBBBBBBBBFc..",
            "..TCCCCCCCCCCc..",
            "..TT........TT..",
            "................",
            "................",
            "................",
        ],
    ],
    "crate_icon": [
        # Variant 0: Banded Cube Mythic Crate
        [
            "................",
            "................",
            "....TTTTTTTT....",
            "...TCEEEEEECc...",
            "..TCEBBBBBBECc..",
            "..TCCCCCCCCCCc..",
            "..CCFFCSJCFFcc..",
            "..CCFFCJjcFFcc..",
            "..CCFFCCCCFFcc..",
            "..CCFFFFFFFFcc..",
            "..cCCCCCCCCCCc..",
            "...cCCCCCCCCc...",
            "................",
            "................",
            "................",
            "................",
        ],
        # Variant 1: Domed Treasure Chest with Floating Crown Gem and Side Handles
        [
            "................",
            "......SJJ.......",
            "......jjk.......",
            "....TTTTTTTT....",
            "..TTCEEEEEECcT..",
            ".TCEBBBBBBBBECc.",
            ".TCCCCCCCCCCCCc.",
            ".TCBBCCSJCBBBcT.",
            "..CBBCCJjcBBBc..",
            "..CBBCCCCCCBBc..",
            "..CBBBBBBBBBBc..",
            "..cCCCCCCCCCCc..",
            "..CC........CC..",
            "..cc........cc..",
            "................",
            "................",
        ],
        # Variant 2: Spiked Boss Coffer with Corner Horns
        [
            "................",
            "..T...TTTT...T..",
            "..TT.TCCCCc.TT..",
            "..TCEEEEEEEECc..",
            "..TCCCCCCCCCCc..",
            ".TCCFFCSJCFFccT.",
            "..CCFFCJjcFFcc..",
            "..CCFFCCCCFFcc..",
            "..CCFFFFFFFFcc..",
            ".TcCCCCCCCCCCcT.",
            "..TT........TT..",
            "................",
            "................",
            "................",
            "................",
            "................",
        ],
        # Variant 3: Tall Octagonal Reliquary Shrine Box
        [
            "................",
            "......TTTT......",
            ".....TCCCCc.....",
            "....TCEEEECc....",
            "...TCEBBBBECc...",
            "...TCCCCCCCCc...",
            "...CCFCSJCFcc...",
            "...CCFCJjcFcc...",
            "...CCFCCCCFcc...",
            "...CCFFFFFFcc...",
            "...CCFFFFFFcc...",
            "...cCCCCCCCCc...",
            "....cCCCCCCc....",
            ".....cccccc.....",
            "................",
            "................",
        ],
    ],
    "scythe": [
        # Variant 0: Smooth Crescent Reaper Scythe
        [
            "................",
            ".....SSSSSEB....",
            "...SSEEEBBJEB...",
            "..EEB...BBCTc...",
            "..B.......gCT...",
            ".........gG.....",
            "........gG......",
            ".......gG.......",
            "......TC........",
            ".....gG.........",
            "....gG..........",
            "...gG...........",
            "..PG............",
            "..pP............",
            "................",
            "................",
        ],
        # Variant 1: Serrated Reaper Scythe with Deep Recurved Hook
        [
            "................",
            "....SSSSSSEB....",
            "..SSEEEBBBJEBT..",
            ".EEB.J..BBCTc...",
            ".EB......ggCT...",
            ".B......gG......",
            ".F.....gG.......",
            "......gG........",
            ".....TC.........",
            "....gG..........",
            "...gG...........",
            "..gG............",
            ".PG.............",
            ".pJ.............",
            "................",
            "................",
        ],
        # Variant 2: Double-Bitted War Scythe (Rear Axe Blade)
        [
            "................",
            ".....SSSSSEB....",
            "...SSEEEBBJEBT..",
            "..EEB...BBCTCET.",
            "..B.......gCTBE.",
            ".........gG..BF.",
            "........gG...F..",
            ".......gG.......",
            "......TC........",
            ".....gG.........",
            "....gG..........",
            "...gG...........",
            "..PG............",
            "..pP............",
            "................",
            "................",
        ],
        # Variant 3: Crowned Soul Scythe with Ring Butt
        [
            "................",
            "..........TT....",
            ".....SSSSSEBT...",
            "...SSEEEBBJEC...",
            "..EEB...BBCTc...",
            "..B.......gG....",
            ".........gG.....",
            "........gG......",
            ".......TC.......",
            "......gG........",
            ".....gG.........",
            "...PPg..........",
            "..P.P...........",
            "..pp............",
            "................",
            "................",
        ],
    ],
    "chestplate": [
        # Variant 0: Layered Knight Chestplate
        [
            "................",
            "..TT........TT..",
            ".TEEC.TTTT.CEFT.",
            ".TEBBCBBBBcBBFT.",
            ".TEB.BEEEEB.BFT.",
            "..B..BBJSBB..F..",
            ".....BBJjBB.....",
            ".....CBBBBc.....",
            ".....CEEEBc.....",
            ".....CBBBBc.....",
            ".....TTJJTT.....",
            ".....CBBBBc.....",
            ".....CB..Bc.....",
            ".....cc..cc.....",
            "................",
            "................",
        ],
        # Variant 1: Spiked Warlord Armor with Tall Shoulder Horns
        [
            "................",
            ".TT..........TT.",
            ".TTC..TTTT..CTT.",
            ".TEECBBBBBBCEFT.",
            ".TEBBEEEEEEBBFT.",
            "..EB.BBJSBB.BF..",
            ".....BBJjBB.....",
            ".....CBBBBc.....",
            "....CCEEEEcC....",
            "....CCBBBBcC....",
            ".....TTJJTT.....",
            "....CCBBBBcC....",
            "....CCB..BcC....",
            "....ccc..ccc....",
            "................",
            "................",
        ],
        # Variant 2: Winged Paladin Armor with Extended Tabard Drape
        [
            "................",
            "...TT......TT...",
            ".TTEE.TTTT.EEFT.",
            ".EEBBCBBBBcBBFF.",
            "..BB.BEEEEB.FF..",
            ".....BBJSBB.....",
            ".....BBJjBB.....",
            ".....CBBBBc.....",
            ".....CEEEBc.....",
            ".....TTJJTT.....",
            ".....CBBBBc.....",
            "......CJJc......",
            "......Cjjc......",
            ".......CC.......",
            ".......cc.......",
            "................",
        ],
        # Variant 3: High-Gorget Mantled Cuirass
        [
            "................",
            "....TTTTTTTT....",
            "...TCCCCCCCCc...",
            "..TEECBBBBCEFT..",
            "..TEBBEEEEBBFT..",
            "..EB.BBJSBB.BF..",
            "..B..BBJjBB..F..",
            ".....CBBBBc.....",
            ".....CEEEBc.....",
            ".....TTJJTT.....",
            "....TCBBBBcT....",
            "....CCBBBBcC....",
            "....cccccccc....",
            "................",
            "................",
            "................",
        ],
    ],
    "boss_icon": [
        # Variant 0: Horned Medallion Boss Crest
        [
            "................",
            "..J..TTTTTT..J..",
            "..jTTCCCCCCcTj..",
            "..TCBBEEEEBBcT..",
            "..CBBEEJJEEBFc..",
            "..CBEEEEEEEBFc..",
            "..CBJJEBBJJEFC..",
            "..CBjkEBBjkEFC..",
            "..CBBBBEEBBBFc..",
            "..CBBFBBBBFBFc..",
            "..cCBBFFFFBBcC..",
            "...cCCCCCCCCc...",
            ".....ccJJcc.....",
            ".......cc.......",
            "................",
            "................",
        ],
        # Variant 1: Ram-Horned Demon Skull (No Medallion Frame)
        [
            "................",
            "......TTTT......",
            ".SS..TCCCCc..SS.",
            ".EEBCBBBBBBCEFF.",
            ".BB..BEEEEB..FF.",
            "..B..BJBBJB..F..",
            ".....BjkBjk.....",
            ".....BBBBBB.....",
            ".....BBFFBB.....",
            "......B..B......",
            ".....BBJJBB.....",
            "......BBBB......",
            ".......FF.......",
            "................",
            "................",
            "................",
        ],
        # Variant 2: Spiked Crown Overlord Crest
        [
            "................",
            "..T...T..T...T..",
            "..TT.TTJJTT.TT..",
            "..TCCCCCCCCCCc..",
            "..CBBEEEEEEBFc..",
            "..CBJJEBBJJEFC..",
            "..CBjkEBBjkEFC..",
            "..CBBBBEEBBBFc..",
            "...CBBFBBFBFc...",
            "...cCBBFFBBcC...",
            "....cCCCCCCc....",
            ".....ccJJcc.....",
            ".......cc.......",
            "................",
            "................",
            "................",
        ],
        # Variant 3: Winged Halo Boss Sigil with Jaw Fangs
        [
            "................",
            ".....TTTTTT.....",
            "...TTCCCCCCcT...",
            ".TTCBBEEEEBBcTT.",
            ".EEBBBEEEEBBBFF.",
            "..BBBBJBBJBBBB..",
            "....BBjkBjBB....",
            "....BBBBBBBB....",
            "....B.BJJB.B....",
            "....B..jj..B....",
            ".....B....B.....",
            "......CCCC......",
            ".......cc.......",
            "................",
            "................",
            "................",
        ],
    ],
}

# Aliases for convenience
ARCHETYPE_ALIASES: Dict[str, str] = {
    "staff": "wand",
    "shard": "gem",
    "armor": "chestplate",
    "boss": "boss_icon",
}

NATIVE_32_ARCHETYPES = frozenset(
    {
        "sword",
        "scythe",
        "staff",
        "wand",
        "axe",
        "chestplate",
        "armor",
        "boss_icon",
        "boss",
        "crate_icon",
        "totem",
        "shield",
        "pickaxe",
        "key",
        "gem",
        "shard",
        "badge",
    }
)
VALID_ARCHETYPES: List[str] = sorted(set(SPRITE_TEMPLATES_16.keys()) | set(ARCHETYPE_ALIASES.keys()))


def _apply_16_silhouette_variant(
    grid16: Sequence[str],
    arch: str,
    params: SilhouetteParams,
) -> List[List[str]]:
    """Apply silhouette-safe 16x16 parametric accents clamped to 1 <= x,y <= 14."""
    g = [list(row) for row in grid16]

    def put(x: int, y: int, code: str) -> None:
        if 1 <= x <= 14 and 1 <= y <= 14:
            g[y][x] = code

    if arch == "sword":
        if params.accent_style == 2:
            put(1, 13, "P")
            put(2, 14, "p")
        elif params.accent_style == 3:
            put(1, 14, "T")
        if params.secondary_style == 1:
            put(11, 5, ".")
            put(9, 7, ".")
    elif arch == "pickaxe":
        if params.accent_style == 1:
            put(1, 14, "P")
        elif params.accent_style == 3:
            put(1, 13, "P")
            put(3, 14, "p")
    elif arch == "axe":
        if params.accent_style == 1:
            put(1, 13, "P")
            put(2, 14, "p")
    elif arch == "shield":
        if params.accent_style == 1:
            put(2, 1, "T")
            put(13, 1, "T")
        elif params.accent_style == 3:
            put(7, 1, "S")
            put(8, 1, "S")
    elif arch == "gem":
        if params.accent_style == 2:
            put(5, 13, "C")
            put(10, 13, "c")
    return g


def _make_grid32() -> List[List[str]]:
    return [["." for _ in range(32)] for _ in range(32)]


def _set32(g: List[List[str]], x: int, y: int, code: str) -> None:
    if 1 <= x <= 30 and 1 <= y <= 30:
        g[y][x] = code


def _set32_sym(g: List[List[str]], x: int, y: int, code: str) -> None:
    _set32(g, x, y, code)
    _set32(g, 31 - x, y, code)


def _line32(g: List[List[str]], x0: int, y0: int, x1: int, y1: int, code: str) -> None:
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(steps + 1):
        t = i / float(steps)
        _set32(g, int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t)), code)


def _build_32_sword(seed: int = 0, params: Optional[SilhouetteParams] = None) -> List[List[str]]:
    p = params or derive_silhouette_params("sword", seed)
    g = _make_grid32()

    # Pommel at bottom-left driven by accent_style (0=diamond, 1=crescent_claw, 2=hollow_ring, 3=spiked_teardrop)
    if p.accent_style == 1:
        for px, py, col in (
            (5, 25, "P"), (6, 26, "P"), (4, 25, "T"), (3, 25, "T"),
            (3, 26, "C"), (3, 28, "C"), (4, 28, "p"), (6, 28, "p"), (6, 27, "C"),
        ):
            _set32(g, px, py, col)
        _set32(g, 5, 26, "J")
    elif p.accent_style == 2:
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                dist = max(abs(dx), abs(dy))
                if dist == 2:
                    _set32(g, 4 + dx, 27 + dy, "T" if (dx + dy) <= 0 else "C")
        _set32(g, 5, 25, "P")
    elif p.accent_style == 3:
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                if abs(dx) + abs(dy) <= 2:
                    _set32(g, 5 + dx, 26 + dy, "P" if (dx + dy) <= 0 else "p")
        _line32(g, 4, 27, 2, 29, "T")
        _set32(g, 3, 29, "C")
        _set32(g, 5, 26, "J")
    else:
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                if abs(dx) + abs(dy) <= 2:
                    _set32(g, 5 + dx, 26 + dy, "P" if (dx + dy) <= 0 else "p")
        _set32(g, 5, 26, "J")

    # Diagonal wrapped leather grip from (6, 25) to (11, 20)
    for i in range(6):
        gx, gy = 6 + i, 25 - i
        _set32(g, gx, gy, "G" if i % 2 == 0 else "g")
        _set32(g, gx + 1, gy, "g")
        _set32(g, gx, gy - 1, "G")

    # Crossguard driven by primary_style
    if p.primary_style == 1:
        # Straight heavy cruciform guard
        for k in range(-6, 7):
            cx, cy = 11 + k, 20 + k
            _set32(g, cx, cy, "T" if k < 0 else "C")
            _set32(g, cx + 1, cy, "C" if k < 3 else "c")
            _set32(g, cx, cy - 1, "T" if k <= 0 else "C")
            _set32(g, cx - 1, cy + 1, "c")
        for ex, ey in ((5, 14), (4, 14), (5, 13), (17, 26), (18, 26), (17, 27)):
            _set32(g, ex, ey, "T" if ex < 10 else "C")
    elif p.primary_style == 2:
        # Forward-curving U-crescent horn guard
        pts = [
            (7, 12), (7, 13), (8, 14), (8, 15), (9, 16), (9, 17),
            (10, 18), (11, 19), (12, 20), (13, 21), (14, 21), (15, 22),
            (16, 22), (17, 23), (18, 23), (19, 23), (19, 22),
        ]
        for idx_pt, (cx, cy) in enumerate(pts):
            _set32(g, cx, cy, "T" if idx_pt < 8 else "C")
            _set32(g, cx + 1, cy + 1, "c")
    elif p.primary_style == 3:
        # Flanged diamond shield guard
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                if abs(dx) + abs(dy) <= 3:
                    _set32(g, 11 + dx, 20 + dy, "T" if (dx + dy) < 0 else ("C" if abs(dx) + abs(dy) < 3 else "c"))
        for k in range(-4, 5):
            _set32(g, 11 + k, 20 + k, "T" if k < 0 else "C")
            _set32(g, 11 + k + 1, 20 + k, "c")
    else:
        # Winged swept guard
        for k in range(-5, 6):
            cx, cy = 11 + k, 20 + k
            _set32(g, cx, cy, "T" if k < 0 else "C")
            _set32(g, cx + 1, cy, "C" if k < 2 else "c")
            _set32(g, cx, cy - 1, "T" if k <= 0 else "C")
        _set32(g, 6, 14, "T")
        _set32(g, 7, 14, "T")
        _set32(g, 17, 25, "C")
        _set32(g, 17, 24, "T")

    _set32(g, 11, 19, "S")
    _set32(g, 12, 19, "J")
    _set32(g, 11, 20, "J")
    _set32(g, 12, 20, "k")

    # Blade driven by secondary_style
    if p.secondary_style == 2:
        # Rapier taper: slim needle blade + basket-hilt knuckle bow
        for i in range(17):
            bx, by = 13 + i, 18 - i
            _set32(g, bx, by, "S" if i >= 4 else "E")
            _set32(g, bx + 1, by, "E" if i < 14 else "S")
            if i < 14:
                _set32(g, bx + 1, by + 1, "B")
            if i < 6:
                _set32(g, bx - 1, by - 1, "E")
        _set32(g, 29, 2, "S")
        _set32(g, 28, 2, "E")
        # Ornate basket knuckle bow connecting guard bottom to pommel
        _line32(g, 15, 23, 13, 26, "C")
        _line32(g, 13, 26, 9, 27, "c")
        _line32(g, 9, 27, 6, 27, "C")
    elif p.secondary_style == 1:
        # Serrated sawtooth greatsword
        blade_len = 15
        for i in range(blade_len):
            bx, by = 13 + i, 18 - i
            half_w = 2 if i < blade_len - 3 else (1 if i < blade_len - 1 else 0)
            for off in range(-half_w, half_w + 1):
                if off == 2 and i in (3, 6, 9, 12):
                    continue
                px, py = bx + off, by + off
                if off == -2:
                    code = "S" if i >= 3 else "E"
                elif off == -1:
                    code = "E"
                elif off == 0:
                    code = "J" if i in (2, 6, 10) else "F"
                elif off == 1:
                    code = "B"
                else:
                    code = "F"
                _set32(g, px, py, code)
                if off < half_w and not (off == 1 and i in (3, 6, 9, 12)):
                    _set32(g, px + 1, py, "E" if off < 0 else "B")
            if i in (2, 5, 8, 11):
                _set32(g, bx + 3, by + 2, "T")
                _set32(g, bx + 3, by + 3, "B")
        _set32(g, 27, 4, "S")
        _set32(g, 28, 3, "S")
        _set32(g, 27, 3, "E")
    elif p.secondary_style == 3:
        # Flamberge sinusoidal wave blade + twin hooked tip barbs
        blade_len = 15
        for i in range(blade_len):
            wave = 1 if (2 <= i <= 12 and (i // 3) % 2 == 0) else 0
            bx, by = 13 + i + wave, 18 - i + wave
            half_w = 2 if i < blade_len - 3 else (1 if i < blade_len - 1 else 0)
            for off in range(-half_w, half_w + 1):
                px, py = bx + off, by + off
                if off == -2:
                    code = "S" if i >= 4 else "E"
                elif off == -1:
                    code = "E"
                elif off == 0:
                    code = "J" if i in (3, 8, 12) else "F"
                elif off == 1:
                    code = "B"
                else:
                    code = "F"
                _set32(g, px, py, code)
                if off < half_w:
                    _set32(g, px + 1, py, "E" if off < 0 else "B")
        _set32(g, 24, 5, "T")
        _set32(g, 23, 5, "S")
        _set32(g, 27, 8, "C")
        _set32(g, 27, 9, "T")
        _set32(g, 28, 3, "S")
        _set32(g, 29, 2, "S")
    else:
        blade_len = 15
        for i in range(blade_len):
            bx, by = 13 + i, 18 - i
            half_w = 2 if i < blade_len - 3 else (1 if i < blade_len - 1 else 0)
            for off in range(-half_w, half_w + 1):
                px, py = bx + off, by + off
                if off == -2:
                    code = "S" if i >= 4 else "E"
                elif off == -1:
                    code = "E"
                elif off == 0:
                    code = "J" if i in (3, 7, 11) else "F"
                elif off == 1:
                    code = "B"
                else:
                    code = "F"
                _set32(g, px, py, code)
                if off < half_w:
                    _set32(g, px + 1, py, "E" if off < 0 else "B")
        _set32(g, 27, 4, "S")
        _set32(g, 28, 3, "S")
        _set32(g, 27, 3, "E")
        _set32(g, 28, 4, "E")
    return g


def _build_32_scythe(seed: int = 0, params: Optional[SilhouetteParams] = None) -> List[List[str]]:
    p = params or derive_silhouette_params("scythe", seed)
    g = _make_grid32()
    for i in range(18):
        sx, sy = 5 + i, 27 - i
        is_ring = i in (0, 5, 11, 16, 17)
        c_hi = "T" if is_ring else "G"
        c_lo = "c" if is_ring else "g"
        _set32(g, sx, sy, c_hi)
        _set32(g, sx + 1, sy, c_lo)
        _set32(g, sx, sy - 1, c_hi if is_ring else "g")

    # Butt style (accent_style)
    if p.accent_style == 1:
        _line32(g, 4, 28, 2, 26, "T")
        _set32(g, 2, 27, "C")
        _set32(g, 3, 29, "p")
    elif p.accent_style == 2:
        for dx, dy in ((-2, 0), (-2, 1), (-2, 2), (-1, 2), (0, 2), (0, 1)):
            _set32(g, 4 + dx, 27 + dy, "T" if dx < 0 else "C")
    elif p.accent_style == 3:
        _line32(g, 2, 26, 6, 30, "T")
        _set32(g, 4, 28, "J")
    else:
        _set32(g, 4, 28, "P")
        _set32(g, 5, 28, "p")
        _set32(g, 4, 27, "T")

    # Socket style (secondary_style)
    for dy in range(-2, 2):
        for dx in range(-2, 2):
            _set32(g, 23 + dx, 9 + dy, "C" if (dx + dy) <= 0 else "c")
    _set32(g, 22, 8, "S")
    _set32(g, 23, 8, "J")
    _set32(g, 22, 9, "J")
    _set32(g, 23, 9, "j")
    if p.secondary_style == 1:
        _line32(g, 23, 7, 25, 3, "T")
        _line32(g, 24, 7, 26, 4, "C")
        _set32(g, 25, 4, "J")
    elif p.secondary_style == 2:
        for dx, dy in ((2, -3), (3, -2), (3, -1), (2, 0)):
            _set32(g, 22 + dx, 8 + dy, "T")
        _set32(g, 24, 6, "S")
        _set32(g, 25, 6, "J")
    elif p.secondary_style == 3:
        _line32(g, 24, 8, 29, 7, "T")
        _line32(g, 24, 10, 29, 13, "C")
    else:
        _line32(g, 24, 9, 28, 12, "T")
        _line32(g, 24, 10, 27, 12, "C")

    # Blade style (primary_style)
    max_deg = 190 if p.primary_style == 3 else 166
    r_ox = 11.4 if p.primary_style == 1 else 10.6
    r_oy = 11.6 if p.primary_style == 3 else 11.2
    for deg in range(18, max_deg, 2):
        rad = math.radians(deg)
        ox = 14.5 + r_ox * math.cos(rad)
        oy = 15.2 - r_oy * math.sin(rad)
        ix = 14.5 + 7.2 * math.cos(rad)
        iy = 15.6 - 7.6 * math.sin(rad)
        if deg > max_deg - 31:
            taper = (max_deg - deg) / 31.0
            ix = ox + (ix - ox) * taper
            iy = oy + (iy - oy) * taper
        for s_i in range(6):
            u = s_i / 5.0
            px = int(round(ox + (ix - ox) * u))
            py = int(round(oy + (iy - oy) * u))
            if u < 0.22:
                code = "S" if deg < 88 else ("E" if deg < 138 else "B")
            elif u < 0.52:
                code = "E" if deg < 105 else ("B" if deg < 146 else "F")
            elif u < 0.78:
                code = "B" if (deg // 12 + seed) % 2 == 0 else "F"
            else:
                code = "J" if deg < 132 else "k"
            _set32(g, px, py, code)
        if p.primary_style == 1 and deg in (44, 72, 100, 128):
            tx = int(round(14.5 + 5.2 * math.cos(rad)))
            ty = int(round(15.6 - 5.6 * math.sin(rad)))
            _set32(g, tx, ty, "J")
            _set32(g, tx, ty + 1, "S")

    if p.primary_style == 2:
        # Secondary rear axe-blade on opposite side of socket
        for y in range(10, 19):
            x_hi = 29 if 12 <= y <= 16 else 28
            for x in range(25, x_hi + 1):
                code = "S" if x == x_hi else ("E" if x == x_hi - 1 else ("B" if y < 16 else "F"))
                _set32(g, x, y, code)
    return g


def _build_32_staff(seed: int = 0, params: Optional[SilhouetteParams] = None) -> List[List[str]]:
    p = params or derive_silhouette_params("wand", seed)
    g = _make_grid32()
    # Archmage shaft from (4, 27) to (17, 14)
    for i in range(14):
        sx, sy = 4 + i, 27 - i
        is_collar = i in (0, 1, 6, 12, 13)
        _set32(g, sx, sy, "T" if is_collar else "G")
        _set32(g, sx + 1, sy, "c" if is_collar else "g")
        _set32(g, sx, sy - 1, "C" if is_collar else "G")
        if p.accent_style == 2 and i in (3, 6, 9, 12):
            _set32(g, sx - 1, sy - 1, "T")
            _set32(g, sx + 2, sy + 1, "C")

    if p.accent_style == 1:
        # Hanging arcane cloth pennant beneath collar
        for y in range(17, 25):
            for x in range(16, 19):
                if y == 24 and x == 17:
                    continue
                _set32(g, x, y, "T" if x == 16 else ("C" if y < 22 else "c"))
        _set32(g, 4, 27, "J")
        _set32(g, 3, 28, "P")
    elif p.accent_style == 3:
        # Crystal spear ferrule at bottom-left
        _line32(g, 4, 27, 2, 29, "S")
        _set32(g, 3, 27, "J")
        _set32(g, 4, 28, "j")
        _set32(g, 2, 28, "J")
    else:
        _set32(g, 4, 27, "J")
        _set32(g, 3, 28, "P")

    # Cradle style (primary_style)
    cx, cy = 22, 9
    if p.primary_style == 1:
        # Open trident prongs
        _line32(g, 17, 14, 15, 5, "T")
        _line32(g, 18, 14, 16, 6, "C")
        _line32(g, 18, 14, 27, 15, "C")
        _line32(g, 27, 15, 29, 9, "T")
        _line32(g, 21, 5, 23, 2, "T")
        _set32(g, 15, 4, "S")
        _set32(g, 29, 8, "S")
    elif p.primary_style == 2:
        # Closed circular halo ring cage
        for deg in range(0, 360, 5):
            rad = math.radians(deg)
            px = int(round(cx + 6.5 * math.cos(rad)))
            py = int(round(cy + 6.5 * math.sin(rad)))
            _set32(g, px, py, "T" if deg < 180 else "C")
        _set32(g, cx, cy - 7, "S")
        _set32(g, cx + 7, cy, "T")
    elif p.primary_style == 3:
        # Winged scepter with flared side feathers
        for tier_y, x0 in ((10, 9), (12, 11), (14, 13)):
            _line32(g, x0, tier_y, 17, tier_y + 2, "S" if tier_y == 10 else "E")
            _line32(g, x0 + 1, tier_y + 1, 17, tier_y + 3, "B")
        for tier_x, y1 in ((22, 20), (24, 18), (26, 16)):
            _line32(g, 18, 14, tier_x, y1, "E" if tier_x < 26 else "S")
    else:
        for deg in range(55, 225, 4):
            rad = math.radians(deg)
            px = int(round(22.0 + 6.2 * math.cos(rad)))
            py = int(round(9.0 + 6.2 * math.sin(rad)))
            _set32(g, px, py, "T" if deg > 140 else "C")
            if 105 <= deg <= 175:
                ix = int(round(22.0 + 5.2 * math.cos(rad)))
                iy = int(round(9.0 + 5.2 * math.sin(rad)))
                _set32(g, ix, iy, "c")
        _set32(g, 17, 4, "T")
        _set32(g, 18, 3, "T")
        _set32(g, 26, 13, "T")
        _set32(g, 27, 12, "C")

    # Orb cut (secondary_style)
    if p.secondary_style == 1:
        # Tall elongated diamond crystal spire
        for dy in range(-5, 5):
            hw = max(0, 3 - abs(dy) // 2)
            for dx in range(-hw, hw + 1):
                code = "S" if (dx < 0 and dy < 0) else ("J" if abs(dx) <= 1 else ("j" if dy <= 0 else "k"))
                _set32(g, cx + dx, cy + dy, code)
    elif p.secondary_style == 2:
        # 8-point radiant star octagram
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                if (abs(dx) <= 1 and abs(dy) <= 4) or (abs(dy) <= 1 and abs(dx) <= 4) or (abs(dx) == abs(dy) and abs(dx) <= 3):
                    code = "S" if (dx <= 0 and dy <= 0 and abs(dx) + abs(dy) <= 2) else ("J" if abs(dx) + abs(dy) <= 3 else "j")
                    _set32(g, cx + dx, cy + dy, code)
    elif p.secondary_style == 3:
        # Core + twin orbiting floating crystal satellites
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if abs(dx) + abs(dy) <= 2:
                    _set32(g, cx + dx, cy + dy, "S" if dx + dy < 0 else "J")
        for sx, sy in ((27, 4), (16, 4), (27, 14)):
            _set32(g, sx, sy, "S")
            _set32(g, sx + 1, sy, "J")
            _set32(g, sx, sy + 1, "j")
    else:
        for y in range(cy - 3, cy + 4):
            for x in range(cx - 3, cx + 4):
                dist = abs(x - cx) + abs(y - cy)
                if dist <= 3:
                    if x < cx and y < cy and dist <= 2:
                        code = "S"
                    elif dist <= 1:
                        code = "J"
                    elif (x - cx) + (y - cy) <= 1:
                        code = "j"
                    else:
                        code = "k"
                    _set32(g, x, y, code)
        _set32(g, 26, 4, "S")
        _set32(g, 27, 4, "J")
    return g


def _build_32_chestplate(seed: int = 0, params: Optional[SilhouetteParams] = None) -> List[List[str]]:
    p = params or derive_silhouette_params("chestplate", seed)
    g = _make_grid32()

    # Pauldrons (primary_style)
    if p.primary_style == 2:
        # Winged paladin flared fins
        for y in range(4, 16):
            x_outer = 1 if y in (6, 7, 8) else (2 if y in (5, 9, 10) else (4 if y <= 13 else 5))
            for x in range(x_outer, 11):
                if y == 4 or x == x_outer:
                    code = "S" if y <= 7 else "T"
                elif y in (9, 12):
                    code = "F"
                else:
                    code = "E" if x <= 6 else "B"
                _set32_sym(g, x, y, code)
    elif p.primary_style == 3:
        # High mantled collar gorget + compact square shoulders
        for y in range(2, 8):
            for x in range(9, 16):
                if y == 2 or x == 9:
                    code = "T"
                elif y == 3:
                    code = "C"
                else:
                    code = "E" if x <= 12 else "B"
                _set32_sym(g, x, y, code)
        for y in range(6, 15):
            for x in range(5, 11):
                code = "T" if (y == 6 or x == 5) else ("F" if y in (9, 12) else ("E" if x <= 7 else "B"))
                _set32_sym(g, x, y, code)
    else:
        for y in range(5, 16):
            x_outer = 3 if y in (7, 8, 9, 10, 11) else (4 if y in (6, 12, 13) else 5)
            for x in range(x_outer, 11):
                if y == 5 or x == x_outer:
                    code = "T" if y <= 8 else "C"
                elif y == 15:
                    code = "c"
                elif y in (9, 12):
                    code = "F" if x > x_outer + 1 else "c"
                elif y == 6:
                    code = "S" if x in (5, 6) else "E"
                elif y in (7, 8):
                    code = "E" if x <= 7 else "B"
                elif y in (10, 11):
                    code = "B" if x <= 7 else "F"
                else:
                    code = "B" if x <= 6 else "F"
                _set32_sym(g, x, y, code)
        if p.primary_style == 1:
            # Tall spiked warlord shoulder horns
            _line32(g, 5, 5, 2, 1, "T")
            _line32(g, 6, 5, 3, 2, "S")
            _line32(g, 26, 5, 29, 1, "T")
            _line32(g, 25, 5, 28, 2, "C")

    # Torso (secondary_style)
    y_bottom = 30 if p.secondary_style == 2 else 28
    for y in range(5, 28):
        if y <= 6:
            x_min, x_max = 9, 12
        elif y <= 17:
            x_min, x_max = (9 if p.secondary_style == 1 and y >= 14 else 8), 15
        elif y <= 23:
            x_min, x_max = (10 if p.secondary_style in (1, 3) else 9), 15
        else:
            x_min, x_max = (10 if p.secondary_style == 1 else 8), (15 if p.secondary_style == 2 else 14)
        for x in range(x_min, x_max + 1):
            if y == 5 or (y == 6 and x >= 11):
                code = "C" if x >= 11 else "T"
            elif y in (21, 22):
                code = "T" if (y == 21 and x >= 12) else ("C" if y == 21 else "c")
            elif y == 23:
                code = "F"
            elif y >= 24:
                code = "c" if (y == 27 or x == x_min) else ("E" if (y == 24 and x <= 11) else ("B" if x <= 12 else "F"))
            elif x == x_min:
                code = "F" if y >= 13 else "c"
            elif y in (17, 19):
                code = "F"
            elif y <= 10:
                code = "E" if (x in (10, 11) and y <= 8) else ("B" if x <= 13 else "F")
            elif y <= 16:
                code = "E" if (x in (10, 11) and y <= 13) else ("B" if x <= 13 else "F")
            else:
                code = "B" if x <= 13 else "F"
            _set32_sym(g, x, y, code)

    if p.secondary_style == 2:
        # Extended paladin tabard drape down to y=30
        for y in range(23, y_bottom + 1):
            w_t = 3 if y <= 28 else 2
            for x in range(16 - w_t, 16):
                _set32_sym(g, x, y, "T" if x == 16 - w_t else ("J" if y in (25, 26) and x == 15 else "C"))

    for x in range(12, 16):
        _set32_sym(g, x, 7, "C")
        _set32_sym(g, x, 8, "F")

    # Core emblem (accent_style)
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if abs(dx) + abs(dy) <= 2:
                cx, cy = 15 + dx, 12 + dy
                if abs(dx) + abs(dy) == 2:
                    code = "T" if dy <= 0 else "c"
                elif dx <= 0 and dy <= 0:
                    code = "S" if (dx == 0 and dy == -1) else "J"
                else:
                    code = "j" if dy <= 0 else "k"
                _set32_sym(g, min(cx, 15), cy, code)
    _set32_sym(g, 15, 21, "S")
    _set32_sym(g, 15, 22, "J")
    return g


def _build_32_boss_icon(seed: int = 0, params: Optional[SilhouetteParams] = None) -> List[List[str]]:
    p = params or derive_silhouette_params("boss_icon", seed)
    g = _make_grid32()

    # Frame (secondary_style: 0=octagonal_medal, 1=spiked_crest, 2=no_frame_raw_skull, 3=winged_halo)
    if p.secondary_style in (0, 1):
        for y in range(4, 29):
            for x in range(4, 16):
                if (x - 4) + (y - 4) < 5 or (x - 4) + (28 - y) < 5:
                    continue
                on_outer = x == 4 or y in (4, 28) or (x - 4) + (y - 4) == 5 or (x - 4) + (28 - y) == 5
                on_inner = x == 5 or y in (5, 27) or (x - 4) + (y - 4) == 6 or (x - 4) + (28 - y) == 6
                if on_outer:
                    code = "T" if y < 14 else "C"
                elif on_inner:
                    code = "C" if y < 16 else "c"
                else:
                    code = "F" if y > 18 else "B"
                _set32_sym(g, x, y, code)
        if p.secondary_style == 1:
            for sx, sy in ((2, 16), (3, 15), (3, 17), (15, 1), (15, 2), (15, 30), (15, 29), (3, 7), (3, 25)):
                _set32_sym(g, sx, sy, "T")
    elif p.secondary_style == 3:
        # Winged side flares + circular halo arch
        for deg in range(180, 361, 6):
            rad = math.radians(deg)
            px = int(round(15.5 + 11.5 * math.cos(rad)))
            py = int(round(14.0 + 11.5 * math.sin(rad)))
            _set32(g, px, py, "T")
        for y in range(11, 20):
            x_lo = 2 if y in (12, 13, 14) else (4 if y <= 17 else 6)
            for x in range(x_lo, 9):
                _set32_sym(g, x, y, "S" if y == 12 else ("E" if x <= x_lo + 1 else "B"))

    # Boss helm / skull core
    for y in range(8, 25):
        x_lo = 9 if y <= 17 else (10 if y <= 21 else 11)
        for x in range(x_lo, 16):
            if y == 8:
                code = "T"
            elif x == x_lo:
                code = "E" if y < 16 else "B"
            elif y in (9, 10, 11):
                code = "E" if x <= 12 else "S"
            elif y <= 17:
                code = "B" if x <= 13 else "E"
            else:
                code = "F" if (x % 2 == 0) else "B"
            _set32_sym(g, x, y, code)

    # Horns (primary_style)
    if p.primary_style == 1:
        # Wide outward-curling ram horns reaching x=1
        ram_pts = [(9, 11), (7, 10), (5, 9), (3, 10), (2, 12), (2, 14), (3, 16), (5, 16)]
        for idx, (hx, hy) in enumerate(ram_pts):
            _set32_sym(g, hx, hy, "S" if idx < 3 else ("E" if idx < 6 else "J"))
            _set32_sym(g, hx + 1, hy, "B")
            _set32_sym(g, hx, hy + 1, "B")
    elif p.primary_style == 2:
        # 5-point jagged overlord crown spikes reaching y=1
        for base_x, top_y in ((9, 2), (12, 3), (15, 1)):
            _line32(g, base_x, 8, base_x, top_y, "T")
            _line32(g, 31 - base_x, 8, 31 - base_x, top_y, "C")
            _set32_sym(g, base_x, top_y, "J")
    elif p.primary_style == 3:
        # Quad demon horns (upper tall + lower curved fangs)
        for hx, hy in ((8, 9), (6, 7), (4, 5), (3, 2), (4, 1)):
            _set32_sym(g, hx, hy, "S" if hy < 5 else "E")
            _set32_sym(g, hx + 1, hy + 1, "B")
        for hx, hy in ((8, 17), (6, 19), (4, 21), (5, 23)):
            _set32_sym(g, hx, hy, "J" if hy > 20 else "T")
    else:
        horn_pts = [(9, 10), (8, 9), (7, 8), (6, 7), (5, 5), (6, 4)]
        for idx, (hx, hy) in enumerate(horn_pts):
            code = "J" if idx >= 4 else ("S" if idx >= 2 else "E")
            _set32_sym(g, hx, hy, code)
            _set32_sym(g, hx + 1, hy, "B" if idx < 4 else "j")
            _set32_sym(g, hx, hy + 1, "B")

    _set32_sym(g, 15, 7, "T")
    _set32_sym(g, 15, 8, "S")
    _set32_sym(g, 15, 9, "J")
    _set32_sym(g, 15, 10, "j")

    eye_pts = [(10, 14), (11, 14), (12, 15), (13, 15)]
    for idx, (ex, ey) in enumerate(eye_pts):
        _set32_sym(g, ex, ey, "S" if idx == 0 else "J")
        _set32_sym(g, ex, ey + 1, "j" if idx < 3 else "k")

    if p.secondary_style in (0, 1):
        _set32_sym(g, 15, 26, "J")
        _set32_sym(g, 15, 27, "j")
    return g


def _build_32_crate_icon(seed: int = 0, params: Optional[SilhouetteParams] = None) -> List[List[str]]:
    """Native 32x32 parametric mythic crate / treasure chest / reliquary icon."""
    p = params or derive_silhouette_params("crate_icon", seed)
    g = _make_grid32()

    if p.primary_style == 1:
        # Domed front-facing fantasy treasure chest with arched lid
        for y in range(6, 27):
            if y < 12:
                x_lo = 5 + max(0, (10 - y))
            else:
                x_lo = 4
            for x in range(x_lo, 16):
                is_edge = x == x_lo or y in (6, 26) or (y < 12 and x == x_lo + 1)
                is_strap = x in (7, 8) or y in (13, 14)
                if is_edge or is_strap:
                    code = "T" if y < 14 else ("C" if y < 22 else "c")
                elif y < 13:
                    code = "S" if (y <= 9 and x <= 12) else "E"
                elif y in (18, 22):
                    code = "F"
                else:
                    code = "E" if x <= 11 else "B"
                _set32_sym(g, x, y, code)
        for dy in range(-2, 3):
            for dx in range(-2, 1):
                if abs(dx) + abs(dy) <= 2:
                    _set32_sym(g, 15 + dx, 15 + dy, "S" if dy < 0 else ("J" if dy == 0 else "k"))
        _set32_sym(g, 15, 3, "S")
        _set32_sym(g, 15, 4, "J")
        _set32_sym(g, 14, 4, "j")
        return g

    if p.primary_style == 3:
        # Tall octagonal reliquary shrine box
        for y in range(3, 29):
            if y <= 6:
                x_lo = 13 - (y - 3)
            elif y >= 25:
                x_lo = 9 + (y - 25)
            else:
                x_lo = 8
            for x in range(x_lo, 16):
                if x == x_lo or y in (3, 28) or y in (11, 21):
                    code = "T" if y < 14 else ("C" if y < 23 else "c")
                elif x == x_lo + 1:
                    code = "C" if y < 18 else "c"
                elif y in (14, 15, 16, 17) and x >= 13:
                    code = "S" if (y == 14 and x == 14) else ("J" if y <= 15 else "k")
                else:
                    code = "E" if y < 12 else ("B" if y < 21 else "F")
                _set32_sym(g, x, y, code)
        return g

    # Isometric banded cube (style 0) or spiked boss coffer (style 2)
    for y in range(4, 15):
        half_w = min(y - 3, 15 - y) * 2
        x0 = 16 - half_w
        x1 = 15 + half_w
        for x in range(max(5, x0), min(27, x1 + 1)):
            on_edge = (x <= max(5, x0) + 1) or (x >= min(26, x1) - 1) or y in (4, 14)
            is_strap = abs(x - 15) <= 1 or abs(y - 9) <= 0
            if on_edge:
                code = "T" if y <= 9 else "C"
            elif is_strap:
                code = "T" if x < 16 else "C"
            elif x < 16:
                code = "S" if y <= 7 else "E"
            else:
                code = "E" if y <= 8 else "B"
            _set32(g, x, y, code)

    for x in range(5, 16):
        dx = x - 5
        y_top = 10 + (dx // 2)
        y_bot = 22 + (dx // 2)
        for y in range(y_top, y_bot + 1):
            rel_y = y - y_top
            if rel_y <= 1:
                code = "T" if dx < 5 else "C"
            elif rel_y >= 11:
                code = "c"
            elif dx in (0, 1) or dx == 10:
                code = "C" if rel_y < 6 else "c"
            elif rel_y in (4, 8):
                code = "F"
            elif dx in (4, 5, 6) and rel_y in (3, 4, 5, 6):
                if dx == 5 and rel_y == 4:
                    code = "S"
                elif dx == 5 and rel_y == 5:
                    code = "J"
                elif rel_y in (4, 5):
                    code = "j"
                else:
                    code = "T" if rel_y == 3 else "C"
            else:
                code = "E" if rel_y < 5 else "B"
            _set32(g, x, y, code)

    for x in range(16, 27):
        dx = 26 - x
        y_top = 10 + (dx // 2)
        y_bot = 22 + (dx // 2)
        for y in range(y_top, y_bot + 1):
            rel_y = y - y_top
            if rel_y <= 1:
                code = "C" if rel_y == 0 else "c"
            elif rel_y >= 11 or dx in (0, 1) or dx == 10:
                code = "c" if rel_y < 9 else "D"
            elif abs(rel_y - (10 - dx)) <= 0:
                code = "c"
            elif rel_y in (4, 8):
                code = "D"
            else:
                code = "B" if rel_y < 4 else "F"
            _set32(g, x, y, code)

    _set32(g, 15, 13, "T")
    _set32(g, 16, 13, "C")
    _set32(g, 15, 14, "S")
    _set32(g, 16, 14, "J")
    _set32(g, 15, 15, "j")
    _set32(g, 16, 15, "k")

    if p.primary_style == 2:
        # Boss coffer corner spikes + tall crown spire
        _line32(g, 15, 3, 15, 1, "S")
        _line32(g, 16, 3, 16, 1, "J")
        for sx, sy in ((3, 8), (4, 9), (28, 8), (27, 9), (3, 23), (4, 22), (28, 23), (27, 22)):
            _set32(g, sx, sy, "T")
    return g


def _build_32_totem(seed: int = 0, params: Optional[SilhouetteParams] = None) -> List[List[str]]:
    """Native 32x32 parametric Relic Totem with wing, crown, and base variants."""
    p = params or derive_silhouette_params("totem", seed)
    g = _make_grid32()

    # Crown style (secondary_style)
    if p.secondary_style == 1:
        # Tall curved horns reaching y=1
        _line32(g, 11, 6, 8, 2, "T")
        _line32(g, 12, 6, 9, 3, "C")
        _line32(g, 20, 6, 23, 2, "T")
        _line32(g, 19, 6, 22, 3, "C")
        _set32_sym(g, 8, 1, "J")
    elif p.secondary_style == 3:
        # Solar disc behind head
        for dy in range(-5, 5):
            for dx in range(-6, 1):
                if dx * dx + dy * dy <= 34:
                    _set32_sym(g, 15 + dx, 7 + dy, "T" if dx * dx + dy * dy >= 24 else "C")
    else:
        for x in range(13, 16):
            _set32_sym(g, x, 4, "S" if x == 15 else "T")
        _set32_sym(g, 14, 3, "T")
        _set32_sym(g, 15, 3, "S")
        _set32_sym(g, 12, 5, "T")

    # Idol head
    for y in range(5, 14):
        x_lo = 11 if 6 <= y <= 11 else 12
        for x in range(x_lo, 16):
            if y == 5:
                code = "T" if x >= 13 else "C"
            elif x == x_lo:
                code = "C" if y < 10 else "c"
            elif y == 6:
                code = "E" if x >= 13 else "B"
            elif y in (7, 8, 9):
                code = "E" if x <= 13 else "B"
            elif y == 10:
                code = "B" if x <= 14 else "T"
            else:
                code = "B" if x <= 13 else "F"
            _set32_sym(g, x, y, code)

    _set32_sym(g, 12, 8, "S")
    _set32_sym(g, 13, 8, "J")
    _set32_sym(g, 12, 9, "j")
    _set32_sym(g, 13, 9, "k")
    _set32_sym(g, 12, 7, "F")
    _set32_sym(g, 13, 7, "F")
    _set32_sym(g, 15, 9, "S")
    _set32_sym(g, 15, 10, "E")
    _set32_sym(g, 15, 11, "C")

    # Wings (primary_style)
    if p.primary_style == 1:
        # Swept arched upward bat wings reaching y=4, x=1
        for x in range(1, 12):
            y_top = 5 + abs(x - 4) // 2
            y_bot = 14 + (x // 3)
            for y in range(y_top, y_bot):
                if y == y_top:
                    code = "T" if x <= 5 else "C"
                elif y == y_bot - 1 and x % 3 == 0:
                    continue
                else:
                    code = "E" if y < y_top + 3 else ("B" if y < y_bot - 2 else "F")
                _set32_sym(g, x, y, code)
    elif p.primary_style == 2:
        # Floating circular arcane halo ring framing torso
        for deg in range(0, 360, 4):
            rad = math.radians(deg)
            px = int(round(15.5 + 11.2 * math.cos(rad)))
            py = int(round(15.5 + 10.5 * math.sin(rad)))
            _set32(g, px, py, "T" if py < 15 else "C")
            px2 = int(round(15.5 + 10.2 * math.cos(rad)))
            py2 = int(round(15.5 + 9.5 * math.sin(rad)))
            _set32(g, px2, py2, "J" if deg % 90 == 0 else "c")
    elif p.primary_style == 3:
        # Compact carved pillar arms tucked tightly to torso
        for y in range(11, 21):
            x_lo = 7 if 12 <= y <= 18 else 8
            for x in range(x_lo, 11):
                code = "T" if y in (11, 20) else ("E" if x == x_lo else ("B" if y < 17 else "F"))
                _set32_sym(g, x, y, code)
    else:
        wing_tiers = [
            (9, 12, 2, 11),
            (13, 15, 4, 11),
            (16, 18, 6, 11),
        ]
        for tier_idx, (y0, y1, x0, x1) in enumerate(wing_tiers):
            for y in range(y0, y1 + 1):
                taper_x = x0 + (y - y0)
                for x in range(taper_x, x1 + 1):
                    if y == y0:
                        code = "S" if x <= taper_x + 2 else ("E" if tier_idx == 0 else "T")
                    elif x == taper_x:
                        code = "J" if tier_idx == 0 else "E"
                    elif y == y1:
                        code = "F" if x > taper_x + 2 else "c"
                    else:
                        code = "B" if (x + tier_idx) % 2 == 0 else "E"
                    _set32_sym(g, x, y, code)

    # Torso & base (accent_style)
    for y in range(13, 29):
        if y <= 19:
            x_lo = 10
        elif y <= 23:
            x_lo = 11
        elif y <= 26:
            x_lo = 12 if p.accent_style != 3 else 8
        else:
            x_lo = 13 if p.accent_style != 3 else 6
        for x in range(x_lo, 16):
            if x == x_lo:
                code = "C" if y < 20 else "c"
            elif y in (14, 18, 22):
                code = "F"
            elif y >= 27:
                code = "c" if y == 28 else "C"
            elif y <= 17:
                code = "E" if x <= 12 else "B"
            else:
                code = "B" if x <= 13 else "F"
            _set32_sym(g, x, y, code)

    if p.accent_style == 1:
        # Spread clawed feet at bottom
        for fx, fy in ((8, 27), (9, 26), (9, 28), (10, 27), (11, 28), (7, 29)):
            _set32_sym(g, fx, fy, "T" if fy == 26 else "C")
    elif p.accent_style == 2:
        for dy in range(-1, 2):
            for dx in range(-1, 1):
                _set32_sym(g, 15 + dx, 29 + dy, "S" if dy < 0 else "J")

    for dy in range(-2, 3):
        for dx in range(-2, 1):
            if abs(dx) + abs(dy) <= 2:
                code = "S" if (dx == 0 and dy == -1) else ("J" if abs(dx) + abs(dy) <= 1 else ("T" if dy <= 0 else "k"))
                _set32_sym(g, 15 + dx, 17 + dy, code)

    _set32_sym(g, 15, 24, "J")
    _set32_sym(g, 15, 25, "j")
    return g


def _build_32_shield(seed: int = 0, params: Optional[SilhouetteParams] = None) -> List[List[str]]:
    """Native 32x32 parametric shield (heater, kite, round buckler, notched tower)."""
    p = params or derive_silhouette_params("shield", seed)
    g = _make_grid32()

    if p.primary_style == 2:
        # Circular round buckler shield
        cx, cy, rad_out = 15.5, 15.5, 11.2
        for y in range(4, 28):
            for x in range(4, 16):
                dist = math.hypot(x - cx, y - cy)
                if dist > rad_out:
                    continue
                if dist >= rad_out - 1.2:
                    code = "T" if y < 15 else "C"
                elif dist >= rad_out - 2.3:
                    code = "C" if y < 17 else "c"
                elif dist <= 3.2:
                    code = "S" if (y < 15 and x < 15) else ("J" if dist <= 2.2 else "k")
                else:
                    code = "E" if (y < 14 and x < 12) else ("B" if y < 20 else "F")
                _set32_sym(g, x, y, code)
        for rx, ry in ((15, 5), (6, 15), (9, 9), (9, 22)):
            _set32_sym(g, rx, ry, "T")
        return g

    if p.primary_style == 1:
        # Elongated tall kite shield (y=2..30)
        for y in range(2, 31):
            if y == 2:
                x_lo = 11
            elif y <= 8:
                x_lo = 8
            else:
                t = (y - 8) / 22.0
                x_lo = int(round(8 + 7.2 * (t ** 1.15)))
            for x in range(x_lo, 16):
                is_outer = (y in (2, 30)) or (x == x_lo)
                is_inner = (y in (3, 29)) or (x == x_lo + 1)
                if is_outer:
                    code = "T" if y < 15 else "C"
                elif is_inner:
                    code = "C" if y < 18 else "c"
                elif x == 15 or y in (11, 12):
                    code = "S" if y < 13 else ("J" if y < 18 else "T")
                else:
                    code = "E" if (y < 14 and x < 12) else ("B" if y < 22 else "F")
                _set32_sym(g, x, y, code)
        return g

    if p.primary_style == 3:
        # Wide notched rectangular tower shield with corner spikes
        for y in range(3, 29):
            if y in (8, 9, 10, 11):
                x_lo = 6
            elif y in (3, 28):
                x_lo = 5
            else:
                x_lo = 4
            for x in range(x_lo, 16):
                is_outer = (y in (3, 28)) or (x == x_lo)
                is_inner = (y in (4, 27)) or (x == x_lo + 1)
                if is_outer:
                    code = "T" if y < 15 else "C"
                elif is_inner:
                    code = "C" if y < 18 else "c"
                elif abs((15 - x) - abs(y - 15)) <= 1 and y >= 9 and y <= 21:
                    code = "J" if y <= 15 else "j"
                else:
                    code = "E" if (y < 13 and x < 11) else ("B" if y < 21 else "F")
                _set32_sym(g, x, y, code)
        for sx, sy in ((3, 2), (4, 2), (3, 29), (4, 29), (15, 1), (15, 2)):
            _set32_sym(g, sx, sy, "T")
        return g

    # Classic heater shield (primary_style == 0)
    for y in range(4, 29):
        if y == 4:
            x_lo = 8
        elif y <= 15:
            x_lo = 6
        else:
            t = (y - 15) / 13.0
            x_lo = int(round(6 + 9.0 * (t ** 1.25)))
        for x in range(x_lo, 16):
            is_outer = (y == 4) or (x == x_lo) or (y == 28)
            is_inner = (y == 5) or (x == x_lo + 1) or (y == 27)
            if is_outer:
                code = "T" if y < 14 else "C"
            elif is_inner:
                code = "C" if y < 17 else "c"
            else:
                if x == 15:
                    code = "E" if y < 16 else "B"
                elif y <= 10 and x <= 11:
                    code = "S" if (y <= 7 and x <= 9) else "E"
                elif y <= 17:
                    code = "E" if x <= 11 else "B"
                else:
                    code = "B" if x <= 12 else "F"
            _set32_sym(g, x, y, code)

    for rx, ry in ((8, 6), (8, 14), (11, 22)):
        _set32_sym(g, rx, ry, "T")

    cy = 14
    for y in range(8, 21):
        for x in range(10, 16):
            dx = 15 - x
            dy = abs(y - cy)
            on_cross = (dx <= 1 and dy <= 5) or (dy <= 1 and dx <= 4)
            on_diag = (dx == dy) and dx <= 3
            if on_cross or on_diag:
                if dx + dy <= 1:
                    code = "S" if y <= cy else "J"
                elif dx + dy <= 3:
                    code = "J" if y <= cy else "j"
                else:
                    code = "T" if y < cy else "k"
                _set32_sym(g, x, y, code)
    return g


def _build_32_pickaxe(seed: int = 0, params: Optional[SilhouetteParams] = None) -> List[List[str]]:
    """Native 32x32 parametric mining / battle pickaxe."""
    p = params or derive_silhouette_params("pickaxe", seed)
    g = _make_grid32()

    def set_diag_sym(x: int, y: int, code_l: str, code_r: Optional[str] = None) -> None:
        _set32(g, x, y, code_l)
        _set32(g, 31 - y, 31 - x, code_r if code_r is not None else code_l)

    for i in range(18):
        sx, sy = 4 + i, 27 - i
        is_band = i in (0, 1, 7, 14, 16, 17)
        c_main = "T" if is_band else ("G" if i % 2 == 0 else "g")
        c_side_hi = "C" if is_band else "G"
        c_side_lo = "c" if is_band else "g"
        _set32(g, sx, sy, c_main)
        set_diag_sym(sx, sy - 1, c_side_hi, c_side_lo)

    # Pommel (accent_style)
    if p.accent_style == 1:
        _line32(g, 4, 27, 2, 29, "T")
        _set32(g, 3, 27, "P")
        _set32(g, 4, 28, "p")
    elif p.accent_style == 2:
        _line32(g, 4, 27, 2, 25, "T")
        _set32(g, 2, 26, "C")
        _set32(g, 4, 28, "p")
    elif p.accent_style == 3:
        for k in range(-2, 3):
            _set32(g, 3 + k, 28 + k, "T" if k <= 0 else "C")
        _set32(g, 4, 27, "J")
    else:
        _set32(g, 3, 28, "P")
        _set32(g, 4, 28, "p")
        _set32(g, 3, 27, "T")
        _set32(g, 4, 27, "J")

    # Hub (secondary_style)
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if abs(dx) + abs(dy) <= 2:
                _set32(g, 21 + dx, 10 + dy, "T" if (dx + dy) < 0 else "C")
    if p.secondary_style == 1:
        _line32(g, 22, 8, 25, 5, "T")
        _set32(g, 23, 6, "S")
        _set32(g, 25, 6, "C")
    elif p.secondary_style == 2:
        _line32(g, 22, 9, 27, 4, "S")
        _line32(g, 23, 9, 27, 5, "E")
    elif p.secondary_style == 3:
        for dx, dy in ((-3, -1), (-3, 0), (3, 0), (3, 1), (-1, -3), (1, 3)):
            _set32(g, 21 + dx, 10 + dy, "T")
    _set32(g, 21, 9, "S")
    _set32(g, 21, 10, "J")
    _set32(g, 22, 10, "j")
    _set32(g, 21, 11, "k")

    # Head profile (primary_style)
    if p.primary_style == 1:
        # War-pick hammer: blunt heavy square hammer poll on upper-left + piercing war spike on lower-right
        for y in range(3, 11):
            for x in range(8, 17):
                if (x - 8) + (10 - y) < 2:
                    continue
                if y == 3 or x == 8:
                    code = "T" if x < 13 else "S"
                elif y == 10 or x == 16:
                    code = "c"
                else:
                    code = "E" if y <= 6 else ("B" if x <= 13 else "F")
                _set32(g, x, y, code)
        _line32(g, 16, 7, 20, 8, "E")
        _line32(g, 16, 8, 20, 9, "B")
        for step in range(28):
            t = step / 27.0
            x_out = 23.8 + 4.4 * (t ** 1.5) - 3.0 * math.sin(t * math.pi)
            y_out = 11.2 + 16.5 * t
            thick = 3.6 * (1.0 - 0.85 * (t ** 1.2))
            for k in range(4):
                u = k / 3.0
                px = int(round(x_out - u * thick))
                py = int(round(y_out - u * 0.6))
                code = "S" if u < 0.25 else ("E" if u < 0.55 else "F")
                _set32(g, px, py, code)
    elif p.primary_style == 2:
        # Wide faceted crystal bearded pickaxe blades
        for step in range(28):
            t = step / 27.0
            x_out = 20.5 - 15.8 * t
            y_out = 6.2 - 3.8 * math.sin(t * math.pi) + 6.5 * (t ** 1.5)
            thick = 5.0 * (1.0 - 0.55 * (t ** 1.4))
            for k in range(6):
                u = k / 5.0
                px = int(round(x_out + u * 1.1))
                py = int(round(y_out + u * thick))
                if u < 0.22:
                    cl, cr = "S", "E"
                elif u < 0.50:
                    cl, cr = "E", "B"
                elif u < 0.78:
                    cl, cr = "J" if step in (8, 14, 20) else "B", "F"
                else:
                    cl, cr = "F", "F"
                set_diag_sym(px, py, cl, cr)
    elif p.primary_style == 3:
        # Double-hooked grappling claws with inward barbs
        for step in range(28):
            t = step / 27.0
            x_out = 20.5 - 14.2 * t + 3.4 * (t ** 3)
            y_out = 6.8 - 4.2 * math.sin(t * math.pi) + 8.8 * (t ** 1.8)
            thick = 3.0 * (1.0 - 0.72 * (t ** 1.2))
            for k in range(4):
                u = k / 3.0
                px = int(round(x_out + u * 0.8))
                py = int(round(y_out + u * thick))
                cl = "S" if u < 0.25 else ("E" if u < 0.6 else "F")
                cr = "E" if u < 0.25 else ("B" if u < 0.6 else "F")
                set_diag_sym(px, py, cl, cr)
        set_diag_sym(10, 12, "T", "C")
        set_diag_sym(11, 13, "J", "j")
    else:
        for step in range(28):
            t = step / 27.0
            x_out = 20.5 - 15.0 * t
            y_out = 7.2 - 3.6 * math.sin(t * math.pi) + 4.4 * (t ** 1.6)
            thick = 3.2 * (1.0 - 0.78 * (t ** 1.3))
            for k in range(4):
                u = k / 3.0
                px = int(round(x_out + u * 0.8))
                py = int(round(y_out + u * thick))
                if u < 0.25:
                    cl, cr = ("S" if t < 0.65 else "E"), ("E" if t < 0.65 else "B")
                elif u < 0.60:
                    cl, cr = "E", "B"
                else:
                    cl, cr = ("B" if (step // 4 + seed) % 2 == 0 else "F"), "F"
                set_diag_sym(px, py, cl, cr)
    return g


def _build_32_axe(seed: int = 0, params: Optional[SilhouetteParams] = None) -> List[List[str]]:
    """Native 32x32 parametric RPG battleaxe / labrys / halberd / executioner axe."""
    p = params or derive_silhouette_params("axe", seed)
    g = _make_grid32()

    # Diagonal wrapped war-axe handle from (4, 27) to (23, 8)
    for i in range(20):
        sx, sy = 4 + i, 27 - i
        is_band = i in (0, 1, 7, 13, 18, 19)
        _set32(g, sx, sy, "T" if is_band else ("G" if i % 2 == 0 else "g"))
        _set32(g, sx + 1, sy, "c" if is_band else "g")
        _set32(g, sx, sy - 1, "C" if is_band else "G")

    # Pommel (accent_style)
    if p.accent_style == 1:
        for dx, dy in ((-2, 0), (-2, 1), (-2, 2), (-1, 2), (0, 2)):
            _set32(g, 4 + dx, 27 + dy, "T" if dx < 0 else "C")
    elif p.accent_style == 2:
        _line32(g, 4, 27, 2, 29, "T")
        _set32(g, 3, 28, "P")
    elif p.accent_style == 3:
        for k in range(-2, 3):
            _set32(g, 4 + k, 27 + k, "T" if k <= 0 else "C")
    else:
        _set32(g, 3, 28, "P")
        _set32(g, 4, 28, "p")
        _set32(g, 4, 27, "J")

    # Socket collar at (20, 11)
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if abs(dx) + abs(dy) <= 2:
                _set32(g, 20 + dx, 11 + dy, "T" if (dx + dy) < 0 else "C")
    _set32(g, 20, 10, "S")
    _set32(g, 20, 11, "J")

    # Blade head (primary_style)
    if p.primary_style == 1:
        # Double-bitted labrys greataxe (symmetric twin broad blades on both sides of shaft)
        for step in range(24):
            t = step / 23.0
            ang = math.radians(110.0 + 135.0 * t)
            for r_step in range(8):
                u = r_step / 7.0
                rad = 4.2 + 7.2 * u
                lx = int(round(19.5 + rad * math.cos(ang)))
                ly = int(round(11.5 - rad * math.sin(ang)))
                code = "S" if u > 0.82 else ("E" if u > 0.55 else ("B" if u > 0.25 else "F"))
                _set32(g, lx, ly, code)
                _set32(g, 31 - ly, 31 - lx, "E" if code == "S" else ("B" if code == "E" else "F"))
    elif p.primary_style == 2:
        # Halberd cleaver: tall vertical cleaver head + spear pike extending to (28, 3)
        _line32(g, 22, 9, 28, 3, "S")
        _line32(g, 23, 9, 28, 4, "E")
        _line32(g, 22, 8, 27, 3, "S")
        for y in range(4, 17):
            x_lo = 8 if 6 <= y <= 14 else 10
            x_hi = 18 - max(0, (y - 12))
            for x in range(x_lo, x_hi + 1):
                if x == x_lo:
                    code = "S" if y <= 11 else "E"
                elif x == x_lo + 1:
                    code = "E"
                elif y in (4, 16):
                    code = "T" if y == 4 else "C"
                elif x >= x_hi - 1:
                    code = "F"
                else:
                    code = "B" if (x + y) % 3 != 0 else "E"
                _set32(g, x, y, code)
        _line32(g, 21, 12, 27, 16, "T")
        _line32(g, 21, 13, 26, 16, "C")
    elif p.primary_style == 3:
        # Executioner crescent axe with deeply sweeping hooked lower beard
        for deg in range(95, 255, 3):
            rad_a = math.radians(deg)
            for s_i in range(8):
                u = s_i / 7.0
                r_cur = 5.2 + 7.4 * u
                px = int(round(18.5 + r_cur * math.cos(rad_a)))
                py = int(round(13.5 - r_cur * math.sin(rad_a)))
                code = "S" if u > 0.85 else ("E" if u > 0.58 else ("J" if (u < 0.20 and deg % 30 == 0) else ("B" if u > 0.25 else "F")))
                _set32(g, px, py, code)
        _line32(g, 21, 10, 26, 13, "T")
    else:
        # Bearded battleaxe (broad curved front blade + rear spike)
        for deg in range(118, 232, 3):
            rad_a = math.radians(deg)
            for s_i in range(8):
                u = s_i / 7.0
                r_cur = 3.8 + 7.8 * u
                px = int(round(19.5 + r_cur * math.cos(rad_a)))
                py = int(round(11.5 - r_cur * math.sin(rad_a)))
                if u > 0.84:
                    code = "S" if deg < 185 else "E"
                elif u > 0.55:
                    code = "E" if deg < 195 else "B"
                elif u > 0.25:
                    code = "B"
                else:
                    code = "F"
                _set32(g, px, py, code)
        _line32(g, 22, 11, 27, 14, "T")
        _line32(g, 21, 12, 26, 15, "C")
    return g


def _build_32_key(seed: int = 0, params: Optional[SilhouetteParams] = None) -> List[List[str]]:
    """Native 32x32 parametric mythic crate key."""
    p = params or derive_silhouette_params("key", seed)
    g = _make_grid32()
    cx, cy = 9, 22

    # Bow style (primary_style)
    if p.primary_style == 1:
        # Circular hollow ring bow with outer studs
        for y in range(cy - 6, cy + 7):
            for x in range(cx - 6, cx + 7):
                d = math.hypot(x - cx, y - cy)
                if 3.6 <= d <= 6.2:
                    code = "S" if (d > 5.1 and y <= cy) else ("E" if x <= cx else ("B" if y <= cy else "F"))
                    _set32(g, x, y, code)
        for sx, sy in ((cx, cy - 7), (cx, cy + 7), (cx - 7, cy)):
            _set32(g, sx, sy, "T")
    elif p.primary_style == 2:
        # Trefoil 3-lobe clover bow
        for lcx, lcy in ((cx - 3, cy - 2), (cx + 2, cy + 3), (cx - 3, cy + 3)):
            for dy in range(-3, 4):
                for dx in range(-3, 4):
                    d = math.hypot(dx, dy)
                    if 1.4 <= d <= 3.3:
                        _set32(g, lcx + dx, lcy + dy, "S" if (dx + dy < 0 and d > 2.2) else ("E" if d > 2.2 else "B"))
        _set32(g, cx, cy, "J")
    elif p.primary_style == 3:
        # Winged crown bow
        for y in range(cy - 5, cy + 6):
            for x in range(cx - 5, cx + 6):
                d = abs(x - cx) + abs(y - cy)
                if 3 <= d <= 5:
                    _set32(g, x, y, "T" if y <= cy else "C")
        _line32(g, 3, 15, 7, 19, "S")
        _line32(g, 2, 17, 6, 20, "E")
        _line32(g, 11, 25, 16, 29, "C")
        _line32(g, 10, 26, 14, 30, "c")
        _set32(g, cx, cy, "S")
        _set32(g, cx + 1, cy, "J")
    else:
        for y in range(cy - 6, cy + 7):
            for x in range(cx - 6, cx + 7):
                d = abs(x - cx) + abs(y - cy)
                if 4 <= d <= 6:
                    if d == 6:
                        code = "S" if (x - cx + y - cy) < 0 else ("E" if y <= cy else "F")
                    elif d == 5:
                        code = "E" if (x <= cx and y <= cy) else "B"
                    else:
                        code = "T" if y <= cy else "c"
                    _set32(g, x, y, code)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if abs(dx) + abs(dy) <= 2:
                    code = "S" if (dx <= 0 and dy <= 0 and abs(dx) + abs(dy) <= 1) else ("J" if dy <= 0 else "k")
                    _set32(g, cx + dx, cy + dy, code)

    # Fluted diagonal shaft
    for i in range(15):
        sx, sy = 13 + i, 18 - i
        is_ring = i in (0, 1, 5)
        _set32(g, sx, sy, "T" if is_ring else "S")
        _set32(g, sx + 1, sy, "C" if is_ring else "E")
        _set32(g, sx + 1, sy + 1, "c" if is_ring else "B")
        _set32(g, sx + 2, sy + 1, "F")

    # Teeth pattern (secondary_style)
    if p.secondary_style == 1:
        for base_x, base_y, tlen in ((26, 5, 4), (23, 8, 3), (20, 11, 4)):
            for k in range(1, tlen + 1):
                _set32(g, base_x + k, base_y + k, "E" if k <= 2 else "B")
    elif p.secondary_style == 2:
        # Stepped L-bit
        for k in range(1, 6):
            _set32(g, 25 + k, 6 + k, "E" if k <= 2 else "B")
            _set32(g, 24 + k, 7 + k, "B" if k <= 3 else "F")
        _line32(g, 28, 12, 23, 17, "T")
        _line32(g, 27, 12, 23, 16, "C")
    elif p.secondary_style == 3:
        # Double-sided ward teeth on both sides of shaft
        for k in range(1, 5):
            _set32(g, 25 + k, 6 + k, "E" if k <= 2 else "B")
            _set32(g, 24 - k, 7 - k, "S" if k <= 2 else "E")
        for k in range(1, 4):
            _set32(g, 21 + k, 10 + k, "B")
            _set32(g, 20 - k, 11 - k, "E")
    else:
        for k in range(1, 5):
            _set32(g, 25 + k, 6 + k, "E" if k <= 2 else "B")
            _set32(g, 24 + k, 7 + k, "B" if k <= 2 else "F")
        _set32(g, 28, 10, "T")
        for k in range(1, 4):
            _set32(g, 21 + k, 10 + k, "E" if k == 1 else "B")
            _set32(g, 20 + k, 11 + k, "F")
    return g


def _build_32_gem(seed: int = 0, params: Optional[SilhouetteParams] = None) -> List[List[str]]:
    """Native 32x32 parametric RPG relic crystal shard."""
    p = params or derive_silhouette_params("gem", seed)
    g = _make_grid32()

    if p.primary_style == 2:
        # Wide hex emerald-cut flat-topped tablet crystal
        for y in range(5, 25):
            if y <= 8:
                half_w = 6 + (y - 5) * 2
            elif y >= 21:
                half_w = 6 + (24 - y) * 2
            else:
                half_w = 11
            for x in range(16 - half_w, 16 + half_w):
                dx = x - 15.5
                dy = y - 14.5
                if abs(dx) >= half_w - 1.5 or y in (5, 24):
                    code = "S" if (dx < 0 or y <= 7) else "k"
                elif abs(dx) <= 4.5 and abs(dy) <= 4.5:
                    code = "S" if (dx < 0 and dy < 0) else "J"
                else:
                    code = "J" if dx < 0 else "j"
                _set32(g, x, y, code)
    elif p.primary_style == 3:
        # Tri-spire crown: 3 tall slender crystal needles
        spires = [(15, 2, 26, 4), (7, 8, 24, 3), (24, 7, 24, 3)]
        for scx, y0, y1, max_hw in spires:
            for y in range(y0, y1 + 1):
                frac = (y - y0) / max(1.0, float(y1 - y0))
                hw = max(1, int(round(max_hw * math.sin(frac * math.pi * 0.85))))
                for x in range(scx - hw, scx + hw + 1):
                    code = "S" if x < scx else ("J" if x == scx else ("j" if y < (y0 + y1) // 2 else "k"))
                    _set32(g, x, y, code)
    else:
        # Classic lozenge (style 0) or twin-spur cluster (style 1)
        for y in range(3, 25):
            if y <= 13:
                half_w = max(1, int(round((y - 2) * 0.85)))
            else:
                half_w = max(1, int(round((25 - y) * 0.85)))
            for x in range(16 - half_w, 16 + half_w):
                dx = x - 15.5
                dy = y - 13.5
                if abs(dx) >= half_w - 1.2 and y <= 14:
                    code = "S" if dx < 0 else "J"
                elif dx < -1.5 and dy < 0:
                    code = "S" if (y <= 9 and dx > -4.5) else "J"
                elif dx < 2.0 and dy < 2.0:
                    code = "J" if (dx + dy) < 0 else "j"
                elif dx >= 2.0:
                    code = "k" if dy > 0 else "j"
                else:
                    code = "j" if dy < 4 else "k"
                _set32(g, x, y, code)
        if p.primary_style == 1:
            for y in range(8, 22):
                w_s = max(1, 4 - abs(y - 15) // 2)
                for dx in range(w_s):
                    _set32(g, 4 + dx, y, "S" if dx == 0 else "J")
                    _set32(g, 27 - dx, y, "j" if dx == 0 else "k")

    # Mount style (accent_style)
    if p.accent_style == 1:
        # Raw floating crystal (tapered tip, no metal claw mount)
        for y in range(24, 29):
            hw = max(1, 29 - y)
            for x in range(16 - hw, 16 + hw):
                _set32(g, x, y, "J" if x < 16 else "k")
    elif p.accent_style == 2:
        # Wide gilded collar pedestal
        for y in range(23, 29):
            hw = 9 if y in (24, 25) else (7 if y == 23 else 5)
            for x in range(16 - hw, 16 + hw):
                _set32(g, x, y, "T" if y == 23 else ("C" if x < 16 else "c"))
    else:
        for y in range(17, 29):
            half_w = max(1, int(round((29 - y) * 0.72)))
            if y <= 23:
                for offset in (0, 1):
                    _set32(g, 15 - half_w - offset, y, "T" if offset == 0 else "C")
                    _set32(g, 16 + half_w + offset, y, "C" if offset == 0 else "c")
            else:
                for x in range(16 - half_w, 16 + half_w):
                    _set32(g, x, y, "T" if x < 15 else ("C" if y < 27 else "c"))
    return g


def _build_32_badge(seed: int = 0, params: Optional[SilhouetteParams] = None) -> List[List[str]]:
    """Native 32x32 parametric guild crest / wreath / starburst / royal seal."""
    p = params or derive_silhouette_params("badge", seed)
    g = _make_grid32()

    if p.primary_style == 1:
        # Circular laurel wreath medallion with twin swallowtail ribbons below
        cx, cy = 15.5, 13.5
        for y in range(3, 25):
            for x in range(5, 16):
                dist = math.hypot(x - cx, y - cy)
                if dist > 10.2:
                    continue
                if dist >= 8.2:
                    code = "T" if (y + x) % 2 == 0 else "C"
                elif dist >= 7.0:
                    code = "c"
                else:
                    code = "E" if (y < 12 and x < 13) else ("B" if y < 18 else "F")
                _set32_sym(g, x, y, code)
        for y in range(23, 30):
            for x in range(9, 13):
                if y == 29 and x in (10, 11):
                    continue
                _set32_sym(g, x, y, "T" if x == 9 else "C")
    elif p.primary_style == 2:
        # 8-point radiating starburst seal
        cx, cy = 15.5, 15.5
        for y in range(2, 30):
            for x in range(2, 16):
                dx = abs(x - cx)
                dy = abs(y - cy)
                ang = math.atan2(dy, dx)
                rad_lim = 8.5 + 4.8 * abs(math.cos(4.0 * ang))
                dist = math.hypot(dx, dy)
                if dist > rad_lim:
                    continue
                if dist >= rad_lim - 1.5:
                    code = "T" if y < 16 else "C"
                elif dist >= rad_lim - 2.6:
                    code = "C" if y < 18 else "c"
                else:
                    code = "E" if y < 15 else "B"
                _set32_sym(g, x, y, code)
    elif p.primary_style == 3:
        # Crowned royal shield seal
        for bx, ty in ((9, 2), (12, 3), (15, 1)):
            _line32(g, bx, 6, bx, ty, "T")
            _line32(g, 31 - bx, 6, 31 - bx, ty, "C")
            _set32_sym(g, bx, ty, "J")
        for y in range(6, 29):
            x_lo = 6 if y <= 17 else int(round(6 + 9.0 * ((y - 17) / 11.0)))
            for x in range(x_lo, 16):
                if x == x_lo or y in (6, 28):
                    code = "T" if y < 16 else "C"
                elif x == x_lo + 1 or y == 7:
                    code = "C" if y < 18 else "c"
                else:
                    code = "E" if y < 14 else ("B" if y < 22 else "F")
                _set32_sym(g, x, y, code)
    else:
        for y in range(9, 20):
            x_lo = 3 if y in (10, 11, 12) else (4 if y in (9, 13, 14) else (5 if y <= 16 else 6))
            for x in range(x_lo, 9):
                if y in (12, 15):
                    code = "F"
                elif y <= 11:
                    code = "S" if x <= x_lo + 1 else "E"
                elif y <= 15:
                    code = "E" if x <= x_lo + 2 else "B"
                else:
                    code = "B" if x <= x_lo + 1 else "F"
                _set32_sym(g, x, y, code)

        for y in range(4, 28):
            for x in range(7, 16):
                if (x - 7) + (y - 4) < 4 or (x - 7) + (27 - y) < 4:
                    continue
                on_outer = x == 7 or y in (4, 27) or (x - 7) + (y - 4) == 4 or (x - 7) + (27 - y) == 4
                on_inner = x == 8 or y in (5, 26) or (x - 7) + (y - 4) == 5 or (x - 7) + (27 - y) == 5
                if on_outer:
                    code = "T" if y < 15 else "C"
                elif on_inner:
                    code = "C" if y < 17 else "c"
                else:
                    code = "E" if (y < 13 and x < 13) else ("B" if y < 20 else "F")
                _set32_sym(g, x, y, code)

    # Central glowing diamond core
    cy_core = 13 if p.primary_style == 1 else 15
    for dy in range(-4, 5):
        for dx in range(-4, 1):
            dist = abs(dx) + abs(dy)
            if dist <= 4:
                if dist == 4:
                    code = "T" if dy <= 0 else "c"
                elif dist <= 2 and dy <= 0:
                    code = "S" if (dx == 0 and dy == -1) else "J"
                else:
                    code = "j" if dy <= 1 else "k"
                _set32_sym(g, 15 + dx, cy_core + dy, code)
    return g


def build_native_32_grid(
    archetype: str,
    seed: int = 0,
    variant_params: Optional[Mapping[str, Any]] = None,
) -> Optional[List[List[str]]]:
    key = archetype.lower().strip()
    key = ARCHETYPE_ALIASES.get(key, key)
    params = derive_silhouette_params(key, seed, overrides=variant_params)
    if key == "sword":
        return _build_32_sword(seed, params=params)
    if key == "scythe":
        return _build_32_scythe(seed, params=params)
    if key == "wand":
        return _build_32_staff(seed, params=params)
    if key == "axe":
        return _build_32_axe(seed, params=params)
    if key == "chestplate":
        return _build_32_chestplate(seed, params=params)
    if key == "boss_icon":
        return _build_32_boss_icon(seed, params=params)
    if key == "crate_icon":
        return _build_32_crate_icon(seed, params=params)
    if key == "totem":
        return _build_32_totem(seed, params=params)
    if key == "shield":
        return _build_32_shield(seed, params=params)
    if key == "pickaxe":
        return _build_32_pickaxe(seed, params=params)
    if key == "key":
        return _build_32_key(seed, params=params)
    if key == "gem":
        return _build_32_gem(seed, params=params)
    if key == "badge":
        return _build_32_badge(seed, params=params)
    return None


class SpriteSynthesizer:
    """Synthesizes crisp 16x16 and 32x32 Minecraft pixel-art sprites with Oklab shading."""

    def __init__(self, palette_engine: Optional[OklabPaletteEngine] = None) -> None:
        self.engine = palette_engine or OklabPaletteEngine()

    def _resolve_archetype(self, archetype: str) -> str:
        key = archetype.lower().strip()
        key = ARCHETYPE_ALIASES.get(key, key)
        if key not in SPRITE_TEMPLATES_16:
            valid = ", ".join(sorted(list(SPRITE_TEMPLATES_16.keys()) + list(ARCHETYPE_ALIASES.keys())))
            raise KeyError(f"Unknown sprite archetype '{archetype}'. Available: {valid}")
        return key

    _DIAGONAL_ARCHETYPES: frozenset[str] = frozenset(
        {"sword", "pickaxe", "axe", "wand", "staff", "scythe"}
    )

    @staticmethod
    def _code_material_group(code: str) -> str:
        if code in ("S", "E", "B", "F"):
            return "primary"
        if code in ("T", "C", "c", "D", "P", "p"):
            return "accent"
        if code in ("G", "g"):
            return "grip"
        if code in ("J", "j", "k"):
            return "gem"
        return "none"

    def _map_code_to_color(
        self,
        code: str,
        ramps: Mapping[str, List[Tuple[int, int, int]]],
        light_bias: float,
    ) -> Tuple[int, int, int]:
        primary = ramps["primary"]
        accent = ramps["accent"]
        gem = ramps["gem"]
        grip = ramps["grip"]

        def pick(ramp: List[Tuple[int, int, int]], frac: float, cap_idx: Optional[int] = None) -> Tuple[int, int, int]:
            hi = float(len(ramp) - 1 if cap_idx is None else min(cap_idx, len(ramp) - 1))
            idx = int(round(clamp(frac * hi + light_bias, 0.0, hi)))
            return ramp[idx]

        # Primary blade/body (6 stops: 0..4 non-specular, 5 reserved strictly for isolated glints)
        p_cap = max(0, len(primary) - 2)
        if code == "S":
            return primary[p_cap]
        if code == "E":
            return pick(primary, 0.90, cap_idx=p_cap)
        if code == "B":
            return pick(primary, 0.52, cap_idx=p_cap)
        if code == "F":
            return pick(primary, 0.14, cap_idx=p_cap)
        if code == "T":
            return pick(accent, 0.96)
        if code == "C":
            return pick(accent, 0.68)
        if code == "c":
            return pick(accent, 0.34)
        if code == "D":
            return pick(accent, 0.08)
        if code == "P":
            return pick(accent, 0.80)
        if code == "p":
            return pick(accent, 0.24)
        if code == "G":
            return pick(grip, 0.78)
        if code == "g":
            return pick(grip, 0.28)
        if code == "J":
            return pick(gem, 0.95)
        if code == "j":
            return pick(gem, 0.52)
        if code == "k":
            return pick(gem, 0.10)
        return pick(primary, 0.50, cap_idx=p_cap)

    def _expand_16_to_32(self, grid16: List[str]) -> List[List[str]]:
        """Refine 16x16 semantic grid into a beveled 32x32 pixel grid with crisp diagonals."""
        grid32: List[List[str]] = [["." for _ in range(32)] for _ in range(32)]
        for y in range(16):
            for x in range(16):
                c = grid16[y][x]
                if c == ".":
                    continue
                for dy in (0, 1):
                    for dx in (0, 1):
                        grid32[y * 2 + dy][x * 2 + dx] = c

        refined = [row[:] for row in grid32]
        for y in range(1, 31):
            for x in range(1, 31):
                if grid32[y][x] != ".":
                    continue
                up = grid32[y - 1][x]
                down = grid32[y + 1][x]
                left = grid32[y][x - 1]
                right = grid32[y][x + 1]
                if up != "." and left != "." and down == "." and right == "." and grid32[y - 1][x - 1] != ".":
                    refined[y][x] = up
                elif down != "." and right != "." and up == "." and left == "." and grid32[y + 1][x + 1] != ".":
                    refined[y][x] = down
        return refined

    def _render_base_interior(
        self,
        archetype: str,
        theme: str,
        size: int,
        seed: int,
        variant_params: Optional[Mapping[str, Any]] = None,
        theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, Dict[str, List[Tuple[int, int, int]]], List[Tuple[int, int, int]]]:
        arch = self._resolve_archetype(archetype)
        variants = SPRITE_TEMPLATES_16[arch]
        params = derive_silhouette_params(arch, seed, overrides=variant_params)
        grid16_raw = variants[params.primary_style % len(variants)]
        ramps = self.engine.build_rpg_material_ramps(theme, theme_registry=theme_registry)

        if size == 16:
            if seed >= len(variants) or variant_params:
                grid = _apply_16_silhouette_variant(grid16_raw, arch, params)
            else:
                grid = [list(row) for row in grid16_raw]
        elif size == 32:
            native32 = build_native_32_grid(arch, seed=seed, variant_params=variant_params)
            grid = native32 if native32 is not None else self._expand_16_to_32(grid16_raw)
        else:
            raise ValueError("Sprite size must be 16 or 32")

        primary = ramps["primary"]
        accent = ramps["accent"]
        grip = ramps["grip"]
        gem = ramps["gem"]
        ao_col = ramps["contact_ao"][0]

        rgba = np.zeros((size, size, 4), dtype=np.uint8)
        gem_mask = np.zeros((size, size), dtype=bool)
        metal_mask = np.zeros((size, size), dtype=bool)

        is_diag = arch in self._DIAGONAL_ARCHETYPES
        is_sym_pickaxe = (arch == "pickaxe" and size == 16 and seed == 0)
        glint_candidates: List[Tuple[float, int, int, str]] = []

        # Precompute material group grid for crisp 1px inter-material contact AO
        mat_grid = [[self._code_material_group(grid[y][x]) for x in range(size)] for y in range(size)]

        for y in range(size):
            for x in range(size):
                code = grid[y][x]
                if code == ".":
                    continue
                mat = mat_grid[y][x]

                # Deterministic pixel hash (symmetric along x+y=15 for 16x16 pickaxe seed=0)
                hx_coord, hy_coord = (x, y)
                if is_sym_pickaxe and (x + y > 15):
                    hx_coord, hy_coord = 15 - y, 15 - x
                grain_h = ((hx_coord * 73 + hy_coord * 139 + int(seed) * 31) & 15)

                if mat == "primary":
                    # Two-plane split bevel shading across spine/ridge (kills plastic gradients)
                    if is_diag:
                        # Spine runs along x + y = size - 1 (bottom-left to top-right)
                        d_spine = (x + y) - (size - 1)
                        # Check whether pixel sits strictly inside a multi-pixel blade body
                        diag_neighbors = 0
                        for ox, oy in ((-1, -1), (1, 1)):
                            nx_i, ny_i = x + ox, y + oy
                            if 0 <= nx_i < size and 0 <= ny_i < size and mat_grid[ny_i][nx_i] == "primary":
                                diag_neighbors += 1
                        if code == "F":
                            stop = 0 if d_spine >= 0 else 1
                        elif code == "S":
                            stop = 4
                            # Priority score favors sharp top-right tip / upper-left highlight edge
                            tip_score = float(x - y) - 0.5 * float(abs(d_spine))
                            glint_candidates.append((tip_score, x, y, "primary"))
                        elif code == "E":
                            if d_spine < 0:
                                stop = 4
                                if grain_h in (0, 1):
                                    tip_score = float(x - y) - 1.5
                                    glint_candidates.append((tip_score, x, y, "primary"))
                            elif d_spine == 0:
                                stop = 3
                            else:
                                stop = 2
                        else:
                            # Blade body 'B': crisp 1px dark spine/fuller dividing lit vs shaded plane
                            if d_spine == 0 and diag_neighbors >= 2:
                                stop = 1
                            elif d_spine < 0:
                                stop = 3 if grain_h >= 3 else 2
                            else:
                                stop = 2 if grain_h >= 5 else 1
                    else:
                        # Vertical/faceted two-plane split for shields, armor, icons, keys, badges
                        cx = (size - 1) * 0.5
                        cy = (size - 1) * 0.5
                        left_plane = float(x) < cx
                        top_plane = float(y) < cy
                        on_center_ridge = abs(float(x) - cx) <= 0.6
                        if code == "F":
                            stop = 0 if not left_plane else 1
                        elif code == "S":
                            stop = 4
                            glint_candidates.append((float(-y - x), x, y, "primary"))
                        elif code == "E":
                            stop = 4 if (left_plane or top_plane) else 2
                        else:
                            if on_center_ridge and size >= 16:
                                stop = 1 if (y % 2 == 0) else 2
                            elif left_plane and top_plane:
                                stop = 3 if grain_h >= 3 else 2
                            elif left_plane or top_plane:
                                stop = 2 if grain_h >= 4 else 3
                            else:
                                stop = 1 if grain_h < 12 else 0
                    # Subtle forged metal micro-texture nicks (never crosses stop 4)
                    if code == "B" and grain_h == 15:
                        stop = max(0, stop - 1)
                    rgb = primary[int(clamp(stop, 0, 4))]

                elif mat == "grip":
                    # Wrapped leather / aged chestnut shaft with alternating 2px wrap bands
                    wrap_step = 1 if size == 16 else 2
                    wrap_band = ((hx_coord + hy_coord) // wrap_step) & 1
                    if code == "G":
                        stop = 3 if wrap_band == 0 else 2
                    else:
                        stop = 1 if wrap_band == 0 else 0
                    if grain_h == 14 and stop > 0:
                        stop -= 1
                    rgb = grip[int(clamp(stop, 0, 3))]

                elif mat == "accent":
                    # Forged contrasting bronze/gold/iron guard, trim, pommel with directional bevel
                    lit_side = (x + y < size) if is_diag else (x < size // 2 or y < size // 2)
                    if code == "T":
                        stop = 3 if lit_side else 2
                    elif code in ("C", "P"):
                        stop = 2 if lit_side else 1
                        if lit_side and grain_h >= 12:
                            stop = 3
                    elif code in ("c", "p"):
                        stop = 1 if lit_side else 0
                    else:
                        stop = 0
                    rgb = accent[int(clamp(stop, 0, 3))]

                elif mat == "gem":
                    # Cut crystal stepped polygonal facets (high chroma, capped glint)
                    top_left = (x + y) <= (size - 1)
                    if code == "J":
                        stop = 2
                        glint_candidates.append((float(-y - x) + 10.0, x, y, "gem"))
                    elif code == "j":
                        stop = 1 if (top_left or ((x + y) & 1) == 0) else 0
                    else:
                        stop = 0
                    rgb = gem[int(clamp(stop, 0, 2))]

                else:
                    rgb = primary[2]

                rgba[y, x, 0] = rgb[0]
                rgba[y, x, 1] = rgb[1]
                rgba[y, x, 2] = rgb[2]
                rgba[y, x, 3] = 255
                if mat == "gem":
                    gem_mask[y, x] = True
                if code in ("S", "E", "B", "T", "C"):
                    metal_mask[y, x] = True

        # 1px dark contact AO where distinct materials join (forged assembly depth)
        ao_coords: List[Tuple[int, int]] = []
        for y in range(size):
            for x in range(size):
                mat = mat_grid[y][x]
                if mat == "none":
                    continue
                for dx, dy in ((-1, 0), (0, -1), (1, 0), (0, 1)):
                    nx_i, ny_i = x + dx, y + dy
                    if not (0 <= nx_i < size and 0 <= ny_i < size):
                        continue
                    nb_mat = mat_grid[ny_i][nx_i]
                    if nb_mat == "none" or nb_mat == mat:
                        continue
                    # Paint shadow on the lower/right side of material junctions or bezel under gems
                    if (dx < 0 or dy < 0) and mat != "gem":
                        ao_coords.append((x, y))
                        break
                    if nb_mat == "gem" and mat in ("accent", "primary") and (dx < 0 or dy < 0):
                        ao_coords.append((x, y))
                        break
        for ax, ay in ao_coords:
            rgba[ay, ax, 0] = ao_col[0]
            rgba[ay, ax, 1] = ao_col[1]
            rgba[ay, ax, 2] = ao_col[2]

        # Strictly cap isolated bright specular glints (L >= 0.86) to 1-3 px (16x16) or 2-4 px (32x32)
        max_glints = 2 if size == 16 else 4
        if glint_candidates:
            glint_candidates.sort(key=lambda item: (-item[0], item[2], item[1]))
            placed_glints: List[Tuple[int, int]] = []
            glint_rgb = primary[5]
            for _, gx, gy, _ in glint_candidates:
                if len(placed_glints) >= max_glints:
                    break
                # Keep glints crisp and isolated (never forming long white streaks)
                if len(placed_glints) >= 2 and any(abs(gx - px) + abs(gy - py) <= 1 for px, py in placed_glints):
                    continue
                rgba[gy, gx, 0] = glint_rgb[0]
                rgba[gy, gx, 1] = glint_rgb[1]
                rgba[gy, gx, 2] = glint_rgb[2]
                placed_glints.append((gx, gy))

        # Preserve exact diagonal symmetry (x, y) <-> (15-y, 15-x) for 16x16 pickaxe seed=0
        if is_sym_pickaxe:
            for y in range(16):
                for x in range(16):
                    if x + y < 15:
                        sx, sy = 15 - y, 15 - x
                        rgba[sy, sx] = rgba[y, x]
                        gem_mask[sy, sx] = gem_mask[y, x]
                        metal_mask[sy, sx] = metal_mask[y, x]

        palette_set: List[Tuple[int, int, int]] = []
        seen: set[Tuple[int, int, int]] = set()
        for rkey in ("primary", "accent", "grip", "gem", "contact_ao"):
            for col in ramps[rkey]:
                if col not in seen:
                    seen.add(col)
                    palette_set.append(col)

        return rgba, gem_mask, metal_mask, ramps, palette_set

    def _build_locked_selout(
        self,
        rgba_base: np.ndarray,
        ramps: Mapping[str, List[Tuple[int, int, int]]],
        symmetric_antidiag: bool = False,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Compute locked static hybrid RPG sel-out quantized to a compact 5-stop outline palette."""
        selout_static = self.engine.apply_selout(rgba_base, prune_corners=True)
        outline_mask = (selout_static[:, :, 3] > 128) & (rgba_base[:, :, 3] <= 128)

        # Compact 5-stop grounded outline palette: deep dark base + cool/lit hue-shifted contours
        selout_palette: List[Tuple[int, int, int]] = []
        seen: set[Tuple[int, int, int]] = set()
        prim_mid = ramps["primary"][2]
        acc_mid = ramps["accent"][2]
        grip_mid = ramps["grip"][1]
        for ref_rgb, ldot in (
            (prim_mid, -1.0),
            (prim_mid, 0.2),
            (prim_mid, 0.9),
            (acc_mid, 0.8),
            (grip_mid, -0.5),
        ):
            sc = self.engine.compute_selout_color(ref_rgb, ldot)
            if sc not in seen:
                seen.add(sc)
                selout_palette.append(sc)

        outline_only = np.zeros_like(selout_static)
        outline_only[outline_mask] = selout_static[outline_mask]
        quant_outline = self.engine.quantize_bayer_oklab(
            outline_only, selout_palette, matrix_size=4, strength=0.0
        )
        outline_rgb = quant_outline[:, :, :3].copy()

        if symmetric_antidiag:
            sz = rgba_base.shape[0]
            base_opaque = rgba_base[:, :, 3] > 128
            for y in range(sz):
                for x in range(sz):
                    if x + y < sz - 1:
                        sx, sy = sz - 1 - y, sz - 1 - x
                        if not base_opaque[sy, sx]:
                            outline_mask[sy, sx] = outline_mask[y, x]
                            outline_rgb[sy, sx] = outline_rgb[y, x]

        return outline_mask, outline_rgb

    def _render_single_frame(
        self,
        archetype: str,
        theme: str,
        size: int,
        seed: int,
        dither: float,
        shimmer_phase: Optional[float] = None,
        locked_selout: Optional[Tuple[np.ndarray, np.ndarray]] = None,
        variant_params: Optional[Mapping[str, Any]] = None,
        theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
    ) -> Image.Image:
        arch = self._resolve_archetype(archetype)
        is_sym_pickaxe = (arch == "pickaxe" and size == 16 and seed == 0)

        rgba_base, gem_mask, metal_mask, ramps, active_palette = self._render_base_interior(
            archetype,
            theme,
            size,
            seed,
            variant_params=variant_params,
            theme_registry=theme_registry,
        )

        # Compute locked static sel-out once so animated shimmer frames never flicker outlines.
        if locked_selout is None:
            outline_mask, outline_rgb = self._build_locked_selout(
                rgba_base, ramps, symmetric_antidiag=is_sym_pickaxe
            )
        else:
            outline_mask, outline_rgb = locked_selout

        rgba = rgba_base.copy()

        # Optional animated specular shimmer sweep + gem pulse, strictly quantized to Oklab palette.
        if shimmer_phase is not None:
            diag_pos = -0.35 + shimmer_phase * 1.70
            pulse = 0.5 + 0.5 * math.sin(shimmer_phase * 2.0 * math.pi)
            shimmer_palette = active_palette[:18]
            for y in range(size):
                for x in range(size):
                    if rgba[y, x, 3] == 0:
                        continue
                    u = (float(x) + float(size - 1 - y)) / float(2 * (size - 1))
                    dist = abs(u - diag_pos)
                    if metal_mask[y, x] and dist < 0.080:
                        boost = (1.0 - dist / 0.080) * 0.42
                        rgba[y, x, 0] = min(255, int(rgba[y, x, 0] * (1.0 - boost) + 236 * boost))
                        rgba[y, x, 1] = min(255, int(rgba[y, x, 1] * (1.0 - boost) + 232 * boost))
                        rgba[y, x, 2] = min(255, int(rgba[y, x, 2] * (1.0 - boost) + 220 * boost))
                    elif gem_mask[y, x]:
                        gboost = 0.24 * pulse
                        rgba[y, x, 0] = min(255, int(rgba[y, x, 0] * (1.0 - gboost) + 240 * gboost))
                        rgba[y, x, 1] = min(255, int(rgba[y, x, 1] * (1.0 - gboost) + 240 * gboost))
                        rgba[y, x, 2] = min(255, int(rgba[y, x, 2] * (1.0 - gboost) + 230 * gboost))
            rgba = self.engine.quantize_bayer_oklab(
                rgba,
                shimmer_palette,
                matrix_size=4,
                strength=dither if dither > 0.0 else 0.0,
            )
        elif dither > 0.0:
            rgba = self.engine.quantize_bayer_oklab(rgba, active_palette, matrix_size=4, strength=dither)

        rgba[outline_mask, 0] = outline_rgb[outline_mask, 0]
        rgba[outline_mask, 1] = outline_rgb[outline_mask, 1]
        rgba[outline_mask, 2] = outline_rgb[outline_mask, 2]
        rgba[outline_mask, 3] = 255
        return Image.fromarray(rgba, mode="RGBA")

    def generate_sprite(
        self,
        archetype: str,
        theme: str,
        size: int = 16,
        seed: int = 0,
        frames: int = 1,
        frametime: int = 3,
        dither: float = 0.0,
        variant_params: Optional[Mapping[str, Any]] = None,
        theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
    ) -> Tuple[Image.Image, Optional[Dict[str, Any]]]:
        if frames < 1:
            raise ValueError(f"Sprite --frames must be >= 1, got {frames}")
        if frametime < 1:
            raise ValueError(f"Sprite --frametime must be >= 1, got {frametime}")
        if dither < 0.0 or dither > 0.5:
            raise ValueError(f"Sprite --dither must be between 0.0 and 0.5, got {dither}")

        if frames == 1:
            img = self._render_single_frame(
                archetype,
                theme,
                size,
                seed,
                dither,
                shimmer_phase=None,
                variant_params=variant_params,
                theme_registry=theme_registry,
            )
            return img, None

        arch = self._resolve_archetype(archetype)
        is_sym_pickaxe = (arch == "pickaxe" and size == 16 and seed == 0)
        rgba_base, _, _, ramps, _ = self._render_base_interior(
            archetype,
            theme,
            size,
            seed,
            variant_params=variant_params,
            theme_registry=theme_registry,
        )
        locked = self._build_locked_selout(rgba_base, ramps, symmetric_antidiag=is_sym_pickaxe)

        strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
        for idx in range(frames):
            phase = float(idx) / float(frames)
            frame_img = self._render_single_frame(
                archetype,
                theme,
                size,
                seed,
                dither,
                shimmer_phase=phase,
                locked_selout=locked,
                variant_params=variant_params,
                theme_registry=theme_registry,
            )
            strip.paste(frame_img, (0, idx * size))

        mcmeta: Dict[str, Any] = {
            "animation": {
                "frametime": int(frametime),
                "interpolate": False,
                "frames": list(range(frames)),
            }
        }
        return strip, mcmeta

    def render_white_bento_spritesheet(
        self,
        items: Sequence[Dict[str, Any]],
        out_path: Path,
        title: str = "OmniRelics - Procedural Oklab Pixel-Art Asset Suite",
        subtitle: Optional[str] = None,
        cols: int = 4,
        namespace: str = "omnisamp",
        theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
    ) -> Path:
        """Composite a nearest-neighbor zoomed minimalist White Bento showcase sheet."""
        first_sz = items[0]["image"].width if items else 16
        zoom_factor = 8 if first_sz == 16 else max(1, 128 // first_sz)
        if subtitle is None:
            subtitle = (
                f"{first_sz}x{first_sz} Minecraft RPG Items | Jappa Hue-Shifted Oklab Ramps | "
                f"Directional Sel-Out | {zoom_factor}x Nearest Zoom"
            )
        zoom = 8
        card_w = 248
        card_h = 264
        gap = 18
        pad_x = 32
        header_h = 96
        footer_h = 44

        rows = (len(items) + cols - 1) // cols
        canvas_w = pad_x * 2 + cols * card_w + (cols - 1) * gap
        canvas_h = header_h + rows * card_h + (rows - 1) * gap + footer_h

        canvas = Image.new("RGBA", (canvas_w, canvas_h), (244, 244, 246, 255))
        draw = ImageDraw.Draw(canvas)

        font_title = _load_font(24, bold=True)
        font_sub = _load_font(13, bold=False)
        font_card_title = _load_font(14, bold=True)
        font_meta = _load_font(11, bold=False)

        draw.text((pad_x, 24), title, fill=(17, 17, 17, 255), font=font_title)
        draw.text((pad_x, 58), subtitle, fill=(102, 102, 102, 255), font=font_sub)

        for idx, item in enumerate(items):
            r = idx // cols
            c = idx % cols
            x0 = pad_x + c * (card_w + gap)
            y0 = header_h + r * (card_h + gap)
            x1 = x0 + card_w
            y1 = y0 + card_h

            # White Bento card with 1px neutral border
            draw.rounded_rectangle(
                [x0, y0, x1, y1],
                radius=12,
                fill=(255, 255, 255, 255),
                outline=(226, 228, 233, 255),
                width=1,
            )

            # Subtle neutral sprite preview stage inside card
            well_margin = 16
            well_h = 156
            wx0 = x0 + well_margin
            wy0 = y0 + well_margin
            wx1 = x1 - well_margin
            wy1 = wy0 + well_h
            draw.rounded_rectangle(
                [wx0, wy0, wx1, wy1],
                radius=8,
                fill=(242, 244, 248, 255),
                outline=(232, 235, 240, 255),
                width=1,
            )

            # Faint 16px architectural grid inside sprite stage
            for gx in range(wx0 + 16, wx1, 16):
                draw.line([(gx, wy0 + 1), (gx, wy1 - 1)], fill=(235, 238, 243, 255), width=1)
            for gy in range(wy0 + 16, wy1, 16):
                draw.line([(wx0 + 1, gy), (wx1 - 1, gy)], fill=(235, 238, 243, 255), width=1)

            sprite_img: Image.Image = item["image"]
            # If animated strip, crop first frame for static showcase
            frame_sz = sprite_img.width
            if sprite_img.height > frame_sz:
                sprite_frame = sprite_img.crop((0, 0, frame_sz, frame_sz))
            else:
                sprite_frame = sprite_img

            target_px = 128 if frame_sz == 16 else frame_sz * max(1, zoom // 2)
            zoomed = sprite_frame.resize((target_px, target_px), Image.Resampling.NEAREST)
            px = wx0 + (wx1 - wx0 - target_px) // 2
            py = wy0 + (wy1 - wy0 - target_px) // 2
            canvas.alpha_composite(zoomed, (px, py))

            # Animated tag badge (minimal monochrome pill)
            if (item.get("frames") or 1) > 1:
                pill_text = f"ANIM {item['frames']}F"
                pw = 58
                ph = 18
                px0 = wx1 - pw - 6
                py0 = wy0 + 6
                draw.rounded_rectangle(
                    [px0, py0, px0 + pw, py0 + ph],
                    radius=4,
                    fill=(255, 255, 255, 240),
                    outline=(210, 214, 222, 255),
                    width=1,
                )
                draw.text((px0 + 6, py0 + 3), pill_text, fill=(68, 68, 76, 255), font=font_meta)

            # Card title and metadata
            registry = theme_registry if theme_registry is not None else THEME_PRESETS
            draw.text(
                (x0 + 16, wy1 + 12),
                str(item.get("display_name") or item["id"]),
                fill=(17, 17, 17, 255),
                font=font_card_title,
            )
            item_theme = item.get("theme")
            if item_theme and item_theme in registry:
                theme_spec = registry[item_theme]
                arch_label = str(item.get("archetype") or "EXTERNAL").upper()
                meta_line = f"{theme_spec.display_name}  |  {arch_label}"
                draw.text((x0 + 16, wy1 + 32), meta_line, fill=(102, 102, 102, 255), font=font_meta)
                ramps = self.engine.build_theme_ramps(item_theme, stops=5, theme_registry=registry)
                swatches = ramps["primary"] + [ramps["accent"][3], ramps["gem"][3]]
            else:
                meta_line = f"External Art  |  {frame_sz}x{frame_sz}"
                draw.text((x0 + 16, wy1 + 32), meta_line, fill=(102, 102, 102, 255), font=font_meta)
                arr_s = np.array(sprite_frame.convert("RGBA"))
                vis_s = arr_s[arr_s[:, :, 3] > 128][:, :3]
                if len(vis_s) > 0:
                    uniq_s = np.unique(vis_s.reshape(-1, 3), axis=0)
                    step_s = max(1, len(uniq_s) // 7)
                    swatches = [tuple(int(v) for v in c) for c in uniq_s[::step_s][:7]]
                else:
                    swatches = []
            sy = wy1 + 54
            for s_idx, col in enumerate(swatches):
                sx = x0 + 16 + s_idx * 18
                draw.rounded_rectangle(
                    [sx, sy, sx + 13, sy + 13],
                    radius=3,
                    fill=(col[0], col[1], col[2], 255),
                    outline=(214, 217, 224, 255),
                    width=1,
                )

        footer_text = f"Generated by omni_pixelpack.py  |  {len(items)} Assets  |  Namespace: {namespace}"
        draw.text((pad_x, canvas_h - 28), footer_text, fill=(118, 122, 130, 255), font=font_meta)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.convert("RGB").save(out_path, format="PNG")
        return out_path


# ---------------------------------------------------------------------------
# 3. Programmatic Blockbench .bbmodel (ModelEngine v4 / BetterModel) Generator
# ---------------------------------------------------------------------------


def _det_uuid(seed_key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"omnisamp.bbmodel:{seed_key}"))


@dataclass
class CubePart:
    name: str
    bone_name: str
    from_xyz: List[float]
    to_xyz: List[float]
    origin: List[float]
    rotation: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    material: str = "primary"
    detail: str = "plain"
    is_hitbox: bool = False
    color_idx: int = 0
    uuid_str: str = ""
    inflate: float = 0.0
    cutout_profile: str = ""
    cutout_axis: str = ""
    cutout_flip_u: bool = False
    cutout_flip_v: bool = False
    cutout_emissive_tip: bool = False


@dataclass
class BoneNode:
    name: str
    origin: List[float]
    parent: Optional[str] = None
    rotation: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    color_idx: int = 0
    uuid_str: str = ""
    cubes: List[str] = field(default_factory=list)
    children: List[str] = field(default_factory=list)


class SkylinePacker:
    """Deterministic Skyline Bottom-Left-Min-Y 2D rectangle packer with horizon merging."""

    def __init__(self, width: int, height: int) -> None:
        self.width = int(width)
        self.height = int(height)
        # Contiguous horizon segments [x, y, span_width] covering [0, width).
        self.skyline: List[List[int]] = [[0, 0, self.width]]
        self.used_area: int = 0
        self.max_y: int = 0

    def _fit_at(self, idx: int, rw: int, rh: int) -> Optional[int]:
        x = self.skyline[idx][0]
        if x + rw > self.width:
            return None
        width_left = rw
        i = idx
        y = self.skyline[idx][1]
        while width_left > 0:
            if i >= len(self.skyline):
                return None
            if self.skyline[i][1] > y:
                y = self.skyline[i][1]
            if y + rh > self.height:
                return None
            width_left -= self.skyline[i][2]
            i += 1
        return y

    def _waste_area(self, idx: int, rw: int, y_place: int) -> int:
        waste = 0
        x_end = self.skyline[idx][0] + rw
        i = idx
        while i < len(self.skyline) and self.skyline[i][0] < x_end:
            seg_x, seg_y, seg_w = self.skyline[i]
            overlap = min(seg_x + seg_w, x_end) - seg_x
            if y_place > seg_y:
                waste += overlap * (y_place - seg_y)
            i += 1
        return waste

    def alloc(self, rw: int, rh: int) -> Tuple[int, int, int, int]:
        rw = max(1, int(rw))
        rh = max(1, int(rh))
        best_idx = -1
        best_score: Tuple[int, int, int] = (self.height + 1, 1 << 30, self.width + 1)
        best_x = 0
        best_y = 0

        for idx in range(len(self.skyline)):
            y = self._fit_at(idx, rw, rh)
            if y is None:
                continue
            waste = self._waste_area(idx, rw, y)
            x = self.skyline[idx][0]
            score = (y + rh, waste, x)
            if score < best_score:
                best_score = score
                best_idx = idx
                best_x = x
                best_y = y

        if best_idx == -1:
            raise RuntimeError(
                f"UV atlas overflow ({self.width}x{self.height}) trying to pack {rw}x{rh}"
            )

        self.skyline.insert(best_idx, [best_x, best_y + rh, rw])

        i = best_idx + 1
        while i < len(self.skyline):
            prev = self.skyline[i - 1]
            curr = self.skyline[i]
            shrink = (prev[0] + prev[2]) - curr[0]
            if shrink > 0:
                curr[0] += shrink
                curr[2] -= shrink
                if curr[2] <= 0:
                    self.skyline.pop(i)
                    continue
                break
            break

        i = 0
        while i < len(self.skyline) - 1:
            if self.skyline[i][1] == self.skyline[i + 1][1]:
                self.skyline[i][2] += self.skyline[i + 1][2]
                self.skyline.pop(i + 1)
            else:
                i += 1

        self.used_area += rw * rh
        if best_y + rh > self.max_y:
            self.max_y = best_y + rh
        return (best_x, best_y, best_x + rw, best_y + rh)

    @property
    def fill_ratio(self) -> float:
        return float(self.used_area) / float(self.width * self.height)


def choose_compact_atlas_resolution(
    face_dims: Sequence[Tuple[int, int]],
    candidates: Sequence[Tuple[int, int]] = (
        (32, 32),
        (64, 32),
        (64, 64),
        (128, 64),
        (128, 128),
        (256, 128),
        (256, 256),
        (512, 256),
        (512, 512),
    ),
) -> Tuple[int, int]:
    """Select the smallest power-of-two UV atlas resolution that fits all face rects."""
    sorted_dims = sorted(
        ((max(1, int(fw)), max(1, int(fh))) for fw, fh in face_dims),
        key=lambda d: (-max(d[1], d[0]), -d[1], -d[0]),
    )
    total_area = sum(fw * fh for fw, fh in sorted_dims)
    for cw, ch in candidates:
        if cw * ch < total_area:
            continue
        packer = SkylinePacker(cw, ch)
        fits = True
        for fw, fh in sorted_dims:
            try:
                packer.alloc(fw, fh)
            except RuntimeError:
                fits = False
                break
        if fits:
            return (cw, ch)
    raise RuntimeError(f"Face set (area={total_area}) exceeds maximum UV atlas candidate {candidates[-1]}")


def _contour_color(rgb: Tuple[int, int, int]) -> Tuple[int, int, int]:
    """Compute a cool-shifted Oklab dark contour shade for crisp voxel silhouette edges."""
    L, C, h = rgb_to_oklch(rgb)
    L_out = clamp(L * 0.46, 0.19, 0.29)
    C_out = C * 0.82
    h_out = (h + clamp(ang_diff(h, 268.0) * 0.30, -22.0, 22.0)) % 360.0
    return clip_oklch_to_srgb(L_out, C_out, h_out)


CUTOUT_PROFILES: frozenset[str] = frozenset(
    {
        "feather_primary",
        "feather_covert",
        "dragon_wing_web",
        "fur_cheek_ruff",
        "tail_flame_tuft",
        "tattered_shroud",
        "blade_razor_edge",
        "crescent_scythe_edge",
        "kabuto_crescent",
        "sakura_blossom_sprig",
        "dorsal_fin_crest",
        "chitin_web_fringe",
        "slash_crescent_ribbon",
        "vortex_flame_plume",
        "venom_stream_ribbon",
        "solar_halo_arc",
    }
)


def paint_expressive_eye_catchlight(
    set_px: Callable[[int, int, Tuple[int, int, int], bool], None],
    fw: int,
    fh: int,
    eye_y: int,
    left_x: int,
    right_x: int,
    gem_ramp: Sequence[Tuple[int, int, int]],
    socket_col: Tuple[int, int, int] = (20, 18, 28),
    eye_width: int = 2,
    glow_iris: bool = True,
) -> None:
    """Paint recessed eye sockets, vivid irises, and crisp 1px pure white catchlights."""
    g_hi = gem_ramp[-1]
    g_mid = gem_ramp[max(0, len(gem_ramp) - 3)]
    g_deep = gem_ramp[max(0, len(gem_ramp) - 5)]
    catchlight = (255, 255, 255)

    for base_x, is_left in ((left_x, True), (right_x, False)):
        # Dark recessed upper lash/brow shadow above eye
        if eye_y - 1 >= 0:
            for dx in range(eye_width):
                set_px(base_x + dx, eye_y - 1, socket_col, False)
        if eye_width >= 2:
            # 2px wide eye: dark socket pupil + vivid iris + crisp 1px white upper catchlight
            inner_x = base_x + 1 if is_left else base_x
            outer_x = base_x if is_left else base_x + 1
            set_px(outer_x, eye_y, g_mid, glow_iris)
            set_px(inner_x, eye_y, g_hi, glow_iris)
            if eye_y + 1 < fh:
                set_px(outer_x, eye_y + 1, g_deep, glow_iris)
                set_px(inner_x, eye_y + 1, g_mid, glow_iris)
                # Place 1px pure white specular catchlight in top-inner corner of iris
                set_px(inner_x, eye_y, catchlight, False)
            else:
                set_px(outer_x, eye_y, catchlight, False)
        else:
            set_px(base_x, eye_y, g_hi, glow_iris)
            if eye_y + 1 < fh:
                set_px(base_x, eye_y + 1, g_mid, glow_iris)
                set_px(base_x, eye_y, catchlight, False)


def paint_cutout_plane_mask(
    atlas: np.ndarray,
    emissive_atlas: np.ndarray,
    uv: Tuple[int, int, int, int],
    profile: str,
    ramp: Sequence[Tuple[int, int, int]],
    accent_ramp: Sequence[Tuple[int, int, int]],
    gem_ramp: Sequence[Tuple[int, int, int]],
    seed: int = 0,
    force_emissive: bool = False,
    flip_u: bool = False,
    flip_v: bool = False,
    emissive_tip: bool = False,
) -> None:
    """Paint an RGBA alpha-cutout silhouette (alpha=0 outside, Oklab-shaded alpha=255 inside)."""
    u1, v1, u2, v2 = uv
    fw = max(1, u2 - u1)
    fh = max(1, v2 - v1)
    n_r = len(ramp)
    acc_max = len(accent_ramp) - 1
    gem_max = len(gem_ramp) - 1
    prof = str(profile or "").strip().lower()

    def pick_r(r: Sequence[Tuple[int, int, int]], idx_f: float, lo: float = 0.0) -> Tuple[int, int, int]:
        return r[int(round(clamp(idx_f, lo, float(len(r) - 1))))]

    # Clear entire UV patch to fully transparent first
    atlas[v1:v2, u1:u2, :] = 0
    emissive_atlas[v1:v2, u1:u2, :] = 0

    opaque_count = 0
    for ly in range(fh):
        v_raw = (ly + 0.5) / float(fh)
        v = (1.0 - v_raw) if flip_v else v_raw
        for lx in range(fw):
            u_raw = (lx + 0.5) / float(fw)
            u = (1.0 - u_raw) if flip_u else u_raw
            hval = ((lx * 37 + ly * 91 + seed * 17) & 15) / 15.0 - 0.5

            inside = False
            col = ramp[min(4, n_r - 1)]
            is_glow = force_emissive

            if prof == "feather_primary":
                # Lush overlapping barbed primary flight feather plumage with gilded rachis
                if fw >= 5:
                    # Multi-quill fan filling full panel width with serrated feather tips
                    n_q = max(2, min(4, fw // 3))
                    q_u = (u * n_q) % 1.0
                    q_idx = int(min(n_q - 1, u * n_q))
                    q_len = 0.96 - 0.08 * (q_idx / max(1, n_q - 1))
                    cx = 0.50 + 0.06 * math.sin(v * math.pi)
                    taper = max(0.0, 1.0 - 0.65 * max(0.0, (v - 0.45) / 0.55) ** 1.45)
                    hw = 0.48 * taper
                    if fh >= 6 and (ly % 3 == 2) and v > 0.42 and v < 0.88:
                        hw *= 0.88
                    dist_c = abs(q_u - cx)
                    if (v < 0.36 or dist_c <= max(hw, 0.50 / float(max(2, fw // n_q)))) and v <= q_len:
                        inside = True
                        rachis_w = max(0.09, 0.50 / float(max(2, fw // n_q)))
                        if dist_c <= rachis_w and v < q_len - 0.10:
                            col = accent_ramp[min(6, acc_max)]
                        elif v >= q_len - 0.16 and emissive_tip:
                            col = gem_ramp[min(gem_max, max(0, gem_max - 1))]
                            is_glow = True
                        else:
                            barb = ((lx + ly) % 3) - 1
                            side_bias = 0.55 if q_u < cx else -0.40
                            stop = 5.2 - 1.35 * v + side_bias + barb * 0.45 + hval * 0.30
                            col = pick_r(ramp, stop, lo=1.5)
                else:
                    cx = 0.50 + 0.08 * math.sin(v * math.pi * 0.90)
                    taper = max(0.0, 1.0 - 0.68 * max(0.0, (v - 0.30) / 0.70) ** 1.50)
                    hw = 0.49 * taper
                    dist_c = abs(u - cx)
                    if dist_c <= max(hw, 0.55 / float(fw)) and v <= 0.98:
                        inside = True
                        rachis_w = max(0.09, 0.60 / float(fw))
                        if dist_c <= rachis_w and v < 0.86:
                            col = accent_ramp[min(6, acc_max)]
                        elif v >= 0.80 and emissive_tip:
                            col = gem_ramp[min(gem_max, max(0, gem_max - 1))]
                            is_glow = True
                        else:
                            barb = ((lx + ly) % 3) - 1
                            side_bias = 0.60 if u < cx else -0.45
                            stop = 5.2 - 1.35 * v + side_bias + barb * 0.45 + hval * 0.30
                            col = pick_r(ramp, stop, lo=1.5)

            elif prof == "feather_covert":
                # Plush scalloped multi-feather overlapping covert plumage fan
                scallop = 0.14 * abs(math.sin(u * math.pi * 3.0))
                hem_v = 0.84 + scallop
                if v <= min(0.98, hem_v) and 0.02 <= u <= 0.98:
                    inside = True
                    q_u = (u * 3.0) % 1.0
                    if abs(q_u - 0.5) <= max(0.08, 0.50 / float(max(2, fw // 3))) and v < 0.78:
                        col = accent_ramp[min(5, acc_max)]
                    elif v >= hem_v - 0.12 and emissive_tip:
                        col = gem_ramp[min(gem_max, max(0, gem_max - 1))]
                        is_glow = True
                    else:
                        barb = 0.45 if ((lx + ly) % 2 == 0) else -0.35
                        stop = 5.4 - 1.5 * v + barb + hval * 0.25
                        col = pick_r(ramp, stop, lo=1.5)

            elif prof == "dragon_wing_web":
                # Continuous arched scalloped bat/dragon wing membrane spanning wing phalanges
                scallop_v = 0.96 - 0.27 * (math.sin(math.pi * u) ** 1.30)
                if v <= scallop_v:
                    inside = True
                    edge_dist = scallop_v - v
                    # Curved internal wing veins radiating from leading edge
                    vein_phase = abs(((u * 3.0) - v * 0.35) % 1.0 - 0.5)
                    is_vein = (vein_phase < 0.075) or (v < 0.11) or (u < 0.09) or (u > 0.91)
                    if edge_dist < 0.11 and emissive_tip:
                        col = gem_ramp[max(0, gem_max - 2)]
                        is_glow = True
                    elif edge_dist < 0.09:
                        col = ramp[min(1, n_r - 1)]
                    elif is_vein:
                        col = ramp[min(2, n_r - 1)]
                    else:
                        # Rich backlit translucent membrane gradient
                        stop = 4.9 - 2.1 * (v / max(0.2, scallop_v)) + 0.55 * math.sin(math.pi * u) + hval * 0.40
                        col = pick_r(ramp, stop, lo=1.0)

            elif prof == "fur_cheek_ruff":
                # Jagged 3-tuft organic snowy/vermilion fur cluster (attached at u=0, spiking toward u=1)
                # 3 overlapping triangular fur spikes across v
                tuft_env = 0.0
                for tc, tw, tlen in ((0.22, 0.24, 0.94), (0.50, 0.28, 0.98), (0.78, 0.24, 0.88)):
                    dv = abs(v - tc) / max(0.05, tw)
                    if dv <= 1.0:
                        tuft_env = max(tuft_env, tlen * (1.0 - 0.82 * (dv ** 1.25)))
                if u <= max(0.18, tuft_env):
                    inside = True
                    tip_frac = u / max(0.20, tuft_env)
                    strand = 0.45 if ((ly + (lx & 1)) % 2 == 0) else -0.35
                    if tip_frac > 0.80 and emissive_tip:
                        col = accent_ramp[min(6, acc_max)]
                    else:
                        stop = 3.6 + 2.6 * tip_frac + strand + hval * 0.30
                        col = pick_r(ramp, stop, lo=1.5)

            elif prof == "tail_flame_tuft":
                # Sweeping teardrop flame-plume wisp tapering from base (v=0) to sharp flame tip (v=1)
                cx = 0.50 + 0.14 * math.sin(v * math.pi * 1.5)
                swell = math.sin(min(1.0, v * 1.15) * math.pi)
                lick = 0.12 * math.sin(v * math.pi * 5.0 + seed) * (1.0 - v)
                hw = 0.46 * (0.45 + 0.55 * swell) * (1.0 - 0.85 * (v ** 1.4)) + max(0.0, lick)
                if abs(u - cx) <= max(hw, 0.55 / float(fw)) and v <= 0.98:
                    inside = True
                    if v >= 0.65 and emissive_tip:
                        col = gem_ramp[min(gem_max, int(round(gem_max - 2 + 2 * (v - 0.65) / 0.35)))]
                        is_glow = True
                    elif v >= 0.55:
                        col = accent_ramp[min(acc_max, int(round(3 + 3 * (v - 0.55) / 0.45)))]
                    else:
                        stop = 4.2 + 1.8 * v + (0.45 if abs(u - cx) < hw * 0.45 else -0.45) + hval * 0.35
                        col = pick_r(ramp, stop, lo=1.5)

            elif prof == "tattered_shroud":
                # Flowing ragged cape/cloak hem solid at top (v < 0.38), splitting into 3-4 jagged tatters
                wave = (
                    0.56
                    + 0.24 * math.sin(u * math.pi * 3.5 + 0.5)
                    + 0.18 * math.cos(u * math.pi * 7.0 + seed * 0.7)
                )
                hem_v = clamp(wave, 0.36, 0.98)
                # Cut narrow vertical notches between streamers below v=0.52
                notch = (v > 0.52) and (abs((u * 3.0) % 1.0 - 0.5) > 0.42)
                if v <= hem_v and not notch:
                    inside = True
                    weave = 0.30 if ((lx + ly) & 1) == 0 else -0.30
                    if (hem_v - v) < 0.11 and emissive_tip:
                        col = gem_ramp[max(0, gem_max - 2)]
                        is_glow = True
                    elif (hem_v - v) < 0.10:
                        col = accent_ramp[min(4, acc_max)]
                    else:
                        stop = 4.4 - 1.8 * v + weave + hval * 0.30
                        col = pick_r(ramp, stop, lo=1.0)

            elif prof == "blade_razor_edge":
                # Curved razor-sharp katana/greatsword bevel edge (auto-adapts horizontal vs vertical blades)
                if fw > fh * 1.4:
                    # Horizontal blade along u (held katana/spade): spine at v=0, razor cutting edge at v=1
                    tip_env = max(0.0, (u - 0.78) / 0.22)
                    edge_v = 0.96 * (1.0 - 0.75 * (tip_env ** 1.4))
                    spine_v = 0.04 + 0.14 * (tip_env ** 1.3)
                    if spine_v <= v <= edge_v and u <= 0.98:
                        inside = True
                        rel_v = (v - spine_v) / max(0.08, edge_v - spine_v)
                        if rel_v >= 0.72:
                            col = ramp[min(n_r - 1, 7)]
                        elif rel_v <= 0.22:
                            col = ramp[min(n_r - 1, 1)]
                        elif emissive_tip and (lx % 5 == 2) and 0.35 <= rel_v <= 0.55:
                            col = gem_ramp[max(0, gem_max - 1)]
                            is_glow = True
                        else:
                            stop = 3.4 + 2.8 * rel_v + hval * 0.22
                            col = pick_r(ramp, stop, lo=1.0)
                else:
                    # Vertical blade along v: spine at u=0, razor cutting edge sweeps to kissaki point at v=0
                    edge_u = 0.94 * (1.0 - 0.75 * max(0.0, (0.28 - v) / 0.28) ** 1.4)
                    spine_u = 0.08 + 0.18 * max(0.0, (0.22 - v) / 0.22) ** 1.3
                    if spine_u <= u <= edge_u and v >= 0.02:
                        inside = True
                        rel_u = (u - spine_u) / max(0.08, edge_u - spine_u)
                        if rel_u >= 0.76:
                            col = ramp[min(n_r - 1, 7)]
                        elif rel_u <= 0.22:
                            col = ramp[min(n_r - 1, 1)]
                        elif emissive_tip and (ly % 4 == 1) and 0.30 <= rel_u <= 0.50:
                            col = gem_ramp[max(0, gem_max - 1)]
                            is_glow = True
                        else:
                            stop = 3.2 + 2.8 * rel_u + hval * 0.25
                            col = pick_r(ramp, stop, lo=1.0)

            elif prof == "crescent_scythe_edge":
                # Sweeping curved reaper scythe crescent blade (attached at u=0, v=0.15; sweeps to hook tip u=0.95, v=0.92)
                outer_v = 0.06 + 0.78 * (u ** 1.85)
                inner_v = 0.44 + 0.52 * (u ** 1.35)
                if outer_v <= v <= inner_v and u <= 0.96:
                    inside = True
                    rel = (v - outer_v) / max(0.08, inner_v - outer_v)
                    if rel >= 0.78:
                        # Razor concave cutting edge
                        col = gem_ramp[max(0, gem_max - 1)] if emissive_tip else ramp[min(n_r - 1, 7)]
                        is_glow = bool(emissive_tip)
                    elif rel <= 0.22:
                        # Reinforced dark spine
                        col = accent_ramp[min(5, acc_max)] if (lx % 3 == 0) else ramp[1]
                    else:
                        stop = 3.4 + 3.0 * rel + hval * 0.30
                        col = pick_r(ramp, stop, lo=1.0)

            elif prof == "kabuto_crescent":
                # Sweeping golden crescent-moon crest horn curving upward and inward
                cx = 0.22 + 0.58 * math.sin(v * math.pi * 0.72)
                hw = 0.34 * (1.0 - 0.78 * ((1.0 - v) ** 1.45))
                if abs(u - cx) <= max(hw, 0.55 / float(fw)):
                    inside = True
                    edge_bias = 1.1 if u < cx else -0.6
                    stop = 4.6 + 1.4 * (1.0 - v) + edge_bias + hval * 0.25
                    col = pick_r(ramp, stop, lo=1.5)

            elif prof == "sakura_blossom_sprig":
                # 5-petal sakura blossom cluster + delicate twig buds
                # Two blossoms in the patch for rich silhouette density
                hit_petal = False
                hit_center = False
                for bcx, bcy, brad in ((0.42, 0.42, 0.36), (0.72, 0.68, 0.26)):
                    dx = u - bcx
                    dy = v - bcy
                    r = math.hypot(dx, dy)
                    ang = math.atan2(dy, dx)
                    petal_r = brad * (0.68 + 0.32 * abs(math.cos(2.5 * ang)))
                    if r <= brad * 0.28:
                        hit_center = True
                        break
                    if r <= petal_r:
                        hit_petal = True
                # Diagonal twig stem connecting lower-left to blossoms
                stem_d = abs((v - 0.85) + 0.72 * (u - 0.15))
                if hit_center:
                    inside = True
                    col = accent_ramp[min(6, acc_max)]
                    is_glow = bool(emissive_tip)
                elif hit_petal:
                    inside = True
                    stop = 5.4 - 1.2 * v + hval * 0.35
                    col = pick_r(ramp, stop, lo=2.0)
                elif stem_d < 0.08 and 0.08 <= u <= 0.78:
                    inside = True
                    col = accent_ramp[min(2, acc_max)]

            elif prof == "dorsal_fin_crest":
                # Swept serrated dragon/serpent dorsal fin & flame-mane spikes (base at v=1)
                # 3 swept spikes leaning toward +u
                h_env = 0.22
                for sc, sw, sh in ((0.24, 0.22, 0.86), (0.54, 0.24, 0.96), (0.82, 0.22, 0.78)):
                    du = (u - sc) / max(0.05, sw)
                    if -1.0 <= du <= 0.85:
                        tri = 1.0 - abs(du - 0.15) / 1.05
                        h_env = max(h_env, sh * max(0.0, tri))
                if (1.0 - v) <= h_env:
                    inside = True
                    rel_h = (1.0 - v) / max(0.15, h_env)
                    if rel_h >= 0.74 and emissive_tip:
                        col = gem_ramp[max(0, gem_max - 1)]
                        is_glow = True
                    elif (lx % 3 == 0) and rel_h < 0.70:
                        col = accent_ramp[min(5, acc_max)]
                    else:
                        stop = 3.8 + 2.4 * rel_h + hval * 0.35
                        col = pick_r(ramp, stop, lo=1.5)

            elif prof == "chitin_web_fringe":
                # Jagged arachnid chitin barbs with catenary silk web arcs
                barb_h = 0.24 + 0.68 * abs(math.sin(u * math.pi * 2.5))
                web_v = 0.58 - 0.16 * math.sin(u * math.pi * 3.0)
                if v <= barb_h or (v <= web_v and ((lx + ly) % 2 == 0)):
                    inside = True
                    if v > barb_h * 0.72 and emissive_tip:
                        col = gem_ramp[max(0, gem_max - 1)]
                        is_glow = True
                    else:
                        stop = 3.4 + 2.2 * (1.0 - v) + hval * 0.30
                        col = pick_r(ramp, stop, lo=1.0)

            elif prof == "slash_crescent_ribbon":
                # Curved crescent energy-wave blade trail with hot leading core and jagged plasma wisps
                arc_x = 2.0 * u - 1.0
                env = max(0.0, math.sin(math.pi * clamp(u, 0.0, 1.0)))
                outer_v = 0.08 + 0.44 * (arc_x * arc_x)
                wisp = 0.12 * math.sin(u * math.pi * 9.0 + seed * 0.9) * env
                ribbon_w = (0.40 * (env ** 1.12)) + max(0.0, wisp)
                inner_v = outer_v + ribbon_w
                if outer_v <= v <= min(0.98, inner_v) and env > 0.06:
                    rel = (v - outer_v) / max(0.06, ribbon_w)
                    # Break trailing plasma edge into dynamic speed-wisp streaks
                    streak_cut = (rel > 0.72) and (((lx * 3 + ly * 5 + seed) % 4) == 0)
                    if not streak_cut:
                        inside = True
                        is_glow = True
                        if rel < 0.22:
                            col = (255, 252, 238)
                        elif rel < 0.52:
                            col = pick_r(ramp, 6.2 - 1.4 * rel + hval * 0.25, lo=3.0)
                        elif rel < 0.78:
                            col = gem_ramp[max(0, gem_max - 1)] if emissive_tip else pick_r(ramp, 4.5, lo=2.0)
                        else:
                            col = accent_ramp[min(5, acc_max)] if ((lx + ly) & 1) == 0 else gem_ramp[max(0, gem_max - 2)]

            elif prof == "vortex_flame_plume":
                # Tapered roaring fire/frost cone silhouette with helical core and serrated trailing tongues
                if fw >= fh:
                    t_ax, s_ax = u, v
                else:
                    t_ax, s_ax = v, u
                swirl_c = 0.50 + 0.09 * math.sin(t_ax * math.pi * 3.0 + seed * 0.6) * (0.25 + 0.75 * t_ax)
                flare = 0.24 + 0.25 * math.sin(min(1.0, t_ax * 1.15) * math.pi * 0.88)
                taper = 1.0 - 0.84 * (max(0.0, t_ax - 0.28) / 0.72) ** 1.35
                serrate = 0.10 * math.sin(t_ax * math.pi * 10.0 + seed) * (0.3 + 0.7 * t_ax)
                hw = max(0.0, flare * taper + max(0.0, serrate))
                dist = abs(s_ax - swirl_c)
                if dist <= max(hw, 0.45 / float(max(2, min(fw, fh)))) and 0.02 <= t_ax <= 0.97:
                    rel_r = dist / max(0.06, hw)
                    helix = math.sin(t_ax * 16.0 + s_ax * 7.0 + seed)
                    tip_break = (t_ax > 0.78) and (rel_r > 0.65) and (helix < -0.20)
                    if not tip_break:
                        inside = True
                        is_glow = True
                        if rel_r < 0.32 and t_ax < 0.72:
                            col = (255, 252, 232) if t_ax < 0.45 else ramp[min(n_r - 1, 7)]
                        elif helix > 0.25 or rel_r < 0.62:
                            col = pick_r(ramp, 6.4 - 2.0 * t_ax + hval * 0.35, lo=2.5)
                        else:
                            col = gem_ramp[max(0, gem_max - 1)] if emissive_tip else pick_r(ramp, 3.2, lo=1.5)

            elif prof == "venom_stream_ribbon":
                # Splattering curved toxic venom arc with detached airborne droplet wisps
                if fw >= fh:
                    t_ax, s_ax = u, v
                else:
                    t_ax, s_ax = v, u
                curve_c = 0.50 + 0.15 * math.sin(t_ax * math.pi * 2.2 + seed * 0.5)
                head_swell = 0.22 * math.exp(-((t_ax - 0.22) / 0.20) ** 2)
                stream_r = (0.14 * (1.0 - 0.68 * t_ax)) + head_swell
                dist_stream = abs(s_ax - curve_c)
                hit_drop = False
                for dt, ds, dr in (
                    (0.18, 0.22, 0.08),
                    (0.38, 0.80, 0.075),
                    (0.62, 0.19, 0.07),
                    (0.80, 0.76, 0.065),
                    (0.90, 0.44, 0.06),
                ):
                    if math.hypot(t_ax - dt, s_ax - ds) <= dr:
                        hit_drop = True
                        break
                if (dist_stream <= stream_r and 0.03 <= t_ax <= 0.96) or hit_drop:
                    inside = True
                    is_glow = True
                    if hit_drop:
                        col = gem_ramp[gem_max]
                    elif dist_stream < stream_r * 0.42:
                        col = (248, 224, 255)
                    elif dist_stream < stream_r * 0.76:
                        col = pick_r(ramp, 6.0 - 1.5 * t_ax + hval * 0.3, lo=3.0)
                    else:
                        col = gem_ramp[max(0, gem_max - 2)]

            elif prof == "solar_halo_arc":
                # Curved feathered solar flame ring segment with radiant inner rim and corona plumes
                arc_x = 2.0 * u - 1.0
                env = max(0.0, math.sin(math.pi * clamp(u, 0.0, 1.0)))
                cy = 0.36 + 0.44 * (arc_x * arc_x)
                in_w = 0.13 * (env ** 0.75)
                plume_lick = 0.14 * abs(math.sin(u * math.pi * 6.0 + seed * 0.8))
                out_w = (0.18 + plume_lick) * (env ** 0.65)
                if (cy - out_w) <= v <= (cy + in_w) and env > 0.06:
                    inside = True
                    is_glow = True
                    dv = v - cy
                    if abs(dv) <= in_w * 0.55:
                        col = (255, 250, 222)
                    elif dv > 0.0:
                        col = pick_r(ramp, 6.2 + hval * 0.3, lo=3.5)
                    else:
                        rel_out = (-dv) / max(0.05, out_w)
                        if rel_out > 0.70 and emissive_tip:
                            col = gem_ramp[max(0, gem_max - 2)]
                        else:
                            col = pick_r(ramp, 5.8 - 2.6 * rel_out + hval * 0.3, lo=2.0)

            elif prof == "koi_silk_veil":
                # Flowing scalloped koi veil fin attached at u=0, trailing into 3 tapered silk ribbons toward u=1
                # Organic arched upper/lower edges so outer silhouette is NEVER a flat rectangle
                lobe_len = 0.0
                best_rib = 1.0
                for vc, vw, rlen, phase in (
                    (0.24, 0.28, 0.98, 0.0),
                    (0.52, 0.30, 0.88, 1.3),
                    (0.79, 0.25, 0.74, 2.5),
                ):
                    wave_v = vc + 0.07 * math.sin(u * math.pi * 2.2 + phase) * (u ** 0.8)
                    dv = abs(v - wave_v) / max(0.06, vw * (1.0 - 0.52 * (u ** 1.25)))
                    if dv <= 1.0:
                        tip_reach = rlen * (1.0 - 0.72 * (dv ** 1.45))
                        if tip_reach > lobe_len:
                            lobe_len = tip_reach
                            best_rib = dv
                # Smooth fan membrane connecting root (u < 0.32) continuously across all 3 silk ribbons
                root_v_lo = 0.08 + 0.14 * ((1.0 - min(1.0, u / 0.38)) ** 1.4)
                root_v_hi = 0.92 - 0.14 * ((1.0 - min(1.0, u / 0.38)) ** 1.4)
                in_root = (u <= 0.34) and (root_v_lo <= v <= root_v_hi)
                if (u <= max(0.10, lobe_len) and lobe_len > 0.12) or in_root:
                    inside = True
                    rel_u = u / max(0.18, lobe_len if lobe_len > 0.12 else 0.55)
                    # Delicate radiating translucent silk fin rays from root (u=0, v=0.5)
                    ray_ang = math.atan2(v - 0.50, max(0.05, u + 0.12))
                    is_ray = abs(math.sin(ray_ang * 14.0)) < 0.16 and rel_u < 0.88
                    if rel_u >= 0.76 and emissive_tip:
                        col = gem_ramp[min(gem_max, max(0, gem_max - 1))]
                        is_glow = True
                    elif is_ray:
                        col = accent_ramp[min(6, acc_max)]
                    elif best_rib < 0.32 and rel_u > 0.45:
                        col = pick_r(ramp, 6.2 - 0.8 * rel_u + hval * 0.25, lo=2.5)
                    else:
                        stop = 5.4 - 1.6 * rel_u + (0.40 if (lx + ly) % 2 == 0 else -0.30) + hval * 0.25
                        col = pick_r(ramp, stop, lo=1.5)

            elif prof == "soul_wisp_ribbon":
                # Sleek ascending spectral soul wisp: rounded lantern head at bottom-mid (v~0.72) tapering to sharp curling tip at v=0
                t_up = 1.0 - v
                cx = 0.50 + 0.16 * math.sin(t_up * math.pi * 2.1 + seed * 0.7) * (0.25 + 0.75 * t_up)
                body_w = 0.42 * math.sin(min(1.0, t_up * 1.12) * math.pi) * (1.0 - 0.72 * (t_up ** 1.35))
                if t_up < 0.22:
                    body_w *= 0.45 + 2.5 * t_up
                dist_c = abs(u - cx)
                if dist_c <= max(body_w, 0.42 / float(max(2, fw))) and 0.03 <= t_up <= 0.96:
                    rel_r = dist_c / max(0.05, body_w)
                    inside = True
                    is_glow = True
                    if rel_r < 0.36 and t_up < 0.68:
                        col = (242, 248, 255)
                    elif rel_r < 0.68:
                        col = pick_r(ramp, 6.4 - 1.8 * t_up + hval * 0.3, lo=2.5)
                    else:
                        col = gem_ramp[max(0, gem_max - 1)] if emissive_tip else pick_r(ramp, 3.8, lo=1.5)
            else:
                inside = True
                col = pick_r(ramp, 4.2 + hval * 0.4, lo=1.0)

            if inside:
                opaque_count += 1
                atlas[v1 + ly, u1 + lx, 0] = col[0]
                atlas[v1 + ly, u1 + lx, 1] = col[1]
                atlas[v1 + ly, u1 + lx, 2] = col[2]
                atlas[v1 + ly, u1 + lx, 3] = 255
                if is_glow:
                    emissive_atlas[v1 + ly, u1 + lx, 0] = col[0]
                    emissive_atlas[v1 + ly, u1 + lx, 1] = col[1]
                    emissive_atlas[v1 + ly, u1 + lx, 2] = col[2]
                    emissive_atlas[v1 + ly, u1 + lx, 3] = 255

    # Guarantee at least center pixels are opaque on tiny 1x1/2x2 cutout patches
    if opaque_count == 0:
        cy = v1 + fh // 2
        cx = u1 + fw // 2
        c0 = ramp[min(4, n_r - 1)]
        atlas[cy, cx, :3] = c0
        atlas[cy, cx, 3] = 255


class BbmodelAssembler:
    """Assembles valid Blockbench 4.10 .bbmodel rigs conforming to ModelEngine v4."""

    def __init__(
        self,
        model_name: str,
        theme: str = "volcanic_obsidian",
        resolution: Optional[Tuple[int, int]] = (128, 128),
        palette_engine: Optional[OklabPaletteEngine] = None,
        namespace: str = "omnisamp",
        compress_png: bool = True,
        theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
    ) -> None:
        self.model_name = model_name
        self.theme = theme
        self.resolution = resolution
        self.engine = palette_engine or OklabPaletteEngine()
        self.namespace = validate_namespace(namespace)
        self.compress_png = bool(compress_png)
        self.theme_registry = theme_registry
        self.bones: Dict[str, BoneNode] = {}
        self.root_bones: List[str] = []
        self.cubes: List[CubePart] = []
        self.animations: List[Dict[str, Any]] = []
        self._cube_counter = 0
        self.last_uv_fill_ratio: float = 0.0

    def add_bone(
        self,
        name: str,
        origin: Sequence[float],
        parent: Optional[str] = None,
        rotation: Optional[Sequence[float]] = None,
        color_idx: int = 0,
    ) -> str:
        if name in self.bones:
            raise ValueError(f"Duplicate bone name '{name}'")
        bone_uuid = _det_uuid(f"{self.model_name}:bone:{name}")
        node = BoneNode(
            name=name,
            origin=[float(origin[0]), float(origin[1]), float(origin[2])],
            parent=parent,
            rotation=[float(rotation[0]), float(rotation[1]), float(rotation[2])] if rotation else [0.0, 0.0, 0.0],
            color_idx=color_idx,
            uuid_str=bone_uuid,
        )
        self.bones[name] = node
        if parent is None:
            self.root_bones.append(name)
        else:
            if parent not in self.bones:
                raise KeyError(f"Parent bone '{parent}' does not exist")
            self.bones[parent].children.append(name)
        return bone_uuid

    def add_cube(
        self,
        bone_name: str,
        name: str,
        from_xyz: Sequence[float],
        to_xyz: Sequence[float],
        origin: Optional[Sequence[float]] = None,
        rotation: Optional[Sequence[float]] = None,
        material: str = "primary",
        detail: str = "plain",
        is_hitbox: bool = False,
        color_idx: int = 0,
        inflate: float = 0.0,
        cutout_profile: str = "",
        cutout_axis: str = "",
        cutout_flip_u: bool = False,
        cutout_flip_v: bool = False,
        cutout_emissive_tip: bool = False,
    ) -> str:
        if bone_name not in self.bones:
            raise KeyError(f"Bone '{bone_name}' not found")
        fx, fy, fz = [float(v) for v in from_xyz]
        tx, ty, tz = [float(v) for v in to_xyz]
        dx = abs(tx - fx)
        dy = abs(ty - fy)
        dz = abs(tz - fz)
        if bone_name == "hitbox" or bone_name.startswith("b_"):
            if abs(dx - dz) > 1e-4:
                raise ValueError(
                    f"ModelEngine v4 requires square footprint (X == Z) inside '{bone_name}', got X={dx}, Z={dz}"
                )
            is_hitbox = True
        if dy <= 0.0 or dx <= 0.0 or dz <= 0.0:
            raise ValueError(f"Cube '{name}' must have positive dimensions")

        self._cube_counter += 1
        cube_uuid = _det_uuid(f"{self.model_name}:cube:{self._cube_counter}:{name}")
        orig = (
            [float(origin[0]), float(origin[1]), float(origin[2])]
            if origin is not None
            else list(self.bones[bone_name].origin)
        )
        rot = [float(rotation[0]), float(rotation[1]), float(rotation[2])] if rotation else [0.0, 0.0, 0.0]

        cube = CubePart(
            name=name,
            bone_name=bone_name,
            from_xyz=[fx, fy, fz],
            to_xyz=[tx, ty, tz],
            origin=orig,
            rotation=rot,
            material=material,
            detail=detail,
            is_hitbox=is_hitbox,
            color_idx=color_idx,
            uuid_str=cube_uuid,
            inflate=float(inflate),
            cutout_profile=str(cutout_profile or ""),
            cutout_axis=str(cutout_axis or ""),
            cutout_flip_u=bool(cutout_flip_u),
            cutout_flip_v=bool(cutout_flip_v),
            cutout_emissive_tip=bool(cutout_emissive_tip),
        )
        self.cubes.append(cube)
        self.bones[bone_name].cubes.append(cube_uuid)
        return cube_uuid

    def _paint_face(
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
        force_emissive: bool = False,
        outline_col: Optional[Tuple[int, int, int]] = None,
        border_mode: str = "auto",
        surface_grain: str = "auto",
    ) -> None:
        """VoxelFacePainter: 8-stop directional + vertical AO + organic surface grain painter."""
        u1, v1, u2, v2 = uv
        fw = u2 - u1
        fh = v2 - v1
        n_stops = len(ramp)
        max_idx = float(n_stops - 1)
        # Non-specular cap (stop 6 of 8 stays <= L=0.79 in standard mode; stop 7 reserved for glints)
        non_spec_cap = float(max(0, n_stops - 2))
        acc_max = len(accent_ramp) - 1
        gem_max = len(gem_ramp) - 1
        b_mode = border_mode or "auto"
        g_mode = surface_grain or "auto"
        is_borderless = b_mode in ("borderless", "continuous", "seam" + "less")
        is_bevel = b_mode == "bevel"
        dark_edge = (
            ramp[min(1, n_stops - 1)]
            if is_borderless
            else (outline_col if outline_col is not None else _contour_color(ramp[min(3, n_stops - 1)]))
        )

        def pick_r(
            r: List[Tuple[int, int, int]],
            idx_f: float,
            cap: Optional[float] = None,
            floor_idx: float = 0.0,
        ) -> Tuple[int, int, int]:
            hi = float(len(r) - 1) if cap is None else min(float(len(r) - 1), cap)
            return r[int(round(clamp(idx_f, floor_idx, hi)))]

        if is_borderless:
            face_bias = {
                "up": 0.95,
                "north": 0.35,
                "west": 0.25,
                "south": -0.30,
                "east": -0.35,
                "down": -0.85,
            }.get(face_name, 0.0)
        elif is_bevel:
            face_bias = {
                "up": 1.10,
                "north": 0.35,
                "west": 0.30,
                "south": -0.55,
                "east": -0.60,
                "down": -1.20,
            }.get(face_name, 0.0)
        else:
            face_bias = {
                "up": 1.30,
                "north": 0.35,
                "west": 0.35,
                "south": -0.75,
                "east": -0.75,
                "down": -1.55,
            }.get(face_name, 0.0)
        is_side = face_name in ("north", "south", "east", "west")

        for ly in range(fh):
            frac_y = float(ly) / max(1.0, float(fh - 1))
            if is_borderless:
                v_ao = (0.45 - 0.90 * frac_y) if is_side else (0.20 - 0.40 * frac_y)
            elif is_bevel:
                v_ao = (0.55 - 1.25 * frac_y) if is_side else (0.25 - 0.55 * frac_y)
            else:
                # Vertical AO gradient on sides: +0.80 at top edge -> -1.10 at bottom base
                v_ao = (0.80 - 1.90 * frac_y) if is_side else (0.35 - 0.80 * frac_y)

            for lx in range(fw):
                frac_x = float(lx) / max(1.0, float(fw - 1))
                is_top_edge = ly == 0
                is_bot_edge = ly == fh - 1
                is_left_edge = lx == 0
                is_right_edge = lx == fw - 1
                is_border = is_top_edge or is_bot_edge or is_left_edge or is_right_edge

                hval = ((lx * 37 + ly * 91 + seed * 17) & 15) / 15.0 - 0.5
                bevel = 0.0
                if is_borderless:
                    # Continuous organic shading: no 4-sided masonry borders, soft JointAO on bottom only.
                    if is_side and is_bot_edge and fh >= 3:
                        bevel = -0.80
                    elif is_top_edge and face_name in ("up", "north", "west"):
                        bevel = 0.30
                elif is_bevel:
                    if fw >= 3 and fh >= 3:
                        if is_top_edge or is_left_edge:
                            bevel = 0.55
                        if is_bot_edge or is_right_edge:
                            bevel = -0.75
                        if is_top_edge and is_left_edge:
                            bevel = 0.80
                        if is_bot_edge and is_right_edge:
                            bevel = -0.95
                    elif fw >= 2 or fh >= 2:
                        if is_top_edge or is_left_edge:
                            bevel = 0.40
                        elif is_bot_edge or is_right_edge:
                            bevel = -0.55
                else:
                    if fw >= 3 and fh >= 3:
                        if is_top_edge or is_left_edge:
                            bevel = 0.65
                        if is_bot_edge or is_right_edge:
                            bevel = -1.05
                        if is_top_edge and is_left_edge:
                            bevel = 0.90
                        if is_bot_edge and is_right_edge:
                            bevel = -1.35
                    elif fw >= 2 or fh >= 2:
                        if is_top_edge or is_left_edge:
                            bevel = 0.45
                        elif is_bot_edge or is_right_edge:
                            bevel = -0.75

                if is_borderless:
                    h_grad = (0.18 - 0.36 * frac_x) if not is_side else (0.12 - 0.24 * frac_x)
                    base_stop = 4.15 + face_bias + v_ao + h_grad + bevel + hval * 0.28
                    grain_floor = 1.0
                elif is_bevel:
                    h_grad = (0.24 - 0.48 * frac_x) if not is_side else (0.15 - 0.30 * frac_x)
                    base_stop = 3.90 + face_bias + v_ao + h_grad + bevel + hval * 0.38
                    grain_floor = 0.0
                else:
                    # Horizontal directional shading on horizontal caps for rich face_dL
                    h_grad = (0.30 - 0.60 * frac_x) if not is_side else (0.18 - 0.36 * frac_x)
                    base_stop = 3.55 + face_bias + v_ao + h_grad + bevel + hval * 0.55
                    grain_floor = 0.0

                # Surface micro-grain patterns for organic, woven, wooden, scaled, and brushed materials.
                grain_delta = 0.0
                grain_allow_top = False
                if g_mode == "fur_tuft":
                    tuft_col = (lx * 13 + (ly // 2) * 7 + seed * 5) & 7
                    strand_y = (ly + (lx & 1)) % 3
                    if tuft_col in (0, 1) and strand_y == 0:
                        grain_delta = 0.75
                        grain_allow_top = True
                    elif tuft_col == 4 and strand_y == 2:
                        grain_delta = -0.60
                    elif is_top_edge and (lx % 2 == 0):
                        grain_delta = 0.45
                        grain_allow_top = True
                    if is_side and is_bot_edge and fh >= 3:
                        grain_floor = 1.0
                elif g_mode == "feather_barb":
                    barb = (lx + ly) % 3
                    if is_top_edge or is_left_edge:
                        grain_delta = 0.85
                        grain_allow_top = True
                    elif fw >= 4 and lx == fw // 2:
                        grain_delta = 0.60
                        grain_allow_top = True
                    elif barb == 0:
                        grain_delta = 0.50
                        grain_allow_top = True
                    elif barb == 2:
                        grain_delta = -0.55
                    if is_bot_edge and fh >= 3:
                        grain_delta = 0.35 if (lx % 2 == 0) else -0.50
                    grain_floor = 1.4
                elif g_mode == "scale_drake":
                    row_band = ly // 2
                    sx = (lx + (row_band & 1) * 2) % 3
                    if (ly % 2 == 0) and sx == 1:
                        grain_delta = 0.85
                    elif (ly % 2 == 1) and sx == 0:
                        grain_delta = -0.95
                    elif (ly % 2 == 0) and sx == 2:
                        grain_delta = 0.35
                elif g_mode == "wood_plank":
                    g_axis = lx if fh > fw else ly
                    g_along = ly if fh > fw else lx
                    fiber = (g_axis * 11 + (g_along // 3) * 5 + seed) & 7
                    if max(fw, fh) >= 6 and g_axis > 0 and (g_axis % 4 == 0):
                        grain_delta = -1.05
                    elif fiber in (0, 1):
                        grain_delta = 0.55
                    elif fiber == 4:
                        grain_delta = -0.65
                elif g_mode == "cloth_weave":
                    weave = 0.26 if ((lx + ly) & 1) == 0 else -0.26
                    drape = math.sin(frac_x * math.pi * 2.0) * 0.40
                    grain_delta = weave + drape
                    if is_side and fh >= 4 and ly == fh - 2:
                        grain_delta += 0.35
                elif g_mode == "metal_brushed":
                    streak = (ly * 17 + (lx // 2) * 3 + seed) & 7
                    if is_top_edge or is_left_edge:
                        grain_delta = 0.70
                        grain_allow_top = True
                    elif streak == 0:
                        grain_delta = 0.45
                    elif streak == 4:
                        grain_delta = -0.35
                    if fw >= 6 and fh >= 6 and (lx in (1, fw - 2)) and (ly in (1, fh - 2)):
                        grain_delta = 0.75 if ly == 1 else -0.60
                elif g_mode == "foliage_leaf":
                    leaf_pat = ((lx * 7 + ly * 13 + seed * 3) % 5)
                    if leaf_pat == 0:
                        grain_delta = 0.75
                    elif leaf_pat == 3:
                        grain_delta = -0.65
                elif g_mode == "crystal_facet":
                    facet = (lx * 2 + ly) % 4
                    if facet == 0 or is_top_edge:
                        grain_delta = 0.90
                        grain_allow_top = True
                    elif facet == 2:
                        grain_delta = -0.55
                elif g_mode == "stone_chisel":
                    chisel = ((lx * 19 + ly * 29 + seed * 7) & 7)
                    if chisel == 0:
                        grain_delta = 0.45
                    elif chisel == 5:
                        grain_delta = -0.55
                elif g_mode == "energy_pulse":
                    cx = (lx + 0.5) / max(1.0, float(fw)) - 0.5
                    cy = (ly + 0.5) / max(1.0, float(fh)) - 0.5
                    dist = math.hypot(cx, cy)
                    grain_delta = 0.95 - dist * 1.8
                    grain_allow_top = True

                eff_stop = base_stop + grain_delta

                # Reserve brightest glint (stop 7) for isolated highlights or top organic sheen
                allow_glint = (
                    (
                        is_top_edge
                        and is_left_edge
                        and face_name in ("up", "north")
                        and fw >= 4
                        and fh >= 4
                        and ((seed + fw + fh) % 3 == 0)
                    )
                    or (grain_allow_top and face_name in ("up", "north", "west") and eff_stop >= non_spec_cap + 0.35)
                )
                col = pick_r(
                    ramp,
                    eff_stop,
                    cap=max_idx if allow_glint else non_spec_cap,
                    floor_idx=grain_floor,
                )
                is_glow = force_emissive

                if detail == "visor_face" and face_name == "north" and fw >= 6 and fh >= 6:
                    eye_y = fh // 2
                    if ly == eye_y and lx in (1, fw - 3):
                        col = (255, 255, 255)
                        is_glow = False
                    elif ly == eye_y and lx in (2, fw - 2):
                        col = gem_ramp[gem_max]
                        is_glow = True
                    elif ly == eye_y + 1 and (lx in (1, 2, fw - 3, fw - 2)):
                        col = gem_ramp[max(0, gem_max - 2)]
                        is_glow = True
                    elif ly == eye_y - 1 and (lx in (1, 2, fw - 3, fw - 2)):
                        col = (16, 16, 24)
                    elif is_top_edge:
                        col = accent_ramp[min(5, acc_max)]
                    elif is_bot_edge:
                        col = dark_edge

                elif detail == "dragon_head":
                    # Rich armored dark-crimson/obsidian skull scales without peach washout
                    col = pick_r(ramp, base_stop + 0.35, cap=non_spec_cap)
                    if is_side and fw >= 4 and fh >= 4 and is_bot_edge:
                        col = dark_edge
                    if face_name == "north" and fw >= 5 and fh >= 4:
                        eye_y = max(1, fh // 2 - 1)
                        eye_cols = (1, 2, fw - 3, fw - 2) if fw >= 7 else (0, 1, fw - 2, fw - 1)
                        if ly == eye_y and lx in (eye_cols[1], eye_cols[2]):
                            col = (255, 255, 255)
                            is_glow = False
                        elif ly == eye_y and lx in (eye_cols[0], eye_cols[3]):
                            col = gem_ramp[gem_max]
                            is_glow = True
                        elif ly == eye_y + 1 and lx in eye_cols:
                            col = gem_ramp[max(0, gem_max - 2)]
                            is_glow = True
                        elif ly == eye_y - 1 and lx in eye_cols:
                            col = (20, 14, 24)
                        elif ly == 0 and lx == fw // 2:
                            col = accent_ramp[min(5, acc_max)]
                        elif is_top_edge:
                            col = dark_edge

                elif detail == "griffin_head":
                    if is_side and fw >= 4 and fh >= 4 and is_bot_edge:
                        col = dark_edge
                    if face_name == "north" and fw >= 5 and fh >= 4:
                        eye_y = max(1, fh // 2 - 1)
                        if ly == eye_y and lx in (1, fw - 2):
                            col = gem_ramp[gem_max]
                            is_glow = True
                        elif ly == eye_y and lx in (0, fw - 1):
                            col = dark_edge
                        elif ly == eye_y - 1 and lx in (0, 1, fw - 2, fw - 1):
                            col = accent_ramp[min(5, acc_max)]
                        elif is_top_edge:
                            col = pick_r(ramp, 5.5, cap=non_spec_cap)

                elif detail in ("dragon_snout", "dragon_snout_upper"):
                    if face_name in ("north", "east", "west"):
                        if is_bot_edge:
                            col = dark_edge
                        elif face_name == "north" and fw >= 4 and fh >= 3 and ly == 1 and lx in (1, fw - 2):
                            col = dark_edge
                        elif is_top_edge:
                            col = accent_ramp[min(5, acc_max)]

                elif detail == "dragon_snout_lower":
                    if face_name in ("north", "east", "west") and (is_top_edge or is_bot_edge):
                        col = dark_edge

                elif detail == "horn_carved":
                    # Ribbed dark keratin/obsidian horn with strong dark-to-lit contrast (mean L < 0.45, dL >= 0.35)
                    if is_bot_edge or is_right_edge:
                        col = ramp[0]
                    elif face_name in ("north", "up", "west") and is_left_edge and (ly % 2 == 1):
                        col = ramp[min(6, n_stops - 1)]
                    elif ly % 2 == 0:
                        col = ramp[0]
                    else:
                        col = ramp[2]

                elif detail in ("dragon_body", "scales"):
                    # Staggered overlapping dragon scale arcs
                    row_band = ly // 2
                    sx = (lx + (row_band & 1) * 2) % 3
                    if is_bot_edge and is_side:
                        col = dark_edge
                    elif (ly % 2 == 1) and sx == 0:
                        col = pick_r(ramp, base_stop - 1.5, cap=non_spec_cap)
                    elif (ly % 2 == 0) and sx == 1:
                        col = pick_r(ramp, base_stop + 1.0, cap=non_spec_cap)

                elif detail in ("wing_membrane", "dragon_wing"):
                    if is_bot_edge and (lx % 3 == 1):
                        col = gem_ramp[max(0, gem_max - 1)]
                        is_glow = True
                    elif is_top_edge or is_bot_edge:
                        col = dark_edge
                    elif fh >= 3 and ly == fh - 2 and (lx % 3 == 1):
                        col = dark_edge
                    elif (lx % 4 == 0) and not is_border:
                        col = dark_edge
                    else:
                        stop_w = 4.8 - 3.2 * frac_y + hval * 0.45
                        col = pick_r(ramp, stop_w, cap=non_spec_cap)

                elif detail in ("feather_wing", "griffin_plumage"):
                    if is_borderless or g_mode == "feather_barb":
                        # Continuous luminous feather vanes with bright leading rim and soft barb shading
                        barb = (lx + ly) % 3
                        if is_top_edge or is_left_edge:
                            col = pick_r(ramp, base_stop + 1.1, cap=max_idx, floor_idx=2.0)
                        elif is_bot_edge:
                            col = (
                                pick_r(ramp, base_stop + 0.6, cap=max_idx, floor_idx=2.0)
                                if (lx % 2 == 0)
                                else pick_r(ramp, base_stop - 0.6, cap=non_spec_cap, floor_idx=1.5)
                            )
                        elif fw >= 4 and lx == fw // 2:
                            col = pick_r(ramp, base_stop + 0.8, cap=max_idx, floor_idx=2.0)
                        elif barb == 0:
                            col = pick_r(ramp, base_stop + 0.6, cap=max_idx, floor_idx=2.0)
                        elif barb == 2:
                            col = pick_r(ramp, base_stop - 0.55, cap=non_spec_cap, floor_idx=1.5)
                    else:
                        # Layered overlapping plumage quills with bright upper vanes and shaded overlaps
                        vane = (lx + (ly // 2)) % 3
                        if is_bot_edge:
                            col = accent_ramp[min(5, acc_max)] if (lx % 2 == 0) else dark_edge
                        elif is_top_edge:
                            col = pick_r(ramp, base_stop + 0.8, cap=non_spec_cap)
                        elif vane == 0:
                            col = pick_r(ramp, base_stop - 1.2, cap=non_spec_cap)
                        elif vane == 2:
                            col = pick_r(ramp, base_stop + 0.9, cap=non_spec_cap)

                elif detail in ("armor_trim", "armor_plate", "obsidian_plate") and fw >= 4 and fh >= 4:
                    if is_bot_edge and is_side:
                        col = ramp[1] if is_bevel else dark_edge
                    elif is_top_edge:
                        col = accent_ramp[min(5, acc_max)]
                    elif (lx in (1, fw - 2)) and (ly in (1, fh - 2)):
                        # Riveted armor corner bolts
                        col = accent_ramp[min(6, acc_max) if ly == 1 else 1]
                    elif ly == fh // 2 and is_side:
                        # Recessed forged plate seam
                        col = pick_r(ramp, base_stop - (1.2 if is_bevel else 1.6), cap=non_spec_cap)
                    elif (lx == fw // 2 or lx == fw // 2 - 1) and face_name in ("north", "south"):
                        col = accent_ramp[min(4, acc_max)]

                elif detail in ("crate_panel", "crate_wood", "wood_plank") and fw >= 5 and fh >= 5:
                    if is_border:
                        col = accent_ramp[min(5, acc_max) if (is_top_edge or is_left_edge) else 1]
                    elif (lx in (1, fw - 2)) and (ly in (1, fh - 2)):
                        col = accent_ramp[min(6, acc_max)]
                    elif ly % 3 == 0:
                        # Dark horizontal wood plank joint
                        col = ramp[0]
                    elif abs(lx - ly) == 0 and fw == fh:
                        # Diagonal forged brace
                        col = accent_ramp[min(3, acc_max)]
                    else:
                        plank_shift = 0.6 if ((ly // 3) & 1) == 0 else -0.5
                        col = pick_r(ramp, base_stop + plank_shift, cap=non_spec_cap)

                elif detail == "pedestal_stone" and fw >= 4 and fh >= 3:
                    # Chiseled ashlar stone brick masonry with staggered mortar joints
                    brick_row = ly // 2
                    mortar_x = (lx + (brick_row & 1) * 2) % 4 == 0
                    mortar_y = (ly % 2 == 0) and ly > 0
                    if is_bot_edge:
                        col = dark_edge
                    elif mortar_x or mortar_y:
                        col = ramp[1]
                    elif is_top_edge:
                        col = pick_r(ramp, base_stop + 0.9, cap=non_spec_cap)

                elif detail == "grip_wrap":
                    # Wrapped leather / forged grip bands
                    band = (lx + ly) % 2
                    if is_bot_edge or is_right_edge:
                        col = ramp[0]
                    else:
                        col = pick_r(ramp, base_stop + (0.7 if band == 0 else -0.9), cap=non_spec_cap)

                elif detail == "magma_core":
                    cx = (lx + 0.5) / max(1.0, float(fw)) - 0.5
                    cy = (ly + 0.5) / max(1.0, float(fh)) - 0.5
                    dist = math.hypot(cx, cy)
                    if is_border and fw >= 3 and fh >= 3:
                        col = gem_ramp[0]
                        is_glow = False
                    elif dist < 0.16 and fw >= 3 and fh >= 3:
                        col = gem_ramp[gem_max]
                        is_glow = True
                    elif dist < 0.34:
                        col = gem_ramp[max(0, gem_max - 2)]
                        is_glow = True
                    else:
                        col = gem_ramp[max(0, gem_max - 4)]
                        is_glow = True

                elif detail == "rune_pillar" and fw >= 3 and fh >= 5:
                    if is_top_edge:
                        col = accent_ramp[min(5, acc_max)]
                    elif is_bot_edge:
                        col = accent_ramp[1]
                    elif lx == fw // 2 and (ly % 3 == 1):
                        col = gem_ramp[max(0, gem_max - 1)]
                        is_glow = True
                    elif is_left_edge or is_right_edge:
                        col = pick_r(ramp, base_stop - 0.9, cap=non_spec_cap)

                elif detail in ("blade_rune", "blade_edge") and fw >= 2 and fh >= 3:
                    mid_x = fw // 2
                    if detail == "blade_rune" and lx == mid_x and (ly % 3 == 1) and fw >= 3:
                        col = gem_ramp[max(0, gem_max - 1)]
                        is_glow = True
                    elif lx == mid_x and fw >= 3:
                        # Recessed dark central fuller groove
                        col = ramp[1]
                    elif lx < mid_x or is_left_edge:
                        # Crisp lit bevel plane (capped below specular except rare tip pixel)
                        col = pick_r(ramp, base_stop + 1.1, cap=non_spec_cap)
                    else:
                        # Shaded counter-bevel plane
                        col = pick_r(ramp, base_stop - 1.0, cap=non_spec_cap)

                atlas[v1 + ly, u1 + lx, 0] = col[0]
                atlas[v1 + ly, u1 + lx, 1] = col[1]
                atlas[v1 + ly, u1 + lx, 2] = col[2]
                atlas[v1 + ly, u1 + lx, 3] = 255
                if is_glow:
                    emissive_atlas[v1 + ly, u1 + lx, 0] = col[0]
                    emissive_atlas[v1 + ly, u1 + lx, 1] = col[1]
                    emissive_atlas[v1 + ly, u1 + lx, 2] = col[2]
                    emissive_atlas[v1 + ly, u1 + lx, 3] = 255

    def _pack_and_bake_atlas(self) -> Tuple[bytes, bytes, Dict[str, Dict[str, Dict[str, Any]]]]:
        registry = self.theme_registry if self.theme_registry is not None else THEME_PRESETS
        if self.theme not in registry:
            valid = ", ".join(sorted(registry.keys()))
            raise KeyError(f"Unknown theme '{self.theme}'. Available: {valid}")
        spec = registry[self.theme]

        ramps: Dict[str, List[Tuple[int, int, int]]] = {
            "primary": self.engine.build_voxel_ramp_8(spec.primary_hex, metallic=spec.primary_metallic),
            "accent": self.engine.build_voxel_ramp_8(spec.accent_hex, metallic=spec.accent_metallic),
            "grip": self.engine.build_voxel_ramp_8(spec.grip_hex, metallic=False, dark_anchor=-0.04, max_L=0.76),
            "gem": self.engine.build_voxel_ramp_8(spec.gem_hex, emissive=True, max_L=0.88),
            "stone": self.engine.build_voxel_ramp_8("#52566B", metallic=False, dark_anchor=-0.03, max_L=0.78),
            "gold": self.engine.build_voxel_ramp_8("#D99B29", metallic=True, max_L=0.84),
            "amethyst": self.engine.build_voxel_ramp_8("#9A4BE0", emissive=True, max_L=0.88),
            "horn_dark": self.engine.build_voxel_ramp_8("#1A2034", metallic=False, dark_anchor=-0.09, min_L=0.11, max_L=0.70),
            "wood": self.engine.build_voxel_ramp_8("#7A492C", metallic=False, dark_anchor=-0.03, max_L=0.76),
            "iron": self.engine.build_voxel_ramp_8("#4A5260", metallic=True, dark_anchor=-0.04, max_L=0.78),
            "bone": self.engine.build_voxel_ramp_8("#D4C4A4", metallic=False, dark_anchor=-0.02, max_L=0.82),
            "feather": self.engine.build_voxel_ramp_8("#CFA664", metallic=False, dark_anchor=-0.01, max_L=0.82),
        }
        outline_cols = {k: _contour_color(v[3]) for k, v in ramps.items()}

        cube_faces: Dict[str, Dict[str, Dict[str, Any]]] = {}
        face_order = ("north", "east", "south", "west", "up", "down")

        face_jobs: List[Tuple[int, int, int, int, CubePart, str]] = []
        for idx, cube in enumerate(self.cubes):
            if cube.is_hitbox:
                cube_faces[cube.uuid_str] = {
                    f: {"uv": [0, 0, 1, 1], "texture": None} for f in face_order
                }
                continue
            cube_faces[cube.uuid_str] = {}
            dx = max(1, int(round(abs(cube.to_xyz[0] - cube.from_xyz[0]))))
            dy = max(1, int(round(abs(cube.to_xyz[1] - cube.from_xyz[1]))))
            dz = max(1, int(round(abs(cube.to_xyz[2] - cube.from_xyz[2]))))
            face_dims = {
                "north": (dx, dy),
                "south": (dx, dy),
                "east": (dz, dy),
                "west": (dz, dy),
                "up": (dx, dz),
                "down": (dx, dz),
            }
            for f_idx, fname in enumerate(face_order):
                fw, fh = face_dims[fname]
                face_jobs.append((fh, fw, idx, f_idx, cube, fname))

        face_jobs.sort(key=lambda item: (-max(item[0], item[1]), -item[0], -item[1], item[2], item[3]))

        if self.resolution is None:
            res_w, res_h = choose_compact_atlas_resolution([(fw, fh) for fh, fw, *_ in face_jobs])
            self.resolution = (res_w, res_h)
        else:
            res_w, res_h = self.resolution

        packer = SkylinePacker(res_w, res_h)
        atlas = np.zeros((res_h, res_w, 4), dtype=np.uint8)
        emissive_atlas = np.zeros((res_h, res_w, 4), dtype=np.uint8)

        for fh, fw, idx, f_idx, cube, fname in face_jobs:
            mat_key = cube.material if cube.material in ramps else "primary"
            ramp = ramps[mat_key]
            accent_ramp = ramps["accent"]
            gem_ramp = ramps["gem"]
            force_em = cube.material in ("gem", "amethyst")
            uv = packer.alloc(fw, fh)
            self._paint_face(
                atlas,
                emissive_atlas,
                uv,
                fname,
                ramp,
                accent_ramp,
                gem_ramp,
                cube.detail,
                seed=idx * 13 + f_idx,
                force_emissive=force_em,
                outline_col=outline_cols[mat_key],
            )
            cube_faces[cube.uuid_str][fname] = {"uv": [uv[0], uv[1], uv[2], uv[3]], "texture": 0}

        self.last_uv_fill_ratio = packer.fill_ratio
        albedo_img = Image.fromarray(atlas, mode="RGBA")
        emissive_img = Image.fromarray(emissive_atlas, mode="RGBA")
        if self.compress_png:
            albedo_bytes = encode_compressed_png_bytes(albedo_img, allow_lossy_quantize=False)
            emissive_bytes = encode_compressed_png_bytes(emissive_img, allow_lossy_quantize=False)
        else:
            buf_albedo = io.BytesIO()
            albedo_img.save(buf_albedo, format="PNG")
            albedo_bytes = buf_albedo.getvalue()
            buf_emissive = io.BytesIO()
            emissive_img.save(buf_emissive, format="PNG")
            emissive_bytes = buf_emissive.getvalue()
        return albedo_bytes, emissive_bytes, cube_faces

    def add_animation(
        self,
        name: str,
        loop: str,
        length: float,
        tracks: Mapping[str, Sequence[Tuple[str, float, Tuple[float, float, float], str]]],
        override: bool = False,
        snapping: int = 24,
    ) -> None:
        anim_uuid = _det_uuid(f"{self.model_name}:anim:{name}")
        animators: Dict[str, Any] = {}
        for bone_name, kf_list in tracks.items():
            if bone_name not in self.bones:
                raise KeyError(f"Animation '{name}' references unknown bone '{bone_name}'")
            bone_uuid = self.bones[bone_name].uuid_str
            keyframes: List[Dict[str, Any]] = []
            for k_idx, (channel, t_sec, vec, interp) in enumerate(kf_list):
                if channel not in ("rotation", "position", "scale"):
                    raise ValueError(f"Invalid keyframe channel '{channel}'")
                keyframes.append(
                    {
                        "channel": channel,
                        "data_points": [
                            {
                                "x": f"{vec[0]:.3f}".rstrip("0").rstrip(".") or "0",
                                "y": f"{vec[1]:.3f}".rstrip("0").rstrip(".") or "0",
                                "z": f"{vec[2]:.3f}".rstrip("0").rstrip(".") or "0",
                            }
                        ],
                        "uuid": _det_uuid(f"{self.model_name}:kf:{name}:{bone_name}:{channel}:{k_idx}"),
                        "time": round(float(t_sec), 4),
                        "color": -1,
                        "interpolation": interp,
                    }
                )
            animators[bone_uuid] = {
                "name": bone_name,
                "type": "bone",
                "keyframes": keyframes,
            }
        self.animations.append(
            {
                "uuid": anim_uuid,
                "name": name,
                "loop": loop,
                "override": override,
                "selected": False,
                "length": round(float(length), 4),
                "snapping": int(snapping),
                "animators": animators,
            }
        )

    def _serialize_outliner_node(self, bone_name: str) -> Dict[str, Any]:
        node = self.bones[bone_name]
        children_out: List[Any] = list(node.cubes)
        for child_name in node.children:
            children_out.append(self._serialize_outliner_node(child_name))
        out: Dict[str, Any] = {
            "name": node.name,
            "origin": node.origin,
            "color": node.color_idx,
            "uuid": node.uuid_str,
            "export": True,
            "visibility": True,
            "isOpen": True,
            "children": children_out,
        }
        if any(abs(v) > 1e-6 for v in node.rotation):
            out["rotation"] = node.rotation
        return out

    def build_dict(self) -> Tuple[Dict[str, Any], bytes, bytes]:
        png_bytes, emissive_bytes, cube_faces = self._pack_and_bake_atlas()
        b64_png = base64.b64encode(png_bytes).decode("ascii")
        b64_emissive = base64.b64encode(emissive_bytes).decode("ascii")
        res_w, res_h = self.resolution

        elements_out: List[Dict[str, Any]] = []
        for cube in self.cubes:
            el_dict: Dict[str, Any] = {
                "name": cube.name,
                "box_uv": False,
                "rescale": False,
                "locked": False,
                "from": cube.from_xyz,
                "to": cube.to_xyz,
                "inflate": round(cube.inflate, 4) if abs(cube.inflate) > 1e-6 else 0,
                "rotation": cube.rotation,
                "origin": cube.origin,
                "color": cube.color_idx,
                "type": "cube",
                "uuid": cube.uuid_str,
                "faces": cube_faces[cube.uuid_str],
            }
            elements_out.append(el_dict)

        outliner_out = [self._serialize_outliner_node(b) for b in self.root_bones]

        textures_out: List[Dict[str, Any]] = [
            {
                "path": f"{self.model_name}.png",
                "name": f"{self.model_name}.png",
                "folder": "",
                "namespace": self.namespace,
                "id": "0",
                "width": res_w,
                "height": res_h,
                "uv_width": res_w,
                "uv_height": res_h,
                "saved": True,
                "uuid": _det_uuid(f"{self.model_name}:tex:0"),
                "source": f"data:image/png;base64,{b64_png}",
            }
        ]

        # Embed the ModelEngine v4 emissive layer (_e.png) directly inside .bbmodel textures
        # so blueprints remain self-contained when copied into ModelEngine/blueprints/.
        with Image.open(io.BytesIO(emissive_bytes)) as em_check:
            em_alpha = np.array(em_check.convert("RGBA"))[:, :, 3]
            if bool(np.any(em_alpha > 0)):
                textures_out.append(
                    {
                        "path": f"{self.model_name}_e.png",
                        "name": f"{self.model_name}_e.png",
                        "folder": "",
                        "namespace": self.namespace,
                        "id": "1",
                        "width": res_w,
                        "height": res_h,
                        "uv_width": res_w,
                        "uv_height": res_h,
                        "render_mode": "emissive",
                        "saved": True,
                        "uuid": _det_uuid(f"{self.model_name}:tex:1"),
                        "source": f"data:image/png;base64,{b64_emissive}",
                    }
                )

        doc = {
            "meta": {
                "format_version": "4.10",
                "model_format": "free",
                "box_uv": False,
            },
            "name": self.model_name,
            "model_identifier": self.model_name,
            "visible_box": [2, 3, 0],
            "resolution": {"width": res_w, "height": res_h},
            "elements": elements_out,
            "outliner": outliner_out,
            "textures": textures_out,
            "animations": self.animations,
        }
        return doc, png_bytes, emissive_bytes

    def export(self, out_path: Path, export_textures: bool = True) -> Path:
        data, png_bytes, emissive_bytes = self.build_dict()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(data, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
        if export_textures:
            albedo_path = out_path.with_suffix(".png")
            emissive_path = out_path.with_name(f"{out_path.stem}_e.png")
            albedo_path.write_bytes(png_bytes)
            emissive_path.write_bytes(emissive_bytes)
        return out_path


def build_volcanic_guardian_bbmodel(
    out_path: Path,
    theme: str = "volcanic_obsidian",
    engine: Optional[OklabPaletteEngine] = None,
    namespace: str = "omnisamp",
    resolution: Optional[Tuple[int, int]] = (128, 128),
    compress_png: bool = True,
    export_textures: bool = True,
    theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
) -> Path:
    """Build a ModelEngine v4 3D Volcanic Guardian RPG boss rig with zero-overlap geometry."""
    asm = BbmodelAssembler(
        "volcanic_guardian",
        theme=theme,
        resolution=resolution,
        palette_engine=engine,
        namespace=namespace,
        compress_png=compress_png,
        theme_registry=theme_registry,
    )

    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root", color_idx=2)
    asm.add_bone("eye", [0, 32, 0], parent="root", color_idx=3)
    asm.add_bone("tag_name", [0, 45, 0], parent="root", color_idx=4)
    asm.add_bone("body", [0, 14, 0], parent="root", color_idx=0)
    asm.add_bone("h_head", [0, 28.4, 0], parent="body", color_idx=1)
    asm.add_bone("chest_core", [0, 21.0, -5.8], parent="body", color_idx=5)
    asm.add_bone("left_arm", [10.4, 25.0, 0], parent="body", color_idx=6)
    asm.add_bone("right_arm", [-10.4, 25.0, 0], parent="body", color_idx=6)
    asm.add_bone("weapon", [-10.4, 10.6, -5.0], parent="right_arm", rotation=[-12, 0, 0], color_idx=7)
    asm.add_bone("left_leg", [4.0, 11.0, 0], parent="body", color_idx=0)
    asm.add_bone("right_leg", [-4.0, 11.0, 0], parent="body", color_idx=0)

    # Square-footprint ModelEngine hitbox (X == Z == 22)
    asm.add_cube("hitbox", "hitbox_bounds", [-11, 0, -11], [11, 39, 11], origin=[0, 0, 0], is_hitbox=True)

    # Cleanly segmented armored obsidian torso, inflated belt & collar, back vents, and magma furnace
    asm.add_cube("body", "waist_core", [-5.0, 11.05, -4.0], [5.0, 13.15, 4.0], material="grip", detail="grip_wrap")
    asm.add_cube("body", "belt_girdle", [-5.8, 13.40, -4.4], [5.8, 15.00, 4.4], material="gold", detail="armor_plate", inflate=0.20)
    asm.add_cube("body", "chest_armor", [-7.0, 15.30, -5.0], [7.0, 26.80, 5.0], material="primary", detail="obsidian_plate")
    asm.add_cube("body", "collar_guard", [-5.0, 27.05, -4.0], [5.0, 28.60, 4.0], material="accent", detail="armor_plate", inflate=0.15)
    asm.add_cube("body", "back_vent_upper", [-2.6, 21.4, 5.05], [2.6, 26.8, 7.6], material="iron", detail="rune_pillar")
    asm.add_cube("body", "back_vent_lower", [-2.0, 16.0, 5.05], [2.0, 21.2, 7.1], material="gem", detail="magma_core")
    asm.add_cube("chest_core", "chest_magma_core", [-3.0, 18.4, -6.5], [3.0, 23.8, -5.06], material="gem", detail="magma_core")

    # Horned knight/golem head cleanly seated above collar_guard (y >= 28.80)
    asm.add_cube("h_head", "helm_main", [-4.5, 28.85, -4.5], [4.5, 36.85, 4.5], material="primary", detail="visor_face")
    asm.add_cube("h_head", "helm_crest", [-1.5, 36.90, -3.5], [1.5, 40.4, 3.5], material="gold", detail="armor_plate")
    asm.add_cube(
        "h_head",
        "horn_left_base",
        [5.0, 33.4, -1.5],
        [9.0, 36.0, 1.5],
        origin=[5.0, 34.7, 0],
        rotation=[0, 0, 18],
        material="horn_dark",
        detail="horn_carved",
    )
    asm.add_cube(
        "h_head",
        "horn_left_tip",
        [8.6, 37.2, -1.1],
        [10.8, 42.6, 1.1],
        origin=[9.7, 37.5, 0],
        rotation=[0, 0, -8],
        material="gem",
        detail="magma_core",
    )
    asm.add_cube(
        "h_head",
        "horn_right_base",
        [-9.0, 33.4, -1.5],
        [-5.0, 36.0, 1.5],
        origin=[-5.0, 34.7, 0],
        rotation=[0, 0, -18],
        material="horn_dark",
        detail="horn_carved",
    )
    asm.add_cube(
        "h_head",
        "horn_right_tip",
        [-10.8, 37.2, -1.1],
        [-8.6, 42.6, 1.1],
        origin=[-9.7, 37.5, 0],
        rotation=[0, 0, 8],
        material="gem",
        detail="magma_core",
    )

    # Left arm cleanly outboard of torso (x >= 7.2) with inflated wrist cuff
    asm.add_cube("left_arm", "l_pauldron", [7.2, 22.1, -4.5], [14.4, 28.6, 4.5], material="primary", detail="obsidian_plate")
    asm.add_cube("left_arm", "l_pauldron_spike", [9.6, 28.65, -1.5], [12.1, 32.3, 1.5], material="gold", detail="armor_plate")
    asm.add_cube("left_arm", "l_upper_arm", [8.0, 15.4, -3.0], [12.5, 22.05, 3.0], material="grip", detail="grip_wrap")
    asm.add_cube("left_arm", "l_gauntlet_cuff", [7.8, 13.7, -3.3], [12.7, 15.1, 3.3], material="gold", detail="armor_plate", inflate=0.15)
    asm.add_cube("left_arm", "l_gauntlet", [7.6, 8.0, -3.5], [12.9, 13.5, 3.5], material="primary", detail="obsidian_plate")
    asm.add_cube("left_arm", "l_knuckle_glow", [8.6, 9.0, -4.9], [11.9, 12.0, -3.56], material="gem", detail="magma_core")

    # Right arm (mirrored, cleanly outboard of torso x <= -7.2)
    asm.add_cube("right_arm", "r_pauldron", [-14.4, 22.1, -4.5], [-7.2, 28.6, 4.5], material="primary", detail="obsidian_plate")
    asm.add_cube("right_arm", "r_pauldron_spike", [-12.1, 28.65, -1.5], [-9.6, 32.3, 1.5], material="gold", detail="armor_plate")
    asm.add_cube("right_arm", "r_upper_arm", [-12.5, 15.4, -3.0], [-8.0, 22.05, 3.0], material="grip", detail="grip_wrap")
    asm.add_cube("right_arm", "r_gauntlet_cuff", [-12.7, 13.7, -3.3], [-7.8, 15.1, 3.3], material="gold", detail="armor_plate", inflate=0.15)
    asm.add_cube("right_arm", "r_gauntlet", [-12.9, 8.0, -3.5], [-7.6, 13.5, 3.5], material="primary", detail="obsidian_plate")

    # 3D Volcanic Claymore cleanly forward of right gauntlet (zero overlap even under bone rotation)
    asm.add_cube("weapon", "sword_pommel", [-11.4, 9.4, -5.8], [-9.4, 11.8, -4.2], material="gold", detail="armor_plate")
    asm.add_cube("weapon", "sword_grip", [-11.0, 9.8, -11.2], [-9.8, 11.4, -5.85], material="grip", detail="grip_wrap")
    asm.add_cube("weapon", "sword_guard", [-12.0, 7.0, -13.6], [-8.8, 14.2, -11.45], material="gold", detail="armor_plate", inflate=0.15)
    asm.add_cube("weapon", "sword_guard_gem_l", [-12.9, 9.6, -13.3], [-12.20, 11.6, -11.75], material="gem", detail="magma_core")
    asm.add_cube("weapon", "sword_guard_gem_r", [-8.60, 9.6, -13.3], [-7.9, 11.6, -11.75], material="gem", detail="magma_core")
    asm.add_cube("weapon", "sword_blade_upper", [-11.1, 11.25, -28.0], [-9.7, 13.1, -13.85], material="primary", detail="blade_edge")
    asm.add_cube("weapon", "sword_blade_core", [-11.1, 10.05, -26.8], [-9.7, 11.15, -13.85], material="gem", detail="magma_core")
    asm.add_cube("weapon", "sword_blade_lower", [-11.1, 8.1, -28.0], [-9.7, 9.95, -13.85], material="primary", detail="blade_edge")
    asm.add_cube("weapon", "sword_blade_tip", [-10.9, 9.1, -31.8], [-9.9, 12.1, -28.05], material="primary", detail="blade_rune")

    # Articulated armored legs cleanly segmented in Y and forward knee plates cleanly outside greaves
    asm.add_cube("left_leg", "l_thigh", [1.5, 6.55, -3.0], [6.5, 11.0, 3.0], material="grip", detail="grip_wrap")
    asm.add_cube("left_leg", "l_greave", [1.0, 0.0, -3.5], [7.0, 6.50, 3.5], material="primary", detail="obsidian_plate")
    asm.add_cube("left_leg", "l_knee_plate", [2.0, 5.2, -4.8], [6.0, 8.2, -3.60], material="gold", detail="armor_plate")

    asm.add_cube("right_leg", "r_thigh", [-6.5, 6.55, -3.0], [-1.5, 11.0, 3.0], material="grip", detail="grip_wrap")
    asm.add_cube("right_leg", "r_greave", [-7.0, 0.0, -3.5], [-1.0, 6.50, 3.5], material="primary", detail="obsidian_plate")
    asm.add_cube("right_leg", "r_knee_plate", [-6.0, 5.2, -4.8], [-2.0, 8.2, -3.60], material="gold", detail="armor_plate")

    # Keyframed animations: idle, walk, attack
    asm.add_animation(
        name="idle",
        loop="loop",
        length=2.0,
        tracks={
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.0, (0.0, 1.0, 0.0), "catmullrom"),
                ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.65, (3.0, -12.0, 0.0), "catmullrom"),
                ("rotation", 1.35, (-2.0, 12.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "right_arm": [
                ("rotation", 0.0, (-8.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.0, (-14.0, 0.0, -4.0), "catmullrom"),
                ("rotation", 2.0, (-8.0, 0.0, 0.0), "catmullrom"),
            ],
            "left_arm": [
                ("rotation", 0.0, (4.0, 0.0, 3.0), "catmullrom"),
                ("rotation", 1.0, (-4.0, 0.0, 6.0), "catmullrom"),
                ("rotation", 2.0, (4.0, 0.0, 3.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        name="walk",
        loop="loop",
        length=1.0,
        tracks={
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.25, (0.0, 1.2, 0.0), "catmullrom"),
                ("position", 0.5, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.75, (0.0, 1.2, 0.0), "catmullrom"),
                ("position", 1.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "left_leg": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.25, (-28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.5, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.75, (28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "right_leg": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.25, (28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.5, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.75, (-28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "left_arm": [
                ("rotation", 0.0, (0.0, 0.0, 4.0), "catmullrom"),
                ("rotation", 0.25, (24.0, 0.0, 4.0), "catmullrom"),
                ("rotation", 0.5, (0.0, 0.0, 4.0), "catmullrom"),
                ("rotation", 0.75, (-24.0, 0.0, 4.0), "catmullrom"),
                ("rotation", 1.0, (0.0, 0.0, 4.0), "catmullrom"),
            ],
            "right_arm": [
                ("rotation", 0.0, (-12.0, 0.0, -4.0), "catmullrom"),
                ("rotation", 0.25, (-28.0, 0.0, -4.0), "catmullrom"),
                ("rotation", 0.5, (-12.0, 0.0, -4.0), "catmullrom"),
                ("rotation", 0.75, (10.0, 0.0, -4.0), "catmullrom"),
                ("rotation", 1.0, (-12.0, 0.0, -4.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        name="attack",
        loop="once",
        length=0.9,
        tracks={
            "body": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.28, (-10.0, 22.0, 0.0), "catmullrom"),
                ("rotation", 0.52, (16.0, -24.0, 0.0), "catmullrom"),
                ("rotation", 0.9, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "right_arm": [
                ("rotation", 0.0, (-8.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.28, (-115.0, 12.0, -15.0), "catmullrom"),
                ("rotation", 0.52, (46.0, -18.0, 10.0), "catmullrom"),
                ("rotation", 0.9, (-8.0, 0.0, 0.0), "catmullrom"),
            ],
            "weapon": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 0.28, (-18.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.52, (28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.9, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    return asm.export(out_path, export_textures=export_textures)


def build_mythic_crate_pedestal_bbmodel(
    out_path: Path,
    theme: str = "amethyst_void",
    engine: Optional[OklabPaletteEngine] = None,
    namespace: str = "omnisamp",
    resolution: Optional[Tuple[int, int]] = (128, 128),
    compress_png: bool = True,
    export_textures: bool = True,
    theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
) -> Path:
    """Build an animated spinning Mythic Crate Pedestal .bbmodel with zero-overlap geometry."""
    asm = BbmodelAssembler(
        "mythic_crate_pedestal",
        theme=theme,
        resolution=resolution,
        palette_engine=engine,
        namespace=namespace,
        compress_png=compress_png,
        theme_registry=theme_registry,
    )

    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root", color_idx=2)
    asm.add_bone("eye", [0, 20, 0], parent="root", color_idx=3)
    asm.add_bone("tag_name", [0, 42, 0], parent="root", color_idx=4)
    asm.add_bone("body", [0, 0, 0], parent="root", color_idx=0)
    asm.add_bone("crate_core", [0, 18, 0], parent="body", color_idx=1)
    asm.add_bone("crystal_top", [0, 31, 0], parent="body", color_idx=5)
    asm.add_bone("ward_ring", [0, 18, 0], parent="body", color_idx=6)

    # Square footprint hitbox (X == Z == 24)
    asm.add_cube("hitbox", "hitbox_bounds", [-12, 0, -12], [12, 36, 12], origin=[0, 0, 0], is_hitbox=True)

    # Stepped chiseled stone & gilded pedestal base (clean non-coplanar vertical tiers)
    asm.add_cube("body", "pedestal_step1", [-12.0, 0.0, -12.0], [12.0, 3.6, 12.0], material="stone", detail="pedestal_stone")
    asm.add_cube("body", "pedestal_step2", [-8.2, 3.66, -8.2], [8.2, 6.6, 8.2], material="gold", detail="armor_plate")
    asm.add_cube("body", "pedestal_deck", [-6.8, 6.66, -6.8], [6.8, 9.4, 6.8], material="stone", detail="pedestal_stone")
    asm.add_cube("body", "altar_rune_pad", [-4.4, 9.46, -4.4], [4.4, 10.4, 4.4], material="amethyst", detail="magma_core")

    # 4 corner runic obelisk pillars placed strictly outside pedestal_step2 (|x|,|z| in 8.8..11.8)
    corners = [(-11.8, -11.8), (8.8, -11.8), (-11.8, 8.8), (8.8, 8.8)]
    for idx, (cx, cz) in enumerate(corners):
        asm.add_cube("body", f"pillar_{idx}_shaft", [cx, 3.66, cz], [cx + 3.0, 17.5, cz + 3.0], material="stone", detail="rune_pillar")
        asm.add_cube("body", f"pillar_{idx}_cap", [cx - 0.3, 17.72, cz - 0.3], [cx + 3.3, 19.6, cz + 3.3], material="gold", detail="armor_plate", inflate=0.15)
        asm.add_cube("body", f"pillar_{idx}_gem", [cx + 0.5, 19.85, cz + 0.5], [cx + 2.5, 23.0, cz + 2.5], material="amethyst", detail="magma_core")

    # Floating rotating weathered-wood mythic treasure crate with gilded iron brackets
    asm.add_cube("crate_core", "crate_box", [-5.5, 13.0, -5.5], [5.5, 21.3, 5.5], material="wood", detail="crate_wood")
    asm.add_cube("crate_core", "crate_lid", [-5.8, 21.62, -5.8], [5.8, 24.3, 5.8], material="gold", detail="armor_plate", inflate=0.15)
    asm.add_cube("crate_core", "crate_lid_crown", [-3.4, 24.55, -3.4], [3.4, 25.6, 3.4], material="primary", detail="armor_plate")
    asm.add_cube("crate_core", "crate_lock_front", [-1.5, 16.8, -6.5], [1.5, 21.0, -5.56], material="gold", detail="armor_plate")
    asm.add_cube("crate_core", "crate_lock_gem", [-0.9, 17.9, -7.2], [0.9, 19.9, -6.56], material="amethyst", detail="magma_core")
    asm.add_cube("crate_core", "crate_lock_back", [-1.5, 16.8, 5.56], [1.5, 21.0, 6.5], material="gold", detail="armor_plate")

    # Orbiting arcane ward plates in ward_ring (strictly clear of crate & pillars)
    asm.add_cube("ward_ring", "ward_north", [-2.4, 15.8, -9.8], [2.4, 19.8, -8.6], material="gold", detail="rune_pillar")
    asm.add_cube("ward_ring", "ward_south", [-2.4, 15.8, 8.6], [2.4, 19.8, 9.8], material="gold", detail="rune_pillar")
    asm.add_cube("ward_ring", "ward_east", [8.6, 15.8, -2.4], [9.8, 19.8, 2.4], material="gold", detail="rune_pillar")
    asm.add_cube("ward_ring", "ward_west", [-9.8, 15.8, -2.4], [-8.6, 19.8, 2.4], material="gold", detail="rune_pillar")

    # Floating levitating multi-tier mythic crystal cleanly stacked with zero overlap
    asm.add_cube(
        "crystal_top",
        "crystal_lower",
        [-1.6, 26.8, -1.6],
        [1.6, 29.3, 1.6],
        origin=[0, 28.05, 0],
        rotation=[0, 45, 0],
        material="primary",
        detail="magma_core",
    )
    asm.add_cube(
        "crystal_top",
        "crystal_core",
        [-2.3, 29.65, -2.3],
        [2.3, 32.85, 2.3],
        origin=[0, 31.25, 0],
        rotation=[0, 45, 0],
        material="amethyst",
        detail="magma_core",
        inflate=0.15,
    )
    asm.add_cube(
        "crystal_top",
        "crystal_spire",
        [-1.4, 33.2, -1.4],
        [1.4, 36.4, 1.4],
        origin=[0, 34.8, 0],
        rotation=[0, 45, 0],
        material="primary",
        detail="magma_core",
    )

    # Animations: idle (smooth hover + spin), spin (energized preview), open (crate burst reveal)
    asm.add_animation(
        name="idle",
        loop="loop",
        length=3.0,
        tracks={
            "crate_core": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 1.5, (0.0, 180.0, 0.0), "linear"),
                ("rotation", 3.0, (0.0, 360.0, 0.0), "linear"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.5, (0.0, 2.0, 0.0), "catmullrom"),
                ("position", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "crystal_top": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 1.5, (0.0, -180.0, 0.0), "linear"),
                ("rotation", 3.0, (0.0, -360.0, 0.0), "linear"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.5, (0.0, 2.6, 0.0), "catmullrom"),
                ("position", 3.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ward_ring": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 3.0, (0.0, -360.0, 0.0), "linear"),
            ],
        },
    )

    asm.add_animation(
        name="spin",
        loop="loop",
        length=1.2,
        tracks={
            "crate_core": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 1.2, (0.0, 360.0, 0.0), "linear"),
            ],
            "ward_ring": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 1.2, (0.0, -360.0, 0.0), "linear"),
            ],
        },
    )

    asm.add_animation(
        name="open",
        loop="once",
        length=1.2,
        tracks={
            "crate_core": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.4, (0.0, 5.5, 0.0), "catmullrom"),
                ("position", 0.8, (0.0, 4.0, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 0.6, (0.0, 540.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (0.0, 720.0, 0.0), "catmullrom"),
            ],
            "crystal_top": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.5, (1.4, 1.4, 1.4), "catmullrom"),
                ("scale", 1.2, (1.0, 1.0, 1.0), "catmullrom"),
            ],
        },
    )

    return asm.export(out_path, export_textures=export_textures)


def build_custom_weapon_3d_bbmodel(
    out_path: Path,
    theme: str = "celestial_diamond",
    engine: Optional[OklabPaletteEngine] = None,
    namespace: str = "omnisamp",
    resolution: Optional[Tuple[int, int]] = (64, 64),
    compress_png: bool = True,
    export_textures: bool = True,
    theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
) -> Path:
    """Build a standalone 3D custom voxel weapon .bbmodel with zero-overlap geometry."""
    asm = BbmodelAssembler(
        "custom_weapon_3d",
        theme=theme,
        resolution=resolution,
        palette_engine=engine,
        namespace=namespace,
        compress_png=compress_png,
        theme_registry=theme_registry,
    )
    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root", color_idx=2)
    asm.add_bone("body", [0, 16, 0], parent="root", color_idx=0)
    asm.add_bone("weapon", [0, 16, 0], parent="body", color_idx=1)
    asm.add_bone("blade_core_fx", [0, 26, 0], parent="weapon", color_idx=5)

    asm.add_cube("hitbox", "hitbox_bounds", [-7, 0, -7], [7, 38, 7], origin=[0, 0, 0], is_hitbox=True)

    # Segmented hilt with inflated brass collar and zero-overlap inlaid guard gems
    asm.add_cube("weapon", "pommel_gem", [-2.0, 0.4, -2.0], [2.0, 3.2, 2.0], material="gem", detail="magma_core")
    asm.add_cube("weapon", "pommel", [-2.8, 3.45, -2.8], [2.8, 6.2, 2.8], material="gold", detail="armor_plate", inflate=0.15)
    asm.add_cube("weapon", "grip_lower", [-1.6, 6.45, -1.6], [1.6, 10.2, 1.6], material="grip", detail="grip_wrap")
    asm.add_cube("weapon", "grip_ring", [-1.9, 10.45, -1.9], [1.9, 12.0, 1.9], material="gold", detail="armor_plate", inflate=0.15)
    asm.add_cube("weapon", "grip_upper", [-1.6, 12.25, -1.6], [1.6, 15.6, 1.6], material="grip", detail="grip_wrap")
    asm.add_cube("weapon", "crossguard", [-8.2, 15.7, -2.6], [8.2, 19.2, 2.6], material="gold", detail="armor_plate")
    asm.add_cube("weapon", "guard_gem_front", [-2.2, 16.1, -3.8], [2.2, 18.8, -2.66], material="gem", detail="magma_core")
    asm.add_cube("weapon", "guard_gem_back", [-2.2, 16.1, 2.66], [2.2, 18.8, 3.8], material="gem", detail="magma_core")

    # Split beveled blade edges flanking a central glowing rune core (0.06 voxel clearance)
    asm.add_cube("weapon", "ricasso_collar", [-3.4, 19.45, -1.8], [3.4, 22.0, 1.8], material="iron", detail="armor_plate", inflate=0.15)
    asm.add_cube("weapon", "blade_left", [-3.8, 22.25, -1.2], [-1.16, 37.6, 1.2], material="primary", detail="blade_edge")
    asm.add_cube("blade_core_fx", "blade_core", [-1.1, 22.25, -1.4], [1.1, 37.6, 1.4], material="gem", detail="magma_core")
    asm.add_cube("weapon", "blade_right", [1.16, 22.25, -1.2], [3.8, 37.6, 1.2], material="primary", detail="blade_edge")
    asm.add_cube("weapon", "blade_tip", [-2.5, 37.7, -1.0], [2.5, 43.8, 1.0], material="primary", detail="blade_rune")

    asm.add_animation(
        name="idle",
        loop="loop",
        length=2.4,
        tracks={
            "weapon": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 2.4, (0.0, 360.0, 0.0), "linear"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, 2.0, 0.0), "catmullrom"),
                ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ]
        },
    )
    asm.add_animation(
        name="walk",
        loop="loop",
        length=1.0,
        tracks={
            "weapon": [
                ("rotation", 0.0, (0.0, 0.0, -8.0), "catmullrom"),
                ("rotation", 0.5, (0.0, 180.0, 8.0), "catmullrom"),
                ("rotation", 1.0, (0.0, 360.0, -8.0), "catmullrom"),
            ]
        },
    )
    asm.add_animation(
        name="attack",
        loop="once",
        length=0.6,
        tracks={
            "weapon": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.25, (-70.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (55.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (0.0, 0.0, 0.0), "catmullrom"),
            ]
        },
    )
    return asm.export(out_path, export_textures=export_textures)


def build_sky_dragon_pet_bbmodel(
    out_path: Path,
    theme: str = "celestial_diamond",
    engine: Optional[OklabPaletteEngine] = None,
    namespace: str = "omnisamp",
    resolution: Optional[Tuple[int, int]] = (64, 64),
    compress_png: bool = True,
    export_textures: bool = True,
    theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
) -> Path:
    """Build a multi-bone articulated flying Sky Dragon Pet .bbmodel with zero-overlap geometry."""
    asm = BbmodelAssembler(
        "sky_dragon_pet",
        theme=theme,
        resolution=resolution,
        palette_engine=engine,
        namespace=namespace,
        compress_png=compress_png,
        theme_registry=theme_registry,
    )

    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root", color_idx=2)
    asm.add_bone("eye", [0, 14, -9], parent="root", color_idx=3)
    asm.add_bone("tag_name", [0, 26, 0], parent="root", color_idx=4)
    asm.add_bone("body", [0, 10, 0], parent="root", color_idx=0)
    asm.add_bone("p_mount", [0, 14.5, 0.0], parent="body", color_idx=3)
    asm.add_bone("h_head", [0, 13.8, -7.4], parent="body", color_idx=1)
    asm.add_bone("left_wing", [4.2, 13.0, -1.0], parent="body", color_idx=6)
    asm.add_bone("right_wing", [-4.2, 13.0, -1.0], parent="body", color_idx=6)
    asm.add_bone("tail_1", [0, 10.0, 5.2], parent="body", color_idx=7)
    asm.add_bone("tail_2", [0, 10.0, 11.6], parent="tail_1", color_idx=7)
    asm.add_bone("chest_core", [0, 10.8, -5.8], parent="body", color_idx=5)

    # Square footprint ModelEngine hitbox (X == Z == 14)
    asm.add_cube("hitbox", "hitbox_bounds", [-7, 0, -7], [7, 19, 7], origin=[0, 0, 0], is_hitbox=True)

    # Sculpted scaled dragon torso, belly keel, inflated saddle collar, dorsal spines, tucked claws
    asm.add_cube("body", "torso_main", [-4.2, 8.2, -5.0], [4.2, 14.4, 5.2], material="primary", detail="dragon_body")
    asm.add_cube("body", "chest_keel", [-3.2, 6.6, -4.6], [3.2, 8.12, 4.4], material="grip", detail="scales")
    asm.add_cube("body", "dorsal_spine_1", [-1.0, 14.46, -3.8], [1.0, 16.8, -0.6], material="gold", detail="armor_plate")
    asm.add_cube("body", "dorsal_spine_2", [-1.0, 14.46, 0.6], [1.0, 16.6, 4.0], material="gold", detail="armor_plate")
    asm.add_cube("body", "neck_collar", [-2.6, 11.2, -6.3], [2.6, 14.2, -5.22], material="gold", detail="armor_plate", inflate=0.15)
    asm.add_cube("body", "neck_bridge", [-2.3, 11.6, -7.65], [2.3, 14.8, -6.50], material="primary", detail="dragon_body")

    # Tucked talons cleanly seated below chest_keel (y <= 6.52)
    asm.add_cube("body", "claw_left_front", [1.6, 4.2, -4.2], [4.0, 6.52, -1.6], material="grip", detail="armor_plate")
    asm.add_cube("body", "claw_right_front", [-4.0, 4.2, -4.2], [-1.6, 6.52, -1.6], material="grip", detail="armor_plate")
    asm.add_cube("body", "claw_left_rear", [1.6, 4.2, 1.4], [4.0, 6.52, 4.0], material="grip", detail="armor_plate")
    asm.add_cube("body", "claw_right_rear", [-4.0, 4.2, 1.4], [-1.6, 6.52, 4.0], material="grip", detail="armor_plate")

    # Emissive chest star crystal cleanly forward of torso + floating crown halo above head
    asm.add_cube("chest_core", "chest_star_core", [-1.6, 8.4, -6.5], [1.6, 10.8, -5.18], material="gold", detail="magma_core")
    asm.add_cube("chest_core", "crown_halo_gem", [-1.1, 20.0, -11.4], [1.1, 22.2, -9.2], origin=[0, 21.1, -10.3], rotation=[0, 45, 0], material="gold", detail="magma_core")

    # Articulated horned dragon head with glowing eyes on north (-Z) face
    asm.add_cube("h_head", "head_skull", [-3.6, 11.8, -13.2], [3.6, 17.4, -7.75], material="primary", detail="dragon_head")
    asm.add_cube("h_head", "snout_upper", [-2.5, 12.7, -16.6], [2.5, 15.5, -13.28], material="primary", detail="dragon_snout_upper")
    asm.add_cube("h_head", "jaw_lower", [-2.1, 10.9, -15.8], [2.1, 12.62, -13.28], material="grip", detail="dragon_snout_lower")
    asm.add_cube("h_head", "head_crest", [-1.0, 17.46, -12.0], [1.0, 19.2, -8.2], material="gold", detail="armor_plate")
    asm.add_cube(
        "h_head",
        "horn_l_base",
        [3.85, 16.4, -10.2],
        [6.1, 18.6, -8.0],
        origin=[3.85, 17.4, -9.1],
        rotation=[16, 12, 16],
        material="horn_dark",
        detail="horn_carved",
    )
    asm.add_cube(
        "h_head",
        "horn_l_tip",
        [6.0, 19.1, -8.8],
        [7.9, 22.9, -6.9],
        origin=[6.8, 19.4, -7.9],
        rotation=[22, 10, 10],
        material="horn_dark",
        detail="horn_carved",
    )
    asm.add_cube(
        "h_head",
        "horn_r_base",
        [-6.1, 16.4, -10.2],
        [-3.85, 18.6, -8.0],
        origin=[-3.85, 17.4, -9.1],
        rotation=[16, -12, -16],
        material="horn_dark",
        detail="horn_carved",
    )
    asm.add_cube(
        "h_head",
        "horn_r_tip",
        [-7.9, 19.1, -8.8],
        [-6.0, 22.9, -6.9],
        origin=[-6.8, 19.4, -7.9],
        rotation=[22, -10, -10],
        material="horn_dark",
        detail="horn_carved",
    )

    # Left articulated sweeping wing (strictly separated leading spars & trailing membranes, zero overlap)
    asm.add_cube("left_wing", "lw_spar_inner", [4.4, 12.8, -3.0], [13.4, 14.8, -1.0], origin=[4.4, 13.8, -2.0], rotation=[0, 5, 10], material="grip", detail="armor_plate")
    asm.add_cube("left_wing", "lw_mem_inner", [4.4, 12.8, -0.85], [13.4, 14.2, 8.2], origin=[4.4, 13.8, -2.0], rotation=[0, 5, 10], material="primary", detail="wing_membrane")
    asm.add_cube("left_wing", "lw_spar_outer", [15.7, 14.4, -4.0], [25.1, 16.2, -2.1], origin=[15.7, 15.2, -3.0], rotation=[0, -6, -8], material="grip", detail="armor_plate")
    asm.add_cube("left_wing", "lw_mem_outer", [15.7, 14.4, -1.95], [25.1, 15.8, 6.8], origin=[15.7, 15.2, -3.0], rotation=[0, -6, -8], material="primary", detail="wing_membrane")

    # Right articulated sweeping wing (mirrored)
    asm.add_cube("right_wing", "rw_spar_inner", [-13.4, 12.8, -3.0], [-4.4, 14.8, -1.0], origin=[-4.4, 13.8, -2.0], rotation=[0, -5, -10], material="grip", detail="armor_plate")
    asm.add_cube("right_wing", "rw_mem_inner", [-13.4, 12.8, -0.85], [-4.4, 14.2, 8.2], origin=[-4.4, 13.8, -2.0], rotation=[0, -5, -10], material="primary", detail="wing_membrane")
    asm.add_cube("right_wing", "rw_spar_outer", [-25.1, 14.4, -4.0], [-15.7, 16.2, -2.1], origin=[-15.7, 15.2, -3.0], rotation=[0, 6, 8], material="grip", detail="armor_plate")
    asm.add_cube("right_wing", "rw_mem_outer", [-25.1, 14.4, -1.95], [-15.7, 15.8, 6.8], origin=[-15.7, 15.2, -3.0], rotation=[0, 6, 8], material="primary", detail="wing_membrane")

    # Two-segment articulated dragon tail ending in gilded spade fin (clean Z segmentation)
    asm.add_cube("tail_1", "tail_seg1", [-2.4, 8.6, 5.28], [2.4, 12.4, 12.2], material="primary", detail="dragon_body")
    asm.add_cube("tail_1", "tail_fin1", [-0.7, 12.46, 6.4], [0.7, 14.5, 11.2], material="gold", detail="armor_plate")
    asm.add_cube("tail_2", "tail_seg2", [-1.6, 9.0, 12.28], [1.6, 11.8, 18.8], material="primary", detail="dragon_body")
    asm.add_cube("tail_2", "tail_spade", [-3.4, 9.5, 18.88], [3.4, 11.1, 23.6], material="gold", detail="armor_plate")

    # 4 Standard ModelEngine animations: idle, walk, fly, attack
    asm.add_animation(
        name="idle",
        loop="loop",
        length=1.8,
        tracks={
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.9, (0.0, 1.8, 0.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "left_wing": [
                ("rotation", 0.0, (0.0, 0.0, -18.0), "catmullrom"),
                ("rotation", 0.9, (0.0, 0.0, 26.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, -18.0), "catmullrom"),
            ],
            "right_wing": [
                ("rotation", 0.0, (0.0, 0.0, 18.0), "catmullrom"),
                ("rotation", 0.9, (0.0, 0.0, -26.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 18.0), "catmullrom"),
            ],
            "tail_1": [
                ("rotation", 0.0, (-8.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.9, (10.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (-8.0, 0.0, 0.0), "catmullrom"),
            ],
            "tail_2": [
                ("rotation", 0.0, (12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.9, (-14.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (12.0, 0.0, 0.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (4.0, -10.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (-3.0, 10.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        name="walk",
        loop="loop",
        length=0.8,
        tracks={
            "body": [
                ("rotation", 0.0, (8.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.4, (12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.8, (8.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.0, (0.0, 0.5, 0.0), "catmullrom"),
                ("position", 0.4, (0.0, 2.2, 0.0), "catmullrom"),
                ("position", 0.8, (0.0, 0.5, 0.0), "catmullrom"),
            ],
            "left_wing": [
                ("rotation", 0.0, (0.0, 0.0, -32.0), "catmullrom"),
                ("rotation", 0.4, (0.0, 0.0, 38.0), "catmullrom"),
                ("rotation", 0.8, (0.0, 0.0, -32.0), "catmullrom"),
            ],
            "right_wing": [
                ("rotation", 0.0, (0.0, 0.0, 32.0), "catmullrom"),
                ("rotation", 0.4, (0.0, 0.0, -38.0), "catmullrom"),
                ("rotation", 0.8, (0.0, 0.0, 32.0), "catmullrom"),
            ],
            "tail_1": [
                ("rotation", 0.0, (0.0, -14.0, 0.0), "catmullrom"),
                ("rotation", 0.4, (0.0, 14.0, 0.0), "catmullrom"),
                ("rotation", 0.8, (0.0, -14.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        name="fly",
        loop="loop",
        length=0.7,
        tracks={
            "body": [
                ("rotation", 0.0, (14.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.35, (6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.7, (14.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.0, (0.0, 1.0, 0.0), "catmullrom"),
                ("position", 0.35, (0.0, 3.8, 0.0), "catmullrom"),
                ("position", 0.7, (0.0, 1.0, 0.0), "catmullrom"),
            ],
            "left_wing": [
                ("rotation", 0.0, (0.0, 8.0, -44.0), "catmullrom"),
                ("rotation", 0.35, (0.0, -10.0, 48.0), "catmullrom"),
                ("rotation", 0.7, (0.0, 8.0, -44.0), "catmullrom"),
            ],
            "right_wing": [
                ("rotation", 0.0, (0.0, -8.0, 44.0), "catmullrom"),
                ("rotation", 0.35, (0.0, 10.0, -48.0), "catmullrom"),
                ("rotation", 0.7, (0.0, -8.0, 44.0), "catmullrom"),
            ],
            "tail_1": [
                ("rotation", 0.0, (-12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.35, (14.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.7, (-12.0, 0.0, 0.0), "catmullrom"),
            ],
            "tail_2": [
                ("rotation", 0.0, (16.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.35, (-18.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.7, (16.0, 0.0, 0.0), "catmullrom"),
            ],
            "chest_core": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.35, (1.28, 1.28, 1.28), "catmullrom"),
                ("scale", 0.7, (1.0, 1.0, 1.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        name="attack",
        loop="once",
        length=0.85,
        tracks={
            "body": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.28, (-20.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.52, (24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.85, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.28, (-18.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.52, (16.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.85, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "left_wing": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.28, (0.0, -28.0, 42.0), "catmullrom"),
                ("rotation", 0.52, (0.0, 18.0, -34.0), "catmullrom"),
                ("rotation", 0.85, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "right_wing": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.28, (0.0, 28.0, -42.0), "catmullrom"),
                ("rotation", 0.52, (0.0, -18.0, 34.0), "catmullrom"),
                ("rotation", 0.85, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "chest_core": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.45, (1.55, 1.55, 1.55), "catmullrom"),
                ("scale", 0.85, (1.0, 1.0, 1.0), "catmullrom"),
            ],
        },
    )

    return asm.export(out_path, export_textures=export_textures)


def build_ornate_greatsword_3d_bbmodel(
    out_path: Path,
    theme: str = "solar_gold",
    engine: Optional[OklabPaletteEngine] = None,
    namespace: str = "omnisamp",
    resolution: Optional[Tuple[int, int]] = (64, 64),
    compress_png: bool = True,
    export_textures: bool = True,
    theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
) -> Path:
    """Build a detailed 3D handheld ornate RPG greatsword with zero-overlap geometry and inflate collars."""
    asm = BbmodelAssembler(
        "ornate_greatsword_3d",
        theme=theme,
        resolution=resolution,
        palette_engine=engine,
        namespace=namespace,
        compress_png=compress_png,
        theme_registry=theme_registry,
    )

    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root", color_idx=2)
    asm.add_bone("body", [0, 18, 0], parent="root", color_idx=0)
    asm.add_bone("weapon", [0, 18, 0], parent="body", color_idx=1)
    asm.add_bone("blade_core_fx", [0, 30, 0], parent="weapon", color_idx=5)

    asm.add_cube("hitbox", "hitbox_bounds", [-9, 0, -9], [9, 46, 9], origin=[0, 0, 0], is_hitbox=True)

    # Pommel crystal + gilded cap + wrapped leather grip with inflated central collar
    asm.add_cube("weapon", "pommel_crystal", [-1.6, 0.4, -1.6], [1.6, 3.0, 1.6], origin=[0, 1.7, 0], rotation=[0, 45, 0], material="gem", detail="magma_core")
    asm.add_cube("weapon", "pommel_cap", [-2.4, 3.32, -2.4], [2.4, 5.4, 2.4], material="gold", detail="armor_plate", inflate=0.15)
    asm.add_cube("weapon", "grip_lower", [-1.3, 5.65, -1.3], [1.3, 9.6, 1.3], material="grip", detail="grip_wrap")
    asm.add_cube("weapon", "grip_collar", [-1.5, 9.85, -1.5], [1.5, 11.2, 1.5], material="gold", detail="armor_plate", inflate=0.15)
    asm.add_cube("weapon", "grip_upper", [-1.3, 11.45, -1.3], [1.3, 15.2, 1.3], material="grip", detail="grip_wrap")

    # Swept winged crossguard with inflated center hub, angled wing quillons, and front/back jewel medallions
    asm.add_cube("weapon", "guard_hub", [-3.8, 15.48, -2.2], [3.8, 18.2, 2.2], material="gold", detail="armor_plate", inflate=0.15)
    asm.add_cube("weapon", "guard_wing_l", [4.42, 16.0, -1.7], [10.2, 18.3, 1.7], origin=[4.42, 17.15, 0], rotation=[0, 0, 16], material="gold", detail="armor_plate")
    asm.add_cube("weapon", "guard_wing_r", [-10.2, 16.0, -1.7], [-4.42, 18.3, 1.7], origin=[-4.42, 17.15, 0], rotation=[0, 0, -16], material="gold", detail="armor_plate")
    asm.add_cube("weapon", "guard_gem_front", [-1.9, 15.8, -3.4], [1.9, 17.9, -2.45], material="gem", detail="magma_core")
    asm.add_cube("weapon", "guard_gem_back", [-1.9, 15.8, 2.45], [1.9, 17.9, 3.4], material="gem", detail="magma_core")

    # Forged ricasso + multi-cube beveled greatsword blade flanking recessed emissive rune spine
    asm.add_cube("weapon", "ricasso_block", [-3.4, 18.55, -1.5], [3.4, 21.8, 1.5], material="iron", detail="armor_plate", inflate=0.15)
    asm.add_cube("weapon", "blade_left", [-3.9, 22.05, -1.1], [-1.06, 40.2, 1.1], material="primary", detail="blade_edge")
    asm.add_cube("blade_core_fx", "blade_rune_strip", [-1.0, 22.05, -1.3], [1.0, 40.2, 1.3], material="gem", detail="magma_core")
    asm.add_cube("weapon", "blade_right", [1.06, 22.05, -1.1], [3.9, 40.2, 1.1], material="primary", detail="blade_edge")
    asm.add_cube("weapon", "blade_flange_l", [3.98, 25.0, -0.8], [5.3, 28.8, 0.8], material="accent", detail="blade_edge")
    asm.add_cube("weapon", "blade_flange_r", [-5.3, 25.0, -0.8], [-3.98, 28.8, 0.8], material="accent", detail="blade_edge")
    asm.add_cube("weapon", "blade_tip_lower", [-2.8, 40.28, -0.9], [2.8, 44.0, 0.9], material="primary", detail="blade_rune")
    asm.add_cube("weapon", "blade_tip_point", [-1.6, 44.08, -0.7], [1.6, 47.4, 0.7], material="primary", detail="blade_edge")

    asm.add_animation(
        name="idle",
        loop="loop",
        length=2.4,
        tracks={
            "weapon": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 2.4, (0.0, 360.0, 0.0), "linear"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, 2.2, 0.0), "catmullrom"),
                ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ]
        },
    )
    asm.add_animation(
        name="walk",
        loop="loop",
        length=1.0,
        tracks={
            "weapon": [
                ("rotation", 0.0, (0.0, 0.0, -10.0), "catmullrom"),
                ("rotation", 0.5, (0.0, 180.0, 10.0), "catmullrom"),
                ("rotation", 1.0, (0.0, 360.0, -10.0), "catmullrom"),
            ]
        },
    )
    asm.add_animation(
        name="attack",
        loop="once",
        length=0.7,
        tracks={
            "weapon": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.25, (-80.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.50, (60.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.70, (0.0, 0.0, 0.0), "catmullrom"),
            ]
        },
    )
    return asm.export(out_path, export_textures=export_textures)


def build_celestial_griffin_pet_bbmodel(
    out_path: Path,
    theme: str = "solar_gold",
    engine: Optional[OklabPaletteEngine] = None,
    namespace: str = "omnisamp",
    resolution: Optional[Tuple[int, int]] = (64, 64),
    compress_png: bool = True,
    export_textures: bool = True,
    theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
) -> Path:
    """Build an articulated winged Celestial Griffin Pet .bbmodel with zero-overlap geometry."""
    asm = BbmodelAssembler(
        "celestial_griffin_pet",
        theme=theme,
        resolution=resolution,
        palette_engine=engine,
        namespace=namespace,
        compress_png=compress_png,
        theme_registry=theme_registry,
    )

    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root", color_idx=2)
    asm.add_bone("eye", [0, 15, -9], parent="root", color_idx=3)
    asm.add_bone("tag_name", [0, 26, 0], parent="root", color_idx=4)
    asm.add_bone("body", [0, 10, 0], parent="root", color_idx=0)
    asm.add_bone("p_mount", [0, 14.5, 0.0], parent="body", color_idx=3)
    asm.add_bone("h_head", [0, 14.2, -6.8], parent="body", color_idx=1)
    asm.add_bone("left_wing", [4.2, 13.4, -1.0], parent="body", color_idx=6)
    asm.add_bone("right_wing", [-4.2, 13.4, -1.0], parent="body", color_idx=6)
    asm.add_bone("tail_1", [0, 10.6, 5.2], parent="body", color_idx=7)
    asm.add_bone("tail_2", [0, 10.6, 11.2], parent="tail_1", color_idx=7)
    asm.add_bone("chest_core", [0, 11.2, -5.8], parent="body", color_idx=5)

    asm.add_cube("hitbox", "hitbox_bounds", [-7, 0, -7], [7, 20, 7], origin=[0, 0, 0], is_hitbox=True)

    # Griffin lion-eagle body + inflated gilded chest harness + emissive sun emblem
    asm.add_cube("body", "torso_rear", [-4.2, 8.2, -0.4], [4.2, 14.4, 6.2], material="feather", detail="griffin_plumage")
    asm.add_cube("body", "harness_band", [-4.5, 8.35, -2.4], [4.5, 14.25, -0.72], material="gold", detail="armor_plate", inflate=0.20)
    asm.add_cube("body", "torso_front", [-4.4, 8.2, -6.2], [4.4, 14.6, -2.72], material="bone", detail="griffin_plumage")
    asm.add_cube("chest_core", "chest_sun_gem", [-1.8, 9.6, -7.6], [1.8, 12.8, -6.28], material="gem", detail="magma_core")

    # Articulated legs and dark forged talons cleanly seated below torso (y <= 8.12)
    asm.add_cube("body", "leg_fl", [1.6, 4.0, -5.6], [4.0, 8.12, -3.2], material="bone", detail="griffin_plumage")
    asm.add_cube("body", "talon_fl", [1.5, 2.2, -6.0], [4.1, 3.92, -3.0], material="iron", detail="armor_plate")
    asm.add_cube("body", "leg_fr", [-4.0, 4.0, -5.6], [-1.6, 8.12, -3.2], material="bone", detail="griffin_plumage")
    asm.add_cube("body", "talon_fr", [-4.1, 2.2, -6.0], [-1.5, 3.92, -3.0], material="iron", detail="armor_plate")
    asm.add_cube("body", "leg_bl", [1.6, 4.0, 2.4], [4.0, 8.12, 5.0], material="feather", detail="griffin_plumage")
    asm.add_cube("body", "paw_bl", [1.5, 2.2, 2.2], [4.1, 3.92, 5.2], material="grip", detail="armor_plate")
    asm.add_cube("body", "leg_br", [-4.0, 4.0, 2.4], [-1.6, 8.12, 5.0], material="feather", detail="griffin_plumage")
    asm.add_cube("body", "paw_br", [-4.1, 2.2, 2.2], [-1.5, 3.92, 5.2], material="grip", detail="armor_plate")

    # Eagle neck, head, hooked gilded beak, and swept ear-crest feathers (strictly clear of skull)
    asm.add_cube("h_head", "neck_collar", [-2.6, 14.85, -7.0], [2.6, 16.4, -4.0], material="gold", detail="armor_plate", inflate=0.15)
    asm.add_cube("h_head", "head_skull", [-3.6, 16.65, -12.0], [3.6, 22.0, -5.8], material="bone", detail="griffin_head")
    asm.add_cube("h_head", "beak_upper", [-1.7, 17.8, -15.0], [1.7, 20.0, -12.08], material="gold", detail="armor_plate")
    asm.add_cube("h_head", "beak_hook", [-1.4, 16.6, -16.0], [1.4, 18.8, -15.06], material="gold", detail="armor_plate")
    asm.add_cube("h_head", "beak_lower", [-1.3, 16.5, -14.4], [1.3, 17.72, -12.08], material="iron", detail="armor_plate")
    asm.add_cube("h_head", "crest_left", [2.0, 22.8, -9.8], [3.8, 25.4, -6.6], origin=[2.9, 22.8, -8.2], rotation=[-18, 0, 12], material="feather", detail="feather_wing")
    asm.add_cube("h_head", "crest_right", [-3.8, 22.8, -9.8], [-2.0, 25.4, -6.6], origin=[-2.9, 22.8, -8.2], rotation=[-18, 0, -12], material="feather", detail="feather_wing")

    # Layered feathered wings (cleanly separated leading covert, mid primary, outer tips)
    asm.add_cube("left_wing", "lw_covert", [4.8, 13.4, -4.2], [14.6, 15.4, -1.0], origin=[4.8, 14.4, -2.6], rotation=[0, 5, 12], material="gold", detail="feather_wing")
    asm.add_cube("left_wing", "lw_primary", [4.8, 13.2, -0.85], [14.6, 14.6, 8.6], origin=[4.8, 14.4, -2.6], rotation=[0, 5, 12], material="feather", detail="feather_wing")
    asm.add_cube("left_wing", "lw_pinion", [16.8, 15.6, -4.4], [26.8, 17.0, 6.0], origin=[16.8, 16.3, -0.5], rotation=[0, -5, -8], material="bone", detail="feather_wing")

    asm.add_cube("right_wing", "rw_covert", [-14.6, 13.4, -4.2], [-4.8, 15.4, -1.0], origin=[-4.8, 14.4, -2.6], rotation=[0, -5, -12], material="gold", detail="feather_wing")
    asm.add_cube("right_wing", "rw_primary", [-14.6, 13.2, -0.85], [-4.8, 14.6, 8.6], origin=[-4.8, 14.4, -2.6], rotation=[0, -5, -12], material="feather", detail="feather_wing")
    asm.add_cube("right_wing", "rw_pinion", [-26.8, 15.6, -4.4], [-16.8, 17.0, 6.0], origin=[-16.8, 16.3, -0.5], rotation=[0, 5, 8], material="bone", detail="feather_wing")

    # Lion tail ending in plumed inflated tail tuft
    asm.add_cube("tail_1", "tail_seg1", [-1.6, 9.8, 6.28], [1.6, 12.4, 13.0], material="feather", detail="griffin_plumage")
    asm.add_cube("tail_2", "tail_seg2", [-1.3, 10.0, 13.08], [1.3, 12.0, 18.8], material="feather", detail="griffin_plumage")
    asm.add_cube("tail_2", "tail_tuft", [-2.6, 9.6, 19.10], [2.6, 12.6, 23.6], material="gold", detail="feather_wing", inflate=0.15)

    asm.add_animation(
        name="idle",
        loop="loop",
        length=1.8,
        tracks={
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.9, (0.0, 1.5, 0.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "left_wing": [
                ("rotation", 0.0, (0.0, 0.0, -16.0), "catmullrom"),
                ("rotation", 0.9, (0.0, 0.0, 22.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, -16.0), "catmullrom"),
            ],
            "right_wing": [
                ("rotation", 0.0, (0.0, 0.0, 16.0), "catmullrom"),
                ("rotation", 0.9, (0.0, 0.0, -22.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 16.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (3.0, -12.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (-2.0, 12.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )
    asm.add_animation(
        name="walk",
        loop="loop",
        length=0.8,
        tracks={
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.4, (0.0, 1.6, 0.0), "catmullrom"),
                ("position", 0.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tail_1": [
                ("rotation", 0.0, (0.0, -12.0, 0.0), "catmullrom"),
                ("rotation", 0.4, (0.0, 12.0, 0.0), "catmullrom"),
                ("rotation", 0.8, (0.0, -12.0, 0.0), "catmullrom"),
            ],
        },
    )
    asm.add_animation(
        name="fly",
        loop="loop",
        length=0.7,
        tracks={
            "left_wing": [
                ("rotation", 0.0, (0.0, 6.0, -40.0), "catmullrom"),
                ("rotation", 0.35, (0.0, -8.0, 44.0), "catmullrom"),
                ("rotation", 0.7, (0.0, 6.0, -40.0), "catmullrom"),
            ],
            "right_wing": [
                ("rotation", 0.0, (0.0, -6.0, 40.0), "catmullrom"),
                ("rotation", 0.35, (0.0, 8.0, -44.0), "catmullrom"),
                ("rotation", 0.7, (0.0, -6.0, 40.0), "catmullrom"),
            ],
        },
    )
    asm.add_animation(
        name="attack",
        loop="once",
        length=0.8,
        tracks={
            "h_head": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.3, (-20.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.55, (22.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.8, (0.0, 0.0, 0.0), "catmullrom"),
            ]
        },
    )
    return asm.export(out_path, export_textures=export_textures)


BBMODEL_BUILDERS = {
    "volcanic_guardian": build_volcanic_guardian_bbmodel,
    "mythic_crate_pedestal": build_mythic_crate_pedestal_bbmodel,
    "custom_weapon_3d": build_custom_weapon_3d_bbmodel,
    "sky_dragon_pet": build_sky_dragon_pet_bbmodel,
    "ornate_greatsword_3d": build_ornate_greatsword_3d_bbmodel,
    "celestial_griffin_pet": build_celestial_griffin_pet_bbmodel,
}


# ---------------------------------------------------------------------------
# 3B. Blender 5.0 Headless 3D Turnaround Preview Renderer (White Bento)
# ---------------------------------------------------------------------------

BLENDER_PREVIEW_SCRIPT = r'''
import base64
import json
import math
import os
import sys
import bpy
from mathutils import Euler, Matrix, Vector

argv = sys.argv
if "--" not in argv:
    raise SystemExit("Expected -- <bbmodel_path> <out_dir>")
idx = argv.index("--")
bbmodel_path = argv[idx + 1]
out_dir = argv[idx + 2]

with open(bbmodel_path, "r", encoding="utf-8") as fh:
    data = json.load(fh)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
os.makedirs(out_dir, exist_ok=True)

# Detect embedded emissive layer inside .bbmodel textures array first, falling back to sibling _e.png
emissive_path = None
albedo_textures = []
for t_idx, tex in enumerate(data.get("textures", [])):
    tname = str(tex.get("name", ""))
    rmode = str(tex.get("render_mode", ""))
    src = tex.get("source", "")
    b64_part = src.split(",", 1)[1] if "," in src else src
    if rmode == "emissive" or tname.endswith("_e.png"):
        emissive_path = os.path.join(out_dir, "embedded_emissive.png")
        with open(emissive_path, "wb") as ef:
            ef.write(base64.b64decode(b64_part))
    else:
        albedo_textures.append((t_idx, tex, b64_part))

if emissive_path is None:
    emissive_candidate = os.path.splitext(bbmodel_path)[0] + "_e.png"
    if os.path.exists(emissive_candidate):
        emissive_path = emissive_candidate

has_emissive = emissive_path is not None and os.path.exists(emissive_path)
default_eng = "BLENDER_EEVEE" if has_emissive else "BLENDER_WORKBENCH"
render_engine = os.environ.get("OMNI_BLENDER_ENGINE", default_eng)
scene.render.engine = render_engine
scene.render.resolution_x = 512
scene.render.resolution_y = 512
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.film_transparent = True
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.view_settings.exposure = 0.08

if render_engine == "BLENDER_WORKBENCH":
    sh = scene.display.shading
    sh.light = "STUDIO"
    sh.color_type = "TEXTURE"
    sh.show_shadows = True
    sh.shadow_intensity = 0.38
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.cavity_ridge_factor = 0.65
    sh.cavity_valley_factor = 0.75
    sh.show_specular_highlight = False
    scene.display.render_aa = "8"
elif render_engine == "BLENDER_EEVEE":
    scene.eevee.taa_render_samples = 24
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.35
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    if world.node_tree:
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (0.76, 0.80, 0.88, 1.0)
            bg.inputs[1].default_value = 0.30

# Decode embedded base64 albedo textures and bind emissive map
materials = {}
tex_sizes = {}
res_w = float(data.get("resolution", {}).get("width", 64))
res_h = float(data.get("resolution", {}).get("height", 64))

for t_idx, tex, b64_part in albedo_textures:
    tex_path = os.path.join(out_dir, f"tex_{t_idx}.png")
    with open(tex_path, "wb") as tf:
        tf.write(base64.b64decode(b64_part))
    img = bpy.data.images.load(tex_path)
    img.colorspace_settings.name = "sRGB"
    tex_sizes[t_idx] = (float(tex.get("uv_width", res_w)), float(tex.get("uv_height", res_h)))

    mat = bpy.data.materials.new(name=f"BBMat_{t_idx}")
    if not mat.node_tree:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.58
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.25
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = img
    tex_node.interpolation = "Closest"
    nt.nodes.active = tex_node
    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])
    if has_emissive and t_idx == 0 and "Emission Color" in bsdf.inputs:
        em_img = bpy.data.images.load(emissive_path)
        em_img.colorspace_settings.name = "sRGB"
        em_node = nt.nodes.new("ShaderNodeTexImage")
        em_node.image = em_img
        em_node.interpolation = "Closest"
        mul_node = nt.nodes.new("ShaderNodeMath")
        mul_node.operation = "MULTIPLY"
        mul_node.inputs[1].default_value = 1.35
        nt.links.new(em_node.outputs["Color"], bsdf.inputs["Emission Color"])
        nt.links.new(em_node.outputs["Alpha"], mul_node.inputs[0])
        nt.links.new(mul_node.outputs["Value"], bsdf.inputs["Emission Strength"])
    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    materials[t_idx] = mat


def bb_to_bl(pt):
    return Vector((pt[0] / 16.0, -pt[2] / 16.0, pt[1] / 16.0))


def bb_rot_matrix(rot_deg, origin_bb):
    rx, ry, rz = rot_deg
    if abs(rx) < 1e-6 and abs(ry) < 1e-6 and abs(rz) < 1e-6:
        return Matrix.Identity(4)
    pivot = bb_to_bl(origin_bb)
    eul = Euler((math.radians(rx), math.radians(-rz), math.radians(ry)), "XYZ")
    return Matrix.Translation(pivot) @ eul.to_matrix().to_4x4() @ Matrix.Translation(-pivot)


# Collect bone hierarchy transforms for each cube UUID
cube_parent_mats = {}


def walk_outliner(items, parent_mat):
    for item in items:
        if isinstance(item, str):
            cube_parent_mats[item] = parent_mat
        elif isinstance(item, dict):
            b_rot = item.get("rotation", [0, 0, 0])
            b_orig = item.get("origin", [0, 0, 0])
            local_mat = bb_rot_matrix(b_rot, b_orig)
            walk_outliner(item.get("children", []), parent_mat @ local_mat)


walk_outliner(data.get("outliner", []), Matrix.Identity(4))

min_v = Vector((1e9, 1e9, 1e9))
max_v = Vector((-1e9, -1e9, -1e9))
all_world_verts = []

for elem in data.get("elements", []):
    if elem.get("type", "cube") != "cube":
        continue
    faces = elem.get("faces", {})
    valid_faces = {k: v for k, v in faces.items() if v.get("texture") is not None}
    if not valid_faces:
        continue

    fx, fy, fz = elem["from"]
    tx, ty, tz = elem["to"]
    inf = float(elem.get("inflate", 0.0) or 0.0)
    x0, x1 = min(fx, tx) - inf, max(fx, tx) + inf
    y0, y1 = min(fy, ty) - inf, max(fy, ty) + inf
    z0, z1 = min(fz, tz) - inf, max(fz, tz) + inf
    c_orig = elem.get("origin", [0, 0, 0])
    c_rot = elem.get("rotation", [0, 0, 0])
    c_mat = cube_parent_mats.get(elem.get("uuid", ""), Matrix.Identity(4)) @ bb_rot_matrix(c_rot, c_orig)

    face_defs = {
        "north": [bb_to_bl((x1, y0, z0)), bb_to_bl((x0, y0, z0)), bb_to_bl((x0, y1, z0)), bb_to_bl((x1, y1, z0))],
        "south": [bb_to_bl((x0, y0, z1)), bb_to_bl((x1, y0, z1)), bb_to_bl((x1, y1, z1)), bb_to_bl((x0, y1, z1))],
        "east":  [bb_to_bl((x1, y0, z1)), bb_to_bl((x1, y0, z0)), bb_to_bl((x1, y1, z0)), bb_to_bl((x1, y1, z1))],
        "west":  [bb_to_bl((x0, y0, z0)), bb_to_bl((x0, y0, z1)), bb_to_bl((x0, y1, z1)), bb_to_bl((x0, y1, z0))],
        "up":    [bb_to_bl((x0, y1, z1)), bb_to_bl((x1, y1, z1)), bb_to_bl((x1, y1, z0)), bb_to_bl((x0, y1, z0))],
        "down":  [bb_to_bl((x0, y0, z0)), bb_to_bl((x1, y0, z0)), bb_to_bl((x1, y0, z1)), bb_to_bl((x0, y0, z1))],
    }

    verts = []
    polys = []
    uvs = []
    mat_idx = 0

    for fname, fdata in valid_faces.items():
        if fname not in face_defs:
            continue
        t_idx = int(fdata.get("texture", 0))
        mat_idx = t_idx
        tw, th = tex_sizes.get(t_idx, (res_w, res_h))
        u1, v1, u2, v2 = fdata["uv"]
        # Slight inset avoids edge texel bleed across packed atlas borders
        eps_u = 0.0005
        eps_v = 0.0005
        bu1 = u1 / tw + eps_u
        bu2 = u2 / tw - eps_u
        bv_top = 1.0 - (v1 / th) - eps_v
        bv_bot = 1.0 - (v2 / th) + eps_v

        base_i = len(verts)
        for v in face_defs[fname]:
            tv = c_mat @ v
            verts.append(tv)
            all_world_verts.append(tv)
            min_v.x = min(min_v.x, tv.x)
            min_v.y = min(min_v.y, tv.y)
            min_v.z = min(min_v.z, tv.z)
            max_v.x = max(max_v.x, tv.x)
            max_v.y = max(max_v.y, tv.y)
            max_v.z = max(max_v.z, tv.z)

        polys.append((base_i, base_i + 1, base_i + 2, base_i + 3))
        uvs.extend([(bu1, bv_bot), (bu2, bv_bot), (bu2, bv_top), (bu1, bv_top)])

    mesh = bpy.data.meshes.new(elem.get("name", "cube"))
    mesh.from_pydata(verts, [], polys)
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for loop_i, uv in enumerate(uvs):
        uv_layer.data[loop_i].uv = uv
    if mat_idx in materials:
        mesh.materials.append(materials[mat_idx])
    obj = bpy.data.objects.new(elem.get("name", "cube"), mesh)
    scene.collection.objects.link(obj)

center = (min_v + max_v) * 0.5
extent = max_v - min_v
radius = max(extent.x, extent.y, extent.z, 1.0) * 0.5

# Subtle shadow catcher disc only in Cycles (EEVEE renders shadow_catcher as opaque white)
if render_engine == "CYCLES":
    bpy.ops.mesh.primitive_plane_add(size=radius * 8.0, location=(center.x, center.y, min_v.z - 0.002))
    floor = bpy.context.active_object
    floor.is_shadow_catcher = True

# 3-point crisp studio area lights
def add_area_light(name, loc, target, energy, size, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name=name, type="AREA")
    ld.energy = energy
    ld.size = size
    ld.color = color
    lo = bpy.data.objects.new(name=name, object_data=ld)
    lo.location = loc
    direction = (target - Vector(loc)).normalized()
    lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(lo)

l_scale = 0.42 if render_engine == "BLENDER_EEVEE" else 1.0
add_area_light("KeyLight", (center.x + radius * 2.8, center.y + radius * 3.0, center.z + radius * 3.2), center, 340.0 * l_scale, radius * 2.5, (1.0, 0.98, 0.95))
add_area_light("FillLight", (center.x - radius * 3.2, center.y + radius * 1.8, center.z + radius * 1.4), center, 150.0 * l_scale, radius * 3.2, (0.88, 0.94, 1.0))
add_area_light("RimLight", (center.x - radius * 1.5, center.y - radius * 3.4, center.z + radius * 2.6), center, 210.0 * l_scale, radius * 2.4, (0.98, 0.99, 1.0))

# Camera setup with exact per-angle projected frustum fitting
cam_data = bpy.data.cameras.new("PreviewCam")
cam_data.lens = 52.0
cam_data.sensor_width = 36.0
cam_data.sensor_fit = "HORIZONTAL"
cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj

tan_half = (cam_data.sensor_width * 0.5) / cam_data.lens
fill_ratio = 0.82

# 4 turnaround angles (azimuth around +Z where +Y is front/north face)
angles = [
    ("front_34", math.radians(28.0), math.radians(16.0)),
    ("side_right", math.radians(95.0), math.radians(14.0)),
    ("back_34", math.radians(212.0), math.radians(18.0)),
    ("hero_top", math.radians(-38.0), math.radians(30.0)),
]

world_up = Vector((0.0, 0.0, 1.0))
fit_verts = all_world_verts if all_world_verts else [min_v, max_v]

for label, az, el in angles:
    # view_dir points from target toward camera
    view_dir = Vector((math.cos(el) * math.sin(az), math.cos(el) * math.cos(az), math.sin(el))).normalized()
    forward = -view_dir
    right = forward.cross(world_up).normalized()
    up = right.cross(forward).normalized()

    rxs = [v.dot(right) for v in fit_verts]
    rys = [v.dot(up) for v in fit_verts]
    rzs = [v.dot(view_dir) for v in fit_verts]

    mid_rx = 0.5 * (min(rxs) + max(rxs))
    mid_ry = 0.5 * (min(rys) + max(rys))
    mid_rz = 0.5 * (min(rzs) + max(rzs))
    cam_target = right * mid_rx + up * mid_ry + view_dir * mid_rz

    req_dist = 1.0
    for v in fit_verts:
        dv = v - cam_target
        dx = abs(dv.dot(right))
        dy = abs(dv.dot(up))
        dz = dv.dot(view_dir)
        d_needed = dz + max(dx, dy) / (fill_ratio * tan_half)
        if d_needed > req_dist:
            req_dist = d_needed

    cam_obj.location = cam_target + view_dir * req_dist
    direction = (cam_target - cam_obj.location).normalized()
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(out_dir, f"angle_{label}.png")
    bpy.ops.render.render(write_still=True)
'''


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def render_bbmodel_preview(
    bbmodel_paths: Sequence[Path],
    out_path: Path,
    title: str = "OmniRelics v0.1 - ModelEngine v4 3D Turnaround QA",
) -> Path:
    """Render 4-angle White Bento 3D previews for one or more .bbmodel files via Blender 5.0."""
    blender_bin = shutil.which("blender")
    if not blender_bin:
        raise RuntimeError("Blender executable not found in PATH")
    xvfb_bin = shutil.which("xvfb-run")

    angle_specs = [
        ("front_34", "Front 3/4"),
        ("side_right", "Profile"),
        ("back_34", "Back 3/4"),
        ("hero_top", "Hero Isometric"),
    ]

    model_rows: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="omni_bb_preview_") as tmp_dir:
        tmp_root = Path(tmp_dir)
        script_path = tmp_root / "render_bbmodel.py"
        script_path.write_text(BLENDER_PREVIEW_SCRIPT, encoding="utf-8")

        for m_idx, model_path in enumerate(bbmodel_paths):
            model_out = tmp_root / f"model_{m_idx}"
            model_out.mkdir(parents=True, exist_ok=True)
            cmd: List[str] = []
            if xvfb_bin:
                cmd.extend([xvfb_bin, "-a", "-s", "-screen 0 1280x1024x24"])
            cmd.extend(
                [
                    blender_bin,
                    "-b",
                    "--python-exit-code",
                    "1",
                    "--python",
                    str(script_path),
                    "--",
                    str(model_path),
                    str(model_out),
                ]
            )
            proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if proc.returncode != 0:
                raise RuntimeError(
                    f"Blender preview failed for {model_path} (exit {proc.returncode}):\n{proc.stderr[-1200:]}"
                )

            bb_data = json.loads(model_path.read_text(encoding="utf-8"))
            cubes_visible = sum(
                1
                for el in bb_data.get("elements", [])
                if any(f.get("texture") is not None for f in el.get("faces", {}).values())
            )
            anim_names = [a.get("name", "") for a in bb_data.get("animations", [])]
            res = bb_data.get("resolution", {})
            renders: List[Tuple[str, Image.Image]] = []
            for key, label in angle_specs:
                img_file = model_out / f"angle_{key}.png"
                if not img_file.exists():
                    raise RuntimeError(f"Missing expected Blender render {img_file}")
                renders.append((label, Image.open(img_file).convert("RGBA")))

            model_rows.append(
                {
                    "name": bb_data.get("name", model_path.stem),
                    "file_name": model_path.name,
                    "format_version": bb_data.get("meta", {}).get("format_version", "4.10"),
                    "cubes": cubes_visible,
                    "animations": anim_names,
                    "resolution": f"{res.get('width', 64)}x{res.get('height', 64)}",
                    "renders": renders,
                }
            )

    # Composite into crisp minimalist White Bento sheet
    pad_x = 32
    header_h = 84
    row_header_h = 44
    tile_w = 276
    tile_h = 296
    gap = 16
    row_gap = 24
    footer_h = 42

    canvas_w = pad_x * 2 + 4 * tile_w + 3 * gap
    per_row_h = row_header_h + tile_h + 20
    canvas_h = header_h + len(model_rows) * per_row_h + max(0, len(model_rows) - 1) * row_gap + footer_h

    canvas = Image.new("RGBA", (canvas_w, canvas_h), (244, 244, 246, 255))
    draw = ImageDraw.Draw(canvas)
    font_title = _load_font(23, bold=True)
    font_sub = _load_font(13, bold=False)
    font_row = _load_font(16, bold=True)
    font_meta = _load_font(11, bold=False)

    draw.text((pad_x, 22), title, fill=(17, 17, 17, 255), font=font_title)
    draw.text(
        (pad_x, 54),
        "Blender 5.0 Headless Studio Render | Closest-Filter Pixel UV Fidelity | Blockbench 4.10 Generic Rig",
        fill=(102, 102, 102, 255),
        font=font_sub,
    )

    y_cursor = header_h
    for row in model_rows:
        # Outer white bento section card for this model
        sec_x0 = pad_x
        sec_y0 = y_cursor
        sec_x1 = canvas_w - pad_x
        sec_y1 = y_cursor + per_row_h
        draw.rounded_rectangle(
            [sec_x0, sec_y0, sec_x1, sec_y1],
            radius=14,
            fill=(255, 255, 255, 255),
            outline=(226, 228, 233, 255),
            width=1,
        )

        # Row title & right-aligned spec badges (prevents filename overlap)
        draw.text((sec_x0 + 18, sec_y0 + 14), row["file_name"], fill=(17, 17, 17, 255), font=font_row)
        spec_str = (
            f"Format {row['format_version']}  |  {row['cubes']} Cubes  |  "
            f"UV {row['resolution']}  |  Clips: {', '.join(row['animations'])}"
        )
        spec_bbox = draw.textbbox((0, 0), spec_str, font=font_meta)
        spec_w = spec_bbox[2] - spec_bbox[0]
        draw.text((sec_x1 - 18 - spec_w, sec_y0 + 18), spec_str, fill=(102, 102, 102, 255), font=font_meta)

        inner_w = (sec_x1 - sec_x0 - 36 - 3 * gap) // 4
        for a_idx, (angle_label, render_img) in enumerate(row["renders"]):
            tx0 = sec_x0 + 18 + a_idx * (inner_w + gap)
            ty0 = sec_y0 + row_header_h
            tx1 = tx0 + inner_w
            ty1 = ty0 + tile_h

            # Balanced mid-neutral #DCE1EB studio backdrop gradient inside rounded card
            tile_img = Image.new("RGBA", (inner_w, tile_h), (0, 0, 0, 0))
            grad_arr = np.zeros((tile_h, inner_w, 4), dtype=np.uint8)
            for gy in range(tile_h):
                t = gy / max(1.0, float(tile_h - 1))
                # #DCE1EB (220,225,235) top -> subtle studio floor plane (202,209,224) bottom
                r_c = int(round(220 - 18 * t))
                g_c = int(round(225 - 16 * t))
                b_c = int(round(235 - 11 * t))
                grad_arr[gy, :, 0] = r_c
                grad_arr[gy, :, 1] = g_c
                grad_arr[gy, :, 2] = b_c
                grad_arr[gy, :, 3] = 255
            grad_pil = Image.fromarray(grad_arr, mode="RGBA")
            mask_pil = Image.new("L", (inner_w, tile_h), 0)
            ImageDraw.Draw(mask_pil).rounded_rectangle([0, 0, inner_w - 1, tile_h - 1], radius=10, fill=255)
            tile_img.paste(grad_pil, (0, 0), mask_pil)

            # Fit model cleanly above bottom label band with subtle ground contact shadow
            img_box = min(inner_w - 16, tile_h - 36)
            scaled = render_img.resize((img_box, img_box), Image.Resampling.LANCZOS)
            mx = (inner_w - img_box) // 2
            my = 8

            # Soft elliptical contact shadow positioned directly under the model's rendered bounds
            alpha_bbox = scaled.getchannel("A").getbbox()
            if alpha_bbox is not None:
                bx0, by0, bx1, by1 = alpha_bbox
                shadow_w = max(24, int((bx1 - bx0) * 0.78))
                shadow_h = max(8, int(shadow_w * 0.18))
                scx = mx + (bx0 + bx1) // 2
                scy = min(tile_h - 30, my + by1 - 2)
                shadow_layer = Image.new("RGBA", (inner_w, tile_h), (0, 0, 0, 0))
                s_draw = ImageDraw.Draw(shadow_layer)
                for ring, alpha_v in ((1.0, 26), (0.72, 38), (0.44, 46)):
                    rw = int(shadow_w * ring * 0.5)
                    rh = max(2, int(shadow_h * ring * 0.5))
                    s_draw.ellipse(
                        [scx - rw, scy - rh, scx + rw, scy + rh],
                        fill=(120, 128, 146, alpha_v),
                    )
                tile_img.alpha_composite(shadow_layer, (0, 0))

            tile_img.alpha_composite(scaled, (mx, my))
            t_draw = ImageDraw.Draw(tile_img)
            t_draw.rounded_rectangle(
                [0, 0, inner_w - 1, tile_h - 1],
                radius=10,
                outline=(200, 206, 219, 255),
                width=1,
            )
            t_draw.text((12, tile_h - 22), angle_label, fill=(58, 63, 74, 255), font=font_meta)
            canvas.alpha_composite(tile_img, (tx0, ty0))

        y_cursor = sec_y1 + row_gap

    draw.text(
        (pad_x, canvas_h - 28),
        "Generated by omni_pixelpack.py | Blockbench 4.10 Format Validated",
        fill=(118, 122, 130, 255),
        font=font_meta,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_path, format="PNG")
    return out_path


# ---------------------------------------------------------------------------
# 4. Dual-Era MC 1.21.4 - 26.3+ Resource Pack Compiler & Validator
# ---------------------------------------------------------------------------


NEGATIVE_SPACE_ADVANCES: Dict[str, int] = {
    "\uF801": -1,
    "\uF802": -2,
    "\uF803": -4,
    "\uF804": -8,
    "\uF805": -16,
    "\uF806": -32,
    "\uF807": -64,
    "\uF808": -128,
    "\uF809": -256,
    "\uF821": 1,
    "\uF822": 2,
    "\uF823": 4,
    "\uF824": 8,
    "\uF825": 16,
    "\uF826": 32,
    "\uF827": 64,
    "\uF828": 128,
    "\uF829": 256,
}


def encode_negative_space(pixels: int) -> str:
    """Decompose any signed pixel cursor shift into binary PUA space glyphs."""
    if pixels == 0:
        return ""
    neg = pixels < 0
    rem = abs(pixels)
    table = [
        (256, "\uF809" if neg else "\uF829"),
        (128, "\uF808" if neg else "\uF828"),
        (64, "\uF807" if neg else "\uF827"),
        (32, "\uF806" if neg else "\uF826"),
        (16, "\uF805" if neg else "\uF825"),
        (8, "\uF804" if neg else "\uF824"),
        (4, "\uF803" if neg else "\uF823"),
        (2, "\uF802" if neg else "\uF822"),
        (1, "\uF801" if neg else "\uF821"),
    ]
    out: List[str] = []
    for step, ch in table:
        while rem >= step:
            out.append(ch)
            rem -= step
    return "".join(out)


def build_full_negative_space_advances() -> Tuple[Dict[str, int], Dict[str, str]]:
    """Build power-of-two advances plus direct single-char PUA shifts for -176..-1 and +1..+176."""
    advances: Dict[str, int] = dict(NEGATIVE_SPACE_ADVANCES)
    offset_map: Dict[str, str] = {}
    # -176..-1 mapped to U+E400..U+E4AF
    for idx, px_shift in enumerate(range(-176, 0)):
        ch = chr(0xE400 + idx)
        advances[ch] = px_shift
        offset_map[str(px_shift)] = f"\\u{ord(ch):04X}"
    # +1..+176 mapped to U+E500..U+E5AF
    for idx, px_shift in enumerate(range(1, 177)):
        ch = chr(0xE500 + idx)
        advances[ch] = px_shift
        offset_map[f"+{px_shift}"] = f"\\u{ord(ch):04X}"
    return advances, offset_map


class ChestGuiOverlayBuilder:
    """
    Generates a minimalist dark-slate/gold 256x256 custom Minecraft Chest GUI
    overlay PNG (<= 256px glyph limit) + exact Paper 1.21.4-26.3+ font/gui.json
    with full negative/positive space shifts (-176..-1, +1..+176).
    """

    def __init__(
        self,
        namespace: str = "omnisamp",
        engine: Optional[OklabPaletteEngine] = None,
        theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
    ) -> None:
        self.namespace = validate_namespace(namespace)
        self.engine = engine or OklabPaletteEngine()
        self.theme_registry = theme_registry

    def render_overlay_png(self, rows: int = 6, theme: str = "solar_gold") -> Image.Image:
        """Render a crisp 256x256 custom Minecraft chest container texture (176px wide)."""
        if rows not in (3, 6):
            raise ValueError("Chest overlay rows must be 3 (27-slot) or 6 (54-slot)")

        ramps = self.engine.build_theme_ramps(theme, stops=5, theme_registry=self.theme_registry)
        gold_hi = (*ramps["primary"][4], 255)
        gold_mid = (*ramps["primary"][2], 255)
        gold_dark = (*ramps["primary"][1], 255)
        gem_hi = (*ramps["gem"][3], 255)

        slate_outer = (16, 19, 26, 255)
        slate_bg = (30, 35, 47, 255)
        slate_hi = (46, 53, 69, 255)
        slate_header = (23, 27, 37, 255)
        slot_well = (21, 24, 33, 255)
        slot_shadow = (13, 15, 22, 255)
        slot_bevel = (52, 59, 76, 255)

        # Standard MC chest container: width=176, height=168 (3-row) or 222 (6-row), inside 256x256 cell
        gui_w = 176
        gui_h = 222 if rows == 6 else 168
        img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
        px = img.load()

        def fill_rect(x0: int, y0: int, x1: int, y1: int, col: Tuple[int, int, int, int]) -> None:
            for y in range(max(0, y0), min(256, y1)):
                for x in range(max(0, x0), min(256, x1)):
                    px[x, y] = col

        def draw_border(x0: int, y0: int, x1: int, y1: int, col: Tuple[int, int, int, int]) -> None:
            for x in range(x0, x1):
                px[x, y0] = col
                px[x, y1 - 1] = col
            for y in range(y0, y1):
                px[x0, y] = col
                px[x1 - 1, y] = col

        # Main slate chassis with chamfered 1px corners
        fill_rect(1, 0, gui_w - 1, gui_h, slate_outer)
        fill_rect(0, 1, gui_w, gui_h - 1, slate_outer)
        fill_rect(2, 2, gui_w - 2, gui_h - 2, slate_bg)
        draw_border(2, 2, gui_w - 2, gui_h - 2, slate_hi)
        draw_border(1, 1, gui_w - 1, gui_h - 1, gold_dark)

        # Top-left bright gold rim highlight
        for x in range(2, gui_w - 2):
            px[x, 1] = gold_mid
            px[x, 2] = slate_hi
        for y in range(2, gui_h - 2):
            px[1, y] = gold_mid

        # Cohesive minimalist gold corner brackets + corner rivets
        bracket_len = 8
        for d in range(1, bracket_len):
            px[d, 1] = gold_hi
            px[1, d] = gold_hi
            px[gui_w - 1 - d, 1] = gold_mid
            px[gui_w - 2, d] = gold_mid
            px[d, gui_h - 2] = gold_mid
            px[1, gui_h - 1 - d] = gold_mid
            px[gui_w - 1 - d, gui_h - 2] = gold_dark
            px[gui_w - 2, gui_h - 1 - d] = gold_dark
        for rx, ry in ((3, 3), (gui_w - 4, 3), (3, gui_h - 4), (gui_w - 4, gui_h - 4)):
            px[rx, ry] = gold_hi

        # Recessed header title band (y = 4..15) + slim gold accent rule
        fill_rect(5, 4, gui_w - 5, 16, slate_header)
        fill_rect(6, 15, gui_w - 6, 16, gold_mid)
        px[87, 15] = gem_hi
        px[88, 15] = gem_hi

        def draw_slot(sx: int, sy: int, highlighted: bool = False) -> None:
            fill_rect(sx, sy, sx + 18, sy + 18, slot_well)
            for dx in range(18):
                px[sx + dx, sy] = slot_shadow
                px[sx + dx, sy + 17] = slot_bevel
            for dy in range(18):
                px[sx, sy + dy] = slot_shadow
                px[sx + 17, sy + dy] = slot_bevel
            px[sx + 17, sy] = slate_bg
            px[sx, sy + 17] = slate_bg
            if highlighted:
                px[sx + 1, sy + 1] = gold_mid
                px[sx + 16, sy + 1] = gold_mid
                px[sx + 1, sy + 16] = gold_dark
                px[sx + 16, sy + 16] = gold_dark

        # Chest container slots: exact vanilla alignment (x = 7 + col*18, y = 17 + row*18)
        for r in range(rows):
            for c in range(9):
                is_feat = (r == 0 and c in (0, 8)) or (r == rows - 1 and c in (0, 4, 8))
                draw_slot(7 + c * 18, 17 + r * 18, highlighted=is_feat)

        # Divider bar positioned at y = 17 + rows*18 + 1 (y=126 for 6-row, y=72 for 3-row)
        # strictly above the vanilla "Inventory" label baseline at y=128 (or y=74 for 3-row).
        div_y = 17 + rows * 18 + 1
        fill_rect(8, div_y, gui_w - 8, div_y + 1, gold_dark)
        fill_rect(76, div_y, 100, div_y + 1, gold_mid)
        px[87, div_y] = gem_hi
        px[88, div_y] = gem_hi
        px[87, div_y + 1] = gold_mid
        px[88, div_y + 1] = gold_mid

        # Player inventory (3 rows) + Hotbar (1 row) matching exact rendered ContainerScreen.renderBg
        # screen-space coordinates (vanilla skips padding row 125 of generic_54.png: y=138 / y=196 for 6-row).
        inv_y0 = 17 + rows * 18 + 13
        for r in range(3):
            for c in range(9):
                draw_slot(7 + c * 18, inv_y0 + r * 18, highlighted=False)
        hotbar_y0 = inv_y0 + 58
        for c in range(9):
            draw_slot(7 + c * 18, hotbar_y0, highlighted=False)

        return img

    def build(
        self,
        out_dir: Path,
        overlay_name: str = "chest_overlay_54",
        rows: int = 6,
        theme: str = "solar_gold",
        emit_pack_zip: bool = True,
        keep_inventory_label: bool = False,
        compress_png: bool = True,
    ) -> Dict[str, Any]:
        """Emit 256x256 overlay PNG, assets/<ns>/font/gui.json, offset manifest, and optional pack ZIP."""
        validate_namespace(self.namespace)
        if not RESOURCE_PATH_RE.match(overlay_name) or "/" in overlay_name:
            raise ValueError(f"Invalid overlay name '{overlay_name}'")

        out_dir.mkdir(parents=True, exist_ok=True)
        overlay_img = self.render_overlay_png(rows=rows, theme=theme)
        if compress_png:
            png_bytes = encode_compressed_png_bytes(overlay_img, allow_lossy_quantize=False)
        else:
            png_buf = io.BytesIO()
            overlay_img.save(png_buf, format="PNG")
            png_bytes = png_buf.getvalue()

        preview_png = out_dir / f"{overlay_name}.png"
        preview_png.write_bytes(png_bytes)

        advances, offset_map = build_full_negative_space_advances()
        overlay_glyph = "\uE100"
        ascent = 13
        height = 256
        font_doc = {
            "providers": [
                {
                    "type": "space",
                    "advances": advances,
                },
                {
                    "type": "bitmap",
                    "file": f"{self.namespace}:font/{overlay_name}.png",
                    "ascent": ascent,
                    "height": height,
                    "chars": [overlay_glyph],
                },
            ]
        }
        font_bytes = (json.dumps(font_doc, indent=2, ensure_ascii=True) + "\n").encode("utf-8")

        tex_rel = f"assets/{self.namespace}/textures/font/{overlay_name}.png"
        font_rel = f"assets/{self.namespace}/font/gui.json"
        lang_rel = "assets/minecraft/lang/en_us.json"
        (out_dir / tex_rel).parent.mkdir(parents=True, exist_ok=True)
        (out_dir / tex_rel).write_bytes(png_bytes)
        (out_dir / font_rel).parent.mkdir(parents=True, exist_ok=True)
        (out_dir / font_rel).write_bytes(font_bytes)

        lang_bytes: Optional[bytes] = None
        if not keep_inventory_label:
            lang_bytes = (json.dumps({"container.inventory": ""}, indent=2, ensure_ascii=True) + "\n").encode("utf-8")
            (out_dir / lang_rel).parent.mkdir(parents=True, exist_ok=True)
            (out_dir / lang_rel).write_bytes(lang_bytes)

        div_y = 17 + rows * 18 + 1
        inv_y0 = 17 + rows * 18 + 13
        hotbar_y0 = inv_y0 + 58

        # Vanilla titleLabelX=8: \uF804 (-8) -> x=0; \uE100 (+176 opaque + 1px bitmap advance = +177) -> x=177;
        # \uE407 (-169) returns cursor cleanly to x=8 inside the dark header band.
        offsets_manifest = {
            "namespace": self.namespace,
            "overlay_name": overlay_name,
            "rows": rows,
            "slots": rows * 9,
            "texture_size": [256, 256],
            "container_region": [176, 222 if rows == 6 else 168],
            "divider_y": div_y,
            "inventory_slot_y0": inv_y0,
            "hotbar_slot_y0": hotbar_y0,
            "font_id": f"{self.namespace}:gui",
            "overlay_glyph": "\\uE100",
            "ascent": ascent,
            "height": height,
            "keep_inventory_label": bool(keep_inventory_label),
            "title_start_x": 8,
            "glyph_advance_px": 177,
            "return_shift_px": -169,
            "paper_title_prefix_escaped": "\\uF804\\uE100\\uE407",
            "negative_shift_range": [-176, -1],
            "positive_shift_range": [1, 176],
            "shift_count": len(offset_map),
            "shifts": offset_map,
        }
        offsets_path = out_dir / "gui_offsets.json"
        offsets_path.write_text(json.dumps(offsets_manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

        pack_info: Optional[Dict[str, Any]] = None
        validation_dict: Optional[Dict[str, Any]] = None
        ok = True
        if emit_pack_zip:
            compiler = ResourcePackCompiler(
                namespace=self.namespace,
                pack_name=f"OmniGUI-{overlay_name}",
                version="1.0.0",
                description="OmniSMP Custom Chest GUI Overlay Pack",
                engine=self.engine,
            )
            files_map: Dict[str, bytes] = {
                "pack.mcmeta": compiler._pack_mcmeta_bytes("universal"),
                "pack.png": _build_pack_icon_png(self.engine, compress_png=compress_png),
                tex_rel: png_bytes,
                font_rel: font_bytes,
            }
            if lang_bytes is not None:
                files_map[lang_rel] = lang_bytes
            zip_path = out_dir / f"OmniGUI-{overlay_name}-1.0.0.zip"
            pack_info = _write_deterministic_zip(files_map, zip_path)
            v_res = validate_resource_pack(zip_path)
            validation_dict = v_res.to_dict()
            ok = v_res.ok

        return {
            "ok": ok,
            "overlay_png": str(preview_png),
            "font_json": str(out_dir / font_rel),
            "lang_json": str(out_dir / lang_rel) if lang_bytes is not None else None,
            "offsets_json": str(offsets_path),
            "shift_count": len(offset_map),
            "pack_zip": pack_info,
            "validation": validation_dict,
        }


def _write_deterministic_zip(
    files_map: Mapping[str, bytes],
    zip_path: Path,
    compresslevel: int = 9,
    store_incompressible_png: bool = True,
) -> Dict[str, Any]:
    compresslevel = _validate_int_range(compresslevel, "zip_level", 0, 9)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=compresslevel) as zf:
        for rel_path in sorted(files_map.keys()):
            data = files_map[rel_path]
            use_stored = False
            if store_incompressible_png and rel_path.lower().endswith(".png"):
                co = zlib.compressobj(compresslevel, zlib.DEFLATED, -15)
                deflated = co.compress(data) + co.flush()
                if len(deflated) >= len(data):
                    use_stored = True
            info = zipfile.ZipInfo(filename=rel_path, date_time=DETERMINISTIC_ZIP_TIME)
            info.compress_type = zipfile.ZIP_STORED if use_stored else zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            if use_stored:
                zf.writestr(info, data, compress_type=zipfile.ZIP_STORED)
            else:
                zf.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=compresslevel)

    raw = zip_path.read_bytes()
    sha1 = hashlib.sha1(raw).hexdigest()
    sha256 = hashlib.sha256(raw).hexdigest()
    pack_uuid = str(uuid.uuid5(uuid.NAMESPACE_OID, sha256))
    return {
        "path": str(zip_path),
        "file_name": zip_path.name,
        "bytes": len(raw),
        "file_count": len(files_map),
        "sha1": sha1,
        "sha256": sha256,
        "uuid_v5": pack_uuid,
    }


def _build_pack_icon_png(
    engine: OklabPaletteEngine,
    theme: str = "volcanic_obsidian",
    archetype: str = "gem",
    compress_png: bool = True,
    theme_registry: Optional[Mapping[str, ThemeSpec]] = None,
) -> bytes:
    """Synthesize a clean 64x64 pack.png emblem icon."""
    synth = SpriteSynthesizer(engine)
    gem_img, _ = synth.generate_sprite(
        archetype, theme, size=16, seed=0, theme_registry=theme_registry
    )
    bg = Image.new("RGBA", (64, 64), (24, 24, 34, 255))
    draw = ImageDraw.Draw(bg)
    ramps = engine.build_theme_ramps(theme, stops=5, theme_registry=theme_registry)
    draw.rectangle([0, 0, 63, 63], fill=(26, 25, 36, 255), outline=(*ramps["accent"][2], 255), width=3)
    draw.rectangle([4, 4, 59, 59], outline=(*ramps["primary"][2], 255), width=1)
    scaled = gem_img.resize((48, 48), Image.Resampling.NEAREST)
    bg.alpha_composite(scaled, (8, 8))
    if compress_png:
        return encode_compressed_png_bytes(bg, allow_lossy_quantize=False)
    buf = io.BytesIO()
    bg.save(buf, format="PNG")
    return buf.getvalue()


ARCHETYPE_BASE_ITEMS: Dict[str, str] = {
    "sword": "diamond_sword",
    "pickaxe": "diamond_pickaxe",
    "axe": "diamond_axe",
    "scythe": "netherite_hoe",
    "wand": "blaze_rod",
    "staff": "blaze_rod",
    "chestplate": "diamond_chestplate",
    "armor": "diamond_chestplate",
    "shield": "shield",
    "totem": "totem_of_undying",
    "key": "tripwire_hook",
    "gem": "amethyst_shard",
    "shard": "amethyst_shard",
    "badge": "paper",
    "crate_icon": "paper",
    "boss_icon": "paper",
}


class ResourcePackCompiler:
    """Compiles sprites, Client Item Model Definitions, and negative-space fonts into dual-era ZIPs."""

    def __init__(
        self,
        namespace: str = "omnisamp",
        pack_name: str = "OmniRelics-RP",
        version: str = "1.0.0",
        description: str = "OmniRelics Procedural RPG Resource Pack",
        engine: Optional[OklabPaletteEngine] = None,
    ) -> None:
        self.namespace = validate_namespace(namespace)
        self.pack_name = validate_pack_name(pack_name, field_name="pack.name")
        self.version = validate_pack_name(version, field_name="pack.version")
        self.description = description
        self.engine = engine or OklabPaletteEngine()

    def _serialize_json(self, doc: Any, compact: bool = False) -> bytes:
        if compact:
            return json.dumps(doc, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        return (json.dumps(doc, indent=2, ensure_ascii=True) + "\n").encode("utf-8")

    def _pack_mcmeta_bytes(self, era: str, compact_json: bool = False) -> bytes:
        if era == "legacy_1_21_4":
            doc: Dict[str, Any] = {
                "pack": {
                    "pack_format": 46,
                    "supported_formats": [46, 64],
                    "description": f"{self.description} v{self.version} (MC 1.21.4-1.21.8)",
                }
            }
        elif era == "modern_26_3":
            doc = {
                "pack": {
                    "min_format": [65, 0],
                    "max_format": [75, 0],
                    "description": f"{self.description} v{self.version} (MC 1.21.9+)",
                }
            }
        elif era == "universal":
            doc = {
                "pack": {
                    "pack_format": 46,
                    "supported_formats": [46, 64],
                    "min_format": [46, 0],
                    "max_format": [75, 0],
                    "description": f"{self.description} v{self.version} (MC 1.21.4+)",
                }
            }
        else:
            raise ValueError(f"Unknown pack era '{era}'")
        return self._serialize_json(doc, compact=compact_json)

    def _encode_png(
        self,
        img: Image.Image,
        compress_png: bool,
        max_colors: int,
        allow_lossy_quantize: bool,
    ) -> Tuple[bytes, int, int]:
        raw_buf = io.BytesIO()
        img.convert("RGBA").save(raw_buf, format="PNG")
        raw_bytes = raw_buf.getvalue()
        if not compress_png:
            return raw_bytes, len(raw_bytes), len(raw_bytes)
        comp_bytes, _ = compress_png_rgba(
            img,
            max_colors=max_colors,
            allow_lossy_quantize=allow_lossy_quantize,
        )
        return comp_bytes, len(raw_bytes), len(comp_bytes)

    def compile_packs(
        self,
        item_entries: Sequence[Dict[str, Any]],
        out_dir: Path,
        include_gui_font: bool = True,
        include_default_font: bool = True,
        include_cmd_overrides: bool = True,
        formats: Optional[Sequence[str]] = None,
        extra_files: Optional[Mapping[str, bytes]] = None,
        extra_font_providers: Optional[Sequence[Dict[str, Any]]] = None,
        pack_icon_bytes: Optional[bytes] = None,
        compress_png: bool = True,
        max_colors: int = 256,
        allow_lossy_quantize: bool = False,
        compact_json: bool = False,
        zip_level: int = 9,
        store_incompressible_png: bool = True,
    ) -> Dict[str, Any]:
        """Compile universal + Era-1 (1.21.4-1.21.8) + Era-2 (1.21.9+) ZIPs and SHA-256 manifest."""
        max_colors = _validate_int_range(max_colors, "compression.max_colors", 2, 256)
        zip_level = _validate_int_range(zip_level, "compression.zip_level", 0, 9)
        common_files: Dict[str, bytes] = {}
        common_files["pack.png"] = (
            pack_icon_bytes if pack_icon_bytes is not None else _build_pack_icon_png(self.engine, compress_png=compress_png)
        )

        total_png_raw = 0
        total_png_comp = 0
        png_count = 0

        glyph_entries: List[Tuple[str, Image.Image, str]] = []
        cmd_groups: Dict[str, List[Tuple[int, str]]] = {}
        cmd_manifest: Dict[str, Dict[str, Any]] = {}
        pua_base = 0xE000
        pua_limit = 0xE100  # 0xE100+ is reserved for ChestGuiOverlayBuilder GUI overlays and negative-space glyphs.
        font_icon_idx = 0

        for idx, entry in enumerate(item_entries):
            item_id = entry["id"]
            if (
                not isinstance(item_id, str)
                or not RESOURCE_PATH_RE.match(item_id)
                or item_id.startswith("/")
                or item_id.endswith("/")
                or ".." in item_id.split("/")
            ):
                raise ValueError(f"Invalid Minecraft item id '{item_id}'")

            img: Image.Image = entry["image"]
            png_bytes, r_b, c_b = self._encode_png(img, compress_png, max_colors, allow_lossy_quantize)
            total_png_raw += r_b
            total_png_comp += c_b
            png_count += 1
            common_files[f"assets/{self.namespace}/textures/item/{item_id}.png"] = png_bytes

            mcmeta = entry.get("mcmeta")
            if mcmeta:
                common_files[f"assets/{self.namespace}/textures/item/{item_id}.png.mcmeta"] = self._serialize_json(
                    mcmeta, compact=compact_json
                )

            parent = entry.get("parent", "minecraft:item/handheld")
            model_json = {
                "parent": parent,
                "textures": {
                    "layer0": f"{self.namespace}:item/{item_id}",
                },
            }
            common_files[f"assets/{self.namespace}/models/item/{item_id}.json"] = self._serialize_json(
                model_json, compact=compact_json
            )

            # MC 1.21.4+ Client Item Model Definition (assets/<ns>/items/<id>.json)
            item_def_json = {
                "model": {
                    "type": "minecraft:model",
                    "model": f"{self.namespace}:item/{item_id}",
                }
            }
            common_files[f"assets/{self.namespace}/items/{item_id}.json"] = self._serialize_json(
                item_def_json, compact=compact_json
            )

            if include_cmd_overrides:
                arch_key = str(entry.get("archetype", "paper")).lower().strip()
                raw_bi = entry.get("base_item")
                base_item = validate_base_item(
                    raw_bi if raw_bi is not None else ARCHETYPE_BASE_ITEMS.get(arch_key, "paper"),
                    item_id=item_id,
                )
                cmd_id = int(entry.get("custom_model_data", entry.get("cmd", 1001 + idx)))
                cmd_groups.setdefault(base_item, []).append((cmd_id, item_id))
                cmd_manifest[item_id] = {"base_item": f"minecraft:{base_item}", "custom_model_data": cmd_id}

            emit_icon = bool(entry.get("emit_font_icon", True))
            if include_gui_font and emit_icon:
                codepoint = pua_base + font_icon_idx
                font_icon_idx += 1
                if codepoint >= pua_limit:
                    raise ValueError(
                        f"Font icon PUA codepoint overflow: U+{codepoint:04X} for item '{item_id}' "
                        f"reaches reserved GUI overlay block U+{pua_limit:04X} (max {pua_limit - pua_base} font icons)."
                    )
                frame_sz = img.width
                frame0 = img.crop((0, 0, frame_sz, frame_sz)) if img.height > frame_sz else img
                glyph_entries.append((item_id, frame0, chr(codepoint)))

        # Emit MC 1.21.4+ minecraft:range_dispatch custom_model_data overrides per vanilla base item.
        # Add closing vanilla fallback sentinels (cmd + 1) after gaps and after the highest threshold
        # so unrelated third-party custom_model_data values render vanilla instead of colliding.
        if include_cmd_overrides:
            for base_item, pairs in sorted(cmd_groups.items()):
                pairs_sorted = sorted(pairs, key=lambda x: x[0])
                fallback_model = {
                    "type": "minecraft:model",
                    "model": f"minecraft:item/{base_item}",
                }
                dispatch_entries: List[Dict[str, Any]] = []
                for idx_pair, (cmd_val, cid) in enumerate(pairs_sorted):
                    dispatch_entries.append(
                        {
                            "threshold": cmd_val,
                            "model": {
                                "type": "minecraft:model",
                                "model": f"{self.namespace}:item/{cid}",
                            },
                        }
                    )
                    next_cmd = pairs_sorted[idx_pair + 1][0] if idx_pair + 1 < len(pairs_sorted) else None
                    if next_cmd is None or next_cmd > cmd_val + 1:
                        dispatch_entries.append(
                            {
                                "threshold": cmd_val + 1,
                                "model": dict(fallback_model),
                            }
                        )
                dispatch_doc = {
                    "model": {
                        "type": "minecraft:range_dispatch",
                        "property": "minecraft:custom_model_data",
                        "index": 0,
                        "entries": dispatch_entries,
                        "fallback": dict(fallback_model),
                    }
                }
                common_files[f"assets/minecraft/items/{base_item}.json"] = self._serialize_json(
                    dispatch_doc, compact=compact_json
                )

        if extra_files:
            for rel_p, raw_b in extra_files.items():
                common_files[rel_p] = raw_b

        font_allocations: Dict[str, str] = {}
        extra_provs = list(extra_font_providers) if extra_font_providers else []
        if include_gui_font and (glyph_entries or extra_provs):
            full_advances, _ = build_full_negative_space_advances()
            providers: List[Dict[str, Any]] = [
                {
                    "type": "space",
                    "advances": full_advances,
                }
            ]
            for g_id, g_img, pua_char in glyph_entries:
                g_bytes, r_b, c_b = self._encode_png(g_img, compress_png, max_colors, allow_lossy_quantize)
                total_png_raw += r_b
                total_png_comp += c_b
                png_count += 1
                common_files[f"assets/{self.namespace}/textures/font/icon_{g_id}.png"] = g_bytes
                providers.append(
                    {
                        "type": "bitmap",
                        "file": f"{self.namespace}:font/icon_{g_id}.png",
                        "ascent": 8,
                        "height": 10,
                        "chars": [pua_char],
                    }
                )
                font_allocations[g_id] = f"U+{ord(pua_char):04X}"
            providers.extend(extra_provs)

            font_json_bytes = self._serialize_json({"providers": providers}, compact=compact_json)
            common_files[f"assets/{self.namespace}/font/gui.json"] = font_json_bytes
            if include_default_font:
                common_files["assets/minecraft/font/default.json"] = font_json_bytes

        out_dir.mkdir(parents=True, exist_ok=True)
        resolved_out_dir = out_dir.resolve()
        artifacts: Dict[str, Any] = {}

        all_targets = {
            "universal": out_dir / f"{self.pack_name}-{self.version}.zip",
            "legacy_1_21_4": out_dir / f"{self.pack_name}-{self.version}-mc1.21.4-1.21.8.zip",
            "modern_26_3": out_dir / f"{self.pack_name}-{self.version}-mc1.21.9-26.3.zip",
        }
        chosen_formats = list(formats) if formats else ["universal", "legacy_1_21_4", "modern_26_3"]
        for era_key in chosen_formats:
            if era_key not in all_targets:
                raise ValueError(f"Unknown pack format '{era_key}'")
            zip_path = all_targets[era_key]
            if not zip_path.resolve().is_relative_to(resolved_out_dir):
                raise ValueError(
                    f"Output ZIP path '{zip_path}' escapes target directory '{resolved_out_dir}'"
                )
            payload = dict(common_files)
            payload["pack.mcmeta"] = self._pack_mcmeta_bytes(era_key, compact_json=compact_json)
            artifacts[era_key] = _write_deterministic_zip(
                payload,
                zip_path,
                compresslevel=zip_level,
                store_incompressible_png=store_incompressible_png,
            )

        savings_pct = (
            round(100.0 * (1.0 - float(total_png_comp) / float(total_png_raw)), 2)
            if total_png_raw > 0
            else 0.0
        )
        manifest = {
            "pack_name": self.pack_name,
            "version": self.version,
            "namespace": self.namespace,
            "items": [e["id"] for e in item_entries],
            "custom_model_data": cmd_manifest,
            "font_glyphs": font_allocations,
            "compression": {
                "enabled": bool(compress_png),
                "compact_json": bool(compact_json),
                "zip_level": int(zip_level),
                "png_count": png_count,
                "raw_png_bytes": total_png_raw,
                "compressed_png_bytes": total_png_comp,
                "png_savings_pct": savings_pct,
            },
            "artifacts": artifacts,
        }
        manifest_path = out_dir / "pack_manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
        manifest["manifest_path"] = str(manifest_path)
        return manifest


@dataclass
class ValidationResult:
    ok: bool
    checked_files: int
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "ok": self.ok,
            "checked_files": self.checked_files,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "errors": self.errors,
            "warnings": self.warnings,
        }
        if self.metrics:
            out["metrics"] = dict(self.metrics)
            if "uv_fill_ratio" in self.metrics:
                out["uv_fill_ratio"] = self.metrics["uv_fill_ratio"]
        return out


def _is_power_of_two(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def _parse_format_tuple(val: Any) -> Optional[Tuple[int, int]]:
    if isinstance(val, int):
        return (val, 0)
    if isinstance(val, list) and len(val) in (1, 2) and all(isinstance(x, int) for x in val):
        return (val[0], val[1] if len(val) == 2 else 0)
    return None


def _collect_model_refs(node: Any, out: List[str]) -> None:
    if isinstance(node, dict):
        if node.get("type") == "minecraft:model" and isinstance(node.get("model"), str):
            out.append(node["model"])
        for v in node.values():
            _collect_model_refs(v, out)
    elif isinstance(node, list):
        for item in node:
            _collect_model_refs(item, out)


def validate_resource_pack(pack_path: Path) -> ValidationResult:
    """Validate a compiled resource pack ZIP or directory for MC 1.21.4+ compliance."""
    errors: List[str] = []
    warnings: List[str] = []
    files: Dict[str, bytes] = {}

    zip_slip_checked: set[str] = set()
    if pack_path.is_file() and pack_path.suffix.lower() == ".zip":
        try:
            for raw_name in _scan_raw_zip_cd_filenames(pack_path):
                if b"\x00" in raw_name:
                    errors.append(f"ZIP-SLIP: archive member contains NUL byte: {raw_name!r}")
            with zipfile.ZipFile(pack_path, "r") as zf:
                for name in zf.namelist():
                    slip_err = _check_zip_slip_member(name)
                    if slip_err is not None:
                        errors.append(slip_err)
                        zip_slip_checked.add(name)
                    if name.endswith("/"):
                        continue
                    files[name] = zf.read(name)
        except (zipfile.BadZipFile, OSError, RuntimeError) as exc:
            return ValidationResult(
                ok=False,
                checked_files=0,
                errors=[f"Corrupt or unreadable ZIP archive '{pack_path}': {exc}"],
            )
    elif pack_path.is_dir():
        try:
            for p in sorted(pack_path.rglob("*")):
                if p.is_file():
                    rel = p.relative_to(pack_path).as_posix()
                    files[rel] = p.read_bytes()
        except OSError as exc:
            return ValidationResult(
                ok=False,
                checked_files=len(files),
                errors=[f"Unreadable resource pack directory '{pack_path}': {exc}"],
            )
    else:
        return ValidationResult(ok=False, checked_files=0, errors=[f"Pack path not found: {pack_path}"])

    # 1. Path hygiene, ZipSlip defense, and namespace validation
    for rel in files:
        if rel not in zip_slip_checked:
            slip_err = _check_zip_slip_member(rel)
            if slip_err is not None:
                errors.append(slip_err)
        try:
            rel.encode("ascii")
        except UnicodeEncodeError:
            errors.append(f"Non-ASCII archive path: {rel}")
        if rel.startswith("assets/"):
            if not RESOURCE_PATH_RE.match(rel):
                errors.append(f"Invalid Minecraft resource path characters: {rel}")
            seg = rel.split("/")
            if len(seg) >= 2 and not NAMESPACE_RE.match(seg[1]):
                errors.append(f"Invalid Minecraft namespace '{seg[1]}' in path: {rel}")

    # 2. pack.mcmeta schema and Format-65 compliance
    if "pack.mcmeta" not in files:
        errors.append("Missing required root pack.mcmeta")
    else:
        try:
            mcmeta = json.loads(files["pack.mcmeta"].decode("utf-8"))
            pack_obj = mcmeta.get("pack")
            if not isinstance(pack_obj, dict):
                errors.append("pack.mcmeta missing 'pack' object")
            else:
                has_min = "min_format" in pack_obj
                has_max = "max_format" in pack_obj
                has_pf = "pack_format" in pack_obj
                has_sup = "supported_formats" in pack_obj

                if has_min or has_max:
                    if not (has_min and has_max):
                        errors.append("pack.mcmeta must specify both min_format and max_format together")
                    else:
                        min_t = _parse_format_tuple(pack_obj["min_format"])
                        max_t = _parse_format_tuple(pack_obj["max_format"])
                        if min_t is None or max_t is None:
                            errors.append("pack.mcmeta min_format/max_format must be int or [major, minor]")
                        else:
                            if min_t > max_t:
                                errors.append(f"pack.mcmeta min_format {min_t} > max_format {max_t}")
                            if min_t[0] >= 65 and has_sup:
                                errors.append("Format-65+ violation: supported_formats is forbidden when min_format >= 65")
                elif not has_pf:
                    errors.append("pack.mcmeta requires pack_format or min_format/max_format")
        except Exception as exc:
            errors.append(f"Invalid JSON in pack.mcmeta: {exc}")

    # 3. Validate PNG signatures, dimensions, and .png.mcmeta animation frame divisibility
    png_dims: Dict[str, Tuple[int, int]] = {}
    for rel, raw in files.items():
        if not rel.endswith(".png"):
            continue
        if not raw.startswith(PNG_MAGIC):
            errors.append(f"Invalid PNG signature: {rel}")
            continue
        try:
            with Image.open(io.BytesIO(raw)) as im:
                w, h = im.size
                png_dims[rel] = (w, h)
                if w <= 0 or h <= 0:
                    errors.append(f"Non-positive PNG dimensions in {rel}: {w}x{h}")
                if "/textures/item/" in rel and not _is_power_of_two(w):
                    warnings.append(f"Non-power-of-two item texture width in {rel}: {w}x{h}")
                meta_path = f"{rel}.mcmeta"
                if meta_path in files:
                    meta_doc = json.loads(files[meta_path].decode("utf-8"))
                    anim = meta_doc.get("animation")
                    if isinstance(anim, dict):
                        if "frametime" in anim:
                            ft = anim["frametime"]
                            if isinstance(ft, bool) or not isinstance(ft, int) or ft < 1:
                                errors.append(f"Invalid animation frametime ({ft}) in {meta_path}: must be integer >= 1")
                        if h % w != 0:
                            errors.append(f"Animated strip height {h} not divisible by width {w} in {rel}")
                        else:
                            n_frames = h // w
                            for fr in anim.get("frames", []):
                                if isinstance(fr, dict):
                                    f_idx = fr.get("index")
                                    if "time" in fr:
                                        ft_item = fr["time"]
                                        if isinstance(ft_item, bool) or not isinstance(ft_item, int) or ft_item < 1:
                                            errors.append(f"Invalid animation frame time ({ft_item}) in {meta_path}")
                                else:
                                    f_idx = fr
                                if isinstance(f_idx, bool) or not isinstance(f_idx, int) or f_idx < 0 or f_idx >= n_frames:
                                    errors.append(f"Animation frame index {f_idx} out of bounds (0..{n_frames - 1}) in {meta_path}")
        except Exception as exc:
            errors.append(f"Corrupt PNG or mcmeta for {rel}: {exc}")

    # 4. Validate JSON syntax across all JSON / mcmeta files + reference closure
    for rel, raw in files.items():
        if not (rel.endswith(".json") or rel.endswith(".mcmeta")):
            continue
        try:
            doc = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            errors.append(f"Invalid JSON in {rel}: {exc}")
            continue

        # 4a. Client Item Model Definitions: assets/<ns>/items/<id>.json
        parts = rel.split("/")
        if len(parts) >= 4 and parts[0] == "assets" and parts[2] == "items" and rel.endswith(".json"):
            refs: List[str] = []
            _collect_model_refs(doc.get("model"), refs)
            if not refs:
                errors.append(f"Item definition {rel} declares no minecraft:model target")
            for ref in refs:
                ns, mpath = ref.split(":", 1) if ":" in ref else ("minecraft", ref)
                if ns == "minecraft":
                    continue
                expected = f"assets/{ns}/models/{mpath}.json"
                if expected not in files:
                    errors.append(f"Missing model '{expected}' referenced by {rel}")

        # 4b. Models: assets/<ns>/models/<...>.json
        if len(parts) >= 4 and parts[0] == "assets" and parts[2] == "models" and rel.endswith(".json"):
            textures = doc.get("textures", {})
            if isinstance(textures, dict):
                for tkey, tref in textures.items():
                    if not isinstance(tref, str) or tref.startswith("#"):
                        continue
                    ns, tpath = tref.split(":", 1) if ":" in tref else ("minecraft", tref)
                    if ns == "minecraft":
                        continue
                    expected_png = f"assets/{ns}/textures/{tpath}.png"
                    if expected_png not in files:
                        errors.append(f"Missing texture '{expected_png}' (key '{tkey}') referenced by {rel}")
            elements = doc.get("elements")
            if isinstance(elements, list):
                for e_idx, el in enumerate(elements):
                    for fname, fobj in el.get("faces", {}).items():
                        uv = fobj.get("uv")
                        if uv is not None:
                            if len(uv) != 4 or any(v < 0 or v > 16 for v in uv):
                                errors.append(f"Model {rel} element[{e_idx}] face '{fname}' UV out of [0..16]: {uv}")

        # 4c. Fonts: assets/<ns>/font/<...>.json
        if len(parts) >= 4 and parts[0] == "assets" and parts[2] == "font" and rel.endswith(".json"):
            for p_idx, prov in enumerate(doc.get("providers", [])):
                if prov.get("type") == "bitmap":
                    f_ref = prov.get("file", "")
                    ascent = prov.get("ascent", 0)
                    height = prov.get("height", 8)
                    if ascent > height:
                        errors.append(f"Font {rel} provider[{p_idx}] ascent ({ascent}) > height ({height})")
                    ns, fpath = f_ref.split(":", 1) if ":" in f_ref else ("minecraft", f_ref)
                    if ns != "minecraft":
                        expected_png = f"assets/{ns}/textures/{fpath}"
                        if expected_png not in files:
                            errors.append(f"Missing bitmap font texture '{expected_png}' in {rel}")
                        elif expected_png in png_dims:
                            tw, th = png_dims[expected_png]
                            chars = prov.get("chars", [])
                            if not isinstance(chars, list) or not chars:
                                errors.append(f"Bitmap font provider[{p_idx}] in {rel} has empty chars")
                            elif not all(isinstance(row, str) for row in chars):
                                errors.append(f"Bitmap font provider[{p_idx}] in {rel} has non-string chars row")
                            else:
                                grid_h = len(chars)
                                grid_w = len(chars[0])
                                if grid_w == 0:
                                    errors.append(f"Bitmap font provider[{p_idx}] in {rel} has empty chars row")
                                elif any(len(row) != grid_w for row in chars):
                                    errors.append(f"Bitmap font provider[{p_idx}] in {rel} has ragged chars row lengths")
                                else:
                                    if tw % grid_w != 0 or th % grid_h != 0:
                                        errors.append(f"Bitmap font texture {expected_png} ({tw}x{th}) not divisible by {grid_w}x{grid_h}")
                                    if (tw // grid_w) > 256 or (th // grid_h) > 256:
                                        errors.append(f"Bitmap font glyph cell exceeds 256px in {expected_png}")

    return ValidationResult(ok=len(errors) == 0, checked_files=len(files), errors=errors, warnings=warnings)


def audit_bbmodel_geometry_dict(bb_dict: Mapping[str, Any]) -> Dict[str, Any]:
    """Run exact 3D OBB 15-axis SAT interpenetration and coplanar z-fight audit on a .bbmodel dict."""
    oc = _load_omni_corpus_module()
    geo = oc.audit_obb_geometry(bb_dict, model_format="bbmodel")
    return {
        "visible_cube_count": int(geo["visible_cube_count"]),
        "interpenetrating_pairs": int(geo["interpenetrating_pairs"]),
        "coplanar_zfight_pairs": int(geo["coplanar_zfight_pairs"]),
        "max_penetration_voxels": float(geo["max_penetration_voxels"]),
        "interpenetration_rate": float(geo["interpenetration_rate"]),
        "concentric_inflate_pairs": int(geo["concentric_inflate_pairs"]),
        "inflate_stats": dict(geo["inflate_stats"]),
        "bounding_box": list(geo["bounding_box"]),
    }


def validate_bbmodel(bbmodel_path: Path, strict_geometry: bool = False) -> ValidationResult:
    """Validate Blockbench 4.10 .bbmodel structure, UVs, base64 textures, ModelEngine v4 rules, and OBB geometry."""
    errors: List[str] = []
    warnings: List[str] = []
    try:
        data = json.loads(bbmodel_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return ValidationResult(ok=False, checked_files=1, errors=[f"Invalid JSON in {bbmodel_path}: {exc}"])

    meta = data.get("meta", {})
    if meta.get("format_version") != "4.10":
        warnings.append(f"Expected format_version '4.10' for ModelEngine v4 compatibility, got '{meta.get('format_version')}'")
    if meta.get("model_format") != "free":
        errors.append(f"Expected model_format 'free', got '{meta.get('model_format')}'")
    if meta.get("box_uv") is not False:
        errors.append("Expected box_uv: false for per-face UV mapping")

    res = data.get("resolution", {})
    res_w = int(res.get("width", 0))
    res_h = int(res.get("height", 0))
    if res_w <= 0 or res_h <= 0:
        errors.append(f"Invalid resolution: {res}")

    # Validate textures
    textures = data.get("textures", [])
    if not textures:
        errors.append("No textures embedded in .bbmodel")
    for t_idx, tex in enumerate(textures):
        src = tex.get("source", "")
        if not src.startswith("data:image/png;base64,"):
            errors.append(f"Texture[{t_idx}] missing embedded base64 PNG data URI")
        else:
            try:
                raw = base64.b64decode(src.split(",", 1)[1])
                if not raw.startswith(PNG_MAGIC):
                    errors.append(f"Texture[{t_idx}] base64 payload is not a valid PNG")
            except Exception as exc:
                errors.append(f"Texture[{t_idx}] base64 decode failed: {exc}")

    # Collect cube elements, validate UVs, and compute atlas utilization telemetry
    cubes_by_uuid: Dict[str, Dict[str, Any]] = {}
    uv_rects: List[Tuple[float, float, float, float]] = []
    used_uv_area = 0.0
    visible_cubes = 0
    for el in data.get("elements", []):
        uid = el.get("uuid", "")
        cubes_by_uuid[uid] = el
        has_visible_face = False
        for fname, fdata in el.get("faces", {}).items():
            if fdata.get("texture") is None:
                continue
            has_visible_face = True
            uv = fdata.get("uv", [])
            if len(uv) != 4:
                errors.append(f"Cube '{el.get('name')}' face '{fname}' invalid UV length")
            elif uv[0] < 0 or uv[1] < 0 or uv[2] > res_w or uv[3] > res_h:
                errors.append(f"Cube '{el.get('name')}' face '{fname}' UV {uv} exceeds resolution {res_w}x{res_h}")
            else:
                x0, x1 = (float(uv[0]), float(uv[2])) if uv[0] <= uv[2] else (float(uv[2]), float(uv[0]))
                y0, y1 = (float(uv[1]), float(uv[3])) if uv[1] <= uv[3] else (float(uv[3]), float(uv[1]))
                used_uv_area += (x1 - x0) * (y1 - y0)
                uv_rects.append((x0, y0, x1, y1))
        if has_visible_face:
            visible_cubes += 1

    uv_overlaps = 0
    for i_r in range(len(uv_rects)):
        ax0, ay0, ax1, ay1 = uv_rects[i_r]
        for j_r in range(i_r + 1, len(uv_rects)):
            bx0, by0, bx1, by1 = uv_rects[j_r]
            if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                uv_overlaps += 1

    uv_fill_ratio = round(used_uv_area / float(res_w * res_h), 4) if (res_w > 0 and res_h > 0) else 0.0
    if visible_cubes >= 10 and uv_fill_ratio < 0.25:
        warnings.append(
            f"Low UV atlas fill ratio ({uv_fill_ratio:.2%}) on {visible_cubes}-cube model at {res_w}x{res_h}"
        )

    # Walk outliner, check UUID references and ModelEngine hitbox X==Z rule
    bone_uuids: Dict[str, str] = {}

    def walk(nodes: Sequence[Any], current_bone: Optional[str]) -> None:
        for item in nodes:
            if isinstance(item, str):
                if item not in cubes_by_uuid:
                    errors.append(f"Outliner references unknown cube UUID '{item}'")
                elif current_bone == "hitbox" or (current_bone and current_bone.startswith("b_")):
                    el = cubes_by_uuid[item]
                    dx = abs(el["to"][0] - el["from"][0])
                    dz = abs(el["to"][2] - el["from"][2])
                    if abs(dx - dz) > 1e-4:
                        errors.append(f"ModelEngine bone '{current_bone}' requires square hitbox (X={dx} != Z={dz})")
            elif isinstance(item, dict):
                bname = item.get("name", "")
                buid = item.get("uuid", "")
                bone_uuids[buid] = bname
                if bname == "v_glow" or bname.startswith("v_glow"):
                    errors.append(f"Invalid ModelEngine v4 bone prefix '{bname}': use embedded _e.png emissive texture instead")
                if bname.startswith("ob_"):
                    direct_cubes = [c for c in item.get("children", []) if isinstance(c, str)]
                    if len(direct_cubes) > 1:
                        errors.append(
                            f"ModelEngine v4 OBB bone '{bname}' has {len(direct_cubes)} cubes; ob_ is reserved for single-cube sub-hitboxes"
                        )
                walk(item.get("children", []), bname)

    walk(data.get("outliner", []), None)

    # Validate animations
    for anim in data.get("animations", []):
        aname = anim.get("name", "<unnamed>")
        if float(anim.get("length", 0.0)) <= 0.0:
            errors.append(f"Animation '{aname}' has non-positive length")
        for buid, animator in anim.get("animators", {}).items():
            if buid not in bone_uuids:
                errors.append(f"Animation '{aname}' targets unknown bone UUID '{buid}'")
            for kf in animator.get("keyframes", []):
                if kf.get("channel") not in ("rotation", "position", "scale"):
                    errors.append(f"Animation '{aname}' has invalid channel '{kf.get('channel')}'")
                if not kf.get("data_points"):
                    errors.append(f"Animation '{aname}' keyframe missing data_points")

    geo_audit = audit_bbmodel_geometry_dict(data)
    if geo_audit["interpenetrating_pairs"] > 0:
        msg = (
            f"Geometry interpenetration: {geo_audit['interpenetrating_pairs']} intersecting cube pairs "
            f"(max penetration {geo_audit['max_penetration_voxels']:.3f} voxels)"
        )
        if strict_geometry:
            errors.append(msg)
        else:
            warnings.append(msg)
    if geo_audit["coplanar_zfight_pairs"] > 0:
        msg = (
            f"Geometry coplanar z-fighting: {geo_audit['coplanar_zfight_pairs']} overlapping coplanar face pairs"
        )
        if strict_geometry:
            errors.append(msg)
        else:
            warnings.append(msg)

    return ValidationResult(
        ok=len(errors) == 0,
        checked_files=1,
        errors=errors,
        warnings=warnings,
        metrics={
            "atlas_resolution": [res_w, res_h],
            "visible_cubes": visible_cubes,
            "uv_face_count": len(uv_rects),
            "uv_fill_ratio": uv_fill_ratio,
            "uv_overlaps": uv_overlaps,
            "interpenetrating_pairs": geo_audit["interpenetrating_pairs"],
            "coplanar_zfight_pairs": geo_audit["coplanar_zfight_pairs"],
            "max_penetration_voxels": geo_audit["max_penetration_voxels"],
            "inflate_stats": geo_audit["inflate_stats"],
            "geometry": geo_audit,
        },
    )


# ---------------------------------------------------------------------------
# 4B. External Artist PNG Ingestion & Declarative pack_spec.yml Compiler
# ---------------------------------------------------------------------------


def _parse_pua_codepoint(raw: Any) -> int:
    if isinstance(raw, int) and not isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        s = raw.strip()
        if s.upper().startswith("U+"):
            return int(s[2:], 16)
        if s.lower().startswith("0x"):
            return int(s[2:], 16)
        if s.lower().startswith("\\u") and len(s) == 6:
            return int(s[2:], 16)
        if len(s) == 1:
            return ord(s)
    raise ValueError(f"Invalid PUA codepoint specification '{raw}': expected e.g. 'U+E100'")


def _resolve_spec_rel_path(
    spec_dir: Path,
    rel_path: str,
    allow_external_paths: bool = False,
    field_label: str = "path",
) -> Path:
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise ValueError(f"Invalid empty {field_label}")
    base_root = spec_dir.resolve()
    raw_p = Path(rel_path)
    candidate = raw_p.resolve() if raw_p.is_absolute() else (base_root / raw_p).resolve()
    if not allow_external_paths:
        try:
            candidate.relative_to(base_root)
        except ValueError as exc:
            raise ValueError(
                f"Path traversal blocked for {field_label} '{rel_path}': resolves outside '{base_root}'"
            ) from exc
    if not candidate.is_file():
        raise ValueError(f"Missing file for {field_label}: '{candidate}'")
    return candidate


def _harmonize_rgba_oklab_vec(
    arr: np.ndarray,
    engine: OklabPaletteEngine,
    theme_name: str,
    theme_registry: Mapping[str, ThemeSpec],
    strength: float = 0.35,
) -> np.ndarray:
    """Vectorized Oklab/Oklch palette harmonization preserving exact input alpha channel."""
    s = clamp(float(strength), 0.0, 1.0)
    if s <= 0.0:
        return arr.copy()

    ramps = engine.build_theme_ramps(theme_name, stops=5, theme_registry=theme_registry)
    pal_rgb: List[Tuple[int, int, int]] = []
    for rname in ("primary", "accent", "gem", "grip"):
        pal_rgb.extend(ramps[rname])
    pal_lab_list = [
        linear_srgb_to_oklab(
            srgb_to_linear(c[0] / 255.0),
            srgb_to_linear(c[1] / 255.0),
            srgb_to_linear(c[2] / 255.0),
        )
        for c in pal_rgb
    ]
    pal_lab = np.array(pal_lab_list, dtype=np.float64)
    pal_C = np.hypot(pal_lab[:, 1], pal_lab[:, 2])
    pal_h = np.degrees(np.arctan2(pal_lab[:, 2], pal_lab[:, 1])) % 360.0

    out = arr.copy()
    mask = arr[:, :, 3] > 0
    if not np.any(mask):
        return out

    rgb_f = arr[mask, :3].astype(np.float64) / 255.0
    lin = np.where(rgb_f <= 0.04045, rgb_f / 12.92, np.power((rgb_f + 0.055) / 1.055, 2.4))
    r_l, g_l, b_l = lin[:, 0], lin[:, 1], lin[:, 2]

    l_cone = 0.4122214708 * r_l + 0.5363325363 * g_l + 0.0514459929 * b_l
    m_cone = 0.2119034982 * r_l + 0.6806995451 * g_l + 0.1073969566 * b_l
    s_cone = 0.0883024619 * r_l + 0.2817188376 * g_l + 0.6299787005 * b_l
    l_root = np.cbrt(l_cone)
    m_root = np.cbrt(m_cone)
    s_root = np.cbrt(s_cone)

    L_src = 0.2104542553 * l_root + 0.7936177850 * m_root - 0.0040720468 * s_root
    a_src = 1.9779984951 * l_root - 2.4285922050 * m_root + 0.4505937099 * s_root
    b_src = 0.0259040371 * l_root + 0.7827717662 * m_root - 0.8086757660 * s_root

    src_lab = np.stack([L_src, a_src, b_src], axis=1)
    diff = src_lab[:, None, :] - pal_lab[None, :, :]
    nearest_idx = np.argmin(np.sum(diff * diff, axis=2), axis=1)

    C_src = np.hypot(a_src, b_src)
    h_src = np.degrees(np.arctan2(b_src, a_src)) % 360.0

    L_ref = pal_lab[nearest_idx, 0]
    C_ref = pal_C[nearest_idx]
    h_ref = pal_h[nearest_idx]

    L_new = np.clip(L_src * (1.0 - 0.25 * s) + L_ref * (0.25 * s), 0.0, 1.0)
    C_new = np.maximum(0.0, C_src * (1.0 - 0.60 * s) + C_ref * (0.60 * s))
    dh = ((h_ref - h_src + 180.0) % 360.0) - 180.0
    h_new = (h_src + s * dh) % 360.0

    rad = np.radians(h_new)
    cos_h = np.cos(rad)
    sin_h = np.sin(rad)

    def _oklch_to_lin_vec(Lv: np.ndarray, Cv: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        av = Cv * cos_h
        bv = Cv * sin_h
        lr = Lv + 0.3963377774 * av + 0.2158037573 * bv
        mr = Lv - 0.1055613458 * av - 0.0638541728 * bv
        sr = Lv - 0.0894841775 * av - 1.2914855480 * bv
        lc = lr * lr * lr
        mc = mr * mr * mr
        sc = sr * sr * sr
        ro = 4.0767416621 * lc - 3.3077115913 * mc + 0.2309699292 * sc
        go = -1.2684380046 * lc + 2.6097574011 * mc - 0.3413193965 * sc
        bo = -0.0041960863 * lc - 0.7034186147 * mc + 1.7076147010 * sc
        return ro, go, bo

    ro, go, bo = _oklch_to_lin_vec(L_new, C_new)
    eps = 1e-6
    oob = (ro < -eps) | (ro > 1.0 + eps) | (go < -eps) | (go > 1.0 + eps) | (bo < -eps) | (bo > 1.0 + eps)
    if np.any(oob):
        lo = np.zeros_like(C_new)
        hi = C_new.copy()
        for _ in range(16):
            mid = 0.5 * (lo + hi)
            rm, gm, bm = _oklch_to_lin_vec(L_new, mid)
            in_g = (rm >= -eps) & (rm <= 1.0 + eps) & (gm >= -eps) & (gm <= 1.0 + eps) & (bm >= -eps) & (bm <= 1.0 + eps)
            lo = np.where(oob & in_g, mid, lo)
            hi = np.where(oob & (~in_g), mid, hi)
        C_final = np.where(oob, lo, C_new)
        ro, go, bo = _oklch_to_lin_vec(L_new, C_final)

    lin_out = np.clip(np.stack([ro, go, bo], axis=1), 0.0, 1.0)
    srgb_out = np.where(lin_out <= 0.0031308, 12.92 * lin_out, 1.055 * np.power(lin_out, 1.0 / 2.4) - 0.055)
    rgb_u8 = np.clip(np.rint(srgb_out * 255.0), 0, 255).astype(np.uint8)
    out[mask, :3] = rgb_u8
    return out


def ingest_external_png(
    source_path: Path,
    engine: OklabPaletteEngine,
    theme_registry: Mapping[str, ThemeSpec],
    ingest_cfg: Optional[Mapping[str, Any]] = None,
    animated: bool = False,
    frames: Optional[int] = None,
    frametime: int = 3,
    mcmeta_path: Optional[Path] = None,
) -> Tuple[Image.Image, Optional[Dict[str, Any]]]:
    """Ingest an external artist PNG with optional nearest resize, padding, Oklab harmonization, and sel-out."""
    cfg = dict(ingest_cfg or {})
    raw_bytes = source_path.read_bytes()
    if not raw_bytes.startswith(PNG_MAGIC):
        raise ValueError(f"External source '{source_path}' is not a valid PNG file")

    with Image.open(io.BytesIO(raw_bytes)) as opened:
        img = opened.convert("RGBA")

    resize_spec = cfg.get("resize")
    if resize_spec is not None:
        if not (isinstance(resize_spec, (list, tuple)) and len(resize_spec) == 2):
            raise ValueError(f"ingest.resize must be [width, height], got {resize_spec}")
        rw, rh = int(resize_spec[0]), int(resize_spec[1])
        if rw <= 0 or rh <= 0:
            raise ValueError(f"ingest.resize dimensions must be positive, got {resize_spec}")
        img = img.resize((rw, rh), Image.Resampling.NEAREST)

    w, h = img.size
    mcmeta: Optional[Dict[str, Any]] = None
    auto_sidecar = Path(f"{source_path}.mcmeta")
    meta_file = mcmeta_path if mcmeta_path is not None else (auto_sidecar if auto_sidecar.is_file() else None)

    if meta_file is not None:
        mcmeta = json.loads(meta_file.read_text(encoding="utf-8"))
        if h % w != 0:
            raise ValueError(f"Animated external PNG '{source_path}' height {h} not divisible by width {w}")
        n_frames = h // w
        anim_obj = mcmeta.get("animation", {}) if isinstance(mcmeta, dict) else {}
        if isinstance(anim_obj, dict):
            for fr in anim_obj.get("frames", []):
                f_idx = fr.get("index") if isinstance(fr, dict) else fr
                if not isinstance(f_idx, int) or isinstance(f_idx, bool) or f_idx < 0 or f_idx >= n_frames:
                    raise ValueError(f"External mcmeta frame index {f_idx} out of bounds (0..{n_frames - 1})")
    elif animated:
        if h < w or h % w != 0:
            raise ValueError(f"Animated external PNG '{source_path}' height {h} must be a positive multiple of width {w}")
        n_frames = h // w
        if frames is not None and int(frames) != n_frames:
            raise ValueError(f"External PNG '{source_path}' has {n_frames} frames, expected {frames}")
        mcmeta = {
            "animation": {
                "frametime": max(1, int(frametime)),
                "interpolate": False,
                "frames": list(range(n_frames)),
            }
        }

    is_strip = mcmeta is not None and h > w and (h % w == 0)
    n_strip_frames = (h // w) if is_strip else 1

    pad_margin = int(cfg.get("pad_transparent_margin", 0) or 0)
    if pad_margin > 0:
        if is_strip:
            new_w = w + 2 * pad_margin
            new_h = new_w * n_strip_frames
            padded = Image.new("RGBA", (new_w, new_h), (0, 0, 0, 0))
            for f_i in range(n_strip_frames):
                frame_crop = img.crop((0, f_i * w, w, (f_i + 1) * w))
                padded.paste(frame_crop, (pad_margin, f_i * new_w + pad_margin))
            img = padded
            w, h = img.size
        else:
            padded = Image.new("RGBA", (w + 2 * pad_margin, h + 2 * pad_margin), (0, 0, 0, 0))
            padded.paste(img, (pad_margin, pad_margin))
            img = padded
            w, h = img.size

    arr = np.array(img, dtype=np.uint8)

    harmonize_theme = cfg.get("harmonize_theme")
    if harmonize_theme:
        h_strength = float(cfg.get("harmonize_strength", 0.35))
        arr = _harmonize_rgba_oklab_vec(arr, engine, str(harmonize_theme), theme_registry, strength=h_strength)
        if bool(cfg.get("harmonize_quantize", False)):
            ramps = engine.build_theme_ramps(str(harmonize_theme), stops=5, theme_registry=theme_registry)
            pal: List[Tuple[int, int, int]] = []
            for rname in ("primary", "accent", "gem", "grip"):
                pal.extend(ramps[rname])
            if is_strip:
                for f_i in range(n_strip_frames):
                    sl = slice(f_i * w, (f_i + 1) * w)
                    arr[sl] = engine.quantize_bayer_oklab(arr[sl], pal, matrix_size=4, strength=0.02)
            else:
                arr = engine.quantize_bayer_oklab(arr, pal, matrix_size=4, strength=0.02)

    if bool(cfg.get("apply_selout", False)):
        prune_corners = bool(cfg.get("prune_corners", True))
        alpha_thresh = int(cfg.get("alpha_threshold", 128))
        if is_strip:
            f0 = arr[0:w, :, :]
            m0 = f0[:, :, 3] > alpha_thresh
            same_mask = all(
                np.array_equal(arr[f_i * w : (f_i + 1) * w, :, 3] > alpha_thresh, m0)
                for f_i in range(1, n_strip_frames)
            )
            if same_mask:
                sel0 = engine.apply_selout(f0, prune_corners=prune_corners)
                out_mask = (sel0[:, :, 3] > 128) & (~m0)
                for f_i in range(n_strip_frames):
                    sl = slice(f_i * w, (f_i + 1) * w)
                    arr[sl][out_mask] = sel0[out_mask]
            else:
                for f_i in range(n_strip_frames):
                    sl = slice(f_i * w, (f_i + 1) * w)
                    arr[sl] = engine.apply_selout(arr[sl], prune_corners=prune_corners)
        else:
            arr = engine.apply_selout(arr, prune_corners=prune_corners)

    return Image.fromarray(arr, mode="RGBA"), mcmeta


_PACK_FORMAT_ALIASES: Dict[str, str] = {
    "universal": "universal",
    "legacy_1_21_4": "legacy_1_21_4",
    "modern_26_3": "modern_26_3",
    "46": "legacy_1_21_4",
    "format_46": "legacy_1_21_4",
    "format-46": "legacy_1_21_4",
    "65": "modern_26_3",
    "65+": "modern_26_3",
    "format_65": "modern_26_3",
    "format-65": "modern_26_3",
}


def load_and_validate_pack_spec(
    spec_path: Path,
    allow_external_paths: bool = False,
) -> Dict[str, Any]:
    """Parse and strictly validate a v3.0 declarative pack_spec.yml manifest."""
    if not spec_path.is_file():
        raise ValueError(f"Pack spec file not found: {spec_path}")
    raw_doc = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    if not isinstance(raw_doc, dict):
        raise ValueError(f"Pack spec '{spec_path}' must be a YAML mapping")

    schema_ver = raw_doc.get("schema_version", 3)
    if isinstance(schema_ver, bool) or schema_ver != 3:
        raise ValueError(f"Unsupported pack_spec schema_version '{schema_ver}': expected 3")

    pack_raw = raw_doc.get("pack")
    if not isinstance(pack_raw, dict):
        raise ValueError("pack_spec.yml requires a 'pack' mapping section")

    namespace = validate_namespace(str(pack_raw.get("namespace", "omnisamp")))
    raw_pack_name = pack_raw["name"] if "name" in pack_raw else "OmniPack"
    if raw_pack_name is None or isinstance(raw_pack_name, bool):
        raise ValueError(f"Invalid pack.name '{raw_pack_name}': expected non-empty string matching ^[A-Za-z0-9._-]+$")
    pack_name = validate_pack_name(str(raw_pack_name), field_name="pack.name")
    raw_pack_version = pack_raw["version"] if "version" in pack_raw else "1.0.0"
    if raw_pack_version is None or isinstance(raw_pack_version, bool):
        raise ValueError(f"Invalid pack.version '{raw_pack_version}': expected non-empty string matching ^[A-Za-z0-9._-]+$")
    pack_version = validate_pack_name(str(raw_pack_version), field_name="pack.version")
    description = str(pack_raw.get("description", "OmniSMP Custom Resource Pack"))

    raw_formats = pack_raw.get("formats", ["universal", "legacy_1_21_4", "modern_26_3"])
    if not isinstance(raw_formats, list) or not raw_formats:
        raise ValueError("pack.formats must be a non-empty list")
    formats: List[str] = []
    for fmt in raw_formats:
        key = _PACK_FORMAT_ALIASES.get(str(fmt).strip().lower())
        if key is None:
            raise ValueError(
                f"Invalid pack format '{fmt}': expected subset of universal, legacy_1_21_4, modern_26_3"
            )
        if key not in formats:
            formats.append(key)

    keep_inv = pack_raw.get("keep_inventory_label", False)
    if not isinstance(keep_inv, bool):
        raise ValueError("pack.keep_inventory_label must be a boolean")

    comp_raw = raw_doc.get("compression") or {}
    if not isinstance(comp_raw, dict):
        raise ValueError("compression section must be a mapping")
    pack_compress_flag = pack_raw.get("compress_png")
    if pack_compress_flag is not None and not isinstance(pack_compress_flag, bool):
        raise ValueError("pack.compress_png must be a boolean")
    comp_enabled = bool(comp_raw.get("enabled", True if pack_compress_flag is None else pack_compress_flag))
    if pack_compress_flag is False and "enabled" not in comp_raw:
        comp_enabled = False

    if "max_colors" in pack_raw and "max_colors" not in comp_raw:
        max_colors_val = _validate_int_range(pack_raw["max_colors"], "pack.max_colors", 2, 256)
    else:
        max_colors_val = _validate_int_range(comp_raw.get("max_colors", 256), "compression.max_colors", 2, 256)

    if "zip_level" in pack_raw and "zip_level" not in comp_raw:
        zip_level_val = _validate_int_range(pack_raw["zip_level"], "pack.zip_level", 0, 9)
    else:
        zip_level_val = _validate_int_range(comp_raw.get("zip_level", 9), "compression.zip_level", 0, 9)

    compression_cfg = {
        "enabled": comp_enabled,
        "max_colors": max_colors_val,
        "allow_lossy_quantize": bool(comp_raw.get("allow_lossy_quantize", False)),
        "compact_json": bool(comp_raw.get("compact_json", True)),
        "zip_level": zip_level_val,
        "store_incompressible_png": bool(comp_raw.get("store_incompressible_png", True)),
    }

    # Build local theme registry without mutating global THEME_PRESETS
    theme_registry: Dict[str, ThemeSpec] = dict(THEME_PRESETS)
    custom_themes = raw_doc.get("themes") or {}
    if not isinstance(custom_themes, dict):
        raise ValueError("themes section must be a mapping")
    for tname, tcfg in custom_themes.items():
        if not isinstance(tcfg, dict):
            raise ValueError(f"Custom theme '{tname}' must be a mapping")
        for req_hex in ("primary_hex", "accent_hex", "gem_hex", "grip_hex"):
            hex_to_rgb(str(tcfg.get(req_hex, "")))
        theme_registry[str(tname)] = ThemeSpec(
            name=str(tname),
            display_name=str(tcfg.get("display_name", tname)),
            primary_hex=str(tcfg["primary_hex"]),
            accent_hex=str(tcfg["accent_hex"]),
            gem_hex=str(tcfg["gem_hex"]),
            grip_hex=str(tcfg["grip_hex"]),
            primary_metallic=bool(tcfg.get("primary_metallic", True)),
            accent_metallic=bool(tcfg.get("accent_metallic", True)),
        )

    raw_items = raw_doc.get("items") or []
    raw_overlays = raw_doc.get("gui_overlays") or []
    raw_bbmodels: List[Any] = []
    if raw_doc.get("bbmodels"):
        raw_bbmodels.extend(raw_doc["bbmodels"])
    if raw_doc.get("models"):
        raw_bbmodels.extend(raw_doc["models"])

    if not raw_items and not raw_overlays and not raw_bbmodels:
        raise ValueError("pack_spec.yml must define at least one entry in items, gui_overlays, or models/bbmodels")

    spec_dir = spec_path.parent

    # Validate items
    seen_item_ids: set[str] = set()
    used_cmds: Dict[Tuple[str, int], str] = {}
    max_cmd_by_base: Dict[str, int] = {}
    parsed_items: List[Dict[str, Any]] = []
    icon_count = 0

    # First pass: validate structure and collect explicitly declared CMDs
    explicit_cmds_by_base: Dict[str, set[int]] = {}
    for idx, raw_it in enumerate(raw_items):
        if not isinstance(raw_it, dict):
            raise ValueError(f"items[{idx}] must be a mapping")
        item_id = str(raw_it.get("id", "")).strip()
        if (
            not item_id
            or not RESOURCE_PATH_RE.match(item_id)
            or item_id.startswith("/")
            or item_id.endswith("/")
            or ".." in item_id.split("/")
        ):
            raise ValueError(f"items[{idx}] has invalid Minecraft item id '{item_id}'")
        if item_id in seen_item_ids:
            raise ValueError(f"Duplicate item id '{item_id}' in pack_spec.yml")
        seen_item_ids.add(item_id)

        has_arch = raw_it.get("archetype") is not None
        has_src = raw_it.get("source_png") is not None
        if has_arch == has_src:
            raise ValueError(
                f"Item '{item_id}' must specify exactly one of 'archetype' (procedural) or 'source_png' (external)"
            )

        raw_base_item = raw_it.get("base_item")
        if has_arch:
            arch = str(raw_it["archetype"]).lower().strip()
            if arch not in VALID_ARCHETYPES:
                raise ValueError(f"Item '{item_id}' has unknown archetype '{arch}'")
            theme = str(raw_it.get("theme", "volcanic_obsidian"))
            if theme not in theme_registry:
                raise ValueError(f"Item '{item_id}' references unknown theme '{theme}'")
            size = int(raw_it.get("size", 16))
            if size not in (16, 32):
                raise ValueError(f"Item '{item_id}' size must be 16 or 32, got {size}")
            default_base = ARCHETYPE_BASE_ITEMS.get(arch, "paper")
        else:
            arch = None
            theme = None
            size = None
            default_base = "paper"

        if raw_base_item is not None:
            base_item = validate_base_item(raw_base_item, item_id=item_id)
        else:
            base_item = validate_base_item(default_base, item_id=item_id)

        raw_cmd = raw_it.get("cmd", raw_it.get("custom_model_data"))
        if raw_cmd is not None:
            if isinstance(raw_cmd, bool) or not isinstance(raw_cmd, int) or raw_cmd < 1:
                raise ValueError(f"Item '{item_id}' cmd must be a positive integer >= 1, got {raw_cmd}")
            pair = (base_item, raw_cmd)
            if pair in used_cmds:
                raise ValueError(
                    f"Duplicate CustomModelData collision for ({base_item}, cmd={raw_cmd}): "
                    f"conflicts between '{used_cmds[pair]}' and '{item_id}'"
                )
            used_cmds[pair] = item_id
            explicit_cmds_by_base.setdefault(base_item, set()).add(raw_cmd)
            max_cmd_by_base[base_item] = max(max_cmd_by_base.get(base_item, 1000), raw_cmd)

        if bool(raw_it.get("emit_font_icon", True)):
            icon_count += 1
            if icon_count > 256:
                raise ValueError(
                    f"Font icon PUA codepoint overflow on item '{item_id}': max 256 item icons (U+E000..U+E0FF)"
                )

    next_cmd_by_base: Dict[str, int] = {b: max(1001, m + 1) for b, m in max_cmd_by_base.items()}
    for raw_it in raw_items:
        item_id = str(raw_it["id"]).strip()
        is_proc = raw_it.get("archetype") is not None
        arch = str(raw_it["archetype"]).lower().strip() if is_proc else None
        raw_base_item = raw_it.get("base_item")
        if raw_base_item is not None:
            base_item = validate_base_item(raw_base_item, item_id=item_id)
        else:
            base_item = validate_base_item(
                ARCHETYPE_BASE_ITEMS.get(arch or "", "paper") if is_proc else "paper",
                item_id=item_id,
            )
        raw_cmd = raw_it.get("cmd", raw_it.get("custom_model_data"))
        if raw_cmd is None:
            cand_cmd = next_cmd_by_base.get(base_item, 1001)
            used_set = explicit_cmds_by_base.setdefault(base_item, set())
            while cand_cmd in used_set:
                cand_cmd += 1
            used_set.add(cand_cmd)
            next_cmd_by_base[base_item] = cand_cmd + 1
            cmd_val = cand_cmd
        else:
            cmd_val = int(raw_cmd)

        animated_flag = bool(raw_it.get("animated", False))
        frames_val = raw_it.get("frames")
        if is_proc:
            if frames_val is None:
                frames_val = 6 if animated_flag else 1
            else:
                frames_val = int(frames_val)
        elif frames_val is not None:
            frames_val = int(frames_val)

        entry: Dict[str, Any] = {
            "id": item_id,
            "display_name": str(raw_it.get("display_name") or item_id.replace("_", " ").title()),
            "base_item": base_item,
            "cmd": cmd_val,
            "custom_model_data": cmd_val,
            "parent": str(raw_it.get("parent") or ("minecraft:item/handheld" if arch in ("sword", "pickaxe", "axe", "wand", "staff", "scythe") else "minecraft:item/generated")),
            "emit_font_icon": bool(raw_it.get("emit_font_icon", True)),
            "animated": animated_flag,
            "frames": frames_val,
            "frametime": int(raw_it.get("frametime", 3)),
        }

        if is_proc:
            entry["mode"] = "procedural"
            entry["archetype"] = arch
            entry["theme"] = str(raw_it.get("theme", "volcanic_obsidian"))
            entry["size"] = int(raw_it.get("size", 16))
            entry["seed"] = int(raw_it.get("seed", 0))
            entry["dither"] = float(raw_it.get("dither", 0.04 if entry["size"] >= 32 else 0.0))
            entry["variant_params"] = raw_it.get("variant_params")
        else:
            entry["mode"] = "external"
            src_resolved = _resolve_spec_rel_path(
                spec_dir, str(raw_it["source_png"]), allow_external_paths=allow_external_paths, field_label=f"items[{item_id}].source_png"
            )
            if not src_resolved.read_bytes().startswith(PNG_MAGIC):
                raise ValueError(f"Item '{item_id}' source_png '{src_resolved}' is not a valid PNG")
            entry["source_png"] = src_resolved
            mcmeta_rel = raw_it.get("mcmeta_path")
            entry["mcmeta_path"] = (
                _resolve_spec_rel_path(
                    spec_dir, str(mcmeta_rel), allow_external_paths=allow_external_paths, field_label=f"items[{item_id}].mcmeta_path"
                )
                if mcmeta_rel
                else None
            )
            ingest_nested = dict(raw_it.get("ingest") or {})
            for flat_k in (
                "resize",
                "pad_transparent_margin",
                "harmonize_theme",
                "harmonize_strength",
                "harmonize_quantize",
                "apply_selout",
                "prune_corners",
                "alpha_threshold",
            ):
                if flat_k in raw_it and flat_k not in ingest_nested:
                    ingest_nested[flat_k] = raw_it[flat_k]
            if ingest_nested.get("harmonize_theme") and str(ingest_nested["harmonize_theme"]) not in theme_registry:
                raise ValueError(
                    f"Item '{item_id}' harmonize_theme '{ingest_nested['harmonize_theme']}' is unknown"
                )
            entry["ingest"] = ingest_nested
        parsed_items.append(entry)

    # Validate gui_overlays (strictly U+E100..U+E3FF)
    parsed_overlays: List[Dict[str, Any]] = []
    used_overlay_pua: set[int] = set()
    seen_overlay_names: set[str] = set()
    next_overlay_pua = 0xE100
    for idx, raw_ov in enumerate(raw_overlays):
        if not isinstance(raw_ov, dict):
            raise ValueError(f"gui_overlays[{idx}] must be a mapping")
        ov_name = str(raw_ov.get("name", f"gui_overlay_{idx}")).strip()
        if not RESOURCE_PATH_RE.match(ov_name) or "/" in ov_name:
            raise ValueError(f"Invalid gui_overlay name '{ov_name}'")
        if ov_name in seen_overlay_names:
            raise ValueError(f"Duplicate gui_overlay name '{ov_name}'")
        seen_overlay_names.add(ov_name)

        if raw_ov.get("pua_codepoint") is not None:
            cp = _parse_pua_codepoint(raw_ov["pua_codepoint"])
        else:
            while next_overlay_pua in used_overlay_pua:
                next_overlay_pua += 1
            cp = next_overlay_pua
            next_overlay_pua += 1

        if not (0xE100 <= cp <= 0xE3FF):
            raise ValueError(
                f"GUI overlay '{ov_name}' codepoint U+{cp:04X} is outside allowed U+E100..U+E3FF block "
                "(U+E400..U+E5AF is reserved for negative/positive space shifts)"
            )
        if cp in used_overlay_pua:
            raise ValueError(f"Duplicate GUI overlay PUA codepoint U+{cp:04X} on '{ov_name}'")
        used_overlay_pua.add(cp)

        ov_src = raw_ov.get("source_png")
        ov_src_resolved = None
        if ov_src:
            ov_src_resolved = _resolve_spec_rel_path(
                spec_dir, str(ov_src), allow_external_paths=allow_external_paths, field_label=f"gui_overlays[{ov_name}].source_png"
            )
            if not ov_src_resolved.read_bytes().startswith(PNG_MAGIC):
                raise ValueError(f"GUI overlay '{ov_name}' source_png is not a valid PNG")
        ov_rows = int(raw_ov.get("rows", 6))
        if ov_src_resolved is None and ov_rows not in (3, 6):
            raise ValueError(f"GUI overlay '{ov_name}' rows must be 3 or 6, got {ov_rows}")
        ov_theme = str(raw_ov.get("theme", "solar_gold"))
        if ov_src_resolved is None and ov_theme not in theme_registry:
            raise ValueError(f"GUI overlay '{ov_name}' references unknown theme '{ov_theme}'")

        parsed_overlays.append(
            {
                "name": ov_name,
                "rows": ov_rows,
                "theme": ov_theme,
                "source_png": ov_src_resolved,
                "pua_codepoint": cp,
                "ascent": int(raw_ov.get("ascent", 13)),
                "height": int(raw_ov.get("height", 256)),
            }
        )

    # Validate bbmodels / models
    parsed_bbmodels: List[Dict[str, Any]] = []
    seen_model_names: set[str] = set()
    for idx, raw_bb in enumerate(raw_bbmodels):
        if isinstance(raw_bb, str):
            raw_bb = {"name": raw_bb, "preset": raw_bb}
        if not isinstance(raw_bb, dict):
            raise ValueError(f"bbmodels[{idx}] must be a mapping or preset name string")
        preset = raw_bb.get("preset")
        src_bb = raw_bb.get("source_bbmodel")
        if bool(preset) == bool(src_bb):
            raise ValueError(f"bbmodels[{idx}] must specify exactly one of 'preset' or 'source_bbmodel'")
        m_name = str(raw_bb.get("name") or preset or Path(str(src_bb)).stem).strip()
        if not RESOURCE_PATH_RE.match(m_name) or "/" in m_name:
            raise ValueError(f"Invalid bbmodel name '{m_name}'")
        if m_name in seen_model_names:
            raise ValueError(f"Duplicate bbmodel name '{m_name}'")
        seen_model_names.add(m_name)

        res_val = raw_bb.get("resolution")
        resolved_res: Optional[Tuple[int, int]]
        if res_val is None or (isinstance(res_val, str) and res_val.strip().lower() == "auto"):
            resolved_res = None
        elif isinstance(res_val, (list, tuple)) and len(res_val) == 2:
            resolved_res = (int(res_val[0]), int(res_val[1]))
            if resolved_res[0] <= 0 or resolved_res[1] <= 0:
                raise ValueError(f"bbmodel '{m_name}' resolution must be positive, got {res_val}")
        else:
            raise ValueError(f"bbmodel '{m_name}' invalid resolution '{res_val}': expected [w, h] or 'auto'")

        if preset:
            if str(preset) not in BBMODEL_BUILDERS:
                raise ValueError(f"Unknown bbmodel preset '{preset}'")
            bb_theme = str(raw_bb.get("theme", "celestial_diamond" if preset == "sky_dragon_pet" else "volcanic_obsidian"))
            if bb_theme not in theme_registry:
                raise ValueError(f"bbmodel '{m_name}' references unknown theme '{bb_theme}'")
            parsed_bbmodels.append(
                {
                    "name": m_name,
                    "preset": str(preset),
                    "source_bbmodel": None,
                    "theme": bb_theme,
                    "resolution": resolved_res,
                    "compress_textures": bool(raw_bb.get("compress_textures", True)),
                    "export_textures": bool(raw_bb.get("export_textures", True)),
                }
            )
        else:
            src_bb_path = _resolve_spec_rel_path(
                spec_dir, str(src_bb), allow_external_paths=allow_external_paths, field_label=f"bbmodels[{m_name}].source_bbmodel"
            )
            parsed_bbmodels.append(
                {
                    "name": m_name,
                    "preset": None,
                    "source_bbmodel": src_bb_path,
                    "theme": None,
                    "resolution": resolved_res,
                    "compress_textures": bool(raw_bb.get("compress_textures", True)),
                    "export_textures": bool(raw_bb.get("export_textures", True)),
                }
            )

    pack_icon_raw = pack_raw.get("pack_icon") or {}
    pack_icon_cfg: Dict[str, Any] = {
        "source_png": (
            _resolve_spec_rel_path(
                spec_dir, str(pack_icon_raw["source_png"]), allow_external_paths=allow_external_paths, field_label="pack.pack_icon.source_png"
            )
            if pack_icon_raw.get("source_png")
            else None
        ),
        "theme": str(pack_icon_raw.get("theme", "volcanic_obsidian")),
        "archetype": str(pack_icon_raw.get("archetype", "gem")),
    }
    if pack_icon_cfg["source_png"] is None and pack_icon_cfg["theme"] not in theme_registry:
        raise ValueError(f"pack.pack_icon references unknown theme '{pack_icon_cfg['theme']}'")

    outputs_raw = raw_doc.get("outputs") or {}
    outputs_cfg = {
        "emit_spritesheet": bool(outputs_raw.get("emit_spritesheet", True)),
        "emit_bbmodel_preview": bool(outputs_raw.get("emit_bbmodel_preview", False)),
        "export_raw_sprites": bool(outputs_raw.get("export_raw_sprites", True)),
        "validate": bool(outputs_raw.get("validate", True)),
    }

    return {
        "schema_version": 3,
        "spec_path": spec_path,
        "pack": {
            "name": pack_name,
            "version": pack_version,
            "namespace": namespace,
            "description": description,
            "formats": formats,
            "keep_inventory_label": keep_inv,
            "include_gui_font": bool(pack_raw.get("include_gui_font", True)),
            "include_default_font": bool(pack_raw.get("include_default_font", True)),
            "include_cmd_overrides": bool(pack_raw.get("include_cmd_overrides", True)),
            "pack_icon": pack_icon_cfg,
        },
        "compression": compression_cfg,
        "theme_registry": theme_registry,
        "items": parsed_items,
        "gui_overlays": parsed_overlays,
        "bbmodels": parsed_bbmodels,
        "outputs": outputs_cfg,
    }


class PackSpecCompiler:
    """Deterministic declarative pack_spec.yml compiler (items + external art + GUI overlays + .bbmodels)."""

    def __init__(self, engine: Optional[OklabPaletteEngine] = None) -> None:
        self.engine = engine or OklabPaletteEngine()

    def compile(
        self,
        spec_path: Path,
        out_dir: Path,
        compress_override: Optional[bool] = None,
        skip_preview: bool = False,
        allow_external_paths: bool = False,
    ) -> Dict[str, Any]:
        spec = load_and_validate_pack_spec(spec_path, allow_external_paths=allow_external_paths)
        pack_cfg = spec["pack"]
        comp_cfg = dict(spec["compression"])
        if compress_override is not None:
            comp_cfg["enabled"] = bool(compress_override)
        out_cfg = spec["outputs"]
        theme_reg = spec["theme_registry"]
        ns = pack_cfg["namespace"]

        out_dir.mkdir(parents=True, exist_ok=True)
        sprites_dir = out_dir / "sprites"
        models_dir = out_dir / "models"
        synth = SpriteSynthesizer(self.engine)

        # Stage 1-2: Build procedural sprites and ingest external artist PNGs
        compiled_items: List[Dict[str, Any]] = []
        for item_cfg in spec["items"]:
            if item_cfg["mode"] == "procedural":
                img, mcmeta = synth.generate_sprite(
                    archetype=item_cfg["archetype"],
                    theme=item_cfg["theme"],
                    size=item_cfg["size"],
                    seed=item_cfg["seed"],
                    frames=item_cfg["frames"],
                    frametime=item_cfg["frametime"],
                    dither=item_cfg["dither"],
                    variant_params=item_cfg.get("variant_params"),
                    theme_registry=theme_reg,
                )
            else:
                img, mcmeta = ingest_external_png(
                    source_path=item_cfg["source_png"],
                    engine=self.engine,
                    theme_registry=theme_reg,
                    ingest_cfg=item_cfg.get("ingest"),
                    animated=item_cfg["animated"],
                    frames=item_cfg.get("frames"),
                    frametime=item_cfg["frametime"],
                    mcmeta_path=item_cfg.get("mcmeta_path"),
                )

            png_path: Optional[Path] = None
            if out_cfg["export_raw_sprites"]:
                sprites_dir.mkdir(parents=True, exist_ok=True)
                png_path = sprites_dir / f"{item_cfg['id']}.png"
                if comp_cfg["enabled"]:
                    save_compressed_png(
                        img,
                        png_path,
                        max_colors=comp_cfg["max_colors"],
                        allow_lossy_quantize=comp_cfg["allow_lossy_quantize"],
                    )
                else:
                    img.save(png_path, format="PNG")
                if mcmeta:
                    (sprites_dir / f"{item_cfg['id']}.png.mcmeta").write_text(
                        json.dumps(mcmeta, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
                    )

            compiled_entry = dict(item_cfg)
            compiled_entry["image"] = img
            compiled_entry["mcmeta"] = mcmeta
            compiled_entry["frames"] = (img.height // img.width) if (mcmeta and img.height > img.width) else 1
            compiled_entry["png_path"] = str(png_path) if png_path else None
            compiled_items.append(compiled_entry)

        # Stage 3-4: GUI overlays and conditional container.inventory suppression
        extra_files: Dict[str, bytes] = {}
        extra_font_providers: List[Dict[str, Any]] = []
        gui_overlay_manifest: Dict[str, Any] = {}
        gui_offsets_path: Optional[Path] = None

        if spec["gui_overlays"]:
            gui_builder = ChestGuiOverlayBuilder(namespace=ns, engine=self.engine, theme_registry=theme_reg)
            _, offset_map = build_full_negative_space_advances()
            for ov in spec["gui_overlays"]:
                if ov["source_png"] is not None:
                    with Image.open(ov["source_png"]) as im_ov:
                        ov_img = im_ov.convert("RGBA")
                else:
                    ov_img = gui_builder.render_overlay_png(rows=ov["rows"], theme=ov["theme"])

                if comp_cfg["enabled"]:
                    ov_bytes, _ = compress_png_rgba(
                        ov_img,
                        max_colors=comp_cfg["max_colors"],
                        allow_lossy_quantize=comp_cfg["allow_lossy_quantize"],
                    )
                else:
                    buf_ov = io.BytesIO()
                    ov_img.save(buf_ov, format="PNG")
                    ov_bytes = buf_ov.getvalue()

                tex_rel = f"assets/{ns}/textures/font/{ov['name']}.png"
                extra_files[tex_rel] = ov_bytes
                cp = ov["pua_codepoint"]
                ch = chr(cp)
                extra_font_providers.append(
                    {
                        "type": "bitmap",
                        "file": f"{ns}:font/{ov['name']}.png",
                        "ascent": ov["ascent"],
                        "height": ov["height"],
                        "chars": [ch],
                    }
                )
                gui_overlay_manifest[ov["name"]] = {
                    "rows": ov["rows"],
                    "pua_codepoint": f"U+{cp:04X}",
                    "overlay_glyph": f"\\u{cp:04X}",
                    "paper_title_prefix_escaped": f"\\uF804\\u{cp:04X}\\uE407",
                    "ascent": ov["ascent"],
                    "height": ov["height"],
                }

            if not pack_cfg["keep_inventory_label"]:
                lang_doc = {"container.inventory": ""}
                extra_files["assets/minecraft/lang/en_us.json"] = (
                    json.dumps(lang_doc, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
                    if comp_cfg["compact_json"]
                    else (json.dumps(lang_doc, indent=2, ensure_ascii=True) + "\n").encode("utf-8")
                )

            gui_offsets_doc = {
                "namespace": ns,
                "font_id": f"{ns}:gui",
                "keep_inventory_label": pack_cfg["keep_inventory_label"],
                "overlays": gui_overlay_manifest,
                "shift_count": len(offset_map),
                "shifts": offset_map,
            }
            gui_offsets_path = out_dir / "gui_offsets.json"
            gui_offsets_path.write_text(json.dumps(gui_offsets_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

        # Stage 5: Build / compress .bbmodel rigs
        bbmodel_paths: List[Path] = []
        if spec["bbmodels"]:
            models_dir.mkdir(parents=True, exist_ok=True)
            for bb in spec["bbmodels"]:
                target_bb = models_dir / f"{bb['name']}.bbmodel"
                if bb["preset"]:
                    builder_fn = BBMODEL_BUILDERS[bb["preset"]]
                    # If spec didn't override resolution, let preset keep its optimal default (e.g. 64x64 for sky_dragon_pet)
                    kwargs: Dict[str, Any] = {
                        "theme": bb["theme"],
                        "engine": self.engine,
                        "namespace": ns,
                        "compress_png": bool(bb["compress_textures"] and comp_cfg["enabled"]),
                        "export_textures": bb["export_textures"],
                        "theme_registry": theme_reg,
                    }
                    if bb["resolution"] is not None:
                        kwargs["resolution"] = bb["resolution"]
                    builder_fn(target_bb, **kwargs)
                else:
                    bb_doc = json.loads(bb["source_bbmodel"].read_text(encoding="utf-8"))
                    if bb["compress_textures"] and comp_cfg["enabled"]:
                        for tex in bb_doc.get("textures", []):
                            src_uri = str(tex.get("source", ""))
                            if src_uri.startswith("data:image/png;base64,"):
                                raw_t = base64.b64decode(src_uri.split(",", 1)[1])
                                with Image.open(io.BytesIO(raw_t)) as t_im:
                                    c_t, _ = compress_png_rgba(
                                        t_im,
                                        max_colors=comp_cfg["max_colors"],
                                        allow_lossy_quantize=comp_cfg["allow_lossy_quantize"],
                                    )
                                tex["source"] = "data:image/png;base64," + base64.b64encode(c_t).decode("ascii")
                    target_bb.write_text(json.dumps(bb_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
                bbmodel_paths.append(target_bb)

        # Stage 6: Pack icon, ResourcePackCompiler ZIPs, spritesheet, preview, validation report
        icon_cfg = pack_cfg["pack_icon"]
        if icon_cfg["source_png"] is not None:
            with Image.open(icon_cfg["source_png"]) as icon_im:
                if comp_cfg["enabled"]:
                    pack_icon_bytes, _ = compress_png_rgba(
                        icon_im,
                        max_colors=comp_cfg["max_colors"],
                        allow_lossy_quantize=comp_cfg["allow_lossy_quantize"],
                    )
                else:
                    ibuf = io.BytesIO()
                    icon_im.convert("RGBA").save(ibuf, format="PNG")
                    pack_icon_bytes = ibuf.getvalue()
        else:
            pack_icon_bytes = _build_pack_icon_png(
                self.engine,
                theme=icon_cfg["theme"],
                archetype=icon_cfg["archetype"],
                compress_png=comp_cfg["enabled"],
                theme_registry=theme_reg,
            )

        compiler = ResourcePackCompiler(
            namespace=ns,
            pack_name=pack_cfg["name"],
            version=pack_cfg["version"],
            description=pack_cfg["description"],
            engine=self.engine,
        )
        manifest = compiler.compile_packs(
            item_entries=compiled_items,
            out_dir=out_dir,
            include_gui_font=pack_cfg["include_gui_font"],
            include_default_font=pack_cfg["include_default_font"],
            include_cmd_overrides=pack_cfg["include_cmd_overrides"],
            formats=pack_cfg["formats"],
            extra_files=extra_files,
            extra_font_providers=extra_font_providers,
            pack_icon_bytes=pack_icon_bytes,
            compress_png=comp_cfg["enabled"],
            max_colors=comp_cfg["max_colors"],
            allow_lossy_quantize=comp_cfg["allow_lossy_quantize"],
            compact_json=comp_cfg["compact_json"],
            zip_level=comp_cfg["zip_level"],
            store_incompressible_png=comp_cfg["store_incompressible_png"],
        )
        manifest["gui_overlays"] = gui_overlay_manifest
        manifest["bbmodels"] = [str(p) for p in bbmodel_paths]
        manifest["keep_inventory_label"] = pack_cfg["keep_inventory_label"]
        manifest_path = out_dir / "pack_manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

        spritesheet_path: Optional[Path] = None
        if out_cfg["emit_spritesheet"] and compiled_items:
            spritesheet_path = out_dir / "spritesheet.png"
            synth.render_white_bento_spritesheet(
                compiled_items,
                spritesheet_path,
                title=f"{pack_cfg['name']} v{pack_cfg['version']} - Pixel-Art Asset Suite",
                namespace=ns,
                theme_registry=theme_reg,
            )

        preview_path: Optional[Path] = None
        if out_cfg["emit_bbmodel_preview"] and not skip_preview and bbmodel_paths:
            preview_path = out_dir / "bbmodel_3d_preview.png"
            render_bbmodel_preview(bbmodel_paths, preview_path, title=f"{pack_cfg['name']} - ModelEngine v4 3D QA")

        validations: Dict[str, Any] = {}
        if out_cfg["validate"]:
            for era_key, art in manifest["artifacts"].items():
                validations[f"pack:{era_key}"] = validate_resource_pack(Path(art["path"])).to_dict()
            for mp in bbmodel_paths:
                validations[f"bbmodel:{mp.name}"] = validate_bbmodel(mp).to_dict()

        all_ok = all(v["ok"] for v in validations.values()) if validations else True
        validation_report = {
            "ok": all_ok,
            "pack_name": pack_cfg["name"],
            "version": pack_cfg["version"],
            "namespace": ns,
            "compression": manifest["compression"],
            "validations": validations,
        }
        validation_report_path = out_dir / "validation_report.json"
        validation_report_path.write_text(
            json.dumps(validation_report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
        )

        return {
            "ok": all_ok,
            "spec_path": str(spec_path),
            "out_dir": str(out_dir),
            "namespace": ns,
            "items_compiled": len(compiled_items),
            "gui_overlays_compiled": len(gui_overlay_manifest),
            "bbmodels": [str(p) for p in bbmodel_paths],
            "spritesheet": str(spritesheet_path) if spritesheet_path else None,
            "bbmodel_preview": str(preview_path) if preview_path else None,
            "gui_offsets_json": str(gui_offsets_path) if gui_offsets_path else None,
            "manifest_path": str(manifest_path),
            "validation_report_path": str(validation_report_path),
            "manifest": manifest,
            "validations": validations,
        }


# ---------------------------------------------------------------------------
# 5. OmniRelics v0.1 Experiment Runner & CLI
# ---------------------------------------------------------------------------

OMNIRELICS_V01_CATALOG: List[Dict[str, Any]] = [
    {"id": "volcanic_claymore", "display_name": "Volcanic Claymore", "theme": "volcanic_obsidian", "archetype": "sword", "seed": 0, "frames": 6, "parent": "minecraft:item/handheld"},
    {"id": "volcanic_relic_shard", "display_name": "Volcanic Relic Shard", "theme": "volcanic_obsidian", "archetype": "gem", "seed": 0, "frames": 6, "parent": "minecraft:item/generated"},
    {"id": "celestial_starblade", "display_name": "Celestial Starblade", "theme": "celestial_diamond", "archetype": "sword", "seed": 1, "frames": 6, "parent": "minecraft:item/handheld"},
    {"id": "celestial_arcane_wand", "display_name": "Celestial Arcane Wand", "theme": "celestial_diamond", "archetype": "wand", "seed": 0, "frames": 6, "parent": "minecraft:item/handheld"},
    {"id": "warden_worldbreaker", "display_name": "Warden Worldbreaker", "theme": "emerald_warden", "archetype": "pickaxe", "seed": 0, "frames": 1, "parent": "minecraft:item/handheld"},
    {"id": "warden_guild_badge", "display_name": "Warden Guild Badge", "theme": "emerald_warden", "archetype": "badge", "seed": 0, "frames": 1, "parent": "minecraft:item/generated"},
    {"id": "solar_sell_wand", "display_name": "Solar Sell Wand", "theme": "solar_gold", "archetype": "wand", "seed": 1, "frames": 6, "parent": "minecraft:item/handheld"},
    {"id": "solar_mythic_key", "display_name": "Solar Mythic Key", "theme": "solar_gold", "archetype": "key", "seed": 0, "frames": 1, "parent": "minecraft:item/generated"},
    {"id": "void_amethyst_shard", "display_name": "Void Amethyst Shard", "theme": "amethyst_void", "archetype": "gem", "seed": 1, "frames": 6, "parent": "minecraft:item/generated"},
    {"id": "void_vault_key", "display_name": "Void Vault Key", "theme": "amethyst_void", "archetype": "key", "seed": 1, "frames": 1, "parent": "minecraft:item/generated"},
    {"id": "frost_explosive_pick", "display_name": "Frost Explosive Pick", "theme": "frost_steel", "archetype": "pickaxe", "seed": 1, "frames": 1, "parent": "minecraft:item/handheld"},
    {"id": "frost_crest_badge", "display_name": "Frost Crest Badge", "theme": "frost_steel", "archetype": "badge", "seed": 1, "frames": 1, "parent": "minecraft:item/generated"},
]


def run_build_omnirelics(
    out_dir: Path,
    size: int = 16,
    render_preview: bool = True,
    namespace: str = "omnisamp",
) -> Dict[str, Any]:
    ns = validate_namespace(namespace)
    out_dir.mkdir(parents=True, exist_ok=True)
    sprites_dir = out_dir / "sprites"
    sprites_dir.mkdir(parents=True, exist_ok=True)
    models_dir = out_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    engine = OklabPaletteEngine()
    synth = SpriteSynthesizer(engine)

    compiled_items: List[Dict[str, Any]] = []
    for spec in OMNIRELICS_V01_CATALOG:
        img, mcmeta = synth.generate_sprite(
            archetype=spec["archetype"],
            theme=spec["theme"],
            size=size,
            seed=spec["seed"],
            frames=spec["frames"],
            frametime=3,
            dither=0.04 if size >= 32 else 0.0,
        )
        png_path = sprites_dir / f"{spec['id']}.png"
        save_compressed_png(img, png_path)
        if mcmeta:
            (sprites_dir / f"{spec['id']}.png.mcmeta").write_text(
                json.dumps(mcmeta, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
            )
        entry = dict(spec)
        entry["image"] = img
        entry["mcmeta"] = mcmeta
        entry["png_path"] = str(png_path)
        compiled_items.append(entry)

    # 1. White Bento nearest-zoomed sprite showcase sheet
    spritesheet_path = out_dir / "omnirelics_spritesheet.png"
    synth.render_white_bento_spritesheet(compiled_items, spritesheet_path, namespace=ns)

    # 2. Generate 3 ModelEngine v4 .bbmodel rigs
    guardian_path = models_dir / "volcanic_guardian.bbmodel"
    pedestal_path = models_dir / "mythic_crate_pedestal.bbmodel"
    dragon_path = models_dir / "sky_dragon_pet.bbmodel"
    build_volcanic_guardian_bbmodel(guardian_path, theme="volcanic_obsidian", engine=engine, namespace=ns)
    build_mythic_crate_pedestal_bbmodel(pedestal_path, theme="amethyst_void", engine=engine, namespace=ns)
    build_sky_dragon_pet_bbmodel(dragon_path, theme="celestial_diamond", engine=engine, namespace=ns)

    # 3. Render 4-angle White Bento 3D turnaround via Blender 5.0 headless
    preview_path = out_dir / "bbmodel_3d_preview.png"
    if render_preview:
        render_bbmodel_preview([guardian_path, pedestal_path, dragon_path], preview_path)

    # 4. Compile dual-era + universal MC 1.21.4+ Resource Packs
    compiler = ResourcePackCompiler(
        namespace=ns,
        pack_name="OmniRelics-RP",
        version="1.0.0",
        description="OmniRelics Procedural RPG Resource Pack",
        engine=engine,
    )
    manifest = compiler.compile_packs(compiled_items, out_dir=out_dir, include_gui_font=True)

    # 5. Validate all compiled packs and .bbmodel rigs
    validations: Dict[str, Any] = {}
    for era_key, art in manifest["artifacts"].items():
        v_res = validate_resource_pack(Path(art["path"]))
        validations[f"pack:{era_key}"] = v_res.to_dict()
    for m_path in (guardian_path, pedestal_path, dragon_path):
        v_res = validate_bbmodel(m_path)
        validations[f"bbmodel:{m_path.name}"] = v_res.to_dict()

    all_ok = all(v["ok"] for v in validations.values())
    summary = {
        "ok": all_ok,
        "namespace": ns,
        "out_dir": str(out_dir),
        "sprites_generated": len(compiled_items),
        "spritesheet": str(spritesheet_path),
        "bbmodels": [str(guardian_path), str(pedestal_path), str(dragon_path)],
        "bbmodel_preview": str(preview_path) if render_preview else None,
        "manifest": manifest,
        "validations": validations,
    }
    (out_dir / "experiment_report.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    return summary


def _parse_resolution_arg(raw: Optional[str]) -> Optional[Tuple[int, int]]:
    if raw is None or raw.strip().lower() == "auto":
        return None
    parts = raw.lower().split("x")
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        raise ValueError(f"Invalid --resolution '{raw}': expected WxH (e.g. 64x64) or 'auto'")
    w, h = int(parts[0]), int(parts[1])
    if w <= 0 or h <= 0:
        raise ValueError(f"Invalid --resolution '{raw}': dimensions must be positive")
    return (w, h)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_pixelpack.py",
        description="Procedural Oklab pixel-art, ModelEngine v4 .bbmodel, and MC 1.21.4-26.3+ resource pack compiler.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # palette
    p_pal = sub.add_parser("palette", help="Inspect Oklab hue-shifted ramps for preset themes or a hex color.")
    p_pal.add_argument("--theme", choices=sorted(THEME_PRESETS.keys()), help="Preset theme name.")
    p_pal.add_argument("--hex", dest="base_hex", help="Custom base hex color (e.g. #E8A628).")
    p_pal.add_argument("--stops", type=int, default=5, help="Number of stops in ramp.")
    p_pal.add_argument("--metallic", action="store_true", help="Use metallic specular ramp curve.")

    # sprite
    p_spr = sub.add_parser("sprite", help="Synthesize a procedural Minecraft RPG pixel-art sprite.")
    p_spr.add_argument(
        "--archetype",
        required=True,
        choices=VALID_ARCHETYPES,
        help="Sprite archetype name.",
    )
    p_spr.add_argument("--theme", choices=sorted(THEME_PRESETS.keys()), default="volcanic_obsidian")
    p_spr.add_argument("--size", type=int, choices=[16, 32], default=16)
    p_spr.add_argument("--seed", type=int, default=0)
    p_spr.add_argument("--frames", type=int, default=1, help="Vertical animated strip frame count (>= 1; >1 emits .png.mcmeta).")
    p_spr.add_argument("--frametime", type=int, default=3, help="Animation ticks per frame (>= 1).")
    p_spr.add_argument("--dither", type=float, default=0.0, help="Bayer 4x4 Oklab dither strength (0.0 to 0.5).")
    p_spr.add_argument("--out", required=True, help="Output PNG path.")

    # bbmodel
    p_bb = sub.add_parser("bbmodel", help="Generate a ModelEngine v4 / BetterModel .bbmodel rig with _e.png glow map.")
    p_bb.add_argument("--preset", required=True, choices=sorted(BBMODEL_BUILDERS.keys()))
    p_bb.add_argument("--theme", choices=sorted(THEME_PRESETS.keys()), default="volcanic_obsidian")
    p_bb.add_argument("--namespace", default="omnisamp", help="Minecraft resource pack namespace.")
    p_bb.add_argument("--resolution", default=None, help="Optional UV atlas resolution (e.g. 64x64 or auto).")
    p_bb.add_argument("--out", required=True, help="Output .bbmodel path.")

    # preview-bbmodel
    p_prev = sub.add_parser("preview-bbmodel", help="Render a 4-angle White Bento 3D preview via Blender 5.0.")
    p_prev.add_argument("--bbmodel", action="append", required=True, help="Input .bbmodel path (repeatable).")
    p_prev.add_argument("--out", required=True, help="Output White Bento PNG path.")
    p_prev.add_argument("--title", default="OmniSMP - ModelEngine v4 3D Turnaround QA")

    # build-gui-overlay (alias: gui-overlay)
    p_gui = sub.add_parser(
        "build-gui-overlay",
        aliases=["gui-overlay"],
        help="Generate a 256x256 custom Minecraft Chest GUI overlay PNG + negative-space font/gui.json (-176..+176).",
    )
    p_gui.add_argument("--out", required=True, help="Output directory for overlay PNG, font JSON, and manifest.")
    p_gui.add_argument("--namespace", default="omnisamp", help="Minecraft resource pack namespace.")
    p_gui.add_argument("--name", default="chest_overlay_54", help="Overlay texture stem name.")
    p_gui.add_argument("--rows", type=int, choices=[3, 6], default=6, help="Chest container rows (3=27 slots, 6=54 slots).")
    p_gui.add_argument("--theme", choices=sorted(THEME_PRESETS.keys()), default="solar_gold", help="Gold/accent highlight theme.")
    p_gui.add_argument("--no-zip", action="store_true", help="Skip emitting validated standalone resource pack ZIP.")
    p_gui.add_argument(
        "--keep-inventory-label",
        action="store_true",
        help="Omit assets/minecraft/lang/en_us.json container.inventory override.",
    )
    p_gui.add_argument("--no-compress", action="store_true", help="Disable lossless indexed PNG compression.")

    # compile-spec
    p_spec = sub.add_parser(
        "compile-spec",
        help="Compile a declarative pack_spec.yml manifest into dual-era resource packs and .bbmodel rigs.",
    )
    p_spec.add_argument("spec_pos", nargs="?", default=None, help="Path to pack_spec.yml manifest.")
    p_spec.add_argument("--spec", dest="spec_opt", default=None, help="Path to pack_spec.yml manifest.")
    p_spec.add_argument("--out", required=True, help="Output directory for compiled packs, models, and reports.")
    p_spec.add_argument("--no-compress", action="store_true", help="Disable PNG compression overrides.")
    p_spec.add_argument("--skip-preview", action="store_true", help="Skip Blender 3D turnaround preview rendering.")
    p_spec.add_argument(
        "--allow-external-paths",
        action="store_true",
        help="Allow external source_png/source_bbmodel paths outside the spec directory.",
    )

    # validate-pack
    p_val = sub.add_parser("validate-pack", help="Validate MC 1.21.4-26.3+ resource packs and/or .bbmodel rigs.")
    p_val.add_argument("--pack", help="Resource pack ZIP file or directory.")
    p_val.add_argument("--bbmodel", action="append", default=[], help="Optional .bbmodel file to validate (repeatable).")
    p_val.add_argument(
        "--strict-geometry",
        action="store_true",
        help="Fail .bbmodel validation if any 3D OBB interpenetration or coplanar z-fighting is detected.",
    )

    # score-realism
    p_score = sub.add_parser(
        "score-realism",
        help="Score a 2D pixel-art PNG or directory of PNGs (0..100) against CORPUS_PRIORS_V4.",
    )
    p_score.add_argument("target", help="Path to a PNG image or directory containing PNG sprites.")
    p_score.add_argument("--json", dest="as_json", action="store_true", help="Emit structured JSON output.")

    # build-omnirelics
    p_exp = sub.add_parser("build-omnirelics", help="Build full OmniRelics sprites, .bbmodels, 3D renders, and dual-era resource packs.")
    p_exp.add_argument("--out", required=True, help="Output directory for experiment artifacts.")
    p_exp.add_argument("--size", type=int, choices=[16, 32], default=16)
    p_exp.add_argument("--namespace", default="omnisamp", help="Minecraft resource pack namespace.")
    p_exp.add_argument("--skip-preview", action="store_true", help="Skip Blender 3D turnaround render.")

    return parser


def _emit_cli_error(message: str, code: int = 2) -> int:
    print(json.dumps({"ok": False, "error": message}, indent=2), file=sys.stderr)
    return code


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    engine = OklabPaletteEngine()

    try:
        if args.command == "palette":
            if args.stops < 2 or args.stops > 32:
                return _emit_cli_error(f"Invalid --stops '{args.stops}': must be between 2 and 32", code=2)
            if args.base_hex:
                ramp = engine.build_ramp(args.base_hex, stops=args.stops, metallic=args.metallic)
                print(json.dumps({"base": args.base_hex, "hex": [rgb_to_hex(c) for c in ramp]}, indent=2))
                return 0
            if args.theme:
                ramps = engine.build_theme_ramps(args.theme, stops=args.stops)
                out = {k: [rgb_to_hex(c) for c in v] for k, v in ramps.items()}
                print(json.dumps({"theme": args.theme, "ramps": out}, indent=2))
                return 0
            all_themes = {
                tname: {k: [rgb_to_hex(c) for c in v] for k, v in engine.build_theme_ramps(tname, stops=args.stops).items()}
                for tname in sorted(THEME_PRESETS.keys())
            }
            print(json.dumps(all_themes, indent=2))
            return 0

        if args.command == "sprite":
            if args.frames < 1:
                return _emit_cli_error(f"Invalid --frames '{args.frames}': must be >= 1", code=2)
            if args.frametime < 1:
                return _emit_cli_error(f"Invalid --frametime '{args.frametime}': must be >= 1", code=2)
            if args.dither < 0.0 or args.dither > 0.5:
                return _emit_cli_error(f"Invalid --dither '{args.dither}': must be between 0.0 and 0.5", code=2)
            synth = SpriteSynthesizer(engine)
            img, mcmeta = synth.generate_sprite(
                archetype=args.archetype,
                theme=args.theme,
                size=args.size,
                seed=args.seed,
                frames=args.frames,
                frametime=args.frametime,
                dither=args.dither,
            )
            out_path = Path(args.out)
            save_compressed_png(img, out_path)
            if mcmeta:
                meta_path = Path(f"{out_path}.mcmeta")
                meta_path.write_text(json.dumps(mcmeta, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
            print(json.dumps({"ok": True, "path": str(out_path), "size": list(img.size), "animated": mcmeta is not None}))
            return 0

        if args.command == "bbmodel":
            validate_namespace(args.namespace)
            builder = BBMODEL_BUILDERS[args.preset]
            kwargs: Dict[str, Any] = {
                "theme": args.theme,
                "engine": engine,
                "namespace": args.namespace,
            }
            if args.resolution is not None:
                kwargs["resolution"] = _parse_resolution_arg(args.resolution)
            out_path = builder(Path(args.out), **kwargs)
            v_res = validate_bbmodel(out_path)
            print(json.dumps({"ok": v_res.ok, "path": str(out_path), "validation": v_res.to_dict()}, indent=2))
            return 0 if v_res.ok else 1

        if args.command == "preview-bbmodel":
            paths = [Path(p) for p in args.bbmodel]
            for p in paths:
                if not p.is_file():
                    return _emit_cli_error(f"Model file not found: {p}", code=2)
            out_path = render_bbmodel_preview(paths, Path(args.out), title=args.title)
            print(json.dumps({"ok": True, "preview": str(out_path), "models": [str(p) for p in paths]}, indent=2))
            return 0

        if args.command == "validate-pack":
            report: Dict[str, Any] = {}
            ok = True
            if args.pack:
                p_res = validate_resource_pack(Path(args.pack))
                report["pack"] = p_res.to_dict()
                ok = ok and p_res.ok
            for m in args.bbmodel:
                m_res = validate_bbmodel(Path(m), strict_geometry=bool(args.strict_geometry))
                report[f"bbmodel:{Path(m).name}"] = m_res.to_dict()
                ok = ok and m_res.ok
            if not report:
                return _emit_cli_error("Provide --pack and/or --bbmodel to validate-pack", code=2)
            print(json.dumps({"ok": ok, "results": report}, indent=2))
            return 0 if ok else 1

        if args.command == "score-realism":
            tpath = Path(args.target)
            if not tpath.exists():
                return _emit_cli_error(f"Target path not found: {tpath}", code=2)
            if tpath.is_file():
                res = score_sprite_realism(tpath)
                payload = {"ok": True, "path": str(tpath), **res}
                if args.as_json:
                    print(json.dumps(payload, indent=2))
                else:
                    subs = res["subscores"]
                    print(
                        f"{tpath.name}: {res['overall_score']:.2f}/100 ({res['grade']}) "
                        f"[tonal={subs['tonal_balance']:.1f}, anti_plastic={subs['anti_plastic_specular']:.1f}, "
                        f"grain={subs['micro_grain']:.1f}, outline={subs['outline_grounding']:.1f}, "
                        f"color={subs['color_discipline']:.1f}]"
                    )
                return 0
            pngs = sorted(p for p in tpath.rglob("*.png") if p.is_file())
            if not pngs:
                return _emit_cli_error(f"No PNG files found under directory: {tpath}", code=2)
            entries: List[Dict[str, Any]] = []
            for p_img in pngs:
                s_res = score_sprite_realism(p_img)
                entries.append({"path": str(p_img), **s_res})
            vals = [float(e["overall_score"]) for e in entries]
            summary = {
                "ok": True,
                "directory": str(tpath),
                "count": len(entries),
                "mean_score": round(sum(vals) / len(vals), 2),
                "min_score": round(min(vals), 2),
                "max_score": round(max(vals), 2),
                "files": entries,
            }
            if args.as_json:
                print(json.dumps(summary, indent=2))
            else:
                print(
                    f"{tpath}: {summary['count']} PNGs | mean={summary['mean_score']:.2f} "
                    f"min={summary['min_score']:.2f} max={summary['max_score']:.2f}"
                )
            return 0

        if args.command == "build-omnirelics":
            validate_namespace(args.namespace)
            summary = run_build_omnirelics(
                out_dir=Path(args.out),
                size=args.size,
                render_preview=not args.skip_preview,
                namespace=args.namespace,
            )
            print(json.dumps(summary, indent=2))
            return 0 if summary["ok"] else 1

        if args.command in ("build-gui-overlay", "gui-overlay"):
            validate_namespace(args.namespace)
            builder = ChestGuiOverlayBuilder(namespace=args.namespace, engine=engine)
            res = builder.build(
                out_dir=Path(args.out),
                overlay_name=args.name,
                rows=args.rows,
                theme=args.theme,
                emit_pack_zip=not args.no_zip,
                keep_inventory_label=args.keep_inventory_label,
                compress_png=not args.no_compress,
            )
            print(json.dumps(res, indent=2))
            return 0 if res["ok"] else 1

        if args.command == "compile-spec":
            spec_arg = args.spec_opt or args.spec_pos
            if not spec_arg:
                return _emit_cli_error("Provide a pack_spec.yml path via positional argument or --spec", code=2)
            spec_compiler = PackSpecCompiler(engine=engine)
            res = spec_compiler.compile(
                spec_path=Path(spec_arg),
                out_dir=Path(args.out),
                compress_override=(False if args.no_compress else None),
                skip_preview=args.skip_preview,
                allow_external_paths=args.allow_external_paths,
            )
            print(json.dumps(res, indent=2))
            return 0 if res["ok"] else 1

        return _emit_cli_error(f"Unsupported command '{args.command}'", code=2)
    except (ValueError, KeyError, OSError, yaml.YAMLError) as exc:
        return _emit_cli_error(str(exc), code=2)


if __name__ == "__main__":
    sys.exit(main())
