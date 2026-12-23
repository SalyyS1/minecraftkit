#!/usr/bin/env python3
"""First-person weapons for vanilla Minecraft 1.21.11: writes a resource pack and a data pack, no mod, no plugin.

    hands_kit.py new weapons.json            settings with five finished weapons; delete what is not wanted
    hands_kit.py look weapons.json OUT       every scene as a picture strip, as the player sees it, without the game
    hands_kit.py pack weapons.json OUT       OUT/hands-resourcepack.zip and OUT/hands-datapack.zip

The smallest weapon is {"id": "pistol", "kind": "gun"}; kinds are gun, bow, melee and lance, everything else has a default.
A weapon is a .bbmodel whose clips are its scenes: idle, draw, inspect, fire, reload, strike1 .. strike3, charge, smash, use.
Bones fp_* (gloves, muzzle flash) are for the holder only, bones gui_* are the short version for the slot.
In the game: restart once, then /function hands:give/all. All settings and how it works: references/weapons-in-hand-and-crates.md
"""
from __future__ import annotations

import argparse
import fnmatch
import io
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mc_versions  # noqa: E402
import names_kit  # noqa: E402
from clip_pack import AXES, RATE, Rig, called, num, ticks_of, zipped  # noqa: E402
from model_kit import euler, matrix  # noqa: E402

HAND = np.array([.56, -.52, -.72])   # where the game puts the origin of a held item, in blocks from the eye
SCALE = .62                          # size of a weapon in first person: one unit of the model is .62/16 block


# ================================================================ one frame of a clip as an item model
def frame(rig, poses, tick, skip=(), only=None, eye=None, place=None):
    """Elements of the whole weapon at one tick, still in model units around the origin.
    eye: camera in model units; faces that look away from it are left out. only: bone ids to take.
    place: (turn, point) moves the weapon so that `point` becomes the origin."""
    out = []
    gone = set()
    for u in rig.order:
        b = rig.bones[u]
        if b.parent in gone or any(fnmatch.fnmatchcase(b.name, p) for p in skip):
            gone.add(u)
            continue
        if only is not None and u not in only: continue
        M, R, P = poses[u][tick]
        size = float(np.linalg.norm(M, axis=0).mean())
        if size < .03: continue
        for c in b.cubes:
            lo, hi = np.array(c["from"], float) - num(c.get("inflate")), np.array(c["to"], float) + num(c.get("inflate"))
            o, own = np.array(c.get("origin", (0, 0, 0)), float), matrix(c.get("rotation", (0, 0, 0)))
            turn, at = R @ own, P + M @ (o - b.origin)
            if place: at, turn = place[0] @ (at - place[1]), place[0] @ turn
            lo, hi = at + (lo - o) * size, at + (hi - o) * size
            faces, glow = {}, False
            for f, face in (c.get("faces") or {}).items():
                if not face or face.get("texture") is None or f not in AXES: continue
                if eye is not None:
                    _, _, deep, side = AXES[f]
                    mid = (lo + hi) / 2
                    mid[deep] = (hi if side > 0 else lo)[deep]
                    look = np.array(eye) - (at + turn @ (mid - at))
                    if turn[:, deep] @ look * side < -.12 * np.linalg.norm(look): continue
                tex = rig.textures[face["texture"]]
                u1, v1, u2, v2 = face["uv"]
                faces[f] = {"uv": [round(x, 3) for x in (u1 * 16 / tex["w"], v1 * 16 / tex["h"], u2 * 16 / tex["w"], v2 * 16 / tex["h"])], "texture": f"#{face['texture']}"}
                glow = glow or tex["glow"]
            if not faces: continue
            e = {"from": lo, "to": hi, "faces": faces}
            ang = euler(turn)
            axes = [n for n in range(3) if abs(ang[n]) > .05]
            if axes: e["rotation"] = {"origin": at, **({"axis": "xyz"[axes[0]], "angle": round(float(ang[axes[0]]), 2)} if len(axes) == 1 else {x: round(float(v), 2) for x, v in zip("xyz", ang)})}
            if glow: e["light_emission"], e["shade"] = 15, False
            out.append(e)
    return out


def reach(elements):
    """Largest distance from the origin along one axis: decides how far a model must shrink to fit its box."""
    return max((float(np.abs(e[k]).max()) for e in elements for k in ("from", "to")), default=1)


def boxed(elements, factor):
    """Elements in the coordinates of a model file: divided by `factor`, the origin in the middle of the block."""
    f = lambda v: [round(float(x) / factor + 8, 3) for x in v]
    return [{**e, "from": f(e["from"]), "to": f(e["to"]), **({"rotation": {**e["rotation"], "origin": f(e["rotation"]["origin"])}} if "rotation" in e else {})} for e in elements]


# ================================================================ looking at it without the game
def quads(model):
    """(corner, edge u, edge v, uv, texture, normal, glow) of every face of a model file, in blocks around its middle."""
    for e in model["elements"]:
        a, b, turn, o = np.array(e["from"], float), np.array(e["to"], float), np.eye(3), np.zeros(3)
        r = e.get("rotation")
        if r:
            o = np.array(r["origin"], float)
            turn = matrix([r["angle"] if r.get("axis") == x else 0 for x in "xyz"] if "axis" in r else [r["x"], r["y"], r["z"]])
        for f, face in e["faces"].items():
            wide, high, deep, side = AXES[f]
            p, q, n = np.zeros(3), np.zeros(3), np.zeros(3)
            right = {"north": -1, "east": -1}.get(f, 1)            # direction in which u grows
            down = {"up": 1}.get(f, -1)                            # direction in which v grows
            corner = a.copy()
            corner[deep] = (b if side > 0 else a)[deep]
            corner[wide], corner[high] = (a if right > 0 else b)[wide], (a if down > 0 else b)[high]
            p[wide], q[high], n[deep] = right * (b - a)[wide], down * (b - a)[high], side
            yield (o + turn @ (corner - o) - 8) / 16, turn @ p / 16, turn @ q / 16, face["uv"], face["texture"][1:], turn @ n, "light_emission" in e


def render(model, textures, size=(480, 270), display=None, view="hand", fov=70, back=(52, 60, 70)):
    """Picture of a model file, as the game shows it in the hand (view="hand") or flat like in a slot (view="gui")."""
    w, h = size
    d = display or {}
    k = np.array(d.get("scale", (1, 1, 1)), float)             # rotation of a display: the matrix is X * Y * Z
    rx, ry, rz = d.get("rotation", (0, 0, 0))
    turn = matrix((rx, 0, 0)) @ matrix((0, ry, 0)) @ matrix((0, 0, rz))
    move = np.array(d.get("translation", (0, 0, 0)), float) / 16 + (HAND if view == "hand" else 0)
    img, depth = np.zeros((h, w, 3)) + back, np.full((h, w), np.inf)
    if view == "hand":
        t = math.tan(math.radians(fov / 2))
        X, Y = np.meshgrid(((np.arange(w) + .5) / w * 2 - 1) * t * w / h, (1 - (np.arange(h) + .5) / h * 2) * t)
        rays = np.stack([X, Y, -np.ones_like(X)], -1)
    lights = [np.array(v) / np.linalg.norm(v) for v in ((.2, 1, -.7), (-.2, 1, .7))] if view == "hand" else [np.array(v) / np.linalg.norm(v) for v in ((-.4, .7, .8), (.6, .5, .6))]
    for c, p, q, uv, tex, n, glow in quads(model):
        c, p, q, n = turn @ (c * k) + move, turn @ (p * k), turn @ (q * k), turn @ n
        pts = np.array([c, c + p, c + q, c + p + q])
        if view == "hand":
            if (pts[:, 2] > -.05).all(): continue
            if (pts[:, 2] > -.05).any(): x0, x1, y0, y1 = 0, w, 0, h
            else:
                sx, sy = (pts[:, 0] / -pts[:, 2] / t / w * h + 1) / 2 * w, (1 - pts[:, 1] / -pts[:, 2] / t) / 2 * h
                x0, x1, y0, y1 = int(max(0, sx.min())), int(min(w, sx.max() + 2)), int(max(0, sy.min())), int(min(h, sy.max() + 2))
        else:
            sx, sy = (pts[:, 0] + .5) * w, (.5 - pts[:, 1]) * h
            x0, x1, y0, y1 = int(max(0, sx.min())), int(min(w, sx.max() + 2)), int(max(0, sy.min())), int(min(h, sy.max() + 2))
        if x0 >= x1 or y0 >= y1: continue
        m = np.cross(p, q)
        if view == "hand":
            r = rays[y0:y1, x0:x1]
            along = r @ m
            with np.errstate(divide="ignore", invalid="ignore"): z = (c @ m) / np.where(np.abs(along) < 1e-9, np.nan, along)
            hit = r * z[..., None]
        else:
            if abs(m[2]) < 1e-9: continue
            X, Y = np.meshgrid((np.arange(x0, x1) + .5) / w - .5, .5 - (np.arange(y0, y1) + .5) / h)
            Z = c[2] - ((X - c[0]) * m[0] + (Y - c[1]) * m[1]) / m[2]
            hit, z = np.stack([X, Y, Z], -1), 5 - Z
        with np.errstate(invalid="ignore"):
            a, b = (hit - c) @ p / (p @ p or 1), (hit - c) @ q / (q @ q or 1)
            ok = (a >= 0) & (a < 1) & (b >= 0) & (b < 1) & (z > .05) & (z < depth[y0:y1, x0:x1])
        if not ok.any(): continue
        t_img = textures[tex]
        H, W = t_img.shape[:2]
        px = np.clip(((uv[0] + (uv[2] - uv[0]) * a[ok]) * W / 16).astype(int), 0, W - 1)
        py = np.clip(((uv[1] + (uv[3] - uv[1]) * b[ok]) * H / 16).astype(int), 0, H - 1)
        col = t_img[py, px].astype(float)
        light = 1 if glow else min(1, .4 + .6 * sum(max(0, float(n @ v)) for v in lights))
        ys, xs = np.nonzero(ok)
        solid = col[:, 3] > 25
        ys, xs = ys[solid] + y0, xs[solid] + x0
        alpha = col[solid, 3:4] / 255
        img[ys, xs] = img[ys, xs] * (1 - alpha) + col[solid, :3] * light * alpha
        depth[ys, xs] = z[ok][solid]
    return Image.fromarray(img.clip(0, 255).astype(np.uint8))


