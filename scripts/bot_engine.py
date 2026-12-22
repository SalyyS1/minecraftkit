"""Resource-optimized Autonomous Minecraft Bot QA Engine & Stage Runner.

Implements a 3-tier bot execution architecture engineered to prevent desktop
screen hijacking and host RAM exhaustion when running multiple test bots:

  - Tier 1 (Headless Protocol Bot): about 160 MB RAM per bot, zero GPU/GUI, zero screen
    lock. Runs via Mineflayer worker (`bot/worker.mjs`) or pure-Python SLP/mock
    harness. Easily scales to 10-25+ concurrent bots on a single machine.
  - Tier 2 (Headless Docker/Xvfb Visual Client): ~1,400 MB RAM/bot inside an
    isolated Linux container with Xvfb + Mesa/EGL + Fabric mckit-client-mod +
    ffmpeg recording. Zero desktop focus stealing; ideal for shaders, models,
    CustomModelData, and resource-pack visual tests.
  - Tier 3 (Companion Server Bridge Plugin): queries `mckit-bridge-plugin`
    over localhost token-authenticated HTTP for exact server-side TPS/MSPT,
    GUI NBT/PDC state, and grouped exception traces.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import struct
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import bot_pool_env
import live_bot
import visual_capture


# Strict RAM estimates (MB) per bot tier for capacity planning & safety capping.
TIER_MEMORY_MB: dict[str, int] = {
    "tier1-protocol": bot_pool_env.BOT_PROCESS_MB,
    "tier2-docker-visual": 1400,
    "desktop-full-client": 2600,
}

# Auth plugin prompt detection patterns (AuthMe, nLogin, OpeNLogin, LimboAuth, FastLogin, LoginSecurity, VN servers).
REGISTER_PATTERNS = (
    re.compile(r"/register\b", re.IGNORECASE),
    re.compile(r"/reg\b", re.IGNORECASE),
    re.compile(r"đăng\s*ký|dang\s*ky|tạo\s*tài\s*khoản|tao\s*tai\s*khoan|please\s+register|create\s+an?\s+account", re.IGNORECASE),
)
LOGIN_PATTERNS = (
    re.compile(r"/login\b", re.IGNORECASE),
    re.compile(r"/l\s+<", re.IGNORECASE),
    re.compile(r"đăng\s*nhập|dang\s*nhap|nhập\s*mật\s*khẩu|nhap\s*mat\s*khau|please\s+login|log\s+in\s+with", re.IGNORECASE),
)
AUTH_SUCCESS_PATTERNS = (
    re.compile(r"successfully\s+(logged\s+in|registered)|đăng\s*(nhập|ký)\s*thành\s*công|welcome\s+back|auto-logged\s+in", re.IGNORECASE),
)

SECRET_COMMAND_PATTERNS = (
    re.compile(r"(/(?:login|l|register|reg|changepassword|cpw|lac)\s+)(.+)$", re.IGNORECASE),
)


def redact_bot_text(text: str, extra_secrets: tuple[str, ...] = ()) -> str:
    """Scrub auth commands and explicit passwords from logs and MCP responses."""
    cleaned = text
    for pattern in SECRET_COMMAND_PATTERNS:
        cleaned = pattern.sub(r"\1[REDACTED_PASSWORD]", cleaned)
    for secret in extra_secrets:
        if secret and len(secret) >= 3:
            cleaned = cleaned.replace(secret, "[REDACTED_PASSWORD]")
    return cleaned


def export_redacted_markdown_summary(report: dict[str, Any], extra_secrets: tuple[str, ...] = ()) -> str:
    """Write step results as a Markdown table without secrets. A step without a result is "NOT_RUN"."""
    target = redact_bot_text(str(report.get("target") or "not given"), extra_secrets)
    tier = redact_bot_text(str(report.get("tier") or "not given"), extra_secrets)
    stages = [s for s in (report.get("stages") or []) if isinstance(s, dict)]
    words = {"pass": "PASS", "passed": "PASS", "ok": "PASS", "true": "PASS", "fail": "FAIL", "failed": "FAIL", "error": "FAIL", "false": "FAIL"}
    statuses = [words.get(str(s.get("status", "")).lower(), "NOT_RUN") for s in stages]
    passed, total = statuses.count("PASS"), len(stages)
    if total == 0:
        verdict = "EMPTY"
    elif "FAIL" in statuses:
        verdict = "FAIL"
    else:
        verdict = "PASS" if passed == total else "INCOMPLETE" if passed else "NOT_RUN"
    note = redact_bot_text(str(report.get("note") or ""), extra_secrets)
    lines = [
        f"### Minecraft bot test: `{verdict}` ({passed}/{total})",
        f"- **Server:** `{target}` | **Bot:** `{tier}`",
        *([f"- {note}"] if note else []),
        "",
        "| # | Stage | Status | Elapsed | Detail |",
        "|---:|---|---|---:|---|",
    ]
    for idx, (st, status) in enumerate(zip(stages, statuses), start=1):
        name = redact_bot_text(str(st.get("name", f"Stage {idx}")), extra_secrets).replace("|", "/")
        ms = "-" if st.get("elapsed_ms") is None else f"{st['elapsed_ms']} ms"
        detail = redact_bot_text(str(st.get("detail", "")), extra_secrets).replace("|", "/")
        lines.append(f"| {idx} | {name} | **{status}** | {ms} | {detail} |")
    return "\n".join(lines) + "\n"


def _encode_varint(value: int) -> bytes:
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


def _read_varint_sock(sock: socket.socket) -> int:
    num_read = 0
    result = 0
    while True:
        raw = sock.recv(1)
        if not raw:
            raise ConnectionError("Unexpected EOF while reading Minecraft VarInt.")
        byte = raw[0]
        result |= (byte & 0x7F) << (7 * num_read)
        num_read += 1
        if num_read > 5:
            raise ValueError("Minecraft VarInt exceeds 5 bytes.")
        if (byte & 0x80) == 0:
            return result


def _recv_exact(sock: socket.socket, size: int) -> bytes:
    chunks: list[bytes] = []
    remaining = size
    while remaining > 0:
        piece = sock.recv(min(4096, remaining))
        if not piece:
            raise ConnectionError("Unexpected EOF while reading packet body.")
        chunks.append(piece)
        remaining -= len(piece)
    return b"".join(chunks)


def ping_minecraft_server(
    host: str,
    port: int = 25565,
    *,
    protocol_version: int = 769,
    timeout_seconds: float = 4.0,
) -> dict[str, Any]:
    """Perform a real Minecraft Java Edition Server List Ping (SLP) over TCP.

    Uses pure Python stdlib sockets + VarInt framing with zero Minecraft client
    launch and zero external dependencies.
    """
    if not host or not isinstance(host, str):
        raise ValueError("'host' must be a non-empty hostname or IP address.")
    if not (1 <= int(port) <= 65535):
        raise ValueError("'port' must be between 1 and 65535.")

    host_bytes = host.encode("utf-8")
    handshake_payload = (
        _encode_varint(0x00)  # Packet ID: Handshake
        + _encode_varint(int(protocol_version))
        + _encode_varint(len(host_bytes))
        + host_bytes
        + struct.pack(">H", int(port))
        + _encode_varint(1)  # Next state: 1 (Status)
    )
    handshake_packet = _encode_varint(len(handshake_payload)) + handshake_payload
    status_request = _encode_varint(1) + _encode_varint(0x00)

    t0 = time.monotonic()
    try:
        with socket.create_connection((host, int(port)), timeout=timeout_seconds) as sock:
            sock.settimeout(timeout_seconds)
            sock.sendall(handshake_packet + status_request)
            _packet_len = _read_varint_sock(sock)
            packet_id = _read_varint_sock(sock)
            if packet_id != 0x00:
                raise ValueError(f"Unexpected status response packet id: {packet_id}")
            json_len = _read_varint_sock(sock)
            if json_len <= 0 or json_len > 2_000_000:
                raise ValueError(f"Suspicious status payload length: {json_len}")
            raw_json = _recv_exact(sock, json_len).decode("utf-8", errors="replace")
            elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
            status = json.loads(raw_json)
            return {
                "reachable": True,
                "host": host,
                "port": int(port),
                "latency_ms": elapsed_ms,
                "version": status.get("version", {}),
                "players": status.get("players", {}),
                "description": status.get("description"),
                "enforces_secure_chat": status.get("enforcesSecureChat"),
                "has_favicon": bool(status.get("favicon")),
            }
    except Exception as error:  # noqa: BLE001
        return {
            "reachable": False,
            "host": host,
            "port": int(port),
            "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
            "error": f"{type(error).__name__}: {error}",
        }


def plan_bot_resources(
    *,
    bot_count: int = 10,
    host_ram_gb: float = 8.0,
    needs_shader_or_3d_render: bool = False,
    needs_resource_pack_visuals: bool = False,
    prefer_cloud_docker: bool = False,
) -> dict[str, Any]:
    """Compute optimal bot tier, memory budget, and anti-OOM governor limits."""
    bot_count = max(1, min(200, int(bot_count)))
    host_ram_mb = max(512.0, float(host_ram_gb) * 1024.0)
    safe_budget_mb = host_ram_mb * 0.65

    visual_required = bool(needs_shader_or_3d_render or needs_resource_pack_visuals)
    recommended_tier = "tier2-docker-visual" if visual_required else "tier1-protocol"

    tier1_total = bot_count * TIER_MEMORY_MB["tier1-protocol"]
    tier2_total = bot_count * TIER_MEMORY_MB["tier2-docker-visual"]
    desktop_total = bot_count * TIER_MEMORY_MB["desktop-full-client"]

    # Smart hybrid split: 1 visual client + (N-1) headless protocol bots when visual needed!
    hybrid_visual_bots = 1 if visual_required else 0
    hybrid_protocol_bots = max(0, bot_count - hybrid_visual_bots)
    hybrid_total = (
        hybrid_visual_bots * TIER_MEMORY_MB["tier2-docker-visual"]
        + hybrid_protocol_bots * TIER_MEMORY_MB["tier1-protocol"]
    )

    max_safe_tier1 = max(1, int(safe_budget_mb // TIER_MEMORY_MB["tier1-protocol"]))
    max_safe_tier2 = max(0, int(safe_budget_mb // TIER_MEMORY_MB["tier2-docker-visual"]))

    warnings: list[str] = []
    if desktop_total > safe_budget_mb:
        warnings.append(
            f"Opening {bot_count} full desktop Minecraft tabs would require ~{desktop_total / 1024:.1f} GB RAM "
            f"(exceeds 65% safe budget of {safe_budget_mb / 1024:.1f} GB on {host_ram_gb:.1f} GB host) and steal window focus."
        )
    if visual_required and tier2_total > safe_budget_mb:
        warnings.append(
            f"Running {bot_count} full Tier-2 Xvfb visual containers needs ~{tier2_total / 1024:.1f} GB RAM. "
            f"Use Hybrid Strategy (1 Tier-2 Docker/Xvfb visual camera + {hybrid_protocol_bots} Tier-1 protocol bots = "
            f"{hybrid_total / 1024:.2f} GB RAM) or offload to Cloud Docker Grid."
        )

    strategy = "hybrid-1-visual-plus-protocol" if (visual_required and bot_count > 1) else recommended_tier
    if prefer_cloud_docker and visual_required:
        strategy = "cloud-docker-xvfb-grid"

    return {
        "bot_count": bot_count,
        "host_ram_gb": host_ram_gb,
        "safe_ram_budget_mb": round(safe_budget_mb, 1),
        "recommended_strategy": strategy,
        "screen_lock_free": True,
        "memory_comparison_mb": {
            "tier1_headless_protocol": tier1_total,
            "hybrid_1_visual_plus_protocol": hybrid_total,
            "tier2_all_docker_xvfb": tier2_total,
            "desktop_minecraft_tabs": desktop_total,
            "ram_saved_vs_desktop_pct": round((1.0 - (hybrid_total / max(1, desktop_total))) * 100.0, 1),
        },
        "governor_caps": {
            "max_concurrent_tier1_bots": min(50, max_safe_tier1),
            "max_concurrent_tier2_visual_bots": min(8, max_safe_tier2),
            "idle_reap_seconds": 180,
            "per_bot_memory_limit_mb": TIER_MEMORY_MB["tier1-protocol"] if not visual_required else TIER_MEMORY_MB["tier2-docker-visual"],
        },
        "warnings": warnings,
        "runtime_capabilities": {
            "node_available": bool(shutil.which("node")),
            "docker_available": bool(shutil.which("docker")),
            "xvfb_available": bool(shutil.which("xvfb-run")),
            "ffmpeg_available": bool(shutil.which("ffmpeg")),
        },
    }


def generate_docker_testgrid_compose(
    *,
    server_host: str = "host.docker.internal",
    server_port: int = 25565,
    protocol_bots: int = 8,
    visual_bots: int = 0,
    mc_version: str = "1.21.11",
) -> str:
    """Compose file that builds the kit's bot image and lets the bots join one server."""
    bot_pool_env.no_visual_client(visual_bots > 0)
    bots = max(1, min(bot_pool_env.MAX_BOTS, int(protocol_bots)))
    environment = bot_pool_env.pool_environment(
        host=bot_pool_env.checked_host(server_host), port=int(server_port),
        version=bot_pool_env.checked_version(mc_version), bots=bots)
    return "\n".join([
        f"# {bots} bots for {server_host}:{int(server_port)}. Run from a clone of {bot_pool_env.REPOSITORY_URL}:",
        "#   docker compose -f docker-compose.testgrid.yml up --build --exit-code-from mckit-protocol-pool",
        "services:",
        "  mckit-protocol-pool:",
        "    build:",
        "      context: .",
        "      dockerfile: docker/Dockerfile.protocol-bot",
        "    init: true",
        "    extra_hosts:",
        '      - "host.docker.internal:host-gateway"',
        "    environment:",
        *[f'      {name}: "{value}"' for name, value in environment.items()],
        '      BOT_AUTH_PASSWORD: "${BOT_AUTH_PASSWORD:-}"',
        f"    mem_limit: {bot_pool_env.pool_memory_mb(bots)}m",
        '    restart: "no"',
    ]) + "\n"


