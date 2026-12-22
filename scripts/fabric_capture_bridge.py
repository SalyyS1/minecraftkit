"""Shell script that records your own Minecraft client on a screen nobody sees.

The kit cannot ship a client, so the start command must come from the user. The script opens a
virtual screen, starts that client, takes the requested screenshots and optionally a video, and fails
when the client dies or a picture is empty.
"""

from __future__ import annotations

import re
import shlex
from typing import Any

import bot_pool_env

_FILE = re.compile(r"^[\w][\w.-]*(?:/[\w][\w.-]*)*\.png$")
_KEY = re.compile(r"^[A-Za-z0-9_+]{1,30}$")
NEEDS_CLIENT = (
    "This tool needs 'client_command': the command that starts your Minecraft client and joins the server, for "
    "example './gradlew runClient --args=\"--quickPlayMultiplayer 127.0.0.1:25565\"' in a Fabric mod project, or "
    "'prismlauncher --launch MyInstance --server 127.0.0.1:25565'. The kit contains no client, because Mojang's "
    "files must not be redistributed."
)


def build_fabric_capture_recipe(
    *,
    client_command: str = "",
    server_host: str = "127.0.0.1",
    server_port: int = 25565,
    mc_version: str = "1.21.11",
    resolution: str = "1280x720",
    captures: list[dict[str, Any]] | None = None,
    record_mp4: bool = True,
    memory_limit_mb: int = 1600,
) -> dict[str, Any]:
    command = client_command.strip()
    if not command:
        raise ValueError(NEEDS_CLIENT)
    if "\n" in command:
        raise ValueError("'client_command' must be a single line.")
    host = bot_pool_env.checked_host(server_host)
    port = max(1, min(65535, int(server_port)))
    size = re.fullmatch(r"(\d{3,4})x(\d{3,4})", resolution.strip().lower())
    if not size:
        raise ValueError("'resolution' must look like 1280x720.")
    geometry = f"{size[1]}x{size[2]}"
    memory = max(1024, min(8192, int(memory_limit_mb)))
    steps = captures or [{"action": "wait", "seconds": 90}, {"action": "screenshot", "output": "world.png"}]

    lines: list[str] = []
    tools = ["Xvfb", "ffmpeg"]
    for number, step in enumerate(steps, start=1):
        action = str(step.get("action", ""))
        if action == "wait":
            lines.append(f"pause {max(1, min(600, int(step.get('seconds', 5))))}")
        elif action == "screenshot":
            output = str(step.get("output") or f"shot-{number}.png")
            if not _FILE.fullmatch(output):
                raise ValueError(f"captures[{number - 1}].output must be a relative .png path, got {output!r}.")
            lines.append(f"shot {shlex.quote(output)}")
        elif action == "key":
            key = str(step.get("key", ""))
            if not _KEY.fullmatch(key):
                raise ValueError(f"captures[{number - 1}].key must be an xdotool key name such as F1 or Escape.")
            lines.append(f"alive; xdotool key {key}; pause 1")
            if "xdotool" not in tools:
                tools.append("xdotool")
        else:
            raise ValueError(f"captures[{number - 1}].action must be wait, screenshot or key, got {action!r}.")

    record = (
        f"ffmpeg -y -loglevel error -f x11grab -video_size {geometry} -framerate 15 -i \"$DISPLAY\" -c:v libx264 "
        "-pix_fmt yuv420p -movflags +faststart \"$OUT/session.mp4\" &\nVIDEO=$!\n"
    ) if record_mp4 else ""
    script = f"""#!/usr/bin/env bash
# Records a Minecraft {bot_pool_env.checked_version(mc_version)} client for {host}:{port} on a virtual screen (Linux).
# Usage: bash capture-client.sh [output folder]
set -euo pipefail
for tool in {' '.join(tools)}; do
  command -v "$tool" >/dev/null || {{ echo "missing program: $tool" >&2; exit 2; }}
done
OUT=$(mkdir -p "${{1:-captures}}" && cd "${{1:-captures}}" && pwd)
CLIENT= VIDEO= SCREEN=
finish() {{
  [ -z "$VIDEO" ] || {{ kill -INT "$VIDEO" 2>/dev/null || true; wait "$VIDEO" 2>/dev/null || true; }}
  [ -z "$CLIENT" ] || kill -- "-$CLIENT" 2>/dev/null || true
  [ -z "$SCREEN" ] || kill "$SCREEN" 2>/dev/null || true
}}
trap finish EXIT
alive() {{ kill -0 "$CLIENT" 2>/dev/null || {{ echo "the client has stopped; see $OUT/client.log" >&2; exit 1; }}; }}
pause() {{ local i; for ((i = 0; i < $1; i++)); do sleep 1; alive; done; }}
shot() {{
  local try
  mkdir -p "$(dirname "$OUT/$1")"
  # An evenly coloured picture means that the client has drawn nothing yet: a slow machine gets 30 more seconds.
  for try in $(seq 30); do
    alive
    ffmpeg -y -loglevel error -f x11grab -video_size {geometry} -i "$DISPLAY" -frames:v 1 "$OUT/$1"
    if ! ffmpeg -loglevel info -i "$OUT/$1" -vf "blackdetect=d=0:pic_th=0.999" -f null - 2>&1 | grep -q black_start; then
      echo "saved $OUT/$1"
      return
    fi
    sleep 1
  done
  echo "$1 is black: the client has not drawn anything. Wait longer." >&2; exit 1
}}

NUMBER="$OUT/.display"
Xvfb -displayfd 3 -screen 0 {geometry}x24 -ac +extension GLX 3>"$NUMBER" 2>/dev/null &
SCREEN=$!
for _ in $(seq 50); do [ -s "$NUMBER" ] && break; sleep 0.2; done
DISPLAY=":$(cat "$NUMBER")"; rm -f "$NUMBER"
export DISPLAY LIBGL_ALWAYS_SOFTWARE=1 JAVA_TOOL_OPTIONS="-Xmx{memory}m"
export MC_HOST={host} MC_PORT={port}

setsid bash -c {shlex.quote(command)} >"$OUT/client.log" 2>&1 &
CLIENT=$!
{record}
{chr(10).join(lines)}
"""
    return {
        "ok": True,
        "filename": "capture-client.sh",
        "mc_version": mc_version,
        "resolution": geometry,
        "memory_limit_mb": memory,
        "step_count": len(steps),
        "needs_programs": tools,
        "runner_script": script,
    }
