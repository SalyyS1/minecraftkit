"""A second player for tests: joins, stays, can be killed and comes back. Plain Python, no installation, no window.

Usage: python test_player.py stay NAME [--server localhost[:25565]] [--count 3] [--respawn [SECONDS]] [--say TEXT] [--for 60]

Without --for it stays until Ctrl+C or a terminate signal. Every event is one line: joined, place, health, chat, death,
respawn. The exit code is 0 when every player joined and stayed to the end, otherwise 1.

Only for Minecraft 1.21.11 test servers with online-mode=false on this computer or in the local network. The player answers
like a client that stands still: it has no gravity, is not pushed by hits and draws nothing. How something LOOKS needs a real client.
"""

from __future__ import annotations

import argparse
import ipaddress
import re
import select
import signal
import socket
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bot_engine  # noqa: E402
import mc_proto_client as proto  # noqa: E402

PROTOCOL = 774      # Minecraft 1.21.11
# Source: the packet report of the vanilla server 1.21.11 (sha1 64bb6d763bed0a9f1d632ec347938594144943ed), written by
#   java -DbundlerMainClass=net.minecraft.data.Main -jar server.jar --reports    ->  generated/reports/packets.json
# The names are those of the report. "in" comes from the server, "out" goes to it.
PACKETS = {
    "login": {
        "in": {0x00: "login_disconnect", 0x01: "hello", 0x02: "login_finished", 0x03: "login_compression", 0x04: "custom_query", 0x05: "cookie_request"},
        "out": {"hello": 0x00, "custom_query_answer": 0x02, "login_acknowledged": 0x03, "cookie_response": 0x04},
    },
    "configuration": {
        "in": {0x00: "cookie_request", 0x02: "disconnect", 0x03: "finish_configuration", 0x04: "keep_alive", 0x05: "ping", 0x09: "resource_pack_push",
               0x0B: "transfer", 0x0E: "select_known_packs", 0x13: "code_of_conduct"},
        "out": {"client_information": 0x00, "cookie_response": 0x01, "finish_configuration": 0x03, "keep_alive": 0x04, "pong": 0x05, "resource_pack": 0x06,
                "select_known_packs": 0x07, "accept_code_of_conduct": 0x09},
    },
    "play": {
        "in": {0x0B: "chunk_batch_finished", 0x15: "cookie_request", 0x20: "disconnect", 0x21: "disguised_chat", 0x2B: "keep_alive", 0x30: "login", 0x3B: "ping",
               0x3F: "player_chat", 0x42: "player_combat_kill", 0x46: "player_position", 0x4F: "resource_pack_push", 0x50: "respawn", 0x66: "set_health",
               0x74: "start_configuration", 0x77: "system_chat", 0x7F: "transfer"},
        "out": {"accept_teleportation": 0x00, "chat_command": 0x06, "chat": 0x08, "chunk_batch_received": 0x0A, "client_command": 0x0B, "client_tick_end": 0x0C,
                "configuration_acknowledged": 0x0F, "cookie_response": 0x14, "keep_alive": 0x1B, "move_player_pos_rot": 0x1E, "player_loaded": 0x2B, "pong": 0x2C,
                "resource_pack": 0x30},
    },
}
LOCAL_NETS = [ipaddress.ip_network(n) for n in ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "::1/128", "fc00::/7", "fe80::/10")]
JOIN_SECONDS = 30       # longer than this for a login means that something hangs
SILENCE_SECONDS = 40    # the server sends a keep alive every 15 s; after this long it is frozen or gone
PASSWORD_COMMANDS = {"login", "l", "log", "register", "reg", "changepassword", "changepass"}
THROTTLE_SECONDS = 4.2  # Bukkit lets one address join every 4 s; this computer itself is exempt


