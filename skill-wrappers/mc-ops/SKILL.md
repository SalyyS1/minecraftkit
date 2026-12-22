---
name: mc-ops
description: "Set up and run Minecraft servers: Docker Compose or systemd for Paper, JVM memory flags, tuned Paper/Spigot settings, backups with rotation and tested restore, plugin deploys with checksum and rollback, firewall and secrets, and remote work through SFTP or hosting panels (Pterodactyl, Pelican, Crafty, PufferPanel, Multicraft) including TOTP two-factor login. Use whenever hosting, deploying, updating, backing up, restoring or securing a Minecraft server is requested."
---

# Minecraft Server Operations

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.

Every change to a live server needs a way back that was tried before.

## Workflow

1. Load `KIT/references/hosting-vps-sftp-ops.md`. It has the decision table, the settings with reasons, the backup and deploy procedures and the pitfalls.
2. Find out what is there: own machine or panel, container or service, exact server version, memory, who is online, and when the last good backup was made.
3. For a new server start from `showcase/ops` in the repository or the `season-server-kit.zip` download. The installed skill folder does not contain it.
4. Preview first: `--dry-run`, or `dry_run=true` for `mc_hosting_server_action` and `mc_sftp_operations`. Show the user what will change.
5. Back up, verify the checksum, change one thing, wait until the server answers a ping and the plugin is enabled, then report. Roll back when it is not.
6. Ask before a restart, a restore, an open port or a change of accounts, and say how long players will be offline.

## Secrets

Keep passwords, API keys and TOTP seeds in files or environment variables that only the owner can read. Never print them, commit them or put them on a command line. RCON stays on 127.0.0.1.
