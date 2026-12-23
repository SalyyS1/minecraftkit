from __future__ import annotations

import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from clip_pack import Rig, ticks_of  # noqa: E402
from model_craft_check import measure  # noqa: E402
from model_kit import (CLEAR, Clip, Kit, Limb, arc, art, cloth, curve, euler, flat, flipbook, hand, item_model, matrix,  # noqa: E402
                       sheet_png, thin, tone)

RED = tone("b8433a")


def puppet() -> tuple[Kit, Limb]:
    """A trunk with one arm (shoulder 20 high, 6 + 6 units long), a tail and a loose ball."""
    m = Kit("puppet", density=1)
    m.bone("body", (0, 8, 0))
    m.cube("body", "trunk", (-3, 8, -2), (3, 20, 2), cloth(RED, "t"))
    m.bone("arm", (4, 20, 0), "body")
    m.cube("arm", "upper", (3, 14, -1), (5, 20, 1), flat(RED))
    m.bone("fore", (4, 14, 0), "arm")
    m.cube("fore", "lower", (3, 8, -1), (5, 14, 1), flat(RED))
    m.bone("hand", (4, 8, 0), "fore")
    m.cube("hand", "palm", (3, 6, -1), (5, 8, 1), flat(RED))
    m.bone("tail", (0, 9, 2), "body")
    m.cube("tail", "tail", (-1, 8, 2), (1, 10, 9), flat(RED))
    m.bone("ball", (6, 10, -6))
    m.cube("ball", "ball", (5, 9, -7), (7, 11, -5), flat(RED))
    return m, Limb("arm", "fore", "hand", (4, 6.5, 0), (1, -1, 1))


def corners(cube: dict) -> np.ndarray:
    lo, hi, o = (np.array(cube[k], float) for k in ("from", "to", "origin"))
    pts = np.array([[(lo, hi)[i][0], (lo, hi)[j][1], (lo, hi)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)])
    return (pts - o) @ matrix(cube["rotation"]).T + o


def reached(m: Kit) -> np.ndarray:
    """Where every cube of the finished file stands, tick by tick, whatever its tree looks like."""
    with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
        m.save(Path(folder) / "m.bbmodel", names="keep")
        rig = Rig(Path(folder) / "m.bbmodel")
    out = []
    for clip in rig.clips.values():
        poses = rig.poses(clip)
        for i in range(ticks_of(clip) + 1):
            out.append(sorted(tuple(np.round((P + (corners(c) - rig.bones[u].origin) @ M.T).ravel(), 2) + 0.0) for u in rig.order for M, _, P in [poses[u][i]] for c in rig.bones[u].cubes))
    return np.array(out)


class TreeTests(unittest.TestCase):
    def scene(self) -> Kit:
        m, limb = puppet()
        m.bone("root", (0, 0, 0))
        m.bone("ring", (0, 1, 0), "root")
        m.cube("ring", "ring", (-4, 1, -4), (4, 1, 4), flat(RED))
        m.bone("horn", (2, 20, 0), "body", rot=(20, 0, 35))
        m.cube("horn", "horn", (1, 20, -1), (3, 25, 1), flat(RED), rot=("y", 30))
        with redirect_stdout(io.StringIO()):
            c = Clip(m, "slam", 1.0)
            c.rot("body", (0, 0), (.4, (30, 10, 0)), (.7, 0)).scale("ring", (0, 0), (.3, 1), (.75, 0)).rot("arm", (0, 0), (.5, (0, 0, 60)), (.7, 0))
            c.done(trim=True)
        self.length = c.length
        return m

    def test_tidying_the_tree_changes_nothing_one_sees(self) -> None:
        m = self.scene()
        before = reached(m)
        self.assertEqual(sorted(m.join_still()), ["fore", "hand", "horn", "tail"])
        m.folder("vfx")
        m.regroup({"ring": "vfx", "ball": "root"})
        m.unwrap("root")
        m.rename({"arm": "right_arm"})
        self.assertEqual({n: up for n, up in m.parents().items()}, {"body": None, "right_arm": "body", "ball": None, "vfx": None, "ring": "vfx"})
        np.testing.assert_allclose(reached(m), before, atol=.02)

    def test_a_tidying_that_would_show_is_refused(self) -> None:
        m = self.scene()
        for act, words in ((lambda: m.regroup({"ball": "body"}), "moves or is turned"), (lambda: m.regroup({"body": "arm"}), "hangs on it"), (lambda: m.unwrap("body"), "has a job"), (lambda: m.rename({"arm": "tail"}), "same name")):
            with self.assertRaises(ValueError) as e: act()
            self.assertIn(words, str(e.exception))
        self.assertNotIn("horn", m.join_still(keep=["horn"]))

    def test_a_clip_ends_with_its_motion(self) -> None:
        self.scene()
        self.assertEqual(self.length, .75)
        m, _ = puppet()
        with redirect_stdout(io.StringIO()) as said: Clip(m, "hit", 1.0).rot("body", (0, 0), (.45, (30, 0, 0))).done()
        self.assertIn("nothing moves after 0.45 s", said.getvalue())
        self.assertEqual(m.anims[-1]["length"], 1.0)

    def test_hitbox_and_points(self) -> None:
        m, _ = puppet()
        m.hitbox(12, 24, eyes=20); m.point("fire_point", (0, 20, -4), "body")
        with redirect_stdout(io.StringIO()): m.join_still()
        self.assertEqual(m.bones["hitbox"]["origin"], [0, 20, 0])
        self.assertIn("fire_point", m.bones)
        box = m.cubes[-1]
        self.assertEqual((box["from"], box["to"], {f["texture"] for f in box["faces"].values()}), ([-6, 0, -6], [6, 24, 6], {None}))
        self.assertEqual(len(item_model(m)[0]["elements"]), 6 + 1)

    def test_a_prop_in_a_folder_is_placed_like_one_at_the_top(self) -> None:
        m, _ = puppet()
        m.folder("vfx"); m.bone("coin", (0, 0, 0), "vfx")
        c = Clip(m, "toss", .5).place("coin", lambda t: ((0, 10 * t, 0), (0, 0, 0)))
        np.testing.assert_allclose(c.point("coin", (0, 0, 0), .5), (0, 5, 0))
        c.rot("body", (0, 0), (.5, (20, 0, 0)))
        with self.assertRaises(AssertionError): c.place("tail", lambda t: ((0, 0, 0), (0, 0, 0)))


