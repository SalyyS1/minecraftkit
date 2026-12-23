from __future__ import annotations

import copy
import io
import json
import math
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import cutscene_kit as ck  # noqa: E402
import cutscene_preview as cp  # noqa: E402
from model_kit import Clip, Kit, flat, tone  # noqa: E402


def scene(**more):
    return {"namespace": "film", "scenes": {"one": {"shots": [{"seconds": 2, "from": [0, 70, 0], "to": [10, 70, 0], "look": [5, 65, 20]},
                                                              {"seconds": 2, "from": [0, 66, 30], "look": [0, 65, 0]}], **more}}}


def first(**more):
    return ck.read(scene(**more)).scenes[0]


def lines(packs, name):
    return packs.data[f"data/{packs.spec.ns}/function/{name}.mcfunction"].splitlines()


# ================================================================ a little world
# Runs the functions of a data pack without Minecraft: players, tags, scores, storage, summon, tp, spectate. Only the commands that
# the camera packs use; looks, sounds and texts are ignored. Enough to play a scene, pull the plug and see who gets what back.
QUIET = ("title", "bossbar", "team", "playsound", "stopsound", "particle", "item", "loot", "attribute", "rotate", "tellraw", "advancement", "say")


class Body:
    def __init__(s, kind, pos=(0, 0, 0), world="minecraft:overworld", name=""):
        s.kind, s.pos, s.world, s.name, s.tags, s.scores, s.yaw = kind, tuple(map(float, pos)), world, name, set(), {}, 0.0
        s.mode, s.flying, s.eyes, s.sneaks, s.alive = 0, 0, None, False, True


class Place:
    def __init__(s, who=None, pos=(0, 0, 0), yaw=0.0, world="minecraft:overworld"): s.who, s.pos, s.yaw, s.world = who, pos, yaw, world

    def but(s, **k): return Place(**{**s.__dict__, **k})


class Return(Exception): pass


