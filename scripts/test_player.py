"""A second player for tests: joins, stays, can be killed and comes back. Plain Python, no installation, no window.

Usage: python test_player.py stay NAME [--server localhost[:25565]] [--count 3] [--respawn [SECONDS]] [--say TEXT] [--for 60]
       python test_player.py packets REPORT.json VERSION PROTOCOL        for maintainers: the packet numbers of one more version

Without --for it stays until Ctrl+C or a terminate signal. Every event is one line: joined, place, health, chat, death,
respawn. The exit code is 0 when every player joined and stayed to the end, otherwise 1.

For test servers of Minecraft 1.21.11, 26.3 and 26.4.1 with online-mode=false, on this computer or in the local network. The
player asks the server for its version and speaks that one. It answers like a client that stands still: it has no gravity, is
not pushed by hits and draws nothing. How something LOOKS needs a real client.

In a test:  with test_player.join("Bob", "127.0.0.1:25565") as bob: bob.command("/menu"); bob.wait("window", "Menu"); bob.click("Shop")

A finished server with accounts, whitelist and phones is tried on a copy:  server_setup.py visit FOLDER
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import select
import signal
import socket
import struct
import sys
import threading
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bot_engine  # noqa: E402
import mc_proto_client as proto  # noqa: E402

LOCAL_NETS = [ipaddress.ip_network(n) for n in ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "::1/128", "fc00::/7", "fe80::/10")]
JOIN_SECONDS = 30       # longer than this for a login means that something hangs
SILENCE_SECONDS = 40    # the server sends a keep alive every 15 s; after this long it is frozen or gone
PASSWORD_COMMANDS = {"login", "l", "log", "register", "reg", "changepassword", "changepass"}
THROTTLE_SECONDS = 4.2  # Bukkit lets one address join every 4 s; this computer itself is exempt
TICK = .05


# ---------------------------------------------------------------- versions
PHASES, packets, versions = proto.PHASES, proto.packets, proto.versions


def write_packets(report: Path, version: str, protocol: int) -> Path:
    """The report is written by the official server:  java -DbundlerMainClass=net.minecraft.data.Main -jar server.jar --reports"""
    raw = json.loads(report.read_text(encoding="utf-8"))
    out: dict = {"minecraft": version, "protocol": protocol, "note": "From the packet report of the official server. A packet's number is its place in the list, counted from 0. in: from the server, out: to it."}
    for phase in PHASES:
        out[phase] = {}
        for way, side in (("in", "clientbound"), ("out", "serverbound")):
            names = sorted(raw[phase][side], key=lambda n: raw[phase][side][n]["protocol_id"])
            if [raw[phase][side][n]["protocol_id"] for n in names] != list(range(len(names))):
                raise ValueError(f"{phase} {side}: the numbers have a gap, so a list cannot hold them")
            out[phase][way] = [n.removeprefix("minecraft:") for n in names]
    file = proto.DATA / f"packets-{version}.json"
    lists = json.dumps(out, indent=1).replace("\n   ", " ").replace("\n  ]", " ]")          # one line per list
    file.write_text(lists + "\n", encoding="utf-8")
    return file


PROTOCOL, PACKETS = packets("1.21.11")["protocol"], {phase: packets("1.21.11")[phase] for phase in PHASES}


def version_of(server: str, address: str | None = None) -> str:
    """The version a server speaks, asked like the server list does. -1 is no version, so translators such as ViaVersion do not answer with ours."""
    host, port = split_server(server)
    answer = bot_engine.ping_minecraft_server(address or local_address(host, port), port, protocol_version=-1)
    if not answer["reachable"]:
        raise ConnectionError(answer["error"].split(": ", 1)[-1])
    number, name = answer["version"].get("protocol"), answer["version"].get("name", "?")
    found = next((v for v in versions() if packets(v)["protocol"] == number), None)
    if not found:
        raise ValueError(f"the server says it is {name} (protocol {number}). Test players speak {', '.join(versions())}")
    return found


# ---------------------------------------------------------------- addresses and names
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


def letters(text: str) -> str:
    """For comparing names: small letters without accents and colour codes."""
    text = unicodedata.normalize("NFD", re.sub("§.", "", text).lower().replace("đ", "d"))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def block(x: int, y: int, z: int) -> bytes:
    return struct.pack(">Q", (x & 0x3FFFFFF) << 38 | (z & 0x3FFFFFF) << 12 | y & 0xFFF)


# ---------------------------------------------------------------- the player
class Player:
    """One connection. `step` reads what is there and answers; nothing here waits for the server."""

    def __init__(self, name: str, host: str, port: int, address: str, *, version: str | None = None, respawn: float | None = None, say: list[str] | None = None, tell=print, all_lines: bool = False) -> None:
        self.name, self.host, self.port, self.address = name, host, port, address
        self.version = version or version_of(f"[{host}]:{port}" if ":" in host else f"{host}:{port}", address)
        self.packets = packets(self.version)
        self.respawn_after, self.say, self.tell, self.all_lines = respawn, list(say or []), tell, all_lines
        self.reader, self.phase = proto.PacketReader(), "login"
        self.place, self.look = (0.0, 0.0, 0.0), (0.0, 0.0)
        self.health: float | None = None
        self.entity, self.deaths, self.respawns, self.clicks = 0, 0, 0, 0
        self.window: int | None = None                         # number of the open chest window
        self.state, self.places, self.unread = 0, [], ""       # what lies in it, and why the reading of it stopped
        self.seen: list[tuple[float, str, str]] = []           # (seconds, what, words): everything this player was told or shown
        self.secrets: tuple[str, ...] = ()
        self.broken: OSError | None = None
        self.dead, self.joined, self.arrived, self.over = False, False, False, ""
        self.told = False                                      # the place, since the last end of a tick
        self.respawn_at = self.say_at = self.crowd = None
        self.threshold = -1                                    # compression that was announced but does not count yet
        self.started = self.heard = self.moved = self.ticked = time.monotonic()
        self.sock = socket.create_connection((address, port), timeout=5)
        self.sock.sendall(proto.frame_packet(0x00, proto.encode_varint(self.packets["protocol"]) + proto.encode_mc_string(host) + struct.pack(">H", port) + proto.encode_varint(2)))
        self.send("hello", proto.encode_mc_string(name) + proto.offline_player_uuid(name).bytes)

    # ------------------------------------------------------------ sending
    def send(self, packet: str, payload: bytes = b"") -> None:
        if packet == "client_tick_end":
            self.told = False
        elif packet.startswith("move_player") and self.packets["protocol"] >= 777:
            if self.told:                                      # since 26.3 a server throws out who tells his place twice in one tick
                return
            self.told = True
        try:
            self.sock.sendall(proto.frame_packet(self.packets[self.phase]["out"][packet], payload, compression_threshold=self.reader.compression))
        except OSError as error:
            self.broken = error                                # a kick may already lie in the bytes that were read: say that first

    def line(self, text: str) -> None:
        self.tell(f"{self.name}: {' '.join(bot_engine.redact_bot_text(text, self.secrets).split())}")

    def note(self, what: str, text: str = "", tell: bool = False) -> None:
        """Remembers what the player was shown, for `wait`. Chat is always told, windows and titles only when somebody asked for all lines."""
        self.seen.append((round(time.monotonic() - self.started, 2), what, text))
        if tell or self.all_lines:
            self.line(f"{what}: {text}")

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

    # ------------------------------------------------------------ hands
    def command(self, text: str) -> None:
        self.speak("/" + text.removeprefix("/"))

    def punch(self) -> None:
        """The arm swings. The packet got another name and no hand in 26.1."""
        self.send("punch") if "punch" in self.packets["play"]["out"] else self.send("swing", b"\x00")

    def attack(self, entity: int) -> None:
        number = proto.encode_varint(entity)
        self.send("attack", number) if "attack" in self.packets["play"]["out"] else self.send("interact", number + b"\x01\x00")
        self.punch()

    def interact(self, entity: int, sneaking: bool = False) -> None:
        """A right click on an entity."""
        number = proto.encode_varint(entity)
        if "attack" in self.packets["play"]["out"]:            # entity, main hand, middle of it, sneaking
            self.send("interact", number + b"\x00\x00" + bytes([sneaking]))
        else:                                                  # an old client sends two: at a place, then without one
            self.send("interact", number + b"\x02" + struct.pack(">fff", 0, .5, 0) + b"\x00" + bytes([sneaking]))
            self.send("interact", number + b"\x00\x00" + bytes([sneaking]))

    def use(self) -> None:
        """A right click into the air with what is in the hand."""
        self.clicks += 1
        self.send("use_item", b"\x00" + proto.encode_varint(self.clicks) + struct.pack(">ff", *self.look))

    def use_on(self, x: int, y: int, z: int, side: int = 1) -> None:
        """A right click on a block: opens it or places what is in the hand. side: 0 below, 1 above, 2 north, 3 south, 4 west, 5 east."""
        self.clicks += 1
        self.send("use_item_on", b"\x00" + block(x, y, z) + bytes([side]) + struct.pack(">fff", .5, .5, .5) + b"\x00\x00" + proto.encode_varint(self.clicks))
        self.punch()

    def dig(self, x: int, y: int, z: int, seconds: float = 0) -> None:
        """Breaks a block. seconds: as long as a real player needs with this tool; the server refuses a faster hand. 0 for creative mode."""
        done = 3 if self.packets["protocol"] >= 777 else 2     # since 26.3 "turn" stands before "stop" and "done"
        for action in (0, done) if seconds else (0,):          # begin, done
            self.clicks += 1
            self.send("player_action", bytes([action]) + block(x, y, z) + b"\x01" + proto.encode_varint(self.clicks))
            self.punch()
            if action == 0 and seconds:
                time.sleep(seconds)

    def sneak(self, on: bool = True) -> None:
        self.send("player_input", bytes([32 if on else 0]))

    def slot(self, number: int) -> None:
        self.send("set_carried_item", struct.pack(">h", number))

    def close_window(self) -> None:
        if self.window is not None:
            self.send("container_close", proto.encode_varint(self.window))
            self.window, self.places = None, []

    def buttons(self) -> dict[int, str]:
        """{place: name} of the things in the open window, without the player's own bag."""
        return {k: thing["name"] for k, thing in enumerate(self.places[:-36]) if thing} if self.window is not None else {}

    def click(self, what: str | int, right: bool = False, seconds: float = 3) -> int:
        """A click on a place of the open window, by its number or by a part of its name; accents and capitals do not matter. Waits until
        the window has come. ValueError says what is there instead."""
        until, there = time.monotonic() + seconds, {}
        while True:
            there = self.buttons()
            place = what if isinstance(what, int) else next((k for match in (str.__eq__, str.__contains__) for k, name in there.items() if match(letters(name), letters(what))), None)
            if self.window is not None and place is not None and self.places:
                break
            if self.over or time.monotonic() >= until:
                if self.window is None:
                    raise ValueError(f"no window is open, so {what!r} cannot be clicked")
                names = ", ".join(f"{name or 'without a name'} ({k})" for k, name in there.items()) or "nothing"
                raise ValueError(f"nothing is named {what!r} here. There is: {names}" + (f". Not all could be read: {self.unread}" if self.unread else ""))
            time.sleep(TICK)
        # window, its state, place, left or right, mode: a plain click, no places that changed here, nothing on the cursor
        self.send("container_click", proto.encode_varint(self.window) + proto.encode_varint(self.state) + struct.pack(">hb", place, int(right)) + b"\x00\x00\x00")
        return place

    def wait(self, what: str = "", words: str = "", seconds: float = 5, since: int = 0) -> str | None:
        """The words of the first thing seen that fits: what is chat, action bar, title, subtitle, window, dialog, death ...; words is a search pattern. For a player in a Crowd."""
        until = time.monotonic() + seconds
        while True:
            for _, kind, text in self.seen[since:]:
                if what in ("", kind) and re.search(words, text, re.I):
                    return text
            if self.over or time.monotonic() >= until:
                return None
            time.sleep(TICK)

    # ------------------------------------------------------------ the end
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

    def leave(self) -> None:
        """Ends the connection on purpose; a crowd that was made for this player alone ends with it."""
        self.over = self.over or "left"
        self.close()
        if self.crowd and self.crowd.players == [self]:
            self.crowd.close()

    def __enter__(self) -> Player:
        return self

    def __exit__(self, *_) -> None:
        self.leave()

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
                    self.receive(self.packets[self.phase]["in"].get(packet[0]), packet[1])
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
        if now >= self.ticked:                                 # a client says this 20 times a second, not once per packet
            self.ticked = max(self.ticked + TICK, now)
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
        answer = getattr(self, f"on_{packet}", None)           # what has no answer here is of no interest to somebody who only stands there
        if answer:
            answer(data)

    def on_login_disconnect(self, data: bytes) -> None:
        self.finish(f"refused: {proto.decode_mc_string(data)[0]}")

    def on_disconnect(self, data: bytes) -> None:
        why = " ".join(proto.nbt_strings(data))
        if why.endswith("disconnect.flying"): why += ". This player does not fall: put it on the ground, or set allow-flight=true on the test server"
        self.finish(f"kicked: {why}")

    def on_hello(self, data: bytes) -> None:
        self.finish("the server checks accounts. A test server needs online-mode=false in server.properties")

    on_key = on_hello                                          # its name since 26.4

    def on_transfer(self, data: bytes) -> None:
        self.finish("the server wants to send this player to another server; test players stay on the one you named")

    def on_login_compression(self, data: bytes) -> None:
        self.reader.compression = proto.decode_varint(data)[0]

    def on_setup_compression(self, data: bytes) -> None:
        """Since 26.4 this only announces the limit. It counts after a packet with options was acknowledged."""
        self.threshold = proto.decode_varint(data)[0]

    def on_apply_options(self, data: bytes) -> None:
        self.send("options_applied")
        self.options(data[0])

    def options(self, flags: int) -> None:
        if flags & proto.ENCRYPT:
            self.finish("the server wants an encrypted connection. A test server needs online-mode=false in server.properties")
        if flags & proto.COMPRESS:
            self.reader.compression = self.threshold

    def on_custom_query(self, data: bytes) -> None:
        self.send("custom_query_answer", proto.encode_varint(proto.decode_varint(data)[0]) + b"\x00")

    def on_cookie_request(self, data: bytes) -> None:
        self.send("cookie_response", proto.encode_mc_string(proto.decode_mc_string(data)[0]) + b"\x00")

    def on_login_finished(self, data: bytes) -> None:
        self.send("login_acknowledged")                        # still with the old settings
        if "options_applied" in self.packets["login"]["out"]:
            self.options(data[-1])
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
        where_now = struct.pack(">dddff", *new) if self.packets["protocol"] >= 777 else b""       # since 26.3 the answer repeats the place
        self.send("accept_teleportation", proto.encode_varint(ticket) + where_now)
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
            self.seen.append((round(time.monotonic() - self.started, 2), "death", text))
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
            self.note("action bar" if data[-1] else "chat", text, tell=True)

    def on_disguised_chat(self, data: bytes) -> None:
        self.note("chat", " ".join(proto.nbt_strings(data)), tell=True)

    def on_player_chat(self, data: bytes) -> None:
        _, at = proto.decode_varint(data)                      # number, sender, index, signature or not, text, time and salt
        _, at = proto.decode_varint(data, at + 16)
        text, at = proto.decode_mc_string(data, at + 1 + 256 * data[at])
        seen, at = proto.decode_varint(data, at + 16)
        who = ""
        if seen == 0 and data[at:at + 2] == b"\0\0":           # no quoted messages, no second text, no filter: the name comes after the chat type
            _, at = proto.decode_varint(data, at + 2)
            who = " ".join(proto.nbt_strings(data[at:]))
        elif seen == 0 and data[at] == 1:                      # a plugin wrote another text, which is what people read
            text = " ".join(proto.nbt_strings(data[at + 1:])) or text
        self.note("chat", f"{f'<{who}> ' if who else ''}{text}", tell=True)

    # ------------------------------------------------------------ what a screen would show
    def on_set_title_text(self, data: bytes) -> None:
        self.note("title", " ".join(proto.nbt_strings(data)))

    def on_set_subtitle_text(self, data: bytes) -> None:
        self.note("subtitle", " ".join(proto.nbt_strings(data)))

    def on_set_action_bar_text(self, data: bytes) -> None:
        self.note("action bar", " ".join(proto.nbt_strings(data)))

    def on_open_screen(self, data: bytes) -> None:
        window, at = proto.decode_varint(data)
        _, at = proto.decode_varint(data, at)
        self.places, self.unread, self.window = [], "", window
        self.note("window", " ".join(proto.nbt_strings(data[at:])))

    def on_container_set_content(self, data: bytes) -> None:
        window, state, places, unread = proto.read_window(data)
        if window == self.window:
            self.state, self.places, self.unread = state, places, unread

    def on_container_set_slot(self, data: bytes) -> None:
        window, at = proto.decode_varint(data)
        state, at = proto.decode_varint(data, at)
        place = struct.unpack_from(">h", data, at)[0]
        if window == self.window and 0 <= place < len(self.places):
            self.state = state
            try:
                self.places[place] = proto.read_item(data, at + 2)[0]
            except (ValueError, IndexError) as error:
                self.places[place], self.unread = None, f"place {place}: {error}"

    def on_container_close(self, data: bytes) -> None:
        self.window, self.places = None, []
        self.note("window closed")

    def on_show_dialog(self, data: bytes) -> None:             # in the world a number comes first: 0 means that the dialog itself follows
        inside = data[1:] if self.phase == "play" and data[:1] == b"\0" else data if self.phase != "play" else b""
        self.note("dialog", " ".join(proto.nbt_strings(inside)) or "one of the server's registry")

    def on_clear_dialog(self, data: bytes) -> None:
        self.note("dialog closed")