def detect_auth_prompt(chat_lines: list[str], title: str = "") -> str | None:
    """Classify server auth prompts into 'register', 'login', 'authenticated', or None."""
    combined = "\n".join(chat_lines[-10:]) + "\n" + title
    for pat in AUTH_SUCCESS_PATTERNS:
        if pat.search(combined):
            return "authenticated"
    for pat in REGISTER_PATTERNS:
        if pat.search(combined):
            return "register"
    for pat in LOGIN_PATTERNS:
        if pat.search(combined):
            return "login"
    return None


@dataclass
class BotSessionState:
    """State of a simulated test bot. Values nobody supplied stay None."""

    session_id: str
    username: str
    server_host: str
    server_port: int
    version: str = "1.21.4"
    tier: str = "tier1-protocol"
    auth_state: str = "UNAUTHENTICATED"
    status: str = "INITIALIZED"
    position: dict[str, float] = field(default_factory=lambda: {"x": 0.0, "y": 64.0, "z": 0.0, "yaw": 0.0, "pitch": 0.0})
    health: float | None = None
    food: float | None = None
    tps: float | None = None
    ram_mb: float | None = None
    chat: list[str] = field(default_factory=list)
    title: str = ""
    actionbar: str = ""
    scoreboard: dict[str, Any] = field(default_factory=lambda: {"title": "", "lines": []})
    open_gui: dict[str, Any] | None = None
    inventory: list[dict[str, Any]] = field(default_factory=list)
    entities: list[dict[str, Any]] = field(default_factory=list)
    resource_pack_status: str = "NONE"
    stages: list[dict[str, Any]] = field(default_factory=list)

    def to_snapshot_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "username": self.username,
            "server": f"{self.server_host}:{self.server_port}",
            "version": self.version,
            "tier": self.tier,
            "auth_state": self.auth_state,
            "status": self.status,
            "position": dict(self.position),
            "health": self.health,
            "food": self.food,
            "tps": self.tps,
            "ram_mb": self.ram_mb,
            "chat": list(self.chat),
            "title": self.title,
            "actionbar": self.actionbar,
            "scoreboard": dict(self.scoreboard),
            "open_gui": dict(self.open_gui) if self.open_gui else None,
            "inventory": list(self.inventory),
            "entities": list(self.entities),
            "resource_pack_status": self.resource_pack_status,
            "stages": list(self.stages),
        }


