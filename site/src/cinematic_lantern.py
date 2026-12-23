"""The last lantern: an 18 second film made of bones and cubes in one .bbmodel.

The bridge runs along X, the traveller walks towards -X, the guardian stands behind it at +Z.
Huge scenery is drawn small and scaled up inside the clip, so it stays cheap to store.
"""
import math, sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from bbmodel_writer import CLEAR, h, pick, ramp
from model_kit import Kit

m = Kit("cinematic_lantern", density=2)
SIDE = {-1: "left", 1: "right"}
END = 18.0
CUTS = [0, 3.2, 5.8, 8.4, 10.1, 12.3, 14.8, END]
OUT, EYES, SLAM, TOUCH, RELIT = 5.0, 6.35, 9.45, 13.35, 13.6   # story beats

# ---------------------------------------------------------------- colours
STONE = ramp("141b2b", "202b3f", "303e55", "44546c", "5d6f86", "7e90a2", "a5b4bd")
BRICK = ramp("171c2c", "262e43", "38435b", "4d5a72", "68768a", "8995a3", "aeb8bf")
MOSS = ramp("172b32", "20393b", "2c4a43", "41624e", "67805c")
HAZE = ramp("1c2740", "26344f", "30415f", "3b4e6e", "485e7f", "587090")
HMOSS = ramp("1d3040", "263d4b", "304b55", "3e5c60")
CLOAK = ramp("2c1024", "4a1a2c", "732a34", "9c4238", "c46546")
WOOD = ramp("2a1a1c", "432a24", "63402e", "855a3a")
IRON = ramp("141620", "252938", "3b4254", "5b6578")
SCARF = ramp("6b3d1f", "a06a2a", "cf9a3e", "eac468")
WARM = [np.array(c[:3], float) for c in ramp("2a1620", "4d2622", "7c3f26", "b0662f", "dc9444", "f6c266", "ffe6a4")]
FIRE = ramp("e8772a", "f9a63a", "ffd268", "fff3c0")
TEAL = ramp("1f9aa0", "4fd6cc", "a5fff0", "e8fffa")
SKY = ramp("0d1222", "111930", "17223f", "1f2f50", "2a3f63", "3a5377", "4d6b8b")
MIST = ramp("2b3b59", "374b6b", "476080", "5c7895")
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
bayer = lambda u, v: (BAYER[v % 4][u % 4] + .5) / 16

# ---------------------------------------------------------------- tileable tables
def noise(n, cells, seed):
    g = np.random.default_rng(seed).random((cells, cells))
    t = np.arange(n) * cells / n
    i = t.astype(int); f = t - i; f = f * f * (3 - 2 * f); j = (i + 1) % cells
    a = g[i][:, i] * (1 - f) + g[i][:, j] * f
    b = g[j][:, i] * (1 - f) + g[j][:, j] * f
    return a * (1 - f[:, None]) + b * f[:, None]

def cracked(n, points, width, seed):
    """Rock shade table: broad patches, plates split by cracks, a lit lip under each crack."""
    rng = np.random.default_rng(seed)
    pts = rng.random((points, 2)) * n
    y, x = np.mgrid[0:n, 0:n].astype(float)
    x = x + 9 * (noise(n, 16, seed + 1) - .5); y = y + 9 * (noise(n, 16, seed + 2) - .5)
    d = np.stack([np.hypot((x - px + n / 2) % n - n / 2, ((y - py + n / 2) % n - n / 2) * 1.25) for px, py in pts])
    order = np.sort(d, 0)
    who = np.argmin(d, 0)
    crack = order[1] - order[0] < width
    plate = rng.random(points)[who]
    t = 2.35 + 1.1 * (plate - .5) + 1.5 * (noise(n, 8, seed + 3) - .5) + 1.1 * (noise(n, 32, seed + 4) - .5)
    t = np.round(t * 2) / 2
    t[np.roll(crack, -1, 0) & ~crack] += 1       # row above the crack in world space
    t[crack] = .5
    return t.tolist()

ROCK = cracked(256, 46, 1.5, 11)    # 1 unit per cell
FINE = cracked(256, 60, 1.6, 23)    # half a unit per cell
PATCH = noise(256, 20, 5).tolist()
FACE_AXES = {"north": (0, 1, 2), "south": (0, 1, 2), "east": (2, 1, 0), "west": (2, 1, 0), "up": (0, 2, 1), "down": (0, 2, 1)}

