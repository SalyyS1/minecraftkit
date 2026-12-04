"""End-to-end MCP tests for the 9 vendored studio, devtest, world, ops, and publish tools."""

from __future__ import annotations

import base64
import gzip
import io
import json
import struct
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

    def test_tools_list_exposes_all_9_studio_tools(self) -> None:
        resp = json.loads(
            self.server.handle_message(json.dumps({"jsonrpc": "2.0", "id": 10, "method": "tools/list"})) or "{}"
        )
        tools = resp["result"]["tools"]
        names = {t["name"] for t in tools}
        self.assertEqual(len(tools), 117)
        for expected in studio_bridge.TOOL_NAMES:
            self.assertIn(expected, names)

    def test_end_to_end_3d_render_audit_ui_and_pack_pipeline(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mckit-studio-e2e-") as tmp:
            tmp_path = Path(tmp)
            assets_root = tmp_path / "studio_assets"

            # 1a. List all 17 3D presets
            listed, imgs, is_err = self._call_tool("mc_studio_generate_3d_asset", {"action": "list"})
            self.assertFalse(is_err)
            self.assertTrue(listed["ok"])
            self.assertEqual(listed["count"], 17)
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

            # 4a. List 2D sprite archetypes & UI packs
            list_2d, _, is_err = self._call_tool("mc_studio_generate_2d_or_ui_pack", {"preset": "list"})
            self.assertFalse(is_err)
            self.assertIn("sword", list_2d["sprite_archetypes"])
            self.assertEqual(len(list_2d["ui_packs"]), 3)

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


if __name__ == "__main__":
    unittest.main()
