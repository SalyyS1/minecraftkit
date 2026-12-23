# Running A Minecraft Server

How to host, update, back up and restore a Paper server. A new server runs Minecraft 26.3 on Java 25; what is different on 1.21.11 stands beside it. The container example was run with Paper 1.21.11 (build 133) in Docker 29 on Linux; for 26.3 only image, flags and jar change (part 11). The complete example is `showcase/ops/` in the kit's repository; `seasons.py` there does everything below with one command each.

## 1. Choose

| Situation | Use | Notes |
|---|---|---|
| Own VPS or root server | Docker Compose | Same setup everywhere, limits and restarts included |
| Own server, no Docker wanted | systemd unit with a hardened user | Use the same start script |
| Rented game server with a panel | The panel's API and SFTP | You control neither Java flags nor the firewall |
| Trying something | A copy on 127.0.0.1 with another port | Never test on the live world |

| Garbage collector | When |
|---|---|
| G1 with the flags below | Heap up to about 12 GB. The normal case |
| ZGC: `-XX:+UseZGC` on Java 25, with `-XX:+ZGenerational` on Java 21 only (25 does not know that switch any more) | Larger heaps and spare CPU cores. Not tested here |

## 2. Container rules

1. **Java must be process 1**, so that it receives SIGTERM. End the start script with `exec java ...`. Paper then saves the worlds and exits with 0 or 143.
2. **`stop_grace_period: 2m`.** Docker kills after 10 s by default, in the middle of a world save.
3. **Memory limit = heap + about 1 GB**, `-Xms` equal to `-Xmx`, `AlwaysPreTouch`, no swap. The container then fails at start when memory is missing, not in the evening.
4. **Not root.** `user:` with the owner of the data folder, `cap_drop: [ALL]`, `no-new-privileges`, `read_only: true`.
5. **`/tmp` as tmpfs with `exec`.** Netty and spark unpack native libraries there. Compose mounts tmpfs without `exec` unless you ask.
6. **Health = server list ping.** An open port is not enough: a frozen server keeps its port open.
7. **Keep patched files out of the data folder** with `-DbundlerRepoDir=/cache`. The server writes `libraries`, `versions` and `cache` there, about 150 MB that no backup needs.
8. **Publish RCON on 127.0.0.1 only.**
9. **Use a glibc image**: `eclipse-temurin:25-jre` for Minecraft 26 and for every server made with `server_setup.py`, `21-jre` for a plain 1.21.11. On Alpine the profiler inside spark does not run.

```yaml
services:
  paper:
    image: eclipse-temurin:25-jre                # 21-jre for a plain 1.21.11
    entrypoint: ["/opt/paper/server/start.sh"]   # ends with: exec java ... -jar paper.jar --nogui
    working_dir: /data
    user: "1000:1000"
    restart: unless-stopped
    stop_grace_period: 2m
    ports: ["25565:25565", "127.0.0.1:25575:25575"]
    volumes: ["./data:/data", "./cache:/cache", "./paper.jar:/opt/paper/paper.jar:ro", "./server:/opt/paper/server:ro"]
    healthcheck: { test: ["CMD", "/opt/paper/server/health.sh"], interval: 15s, timeout: 5s, retries: 4, start_period: 4m }
    mem_limit: 3G
    memswap_limit: 3G
    read_only: true
    tmpfs: ["/tmp:exec,size=256m,mode=1777"]
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
```

Health check without extra programs, in bash:

```sh
exec 3<>/dev/tcp/127.0.0.1/25565 || exit 1
printf '\x13\x00\xff\xff\xff\xff\x0f\x09localhost\x63\xdd\x01\x01\x00' >&3
head -c 40 <&3 | grep -aq '{"'
```

## 3. Download Paper safely

`https://fill.papermc.io/v3/projects/paper/versions/26.3/builds` lists builds with URL and SHA-256; on 23 December 2026 the newest stable one was 277 (1.21.11: 133). The address without `/builds` also gives the minimum Java version and the JVM flags PaperMC recommends for that version. Take the flags from there instead of from an old forum post. They need `-XX:+UnlockExperimentalVMOptions`; without it Java refuses to start.

**1.21.11 gets no more support** since 15 June 2026. It stays usable, but tell the user, and plan the move for a server that is open to the internet: `server_setup.py upgrade`, part 11. Pin URL and checksum, download to a temporary name, compare, then rename. Send a User-Agent that names your tool.

## 4. Backup that restores

Order: `save-off`, `save-all flush`, wait for the reply `Saved the game`, archive, `save-on`. Put `save-on` into a `finally` block: a script that dies in between leaves a server that never saves again.

The server in the test needed 2 s to stop and about 10 s to be ready again, with a small flat world.

