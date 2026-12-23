"""Pictures of a cutscene without Minecraft: a film strip with actors, bars and texts, a timeline and the path from above.

Used by cutscene_kit.py preview. With a .schem of the place the strip shows the real blocks (map_render), without one a plain
floor and a grey box for every target of a named move, unless an actor stands there. Models and skins are drawn with their own textures, so size, place and timing can be judged. Light is only a guess.
"""
from __future__ import annotations

import io
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import cutscene_kit as ck
import pixel_font

RATE = ck.RATE
INK, PAPER, FAINT, LINE = "#23202A", "#F3EEE2", "#8C8577", "#D3CBB9"
SHOT_COLORS = ("#C8553D", "#2F7F86", "#B08A2E", "#5B5F97", "#5E8C4A", "#9C4F7C")
# corner of the picture, way to the right, way down; as (x, y, z) picks of low (0) and high (1)
FACES = {"north": ((1, 1, 0), (0, 1, 0), (1, 0, 0)), "south": ((0, 1, 1), (1, 1, 1), (0, 0, 1)), "west": ((0, 1, 0), (0, 1, 1), (0, 0, 0)),
         "east": ((1, 1, 1), (1, 1, 0), (1, 0, 1)), "up": ((0, 1, 0), (1, 1, 0), (0, 1, 1)), "down": ((0, 0, 1), (1, 0, 1), (0, 0, 0))}
FIGURE = [  # name, low, high, place on the skin, place of the second layer, joint
    ("head", (-4, 24, -4), (4, 32, 4), (0, 0), (32, 0), None), ("body", (-4, 12, -2), (4, 24, 2), (16, 16), (16, 32), None),
    ("right_arm", (4, 12, -2), (8, 24, 2), (40, 16), (40, 32), (22, 1)), ("left_arm", (-8, 12, -2), (-4, 24, 2), (32, 48), (48, 48), (22, -1)),
    ("right_leg", (0, 0, -2), (4, 12, 2), (0, 16), (0, 32), (12, -1)), ("left_leg", (-4, 0, -2), (0, 12, 2), (16, 48), (0, 48), (12, 1))]


# ================================================================ the picture through the camera
class View:
    """Eye rays of one frame, the colours so far and how far away they are."""

    def __init__(s, eye, yaw, pitch, size):
        w, h = size
        s.size, s.eye = size, np.array(eye, float)
        sx, sy = np.meshgrid(((np.arange(w) + .5) / w * 2 - 1) * w / h, 1 - (np.arange(h) + .5) / h * 2)
        f = ck.facing(yaw, pitch)
        s.right = np.array([-f[2], 0, f[0]]) / max(1e-6, math.hypot(f[0], f[2]))
        s.up, s.f, s.k = np.cross(s.right, f), f, math.tan(math.radians(35))
        d = f + s.right * (sx * s.k)[..., None] + s.up * (sy * s.k)[..., None]
        s.d = d / np.linalg.norm(d, axis=2)[..., None]
        s.color, s.far = np.zeros((h, w, 3)), np.full((h, w), 1e9)

    def floor(s, y):
        t = (y - s.eye[1]) / np.where(np.abs(s.d[..., 1]) < 1e-6, 1e-6, s.d[..., 1])
        up = np.clip(s.d[..., 1:2], 0, 1)
        s.color[:] = np.array([198, 214, 224]) * (1 - .25 * up)
        hit = (t > 0) & (t < 400)
        p = s.eye + s.d * t[..., None]
        checker = (np.floor(p[..., 0] / 2) + np.floor(p[..., 2] / 2)) % 2
        haze = np.clip(t / 120, 0, 1)[..., None]
        ground = np.array([158, 160, 146]) + checker[..., None] * 11
        s.color[hit] = (ground * (1 - haze) + np.array([198, 214, 224]) * haze)[hit]
        s.far[hit] = t[hit]

    def quad(s, a, u, v, art, shade):
        """A flat picture in space: corner a, edges u (right) and v (down)."""
        n = np.cross(u, v)
        if n @ (a - s.eye) <= 0: return                               # seen from behind
        w, h = s.size
        pts = np.array([a, a + u, a + v, a + u + v]) - s.eye
        z = pts @ s.f
        if z.max() < .05: return
        if z.min() < .05: x0, x1, y0, y1 = 0, w, 0, h
        else:
            px, py = (pts @ s.right / z / s.k * h / w + 1) * w / 2, (1 - pts @ s.up / z / s.k) * h / 2
            x0, x1, y0, y1 = max(0, int(px.min())), min(w, int(px.max()) + 2), max(0, int(py.min())), min(h, int(py.max()) + 2)
        if x0 >= x1 or y0 >= y1: return
        d = s.d[y0:y1, x0:x1]
        down = d @ n
        t = (n @ (a - s.eye)) / np.where(np.abs(down) < 1e-9, 1e-9, down)
        q = s.eye + d * t[..., None] - a
        i, j = q @ u / (u @ u), q @ v / (v @ v)
        ok = (t > .05) & (i >= 0) & (i < 1) & (j >= 0) & (j < 1) & (t < s.far[y0:y1, x0:x1])
        if not ok.any(): return
        px = art[(j[ok] * art.shape[0]).astype(int), (i[ok] * art.shape[1]).astype(int)]
        solid = px[:, 3] > 100
        yy, xx = np.nonzero(ok)
        yy, xx = yy[solid] + y0, xx[solid] + x0
        s.color[yy, xx] = px[solid, :3] * shade
        s.far[yy, xx] = t[ok][solid]

    def box(s, low, high, turn, base, arts, glow=()):
        """turn, base: units to world. arts: face -> picture."""
        c = (np.array(low, float), np.array(high, float))
        at = lambda k: base + turn @ np.array([c[k[i]][i] for i in range(3)])
        for name, art in arts.items():
            a, r, d = (at(k) for k in FACES[name])
            u, v = r - a, d - a
            if u @ u < 1e-9 or v @ v < 1e-9: continue
            n = np.cross(v, u)
            n = n / np.linalg.norm(n)
            s.quad(a, u, v, art, 1.0 if name in glow else float(np.clip(.74 + .24 * n[1] + .1 * n[2] - .04 * n[0], .5, 1)))


