"""Tests for the Fabric / NeoForge mod-development tools (resolver, scaffold, jar inspector, MCP wiring)."""

from __future__ import annotations

import io
import json
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import mcp_server  # noqa: E402
import mod_jar_inspector  # noqa: E402
import mod_project_scaffold  # noqa: E402
import mod_toolchain_versions as tc  # noqa: E402


# --------------------------------------------------------------------------- fixtures
class ClassWriter:
    """Tiny class-file writer: enough constant pool + annotations to exercise the inspector."""

    def __init__(self, name: str, *, interface: bool = False, major: int = 65) -> None:
        self.pool: list[bytes] = []
        self.index: dict[tuple, int] = {}
        self.name, self.interface, self.major = name, interface, major
        self.refs: list[str] = []
        self.class_annotations: list[tuple[str, dict]] = []
        self.methods: list[tuple[str, str, list[tuple[str, dict]]]] = []

    def _add(self, key: tuple, payload: bytes) -> int:
        if key not in self.index:
            self.pool.append(payload)
            self.index[key] = len(self.pool)
        return self.index[key]

    def utf8(self, text: str) -> int:
        raw = text.encode("utf-8")
        return self._add(("u", text), b"\x01" + struct.pack(">H", len(raw)) + raw)

    def cls(self, name: str) -> int:
        return self._add(("c", name), b"\x07" + struct.pack(">H", self.utf8(name)))

    def _value(self, value) -> bytes:
        if isinstance(value, str):
            return b"s" + struct.pack(">H", self.utf8(value))
        if isinstance(value, list):
            return b"[" + struct.pack(">H", len(value)) + b"".join(self._value(v) for v in value)
        if "class" in value:
            return b"c" + struct.pack(">H", self.utf8(value["class"]))
        return b"e" + struct.pack(">HH", self.utf8(value["enum"]), self.utf8(value["value"]))

    def _annotations(self, annotations) -> bytes:
        body = struct.pack(">H", len(annotations))
        for descriptor, values in annotations:
            body += struct.pack(">HH", self.utf8(descriptor), len(values))
            for key, value in values.items():
                body += struct.pack(">H", self.utf8(key)) + self._value(value)
        return struct.pack(">H", self.utf8("RuntimeInvisibleAnnotations")) + struct.pack(">I", len(body)) + body

    def build(self) -> bytes:
        this_index, super_index = self.cls(self.name), self.cls("java/lang/Object")
        for ref in self.refs:
            self.cls(ref)
        methods = b""
        for name, descriptor, annotations in self.methods:
            attrs = [self._annotations(annotations)] if annotations else []
            methods += struct.pack(">HHHH", 0x0001, self.utf8(name), self.utf8(descriptor), len(attrs)) + b"".join(attrs)
        class_attrs = [self._annotations(self.class_annotations)] if self.class_annotations else []
        tail = struct.pack(">HHHH", 0x0601 if self.interface else 0x0021, this_index, super_index, 0)
        tail += struct.pack(">H", 0) + struct.pack(">H", len(self.methods)) + methods
        tail += struct.pack(">H", len(class_attrs)) + b"".join(class_attrs)
        pool = struct.pack(">H", len(self.pool) + 1) + b"".join(self.pool)
        return struct.pack(">IHH", 0xCAFEBABE, 0, self.major) + pool + tail


MIXIN = "Lorg/spongepowered/asm/mixin/Mixin;"
INJECT = "Lorg/spongepowered/asm/mixin/injection/Inject;"


def make_jar(path: Path, entries: dict[str, bytes | str]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data if isinstance(data, bytes) else data.encode("utf-8"))
    return path


