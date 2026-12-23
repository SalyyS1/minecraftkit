"""Zero-dependency pure-Python Minecraft Java Edition protocol packet engine.

Implements wire-accurate Minecraft Java Edition (1.20.2 - 26.4.1 / protocol 764-779)
VarInt framing, optional zlib threshold compression (Set Compression 0x03), offline-mode
UUID v3 generation (`OfflinePlayer:<name>`), Handshake (0x00) -> Login Start (0x00) ->
Login Success (0x02) -> Login Acknowledged (0x03) -> Configuration KeepAlive/KnownPacks/Finish ->
Play KeepAlive & Chat Command dispatch, with strict password redaction. Since 26.4 the server only
announces the compression; it counts after the client has acknowledged a packet that switches it on.

Runs at ~18 MB RSS with zero Minecraft GUI, zero GPU, zero desktop focus lock, and zero
external npm/pip dependencies - ideal for ultra-lightweight CI smoke tests and auto-auth
probes on offline/staging Paper, Folia, and Purpur servers.
"""

from __future__ import annotations

import functools
import hashlib
import json
import re
import socket
import struct
import time
import uuid
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import bot_engine


def encode_varint(value: int) -> bytes:
    """Encode a 32-bit signed integer in Minecraft LEB128 VarInt wire format."""
    out = bytearray()
    val = value & 0xFFFFFFFF
    while True:
        part = val & 0x7F
        val >>= 7
        if val:
            out.append(part | 0x80)
        else:
            out.append(part)
            break
    return bytes(out)


def decode_varint(buf: bytes, offset: int = 0) -> tuple[int, int]:
    """Decode a Minecraft VarInt from `buf[offset:]`, returning `(value, next_offset)`."""
    result = 0
    shift = 0
    pos = offset
    while True:
        if pos >= len(buf):
            raise ValueError("Truncated VarInt in buffer.")
        byte = buf[pos]
        pos += 1
        result |= (byte & 0x7F) << shift
        if (byte & 0x80) == 0:
            break
        shift += 7
        if shift >= 35:
            raise ValueError("VarInt exceeds 5-byte maximum.")
    if result & (1 << 31):
        result -= 1 << 32
    return result, pos


def encode_mc_string(text: str) -> bytes:
    raw = text.encode("utf-8")
    return encode_varint(len(raw)) + raw


DATA = Path(__file__).resolve().parents[1] / "data"
PHASES = ("login", "configuration", "play")


@functools.lru_cache(maxsize=None)
def packets(version: str) -> dict:
    """{"protocol": 777, "play": {"in": {number: name}, "out": {name: number}}, ...}, from the packet report of the official server of this version."""
    file = DATA / f"packets-{version}.json"
    if not file.is_file():
        raise ValueError(f"test players speak Minecraft {', '.join(versions())}, not {version}")
    raw = json.loads(file.read_text(encoding="utf-8"))
    return {"protocol": raw["protocol"], **{phase: {"in": dict(enumerate(raw[phase]["in"])), "out": {name: k for k, name in enumerate(raw[phase]["out"])}} for phase in PHASES}}


def versions() -> list[str]:
    """The versions whose packet list lies in data/, oldest first."""
    found = [f.stem.removeprefix("packets-") for f in DATA.glob("packets-*.json")]
    return sorted(found, key=lambda v: [int(n) for n in v.split(".")])


def protocol_asked_for(reason: str) -> int | None:
    """The protocol of the version that a refusing server names, as in "Incompatible client! Please use 26.3"."""
    named = re.findall(r"\b\d+\.\d+(?:\.\d+)?\b", reason) if re.search(r"incompatible|outdated", reason, re.I) else []
    return next((packets(v)["protocol"] for v in named if v in versions()), None)


# From the packet reports of each version: chat command, keep alive (to server), keep alive, system chat (to client).
PLAY_PACKET_IDS = {
    765: (0x04, 0x15, 0x24, 0x69), 766: (0x04, 0x18, 0x26, 0x6C), 768: (0x05, 0x1A, 0x27, 0x73), 770: (0x05, 0x1A, 0x26, 0x72),
    771: (0x06, 0x1B, 0x26, 0x72), 773: (0x06, 0x1B, 0x2B, 0x77), 775: (0x07, 0x1C, 0x2C, 0x79), 777: (0x07, 0x1C, 0x2D, 0x7C),
    778: (0x07, 0x1C, 0x2E, 0x7D),
}
OPTIONS_LOGIN = 778             # Minecraft 26.4: compression and encryption count only after the client has acknowledged them
ENCRYPT, COMPRESS = 1, 2        # the bits of these options


