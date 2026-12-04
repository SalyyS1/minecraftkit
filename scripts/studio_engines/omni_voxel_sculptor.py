#!/usr/bin/env python3
"""3D-Pixel to 3D Blockbench Model Orthographic Carving and Greedy Decomposition Engine.

Sculpts organic curves, masks, plushies, totems, weapons, crowns, and staves directly
in discrete 3D voxel material space via:
1. Tri-View Orthographic Visual Hull Carving (Front XY, Side ZY, Top XZ) with material
   priority resolution (front > side > top).
2. Layered 3D-Pixel SDF, curve-tube, relief engraving, and surface painting on VoxelCanvas.
3. Exact 3D Greedy Rectangular Cuboid Decomposition yielding a mathematically disjoint
   partition (guaranteed 0 OBB interpenetrations and 0 coplanar Z-fights by construction).
4. Multi-Bone Partitioned Voxel Sculpting for articulated Blockbench bone animations.
5. Bleed-Safe UV Packing with 1px gutter padding and continuous 3D Voxel Ambient Occlusion
   over albedo-preserving Oklab ramps (omni_pixelpack.OklabPaletteEngine).
6. Automatic vanilla Minecraft 3D JSON normalization into [-16, 32] with corpus-calibrated
   display transforms and crisp 3-panel 2D Tri-View Pixel Blueprint PNG generation.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import time
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw

import omni_bb_renderer as obr
import omni_blockbench_studio as obs
import omni_corpus as oc
import omni_model_judge as omj
import omni_pixelpack as pp


NAMESPACE = "omnisamp"
DEFAULT_STAGE_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v54_voxel3d"
)

# Extra voxel-sculptor materials merged on top of obs.STUDIO_MATERIAL_DEFS.
# Format: (hex_col, metallic, emissive, surface_mode, border_mode, surface_grain)
VOXEL_MATERIAL_DEFS: Dict[str, Tuple[str, bool, bool, str, str, str]] = {
    "porcelain_white": ("#FBF9F5", False, False, "snow_fur", "borderless", "fur_tuft"),
    "snow_plush": ("#FCF9F6", False, False, "snow_fur", "borderless", "fur_tuft"),
    "blush_pink": ("#F8B2C4", False, False, "organic_skin", "borderless", "fur_tuft"),
    "carrot_orange": ("#F27922", False, False, "cloth_vibrant", "borderless", "fur_tuft"),
    "carrot_shade": ("#C95414", False, False, "cloth_vibrant", "borderless", "fur_tuft"),
    "jade_deep": ("#0E8664", False, False, "crystal_translucent", "borderless", "crystal_facet"),
    "jade_bright": ("#2CD49E", False, False, "crystal_translucent", "borderless", "crystal_facet"),
    "moon_silver": ("#DCE8FA", True, False, "metal_bright", "borderless", "metal_brushed"),
    "celestial_navy": ("#1F2A56", True, False, "metal_dark", "borderless", "metal_brushed"),
    "sapphire_glow": ("#4AB8FF", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "dark_walnut": ("#523420", False, False, "wood_organic", "borderless", "wood_plank"),
    "ruby_gem": ("#E82A4C", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "emerald_gem": ("#22DE8C", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "obsidian_ink": ("#202330", False, False, "metal_dark", "borderless", "stone_chisel"),
    "gold_filigree": ("#F6C544", True, False, "metal_bright", "borderless", "metal_brushed"),
    "brass_forged": ("#CA9640", True, False, "metal_bright", "borderless", "metal_brushed"),
    "crimson_silk": ("#D82E3A", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
}

# Corpus-calibrated display transforms for masks, crowns, plushies, totems, and weapons.
HEAD_MASK_DISPLAY_TRANSFORMS: Dict[str, Dict[str, List[float]]] = {
    "thirdperson_righthand": {"rotation": [25.0, 15.0, 0.0], "translation": [0.0, 2.0, 0.5], "scale": [0.55, 0.55, 0.55]},
    "thirdperson_lefthand": {"rotation": [25.0, 15.0, 0.0], "translation": [0.0, 2.0, 0.5], "scale": [0.55, 0.55, 0.55]},
    "firstperson_righthand": {"rotation": [0.0, 20.0, 0.0], "translation": [1.0, 2.5, 0.0], "scale": [0.5, 0.5, 0.5]},
    "firstperson_lefthand": {"rotation": [0.0, 20.0, 0.0], "translation": [1.0, 2.5, 0.0], "scale": [0.5, 0.5, 0.5]},
    "gui": {"rotation": [18.0, 148.0, 0.0], "translation": [0.0, -0.5, 0.0], "scale": [0.72, 0.72, 0.72]},
    "ground": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, 3.5, 0.0], "scale": [0.55, 0.55, 0.55]},
    "head": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, 1.5, -5.25], "scale": [1.02, 1.02, 1.02]},
    "fixed": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, 0.0, -1.5], "scale": [1.15, 1.15, 1.15]},
}

HEAD_CROWN_DISPLAY_TRANSFORMS: Dict[str, Dict[str, List[float]]] = {
    "thirdperson_righthand": {"rotation": [45.0, 35.0, 0.0], "translation": [0.0, 2.25, 0.0], "scale": [0.5, 0.5, 0.5]},
    "thirdperson_lefthand": {"rotation": [45.0, 35.0, 0.0], "translation": [0.0, 2.25, 0.0], "scale": [0.5, 0.5, 0.5]},
    "firstperson_righthand": {"rotation": [0.0, 35.0, 0.0], "translation": [1.0, 3.0, 0.0], "scale": [0.5, 0.5, 0.5]},
    "firstperson_lefthand": {"rotation": [0.0, 35.0, 0.0], "translation": [1.0, 3.0, 0.0], "scale": [0.5, 0.5, 0.5]},
    "gui": {"rotation": [24.0, 140.0, 0.0], "translation": [0.0, -0.75, 0.0], "scale": [0.7, 0.7, 0.7]},
    "ground": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, 3.5, 0.0], "scale": [0.52, 0.52, 0.52]},
    "head": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, 7.25, 0.0], "scale": [0.96, 0.96, 0.96]},
    "fixed": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, -0.5, 0.0], "scale": [1.1, 1.1, 1.1]},
}

PLUSHIE_FIXED_DISPLAY_TRANSFORMS: Dict[str, Dict[str, List[float]]] = {
    "thirdperson_righthand": {"rotation": [25.0, 20.0, 0.0], "translation": [0.0, 2.5, 0.5], "scale": [0.52, 0.52, 0.52]},
    "thirdperson_lefthand": {"rotation": [25.0, 20.0, 0.0], "translation": [0.0, 2.5, 0.5], "scale": [0.52, 0.52, 0.52]},
    "firstperson_righthand": {"rotation": [0.0, 25.0, 0.0], "translation": [1.0, 2.5, 0.0], "scale": [0.48, 0.48, 0.48]},
    "firstperson_lefthand": {"rotation": [0.0, 25.0, 0.0], "translation": [1.0, 2.5, 0.0], "scale": [0.48, 0.48, 0.48]},
    "gui": {"rotation": [22.0, 145.0, 0.0], "translation": [0.0, -1.0, 0.0], "scale": [0.68, 0.68, 0.68]},
    "ground": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, 3.0, 0.0], "scale": [0.52, 0.52, 0.52]},
    "fixed": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, -1.0, 0.0], "scale": [1.25, 1.25, 1.25]},
    "head": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, 10.5, 0.0], "scale": [0.85, 0.85, 0.85]},
}


# ---------------------------------------------------------------------------
# 1. Core 3D-Pixel Data Structures: GreedyCuboid and VoxelCanvas
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GreedyCuboid:
    """Axis-aligned cuboid in half-open integer voxel coordinates [x0, x1) x [y0, y1) x [z0, z1)."""

    x0: int
    y0: int
    z0: int
    x1: int
    y1: int
    z1: int
    material: str

    @property
    def vx(self) -> int:
        return self.x1 - self.x0

    @property
    def vy(self) -> int:
        return self.y1 - self.y0

    @property
    def vz(self) -> int:
        return self.z1 - self.z0

    @property
    def volume(self) -> int:
        return self.vx * self.vy * self.vz


class VoxelCanvas:
    """Discrete 3D voxel material grid with SDF, curve, carving, and surface-painting brushes.

    Coordinate convention (matching Blockbench / Minecraft):
      x in [0, width):  left-to-right (-X to +X)
      y in [0, height): bottom-to-top (0 to +Y)
      z in [0, depth):  front-to-back (-Z North front to +Z South back)
    """

    def __init__(self, width: int, height: int, depth: int) -> None:
        if width <= 0 or height <= 0 or depth <= 0:
            raise ValueError(f"VoxelCanvas dimensions must be positive, got {(width, height, depth)}")
        self.width = int(width)
        self.height = int(height)
        self.depth = int(depth)
        self.grid = np.zeros((self.width, self.height, self.depth), dtype=np.int16)
        self._mat_to_id: Dict[str, int] = {}
        self._id_to_mat: List[Optional[str]] = [None]

    def _intern(self, material: Optional[str]) -> int:
        if material is None:
            return 0
        mid = self._mat_to_id.get(material)
        if mid is None:
            mid = len(self._id_to_mat)
            self._mat_to_id[material] = mid
            self._id_to_mat.append(material)
        return mid

    def material_for_id(self, mat_id: int) -> Optional[str]:
        if mat_id <= 0 or mat_id >= len(self._id_to_mat):
            return None
        return self._id_to_mat[mat_id]

    def in_bounds(self, x: int, y: int, z: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height and 0 <= z < self.depth

    def set(self, x: int, y: int, z: int, material: Optional[str]) -> None:
        if self.in_bounds(x, y, z):
            self.grid[x, y, z] = self._intern(material)

    def get(self, x: int, y: int, z: int) -> Optional[str]:
        if not self.in_bounds(x, y, z):
            return None
        return self.material_for_id(int(self.grid[x, y, z]))

    def is_occupied(self, x: int, y: int, z: int) -> bool:
        if not self.in_bounds(x, y, z):
            return False
        return bool(self.grid[x, y, z] > 0)

    def clear(self, x: int, y: int, z: int) -> None:
        if self.in_bounds(x, y, z):
            self.grid[x, y, z] = 0

    def clone(self) -> "VoxelCanvas":
        out = VoxelCanvas(self.width, self.height, self.depth)
        out.grid = self.grid.copy()
        out._mat_to_id = dict(self._mat_to_id)
        out._id_to_mat = list(self._id_to_mat)
        return out

    def voxel_count(self) -> int:
        return int(np.count_nonzero(self.grid > 0))

    def occupied_mask(self) -> np.ndarray:
        return self.grid > 0

    def materials_used(self) -> List[str]:
        present = set(int(v) for v in np.unique(self.grid) if int(v) > 0)
        return [self._id_to_mat[i] for i in sorted(present) if self._id_to_mat[i] is not None]

    def bounds(self) -> Optional[Tuple[int, int, int, int, int, int]]:
        coords = np.argwhere(self.grid > 0)
        if coords.size == 0:
            return None
        mins = coords.min(axis=0)
        maxs = coords.max(axis=0) + 1
        return (int(mins[0]), int(mins[1]), int(mins[2]), int(maxs[0]), int(maxs[1]), int(maxs[2]))

    def fill_box(
        self,
        x0: int,
        y0: int,
        z0: int,
        x1: int,
        y1: int,
        z1: int,
        material: Optional[str],
        only_empty: bool = False,
    ) -> None:
        ix0 = max(0, min(self.width, int(x0)))
        iy0 = max(0, min(self.height, int(y0)))
        iz0 = max(0, min(self.depth, int(z0)))
        ix1 = max(0, min(self.width, int(x1)))
        iy1 = max(0, min(self.height, int(y1)))
        iz1 = max(0, min(self.depth, int(z1)))
        if ix1 <= ix0 or iy1 <= iy0 or iz1 <= iz0:
            return
        mid = self._intern(material)
        if only_empty:
            sub = self.grid[ix0:ix1, iy0:iy1, iz0:iz1]
            sub[sub == 0] = mid
        else:
            self.grid[ix0:ix1, iy0:iy1, iz0:iz1] = mid

    def carve_box(self, x0: int, y0: int, z0: int, x1: int, y1: int, z1: int) -> None:
        self.fill_box(x0, y0, z0, x1, y1, z1, None)

    def fill_ellipsoid(
        self,
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        material: Optional[str],
        hollow_thickness: float = 0.0,
        mirror_x: bool = False,
        only_empty: bool = False,
    ) -> None:
        if rx <= 0.0 or ry <= 0.0 or rz <= 0.0:
            return
        centers_x = [cx]
        if mirror_x:
            mx = (self.width - 1) - cx
            if abs(mx - cx) > 1e-4:
                centers_x.append(mx)
        mid = self._intern(material)
        for cur_cx in centers_x:
            x0 = max(0, int(math.floor(cur_cx - rx - 0.5)))
            x1 = min(self.width, int(math.ceil(cur_cx + rx + 1.5)))
            y0 = max(0, int(math.floor(cy - ry - 0.5)))
            y1 = min(self.height, int(math.ceil(cy + ry + 1.5)))
            z0 = max(0, int(math.floor(cz - rz - 0.5)))
            z1 = min(self.depth, int(math.ceil(cz + rz + 1.5)))
            if x1 <= x0 or y1 <= y0 or z1 <= z0:
                continue
            xs = (np.arange(x0, x1, dtype=np.float64) + 0.5 - cur_cx) / rx
            ys = (np.arange(y0, y1, dtype=np.float64) + 0.5 - cy) / ry
            zs = (np.arange(z0, z1, dtype=np.float64) + 0.5 - cz) / rz
            d2 = xs[:, None, None] ** 2 + ys[None, :, None] ** 2 + zs[None, None, :] ** 2
            mask = d2 <= 1.0
            if hollow_thickness > 0.0:
                irx = max(0.01, rx - hollow_thickness)
                iry = max(0.01, ry - hollow_thickness)
                irz = max(0.01, rz - hollow_thickness)
                ixs = (np.arange(x0, x1, dtype=np.float64) + 0.5 - cur_cx) / irx
                iys = (np.arange(y0, y1, dtype=np.float64) + 0.5 - cy) / iry
                izs = (np.arange(z0, z1, dtype=np.float64) + 0.5 - cz) / irz
                id2 = ixs[:, None, None] ** 2 + iys[None, :, None] ** 2 + izs[None, None, :] ** 2
                mask = mask & (id2 >= 1.0)
            sub = self.grid[x0:x1, y0:y1, z0:z1]
            if only_empty:
                mask = mask & (sub == 0)
            sub[mask] = mid

    def carve_ellipsoid(
        self,
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        mirror_x: bool = False,
    ) -> None:
        self.fill_ellipsoid(cx, cy, cz, rx, ry, rz, None, mirror_x=mirror_x)

    def fill_cylinder(
        self,
        cx: float,
        cz: float,
        y0: int,
        y1: int,
        rx: float,
        rz: float,
        material: Optional[str],
        r_top_scale: float = 1.0,
        hollow_thickness: float = 0.0,
        only_empty: bool = False,
    ) -> None:
        iy0 = max(0, int(y0))
        iy1 = min(self.height, int(y1))
        if iy1 <= iy0 or rx <= 0.0 or rz <= 0.0:
            return
        mid = self._intern(material)
        span = max(1.0, float(iy1 - iy0 - 1))
        for y in range(iy0, iy1):
            t = float(y - iy0) / span
            sc = 1.0 + (r_top_scale - 1.0) * t
            cur_rx = max(0.25, rx * sc)
            cur_rz = max(0.25, rz * sc)
            x0 = max(0, int(math.floor(cx - cur_rx - 0.5)))
            x1 = min(self.width, int(math.ceil(cx + cur_rx + 1.5)))
            z0 = max(0, int(math.floor(cz - cur_rz - 0.5)))
            z1 = min(self.depth, int(math.ceil(cz + cur_rz + 1.5)))
            if x1 <= x0 or z1 <= z0:
                continue
            xs = (np.arange(x0, x1, dtype=np.float64) + 0.5 - cx) / cur_rx
            zs = (np.arange(z0, z1, dtype=np.float64) + 0.5 - cz) / cur_rz
            d2 = xs[:, None] ** 2 + zs[None, :] ** 2
            mask = d2 <= 1.0
            if hollow_thickness > 0.0:
                irx = max(0.01, cur_rx - hollow_thickness)
                irz = max(0.01, cur_rz - hollow_thickness)
                ixs = (np.arange(x0, x1, dtype=np.float64) + 0.5 - cx) / irx
                izs = (np.arange(z0, z1, dtype=np.float64) + 0.5 - cz) / irz
                mask = mask & ((ixs[:, None] ** 2 + izs[None, :] ** 2) >= 1.0)
            sub = self.grid[x0:x1, y, z0:z1]
            if only_empty:
                mask = mask & (sub == 0)
            sub[mask] = mid

    def fill_torus(
        self,
        cx: float,
        cy: float,
        cz: float,
        major_r: float,
        minor_r: float,
        material: Optional[str],
        axis: str = "y",
    ) -> None:
        mid = self._intern(material)
        r_ext = major_r + minor_r + 1.0
        x0 = max(0, int(math.floor(cx - r_ext)))
        x1 = min(self.width, int(math.ceil(cx + r_ext + 1.0)))
        y0 = max(0, int(math.floor(cy - r_ext)))
        y1 = min(self.height, int(math.ceil(cy + r_ext + 1.0)))
        z0 = max(0, int(math.floor(cz - r_ext)))
        z1 = min(self.depth, int(math.ceil(cz + r_ext + 1.0)))
        if x1 <= x0 or y1 <= y0 or z1 <= z0:
            return
        dx = np.arange(x0, x1, dtype=np.float64)[:, None, None] + 0.5 - cx
        dy = np.arange(y0, y1, dtype=np.float64)[None, :, None] + 0.5 - cy
        dz = np.arange(z0, z1, dtype=np.float64)[None, None, :] + 0.5 - cz
        if axis == "y":
            q = np.sqrt(dx * dx + dz * dz) - major_r
            dist2 = q * q + dy * dy
        elif axis == "z":
            q = np.sqrt(dx * dx + dy * dy) - major_r
            dist2 = q * q + dz * dz
        else:
            q = np.sqrt(dy * dy + dz * dz) - major_r
            dist2 = q * q + dx * dx
        mask = dist2 <= (minor_r * minor_r)
        self.grid[x0:x1, y0:y1, z0:z1][mask] = mid

    def fill_curve_tube(
        self,
        points: Sequence[Tuple[float, float, float]],
        radius: float,
        material: Optional[str],
        radius_end: Optional[float] = None,
        steps_per_seg: int = 16,
        z_scale: float = 1.0,
        only_empty: bool = False,
    ) -> None:
        """Sweep a smooth tapered 3D tube along a polyline of control points."""
        if len(points) < 2:
            return
        r_end = radius if radius_end is None else float(radius_end)
        total_segs = len(points) - 1
        for seg_idx in range(total_segs):
            p0 = points[seg_idx]
            p1 = points[seg_idx + 1]
            for s in range(steps_per_seg + 1):
                local_t = float(s) / float(steps_per_seg)
                glob_t = (seg_idx + local_t) / float(total_segs)
                px = p0[0] + (p1[0] - p0[0]) * local_t
                py = p0[1] + (p1[1] - p0[1]) * local_t
                pz = p0[2] + (p1[2] - p0[2]) * local_t
                r = radius + (r_end - radius) * glob_t
                rz = max(0.45, r * z_scale)
                self.fill_ellipsoid(px, py, pz, r, r, rz, material, only_empty=only_empty)

    def fill_sdf(
        self,
        predicate: Callable[[float, float, float], bool],
        material: Optional[str],
        bounds: Optional[Tuple[int, int, int, int, int, int]] = None,
        only_empty: bool = False,
        only_occupied: bool = False,
    ) -> None:
        if bounds is None:
            x0, y0, z0, x1, y1, z1 = 0, 0, 0, self.width, self.height, self.depth
        else:
            x0 = max(0, int(bounds[0]))
            y0 = max(0, int(bounds[1]))
            z0 = max(0, int(bounds[2]))
            x1 = min(self.width, int(bounds[3]))
            y1 = min(self.height, int(bounds[4]))
            z1 = min(self.depth, int(bounds[5]))
        mid = self._intern(material)
        for x in range(x0, x1):
            fx = x + 0.5
            for y in range(y0, y1):
                fy = y + 0.5
                for z in range(z0, z1):
                    cur = int(self.grid[x, y, z])
                    if only_empty and cur != 0:
                        continue
                    if only_occupied and cur == 0:
                        continue
                    if predicate(fx, fy, z + 0.5):
                        self.grid[x, y, z] = mid

    def exterior_mask(self) -> np.ndarray:
        """Return boolean mask of occupied voxels that have at least one empty 6-neighbor."""
        occ = self.grid > 0
        padded = np.pad(occ, 1, mode="constant", constant_values=False)
        interior = (
            padded[:-2, 1:-1, 1:-1]
            & padded[2:, 1:-1, 1:-1]
            & padded[1:-1, :-2, 1:-1]
            & padded[1:-1, 2:, 1:-1]
            & padded[1:-1, 1:-1, :-2]
            & padded[1:-1, 1:-1, 2:]
        )
        return occ & (~interior)

    def paint_surface(
        self,
        predicate: Callable[[float, float, float], bool],
        material: str,
        face_filter: Optional[str] = None,
    ) -> None:
        """Recolor exterior surface voxels matching predicate without altering silhouette."""
        ext = self.exterior_mask()
        mid = self._intern(material)
        coords = np.argwhere(ext)
        for x, y, z in coords:
            ix, iy, iz = int(x), int(y), int(z)
            if face_filter == "front" and iz > 0 and self.grid[ix, iy, iz - 1] > 0:
                continue
            if face_filter == "back" and iz + 1 < self.depth and self.grid[ix, iy, iz + 1] > 0:
                continue
            if face_filter == "top" and iy + 1 < self.height and self.grid[ix, iy + 1, iz] > 0:
                continue
            if predicate(ix + 0.5, iy + 0.5, iz + 0.5):
                self.grid[ix, iy, iz] = mid

    def engrave_relief(
        self,
        predicate: Callable[[float, float, float], bool],
        depth: int = 1,
        back_material: Optional[str] = None,
    ) -> None:
        """Carve shallow front-facing recessed grooves/eye holes and optionally tint backing."""
        ext = self.exterior_mask()
        to_clear: List[Tuple[int, int, int]] = []
        for x, y, z in np.argwhere(ext):
            ix, iy, iz = int(x), int(y), int(z)
            if iz > 0 and self.grid[ix, iy, iz - 1] > 0:
                continue
            if predicate(ix + 0.5, iy + 0.5, iz + 0.5):
                for dz in range(max(1, int(depth))):
                    if iz + dz < self.depth:
                        to_clear.append((ix, iy, iz + dz))
        for ix, iy, iz in to_clear:
            self.grid[ix, iy, iz] = 0
        if back_material is not None:
            mid = self._intern(back_material)
            for ix, iy, iz in to_clear:
                bz = iz + 1
                if bz < self.depth and self.grid[ix, iy, bz] > 0:
                    self.grid[ix, iy, bz] = mid

    def mirror_x(self, src_side: str = "low") -> None:
        """Mirror voxels across the X center plane for exact bilateral symmetry."""
        half = self.width // 2
        if src_side == "low":
            for x in range(half):
                self.grid[self.width - 1 - x, :, :] = self.grid[x, :, :]
        else:
            for x in range(half):
                self.grid[x, :, :] = self.grid[self.width - 1 - x, :, :]

    def subtract_mask(self, reserved_mask: np.ndarray) -> None:
        """Clear any voxel already claimed by another bone to guarantee 0 rest-pose overlap."""
        self.grid[reserved_mask] = 0

    def to_triview_projections(
        self,
    ) -> Tuple[List[List[Optional[str]]], List[List[Optional[str]]], List[List[Optional[str]]]]:
        """Project the 3D canvas onto Front (XY), Side (ZY), and Top (XZ) 2D material grids.

        - front_grid[row][col]: H x W, row 0 = top (y=H-1), col 0 = left when viewed from -Z (x=W-1 -> 0).
        - side_grid[row][col]:  H x D, row 0 = top (y=H-1), col 0 = front (z=0 -> D-1).
        - top_grid[row][col]:   D x W, row 0 = front (z=0), col 0 = left when viewed from -Z (x=W-1 -> 0).
        """
        w, h, d = self.width, self.height, self.depth
        front: List[List[Optional[str]]] = [[None for _ in range(w)] for _ in range(h)]
        side: List[List[Optional[str]]] = [[None for _ in range(d)] for _ in range(h)]
        top: List[List[Optional[str]]] = [[None for _ in range(w)] for _ in range(d)]

        # Front (XY): look from -Z toward +Z; x mirrored so viewer-left matches 3D camera at yaw=0
        for y in range(h):
            row = h - 1 - y
            for x in range(w):
                col = w - 1 - x
                for z in range(d):
                    mid = int(self.grid[x, y, z])
                    if mid > 0:
                        front[row][col] = self._id_to_mat[mid]
                        break

        # Side (ZY): look from -X toward +X; front (-Z) on left, back (+Z) on right
        for y in range(h):
            row = h - 1 - y
            for z in range(d):
                for x in range(w):
                    mid = int(self.grid[x, y, z])
                    if mid > 0:
                        side[row][z] = self._id_to_mat[mid]
                        break

        # Top (XZ): look from +Y down toward -Y
        for z in range(d):
            for x in range(w):
                col = w - 1 - x
                for y in range(h - 1, -1, -1):
                    mid = int(self.grid[x, y, z])
                    if mid > 0:
                        top[z][col] = self._id_to_mat[mid]
                        break

        return front, side, top


# ---------------------------------------------------------------------------
# 2. Tri-View Orthographic Visual Hull Carving
# ---------------------------------------------------------------------------


def parse_pixel_blueprint(
    rows: Sequence[str],
    legend: Mapping[str, Optional[str]],
) -> List[List[Optional[str]]]:
    """Convert ASCII pixel-art blueprint rows and a symbol legend into a 2D material grid."""
    if not rows:
        raise ValueError("Blueprint rows must be non-empty")
    width = len(rows[0])
    out: List[List[Optional[str]]] = []
    for r_idx, line in enumerate(rows):
        if len(line) != width:
            raise ValueError(f"Blueprint row {r_idx} width {len(line)} != expected {width}")
        row_mats: List[Optional[str]] = []
        for ch in line:
            if ch in (".", " "):
                row_mats.append(None)
            elif ch == "*":
                row_mats.append("*")
            elif ch in legend:
                row_mats.append(legend[ch])
            else:
                raise KeyError(f"Unknown blueprint symbol '{ch}' at row {r_idx}")
        out.append(row_mats)
    return out


def carve_from_triview_blueprints(
    front_grid: Sequence[Sequence[Optional[str]]],
    side_grid: Sequence[Sequence[Optional[str]]],
    top_grid: Sequence[Sequence[Optional[str]]],
    priority: Tuple[str, str, str] = ("front", "side", "top"),
) -> VoxelCanvas:
    """Compute exact 3D Visual Hull intersection from Front (XY), Side (ZY), and Top (XZ) grids.

    Grid layouts:
      front_grid: H x W (row 0 = top y=H-1, col 0 = x=0..W-1)
      side_grid:  H x D (row 0 = top y=H-1, col 0 = front z=0..D-1)
      top_grid:   D x W (row 0 = front z=0..D-1, col 0 = x=0..W-1)

    A voxel (x, y, z) is occupied iff all three orthographic projections are non-empty.
    Material resolution follows `priority` (default: front > side > top).
    A wildcard token '*' counts as occupied and defers material selection to the next view.
    """
    h = len(front_grid)
    if h == 0 or len(side_grid) != h:
        raise ValueError(f"Front height ({h}) must match side height ({len(side_grid)}) and be > 0")
    w = len(front_grid[0])
    d = len(side_grid[0])
    if w == 0 or d == 0:
        raise ValueError(f"Blueprint width ({w}) and depth ({d}) must be > 0")
    if len(top_grid) != d or any(len(r) != w for r in top_grid):
        raise ValueError(f"Top grid must be D x W ({d} x {w})")
    if any(len(r) != w for r in front_grid):
        raise ValueError("Front grid rows must all have uniform width")
    if any(len(r) != d for r in side_grid):
        raise ValueError("Side grid rows must all have uniform depth")

    canvas = VoxelCanvas(w, h, d)
    for y in range(h):
        row_y = h - 1 - y
        f_row = front_grid[row_y]
        s_row = side_grid[row_y]
        for z in range(d):
            s_mat = s_row[z]
            if s_mat is None:
                continue
            t_row = top_grid[z]
            for x in range(w):
                f_mat = f_row[x]
                if f_mat is None:
                    continue
                t_mat = t_row[x]
                if t_mat is None:
                    continue
                views_map = {"front": f_mat, "side": s_mat, "top": t_mat}
                chosen: Optional[str] = None
                for vname in priority:
                    cand = views_map.get(vname)
                    if cand is not None and cand != "*":
                        chosen = cand
                        break
                if chosen is None:
                    chosen = "stone"
                canvas.set(x, y, z, chosen)
    return canvas


# ---------------------------------------------------------------------------
# 3. Exact 3D Greedy Rectangular Cuboid Decomposition
# ---------------------------------------------------------------------------


def _expand_cuboid_order(
    grid: np.ndarray,
    visited: np.ndarray,
    x0: int,
    y0: int,
    z0: int,
    mat_id: int,
    order: Tuple[int, int, int],
) -> Tuple[int, int, int]:
    """Expand maximally from (x0, y0, z0) along the given 3-axis priority permutation."""
    w, h, d = grid.shape
    bounds = [x0 + 1, y0 + 1, z0 + 1]
    limits = [w, h, d]
    starts = [x0, y0, z0]

    for axis in order:
        while bounds[axis] < limits[axis]:
            nxt = bounds[axis]
            if axis == 0:
                sl_g = grid[nxt, starts[1]:bounds[1], starts[2]:bounds[2]]
                sl_v = visited[nxt, starts[1]:bounds[1], starts[2]:bounds[2]]
            elif axis == 1:
                sl_g = grid[starts[0]:bounds[0], nxt, starts[2]:bounds[2]]
                sl_v = visited[starts[0]:bounds[0], nxt, starts[2]:bounds[2]]
            else:
                sl_g = grid[starts[0]:bounds[0], starts[1]:bounds[1], nxt]
                sl_v = visited[starts[0]:bounds[0], starts[1]:bounds[1], nxt]
            if bool(np.all((sl_g == mat_id) & (~sl_v))):
                bounds[axis] = nxt + 1
            else:
                break
    return bounds[0], bounds[1], bounds[2]


_AXIS_ORDERS: Tuple[Tuple[int, int, int], ...] = (
    (0, 2, 1),
    (0, 1, 2),
    (1, 0, 2),
    (1, 2, 0),
    (2, 0, 1),
    (2, 1, 0),
)


def greedy_decompose_voxels(
    voxel_grid: Union[VoxelCanvas, np.ndarray, Sequence[Sequence[Sequence[Optional[str]]]]],
) -> List[GreedyCuboid]:
    """Decompose a 3D voxel material grid into an exact disjoint set of maximal cuboids.

    Mathematical guarantee:
      - Every occupied voxel belongs to EXACTLY ONE GreedyCuboid.
      - Every empty voxel belongs to ZERO GreedyCuboids.
      - Cuboids are pairwise disjoint -> 0 OBB interpenetrations and 0 coplanar Z-fights.
    """
    if isinstance(voxel_grid, VoxelCanvas):
        canvas = voxel_grid
    else:
        arr = np.asarray(voxel_grid, dtype=object)
        if arr.ndim != 3:
            raise ValueError(f"Expected 3D voxel grid, got ndim={arr.ndim}")
        w, h, d = arr.shape
        canvas = VoxelCanvas(w, h, d)
        for x in range(w):
            for y in range(h):
                for z in range(d):
                    val = arr[x, y, z]
                    if val is not None and val != "" and val != 0:
                        canvas.set(x, y, z, str(val))

    grid = canvas.grid
    w, h, d = grid.shape
    visited = grid == 0
    cuboids: List[GreedyCuboid] = []

    for y in range(h):
        for z in range(d):
            for x in range(w):
                if visited[x, y, z]:
                    continue
                mat_id = int(grid[x, y, z])
                best_vol = 0
                best_end = (x + 1, y + 1, z + 1)
                for order in _AXIS_ORDERS:
                    x1, y1, z1 = _expand_cuboid_order(grid, visited, x, y, z, mat_id, order)
                    vol = (x1 - x) * (y1 - y) * (z1 - z)
                    if vol > best_vol:
                        best_vol = vol
                        best_end = (x1, y1, z1)
                bx1, by1, bz1 = best_end
                visited[x:bx1, y:by1, z:bz1] = True
                mat_name = canvas.material_for_id(mat_id) or "stone"
                cuboids.append(GreedyCuboid(x, y, z, bx1, by1, bz1, mat_name))

    return cuboids


# ---------------------------------------------------------------------------
# 4. Bleed-Safe 1px-Gutter UV Packing and Continuous 3D Voxel Oklab Painter
# ---------------------------------------------------------------------------


@dataclass
class BoneVoxelPart:
    """One articulated bone's voxel canvas and rig hierarchy metadata."""

    bone_name: str
    canvas: VoxelCanvas
    pivot_voxel: Tuple[float, float, float]
    parent: Optional[str] = "root"
    color_idx: int = 0
    rotation: Tuple[float, float, float] = (0.0, 0.0, 0.0)


