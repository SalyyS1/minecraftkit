"""End-to-end MCP tests for the 14 vendored studio, devtest, world, ops, and publish tools."""

from __future__ import annotations

import base64
import gzip
import io
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import mcp_server  # noqa: E402
import studio_bridge  # noqa: E402


def _pb_varint(val: int) -> bytes:
    out = bytearray()
    n = val & 0xFFFFFFFFFFFFFFFF
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            break
    return bytes(out)


def _pb_bytes(field_num: int, payload: bytes) -> bytes:
    return _pb_varint((field_num << 3) | 2) + _pb_varint(len(payload)) + payload


def _pb_double(field_num: int, value: float) -> bytes:
    return _pb_varint((field_num << 3) | 1) + struct.pack("<d", value)


def _pb_int(field_num: int, value: int) -> bytes:
    return _pb_varint((field_num << 3) | 0) + _pb_varint(value)


def _build_synthetic_sparkprofile(path: Path) -> Path:
    """Create a valid gzipped Spark SamplerData protobuf with TPS + thread hotspot."""
    leaf = (
        _pb_double(1, 840.0)
        + _pb_bytes(3, b"gg.omnisamp.demo.LagService")
        + _pb_bytes(4, b"syncQueryDatabase")
        + _pb_int(6, 42)
    )
    root_frame = (
        _pb_double(1, 1000.0)
        + _pb_bytes(2, leaf)
        + _pb_bytes(3, b"net.minecraft.server.MinecraftServer")
        + _pb_bytes(4, b"tickServer")
    )
    thread = (
        _pb_bytes(1, b"Server thread")
        + _pb_double(2, 1000.0)
        + _pb_bytes(3, root_frame)
    )
    tps = _pb_double(1, 16.4) + _pb_double(2, 17.8) + _pb_double(3, 18.5)
    mspt_1m = _pb_double(1, 61.2) + _pb_double(2, 112.0) + _pb_double(5, 88.5)
    mspt = _pb_bytes(1, mspt_1m)
    pstats = _pb_bytes(4, tps) + _pb_bytes(5, mspt) + _pb_int(7, 45)
    meta = _pb_int(2, 1733300000000) + _pb_int(3, 4000) + _pb_bytes(8, pstats)
    class_source = _pb_bytes(1, b"gg.omnisamp.demo.LagService") + _pb_bytes(2, b"OmniDemo")
    sampler_data = _pb_bytes(1, meta) + _pb_bytes(2, thread) + _pb_bytes(3, class_source)
    path.write_bytes(gzip.compress(sampler_data))
    return path


