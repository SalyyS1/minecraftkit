---
name: mc-ops
description: "Open and run a Minecraft server: mở sv, cài plugin có sẵn, rank, bạn không vào được, map cũ lên bản mới. Ready plugins and their settings, VPS and RAM, hosting panels, SFTP, backups, restore after grief, selling ranks. Lag or a log without a cause: minecraftkit."
---

# Minecraft Server Operations

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.

Every change to a live server needs a way back that was tried before.

## Workflow

Which server do they mean? `python KIT/scripts/mckit.py plan "their words"` names the kind, what is ready, what is missing and what to ask: `KIT/references/which-server.md`. Say what is missing before you install anything.

A new server, ready-made plugins, ranks and rights, or "nobody can join": follow `KIT/references/server-from-zero.md`; `KIT/scripts/server_setup.py` chooses, installs and checks them. For a server that runs already:

1. Load `KIT/references/hosting-vps-sftp-ops.md`. It has the decision table, the settings with reasons, the backup and deploy procedures and the pitfalls.
2. Find out what is there: own machine or panel, container or service, exact server version, memory, who is online, and when the last good backup was made.
3. For a Docker or systemd setup on a VPS start from `showcase/ops` in the repository or the `season-server-kit.zip` download. The installed skill folder does not contain it.
4. Preview first: `--dry-run`, or `dry_run=true` for `mc_hosting_server_action` and `mc_sftp_operations`. Show the user what will change.
5. Back up, verify the checksum, change one thing, wait until the server answers a ping and the plugin is enabled, then report. Roll back when it is not.
6. Ask before a restart, a restore, an open port or a change of accounts, and say how long players will be offline.

## Secrets

Keep passwords, API keys and TOTP seeds in files or environment variables that only the owner can read. Never print them, commit them or put them on a command line. RCON stays on 127.0.0.1.