def pictures(rig):
    return {str(k): np.array(Image.open(io.BytesIO(t["png"])).convert("RGBA")) for k, t in enumerate(rig.textures)}


def strip(rig, clip, out, ticks=None, columns=4, size=(480, 270)):
    """Contact sheet of one clip as the player sees it."""
    c = rig.clips[clip]
    poses, n = rig.poses(c), ticks_of(c)
    ticks = ticks or sorted({round(n * k / 11) for k in range(12)})
    tex, shots = pictures(rig), []
    for t in ticks:
        els = frame(rig, poses, min(n, t), eye=-HAND * 16 / SCALE)
        k = max(1, reach(els) / 24)
        im = render({"elements": boxed(els, k)}, tex, size, {"scale": [SCALE * k] * 3})
        d = ImageDraw.Draw(im)
        d.text((5, 3), f"{clip} {t}", fill=(255, 255, 255))
        d.line((size[0] / 2 - 4, size[1] / 2, size[0] / 2 + 4, size[1] / 2), fill=(230, 230, 230)); d.line((size[0] / 2, size[1] / 2 - 4, size[0] / 2, size[1] / 2 + 4), fill=(230, 230, 230))
        shots.append(im)
    rows = math.ceil(len(shots) / columns)
    sheet = Image.new("RGB", (size[0] * columns, size[1] * rows))
    for k, im in enumerate(shots): sheet.paste(im, (k % columns * size[0], k // columns * size[1]))
    sheet.save(out, quality=84)


# ================================================================ settings
KINDS = {
    "gun": {"base": {"magazine": 1, "damage": 13, "range": 48, "rate": 10, "auto": False, "kick": 3.0, "shot": "ray", "spread": 0},
            "sounds": {"draw": [[1, "item.armor.equip_leather", .5, 1.3]], "inspect": [[13, "block.lever.click", .4, 1.6], [17, "block.lever.click", .4, 1.3]],
                       "fire": [[0, "entity.firework_rocket.large_blast", 1.4, .75], [0, "entity.generic.explode", .5, 1.9], [0, "item.flintandsteel.use", .8, .8]],
                       "reload": [[10, "item.bundle.insert", .7, 1.2], [19, "item.spear.hit", .35, 1.7], [24, "item.spear.hit", .4, 1.5], [36, "block.copper_trapdoor.close", .4, 1.8], [38, "block.lever.click", .8, 1.5]],
                       "empty": [[0, "block.lever.click", .6, 1.9]]}},
    "bow": {"base": {"magazine": 6, "damage": 6, "range": 64, "rate": 10, "auto": True, "kick": .8, "shot": "arrow", "speed": 2.8, "spread": 0},
            "sounds": {"draw": [[1, "item.armor.equip_leather", .5, 1.1]], "inspect": [[13, "block.wooden_trapdoor.close", .4, 1.7]],
                       "fire": [[0, "item.crossbow.shoot", .8, 1.2], [2, "block.wooden_trapdoor.open", .3, 1.9], [7, "item.crossbow.loading_end", .5, 1.6]],
                       "reload": [[7, "block.chest.open", .35, 1.9], [19, "item.bundle.insert", .8, .9], [20, "item.crossbow.loading_middle", .7, 1.2], [26, "block.wooden_trapdoor.close", .6, 1.5]],
                       "empty": [[0, "item.crossbow.loading_start", .5, 1.8]]}},
    "melee": {"base": {"damage": 7, "attack_speed": 1.6, "reach": [0, 3], "ready": .9, "window": 14, "charge": None, "leap": 0},
              "sounds": {"draw": [[1, "item.armor.equip_chain", .5, 1.2]], "strike": [[0, "entity.player.attack.sweep", .5, 1.5]], "charge": [[2, "item.armor.equip_leather", .5, .8]],
                         "smash": [[0, "entity.player.attack.sweep", .8, .7], [2, "item.mace.smash_ground", .7, 1.1]]}},
    "lance": {"base": {"damage": 4, "attack_speed": .9, "reach": [2, 5], "ready": 1.0, "speed_damage": 1.1, "delay": 2, "hold_seconds": 8, "min_speed": 6.0, "dismount_speed": 9.0},
              "sounds": {"draw": [[1, "item.armor.equip_chain", .5, .9]], "strike": [[0, "item.spear.attack", .8, .9]]}}}
COMMON = {"id", "kind", "name", "model", "clips", "lore", "sounds", "scale", "give", "recolour", "feed", "hud", "reload_at", "smash", "in_hand", "color"}
AWAY = -1.0                          # frame number of a weapon that nobody holds
NAME = "#E5BC5C"                     # light brass, as on the weapons. Without an own colour the game paints every enchanted item aqua
SMASH = {"at": 2, "distance": 2.6, "radius": 2.7, "damage": 10, "cooldown": 60}
HELP = {"gun": ("Right click: fire. Left click: reload.", "Chuột phải: bắn. Chuột trái: nạp đạn."), "bow": ("Hold right click: fire. Left click: reload.", "Giữ chuột phải: bắn liên tục. Chuột trái: nạp tên."),
        "melee": ("Left click: strike.", "Chuột trái: đánh."), "charge": ("Left click: strike. Hold right click: wind up, let go.", "Chuột trái: đánh. Giữ chuột phải: lấy đà, thả ra để bổ xuống."),
        "lance": ("Ride and hold right click.", "Cưỡi ngựa và giữ chuột phải."), "look": ("Sneak and left click: look at it.", "Ngồi + chuột trái: ngắm vũ khí.")}


class Bad(ValueError):
    """A mistake in the settings, told in plain words."""


NEEDS = {"gun": ["idle", "draw", "fire", "reload"], "bow": ["idle", "draw", "fire", "reload"], "melee": ["idle", "draw", "strike1"], "lance": ["idle", "draw", "strike1", "use"]}
FIRST = {"gun": "hands_pistol", "bow": "hands_crossbow", "melee": "hands_daggers", "lance": "hands_lance"}     # the model to offer first, and the source to copy
SHOP = Path(__file__).resolve().parents[1] / "site/models"


def no_model(name, file, kind):
    """The sentence for a weapon without a model: what is there already, and the two ways on."""
    ready = []
    for f in sorted(SHOP.glob("hands_*.bbmodel"), key=lambda f: (f.stem != FIRST[kind], f.name)):
        clips = Rig(f).clips
        if all(c in clips for c in NEEDS[kind]) and ("use" in clips) == (kind == "lance"): ready.append(f.name)
    use = f"Either take a finished model of this kind ({', '.join(ready)}): write \"model\": \"{ready[0]}\" into this weapon, with \"recolour\" for other colours. Or draw your own: " if ready else "Draw your own: "
    return f"{name}: there is no model {file} yet, not next to the settings and not in site/models. {use}copy site/src/{FIRST[kind]}.py, change the shape and run it; the guide weapons-in-hand-and-crates.md, part \"Making a model\", shows how."


def texts(v, what):
    """One text or a list of texts, each plain or as {"en", "vi"}."""
    out = []
    for x in v if isinstance(v, list) else [v]:
        if isinstance(x, str): x = {"en": x}
        if not isinstance(x, dict) or not isinstance(x.get("en"), str): raise Bad(f"{what} is a text, {{\"en\": ..., \"vi\": ...}}, or a list of these")
        out.append(x)
    return out


def settle(raw, folder):
    """Checks one weapon of the settings file and fills in the defaults of its kind."""
    name = raw.get("id", "?")
    if not re.fullmatch(r"[a-z0-9_]+", str(name)): raise Bad(f"weapon id {name!r}: use a-z, 0-9 and _")
    kind = raw.get("kind")
    if kind not in KINDS: raise Bad(f"{name}: kind must be one of {', '.join(KINDS)}")
    base = KINDS[kind]["base"]
    for k in raw:
        if k not in COMMON and k not in base: raise Bad(f"{name}: unknown setting {k!r}. A {kind} knows {', '.join(sorted(set(base) | COMMON))}")
    w = {**base, "hud": True, "scale": 1.0, **raw}
    file = w.get("model", f"hands_{name}.bbmodel")
    path = next((p for p in (folder / file, SHOP / file) if p.is_file()), None)
    if path is None: raise Bad(no_model(name, file, kind))
    w["rig"] = rig = Rig(path)
    try: called(rig, raw.get("clips", {}), name)
    except ValueError as e: raise Bad(str(e)) from None
    if w.get("recolour"): recolour(rig, w["recolour"])
    need = list(NEEDS[kind])
    if w.get("charge"):
        need += ["charge", "smash"]
        w["smash"] = {**SMASH, **w.get("smash", {})}
    missing = [c for c in need if c not in rig.clips]
    if missing: raise Bad(f"{name}: the model has no clip named {', '.join(missing)} (it has {', '.join(rig.clips) or 'none'}). If it is called otherwise there: \"clips\": {{\"{missing[0]}\": \"its name\"}}")
    if kind in ("gun", "bow"):
        if not 1 <= w["magazine"] <= 12: raise Bad(f"{name}: magazine must be 1 to 12, the row of icons has no more room")
        if w["shot"] not in ("ray", "arrow"): raise Bad(f"{name}: shot is \"ray\" (hits at once) or \"arrow\" (flies)")
        if w["shot"] == "ray" and not 4 <= w["range"] <= 100: raise Bad(f"{name}: range must be 4 to 100 blocks")
        if isinstance(w["spread"], bool) or not isinstance(w["spread"], (int, float)) or not 0 <= w["spread"] <= 20: raise Bad(f"{name}: spread is how far a shot may stray to each side, 0 to 20 degrees")
        if w["rate"] < 2: raise Bad(f"{name}: rate is the time between two shots in ticks, at least 2")
    else:
        lo, hi = w["reach"]
        if not 0 <= lo < hi <= 64: raise Bad(f"{name}: reach is [nearest, farthest] in blocks, 0 to 64")
        if kind == "lance" and w["hold_seconds"] < 5: raise Bad(f"{name}: hold_seconds is at least 5, the game needs the time to show how the arm gets tired")
        if not 0 <= w["ready"] <= 1: raise Bad(f"{name}: ready is 0 to 1, the part of the pause after which the next blow is allowed")
    w["sounds"] = {**KINDS[kind]["sounds"], **raw.get("sounds", {})}
    w["lore"] = texts(raw.get("lore", []), f"{name}: lore")
    w["color"] = raw.get("color", NAME)
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(w["color"])): raise Bad(f"{name}: color is the colour of the name and looks like {NAME}")
    names = w.get("name") or name.replace("_", " ").capitalize()
    w["name"] = names if isinstance(names, dict) else {"en": names}
    return w


def recolour(rig, pairs):
    """[["7f2d28", "2c5a8c"], ...]: every texel whose hue is near the first colour moves to the second one, light and shade stay."""
    import colorsys
    rgb = lambda c: colorsys.rgb_to_hsv(*(int(c.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)))
    pairs = [(rgb(a), rgb(b)) for a, b in pairs]
    for t in rig.textures:
        if t["glow"]: continue
        img = np.array(Image.open(io.BytesIO(t["png"])).convert("RGBA"))
        for c in np.unique(img[img[..., 3] > 0], axis=0):
            hue, sat, val = colorsys.rgb_to_hsv(*(c[:3] / 255))
            for a, b in pairs:
                away = abs((hue - a[0] + .5) % 1 - .5)
                if away < .045 and sat > .3 and abs(sat - a[1]) < .4:
                    new = colorsys.hsv_to_rgb((b[0] + (hue - a[0])) % 1, min(1, sat * b[1] / max(a[1], .05)), min(1, val * (b[2] / max(a[2], .05)) ** .7))
                    img[(img == c).all(-1)] = (*(round(255 * x) for x in new), c[3])
                    break
        buf = io.BytesIO()
        Image.fromarray(img).save(buf, "PNG", optimize=True)
        t["png"] = buf.getvalue()


# ================================================================ poses for the other views
def angles(m):
    """Display rotation of a matrix: the game builds X * Y * Z."""
    y = math.asin(max(-1, min(1, m[0, 2])))
    return [round(math.degrees(v), 2) for v in (math.atan2(-m[1, 2], m[2, 2]), y, math.atan2(-m[0, 1], m[0, 0]))]


def fitted(elements, turn, factor, room=15.0):
    """Scale and shift that make the weapon fill a slot."""
    pts = np.array([[c + p * a + q * b for a in (0, 1) for b in (0, 1)] for c, p, q, *_ in quads({"elements": boxed(elements, 1)})]).reshape(-1, 3) * 16 @ turn.T
    lo, hi = pts.min(0), pts.max(0)
    k = room / max(hi[0] - lo[0], hi[1] - lo[1])
    move = -(lo + hi) / 2 * k
    return {"rotation": angles(turn), "translation": [round(float(v), 2) for v in (move[0], move[1], 0)], "scale": [round(min(4, k * factor), 4)] * 3}


def lowered(ticks, delay):
    """What the game does to a kinetic weapon in the player's own hand after `ticks` of holding, as (turn, shift in blocks from the eye).
    It raises the item within `delay` ticks: 65 degrees back and a quarter turn, made for the flat spear pictures of the game."""
    x = min(1, ticks / delay)
    part = lambda a, b: min(1, max(0, (x - a) / (b - a)))
    k = 1.70158 * 1.525
    back = (2 * x) ** 2 * ((k + 1) * 2 * x - k) / 2 if x < .5 else ((2 * x - 2) ** 2 * ((k + 1) * (2 * x - 2) + k) + 2) / 2
    first, second = matrix((-65 * back, 0, 0)), matrix((0, 90 * part(.5, .55), 0))
    a, b = np.array([0, .1, 0]), np.array([.15, 0, 0])
    shift = HAND + (x * .15 - .05 * part(.8, 1), -.075 * x + .075 * part(.5, .8), .05 * part(0, .5) - .05 * part(.8, 1))
    return first @ second, shift + a + first @ (b - a) - first @ second @ b


def root_bone(rig):
    """The bone that carries the weapon: the first one that is not only for the player's own view."""
    return next(u for u in rig.order if rig.bones[u].parent is None and not rig.bones[u].name.startswith(("fp_", "gui_")))


# ================================================================ scenes of a weapon
class Scenes:
    """All clips of one weapon as numbered frames. Frame 0 is the idle pose; scene s starts at first[s]."""

    def __init__(s, w):
        s.w, rig = w, w["rig"]
        names = {"gun": ["draw", "inspect", "fire", "reload"], "bow": ["draw", "inspect", "fire", "reload"], "melee": ["draw", "inspect"] + sorted(c for c in rig.clips if c.startswith("strike")) + (["charge", "smash"] if w.get("charge") else []), "lance": ["draw", "inspect", "strike1"]}[w["kind"]]
        s.names = [n for n in names if n in rig.clips]
        s.number = {n: k for k, n in enumerate(s.names, 1)}
        s.length = {n: ticks_of(rig.clips[n]) for n in s.names}
        s.step = {n: 2 if n == "inspect" else 1 for n in s.names}
        s.first, at = {}, 1
        for n in s.names: s.first[n] = at; at += s.length[n]
        s.total = at


def resources_of(w, ns):
    """Models, item file and texture of one weapon."""
    rig, sc, files, wid = w["rig"], Scenes(w), {}, w["id"]
    eye = -HAND * 16 / (SCALE * w["scale"])
    tex = {str(k): f"{ns}:item/{wid}_{k}" for k in range(len(rig.textures))}
    for k, t in enumerate(rig.textures): files[f"assets/{ns}/textures/item/{wid}_{k}.png"] = t["png"]
    root, idle = root_bone(rig), rig.poses(rig.clips["idle"])
    native = w["kind"] == "lance"
    seen = {}

    def put(name, elements, display):
        k = max(1.0, math.ceil(reach(elements) / 23.5 * 1000) / 1000)
        used = sorted({f["texture"][1:] for e in elements for f in e["faces"].values()}) or ["0"]
        body = {"textures": {**{u: tex[u] for u in used}, "particle": tex["0"]}, "elements": boxed(elements, k), "display": display(k)}
        if name in ("still", "slot"): body["gui_light"] = "front"      # lit like a block, the side a slot shows lies in the shade
        key = json.dumps(body, sort_keys=True)
        if key not in seen:                                        # a pose that is held needs one model only
            seen[key] = name
            files[f"assets/{ns}/models/item/{wid}/{name}.json"] = body
        return {"type": "minecraft:model", "model": f"{ns}:item/{wid}/{seen[key]}"}

    def first_person(k):
        size = [round(SCALE * w["scale"] * k, 4)] * 3
        # a left-handed player sees the same picture: the game puts his hand 1.12 blocks further left, this brings it back
        return {"firstperson_righthand": {"scale": size}, "firstperson_lefthand": {"translation": [-17.92, 0, 0], "scale": size}}

    # ---- frames in the player's own view
    entries, last = [], None
    def add(at, poses, tick):
        nonlocal last
        els = frame(rig, poses, tick, skip=("gui_*",), eye=None if native else eye)
        node = put(f"f{at}", els, first_person)
        if node != last: entries.append({"threshold": at, "model": node})
        last = node
    add(0, idle, 0)
    for n in sc.names:
        poses = rig.poses(rig.clips[n])
        for t in range(0, sc.length[n], sc.step[n]): add(sc.first[n] + t, poses, t)
    # Below 0 = put away: the first picture of the draw scene. The client changes the slot at once and hears of the scene a moment later;
    # with the resting pose there the weapon popped up, vanished and was drawn after that.
    away = next(e["model"] for e in reversed(entries) if e["threshold"] <= sc.first["draw"])
    own = {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 0, "entries": entries, "fallback": away}
    if w.get("charge"):                                            # the client counts by itself how long the button is held: no delay at all
        at = lambda t: next(e["model"] for e in reversed(entries) if e["threshold"] <= sc.first["charge"] + t)
        wind = {"type": "minecraft:range_dispatch", "property": "minecraft:use_duration", "entries": [{"threshold": t, "model": at(t)} for t in range(sc.length["charge"])], "fallback": at(0)}
        held = {"type": "minecraft:condition", "property": "minecraft:using_item", "on_true": wind, "on_false": own}
        own = {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 1, "entries": [{"threshold": 1, "model": held}], "fallback": own}

    if native:
        # the clip `use` against the game's own movement: each display undoes what the game will do in that tick
        poses, use = rig.poses(rig.clips["use"]), []
        for t in range(max(w["delay"] + 1, ticks_of(rig.clips["use"]))):
            turn, shift = lowered(min(t + .75, w["delay"]), w["delay"])
            def undone(k):
                size = [round(SCALE * w["scale"] * k, 4)] * 3
                move = [round(float(v) * 16, 3) for v in turn.T @ (HAND - shift)]
                return {"firstperson_righthand": {"rotation": angles(turn.T), "translation": move, "scale": size}, "firstperson_lefthand": {"scale": size}}
            use.append({"threshold": t, "model": put(f"u{t}", frame(rig, poses, min(t, len(poses[root]) - 1), skip=("gui_*",)), undone)})
        held = {"type": "minecraft:range_dispatch", "property": "minecraft:use_duration", "entries": use, "fallback": use[0]["model"]}
        own = {"type": "minecraft:condition", "property": "minecraft:using_item", "on_true": held, "on_false": own}

    # ---- the slot, the floor, frames and the hand of other players
    hands = ("fp_*",)
    turn0, at0 = idle[root][0][1], idle[root][0][2]
    calm = frame(rig, idle, 0, skip=hands + ("gui_*",), place=(turn0.T, at0))
    icon = [u for u in rig.order if rig.bones[u].name.startswith("gui_")]
    short = frame(rig, rig.poses({"length": .05, "tracks": {}}), 0, only=set(icon)) if icon else calm
    slot = matrix((0, 0, 45)) @ matrix((24, 0, 0)) @ matrix((0, -90, 0)) if not icon else matrix((0, 0, 45)) @ matrix((-68, 0, 0)) @ matrix((0, -90, 0))
    pitch, shift = {"gun": (74, [0, 1, 0]), "bow": (78, [0, 1, 0]), "melee": (120 if w.get("charge") else 104, [0, 1, 0]), "lance": (86, [0, 1, 0])}[w["kind"]]
    pitch = w.get("in_hand", pitch)
    hand = lambda k: {"rotation": [0, 180, 0] if native else [pitch, 0, 0], "translation": [0, 2, 2] if native else shift, "scale": [round(SCALE * w["scale"] * k, 4)] * 3}
    flat = lambda k: {"gui": fitted(short, slot, k), "fixed": fitted(short, matrix((0, 180, 0)) @ slot, k, 14), "on_shelf": fitted(short, matrix((0, 180, 0)) @ slot, k, 14), "ground": {"rotation": [0, 0, 90], "translation": [0, 3, 0], "scale": [round(.4 * k, 4)] * 3},
                      "head": {"translation": [0, 14, 0], "scale": [round(.6 * k, 4)] * 3}}
    body = lambda k: {**flat(k), "thirdperson_righthand": hand(k), "thirdperson_lefthand": hand(k), "firstperson_righthand": {"rotation": [60, 0, 0], "scale": [round(.4 * k, 4)] * 3}, "firstperson_lefthand": {"rotation": [60, 0, 0], "scale": [round(.4 * k, 4)] * 3}}
    still, slot_model = put("still", calm, body), put("slot", short, flat) if icon else None
    others, last_o = [{"threshold": 0, "model": still}], still
    for n in [] if native else sc.names:                           # blows and shots are shown to everybody, the rest only to the holder
        if not n.startswith(("strike", "smash", "fire")): continue
        poses = rig.poses(rig.clips[n])
        for t in range(sc.length[n] + 1):
            if t == sc.length[n]: node = still
            else:
                R, P = poses[root][t][1], poses[root][t][2]
                node = put(f"o{sc.first[n] + t}", frame(rig, poses, t, skip=hands + ("gui_*",), place=(R @ turn0.T @ R.T, P)), body)
            if node != last_o: others.append({"threshold": sc.first[n] + t, "model": node}); last_o = node
    if others[-1]["model"] != still: others.append({"threshold": sc.total, "model": still})
    outside = {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 0, "entries": others, "fallback": still}
    if native:                                                     # upright at rest; while riding with it the game turns what looks along +Y to the front
        couched = {"rotation": [90, 0, 0], "translation": [0, 2, 2]}
        ahead = put("ahead", calm, lambda k: {**body(k), **{h: {**couched, "scale": hand(k)["scale"]} for h in ("thirdperson_righthand", "thirdperson_lefthand")}})
        outside = {"type": "minecraft:condition", "property": "minecraft:using_item", "on_true": ahead, "on_false": still}
    main = lambda side: {"type": "minecraft:select", "property": "minecraft:main_hand", "cases": [{"when": side, "model": own}], "fallback": still}
    files[f"assets/{ns}/items/{wid}.json"] = {
        "model": {"type": "minecraft:select", "property": "minecraft:display_context", "cases": [
            {"when": "firstperson_righthand", "model": main("right")}, {"when": "firstperson_lefthand", "model": main("left")},
            {"when": ["thirdperson_righthand", "thirdperson_lefthand"], "model": outside}], "fallback": slot_model or still},
        "hand_animation_on_swap": False, "swap_animation_scale": 0.0}
    return files, sc


# ================================================================ small pictures: ammunition and the mark of a hit
KEY = {"o": (34, 24, 30, 255), "a": (111, 126, 139, 255), "b": (217, 228, 224, 255), "r": (127, 45, 40, 255), "s": (201, 109, 74, 255), "x": (74, 66, 74, 255), "y": (52, 45, 52, 255)}
ICONS = {"ball": ["..ooo..", ".oabao.", "oabbaao", "oaaaaao", "oxaaaxo", ".oxxxo.", "..ooo.."],
         "bolt": ["..o..", ".obo.", "obabo", "oaaao", ".oro.", ".oro.", ".oso.", "ororo", "osrso", "oo.oo"]}
MARK = ["x.....x", ".x...x.", ".......", ".......", ".......", ".x...x.", "x.....x"]


def drawn(rows, key=KEY, empty=False, tall=None):
    img = np.zeros((tall or len(rows), len(rows[0]), 4), np.uint8)
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c != ".": img[y, x] = key["o"] if empty and c == "o" else key["y"] if empty else key[c]
    buf = io.BytesIO()
    Image.fromarray(img).save(buf, "PNG", optimize=True)
    return buf.getvalue()


# ================================================================ data pack
def score(ns, name, scale=1.0): return {"type": "minecraft:score", "target": {"type": "minecraft:context", "target": "this"}, "score": f"{ns}.{name}", "scale": scale}


def item_text(w, ns, sc):
    """The components after `minecraft:stick`, as in a give command."""
    kind, lo_hi = w["kind"], w.get("reach")
    t = lambda key, en, **more: {"translate": f"{ns}.{key}", "fallback": en, "italic": False, **more}
    lines = [t(f"lore.{w['id']}.{k}", x["en"], color="#B9C4BE") for k, x in enumerate(w["lore"])] + [t(f"help.{'charge' if w.get('charge') else kind}", HELP["charge" if w.get("charge") else kind][0], color="gray"), t("help.look", HELP["look"][0], color="dark_gray")]
    shooter = kind in ("gun", "bow")
    c = {"item_model": f"{ns}:{w['id']}", "item_name": t(f"item.{w['id']}", w["name"].get("en", w["id"]), color=w["color"]), "lore": lines, "max_stack_size": 1, "rarity": "uncommon",
         "custom_data": {ns: {"id": w["id"]}}, "custom_model_data": {"floats": [AWAY, float(w["magazine"]) if shooter else 1.0]},
         "enchantments": {f"{ns}:click": 1, **({f"{ns}:leap": 1} if w.get("leap") else {})}, "enchantment_glint_override": False,
         "tooltip_display": {"hidden_components": ["minecraft:enchantments", "minecraft:attribute_modifiers", "minecraft:damage", "minecraft:unbreakable"]},
         # every left click runs one stab of the game: exact, checked by the server, and the enchantment calls a function even when nothing was hit
         "piercing_weapon": {"deals_knockback": True, "dismounts": False}}
    quiet = {"consume_seconds": 100000, "animation": "none", "has_consume_particles": False, "sound": "minecraft:intentionally_empty"}
    if shooter:
        c.update({"attack_range": {"max_reach": 0.0, "max_creative_reach": 0.0, "hitbox_margin": 0.0}, "swing_animation": {"type": "none", "duration": 1}, "consumable": quiet,
                  "use_effects": {"can_sprint": True, "speed_multiplier": 1.0, "interact_vibrations": False}, "max_damage": 100, "damage": 0})
    else:
        c.update({"attack_range": {"min_reach": lo_hi[0], "max_reach": lo_hi[1], "min_creative_reach": 0.0, "max_creative_reach": lo_hi[1] + 1, "hitbox_margin": .2}, "minimum_attack_charge": w["ready"], "damage_type": f"{ns}:{w['id']}",
                  "attribute_modifiers": [{"type": "minecraft:attack_damage", "amount": w["damage"] - 1, "id": f"{ns}:damage", "operation": "add_value", "slot": "mainhand"},
                                          {"type": "minecraft:attack_speed", "amount": round(w["attack_speed"] - 4, 3), "id": f"{ns}:speed", "operation": "add_value", "slot": "mainhand"}]})
        if kind == "melee":
            c["swing_animation"] = {"type": "none", "duration": 1}
            if w.get("charge"): c.update({"consumable": quiet, "use_effects": {"can_sprint": False, "speed_multiplier": .6, "interact_vibrations": False}})
        else:
            hold = round(w["hold_seconds"] * 20)
            c.update({"swing_animation": {"type": "none", "duration": 1}, "use_effects": {"can_sprint": True, "speed_multiplier": 1.0, "interact_vibrations": False},
                      "piercing_weapon": {"deals_knockback": True, "dismounts": False, "hit_sound": "minecraft:item.spear.hit"},
                      "kinetic_weapon": {"delay_ticks": w["delay"], "damage_multiplier": w["speed_damage"], "forward_movement": .38, "contact_cooldown_ticks": 10, "sound": "minecraft:item.spear.use", "hit_sound": "minecraft:item.spear.hit",
                                         "damage_conditions": {"max_duration_ticks": hold, "min_relative_speed": w["min_speed"]}, "knockback_conditions": {"max_duration_ticks": hold - 20, "min_speed": w["min_speed"]},
                                         # the client reads its tired look from these three times: 40 ticks apart, else the lance wanders off early
                                         "dismount_conditions": {"max_duration_ticks": hold - 60, "min_speed": w["dismount_speed"]}}})
    c.update(w.get("give", {}))
    return c


def snbt(v):
    if isinstance(v, dict): return "{" + ",".join(f"{json.dumps(k)}:{snbt(x)}" for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple)): return "[" + ",".join(snbt(x) for x in v) + "]"
    if isinstance(v, bool): return "true" if v else "false"
    if isinstance(v, float): return f"{v:.4f}".rstrip("0").rstrip(".") + "f"
    return json.dumps(v, ensure_ascii=False) if isinstance(v, str) else str(v)


