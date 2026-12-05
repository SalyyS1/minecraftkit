#!/usr/bin/env python3
"""Clean-room deterministic pixel-art VFX engine with dual color/light buffers, 120 Hz physics, 2-bone 3D IK actors, and automated quality judge."""
# Clean-room pixel-art VFX engine inspired by patch-gg/pixelfx (https://github.com/patch-gg/pixelfx, MIT)
# and Hugo Duprez Sprite Fusion open-source pixel-art VFX (https://www.spritefusion.com/pixel-art-vfx, MIT).

from __future__ import annotations

from dataclasses import dataclass, field
import inspect
import math
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image

ColorRGB = Tuple[int, int, int]
ColorLike = Union[ColorRGB, Sequence[int], str]

SIM_HZ: int = 120
FIXED_DT: float = 1.0 / float(SIM_HZ)
MIN_INK_RGB: ColorRGB = (14, 12, 20)

_RAW_BAYER_4X4: Tuple[Tuple[int, ...], ...] = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)

BAYER_4X4: Tuple[Tuple[float, ...], ...] = tuple(
    tuple((v + 0.5) / 16.0 for v in row) for row in _RAW_BAYER_4X4
)

# Particle kind identifiers
P_SPARK: str = "SPARK"
P_MOTE: str = "MOTE"
P_STREAK: str = "STREAK"
P_FIRE: str = "FIRE"
P_SMOKE: str = "SMOKE"
P_VAPOUR: str = "VAPOUR"
P_DUST: str = "DUST"
P_FLAKE: str = "FLAKE"
P_EMBER: str = "EMBER"
P_GRIT: str = "GRIT"

# Particle behavior flags
PF_SMOKES: int = 1 << 0
PF_BOUNCE: int = 1 << 1
PF_GLOW: int = 1 << 2

# Rigid debris kinds
SHARD: str = "SHARD"
CHUNK: str = "CHUNK"

# Supported actor weapons
WEAPONS: Tuple[str, ...] = (
    "greatsword",
    "staff",
    "bow",
    "daggers",
    "totem",
    "focus",
)


def bayer_threshold(x: int, y: int) -> float:
    """Return normalized 4x4 Bayer ordered dither threshold in (0, 1)."""
    return BAYER_4X4[int(y) & 3][int(x) & 3]


def _fnv1a_32(text: str) -> int:
    h = 0x811C9DC5
    for b in text.encode("utf-8"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


class SeededRng:
    """Deterministic Mulberry32 PRNG with zero dependency on global random state."""

    __slots__ = ("_seed", "_state")

    def __init__(self, seed: Union[int, str] = 1) -> None:
        if isinstance(seed, str):
            val = _fnv1a_32(seed)
        else:
            val = int(seed) & 0xFFFFFFFF
        if val == 0:
            val = 0x9E3779B9
        self._seed: int = val
        self._state: int = val

    @property
    def seed(self) -> int:
        return self._seed

    def next_u32(self) -> int:
        self._state = (self._state + 0x6D2B79F5) & 0xFFFFFFFF
        t = self._state
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t = (t ^ (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF))) & 0xFFFFFFFF
        return (t ^ (t >> 14)) & 0xFFFFFFFF

    def random(self) -> float:
        return float(self.next_u32()) / 4294967296.0

    def next(self) -> float:
        return self.random()

    def __call__(self) -> float:
        return self.random()

    def uniform(self, lo: float, hi: float) -> float:
        return lo + (hi - lo) * self.random()

    def signed(self) -> float:
        return self.random() * 2.0 - 1.0

    def randint(self, lo: int, hi: int) -> int:
        if hi <= lo:
            return int(lo)
        span = int(hi) - int(lo) + 1
        return int(lo) + (self.next_u32() % span)

    def randrange(self, start: int, stop: Optional[int] = None) -> int:
        if stop is None:
            if start <= 0:
                return 0
            return self.next_u32() % int(start)
        if stop <= start:
            return int(start)
        return int(start) + (self.next_u32() % (int(stop) - int(start)))

    def chance(self, prob: float) -> bool:
        return self.random() < prob

    def choice(self, seq: Sequence[Any]) -> Any:
        if not seq:
            raise ValueError("Cannot choose from empty sequence")
        return seq[self.next_u32() % len(seq)]

    def gauss(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        u1 = max(1e-7, self.random())
        u2 = self.random()
        z0 = math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)
        return mu + sigma * z0

    def fork(self, salt: Union[int, str]) -> "SeededRng":
        s = _fnv1a_32(salt) if isinstance(salt, str) else (int(salt) & 0xFFFFFFFF)
        mixed = ((self._state ^ s) * 0x85EBCA6B) & 0xFFFFFFFF
        mixed = ((mixed ^ (mixed >> 13)) * 0xC2B2AE35) & 0xFFFFFFFF
        return SeededRng(mixed ^ (mixed >> 16))


def parse_color(col: ColorLike) -> ColorRGB:
    """Convert hex string or RGB sequence to clamped 8-bit RGB tuple."""
    if isinstance(col, str):
        s = col.strip().lstrip("#")
        if len(s) == 3:
            s = "".join(ch * 2 for ch in s)
        if len(s) < 6:
            raise ValueError(f"Invalid hex color: {col!r}")
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    r = max(0, min(255, int(round(col[0]))))
    g = max(0, min(255, int(round(col[1]))))
    b = max(0, min(255, int(round(col[2]))))
    return (r, g, b)


def clamp_ink(col: ColorLike, force_ink: bool = False) -> ColorRGB:
    """Ensure dark ink colors never drop below MIN_INK_RGB and never emit #000000."""
    r, g, b = parse_color(col)
    if force_ink or (r < MIN_INK_RGB[0] and g < MIN_INK_RGB[1] and b < MIN_INK_RGB[2]):
        return (
            max(r, MIN_INK_RGB[0]),
            max(g, MIN_INK_RGB[1]),
            max(b, MIN_INK_RGB[2]),
        )
    if r == 0 and g == 0 and b == 0:
        return MIN_INK_RGB
    return (r, g, b)


def lerp_color(c0: ColorRGB, c1: ColorRGB, t: float) -> ColorRGB:
    u = max(0.0, min(1.0, float(t)))
    return (
        int(round(c0[0] + (c1[0] - c0[0]) * u)),
        int(round(c0[1] + (c1[1] - c0[1]) * u)),
        int(round(c0[2] + (c1[2] - c0[2]) * u)),
    )


def fit_ramp(palette: Sequence[ColorLike], n: int) -> Tuple[ColorRGB, ...]:
    """Resample palette to n discrete stops and clamp darkest ink >= (14, 12, 20)."""
    count = int(n)
    if count <= 0:
        raise ValueError("Ramp size n must be >= 1")
    if not palette:
        raise ValueError("Palette must contain at least one color")

    src = [parse_color(c) for c in palette]
    if count == 1:
        return (clamp_ink(src[0], force_ink=True),)

    if len(src) == 1:
        raw = [src[0]] * count
    else:
        raw = []
        last = len(src) - 1
        for i in range(count):
            pos = (float(i) / float(count - 1)) * float(last)
            idx = int(math.floor(pos))
            if idx >= last:
                raw.append(src[last])
            else:
                frac = pos - float(idx)
                raw.append(lerp_color(src[idx], src[idx + 1], frac))

    # Clamp darkest stop to at least MIN_INK_RGB and prevent any #000000 stop.
    lumas = [0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2] for c in raw]
    darkest_idx = min(range(len(raw)), key=lambda i: lumas[i])
    out: List[ColorRGB] = []
    for i, c in enumerate(raw):
        out.append(clamp_ink(c, force_ink=(i == darkest_idx)))
    return tuple(out)


def sample_ramp(ramp: Sequence[ColorRGB], t: float) -> ColorRGB:
    """Quantize continuous value t in [0, 1] to a crisp discrete stop in ramp."""
    if not ramp:
        return MIN_INK_RGB
    u = max(0.0, min(1.0, float(t)))
    idx = int(round(u * float(len(ramp) - 1)))
    idx = max(0, min(len(ramp) - 1, idx))
    return ramp[idx]


PALETTES: Dict[str, Tuple[ColorRGB, ...]] = {
    "fire": fit_ramp(
        ("#180e1c", "#5e1726", "#b82e24", "#ec6a24", "#ffb538", "#fff0a8"), 6
    ),
    "ice": fit_ramp(
        ("#121628", "#1f3a68", "#3478b8", "#6bc0ec", "#b8ecff", "#f2fbff"), 6
    ),
    "lightning": fit_ramp(
        ("#151428", "#2d3478", "#4d6de0", "#82c0ff", "#d4f2ff", "#ffffff"), 6
    ),
    "arcane": fit_ramp(
        ("#1a1026", "#4b1f6e", "#8738b8", "#c864f0", "#f0b4ff", "#fff0ff"), 6
    ),
    "poison": fit_ramp(
        ("#121b18", "#234a2e", "#3d8c3a", "#78cc3c", "#c8f268", "#f2ffba"), 6
    ),
    "holy": fit_ramp(
        ("#22191c", "#6c4824", "#b8842c", "#f2c44c", "#ffea98", "#fffce0"), 6
    ),
    "shadow": fit_ramp(
        ("#14101e", "#2d1b44", "#553278", "#8858b2", "#bd92de", "#e8d6fa"), 6
    ),
    "blood": fit_ramp(
        ("#1c0e16", "#581224", "#9e1c30", "#dc3842", "#ff786e", "#ffd4c8"), 6
    ),
    "steel": fit_ramp(
        ("#161822", "#3a4052", "#687288", "#9ea9be", "#d0dae8", "#f4f8ff"), 6
    ),
    "earth": fit_ramp(
        ("#1c1514", "#4a3328", "#7c563c", "#b08256", "#d8b482", "#f4e0b8"), 6
    ),
    "smoke": fit_ramp(
        ("#1a1824", "#363344", "#58556a", "#828096", "#b2b0c2", "#dcdce6"), 6
    ),
    "dust": fit_ramp(
        ("#241e1c", "#4e4138", "#7c6958", "#ab9680", "#d2c0a8", "#ece0cc"), 6
    ),
}


def _resolve_callable_arity(fn: Any) -> int:
    """Return 0 for constant values, 1 for fn(d), 2 for fn(x, y), 3 for fn(dx, dy, d)."""
    if not callable(fn):
        return 0
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return 1
    if any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in sig.parameters.values()):
        return 1
    required = [
        p
        for p in sig.parameters.values()
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        and p.default is inspect.Parameter.empty
    ]
    return max(1, min(3, len(required)))


