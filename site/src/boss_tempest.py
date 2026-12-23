"""Orzhakar, the Unchained Storm: a proud old dragon that broke out of its seal and wants everybody to know.

Outline first: raised torso on two hind legs, S-shaped neck, horns forked like lightning, ragged wings held
high, long tail ending in a fork. Copper belly against dark teal scales, dusk-coloured membranes, one glow colour.
"""
from bossa_craft import CLEAR, HERE, Boss, arrange, both, cos, finish, h, hit, math, mc_speed, merge, pi, pick, ramp, show, sin, skill, stride, sway, whip, write_json

SCALE = ramp("0b1220", "13202f", "1b3343", "28505d", "3f7678", "6fa695")
BACK = ramp("080d18", "0e1826", "152736", "1f3d4b", "2f5a62", "4c8480")
COPPER = ramp("4a2015", "7a3a1e", "a95c2c", "d18a43", "edbb6c", "fbe3a4")
HORN = ramp("1d1a26", "3a3038", "655048", "9a7f5f", "cdb685", "f1e6bd")
DUSK = ramp("1d1231", "331a4a", "55235c", "85305f", "b94a58", "e67c50", "f8b765")
IRON = ramp("33343f", "565d6c", "8290a0", "b4c1c9", "e6eeec")
BOLT = ramp("1c4fc4", "2f8df0", "5cc8ff", "b0f1ff", "f4ffff")
BLAZE = ramp("d1491a", "f58a1f", "ffc03a", "ffe88a", "fffdf0")
MOUTH = ramp("3a0c1e", "6d1830", "a52d3f", "d5565a")

m = Boss("boss_tempest")