class World:
    def __init__(s, files):
        s.fn = {n.split("/")[1] + ":" + n.split("/function/")[1][:-11]: b.splitlines() for n, b in files.items() if n.endswith(".mcfunction")}
        s.tags = {k: files[f"data/minecraft/tags/function/{k}.json"]["values"] for k in ("load", "tick")}
        s.bodies, s.away, s.fake, s.store, s.time, s.due = [], [], {}, {}, 1000, {}
        s.plugins = []                                             # commands of plugins that ran, and where
        s.reload()

    # ---------------- what a server does
    def reload(s):
        for f in s.tags["load"]: s.call(f)

    def restart(s):
        """Everybody leaves, the world comes back without a loaded chunk; entities appear when somebody joins."""
        players = [b for b in s.bodies if b.kind == "player"]
        for b in players: s.leave(b)
        s.sleeping, s.bodies = s.bodies, []
        s.reload()

    def join(s, name, pos=(0, 64, 0), mode=0):
        b = next((b for b in s.away if b.name == name), None)
        if b: s.away.remove(b)
        else:
            b = Body("player", pos, name=name)
            b.mode = mode
        s.bodies += [b, *getattr(s, "sleeping", [])]
        s.sleeping, b.eyes = [], None
        return b

    def leave(s, b): s.bodies.remove(b); s.away.append(b)

    def run(s, ticks=1):
        for _ in range(ticks):
            s.time += 1
            for f in s.tags["tick"]: s.call(f)
            for f in [f for f, t in s.due.items() if t <= s.time]:
                del s.due[f]
                s.call(f)
            for b in s.bodies:                                     # a viewer hangs on his camera, and sneaking lets go
                if b.eyes is not None:
                    if not b.eyes.alive or b.sneaks: b.eyes = None
                    else: b.pos, b.world = b.eyes.pos, b.eyes.world

    # ---------------- commands
    def call(s, name, at=None, args=None):
        at = at or Place()
        try:
            for line in s.fn[name]:
                if not line or line.startswith("#"): continue
                macro = line.startswith("$")
                if macro: line = re.sub(r"\$\((\w+)\)", lambda m: str(args[m[1]]), line[1:])
                if macro and ck.command_word(line) not in ck.VANILLA: s.plugins.append((line, at.pos, at.who and at.who.name))
                else: s.do(line, at)
        except Return: pass

    def pick(s, text, at):
        m = re.fullmatch(r"@([a-z])(?:\[(.*)\])?", text)
        if not m: return [b for b in s.bodies if b.name == text]
        want = [p.split("=", 1) for p in re.findall(r"[a-z]+=(?:\{[^}]*\}|[^,]*)", m[2] or "")]
        found = [at.who] if m[1] == "s" else [b for b in s.bodies if m[1] == "e" or b.kind == "player"]
        limit = 1 if m[1] == "p" else None
        for k, v in want:
            no, v = v.startswith("!"), v.removeprefix("!")
            if k == "tag": found = [b for b in found if b and (v in b.tags) != no]
            elif k == "type": found = [b for b in found if b and (b.kind != "player" if v[0] == "#" else "minecraft:" + b.kind == v)]
            elif k == "gamemode": found = [b for b in found if (b.mode == ["survival", "creative", "adventure", "spectator"].index(v)) != no]
            elif k == "distance": found = [b for b in found if b.world == at.world and math.dist(b.pos, at.pos) <= float(v[2:])]
            elif k == "scores": found = [b for b in found if all(s.inside(b.scores.get(o), r) for o, r in (p.split("=") for p in v[1:-1].split(",")))]
            elif k == "limit": limit = int(v)
            else: raise AssertionError(f"selector {k}")
        return [b for b in found if b][:limit]

    @staticmethod
    def inside(v, r):
        lo, hi = r.split("..") if ".." in r else (r, r)
        return v is not None and (not lo or v >= int(lo)) and (not hi or v <= int(hi))

    def table(s, who, at): return [s.fake] if who.startswith("#") else [b.scores for b in s.pick(who, at)]

    def key(s, who, o): return (who, o) if who.startswith("#") else o

    def spot(s, words, at):
        a, out = math.radians(at.yaw), list(at.pos)
        if words[0][0] == "^":
            x, y, z = (float(w[1:] or 0) for w in words)
            return out[0] + x * math.cos(a) - z * math.sin(a), out[1] + y, out[2] + x * math.sin(a) + z * math.cos(a)
        return tuple(out[k] + float(w[1:] or 0) if w[0] == "~" else float(w) for k, w in enumerate(words))

    def do(s, line, at):
        """Returns a number, 0 for a command that failed."""
        w = line.split(" ")
        if w[0] == "execute": return s.execute(line[8:], at)
        if w[0] in QUIET: return 1
        if w[0] == "return":
            if line.startswith("return run execute "): s.execute(line[19:], at, first=True)
            elif w[1] == "run": s.do(line[11:], at)
            raise Return
        if w[0] == "function":
            if len(w) > 2 and w[2].startswith("{run:"):
                s.call(w[1], at, {"run": json.loads(line.split(" ", 2)[2][5:-1])})
                return 1
            args = s.get(w[4].split(":")[0], w[5] if len(w) > 5 else "") if len(w) > 3 else None
            if len(w) > 3 and not isinstance(args, dict): return 0
            s.call(w[1], at, args)
            return 1
        if w[0] == "tag":
            for b in s.pick(w[1], at): (b.tags.add if w[2] == "add" else b.tags.discard)(w[3])
            return 1
        if w[0] == "scoreboard": return s.score(w[1:], at)
        if w[0] == "summon":
            b = Body(w[1].removeprefix("minecraft:"), s.spot(w[2:5], at), at.world)
            b.tags = set(re.findall(r'"([\w.]+)"', re.search(r"Tags:\[([^\]]*)\]", line)[1]))
            s.bodies.append(b)
            return 1
        if w[0] == "kill":
            for b in s.pick(w[1], at): b.alive = False; s.bodies.remove(b)
            return 1
        if w[0] == "tp":
            for b in s.pick(w[1], at): b.pos, b.world = s.spot(w[2:5], at), at.world; b.eyes = None
            return 1
        if w[0] == "gamemode":
            for b in s.pick(w[2], at):
                b.mode = ["survival", "creative", "adventure", "spectator"].index(w[1])
                b.flying, b.eyes = {0: 0, 1: b.flying, 2: 0, 3: 1}[b.mode], None
            return 1
        if w[0] == "spectate":
            who = at.who if len(w) == 1 else (s.pick(w[2], at) or [None])[0]
            if not who or who.mode != 3: return 0
            who.eyes = None if len(w) == 1 else (s.pick(w[1], at) or [None])[0]
            return 1
        if w[0] == "schedule":
            s.due.pop(w[2], None) if w[1] == "clear" else s.due.__setitem__(w[2], s.time + 20)
            return 1
        if w[0] == "time": return s.time
        if w[0] == "data": return s.data(w[1:], line, at)
        raise AssertionError(f"unknown command: {line}")

    def get(s, store, path): return s.store.setdefault(store, {}) if not path else s.store.get(store, {}).get(path)

    def data(s, w, line, at):
        if w[0] == "get": return {"playerGameType": at.who.mode, "abilities.flying": at.who.flying}[w[3]]
        if w[1] != "storage": return 1                             # looks of an entity
        box, path = s.store.setdefault(w[2].split(":")[0], {}), w[3]
        if w[0] == "remove": return int(box.pop(path, None) is not None)
        if "set value" in line: value = {}
        elif w[6] == "entity":
            e = s.pick(w[7], at)[0]
            value = {"Pos[0]": e.pos[0], "Pos[1]": e.pos[1], "Pos[2]": e.pos[2], "Rotation[0]": e.yaw, "Rotation[1]": 0, "Dimension": e.world}[w[8]]
        else: value = s.get(w[7].split(":")[0], w[8])
        if value is None: return 0
        if "." in path: box[path.split(".")[0]][path.split(".")[1]] = value
        else: box[path] = dict(value) if isinstance(value, dict) else value
        return 1

    def score(s, w, at):
        if w[0] == "objectives" or w[1] in ("enable", "reset"): return 1
        who, o, k = w[2], w[3], s.key(w[2], w[3])
        if w[1] == "get": return s.table(who, at)[0].get(k, 0)
        out = 0
        for t in s.table(who, at):
            if w[1] == "operation":
                v = s.table(w[5], at)[0].get(s.key(w[5], w[6]), 0)
                t[k] = {"=": lambda a: v, "-=": lambda a: a - v, "%=": lambda a: a % v}[w[4]](t.get(k, 0))
            else: t[k] = {"set": lambda a, b: b, "add": lambda a, b: a + b, "remove": lambda a, b: a - b}[w[1]](t.get(k, 0), int(w[4]))
            out = t[k]
        return out

    def execute(s, rest, at, first=False):
        """first: "return run execute as" with several players. In the game the first function that is called ends everything."""
        places, keep = [at], None
        while True:
            word, rest = rest.split(" ", 1)
            if word == "run": break
            if word in ("as", "at", "in"):
                x, rest = s.cut(rest)
                if word == "in": places = [p.but(world=x) for p in places]
                elif word == "as": places = [p.but(who=b) for p in places for b in s.pick(x, p)]
                else: places = [p.but(pos=b.pos, world=b.world, yaw=b.yaw) for p in places for b in s.pick(x, p)]
            elif word == "positioned":
                a, b, c, rest = rest.split(" ", 3)
                places = [p.but(pos=s.spot((a, b, c), p)) for p in places]
            elif word == "rotated":
                a, b, rest = (rest + " ").split(" ", 2) if not rest.startswith("as ") else ("~", "", rest.split(" ", 2)[2])
                places = [p.but(yaw=p.yaw + float(a[1:] or 0) if a[0] == "~" else float(a)) for p in places]
            elif word == "on": return 1
            elif word == "store":
                _, kind, rest = rest.split(" ", 2)
                n = 2 if kind == "score" else 4
                keep = (kind, rest.split(" ")[:n])
                rest = rest.split(" ", n)[n]
            else:
                test, rest = s.test(rest)
                places = [p for p in places if test(p) == (word == "if")]
        done = 0
        for p in places:
            v = s.do(rest, p)
            done += bool(v)
            if first and rest.startswith("function "): break
            if keep and keep[0] == "score":
                for t in s.table(keep[1][0], p): t[s.key(*keep[1])] = v
            elif keep: s.store.setdefault(keep[1][0].split(":")[0], {})[keep[1][1]] = v
        return done

    @staticmethod
    def cut(rest):
        """A selector may hold spaces only inside its brackets."""
        m = re.match(r"@[a-z](\[[^\]]*\])?|\S+", rest)
        return m[0], rest[m.end() + 1:]

    def test(s, rest):
        kind, rest = rest.split(" ", 1)
        if kind == "entity":
            x, rest = s.cut(rest)
            return (lambda p: bool(s.pick(x, p))), rest
        if kind == "loaded": return (lambda p: True), rest.split(" ", 3)[3]
        if kind == "predicate": return (lambda p: p.who.sneaks), rest.split(" ", 1)[1]
        if kind == "score":
            a, rest = s.cut(rest)
            o, how, rest = rest.split(" ", 2)
            value = lambda who, o, p: next((t.get(s.key(who, o)) for t in s.table(who, p)), None)
            if how == "matches":
                r, rest = rest.split(" ", 1)
                return (lambda p: s.inside(value(a, o, p), r)), rest
            b, o2, rest = rest.split(" ", 2)
            return (lambda p: value(a, o, p) is not None and value(a, o, p) == value(b, o2, p)), rest
        raise AssertionError(f"unknown test: {kind}")