class PixelFXFrame:
    """Dual-buffer pixel frame holding crisp/blended RGBA color and additive HDR light."""

    def __init__(self, w: int, h: int, ox: int = 0, oy: int = 0) -> None:
        if w <= 0 or h <= 0:
            raise ValueError(f"Frame dimensions must be positive, got ({w}, {h})")
        self.w: int = int(w)
        self.h: int = int(h)
        self.ox: int = int(ox)
        self.oy: int = int(oy)
        self.color_rgba: np.ndarray = np.zeros((self.h, self.w, 4), dtype=np.uint8)
        self.light_rgb: np.ndarray = np.zeros((self.h, self.w, 3), dtype=np.float32)

    def clear(self) -> None:
        self.color_rgba.fill(0)
        self.light_rgb.fill(0.0)

    def copy(self) -> "PixelFXFrame":
        clone = PixelFXFrame(self.w, self.h, ox=self.ox, oy=self.oy)
        clone.color_rgba[:] = self.color_rgba
        clone.light_rgb[:] = self.light_rgb
        return clone

    def composite_rgba(
        self,
        bg: Optional[ColorLike] = None,
        light_k: float = 1.0,
    ) -> np.ndarray:
        """Composite premultiplied RGBA + additive light into crisp uint8 RGBA without dark fringes."""
        c = self.color_rgba.astype(np.float32)
        pa = c[:, :, 3] / 255.0
        lr = np.maximum(0.0, self.light_rgb[:, :, 0] * float(light_k))
        lg = np.maximum(0.0, self.light_rgb[:, :, 1] * float(light_k))
        lb = np.maximum(0.0, self.light_rgb[:, :, 2] * float(light_k))

        pr = c[:, :, 0] * pa + lr
        pg = c[:, :, 1] * pa + lg
        pb = c[:, :, 2] * pa + lb

        out = np.zeros((self.h, self.w, 4), dtype=np.uint8)
        if bg is not None:
            br, bg_g, bb = clamp_ink(bg)
            inv_pa = 1.0 - pa
            out[:, :, 0] = np.clip(np.rint(br * inv_pa + pr), 0.0, 255.0).astype(np.uint8)
            out[:, :, 1] = np.clip(np.rint(bg_g * inv_pa + pg), 0.0, 255.0).astype(np.uint8)
            out[:, :, 2] = np.clip(np.rint(bb * inv_pa + pb), 0.0, 255.0).astype(np.uint8)
            out[:, :, 3] = 255
        else:
            light_a = np.maximum(np.maximum(lr, lg), lb) / 255.0
            na = np.minimum(1.0, np.maximum(pa, light_a))
            visible = na > (0.5 / 255.0)
            safe_na = np.where(visible, na, 1.0)

            out_r = np.where(visible, np.minimum(255.0, pr / safe_na), 0.0)
            out_g = np.where(visible, np.minimum(255.0, pg / safe_na), 0.0)
            out_b = np.where(visible, np.minimum(255.0, pb / safe_na), 0.0)
            out_a = np.where(visible, np.clip(np.rint(na * 255.0), 1.0, 255.0), 0.0)

            out[:, :, 0] = np.clip(np.rint(out_r), 0.0, 255.0).astype(np.uint8)
            out[:, :, 1] = np.clip(np.rint(out_g), 0.0, 255.0).astype(np.uint8)
            out[:, :, 2] = np.clip(np.rint(out_b), 0.0, 255.0).astype(np.uint8)
            out[:, :, 3] = out_a.astype(np.uint8)

        # Guarantee zero visible #000000 pixels across the composited image.
        pure_black = (
            (out[:, :, 3] > 0)
            & (out[:, :, 0] == 0)
            & (out[:, :, 1] == 0)
            & (out[:, :, 2] == 0)
        )
        if np.any(pure_black):
            out[pure_black, 0] = MIN_INK_RGB[0]
            out[pure_black, 1] = MIN_INK_RGB[1]
            out[pure_black, 2] = MIN_INK_RGB[2]
        return out

    def to_pil(
        self,
        bg: Optional[ColorLike] = None,
        light_k: float = 1.0,
    ) -> Image.Image:
        return Image.fromarray(self.composite_rgba(bg=bg, light_k=light_k), mode="RGBA")

    def save_png(
        self,
        path: Union[str, Path],
        bg: Optional[ColorLike] = None,
        light_k: float = 1.0,
    ) -> Path:
        out_path = Path(path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        self.to_pil(bg=bg, light_k=light_k).save(out_path, format="PNG")
        return out_path


class PixelFXPainter:
    """Pixel-art VFX drawing primitives and parametric shaders operating on PixelFXFrame."""

    def __init__(self, frame: PixelFXFrame) -> None:
        self.frame: PixelFXFrame = frame

    def _to_screen(self, x: float, y: float) -> Tuple[int, int]:
        return (
            int(math.floor(float(x) + 0.5)) + self.frame.ox,
            int(math.floor(float(y) + 0.5)) + self.frame.oy,
        )

    def put(self, sx: int, sy: int, col: ColorLike, a: float = 1.0) -> None:
        """Write a crisp opaque pixel at screen (sx, sy), applying 4x4 Bayer dither for a < 1."""
        ix = int(sx)
        iy = int(sy)
        if ix < 0 or ix >= self.frame.w or iy < 0 or iy >= self.frame.h:
            return
        af = float(a)
        if af <= 0.0:
            return
        if af < 1.0 and af <= BAYER_4X4[iy & 3][ix & 3]:
            return
        r, g, b = clamp_ink(col)
        buf = self.frame.color_rgba
        buf[iy, ix, 0] = r
        buf[iy, ix, 1] = g
        buf[iy, ix, 2] = b
        buf[iy, ix, 3] = 255

    def px(self, x: float, y: float, col: ColorLike, a: float = 1.0) -> None:
        """Write a crisp Bayer-dithered pixel at world coordinates (x, y)."""
        sx, sy = self._to_screen(x, y)
        self.put(sx, sy, col, a)

    def blend(self, x: float, y: float, col: ColorLike, a: float) -> None:
        """Porter-Duff source-over translucent pixel blend for soft smoke, vapour, and dust."""
        sx, sy = self._to_screen(x, y)
        if sx < 0 or sx >= self.frame.w or sy < 0 or sy >= self.frame.h:
            return
        sa = max(0.0, min(1.0, float(a)))
        if sa <= 1e-4:
            return
        sr, sg, sb = clamp_ink(col)
        buf = self.frame.color_rgba
        dr = float(buf[sy, sx, 0])
        dg = float(buf[sy, sx, 1])
        db = float(buf[sy, sx, 2])
        da = float(buf[sy, sx, 3]) / 255.0

        out_a = sa + da * (1.0 - sa)
        if out_a <= 1e-5:
            return
        inv = 1.0 / out_a
        or_ = (sr * sa + dr * da * (1.0 - sa)) * inv
        og_ = (sg * sa + dg * da * (1.0 - sa)) * inv
        ob_ = (sb * sa + db * da * (1.0 - sa)) * inv
        buf[sy, sx, 0] = max(0, min(255, int(round(or_))))
        buf[sy, sx, 1] = max(0, min(255, int(round(og_))))
        buf[sy, sx, 2] = max(0, min(255, int(round(ob_))))
        buf[sy, sx, 3] = max(1, min(255, int(round(out_a * 255.0))))

    def disc(
        self,
        cx: float,
        cy: float,
        r: float,
        col_fn: Union[ColorLike, Callable[..., ColorLike]],
        a_fn: Union[float, Callable[..., float]],
    ) -> None:
        """Render a soft translucent radial disc using blend() for smoke/vapour/dust volumes."""
        rf = float(r)
        if rf <= 0.0:
            return
        col_arity = _resolve_callable_arity(col_fn)
        a_arity = _resolve_callable_arity(a_fn)
        const_col = clamp_ink(col_fn) if col_arity == 0 else None
        const_a = float(a_fn) if a_arity == 0 else 0.0

        x0 = int(math.floor(cx - rf))
        x1 = int(math.ceil(cx + rf))
        y0 = int(math.floor(cy - rf))
        y1 = int(math.ceil(cy + rf))
        inv_r = 1.0 / rf

        for py in range(y0, y1 + 1):
            dy = float(py) - cy
            for px_ in range(x0, x1 + 1):
                dx = float(px_) - cx
                dist = math.hypot(dx, dy)
                if dist > rf:
                    continue
                d = dist * inv_r
                if a_arity == 0:
                    alpha = const_a
                elif a_arity == 1:
                    alpha = float(a_fn(d))
                elif a_arity == 2:
                    alpha = float(a_fn(dx * inv_r, dy * inv_r))
                else:
                    alpha = float(a_fn(dx * inv_r, dy * inv_r, d))
                if alpha <= 1e-4:
                    continue
                if col_arity == 0:
                    col = const_col
                elif col_arity == 1:
                    col = col_fn(d)
                elif col_arity == 2:
                    col = col_fn(dx * inv_r, dy * inv_r)
                else:
                    col = col_fn(dx * inv_r, dy * inv_r, d)
                self.blend(px_, py, col, alpha)

    def add_light(self, x: float, y: float, col: ColorLike, k: float = 1.0) -> None:
        """Accumulate additive RGB light at world coordinates (x, y)."""
        kf = float(k)
        if kf <= 0.0:
            return
        sx, sy = self._to_screen(x, y)
        if sx < 0 or sx >= self.frame.w or sy < 0 or sy >= self.frame.h:
            return
        r, g, b = parse_color(col)
        lb = self.frame.light_rgb
        lb[sy, sx, 0] += float(r) * kf
        lb[sy, sx, 1] += float(g) * kf
        lb[sy, sx, 2] += float(b) * kf

    def glow(
        self,
        cx: float,
        cy: float,
        r: float,
        col: ColorLike,
        k: float = 1.0,
    ) -> None:
        """Add smooth radial quadratic-falloff light to the additive light buffer."""
        rf = float(r)
        kf = float(k)
        if rf <= 0.0 or kf <= 0.0:
            return
        scx = float(cx) + float(self.frame.ox)
        scy = float(cy) + float(self.frame.oy)
        x0 = max(0, int(math.floor(scx - rf)))
        x1 = min(self.frame.w - 1, int(math.ceil(scx + rf)))
        y0 = max(0, int(math.floor(scy - rf)))
        y1 = min(self.frame.h - 1, int(math.ceil(scy + rf)))
        if x1 < x0 or y1 < y0:
            return

        xs = np.arange(x0, x1 + 1, dtype=np.float32) - np.float32(scx)
        ys = np.arange(y0, y1 + 1, dtype=np.float32) - np.float32(scy)
        dist = np.hypot(xs[None, :], ys[:, None])
        falloff = np.maximum(0.0, 1.0 - dist / np.float32(rf))
        weight = (falloff * falloff) * np.float32(kf)
        cr, cg, cb = parse_color(col)
        region = self.frame.light_rgb[y0 : y1 + 1, x0 : x1 + 1]
        region[:, :, 0] += weight * np.float32(cr)
        region[:, :, 1] += weight * np.float32(cg)
        region[:, :, 2] += weight * np.float32(cb)

    def glow_line(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        r: float,
        col: ColorLike,
        k: float = 1.0,
    ) -> None:
        """Add capsule-shaped additive glow along segment (x0, y0) -> (x1, y1)."""
        rf = float(r)
        kf = float(k)
        if rf <= 0.0 or kf <= 0.0:
            return
        sx0 = float(x0) + float(self.frame.ox)
        sy0 = float(y0) + float(self.frame.oy)
        sx1 = float(x1) + float(self.frame.ox)
        sy1 = float(y1) + float(self.frame.oy)

        bx0 = max(0, int(math.floor(min(sx0, sx1) - rf)))
        bx1 = min(self.frame.w - 1, int(math.ceil(max(sx0, sx1) + rf)))
        by0 = max(0, int(math.floor(min(sy0, sy1) - rf)))
        by1 = min(self.frame.h - 1, int(math.ceil(max(sy0, sy1) + rf)))
        if bx1 < bx0 or by1 < by0:
            return

        gx = np.arange(bx0, bx1 + 1, dtype=np.float32)[None, :]
        gy = np.arange(by0, by1 + 1, dtype=np.float32)[:, None]
        vx = np.float32(sx1 - sx0)
        vy = np.float32(sy1 - sy0)
        seg_len2 = float(vx * vx + vy * vy)
        if seg_len2 <= 1e-6:
            dist = np.hypot(gx - np.float32(sx0), gy - np.float32(sy0))
        else:
            t = ((gx - np.float32(sx0)) * vx + (gy - np.float32(sy0)) * vy) / np.float32(seg_len2)
            t = np.clip(t, 0.0, 1.0)
            px_ = np.float32(sx0) + t * vx
            py_ = np.float32(sy0) + t * vy
            dist = np.hypot(gx - px_, gy - py_)

        falloff = np.maximum(0.0, 1.0 - dist / np.float32(rf))
        weight = (falloff * falloff) * np.float32(kf)
        cr, cg, cb = parse_color(col)
        region = self.frame.light_rgb[by0 : by1 + 1, bx0 : bx1 + 1]
        region[:, :, 0] += weight * np.float32(cr)
        region[:, :, 1] += weight * np.float32(cg)
        region[:, :, 2] += weight * np.float32(cb)

    def glow_ring(
        self,
        cx: float,
        cy: float,
        r: float,
        spread: float,
        col: ColorLike,
        k: float = 1.0,
        sy: float = 1.0,
    ) -> None:
        """Add elliptical ring additive glow around (cx, cy)."""
        rf = float(r)
        sf = float(spread)
        kf = float(k)
        syf = max(0.05, float(sy))
        if rf <= 0.0 or sf <= 0.0 or kf <= 0.0:
            return
        scx = float(cx) + float(self.frame.ox)
        scy = float(cy) + float(self.frame.oy)
        rx_pad = rf + sf
        ry_pad = rf * syf + sf
        bx0 = max(0, int(math.floor(scx - rx_pad)))
        bx1 = min(self.frame.w - 1, int(math.ceil(scx + rx_pad)))
        by0 = max(0, int(math.floor(scy - ry_pad)))
        by1 = min(self.frame.h - 1, int(math.ceil(scy + ry_pad)))
        if bx1 < bx0 or by1 < by0:
            return

        gx = np.arange(bx0, bx1 + 1, dtype=np.float32)[None, :] - np.float32(scx)
        gy = (np.arange(by0, by1 + 1, dtype=np.float32)[:, None] - np.float32(scy)) / np.float32(syf)
        dist_to_ring = np.abs(np.hypot(gx, gy) - np.float32(rf))
        falloff = np.maximum(0.0, 1.0 - dist_to_ring / np.float32(sf))
        weight = (falloff * falloff) * np.float32(kf)
        cr, cg, cb = parse_color(col)
        region = self.frame.light_rgb[by0 : by1 + 1, bx0 : bx1 + 1]
        region[:, :, 0] += weight * np.float32(cr)
        region[:, :, 1] += weight * np.float32(cg)
        region[:, :, 2] += weight * np.float32(cb)

    def dot(self, x: float, y: float, r: float, col: ColorLike, a: float = 1.0) -> None:
        """Draw a crisp filled pixel disc using Bayer-dithered put()."""
        rf = float(r)
        if rf <= 0.5:
            self.px(x, y, col, a)
            return
        x0 = int(math.floor(x - rf))
        x1 = int(math.ceil(x + rf))
        y0 = int(math.floor(y - rf))
        y1 = int(math.ceil(y + rf))
        r2 = rf * rf
        for py in range(y0, y1 + 1):
            dy = float(py) - y
            for px_ in range(x0, x1 + 1):
                dx = float(px_) - x
                if dx * dx + dy * dy <= r2:
                    self.px(px_, py, col, a)

    def line(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        col: ColorLike,
        a: float = 1.0,
        thickness: float = 1.0,
    ) -> None:
        """Draw a crisp pixel line using Bresenham steps (or thick brush if thickness > 1)."""
        ix0, iy0 = self._to_screen(x0, y0)
        ix1, iy1 = self._to_screen(x1, y1)
        if thickness > 1.25:
            rad = thickness * 0.5
            steps = max(1, int(math.ceil(math.hypot(x1 - x0, y1 - y0))))
            for i in range(steps + 1):
                t = float(i) / float(steps)
                self.dot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, rad, col, a)
            return

        dx = abs(ix1 - ix0)
        dy = -abs(iy1 - iy0)
        sx = 1 if ix0 < ix1 else -1
        sy = 1 if iy0 < iy1 else -1
        err = dx + dy
        cx, cy = ix0, iy0
        while True:
            self.put(cx, cy, col, a)
            if cx == ix1 and cy == iy1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                cx += sx
            if e2 <= dx:
                err += dx
                cy += sy

    def polyline(
        self,
        pts: Sequence[Tuple[float, float]],
        col: ColorLike,
        a: float = 1.0,
        thickness: float = 1.0,
        closed: bool = False,
    ) -> None:
        if len(pts) < 2:
            if len(pts) == 1:
                self.dot(pts[0][0], pts[0][1], max(0.5, thickness * 0.5), col, a)
            return
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], col, a, thickness)
        if closed and len(pts) > 2:
            self.line(pts[-1][0], pts[-1][1], pts[0][0], pts[0][1], col, a, thickness)

    def beam(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        width: float,
        ramp: Sequence[ColorRGB],
        a: float = 1.0,
        hot: bool = True,
        glow_k: float = 0.7,
    ) -> None:
        """Render a high-energy layered pixel beam with hot core, ramp edges, and capsule glow."""
        wf = max(1.0, float(width))
        half = wf * 0.5
        dx = x1 - x0
        dy = y1 - y0
        seg_len2 = dx * dx + dy * dy
        bx0 = int(math.floor(min(x0, x1) - half - 1.0))
        bx1 = int(math.ceil(max(x0, x1) + half + 1.0))
        by0 = int(math.floor(min(y0, y1) - half - 1.0))
        by1 = int(math.ceil(max(y0, y1) + half + 1.0))

        for py in range(by0, by1 + 1):
            for px_ in range(bx0, bx1 + 1):
                if seg_len2 <= 1e-6:
                    dist = math.hypot(px_ - x0, py - y0)
                else:
                    t = ((px_ - x0) * dx + (py - y0) * dy) / seg_len2
                    t = max(0.0, min(1.0, t))
                    dist = math.hypot(px_ - (x0 + t * dx), py - (y0 + t * dy))
                if dist > half:
                    continue
                q = dist / half
                if hot and q < 0.30:
                    col: ColorRGB = (255, 255, 255)
                else:
                    col = sample_ramp(ramp, 1.0 - q * 0.85)
                edge_a = a * (1.0 if q < 0.72 else max(0.0, (1.0 - q) / 0.28))
                self.px(px_, py, col, edge_a)

        if glow_k > 0.0 and ramp:
            glow_col = sample_ramp(ramp, 0.75)
            self.glow_line(x0, y0, x1, y1, half * 2.2 + 2.0, glow_col, glow_k * a)

    def circle(
        self,
        cx: float,
        cy: float,
        r: float,
        col: ColorLike,
        a: float = 1.0,
        fill: bool = True,
    ) -> None:
        if fill:
            self.dot(cx, cy, r, col, a)
            return
        self.ring(cx, cy, r, 1.1, col, a=a, sy=1.0)

    def ring(
        self,
        cx: float,
        cy: float,
        r: float,
        thickness: float,
        col: ColorLike,
        a: float = 1.0,
        sy: float = 1.0,
    ) -> None:
        rf = float(r)
        th = max(0.75, float(thickness))
        syf = max(0.05, float(sy))
        if rf <= 0.0:
            return
        half = th * 0.5
        rx_out = rf + half
        ry_out = rx_out * syf
        x0 = int(math.floor(cx - rx_out - 1.0))
        x1 = int(math.ceil(cx + rx_out + 1.0))
        y0 = int(math.floor(cy - ry_out - 1.0))
        y1 = int(math.ceil(cy + ry_out + 1.0))
        for py in range(y0, y1 + 1):
            dy = (float(py) - cy) / syf
            for px_ in range(x0, x1 + 1):
                dx = float(px_) - cx
                dist = abs(math.hypot(dx, dy) - rf)
                if dist <= half:
                    self.px(px_, py, col, a)

    def shade(
        self,
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        fn: Callable[[int, int], Any],
    ) -> None:
        """Evaluate custom per-pixel shader fn(x, y) over world rectangle [x0..x1] x [y0..y1]."""
        ix0, ix1 = (int(x0), int(x1)) if x0 <= x1 else (int(x1), int(x0))
        iy0, iy1 = (int(y0), int(y1)) if y0 <= y1 else (int(y1), int(y0))
        for py in range(iy0, iy1 + 1):
            for px_ in range(ix0, ix1 + 1):
                res = fn(px_, py)
                if res is None:
                    continue
                if isinstance(res, tuple) and len(res) == 3 and isinstance(res[0], (int, float)):
                    self.px(px_, py, res, 1.0)
                elif isinstance(res, tuple) and len(res) == 2:
                    col, alpha = res
                    self.px(px_, py, col, float(alpha))
                elif isinstance(res, tuple) and len(res) == 3:
                    col, alpha, mode = res
                    if mode == "blend":
                        self.blend(px_, py, col, float(alpha))
                    else:
                        self.px(px_, py, col, float(alpha))
                else:
                    self.px(px_, py, res, 1.0)

    def crescent_slash(
        self,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        a0: float,
        a1: float,
        width: float,
        ramp: Sequence[ColorRGB],
        tilt: float = 0.0,
        age: float = 0.0,
        alpha: float = 1.0,
        hot_rim: bool = True,
        glow_k: float = 0.65,
    ) -> None:
        """Parametric crescent sword slash with tilted ellipse ribbon width W*sin(pi*v^2.2)^0.6.

        Young outer rim (q < 0.22) burns white-hot and cools inward and toward the tail,
        with Bayer-dithered tail fade and arc glow.
        """
        rxf = max(1.0, float(rx))
        ryf = max(1.0, float(ry))
        wf = max(1.0, float(width))
        span = float(a1) - float(a0)
        if abs(span) < 1e-4 or alpha <= 0.0:
            return

        sgn = 1.0 if span > 0.0 else -1.0
        abs_span = abs(span)
        age_c = max(0.0, min(1.0, float(age)))
        cos_t = math.cos(-tilt)
        sin_t = math.sin(-tilt)
        bound = max(rxf, ryf) + wf + 2.0

        x0 = int(math.floor(cx - bound))
        x1 = int(math.ceil(cx + bound))
        y0 = int(math.floor(cy - bound))
        y1 = int(math.ceil(cy + bound))
        two_pi = 2.0 * math.pi

        for py in range(y0, y1 + 1):
            dy = float(py) - cy
            for px_ in range(x0, x1 + 1):
                dx = float(px_) - cx
                ex = dx * cos_t - dy * sin_t
                ey = dx * sin_t + dy * cos_t
                nx = ex / rxf
                ny = ey / ryf
                rn = math.hypot(nx, ny)
                if rn > 1.03 or rn < 0.05:
                    continue

                ang = math.atan2(ny, nx)
                delta = ((ang - a0) * sgn) % two_pi
                if delta > abs_span:
                    continue
                v = delta / abs_span
                if v <= 1e-4 or v >= 0.9999:
                    continue

                s_term = math.sin(math.pi * (v ** 2.2))
                if s_term <= 0.0:
                    continue
                w_v = wf * (s_term ** 0.6)
                if w_v < 0.45:
                    continue

                # Pixel-space radial radius at this angle on the outer ellipse.
                r_arc = math.hypot(rxf * math.cos(ang), ryf * math.sin(ang))
                dist_in = (1.0 - rn) * r_arc
                if dist_in < -0.35 or dist_in > w_v:
                    continue

                q = max(0.0, min(1.0, dist_in / w_v))
                if hot_rim and q < 0.22 and age_c < 0.65 and v > 0.28:
                    col: ColorRGB = (255, 255, 255)
                else:
                    heat = (1.0 - 0.72 * q) * (0.28 + 0.72 * v) * (1.0 - 0.55 * age_c)
                    col = sample_ramp(ramp, heat)

                tail_fade = min(1.0, v * 2.6)
                inner_fade = 1.0 if q < 0.68 else max(0.0, 1.0 - ((q - 0.68) / 0.32) * 0.7)
                px_alpha = alpha * tail_fade * inner_fade * (1.0 - 0.85 * age_c)
                self.px(px_, py, col, px_alpha)

        if glow_k > 0.0 and ramp:
            cos_f = math.cos(tilt)
            sin_f = math.sin(tilt)
            glow_col = sample_ramp(ramp, 0.72)
            samples = max(6, int(abs_span * 8.0))
            for i in range(1, samples):
                v = float(i) / float(samples)
                s_term = math.sin(math.pi * (v ** 2.2))
                if s_term <= 0.0:
                    continue
                prof = s_term ** 0.6
                ang = a0 + span * v
                r_arc = math.hypot(rxf * math.cos(ang), ryf * math.sin(ang))
                mid_scale = max(0.2, 1.0 - (0.35 * wf * prof) / max(1.0, r_arc))
                lx = rxf * math.cos(ang) * mid_scale
                ly = ryf * math.sin(ang) * mid_scale
                gx = cx + lx * cos_f - ly * sin_f
                gy = cy + lx * sin_f + ly * cos_f
                self.glow(
                    gx,
                    gy,
                    max(2.5, wf * prof * 1.15),
                    glow_col,
                    glow_k * prof * alpha * (1.0 - 0.75 * age_c) * 0.42,
                )

    def band(
        self,
        cx: float,
        cy: float,
        r: float,
        sy: float,
        th: float,
        alpha: float,
        ramp: Sequence[ColorRGB],
        keep_fn: Optional[Union[str, Callable[[float], bool]]] = None,
        hot: bool = True,
        glow_k: float = 0.35,
    ) -> None:
        """Draw a perspective-tilted energy band supporting depth split (sin(ang) < 0 back vs >= 0 front)."""
        rf = float(r)
        syf = max(0.05, float(sy))
        thf = max(1.0, float(th))
        af = max(0.0, min(1.0, float(alpha)))
        if rf <= 0.0 or af <= 0.0:
            return

        if keep_fn == "back":
            pred: Optional[Callable[[float], bool]] = lambda a: math.sin(a) < 0.0
        elif keep_fn == "front":
            pred = lambda a: math.sin(a) >= 0.0
        else:
            pred = keep_fn  # type: ignore[assignment]

        half = thf * 0.5
        rx_out = rf + half
        ry_out = rx_out * syf
        x0 = int(math.floor(cx - rx_out - 1.0))
        x1 = int(math.ceil(cx + rx_out + 1.0))
        y0 = int(math.floor(cy - ry_out - 1.0))
        y1 = int(math.ceil(cy + ry_out + 1.0))

        for py in range(y0, y1 + 1):
            dy = (float(py) - cy) / syf
            for px_ in range(x0, x1 + 1):
                dx = float(px_) - cx
                rad = math.hypot(dx, dy)
                dist = abs(rad - rf)
                if dist > half:
                    continue
                ang = math.atan2(dy, dx)
                if pred is not None and not pred(ang):
                    continue
                q = dist / half
                if hot and q < 0.25:
                    col: ColorRGB = (255, 255, 255)
                else:
                    # Front half reads slightly brighter than back half for 3D depth.
                    depth_boost = 0.12 if math.sin(ang) >= 0.0 else -0.08
                    col = sample_ramp(ramp, (1.0 - q * 0.85) + depth_boost)
                edge_a = af * (1.0 if q < 0.7 else max(0.0, (1.0 - q) / 0.3))
                self.px(px_, py, col, edge_a)

        if glow_k > 0.0 and ramp:
            glow_col = sample_ramp(ramp, 0.72)
            samples = 16
            for i in range(samples):
                ang = (float(i) / float(samples)) * 2.0 * math.pi - math.pi
                if pred is not None and not pred(ang):
                    continue
                gx = cx + rf * math.cos(ang)
                gy = cy + rf * syf * math.sin(ang)
                self.glow(gx, gy, max(2.5, thf * 1.4), glow_col, glow_k * af * 0.35)

    def crystal(
        self,
        x: float,
        base: float,
        h: float,
        w: float,
        lean: float,
        ramp: Sequence[ColorRGB],
        alpha: float = 1.0,
        white: bool = True,
        glint: float = 0.0,
        glow_k: float = 0.35,
    ) -> None:
        """Render a faceted pixel crystal spike with ink rim, bright left face, lit ridge, dark right face, and sweeping glint."""
        hf = max(2.0, float(h))
        wf = max(2.0, float(w))
        af = max(0.0, min(1.0, float(alpha)))
        if af <= 0.0:
            return

        half_w = wf * 0.5
        tip_x = x + float(lean)
        tip_y = base - hf

        x0 = int(math.floor(min(x - half_w, tip_x) - 2.0))
        x1 = int(math.ceil(max(x + half_w, tip_x) + 2.0))
        y0 = int(math.floor(tip_y - 1.0))
        y1 = int(math.ceil(base + 1.0))

        ink_col = ramp[0]
        bright_left = sample_ramp(ramp, 0.78)
        mid_left = sample_ramp(ramp, 0.62)
        dark_right = sample_ramp(ramp, 0.32)
        deep_right = sample_ramp(ramp, 0.18)
        ridge_col: ColorRGB = (255, 255, 255) if white else sample_ramp(ramp, 1.0)

        for py in range(y0, y1 + 1):
            if py < tip_y or py > base:
                continue
            # u = 0 at base, 1 at apex
            u = (base - float(py)) / hf
            # Slight faceted taper widest near u = 0.18 then narrowing to tip
            profile = (1.0 - u) * (1.0 + 0.16 * math.sin(math.pi * min(1.0, u * 1.4)))
            cx_row = x + float(lean) * u
            row_half = half_w * profile
            left_edge = cx_row - row_half
            right_edge = cx_row + row_half
            ridge_x = cx_row - row_half * 0.14 * (1.0 - u)

            for px_ in range(x0, x1 + 1):
                fx = float(px_)
                if fx < left_edge - 0.5 or fx > right_edge + 0.5:
                    continue

                # 1px outer silhouette rim in darkest ink
                is_rim = (
                    (fx - left_edge) < 0.85
                    or (right_edge - fx) < 0.85
                    or (float(py) - tip_y) < 0.85
                    or (base - float(py)) < 0.85
                )
                if is_rim:
                    col = ink_col
                elif abs(fx - ridge_x) <= 0.65:
                    col = ridge_col
                elif fx < ridge_x:
                    col = bright_left if u > 0.35 else mid_left
                else:
                    col = dark_right if u > 0.40 else deep_right

                # Sweeping diagonal specular glint
                if glint > 0.0 and not is_rim:
                    x_norm = (fx - left_edge) / max(1.0, right_edge - left_edge)
                    diag = u * 0.8 + x_norm * 0.25
                    if abs(diag - glint) < 0.085:
                        col = (255, 255, 255)
                        self.add_light(px_, py, sample_ramp(ramp, 0.9), 0.7 * af)

                self.px(px_, py, col, af)

        if glow_k > 0.0 and ramp:
            self.glow(
                x + float(lean) * 0.55,
                base - hf * 0.55,
                max(3.0, max(wf, hf * 0.55)),
                sample_ramp(ramp, 0.75),
                glow_k * af,
            )

    def bolt(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        rng: SeededRng,
        ramp: Sequence[ColorRGB],
        displace: float = 10.0,
        subdiv: int = 4,
        width: float = 1.5,
        alpha: float = 1.0,
        hot: bool = True,
        glow_k: float = 0.75,
    ) -> List[Tuple[float, float]]:
        """Draw midpoint-displacement lightning bolt and return its polyline vertices."""
        pts: List[Tuple[float, float]] = [(float(x0), float(y0)), (float(x1), float(y1))]
        disp = float(displace)
        steps = max(1, min(6, int(subdiv)))

        for _ in range(steps):
            nxt: List[Tuple[float, float]] = [pts[0]]
            for i in range(len(pts) - 1):
                ax, ay = pts[i]
                bx, by = pts[i + 1]
                mx = 0.5 * (ax + bx)
                my = 0.5 * (ay + by)
                vx = bx - ax
                vy = by - ay
                seg_len = math.hypot(vx, vy)
                if seg_len > 1e-4:
                    nx = -vy / seg_len
                    ny = vx / seg_len
                    off = rng.signed() * disp
                    mx += nx * off
                    my += ny * off
                nxt.append((mx, my))
                nxt.append((bx, by))
            pts = nxt
            disp *= 0.54

        outer_col = sample_ramp(ramp, 0.58)
        mid_col = sample_ramp(ramp, 0.82)
        core_col: ColorRGB = (255, 255, 255) if hot else sample_ramp(ramp, 1.0)
        glow_col = sample_ramp(ramp, 0.75)

        if width >= 1.5:
            self.polyline(pts, outer_col, a=alpha * 0.78, thickness=width + 1.2)
        self.polyline(pts, mid_col, a=alpha * 0.92, thickness=max(1.0, width))
        self.polyline(pts, core_col, a=alpha, thickness=1.0)

        if glow_k > 0.0:
            for i in range(len(pts) - 1):
                self.glow_line(
                    pts[i][0],
                    pts[i][1],
                    pts[i + 1][0],
                    pts[i + 1][1],
                    max(3.0, width * 2.4),
                    glow_col,
                    glow_k * alpha * 0.55,
                )
        return pts

    def forks(
        self,
        pts: Sequence[Tuple[float, float]],
        rng: SeededRng,
        ramp: Sequence[ColorRGB],
        count: int = 2,
        length_scale: float = 0.45,
        alpha: float = 0.85,
        glow_k: float = 0.45,
    ) -> List[List[Tuple[float, float]]]:
        """Spawn secondary lightning forks branching off interior vertices of a bolt."""
        branches: List[List[Tuple[float, float]]] = []
        if len(pts) < 4 or count <= 0:
            return branches
        total_len = math.hypot(pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1])
        for _ in range(int(count)):
            idx = rng.randint(1, len(pts) - 3)
            px_, py = pts[idx]
            nx, ny = pts[idx + 1]
            base_ang = math.atan2(ny - py, nx - px_)
            side = -1.0 if rng.chance(0.5) else 1.0
            branch_ang = base_ang + side * rng.uniform(0.42, 1.05)
            blen = max(4.0, total_len * float(length_scale) * rng.uniform(0.65, 1.15))
            tx = px_ + math.cos(branch_ang) * blen
            ty = py + math.sin(branch_ang) * blen
            bpts = self.bolt(
                px_,
                py,
                tx,
                ty,
                rng,
                ramp,
                displace=max(2.0, blen * 0.22),
                subdiv=3,
                width=1.0,
                alpha=alpha,
                hot=False,
                glow_k=glow_k,
            )
            branches.append(bpts)
        return branches

    def sparkle(
        self,
        cx: float,
        cy: float,
        r: float,
        col: ColorLike,
        core_col: ColorLike = (255, 255, 255),
        alpha: float = 1.0,
        diag: float = 0.35,
        glow_k: float = 0.5,
    ) -> None:
        """Draw a crisp 4-ray pixel star glint with optional short diagonals and glow."""
        rf = max(1.0, float(r))
        af = max(0.0, min(1.0, float(alpha)))
        if af <= 0.0:
            return
        ir = int(math.ceil(rf))
        for d in range(1, ir + 1):
            frac = float(d) / rf
            ray_a = af * max(0.15, 1.0 - frac * 0.72)
            c = core_col if frac < 0.35 else col
            self.px(cx + d, cy, c, ray_a)
            self.px(cx - d, cy, c, ray_a)
            self.px(cx, cy + d, c, ray_a)
            self.px(cx, cy - d, c, ray_a)

        dr = int(math.floor(rf * float(diag)))
        for d in range(1, dr + 1):
            ray_a = af * 0.75
            self.px(cx + d, cy + d, col, ray_a)
            self.px(cx - d, cy + d, col, ray_a)
            self.px(cx + d, cy - d, col, ray_a)
            self.px(cx - d, cy - d, col, ray_a)

        self.px(cx, cy, core_col, af)
        if glow_k > 0.0:
            self.glow(cx, cy, rf * 1.35 + 1.5, col, glow_k * af)

    def flare(
        self,
        cx: float,
        cy: float,
        r: float,
        ramp: Sequence[ColorRGB],
        alpha: float = 1.0,
        rot: float = 0.0,
        glow_k: float = 0.85,
    ) -> None:
        """Draw an 8-ray impact flare with white-hot core and cooling tapered rays."""
        rf = max(2.0, float(r))
        af = max(0.0, min(1.0, float(alpha)))
        if af <= 0.0:
            return

        for i in range(8):
            ang = float(rot) + float(i) * (math.pi * 0.25)
            primary = (i % 2) == 0
            ray_len = rf if primary else rf * 0.58
            steps = max(2, int(math.ceil(ray_len * 1.4)))
            ca = math.cos(ang)
            sa = math.sin(ang)
            for s in range(steps + 1):
                t = float(s) / float(steps)
                dist = t * ray_len
                px_ = cx + ca * dist
                py = cy + sa * dist
                col: ColorRGB = (255, 255, 255) if t < 0.24 else sample_ramp(ramp, 1.0 - t * 0.8)
                rad = (1.1 if primary else 0.75) * (1.0 - t * 0.75)
                self.dot(px_, py, max(0.45, rad), col, af * (1.0 - t * 0.6))

        self.dot(cx, cy, max(1.0, rf * 0.18), (255, 255, 255), af)
        if glow_k > 0.0 and ramp:
            self.glow(cx, cy, rf * 1.15 + 2.0, sample_ramp(ramp, 0.78), glow_k * af)