def fabric_jar(path: Path, *, minecraft: str = "~26.3", extra_depends: dict | None = None) -> Path:
    main = ClassWriter("com/example/demo/DemoMod")
    main.refs = ["com/example/demo/Helper", "com/example/demo/mixin/ServerMixin"]
    helper = ClassWriter("com/example/demo/Helper")
    helper.refs = ["net/minecraft/client/Minecraft"]
    client_entry = ClassWriter("com/example/demo/client/DemoClient")
    client_entry.refs = ["net/minecraft/client/Minecraft"]
    server_mixin = ClassWriter("com/example/demo/mixin/ServerMixin")
    server_mixin.class_annotations = [(MIXIN, {"value": [{"class": "Lnet/minecraft/server/MinecraftServer;"}]})]
    server_mixin.methods = [
        ("demo$ok", "()V", [(INJECT, {"method": ["loadLevel"]})]),
        ("demo$bad", "()V", [(INJECT, {"method": ["doesNotExist()V"]})]),
    ]
    common_client_target = ClassWriter("com/example/demo/mixin/HudMixin")
    common_client_target.class_annotations = [(MIXIN, {"value": [{"class": "Lnet/minecraft/client/gui/Gui;"}]})]
    accessor = ClassWriter("com/example/demo/mixin/ServerAccessor", interface=True)
    accessor.class_annotations = [(MIXIN, {"value": [{"class": "Lnet/minecraft/server/MinecraftServer;"}]})]
    depends = {"fabricloader": ">=0.20.1", "minecraft": minecraft, "java": ">=25", "fabric-api": "*"}
    depends.update(extra_depends or {})
    meta = {
        "schemaVersion": 1, "id": "demo", "version": "1.0.0", "environment": "*",
        "entrypoints": {"main": ["com.example.demo.DemoMod"], "client": ["com.example.demo.client.DemoClient"],
                        "server": ["com.example.demo.Missing"]},
        "mixins": ["demo.mixins.json"],
        "depends": depends,
    }
    config = {"required": True, "package": "com.example.demo.mixin", "compatibilityLevel": "JAVA_25",
              "mixins": ["ServerMixin", "HudMixin", "ServerAccessor", "Ghost"]}
    return make_jar(path, {
        "fabric.mod.json": json.dumps(meta),
        "demo.mixins.json": json.dumps(config),
        "com/example/demo/DemoMod.class": main.build(),
        "com/example/demo/Helper.class": helper.build(),
        "com/example/demo/client/DemoClient.class": client_entry.build(),
        "com/example/demo/mixin/ServerMixin.class": server_mixin.build(),
        "com/example/demo/mixin/HudMixin.class": common_client_target.build(),
        "com/example/demo/mixin/ServerAccessor.class": accessor.build(),
    })


def fake_fetch(table: dict[str, bytes]):
    def fetch(url: str, timeout: float) -> bytes:
        if url in table:
            return table[url]
        raise tc.ToolchainLookupError(f"404 {url}")
    return fetch


def maven(*versions: str) -> bytes:
    return ("<metadata><versioning><versions>" + "".join(f"<version>{v}</version>" for v in versions)
            + "</versions></versioning></metadata>").encode()


DETAIL_URL = "https://piston-meta.mojang.com/v1/packages/abc/26.3.json"
LIVE = {
    tc.MOJANG_MANIFEST_URL: json.dumps({"versions": [{"id": "26.3", "url": DETAIL_URL},
                                                      {"id": "1.21.11", "url": DETAIL_URL.replace("26.3", "1.21.11")}]}).encode(),
    DETAIL_URL: json.dumps({"javaVersion": {"majorVersion": 25}}).encode(),
    tc.FABRIC_GAME_URL: json.dumps([{"version": "26.3", "stable": True}, {"version": "1.21.11", "stable": True}]).encode(),
    tc.FABRIC_LOADER_URL: json.dumps([{"version": "0.21.0", "stable": False}, {"version": "0.20.9", "stable": True},
                                      {"version": "0.20.10", "stable": True}]).encode(),
    tc.LOOM_URL: maven("1.19.7", "1.19.10", "1.20.0-alpha.35"),
    tc.FABRIC_API_URL: maven("0.168.0+26.3", "0.168.10+26.3", "0.169.0+26.4", "0.141.6+1.21.11"),
    tc.FABRIC_TEMPLATE_WRAPPER_URL.format(ref="26.3"):
        b"distributionUrl=https\\://services.gradle.org/distributions/gradle-9.9.0-bin.zip\n",
    tc.NEOFORGE_URL: maven("26.3.0.5-beta", "26.3.0.119", "26.3.0.120", "21.1.268", "26.1.2.130"),
    tc.MDG_URL: maven("2.0.149", "2.0.150-beta"),
}


