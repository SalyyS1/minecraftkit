from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import custom_content_deployer as deployer  # noqa: E402
import custom_content_generator as generator  # noqa: E402
from mcp_server import MinecraftKitMcpServer  # noqa: E402

try:  # PyYAML is optional; when present it proves the emitted YAML parses.
    import yaml  # type: ignore
except ImportError:  # pragma: no cover - depends on environment
    yaml = None

PNG_1X1 = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360f8cf00000301010018dd8db00000000049454e44ae426082"
)

SPEC: dict[str, Any] = {
    "pack": {"name": "salyvn_gear", "namespace": "salyvn", "author": "SalyVn", "version": "1.0"},
    "items": [
        {"id": "ruby", "display_name": "<red>Ruby", "texture": "salyvn:item/ruby", "lore": ["<!i><gray>Shiny"]},
        {"id": "ruby_sword", "material": "golden_sword", "model": "salyvn:item/ruby_sword"},
        {"id": "ruby_block", "kind": "block", "texture": "salyvn:block/ruby_block", "hardness": 4.5},
        {"id": "chair", "kind": "furniture", "model": "salyvn:item/chair", "seat": [0, 0.5, 0]},
    ],
}


def make_pack(root: Path) -> Path:
    pack = root / "src_pack"
    (pack / "assets/salyvn/textures/item").mkdir(parents=True)
    (pack / "assets/salyvn/textures/block").mkdir(parents=True)
    (pack / "assets/salyvn/models/item").mkdir(parents=True)
    (pack / "assets/salyvn/textures/item/ruby.png").write_bytes(PNG_1X1)
    (pack / "assets/salyvn/textures/block/ruby_block.png").write_bytes(PNG_1X1)
    model = {"parent": "minecraft:item/handheld", "textures": {"layer0": "salyvn:item/ruby"}}
    (pack / "assets/salyvn/models/item/ruby_sword.json").write_text(json.dumps(model), encoding="utf-8")
    (pack / "assets/salyvn/models/item/chair.json").write_text(json.dumps(model), encoding="utf-8")
    (pack / "pack.mcmeta").write_text('{"pack": {"pack_format": 64, "description": "x"}}', encoding="utf-8")
    return pack