def model_axes(yaw):
    """Units of a model that looks north to blocks of a figure that looks along yaw."""
    f = ck.facing(yaw)
    left = np.array([f[2], 0, -f[0]])
    return np.stack([-left, [0, 1, 0], -f], 1) / 16


def draw_figure(view, a, t, folder):
    turn, base, walked = model_axes(a.rot[t, 0]), a.pos[t], 0.0
    skin = a.raw.get("skin")
    art = None
    if skin and str(skin).endswith(".png") and (folder / skin).is_file(): art = np.array(Image.open(folder / skin).convert("RGBA"))
    k = max(0, t - 1)
    speed = float(np.linalg.norm(a.pos[t] - a.pos[k]))
    if speed > 1e-3: walked = math.sin(np.linalg.norm(np.diff(a.pos[:t + 1], axis=0), axis=1).sum() * 1.9) * min(1, speed / .12) * 38
    tones = {"head": (196, 160, 130), "body": (92, 110, 128), "right_arm": (92, 110, 128), "left_arm": (92, 110, 128), "right_leg": (70, 66, 74), "left_leg": (70, 66, 74)}
    for name, low, high, at, over, joint in FIGURE:
        if a.raw.get("slim") and "arm" in name: low, high = (low, (high[0] - 1, *high[1:])) if low[0] > 0 else ((low[0] + 1, *low[1:]), high)
        swing, o = np.eye(3), np.zeros(3)
        if joint:
            swing, o = ck_matrix((walked * joint[1], 0, 0)), np.array([0, joint[0], 0])
        elif name == "head": swing, o = ck_matrix((-a.rot[t, 1], 0, 0)), np.array([0, 24, 0])
        m = turn * .9375
        for grow, (u, v) in ((0, at), (.5, over)):
            w, h, d = (int(q - p) for p, q in zip(low, high))
            if art is None:
                if grow: continue
                flat = np.full((1, 1, 4), 255, np.uint8); flat[..., :3] = tones[name]
                arts = {f: flat for f in FACES}
            else:
                cut = lambda x, y, ww, hh: art[y:y + hh, x:x + ww]
                arts = {"up": cut(u + d, v, w, d), "down": cut(u + d + w, v, w, d), "east": cut(u, v + d, d, h), "north": cut(u + d, v + d, w, h), "west": cut(u + d + w, v + d, d, h), "south": cut(u + 2 * d + w, v + d, w, h)}
            view.box(np.array(low, float) - grow - o, np.array(high, float) + grow - o, m @ swing, base + m @ o, arts)


