"""Files that run this repository's bot pool against a server from another machine.

Every target starts ``bot/pool-runner.mjs``: the bots join, stay two seconds, print a JSON summary
and exit with code 0 only when all of them got in. Nothing refers to an image that is not published:
Docker targets build the image from the repository, and Kubernetes needs an image name from you.
"""

from __future__ import annotations

import re
from typing import Any

import bot_pool_env
import mc_versions
from docker_stack_generator import LAST_FOR_BOTS

SUPPORTED_TARGETS = (
    "github_actions",
    "fly_io",
    "vps_systemd",
    "kubernetes_job",
    "oracle_free_arm64",
    "hetzner_docker_vps",
)
_IMAGE = re.compile(r"^[a-z0-9][a-z0-9._/:@-]{2,200}$")


def _compose(environment: dict[str, str], memory_mb: int, ref: str) -> str:
    settings = "\n".join(f'      {name}: "{value}"' for name, value in environment.items())
    return f"""services:
  mckit-protocol-pool:
    build:
      context: {bot_pool_env.REPOSITORY_URL}.git#{ref}
      dockerfile: docker/Dockerfile.protocol-bot
    init: true
    pids_limit: 512
    security_opt:
      - no-new-privileges:true
    mem_limit: {memory_mb}m
    environment:
{settings}
      BOT_AUTH_PASSWORD: "${{BOT_AUTH_PASSWORD:-}}"
    restart: "no"
"""