@dataclass
class _VoxelCubeMeta:
    cuboid: GreedyCuboid
    canvas: VoxelCanvas
    global_canvas: VoxelCanvas
    texels_per_voxel: int
    bone_name: str


class VoxelStudioAssembler(obs.StudioAssembler):
    """Blockbench assembler specialized for 3D-pixel sculpted models.

    Features:
      - Exact uniform texel density (1:1 square texels per voxel face).
      - 1px UV gutter padding around every face island (zero UV_BLEED_RISK) with
        1px edge-texel bleed replication for mipmap-safe OpenGL sampling.
      - Continuous 3D Voxel Ambient Occlusion + global directional lighting computed
        from world voxel coordinates so adjacent greedy cuboids shade continuously.
      - Albedo-preserving Oklab ramps via omni_pixelpack.OklabPaletteEngine.
    """

    def __init__(
        self,
        model_name: str,
        theme: str = "volcanic_obsidian",
        namespace: str = NAMESPACE,
        palette_override: Optional[Mapping[str, str]] = None,
        accent_material: str = "gold_filigree",
        gem_material: str = "sapphire_glow",
        texels_per_voxel: int = 2,
        uv_gutter_px: int = 1,
        force_square_atlas: bool = True,
    ) -> None:
        super().__init__(
            model_name=model_name,
            theme=theme,
            resolution=None,
            palette_engine=pp.OklabPaletteEngine(),
            namespace=namespace,
            palette_override=palette_override,
            accent_material=accent_material,
            gem_material=gem_material,
            force_square_atlas=force_square_atlas,
        )
        self.texels_per_voxel = max(1, int(texels_per_voxel))
        self.uv_gutter_px = max(1, int(uv_gutter_px))
        self._voxel_meta_by_uuid: Dict[str, _VoxelCubeMeta] = {}

    def _build_studio_ramps(
        self,
    ) -> Tuple[
        Dict[str, List[Tuple[int, int, int]]],
        set[str],
        Dict[str, Tuple[str, str]],
    ]:
        ramps, emissive_set, surface_meta = super()._build_studio_ramps()
        for mat_name, (hex_col, metallic, emissive, surface_mode, border_mode, surface_grain) in VOXEL_MATERIAL_DEFS.items():
            eff_hex = self.palette_override.get(mat_name, hex_col)
            ramps[mat_name] = self.engine.build_voxel_ramp_8(
                eff_hex,
                metallic=metallic,
                emissive=emissive,
                surface_mode=surface_mode,
            )
            surface_meta[mat_name] = (border_mode, surface_grain)
            if emissive:
                emissive_set.add(mat_name)
        return ramps, emissive_set, surface_meta

    def register_voxel_cube_meta(
        self,
        cube_uuid: str,
        cuboid: GreedyCuboid,
        canvas: VoxelCanvas,
        global_canvas: VoxelCanvas,
        bone_name: str,
    ) -> None:
        self._voxel_meta_by_uuid[cube_uuid] = _VoxelCubeMeta(
            cuboid=cuboid,
            canvas=canvas,
            global_canvas=global_canvas,
            texels_per_voxel=self.texels_per_voxel,
            bone_name=bone_name,
        )

    @staticmethod
    def _voxel_coord_for_face_texel(
        cuboid: GreedyCuboid,
        face_name: str,
        u_vox: int,
        v_vox: int,
    ) -> Tuple[int, int, int, Tuple[int, int, int]]:
        """Map face-local voxel offset (u_vox, v_vox) to (vx, vy, vz, normal) matching _face_corners_ccw."""
        if face_name == "north":
            vx = cuboid.x1 - 1 - u_vox
            vy = cuboid.y1 - 1 - v_vox
            vz = cuboid.z0
            return vx, vy, vz, (0, 0, -1)
        if face_name == "south":
            vx = cuboid.x0 + u_vox
            vy = cuboid.y1 - 1 - v_vox
            vz = cuboid.z1 - 1
            return vx, vy, vz, (0, 0, 1)
        if face_name == "east":
            vx = cuboid.x1 - 1
            vy = cuboid.y1 - 1 - v_vox
            vz = cuboid.z1 - 1 - u_vox
            return vx, vy, vz, (1, 0, 0)
        if face_name == "west":
            vx = cuboid.x0
            vy = cuboid.y1 - 1 - v_vox
            vz = cuboid.z0 + u_vox
            return vx, vy, vz, (-1, 0, 0)
        if face_name == "up":
            vx = cuboid.x0 + u_vox
            vy = cuboid.y1 - 1
            vz = cuboid.z0 + v_vox
            return vx, vy, vz, (0, 1, 0)
        # down
        vx = cuboid.x0 + u_vox
        vy = cuboid.y0
        vz = cuboid.z1 - 1 - v_vox
        return vx, vy, vz, (0, -1, 0)

    @staticmethod
    def _compute_voxel_ao(
        global_canvas: VoxelCanvas,
        vx: int,
        vy: int,
        vz: int,
        normal: Tuple[int, int, int],
    ) -> float:
        """Compute smooth 3D voxel ambient occlusion in [0.0, 1.0] from neighbors in front of face."""
        nx, ny, nz = normal
        fx, fy, fz = vx + nx, vy + ny, vz + nz
        if global_canvas.is_occupied(fx, fy, fz):
            return 1.0
        # Two tangent axes spanning the face plane
        if nx != 0:
            t1, t2 = (0, 1, 0), (0, 0, 1)
        elif ny != 0:
            t1, t2 = (1, 0, 0), (0, 0, 1)
        else:
            t1, t2 = (1, 0, 0), (0, 1, 0)

        occ_weight = 0.0
        for s1 in (-1, 0, 1):
            for s2 in (-1, 0, 1):
                if s1 == 0 and s2 == 0:
                    continue
                qx = fx + s1 * t1[0] + s2 * t2[0]
                qy = fy + s1 * t1[1] + s2 * t2[1]
                qz = fz + s1 * t1[2] + s2 * t2[2]
                if global_canvas.is_occupied(qx, qy, qz):
                    # Cardinal edge occluders weigh more than diagonal corners
                    occ_weight += 1.0 if (s1 == 0 or s2 == 0) else 0.45
        return min(1.0, occ_weight / 3.8)

    def _paint_continuous_voxel_face(
        self,
        atlas: np.ndarray,
        emissive_atlas: np.ndarray,
        uv: Tuple[int, int, int, int],
        face_name: str,
        ramp: List[Tuple[int, int, int]],
        meta: _VoxelCubeMeta,
        force_emissive: bool,
        surface_grain: str,
        is_bright_white: bool,
    ) -> None:
        """Paint a cuboid face using continuous global 3D coordinates and 3D Voxel AO."""
        u1, v1, u2, v2 = uv
        fw = u2 - u1
        fh = v2 - v1
        tpv = meta.texels_per_voxel
        cuboid = meta.cuboid
        g_canvas = meta.global_canvas
        gw = max(1.0, float(g_canvas.width - 1))
        gh = max(1.0, float(g_canvas.height - 1))
        gd = max(1.0, float(g_canvas.depth - 1))

        # Directional lighting bias per face normal
        if is_bright_white:
            face_bias = {
                "up": 0.85,
                "north": 0.45,
                "west": 0.25,
                "east": 0.05,
                "south": -0.25,
                "down": -0.75,
            }.get(face_name, 0.0)
            base_anchor = 4.65
            ao_strength = 1.65
            floor_idx = 1.2
        elif force_emissive:
            face_bias = {
                "up": 0.55,
                "north": 0.35,
                "west": 0.20,
                "east": 0.15,
                "south": 0.05,
                "down": -0.15,
            }.get(face_name, 0.0)
            base_anchor = 5.10
            ao_strength = 0.85
            floor_idx = 2.0
        else:
            face_bias = {
                "up": 1.05,
                "north": 0.40,
                "west": 0.28,
                "east": -0.18,
                "south": -0.45,
                "down": -1.05,
            }.get(face_name, 0.0)
            base_anchor = 4.15
            ao_strength = 2.15
            floor_idx = 0.0

        n_stops = len(ramp)
        max_idx = float(n_stops - 1)

        for ly in range(fh):
            v_vox = ly // tpv
            sub_y = ly % tpv
            for lx in range(fw):
                u_vox = lx // tpv
                sub_x = lx % tpv
                vx, vy, vz, normal = self._voxel_coord_for_face_texel(cuboid, face_name, u_vox, v_vox)
                ao = self._compute_voxel_ao(g_canvas, vx, vy, vz, normal)

                # Continuous global height and key-light gradients (no per-box resets!)
                h_norm = float(vy) / gh
                x_norm = float(vx) / gw
                z_norm = float(vz) / gd
                global_grad = (h_norm - 0.45) * 1.15 + (0.5 - z_norm) * 0.40 + (0.5 - x_norm) * 0.22

                # Deterministic subtle organic micro-grain keyed on global 3D texel coordinates
                gx = vx * tpv + sub_x
                gy = vy * tpv + sub_y
                gz = vz * tpv + (sub_x ^ sub_y)
                hval = ((gx * 37 + gy * 91 + gz * 53) & 15) / 15.0 - 0.5
                grain = hval * (0.28 if is_bright_white else 0.42)
                if surface_grain == "wood_plank" and (gy % 3 == 0):
                    grain -= 0.25
                elif surface_grain == "crystal_facet" and ((gx + gy + gz) % 4 == 0):
                    grain += 0.35
                elif surface_grain == "metal_brushed" and ((gy + gz) % 3 == 0):
                    grain += 0.22
                elif surface_grain == "fur_tuft" and ((gx * 5 + gy * 3) % 7 == 0):
                    grain += 0.22

                # Subtle convex edge highlight where top-front silhouette meets air
                rim_boost = 0.0
                if not g_canvas.is_occupied(vx, vy + 1, vz) and face_name in ("north", "east", "west", "south"):
                    rim_boost = 0.32 if sub_y == 0 else 0.12

                idx_f = base_anchor + face_bias + global_grad + rim_boost + grain - ao * ao_strength
                stop_idx = int(round(pp.clamp(idx_f, floor_idx, max_idx)))
                col = ramp[stop_idx]
                atlas[v1 + ly, u1 + lx, :3] = col
                atlas[v1 + ly, u1 + lx, 3] = 255
                if force_emissive:
                    emissive_atlas[v1 + ly, u1 + lx, :3] = col
                    emissive_atlas[v1 + ly, u1 + lx, 3] = 255

    @staticmethod
    def _replicate_gutter_bleed(
        tex: np.ndarray,
        uv: Tuple[int, int, int, int],
        pad: int,
    ) -> None:
        """Duplicate 1px boundary texels into the private gutter padding to prevent mipmap seams."""
        u1, v1, u2, v2 = uv
        h, w = tex.shape[:2]
        for p in range(1, pad + 1):
            if v1 - p >= 0:
                tex[v1 - p, u1:u2] = tex[v1, u1:u2]
            if v2 - 1 + p < h:
                tex[v2 - 1 + p, u1:u2] = tex[v2 - 1, u1:u2]
            if u1 - p >= 0:
                tex[v1:v2, u1 - p] = tex[v1:v2, u1]
            if u2 - 1 + p < w:
                tex[v1:v2, u2 - 1 + p] = tex[v1:v2, u2 - 1]
            # Corners
            if v1 - p >= 0 and u1 - p >= 0:
                tex[v1 - p, u1 - p] = tex[v1, u1]
            if v1 - p >= 0 and u2 - 1 + p < w:
                tex[v1 - p, u2 - 1 + p] = tex[v1, u2 - 1]
            if v2 - 1 + p < h and u1 - p >= 0:
                tex[v2 - 1 + p, u1 - p] = tex[v2 - 1, u1]
            if v2 - 1 + p < h and u2 - 1 + p < w:
                tex[v2 - 1 + p, u2 - 1 + p] = tex[v2 - 1, u2 - 1]

    def _pack_and_bake_atlas(self) -> Tuple[bytes, bytes, Dict[str, Dict[str, Dict[str, Any]]]]:
        ramps, emissive_set, surface_meta = self._build_studio_ramps()
        outline_cols = {
            k: (v[1] if surface_meta.get(k, ("auto", "auto"))[0] == "borderless" else pp._contour_color(v[3]))
            for k, v in ramps.items()
        }
        accent_ramp = ramps.get(self.accent_material, ramps["gold"])
        gem_ramp = ramps.get(self.gem_material, ramps["sapphire_glow"])

        cube_faces: Dict[str, Dict[str, Dict[str, Any]]] = {}
        face_order = ("north", "east", "south", "west", "up", "down")
        face_jobs: List[Tuple[int, int, int, int, pp.CubePart, str, Optional[_VoxelCubeMeta]]] = []
        pad = self.uv_gutter_px

        for idx, cube in enumerate(self.cubes):
            if cube.is_hitbox:
                cube_faces[cube.uuid_str] = {
                    f: {"uv": [0, 0, 1, 1], "texture": None} for f in face_order
                }
                continue
            cube_faces[cube.uuid_str] = {}
            meta = self._voxel_meta_by_uuid.get(cube.uuid_str)
            if meta is not None:
                tpv = meta.texels_per_voxel
                dx = meta.cuboid.vx * tpv
                dy = meta.cuboid.vy * tpv
                dz = meta.cuboid.vz * tpv
            else:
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
                face_jobs.append((fh, fw, idx, f_idx, cube, fname, meta))

        face_jobs.sort(key=lambda item: (-max(item[0], item[1]), -item[0], -item[1], item[2], item[3]))

        padded_sizes = [(fw + 2 * pad, fh + 2 * pad) for fh, fw, *_ in face_jobs]
        res_w, res_h = pp.choose_compact_atlas_resolution(padded_sizes)
        if self.force_square_atlas:
            side = max(res_w, res_h)
            res_w, res_h = side, side
        self.resolution = (res_w, res_h)

        while True:
            try:
                packer = pp.SkylinePacker(res_w, res_h)
                allocs: List[Tuple[int, int, int, int]] = []
                for fh, fw, *_ in face_jobs:
                    ax0, ay0, _ax1, _ay1 = packer.alloc(fw + 2 * pad, fh + 2 * pad)
                    allocs.append((ax0 + pad, ay0 + pad, ax0 + pad + fw, ay0 + pad + fh))
                break
            except ValueError:
                res_w *= 2
                res_h *= 2
                self.resolution = (res_w, res_h)

        atlas = np.zeros((res_h, res_w, 4), dtype=np.uint8)
        emissive_atlas = np.zeros((res_h, res_w, 4), dtype=np.uint8)

        bright_white_mats = {
            "porcelain_white",
            "snow_plush",
            "snow_fur",
            "cream_belly",
            "arctic_fur",
            "fox_cream",
            "seraph_feather",
            "white_feather",
        }

        for (fh, fw, idx, f_idx, cube, fname, meta), uv in zip(face_jobs, allocs):
            mat_key = cube.material if cube.material in ramps else "stone"
            ramp = ramps[mat_key]
            b_mode, g_mode = surface_meta.get(mat_key, ("borderless", "auto"))
            force_em = (mat_key in emissive_set) or (cube.detail == "vfx_energy")

            if meta is not None:
                self._paint_continuous_voxel_face(
                    atlas=atlas,
                    emissive_atlas=emissive_atlas,
                    uv=uv,
                    face_name=fname,
                    ramp=ramp,
                    meta=meta,
                    force_emissive=force_em,
                    surface_grain=g_mode,
                    is_bright_white=(mat_key in bright_white_mats),
                )
            else:
                self._paint_studio_detail(
                    atlas,
                    emissive_atlas,
                    uv,
                    fname,
                    ramp,
                    accent_ramp,
                    gem_ramp,
                    cube.detail,
                    seed=idx * 17 + f_idx * 5,
                    force_emissive=force_em,
                    outline_col=outline_cols[mat_key],
                    border_mode=b_mode,
                    surface_grain=g_mode,
                )

            self._replicate_gutter_bleed(atlas, uv, pad)
            if force_em:
                self._replicate_gutter_bleed(emissive_atlas, uv, pad)

            cube_faces[cube.uuid_str][fname] = {"uv": [uv[0], uv[1], uv[2], uv[3]], "texture": 0}

        self.last_uv_fill_ratio = packer.fill_ratio
        albedo_img = Image.fromarray(atlas, mode="RGBA")
        emissive_img = Image.fromarray(emissive_atlas, mode="RGBA")
        albedo_bytes = pp.encode_compressed_png_bytes(albedo_img, allow_lossy_quantize=False)
        emissive_bytes = pp.encode_compressed_png_bytes(emissive_img, allow_lossy_quantize=False)
        self._last_cube_faces = cube_faces
        self._last_albedo_bytes = albedo_bytes
        self._last_emissive_bytes = emissive_bytes
        return albedo_bytes, emissive_bytes, cube_faces


