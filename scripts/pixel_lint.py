#!/usr/bin/env python3
"""Look at Minecraft art the way a pixel artist does and name what gives it away as careless or generated.

    python3 scripts/pixel_lint.py PACK_OR_FOLDER_OR_ZIP_OR_PNG_OR_BBMODEL [...]      findings, worst first
    python3 scripts/pixel_lint.py PACK --sheet worst.png                  the worst textures, enlarged, with their findings
    python3 scripts/pixel_lint.py PACK --json                             for a program; --strict makes the exit code 1 when something is bad

What it measures, texture by texture:

    scaled     every pixel is a block of 2x2 or more: saved too large, or drawn by an image model
    mixed      blocks of different size in one picture
    soft       half-transparent rims, left by smoothing
    colours    more colours than the size can carry, many of them nearly the same
    noise      single pixels without a neighbour of their colour
    smooth     long runs of tiny steps: a gradient, not a ramp
    pillow     light follows the distance to the outline instead of a direction
    flat       the shape has one value only
    dull       ramps that only add black and white: no change of hue between light and dark
And over the whole pack: textures of different pixel size side by side, accents that belong to no common palette.

The numbers are limits for a second look, not a verdict: glass is soft on purpose, sand is noisy. Needs Pillow and numpy.
"""
from __future__ import annotations

import argparse
import base64
import colorsys
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

LEVELS = {"bad": 3, "look": 2, "note": 1}
SOFT_ON_PURPOSE = ("glass", "ice", "slime", "honey", "water", "portal", "vignette", "shadow", "overlay", "misc/", "glint", "sky", "cloud", "mask", "effect/", "map/")
# Pictures that carry numbers for a shader, not a drawing.
DATA = ("font/route_", "wardrobe_", "font/figure_", "colormap/", "lightmap", "/lut")
NOISY_ON_PURPOSE = ("sand", "gravel", "dirt", "concrete_powder", "moss", "grass", "leaves", "noise", "static", "star")


def load(path: Path) -> dict[str, Image.Image]:
    """Every PNG under a folder, in a zip, or the file itself."""
    found = {}
    if path.is_dir():
        for file in sorted(path.rglob("*.png")):
            found[file.relative_to(path).as_posix()] = Image.open(file).convert("RGBA")
    elif path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            for name in sorted(n for n in z.namelist() if n.lower().endswith(".png")):
                found[name] = Image.open(io.BytesIO(z.read(name))).convert("RGBA")
    elif path.suffix.lower() == ".bbmodel":
        for i, texture in enumerate(json.loads(path.read_text(encoding="utf-8")).get("textures", [])):
            if texture.get("source", "").startswith("data:"):
                found[f"{path.name}/{texture.get('name') or i}"] = Image.open(io.BytesIO(base64.b64decode(texture["source"].split(",", 1)[1]))).convert("RGBA")
    else:
        found[path.name] = Image.open(path).convert("RGBA")
    return found


def block_size(a: np.ndarray) -> int:
    """The largest n for which the whole picture consists of n x n blocks of one colour."""
    h, w = a.shape[:2]
    for n in (16, 12, 10, 8, 6, 5, 4, 3, 2):
        if h % n == 0 and w % n == 0 and h // n >= 4 and w // n >= 4 and (a == np.repeat(np.repeat(a[::n, ::n], n, 0), n, 1)).all():
            return n
    return 1


def runs(line: np.ndarray) -> np.ndarray:
    """Lengths of the runs of equal colour in every row of a picture."""
    same = (line[:, 1:] == line[:, :-1]).all(-1)
    out = []
    for row in same:
        cut = np.flatnonzero(~row)
        out.append(np.diff(np.concatenate(([-1], cut, [len(row)]))))
    return np.concatenate(out)


