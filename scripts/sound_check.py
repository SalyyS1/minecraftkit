#!/usr/bin/env python3
"""Measure the sounds of a scene, for everybody who cannot listen to them: names, length, loudness, brightness, timing.

    python3 -B scripts/sound_check.py FILE_OR_FOLDER... [--client FOLDER] [--fetch FOLDER] [--table] [--json OUT.json]

Reads data packs (folder or zip), .mcfunction, effects.json of kill effects, cutscene and sky JSON, scene.json of a project,
boss data, weapon settings and Python files that hold such settings. Every other JSON file is searched for sounds as well.

The names are compared with the sound list of the 1.21.11 client on this computer (MCKit's test client, .minecraft, or --client).
The files of the sounds stay where they are: this kit holds none. A client without sounds still gives the names; --fetch FOLDER
then loads the few files that are needed from Mojang into a folder of yours. Without a client, data/sound-names-1.21.11.json
(names only) is used if it is there. --write-names FILE makes such a table.

What a listener gets: volume below 1 is quieter, above 1 it is not louder, it only reaches further: 16 blocks times the volume.
Pitch 0.5 plays at half speed, so the sound lasts twice as long. Exit code 1: a name does not exist or a file cannot be read.
"""
from __future__ import annotations

import argparse
import ast
import difflib
import io
import json
import math
import re
import shutil
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

NAMES = HERE.parent / "data" / "sound-names-1.21.11.json"
INDEX = "29"                      # the asset index of 1.21.11
RATE = 48000
HOP = RATE // 100                 # loudness is looked at every 10 ms
RANGE = 16                        # blocks a sound carries at volume 1, unless the sound list says something else
NEAR = {"kill": 4, "boss": 6}     # blocks between the listener and the scene
BOSS_VOLUME = 2.5                 # BossStage plays every hit with it
LIMIT = 6.0                       # dB between neighbours
HIT = 6.0                         # dB more for a sound on a visible hit: it may stand out
UNEVEN = 10.0                     # dB between the files of one name; the game picks one of them by chance
LATE = 0.15                       # seconds a hit may be heard after it was seen
TAIL = 1.0                        # seconds a sound may ring on after its scene
FAR = 32                          # blocks; more than this wakes the neighbours
NAME = re.compile(r"(?:[a-z0-9_.-]+:)?[a-z0-9_/-]+(?:\.[a-z0-9_/-]+)+")
PLAYED = re.compile(r"playsound\s+([a-z0-9_.:/-]+)(?:\s+(?:master|music|record|weather|block|hostile|neutral|player|ambient|voice|ui)\s+(@\w(?:\[[^\]]*\])?|\w+)"
                    r"(?:\s+([~^\d.-]+)\s+([~^\d.-]+)\s+([~^\d.-]+)(?:\s+([\d.]+)(?:\s+([\d.]+))?)?)?)?")


@dataclass
class Cue:
    sound: str
    at: float | None = None       # seconds in the scene; None: not known
    volume: float = 1.0
    pitch: float = 1.0
    away: float = 0.0             # blocks between the listener and the sound
    every: float = 0.0            # repeated after so many seconds
    loop: bool = False            # music or a background loop of the game
    alone: bool = False           # only played for the viewers, so nobody else can be disturbed

    @property
    def id(s): return s.sound.removeprefix("minecraft:")


@dataclass
class Scene:
    name: str
    cues: list
    length: float | None = None
    marks: list = field(default_factory=list)      # (second, what is seen there, until when a sound still fits)


# ================================================================ reading
def number(v, default):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def cue(d, at=None, **more):
    return Cue(str(d["sound"]), at, number(d.get("volume"), 1.0), number(d.get("pitch"), 1.0), **more)


def mark(at, what, lasts=0.0):
    return at, what, at + lasts


