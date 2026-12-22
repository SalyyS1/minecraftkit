#!/usr/bin/env python3
"""Call every MCP tool of the kit once (or more) and report which ones a stranger can rely on.

The script starts ``scripts/mcp_server.py`` as a child process, exactly as an MCP client would,
inside a throw-away workspace: HOME, the temp folder and the working directory all point into it,
and proxies point at a closed port so that nothing reaches the internet. Remote tools are aimed at
127.0.0.1 on a port with no listener, or use their dry-run mode.

Each call gets one result:

* ``ok``           the tool returned a normal result
* ``clean error``  the tool refused with a short message a person can act on
* ``crash``        raw Python exception text, a traceback, a dead server or broken JSON
* ``timeout``      no answer within the limit

A call that was expected to work but returned an error, output over 100 KB, stray text on the
protocol stream, other people's home paths in the output, and files written outside the workspace are
reported as problems. The exit code is 1 when there is any problem.

Examples::

    python3 scripts/tool_smoke.py                      # everything
    python3 scripts/tool_smoke.py --fast               # leave out the slow model generators
    python3 scripts/tool_smoke.py --tool mc_search_api # one tool
    python3 scripts/tool_smoke.py --all-presets        # also build every model, sprite and UI preset
    sudo python3 scripts/tool_smoke.py --unprivileged  # copy the kit to /var/tmp, run as nobody

Only the Python standard library is needed. The studio tools need numpy, pillow and pyyaml;
without them they must say so, and that counts as a clean error.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import queue
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
import zlib
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from tool_groups import SUPERSEDED

KIT_ROOT = Path(__file__).resolve().parents[1]
MAX_OUTPUT_BYTES = 100_000
MAX_ERROR_CHARS = 1_500
DEFAULT_TIMEOUT = 180.0
NOBODY_ID = 65534

OK = "ok"
CLEAN_ERROR = "clean error"
CRASH = "crash"
TIMEOUT = "timeout"

RAW_EXCEPTION = re.compile(
    r"Traceback \(most recent call last\)"
    r"|\b(?:TypeError|AttributeError|KeyError|IndexError|NameError|UnboundLocalError|ZeroDivisionError"
    r"|RecursionError|AssertionError|ModuleNotFoundError|ImportError|UnicodeDecodeError|FileNotFoundError"
    r"|PermissionError|NotADirectoryError|IsADirectoryError|FileExistsError|OSError|JSONDecodeError"
    r"|BadZipFile|BadGzipFile|UnidentifiedImageError|CalledProcessError|error): "
    r"|\[Errno \d+\]|\[WinError \d+\]"
)
HOME_PATH = re.compile(r"(?<![\w.~-])(?:/root|/home/[^/\s\"']+|/Users/[^/\s\"']+)/[^\s\"',]*")


# --------------------------------------------------------------------------- fixtures


def _nbt_string(value: str) -> bytes:
    raw = value.encode("utf-8")
    return struct.pack(">H", len(raw)) + raw


def _nbt_tag(tag_id: int, name: str, payload: bytes) -> bytes:
    return bytes([tag_id]) + _nbt_string(name) + payload


def _chunk_nbt() -> bytes:
    palette_entry = _nbt_tag(8, "Name", _nbt_string("minecraft:stone")) + b"\x00"
    palette = _nbt_tag(9, "palette", b"\x0a" + struct.pack(">i", 1) + palette_entry)
    section = _nbt_tag(1, "Y", b"\x00") + _nbt_tag(10, "block_states", palette + b"\x00") + b"\x00"
    body = (
        _nbt_tag(3, "DataVersion", struct.pack(">i", 4189))
        + _nbt_tag(3, "xPos", struct.pack(">i", 0))
        + _nbt_tag(3, "yPos", struct.pack(">i", -4))
        + _nbt_tag(3, "zPos", struct.pack(">i", 0))
        + _nbt_tag(8, "Status", _nbt_string("minecraft:full"))
        + _nbt_tag(9, "sections", b"\x0a" + struct.pack(">i", 1) + section)
        + _nbt_tag(9, "block_entities", b"\x0a" + struct.pack(">i", 0))
        + b"\x00"
    )
    return _nbt_tag(10, "", body)


def _region_file() -> bytes:
    compressed = zlib.compress(_chunk_nbt())
    payload = struct.pack(">IB", len(compressed) + 1, 2) + compressed
    payload += b"\x00" * (-len(payload) % 4096)
    header = struct.pack(">I", (2 << 8) | (len(payload) // 4096)).ljust(4096, b"\x00")
    return header + struct.pack(">I", 1_700_000_000).ljust(4096, b"\x00") + payload


def _png(width: int, height: int, rgba: bytes = b"\xf2\x9b\xb2\xff") -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\x00" + rgba * width for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def _class_file() -> bytes:
    name, parent = b"demo/Main", b"java/lang/Object"
    pool = (
        b"\x07\x00\x02"
        + b"\x01" + struct.pack(">H", len(name)) + name
        + b"\x07\x00\x04"
        + b"\x01" + struct.pack(">H", len(parent)) + parent
    )
    return struct.pack(">IHHH", 0xCAFEBABE, 0, 65, 5) + pool + struct.pack(">HHHHHHH", 0x21, 1, 3, 0, 0, 0, 0)


BBMODEL = {
    "meta": {"format_version": "4.10", "model_format": "free", "box_uv": False},
    "name": "crate",
    "resolution": {"width": 16, "height": 16},
    "elements": [
        {
            "name": "body", "type": "cube", "uuid": "11111111-1111-4111-8111-111111111111",
            "from": [-4, 0, -4], "to": [4, 8, 4], "origin": [0, 0, 0], "rotation": [0, 0, 0],
            "faces": {side: {"uv": [0, 0, 8, 8], "texture": 0}
                      for side in ("north", "east", "south", "west", "up", "down")},
        }
    ],
    "outliner": [
        {
            "name": "root", "uuid": "22222222-2222-4222-8222-222222222222", "origin": [0, 0, 0],
            "children": ["11111111-1111-4111-8111-111111111111"],
        }
    ],
    "textures": [],
    "animations": [],
}

PLUGIN_YML = "name: Demo\nversion: 1.0.0\nmain: demo.Main\napi-version: '1.21'\nfolia-supported: true\n"


def build_fixtures(folder: Path) -> dict[str, str]:
    """Write the small input files the calls need; return their absolute paths by name."""
    import base64

    folder.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {name: folder / name for name in ("pack", "datapack", "world", "plugins", "sprites")}
    for path in paths.values():
        path.mkdir()

    pack = paths["pack"]
    for name, payload in {
        "pack.mcmeta": {"pack": {"pack_format": 46, "description": "Smoke pack"}},
        "assets/smoke/items/petal.json": {"model": {"type": "minecraft:model", "model": "smoke:item/petal"}},
        "assets/smoke/models/item/petal.json": {
            "parent": "minecraft:item/generated", "textures": {"layer0": "smoke:item/petal"},
        },
    }.items():
        target = pack / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload), encoding="utf-8")
    (pack / "assets/smoke/textures/item").mkdir(parents=True)
    (pack / "assets/smoke/textures/item/petal.png").write_bytes(_png(16, 16))

    datapack = paths["datapack"]
    (datapack / "data/smoke/function").mkdir(parents=True)
    (datapack / "pack.mcmeta").write_text(
        json.dumps({"pack": {"pack_format": 61, "description": "Smoke data"}}), encoding="utf-8")
    (datapack / "data/smoke/function/hello.mcfunction").write_text("say hello\n", encoding="utf-8")

    world = paths["world"]
    (world / "region").mkdir()
    (world / "region/r.0.0.mca").write_bytes(_region_file())
    level = gzip.compress(_nbt_tag(10, "", _nbt_tag(10, "Data", b"\x00") + b"\x00"))
    (world / "level.dat").write_bytes(level)
    (world / "level.dat_old").write_bytes(level)
    paths["region"] = world / "region/r.0.0.mca"

    for key, file_name, extra in (
        ("plugin_jar", "Demo-1.0.0.jar", {"plugin.yml": PLUGIN_YML}),
        ("mod_jar", "smoke-mod.jar", {"fabric.mod.json": json.dumps({
            "schemaVersion": 1, "id": "smoke", "version": "1.0.0", "environment": "*",
            "entrypoints": {"main": ["demo.Main"]}, "depends": {"minecraft": "1.21.11"},
        })}),
    ):
        jar = (paths["plugins"] if key == "plugin_jar" else folder) / file_name
        with zipfile.ZipFile(jar, "w") as archive:
            for entry, text in extra.items():
                archive.writestr(entry, text)
            archive.writestr("demo/Main.class", _class_file())
        paths[key] = jar

    model = json.loads(json.dumps(BBMODEL))
    texture = _png(16, 16)
    model["textures"] = [{
        "name": "crate.png", "id": "0", "uuid": "33333333-3333-4333-8333-333333333333", "width": 16, "height": 16,
        "uv_width": 16, "uv_height": 16,
        "source": "data:image/png;base64," + base64.b64encode(texture).decode("ascii"),
    }]
    paths["bbmodel"] = folder / "crate.bbmodel"
    paths["bbmodel"].write_text(json.dumps(model), encoding="utf-8")
    paths["sheet_png"] = paths["sprites"] / "petal.png"
    paths["sheet_png"].write_bytes(_png(16, 32))
    paths["sheet_mcmeta"] = paths["sprites"] / "petal.png.mcmeta"
    paths["sheet_mcmeta"].write_text(json.dumps({"animation": {"frametime": 4}}), encoding="utf-8")
    paths["sheet_json"] = paths["sprites"] / "petal.json"
    paths["sheet_json"].write_text(json.dumps({
        "frames": [
            {"filename": f"petal {i}.aseprite", "frame": {"x": 0, "y": 16 * i, "w": 16, "h": 16},
             "rotated": False, "trimmed": False, "spriteSourceSize": {"x": 0, "y": 0, "w": 16, "h": 16},
             "sourceSize": {"w": 16, "h": 16}, "duration": 200} for i in range(2)
        ],
        "meta": {"app": "https://www.aseprite.org/", "image": "petal.png", "format": "RGBA8888",
                 "size": {"w": 16, "h": 32}, "scale": "1", "frameTags": []},
    }), encoding="utf-8")
    paths["server_log"] = folder / "latest.log"
    paths["server_log"].write_text(
        "[12:00:00] [Server thread/INFO]: Starting minecraft server version 1.21.11\n"
        "[12:00:09] [Server thread/WARN]: Can't keep up! Is the server overloaded? Running 2500ms or 50 ticks behind\n",
        encoding="utf-8")
    paths["backups"] = folder / "backups"
    paths["backups"].mkdir()
    with zipfile.ZipFile(paths["backups"] / "world.zip", "w") as archive:
        archive.writestr("level.dat", os.urandom(4096))
    paths["server_root"] = folder / "server"
    (paths["server_root"] / "plugins/Nexo").mkdir(parents=True)
    return {name: str(path) for name, path in paths.items()}


def closed_port() -> int:
    """Return a local TCP port that nothing listens on."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


