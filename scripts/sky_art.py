"""Pictures for sky_kit.py: the sun and the moons of the resource pack, and a preview of the sky computed the way the game does it.

sun(style), moon(name), phase(n)     32x32 textures. The game ADDS them to the sky: black is invisible, dark is faint, so a
                                     dark spot on a moon shows the sky behind it. Moons are stored mirrored, as the game flips them.
strips(moods)                        the whole day from midnight to midnight, one strip per mood
views(moods, tick)                   what a player sees who looks at the sun, at night at a strong glow or the moon

Sky dome, fog, sunrise fan, stars, sun and light follow the 1.21.11 renderer (LevelRenderer, SkyRenderer, FogRenderer, lightmap
shader). The land is only a stage: silhouettes with the true light and the true fog for their distance.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image

import pixel_font
from pack_art import RAMPS

DAY = 24000
SIZE = 32


# ================================================================ sun and moons
def _grid():
    y, x = np.mgrid[0:SIZE, 0:SIZE] - (SIZE - 1) / 2
    return x, y, np.hypot(x, y)


def _canvas():
    return np.zeros((SIZE, SIZE, 3), np.uint8)


def _image(c, mirror=False) -> Image.Image:
    return Image.fromarray(c[:, ::-1] if mirror else c, "RGB").convert("RGBA")


def _dim(rgb, f):
    return tuple(int(v * f) for v in rgb)


SUNS = ("gold", "pale", "star", "ring")


def sun(style: str = "gold") -> Image.Image:
    """gold: disc with a halo in two steps. pale: a disc behind haze. star: fourteen rays, after the bronze drums. ring: an eclipse."""
    if style not in SUNS:
        from sky_kit import SkyError
        raise SkyError(f"no sun {style!r}. There are: {', '.join(SUNS)}")
    c, (x, y, r) = _canvas(), _grid()
    ramp = RAMPS["bone" if style == "pale" else "straw"]
    if style == "ring":
        c[r < 11] = _dim(ramp[2], .35)
        c[r < 9.2] = ramp[5]
        c[r < 7] = 0
        c[(r < 8.4) & (x + y > 6)] = (255, 255, 255)
        return _image(c)
    if style == "star":
        turn = np.abs((np.arctan2(y, x) / (2 * math.pi) * 14) % 1 - .5) * 2     # 1 on a ray, 0 between two
        c[r < 14.6] = _dim(ramp[2], .2)
        c[r < 6 + 8 * turn ** 1.3] = _dim(ramp[3], .75)
    else:
        c[r < 14] = _dim(ramp[2], .1)
        c[r < 11] = _dim(ramp[2], .22)
        c[r < 8.4] = _dim(ramp[3], .48)
    c[r < 6.6] = ramp[4]
    c[r < 5.8] = ramp[5]
    c[r < 4.3] = (255, 255, 246)
    return _image(c)


# An old banyan, three leaf masses with roots that hang down, and Cuoi who sits beside it, as Vietnamese children see them on the
# full moon. One dark colour: gaps between the shapes make them readable, not shading.
BANYAN = """
..........####............
.......##########.........
...##.###########.........
.##############...###.....
########.####...#########.
########..#.##.##########.
.#####.##...##..##########
..#.#...##.##..##.##.##.#.
..#.#....####.##...#..#...
..#.#.....#####....#..#...
..#.#......###.....#......
....#......##.......##....
....#......###......##....
..........####.....##.....
.........##.###....###.#..
.......###..#.###..#####..
""".strip().splitlines()


def _stamp(c, rows, left, top, rgb):
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == "#":
                c[top + j, left + i] = rgb


def moon(name: str) -> Image.Image:
    c, (x, y, r) = _canvas(), _grid()
    if name == "plain":
        ramp = RAMPS["silver"]
        c[r < 9.2] = ramp[3]
        c[r < 8.3] = ramp[4]
        for px, py, pr in ((-3, -3, 2.3), (3, 1, 2.8), (-2, 4, 1.7), (4, -4, 1.3)):
            c[(np.hypot(x - px, y - py) < pr) & (r < 8.3)] = ramp[3]
    elif name == "festival":
        ramp = RAMPS["straw"]
        c[r < 15.9] = _dim(ramp[2], .28)
        c[r < 14.2] = ramp[3]
        c[r < 13.2] = ramp[4]
        c[np.hypot(x + 2.5, y + 3) < 9.5] = ramp[5]
        _stamp(c, BANYAN, 3, 8, _dim(ramp[2], .62))
        c[(r >= 13.2) & (r < 14.2)] = ramp[3]
    elif name == "halo":
        ramp = RAMPS["ice"]
        c[(r < 14.6) & (r > 12.8)] = _dim(ramp[2], .34)
        c[r < 10] = _dim(ramp[1], .3)
        c[r < 7.4] = ramp[4]
        c[np.hypot(x + 1.5, y + 1.5) < 4.6] = ramp[5]
        for px, py, pr in ((3, -2, 1.9), (1, 4, 1.6), (-4, 2.5, 1.2)):
            c[np.hypot(x - px, y - py) < pr] = ramp[3]
    elif name == "torn":                                                     # a half moon behind three rags of cloud
        ramp = RAMPS["silver"]
        c[r < 10.2] = _dim(ramp[1], .4)
        c[(r < 10.2) & (x + .25 * y < 0)] = ramp[4]
        c[(r < 8.8) & (x + .25 * y < -2)] = ramp[5]
        for top, height, left, right in ((9, 2, 0, 19), (15, 3, 7, 31), (21, 1, 3, 17)):
            band = np.zeros((SIZE, SIZE), bool)
            band[top:top + height, left:right] = True
            c[band] = _dim(ramp[1], .45)
    elif name == "ripple":                                                   # every second pair of rows slides sideways, as on moving water
        ramp = RAMPS["teal"]
        for j in range(SIZE):
            shift = (0, 0, 2, 2, 0, 0, -1, -1)[j % 8] * (1 if j > 9 else 0)
            row = np.hypot(np.arange(SIZE) - 15.5 - shift, j - 15.5)
            c[j, row < 11.2] = _dim(ramp[3], .7)
            c[j, row < 10] = ramp[4] if j % 8 not in (3, 7) else _dim(ramp[3], .8)
            c[j, np.hypot(np.arange(SIZE) - 13 - shift, j - 12.5) < 5.6] = ramp[5]
    elif name == "broken":                                                   # a third has come off and drifts away in pieces
        ramp = RAMPS["bone"]
        whole = np.hypot(x + 2, y - 1) < 10.6
        crack = x - 2 - np.array([0, 1, 2, 1, 0, -1, 0, 1])[(np.arange(SIZE) // 2) % 8][:, None] > -.35 * y
        c[whole & ~crack] = ramp[2]
        c[whole & ~crack & (np.hypot(x + 2, y - 1) < 9.4)] = ramp[3]
        c[np.hypot(x + 5.5, y + 2.5) < 4.2] = ramp[4]
        c[np.hypot(x + 6, y - 5) < 2] = ramp[1]
        for left, top, w, h in ((22, 5, 4, 3), (26, 10, 3, 4), (23, 12, 2, 2), (25, 17, 4, 3), (21, 20, 3, 3), (28, 22, 2, 2), (24, 25, 2, 1)):
            c[top:top + h, left:left + w] = ramp[2]
            c[top, left:left + w - 1] = ramp[3]
    elif name == "ice_crescent":
        ramp = RAMPS["ice"]
        c[r < 11.4] = _dim(ramp[0], .55)
        sickle = (r < 11.4) & (np.hypot(x + 4.6, y + 1.4) > 10.4)
        c[sickle] = ramp[4]
        c[sickle & (np.hypot(x + 3.2, y + 1) > 11)] = ramp[5]
    elif name == "jade":                                                     # a jade disc with a hole, one half in shade
        ramp = RAMPS["verdigris"]
        c[(r < 11.2) & (r > 2.6)] = ramp[4]
        c[(r < 11.2) & (r > 2.6) & (x + .4 * y < -2.5)] = _dim(ramp[2], .8)
        c[(r < 10) & (r > 3.8) & (x - .3 * y > 1.5)] = ramp[5]
        for k in range(8):                                                   # the grains carved into such discs
            gx, gy = 7 * math.cos(k * math.pi / 4 + .4), 7 * math.sin(k * math.pi / 4 + .4)
            c[np.hypot(x - gx, y - gy) < .9] = _dim(ramp[3], .85)
    elif name == "blood":
        ramp = RAMPS["blood"]
        c[r < 13] = _dim(ramp[1], .45)
        c[r < 11.2] = ramp[2]
        c[np.hypot(x + 2, y + 2.4) < 8.4] = ramp[3]
        c[np.hypot(x + 3.4, y + 4) < 4.4] = ramp[4]
        c[(np.hypot(x - 4, y - 3) < 2.6) | (np.hypot(x + 4, y - 5) < 1.8)] = ramp[1]
    else:
        raise ValueError(f"no moon {name!r}")
    return _image(c, mirror=True)


def phase(n: int) -> Image.Image:
    """The ordinary moon in one of its eight phases, 0 = full, 4 = new."""
    c = np.asarray(moon("plain").convert("RGB"))[:, ::-1].copy()
    x, y, r = _grid()
    lit = math.cos(n * math.pi / 4)                                           # 1 full, -1 new
    edge = np.sqrt(np.maximum(0, 9.2 ** 2 - y ** 2)) * lit
    dark = (x > edge) if n < 4 else (x < -edge)
    if n:
        c[dark & (r < 9.2)] = _dim(RAMPS["silver"][0], .5)
    return _image(c, mirror=True)


# ================================================================ the state of the sky at one moment
class State:
    """Everything the renderer needs, colours as arrays 0..1, after the game's own changes for rain and thunder."""

    def __init__(self, mood, tick: float, weather: str | None = None, view=14):
        w = weather or mood.step("weather", tick, "clear")
        get = lambda n: np.array(mood.at(n, tick)) / (255 if len(mood.at(n, tick)) > 1 else 1)
        self.sky, self.fog, self.light = get("sky"), get("horizon"), get("light")
        self.glow, self.clouds = get("glow"), get("clouds")
        self.bright, self.stars, self.start, self.end, self.cloud_height = (float(mood.at(n, tick)[0]) for n in ("bright", "stars", "near", "haze", "cloud_height"))
        self.view, self.weather, self.mood, self.tick = view * 16, w, mood, tick
        from sky_kit import clock_angle
        self.sun = math.radians(clock_angle(tick % DAY))
        self.rain = 0.0
        if w != "clear":
            hard = w == "thunder"
            grey = lambda c, light, amount: np.array([*(c[:3] + (np.dot(c[:3], (.3, .59, .11)) * light - c[:3]) * amount), *c[3:]])
            night, a = np.array((122, 122, 255)) / 255, .527 if hard else .3125
            self.sky, self.clouds = grey(self.sky, *((.24, .94) if hard else (.6, .75))), grey(self.clouds, *((.095, .94) if hard else (.24, .5)))
            self.fog = self.fog * ((.25, .25, .3) if hard else (.5, .5, .6))
            self.glow = self.glow * ((.25, .25, .3, 1) if hard else (.5, .5, .6, 1))
            self.light, self.bright, self.stars = self.light + (night - self.light) * a, self.bright + (.24 - self.bright) * a, 0.0
            self.start -= 160
            self.end = max(min(96, self.end), self.end - 256)
            self.rain = 1.0

    def fog_towards(self, side):
        """Fog colour for a player whose view points towards the sun by `side` (cosine)."""
        f = np.clip(side, 0, 1)[..., None] * self.glow[3]
        fog = self.fog + (self.glow[:3] - self.fog) * f
        far = min(512 / 16, self.view / 16)
        return fog + (self.sky - fog) * (1 - min(1, .25 + .75 * far / 32) ** .25)

    def lamp(self):
        """Colour of a block under the open sky, screen brightness at the middle of the slider."""
        c = self.light * self.bright
        c = c + (.75 - c) * .04
        top = max(c.max(), 1e-6)
        c = c + (c * ((1 - (1 - top) ** 4) / top) - c) * .5
        return np.clip(c + (.75 - c) * .04, 0, 1)

    def haze(self, distance, view=None):
        """Share of fog at a distance."""
        near = (distance - self.start) / max(1e-6, self.end - self.start)
        edge = view or self.view
        return np.clip(np.maximum(near, (distance - .9 * edge) / (.1 * edge)), 0, 1)