class ColourTests(unittest.TestCase):
    def test_tone_rises_and_keeps_the_base(self) -> None:
        self.assertEqual(RED[2][:3], (0xB8, 0x43, 0x3A))
        light = [sum(c[:3]) for c in RED]
        self.assertEqual(light, sorted(light))
        self.assertGreater(RED[4][1] - RED[4][2], RED[0][1] - RED[0][2])  # highlight moves towards orange

    def test_art_draws_on_one_face_only(self) -> None:
        paint = art(["x."], {"x": RED[4]}, flat(RED, 0))
        self.assertEqual(paint("north", (0, 0, 0), 0, 0, 4, 4), RED[4])
        self.assertEqual(paint("north", (0, 0, 0), 1, 0, 4, 4), RED[0])
        self.assertEqual(paint("south", (0, 0, 0), 0, 0, 4, 4), RED[0])


class ShapeTests(unittest.TestCase):
    def test_skirt_flares_and_closes_at_the_corners(self) -> None:
        for top, bottom in ((10, 2), (2, 10)):
            m = Kit("skirt", density=2)
            m.bone("b", (0, 0, 0))
            m.skirt("b", "s", (1, 0), top, bottom, (3, 2), flat(RED))
            pts = np.vstack([corners(c) for c in m.cubes])
            wide = 8 * np.tan(np.radians(22.5))
            self.assertAlmostEqual(pts[:, 0].max(), 1 + 3 + wide, 2)
            self.assertAlmostEqual(pts[:, 2].min(), -2 - wide, 2)
            self.assertAlmostEqual(pts[:, 1].min(), 2, 2)
            self.assertAlmostEqual(pts[:, 1].max(), 10, 2)
            self.assertTrue(any((img[..., 3] == 0).any() for img, _ in m.tiles))

    def test_ring_blocks_sit_on_the_circle(self) -> None:
        for axis in (0, 1, 2):
            m = Kit("ring", density=1)
            m.bone("b", (0, 0, 0))
            m.ring("b", "r", (0, 0), 8, 2, 0, 2, flat(RED), axis=axis, sides=16)
            keep = [i for i in range(3) if i != axis]
            mid = np.array([corners(c).mean(axis=0)[keep] for c in m.cubes])
            np.testing.assert_allclose(np.linalg.norm(mid, axis=1), 8, atol=1e-6)
            self.assertEqual(len({tuple(p) for p in mid.round(3)}), 16)
            self.assertLessEqual(max(abs(a) for c in m.cubes for a in c["rotation"]), 45)

    def test_cone_is_as_wide_as_it_says(self) -> None:
        m = Kit("cone", density=2)
        m.bone("b", (0, 0, 0))
        m.cone("b", "roof", (0, 0), 10, 6, 2, flat(RED), angle=45)
        self.assertEqual(len(m.cubes), 8)
        pts = np.vstack([corners(c) for c in m.cubes])
        self.assertAlmostEqual(pts[:, 2].min(), -6, 4)
        self.assertAlmostEqual(pts[:, 1].min(), 6, 4)

    def test_bevel_keeps_the_size(self) -> None:
        m = Kit("bevel", density=1)
        m.bone("b", (0, 0, 0))
        m.bevel("b", "x", (-4, 0, -3), (4, 6, 3), 1, flat(RED))
        pts = np.vstack([corners(c) for c in m.cubes])
        np.testing.assert_allclose(pts.min(axis=0), (-4, 0, -3), atol=1e-6)
        np.testing.assert_allclose(pts.max(axis=0), (4, 6, 3), atol=1e-6)


