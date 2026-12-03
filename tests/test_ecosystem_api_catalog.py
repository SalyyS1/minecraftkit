from __future__ import annotations

import copy
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ecosystem_api_catalog as catalog  # noqa: E402
import extract_ecosystem_api as extractor  # noqa: E402
import query_api  # noqa: E402
from mcp_server import MinecraftKitMcpServer  # noqa: E402


def class_file(name: str, *, methods: list[tuple[int, str, str]], access: int = 0x0021) -> bytes:
    """Assemble a minimal valid JVM class file (no code attributes) for extractor tests."""
    pool: list[bytes] = []

    def utf8(value: str) -> int:
        data = value.encode("utf-8")
        pool.append(b"\x01" + len(data).to_bytes(2, "big") + data)
        return len(pool)

    def klass(internal: str) -> int:
        index = utf8(internal)
        pool.append(b"\x07" + index.to_bytes(2, "big"))
        return len(pool)

    this_class = klass(name.replace(".", "/"))
    super_class = klass("java/lang/Object")
    encoded_methods = []
    for flags, method_name, descriptor in methods:
        encoded_methods.append(
            flags.to_bytes(2, "big") + utf8(method_name).to_bytes(2, "big")
            + utf8(descriptor).to_bytes(2, "big") + b"\x00\x00"
        )
    body = b"".join(pool)
    return (
        b"\xca\xfe\xba\xbe" + (0).to_bytes(2, "big") + (61).to_bytes(2, "big")
        + (len(pool) + 1).to_bytes(2, "big") + body
        + access.to_bytes(2, "big") + this_class.to_bytes(2, "big") + super_class.to_bytes(2, "big")
        + b"\x00\x00" + b"\x00\x00"
        + len(encoded_methods).to_bytes(2, "big") + b"".join(encoded_methods)
        + b"\x00\x00"
    )