# ---------------------------------------------------------------------------
# 5. Multi-Bone Articulated Voxel Sculpting and MC 3D JSON Normalization
# ---------------------------------------------------------------------------


def merge_bone_canvases(bone_parts: Sequence[BoneVoxelPart]) -> VoxelCanvas:
    """Combine all bone canvases into a unified world-space VoxelCanvas for AO and blueprint export."""
    if not bone_parts:
        raise ValueError("bone_parts must be non-empty")
    w = bone_parts[0].canvas.width
    h = bone_parts[0].canvas.height
    d = bone_parts[0].canvas.depth
    merged = VoxelCanvas(w, h, d)
    for part in bone_parts:
        c = part.canvas
        if (c.width, c.height, c.depth) != (w, h, d):
            raise ValueError(
                f"Bone '{part.bone_name}' canvas shape {(c.width, c.height, c.depth)} != {(w, h, d)}"
            )
        coords = np.argwhere(c.grid > 0)
        for x, y, z in coords:
            mat = c.material_for_id(int(c.grid[x, y, z]))
            if mat is not None:
                merged.set(int(x), int(y), int(z), mat)
    return merged


def sculpt_articulated_voxel_model(
    model_name: str,
    bone_parts: Sequence[BoneVoxelPart],
    voxel_scale: float = 0.75,
    texels_per_voxel: int = 2,
    uv_gutter_px: int = 1,
    accent_material: str = "gold_filigree",
    gem_material: str = "sapphire_glow",
    palette_override: Optional[Mapping[str, str]] = None,
    enforce_disjoint_bones: bool = True,
) -> Tuple[VoxelStudioAssembler, Dict[str, Any]]:
    """Build an articulated Blockbench model from multi-bone 3D voxel canvases.

    Returns (assembler, decomposition_stats).
    """
    if not bone_parts:
        raise ValueError("bone_parts must be non-empty")

    w = bone_parts[0].canvas.width
    h = bone_parts[0].canvas.height
    d = bone_parts[0].canvas.depth

    # Guarantee pairwise disjoint bone occupancy in rest pose (0 OBB overlap guarantee!)
    claimed = np.zeros((w, h, d), dtype=bool)
    clean_parts: List[BoneVoxelPart] = []
    overlap_trimmed = 0
    for part in bone_parts:
        c = part.canvas.clone()
        if enforce_disjoint_bones:
            clash = (c.grid > 0) & claimed
            overlap_trimmed += int(np.count_nonzero(clash))
            c.subtract_mask(claimed)
            claimed |= c.grid > 0
        clean_parts.append(
            BoneVoxelPart(
                bone_name=part.bone_name,
                canvas=c,
                pivot_voxel=part.pivot_voxel,
                parent=part.parent,
                color_idx=part.color_idx,
                rotation=part.rotation,
            )
        )

    global_canvas = merge_bone_canvases(clean_parts)

    # Map voxel (0..W, 0..H, 0..D) into Blockbench space centered on X=0, Z=0, grounded at Y=0
    x_off = -0.5 * w * voxel_scale
    y_off = 0.0
    z_off = -0.5 * d * voxel_scale

    asm = VoxelStudioAssembler(
        model_name=model_name,
        accent_material=accent_material,
        gem_material=gem_material,
        palette_override=palette_override,
        texels_per_voxel=texels_per_voxel,
        uv_gutter_px=uv_gutter_px,
        force_square_atlas=True,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0], parent=None, color_idx=0)

    def vox_to_bb(vx: float, vy: float, vz: float) -> List[float]:
        return [
            round(x_off + vx * voxel_scale, 4),
            round(y_off + vy * voxel_scale, 4),
            round(z_off + vz * voxel_scale, 4),
        ]

    # Add bones respecting parent order
    added_bones = {"root"}
    pending = list(clean_parts)
    guard = 0
    while pending and guard < 64:
        guard += 1
        next_pending: List[BoneVoxelPart] = []
        for part in pending:
            par = part.parent or "root"
            if par in added_bones:
                piv = vox_to_bb(*part.pivot_voxel)
                asm.add_bone(
                    part.bone_name,
                    piv,
                    parent=par,
                    rotation=part.rotation,
                    color_idx=part.color_idx,
                )
                added_bones.add(part.bone_name)
            else:
                next_pending.append(part)
        pending = next_pending
    if pending:
        raise ValueError(f"Unresolved bone parents: {[p.bone_name for p in pending]}")

    total_voxels = 0
    total_cuboids = 0
    per_bone_stats: Dict[str, Dict[str, Any]] = {}

    for part in clean_parts:
        v_cnt = part.canvas.voxel_count()
        cuboids = greedy_decompose_voxels(part.canvas)
        total_voxels += v_cnt
        total_cuboids += len(cuboids)
        per_bone_stats[part.bone_name] = {
            "voxels": v_cnt,
            "cuboids": len(cuboids),
            "compression_ratio": round(float(v_cnt) / max(1, len(cuboids)), 2),
        }
        for c_idx, cub in enumerate(cuboids):
            f_xyz = vox_to_bb(float(cub.x0), float(cub.y0), float(cub.z0))
            t_xyz = vox_to_bb(float(cub.x1), float(cub.y1), float(cub.z1))
            uid = asm.add_cube(
                part.bone_name,
                f"{part.bone_name}_c{c_idx:03d}_{cub.material}",
                f_xyz,
                t_xyz,
                material=cub.material,
                color_idx=part.color_idx,
            )
            asm.register_voxel_cube_meta(uid, cub, part.canvas, global_canvas, part.bone_name)

    stats = {
        "grid_shape": [w, h, d],
        "voxel_scale": voxel_scale,
        "raw_voxels": total_voxels,
        "greedy_cuboids": total_cuboids,
        "compression_ratio": round(float(total_voxels) / max(1, total_cuboids), 2),
        "overlap_trimmed_voxels": overlap_trimmed,
        "bones": per_bone_stats,
        "materials": global_canvas.materials_used(),
        "global_canvas": global_canvas,
    }
    return asm, stats


