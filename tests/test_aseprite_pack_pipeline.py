"""Tests for the Aseprite -> resource pack pipeline.

Offline tests use fixtures produced by a real Aseprite 1.3.18.5 run
(tests/fixtures/aseprite/ruby_gem.*, drawn from ruby_gem_spec.json). Tests that need the
Aseprite binary skip themselves when none can be located (set ASEPRITE_PATH to enable).
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import aseprite_cli  # noqa: E402
import aseprite_pack_exporter  # noqa: E402
import aseprite_pack_tools  # noqa: E402
from aseprite_lua_script_builder import build_lua_script, lua_string, validate_spec  # noqa: E402
from aseprite_sheet_animation import build_animation, load_sheet_json, parse_sheet_json, tag_sequence  # noqa: E402
from mcp_server import MinecraftKitMcpServer  # noqa: E402
from pack_texture_validator import read_png_info, validate_pack  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "aseprite"
RUBY_SPEC = FIXTURES / "ruby_gem_spec.json"
RUBY_SHEET_JSON = FIXTURES / "ruby_gem.sheet.json"
_FIXTURE_DIR = tempfile.TemporaryDirectory(prefix="mckit-aseprite-fixtures-")


def _materialize(key: str) -> Path:
    """Decode a base64-stored binary fixture (real Aseprite output) and verify its SHA-256."""
    entry = json.loads((FIXTURES / "ruby_gem_binaries.json").read_text(encoding="utf-8"))[key]
    data = base64.b64decode(entry["base64"])
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise AssertionError(f"fixture {entry['file']} does not match its recorded SHA-256")
    target = Path(_FIXTURE_DIR.name) / entry["file"]
    target.write_bytes(data)
    return target


RUBY_SOURCE = _materialize("aseprite")
RUBY_SHEET_PNG = _materialize("sheet_png")


def tearDownModule() -> None:
    _FIXTURE_DIR.cleanup()


def write_png(path: Path, width: int, height: int, rgba: tuple[int, int, int, int] = (255, 255, 255, 255)) -> Path:
    """Write a real (decodable) solid-colour RGBA PNG."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    row = b"\x00" + bytes(rgba) * width
    raw = row * height
    payload = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return path


def sheet_json(frames: list[tuple[int, int, int, int, int]], size: tuple[int, int], tags: list[dict] | None = None) -> dict:
    return {
        "frames": [
            {"frame": {"x": x, "y": y, "w": w, "h": h}, "rotated": False, "trimmed": False, "duration": d}
            for x, y, w, h, d in frames
        ],
        "meta": {"size": {"w": size[0], "h": size[1]}, "frameTags": tags or [], "layers": []},
    }


HOSTILE_NAMES = [
    'a"); os.execute("calc") --',
    'x\\"); os.exit(1) --',
    "]] .. os.exit(1) .. [[",
    "\"]] os.execute('x') --[[",
    "line\nos.exit(1)",
    "tab\tcr\rnul\x00end",
    "trailing backslash \\",
    "rồng \U0001f40d",
    "\x01\x7f9",
]
PRINTABLE_HOSTILE_NAMES = [n for n in HOSTILE_NAMES if all(ord(c) >= 0x20 and ord(c) != 0x7F for c in n)]
_LUA_LITERAL = re.compile(r'"(?:[^"\\\n]|\\.)*"')


def decode_lua_literal(literal: str) -> str:
    """Decode the subset of Lua short-string escapes that lua_string emits (backslash, quote, 3-digit)."""
    assert literal[0] == literal[-1] == '"'
    out = bytearray()
    body, i = literal[1:-1], 0
    while i < len(body):
        char = body[i]
        if char == "\\":
            nxt = body[i + 1]
            if nxt.isdigit():
                out.append(int(body[i + 1:i + 4]))
                i += 4
                continue
            out += nxt.encode("ascii")
            i += 2
            continue
        out += char.encode("ascii")
        i += 1
    return out.decode("utf-8")


def find_aseprite() -> aseprite_cli.AsepriteBinary | None:
    try:
        return aseprite_cli.locate_aseprite()
    except aseprite_cli.AsepriteNotFoundError:
        return None


ASEPRITE = find_aseprite()