def _sprite(rgb, rays, angle, half, image, flipped, strength):
    """Add a sun or moon: a flat square 100 blocks away that turns around the north-south axis."""
    middle = np.array((-math.sin(angle), math.cos(angle), 0))
    down = np.array((-math.cos(angle), -math.sin(angle), 0))
    depth = rays @ middle
    on = depth > .05
    u, v = np.where(on, rays[..., 2] / np.where(on, depth, 1), 9) * 100 / half, np.where(on, rays @ down / np.where(on, depth, 1), 9) * 100 / half
    if flipped:
        u, v = -u, -v
    hit = (np.abs(u) < 1) & (np.abs(v) < 1)
    texels = np.asarray(image.convert("RGB"), float) / 255
    n = texels.shape[0]
    rgb[hit] += texels[np.clip(((v[hit] + 1) / 2 * n).astype(int), 0, n - 1), np.clip(((u[hit] + 1) / 2 * n).astype(int), 0, n - 1)] * strength


@lru_cache(maxsize=1)
def star_field() -> np.ndarray:
    """The game's 1500 stars: its random generator with its seed."""
    seed = (10842 ^ 0x5DEECE66D) & ((1 << 48) - 1)

    def bits(n):
        nonlocal seed
        seed = (seed * 0x5DEECE66D + 11) & ((1 << 48) - 1)
        return seed >> (48 - n)
    out = []
    for _ in range(1500):
        p = np.array([bits(24) / (1 << 24) * 2 - 1 for _ in range(3)])
        size = .15 + bits(24) / (1 << 24) * .1
        length = float(p @ p)
        if .01 < length < 1:
            bits(26), bits(27)
            out.append((*(p / math.sqrt(length)), size))
    return np.array(out)