# --------------------------------------------------------------------------- cases


@dataclass
class Context:
    """Shared state for building call arguments."""

    files: dict[str, str]
    out: Path
    port: int
    answers: dict[str, Any] = field(default_factory=dict)

    def out_path(self, name: str) -> str:
        return str(self.out / name)

    def session_id(self) -> str:
        started = self.answers.get("mc_bot_session_start") or {}
        found = started.get("session_id") or (started.get("session") or {}).get("session_id")
        return str(found or "missing-session")


@dataclass
class Case:
    """One call: how to build its arguments and what a healthy kit answers."""

    build: Callable[[Context], dict[str, Any]]
    expect: str = OK  # OK, CLEAN_ERROR, or "any" when an optional program decides
    label: str = "basic"
    slow: bool = False
    needs_python: tuple[str, ...] = ()


def _args(**values: Any) -> Callable[[Context], dict[str, Any]]:
    return lambda _context: dict(values)


STAGES = [
    {"name": "Join", "action": "join", "status": "PASS", "elapsed_ms": 40},
    {"name": "Open shop", "action": "command", "command": "/shop", "status": "PASS", "elapsed_ms": 55,
     "mock_gui": {"title": "Petal Shop", "slots": [{"slot": 0, "name": "Petal", "count": 1}]}},
    {"name": "Check shop", "action": "assert_gui", "title_pattern": "Petal Shop", "status": "PASS", "elapsed_ms": 5},
]
BOT_STATE = {
    "username": "SmokeBot", "health": 20, "food": 20, "tps": 20.0, "chat": ["Welcome"],
    "open_gui": {"title": "Petal Shop", "slots": [{"slot": 0, "name": "Petal", "count": 1}]},
}
JAVA_SOURCE = """class Shop implements Listener {
  @EventHandler public void onClick(InventoryClickEvent event) {
    Bukkit.getScheduler().runTask(plugin, () -> event.getWhoClicked().teleport(spawn));
  }
}"""
SPRITE_SPEC = {
    "width": 4, "height": 4, "palette": {"p": "#F29BB2"}, "layers": ["main"], "durations_ms": 100,
    "draw": [{"layer": "main", "frame": 0, "x": 0, "y": 0, "rows": ["pppp", "p  p", "pppp"]}],
}
CONTENT_SPEC = {
    "pack": {"name": "smoke", "namespace": "smoke"},
    "items": [{"id": "petal", "display_name": "Petal", "material": "PAPER", "texture": "item/petal"}],
}
IMAGING = ("PIL", "numpy", "yaml")
REGION = ("nbtlib", "numpy", "yaml")