def movement(path, clip="kill"):
    """Moments in which much of a model stops at once: a jaw shuts, a sword sticks, a door slams."""
    from clip_pack import RATE as TICKS, Rig
    rig = Rig(path)
    if clip not in rig.clips: return [], None
    c = rig.clips[clip]
    poses, total = rig.poses(c), None
    for u, bone in rig.bones.items():
        if not bone.cubes: continue
        ends = [(np.array(q["from"], float), np.array(q["to"], float)) for q in bone.cubes]
        middle = np.mean([(a + b) / 2 - bone.origin for a, b in ends], 0)
        face = sum(np.prod(np.sort(np.abs(b - a))[1:]) for a, b in ends)
        at = np.array([p + M @ middle for M, _, p in poses[u]])
        size = np.array([abs(np.linalg.det(M)) ** (1 / 3) for M, _, _ in poses[u]])
        speed = np.linalg.norm(np.diff(at, axis=0), axis=1)
        speed[(size[1:] < .05) | (size[:-1] < .05)] = 0                   # what is too small to see does not stop
        stop = np.maximum(0, speed - np.append(speed[1:], 0)) * math.sqrt(face) * size[1:]
        stop[:-1][size[2:] < .05] = 0                                     # and what vanishes was not stopped by anything
        total = stop if total is None else total + stop
    if total is None or not total.max(): return [], c["length"]
    peak = lambda i: total[i] >= max(total[max(0, i - 2):i + 3])
    return [mark((i + 1) / TICKS, "the movement stops") for i in range(len(total) - 1) if total[i] >= .45 * total.max() and peak(i)], c["length"]


def kill_effects(rows, folder):
    out = []
    for e in rows:
        marks = [mark(number(p.get("at"), 0), p["particle"].split("{")[0].removeprefix("minecraft:")) for p in e.get("particles", []) if number(p.get("count"), 1) >= 14]
        length = None
        for place in (folder, HERE.parent / "site" / "models"):
            model = place / f"kill_effect_{e['id']}.bbmodel"
            if model.is_file():
                stops, length = movement(model)
                marks += stops
                break
        out.append(Scene(e["id"], [cue(c, number(c.get("at"), 0), away=math.hypot(NEAR["kill"], number(c.get("y"), 1) - 1.6)) for c in e.get("sounds", [])], length, marks))
    return out


def cutscenes(raw, folder):
    import cutscene_kit as kit
    out = []
    for x in kit.read(raw, folder).scenes:
        starts, eye = [m.start for m in x.shots], x.pos
        when = lambda v: kit.when(v, starts, x.id) / kit.RATE
        def away(c):
            if "pos" not in c: return 0.0
            t = round(when(c.get("at", 0)) * kit.RATE)
            p = c["pos"]
            p = x.actors[p].pos[t] + [0, x.actors[p].height / 2, 0] if isinstance(p, str) else np.array(p, float)
            return float(np.linalg.norm(p - eye[t]))
        marks = [mark(when(q["at"]), "the picture shakes", number(q.get("for"), 0) / 2) for q in x.raw.get("shakes", [])]
        out.append(Scene(x.id, [cue(c, when(c.get("at", 0)), away=away(c), alone=True) for c in x.raw.get("sounds", [])], x.n / kit.RATE, marks))
    return out


def bosses(raw):
    return [Scene(f"{raw['id']} {s['id']}", [Cue(h["sound"], h["at"], BOSS_VOLUME, 1.0, NEAR["boss"]) for h in s["hits"] if h.get("sound")], s.get("length"), [mark(h["at"], h.get("shape", "hit")) for h in s["hits"]])
            for s in raw["skills"]]


def looks_like_cue(v):
    """[tick, "sound", volume, pitch], as weapons and crates write it."""
    return isinstance(v, (list, tuple)) and 2 <= len(v) <= 4 and number(v[0], None) is not None and isinstance(v[1], str) and NAME.fullmatch(v[1]) and all(number(q, None) is not None for q in v[2:])