- Leave out `logs`, `cache`, `libraries`, `versions` and `session.lock`.
- Write to a temporary name, read the whole archive back, write the SHA-256, then rename.
- Check free space first. A full disk also stops the live server from saving.
- Use light compression. Region files are compressed already.
- Rotation: newest 6, one per day for 7 days, one per week for 4 weeks.
- Copy the result to another machine.
- Plugins with a database need their own dump at the same time.

Restore: check the checksum, unpack beside the live folder, stop, rename the live folder away, move the new one in, start, ping. When there is no answer, swap back. Do a restore on a test port once a month. An untested backup is a hope.

## 5. Deploy a plugin

1. Read the name from `plugin.yml` or `paper-plugin.yml`; do not trust the file name. Two jars of one plugin in the folder are a common fault.
2. Compare the SHA-256 with the one from the build.
3. Dry run: show old and new version and checksum.
4. Keep the old jar **and the plugin's settings folder**. Many plugins rewrite their settings on an update, and the old version cannot read them.
5. Copy as `Name.jar.new`, compare, stop the server, rename, start. Never replace the jar of a running server, and do not use `/reload`.
6. The deploy is good when the server answers a ping, `plugins` lists the name, and the log has no `Error occurred while enabling`.
7. Otherwise put jar and settings back and start again.

**A whole MCKit project** (map, data pack, plugins from `extra/plugins`) goes to a server with `mckit.py deploy`. All three ways show the same plan first, act only with its code, move every changed file into `mckit-before-...` on the server, and go back with `--rollback`.

| The server is | Command | Stop and start |
|---|---|---|
| in a folder on this computer, for example made by `server_setup.py` | `deploy --folder PATH` | the user; the command sees whether it still runs and then changes nothing |
| behind a Pterodactyl or Pelican panel | `deploy --panel URL`, key with `deploy --key` | by itself |
| reached by SFTP only | `deploy --sftp NAME@HOST:PORT` | the user, then add `--stopped` |

- The project's own test server in `PROJECT/server` is not a target: `mckit.py try` renews it.
- `--keep-world` puts only data pack and plugins into the world the server already has. Take it for a survival server that people play on; without it the spawn of the project becomes the main world, and the old world stays in its folder but is not loaded.
- `--rollback` takes out what `deploy` brought. Settings folders that a new plugin made by itself at its first start stay in `plugins/`; without the jar they do nothing.
- After the start: `server_setup.py check FOLDER` reads settings and log.
- **A server with plugins has a menu, a greeting and money already.** The plan says what is joined: one button in its `/menu` for the menu of the project (`plugins/DeluxeMenus/gui_menus/menu.yml`, taken back by `--rollback`), one greeting in the chat, the coin bar of the project off. Two kinds of money stay; say it to the user.
- Then `server_setup.py visit FOLDER`: a test newcomer on a copy, who opens the menu and clicks the new button (`--do "/menu" --do "click NAME"`).
- A server made by server_setup.py: run server_setup.py start FOLDER once after deploy. It protects the new spawn, and on island servers it gives players the survival mode back.
- The resource pack still needs a web address (`--pack-url`), also for a server on this computer.

## 6. Settings worth changing

Keep the defaults unless you have a reason. The example changes these; `showcase/ops/README.md` has the full table with reasons.

| Setting | Default | Example |
|---|---|---|
| `view-distance` / `simulation-distance` | 10 / 10 | 8 / 5 |
| `white-list`, `enforce-whitelist` | false; **true since 26.3** when the line is missing | true until opening day, then write `white-list=false`; a server for friends keeps it on |
| spigot `restart-on-crash` | true | false when Docker or systemd restarts |
| paper-global `player-max-chunk-generate-rate` | -1.0 | 10.0 |
| paper-world `despawn-ranges.monster` hard/soft | 128 / 32 | 72 / 30 with simulation distance 5 |
| paper-world `entity-per-chunk-save-limit` | -1 | 8 to 64 |
| paper-world `redstone-implementation` | VANILLA | ALTERNATE_CURRENT |
| paper-world `optimize-explosions` | false | true |
| paper-world `anti-xray.enabled` | false | true on survival worlds |

Write only the changed lines. Paper adds the rest at the first start and keeps your values. Files have `_version: 31` in 1.21.11 and 26.3, 32 and 33 in 26.4.1; an old file is migrated, so compare after an update.

**Paper 26.4 has no `bukkit.yml` and no `spigot.yml` any more.** Their settings moved into the two files of `config/`, some under new names:

| Before | Since 26.4 |
|---|---|
| bukkit `spawn-limits.monsters`, `.animals` | paper-world `entities.spawning.spawn-limits.monster`, `.creature` |
| spigot `entity-activation-range.*` | paper-world `entities.activation-range.*` |
| spigot `merge-radius.item`, `.exp` | paper-world `entities.behavior.merge-radius.item`, `.experience` |
| spigot `ticks-per.hopper-transfer`, `.hopper-check` | paper-world `tick-rates.hopper-transfer`, `.hopper-check` |
| spigot `view-distance` per world | paper-world `chunks.view-distance` |
| spigot `restart-on-crash`, `timeout-time` | paper-global `watchdog.restart-on-crash`, `.timeout-seconds` |
| spigot `bungeecord` | paper-global `proxies.bungee-cord.enabled` |
| bukkit `connection-throttle` | paper-global `misc.connection-throttle` |