def data_of(weapons, scenes, ns, marker=True):
    """All files of the data pack."""
    fn, files = {}, {"pack.mcmeta": {"pack": {"description": f"Weapons of {ns}", **mc_versions.drawn("data")}}}
    held = lambda more="": f"items entity @s weapon.mainhand *[custom_data~{{{ns}:{{{more}}}}}]"
    me, slots = f"@a[tag={ns}.me,limit=1]", [f"hotbar.{k}" for k in range(9)] + ["weapon.offhand"]
    play = lambda e: f"playsound minecraft:{e[1].removeprefix('minecraft:')} player @a ~ ~1 ~ {e[2] if len(e) > 2 else 1} {e[3] if len(e) > 3 else 1}"
    fn["load"] = ["# u last tick of the right button, h held, w weapon, s scene, t tick of the scene, f frame, a ammunition, c blow in a row, l last blow, r ready again, p button went down, m mark shown until"] + \
                 [f"scoreboard objectives add {ns}.{o} dummy" for o in "uhwstfaclrpm"] + [f"scoreboard players set #2 {ns}.t 2", f"scoreboard players set #40 {ns}.t 40"]
    fn["tick"] = [f"execute store result score #now {ns}.t run time query gametime", f"scoreboard players operation #slow {ns}.t = #now {ns}.t", f"scoreboard players operation #slow {ns}.t %= #40 {ns}.t",
                  f"execute as @a if {held()} at @s run function {ns}:held", f"execute as @a[scores={{{ns}.w=1..}}] unless {held()} run function {ns}:away"]
    fn["held"] = ["# As a player with a weapon in the main hand."] + [f"execute if score @s {ns}.w matches {k} if {held(f'id:\"{w['id']}\",out:1b')} run return run function {ns}:{w['id']}/run" for k, w in enumerate(weapons, 1)] + \
                 [f"function {ns}:stow"] + [f"execute if {held(f'id:\"{w['id']}\"')} run return run function {ns}:{w['id']}/draw" for w in weapons]
    fn["away"] = [f"scoreboard players set @s {ns}.w 0", f"scoreboard players set @s {ns}.s 0", f"scoreboard players set @s {ns}.h 0", f"scoreboard players set @s {ns}.c 0", f"function {ns}:stow"]
    fn["stow"] = ["# A weapon that was put away in the middle of a scene is ready to be drawn again."] + [f"execute if items entity @s {x} *[custom_data~{{{ns}:{{out:1b}}}}] run item modify entity @s {x} {ns}:rest" for x in slots]
    tag = lambda v: {"function": "minecraft:set_custom_data", "tag": f"{{{ns}:{{out:{v}b}}}}"}
    floats = lambda values, offset: {"function": "minecraft:set_custom_model_data", "floats": {"values": values, "mode": "replace_section", "offset": offset}}
    files[f"data/{ns}/item_modifier/rest.json"] = [floats([AWAY], 0), tag(0)]
    files[f"data/{ns}/item_modifier/out.json"] = [floats([0.0], 0), tag(1)]
    files[f"data/{ns}/item_modifier/frame.json"] = floats([score(ns, "f")], 0)
    files[f"data/{ns}/item_modifier/ready.json"] = floats([1.0], 1)
    files[f"data/{ns}/item_modifier/tired.json"] = floats([0.0], 1)
    show = f"item modify entity @s weapon.mainhand {ns}:frame"

    # ---- buttons. Right: an item that is "eaten" for a day. Left: the stab calls the enchantment.
    files[f"data/{ns}/advancement/use.json"] = {"criteria": {"use": {"trigger": "minecraft:using_item", "conditions": {"item": {"predicates": {"minecraft:custom_data": f"{{{ns}:{{}}}}"}}}}}, "rewards": {"function": f"{ns}:use"}}
    fn["use"] = ["# Every tick while the right button is held.", f"advancement revoke @s only {ns}:use", f"execute store result score @s {ns}.u run time query gametime",
                 f"execute if score @s {ns}.h matches 1 run return 0", f"scoreboard players set @s {ns}.h 1", f"scoreboard players operation @s {ns}.p = @s {ns}.u"] + \
                [f"execute if score @s {ns}.w matches {k} run return run function {ns}:{w['id']}/press" for k, w in enumerate(weapons, 1)]
    hook = {"description": "", "supported_items": [], "weight": 1, "max_level": 1, "min_cost": {"base": 1, "per_level_above_first": 0}, "max_cost": {"base": 1, "per_level_above_first": 0}, "anvil_cost": 0, "slots": ["mainhand"]}
    files[f"data/{ns}/enchantment/click.json"] = {**hook, "effects": {"minecraft:post_piercing_attack": [{"effect": {"type": "minecraft:run_function", "function": f"{ns}:click"}}]}}
    leap = max((w.get("leap", 0) for w in weapons), default=0)
    if leap:
        files[f"data/{ns}/enchantment/leap.json"] = {**hook, "effects": {"minecraft:post_piercing_attack": [{"requirements": {"condition": "minecraft:entity_scores", "entity": "this", "scores": {f"{ns}.c": 2}},
                                                    "effect": {"type": "minecraft:apply_impulse", "direction": [0.0, 0.0, 1.0], "coordinate_scale": [1.0, 0.0, 1.0], "magnitude": leap}}]}}
    files[f"data/{ns}/predicate/sneaking.json"] = {"condition": "minecraft:entity_properties", "entity": "this", "predicate": {"flags": {"is_sneaking": True}}}
    fn["click"] = ["# Every left click, hit or miss."] + [f"execute if score @s {ns}.w matches {k} run return run function {ns}:{w['id']}/click" for k, w in enumerate(weapons, 1)]

    # ---- feedback for the one who hit
    for name, event in (("hit", "player_hurt_entity"), ("down", "player_killed_entity")):
        cond = {"player": [{"condition": "minecraft:entity_properties", "entity": "this", "predicate": {"equipment": {"mainhand": {"predicates": {"minecraft:custom_data": f"{{{ns}:{{}}}}"}}}}}]}
        files[f"data/{ns}/advancement/{name}.json"] = {"criteria": {"hook": {"trigger": f"minecraft:{event}", "conditions": cond}}, "rewards": {"function": f"{ns}:{name}"}}
    mark = lambda char, colour: [f"title @s times 0 3 3", f'title @s subtitle {{"text":"{char}","font":"{ns}:marks","color":"{colour}","shadow_color":0}}', 'title @s title ""', f"execute store result score @s {ns}.m run time query gametime", f"scoreboard players add @s {ns}.m 8"] if marker else []
    fn["hit"] = [f"advancement revoke @s only {ns}:hit", "playsound minecraft:entity.arrow.hit_player player @s ~ ~ ~ 0.25 1.7"] + mark("a", "white")
    fn["down"] = [f"advancement revoke @s only {ns}:down", "playsound minecraft:block.anvil.land player @s ~ ~ ~ 0.18 1.9"] + mark("b", "#E0523C")
    fn["unmark"] = [f"scoreboard players reset @s {ns}.m", "# The short times of the mark must not stay for the titles of other packs.", "title @s reset"]
    if marker: fn["tick"].append(f"execute as @a[scores={{{ns}.m=1..}}] if score @s {ns}.m <= #now {ns}.t run function {ns}:unmark")

    files[f"data/{ns}/tags/entity_type/ignore.json"] = {"values": [f"minecraft:{e}" for e in ("item", "experience_orb", "item_display", "block_display", "text_display", "marker", "interaction", "area_effect_cloud", "arrow", "spectral_arrow", "item_frame", "glow_item_frame", "painting", "lightning_bolt", "firework_rocket", "falling_block", "leash_knot")]}
    files[f"data/{ns}/tags/block/open.json"] = {"values": ["#minecraft:air", "#minecraft:flowers", "#minecraft:saplings", "#minecraft:wool_carpets", "#minecraft:rails", "#minecraft:signs"] +
                                               [f"minecraft:{b}" for b in ("water", "light", "structure_void", "short_grass", "tall_grass", "fern", "large_fern", "short_dry_grass", "tall_dry_grass", "dead_bush", "bush", "leaf_litter", "vine", "torch", "wall_torch", "redstone_wire", "tripwire", "snow", "sugar_cane", "wheat", "cobweb")]}
    for w, sc in zip(weapons, scenes): weapon_functions(w, sc, ns, fn, files, play, show, me)
    fn["give/all"] = [f"function {ns}:give/{w['id']}" for w in weapons]
    for name, lines in fn.items(): files[f"data/{ns}/function/{name}.mcfunction"] = "\n".join(lines) + "\n"
    files["data/minecraft/tags/function/load.json"] = {"values": [f"{ns}:load"]}
    files["data/minecraft/tags/function/tick.json"] = {"values": [f"{ns}:tick"]}
    bypass = [f"{ns}:{w['id']}" for w in weapons if w["kind"] == "melee" and w["attack_speed"] > 2]
    if bypass: files["data/minecraft/tags/damage_type/bypasses_cooldown.json"] = {"values": bypass}
    attack = [f"{ns}:{w['id']}" for w in weapons if w["kind"] in ("melee", "lance")]
    if attack: files["data/minecraft/tags/damage_type/is_player_attack.json"] = {"values": attack}
    if any(w["kind"] == "gun" for w in weapons): files["data/minecraft/tags/damage_type/is_projectile.json"] = {"values": [f"{ns}:{w['id']}" for w in weapons if w["kind"] == "gun"]}
    return files