# --------------------------------------------------------------------------- resolver
class ToolchainResolverTests(unittest.TestCase):
    def test_live_fabric_unobfuscated(self) -> None:
        result = tc.resolve_toolchain("fabric", "26.3", resolver=tc.ToolchainResolver(fetch=fake_fetch(LIVE)))
        self.assertEqual(result["loom_plugin_id"], "net.fabricmc.fabric-loom")
        self.assertEqual(result["mappings"], "none")
        self.assertEqual(result["loom"]["value"], "1.19.10")
        self.assertEqual(result["fabric_loader"]["value"], "0.20.10")
        self.assertEqual(result["fabric_api"]["value"], "0.168.10+26.3")
        self.assertEqual(result["gradle"]["value"], "9.9.0")
        self.assertEqual(result["java"], {"value": 25, "source": "live", "url": DETAIL_URL})
        self.assertEqual(result["resolution"], "live")

    def test_live_neoforge_prefers_stable_build(self) -> None:
        result = tc.resolve_toolchain("neoforge", "26.3", resolver=tc.ToolchainResolver(fetch=fake_fetch(LIVE)))
        self.assertEqual(result["neoforge"]["value"], "26.3.0.120")
        self.assertEqual(result["moddevgradle"]["value"], "2.0.149")
        self.assertEqual(result["gradle"]["source"], "pinned")  # template URL missing in the fake table
        self.assertEqual(result["resolution"], "mixed")

    def test_offline_uses_dated_pinned_values(self) -> None:
        result = tc.resolve_toolchain("fabric", "1.21.11", resolver=tc.ToolchainResolver(offline=True))
        self.assertEqual(result["loom_plugin_id"], "net.fabricmc.fabric-loom-remap")
        self.assertEqual(result["mappings"], "mojmap")
        self.assertEqual(result["java"]["value"], 21)
        self.assertEqual(result["fabric_api"]["value"], "0.141.6+1.21.11")
        self.assertEqual(result["resolution"], "pinned")
        self.assertEqual(result["pinned_snapshot_date"], tc.PINNED_RETRIEVED_AT)

    def test_rejects_invalid_combinations(self) -> None:
        offline = tc.ToolchainResolver(offline=True)
        with self.assertRaisesRegex(ValueError, "unobfuscated"):
            tc.resolve_toolchain("fabric", "26.3", mappings="yarn", resolver=offline)
        with self.assertRaisesRegex(ValueError, "1.21.1\\+"):
            tc.resolve_toolchain("neoforge", "1.20.1", resolver=offline)
        with self.assertRaisesRegex(ValueError, "loader"):
            tc.resolve_toolchain("forge", "1.21.1", resolver=offline)
        with self.assertRaisesRegex(ValueError, "not a recognised"):
            tc.resolve_toolchain("fabric", "latest; rm -rf", resolver=offline)
        with self.assertRaisesRegex(ValueError, "version manifest"):
            tc.resolve_toolchain("fabric", "26.9", resolver=tc.ToolchainResolver(fetch=fake_fetch(LIVE)))

    def test_neoforge_prefix_and_java_boundaries(self) -> None:
        self.assertEqual(tc.neoforge_prefix("1.21.1"), "21.1.")
        self.assertEqual(tc.neoforge_prefix("1.21"), "21.0.")
        self.assertEqual(tc.neoforge_prefix("26.3"), "26.3.0.")
        self.assertEqual(tc.neoforge_prefix("26.1.2"), "26.1.2.")
        self.assertEqual([tc.pinned_java_for(v) for v in ("26.1", "1.21.11", "1.20.5", "1.20.4", "1.17.1", "1.16.5")],
                         [25, 21, 21, 17, 16, 8])

    def test_default_fetch_refuses_unlisted_hosts(self) -> None:
        with self.assertRaises(tc.ToolchainLookupError):
            tc._default_fetch("https://example.com/x", 1.0)
        with self.assertRaises(tc.ToolchainLookupError):
            tc._default_fetch("http://meta.fabricmc.net/v2/versions/game", 1.0)