class LuaScriptBuilderTests(unittest.TestCase):
    def test_ruby_spec_builds_ascii_script_with_tags_and_durations(self) -> None:
        spec = json.loads(RUBY_SPEC.read_text(encoding="utf-8"))
        drawing = validate_spec(spec, output="out/ruby.aseprite")
        self.assertEqual(drawing.frame_count, 4)
        self.assertEqual(drawing.durations_ms, {0: 150, 1: 100, 2: 100, 3: 150})
        script = build_lua_script(drawing)
        script.encode("ascii")  # must be pure ASCII
        self.assertIn("Sprite(16, 16, ColorMode.RGB)", script)
        self.assertIn("spr.frames[1].duration = 0.150", script)
        self.assertIn("tag.aniDir = AniDir.PING_PONG", script)
        self.assertIn('spr:saveAs("out/ruby.aseprite")', script)

    def test_space_means_unchanged_and_unknown_chars_fail(self) -> None:
        drawing = validate_spec(
            {"width": 4, "height": 1, "palette": {"a": "#ff0000"}, "draw": [{"layer": "L", "rows": ["a a"]}]},
            output="x.aseprite",
        )
        self.assertEqual(drawing.patches[0].pixels, [1, 0, 1])
        with self.assertRaisesRegex(ValueError, r"rows\[0\]\[1\] uses 'b'"):
            validate_spec(
                {"width": 4, "height": 1, "palette": {"a": "#ff0000"}, "draw": [{"layer": "L", "rows": ["ab"]}]},
                output="x.aseprite",
            )

    def test_rejects_bad_specs_at_the_boundary(self) -> None:
        cases = [
            ({"width": 0, "height": 16}, "spec.width"),
            ({"width": 16, "height": 16, "palette": {" ": "#000000"}}, "reserved"),
            ({"width": 16, "height": 16, "palette": {"ab": "#000000"}}, "exactly one character"),
            ({"width": 16, "height": 16, "palette": {"a": "red"}}, "invalid colour"),
            ({"width": 4, "height": 4, "palette": {"a": "#000"}}, "invalid colour"),
            ({"width": 4, "height": 4, "palette": {"a": "#000000"}, "draw": [{"layer": "L", "x": 2, "rows": ["aaa"]}]},
             "does not fit"),
            ({"width": 4, "height": 4, "tags": [{"name": "t", "from": 0, "to": 3}]}, "between 0 and 0"),
            ({"width": 4, "height": 4, "layers": ["a", "a"]}, "duplicate"),
            ({"source": "a.png"}, "aseprite/.ase"),
        ]
        for spec, message in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    validate_spec(spec, output="x.aseprite")
        with self.assertRaisesRegex(ValueError, "output must end"):
            validate_spec({"width": 1, "height": 1}, output="x.png")

    def test_lua_string_escapes_quotes_backslashes_and_unicode(self) -> None:
        self.assertEqual(lua_string('a"b\\c'), '"a\\"b\\\\c"')
        self.assertEqual(lua_string("é"), '"\\195\\169"')
        self.assertEqual(lua_string("x\ny"), '"x\\010y"')

    def test_edit_mode_opens_source_and_keeps_palette(self) -> None:
        drawing = validate_spec(
            {"source": "art/ruby.aseprite", "palette": {"w": "#ffffff"},
             "draw": [{"layer": "shine", "frame": 3, "x": 1, "y": 1, "rows": ["w"]}]},
            output="art/ruby.aseprite",
        )
        script = build_lua_script(drawing)
        self.assertIn('app.open("art/ruby.aseprite")', script)
        self.assertNotIn("spr:setPalette", script)
        self.assertIn("while #spr.frames < 4", script)