# ---------------------------------------------------------------- several players for a test
class Crowd:
    """Players of one server that a thread of its own keeps answering, so that a test can do something else meanwhile."""

    def __init__(self, server: str = "localhost:25565", version: str | None = None, tell=lambda text: None) -> None:
        self.host, self.port = split_server(server)
        self.address, self.tell, self.players, self.ended = local_address(self.host, self.port), tell, [], False
        self.version = version or version_of(server, self.address)
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self) -> None:
        while not self.ended:
            here = [p for p in list(self.players) if not p.over]
            try:
                ready = select.select([p.sock for p in here], [], [], .02)[0] if here else time.sleep(.02) or []
            except (OSError, ValueError):                      # one of them left in this moment
                continue
            for p in here:
                if not p.over:
                    p.step(p.sock in ready)

    def join(self, name: str, seconds: float = JOIN_SECONDS, **more) -> Player:
        """The player, in the world. ValueError with the reason when the server does not let it in."""
        player = Player(names(name, 1)[0], self.host, self.port, self.address, version=self.version, **{"tell": self.tell, "respawn": .5, **more})
        player.crowd = self
        self.players.append(player)
        until = time.monotonic() + seconds
        while not player.joined and not player.over and time.monotonic() < until:
            time.sleep(TICK)
        if not player.joined:
            raise ValueError(f"{name} did not get in: {player.over or f'nothing happened for {seconds:.0f} s'}")
        return player

    def close(self) -> None:
        self.ended = True
        if threading.current_thread() is not self.thread:
            self.thread.join(2)
        for p in self.players:
            if not p.over:
                p.over = "left"
                p.close()

    def __enter__(self) -> Crowd:
        return self

    def __exit__(self, *_) -> None:
        self.close()