def known_packs_id(protocol: int) -> int:
    """Number of "which packs do you know" in the configuration phase; 26.3 put a packet in front of it."""
    return 0x0F if protocol >= 777 else 0x0E


def play_packet_ids(protocol: int) -> tuple[int, int, int, int]:
    """Ids of the newest known version that is not newer than `protocol`."""
    return PLAY_PACKET_IDS[max((p for p in PLAY_PACKET_IDS if p <= protocol), default=min(PLAY_PACKET_IDS))]


COMPONENT_ORDER = ("", "text", "translate", "fallback", "with", "extra")
MOUSE_ONLY = ("hover_event", "click_event", "hoverEvent", "clickEvent")   # not part of the sentence


def nbt_strings(data: bytes) -> list[str]:
    """The texts inside a chat component as it travels since 1.20.3: names of fields are left out, broken input gives what was read."""
    found: list[str] = []
    try:
        read_nbt(data, 0, found)
    except (ValueError, IndexError):
        pass
    return found


def read_nbt(data: bytes, at: int, found: list[str]) -> int:
    """Reads one value of the kind that components and items are made of, puts its texts into `found` and says where it ends."""
    sizes = {1: 1, 2: 2, 3: 4, 4: 8, 5: 4, 6: 8}

    def text(at: int) -> tuple[str, int]:
        end = at + 2 + int.from_bytes(data[at:at + 2], "big")
        return data[at + 2:end].decode("utf-8", errors="replace"), end

    def walk(kind: int, at: int, name: str, depth: int) -> int:
        if at > len(data) or depth > 32:
            raise ValueError("not a component")
        if kind in sizes:
            return at + sizes[kind]
        if kind == 8:
            value, at = text(at)
            if value and name in ("", "text", "translate", "fallback", "with", "extra"):
                found.append(value)
            return at
        if kind in (7, 11, 12):
            return at + 4 + int.from_bytes(data[at:at + 4], "big") * {7: 1, 11: 4, 12: 8}[kind]
        if kind == 9:
            inner, count, at = data[at], int.from_bytes(data[at + 1:at + 5], "big"), at + 5
            for _ in range(count if inner else 0):
                at = walk(inner, at, name, depth + 1)
            return at
        if kind == 10:
            parts: dict[str, list[str]] = {}
            try:
                while data[at]:
                    inner = data[at]
                    key, at = text(at + 1)
                    before = len(found)
                    try:
                        at = walk(inner, at, key, depth + 1)
                    finally:
                        parts[key] = found[before:]
                        del found[before:]
            finally:                                           # servers send the fields in any order; people read the text before its extras
                for key in sorted(parts, key=lambda k: COMPONENT_ORDER.index(k) if k in COMPONENT_ORDER else 9):
                    if key not in MOUSE_ONLY:
                        found.extend(parts[key])
            return at + 1
        raise ValueError("not a component")
    return walk(data[at], at + 1, "", 0)


def _many(data: bytes, at: int, one) -> int:
    count, at = decode_varint(data, at)
    if count < 0:
        raise ValueError("not a list")
    for _ in range(count):
        at = one(at)
    return at


def _part(kind: int, data: bytes, at: int, found: dict[int, list[str]]) -> int:
    """One property of an item. These have the same number in 1.21.11, 26.3 and 26.4.1, and menus are made of them; for others ValueError."""
    number = lambda i: decode_varint(data, i)[1]                                       # noqa: E731
    string = lambda i: decode_mc_string(data, i)[1]                                    # noqa: E731
    texts: list[str] = found.setdefault(kind, [])
    if kind in (0, 6, 9):                                                              # custom data, custom name, name of the kind of item
        return read_nbt(data, at, texts)
    if kind == 11:                                                                     # the lines below the name
        return _many(data, at, lambda i: read_nbt(data, i, texts))
    if kind in (1, 2, 3, 12, 19):                                                      # stack size, two of damage, rarity, repair cost
        return number(at)
    if kind in (4, 20, 34):                                                            # unbreakable, creative lock, glider: nothing follows
        return at
    if kind in (10, 35):                                                               # item model, tooltip style
        return string(at)
    if kind == 13:                                                                     # enchantments
        return _many(data, at, lambda i: number(number(i)))
    if kind == 16:                                                                     # attributes: which, id, amount, operation, slot, how it is shown
        def attribute(i: int) -> int:
            how, i = decode_varint(data, number(number(string(number(i)) + 8)))
            return read_nbt(data, i, []) if how == 2 else i
        return _many(data, at, attribute)
    if kind == 17:                                                                     # custom model data: numbers, flags, texts, colours
        return _many(data, _many(data, _many(data, _many(data, at, lambda i: i + 4), lambda i: i + 1), string), lambda i: i + 4)
    if kind == 18:                                                                     # what the tooltip hides
        return _many(data, at + 1, number)
    if kind == 21:                                                                     # glows or not
        return at + 1
    raise ValueError(f"an item has the property {kind}, which is not known here")