def weapon_functions(w, sc, ns, fn, files, play, show, me):
    wid, kind, S, n = w["id"], w["kind"], lambda x: f"@s {ns}.{x}", {k: v for k, v in sc.number.items()}
    fn[f"give/{wid}"] = [f"give @s minecraft:stick[{','.join(f'{k}={snbt(v)}' for k, v in item_text(w, ns, sc).items())}]"]
    files[f"data/{ns}/damage_type/{wid}.json"] = {"message_id": f"{ns}.{wid}", "exhaustion": .1, "scaling": "when_caused_by_living_non_player"}
    events = {name: {} for name in sc.names}
    def on(scene, tick, *lines): events[scene].setdefault(min(tick, sc.length[scene] - 1), []).extend(lines)
    for name in sc.names:
        key = "strike" if name.startswith("strike") and name not in w["sounds"] else name
        for e in w["sounds"].get(key, []): on(name, e[0], play(e))
    fn[f"{wid}/draw"] = [f"scoreboard players set {S('w')} {w['number']}", f"scoreboard players set {S('h')} 0", f"scoreboard players set {S('c')} 0", f"item modify entity @s weapon.mainhand {ns}:out", f"function {ns}:{wid}/go/draw"]
    shooter = kind in ("gun", "bow")

    # ---- a scene: start, one step a tick, end
    for name in sc.names:
        if name == "charge": continue
        L, first, step = sc.length[name], sc.first[name], sc.step[name]
        fn[f"{wid}/go/{name}"] = [f"scoreboard players set {S('s')} {n[name]}", f"scoreboard players set {S('t')} 0", f"scoreboard players set {S('f')} {first}", show]
        lines = [f"execute if score {S('t')} matches {L}.. run return run function {ns}:{wid}/rest"]
        for t, todo in sorted(events[name].items()):
            where = fn[f"{wid}/go/{name}"] if t == 0 else None
            if where is not None: where.extend(todo)
            elif len(todo) == 1: lines.append(f"execute if score {S('t')} matches {t} run {todo[0]}")
            else:
                fn[f"{wid}/at/{name}_{t}"] = todo
                lines.append(f"execute if score {S('t')} matches {t} run function {ns}:{wid}/at/{name}_{t}")
        if step > 1: lines += [f"scoreboard players operation #even {ns}.t = {S('t')}", f"scoreboard players operation #even {ns}.t %= #2 {ns}.t", f"execute if score #even {ns}.t matches 1 run return 0"]
        lines += [f"scoreboard players set {S('f')} {first}", f"scoreboard players operation {S('f')} += {S('t')}", show]
        fn[f"{wid}/step/{name}"] = lines
    fn[f"{wid}/rest"] = ["# Back to the resting frame.", f"scoreboard players set {S('s')} 0", f"scoreboard players set {S('f')} 0", show]
    fn[f"{wid}/run"] = [f"scoreboard players add {S('t')} 1"] + [f"execute if score {S('s')} matches {n[x]} run function {ns}:{wid}/step/{x}" for x in sc.names if x != "charge"]
    look = [f"function {ns}:{wid}/go/inspect"] if "inspect" in n else []
    let_go = f"execute if score {S('h')} matches 1 unless score {S('u')} >= #now {ns}.t"

    if shooter:
        N, full = w["magazine"], f"{ns}:{wid}"
        fn[f"{wid}/count"] = ["# The number of loads lives in the item, so it can be dropped, traded and stored.", f'execute store result score {S("a")} run data get entity @s SelectedItem.components."minecraft:custom_model_data".floats[1]']
        files[f"data/{ns}/item_modifier/{wid}_loads.json"] = [{"function": "minecraft:set_custom_model_data", "floats": {"values": [score(ns, "a")], "mode": "replace_section", "offset": 1}},
                                                             {"function": "minecraft:set_damage", "damage": score(ns, "a", round(.98 / N, 5) if N > 1 else 1.0), "add": False}]
        fn[f"{wid}/write"] = [f"item modify entity @s weapon.mainhand {full}_loads", f"function {ns}:{wid}/hud"]
        fn[f"{wid}/hud"] = [f"execute if score {S('a')} matches {k} run title @s actionbar {json.dumps({'translate': f'{ns}.{wid}.loads.{k}', 'fallback': f'{k} / {N}'})}" for k in range(N + 1)] if w["hud"] else ["# switched off: hud false"]
        busy = [f"execute if score {S('s')} matches {n['reload']} run return 0", f"execute if score {S('s')} matches {n['fire']} if score {S('t')} matches ..{w['rate'] - 1} run return 0", f"execute if score {S('s')} matches {n['draw']} if score {S('t')} matches ..{sc.length['draw'] * 2 // 3} run return 0"]
        fn[f"{wid}/press"] = [f"function {ns}:{wid}/try"]
        fn[f"{wid}/try"] = busy + [f"function {ns}:{wid}/count", f"execute if score {S('a')} matches 1.. run return run function {ns}:{wid}/shoot", *[play(e) for e in w["sounds"].get("empty", [])], f"function {ns}:{wid}/reload"]
        fn[f"{wid}/click"] = [f"execute if score {S('s')} matches {n['reload']} run return 0", f"execute if predicate {ns}:sneaking run return run function {ns}:{wid}/go/inspect" if look else "# no clip named inspect", *busy[1:], f"function {ns}:{wid}/count", f"execute if score {S('a')} matches ..{N - 1} run function {ns}:{wid}/reload"]
        feed = w.get("feed")
        fn[f"{wid}/reload"] = ([f"execute unless entity @s[gamemode=creative] unless items entity @s container.* {feed} run return run title @s actionbar {json.dumps({'translate': f'{ns}.nothing', 'fallback': 'Nothing left to load', 'color': 'gray'})}"] if feed else []) + [f"function {ns}:{wid}/go/reload"]
        load_at = w.get("reload_at", round(sc.length["reload"] * .72))
        fn[f"{wid}/loaded"] = [f"function {ns}:{wid}/count"] + ([f"execute if entity @s[gamemode=creative] run scoreboard players set {S('a')} {N}", f"execute unless entity @s[gamemode=creative] run function {ns}:{wid}/feed"] if feed else [f"scoreboard players set {S('a')} {N}"]) + [f"function {ns}:{wid}/write"]
        if feed: fn[f"{wid}/feed"] = ["# One piece for every empty place, as long as there are any.", f"execute if score {S('a')} matches {N}.. run return 0", f"execute store result score #got {ns}.t run clear @s {feed} 1", f"execute if score #got {ns}.t matches 0 run return 0", f"scoreboard players add {S('a')} 1", f"function {ns}:{wid}/feed"]
        fn[f"{wid}/step/reload"].insert(1, f"execute if score {S('t')} matches {load_at} run function {ns}:{wid}/loaded")
        kick = w["kick"]
        fn[f"{wid}/shoot"] = [f"scoreboard players remove {S('a')} 1", f"function {ns}:{wid}/go/fire", f"function {ns}:{wid}/write", f"tag @s add {ns}.me", f"execute anchored eyes positioned ^ ^ ^ run function {ns}:{wid}/{'stray' if w['spread'] else 'out'}", f"tag @s remove {ns}.me"] + \
                             ([f"# The view jumps up and sinks back by itself.", f"rotate @s ~ ~-{kick}"] if kick else [])
        if kick:
            for t, part in ((2, .3), (3, .25), (4, .2), (5, .1)): fn[f"{wid}/step/fire"].insert(1, f"execute if score {S('t')} matches {t} run rotate @s ~ ~{round(kick * part, 3)}")
        fn[f"{wid}/spent"] = [f"function {ns}:{wid}/count", f"execute if score {S('a')} matches 0 run return run function {ns}:{wid}/reload"]
        # the end of the shot decides: empty means reload at once
        fn[f"{wid}/step/fire"][0] = f"execute if score {S('t')} matches {sc.length['fire']}.. run return run function {ns}:{wid}/fired"
        fn[f"{wid}/fired"] = [f"function {ns}:{wid}/rest", f"function {ns}:{wid}/spent"]
        fn[f"{wid}/run"] += [f"{let_go} run scoreboard players set {S('h')} 0"] + ([f"execute if score {S('h')} matches 1 run function {ns}:{wid}/try"] if w["auto"] else []) + ([f"execute if score #slow {ns}.t matches 0 run function {ns}:{wid}/show"] if w["hud"] else [])
        fn[f"{wid}/show"] = [f"function {ns}:{wid}/count", f"function {ns}:{wid}/hud"]
        if w["spread"]:
            far = round(w["spread"] * 100)
            fn[f"{wid}/stray"] = [f"# A different direction for every shot, up to {w['spread']} degrees to each side.", *(f"execute store result storage {ns}:io {x} float 0.01 run random value -{far}..{far}" for x in ("yaw", "pitch")), f"function {ns}:{wid}/aside with storage {ns}:io"]
            fn[f"{wid}/aside"] = [f"$execute rotated ~$(yaw) ~$(pitch) run function {ns}:{wid}/out"]
        if w["shot"] == "ray":
            steps, half = round(w["range"] * 2), round(w["range"])
            fn[f"{wid}/out"] = [f"scoreboard players set #left {ns}.t {steps}", f"particle minecraft:campfire_cosy_smoke ^-0.28 ^-0.12 ^1.3 0.02 0.02 0.02 0.004 2 normal @a[tag=!{ns}.me]", f"particle minecraft:small_flame ^-0.28 ^-0.12 ^1.2 0.05 0.05 0.05 0.02 4 normal @a[tag=!{ns}.me]",
                                f"function {ns}:{wid}/ray"]
            fn[f"{wid}/ray"] = ["# Half a block a step. Two boxes of one block that overlap in a point: only what stands exactly there is hit.", f"scoreboard players remove #left {ns}.t 1",
                                f"execute positioned ~-0.05 ~-0.05 ~-0.05 as @e[dx=0,type=!#{ns}:ignore,tag=!{ns}.me] unless entity @s[gamemode=spectator] positioned ~-0.9 ~-0.9 ~-0.9 if entity @s[dx=0] positioned ~0.95 ~0.95 ~0.95 run return run function {ns}:{wid}/struck",
                                f"execute unless block ~ ~ ~ #{ns}:open run return run function {ns}:{wid}/wall", f"execute if score #left {ns}.t matches 1.. positioned ^ ^ ^0.5 run function {ns}:{wid}/ray"]
            fn[f"{wid}/struck"] = ["# As the one who is hit. Far away it hurts less.", "particle minecraft:crit ~ ~ ~ 0.1 0.1 0.1 0.25 8", f"execute if score #left {ns}.t matches ..{steps - half} run return run damage @s {round(w['damage'] * .6, 2)} {ns}:{wid} by {me}", f"damage @s {w['damage']} {ns}:{wid} by {me}"]
            fn[f"{wid}/wall"] = ["particle minecraft:smoke ^ ^ ^-0.5 0.03 0.03 0.03 0.02 4", "particle minecraft:crit ^ ^ ^-0.5 0.05 0.05 0.05 0.15 5", "playsound minecraft:item.spear.hit block @a ~ ~ ~ 0.35 1.9"]
        else:
            sp = w["speed"]
            free = f"unless entity @e[dx=0,type=!#{ns}:ignore,tag=!{ns}.me]"
            fn[f"{wid}/out"] = [f"execute positioned 0.0 0.0 0.0 positioned ^ ^ ^{sp} summon minecraft:marker run function {ns}:{wid}/aim", f"data modify storage {ns}:io owner set from entity {me} UUID",
                                "# Up to two blocks ahead of the eye, as far as neither a block nor a body is in the way: right at the eye the bolt would fill the screen.", f"scoreboard players set #free {ns}.t 0",
                                *(f"execute if score #free {ns}.t matches {k - 1} positioned ^ ^ ^{k / 2:g} if block ~ ~ ~ #{ns}:open positioned ~-0.5 ~-0.5 ~-0.5 {free} run scoreboard players set #free {ns}.t {k}" for k in range(1, 5)),
                                *(f"execute if score #free {ns}.t matches {k} positioned ^-0.1 ^-0.12 ^{k / 2 or .1:g} run function {ns}:{wid}/fly with storage {ns}:io" for k in range(5))]
            fn[f"{wid}/aim"] = ["# The place of this marker, counted from 0 0 0, is the flight of the bolt. An arrow counts both angles the other way round.", "rotate @s ~ ~", f"data modify storage {ns}:io motion set from entity @s Pos",
                                f"data modify storage {ns}:io turn set value [0f,0f]", *(f"execute store result storage {ns}:io turn[{k}] float -0.01 run data get entity @s Rotation[{k}] 100" for k in (0, 1)), "kill @s"]
            fn[f"{wid}/fly"] = ["# Flight and direction stand in the summon itself: the players are told about a new entity at once, what is set afterwards comes a picture too late.",
                                f"$summon minecraft:arrow ~ ~ ~ {{Motion:$(motion),Rotation:$(turn),Owner:$(owner),pickup:0b,life:1100s,damage:{round(w['damage'] / sp, 3)}d,Tags:[\"{ns}.bolt\"]}}"]
        return

    if kind == "melee":
        strikes = [x for x in sc.names if x.startswith("strike")]
        fn[f"{wid}/click"] = [f"scoreboard players operation #gap {ns}.t = #now {ns}.t", f"scoreboard players operation #gap {ns}.t -= {S('l')}",
                              *([f"execute if predicate {ns}:sneaking if score {S('s')} matches 0 unless score #gap {ns}.t matches 0..40 run return run function {ns}:{wid}/go/inspect"] if look else []),
                              f"execute if score {S('c')} matches {len(strikes)}.. run scoreboard players set {S('c')} 0", f"scoreboard players add {S('c')} 1", f"scoreboard players operation {S('l')} = #now {ns}.t",
                              *(f"execute if score {S('c')} matches {k} run return run function {ns}:{wid}/go/{x}" for k, x in enumerate(strikes, 1))]
        fn[f"{wid}/run"] += [f"scoreboard players operation #gap {ns}.t = #now {ns}.t", f"scoreboard players operation #gap {ns}.t -= {S('l')}", f"execute if score {S('c')} matches 1.. if score #gap {ns}.t matches {w['window'] + round(20 / w['attack_speed'])}.. run scoreboard players set {S('c')} 0"]
        if w.get("charge"):
            sm, need = w["smash"], int(w["charge"])
            fn[f"{wid}/press"] = [f"execute unless score {S('r')} matches 1.. run scoreboard players set {S('r')} 1", f"execute if score {S('r')} > #now {ns}.t run return 0", f"scoreboard players set {S('s')} 0", f"scoreboard players set {S('f')} 0", show] + [play(e) for e in w["sounds"].get("charge", [])]
            fn[f"{wid}/run"] += [f"{let_go} run function {ns}:{wid}/release", f"execute if score {S('r')} matches 2.. if score {S('r')} <= #now {ns}.t run function {ns}:{wid}/rested",
                                 f"execute if score {S('s')} matches {n['charge']} run function {ns}:{wid}/lower"]
            fn[f"{wid}/rested"] = ["# The pause after the heavy blow is over, also when the weapon was put away meanwhile.", f"scoreboard players set {S('r')} 1", f"item modify entity @s weapon.mainhand {ns}:ready"]
            fn[f"{wid}/draw"].append(f"execute unless score {S('r')} > #now {ns}.t run item modify entity @s weapon.mainhand {ns}:ready")
            fn[f"{wid}/release"] = [f"scoreboard players set {S('h')} 0", f"execute if score {S('r')} > #now {ns}.t run return 0", f"scoreboard players operation #gap {ns}.t = {S('u')}", f"scoreboard players operation #gap {ns}.t -= {S('p')}",
                                    f"execute if score #gap {ns}.t matches {need}.. run return run function {ns}:{wid}/smash", "# Let go too early: the same frames run backwards, four at a time.", f"scoreboard players set {S('s')} {n['charge']}", f"scoreboard players operation {S('t')} = #gap {ns}.t", f"function {ns}:{wid}/lower"]
            fn[f"{wid}/lower"] = [f"scoreboard players remove {S('t')} 4", f"execute if score {S('t')} matches ..0 run return run function {ns}:{wid}/rest", f"scoreboard players set {S('f')} {sc.first['charge']}", f"scoreboard players operation {S('f')} += {S('t')}", show]
            fn[f"{wid}/smash"] = [f"scoreboard players operation {S('r')} = #now {ns}.t", f"scoreboard players add {S('r')} {sm['cooldown']}", f"item modify entity @s weapon.mainhand {ns}:tired", f"function {ns}:{wid}/go/smash"]
            fn[f"{wid}/step/smash"].insert(1, f"execute if score {S('t')} matches {sm['at']} run function {ns}:{wid}/ground")
            fn[f"{wid}/ground"] = [f"tag @s add {ns}.me", f"execute rotated ~ 0 positioned ^ ^ ^{sm['distance']} run function {ns}:{wid}/quake", f"tag @s remove {ns}.me", "rotate @s ~ ~2.4"]
            fn[f"{wid}/quake"] = [f"execute as @e[distance=..{sm['radius']},type=!#{ns}:ignore,tag=!{ns}.me] unless entity @s[gamemode=spectator] run damage @s {sm['damage']} {ns}:{wid} by {me}", "particle minecraft:dust_plume ~ ~0.1 ~ 0.9 0.05 0.9 0.12 26", "particle minecraft:crit ~ ~0.3 ~ 0.8 0.1 0.8 0.3 14"]
            fn[f"{wid}/step/smash"].insert(2, f"execute if score {S('t')} matches 5 run rotate @s ~ ~-1.2")
            fn[f"{wid}/step/smash"].insert(2, f"execute if score {S('t')} matches 7 run rotate @s ~ ~-1.2")
        else: fn[f"{wid}/press"] = ["# The right button does nothing with this weapon."]
        return

    # ---- lance: the game does the riding, the functions only care for the scenes
    fn[f"{wid}/press"] = [f"function {ns}:{wid}/rest"]
    fn[f"{wid}/click"] = [f"execute if predicate {ns}:sneaking if score {S('s')} matches 0 run return run function {ns}:{wid}/go/inspect" if look else "# no clip named inspect", f"function {ns}:{wid}/go/strike1"]
    fn[f"{wid}/run"] += [f"{let_go} run scoreboard players set {S('h')} 0"]