@dataclass
class Particle:
    kind: str
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    ramp: Tuple[ColorRGB, ...]
    size: float = 2.0
    grav: float = 0.0
    drag: float = 1.5
    flags: int = 0
    tx: float = 0.0
    ty: float = 0.0
    accel: float = 0.0
    phase: float = 0.0
    glow_k: float = 0.45
    restitution: float = 0.45
    smoke_ramp: Tuple[ColorRGB, ...] = field(default_factory=lambda: PALETTES["smoke"])
    spawned_smoke: bool = False
    px: float = 0.0
    py: float = 0.0


class Particles:
    """120 Hz sub-stepped pixel particle engine supporting sparks, flames, lit smoke, and charge streaks."""

    def __init__(self, rng: SeededRng) -> None:
        self.rng: SeededRng = rng
        self.items: List[Particle] = []
        self._accum: float = 0.0
        self.substeps_run: int = 0

    def spawn(
        self,
        kind: str,
        x: float,
        y: float,
        vx: float,
        vy: float,
        life: float,
        ramp: Sequence[ColorRGB],
        size: float = 2.0,
        grav: Optional[float] = None,
        drag: Optional[float] = None,
        flags: int = 0,
        tx: float = 0.0,
        ty: float = 0.0,
        accel: float = 260.0,
        glow_k: Optional[float] = None,
        restitution: float = 0.45,
        smoke_ramp: Optional[Sequence[ColorRGB]] = None,
    ) -> Particle:
        # Sensible per-kind physics defaults when caller leaves grav/drag/glow unset.
        if grav is None:
            grav = {
                P_SPARK: 180.0,
                P_GRIT: 320.0,
                P_FIRE: -55.0,
                P_SMOKE: -26.0,
                P_VAPOUR: -18.0,
                P_DUST: -8.0,
                P_FLAKE: 24.0,
                P_EMBER: -30.0,
                P_MOTE: -6.0,
                P_STREAK: 0.0,
            }.get(kind, 0.0)
        if drag is None:
            drag = {
                P_SPARK: 1.4,
                P_GRIT: 0.6,
                P_FIRE: 2.2,
                P_SMOKE: 2.8,
                P_VAPOUR: 2.4,
                P_DUST: 4.5,
                P_FLAKE: 2.0,
                P_EMBER: 1.8,
                P_MOTE: 1.2,
                P_STREAK: 0.4,
            }.get(kind, 1.5)
        if glow_k is None:
            glow_k = {
                P_SPARK: 0.55,
                P_MOTE: 0.65,
                P_STREAK: 0.60,
                P_FIRE: 0.55,
                P_EMBER: 0.60,
                P_FLAKE: 0.25,
                P_SMOKE: 0.0,
                P_VAPOUR: 0.0,
                P_DUST: 0.0,
                P_GRIT: 0.0,
            }.get(kind, 0.3)

        p = Particle(
            kind=kind,
            x=float(x),
            y=float(y),
            vx=float(vx),
            vy=float(vy),
            life=max(FIXED_DT, float(life)),
            max_life=max(FIXED_DT, float(life)),
            ramp=tuple(ramp),
            size=float(size),
            grav=float(grav),
            drag=float(drag),
            flags=int(flags),
            tx=float(tx),
            ty=float(ty),
            accel=float(accel),
            phase=self.rng.uniform(0.0, 2.0 * math.pi),
            glow_k=float(glow_k),
            restitution=float(restitution),
            smoke_ramp=tuple(smoke_ramp) if smoke_ramp is not None else PALETTES["smoke"],
            px=float(x),
            py=float(y),
        )
        self.items.append(p)
        return p

    def step(self, dt: float, floor_y: Optional[float] = None) -> int:
        """Advance particles using fixed 120 Hz sub-steps; returns sub-step count executed."""
        if dt <= 0.0:
            return 0
        self._accum += float(dt)
        steps = int(math.floor(self._accum / FIXED_DT + 1e-9))
        if steps <= 0:
            return 0
        self._accum -= float(steps) * FIXED_DT
        for _ in range(steps):
            self._substep(FIXED_DT, floor_y)
        self.substeps_run += steps
        return steps

    def _substep(self, dt: float, floor_y: Optional[float]) -> None:
        alive: List[Particle] = []
        spawned: List[Particle] = []

        for p in self.items:
            p.px = p.x
            p.py = p.y
            p.life -= dt
            if p.life <= 0.0:
                if p.kind == P_FIRE and (p.flags & PF_SMOKES) and not p.spawned_smoke:
                    p.spawned_smoke = True
                    spawned.append(self._make_smoke_from_fire(p))
                continue

            age_frac = 1.0 - (p.life / p.max_life)
            if p.kind == P_STREAK:
                dx = p.tx - p.x
                dy = p.ty - p.y
                dist = math.hypot(dx, dy)
                if dist > 0.75:
                    pull = p.accel * (1.0 + 2.2 * age_frac)
                    p.vx += (dx / dist) * pull * dt
                    p.vy += (dy / dist) * pull * dt
                else:
                    # Arrived at charge core
                    continue
            elif p.kind == P_FIRE:
                p.vx += math.sin(age_frac * 14.0 + p.phase) * 48.0 * dt
                p.vy += p.grav * dt
                if (p.flags & PF_SMOKES) and not p.spawned_smoke and age_frac >= 0.78:
                    p.spawned_smoke = True
                    spawned.append(self._make_smoke_from_fire(p))
            elif p.kind == P_FLAKE:
                p.vx += math.sin(age_frac * 10.0 + p.phase) * 32.0 * dt
                p.vy += p.grav * dt
            elif p.kind == P_EMBER:
                p.vx += math.cos(age_frac * 9.0 + p.phase) * 26.0 * dt
                p.vy += p.grav * dt
            else:
                p.vy += p.grav * dt

            damp = max(0.0, 1.0 - p.drag * dt)
            p.vx *= damp
            p.vy *= damp
            p.x += p.vx * dt
            p.y += p.vy * dt

            should_bounce = p.kind in (P_SPARK, P_GRIT) or bool(p.flags & PF_BOUNCE)
            if floor_y is not None and should_bounce and p.y >= floor_y and p.vy > 0.0:
                p.y = float(floor_y)
                p.vy = -p.vy * p.restitution
                p.vx *= 0.72

            alive.append(p)

        alive.extend(spawned)
        self.items = alive

    def _make_smoke_from_fire(self, p: Particle) -> Particle:
        smoke_life = self.rng.uniform(0.35, 0.55)
        return Particle(
            kind=P_SMOKE,
            x=p.x + self.rng.signed() * 1.2,
            y=p.y - 0.8,
            vx=p.vx * 0.35 + self.rng.signed() * 8.0,
            vy=min(-8.0, p.vy * 0.45 - 6.0),
            life=smoke_life,
            max_life=smoke_life,
            ramp=p.smoke_ramp,
            size=max(2.6, p.size * 1.45),
            grav=-22.0,
            drag=2.8,
            flags=0,
            phase=self.rng.uniform(0.0, 2.0 * math.pi),
            glow_k=0.0,
            smoke_ramp=p.smoke_ramp,
            px=p.x,
            py=p.y,
        )

    def draw(self, painter: PixelFXPainter) -> None:
        # Render soft volumetric particles first, then crisp lit particles on top.
        soft_kinds = {P_SMOKE, P_VAPOUR, P_DUST}
        for pass_soft in (True, False):
            for p in self.items:
                is_soft = p.kind in soft_kinds
                if is_soft != pass_soft:
                    continue
                rem = max(0.0, min(1.0, p.life / p.max_life))
                age = 1.0 - rem

                if p.kind == P_SMOKE:
                    self._draw_smoke(painter, p, rem, age)
                elif p.kind == P_VAPOUR:
                    rad = p.size * (0.85 + 0.85 * age)
                    c_hi = sample_ramp(p.ramp, 0.75)
                    c_lo = sample_ramp(p.ramp, 0.40)
                    painter.disc(
                        p.x,
                        p.y,
                        rad,
                        lambda d, hi=c_hi, lo=c_lo: hi if d < 0.55 else lo,
                        lambda d, a=rem * 0.42: a * (1.0 - d * d),
                    )
                elif p.kind == P_DUST:
                    rad = p.size * (0.75 + 1.1 * age)
                    c_hi = sample_ramp(p.ramp, 0.68)
                    c_lo = sample_ramp(p.ramp, 0.32)
                    painter.disc(
                        p.x,
                        p.y,
                        rad,
                        lambda d, hi=c_hi, lo=c_lo: hi if d < 0.5 else lo,
                        lambda d, a=rem * 0.48: a * (1.0 - d * d),
                    )
                elif p.kind == P_SPARK:
                    speed = math.hypot(p.vx, p.vy)
                    tail_scale = min(0.045, max(0.015, 0.025 + speed * 0.00008))
                    tx = p.x - p.vx * tail_scale
                    ty = p.y - p.vy * tail_scale
                    tail_col = sample_ramp(p.ramp, 0.55 * rem + 0.2)
                    head_col: ColorRGB = (255, 255, 255) if rem > 0.45 else sample_ramp(p.ramp, 0.92)
                    painter.line(tx, ty, p.x, p.y, tail_col, a=min(1.0, rem * 1.4))
                    painter.px(p.x, p.y, head_col, min(1.0, rem * 1.6))
                    if p.glow_k > 0.0:
                        painter.glow(p.x, p.y, max(2.2, p.size * 1.6), sample_ramp(p.ramp, 0.78), p.glow_k * rem)
                elif p.kind == P_STREAK:
                    dx = p.tx - p.x
                    dy = p.ty - p.y
                    dist = max(1e-3, math.hypot(dx, dy))
                    slen = min(dist, max(2.5, p.size * 2.2))
                    bx = p.x - (dx / dist) * slen
                    by = p.y - (dy / dist) * slen
                    painter.line(bx, by, p.x, p.y, sample_ramp(p.ramp, 0.72), a=min(1.0, rem * 1.5))
                    painter.px(p.x, p.y, (255, 255, 255), min(1.0, rem * 1.5))
                    if p.glow_k > 0.0:
                        painter.glow_line(bx, by, p.x, p.y, 2.5, sample_ramp(p.ramp, 0.75), p.glow_k * rem * 0.55)
                elif p.kind == P_FIRE:
                    rad = max(0.7, p.size * (0.45 + 0.85 * rem))
                    col = (255, 255, 255) if rem > 0.80 else sample_ramp(p.ramp, 0.20 + 0.80 * rem)
                    painter.dot(p.x, p.y, rad, col, a=min(1.0, rem * 1.6))
                    if p.glow_k > 0.0:
                        painter.glow(p.x, p.y, rad * 2.2 + 1.5, sample_ramp(p.ramp, 0.75), p.glow_k * rem)
                elif p.kind == P_MOTE:
                    pulse = 0.65 + 0.35 * math.sin(age * 12.0 + p.phase)
                    col = sample_ramp(p.ramp, 0.75 + 0.25 * pulse)
                    painter.dot(p.x, p.y, max(0.5, p.size * 0.6), col, a=min(1.0, rem * 1.4))
                    if p.glow_k > 0.0:
                        painter.glow(p.x, p.y, max(2.5, p.size * 2.1), col, p.glow_k * rem * pulse)
                elif p.kind == P_FLAKE:
                    col = sample_ramp(p.ramp, 0.65 + 0.3 * rem)
                    painter.px(p.x, p.y, col, min(1.0, rem * 1.3))
                    if p.size >= 1.8:
                        painter.px(p.x + 1, p.y, sample_ramp(p.ramp, 0.45), rem * 0.8)
                    if p.glow_k > 0.0:
                        painter.glow(p.x, p.y, 2.2, col, p.glow_k * rem)
                elif p.kind == P_EMBER:
                    flicker = 0.55 + 0.45 * math.sin(age * 22.0 + p.phase)
                    col = sample_ramp(p.ramp, 0.45 + 0.55 * flicker * rem)
                    painter.px(p.x, p.y, col, min(1.0, rem * 1.5))
                    if p.glow_k > 0.0:
                        painter.glow(p.x, p.y, 2.6, col, p.glow_k * rem * flicker)
                elif p.kind == P_GRIT:
                    col = sample_ramp(p.ramp, 0.25)
                    painter.dot(p.x, p.y, max(0.5, p.size * 0.5), col, a=min(1.0, rem * 1.5))

    def _draw_smoke(self, painter: PixelFXPainter, p: Particle, rem: float, age: float) -> None:
        # 3-disc lit smoke puff: shadow underside, mid body, top-left lit highlight.
        r_body = p.size * (0.85 + 0.75 * age)
        a_base = rem * 0.52
        c_shadow = sample_ramp(p.ramp, 0.22)
        c_mid = sample_ramp(p.ramp, 0.48)
        c_lit = sample_ramp(p.ramp, 0.78)
        painter.disc(p.x + 0.5, p.y + r_body * 0.32, r_body * 0.85, c_shadow, lambda d, a=a_base * 0.85: a * (1.0 - d * d))
        painter.disc(p.x, p.y, r_body, c_mid, lambda d, a=a_base: a * (1.0 - d * d))
        painter.disc(p.x - r_body * 0.28, p.y - r_body * 0.28, r_body * 0.65, c_lit, lambda d, a=a_base * 0.75: a * (1.0 - d * d))


