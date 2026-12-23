from __future__ import annotations

import contextlib
import io
import socket
import struct
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import mc_proto_client as proto  # noqa: E402
import test_player as tp  # noqa: E402

GAME = {name: number for number, name in tp.PACKETS["play"]["in"].items()}
SETUP = {name: number for number, name in tp.PACKETS["configuration"]["in"].items()}
OUT = {name: {number: word for word, number in tp.PACKETS[name]["out"].items()} for name in tp.PACKETS}


def component(text: str) -> bytes:
    raw = text.encode()
    return b"\x08" + struct.pack(">H", len(raw)) + raw


def place(ticket: int, x: float, y: float, z: float, relative: int = 0) -> bytes:
    return proto.encode_varint(ticket) + struct.pack(">ddddddffi", x, y, z, 0, 0, 0, 90, 0, relative)


class SmallServer(threading.Thread):
    """Plays one join, one teleport, one death and one respawn, and notes what the player answers."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.door = socket.create_server(("127.0.0.1", 0))
        self.port, self.got, self.error = self.door.getsockname()[1], [], None

    def run(self) -> None:
        try:
            with self.door, self.door.accept()[0] as self.conn:
                self.conn.settimeout(5)
                self.play()
        except Exception as error:  # noqa: BLE001 - shown by the test
            self.error = error

    def send(self, packet: int, data: bytes = b"") -> None:
        self.conn.sendall(proto.frame_packet(packet, data, compression_threshold=self.limit))

    def until(self, phase: str, word: str) -> bytes:
        while True:
            packet, data = proto.read_packet(self.conn, compression_threshold=self.limit)
            name = OUT[phase].get(packet, hex(packet))
            if name != "client_tick_end": self.got.append((name, data))
            if name == word: return data

    def play(self) -> None:
        self.limit = -1
        assert proto.read_packet(self.conn)[0] == 0                # handshake
        self.until("login", "hello")
        self.send(0x03, proto.encode_varint(32))
        self.limit = 32
        self.send(0x02, bytes(16))
        self.until("login", "login_acknowledged")
        self.send(SETUP["resource_pack_push"], bytes(range(16)) + proto.encode_mc_string("http://x/pack.zip"))
        for _ in range(3): self.until("configuration", "resource_pack")
        self.send(SETUP["finish_configuration"])
        self.until("configuration", "finish_configuration")
        self.send(GAME["login"], struct.pack(">i", 42) + bytes(20))
        self.send(GAME["player_position"], place(5, 1, 64, 2))
        self.until("play", "player_loaded")
        # a keep alive in two halves: the first one alone must not disturb the player
        frame = proto.frame_packet(GAME["keep_alive"], b"\0\0\0\0\0\0\0\x07", compression_threshold=self.limit)
        self.conn.sendall(frame[:4])
        threading.Event().wait(.15)
        self.conn.sendall(frame[4:])
        self.until("play", "keep_alive")
        self.send(GAME["player_position"], place(6, 10, 1, 0, relative=0b10))
        self.until("play", "accept_teleportation")
        self.send(GAME["system_chat"], component("hello") + b"\0")
        self.send(GAME["player_combat_kill"], proto.encode_varint(42) + component("fell"))
        self.send(GAME["set_health"], struct.pack(">f", 0) + b"\x14" + struct.pack(">f", 5))
        self.until("play", "client_command")
        self.send(GAME["respawn"], bytes(30))
        self.send(GAME["player_position"], place(7, 0, 70, 0))
        self.until("play", "player_loaded")
        self.send(GAME["set_health"], struct.pack(">f", 20) + b"\x14" + struct.pack(">f", 5))
        self.send(GAME["disconnect"], component("bye"))
        self.conn.shutdown(socket.SHUT_WR)
        while self.conn.recv(4096): pass                           # closing with unread bytes would throw the goodbye away


def run(*args: str) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), mock.patch.object(tp.signal, "signal"):
        code = tp.main(["stay", *args])
    return code, out.getvalue()


class TestPlayerTests(unittest.TestCase):
    def test_join_teleport_death_and_respawn(self) -> None:
        server = SmallServer()
        server.start()
        code, text = run("Bob", "--server", f"localhost:{server.port}", "--respawn", "0.1", "--for", "10")
        server.join(5)
        self.assertIsNone(server.error, text)
        said = [line.split("Bob: ", 1)[1] for line in text.splitlines() if "Bob: " in line]
        self.assertEqual(said, ["says yes to the resource pack (does not download it)", "joined at 1.00 64.00 2.00", "at 10.00 65.00 0.00", "chat: hello",
                                "died: fell", "health 0", "respawned", "at 0.00 70.00 0.00", "health 20", "gone: kicked: bye"])
        self.assertIn("0 of 1 stayed, 1 deaths, 1 respawns", text)
        self.assertEqual(code, 1)                                  # a kick is not "stayed"
        packs = [data[16:] for name, data in server.got if name == "resource_pack"]
        self.assertEqual(packs, [b"\x03", b"\x04", b"\x00"])
        self.assertEqual([data for name, data in server.got if name == "accept_teleportation"], [b"\x05", b"\x06", b"\x07"])
        self.assertEqual([data for name, data in server.got if name == "client_command"], [b"\x00"])

    def test_only_this_computer_and_the_local_network(self) -> None:
        for address, fine in (("127.0.0.1", True), ("192.168.1.9", True), ("10.0.0.4", True), ("::1", True), ("8.8.8.8", False), ("172.32.0.1", False), ("::ffff:8.8.8.8", False)):
            with mock.patch.object(tp.socket, "getaddrinfo", return_value=[(0, 0, 0, "", (address, 1))]):
                if fine:
                    self.assertEqual(tp.local_address("host", 1), address)
                else:
                    with self.assertRaisesRegex(ValueError, "local network"): tp.local_address("host", 1)

    def test_names_and_addresses(self) -> None:
        self.assertEqual(tp.names("Bob", 3), ["Bob", "Bob2", "Bob3"])
        for name, count in (("Tên", 1), ("a b", 1), ("Abcdefghijklmnop", 2), ("", 1)):
            with self.assertRaises(ValueError): tp.names(name, count)
        self.assertEqual([tp.split_server(t) for t in ("localhost", "localhost:25599", "[::1]:7", "::1")],
                         [("localhost", 25565), ("localhost", 25599), ("::1", 7), ("::1", 25565)])

    def test_no_server_is_one_clear_line(self) -> None:
        with socket.create_server(("127.0.0.1", 0)) as door: port = door.getsockname()[1]
        code, text = run("Bob", "--server", f"127.0.0.1:{port}", "--for", "5")
        self.assertEqual(code, 1)
        self.assertIn("Is the server running?", text)

    def test_passwords_stay_out_of_the_output(self) -> None:
        player, lines = object.__new__(tp.Player), []
        player.name, player.secrets, player.tell, player.send = "Bob", (), lines.append, lambda *a: None
        player.speak("/login hunter22")
        player.line("chat: unknown command login hunter22")
        self.assertNotIn("hunter22", " ".join(lines))


if __name__ == "__main__":
    unittest.main()