def ck_matrix(deg):
    from model_kit import matrix
    return matrix(deg)


def draw_model(view, a, t):
    clip_at, clip = [c for c in a.clips if c[0] <= t][-1]
    r = a.rig
    if not hasattr(r, "drawn"): r.drawn, r.pictures = {}, [np.array(Image.open(io.BytesIO(x["png"])).convert("RGBA")) for x in r.textures]
    if clip not in r.drawn: r.drawn[clip] = r.poses(r.clips[clip])
    n = len(next(iter(r.drawn[clip].values()))) - 1
    k = (t - clip_at) % max(1, n) if r.clips[clip]["loop"] else min(n, t - clip_at)
    turn, base = model_axes(a.rot[t, 0]), a.pos[t]
    for bone, rows in r.drawn[clip].items():
        M, _, P = rows[k]
        if np.abs(M).max() < .01: continue
        for c in r.bones[bone].cubes:
            grow = float(c.get("inflate") or 0)
            o = np.array(c.get("origin", (0, 0, 0)), float)
            R = M @ ck_matrix(c.get("rotation", (0, 0, 0)))
            low, high = np.array(c["from"], float) - grow - o, np.array(c["to"], float) + grow - o
            arts, glow = {}, []
            for f, face in (c.get("faces") or {}).items():
                if not face or face.get("texture") is None: continue
                tex, pic = r.textures[face["texture"]], r.pictures[face["texture"]]
                sx, sy = pic.shape[1] / tex["w"], pic.shape[0] / tex["frames"] / tex["h"]
                u1, v1, u2, v2 = face["uv"]
                x0, x1 = sorted((int(round(u1 * sx)), int(round(u2 * sx)))); y0, y1 = sorted((int(round(v1 * sy)), int(round(v2 * sy))))
                art = pic[y0:max(y1, y0 + 1), x0:max(x1, x0 + 1)]
                if not art.size: continue
                if u2 < u1: art = art[:, ::-1]
                if v2 < v1: art = art[::-1]
                arts[f] = np.rot90(art, -int(float(face.get("rotation") or 0) // 90))
                if tex["glow"]: glow.append(f)
            view.box(low, high, turn @ R, base + turn @ (P + M @ (o - r.bones[bone].origin)), arts, glow)


def dummy(wide, high):
    """The side of a grey box, with a line every four blocks, so that its size can be read."""
    art = np.full((max(8, round(high * 4)), max(8, round(wide * 4)), 4), 255, np.uint8)
    art[..., :3] = (201, 194, 180)
    for k in range(0, art.shape[0], 16): art[-1 - k, :, :3] = (170, 162, 147)
    for k in range(0, art.shape[1], 16): art[:, k, :3] = (186, 178, 163)
    art[:2], art[-2:], art[:, :2], art[:, -2:] = ((112, 104, 92, 255),) * 4
    return art


def taken(x, t, mid, wide, high):
    """Whether an actor stands inside a box, so that it would hide him. Somebody small only counts while he is in it; an actor
    of about that size is the target himself, and then no box belongs there in the whole scene."""
    for a in x.actors.values():
        room, d = wide / 2 + a.height * .3, a.pos - mid
        inside = (np.abs(d[:, [0, 2]]) < room).all(1) & (d[:, 1] < high / 2) & (d[:, 1] + a.height > -high / 2)
        inside[:a.start] = inside[a.stop:] = False
        if inside[t] or (a.height * 3 >= high and inside.any()): return True
    return False


def draw_target(view, shot, x, t):
    """A plain box as large as the thing the shot is about; for a dolly the two sides of the street. None where an actor stands."""
    middle, size, kind = shot.goal
    boxes = [(middle, size * .62, size)]
    if kind == "dolly":
        f = (shot.pos[-1] - shot.pos[0]) * [1, 0, 1]
        f /= max(1e-6, np.linalg.norm(f))
        boxes = [(middle + f * k * 9 + np.array([-f[2], 0, f[0]]) * side + [0, 3.5, 0], 6, 7) for k in range(-int(size // 14), int(size // 14) + 1) for side in (-7.5, 7.5)]
    for mid, wide, high in boxes:
        if taken(x, t, mid, wide, high): continue
        half = np.array([wide, high, wide]) / 2
        wall = dummy(wide, high)
        view.box(-half, half, np.eye(3), mid, {f: wall if f not in ("up", "down") else dummy(wide, wide) for f in FACES})


def frame(x, t, size, renderer=None, folder=Path("."), sky=(190, 212, 232), gui=4):
    """One picture of the scene at tick t, as PIL image. gui: the player's GUI scale in a window of 1920x1080."""
    eye, (yaw, pitch) = x.pos[t], x.rot[t]
    view = View(eye, yaw, pitch, size)
    if renderer is not None:
        lift = getattr(renderer.m, "y0", 0)
        ck_eye = eye + 1e-4                                       # a whole number would be moved to the middle of its block
        renderer.depths = []
        view.color = renderer.view(f"eye:{ck_eye[0]:.4f}:{ck_eye[1] - lift:.4f}:{ck_eye[2]:.4f}:{yaw:.3f}:{pitch:.3f}", size, sky).astype(float)
        view.far = np.concatenate(renderer.depths).reshape(size[1], size[0])
    else:
        feet, goals = [a.pos[t][1] for a in x.actors.values()], {(*s.goal[0], s.goal[1], s.goal[2] == "dolly"): s for s in x.shots if s.goal}.values()
        feet = feet or [s.goal[0][1] - (0 if s.goal[2] == "dolly" else s.goal[1] / 2) for s in goals]
        view.floor(min(feet) if feet else min(0 if x.here else 1e9, x.pos[:, 1].min() - 2))
        now = next(s.goal for s in x.shots if s.start <= t < s.start + s.n)
        for s in goals:
            if (s.goal[2] == "dolly") == bool(now and now[2] == "dolly"): draw_target(view, s, x, t)   # houses only in the shot along the street
    for a in x.actors.values():
        if not a.start <= t < a.stop: continue
        if a.kind == "model": draw_model(view, a, t)
        else: draw_figure(view, a, t, folder)
    dark = x.level[t] / ck.FADES
    img = Image.fromarray(np.clip(view.color, 0, 255).astype(np.uint8))
    if dark:
        from PIL import ImageColor
        img = Image.blend(img, Image.new("RGB", size, ImageColor.getrgb(x.color)), dark)
    draw, w, h = ImageDraw.Draw(img), *size
    unit = h / (1080 / gui)                                       # titles and bars grow with the GUI scale of the player
    if x.raw.get("bars", True):
        draw.rectangle((0, 0, w, ck.BAR_HEIGHT * unit), fill="black"); draw.rectangle((0, h - ck.BAR_HEIGHT * unit, w, h), fill="black")
    cap = next((c for c in reversed(x.captions) if c[0] <= t < c[1]), None)
    if cap: write(img, (f"{ck.plain(cap[3])}: " if cap[3] else "") + ck.plain(cap[2]), w / 2, h - 66 * unit, "#FFFFFF")
    for at, n, c in x.titles:
        if at + 5 <= t < at + n - 5:
            for text, big, y, ink in ((c.get("text"), 4, -26, c.get("color")), (c.get("sub"), 2, 17, c.get("sub_color"))):
                if text: write(img, ck.plain(text), w / 2, h * .5 + y * unit, ink if str(ink).startswith("#") else "#FFFFFF", size=big * unit)
    return img


def write(img, text, x, y, ink, cut="text", shadow="#2A2A2A", anchor=.5, size=1.0):
    """size: screen pixels for one pixel of the letters. A title of the game is as large as this, and may well cover a face."""
    p = pixel_font.picture(text, cut, ink, shadow=shadow)
    if size > 1.05: p = p.resize((p.width * 4, p.height * 4), Image.NEAREST).resize((round(p.width * size), round(p.height * size)), Image.BOX)
    img.paste(p, (round(x - p.width * anchor), round(y - p.height / 2)), p)


def deep_renderer(m, tint=None):
    """The map renderer, but it keeps the distance of every pixel, so that actors can stand behind blocks."""
    import map_render

    class Deep(map_render.Renderer):
        depths = []                                               # one piece for every strip of the picture

        def _cast(s, o, d, cut, shadow=False, far=900.0):
            r = super()._cast(o, d, cut, shadow, far)
            if not shadow: s.depths.append(np.where(r[0] >= 0, np.linalg.norm(r[1] - o, axis=1), 1e9))
            return r
    return Deep(m, tint)


# ================================================================ the sheet
def moments(x, count):
    """Ticks that tell the story: every shot at least once, long shots more often."""
    n = [1] * len(x.shots)
    while sum(n) < count: n[max(range(len(n)), key=lambda k: x.shots[k].n / n[k])] += 1
    out = [m.start + int(m.n * (k + .5) / c) for m, c in zip(x.shots, n) for k in range(c)]
    return out


def sheet(x, out, m=None, frames=9, tint=None, size=(416, 234), folder=None, gui=4):
    out = Path(out)
    renderer = None
    if m is not None and not x.here:
        renderer = deep_renderer(m, tint)
    folder = Path(folder or ".")
    ticks = moments(x, max(frames, len(x.shots)))
    cols, gap, top = 3, 10, 34
    rows = -(-len(ticks) // cols)
    wide = cols * size[0] + (cols + 1) * gap
    plan_w, plan_h = min(520, int(wide * .41)), 330
    page = Image.new("RGB", (wide, top + rows * (size[1] + 22) + gap + plan_h + gap), PAPER)
    draw = ImageDraw.Draw(page)
    write(page, f"{x.id}  {x.n / RATE:g} s", gap, 17, INK, "bold", None, 0)
    for k, t in enumerate(ticks):
        px, py = gap + k % cols * (size[0] + gap), top + k // cols * (size[1] + 22)
        page.paste(frame(x, t, size, renderer, folder, gui=gui), (px, py))
        shot = next(i for i, s in enumerate(x.shots) if s.start <= t < s.start + s.n)
        draw.rectangle((px, py + size[1] + 3, px + 7, py + size[1] + 12), fill=SHOT_COLORS[shot % len(SHOT_COLORS)])
        write(page, f"{t / RATE:.1f} s  shot {shot + 1}, {x.shots[shot].name}", px + 13, py + size[1] + 7, INK, "text", None, 0)
    y = top + rows * (size[1] + 22) + gap
    page.paste(plan(x, (plan_w, plan_h), renderer), (gap, y))
    page.paste(timeline(x, (wide - plan_w - 3 * gap, plan_h)), (plan_w + 2 * gap, y))
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix.lower() in (".jpg", ".jpeg"):
        for q in range(88, 40, -8):
            page.save(out, quality=q)
            if out.stat().st_size < 195_000: break
    else: page.save(out)
    return out


def plan(x, size, renderer=None):
    """The flight from above, north is up. Dots are seconds, the thin lines show where the camera looks."""
    w, h = size
    pts = [x.pos[:, [0, 2]], *(a.pos[a.start:a.stop][:, [0, 2]] for a in x.actors.values())]
    sight = x.pos + np.array([ck.facing(*r) for r in x.rot]) * 11
    pts = np.concatenate([*pts, sight[:, [0, 2]]])
    lo, hi = pts.min(0), pts.max(0)
    mid, span = (lo + hi) / 2, max((hi[0] - lo[0]) * h / w, hi[1] - lo[1], 14) * 1.16
    if renderer is not None:
        img = Image.fromarray(renderer.view(f"plan:{renderer.m.h - 1}:{mid[0]:.2f}:{mid[1]:.2f}:{span:.2f}", size, (243, 238, 226)))
        img = Image.blend(img, Image.new("RGB", size, PAPER), .42)
    else:
        img = Image.new("RGB", size, "#EAE4D5")
        d = ImageDraw.Draw(img)
        step = 5 if span < 70 else 20
        for k in range(int((mid[0] - span) // step) * step, int(mid[0] + span) + step, step):
            q = (k - mid[0]) / span * h + w / 2
            d.line((q, 0, q, h), fill=LINE)
        for k in range(int((mid[1] - span) // step) * step, int(mid[1] + span) + step, step):
            q = (k - mid[1]) / span * h + h / 2
            d.line((0, q, w, q), fill=LINE)
    d = ImageDraw.Draw(img)
    at = lambda p: (float((p[0] - mid[0]) / span * h + w / 2), float((p[-1] - mid[1]) / span * h + h / 2))
    for a in x.actors.values():
        way = [at(p) for p in a.pos[a.start:a.stop:4]]
        if len(way) > 1: d.line(way, fill=INK, width=1)
        px, py = way[-1]
        d.rectangle((px - 3, py - 3, px + 3, py + 3), fill=INK)
        write(img, a.name, px + 7, py - 3, INK, "text", None, 0)
    for k, s in enumerate(x.shots):
        c = SHOT_COLORS[k % len(SHOT_COLORS)]
        way = [at(p) for p in s.pos[::2]]
        for i in range(0, s.n, max(10, s.n // 6)):
            d.line((*at(s.pos[i]), *at(s.pos[i] + ck.facing(s.rot[i, 0], s.rot[i, 1]) * span * .075)), fill=c)
        if len(way) > 1: d.line(way, fill=c, width=3)
        for i in range(0, s.n, RATE):
            px, py = at(s.pos[i])
            d.ellipse((px - 2, py - 2, px + 2, py + 2), fill="#FFFFFF", outline=c)
        px, py = at(s.pos[0])
        px, py = min(max(px, 9), w - 9), min(max(py, 9), h - 9)
        d.rectangle((px - 7, py - 7, px + 7, py + 7), fill=c)
        write(img, str(k + 1), px + 1, py - 1, "#FFFFFF", "text", None)
    length = next(v for v in (50, 20, 10, 5, 2) if v / span * h < w * .3)
    d.rectangle((6, h - 32, 20 + max(length / span * h, 142), h - 6), fill=PAPER)
    d.line((12, h - 12, 12 + length / span * h, h - 12), fill=INK, width=2)
    write(img, f"{length} blocks, north is up", 12, h - 23, INK, "text", None, 0)
    d.rectangle((0, 0, w - 1, h - 1), outline=LINE)
    return img


def timeline(x, size):
    w, h = size
    img = Image.new("RGB", size, "#EAE4D5")
    d, left = ImageDraw.Draw(img), 74
    at = lambda t: left + t / x.n * (w - left - 12)
    step = next(v for v in (1, 2, 5, 10, 20, 60, 120) if v * RATE / x.n * (w - left) > 34)
    for s in range(0, int(x.n / RATE) + 1, step):
        d.line((at(s * RATE), 20, at(s * RATE), h - 8), fill=LINE)
        write(img, str(s), at(s * RATE), 11, FAINT, "text", None)
    rows = [("camera", [(s.start, s.start + s.n - 1, SHOT_COLORS[k % len(SHOT_COLORS)], str(k + 1)) for k, s in enumerate(x.shots)])]
    dark = [t for t in range(x.n) if x.level[t] >= 5]
    if dark:
        runs, a = [], dark[0]
        for p, q in zip(dark, [*dark[1:], 10 ** 9]):
            if q > p + 1: runs.append((a, p + 1, INK, "")); a = q
        rows.append(("dark", runs))
    rows.append(("titles", [(t, t + n, "#6B6459", ck.plain(c.get("text") or c.get("sub", ""))) for t, n, c in x.titles]))
    rows.append(("captions", [(a, b, "#6B6459", ck.plain(p)) for a, b, p, _, _ in x.captions]))
    for a in x.actors.values():
        events = [(t, min(a.stop, x.n), "#A79F8E", c) for t, c in a.clips] or [(a.start, min(a.stop, x.n), "#A79F8E", "")]
        rows.append((a.name, [(t, events[k + 1][0] - 1 if k + 1 < len(events) else e, c, n) for k, (t, e, c, n) in enumerate(events)]))
    starts = [s.start for s in x.shots]
    marks = lambda key: [(t, t + 3, "#C8553D", "") for t in (ck.when(c.get("at", 0), starts, "") for c in x.raw.get(key, ()))]
    rows += [(k, marks(k)) for k in ("sounds", "particles", "commands") if x.raw.get(k)]
    rows = [r for r in rows if r[1]]
    high = min(30, (h - 34) / len(rows))
    for k, (name, bars) in enumerate(rows):
        y = 26 + k * high
        write(img, name[:11], 8, y + high / 2 - 2, INK, "text", None, 0)
        for a, b, c, text in bars:
            d.rectangle((at(a), y + 2, max(at(a) + 2, at(b) - 1), y + high - 5), fill=c)
            room = at(b) - at(a) - 8
            while text and pixel_font.width(text) > room: text = text[:-1]
            if len(text) > 1 or text.isdigit(): write(img, text, at(a) + 5, y + high / 2 - 2, "#FFFFFF", "text", None, 0)
    d.rectangle((0, 0, w - 1, h - 1), outline=LINE)
    return img