# ================================================================ both packs
def build(settings, folder=Path(".")):
    """Settings (dict) to {"resources": files, "data": files, "report": lines}."""
    ns = settings.get("namespace", "hands")
    if not re.fullmatch(r"[a-z0-9_]+", ns): raise Bad("the namespace may hold a-z, 0-9 and _")
    for k in settings:
        if k not in ("namespace", "weapons", "marker"): raise Bad(f"unknown setting {k!r} at the top; allowed are namespace, weapons, marker")
    if not settings.get("weapons"): raise Bad("the settings need a list called weapons")
    weapons = [settle(w, Path(folder)) for w in settings["weapons"]]
    if len({w["id"] for w in weapons}) < len(weapons): raise Bad("two weapons have the same id")
    for k, w in enumerate(weapons, 1): w["number"] = k
    res = {"pack.mcmeta": {"pack": {"description": f"Weapons of {ns}", **mc_versions.drawn("resource")}}}
    scenes, report = [], []
    en, vi = ({f"{ns}.help.{k}": v[i] for k, v in HELP.items()} for i in (0, 1))
    en[f"{ns}.nothing"], vi[f"{ns}.nothing"] = "Nothing left to load", "Hết đạn trong túi đồ"
    providers, code = [], 0xF8A0
    for w in weapons:
        files, sc = resources_of(w, ns)
        res.update(files); scenes.append(sc)
        wid = w["id"]
        en[f"{ns}.item.{wid}"], vi[f"{ns}.item.{wid}"] = w["name"].get("en", wid), w["name"].get("vi", w["name"].get("en", wid))
        for k, x in enumerate(w["lore"]): en[f"{ns}.lore.{wid}.{k}"], vi[f"{ns}.lore.{wid}.{k}"] = x["en"], x.get("vi", x["en"])
        for d, text, more in ((en, "%1$s was struck down by %2$s", ""), (vi, "%1$s bị %2$s hạ gục", "")):
            d[f"death.attack.{ns}.{wid}"] = d[f"death.attack.{ns}.{wid}.player"] = text
            d[f"death.attack.{ns}.{wid}.item"] = text + (" using %3$s" if d is en else " bằng %3$s")
        models = [v for k, v in files.items() if f"/models/item/{wid}/" in k]
        report.append(f"{wid} ({w['kind']}): {len(models)} models, {sum(len(m['elements']) for m in models)} cubes, scenes " + ", ".join(f"{n} {sc.length[n] / RATE:g} s" for n in sc.names))
        if w["kind"] in ("gun", "bow"):
            icon, chars = ICONS["ball" if w["shot"] == "ray" else "bolt"], []
            for k, empty in enumerate((False, True)):
                name = f"{wid}_load{k}"
                res[f"assets/{ns}/textures/font/{name}.png"] = drawn(icon, empty=empty, tall=10)
                chars.append(chr(code)); code += 1
                providers.append({"type": "bitmap", "file": f"{ns}:font/{name}.png", "ascent": 8, "height": 10, "chars": [chars[-1]]})
            for k in range(w["magazine"] + 1):
                en[f"{ns}.{wid}.loads.{k}"] = vi[f"{ns}.{wid}.loads.{k}"] = " ".join([chars[0]] * k + [chars[1]] * (w["magazine"] - k))
    res[f"assets/{ns}/lang/en_us.json"], res[f"assets/{ns}/lang/vi_vn.json"] = en, vi
    if providers: res["assets/minecraft/font/default.json"] = {"providers": providers}
    if settings.get("marker", True):                               # drawn into the first rows: a glyph may not rise above its own picture
        res[f"assets/{ns}/textures/font/mark.png"] = drawn(MARK, {"x": (255, 255, 255, 255)}, tall=16)
        res[f"assets/{ns}/font/marks.json"] = {"providers": [{"type": "bitmap", "file": f"{ns}:font/mark.png", "ascent": 16, "height": 16, "chars": ["a"]}, {"type": "bitmap", "file": f"{ns}:font/mark.png", "ascent": 16, "height": 16, "chars": ["b"]}]}
    return {"resources": res, "data": data_of(weapons, scenes, ns, settings.get("marker", True)), "report": report, "weapons": weapons}


