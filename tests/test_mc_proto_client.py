from __future__ import annotations

import socket
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import mc_proto_client  # noqa: E402


class McProtoClientTests(unittest.TestCase):
    def test_varint_and_compressed_packet_roundtrip(self) -> None:
        for val in (0, 1, 127, 128, 255, 769, 25565, 2097151, -1):
            enc = mc_proto_client.encode_varint(val)
            dec, end = mc_proto_client.decode_varint(enc, 0)
            self.assertEqual(dec, val)
            self.assertEqual(end, len(enc))

        u = mc_proto_client.offline_player_uuid("MCKitProtoBot")
        self.assertEqual(u.version, 3)

    def test_loopback_offline_login_with_zlib_compression_reaches_configuration(self) -> None:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        saw_ack = []

        def handle() -> None:
            try:
                conn, _ = srv.accept()
                with conn:
                    # 1. Read Handshake (0x00)
                    pid1, _ = mc_proto_client.read_packet(conn)
                    assert pid1 == 0x00
                    # 2. Read LoginStart (0x00)
                    pid2, p2 = mc_proto_client.read_packet(conn)
                    assert pid2 == 0x00
                    uname, pos = mc_proto_client.decode_mc_string(p2, 0)
                    u_bytes = p2[pos : pos + 16]
                    # 3. Send Set Compression (0x03) with threshold=16
                    conn.sendall(mc_proto_client.frame_packet(0x03, mc_proto_client.encode_varint(16)))
                    # 4. Send compressed Login Success (0x02): UUID + username + 0 properties
                    success_payload = u_bytes + mc_proto_client.encode_mc_string(uname) + mc_proto_client.encode_varint(0)
                    conn.sendall(mc_proto_client.frame_packet(0x02, success_payload, compression_threshold=16))
                    # 5. Expect compressed Login Acknowledged (0x03)
                    pid_ack, _ = mc_proto_client.read_packet(conn, compression_threshold=16)
                    saw_ack.append(pid_ack)
            finally:
                srv.close()

        t = threading.Thread(target=handle, daemon=True)
        t.start()
        res = mc_proto_client.probe_offline_login_handshake(
            "127.0.0.1",
            port,
            username="MCKitProtoBot",
            protocol_version=769,
            timeout_seconds=3.0,
        )
        t.join(timeout=3.0)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["phase_reached"], "configuration")
        self.assertEqual(res["compression_threshold"], 16)
        self.assertEqual(saw_ack, [0x03])

    def test_compression_of_26_4_counts_after_the_answer(self) -> None:
        """Both probes: the announced limit is used only after login_acknowledged, which itself still goes out in the old form."""
        def evening(srv: socket.socket, seen: list) -> None:
            with srv, srv.accept()[0] as conn:
                conn.settimeout(3)
                mc_proto_client.read_packet(conn)
                mc_proto_client.read_packet(conn)
                conn.sendall(mc_proto_client.frame_packet(0x03, mc_proto_client.encode_varint(16)))
                conn.sendall(mc_proto_client.frame_packet(0x02, bytes(16) + mc_proto_client.encode_mc_string("Bob") + b"\0" + bytes(16) + b"\x02"))
                seen.append(mc_proto_client.read_packet(conn))
                if len(seen) == 2:                                  # the first caller only looks at the login
                    conn.sendall(mc_proto_client.frame_packet(0x0F, b"\0", compression_threshold=16))
                    seen.append(mc_proto_client.read_packet(conn, compression_threshold=16))
                    conn.sendall(mc_proto_client.frame_packet(0x03, b"", compression_threshold=16))
                    seen.append(mc_proto_client.read_packet(conn, compression_threshold=16))
                    seen.append(mc_proto_client.read_packet(conn, compression_threshold=16))
                    conn.sendall(mc_proto_client.frame_packet(0x7D, b"\x08\x00\x05hello\x00", compression_threshold=16))

        seen: list = []
        for probe, more in ((mc_proto_client.probe_offline_login_handshake, {}), (mc_proto_client.run_offline_play_probe, {"commands": ["/list"]})):
            srv = socket.create_server(("127.0.0.1", 0))
            thread = threading.Thread(target=evening, args=(srv, seen), daemon=True)
            port = srv.getsockname()[1]
            thread.start()
            res = probe("127.0.0.1", port, username="Bob", protocol_version=779, timeout_seconds=3.0, **more)
            thread.join(timeout=3.0)
            self.assertTrue(res["ok"], res)
            self.assertEqual(res["compression_threshold"], 16)
        self.assertEqual(seen, [(0x03, b""), (0x03, b""), (0x07, b"\0"), (0x03, b""), (0x07, b"\x04list")])
        self.assertEqual(res["chat_messages"], ["hello"])

    def test_a_server_of_another_version_is_asked_again(self) -> None:
        """Vanilla names its version in a component, Paper in its own sentence. The second try speaks that one."""
        self.assertEqual(mc_proto_client.protocol_asked_for("Incompatible client! Please use 26.4.1"), 779)
        self.assertEqual(mc_proto_client.protocol_asked_for('{"translate":"multiplayer.disconnect.incompatible","with":["26.3"]}'), 777)
        self.assertIsNone(mc_proto_client.protocol_asked_for("You are banned since 26.3"))
        self.assertIsNone(mc_proto_client.protocol_asked_for("Outdated server! I'm still on 1.8.9"))
        spoken = []

        def refuse(srv: socket.socket) -> None:
            with srv:
                for _ in range(2):
                    with srv.accept()[0] as conn:
                        spoken.append(mc_proto_client.decode_varint(mc_proto_client.read_packet(conn)[1])[0])
                        mc_proto_client.read_packet(conn)
                        conn.sendall(mc_proto_client.frame_packet(0, mc_proto_client.encode_mc_string("Incompatible client! Please use 26.3")))
        for probe in (mc_proto_client.probe_offline_login_handshake, mc_proto_client.run_offline_play_probe):
            srv = socket.create_server(("127.0.0.1", 0))
            port = srv.getsockname()[1]
            thread = threading.Thread(target=refuse, args=(srv,), daemon=True)
            thread.start()
            res = probe("127.0.0.1", port, username="Bob", timeout_seconds=3.0)
            thread.join(timeout=3.0)
            self.assertFalse(res["ok"], "refused twice is refused")
        self.assertEqual(spoken, [774, 777, 774, 777])

    def test_the_numbers_are_those_of_the_reports(self) -> None:
        for version in mc_proto_client.versions():
            lists = mc_proto_client.packets(version)
            play, protocol = lists["play"], lists["protocol"]
            into = {name: number for number, name in play["in"].items()}
            self.assertEqual(mc_proto_client.play_packet_ids(protocol), (play["out"]["chat_command"], play["out"]["keep_alive"], into["keep_alive"], into["system_chat"]), version)
            self.assertEqual(lists["configuration"]["in"][mc_proto_client.known_packs_id(protocol)], "select_known_packs", version)
            self.assertEqual("options_applied" in lists["login"]["out"], protocol >= mc_proto_client.OPTIONS_LOGIN, version)

    def test_mcp_export_stage_yaml_redacts_secrets(self) -> None:
        import json
        from mcp_server import MinecraftKitMcpServer

        srv = MinecraftKitMcpServer(root=ROOT)
        raw = srv.handle_message(json.dumps({
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {
                "name": "mc_bot_export_stage_yaml",
                "arguments": {
                    "name": "AuthMe Shop QA",
                    "host": "play.salyvn.net",
                    "stages": [
                        {"name": "Login", "action": "command", "command": "/login TopSecret99"},
                        {"name": "Open shop", "action": "command", "command": "/shop"},
                    ],
                },
            },
        }))
        assert raw is not None
        body = json.loads(json.loads(raw)["result"]["content"][0]["text"])
        self.assertNotIn("TopSecret99", body["yaml"])
        self.assertIn("[REDACTED_PASSWORD]", body["yaml"])
        self.assertIn("screen_lock_free: true", body["yaml"])

    def test_loopback_full_play_phase_command_dispatch_and_redaction(self) -> None:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        received_cmds: list[str] = []

        def handle() -> None:
            try:
                conn, _ = srv.accept()
                with conn:
                    # Handshake + LoginStart
                    mc_proto_client.read_packet(conn)
                    _, p2 = mc_proto_client.read_packet(conn)
                    uname, pos = mc_proto_client.decode_mc_string(p2, 0)
                    u_bytes = p2[pos : pos + 16]
                    # SetCompression (threshold=16) + LoginSuccess
                    conn.sendall(mc_proto_client.frame_packet(0x03, mc_proto_client.encode_varint(16)))
                    conn.sendall(mc_proto_client.frame_packet(
                        0x02,
                        u_bytes + mc_proto_client.encode_mc_string(uname) + mc_proto_client.encode_varint(0),
                        compression_threshold=16,
                    ))
                    # Read LoginAcknowledged (0x03)
                    pid_ack, _ = mc_proto_client.read_packet(conn, compression_threshold=16)
                    assert pid_ack == 0x03
                    # Configuration: send KeepAlive (0x04), expect 0x04
                    conn.sendall(mc_proto_client.frame_packet(0x04, b"\x00\x00\x00\x00\x00\x00\x00\x2a", compression_threshold=16))
                    pid_ka, _ = mc_proto_client.read_packet(conn, compression_threshold=16)
                    assert pid_ka == 0x04
                    # Configuration: send FinishConfiguration (0x03), expect Acknowledge (0x03)
                    conn.sendall(mc_proto_client.frame_packet(0x03, b"", compression_threshold=16))
                    pid_fin, _ = mc_proto_client.read_packet(conn, compression_threshold=16)
                    assert pid_fin == 0x03
                    # Play: read 2 ChatCommand packets with the id of 1.21.11
                    for _ in range(2):
                        pid_c, payload_c = mc_proto_client.read_packet(conn, compression_threshold=16)
                        assert pid_c == 0x06
                        cmd_txt, _ = mc_proto_client.decode_mc_string(payload_c, 0)
                        received_cmds.append(cmd_txt)
                    # Send a SystemChat reply: a component in network NBT, here {text:"[AuthMe] ", extra:["Welcome MCKitPlayBot!"]}
                    conn.sendall(mc_proto_client.frame_packet(
                        0x77,
                        b"\x0a\x08\x00\x04text\x00\x09[AuthMe] \x09\x00\x05extra\x08\x00\x00\x00\x01\x00\x15Welcome MCKitPlayBot!\x00\x00",
                        compression_threshold=16,
                    ))
            finally:
                srv.close()

        t = threading.Thread(target=handle, daemon=True)
        t.start()
        res = mc_proto_client.run_offline_play_probe(
            "127.0.0.1",
            port,
            username="MCKitPlayBot",
            protocol_version=774,
            commands=["/login SecretPass42", "/tps"],
            timeout_seconds=3.0,
        )
        t.join(timeout=3.0)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["phase_reached"], "play")
        self.assertEqual(received_cmds, ["login SecretPass42", "tps"])
        self.assertEqual(res["commands_sent"], ["/login [REDACTED_PASSWORD]", "/tps"])
        self.assertTrue(any("Welcome MCKitPlayBot" in m for m in res["chat_messages"]))


    def test_packet_ids_follow_the_version(self) -> None:
        self.assertEqual([mc_proto_client.play_packet_ids(p)[0] for p in (767, 769, 770, 772, 773, 774, 775, 900)], [4, 5, 5, 6, 6, 6, 7, 7])
        self.assertEqual(mc_proto_client.nbt_strings(b"\x08\x00\x02hi"), ["hi"])
        self.assertEqual(mc_proto_client.nbt_strings(b"\x0a\x08"), [])

    def test_component_reads_like_the_sentence(self) -> None:
        def text(key: bytes, value: bytes) -> bytes:
            return b"\x08" + len(key).to_bytes(2, "big") + key + len(value).to_bytes(2, "big") + value
        hover = b"\x0a\x00\x0bhover_event" + text(b"text", b"hidden") + b"\0"
        extra = b"\x09\x00\x05extra\x08" + (1).to_bytes(4, "big") + b"\x00\x03won"
        self.assertEqual(mc_proto_client.nbt_strings(b"\x0a" + extra + hover + text(b"text", b"Prize") + b"\0"), ["Prize", "won"])
        self.assertEqual(mc_proto_client.nbt_strings(b"\x0a" + text(b"text", b"Prize") + b"\x08"), ["Prize"])

    def test_packets_arrive_in_pieces(self) -> None:
        for limit in (-1, 16):
            reader, got = mc_proto_client.PacketReader(), []
            reader.compression = limit
            stream = b"".join(mc_proto_client.frame_packet(k, bytes([k]) * k * 100, compression_threshold=limit) for k in (0, 1, 3))
            for k in range(0, len(stream), 7):
                reader.feed(stream[k:k + 7])
                while packet := reader.next(): got.append(packet)
            self.assertEqual(got, [(k, bytes([k]) * k * 100) for k in (0, 1, 3)])
        reader.feed(b"\xff" * 5)
        with self.assertRaises(ValueError): reader.next()


if __name__ == "__main__":
    unittest.main()