def export_mc_json_from_voxel_assembler(
    assembler: VoxelStudioAssembler,
    texture_ref: str,
    display_transforms: Mapping[str, Mapping[str, List[float]]],
    target_span: float = 20.0,
    ground_y: bool = False,
) -> Dict[str, Any]:
    """Export voxel model to valid vanilla Minecraft 3D JSON normalized strictly inside [-16, 32]."""
    raw_doc = assembler.build_mc_json_dict(
        texture_ref=texture_ref,
        display_transforms=display_transforms,
    )
    elements = raw_doc.get("elements") or []
    if not elements:
        return raw_doc

    mins = [float("inf"), float("inf"), float("inf")]
    maxs = [float("-inf"), float("-inf"), float("-inf")]
    for el in elements:
        for k in ("from", "to"):
            vec = el[k]
            for i in range(3):
                mins[i] = min(mins[i], float(vec[i]))
                maxs[i] = max(maxs[i], float(vec[i]))

    spans = [maxs[i] - mins[i] for i in range(3)]
    max_span = max(spans)
    # Keep strictly inside [-14, 30] (well within vanilla [-16, 32])
    eff_scale = min(1.0, float(target_span) / max(1e-5, max_span))
    if max_span > 28.0:
        eff_scale = 28.0 / max_span

    cx = 0.5 * (mins[0] + maxs[0])
    cy = 0.5 * (mins[1] + maxs[1])
    cz = 0.5 * (mins[2] + maxs[2])

    norm_elements: List[Dict[str, Any]] = []
    for el in elements:
        nel = dict(el)
        f_in = el["from"]
        t_in = el["to"]
        f_out = [
            round(8.0 + (float(f_in[0]) - cx) * eff_scale, 4),
            round(
                ((float(f_in[1]) - mins[1]) * eff_scale)
                if ground_y
                else (8.0 + (float(f_in[1]) - cy) * eff_scale),
                4,
            ),
            round(8.0 + (float(f_in[2]) - cz) * eff_scale, 4),
        ]
        t_out = [
            round(8.0 + (float(t_in[0]) - cx) * eff_scale, 4),
            round(
                ((float(t_in[1]) - mins[1]) * eff_scale)
                if ground_y
                else (8.0 + (float(t_in[1]) - cy) * eff_scale),
                4,
            ),
            round(8.0 + (float(t_in[2]) - cz) * eff_scale, 4),
        ]
        nel["from"] = [min(f_out[i], t_out[i]) for i in range(3)]
        nel["to"] = [max(f_out[i], t_out[i]) for i in range(3)]
        if "rotation" in nel and isinstance(nel["rotation"], dict):
            rot = dict(nel["rotation"])
            orig = rot.get("origin", [0.0, 0.0, 0.0])
            rot["origin"] = [
                round(8.0 + (float(orig[0]) - cx) * eff_scale, 4),
                round(
                    ((float(orig[1]) - mins[1]) * eff_scale)
                    if ground_y
                    else (8.0 + (float(orig[1]) - cy) * eff_scale),
                    4,
                ),
                round(8.0 + (float(orig[2]) - cz) * eff_scale, 4),
            ]
            nel["rotation"] = rot
        norm_elements.append(nel)

    raw_doc["elements"] = norm_elements
    return raw_doc


# ---------------------------------------------------------------------------
# 6. Crisp 3-Panel 2D Tri-View Pixel Blueprint PNG Renderer
# ---------------------------------------------------------------------------


def _material_swatch_rgb(mat_name: str) -> Tuple[int, int, int]:
    if mat_name in VOXEL_MATERIAL_DEFS:
        return pp.hex_to_rgb(VOXEL_MATERIAL_DEFS[mat_name][0])
    if mat_name in obs.STUDIO_MATERIAL_DEFS:
        return pp.hex_to_rgb(obs.STUDIO_MATERIAL_DEFS[mat_name][0])
    return (140, 148, 162)