# --------------------------------------------------------------------------- scaffold
class ScaffoldTests(unittest.TestCase):
    def offline(self) -> tc.ToolchainResolver:
        return tc.ToolchainResolver(offline=True)

    def test_fabric_unobfuscated_scaffold(self) -> None:
        result = mod_project_scaffold.generate_scaffold(
            {"loader": "fabric", "mc_version": "26.3", "mod_id": "demo-mod"}, resolver=self.offline())
        files = result["files"]
        build = files["build.gradle"]
        self.assertIn("id 'net.fabricmc.fabric-loom' version", build)
        self.assertNotIn("modImplementation", build)
        self.assertNotIn("mappings", build)
        self.assertIn("it.options.release = 25", build)
        meta = json.loads(files["src/main/resources/fabric.mod.json"])
        self.assertEqual(meta["depends"]["java"], ">=25")
        self.assertEqual(meta["entrypoints"]["main"], ["com.example.demo_mod.DemoMod"])
        self.assertIn("src/client/java/com/example/demo_mod/client/mixin/ExampleClientMixin.java", files)
        self.assertEqual(json.loads(files["src/client/resources/demo-mod.client.mixins.json"])["client"],
                         ["ExampleClientMixin"])
        self.assertIn("gradle-9.8.2-bin.zip", files["gradle/wrapper/gradle-wrapper.properties"])
        self.assertTrue(any("pinned" in step for step in result["next_steps"]))

    def test_fabric_obfuscated_uses_remap_plugin_and_mojmap(self) -> None:
        files = mod_project_scaffold.generate_scaffold(
            {"loader": "fabric", "mc_version": "1.21.11", "mod_id": "demo", "include_mixins": False},
            resolver=self.offline())["files"]
        self.assertIn("net.fabricmc.fabric-loom-remap", files["build.gradle"])
        self.assertIn("mappings loom.officialMojangMappings()", files["build.gradle"])
        self.assertIn('modImplementation "net.fabricmc:fabric-loader', files["build.gradle"])
        self.assertNotIn("mixins", json.loads(files["src/main/resources/fabric.mod.json"]))

    def test_neoforge_scaffold_with_parchment(self) -> None:
        files = mod_project_scaffold.generate_scaffold(
            {"loader": "neoforge", "mc_version": "1.21.1", "mod_id": "demo_mod", "package": "dev.salyvn.demo"},
            resolver=self.offline())["files"]
        self.assertIn("id 'net.neoforged.moddev' version '2.0.149'", files["build.gradle"])
        self.assertIn("parchment {", files["build.gradle"])
        self.assertIn("neo_version=21.1.268", files["gradle.properties"])
        self.assertIn("parchment_mappings_version=2024.11.17", files["gradle.properties"])
        toml = files["src/main/templates/META-INF/neoforge.mods.toml"]
        self.assertIn('config="demo_mod.mixins.json"', toml)
        self.assertIn("@Mod(value = DemoMod.MOD_ID, dist = Dist.CLIENT)",
                      files["src/main/java/dev/salyvn/demo/client/DemoModClient.java"])

    def test_neoforge_unobfuscated_has_no_parchment(self) -> None:
        files = mod_project_scaffold.generate_scaffold(
            {"loader": "neoforge", "mc_version": "26.3", "mod_id": "demo_mod"}, resolver=self.offline())["files"]
        self.assertNotIn("parchment", files["build.gradle"])
        self.assertIn("JavaLanguageVersion.of(25)", files["build.gradle"])

    def test_validation(self) -> None:
        bad = [
            {"loader": "neoforge", "mc_version": "26.3", "mod_id": "has-dash"},
            {"loader": "fabric", "mc_version": "26.3", "mod_id": "X"},
            {"loader": "fabric", "mc_version": "26.3", "mod_id": "demo", "package": "com.class.demo"},
            {"loader": "fabric", "mc_version": "26.3", "mod_id": "demo", "mod_name": 'evil"name'},
            {"loader": "fabric", "mc_version": "26.3", "mod_id": "demo", "include_mixins": "yes"},
        ]
        for args in bad:
            with self.subTest(args=args), self.assertRaises(ValueError):
                mod_project_scaffold.generate_scaffold(args, resolver=self.offline())

    def test_write_refuses_overwrite_and_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            written = mod_project_scaffold.write_scaffold(tmp, {"a/b.txt": "x"})
            self.assertEqual(Path(written[0]).read_text(encoding="utf-8"), "x")
            with self.assertRaises(FileExistsError):
                mod_project_scaffold.write_scaffold(tmp, {"a/b.txt": "y"})
            mod_project_scaffold.write_scaffold(tmp, {"a/b.txt": "y"}, overwrite=True)
            self.assertEqual(Path(written[0]).read_text(encoding="utf-8"), "y")
            with self.assertRaises(ValueError):
                mod_project_scaffold.write_scaffold(tmp, {"../escape.txt": "z"})


