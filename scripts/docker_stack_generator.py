"""Docker Compose file for a local test server with a pool of bots."""

from __future__ import annotations

import re
from typing import Any

import bot_pool_env
import mc_versions

LAST_FOR_BOTS = (26, 1, 2)                                              # Mineflayer, the library of the bots, reads no newer Minecraft (4.39.1, December 2026)


def java_of(version: str) -> int:
    """The Java inside the image: 25 for Minecraft 26, 21 for what came before."""
    return 25 if mc_versions.order(version) >= (26,) else 21


def light_players(bots: int) -> list[str]:
    """For a Minecraft that the bots cannot speak yet: the light test player of the kit, plain Python without anything to build."""
    return [
        "",
        "  mckit-light-players:",
        "    image: python:3.13-slim",
        "    init: true",
        "    volumes:",
        "      - ./:/kit:ro",
        f'    command: ["python", "-B", "/kit/scripts/test_player.py", "stay", "Bot", "--server", "mc-server:25565", "--count", "{bots}", "--for", "30"]',
        '    restart: "no"',
        "    depends_on:",
        "      mc-server:",
        "        condition: service_healthy",
    ]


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
    java, light = java_of(version), mc_versions.order(version) > LAST_FOR_BOTS

    lines = [
        f"# Test server with {bots} bots. For local tests only: the server runs in offline mode.",
        f"# Run from a clone of {bot_pool_env.REPOSITORY_URL}, because the bot image is built from bot/ and docker/:",
        "#   docker compose -f docker-compose.mckit-full.yml up --build --exit-code-from mckit-protocol-bots",
        "# The bots join, stay two seconds and print a JSON summary. EULA TRUE means you accept https://aka.ms/MinecraftEULA",
        "services:",
        "  mc-server:",
        f"    image: itzg/minecraft-server:java{java}",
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
            f"    image: itzg/mc-proxy:java{java}",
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
    if light:
        lines[1:4] = [
            f"# Run from a clone of {bot_pool_env.REPOSITORY_URL}:",
            "#   docker compose -f docker-compose.mckit-full.yml up --exit-code-from mckit-light-players",
            f"# The bots of bot/ cannot join Minecraft {version} yet, so light players without a window do: they join, stay 30 seconds and answer.",
            "# EULA TRUE means you accept https://aka.ms/MinecraftEULA",
        ]
        lines += [*light_players(bots), "", "volumes:", "  mc-data:"]
    else:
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
        "java": java,
        "players": "light" if light else "bots",
        "yaml": "\n".join(lines) + "\n",
    }