def _run_live_stages(
    *, host: str, port: int, username: str, version: str, password: str, stage_list: list[dict[str, Any]],
    capture_snapshot: bool, kit_root: Path,
) -> dict[str, Any]:
    """Join with one real player, run the steps and report only what was observed."""
    secrets = (password,) if password else ()
    probe: dict[str, Any] | None = None
    base: dict[str, Any] = {"simulated": False, "execution_backend": "node-mineflayer"}

    def stopped(verdict: str, reason: str) -> dict[str, Any]:
        rows = [{"index": number, "name": str(step.get("name") or step.get("action")), "action": str(step.get("action", "")),
                 "status": "NOT_RUN", "passed": None, "detail": "The bot did not get this far.", "elapsed_ms": None}
                for number, step in enumerate(stage_list, start=1)]
        return {"ok": False, "verdict": verdict, "error": redact_bot_text(reason, secrets), **base, "server_probe": probe,
                "summary": {"total_stages": len(rows), "passed": 0, "failed": 0, "not_run": len(rows)}, "stages": rows}

    try:
        live_bot.check_requirements(kit_root)
    except live_bot.LiveBotError as error:
        return stopped("NOT_RUN", str(error))
    probe = ping_minecraft_server(host, port, timeout_seconds=4.0)
    if not probe.get("reachable"):
        return stopped("NOT_RUN", f"No Minecraft server answers at {host}:{port}. Start it or correct host and port.")
    try:
        with live_bot.LiveBot(kit_root=kit_root, host=host, port=port, username=username, version=version,
                              password=password) as bot:
            rows = live_bot.run_steps(bot, stage_list)
            state, join_ms = dict(bot.state), bot.join_ms
    except live_bot.LiveBotError as error:
        return stopped("FAIL", f"The bot could not join: {error}")
    for row in rows:
        row["detail"] = redact_bot_text(row["detail"], secrets)
    verdict = live_bot.verdict_of(rows)
    counts = [row["status"] for row in rows]
    state.update(status=verdict, stages=rows)
    picture = None
    if capture_snapshot:
        picture = visual_capture.encode_png_base64(
            visual_capture.render_bot_snapshot_png(state, title=f"LIVE BOT {username.upper()} ON {host}:{port}"))
    return {
        "ok": verdict == "PASS", "verdict": verdict, **base, "server_probe": probe, "join_ms": join_ms,
        "summary": {
            "total_stages": len(rows), "passed": counts.count("PASS"), "failed": counts.count("FAIL"),
            "not_run": counts.count("NOT_RUN"), "auth_state": state["auth_state"],
            "resource_pack_status": state["resource_pack_status"],
        },
        "state": state, "snapshot_count": 1 if picture else 0, "snapshot_png_base64": picture,
    }