@dataclass
class Bit:
    kind: str
    x: float
    y: float
    vx: float
    vy: float
    ang: float
    vang: float
    size: float
    life: float
    max_life: float
    ramp: Tuple[ColorRGB, ...]
    grav: float = 340.0
    restitution: float = 0.36
    settled: bool = False


class Bits:
    """120 Hz rigid tumbling debris (SHARD / CHUNK) with floor bounce and settling."""

    def __init__(self, rng: SeededRng) -> None:
        self.rng: SeededRng = rng
        self.items: List[Bit] = []
        self._accum: float = 0.0

    def spawn(
        self,
        kind: str,
        x: float,
        y: float,
        vx: float,
        vy: float,
        ramp: Sequence[ColorRGB],
        size: float = 2.4,
        life: float = 0.85,
        vang: Optional[float] = None,
        grav: float = 340.0,
        restitution: float = 0.36,
    ) -> Bit:
        b = Bit(
            kind=kind,
            x=float(x),
            y=float(y),
            vx=float(vx),
            vy=float(vy),
            ang=self.rng.uniform(0.0, 2.0 * math.pi),
            vang=float(vang) if vang is not None else self.rng.uniform(-16.0, 16.0),
            size=float(size),
            life=max(FIXED_DT, float(life)),
            max_life=max(FIXED_DT, float(life)),
            ramp=tuple(ramp),
            grav=float(grav),
            restitution=float(restitution),
        )
        self.items.append(b)
        return b

    def step(self, dt: float, floor_y: Optional[float] = None) -> int:
        if dt <= 0.0:
            return 0
        self._accum += float(dt)
        steps = int(math.floor(self._accum / FIXED_DT + 1e-9))
        if steps <= 0:
            return 0
        self._accum -= float(steps) * FIXED_DT
        for _ in range(steps):
            self._substep(FIXED_DT, floor_y)
        return steps

    def _substep(self, dt: float, floor_y: Optional[float]) -> None:
        alive: List[Bit] = []
        for b in self.items:
            b.life -= dt
            if b.life <= 0.0:
                continue
            if not b.settled:
                b.vy += b.grav * dt
                b.vx *= max(0.0, 1.0 - 0.5 * dt)
                b.x += b.vx * dt
                b.y += b.vy * dt
                b.ang += b.vang * dt
                if floor_y is not None and b.y >= floor_y and b.vy > 0.0:
                    b.y = float(floor_y)
                    if abs(b.vy) < 18.0:
                        b.vy = 0.0
                        b.vx *= 0.45
                        b.vang = 0.0
                        b.settled = True
                    else:
                        b.vy = -b.vy * b.restitution
                        b.vx *= 0.65
                        b.vang *= 0.6
            else:
                b.vx *= max(0.0, 1.0 - 12.0 * dt)
                b.x += b.vx * dt
            alive.append(b)
        self.items = alive

    def draw(self, painter: PixelFXPainter) -> None:
        for b in self.items:
            rem = max(0.0, min(1.0, b.life / b.max_life))
            alpha = 1.0 if rem > 0.25 else rem / 0.25
            ca = math.cos(b.ang)
            sa = math.sin(b.ang)
            ink = b.ramp[0]
            body = sample_ramp(b.ramp, 0.55)
            hi = sample_ramp(b.ramp, 0.88)

            if b.kind == SHARD:
                hx = ca * b.size
                hy = sa * b.size
                painter.line(b.x - hx, b.y - hy, b.x + hx, b.y + hy, body, a=alpha)
                painter.px(b.x + hx * 0.5, b.y + hy * 0.5 - 0.5, hi, alpha)
                painter.px(b.x - hx * 0.6, b.y - hy * 0.6 + 0.5, ink, alpha)
            else:
                # CHUNK: beveled 2-3px tumbling block
                r = max(1.0, b.size * 0.65)
                painter.dot(b.x, b.y, r + 0.4, ink, a=alpha)
                painter.dot(b.x, b.y, r, body, a=alpha)
                painter.px(b.x - ca * 0.6, b.y - abs(sa) * 0.6 - 0.5, hi, alpha)