# --------------------------------------------------------------------------- inspector
class InspectorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def codes(self, report) -> dict[str, str]:
        return {f["code"]: f["severity"] for f in report["findings"]}

    def test_fabric_jar_findings(self) -> None:
        report = mod_jar_inspector.inspect_mod_jar(fabric_jar(self.dir / "demo.jar"))
        codes = self.codes(report)
        self.assertEqual(report["loaders"], ["fabric"])
        self.assertEqual(report["verdict"], "fail")
        self.assertEqual(codes["fabric.entrypoint_missing"], "error")      # server entrypoint
        self.assertEqual(codes["mixin.class_missing"], "error")            # Ghost
        self.assertEqual(codes["mixin.direct_reference"], "error")         # DemoMod -> ServerMixin
        self.assertEqual(codes["side.common_mixin_client_target"], "warning")
        side = [f for f in report["findings"] if f["code"] == "side.client_ref_from_common"]
        self.assertEqual(len(side), 1)
        self.assertIn("com/example/demo/DemoMod -> com/example/demo/Helper", side[0]["message"])
        self.assertEqual(report["stats"]["bytecode_java"], 21)
        # The accessor interface and the client entrypoint are legitimate and must not be flagged.
        self.assertFalse(any("ServerAccessor" in f["message"] for f in report["findings"]))
        self.assertFalse(any("DemoClient" in f["message"] for f in report["findings"]))

    def test_legacy_fabric_dependency_severity_tracks_target(self) -> None:
        modern = mod_jar_inspector.inspect_mod_jar(
            fabric_jar(self.dir / "a.jar", extra_depends={"fabric": "*"}))
        legacy = mod_jar_inspector.inspect_mod_jar(
            fabric_jar(self.dir / "b.jar", minecraft=">=1.21.1", extra_depends={"fabric": "*"}))
        self.assertEqual(self.codes(modern)["fabric.legacy_fabric_id"], "error")
        self.assertEqual(self.codes(legacy)["fabric.legacy_fabric_id"], "info")

    def test_java_level_newer_than_minecraft_runtime(self) -> None:
        report = mod_jar_inspector.inspect_mod_jar(fabric_jar(self.dir / "c.jar", minecraft="~1.20.1"))
        self.assertEqual(self.codes(report)["java.too_new"], "error")  # Java 21 bytecode, 1.20.1 ships 17

    def test_mixin_targets_against_minecraft_jar(self) -> None:
        server = ClassWriter("net/minecraft/server/MinecraftServer")
        server.methods = [("loadLevel", "()V", [])]
        mc = make_jar(self.dir / "client.jar", {"net/minecraft/server/MinecraftServer.class": server.build()})
        report = mod_jar_inspector.inspect_mod_jar(fabric_jar(self.dir / "d.jar"), minecraft_jar=mc)
        missing = [f["message"] for f in report["findings"] if f["code"] == "targets.method_missing"]
        self.assertEqual(len(missing), 1)
        self.assertIn("doesNotExist", missing[0])
        self.assertTrue(any(f["code"] == "targets.class_missing" and "client/gui/Gui" in f["message"]
                            for f in report["findings"]))
        self.assertTrue(report["stats"]["mixin_target_check"]["checked"])

    def test_obfuscated_minecraft_jar_skips_target_check(self) -> None:
        mc = make_jar(self.dir / "obf.jar", {"abc.class": ClassWriter("abc").build()})
        report = mod_jar_inspector.inspect_mod_jar(fabric_jar(self.dir / "e.jar"), minecraft_jar=mc)
        self.assertEqual(self.codes(report)["targets.obfuscated_jar"], "info")

    def test_neoforge_toml_and_mod_annotations(self) -> None:
        common = ClassWriter("dev/demo/DemoMod")
        common.class_annotations = [("Lnet/neoforged/fml/common/Mod;", {"value": "wrong_id"})]
        common.refs = ["dev/demo/client/DemoClient"]
        client = ClassWriter("dev/demo/client/DemoClient")
        client.class_annotations = [("Lnet/neoforged/fml/common/Mod;", {
            "value": "demo", "dist": [{"enum": "Lnet/neoforged/api/distmarker/Dist;", "value": "CLIENT"}]})]
        client.refs = ["net/minecraft/client/Minecraft"]
        toml = (
            'license="MIT"\n[[mods]]\nmodId="demo"\nversion="1"\n'
            '[[dependencies.demo]]\nmodId="neoforge"\ntype="needed"\nversionRange="[21.1,)"\n'
            '[[dependencies.demo]]\nmodId="minecraft"\nmandatory=true\nversionRange="[1.21.1]"\nside="EVERYWHERE"\n'
            '[[accessTransformers]]\nfile="META-INF/missing_at.cfg"\n'
        )
        jar = make_jar(self.dir / "neo.jar", {
            "META-INF/neoforge.mods.toml": toml,
            "dev/demo/DemoMod.class": common.build(),
            "dev/demo/client/DemoClient.class": client.build(),
        })
        report = mod_jar_inspector.inspect_mod_jar(jar)
        if mod_jar_inspector.tomllib is None:
            self.skipTest("tomllib requires Python 3.11+")
        codes = self.codes(report)
        self.assertEqual(report["loaders"], ["neoforge"])
        for code in ("toml.dep_type", "toml.dep_side", "toml.at_missing", "neoforge.mod_value"):
            self.assertEqual(codes[code], "error", code)
        self.assertEqual(codes["toml.legacy_mandatory"], "warning")
        self.assertNotIn("side.client_ref_from_common", codes)  # client class is @Mod(dist = CLIENT)

    def test_lenient_json_and_non_mod_jar(self) -> None:
        jar = make_jar(self.dir / "lenient.jar", {"fabric.mod.json": '{"schemaVersion":1,"id":"demo","version":"1",}'})
        self.assertEqual(self.codes(mod_jar_inspector.inspect_mod_jar(jar))["json.non_strict"], "warning")
        plain = make_jar(self.dir / "plain.jar", {"a.txt": "x"})
        self.assertEqual(self.codes(mod_jar_inspector.inspect_mod_jar(plain))["loader.none"], "error")
        with self.assertRaises(FileNotFoundError):
            mod_jar_inspector.inspect_mod_jar(self.dir / "absent.jar")
        (self.dir / "bad.jar").write_bytes(b"not a zip")
        with self.assertRaises(ValueError):
            mod_jar_inspector.inspect_mod_jar(self.dir / "bad.jar")