def _remote(**extra: Any) -> Callable[[Context], dict[str, Any]]:
    return lambda context: {"host": "127.0.0.1", "port": context.port, "timeout_seconds": 1.0, **extra}


def build_cases() -> dict[str, list[Case]]:
    """Return the calls for every tool, in the order they must run."""
    cases: dict[str, list[Case]] = {
        "mc_find_tool": [Case(_args(need="my server is lagging")), Case(_args(need="lỗi", limit=10), label="most answers")],
        "mc_run_tool": [Case(_args(name="mc_bot_probe_protocol_matrix", arguments={}))],
        "mc_run_change": [Case(_args(name="mc_ops_rcon_execute", arguments={"host": "127.0.0.1", "command": "list"}))],
        "mc_search_api": [
            Case(_args(terms="MythicMobs", limit=5)),
            Case(_args(limit=200), label="largest page"),
        ],
        "mc_list_plugins": [Case(_args()), Case(_args(catalog="all"), label="all catalogs")],
        "mc_search_sources": [Case(_args(terms="paper", limit=5)), Case(_args(limit=200), label="largest page")],
        "mc_version_capabilities": [Case(_args(version="1.21.11")), Case(_args(), label="recent list")],
        "mc_route_skill": [Case(_args(task="Build a resource pack with an animated sword"))],
        "mc_folia_migration_advisor": [Case(_args(code_or_symbol=JAVA_SOURCE))],
        "mc_diagnose_server_log": [Case(_args(log_text="java.lang.IllegalStateException: Asynchronous entity add!"))],
        "mc_inspect_type": [
            Case(_args(type_name="ActiveModel")),
            Case(_args(type_name="ActiveModel", member_limit=500, public_only=False), label="largest page"),
        ],
        "mc_audit_gradle_build": [Case(_args(build_script="plugins { java }\ndependencies { "
                                             "compileOnly(\"io.papermc.paper:paper-api:1.21.11-R0.1-SNAPSHOT\") }"))],
        "mc_audit_paper_plugin_yml": [Case(_args(paper_plugin_yaml=PLUGIN_YML))],
        "mc_generate_pack_overlay": [Case(_args(min_version="1.21.4", max_version="1.21.11"))],
        "mc_audit_server_properties": [Case(_args(server_properties="view-distance=10\nonline-mode=true\n"))],
        "mc_validate_item_components": [Case(_args(payload={"id": "minecraft:paper", "count": 1, "components": {}}))],
        "mc_diagnose_crash_report": [Case(_args(crash_report="---- Minecraft Crash Report ----\n"
                                                "Description: Ticking entity\njava.lang.NullPointerException\n"))],
        "mc_audit_datapack": [Case(_args(pack_mcmeta={"pack": {"pack_format": 61, "description": "x"}}))],
        "mc_audit_spark_flamegraph": [Case(_args(profile="Server thread;tick;demo.Lag.run 120\nServer thread;idle 10"))],
        "mc_analyze_folia_scheduler_trace": [Case(_args(trace="java.lang.IllegalStateException: Thread failed main "
                                                        "thread check\n\tat demo.Main.run(Main.java:10)"))],
        "mc_audit_packet_codec": [Case(_args(fields=[{"name": "id", "type": "varint"}], channel="smoke:hello"))],
        "mc_audit_sql_persistence": [Case(_args(source="Connection c = ds.getConnection();"))],
        "mc_profile_chunk_io_barriers": [Case(_args(workload={"player_count": 50, "cpu_cores": 8}))],
        "mc_correlate_spark_jfr_traces": [Case(_args(spark_profile="Server thread;tick 100"))],
        "mc_bot_plan_resources": [Case(_args(bot_count=5))],
        "mc_bot_ping_server": [Case(_remote(), expect=CLEAN_ERROR)],
        "mc_bot_run_stages": [
            Case(_args(mode="simulate", stages=STAGES, initial_state=BOT_STATE)),
            Case(lambda c: {"mode": "live-node", "host": "127.0.0.1", "port": c.port, "stages": STAGES[:1]},
                 expect=CLEAN_ERROR, label="nothing listening", slow=True),
        ],
        "mc_bot_inspect_session": [Case(_args(state=BOT_STATE))],
        "mc_bot_generate_docker_grid": [Case(_args(protocol_bots=2))],
        "mc_hosting_connect_plan": [Case(_args(domain="panel.example.invalid", has_api_key=True))],
        "mc_hosting_server_action": [
            Case(_args(domain="panel.example.invalid", server_id="abc123", action="status")),
            Case(lambda c: {"domain": f"https://127.0.0.1:{c.port}", "server_id": "abc123", "action": "status",
                            "api_key": "smoke", "dry_run": False}, expect=CLEAN_ERROR, label="nothing listening"),
        ],
        "mc_sftp_operations": [
            Case(_args(host="127.0.0.1", username="smoke", operation="list")),
            Case(lambda c: {"host": "127.0.0.1", "port": c.port, "username": "smoke", "password": "x",
                            "operation": "list", "dry_run": False}, expect=CLEAN_ERROR, label="nothing listening"),
        ],
        "mc_suite_catalog": [Case(_args())],
        "mc_suite_orchestrate": [
            Case(_args(tool_id="mcstage", args=["--help"])),
            Case(_args(tool_id="mcstage", args=["--help"], execute=True), expect="any", label="execute"),
        ],
        "mc_bridge_plugin_query": [
            Case(lambda c: {"base_url": f"http://127.0.0.1:{c.port}", "timeout_seconds": 1.0}, expect=CLEAN_ERROR),
        ],
        "mc_run_qa_pipeline": [Case(lambda c: {
            "simulate": True, "plugin_jar": c.files["plugin_jar"], "server_port": c.port, "stages": STAGES,
            "initial_bot_state": BOT_STATE})],
        "mc_ops_profile_vault": [
            Case(_args(action="save", name="smoke", fields={"sftp_host": "127.0.0.1", "sftp_password": "env:SMOKE"})),
            Case(_args(action="get", name="smoke"), label="get"),
            Case(_args(action="list"), label="list"),
            Case(_args(action="delete", name="smoke"), label="delete"),
        ],
        "mc_bot_session_start": [
            Case(_args(simulate=True, initial_state=BOT_STATE)),
            Case(lambda c: {"host": "127.0.0.1", "port": c.port}, expect=CLEAN_ERROR, label="nothing listening"),
        ],
        "mc_bot_session_action": [Case(lambda c: {
            "session_id": c.session_id(), "action": "command", "message": "/shop"})],
        "mc_bot_capture_timelapse": [Case(lambda c: {
            "session_id": c.session_id(), "output_dir": c.out_path("timelapse")}, expect="any")],
        "mc_bot_session_stop": [Case(lambda c: {"session_id": c.session_id(), "action": "stop"}),
                                Case(_args(action="status"), label="status")],
        "mc_bot_visual_diff": [Case(_args(baseline_state=BOT_STATE, candidate_state={**BOT_STATE, "health": 10}))],
        "mc_bot_ping_bedrock": [Case(_remote(), expect=CLEAN_ERROR)],
        "mc_bot_generate_stage_preset": [Case(_args(preset="rpg_shop_gui"))],
        "mc_hosting_console_stream_plan": [Case(_args(domain="panel.example.invalid", server_id="abc123"))],
        "mc_suite_generate_mcstage_suite": [Case(_args(plugin_name="Demo"))],
        "mc_bot_login_handshake_probe": [Case(_remote(), expect=CLEAN_ERROR)],
        "mc_bot_export_stage_yaml": [Case(_args(name="smoke", preset="rpg_shop_gui"))],
        "mc_ops_rcon_execute": [
            Case(_args(host="127.0.0.1", command="list")),
            Case(_remote(password="x", command="list", dry_run=False), expect=CLEAN_ERROR, label="nothing listening"),
        ],
        "mc_qa_generate_html_report": [
            Case(_args(stages=STAGES, chat_log=["Welcome"]), label="returned inline"),
            Case(lambda c: {"stages": STAGES, "output_path": c.out_path("report.html")}, label="written to a file"),
        ],
        "mc_hosting_backup_verify": [Case(lambda c: {"local_backup_dir": c.files["backups"], "dry_run": False})],
        "mc_bot_play_command_probe": [Case(_remote(commands=["/list"]), expect=CLEAN_ERROR)],
        "mc_pack_verify_parity": [Case(lambda c: {
            "server_items": [{"id": "petal", "item_model": "smoke:petal"}], "resource_pack_dir": c.files["pack"]})],
        "mc_audit_plugin_matrix": [Case(lambda c: {"plugins_dir": c.files["plugins"]})],
        "mc_bot_generate_cloud_deploy": [
            Case(_args(target="kubernetes_job", server_host="mc.example.invalid", image="registry.example.invalid/bots")),
            Case(_args(server_host="mc.example.invalid"), label="github actions"),
        ],
        "mc_bot_stress_benchmark": [Case(_remote(bot_count=2), expect=CLEAN_ERROR)],
        "mc_qa_run_full_lifecycle": [
            Case(lambda c: {"plugins": ["Vault"], "html_output_path": c.out_path("lifecycle.html")}),
            Case(_args(), expect=CLEAN_ERROR, label="nothing to test"),
            Case(lambda c: {"server_host": "127.0.0.1", "server_port": c.port}, expect=CLEAN_ERROR,
                 label="nothing listening"),
        ],
        "mc_audit_server_exploits": [Case(_args(source=JAVA_SOURCE))],
        "mc_kit_self_doctor": [Case(_args())],
        "mc_world_audit_integrity": [Case(lambda c: {"world_dir": c.files["world"]})],
        "mc_audit_proxy_topology": [Case(_args(velocity_toml='player-info-forwarding-mode = "modern"\n'))],
        "mc_audit_datapack_integrity": [Case(lambda c: {"datapack_dir": c.files["datapack"]})],
        "mc_bot_generate_ci_workflow": [Case(_args(plugin_name="Demo", accept_eula=True))],
        "mc_bot_record_stage_gif": [Case(_args(stages=STAGES))],
        "mc_ops_vps_ssh_preflight": [Case(_args(vps_ram_gb=8))],
        "mc_bot_generate_fabric_capture_script": [Case(_args(client_command="./gradlew runClient"))],
        "mc_audit_permissions_rbac": [Case(_args(plugin_yml="permissions:\n  demo.admin:\n    default: true\n"))],
        "mc_bot_diagnose_auth_plugin": [Case(_args(config_yml="settings:\n  security:\n    passwordHash: MD5\n"))],
        "mc_ops_generate_docker_stack": [Case(_args(mc_version="1.21.11"))],
        "mc_ops_audit_spark_profile": [Case(_args(profile_text="Server thread 95% net.minecraft.world.entity.ai 40%"))],
        "mc_bot_simulate_economy_stress": [Case(_args(shop_items=[
            {"id": "petal", "buy_price": 10, "sell_price": 12}]))],
        "mc_audit_database_pool": [Case(_args(config_text="host: localhost\npassword: root\n"))],
        "mc_qa_generate_release_notes": [Case(_args(plugin_name="Demo", version="1.0.0", highlights=["New shop"]))],
        "mc_audit_shader_pack": [Case(_args(source="#version 150\nvoid main() { }\n"))],
        "mc_bot_compare_stage_runs": [Case(_args(baseline_stages=STAGES, candidate_stages=STAGES))],
        "mc_bot_probe_protocol_matrix": [Case(_args(server_version="1.21.11"))],
        "mc_suite_full_ecosystem_doctor": [Case(_args())],
        "mc_bot_fingerprint_server": [Case(_remote(), expect=CLEAN_ERROR)],
        "mc_bot_export_markdown_proof": [Case(_args(stages=STAGES))],
        "mc_bot_validate_stage_yaml": [Case(_args(yaml_text="name: smoke\nstages:\n  - action: join\n"))],
        "mc_pack_audit_bundle": [Case(_args(files={"pack.mcmeta": {"pack": {"pack_format": 46, "description": "x"}}}))],
        "mc_ops_audit_paper_config": [Case(_args(config_text="view-distance=32\nsync-chunk-writes=true\n"))],
        "mc_ops_audit_velocity_config": [Case(_args(config_text='player-info-forwarding-mode = "none"\n'))],
        "mc_ops_generate_systemd_unit": [Case(_args(service_name="mc-paper"))],
        "mc_ops_plan_disaster_recovery": [Case(_args(server_name="Smoke"))],
        "mc_ops_audit_geyser_config": [Case(_args(config_text="remote:\n  auth-type: offline\n"))],
        "mc_bot_audit_anti_cheat_compat": [Case(_args(plugins=["GrimAC", "MythicMobs"]))],
        "mc_ops_audit_jvm_gc_log": [Case(_args(log_text="[1.0s][info][gc] GC(0) Pause Young (Normal) "
                                               "(G1 Evacuation Pause) 100M->50M(200M) 75.5ms"))],
        "mc_audit_mythic_mmo_yaml": [Case(_args(yaml_text="Demo:\n  Type: ZOMBIE\n  Skills:\n  - damage @EIR{r=99} ~onTimer:1\n"))],
        "mc_qa_generate_discord_webhook_payload": [Case(_args(passed_stages=3, total_stages=3))],
        "mc_ops_plan_proxy_migration": [Case(_args(backend_servers=["lobby:127.0.0.1:25566"]))],
        "mc_bot_generate_load_test_report": [Case(_args(join_latencies_ms=[40, 55, 90], tps_samples=[20, 19.5]))],
        "mc_ops_audit_crontab_backups": [Case(_args(script_text="0 * * * * tar czf /backup/world.tgz /srv/world\n"))],
        "mc_ops_audit_skript_code": [Case(_args(skript_text="every 1 tick:\n    loop all entities:\n        wait 1 tick\n"))],
        "mc_bot_plan_multiserver_mesh": [Case(_args(backends=["lobby", "survival"]))],
        "mc_ops_audit_spark_heap_summary": [Case(_args(heap_text="1 5000 900000 net.minecraft.world.level.chunk.LevelChunk"))],
        "mc_bot_generate_ci_matrix_workflow": [Case(_args(plugin_name="Demo", accept_eula=True))],
        "mc_ops_audit_worldguard_regions": [Case(_args(yaml_text="regions:\n  spawn:\n    priority: 0\n    flags: {}\n"))],
        "mc_bot_audit_economy_config": [Case(_args(config_text="petal:\n  buyPrice: 5\n  sellPrice: 9\n"))],
        "mc_ops_audit_bukkit_spigot_yml": [Case(_args(config_text="spawn-limits:\n  monsters: 200\n"))],
        "mc_ops_audit_plugin_yml": [Case(_args(manifest_text=PLUGIN_YML))],
        "mc_bot_plan_soak_test": [Case(_args(duration_hours=8))],
        "mc_qa_generate_executive_scorecard": [Case(_args(checks=[
            {"name": "Datapack", "score": 95, "grade": "A", "ok": True}]))],
        "mc_pack_deploy_custom_content": [Case(lambda c: {
            "action": "plan", "spec": CONTENT_SPEC, "pack_dir": c.files["pack"], "platforms": ["nexo"],
            "server_root": c.files["server_root"]})],
        "mc_mod_resolve_toolchain": [
            Case(_args(loader="fabric", mc_version="1.21.11", offline=True)),
            Case(_args(loader="neoforge", mc_version="1.21.11"), label="no network", slow=True),
        ],
        "mc_mod_generate_scaffold": [
            Case(_args(loader="fabric", mc_version="1.21.11", mod_id="smoke_mod", offline=True)),
            Case(lambda c: {"loader": "neoforge", "mc_version": "1.21.11", "mod_id": "smoke_mod", "offline": True,
                            "output_dir": c.out_path("mod")}, label="written to a folder"),
        ],
        "mc_mod_inspect_jar": [Case(lambda c: {"jar_path": c.files["mod_jar"]})],
        "mc_aseprite_status": [Case(_args(), expect="any")],
        "mc_aseprite_draw_sprite": [
            Case(lambda c: {"spec": SPRITE_SPEC, "output": c.out_path("petal.aseprite"), "emit_script_only": True}),
            Case(lambda c: {"spec": SPRITE_SPEC, "output": c.out_path("petal.aseprite")}, expect="any",
                 label="needs Aseprite"),
        ],
        "mc_aseprite_export_pack_asset": [Case(lambda c: {
            "kind": "item", "pack_dir": c.out_path("ase-pack"), "namespace": "smoke", "name": "petal",
            "sheet_png": c.files["sheet_png"], "sheet_json": c.files["sheet_json"], "mc_version": "1.21.11"})],
        "mc_pack_validate_textures": [Case(lambda c: {"pack_dir": c.files["pack"]})],
        "mc_studio_generate_3d_asset": [
            Case(_args(action="list"), label="list", needs_python=IMAGING),
            Case(lambda c: {"asset_id": "solaris_greatsword_3d", "out_dir": c.out_path("model"), "gif_size": 128,
                            "gif_frames": 8}, label="generate", slow=True, needs_python=IMAGING),
        ],
        "mc_studio_render_blockbench_gifs": [Case(lambda c: {
            "model_path": c.files["bbmodel"], "out_dir": c.out_path("gifs"), "frames": 8, "size": 128},
            needs_python=IMAGING)],
        "mc_studio_audit_3d_geometry": [Case(lambda c: {"model_path": c.files["bbmodel"]}, needs_python=IMAGING)],
        "mc_studio_generate_2d_or_ui_pack": [
            Case(_args(preset="list"), label="list", needs_python=IMAGING),
            Case(lambda c: {"archetype": "gem", "out_dir": c.out_path("sprite")}, label="sprite", needs_python=IMAGING),
            Case(lambda c: {"mode": "bespoke_32", "sprite_id": "solaris_katana_glint_2d",
                            "out_dir": c.out_path("bespoke")}, label="animated sprite", slow=True,
                 needs_python=IMAGING),
            Case(lambda c: {"mode": "ui_pack", "out_dir": c.out_path("ui")}, label="ui pack", slow=True,
                 needs_python=IMAGING),
        ],
        "mc_studio_compile_multiversion_pack": [
            Case(lambda c: {"assets_dir": c.files["sprites"], "out_zip": c.out_path("pack.zip")},
                 needs_python=IMAGING),
            Case(lambda c: {"assets_dir": c.files["sprites"], "out_zip": c.out_path("full.zip"),
                            "bundle_server_configs": True, "synthesize_sounds": True,
                            "compile_ecosystem_bundle": True}, label="all extras", slow=True, needs_python=IMAGING,
                 expect="any"),
        ],
        "mc_devtest_audit_plugin_jar": [Case(lambda c: {
            "jar_path": c.files["plugin_jar"], "sarif_out": c.out_path("audit.sarif")})],
        "mc_world_patch_anvil_mca": [
            Case(lambda c: {"region_path": c.files["region"]}, needs_python=REGION),
            Case(lambda c: {"region_path": c.files["region"], "action": "patch",
                            "replace_blocks": {"minecraft:stone": "minecraft:dirt"}}, label="patch preview",
                 needs_python=REGION),
        ],
        "mc_ops_diagnose_spark_binary": [Case(lambda c: {"profile_path": c.files["server_log"]}, needs_python=REGION)],
        "mc_publish_compile_bundle": [Case(lambda c: {
            "markdown_text": "# Demo\n\nA small shop plugin.\n", "name": "Demo", "out_dir": c.out_path("listing")},
            needs_python=("yaml",))],
        "mc_studio_prompt_to_3d": [Case(lambda c: {
            "prompt": "a golden greatsword", "out_dir": c.out_path("prompt"), "max_rounds": 1, "gif_size": 128,
            "gif_frames": 8}, slow=True, needs_python=IMAGING)],
        "mc_studio_voxel_sculpt_3d": [
            Case(_args(action="list"), label="list", needs_python=IMAGING),
            Case(lambda c: {
                "action": "carve_triview", "name": "cube", "front_grid": ["aa", "aa"], "side_grid": ["aa", "aa"],
                "top_grid": ["aa", "aa"], "palette_map": {"a": "#F29BB2"}, "out_dir": c.out_path("carve"),
                "gif_size": 128, "gif_frames": 8, "run_judge": False}, label="carve", needs_python=IMAGING),
            Case(lambda c: {"out_dir": c.out_path("voxel"), "gif_size": 128, "gif_frames": 8}, label="preset",
                 slow=True, needs_python=IMAGING),
        ],
        "mc_studio_judge_model": [
            Case(lambda c: {"model_path": c.files["bbmodel"], "render_size": 96, "anim_frames": 8},
                 needs_python=IMAGING),
            Case(lambda c: {"mode": "2d", "sheet_path": c.files["sheet_png"],
                            "mcmeta_path": c.files["sheet_mcmeta"]}, label="2d", needs_python=IMAGING),
            Case(lambda c: {"mode": "ui", "pack_dir": c.files["pack"]}, label="ui", needs_python=IMAGING),
        ],
        "mc_studio_export_bb_plugin": [Case(lambda c: {
            "action": "both", "bbmodel_path": c.files["bbmodel"], "out_dir": c.out_path("bb")})],
        "mc_studio_remake_model": [
            Case(lambda c: {"bbmodel_path": c.files["bbmodel"], "mode": "diagnose"}, label="diagnose",
                 needs_python=IMAGING),
            Case(lambda c: {"bbmodel_path": c.files["bbmodel"], "output_path": c.out_path("remade.bbmodel"),
                            "render_preview_dir": c.out_path("remade")}, label="refactor", slow=True,
                 needs_python=IMAGING),
        ],
    }
    return cases