The whole list, 135 settings compared with the files both versions write: `MOVED` in `scripts/spigot_bukkit_auditor.py`. `mc_ops_audit_paper_config` reads both forms and names the place that is right for the text it got.

## 7. Firewall and secrets

- Open TCP 25565 and SSH, nothing else. With Geyser also 19132, TCP and UDP.
- Docker's published ports bypass `ufw`. Bind to 127.0.0.1 or use the provider's firewall.
- Behind a proxy the backend has `online-mode=false`. If a player can reach it directly, they can join as an operator. Bind it to a private address and use Velocity modern forwarding.
- RCON sends its password unencrypted. Reach it through SSH only.
- `server.properties` contains the RCON password, and so does every backup.

## 8. Panels and SFTP

These kit tools were not run against a real panel here. Start with the dry run.

| Panel | Interface |
|---|---|
| Pterodactyl, Pelican | `/api/client/servers/{id}/resources`, `/power`, `/command`, `/backups` with a client API key |
| Crafty 4 | `/api/v2/auth/login`, `/api/v2/servers/{id}/action/...` |
| PufferPanel, Multicraft | own APIs; read the version's documentation first |

`mc_hosting_connect_plan` prepares the login and computes TOTP codes from an environment variable. `mc_hosting_server_action` and `mc_sftp_operations` take `dry_run=true`. SFTP on Pterodactyl uses port 2022. Prefer an API key with few rights over a password with two-factor codes. Upload under a temporary name, compare size and checksum, then rename. Limits of a panel: you usually cannot stop saving during its backup, so make backups when nobody is online.

## 9. Pitfalls that really happened

- **Ubuntu's `docker.io` package has no BuildKit.** A Dockerfile with `ADD --checksum` or `--chmod` stops with "the --chmod option requires BuildKit". The example needs no build: stock image, jar and scripts mounted.
- **`G1NewSizePercent` and its relatives are experimental options.** Java does not start without `-XX:+UnlockExperimentalVMOptions`.
- **A new server has no `level.dat`** until its first save. A backup script that looks for worlds before `save-all flush` refuses the first backup. Look after the flush.
- **Heap is not memory.** With `-Xmx900M` the container used 1.4 GB right after the start.
- **Exit code 143 is a clean stop.** Java ends with 128+15 after SIGTERM, although Paper saved everything. systemd needs `SuccessExitStatus=0 143`.
- **`UMask=0077` and root-owned files.** A backup or a config written by root cannot be read by the server user. Set the owner after every copy.
- **RCON replies contain colour codes** (`§x`). Strip them before you compare.

## 10. Test recipe

1. Start on 127.0.0.1 with another port and a small heap. Wait for healthy.
2. Place a marked block, back up, remove it, restore, and ask `execute if block X Y Z minecraft:diamond_block`.
3. Deploy a good plugin, then a damaged version. The second must end with the first one running.
4. Stop the server: exit code 0 or 143, `All dimensions are saved` in the log, no kill.
5. Compare the changed settings with the files after the first start.
6. Unit tests without a server: `python3 -m unittest tests.test_season_server_kit`.

## 11. Minecraft 26.x

| What | 1.21.11 | 26.3 and later |
|---|---|---|
| Java, image | 21, `eclipse-temurin:21-jre` | 25, `eclipse-temurin:25-jre`; `itzg/minecraft-server:java25` |
| flags of PaperMC | `ParallelRefProcEnabled`, pause 200 ms | without those, with `-XX:+UseCompactObjectHeaders` |
| worlds | `world`, `world_nether`, `world_the_end` | everything in `world/dimensions/minecraft/...`, players in `world/players/data` |
| proxy | Velocity 3.4 and later | Velocity 4.2 for 26.3, 4.4.1 for 26.4.1, on Java 25 |
| world and data packs of before | | converted at the first start, **never back**; an old data pack stops the server |

**Moving a server:** `server_setup.py upgrade FOLDER --to 26.3` looks, tries it on a copy with a test player, and swaps after a yes; the old folder stays beside it ([a server from zero](server-from-zero.md), part "To a newer Minecraft"). In a container do the same with the data folder, then change image, flags and jar together. A backup from before the move restores only into the old version: keep the old jar with it.

A backup that names folders has to know the new ones: `world/` alone holds all three dimensions now, `world_nether` and `world_the_end` do not exist any more. Backing up the whole data folder without the leave-outs of part 4 works for both.
