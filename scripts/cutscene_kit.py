#!/usr/bin/env python3
"""Cutscenes for vanilla Minecraft 1.21.11: one JSON file becomes a data pack and a small resource pack. No mod, no plugin.

    cutscene_kit.py moves scene.json --target X Y Z --size N [--moves reveal,orbit,approach] [--map FILE.schem]
                                                    propose camera moves for a place and write a scene that works at once
    cutscene_kit.py check scene.json [--map ...]    read it, list the shots, name what will look wrong
    cutscene_kit.py preview out.jpg scene.json [--map ...] [--scene ID]    film strip and the path seen from above
    cutscene_kit.py pack OUT scene.json             OUT/NAMESPACE-datapack.zip and OUT/NAMESPACE-resourcepack.zip

--map-at X Y Z: where the lowest north-west corner of the .schem lies in the world. Files written by this kit know it.

In the game: /function NS:play/ID for yourself, near/ID for everybody around, all/ID for the whole server, NS:stop to leave,
NS:check/ID to learn where the camera would fly through blocks, NS:uninstall before the pack is deleted.
The JSON format and the pitfalls are in references/cutscenes.md.

How it plays: the viewers become spectators of one invisible item display. It is teleported every tick with
teleport_duration 3, so the client draws every frame between and swallows late packets. Python: build(spec, folder) -> Packs.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import re
import struct
import sys
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mc_versions  # noqa: E402
import names_kit  # noqa: E402

RATE = 20                     # ticks per second
GLIDE = 3                     # teleport_duration of the camera
SETTLE = 20                   # ticks of black after a jump, so that the client has the chunks
FAR = 80                      # a cut longer than this needs new chunks: the kit goes through black
FADES, BARS = 10, 6           # steps of the fade and of the sliding bars
BAR_HEIGHT = 28               # GUI pixels: 8 to 12 percent of the screen, depending on the GUI scale of the player
EYES = 1.62
CLEAR = 3                     # blocks around the camera path in which no double of a viewer is left
LANGUAGES = {"en": "en_us", "vi": "vi_vn", "de": "de_de", "fr": "fr_fr", "es": "es_es", "pt": "pt_br", "ru": "ru_ru", "zh": "zh_cn", "ja": "ja_jp", "ko": "ko_kr"}
SKIP_TEXT = {"en": "%s to skip", "vi": "%s để bỏ qua"}
WAIT_TEXT = {"en": "The scene starts in a moment", "vi": "Cảnh phim sắp bắt đầu"}
MOVES = ("orbit", "reveal", "flyover", "approach", "dolly")
# First words of all commands of a 1.21.11 server, from its own report. Functions are read with level 2 (function-permission-level).
VANILLA = frozenset("""advancement attribute bossbar clear clone damage data datapack defaultgamemode dialog difficulty effect enchant execute experience
    fetchprofile fill fillbiome forceload function gamemode gamerule give help item kill list locate loot me msg particle place playsound random recipe reload
    return ride rotate say schedule scoreboard seed setblock setworldspawn spawnpoint spectate spreadplayers stopsound stopwatch summon tag team teammsg teleport
    tell tellraw test time title tm tp trigger version w waypoint weather worldborder xp""".split())
NEWER = {"swing": "26.1", "compute": "26.3", "posteffect": "26.3"}      # commands that came later, by the reports of the newer servers
HIGHER = {**dict.fromkeys("ban ban-ip banlist debug deop kick op pardon pardon-ip setidletimeout tick transfer whitelist".split(), 3),
          **dict.fromkeys("jfr perf publish save-all save-off save-on stop".split(), 4)}
SIDES = {"south": 0, "west": 90, "north": 180, "east": 270}   # where the camera stands, seen from the target


class Problem(ValueError):
    """A mistake in the JSON, in words that say where it is and what to write instead."""


# ================================================================ small helpers
def num(v, where):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Problem(f"{where}: a number is needed here, not {v!r}")
    return float(v)


def point(v, where):
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        raise Problem(f"{where}: a place is written [x, y, z], not {v!r}")
    return np.array([num(x, where) for x in v])


def only(d, allowed, where):
    """Typing mistakes must not be silent: an unknown word is an error with the nearest right one."""
    import difflib
    if not isinstance(d, dict):
        raise Problem(f"{where}: {{...}} expected, not {d!r}")
    for k in d:
        if k not in allowed and not k.startswith("_"):
            near = difflib.get_close_matches(k, allowed, 1)
            raise Problem(f"{where}: I do not know \"{k}\"" + (f". Did you mean \"{near[0]}\"?" if near else f". Known here: {', '.join(allowed)}"))


def show(v):
    """A number for a command: short, never an exponent, never -0."""
    t = f"{float(v):.3f}".rstrip("0").rstrip(".")
    return "0" if t in ("-0", "") else t


def local(p):
    """Place relative to the origin of the scene. With yaw 0, ^x ^y ^z are plain world directions."""
    return " ".join("^" + ("" if show(v) == "0" else show(v)) for v in p)


def spin(yaw):
    return "~" + ("" if show(yaw) == "0" else show(yaw))


def angles(eye, target):
    """Minecraft yaw and pitch from one place to another."""
    d = np.asarray(target, float) - eye
    return math.degrees(math.atan2(-d[0], d[2])), -math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))


def facing(yaw, pitch=0.0):
    a, b = math.radians(yaw), math.radians(pitch)
    return np.array([-math.sin(a) * math.cos(b), -math.sin(b), math.cos(a) * math.cos(b)])


def nearest(a, b):
    """The value of angle b that is closest to a."""
    return a + (b - a + 180) % 360 - 180


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ease(kind, n):
    """n values from 0 to 1. Not the usual sine: the speed rises, stays even in the middle, falls. That is how a crane moves."""
    if n < 2:
        return np.zeros(max(1, n))
    u = (np.arange(n - 1) + .5) / (n - 1)
    ramp = .3
    v = np.ones(n - 1)
    if kind in ("in", "inout"): v *= [.04 + .96 * smooth(x / ramp) for x in u]
    if kind in ("out", "inout"): v *= [.04 + .96 * smooth((1 - x) / ramp) for x in u]
    s = np.concatenate([[0], np.cumsum(v)])
    return s / s[-1]


def steady(xs, ys, x):
    """Monotone cubic through (xs, ys): no overshoot, no stop at the keys. ys may have several columns."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    if ys.ndim == 1:
        return steady(xs, ys[:, None], x)[:, 0]
    x = np.clip(x, xs[0], xs[-1])
    if len(xs) == 1:
        return np.repeat(ys, len(x), 0)
    h, d = np.diff(xs)[:, None], np.diff(ys, axis=0) / np.diff(xs)[:, None]
    m = np.vstack([d[:1], np.zeros((len(xs) - 2, ys.shape[1])), d[-1:]])
    for k in range(1, len(xs) - 1):
        a, b = d[k - 1], d[k]
        w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
        same = a * b > 0
        m[k][same] = ((w1 + w2) / (w1 / np.where(same, a, 1) + w2 / np.where(same, b, 1)))[same]
    k = np.clip(np.searchsorted(xs, x, "right") - 1, 0, len(xs) - 2)
    t = ((x - xs[k]) / h[k, 0])[:, None]
    hh = h[k]
    return ((1 + 2 * t) * (1 - t) ** 2) * ys[k] + t * (1 - t) ** 2 * hh * m[k] + t * t * (3 - 2 * t) * ys[k + 1] + t * t * (t - 1) * hh * m[k + 1]


def spline(points):
    """A curve through the points (centripetal Catmull-Rom, no loops). Returns the dense curve, its length so far, and the
    length at every point."""
    p = [np.asarray(q, float) for q in points]
    if len(p) == 1:
        return np.array(p), np.zeros(1), np.zeros(1)
    p = [2 * p[0] - p[1], *p, 2 * p[-1] - p[-2]]
    out, marks = [p[1]], [0]
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        gaps = [max(float(np.linalg.norm(v - u)) ** .5, 1e-4) for u, v in ((a, b), (b, c), (c, d))]
        t = np.cumsum([0, *gaps])
        steps = max(12, int(np.linalg.norm(c - b) * 4))
        for s in np.linspace(t[1], t[2], steps + 1)[1:]:
            mix = lambda u, v, i, j: (u * (t[j] - s) + v * (s - t[i])) / (t[j] - t[i])
            a1, a2, a3 = mix(a, b, 0, 1), mix(b, c, 1, 2), mix(c, d, 2, 3)
            out.append(mix(mix(a1, a2, 0, 2), mix(a2, a3, 1, 3), 1, 2))
        marks.append(len(out) - 1)
    curve = np.array(out)
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(curve, axis=0), axis=1))])
    return curve, far, far[marks]


def along(curve, far, s):
    return np.stack([np.interp(s, far, curve[:, k]) for k in range(3)], 1)


# ================================================================ camera moves from a target and a size
def side(v, where="side"):
    """A compass word or degrees to degrees."""
    if isinstance(v, str):
        words = v.lower().replace("_", "-").split("-")
        if not all(w in SIDES for w in words):
            raise Problem(f"{where}: write south, west, north, east, south-west ... or degrees, not {v!r}")
        a = SIDES[words[0]]
        return a if len(words) == 1 else (a + nearest(a, SIDES[words[1]])) / 2 % 360
    return num(v, where)


def about(target, angle, distance, height):
    """A place `distance` away from the target, on the side `angle` (0 = south of it)."""
    a = math.radians(angle)
    return np.array([target[0] - math.sin(a) * distance, target[1] + height, target[2] + math.cos(a) * distance])


def move_shot(kind, shot, where):
    """Fills points, looks and defaults of a named move. target = middle of the thing, size = its largest side in blocks."""
    if kind not in MOVES:
        raise Problem(f"{where}: unknown move {kind!r}. There are {', '.join(MOVES)}")
    if "target" not in shot:
        raise Problem(f"{where}: the move \"{kind}\" needs a \"target\": [x, y, z], the middle of what is shown")
    t, s = point(shot["target"], where), num(shot.get("size", 12), where)
    if s <= 0: raise Problem(f"{where}: \"size\" must be larger than 0")
    a, turn = side(shot.get("side", "south"), where), num(shot.get("turn", 110), where)
    wide, lift = num(shot.get("distance", 1), where), num(shot.get("height", 0), where)
    if not .3 <= wide <= 4: raise Problem(f"{where}: \"distance\" is a factor from 0.3 to 4, 1 is the normal distance")
    points, looks, how, seconds = plan_move(kind, t, s, a, turn)
    if kind == "dolly": return [p + [0, lift, 0] for p in points], looks, how, seconds
    return [t + (p - t) * [wide, 1, wide] + [0, lift, 0] for p in points], looks, how, seconds


def plan_move(kind, t, s, a, turn):
    fit = max(3.0, s * 1.05)                                    # at 70 degrees a thing of size s fills about two thirds of the picture
    if kind == "orbit":
        n = max(3, int(abs(turn) / 20) + 1)
        return [about(t, a + turn * (k / (n - 1) - .5), fit, s * .28) for k in range(n)], [t], "linear", 8
    if kind == "reveal":                                        # starts at the feet, rises, and lets the whole thing come into view
        foot = t - [0, s * .38, 0]
        return ([about(t, a - 14, fit * .62, -s * .34), about(t, a - 6, fit * 1.0, s * .02), about(t, a, fit * 1.35, s * .52)], [foot, t - [0, s * .08, 0], t], "inout", 7)
    if kind == "flyover":
        end = t - (about(t, a, 1, 0) - t) * s * 1.6
        return [about(t, a, s * 2.0, s * .85), about(t, a, s * .7, s * .78), about(t, a, -s * .5, s * .9)], [t, t * .82 + end * .18, end - [0, s * .4, 0]], "linear", 7
    if kind == "approach":
        return [about(t, a + 12, s * 2.1, s * .42), about(t, a + 3, s * 1.3, s * .18), about(t, a, max(2.2, s * .72), s * .03)], [t], "out", 6
    length = s                                                  # dolly: at eye level along a street of this length, target = its middle at the ground
    a0, a1 = about(t, a, length / 2, 2.1), about(t, a, -length / 2, 2.1)
    ahead = about(t, a, -length / 2 - 7, 2.6)
    return [a0, a1], [a0 + (ahead - a0) * .55 + [0, .6, 0], ahead], "inout", max(5, round(length / 5))


# ================================================================ reading the JSON
SHOT = ("seconds", "from", "to", "path", "look", "look_height", "ease", "zoom", "fade", "move", "target", "size", "side", "turn", "distance", "height")
SCENE = ("world", "place", "start", "radius", "skip", "bars", "fade", "fade_color", "shots", "titles", "captions", "sounds", "particles", "commands", "shakes", "actors",
         "finish", "leave_at", "doubles", "share")


@dataclass
class Shot:
    start: int
    n: int
    pos: np.ndarray
    rot: np.ndarray             # yaw, pitch for every tick; yaw is not wrapped
    fade: int = 0               # ticks of black before and after its start
    far: bool = False           # new chunks: the clock waits in the dark
    name: str = ""
    goal: tuple | None = None   # middle and size of what a named move shows


@dataclass
class Actor:
    name: str
    raw: dict
    kind: str                   # figure or model
    start: int
    stop: int
    pos: np.ndarray = None      # for every tick of the scene
    rot: np.ndarray = None
    events: list = field(default_factory=list)      # (tick, what, value)
    clips: list = field(default_factory=list)       # (tick, clip)
    height: float = 1.8
    path: Path | None = None