def preset_cases(tools: dict[str, dict[str, Any]]) -> dict[str, list[Case]]:
    """Generate every named studio preset once; the names come from the tool schemas."""

    def values(tool: str, argument: str) -> list[str]:
        return tools.get(tool, {}).get("inputSchema", {}).get("properties", {}).get(argument, {}).get("enum", [])

    def into(folder: str, **arguments: Any) -> Callable[[Context], dict[str, Any]]:
        return lambda context: {**arguments, "out_dir": context.out_path(f"presets/{folder}")}

    model, sprite, voxel = "mc_studio_generate_3d_asset", "mc_studio_generate_2d_or_ui_pack", "mc_studio_voxel_sculpt_3d"
    small = {"gif_size": 128, "gif_frames": 8}
    cases = {
        model: [Case(into(name, asset_id=name, **small), label=f"preset {name}", needs_python=IMAGING)
                for name in values(model, "asset_id")],
        sprite: [Case(into(name, mode="bespoke_32" if name.endswith("_2d") else "vanilla_16", sprite_id=name),
                      label=f"preset {name}", needs_python=IMAGING) for name in values(sprite, "sprite_id")]
        + [Case(into(f"ui-{name}", mode="ui_pack", asset_id=name), label=f"preset {name}", needs_python=IMAGING)
           for name in values(sprite, "asset_id")],
        voxel: [Case(into(name, asset_id=name, **small), label=f"preset {name}", needs_python=IMAGING)
                for name in values(voxel, "asset_id")],
    }
    return {name: listed for name, listed in cases.items() if listed}