@dataclass
class PointLight:
    x: float
    y: float
    r: float
    r_end: float
    col: ColorRGB
    k: float
    life: float
    max_life: float
    vx: float = 0.0
    vy: float = 0.0


class Lights:
    """Transient additive lights decaying quadratically as (life / max_life)^2."""

    def __init__(self) -> None:
        self.items: List[PointLight] = []
        self._accum: float = 0.0

    def spawn(
        self,
        x: float,
        y: float,
        r: float,
        col: ColorLike,
        k: float = 1.0,
        life: float = 0.25,
        vx: float = 0.0,
        vy: float = 0.0,
        r_end: Optional[float] = None,
    ) -> PointLight:
        ml = max(FIXED_DT, float(life))
        lt = PointLight(
            x=float(x),
            y=float(y),
            r=float(r),
            r_end=float(r_end) if r_end is not None else float(r),
            col=parse_color(col),
            k=float(k),
            life=ml,
            max_life=ml,
            vx=float(vx),
            vy=float(vy),
        )
        self.items.append(lt)
        return lt

    def step(self, dt: float) -> int:
        if dt <= 0.0:
            return 0
        self._accum += float(dt)
        steps = int(math.floor(self._accum / FIXED_DT + 1e-9))
        if steps <= 0:
            return 0
        self._accum -= float(steps) * FIXED_DT
        for _ in range(steps):
            alive: List[PointLight] = []
            for lt in self.items:
                lt.life -= FIXED_DT
                if lt.life <= 0.0:
                    continue
                lt.x += lt.vx * FIXED_DT
                lt.y += lt.vy * FIXED_DT
                alive.append(lt)
            self.items = alive
        return steps

    def intensity(self, lt: PointLight) -> float:
        rem = max(0.0, min(1.0, lt.life / lt.max_life))
        return lt.k * (rem * rem)

    def draw(self, painter: PixelFXPainter) -> None:
        for lt in self.items:
            rem = max(0.0, min(1.0, lt.life / lt.max_life))
            cur_k = lt.k * (rem * rem)
            cur_r = lt.r_end + (lt.r - lt.r_end) * rem
            painter.glow(lt.x, lt.y, cur_r, lt.col, cur_k)


# ---------------------------------------------------------------------------
# 2-Bone Analytical 3D IK Actor & 5-Phase Act Choreography
# ---------------------------------------------------------------------------

Vec3 = Tuple[float, float, float]