def render_triview_blueprint_png(
    canvas: VoxelCanvas,
    out_path: Union[str, Path],
    title: str = "3D-Pixel Blueprint",
    stats: Optional[Mapping[str, Any]] = None,
    panel_size: int = 240,
) -> Path:
    """Render a minimalist White Bento 3-panel 2D Pixel Blueprint: Front (XY) | Side (ZY) | Top (XZ)."""
    front, side, top = canvas.to_triview_projections()
    panels = [
        ("FRONT (XY)", front),
        ("SIDE (ZY)", side),
        ("TOP (XZ)", top),
    ]

    pad = 24
    gap = 18
    header_h = 56
    label_h = 26
    legend_h = 54
    card_w = panel_size + 24
    card_h = panel_size + label_h + 24
    total_w = pad * 2 + card_w * 3 + gap * 2
    total_h = pad * 2 + header_h + card_h + legend_h

    img = Image.new("RGB", (total_w, total_h), (244, 244, 246))
    draw = ImageDraw.Draw(img)

    # Header bar
    draw.rectangle([pad, pad, total_w - pad, pad + header_h - 8], fill=(255, 255, 255), outline=(218, 220, 226), width=1)
    draw.text((pad + 14, pad + 10), f"3D-PIXEL ORTHOGRAPHIC BLUEPRINT: {title}", fill=(17, 17, 17))
    if stats:
        v_cnt = int(stats.get("raw_voxels", canvas.voxel_count()))
        c_cnt = int(stats.get("greedy_cuboids", 0))
        ratio = stats.get("compression_ratio", 0.0)
        g_shape = stats.get("grid_shape", [canvas.width, canvas.height, canvas.depth])
        sub = (
            f"Grid: {g_shape[0]}x{g_shape[1]}x{g_shape[2]}  |  "
            f"Voxels: {v_cnt} -> Greedy Cuboids: {c_cnt} ({ratio}x compression)  |  OBB Overlap: 0  Z-Fight: 0"
        )
    else:
        sub = f"Grid: {canvas.width}x{canvas.height}x{canvas.depth}  |  Occupied Voxels: {canvas.voxel_count()}"
    draw.text((pad + 14, pad + 28), sub, fill=(96, 100, 108))

    # Draw 3 orthographic blueprint cards
    card_top = pad + header_h
    for idx, (label, grid_2d) in enumerate(panels):
        cx0 = pad + idx * (card_w + gap)
        cy0 = card_top
        draw.rectangle([cx0, cy0, cx0 + card_w, cy0 + card_h], fill=(255, 255, 255), outline=(214, 217, 224), width=1)
        draw.text((cx0 + 12, cy0 + 8), label, fill=(17, 17, 17))

        rows = len(grid_2d)
        cols = len(grid_2d[0]) if rows > 0 else 1
        cell = max(4, min(panel_size // max(1, cols), panel_size // max(1, rows)))
        grid_w = cols * cell
        grid_h = rows * cell
        gx0 = cx0 + (card_w - grid_w) // 2
        gy0 = cy0 + label_h + (panel_size - grid_h) // 2

        # Subtle architectural blueprint backdrop
        draw.rectangle([gx0 - 2, gy0 - 2, gx0 + grid_w + 2, gy0 + grid_h + 2], fill=(248, 249, 252), outline=(222, 225, 232), width=1)
        for r in range(rows):
            for c in range(cols):
                px0 = gx0 + c * cell
                py0 = gy0 + r * cell
                mat = grid_2d[r][c]
                if mat is None:
                    # Subtle checkerboard grid for empty blueprint pixels
                    bg = (246, 247, 250) if ((r + c) & 1) == 0 else (238, 240, 245)
                    draw.rectangle([px0, py0, px0 + cell - 1, py0 + cell - 1], fill=bg)
                else:
                    rgb = _material_swatch_rgb(mat)
                    # Subtle crisp 1px dark rim around very bright porcelain/snow cells so blueprint pops on white card
                    lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
                    outline_c = (182, 188, 198) if lum > 220 else (
                        max(0, int(rgb[0] * 0.78)),
                        max(0, int(rgb[1] * 0.78)),
                        max(0, int(rgb[2] * 0.78)),
                    )
                    draw.rectangle([px0, py0, px0 + cell - 1, py0 + cell - 1], fill=rgb, outline=outline_c)

    # Material palette legend strip
    leg_y = card_top + card_h + 12
    draw.rectangle([pad, leg_y, total_w - pad, leg_y + legend_h - 12], fill=(255, 255, 255), outline=(218, 220, 226), width=1)
    mats = canvas.materials_used()
    cur_x = pad + 14
    draw.text((cur_x, leg_y + 14), "MATERIALS:", fill=(80, 84, 92))
    cur_x += 78
    for mat in mats[:8]:
        rgb = _material_swatch_rgb(mat)
        draw.rectangle([cur_x, leg_y + 13, cur_x + 14, leg_y + 27], fill=rgb, outline=(120, 124, 132))
        lbl = mat.replace("_", " ")
        draw.text((cur_x + 19, leg_y + 14), lbl, fill=(32, 34, 38))
        cur_x += 24 + len(lbl) * 6 + 10
        if cur_x > total_w - pad - 90:
            break

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, format="PNG", optimize=True)
    return out


# ---------------------------------------------------------------------------
# 7. Six Showstopper 3D-Pixel Sculpted Models
# ---------------------------------------------------------------------------


def build_shrine_kitsune_mask_3dpixel() -> Tuple[VoxelStudioAssembler, Dict[str, Any], Dict[str, Any]]:
    """Traditional Japanese white-porcelain and vermilion Kitsune mask with swaying tassels."""
    w, h, d = 20, 22, 12

    # 1. Sculpt primary porcelain mask shell via Tri-View Orthographic Blueprint + hollowing!
    front_rows = [
        "..XX............XX..",
        ".XXXX..........XXXX.",
        ".XVVX..........XVVX.",
        ".XVVXX........XXVVX.",
        ".XVVVXX......XXVVVX.",
        "..XVVXXXWWWWXXXVVX..",
        "..XXXXXXXXXXXXXXXX..",
        ".XXXXXXXXXXXXXXXXXX.",
        ".XXXXXXXXXXXXXXXXXX.",
        ".XXXXXXXXXXXXXXXXXX.",
        ".XXXXXXXXXXXXXXXXXX.",
        ".XXXXXXXXXXXXXXXXXX.",
        "..XXXXXXXXXXXXXXXX..",
        "..XXXXXXXXXXXXXXXX..",
        "...XXXXXXXXXXXXXX...",
        "....XXXXXXXXXXXX....",
        ".....XXXXXXXXXX.....",
        "......XXXXXXXX......",
        ".......XXXXXX.......",
        "........XXXX........",
        "....................",
        "....................",
    ]
    side_rows = [
        "......XXX...",
        ".....XXXXX..",
        ".....XXXXX..",
        ".....XXXXX..",
        "....XXXXXX..",
        "....XXXXXX..",
        "...XXXXXXXX.",
        "..XXXXXXXXX.",
        "..XXXXXXXXX.",
        "..XXXXXXXXX.",
        ".XXXXXXXXXX.",
        ".XXXXXXXXXX.",
        "XXXXXXXXXXX.",
        "XXXXXXXXXXX.",
        "XXXXXXXXXX..",
        ".XXXXXXXXX..",
        "..XXXXXXXX..",
        "...XXXXXX...",
        "....XXXXX...",
        ".....XXX....",
        "............",
        "............",
    ]
    top_rows = [
        "........XXXX........",
        "......XXXXXXXX......",
        ".....XXXXXXXXXX.....",
        "....XXXXXXXXXXXX....",
        "...XXXXXXXXXXXXXX...",
        "..XXXXXXXXXXXXXXXX..",
        ".XXXXXXXXXXXXXXXXXX.",
        ".XXXXXXXXXXXXXXXXXX.",
        ".XXXXXXXXXXXXXXXXXX.",
        "..XXXXXXXXXXXXXXXX..",
        "...XXXXXXXXXXXXXX...",
        "....................",
    ]
    legend = {
        "X": "porcelain_white",
        "V": "shrine_vermilion",
        "W": "porcelain_white",
    }
    mask_canvas = carve_from_triview_blueprints(
        parse_pixel_blueprint(front_rows, legend),
        parse_pixel_blueprint(side_rows, legend),
        parse_pixel_blueprint(top_rows, legend),
    )

    # Refine wearable mask convexity: hollow out the rear interior so it is a true shell!
    mask_canvas.carve_ellipsoid(10.0, 9.5, 9.8, 6.2, 6.2, 5.2)
    # Taper and refine the pointed fox ears cleanly toward the top-back
    mask_canvas.fill_sdf(
        lambda x, y, z: y >= 16.0 and (z < 4.0 or z > 8.2),
        None,
    )
    # Taper the pointed fox snout gently forward (-Z) around y=5..9, x=7..13
    mask_canvas.fill_ellipsoid(10.0, 7.2, 2.2, 3.0, 2.4, 2.1, "porcelain_white")
    mask_canvas.fill_ellipsoid(10.0, 6.8, 1.0, 1.8, 1.4, 1.1, "porcelain_white")
    mask_canvas.mirror_x("low")

    # Sculpt crisp slanted fox eye holes with glowing spirit glint and vermilion eye flicks
    def _eye_slit(x: float, y: float, z: float) -> bool:
        dx = abs(x - 10.0)
        # Slanted upward outward: y rises with dx
        y_center = 10.8 + (dx - 3.6) * 0.42
        return 2.2 <= dx <= 6.2 and abs(y - y_center) <= 0.85

    mask_canvas.paint_surface(_eye_slit, "obsidian_ink", face_filter="front")

    # Subtle glowing gold/crimson spirit eye iris centers inside the slits
    def _eye_glint(x: float, y: float, z: float) -> bool:
        dx = abs(x - 10.0)
        y_center = 10.8 + (dx - 3.6) * 0.42
        return 3.4 <= dx <= 4.8 and abs(y - y_center) <= 0.55

    mask_canvas.paint_surface(_eye_glint, "crimson_glow", face_filter="front")

    # Vermilion eye-corner eyeliner flicks
    def _eye_flick(x: float, y: float, z: float) -> bool:
        dx = abs(x - 10.0)
        return (6.0 <= dx <= 7.8 and 11.4 <= y <= 13.0) or (1.5 <= dx <= 2.4 and 9.8 <= y <= 10.8)

    mask_canvas.paint_surface(_eye_flick, "shrine_vermilion", face_filter="front")

    # Traditional shrine forehead diamond/flame emblem
    def _forehead_emblem(x: float, y: float, z: float) -> bool:
        dx = abs(x - 10.0)
        dy = abs(y - 14.3)
        return (dx * 1.15 + dy * 0.95) <= 2.0

    mask_canvas.paint_surface(_forehead_emblem, "shrine_vermilion", face_filter="front")
    mask_canvas.paint_surface(
        lambda x, y, z: abs(x - 10.0) <= 0.7 and abs(y - 14.3) <= 0.7,
        "gold_glow",
        face_filter="front",
    )

    # Graceful vermilion cheek swirl markings (classic kitsune mask calligraphy)
    def _cheek_swirl(x: float, y: float, z: float) -> bool:
        dx = abs(x - 10.0)
        curve1 = 4.6 <= dx <= 7.6 and abs(y - (8.2 + 0.35 * (dx - 5.0))) <= 0.55
        curve2 = 3.6 <= dx <= 6.4 and abs(y - (6.6 + 0.30 * (dx - 4.0))) <= 0.50
        return curve1 or curve2

    mask_canvas.paint_surface(_cheek_swirl, "shrine_vermilion", face_filter="front")

    # Pointed ear vermilion tips + ear inner grooves
    mask_canvas.paint_surface(
        lambda x, y, z: y >= 19.6 and abs(x - 10.0) >= 5.2,
        "shrine_vermilion",
    )
    # Dark porcelain nose tip at front of snout
    mask_canvas.paint_surface(
        lambda x, y, z: abs(x - 10.0) <= 1.1 and 6.2 <= y <= 7.4 and z <= 2.2,
        "obsidian_ink",
        face_filter="front",
    )
    # Subtle crimson smile line under snout
    mask_canvas.paint_surface(
        lambda x, y, z: 0.6 <= abs(x - 10.0) <= 2.6 and 4.4 <= y <= 5.2 and z <= 3.6,
        "shrine_vermilion",
        face_filter="front",
    )

    # 2. Separate articulated crimson & gold silk tassels hanging cleanly from mask sides
    tassel_l = VoxelCanvas(w, h, d)
    tassel_r = VoxelCanvas(w, h, d)
    # Left tassel (x=0..2, y=0..7, z=5..7) cleanly separated from mask cheeks for tilted rest pose
    tassel_l.fill_box(0, 6, 5, 2, 8, 7, "gold_filigree")
    tassel_l.fill_box(0, 5, 5, 2, 6, 7, "brass_forged")
    tassel_l.fill_box(0, 1, 5, 2, 5, 7, "crimson_silk")
    tassel_l.fill_box(0, 0, 5, 1, 1, 7, "shrine_vermilion")
    # Right tassel (x=18..20, y=0..7, z=5..7)
    tassel_r.fill_box(18, 6, 5, 20, 8, 7, "gold_filigree")
    tassel_r.fill_box(18, 5, 5, 20, 6, 7, "brass_forged")
    tassel_r.fill_box(18, 1, 5, 20, 5, 7, "crimson_silk")
    tassel_r.fill_box(19, 0, 5, 20, 1, 7, "shrine_vermilion")

    parts = [
        BoneVoxelPart("mask_shell", mask_canvas, pivot_voxel=(10.0, 10.0, 6.0), parent="root", color_idx=0, rotation=(-3.0, 0.0, 0.0)),
        BoneVoxelPart("tassel_l", tassel_l, pivot_voxel=(1.0, 8.0, 6.0), parent="mask_shell", color_idx=1, rotation=(4.0, 0.0, -7.0)),
        BoneVoxelPart("tassel_r", tassel_r, pivot_voxel=(19.0, 8.0, 6.0), parent="mask_shell", color_idx=1, rotation=(4.0, 0.0, 7.0)),
    ]

    asm, stats = sculpt_articulated_voxel_model(
        "shrine_kitsune_mask_3dpixel",
        parts,
        voxel_scale=0.75,
        texels_per_voxel=2,
        accent_material="gold_filigree",
        gem_material="crimson_glow",
    )

    # Idle: serene shrine mask hover + gentle silk tassel sway with phase offset
    asm.add_animation(
        "idle",
        "loop",
        2.0,
        {
            "mask_shell": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.0, (0.0, 0.65, 0.0), "catmullrom"),
                ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.5, (2.5, 4.0, 1.5), "catmullrom"),
                ("rotation", 1.5, (-2.0, -4.0, -1.5), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tassel_l": [
                ("rotation", 0.0, (3.0, 0.0, -4.0), "catmullrom"),
                ("rotation", 0.65, (-6.0, 0.0, 8.0), "catmullrom"),
                ("rotation", 1.35, (7.0, 0.0, -9.0), "catmullrom"),
                ("rotation", 2.0, (3.0, 0.0, -4.0), "catmullrom"),
            ],
            "tassel_r": [
                ("rotation", 0.0, (-3.0, 0.0, 4.0), "catmullrom"),
                ("rotation", 0.65, (6.0, 0.0, 9.0), "catmullrom"),
                ("rotation", 1.35, (-7.0, 0.0, -8.0), "catmullrom"),
                ("rotation", 2.0, (-3.0, 0.0, 4.0), "catmullrom"),
            ],
        },
    )

    # Action: mystic fox-spirit bow and sweeping tassel flutter
    asm.add_animation(
        "action",
        "loop",
        1.8,
        {
            "mask_shell": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.45, (0.0, 1.4, -0.5), "catmullrom"),
                ("position", 0.9, (0.0, 1.9, 0.0), "catmullrom"),
                ("position", 1.35, (0.0, 0.6, 0.3), "catmullrom"),
                ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (-10.0, 14.0, 6.0), "catmullrom"),
                ("rotation", 0.9, (8.0, -14.0, -6.0), "catmullrom"),
                ("rotation", 1.35, (-4.0, 6.0, 2.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tassel_l": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.5, (14.0, 0.0, 22.0), "catmullrom"),
                ("rotation", 1.0, (-16.0, 0.0, -18.0), "catmullrom"),
                ("rotation", 1.45, (8.0, 0.0, 10.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tassel_r": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.5, (-14.0, 0.0, 18.0), "catmullrom"),
                ("rotation", 1.0, (16.0, 0.0, -22.0), "catmullrom"),
                ("rotation", 1.45, (-8.0, 0.0, 10.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    meta = {
        "title": "Shrine Kitsune Mask",
        "archetype": "wearable_prop",
        "action_label": "tassel_sway",
        "display_transforms": HEAD_MASK_DISPLAY_TRANSFORMS,
        "ground_y": False,
        "yaw_deg": 28.0,
        "pitch_deg": 12.0,
        "expected_palette": "bright_white",
    }
    return asm, stats, meta


def build_snow_bunny_plushie_3dpixel() -> Tuple[VoxelStudioAssembler, Dict[str, Any], Dict[str, Any]]:
    """Adorable chibi snowy-white bunny plushie with floppy articulated ears holding a carrot."""
    w, h, d = 18, 22, 16

    # 1. Plump seated snowy plush body + hind paws + cotton pom-pom tail
    body = VoxelCanvas(w, h, d)
    body.fill_ellipsoid(9.0, 4.4, 8.2, 4.6, 4.2, 4.2, "snow_plush")
    # Soft cream belly patch
    body.paint_surface(
        lambda x, y, z: abs(x - 9.0) <= 2.4 and 1.6 <= y <= 6.2 and z <= 5.6,
        "cream_belly",
        face_filter="front",
    )
    # Cute seated hind paws sticking forward-outward with clean pink paw pads on front soles only
    body.fill_ellipsoid(5.5, 1.5, 4.8, 1.9, 1.4, 2.2, "snow_plush", mirror_x=True)
    body.paint_surface(
        lambda x, y, z: abs(abs(x - 9.0) - 3.5) <= 1.05 and 0.6 <= y <= 2.2 and z <= 3.6,
        "blush_pink",
        face_filter="front",
    )
    # Fluffy round cotton tail at back (+Z)
    body.fill_ellipsoid(9.0, 3.0, 13.0, 2.1, 2.0, 1.9, "snow_plush")
    # Flatten bottom slightly so plushie sits solidly on floor y=0
    body.carve_box(0, 8, 0, w, h, d)

    # 2. Big chibi rounded bunny head (y=8..16, disjoint above body!)
    head = VoxelCanvas(w, h, d)
    head.fill_ellipsoid(9.0, 12.0, 7.6, 5.2, 4.1, 4.5, "snow_plush")
    # Chubby soft cheeks widening lower face
    head.fill_ellipsoid(6.0, 10.6, 6.2, 2.6, 2.1, 2.4, "snow_plush", mirror_x=True)
    head.carve_box(0, 0, 0, w, 8, d)
    head.carve_box(0, 16, 0, w, h, d)

    # Adorable glossy dark eyes (2px tall) with crisp tiny sparkle pixel, blush cheeks, tiny pink nose
    head.paint_surface(
        lambda x, y, z: 1.9 <= abs(x - 9.0) <= 3.5 and 11.2 <= y <= 13.2 and z <= 5.2,
        "obsidian_ink",
        face_filter="front",
    )
    head.paint_surface(
        lambda x, y, z: 2.0 <= abs(x - 9.0) <= 2.7 and 12.6 <= y <= 13.2 and z <= 4.6,
        "sapphire_glow",
        face_filter="front",
    )
    head.paint_surface(
        lambda x, y, z: 3.3 <= abs(x - 9.0) <= 4.9 and 9.7 <= y <= 11.1 and z <= 5.6,
        "blush_pink",
        face_filter="front",
    )
    head.paint_surface(
        lambda x, y, z: abs(x - 9.0) <= 0.9 and 10.6 <= y <= 11.5 and z <= 4.2,
        "blush_pink",
        face_filter="front",
    )

    # 3. Articulated perked left ear (x < 9, y=16..22) and cute floppy right ear (x > 9, y=14..21)
    ear_l = VoxelCanvas(w, h, d)
    ear_l.fill_curve_tube(
        [(6.0, 16.8, 7.6), (5.0, 19.2, 7.4), (4.3, 21.1, 6.8)],
        radius=1.55,
        radius_end=1.1,
        material="snow_plush",
        z_scale=0.85,
    )
    ear_l.carve_box(0, 0, 0, w, 16, d)
    ear_l.paint_surface(
        lambda x, y, z: 4.3 <= x <= 6.0 and 17.0 <= y <= 20.4 and z <= 7.2,
        "blush_pink",
        face_filter="front",
    )

    ear_r = VoxelCanvas(w, h, d)
    # Floppy curved ear arching up then folding gracefully outward-forward
    ear_r.fill_curve_tube(
        [(12.0, 16.8, 7.6), (13.4, 18.8, 7.2), (14.9, 18.0, 6.2), (15.7, 15.8, 5.5)],
        radius=1.55,
        radius_end=1.1,
        material="snow_plush",
        z_scale=0.85,
    )
    ear_r.subtract_mask(head.occupied_mask())
    ear_r.paint_surface(
        lambda x, y, z: 12.2 <= x <= 15.2 and 16.2 <= y <= 18.5 and z <= 6.8,
        "blush_pink",
        face_filter="front",
    )

    # 4. Little snowy arms hugging a bright sculpted orange carrot with lush green leaves in front!
    arm_carrot = VoxelCanvas(w, h, d)
    arm_carrot.fill_curve_tube(
        [(7.0, 3.0, 2.2), (9.1, 4.5, 2.1), (11.2, 6.0, 2.0)],
        radius=0.95,
        radius_end=1.55,
        material="carrot_orange",
        z_scale=0.95,
    )
    arm_carrot.paint_surface(
        lambda x, y, z: (abs(x - 8.4) <= 0.55 and 3.6 <= y <= 4.6) or (abs(x - 10.2) <= 0.55 and 4.8 <= y <= 5.8),
        "carrot_shade",
        face_filter="front",
    )
    arm_carrot.fill_curve_tube(
        [(11.6, 6.6, 2.0), (12.9, 7.9, 1.8)],
        radius=0.9,
        radius_end=0.65,
        material="leaf_green",
    )
    arm_carrot.fill_curve_tube(
        [(11.8, 6.2, 2.2), (13.5, 6.8, 2.0)],
        radius=0.8,
        radius_end=0.55,
        material="leaf_green",
    )
    arm_carrot.fill_ellipsoid(6.0, 4.5, 3.4, 1.35, 1.25, 1.35, "snow_plush")
    arm_carrot.fill_ellipsoid(11.8, 4.5, 3.4, 1.35, 1.25, 1.35, "snow_plush")
    arm_carrot.subtract_mask(body.occupied_mask())
    arm_carrot.subtract_mask(head.occupied_mask())

    parts = [
        BoneVoxelPart("body", body, pivot_voxel=(9.0, 0.0, 8.0), parent="root", color_idx=0),
        BoneVoxelPart("h_head", head, pivot_voxel=(9.0, 8.0, 7.6), parent="body", color_idx=1, rotation=(0.0, 4.0, 0.0)),
        BoneVoxelPart("ear_l", ear_l, pivot_voxel=(5.8, 16.0, 7.6), parent="h_head", color_idx=2, rotation=(0.0, -10.0, 0.0)),
        BoneVoxelPart("ear_r", ear_r, pivot_voxel=(12.2, 16.0, 7.6), parent="h_head", color_idx=2, rotation=(0.0, 0.0, 0.0)),
        BoneVoxelPart("arm_carrot", arm_carrot, pivot_voxel=(9.0, 4.6, 2.2), parent="body", color_idx=3, rotation=(0.0, 0.0, 0.0)),
    ]

    asm, stats = sculpt_articulated_voxel_model(
        "snow_bunny_plushie_3dpixel",
        parts,
        voxel_scale=0.75,
        texels_per_voxel=2,
        accent_material="carrot_orange",
        gem_material="blizzard_glow",
    )

    # Idle: cozy breathing + head tilt + ear twitch + carrot cuddle
    asm.add_animation(
        "idle",
        "loop",
        2.0,
        {
            "body": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 1.0, (1.02, 0.97, 1.02), "catmullrom"),
                ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.65, (3.0, 5.0, 5.5), "catmullrom"),
                ("rotation", 1.4, (-2.0, -4.0, -4.5), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_l": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.5, (6.0, 0.0, -9.0), "catmullrom"),
                ("rotation", 1.1, (-4.0, 0.0, 6.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_r": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.7, (8.0, 0.0, 10.0), "catmullrom"),
                ("rotation", 1.4, (-5.0, 0.0, -6.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "arm_carrot": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.0, (-4.5, 0.0, 3.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    # Action: joyful bunny hop with rapid alternating ear wiggle and carrot wave
    asm.add_animation(
        "action",
        "loop",
        1.6,
        {
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.25, (0.0, -0.35, 0.0), "catmullrom"),
                ("position", 0.65, (0.0, 3.2, 0.0), "catmullrom"),
                ("position", 1.1, (0.0, -0.25, 0.0), "catmullrom"),
                ("position", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.25, (1.08, 0.88, 1.08), "catmullrom"),
                ("scale", 0.65, (0.94, 1.08, 0.94), "catmullrom"),
                ("scale", 1.1, (1.06, 0.92, 1.06), "catmullrom"),
                ("scale", 1.6, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.4, (-8.0, 7.0, 6.0), "catmullrom"),
                ("rotation", 0.85, (6.0, -8.0, -6.0), "catmullrom"),
                ("rotation", 1.25, (-4.0, 4.0, 3.0), "catmullrom"),
                ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_l": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.35, (16.0, 0.0, -22.0), "catmullrom"),
                ("rotation", 0.75, (-14.0, 0.0, 18.0), "catmullrom"),
                ("rotation", 1.15, (12.0, 0.0, -14.0), "catmullrom"),
                ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_r": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.4, (-16.0, 0.0, 20.0), "catmullrom"),
                ("rotation", 0.8, (18.0, 0.0, -16.0), "catmullrom"),
                ("rotation", 1.2, (-10.0, 0.0, 12.0), "catmullrom"),
                ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "arm_carrot": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.55, (-14.0, 0.0, 10.0), "catmullrom"),
                ("rotation", 1.05, (8.0, 0.0, -8.0), "catmullrom"),
                ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    meta = {
        "title": "Snow Bunny Plushie",
        "archetype": "wearable_prop",
        "action_label": "ear_wiggle_hop",
        "display_transforms": PLUSHIE_FIXED_DISPLAY_TRANSFORMS,
        "ground_y": True,
        "yaw_deg": 32.0,
        "pitch_deg": 16.0,
        "expected_palette": "bright_white",
    }
    return asm, stats, meta


def build_jade_dragon_totem_3dpixel() -> Tuple[VoxelStudioAssembler, Dict[str, Any], Dict[str, Any]]:
    """Carved emerald-jade and royal-gold eastern dragon fountain totem with levitating spirit orb."""
    w, h, d = 18, 26, 18

    # 1. Tiered carved octagonal jade pedestal with glowing cyan fountain basin
    pedestal = VoxelCanvas(w, h, d)
    # Tier 1 octagonal base (y=0..3)
    pedestal.fill_sdf(
        lambda x, y, z: 0.0 <= y < 3.0 and abs(x - 9.0) <= 7.8 and abs(z - 9.0) <= 7.8 and (abs(x - 9.0) + abs(z - 9.0)) <= 12.2,
        "jade_deep",
    )
    # Tier 2 gold trim molding (y=3..4)
    pedestal.fill_sdf(
        lambda x, y, z: 3.0 <= y < 4.0 and abs(x - 9.0) <= 6.8 and abs(z - 9.0) <= 6.8 and (abs(x - 9.0) + abs(z - 9.0)) <= 10.5,
        "gold_filigree",
    )
    # Tier 3 basin rim (y=4..6)
    pedestal.fill_sdf(
        lambda x, y, z: 4.0 <= y < 6.0 and abs(x - 9.0) <= 6.2 and abs(z - 9.0) <= 6.2 and (abs(x - 9.0) + abs(z - 9.0)) <= 9.6,
        "jade_bright",
    )
    # Carve recessed water pool inside basin and fill glowing cyan water surface at y=4..5
    pedestal.carve_box(5, 5, 4, 13, 6, 11)
    pedestal.fill_box(5, 4, 4, 13, 5, 11, "cyan_glow")
    # Royal gold corner accents on base
    for gx in (2, 15):
        for gz in (2, 15):
            pedestal.set(gx, 2, gz, "gold_filigree")

    # 2. Sinuous carved eastern dragon totem pillar rising from rear-center of basin (y=6..19)
    pillar = VoxelCanvas(w, h, d)
    # Carved jade stele back-spine
    pillar.fill_cylinder(9.0, 11.2, 6, 18, 3.0, 2.4, "jade_deep", r_top_scale=0.82)
    # Sinuous S-curved eastern dragon body coiling around the stele
    pillar.fill_curve_tube(
        [
            (6.0, 7.2, 10.5),
            (11.8, 9.5, 9.6),
            (12.2, 12.2, 11.4),
            (6.6, 14.5, 10.8),
            (8.2, 17.2, 8.8),
            (9.0, 18.2, 6.2),
        ],
        radius=1.75,
        radius_end=1.85,
        material="jade_bright",
    )
    # Sculpted eastern dragon head crest facing forward (-Z) at y=16..20, z=3..8
    pillar.fill_ellipsoid(9.0, 17.6, 5.2, 2.5, 1.9, 2.8, "jade_bright")
    # Snout + open jaw pouring glowing water jet down into basin!
    pillar.fill_box(8, 16, 2, 10, 18, 4, "jade_deep")
    # Glowing cyan fountain cascade streaming down from dragon mouth into pool (z=3..4, y=6..16)
    pillar.fill_box(8, 6, 4, 10, 16, 5, "cyan_glow")
    # Golden antlers and swept whiskers on the dragon head
    pillar.fill_curve_tube(
        [(7.2, 19.2, 6.8), (5.5, 21.4, 8.2), (4.6, 22.8, 9.5)],
        radius=0.65,
        radius_end=0.55,
        material="gold_filigree",
    )
    pillar.fill_curve_tube(
        [(10.8, 19.2, 6.8), (12.5, 21.4, 8.2), (13.4, 22.8, 9.5)],
        radius=0.65,
        radius_end=0.55,
        material="gold_filigree",
    )
    # Dragon glowing eyes
    pillar.set(7, 18, 4, "spirit_fire_cyan")
    pillar.set(10, 18, 4, "spirit_fire_cyan")
    # Gold spine ridge accents along back
    for y_r in range(8, 18, 2):
        pillar.set(9, y_r, 13, "gold_filigree")
    pillar.carve_box(0, 0, 0, w, 6, d)

    # 3. Levitating spirit orb floating cleanly above dragon crown (y=22..26) with jewel contrast
    spirit_orb = VoxelCanvas(w, h, d)
    spirit_orb.fill_ellipsoid(9.0, 23.4, 8.2, 1.65, 1.65, 1.65, "azure_silk")
    spirit_orb.fill_box(8, 22, 7, 10, 24, 9, "spirit_fire_cyan")
    spirit_orb.set(9, 24, 8, "gold_filigree")

    # 4. Separate counter-rotating gold meridian halo ring around spirit orb (strictly disjoint)
    orb_ring = VoxelCanvas(w, h, d)
    orb_ring.fill_torus(9.0, 23.4, 8.2, major_r=3.3, minor_r=0.58, material="gold_filigree", axis="y")
    orb_ring.subtract_mask(pillar.occupied_mask())
    orb_ring.subtract_mask(spirit_orb.occupied_mask())

    parts = [
        BoneVoxelPart("pedestal_base", pedestal, pivot_voxel=(9.0, 0.0, 9.0), parent="root", color_idx=0),
        BoneVoxelPart("dragon_pillar", pillar, pivot_voxel=(9.0, 6.0, 9.0), parent="pedestal_base", color_idx=1),
        BoneVoxelPart("spirit_orb", spirit_orb, pivot_voxel=(9.0, 23.4, 8.2), parent="dragon_pillar", color_idx=2, rotation=(0.0, 15.0, 0.0)),
        BoneVoxelPart("orb_ring", orb_ring, pivot_voxel=(9.0, 23.4, 8.2), parent="spirit_orb", color_idx=3, rotation=(14.0, 0.0, -10.0)),
    ]

    asm, stats = sculpt_articulated_voxel_model(
        "jade_dragon_totem_3dpixel",
        parts,
        voxel_scale=0.80,
        texels_per_voxel=2,
        accent_material="gold_filigree",
        gem_material="spirit_fire_cyan",
    )

    asm.add_animation(
        "idle",
        "loop",
        2.4,
        {
            "spirit_orb": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.6, (0.0, 0.45, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, 1.35, 0.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.45, 0.0), "catmullrom"),
                ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (0.0, 60.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (0.0, 210.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 315.0, 0.0), "catmullrom"),
                ("rotation", 2.4, (0.0, 360.0, 0.0), "catmullrom"),
            ],
            "orb_ring": [
                ("rotation", 0.0, (12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (-4.0, -75.0, 12.0), "catmullrom"),
                ("rotation", 1.2, (-14.0, -210.0, 16.0), "catmullrom"),
                ("rotation", 1.8, (6.0, -310.0, -8.0), "catmullrom"),
                ("rotation", 2.4, (12.0, -360.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "action",
        "loop",
        2.0,
        {
            "dragon_pillar": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (3.0, 5.0, 0.0), "catmullrom"),
                ("rotation", 1.0, (-3.0, -5.0, 0.0), "catmullrom"),
                ("rotation", 1.5, (1.5, 2.5, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "spirit_orb": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.35, (0.0, -0.3, 0.0), "catmullrom"),
                ("position", 0.85, (0.0, 3.0, 0.0), "catmullrom"),
                ("position", 1.45, (0.0, 1.6, 0.0), "catmullrom"),
                ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.35, (0.94, 0.94, 0.94), "catmullrom"),
                ("scale", 0.85, (1.24, 1.24, 1.24), "catmullrom"),
                ("scale", 1.45, (1.08, 1.08, 1.08), "catmullrom"),
                ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.35, (0.0, 45.0, 0.0), "catmullrom"),
                ("rotation", 0.95, (0.0, 420.0, 0.0), "catmullrom"),
                ("rotation", 1.5, (0.0, 650.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 720.0, 0.0), "catmullrom"),
            ],
            "orb_ring": [
                ("rotation", 0.0, (18.0, 0.0, -10.0), "catmullrom"),
                ("rotation", 0.4, (8.0, -65.0, 6.0), "catmullrom"),
                ("rotation", 1.0, (-24.0, -430.0, 20.0), "catmullrom"),
                ("rotation", 1.55, (10.0, -640.0, -12.0), "catmullrom"),
                ("rotation", 2.0, (18.0, -720.0, -10.0), "catmullrom"),
            ],
        },
    )

    meta = {
        "title": "Jade Dragon Totem",
        "archetype": "furniture_chest",
        "action_label": "orb_levitate",
        "display_transforms": obs.FURNITURE_DISPLAY_TRANSFORMS,
        "ground_y": True,
        "yaw_deg": 34.0,
        "pitch_deg": 18.0,
        "expected_palette": None,
    }
    return asm, stats, meta


def build_celestial_moon_blade_3dpixel() -> Tuple[VoxelStudioAssembler, Dict[str, Any], Dict[str, Any]]:
    """Ornate curved crescent moon blade sculpted in 3D-pixel space with star guard and sapphire runes."""
    w, h, d = 18, 30, 6

    # 1. Sculpt hilt + star crossguard (y=0..11)
    hilt = VoxelCanvas(w, h, d)
    # Crescent gold pommel + selective sapphire jewel (y=0..3)
    hilt.fill_ellipsoid(9.0, 1.6, 3.0, 2.2, 1.4, 1.5, "gold_filigree")
    hilt.set(8, 1, 2, "sapphire_glow")
    hilt.set(9, 1, 2, "sapphire_glow")
    hilt.set(8, 1, 3, "sapphire_glow")
    hilt.set(9, 1, 3, "sapphire_glow")
    # Indigo-wrapped grip with gold spiral bands (y=3..9)
    hilt.fill_box(8, 3, 2, 10, 9, 4, "celestial_navy")
    hilt.fill_box(8, 5, 2, 10, 6, 4, "gold_filigree")
    hilt.fill_box(8, 7, 2, 10, 8, 4, "gold_filigree")
    # Ornate multi-pointed golden star crossguard (y=9..12)
    hilt.fill_box(4, 9, 2, 14, 11, 4, "gold_filigree")
    hilt.fill_box(6, 8, 2, 12, 12, 4, "gold_filigree")
    # Swept guard tips curving upward
    hilt.fill_box(3, 10, 2, 5, 12, 4, "gold_filigree")
    hilt.fill_box(13, 10, 2, 15, 12, 4, "gold_filigree")
    # Crisp selective sapphire jewel inset at crossguard center
    hilt.fill_box(8, 9, 2, 10, 11, 4, "sapphire_glow")

    # 2. Sweeping curved crescent moon blade (y=12..30) sculpted via smooth 3D curve + bevel!
    blade = VoxelCanvas(w, h, d)
    outer_pts = [
        (9.0, 12.2, 3.0),
        (12.6, 14.3, 3.0),
        (15.0, 17.6, 3.0),
        (15.6, 21.2, 3.0),
        (14.1, 25.0, 3.0),
        (10.8, 27.9, 3.0),
        (7.0, 29.1, 3.0),
    ]
    blade.fill_curve_tube(outer_pts, radius=2.55, radius_end=0.85, material="moon_silver", z_scale=0.58)

    # Secondary lower inner horn completing the lunar silhouette above the guard
    blade.fill_curve_tube(
        [(8.4, 12.2, 3.0), (5.6, 13.6, 3.0), (4.2, 15.8, 3.0)],
        radius=1.50,
        radius_end=0.70,
        material="moon_silver",
        z_scale=0.55,
    )

    # Carve razor-sharp inner crescent hollow so the moon curve is unmistakable!
    blade.carve_ellipsoid(7.8, 21.5, 3.0, 4.7, 5.7, 4.0)

    # Keep blade crisp and thin in Z
    blade.carve_box(0, 0, 0, w, h, 1)
    blade.carve_box(0, 0, 5, w, h, d)
    blade.carve_box(0, 0, 0, w, 12, d)

    # Inlay dark celestial navy fuller ridge along the core of the crescent spine
    inner_fuller = [
        (10.4, 13.5, 3.0),
        (13.0, 16.0, 3.0),
        (14.0, 19.6, 3.0),
        (13.4, 23.4, 3.0),
        (11.0, 26.5, 3.0),
    ]
    for fx, fy, _fz in inner_fuller:
        blade.paint_surface(
            lambda x, y, z, cx=fx, cy=fy: ((x - cx) ** 2 + (y - cy) ** 2) <= 1.55,
            "celestial_navy",
        )

    # Selective glowing celestial sapphire rune accents along the crescent spine (balanced 8-12% emissive!)
    rune_pts = [
        (12.8, 16.5),
        (13.8, 20.4),
        (12.6, 24.4),
    ]
    for rx, ry in rune_pts:
        blade.paint_surface(
            lambda x, y, z, cx=rx, cy=ry: abs(x - cx) <= 0.65 and abs(y - cy) <= 0.65,
            "sapphire_glow",
        )

    # Gold crescent collar joining blade root to star guard
    blade.paint_surface(
        lambda x, y, z: y <= 13.5 and 6.5 <= x <= 11.5,
        "gold_filigree",
    )

    # 3. Floating 4-point solid gold astral star charm with glowing sapphire heart inside the moon hollow!
    star_charm = VoxelCanvas(w, h, d)
    sx, sy, sz = 7, 21, 3
    star_charm.fill_box(sx, sy - 2, sz - 1, sx + 1, sy + 3, sz + 1, "gold_filigree")
    star_charm.fill_box(sx - 2, sy, sz - 1, sx + 3, sy + 1, sz + 1, "gold_filigree")
    star_charm.fill_box(sx, sy, sz - 1, sx + 1, sy + 1, sz + 1, "sapphire_glow")
    star_charm.subtract_mask(blade.occupied_mask())

    parts = [
        BoneVoxelPart("hilt_root", hilt, pivot_voxel=(9.0, 7.0, 3.0), parent="root", color_idx=0),
        BoneVoxelPart("crescent_blade", blade, pivot_voxel=(9.0, 12.0, 3.0), parent="hilt_root", color_idx=1),
        BoneVoxelPart("star_charm", star_charm, pivot_voxel=(7.5, 21.5, 3.0), parent="crescent_blade", color_idx=2, rotation=(0.0, 12.0, 15.0)),
    ]

    asm, stats = sculpt_articulated_voxel_model(
        "celestial_moon_blade_3dpixel",
        parts,
        voxel_scale=0.72,
        texels_per_voxel=2,
        accent_material="gold_filigree",
        gem_material="sapphire_glow",
    )

    asm.add_animation(
        "idle",
        "loop",
        2.2,
        {
            "hilt_root": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.55, (0.0, 0.35, 0.0), "catmullrom"),
                ("position", 1.1, (0.0, 0.95, 0.0), "catmullrom"),
                ("position", 1.65, (0.0, 0.35, 0.0), "catmullrom"),
                ("position", 2.2, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (0.0, 4.0, 2.5), "catmullrom"),
                ("rotation", 1.4, (0.0, -4.0, -2.5), "catmullrom"),
                ("rotation", 2.2, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "star_charm": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.55, (0.0, 65.0, 45.0), "catmullrom"),
                ("rotation", 1.1, (0.0, 220.0, 210.0), "catmullrom"),
                ("rotation", 1.65, (0.0, 315.0, 320.0), "catmullrom"),
                ("rotation", 2.2, (0.0, 360.0, 360.0), "catmullrom"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.1, (0.0, 0.55, 0.0), "catmullrom"),
                ("position", 2.2, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "action",
        "loop",
        1.8,
        {
            "hilt_root": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.35, (-16.0, 40.0, -14.0), "catmullrom"),
                ("rotation", 0.85, (14.0, 210.0, 22.0), "catmullrom"),
                ("rotation", 1.35, (-6.0, 325.0, -8.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 360.0, 0.0), "catmullrom"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.35, (0.0, -0.35, 0.0), "catmullrom"),
                ("position", 0.85, (0.0, 2.0, 0.0), "catmullrom"),
                ("position", 1.35, (0.0, 0.7, 0.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "star_charm": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.4, (0.0, -90.0, 90.0), "catmullrom"),
                ("rotation", 0.9, (0.0, -450.0, 450.0), "catmullrom"),
                ("rotation", 1.4, (0.0, -650.0, 650.0), "catmullrom"),
                ("rotation", 1.8, (0.0, -720.0, 720.0), "catmullrom"),
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.85, (1.28, 1.28, 1.28), "catmullrom"),
                ("scale", 1.8, (1.0, 1.0, 1.0), "catmullrom"),
            ],
        },
    )

    meta = {
        "title": "Celestial Moon Blade",
        "archetype": "weapon_3d",
        "action_label": "spin_gleam",
        "display_transforms": obs.WEAPON_DISPLAY_TRANSFORMS,
        "ground_y": True,
        "yaw_deg": 24.0,
        "pitch_deg": 12.0,
        "expected_palette": None,
    }
    return asm, stats, meta


def build_royal_crown_halo_3dpixel() -> Tuple[VoxelStudioAssembler, Dict[str, Any], Dict[str, Any]]:
    """Filigree royal-gold crown with fleur-de-lis spires, ruby/emerald inlay, and rotating halo."""
    w, h, d = 18, 20, 18

    # 1. Sculpt filigree royal gold crown circlet with velvet cushion and 8 pointed spires (y=0..12)
    crown = VoxelCanvas(w, h, d)
    # Hollow cylindrical gold band (y=0..5)
    crown.fill_cylinder(9.0, 9.0, 0, 5, 7.2, 7.2, "gold_filigree", r_top_scale=1.05, hollow_thickness=1.8)
    # Recessed brass filigree molding on row y=1 and y=3
    crown.paint_surface(lambda x, y, z: 1.0 <= y < 2.0 or 3.0 <= y < 4.0, "brass_forged")
    # Royal crimson velvet inner dome peeking gently above the band (y=2..7)
    crown.fill_ellipsoid(9.0, 4.2, 9.0, 5.1, 3.0, 5.1, "velvet", only_empty=True)
    crown.carve_box(0, 0, 0, w, 2, d)

    # 8 sculpted pointed fleur-de-lis crown spires around the perimeter (front -Z is tallest!)
    for idx in range(8):
        ang = idx * (math.pi / 4.0) - math.pi / 2.0  # idx=0 at front (-Z)
        is_cardinal = (idx % 2 == 0)
        is_front = (idx == 0)
        spire_h = 12 if is_front else (10 if is_cardinal else 8)
        r_ring = 6.7
        sx = 9.0 + math.cos(ang) * r_ring
        sz = 9.0 + math.sin(ang) * r_ring
        # Tapered spire column
        for y in range(5, spire_h):
            t = float(y - 5) / max(1.0, float(spire_h - 5))
            rad = 1.25 * (1.0 - 0.55 * t)
            crown.fill_ellipsoid(sx, y + 0.5, sz, rad, 0.7, rad, "gold_filigree")
        # Fleur-de-lis side petals near spire midpoint
        if is_cardinal:
            tx = -math.sin(ang)
            tz = math.cos(ang)
            for sgn in (-1.0, 1.0):
                px = sx + sgn * tx * 1.4
                pz = sz + sgn * tz * 1.4
                crown.fill_ellipsoid(px, 7.2, pz, 0.8, 0.9, 0.8, "gold_filigree")
        # Crisp metallic finial orb at spire tip (with ruby gem on the grand front spire)
        crown.set(int(round(sx - 0.5)), spire_h, int(round(sz - 0.5)), "ruby_gem" if is_front else "gold_filigree")

        # Inlaid ruby (front/back) and emerald (sides/diagonals) jewels on the circlet band
        gem_mat = "ruby_gem" if idx in (0, 4) else ("emerald_gem" if idx in (2, 6) else "sapphire_glow")
        gx = int(round(9.0 + math.cos(ang) * 7.2 - 0.5))
        gz = int(round(9.0 + math.sin(ang) * 7.2 - 0.5))
        crown.set(gx, 2, gz, gem_mat)
        if is_front:
            crown.set(gx, 3, gz, "ruby_gem")
            crown.set(gx, 7, gz, "ruby_gem")

    # 2. Floating rotating golden celestial halo ring (y=15..18, cleanly above tallest spire!)
    halo = VoxelCanvas(w, h, d)
    halo.fill_torus(9.0, 16.5, 9.0, major_r=5.4, minor_r=0.72, material="gold_filigree", axis="y")
    # 4 crisp cardinal crest finials on halo
    for hx, hz in ((9, 3), (9, 14), (3, 9), (14, 9)):
        halo.set(hx, 17, hz, "gold_filigree")

    # 3. 4 orbiting royal ruby/sapphire celestial diamond motes outside the halo ring (strictly disjoint)
    sparks = VoxelCanvas(w, h, d)
    for idx_s, (sx, sy, sz) in enumerate(((2, 17, 2), (15, 16, 2), (2, 16, 15), (15, 17, 15))):
        sparks.set(sx, sy, sz, "ruby_gem" if idx_s % 2 == 0 else "emerald_gem")

    parts = [
        BoneVoxelPart("crown_circlet", crown, pivot_voxel=(9.0, 0.0, 9.0), parent="root", color_idx=0),
        BoneVoxelPart("floating_halo", halo, pivot_voxel=(9.0, 16.5, 9.0), parent="crown_circlet", color_idx=1, rotation=(8.0, 0.0, -5.0)),
        BoneVoxelPart("halo_sparks", sparks, pivot_voxel=(9.0, 16.5, 9.0), parent="floating_halo", color_idx=2, rotation=(0.0, 22.0, 0.0)),
    ]

    asm, stats = sculpt_articulated_voxel_model(
        "royal_crown_halo_3dpixel",
        parts,
        voxel_scale=0.75,
        texels_per_voxel=2,
        accent_material="gold_filigree",
        gem_material="ruby_gem",
    )

    asm.add_animation(
        "idle",
        "loop",
        2.4,
        {
            "floating_halo": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.6, (0.0, 0.35, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, 0.9, 0.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.35, 0.0), "catmullrom"),
                ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (4.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (-2.0, 65.0, 4.0), "catmullrom"),
                ("rotation", 1.2, (-5.0, 210.0, 5.0), "catmullrom"),
                ("rotation", 1.8, (2.0, 315.0, -3.0), "catmullrom"),
                ("rotation", 2.4, (4.0, 360.0, 0.0), "catmullrom"),
            ],
            "halo_sparks": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (0.0, -110.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (0.0, -420.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (0.0, -640.0, 0.0), "catmullrom"),
                ("rotation", 2.4, (0.0, -720.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "action",
        "loop",
        1.8,
        {
            "crown_circlet": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.4, (0.0, -0.25, 0.0), "catmullrom"),
                ("position", 0.9, (0.0, 1.25, 0.0), "catmullrom"),
                ("position", 1.4, (0.0, 0.45, 0.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (-3.0, 8.0, -3.0), "catmullrom"),
                ("rotation", 0.9, (4.0, 14.0, -4.0), "catmullrom"),
                ("rotation", 1.35, (-2.0, -6.0, 3.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "floating_halo": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.35, (0.0, -0.2, 0.0), "catmullrom"),
                ("position", 0.9, (0.0, 2.3, 0.0), "catmullrom"),
                ("position", 1.4, (0.0, 1.0, 0.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (10.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.4, (4.0, 85.0, -8.0), "catmullrom"),
                ("rotation", 0.9, (-14.0, 440.0, 12.0), "catmullrom"),
                ("rotation", 1.4, (6.0, 645.0, -6.0), "catmullrom"),
                ("rotation", 1.8, (10.0, 720.0, 0.0), "catmullrom"),
            ],
            "halo_sparks": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.4, (0.92, 0.92, 0.92), "catmullrom"),
                ("scale", 0.9, (1.28, 1.28, 1.28), "catmullrom"),
                ("scale", 1.4, (1.1, 1.1, 1.1), "catmullrom"),
                ("scale", 1.8, (1.0, 1.0, 1.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.4, (0.0, -140.0, 0.0), "catmullrom"),
                ("rotation", 0.9, (0.0, -660.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, -960.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (0.0, -1080.0, 0.0), "catmullrom"),
            ],
        },
    )

    meta = {
        "title": "Royal Crown & Halo",
        "archetype": "wearable_prop",
        "action_label": "halo_spin",
        "display_transforms": HEAD_CROWN_DISPLAY_TRANSFORMS,
        "ground_y": True,
        "yaw_deg": 30.0,
        "pitch_deg": 20.0,
        "expected_palette": None,
    }
    return asm, stats, meta


def build_arcane_lantern_staff_3dpixel() -> Tuple[VoxelStudioAssembler, Dict[str, Any], Dict[str, Any]]:
    """Curved dark-walnut and brass mage staff with hollow lantern cage and swinging amethyst flame."""
    w, h, d = 14, 32, 10

    # 1. Curved dark-wood mage staff with forged brass ferrules and arching shepherd's crook
    shaft = VoxelCanvas(w, h, d)
    # Brass pommel spike at bottom (y=0..3)
    shaft.fill_curve_tube([(5.5, 0.8, 5.0), (5.5, 3.2, 5.0)], radius=0.8, radius_end=1.15, material="brass_forged")
    # Gently S-curved organic wooden staff shaft rising into a wide arching lantern crook
    staff_curve = [
        (5.5, 3.2, 5.0),
        (5.1, 9.0, 5.0),
        (5.6, 15.0, 5.0),
        (4.8, 21.0, 5.0),
        (3.8, 25.5, 5.0),
        (5.2, 29.2, 5.0),
        (8.4, 30.6, 5.0),
        (10.8, 29.4, 5.0),
        (10.4, 27.6, 5.0),
    ]
    shaft.fill_curve_tube(staff_curve, radius=1.05, radius_end=0.82, material="dark_walnut")

    # Ornate forged brass ferrule collars and scroll tip
    for fy in (7, 14, 20, 26):
        shaft.paint_surface(lambda x, y, z, cy=fy: abs(y - cy) <= 0.65 and x <= 7.0, "brass_forged")
    shaft.paint_surface(lambda x, y, z: x >= 8.5 and y >= 27.0, "brass_forged")
    # Tiny decorative gold filigree curl on the outer crook crest
    shaft.fill_box(3, 27, 4, 5, 29, 6, "gold_filigree")
    shaft.set(8, 31, 5, "gold_filigree")

    # 2. Articulated hollow brass lantern cage hanging cleanly from the crook hook (y=17..26, x=7..13)
    cage = VoxelCanvas(w, h, d)
    # Chain link connecting crook tip at (10, 26..27, 5)
    cage.fill_box(10, 25, 4, 11, 27, 6, "brass_forged")
    # Octagonal stepped brass lantern roof canopy (y=23..25)
    cage.fill_box(9, 24, 3, 12, 25, 7, "brass_forged")
    cage.fill_box(8, 23, 2, 13, 24, 8, "brass_forged")
    # 4 slender vertical brass corner cage bars (y=18..23) leaving interior completely hollow!
    for bx in (8, 12):
        for bz in (2, 7):
            cage.fill_box(bx, 18, bz, bx + 1, 23, bz + 1, "brass_forged")
    # Ornate lantern base bowl + hanging gold finial drop (y=16..18)
    cage.fill_box(8, 17, 2, 13, 18, 8, "brass_forged")
    cage.fill_box(9, 16, 3, 12, 17, 7, "gold_filigree")
    cage.set(10, 15, 4, "gold_filigree")
    cage.set(10, 15, 5, "gold_filigree")
    cage.subtract_mask(shaft.occupied_mask())

    # 3. Glowing amethyst crystal flame suspended inside the hollow lantern cage (1-voxel air clearance!)
    flame = VoxelCanvas(w, h, d)
    flame.fill_ellipsoid(10.5, 20.3, 5.0, 1.35, 2.0, 1.35, "amethyst_glow")
    flame.set(10, 20, 4, "fire_core")
    flame.set(10, 20, 5, "fire_core")
    flame.set(10, 22, 4, "amethyst_glow")
    flame.subtract_mask(cage.occupied_mask())
    flame.subtract_mask(shaft.occupied_mask())

    parts = [
        BoneVoxelPart("staff_shaft", shaft, pivot_voxel=(5.5, 12.0, 5.0), parent="root", color_idx=0),
        BoneVoxelPart("lantern_cage", cage, pivot_voxel=(10.5, 26.8, 5.0), parent="staff_shaft", color_idx=1, rotation=(3.0, 0.0, -4.0)),
        BoneVoxelPart("crystal_flame", flame, pivot_voxel=(10.5, 20.5, 5.0), parent="lantern_cage", color_idx=2, rotation=(0.0, 22.0, 0.0)),
    ]

    asm, stats = sculpt_articulated_voxel_model(
        "arcane_lantern_staff_3dpixel",
        parts,
        voxel_scale=0.72,
        texels_per_voxel=2,
        accent_material="brass_forged",
        gem_material="amethyst_glow",
    )

    # Idle: subtle arcane hover + gentle physical pendulum swing on lantern + crystal flame bob
    asm.add_animation(
        "idle",
        "loop",
        2.2,
        {
            "staff_shaft": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.1, (0.0, 0.6, 0.0), "catmullrom"),
                ("position", 2.2, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.1, (1.5, 0.0, -2.5), "catmullrom"),
                ("rotation", 2.2, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "lantern_cage": [
                ("rotation", 0.0, (3.0, 0.0, -6.0), "catmullrom"),
                ("rotation", 0.55, (-4.0, 0.0, 9.0), "catmullrom"),
                ("rotation", 1.1, (4.0, 0.0, -8.0), "catmullrom"),
                ("rotation", 1.65, (-3.0, 0.0, 7.0), "catmullrom"),
                ("rotation", 2.2, (3.0, 0.0, -6.0), "catmullrom"),
            ],
            "crystal_flame": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.55, (0.0, 70.0, 0.0), "catmullrom"),
                ("rotation", 1.1, (0.0, 215.0, 0.0), "catmullrom"),
                ("rotation", 1.65, (0.0, 315.0, 0.0), "catmullrom"),
                ("rotation", 2.2, (0.0, 360.0, 0.0), "catmullrom"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.1, (0.0, 0.35, 0.0), "catmullrom"),
                ("position", 2.2, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    # Action: arcane spell-channel sweep with dramatic pendulum swing + amethyst flare
    asm.add_animation(
        "action",
        "loop",
        1.8,
        {
            "staff_shaft": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (-12.0, 10.0, 14.0), "catmullrom"),
                ("rotation", 0.9, (10.0, -10.0, -16.0), "catmullrom"),
                ("rotation", 1.35, (-4.0, 5.0, 6.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.65, (0.0, 1.5, 0.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "lantern_cage": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.5, (14.0, 0.0, -28.0), "catmullrom"),
                ("rotation", 1.0, (-16.0, 0.0, 30.0), "catmullrom"),
                ("rotation", 1.45, (8.0, 0.0, -14.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "crystal_flame": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (0.0, 95.0, 0.0), "catmullrom"),
                ("rotation", 0.9, (0.0, 440.0, 0.0), "catmullrom"),
                ("rotation", 1.35, (0.0, 640.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 720.0, 0.0), "catmullrom"),
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.75, (1.22, 1.32, 1.22), "catmullrom"),
                ("scale", 1.8, (1.0, 1.0, 1.0), "catmullrom"),
            ],
        },
    )

    meta = {
        "title": "Arcane Lantern Staff",
        "archetype": "weapon_3d",
        "action_label": "lantern_swing",
        "display_transforms": obs.WEAPON_DISPLAY_TRANSFORMS,
        "ground_y": True,
        "yaw_deg": 28.0,
        "pitch_deg": 12.0,
        "expected_palette": None,
    }
    return asm, stats, meta


VOXEL_BUILDERS: Dict[str, Callable[[], Tuple[VoxelStudioAssembler, Dict[str, Any], Dict[str, Any]]]] = {
    "shrine_kitsune_mask_3dpixel": build_shrine_kitsune_mask_3dpixel,
    "snow_bunny_plushie_3dpixel": build_snow_bunny_plushie_3dpixel,
    "jade_dragon_totem_3dpixel": build_jade_dragon_totem_3dpixel,
    "celestial_moon_blade_3dpixel": build_celestial_moon_blade_3dpixel,
    "royal_crown_halo_3dpixel": build_royal_crown_halo_3dpixel,
    "arcane_lantern_staff_3dpixel": build_arcane_lantern_staff_3dpixel,
}


# ---------------------------------------------------------------------------
# 8. End-to-End Showcase Generator (Artifacts, OBB Audit, Renders, Judge)
# ---------------------------------------------------------------------------


def generate_voxel_asset(
    asset_id: str,
    out_dir: Union[str, Path],
    render_media: bool = True,
    render_size: int = 480,
    run_judge: bool = True,
    priors: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate .bbmodel, .json, _blueprint.png, _turntable.gif, _action.gif, _contact.png, and Judge audit."""
    if asset_id not in VOXEL_BUILDERS:
        raise KeyError(f"Unknown voxel asset '{asset_id}'. Available: {sorted(VOXEL_BUILDERS.keys())}")

    t0 = time.perf_counter()
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    asm, stats, meta = VOXEL_BUILDERS[asset_id]()
    global_canvas: VoxelCanvas = stats.pop("global_canvas")

    # 1. Export .bbmodel (with embedded albedo + _e.png emissive)
    bb_path = out_root / f"{asset_id}.bbmodel"
    asm.export(bb_path, export_textures=True)
    bb_doc = json.loads(bb_path.read_text(encoding="utf-8"))
    obb_bb = oc.audit_obb_geometry(bb_doc, model_format="bbmodel")
    if int(obb_bb.get("interpenetrating_pairs", 0)) != 0 or int(obb_bb.get("coplanar_zfight_pairs", 0)) != 0:
        raise AssertionError(
            f"{asset_id} .bbmodel failed zero-overlap/zero-zfight guarantee: {obb_bb}"
        )

    # 2. Export normalized vanilla Minecraft 3D .json inside [-16, 32]
    mc_doc = export_mc_json_from_voxel_assembler(
        asm,
        texture_ref=f"{NAMESPACE}:item/{asset_id}",
        display_transforms=meta["display_transforms"],
        ground_y=bool(meta.get("ground_y", False)),
    )
    mc_val = obs.validate_mc_json_constraints(mc_doc, label=asset_id)
    if not mc_val["ok"]:
        raise AssertionError(f"{asset_id} MC 3D JSON validation failed: {mc_val['errors']}")
    mc_path = out_root / f"{asset_id}.json"
    mc_path.write_text(json.dumps(mc_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    # 3. Render crisp 3-panel 2D Tri-View Pixel Blueprint PNG
    bp_path = out_root / f"{asset_id}_blueprint.png"
    render_triview_blueprint_png(
        global_canvas,
        bp_path,
        title=meta["title"],
        stats=stats,
    )

    # 4. Render 480x480 Turntable GIF, Action GIF, and Contact Sheet PNG
    turntable_path = out_root / f"{asset_id}_turntable.gif"
    action_path = out_root / f"{asset_id}_action.gif"
    contact_path = out_root / f"{asset_id}_contact.png"
    render_info: Dict[str, Any] = {}
    if render_media:
        tt_res = obr.render_turntable_gif(
            bb_path,
            turntable_path,
            clip="idle",
            frames=36,
            fps=18,
            size=render_size,
            pitch_deg=float(meta.get("pitch_deg", 16.0)),
            start_yaw_deg=float(meta.get("yaw_deg", 32.0)),
            contact_png=contact_path,
        )
        act_res = obr.render_action_gif(
            bb_path,
            action_path,
            clip="action",
            frames=36,
            fps=20,
            size=render_size,
            yaw_deg=float(meta.get("yaw_deg", 32.0)),
            pitch_deg=float(meta.get("pitch_deg", 16.0)),
            yaw_pan_deg=18.0,
        )
        render_info = {
            "turntable_gif": str(turntable_path),
            "turntable_bytes": tt_res["gif_bytes"],
            "action_gif": str(action_path),
            "action_bytes": act_res["gif_bytes"],
            "contact_png": str(contact_path),
            "render_size": render_size,
        }

    # 5. Evaluate with omni_model_judge
    judge_summary: Optional[Dict[str, Any]] = None
    if run_judge:
        j_res = omj.judge_model(
            bb_path,
            archetype=meta["archetype"],
            expected_palette=meta.get("expected_palette"),
            priors=priors,
            render_size=224,
            anim_frames=36,
        )
        judge_summary = {
            "score": j_res["score"],
            "grade": j_res["grade"],
            "archetype": j_res["archetype"],
            "subscores": j_res["subscores"],
            "prescriptions": [
                {"code": p["code"], "severity": p["severity"], "summary": p["summary"]}
                for p in (j_res.get("prescriptions") or [])
            ],
        }

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "asset_id": asset_id,
        "title": meta["title"],
        "archetype": meta["archetype"],
        "action_label": meta["action_label"],
        "bbmodel": str(bb_path),
        "mc_json": str(mc_path),
        "blueprint_png": str(bp_path),
        "atlas_resolution": list(asm.resolution) if asm.resolution else None,
        "uv_gutter_px": asm.uv_gutter_px,
        "decomposition": stats,
        "obb_audit": {
            "bbmodel_overlaps": int(obb_bb.get("interpenetrating_pairs", 0)),
            "bbmodel_zfights": int(obb_bb.get("coplanar_zfight_pairs", 0)),
            "mc_json_overlaps": int(mc_val["obb_audit"].get("interpenetrating_pairs", 0)),
            "mc_json_zfights": int(mc_val["obb_audit"].get("coplanar_zfight_pairs", 0)),
            "mc_json_valid": bool(mc_val["ok"]),
        },
        "media": render_info,
        "judge": judge_summary,
        "elapsed_ms": elapsed_ms,
    }


def generate_all_voxel_showcase(
    out_dir: Union[str, Path] = DEFAULT_STAGE_DIR,
    assets: Optional[Sequence[str]] = None,
    render_media: bool = True,
    render_size: int = 480,
    run_judge: bool = True,
) -> Dict[str, Any]:
    """Generate all 6 3D-Pixel sculpted showcase models and write manifest_v54.json."""
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    selected = list(assets) if assets else list(VOXEL_BUILDERS.keys())
    priors = omj.load_archetype_priors() if run_judge else None

    results: List[Dict[str, Any]] = []
    for asset_id in selected:
        results.append(
            generate_voxel_asset(
                asset_id,
                out_root,
                render_media=render_media,
                render_size=render_size,
                run_judge=run_judge,
                priors=priors,
            )
        )

    total_voxels = sum(int(r["decomposition"]["raw_voxels"]) for r in results)
    total_cuboids = sum(int(r["decomposition"]["greedy_cuboids"]) for r in results)
    scores = [float(r["judge"]["score"]) for r in results if r.get("judge")]

    manifest: Dict[str, Any] = {
        "version": "v54_voxel3d",
        "out_dir": str(out_root),
        "asset_count": len(results),
        "summary": {
            "total_raw_voxels": total_voxels,
            "total_greedy_cuboids": total_cuboids,
            "overall_compression_ratio": round(float(total_voxels) / max(1, total_cuboids), 2),
            "all_zero_obb_overlaps": all(
                r["obb_audit"]["bbmodel_overlaps"] == 0 and r["obb_audit"]["mc_json_overlaps"] == 0
                for r in results
            ),
            "all_zero_zfights": all(
                r["obb_audit"]["bbmodel_zfights"] == 0 and r["obb_audit"]["mc_json_zfights"] == 0
                for r in results
            ),
            "mean_judge_score": round(sum(scores) / len(scores), 2) if scores else None,
        },
        "assets": results,
    }
    manifest_path = out_root / "manifest_v54.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return manifest


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="omni_voxel_sculptor",
        description="3D-Pixel Orthographic Silhouette Carving and Greedy Cuboid Decomposition Engine.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_STAGE_DIR,
        help="Output directory for generated .bbmodel, .json, blueprints, GIFs, and manifest_v54.json.",
    )
    parser.add_argument(
        "--assets",
        nargs="*",
        default=None,
        help="Optional subset of asset IDs to generate (defaults to all 6 showstopper assets).",
    )
    parser.add_argument(
        "--render-size",
        type=int,
        default=480,
        help="Turntable and action GIF pixel resolution (default: 480).",
    )
    parser.add_argument(
        "--no-render",
        action="store_true",
        help="Skip GIF/contact-sheet rendering (exports .bbmodel, .json, and blueprint PNG only).",
    )
    parser.add_argument(
        "--no-judge",
        action="store_true",
        help="Skip omni_model_judge evaluation.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print full JSON manifest to stdout.",
    )
    args = parser.parse_args(argv)

    manifest = generate_all_voxel_showcase(
        out_dir=args.out_dir,
        assets=args.assets,
        render_media=not args.no_render,
        render_size=args.render_size,
        run_judge=not args.no_judge,
    )
    if args.json:
        print(json.dumps(manifest, indent=2, ensure_ascii=True))
    else:
        summ = manifest["summary"]
        print(
            f"[v54_voxel3d] Generated {manifest['asset_count']} assets -> {manifest['out_dir']} | "
            f"voxels={summ['total_raw_voxels']} -> cuboids={summ['total_greedy_cuboids']} "
            f"({summ['overall_compression_ratio']}x) | mean_judge={summ['mean_judge_score']}"
        )
        for item in manifest["assets"]:
            dec = item["decomposition"]
            obb = item["obb_audit"]
            j = item.get("judge") or {}
            print(
                f"  - {item['asset_id']:30s} | vox={dec['raw_voxels']:4d} -> cub={dec['greedy_cuboids']:3d} "
                f"({dec['compression_ratio']:4.2f}x) | OBB={obb['bbmodel_overlaps']}/{obb['bbmodel_zfights']} | "
                f"judge={j.get('score')} ({j.get('grade')})"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
