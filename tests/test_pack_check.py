from __future__ import annotations

import contextlib
import io
import json
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import pack_check  # noqa: E402


def png(width: int = 16, height: int = 16) -> bytes:
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    rows = b"".join(b"\0" + b"\x50\x80\x40\xff" * width for _ in range(height))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def meta(low=(75, 0), high=75, **extra) -> dict:
    return {"pack": {"description": "test", "min_format": list(low), "max_format": high, **extra}}


def resource(**changes) -> dict:
    """A small correct resource pack; keyword 'path__with__slashes' is not needed, pass a dict as files=."""
    files = {
        "pack.mcmeta": meta(),
        "assets/demo/items/gem.json": {"model": {"type": "minecraft:model", "model": "demo:item/gem"}},
        "assets/demo/models/item/gem.json": {"parent": "minecraft:item/generated", "textures": {"layer0": "demo:item/gem"}},
        "assets/demo/textures/item/gem.png": png(),
    }
    files.update(changes.get("files", {}))
    return {k: v for k, v in files.items() if v is not None}


def data(files: dict | None = None) -> dict:
    base = {"pack.mcmeta": meta((94, 1), 94), "data/demo/function/hello.mcfunction": "say hello\n"}
    base.update(files or {})
    return {k: v for k, v in base.items() if v is not None}


class PackCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.count = 0

    def write(self, files: dict) -> Path:
        self.count += 1
        path = Path(self.folder.name) / f"pack{self.count}.zip"
        with zipfile.ZipFile(path, "w") as z:
            for name, body in files.items():
                z.writestr(name, body if isinstance(body, (bytes, str)) else json.dumps(body))
        return path

    def codes(self, files: dict, level: str | None = None, **options) -> set[str]:
        report = pack_check.check(self.write(files), **options)
        return {f["code"] for f in report["findings"] if level in (None, f["level"])}

    def model(self, **changes) -> dict:
        element = {"from": [0, 0, 0], "to": [16, 16, 16], "faces": {"up": {"uv": [0, 0, 16, 16], "texture": "#t"}}, **changes}
        return {"assets/demo/models/item/gem.json": {"textures": {"t": "demo:item/gem"}, "elements": [element]}}

    def test_correct_packs_have_no_findings(self) -> None:
        self.assertEqual(self.codes(resource()), set())
        self.assertEqual(self.codes(data()), set())

    def test_folder_and_zip_give_the_same_answer(self) -> None:
        root = Path(self.folder.name) / "open"
        for name, body in resource().items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body if isinstance(body, bytes) else json.dumps(body).encode())
        self.assertEqual(pack_check.check(root)["findings"], [])

    def test_mcmeta_rules(self) -> None:
        bad = {
            "mcmeta-format": {"pack": {"description": "x", "pack_format": 75}},
            "mcmeta-target": meta((88, 0), 88),
            "mcmeta-legacy": meta(supported_formats=[75, 75]),
        }
        for code, value in bad.items():
            with self.subTest(code):
                self.assertIn(code, self.codes(resource(files={"pack.mcmeta": value}), "ERROR"))
        self.assertIn("mcmeta-legacy", self.codes(resource(files={"pack.mcmeta": meta((46, 0), 75)}), "ERROR"))
        wide = meta((46, 0), 75, pack_format=46, supported_formats=[46, 75])
        self.assertEqual(self.codes(resource(files={"pack.mcmeta": wide}), "ERROR"), set())

    def test_font_files_are_named(self) -> None:
        found = self.codes(resource(files={"assets/demo/font/Title.ttf": b"\0\1\0\0", "assets/demo/font/title.json": {"providers": [{"type": "ttf", "file": "demo:title.ttf"}]}}))
        self.assertIn("font-file", found)
        self.assertNotIn("font-file", self.codes(resource()))

    def test_old_shaders_are_refused_for_a_new_game(self) -> None:
        path = self.write(resource(files={"assets/minecraft/shaders/core/rendertype_text.vsh": "#version 330\n#moj_import <minecraft:fog.glsl>\nvoid main() {}\n"}))
        said = lambda mc: [f for f in pack_check.check(path, mc=mc)["findings"] if f["code"] == "old-shader"]
        self.assertEqual((said(""), said("1.21.11"), said("26.2")), ([], [], []))
        for mc in ("26.3", "26.4.1", "27.1"):
            self.assertEqual([f["level"] for f in said(mc)], ["ERROR"])
        self.assertIn("ALL resource packs", said("26.3")[0]["message"])

    def test_pack_zipped_with_its_folder(self) -> None:
        nested = {f"mypack/{k}": v for k, v in resource().items()}
        self.assertIn("mcmeta-missing", self.codes(nested, "ERROR"))

    def test_overlay_must_exist_and_is_searched(self) -> None:
        overlays = {"overlays": {"entries": [{"directory": "extra", "min_format": 75, "max_format": 80}]}}
        self.assertIn("overlay-missing", self.codes(resource(files={"pack.mcmeta": {**meta(), **overlays}})))
        moved = resource(files={"pack.mcmeta": {**meta(), **overlays}, "assets/demo/textures/item/gem.png": None, "extra/assets/demo/textures/item/gem.png": png()})
        self.assertEqual(self.codes(moved), set())

    def test_missing_references(self) -> None:
        self.assertIn("missing-texture", self.codes(resource(files={"assets/demo/textures/item/gem.png": None}), "ERROR"))
        self.assertIn("missing-model", self.codes(resource(files={"assets/demo/models/item/gem.json": None}), "ERROR"))
        orphan = {"parent": "demo:item/none", "textures": {"layer0": "demo:item/gem"}}
        self.assertIn("missing-parent", self.codes(resource(files={"assets/demo/models/item/gem.json": orphan}), "ERROR"))

    def test_parent_loop_ends(self) -> None:
        loop = {"assets/demo/models/item/gem.json": {"parent": "demo:item/b"}, "assets/demo/models/item/b.json": {"parent": "demo:item/gem"}}
        self.assertIn("parent-loop", self.codes(resource(files=loop), "ERROR"))

    def test_names_and_folders(self) -> None:
        cases = {"assets/demo/textures/item/Gem2.png": "path-case", "assets/Demo/lang/en_us.json": "namespace", "assets/demo/item/gem.json": "folder", "assets/demo/textures/item/.DS_Store": "junk"}
        for name, code in cases.items():
            with self.subTest(name):
                self.assertIn(code, self.codes(resource(files={name: png() if name.endswith("png") else {}})))
        for folder in ("functions", "loot_tables", "tags/items"):
            with self.subTest(folder):
                self.assertIn("folder", self.codes(data({f"data/demo/{folder}/x.json": {}}), "ERROR"))

    def test_atlas_rules_of_1_21_11(self) -> None:
        outside = {"assets/demo/models/item/gem.json": {"parent": "minecraft:item/generated", "textures": {"layer0": "demo:custom/gem"}}, "assets/demo/textures/custom/gem.png": png(), "assets/demo/textures/item/gem.png": None}
        self.assertIn("atlas", self.codes(resource(files=outside), "ERROR"))
        outside["assets/minecraft/atlases/items.json"] = {"sources": [{"type": "minecraft:directory", "source": "custom", "prefix": "custom/"}]}
        self.assertEqual(self.codes(resource(files=outside), "ERROR"), set())
        mixed = self.model()
        mixed["assets/demo/models/item/gem.json"]["textures"]["side"] = "demo:block/side"
        mixed["assets/demo/textures/block/side.png"] = png()
        self.assertIn("atlas-mix", self.codes(resource(files=mixed), "ERROR"))

    def test_element_rules(self) -> None:
        self.assertEqual(self.codes(resource(files=self.model())), set())
        self.assertIn("element-bounds", self.codes(resource(files=self.model(to=[40, 16, 16])), "ERROR"))
        self.assertIn("texture-slot", self.codes(resource(files=self.model(faces={"up": {"texture": "#none"}})), "ERROR"))
        self.assertIn("element", self.codes(resource(files=self.model(faces={})), "ERROR"))
        self.assertIn("element", self.codes(resource(files=self.model(rotation={"origin": [8, 8, 8]})), "ERROR"))
        free = {"origin": [8, 8, 8], "x": 10, "y": 33.3, "z": 0}
        self.assertEqual(self.codes(resource(files=self.model(rotation=free))), set())

    def test_item_definitions(self) -> None:
        leaf = {"type": "model", "model": "demo:item/gem"}
        cases = {
            "item-definition": {"type": "select", "property": "using_item", "cases": [{"when": "x", "model": leaf}], "fallback": leaf},
            "no-fallback": {"type": "range_dispatch", "property": "count", "entries": [{"threshold": 1, "model": leaf}]},
        }
        for code, tree in cases.items():
            with self.subTest(code):
                self.assertIn(code, self.codes(resource(files={"assets/demo/items/gem.json": {"model": tree}})))
        old = {"parent": "minecraft:item/generated", "textures": {"layer0": "demo:item/gem"}, "overrides": [{"predicate": {"custom_model_data": 1}, "model": "demo:item/gem"}]}
        self.assertIn("legacy-overrides", self.codes(resource(files={"assets/demo/models/item/gem.json": old}), "ERROR"))

    def test_font_rules(self) -> None:
        def font(**changes):
            provider = {"type": "bitmap", "file": "demo:font/menu.png", "height": 16, "ascent": 8, "chars": ["\ue000"], **changes}
            return resource(files={"assets/demo/font/gui.json": {"providers": [provider]}, "assets/demo/textures/font/menu.png": png()})
        self.assertEqual(self.codes(font()), set())
        for change in ({"ascent": 20}, {"chars": ["ab", "c"]}, {"file": "demo:font/menu"}, {"chars": ["abc"]}):
            with self.subTest(change):
                self.assertIn("font", self.codes(font(**change), "ERROR"))

    def test_textures(self) -> None:
        self.assertIn("png", self.codes(resource(files={"assets/demo/textures/item/gem.png": b"\xff\xd8\xff" + b"0" * 40}), "ERROR"))
        strip = {"assets/demo/textures/item/gem.png": png(16, 40), "assets/demo/textures/item/gem.png.mcmeta": {"animation": {}}}
        self.assertIn("texture-size", self.codes(resource(files=strip), "ERROR"))
        sprite = "assets/demo/textures/gui/sprites/tooltip/demo_frame.png"
        nine = {sprite: png(), sprite + ".mcmeta": {"gui": {"scaling": {"type": "nine_slice", "width": 16, "height": 16, "border": 8}}}}
        self.assertIn("nine-slice", self.codes(resource(files=nine), "ERROR"))

    def test_unused_and_duplicate_keys(self) -> None:
        self.assertEqual(self.codes(resource(files={"assets/demo/textures/item/left.png": png()})), {"unused"})
        self.assertIn("json", self.codes(resource(files={"assets/demo/lang/en_us.json": '{"a":"1","a":"2"}'}), "ERROR"))

    def test_data_pack_references(self) -> None:
        cases = {
            "missing-function": {"data/demo/function/a.mcfunction": "execute as @a run function demo:none\n"},
            "missing-loot-table": {"data/demo/function/a.mcfunction": "loot give @s loot demo:none\n"},
            "function": {"data/demo/function/a.mcfunction": "/say hi\n"},
            "missing-parent-advancement": {"data/demo/advancement/a.json": {"parent": "demo:none", "criteria": {"x": {"trigger": "minecraft:tick"}}}},
            "recipe": {"data/demo/recipe/a.json": {"type": "minecraft:crafting_shaped", "pattern": ["A"], "key": {"B": "minecraft:stick"}, "result": {"id": "minecraft:stick"}}},
        }
        for code, files in cases.items():
            with self.subTest(code):
                self.assertIn(code, self.codes(data(files), "ERROR"))

    def test_item_predicates(self) -> None:
        line = "execute if items entity @s weapon.* *[minecraft:{}{}{{strings:[\"a\"]}}] run say hi\n"
        self.assertIn("item-predicate", self.codes(data({"data/demo/function/a.mcfunction": line.format("custom_model_data", "~")}), "WARN"))
        for good in (("custom_model_data", "="), ("custom_data", "~")):
            self.assertEqual(self.codes(data({"data/demo/function/a.mcfunction": line.format(*good)})), set())
        wrong = {"criteria": {"x": {"trigger": "minecraft:consume_item", "conditions": {"item": {"predicates": {"minecraft:entity_data": "{id:1}"}}}}}}
        self.assertIn("item-predicate", self.codes(data({"data/demo/advancement/a.json": wrong}), "ERROR"))

    def test_both_halves_together(self) -> None:
        loot = {"data/demo/loot_table/gem.json": {"pools": [{"entries": [{"functions": [{"components": {"minecraft:item_model": "demo:gem", "minecraft:tooltip_style": "demo:rare"}}]}]}]}}
        report = pack_check.check(self.write(data(loot)), self.write(resource()))
        self.assertEqual([f["message"].split()[0] for f in report["findings"]], ["tooltip_style"])

    def test_vanilla_references(self) -> None:
        pack = resource(files={"assets/demo/models/item/gem.json": {"parent": "minecraft:item/nothing", "textures": {"layer0": "demo:item/gem"}}})
        self.assertEqual(pack_check.check(self.write(pack))["errors"], 0)
        vanilla = self.write({"assets/minecraft/models/item/generated.json": {}})
        self.assertIn("missing-parent", self.codes(pack, "ERROR", vanilla=vanilla))

    def test_exit_codes(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()) as text, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(pack_check.main([str(self.write(resource()))]), 0)
            self.assertEqual(pack_check.main([str(self.write(resource(files={"pack.mcmeta": None})))]), 1)
            self.assertEqual(pack_check.main([str(Path(self.folder.name) / "absent.zip")]), 2)
        self.assertIn("0 errors", text.getvalue())


