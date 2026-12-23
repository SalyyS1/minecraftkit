from __future__ import annotations

import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import clip_pack as cp  # noqa: E402
from model_kit import Clip, Kit, flat, matrix, tone  # noqa: E402

RED, BLUE = tone("b8433a"), tone("4a78d8")
SECONDS = 2.0


def small_kill(folder: Path) -> Path:
    """A hand on an arm grabs a victim, a glowing ring flashes, a spark exists only on the website."""
    m = Kit("kill_effect_test", density=1)
    m.bone("root", (0, 0, 0))
    m.bone("victim", (0, 0, 0), "root")
    m.cube("victim", "body", (-4, 0, -2), (4, 32, 2), flat(RED))
    m.bone("arm", (10, 0, 0), "root", rot=(0, 30, 0))
    m.cube("arm", "upper", (8, 0, -2), (12, 20, 2), flat(RED))
    m.bone("cuff", (10, 20, 0), "arm", rot=(0, 0, 20))              # never moves on its own: joins the arm
    m.cube("cuff", "cuff", (7, 19, -3), (13, 22, 3), flat(BLUE), rot=("x", 22.5))
    m.bone("hand", (10, 22, 0), "arm")
    m.cube("hand", "palm", (7, 22, -1), (13, 28, 1), flat(RED))
    m.cube("hand", "shell", (13, 28, 1), (7, 22, -1), flat(BLUE))   # inside out
    m.bone("ring", (0, 1, 0), "root")
    m.cube("ring", "ring", (-20, 1, -20), (20, 1, 20), flat(BLUE), glow=True)
    m.bone("web_spark", (0, 5, 0), "root")
    m.cube("web_spark", "spark", (0, 5, 0), (1, 6, 1), flat(BLUE), glow=True)
    c = Clip(m, "kill", SECONDS)
    c.rot("arm", (0, (0, 0, 0)), (.5, (0, 0, -70), "in"), (1.2, (0, 200, -40)), (2, (0, 200, 0)))
    c.scale("arm", (0, 1), (1.7, 1), (1.95, 0, "in"), (2, 0))
    c.rot("hand", (0, (0, 0, 0)), (.6, (80, 0, 0), "back"), (2, (80, 0, 0)))
    c.pos("ring", (0, (0, 0, 0)), (.9, (0, 0, 0)), (.95, (0, 12, 0), "hold"), (2, (0, 12, 0)))
    c.scale("ring", (0, 0), (.95, 0), (1.1, 1, "out"), (1.4, 0), (2, 0))
    c.pos("victim", (0, (0, 0, 0)), (.5, (0, 0, 0)), (1.2, (4, 16, -8)))
    c.rot("victim", (0, (0, 0, 0)), (.5, (0, 0, 0)), (1.2, (0, 90, 0)))
    c.scale("victim", (0, 1), (1.2, 1), (1.4, 0, "in"), (2, 0))
    c.done()
    path = folder / "kill_effect_test.bbmodel"
    m.save(path, named=("shell",))
    return path


def numbers(name: str, line: str) -> np.ndarray:
    return np.array([float(x.rstrip("f")) for x in re.search(name + r":\[([^\]]+)\]", line)[1].split(",")])


def pose(line: str):
    q = numbers("left_rotation", line)
    return numbers("translation", line), q / np.linalg.norm(q), numbers("scale", line)


def outline(elements) -> np.ndarray:
    """Corners of all elements of an item model, in blocks around the display."""
    out = []
    for e in elements:
        a, b = np.array(e["from"]), np.array(e["to"])
        pts = np.array(np.meshgrid(*zip(a, b))).reshape(3, -1).T
        r = e.get("rotation")
        if r:
            ang = [r["angle"] if r.get("axis") == x else r.get(x, 0) if "axis" not in r else 0 for x in "xyz"]
            pts = (pts - r["origin"]) @ matrix(ang).T + r["origin"]
        out.append((pts - 8) / 16)
    return np.vstack(out)