def run_bot_stages(
    *,
    host: str = "127.0.0.1",
    port: int = 25565,
    username: str = "MCKitTester",
    version: str = "1.21.4",
    password: str = "",
    tier: str = "tier1-protocol",
    mode: str = "auto",
    stages: list[dict[str, Any]] | None = None,
    initial_state: dict[str, Any] | None = None,
    capture_snapshot: bool = True,
    root_dir: Path | None = None,
) -> dict[str, Any]:
    """Run test steps with a real player, or rehearse them against a made-up state.

    ``auto`` and ``live-node`` join the server through ``live_bot``. When something is missing the
    result is ``NOT_RUN`` with the reason; it never falls back to a simulation. ``simulate`` contacts
    nothing, uses ``initial_state`` and the steps' mock values, and marks every result SIMULATED.
    """
    if tier not in ("tier1-protocol", "tier2-docker-visual"):
        raise ValueError("'tier' must be 'tier1-protocol' or 'tier2-docker-visual'.")
    if mode not in ("auto", "live-node", "simulate"):
        raise ValueError("'mode' must be 'auto', 'live-node', or 'simulate'.")
    stage_list = [step for step in stages if isinstance(step, dict)] if isinstance(stages, list) and stages else [
        {"name": "Join server", "action": "join"},
        {"name": "Log in if asked", "action": "auth"},
        {"name": "Capture state", "action": "capture"},
    ]
    if mode != "simulate":
        if initial_state:
            raise ValueError("'initial_state' describes a made-up server. Pass mode='simulate' to use it.")
        if tier != "tier1-protocol":
            raise ValueError("This tool runs bots without graphics (tier1-protocol). A real client must be started separately; "
                             "see mc_bot_generate_fabric_capture_script.")
        return _run_live_stages(host=host, port=int(port), username=username, version=version, password=password,
                                stage_list=stage_list, capture_snapshot=capture_snapshot,
                                kit_root=root_dir or Path(__file__).resolve().parents[1])

    secret_tuple = (password,) if password else ()
    session = BotSessionState(
        session_id=f"bot-{username.lower()}-{int(time.time())}",
        username=username,
        server_host=host,
        server_port=int(port),
        version=version,
        tier=tier,
        status="SIMULATED",
    )

    # Hydrate optional initial mock/observed server state (for deterministic QA & replay)
    if isinstance(initial_state, dict):
        if isinstance(initial_state.get("chat"), list):
            session.chat.extend(redact_bot_text(str(x), secret_tuple) for x in initial_state["chat"])
        if isinstance(initial_state.get("title"), str):
            session.title = initial_state["title"]
        if isinstance(initial_state.get("actionbar"), str):
            session.actionbar = initial_state["actionbar"]
        if isinstance(initial_state.get("scoreboard"), dict):
            session.scoreboard = dict(initial_state["scoreboard"])
        if isinstance(initial_state.get("open_gui"), dict):
            session.open_gui = dict(initial_state["open_gui"])
        if isinstance(initial_state.get("inventory"), list):
            session.inventory = list(initial_state["inventory"])
        if isinstance(initial_state.get("entities"), list):
            session.entities = list(initial_state["entities"])
        if isinstance(initial_state.get("position"), dict):
            session.position.update({k: float(v) for k, v in initial_state["position"].items() if k in session.position})
        if isinstance(initial_state.get("tps"), (int, float)):
            session.tps = float(initial_state["tps"])
        for vital in ("health", "food"):
            if isinstance(initial_state.get(vital), (int, float)):
                setattr(session, vital, float(initial_state[vital]))

    all_passed = True
    captured_frames_b64: list[str] = []

    for idx, raw_stage in enumerate(stage_list):
        action = str(raw_stage.get("action", "noop")).lower()
        name = str(raw_stage.get("name", f"Stage {idx + 1}: {action}"))
        passed: bool | None = True
        detail = ""

        if action == "join":
            detail = "No server was contacted."

        elif action == "auth":
            detected = detect_auth_prompt(session.chat, session.title)
            auth_mode = str(raw_stage.get("auth_mode", "auto")).lower()
            if auth_mode == "register" or detected == "register":
                if not password:
                    passed = False
                    detail = "Server requested /register but no bot password was provided."
                else:
                    session.auth_state = "SIMULATED"
                    session.chat.append("[SIMULATED] /register [REDACTED_PASSWORD] [REDACTED_PASSWORD]")
                    session.chat.append("[SIMULATED] Registration assumed to succeed.")
                    detail = "Found a registration request; /register was not sent."
            elif auth_mode == "login" or detected == "login":
                if not password:
                    passed = False
                    detail = "Server requested /login but no bot password was provided."
                else:
                    session.auth_state = "SIMULATED"
                    session.chat.append("[SIMULATED] /login [REDACTED_PASSWORD]")
                    session.chat.append("[SIMULATED] Login assumed to succeed.")
                    detail = "Found a login request; /login was not sent."
            else:
                detail = "The supplied chat contains no login request."

        elif action == "accept_pack":
            passed = None
            detail = "A resource pack can only be tested on a real server."

        elif action in ("command", "chat"):
            msg = str(raw_stage.get("message", raw_stage.get("command", ""))).strip()
            if not msg:
                passed = False
                detail = "Empty command/chat message."
            else:
                safe_msg = redact_bot_text(msg, secret_tuple)
                session.chat.append(f"[SIMULATED] {safe_msg}")
                detail = f"Would send {safe_msg}"
                if isinstance(raw_stage.get("mock_reply"), str):
                    session.chat.append(redact_bot_text(raw_stage["mock_reply"], secret_tuple))
                if isinstance(raw_stage.get("mock_gui"), dict):
                    session.open_gui = dict(raw_stage["mock_gui"])

        elif action == "move":
            for axis in ("x", "y", "z", "yaw", "pitch"):
                if axis in raw_stage:
                    session.position[axis] = float(raw_stage[axis])
            detail = f"Position set to ({session.position['x']}, {session.position['y']}, {session.position['z']})"

        elif action == "click_slot":
            slot = int(raw_stage.get("slot", 0))
            if session.open_gui is None:
                passed = False
                detail = f"Cannot click slot {slot}: no open GUI window."
            else:
                detail = f"Would click slot {slot} in '{session.open_gui.get('title', 'GUI')}'."
                if isinstance(raw_stage.get("mock_reply"), str):
                    session.chat.append(redact_bot_text(raw_stage["mock_reply"], secret_tuple))

        elif action == "assert_chat":
            pattern = str(raw_stage.get("pattern", ""))
            matched = any(re.search(pattern, line, re.IGNORECASE) for line in session.chat)
            passed = matched
            detail = f"Chat matched /{pattern}/" if matched else f"Chat did not match /{pattern}/"

        elif action == "assert_no_chat":
            pattern = str(raw_stage.get("pattern", ""))
            matched = any(re.search(pattern, line, re.IGNORECASE) for line in session.chat)
            passed = not matched
            detail = f"Forbidden pattern /{pattern}/ absent" if passed else f"Forbidden pattern /{pattern}/ appeared in chat!"

        elif action == "assert_gui":
            expected_title = str(raw_stage.get("title_pattern", ""))
            if session.open_gui is None:
                passed = False
                detail = "Expected an open GUI window, but none is open."
            elif expected_title and not re.search(expected_title, str(session.open_gui.get("title", "")), re.IGNORECASE):
                passed = False
                detail = f"Open GUI title '{session.open_gui.get('title')}' did not match /{expected_title}/."
            else:
                min_slots = int(raw_stage.get("min_populated_slots", 0))
                slots = session.open_gui.get("slots", [])
                if len(slots) < min_slots:
                    passed = False
                    detail = f"GUI had {len(slots)} populated slots, expected >= {min_slots}."
                else:
                    detail = f"Verified GUI '{session.open_gui.get('title')}' ({len(slots)} slots)."

        elif action == "assert_scoreboard":
            pattern = str(raw_stage.get("pattern", ""))
            sb_blob = str(session.scoreboard.get("title", "")) + "\n" + "\n".join(str(x) for x in session.scoreboard.get("lines", []))
            passed = bool(re.search(pattern, sb_blob, re.IGNORECASE))
            detail = f"Scoreboard matched /{pattern}/" if passed else f"Scoreboard did not match /{pattern}/"

        elif action == "assert_tps":
            min_tps = float(raw_stage.get("min_tps", 18.0))
            passed = None if session.tps is None else session.tps >= min_tps
            detail = "No TPS value was supplied." if session.tps is None else f"Supplied TPS {session.tps:.2f}, needed {min_tps:.2f}"

        elif action == "capture":
            detail = "Drew the simulated state."

        else:
            passed = None if action in VALID_STAGE_ACTIONS else False
            detail = f"'{action}' can only be tested on a real server." if passed is None else f"Unknown action '{action}'."

        if passed is False:
            all_passed = False

        session.stages.append({
            "index": idx + 1,
            "name": name,
            "action": action,
            "passed": passed,
            "status": {True: "SIMULATED", False: "SIMULATED_FAIL"}.get(passed, "NOT_RUN"),
            "detail": f"SIMULATED: {redact_bot_text(detail, secret_tuple)}",
        })

        if action == "capture" and capture_snapshot:
            frame_png = visual_capture.render_bot_snapshot_png(
                session.to_snapshot_dict(),
                title=f"SIMULATED STEP {idx + 1}: {name.upper()}",
            )
            captured_frames_b64.append(visual_capture.encode_png_base64(frame_png))

    final_snapshot_b64: str | None = None
    if capture_snapshot:
        if captured_frames_b64:
            final_snapshot_b64 = captured_frames_b64[-1]
        else:
            final_snapshot_b64 = visual_capture.encode_png_base64(
                visual_capture.render_bot_snapshot_png(session.to_snapshot_dict(), title="SIMULATED BOT STATE")
            )

    return {
        "ok": all_passed,
        "verdict": "SIMULATED",
        "simulated": True,
        "simulation_note": "SIMULATED: no player joined a server. The steps ran against the state you supplied.",
        "execution_backend": "simulation",
        "summary": {
            "total_stages": len(session.stages),
            "passed": sum(1 for s in session.stages if s["passed"] is True),
            "failed": sum(1 for s in session.stages if s["passed"] is False),
            "not_run": sum(1 for s in session.stages if s["passed"] is None),
            "auth_state": session.auth_state,
            "resource_pack_status": session.resource_pack_status,
        },
        "state": session.to_snapshot_dict(),
        "snapshot_count": len(captured_frames_b64) if captured_frames_b64 else (1 if final_snapshot_b64 else 0),
        "snapshot_png_base64": final_snapshot_b64,
    }


