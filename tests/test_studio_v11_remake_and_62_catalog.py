"""Integration tests for MinecraftKit v11.2.0 Studio, PixelFX engine, Remaker v3 (clean_dejam), Judge v8.0 Clean-Skin + judge_ui_pack, and 83-preset catalog."""

from __future__ import annotations

import base64
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import mcp_server  # noqa: E402
import studio_bridge  # noqa: E402
from studio_engines import ENGINE_MODULES, load_engine  # noqa: E402


def _make_solid_png_b64(width: int = 64, height: int = 64) -> str:
    from PIL import Image

    img = Image.new("RGBA", (width, height), (140, 118, 96, 255))
    for y in range(height):
        for x in range(width):
            r = 95 + ((x * 3 + y) % 70)
            g = 85 + ((x + y * 2) % 65)
            b = 110 + ((x * 2 + y * 3) % 75)
            img.putpixel((x, y), (r, g, b, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _build_synthetic_broken_bbmodel(path: Path) -> Path:
    """Create a synthetic broken creature .bbmodel with floating parts, z-fight, bad pivot, and Molang."""
    tex_uuid = str(uuid.uuid4())
    u_torso = str(uuid.uuid4())
    u_zfight = str(uuid.uuid4())
    u_head = str(uuid.uuid4())
    u_horn_l = str(uuid.uuid4())
    u_arm_l = str(uuid.uuid4())
    u_arm_r = str(uuid.uuid4())
    u_tail1 = str(uuid.uuid4())
    u_tail2 = str(uuid.uuid4())

    def _faces(uv_box: list[float]) -> dict[str, dict[str, Any]]:
        return {
            face: {"uv": list(uv_box), "texture": 0}
            for face in ("north", "east", "south", "west", "up", "down")
        }

    # Intentionally broken:
    # - torso_zfight overlaps torso face coplanarly (coplanar Z-fight)
    # - head floats 3.0 units above torso
    # - horn_l floats 2.0 units above head
    # - arm_l and arm_r float 2.5 units away from torso with skewed UV stretch
    # - tail_2 floats detached behind tail_1
    # - animations contain raw Molang strings and off-tick timestamps
    elements = [
        {
            "name": "torso_core",
            "from": [-4.0, 4.0, -3.0],
            "to": [4.0, 14.0, 3.0],
            "origin": [0.0, 9.0, 0.0],
            "rotation": [0.0, 0.0, 0.0],
            "faces": _faces([0.0, 0.0, 16.0, 16.0]),
            "uuid": u_torso,
        },
        {
            "name": "torso_zfight_plate",
            "from": [-3.0, 5.0, -3.0],
            "to": [3.0, 13.0, -1.0],
            "origin": [0.0, 9.0, -2.0],
            "rotation": [0.0, 0.0, 0.0],
            "faces": _faces([0.0, 0.0, 12.0, 12.0]),
            "uuid": u_zfight,
        },
        {
            "name": "head_skull",
            "from": [-3.0, 17.0, -3.0],
            "to": [3.0, 23.0, 3.0],
            "origin": [0.0, 0.0, 0.0],
            "rotation": [0.0, 0.0, 0.0],
            "faces": _faces([16.0, 0.0, 28.0, 12.0]),
            "uuid": u_head,
        },
        {
            "name": "horn_left",
            "from": [-2.5, 25.0, -1.0],
            "to": [-1.0, 29.0, 1.0],
            "origin": [-1.75, 25.0, 0.0],
            "rotation": [0.0, 0.0, 0.0],
            "faces": _faces([0.0, 16.0, 2.0, 32.0]),
            "uuid": u_horn_l,
        },
        {
            "name": "arm_left_cube",
            "from": [6.5, 6.0, -1.5],
            "to": [9.5, 13.5, 1.5],
            "origin": [0.0, 0.0, 0.0],
            "rotation": [0.0, 0.0, 0.0],
            "faces": _faces([32.0, 0.0, 34.0, 28.0]),
            "uuid": u_arm_l,
        },
        {
            "name": "arm_right_cube",
            "from": [-9.5, 6.0, -1.5],
            "to": [-6.5, 13.5, 1.5],
            "origin": [0.0, 0.0, 0.0],
            "rotation": [0.0, 0.0, 0.0],
            "faces": _faces([36.0, 0.0, 38.0, 28.0]),
            "uuid": u_arm_r,
        },
        {
            "name": "tail_seg1",
            "from": [-1.5, 6.0, 5.5],
            "to": [1.5, 9.0, 11.5],
            "origin": [0.0, 7.5, 5.5],
            "rotation": [0.0, 0.0, 0.0],
            "faces": _faces([0.0, 32.0, 12.0, 44.0]),
            "uuid": u_tail1,
        },
        {
            "name": "tail_seg2",
            "from": [-1.0, 6.5, 14.0],
            "to": [1.0, 8.5, 19.0],
            "origin": [0.0, 7.5, 14.0],
            "rotation": [0.0, 0.0, 0.0],
            "faces": _faces([16.0, 32.0, 24.0, 40.0]),
            "uuid": u_tail2,
        },
    ]

    b_root = str(uuid.uuid4())
    b_body = str(uuid.uuid4())
    b_head = str(uuid.uuid4())
    b_arm_l = str(uuid.uuid4())
    b_arm_r = str(uuid.uuid4())
    b_tail1 = str(uuid.uuid4())
    b_tail2 = str(uuid.uuid4())

    outliner = [
        {
            "name": "root",
            "origin": [0.0, 0.0, 0.0],
            "rotation": [0.0, 0.0, 0.0],
            "uuid": b_root,
            "export": True,
            "children": [
                {
                    "name": "body",
                    "origin": [0.0, 9.0, 0.0],
                    "rotation": [0.0, 0.0, 0.0],
                    "uuid": b_body,
                    "export": True,
                    "children": [
                        u_torso,
                        u_zfight,
                        {
                            "name": "head",
                            "origin": [0.0, 0.0, 0.0],
                            "rotation": [0.0, 0.0, 0.0],
                            "uuid": b_head,
                            "export": True,
                            "children": [u_head, u_horn_l],
                        },
                        {
                            "name": "arm_left",
                            "origin": [0.0, 0.0, 0.0],
                            "rotation": [0.0, 0.0, 0.0],
                            "uuid": b_arm_l,
                            "export": True,
                            "children": [u_arm_l],
                        },
                        {
                            "name": "arm_right",
                            "origin": [0.0, 0.0, 0.0],
                            "rotation": [0.0, 0.0, 0.0],
                            "uuid": b_arm_r,
                            "export": True,
                            "children": [u_arm_r],
                        },
                        {
                            "name": "tail_1",
                            "origin": [0.0, 7.5, 5.5],
                            "rotation": [0.0, 0.0, 0.0],
                            "uuid": b_tail1,
                            "export": True,
                            "children": [
                                u_tail1,
                                {
                                    "name": "tail_2",
                                    "origin": [0.0, 7.5, 14.0],
                                    "rotation": [0.0, 0.0, 0.0],
                                    "uuid": b_tail2,
                                    "export": True,
                                    "children": [u_tail2],
                                },
                            ],
                        },
                    ],
                }
            ],
        }
    ]

    bb_doc = {
        "meta": {"format_version": "4.10", "model_format": "free", "box_uv": False},
        "name": "broken_synthetic_golem",
        "model_identifier": "broken_synthetic_golem",
        "resolution": {"width": 64, "height": 64},
        "elements": elements,
        "outliner": outliner,
        "textures": [
            {
                "id": "0",
                "name": "broken_synthetic_golem.png",
                "source": _make_solid_png_b64(64, 64),
                "width": 64,
                "height": 64,
                "uv_width": 64,
                "uv_height": 64,
                "uuid": tex_uuid,
            }
        ],
        "animations": [
            {
                "uuid": str(uuid.uuid4()),
                "name": "idle",
                "loop": "loop",
                "length": 1.5,
                "snapping": 24,
                "animators": {
                    b_body: {
                        "name": "body",
                        "type": "bone",
                        "keyframes": [
                            {
                                "channel": "rotation",
                                "data_points": [{"x": "math.sin(query.anim_time * 120) * 6", "y": "0", "z": "0"}],
                                "time": 0.13,
                                "interpolation": "linear",
                                "uuid": str(uuid.uuid4()),
                            },
                            {
                                "channel": "rotation",
                                "data_points": [{"x": "math.cos(query.anim_time * 120) * 6", "y": "0", "z": "0"}],
                                "time": 0.77,
                                "interpolation": "linear",
                                "uuid": str(uuid.uuid4()),
                            },
                        ],
                    }
                },
            }
        ],
    }
    path.write_text(json.dumps(bb_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return path


class StudioV11RemakeAnd62CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = mcp_server.MinecraftKitMcpServer(ROOT)

    def _call_tool(self, name: str, arguments: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], bool]:
        req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
        raw = self.server.handle_message(json.dumps(req))
        self.assertIsNotNone(raw)
        resp = json.loads(raw or "{}")
        self.assertNotIn("error", resp, f"JSON-RPC protocol error: {resp}")
        result = resp["result"]
        content = result["content"]
        text_blocks = [c for c in content if c.get("type") == "text"]
        image_blocks = [c for c in content if c.get("type") == "image"]
        self.assertTrue(text_blocks, "Expected JSON text payload in tool response")
        payload = json.loads(text_blocks[0]["text"])
        return payload, image_blocks, bool(result.get("isError", False))

    def test_v11_metadata_and_all_55_engines_importable(self) -> None:
        self.assertEqual(studio_bridge.STUDIO_BRIDGE_VERSION, "11.2.0")
        self.assertEqual(len(ENGINE_MODULES), 63)
        for new_eng in (
            "omni_centennial_masters_v79",
            "omni_skin_shader",
            "omni_anatomy_studio",
            "omni_anatomy_limbs_v92",
            "omni_anatomy_torsos_v93",
            "omni_anatomy_wings_v94",
            "omni_clean_humanoids_v95",
            "omni_clean_creatures_v95",
            "omni_material_sculptor_v12",
            "omni_bespoke_anim_v12",
            "omni_v12_exotic_icons_art",
            "omni_v12_exotic_portraits_dialog",
            "omni_v13_vanilla_scale_proofs",
            "omni_mcmodels_pixel_ui_v14",
            "omni_v14_kragan_tonal_and_subdiv",
            "omni_v14_smooth_creatures_6",
            "omni_pixelfx_engine",
            "omni_exotic_pixelfx_vfx",
            "omni_exotic_cinematic_ui",
            "omni_exotic_cinematic_3d",
            "omni_exotic_cinematic_2d",
            "omni_exotic_order_warrior",
            "omni_exotic_order_mage",
            "omni_exotic_order_ranger",
            "omni_exotic_order_rogue",
            "omni_exotic_order_druid",
            "omni_exotic_order_mystic",
            "omni_exotic_icon16_exotic_azure_resonance_vial_16",
        ):
            self.assertIn(new_eng, ENGINE_MODULES)
        self.assertIn("mc_studio_remake_model", studio_bridge.TOOL_NAMES)
        for mod_name in ENGINE_MODULES:
            mod = load_engine(mod_name)
            self.assertIsNotNone(mod)
        pfx = load_engine("omni_pixelfx_engine")
        self.assertTrue(callable(getattr(pfx, "judge_pixelfx_effect", None)))
        omj = load_engine("omni_model_judge")
        self.assertTrue(callable(getattr(omj, "judge_ui_pack", None)))

    def test_mc_studio_remake_model_end_to_end_on_broken_bbmodel(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mckit-v11-remake-") as tmp:
            tmp_path = Path(tmp)
            broken_path = _build_synthetic_broken_bbmodel(tmp_path / "broken_golem.bbmodel")
            remade_path = tmp_path / "remade_golem.bbmodel"
            preview_dir = tmp_path / "preview"

            # 1. Diagnose mode catches defects without writing output
            diag_res, _, is_err = self._call_tool(
                "mc_studio_remake_model",
                {
                    "bbmodel_path": str(broken_path),
                    "mode": "diagnose",
                    "run_judge": True,
                    "attach_preview": False,
                },
            )
            self.assertFalse(is_err, f"diagnose failed: {diag_res}")
            self.assertTrue(diag_res["ok"])
            self.assertEqual(diag_res["mode"], "diagnose")
            self.assertGreater(float(diag_res["before_diagnosis"]["floating_cube_ratio"]), 0.0)
            self.assertGreater(int(diag_res["r8_craft_before"]["molang_count"]), 0)

            # 2. Full refactor mode fixes floating, z-fights, Molang, UVs, and lifts Judge v7.2 score
            rem_res, rem_imgs, is_err = self._call_tool(
                "mc_studio_remake_model",
                {
                    "bbmodel_path": str(broken_path),
                    "output_path": str(remade_path),
                    "mode": "full_refactor",
                    "apply_r8_motion_craft": True,
                    "normalize_uvs": True,
                    "soften_planes": False,
                    "render_preview_dir": str(preview_dir),
                    "run_judge": True,
                    "attach_preview": True,
                },
            )
            self.assertFalse(is_err, f"full_refactor failed: {rem_res}")
            self.assertTrue(rem_res["ok"])
            self.assertTrue(remade_path.is_file())
            self.assertEqual(float(rem_res["after_diagnosis"]["floating_cube_ratio"]), 0.0)
            self.assertEqual(float(rem_res["after_diagnosis"]["welded_cube_ratio"]), 1.0)
            self.assertEqual(int(rem_res["after_diagnosis"]["coplanar_zfight_pairs"]), 0)
            self.assertEqual(int(rem_res["r8_craft_after"]["molang_count"]), 0)

            v72_before = float(rem_res["judge_before"]["human_calibrated_v72_score"])
            v72_after = float(rem_res["judge_after"]["human_calibrated_v72_score"])
            self.assertGreater(
                v72_after,
                v72_before + 10.0,
                f"Expected large Judge v7.2 lift; got before={v72_before}, after={v72_after}",
            )
            self.assertGreater(float(rem_res["delta"]["human_v72_delta"]), 10.0)
            self.assertIsNotNone(rem_res["preview"])
            self.assertTrue(Path(rem_res["preview"]["comparison_png"]).is_file())
            self.assertTrue(rem_res["preview_attached"])
            self.assertEqual(len(rem_imgs), 1)
            self.assertTrue(base64.b64decode(rem_imgs[0]["data"]).startswith(b"\x89PNG"))

            # 3. Verify Remaker v3 clean_dejam mode preserves smooth atlas and exposes Judge v8.0
            dejam_path = tmp_path / "dejamed_golem.bbmodel"
            dejam_res, _, is_err = self._call_tool(
                "mc_studio_remake_model",
                {
                    "bbmodel_path": str(broken_path),
                    "output_path": str(dejam_path),
                    "mode": "clean_dejam",
                    "run_judge": True,
                    "attach_preview": False,
                },
            )
            self.assertFalse(is_err, f"clean_dejam failed: {dejam_res}")
            self.assertTrue(dejam_res["ok"])
            self.assertEqual(dejam_res["mode"], "clean_dejam")
            self.assertTrue(dejam_path.is_file())
            self.assertEqual(dejam_res["uv_repack_skip_reason"], "clean_dejam_preserves_smooth_atlas")
            self.assertEqual(int(dejam_res["after_diagnosis"]["coplanar_zfight_pairs"]), 0)
            self.assertIsInstance(dejam_res["judge_after"]["human_calibrated_v80_score"], (int, float))
            self.assertIsInstance(dejam_res["judge_after"]["v80_clean_skin_audit"], dict)
            self.assertIsInstance(dejam_res["delta"]["human_v80_delta"], (int, float))

            # 4. Verify CLI subcommand `studio_bridge.py remake`
            cli_out = tmp_path / "cli_remade.bbmodel"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(SCRIPTS / "studio_bridge.py"),
                    "remake",
                    "--bbmodel-path",
                    str(broken_path),
                    "--output-path",
                    str(cli_out),
                    "--mode",
                    "full_refactor",
                    "--no-judge",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"CLI remake failed: {proc.stderr}")
            cli_payload = json.loads(proc.stdout)
            self.assertTrue(cli_payload["ok"])
            self.assertTrue(cli_out.is_file())
            self.assertEqual(float(cli_payload["after_diagnosis"]["floating_cube_ratio"]), 0.0)

    def test_prompt_to_3d_bilingual_v110_routing_and_generation(self) -> None:
        ops = load_engine("omni_prompt_studio")
        self.assertEqual(getattr(ops, "SCHEMA_VERSION", None), "11.0")

        bilingual_cases = [
            # Wave v7.7 feathered masters
            ("boss thuy quai leviathan dai duong bien sau", "leviathan_sea_serpent_boss"),
            ("leviathan sea serpent boss", "leviathan_sea_serpent_boss"),
            ("pet tanuki hoa anh dao de thuong", "spirit_blossom_tanuki_pet"),
            ("spirit blossom tanuki pet", "spirit_blossom_tanuki_pet"),
            ("hieu ung ket lieu void eclipse ho den khong gian", "void_eclipse_singularity_kfx"),
            ("void eclipse singularity kill effect", "void_eclipse_singularity_kfx"),
            ("thu cuoi dieu hau bao to stormwing griffin", "stormwing_griffin_mount"),
            ("stormwing griffin mount", "stormwing_griffin_mount"),
            ("kiem buom tinh khong astral butterfly blade", "astral_butterfly_blade_3d"),
            ("astral butterfly blade 3d", "astral_butterfly_blade_3d"),
            ("hieu ung ket lieu phuong hoang tai sinh phoenix rebirth", "phoenix_rebirth_supernova_kfx"),
            ("phoenix rebirth supernova kill effect", "phoenix_rebirth_supernova_kfx"),
            # Wave v7.9 Centennial masters (350 bilingual prompt mappings)
            ("ruong bau tinh van", "astral_chronos_loot_crate"),
            ("astral chronos loot crate", "astral_chronos_loot_crate"),
            ("thuong kich thien than", "seraphic_valkyrie_spear_halberd_3d"),
            ("seraphic valkyrie spear halberd", "seraphic_valkyrie_spear_halberd_3d"),
            ("quai vat wendigo bang gia", "frostbound_wendigo_behemoth_boss"),
            ("frostbound wendigo behemoth boss", "frostbound_wendigo_behemoth_boss"),
            ("ca chep koi bay tren may", "celestial_cloud_koi_mount"),
            ("celestial cloud koi mount", "celestial_cloud_koi_mount"),
            ("cot da dich chuyen co dai", "ancient_waystone_obelisk_scene"),
            ("ancient waystone obelisk scene", "ancient_waystone_obelisk_scene"),
            ("hieu ung ha guc ky lan sam set", "thunder_kirin_judgment_kfx"),
            ("thunder kirin judgment kill effect", "thunder_kirin_judgment_kfx"),
            # Wave v9.6b Clean-Skin Anatomy & Smooth-Skin flagships (360 bilingual prompt mappings)
            ("nu kiem vu tinh van celestial blade dancer heroine", "celestial_blade_dancer_heroine"),
            ("celestial blade dancer heroine", "celestial_blade_dancer_heroine"),
            ("soi bac fenrir ngan ha silverfang fenrir guardian", "silverfang_fenrir_guardian"),
            ("silverfang fenrir guardian", "silverfang_fenrir_guardian"),
        ]
        for prompt_text, expected_preset in bilingual_cases:
            spec = ops.compile_prompt(prompt_text)
            self.assertEqual(
                spec.get("base_preset"),
                expected_preset,
                f"Prompt {prompt_text!r} routed to {spec.get('base_preset')} instead of {expected_preset}",
            )

        with tempfile.TemporaryDirectory(prefix="mckit-v11-prompt-") as tmp:
            res, imgs, is_err = self._call_tool(
                "mc_studio_prompt_to_3d",
                {
                    "prompt": "ruong bau tinh van",
                    "out_dir": tmp,
                    "max_rounds": 1,
                    "render_gifs": False,
                    "attach_preview": False,
                },
            )
            self.assertFalse(is_err, f"prompt_to_3d failed: {res}")
            self.assertTrue(res["ok"])
            self.assertEqual(res["semantic_spec"]["base_preset"], "astral_chronos_loot_crate")
            self.assertIsNotNone(res["human_calibrated_score"])
            self.assertIsNotNone(res["human_calibrated_v72_score"])
            self.assertIsNotNone(res["human_calibrated_v80_score"])
            self.assertIsInstance(res["v80_clean_skin_audit"], dict)
            self.assertIsNotNone(res["r8_craft_score"])
            self.assertEqual(res["obb_audit"]["bbmodel_zfights"], 0)
            self.assertEqual(len(imgs), 0)

    def test_83_preset_catalog_ecosystem_compiler_judge_v80_and_bb_plugin_v3(self) -> None:
        # 1. Verify all 83 presets (77 3D + 6 UI) exposed in catalog listing
        listed, _, is_err = self._call_tool("mc_studio_generate_3d_asset", {"action": "list"})
        self.assertFalse(is_err)
        self.assertEqual(listed["count"], 83)
        self.assertEqual(listed["count_3d"], 77)
        self.assertEqual(listed["count_ui"], 6)
        ids = {item["asset_id"] for item in listed["assets"]}
        for required_id in (
            "leviathan_sea_serpent_boss",
            "spirit_blossom_tanuki_pet",
            "stormwing_griffin_mount",
            "astral_butterfly_blade_3d",
            "void_eclipse_singularity_kfx",
            "phoenix_rebirth_supernova_kfx",
            "sakura_spirit_lantern_scene",
            "frostbound_wendigo_behemoth_boss",
            "seraphic_valkyrie_spear_halberd_3d",
            "astral_chronos_loot_crate",
            "celestial_cloud_koi_mount",
            "thunder_kirin_judgment_kfx",
            "ancient_waystone_obelisk_scene",
            "celestial_blade_dancer_heroine",
            "silverfang_fenrir_guardian",
            "exotic_warrior_solar_greatsword_3d",
            "exotic_pregame_sanctuary_menu_pack",
            "primordial_blue_geode_sanctuary_scene",
            "ornate_forge_chest_gui",
        ):
            self.assertIn(required_id, ids)

        with tempfile.TemporaryDirectory(prefix="mckit-v11-cat-") as tmp:
            tmp_path = Path(tmp)

            # 2. Generate a Wave v9.6b Clean-Skin flagship asset + 10-Plugin Ecosystem YAML/JSON compiler
            gen_res, _, is_err = self._call_tool(
                "mc_studio_generate_3d_asset",
                {
                    "action": "generate",
                    "asset_id": "celestial_blade_dancer_heroine",
                    "out_dir": str(tmp_path / "gen"),
                    "compile_ecosystem_configs": True,
                    "render_gifs": False,
                    "attach_preview": False,
                },
            )
            self.assertFalse(is_err, f"generate_3d_asset failed: {gen_res}")
            self.assertTrue(gen_res["ok"])
            self.assertTrue(Path(gen_res["bbmodel_path"]).is_file())
            eco = gen_res["ecosystem_configs"]
            self.assertIsInstance(eco, dict)
            self.assertTrue(eco["ok"])
            self.assertGreaterEqual(int(eco["total_files"]), 30)
            self.assertEqual(len(eco["validation_errors"]), 0)

            # 3. Judge v7.1 + v7.2 + v8.0 Clean-Skin + R8 craft scoring via mc_studio_judge_model
            j_res, _, is_err = self._call_tool(
                "mc_studio_judge_model",
                {
                    "mode": "3d",
                    "model_path": gen_res["bbmodel_path"],
                    "render_size": 128,
                    "anim_frames": 12,
                    "attach_preview": False,
                },
            )
            self.assertFalse(is_err, f"judge_model failed: {j_res}")
            self.assertTrue(j_res["ok"])
            self.assertIsInstance(j_res["human_calibrated_score"], (int, float))
            self.assertIsInstance(j_res["human_calibrated_v72_score"], (int, float))
            self.assertIsInstance(j_res["human_calibrated_v80_score"], (int, float))
            self.assertIsInstance(j_res["r8_craft_score"], (int, float))
            self.assertIsInstance(j_res["v72_critic_calibrated_audit"], dict)
            self.assertIn("human_calibrated_v72_score", j_res["v72_critic_calibrated_audit"])
            self.assertIsInstance(j_res["v80_clean_skin_audit"], dict)
            self.assertEqual(j_res["v80_clean_skin_audit"].get("audit_version"), "8.0")
            self.assertIn("human_calibrated_v80_score", j_res["v80_clean_skin_audit"])

            # 4. Blockbench Desktop Plugin v3.0.0 with all 11 actions
            exp_res, _, is_err = self._call_tool(
                "mc_studio_export_bb_plugin",
                {
                    "action": "plugin",
                    "out_dir": str(tmp_path / "bb_v3"),
                },
            )
            self.assertFalse(is_err, f"export_bb_plugin failed: {exp_res}")
            self.assertTrue(exp_res["ok"])
            self.assertEqual(exp_res["plugin_version"], "3.0.0")
            self.assertEqual(exp_res["action_count"], 11)
            actions = exp_res["plugin"]["actions"]
            self.assertEqual(len(actions), 11)
            self.assertIn("omni_weld_and_fix_pivots", actions)
            plugin_js = Path(exp_res["plugin"]["path"])
            self.assertTrue(plugin_js.is_file())
            if shutil.which("node"):
                chk = subprocess.run(
                    ["node", "--check", str(plugin_js)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(chk.returncode, 0, f"node --check failed: {chk.stderr}")


if __name__ == "__main__":
    unittest.main()