@dataclass
class Scene:
    id: str
    number: int
    raw: dict
    here: bool
    world: str
    shots: list
    n: int
    actors: dict
    fade: int
    fade_out: int
    color: str
    level: np.ndarray           # darkness 0..FADES for every tick
    captions: list
    titles: list
    notes: list = field(default_factory=list)

    @property
    def pos(s): return np.concatenate([x.pos for x in s.shots])

    @property
    def rot(s): return np.concatenate([x.rot for x in s.shots])


@dataclass
class Spec:
    ns: str
    scenes: list
    folder: Path
    raw: dict


def when(v, starts, where, end=None):
    """Seconds, or "2+0.5": half a second after the start of shot 2. Returns a tick."""
    if isinstance(v, str):
        m = re.fullmatch(r"\s*(\d+)\s*(?:([+-])\s*(\d+(?:\.\d+)?))?\s*", v)
        if not m: raise Problem(f"{where}: a time is a number of seconds or \"2+0.5\" (half a second into shot 2), not {v!r}")
        if not 1 <= int(m[1]) <= len(starts): raise Problem(f"{where}: there is no shot {m[1]}, the scene has {len(starts)}")
        t = starts[int(m[1]) - 1] + round(float(m[3] or 0) * RATE) * (-1 if m[2] == "-" else 1)
    else:
        t = round(num(v, where) * RATE)
    if t < 0: raise Problem(f"{where}: this time is before the start")
    if end is not None and t >= end: raise Problem(f"{where}: {t / RATE:g} s is after the end of the scene ({end / RATE:g} s)")
    return t


def read(source, folder=None):
    """JSON file or dict to a Spec. Raises Problem."""
    if isinstance(source, dict):
        raw, folder = source, Path(folder or ".")
    else:
        path = Path(source)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise Problem(f"{path} does not exist") from None
        except json.JSONDecodeError as e:
            raise Problem(f"{path.name}, line {e.lineno}: this is not valid JSON ({e.msg}). Often a comma is missing or one too many") from None
        folder = path.parent
    only(raw, ("namespace", "scenes", "models_shader", "description"), "the file")
    ns = raw.get("namespace", "scenes")
    if not isinstance(ns, str) or not re.fullmatch(r"[a-z0-9_]{1,24}", ns): raise Problem(f"namespace: use a-z, 0-9 and _ (up to 24 letters), not {ns!r}")
    if not isinstance(raw.get("scenes"), dict) or not raw["scenes"]: raise Problem('"scenes" must hold at least one scene: {"scenes": {"welcome": {"shots": [...]}}}')
    if ns in raw["scenes"]: raise Problem(f"the namespace and a scene are both called {ns}. Give one of them another name")
    return Spec(ns, [read_scene(i, k, s, folder) for k, (i, s) in enumerate(raw["scenes"].items(), 1)], folder, raw)


def read_scene(sid, number, raw, folder):
    if not re.fullmatch(r"[a-z0-9_]+", sid): raise Problem(f"scene {sid!r}: a name may hold a-z, 0-9 and _")
    only(raw, SCENE, sid)
    shots = raw.get("shots")
    if not isinstance(shots, list) or not shots: raise Problem(f"{sid}: \"shots\" is empty. A scene needs at least one shot")
    place = raw.get("place", "world")
    if place not in ("here", "world"): raise Problem(f"{sid}: \"place\" is \"here\" (the scene plays where it is started) or \"world\" (fixed coordinates)")
    world = raw.get("world", "minecraft:overworld")
    if ":" not in world: world = "minecraft:" + {"nether": "the_nether", "end": "the_end"}.get(world, world)
    notes, starts, t, plans = [], [], 0, []
    for k, shot in enumerate(shots, 1):
        where = f"{sid}, shot {k}"
        only(shot, SHOT, where)
        kind, points, looks, how, length = shot.get("move"), None, None, "inout", 5
        if kind: points, looks, how, length = move_shot(kind, shot, where)
        n = round(num(shot.get("seconds", length), where) * RATE)
        if not 4 <= n <= 120 * RATE: raise Problem(f"{where}: \"seconds\" must be between 0.2 and 120")
        starts.append(t)
        plans.append((shot, where, points, looks, how, n, t))
        t += n
    end = t
    if end > 600 * RATE: raise Problem(f"{sid}: the scene is longer than ten minutes")
    pair = raw.get("fade", .4)
    pair = pair if isinstance(pair, list) else [pair, pair]
    if len(pair) != 2: raise Problem(f"{sid}: \"fade\" is a number of seconds or [at the start, at the end]")
    fade, fade_out = (0 if v is False else round(num(.4 if v is True else v, f"{sid}, fade") * RATE) for v in pair)
    if not 0 <= min(fade, fade_out) <= max(fade, fade_out) <= 60: raise Problem(f"{sid}: \"fade\" is a number of seconds from 0 to 3")

    # ---- the camera first, without shots that follow an actor; then the actors, who may look at the camera; then the rest
    made = [None] * len(plans)
    for k, (shot, where, points, looks, how, n, at) in enumerate(plans):
        if not isinstance(shot.get("look"), str): made[k] = camera(shot, where, points, looks, how, n, at, {}, notes)
    eye = lambda tick: next((m.pos[tick - m.start] for m in made if m and m.start <= tick < m.start + m.n), None)
    actors = {name: read_actor(sid, name, a, starts, end, eye, folder, notes) for name, a in (raw.get("actors") or {}).items()}
    for k, (shot, where, points, looks, how, n, at) in enumerate(plans):
        if made[k] is None: made[k] = camera(shot, where, points, looks, how, n, at, actors, notes)
    level = np.zeros(end)
    for i in range(min(fade, end)): level[i] = max(level[i], 1 - (i + 1) / fade)
    for i in range(min(fade_out, end)): level[end - 1 - i] = max(level[end - 1 - i], 1 - i / fade_out)
    for k, m in enumerate(made):
        shot, m.name = plans[k][0], plans[k][0].get("move") or ("fixed" if np.ptp(made[k].pos, 0).max() < .01 else "flight")
        if shot.get("move"): m.goal = point(shot["target"], sid), float(shot.get("size", 12)), shot["move"]
        if not k: continue
        jump = float(np.linalg.norm(m.pos[0] - made[k - 1].pos[-1]))
        m.far = jump > FAR
        f = shot.get("fade", m.far)
        m.fade = (max(6, fade) if f else 0) if isinstance(f, bool) else round(num(f, f"{sid}, shot {k + 1}") * RATE)
        if m.far and m.fade < 4:
            m.fade = 6
        if m.far: notes.append(f"shot {k + 1} starts {jump:.0f} blocks away: the scene goes through black for about a second while the place loads")
        for i in range(m.fade):
            for at, v in ((m.start + i, 1 - (i + 1) / m.fade), (m.start - 1 - i, 1 - i / m.fade)):
                if 0 <= at < end: level[at] = max(level[at], v)
    if place == "here":
        reach = max(float(np.linalg.norm(m.pos, axis=1).max()) for m in made)
        if reach > 96: raise Problem(f"{sid}: the camera goes {reach:.0f} blocks away from the start. A scene with \"place\": \"here\" uses places relative to it, up to 96")
    for c in raw.get("shakes", ()):
        where = f"{sid}, shakes"
        only(c, ("at", "for", "power"), where)
        t, n, power = when(c.get("at", 0), starts, where, end), round(num(c.get("for", .5), where) * RATE), num(c.get("power", 1), where)
        for m in made:                                           # two waves that never meet; twice as strong as wanted, because the client smooths them
            for i in range(max(0, t - m.start), min(m.n, t + n - m.start)):
                k = m.start + i - t
                m.rot[i] += np.array([math.sin(k * 1.9), 1.3 * math.sin(k * 2.4 + 1)]) * power * 1.6 * (1 - k / n) ** 2
    s = Scene(sid, number, raw, place == "here", world, made, end, actors, fade, fade_out, raw.get("fade_color", "black"), np.round(level * FADES).astype(int), [], [], notes)
    read_texts(s, starts)
    judge(s)
    read_commands(s)
    return s


def camera(shot, where, points, looks, how, n, at, actors, notes):
    """Position and angles of one shot for every tick."""
    if points is None:
        raw = shot.get("path") or [shot[k] for k in ("from", "to") if k in shot]
        if not isinstance(raw, list) or not raw: raise Problem(f"{where}: where is the camera? Write \"from\" and \"to\", \"path\": [[x, y, z], ...] or \"move\": \"orbit\"")
        points, looks, times = [], [], []
        for q in raw:
            if isinstance(q, dict):
                only(q, ("pos", "look", "at"), where)
                points.append(point(q.get("pos"), where)); looks.append(q.get("look")); times.append(q.get("at"))
            else:
                points.append(point(q, where)); looks.append(None); times.append(None)
        if all(v is None for v in looks): looks = None
        elif any(v is None for v in looks): raise Problem(f"{where}: give every point of the path a \"look\", or none and one \"look\" for the shot")
    else:
        times = [None] * len(points)
        if "look" in shot: looks = None
    kind = shot.get("ease", how)
    if kind not in ("linear", "in", "out", "inout"): raise Problem(f"{where}: \"ease\" is linear, in, out or inout, not {kind!r}")
    curve, far, marks = spline(points)
    if any(v is not None for v in times):
        times[0], times[-1] = 0 if times[0] is None else times[0], n / RATE if times[-1] is None else times[-1]
        known = [(num(v, where) * RATE, m) for v, m in zip(times, marks) if v is not None]
        if any(b[0] <= a[0] for a, b in zip(known, known[1:])): raise Problem(f"{where}: the times \"at\" of the path must rise")
        s = steady([a for a, _ in known], [b for _, b in known], np.arange(n, dtype=float))
        progress = s
    else:
        progress = ease(kind, n)
        s = progress * far[-1]
    pos = along(curve, far, s) if len(curve) > 1 else np.repeat(curve, n, 0)

    look = looks if looks is not None else shot.get("look")
    if look is None:
        if far[-1] < 1: raise Problem(f"{where}: the camera needs a \"look\": [x, y, z] (what it looks at) or [yaw, pitch]")
        ahead = along(curve, far, np.minimum(s + max(4, far[-1] * .15), far[-1])) - pos      # no wish: look along the flight
        ahead[np.linalg.norm(ahead, axis=1) < 2] = curve[-1] - curve[max(0, len(curve) - 12)]
        target = pos + ahead / np.linalg.norm(ahead, axis=1)[:, None] * 8
    elif isinstance(look, str):
        if look not in actors: raise Problem(f"{where}: \"look\": {look!r} is no actor of this scene ({', '.join(actors) or 'there are none'})")
        a = actors[look]
        high = num(shot.get("look_height", a.height * .72), where)
        target = a.pos[at:at + n] + [0, high, 0]
        wide = np.pad(target, ((8, 8), (0, 0)), "edge")          # a camera man is a little late and never copies every step
        target = np.stack([np.convolve(wide[:, k], np.ones(17) / 17, "valid") for k in range(3)], 1)
    else:
        many = look if isinstance(look, list) and look and isinstance(look[0], (list, np.ndarray)) else [look]
        if all(len(v) == 2 for v in many):                       # yaw and pitch
            turn = [[num(x, where) for x in v] for v in many]
            for a, b in zip(turn, turn[1:]): b[0] = nearest(a[0], b[0])
            many = turn
        elif all(len(v) == 3 for v in many): many = [point(list(map(float, v)), where) for v in many]
        else: raise Problem(f"{where}: \"look\" is a place [x, y, z], angles [yaw, pitch], a list of these or the name of an actor")
        if len(many) == len(marks) and len(many) > 1 and marks[-1] > 0:
            keys, x = marks, s
        else:
            keys, x = np.linspace(0, 1, len(many)), s / far[-1] if far[-1] > 0 else ease(kind, n)
        target = steady(keys, np.array(many), x) if len(many) > 1 else np.repeat(np.array(many, float), n, 0)
    if target.shape[1] == 2:
        rot = target.copy()
        aim = pos + np.array([facing(*r) for r in rot]) * 10
    else:
        aim, gap = target, np.linalg.norm(target - pos, axis=1).min()
        if gap < .3: raise Problem(f"{where}: the camera flies through the point it looks at. Move one of them")
        rot = np.array([angles(p, q) for p, q in zip(pos, target)])
    zoom = shot.get("zoom")
    if zoom is not None:                                         # the client keeps its own field of view, so a zoom is a way towards the target
        pair = zoom if isinstance(zoom, list) else [1, zoom]
        if len(pair) != 2 or min(num(z, where) for z in pair) <= 0: raise Problem(f"{where}: \"zoom\" is a number like 1.5 or [1, 1.5]")
        z = np.exp(np.log(pair[0]) + (np.log(pair[1]) - np.log(pair[0])) * ease(kind, n))[:, None]
        pos = aim + (pos - aim) / z
    for k in range(1, n): rot[k, 0] = nearest(rot[k - 1, 0], rot[k, 0])
    rot[:, 1] = np.clip(rot[:, 1], -90, 90)
    return Shot(at, n, pos, rot)