class MotionTests(unittest.TestCase):
    def test_curve_holds_without_overshoot(self) -> None:
        f = curve([(0, (0, 0, 0)), (1, (10, 0, 0)), (2, (10, 0, 0)), (3, (0, 0, 0))])
        values = [f(t / 20)[0] for t in range(61)]
        self.assertLessEqual(max(values), 10 + 1e-9)
        self.assertGreaterEqual(min(values), -1e-9)
        self.assertEqual(f(1.5)[0], 10)

    def test_euler_undoes_matrix(self) -> None:
        for angles in ((10, 20, 30), (-120, 40, 170), (0, -80, 5)):
            np.testing.assert_allclose(matrix(euler(matrix(angles))), matrix(angles), atol=1e-9)

    def test_thin_keeps_the_shape(self) -> None:
        points = [(i / 20, (min(i, 10), 0, 0)) for i in range(21)]
        self.assertEqual([t for t, _ in thin(points, .01)], [0, .5, 1])

    def test_hand_reaches_while_the_body_moves(self) -> None:
        m, arm = puppet()
        c = Clip(m, "work", 2, loop=True)
        c.sway("body", rot=(8, 10, 0))
        goal = (5, 14, -8)
        c.reach(arm, (0, goal, (0, 1, 0), (0, 0, -1)))
        for t in (0, .4, 1.1, 1.75):
            np.testing.assert_allclose(c.point("hand", arm.grip, t), goal, atol=1e-6)
        np.testing.assert_allclose(c.world("hand", 7)[1], hand((0, 1, 0), (0, 0, -1)), atol=1e-6)

    def test_carried_prop_stays_in_the_hand_and_returns(self) -> None:
        m, arm = puppet()
        c = Clip(m, "work", 2, loop=True)
        up, fw = (0, 1, 0), (0, 0, -1)
        c.reach(arm, (0, (6, 10, -6), up, fw), (.5, (6, 10, -6), up, fw), (1, (6, 18, -7), up, fw), (1.5, (6, 10, -6), up, fw))
        c.carry("ball", arm, (.5, 1.5))
        np.testing.assert_allclose(c.point("ball", (6, 10, -6), 1), (6, 18, -7), atol=1e-6)
        np.testing.assert_allclose(c.point("ball", (6, 10, -6), 2), (6, 10, -6), atol=1e-6)

    def test_tail_lags_and_the_loop_closes(self) -> None:
        m, _ = puppet()
        c = Clip(m, "idle", 2, loop=True)
        c.sway("body", rot=(0, 30, 0))
        c.dangle("tail", tip=(0, 9, 9), stiff=60)
        lag = c.ch[("tail", "rotation")][:, 1]
        self.assertGreater(np.abs(lag).max(), 4)
        self.assertAlmostEqual(lag[0], lag[-1], 6)
        c.done()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.bbmodel"
            m.save(str(path))
            clip = measure(json.loads(path.read_text(encoding="utf-8")))["clips"][0]
        self.assertEqual(clip["open_tracks"], 0)

    def test_same_pose_with_other_angles_closes_the_loop(self) -> None:
        m, _ = puppet()
        c = Clip(m, "work", 1, loop=True)
        c.put("arm", "rotation", np.array([(180 * i / 20, 180 * i / 20, 180 * i / 20) for i in range(21)], float))
        c.done()
        keys = next(iter(m.anims[0]["animators"].values()))["keyframes"]
        self.assertEqual(keys[-2]["interpolation"], "step")
        self.assertEqual(keys[-1]["data_points"][0], keys[0]["data_points"][0])

    def test_arc_peaks_in_the_middle(self) -> None:
        np.testing.assert_allclose(arc((0, 0, 0), (4, 0, 0), 10, .5), (2, 10, 0))