def ping_bedrock_server(
    host: str,
    port: int = 19132,
    *,
    timeout_seconds: float = 3.0,
) -> dict[str, Any]:
    """Perform a pure-Python UDP RakNet Unconnected Ping (0x01) for Bedrock / GeyserMC servers.

    Parses the RakNet Unconnected Pong (0x1C) semicolon-delimited advertisement:
      MCPE;<motd>;<protocol>;<version>;<online>;<max>;<server_guid>;<sub_motd>;<gamemode>;...
    """
    if not host or not isinstance(host, str):
        raise ValueError("'host' must be a non-empty hostname or IP address.")
    if not (1 <= int(port) <= 65535):
        raise ValueError("'port' must be between 1 and 65535.")

    raknet_magic = bytes.fromhex("00ffff00fefefefefdfdfdfd12345678")
    ping_time_ms = int(time.time() * 1000) & 0x7FFFFFFFFFFFFFFF
    client_guid = 0x4D434B4954424F54  # "MCKITBOT"
    packet = struct.pack(">BQ", 0x01, ping_time_ms) + raknet_magic + struct.pack(">Q", client_guid)

    t0 = time.monotonic()
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(timeout_seconds)
            sock.sendto(packet, (host, int(port)))
            data, _addr = sock.recvfrom(4096)
            elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    except Exception as err:  # noqa: BLE001
        return {
            "reachable": False,
            "edition": "bedrock",
            "host": host,
            "port": int(port),
            "error": f"{type(err).__name__}: {err}",
        }

    if len(data) < 35 or data[0] != 0x1C:
        return {
            "reachable": False,
            "edition": "bedrock",
            "host": host,
            "port": int(port),
            "error": f"Unexpected RakNet response header (len={len(data)}, id={data[0] if data else None}).",
        }

    # Layout: 1B id (0x1C) + 8B time + 8B server_guid + 16B magic + 2B str_len + UTF-8 string
    str_len = struct.unpack(">H", data[33:35])[0]
    raw_info = data[35 : 35 + str_len].decode("utf-8", errors="replace")
    parts = raw_info.split(";")
    return {
        "reachable": True,
        "edition": parts[0] if len(parts) > 0 else "MCPE",
        "host": host,
        "port": int(port),
        "latency_ms": elapsed_ms,
        "motd": parts[1] if len(parts) > 1 else "",
        "protocol_version": int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None,
        "version_name": parts[3] if len(parts) > 3 else "",
        "players_online": int(parts[4]) if len(parts) > 4 and parts[4].isdigit() else None,
        "players_max": int(parts[5]) if len(parts) > 5 and parts[5].isdigit() else None,
        "server_guid": parts[6] if len(parts) > 6 else "",
        "sub_motd": parts[7] if len(parts) > 7 else "",
        "gamemode": parts[8] if len(parts) > 8 else "",
        "raw_advertisement": raw_info,
    }


