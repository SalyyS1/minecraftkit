from __future__ import annotations

import contextlib
import io
import json
import socket
import struct
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import mc_proto_client as proto  # noqa: E402
import test_player as tp  # noqa: E402

VERSIONS = ("1.21.11", "26.3", "26.4.1")


def component(text: str) -> bytes:
    raw = text.encode()
    return b"\x08" + struct.pack(">H", len(raw)) + raw


def place(ticket: int, x: float, y: float, z: float, relative: int = 0) -> bytes:
    return proto.encode_varint(ticket) + struct.pack(">ddddddffi", x, y, z, 0, 0, 0, 90, 0, relative)


def thing(name: str = "", lore: tuple[str, ...] = (), count: int = 1, more: tuple[bytes, ...] = ()) -> bytes:
    """An item as it travels: count, number of its kind, how many properties come and go, the properties."""
    parts = [b"\x06" + component(name)] * bool(name) + [b"\x0b" + bytes([len(lore)]) + b"".join(map(component, lore))] * bool(lore) + list(more)
    return bytes([count]) + proto.encode_varint(900) + bytes([len(parts), 0]) + b"".join(parts)


def window(number: int, state: int, things: dict[int, bytes], size: int = 27) -> bytes:
    """A chest window with the empty bag of the player behind it and nothing on the cursor."""
    return bytes([number, state]) + proto.encode_varint(size + 36) + b"".join(things.get(k, b"\0") for k in range(size + 36)) + b"\0"


class SmallServer(threading.Thread):
    """Answers the server list, then plays one join, one teleport, one death and one respawn, and notes what the player answers."""

    def __init__(self, version: str, says: tuple[str, int] | None = None) -> None:
        super().__init__(daemon=True)
        self.version, self.says = version, says or (f"Paper {version}", tp.packets(version)["protocol"])
        self.into = {phase: {name: number for number, name in tp.packets(version)[phase]["in"].items()} for phase in tp.PHASES}
        self.out = {phase: {number: name for name, number in tp.packets(version)[phase]["out"].items()} for phase in tp.PHASES}
        self.door = socket.create_server(("127.0.0.1", 0))
        self.port, self.got, self.error, self.asked = self.door.getsockname()[1], [], None, None
        self.chest: bytes | None = None                                                     # what lies in the window; then it waits for a click

    def run(self) -> None:
        try:
            with self.door:
                with self.door.accept()[0] as conn:                # the question of the server list
                    self.asked = proto.decode_varint(proto.read_packet(conn)[1])[0]
                    proto.read_packet(conn)
                    conn.sendall(proto.frame_packet(0, proto.encode_mc_string(json.dumps({"version": {"name": self.says[0], "protocol": self.says[1]}}))))
                self.door.settimeout(2)
                with self.door.accept()[0] as self.conn:
                    self.conn.settimeout(5)
                    self.play()
        except Exception as error:  # noqa: BLE001 - shown by the test
            self.error = error

    def send(self, phase: str, packet: str, data: bytes = b"") -> None:
        self.conn.sendall(proto.frame_packet(self.into[phase][packet], data, compression_threshold=self.limit))

    def until(self, phase: str, word: str) -> bytes:
        while True:
            packet, data = proto.read_packet(self.conn, compression_threshold=self.limit)
            name = self.out[phase].get(packet, hex(packet))
            if name != "client_tick_end": self.got.append((name, data))
            if name == word: return data

    def play(self) -> None:
        self.limit = -1
        assert proto.decode_varint(proto.read_packet(self.conn)[1])[0] == self.says[1]      # handshake with our own version
        self.until("login", "hello")
        if "setup_compression" in self.into["login"]:                                       # since 26.4 it counts only after the answer
            self.send("login", "setup_compression", proto.encode_varint(32))
            self.send("login", "login_finished", bytes(16) + b"\x03Bob\x00" + bytes(16) + b"\x02")
            self.until("login", "login_acknowledged")
            self.limit = 32
        else:
            self.send("login", "login_compression", proto.encode_varint(32))
            self.limit = 32
            self.send("login", "login_finished", bytes(16) + b"\x03Bob\x00")
            self.until("login", "login_acknowledged")
        self.send("configuration", "resource_pack_push", bytes(range(16)) + proto.encode_mc_string("http://x/pack.zip"))
        for _ in range(3): self.until("configuration", "resource_pack")
        self.send("configuration", "finish_configuration")
        self.until("configuration", "finish_configuration")
        self.send("play", "login", struct.pack(">i", 42) + bytes(20))
        self.send("play", "player_position", place(5, 1, 64, 2))
        self.until("play", "player_loaded")
        # a keep alive in two halves: the first one alone must not disturb the player
        frame = proto.frame_packet(self.into["play"]["keep_alive"], b"\0\0\0\0\0\0\0\x07", compression_threshold=self.limit)
        self.conn.sendall(frame[:4])
        threading.Event().wait(.15)
        self.conn.sendall(frame[4:])
        self.until("play", "keep_alive")
        self.send("play", "player_position", place(6, 10, 1, 0, relative=0b10))
        self.until("play", "accept_teleportation")
        self.send("play", "open_screen", b"\x03\x02" + component("Shop"))
        if self.chest:
            self.send("play", "container_set_content", self.chest)
            self.until("play", "container_click")
        self.send("play", "system_chat", component("hello") + b"\0")
        self.send("play", "player_combat_kill", proto.encode_varint(42) + component("fell"))
        self.send("play", "set_health", struct.pack(">f", 0) + b"\x14" + struct.pack(">f", 5))
        self.until("play", "client_command")
        self.send("play", "respawn", bytes(30))
        self.send("play", "player_position", place(7, 0, 70, 0))
        self.until("play", "player_loaded")
        self.send("play", "set_health", struct.pack(">f", 20) + b"\x14" + struct.pack(">f", 5))
        self.send("play", "disconnect", component("bye"))
        self.conn.shutdown(socket.SHUT_WR)
        while self.conn.recv(4096): pass                           # closing with unread bytes would throw the goodbye away