def dome(s: State, rays, side) -> np.ndarray:
    """Colour of the sky for unit vectors (x east, y up, z south). side: cosine between the camera and the sun's side."""
    fog = np.broadcast_to(s.fog_towards(np.asarray(side, float)), rays.shape)
    up = rays[..., 1]
    f = np.where(up > 1e-4, np.clip(16 / np.maximum(up, 1e-4) / min(512, s.view), 0, 1), 1)[..., None]
    rgb = s.sky + (fog - s.sky) * f
    a = s.glow[3]
    if a > .001:                                                              # the fan: 16 triangles around the horizon
        west = 1 if math.sin(s.sun) < 0 else -1                              # morning: the fan stands in the east
        ring = [np.array((west * math.cos(t) * 120, 40 * a * math.cos(t), math.sin(t) * 120)) for t in np.linspace(0, 2 * math.pi, 17)]
        apex, best = np.array((west * 100., 0, 0)), np.zeros(rays.shape[:-1])
        for p, q in zip(ring, ring[1:]):
            m = np.linalg.inv(np.array((apex, p, q)).T)
            k = rays @ m.T
            best = np.where((k > -1e-9).all(-1), np.maximum(best, k[..., 0] / np.maximum(k.sum(-1), 1e-9)), best)
        rgb = rgb + (s.glow[:3] - rgb) * (best * a)[..., None]
    return rgb