def stone(r=STONE, base=0., moss=0., fine=False, edge=True, green=MOSS):
    """Weathered rock. moss 0..1 = how far growth covers the top and drips down the sides."""
    table, k = (FINE, 2) if fine else (ROCK, 1)
    def f(face, p, u, v, w, hh):
        a, b, n = FACE_AXES[face]
        s = int(p[n] // 6) * 29
        x, y = int(p[a] * k + s) & 255, int(p[b] * k + s * 3) & 255
        i = table[y][x] + base
        px = 1 if fine else 2
        if face == "up": i += .7
        elif face == "down": i -= 1
        elif edge:
            if v < px and PATCH[y][x] > .35: i += 1
            elif v >= hh - 2 * px: i -= .7
            if min(u, w - 1 - u) < px and PATCH[y][x] > .55: i += .6
        if moss:
            g = PATCH[(y * 2) & 255][(x * 2) & 255]
            if face == "up" and g > 1 - moss: return pick(green, 1.2 + 3 * (g - .4))
            drip = moss * (26 if not fine else 8) * (PATCH[7][(x * 3) & 255] - .25)
            if face not in ("up", "down") and v // 2 < drip:
                return pick(green, 2.6 - 2.2 * (v / 2) / max(1, drip) + (g - .5) * 1.5)
        return pick(r, i)
    return f

# Deck: flagstones that repeat every 80 units, so segments and light pools share tiles.
def make_deck():
    t = [[0.] * 160 for _ in range(96)]
    for row in range(4):
        x, k = (row * 13) % 20, 0
        while x < 160 + (row * 13) % 20:
            w = min([26, 34, 22, 30][(k + row) % 4], 160 + (row * 13) % 20 - x)
            if 160 + (row * 13) % 20 - x - w < 12: w = 160 + (row * 13) % 20 - x
            shade = 2.1 + 1.5 * h("flag", row, k)
            for i in range(w):
                for j in range(24):
                    s = shade + (.8 if j == 1 or i == 1 else 0) - (.6 if j >= 21 or i >= w - 2 else 0)
                    if i == 0 or j == 0 or (i + j < 4 and h(row, k) > .5): s = .4
                    if abs(i - 8 - j * .5 - 3 * h(row, k, j // 5)) < 1 and h("cr", row, k) > .55: s = .9
                    t[row * 24 + j][(x + i) % 160] = s
            x += w; k += 1
    return t
DECK = make_deck()

def deck(face, p, u, v, w, hh):
    if face != "up": return wall()(face, p, u, v, w, hh)
    x, z = int(p[0] * 2) % 160, int((p[2] + 24) * 2) % 96
    g = PATCH[z * 2 & 255][int(x * 1.6) & 255]          # 160 columns span the whole table: seamless
    if g > .7 and DECK[z][x] < 3: return pick(MOSS, 1 + (g - .7) * 9)
    return pick(BRICK, DECK[z][x])

def wall(base=0., moss=0.):
    """Coursed masonry, repeats every 80 units."""
    def f(face, p, u, v, w, hh):
        a, b, _ = FACE_AXES[face]
        x, y = int(p[a] * 2) % 160, int((p[b] + 240) * 2)
        row = y // 12; q = (x + (row % 2) * 10) % 160; col = q // 20
        i = 2 + 1.4 * h("w", row % 20, col) + base + (.6 if face == "up" else 0)
        jx, jy = q % 20, y % 12
        if jx == 0 or jy == 0: i = .7 + base
        elif jy == 11 or jx == 1: i += .7
        if v < 2 and face != "up": i += .7
        if moss and face not in ("up", "down") and v < moss * 22 * (PATCH[9][(x * 2) & 255] - .3): return pick(MOSS, 2.6 - v * .2)
        if moss and face == "up" and PATCH[y & 255][x] > .6: return pick(MOSS, 2.4)
        return pick(BRICK, i)
    return f

NORM = {"north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0)}
def warmed(paint, light, reach, floor=.07, gain=1.):
    """Repaint a surface as lit by a flame at `light`; texels it does not reach are holes."""
    def f(face, p, u, v, w, hh):
        d = [a - b for a, b in zip(light, p)]; r = math.sqrt(sum(a * a for a in d)) + 1e-6
        nl = max(0, sum(a * b for a, b in zip(d, NORM[face])) / r)
        k = gain * (1 - r / reach) * (.3 + .7 * min(1, nl * 1.6)) + .02 * (bayer(u, v) - .5)
        if k < floor: return CLEAR
        c = paint(face, p, u, v, w, hh)
        if not c[3] or c[0] < 14: return CLEAR
        k = math.ceil(min(1, k * 1.25) * 5) / 5
        i = min(5.99, (.3 * c[0] + .6 * c[1] + .1 * c[2]) / 255 * 6.5 + k * 3.1)
        q = WARM[int(i)] * (1 - i % 1) + WARM[int(i) + 1] * (i % 1)
        mix = min(1, .12 + 1.15 * k); q = q * mix + np.array(c[:3]) * (1 - mix)
        return tuple(int(min(255, n) / 6) * 6 for n in q) + (255,)
    return f

def put(bone, name, lo, hi, paint, rot=None, glow=False, skip=(), lit=None, origin=None):
    """Add a cube; lit = (bone, light, reach[, gain]) also adds its fire-lit skin on that bone."""
    m.cube(bone, name, lo, hi, paint, rot=rot, glow=glow, skip=skip, origin=origin)
    if lit:
        g = .12
        o = origin or [(a + b) / 2 for a, b in zip(lo, hi)]
        m.cube(lit[0], name + "_lit", [a - g for a in lo], [b + g for b in hi],
               warmed(paint, lit[1], lit[2], gain=lit[3] if len(lit) > 3 else 1.), rot=rot, origin=o, skip=tuple(skip) + tuple(lit[4] if len(lit) > 4 else ()))

flat = lambda c: (lambda *a: c)
def nth(word, k):
    """lamp, lamp2, lamp3: the way Blockbench counts copies."""
    return f"{word}{k + 1}" if k else word
tracks = {}
def key(bone, channel, keys): tracks.setdefault(bone, {}).setdefault(channel, []).extend(keys)
def show(bone, *spans):
    """Visible only inside the given (start, end) spans."""
    ks = [] if spans and spans[0][0] <= 0 else [(0, (0, 0, 0), "step")]
    for a, b in spans:
        ks.append((max(0, a), (1, 1, 1), "step"))
        if b < END: ks.append((b, (0, 0, 0), "step"))
    key(bone, "scale", ks)

# ---------------------------------------------------------------- far scenery (stored small)
def far(name, k, at=(0, 0, 0)):
    """A bone whose cubes are written at 1/k size on a shelf behind the set and blown up by the clip."""
    p = (0, 0, 700)
    m.bone(name, p)
    key(name, "scale", [(0, (k, k, k), "step")])
    key(name, "position", [(0, tuple(a - b for a, b in zip(at, p)), "linear")])
    def add(n, lo, hi, paint, **kw):
        m.cube(name, n, [c / k + q for c, q in zip(lo, p)], [c / k + q for c, q in zip(hi, p)], paint, **kw)
    return add

HALF = 600
def sky(moonlit):
    def f(face, p, u, v, w, hh):
        t = v / hh
        i = 6.4 * max(0, (t - .12) / .66) ** 1.25
        if moonlit: i += 1.9 * max(0, 1 - math.hypot(u - w * .735, (v - hh * .33) * 1.1) / 74)
        i = min(6, i)
        i = math.floor(i) + (1 if i % 1 > .25 + .5 * bayer(u // 2, v // 2) else 0)
        s = h("star", u, v)
        if s > .9965 and t < .62: return (206, 222, 240, 255) if s > .9988 else (112, 134, 168, 255)
        return pick(SKY, i)
    return f
S = far("sky", 8)
y0, y1 = -200, 600
S("south", (-HALF, y0, HALF), (HALF, y1, HALF), sky(True), glow=True, skip=("south",))
S("north", (-HALF, y0, -HALF), (HALF, y1, -HALF), sky(False), glow=True, skip=("north",))
S("east", (HALF, y0, -HALF), (HALF, y1, HALF), sky(False), glow=True, skip=("east",))
S("west", (-HALF, y0, -HALF), (-HALF, y1, HALF), sky(False), glow=True, skip=("west",))
S("top", (-HALF, y1, -HALF), (HALF, y1, HALF), flat(SKY[0]), glow=True, skip=("up",))
S("mist_floor", (-HALF, -150, -HALF), (HALF, -150, HALF), lambda f, p, u, v, w, hh: pick(MIST, .3 + 2.4 * PATCH[v * 2 & 255][u & 255]), glow=True, skip=("down",))

def moon(face, p, u, v, w, hh):
    x, y = (u + .5) / w * 2 - 1, (v + .5) / hh * 2 - 1
    r = math.hypot(x, y)
    if r > 1: return CLEAR
    crater = any(math.hypot(x - a, y - b) < c for a, b, c in ((-.3, -.2, .26), (.25, .3, .2), (.35, -.4, .13), (-.35, .45, .12), (.02, .02, .1)))
    return pick(ramp("a9bfcf", "c9dae0", "e6f0ec", "fbfdf2"), 3 - 1.2 * crater - (r > .86) - .8 * (x - y > .95))
S = far("moon", 3)
S("moon", (-335, 325, 590), (-215, 445, 590), moon, glow=True, skip=("south",))

def cloud(seed, tone, r):
    def f(face, p, u, v, w, hh):
        x = u / w
        top = .5 - .42 * math.sin(math.pi * x) * (.45 + .55 * PATCH[seed][int(x * 90) & 255]) - .1 * h(seed, u // 7)
        bot = .62 + .3 * math.sin(math.pi * x) * PATCH[seed + 9][int(x * 60) & 255] - .05 * h(seed, 'b', u // 9)
        y = v / hh
        if not top < y < bot: return CLEAR
        return pick(r, tone + (1.4 if y < top + .1 else 0) - (.8 if y > bot - .12 else 0))
    return f
S = far("clouds", 4)
S("cloud_a", (-760, 330, 575), (-440, 430, 575), cloud(3, 3, SKY), glow=True, skip=("south",))
S("cloud_b", (-680, 290, 570), (-420, 372, 570), cloud(40, 2.4, SKY), glow=True, skip=("south",))
S("cloud_c", (120, 300, 575), (420, 390, 575), cloud(77, 2.6, SKY), glow=True, skip=("south",))
key("clouds", "position", [(0, (-60, 0, -700), "linear"), (4.4, (-30, 0, -700), "linear"), (5.8, (240, 0, -700), "linear"),
                           (13.4, (270, 0, -700), "linear"), (14.8, (420, 0, -700), "linear"), (18, (450, 0, -700), "linear")])

def peaks(seed, tone, tall):
    def f(face, p, u, v, w, hh):
        q = 0
        for i in range(9):
            c = (i + .2 + .6 * h(seed, i)) / 9 * w; s = 1.0 + .7 * h(seed, i, "s")
            top = tall * hh * (.45 + .55 * h(seed, i, "t"))
            q = max(q, top - abs(u - c) * s - 2 * h(seed, u // 3))
        y = hh - v
        if y > q: return CLEAR
        rim = y > q - 3 and h(seed, u // 4) > .3
        return pick(SKY, tone + (1.2 if rim else 0) - .9 * min(1, max(0, (y - hh * .25) / (hh * .5))) + (.5 if (u + v * 2) % 23 < 7 and rim else 0))
    return f
S = far("peaks", 5)
for i, z in enumerate((585, -585)):
    side = ("south",) if z > 0 else ("north",)
    S(f"far_{i}", (-600, -150, z), (600, 230, z), peaks(3 + i, 4.6, .95), glow=True, skip=side)
    S(f"near_{i}", (-600, -150, z * .94), (600, 150, z * .94), peaks(13 + i, 3.2, .92), glow=True, skip=side)
for i, x in enumerate((-585, 585)):
    S(f"side_{i}", (x, -150, -600), (x, 250, 600), peaks(23 + i, 4.2, .95), glow=True, skip=("west" if x < 0 else "east",))

# Cliffs: plain big masses with leaning slabs. The guardian sleeps among them.
S = far("cliffs", 6)
crag = stone(HAZE, base=.2, moss=.45, green=HMOSS)
for i, (x, y, z, w, t, d, r) in enumerate((
        (-520, -150, 60, 190, 172, 420, None), (-400, -150, 290, 170, 262, 130, 22.5), (-250, -150, 330, 150, 300, 120, None),
        (-140, -150, 345, 130, 240, 110, -22.5), (110, -150, 340, 150, 262, 120, 22.5), (240, -150, 320, 150, 320, 140, None),
        (380, -150, 290, 170, 285, 130, -22.5), (530, -150, 60, 200, 200, 420, None), (0, -150, 360, 160, 215, 90, None),
        (-470, -150, -210, 130, 120, 110, 22.5), (480, -150, -200, 130, 138, 130, 22.5))):
    S(f"crag_{i}", (x - w / 2, y, z - d / 2), (x + w / 2, y + t, z + d / 2), crag, rot=("y", r) if r else None, skip=("down",))
for i, (x, y, z, w, t, d, r) in enumerate(((-300, 90, 285, 110, 40, 90, 22.5), (215, 130, 270, 120, 44, 80, -22.5), (-455, 12, 150, 90, 60, 110, 22.5),
                                           (455, 30, 160, 90, 70, 110, -22.5), (330, 85, 250, 60, 80, 60, 22.5))):
    S(f"slab_{i}", (x - w / 2, y, z - d / 2), (x + w / 2, y + t, z + d / 2), crag, rot=("z", r))
def grove(face, p, u, v, w, hh):
    c = (u + (u // 14) * 3) % 14 - 7; top = hh * (.15 + .5 * h("tree", u // 14))
    return pick(ramp("1a2940", "22344c", "2c4058"), 1 + (c < 0) - (v % 6 > 3)) if v > top and abs(c) < 1 + ((v - top) * .32) % 7 * .5 + (v - top) * .07 else CLEAR
for i, (x, y, z, w) in enumerate(((-250, 146, 280, 140), (240, 166, 262, 140), (-505, 18, 110, 150), (520, 46, 110, 170), (110, 108, 290, 120))):
    S(f"grove_{i}", (x - w / 2, y, z), (x + w / 2, y + 62, z), grove, skip=("south",))

# A bank of cloud between the light and the set: closing it drops everything into shade.
m.bone("shade", (0, 0, 720))
m.cube("shade", "cloud_shade", (0, 0, 720), (50, 0, 750), flat(STONE[0]), skip=("down",))
key("shade", "position", [(0, (-860, 700, -1410), "step")])
key("shade", "scale", [(0, (20, 1, .02), "linear"), (4.75, (20, 1, .02), "linear"), (5.6, (20, 1, 21), "linear"),
                       (13.7, (20, 1, 21), "linear"), (14.8, (20, 1, 14), "linear"), (16.3, (20, 1, .02), "linear")])

def fog(seed, tone):
    def f(face, p, u, v, w, hh):
        x = u / w
        fade = min(1, x * 5, (1 - x) * 5)
        top = hh * (1 - fade * (.35 + .6 * PATCH[seed][int(x * 128) & 255])) + 3 * math.sin(u * .21 + seed) + 2 * h(seed, u // 5)
        if v < top or v > hh * (.55 + .45 * fade): return CLEAR
        if v < top + 9 and bayer(u // 2, v // 2) > (v - top + 2) / 11: return CLEAR
        return pick(MIST, tone + (1 if v < top + 7 + 3 * h(seed, u // 9) else 0) - (v - top) / hh * 1.4)
    return f
for i, (x, y, z, w, t, tone, dx) in enumerate(((-40, -150, 262, 900, 130, 2.4, 40), (60, -130, 112, 900, 140, 2.0, -46), (-90, -150, 58, 860, 128, 1.6, 34),
                                               (40, -160, -62, 860, 92, 1.7, -30), (-60, -160, -130, 900, 96, 1.4, 44), (160, -160, -230, 620, 100, 1.1, -30))):
    S = far(nth("mist", i), 4)
    S("mist", (x - w / 2, y, z), (x + w / 2, y + t, z), fog(20 + i * 17, tone), glow=True)
    tracks[nth("mist", i)]["position"] = [(0, (-dx, 0, -700), "linear"), (END, (dx, 0, -700), "linear")]

# ---------------------------------------------------------------- bridge
m.bone("bridge", (0, 0, 0))
for i in range(-5, 5):
    x = i * 80
    m.cube("bridge", f"deck_{i}", (x, -9, -22), (x + 80, 0, 22), deck, skip=("east", "west"))
    m.cube("bridge", f"lip_{i}", (x, -12, -24), (x + 80, -7, 24), wall(.5), skip=("east", "west", "down"))
for i in range(-2, 3):
    x = i * 160
    m.cube("bridge", f"pier_{i}", (x - 15, -160, -19), (x + 15, -10, 19), wall(-.3, .8), skip=("up", "down"))
    m.cube("bridge", f"pier_nose_{i}", (x - 10, -160, -25), (x + 10, -34, -17), wall(0, 1), skip=("down", "south"))
    m.cube("bridge", f"pier_cap_{i}", (x - 18, -18, -23), (x + 18, -11, 23), wall(.4))
    for s in (-1, 1):       # arch springing out of the pier
        m.cube("bridge", f"arch_{i}_{s}", (x + s * 27 - 22, -36, -18), (x + s * 27 + 22, -20, 18), wall(-.4), rot=("z", s * 45), skip=("down",))
        m.cube("bridge", f"crown_{i}_{s}", (x + s * 55 - 26, -20, -18), (x + s * 55 + 26, -11, 18), wall(-.2), skip=("up",))
def vines(seed, r=MOSS):
    def f(face, p, u, v, w, hh):
        n = hh * (.25 + .75 * h(seed, u // 3)) * (.7 if u % 3 == 1 else 1)
        return CLEAR if v > n or h(seed, u // 3, "gap") < .22 else pick(r, 3.2 - 2.6 * v / max(n, 1) + (u % 3 == 0) * .6)
    return f
for i, (x, w, t, z) in enumerate(((-170, 34, 30, -24.2), (-62, 24, 20, -24.2), (52, 40, 36, -24.2), (188, 30, 26, -24.2), (290, 38, 34, -24.2), (-290, 40, 30, -24.2), (20, 60, 26, 24.2), (-120, 50, 30, 24.2))):
    m.cube("bridge", f"vine_{i}", (x, -8 - t, z), (x + w, -8, z), vines(i))
# Parapet: mostly whole on the guardian's side, ruined on ours so the traveller stays in view.
for i, (x0, x1, z, t) in enumerate(((-398, -324, 1, 9), (-316, -246, 1, 9), (-234, -204, 1, 6), (-196, -124, 1, 9), (-116, -84, 1, 9), (-84, -58, 1, 5),
                                    (46, 74, 1, 5), (74, 116, 1, 9), (124, 180, 1, 9), (204, 276, 1, 9), (284, 330, 1, 7), (364, 398, 1, 9),
                                    (-398, -330, -1, 8), (-310, -262, -1, 5), (-150, -122, -1, 4), (170, 214, -1, 7), (214, 236, -1, 4), (326, 398, -1, 8))):
    z0, z1 = (17, 22) if z > 0 else (-22, -17)
    m.cube("bridge", f"parapet_{i}", (x0, 0, z0), (x1, t, z1), wall(.3, .5), skip=("down",))
    if t > 7: m.cube("bridge", f"cap_{i}", (x0 - 1, t, z0 - 1), (x1 + 1, t + 2, z1 + 1), wall(1))
for i, (x, z, a, b, r) in enumerate(((-30, 14, 7, 4, 22.5), (31, 15, 6, 5, 45), (58, -15, 8, 4, 22.5), (-54, -16, 6, 3, 45), (98, 9, 5, 3, 22.5), (-98, -13, 9, 5, 22.5), (-170, 10, 7, 4, 45), (150, -14, 8, 6, 22.5))):
    m.cube("bridge", f"rubble_{i}", (x - a / 2, -.5, z - a / 2), (x + a / 2, b, z + a / 2), stone(BRICK, .4, .5, True), rot=("y", r), skip=("down",))
def grass(seed):
    def f(face, p, u, v, w, hh):
        t = hh * (.3 + .7 * h(seed, u // 2)) * (1 if u % 2 else .75)
        return pick(MOSS, 1 + 3 * (hh - v) / hh) if hh - v < t and h(seed, u // 2, 1) > .25 else CLEAR
    return f
for i, (x, z, w) in enumerate(((-44, 15.5, 14), (24, 15.8, 16), (66, 15.6, 12), (-76, -19, 14), (40, -20, 12), (86, -20.5, 18), (-24, -20.4, 9), (12, 20, 14), (-14, 20.4, 12))):
    m.cube("bridge", f"grass_{i}", (x, -.3, z), (x + w, 5, z), grass(i))
    m.cube("bridge", f"grass_{i}b", (x + w / 2, -.3, z - 4), (x + w / 2, 4, z + 1.5), grass(i + 30))

# Foreground ruins for depth in the wide shots.
S = far("foreground", 2)
fg = stone(BRICK, -.8, .6)
for i, (x, z, w, t, r) in enumerate(((140, -224, 28, 78, 0), (-190, -236, 26, 24, 0))):
    if t: S(f"column_{i}", (x - w / 2, -160, z - w / 2), (x + w / 2, t, z + w / 2), fg, skip=("down",)); S(f"column_{i}x", (x - w / 2, -160, z - w / 2), (x + w / 2, t - 5, z + w / 2), fg, rot=("y", 45), skip=("down",))
S("capital", (120, 66, -244), (160, 76, -204), fg)
S("broken_arch", (98, 78, -236), (148, 92, -212), fg, rot=("z", -22.5))
S("hanging", (118, 28, -244.5), (162, 68, -244.5), vines(90, ramp("0c1520", "12202a", "1a2e34", "26403f")))

# ---------------------------------------------------------------- lamps
LAMPS = [(x, 19.5) for x in (-380, -300, -220, -140, -60, 56, 128, 204, 284, 364)] + [(x, -19.5) for x in (-280, -160, 160, 280)]
def glass(face, p, u, v, w, hh): return FIRE[3 if .2 < u / w < .8 and .25 < v / hh < .85 else 2]
m.bone("lamps", (0, 0, 0))                             # all posts in one bone; only the lights are switched one by one
for i, (x, z) in enumerate(LAMPS):
    s = -1 if z > 0 else 1
    b, l = "lamps", nth("lamp_light", i)
    m.bone(l, (x, 27, z), b)
    src = (x, 27, z)
    put(b, "base", (x - 4, 0, z - 4), (x + 4, 12, z + 4), wall(.6), skip=("down",), lit=(l, src, 40, 1.3))
    put(b, "post", (x - 1.5, 12, z - 1.5), (x + 1.5, 23, z + 1.5), stone(IRON, -.5, fine=True), skip=("down",), lit=(l, src, 30, 1.2))
    m.cube(b, "tray", (x - 3.5, 22, z - 3.5), (x + 3.5, 23.5, z + 3.5), stone(IRON, 0, fine=True))
    m.cube(b, "cage", (x - 3, 23.5, z - 3), (x + 3, 30.5, z + 3), lambda f, p, u, v, w, hh: IRON[2] if u in (0, w - 1) or v == hh // 2 else IRON[0])
    m.cube(b, "roof", (x - 4.5, 30.5, z - 4.5), (x + 4.5, 32.5, z + 4.5), stone(IRON, .4, fine=True))
    m.cube(b, "spike", (x - 2, 32, z - 2), (x + 2, 35.5, z + 2), stone(IRON, .6, fine=True), rot=("y", 45))
    m.cube(l, "glass", (x - 3.2, 23.7, z - 3.2), (x + 3.2, 30.3, z + 3.2), glass, glow=True)
    m.cube(l, "pool", (x - 34, .12, -22), (x + 34, .12, 22), warmed(deck, (x, 20, z * .6), 40, floor=.2, gain=1.25), skip=("down",))
    t = 14.95 + .15 * abs(x + 20) / 40
    key(l, "scale", [(0, (0, 0, 0), "step"), (t, (.2, .2, .2), "linear"), (t + .12, (1.12, 1.12, 1.12), "linear"), (t + .3, (1, 1, 1), "linear")])

# ---------------------------------------------------------------- traveler (faces north at rest)
m.bone("traveler", (0, 0, 0))
m.bone("traveler_body", (0, 4, 0), "traveler")
m.bone("traveler_head", (0, 14, 0), "traveler_body")
m.bone("traveler_arm", (4.5, 11.5, -1), "traveler_body")
m.bone("traveler_pole", (4.7, 10.5, -5), "traveler_arm", (22.5, 0, 0))
m.bone("traveler_lantern", (4.7, 10.7, -15.5), "traveler_pole", (-22.5, 0, 0))
for b in ("body", "head", "arm"): m.bone(f"traveler_{b}_lit", m.bones[f"traveler_{b}"]["origin"], f"traveler_{b}")
FLAME = (4.7, 5.5, -15.5)
def cloth(r=CLOAK, base=0., hem=False):
    def f(face, p, u, v, w, hh):
        a = p[FACE_AXES[face][0]]
        fold = math.sin(a * 1.7 + (p[1] * .12)) + .5 * math.sin(a * 3.1 + 1)
        i = 1.9 + base + .85 * fold + (.7 if face == "up" else 0) - 1.1 * (v / hh > .82) + .6 * (v < 1)
        if hem and hh - v <= 2 and h("hem", face, u // 2) < .5: return CLEAR
        if hem and hh - v == 4: return pick(SCARF, .8 + (u % 4 < 2))
        return pick(r, i)
    return f
LB, LH, LA = ("traveler_body_lit", FLAME, 24, 1.25), ("traveler_head_lit", (4.7, 8, -15), 27, 1.25), ("traveler_arm_lit", FLAME, 22, 1.3)
for s, n in ((-1, "left"), (1, "right")):
    m.bone(f"traveler_{n}_leg", (s * 2, 5, 0), "traveler")
    m.cube(f"traveler_{n}_leg", "leg", (s * 2 - 1, 1, -1), (s * 2 + 1, 6, 1), cloth(WOOD, -.4))
    m.cube(f"traveler_{n}_leg", "boot", (s * 2 - 1.5, 0, -2.5), (s * 2 + 1.5, 2, 1.5), stone(WOOD, -.6, fine=True))
put("traveler_body", "skirt", (-5, 2, -4), (5, 9, 4.5), cloth(hem=True), skip=("up", "down"), lit=LB)
put("traveler_body", "skirt_l", (-5.5, 3, -3.5), (-3.5, 12, 4), cloth(base=-.4), rot=("z", -22.5), lit=LB)
put("traveler_body", "skirt_r", (3.5, 3, -3.5), (5.5, 12, 4), cloth(base=-.2), rot=("z", 22.5), lit=LB)
put("traveler_body", "chest", (-4, 8, -3), (4, 14, 3.5), cloth(base=.3), lit=LB)
put("traveler_body", "back_fold", (-3.5, 2.5, 4), (3.5, 13, 5.5), cloth(base=.1), rot=("x", -22.5), lit=LB)
put("traveler_body", "pack", (-3, 6.5, 4), (3, 12, 7), cloth(WOOD, .4), lit=LB)
put("traveler_body", "bedroll", (-4.5, 11, 4.5), (4.5, 13.5, 7), cloth(SCARF, -.8), lit=LB)
put("traveler_body", "scarf", (-4.5, 12.5, -4), (4.5, 14.8, 4), cloth(SCARF), lit=LB)
m.bone("traveler_scarf", (-3, 13.5, 4), "traveler_body", (0, 0, 0)); m.bone("traveler_scarf2", (-3, 13.5, 9), "traveler_scarf")
m.cube("traveler_scarf", "tail", (-3, 11.5, 3.5), (-3, 14.5, 9.2), cloth(SCARF, .2))
m.cube("traveler_scarf2", "tail", (-3, 11.5, 9), (-3, 14.5, 15), lambda f, p, u, v, w, hh: CLEAR if p[2] > 13.4 + 1.6 * h(v) else cloth(SCARF)(f, p, u, v, w, hh))
def hood(face, p, u, v, w, hh):
    if face == "north" and 2 <= u < w - 2 and 3 <= v < hh - 1: return (13, 12, 22, 255) if v > 4 else (24, 16, 30, 255)
    return cloth(base=.5)(face, p, u, v, w, hh)
put("traveler_head", "hood", (-4.5, 13.5, -4), (4.5, 21, 4.5), hood, lit=LH)
put("traveler_head", "hood_brim", (-5, 19.5, -5.5), (5, 21.7, 3), cloth(base=.9), lit=LH)
put("traveler_head", "hood_side_l", (-5.2, 14, -5), (-3.8, 20, 0), cloth(base=.4), lit=LH)
put("traveler_head", "hood_side_r", (3.8, 14, -5), (5.2, 20, 0), cloth(base=.4), lit=LH)
put("traveler_head", "hood_crown", (-3.2, 20, -1), (3.2, 23.5, 5.5), cloth(base=.5), rot=("x", -22.5), lit=LH)
put("traveler_head", "hood_tip", (-1.7, 19.5, 5), (1.7, 22.5, 10), cloth(base=.2), rot=("x", 22.5), lit=LH)
m.bone("traveler_eyes", (0, 16.5, -4), "traveler_head")
for s in (-1, 1): m.cube("traveler_eyes", "eye", (s * 1.8 - .5, 15.8, -4.2), (s * 1.8 + .5, 17.3, -3.9), flat((255, 226, 160, 255)), glow=True)
put("traveler_arm", "sleeve", (3.2, 9.3, -5.5), (6.2, 12.6, 1), cloth(base=.5), lit=LA)
put("traveler_arm", "hand", (3.8, 9.6, -7), (5.6, 11.4, -5), flat(WOOD[3]), lit=LA)
m.cube("traveler_pole", "pole", (4.3, 10.1, -16), (5.1, 10.9, 0), lambda f, p, u, v, w, hh: pick(WOOD, 2 + (int(p[2]) % 4 == 0) - (f == "down")))
m.cube("traveler_lantern", "ring", (4.2, 9, -15.5), (5.2, 11, -15.5), lambda f, p, u, v, w, hh: IRON[3])
lx, lz = 4.7, -15.5
LL = ("traveler_lantern_lit", (lx, 6, lz), 7, 1.1)
m.cube("traveler_lantern", "cap", (lx - 2.5, 8, lz - 2.5), (lx + 2.5, 9, lz + 2.5), lambda f, p, u, v, w, hh: pick(SCARF, .2 + (f == "up") + (u in (0, w - 1))))
m.cube("traveler_lantern", "cap_top", (lx - 1.5, 9, lz - 1.5), (lx + 1.5, 10, lz + 1.5), lambda *a: SCARF[1])
m.cube("traveler_lantern", "foot", (lx - 2.5, 2.5, lz - 2.5), (lx + 2.5, 3.5, lz + 2.5), lambda f, p, u, v, w, hh: pick(SCARF, .2 + (f == "up")))
for a in (-1, 1):
    for b in (-1, 1):
        m.cube("traveler_lantern", "bar", (lx + a * 2 - .25, 3.5, lz + b * 2 - .25), (lx + a * 2 + .25, 8, lz + b * 2 + .25), lambda *a: SCARF[1], skip=("up", "down"))
m.cube("traveler_lantern", "wick", (lx - .5, 3.5, lz - .5), (lx + .5, 5, lz + .5), flat(IRON[1]))
m.bone("traveler_flame", (lx, 3.8, lz), "traveler_lantern")
m.cube("traveler_flame", "fire", (lx - 1.4, 3.8, lz - 1.4), (lx + 1.4, 7.4, lz + 1.4), lambda f, p, u, v, w, hh: FIRE[min(3, 1 + v // 3 + (0 < u < w - 1))], glow=True)
def tongue(face, p, u, v, w, hh):
    x = abs((u + .5) / w * 2 - 1); y = 1 - v / hh
    return CLEAR if x > (1 - y) * 1.15 else FIRE[3 if x < .35 and y < .6 else 2 if y < .75 else 1]
m.cube("traveler_flame", "tongue", (lx - 1.7, 3.8, lz), (lx + 1.7, 8, lz), tongue, glow=True, rot=("y", 45))
m.cube("traveler_flame", "tongue_b", (lx - 1.7, 3.8, lz), (lx + 1.7, 8, lz), tongue, glow=True, rot=("y", -45))

# Light on the ground that travels with the lantern, and one painted for the spot where it is relit.
def pool(face, p, u, v, w, hh):
    r = math.hypot(p[0] - 2, p[2] + 9) / 30 + .1 * (bayer(u, v) - .5)
    if r > .95 or (r > .7 and bayer(u, v) > .55): return CLEAR
    return pick(ramp("5a3a34", "7d4d33", "a56a38", "cf9248", "eab863"), 4.6 - 5.4 * r)
m.bone("floor_light_walk", (2, 0, -9), "traveler")
m.cube("floor_light_walk", "pool", (-16, .16, -31), (17, .16, 13), pool, skip=("down",))
# In close shots the pool is painted on the real flagstones, one tile every 4 units of walking.
CLOSE = [18 - 4 * i for i in range(5)]
for i, x in enumerate(CLOSE):
    m.bone(nth("floor_light", i), (x - 15, 0, -4))
    m.cube(nth("floor_light", i), "pool", (x - 47, .13, -22), (x + 17, .13, 17), warmed(deck, (x - 15, 9, -4), 40, floor=.12, gain=1.5), skip=("down",))
SPOT = (-3, 9, 9.)
m.bone("floor_light_spot", (SPOT[0], 0, SPOT[2]))
m.cube("floor_light_spot", "pool", (-44, .14, -22), (36, .14, 22), warmed(deck, SPOT, 46, floor=.12, gain=1.6), skip=("down",))

# ---------------------------------------------------------------- guardian (faces north at rest)
G = stone(base=.1); GM = stone(base=.1, moss=.7); GD = stone(base=-.7); GF = stone(base=.3, fine=True); GFM = stone(base=.3, moss=.4, fine=True)
m.bone("guardian", (0, -60, 190))
m.bone("guardian_torso", (0, -40, 190), "guardian")
m.bone("guardian_head", (0, 128, 172), "guardian_torso")
m.bone("guardian_torso_lit", (0, -40, 190), "guardian_torso"); m.bone("guardian_head_lit", (0, 128, 172), "guardian_head")
LT, LHd = ("guardian_torso_lit", (0, 48, 104), 74, .85, ("up", "east", "west")), ("guardian_head_lit", (0, 60, 60), 130, 1.0, ("up",))
def T(n, lo, hi, p=G, rot=None, skip=("south",), lit=None): put("guardian_torso", n, lo, hi, p, rot=rot, skip=skip, lit=lit)
T("belly", (-62, -100, 150), (62, 30, 225), GD, skip=("south", "up", "down", "east", "west"), lit=LT)
T("belt", (-72, 10, 141), (72, 28, 232), GM, lit=LT)
T("chest", (-92, 20, 138), (92, 112, 232), G, skip=("south", "down"), lit=LT)
for s in (-1, 1):
    a = lambda x0, x1: sorted((s * x0, s * x1))
    x = a(24, 86); T(f"plate_{s}", (x[0], 46, 129), (x[1], 106, 142), stone(base=.6), lit=LT)
    x = a(64, 100); T(f"rib_{s}", (x[0], 26, 133), (x[1], 52, 150), stone(base=-.1), rot=("z", s * 22.5), lit=LT)
    x = a(84, 150); T(f"shoulder_{s}", (x[0], 84, 144), (x[1], 128, 222), G)
    x = a(76, 160); T(f"pauldron_{s}", (x[0], 116, 134), (x[1], 136, 230), GM, rot=("z", -s * 22.5), skip=("south",))
    x = a(60, 104); T(f"trapezius_{s}", (x[0], 108, 150), (x[1], 130, 220), GM, rot=("z", -s * 22.5))
    x = a(108, 156); m.cube("guardian_torso", f"shoulder_moss_{s}", (x[0], 74, 136), (x[1], 112, 136), vines(50 + s))
T("collar", (-66, 104, 144), (66, 122, 222), GM)
m.cube("guardian_torso", "collar_moss", (-64, 80, 137), (64, 112, 137), vines(61))
T("neck", (-26, 104, 146), (26, 140, 200), GD)
# Carved lantern sign on the breast; it answers when the flame returns.
def sign(on):
    art = ["....##....", "...#..#...", "..######..", ".########.", ".#......#.", ".#..##..#.", ".#.####.#.", ".#.####.#.", ".#..##..#.", ".#......#.", ".########.", "..######.."]
    def f(face, p, u, v, w, hh):
        c = art[min(11, v * 12 // hh)][min(9, u * 10 // w)] == "#"
        return ((FIRE[2] if 3 < v * 12 // hh < 10 and 2 < u * 10 // w < 7 else FIRE[1]) if on else STONE[0]) if c else CLEAR
    return f
m.cube("guardian_torso", "sign", (-15, 30, 137.7), (15, 66, 137.7), sign(False), skip=("south",))
m.bone("guardian_sign", (0, 48, 137), "guardian_torso"); m.cube("guardian_sign", "sign_lit", (-15, 30, 137.2), (15, 66, 137.2), sign(True), glow=True, skip=("south",))
# Ruins and a dead tree grown over the shoulders.
T("ruin_a", (-140, 132, 170), (-128, 172, 182), wall(.2, .6)); T("ruin_b", (-108, 128, 170), (-96, 160, 182), wall(.2, .6))
T("ruin_lintel", (-146, 170, 168), (-112, 178, 184), wall(.6, .5)); T("ruin_stub", (-122, 128, 196), (-104, 142, 212), wall(.1, .5), rot=("y", 22.5))
def tree(face, p, u, v, w, hh):
    x, y = u - w / 2, hh - v
    hit = abs(x - 3 * math.sin(y * .09)) < 3.2 - y * .03
    for a, l, k in ((24, 30, .8), (34, 26, -.9), (48, 22, .7), (56, 20, -.6), (66, 12, .5)):
        t = x / k - 3
        hit |= 0 < t < l and abs(y - a - t * .75) < 2.2 - t * .05
    return pick(ramp("131a28", "1f2a38", "33424e"), 1 + (u % 3 == 0)) if hit else CLEAR
T("tree", (96, 124, 184), (146, 172, 184), tree, skip=()); T("tree_side", (121, 124, 160), (121, 172, 208), tree, skip=())

def H(n, lo, hi, p=G, rot=None, skip=("south",), lit=LHd): put("guardian_head", n, lo, hi, p, rot=rot, skip=skip, lit=lit)
face = stone(base=.5)
H("skull", (-36, 130, 112), (36, 196, 180), stone(base=-.1), skip=("down",))
H("jaw", (-29, 112, 106), (29, 137, 162), face)
H("chin", (-17, 106, 102), (17, 120, 116), stone(base=.8))
H("mouth", (-20, 135.5, 107), (20, 138.5, 113), flat(STONE[0]), lit=None)
H("lip", (-24, 138, 105), (24, 147, 116), face)
H("nose", (-7, 140, 99), (7, 174, 114), stone(base=1))
H("brow", (-42, 171, 100), (42, 186, 132), stone(base=.8, moss=.55))
for s in (-1, 1):
    x = sorted((s * 22, s * 40)); H(f"cheek_{s}", (x[0], 132, 106), (x[1], 151, 150), face)
    x = sorted((s * 32, s * 43)); H(f"temple_{s}", (x[0], 144, 110), (x[1], 176, 160), G)
    x = sorted((s * 8, s * 33)); H(f"socket_{s}", (x[0], 150, 110), (x[1], 172, 113), flat((9, 13, 24, 255)), lit=None)
    x = sorted((s * 6, s * 40)); H(f"brow_ridge_{s}", (x[0], 168, 97), (x[1], 177, 108), stone(base=1.1))
    b = f"guardian_{SIDE[s]}_eye"
    m.bone(b, (s * 20, 159, 109), "guardian_head")
    x = sorted((s * 10, s * 30))
    for tone, r in (("cold", TEAL), ("warm", ramp("d9822e", "f6b446", "ffdf86", "fff6d0"))):
        m.bone(f"{b}_{tone}", (s * 20, 159, 109), b)
        def iris(face, p, u, v, w, hh, r=r):
            e = min(u, w - 1 - u, v, hh - 1 - v)
            return CLEAR if min(u, w - 1 - u) + min(v, hh - 1 - v) < 3 else r[0 if e < 2 else 1 if e < 4 else 3 if abs(u - w / 2) < 6 and e > 6 else 2]
        m.cube(f"{b}_{tone}", "eye", (x[0], 152, 109.2), (x[1], 167, 109.2), iris, glow=True, skip=("south",))
    m.bone(f"guardian_{SIDE[s]}_eyelid", (s * 20, 168, 109), "guardian_head")
    x = sorted((s * 8.5, s * 32.5)); m.cube(f"guardian_{SIDE[s]}_eyelid", "lid", (x[0], 150, 107.5), (x[1], 170, 108.8), stone(base=-.3))
# Crown: the broken keep that hides the head while it sleeps.
H("keep_floor", (-43, 193, 106), (43, 203, 184), wall(.3, 1))
def tower(face, p, u, v, w, hh):
    if face in NORM and face not in ("up", "down") and abs(u - w / 2) < 3 and 14 < v < 28: return STONE[0]
    return wall(.1, .7)(face, p, u, v, w, hh)
for i, (x, z, w, t) in enumerate(((-34, 116, 17, 26), (-10, 112, 13, 12), (12, 113, 14, 20), (34, 118, 17, 40), (-34, 168, 18, 48), (32, 168, 18, 18), (0, 172, 20, 30))):
    H(f"tower_{i}", (x - w / 2, 202, z - w / 2), (x + w / 2, 202 + t, z + w / 2), tower, skip=("down",))
    if t > 24:
        for s in (-1, 1): H(f"merlon_{i}_{s}", (x + s * w * .36 - 3, 202 + t, z - w / 2 - 1), (x + s * w * .36 + 3, 208 + t - 3 * (s > 0), z + w / 2 + 1), wall(.5), skip=("down",), lit=None)
m.cube("guardian_head", "beard", (-30, 74, 103), (30, 115, 103), vines(70), skip=("south",))
m.cube("guardian_head", "beard_b", (-22, 84, 112), (22, 114, 112), vines(72), skip=("south",))
m.cube("guardian_head", "brow_moss", (-41, 162, 98.6), (-12, 180, 98.6), vines(74), skip=("south",))
for s in (-1,): m.cube("guardian_head", f"side_moss_{s}", (s * 43.6, 120, 112), (s * 43.6, 196, 176), vines(76 + s))

def centred(paint, x):      # both arms share their tiles
    return lambda f, p, u, v, w, hh: paint(f, (p[0] - x, p[1], p[2]), u, v, w, hh)
SH, UP, LO = np.array([122., 104, 185]), 98., 100.
for s, n in ((-1, "left"), (1, "right")):
    X = lambda a, b: sorted((s * 122 + a, s * 122 + b))
    m.bone(f"guardian_{n}_arm", (s * 122, 104, 185), "guardian_torso")
    m.bone(f"guardian_{n}_forearm", (s * 122, 6, 185), f"guardian_{n}_arm")
    m.bone(f"guardian_{n}_hand", (s * 122, -94, 185), f"guardian_{n}_forearm")
    hl = "guardian_left_hand_lit"
    if n == "left": m.bone(hl, (s * 122, -94, 185), "guardian_left_hand")
    c = lambda b, nm, a0, y0, z0, a1, y1, z1, p, rot=None, lit=None: put(b, nm, (s * 122 + a0, y0, 185 + z0), (s * 122 + a1, y1, 185 + z1), centred(p, s * 122) if not lit else p, rot=rot, lit=lit)
    c(f"guardian_{n}_arm", "upper", -21, 2, -21, 21, 112, 21, G)
    c(f"guardian_{n}_arm", "upper_band", -24, 34, -24, 24, 52, 24, wall(.5, .6))
    c(f"guardian_{n}_arm", "elbow", -17, -10, -17, 17, 18, 17, GD, ("x", 45))
    c(f"guardian_{n}_forearm", "fore", -20, -88, -20, 20, 0, 20, G)
    c(f"guardian_{n}_forearm", "bracer", -26, -76, -26, 26, -26, 26, GM)
    c(f"guardian_{n}_forearm", "cuff", -23, -92, -23, 23, -80, 23, wall(.6))
    L = (s * 122 - s * 12, -172, 187)     # the flame as seen from the resting hand
    lit = (hl, L, 62, 1.35) if n == "left" else None
    c(f"guardian_{n}_hand", "palm", -19, -124, -9, 19, -88, 9, GFM, lit=lit)
    c(f"guardian_{n}_hand", "knuckles", -20, -128, -11, 20, -116, 5, GF, lit=lit)
    for k in range(4):    # k = 0 is the index finger, on the inner side
        fx = [-s * 13, -s * 4.3, s * 4.3, s * 13][k]
        wd = 4.6 if k == 0 else 4.1
        f1 = nth("guardian_left_finger", k) if lit else "guardian_right_fingers"; f2 = f1 + "_tip" if lit else "guardian_right_fingertips"
        if f1 not in m.bones:                          # the right hand lies flat, so its four fingers bend as one
            m.bone(f1, (s * 122 + fx, -122, 185), f"guardian_{n}_hand"); m.bone(f2, (s * 122 + fx, -143, 185), f1)
        l1 = l2 = None
        if lit:
            for q in (f1, f2): m.bone(q + "_lit", m.bones[q]["origin"], q)
            l1, l2 = (f1 + "_lit", L, 62, 1.35), (f2 + "_lit", L, 62, 1.35)
        c(f1, "seg", fx - wd, -144, -wd, fx + wd, -120, wd, GF, lit=l1)
        c(f1, "joint", fx - wd - .6, -146, -wd - .6, fx + wd + .6, -139, wd + .2, stone(base=.8, fine=True), lit=l1)
        ln = 20 if k == 0 else 16
        c(f2, "seg", fx - wd + .5, -143 - ln, -wd + .5, fx + wd - .5, -142, wd - .5, GF, lit=l2)
        c(f2, "nail", fx - 2.6, -144 - ln, -wd - .3, fx + 2.6, -136 - ln, -wd + 2, stone(base=1.5, fine=True), lit=l2)
    m.bone(f"guardian_{n}_thumb", (s * 122 - s * 17, -102, 185), f"guardian_{n}_hand", (0, 0, -s * 40))
    c(f"guardian_{n}_thumb", "seg", *sorted((-s * 17 - 5, -s * 17 - 5))[:1], -126, -5, -s * 17 + 5, -100, 5, GF)

# ---------------------------------------------------------------- pose maths for the giant's reach
def sample(keys, t):
    if t <= keys[0][0]: return np.array(keys[0][1], float)
    for i in range(1, len(keys)):
        if keys[i][0] > t:
            a, b = keys[i - 1], keys[i]; x = (t - a[0]) / (b[0] - a[0])
            q = [np.array(k[1], float) for k in (keys[max(0, i - 2)], a, b, keys[min(len(keys) - 1, i + 1)])]
            m1, m2 = (q[2] - q[0]) / 2, (q[3] - q[1]) / 2
            return (2 * q[1] - 2 * q[2] + m1 + m2) * x ** 3 + (-3 * q[1] + 3 * q[2] - 2 * m1 - m2) * x ** 2 + m1 * x + q[1]
    return np.array(keys[-1][1], float)
def rot(r):
    x, y, z = np.radians(r); c, s = np.cos, np.sin
    return (np.array([[c(z), -s(z), 0], [s(z), c(z), 0], [0, 0, 1]]) @ np.array([[c(y), 0, s(y)], [0, 1, 0], [-s(y), 0, c(y)]])
            @ np.array([[1, 0, 0], [0, c(x), -s(x)], [0, s(x), c(x)]]))
def euler(R): return np.degrees([math.atan2(R[2, 1], R[2, 2]), math.asin(max(-1, min(1, -R[2, 0]))), math.atan2(R[1, 0], R[0, 0])])
unit = lambda v: np.array(v, float) / np.linalg.norm(v)
def limb(down, back):
    """Rotation that sends local -Y to `down` and local +Z towards `back`."""
    y = -unit(down); z = np.array(back, float); z = unit(z - y * (z @ y))
    return np.stack([np.cross(y, z), y, z], 1)
def ease(x): x = max(0, min(1, x)); return x * x * (3 - 2 * x)

# ---------------------------------------------------------------- acting: guardian
torso_rot = [(0, (-9, 0, 0)), (6.9, (-9, 0, 0)), (7.5, (-7, 0, -1)), (8.4, (-1, 0, -1.5)), (9.1, (3, 0, 0)), (9.45, (-6, 0, 2.5)), (9.8, (-6, 0, 2)),
             (11.2, (-19, 0, 2)), (12.2, (-23, 0, 1)), (14.2, (-23, 0, 1)), (15.4, (-13, 0, 0)), (16.6, (-8, 0, 0)), (18, (-7, 0, 0))]
torso_pos = [(0, (0, -14, 0)), (6.9, (0, -14, 0)), (8.4, (0, -4, 0)), (9.1, (0, 8, 0)), (9.45, (0, 2, 0)), (9.8, (0, 3, 0)), (12.2, (0, 0, 0)), (14.2, (0, 0, 0)), (16.6, (0, 3, 0)), (18, (0, 1, 0))]
head_rot = [(0, (-30, 0, 5)), (6.75, (-30, 0, 5)), (7.0, (-27, 0, 4)), (7.15, (-28, 1, 4)), (7.9, (-4, -3, -3)), (8.4, (-2, 0, -2)), (9.1, (3, 0, 0)), (9.5, (-12, 0, -2)),
            (10.4, (-13, 0, 2)), (11.4, (-24, 2, 7)), (12.3, (-25, 2, 8)), (14.4, (-25, 2, 6)), (15.4, (-19, 5, 3)), (16.6, (-18, 12, -3)), (18, (-19, 17, -4))]
key("guardian_torso", "rotation", torso_rot); key("guardian_torso", "position", torso_pos); key("guardian_head", "rotation", head_rot)
def torso(t):
    R = rot(sample(torso_rot, t)); o = np.array([0, -40, 190.])
    return R, lambda p: R @ (np.array(p, float) - o) + o + sample(torso_pos, t)

def world(bone, point, t):
    """Model-space point carried by its bone chain at time t."""
    p, chain = np.array(point, float), {c["name"]: n for n, b in m.bones.items() for c in b["children"] if isinstance(c, dict)}
    while bone:
        b, k = m.bones[bone], tracks.get(bone, {})
        o = np.array(b["origin"], float)
        p = rot(np.array(b["rotation"]) + (sample(k["rotation"], t) if "rotation" in k else 0)) @ (p - o) + o + (sample(k["position"], t) if "position" in k else 0)
        bone = chain.get(bone)
    return p

def trav(t):
    """Traveller position and heading."""
    x = [(0, 66), (4.0, 7), (4.35, 2.2), (4.7, 0), (15.3, 0), (15.7, -3), (18, -39)]
    X = np.interp(t, *zip(*x))
    z = np.interp(t, [9.45, 9.7, 12.0], [0, -5, -4]) if t < 14.9 else np.interp(t, [14.9, 16.4], [-4, 0])
    yaw = np.interp(t, [0, 6.7, 7.3, 14.95, 15.45], [90, 90, 184, 184, 90])
    return X, z, yaw

curl = {0: (-6, -10), 1: (-52, -66), 2: (-62, -72), 3: (-70, -70)}
for k, (a, b) in curl.items():
    key(nth("guardian_left_finger", k), "rotation", [(0, (-10, 0, 0)), (11, (-14, 0, 0)), (12, (a, 0, 0)), (14.4, (a, 0, 0)), (16, (-16, 0, 0))])
    key(nth("guardian_left_finger", k) + "_tip", "rotation", [(0, (-14, 0, 0)), (11, (-18, 0, 0)), (12, (b, 0, 0)), (14.4, (b, 0, 0)), (16, (-22, 0, 0))])
key("guardian_right_fingers", "rotation", [(0, (-10, 0, 0)), (9.1, (14, 0, 0)), (9.45, (8, 0, 0)), (9.7, (5.5, 0, 0)), (14.4, (5.5, 0, 0)), (15.5, (-14, 0, 0))])
key("guardian_right_fingertips", "rotation", [(0, (-14, 0, 0)), (9.1, (8, 0, 0)), (9.45, (-26, 0, 0)), (14.4, (-28, 0, 0)), (15.5, (-20, 0, 0))])
BLINK = 16.9
for s in (-1, 1):
    o = .06 * (s > 0)
    key(f"guardian_{SIDE[s]}_eyelid", "position", [(0, (0, 0, 0), "linear"), (EYES + o, (0, 0, 0), "linear"), (EYES + .12 + o, (0, 5, 0), "linear"), (EYES + .4 + o, (0, 4.5, 0), "linear"), (EYES + .62 + o, (0, 18, 0), "linear"),
                                   (10.1, (0, 18, 0), "linear"), (12.2, (0, 14, 0), "linear"), (15.4, (0, 15, 0), "linear"), (BLINK, (0, 15, 0), "linear"), (BLINK + .16, (0, 0, 0), "linear"), (BLINK + .26, (0, 0, 0), "linear"), (BLINK + .55, (0, 14, 0), "linear")])
    show(f"guardian_{SIDE[s]}_eye_cold", (EYES, RELIT + .1)); show(f"guardian_{SIDE[s]}_eye_warm", (RELIT + .1, END))
key("guardian_sign", "scale", [(0, (0, 0, 0), "step"), (15.5, (1, .1, 1), "linear"), (15.9, (1, 1, 1), "linear")])
show("guardian_torso_lit", (15.75, END)); show("guardian_head_lit", (15.75, END))
for b in ["guardian_left_hand_lit"] + [nth("guardian_left_finger", k) + q for q in ("_lit", "_tip_lit") for k in range(4)]: show(b, (RELIT, CUTS[6]))

# ---------------------------------------------------------------- acting: traveller
ts = sorted({0, 3.2, 4.0, 4.35, 4.7, 6.7, 6.85, 7.0, 7.15, 7.3, 9.45, 9.7, 12.0, 14.9, 14.95, 15.2, 15.3, 15.45, 15.7, 16.4, 18})
key("traveler", "position", [(t, (trav(t)[0], 0, trav(t)[1]), "linear") for t in ts])
key("traveler", "rotation", [(t, (0, trav(t)[2], 0), "linear") for t in ts])
def walk(t):
    """Stride strength and phase; feet follow the ground covered."""
    on = np.interp(t, [0, 4.0, 4.6, 15.2, 15.6], [1, 1, 0, 0, 1])
    return on, 2 * math.pi * (66 - trav(t)[0]) / 11.5
for a, b in ((0, 4.7), (15.1, 18)):
    for i in range(int((b - a) * 10) + 1):
        t = a + i / 10; on, ph = walk(t); q = math.sin(ph) * on
        key("traveler_left_leg", "rotation", [(t, (34 * q, 0, 0), "linear")]); key("traveler_right_leg", "rotation", [(t, (-34 * q, 0, 0), "linear")])
        key("traveler_body", "position", [(t, (0, .7 * on * abs(math.cos(ph)), 0), "linear")])
        key("traveler_body", "rotation", [(t, (-5 * on, 5 * q, 2.5 * q), "linear")])
        key("traveler_lantern", "rotation", [(t, (13 * on * math.sin(ph * 1 - .9), 0, 5 * on * math.sin(ph / 2)), "linear")])
def splice(bone, channel, keys):
    """Insert acting keys between the two walks."""
    tracks[bone][channel] = sorted(tracks.get(bone, {}).get(channel, []) + keys, key=lambda k: k[0])
splice("traveler_body", "rotation", [(5.2, (-7, 0, 0)), (6.3, (-3, 0, 0)), (6.6, (4, 0, 0)), (7.3, (5, 0, 0)), (9.4, (6, 0, 0)), (9.6, (15, 0, 3)), (10.2, (9, 0, 0)), (12.3, (10, 0, 0)), (12.9, (8, 0, 0)), (13.35, (5, 0, 0)), (13.55, (9, 0, 0)), (14.3, (1, 0, 0)), (14.7, (-9, 0, 0)), (14.95, (-2, 0, 0))])
key("traveler_head", "rotation", [(0, (0, 0, 0)), (4.6, (0, 0, 0)), (4.9, (-12, -14, 0)), (5.7, (-14, -14, 4)), (6.5, (-8, -8, 0)), (6.8, (4, 34, 0)), (7.4, (24, 0, 0)), (8.4, (30, 0, 0)), (9.6, (22, 0, 0)), (10.2, (34, 0, 0)),
                           (11.8, (30, 6, 0)), (12.4, (16, 12, 0)), (13.3, (2, 0, 0)), (13.55, (8, 0, 0)), (13.9, (-6, -10, 0)), (14.4, (24, 0, 0)), (15.0, (18, 0, 0)), (15.5, (4, 0, 0)), (16.6, (4, -16, 0)), (17.4, (0, 0, 0)), (18, (0, 0, 0))])
key("traveler_arm", "rotation", [(0, (0, 0, 0)), (4.6, (0, 0, 0)), (5.0, (6, 6, 0)), (5.5, (12, 8, 0)), (6.6, (4, 0, 0)), (9.4, (0, 0, 0)), (9.65, (22, 0, 0)), (10.4, (-4, 0, 0)), (12.4, (-6, 0, 0)), (12.9, (-6, 0, 0)), (13.35, (-5, 0, 0)), (13.5, (-9, 0, 0)), (13.8, (-5, 0, 0)), (14.4, (2, 0, 0)), (15.2, (0, 0, 0)), (18, (0, 0, 0))])
splice("traveler_lantern", "rotation", [(5.1, (-8, 0, 3)), (5.6, (-10, 0, -2)), (6.4, (-4, 0, 0)), (7.0, (12, 0, 8)), (7.6, (-14, 0, -4)), (8.4, (-9, 0, 0)), (9.5, (-6, 0, 0)), (9.75, (-38, 0, 8)), (10.1, (6, 0, -6)), (10.5, (-14, 0, 3)), (11.2, (-4, 0, 0)), (12.4, (-4, 0, 0)), (13.3, (-3, 0, 0)), (13.42, (5, 0, 2)), (13.65, (-8, 0, -2)), (13.95, (-1, 0, 0)), (14.5, (-3, 0, 0))])
key("traveler_scarf", "rotation", [(t, (6 * math.sin(t * 4), (-14 if t < 4.4 or t > 15.6 else -4) + 10 * math.sin(t * 3.1), 0)) for t in np.arange(0, 18.01, .4)])
key("traveler_scarf2", "rotation", [(t, (8 * math.sin(t * 4 - 1), 18 * math.sin(t * 3.1 - 1), 0)) for t in np.arange(0, 18.01, .4)])
show("traveler_eyes", (0, END))
tracks["traveler_eyes"]["scale"] = [(0, (1, 1, 1), "linear"), (5.35, (1, 1, 1), "linear"), (5.42, (1, .1, 1), "linear"), (5.5, (1, 1, 1), "linear"), (6.6, (1, 1, 1), "linear"), (6.75, (1.3, 1.35, 1), "linear"), (13.2, (1.3, 1.35, 1), "linear"),
                             (13.3, (1, .1, 1), "linear"), (13.6, (1, .1, 1), "linear"), (13.72, (1.35, 1.4, 1), "linear"), (14.4, (1.1, 1.1, 1), "linear")]
# Flame: steady, gutters, dies, returns with a jump.
flick = [(t, (1 + .08 * math.sin(t * 17), 1 + .13 * math.sin(t * 13), 1 + .08 * math.sin(t * 17)), "linear") for t in np.arange(0, 4.21, .15)]
flick += [(4.35, (.7, .5, .7), "linear"), (4.45, (1, 1.1, 1), "linear"), (4.6, (.5, .35, .5), "linear"), (4.7, (.85, .9, .85), "linear"), (4.85, (.4, .3, .4), "linear"), (OUT, (0, 0, 0), "step"),
          (TOUCH + .1, (.2, .2, .2), "linear"), (RELIT - .05, (.35, .5, .35), "linear"), (RELIT + .1, (1.35, 1.9, 1.35), "linear"), (RELIT + .28, (.95, .9, .95), "linear")]
flick += [(t, (1.05 + .06 * math.sin(t * 17), 1.1 + .12 * math.sin(t * 13), 1.05 + .06 * math.sin(t * 17)), "linear") for t in np.arange(14.05, 18.01, .15)]
key("traveler_flame", "scale", flick)
gutter = [(0, 4.35), (4.42, 4.58), (4.68, 4.82), (RELIT, END)]
for b in ("body", "head", "arm"): show(f"traveler_{b}_lit", *gutter)
show("floor_light_walk", (0, CUTS[1]), (CUTS[6], END))
for i, x in enumerate(CLOSE):
    t0, t1 = (np.interp(-q, [-66, -7, -2.2, 0], [0, 4.0, 4.35, 4.7]) for q in (x + 2, x - 1.99))
    t0 = CUTS[1] if i == 0 or t0 < CUTS[1] else t0
    if i == len(CLOSE) - 1 or x == 2: t1 = OUT
    if t1 <= t0: show(nth("floor_light", i))
    elif t1 < OUT: show(nth("floor_light", i), (t0, t1))
    else: key(nth("floor_light", i), "scale", [(0, (0, 0, 0), "step"), (t0, (1, 1, 1), "linear"), (4.36, (1, 1, 1), "linear"), (4.42, (.6, 1, .6), "linear"), (4.48, (1, 1, 1), "linear"), (4.62, (.45, 1, .45), "linear"), (4.7, (.8, 1, .8), "linear"), (4.88, (.3, 1, .3), "linear"), (OUT, (0, 0, 0), "step")])
key("floor_light_spot", "scale", [(0, (0, 0, 0), "step"), (RELIT, (.15, 1, .15), "linear"), (RELIT + .25, (1.1, 1, 1.0), "linear"), (RELIT + .45, (1, 1, 1), "step"), (CUTS[6], (0, 0, 0), "step")])

# Fingertip: comes down out of the dark, hesitates, touches the cap, pulls back.
TIP = world("traveler_lantern", (4.7, 10.6, -15.5), TOUCH)
D_TOUCH = unit((.28, -.62, -.73))
tip_l = [(9.8, (-128, -60, 150)), (10.8, (-88, 60, 92)), (11.6, (-44, 66, 56)), (12.3, (-15, 38, 38)), (12.7, TIP + (-1, 10, 11)), (12.95, TIP + (-1, 9, 10)), (13.3, TIP), (13.4, TIP + (0, -.4, 0)), (13.95, TIP),
         (14.3, TIP + (-2, 9, 10)), (15.2, (-50, 40, 74)), (16.4, (-104, 4, 66)), (18, (-108, 0, 64))]
dir_l = [(9.8, (0, -1, -.1)), (10.8, (.15, -.7, -.7)), (12.3, tuple(D_TOUCH)), (14.3, tuple(D_TOUCH)), (15.2, (.2, -.6, -.8)), (16.4, (.3, -.55, -.75)), (18, (.3, -.55, -.75))]
tip_r = [(8.3, (122, -140, 150)), (8.75, (138, 40, 60)), (9.1, (150, 96, 10)), (9.3, (149, 60, 0)), (9.45, (148, 2, -4)), (14.4, (148, 2, -4)), (15.4, (150, 26, 16)), (16.6, (142, -60, 96)), (18, (142, -64, 96))]
dir_r = [(8.3, (0, -1, -.1)), (9.1, (0, -.2, -1)), (9.45, (0, -.3, -1)), (14.4, (0, -.3, -1)), (16.6, (0, -.8, -.5)), (18, (0, -.8, -.5))]
def fingertip(n, s, t):
    """Index fingertip relative to the wrist, in the frame of the hand."""
    if n == "right": return np.array([0, -60., 0])
    a, b = (rot(sample(tracks[f"guardian_{n}_finger{q}"]["rotation"], t)) for q in ("", "_tip"))
    return np.array([-s * 13, -28., 0]) + a @ (np.array([0, -21., 0]) + b @ np.array([0, -21., 0]))
def arm(n, s, tips, dirs, t0, pole):
    """Two-bone reach baked to keys; blends out of the hanging pose at the start."""
    last = {}
    for i in range(int((END - t0) * 8) + 1):
        t = t0 + i / 8
        Rt, W = torso(t)
        Rh = limb(sample(dirs, t), (0, -1, -.35)); wrist = sample(tips, t) - Rh @ fingertip(n, s, t)
        sh = W((s * 122, 104, 185)); v = wrist - sh; L = min(np.linalg.norm(v), UP + LO - 1); v = unit(v)
        a = math.acos((UP ** 2 + L ** 2 - LO ** 2) / (2 * UP * L))
        p = np.array(pole, float); p = unit(p - v * (p @ v))
        el = sh + UP * (math.cos(a) * v + math.sin(a) * p); wr = sh + L * v
        Ru, Rf = limb(el - sh, p), limb(wr - el, p)
        for b, R in ((f"guardian_{n}_arm", Rt.T @ Ru), (f"guardian_{n}_forearm", Ru.T @ Rf), (f"guardian_{n}_hand", Rf.T @ Rh)):
            e = euler(R)
            if b in last: e = last[b] + (e - last[b] + 180) % 360 - 180
            last[b] = e
            if i == 0: key(b, "rotation", [(0, (0, 0, 0), "linear"), (t0 - .5, (0, 0, 0), "linear")])
            key(b, "rotation", [(t, tuple(e), "linear")])
arm("left", -1, tip_l, dir_l, 9.8, (-1, -.5, .3))
arm("right", 1, tip_r, dir_r, 8.4, (1, -.2, .5))
# ---------------------------------------------------------------- effects
def smoke(face, p, u, v, w, hh):
    x, y = (u + .5) / w * 2 - 1, (v + .5) / hh * 2 - 1
    r = math.hypot(x, y) + .25 * h("s", u // 2, v // 2)
    return CLEAR if r > .95 else pick(MIST, 3 - 1.6 * (y > .1) - (r > .7))
LAMP0 = world("traveler_lantern", (4.7, 6, -15.5), OUT)
for i in range(4):
    b, t = nth("smoke", i), OUT + .02 + i * .13; o = (LAMP0[0], 13, LAMP0[2])
    m.bone(b, o)
    m.cube(b, "puff", (o[0] - 2, o[1] - 2, o[2]), (o[0] + 2, o[1] + 2, o[2]), smoke, glow=True, rot=("z", 45 if i % 2 else 22.5))
    key(b, "scale", [(0, (0, 0, 0), "step"), (t, (.2, .2, .2), "linear"), (t + .25, (.8, .8, .8), "linear"), (t + .8, (0, 0, 0), "linear")])
    key(b, "position", [(t, (0, 0, 0), "linear"), (t + .4, (1.5 * (-1) ** i, 5, 0), "linear"), (t + .8, (3, 9 + i, 0), "linear")])
# Sparks: a few at the touch, more when the flame jumps up. Three fly together in each bone.
for i in range(4):
    b, a = nth("sparks", i), i * 2.1 + .4; t = TOUCH + .06 if i == 0 else RELIT + .02 + .03 * i
    o = TIP + (0, -1, 0) if i == 0 else world("traveler_lantern", FLAME, RELIT)
    m.bone(b, o)
    for k in range(3):
        at = o + (np.array([h(i, k, x) for x in "xyz"]) - .5) * 5
        m.cube(b, "spark", at - .4, at + .4, flat(FIRE[2 + k % 2]), glow=True, rot=("y", 45))
    q = (5 if i == 0 else 11) * (.6 + .6 * h(i)); v = np.array([math.cos(a) * q, 3 + 6 * h(i, 2), math.sin(a) * q])
    key(b, "scale", [(0, (0, 0, 0), "step"), (t, (.5, .5, .5), "linear"), (t + .35, (1.1, 1.1, 1.1), "linear"), (t + .65, (0, 0, 0), "linear")])
    key(b, "position", [(t, (0, 0, 0), "linear"), (t + .2, v * .6, "linear"), (t + .4, v * .9 + (0, -1.5, 0), "linear"), (t + .65, v + (0, -9, 0), "linear")])
# Rock and moss that slides off the waking giant.
def moss_clump(face, p, u, v, w, hh): return CLEAR if h("mc", face, u // 2, v // 2) < .2 and min(u, v, w - 1 - u, hh - 1 - v) < 3 else pick(MOSS, 1.4 + 2 * h(face, u // 3, v // 3))
fall = [("guardian_head", x, 200, 103, t, w) for x, t, w in ((-30, 7.02, 10), (22, 7.1, 12), (38, 7.36, 10), (-38, 7.45, 13), (-10, 7.7, 9), (30, 7.9, 14), (18, 9.0, 9))]
fall += [("guardian_torso", x, 130, 132, t, w) for x, t, w in ((104, 8.45, 16), (-110, 8.55, 14), (80, 8.75, 11), (-134, 9.1, 13))]
fall = [(*world(b, (x, y, z), t), t, w) for b, x, y, z, t, w in fall]      # let go exactly where the stone is
for i, (x, y, z, t, w) in enumerate(fall):                                    # a stone and the clump of moss that comes off with it
    b, s = nth("falling_rock", i), (-1) ** i; m.bone(b, (x, y, z))
    m.cube(b, "rock", (x - w / 2, y - w * .4, z - w / 2), (x + w / 2, y + w * .4, z + w / 2), GF, rot=("y", 22.5))
    x2, w2 = x + s * w * .95, w * .6
    m.cube(b, "moss", (x2 - w2 * .7, y - w2 * .1, z - w2 * .5), (x2 + w2 * .7, y + w2 * .5, z + w2 * .5), moss_clump)
    T_ = 1.45
    show(b, (t, t + T_))
    key(b, "position", [(t + q, (3 * q * s, -125 * q * q - 8 * q, -16 * q), "linear") for q in np.linspace(0, T_, 7)])
    key(b, "rotation", [(t, (0, 0, 0), "linear"), (t + T_, (-200 + 60 * h(i), 90 * h(i, 1), 120 * s), "linear")])
# Slam: three banks of dust where the hand lands, each runs its own way.
for i in range(3):
    b = nth("dust", i); o = np.array([119.5 + i * 28.5, 4, 3]); m.bone(b, o)
    for k in range(3):
        at = o + (9.5 * (k - 1), 0, 13 * (k - 1))
        m.cube(b, "puff", at + (-7, -6, 0), at + (7, 8, 0), smoke, glow=True, rot=("z", 22.5 * (k - 1)))
    t = SLAM + .02 * i; d = (i - 1) * 15
    key(b, "scale", [(0, (0, 0, 0), "step"), (t, (.4, .4, .4), "linear"), (t + .18, (1.4, 1.3, 1.4), "linear"), (t + .8, (0, 0, 0), "linear")])
    key(b, "position", [(t, (0, 0, 0), "linear"), (t + .18, (d * .7, 5, -6), "linear"), (t + .8, (d, 11, -10), "linear")])
# Fireflies of light that rise in the finale, in four loose swarms.
for i in range(4):
    b = nth("embers", i); o = np.array([-114. + 84 * i, 11, 0]); m.bone(b, o)
    for k in range(4 if i % 2 else 3):
        at = o + (24 * (k - 1.5), 12 * (h(i, k) - .5), 34 * (h(i, k, 3) - .5)); r = .7 + .3 * h(i, k, 4)
        m.cube(b, "ember", at - r, at + r, flat(FIRE[2]), glow=True, rot=("y", 45))
    t = 15.3 + .35 * i
    show(b, (t, END))
    key(b, "position", [(t, (0, 0, 0)), (t + .7, (6 * math.sin(i), 16, 0)), (18, (-6 * math.sin(i), 46 + 18 * h(i, 7), 5))])

# ---------------------------------------------------------------- camera
def shot(i, eye, look, follow=0, curve=ease):
    a, b = CUTS[i], CUTS[i + 1]
    n = round((b - a) * 10)
    for k in range(n + 1):
        t = a + (b - a) * k / n if k < n else b - .004
        e = curve(k / n); shift = np.array([trav(t)[0] * follow, 0, 0])
        E, L = (np.array(p, float) * (1 - e) + np.array(q, float) * e + shift for p, q in (eye, look))
        j = sum(a_ * math.exp(-(t - t0) * 5) * (t >= t0) for t0, a_ in ((6.98, .5), (SLAM, 5.0)))
        J = j * np.array([math.sin(t * 61), math.sin(t * 47 + 1), 0])
        mode = "linear" if k < n or i == 6 else "step"
        key("camera", "position", [(t, tuple(E + J), mode)]); key("camera_target", "position", [(t, tuple(L + J * .5), mode)])
m.bone("camera", (0, 0, 0)); m.bone("camera_target", (0, 0, 0))
shot(0, [(66, 58, -345), (26, 44, -292)], [(-4, 66, 60), (-4, 62, 60)])
shot(1, [(-44, 15, -40), (-34, 14, -30)], [(-7, 13, 0), (-10, 12.5, 0)], follow=1)
shot(2, [(16, 8, -84), (10, 7, -74)], [(-3, 74, 90), (0, 92, 90)])
shot(3, [(-196, 34, -196), (-168, 26, -190)], [(16, 74, 90), (22, 84, 90)])
shot(4, [(140, 30, -100), (112, 22, -84)], [(-4, 50, 14), (0, 38, 8)])
shot(5, [(48, 21, 36), (36, 17.5, 27)], [(-9, 17, 6), (-7, 14.5, 4)])
shot(6, [(16, 28, -160), (50, 58, -396)], [(-10, 60, 40), (-8, 56, 60)])

m.clip("film", END, "once", tracks)

def fit(m):
    """The list of groups in the order of the set: scenery, people, light, dust. A part keeps the name of its owner only where both have one."""
    m.unwrap("guardian_left_eye", "guardian_right_eye")
    m.join_still("guardian"); m.join_still("traveler")
    sets = {"scenery": ("sky", "moon", "clouds", "peaks", "cliffs", "shade", "foreground", "bridge", "lamps"), "fog": [nth("mist", i) for i in range(6)],
            "floor_lights": [*(nth("floor_light", i) for i in range(len(CLOSE))), "floor_light_spot"],
            "vfx": [nth(n, i) for n, count in (("smoke", 4), ("sparks", 4), ("falling_rock", len(fall)), ("dust", 3), ("embers", 4)) for i in range(count)]}
    for name, parts in sets.items():
        m.folder(name)
        m.regroup({part: name for part in parts})
    m.regroup({"camera": None, "camera_target": None})
    owned = {n: n.split("_", 1)[1] for n in m.bones if n.startswith(("traveler_", "guardian_"))}
    twice = {s for s in owned.values() if list(owned.values()).count(s) > 1} | set(m.bones)
    m.rename({n: s for n, s in owned.items() if s not in twice})


if __name__ == "__main__":
    out = HERE.parent / "models" / "cinematic_lantern.bbmodel"
    fit(m)
    m.save(out)
    print(f"{out.stat().st_size / 1e6:.2f} MB, {sum(len(c) for b in tracks.values() for c in b.values())} keys")