def run(*args: str) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), mock.patch.object(tp.signal, "signal"):
        code = tp.main(["stay", *args])
    return code, out.getvalue()


class TestPlayerTests(unittest.TestCase):
    def test_join_teleport_death_and_respawn(self) -> None:
        """The same evening on every version: the player asks the server which one it is and speaks that."""
        for version in VERSIONS:
            with self.subTest(version):
                server = SmallServer(version)
                server.start()
                code, text = run("Bob", "--server", f"localhost:{server.port}", "--respawn", "0.1", "--for", "10")
                server.join(5)
                self.assertIsNone(server.error, text)
                self.assertEqual(server.asked, -1, "a translator such as ViaVersion would answer with our own version")
                said = [line.split("Bob: ", 1)[1] for line in text.splitlines() if "Bob: " in line]
                self.assertEqual(said, ["says yes to the resource pack (does not download it)", "joined at 1.00 64.00 2.00", "at 10.00 65.00 0.00", "chat: hello",
                                        "died: fell", "health 0", "respawned", "at 0.00 70.00 0.00", "health 20", "gone: kicked: bye"])
                self.assertIn("0 of 1 stayed, 1 deaths, 1 respawns", text)
                self.assertEqual(code, 1)                          # a kick is not "stayed"
                packs = [data[16:] for name, data in server.got if name == "resource_pack"]
                self.assertEqual(packs, [b"\x03", b"\x04", b"\x00"])
                here = lambda *place: struct.pack(">dddff", *place) if version != "1.21.11" else b""      # noqa: E731, B023
                self.assertEqual([data for name, data in server.got if name == "accept_teleportation"],
                                 [b"\x05" + here(1, 64, 2, 90, 0), b"\x06" + here(10, 65, 0, 90, 0), b"\x07" + here(0, 70, 0, 90, 0)])
                self.assertEqual([data for name, data in server.got if name == "client_command"], [b"\x00"])

    def test_the_place_is_told_once_in_a_tick_since_26_3(self) -> None:
        """A server of 26.3 throws out who sends two positions between two ends of a tick: a plugin that moves a new player twice is enough."""
        from types import SimpleNamespace
        for version, sent in (("1.21.11", 2), ("26.3", 1), ("26.4.1", 1)):
            player, out = tp.Player.__new__(tp.Player), []
            player.packets, player.phase, player.told, player.reader = tp.packets(version), "play", False, SimpleNamespace(compression=-1)
            player.sock = SimpleNamespace(sendall=out.append)
            for _ in range(2):
                for packet in ("client_tick_end", "move_player_pos_rot", "move_player_pos_rot"):
                    player.send(packet, bytes(33))
            self.assertEqual(len(out), 2 + 2 * sent, version)

    def test_a_block_is_broken_with_the_number_of_the_version(self) -> None:
        for version, done in (("1.21.11", 2), ("26.3", 3), ("26.4.1", 3)):
            player, out = tp.Player.__new__(tp.Player), []
            player.packets, player.clicks = tp.packets(version), 0
            player.send = lambda packet, payload=b"", out=out: out.append(payload[0]) if packet == "player_action" else None
            player.dig(1, 2, 3, seconds=0.001)
            self.assertEqual(out, [0, done], version)

    def test_a_player_in_a_test_script(self) -> None:
        server = SmallServer("26.4.1")
        server.start()
        with tp.join("Bob", f"127.0.0.1:{server.port}") as bob:
            self.assertEqual((bob.version, bob.place), ("26.4.1", (1.0, 64.0, 2.0)))
            self.assertEqual(bob.wait("window", "shop"), "Shop")
            self.assertEqual(bob.wait("chat"), "hello")
            self.assertIsNone(bob.wait("title", seconds=0))
            self.assertEqual(bob.wait("death"), "fell")
        self.assertFalse(bob.crowd.thread.is_alive())

    def test_a_click_by_name_in_every_version(self) -> None:
        many = (b"\x00\x0a\x08\x00\x01a\x00\x01b\x00",                                 # custom data: a compound with a text
                b"\x0d\x01\x05\x03", b"\x15\x01", b"\x12\x00\x02\x05\x10", b"\x11\x01" + bytes(4) + b"\x01\x01\x01\x01x\x01" + bytes(4),       # enchantment, glow, hidden lines, model data
                b"\x10\x01\x02\x03a:b" + bytes(8) + b"\x00\x01\x02" + component("+5"))           # an attribute with a text of its own
        for version in VERSIONS:
            server = SmallServer(version)
            server.chest = window(3, 9, {4: thing(), 11: thing("§aCửa hàng đá quý", ("Mua", "Bán"), more=many), 15: thing("Cửa hàng"), 26: thing("Đóng")})
            server.start()
            with tp.join("Bob", f"127.0.0.1:{server.port}", seconds=5) as bob:
                self.assertEqual(bob.click("cua hang"), 15, "the whole name comes before a part of one")
                self.assertEqual(bob.unread, "")
                self.assertEqual(bob.buttons(), {4: "", 11: "§aCửa hàng đá quý", 15: "Cửa hàng", 26: "Đóng"})
                self.assertEqual(bob.places[11]["lore"], "Mua Bán")
                server.join(5)
            self.assertIsNone(server.error)
            self.assertEqual([d for n, d in server.got if n == "container_click"], [b"\x03\x09\x00\x0f\x00\x00\x00\x00"], "window, state, place 15, left, plain click, nothing changed, empty cursor")

    def test_a_window_that_cannot_be_read_whole_says_so(self) -> None:
        number, state, places, why = proto.read_window(window(3, 9, {0: thing("Mở"), 5: thing("Head", more=(b"\x48\x01",)), 6: thing("After")}))
        self.assertEqual((number, state, len(places), places[0]["name"], places[6]), (3, 9, 63, "Mở", None))
        self.assertIn("place 5", why)
        bob = tp.Player.__new__(tp.Player)
        bob.window, bob.places, bob.unread, bob.over = 3, places, why, ""
        with self.assertRaisesRegex(ValueError, r"Mở \(0\).*Not all could be read: place 5"):
            bob.click("After", seconds=0)
        bob.window = None
        with self.assertRaisesRegex(ValueError, "no window is open"):
            bob.click("x", seconds=0)
        for cut in range(1, 40):                                        # half a packet never makes more than a reason
            proto.read_window(window(3, 9, {0: thing("Mở", ("a",))})[:cut + 2])

    def test_a_version_nobody_here_speaks(self) -> None:
        server = SmallServer("26.3", says=("Paper 26.2", 776))
        server.start()
        code, text = run("Bob", "--server", f"localhost:{server.port}", "--for", "5")
        self.assertEqual(code, 1)
        self.assertIn("Paper 26.2 (protocol 776)", text)
        self.assertIn("1.21.11, 26.3, 26.4.1", text)

    def test_packet_lists(self) -> None:
        """A list written from a report gives every packet its number back; the numbers of three versions, checked by hand in the reports."""
        self.assertEqual([tp.packets(v)["protocol"] for v in tp.versions()], [774, 777, 779])
        for version, teleport, health, chat in (("1.21.11", 0x00, 0x66, 0x08), ("26.3", 0x00, 0x6A, 0x09), ("26.4.1", 0x00, 0x6B, 0x09)):
            lists = tp.packets(version)["play"]
            self.assertEqual((lists["out"]["accept_teleportation"], lists["in"][health], lists["out"]["chat"]), (teleport, "set_health", chat), version)
        report = {phase: {side: {"minecraft:b": {"protocol_id": 1}, "minecraft:a": {"protocol_id": 0}} for side in ("clientbound", "serverbound")} for phase in tp.PHASES}
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(proto, "DATA", Path(folder)):
            (Path(folder) / "report.json").write_text(json.dumps(report))
            file = tp.write_packets(Path(folder) / "report.json", "27.1", 800)
            self.assertEqual(json.loads(file.read_text())["play"]["in"], ["a", "b"])
            report["play"]["clientbound"]["minecraft:b"]["protocol_id"] = 5
            (Path(folder) / "report.json").write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "gap"): tp.write_packets(Path(folder) / "report.json", "27.1", 800)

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