STEP = ("at", "walk", "speed", "face", "pose", "hold", "clip")
POSES = ("standing", "crouching", "swimming", "fall_flying", "sleeping")


def read_actor(sid, name, raw, starts, end, eye, folder, notes):
    where = f"{sid}, actor {name}"
    if not re.fullmatch(r"[a-z0-9_]+", name): raise Problem(f"{where}: a name may hold a-z, 0-9 and _")
    only(raw, ("skin", "slim", "name", "model", "at", "face", "hold", "offhand", "wear", "pose", "from", "until", "do", "light", "stay"), where)
    if "at" not in raw: raise Problem(f"{where}: \"at\": [x, y, z] is missing, the place of the feet")
    model = raw.get("model")
    a = Actor(name, raw, "model" if model else "figure", when(raw.get("from", 0), starts, where, end), when(raw["until"], starts, where) if "until" in raw else end)
    if raw.get("pose", "standing") not in POSES: raise Problem(f"{where}: \"pose\" is one of {', '.join(POSES)}")
    if model:
        a.path = next((p for p in (folder / model, Path(model), Path(__file__).resolve().parents[1] / model) if p.is_file()), None)
        if a.path is None: raise Problem(f"{where}: the model {model} was not found next to the JSON file")
        a.rig = rig(a.path)
        a.height = a.rig.tall
    here, yaw = point(raw["at"], where), 0.0

    def turn_to(v, tick, at):
        if isinstance(v, str):
            other = eye(min(tick, end - 1)) if v == "camera" else None
            if other is None: raise Problem(f"{where}: \"face\" is a yaw, a place [x, y, z] or \"camera\"" + (" (not while that shot follows an actor)" if v == "camera" else ""))
            return angles(at + [0, EYES, 0], other)
        if isinstance(v, list): return angles(at + [0, EYES, 0], point(v, where))
        return num(v, where), 0.0
    head = turn_to(raw.get("face", 0), a.start, here)
    if model: head = (head[0], 0.0)
    pos, rot = np.repeat(here[None], end, 0), np.repeat(np.array(head)[None], end, 0)
    free = a.start                                               # tick at which the step before is over
    for step in raw.get("do", ()):
        only(step, STEP, where)
        t = when(step["at"], starts, where, end) if "at" in step else free
        if t < a.start: raise Problem(f"{where}: a step begins before the actor is there (\"from\")")
        free = t
        if "walk" in step:
            way = step["walk"]
            way = way if isinstance(way[0], list) else [way]
            speed = num(step.get("speed", 2.2), where)
            if speed <= 0: raise Problem(f"{where}: \"speed\" must be larger than 0")
            curve, far, _ = spline([pos[t], *(point(q, where) for q in way)])
            n = max(2, round(far[-1] / speed * RATE * 1.15))
            if t + n > end: notes.append(f"{name} is still walking when the scene ends ({n / RATE:.1f} s are needed from second {t / RATE:g})")
            s = ease("inout", n) * far[-1]
            going = along(curve, far, s)
            ahead = along(curve, far, np.minimum(s + .5, far[-1])) - along(curve, far, np.maximum(np.minimum(s + .5, far[-1]) - .6, 0))
            turned = rot[t, 0]
            for i in range(n):
                want = nearest(turned, math.degrees(math.atan2(-ahead[i, 0], ahead[i, 2])))
                turned += (want - turned) * .22                  # nobody turns on the spot in one tick
                if t + i < end: pos[t + i], rot[t + i] = going[i], (turned, rot[t, 1] * max(0, 1 - i / 8))
            stop = min(end, t + n)
            pos[stop:], rot[stop:] = going[-1], (turned, 0)
            free = min(end - 1, t + n)
        if "face" in step:
            start, goal = rot[free].copy(), np.array(turn_to(step["face"], free, pos[free]))
            if model: goal[1] = 0
            goal[0] = nearest(start[0], goal[0])
            n = max(4, round(abs(goal[0] - start[0]) / 18) + 4)
            for i in range(end - free): rot[free + i] = start + (goal - start) * smooth((i + 1) / n)
            free = min(end - 1, free + n)
        if "pose" in step:
            if model: raise Problem(f"{where}: a model has clips, not poses")
            if step["pose"] not in POSES: raise Problem(f"{where}: \"pose\" is one of {', '.join(POSES)}")
            a.events.append((t, "pose", step["pose"]))
        if "hold" in step: a.events.append((t, "hold", step["hold"]))
        if "clip" in step:
            if not model: raise Problem(f"{where}: \"clip\" needs a \"model\"")
            a.clips.append((t, step["clip"]))
    a.pos, a.rot = pos, rot
    if model:
        loops = {c for c, v in a.rig.clips.items() if v["loop"]}
        rest = "idle" if "idle" in a.rig.clips else next(iter(sorted(loops)), None)
        if not a.clips or a.clips[0][0] > a.start: a.clips.insert(0, (a.start, rest or next(iter(a.rig.clips), None)))
        a.clips.sort(key=lambda c: c[0])
        full = []
        for k, (t, c) in enumerate(a.clips):
            if c not in a.rig.clips: raise Problem(f"{where}: {a.path.name} has no clip {c!r}. It has {', '.join(a.rig.clips) or 'none'}")
            full.append((t, c))
            over = t + round(a.rig.clips[c]["length"] * RATE) + 1  # one tick before the last pose would be taken away
            after = a.clips[k + 1][0] if k + 1 < len(a.clips) else a.stop
            if c not in loops and over < after:
                if rest: full.append((over, rest))
                else: notes.append(f"{name} vanishes after the clip {c}: the model has no \"idle\"")
        a.clips = full
    # the summon command fails in a chunk that is not loaded, so far actors wait for the first shot that comes near them
    return a


RIGS = {}


def rig(path):
    """A .bbmodel, read once, with its height."""
    import clip_pack
    key = (str(path), path.stat().st_mtime)
    if key not in RIGS:
        r = clip_pack.Rig(path)
        if not r.clips: raise Problem(f"{path.name} has no animation. Give it at least a looping clip called \"idle\"")
        tops = [max(c["from"][1], c["to"][1]) for b in r.bones.values() for c in b.cubes]
        r.tall = max(1.0, float(np.percentile(tops, 92)) / 16)
        RIGS[key] = r
    return RIGS[key]


def plain(text):
    """Text as somebody reads it in English, for lengths and pictures."""
    if isinstance(text, dict): return plain(text.get("en", text.get("text", next(iter(text.values()), ""))))
    if isinstance(text, list): return "".join(map(plain, text))
    return str(text)


def cut_text(text, most=54):
    """Pieces that fit on one line of the screen."""
    if isinstance(text, dict) and "text" not in text:
        parts = {k: cut_text(v, most) for k, v in text.items()}
        n = max(map(len, parts.values()))
        return [text] if n == 1 else [{k: (even(text[k], n))[i] for k in text} for i in range(n)]
    if not isinstance(text, str) or len(text) <= most: return [text]
    return even(text, math.ceil(len(text) / most))


def even(text, n):
    words, out = text.split(), []
    for k in range(n, 0, -1):
        room, line = sum(map(len, words)) / k + len(words) / k, ""
        while words and (not line or len(line) + len(words[0]) / 2 < room) and len(words) >= k: line = f"{line} {words.pop(0)}".strip()
        out.append(line if k > 1 else " ".join([line, *words]).strip())
    return out


def read_texts(s, starts):
    for c in s.raw.get("captions", ()):
        where = f"{s.id}, captions"
        only(c, ("at", "text", "who", "for", "color"), where)
        if "text" not in c: raise Problem(f"{where}: \"text\" is missing")
        t, pieces = when(c.get("at", 0), starts, where, s.n), cut_text(c["text"])
        size = [len(plain(p)) for p in pieces]
        length = round(num(c["for"], where) * RATE) if "for" in c else sum(max(32, round(k / 15 * RATE) + 14) for k in size)
        if sum(size) / max(length, 1) * RATE > 20: s.notes.append(f"nobody can read {sum(size)} letters in {length / RATE:.1f} s: \"{plain(c['text'])[:40]}\"")
        for p, k in zip(pieces, size):
            n = max(10, round(length * k / max(1, sum(size))))
            s.captions.append((t, min(s.n, t + n), p, c.get("who"), c.get("color", "white")))
            if t + n > s.n: s.notes.append(f"the caption \"{plain(p)[:40]}\" is cut off by the end of the scene")
            t += n
    s.captions.sort(key=lambda c: c[0])
    for a, b in zip(s.captions, s.captions[1:]):
        if a[1] > b[0]: s.notes.append(f"the caption \"{plain(b[2])[:30]}\" begins while \"{plain(a[2])[:30]}\" is still there and replaces it")
    for c in s.raw.get("titles", ()):
        where = f"{s.id}, titles"
        only(c, ("at", "text", "sub", "for", "color", "sub_color"), where)
        t, n = when(c.get("at", 0), starts, where, s.n), round(num(c.get("for", 3), where) * RATE)
        if t + n > s.n: s.notes.append(f"the title \"{plain(c.get('text', ''))[:30]}\" is cut off by the end of the scene")
        if len(plain(c.get("text", ""))) > 17: s.notes.append(f"the title \"{plain(c['text'])}\" is long: on small windows it leaves the screen (17 letters are safe)")
        if len(plain(c.get("sub", ""))) > 36: s.notes.append(f"the line \"{plain(c['sub'])[:40]}\" under the title is long (36 letters are safe)")
        s.titles.append((t, n, c))


def read_commands(s):
    """Names every command that plain Minecraft does not know. In a function one such line makes the server drop the whole file."""
    import difflib
    lists = [("finish", s.raw["finish"])] if s.raw.get("finish") else []
    lists += [("commands", c["run"]) for c in s.raw.get("commands", ()) if isinstance(c, dict) and "run" in c]
    for name, v in lists:
        for line in command_list(v, f"{s.id}, {name}"):
            word = command_word(line)
            if word in VANILLA: continue
            if word in NEWER:
                s.notes.append(f"{name}: \"{word}\" exists since Minecraft {NEWER[word]}. A 1.21.11 server drops the whole function because of it, so use it only when no such server is left")
                continue
            if word in HIGHER:
                s.notes.append(f"{name}: \"{word}\" is refused in a data pack unless server.properties says function-permission-level={HIGHER[word]}")
                continue
            near = difflib.get_close_matches(word, [*sorted(VANILLA), *HIGHER], 1, .75)
            s.notes.append(f"{name}: \"{word}\" is not a command of plain Minecraft 1.21.11" + (f". Did you mean \"{near[0]}\"? If not, a" if near else ": a")
                           + " plugin on the server has to bring it. Without the plugin this line does nothing and nobody is told")


def judge(s):
    """What a viewer would complain about."""
    for k, m in enumerate(s.shots, 1):
        if m.n < 1.4 * RATE: s.notes.append(f"shot {k} lasts {m.n / RATE:g} s: too short to understand it")
        if m.n < 3: continue
        v, w = np.linalg.norm(np.diff(m.pos, axis=0), axis=1) * RATE, np.abs(np.diff(m.rot[:, 0])) * RATE * np.cos(np.radians(m.rot[1:, 1]))
        if v.max() > 28: s.notes.append(f"shot {k} flies {v.max():.0f} blocks a second: the world loads slower than that. Give it more seconds")
        if w.max() > 70: s.notes.append(f"shot {k} turns {w.max():.0f} degrees a second: players get dizzy above 60")
    for a in s.actors.values():
        d = np.linalg.norm(s.pos - a.pos, axis=1)
        close = next((m.start for m in s.shots if d[m.start:m.start + m.n].min() < 90), None)
        if close is None: s.notes.append(f"the camera never comes near {a.name}")
        elif d[a.start] > 90:
            a.start = max(close, a.start)
            a.clips = [(max(t, a.start), c) for t, c in a.clips]
    if s.here and s.raw.get("doubles"):
        low = np.nonzero((s.pos[:, 1] > -2) & (s.pos[:, 1] < 4) & (np.linalg.norm(s.pos[:, [0, 2]], axis=1) > 8))[0]
        if len(low): s.notes.append(f"from second {low[0] / RATE:g} on the camera passes where viewers may stand (x {s.pos[low, 0].min():.0f} to {s.pos[low, 0].max():.0f}, z {s.pos[low, 2].min():.0f} to {s.pos[low, 2].max():.0f}). "
                                    f"Whoever stands within {CLEAR} blocks of the lens gets no double, so others see him vanish")
    if s.n > 45 * RATE and not s.raw.get("skip", True): s.notes.append("a long scene that cannot be skipped makes players leave the server")