def missing_required_case(tool: dict[str, Any]) -> Case | None:
    """Calling a tool without its required arguments must give a readable message."""
    if tool["inputSchema"].get("required"):
        return Case(_args(), expect=CLEAN_ERROR, label="missing arguments")
    return None


_WRONG_VALUE = {"string": 12345, "integer": "many", "number": "many", "boolean": "maybe", "array": "x", "object": "x"}


def wrong_type_case(tool: dict[str, Any], valid: dict[str, Any]) -> Case | None:
    """Give one argument a value of the wrong type; the tool must name it, not raise."""
    properties = tool["inputSchema"].get("properties", {})
    typed = [name for name, schema in properties.items() if schema.get("type") in _WRONG_VALUE]
    if not typed:
        return None
    required = [name for name in typed if name in tool["inputSchema"].get("required", [])]
    name = (required or typed)[0]
    return Case(_args(**{**valid, name: _WRONG_VALUE[properties[name]["type"]]}), expect=CLEAN_ERROR,
                label="wrong argument type")


_PATH_ARGUMENT = re.compile(
    r"^(?:model_path|jar_path|project_dir|region_path|profile_path|bundle_dir|markdown_path|bbmodel_path|assets_dir"
    r"|world_dir|datapack_dir|pack_dir|resource_pack_dir|plugins_dir|local_backup_dir|sheet_png|server_root)$")