class SheetAnimationTests(unittest.TestCase):
    def test_real_aseprite_sheet_without_tag_uses_mode_frametime(self) -> None:
        sheet = load_sheet_json(RUBY_SHEET_JSON)
        self.assertEqual((sheet.sheet_w, sheet.sheet_h), (16, 64))
        self.assertEqual(read_png_info(RUBY_SHEET_PNG).height, 64)
        result = build_animation(sheet)
        self.assertEqual(
            result.mcmeta,
            {"animation": {"frametime": 2, "frames": [{"index": 0, "time": 3}, 1, 2, {"index": 3, "time": 3}]}},
        )
        self.assertEqual(result.warnings, [])

    def test_real_aseprite_sheet_pingpong_tag_becomes_frame_order(self) -> None:
        result = build_animation(load_sheet_json(RUBY_SHEET_JSON), tag="sparkle")
        self.assertEqual(result.sequence, [0, 1, 2, 3, 2, 1])
        with self.assertRaisesRegex(ValueError, "Tag 'nope' not found"):
            build_animation(load_sheet_json(RUBY_SHEET_JSON), tag="nope")

    def test_tag_directions(self) -> None:
        self.assertEqual(tag_sequence(0, 3, "forward"), [0, 1, 2, 3])
        self.assertEqual(tag_sequence(0, 3, "reverse"), [3, 2, 1, 0])
        self.assertEqual(tag_sequence(0, 3, "pingpong"), [0, 1, 2, 3, 2, 1])
        self.assertEqual(tag_sequence(0, 3, "pingpong_reverse"), [3, 2, 1, 0, 1, 2])
        self.assertEqual(tag_sequence(2, 2, "pingpong"), [2])

    def test_uniform_vertical_strip_only_needs_frametime(self) -> None:
        sheet = parse_sheet_json(sheet_json([(0, i * 16, 16, 16, 100) for i in range(4)], (16, 64)))
        self.assertEqual(build_animation(sheet, interpolate=True).mcmeta,
                         {"animation": {"interpolate": True, "frametime": 2}})

    def test_single_frame_is_static_and_grid_sheets_map_row_major(self) -> None:
        single = parse_sheet_json(sheet_json([(0, 0, 16, 16, 100)], (16, 16)))
        self.assertIsNone(build_animation(single).mcmeta)
        grid = parse_sheet_json(sheet_json(
            [(0, 0, 8, 16, 50), (8, 0, 8, 16, 50), (0, 16, 8, 16, 50), (8, 16, 8, 16, 50)], (16, 32)))
        result = build_animation(grid)
        self.assertEqual(result.mcmeta, {"animation": {"width": 8, "height": 16, "frametime": 1}})

    def test_ms_that_are_not_whole_ticks_are_rounded_with_a_warning(self) -> None:
        sheet = parse_sheet_json(sheet_json([(0, 0, 16, 16, 70), (0, 16, 16, 16, 10)], (16, 32)))
        result = build_animation(sheet)
        self.assertEqual(result.mcmeta, {"animation": {"frametime": 1}})
        self.assertEqual(len(result.warnings), 2)

    def test_rejects_trimmed_misaligned_and_mixed_frames(self) -> None:
        trimmed = sheet_json([(0, 0, 16, 16, 100)], (16, 16))
        trimmed["frames"][0]["trimmed"] = True
        with self.assertRaisesRegex(ValueError, "trimmed"):
            parse_sheet_json(trimmed)
        with self.assertRaisesRegex(ValueError, "not aligned"):
            build_animation(parse_sheet_json(sheet_json([(0, 0, 16, 16, 50), (0, 17, 16, 16, 50)], (16, 48))))
        with self.assertRaisesRegex(ValueError, "share one size"):
            build_animation(parse_sheet_json(sheet_json([(0, 0, 16, 16, 50), (0, 16, 8, 8, 50)], (16, 32))))
        with self.assertRaisesRegex(ValueError, "outside"):
            parse_sheet_json(sheet_json([(0, 0, 16, 32, 50)], (16, 16)))


class PackExporterOfflineTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.pack = self.tmp / "pack"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_item_from_real_sheet_writes_texture_mcmeta_model_and_definition(self) -> None:
        result = aseprite_pack_exporter.export_to_pack(
            kind="item", pack_dir=self.pack, namespace="demo", name="ruby",
            sheet_png=RUBY_SHEET_PNG, sheet_json=RUBY_SHEET_JSON, tag="sparkle", item_parent="handheld",
        )
        self.assertEqual(result["resource_pack_format"], [97, 1])
        assets = self.pack / "assets" / "demo"
        self.assertEqual(json.loads((self.pack / "pack.mcmeta").read_text())["pack"]["min_format"], [97, 1])
        self.assertEqual(
            json.loads((assets / "items" / "ruby.json").read_text()),
            {"model": {"type": "minecraft:model", "model": "demo:item/ruby"}},
        )
        model = json.loads((assets / "models" / "item" / "ruby.json").read_text())
        self.assertEqual(model, {"parent": "minecraft:item/handheld", "textures": {"layer0": "demo:item/ruby"}})
        mcmeta = json.loads((assets / "textures" / "item" / "ruby.png.mcmeta").read_text())
        self.assertEqual([f if isinstance(f, int) else f["index"] for f in mcmeta["animation"]["frames"]],
                         [0, 1, 2, 3, 2, 1])
        self.assertTrue(validate_pack(self.pack)["ok"])

    def test_overwrite_is_refused_by_default(self) -> None:
        args = dict(kind="item", pack_dir=self.pack, namespace="demo", name="ruby",
                    sheet_png=RUBY_SHEET_PNG, sheet_json=RUBY_SHEET_JSON)
        aseprite_pack_exporter.export_to_pack(**args)
        with self.assertRaises(FileExistsError):
            aseprite_pack_exporter.export_to_pack(**args)
        again = aseprite_pack_exporter.export_to_pack(**args, overwrite=True)
        self.assertIn("pack.mcmeta already exists and was left untouched.", again["warnings"])

    def test_older_target_writes_pack_format_and_skips_item_definition(self) -> None:
        aseprite_pack_exporter.export_to_pack(
            kind="item", pack_dir=self.pack, namespace="demo", name="ruby", mc_version="1.21.1",
            sheet_png=RUBY_SHEET_PNG, sheet_json=RUBY_SHEET_JSON,
        )
        self.assertEqual(json.loads((self.pack / "pack.mcmeta").read_text())["pack"]["pack_format"], 34)
        self.assertFalse((self.pack / "assets/demo/items/ruby.json").exists())

    def test_gui_sprite_nine_slice(self) -> None:
        png = write_png(self.tmp / "panel.png", 32, 32)
        data = self.tmp / "panel.json"
        data.write_text(json.dumps(sheet_json([(0, 0, 32, 32, 100)], (32, 32))))
        aseprite_pack_exporter.export_to_pack(
            kind="gui_sprite", pack_dir=self.pack, namespace="demo", name="hud/panel", sheet_png=png,
            sheet_json=data, gui_scaling={"type": "nine_slice", "width": 32, "height": 32, "border": 4},
        )
        meta = json.loads((self.pack / "assets/demo/textures/gui/sprites/hud/panel.png.mcmeta").read_text())
        self.assertEqual(meta, {"gui": {"scaling": {"type": "nine_slice", "width": 32, "height": 32, "border": 4}}})
        with self.assertRaisesRegex(ValueError, "border is required"):
            aseprite_pack_exporter.export_to_pack(
                kind="gui_sprite", pack_dir=self.pack, namespace="demo", name="hud/other", sheet_png=png,
                sheet_json=data, gui_scaling={"type": "nine_slice", "width": 32, "height": 32},
            )

    def test_font_glyphs_merge_into_existing_font(self) -> None:
        png = write_png(self.tmp / "icons.png", 16, 8)
        data = self.tmp / "icons.json"
        data.write_text(json.dumps(sheet_json([(0, 0, 16, 8, 100)], (16, 8))))
        font_file = self.pack / "assets/demo/font/default.json"
        font_file.parent.mkdir(parents=True)
        font_file.write_text(json.dumps({"providers": [{"type": "space", "advances": {" ": 4}}]}))
        result = aseprite_pack_exporter.export_to_pack(
            kind="font_glyph", pack_dir=self.pack, namespace="demo", name="icons", sheet_png=png,
            sheet_json=data, glyph_chars=[""],
        )
        providers = json.loads(font_file.read_text(encoding="utf-8"))["providers"]
        self.assertEqual(providers[0]["type"], "space")
        self.assertEqual(providers[1], {"type": "bitmap", "file": "demo:font/icons.png", "ascent": 7, "height": 8,
                                        "chars": [""]})
        self.assertTrue(result["ok"])
        self.assertTrue(validate_pack(self.pack)["ok"])
        with self.assertRaisesRegex(ValueError, "does not split"):
            aseprite_pack_exporter.export_to_pack(
                kind="font_glyph", pack_dir=self.pack, namespace="demo", name="icons2", sheet_png=png,
                sheet_json=data, glyph_chars=["abc"],
            )

    def test_equipment_and_trim_from_layer_pngs(self) -> None:
        humanoid = write_png(self.tmp / "h.png", 64, 32)
        leggings = write_png(self.tmp / "l.png", 64, 32)
        aseprite_pack_exporter.export_to_pack(
            kind="equipment", pack_dir=self.pack, namespace="demo", name="ruby",
            layer_pngs={"humanoid": str(humanoid), "humanoid_leggings": str(leggings)},
        )
        equipment = json.loads((self.pack / "assets/demo/equipment/ruby.json").read_text())
        self.assertEqual(equipment["layers"]["humanoid"], [{"texture": "demo:ruby"}])
        self.assertTrue((self.pack / "assets/demo/textures/entity/equipment/humanoid_leggings/ruby.png").is_file())

        result = aseprite_pack_exporter.export_to_pack(
            kind="trim_pattern", pack_dir=self.pack, namespace="demo", name="spiral",
            layer_pngs={"humanoid": str(humanoid)},
        )
        meta = json.loads((self.pack / "assets/demo/textures/trims/entity/humanoid/spiral.png.mcmeta").read_text())
        self.assertEqual(meta, {"palette": {"base_palette": "trim_base"}})
        self.assertTrue(any("trim_pattern/spiral.json" in w for w in result["warnings"]))
        self.assertTrue(validate_pack(self.pack)["ok"])

        old_pack = self.tmp / "old"
        for name in ("spiral", "wave"):
            aseprite_pack_exporter.export_to_pack(
                kind="trim_pattern", pack_dir=old_pack, namespace="demo", name=name, mc_version="26.2",
                layer_pngs={"humanoid": str(humanoid), "humanoid_leggings": str(leggings)},
            )
        atlas = json.loads((old_pack / "assets/minecraft/atlases/armor_trims.json").read_text())
        self.assertEqual(len(atlas["sources"]), 1)
        source = atlas["sources"][0]
        self.assertEqual(source["palette_key"], "minecraft:trims/color_palettes/trim_palette")
        self.assertEqual(len(source["permutations"]), 16)
        self.assertEqual(source["textures"], [
            "demo:trims/entity/humanoid/spiral", "demo:trims/entity/humanoid_leggings/spiral",
            "demo:trims/entity/humanoid/wave", "demo:trims/entity/humanoid_leggings/wave",
        ])
        self.assertFalse((old_pack / "assets/demo/textures/trims/entity/humanoid/spiral.png.mcmeta").exists())
        self.assertTrue(validate_pack(old_pack)["ok"])
        for version in ("1.21.4", "1.20.1"):
            with self.subTest(version=version):
                with self.assertRaisesRegex(ValueError, r"supported are 26\.3\+"):
                    aseprite_pack_exporter.export_to_pack(
                        kind="trim_pattern", pack_dir=self.tmp / f"old-{version}", namespace="demo",
                        name="spiral", mc_version=version, layer_pngs={"humanoid": str(humanoid)},
                    )
                self.assertFalse((self.tmp / f"old-{version}").exists())
        with self.assertRaisesRegex(ValueError, "not a equipment layer type"):
            aseprite_pack_exporter.export_to_pack(
                kind="equipment", pack_dir=self.pack, namespace="demo", name="bad",
                layer_pngs={"helmet": str(humanoid)},
            )

    def test_rejects_unsafe_ids_and_ambiguous_inputs(self) -> None:
        for namespace, name in (("Demo", "x"), ("demo", "../x"), ("demo", "/abs"), ("demo", "A")):
            with self.subTest(namespace=namespace, name=name):
                with self.assertRaises(ValueError):
                    aseprite_pack_exporter.export_to_pack(
                        kind="item", pack_dir=self.pack, namespace=namespace, name=name,
                        sheet_png=RUBY_SHEET_PNG, sheet_json=RUBY_SHEET_JSON,
                    )
        with self.assertRaisesRegex(ValueError, "exactly one input"):
            aseprite_pack_exporter.export_to_pack(kind="item", pack_dir=self.pack, namespace="d", name="x")

    def test_sheet_png_must_match_json_size(self) -> None:
        png = write_png(self.tmp / "wrong.png", 16, 16)
        with self.assertRaisesRegex(ValueError, "JSON says 16x64"):
            aseprite_pack_exporter.export_to_pack(
                kind="item", pack_dir=self.pack, namespace="demo", name="ruby", sheet_png=png,
                sheet_json=RUBY_SHEET_JSON,
            )


class PackValidatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.pack = Path(self._tmp.name)
        (self.pack / "pack.mcmeta").write_text(json.dumps({"pack": {"description": "t", "min_format": 97, "max_format": 97}}))
        self.textures = self.pack / "assets/demo/textures"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def rules(self) -> dict[str, str]:
        return {item["rule"]: item["severity"] for item in validate_pack(self.pack)["findings"]}

    def test_animation_grid_and_frame_index_errors(self) -> None:
        write_png(self.textures / "block/lava.png", 16, 40)
        (self.textures / "block/lava.png.mcmeta").write_text(json.dumps({"animation": {"frametime": 2}}))
        write_png(self.textures / "block/glow.png", 16, 32)
        (self.textures / "block/glow.png.mcmeta").write_text(json.dumps({"animation": {"frames": [0, 1, 2]}}))
        rules = self.rules()
        self.assertEqual(rules.get("animation_grid"), "error")
        self.assertEqual(rules.get("animation_frame_index"), "error")

    def test_power_of_two_and_invalid_png(self) -> None:
        write_png(self.textures / "item/odd.png", 12, 12)
        (self.textures / "item").mkdir(parents=True, exist_ok=True)
        (self.textures / "item/fake.png").write_bytes(b"not a png at all, just text bytes......")
        rules = self.rules()
        self.assertEqual(rules.get("not_power_of_two"), "warning")
        self.assertEqual(rules.get("png_invalid"), "error")

    def test_pack_mcmeta_rules(self) -> None:
        (self.pack / "pack.mcmeta").write_text(json.dumps(
            {"pack": {"description": "t", "min_format": 97, "max_format": 97, "supported_formats": [97, 97]}}))
        self.assertEqual(self.rules().get("pack_mcmeta"), "error")
        (self.pack / "pack.mcmeta").unlink()
        self.assertEqual(self.rules().get("pack_mcmeta_missing"), "error")

    def test_broken_references_and_font_ascent(self) -> None:
        items = self.pack / "assets/demo/items"
        items.mkdir(parents=True)
        (items / "ghost.json").write_text(json.dumps({"model": {"type": "minecraft:model", "model": "demo:item/ghost"}}))
        models = self.pack / "assets/demo/models/item"
        models.mkdir(parents=True)
        (models / "orphan.json").write_text(json.dumps({"parent": "minecraft:item/generated",
                                                        "textures": {"layer0": "demo:item/missing"}}))
        write_png(self.textures / "font/glyph.png", 8, 8)
        font = self.pack / "assets/demo/font/default.json"
        font.parent.mkdir(parents=True)
        font.write_text(json.dumps({"providers": [
            {"type": "bitmap", "file": "demo:font/glyph.png", "ascent": 9, "height": 8, "chars": [""]}]}))
        rules = self.rules()
        self.assertEqual(rules.get("missing_model"), "error")
        self.assertEqual(rules.get("missing_texture"), "error")
        self.assertEqual(rules.get("font_bitmap"), "error")

    def test_gui_scaling_requires_fields(self) -> None:
        write_png(self.textures / "gui/sprites/x.png", 16, 16)
        (self.textures / "gui/sprites/x.png.mcmeta").write_text(json.dumps({"gui": {"scaling": {"type": "tile"}}}))
        self.assertEqual(self.rules().get("mcmeta_gui"), "error")