class WorldTests(unittest.TestCase):
    """The rules of a viewer: he always gets his place, mode and flight back, and nothing stays behind."""

    @classmethod
    def setUpClass(cls):
        flight = [{"seconds": 3, "from": [0, 70, 0], "to": [10, 70, 0], "look": [5, 65, 20]}]
        cls.files = ck.build({"namespace": "film", "scenes": {
            "one": {"shots": flight}, "two": {"world": "nether", "shots": flight, "finish": "scoreboard players add #finished film 1"},
            "cast": {"shots": flight, "actors": {"a": {"at": [0, 64, 5]}}},
            "far": {"shots": flight + [{"seconds": 2, "from": [500, 70, 0], "look": [505, 65, 20]}]},
            "show": {"place": "here", "doubles": True, "shots": flight, "finish": "scoreboard players add #finished film 1"},
            "guard": {"place": "here", "fade": [0.4, 0], "shots": flight, "actors": {"g": {"at": [0, 0, 5], "stay": True, "do": [{"walk": [4, 0, 5]}]}}}}}).data

    def setUp(self):
        self.w = World(self.files)
        self.an = self.w.join("An", (3.5, 64, -7.25), 0)

    def play(self, scene, who): self.w.call(f"film:play/{scene}", Place(who, who.pos, 0, who.world))

    def home(self, who, pos, mode, flying=0):
        self.assertEqual((who.pos, who.mode, who.flying, who.world, who.eyes), (pos, mode, flying, "minecraft:overworld", None))
        self.assertFalse(who.tags & {"film.in", "film.me", "mck.scene"})

    def clean(self): self.assertEqual([b.tags for b in self.w.bodies if b.kind != "player"], [])

    def test_a_whole_scene(self):
        self.play("one", self.an)
        self.w.run(50)
        self.assertEqual(self.an.mode, 3)
        self.assertIsNotNone(self.an.eyes)
        self.w.run(80)
        self.home(self.an, (3.5, 64, -7.25), 0)
        self.w.run(40)
        self.assertFalse(self.an.tags)
        self.clean()

    def test_creative_flight_comes_back_and_standing_stays_standing(self):
        flies, stands = self.w.join("Binh", (0, 90, 0), 1), self.w.join("Chi", (9, 64, 9), 1)
        flies.flying = 1
        for p in (flies, stands): self.play("one", p)
        self.w.run(130)
        self.home(flies, (0, 90, 0), 1, 1)
        self.home(stands, (9, 64, 9), 1, 0)

    def test_the_only_viewer_leaves_and_comes_back_later(self):
        self.play("two", self.an)
        self.w.run(45)
        self.w.leave(self.an)
        self.w.run(100)
        self.clean()
        self.assertEqual(self.w.fake[("#finished", "film")], 1)
        self.w.join("An")
        self.w.run(25)
        self.home(self.an, (3.5, 64, -7.25), 0)

    def test_the_server_stops_in_the_middle(self):
        self.play("cast", self.an)
        self.w.run(45)
        self.w.restart()
        self.w.run(200)
        self.w.join("An")
        self.w.run(45)
        self.home(self.an, (3.5, 64, -7.25), 0)
        self.clean()

    def test_reload_in_the_middle(self):
        for scene in ("show", "far"):
            self.play(scene, self.an)
            self.w.run(45)
            self.w.reload()
            self.home(self.an, (3.5, 64, -7.25), 0)
            self.w.run(25)
            self.clean()

    def test_different_scenes_at_the_same_time(self):
        binh = self.w.join("Binh", (50, 64, 50), 2)
        self.play("one", self.an)
        self.w.run(7)
        self.play("two", binh)
        self.w.run(50)
        self.assertIsNot(self.an.eyes, binh.eyes)
        self.assertEqual((self.an.world, binh.world), ("minecraft:overworld", "minecraft:the_nether"))
        self.w.run(100)
        self.home(self.an, (3.5, 64, -7.25), 0)
        self.home(binh, (50, 64, 50), 2)
        self.clean()

    def test_the_second_viewer_of_actors_waits(self):
        binh = self.w.join("Binh", (50, 64, 50))
        self.play("cast", self.an)
        self.w.run(10)
        self.play("cast", binh)
        self.w.run(60)
        self.assertEqual((self.an.mode, binh.mode), (3, 0))
        self.w.run(110)
        self.assertEqual((self.an.mode, binh.mode), (0, 3))

    def test_all_who_wait_go_in_together(self):
        """Not one after the other: with ten newcomers the last one would wait for minutes."""
        late = [self.w.join(n, (50 + k, 64, 50)) for k, n in enumerate(("Binh", "Chi", "Dung"))]
        self.play("cast", self.an)
        for p in late:
            self.w.run(9)
            self.play("cast", p)
        self.w.run(20)
        self.assertEqual([p.mode for p in late], [0, 0, 0])
        while self.an.mode == 3 or not any(p.mode for p in late): self.w.run(1)
        self.w.run(40)
        self.assertEqual([p.mode for p in late], [3, 3, 3])
        self.assertEqual(len({id(p.eyes) for p in late}), 1)
        self.assertEqual(sum("film.a.a" in b.tags for b in self.w.bodies), 1)
        self.w.run(100)
        for k, p in enumerate(late): self.home(p, (50 + k, 64, 50), 0)
        self.w.run(60)
        self.assertEqual([p.mode for p in late], [0, 0, 0])
        self.clean()

    def test_who_leaves_the_queue_is_not_pulled_in_later(self):
        late = [self.w.join(n, (50 + k, 64, 50)) for k, n in enumerate(("Binh", "Chi"))]
        self.play("cast", self.an)
        self.w.run(5)
        for p in late: self.play("cast", p)
        self.w.run(45)                                              # long enough to be asked twice while the scene is busy
        for p in late: self.assertEqual({t for t in p.tags if t in ("film.wait", "film.new")}, {"film.wait"})
        for p in (*late, self.an): self.w.call("film:stop", Place(p, p.pos, 0, p.world))
        self.w.run(30)
        self.play("cast", self.an)
        self.w.run(45)
        self.assertEqual([self.an.mode, *(p.mode for p in late)], [3, 0, 0])

    def test_an_actor_who_stays_is_replaced_by_the_next_showing(self):
        at = Place(None, (0, 64, 0))
        left = lambda: [b for b in self.w.bodies if "film.left.guard" in b.tags]
        for _ in range(2):
            self.w.call("film:near/guard", at)
            self.w.run(35)
            self.assertEqual(sum(b.kind == "mannequin" for b in self.w.bodies), 1)
            self.w.run(110)
            self.assertEqual([b.pos for b in left()], [(4, 64, 5)])
        self.w.call("film:near/guard", at)
        self.w.run(35)
        self.an.sneaks = True                                       # everybody skips: he still stands at his last place
        self.w.run(45)
        self.assertEqual([b.pos for b in left()], [(4, 64, 5)])
        self.w.call("film:stop_all")
        self.clean()

    def test_no_double_stands_in_front_of_the_lens(self):
        binh = self.w.join("Binh", (6, 133, 0))                     # the camera of "show" passes 70 above the start
        self.w.call("film:all/show", Place(None, (0, 64, 0)))
        self.w.run(40)
        doubles = [b for b in self.w.bodies if "film.double" in b.tags]
        self.assertEqual([b.pos for b in doubles], [(3.5, 64, -7.25)])

    def test_a_plugin_brings_the_boss_when_the_film_is_over(self):
        boss = "execute positioned ^ ^ ^8 rotated ~180 ~ run boss spawn boss_slime"
        w = World(ck.build(scene(finish=["say end", boss], commands=[{"at": 1, "as": "viewer", "run": 'npc talk "one two"'}])).data)
        w.join("ann", (100, 64, 0))
        w.call("film:play/one", Place(w.bodies[0], w.bodies[0].pos))
        w.run(250)
        self.assertEqual([c for c, *_ in w.plugins], ['npc talk "one two"', boss])      # each once
        self.assertEqual(w.plugins[0][2], "ann")

    def test_one_skips_the_other_stays(self):
        binh = self.w.join("Binh", (6, 64, 0))
        self.w.call("film:near/show", Place(None, (0, 64, 0)))
        self.w.run(50)
        self.assertIs(self.an.eyes, binh.eyes)
        self.assertEqual(sum(b.kind == "mannequin" for b in self.w.bodies), 2)
        binh.sneaks = True
        self.w.run(3)
        self.home(binh, (6, 64, 0), 0)
        self.assertEqual((self.an.mode, sum(b.kind == "mannequin" for b in self.w.bodies)), (3, 1))
        self.assertNotIn(("#finished", "film"), self.w.fake)
        self.w.run(100)
        self.home(self.an, (3.5, 64, -7.25), 0)
        self.assertEqual(self.w.fake[("#finished", "film")], 1)
        self.clean()


