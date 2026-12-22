# Season Server Kit

Everything around a Paper 1.21.11 server that people only miss when something goes wrong: a container that stops cleanly, backups that are proven to restore, plugin updates that undo themselves, and settings with a reason for every change.

There is no custom image and no hidden magic. The container is the stock Java 21 runtime with your `paper.jar` mounted into it. The daily work is one Python file, `seasons.py`, that needs nothing but Python 3.10.

## Install with Docker

1. Install Docker with the Compose plugin and Python 3.10 or newer.
2. Copy this folder to the server, for example to `/opt/four-seasons`.
3. Open `seasons.conf`. Set `PUID` and `PGID` to your user (`id` prints them) and choose the heap size.
4. Run `./seasons.py init`. It creates the folders and an RCON password, downloads Paper and compares its SHA-256, and writes the tuned settings into `data/`.
5. Read the [Minecraft EULA](https://aka.ms/MinecraftEULA) and set `EULA=true` in `seasons.conf`.
6. Run `./seasons.py start`. It returns when the server answers like a real server, not just when the process exists.
7. The whitelist is on. Add yourself: `./seasons.py console "whitelist add YourName"` and `./seasons.py console "op YourName"`.

## Install with systemd instead

1. Install a Java 21 runtime and create the user: `sudo useradd --system --home /opt/four-seasons --shell /usr/sbin/nologin minecraft`.
2. Copy the folder to `/opt/four-seasons`. In `seasons.conf` set `MODE=systemd` and set `PUID` and `PGID` to the new user (`id minecraft`).
3. Run `sudo ./seasons.py init` and accept the EULA as above.
4. `sudo cp systemd/* /etc/systemd/system/ && sudo systemctl daemon-reload`
5. `sudo systemctl enable --now four-seasons four-seasons-backup.timer`

With systemd the server uses port 25565 and RCON 25575; leave `PORT` and `RCON_PORT` at those values. With Docker you can use the same backup timer, or a cron line: `15 */4 * * * cd /opt/four-seasons && ./seasons.py backup`.

## Daily commands

| Command | What it does |
|---|---|
| `./seasons.py status` | Pings the server as a client would |
| `./seasons.py console "say hi"` | Runs one server command |
| `./seasons.py backup` | Pauses saving, flushes the worlds, archives, resumes saving, reads the archive back, rotates |
| `./seasons.py list` | Shows the backups |
| `./seasons.py restore latest` | Checks the newest backup and tells you what would happen; add `--yes` to do it |
| `./seasons.py deploy My.jar --dry-run` | Shows which jar would be replaced, with versions and checksums |
| `./seasons.py deploy My.jar --sha256 HASH` | Replaces the plugin and restarts. If the server or the plugin does not come up, the old jar and its settings come back |
| `./seasons.py rollback` | Undoes the last deploy by hand |

A restore never deletes anything: the replaced data stays in `data.before-restore-DATE`. Delete it when you are sure. If the restored server does not start, the kit puts the previous data back.

**Copy the backups to another machine.** A backup on the same disk does not survive that disk. `rsync -a backups/ user@other:/backups/four-seasons/` is enough.

## Memory

`HEAP` is what Minecraft uses. Java needs more than that: class data, threads, network buffers and the garbage collector's own notes. Plan heap plus 1 GB for the container, and leave 1 GB for the system. A bigger heap does not make a slow server faster.

| Players online | Heap | Container |
|---|---|---|
| test server, up to 10 | 2G | 3G |
| about 30 | 4G | 5G |
| about 60 with many plugins | 6G to 8G | 8G to 10G |

These sizes are starting points, not measurements. Look at `/spark health` after a busy evening and adjust. Each JVM flag is explained in `server/start.sh`.

## Settings changed from the default

Everything not listed keeps the Paper default. The files in `settings/` hold only these lines; Paper adds the rest on the first start.

| File | Setting | Default | Here | Why |
|---|---|---|---|---|
| server.properties | `view-distance` | 10 | 8 | Sent chunks grow with the square of the distance: 8 sends about a third less than 10 |
| | `simulation-distance` | 10 | 5 | Mobs, crops and redstone tick only within this distance. It is the biggest lever on tick time |
| | `white-list`, `enforce-whitelist` | false | true | A new server should not be open before you are ready |
| | `spawn-protection` | 16 | 0 | It silently blocks clicks near spawn. Use a region plugin or adventure mode instead |
| | `log-ips` | true | false | Addresses are personal data; most servers never use them from the log |
| | `op-permission-level` | 4 | 3 | Operators cannot run `/stop` in the game; the console still can |
| bukkit.yml | `spawn-limits.monsters` | 70 | 40 | Fits the smaller simulation distance. Raise it if nights feel empty |
| | `spawn-limits.ambient` | 15 | 4 | Bats |
| spigot.yml | `restart-on-crash` | true | false | Docker or systemd restarts the server. Two managers would start two servers |
| | `save-user-cache-on-stop-only` | false | true | Avoids rewriting the name cache on every join |
| paper-global.yml | `player-max-chunk-generate-rate` | -1 (no limit) | 10 | One player with an elytra cannot make everyone wait for new terrain |
| | `max-joins-per-tick` | 5 | 3 | Spreads the rush after a restart |
| paper-world-defaults.yml | `anti-xray.enabled` | false | true | Mode 1 hides ores in stone at little cost |
| | `entity-per-chunk-save-limit` | -1 | 8 to 64 | Stops chunks stuffed with projectiles or orbs from crashing the server when they load |
| | `max-auto-save-chunks-per-tick` | 24 | 8 | Smaller autosave spikes on slow disks |
| | `prevent-moving-into-unloaded-chunks` | false | true | A fast player no longer loads chunks on the main thread |
| | `despawn-ranges.monster` | 32 and 128 | 30 and 72 | Simulation distance 5 is 80 blocks. Monsters frozen beyond it would still count toward the spawn limit |
| | `optimize-explosions` | false | true | Faster TNT with the same result |
| | `redstone-implementation` | VANILLA | ALTERNATE_CURRENT | Much less work for redstone wire. A few machines that rely on update order may behave differently |

## Firewall

- Open one port: TCP 25565. RCON is published only on `127.0.0.1`.
- **Docker goes around `ufw`.** Published ports are handled before the `ufw` rules, so `ufw deny 25565` has no effect on a container. To keep a port private, bind it to `127.0.0.1` (`BIND` in `seasons.conf`) or use the firewall of your hosting provider.
- Behind Velocity set `BIND=127.0.0.1`, turn on modern forwarding, and never expose the backend: with `online-mode=false` anyone who reaches it can join under any name.
- Without Docker: `sudo ufw allow OpenSSH && sudo ufw allow 25565/tcp && sudo ufw enable`. Allow SSH first or you lock yourself out.

## Secrets

- `secrets/rcon-password` is random and readable only by its owner. Never commit `secrets/`, `data/` or `backups/`.
- Paper needs the password in `data/server.properties`, so backups contain it. The backup folder is closed to other users; keep copies equally private.
- To change it: delete the file, run `init`, restart.
- RCON is not encrypted. For access from home use SSH: `ssh you@server "cd /opt/four-seasons && ./seasons.py console list"`.

## What was tested

- Run with Docker 29 and Paper 1.21.11 build 133: healthy, normal user, read-only system, no capabilities, both ports on 127.0.0.1 only.
- A diamond block was removed after the backup and was back after the restore. Restore with restart took 10 s on a small world.
- A broken plugin update was rolled back in 21 s; the old version was running again.
- All tuned settings were still there after Paper rewrote its config files.
- 14 automatic tests cover damaged backups, failed saves, rotation and failed restores.

## Limits

- One server, not a network. There is no database backup: if a plugin uses MySQL, dump that too.
- `restore` and `deploy` restart the server, so players are disconnected for the length of a start.
- A plugin whose list name differs from the name in its `plugin.yml` counts as failed and is rolled back.
- PaperMC lists 1.21.11 as unsupported since 15 June 2026: there will be no security fixes. Newer Paper versions need Java 25 and another set of flags.