def missing_file_case(tool: dict[str, Any], valid: dict[str, Any], context: Context) -> Case | None:
    """Point an input path at nothing; the tool must say which path is missing."""
    if tool["name"] in {"mc_aseprite_export_pack_asset", "mc_pack_deploy_custom_content"}:
        return None  # their folder argument is an output or a server folder
    for name in tool["inputSchema"].get("properties", {}):
        if _PATH_ARGUMENT.match(name) and name in valid:
            return Case(_args(**{**valid, name: context.out_path("does-not-exist")}), expect=CLEAN_ERROR,
                        label="missing file")
    return None


# --------------------------------------------------------------------------- client


class ServerDied(RuntimeError):
    """The server process ended or closed its output."""


class McpClient:
    """Minimal newline-delimited JSON-RPC client for one server process."""

    def __init__(self, command: list[str], env: dict[str, str], cwd: Path, stderr_path: Path) -> None:
        self._stderr = stderr_path.open("ab")
        self._process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._stderr, env=env, cwd=cwd)
        self._lines: queue.Queue[bytes | None] = queue.Queue()
        self._next_id = 0
        self.stray: list[str] = []
        self._pump_thread = threading.Thread(target=self._pump, daemon=True)
        self._pump_thread.start()

    def _pump(self) -> None:
        assert self._process.stdout is not None
        for line in self._process.stdout:
            self._lines.put(line)
        self._lines.put(None)

    def request(self, method: str, params: dict[str, Any], timeout: float) -> tuple[dict[str, Any], int]:
        """Send one request; return the decoded response and its size in bytes."""
        self._next_id += 1
        message = {"jsonrpc": "2.0", "id": self._next_id, "method": method, "params": params}
        assert self._process.stdin is not None
        try:
            self._process.stdin.write(json.dumps(message).encode("utf-8") + b"\n")
            self._process.stdin.flush()
        except OSError as error:
            raise ServerDied(str(error)) from error
        deadline = time.monotonic() + timeout
        while True:
            try:
                line = self._lines.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                raise TimeoutError(f"no answer after {timeout:.0f} s") from None
            if line is None:
                raise ServerDied(f"server exited with code {self._process.wait()}")
            try:
                answer = json.loads(line)
            except ValueError:
                answer = None
            if isinstance(answer, dict) and answer.get("id") == self._next_id:
                return answer, len(line)
            self.stray.append(line.decode("utf-8", "replace").strip()[:200])

    def close(self) -> None:
        if self._process.stdin is not None:
            try:
                self._process.stdin.close()
            except OSError:
                pass
        try:
            self._process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()
        self._pump_thread.join(timeout=5)
        if self._process.stdout is not None:
            self._process.stdout.close()
        self._stderr.close()


# --------------------------------------------------------------------------- run


@dataclass
class CallResult:
    """What one call did."""

    tool: str
    label: str
    result: str
    seconds: float
    output_bytes: int
    problems: list[str]
    message: str = ""