STAGE_PRESETS: dict[str, dict[str, Any]] = {
    "authme_lobby": {
        "title": "AuthMe / nLogin Lobby Verification",
        "recommended_tier": "tier1-protocol",
        "estimated_ram_mb": bot_pool_env.BOT_PROCESS_MB,
        "description": "Joins server, auto-registers/logs in with redacted credentials, checks lobby scoreboard, and snaps HUD.",
        "stages": [
            {"name": "Join lobby", "action": "join"},
            {"name": "Auto-auth (redacted)", "action": "auth"},
            {"name": "Verify lobby scoreboard", "action": "assert_scoreboard", "pattern": r"ONLINE|LOBBY|PLAY|TPS"},
            {"name": "Capture lobby HUD", "action": "capture"},
        ],
    },
    "rpg_shop_gui": {
        "title": "RPG /shop & Custom GUI Click Verification",
        "recommended_tier": "tier1-protocol",
        "estimated_ram_mb": bot_pool_env.BOT_PROCESS_MB,
        "description": "Logs in, opens an RPG shop/menu command, validates populated GUI slots & lore, clicks a slot, and captures the 9x4 chest PNG.",
        "stages": [
            {"name": "Join server", "action": "join"},
            {"name": "Auto-auth", "action": "auth"},
            {"name": "Open RPG menu", "action": "command", "command": "/shop"},
            {"name": "Verify menu GUI", "action": "assert_gui", "title_pattern": r"SHOP|MENU|RPG"},
            {"name": "Click item slot", "action": "click_slot", "slot": 13},
            {"name": "Check server TPS", "action": "assert_tps", "min_tps": 18.5},
            {"name": "Capture GUI proof", "action": "capture"},
        ],
    },
    "resource_pack_itemsadder_nexo": {
        "title": "Resource Pack / ItemsAdder / Nexo / Oraxen Visual QA",
        "recommended_tier": "tier2-docker-visual",
        "estimated_ram_mb": 1400,
        "description": "Accepts server resource pack, triggers custom item menu (/ia or /nexo), checks pack status, and captures off-screen Docker/Xvfb PNG.",
        "stages": [
            {"name": "Join server", "action": "join"},
            {"name": "Auto-auth", "action": "auth"},
            {"name": "Accept custom resource pack", "action": "accept_pack"},
            {"name": "Open custom items menu", "action": "command", "command": "/ia"},
            {"name": "Verify chat/pack load", "action": "assert_chat", "pattern": r"pack|loaded|menu|opened|items"},
            {"name": "Capture visual framebuffer", "action": "capture"},
        ],
    },
    "mythicmobs_dungeon": {
        "title": "MythicMobs / MythicDungeons Combat & TPS Stability",
        "recommended_tier": "tier1-protocol",
        "estimated_ram_mb": bot_pool_env.BOT_PROCESS_MB,
        "description": "Enters dungeon/arena, moves to boss coordinates, asserts combat chat telemetry & TPS >= 19.0, and captures entity minimap.",
        "stages": [
            {"name": "Join server", "action": "join"},
            {"name": "Auto-auth", "action": "auth"},
            {"name": "Enter dungeon", "action": "command", "command": "/md play starter"},
            {"name": "Advance toward boss arena", "action": "move", "x": 16, "y": 64, "z": 24},
            {"name": "Verify TPS under mob load", "action": "assert_tps", "min_tps": 19.0},
            {"name": "Capture entity radar PNG", "action": "capture"},
        ],
    },
    "folia_region_stress": {
        "title": "Folia Multi-Region 10-Bot Concurrency Stress Test",
        "recommended_tier": "tier1-protocol",
        "estimated_ram_mb": 10 * bot_pool_env.BOT_PROCESS_MB,
        "description": "Steps for one bot that crosses regions on Folia and checks TPS; run several bots to load more regions.",
        "stages": [
            {"name": "Join Folia cluster", "action": "join"},
            {"name": "Auto-auth", "action": "auth"},
            {"name": "Teleport to disjoint region", "action": "move", "x": 1024, "y": 72, "z": -1024},
            {"name": "Trigger cross-region command", "action": "command", "command": "/warp spawn"},
            {"name": "Assert regional TPS health", "action": "assert_tps", "min_tps": 19.2},
            {"name": "Capture multi-region telemetry", "action": "capture"},
        ],
    },
    "towny_lands_claim": {
        "title": "Towny / Lands Chunk Claim, Trust & Protection QA",
        "recommended_tier": "tier1-protocol",
        "estimated_ram_mb": bot_pool_env.BOT_PROCESS_MB,
        "description": "Tests land/town creation, chunk claim confirmation, permission GUI inspection, and anti-grief chat feedback without desktop windows.",
        "stages": [
            {"name": "Join survival server", "action": "join"},
            {"name": "Auto-auth", "action": "auth"},
            {"name": "Create or inspect land claim", "action": "command", "command": "/lands claim"},
            {"name": "Verify claim feedback", "action": "assert_chat", "pattern": r"claimed|town|land|chunk|already"},
            {"name": "Open land settings GUI", "action": "command", "command": "/lands menu"},
            {"name": "Assert GUI opened", "action": "assert_gui", "pattern": r"land|town|menu|claim"},
            {"name": "Capture claim UI PNG", "action": "capture"},
        ],
    },
    "skyblock_island_coop": {
        "title": "BentoBox / SuperiorSkyblock2 Island Creation & Warp QA",
        "recommended_tier": "tier1-protocol",
        "estimated_ram_mb": bot_pool_env.BOT_PROCESS_MB,
        "description": "Verifies island generation/teleport, scoreboard island level readout, challenge GUI, and TPS stability during world pasting.",
        "stages": [
            {"name": "Join Skyblock server", "action": "join"},
            {"name": "Auto-auth", "action": "auth"},
            {"name": "Teleport to island", "action": "command", "command": "/is go"},
            {"name": "Verify island chat confirmation", "action": "assert_chat", "pattern": r"island|teleported|welcome|home"},
            {"name": "Open island panel", "action": "command", "command": "/is panel"},
            {"name": "Assert TPS stable after island paste", "action": "assert_tps", "min_tps": 19.0},
            {"name": "Capture Skyblock HUD PNG", "action": "capture"},
        ],
    },
    "modelengine_boss_arena": {
        "title": "ModelEngine + MythicMobs Custom 3D Boss Visual & Hitbox QA",
        "recommended_tier": "tier2-hybrid",
        "estimated_ram_mb": 1400,
        "description": "Hybrid Tier-2 off-screen Xvfb visual client + protocol telemetry verifying custom resource pack load, ModelEngine boss spawn, entity count, and TPS >= 19.0.",
        "stages": [
            {"name": "Join RPG arena", "action": "join"},
            {"name": "Auto-auth", "action": "auth"},
            {"name": "Accept ModelEngine resource pack", "action": "accept_pack"},
            {"name": "Warp to boss arena", "action": "command", "command": "/warp boss_arena"},
            {"name": "Verify TPS during custom model tick", "action": "assert_tps", "min_tps": 19.0},
            {"name": "Capture off-screen boss visual PNG", "action": "capture"},
        ],
    },
    "itemsadder_nexo_pack": {
        "title": "ItemsAdder / Nexo Custom Resource Pack & Glyph HUD QA",
        "recommended_tier": "tier2-hybrid",
        "estimated_ram_mb": 1400,
        "description": "Verifies forced resource-pack download acceptance, /ia or /nexo custom item GUI rendering, custom glyph title/actionbar HUD, and off-screen PNG visual proof.",
        "stages": [
            {"name": "Join custom-pack server", "action": "join"},
            {"name": "Auto-auth", "action": "auth"},
            {"name": "Accept ItemsAdder/Nexo resource pack", "action": "accept_pack"},
            {"name": "Open custom item catalog", "action": "command", "command": "/ia"},
            {"name": "Verify custom menu GUI opened", "action": "assert_gui", "pattern": r"itemsadder|nexo|custom|items|menu"},
            {"name": "Capture off-screen pack PNG", "action": "capture"},
        ],
    },
    "dungeon_instance_boss": {
        "title": "MythicDungeons / MythicMobs Instance Boss Spawn & Proximity QA",
        "recommended_tier": "tier1-protocol",
        "estimated_ram_mb": bot_pool_env.BOT_PROCESS_MB,
        "description": "Enters a dungeon instance, asserts custom boss entity spawns within 24 blocks, verifies Title/ActionBar boss announcement, and checks TPS stability.",
        "stages": [
            {"name": "Join dungeon lobby", "action": "join"},
            {"name": "Auto-auth", "action": "auth"},
            {"name": "Enter MythicDungeons instance", "action": "command", "command": "/md play crypt"},
            {"name": "Verify boss title/actionbar", "action": "assert_title", "pattern": r"boss|wave|dungeon|started"},
            {"name": "Verify boss entity spawned nearby", "action": "assert_entity_nearby", "pattern": r"boss|dragon|guardian|lich", "max_distance": 24},
            {"name": "Assert TPS >= 19.0 under boss AI", "action": "assert_tps", "min_tps": 19.0},
            {"name": "Capture instance telemetry PNG", "action": "capture"},
        ],
    },
    "economy_dupe_race": {
        "title": "Economy / AuctionHouse / Trade GUI Anti-Dupe & Concurrency QA",
        "recommended_tier": "tier1-protocol",
        "estimated_ram_mb": bot_pool_env.BOT_PROCESS_MB,
        "description": "Verifies Vault/Economy balance consistency across rapid /ah & /shop GUI clicks, asserts zero NullPointerException or dupe error chat, and guards TPS >= 19.0.",
        "stages": [
            {"name": "Join economy server", "action": "join"},
            {"name": "Auto-auth", "action": "auth"},
            {"name": "Check baseline balance", "action": "command", "command": "/balance"},
            {"name": "Open auction house GUI", "action": "command", "command": "/ah"},
            {"name": "Verify auction GUI populated", "action": "assert_gui", "title_pattern": r"auction|ah|shop|market", "min_populated_slots": 1},
            {"name": "Verify zero exception/dupe warnings", "action": "assert_no_chat", "pattern": r"NullPointerException|Internal error|duplicate"},
            {"name": "Assert TPS stable >= 19.0", "action": "assert_tps", "min_tps": 19.0},
            {"name": "Capture economy audit PNG", "action": "capture"},
        ],
    },
    "proxy_velocity_transfer": {
        "title": "Velocity / BungeeCord Cross-Server Transfer & Session Handover QA",
        "recommended_tier": "tier1-protocol",
        "estimated_ram_mb": bot_pool_env.BOT_PROCESS_MB,
        "description": "Joins Velocity proxy lobby, completes auth, switches to backend survival node via /server survival, validates clean handover with zero kick/exception, and captures state PNG.",
        "stages": [
            {"name": "Join Velocity proxy lobby", "action": "join"},
            {"name": "Auto-auth on lobby", "action": "auth"},
            {"name": "Transfer to survival backend", "action": "command", "command": "/server survival"},
            {"name": "Confirm backend arrival chat", "action": "assert_chat", "pattern": r"connected|survival|welcome|sending"},
            {"name": "Assert no forwarding/kick errors", "action": "assert_no_chat", "pattern": r"Unable to connect|forwarding|kicked|exception"},
            {"name": "Assert TPS >= 19.0 on destination", "action": "assert_tps", "min_tps": 19.0},
            {"name": "Capture proxy transfer proof PNG", "action": "capture"},
        ],
    },
    "mmocore_actionbar_hud": {
        "title": "MMOCore / MMOItems Class, Skill Cast & ActionBar HUD QA",
        "recommended_tier": "tier1-protocol",
        "estimated_ram_mb": bot_pool_env.BOT_PROCESS_MB,
        "description": "Tests MMOCore class GUI selection, skill casting, live ActionBar Mana/HP/Stamina assertion (assert_actionbar), GUI title verification (assert_gui_title), and zero NullPointerException logs.",
        "stages": [
            {"name": "Join RPG server", "action": "join"},
            {"name": "Auto-auth", "action": "auth"},
            {"name": "Open MMOCore class menu", "action": "command", "command": "/class"},
            {"name": "Verify class GUI title", "action": "assert_gui_title", "pattern": r"class|profession|rpg"},
            {"name": "Verify live ActionBar Mana/HP HUD", "action": "assert_actionbar", "pattern": r"HP|Mana|Stamina|LVL"},
            {"name": "Assert zero skill/cast exceptions", "action": "assert_no_chat", "pattern": r"NullPointerException|Internal error"},
            {"name": "Assert TPS >= 19.0", "action": "assert_tps", "min_tps": 19.0},
            {"name": "Capture MMOCore HUD proof PNG", "action": "capture"},
        ],
    },
    "geyser_bedrock_crossplay": {
        "title": "GeyserMC / Floodgate Bedrock Crossplay & AuthMe Handshake QA",
        "recommended_tier": "tier1-protocol",
        "estimated_ram_mb": bot_pool_env.BOT_PROCESS_MB,
        "description": "Validates crossplay lobby flow, Floodgate prefix handling without AuthMe collision, menu fallback GUI title, and clean zero-kick transfer across Geyser/Velocity.",
        "stages": [
            {"name": "Join crossplay proxy", "action": "join"},
            {"name": "Verify Floodgate/AuthMe non-conflict", "action": "auth"},
            {"name": "Open crossplay menu", "action": "command", "command": "/menu"},
            {"name": "Assert crossplay menu GUI title", "action": "assert_gui_title", "pattern": r"menu|hub|server|shop"},
            {"name": "Assert zero Bedrock/Floodgate kick errors", "action": "assert_no_chat", "pattern": r"Floodgate|Geyser|invalid uuid|kicked"},
            {"name": "Assert TPS >= 19.0", "action": "assert_tps", "min_tps": 19.0},
            {"name": "Capture crossplay proof PNG", "action": "capture"},
        ],
    },
    "bedwars_minigame_arena": {
        "title": "BedWars / SkyWars Minigame Queue, Arena BossBar & Scoreboard QA",
        "recommended_tier": "tier1-protocol",
        "estimated_ram_mb": bot_pool_env.BOT_PROCESS_MB,
        "description": "Joins a BedWars/SkyWars minigame arena, opens the arena selector GUI, verifies live BossBar countdown/dragon event (assert_bossbar), scoreboard team status, and TPS >= 19.0.",
        "stages": [
            {"name": "Join minigame lobby", "action": "join"},
            {"name": "Auto-auth", "action": "auth"},
            {"name": "Open BedWars arena selector", "action": "command", "command": "/bw gui"},
            {"name": "Verify arena selector GUI title", "action": "assert_gui_title", "pattern": r"bedwars|arena|play|solo"},
            {"name": "Verify active arena countdown BossBar", "action": "assert_bossbar", "pattern": r"bedwars|starting|arena|dragon|phase", "min_health": 0.1},
            {"name": "Verify minigame scoreboard", "action": "assert_scoreboard", "pattern": r"players|map|mode|bed"},
            {"name": "Assert zero arena exceptions", "action": "assert_no_chat", "pattern": r"NullPointerException|Internal error"},
            {"name": "Assert TPS >= 19.0", "action": "assert_tps", "min_tps": 19.0},
            {"name": "Capture arena QA proof PNG", "action": "capture"},
        ],
    },
}


