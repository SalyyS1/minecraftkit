from __future__ import annotations

import base64
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import model_craft_check as craft  # noqa: E402

PRIORS = json.loads(craft.PRIORS.read_text(encoding="utf-8"))


def png(width: int = 16, height: int = 16) -> str:
    buffer = io.BytesIO()
    Image.new("RGBA", (width, height), (120, 80, 40, 255)).save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def cube(uuid: str, low: list[float], high: list[float], rotation: list[float] | None = None) -> dict:
    width, height = high[0] - low[0], high[1] - low[1]
    return {"uuid": uuid, "type": "cube", "from": low, "to": high, "rotation": rotation or [0, 0, 0],
            "faces": {"north": {"uv": [0, 0, width, height], "texture": 0}}}


def model(last_key: float = 0.0, head_origin: list[float] | None = None) -> dict:
    def key(time: float, x: float) -> dict:
        return {"channel": "rotation", "time": time, "data_points": [{"x": x, "y": "0", "z": 0}]}
    return {
        "resolution": {"width": 16, "height": 16},
        "textures": [{"source": png(), "width": 16, "uv_width": 16}],
        "elements": [cube("a", [-4, 0, -4], [4, 8, 4]), cube("b", [-3, 7, -3], [3, 13, 3])],
        "outliner": [{"uuid": "body", "name": "body", "origin": [0, 0, 0], "children": [
            "a", {"uuid": "head", "name": "head", "origin": head_origin or [0, 8, 0], "children": ["b"]}]}],
        "animations": [{"name": "idle", "loop": "loop", "length": 2, "animators": {
            "head": {"keyframes": [key(0, 0), key(1, 8), key(2, last_key)]}}}],
    }


def fixes(data: dict, target: tuple[int, ...] = (1, 21, 4), kind: str = "pet") -> set[str]:
    return {f["metric"] for f in craft.review(craft.measure(data), kind, PRIORS, target) if f["level"] == "FIX"}


class ModelCraftCheckTests(unittest.TestCase):
    def test_sound_model_has_nothing_to_fix(self) -> None:
        metrics = craft.measure(model())
        self.assertEqual(fixes(model()), set())
        self.assertEqual(metrics["joint_overlap"], 1.0)
        self.assertEqual(metrics["density_match"], 1.0)
        self.assertEqual(metrics["detached_pivots"], [])

    def test_open_loop_is_reported_but_full_turn_is_not(self) -> None:
        self.assertIn("loop", fixes(model(last_key=20)))
        self.assertNotIn("loop", fixes(model(last_key=360)))

    def test_symmetric_spin_and_respawning_particle_are_not_open_loops(self) -> None:
        self.assertNotIn("loop", fixes(model(last_key=-90)))
        data = model(last_key=20)
        data["animations"][0]["animators"]["head"]["keyframes"] += [
            {"channel": "scale", "time": time, "data_points": [{"x": size, "y": size, "z": size}]} for time, size in ((0, 1), (2, 0))]
        self.assertNotIn("loop", fixes(data))

    def test_cube_rotation_limits_follow_target_version(self) -> None:
        data = model()
        data["elements"][1]["rotation"] = [10, 0, 60]
        self.assertEqual(fixes(data), {"off_grid", "over_45", "multi_axis"})
        self.assertEqual(fixes(data, (1, 21, 6)), {"over_45", "multi_axis"})
        self.assertEqual(fixes(data, (1, 21, 11)), set())

    def test_detached_pivot_and_missing_idle(self) -> None:
        self.assertEqual(craft.measure(model(head_origin=[0, 40, 0]))["detached_pivots"], ["head"])
        data = model()
        data["animations"] = []
        self.assertIn("idle", fixes(data))
        self.assertNotIn("idle", fixes(data, kind="weapon"))

    def test_blockbench_five_groups_match_nested_outliner(self) -> None:
        data = model()
        body = data["outliner"][0]
        head = body["children"][1]
        data["groups"] = [{k: g[k] for k in ("uuid", "name", "origin")} for g in (body, head)]
        data["outliner"] = [{"uuid": "body", "children": ["a", {"uuid": "head", "children": ["b"]}]}]
        self.assertEqual(craft.measure(data), craft.measure(model()))

    def test_rich_models_are_not_called_too_many_cubes(self) -> None:
        metrics = craft.measure(model())
        def told(kind: str, count: int) -> bool:
            return any(f["metric"] == "cubes" for f in craft.review({**metrics, "cubes": count}, kind, PRIORS, (1, 21, 11)))
        self.assertEqual([told("vfx", n) for n in (2, 50, 765, 900)], [True, False, False, True])
        self.assertEqual([told("npc", n) for n in (2, 50, 306, 400)], [True, False, False, True])
        self.assertTrue(told("pet", 150))                          # no finished pet with more: the downloads decide

    def test_priors_are_ordered_and_cover_every_kind(self) -> None:
        self.assertEqual(set(PRIORS["kinds"]), set(craft.KINDS))
        for bands in PRIORS["kinds"].values():
            for metric, band in bands.items():
                if metric != "models":
                    values = [band[f"p{p}"] for p in (10, 25, 50, 75, 90)]
                    self.assertEqual(values, sorted(values), metric)

    def test_command_line_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            path = Path(folder) / "m.bbmodel"
            path.write_text(json.dumps(model()), encoding="utf-8")
            self.assertEqual(craft.main([str(path), "--kind", "pet"]), 0)
            path.write_text(json.dumps(model(last_key=20)), encoding="utf-8")
            self.assertEqual(craft.main([str(path), "--kind", "pet", "--json"]), 1)
            path.write_text("not json", encoding="utf-8")
            self.assertEqual(craft.main([str(path), "--kind", "pet"]), 2)


if __name__ == "__main__":
    unittest.main()