def classify(answer: dict[str, Any]) -> tuple[str, str]:
    """Return the result name and the text the user would read."""
    if "error" in answer:
        text = str(answer["error"].get("message", ""))
        return (CRASH if RAW_EXCEPTION.search(text) else CLEAN_ERROR), text
    result = answer.get("result", {})
    text = "\n".join(block.get("text", "") for block in result.get("content", []) if block.get("type") == "text")
    if "Traceback (most recent call last)" in text:
        return CRASH, text
    failed = bool(result.get("isError"))
    if not failed:
        try:
            payload = json.loads(text)
        except ValueError:
            payload = None
        if isinstance(payload, dict) and (payload.get("ok") is False or payload.get("reachable") is False):
            failed = bool(payload.get("error") or payload.get("disconnect_reason"))
    if not failed:
        return OK, text
    return (CRASH if RAW_EXCEPTION.search(text) else CLEAN_ERROR), text


def _snapshot(folder: Path, skip: frozenset[str] = frozenset()) -> dict[str, tuple[int, int]]:
    found: dict[str, tuple[int, int]] = {}
    for base, dirs, files in os.walk(folder):
        dirs[:] = [name for name in dirs if name not in skip]
        for name in files:
            path = Path(base) / name
            try:
                info = path.stat()
            except OSError:
                continue
            found[str(path.relative_to(folder))] = (info.st_size, info.st_mtime_ns)
    return found


def _available(modules: tuple[str, ...], python: str) -> bool:
    if not modules:
        return True
    probe = "import " + ", ".join(modules)
    return subprocess.run([python, "-c", probe], capture_output=True, check=False).returncode == 0


class Smoke:
    """Run cases against one kit folder inside one workspace."""

    def __init__(self, kit: Path, workspace: Path, timeout: float = DEFAULT_TIMEOUT, python: str = sys.executable,
                 prefix: tuple[str, ...] = ()) -> None:
        self.kit = kit
        self.workspace = workspace
        self.timeout = timeout
        self.python = python
        self.prefix = prefix
        for name in ("home", "tmp", "cwd", "out"):
            (workspace / name).mkdir(parents=True, exist_ok=True)
        self.context = Context(files=build_fixtures(workspace / "in"), out=workspace / "out", port=closed_port())
        self.client: McpClient | None = None
        self._module_cache: dict[tuple[str, ...], bool] = {}

    def environment(self) -> dict[str, str]:
        keep = {"PATH", "SYSTEMROOT", "WINDIR", "PATHEXT", "COMSPEC", "LANG", "LC_ALL", "JAVA_HOME", "PYTHONPATH"}
        env = {name: value for name, value in os.environ.items() if name.upper() in keep}
        home, temp = str(self.workspace / "home"), str(self.workspace / "tmp")
        env.update({"HOME": home, "USERPROFILE": home, "APPDATA": home, "LOCALAPPDATA": home, "TMPDIR": temp,
                    "TEMP": temp, "TMP": temp, "PYTHONDONTWRITEBYTECODE": "1"})
        dead_proxy = "http://127.0.0.1:9"
        env.update({"HTTP_PROXY": dead_proxy, "HTTPS_PROXY": dead_proxy, "http_proxy": dead_proxy,
                    "https_proxy": dead_proxy, "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"})
        return env

    def start(self) -> McpClient:
        if self.client is None:
            command = [*self.prefix, self.python, str(self.kit / "scripts" / "mcp_server.py"), "--tools", "all"]
            self.client = McpClient(command, self.environment(), self.workspace / "cwd",
                                    self.workspace / "server-stderr.log")
            self.client.request("initialize", {"protocolVersion": "2025-11-25"}, 30)
        return self.client

    def stop(self) -> None:
        if self.client is not None:
            self.client.close()
            self.client = None

    def tools(self) -> list[dict[str, Any]]:
        answer, _size = self.start().request("tools/list", {}, 30)
        return answer["result"]["tools"]

    def _foreign_home_paths(self, text: str) -> list[str]:
        """Return home-folder paths in the output that belong neither to this run nor to this user."""
        own = tuple(str(path) for path in (self.kit, self.workspace, Path(self.python).parent, Path.home()))
        return [found for found in HOME_PATH.findall(text) if not found.startswith(own)]

    def _has(self, modules: tuple[str, ...]) -> bool:
        if modules not in self._module_cache:
            self._module_cache[modules] = _available(modules, self.python)
        return self._module_cache[modules]

    def call(self, name: str, case: Case) -> CallResult:
        problems: list[str] = []
        home_before = _snapshot(self.workspace / "home")
        cwd_before = _snapshot(self.workspace / "cwd")
        arguments = case.build(self.context)
        client = self.start()
        stray_before = len(client.stray)
        size, text = 0, ""
        begin = time.monotonic()
        try:
            answer, size = client.request("tools/call", {"name": name, "arguments": arguments}, self.timeout)
            result, text = classify(answer)
            if result != OK and not answer.get("result", {}).get("isError", "error" in answer):
                problems.append("failure is not marked as an error")
            # Images are attachments that clients show; the limit is about text the model must read.
            size = len(text.encode("utf-8"))
            if result == OK and case.label == "basic":
                try:
                    self.context.answers[name] = json.loads(text)
                except ValueError:
                    pass
        except TimeoutError as error:
            result, text = TIMEOUT, str(error)
        except ServerDied as error:
            result, text = CRASH, f"server died: {error}"
        seconds = time.monotonic() - begin
        stray = client.stray[stray_before:]
        if result == TIMEOUT or text.startswith("server died"):
            self.stop()

        if result in (CRASH, TIMEOUT):
            problems.append(result)
        expect = case.expect
        if case.needs_python and not self._has(case.needs_python):
            expect = CLEAN_ERROR
            if result == CLEAN_ERROR and "pip install" not in text:
                problems.append("missing package message does not name the pip package")
        if expect == OK and result == CLEAN_ERROR:
            problems.append("expected a result, got an error")
        if expect == CLEAN_ERROR and result == OK:
            problems.append("expected an error message, got a result")
        if result == CLEAN_ERROR:
            try:
                message = str(json.loads(text).get("error") or text)
            except (ValueError, AttributeError):
                message = text
            if len(message) > MAX_ERROR_CHARS:
                problems.append(f"error message is {len(message)} characters long")
        if size > MAX_OUTPUT_BYTES:
            problems.append(f"output is {size // 1000} KB")
        if stray:
            problems.append(f"stray text on the protocol stream: {stray[0]!r}")
        foreign = self._foreign_home_paths(text)
        if foreign:
            problems.append(f"output shows a path in someone's home folder: {foreign[0]}")
        if name != "mc_ops_profile_vault" and _snapshot(self.workspace / "home") != home_before:
            problems.append("wrote into the home folder")
        if _snapshot(self.workspace / "cwd") != cwd_before:
            problems.append("wrote into the working folder without being asked")
        return CallResult(name, case.label, result, round(seconds, 2), size, problems, " ".join(text.split())[:300])

    def run(self, only: set[str] | None = None, fast: bool = False, all_presets: bool = False,
            on_result: Callable[[CallResult], None] | None = None) -> list[CallResult]:
        listed = {tool["name"]: tool for tool in self.tools()}
        cases = build_cases()
        if all_presets:
            for name, more in preset_cases(listed).items():
                cases[name] += more
        results: list[CallResult] = []

        def record(result: CallResult) -> None:
            results.append(result)
            if on_result is not None:
                on_result(result)

        skip = frozenset({"__pycache__", ".git", "node_modules", "data", "docs", "site", "showcase"})
        kit_before = _snapshot(self.kit, skip)
        order = [*cases, *(name for name in listed if name not in cases)]
        for name in order:
            if only and name not in only:
                continue
            if name in SUPERSEDED:  # answers, but is not listed, so there is no schema to derive more calls from
                for case in cases[name]:
                    record(self.call(name, case))
                continue
            if name not in listed or name not in cases:
                missing = "tool is not registered" if name not in listed else "tool has no smoke case"
                record(CallResult(name, "-", CRASH, 0.0, 0, [missing], missing))
                continue
            tool = listed[name]
            valid = cases[name][0].build(self.context)
            extra = (missing_required_case(tool), wrong_type_case(tool, valid),
                     missing_file_case(tool, valid, self.context))
            for case in [*cases[name], *(case for case in extra if case is not None)]:
                if not (fast and case.slow):
                    record(self.call(name, case))
        self.stop()
        changed = {path for path, state in _snapshot(self.kit, skip).items() if kit_before.get(path) != state}
        if changed:
            sample = ", ".join(sorted(changed)[:5])
            record(CallResult("(kit folder)", "-", CRASH, 0.0, 0, [f"files changed inside the kit: {sample}"]))
        return results