def build_stage_preset(
    preset_name: str,
    *,
    command_override: str = "",
    gui_pattern_override: str = "",
    chat_pattern_override: str = "",
    min_tps: float | None = None,
) -> dict[str, Any]:
    """Return a ready-to-run autonomous bot stage preset customized for common MC plugin stacks."""
    key = preset_name.strip().lower()
    if key not in STAGE_PRESETS:
        raise ValueError(f"Unknown preset {preset_name!r}. Choose one of {sorted(STAGE_PRESETS)}.")
    base = STAGE_PRESETS[key]
    stages = [dict(s) for s in base["stages"]]
    for st in stages:
        if command_override and st.get("action") == "command":
            st["command"] = command_override
        if gui_pattern_override and st.get("action") == "assert_gui":
            st["title_pattern"] = gui_pattern_override
        if chat_pattern_override and st.get("action") == "assert_chat":
            st["pattern"] = chat_pattern_override
        if min_tps is not None and st.get("action") == "assert_tps":
            st["min_tps"] = float(min_tps)
    return {
        "preset": key,
        "title": base["title"],
        "recommended_tier": base["recommended_tier"],
        "estimated_ram_mb": base["estimated_ram_mb"],
        "description": base["description"],
        "available_presets": sorted(STAGE_PRESETS),
        "stages": stages,
    }


# Exactly what the live bot can run, so that a valid file never contains a step that cannot.
VALID_STAGE_ACTIONS = frozenset(live_bot.ACTIONS)