def join(name: str, server: str = "localhost:25565", version: str | None = None, seconds: float = JOIN_SECONDS, **more) -> Player:
    """One player that is in the world and keeps answering until leave(). Works with `with`."""
    crowd = Crowd(server, version)
    try:
        return crowd.join(name, seconds, **more)
    except BaseException:
        crowd.close()
        raise


# ---------------------------------------------------------------- command line
def stay(args: argparse.Namespace) -> int:
    host, port = split_server(args.server)
    address = local_address(host, port)
    pause = .3 if ipaddress.ip_address(address.split("%")[0]).is_loopback else THROTTLE_SECONDS
    start = time.monotonic()
    waiting, players, failed, version = names(args.name, args.count), [], 0, args.minecraft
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
                version = version or version_of(args.server, address)
                players.append(Player(name, host, port, address, version=version, respawn=args.respawn, say=args.say, tell=tell, all_lines=args.all))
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
    p.add_argument("--minecraft", choices=versions(), help="version to speak; without it the server is asked")
    p.add_argument("--all", action="store_true", help="also tell of titles, windows and dialogs")
    p = sub.add_parser("packets", help="for maintainers: write data/packets-VERSION.json from the report of the official server")
    p.add_argument("report", type=Path)
    p.add_argument("version")
    p.add_argument("protocol", type=int)
    args = parser.parse_args(argv)
    try:
        if args.command == "packets":
            print(write_packets(args.report, args.version, args.protocol))
            return 0
        return stay(args)
    except ValueError as error:
        print(f"test_player: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