class CameraTests(unittest.TestCase):
    def test_flight_starts_and_ends_on_its_points_and_never_jerks(self):
        s = first().shots[0]
        np.testing.assert_allclose(s.pos[0], [0, 70, 0], atol=1e-6)
        np.testing.assert_allclose(s.pos[-1], [10, 70, 0], atol=1e-6)
        speed = np.linalg.norm(np.diff(s.pos, axis=0), axis=1) * ck.RATE
        self.assertLess(np.abs(np.diff(speed)).max(), speed.max() * .2)

    def test_looks_at_the_target(self):
        s = first().shots[1]
        self.assertAlmostEqual(abs(s.rot[0, 0]), 180, places=3)   # from z 30 to z 0 is north
        self.assertGreater(s.rot[0, 1], 0)                        # and a little down

    def test_yaw_does_not_wind_back_at_the_date_line(self):
        x = ck.read({"scenes": {"one": {"shots": [{"seconds": 8, "move": "orbit", "target": [0, 64, 0], "size": 10, "turn": 720}]}}}).scenes[0]
        self.assertLess(np.abs(np.diff(x.rot[:, 0])).max(), 9)
        self.assertGreater(abs(x.rot[-1, 0] - x.rot[0, 0]), 700)

    def test_path_with_times_passes_each_point_in_time(self):
        x = ck.read({"scenes": {"one": {"shots": [{"seconds": 6, "look": [0, 60, 50], "path": [[0, 64, 0], {"pos": [10, 64, 0], "at": 1}, [30, 64, 0]]}]}}}).scenes[0]
        self.assertAlmostEqual(x.pos[20][0], 10, delta=.3)

    def test_every_move_keeps_its_target_in_front(self):
        for kind in ck.MOVES[:4]:
            s = ck.read({"scenes": {"one": {"shots": [{"move": kind, "target": [100, 70, -40], "size": 16, "side": "north-east"}]}}}).scenes[0].shots[0]
            front = [ck.facing(*r) @ (np.array([100, 70, -40]) - p) for p, r in zip(s.pos[:len(s.pos) // 2], s.rot)]
            self.assertGreater(min(front), 0, kind)

    def test_zoom_moves_towards_the_target(self):
        x = ck.read({"scenes": {"one": {"shots": [{"seconds": 2, "from": [0, 64, 20], "look": [0, 64, 0], "zoom": 2}]}}}).scenes[0]
        self.assertAlmostEqual(x.pos[-1][2], 10, places=3)

    def test_moves_command_writes_a_scene_that_works(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "scene.json"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(ck.main(["moves", str(out), "--target", "0", "70", "0", "--size", "20", "--moves", ",".join(ck.MOVES)]), 0)
            self.assertEqual(len(ck.read(out).scenes[0].shots), 5)


class MapTests(unittest.TestCase):
    """What the kit reads from a map file: a tower on a plain, a wall close to it."""

    @classmethod
    def setUpClass(cls):
        import map_builder as mb
        cls.m = m = mb.Map(120, 60, 120)
        at = lambda y0, y1, z0, z1, x0, x1, block: m.a.__setitem__((slice(y0, y1), slice(z0 - m.z0, z1 - m.z0), slice(x0 - m.x0, x1 - m.x0)), m.id(block))
        at(0, 4, -58, 58, -58, 58, "stone")
        at(4, 24, -4, 4, -4, 4, "bricks")
        at(4, 40, 10, 12, -20, 20, "stone")                         # the wall stands south of it

    def test_moves_take_a_side_with_a_clear_view(self):
        spec, said = ck.propose([0, 14, 0], 20, ["orbit", "approach"], self.m)
        self.assertEqual((said, len(spec["scenes"]["look"]["shots"])), ([], 2))
        for shot in spec["scenes"]["look"]["shots"]: self.assertGreater(abs(ck.nearest(0, shot["side"])), 60)
        self.assertEqual(ck.look_at_map(ck.read(spec).scenes[0], self.m), [])

    def test_a_move_without_a_way_is_left_out_with_the_reason(self):
        spec, said = ck.propose([0, 14, 0], 20, ["approach", "dolly"], self.m)
        self.assertEqual([s["move"] for s in spec["scenes"]["look"]["shots"]], ["approach"])
        self.assertIn('"dolly" is left out', said[0])
        self.assertIn("flies through blocks", said[0])
        spec, said = ck.propose([0, 14, 0], 20, ["dolly"], self.m)
        self.assertTrue(spec["scenes"]["look"]["shots"])            # something that works takes its place
        self.assertNotIn("dolly", [s["move"] for s in spec["scenes"]["look"]["shots"]])

    def test_empty_sky_is_named(self):
        x = first(shots=[{"seconds": 3, "from": [0, 30, 40], "to": [5, 30, 40], "look": [0, 60, 80]}])
        self.assertIn("almost only sky", " ".join(ck.look_at_map(x, self.m)))

    def test_without_a_map_the_picture_shows_a_box_of_that_size(self):
        shown = []
        for size in (10, 20):
            x = ck.read(ck.propose([0, 70, 0], size, ["orbit"])[0]).scenes[0]
            box = (np.array(cp.frame(x, 40, (160, 90))) != np.array(cp.frame(ck.read(scene(shots=[{"seconds": 8, "path": [p.tolist() for p in x.pos[::40]], "look": [0, 70, 0]}])).scenes[0], 40, (160, 90)))).any(2)
            shown.append(box.mean())
        self.assertGreater(min(shown), .05)


class MistakeTests(unittest.TestCase):
    def fails(self, words, **more):
        with self.assertRaises(ck.Problem) as e: ck.build(scene(**more))
        self.assertIn(words, str(e.exception))

    def test_mistakes_are_named_in_plain_words(self):
        self.fails('Did you mean "captions"', caption=[])
        self.fails("shot 1", shots=[{"seconds": 3}])
        self.fails("there is no shot 9", titles=[{"at": "9+1", "text": "x"}])
        self.fails("after the end of the scene", titles=[{"at": 99, "text": "x"}])
        self.fails("the place of the feet", actors={"a": {}})
        self.fails("is no actor", shots=[{"seconds": 3, "from": [0, 0, 0], "look": "nobody"}])
        self.fails("first_join", start="join")
        self.fails("flies through the point", shots=[{"seconds": 3, "from": [0, 0, 0], "to": [0, 0, 9], "look": [0, 0, 5]}])

    def test_broken_json_names_the_line(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "x.json").write_text('{\n "scenes": {\n')
            err = io.StringIO()
            with redirect_stderr(err): self.assertEqual(ck.main(["check", str(Path(d) / "x.json")]), 1)
            self.assertIn("line", err.getvalue())

    def test_check_names_what_is_not_vanilla(self):
        with tempfile.TemporaryDirectory() as d:
            path, out = Path(d) / "x.json", io.StringIO()
            path.write_text(json.dumps(scene(finish=["boss spawn boss_slime", "sumon pig", "say end"], commands=[{"at": 1, "run": "stop"}])))
            with redirect_stdout(out): self.assertEqual(ck.main(["check", str(path)]), 0)
        said = [l for l in out.getvalue().splitlines() if "!" in l]
        self.assertEqual(len(said), 3, said)
        self.assertIn('finish: "boss" is not a command of plain Minecraft', said[0])
        self.assertIn('Did you mean "summon"', said[1])
        self.assertIn("function-permission-level=4", said[2])
        self.fails("one command for each pair of quotes", finish="say a\nsay b")

    def test_bad_direction_is_noticed(self):
        notes = " ".join(first(shots=[{"seconds": 1, "from": [0, 64, 0], "to": [60, 64, 0], "look": [0, 64, 90]}], captions=[{"text": "x " * 80, "for": 1}]).notes)
        for words in ("too short", "blocks a second", "nobody can read"): self.assertIn(words, notes)


class PackTests(unittest.TestCase):
    def test_every_called_function_exists(self):
        packs = ck.build(scene(start=["first_join", "trigger", {"near": [0, 64, 0]}], doubles=True, finish="say end", captions=[{"at": 1, "text": "Xin chào", "who": "Mira"}],
                               actors={"mira": {"at": [0, 64, 5], "do": [{"walk": [[4, 64, 5]]}, {"face": "camera"}, {"pose": "crouching"}, {"hold": "minecraft:lantern"}]}},
                               sounds=[{"sound": "minecraft:block.bell.use"}], leave_at=[0, 64, 0, 90, 0]))
        have = {n.split("/function/")[1][:-11] for n in packs.data if n.endswith(".mcfunction")}
        called = {m for body in packs.data.values() if isinstance(body, str) for m in re.findall(r"function film:([a-z0-9_/]+)", body)}
        self.assertEqual(called - have, set())
        self.assertIn("one/first", have)
        json.dumps({k: v for k, v in packs.data.items() if not isinstance(v, str)})

    def test_camera_gets_one_exact_place_each_tick_and_a_hard_cut(self):
        packs = ck.build(scene())
        ticks = [l for k in range(4) for l in lines(packs, f"one/second/{k}")]
        moves = [l for l in ticks if "run tp @e[type=minecraft:item_display,tag=film.cam" in l]
        self.assertEqual(len(moves), 39 + 1)                        # the second shot stands still
        durations = [re.search(r"matches (\d+) .*teleport_duration set value (\d)", l).groups() for l in ticks if "teleport_duration" in l]
        self.assertEqual(durations, [("39", "0"), ("41", "3")])

    def test_a_far_cut_waits_in_the_dark(self):
        x = first(shots=[{"seconds": 2, "from": [0, 70, 0], "look": [5, 65, 20]}, {"seconds": 2, "from": [500, 70, 0], "look": [505, 65, 20]}])
        self.assertTrue(x.shots[1].far)
        self.assertEqual(x.level[39], ck.FADES)

    def test_place_and_mode_come_back(self):
        packs = ck.build(scene())
        text = "\n".join(lines(packs, "save"))
        for word in ("playerGameType", "abilities.flying", "Dimension", "Rotation[1]"): self.assertIn(word, text)
        self.assertIn("~$(x) ~$(y) ~$(z)", "\n".join(lines(packs, "home/go")))
        self.assertIn("gamemode survival @s", "\n".join(lines(packs, "home/mode")))
        self.assertIn("function film:stop_all", lines(packs, "load"))

    def test_commands_of_plugins_do_not_stop_the_pack_from_loading(self):
        """A function is read before the plugins start: one unknown command outside of a macro line, and the server drops the file."""
        packs = ck.build(scene(finish=["/say end", 'execute positioned ^ ^ ^8 run boss spawn "a b"', "whitelist off"],
                               commands=[{"at": 1, "run": "boss skill x"}, {"at": 1, "as": "viewer", "run": ["eco give me 5", "give @s minecraft:stick"]}]))
        for name, body in packs.data.items():
            if not name.endswith(".mcfunction"): continue
            for line in body.splitlines():
                if line and line[0] not in "#$": self.assertIn(ck.command_word(line), ck.VANILLA, f"{name}: {line}")
        self.assertEqual(lines(packs, "plugin")[-1], "$$(run)")
        self.assertEqual(lines(packs, "one/finish")[1:], ["say end", 'function film:plugin {run:"execute positioned ^ ^ ^8 run boss spawn \\"a b\\""}', 'function film:plugin {run:"whitelist off"}'])
        text = "\n".join(lines(packs, "one/second/1"))
        self.assertIn('at @s run function film:plugin {run:"eco give me 5"}', text)
        self.assertIn("at @s run give @s minecraft:stick", text)
        self.assertNotIn("data/film/function/plugin.mcfunction", ck.build(scene(finish="say end")).data)

    def test_the_command_behind_execute_is_found(self):
        for line, word in {"say run boss": "say", "execute as @a at @s run boss spawn x": "boss", "execute if entity @e[name=\"a run b\"] run say hi": "say",
                           "execute as @a run return run execute at @s run eco give": "eco", "return 1": "return", "execute if entity @p": "execute",
                           'execute if data storage a:b {t:"\\" run x"} run minecraft:say a': "minecraft:say", "return fail": "return"}.items():
            self.assertEqual(ck.command_word(line), word, line)

    def test_actors_make_a_second_viewer_wait(self):
        self.assertNotIn("one/wait", "\n".join(lines(ck.build(scene()), "one/start")))
        self.assertIn("one/wait", "\n".join(lines(ck.build(scene(actors={"a": {"at": [0, 64, 5]}})), "one/start")))

    def test_black_covers_every_window_and_moves_no_text(self):
        s = ck.Screen("film")
        for p in s.providers[:-1]: self.assertLessEqual(p["ascent"], p["height"])
        back, letter, on = s.words["film.dark.10"]
        width = int(.5 + 8 * 2200 / 4) + 1
        self.assertGreaterEqual(width, 3840)
        self.assertEqual(s.advances[back] + width + s.advances[on], 0)

    def test_no_resource_pack_when_nothing_needs_one(self):
        self.assertEqual(ck.build(scene(bars=False, fade=0)).resources, {})
        self.assertIn("assets/film/font/screen.json", ck.build(scene()).resources)

    def test_a_hard_cut_back_to_the_player(self):
        packs = ck.build(scene(fade=[.4, 0]))
        x = packs.spec.scenes[0]
        self.assertEqual((x.level[0] > 0, x.level[-1]), (True, 0))
        self.assertEqual(lines(packs, "one/back"), ["execute if score @s film.t matches 0.. run tag @s remove film.back"])

    def test_bars_leave_room_on_a_small_screen(self):
        self.assertLess(ck.BAR_HEIGHT * 2 / 240, .25)               # 1280x720 with automatic GUI scale has 240 pixels

    def test_two_languages(self):
        packs = ck.build(scene(titles=[{"at": 0, "text": {"en": "Harbour", "vi": "Bến Cảng"}}]))
        self.assertIn("Bến Cảng", packs.resources["assets/film/lang/vi_vn.json"].values())

    def test_long_captions_are_split_between_words(self):
        x = first(shots=[{"seconds": 20, "from": [0, 64, 0], "look": [0, 64, 9]}], captions=[{"text": "một hai ba bốn năm sáu bảy tám chín mười " * 3}])
        self.assertEqual(len(x.captions), 3)
        self.assertEqual(" ".join(c[2] for c in x.captions), ("một hai ba bốn năm sáu bảy tám chín mười " * 3).strip())
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(x.captions, x.captions[1:])))

    def test_items_with_components(self):
        self.assertEqual(ck.item('minecraft:stick[custom_name="a,b",enchantments={sharpness:1}]'),
                         '{id:"minecraft:stick",count:1,components:{"minecraft:custom_name":"a,b","minecraft:enchantments":{sharpness:1}}}')

    def test_input_is_not_changed_and_output_is_the_same_twice(self):
        spec = scene(captions=[{"text": "a"}])
        before = copy.deepcopy(spec)
        a, b = ck.build(spec), ck.build(spec)
        self.assertEqual(spec, before)
        self.assertEqual(ck.zipped(a.data), ck.zipped(b.data))


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        m = Kit("beast", density=1)
        m.bone("root", (0, 0, 0))
        m.bone("head", (0, 20, 0), "root")
        m.cube("root", "body", (-6, 0, -6), (6, 20, 6), flat(tone("b8433a")))
        m.cube("head", "skull", (-4, 20, -4), (4, 28, 4), flat(tone("4a78d8")))
        for name, loop in (("idle", True), ("spawn", False)):
            c = Clip(m, name, 1.0, loop)
            c.rot("head", (0, (0, 0, 0)), (.5, (20, 0, 0)), (1, (0, 0, 0)))
            c.done()
        cls.model = Path(cls.tmp.name) / "beast.bbmodel"
        m.save(cls.model)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def spec(self): return scene(actors={"beast": {"model": str(self.model), "at": [0, 64, 5], "do": [{"at": 0, "clip": "spawn"}]}})

    def test_a_model_that_stays_stands_there_in_idle(self):
        spec = self.spec()
        spec["scenes"]["one"]["actors"]["beast"].update(stay=True, do=[{"at": 0, "clip": "spawn"}, {"at": 1.5, "walk": [[4, 64, 5]]}])
        packs = ck.build(spec)
        have = {n.split("/")[1] + ":" + n.split("/function/")[1][:-11] for n in packs.data if n.endswith(".mcfunction")}
        text = "\n".join(lines(packs, "one/stay"))
        self.assertIn("positioned ^4 ^64 ^5", text)
        self.assertEqual({m for m in re.findall(r"function (\S+)", text)} - have, set())
        self.assertIn("film_m:film/beast_idle/start", text)
        self.assertIn("run function film:one/stay", "\n".join(lines(packs, "over")))
        self.assertIn("tag=film.left", "\n".join(lines(packs, "stop_all")))

    def test_only_a_looping_clip_can_stay(self):
        spec = self.spec()
        spec["scenes"]["one"]["actors"]["beast"].update(stay=True, do=[{"at": 3.5, "clip": "spawn"}])
        with self.assertRaises(ck.Problem) as e: ck.build(spec)
        self.assertIn("looping clip", str(e.exception))

    def test_clip_goes_over_into_idle(self):
        x = ck.read(self.spec()).scenes[0]
        self.assertEqual(x.actors["beast"].clips, [(0, "spawn"), (21, "idle")])
        packs = ck.build(self.spec())
        self.assertEqual(packs.data["data/minecraft/tags/function/tick.json"]["values"], ["film_m:tick", "film:tick"])
        self.assertTrue(any(k.startswith("assets/film_m/models/") for k in packs.resources))

    def test_preview_shows_the_model(self):
        x = ck.read(self.spec()).scenes[0]
        with_it, x.actors = np.array(cp.frame(x, 60, (160, 90))), {}
        self.assertGreater((with_it != np.array(cp.frame(x, 60, (160, 90)))).any(2).sum(), 4)

    def test_the_box_of_a_target_never_hides_an_actor(self):
        def seen(at, target=(0, 65, 5), size=4, tick=60):
            """Share of the picture that the box changes, with the actor in it."""
            spec, box = self.spec(), cp.draw_target
            spec["scenes"]["one"]["actors"]["beast"]["at"] = list(at)
            spec["scenes"]["one"]["shots"][0] = {"seconds": 2, "move": "orbit", "target": list(target), "size": size}
            x, pictures = ck.read(spec).scenes[0], []
            for cp.draw_target in (box, lambda *a: None): pictures.append(np.array(cp.frame(x, tick, (160, 90))))
            cp.draw_target = box
            return (pictures[0] != pictures[1]).any(2).mean()
        self.assertEqual(seen((0, 64, 5)), 0)                       # in the orbit around him and in the shot after it
        self.assertEqual(seen((0, 64, 5), tick=20), 0)
        self.assertGreater(seen((12, 64, 5)), .001)                 # he stands elsewhere: the box says how large the target is
        self.assertEqual(seen((3, 60, 5), (0, 70, 5), 20), 0)       # inside a tower

    def test_blocks_of_a_map_hide_an_actor(self):
        import map_builder as mb
        x = ck.read(self.spec()).scenes[0]
        shots = []
        for wall in (False, True):
            m = mb.Map(40, 80, 80)
            m.a[63, :, :] = m.id("stone")
            if wall: m.a[64:70, 15 - m.z0, :] = m.id("stone")      # between the camera at z 30 and the model at z 5
            view = cp.deep_renderer(m)
            with_it = np.array(cp.frame(x, 60, (160, 90), view))
            actors, x.actors = x.actors, {}
            shots.append((with_it != np.array(cp.frame(x, 60, (160, 90), view))).any(2).sum())
            x.actors = actors
        self.assertGreater(shots[0], 4)
        self.assertEqual(shots[1], 0)

    def test_sheet(self):
        out = Path(self.tmp.name) / "strip.png"
        cp.sheet(ck.read(self.spec()).scenes[0], out, frames=2, size=(160, 90))
        with Image.open(out) as page: self.assertGreater(page.height, 400)


class ShowcaseTests(unittest.TestCase):
    def test_both_examples_are_read_without_a_warning(self):
        for name in ("tour", "boss"):
            path = ROOT / "showcase/cutscene" / f"{name}.json"
            if path.is_file():
                for x in ck.read(path).scenes: self.assertEqual(x.notes, [], name)


if __name__ == "__main__":
    unittest.main()
