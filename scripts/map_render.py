"""Pictures of a map without Minecraft, a browser or a network: a ray caster in numpy.

    python map_render.py spawn.schem out.jpg 30:25 210:20:1.4 top stand:0:51:30:180:0 "plan:64" "30:35!cut=70" [--size 800x500] [--fine]

Views
  yaw:pitch[:zoom[:x:y:z]]     orbit the map, or a point in it; yaw 0 looks from the south to the north
  top                          straight down
  plan:Y[:x:z:width]           floor plan: everything above block height Y removed, no perspective
  stand:x:y:z:yaw:pitch        a player's eyes, feet at x y z, Minecraft angles
Add !cut=Y to remove everything above Y (rock that was cut is drawn flat grey), !night for a dark sky,
!bright to lift dark interiors so that shapes can be judged.

From Python:  Renderer(m, {"grass": "#A7CE72"}).sheet("out.jpg", ["30:25", "stand:0:51:30:180:0"])
Lamps, daylight and sun shadows are computed from the blocks, so dark corners look dark. Textures are average colours
with some grain. A view of 800 x 500 takes about two to six seconds.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np

import map_builder as mb
import map_preview as mp

AIR, CUBE, BOXES, CROSS, WATER, GLASS = range(6)
LEAF = {"birch_leaves": "#80A755", "spruce_leaves": "#619961"}
OWN = {"lava": (245, 118, 28), "leaf_litter": (150, 96, 52), "nether_portal": (120, 50, 200)}
SUN = np.array([.42, .74, .53]) / np.linalg.norm([.42, .74, .53])


def _shift_or(mask):
    """Grow a mask by one cell in all directions, corners included."""
    for axis in range(3):
        out = mask.copy()
        lo, hi = [slice(None)] * 3, [slice(None)] * 3
        lo[axis], hi[axis] = slice(None, -1), slice(1, None)
        out[tuple(lo)] |= mask[tuple(hi)]
        out[tuple(hi)] |= mask[tuple(lo)]
        mask = out
    return mask


BAND = 60_000                                        # rays that are followed at the same time


class Renderer:
    """Draws one Map. tint = {"grass": "#7FB069", "leaf": ..., "water": ...} as for Map.save_preview()."""

    def __init__(self, m: mb.Map, tint=None):
        self.m, tint = m, tint or {}
        grass, leaf, water = (mp._hex(tint.get(k, v)) for k, v in (("grass", "#7FB069"), ("leaf", "#5E9A4B"), ("water", "#3F76E4")))
        n = len(m.palette)
        self.kind, self.count = np.zeros(n, np.int8), np.zeros(n, np.int8)
        self.top, self.side, self.boxes = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 8, 6))
        self.opaque, self.lamp, self.lined, self.sparse = (np.zeros(n, bool) for _ in range(4))
        for i, state in enumerate(m.palette):
            name, props = mb.parse(state)
            c = np.array(mp.COLORS.get(name, [160, 160, 160] * 2), float)
            top, side = c[:3], c[3:]
            if name == "grass_block":
                top = np.array([248., 252, 252]) if props.get("snowy") == "true" else top / 255 * grass * 1.25
            elif name in ("short_grass", "tall_grass", "fern", "large_fern", "sugar_cane", "vine", "bush"):
                top = side = c[:3] / 255 * grass * 1.3
            elif name.endswith("_leaves") and name not in ("cherry_leaves", "azalea_leaves", "flowering_azalea_leaves", "pale_oak_leaves"):
                top = side = c[:3] / 255 * (mp._hex(LEAF[name]) if name in LEAF else leaf) * 1.35
            elif name in OWN:
                top = side = np.array(OWN[name], float)
            elif name in ("water", "bubble_column"):
                top = side = water
            light = mb.light_level(state)
            if light >= 9:
                top, side = (np.clip(v * .55 + np.array([255, 214, 150]) * .55, 0, 255) if name != "lava" else v for v in (top, side))
            self.top[i], self.side[i], self.lamp[i] = np.clip(top, 0, 255), np.clip(side, 0, 255), light >= 9
            if i == 0:
                continue
            full = mb.is_full(name)
            self.lined[i] = full and any(w in name for w in ("brick", "plank", "tile", "polished", "cut_", "quartz", "terracotta", "log"))
            if name == "light":                                               # seen by nobody, but it lights
                self.lamp[i] = False
            elif name in ("water", "bubble_column"):
                self.kind[i] = WATER
            elif name.endswith("glass"):
                self.kind[i] = GLASS
            elif full or name.endswith("_leaves") or name == "lava":
                self.kind[i], self.opaque[i] = CUBE, full and "grate" not in name
            else:
                shape = mp.boxes(name, props)
                if isinstance(shape, str):
                    self.kind[i] = CROSS
                elif shape is not None or not name.endswith(("vine", "lichen", "air", "vein")):
                    shape = (shape or [(0, 0, 0, 16, 16, 16)])[:8]
                    self.kind[i], self.count[i] = BOXES, len(shape)
                    self.boxes[i, :len(shape)] = np.array(shape, float) / 16
                    self.sparse[i] = name.endswith("bars")
                else:                                                         # vines and lichen: a thin sheet on each side they cover
                    sheets = [b for d, b in (("north", (0, 0, 0, 16, 16, 1)), ("south", (0, 0, 15, 16, 16, 16)), ("west", (0, 0, 0, 1, 16, 16)), ("east", (15, 0, 0, 16, 16, 16))) if props.get(d) == "true"]
                    self.kind[i], self.count[i] = (BOXES, len(sheets)) if sheets else (AIR, 0)
                    self.boxes[i, :len(sheets)] = np.array(sheets, float).reshape(-1, 6) / 16
        solid = self.opaque[m.a]
        self.block = mb.spread_light(np.array([mb.light_level(p) if i else 0 for i, p in enumerate(m.palette)], np.int8)[m.a], solid)
        self.sky = mb.day_light(solid, self.kind[m.a] == WATER)
        self.fields: dict[int, tuple] = {}
        self._middle = None

    def _field(self, cut):
        """Blocks below `cut` and, per cell, how many cells a ray may skip safely."""
        if cut not in self.fields:
            a = self.m.a[:cut]
            busy = self.kind[a] != AIR
            skip = np.full(a.shape, 24, np.uint8)
            grown = busy
            for k in range(24):
                skip[grown & (skip == 24)] = k
                if grown.all():
                    break
                grown = _shift_or(grown)
            self.fields = {cut: (a.ravel(), skip.ravel(), a.shape)}
        return self.fields[cut]

    def _cast(self, o, d, cut, shadow=False, far=900.0):
        """March rays (origins o, directions d, map cells). Returns ids (-1 = nothing), hit points, axis, tint colour and rest."""
        cells, skip, (h, dd, w) = self._field(cut)
        size, n = np.array([w, h, dd], float), len(o)
        d = np.where(np.abs(d) < 1e-7, 1e-7, d)
        inv = 1 / d
        enter, leave = np.minimum(-o * inv, (size - o) * inv), np.maximum(-o * inv, (size - o) * inv)
        t, last = np.maximum(enter.max(1), 0), np.minimum(leave.min(1), far)
        axis = np.argmax(enter, 1).astype(np.int8)
        ids, point, tint, rest = np.full(n, -1, np.int32), np.zeros((n, 3)), np.zeros((n, 3)), np.ones(n)
        normal_axis, medium = axis.copy(), np.zeros(n, np.int8)
        live = np.nonzero(t < last)[0]
        big = 1 / np.abs(d).max(1)
        for _ in range(1400):
            if not len(live):
                break
            tt, oo, di, iv = t[live], o[live], d[live], inv[live]
            c = np.floor(oo + di * (tt + 1e-4)[:, None]).astype(np.int32)
            ok = ((c >= 0) & (c < (w, h, dd))).all(1) & (tt < last[live])
            if not ok.all():
                live, tt, oo, di, iv, c = live[ok], tt[ok], oo[ok], di[ok], iv[ok], c[ok]
                if not len(live):
                    break
            flat = (c[:, 1] * dd + c[:, 2]) * w + c[:, 0]
            free = skip[flat]
            jump = free >= 2
            step = (c + (di > 0) - oo) * iv
            ax = np.argmin(step, 1)
            go = np.where(jump, tt + (free - 1.0) * big[live], step[np.arange(len(live)), ax])
            hit = np.zeros(len(live), bool)
            near = np.nonzero(free == 0)[0]
            if len(near):
                i, who = cells[flat[near]], live[near]
                kind = self.kind[i]
                q = kind == CUBE
                if q.any():
                    s = near[q]
                    hit[s] = True
                    ids[live[s]] = i[q]
                    point[live[s]] = oo[s] + di[s] * tt[s, None]
                    normal_axis[live[s]] = axis[live[s]]
                q = (kind == WATER) | (kind == GLASS)
                if q.any() and not shadow:
                    new = q & (medium[who] != kind)
                    a = np.where(kind[new] == WATER, .5, .3)
                    tint[who[new]] += (rest[who[new]] * a)[:, None] * self.side[i[new]]
                    rest[who[new]] *= 1 - a
                medium[who] = np.where(q, kind, 0)
                q = np.nonzero((kind == BOXES) | (kind == CROSS) & (not shadow))[0]
                if len(q):
                    s = near[q]
                    local, dir_, best, best_ax = oo[s] - c[s], di[s], np.full(len(q), 1e9), np.zeros(len(q), np.int8)
                    is_box = kind[q] == BOXES
                    for b in range(int(self.count[i[q]].max(initial=0))):
                        on = np.nonzero(is_box & (self.count[i[q]] > b))[0]
                        lo, hi = self.boxes[i[q[on]], b, :3], self.boxes[i[q[on]], b, 3:]
                        u, v = (lo - local[on]) * iv[s[on]], (hi - local[on]) * iv[s[on]]
                        first, end = np.minimum(u, v), np.maximum(u, v)
                        t0 = first.max(1)
                        good = (t0 <= end.min(1)) & (t0 > 0) & (t0 < best[on])
                        if self.sparse[i[q[on]]].any() and good.any():        # bars: see through between the rods
                            p = (local[on] + dir_[on] * t0[:, None]) * 16
                            good &= ~self.sparse[i[q[on]]] | (np.floor(p[:, 0] + p[:, 2]) % 4 < 1.5) | (p[:, 1] % 16 < 1.5)
                        best[on[good]], best_ax[on[good]] = t0[good], np.argmax(first[good], 1)
                    on = np.nonzero(~is_box)[0]
                    for sign in (1, -1) if len(on) else ():
                        den = dir_[on, 0] + sign * dir_[on, 2]
                        t0 = ((0 if sign < 0 else 1) - local[on, 0] - sign * local[on, 2]) / np.where(np.abs(den) < 1e-6, 1e-6, den)
                        p = local[on] + dir_[on] * t0[:, None]
                        cell = np.floor(p * 8).astype(np.int64)
                        leaf = mb.rand(c[s[on], 0] * 8 + cell[:, 0], cell[:, 1], c[s[on], 2] * 8 + cell[:, 2], seed=sign + 5) < .75 - .55 * p[:, 1]
                        good = (t0 > 0) & (t0 < best[on]) & (p >= .05).all(1) & (p <= .95).all(1) & leaf
                        best[on[good]], best_ax[on[good]] = t0[good], 0
                    good = best < 1e8
                    hit[s[good]] = True
                    who = live[s[good]]
                    ids[who], point[who], normal_axis[who] = i[q[good]], oo[s[good]] + di[s[good]] * best[good, None], best_ax[good]
            t[live] = go
            axis[live] = np.where(jump, axis[live], ax)
            live = live[~hit]
        return ids, point, normal_axis, tint, rest

    def _sample(self, field, p, outside=0):
        """Light between cells, weighted; solid cells are dark, which shades inner corners."""
        base = np.floor(p - .5).astype(int)
        f = p - .5 - base
        out = np.zeros(len(p))
        h, dd, w = field.shape
        for k in range(8):
            o = np.array([k & 1, k >> 1 & 1, k >> 2])
            at = base + o
            c = np.clip(at, 0, (w - 1, h - 1, dd - 1))
            out += np.prod(np.where(o, f, 1 - f), 1) * np.where((c == at).all(1), field[c[:, 1], c[:, 2], c[:, 0]], outside)
        return out / 15

    def view(self, text: str, size=(800, 500), sky=(190, 212, 232), fine=False):
        """One picture as an RGB array. See the module text for the views."""
        m = self.m
        spec, *flags = text.split("!")
        cut, night, bright = m.h, "night" in flags, "bright" in flags
        for f in flags:
            if f.startswith("cut="):
                cut = int(f[4:]) + 1
            elif f not in ("night", "bright"):
                raise ValueError(f"unknown flag !{f}; use !cut=Y, !night, !bright")
        try:
            word, *rest = spec.split(":")
            numbers = [float(v) for v in ([word] if word not in ("top", "plan", "stand", "eye") else []) + rest]
        except ValueError:
            raise ValueError(f"cannot read the view {text!r}") from None
        width, height = (v * (2 if fine else 1) for v in size)
        rows = max(8, BAND // width)                                         # in strips: a whole picture at once takes more than a gigabyte
        return np.concatenate([self._strip(text, word, list(numbers), cut, night, bright, width, height, y, min(height, y + rows), sky) for y in range(0, height, rows)])

    def _strip(self, text, word, numbers, cut, night, bright, width, height, first, last, sky):
        m = self.m
        sx, sy = np.meshgrid((np.arange(width) + .5) / width * 2 - 1, 1 - (np.arange(first, last) + .5) / height * 2)
        sx, sy = sx.ravel()[:, None] * width / height, sy.ravel()[:, None]
        if word == "plan":
            if not numbers:
                raise ValueError("plan needs a height: plan:64")
            cut = int(numbers[0]) + 1
            wide = numbers[3] if len(numbers) > 3 else max(m.w * height / width, m.d) * 1.03
            x, z = (numbers[1] - m.x0, numbers[2] - m.z0) if len(numbers) > 2 else (m.w / 2, m.d / 2)
            o = np.concatenate([x + sx * wide / 2, np.full_like(sx, cut + 5.0), z - sy * wide / 2], 1)
            d = np.tile([1e-4, -1.0, 1e-4], (len(o), 1))
        else:
            if word in ("stand", "eye"):
                if len(numbers) != 5:
                    raise ValueError("stand needs x:y:z:yaw:pitch")
                x, y, z, yaw, pitch = numbers
                eye, fov = np.array([x - m.x0 + .5 * (x % 1 == 0), y + (1.62 if word == "stand" else 0), z - m.z0 + .5 * (z % 1 == 0)]), 70
                a, b = math.radians(yaw), math.radians(pitch)
                f = np.array([-math.sin(a) * math.cos(b), -math.sin(b), math.cos(a) * math.cos(b)])
            else:
                if word == "top":
                    numbers = [0, 89.9, *(numbers or [1])]
                if len(numbers) < 2:
                    raise ValueError(f"cannot read the view {text!r}: an orbit needs yaw:pitch")
                yaw, pitch, zoom = (numbers + [1])[:3]
                if self._middle is None:
                    span = [np.nonzero((m.a > 0).any(ax))[0] for ax in ((1, 2), (0, 2), (0, 1))]
                    lo, hi = np.array([[s.min(), s.max() + 1] if len(s) else [0, 1] for s in span], float).T
                    self._middle = (lo + hi)[[2, 0, 1]] / 2, max(hi[1] - lo[1], hi[2] - lo[2], (hi[0] - lo[0]) * 1.4)
                centre, reach = self._middle
                target = np.array([numbers[3] - m.x0, numbers[4], numbers[5] - m.z0]) if len(numbers) > 5 else centre
                a, b, fov = math.radians(yaw), math.radians(pitch), 38
                f = -np.array([math.sin(a) * math.cos(b), math.sin(b), math.cos(a) * math.cos(b)])
                eye = target - f * reach * 1.25 / zoom
            right = np.array([-f[2], 0, f[0]]) / math.hypot(f[0], f[2])
            up = np.cross(right, f)
            k = math.tan(math.radians(fov / 2))
            d = f + right * sx * k + up * sy * k
            d /= np.linalg.norm(d, axis=1)[:, None]
            o = np.tile(eye, (len(d), 1))
        ids, p, ax, tint, rest = self._cast(o, d, cut)
        back = np.array((16, 22, 44) if night else sky, float)
        color = back * (1 - .22 * np.clip(d[:, 1:2], 0, 1)) * np.ones((len(d), 1))
        seen = np.nonzero(ids >= 0)[0]
        if len(seen):
            i, q, axis = ids[seen], p[seen], ax[seen]
            sign = -np.sign(d[seen, axis])
            normal = np.zeros((len(seen), 3))
            normal[np.arange(len(seen)), axis] = sign
            up = (axis == 1) & (sign > 0)
            base = np.where((axis == 1)[:, None], self.top[i], self.side[i])
            inside = q - normal * .01
            cell = np.floor(inside).astype(np.int64)
            grain = .93 + .14 * mb.rand(*(np.floor(inside * 8).astype(np.int64).T), seed=1)
            grain *= .97 + .06 * mb.rand(*cell.T, seed=2)
            frac = np.abs(inside - cell - .5)
            frac[np.arange(len(seen)), axis] = 0
            grain *= np.where(self.lined[i] & (frac.max(1) > .455), .84, 1)
            spot = np.where((self.kind[i] == CUBE)[:, None], q + normal * .5, cell + .5 + normal * .15)
            sky_light, lamp = self._sample(self.sky, spot, 15), self._sample(self.block, spot)
            if self.kind[i].max() > CUBE:                                    # small shapes sit inside their own cell
                small = self.kind[i] != CUBE
                own = np.clip(cell, 0, np.array([m.w, m.h, m.d]) - 1)
                sky_light = np.where(small, np.maximum(sky_light, self.sky[own[:, 1], own[:, 2], own[:, 0]] / 15), sky_light)
                lamp = np.where(small, np.maximum(lamp, self.block[own[:, 1], own[:, 2], own[:, 0]] / 15), lamp)
            face = np.where(axis == 1, np.where(sign > 0, 1.0, .52), np.where(axis == 2, .84, .70))
            sun = np.full(len(seen), .62)
            ask = np.nonzero((sky_light > .75) & (normal @ SUN > 0) & (not night))[0]
            if len(ask) and word != "plan":
                blocked = self._cast(q[ask] + normal[ask] * .02, np.tile(SUN, (len(ask), 1)), m.h, shadow=True, far=160)[0] >= 0
                sun[ask] = np.where(blocked, .62, 1.0)
            elif word == "plan":
                sun[:] = 1
            day = sky_light ** 1.8 * (.13 if night else sun)
            lamp = lamp / (4 - 3 * lamp)                                     # the game's curve at the default brightness setting
            lamp = .5 * lamp + .5 * (1 - (1 - lamp) ** 4)
            level = np.stack([1 - (1 - day) * (1 - lamp * k) + e for k, e in ((1, .04), (.86, .04), (.66, .05))], 1)
            if bright or word == "plan":
                level = np.maximum(level, .8 if word == "plan" else .55)
            lit = np.where(self.lamp[i][:, None], base * 1.04, base * np.clip(level, 0, 1.08) * (face * grain)[:, None])
            if cut < m.h:                                                    # sawn rock: flat, with a hint of its own colour
                above = np.clip(cell[:, 1] + 1, 0, m.h - 1)
                x, z = np.clip(cell[:, 0], 0, m.w - 1), np.clip(cell[:, 2], 0, m.d - 1)
                sawn = up & (cell[:, 1] == cut - 1) & self.opaque[m.a[above, z, x]]
                lit[sawn] = base[sawn] * .16 + 40
            color[seen] = lit
        color = tint + rest[:, None] * color
        return np.clip(color, 0, 255).reshape(last - first, width, 3).astype(np.uint8)

    def picture(self, text, size=(800, 500), sky=(190, 212, 232), fine=False):
        """One view as a PIL image."""
        from PIL import Image
        image = Image.fromarray(self.view(text, size, sky, fine))
        return image.resize(size, Image.LANCZOS) if fine else image

    def sheet(self, out, views, size=(800, 500), sky=(190, 212, 232), fine=False, columns=2, most=190_000):
        """Several views in one file, labelled, small enough to read back (at most `most` bytes for JPEG)."""
        from PIL import Image, ImageDraw
        columns = min(columns, len(views))
        page = Image.new("RGB", (size[0] * columns, size[1] * -(-len(views) // columns)))
        for i, text in enumerate(views):
            tile = self.picture(text, size, sky, fine)
            if len(views) > 1:
                ImageDraw.Draw(tile).text((6, 6), text, fill=(200, 30, 60))
            page.paste(tile, (i % columns * size[0], i // columns * size[1]))
        out = Path(out)
        if out.suffix.lower() not in (".jpg", ".jpeg"):
            page.save(out)
            return out
        for quality in range(90, 30, -8):
            page.save(out, quality=quality)
            if out.stat().st_size <= most:
                break
        return out


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("map", type=Path, help="a .schem file")
    parser.add_argument("out", type=Path)
    parser.add_argument("views", nargs="+")
    parser.add_argument("--size", default="800x500")
    parser.add_argument("--sky", default="#BED4E8")
    parser.add_argument("--fine", action="store_true", help="smooth edges, four times slower")
    parser.add_argument("--tint", default="", help="biome colours: grass=#A7CE72,leaf=#7FB069,water=#5DB7EF")
    args = parser.parse_args(argv)
    if not args.map.is_file():
        parser.error(f"{args.map} does not exist")
    if args.map.suffix != ".schem":
        parser.error("give a .schem file (Map.save_schem); .bin files are for the web viewer")
    try:
        size = tuple(int(n) for n in args.size.split("x"))
        tint = dict(p.split("=") for p in args.tint.split(",") if p)
        sky = tuple(int(v) for v in mp._hex(args.sky))
        print(Renderer(mb.load_schem(args.map), tint).sheet(args.out, args.views, size, sky, args.fine))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
