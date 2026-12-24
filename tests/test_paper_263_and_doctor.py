#!/usr/bin/env python3
"""Unit tests for Paper 26.3 (protocol 777) support, pack formats 97.1 and 121.0 (version.json of the release), and ecosystem_doctor."""

from __future__ import annotations

import gzip
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import bot_engine  # noqa: E402
import datapack_auditor  # noqa: E402
import ecosystem_doctor  # noqa: E402
import mc_proto_client  # noqa: E402
import mcp_server  # noqa: E402
import pack_auditor  # noqa: E402
import protocol_version_matrix  # noqa: E402
import qa_smoke_doctor  # noqa: E402
import server_fingerprint  # noqa: E402


# Files of a real server, for those who have one: MCKIT_REAL_FILES=/path/to/them. Without it these parts are left out.
REAL_FILES = os.environ.get("MCKIT_REAL_FILES", "/nowhere")


class Paper263AndDoctorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = mcp_server.MinecraftKitMcpServer(ROOT)

    def _call(self, name: str, arguments: dict) -> dict:
        req = json.dumps({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        })
        raw = self.server.handle_message(req)
        assert raw is not None
        resp = json.loads(raw)
        res = resp["result"]
        self.assertFalse(res["isError"], res)
        return json.loads(res["content"][0]["text"])

    def test_ecosystem_doctor_reads_dynamic_version_and_discovers_skills(self) -> None:
        manifest_ver = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))["version"]
        doc = ecosystem_doctor.run_full_ecosystem_doctor(ROOT)
        self.assertTrue(doc["ok"])
        self.assertEqual(doc["kit_version"], manifest_ver)
        self.assertNotEqual(doc["kit_version"], "5.0.0")
        self.assertGreaterEqual(doc["skill_count"], 15)
        self.assertIn("minecraftkit", doc["skills_discovered"])
        self.assertIn("mc-bot", doc["skills_discovered"])
        self.assertTrue(doc["skill_locations"])

        # Verify dynamic pyproject.toml precedence and isolated ~/.agents/skills discovery.
        with tempfile.TemporaryDirectory() as td:
            tmp_root = Path(td)
            (tmp_root / "pyproject.toml").write_text(
                '[project]\nname = "minecraftkit"\nversion = "99.8.7"\n',
                encoding="utf-8",
            )
            agents_skills = tmp_root / "agents_skills"
            for skill_name in ("minecraftkit", "mc-bot", "mc-ops"):
                skill_dir = agents_skills / skill_name
                skill_dir.mkdir(parents=True)
                (skill_dir / "SKILL.md").write_text(f"---\nname: {skill_name}\n---\n", encoding="utf-8")

            self.assertEqual(qa_smoke_doctor.detect_kit_version(tmp_root), "99.8.7")
            isolated = ecosystem_doctor.run_full_ecosystem_doctor(
                tmp_root,
                skill_search_dirs=[agents_skills],
            )
            self.assertEqual(isolated["kit_version"], "99.8.7")
            self.assertEqual(isolated["skill_count"], 3)
            self.assertEqual(isolated["skills_discovered"], ["mc-bot", "mc-ops", "minecraftkit"])
            self.assertIn(str(agents_skills.resolve()), isolated["skill_locations"])

    def test_version_capabilities_and_protocol_matrix_support_paper_263(self) -> None:
        caps_res = self._call("mc_version_capabilities", {"version": "26.3"})
        self.assertEqual(caps_res["resolved_id"], "26.3")
        caps = caps_res["release_capabilities"]
        self.assertIsNotNone(caps)
        self.assertEqual(caps["protocol"], 777)
        self.assertEqual(caps["java_major"], 25)
        self.assertFalse(caps["obfuscated"])
        self.assertEqual(caps["resource_pack"], {"major": 97, "minor": 1})
        self.assertEqual(caps["data_pack"]["major"], 121)
        for feat in (
            "native_paper_dialog_api",
            "native_minecraft_mannequin_entity",
            "native_player_input_event",
            "unobfuscated_mojang_26x_runtime",
        ):
            self.assertIn(feat, caps["paper_features"])

        mat = protocol_version_matrix.probe_protocol_matrix(
            server_version="26.3",
            client_versions=["1.21.4", "1.21.11", "26.2", "26.3"],
            has_viaversion=True,
            has_viabackwards=True,
        )
        self.assertTrue(mat["ok"])
        self.assertEqual(mat["recommended_bot_protocol"], 777)
        self.assertEqual(mat["server"]["protocol"], 777)
        self.assertEqual(mat["server"]["rp_format"], 97)
        self.assertEqual(mat["server"]["dp_format"], 121)
        self.assertEqual(mat["server"]["java"], 25)
        by_mc = {row["client_mc"]: row for row in mat["client_matrix"]}
        self.assertEqual(by_mc["26.3"]["protocol"], 777)
        self.assertTrue(by_mc["26.3"]["compatible"])
        self.assertEqual(by_mc["26.3"]["via_required"], "native")
        self.assertTrue(by_mc["1.21.11"]["compatible"])

    def test_pack_auditor_accepts_pack_format_97_and_263_min_max_formats(self) -> None:
        base_item = {
            "assets/omnisamp/items/sky_blade.json": {
                "model": {"type": "minecraft:model", "model": "omnisamp:item/sky_blade"}
            }
        }
        variants = [
            {"pack": {"pack_format": 97, "description": "Paper 26.3 Pack"}},
            {"pack": {"min_format": 97, "max_format": 97, "description": "Paper 26.3 Int Range"}},
            {"pack": {"min_format": [97, 0], "max_format": [97, 1], "description": "Paper 26.3 Pair Range"}},
            {"pack": {"pack_format": 88, "supported_formats": [88, 97], "description": "Multi 26.2-26.3"}},
            {
                "pack": {
                    "pack_format": 88,
                    "supported_formats": {"min_inclusive": 88, "max_inclusive": 97},
                    "description": "Object Range 26.2-26.3",
                }
            },
        ]
        for mcmeta in variants:
            files = {"pack.mcmeta": mcmeta, **base_item}
            res = pack_auditor.audit_resource_pack_bundle(files, target_mc_version="26.3")
            self.assertTrue(res["ok"], f"Failed for {mcmeta}: {res}")
            self.assertEqual(res["grade"], "A", res)
            self.assertEqual(res["expected_pack_format"], 97)
            self.assertEqual(res["finding_count"], 0, res)

    def test_datapack_auditor_accepts_263_range_of_pack_formats(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            dp = Path(td) / "dp_263"
            (dp / "data" / "omnisamp" / "function").mkdir(parents=True)
            (dp / "pack.mcmeta").write_text(
                json.dumps({"pack": {"min_format": [93, 0], "max_format": [121, 0], "description": "26.3 DP"}}),
                encoding="utf-8",
            )
            (dp / "data" / "omnisamp" / "function" / "tick.mcfunction").write_text(
                "execute as @e[type=minecraft:marker,distance=..16] run say ok\n",
                encoding="utf-8",
            )
            res = datapack_auditor.audit_datapack_directory(dp, target_mc_version="26.3")
            self.assertTrue(res["ok"], res)
            self.assertEqual(res["grade"], "A", res)
            self.assertEqual(res["finding_count"], 0, res)

    def test_protocol_777_loopback_handshake_config_and_play_probe(self) -> None:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        observed: dict[str, object] = {}

        def handle() -> None:
            try:
                conn, _ = srv.accept()
                with conn:
                    pid_hs, hs_payload = mc_proto_client.read_packet(conn)
                    assert pid_hs == 0x00
                    proto_ver, _ = mc_proto_client.decode_varint(hs_payload, 0)
                    observed["protocol"] = proto_ver
                    pid_ls, ls_payload = mc_proto_client.read_packet(conn)
                    assert pid_ls == 0x00
                    uname, pos = mc_proto_client.decode_mc_string(ls_payload, 0)
                    u_bytes = ls_payload[pos : pos + 16]
                    conn.sendall(mc_proto_client.frame_packet(0x03, mc_proto_client.encode_varint(16)))
                    conn.sendall(mc_proto_client.frame_packet(
                        0x02,
                        u_bytes + mc_proto_client.encode_mc_string(uname) + mc_proto_client.encode_varint(0),
                        compression_threshold=16,
                    ))
                    pid_ack, _ = mc_proto_client.read_packet(conn, compression_threshold=16)
                    assert pid_ack == 0x03
                    # Configuration: send SelectKnownPacks (0x0F since 26.3, says the packet report), expect 0x07
                    conn.sendall(mc_proto_client.frame_packet(0x0F, mc_proto_client.encode_varint(0), compression_threshold=16))
                    pid_kp, _ = mc_proto_client.read_packet(conn, compression_threshold=16)
                    observed["known_packs_ack_pid"] = pid_kp
                    # Configuration: send FinishConfiguration (0x03), expect 0x03
                    conn.sendall(mc_proto_client.frame_packet(0x03, b"", compression_threshold=16))
                    pid_fin, _ = mc_proto_client.read_packet(conn, compression_threshold=16)
                    assert pid_fin == 0x03
                    # Play 26.3: expect ChatCommand packet ID 0x07
                    pid_cmd, payload_cmd = mc_proto_client.read_packet(conn, compression_threshold=16)
                    cmd_txt, _ = mc_proto_client.decode_mc_string(payload_cmd, 0)
                    observed["cmd_pid"] = pid_cmd
                    observed["cmd_txt"] = cmd_txt
                    # Reply with the SystemChat of 26.3 (0x7C)
                    conn.sendall(mc_proto_client.frame_packet(
                        0x7C,
                        b"\x08" + len(b"Paper 26.3 TPS: 20.0").to_bytes(2, "big") + b"Paper 26.3 TPS: 20.0",
                        compression_threshold=16,
                    ))
            finally:
                srv.close()

        t = threading.Thread(target=handle, daemon=True)
        t.start()
        res = mc_proto_client.run_offline_play_probe(
            "127.0.0.1",
            port,
            username="MCKit263Bot",
            protocol_version=777,
            commands=["/tps"],
            timeout_seconds=3.0,
        )
        t.join(timeout=3.0)
        self.assertTrue(res["ok"], res)
        self.assertEqual(observed["protocol"], 777)
        self.assertEqual(observed["known_packs_ack_pid"], 0x07)
        self.assertEqual(observed["cmd_pid"], 0x07)
        self.assertEqual(observed["cmd_txt"], "tps")
        self.assertTrue(any("20.0" in m for m in res["chat_messages"]))

    def test_server_fingerprint_reads_nested_slp_protocol_777(self) -> None:
        slp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        slp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        slp_sock.bind(("127.0.0.1", 0))
        slp_sock.listen(1)
        port = slp_sock.getsockname()[1]

        def serve_slp() -> None:
            try:
                conn, _ = slp_sock.accept()
                with conn:
                    conn.settimeout(3.0)
                    conn.recv(512)
                    status_json = json.dumps({
                        "version": {"name": "Paper 26.3", "protocol": 777},
                        "players": {"max": 20, "online": 1},
                        "description": {"text": "Paper 26.3 Staging"},
                    }).encode("utf-8")
                    payload = bot_engine._encode_varint(0x00) + bot_engine._encode_varint(len(status_json)) + status_json
                    conn.sendall(bot_engine._encode_varint(len(payload)) + payload)
            except Exception:  # noqa: BLE001
                pass

        t = threading.Thread(target=serve_slp, daemon=True)
        t.start()
        try:
            fp = server_fingerprint.fingerprint_server_stack(host="127.0.0.1", port=port, timeout_seconds=3.0)
            self.assertTrue(fp["ok"], fp)
            self.assertEqual(fp["detected_brand"], "paper")
            self.assertEqual(fp["detected_mc_version"], "26.3")
            self.assertEqual(fp["detected_protocol"], 777)
            self.assertEqual(fp["recommended_bot_config"]["protocol_version"], 777)
        finally:
            t.join(timeout=3.0)
            slp_sock.close()

    def test_worker_mjs_handles_protocol_777_and_version_override(self) -> None:
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node not installed")
        worker_url = (ROOT / "bot" / "worker.mjs").as_uri()
        script = (
            f"import {{ parseCliArgs, checkMineflayerVersionSupport, buildUnsupportedProtocolDiagnostic }} from '{worker_url}';"
            "const cli = parseCliArgs(['--version', '1.21.11', '--fallback-version=1.21.4']);"
            "const chk = checkMineflayerVersionSupport('26.3', ['1.21.11', '26.1']);"
            "const diag = buildUnsupportedProtocolDiagnostic({ host: '127.0.0.1', port: 25565, requestedVersion: '26.3', testedVersions: ['26.1'] });"
            "console.log(JSON.stringify({ cli, chk, diag }));"
        )
        proc = subprocess.run([node_bin, "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
        data = json.loads(proc.stdout)
        self.assertEqual(data["cli"]["versionOverride"], "1.21.11")
        self.assertEqual(data["cli"]["fallbackVersion"], "1.21.4")
        self.assertFalse(data["chk"]["supported"])
        self.assertEqual(data["chk"]["protocol"], 777)
        self.assertEqual(data["diag"]["error_code"], "UNSUPPORTED_PROTOCOL_777_MINEFLAYER")
        self.assertEqual(data["diag"]["detected_protocol"], 777)

    def test_worker_mjs_syntax_and_resource_pack_ack_and_movement_filter(self) -> None:
        worker_path = ROOT / "bot" / "worker.mjs"
        self.assertTrue(worker_path.is_file(), f"Missing {worker_path}")
        node_bin = shutil.which("node")
        if node_bin:
            chk = subprocess.run([node_bin, "--check", str(worker_path)], capture_output=True, text=True)
            self.assertEqual(chk.returncode, 0, f"worker.mjs syntax check failed: {chk.stderr}")

        src = worker_path.read_text(encoding="utf-8")
        for token in (
            'bot._client.on("add_resource_pack", ackPack)',
            'bot._client.on("resource_pack_send", ackPack)',
            'bot._client.write("resource_pack_receive", { uuid, result: 3 })',
            'bot._client.write("resource_pack_receive", { uuid, result: 0 })',
            'ctx.resourcePackStatus = "SUCCESSFULLY_LOADED"',
            "plan.drop_idle_movement !== false",
            'name === "position" || name === "position_look" || name === "look" || name === "flying"',
        ):
            self.assertIn(token, src, f"Expected live staging patch token missing from worker.mjs: {token}")

    def test_bridge_plugin_is_folia_contract_and_bridge_contract_test(self) -> None:
        plugin_java = (
            ROOT / "bridge-plugin" / "src" / "main" / "java" / "com" / "salyvn" / "mckit" / "bridge" / "McKitBridgePlugin.java"
        )
        contract_java = (
            ROOT / "bridge-plugin" / "src" / "test" / "java" / "com" / "salyvn" / "mckit" / "bridge" / "BridgeContractTest.java"
        )
        self.assertTrue(plugin_java.is_file(), f"Missing {plugin_java}")
        self.assertTrue(contract_java.is_file(), f"Missing {contract_java}")

        plugin_src = plugin_java.read_text(encoding="utf-8")
        for snippet in (
            "private boolean isFolia;",
            "private static boolean detectFolia()",
            'Class.forName("io.papermc.paper.threadedregions.RegionizedServer")',
            "this.isFolia = detectFolia();",
            '"\\"is_folia\\":" + isFolia',
        ):
            self.assertIn(snippet, plugin_src, f"Missing Folia contract snippet in McKitBridgePlugin.java: {snippet}")

        javac_bin = shutil.which("javac")
        java_bin = shutil.which("java")
        if not javac_bin or not java_bin:
            self.skipTest("javac/java not installed")

        with tempfile.TemporaryDirectory() as td:
            comp = subprocess.run(
                [javac_bin, "-d", td, str(contract_java)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(comp.returncode, 0, f"BridgeContractTest compile failed: {comp.stderr}")
            run = subprocess.run(
                [java_bin, "-cp", td, "com.salyvn.mckit.bridge.BridgeContractTest"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run.returncode, 0, f"BridgeContractTest execution failed: {run.stdout}\n{run.stderr}")
            self.assertIn("BridgeContractTest: 11/11 PASS", run.stdout)

    def test_pack_auditor_paper_263_format_97_1_and_exotic_production_pack_mcmeta(self) -> None:
        base_item = {
            "assets/exotic/items/returned_staff.json": {
                "model": {"type": "minecraft:model", "model": "exotic:cinematic/returned_staff"}
            }
        }
        passing_manifests = [
            {
                "pack": {
                    "pack_format": [97, 1],
                    "description": "Paper 26.3 resource pack format [97, 1]",
                }
            },
            {
                "pack": {
                    "pack_format": [97, 1],
                    "min_format": 46,
                    "max_format": [99, 0],
                    "description": "Paper 26.3 resource pack [97, 1] with min/max range",
                }
            },
            {
                "pack": {
                    "pack_format": 46,
                    "supported_formats": {"min_inclusive": 46, "max_inclusive": 75},
                    "min_format": 46,
                    "max_format": [99, 0],
                    "description": "Legacy supported_formats plus 26.3 max_format [99, 0]",
                }
            },
        ]
        real_mcmeta_path = Path(REAL_FILES + "/resourcepack/pack.mcmeta")
        if os.access(real_mcmeta_path, os.R_OK):
            passing_manifests.append(json.loads(real_mcmeta_path.read_text(encoding="utf-8")))

        for mcmeta in passing_manifests:
            res = pack_auditor.audit_resource_pack_bundle({"pack.mcmeta": mcmeta, **base_item}, target_mc_version="26.3")
            self.assertTrue(res["ok"], f"Expected Paper 26.3 pass for {mcmeta}: {res}")
            self.assertEqual(res["grade"], "A", res)
            self.assertEqual(res["finding_count"], 0, res)

        outdated = {"pack": {"pack_format": 46, "description": "Legacy 1.21.4 only"}}
        bad = pack_auditor.audit_resource_pack_bundle({"pack.mcmeta": outdated, **base_item}, target_mc_version="26.3")
        self.assertFalse(bad["ok"], bad)
        self.assertTrue(any(f["rule_id"] == "PACK-001" for f in bad["findings"]), bad)

    def test_diagnose_server_log_world_folder_vanilla_migration_and_resource_pack_id(self) -> None:
        sample_log = "\n".join([
            "[00:40:30] [ServerMain/INFO]: [bootstrap] Running Java 25 (OpenJDK 64-Bit Server VM 25.0.5.1+2-1-26.04.1-Ubuntu) on Linux",
            "[00:40:30] [ServerMain/INFO]: [bootstrap] Loading Paper 26.3-270-main@98df9e0 for Minecraft 26.3",
            "[00:40:34] [ServerMain/WARN]: resource-pack-id missing, using default of dc360582-1d40-3db3-bbeb-19a943216481",
            "[00:40:35] [ServerMain/WARN]: [WorldFolderMigration] World storage migration is required during startup.",
            "[00:40:35] [ServerMain/WARN]: [WorldFolderMigration] Continuing in 30 seconds...",
            '[00:41:05] [ServerMain/INFO]: Starting upgrade for world "Exotic"',
            "[00:41:05] [ServerMain/INFO]: File system capabilities: FileSystemCapabilities[atomicMove=true, hardLinks=true]",
            "[00:41:06] [Worker-Main-2/INFO]: [VanillaWorldMigration] Starting Vanilla import for world 'Exotic' (minecraft:overworld)",
            "[00:41:06] [Worker-Main-2/INFO]: [WorldMigrationSupport] Migrating Paper world config from ./Exotic/paper-world.yml to ./Exotic/dimensions/minecraft/overworld/paper-world.yml",
            "[00:41:06] [Worker-Main-2/INFO]: [VanillaWorldMigration] Completed Vanilla import for world 'Exotic' (minecraft:overworld)",
        ])
        res = self._call("mc_diagnose_server_log", {"log_text": sample_log})
        by_cat = {d["category"]: d for d in res["diagnoses"]}

        self.assertIn("paper_263_world_folder_migration", by_cat)
        self.assertEqual(by_cat["paper_263_world_folder_migration"]["severity"], "medium")
        self.assertEqual(by_cat["paper_263_world_folder_migration"]["details"]["world"], "Exotic")
        self.assertTrue(by_cat["paper_263_world_folder_migration"]["details"]["atomic_move"])
        self.assertTrue(by_cat["paper_263_world_folder_migration"]["details"]["hard_links"])
        self.assertEqual(by_cat["paper_263_world_folder_migration"]["details"]["startup_countdown_seconds"], 30)

        self.assertIn("paper_263_vanilla_world_migration", by_cat)
        self.assertEqual(by_cat["paper_263_vanilla_world_migration"]["severity"], "info")
        self.assertEqual(
            by_cat["paper_263_vanilla_world_migration"]["details"]["migrated_paper_world_yml"],
            "./Exotic/dimensions/minecraft/overworld/paper-world.yml",
        )

        self.assertIn("paper_263_resource_pack_id_missing", by_cat)
        self.assertEqual(
            by_cat["paper_263_resource_pack_id_missing"]["details"]["fallback_uuid"],
            "dc360582-1d40-3db3-bbeb-19a943216481",
        )
        self.assertIn(
            "resource-pack-id=dc360582-1d40-3db3-bbeb-19a943216481",
            by_cat["paper_263_resource_pack_id_missing"]["remediation"],
        )

    def test_diagnose_server_log_escalates_failed_world_migration_to_critical(self) -> None:
        failed_log = "\n".join([
            "[00:40:35] [ServerMain/WARN]: [WorldFolderMigration] World storage migration is required during startup.",
            '[00:41:05] [ServerMain/INFO]: Starting upgrade for world "Exotic"',
            "[00:41:05] [ServerMain/INFO]: File system capabilities: FileSystemCapabilities[atomicMove=false, hardLinks=false]",
            "java.nio.file.AtomicMoveNotSupportedException: ./Exotic -> ./Exotic_old",
        ])
        res = self._call("mc_diagnose_server_log", {"log_text": failed_log})
        by_cat = {d["category"]: d for d in res["diagnoses"]}
        self.assertIn("paper_263_world_folder_migration", by_cat)
        self.assertEqual(by_cat["paper_263_world_folder_migration"]["severity"], "critical")
        self.assertFalse(by_cat["paper_263_world_folder_migration"]["details"]["atomic_move"])

    def test_diagnose_server_log_java_25_native_access_warning_and_denial(self) -> None:
        warn_log = "\n".join([
            "WARNING: A restricted method in java.lang.System has been called",
            "WARNING: java.lang.System::load has been called by org.sqlite.SQLiteJDBCLoader in an unnamed module",
            "WARNING: Use --enable-native-access=ALL-UNNAMED to avoid a warning for callers in this module",
            "WARNING: Restricted methods will be blocked in a future release unless native access is enabled",
        ])
        warn_res = self._call("mc_diagnose_server_log", {"log_text": warn_log})
        warn_cat = {d["category"]: d for d in warn_res["diagnoses"]}
        self.assertIn("java_25_restricted_native_access", warn_cat)
        self.assertEqual(warn_cat["java_25_restricted_native_access"]["severity"], "medium")
        self.assertEqual(warn_cat["java_25_restricted_native_access"]["details"]["caller"], "org.sqlite.SQLiteJDBCLoader")
        self.assertIn("--enable-native-access=ALL-UNNAMED", warn_cat["java_25_restricted_native_access"]["remediation"])

        deny_log = "java.lang.IllegalCallerException: Illegal native access from unnamed module"
        deny_res = self._call("mc_diagnose_server_log", {"log_text": deny_log})
        deny_cat = {d["category"]: d for d in deny_res["diagnoses"]}
        self.assertIn("java_25_restricted_native_access", deny_cat)
        self.assertEqual(deny_cat["java_25_restricted_native_access"]["severity"], "critical")

    def test_diagnose_server_log_cinematic_flight_kick_and_slselectclass_validation(self) -> None:
        kick_and_val_log = "\n".join([
            "[00:41:26] [Server thread/WARN]: [SLSelectClass] [SLSelectClass] Progression graph is disabled because validation failed",
            "[00:41:26] [Server thread/WARN]: [SLSelectClass] [SLSelectClass] error classes.ranger.archetypes [ranger.warden]: Referenced archetype does not exist",
            "[00:50:16] [Server thread/INFO]: [SLSelectClass] PacketEvents 2.14.0 camera and packet input bridge registered.",
            "[00:51:04] [Server thread/WARN]: ExoticHero was kicked for floating too long!",
            "[00:51:04] [Server thread/INFO]: ExoticHero lost connection: Flying is not enabled on this server",
        ])
        res = self._call("mc_diagnose_server_log", {"log_text": kick_and_val_log})
        by_cat = {d["category"]: d for d in res["diagnoses"]}

        self.assertIn("paper_263_cinematic_flight_kick", by_cat)
        self.assertEqual(by_cat["paper_263_cinematic_flight_kick"]["severity"], "high")
        self.assertEqual(by_cat["paper_263_cinematic_flight_kick"]["details"]["player"], "ExoticHero")
        self.assertTrue(by_cat["paper_263_cinematic_flight_kick"]["details"]["cinematic_context_detected"])
        self.assertIn("allow-flight=true", by_cat["paper_263_cinematic_flight_kick"]["remediation"])

        self.assertIn("plugin_config_validation_warning", by_cat)
        self.assertEqual(by_cat["plugin_config_validation_warning"]["severity"], "medium")
        self.assertIn("SLSelectClass", by_cat["plugin_config_validation_warning"]["details"]["plugins"])
        self.assertEqual(by_cat["plugin_config_validation_warning"]["details"]["warning_count"], 2)

    def test_audit_server_properties_paper_263_rp_id_messages_native_access_and_allow_flight(self) -> None:
        props_bad = "\n".join([
            "online-mode=true",
            "allow-flight=false",
            "network-compression-threshold=256",
            "view-distance=8",
            "simulation-distance=6",
            "sync-chunk-writes=false",
            "enable-rcon=false",
            "pause-when-empty-seconds=-1",
            "resource-pack=https\\://cdn.example.com/exotic-pack.zip",
            "resource-pack-sha1=4d224c763673db4b711d61422ca839150bdaa550",
            "resource-pack-id=",
        ])
        paper_263_global = "\n".join([
            "_version: 31",
            "messages:",
            "  kick:",
            "    flying-player: <lang:multiplayer.disconnect.flying>",
            "item-validation:",
            "  book-size:",
            "    page-max: 2560",
        ])
        res = self._call(
            "mc_audit_server_properties",
            {
                "server_properties": props_bad,
                "paper_global_yaml": paper_263_global,
                "jvm_args": "-Xms4G -Xmx4G -XX:+UseG1GC",
                "java_version": 25,
                "uses_camera_cinematics": True,
            },
        )
        self.assertEqual(res["status"], "warn")
        by_rule = {f["rule_id"]: f for f in res["findings"]}
        self.assertIn("PROP-006", by_rule)
        self.assertIn("PROP-008", by_rule)
        self.assertIn("PROP-009", by_rule)
        self.assertEqual(by_rule["PROP-009"]["severity"], "low")
        self.assertIn("allow-flight=true", by_rule["PROP-009"]["remediation"])
        self.assertNotIn("PROP-007", by_rule, res["findings"])

        deny_res = self._call(
            "mc_audit_server_properties",
            {
                "server_properties": "online-mode=true\nrequire-resource-pack=true\nresource-pack=\n",
                "jvm_args": "-Xms4G -Xmx4G --illegal-native-access=deny",
                "java_version": 25,
            },
        )
        self.assertEqual(deny_res["status"], "fail")
        deny_by_rule = {f["rule_id"]: f for f in deny_res["findings"]}
        self.assertIn("PROP-006", deny_by_rule)
        self.assertEqual(deny_by_rule["PROP-008"]["severity"], "high")

        props_good = props_bad.replace("allow-flight=false", "allow-flight=true").replace(
            "resource-pack-id=",
            "resource-pack-id=dc360582-1d40-3db3-bbeb-19a943216481",
        )
        clean = self._call(
            "mc_audit_server_properties",
            {
                "server_properties": props_good,
                "paper_global_yaml": paper_263_global,
                "jvm_args": "-Xms4G -Xmx4G --enable-native-access=ALL-UNNAMED -XX:+UseZGC",
                "java_version": 25,
                "uses_camera_cinematics": True,
            },
        )
        self.assertEqual(clean["status"], "pass", clean["findings"])
        self.assertEqual(clean["finding_count"], 0)

        legacy_v30 = self._call(
            "mc_audit_server_properties",
            {
                "server_properties": "\n".join([
                    "online-mode=true",
                    "network-compression-threshold=256",
                    "view-distance=10",
                    "simulation-distance=8",
                    "sync-chunk-writes=false",
                    "enable-rcon=false",
                    "pause-when-empty-seconds=-1",
                ]),
                "paper_global_yaml": "_version: 30\nitem-validation:\n  book-size:\n    page-max: 2560\n",
                "jvm_args": "-Xms8G -Xmx8G -XX:+UseZGC",
            },
        )
        self.assertEqual(legacy_v30["status"], "pass", legacy_v30["findings"])
        self.assertEqual(legacy_v30["finding_count"], 0)

    def test_diagnose_crash_report_paper_263_migration_native_access_and_nms(self) -> None:
        mig_crash = "\n".join([
            "---- Minecraft Crash Report ----",
            "Time: 2026-12-04 00:41:05 UTC",
            "Description: Exception in server tick loop",
            "java.nio.file.AtomicMoveNotSupportedException: ./Exotic -> ./Exotic_backup",
            "    at io.papermc.paper.world.migration.WorldFolderMigration.migrate(WorldFolderMigration.java:142)",
            'Applying file structure changes for world "Exotic"',
            "FileSystemCapabilities[atomicMove=false, hardLinks=true]",
            "-- System Details --",
            "    Minecraft Version: 26.3",
            "    Java Version: 25.0.5.1, Ubuntu",
            "    Paper: 26.3-270-main@98df9e0",
        ])
        mig_res = self._call("mc_diagnose_crash_report", {"crash_report": mig_crash, "sarif": True})
        self.assertEqual(mig_res["status"], "fail")
        self.assertEqual(mig_res["root_cause_category"], "WORLD_MIGRATION_FAILURE")
        self.assertEqual(mig_res["findings"][0]["rule_id"], "CRASH009")
        self.assertEqual(mig_res["offending_component"]["name"], "Exotic")
        self.assertIn("sarif_report", mig_res)

        native_crash = "\n".join([
            "---- Minecraft Crash Report ----",
            "Description: Enabling plugin SLSelectClass",
            "java.lang.IllegalCallerException: Illegal native access from unnamed module",
            "    at java.base/java.lang.Module.ensureNativeAccess(Module.java:301)",
            "    at org.sqlite.SQLiteJDBCLoader.loadNativeLibrary(SQLiteJDBCLoader.java:280)",
            "-- System Details --",
            "    Minecraft Version: 26.3",
            "    Java Version: 25.0.5.1, Ubuntu",
        ])
        nat_res = self._call("mc_diagnose_crash_report", {"crash_report": native_crash})
        self.assertEqual(nat_res["status"], "fail")
        self.assertEqual(nat_res["root_cause_category"], "JAVA_25_RESTRICTED_NATIVE_ACCESS")
        self.assertEqual(nat_res["findings"][0]["rule_id"], "CRASH010")
        self.assertIn("--enable-native-access=ALL-UNNAMED", nat_res["remediation_steps"][0])

        nms_crash = "\n".join([
            "---- Minecraft Crash Report ----",
            "Description: Exception in server tick loop",
            "java.lang.NoClassDefFoundError: org/bukkit/craftbukkit/v1_21_R3/entity/CraftPlayer",
            "    at com.legacy.cinematic.CameraHook.lock(CameraHook.java:54)",
            "    at org.bukkit.craftbukkit.v1_21_R3.CraftServer.dispatchCommand(CraftServer.java:612)",
            "-- System Details --",
            "    Minecraft Version: 26.3",
            "    Paper: 26.3-270-main@98df9e0",
        ])
        nms_res = self._call("mc_diagnose_crash_report", {"crash_report": nms_crash})
        self.assertEqual(nms_res["status"], "fail")
        self.assertEqual(nms_res["root_cause_category"], "PAPER_26X_UNOBFUSCATED_NMS_MISMATCH")
        self.assertEqual(nms_res["findings"][0]["rule_id"], "CRASH011")
        self.assertEqual(nms_res["offending_component"]["name"], "legacy")

    def test_real_staging_logs_and_configs_replay(self) -> None:
        latest_log = Path(REAL_FILES + "/stage_server/logs/latest.log")
        first_boot_gz = Path(REAL_FILES + "/stage_server/logs/2026-12-04-1.log.gz")
        paper_global = Path(REAL_FILES + "/stage_server/config/paper-global.yml")
        stage_props = Path(REAL_FILES + "/stage_server/server.properties")
        remote_backup_props = Path(REAL_FILES + "/stage_server/remote_backup/server.properties")

        if os.access(latest_log, os.R_OK):
            latest_text = latest_log.read_text(encoding="utf-8")
            clean_diag = self._call("mc_diagnose_server_log", {"log_text": latest_text})
            clean_cats = {d["category"] for d in clean_diag["diagnoses"]}
            if (
                "io.papermc.paper.datacomponent.DataComponentTypes" in latest_text
                or "Unknown metadata part name: palette" in latest_text
            ):
                self.assertIn("paper_263_datacomponent_field_removed", clean_cats, clean_diag)
            else:
                # That server is in use, so its log may show stalls and warnings of its plugins, but no other fault.
                self.assertTrue(clean_cats <= {"unclassified_log", "tick_stall_or_blocking_io", "watchdog_stall", "mythic_config_error"}, clean_diag)

            # Verify real latest.log context (SLSelectClass + PacketEvents) elevates flight kick diagnosis context.
            combined = latest_text + "\n[01:23:14] [Server thread/WARN]: StressBot01 was kicked for floating too long!\n"
            kick_diag = self._call("mc_diagnose_server_log", {"log_text": combined})
            kick_by_cat = {d["category"]: d for d in kick_diag["diagnoses"]}
            self.assertIn("paper_263_cinematic_flight_kick", kick_by_cat)
            self.assertTrue(kick_by_cat["paper_263_cinematic_flight_kick"]["details"]["cinematic_context_detected"])
            self.assertEqual(kick_by_cat["paper_263_cinematic_flight_kick"]["details"]["player"], "StressBot01")

        if os.access(first_boot_gz, os.R_OK):
            first_boot_text = gzip.open(first_boot_gz, "rt", encoding="utf-8").read()
            res = self._call("mc_diagnose_server_log", {"log_text": first_boot_text})
            by_cat = {d["category"]: d for d in res["diagnoses"]}
            self.assertIn("paper_263_world_folder_migration", by_cat)
            self.assertEqual(by_cat["paper_263_world_folder_migration"]["severity"], "medium")
            self.assertIn("paper_263_vanilla_world_migration", by_cat)
            self.assertEqual(by_cat["paper_263_vanilla_world_migration"]["severity"], "info")
            self.assertIn("paper_263_resource_pack_id_missing", by_cat)
            self.assertIn("plugin_config_validation_warning", by_cat)
            self.assertIn("SLSelectClass", by_cat["plugin_config_validation_warning"]["details"]["plugins"])

        if os.access(paper_global, os.R_OK) and os.access(stage_props, os.R_OK):
            res = self._call(
                "mc_audit_server_properties",
                {
                    "server_properties": stage_props.read_text(encoding="utf-8"),
                    "paper_global_yaml": paper_global.read_text(encoding="utf-8"),
                    "jvm_args": "-Xms2G -Xmx4G -XX:+UseG1GC",
                    "java_version": 25,
                    "uses_camera_cinematics": True,
                },
            )
            rules = {f["rule_id"] for f in res["findings"]}
            self.assertNotIn("PROP-007", rules, res["findings"])
            self.assertIn("PROP-008", rules, res["findings"])
            self.assertNotIn("PROP-009", rules, res["findings"])

        if os.access(remote_backup_props, os.R_OK):
            rb_res = self._call(
                "mc_audit_server_properties",
                {
                    "server_properties": remote_backup_props.read_text(encoding="utf-8"),
                    "uses_camera_cinematics": True,
                },
            )
            rb_by_rule = {f["rule_id"]: f for f in rb_res["findings"]}
            self.assertIn("PROP-009", rb_by_rule, rb_res["findings"])
            self.assertEqual(rb_by_rule["PROP-009"]["severity"], "low")

    def test_diagnose_server_log_paper_263_nexo_datacomponent_map_color_and_palette(self) -> None:
        real_excerpt = Path(REAL_FILES + "/qa_artifacts/nexo_1_28_paper_26_3_log_excerpt.txt")
        if os.access(real_excerpt, os.R_OK):
            log_text = real_excerpt.read_text(encoding="utf-8")
        else:
            log_text = "\n".join([
                '[01:57:01] [Server thread/INFO]: Nexo | ERROR BUILDING ITEM "next_page_icon" from file plugins/Nexo/items/nexo_defaults/gui_icons.yml',
                "[01:57:01] [Server thread/INFO]: Nexo | Class io.papermc.paper.datacomponent.DataComponentTypes does not have member field 'io.papermc.paper.datacomponent.DataComponentType$Valued MAP_COLOR'",
                "[01:57:01] [Server thread/WARN]: [Nexo] Task #14 for Nexo v1.28 generated an exception",
                "java.lang.NoSuchFieldError: Class io.papermc.paper.datacomponent.DataComponentTypes does not have member field 'io.papermc.paper.datacomponent.DataComponentType$Valued MAP_COLOR'",
                "\tat nexo-1.28.jar//com.nexomc.nexo.items.ItemBuilder.<init>(ItemBuilder.kt:174) ~[?:?]",
                "[01:57:08] [ForkJoinPool.commonPool-worker-4/ERROR]: [Nexo] [STDERR] Warning: Unknown metadata part name: palette. Skipping...",
            ])

        res = self._call("mc_diagnose_server_log", {"log_text": log_text})
        by_cat = {d["category"]: d for d in res["diagnoses"]}
        self.assertIn("paper_263_datacomponent_field_removed", by_cat, res)

        diag = by_cat["paper_263_datacomponent_field_removed"]
        self.assertEqual(diag["severity"], "critical")
        self.assertEqual(diag["details"]["missing_field"], "MAP_COLOR")
        self.assertTrue(diag["details"]["nexo_detected"])
        self.assertEqual(diag["details"]["nexo_version"], "1.28")
        self.assertTrue(diag["details"]["nexo_item_builder_init"])
        self.assertIn("next_page_icon", diag["details"]["affected_items"])
        self.assertTrue(diag["details"]["vanilla_pack_palette_warning_detected"])
        if os.access(real_excerpt, os.R_OK):
            self.assertEqual(diag["details"]["vanilla_pack_palette_warning_count"], 30)
        else:
            self.assertGreaterEqual(diag["details"]["vanilla_pack_palette_warning_count"], 1)
        self.assertIn(
            "com.nexomc.nexo.items.ItemBuilder.<init>(ItemBuilder.kt:174)",
            diag["suspect_plugin_frames"],
        )
        self.assertIn("Nexo <= 1.28", diag["remediation"])
        self.assertIn("Nexo 1.29+", diag["remediation"])
        self.assertIn("v26_R3", diag["remediation"])
        self.assertIn("DataComponentTypes.ITEM_MODEL", diag["remediation"])

        # Palette-only warning during MC 26.3 vanilla pack extraction still triggers high-severity finding.
        palette_only = "\n".join([
            "[01:57:02] [ForkJoinPool.commonPool-worker-4/INFO]: Nexo | Extracting latest vanilla-resourcepack...",
            "[01:57:08] [ForkJoinPool.commonPool-worker-4/ERROR]: [Nexo] [STDERR] Warning: Unknown metadata part name: palette. Skipping...",
        ])
        pal_res = self._call("mc_diagnose_server_log", {"log_text": palette_only})
        pal_by_cat = {d["category"]: d for d in pal_res["diagnoses"]}
        self.assertIn("paper_263_datacomponent_field_removed", pal_by_cat)
        self.assertEqual(pal_by_cat["paper_263_datacomponent_field_removed"]["severity"], "high")
        self.assertTrue(pal_by_cat["paper_263_datacomponent_field_removed"]["details"]["vanilla_pack_palette_warning_detected"])
        self.assertEqual(pal_by_cat["paper_263_datacomponent_field_removed"]["details"]["vanilla_pack_palette_warning_count"], 1)

    def test_diagnose_crash_report_paper_263_datacomponent_abi_mismatch(self) -> None:
        nexo_crash = "\n".join([
            "---- Minecraft Crash Report ----",
            "Time: 2026-12-04 01:57:01 UTC",
            "Description: Exception in server tick loop",
            "java.lang.NoSuchFieldError: Class io.papermc.paper.datacomponent.DataComponentTypes does not have member field 'io.papermc.paper.datacomponent.DataComponentType$Valued MAP_COLOR'",
            "    at nexo-1.28.jar//com.nexomc.nexo.items.ItemBuilder.<init>(ItemBuilder.kt:174)",
            "    at nexo-1.28.jar//com.nexomc.nexo.configs.ConfigsManager.parseItemConfig(ConfigsManager.kt:284)",
            "-- System Details --",
            "    Minecraft Version: 26.3",
            "    Java Version: 25.0.5.1, Ubuntu",
            "    Paper: 26.3-270-main@98df9e0",
        ])
        res = self._call("mc_diagnose_crash_report", {"crash_report": nexo_crash, "sarif": True})
        self.assertEqual(res["status"], "fail")
        self.assertEqual(res["root_cause_category"], "PAPER_263_DATACOMPONENT_ABI_MISMATCH")
        self.assertEqual(res["findings"][0]["rule_id"], "CRASH012")
        self.assertEqual(res["findings"][0]["severity"], "critical")
        self.assertEqual(res["findings"][0]["details"]["missing_field"], "MAP_COLOR")
        self.assertTrue(res["findings"][0]["details"]["nexo_detected"])
        self.assertEqual(res["findings"][0]["details"]["nexo_version"], "1.28")
        self.assertEqual(res["offending_component"]["name"], "Nexo")
        self.assertEqual(res["offending_component"]["class_name"], "com.nexomc.nexo.items.ItemBuilder")
        self.assertEqual(res["offending_component"]["method_name"], "<init>")
        self.assertIn("Nexo <= 1.28", res["remediation_steps"][0])
        self.assertIn("v26_R3", res["remediation_steps"][0])
        self.assertIn("DataComponentTypes.ITEM_MODEL", res["remediation_steps"][1])
        self.assertEqual(res["sarif_report"]["runs"][0]["tool"]["driver"]["semanticVersion"], "15.0.1")

        generic_dc_crash = "\n".join([
            "---- Minecraft Crash Report ----",
            "Description: Exception while creating custom item",
            "java.lang.NoSuchFieldError: Class io.papermc.paper.datacomponent.DataComponentTypes does not have member field 'io.papermc.paper.datacomponent.DataComponentType$Valued LEGACY_FLAG'",
            "    at com.acme.customitems.ItemFactory.build(ItemFactory.java:88)",
            "-- System Details --",
            "    Minecraft Version: 26.3",
            "    Paper: 26.3-270-main@98df9e0",
        ])
        gen_res = self._call("mc_diagnose_crash_report", {"crash_report": generic_dc_crash})
        self.assertEqual(gen_res["status"], "fail")
        self.assertEqual(gen_res["root_cause_category"], "PAPER_263_DATACOMPONENT_ABI_MISMATCH")
        self.assertEqual(gen_res["findings"][0]["rule_id"], "CRASH012")
        self.assertEqual(gen_res["findings"][0]["details"]["missing_field"], "LEGACY_FLAG")
        self.assertFalse(gen_res["findings"][0]["details"]["nexo_detected"])
        self.assertEqual(gen_res["offending_component"]["name"], "acme")


if __name__ == "__main__":
    unittest.main()