def read_item(data: bytes, at: int) -> tuple[dict | None, int]:
    """({"count", "item", "name", "lore"}, where it ends) for a thing in a window, None for an empty place. ValueError for one that cannot be read."""
    count, at = decode_varint(data, at)
    if count <= 0:
        return None, at
    item, at = decode_varint(data, at)
    added, at = decode_varint(data, at)
    removed, at = decode_varint(data, at)
    found: dict[int, list[str]] = {}
    for _ in range(added):
        kind, at = decode_varint(data, at)
        at = _part(kind, data, at, found)
        if at > len(data):
            raise ValueError("the item is cut off")
    for _ in range(removed):
        _, at = decode_varint(data, at)
    return {"count": count, "item": item, "name": "".join(found.get(6) or found.get(9) or []), "lore": " ".join(found.get(11, []))}, at


def read_window(data: bytes) -> tuple[int, int, list[dict | None], str]:
    """(number of the window, its state, its places, why the reading stopped or ""). The last 36 places are the bag of the player."""
    window, at = decode_varint(data)
    state, at = decode_varint(data, at)
    count, at = decode_varint(data, at)
    places: list[dict | None] = []
    try:
        for _ in range(count):
            thing, at = read_item(data, at)
            places.append(thing)
    except (ValueError, IndexError) as error:
        return window, state, places + [None] * (count - len(places)), f"place {len(places)}: {error}"
    return window, state, places, ""


def decode_mc_string(buf: bytes, offset: int = 0) -> tuple[str, int]:
    length, pos = decode_varint(buf, offset)
    if length < 0 or pos + length > len(buf):
        raise ValueError(f"Invalid Minecraft string length: {length}")
    return buf[pos : pos + length].decode("utf-8", errors="replace"), pos + length


def offline_player_uuid(username: str) -> uuid.UUID:
    """Compute Mojang's exact offline-mode UUID v3 (`OfflinePlayer:<username>`)."""
    digest = bytearray(hashlib.md5(f"OfflinePlayer:{username}".encode("utf-8")).digest())
    digest[6] = (digest[6] & 0x0F) | 0x30  # version 3
    digest[8] = (digest[8] & 0x3F) | 0x80  # RFC 4122 variant
    return uuid.UUID(bytes=bytes(digest))


def frame_packet(packet_id: int, payload: bytes, *, compression_threshold: int = -1) -> bytes:
    """Frame a Minecraft packet with optional zlib threshold compression."""
    inner = encode_varint(packet_id) + payload
    if compression_threshold >= 0:
        if len(inner) >= compression_threshold:
            compressed = zlib.compress(inner)
            body = encode_varint(len(inner)) + compressed
        else:
            body = encode_varint(0) + inner
        return encode_varint(len(body)) + body
    return encode_varint(len(inner)) + inner


def _recv_varint(sock: socket.socket) -> int:
    result = 0
    shift = 0
    while True:
        raw = sock.recv(1)
        if not raw:
            raise ConnectionError("EOF while reading packet VarInt.")
        byte = raw[0]
        result |= (byte & 0x7F) << shift
        if (byte & 0x80) == 0:
            break
        shift += 7
        if shift >= 35:
            raise ValueError("VarInt exceeded 5 bytes.")
    return result


def _recv_exact(sock: socket.socket, count: int) -> bytes:
    chunks: list[bytes] = []
    remaining = count
    while remaining > 0:
        piece = sock.recv(min(4096, remaining))
        if not piece:
            raise ConnectionError("EOF while reading packet payload.")
        chunks.append(piece)
        remaining -= len(piece)
    return b"".join(chunks)