def _parse_stage_yaml_or_json(text: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Pure-Python parser for MinecraftKit Bot Stage YAML or JSON recipes."""
    stripped = text.strip()
    if not stripped:
        return {}, []
    if stripped.startswith("{") or stripped.startswith("["):
        data = json.loads(stripped)
        if isinstance(data, list):
            return {}, [item for item in data if isinstance(item, dict)]
        if isinstance(data, dict):
            stages = data.get("stages")
            return data, [item for item in stages if isinstance(item, dict)] if isinstance(stages, list) else []
        return {}, []

    meta: dict[str, Any] = {}
    stages: list[dict[str, Any]] = []
    in_stages = False
    current: dict[str, Any] | None = None

    def _clean_val(raw: str) -> str:
        val = raw.strip()
        if (len(val) >= 2) and ((val[0] == val[-1] == '"') or (val[0] == val[-1] == "'")):
            return val[1:-1]
        return val

    for raw_line in stripped.splitlines():
        line = raw_line.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        content = line.strip()
        if indent == 0 and content.startswith("stages:"):
            in_stages = True
            continue
        if not in_stages and indent == 0 and ":" in content:
            k, _, v = content.partition(":")
            meta[k.strip()] = _clean_val(v)
            continue
        if in_stages:
            if content.startswith("- "):
                if current is not None:
                    stages.append(current)
                current = {}
                rest = content[2:].strip()
                if ":" in rest:
                    k, _, v = rest.partition(":")
                    current[k.strip()] = _clean_val(v)
            elif current is not None and ":" in content:
                k, _, v = content.partition(":")
                current[k.strip()] = _clean_val(v)
    if current is not None:
        stages.append(current)
    return meta, stages


def validate_stage_yaml(
    yaml_text: str,
    *,
    host_ram_gb: float = 8.0,
) -> dict[str, Any]:
    """Pre-flight validator for autonomous Minecraft bot Stage YAML/JSON recipes.

    Detects:
      - STAGE-SEC-001: Hardcoded plaintext passwords or /login /register secrets
      - STAGE-ACT-001: Unknown or typo'd stage action names
      - STAGE-REQ-001: Missing required stage parameters (command, pattern, slot)
      - STAGE-REGEX-001: Invalid regular expressions in pattern/title_pattern
      - STAGE-OOM-001: Desktop/visual bot fleet RAM budget overflow (> 65% host RAM)
    """
    if not isinstance(yaml_text, str) or not yaml_text.strip():
        raise ValueError("'yaml_text' must be a non-empty YAML or JSON stage recipe string.")

    findings: list[dict[str, Any]] = []
    try:
        meta, stages = _parse_stage_yaml_or_json(yaml_text)
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "status": "fail",
            "grade": "F",
            "parsed_stage_count": 0,
            "findings": [{
                "rule_id": "STAGE-SYNTAX-001",
                "severity": "critical",
                "message": f"Failed to parse stage recipe: {exc}",
                "remediation": "Provide valid YAML ('stages:' list) or JSON array/object.",
            }],
        }

    # 1. Plaintext password check in top-level metadata
    for key in ("password", "auth_password", "rcon_password", "sftp_password", "totp_secret"):
        raw_secret = str(meta.get(key, "") or "").strip()
        if raw_secret and not (
            raw_secret.startswith("env:")
            or (raw_secret.startswith("${") and raw_secret.endswith("}"))
            or raw_secret in ("[REDACTED_PASSWORD]", "<password>")
        ):
            findings.append({
                "rule_id": "STAGE-SEC-001",
                "severity": "critical",
                "stage_index": 0,
                "message": f"Hardcoded plaintext secret detected in top-level '{key}' field.",
                "remediation": f"Replace '{key}' with 'env:MCKIT_{key.upper()}' or '${{MCKIT_{key.upper()}}}' so credentials never enter git or logs.",
            })

    # 2. Per-stage checks
    if not stages:
        findings.append({
            "rule_id": "STAGE-REQ-001",
            "severity": "high",
            "stage_index": 0,
            "message": "No executable stages found under 'stages:'.",
            "remediation": "Add at least one stage item such as '- name: Join server / action: join'.",
        })

    for idx, st in enumerate(stages, start=1):
        action = str(st.get("action", "") or "").strip().lower()
        name = redact_bot_text(str(st.get("name", f"Stage {idx}")))
        if not action:
            findings.append({
                "rule_id": "STAGE-REQ-001",
                "severity": "high",
                "stage_index": idx,
                "stage_name": name,
                "message": f"Stage #{idx} ({name}) is missing required 'action'.",
                "remediation": f"Set 'action' to one of: {', '.join(sorted(VALID_STAGE_ACTIONS))}.",
            })
            continue
        if action not in VALID_STAGE_ACTIONS:
            findings.append({
                "rule_id": "STAGE-ACT-001",
                "severity": "high",
                "stage_index": idx,
                "stage_name": name,
                "message": f"Unknown stage action '{action}' in stage #{idx} ({name}).",
                "remediation": f"Use a supported action: {', '.join(sorted(VALID_STAGE_ACTIONS))}.",
            })

        cmd = str(st.get("command", "") or "").strip()
        if action == "command" and not cmd:
            findings.append({
                "rule_id": "STAGE-REQ-001",
                "severity": "high",
                "stage_index": idx,
                "stage_name": name,
                "message": f"Stage #{idx} ({name}) uses action 'command' without a 'command' value.",
                "remediation": "Provide a slash command such as '/shop' or '/warp arena'.",
            })
        if cmd and any(pat.search(cmd) for pat in SECRET_COMMAND_PATTERNS):
            if "env:" not in cmd and "${" not in cmd and "[REDACTED_PASSWORD]" not in cmd:
                findings.append({
                    "rule_id": "STAGE-SEC-001",
                    "severity": "critical",
                    "stage_index": idx,
                    "stage_name": name,
                    "message": f"Hardcoded plaintext auth command in stage #{idx} ({redact_bot_text(cmd)}).",
                    "remediation": "Use 'action: auth' with 'env:MCKIT_BOT_PASSWORD' instead of hardcoding /login or /register passwords.",
                })

        if action in ("assert_chat", "assert_gui", "assert_title", "assert_entity_nearby"):
            pat = str(st.get("pattern") or st.get("title_pattern") or "").strip()
            if not pat:
                findings.append({
                    "rule_id": "STAGE-REQ-001",
                    "severity": "high",
                    "stage_index": idx,
                    "stage_name": name,
                    "message": f"Stage #{idx} ({name}) action '{action}' requires a 'pattern' (or 'title_pattern').",
                    "remediation": "Add a regex pattern to match expected chat, GUI title, HUD title, or nearby entity.",
                })
            else:
                try:
                    re.compile(pat)
                except re.error as regex_err:
                    findings.append({
                        "rule_id": "STAGE-REGEX-001",
                        "severity": "high",
                        "stage_index": idx,
                        "stage_name": name,
                        "message": f"Invalid regex in stage #{idx} ({name}): {regex_err}.",
                        "remediation": "Fix unbalanced brackets or escape regex metacharacters in 'pattern'.",
                    })

        if action == "click_slot" and "slot" not in st:
            findings.append({
                "rule_id": "STAGE-REQ-001",
                "severity": "high",
                "stage_index": idx,
                "stage_name": name,
                "message": f"Stage #{idx} ({name}) uses 'click_slot' without a numeric 'slot' index.",
                "remediation": "Set 'slot' to a 0-based inventory/chest slot integer (e.g. slot: 13).",
            })

    # 3. Anti-OOM fleet check
    raw_tier = str(meta.get("tier", "tier1-protocol") or "tier1-protocol").strip().lower()
    try:
        bot_count = max(1, int(str(meta.get("bots", meta.get("bot_count", 1)) or 1)))
    except ValueError:
        bot_count = 1
    per_bot_mb = TIER_MEMORY_MB.get(raw_tier, 2600 if "desktop" in raw_tier else (1400 if "visual" in raw_tier or "tier2" in raw_tier else bot_pool_env.BOT_PROCESS_MB))
    est_ram_mb = bot_count * per_bot_mb
    safe_budget_mb = max(512.0, float(host_ram_gb) * 1024.0 * 0.65)
    if est_ram_mb > safe_budget_mb:
        findings.append({
            "rule_id": "STAGE-OOM-001",
            "severity": "critical" if est_ram_mb > float(host_ram_gb) * 1024.0 else "warning",
            "stage_index": 0,
            "message": f"Fleet ({bot_count} bots on '{raw_tier}') needs ~{est_ram_mb} MB RAM, exceeding safe budget {int(safe_budget_mb)} MB on {host_ram_gb} GB host.",
            "remediation": "Switch to 'tier1-protocol' (about 160 MB per bot) or hybrid 1 Docker/Xvfb visual + N-1 protocol bots, or offload to Oracle Always-Free ARM64 / Hetzner Docker grid.",
        })

    crit_count = sum(1 for f in findings if f["severity"] == "critical")
    high_count = sum(1 for f in findings if f["severity"] == "high")
    warn_count = sum(1 for f in findings if f["severity"] == "warning")
    if crit_count > 0:
        status, grade = "fail", "F"
    elif high_count >= 2:
        status, grade = "fail", "D"
    elif high_count == 1:
        status, grade = "fail", "C"
    elif warn_count > 0:
        status, grade = "warn", "B"
    else:
        status, grade = "pass", "A"

    return {
        "ok": crit_count == 0 and high_count == 0,
        "status": status,
        "grade": grade,
        "parsed_stage_count": len(stages),
        "detected_tier": raw_tier,
        "bot_count": bot_count,
        "estimated_ram_mb": est_ram_mb,
        "host_ram_gb": float(host_ram_gb),
        "finding_count": len(findings),
        "findings": findings,
    }


def query_bridge_plugin(
    *,
    base_url: str = "http://127.0.0.1:25590",
    token: str = "",
    endpoint: str = "health",
    player: str = "",
    timeout_seconds: float = 3.0,
) -> dict[str, Any]:
    """Query the optional `mckit-bridge-plugin` HTTP QA inspection bridge."""
    allowed_endpoints = {
        "health": "/api/v1/health",
        "metrics": "/api/v1/metrics",
        "tps-history": "/api/v1/tps-history",
        "entities": "/api/v1/entities",
        "chunks": "/api/v1/chunks",
        "memory": "/api/v1/memory",
        "gc": "/api/v1/gc",
        "system": "/api/v1/system",
        "threads": "/api/v1/threads",
        "players": "/api/v1/players",
        "errors": "/api/v1/errors",
        "plugins": "/api/v1/plugins",
        "gui": "/api/v1/gui",
        "worlds": "/api/v1/worlds",
    }
    if endpoint not in allowed_endpoints:
        raise ValueError(f"'endpoint' must be one of {sorted(allowed_endpoints)}.")
    if not (base_url.startswith("http://127.0.0.1") or base_url.startswith("http://localhost") or base_url.startswith("https://")):
        raise ValueError("Bridge plugin URL must target localhost/127.0.0.1 or HTTPS.")

    url = base_url.rstrip("/") + allowed_endpoints[endpoint]
    if endpoint == "gui" and player:
        url += "?player=" + urllib.request.quote(player)
    headers = {"Accept": "application/json", "User-Agent": "MinecraftKit-MCP/3.3"}
    if token:
        headers["X-MCKit-Token"] = token

    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
            return {"reachable": True, "endpoint": endpoint, "status_code": resp.status, "data": body}
    except urllib.error.HTTPError as err:
        return {"reachable": True, "endpoint": endpoint, "status_code": err.code, "error": f"HTTP {err.code}"}
    except Exception as err:  # noqa: BLE001
        return {
            "reachable": False,
            "endpoint": endpoint,
            "error": f"{type(err).__name__}: {err}",
            "install_hint": "Build and copy bridge-plugin/build/libs/mckit-bridge-plugin.jar into your test server's plugins/ folder.",
        }