def bodies(s: State, rgb, rays, sun_image, moon_image):
    _sprite(rgb, rays, s.sun, 30, sun_image, False, 1 - s.rain)
    _sprite(rgb, rays, s.sun + math.pi, 20, moon_image, True, 1 - s.rain)


@lru_cache(maxsize=1)
def _cloud_map() -> np.ndarray:
    """An own pattern of about the density of the game's clouds."""
    rng = np.random.default_rng(7)
    n, field = 128, np.zeros((128, 128))
    for size, weight in ((8, 1), (4, .9), (2, .4)):
        coarse = rng.random((n // size, n // size))
        grid = np.arange(n) / size
        i, f = grid.astype(int) % (n // size), (grid % 1)
        j = (i + 1) % (n // size)
        row = coarse[i] * (1 - f)[:, None] + coarse[j] * f[:, None]
        field += weight * (row[:, i] * (1 - f) + row[:, j] * f)
    return field > np.quantile(field, .82)


def clouds(s: State, rgb, rays, eye=70.0, shift=(0.0, 0.0)):
    """Slabs of 12 x 4 x 12 blocks: seen from below the underside is at 70 percent, the sides at 80 to 90."""
    if s.clouds[3] < .01:
        return
    cells, done = _cloud_map(), np.zeros(rays.shape[:-1], bool)
    for level, shade in ((0, .7), (1.3, .85), (2.6, .85), (4, .9)):
        rise = s.cloud_height + level - eye
        far = np.where(rays[..., 1] * rise > 1e-4, rise / np.where(np.abs(rays[..., 1]) > 1e-6, rays[..., 1], 1), 1e9)
        px, pz = (rays[..., 0] * far + shift[0]) // 12, (rays[..., 2] * far + shift[1]) // 12
        hit = (far < 1900) & cells[(px % 128).astype(int), (pz % 128).astype(int)] & ~done
        done |= hit
        a = (s.clouds[3] * (1 - far / 2048))[hit][:, None]
        rgb[hit] += (s.clouds[:3] * shade - rgb[hit]) * a


# ================================================================ a stage: land in four depths
def _ridge(n, seed, rough, height):
    """A silhouette in steps of whole blocks."""
    rng = np.random.default_rng(seed)
    line = np.zeros(n)
    for k in (2, 3, 5, 9, 17):
        line += np.interp(np.linspace(0, k, n), np.arange(k + 1), rng.random(k + 1)) / k ** rough
    line -= line.min()
    return line / line.max() * height


TREE = ["....###....", "..#######..", ".#########.", "###########", "###.###.###", ".#...#...#.", ".....#.....", ".....##....", "....###...."]
PALM = ["..##.##..", ".#######.", "##.###.##", "#..##...#", "...#.....", "...#.....", "...##....", "....#....", "....#....", "....#....", "....##...", "....##..."]
PINE = ["...#...", "..###..", "...#...", "..###..", ".#####.", "..###..", ".#####.", "#######", "...#..."]
HALL = ["#.........................#", "##.......#########.......##", ".#########################.", "...#####################...", "....###################....", "..#.....................#..", ".#########################.", "...#..#..#.......#..#..#...",
        "...#..#..#.......#..#..#...", "...#..#..#.......#..#..#...", ".#########################."]
HUT = ["......#......", "....#####....", "..#########..", "#############", "..#.......#..", "..#.......#..", "..#########..", "..#.......#.."]


def stage(width, height, horizon, unit) -> list[tuple[float, np.ndarray]]:
    """[(distance in blocks, mask)], far to near. unit: pixels per block at a distance of 100."""
    out = []
    def layer(distance, seed, rough, tall, sink, props=()):
        line = horizon + sink - _ridge(width, seed, rough, tall)
        mask = np.arange(height)[:, None] >= np.round(line)[None]
        for rows, at in props:
            x = int(at * width)
            top = int(round(line[min(width - 1, x + len(rows[0]) // 2)])) - len(rows) + 1
            for j, row in enumerate(rows):
                for i, ch in enumerate(row):
                    if ch == "#" and 0 <= top + j < height and 0 <= x + i < width:
                        mask[top + j, x + i] = True
        out.append((distance, mask))
    layer(210, 11, .5, 24 * unit, 2)
    layer(120, 23, .5, 13 * unit, 6 * unit, [(PINE, p) for p in (.05, .08, .1, .31, .335, .36, .55, .575, .83, .855, .88)])
    layer(55, 5, .6, 9 * unit, 13 * unit, [(PALM, .15), (PALM, .19), (HUT, .37), (TREE, .43), (HALL, .62), (PALM, .72), (TREE, .95)])
    layer(20, 31, .6, 8 * unit, 23 * unit, [(TREE, .015), (PALM, .27), (HUT, .8), (PALM, .87)])
    return out


GROUND = {210: .5, 120: .56, 55: .66, 20: .42}


def _land(s: State, rgb, masks, side, column=None):
    grass = np.array([int(s.mood.spec.get("grass", "#91bd59")[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    for distance, mask in masks:
        body = grass * GROUND[distance] * s.lamp()
        fog = s.fog_towards(np.asarray(side, float))
        shown = body + (fog - body) * float(s.haze(distance))
        if column is None:
            rgb[mask] = shown
        else:
            rgb[mask[:, column], column] = shown


def _to_image(rgb, zoom) -> Image.Image:
    image = Image.fromarray((np.clip(rgb, 0, 1) * 255 + .5).astype(np.uint8), "RGB")
    return image.resize((image.width * zoom, image.height * zoom), Image.Resampling.NEAREST)


def strip(mood, sun_image, width=480, height=112, horizon=84) -> np.ndarray:
    """Midnight to midnight from left to right, every column one moment, always looking at the sun's side of the sky."""
    rgb = np.zeros((height, width, 3))
    masks = stage(width, height, horizon, 1.0)
    up = np.radians(np.clip((horizon - np.arange(height) - .5) / horizon * 90, -8, 90))
    states = [State(mood, ((x + .5) / width * 24 - 6) * 1000 % DAY) for x in range(width)]
    for x, s in enumerate(states):
        way = 1 if math.sin(s.sun) < 0 else -1
        rays = np.stack([way * np.cos(up), np.sin(up), np.zeros_like(up)], -1)
        rgb[:, x] = dome(s, rays, 1.0)
    # stars and clouds are drawn flat, in the strip's own pixels
    stars = star_field()
    for k, (sx, sy, _, size) in enumerate(stars[:420]):
        x, y = int((sx + 1) / 2 * width) % width, int((1 - abs(sy)) * (horizon - 8))
        rgb[y, x] += (states[x].stars ** 2) * (1 if size > .2 else .6)
    texture = lambda im: np.asarray(im.convert("RGB"), float) / 255
    for image, first in ((texture(sun_image), 0), (texture(moon(mood.moon))[:, ::-1], 12)):
        for h in (6.4, 9, 12, 15, 17.6):
            x = int((h + first) % 24 / 24 * width)
            s = states[x]
            tilt = math.asin(max(-1, min(1, math.cos(s.sun + (math.pi if first else 0)))))
            y = int(horizon - math.degrees(tilt) / 90 * horizon * .86) - 2
            for j in range(SIZE):
                for i in range(SIZE):
                    yy, xx = y - SIZE // 2 + j, x - SIZE // 2 + i
                    if 0 <= yy < horizon + 3 and 0 <= xx < width:
                        rgb[yy, xx] += image[j, i] * (1 - s.rain)
    rng = np.random.default_rng(3)
    for k in range(26):
        x, y, w = int(rng.integers(-10, width)), int(rng.integers(30, 66)), int(rng.integers(3, 8)) * 4
        for dy, cut, shade in ((0, 4, .95), (1, 4, .95), (2, 0, .85), (3, 0, .85), (4, 0, .7)):
            for i in range(cut, w - cut):
                if 0 <= x + i < width:
                    c = states[x + i].clouds
                    rgb[y + dy, x + i] += (c[:3] * shade - rgb[y + dy, x + i]) * c[3] * .85
    for x, s in enumerate(states):
        _land(s, rgb, masks, 1.0, x)
        if s.rain:
            for y in range((x * 7) % 11, height, 11):
                if (x * 13 + y) % 3:
                    rgb[y:y + 4, x] += (np.array((.62, .7, .8)) - rgb[y:y + 4, x]) * .35
    return np.clip(rgb, 0, 1)


INK, FAINT, PAPER = (0xF4, 0xEF, 0xE0), (0x8C, 0x88, 0x92), (0x17, 0x15, 0x1C)


def strips(moods, sun_style="gold", zoom=2) -> Image.Image:
    """A sheet: name, then the strip with a scale of hours."""
    sun_image, pad, head, scale = sun(sun_style), 8, 13, 11
    rows = [strip(m, sun_image) for m in moods]
    h, w = rows[0].shape[:2]
    sheet = Image.new("RGB", (w + 2 * pad, (h + head + scale + 4) * len(rows) + pad), PAPER)
    for i, (m, row) in enumerate(zip(moods, rows)):
        y = pad + i * (h + head + scale + 4)
        name = pixel_font.picture(m.title, "bold", ink="#F4EFE0")
        sheet.paste(name, (pad, y - 4), name)
        sheet.paste(_to_image(row, 1), (pad, y + head))
        for hour in range(0, 25, 3):
            x = pad + round(hour / 24 * (w - 1))
            sheet.paste(FAINT, (x, y + head + h, x + 1, y + head + h + 2))
            label = pixel_font.picture(str(hour), "text", ink="#8C8892")
            sheet.paste(label, (max(pad, min(pad + w - label.width, x - label.width // 2)), y + head + h + 1), label)
    return sheet.resize((sheet.width * zoom, sheet.height * zoom), Image.Resampling.NEAREST)


def facing(mood, tick) -> tuple[int, str]:
    """(yaw, word) of the side with most to see: the sun, at night a strong glow such as an aurora, otherwise the moon."""
    s = State(mood, tick)
    sunward = math.cos(s.sun) > -.12 or s.glow[3] > .5                        # the glow always stands on the side of the sun
    side = -math.sin(s.sun) if sunward else math.sin(s.sun)                   # x of what is looked at
    return (-90, "east") if side >= 0 else (90, "west")


def view(mood, tick, sun_image=None, yaw=None, pitch=-12.0, fov=70.0, width=320, height=180, land=True, eye=70.0, drift=0.0) -> np.ndarray:
    """The picture of a player at one moment. yaw as in the game: 90 looks west, -90 east; default: see facing().
    drift: blocks the clouds have moved."""
    s = State(mood, tick)
    if yaw is None:
        yaw = facing(mood, tick)[0]
    scale = math.tan(math.radians(fov / 2)) / (height / 2)
    px, py = (np.arange(width) + .5 - width / 2) * scale, (height / 2 - np.arange(height) - .5) * scale
    yr, pr = math.radians(yaw), math.radians(pitch)
    ahead = np.array((-math.sin(yr) * math.cos(pr), -math.sin(pr), math.cos(yr) * math.cos(pr)))
    right = np.array((-math.cos(yr), 0, -math.sin(yr)))
    above = np.cross(right, ahead)
    rays = ahead + px[None, :, None] * right + py[:, None, None] * above
    rays /= np.linalg.norm(rays, axis=-1, keepdims=True)
    side = (-1 if math.sin(s.sun) > 0 else 1) * ahead[0]
    rgb = dome(s, rays, side)
    bodies(s, rgb, rays, sun_image or sun(), moon(mood.moon))
    if s.stars * (1 - s.rain) > .01:
        angle, field = s.sun, star_field()                                    # stars turn with the sun, around the north-south axis
        x, y, z = field[:, 0], field[:, 1], field[:, 2]
        ty, tz = y * math.cos(angle) - z * math.sin(angle), y * math.sin(angle) + z * math.cos(angle)
        world = np.stack([-tz, ty, x], -1)
        depth = world @ ahead
        sx, sy = (world @ right / np.maximum(depth, 1e-6)) / scale + width / 2, height / 2 - (world @ above / np.maximum(depth, 1e-6)) / scale
        for u, v, d, size in zip(sx, sy, depth, field[:, 3]):
            if d > .1 and 0 <= u < width and 0 <= v < height:
                rgb[int(v), int(u)] += s.stars ** 2 * (1 if size > .2 else .65)
    clouds(s, rgb, rays, eye, (drift, 0.0))
    if land:
        flat = int(np.argmin(np.abs(rays[:, width // 2, 1])))
        _land(s, rgb, stage(width, height, flat, width / 300), side)
    if s.rain:
        rng = np.random.default_rng(1)
        for _ in range(500):
            x, y, n = int(rng.integers(width)), int(rng.integers(height)), int(rng.integers(4, 9))
            rgb[y:y + n, x] += (np.array((.62, .7, .8)) - rgb[y:y + n, x]) * .4
    return np.clip(rgb, 0, 1)


def views(moods, tick, sun_style="gold", yaw=None, zoom=2) -> Image.Image:
    cells = [view(m, tick, sun(sun_style), yaw) for m in moods]
    h, w = cells[0].shape[:2]
    across = 1 if len(cells) == 1 else 2 if len(cells) <= 4 else 3
    down = -(-len(cells) // across)
    sheet = Image.new("RGB", (across * (w + 4) + 4, down * (h + 18) + 4), PAPER)
    for i, (m, c) in enumerate(zip(moods, cells)):
        x, y = 4 + i % across * (w + 4), 4 + i // across * (h + 18)
        name = pixel_font.picture(m.title, "bold", ink="#F4EFE0")
        sheet.paste(name, (x, y - 4), name)
        sheet.paste(_to_image(c, 1), (x, y + 13))
    return sheet.resize((sheet.width * zoom, sheet.height * zoom), Image.Resampling.NEAREST)
