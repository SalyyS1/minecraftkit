"""What every generated file needs to run the bots in this repository.

``bot/pool-runner.mjs`` is configured by environment variables only. All generators take the names
from here, and a test compares them with the names the runner really reads. The installed kit does
not contain ``bot/``, ``docker/`` or ``showcase/``, so generated files fetch this repository.
"""

from __future__ import annotations

import re

REPOSITORY = "SalyyS1/minecraftkit"
REPOSITORY_URL = f"https://github.com/{REPOSITORY}"
MAX_BOTS = 25
# Resident memory of one mineflayer process: 126 to 154 MB measured on Paper 1.21.11 with Node.js 22.
BOT_PROCESS_MB = 160
# The Minecraft version that showcase/qa/qa.py downloads and starts.
RUNNER_MC_VERSION = "1.21.11"

_HOST = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$|^[0-9A-Fa-f:]{2,39}$")
_VERSION = re.compile(r"^\d{1,2}\.\d{1,2}(?:\.\d{1,2})?$")
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$")


def checked_host(value: str) -> str:
    if not _HOST.fullmatch(value.strip()):
        raise ValueError(f"'server_host' must be a host name or IP address, got {value!r}.")
    return value.strip()


def checked_version(value: str) -> str:
    if not _VERSION.fullmatch(value.strip()):
        raise ValueError(f"'mc_version' must look like 1.21.11, got {value!r}.")
    return value.strip()


def checked_ref(value: str) -> str:
    if not _REF.fullmatch(value.strip()):
        raise ValueError(f"'kit_ref' must be a branch, tag or commit, got {value!r}.")
    return value.strip()


def pool_memory_mb(bots: int) -> int:
    """Memory limit for a pool: one Node.js process per bot plus the runner."""
    return 128 + bots * BOT_PROCESS_MB


def pool_environment(*, host: str, port: int, version: str, bots: int) -> dict[str, str]:
    """Settings for ``bot/pool-runner.mjs``. The password is added by each target from its secret store."""
    return {
        "MC_HOST": host,
        "MC_PORT": str(port),
        "MC_VERSION": version,
        "BOT_POOL_SIZE": str(bots),
        # The runner fails the run above this value; the image sets a lower default.
        "BOT_MAX_RAM_MB": str(pool_memory_mb(bots)),
    }


def no_visual_client(requested: bool) -> None:
    """Refuse to generate a 'visual client' container: the image has a screen but no Minecraft."""
    if requested:
        raise ValueError(
            "No client container is generated: docker/Dockerfile.visual-bot contains a virtual screen and a recorder, "
            "but no Minecraft client, and Mojang's files must not be shipped. To record your own client, use "
            "mc_bot_generate_fabric_capture_script with client_command.")