def search(v, name, out):
    """Everything in a value that names a sound, grouped by the list or object it lies in."""
    if isinstance(v, dict):
        if isinstance(v.get("sound"), str) and NAME.fullmatch(v["sound"]):
            every = number(v.get("every"), 0.0)
            out.setdefault(name, []).append(cue(v, None if every else number(v.get("at"), None), every=every))
        for k in ("music", "sound"):                                    # moods of a sky: a name, or names by the hour
            q = v.get(k)
            for one in ([q] if k == "music" and isinstance(q, str) else q.values() if isinstance(q, dict) and all(isinstance(z, str) for z in q.values()) else []):
                if NAME.fullmatch(one): out.setdefault(name, []).append(Cue(one, loop=True))
        for k, q in v.items(): search(q, f"{name} {q.get('id', k) if isinstance(q, dict) else k}".strip(), out)
    elif isinstance(v, (list, tuple)):
        rows = [q for q in v if looks_like_cue(q)]
        if rows:
            step = 20 if all(isinstance(q[0], int) for q in rows) else 1      # whole numbers are ticks, others seconds
            out.setdefault(name, []).extend(Cue(q[1], q[0] / step, *map(float, q[2:])) for q in rows)
        for q in v:
            if not looks_like_cue(q): search(q, name, out)
    elif isinstance(v, str) and "playsound" in v:
        commands(v, name, out)


def commands(text, name, out):
    for m in PLAYED.finditer(text):
        if NAME.fullmatch(m[1]): out.setdefault(name, []).append(Cue(m[1], None, float(m[6] or 1), float(m[7] or 1)))


def python_settings(text, name, out):
    """Settings written in Python: read as text, never run."""
    def look(node, label):
        if isinstance(node, (ast.Dict, ast.List, ast.Tuple)):
            try:
                return search(ast.literal_eval(node), label, out)
            except (ValueError, TypeError):
                pass
            if not isinstance(node, ast.Dict):                         # the plain rows of a list that also holds computed ones
                plain, rest = [], []
                for e in node.elts:
                    try:
                        plain.append(ast.literal_eval(e))
                    except (ValueError, TypeError):
                        rest.append(e)
                search(plain, label, out)
                for e in rest: look(e, label)
                return None
        if isinstance(node, ast.Constant) and isinstance(node.value, str): return commands(node.value, label, out)
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name): label = f"{name} {node.targets[0].id}"
        if isinstance(node, ast.FunctionDef): label = f"{name} {node.name}"
        for child in ast.iter_child_nodes(node): look(child, label)
    look(ast.parse(text), name)


def read_text(text, name, folder):
    out = {}
    if name.endswith((".mcfunction", ".txt")): commands(text, name, out)
    elif name.endswith(".py"): python_settings(text, name, out)
    else:
        raw = json.loads(text)
        if folder is None:                                              # in a zip: the models that give the times are not at hand
            search(raw, name, out)
            for c in sum(out.values(), []): c.at = None
            return [Scene(n, cues) for n, cues in out.items()]
        if isinstance(raw, list) and raw and all(isinstance(e, dict) and "id" in e and "sounds" in e for e in raw): return kill_effects(raw, folder)
        if isinstance(raw, dict) and isinstance(raw.get("scenes"), dict): return cutscenes(raw, folder)
        if isinstance(raw, dict) and isinstance(raw.get("skills"), list) and all(isinstance(s, dict) and "hits" in s for s in raw["skills"]): return bosses(raw)
        search(raw, name, out)
    return [Scene(n, cues) for n, cues in out.items()]