class ItemModelTests(unittest.TestCase):
    def test_big_model_shrinks_into_the_box(self) -> None:
        m = Kit("shelf", density=1)
        m.bone("root", (0, 0, 0))
        m.bone("door", (10, 0, 0), "root", rot=(0, 30, 0))
        m.cube("root", "back", (-20, 0, -2), (20, 60, 2), flat(RED))
        m.cube("door", "leaf", (10, 0, 0), (20, 30, 1), flat(RED))
        m.cube("door", "lamp", (12, 8, -1), (14, 10, 0), flat(RED), glow=True)
        model, factor = item_model(m, texture="demo:item/shelf", center=(0, 30, 0), names="keep")
        flatten = [v for e in model["elements"] for k in ("from", "to") for v in e[k]]
        self.assertGreaterEqual(min(flatten), -16)
        self.assertLessEqual(max(flatten), 32)
        self.assertGreater(factor, 1)
        named = {e["name"]: e for e in model["elements"]}
        leaf, lamp = named["leaf"], named["lamp"]
        self.assertEqual((leaf["rotation"]["axis"], leaf["rotation"]["angle"]), ("y", 30))
        self.assertEqual(lamp["light_emission"], 15)
        self.assertEqual(model["textures"], {"0": "demo:item/shelf", "1": "demo:item/shelf_e", "particle": "demo:item/shelf"})
        self.assertTrue(sheet_png(m, 1).startswith(b"\x89PNG"))

    def test_flipbook_keeps_the_layout_of_every_frame(self) -> None:
        def build(m: Kit, k: int) -> None:
            m.bone("b", (0, 0, 0))
            m.plane("b", "flame", (-3, 0, 0), (3, 8, 0), lambda f, p, u, v, w, h: RED[k + 1] if v >= 4 * k else CLEAR, glow=True)
        model, factor, png, meta = flipbook(build, 3, "demo:item/fire", ticks=2)
        sheet = np.asarray(Image.open(io.BytesIO(png)))
        side = meta["animation"]["height"]
        self.assertEqual(sheet.shape[:2], (3 * side, side))
        u1, v1, u2, v2 = (round(x * side / 16) for x in model["elements"][0]["faces"]["north"]["uv"])
        self.assertEqual((u2 - u1, v2 - v1), (12, 16))
        for k in range(3):
            tile = sheet[k * side + v1:k * side + v2, u1:u2]
            self.assertEqual(int((tile[..., 3] == 0).sum()), 4 * k * 12)
            self.assertEqual(tuple(int(c) for c in tile[-1, 0]), RED[k + 1])
        self.assertEqual(set(model["textures"].values()), {"demo:item/fire"})
        self.assertEqual(factor, 1)

    def test_skipped_bones_stay_out(self) -> None:
        m, _ = puppet()
        model, _ = item_model(m, skip=["arm", "ball"], names="keep")
        self.assertEqual({e["name"] for e in model["elements"]}, {"trunk", "tail"})

    def test_part_can_be_exported_alone(self) -> None:
        m, _ = puppet()
        model, _ = item_model(m, bones=["arm"], center=(4, 20, 0), names="keep")
        self.assertEqual([e["name"] for e in model["elements"]], ["upper", "lower", "palm"])
        self.assertEqual(model["elements"][0]["to"][1], 8)


class GuideTests(unittest.TestCase):
    def test_boss_downloads_are_the_files_of_the_site(self) -> None:
        """The guide of the installed kit is the only way to the bosses: address, version and checksum have to fit."""
        guide = (ROOT / "references/boss-craft.md").read_text(encoding="utf-8")
        name, version = re.search(r"downloads/(BossStage-([0-9.]+)\.jar)\)", guide).groups()
        if not (ROOT / "site/downloads").is_dir(): self.skipTest("the installed kit has no site")
        jar = ROOT / "site/downloads" / name
        self.assertIn(hashlib.sha256(jar.read_bytes()).hexdigest(), guide)
        self.assertEqual([p.name for p in jar.parent.glob("BossStage-*.jar")], [name])
        self.assertIn(f"version={version}\n", (ROOT / "showcase/bosses/plugin/gradle.properties").read_text(encoding="utf-8"))
        with zipfile.ZipFile(jar) as z:
            inside = {Path(n).stem for n in z.namelist() if n.startswith("content/bosses/") and n.endswith(".json")}
        self.assertEqual(inside, set(re.findall(r"^\| `(boss_\w+)` \|", guide, re.M)))
        for name in re.findall(r"`([a-z-]+\.zip)`", (ROOT / "references/models-and-animation.md").read_text(encoding="utf-8")):
            self.assertTrue((ROOT / "site/downloads" / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