# --------------------------------------------------------------------------- MCP wiring
class ModDevMcpTests(unittest.TestCase):
    def call(self, server, name: str, arguments: dict) -> dict:
        raw = server.handle_message(json.dumps({"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                                                "params": {"name": name, "arguments": arguments}}))
        return json.loads(raw)["result"]

    def test_tools_listed_and_callable(self) -> None:
        server = mcp_server.MinecraftKitMcpServer(tools="all")
        listed = json.loads(server.handle_message(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})))
        names = [tool["name"] for tool in listed["result"]["tools"]]
        for name in ("mc_mod_resolve_toolchain", "mc_mod_generate_scaffold", "mc_mod_inspect_jar"):
            self.assertEqual(names.count(name), 1)
        self.assertEqual(len(names), len(set(names)))

        result = self.call(server, "mc_mod_generate_scaffold",
                           {"loader": "fabric", "mc_version": "26.3", "mod_id": "demo", "offline": True})
        self.assertFalse(result["isError"])
        self.assertIn("build.gradle", json.loads(result["content"][0]["text"])["files"])

        bad = self.call(server, "mc_mod_inspect_jar", {"jar_path": "Z:/definitely/missing.jar"})
        self.assertTrue(bad["isError"])
        bad = self.call(server, "mc_mod_resolve_toolchain", {"loader": "fabric", "mc_version": "26.3",
                                                             "offline": "yes"})
        self.assertTrue(bad["isError"])

        with tempfile.TemporaryDirectory() as tmp:
            jar = fabric_jar(Path(tmp) / "demo.jar")
            report = json.loads(self.call(server, "mc_mod_inspect_jar",
                                          {"jar_path": str(jar), "max_findings": 2})["content"][0]["text"])
            self.assertEqual(len(report["findings"]), 2)
            self.assertGreater(report["truncated_findings"], 0)


if __name__ == "__main__":
    unittest.main()