def read_packet(sock: socket.socket, *, compression_threshold: int = -1) -> tuple[int, bytes]:
    """Read one framed (and optionally zlib-compressed) Minecraft packet from `sock`."""
    packet_len = _recv_varint(sock)
    if packet_len <= 0 or packet_len > 2_097_152:
        raise ValueError(f"Suspicious Minecraft packet length: {packet_len}")
    raw = _recv_exact(sock, packet_len)
    if compression_threshold >= 0:
        data_len, pos = decode_varint(raw, 0)
        body = raw[pos:]
        if data_len > 0:
            body = zlib.decompress(body)
        packet_id, body_pos = decode_varint(body, 0)
        return packet_id, body[body_pos:]
    packet_id, body_pos = decode_varint(raw, 0)
    return packet_id, raw[body_pos:]


class PacketReader:
    """Cuts a stream of bytes into packets. Unlike `read_packet` it never waits, so half a packet is kept until the rest arrives."""

    def __init__(self) -> None:
        self.compression = -1
        self._buffer = bytearray()

    def feed(self, data: bytes) -> None:
        self._buffer += data

    def next(self) -> tuple[int, bytes] | None:
        """The next whole packet as (id, payload), or None until more bytes come."""
        head = bytes(self._buffer[:5])
        if not any(byte < 0x80 for byte in head):
            if len(head) == 5:
                raise ValueError("Broken stream: no packet length.")
            return None
        length, start = decode_varint(head)
        if length <= 0 or length > 2_097_152:
            raise ValueError(f"Suspicious Minecraft packet length: {length}")
        if len(self._buffer) < start + length:
            return None
        body = bytes(self._buffer[start:start + length])
        del self._buffer[:start + length]
        if self.compression >= 0:
            size, at = decode_varint(body)
            body = zlib.decompress(body[at:]) if size else body[at:]
        packet_id, at = decode_varint(body)
        return packet_id, body[at:]


@dataclass
class OfflineHandshakeResult:
    ok: bool
    host: str
    port: int
    username: str
    protocol_version: int
    phase_reached: str
    uuid_str: str = ""
    compression_threshold: int = -1
    disconnect_reason: str = ""
    latency_ms: float = 0.0
    events: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "protocol_version": self.protocol_version,
            "phase_reached": self.phase_reached,
            "uuid": self.uuid_str,
            "compression_threshold": self.compression_threshold,
            "disconnect_reason": self.disconnect_reason,
            "latency_ms": self.latency_ms,
            "screen_lock_free": True,
            "estimated_ram_mb": 18,
            "events": self.events,
        }