def look(name: str, image: Image.Image) -> dict:
    """{"name", "size", "true_size", "colours", "findings": [{"rule", "level", "text"}], "score"}"""
    a = np.asarray(image, np.int16)
    n = block_size(a)
    findings, h, w = [], *a.shape[:2]
    if any(k in name.lower() for k in DATA) or h <= 6 and w >= 32 or a[..., 3].max() < 26:
        return {"name": name, "size": list(image.size), "true_size": [w, h], "colours": 0, "findings": [], "score": 0}
    if len(np.unique(a.reshape(-1, 4), axis=0)) < 4:                           # a plate of one colour may have any size
        n = 1

    def say(rule, level, text):
        findings.append({"rule": rule, "level": level, "text": text})
    if n > 1:
        say("scaled", "bad", f"every pixel is a block of {n}x{n}: the drawing is really {w // n}x{h // n}, save it in that size")
        a = a[::n, ::n]
        h, w = a.shape[:2]
    alpha, solid = a[..., 3], a[..., 3] > 0
    area = int(solid.sum())
    out = {"name": name, "size": list(image.size), "true_size": [w, h], "colours": 0, "findings": findings, "score": 0}
    if area < 12:
        return out
    low = name.lower()
    if n == 1 and min(w, h) >= 32:                                             # sizes mixed inside one picture
        lengths = np.concatenate((runs(a), runs(a.transpose(1, 0, 2))))
        inner = lengths[(lengths > 1) & (lengths < 24)]
        for k in (2, 3, 4):
            if len(inner) > 60 and (inner % k == 0).mean() > .93 and .04 < (lengths == 1).mean() < .4:
                say("mixed", "bad", f"most shapes sit on a grid of {k} pixels but {(lengths == 1).mean():.0%} of the runs are single pixels: two pixel sizes in one picture")
                break
    half = (alpha > 0) & (alpha < 255)
    if not any(k in low for k in SOFT_ON_PURPOSE):
        share = half.sum() / area
        tones = len(np.unique(alpha[half])) if half.any() else 0
        if share > .02 and tones > 6:
            say("soft", "bad" if share > .08 else "look", f"{share:.0%} of the pixels are half transparent in {tones} steps: a smoothed rim, make them full or empty")
    rgb = a[..., :3]
    pixels = rgb[solid]
    colours, counts = np.unique(pixels, axis=0, return_counts=True)
    out["colours"] = len(colours)
    limit = max(10, round(4.2 * area ** .42))                                  # 16x16: about 40 at most, 32x32: 77; hand-made art stays far below
    if len(colours) > limit:
        say("colours", "bad" if len(colours) > 2.2 * limit else "look", f"{len(colours)} colours on {area} pixels; {limit} are plenty, good sprites use 6 to 24")
    if len(colours) > 12:
        order = colours[np.lexsort(colours.T)]
        twins = (np.abs(np.diff(order, axis=0)).max(1) <= 4).mean()
        if twins > .3:
            say("colours", "look", f"{twins:.0%} of the colours have a twin that nobody can tell apart: reduce to one ramp per material")
    # noise: pixels without a neighbour of the same colour, looking at all eight
    key = rgb[..., 0].astype(np.int64) << 16 | rgb[..., 1].astype(np.int64) << 8 | rgb[..., 2]
    key = np.where(solid, key, -1)
    pad = np.pad(key, 1, constant_values=-2)
    alike = sum((pad[1 + dy:h + 1 + dy, 1 + dx:w + 1 + dx] == key) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy)
    alone = ((alike == 0) & solid).sum() / area
    if area >= 40 and not any(k in low for k in NOISY_ON_PURPOSE):
        if alone > .30:
            say("noise", "bad" if alone > .5 else "look", f"{alone:.0%} of the pixels stand alone: draw clusters of at least two or three")
    # smooth: neighbours that differ by a hair, in long rows
    for axis, line, mask in (("rows", rgb, solid), ("columns", rgb.transpose(1, 0, 2), solid.T)):
        step = np.abs(np.diff(line, axis=1)).max(-1)
        tiny = (step > 0) & (step <= 9) & mask[:, 1:] & mask[:, :-1]
        longest = 0
        for row in tiny:
            cut = np.flatnonzero(~row)
            longest = max(longest, int(np.diff(np.concatenate(([-1], cut, [len(row)]))).max()) - 1)
        if longest >= 7 and tiny.mean() > .12:
            say("smooth", "bad", f"{axis} with {longest} tiny steps in a row: a gradient. Use 4 to 6 clear steps")
            break
    value = (.299 * rgb[..., 0] + .587 * rgb[..., 1] + .114 * rgb[..., 2]) / 255
    if min(w, h) >= 12 and area >= 60 and (~solid).mean() > .08:              # a sprite with an outline shape
        depth, left = np.zeros((h, w)), solid.copy()
        for d in range(1, 12):
            if not left.any():
                break
            depth[left] = d
            p = np.pad(left, 1)
            left = left & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
        inside = solid & (depth > 1)
        if inside.sum() > 40 and depth.max() >= 4:
            ys, xs = np.nonzero(inside)
            v = value[inside]
            if v.std() > .04:
                round_ = np.corrcoef(depth[inside], v)[0, 1]
                plane = np.linalg.lstsq(np.c_[xs, ys, np.ones(len(xs))], v, rcond=None)[0]
                lit = np.corrcoef(plane[0] * xs + plane[1] * ys, v)[0, 1] if abs(plane[:2]).max() > 1e-9 else 0
                if round_ > .62 and round_ > lit + .2:
                    say("pillow", "look", "brightest in the middle, dark all round: choose one light, top left, and shade away from it")
    if area >= 100 and min(w, h) >= 12:
        spread = np.percentile(value[solid], 95) - np.percentile(value[solid], 5)
        if spread < .09 and len(colours) > 2:
            say("flat", "look", f"light and dark differ by only {spread:.0%}: the shape disappears at a distance")
    big = colours[np.argsort(-counts)][:16]
    if len(big) >= 5:
        hsv = np.array([colorsys.rgb_to_hsv(*(c / 255)) for c in big])
        tinted = hsv[hsv[:, 1] > .18]
        if len(tinted) >= 5:
            angle = tinted[:, 0] * 2 * np.pi
            near = np.hypot(np.cos(angle).mean(), np.sin(angle).mean())
            turn = np.degrees(np.sqrt(max(0, -2 * np.log(max(near, 1e-9)))))
            if turn < 2.0 and tinted[:, 2].max() - tinted[:, 2].min() > .3:
                say("dull", "note", "light and dark share one hue: let shadows turn towards blue or purple and lights towards yellow")
    out["score"] = sum(LEVELS[f["level"]] ** 2 for f in findings)
    return out


