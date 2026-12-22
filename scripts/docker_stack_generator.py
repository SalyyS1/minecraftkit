"""Docker Compose file for a local test server with a pool of bots."""

from __future__ import annotations

import re
from typing import Any

import bot_pool_env


def generate_full_docker_stack(
    *,
    server_type: str = "PAPER",
    mc_version: str = "1.21.11",
    server_memory: str = "2G",
    concurrent_bots: int = 8,
    include_velocity: bool = False,
    include_visual_bot: bool = False,
) -> dict[str, Any]:
    """Return the compose file. It must be run from a clone of this repository, which holds bot/ and docker/."""
    bot_pool_env.no_visual_client(include_visual_bot)
    stype = server_type.strip().upper()
    if stype not in ("PAPER", "FOLIA", "PURPUR"):
        raise ValueError("'server_type' must be PAPER, FOLIA or PURPUR.")
    version = bot_pool_env.checked_version(mc_version)
    if not re.fullmatch(r"\d{1,5}[MG]", server_memory.strip().upper()):
        raise ValueError("'server_memory' must look like 2G or 2048M.")
    bots = max(1, min(int(concurrent_bots), bot_pool_env.MAX_BOTS))
    memory_mb = bot_pool_env.pool_memory_mb(bots)
    environment = bot_pool_env.pool_environment(host="mc-server", port=25565, version=version, bots=bots)

    lines = [
        f"# Test server with {bots} bots. For local tests only: the server runs in offline mode.",
        f"# Run from a clone of {bot_pool_env.REPOSITORY_URL}, because the bot image is built from bot/ and docker/:",
        "#   docker compose -f docker-compose.mckit-full.yml up --build --exit-code-from mckit-protocol-bots",
        "# The bots join, stay two seconds and print a JSON summary. EULA TRUE means you accept https://aka.ms/MinecraftEULA",
        "services:",
        "  mc-server:",
        "    image: itzg/minecraft-server:java21",
        "    environment:",
        '      EULA: "TRUE"',
        f'      TYPE: "{stype}"',
        f'      VERSION: "{version}"',
        f'      MEMORY: "{server_memory.strip().upper()}"',
        '      ONLINE_MODE: "FALSE"',
        "    ports:",
        '      - "127.0.0.1:25565:25565"',
        '      - "127.0.0.1:25590:25590"  # only used by the bridge plugin, if it is in ./plugins',
        "    volumes:",
        "      - ./plugins:/plugins:ro",
        "      - mc-data:/data",
        "    healthcheck:",
        '      test: ["CMD", "mc-health"]',
        "      interval: 10s",
        "      timeout: 5s",
        "      retries: 30",
        "      start_period: 60s",
    ]
    if include_velocity:
        lines += [
            "",
            "  velocity-proxy:",
            "    image: itzg/mc-proxy:java21",
            "    environment:",
            '      TYPE: "VELOCITY"',
            '      MEMORY: "512M"',
            "    ports:",
            '      - "127.0.0.1:25577:25577"',
            "    volumes:",
            "      - ./velocity:/config:ro  # put your velocity.toml and forwarding.secret here",
            "    depends_on:",
            "      mc-server:",
            "        condition: service_healthy",
        ]
    lines += [
        "",
        "  mckit-protocol-bots:",
        "    build:",
        "      context: .",
        "      dockerfile: docker/Dockerfile.protocol-bot",
        "    init: true",
        f"    mem_limit: {memory_mb}m",
        "    environment:",
        *[f'      {name}: "{value}"' for name, value in environment.items()],
        '      BOT_AUTH_PASSWORD: "${BOT_AUTH_PASSWORD:-}"  # only needed with a login plugin',
        '    restart: "no"',
        "    depends_on:",
        "      mc-server:",
        "        condition: service_healthy",
        "",
        "volumes:",
        "  mc-data:",
    ]
    return {
        "ok": True,
        "filename": "docker-compose.mckit-full.yml",
        "server_type": stype,
        "mc_version": version,
        "concurrent_bots": bots,
        "bot_pool_mem_limit_mb": memory_mb,
        "yaml": "\n".join(lines) + "\n",
    }