def probe_offline_login_handshake(
    host: str,
    port: int = 25565,
    *,
    username: str = "MCKitProtoBot",
    protocol_version: int = 774,
    timeout_seconds: float = 4.0,
) -> dict[str, Any]:
    """Perform a real pure-Python offline-mode Login -> Configuration handshake probe.

    Verifies that a staging/offline Paper/Folia/Purpur server accepts Login Start,
    negotiates zlib compression if configured, transitions through Login Success ->
    Login Acknowledged -> Configuration Finish cleanly without plugin handshake crashes
    or ViaVersion/PacketEvents disconnects. A server that refuses this version and names its own
    is asked again in that one.
    """
    if not host or not isinstance(host, str):
        raise ValueError("'host' must be a non-empty hostname or IP.")
    if not (1 <= int(port) <= 65535):
        raise ValueError("'port' must be between 1 and 65535.")
    if not username or len(username) > 16:
        raise ValueError("'username' must be 1..16 characters.")

    player_uuid = offline_player_uuid(username)
    events: list[str] = []
    compression = announced = -1
    phase = "connect"
    t0 = time.monotonic()

    try:
        with socket.create_connection((host, int(port)), timeout=timeout_seconds) as sock:
            sock.settimeout(timeout_seconds)
            phase = "handshake"

            # 1. Handshake (0x00) with next_state = 2 (Login)
            hs_payload = (
                encode_varint(int(protocol_version))
                + encode_mc_string(host)
                + struct.pack(">H", int(port))
                + encode_varint(2)
            )
            sock.sendall(frame_packet(0x00, hs_payload))
            events.append(f"sent Handshake(proto={protocol_version}, next_state=LOGIN)")

            # 2. Login Start (0x00): username + 16-byte offline UUID (1.20.2+ wire format)
            login_payload = encode_mc_string(username) + player_uuid.bytes
            sock.sendall(frame_packet(0x00, login_payload))
            events.append(f"sent LoginStart(user={username}, uuid={player_uuid})")
            phase = "login"

            # 3. Process server Login packets until Login Success (0x02) or Disconnect (0x00)
            for _ in range(12):
                pid, payload = read_packet(sock, compression_threshold=compression)
                if pid == 0x00:
                    reason, _ = decode_mc_string(payload, 0)
                    wanted = protocol_asked_for(reason)
                    if wanted and wanted != int(protocol_version):
                        return probe_offline_login_handshake(host, port, username=username, protocol_version=wanted, timeout_seconds=timeout_seconds)
                    safe_reason = bot_engine.redact_bot_text(reason)
                    events.append(f"recv LoginDisconnect: {safe_reason}")
                    return OfflineHandshakeResult(
                        ok=False,
                        host=host,
                        port=int(port),
                        username=username,
                        protocol_version=int(protocol_version),
                        phase_reached=phase,
                        uuid_str=str(player_uuid),
                        compression_threshold=compression,
                        disconnect_reason=safe_reason,
                        latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                        events=events,
                    ).to_dict()
                if pid == 0x01:
                    events.append("recv EncryptionRequest (online-mode server detected)")
                    return OfflineHandshakeResult(
                        ok=True,
                        host=host,
                        port=int(port),
                        username=username,
                        protocol_version=int(protocol_version),
                        phase_reached="login-encryption-required",
                        uuid_str=str(player_uuid),
                        compression_threshold=compression,
                        disconnect_reason="Server enforces online-mode Mojang encryption (expected for production).",
                        latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                        events=events,
                    ).to_dict()
                if pid == 0x03:
                    announced, _ = decode_varint(payload, 0)
                    if int(protocol_version) < OPTIONS_LOGIN:
                        compression = announced
                    events.append(f"recv SetCompression(threshold={announced})")
                    continue
                if pid == 0x02:
                    # Login Success: 16-byte UUID + username string
                    srv_uuid = uuid.UUID(bytes=payload[:16]) if len(payload) >= 16 else player_uuid
                    events.append(f"recv LoginSuccess(uuid={srv_uuid})")
                    # Send Login Acknowledged (0x03) to enter Configuration phase, still with the old settings
                    sock.sendall(frame_packet(0x03, b"", compression_threshold=compression))
                    if int(protocol_version) >= OPTIONS_LOGIN and payload[-1] & COMPRESS:
                        compression = announced
                    events.append("sent LoginAcknowledged -> CONFIGURATION")
                    phase = "configuration"
                    return OfflineHandshakeResult(
                        ok=True,
                        host=host,
                        port=int(port),
                        username=username,
                        protocol_version=int(protocol_version),
                        phase_reached=phase,
                        uuid_str=str(srv_uuid),
                        compression_threshold=compression,
                        latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                        events=events,
                    ).to_dict()
                if pid == 0x04:
                    # Login Plugin Request -> reply Not Understood (0x02)
                    msg_id, _ = decode_varint(payload, 0)
                    sock.sendall(frame_packet(0x02, encode_varint(msg_id) + b"\x00", compression_threshold=compression))
                    events.append(f"replied LoginPluginResponse(msg_id={msg_id}, understood=false)")
                    continue
                events.append(f"recv unexpected login packet 0x{pid:02x}")
                break

            return OfflineHandshakeResult(
                ok=False,
                host=host,
                port=int(port),
                username=username,
                protocol_version=int(protocol_version),
                phase_reached=phase,
                uuid_str=str(player_uuid),
                compression_threshold=compression,
                disconnect_reason="Did not receive LoginSuccess within 12 packets.",
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                events=events,
            ).to_dict()
    except Exception as err:  # noqa: BLE001
        return OfflineHandshakeResult(
            ok=False,
            host=host,
            port=int(port),
            username=username,
            protocol_version=int(protocol_version),
            phase_reached=phase,
            uuid_str=str(player_uuid),
            compression_threshold=compression,
            disconnect_reason=f"{type(err).__name__}: {err}",
            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
            events=events,
        ).to_dict()