class OwnSheets(unittest.TestCase):
    """Textures that a shader of the kit reads as data follow other rules, but only those that the kit lists as its own."""

    setUp, write = PackCheckTests.setUp, PackCheckTests.write

    def codes(self, listed: bool, body: str = "say x\n") -> set[tuple[str, str]]:
        sheet, skin = "assets/mck/textures/entity/equipment/humanoid/wardrobe_chest.png", "assets/mck/textures/entity/wardrobe_bare.png"
        files = {sheet: png(256, 176), skin: png(64, 64), "assets/mck/equipment/wardrobe_chest.json": {"layers": {"humanoid": [{"texture": "mck:wardrobe_chest"}]}}}
        if listed:
            files["assets/mck/core-shader-kit.json"] = {"files": [sheet, skin]}
        report = pack_check.check(self.write(resource(files=files)), self.write(data({"data/demo/function/npc.mcfunction": body})))
        return {(f["code"], f["path"].rsplit("/", 1)[-1]) for f in report["findings"]}

    def test_only_listed_sheets_may_have_another_shape(self) -> None:
        self.assertEqual(self.codes(True), set())
        self.assertEqual(self.codes(False), {("texture-size", "wardrobe_chest.png"), ("unused", "wardrobe_bare.png")})

    def test_a_skin_worn_by_a_mannequin_is_used(self) -> None:
        self.assertNotIn(("unused", "wardrobe_bare.png"), self.codes(False, 'summon mannequin ~ ~ ~ {profile:{texture:"mck:entity/wardrobe_bare",model:"wide"}}\n'))


if __name__ == "__main__":
    unittest.main()