class Replay:
    """Runs the functions of one film the way server and client do."""

    def __init__(self, packs, film, ns="kill_effect"):
        self.fn = {k.split("/function/")[1][:-11]: v.splitlines() for k, v in packs.data.items() if k.endswith(".mcfunction")}
        self.film, self.ns = film, ns
        start = next(line for line in self.fn[f"film/{film.id}/start"] if line.startswith("summon"))
        self.now, self.goal = {}, {}
        for p in film.parts:
            self.now[p.name] = pose(start.split(f'"{ns}.p.{p.name}"')[1])
        self.other = []

    def at(self, tick: int) -> None:
        self.call(f"film/{self.film.id}/run", tick, None)

    def call(self, name: str, tick: int, rider) -> None:
        for line in self.fn[name]:
            if self.line(line, tick, rider): return

    def line(self, line: str, tick: int, rider) -> bool:
        m = re.match(r"execute if score @s \S+ matches (\d+)?(\.\.)?(\d+)? run (.*)", line)
        if m:
            low, dots, high = m[1], m[2], m[3]
            if not (int(low or 0) <= tick <= int(high or (10 ** 9 if dots else low))): return False
            return self.line(m[4], tick, rider)
        if line.startswith("return run "):
            self.line(line[11:], tick, rider)
            return True
        m = re.match(rf"execute if entity @s\[tag={self.ns}\.p\.(\w+)\] run (.*)", line)
        if m: return self.line(m[2], tick, rider) if m[1] == rider else False
        if line.startswith("execute on passengers "):
            rest = line[len("execute on passengers "):]
            for p in self.film.parts: self.line(rest[4:] if rest.startswith("run ") else "execute " + rest, tick, p.name)
            return False
        if line.startswith(f"function {self.ns}:film/"):
            self.call(line.split(":", 1)[1], tick, rider)
            return False
        if line.startswith("data merge entity @s"):
            self.goal[rider] = (tick, int(re.search(r"interpolation_duration:(\d+)", line)[1]), self.now[rider], pose(line))
            return False
        self.other.append((tick, line))
        return False

    def settle(self, tick: int) -> None:
        """What the client shows at the end of this tick."""
        for name, (start, length, old, new) in self.goal.items():
            self.now[name] = cp.between(old, new, min(1, (tick + 1 - start) / length) if length else 1)


class ClipPackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.model = small_kill(Path(cls.tmp.name))
        cls.effects = [{"id": "test", "number": 7, "name": {"en": "Grab", "vi": "Tóm"}, "sounds": [{"at": .5, "sound": "minecraft:block.anvil.land", "volume": .5, "pitch": 2}],
                        "particles": [{"at": 1, "particle": "minecraft:flame", "count": 5, "spread": .2, "y": 1}]}]
        cls.films = cp.kill_films([cls.model], cls.effects)
        cls.packs = cp.build(cls.films, "kill_effect", kill=True)
        cls.film = cls.films[0]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_parts_are_the_moving_bones(self) -> None:
        self.assertEqual(sorted(p.name for p in self.film.parts), ["arm", "hand", "ring"])
        self.assertEqual(self.packs.report[0]["notes"], [])

    def test_the_client_sees_the_clip(self) -> None:
        """Replays all commands with the client's interpolation and compares every corner with the model."""
        rig, replay = self.film.rig, Replay(self.packs, self.film)
        poses = rig.poses(rig.clips["kill"])
        worst = 0
        for tick in range(int(SECONDS * 20)):
            replay.at(tick)
            replay.settle(tick)
            for p in self.film.parts:
                M, _, P = poses[p.anchor][tick + 1]
                if np.abs(M).max() < .01: continue
                model = self.packs.resources[f"assets/kill_effect/models/item/test/{p.name}.json"]
                pts = outline(model["elements"])
                move, q, size = replay.now[p.name]
                shown = move + cp.turned(q, pts @ cp.FLIP * size)
                true = (P / 16 + (pts * p.factor) @ M.T) @ cp.FLIP
                worst = max(worst, np.linalg.norm(shown - true, axis=1).max() * 16)
        self.assertLess(worst, cp.TOL * 1.5)

    def test_far_fewer_updates_than_ticks_and_none_while_hidden(self) -> None:
        r = self.packs.report[0]
        self.assertLess(r["updates"], r["without_thinning"] * .6)
        ring = [t for t, _, _ in self.film.keys["ring"]]
        self.assertTrue(ring and min(ring) >= 17 and max(ring) <= 28, ring)

    def test_a_hidden_part_waits_at_its_next_place(self) -> None:
        low, high = self.film.start["ring"][0][1], self.film.keys["ring"][-1][2][0][1]
        self.assertAlmostEqual(low, 13, 3)
        self.assertAlmostEqual(high, 13, 3)

    def test_rest_rotation_and_joined_bone(self) -> None:
        """The cuff hangs on the arm with its own rest rotation: its corners stay where the model has them."""
        rig, arm = self.film.rig, next(p for p in self.film.parts if p.name == "arm")
        pts = outline(self.packs.resources["assets/kill_effect/models/item/test/arm.json"]["elements"][1:2]) * 16 * arm.factor
        Ra, Rc = matrix((0, 30, 0)), matrix((0, 0, 20))
        cube = np.array(np.meshgrid((7, 13), (19, 22), (-3, 3))).reshape(3, -1).T
        turned = (cube - (10, 20.5, 0)) @ matrix((22.5, 0, 0)).T + (10, 20.5, 0)
        true = ((turned - (10, 20, 0)) @ Rc.T + (0, 20, 0)) @ Ra.T
        near = [np.linalg.norm(pts @ Ra.T - t, axis=1).min() for t in true]
        self.assertLess(max(near), .01)
        self.assertIsNotNone(rig.find("cuff"))

    def test_glow_and_inside_out_cubes(self) -> None:
        ring = self.packs.resources["assets/kill_effect/models/item/test/ring.json"]
        self.assertTrue(all(e["light_emission"] == 15 for e in ring["elements"]))
        hand = self.packs.resources["assets/kill_effect/models/item/test/hand.json"]["elements"]
        self.assertNotIn("light_emission", hand[0])
        shell = [e for e in hand if e["name"] == "shell"]
        self.assertEqual(len(shell), 6)
        low = min(e["from"][2] for e in shell)
        inner = next(e for e in shell if e["from"][2] == e["to"][2] == low)
        self.assertEqual(list(inner["faces"]), ["south"])              # the wall in front is seen from behind
        for e in hand + ring["elements"]:
            self.assertTrue(all(-16 <= v <= 32 for v in e["from"] + e["to"]))

    def test_glow_shader_can_stay_out(self) -> None:
        shader = "assets/minecraft/shaders/core/rendertype_item_entity_translucent_cull.fsh"
        self.assertIn(shader, self.packs.resources)
        glow = np.array(Image.open(io.BytesIO(self.packs.resources["assets/kill_effect/textures/item/test_1.png"])))
        self.assertEqual(set(np.unique(glow[..., 3])) - {0}, {253})
        plain = cp.resources(self.films, "kill_effect", shader=False)
        self.assertFalse([f for f in plain if "shaders" in f])

    def test_body_follows_and_leaves(self) -> None:
        replay = Replay(self.packs, self.film)
        for tick in range(int(SECONDS * 20)): replay.at(tick)
        body = [(t, line) for t, line in replay.other if "mannequin" in line]
        self.assertTrue(body[-1][1].endswith("run function kill_effect:vanish"))
        self.assertLessEqual(body[-1][0], 28)
        moves = [line for lines in replay.fn.values() for line in lines if "tp @s ^" in line]
        self.assertTrue(any(line.endswith("tp @s ^-0.25 ^1 ^0.5 ~-90 0") for line in moves), moves[-3:])   # model east 4, up 16, north 8, a quarter turn to the left
        self.assertTrue(any("playsound minecraft:block.anvil.land player @a ~ ~1 ~ 0.5 2" in line and t == 10 for t, line in replay.other))
        self.assertTrue(any("particle minecraft:flame ~ ~1 ~ 0.2 0.2 0.2 0 5" in line and t == 20 for t, line in replay.other))

    def test_names_that_functions_use_exist(self) -> None:
        fn = {k.split("/function/")[1][:-11] for k in self.packs.data if k.endswith(".mcfunction")}
        text = "\n".join(v for v in self.packs.data.values() if isinstance(v, str))
        used = set(re.findall(r"function kill_effect:([a-z0-9_/]+)", text))
        self.assertEqual(used - fn, set())
        for hook in ("died", "kill", "mob"):
            self.assertIn(self.packs.data[f"data/kill_effect/advancement/{hook}.json"]["rewards"]["function"].split(":")[1], fn)
        items = set(re.findall(r'"minecraft:item_model":"kill_effect:([a-z0-9_/]+)"', text))
        self.assertTrue(items and all(f"assets/kill_effect/items/{i}.json" in self.packs.resources for i in items))

    def test_bone_names_never_meet_the_tags_of_the_pack(self) -> None:
        """A bone called head or root must not be found by the lines that remove the helper of that name."""
        text = "\n".join(v for k, v in self.packs.data.items() if k.endswith(".mcfunction"))
        bones = {t for tags in re.findall(r"Tags:\[([^\]]+)\],item:", text) for t in re.findall(r'"([^"]+)"', tags)} - {"kill_effect", "kill_effect.part"}
        self.assertEqual({t.split(".")[1] for t in bones}, {"p"})
        self.assertFalse({t for t in re.findall(r"tag=!?([a-z_.0-9]+)", text) if not t.startswith("kill_effect.p.")} & bones)

    def test_menu_and_languages(self) -> None:
        menu = self.packs.data["data/kill_effect/dialog/menu.json"]
        self.assertEqual([b["action"]["command"] for b in menu["actions"]], [f"trigger kill_effect set {k}" for k in (7, 99, 0)])
        vi = self.packs.resources["assets/kill_effect/lang/vi_vn.json"]
        en = self.packs.resources["assets/kill_effect/lang/en_us.json"]
        self.assertEqual(set(vi), set(en))
        self.assertEqual(vi["kill_effect.effect.test"], "Tóm")

    def test_the_box_of_the_server_is_never_shown_and_costs_nothing(self) -> None:
        raw = json.loads(self.model.read_text(encoding="utf-8"))
        face = next(f for e in raw["elements"] for f in e["faces"].values() if f["texture"] is not None)
        box = {"name": "hitbox", "type": "cube", "uuid": "box", "from": [-90, 0, -90], "to": [90, 90, 90], "faces": {"north": face, "up": face}}
        head = {**box, "uuid": "head box"}
        raw["elements"] += [box, head]
        raw["outliner"].insert(0, {"name": "hitbox", "uuid": "g1", "origin": [0, 20, 0], "children": ["box"]})
        raw["outliner"][-1]["children"].append({"name": "b_head", "uuid": "g2", "origin": [0, 20, 0], "children": ["head box"]})
        film = cp.kill_films([self.model], self.effects)[0]
        film.rig = cp.Rig(raw)
        self.assertEqual({k: v for k, v in cp.measure(film).items() if k != "notes"}, {k: v for k, v in cp.measure(self.film).items() if k != "notes"})
        self.assertEqual([p.name for p in film.parts], [p.name for p in self.film.parts])

    def test_a_model_may_call_its_clip_otherwise(self) -> None:
        self.assertEqual(cp.kill_films([self.model], [{**self.effects[0], "clip": "idle"}])[0].clip, "idle")

    def test_plain_clips_loop(self) -> None:
        m = Kit("wheel", density=1)
        m.bone("wheel", (0, 8, 0))
        m.cube("wheel", "disc", (-8, 0, -1), (8, 16, 1), flat(RED))
        Clip(m, "turn", 2, loop=True).spin("wheel", 1, axis=2).done()
        path = Path(self.tmp.name) / "wheel.bbmodel"
        m.save(path)
        film = cp.Film(cp.Rig(path), "turn", "wheel/turn")
        packs = cp.build([film], "clips")
        run = packs.data["data/clips/function/film/wheel/turn/run.mcfunction"]
        self.assertIn("matches 40.. run scoreboard players set @s clips.t 0", run)
        self.assertNotIn("mannequin", "".join(v for v in packs.data.values() if isinstance(v, str)))
        q = [k[2][1] for k in film.keys["wheel"]]
        self.assertGreaterEqual(len(q), 3)                             # one full turn cannot be a single step
        self.assertLess(cp.gap(film.keys["wheel"][-1][2], film.start["wheel"], film.parts[0].box), .01)

    def test_reading_keys(self) -> None:
        z = np.zeros(3)
        keys = [(0, z, z, "linear"), (1, z + 2, z + 4, "step"), (2, z + 8, z + 8, "linear")]
        self.assertAlmostEqual(cp.value(keys, .5)[0], 1)
        self.assertAlmostEqual(cp.value(keys, 1.5)[0], 4)
        self.assertAlmostEqual(cp.value(keys, 5)[0], 8)
        for _ in range(20):
            r = matrix(np.random.default_rng(3).uniform(-180, 180, 3))
            v = np.array([[1.0, 2, 3]])
            np.testing.assert_allclose(cp.turned(cp.quat(r), v), v @ r.T, atol=1e-9)

    def test_blockbench_5_file_reads_the_same(self) -> None:
        """Version 5 keeps bone data in `groups` and does not mirror the axes."""
        raw = json.loads(self.model.read_text(encoding="utf-8"))
        groups = []

        def strip(node):
            if isinstance(node, str): return node
            groups.append({k: v for k, v in node.items() if k != "children"})
            return {"uuid": node["uuid"], "children": [strip(c) for c in node["children"]]}
        raw["outliner"] = [strip(n) for n in raw["outliner"]]
        raw["groups"] = groups
        raw["meta"]["format_version"] = "5.0"
        for a in raw["animations"]:
            for b in a["animators"].values():
                for k in b["keyframes"]:
                    p = k["data_points"][0]
                    if k["channel"] != "scale": p["x"] = str(-p["x"])      # values may be text
                    if k["channel"] == "rotation": p["y"] = -p["y"]
        old, new = cp.Rig(self.model), cp.Rig(raw)
        a, b = old.poses(old.clips["kill"]), new.poses(new.clips["kill"])
        for u in a:
            for (m, _, p), (m2, _, p2) in zip(a[u], b[u]):
                np.testing.assert_allclose(m, m2, atol=1e-9)
                np.testing.assert_allclose(p, p2, atol=1e-9)

    def test_warnings(self) -> None:
        m = Kit("bad", density=1)
        m.bone("a", (0, 0, 0))
        m.bone("b", (0, 4, 0), "a")
        m.cube("b", "c", (-1, 4, -1), (1, 9, 1), flat(RED))
        c = Clip(m, "kill", 1)
        c.scale("a", (0, 1), (1, (3, 1, 1)))
        c.rot("b", (0, (0, 0, 0)), (1, (0, 0, 45)))
        c.done()
        path = Path(self.tmp.name) / "bad.bbmodel"
        m.save(path)
        notes = " ".join(cp.measure(cp.Film(cp.Rig(path), "kill", "bad", victim="victim"))["notes"])
        for word in ("cannot shear", "still visible", "no bone named victim"): self.assertIn(word, notes)
        self.assertRegex(notes, r"b: uneven scale .* up to \d\.\d units off")
        with self.assertRaises(ValueError): cp.measure(cp.Film(cp.Rig(path), "walk", "bad"))
        with self.assertRaises(ValueError): cp.build([], "x")

    def test_shear_is_measured_at_the_corners(self) -> None:
        """The same slant is half a unit on a small part, which nobody sees, and five on a large one."""
        slant = np.array([[1, .1, 0], [.1, 1, 0], [0, 0, 1.0]])
        corners = np.array(np.meshgrid(*[(-1.0, 1.0)] * 3)).reshape(3, -1).T
        for size in (3, 30):
            self.assertAlmostEqual(cp.shear([(np.eye(3), np.eye(3), np.zeros(3)), (slant, np.eye(3), np.zeros(3))], corners * size), .1 * size * 2 ** .5)
        self.assertLess(.1 * 3 * 2 ** .5, cp.SHEAR)

    def changed(self, name: str, change) -> Path:
        """A copy of the wheel or any small model with something done to its JSON."""
        m = Kit("wheel", density=1)
        m.bone("wheel", (0, 8, 0))
        m.cube("wheel", "disc", (-8, 0, -1), (8, 16, 1), flat(RED))
        for clip in ("turn", "rest"): Clip(m, clip, 2, loop=True).spin("wheel", 1, axis=2).done()
        path = Path(self.tmp.name) / f"{name}.bbmodel"
        m.save(path)
        raw = json.loads(path.read_text(encoding="utf-8"))
        change(raw)
        path.write_text(json.dumps(raw), encoding="utf-8")
        return path

    def test_formulas_move_and_unreadable_ones_are_named(self) -> None:
        def key(x):
            def change(raw):
                for clip in raw["animations"]:
                    for bone in clip["animators"].values():
                        bone["keyframes"] = [{"channel": "rotation", "time": 0, "interpolation": "linear", "data_points": [{"x": "0", "y": "0", "z": x}]}]
            return change
        rig = cp.Rig(self.changed("formula", key("math.sin(query.anim_time * 90) * 30")))
        poses = rig.poses(rig.clips["turn"])[rig.find("wheel")]
        for tick, angle in ((0, 0), (20, 30), (40, 0)):
            np.testing.assert_allclose(poses[tick][1], matrix((0, 0, angle)), atol=1e-6)
        film = cp.Film(rig, "turn", "a")
        self.assertFalse([n for n in cp.measure(film)["notes"] if "ignored" in n])
        self.assertTrue(film.keys["wheel"])
        rig = cp.Rig(self.changed("unknown", key("query.ground_speed * 4")))
        notes = " ".join(cp.measure(cp.Film(rig, "turn", "a"))["notes"])
        self.assertIn("wheel: 1 key value(s)", notes)
        self.assertIn("query.ground_speed", notes)

    def test_molang(self) -> None:
        for text, want in (("1 + 2 * 3", 7), ("-(2 - 5) / 2", 1.5), ("Math.cos(180)", -1), ("query.anim_time > 1 ? 4 : 8", 4), ("math.clamp(9, 0, 5);", 5),
                           ("2 - 1 - 1", 0), ("!q.anim_time || 0 && 1", 0), ("math.lerp(0, 10, .5)", 5), ("1 <= 2", 1)):
            self.assertAlmostEqual(cp.molang(text)(2.0), want, msg=text)
        for text in ("variable.x", "math.sin(", "1 +", "__import__('os')", "math.random(0, 1)", "math.sin()", "2 2", "math.sqrt(-1)"):
            with self.assertRaises(ValueError, msg=text): cp.molang(text)(0.0)

    def test_every_clip_gets_an_id_of_its_own(self) -> None:
        def rename(a, b):
            return lambda raw: [clip.update(name=n) for clip, n in zip(raw["animations"], (a, b))]
        ids = lambda path, clips=None: [f.id for f in cp.clip_films([path], clips)]
        accents = self.changed("Rồng Đỏ", rename("Đi bộ", "đi bộ"))
        self.assertEqual(ids(accents), ["rong_do/di_bo", "rong_do/di_bo_2"])
        self.assertEqual(ids(accents, ["đi bộ"]), ["rong_do/di_bo_2"])       # the same id when it is exported alone
        kanji = self.changed("kanji", rename("走る", "待機"))
        self.assertEqual(ids(kanji), ["kanji/clip", "kanji/clip_2"])
        self.assertEqual(ids(kanji, ["走る=run", "待機=idle"]), ["kanji/run", "kanji/idle"])
        self.assertEqual([f.id for f in cp.clip_films([kanji, kanji])][2], "kanji_2/clip")
        cp.main(["pack", str(Path(self.tmp.name) / "kanji-out"), str(kanji)])
        with self.assertRaisesRegex(ValueError, "a/b .* a/b"): cp.build([cp.Film(cp.Rig(kanji), "走る", "a/b"), cp.Film(cp.Rig(kanji), "待機", "a/b")])
        self.assertEqual(cp.short("kill_effect_Hố đen.bbmodel"), "ho_den")

    def test_missing_pictures_meshes_and_bare_cubes_are_said(self) -> None:
        def no_picture(raw): raw["textures"][0].update(source="", name="C:\\art\\skin.png")
        path = self.changed("loose", no_picture)
        with self.assertRaisesRegex(SystemExit, "skin.png is not inside"): cp.main(["check", str(path)])
        Image.new("RGBA", (64, 64), (200, 60, 50, 255)).save(path.parent / "skin.png")
        self.assertEqual(cp.Rig(path).textures[0]["w"], 64)

        def mesh(raw): raw["elements"].append({"type": "mesh", "uuid": "x", "name": "sail", "vertices": {}, "faces": {}})
        self.assertIn("1 mesh stays out (sail)", cp.measure(cp.Film(cp.Rig(self.changed("mesh", mesh)), "turn", "a"))["notes"][0])

        def bare(raw):
            for face in raw["elements"][0]["faces"].values(): face["texture"] = None
        with self.assertRaisesRegex(SystemExit, "nothing to see"): cp.main(["pack", str(Path(self.tmp.name) / "bare"), str(self.changed("bare", bare))])

        def none(raw): raw["animations"] = []
        with self.assertRaisesRegex(SystemExit, "has no animation"): cp.main(["check", str(self.changed("still", none))])

    def test_command_line_writes_the_same_bytes_twice(self) -> None:
        got = []
        for k in "ab":
            out = Path(self.tmp.name) / k
            cp.main(["kill", str(out), str(self.model)])
            got.append([(out / f"kill_effect-{w}.zip").read_bytes() for w in ("resourcepack", "datapack")])
        self.assertEqual(got[0], got[1])
        names = zipfile.ZipFile(io.BytesIO(got[0][1])).namelist()
        self.assertIn("pack.mcmeta", names)
        self.assertIn("data/minecraft/tags/function/tick.json", names)


if __name__ == "__main__":
    unittest.main()