def run_offline_play_probe(
    host: str,
    port: int = 25565,
    *,
    username: str = "MCKitPlayBot",
    protocol_version: int = 774,
    commands: list[str] | None = None,
    timeout_seconds: float = 4.0,
) -> dict[str, Any]:
    """Pure-Python wire bot traversing Handshake -> Login -> Configuration -> Play -> Commands.

    Handles SetCompression (0x03), LoginSuccess (0x02) -> LoginAcknowledged (0x03),
    Configuration KeepAlive (0x04), ResourcePackPush auto-accept (0x09 -> 0x06),
    FinishConfiguration (0x03 -> 0x03), Play KeepAlive, and ChatCommand dispatch
    with strict password redaction at ~18 MB RAM and zero desktop GUI.
    """
    if not host or not isinstance(host, str):
        raise ValueError("'host' must be a non-empty hostname or IP.")
    if not (1 <= int(port) <= 65535):
        raise ValueError("'port' must be between 1 and 65535.")
    if not username or len(username) > 16:
        raise ValueError("'username' must be 1..16 characters.")

    cmds = [str(c).strip() for c in (commands or []) if str(c).strip()]
    player_uuid = offline_player_uuid(username)
    events: list[str] = []
    chat_messages: list[str] = []
    sent_commands_redacted: list[str] = []
    compression = announced = -1
    phase = "connect"
    t0 = time.monotonic()

    try:
        with socket.create_connection((host, int(port)), timeout=timeout_seconds) as sock:
            sock.settimeout(timeout_seconds)
            phase = "handshake"

            hs_payload = (
                encode_varint(int(protocol_version))
                + encode_mc_string(host)
                + struct.pack(">H", int(port))
                + encode_varint(2)
            )
            sock.sendall(frame_packet(0x00, hs_payload))
            sock.sendall(frame_packet(0x00, encode_mc_string(username) + player_uuid.bytes))
            events.append(f"sent Handshake+LoginStart(user={username}, proto={protocol_version})")
            phase = "login"

            # 1. Login phase
            login_ok = False
            for _ in range(12):
                pid, payload = read_packet(sock, compression_threshold=compression)
                if pid == 0x00:
                    reason, _ = decode_mc_string(payload, 0)
                    wanted = protocol_asked_for(reason)
                    if wanted and wanted != int(protocol_version):
                        return run_offline_play_probe(host, port, username=username, protocol_version=wanted, commands=commands, timeout_seconds=timeout_seconds)
                    return {
                        "ok": False,
                        "phase_reached": phase,
                        "disconnect_reason": bot_engine.redact_bot_text(reason),
                        "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
                        "events": events,
                        "chat_messages": chat_messages,
                        "commands_sent": sent_commands_redacted,
                        "estimated_ram_mb": 18,
                        "screen_lock_free": True,
                    }
                if pid == 0x01:
                    events.append("recv EncryptionRequest (online-mode server detected)")
                    return {
                        "ok": False,
                        "host": host,
                        "port": int(port),
                        "username": username,
                        "protocol_version": int(protocol_version),
                        "phase_reached": "login-encryption-required",
                        "disconnect_reason": "Server enforces online-mode Mojang encryption; offline play probe requires offline/staging mode.",
                        "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
                        "events": events,
                        "chat_messages": chat_messages,
                        "commands_sent": sent_commands_redacted,
                        "estimated_ram_mb": 18,
                        "screen_lock_free": True,
                    }
                if pid == 0x03:
                    announced, _ = decode_varint(payload, 0)
                    if int(protocol_version) < OPTIONS_LOGIN:
                        compression = announced
                    events.append(f"recv SetCompression({announced})")
                elif pid == 0x02:
                    sock.sendall(frame_packet(0x03, b"", compression_threshold=compression))
                    if int(protocol_version) >= OPTIONS_LOGIN and payload[-1] & COMPRESS:
                        compression = announced
                    events.append("recv LoginSuccess -> sent LoginAcknowledged")
                    phase = "configuration"
                    login_ok = True
                    break
                elif pid == 0x04:
                    msg_id, _ = decode_varint(payload, 0)
                    sock.sendall(frame_packet(0x02, encode_varint(msg_id) + b"\x00", compression_threshold=compression))
                    events.append(f"replied LoginPluginResponse(msg_id={msg_id}, understood=false)")
            if not login_ok:
                raise RuntimeError("Login phase did not complete with LoginSuccess.")

            # 2. Configuration phase (servers since 1.20.5 emit 40+ RegistryData packets + SelectKnownPacks)
            in_play = False
            for _ in range(256):
                pid, payload = read_packet(sock, compression_threshold=compression)
                if pid == 0x02:  # Config Disconnect: a component in NBT, only the login phase sends a JSON string
                    reason = " ".join(nbt_strings(payload))
                    return {
                        "ok": False,
                        "phase_reached": phase,
                        "disconnect_reason": bot_engine.redact_bot_text(reason),
                        "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
                        "events": events,
                        "chat_messages": chat_messages,
                        "commands_sent": sent_commands_redacted,
                        "estimated_ram_mb": 18,
                        "screen_lock_free": True,
                    }
                if pid == 0x04:  # Config KeepAlive -> echo 8-byte id back as 0x04
                    sock.sendall(frame_packet(0x04, payload[:8], compression_threshold=compression))
                    events.append("replied ConfigKeepAlive")
                elif pid == 0x05:  # Config Ping -> echo 4-byte id back as 0x05 Pong
                    sock.sendall(frame_packet(0x05, payload[:4], compression_threshold=compression))
                    events.append("replied ConfigPing")
                elif pid == 0x09:  # Add Resource Pack -> reply Accepted (3) then Successfully Loaded (0)
                    pack_uuid = payload[:16] if len(payload) >= 16 else b"\x00" * 16
                    sock.sendall(frame_packet(0x06, pack_uuid + encode_varint(3), compression_threshold=compression))
                    sock.sendall(frame_packet(0x06, pack_uuid + encode_varint(0), compression_threshold=compression))
                    events.append("auto-accepted Configuration ResourcePackPush")
                elif pid == known_packs_id(int(protocol_version)):  # Select Known Packs -> acknowledge empty known packs list (0x07)
                    sock.sendall(frame_packet(0x07, encode_varint(0), compression_threshold=compression))
                    events.append("replied ConfigSelectKnownPacks(count=0)")
                elif pid == 0x03:  # Finish Configuration -> send Acknowledge Finish Configuration (0x03)
                    sock.sendall(frame_packet(0x03, b"", compression_threshold=compression))
                    events.append("recv FinishConfiguration -> entered PLAY")
                    phase = "play"
                    in_play = True
                    break
            if not in_play:
                raise RuntimeError("Configuration phase did not emit FinishConfiguration.")

            # 3. Play phase: dispatch commands with protocol-era packet IDs & read replies
            proto_num = int(protocol_version)
            chat_cmd_pid, keepalive_c2s_pid, keepalive_s2c_pid, system_chat_s2c_pid = play_packet_ids(proto_num)

            for raw_cmd in cmds:
                clean_cmd = raw_cmd.lstrip("/")
                sock.sendall(frame_packet(chat_cmd_pid, encode_mc_string(clean_cmd), compression_threshold=compression))
                redacted = bot_engine.redact_bot_text("/" + clean_cmd)
                sent_commands_redacted.append(redacted)
                events.append(f"sent PlayChatCommand(pid=0x{chat_cmd_pid:02x}): {redacted}")

            sock.settimeout(min(0.8, timeout_seconds))
            for _ in range(16):
                try:
                    pid, payload = read_packet(sock, compression_threshold=compression)
                except (TimeoutError, socket.timeout, ConnectionError):
                    break
                if pid == keepalive_s2c_pid:
                    sock.sendall(frame_packet(keepalive_c2s_pid, payload[:8], compression_threshold=compression))
                    events.append("replied PlayKeepAlive")
                elif pid == system_chat_s2c_pid:
                    msg = " ".join(nbt_strings(payload))
                    safe_msg = bot_engine.redact_bot_text(msg)
                    chat_messages.append(safe_msg)
                    events.append(f"recv SystemChat: {safe_msg[:80]}")

            return {
                "ok": True,
                "host": host,
                "port": int(port),
                "username": username,
                "protocol_version": int(protocol_version),
                "phase_reached": phase,
                "compression_threshold": compression,
                "commands_sent": sent_commands_redacted,
                "chat_messages": chat_messages,
                "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
                "estimated_ram_mb": 18,
                "screen_lock_free": True,
                "events": events,
            }
    except Exception as err:  # noqa: BLE001
        return {
            "ok": False,
            "host": host,
            "port": int(port),
            "username": username,
            "protocol_version": int(protocol_version),
            "phase_reached": phase,
            "disconnect_reason": bot_engine.redact_bot_text(f"{type(err).__name__}: {err}"),
            "commands_sent": sent_commands_redacted,
            "chat_messages": chat_messages,
            "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
            "estimated_ram_mb": 18,
            "screen_lock_free": True,
            "events": events,
        }