class SecurityHardeningTests(unittest.TestCase):
    def test_hostile_names_round_trip_and_never_reach_code(self) -> None:
        for name in HOSTILE_NAMES:
            with self.subTest(name=name):
                literal = lua_string(name)
                literal.encode("ascii")
                self.assertEqual(decode_lua_literal(literal), name)
                self.assertNotIn("\n", literal)
        for name in HOSTILE_NAMES:
            if any(ord(char) < 0x20 or ord(char) == 0x7F for char in name):
                with self.assertRaisesRegex(ValueError, "control characters"):
                    validate_spec({"width": 1, "height": 1, "layers": [name]}, output="x.aseprite")
        spec = {"width": 2, "height": 2, "palette": {"a": "#ffffff"}, "layers": PRINTABLE_HOSTILE_NAMES,
                "draw": [{"layer": PRINTABLE_HOSTILE_NAMES[0], "rows": ["a"]}],
                "tags": [{"name": name, "from": 0, "to": 0} for name in PRINTABLE_HOSTILE_NAMES]}
        script = build_lua_script(validate_spec(spec, output='C:/out/"quoted";os.exit(1)--.aseprite'))
        script.encode("ascii")
        # Blank out every string literal: whatever is left is the code Lua would execute.
        code_only = _LUA_LITERAL.sub('""', script)
        self.assertNotIn("os.execute", code_only)
        self.assertNotIn("os.exit", code_only)
        self.assertEqual(code_only.count('"') % 2, 0)
        decoded = {decode_lua_literal(literal) for literal in _LUA_LITERAL.findall(script)}
        self.assertTrue(set(PRINTABLE_HOSTILE_NAMES) <= decoded)

    def test_three_digit_escapes_do_not_swallow_following_digits(self) -> None:
        self.assertEqual(lua_string("\n1"), '"\\0101"')
        self.assertEqual(decode_lua_literal(lua_string("\n1")), "\n1")

    def test_ids_cannot_escape_the_pack_root(self) -> None:
        hostile = [
            ("demo", "../evil"), ("demo", "a/../../evil"), ("demo", "/abs"), ("demo", "C:/evil"), ("demo", "c:evil"),
            ("demo", "a\\b"), ("demo", "ruby\n"), ("demo", "a//b"), ("demo", "./x"), ("demo", "con"),
            ("demo", "tools/aux.v2"), ("demo", "Ruby"), ("demo", "r\u00fcby"), ("..", "x"), ("C:", "x"),
            ("de/mo", "x"), ("demo\n", "x"), ("", "x"), ("demo", ""),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            pack = Path(tmp) / "pack"
            for namespace, name in hostile:
                with self.subTest(namespace=namespace, name=name):
                    with self.assertRaises(ValueError):
                        aseprite_pack_exporter.export_to_pack(
                            kind="item", pack_dir=pack, namespace=namespace, name=name,
                            sheet_png=RUBY_SHEET_PNG, sheet_json=RUBY_SHEET_JSON,
                        )
            with self.assertRaises(ValueError):
                aseprite_pack_exporter.export_to_pack(
                    kind="font_glyph", pack_dir=pack, namespace="demo", name="g", font="../../evil",
                    sheet_png=RUBY_SHEET_PNG, sheet_json=RUBY_SHEET_JSON, glyph_chars=["a"],
                )
            written = [p for p in Path(tmp).rglob("*") if p.is_file()]
            self.assertTrue(all(pack in p.parents for p in written), written)

    def test_subprocess_is_never_given_a_shell(self) -> None:
        source = (SCRIPTS / "aseprite_cli.py").read_text(encoding="utf-8")
        self.assertNotIn("shell=True", source)
        self.assertNotIn("os.system", source)


class McpWiringTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = MinecraftKitMcpServer(root=ROOT, tools="all")

    def call(self, name: str, arguments: dict) -> dict:
        raw = self.server.handle_message(json.dumps({
            "jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": name, "arguments": arguments},
        }))
        return json.loads(raw or "{}")["result"]

    def test_tools_are_listed(self) -> None:
        listed = json.loads(self.server.handle_message(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})))
        names = {tool["name"] for tool in listed["result"]["tools"]}
        self.assertTrue(aseprite_pack_tools.TOOL_NAMES <= names)

    def test_script_only_draw_and_export_validate_through_mcp(self) -> None:
        spec = json.loads(RUBY_SPEC.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            drawn = self.call("mc_aseprite_draw_sprite",
                              {"spec": spec, "output": str(Path(tmp) / "r.aseprite"), "emit_script_only": True})
            self.assertFalse(drawn["isError"])
            self.assertIn("newTag(1, 4)", json.loads(drawn["content"][0]["text"])["script"])
            exported = self.call("mc_aseprite_export_pack_asset", {
                "kind": "item", "pack_dir": str(Path(tmp) / "pack"), "namespace": "demo", "name": "ruby",
                "sheet_png": str(RUBY_SHEET_PNG), "sheet_json": str(RUBY_SHEET_JSON),
            })
            self.assertFalse(exported["isError"], exported["content"][0]["text"])
            payload = json.loads(exported["content"][0]["text"])
            self.assertTrue(payload["validation"]["ok"])
            bad = self.call("mc_aseprite_export_pack_asset", {
                "kind": "item", "pack_dir": str(Path(tmp) / "pack"), "namespace": "demo", "name": "x", "bogus": 1})
            self.assertTrue(bad["isError"])

    def test_missing_aseprite_reports_install_hint(self) -> None:
        result = self.call("mc_aseprite_status", {"aseprite_binary": str(ROOT / "does-not-exist.exe")})
        payload = json.loads(result["content"][0]["text"])
        self.assertFalse(payload["available"])
        self.assertIn("does not exist", payload["reason"])


@unittest.skipIf(ASEPRITE is None, "Aseprite not installed; set ASEPRITE_PATH to run the end-to-end tests")
class AsepriteEndToEndTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_draw_edit_and_export_item_from_aseprite_source(self) -> None:
        spec = json.loads(RUBY_SPEC.read_text(encoding="utf-8"))
        art = self.tmp / "ruby.aseprite"
        drawn = aseprite_pack_tools.draw_sprite(spec, str(art), preview_scale=4)
        self.assertEqual(drawn["frames"], 4)
        self.assertEqual(drawn["layers"], ["gem", "shine"])
        preview = base64.b64decode(drawn["preview_png_base64"])
        self.assertEqual(struct.unpack(">II", preview[16:24]), (64, 256))

        edit = {"source": str(art), "palette": {"w": "#ffffff"}, "frame_count": 5, "durations_ms": 100,
                "draw": [{"layer": "sparkle", "frame": 4, "x": 0, "y": 0, "rows": ["w"]}]}
        edited = aseprite_pack_tools.draw_sprite(edit, str(art), preview_scale=0)
        self.assertEqual(edited["frames"], 5)
        self.assertIn("sparkle", edited["layers"])

        pack = self.tmp / "pack"
        result = aseprite_pack_exporter.export_to_pack(
            kind="item", pack_dir=pack, namespace="demo", name="ruby", source=art)
        mcmeta = json.loads((pack / "assets/demo/textures/item/ruby.png.mcmeta").read_text())
        self.assertEqual(mcmeta, {"animation": {"frametime": 2}})
        self.assertEqual(read_png_info(pack / "assets/demo/textures/item/ruby.png").height, 80)
        self.assertTrue(validate_pack(pack)["ok"], result)

    def test_fixture_source_and_fixture_sheet_give_identical_packs(self) -> None:
        via_source, via_sheet = self.tmp / "a", self.tmp / "b"
        aseprite_pack_exporter.export_to_pack(
            kind="item", pack_dir=via_source, namespace="demo", name="ruby", source=RUBY_SOURCE, tag="sparkle")
        aseprite_pack_exporter.export_to_pack(
            kind="item", pack_dir=via_sheet, namespace="demo", name="ruby", sheet_png=RUBY_SHEET_PNG,
            sheet_json=RUBY_SHEET_JSON, tag="sparkle")
        for relative in ("textures/item/ruby.png.mcmeta", "models/item/ruby.json", "items/ruby.json"):
            self.assertEqual((via_source / "assets/demo" / relative).read_text(),
                             (via_sheet / "assets/demo" / relative).read_text(), relative)

    def test_hostile_layer_and_tag_names_survive_a_real_run(self) -> None:
        names = PRINTABLE_HOSTILE_NAMES
        spec = {"width": 2, "height": 2, "palette": {"a": "#ffffff"}, "layers": names,
                "draw": [{"layer": names[0], "rows": ["a"]}],
                "tags": [{"name": names[1], "from": 0, "to": 0}]}
        art = self.tmp / "hostile.aseprite"
        result = aseprite_pack_tools.draw_sprite(spec, str(art), preview_scale=0)
        self.assertEqual(result["layers"], names)
        self.assertEqual([tag["name"] for tag in result["tags"]], [names[1]])

    def test_equipment_layers_exported_per_layer_type(self) -> None:
        spec = {"width": 64, "height": 32, "palette": {"a": "#aa2233", "b": "#2233aa"},
                "layers": ["humanoid", "humanoid_leggings", "notes"],
                "draw": [{"layer": "humanoid", "x": 0, "y": 0, "rows": ["a" * 8]},
                         {"layer": "humanoid_leggings", "x": 0, "y": 16, "rows": ["b" * 8]},
                         {"layer": "notes", "x": 0, "y": 31, "rows": ["ab"]}]}
        art = self.tmp / "armor.aseprite"
        aseprite_pack_tools.draw_sprite(spec, str(art), preview_scale=0)
        pack = self.tmp / "pack"
        aseprite_pack_exporter.export_to_pack(kind="equipment", pack_dir=pack, namespace="demo", name="ruby", source=art)
        equipment = json.loads((pack / "assets/demo/equipment/ruby.json").read_text())
        self.assertEqual(sorted(equipment["layers"]), ["humanoid", "humanoid_leggings"])
        for layer in ("humanoid", "humanoid_leggings"):
            info = read_png_info(pack / f"assets/demo/textures/entity/equipment/{layer}/ruby.png")
            self.assertEqual((info.width, info.height), (64, 32))
        self.assertTrue(validate_pack(pack)["ok"])

    def test_missing_source_and_lua_runtime_errors_surface(self) -> None:
        missing = {"source": str(self.tmp / "missing.aseprite"), "draw": []}
        with self.assertRaises(FileNotFoundError):
            aseprite_pack_tools.draw_sprite(missing, str(self.tmp / "x.aseprite"))
        art = self.tmp / "small.aseprite"
        aseprite_pack_tools.draw_sprite({"width": 4, "height": 4}, str(art), preview_scale=0)
        too_big = {"source": str(art), "palette": {"a": "#ffffff"}, "draw": [{"layer": "L", "x": 3, "rows": ["aa"]}]}
        with self.assertRaisesRegex(aseprite_cli.AsepriteRunError, "does not fit the canvas"):
            aseprite_pack_tools.draw_sprite(too_big, str(art), preview_scale=0)


if __name__ == "__main__":
    unittest.main()