def _v_sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _v_scale(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def _v_dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _v_len(a: Vec3) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def _v_norm(a: Vec3) -> Vec3:
    l = _v_len(a)
    if l <= 1e-8:
        return (1.0, 0.0, 0.0)
    return (a[0] / l, a[1] / l, a[2] / l)


def solve_two_bone_ik_3d(
    root: Vec3,
    target: Vec3,
    l1: float,
    l2: float,
    pole: Vec3,
) -> Tuple[Vec3, Vec3, Vec3]:
    """Analytical non-stretching 3D 2-bone IK enforcing d <= l1 + l2 - 0.02."""
    l1f = max(0.1, float(l1))
    l2f = max(0.1, float(l2))
    max_reach = l1f + l2f - 0.02
    min_reach = abs(l1f - l2f) + 0.02

    diff = _v_sub(target, root)
    raw_d = _v_len(diff)
    if raw_d <= 1e-6:
        dir_v: Vec3 = (0.0, 1.0, 0.0)
        d = min_reach
    else:
        dir_v = (diff[0] / raw_d, diff[1] / raw_d, diff[2] / raw_d)
        d = max(min_reach, min(max_reach, raw_d))

    cos_a = (l1f * l1f + d * d - l2f * l2f) / (2.0 * l1f * d)
    cos_a = max(-1.0, min(1.0, cos_a))
    along = l1f * cos_a
    perp_h = math.sqrt(max(0.0, l1f * l1f - along * along))

    # Project pole vector orthogonal to root->target axis.
    pole_v = _v_sub(pole, root)
    proj = _v_dot(pole_v, dir_v)
    bend = _v_sub(pole_v, _v_scale(dir_v, proj))
    if _v_len(bend) <= 1e-5:
        fallback: Vec3 = (0.0, 0.0, -1.0) if abs(dir_v[2]) < 0.9 else (0.0, 1.0, 0.0)
        fproj = _v_dot(fallback, dir_v)
        bend = _v_sub(fallback, _v_scale(dir_v, fproj))
    bend = _v_norm(bend)

    mid = _v_add(_v_add(root, _v_scale(dir_v, along)), _v_scale(bend, perp_h))
    end = _v_add(root, _v_scale(dir_v, d))
    return (root, mid, end)


@dataclass
class ActorPose:
    cx: float
    ground_y: float
    facing: int
    width: int
    height: int
    pelvis: Vec3
    chest: Vec3
    head: Vec3
    head_radius: float
    chest_yaw: float
    lead_arm: Tuple[Vec3, Vec3, Vec3]
    off_arm: Tuple[Vec3, Vec3, Vec3]
    lead_leg: Tuple[Vec3, Vec3, Vec3]
    off_leg: Tuple[Vec3, Vec3, Vec3]
    weapon: str
    weapon_angle: float
    wrist_lag: float
    lead_hand_behind_head: bool
    off_hand_behind_head: bool
    arm_l1: float
    arm_l2: float
    leg_l1: float
    leg_l2: float


def _apply_head_clearance(
    hand: Vec3,
    head: Vec3,
    head_r: float,
) -> Tuple[Vec3, bool]:
    """Push raised hands behind the head plane so faces stay unobstructed."""
    dx = abs(hand[0] - head[0])
    dy = hand[1] - head[1]
    if dy < head_r + 1.8 and dx < head_r + 4.5:
        cleared = (hand[0], hand[1], min(hand[2], head[2] - 5.5))
        return cleared, True
    return hand, False


def solve_actor_pose(
    cx: float,
    ground_y: float,
    facing: int = 1,
    lean: float = 0.0,
    crouch: float = 0.0,
    lead_hand_target: Optional[Vec3] = None,
    off_hand_target: Optional[Vec3] = None,
    weapon: str = "greatsword",
    weapon_angle: float = -0.35,
    wrist_lag: float = 0.0,
    stride: float = 4.2,
) -> ActorPose:
    """Solve 24x38 pixel actor skeleton using non-stretching 2-bone 3D IK.

    Chest yaw turns to follow forward hand drive, and raised hands automatically
    route behind the head plane to preserve face readability.
    """
    f = 1 if facing >= 0 else -1
    ff = float(f)
    arm_l1 = 6.2
    arm_l2 = 5.8
    leg_l1 = 7.4
    leg_l2 = 7.4

    crouch_clamped = max(0.0, min(6.0, float(crouch)))
    lean_clamped = max(-8.0, min(8.0, float(lean)))

    pelvis: Vec3 = (cx + lean_clamped * 0.35 * ff, ground_y - 14.0 + crouch_clamped, 0.0)
    chest: Vec3 = (cx + lean_clamped * 0.9 * ff, pelvis[1] - 11.0, 0.0)
    head: Vec3 = (chest[0] + lean_clamped * 0.25 * ff, chest[1] - 6.5, 0.0)
    head_r = 4.2

    if lead_hand_target is None:
        lead_hand_target = (chest[0] + 7.5 * ff, chest[1] + 2.0, 2.2)
    if off_hand_target is None:
        off_hand_target = (chest[0] - 4.0 * ff, chest[1] + 4.5, -1.8)

    # Chest turn follows forward hand horizontal drive.
    hand_drive = (lead_hand_target[0] - chest[0]) * ff
    chest_yaw = max(-0.75, min(0.85, hand_drive / 13.0))

    shoulder_half = 4.4
    cos_y = math.cos(chest_yaw)
    sin_y = math.sin(chest_yaw)
    lead_shoulder: Vec3 = (
        chest[0] + shoulder_half * sin_y * ff,
        chest[1] + 1.2,
        shoulder_half * cos_y,
    )
    off_shoulder: Vec3 = (
        chest[0] - shoulder_half * sin_y * ff,
        chest[1] + 1.2,
        -shoulder_half * cos_y,
    )

    lead_tgt, lead_behind = _apply_head_clearance(lead_hand_target, head, head_r)
    off_tgt, off_behind = _apply_head_clearance(off_hand_target, head, head_r)

    lead_pole: Vec3 = (
        lead_shoulder[0] - 5.0 * ff,
        lead_shoulder[1] + 7.0,
        -4.5 if lead_behind else 4.0,
    )
    off_pole: Vec3 = (off_shoulder[0] - 5.0 * ff, off_shoulder[1] + 7.0, -4.5)

    lead_arm = solve_two_bone_ik_3d(lead_shoulder, lead_tgt, arm_l1, arm_l2, lead_pole)
    off_arm = solve_two_bone_ik_3d(off_shoulder, off_tgt, arm_l1, arm_l2, off_pole)

    lead_hip: Vec3 = (pelvis[0] + 1.6 * ff, pelvis[1] + 0.5, 1.5)
    off_hip: Vec3 = (pelvis[0] - 1.6 * ff, pelvis[1] + 0.5, -1.5)
    lead_foot: Vec3 = (cx + stride * ff, ground_y - 0.5, 1.5)
    off_foot: Vec3 = (cx - stride * 0.9 * ff, ground_y - 0.5, -1.5)

    lead_knee_pole: Vec3 = (lead_hip[0] + 8.0 * ff, lead_hip[1] + 4.0, 2.5)
    off_knee_pole: Vec3 = (off_hip[0] + 7.0 * ff, off_hip[1] + 4.0, -2.5)

    lead_leg = solve_two_bone_ik_3d(lead_hip, lead_foot, leg_l1, leg_l2, lead_knee_pole)
    off_leg = solve_two_bone_ik_3d(off_hip, off_foot, leg_l1, leg_l2, off_knee_pole)

    return ActorPose(
        cx=cx,
        ground_y=ground_y,
        facing=f,
        width=24,
        height=38,
        pelvis=pelvis,
        chest=chest,
        head=head,
        head_radius=head_r,
        chest_yaw=chest_yaw,
        lead_arm=lead_arm,
        off_arm=off_arm,
        lead_leg=lead_leg,
        off_leg=off_leg,
        weapon=weapon,
        weapon_angle=float(weapon_angle) + float(wrist_lag),
        wrist_lag=float(wrist_lag),
        lead_hand_behind_head=lead_behind,
        off_hand_behind_head=off_behind,
        arm_l1=arm_l1,
        arm_l2=arm_l2,
        leg_l1=leg_l1,
        leg_l2=leg_l2,
    )


def _draw_limb(
    painter: PixelFXPainter,
    chain: Tuple[Vec3, Vec3, Vec3],
    ink: ColorRGB,
    mid: ColorRGB,
    hi: ColorRGB,
    thick: float = 2.2,
) -> None:
    a, b, c = chain
    painter.line(a[0], a[1], b[0], b[1], ink, thickness=thick + 1.2)
    painter.line(b[0], b[1], c[0], c[1], ink, thickness=thick + 1.0)
    painter.line(a[0], a[1], b[0], b[1], mid, thickness=thick)
    painter.line(b[0], b[1], c[0], c[1], mid, thickness=max(1.0, thick - 0.3))
    painter.px(b[0], b[1] - 0.5, hi)
    painter.dot(c[0], c[1], 1.1, hi)


def draw_weapon(
    painter: PixelFXPainter,
    pose: ActorPose,
    elem_ramp: Sequence[ColorRGB],
    hero_flash: bool = False,
) -> None:
    """Render caster weapon anchored to IK hand(s)."""
    hand = pose.lead_arm[2]
    off = pose.off_arm[2]
    ang = pose.weapon_angle
    ca = math.cos(ang)
    sa = math.sin(ang)
    steel = PALETTES["steel"]
    ink = steel[0]
    blade_hi: ColorRGB = (255, 255, 255) if hero_flash else sample_ramp(steel, 0.92)
    blade_mid = sample_ramp(steel, 0.65)
    accent = sample_ramp(elem_ramp, 0.78)
    wood = sample_ramp(PALETTES["earth"], 0.45)

    w = pose.weapon.lower()
    if w == "greatsword":
        tip_x = hand[0] + ca * 19.0
        tip_y = hand[1] + sa * 19.0
        pom_x = hand[0] - ca * 4.0
        pom_y = hand[1] - sa * 4.0
        nx, ny = -sa, ca
        painter.line(pom_x, pom_y, tip_x, tip_y, ink, thickness=4.0)
        painter.line(hand[0] + ca * 2.5, hand[1] + sa * 2.5, tip_x, tip_y, blade_mid, thickness=2.5)
        painter.line(hand[0] + ca * 3.0 + nx * 0.6, hand[1] + sa * 3.0 + ny * 0.6, tip_x, tip_y, blade_hi, thickness=1.0)
        # Crossguard
        gx, gy = hand[0] + ca * 2.0, hand[1] + sa * 2.0
        painter.line(gx - nx * 3.5, gy - ny * 3.5, gx + nx * 3.5, gy + ny * 3.5, accent, thickness=1.5)
        if hero_flash:
            painter.glow_line(hand[0], hand[1], tip_x, tip_y, 5.0, accent, 0.65)
    elif w == "staff":
        head_x = hand[0] + ca * 15.0
        head_y = hand[1] + sa * 15.0
        butt_x = hand[0] - ca * 10.0
        butt_y = hand[1] - sa * 10.0
        painter.line(butt_x, butt_y, head_x, head_y, ink, thickness=2.6)
        painter.line(butt_x, butt_y, head_x, head_y, wood, thickness=1.4)
        painter.dot(head_x, head_y, 2.5, ink)
        painter.dot(head_x, head_y, 1.8, accent)
        painter.px(head_x - 0.5, head_y - 0.5, (255, 255, 255))
        painter.glow(head_x, head_y, 6.5, accent, 0.7 if hero_flash else 0.4)
    elif w == "bow":
        nx, ny = -sa, ca
        top_x = hand[0] + nx * 8.0 - ca * 3.0
        top_y = hand[1] + ny * 8.0 - sa * 3.0
        bot_x = hand[0] - nx * 8.0 - ca * 3.0
        bot_y = hand[1] - ny * 8.0 - sa * 3.0
        mid_x = hand[0] + ca * 2.5
        mid_y = hand[1] + sa * 2.5
        painter.polyline([(top_x, top_y), (mid_x, mid_y), (bot_x, bot_y)], ink, thickness=2.4)
        painter.polyline([(top_x, top_y), (mid_x, mid_y), (bot_x, bot_y)], wood, thickness=1.2)
        # Drawn bowstring via off-hand
        painter.polyline([(top_x, top_y), (off[0], off[1]), (bot_x, bot_y)], blade_hi, a=0.85, thickness=1.0)
        # Nocked glowing arrow
        arrow_tip_x = mid_x + ca * 7.0
        arrow_tip_y = mid_y + sa * 7.0
        painter.line(off[0], off[1], arrow_tip_x, arrow_tip_y, blade_mid, thickness=1.0)
        painter.dot(arrow_tip_x, arrow_tip_y, 1.3, accent)
        painter.glow(arrow_tip_x, arrow_tip_y, 4.5, accent, 0.55)
    elif w == "daggers":
        for anchor, d_ang in ((hand, ang), (off, ang + 0.45 * pose.facing)):
            dca, dsa = math.cos(d_ang), math.sin(d_ang)
            tx = anchor[0] + dca * 9.5
            ty = anchor[1] + dsa * 9.5
            painter.line(anchor[0], anchor[1], tx, ty, ink, thickness=2.8)
            painter.line(anchor[0] + dca, anchor[1] + dsa, tx, ty, blade_hi, thickness=1.2)
            painter.px(tx, ty, accent)
            if hero_flash:
                painter.glow_line(anchor[0], anchor[1], tx, ty, 3.5, accent, 0.5)
    elif w == "totem":
        tx = hand[0] + ca * 6.0
        ty = hand[1] + sa * 6.0 - 4.0
        painter.line(tx, ty + 5.0, tx, ty - 6.0, ink, thickness=5.2)
        painter.line(tx, ty + 4.5, tx, ty - 5.5, wood, thickness=3.4)
        painter.line(tx - 1.5, ty - 2.0, tx + 1.5, ty - 2.0, accent, thickness=1.0)
        painter.line(tx - 1.5, ty + 1.0, tx + 1.5, ty + 1.0, accent, thickness=1.0)
        painter.glow(tx, ty - 1.0, 6.5, accent, 0.65 if hero_flash else 0.35)
    elif w == "focus":
        fx = hand[0] + ca * 6.0
        fy = hand[1] + sa * 6.0 - 2.0
        painter.dot(fx, fy, 3.0, ink)
        painter.dot(fx, fy, 2.2, accent)
        painter.px(fx - 0.5, fy - 0.5, (255, 255, 255))
        painter.ring(fx, fy, 4.8, 1.0, sample_ramp(elem_ramp, 0.85), a=0.75, sy=0.55)
        painter.glow(fx, fy, 7.0, accent, 0.75 if hero_flash else 0.45)


def draw_actor(
    painter: PixelFXPainter,
    pose: ActorPose,
    body_ramp: Sequence[ColorRGB],
    elem_ramp: Sequence[ColorRGB],
    skin_flash: Optional[Sequence[ColorRGB]] = None,
    hero_flash: bool = False,
    is_target: bool = False,
) -> None:
    """Draw 24x38 pixel actor respecting z-ordering (raised hands drawn behind head)."""
    ramp = skin_flash if skin_flash is not None else body_ramp
    ink = ramp[0]
    dark = sample_ramp(ramp, 0.28)
    mid = sample_ramp(ramp, 0.55)
    hi: ColorRGB = (255, 255, 255) if hero_flash else sample_ramp(ramp, 0.85)
    eye_col: ColorRGB = (255, 255, 255) if hero_flash else sample_ramp(elem_ramp, 0.90)

    # Soft ground contact shadow
    painter.disc(
        pose.cx,
        pose.ground_y,
        7.0,
        MIN_INK_RGB,
        lambda d: 0.35 * (1.0 - d * d),
    )

    # Off leg and off arm (back layer)
    _draw_limb(painter, pose.off_leg, ink, dark, mid, thick=2.3)
    if pose.off_hand_behind_head or pose.off_arm[2][2] < pose.head[2]:
        _draw_limb(painter, pose.off_arm, ink, dark, mid, thick=2.0)
    if pose.lead_hand_behind_head:
        _draw_limb(painter, pose.lead_arm, ink, mid, hi, thick=2.1)
        if not is_target:
            draw_weapon(painter, pose, elem_ramp, hero_flash=hero_flash)

    # Lead leg
    _draw_limb(painter, pose.lead_leg, ink, mid, hi, thick=2.4)

    # Torso capsule (pelvis -> chest)
    painter.line(pose.pelvis[0], pose.pelvis[1], pose.chest[0], pose.chest[1], ink, thickness=8.0)
    painter.line(pose.pelvis[0], pose.pelvis[1], pose.chest[0], pose.chest[1], mid, thickness=6.0)
    # Lit chest highlight shifted by chest yaw
    lit_x = pose.chest[0] + pose.facing * (1.2 + pose.chest_yaw * 1.4)
    painter.line(pose.pelvis[0] + pose.facing, pose.pelvis[1] - 1.0, lit_x, pose.chest[1] + 0.5, hi, thickness=2.0)

    # Head with unobstructed face & bright eye
    hx, hy, _ = pose.head
    painter.dot(hx, hy, pose.head_radius + 0.8, ink)
    painter.dot(hx, hy, pose.head_radius, mid)
    painter.dot(hx + pose.facing * 0.8, hy - 1.0, pose.head_radius * 0.55, hi)
    eye_x = hx + pose.facing * 2.0
    eye_y = hy - 0.3
    painter.px(eye_x, eye_y, eye_col)
    if is_target:
        # Target dummy chest emblem
        painter.ring(pose.chest[0], pose.chest[1] + 3.5, 2.2, 1.0, hi)

    # Front arms & weapon
    if not (pose.off_hand_behind_head or pose.off_arm[2][2] < pose.head[2]):
        _draw_limb(painter, pose.off_arm, ink, dark, mid, thick=2.0)
    if not pose.lead_hand_behind_head:
        _draw_limb(painter, pose.lead_arm, ink, mid, hi, thick=2.1)
        if not is_target:
            draw_weapon(painter, pose, elem_ramp, hero_flash=hero_flash)


@dataclass
class Act:
    """5-phase combat choreography specification for acted pixel VFX sequences."""

    weapon: str = "greatsword"
    palette: str = "fire"
    windup: float = 0.25
    duration: float = 0.85
    fps: int = 24
    snap: float = 0.08
    stop: float = 0.08
    stop_at: float = 0.12
    shake: float = 2.5
    push: float = 6.5
    skin: Optional[Sequence[ColorRGB]] = None
    dust: bool = True
    hero_flash_frames: int = 2
    caster_pos: Tuple[float, float] = (34.0, 58.0)
    target_pos: Tuple[float, float] = (92.0, 58.0)


@dataclass
class ActContext:
    t: float
    frame_index: int
    total_frames: int
    phase: str
    caster: ActorPose
    target: ActorPose
    particles: Particles
    bits: Bits
    lights: Lights
    rng: SeededRng
    ramp: Tuple[ColorRGB, ...]
    hit_triggered: bool
    shake_offset: Tuple[float, float]


def _default_acted_vfx(painter: PixelFXPainter, ctx: ActContext) -> None:
    """Built-in clean multi-phase VFX pass used when no custom effect_fn is supplied."""
    cx, cy = ctx.target.chest[0] - 8.0, ctx.target.chest[1] + 2.0
    if ctx.phase == "windup":
        # Charge sparkle at caster hand
        hx, hy, _ = ctx.caster.lead_arm[2]
        u = max(0.0, min(1.0, 1.0 + ctx.t / 0.25))
        painter.sparkle(hx, hy, 2.0 + 3.0 * u, sample_ramp(ctx.ramp, 0.82), alpha=0.5 + 0.5 * u, glow_k=0.55)
    elif ctx.phase in ("release", "hitstop"):
        age = max(0.0, min(1.0, ctx.t / 0.22))
        painter.crescent_slash(
            cx,
            cy,
            rx=20.0,
            ry=14.0,
            a0=-2.2,
            a1=0.85,
            width=7.5,
            ramp=ctx.ramp,
            tilt=-0.18,
            age=age * 0.4,
            alpha=1.0,
            glow_k=0.75,
        )
        if ctx.phase == "hitstop":
            painter.flare(ctx.target.chest[0] - 2.0, ctx.target.chest[1] + 2.0, 12.0, ctx.ramp, alpha=0.95, glow_k=0.9)
    elif ctx.phase == "follow_through":
        age = max(0.0, min(1.0, (ctx.t - 0.18) / 0.28))
        if age < 0.85:
            painter.crescent_slash(
                cx,
                cy,
                rx=21.0,
                ry=14.5,
                a0=-2.0,
                a1=0.95,
                width=6.5,
                ramp=ctx.ramp,
                tilt=-0.18,
                age=0.35 + age * 0.65,
                alpha=max(0.0, 1.0 - age),
                glow_k=0.45,
            )


def render_acted_sequence(
    act: Act,
    effect_fn: Optional[Callable[[PixelFXPainter, ActContext], None]] = None,
    w: int = 128,
    h: int = 72,
    seed: int = 1337,
    include_actors: bool = True,
    bg: Optional[ColorLike] = None,
) -> Dict[str, Any]:
    """Render a 5-phase Wind-Up -> Release -> Hitstop -> Follow-Through -> Recovery acted sequence."""
    rng = SeededRng(seed)
    particles = Particles(rng.fork("particles"))
    bits = Bits(rng.fork("bits"))
    lights = Lights()

    elem_ramp = PALETTES.get(act.palette, PALETTES["fire"])
    caster_ramp = PALETTES["steel"]
    target_ramp = PALETTES["earth"]
    skin_ramp = tuple(act.skin) if act.skin is not None else elem_ramp

    total_time = act.windup + act.duration
    total_frames = max(4, int(round(total_time * act.fps)) + 1)
    dt = 1.0 / float(act.fps)

    frames: List[np.ndarray] = []
    poses: List[Dict[str, ActorPose]] = []
    phases: List[str] = []
    times: List[float] = []

    hit_spawned = False
    release_frame_idx: Optional[int] = None
    vfx_cb = effect_fn if effect_fn is not None else _default_acted_vfx
    floor_y = act.target_pos[1]

    for idx in range(total_frames):
        t = -act.windup + float(idx) * dt
        times.append(t)

        # Determine 5-phase state.
        stop_end = act.stop_at + act.stop
        follow_end = stop_end + max(0.18, (act.duration - stop_end) * 0.45)

        if t < 0.0:
            phase = "windup"
        elif t < act.stop_at:
            phase = "release"
            if release_frame_idx is None:
                release_frame_idx = idx
        elif t < stop_end:
            phase = "hitstop"
        elif t < follow_end:
            phase = "follow_through"
        else:
            phase = "recovery"
        phases.append(phase)

        # Compute caster choreography parameters per phase.
        cx0, cy0 = act.caster_pos
        tx0, ty0 = act.target_pos
        is_hero_flash = (
            release_frame_idx is not None
            and 0 <= (idx - release_frame_idx) < act.hero_flash_frames
        )

        if phase == "windup":
            u = max(0.0, min(1.0, (t + act.windup) / max(1e-4, act.windup)))
            lean = -4.5 * u
            crouch = 2.0 * u
            # Raised behind-head windup hand for overhead weapons
            lead_tgt: Vec3 = (cx0 - 6.0 * u, cy0 - 27.0 - 7.5 * u, -2.5)
            off_tgt: Vec3 = (cx0 + 5.0 * u, cy0 - 20.0, 2.0)
            w_ang = -2.2 - 0.55 * u
            wrist_lag = 0.22 * u
            caster_x = cx0 - 2.0 * u
        elif phase == "release":
            u = max(0.0, min(1.0, t / max(1e-4, act.snap)))
            ease = 1.0 - (1.0 - u) ** 3
            lean = -4.5 + 10.5 * ease
            crouch = 2.0 + 1.2 * ease
            lead_tgt = (cx0 + 18.0 * ease, cy0 - 30.0 + 12.0 * ease, 3.0)
            off_tgt = (cx0 - 5.0 * ease, cy0 - 21.0, -2.0)
            w_ang = -2.6 + 3.2 * ease
            wrist_lag = -0.35 * (1.0 - u)
            caster_x = cx0 + 7.5 * ease
        elif phase == "hitstop":
            lean = 6.0
            crouch = 3.2
            lead_tgt = (cx0 + 18.5, cy0 - 18.0, 3.0)
            off_tgt = (cx0 - 5.0, cy0 - 21.0, -2.0)
            w_ang = 0.62
            wrist_lag = 0.0
            caster_x = cx0 + 7.5
        elif phase == "follow_through":
            u = max(0.0, min(1.0, (t - stop_end) / max(1e-4, follow_end - stop_end)))
            lean = 6.0 - 2.5 * u
            crouch = 3.2 - 1.4 * u
            lead_tgt = (cx0 + 18.5 - 4.0 * u, cy0 - 18.0 + 4.0 * u, 2.0)
            off_tgt = (cx0 - 4.5, cy0 - 21.0, -2.0)
            w_ang = 0.62 + 0.35 * u
            wrist_lag = 0.08 * (1.0 - u)
            caster_x = cx0 + 7.5 - 2.0 * u
        else:
            u = max(0.0, min(1.0, (t - follow_end) / max(1e-4, act.duration - follow_end)))
            lean = 3.5 * (1.0 - u)
            crouch = 1.8 * (1.0 - u)
            lead_tgt = (cx0 + 14.5 - 7.0 * u, cy0 - 14.0 - 8.0 * u, 2.0)
            off_tgt = (cx0 - 4.5, cy0 - 21.0, -1.8)
            w_ang = 0.97 * (1.0 - u) - 0.35 * u
            wrist_lag = 0.0
            caster_x = cx0 + 5.5 * (1.0 - u)

        # Target dummy knockback push + elemental skin flash on hitstop/follow-through
        hit_now = False
        if phase == "hitstop" and not hit_spawned:
            hit_spawned = True
            hit_now = True
            lights.spawn(tx0 - 4.0, ty0 - 20.0, 22.0, sample_ramp(elem_ramp, 0.85), k=1.2, life=0.22)
            for _ in range(10):
                ang = rng.uniform(-2.6, 0.4)
                spd = rng.uniform(55.0, 145.0)
                particles.spawn(
                    P_SPARK,
                    tx0 - 3.0,
                    ty0 - 20.0,
                    math.cos(ang) * spd,
                    math.sin(ang) * spd - 35.0,
                    life=rng.uniform(0.22, 0.42),
                    ramp=elem_ramp,
                    size=1.8,
                )
            for _ in range(4):
                bits.spawn(
                    SHARD,
                    tx0 - 2.0,
                    ty0 - 18.0,
                    rng.uniform(25.0, 85.0),
                    rng.uniform(-95.0, -35.0),
                    ramp=elem_ramp,
                    size=2.2,
                    life=0.45,
                )
            if act.dust:
                for _ in range(5):
                    particles.spawn(
                        P_DUST,
                        tx0 + rng.uniform(-4.0, 4.0),
                        floor_y - 1.0,
                        rng.uniform(12.0, 45.0),
                        rng.uniform(-18.0, -4.0),
                        life=rng.uniform(0.26, 0.42),
                        ramp=PALETTES["dust"],
                        size=rng.uniform(2.5, 4.0),
                    )

        if t < act.stop_at:
            target_push = 0.0
            target_lean = 0.0
            target_skin = None
        elif phase == "hitstop":
            target_push = act.push * 0.45
            target_lean = -3.8
            target_skin = skin_ramp
        elif phase == "follow_through":
            u = max(0.0, min(1.0, (t - stop_end) / max(1e-4, follow_end - stop_end)))
            target_push = act.push * (0.45 + 0.55 * math.sin(u * math.pi * 0.5))
            target_lean = -3.8 * (1.0 - 0.6 * u)
            target_skin = skin_ramp if u < 0.25 else None
        else:
            u = max(0.0, min(1.0, (t - follow_end) / max(1e-4, act.duration - follow_end)))
            target_push = act.push * (1.0 - u)
            target_lean = -1.5 * (1.0 - u)
            target_skin = None

        caster_pose = solve_actor_pose(
            cx=caster_x,
            ground_y=cy0,
            facing=1,
            lean=lean,
            crouch=crouch,
            lead_hand_target=lead_tgt,
            off_hand_target=off_tgt,
            weapon=act.weapon,
            weapon_angle=w_ang,
            wrist_lag=wrist_lag,
        )
        target_pose = solve_actor_pose(
            cx=tx0 + target_push,
            ground_y=ty0,
            facing=-1,
            lean=target_lean,
            crouch=1.5 if phase == "hitstop" else 0.0,
            weapon="focus",
        )
        poses.append({"caster": caster_pose, "target": target_pose})

        # Step physics (frozen during hitstop except initial impact tick).
        if idx > 0 and phase != "hitstop":
            particles.step(dt, floor_y=floor_y)
            bits.step(dt, floor_y=floor_y)
            lights.step(dt)

        # Camera micro-shake during hitstop / immediate follow-through.
        if phase == "hitstop" and act.shake > 0.0:
            sx = rng.signed() * act.shake
            sy = rng.signed() * act.shake
        else:
            sx, sy = 0.0, 0.0

        frame = PixelFXFrame(w, h, ox=int(round(sx)), oy=int(round(sy)))
        painter = PixelFXPainter(frame)

        ctx = ActContext(
            t=t,
            frame_index=idx,
            total_frames=total_frames,
            phase=phase,
            caster=caster_pose,
            target=target_pose,
            particles=particles,
            bits=bits,
            lights=lights,
            rng=rng,
            ramp=elem_ramp,
            hit_triggered=hit_now,
            shake_offset=(sx, sy),
        )

        if include_actors:
            draw_actor(
                painter,
                target_pose,
                body_ramp=target_ramp,
                elem_ramp=elem_ramp,
                skin_flash=target_skin,
                is_target=True,
            )
            draw_actor(
                painter,
                caster_pose,
                body_ramp=caster_ramp,
                elem_ramp=elem_ramp,
                hero_flash=is_hero_flash,
                is_target=False,
            )

        # On the final frame of an effect-only one-shot, clear lingering debris so t = duration is clean.
        if idx < total_frames - 1 or include_actors:
            vfx_cb(painter, ctx)
            particles.draw(painter)
            bits.draw(painter)
            lights.draw(painter)

        frames.append(frame.composite_rgba(bg=bg))

    return {
        "frames": frames,
        "poses": poses,
        "phases": phases,
        "times": times,
        "fps": act.fps,
        "w": w,
        "h": h,
        "weapon": act.weapon,
        "palette": act.palette,
    }


# ---------------------------------------------------------------------------
# Picky Pixel-Artist Validator
# ---------------------------------------------------------------------------


def _to_rgba_array(frame: Union[np.ndarray, Image.Image, PixelFXFrame]) -> np.ndarray:
    if isinstance(frame, PixelFXFrame):
        return frame.composite_rgba()
    if isinstance(frame, Image.Image):
        return np.asarray(frame.convert("RGBA"), dtype=np.uint8)
    arr = np.asarray(frame, dtype=np.uint8)
    if arr.ndim != 3 or arr.shape[2] != 4:
        raise ValueError(f"Expected (H, W, 4) RGBA frame, got shape {arr.shape}")
    return arr


def judge_pixelfx_effect(
    frames_rgba: Sequence[Union[np.ndarray, Image.Image, PixelFXFrame]],
    loop: bool = False,
) -> Dict[str, Any]:
    """Audit rendered pixel VFX frames across border clip, tail/loop closure, ink purity, white core, glow halo, and phase contrast."""
    if not frames_rgba:
        return {
            "grade": "F",
            "judge_score": 0.0,
            "passed": False,
            "prescriptions": ["Empty frame sequence; render at least 2 frames."],
            "metrics": {"frame_count": 0},
        }

    arrs = [_to_rgba_array(f) for f in frames_rgba]
    n_frames = len(arrs)
    h, w, _ = arrs[0].shape

    total_visible_px = 0
    border_visible_px = 0
    pure_black_px = 0
    glow_halo_px = 0
    active_frames = 0
    white_ratios: List[float] = []
    energies: List[float] = []

    for arr in arrs:
        a = arr[:, :, 3]
        r = arr[:, :, 0]
        g = arr[:, :, 1]
        b = arr[:, :, 2]

        vis = a > 0
        vis_cnt = int(np.count_nonzero(vis))
        total_visible_px += vis_cnt

        # Border pixels with meaningful opacity (>= 24)
        border_mask = np.zeros((h, w), dtype=bool)
        border_mask[0, :] = True
        border_mask[-1, :] = True
        border_mask[:, 0] = True
        border_mask[:, -1] = True
        border_visible_px += int(np.count_nonzero(border_mask & (a >= 24)))

        pure_black_px += int(np.count_nonzero(vis & (r == 0) & (g == 0) & (b == 0)))

        max_rgb = np.maximum(np.maximum(r, g), b)
        glow_halo_px += int(np.count_nonzero((a > 0) & (a < 235) & (max_rgb >= 80)))

        if vis_cnt > 0:
            active_frames += 1
            white_px = int(
                np.count_nonzero((a >= 200) & (r >= 245) & (g >= 245) & (b >= 245))
            )
            white_ratios.append(float(white_px) / float(vis_cnt))
            energy = float(
                np.sum(
                    (a.astype(np.float32) / 255.0)
                    * (0.3 + 0.7 * (max_rgb.astype(np.float32) / 255.0))
                )
            )
        else:
            energy = 0.0
        energies.append(energy)

    if active_frames == 0 or total_visible_px == 0:
        return {
            "grade": "F",
            "judge_score": 0.0,
            "passed": False,
            "prescriptions": ["All frames are fully transparent; effect rendered zero pixels."],
            "metrics": {
                "frame_count": n_frames,
                "active_frames": 0,
                "total_visible_px": 0,
            },
        }

    border_clip_pct = (float(border_visible_px) / float(total_visible_px)) * 100.0
    pure_black_pct = (float(pure_black_px) / float(total_visible_px)) * 100.0
    mean_white_ratio = float(sum(white_ratios)) / float(len(white_ratios))
    glow_halo_ratio = float(glow_halo_px) / float(total_visible_px)
    has_glow_halo = glow_halo_px > 0 and glow_halo_ratio >= 0.015

    last_visible_px = int(np.count_nonzero(arrs[-1][:, :, 3] > 0))
    last_frame_empty = last_visible_px == 0

    nonzero_energies = [e for e in energies if e > 0.0]
    peak_energy = max(nonzero_energies) if nonzero_energies else 0.0
    nonzero_mean_energy = (
        float(sum(nonzero_energies)) / float(len(nonzero_energies))
        if nonzero_energies
        else 0.0
    )
    phase_contrast_ratio = (
        peak_energy / nonzero_mean_energy if nonzero_mean_energy > 1e-6 else 0.0
    )

    # Loop seam continuity metric
    loop_seam_mae = 0.0
    loop_seam_ratio = 1.0
    if n_frames >= 2:
        seam_diff = float(
            np.mean(np.abs(arrs[-1].astype(np.float32) - arrs[0].astype(np.float32)))
        )
        step_diffs = [
            float(
                np.mean(
                    np.abs(arrs[i + 1].astype(np.float32) - arrs[i].astype(np.float32))
                )
            )
            for i in range(n_frames - 1)
        ]
        mean_step = float(sum(step_diffs)) / float(len(step_diffs))
        loop_seam_mae = seam_diff
        loop_seam_ratio = seam_diff / max(0.5, mean_step)

    score = 100.0
    prescriptions: List[str] = []

    # 1. Border clip check
    if border_clip_pct > 0.5:
        penalty = min(25.0, (border_clip_pct - 0.5) * 3.0 + 4.0)
        score -= penalty
        prescriptions.append(
            f"Reduce effect radius or expand canvas padding; border_clip_pct={border_clip_pct:.2f}% exceeds 0.50%."
        )

    # 2. One-shot tail closure vs loop seam continuity
    if not loop:
        if not last_frame_empty:
            score -= 22.0
            prescriptions.append(
                f"One-shot effect must end cleanly with an empty final frame (t=duration); found {last_visible_px} visible pixels."
            )
    else:
        if n_frames >= 2 and loop_seam_ratio > 2.2 and loop_seam_mae > 3.5:
            penalty = min(22.0, (loop_seam_ratio - 2.0) * 8.0 + 4.0)
            score -= penalty
            prescriptions.append(
                f"Loop seam discontinuity detected (seam_ratio={loop_seam_ratio:.2f}, mae={loop_seam_mae:.2f}); wrap phase smoothly."
            )

    # 3. Zero #000000 pure black
    if pure_black_px > 0:
        penalty = min(25.0, 10.0 + pure_black_pct * 4.0)
        score -= penalty
        prescriptions.append(
            f"Eliminate #000000 pure black pixels ({pure_black_px} px, {pure_black_pct:.2f}%); clamp darkest ink >= (14, 12, 20)."
        )

    # 4. White-core discipline (<= 0.18)
    if mean_white_ratio > 0.18:
        penalty = min(25.0, (mean_white_ratio - 0.18) * 90.0 + 5.0)
        score -= penalty
        prescriptions.append(
            f"Reduce washed-out white core area (mean_white_ratio={mean_white_ratio:.3f} > 0.180)."
        )

    # 5. Dual-buffer glow halo presence
    if not has_glow_halo:
        score -= 15.0
        prescriptions.append(
            f"Add dual-buffer additive glow halo (glow_halo_ratio={glow_halo_ratio:.4f} < 0.015)."
        )

    # 6. Punchy phase contrast
    contrast_target = 1.15 if loop else 1.8
    if phase_contrast_ratio < contrast_target:
        penalty = min(20.0, (contrast_target - phase_contrast_ratio) * 18.0 + 4.0)
        score -= penalty
        prescriptions.append(
            f"Increase phase contrast so peak/nonzero_mean >= {contrast_target:.2f} (got {phase_contrast_ratio:.2f})."
        )

    score = max(0.0, min(100.0, round(score, 2)))
    if score >= 95.0 and not prescriptions:
        grade = "S"
    elif score >= 85.0:
        grade = "A"
    elif score >= 75.0:
        grade = "B"
    elif score >= 60.0:
        grade = "C"
    elif score >= 45.0:
        grade = "D"
    else:
        grade = "F"

    return {
        "grade": grade,
        "judge_score": score,
        "passed": score >= 85.0 and not prescriptions,
        "prescriptions": prescriptions,
        "metrics": {
            "frame_count": n_frames,
            "active_frames": active_frames,
            "total_visible_px": total_visible_px,
            "border_visible_px": border_visible_px,
            "border_clip_pct": round(border_clip_pct, 4),
            "last_frame_empty": last_frame_empty,
            "last_frame_visible_px": last_visible_px,
            "loop_seam_mae": round(loop_seam_mae, 4),
            "loop_seam_ratio": round(loop_seam_ratio, 4),
            "pure_black_px": pure_black_px,
            "pure_black_pct": round(pure_black_pct, 4),
            "mean_white_ratio": round(mean_white_ratio, 4),
            "glow_halo_px": glow_halo_px,
            "glow_halo_ratio": round(glow_halo_ratio, 4),
            "has_glow_halo": has_glow_halo,
            "peak_energy": round(peak_energy, 3),
            "nonzero_mean_energy": round(nonzero_mean_energy, 3),
            "phase_contrast_ratio": round(phase_contrast_ratio, 4),
        },
    }


def pack_spritesheet(
    frames_rgba: Sequence[Union[np.ndarray, Image.Image, PixelFXFrame]],
    cols: Optional[int] = None,
    pad: int = 0,
) -> Image.Image:
    """Pack a sequence of RGBA frames into a grid spritesheet PIL image."""
    if not frames_rgba:
        raise ValueError("Cannot pack empty frame sequence")
    arrs = [_to_rgba_array(f) for f in frames_rgba]
    h, w, _ = arrs[0].shape
    n = len(arrs)
    n_cols = int(cols) if cols is not None and cols > 0 else n
    n_rows = int(math.ceil(float(n) / float(n_cols)))
    p = max(0, int(pad))
    sheet = Image.new("RGBA", (n_cols * w + (n_cols - 1) * p, n_rows * h + (n_rows - 1) * p), (0, 0, 0, 0))
    for i, arr in enumerate(arrs):
        r = i // n_cols
        c = i % n_cols
        sheet.paste(Image.fromarray(arr, mode="RGBA"), (c * (w + p), r * (h + p)))
    return sheet


def save_animation(
    frames_rgba: Sequence[Union[np.ndarray, Image.Image, PixelFXFrame]],
    path: Union[str, Path],
    fps: int = 24,
    loop: int = 0,
) -> Path:
    """Save RGBA frames as animated WebP or GIF."""
    if not frames_rgba:
        raise ValueError("Cannot save empty animation")
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    imgs = [Image.fromarray(_to_rgba_array(f), mode="RGBA") for f in frames_rgba]
    duration_ms = max(16, int(round(1000.0 / float(max(1, fps)))))
    suffix = out_path.suffix.lower()
    if suffix == ".webp":
        imgs[0].save(
            out_path,
            format="WEBP",
            save_all=True,
            append_images=imgs[1:],
            duration=duration_ms,
            loop=loop,
            lossless=True,
        )
    else:
        imgs[0].save(
            out_path,
            format="GIF",
            save_all=True,
            append_images=imgs[1:],
            duration=duration_ms,
            loop=loop,
            disposal=2,
        )
    return out_path