class FakeSftp:
    """In-memory stand-in exposing the paramiko SFTPClient subset SftpTarget uses."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.dirs: set[str] = {"/", "/srv", "/srv/mc"}

    def stat(self, path: str) -> object:
        if path in self.files or path in self.dirs:
            return object()
        raise FileNotFoundError(path)

    def mkdir(self, path: str) -> None:
        self.dirs.add(path)

    def open(self, path: str, mode: str) -> Any:
        fake = self

        class Handle:
            def __enter__(self) -> "Handle":
                return self

            def __exit__(self, *exc: object) -> None:
                return None

            def read(self) -> bytes:
                return fake.files[path]

            def write(self, data: bytes) -> None:
                fake.files[path] = bytes(data)

        if "r" in mode and path not in self.files:
            raise FileNotFoundError(path)
        return Handle()

    def posix_rename(self, src: str, dst: str) -> None:
        self.files[dst] = self.files.pop(src)

    def rename(self, src: str, dst: str) -> None:
        self.posix_rename(src, dst)

    def remove(self, path: str) -> None:
        if path not in self.files:
            raise FileNotFoundError(path)
        del self.files[path]


class GeneratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.pack = make_pack(self.root)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_nexo_items_follow_documented_keys(self) -> None:
        out = generator.generate(SPEC, self.pack, ["nexo"])
        files = out["files"]
        cfg = "plugins/Nexo/items/salyvn_gear/salyvn_gear.yml"
        self.assertIn(cfg, files)
        self.assertIn("plugins/Nexo/pack/external_packs/salyvn_gear/assets/salyvn/textures/item/ruby.png", files)
        self.assertIn("plugins/Nexo/pack/external_packs/salyvn_gear/pack.mcmeta", files)
        tree, _ = generator.build_nexo_items(generator.normalize_spec(SPEC))
        self.assertEqual(tree["ruby"], {
            "itemname": "<red>Ruby", "material": "PAPER", "lore": ["<!i><gray>Shiny"],
            "Pack": {"texture": "salyvn:item/ruby"},
        })
        self.assertEqual(tree["ruby_sword"]["Pack"], {"model": "salyvn:item/ruby_sword"})
        self.assertEqual(tree["ruby_block"]["Pack"], {"parent_model": "block/cube_all", "texture": "salyvn:block/ruby_block"})
        self.assertEqual(tree["ruby_block"]["Mechanics"], {"custom_block": {"type": "NOTEBLOCK", "model": "ruby_block"}})
        self.assertEqual(tree["chair"]["Mechanics"], {"furniture": {"hitbox": {"barriers": ["0,0,0"]}}})
        if yaml is not None:
            self.assertEqual(yaml.safe_load(files[cfg].decode("utf-8")), tree)

    def test_craftengine_pack_layout_and_config(self) -> None:
        out = generator.generate(SPEC, self.pack, ["craftengine"])
        files = out["files"]
        base = "plugins/CraftEngine/resources/salyvn_gear"
        self.assertIn(f"{base}/pack.yml", files)
        self.assertIn(f"{base}/resourcepack/assets/salyvn/models/item/chair.json", files)
        self.assertNotIn(f"{base}/resourcepack/pack.mcmeta", files)
        tree, _ = generator.build_craftengine_config(generator.normalize_spec(SPEC))
        items = tree["items"]
        self.assertEqual(items["salyvn:ruby"], {
            "material": "paper", "data": {"item_name": "<red>Ruby", "lore": ["<!i><gray>Shiny"]},
            "texture": "salyvn:item/ruby",
        })
        block = items["salyvn:ruby_block"]
        self.assertEqual(block["model"], "salyvn:block/ruby_block")
        self.assertEqual(block["behavior"]["type"], "block_item")
        self.assertEqual(block["behavior"]["block"]["state"], {"auto_state": "note_block", "texture": "salyvn:block/ruby_block"})
        self.assertEqual(block["behavior"]["block"]["settings"], {"hardness": 4.5})
        self.assertEqual(block["behavior"]["block"]["loot"], {"template": "default:loot_table/self"})
        chair = items["salyvn:chair"]["behavior"]
        self.assertEqual(chair["type"], "furniture_item")
        ground = chair["furniture"]["variants"]["ground"]
        self.assertEqual(ground["elements"], [{"item": "salyvn:chair"}])
        self.assertEqual(ground["hitboxes"][0]["seats"], ["0,0.5,0"])
        self.assertEqual(chair["furniture"]["loot"]["arguments"], {"item": "salyvn:chair"})
        if yaml is not None:
            self.assertEqual(yaml.safe_load(files[f"{base}/configuration/salyvn_gear.yml"].decode("utf-8")), tree)
            self.assertEqual(yaml.safe_load(files[f"{base}/pack.yml"].decode("utf-8"))["namespace"], "salyvn")

    def test_itemsadder_contents_layout_and_graphics(self) -> None:
        out = generator.generate(SPEC, self.pack, ["itemsadder"])
        files = out["files"]
        cfg = "plugins/ItemsAdder/contents/salyvn/configs/salyvn_gear.yml"
        self.assertIn(cfg, files)
        self.assertIn("plugins/ItemsAdder/contents/salyvn/resourcepack/assets/salyvn/textures/block/ruby_block.png", files)
        tree, warnings = generator.build_itemsadder_config(generator.normalize_spec(SPEC))
        self.assertEqual(tree["info"], {"namespace": "salyvn"})
        items = tree["items"]
        self.assertEqual(items["ruby"], {
            "name": "<red>Ruby", "lore": ["<!i><gray>Shiny"], "material": "PAPER", "graphics": {"texture": "item/ruby"},
        })
        self.assertEqual(items["ruby_sword"]["graphics"], {"model": "item/ruby_sword"})
        self.assertEqual(items["ruby_block"]["behaviours"], {"block": {"placed_model": {"type": "REAL_NOTE"}, "hardness": 4.5}})
        self.assertEqual(items["chair"]["behaviours"], {"furniture": {"solid": True}})
        self.assertTrue(any("4.0.13" in w for w in warnings))
        self.assertEqual(out["summary"]["platforms"]["itemsadder"]["reload_command"], "iazip")
        if yaml is not None:
            self.assertEqual(yaml.safe_load(files[cfg].decode("utf-8")), tree)
        foreign = {"pack": SPEC["pack"], "items": [{"id": "x", "texture": "minecraft:item/diamond"}]}
        with self.assertRaises(generator.SpecError):
            generator.build_itemsadder_config(generator.normalize_spec(foreign))

    def test_modelengine_furniture_is_craftengine_only(self) -> None:
        spec = {"pack": SPEC["pack"], "items": [{"id": "statue", "kind": "furniture", "modelengine_model": "statue"}]}
        tree, warnings = generator.build_craftengine_config(generator.normalize_spec(spec))
        element = tree["items"]["salyvn:statue"]["behavior"]["furniture"]["variants"]["ground"]["elements"][0]
        self.assertEqual(element, {"type": "model_engine", "model": "statue"})
        self.assertTrue(warnings)
        with self.assertRaises(generator.SpecError):
            generator.generate(spec, self.pack, ["nexo"])

    def test_rejects_missing_files_and_bad_ids(self) -> None:
        bad_ref = {"pack": SPEC["pack"], "items": [{"id": "ghost", "texture": "salyvn:item/ghost"}]}
        with self.assertRaisesRegex(generator.SpecError, "missing from the pack"):
            generator.generate(bad_ref, self.pack, ["craftengine"])
        for item in ({"id": "Bad ID"}, {"id": "x", "texture": "salyvn:../evil"}, {"id": "x", "texture": "a", "model": "b"}):
            with self.assertRaises(generator.SpecError):
                generator.normalize_spec({"pack": SPEC["pack"], "items": [item]})
        with self.assertRaises(generator.SpecError):
            generator.normalize_spec({"pack": {"name": "p", "namespace": "minecraft"}, "items": [{"id": "x"}]})
        nexo_model_block = {"pack": SPEC["pack"], "items": [{"id": "b", "kind": "block", "model": "salyvn:item/chair"}]}
        with self.assertRaises(generator.SpecError):
            generator.generate(nexo_model_block, self.pack, ["nexo"])

    def test_yaml_emitter_quotes_special_strings(self) -> None:
        text = generator.dump_yaml({"a:b": {"k": "x: y #z", "n": 1, "t": True, "l": [{"p": "0,0,0", "q": [1]}]}})
        if yaml is not None:
            self.assertEqual(yaml.safe_load(text), {"a:b": {"k": "x: y #z", "n": 1, "t": True, "l": [{"p": "0,0,0", "q": [1]}]}})
        self.assertIn('"a:b":', text)

    def test_yaml_emitter_hardening(self) -> None:
        tree = {"on": 1, "null": 2, "ruby": "a b\x85c", "l": [[1, 2], {}, []]}
        text = generator.dump_yaml(tree)
        self.assertIn('"on": 1', text)
        self.assertIn('"null": 2', text)
        self.assertIn("\\u2028", text)
        self.assertIn("\\u0085", text)
        if yaml is not None:
            self.assertEqual(yaml.safe_load(text), tree)
        generator.dump_yaml({"x": "\ud800"}).encode("utf-8")  # lone surrogate is escaped, not fatal
        with self.assertRaises(generator.SpecError):
            generator.dump_yaml({"x": float("nan")})
        for bad in ({"id": "b", "kind": "block", "texture": "t", "hardness": float("inf")},
                    {"id": "f", "kind": "furniture", "model": "m", "seat": [0, float("nan"), 0]}):
            with self.assertRaises(generator.SpecError):
                generator.normalize_spec({"pack": SPEC["pack"], "items": [bad]})
        with self.assertRaises(generator.SpecError):
            generator.normalize_spec({"pack": {"name": "p", "namespace": ".."}, "items": [{"id": "x"}]})


def key_paths(tree: Any, wildcard_depth: int | None) -> set[str]:
    """Collect dotted key paths; the map level at `wildcard_depth` (item ids) becomes '*', lists become '[]'."""
    paths: set[str] = set()

    def walk(node: Any, prefix: str, depth: int) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                name = "*" if depth == wildcard_depth else str(key)
                path = f"{prefix}.{name}" if prefix else name
                paths.add(path)
                walk(value, path, depth + 1)
        elif isinstance(node, list):
            for value in node:
                walk(value, f"{prefix}[]", depth)

    walk(tree, "", 0)
    return paths


class DocumentedKeyTests(unittest.TestCase):
    """Every key path the generator emits must appear in an example transcribed from the official docs."""

    EXAMPLES = json.loads((ROOT / "tests" / "custom_content_doc_examples.json").read_text(encoding="utf-8"))
    SPEC_ALL = {
        "pack": SPEC["pack"],
        "items": SPEC["items"] + [
            {"id": "statue", "kind": "furniture", "model": "salyvn:item/chair", "modelengine_model": "statue", "hitbox": "none"},
            {"id": "model_block", "kind": "block", "model": "salyvn:item/chair"},
        ],
    }

    def documented(self, platform: str, depth: int | None) -> set[str]:
        paths: set[str] = set()
        for example in self.EXAMPLES[platform]["examples"]:
            paths |= key_paths(example, depth)
        return paths

    def assert_documented(self, tree: dict[str, Any], platform: str, depth: int | None) -> None:
        undocumented = key_paths(tree, depth) - self.documented(platform, depth)
        self.assertEqual(undocumented, set(), f"{platform} emits keys missing from the documented examples")

    def test_nexo_keys_are_documented(self) -> None:
        spec = dict(self.SPEC_ALL, items=[i for i in self.SPEC_ALL["items"] if i["id"] != "model_block"])
        tree, _ = generator.build_nexo_items(generator.normalize_spec(spec))
        self.assert_documented(tree, "nexo", 0)

    def test_craftengine_keys_are_documented(self) -> None:
        normalized = generator.normalize_spec(self.SPEC_ALL)
        tree, _ = generator.build_craftengine_config(normalized)
        self.assert_documented(tree, "craftengine", 1)
        pack_yml = {k: normalized["pack"][k] for k in ("author", "version", "description", "namespace")}
        self.assert_documented(pack_yml, "craftengine_pack", None)

    def test_itemsadder_keys_are_documented(self) -> None:
        tree, _ = generator.build_itemsadder_config(generator.normalize_spec(self.SPEC_ALL))
        self.assert_documented(tree, "itemsadder", 1)


class DeployerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.pack = make_pack(self.root)
        self.server = self.root / "server"
        self.server.mkdir()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_local(self, action: str, **extra: Any) -> dict[str, Any]:
        return deployer.deploy_custom_content(
            action=action, spec=SPEC, pack_dir=str(self.pack), target="local", server_root=str(self.server), **extra,
        )

    def test_plan_apply_diff_and_rollback_locally(self) -> None:
        plan = self.run_local("plan")
        self.assertTrue(plan["dry_run"])
        self.assertEqual(set(plan["counts"]), {"new"})
        self.assertFalse((self.server / "plugins").exists())

        applied = self.run_local("apply")
        self.assertEqual(applied["applied"], plan["counts"]["new"])
        cfg = self.server / "plugins/CraftEngine/resources/salyvn_gear/configuration/salyvn_gear.yml"
        self.assertTrue(cfg.is_file())
        first_backup = applied["backup_id"]

        self.assertEqual(self.run_local("apply")["applied"], 0)

        cfg.write_text(cfg.read_text(encoding="utf-8").replace("<red>Ruby", "<blue>Old"), encoding="utf-8")
        replan = self.run_local("plan")
        changed = [e for e in replan["plan"] if e["status"] == "changed"]
        self.assertEqual([e["path"] for e in changed], [cfg.relative_to(self.server).as_posix()])
        self.assertTrue(any(line.startswith("+") and "<red>Ruby" in line for line in changed[0]["diff"]))

        second = self.run_local("apply")
        self.assertEqual(second["applied"], 1)
        backup_copy = self.server / ".mckit-backups" / second["backup_id"] / "files" / cfg.relative_to(self.server)
        self.assertIn("<blue>Old", backup_copy.read_text(encoding="utf-8"))

        undo = deployer.deploy_custom_content(action="rollback", target="local", server_root=str(self.server), backup_id=second["backup_id"])
        self.assertTrue(undo["ok"])
        self.assertIn("<blue>Old", cfg.read_text(encoding="utf-8"))

        undo_first = deployer.deploy_custom_content(action="rollback", target="local", server_root=str(self.server), backup_id=first_backup)
        self.assertEqual(undo_first["skipped"], [{"path": cfg.relative_to(self.server).as_posix(), "reason": "modified since deploy"}])
        self.assertFalse((self.server / "plugins/Nexo/items/salyvn_gear/salyvn_gear.yml").exists())

    def test_cli_plan_and_error_exit(self) -> None:
        spec_path = self.root / "spec.json"
        spec_path.write_text(json.dumps(SPEC), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = deployer.main(["plan", "--spec", str(spec_path), "--pack-dir", str(self.pack),
                                  "--platform", "craftengine", "--server-root", str(self.server)])
        self.assertEqual(code, 0)
        self.assertEqual(set(json.loads(out.getvalue())["counts"]), {"new"})
        with contextlib.redirect_stderr(io.StringIO()) as err:
            code = deployer.main(["apply", "--spec", str(spec_path), "--pack-dir", str(self.pack), "--server-root", str(self.root / "missing")])
        self.assertEqual(code, 1)
        self.assertIn("server_root", err.getvalue())

    def test_rollback_rejects_bad_backup_id(self) -> None:
        with self.assertRaises(RuntimeError):
            deployer.deploy_custom_content(action="rollback", target="local", server_root=str(self.server), backup_id="../../etc")

    def test_sftp_target_writes_atomically_under_root(self) -> None:
        fake = FakeSftp()
        target = deployer.SftpTarget(fake, "/srv/mc")
        files = generator.generate(SPEC, self.pack, ["nexo"])["files"]
        result = deployer.apply_files(files, target)
        self.assertEqual(result["applied"], len(files))
        self.assertIn("/srv/mc/plugins/Nexo/items/salyvn_gear/salyvn_gear.yml", fake.files)
        self.assertIn("/srv/mc/plugins/Nexo/items/salyvn_gear", fake.dirs)
        self.assertFalse(any(path.endswith(".tmp") for path in fake.files))
        with self.assertRaises(ValueError):
            target.read("../escape.yml")
        undo = deployer.rollback(target, result["backup_id"])
        self.assertEqual(len(undo["removed"]), len(files))

    def test_sftp_target_falls_back_without_posix_rename(self) -> None:
        fake = FakeSftp()

        def no_posix_rename(src: str, dst: str) -> None:
            raise OSError("posix-rename@openssh.com unsupported")

        def strict_rename(src: str, dst: str) -> None:
            if dst in fake.files:
                raise OSError("target exists")
            fake.files[dst] = fake.files.pop(src)

        fake.posix_rename = no_posix_rename  # type: ignore[method-assign]  # simulate a server lacking the extension
        fake.rename = strict_rename  # type: ignore[method-assign]
        target = deployer.SftpTarget(fake, "/srv/mc")
        target.write("plugins/a.yml", b"one")
        target.write("plugins/a.yml", b"two")
        self.assertEqual(fake.files["/srv/mc/plugins/a.yml"], b"two")
        self.assertFalse(any(path.endswith(".tmp") for path in fake.files))

    def test_sftp_plan_never_connects(self) -> None:
        plan = deployer.deploy_custom_content(action="plan", spec=SPEC, pack_dir=str(self.pack), target="sftp", sftp={"host": "203.0.113.9"})
        self.assertEqual(set(plan["counts"]), {"remote_unchecked"})

    def test_reload_dry_run_uses_documented_commands(self) -> None:
        result = self.run_local("apply", reload={"enabled": True, "rcon_password": "pw-secret-1", "dry_run": True})
        commands = {r["platform"]: r["command"] for r in result["reload"]}
        self.assertEqual(commands, {"nexo": "nexo reload", "craftengine": "ce reload all"})


class McpToolTests(unittest.TestCase):
    def test_tool_generate_via_mcp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pack = make_pack(Path(tmp))
            server = MinecraftKitMcpServer(root=ROOT)
            raw = server.handle_message(json.dumps({
                "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "mc_pack_deploy_custom_content", "arguments": {
                    "action": "generate", "spec": SPEC, "pack_dir": str(pack), "platforms": ["craftengine"],
                }},
            }))
            assert raw is not None
            result = json.loads(raw)["result"]
            self.assertFalse(result["isError"])
            payload = json.loads(result["content"][0]["text"])
            self.assertIn("plugins/CraftEngine/resources/salyvn_gear/pack.yml", payload["configs"])


if __name__ == "__main__":
    unittest.main()
