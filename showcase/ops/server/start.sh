#!/bin/bash
# Starts Paper in the current folder. Used by the container and by the systemd unit, so both run the same flags.
set -euo pipefail

JAR=${PAPER_JAR:-/opt/paper/paper.jar}
CACHE=${PAPER_CACHE:-/cache}
HEAP=${HEAP:-2G}

if [[ ${EULA:-false} != true ]]; then
  echo "EULA is not accepted. Read https://aka.ms/MinecraftEULA, then set EULA=true in seasons.conf." >&2
  exit 78
fi
echo "eula=true" > eula.txt

# Put the secret and the fixed ports into server.properties; every other line stays as you wrote it.
password=$(<"${RCON_PASSWORD_FILE:?RCON_PASSWORD_FILE is not set}")
[[ $password =~ ^[A-Za-z0-9]{16,}$ ]] || { echo "The RCON password must be 16 or more letters and digits." >&2; exit 78; }
touch server.properties
chmod 600 server.properties
kept=$(grep -vE '^(enable-rcon|rcon\.password|rcon\.port|server-port)=' server.properties || true)
printf '%s\nenable-rcon=true\nrcon.password=%s\nrcon.port=%s\nserver-port=%s\n' "$kept" "$password" "${INNER_RCON_PORT:-25575}" "${INNER_PORT:-25565}" > server.properties

# The flags PaperMC recommends for 1.21.11 (https://fill.papermc.io/v3/projects/paper/versions/1.21.11).
flags=(
  "-Xms$HEAP" "-Xmx$HEAP"               # same size: the heap never has to grow in the middle of a fight
  -XX:+AlwaysPreTouch                   # claim the memory now, so a machine that is too small fails at start and not at night
  -XX:+UseG1GC -XX:+UnlockExperimentalVMOptions   # some G1 options below are refused without the unlock
  -XX:MaxGCPauseMillis=200              # target for one pause, not a promise
  -XX:+ParallelRefProcEnabled
  -XX:+DisableExplicitGC                # plugins that call System.gc() cannot freeze the server
  -XX:+PerfDisableSharedMem             # no GC statistics file on disk: a slow disk cannot stall the JVM
  -XX:G1NewSizePercent=30 -XX:G1MaxNewSizePercent=40   # Minecraft creates many short-lived objects: room to die young
  -XX:G1HeapRegionSize=8M               # large chunk arrays stay below the "humongous object" limit
  -XX:G1ReservePercent=20 -XX:InitiatingHeapOccupancyPercent=15   # start cleaning early, keep a reserve
  -XX:G1HeapWastePercent=5 -XX:G1MixedGCCountTarget=4 -XX:G1MixedGCLiveThresholdPercent=90
  -XX:G1RSetUpdatingPauseTimePercent=5 -XX:SurvivorRatio=32 -XX:MaxTenuringThreshold=1
  -XX:+ExitOnOutOfMemoryError           # ours: a server that is out of memory restarts instead of limping on
  "-DbundlerRepoDir=$CACHE"             # ours: patched server and libraries outside the data folder
)
# exec: Java becomes the main process and receives SIGTERM itself.
exec "${JAVA:-java}" "${flags[@]}" -jar "$JAR" --nogui