def local_address(host: str, port: int) -> str:
    """The address to connect to. Refuses everything outside this computer and the local network."""
    try:
        found = [info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
    except socket.gaierror as error:
        raise ValueError(f"cannot find the server {host}") from error
    for address in found:
        ip = ipaddress.ip_address(address.split("%")[0])
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if not any(ip in net for net in LOCAL_NETS if net.version == ip.version):
            raise ValueError(f"{host}{'' if str(ip) == host else f' is {ip},'} lies outside this computer and the local network. Test players are only for your own test server")
    return sorted(found, key=lambda a: ":" in a)[0]            # IPv4 first: test servers often listen on 127.0.0.1 alone


def split_server(text: str) -> tuple[str, int]:
    host, _, port = text.rpartition(":") if re.fullmatch(r"[^:]+:\d+|\[.+\]:\d+", text) else (text, "", "25565")
    if not 1 <= int(port) <= 65535:
        raise ValueError(f"{port} is not a port")
    return host.strip("[]"), int(port)


def names(name: str, count: int) -> list[str]:
    """Bob, Bob2, Bob3. Minecraft allows 16 letters, digits and _."""
    made = [name if k == 1 else f"{name}{k}" for k in range(1, count + 1)]
    if not re.fullmatch(r"\w{1,16}", made[-1], re.ASCII):
        raise ValueError(f"\"{made[-1]}\" is not a player name: 1 to 16 letters without accents, digits and _")
    return made


class Player:
    """One connection. `step` reads what is there and answers; nothing here waits for the server."""

    def __init__(self, name: str, host: str, port: int, address: str, *, respawn: float | None = None, say: list[str] | None = None, tell=print) -> None:
        self.name, self.host, self.port, self.address = name, host, port, address
        self.respawn_after, self.say, self.tell = respawn, list(say or []), tell
        self.reader, self.phase = proto.PacketReader(), "login"
        self.place, self.look = (0.0, 0.0, 0.0), (0.0, 0.0)
        self.health: float | None = None
        self.entity, self.deaths, self.respawns = 0, 0, 0
        self.secrets: tuple[str, ...] = ()
        self.broken: OSError | None = None
        self.dead, self.joined, self.arrived, self.over = False, False, False, ""
        self.respawn_at = self.say_at = None
        self.started = self.heard = self.moved = time.monotonic()
        self.sock = socket.create_connection((address, port), timeout=5)
        self.sock.sendall(proto.frame_packet(0x00, proto.encode_varint(PROTOCOL) + proto.encode_mc_string(host) + struct.pack(">H", port) + proto.encode_varint(2)))
        self.send("hello", proto.encode_mc_string(name) + proto.offline_player_uuid(name).bytes)

    # ------------------------------------------------------------ sending
    def send(self, packet: str, payload: bytes = b"") -> None:
        try:
            self.sock.sendall(proto.frame_packet(PACKETS[self.phase]["out"][packet], payload, compression_threshold=self.reader.compression))
        except OSError as error:
            self.broken = error                                # a kick may already lie in the bytes that were read: say that first

    def line(self, text: str) -> None:
        self.tell(f"{self.name}: {' '.join(bot_engine.redact_bot_text(text, self.secrets).split())}")

    def speak(self, text: str) -> None:
        if text.startswith("/"):
            if text[1:].split(" ")[0].lower() in PASSWORD_COMMANDS: self.secrets += tuple(text.split()[1:])      # servers quote a wrong command
            self.send("chat_command", proto.encode_mc_string(text[1:]))
        else:       # message, time, salt, no signature, nothing acknowledged (offset, 20 bits, checksum 0 = not checked)
            self.send("chat", proto.encode_mc_string(text[:256]) + struct.pack(">qq", int(time.time() * 1000), 0) + b"\x00" + b"\x00" + bytes(3) + b"\x00")
        self.line(f"says {text}")

    def stand(self) -> None:
        self.send("move_player_pos_rot", struct.pack(">dddffB", *self.place, *self.look, 1))
        self.moved = time.monotonic()

    def finish(self, why: str) -> None:
        """The connection is over although nobody asked for it."""
        if not self.over:
            self.over = why
            self.line(f"gone: {why}")
        self.close()

    def close(self) -> None:
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()

    # ------------------------------------------------------------ time
    def step(self, readable: bool) -> None:
        try:
            if readable:
                data = self.sock.recv(65536)
                if not data:
                    return self.finish("the server closed the connection")
                self.heard = time.monotonic()
                self.reader.feed(data)
                while not self.over and (packet := self.reader.next()):
                    self.receive(PACKETS[self.phase]["in"].get(packet[0]), packet[1])
            if not self.over:
                self.tick(time.monotonic())
            if self.broken and not self.over:
                self.finish(f"connection lost ({self.broken})")
        except (OSError, ValueError, IndexError, struct.error) as error:
            self.finish(f"{type(error).__name__}: {error}")

    def tick(self, now: float) -> None:
        if now - self.heard > SILENCE_SECONDS:
            return self.finish(f"no word from the server for {SILENCE_SECONDS} s")
        if not self.joined and now - self.started > JOIN_SECONDS:
            return self.finish(f"not in the world after {JOIN_SECONDS} s, still in the phase \"{self.phase}\"")
        if self.phase != "play" or not self.arrived:
            return
        self.send("client_tick_end")
        if self.respawn_at and now >= self.respawn_at:
            self.respawn_at = None
            self.send("client_command", proto.encode_varint(0))
        if self.dead:
            return
        if now - self.moved >= 1:                              # a client that stands still repeats its place every second
            self.stand()
        if self.say and self.say_at and now >= self.say_at:
            self.speak(self.say.pop(0))
            self.say_at = now + 1

    # ------------------------------------------------------------ answers
    def receive(self, packet: str | None, data: bytes) -> None:
        if packet:
            getattr(self, f"on_{packet}")(data)

    def on_login_disconnect(self, data: bytes) -> None:
        self.finish(f"refused: {proto.decode_mc_string(data)[0]}")

    def on_disconnect(self, data: bytes) -> None:
        why = " ".join(proto.nbt_strings(data))
        if why.endswith("disconnect.flying"): why += ". This player does not fall: put it on the ground, or set allow-flight=true on the test server"
        self.finish(f"kicked: {why}")

    def on_hello(self, data: bytes) -> None:
        self.finish("the server checks accounts. A test server needs online-mode=false in server.properties")

    def on_transfer(self, data: bytes) -> None:
        self.finish("the server wants to send this player to another server; test players stay on the one you named")

    def on_login_compression(self, data: bytes) -> None:
        self.reader.compression = proto.decode_varint(data)[0]

    def on_custom_query(self, data: bytes) -> None:
        self.send("custom_query_answer", proto.encode_varint(proto.decode_varint(data)[0]) + b"\x00")

    def on_cookie_request(self, data: bytes) -> None:
        self.send("cookie_response", proto.encode_mc_string(proto.decode_mc_string(data)[0]) + b"\x00")

    def on_login_finished(self, data: bytes) -> None:
        self.send("login_acknowledged")
        self.phase = "configuration"
        # language, 2 chunks of view, chat on, colours, all skin parts, right hand, no text filter, listed, all particles
        self.send("client_information", proto.encode_mc_string("en_us") + bytes([2, 0, 1, 0x7F, 1, 0, 1, 0]))

    def on_select_known_packs(self, data: bytes) -> None:
        self.send("select_known_packs", data)                  # "I have the same": the server then leaves the vanilla registries out

    def on_code_of_conduct(self, data: bytes) -> None:
        self.send("accept_code_of_conduct")

    def on_resource_pack_push(self, data: bytes) -> None:
        for state in (3, 4, 0):                                # accepted, downloaded, loaded: what a player who says yes sends
            self.send("resource_pack", data[:16] + proto.encode_varint(state))
        self.line("says yes to the resource pack (does not download it)")

    def on_keep_alive(self, data: bytes) -> None:
        self.send("keep_alive", data[:8])

    def on_ping(self, data: bytes) -> None:
        self.send("pong", data[:4])

    def on_finish_configuration(self, data: bytes) -> None:
        self.send("finish_configuration")
        self.phase = "play"

    def on_start_configuration(self, data: bytes) -> None:
        self.send("configuration_acknowledged")
        self.phase, self.arrived = "configuration", False

    def on_login(self, data: bytes) -> None:
        self.entity = struct.unpack_from(">i", data)[0]

    def on_chunk_batch_finished(self, data: bytes) -> None:
        self.send("chunk_batch_received", struct.pack(">f", 10.0))

    def on_player_position(self, data: bytes) -> None:
        ticket, at = proto.decode_varint(data)
        x, y, z, _, _, _, yaw, pitch, relative = struct.unpack_from(">ddddddffi", data, at)
        old = (*self.place, *self.look)
        new = [value + old[k] * bool(relative >> k & 1) for k, value in enumerate((x, y, z, yaw, pitch))]
        self.place, self.look = tuple(new[:3]), (new[3], new[4])
        self.send("accept_teleportation", proto.encode_varint(ticket))
        self.stand()
        where = " ".join(f"{value:.2f}" for value in self.place)
        if not self.arrived:                                   # without this word the server keeps a new player unhurtable for a while
            self.arrived = True
            self.send("player_loaded")
        if not self.joined:
            self.joined, self.say_at = True, time.monotonic() + 1
            self.line(f"joined at {where}")
        else:
            self.line(f"at {where}")

    def on_set_health(self, data: bytes) -> None:
        health = struct.unpack_from(">f", data)[0]
        # Every loss is a line; healing comes in tiny steps, so only whole hearts and full health are.
        if self.health is None or health < self.health or health - self.health >= 2 or health >= 20 > self.health:
            self.health = health
            self.line(f"health {health:.1f}".replace(".0", ""))
        if health <= 0:
            self.die("")
        elif self.dead:
            self.dead, self.respawn_at = False, None

    def on_player_combat_kill(self, data: bytes) -> None:
        entity, at = proto.decode_varint(data)
        if entity == self.entity:
            self.die(" ".join(proto.nbt_strings(data[at:])))

    def die(self, text: str) -> None:
        if text:
            self.line(f"died: {text}")
        if self.dead:
            return
        self.dead, self.deaths = True, self.deaths + 1
        if self.respawn_after is None:
            self.line("stays dead (use --respawn to come back)")
        else:
            self.respawn_at = time.monotonic() + self.respawn_after

    def on_respawn(self, data: bytes) -> None:
        """Also sent for a change of dimension; both make a new body that has to load."""
        self.arrived = False
        if self.dead:
            self.dead, self.respawn_at, self.respawns = False, None, self.respawns + 1
            self.line("respawned")

    def on_system_chat(self, data: bytes) -> None:
        text = " ".join(proto.nbt_strings(data[:-1]))
        if text:
            self.line(f"{'action bar' if data[-1] else 'chat'}: {text}")

    def on_disguised_chat(self, data: bytes) -> None:
        self.line(f"chat: {' '.join(proto.nbt_strings(data))}")

    def on_player_chat(self, data: bytes) -> None:
        _, at = proto.decode_varint(data)                      # number, sender, index, signature or not, text, time and salt
        _, at = proto.decode_varint(data, at + 16)
        text, at = proto.decode_mc_string(data, at + 1 + 256 * data[at])
        seen, at = proto.decode_varint(data, at + 16)
        who = ""
        if seen == 0 and data[at:at + 2] == b"\0\0":           # no quoted messages, no second text, no filter: the name comes after the chat type
            _, at = proto.decode_varint(data, at + 2)
            who = " ".join(proto.nbt_strings(data[at:]))
        self.line(f"chat: {f'<{who}> ' if who else ''}{text}")


def stay(args: argparse.Namespace) -> int:
    host, port = split_server(args.server)
    address = local_address(host, port)
    pause = .3 if ipaddress.ip_address(address.split("%")[0]).is_loopback else THROTTLE_SECONDS
    start = time.monotonic()
    waiting, players, failed = names(args.name, args.count), [], 0
    stop: list[int] = []
    for sign in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sign, lambda number, _: stop.append(number))

    def tell(text: str) -> None:
        print(f"[{time.monotonic() - start:6.1f}] {text}", flush=True)

    next_join = 0.0
    while not stop and (args.seconds is None or time.monotonic() - start < args.seconds):
        if waiting and time.monotonic() >= next_join:
            name, next_join = waiting.pop(0), time.monotonic() + pause
            try:
                players.append(Player(name, host, port, address, respawn=args.respawn, say=args.say, tell=tell))
            except OSError as error:
                tell(f"{name}: no connection to {host}:{port} ({error}). Is the server running?")
                failed += 1
        here = [p for p in players if not p.over]
        if not here and not waiting:
            break
        ready = select.select([p.sock for p in here], [], [], .05)[0] if here else time.sleep(.05) or []
        for p in here:
            p.step(p.sock in ready)
    for p in players:
        if not p.over:
            p.close()
            if not p.joined:
                p.line("never got into the world")
    good = sum(p.joined and not p.over for p in players)
    tell(f"end: {good} of {args.count} stayed, {sum(p.deaths for p in players)} deaths, {sum(p.respawns for p in players)} respawns")
    return int(good != args.count)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("stay", help="join and stay")
    p.add_argument("name", help="player name; with --count the others are NAME2, NAME3 ...")
    p.add_argument("--server", default="localhost", help="host or host:port (default %(default)s)")
    p.add_argument("--count", type=int, default=1, choices=range(1, 21), metavar="1-20", help="number of players")
    p.add_argument("--respawn", type=float, nargs="?", const=1.0, metavar="SECONDS", help="come back after a death, by default one second later")
    p.add_argument("--say", action="append", metavar="TEXT", help="chat line after joining, or a command with /; may be repeated")
    p.add_argument("--for", type=float, dest="seconds", metavar="SECONDS", help="leave after this time")
    args = parser.parse_args(argv)
    try:
        return stay(args)
    except ValueError as error:
        print(f"test_player: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