def inside(data, label):
    """Text files of a zip, and of the zips in it."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for n in z.namelist():
            if n.endswith(".zip"): yield from inside(z.read(n), f"{label}/{n}")
            elif n.endswith((".mcfunction", ".json")): yield f"{label}/{n}", z.read(n).decode("utf-8")


def read(path):
    """(scenes, problems) of a file, a zip or a folder."""
    path, scenes, problems = Path(path), [], []
    if path.is_dir():
        files = [(str(f.relative_to(path)), f.read_text(encoding="utf-8"), f.parent) for end in ("mcfunction", "json") for f in sorted(path.rglob(f"*.{end}")) if f.name not in ("showcase.json", "sounds.json")]
    elif path.suffix == ".zip":
        files = [(n, text, None) for n, text in inside(path.read_bytes(), path.name) if not n.endswith("sounds.json")]
    else:
        files = [(path.name, path.read_text(encoding="utf-8"), path.parent)]
    for name, text, folder in files:
        if '"' not in text and "playsound" not in text: continue
        try:
            scenes += read_text(text, name, folder)
        except (ValueError, KeyError, TypeError, SyntaxError) as e:
            problems.append(f"{name}: cannot be read ({type(e).__name__}: {e})")
    return [s for s in scenes if s.cues], problems


# ================================================================ the sounds of the game
class Game:
    """The sound list of the client on this computer. `assets` is its folder assets, `extra` a folder with loaded files."""

    def __init__(s, assets=None, extra=None):
        s.index, s.assets, s.extra, s.events, s.names, s.seen = {}, assets, extra, None, None, {}
        if assets:
            for file in [assets / "indexes" / f"{n}.json" for n in (INDEX, "mckit")]:
                if not file.is_file(): continue
                s.index = json.loads(file.read_text(encoding="utf-8"))["objects"]
                body = s.path("minecraft/sounds.json")
                if body: s.events = json.loads(body.read_text(encoding="utf-8"))
                if s.events: break
        if s.events: s.names = set(s.events)
        elif NAMES.is_file(): s.names = set(json.loads(NAMES.read_text(encoding="utf-8"))["names"])

    def path(s, name):
        one = s.index.get(name)
        if not one: return None
        spots = ([s.assets / "objects" / one["hash"][:2] / one["hash"]] if s.assets else []) + ([s.extra / one["hash"]] if s.extra else [])
        return next((p for p in spots if p.is_file()), None)

    def files(s, event, factor=1.0, depth=0):
        """[(ogg name, volume, pitch, reach in blocks, weight)]: the game picks one of them each time."""
        out = []
        for one in (s.events or {}).get(event, {}).get("sounds", []) if depth < 5 else []:
            one = {"name": one} if isinstance(one, str) else one
            name, volume = one["name"].removeprefix("minecraft:"), one.get("volume", 1.0) * factor
            if one.get("type") == "event": out += s.files(name, volume, depth + 1)
            else: out.append((f"minecraft/sounds/{name}.ogg", volume, one.get("pitch", 1.0), one.get("attenuation_distance", RANGE), one.get("weight", 1)))
        return out

    def fetch(s, events):
        from ai_client import ASSETS, checked
        todo = {n for e in events for n, *_ in s.files(e) if n in s.index and not s.path(n)}
        s.extra.mkdir(parents=True, exist_ok=True)
        def load(sha):
            (s.extra / sha).write_bytes(checked(f"{ASSETS}/{sha[:2]}/{sha}", sha))
        with ThreadPoolExecutor(6) as pool: list(pool.map(load, sorted({s.index[n]["hash"] for n in todo})))

    def measure(s, c):
        """What the listener hears of a cue: Heard, or None without the file."""
        rows = [(s.path(n), v, p, reach) for n, v, p, reach, _ in s.files(c.id)]
        if not rows or any(r[0] is None for r in rows): return None
        found = []
        for file, v, p, reach in rows:
            pitch, volume = min(2.0, max(.5, c.pitch * p)), c.volume * v
            key = file, round(pitch, 3)
            if key not in s.seen: s.seen[key] = analyse(samples(file, pitch))
            a = s.seen[key]
            circle = max(1.0, volume) * reach
            far = 1.0 if a["stereo"] else max(0.0, 1 - c.away / circle)       # only sounds with one channel get quieter with the distance
            gain = min(1.0, volume) * far
            found.append({**a, "loud": a["loud"] + 20 * math.log10(max(gain, 1e-4)), "reach": min(circle, RANGE * max(1.0, c.volume))})          # the server tells nobody farther away
        mean = lambda k: float(np.mean([f[k] for f in found]))
        return {"loud": mean("loud"), "spread": max(f["loud"] for f in found) - min(f["loud"] for f in found), "length": mean("length"), "end": max(f["end"] for f in found), "peak": mean("peak"), "bright": mean("bright"),
                "reach": max(f["reach"] for f in found), "stereo": any(f["stereo"] for f in found), "files": len(found)}


def samples(file, pitch=1.0):
    """(sound at the played speed in one channel, whether it has two channels)."""
    # One channel first: without it the filters would work on both.
    chain = f"aformat=channel_layouts=mono,aresample={RATE},asetrate={round(RATE * pitch)},aresample={RATE}"
    run = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-threads", "1", "-i", str(file), "-map", "0:a:0", "-af", chain, "-f", "f32le", "-"], capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
    told = run.stderr.decode(errors="replace")
    if run.returncode or not run.stdout: raise ValueError(f"ffmpeg cannot read {file}: {told[-200:]}")
    return np.frombuffer(run.stdout, "<f4"), " stereo," in told.split("Output #0")[0]


def analyse(found):
    """Loudness (dB, weighted like the ear, loudest fifth of a second), when it is loud, how long it is heard, brightness in Hz."""
    x, stereo = found
    n = len(x)
    size = 1 << max(1, n - 1).bit_length()                              # a power of two is quick, an odd length is not
    f = np.fft.rfftfreq(size, 1 / RATE)
    spectrum = np.fft.rfft(x, size)
    # The curve of ITU BS.1770: deep tones count less, high ones a little more.
    high = 1 / (1 + (1681.97 / np.maximum(f, 1)) ** 4)
    weight = np.sqrt(f ** 4 / (f ** 2 + 38.1 ** 2) ** 2) * (1 + (10 ** (4 / 20) - 1) * high)
    ear = np.fft.irfft(spectrum * weight, size)[:n]
    power = np.concatenate([[0], np.cumsum(ear ** 2)])
    def level(width):
        starts = np.arange(0, n, HOP)
        return (power[np.minimum(starts + width, n)] - power[starts]) / width
    loud, fine = level(RATE // 5), level(RATE // 50)
    db = lambda v: 10 * np.log10(np.maximum(v, 1e-12))
    top = db(fine).max()
    heard = np.flatnonzero(db(fine) > top - 25)
    energy = np.abs(spectrum) ** 2
    return {"loud": float(db(loud).max()), "length": n / RATE, "end": float((heard[-1] + 2) * HOP / RATE), "peak": float(np.flatnonzero(db(fine) > top - 6)[0] * HOP / RATE),
            "bright": float((energy * f).sum() / max(energy.sum(), 1e-12)), "stereo": stereo}


def find_client(given=None):
    """The folder assets of a client: --client, MCKit's own test client, then the usual place of the launcher."""
    places = [Path(given)] if given else []
    if not given:
        from ai_client import old_places, root
        places = [root(), *old_places(None)]
    for p in places:
        for q in (p, p / "assets"):
            if any((q / "indexes" / f"{n}.json").is_file() for n in (INDEX, "mckit")): return q
    return None