def jar(entries: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, payload in entries.items():
            archive.writestr(name, payload)
    return buffer.getvalue()


class ExtractorTests(unittest.TestCase):
    def test_extracts_only_public_non_synthetic_api_in_scope(self) -> None:
        payload = jar({
            "demo/api/Api.class": class_file("demo.api.Api", methods=[
                (0x0009, "get", "()Ldemo/api/Api;"),
                (0x1001, "lambda$0", "()V"),       # synthetic -> dropped
                (0x0002, "hidden", "()V"),         # private -> dropped
            ]),
            "demo/api/Api$Inner.class": class_file("demo.api.Api$Inner", methods=[(0x0001, "run", "()V")]),
            "demo/internal/Impl.class": class_file("demo.internal.Impl", methods=[(0x0001, "x", "()V")]),
            "demo/libs/Shaded.class": class_file("demo.libs.Shaded", methods=[(0x0001, "y", "()V")]),
            "META-INF/versions/17/demo/api/Api.class": b"ignored overlay",
            "plugin.yml": b"name: Demo\nmain: demo.Main\nfolia-supported: true\n",
        })
        classes = extractor.extract_artifact(payload, "g:a:1", ("demo.api.Api", "demo.libs"), ("demo.libs",))
        self.assertEqual(sorted(record["n"] for record in classes), ["demo.api.Api", "demo.api.Api$Inner"])
        api = next(record for record in classes if record["n"] == "demo.api.Api")
        self.assertEqual([member["n"] for member in api["m"]], ["get"])
        descriptor = extractor.read_descriptor(payload)
        self.assertEqual(descriptor, {"file": "plugin.yml", "name": "Demo", "main": "demo.Main", "folia-supported": True})

    def test_rejects_artifact_whose_sha256_does_not_match_the_pin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            (cache / "a-1.jar").write_bytes(b"tampered")
            artifact = {"coordinate": "g:a:1", "url": "https://example.invalid/a-1.jar", "sha256": "0" * 64}
            with self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"):
                extractor.fetch_artifact(artifact, cache, offline=True)

    def test_offline_mode_never_downloads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            artifact = {"coordinate": "g:a:1", "url": "https://example.invalid/a-1.jar", "sha256": "0" * 64}
            with self.assertRaises(FileNotFoundError):
                extractor.fetch_artifact(artifact, Path(tmp), offline=True)


class CommittedCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sources = catalog.load_sources(ROOT)
        cls.expanded = catalog.load_expanded_index(ROOT)

    def test_committed_catalog_validates_and_every_curated_symbol_exists_in_bytecode(self) -> None:
        self.assertEqual(catalog.validate_catalog(ROOT), [])
        names = {plugin["name"] for plugin in self.expanded["plugins"]}
        for expected in ("LuckPerms", "Vault", "PlaceholderAPI", "WorldGuard", "MythicMobs", "PacketEvents"):
            self.assertIn(expected, names)

    def test_every_artifact_is_pinned_to_https_jar_with_sha256(self) -> None:
        for plugin in self.sources["plugins"]:
            for artifact in plugin["artifacts"]:
                self.assertTrue(artifact["url"].startswith("https://") and artifact["url"].endswith(".jar"))
                self.assertRegex(artifact["sha256"], r"^[0-9a-f]{64}$")

    def test_expanded_index_is_query_api_compatible(self) -> None:
        records = [record for record in query_api.iter_records(self.expanded) if record["plugin"] == "LuckPerms"]
        self.assertTrue(any(
            record["id"] == "LuckPerms:net.luckperms.api.LuckPermsProvider#get()Lnet/luckperms/api/LuckPerms;"
            and record["return_type"] == "net.luckperms.api.LuckPerms"
            for record in records
        ))
        ids = [record["id"] for record in query_api.iter_records(self.expanded)]
        self.assertEqual(len(ids), len(set(ids)), "ecosystem API ids must be unique")

    def test_query_api_cli_reads_ecosystem_catalog(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(SCRIPTS / "query_api.py"), "--catalog", "ecosystem", "getProtocolManager", "--plugin", "ProtocolLib", "--json"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertTrue(any(item["owner"] == "com.comphenix.protocol.ProtocolLibrary" for item in payload["results"]))

    def test_artifact_descriptor_names_are_enforced(self) -> None:
        by_name = {plugin["name"]: plugin for plugin in self.expanded["plugins"]}
        self.assertEqual(by_name["EssentialsX"]["plugin_descriptor"]["name"], "Essentials")
        self.assertTrue(by_name["WorldGuard"]["plugin_descriptor"]["folia-supported"])

    def test_validation_reports_a_fabricated_symbol(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            shutil.copy(ROOT / catalog.INDEX_RELATIVE, root / catalog.INDEX_RELATIVE)
            forged = copy.deepcopy(self.sources)
            forged["plugins"][0]["integration"]["entry_points"].append(
                {"symbol": "dev.aurelium.auraskills.api.AuraSkillsApi#inventedMethod", "usage": "does not exist"}
            )
            (root / catalog.SOURCES_RELATIVE).write_text(json.dumps(forged), encoding="utf-8")
            errors = catalog.validate_catalog(root)
            self.assertTrue(any("inventedMethod" in error for error in errors), errors)

    def test_validation_rejects_unproven_descriptor_and_bad_pins(self) -> None:
        broken = copy.deepcopy(self.sources)
        broken["plugins"][0]["descriptor_evidence"] = None
        with self.assertRaisesRegex(ValueError, "descriptor_evidence"):
            catalog.validate_sources_document(broken)
        broken = copy.deepcopy(self.sources)
        broken["plugins"][0]["artifacts"][0]["sha256"] = "abc"
        with self.assertRaisesRegex(ValueError, "sha256"):
            catalog.validate_sources_document(broken)


class McpEcosystemToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = MinecraftKitMcpServer(root=ROOT)

    def call(self, name: str, arguments: dict[str, object]) -> tuple[dict[str, object], bool]:
        raw = self.server.handle_message(json.dumps({
            "jsonrpc": "2.0", "id": 7, "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }))
        assert raw is not None
        result = json.loads(raw)["result"]
        return json.loads(result["content"][0]["text"]), bool(result["isError"])

    def test_search_api_spans_catalogs_and_filters_by_catalog(self) -> None:
        payload, is_error = self.call("mc_search_api", {"terms": "LuckPermsProvider", "limit": 5})
        self.assertFalse(is_error)
        self.assertGreaterEqual(payload["total"], 2)
        self.assertTrue(all(item["catalog"] == "ecosystem" for item in payload["results"]))
        rpg_only, _ = self.call("mc_search_api", {"terms": "LuckPermsProvider", "catalog": "rpg"})
        self.assertEqual(rpg_only["total"], 0)

    def test_list_plugins_keeps_rpg_default_and_exposes_ecosystem(self) -> None:
        default, _ = self.call("mc_list_plugins", {})
        self.assertEqual(default["plugin_count"], 10)
        ecosystem, is_error = self.call("mc_list_plugins", {"catalog": "ecosystem", "include_insights": False})
        self.assertFalse(is_error)
        self.assertEqual(ecosystem["plugin_count"], len(self.server.store.ecosystem_sources()["plugins"]))
        vault, _ = self.call("mc_list_plugins", {"plugin": "Vault"})
        self.assertEqual(vault["plugin_count"], 1)
        self.assertEqual(vault["plugins"][0]["catalog"], "ecosystem")
        self.assertTrue(vault["plugins"][0]["integration"]["services"])

    def test_inspect_type_resolves_ecosystem_type_with_artifact_provenance(self) -> None:
        payload, is_error = self.call(
            "mc_inspect_type",
            {"type_name": "net.milkbowl.vault.economy.Economy", "member_filter": "withdraw"},
        )
        self.assertFalse(is_error)
        self.assertEqual(payload["catalog"], "ecosystem")
        self.assertEqual(payload["artifact"], "com.github.MilkBowl:VaultAPI:1.7.1")
        names = {method["name"] for method in payload["methods"]}
        self.assertIn("withdrawPlayer", names)
        self.assertTrue(all("withdraw" in name.casefold() for name in names))
        rpg_first, _ = self.call("mc_inspect_type", {"type_name": "CoreEvents", "plugin": "CoreTools"})
        self.assertEqual(rpg_first["catalog"], "rpg")


if __name__ == "__main__":
    unittest.main()