def whole(results: list[dict], images: dict[str, Image.Image]) -> list[dict]:
    """What only shows when all textures of a pack are seen together."""
    notes, groups = [], {}
    for r in results:
        for kind in ("textures/item/", "textures/block/", "textures/gui/", "textures/font/"):
            if kind in r["name"] and r["true_size"][0] >= 8:
                groups.setdefault(kind.split("/")[1], []).append(r) if r["true_size"][0] <= 64 else None
    for kind in ("item", "block"):
        sizes = Counter(r["true_size"][0] for r in groups.get(kind, []) if r["true_size"][1] % r["true_size"][0] == 0)
        total = sum(sizes.values())
        if total >= 8 and len(sizes) > 1:
            main, count = sizes.most_common(1)[0]
            if count / total < .85:
                notes.append({"rule": "density", "level": "look", "text": f"{kind} textures come in {', '.join(f'{s} px ({c})' for s, c in sizes.most_common(4))}: side by side the pixels have different sizes. Choose one, {main} px here"})
    scaled = [r for r in results if any(f["rule"] == "scaled" for f in r["findings"])]
    if len(scaled) > max(3, len(results) * .1):
        notes.append({"rule": "scaled", "level": "bad", "text": f"{len(scaled)} of {len(results)} textures are saved larger than they were drawn"})
    return notes


def sheet(results: list[dict], images: dict[str, Image.Image], out: Path, count: int = 24) -> None:
    from PIL import ImageDraw
    worst = [r for r in results if r["findings"]][:count]
    cell, wide = 150, 6
    rows = max(1, -(-len(worst) // wide))
    board = Image.new("RGB", (wide * cell, rows * (cell + 34)), "#24222e")
    pen = ImageDraw.Draw(board)
    for i, r in enumerate(worst):
        x, y = i % wide * cell, i // wide * (cell + 34)
        m = images[r["name"]]
        k = max(1, (cell - 14) // max(m.size))
        m = m.resize((m.width * k, m.height * k), Image.NEAREST) if max(m.size) < cell else m.crop((0, 0, *(min(s, 4 * cell) for s in m.size)))
        if max(m.size) > cell - 14:
            m.thumbnail((cell - 14, cell - 14), Image.NEAREST)
        for cx in range(0, m.width, 8):                                         # checks behind transparent parts
            for cy in range(0, m.height, 8):
                pen.rectangle((x + 7 + cx, y + 7 + cy, x + 14 + cx, y + 14 + cy), fill="#3a3748" if (cx + cy) // 8 % 2 else "#302e3c")
        board.paste(m, (x + 7, y + 7), m)
        pen.text((x + 6, y + cell - 4), r["name"].split("/")[-1][:22], fill="#f4efe0")
        pen.text((x + 6, y + cell + 10), " ".join(sorted({f["rule"] for f in r["findings"]}))[:24], fill="#ff9d7a")
    board.save(out)


def examine(paths: list[Path]) -> tuple[list[dict], list[dict], dict[str, Image.Image]]:
    images = {}
    for path in paths:
        images.update(load(path))
    results = sorted((look(n, m) for n, m in images.items()), key=lambda r: (-r["score"], r["name"]))
    return results, whole(results, images), images


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--sheet", type=Path, metavar="PNG")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--all", action="store_true", help="also single notes")
    parser.add_argument("--strict", action="store_true", help="exit code 1 when a texture is bad")
    args = parser.parse_args(argv)
    for path in args.paths:
        if not path.exists():
            parser.error(f"{path} does not exist")
    results, notes, images = examine(args.paths)
    if args.sheet:
        sheet(results, images, args.sheet)
    if args.json:
        print(json.dumps({"textures": len(results), "pack": notes, "results": [r for r in results if r["findings"]]}, indent=1))
    else:
        shown = [r for r in results if args.all and r["findings"] or any(f["level"] != "note" for f in r["findings"])]
        print(f"{len(results)} textures, {sum(any(f['level'] == 'bad' for f in r['findings']) for r in results)} bad, {len(shown)} to look at\n")
        for f in notes:
            print(f"  PACK  {f['rule']}: {f['text']}")
        for r in shown[:60]:
            print(f"  {r['name']}  {r['true_size'][0]}x{r['true_size'][1]}, {r['colours']} colours")
            for f in r["findings"]:
                if args.all or f["level"] != "note":
                    print(f"      {f['level']:4} {f['rule']}: {f['text']}")
        if len(shown) > 60:
            print(f"  and {len(shown) - 60} more; --json lists all")
    return int(args.strict and any(f["level"] == "bad" for r in results for f in r["findings"]))


if __name__ == "__main__":
    sys.exit(main())