# ================================================================ resource pack
def png(w, h, alpha):
    row = b"\0" + bytes((255, 255, 255, alpha)) * w
    chunk = lambda n, d: struct.pack(">I", len(d)) + n + d + struct.pack(">I", zlib.crc32(n + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(row * h, 9)) + chunk(b"IEND", b"")


def bar_height(k):
    return round(BAR_HEIGHT * (1 - (1 - k / BARS) ** 2))


class Screen:
    """Black in ten strengths and two bars, as letters of an own font. They have no width, so text can follow them."""

    def __init__(s, ns):
        s.ns, s.providers, s.words, s.files, s.advances, s.next = ns, [], {}, {}, {}, 0xE000
        for k in range(1, FADES + 1):
            s.letter(f"dark.{k}", f"dark_{k}", 8, 255 * k // FADES, 2200, 2130)
        for k in range(1, BARS + 1):
            s.letter(f"low.{k}", "bar", 200, 255, 200, bar_height(k) - 65)          # the action bar stands 65 above the lower edge
            s.letter(f"top.{k}", "bar", 200, 255, 50 + max(18, bar_height(k)), 60)  # the name of a boss bar stands 10 below the upper edge
        s.providers.append({"type": "space", "advances": s.advances})
        s.files[f"assets/{ns}/font/screen.json"] = {"providers": s.providers}

    def char(s):
        s.next += 1
        return chr(s.next)

    def letter(s, word, texture, wide, alpha, height, ascent):
        s.files.setdefault(f"assets/{s.ns}/textures/font/{texture}.png", png(wide, 4, alpha))
        c, back, on = s.char(), s.char(), s.char()
        s.providers.append({"type": "bitmap", "file": f"{s.ns}:font/{texture}.png", "height": height, "ascent": ascent, "chars": [c]})
        full = int(.5 + wide * height / 4) + 1
        s.advances[back], s.advances[on] = -(full // 2), -(full - full // 2)
        s.words[f"{s.ns}.{word}"] = back + c + on


# ================================================================ data pack
@dataclass
class Packs:
    data: dict
    resources: dict
    report: list
    spec: Spec


def dump(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


class Writer:
    def __init__(s, spec):
        s.spec, s.ns, s.fn, s.files, s.lang = spec, spec.ns, {}, {}, {}
        s.assets, s.films = {}, {}
        s.screen = Screen(spec.ns)
        s.me, s.things = f"@a[tag={s.ns}.me]", f"@e[type=#{s.ns}:things,tag={s.ns}.thing"
        s.cam = f"@e[type=minecraft:item_display,tag={s.ns}.cam,tag={s.ns}.now,limit=1]"
        s.stage = f"@e[type=minecraft:marker,tag={s.ns}.stage,tag={s.ns}.now,limit=1]"

    # ---------------- texts
    def text(s, v, **more):
        """A string, {"en": ..., "vi": ...} or a text component."""
        if isinstance(v, dict) and "en" in v and "text" not in v:
            key = next((k for k, w in s.lang.items() if w == v), None) or f"{s.ns}.text.{len(s.lang) + 1}"
            s.lang[key] = v
            return {"translate": key, "fallback": v["en"], **more}
        if isinstance(v, (dict, list)): return {"text": "", "extra": v if isinstance(v, list) else [v], **more}
        return {"text": str(v), **more}

    def part(s, word, k, color):
        """One letter of the screen font. Players without the pack see nothing instead of an empty box."""
        return {"translate": f"{s.ns}.{word}.{k}", "fallback": "", "font": f"{s.ns}:screen", "color": color, "shadow_color": 0}

    def hud(s, bars, dark, color, words=()):
        line = [""]
        if bars: line.append(s.part("low", bars, "black"))
        if dark: line.append(s.part("dark", dark, color))
        return dump([*line, *words]) if len(line) + len(words) > 1 else '""'

    # ---------------- everything shared by all scenes
    def common(s):
        ns, fn, me, cam, things = s.ns, s.fn, s.me, s.cam, s.things
        scenes = s.spec.scenes
        s.files["pack.mcmeta"] = {"pack": {"description": s.spec.raw.get("description", f"Cutscenes: {', '.join(x.id for x in scenes)}"), **mc_versions.drawn("data")}}
        s.files[f"data/{ns}/tags/entity_type/things.json"] = {"values": ["minecraft:item_display", "minecraft:marker", "minecraft:mannequin"]}
        s.files[f"data/{ns}/predicate/sneak.json"] = {"condition": "minecraft:entity_properties", "entity": "this", "predicate": {"type_specific": {"type": "minecraft:player", "input": {"sneak": True}}}}
        s.files[f"data/{ns}/loot_table/head.json"] = {"type": "minecraft:command", "pools": [{"rolls": 1, "entries": [{
            "type": "minecraft:item", "name": "minecraft:player_head", "functions": [{"function": "minecraft:fill_player_head", "entity": "this"}]}]}]}
        objectives = ("s", "f", "t", "p", "w", "n", "k", "id", "mode", "fly", "bars", "q")
        triggers = [x for x in scenes if "trigger" in starts_of(x)]
        fn["load"] = [f"scoreboard objectives add {ns} dummy", *(f"scoreboard objectives add {ns}.{o} dummy" for o in objectives), *(f"scoreboard objectives add {x.id} trigger" for x in triggers),
                      f"scoreboard players set #2 {ns} 2", f"team add {ns}.cast", f"team modify {ns}.cast collisionRule never",
                      *(line for k in range(1, BARS + 1) for line in (f"bossbar add {ns}:bars_{k} {dump(s.part('top', k, 'black'))}", f"bossbar set {ns}:bars_{k} color white", f"bossbar set {ns}:bars_{k} players")),
                      "# Whatever was playing before a reload ends here, and everybody gets his place and game mode back.", f"function {ns}:stop_all",
                      f"scoreboard players set #live {ns} 1", f"function {ns}:sweep"]
        fn["tick"] = [f"execute if score #live {ns} matches 1.. run function {ns}:live",
                      *(f"execute as @a[scores={{{x.id}=1..}}] at @s run function {ns}:{x.id}/asked" for x in triggers)]
        fn["live"] = [f"scoreboard players set #live {ns} 0", f"execute store result score #now {ns} run time query gametime",
                      f"execute as @a[tag={ns}.in] run function {ns}:viewer", f"execute as @a[tag={ns}.back] run function {ns}:back"]
        fn["viewer"] = ["# As every viewer. The first of a group moves the scene for all of them, so it goes on when anybody leaves.",
                        f"scoreboard players set #live {ns} 1", f"scoreboard players operation #gap {ns} = #now {ns}", f"scoreboard players operation #gap {ns} -= @s {ns}.n",
                        "# He was away: left the server, or the server stopped. The scene is over for him.", f"execute if score #gap {ns} matches 3.. run return run function {ns}:home",
                        f"execute if score #gap {ns} matches 0 run return 0", f"tag {me} remove {ns}.me",
                        *(f"scoreboard players operation #{o} {ns} = @s {ns}.{o}" for o in "sftpw"),
                        f"execute as @a[tag={ns}.in] if score @s {ns}.s = #s {ns} run function {ns}:viewer/join",
                        f"tag @e[type=#{ns}:things,tag={ns}.now] remove {ns}.now", f"execute as {things}] if score @s {ns}.s = #s {ns} run tag @s add {ns}.now",
                        f"scoreboard players set #ran {ns} 0", *(f"execute if score #f {ns} matches {x.number} {s.context(x)} run function {ns}:{x.id}/run" for x in scenes),
                        f"execute if score #ran {ns} matches 0 run function {ns}:abort", f"execute unless entity {me} run return 0",
                        *(f"scoreboard players operation {me} {ns}.{o} = #{o} {ns}" for o in "tpw")]
        fn["viewer/join"] = [f"scoreboard players operation #gap {ns} = #now {ns}", f"scoreboard players operation #gap {ns} -= @s {ns}.n", f"execute if score #gap {ns} matches 3.. run return 0",
                             f"scoreboard players operation @s {ns}.n = #now {ns}", f"tag @s add {ns}.me"]
        fn["skip"] = ["# Sneak skips. Somebody who was already sneaking has to let go first.", f"execute unless predicate {ns}:sneak run return run tag @s add {ns}.free",
                      f"execute if entity @s[tag={ns}.free] if score #t {ns} matches 10.. run function {ns}:leave"]
        fn["hold"] = ["# Keeps the eyes on the camera: sneaking, a click on a figure or the spectator menu would let go.", "execute unless entity @s[gamemode=spectator] run gamemode spectator @s",
                      f"execute at {cam} unless entity @s[distance=..0.75] run scoreboard players set @s {ns}.k 5", f"execute if score @s {ns}.k matches 1.. run scoreboard players remove @s {ns}.k 1",
                      "# After a jump the client has to learn the camera again before it can look through it.", f"execute if score @s {ns}.k matches 1 run spectate", f"spectate {cam} @s"]
        fn["cam"] = [f'summon minecraft:item_display ~ ~ ~ {{Tags:["{ns}.thing","{ns}.cam","{ns}.now","{ns}.new"],teleport_duration:0,view_range:0f}}',
                     f"execute as @e[type=minecraft:item_display,tag={ns}.new] run function {ns}:adopt"]
        fn["adopt"] = [f"tag @s remove {ns}.new", "rotate @s ~ ~", f"scoreboard players operation @s {ns}.s = #s {ns}", f"scoreboard players operation @s {ns}.f = #f {ns}", f"scoreboard players set @s {ns}.w 0"]
        fn["lock"] = ["# The camera is there. The client hears about it a tick later, so wait before looking through it, and do it twice.", f"scoreboard players add {cam} {ns}.w 1",
                      f"execute store result score #c {ns} run scoreboard players get {cam} {ns}.w", f"execute if score #c {ns} matches 4 as {me} run spectate {cam} @s",
                      f"execute if score #c {ns} matches 10 as {me} run spectate", f"execute if score #c {ns} matches 10 as {me} run spectate {cam} @s",
                      f"execute if score #c {ns} matches {SETTLE}.. run scoreboard players set #p {ns} 3", f"execute if score #c {ns} matches {SETTLE}.. run scoreboard players set {me} {ns}.k 0",
                      f"execute if score #c {ns} matches {SETTLE}.. run data modify entity {cam} teleport_duration set value {GLIDE}"]
        fn["abort"] = ["# The place did not load, or the scene lost its stage.", f"execute as {me} run function {ns}:leave", f"function {ns}:over"]
        fn["save"] = ["# As a viewer: remembers place, game mode and flight in the world's storage, which survives a restart.",
                      f"execute unless score @s {ns}.id matches 1.. store result score @s {ns}.id run scoreboard players add #ids {ns} 1",
                      f"execute store result score @s {ns}.mode run data get entity @s playerGameType", f"execute store result score @s {ns}.fly run data get entity @s abilities.flying",
                      f"data modify storage {ns}:now p set value {{}}", *(f"data modify storage {ns}:now p.{k} set from entity @s {v}" for k, v in (("x", "Pos[0]"), ("y", "Pos[1]"), ("z", "Pos[2]"), ("yaw", "Rotation[0]"), ("pitch", "Rotation[1]"), ("dim", "Dimension"))),
                      f"execute store result storage {ns}:now id int 1 run scoreboard players get @s {ns}.id", f"function {ns}:save/put with storage {ns}:now",
                      *(f"execute if score #f {ns} matches {x.number} run function {ns}:{x.id}/double" for x in scenes if x.raw.get("doubles")), "gamemode spectator @s"]
        fn["save/put"] = [f"$data modify storage {ns}:saved p$(id) set from storage {ns}:now p"]
        fn["double"] = ["# Leaves a figure with his skin and his things where he stood, so that others do not see him vanish.",
                        f'summon minecraft:item_display ~ ~ ~ {{Tags:["{ns}.head"]}}', f"loot replace entity @e[type=minecraft:item_display,tag={ns}.head,distance=..1,limit=1] contents loot {ns}:head",
                        f'summon minecraft:mannequin ~ ~ ~ {{Tags:["{ns}.thing","{ns}.double","{ns}.now","{ns}.new"],Invulnerable:1b,Silent:1b,immovable:1b,hide_description:1b}}',
                        f"tag @s add {ns}.dressing", f"execute as @e[type=minecraft:mannequin,tag={ns}.new,distance=..1,limit=1] run function {ns}:double/dress", f"tag @s remove {ns}.dressing",
                        f"kill @e[type=minecraft:item_display,tag={ns}.head,distance=..1]"]
        fn["double/dress"] = [f'data modify entity @s profile set from entity @e[type=minecraft:item_display,tag={ns}.head,distance=..1,limit=1] item.components."minecraft:profile"',
                              *(f"item replace entity @s {slot} from entity @p[tag={ns}.dressing] {slot}" for slot in ("armor.head", "armor.chest", "armor.legs", "armor.feet", "weapon.mainhand", "weapon.offhand")),
                              f"execute rotated as @p[tag={ns}.dressing] run function {ns}:adopt", f"team join {ns}.cast @s", f"scoreboard players operation @s {ns}.id = @p[tag={ns}.dressing] {ns}.id"]
        fn["leave"] = ["# As a viewer: back to his own body, in the dark, and then the light comes back.", f"function {ns}:home", f"tag @s add {ns}.back", f"scoreboard players set @s {ns}.t 0", f"function {ns}:back"]
        fn["home"] = ["# As a viewer: gives everything back. Also right after he joins again.", f"tag @s remove {ns}.in", "tag @s remove mck.scene", f"tag @s remove {ns}.me", f"tag @s remove {ns}.free",
                      f"scoreboard players set @s {ns}.bars 0", f"function {ns}:bars", "title @s clear", "title @s reset", 'title @s actionbar ""',
                      *(f"execute if score @s {ns}.f matches {x.number} run function {ns}:{x.id}/quiet" for x in scenes if x.raw.get("sounds")),
                      f"execute if score @s {ns}.p matches 1 run return 0", f"scoreboard players operation #id {ns} = @s {ns}.id",
                      f"execute as @e[type=minecraft:mannequin,tag={ns}.double] if score @s {ns}.id = #id {ns} run function {ns}:gone", "spectate", f"function {ns}:home/place", f"function {ns}:home/mode"]
        fn["home/place"] = [f"execute store result storage {ns}:now id int 1 run scoreboard players get @s {ns}.id", f"data remove storage {ns}:now p", f"function {ns}:home/find with storage {ns}:now",
                            *(f"execute if score @s {ns}.f matches {x.number} {s.context(x)} run return run tp @s {place_of(x)}" for x in scenes if x.raw.get("leave_at")), f"function {ns}:home/go with storage {ns}:now p"]
        fn["home/find"] = [f"$data modify storage {ns}:now p set from storage {ns}:saved p$(id)", f"$data remove storage {ns}:saved p$(id)"]
        fn["home/go"] = ["# ~ in front: a bare whole number would be moved to the middle of its block.", "$execute in $(dim) positioned 0.0 0.0 0.0 run tp @s ~$(x) ~$(y) ~$(z) $(yaw) $(pitch)"]
        fn["home/mode"] = [f"execute if score @s {ns}.mode matches 3 run return 0", f"execute if score @s {ns}.mode matches 2 run return run gamemode adventure @s",
                           "# Coming from spectator a creative player keeps flying. If he stood before, he goes through survival, which ends the flight.",
                           f"execute unless score @s {ns}.mode matches 1 run return run gamemode survival @s", f"execute if score @s {ns}.fly matches 0 run gamemode survival @s", "gamemode creative @s"]
        fn["back"] = [f"scoreboard players set #live {ns} 1", *(f"execute if score @s {ns}.f matches {x.number} run function {ns}:{x.id}/back" for x in scenes), f"scoreboard players add @s {ns}.t 1"]
        fn["bars"] = ["# Every height of the upper bar is a boss bar of its own, shown to the players who are at that height."] + [f"bossbar set {ns}:bars_{k} players @a[scores={{{ns}.bars={k}}}]" for k in range(1, BARS + 1)]
        fn["over"] = ["# Ends session #s of scene #f: last commands, then every entity of it goes.", f"execute as {things}] if score @s {ns}.s = #s {ns} run tag @s add {ns}.old",
                      *(f"execute if score #f {ns} matches {x.number} {s.context(x).replace(ns + '.now', ns + '.old')} run function {ns}:{x.id}/{do}" for x in scenes for do, on in (("stay", any(a.raw.get("stay") for a in x.actors.values())), ("finish", x.raw.get("finish"))) if on),
                      f"execute as @e[type=#{ns}:things,tag={ns}.old] at @s run function {ns}:gone"]
        fn["gone"] = ["# As one entity of a scene.", f"tag @s remove {ns}.thing", f"tag @s remove {ns}.old", *([f"execute if entity @s[tag={ns}.model] run return run function {ns}_m:clear"] if s.films else []),
                      "# A killed figure lies there for a second, so it is made tiny and sent far below first.",
                      "execute if entity @s[type=minecraft:mannequin] run attribute @s minecraft:scale base set 0.0625", "execute if entity @s[type=minecraft:mannequin] at @s run tp @s ~ -400 ~", "kill @s"]
        near = [(x, near_of(x)) for x in scenes if near_of(x)]
        fn["sweep"] = ["# Once a second: finds what a crash, a restart or a player who left has left behind, and starts waiting players.", f"schedule function {ns}:sweep 1s",
                       "# Somebody may come back to a server where nothing else is going on.", f"execute if entity @a[tag={ns}.in] run scoreboard players set #live {ns} 1", f"execute if entity @a[tag={ns}.back] run scoreboard players set #live {ns} 1",
                       f"execute as {things}] run function {ns}:sweep/one", f"execute as @a[tag={ns}.wait,scores={{{ns}.w=1..}}] run scoreboard players remove @s {ns}.w 1",
                       "# Everybody who is ready goes in together: one showing for all, not one after the other.",
                       *(f"execute if entity @a[tag={ns}.wait,tag=!mck.scene,scores={{{ns}.q={x.number},{ns}.w=..0}}] run function {ns}:{x.id}/together" for x in scenes if not x.here),
                       *(f"scoreboard players enable @a {x.id}" for x in triggers),
                       *(f"execute in {x.world} positioned {' '.join(f'{v:.3f}' for v in p)} rotated {show(yaw)} 0 if entity @a[distance=..{show(r)},gamemode=!spectator,tag=!{ns}.seen.{x.id}] run function {ns}:{x.id}/arrive" for x, (p, r, yaw) in near)]
        fn["sweep/one"] = [f"execute unless entity @s[tag={ns}.thing] run return 0", f"scoreboard players operation #s {ns} = @s {ns}.s", f"scoreboard players operation #f {ns} = @s {ns}.f",
                           f"scoreboard players operation #id {ns} = @s {ns}.id", f"scoreboard players set #ok {ns} 0", f"scoreboard players set #mine {ns} 0",
                           f"execute as @a[tag={ns}.in] if score @s {ns}.s = #s {ns} run scoreboard players set #ok {ns} 1", f"execute as @a[tag={ns}.in] if score @s {ns}.id = #id {ns} run scoreboard players set #mine {ns} 1",
                           f"execute if score #ok {ns} matches 0 run return run function {ns}:over", f"execute if entity @s[tag={ns}.double] if score #mine {ns} matches 0 at @s run function {ns}:gone"]
        fn["stop"] = ["# As a player: out of the scene.", f"tag @s remove {ns}.wait", f"execute if entity @s[tag={ns}.in] run function {ns}:leave"]
        fn["stop_all"] = [f"tag @a remove {ns}.wait", f"execute as @a[tag={ns}.in] run function {ns}:home", f"execute as @a[tag={ns}.back] run function {ns}:light", f"execute as {things}] run function {ns}:sweep/one",
                          f"execute as @e[type=#{ns}:things,tag={ns}.left] at @s run function {ns}:gone"]
        fn["light"] = [f"tag @s remove {ns}.back", f"scoreboard players set @s {ns}.bars 0", f"function {ns}:bars", 'title @s actionbar ""']
        fn["uninstall"] = ["# Run this before the pack is deleted.", f"function {ns}:stop_all", f"schedule clear {ns}:sweep", *(f"bossbar remove {ns}:bars_{k}" for k in range(1, BARS + 1)), f"team remove {ns}.cast",
                           f"scoreboard objectives remove {ns}", *(f"scoreboard objectives remove {ns}.{o}" for o in objectives), *(f"scoreboard objectives remove {x.id}" for x in triggers),
                           f"data remove storage {ns}:saved x", 'tellraw @s "Everybody is back. Now delete the data pack and run /reload."']
        fn["help"] = [f'tellraw @s "Scenes: {", ".join(x.id for x in scenes)}. /function {ns}:play/{scenes[0].id} for yourself, {ns}:near/{scenes[0].id} for everybody around, {ns}:stop to leave."']

    def context(s, x):
        """Where a scene plays: a fixed world, or the marker that stands where it was started."""
        return f"at {s.stage}" if x.here else f"in {x.world} positioned 0.0 0.0 0.0 rotated 0 0"

    # ---------------- one scene
    def scene(s, x):
        ns, fn, me, cam, i = s.ns, s.fn, s.me, s.cam, x.id
        bars, skip = x.raw.get("bars", True), x.raw.get("skip", True)
        pos, rot = x.pos, x.rot
        # ---- ways to start
        reach = num(x.raw.get("radius", 32), i)
        fn[f"play/{i}"] = [f"# For the player who runs it. /execute as NAME at @s run function {ns}:play/{i}", f"execute unless entity @s[type=minecraft:player] run return run tellraw @s \"Run this as a player, or use {ns}:near/{i}\"", f"tag @s add {ns}.new", f"function {ns}:{i}/start"]
        fn[f"near/{i}"] = [f"# One scene together for everybody within {show(reach)} blocks of the place where this runs.", f"tag @a[distance=..{show(reach)},gamemode=!spectator] add {ns}.new", f"function {ns}:{i}/start"]
        fn[f"all/{i}"] = ["# One scene together for the whole server.", f"tag @a add {ns}.new", f"function {ns}:{i}/start"]
        starting = [f"tag @a[tag={ns}.new,tag=mck.scene] remove {ns}.new", f"execute unless entity @a[tag={ns}.new] run return fail"]
        if x.actors and not x.raw.get("share"):
            if x.here:
                starting += ["# The same show is already on here.", f"execute if entity @e[type=minecraft:marker,tag={ns}.stage.{i},distance=..64] run tag @a remove {ns}.new", f"execute unless entity @a[tag={ns}.new] run return fail"]
            else:
                starting += ["# Actors can be seen by everybody. A second showing on the same spot would double them, so it waits for its turn.", f"scoreboard players set #busy {ns} 0",
                             f"execute as @a[tag={ns}.in] if score @s {ns}.f matches {x.number} run scoreboard players set #busy {ns} 1", "# Two lines on purpose: \"return run execute as\" ends after the first of several players.",
                             f"execute if score #busy {ns} matches 1 as @a[tag={ns}.new] run function {ns}:{i}/wait", f"execute if score #busy {ns} matches 1 run return fail"]
        starting += [f"scoreboard players add #next {ns} 1"]
        staying = [a for a in x.actors.values() if a.raw.get("stay")]
        if x.here:
            starting += [f'summon minecraft:marker ~ ~ ~ {{Tags:["{ns}.thing","{ns}.stage","{ns}.stage.{i}","{ns}.new"]}}', f"scoreboard players operation #s {ns} = #next {ns}", f"scoreboard players set #f {ns} {x.number}",
                         f"execute as @e[type=minecraft:marker,tag={ns}.new] rotated ~ 0 run function {ns}:adopt"]
        starting += [f"execute store result score #now {ns} run time query gametime", f"scoreboard players remove #now {ns} 1", f"execute as @a[tag={ns}.new] run function {ns}:{i}/enter", f"scoreboard players set #live {ns} 1"]
        fn[f"{i}/start"] = starting
        ready = f"@a[tag={ns}.wait,tag=!mck.scene,scores={{{ns}.q={x.number},{ns}.w=..0}}]"
        if not x.here: fn[f"{i}/together"] = [f"tag {ready} add {ns}.new", f"tag @a[tag={ns}.new] remove {ns}.wait", f"function {ns}:{i}/start"]
        fn[f"{i}/wait"] = [f"tag @s remove {ns}.new", f"tag @s add {ns}.wait", f"scoreboard players set @s {ns}.q {x.number}", f"scoreboard players set @s {ns}.w 0", f"title @s actionbar {dump(s.text(WAIT_TEXT, color='gray'))}"]
        fn[f"{i}/enter"] = [f"tag @s remove {ns}.new", f"tag @s remove {ns}.back", f"tag @s add {ns}.in", "tag @s add mck.scene", f"scoreboard players operation @s {ns}.s = #next {ns}", f"scoreboard players operation @s {ns}.n = #now {ns}",
                            *(f"scoreboard players set @s {ns}.{o} {v}" for o, v in (("f", x.number), ("t", -1), ("p", 1), ("w", 0), ("k", 0)))]
        began = starts_of(x)
        if "first_join" in began:
            fn[f"{i}/first"] = ["# A new player. Two seconds of patience: his client is still loading the world.", f"scoreboard players set @s {ns}.q {x.number}", f"scoreboard players set @s {ns}.w 3", f"tag @s add {ns}.wait"]
            s.files[f"data/{ns}/advancement/{i}_first.json"] = {"criteria": {"joined": {"trigger": "minecraft:tick", "conditions": {"player": [{"condition": "minecraft:entity_properties", "entity": "this", "predicate": {
                "type_specific": {"type": "minecraft:player", "stats": [{"type": "minecraft:custom", "stat": "minecraft:play_time", "value": {"max": 1200}}]}}}]}}}, "rewards": {"function": f"{ns}:{i}/first"}}
        if near_of(x): fn[f"{i}/arrive"] = [f"tag @a[distance=..{show(near_of(x)[1])},gamemode=!spectator,tag=!{ns}.seen.{i}] add {ns}.new", f"tag @a[tag={ns}.new] add {ns}.seen.{i}", f"function {ns}:{i}/start"]
        if "trigger" in began: fn[f"{i}/asked"] = [f"scoreboard players set @s {i} 0", f"scoreboard players enable @s {i}", f"function {ns}:play/{i}"]
        fn[f"forget/{i}"] = ["# As a player: he may see the first showing again.", f"tag @s remove {ns}.seen.{i}", *([f"advancement revoke @s only {ns}:{i}_first"] if "first_join" in began else [])]

        # ---- the four phases: 1 the own view gets dark, 2 the place loads in the dark, 3 the film, then every viewer goes home alone
        fade = x.fade
        fn[f"{i}/run"] = [f"scoreboard players set #ran {ns} 1", f"execute if score #p {ns} matches 1 run return run function {ns}:{i}/dim", f"execute if score #p {ns} matches 2 run return run function {ns}:{i}/load",
                          f"scoreboard players add #t {ns} 1", *([f"execute as {me} run function {ns}:skip", f"execute unless entity {me} run return run function {ns}:over"] if skip else []),
                          f"execute as {me} run function {ns}:hold"]
        dim = [f"scoreboard players add #w {ns} 1"]
        for k in range(1, fade + 1):
            b, d = (math.ceil(k / fade * BARS) if bars else 0), round(k / fade * FADES)
            dim.append(f"execute if score #w {ns} matches {k} run title {me} actionbar {s.hud(b, d, x.color)}")
            if bars and b != (math.ceil((k - 1) / fade * BARS)): dim += [f"execute if score #w {ns} matches {k} run scoreboard players set {me} {ns}.bars {b}", f"execute if score #w {ns} matches {k} run function {ns}:bars"]
        fn[f"{i}/dim"] = [*dim, f"execute if score #w {ns} matches {fade + 1}.. run function {ns}:{i}/go"]
        if x.raw.get("doubles"):
            fn[f"{i}/double"] = ["# Nobody leaves a double where the camera or an actor passes: a helmet in front of the lens spoils the shot.",
                                 *(f"execute {s.context(x)} positioned {local(p)} if entity @s[distance=..{show(r)}] run return 0" for p, r in s.lanes(x)), f"function {ns}:double"]
        fn[f"{i}/go"] = [f"execute as {me} at @s run function {ns}:save", f"scoreboard players set #p {ns} 2", f"scoreboard players set #w {ns} 0"]
        black = s.hud(BARS if bars else 0, FADES if fade else 0, x.color)
        places = [m for k, m in enumerate(x.shots) if not k or m.far]
        fn[f"{i}/load"] = [f"scoreboard players add #w {ns} 1", f"execute if score #w {ns} matches 1 run title {me} actionbar {black}", f"execute if score #w {ns} matches 30 run title {me} actionbar {black}", f"execute if score #w {ns} matches 60.. run title {me} actionbar {black}",
                           *(f"execute if score #t {ns} matches {m.start - 1} run function {ns}:{i}/load/{k}" for k, m in enumerate(places)),
                           "# Ten seconds and still no ground: give up instead of leaving somebody in the dark.", f"execute if score #w {ns} matches 200.. run return run function {ns}:abort", f"execute if entity {cam} run function {ns}:lock"]
        for k, m in enumerate(places):
            p, (yaw, pitch) = local(m.pos[0]), m.rot[0]
            fn[f"{i}/load/{k}"] = [*([f"execute if score #w {ns} matches 1 as {me} run spectate", f"execute if score #w {ns} matches 1 run kill {cam}"] if k else []),
                                   f"execute unless entity {cam} as {me} run tp @s {p} {spin(yaw)} {show(pitch)}", f"execute unless entity {cam} positioned {p} rotated {spin(yaw)} {show(pitch)} if loaded ~ ~ ~ run function {ns}:cam"]
        # ---- the film, tick by tick
        ticks = [[] for _ in range(x.n)]
        if staying: ticks[0].append(f"execute as @e[type=#{ns}:things,tag={ns}.left.{i}{',distance=..64' if x.here else ''}] at @s run function {ns}:gone")
        s.act(x, ticks)
        last = None
        cuts = {m.start for m in x.shots[1:] if not m.far}
        for t in range(x.n):
            now = f"{local(pos[t])} {spin((rot[t, 0] + 180) % 360 - 180)} {show(rot[t, 1])}"
            if t + 1 in cuts: ticks[t].append(f"data modify entity {cam} teleport_duration set value 0")
            if t - 1 in cuts: ticks[t].append(f"data modify entity {cam} teleport_duration set value {GLIDE}")
            if now != last and t: ticks[t].append(f"tp {cam} {now}")
            last = now
        for m in x.shots[1:]:
            if m.far: ticks[m.start - 1] += [f"scoreboard players set #p {ns} 2", f"scoreboard players set #w {ns} 0"]
        s.words(x, ticks, bars, skip)
        s.effects(x, ticks)
        ticks[-1].append(f"function {ns}:{i}/end")
        for k in range(0, x.n, RATE):
            lines = []
            for t in range(k, min(k + RATE, x.n)):
                many = ticks[t]
                if len(many) > 6:
                    fn[f"{i}/tick/{t}"] = many
                    many = [f"function {ns}:{i}/tick/{t}"]
                lines += [f"execute if score #t {ns} matches {t} run {c}" for c in many]
            if lines:
                fn[f"{i}/second/{k // RATE}"] = lines
                fn[f"{i}/run"].append(f"execute if score #t {ns} matches {k}..{k + RATE - 1} run function {ns}:{i}/second/{k // RATE}")
        fn[f"{i}/run"] += ["# Angles travel as whole steps of 1.4 degrees, except when the ground state changes: then they are exact.",
                           f"scoreboard players operation #odd {ns} = #t {ns}", f"scoreboard players operation #odd {ns} %= #2 {ns}", f"execute if score #odd {ns} matches 1 as {cam} run data modify entity @s OnGround set value 0b"]
        fn[f"{i}/end"] = [f"execute as {me} run function {ns}:leave", f"function {ns}:over"]
        back, hold, shown = [], 5, (0, 0)
        out = x.fade_out
        if out:
            for t in range(hold + out + 1):
                level = min(1, max(0, 1 - (t - hold) / out))
                b, d = math.ceil(level * BARS) if bars else 0, round(level * FADES)
                if (b, d) != shown: back.append(f"execute if score @s {ns}.t matches {t} run title @s actionbar {s.hud(b, d, x.color)}")
                if b != shown[0]: back += [f"execute if score @s {ns}.t matches {t} run scoreboard players set @s {ns}.bars {b}", f"execute if score @s {ns}.t matches {t} run function {ns}:bars"]
                shown = b, d
        fn[f"{i}/back"] = [*back, f"execute if score @s {ns}.t matches {hold + out + 1 if out else 0}.. run tag @s remove {ns}.back"]
        if staying: fn[f"{i}/stay"] = s.stayers(x, staying)
        if x.raw.get("finish"): fn[f"{i}/finish"] = ["# Once for every showing, also when all viewers skipped or left.", *map(s.safe, command_list(x.raw["finish"], f"{i}, finish"))]
        fn[f"check/{i}"] = s.checker(x)

    def lanes(s, x):
        """Points along the ways of the camera and of the actors, with the room they need."""
        out = []
        for way, room in ((x.pos, CLEAR), *((a.pos[a.start:a.stop], max(1.2, a.height * .45)) for a in x.actors.values())):
            last = None
            for p in way:
                if last is None or np.linalg.norm(p - last) >= 1.5: out.append((p - [0, EYES * .5, 0] if way is x.pos else p, room)); last = p
        return out[:240]

    def act(s, x, ticks):
        """Actors: summon, walk, turn, change, leave."""
        ns = s.ns
        for a in x.actors.values():
            tag, where = f"{ns}.a.{a.name}", f"{x.id}/cast/{a.name}"
            who = f"@e[type=minecraft:{'item_display' if a.kind == 'model' else 'mannequin'},tag={tag},tag={ns}.now,limit=1]"
            at = lambda t: f"positioned {local(a.pos[t])} rotated {spin((a.rot[t, 0] + 180) % 360 - 180)} {show(a.rot[t, 1])}"
            if a.kind == "figure":
                s.fn[where] = [f"summon minecraft:mannequin ~ ~ ~ {s.figure(a, tag)}", f"execute as @e[type=minecraft:mannequin,tag={ns}.new] run function {ns}:adopt", f"team join {ns}.cast {who}"]
                ticks[a.start].append(f"execute {at(a.start)} run function {ns}:{where}")
                for t, what, v in a.events:
                    ticks[t].append(f"data modify entity {who} pose set value {v}" if what == "pose" else f"item replace entity {who} weapon.mainhand with {v or 'minecraft:air'}")
            else:
                for t, clip in a.clips:
                    film = s.film(a, clip)
                    s.fn[f"{where}/{clip}"] = [f"execute as @e[type=minecraft:item_display,tag={tag},tag={ns}.now] at @s run function {ns}:gone", f"function {ns}_m:film/{film}/start",
                                               f"execute as @e[type=minecraft:item_display,tag={ns}_m.root,tag=!{ns}.thing,distance=..1] run function {ns}:{where}"]
                    s.fn[where] = [f"tag @s add {ns}.thing", f"tag @s add {ns}.model", f"tag @s add {ns}.now", f"tag @s add {tag}", f"scoreboard players operation @s {ns}.s = #s {ns}", f"scoreboard players operation @s {ns}.f = #f {ns}",
                                   f"data modify entity @s teleport_duration set value {GLIDE}", f"execute on passengers run data modify entity @s teleport_duration set value {GLIDE}"]
                    ticks[t].append(f"execute {at(t)} run function {ns}:{where}/{clip}")
            for t in range(a.start + 1, a.stop):
                moved, turned = np.abs(a.pos[t] - a.pos[t - 1]).max() > 1e-4, np.abs(a.rot[t] - a.rot[t - 1]).max() > .05
                if not moved and not turned: continue
                angle = f"{spin((a.rot[t, 0] + 180) % 360 - 180)} {show(a.rot[t, 1])}"
                ticks[t].append(f"tp {who} {local(a.pos[t])} {angle}")
                if a.kind == "model" and turned: ticks[t].append(f"execute as {who} on passengers run rotate @s {angle}")
            if a.stop < x.n: ticks[a.stop].append(f"execute as {who} at @s run function {ns}:gone")

    def stayers(s, x, staying):
        """Puts an actor to his last place once more when the scene is over, also when everybody skipped. He stays until the next
        showing, stop_all, or for a model /reload."""
        ns, out = s.ns, ["# Actors with \"stay\": they stand here after the scene."]
        for a in staying:
            at, mark = f"positioned {local(a.pos[-1])} rotated {spin((a.rot[-1, 0] + 180) % 360 - 180)} {show(a.rot[-1, 1])}", f"{x.id}/stay/{a.name}"
            tags = [f"tag @s add {ns}.left", f"tag @s add {ns}.left.{x.id}", f"tag @s add {ns}.a.{a.name}"]
            if a.kind == "model":
                rest = a.clips[-1][1]
                if not a.rig.clips[rest]["loop"]: raise Problem(f"{x.id}, actor {a.name}: he can only \"stay\" with a looping clip at the end, for example \"idle\"")
                out += [f"execute {at} run function {ns}_m:film/{s.film(a, rest)}/start", f"execute {at} as @e[type=minecraft:item_display,tag={ns}_m.root,tag=!{ns}.thing,tag=!{ns}.old,tag=!{ns}.left,distance=..1] run function {ns}:{mark}"]
                s.fn[mark] = [f"tag @s add {ns}.model", *tags]
            else:
                last = {what: v for _, what, v in a.events}
                kept = Actor(a.name, {**a.raw, **last}, a.kind, a.start, a.stop)
                out += [f"execute {at} run summon minecraft:mannequin ~ ~ ~ {s.figure(kept, f'{ns}.a.{a.name}')}", f"execute {at} as @e[type=minecraft:mannequin,tag={ns}.new,distance=..1] run function {ns}:{mark}"]
                s.fn[mark] = [f"tag @s remove {ns}.new", f"tag @s remove {ns}.now", f"tag @s remove {ns}.thing", "rotate @s ~ ~", f"team join {ns}.cast @s", *tags]
        return out

    def figure(s, a, tag):
        """SNBT of a mannequin."""
        ns, raw = s.ns, a.raw
        out = [f'Tags:["{ns}.thing","{ns}.now","{ns}.new","{tag}"]', "Invulnerable:1b,Silent:1b,NoGravity:1b,immovable:1b,hide_description:1b"]
        skin = raw.get("skin")
        if skin and str(skin).endswith(".png"):
            path = s.spec.folder / skin
            if not path.is_file(): raise Problem(f"actor {a.name}: the skin {skin} was not found next to the JSON file")
            s.assets[f"assets/{ns}/textures/entity/{a.name}.png"] = path.read_bytes()
            out.append(f'profile:{{texture:"{ns}:entity/{a.name}",model:"{"slim" if raw.get("slim") else "wide"}"}}')
        elif skin and ":" in str(skin): out.append(f'profile:{{texture:"{skin}",model:"{"slim" if raw.get("slim") else "wide"}"}}')
        elif skin: out.append(f'profile:{{name:"{skin}"}}')
        if raw.get("name"): out.append(f"CustomName:{dump(s.text(raw['name']))},CustomNameVisible:1b")
        if raw.get("pose", "standing") != "standing": out.append(f'pose:"{raw["pose"]}"')
        worn = {**{k: v for k, v in (("mainhand", raw.get("hold")), ("offhand", raw.get("offhand"))) if v}, **(raw.get("wear") or {})}
        if worn:
            bad = next((k for k in worn if k not in ("mainhand", "offhand", "head", "chest", "legs", "feet")), None)
            if bad: raise Problem(f"actor {a.name}: \"wear\" knows head, chest, legs and feet, not {bad}")
            out.append("equipment:{" + ",".join(f"{k}:{item(v)}" for k, v in worn.items()) + "}")
        return "{" + ",".join(out) + "}"

    def film(s, a, clip):
        import clip_pack
        fid = re.sub(r"[^a-z0-9_]+", "_", f"{a.path.stem}_{clip}".lower())
        if fid not in s.films: s.films[fid] = clip_pack.Film(a.rig, clip, fid, light=a.raw.get("light"))
        return fid

    def words(s, x, ticks, bars, skip):
        """Darkness, bars and captions share one line above the hotbar; titles have their own."""
        ns, me = s.ns, s.me
        hint = s.text(SKIP_TEXT, color="gray")
        hint["with"] = [{"keybind": "key.sneak"}]
        said, sent, blank = None, -99, True
        for t in range(x.n):
            cap = next((c for c in reversed(x.captions) if c[0] <= t < c[1]), None)
            words, mark = [], None
            if cap:
                words = [*([s.text(cap[3], color="#F2B134"), {"text": ": ", "color": "#F2B134"}] if cap[3] else []), s.text(cap[2], color=cap[4])]
                mark = cap[0], plain(cap[2])
            elif skip and x.fade + 4 <= t < x.fade + 64 and not any(c[0] < x.fade + 64 for c in x.captions):
                words, mark = [hint], "skip"
            state = int(x.level[t]), mark
            quiet = not state[0] and not words and not bars
            if state != said or (t - sent >= 30 and not quiet):
                if not (quiet and blank): ticks[t].append(f"title {me} actionbar {s.hud(BARS if bars else 0, state[0], x.color, words)}")
                said, sent, blank = state, t, quiet
        for t, n, c in x.titles:
            edge = min(10, n // 3)
            ticks[t] += [f"title {me} times {edge} {n - 2 * edge} {edge}", f"title {me} subtitle {dump(s.text(c['sub'], color=c.get('sub_color', 'white'))) if c.get('sub') else dump('')}",
                         f"title {me} title {dump(s.text(c.get('text', ''), color=c.get('color', 'white')))}"]

    def effects(s, x, ticks):
        """Sounds and particles for the viewers only, commands for everybody."""
        ns, me = s.ns, s.me
        starts = [m.start for m in x.shots]
        spot = lambda p, t, where: local(x.actors[p].pos[t] + [0, x.actors[p].height / 2, 0]) if isinstance(p, str) and p in x.actors else local(point(p, where))
        ids = []
        for c in x.raw.get("sounds", ()):
            where = f"{x.id}, sounds"
            only(c, ("at", "sound", "volume", "pitch", "pos"), where)
            if "sound" not in c: raise Problem(f"{where}: \"sound\" is missing, for example \"minecraft:block.bell.use\"")
            t, end = when(c.get("at", 0), starts, where, x.n), f"{show(c.get('volume', 1))} {show(c.get('pitch', 1))}"
            if not .5 <= float(c.get("pitch", 1)) <= 2: raise Problem(f"{where}: \"pitch\" is a number from 0.5 to 2")
            ids.append(c["sound"])
            ticks[t].append(f"playsound {c['sound']} master {me} {spot(c['pos'], t, where)} {end}" if "pos" in c else f"execute as {me} at @s run playsound {c['sound']} master @s ~ ~ ~ {end}")
        if ids: s.fn[f"{x.id}/quiet"] = ["# Whoever leaves early takes no sound with him."] + [f"stopsound @s master {n}" for n in dict.fromkeys(ids)]
        for c in x.raw.get("particles", ()):
            where = f"{x.id}, particles"
            only(c, ("at", "for", "every", "particle", "pos", "spread", "count", "speed"), where)
            if "particle" not in c or "pos" not in c: raise Problem(f"{where}: \"particle\" and \"pos\" are needed")
            t, n, every = when(c.get("at", 0), starts, where, x.n), round(num(c.get("for", 0), where) * RATE), max(1, round(num(c.get("every", .1), where) * RATE))
            spread = c.get("spread", .3)
            spread = spread if isinstance(spread, list) else [spread] * 3
            for k in range(t, min(x.n, t + max(1, n)), every):
                ticks[k].append(f"particle {c['particle']} {spot(c['pos'], k, where)} {' '.join(map(show, spread))} {show(c.get('speed', 0))} {int(c.get('count', 5))} force {me}")
        for c in x.raw.get("commands", ()):
            where = f"{x.id}, commands"
            only(c, ("at", "run", "as"), where)
            t = when(c.get("at", 0), starts, where, x.n)
            if c.get("as", "server") not in ("server", "viewer"): raise Problem(f"{where}: \"as\" is \"server\" or \"viewer\"")
            for line in command_list(c.get("run"), where): ticks[t].append(f"execute as {me} at @s run {s.safe(line)}" if c.get("as") == "viewer" else s.safe(line))

    def safe(s, line):
        """The line itself, or for a command that is not vanilla a call that hands it over as text. Functions are read before the
        plugins start, and one unknown command makes the server drop the whole file. A macro line is read only when it runs."""
        if command_word(line) in VANILLA: return line
        s.fn["plugin"] = ["# Runs one command of a plugin. As a macro line it is read when it runs, so the pack loads without the plugin too.", "$$(run)"]
        return f"function {s.ns}:plugin {{run:{dump(line)}}}"

    def checker(s, x):
        """A function that flies the path in the real world and names the seconds inside blocks."""
        ns, inside = s.ns, x.pos
        out = [f"# As a player near the place: {x.id}, every quarter of a second of the flight.", f"scoreboard players set #bad {ns} 0"]
        lead = "execute positioned ~ ~ ~ rotated ~ 0" if x.here else f"execute {s.context(x)}"
        body = []
        for t in range(0, x.n, 5):
            at = " ".join(f"{v:.1f}" for v in inside[t])
            body.append(f"execute positioned {local(inside[t])} unless loaded ~ ~ ~ run scoreboard players set #far {ns} 1")
            body.append(f"execute positioned {local(inside[t])} if loaded ~ ~ ~ unless block ~ ~ ~ #{ns}:clear run function {ns}:check/{x.id}/bad {{second:\"{t / RATE:g}\",place:\"{at}\"}}")
        s.fn[f"check/{x.id}/path"] = body
        s.fn[f"check/{x.id}/bad"] = [f"scoreboard players add #bad {ns} 1", f"$execute if score #bad {ns} matches ..12 run tellraw @s \"{x.id}: at second $(second) the camera is inside a block ($(place))\""]
        return out + [f"scoreboard players set #far {ns} 0", f"{lead} run function {ns}:check/{x.id}/path", f'execute if score #far {ns} matches 1 run tellraw @s "{x.id}: parts of the path are not loaded. Go there and run this again."',
                      f'execute if score #bad {ns} matches 0 run tellraw @s "{x.id}: the camera touches no block."']


def item(v):
    """SNBT of an item written like in a /give command."""
    m = re.fullmatch(r"([a-z0-9_.:/-]+)(\[.*\])?", v, re.S)
    if not m: raise Problem(f"an item is written like \"minecraft:lantern\", not {v!r}")
    if not m[2]: return f'{{id:"{m[1]}",count:1}}'
    parts, depth, quoted, cur = [], 0, "", ""                    # a=1,b={...} to "minecraft:a":1,"minecraft:b":{...}
    for ch in m[2][1:-1]:
        if quoted: quoted = "" if ch == quoted else quoted
        elif ch in "\"'": quoted = ch
        elif ch in "[{": depth += 1
        elif ch in "]}": depth -= 1
        if ch == "," and not depth and not quoted: parts.append(cur); cur = ""
        else: cur += ch
    pairs = [p.split("=", 1) for p in [*parts, cur] if p.strip()]
    return f'{{id:"{m[1]}",count:1,components:{{{",".join(chr(34) + (k.strip() if ":" in k else "minecraft:" + k.strip()) + chr(34) + ":" + v for k, v in pairs)}}}}}'


def command_list(v, where):
    lines = [v] if isinstance(v, str) else v
    if not isinstance(lines, list) or not all(isinstance(c, str) and c.strip() for c in lines): raise Problem(f"{where}: a command in quotes is needed, for example \"time set night\"")
    if any("\n" in c.strip() for c in lines): raise Problem(f"{where}: one command for each pair of quotes. Several commands are a list: [\"...\", \"...\"]")
    return [c.strip().removeprefix("/") for c in lines]


def command_word(line):
    """The first word of the command that is really run: behind "execute ... run" and "return run"."""
    while True:
        word, _, rest = line.strip().partition(" ")
        if word not in ("execute", "return"): return word
        depth, quote, skip, at = 0, "", False, None
        for k, ch in enumerate(rest):                            # " run " inside a selector, NBT or a text is no command
            if skip: skip = False
            elif quote: skip, quote = ch == "\\", "" if ch == quote else quote
            elif ch in "\"'": quote = ch
            elif ch in "[{": depth += 1
            elif ch in "]}": depth -= 1
            elif not depth and rest.startswith("run ", k) and (not k or rest[k - 1] == " "):
                at = k
                break
        if at is None: return word
        line = rest[at + 4:]


def starts_of(x):
    v = x.raw.get("start", [])
    v = v if isinstance(v, list) else [v]
    for w in v:
        if isinstance(w, dict): only(w, ("near", "radius", "yaw"), f"{x.id}, start")
        elif w not in ("first_join", "trigger"): raise Problem(f"{x.id}: \"start\" is \"first_join\", \"trigger\" (players type /trigger {x.id}) or {{\"near\": [x, y, z], \"radius\": 8}}")
        if w == "first_join" and x.here: raise Problem(f"{x.id}: a tour for new players needs fixed places: leave out \"place\": \"here\"")
    return [w for w in v if isinstance(w, str)]


def near_of(x):
    v = x.raw.get("start", [])
    d = next((w for w in (v if isinstance(v, list) else [v]) if isinstance(w, dict)), None)
    return d and (point(d.get("near"), f"{x.id}, start"), num(d.get("radius", 8), f"{x.id}, start"), num(d.get("yaw", 0), f"{x.id}, start"))


def place_of(x):
    v = x.raw["leave_at"]
    if not isinstance(v, list) or len(v) not in (3, 5): raise Problem(f"{x.id}: \"leave_at\" is [x, y, z] or [x, y, z, yaw, pitch]")
    yaw, pitch = (num(a, x.id) for a in v[3:]) if len(v) == 5 else (0, 0)
    return f"{local(point(v[:3], x.id))} {spin(yaw)} {show(pitch)}"


# ================================================================ putting it together
def build(source, folder=None):
    """JSON file, dict or Spec to Packs. The resource pack brings fades, bars, models and skins; everything else works without it."""
    spec = source if isinstance(source, Spec) else read(source, folder)
    ns, w = spec.ns, Writer(spec)
    for x in spec.scenes: w.scene(x)
    w.common()
    resources, merged = {"pack.mcmeta": {"pack": {"description": f"Screens and actors of {ns}", **mc_versions.drawn("resource")}}}, []
    if w.films:
        import clip_pack
        packs = clip_pack.build(list(w.films.values()), f"{ns}_m", shader=bool(spec.raw.get("models_shader")))
        resources.update({k: v for k, v in packs.resources.items() if k != "pack.mcmeta"})
        w.files.update({k: v for k, v in packs.data.items() if k != "pack.mcmeta" and "/tags/function/" not in k})
        merged = [f"{ns}_m"]
    for name, lines in w.fn.items(): w.files[f"data/{ns}/function/{name}.mcfunction"] = "\n".join(lines) + "\n"
    w.files[f"data/{ns}/tags/block/clear.json"] = {"values": ["#minecraft:air", "minecraft:light", "minecraft:structure_void", "minecraft:vine", "#minecraft:flowers", "minecraft:short_grass", "minecraft:tall_grass", "minecraft:fern", "minecraft:leaf_litter", "minecraft:pink_petals"]}
    for kind in ("load", "tick"): w.files[f"data/minecraft/tags/function/{kind}.json"] = {"values": [f"{n}:{kind}" for n in (*merged, ns)]}
    resources.update(w.screen.files)
    resources.update(w.assets)
    tables = {"en_us": dict(w.screen.words)}
    for key, texts in w.lang.items():
        for code, text in texts.items(): tables.setdefault(LANGUAGES.get(code, code), {})[key] = text
    for code, table in tables.items(): resources[f"assets/{ns}/lang/{code}.json"] = table
    if not (w.films or w.assets or any(x.fade or x.fade_out or x.raw.get("bars", True) or x.level.any() for x in spec.scenes) or any(v not in (SKIP_TEXT, WAIT_TEXT) for v in w.lang.values())): resources = {}
    return Packs(w.files, resources, [describe(x) for x in spec.scenes], spec)


def describe(x):
    rows = []
    for k, m in enumerate(x.shots, 1):
        way = float(np.linalg.norm(np.diff(m.pos, axis=0), axis=1).sum())
        rows.append(f"  {k}. {m.start / RATE:6.2f} s  {m.name:<9} {m.n / RATE:4.1f} s  {way:5.1f} blocks  turns {float(np.abs(np.diff(m.rot[:, 0])).sum()):4.0f}")
    return dict(id=x.id, seconds=x.n / RATE, rows=rows, notes=x.notes)


def corner(m):
    """World position of the lowest north-west corner of a map file."""
    return np.array([m.x0, getattr(m, "y0", 0), m.z0], float)


class Sight:
    """A map file as the camera sees it. The same blocks are asked many times, so the lists are made once."""

    def __init__(s, m):
        import map_builder as mb
        names = [mb.parse(p)[0] if i else "air" for i, p in enumerate(m.palette)]
        s.m, s.low = m, corner(m)
        s.full = np.array([i > 0 and (mb.is_full(n) or n.endswith("_leaves")) for i, n in enumerate(names)])
        s.wall = np.array([i > 0 and mb.is_full(n) for i, n in enumerate(names)])
        s.near = s.full | np.array([n.endswith(("grass", "fern", "bush", "vine", "wheat", "roots", "sapling", "cane", "leaves", "bars", "fence", "wall")) for n in names])
        s.seen = np.array([i > 0 and not n.endswith(("air", "light", "void", "barrier")) for i, n in enumerate(names)])

    def at(s, p, kind):
        c = np.floor(p - s.low).astype(int)
        ok = ((c >= 0) & (c < (s.m.w, s.m.h, s.m.d))).all(-1)
        out = np.zeros(p.shape[:-1], bool)
        out[ok] = kind[s.m.a[c[ok, 1], c[ok, 2], c[ok, 0]]]
        return out

    def sky(s, pos, rot, far=110):
        """For every camera given: the share of the picture between the bars that is nothing but sky, and the share filled by
        something closer than six blocks."""
        across, up = np.meshgrid(np.linspace(-.94, .94, 13) * 16 / 9, np.linspace(-.8, .8, 9))
        k, f = math.tan(math.radians(35)), np.array([facing(*r) for r in rot])
        right = np.stack([-f[:, 2], 0 * f[:, 0], f[:, 0]], 1)
        right /= np.maximum(1e-6, np.linalg.norm(right, axis=1))[:, None]
        rays = f[:, None] + right[:, None] * (across.ravel() * k)[None, :, None] + np.cross(right, f)[:, None] * (up.ravel() * k)[None, :, None]
        rays /= np.linalg.norm(rays, axis=2)[..., None]
        hit, close = np.zeros(rays.shape[:2], bool), 0
        for d in np.concatenate([np.arange(.5, 30, .8), np.arange(30, far, 1.6)]):
            hit |= s.at(pos[:, None] + rays * d, s.seen)
            if d < 6: close = hit.mean(1)
        return 1 - hit.mean(1), close


SIGHTS = {}


def sight(m):
    """One Sight for a map, as long as its blocks stay the same object."""
    if SIGHTS.get("of") is not m.a: SIGHTS.update(of=m.a, sight=Sight(m))
    SIGHTS["sight"].m, SIGHTS["sight"].low = m, corner(m)
    return SIGHTS["sight"]


EMPTY = .72                    # from this share of sky on a picture looks empty


def look_at_map(x, m):
    """What a map file can tell: camera inside blocks, view blocked, nothing but sky."""
    pos, rot, notes, eye = x.pos, x.rot, [], sight(m)
    for k, s in enumerate(x.shots, 1):
        here, angle = pos[s.start:s.start + s.n], rot[s.start:s.start + s.n]
        view = np.array([facing(*r) for r in angle])
        inside = np.nonzero(eye.at(here, eye.full))[0]
        if len(inside): notes.append(f"shot {k} flies through blocks at second {(s.start + inside[0]) / RATE:g} ({' '.join(f'{v:.0f}' for v in here[inside[0]])})")
        shut = np.zeros(s.n, bool)
        for d in (.3, .6, 1.0, 1.4): shut |= eye.at(here + view * d, eye.near)
        shut[inside] = False
        if shut.mean() > .15: notes.append(f"shot {k} has a block right in front of the lens for {shut.sum() / RATE:.1f} s, from second {(s.start + np.argmax(shut)) / RATE:g}")
        empty = eye.sky(here[::10], angle[::10])[0] > EMPTY
        if empty.sum() >= 3: notes.append(f"shot {k} shows almost only sky for {empty.sum() / 2:.1f} s, from second {(s.start + 10 * np.argmax(empty)) / RATE:g}. Go higher and look down, or change the side")
    return notes


def verdict(shot, m):
    """How bad a move is on a map, and the reasons why it must not be used."""
    x = read_scene("look", 1, {"shots": [shot]}, Path("."))
    s, target, size = x.shots[0], np.array(shot["target"], float), shot["size"]
    why = [re.sub(r"^shot 1 (.*?)(?:\. Go higher.*)?$", r"\1", n) for n in look_at_map(x, m)]
    if s.name != "dolly":
        hidden = blocked(x, m, target, size)
        if hidden > .3: why.append(f"something stands in front of the target for {hidden:.0%} of the time")
    else: hidden = 0
    sky, close = sight(m).sky(s.pos[::12], s.rot[::12])
    return 100 * len(why) + 40 * hidden + 30 * float(np.maximum(0, sky - .35).mean()) + 25 * max(0, float(sky[-1]) - .5) + 60 * float(np.maximum(0, close - .15).mean()), why


def propose(target, size, moves=None, m=None, world="minecraft:overworld", ns="scenes", sid="look"):
    """A working scene around a target. With a map every move takes the side, height and distance from which the thing is seen best.
    A move that finds no clear way is left out. Returns the file and what the user should know."""
    names, shots, tried, said = list(moves or ("reveal", "orbit", "approach")), [], [], []
    for k in names:
        if k not in MOVES: raise Problem(f"unknown move {k!r}. There are {', '.join(MOVES)}")

    def best(kind):
        found = None
        for angle in range(0, 360, 30):
            for lift, wide in ((0, 1), (.3, 1), (.3, 1.25)) if kind != "dolly" else ((0, 1),):
                shot = {"move": kind, "target": [float(v) for v in target], "size": float(size), "side": angle}
                if lift: shot["height"] = round(size * lift, 1)
                if wide != 1: shot["distance"] = wide
                bad, why = verdict(shot, m)
                bad += 4 * sum(abs(nearest(angle, a) - angle) < 45 for a in tried) + 3 * (lift > 0) + 2 * (wide > 1)
                if found is None or bad < found[0]: found = bad, shot, why
        return found
    for k, kind in enumerate(names):
        if m is None:
            shots.append({"move": kind, "target": [float(v) for v in target], "size": float(size), "side": (20, 335, 0, 45, 315)[k % 5]})
            continue
        bad, shot, why = best(kind)
        if why:
            said.append(f"\"{kind}\" is left out: from every side {'it ' if why[0].startswith(('flies', 'has', 'shows')) else ''}{why[0]}"
                        + (". A dolly needs a street: --target = its middle at the ground, --size = its length" if kind == "dolly" else ""))
            continue
        shots.append(shot); tried.append(shot["side"])
    if not shots:                                                # nothing of the wish list works: offer what does
        for kind in (n for n in MOVES if n not in names and n != "dolly"):
            bad, shot, why = best(kind)
            if not why: shots.append(shot); tried.append(shot["side"]); said.append(f"\"{kind}\" works here and takes its place")
        if not shots: raise Problem("no move finds a clear way around this target. " + "; ".join(said) + ". Is --target the middle of the thing and --map-at right? Otherwise write \"path\" points of your own")
    return {"namespace": ns, "scenes": {sid: {"world": world, "start": "trigger", "shots": shots, "titles": [{"at": 1, "text": "Name of the place", "for": 3}]}}}, said


def staged(x, at, yaw=0.0):
    """A copy of a scene with "place": "here", as it looks when it is started at a place of the map. For pictures and checks."""
    import copy
    a = math.radians(yaw)
    turn = lambda p: np.stack([p[:, 0] * math.cos(a) - p[:, 2] * math.sin(a), p[:, 1], p[:, 0] * math.sin(a) + p[:, 2] * math.cos(a)], 1) + at
    y = copy.copy(x)
    y.here, y.shots, y.actors = False, [copy.copy(m) for m in x.shots], {k: copy.copy(v) for k, v in x.actors.items()}
    for m in (*y.shots, *y.actors.values()): m.pos, m.rot = turn(m.pos), m.rot + [yaw, 0]
    for m in y.shots:
        if m.goal: m.goal = turn(m.goal[0][None])[0], *m.goal[1:]
    return y


def blocked(x, m, target, size):
    """Share of the flight during which the target cannot be seen."""
    eye, pos, miss = sight(m), x.pos[::5], 0
    for p in pos:
        d = target - p
        far = np.linalg.norm(d)
        miss += eye.at(p + d / far * np.arange(1, max(2, far - size * .55), .5)[:, None], eye.wall).any()
    return miss / len(pos)


def load_map(path, at=None):
    import map_builder as mb
    if not Path(path).is_file(): raise Problem(f"the map {path} does not exist")
    m = mb.load_schem(path)
    if at: m.x0, m.y0, m.z0 = at
    return m


def zipped(files):
    import clip_pack
    return clip_pack.zipped(files)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    p = {n: sub.add_parser(n) for n in ("moves", "check", "preview", "pack")}
    p["moves"].add_argument("out", type=Path)
    p["moves"].add_argument("--target", nargs=3, type=float, required=True, metavar=("X", "Y", "Z"), help="middle of the thing")
    p["moves"].add_argument("--size", type=float, required=True, help="its largest side in blocks")
    p["moves"].add_argument("--moves", default="reveal,orbit,approach", help=", ".join(MOVES))
    p["moves"].add_argument("--world", default="minecraft:overworld")
    p["moves"].add_argument("--name", default="look", help="id of the scene")
    p["check"].add_argument("scene", type=Path)
    p["preview"].add_argument("out", type=Path); p["preview"].add_argument("scene", type=Path)
    p["preview"].add_argument("--scene", dest="only")
    p["preview"].add_argument("--frames", type=int, default=9)
    p["preview"].add_argument("--gui", type=int, default=4, choices=(1, 2, 3, 4), help="GUI scale of the player in a Full HD window, for the size of titles and bars. 4 is what Auto gives there")
    p["preview"].add_argument("--tint", default="", help="biome colours of the map: grass=#A7CE72,leaf=#7FB069,water=#5DB7EF")
    p["pack"].add_argument("out", type=Path); p["pack"].add_argument("scene", type=Path)
    p["pack"].add_argument("--folders", action="store_true", help="folders instead of zip files")
    p["pack"].add_argument("--names", choices=("auto", "plain", "keep"), default="auto", help="inner names of the pack: auto keeps those of a pack that is there already, plain writes the new ones, keep the old ones")
    for n in ("moves", "check", "preview"):
        p[n].add_argument("--map", help=".schem file of the place")
        p[n].add_argument("--map-at", nargs=3, type=int, metavar=("X", "Y", "Z"), help="world position of its lowest north-west corner")
        if n != "moves": p[n].add_argument("--stage", nargs=4, type=float, metavar=("X", "Y", "Z", "YAW"), help="where a scene with \"place\": \"here\" is started, for the picture")
    a = ap.parse_args(argv)
    try:
        m = load_map(a.map, a.map_at) if getattr(a, "map", None) else None
        if a.do == "moves":
            spec, said = propose(a.target, a.size, [k.strip() for k in a.moves.split(",") if k.strip()], m, a.world, sid=a.name)
            read(spec)
            a.out.write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"{a.out}: {len(spec['scenes'][a.name]['shots'])} shots. Next: cutscene_kit.py preview look.jpg {a.out}{f' --map {a.map}' if a.map else ''}")
            for n in said: print(f"  ! {n}")
            if m is None: print("  ! no --map was given, so nobody has looked whether something stands in the way. In the game: /function scenes:check/" + a.name)
            return 0
        if a.do == "pack":
            packs = build(a.scene)
            for r in packs.report: tell(r)
            a.out.mkdir(parents=True, exist_ok=True)
            ns = packs.spec.ns
            data, resources = names_kit.export("cutscene", ns, packs.data, packs.resources, a.out / f"{ns}-datapack{'' if a.folders else '.zip'}", a.names, {f"{ns}_m": "clip"})
            for kind, files in (("datapack", data), ("resourcepack", resources)):
                target = a.out / f"{packs.spec.ns}-{kind}"
                if not files:
                    print("no resource pack needed")
                    continue
                if a.folders:
                    for name, body in files.items():
                        f = target / name
                        f.parent.mkdir(parents=True, exist_ok=True)
                        f.write_bytes(body if isinstance(body, bytes) else body.encode() if isinstance(body, str) else json.dumps(body, ensure_ascii=False, indent=1).encode())
                else: Path(f"{target}.zip").write_bytes(zipped(files))
                print(f"{target}{'' if a.folders else '.zip'}")
            return 0
        spec = read(a.scene)
        if a.do == "check": build(spec)
        if a.stage: spec.scenes = [staged(x, np.array(a.stage[:3]), a.stage[3]) if x.here else x for x in spec.scenes]
        for x in spec.scenes:
            starts_of(x)
            if m is not None and not x.here: x.notes += look_at_map(x, m)
            if a.do == "check" or x.id == (a.only or spec.scenes[0].id): tell(describe(x))
        if a.do == "preview":
            import cutscene_preview
            x = next((x for x in spec.scenes if x.id == (a.only or spec.scenes[0].id)), None)
            if x is None: raise Problem(f"there is no scene {a.only}. The file has {', '.join(y.id for y in spec.scenes)}")
            cutscene_preview.sheet(x, a.out, m, a.frames, dict(v.split("=") for v in a.tint.split(",") if v), folder=a.scene.parent, gui=a.gui)
            if m is None: print("  ! without --map there are no blocks in the picture" + ("; the grey boxes stand for the targets, except where an actor stands" if any(s.goal for s in x.shots) else ""))
            print(a.out)
        return 0
    except Problem as e:
        print(f"cutscene: {e}", file=sys.stderr)
        return 1


def tell(r):
    print(f"{r['id']}: {r['seconds']:g} s")
    print("\n".join(r["rows"]))
    for n in dict.fromkeys(r["notes"]): print(f"  ! {n}")


if __name__ == "__main__":
    raise SystemExit(main())