def summarize(results: list[CallResult]) -> dict[str, Any]:
    """Count calls and tools by result. A tool counts under its worst call."""
    severity = {OK: 0, CLEAN_ERROR: 1, TIMEOUT: 2, CRASH: 3}
    worst: dict[str, str] = {}
    normal: dict[str, str] = {}
    for item in results:
        normal.setdefault(item.tool, item.result)
        if severity[item.result] >= severity[worst.get(item.tool, OK)]:
            worst[item.tool] = item.result
    def count(values: Any) -> dict[str, int]:
        listed = list(values)
        return {name: listed.count(name) for name in severity}
    return {
        "tools": len(worst),
        "calls": len(results),
        "calls_by_result": count(item.result for item in results),
        "tools_by_normal_call": count(normal.values()),
        "tools_with_problems": sorted({item.tool for item in results if item.problems}),
    }


def _copy_for_nobody(kit: Path, target: Path) -> None:
    ignore = shutil.ignore_patterns("__pycache__", ".git", "node_modules", "dist", "site", "showcase", "build", ".gradle")
    shutil.copytree(kit, target, ignore=ignore)


def _run_unprivileged(args: argparse.Namespace) -> int:
    """Copy the kit to /var/tmp and run this script there as an account without a home folder."""
    if not hasattr(os, "geteuid") or os.geteuid() != 0 or shutil.which("setpriv") is None:
        print("--unprivileged needs Linux, root and the 'setpriv' program (util-linux).", file=sys.stderr)
        return 2
    base = Path(tempfile.mkdtemp(prefix="mckit-smoke-", dir="/var/tmp"))
    try:
        base.chmod(0o755)
        _copy_for_nobody(args.kit, base / "kit")
        work = base / "work"
        work.mkdir()
        os.chown(work, NOBODY_ID, NOBODY_ID)
        subprocess.run(["chmod", "-R", "a+rX", str(base / "kit")], check=True)
        # Run this script (not the copy's, which may be older) from a readable place.
        runner = base / "tool_smoke.py"
        shutil.copyfile(Path(__file__).resolve(), runner)
        runner.chmod(0o644)
        command = ["setpriv", f"--reuid={NOBODY_ID}", f"--regid={NOBODY_ID}", "--clear-groups", sys.executable, "-B",
                   str(runner), "--kit", str(base / "kit"), "--workspace", str(work / "run"),
                   "--timeout", str(args.timeout)]
        if args.fast:
            command.append("--fast")
        if args.all_presets:
            command.append("--all-presets")
        for name in args.tool or []:
            command += ["--tool", name]
        if args.json:
            command += ["--json", str(work / "results.json")]
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(work), "TMPDIR": str(work)}
        code = subprocess.run(command, check=False, cwd=work, env=env).returncode
        if args.json and (work / "results.json").is_file():
            shutil.copyfile(work / "results.json", args.json)
        return code
    finally:
        shutil.rmtree(base, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--kit", type=Path, default=KIT_ROOT, help="kit folder to test (default: this one)")
    parser.add_argument("--tool", action="append", help="test only this tool; may be repeated")
    parser.add_argument("--fast", action="store_true", help="skip the calls that take many seconds")
    parser.add_argument("--all-presets", action="store_true", help="also generate every studio preset (minutes)")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="seconds allowed per call")
    parser.add_argument("--json", type=Path, help="write all results to this file")
    parser.add_argument("--workspace", type=Path, help="use and keep this new folder instead of a temporary one")
    parser.add_argument("--unprivileged", action="store_true", help="run as nobody on a copy (Linux, needs root)")
    args = parser.parse_args(argv)
    args.kit = args.kit.resolve()
    if args.unprivileged:
        return _run_unprivileged(args)

    workspace = args.workspace.resolve() if args.workspace else Path(tempfile.mkdtemp(prefix="mckit-smoke-")).resolve()
    if args.workspace and workspace.exists() and any(workspace.iterdir()):
        parser.error(f"--workspace must be a new or empty folder: {workspace}")
    smoke = Smoke(args.kit, workspace, timeout=args.timeout)

    def show(item: CallResult) -> None:
        mark = "FAIL" if item.problems else "pass"
        print(f"{mark}  {item.result:<11} {item.seconds:7.2f}s {item.output_bytes:8d} B  {item.tool} [{item.label}]",
              flush=True)
        if item.problems:
            print(f"      {'; '.join(item.problems)}\n      {item.message}", flush=True)

    try:
        results = smoke.run(only=set(args.tool) if args.tool else None, fast=args.fast,
                            all_presets=args.all_presets, on_result=show)
    finally:
        smoke.stop()
        if not args.workspace:
            shutil.rmtree(workspace, ignore_errors=True)
    summary = summarize(results)
    print(json.dumps(summary, indent=2))
    if args.json:
        args.json.write_text(json.dumps({"summary": summary, "results": [asdict(item) for item in results]}, indent=2),
                             encoding="utf-8")
    return 1 if any(item.problems for item in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