# ------------------------------------------------------------------ materials
def scales(r=SCALE, base=2.3, tall=4, wide=6, fade=1.0):
    """Overlapping scales: only the lower rim of each scale is drawn, so the face stays calm."""
    def paint(f, p, u, v, w, hh):
        row = v // tall
        c, q = (u + (wide // 2) * (row % 2)) % wide, v % tall
        k = base + fade * (0.35 - v / max(1, hh - 1)) - (0.9 if f == "up" else 0)
        if (q == tall - 1 and c in (2, 3)) or (q == tall - 2 and c in (1, 4)) or (q == tall - 3 and c in (0, 5)):
            k -= 1
        elif q == tall - 2 and c in (2, 3) and h(row, u // wide, w) > 0.45:
            k += 1
        return pick(r, k)
    return paint


def belly(cut, r=SCALE, base=2.3, plate=5, z0=0.0):
    """Scales above cut, ribbed copper plates below it."""
    top = scales(r, base)

    def paint(f, p, u, v, w, hh):
        if f in ("up", "south") or (f in ("east", "west") and p[1] > cut):
            return top(f, p, u, v, w, hh)
        if f == "north":                                        # breast plates seen from the front
            x = abs(u + 0.5 - w / 2)
            q = (v + int(x * 0.6)) % plate                      # chevrons; straight rows looked like a wooden crate
            return pick(COPPER, 3.5 - 2.2 * x / w + (0.8 if q == 0 else -1.3 if q == plate - 1 else 0))
        q = (p[2] - z0) % plate
        edge = f != "down" and p[1] > cut - 1.2
        k = 3.0 + (1.1 if q < 1 else -1.7 if q > plate - 1 else 0) * (0.6 if f == "down" else 1) - (1 if edge else 0)
        return pick(COPPER, k)
    return paint


def horn(f, p, u, v, w, hh):
    k = 1.2 + 3.4 * (1 - (v if hh > w else u) / max(hh, w)) if f in ("up", "down") else 2.4
    ring = -1 if int(p[2]) % 4 == 0 else 0
    return pick(HORN, k + ring)


def horn_tip(f, p, u, v, w, hh):
    """Bone that turns into standing lightning towards the point."""
    k = (p[2] - HZ - 24) / 21
    if k < 0.5 and (u + v * 2) % 7 > k * 9:
        return pick(HORN, 2 + 3 * k)
    return pick(BOLT, 0.6 + 4.4 * k)


def claw(f, p, u, v, w, hh):
    return pick(HORN, 4.6 - 2.4 * v / max(1, hh - 1)) if f != "up" else pick(HORN, 3.6)


def toe_paint(front):
    s = scales(BACK, 2.8, 3, 3)

    def paint(f, p, u, v, w, hh):
        d = p[2] - front
        if d < 4:
            return pick(HORN, 4 - 0.7 * d - (1 if f == "down" else 0) - (0.8 if u in (0, w - 1) else 0))
        return pick(COPPER, 2) if d < 5 else s(f, p, u, v, w, hh)
    return paint


def vein_map(w, hh, seed, forks=3, start=None):
    """Texels of a forked bolt that runs down the face. Value 2 is the core, 1 the rim."""
    out = {}

    def run(x, y, slope, stop, strong):
        k = 0
        while 0 <= y < stop:
            if k % 4 == 0:
                slope = (1 if h(seed, "s", x, y) > 0.5 else -1) * (0.5 + h(seed, "a", y, x))
            x += slope * 0.8
            xi = int(round(x))
            out[(xi, int(y))] = 2
            if strong:
                out[(xi + 1, int(y))] = 2
                out.setdefault((xi + 2, int(y)), 1)
            if strong and k % 5 == 3 and h(seed, "f", y) < forks / 4:
                run(x, y + 1, -slope, min(stop, y + 4 + 6 * h(seed, "l", y)), False)
            y += 1
            k += 1
    run(w * (0.3 + 0.4 * h(seed, w)) if start is None else start, 0, 1, hh, True)
    return out


def veins(seed, forks=3, r=BOLT, faces=("east", "west", "up", "north", "south"), across=False):
    cache = {}

    def paint(f, p, u, v, w, hh):
        if f not in faces:
            return CLEAR
        a, b, ww, hx = (v, u, hh, w) if across else (u, v, w, hh)
        if f not in cache:
            cache[f] = vein_map(ww, hx, f"{seed}{'side' if f in ('east', 'west') else f}", forks)
        c = cache[f].get((a, b), 0)
        return CLEAR if not c else r[3 if c == 2 else 1]
    return paint


def crest(z0, z1, y0, tall, count, r=SCALE, lean=0.65):
    """Row of back-swept spikes on a plane at X = 0."""
    def paint(f, p, u, v, w, hh):
        k = (p[2] - z0) / (z1 - z0) * count
        i, x = int(k), k % 1
        top = tall * (0.75 + 0.25 * h("crest", z0, i)) * (x / lean if x < lean else (1 - x) / (1 - lean) * 1.0)
        y = p[1] - y0
        if y > max(top, 0.9):
            return CLEAR
        return pick(r, 1.2 + 3.6 * y / tall + (1 if y > top - 1.6 else 0))
    return paint


def pec_skin(f, p, u, v, w, hh):
    """Breast muscle: copper towards the middle, scales towards the shoulder."""
    edge = 6 - 0.35 * v
    if f == "north" and abs(p[0]) < edge:
        return pick(COPPER, 3 if abs(p[0]) < edge - 1 else 1.4)
    return scales(base=3)(f, p, u, v, w, hh)


# ------------------------------------------------------------------ torso
HIP = (0, 46, 12)
m.bone("root", (0, 0, 0))
m.bone("mover", (0, 0, 0), "root")             # leaps, spins and falls; effects stay on the root
m.bone("body", HIP, "mover", (16, 0, 0))
m.cube("body", "hips", (-10, 36, 3), (10, 56, 23), belly(43, z0=3))
m.cube("body", "back_crest", (0, 55, 0), (0, 65, 26), crest(0, 26, 55, 10, 3))
m.bone("chest", (0, 48, 4), "body", (28, 0, 0))
m.cube("chest", "waist", (-8, 39, -8), (8, 56, 9), belly(45, z0=-8))
m.cube("chest", "ribs", (-14, 36, -30), (14, 63, -5), belly(44, z0=-30))
m.cube("chest", "keel", (-8, 31, -28), (8, 40, -9), belly(38, z0=-28))
m.pair("chest", "pec", (1, 38, -34), (17, 54, -16), pec_skin)
m.pair("chest", "shoulder", (12, 46, -30), (23, 66, -10), scales(base=2.9), rot=("z", -22.5))
m.cube("chest", "chest_crest", (0, 60, -26), (0, 73, 2), crest(-26, 2, 60, 13, 3))

# ------------------------------------------------------------------ neck, laid out along -Z
NECK = [(13, 19, 21, 30), (12, 15, 17, 72), (12, 12.5, 14.5, 116), (12, 11, 12.5, 112), (12, 10.5, 12, 62)]   # length, width, height, world pitch
z, NY, up, NECKS = -28.0, 52, 44, []
for i, (n, w, t, pitch) in enumerate(NECK, 1):
    b = f"neck_{i}"
    m.bone(b, (0, NY, z), f"neck_{i - 1}" if i > 1 else "chest", (pitch - up, 0, 0))
    m.cube(b, f"neck{i}", (-w / 2, NY - t / 2, z - n - 1.5), (w / 2, NY + t / 2, z + 2.5), belly(NY - t * 0.18, z0=z, plate=5))
    m.cube(b, f"neck_crest{i}", (0, NY + t / 2 - 0.5, z - n), (0, NY + t / 2 + 8, z + 2), crest(z - n, z + 2, NY + t / 2 - 0.5, 8.5, 2))
    NECKS.append(b)
    z, up = z - n, pitch
HZ = z


def lock(z0, long, x0, wide, r, seed, tongues=3):
    """Ragged storm-cloud mane: wide at the root, breaking into tongues that all point to the tip."""
    def paint(f, p, u, v, w, hh):
        k, off = (p[2] - z0) / long, (abs(p[0]) - x0) / wide
        edge = 1 - k ** 1.6
        saw = ((k * tongues + off * 1.4 + h(seed) * 2) % 1)
        if off > edge * (0.62 + 0.38 * saw) or k > 0.55 + 0.45 * saw * (1 - off * 0.6):
            return CLEAR
        return pick(r, 1.0 + 3.4 * k + (1.2 if (off * 9 + k * 4) % 3 < 1 else 0))
    return paint


for i, zz, yaw, lift in ((5, HZ + 5, 30, 14), (4, HZ + 16, 36, 4)):
    x0 = 4.5
    for s in "lr":
        g = 1 if s == "r" else -1
        m.bone(f"mane_{s}{i}", (g * x0, NY + 3, zz), f"neck_{i}", (lift, g * yaw, 0))
    m.pair("mane_{}%d" % i, f"mane{i}", (x0, NY + 3, zz - 1), (x0 + 12, NY + 3, zz + 23), lock(zz - 1, 24, x0, 12, DUSK, i))

# ------------------------------------------------------------------ head
HY, BIG = NY + 1, 1.25                       # head parts are written at three quarters of their size
m.bone("h_head", (0, HY, HZ), NECKS[-1], (-10 - NECK[-1][3], 0, 0))


def head_box(name, lo, hi, paint, bone="h_head", pair=False, **k):
    lo, hi = [a * BIG for a in lo], [a * BIG for a in hi]
    a, b = (lo[0], HY + lo[1], HZ + lo[2]), (hi[0], HY + hi[1], HZ + hi[2])

    def scaled(f, p, *rest):
        return paint(f, (p[0] / BIG, HY + (p[1] - HY) / BIG, HZ + (p[2] - HZ) / BIG), *rest)
    (m.pair if pair else m.cube)(bone, name, a, b, scaled, **k)


def hp(x, y, z):
    return (x * BIG, HY + y * BIG, HZ + z * BIG)


def face_skin(base=2.6, r=SCALE):
    s = scales(r, base, 3, 4, 0.6)

    def paint(f, p, u, v, w, hh):
        if f == "down":
            return pick(MOUTH, 1.2 + (1 if int(p[2]) % 3 else 0))
        if f == "up" and abs(p[0]) < 1.6:
            return pick(COPPER, 3.4 if int(p[2]) % 3 else 2)      # copper blaze down the nose
        if f in ("east", "west", "north") and v == hh - 1:
            return pick(COPPER, 3)
        return s(f, p, u, v, w, hh)
    return paint


def jaw_skin(f, p, u, v, w, hh):
    if f == "up":
        return pick(MOUTH, 1.4 + 1.5 * (abs(p[0]) < 2.4) - (1 if abs(p[0]) < 0.6 else 0))
    return belly(HY - 7.5, z0=HZ - 29, plate=4)(f, p, u, v, w, hh)


def fangs(z0, up):
    def paint(f, p, u, v, w, hh):
        if f in ("up", "down", "south"):
            return CLEAR
        along = p[2] - z0 if f in ("east", "west") else p[0]
        big = 1.0 if (f != "north" and along < 5) or (f == "north" and abs(p[0]) > 3) else 0.6
        y = (v if not up else hh - 1 - v) / hh
        return pick(HORN, 5 - 2 * y) if y < big * (1 - abs((along / 3) % 1 - 0.5) * 1.6) else CLEAR
    return paint


def eye(f, p, u, v, w, hh):
    if f in ("up", "down", "south"):
        return BOLT[0]
    x = u if f == "west" else w - 1 - u
    if f == "north":
        return BOLT[4 if v < hh - 1 else 2]
    return BOLT[0] if v == hh - 1 or u in (0, w - 1) else (6, 14, 34, 255) if x == w // 2 else BOLT[4 if v == 0 else 3]


def fin(cx, cy, r0, r=DUSK):
    """Ear fan: ribs from one corner with a scalloped rim."""
    def paint(f, p, u, v, w, hh):
        a, b = abs(p[0]) - cx, p[1] - cy
        d, turn = math.hypot(a, b), math.degrees(math.atan2(b, a))
        rib = (turn + 90) / 26 % 1
        if d > r0 * (0.72 + 0.28 * abs(rib - 0.5) * 2) or turn < -38 or turn > 88:
            return CLEAR
        return pick(SCALE, 3.4) if min(rib, 1 - rib) * d < 1.1 else pick(r, 1.2 + 4.2 * d / r0)
    return paint


head_box("skull", (-7, -5, -13), (7, 7, 3), face_skin(2.4))
head_box("cheek", (-8.5, -5, -9), (8.5, 2, 1), scales(base=2.9))
head_box("snout", (-5, -3.5, -28), (5, 3.5, -12), face_skin(2.8))
head_box("nose", (-5.6, -3, -33), (5.6, 2.2, -26), face_skin(3.0))
head_box("nose_horn", (-1.5, 1.5, -33), (1.5, 7.5, -29.5), claw, rot=("x", 22.5))
head_box("brow", (3, 4.6, -17), (8.8, 7.8, -5), scales(BACK, 3.4, 2, 4), pair=True, rot=("x", -22.5))
head_box("eye", (5.2, 0.6, -14), (8.2, 4.8, -7.4), eye, pair=True, glow=True)
head_box("fangs", (-5.3, -7, -32.6), (5.3, -2.8, -12), fangs(HZ - 32.6, False))
m.bone("jaw", hp(0, -4, -5), "h_head", (-14, 0, 0))
head_box("jaw", (-5, -9.5, -29), (5, -5.5, -3), jaw_skin, bone="jaw")
head_box("fangs_low", (-4.8, -6, -28.6), (4.8, -2.4, -13), fangs(HZ - 28.6, True), bone="jaw")
head_box("chin", (0, -18, -28), (0, -8, -12), lambda f, p, u, v, w, hh: CLEAR if (v / hh) > 0.25 + 0.75 * abs(math.sin((p[2] - HZ + 28) / 16 * pi * 1.5)) * (1 - (p[2] - HZ + 28) / 34) else pick(COPPER, 4.2 - 3 * v / hh), bone="jaw")
for s, g in (("r", 1), ("l", -1)):
    m.bone(f"ear_{s}", hp(g * 8, 1, -2), "h_head", (0, -g * 38, g * 10))
    # Lightning horns: three straight runs with hard corners, plus a side tine.
    m.bone(f"horn_{s}1", hp(g * 5, 6, -3), "h_head", (-22, g * 34, 0))
    m.bone(f"horn_{s}2", hp(g * 5, 6, 13), f"horn_{s}1", (-46, -g * 30, 0))
    m.bone(f"horn_{s}3", hp(g * 5, 6, 26), f"horn_{s}2", (50, g * 34, 0))
head_box("ear", (8, -5, -2), (23, 16, -2), fin(8, HY + 0.5, 15.5), bone="ear_{}", pair=True)
head_box("horn", (2, 3, -5), (8, 9, 14), horn, bone="horn_{}1", pair=True)
head_box("horn_mid", (2.8, 3.8, 12), (7.2, 8.2, 28), horn, bone="horn_{}2", pair=True)
head_box("horn_tine", (3.8, 7, 12), (6.2, 19, 15), claw, bone="horn_{}2", pair=True, rot=("x", 22.5))
head_box("horn_tip", (3.6, 4.6, 24.4), (6.4, 7.4, 45), horn_tip, bone="horn_{}3", pair=True, glow=True)

# ------------------------------------------------------------------ tail, laid out along +Z
TAIL = [(14, 15, 15, -34, 0), (14, 13, 13, -44, 6), (14, 11, 11.5, -40, 16), (14, 9.5, 10, -24, 28), (14, 8, 8.4, -8, 40), (14, 6.6, 7, 6, 52), (14, 5.2, 5.6, 14, 60), (12, 4, 4.4, 20, 60)]
z, up, side, TAILS = 21.0, 16, 0, []
for i, (n, w, t, pitch, yaw) in enumerate(TAIL, 1):
    b = f"tail_{i}"
    # A world pitch below 0 would raise a tail that points to +Z, hence the sign.
    m.bone(b, (0, 45, z), f"tail_{i - 1}" if i > 1 else "body", (-pitch - up if i == 1 else -pitch + TAIL[i - 2][3], yaw - side, 0))
    m.cube(b, f"tail{i}", (-w / 2, 45 - t / 2, z - 2), (w / 2, 45 + t / 2, z + n + 1.5), belly(45 - t * 0.2, z0=z, plate=4))
    if i < 4:
        m.cube(b, f"tail_crest{i}", (0, 45 + t / 2 - 0.5, z), (0, 45 + t / 2 + 6.5 - i * 0.3, z + n), crest(z, z + n, 45 + t / 2 - 0.5, 7 - i * 0.3, 2))
    TAILS.append(b)
    z, side = z + n, yaw
for s, g in (("r", 1), ("l", -1)):
    m.bone(f"fork_{s}", (g * 1, 45, z - 1), "tail_8", (0, g * 32, 0))
    m.bone(f"fork_{s}2", (g * 1, 45, z + 12), f"fork_{s}", (0, -g * 44, 0))
m.pair("fork_{}", "fork", (-0.6, 43.4, z - 2), (2.6, 46.6, z + 13), horn)
m.pair("fork_{}2", "fork_tip", (0, 44, z + 11.4), (2, 46, z + 27), lambda f, p, u, v, w, hh: pick(BOLT, 0.8 + 3.6 * (p[2] - z - 11) / 14), glow=True)

# ------------------------------------------------------------------ legs, laid out straight down
for s, g in (("r", 1), ("l", -1)):
    m.bone(f"leg_{s}", (g * 11, 44, 12), "body")
    m.bone(f"shin_{s}", (g * 11, 21, 12), f"leg_{s}")
    m.bone(f"foot_{s}", (g * 11, -2, 12), f"shin_{s}")
    m.bone(f"toes_{s}", (g * 11, -16, 12), f"foot_{s}")
    for k, turn in ((1, 22.5), (2, 0), (3, -22.5)):
        m.bone(f"toe_{s}{k}", (g * (11 + 3 * (2 - k)), -16, 9), f"toes_{s}", (0, -g * turn, 0))
m.pair("leg_{}", "thigh", (4.5, 24, 1), (18.5, 51, 21), scales(base=2.6))
m.pair("leg_{}", "knee", (5.8, 15.5, 4), (16.2, 28, 17), scales(base=2.9))
m.pair("shin_{}", "shin", (6.4, -4, 7), (15.6, 19, 18), scales(base=2.5))
m.pair("foot_{}", "ankle", (7.6, -18, 8.6), (14.4, 1.5, 15.6), scales(BACK, 2.9))
for k in (1, 2, 3):
    x = 11 + 3 * (2 - k)
    m.pair("toe_{}%d" % k, f"toe{k}", (x - 2.4, -19, -5 + abs(k - 2) * 2), (x + 2.4, -14, 13), toe_paint(-5 + abs(k - 2) * 2))
m.leg("right", "leg_r", "shin_r", "foot_r", "toes_r", target=(20, 3, 8), pitch=-34, yaw=-16)
m.leg("left", "leg_l", "shin_l", "foot_l", "toes_l", target=(-20, 3, -2), pitch=-34, yaw=12)

# ------------------------------------------------------------------ arms
for s, g in (("r", 1), ("l", -1)):
    m.bone(f"arm_{s}", (g * 15, 47, -21), "chest", world=(-28, -g * 6, g * 24))
    m.bone(f"forearm_{s}", (g * 15, 30, -21), f"arm_{s}", (92, 0, -g * 12))
    m.bone(f"hand_{s}", (g * 15, 13, -21), f"forearm_{s}", (-34, 0, 0))
    for k in (1, 2, 3):
        m.bone(f"claw_{s}{k}", (g * 15, 8, -21 + 3.2 * (k - 2)), f"hand_{s}", (8 * (2 - k), 0, -g * 24))
m.pair("arm_{}", "upper_arm", (11, 28, -25.5), (19, 51, -16.5), scales(base=2.7))
m.pair("forearm_{}", "forearm", (11.4, 11.5, -24.6), (18.6, 33, -17.4), scales(BACK, 3.2))
m.pair("forearm_{}", "elbow_blade", (15, 18, -17.8), (15, 40, -9), lambda f, p, u, v, w, hh: CLEAR if (p[2] + 17.8) / 9 > (1 - v / hh) ** 1.4 * (0.75 + 0.25 * ((v / 5) % 1)) else pick(HORN, 1 + 4 * (1 - v / hh)))
m.pair("hand_{}", "palm", (12, 6.5, -26), (18, 14, -16), scales(BACK, 3.4))
for k in (1, 2, 3):
    zc = -21 + 3.2 * (k - 2)
    m.pair("claw_{}%d" % k, f"claw{k}", (13.7, -3.5, zc - 1.3), (16.3, 9, zc + 1.3), lambda f, p, u, v, w, hh: pick(HORN, 5.4 - (p[1] + 3.5) * 0.45) if p[1] < 3.5 else pick(BACK, 3.4))

# ------------------------------------------------------------------ wings, laid out along X, membrane hanging to -Y
WX, WY, WZ = 9, 60, -12


def membrane(x0, x1, y1, tall, near_, far, seed, ribs=0):
    """Panel hanging from y1. near_ and far are its depth (0..1) at both ends; the rim is scalloped and torn."""
    def paint(f, p, u, v, w, hh):
        x, d = (abs(p[0]) - x0) / (x1 - x0), (y1 - p[1]) / tall
        rim = near_ + (far - near_) * x
        rim -= 0.10 * abs(sin(x * pi * 2.5 + seed)) + 0.05 * (int(x * w / 2) % 2) * h(seed, int(x * w / 2))
        slit = h(seed, "slit", int(x * 7))
        if slit > 0.62 and abs((x * 7) % 1 - 0.5) < 0.16 * (d - rim * 0.55) / 0.2:
            return CLEAR                                       # old tears that open towards the rim
        if d > rim:
            return CLEAR
        k = d / max(rim, 0.05)
        vein = abs(((x * 4 + d * 1.2 + seed) % 1) - 0.5) < 0.07
        return pick(DUSK, 0.6 + 4.6 * k ** 1.5 + (1.2 if d > rim - 1.6 / tall else 0) - (1.2 if vein else 0))
    return paint


def strut(base):
    def paint(f, p, u, v, w, hh):
        return pick(BACK, base + (1.2 if v == 0 else -0.9 if v == hh - 1 else 0) + (0.8 if u % 6 == 0 else 0))
    return paint


FINGERS = [("a", 40, 47, 44, 46), ("b", 0, 46, 40, 44), ("c", -44, 42, 30, 40)]   # world roll, lengths, membrane depth
E, W0 = WX + 36, WX + 36 + 46
for s, g in (("r", 1), ("l", -1)):
    m.bone(f"wing_{s}", (g * WX, WY, WZ), "chest", world=(0, -g * 20, g * 42))
    m.bone(f"wing_{s}2", (g * E, WY, WZ), f"wing_{s}", (0, g * 10, g * 36))
    for name, roll, n1, n2, _ in FINGERS:
        m.bone(f"wing_{s}_{name}", (g * W0, WY, WZ), f"wing_{s}2", (0, g * (6 if name == "a" else 0), g * (roll - 78)))
        m.bone(f"wing_{s}_{name}2", (g * (W0 + n1), WY, WZ), f"wing_{s}_{name}", (0, 0, -g * 12))
m.pair("wing_{}", "wing_arm", (WX - 3, WY - 4, WZ - 4), (E + 2, WY + 4, WZ + 4), scales(base=2.6))
m.pair("wing_{}", "web_in", (WX, WY - 40, WZ + 0.6), (E, WY, WZ + 0.6), membrane(WX, E, WY, 40, 0.55, 0.98, 1))
m.pair("wing_{}2", "wing_forearm", (E - 1, WY - 3, WZ - 3), (W0 + 1, WY + 3, WZ + 3), scales(base=2.8))
m.pair("wing_{}2", "web_mid", (E, WY - 46, WZ + 0.9), (W0, WY, WZ + 0.9), membrane(E, W0, WY, 46, 0.98, 0.75, 2.2))
m.pair("wing_{}2", "thumb", (W0 - 1, WY + 1, WZ - 2), (W0 + 2.4, WY + 15, WZ + 1.4), claw, rot=("z", -22.5))
for j, (name, roll, n1, n2, deep) in enumerate(FINGERS):
    x1, x2, zz = W0 + n1, W0 + n1 + n2, WZ - 0.4 * j
    m.pair("wing_{}_" + name, f"finger_{name}", (W0 - 0.5, WY - 2, zz - 1.6), (x1 + 0.5, WY + 1.4, zz + 1.6), strut(3))
    m.pair("wing_{}_" + name, f"web_{name}", (W0, WY - deep, zz), (x1, WY, zz), membrane(W0, x1, WY, deep, 0.35, 0.8, j + 3))
    m.pair("wing_{}_" + name + "2", f"finger_{name}2", (x1 - 1, WY - 1.4, zz - 1.1), (x2, WY + 1, zz + 1.1), strut(3.8))
    m.pair("wing_{}_" + name + "2", f"web_{name}2", (x1, WY - deep, zz), (x2 - 3, WY, zz), membrane(x1, x2 - 3, WY, deep, 0.8, 0.06, j + 6))

# ------------------------------------------------------------------ lightning under the scales
def vein(name, parent, lo, hi, seed, glow=0.4, pair=False, r=BOLT, **k):
    """Overlay a hair above the skin. Its bone shrinks below the skin to switch the light off."""
    lo, hi = [a - glow for a in lo], [a + glow for a in hi]
    mid = [(a + b) / 2 for a, b in zip(lo, hi)]
    if pair:
        for s, g in (("r", 1), ("l", -1)):
            m.bone(name.format(s), (g * mid[0], *mid[1:]), parent.format(s))
        m.pair(name, seed, lo, hi, veins(seed, r=r, **k), glow=True)
    else:
        m.bone(name, mid, parent)
        m.cube(name, seed, lo, hi, veins(seed, r=r, **k), glow=True)
    return name


SIDES = ("east", "west")
n2, n4 = NECK[1], NECK[3]
VEINS = [vein("vein_tail4", "tail_4", (-4.7, 40, 63), (4.7, 50, 78), "tail4", across=True, faces=SIDES),
         vein("vein_tail2", "tail_2", (-6.5, 38.5, 35), (6.5, 51.5, 50), "tail2", across=True, faces=SIDES),
         vein("vein_ribs", "chest", (-14, 36, -30), (14, 63, -5), "ribs", faces=("east", "west", "up")),
         vein("vein_neck2", "neck_2", (-7.5, 43.5, -54.5), (7.5, 60.5, -39), "neck2", across=True, faces=SIDES),
         vein("vein_neck4", "neck_4", (-5.5, 45.75, -78.5), (5.5, 58.25, -63), "neck4", across=True, faces=SIDES)]
vein("vein_{}_pec", "chest", (1, 38, -34), (17, 54, -16), "pec", pair=True, faces=("north", "east"))
vein("vein_{}_thigh", "leg_{}", (4.5, 24, 1), (18.5, 51, 21), "thigh", pair=True, faces=("east", "north"))

# ------------------------------------------------------------------ the broken seal: collar, shackle, chains


def iron(f, p, u, v, w, hh):
    rune = (u % 8 in (3, 4) and 1 <= v <= hh - 2) or (u % 8 in (2, 5) and v == hh // 2)
    return pick(COPPER, 4.4) if rune and f not in ("north", "south") else pick(IRON, 2.4 + (1 if v == 0 or u == 0 else -1.2 if v == hh - 1 or u == w - 1 else 0))


def links(f, p, u, v, w, hh):
    k = v % 7
    wide = 4 if k in (1, 2, 3, 4) else 1.5
    x = abs(u + 0.5 - w / 2)
    if x > wide or (k in (2, 3) and x < 2):
        return CLEAR
    return pick(IRON, 3.4 if u < w / 2 else 1.6)


m.bone("seal_collar", (0, 52, -34), "neck_1")
m.cube("seal_collar", "collar", (-11, 40, -38), (11, 64, -32), iron)
m.bone("seal_chain", (0, 40, -35), "seal_collar", (-62, 0, 0))
m.cube("seal_chain", "chain", (-4, 1, -35), (4, 41, -35), links)
m.bone("seal_shackle", (-15, 14, -21), "forearm_l")
m.cube("seal_shackle", "shackle", (-19.6, 13, -25.6), (-10.4, 18, -16.4), iron)
m.bone("seal_shackle_chain", (-15, 15, -16), "seal_shackle", (62, 0, 0))
m.cube("seal_shackle_chain", "chain_b", (-19, -16, -16), (-11, 16, -16), links)
m.armour += ["seal_collar", "seal_shackle"]

# ------------------------------------------------------------------ second phase: gold fire in veins, wings and horns
vein("blaze_ribs", "chest", (-14, 36, -30), (14, 63, -5), "blaze ribs", 0.7, r=BLAZE, forks=5)
vein("blaze_{}_pec", "chest", (1, 38, -34), (17, 54, -16), "blaze pec", 0.7, pair=True, r=BLAZE, forks=5, faces=("north", "east"))
vein("blaze_neck4", "neck_4", (-5.5, 45.75, -78.5), (5.5, 58.25, -63), "blaze neck4", 0.7, r=BLAZE, forks=5, across=True, faces=SIDES)


def flame(f, p, u, v, w, hh):
    """Tongue of fire along +Z, wide at the root."""
    k = (p[2] - HZ - 20) / 30
    off = abs(p[1] - HY - 6) / 7
    edge = (1 - k) ** 0.7 * (0.6 + 0.4 * abs(sin(k * 9 + (2 if p[1] > HY + 6 else 0))))
    return CLEAR if off > edge else pick(BLAZE, 4.4 - 2.6 * off / max(edge, 0.1) - 1.6 * k)


def wing_bolts(x0, tall, seed):
    """Forks of light that run from the finger to the torn rim."""
    cache = {}

    def paint(f, p, u, v, w, hh):
        if not cache:
            for j in range(3):
                for key, val in vein_map(w, int(hh * (0.75 - 0.12 * j)), f"{seed}{j}", 2, start=w * (0.18 + 0.3 * j)).items():
                    cache[key] = max(val, cache.get(key, 0))
        c = cache.get((u if f == "north" else w - 1 - u, v), 0)
        return CLEAR if not c else BLAZE[3 if c == 2 else 1]
    return paint


for s, g in (("r", 1), ("l", -1)):
    m.bone(f"blaze_{s}_horn", hp(g * 5, 6, 26), f"horn_{s}3")
    for name in "ab":
        m.bone(f"blaze_{s}_wing_{name}", (g * W0, WY, WZ), f"wing_{s}_{name}")
m.pair("blaze_{}_horn", "horn_fire", (6.25, HY - 1, HZ + 20), (6.25, HY + 13, HZ + 50), flame, glow=True)
for j, name in enumerate("ab"):
    m.pair("blaze_{}_wing_" + name, "wing_bolt_" + name, (W0, WY - 36, WZ - 0.4 * j - 0.25), (W0 + 46, WY, WZ - 0.4 * j - 0.25), wing_bolts(W0, 36, name), glow=True)
BLAZES = ["blaze_ribs", "blaze_r_pec", "blaze_l_pec", "blaze_neck4", "blaze_r_horn", "blaze_l_horn",
          "blaze_r_wing_a", "blaze_l_wing_a", "blaze_r_wing_b", "blaze_l_wing_b"]


# ------------------------------------------------------------------ effects
def quarter(sign):
    """A quarter of a shock ring with a jagged outer rim."""
    def paint(f, p, u, v, w, hh):
        x, zz = abs(p[0]), p[2] * sign
        d, a = math.hypot(x, zz) / 46, math.atan2(zz, x)
        saw = 0.07 * abs(((a * 5.1 + 0.3) % 1) * 2 - 1) + 0.05 * abs(((a * 11.5) % 1) * 2 - 1)
        out, inn = 0.86 + saw, 0.70 + 1.3 * saw
        if 0.52 < d < 0.55 and int(a * 26) % 3:
            return BOLT[1]                                     # thin broken echo behind the front
        if d > out or d < inn:
            return CLEAR
        return pick(BOLT, 4.6 - 13 * abs(d - (out + inn) / 2) / 0.3)
    return paint


m.bone("fx_ring", (0, 0.6, 0), "root")
for tag, sign in (("front", -1), ("back", 1)):
    zz = sorted((0, 46 * sign))
    m.pair("fx_ring", f"ring_{tag}", (0, 0.6, zz[0]), (46, 0.6, zz[1]), quarter(sign), glow=True)


def beam(axis):
    def paint(f, p, u, v, w, hh):
        off, zz = (p[axis] - (0 if axis == 0 else 60)), p[2]
        mid = 2.6 * sin(zz * 0.55) * (1 if int(zz / 5) % 2 else -1) * 0.8
        d = abs(off)
        if d < 2.6:
            return BOLT[4]
        if d < 4.2:
            return BOLT[3] if h(int(zz / 3), int(off)) > 0.2 else BOLT[2]
        if abs(d - 5.6 - abs(mid)) < 1:
            return BOLT[2 if d < 7 else 1]
        return CLEAR
    return paint


m.bone("fx_beam", (0, 60, 0), "root")
m.cube("fx_beam", "beam_flat", (-9, 60, -48), (9, 60, 0), beam(0), glow=True)
m.cube("fx_beam", "beam_tall", (0, 51, -48), (0, 69, 0), beam(1), glow=True)


def orb(f, p, u, v, w, hh):
    x, y = u + 0.5 - w / 2, v + 0.5 - hh / 2
    d, a = math.hypot(x, y), math.atan2(y, x)
    if d > 6.9 or (d > 4.6 and sin(a * 3 + d * 1.3) < 0.1):
        return CLEAR
    return pick(BOLT, 5 - d * 0.62)


m.bone("fx_orb", hp(0, -4, -34), "h_head")
m.cube("fx_orb", "orb", *[tuple(a + q for a in hp(0, -4, -34)) for q in (-7, 7)], orb, glow=True)


def strike(seed):
    cache = {}

    def paint(f, p, u, v, w, hh):
        if not cache:
            cache.update(vein_map(w, hh, seed, 4, start=w / 2))
        x = u if f == "north" else w - 1 - u
        c = cache.get((x, v)) or (cache.get((x - 1, v)) == 2 and 2)
        if c:
            return BOLT[4 if c == 2 else 2]
        return BOLT[1] if cache.get((x + 1, v)) == 2 else CLEAR
    return paint


BOLTS = [f"fx_bolt{k}" for k in range(1, 5)]
for k, b in enumerate(BOLTS):
    m.bone(b, (0, 0, 0), "root")
    m.cube(b, b, (-12, 0, 0), (12, 48, 0), strike(f"bolt{k % 2}"), glow=True)


def crescent(f, p, u, v, w, hh):
    """Blade of wind, bow forward (-Z)."""
    x, zz = p[0] / 24, (p[2] + 24) / 24
    back = 0.98 - 0.9 * (1 - x * x) ** 0.5 * 0.55 + 0.12 * abs(((x * 6) % 1) * 2 - 1)
    front = 0.02 + 0.9 * (1 - (1 - x * x) ** 0.5)
    if zz < front or zz > back:
        return CLEAR
    k = (zz - front) / max(0.05, back - front)
    return CLEAR if k > 0.45 and int(p[0]) % 3 == 0 else pick(BOLT, 4.6 - 4.4 * k)


GUSTS = ["fx_gust1", "fx_gust2"]
for k, b in enumerate(GUSTS):
    m.bone(b, (0, 8 + 6 * k, 0), "root")
    m.cube(b, b, (-24, 8 + 6 * k, -24), (24, 8 + 6 * k, 0), crescent, glow=True)

# ------------------------------------------------------------------ motion
m.chain([f"tail_{k}" for k in range(3, 9)], gain=1.1, freq=1.5, push=0.9)
m.chain(["neck_4", "neck_5"], gain=0.35, freq=2.6, push=0.25)
for s in "rl":
    m.chain([f"mane_{s}5"], gain=0.7, freq=2.4)
    m.chain([f"mane_{s}4"], gain=0.7, freq=2.0)
    for name, *_ in FINGERS:
        m.chain([f"wing_{s}_{name}", f"wing_{s}_{name}2"], gain=0.5, freq=2.6, push=0.35)
m.resting = TAILS + ["fork_r", "fork_l", "fork_r2", "fork_l2", "neck_4", "neck_5", "h_head", "jaw"] + [f"wing_{s}{b}" for s in "rl" for b in ("", "2", "_a", "_b", "_c", "_a2", "_b2", "_c2")] + \
    [f"{b}_{s}" for s in "rl" for b in ("forearm", "hand")] + ["horn_r2", "horn_l2", "horn_r3", "horn_l3", "seal_chain", "seal_shackle_chain"]
m.hanging = {"seal_chain": 40, "seal_shackle_chain": 30}

TAILS_FREE = TAILS[1:]


def pulse(length, beats, rate=1.0):
    """Light that runs from the tail to the head: every overlay is above the skin only when the wave passes."""
    out = {}
    order = [n for n in VEINS] + ["vein_r_pec", "vein_l_pec", "vein_r_thigh", "vein_l_thigh"]
    delay = [0, 0.12, 0.34, 0.46, 0.58, 0.4, 0.4, 0.2, 0.2]
    for n, d in zip(order, delay):
        def f(t, d=d):
            x = (beats * t / length - d) % 1
            k = 1 if x < 0.42 else 0
            return (0.12 * (k - 1),) * 3
        out[n + "%"] = f
    return out


def flicker(length):
    out = {}
    for j, n in enumerate(BLAZES):
        horn_ = n.endswith("horn")

        def f(t, j=j, horn_=horn_):
            a = sin(2 * pi * (3 * t / length + j * 0.37)) * 0.5 + sin(2 * pi * (7 * t / length + j * 0.61)) * 0.5
            return (0.05 * a, 0.16 * a, 0.22 * a) if horn_ else (0.01 * a,) * 3
        out[n + "%"] = f
    return out


def alive(length, cycles, power=1.0, phase=1):
    """Breath, wing drift and tail wave shared by most clips. Everything starts and ends at rest."""
    P = length / cycles
    env = lambda t: min(1, t / 0.25, max(0, length - t) / 0.25)  # noqa: E731
    w = both({
        "body@": lambda t: (0, -1.1 * power * (1 - cos(2 * pi * t / P)) / 2, 0),
        "chest": sway((2.2 * power, 0, 0), P), "neck_1": sway((-1.4 * power, 0, 0), P, 0.06),
        "neck_3": sway((2 * power, 2, 0), P, 0.12), "h_head": sway((-2.2 * power, -2, 0), P, 0.2), "jaw": sway((2, 0, 0), P, 0.15),
        "wing_{}": sway((0, 3, 4.5 * power), P, 0.05), "wing_{}2": sway((0, 0, 4 * power), P, 0.15),
        "wing_{}_a": sway((0, 0, 3 * power), P, 0.24), "wing_{}_b": sway((0, 0, 3 * power), P, 0.28), "wing_{}_c": sway((0, 0, 3.4 * power), P, 0.32),
        "arm_{}": sway((4, 0, 2), P, 0.1), "forearm_{}": sway((5, 0, 0), P, 0.18), "hand_{}": sway((6, 0, 0), P, 0.26),
        "ear_{}": sway((0, 5, 0), P, 0.3), "fork_{}": sway((0, 6, 0), P, 0.5)})
    w.update(whip(TAILS_FREE, (1.2, 3.4 * power, 0), P, 0.09, 0.1, 1.12))
    if length != P or cycles != 1:
        w = {k: (lambda t, f=f: tuple(a * env(t) for a in f(t))) for k, f in w.items()}
    w.update(pulse(length, max(1, round(length / 1.6)) if phase == 1 else max(1, round(length / 0.9))))
    if phase == 2:
        w.update(flicker(length))
    return w


def bolts(*strikes):
    """strikes = (time, x, z, yaw, height scale). Each one borrows a bolt bone, flashes three times and is gone."""
    keys = {}
    for j, (t, x, zz, yaw, tall) in enumerate(strikes):
        b = BOLTS[j % 4]
        pos, siz, rot = keys.setdefault(b + "@", [(0, (0, 0, 0))]), keys.setdefault(b + "%", [(0, (0, 0, 0))]), keys.setdefault(b, [(0, (0, 0, 0))])
        pos.append((t, (x, 0, zz), "hold"))
        rot += [(t, (0, yaw, 0), "hold"), (t + 0.15, (0, yaw + 90, 0), "hold"), (t + 0.3, (0, yaw + 45, 0), "hold")]   # seen from every side
        siz += [(t, (1.2, tall, 1.2), "hold"), (t + 0.1, (1.5, tall, 1.5), "lin"), (t + 0.15, (0.8, tall * 0.8, 0.8), "lin"),
                (t + 0.2, (1.3, tall, 1.3), "lin"), (t + 0.35, (0.7, tall, 0.7), "lin"), (t + 0.45, (0, tall, 0), "in"), (t + 0.5, (0, 0, 0), "hold")]
    return keys


def ring(*waves):
    """waves = (start, end, reach in units): shock rings over the ground."""
    size, turn = [(0, (0, 0, 0))], [(0, (0, 0, 0))]
    for a, b, reach in waves:
        k = reach / 43
        size += [(a, (0.15, 1, 0.15), "hold"), (b, (k, 1, k), "out"), (b + 0.05, (0, 0, 0), "hold")]
        turn += [(a, (0, 0, 0), "hold"), (b, (0, 50, 0), "lin")]
    return {"fx_ring%": size, "fx_ring": turn}


NECK_REST = [44, 30, 72, 116, 112, 62, -10]   # world pitch of chest, five neck bones, head


def seq(*poses):
    """Turns pose dictionaries {bone: value} given as (time, ease, pose) into tracks. A missing bone keeps its curve."""
    out, tilt = {}, {"body": 0, "chest": 0}
    for t, e, pose in poses:
        pose = dict(pose)
        tilt.update({k: pose[k][0] for k in tilt if k in pose})
        if "neck" in pose:                       # world pitches, so a leaning chest cannot throw the head about
            goal, yaw = pose.pop("neck"), pose.pop("yaw", 0)
            before = NECK_REST[0] + tilt["body"] + tilt["chest"]
            for i, b in enumerate(NECKS + ["h_head"]):
                pose[b] = (goal[i] - before - (NECK_REST[i + 1] - NECK_REST[i]), yaw * 0.18, 0)
                before = goal[i]
        for b, v in pose.items():
            out.setdefault(b, []).append((t, v, e))
    for b, k in out.items():
        k.sort(key=lambda q: q[0])
        if k[0][0] > 0:
            k.insert(0, (0, (0, 0, 0), "io"))
    return out


# Wing poses, all as offsets from the proud raised rest.
REST = {"wing_{}": (0, 0, 0), "wing_{}2": (0, 0, 0), "wing_{}_a": (0, 0, 0), "wing_{}_b": (0, 0, 0), "wing_{}_c": (0, 0, 0)}
UP = {"wing_{}": (0, -26, 26), "wing_{}2": (0, -12, -4), "wing_{}_a": (0, -8, 6), "wing_{}_b": (0, -6, 10), "wing_{}_c": (0, -4, 14)}
DOWN = {"wing_{}": (0, 38, -52), "wing_{}2": (0, 16, -14), "wing_{}_a": (0, 14, -10), "wing_{}_b": (0, 12, -4), "wing_{}_c": (0, 10, 4)}
FOLD = {"wing_{}": (0, -30, -14), "wing_{}2": (0, -26, 22), "wing_{}_a": (0, 0, -88), "wing_{}_b": (0, 0, -62), "wing_{}_c": (0, 0, -30)}
WIDE = {"wing_{}": (0, 8, -8), "wing_{}2": (0, 4, -22), "wing_{}_a": (0, 0, 0), "wing_{}_b": (0, 0, 4), "wing_{}_c": (0, 0, 8)}
CALM = {"body@": (0, 0, 0), "body": (0, 0, 0), "chest": (0, 0, 0), "neck_1": (0, 0, 0), "neck_2": (0, 0, 0), "neck_3": (0, 0, 0), "neck_4": (0, 0, 0), "neck_5": (0, 0, 0),
        "h_head": (0, 0, 0), "jaw": (0, 0, 0), "arm_{}": (0, 0, 0), "forearm_{}": (0, 0, 0), "hand_{}": (0, 0, 0), "ear_{}": (0, 0, 0), "tail_1": (0, 0, 0), "tail_2": (0, 0, 0), "tail_3": (0, 0, 0)}


def neck(a, b, c, d, e, head, jaw=None, yaw=0):
    """World pitch of every neck bone and of the head; seq() turns them into offsets."""
    return {"neck": (a, b, c, d, e, head), "yaw": yaw, **({"jaw": (jaw, 0, 0)} if jaw is not None else {})}


ZERO = (0, 0, 0)
SHUT = 12                                     # jaw offset that closes the mouth
ROAR = neck(28, 52, 78, 62, 28, 4, -28)
START = {**CALM, **REST}


def act(name, length, poses, cycles, extra=None, feet=None, phase=1, power=0.6):
    """A clip from START back to START, for both forms. phase=2: only the dragon without chains has it."""
    keys = both(seq((0, "io", START), *poses, (length, "io", START)))
    keys.update(extra or {})
    m.clip(name, length, "once", keys, alive(length, cycles, power, phase), feet, phase=phase)


# ---- loops
m.clip("idle", 4.0, "loop", {}, alive(4, 1))
hover = merge(alive(3, 1, 1.7, 2), both({"wing_{}": sway((0, 0, 6), 3, 0.05)}))
sparks = bolts((0.3, 44, 20, 20, 1.2), (1.1, -52, -6, -30, 1.4), (1.9, 30, -46, 70, 1.1), (2.4, -34, 40, 10, 1.3))
m.clip("idle2", 3.0, "loop", {**both({k: [(0, v)] for k, v in {
    "body@": (0, -2.5, -2), "body": (-5, 0, 0), "chest": (-4, 0, 0), "neck_1": (-8, 0, 0), "neck_4": (-8, 0, 0), "neck_5": (-8, 0, 0), "h_head": (18, 0, 0), "jaw": (-6, 0, 0),
    "arm_{}": (12, 0, 22), "forearm_{}": (-26, 0, 0), "hand_{}": (-18, 0, 0), "wing_{}": (0, -6, 10), "wing_{}2": (0, 0, -12), "ear_{}": (0, 16, 0)}.items()}), **sparks},
    hover, phase=2)

WALK, REACH, STAND = 1.5, 21, 0.58


def walk_waves():
    w = both({"body@": lambda t: (0, -2.6 - 1.8 * cos(4 * pi * t / WALK + 0.5), 0), "wing_{}": sway((0, -4, 5), WALK, 0.1, 2), "wing_{}2": sway((0, 0, 4), WALK, 0.2, 2),
              "wing_{}_a": sway((0, 0, 4), WALK, 0.3, 2), "wing_{}_b": sway((0, 0, 4), WALK, 0.34, 2), "wing_{}_c": sway((0, 0, 4), WALK, 0.38, 2)})
    w.update({"body": sway((0, 6, 4), WALK, 0.02), "chest": sway((0, -9, -5), WALK, 0.05), "neck_1": sway((0, -2, 0), WALK, 0.1), "neck_2": sway((3, 2, 0), WALK, 0.1, 2), "neck_4": sway((-3, 2, 0), WALK, 0.2, 2),
              "h_head": sway((2.4, 3, 3), WALK, 0.12, 1), "arm_r": sway((20, 0, 0), WALK, 0.02), "arm_l": sway((-20, 0, 0), WALK, 0.02),
              "forearm_r": sway((12, 0, 0), WALK, 0.12), "forearm_l": sway((-12, 0, 0), WALK, 0.12), "jaw": sway((3, 0, 0), WALK, 0.2, 2)})
    w.update(whip(TAILS, (0.6, 5.5, 0), WALK, 0.1, 0.1, 1.08))
    return {**w, **pulse(WALK, 1)}


STEP = {"right": stride(WALK, REACH, 13, 0, STAND, width=3), "left": stride(WALK, REACH, 13, 0.5, STAND, width=-3)}
LEAN = both({"body": [(0, (-7, 0, 0))], "chest": [(0, (-4, 0, 0))], "neck_1": [(0, (4, 0, 0))], "h_head": [(0, (6, 0, 0))], "jaw": [(0, (6, 0, 0))], **{k: [(0, tuple(a * 0.35 for a in v))] for k, v in FOLD.items()}})
m.clip("walk", WALK, "loop", LEAN, walk_waves(), STEP, springs=0.5)

# ---- arrival: folded under its own wings, then it throws them open, roars and laughs
CURL = {"body@": (0, -17, 6), "body": (-20, 0, 0), "chest": (-34, 0, 0), **neck(-15, -30, -30, -10, 5, 5, SHUT), "arm_{}": (46, 0, -10), "forearm_{}": (30, 0, 0), "tail_1": (12, 0, 0),
        "wing_{}": (0, 52, -44), "wing_{}2": (0, 34, -10), "wing_{}_a": (0, 0, -60), "wing_{}_b": (0, 0, -40), "wing_{}_c": (0, 0, -16)}
LAUGH = {"body@": (0, -2, 3), "body": (6, 0, 0), "chest": (10, 0, 0), **neck(52, 88, 115, 106, 72, 26, -20), "arm_l": (34, 0, 34), "forearm_l": (44, 0, 0), "hand_l": (30, 0, 0), "arm_r": (-10, 0, 40), "forearm_r": (-40, 0, 0), **WIDE}


def ha(t0, count, step=0.2, pose=LAUGH):
    """Head and jaw bounce of a laugh, slowing down a little."""
    out, t = [], t0
    for k in range(count):
        out += [(t, "out", {**neck(56, 92, 118, 108, 76, 32, -30), "chest": (14, 0, 0), "body@": (0, 0, 3)}), (t + step * 0.5, "io", {**neck(50, 86, 112, 102, 66, 18, -8), "chest": (8, 0, 0), "body@": (0, -3, 3)})]
        t += step * (1 + 0.08 * k)
    return out


arrive = both(seq((0, "io", CURL), (1.15, "io", CURL), (1.4, "in", {**CURL, "body@": (0, -20, 8), "chest": (-40, 0, 0)}),
                  (1.62, "snap", {"body@": (0, 3, -2), "body": (4, 0, 0), "chest": (8, 0, 0), **ROAR, "arm_{}": (-30, 0, 44), "forearm_{}": (-46, 0, 0), "tail_1": (-6, 0, 0), **UP}),
                  (2.35, "io", {**ROAR, "chest": (5, 0, 0), "body": (3, 0, 0), **UP, "arm_{}": (-24, 0, 38), "forearm_{}": (-40, 0, 0)}),
                  (2.75, "io", LAUGH), *ha(2.8, 5), (4.0, "io", {**{k: v for k, v in LAUGH.items() if k not in ("jaw", "neck", "yaw", "chest", "body@")}}), (4.6, "io", START)))
arrive.pop("arm_{}", None)
arrive.update({"mover%": [(0, (0, 0, 0)), (0.3, (0, 0, 0), "hold"), (0.36, (1, 1, 1), "lin")], **ring((0.32, 0.8, 90), (1.55, 2.2, 190)),
               **bolts((0.1, 0, 0, 20, 3.4), (0.3, 6, 4, 100, 3.6), (0.75, -40, 20, 40, 2.6), (1.5, 0, -10, 70, 3.8), (1.62, 60, -30, 10, 3), (1.7, -66, -20, 120, 3))})
m.clip("spawn", 4.6, "once", arrive, alive(4.6, 1, 0.4))

# ---- taunt used by the plugin between skills and by the web viewer
act("laugh", 3.0, [(0.5, "io", LAUGH), *ha(0.55, 8, 0.19), (2.4, "io", {k: v for k, v in LAUGH.items() if k not in ("jaw", "neck", "yaw", "chest", "body@")})], 1, power=0.4)

# ---- wing gale: wings swing back and up, one hard beat, the wind leaves as two blades
act("wing_gust", 2.6, [
    (0.75, "io", {**UP, "body@": (0, -5, 7), "body": (12, 0, 0), "chest": (10, 0, 0), **neck(40, 85, 126, 122, 62, -4, SHUT), "arm_{}": (-26, 0, 20), "tail_1": (8, 0, 0)}),
    (0.98, "io", {**{k: tuple(a * 1.12 for a in v) for k, v in UP.items()}, "body@": (0, -6, 9), "chest": (13, 0, 0)}),
    (1.18, "hit", {**DOWN, "body@": (0, 2, -9), "body": (-14, 0, 0), "chest": (-14, 0, 0), **neck(12, 36, 62, 52, 22, -4, -22), "arm_{}": (24, 0, 26), "tail_1": (-10, 0, 0)}),
    (1.55, "out", {**{k: tuple(a * 1.08 for a in v) for k, v in DOWN.items()}, "body@": (0, 0, -9), "chest": (-15, 0, 0), **neck(12, 36, 62, 52, 22, -6, -18)})], 1,
    {"fx_gust1%": show(1.12, 1.75, 0.12, 0.2, (1.4, 1, 1.2), (4.6, 1, 3)), "fx_gust1@": [(0, (0, 14, -20)), (1.12, (0, 14, -20)), (1.75, (0, 14, -190), "out")],
     "fx_gust2%": show(1.24, 1.95, 0.12, 0.2, (1.1, 1, 1), (3.8, 1, 2.6)), "fx_gust2@": [(0, (0, 30, -20)), (1.24, (0, 30, -20)), (1.95, (0, 24, -170), "out")],
     "fx_gust1": [(0, (0, 0, 7))], "fx_gust2": [(0, (0, 0, -8))]})

THRUST = {"body@": (0, -6, -8), "body": (-10, 0, 0), "chest": (-8, 0, 0), **neck(14, 28, 34, 24, 6, -6, -30)}
MOUTH_AT = m.fk({k: v[0][1] for k, v in seq((0, "io", THRUST)).items()})["fx_orb"][1]         # the beam hangs on the root, so it must start where the jaws end up
BEAM_PITCH, BEAM_AT = -7, tuple(MOUTH_AT - (0, 60, 0))

# ---- lightning lance: the neck coils, light gathers in the jaws, a straight beam
shake = [(1.45 + 0.1 * k, "lin", {"jaw": (-30 + 1.5 * (-1) ** k, 0, 0), "chest": (-8 + 0.8 * (-1) ** k, 0, 0)}) for k in range(9)]
act("lightning_breath", 3.2, [
    (0.8, "io", {"body@": (0, -4, 8), "body": (6, 0, 0), "chest": (8, 0, 0), **neck(46, 96, 138, 136, 72, 0, -8), "arm_{}": (-20, 0, 34), "forearm_{}": (-20, 0, 0), **{k: tuple(a * 0.7 for a in v) for k, v in UP.items()}}),
    (1.2, "io", {**neck(48, 100, 144, 142, 76, 2, -14), "body@": (0, -5, 10)}),
    (1.35, "hit", {**THRUST, "arm_{}": (20, 0, 30), **WIDE}),
    *shake, (2.35, "lin", {**neck(14, 28, 34, 24, 6, -6, -28), "body@": (0, -6, -5), "body": (-9, 0, 0), "chest": (-8, 0, 0)})], 1,
    {"fx_orb%": [(0, (0, 0, 0)), (0.35, (0, 0, 0)), (0.8, (0.7, 0.7, 0.7), "io"), (1.25, (1.35, 1.35, 1.35), "in"), (1.35, (2, 2, 2), "lin"), (1.5, (1.1, 1.1, 1.1), "lin"), (2.3, (1.1, 1.1, 1.1)), (2.45, (0, 0, 0), "in")],
     "fx_orb": [(0, (0, 0, 0)), (2.45, (200, 500, 90), "lin")],
     "fx_beam%": [(0, (0, 0, 0)), (1.35, (0.5, 0.5, 0.2), "hold"), (1.45, (1.5, 1.5, 8.4), "lin"), *[(1.55 + 0.1 * k, (1.0 + 0.35 * (k % 2),) * 2 + (8.4,), "lin") for k in range(8)], (2.42, (0, 0, 8.4), "in"), (2.45, (0, 0, 0), "hold")],
     "fx_beam": [(0, (0, 0, 0)), (1.35, (BEAM_PITCH, 0, 0), "hold"), (2.45, (BEAM_PITCH, 0, 200), "lin")], "fx_beam@": [(0, BEAM_AT)]})

# ---- storm rings: right foot high, two stomps, two rings
act("stomp", 2.9, [
    (0.8, "io", {"body@": (-7, 1, 5), "body": (12, 0, -7), "chest": (8, 0, -4), **neck(42, 86, 126, 118, 60, 0, -6), "arm_{}": (-34, 0, 48), "forearm_{}": (-30, 0, 0), **{k: tuple(a * 0.8 for a in v) for k, v in UP.items()}}),
    (1.0, "io", {"body@": (-7, 3, 5)}),
    (1.12, "hit", {"body@": (2, -10, -5), "body": (-14, 0, 5), "chest": (-10, 0, 2), **neck(16, 44, 72, 62, 30, -12, -20), "arm_{}": (24, 0, 16), "forearm_{}": (6, 0, 0), **WIDE}),
    (1.45, "io", {"body@": (5, 0, 2), "body": (6, 0, 6), "chest": (4, 0, 3), "arm_{}": (-20, 0, 36)}),
    (1.72, "hit", {"body@": (-2, -11, -5), "body": (-15, 0, -5), "chest": (-10, 0, -2), "arm_{}": (24, 0, 16), **neck(14, 40, 68, 58, 28, -10, -24)}),
    (2.1, "out", {"body@": (0, -6, -3), "body": (-9, 0, 0), "chest": (-6, 0, 0), "jaw": (-10, 0, 0)})], 1,
    {**ring((1.12, 1.85, 150), (1.9, 2.65, 215)), **bolts((1.12, 24, -20, 20, 2), (1.72, -24, -20, -40, 2.2))},
    {"right": [(0, (0,) * 5), (0.3, (0,) * 5), (0.8, (0, 26, -8, 24, 0)), (1.0, (0, 29, -9, 26, 0)), (1.12, (0, 0, -6, 0, 0), "hit"), (2.2, (0, 0, -6, 0, 0)), (2.5, (0, 5, -3, 0, 0)), (2.75, (0,) * 5)],
     "left": [(0, (0,) * 5), (1.2, (0,) * 5), (1.45, (0, 17, -6, 20, 0)), (1.6, (0, 18, -7, 20, 0)), (1.72, (0, 0, -4, 0, 0), "hit"), (2.9, (0,) * 5)]})

# ---- tail sweep: twist, hop, one full turn with the tail stretched out
act("tail_spin", 2.5, [
    (0.7, "io", {"body@": (0, -9, 0), "body": (-4, -18, 0), "chest": (-4, -22, 0), **neck(26, 62, 100, 92, 46, -8, 6, yaw=-55), **{k: tuple(a * 0.75 for a in v) for k, v in FOLD.items()}, "arm_{}": (-10, 0, 20), "tail_1": (6, -8, 0), "tail_2": (0, -8, 0), "tail_3": (0, -10, 0)}),
    (0.95, "io", {"body@": (0, -11, 0)}),
    (1.15, "out", {"body@": (0, 2, 0), "chest": (-10, 14, 0), "body": (-10, 10, 0), "arm_{}": (0, 0, 56), "tail_1": (-14, 16, 0), "tail_2": (12, 10, 0), "tail_3": (20, 10, 0), **neck(20, 46, 76, 66, 34, -4, -20, yaw=45)}),
    (1.45, "lin", {"tail_1": (-14, 20, 0), "tail_2": (12, 14, 0), "tail_3": (20, 14, 0), "body@": (0, -2, 0)}),
    (1.7, "out", {"body@": (0, -9, 0), "body": (-6, 8, 0), "chest": (-4, 12, 0), "tail_1": (4, 14, 0), "tail_2": (0, 12, 0), "tail_3": (0, 10, 0), "jaw": (-6, 0, 0), **WIDE})], 1,
    {"mover": [(0, (0, 0, 0)), (0.4, (0, 0, 0)), (0.95, (0, -30, 0), "io"), (1.55, (0, 345, 0), "io"), (1.8, (0, 360, 0), "out"), (2.5, (0, 360, 0))],
     "mover@": [(0, (0, 0, 0)), (0.98, (0, 0, 0)), (1.25, (0, 13, 0), "out"), (1.52, (0, 0, 0), "in"), (2.5, (0, 0, 0))],
     "fx_gust1%": show(1.05, 1.62, 0.1, 0.15, (3.2, 1, 3.2), (4.4, 1, 4.4)), "fx_gust1": [(0, (0, 60, 0)), (1.05, (0, 60, 0)), (1.62, (0, 420, 0), "lin")], "fx_gust1@": [(0, ZERO)],
     "fx_gust2%": show(1.12, 1.68, 0.1, 0.15, (2.8, 1, 2.8), (4, 1, 4)), "fx_gust2": [(0, (0, 20, 0)), (1.12, (0, 20, 0)), (1.68, (0, 380, 0), "lin")], "fx_gust2@": [(0, ZERO)]},
    {"right": [(0, (0,) * 5), (1.0, (0,) * 5), (1.25, (0, 2, 6, -26, 0)), (1.52, (0,) * 5)], "left": [(0, (0,) * 5), (1.0, (0,) * 5), (1.25, (0, 2, 10, -26, 0)), (1.52, (0,) * 5)]})

# ---- sky dive: leap, three wing beats, a bow in the air, then straight down
act("dive", 4.0, [
    (0.55, "io", {"body@": (0, -17, 0), "body": (-12, 0, 0), "chest": (-8, 0, 0), **UP, "arm_{}": (-34, 0, 20), **neck(18, 50, 92, 90, 50, 12, SHUT)}),
    (0.8, "hit", {"body@": (0, 0, 0), "body": (20, 0, 0), "chest": (6, 0, 0), **DOWN, "arm_{}": (10, 0, 10), "tail_1": (16, 0, 0), "tail_2": (10, 0, 0)}),
    (1.1, "io", {**UP}), (1.35, "in", {**DOWN, "body": (26, 0, 0)}),
    (1.75, "io", {**UP, "body": (30, 0, 0), "chest": (12, 0, 0), "arm_{}": (-20, 0, 60), "forearm_{}": (-50, 0, 0), **neck(60, 88, 108, 96, 60, 14, -28)}),
    (2.05, "io", {**UP, "body": (24, 0, 0), "tail_1": (10, 0, 0), "tail_2": (6, 0, 0)}),
    (2.25, "in", {**FOLD, "body": (-48, 0, 0), "chest": (-14, 0, 0), "arm_{}": (60, 0, 0), "forearm_{}": (-60, 0, 0), **neck(-24, -30, -34, -34, -30, -34, -20), "tail_1": (-20, 0, 0), "tail_2": (-14, 0, 0)}),
    (2.42, "lin", {**FOLD, "body": (-40, 0, 0), "body@": (0, 0, 0)}),
    (2.55, "out", {**WIDE, "body@": (0, -21, -2), "body": (-24, 0, 0), "chest": (-20, 0, 0), "arm_{}": (50, 0, 24), "forearm_{}": (-40, 0, 0), **neck(18, 46, 74, 66, 34, 4, -24), "tail_1": (10, 0, 0), "tail_2": (-4, 0, 0)}),
    (3.1, "io", {**{k: tuple(a * 0.6 for a in v) for k, v in UP.items()}, "body@": (0, -18, -2), "body": (-18, 0, 0), "chest": (-14, 0, 0), **neck(20, 52, 84, 76, 42, -4, -4)})], 1,
    {"mover@": [(0, (0, 0, 0)), (0.68, (0, 0, 0)), (1.05, (0, 62, 4), "out"), (1.3, (0, 58, 4), "io"), (1.7, (0, 104, 8), "out"), (2.05, (0, 108, 8), "io"), (2.42, (0, 0, 0), "in"), (4.0, (0, 0, 0))],
     **ring((0.72, 1.2, 80), (2.42, 3.2, 200)), **bolts((2.42, 0, -8, 30, 3), (2.48, 46, -40, 80, 2.6), (2.54, -50, -30, -20, 2.6), (2.6, 10, 60, 10, 2.4))},
    {k: [(0, (0,) * 5), (0.68, (0,) * 5), (0.9, (0, -7, 14 + d, -34, 0), "out"), (1.7, (0, -9, 12 + d, -40, 0)), (2.1, (0, -8, 4 + d, -30, 0)), (2.42, (0, 0, 0, 0, 0), "in"), (4.0, (0,) * 5)] for k, d in (("right", 0), ("left", 6))})

# ---- thunder cage (second phase): arms and wings call the sky, bolts walk inwards
CALL = {"body@": (0, 1, 2), "body": (8, 0, 0), "chest": (14, 0, 0), **neck(62, 94, 108, 100, 84, 56, -30), "arm_{}": (60, 0, 62), "forearm_{}": (-34, 0, 0), "hand_{}": (-50, 0, 0), **UP}
cage = []
for wave_, (t0, far) in enumerate(((1.4, 205), (1.95, 140), (2.5, 78))):
    for k in range(4):
        a = pi / 2 * k + wave_ * pi / 4 + 0.3
        cage.append((t0 + 0.02 * k, far * cos(a), far * sin(a), 40 * k, 3.4))
act("lightning_cage", 3.8, [
    (0.9, "io", {"body@": (0, -8, 4), "body": (-4, 0, 0), "chest": (-6, 0, 0), **neck(14, 42, 66, 56, 10, -34, SHUT), "arm_{}": (20, 0, -8), "forearm_{}": (30, 0, 0), **{k: tuple(a * 0.6 for a in v) for k, v in FOLD.items()}}),
    (1.3, "back", CALL), *[(t, e, {"chest": (a, 0, 0), **neck(a + 48, a + 80, 108, 100, 84, b + 22, -30), "body@": (0, c, 2)}) for q in (1.4, 1.95, 2.5) for t, e, a, b, c in ((q, "hit", 6, 24, -3), (q + 0.2, "out", 14, 34, 1))],
    (3.05, "io", {k: v for k, v in CALL.items() if k not in ("chest", "neck", "yaw", "jaw", "body@")})], 1,
    {**bolts(*cage), **ring((2.5, 3.1, 150))}, phase=2)

# ---- the seal breaks
STRAIN = {"body@": (0, -12, 3), "body": (-12, 0, 0), "chest": (-16, 0, 0), **neck(12, 42, 70, 56, 10, -30, SHUT), "arm_{}": (30, 0, 6), "forearm_{}": (26, 0, 0), **{k: tuple(a * 0.8 for a in v) for k, v in FOLD.items()}}
tremble = [(0.9 + 0.1 * k, "lin", {"chest": (-16 - 0.5 * k, 3 * (-1) ** k, 0), "body@": (1.2 * (-1) ** k, -12 - 0.2 * k, 3), "seal_collar": (0, 0, 4 * (-1) ** k)}) for k in range(9)]
burst = both(seq((0, "io", START), (0.8, "io", STRAIN), *tremble,
                 (1.95, "snap", {"body@": (0, 4, 0), "body": (8, 0, 0), "chest": (16, 0, 0), **neck(64, 96, 112, 104, 86, 58, -32), "arm_{}": (-20, 0, 78), "forearm_{}": (-60, 0, 0), "hand_{}": (-20, 0, 0), **UP, "ear_{}": (0, 26, 0)}),
                 (2.8, "io", {"body@": (0, 2, 0), "chest": (12, 0, 0), **neck(62, 94, 110, 102, 82, 52, -28), "arm_{}": (-16, 0, 70), "forearm_{}": (-52, 0, 0), **UP, "ear_{}": (0, 26, 0)}),
                 (3.8, "io", START)))
gone = lambda t: [(0, (1, 1, 1)), (t - 0.05, (1.05, 1.05, 1.05)), (t + 0.05, (1.25, 1.25, 1.25), "out"), (t + 0.3, (0.7, 0.7, 0.7), "lin"), (t + 0.4, (0, 0, 0), "in")]  # noqa: E731
burst.update({"seal_collar%": gone(1.85), "seal_shackle%": gone(1.8), "seal_collar@": [(0, (0, 0, 0)), (1.85, (0, 0, 0)), (2.3, (6, -34, -30), "lin")], "seal_shackle@": [(0, (0, 0, 0)), (1.8, (0, 0, 0)), (2.25, (-30, -24, -14), "lin")],
              "seal_collar": burst["seal_collar"] + [(1.85, (0, 0, 0)), (2.3, (160, 30, 50), "lin")], "seal_shackle": [(0, (0, 0, 0)), (1.8, (0, 0, 0)), (2.25, (90, 60, 120), "lin")],
              **{n + "%": [(0, (0, 0, 0)), (1.8 + 0.07 * j, (0.9, 0.9, 0.9), "hold"), (2.0 + 0.07 * j, (1.15,) * 3 if "vein" in n else (1.06,) * 3, "out"), (2.4 + 0.05 * j, (1, 1, 1))] for j, n in enumerate(BLAZES)},
              **ring((1.88, 2.6, 215)), **bolts((1.0, 40, -24, 20, 1.6), (1.4, -44, 10, 60, 2), (1.86, 0, 0, 30, 4), (1.9, 6, 4, 110, 4), (2.2, 70, -40, 30, 3.2), (2.4, -76, -20, 120, 3.2), (2.6, 30, 70, 60, 3))})
m.clip("break_free", 3.8, "once", burst, alive(3.8, 1, 0.3, 1))

# ---- hurt, death
act("hurt", 0.7, [(0.1, "out", {"body@": (0, -4, 7), "body": (8, 6, 0), "chest": (10, 8, 5), **neck(46, 88, 112, 88, 34, 14, -20, yaw=30), "arm_{}": (-20, 0, 26), "wing_{}": (0, -12, -18), "wing_{}2": (0, 0, 12)}),
                  (0.32, "io", {"body@": (0, -5, 5), "chest": (4, 5, 2), "jaw": (-6, 0, 0)})], 1, power=0)
LIE = {"body@": (0, -31, 2), "body": (-15, 0, 5), "chest": (-28, 0, 4), **neck(-18, -26, -18, -6, 0, 2, 4, yaw=24), "arm_{}": (64, 0, 30), "forearm_{}": (-52, 0, 0), "hand_{}": (40, 0, 0),
       **{f"tail_{k}": (x, 0, 0) for k, x in enumerate((2, 4, 10, 18, 20, 20, 20, 12), 1)},
       "wing_{}": (-52, 14, -36), "wing_{}2": (0, 0, -66), "wing_{}_a": (0, 0, 2), "wing_{}_b": (0, 0, 10), "wing_{}_c": (0, 0, 16)}
fall = both(seq((0, "io", START), (0.25, "out", {"body@": (0, -4, 8), "chest": (14, 6, 0), **neck(48, 90, 118, 100, 46, 22, -26, yaw=34), "arm_{}": (-20, 0, 40), **UP}),
                (1.0, "io", {"body@": (4, -9, 2), "body": (-6, 0, 6), "chest": (-6, -6, 4), **neck(18, 46, 70, 60, 26, -26, -8, yaw=-26), "arm_{}": (20, 0, 10), **{k: tuple(a * 0.5 for a in v) for k, v in FOLD.items()}}),
                (1.45, "io", {"body@": (0, -6, 4), "body": (4, 0, -4), "chest": (10, 4, -4), **neck(58, 92, 112, 104, 84, 56, -34), "arm_{}": (-10, 0, 56), **UP}),
                (1.75, "io", {"chest": (12, 4, -4), "jaw": (-28, 0, 0)}),
                (2.25, "in", LIE), (2.4, "out", {"body@": (0, -28, 2), "chest": (-24, 0, 4), **neck(-14, -16, -8, 0, 6, 8, 0, yaw=24)}), (2.6, "io", LIE), (3.6, "io", LIE)))
fall.update({**ring((2.25, 2.8, 110)), **bolts((1.5, 0, 0, 40, 3.6))})
dying = pulse(3.6, 5)
fall.update({b + "%": [(0, (1, 1, 1)), (1.6, (1, 1, 1)), (1.7, (0.5, 0.5, 0.5), "lin"), (1.8, (1.1, 1.1, 1.1), "lin"), (2.0, (0.9, 0.9, 0.9), "lin"), (2.1, (0.4, 0.4, 0.4), "lin"), (2.25, ZERO, "lin")] for b in BLAZES})
m.clip("death", 3.6, "once", fall, {n: (lambda t, f=f: f(t) if t < 1.6 else (-0.12,) * 3) for n, f in dying.items()}, {
    "right": [(0, (0,) * 5), (1.75, (0,) * 5), (2.25, (6, 0, 4, 0, -14), "in")], "left": [(0, (0,) * 5), (1.75, (0,) * 5), (2.25, (-6, 0, 10, 0, 16), "in")]}, phase=2, springs=0.6)

SIZE = 0.55
CRACK, SPARK = "minecraft:item.trident.thunder", "minecraft:electric_spark"
DATA = {
    "id": "boss_tempest", "name": {"en": "Orzhakar", "vi": "Orzhakar"}, "title": {"en": "The Unchained Storm", "vi": "Cơn Bão Phá Xiềng"},
    "scale": SIZE, "hitbox": [3.0, 4.5], "health": 900, "speed": mc_speed(REACH, WALK * STAND, SIZE), "bar": "#5CC8FF", "phase2_at": 0.5,
    "skills": [
        skill("wing_gust", "Wing Gale", "Cuồng Phong Song Dực", "gale", 7, (0, 9), 1, [hit(1.15, "cone", 5, "slow", "minecraft:gust", "minecraft:entity.ender_dragon.flap", radius=6, angle=80, push=1.4, lift=0.35), hit(1.45, "cone", 4, "none", "minecraft:cloud", "minecraft:entity.breeze.wind_burst", radius=9.5, angle=70, push=1.0, lift=0.25)]),
        skill("lightning_breath", "Lightning Lance", "Thương Sét", "lance", 10, (5, 16), 1, [hit(t, "lane", 5, "none", SPARK, x, length=16, width=2, push=0.3, lift=0.1) for t, x in ((1.45, CRACK), (1.8, "minecraft:entity.lightning_bolt.impact"), (2.15, "minecraft:entity.lightning_bolt.impact"))], charge=("lightning_ball", SPARK)),
        skill("stomp", "Storm Rings", "Vòng Lôi Chấn", "rings", 9, (0, 7), 1, [hit(1.35, "ring", 6, "slow", SPARK, "minecraft:entity.generic.explode", radius=4, width=2.5, push=0.6, lift=0.5), hit(2.15, "ring", 6, "slow", SPARK, "minecraft:entity.generic.explode", radius=6, width=2.5, push=0.6, lift=0.5)]),
        skill("tail_spin", "Tail Cyclone", "Đuôi Lốc Xoáy", "sweep", 6, (0, 5), 1, [hit(1.3, "circle", 8, "none", "minecraft:sweep_attack", "minecraft:entity.player.attack.sweep", radius=4.8, push=1.5, lift=0.3)]),
        skill("dive", "Skyfall Dive", "Thiên Lôi Giáng", "dive", 14, (3, 12), 1, [hit(2.42, "circle", 12, "slow", SPARK, CRACK, radius=5, push=1.0, lift=0.8), hit(2.85, "ring", 5, "none", SPARK, "minecraft:entity.lightning_bolt.impact", radius=6.2, width=2, push=0.5, lift=0.3)]),
        skill("lightning_cage", "Thunder Cage", "Lồng Sấm Sét", "cage", 16, (0, 9), 2, [hit(1.42, "ring", 7, "slow", SPARK, "minecraft:entity.lightning_bolt.impact", radius=7, width=2.2, push=-0.6), hit(1.97, "ring", 7, "slow", SPARK, "minecraft:entity.lightning_bolt.impact", radius=4.8, width=2.2, push=-0.4), hit(2.52, "circle", 10, "none", SPARK, CRACK, radius=3.6, push=1.2, lift=0.6)]),
    ]}

# The tree as it stands in Blockbench. Light runs from the tail to the head through the *_glow bones, one after the other.
# What is marked with ? burns only after he has torn the collar and the shackle off.
TREE = """
hitbox [87 131 124]
dragon = mover
  body
    tail = tail_1
      tail2 = tail_2
        tail2_glow = vein_tail2
        tail3 = tail_3
          tail4 = tail_4
            tail4_glow = vein_tail4
            tail5 = tail_5
              tail6 = tail_6
                tail7 = tail_7
                  tail8 = tail_8
                    tail_fork_left = fork_l
                      tail_fork_left2 = fork_l2
                    tail_fork_right = fork_r
                      tail_fork_right2 = fork_r2
    leg_left = leg_l
      leg_left_glow = vein_l_thigh
      shin_left = shin_l
        foot_left = foot_l
          toes_left = toes_l + toe_l1 + toe_l2 + toe_l3
    leg_right = leg_r
      leg_right_glow = vein_r_thigh
      shin_right = shin_r
        foot_right = foot_r
          toes_right = toes_r + toe_r1 + toe_r2 + toe_r3
    chest
      chest_glow = vein_ribs + ~vein_r_pec + ~vein_l_pec
      chest_sparks = blaze_ribs + ~blaze_r_pec + ~blaze_l_pec ?
      neck = neck_1
        collar = seal_collar
          chain = seal_chain
        neck2 = neck_2
          neck2_glow = vein_neck2
          neck3 = neck_3
            neck4 = neck_4
              neck4_glow = vein_neck4
              neck_sparks = blaze_neck4 ?
              mane_left = mane_l4
              mane_right = mane_r4
              neck5 = neck_5
                mane_left2 = mane_l5
                mane_right2 = mane_r5
                hi_head = h_head
                  jaw
                  lightning_ball = fx_orb
                  ear_left = ear_l
                  ear_right = ear_r
                  horn_left = horn_l1
                    horn_left2 = horn_l2
                      horn_left3 = horn_l3
                        horn_left_fire = blaze_l_horn ?
                  horn_right = horn_r1
                    horn_right2 = horn_r2
                      horn_right3 = horn_r3
                        horn_right_fire = blaze_r_horn ?
                  b_head [30 28] @ 0 123 -46
      wing_left = wing_l
        wing_left2 = wing_l2
          wing_left_finger = wing_l_a
            wing_left_finger_tip = wing_l_a2
            wing_left_bolt = blaze_l_wing_a ?
          wing_left_finger2 = wing_l_b
            wing_left_finger2_tip = wing_l_b2
            wing_left_bolt2 = blaze_l_wing_b ?
          wing_left_finger3 = wing_l_c
            wing_left_finger3_tip = wing_l_c2
      wing_right = wing_r
        wing_right2 = wing_r2
          wing_right_finger = wing_r_a
            wing_right_finger_tip = wing_r_a2
            wing_right_bolt = blaze_r_wing_a ?
          wing_right_finger2 = wing_r_b
            wing_right_finger2_tip = wing_r_b2
            wing_right_bolt2 = blaze_r_wing_b ?
          wing_right_finger3 = wing_r_c
            wing_right_finger3_tip = wing_r_c2
      arm_right = arm_r
        forearm_right = forearm_r
          hand_right = hand_r
            claw_right = claw_r1
            claw_right2 = claw_r2
            claw_right3 = claw_r3
      arm_left = arm_l
        forearm_left = forearm_l
          shackle = seal_shackle
            shackle_chain = seal_shackle_chain
          hand_left = hand_l
            claw_left = claw_l1
            claw_left2 = claw_l2
            claw_left3 = claw_l3
vfx
  shockwave = fx_ring
  breath = fx_beam
  gust = fx_gust1
  gust2 = fx_gust2
  lightning = fx_bolt1
  lightning2 = fx_bolt2
  lightning3 = fx_bolt3
  lightning4 = fx_bolt4
"""

if __name__ == "__main__":
    lengths = arrange(m, TREE, second=("idle2", "lightning_cage", "break_free", "death"), restless=("chain", "shackle_chain", "chest_glow", "tail2_glow", "tail4_glow", "neck2_glow", "neck4_glow", "leg_left_glow", "leg_right_glow"))
    m.save(HERE.parent / "models" / "boss_tempest.bbmodel")
    write_json(HERE.parents[1] / "showcase" / "bosses" / "data" / "boss_tempest.json", finish(
        DATA, lengths, "break_free", "unchained", ("chest_sparks", "neck_sparks", "horn_left_fire", "horn_right_fire", "wing_left_bolt", "wing_left_bolt2", "wing_right_bolt", "wing_right_bolt2"), ("collar", "shackle")))