def _build_synthetic_mca(path: Path) -> Path:
    """Create a minimal valid 1.21 Anvil r.0.0.mca region file containing chunk (0, 0)."""
    import nbtlib
    from nbtlib import Byte, Compound, Int, List, LongArray, String

    section = Compound(
        {
            "Y": Byte(0),
            "block_states": Compound(
                {
                    "palette": List[Compound]([Compound({"Name": String("minecraft:stone")})]),
                }
            ),
        }
    )
    chunk_nbt = Compound(
        {
            "DataVersion": Int(4189),
            "xPos": Int(0),
            "yPos": Int(-4),
            "zPos": Int(0),
            "Status": String("minecraft:full"),
            "sections": List[Compound]([section]),
            "block_entities": List[Compound]([]),
            "Heightmaps": Compound({"WORLD_SURFACE": LongArray([])}),
        }
    )
    buf = io.BytesIO()
    nbtlib.File(chunk_nbt).write(buf, byteorder="big")
    compressed = zlib.compress(buf.getvalue())
    chunk_payload = struct.pack(">IB", len(compressed) + 1, 2) + compressed
    padded_len = ((len(chunk_payload) + 4095) // 4096) * 4096
    sector_count = padded_len // 4096

    locations = bytearray(4096)
    timestamps = bytearray(4096)
    # Chunk (0, 0) starts at sector 2.
    loc_val = (2 << 8) | sector_count
    struct.pack_into(">I", locations, 0, loc_val)
    struct.pack_into(">I", timestamps, 0, 1733300000)

    data = bytes(locations) + bytes(timestamps) + chunk_payload + b"\x00" * (padded_len - len(chunk_payload))
    path.write_bytes(data)
    return path


def _build_synthetic_plugin_jar(path: Path) -> Path:
    """Create a minimal valid plugin JAR with plugin.yml and a tiny Java classfile."""
    # Minimal valid classfile (Java 21, major 65, class gg/omnisamp/demo/Main extends java/lang/Object)
    cp_entries = [
        b"\x07" + struct.pack(">H", 2),  # 1: Class Main
        b"\x01" + struct.pack(">H", 21) + b"gg/omnisamp/demo/Main",  # 2: Utf8
        b"\x07" + struct.pack(">H", 4),  # 3: Class Object
        b"\x01" + struct.pack(">H", 16) + b"java/lang/Object",  # 4: Utf8
    ]
    class_bytes = (
        struct.pack(">IHHH", 0xCAFEBABE, 0, 65, len(cp_entries) + 1)
        + b"".join(cp_entries)
        + struct.pack(">HHHHHHH", 0x0021, 1, 3, 0, 0, 0, 0)
    )
    plugin_yml = (
        "name: OmniDemo\n"
        "version: 1.0.0\n"
        "main: gg.omnisamp.demo.Main\n"
        "api-version: '1.21'\n"
        "folia-supported: true\n"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("plugin.yml", plugin_yml)
        zf.writestr("gg/omnisamp/demo/Main.class", class_bytes)
    return path


class StudioMcpToolsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = mcp_server.MinecraftKitMcpServer(ROOT, tools="all")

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

    def test_the_default_namespace_is_neutral_and_the_same_everywhere(self) -> None:
        defaults = {
            tool["name"]: schema["default"]
            for tool in studio_bridge.TOOL_DEFINITIONS
            for name, schema in tool["inputSchema"]["properties"].items()
            if name in ("namespace", "ecosystem_namespace") and "default" in schema
        }
        self.assertGreaterEqual(len(defaults), 2)
        self.assertEqual(set(defaults.values()), {"mypack"})
        for engine in ("omni_blockbench_studio", "omni_sound_synth", "omni_voxel_sculptor"):
            self.assertEqual(studio_bridge.load_engine(engine).NAMESPACE, "mypack", engine)

    def test_tools_list_exposes_all_14_studio_tools(self) -> None:
        resp = json.loads(
            self.server.handle_message(json.dumps({"jsonrpc": "2.0", "id": 10, "method": "tools/list"})) or "{}"
        )
        tools = resp["result"]["tools"]
        names = {t["name"] for t in tools}
        self.assertEqual(len(studio_bridge.TOOL_NAMES), 14)
        for expected in studio_bridge.TOOL_NAMES:
            self.assertIn(expected, names)

    def test_end_to_end_3d_render_audit_ui_and_pack_pipeline(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mckit-studio-e2e-") as tmp:
            tmp_path = Path(tmp)
            assets_root = tmp_path / "studio_assets"

            # 1a. List all 83 flagship studio catalog presets (77 3D + 6 UI packs)
            listed, imgs, is_err = self._call_tool("mc_studio_generate_3d_asset", {"action": "list"})
            self.assertFalse(is_err)
            self.assertTrue(listed["ok"])
            self.assertEqual(listed["count"], 83)
            self.assertEqual(listed["count_3d"], 77)
            self.assertEqual(listed["count_ui"], 6)
            self.assertEqual(len(imgs), 0)

            # 1b. Generate a corpus-calibrated 3D weapon with GIFs + inline PNG preview
            gen3d, imgs3d, is_err = self._call_tool(
                "mc_studio_generate_3d_asset",
                {
                    "action": "generate",
                    "asset_id": "solaris_greatsword_3d",
                    "out_dir": str(assets_root),
                    "render_gifs": True,
                    "gif_size": 160,
                    "gif_frames": 10,
                    "attach_preview": True,
                },
            )
            self.assertFalse(is_err, f"3D generation failed: {gen3d}")
            self.assertTrue(gen3d["ok"])
            self.assertEqual(gen3d["obb_audit"]["interpenetrating_pairs"], 0)
            self.assertEqual(gen3d["obb_audit"]["coplanar_zfight_pairs"], 0)
            self.assertTrue(Path(gen3d["bbmodel_path"]).is_file())
            self.assertTrue(Path(gen3d["mc_json_path"]).is_file())
            self.assertTrue(gen3d["preview_attached"])
            self.assertEqual(len(imgs3d), 1)
            self.assertEqual(imgs3d[0]["mimeType"], "image/png")
            self.assertTrue(base64.b64decode(imgs3d[0]["data"]).startswith(b"\x89PNG"))

            # 2. Pure-Python Blockbench GIF renderer
            render_dir = tmp_path / "renders"
            rendered, imgs_ren, is_err = self._call_tool(
                "mc_studio_render_blockbench_gifs",
                {
                    "model_path": gen3d["bbmodel_path"],
                    "mode": "both",
                    "clip": "attack",
                    "out_dir": str(render_dir),
                    "frames": 8,
                    "fps": 12,
                    "size": 160,
                    "attach_preview": True,
                },
            )
            self.assertFalse(is_err)
            self.assertTrue(rendered["ok"])
            self.assertTrue(Path(rendered["renders"]["turntable_gif"]).is_file())
            self.assertTrue(Path(rendered["renders"]["action_gif"]).is_file())
            self.assertEqual(len(imgs_ren), 1)

            # 3a. Audit clean generated .bbmodel + texture realism
            tex_path = Path(gen3d["asset_dir"]) / "solaris_greatsword_3d.png"
            audit_ok, _, is_err = self._call_tool(
                "mc_studio_audit_3d_geometry",
                {"model_path": gen3d["bbmodel_path"], "texture_path": str(tex_path)},
            )
            self.assertFalse(is_err)
            self.assertTrue(audit_ok["ok"])
            self.assertEqual(audit_ok["interpenetrating_pairs"], 0)
            self.assertEqual(audit_ok["coplanar_zfight_pairs"], 0)
            self.assertIsNotNone(audit_ok["texture_realism"])

            # 3b. Audit overlapping MC JSON inline -> catches overlap and gives fix hints
            bad_mc_json = json.dumps(
                {
                    "textures": {"0": "omnisamp:item/test"},
                    "elements": [
                        {"name": "cube_a", "from": [0, 0, 0], "to": [10, 10, 10]},
                        {"name": "cube_b", "from": [2, 2, 2], "to": [12, 12, 12]},
                    ],
                }
            )
            audit_bad, _, is_err = self._call_tool(
                "mc_studio_audit_3d_geometry",
                {"model_json": bad_mc_json, "model_format": "mc_json"},
            )
            self.assertFalse(is_err)
            self.assertFalse(audit_bad["ok"])
            self.assertGreater(audit_bad["interpenetrating_pairs"], 0)
            self.assertTrue(audit_bad["offending_pairs"])
            self.assertTrue(audit_bad["fix_hints"])

            # 4a. List 2D sprite archetypes, 22 bespoke animated sprites, & 3 UI packs
            list_2d, _, is_err = self._call_tool("mc_studio_generate_2d_or_ui_pack", {"preset": "list"})
            self.assertFalse(is_err)
            self.assertIn("sword", list_2d["sprite_archetypes"])
            self.assertEqual(len(list_2d["bespoke_32_sprites"]), 10)
            self.assertEqual(len(list_2d["vanilla_16_sprites"]), 12)
            self.assertEqual(list_2d["total_bespoke_sprites"], 22)
            self.assertEqual(len(list_2d["ui_packs"]), 6)

            # 4b. Generate 2D Oklab sprite with animation + inline PNG preview
            sprite_dir = tmp_path / "sprites"
            sp_res, sp_imgs, is_err = self._call_tool(
                "mc_studio_generate_2d_or_ui_pack",
                {
                    "mode": "sprite",
                    "archetype": "sword",
                    "theme": "solar_gold",
                    "size": 16,
                    "frames": 2,
                    "out_dir": str(sprite_dir),
                    "attach_preview": True,
                },
            )
            self.assertFalse(is_err)
            self.assertTrue(sp_res["ok"])
            self.assertTrue(Path(sp_res["sprite_png"]).is_file())
            self.assertTrue(Path(sp_res["mcmeta_path"]).is_file())
            self.assertEqual(len(sp_imgs), 1)

            # 4c. Generate Family 5 UI/HUD/Font pack into assets_root
            ui_res, ui_imgs, is_err = self._call_tool(
                "mc_studio_generate_2d_or_ui_pack",
                {
                    "mode": "ui_pack",
                    "asset_id": "ornate_forge_chest_gui",
                    "out_dir": str(assets_root),
                    "attach_preview": True,
                },
            )
            self.assertFalse(is_err)
            self.assertTrue(ui_res["ok"])
            self.assertGreaterEqual(ui_res["negative_space_glyphs"], 300)
            self.assertTrue(Path(ui_res["font_json"]).is_file())
            self.assertEqual(len(ui_imgs), 1)

            # 5. Compile & validate dual-era multi-version resource pack ZIP
            out_zip = tmp_path / "omni_studio_test.zip"
            pack_res, _, is_err = self._call_tool(
                "mc_studio_compile_multiversion_pack",
                {
                    "assets_dir": str(assets_root),
                    "out_zip": str(out_zip),
                    "namespace": "omnisamp",
                    "include_plugin_snippets": True,
                },
            )
            self.assertFalse(is_err, f"Pack compile failed: {pack_res}")
            self.assertTrue(pack_res["ok"])
            self.assertEqual(pack_res["error_count"], 0)
            self.assertTrue(out_zip.is_file())
            self.assertEqual(len(pack_res["sha256"]), 64)
            self.assertGreater(pack_res["file_count"], 5)
            self.assertIn("nexo_yml", pack_res["config_snippets"])
            self.assertIn("itemsadder_yml", pack_res["config_snippets"])
            self.assertIn("modelengine_yml", pack_res["config_snippets"])

    def test_devtest_world_spark_and_publish_tools(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mckit-ops-e2e-") as tmp:
            tmp_path = Path(tmp)

            # 6. Devtest plugin JAR + YAML Material audit + SARIF 2.1.0
            jar_path = _build_synthetic_plugin_jar(tmp_path / "OmniDemo-1.0.0.jar")
            yaml_dir = tmp_path / "menus"
            yaml_dir.mkdir()
            (yaml_dir / "shop.yml").write_text(
                "title: 'Demo Shop'\nitems:\n  sword:\n    material: DIAMOND_SWORD\n  bad:\n    material: FAKE_NONEXISTENT_MAT\n",
                encoding="utf-8",
            )
            sarif_path = tmp_path / "devtest.sarif"
            dev_res, _, is_err = self._call_tool(
                "mc_devtest_audit_plugin_jar",
                {
                    "jar_path": str(jar_path),
                    "yaml_dir": str(yaml_dir),
                    "use_javap": False,
                    "sarif_out": str(sarif_path),
                },
            )
            self.assertFalse(is_err)
            self.assertEqual(dev_res["jars_audited"], 1)
            self.assertTrue(sarif_path.is_file())
            sarif_doc = json.loads(sarif_path.read_text(encoding="utf-8"))
            self.assertEqual(sarif_doc["version"], "2.1.0")
            self.assertIsNotNone(dev_res["yaml_audit"])

            # 7. Anvil .mca inspect + dry-run patch + live patch with .bak backup
            mca_path = _build_synthetic_mca(tmp_path / "r.0.0.mca")
            insp_res, _, is_err = self._call_tool(
                "mc_world_patch_anvil_mca",
                {"region_path": str(mca_path), "action": "inspect", "center_x": 0, "center_z": 0, "radius": 16},
            )
            self.assertFalse(is_err)
            self.assertTrue(insp_res["ok"])
            self.assertGreaterEqual(insp_res["report"]["stats"]["chunks_inspected"], 1)
            self.assertEqual(insp_res["report"]["palette_frequency"].get("minecraft:stone"), 4096)

            dry_res, _, is_err = self._call_tool(
                "mc_world_patch_anvil_mca",
                {
                    "region_path": str(mca_path),
                    "action": "patch",
                    "replace_blocks": {"minecraft:stone": "minecraft:deepslate"},
                    "dry_run": True,
                },
            )
            self.assertFalse(is_err)
            self.assertTrue(dry_res["dry_run"])
            self.assertIsNone(dry_res["backup_path"])

            live_res, _, is_err = self._call_tool(
                "mc_world_patch_anvil_mca",
                {
                    "region_path": str(mca_path),
                    "action": "patch",
                    "replace_blocks": {"minecraft:stone": "minecraft:deepslate"},
                    "dry_run": False,
                    "create_backup": True,
                },
            )
            self.assertFalse(is_err)
            self.assertFalse(live_res["dry_run"])
            self.assertTrue(Path(live_res["backup_path"]).is_file())

            # 8. Binary .sparkprofile protobuf diagnosis
            spark_path = _build_synthetic_sparkprofile(tmp_path / "sample.sparkprofile")
            spark_res, _, is_err = self._call_tool(
                "mc_ops_diagnose_spark_binary",
                {"profile_path": str(spark_path), "top_hotspots": 10},
            )
            self.assertFalse(is_err)
            self.assertTrue(spark_res["ok"])
            self.assertEqual(spark_res["diagnosis"]["format"], "spark_profile")

            # 9. Single-source Markdown release bundle compiler
            md_text = (
                "# OmniDemo - High-Performance Paper & Folia Plugin\n\n"
                "Fast, zero-hardcode RPG economy toolkit built for Paper 1.21.4-1.21.11 and Folia.\n\n"
                "## Features\n"
                "- Full Chest GUI and Native 1.21.6+ Mojang Dialogs support.\n"
                "- Region-thread safe storage with async SQLite/MySQL persistence.\n"
                "- Live `/omnidemo reload` and in-game Admin Editor GUI.\n\n"
                "## Commands\n"
                "| Command | Description |\n"
                "|---|---|\n"
                "| `/omnidemo` | Open main menu |\n"
                "| `/omnidemo admin` | Open admin editor |\n"
            )
            pub_out = tmp_path / "compiled_release"
            pub_res, _, is_err = self._call_tool(
                "mc_publish_compile_bundle",
                {
                    "markdown_text": md_text,
                    "name": "OmniDemo",
                    "version": "1.2.0",
                    "price": 9.99,
                    "out_dir": str(pub_out),
                    "run_seo_audit": True,
                },
            )
            self.assertFalse(is_err)
            self.assertIn("[B]", pub_res["outputs"]["builtbybit_bbcode"].upper())
            self.assertTrue(pub_res["outputs"]["spigotmc_bbcode"])
            self.assertTrue(pub_res["outputs"]["hangar_md"])
            self.assertTrue(pub_res["outputs"]["modrinth_md"])
            self.assertTrue(pub_res["outputs"]["github_release_md"])
            self.assertLessEqual(pub_res["discord_embed_chars"], 6000)
            self.assertTrue(pub_res["written_files"])
            self.assertIsNotNone(pub_res["seo_audit"])

    def test_prompt_to_3d_voxel_judge_and_bb_plugin_tools(self) -> None:
        from studio_engines import load_engine

        # Verify omni_model_judge works 100% standalone when corpus priors file is absent.
        omj = load_engine("omni_model_judge")
        fallback_priors = omj.load_archetype_priors("/nonexistent/path/corpus_archetype_priors.json")
        self.assertEqual(fallback_priors["source_catalog"], "built_in_fallback")
        self.assertGreaterEqual(len(fallback_priors["archetypes"]), 10)

        with tempfile.TemporaryDirectory(prefix="mckit-studio-v106-") as tmp:
            tmp_path = Path(tmp)

            # 10. mc_studio_prompt_to_3d with real Vietnamese prompt + GeckoLib bundle
            p3d_dir = tmp_path / "prompt_kitsune"
            p3d_res, p3d_imgs, is_err = self._call_tool(
                "mc_studio_prompt_to_3d",
                {
                    "prompt": "H\u1ed3 ly ch\u00edn \u0111u\u00f4i l\u00f4ng tr\u1eafng tuy\u1ebft",
                    "out_dir": str(p3d_dir),
                    "max_rounds": 2,
                    "target_score": 88.0,
                    "render_gifs": True,
                    "gif_size": 160,
                    "gif_frames": 10,
                    "export_geckolib": True,
                    "attach_preview": True,
                },
            )
            self.assertFalse(is_err, f"prompt_to_3d failed: {p3d_res}")
            self.assertTrue(p3d_res["ok"])
            self.assertTrue(Path(p3d_res["bbmodel_path"]).is_file())
            self.assertTrue(Path(p3d_res["turntable_gif"]).is_file())
            self.assertTrue(Path(p3d_res["action_gif"]).is_file())
            self.assertEqual(p3d_res["obb_audit"]["bbmodel_overlaps"], 0)
            self.assertEqual(p3d_res["obb_audit"]["bbmodel_zfights"], 0)
            self.assertGreater(float(p3d_res["judge_score"]), 60.0)
            self.assertTrue(p3d_res["grade"])
            self.assertTrue(p3d_res["rounds"])
            self.assertIsInstance(p3d_res["semantic_spec"], dict)
            self.assertIsNotNone(p3d_res["geckolib"])
            self.assertTrue(p3d_res["geckolib"]["validation"]["ok"])
            self.assertTrue(Path(p3d_res["geckolib"]["geo_path"]).is_file())
            self.assertTrue(Path(p3d_res["geckolib"]["animation_path"]).is_file())
            self.assertEqual(len(p3d_imgs), 1)
            self.assertTrue(base64.b64decode(p3d_imgs[0]["data"]).startswith(b"\x89PNG"))

            # 11a. mc_studio_voxel_sculpt_3d list
            v_list, _, is_err = self._call_tool("mc_studio_voxel_sculpt_3d", {"action": "list"})
            self.assertFalse(is_err)
            self.assertTrue(v_list["ok"])
            self.assertEqual(v_list["count"], 6)

            # 11b. mc_studio_voxel_sculpt_3d preset generate with palette_override
            v_gen_dir = tmp_path / "voxel_preset"
            v_gen, v_gen_imgs, is_err = self._call_tool(
                "mc_studio_voxel_sculpt_3d",
                {
                    "action": "generate",
                    "asset_id": "shrine_kitsune_mask_3dpixel",
                    "palette_override": {"crimson_lacquer": "#C92A2A"},
                    "out_dir": str(v_gen_dir),
                    "render_gifs": True,
                    "gif_size": 160,
                    "gif_frames": 10,
                    "run_judge": True,
                    "attach_preview": True,
                },
            )
            self.assertFalse(is_err, f"voxel generate failed: {v_gen}")
            self.assertTrue(v_gen["ok"])
            self.assertEqual(v_gen["obb_audit"]["bbmodel_overlaps"], 0)
            self.assertEqual(v_gen["obb_audit"]["bbmodel_zfights"], 0)
            self.assertTrue(Path(v_gen["bbmodel_path"]).is_file())
            self.assertTrue(Path(v_gen["mc_json_path"]).is_file())
            self.assertTrue(Path(v_gen["blueprint_png"]).is_file())
            self.assertTrue(Path(v_gen["media"]["turntable_gif"]).is_file())
            self.assertTrue(Path(v_gen["media"]["action_gif"]).is_file())
            self.assertIsNotNone(v_gen["judge"])
            self.assertEqual(len(v_gen_imgs), 1)

            # 11c. mc_studio_voxel_sculpt_3d custom carve_triview blueprint carving
            triview_dir = tmp_path / "voxel_triview"
            front_grid = [
                "..GG..",
                ".GXXG.",
                "GXXXXG",
                "GXXXXG",
                ".GXXG.",
                "..GG..",
            ]
            side_grid = [
                "..GG..",
                ".XXXX.",
                "XXXXXX",
                "XXXXXX",
                ".XXXX.",
                "..GG..",
            ]
            top_grid = [
                "..GG..",
                ".XXXX.",
                "XXXXXX",
                "XXXXXX",
                ".XXXX.",
                "..GG..",
            ]
            v_carve, v_carve_imgs, is_err = self._call_tool(
                "mc_studio_voxel_sculpt_3d",
                {
                    "action": "carve_triview",
                    "name": "jade_orb_triview",
                    "front_grid": front_grid,
                    "side_grid": side_grid,
                    "top_grid": top_grid,
                    "palette_map": {"X": "#28A76E", "G": "gold_filigree"},
                    "out_dir": str(triview_dir),
                    "render_gifs": True,
                    "gif_size": 160,
                    "gif_frames": 8,
                    "run_judge": False,
                    "attach_preview": True,
                },
            )
            self.assertFalse(is_err, f"voxel carve_triview failed: {v_carve}")
            self.assertTrue(v_carve["ok"])
            self.assertEqual(v_carve["obb_audit"]["bbmodel_overlaps"], 0)
            self.assertEqual(v_carve["obb_audit"]["bbmodel_zfights"], 0)
            self.assertGreater(v_carve["decomposition"]["greedy_cuboids"], 0)
            self.assertTrue(Path(v_carve["bbmodel_path"]).is_file())
            self.assertTrue(Path(v_carve["mc_json_path"]).is_file())
            self.assertTrue(Path(v_carve["blueprint_png"]).is_file())
            self.assertEqual(len(v_carve_imgs), 1)

            # 12a. mc_studio_judge_model in 3d mode
            j3d_res, j3d_imgs, is_err = self._call_tool(
                "mc_studio_judge_model",
                {
                    "mode": "3d",
                    "model_path": v_gen["bbmodel_path"],
                    "archetype": "wearable_prop",
                    "render_size": 160,
                    "anim_frames": 12,
                    "attach_preview": True,
                },
            )
            self.assertFalse(is_err, f"judge 3d failed: {j3d_res}")
            self.assertTrue(j3d_res["ok"])
            self.assertEqual(j3d_res["mode"], "3d")
            self.assertGreater(float(j3d_res["score"]), 50.0)
            self.assertEqual(len(j3d_res["subscores"]), 7)
            self.assertIsInstance(j3d_res["prescriptions"], list)
            self.assertEqual(len(j3d_imgs), 1)
            self.assertTrue(base64.b64decode(j3d_imgs[0]["data"]).startswith(b"\x89PNG"))

            # 12b. mc_studio_judge_model in 2d mode
            sp_dir = tmp_path / "judge_sprite"
            sp_res, _, is_err = self._call_tool(
                "mc_studio_generate_2d_or_ui_pack",
                {
                    "mode": "sprite",
                    "archetype": "sword",
                    "theme": "celestial_diamond",
                    "size": 16,
                    "frames": 4,
                    "out_dir": str(sp_dir),
                    "attach_preview": False,
                },
            )
            self.assertFalse(is_err)
            j2d_res, j2d_imgs, is_err = self._call_tool(
                "mc_studio_judge_model",
                {
                    "mode": "2d",
                    "sheet_path": sp_res["sprite_png"],
                    "mcmeta_path": sp_res["mcmeta_path"],
                    "attach_preview": True,
                },
            )
            self.assertFalse(is_err, f"judge 2d failed: {j2d_res}")
            self.assertTrue(j2d_res["ok"])
            self.assertEqual(j2d_res["mode"], "2d")
            self.assertGreater(float(j2d_res["score"]), 40.0)
            self.assertEqual(len(j2d_res["subscores"]), 5)
            self.assertEqual(len(j2d_imgs), 1)

            # 13. mc_studio_export_bb_plugin exporting both .js plugin and GeckoLib bundle
            exp_dir = tmp_path / "bb_export"
            exp_res, _, is_err = self._call_tool(
                "mc_studio_export_bb_plugin",
                {
                    "action": "both",
                    "out_dir": str(exp_dir),
                    "bbmodel_path": p3d_res["bbmodel_path"],
                    "model_name": "snow_kitsune_test",
                },
            )
            self.assertFalse(is_err, f"export_bb_plugin failed: {exp_res}")
            self.assertTrue(exp_res["ok"])
            plugin_js = Path(exp_res["plugin"]["path"])
            self.assertTrue(plugin_js.is_file())
            self.assertIn("Plugin.register", plugin_js.read_text(encoding="ascii"))
            self.assertEqual(len(exp_res["plugin"]["sha256"]), 64)
            self.assertTrue(exp_res["geckolib"]["validation"]["ok"])
            self.assertTrue(Path(exp_res["geckolib"]["geo_path"]).is_file())
            self.assertTrue(Path(exp_res["geckolib"]["animation_path"]).is_file())

    def test_v107_style_schools_chroma_judge_v64_vanilla16_plugin_v25_and_turnkey_pack(self) -> None:
        from studio_engines import load_engine

        ops = load_engine("omni_prompt_studio")
        self.assertEqual(getattr(ops, "SCHEMA_VERSION", None), "11.0")

        # Verify routing across all 6 Creator Style Schools via bilingual prompts
        school_prompts = {
            "cinematic_boss": "boss rong bang den phong cach cinematic boss sieu ngau",
            "vanilla_plus": "cao den long dong co vanilla plus nhe nhang",
            "ornate_fantasy": "canh thien than vang ornate fantasy tinh xao",
            "chibi_plush": "be cao tuyet chibi bong bong de thuong",
            "anime_figurine": "vu nu hoa anh dao phong cach anime figurine",
            "animated_relic_64x": "kiem katana mat troi 64x animated relic",
        }
        for expected_school, prompt_text in school_prompts.items():
            compiled = ops.compile_prompt(prompt_text)
            self.assertEqual(
                compiled["style_school"],
                expected_school,
                f"Prompt '{prompt_text}' routed to {compiled['style_school']} instead of {expected_school}",
            )

        with tempfile.TemporaryDirectory(prefix="mckit-studio-v107-") as tmp:
            tmp_path = Path(tmp)

            # 1. Weak-model 1-call Vietnamese Telex/style prompt + 5-state commercial anims + Chroma + GeckoLib 4
            chibi_dir = tmp_path / "telex_chibi"
            chibi_res, chibi_imgs, is_err = self._call_tool(
                "mc_studio_prompt_to_3d",
                {
                    "prompt": "be cao tuyet chibi bong bong de thuong",
                    "style_school": "auto",
                    "ensure_commercial_anims": True,
                    "chroma_variants": ["crimson", "frost", "jade", "void"],
                    "export_geckolib": True,
                    "out_dir": str(chibi_dir),
                    "max_rounds": 2,
                    "target_score": 88.0,
                    "render_gifs": True,
                    "gif_size": 160,
                    "gif_frames": 8,
                    "attach_preview": True,
                },
            )
            self.assertFalse(is_err, f"v10.7 prompt_to_3d failed: {chibi_res}")
            self.assertTrue(chibi_res["ok"])
            self.assertEqual(chibi_res["style_school"], "chibi_plush")
            self.assertEqual(chibi_res["semantic_spec"]["base_preset"], "plushie_snow_fox_chibi")
            self.assertEqual(chibi_res["grade"], "S")
            self.assertGreaterEqual(float(chibi_res["judge_score"]), 90.0)
            self.assertEqual(chibi_res["obb_audit"]["bbmodel_overlaps"], 0)
            self.assertEqual(chibi_res["obb_audit"]["bbmodel_zfights"], 0)
            self.assertIsNotNone(chibi_res["commercial_animations"])
            for req_clip in ("idle", "walk", "attack", "skill_cast", "death"):
                self.assertIn(req_clip, chibi_res["commercial_animations"]["clips"])
            self.assertIsNotNone(chibi_res["chroma_variants"])
            for vkey in ("crimson", "frost", "jade", "void"):
                self.assertIn(vkey, chibi_res["chroma_variants"])
                self.assertTrue(chibi_res["chroma_variants"][vkey]["written_files"])
                self.assertTrue(Path(chibi_res["chroma_variants"][vkey]["written_files"][0]).is_file())
            self.assertTrue(chibi_res["geckolib"]["validation"]["ok"])
            self.assertEqual(len(chibi_imgs), 1)

            # 2. Judge v6.4 v64_style_commercial diagnostics block
            j64_res, _, is_err = self._call_tool(
                "mc_studio_judge_model",
                {
                    "mode": "3d",
                    "model_path": chibi_res["bbmodel_path"],
                    "target_style_school": "chibi_plush",
                    "strict_commercial": True,
                    "render_size": 128,
                    "anim_frames": 12,
                    "attach_preview": False,
                },
            )
            self.assertFalse(is_err, f"Judge v7.1/v7.2 failed: {j64_res}")
            self.assertTrue(j64_res["ok"])
            self.assertEqual(j64_res["judge_version"], "7.1")
            self.assertIsNotNone(j64_res["human_calibrated_score"])
            self.assertIsNotNone(j64_res["human_calibrated_v72_score"])
            self.assertIsNotNone(j64_res["human_calibrated_v80_score"])
            self.assertIsInstance(j64_res["v80_clean_skin_audit"], dict)
            self.assertIsNotNone(j64_res["r8_craft_score"])
            v64 = j64_res["v64_style_commercial"]
            self.assertIsInstance(v64, dict)
            self.assertIn("commercial_anim_states", v64)
            self.assertIn("style_school_match", v64)
            self.assertIn("palette_discipline_tier", v64)

            # 3. 16x16 vanilla animated icon pack (v67_vanilla16_2d, 12 icons)
            v16_dir = tmp_path / "v67_vanilla16"
            v16_res, v16_imgs, is_err = self._call_tool(
                "mc_studio_generate_2d_or_ui_pack",
                {
                    "preset": "v67_vanilla16_2d",
                    "frames": 4,
                    "frametime": 2,
                    "out_dir": str(v16_dir),
                    "attach_preview": True,
                },
            )
            self.assertFalse(is_err, f"v67_vanilla16_2d failed: {v16_res}")
            self.assertTrue(v16_res["ok"])
            self.assertEqual(v16_res["mode"], "v67_vanilla16_pack")
            self.assertEqual(v16_res["sprite_count"], 12)
            self.assertTrue(v16_res["all_silhouettes_locked"])
            self.assertTrue(Path(v16_res["contact_sheet_path"]).is_file())
            self.assertEqual(len(v16_imgs), 1)

            # 4. Blockbench Desktop Plugin v2.5.0 (10 actions, node --check PASS) + GeckoLib 4 export
            bb_dir = tmp_path / "bb_plugin_v25"
            bb_res, _, is_err = self._call_tool(
                "mc_studio_export_bb_plugin",
                {
                    "action": "both",
                    "out_dir": str(bb_dir),
                    "bbmodel_path": chibi_res["bbmodel_path"],
                    "model_name": "snow_fox_chibi_v25",
                },
            )
            self.assertFalse(is_err, f"BB plugin v3.0.0 export failed: {bb_res}")
            self.assertTrue(bb_res["ok"])
            self.assertEqual(bb_res["plugin_version"], "3.0.0")
            self.assertEqual(bb_res["action_count"], 11)
            self.assertEqual(len(bb_res["plugin"]["actions"]), 11)
            self.assertIn("omni_weld_and_fix_pivots", bb_res["plugin"]["actions"])
            plugin_js = Path(bb_res["plugin"]["path"])
            self.assertTrue(plugin_js.is_file())
            if shutil.which("node"):
                node_chk = subprocess.run(
                    ["node", "--check", str(plugin_js)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(node_chk.returncode, 0, f"node --check failed: {node_chk.stderr}")
            self.assertTrue(bb_res["geckolib"]["validation"]["ok"])

            # 5. Turnkey 11-config enterprise server YAML compiler + 36 procedural .ogg sound synthesis
            pack_zip = tmp_path / "omni_turnkey_v107.zip"
            cfg_dir = tmp_path / "turnkey_configs"
            pack_res, _, is_err = self._call_tool(
                "mc_studio_compile_multiversion_pack",
                {
                    "assets_dir": str(chibi_dir),
                    "out_zip": str(pack_zip),
                    "namespace": "omnisamp",
                    "bundle_server_configs": True,
                    "configs_out_dir": str(cfg_dir),
                    "synthesize_sounds": True,
                    "include_plugin_snippets": True,
                },
            )
            self.assertFalse(is_err, f"Turnkey pack compile failed: {pack_res}")
            self.assertTrue(pack_res["ok"])
            self.assertEqual(pack_res["error_count"], 0)
            self.assertIsNotNone(pack_res["server_configs"])
            self.assertEqual(pack_res["server_configs"]["yaml_file_count"], 11)
            self.assertTrue(pack_res["server_configs"]["all_yaml_valid"])
            self.assertIsNotNone(pack_res["sound_pack"])
            self.assertEqual(pack_res["sound_pack"]["count"], 46)
            self.assertEqual(pack_res["sound_pack"]["sounds_json_rel"], "assets/omnisamp/sounds.json")
            with zipfile.ZipFile(pack_zip, "r") as zf:
                names = set(zf.namelist())
                foreign = [n for n in names if n.startswith("configs/") and b"omnistudio" in zf.read(n)]
            self.assertEqual(foreign, [], "configs must use the namespace of the pack")
            ogg_files = [n for n in names if n.startswith("assets/omnisamp/sounds/") and n.endswith(".ogg")]
            cfg_files = [n for n in names if n.startswith("configs/") and n.endswith(".yml")]
            self.assertEqual(len(ogg_files), 46)
            self.assertIn("assets/omnisamp/sounds.json", names)
            self.assertEqual(len(cfg_files), 11)
            self.assertIn("README_INSTALL.txt", names)


if __name__ == "__main__":
    unittest.main()