def generate_cloud_bot_deploy(
    *,
    target: str = "github_actions",
    server_host: str = "",
    server_port: int = 25565,
    bot_count: int = 5,
    mc_version: str = "1.21.11",
    include_visual_xvfb: bool = False,
    image: str = "",
    kit_ref: str = "main",
) -> dict[str, Any]:
    """Return one file for the target plus the commands that start it."""
    tgt = target.strip().lower()
    if tgt not in SUPPORTED_TARGETS:
        raise ValueError(f"'target' must be one of {', '.join(SUPPORTED_TARGETS)}.")
    bot_pool_env.no_visual_client(include_visual_xvfb)
    if not server_host.strip():
        raise ValueError("'server_host' is required: the server that the bots should join.")
    host = bot_pool_env.checked_host(server_host)
    version = bot_pool_env.checked_version(mc_version)
    if mc_versions.order(version) > LAST_FOR_BOTS:
        raise ValueError(
            f"The bots cannot join Minecraft {version} yet: their library Mineflayer reads up to 26.1.2. On the machine of the server the light "
            "test player can: python scripts/test_player.py stay Bot --count 8 --for 30. Or let ViaVersion and ViaBackwards on the server translate and pass mc_version 1.21.11.")
    ref = bot_pool_env.checked_ref(kit_ref)
    bots = max(1, min(bot_pool_env.MAX_BOTS, int(bot_count)))
    port = max(1, min(65535, int(server_port)))
    memory_mb = bot_pool_env.pool_memory_mb(bots)
    environment = bot_pool_env.pool_environment(host=host, port=port, version=version, bots=bots)
    clone = f"git clone --depth 1 --branch {ref} {bot_pool_env.REPOSITORY_URL}.git"

    if tgt == "github_actions":
        filename = ".github/workflows/mckit-bot-pool.yml"
        settings = "\n".join(f'          {name}: "{value}"' for name, value in environment.items())
        content = f"""name: Bots join the server
on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  bots:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
        with:
          repository: {bot_pool_env.REPOSITORY}
          ref: {ref}
          path: minecraftkit
      - uses: actions/setup-node@v4
        with:
          node-version: "22"
      - name: Install the bots
        run: npm install --omit=optional --no-audit --no-fund --prefix minecraftkit/bot
      - name: Let {bots} bots join
        env:
{settings}
          BOT_AUTH_PASSWORD: ${{{{ secrets.BOT_AUTH_PASSWORD }}}}
          BOT_REPORT_OUT: bot-report.json
        run: node minecraftkit/bot/pool-runner.mjs
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: bot-report
          path: bot-report.json
          if-no-files-found: error
"""
        commands = [f"Commit the file as {filename}", "gh workflow run mckit-bot-pool.yml"]
    elif tgt == "fly_io":
        filename = "fly.mckit-bot.toml"
        settings = "\n".join(f'  {name} = "{value}"' for name, value in environment.items())
        machine_mb = next(size for size in (256, 512, 1024, 2048, 4096) if size >= memory_mb)
        machine = "shared-cpu-1x" if machine_mb <= 2048 else "shared-cpu-2x"
        content = f"""# {bots} bots for {host}:{port}. Run from a clone of {bot_pool_env.REPOSITORY_URL}
app = "CHANGE-ME"
primary_region = "sin"

[build]
  dockerfile = "docker/Dockerfile.protocol-bot"

[env]
{settings}

[[restart]]
  policy = "never"

[[vm]]
  size = "{machine}"
  memory = "{machine_mb}mb"
"""
        commands = [clone, "Save the file in the clone and set your app name", "fly secrets set BOT_AUTH_PASSWORD=... --config fly.mckit-bot.toml",
                    "fly deploy --config fly.mckit-bot.toml", "fly logs --config fly.mckit-bot.toml"]
    elif tgt == "vps_systemd":
        filename = "mckit-bot-pool.service"
        settings = "\n".join(f'Environment="{name}={value}"' for name, value in environment.items())
        content = f"""# Needs Node.js 22 and a clone of this kit; the installed kit has no bot/ folder:
#   {clone} /opt/minecraftkit
#   npm install --omit=optional --prefix /opt/minecraftkit/bot
[Unit]
Description=MCKit bots join {host}:{port}
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
DynamicUser=yes
WorkingDirectory=/opt/minecraftkit/bot
{settings}
# Optional line in this file: BOT_AUTH_PASSWORD=...
EnvironmentFile=-/etc/minecraftkit/bot.env
ExecStart=/usr/bin/env node /opt/minecraftkit/bot/pool-runner.mjs
MemoryMax={memory_mb}M
"""
        commands = [f"sudo {clone} /opt/minecraftkit", "sudo npm install --omit=optional --prefix /opt/minecraftkit/bot",
                    f"sudo cp {filename} /etc/systemd/system/", "sudo systemctl daemon-reload",
                    "sudo systemctl start mckit-bot-pool", "journalctl -u mckit-bot-pool"]
    elif tgt == "oracle_free_arm64":
        filename = "oracle-arm64-mckit-setup.sh"
        content = f"""#!/usr/bin/env bash
# Ubuntu on an ARM64 machine: install Docker, build the bot image and let {bots} bots join {host}:{port}.
set -euo pipefail

sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2 docker-buildx git

mkdir -p ~/mckit-bots
cd ~/mckit-bots
cat > compose.yaml <<'YAML'
{_compose(environment, memory_mb, ref)}YAML

sudo --preserve-env=BOT_AUTH_PASSWORD docker compose up --build --exit-code-from mckit-protocol-pool
"""
        commands = [f"bash {filename}"]
    elif tgt == "hetzner_docker_vps":
        filename = "docker-compose.hetzner-mckit.yml"
        content = f"# {bots} bots for {host}:{port}\n{_compose(environment, memory_mb, ref)}"
        commands = [f"docker compose -f {filename} up --build --exit-code-from mckit-protocol-pool"]
    else:
        if not _IMAGE.fullmatch(image.strip()):
            raise ValueError(
                "Kubernetes needs an image it can pull, and this kit publishes none. Build and push one "
                f"({clone}; docker build -f docker/Dockerfile.protocol-bot -t YOUR-REGISTRY/mckit-bot minecraftkit; "
                "docker push YOUR-REGISTRY/mckit-bot), then pass its name as 'image'.")
        filename = "k8s-mckit-bot-job.yaml"
        settings = "\n".join(f'            - name: {name}\n              value: "{value}"' for name, value in environment.items())
        content = f"""# The image comes from dockerfile: docker/Dockerfile.protocol-bot in the MCKit repository
apiVersion: batch/v1
kind: Job
metadata:
  name: mckit-bots
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: bots
          image: {image.strip()}
          env:
{settings}
            - name: BOT_AUTH_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: mckit-bots
                  key: password
                  optional: true
          resources:
            requests:
              memory: "{memory_mb}Mi"
              cpu: "250m"
            limits:
              memory: "{memory_mb}Mi"
"""
        commands = [f"kubectl apply -f {filename}", "kubectl wait --for=condition=complete job/mckit-bots --timeout=10m",
                    "kubectl logs job/mckit-bots"]

    return {
        "ok": True,
        "target": tgt,
        "filename": filename,
        "bot_count": bots,
        "memory_limit_mb": memory_mb,
        "commands": commands,
        "content": content,
    }