# ================================================================ judging
def fits(c, h, t, end):
    """Whether the loud moment of a sound falls on something that is seen from t to end."""
    return t - LATE - .01 <= c.at + h["peak"] <= end + LATE + .01


def judge(scene, game, limit=LIMIT):
    """(rows for the table, findings [(kind, text)])."""
    rows, out = [], []
    for c in scene.cues:
        note = lambda kind, text: out.append((kind, f"{'' if c.at is None else f'{c.at:g} s, '}{c.id}: {text}"))
        if ":" in c.id or c.id == "intentionally_empty":
            continue                                                    # a sound of a resource pack
        if game.names is not None and c.id not in game.names:
            near = difflib.get_close_matches(c.id, game.names, 3, .7)
            note("name", "this sound does not exist in 1.21.11" + (f". Close: {', '.join(near)}" if near else ""))
            continue
        if not .5 <= c.pitch <= 2: note("pitch", f"pitch {c.pitch:g}: the game plays 0.5 to 2")
        h = None if c.loop else game.measure(c)
        if not h: continue
        rows.append((c, h))
        if c.at is not None and scene.length and c.at + h["end"] > scene.length + TAIL:
            note("long", f"rings on for {c.at + h['end'] - scene.length:.1f} s after the scene ({scene.length:g} s)")
        if c.every and h["end"] > c.every: note("stacked", f"is heard for {h['end']:.1f} s and starts again every {c.every:g} s, so it plays over itself")
        if h["reach"] > FAR and not c.alone: out.append(("wide", f"{c.id}: volume {c.volume:g} is heard {h['reach']:g} blocks away, near by it is no louder than volume 1"))
        if h["spread"] > UNEVEN: note("uneven", f"is one of {h['files']} files by chance, and the quietest is {h['spread']:.0f} dB below the loudest")
        if h["stereo"] and c.away: note("stereo", "has two channels: it does not get quieter with the distance and has no direction")
    timed = sorted(((c, h) for c, h in rows if c.at is not None), key=lambda r: r[0].at)
    beats = []                                                          # sounds of one moment count together
    for c, h in timed:
        if beats and c.at - beats[-1][0][0].at < .1: beats[-1].append((c, h))
        else: beats.append([(c, h)])
    loud = [10 * math.log10(sum(10 ** (h["loud"] / 10) for _, h in b)) for b in beats]
    for k, b in enumerate(beats):
        around = [loud[j] for j in (k - 1, k + 1) if 0 <= j < len(beats)]
        gap = loud[k] - float(np.mean(around)) if around else 0
        on_hit = any(fits(c, h, t, end) for c, h in b for t, _, end in scene.marks)
        if gap > limit + (HIT if on_hit else 0) or gap < -limit:
            out.append(("level", f"{b[0][0].at:g} s, {' + '.join(c.id for c, _ in b)}: {abs(gap):.0f} dB {'louder' if gap > 0 else 'quieter'} than the sounds before and after"))
    for k, (c, h) in enumerate(timed):
        same = [d.at for d, _ in timed[k + 1:] if d.id == c.id and d.at - c.at < max(.1, min(h["end"], h["peak"] + .1))]
        if same: out.append(("stacked", f"{c.at:g} s, {c.id}: starts again at {same[0]:g} s while it is still at its loudest"))
    for t, what, end in sorted(scene.marks) if timed else []:
        if any(fits(c, h, t, end) for c, h in timed): continue
        meant = [(c, h) for c, h in timed if abs(c.at - t) <= .1]
        if meant:
            c, h = min(meant, key=lambda r: r[1]["peak"])
            out.append(("late", f"{c.at:g} s, {c.id}: is loud only at {c.at + h['peak']:.2f} s, the hit ({what}) is seen at {t:g} s"))
        else:
            before = [(c, h) for c, h in timed if c.at < t]
            if before:
                c, h = max(before, key=lambda r: r[0].at + r[1]["end"])
                end = c.at + h["end"]
                out.append(("silent", f"{t:g} s, {what}: no sound begins here" + (f"; {c.id} ended {t - end:.1f} s before" if end < t else f", only {c.id} rings on")))
    return rows, list(dict.fromkeys(out))