EXAMPLE = {"namespace": "hands", "weapons": [
    {"id": "pistol", "kind": "gun", "name": {"en": "River Guard Pistol", "vi": "Súng Kíp Tuần Sông"}, "damage": 13, "range": 48},
    {"id": "crossbow", "kind": "bow", "name": {"en": "River Guard Crossbow", "vi": "Nỏ Liên Châu Tuần Sông"}, "magazine": 6, "damage": 6},
    {"id": "lance", "kind": "lance", "name": {"en": "River Guard Lance", "vi": "Thương Kỵ Tuần Sông"}},
    {"id": "halberd", "kind": "melee", "name": {"en": "River Guard Halberd", "vi": "Kích Dài Tuần Sông"}, "damage": 9, "attack_speed": 1.1, "reach": [1.2, 4.6], "charge": 14, "smash": {"damage": 11}},
    {"id": "daggers", "kind": "melee", "name": {"en": "River Guard Twin Daggers", "vi": "Song Đao Tuần Sông"}, "damage": 4, "attack_speed": 3.4, "reach": [0, 2.6], "ready": .85, "leap": .55}]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new", help="write a settings file with the five finished weapons"); p.add_argument("out", type=Path)
    p = sub.add_parser("pack", help="settings to resource pack and data pack"); p.add_argument("settings", type=Path); p.add_argument("out", type=Path)
    p.add_argument("--names", choices=("auto", "plain", "keep"), default="auto", help="inner names of the pack: auto keeps those of a pack that is there already, plain writes the new ones, keep the old ones")
    p = sub.add_parser("look", help="contact sheets of all scenes as the player sees them"); p.add_argument("settings", type=Path); p.add_argument("out", type=Path); p.add_argument("--weapon")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "new":
            if a.out.exists(): raise Bad(f"{a.out} exists already")
            a.out.write_text(json.dumps(EXAMPLE, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            return print(a.out)
        settings = json.loads(a.settings.read_text(encoding="utf-8"))
        a.out.mkdir(parents=True, exist_ok=True)
        if a.cmd == "look":
            for raw in settings["weapons"]:
                if a.weapon and raw["id"] != a.weapon: continue
                w = settle(raw, a.settings.parent)
                for clip in w["rig"].clips:
                    strip(w["rig"], clip, a.out / f"{w['id']}_{clip}.jpg", size=(360, 202))
                    print(a.out / f"{w['id']}_{clip}.jpg")
            return None
        packs = build(settings, a.settings.parent)
    except json.JSONDecodeError as e: raise SystemExit(f"hands_kit: {a.settings} is not valid JSON, line {e.lineno}: {e.msg}")
    except (ValueError, OSError, KeyError) as e: raise SystemExit(f"hands_kit: {e}")
    print("\n".join(packs["report"]))
    ns = settings.get("namespace", "hands")
    data, resources = names_kit.export("hands", ns, packs["data"], packs["resources"], a.out / f"{ns}-datapack.zip", a.names)
    for word, files in (("resourcepack", resources), ("datapack", data)):
        target = a.out / f"{ns}-{word}.zip"
        target.write_bytes(zipped(files))
        print(target, f"{target.stat().st_size // 1024} KB")
    print(f"Restart the server once (new enchantments and damage types are read at the start only), then /function {ns}:give/all")


if __name__ == "__main__":
    main()