def table(rows):
    print(f"    {'at':>5} {'sound':44} {'vol':>4} {'pitch':>5} {'dB':>6} {'+-':>4} {'loud at':>7} {'heard':>6} {'Hz':>6} {'blocks':>6}")
    for c, h in sorted(rows, key=lambda r: r[0].at or 0):
        at = "" if c.at is None else f"{c.at:.2f}"
        print(f"    {at:>5} {c.id:44} {c.volume:4g} {c.pitch:5g} {h['loud']:6.1f} {h['spread']:4.0f} {h['peak']:6.2f}s {h['end']:5.2f}s {h['bright']:6.0f} {h['reach']:6.0f}{' stereo' if h['stereo'] else ''}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--client", help="folder of a Minecraft 1.21.11 client, for example .minecraft; it is only read")
    ap.add_argument("--fetch", type=Path, metavar="FOLDER", help="load missing sound files from Mojang into this folder, and use the ones that lie there")
    ap.add_argument("--table", action="store_true", help="also show the measured values of every sound")
    ap.add_argument("--limit", type=float, default=LIMIT, help="decibels a sound may differ from its neighbours (default %(default)g)")
    ap.add_argument("--json", type=Path, help="write everything that was measured to a file")
    ap.add_argument("--write-names", type=Path, metavar="FILE", help="write the names of all sounds of the client, names only")
    a = ap.parse_args(argv)
    if not a.files and not a.write_names: ap.error("which file, zip or folder?")
    assets = find_client(a.client)
    if a.client and not assets: ap.error(f"{a.client} holds no Minecraft 1.21.11 (assets/indexes/{INDEX}.json)")
    game = Game(assets, a.fetch)
    if a.write_names:
        if not game.events: ap.error("this needs a client with its sound list")
        a.write_names.write_text(json.dumps({"minecraft": "1.21.11", "names": sorted(game.names)}, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"{a.write_names}: {len(game.names)} names")
    if a.files and game.names is None:
        print("There is no list of sounds to compare with: no Minecraft 1.21.11 was found. Give its folder with --client, or run: ai_client.py prepare --yes --sounds")
        return 1
    bad, notes, silent, total, report = 0, 0, 0, 0, []
    listen = bool(game.events) and shutil.which("ffmpeg") is not None
    if a.files and not listen: print("Only names are checked: " + ("ffmpeg is missing." if game.events else "no client with a sound list was found."))
    if not listen: game.events = None
    for path in a.files:
        if not path.exists(): ap.error(f"{path} does not exist")
        scenes, problems = read(path)
        for p in problems: print(f"  ERROR {p}")
        bad += len(problems)
        if a.fetch and listen: game.fetch({c.id for s in scenes for c in s.cues if not c.loop})
        print(f"{path}: {sum(len(s.cues) for s in scenes)} sounds in {len(scenes)} places")
        for s in scenes:
            rows, found = judge(s, game, a.limit)
            total += len(s.cues)
            silent += sum(not c.loop and ":" not in c.id and c.id in game.names for c in s.cues) - len(rows)
            bad += sum(k == "name" for k, _ in found)
            notes += sum(k != "name" for k, _ in found)
            if found or a.table and rows: print(f"  {s.name}" + (f" ({s.length:g} s)" if s.length else ""))
            if a.table and rows: table(rows)
            for kind, text in found: print(f"    {'ERROR' if kind == 'name' else 'look '} {kind:8} {text}")
            report.append({"file": path.name, "scene": s.name, "length": s.length, "sounds": [{"at": c.at, "sound": c.id, "volume": c.volume, "pitch": c.pitch, **{k: round(v, 3) if isinstance(v, float) else v for k, v in h.items()}} for c, h in rows],
                           "found": [{"kind": k, "text": t} for k, t in found]})
    if a.files:
        print(f"{total} sounds, {bad} errors, {notes} things to look at" + (f"; {silent} could not be measured, their files are not in this client (--fetch FOLDER loads them)" if listen and silent else ""))
    if a.json: a.json.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
