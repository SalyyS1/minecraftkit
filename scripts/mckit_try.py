"""mckit try: a real Paper server on this computer with the project installed. The player only types localhost.

It listens on 127.0.0.1 only, serves the resource pack itself, keeps its world in server/ of the project and stops cleanly.
Paper for the version of the project comes from the official download service with its checksum and is kept once for all projects.
With --guest the server is as finished ones are, for somebody who only plays; --fresh-copy gives him worlds nobody has been in.
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import re
import secrets
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
import zipfile
from pathlib import Path

import mc_versions
import mckit_build
import mckit_land
import mckit_prepare
import mckit_version
import mckit_visit
import world_folders
from mckit_project import MINECRAFT, Project, Stop, cache, command, digest, files_in, say, write_json

NOISE = re.compile(r"offline mode|insecure|no attempt to authenticate|online-mode|While this makes|exploit|To change this|Can't keep up|deprecated|sun\.misc|WARNING: |moved too quickly|moved wrongly|Paper Watchdog|"
                   r"legacy plugin|Plugin raw|Ambiguity between|\[PaperVersionFetcher\]|\[WorldFolderMigration\]|\[spark\] Timed out|start the server with more ram|yggdrasil public key|running this server as an administrative|YOU ARE RUNNING|NOT recommended|You are opening yourself|FOR MORE INFORMATION|release\(s\) behind|latest build|you update as soon|papermc\.io|terminal features|Serialization errors|^\W*$|^\*+", re.I)
# What Paper prints when the computer was so busy that the server stood still: a long report about every thread.
STALL = re.compile(r"The server has (?:not responded for (\d+) seconds|stopped responding)")
DUMP = re.compile(r"\t|\s{2,}|-{10,}|--- DO NOT REPORT|Current Thread:|Entire Thread Dump|Server thread dump|\[ChunkTaskScheduler\]|If you (?:see|are unsure)|Be sure to include|Paper version:|" + STALL.pattern)
LINE = re.compile(r"^\[(\d\d:\d\d:\d\d)(?: |\] \[[^\]]*/)(INFO|WARN|ERROR|FATAL)\]: ?(.*)")


class Rcon:
    """The server console over a local socket."""

    def __init__(self, port: int, password: str):
        self.sock = socket.create_connection(("127.0.0.1", port), 10)
        self.sock.settimeout(60)
        self._send(1, 3, password)
        if self._receive()[0] == -1:
            raise ConnectionError("wrong password")

    def _send(self, ident: int, kind: int, body: str) -> None:
        data = struct.pack("<ii", ident, kind) + body.encode() + b"\0\0"
        self.sock.sendall(struct.pack("<i", len(data)) + data)

    def _read(self, size: int) -> bytes:
        data = b""
        while len(data) < size:
            part = self.sock.recv(size - len(data))
            if not part:
                raise ConnectionError("closed")
            data += part
        return data

    def _receive(self) -> tuple[int, str]:
        data = self._read(struct.unpack("<i", self._read(4))[0])
        return struct.unpack("<i", data[:4])[0], data[8:-2].decode("utf-8", "replace")

    def run(self, line: str) -> str:
        """The whole reply. The server cuts long ones into packets of 4096 characters; the rest would otherwise answer the next question."""
        self._send(2, 2, line)
        text = part = self._receive()[1]
        while len(part) >= 4096:
            self.sock.settimeout(1)                                     # a reply of exactly 4096 characters has no second packet
            try:
                part = self._receive()[1]
            except TimeoutError:
                break
            finally:
                self.sock.settimeout(60)
            text += part
        return text


# ---------------------------------------------------------------- what the server needs
def paper(given: str | None, java: str, version: str = MINECRAFT) -> tuple[Path, str]:
    """(folder with paper.jar, prepared; name of the build)."""
    if given:
        jar = Path(given).expanduser().resolve()
        if not jar.is_file():
            raise Stop(f"There is no Paper jar at {jar}.", "Correct the path, or leave --paper out and it is downloaded.")
        told = mc_versions.of_jar(jar)
        if told and told["sure"] and told["version"] != version:
            raise Stop(f"{jar.name} is a server for Minecraft {told['version']}; the project is for {version}.", f"Leave --paper out and the right one is downloaded, or move the project: {command('version ' + mckit_version.fitting(told['version'])[0])}")
        import hashlib
        folder, name = cache() / f"paper-own-{hashlib.sha256(jar.read_bytes()).hexdigest()[:12]}", jar.name
        if not (folder / "paper.jar").is_file():
            folder.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(jar, folder / "paper.jar")
    else:
        ready = sorted((p.parent for p in cache().glob(f"paper-{version}-*/ready")), key=lambda p: int(p.name.rsplit("-", 1)[1]))
        if ready:
            folder, name = ready[-1], ready[-1].name
        else:
            build = mckit_prepare.ask_json(f"https://fill.papermc.io/v3/projects/paper/versions/{version}/builds/latest", "The Paper download service")
            try:
                file, name = build["downloads"]["server:default"], f"paper-{version}-{int(build['id'])}"
                url, check = file["url"], file["checksums"]["sha256"]
            except (KeyError, TypeError, ValueError):
                raise Stop("The Paper download service answered in an unknown form.", f"Download Paper {version} from papermc.io and pass it: --paper FILE") from None
            if not url.startswith("https://"):
                raise Stop("The Paper download service gave an unsafe address.", f"Download Paper {version} from papermc.io and pass it: --paper FILE")
            say(f"Getting {name} ({file.get('size', 0) // 2**20} MB, once for all projects) ...")
            folder = cache() / name
            mckit_prepare.fetch(url, folder / "paper.jar", check, "Paper")
    if not (folder / "ready").is_file():
        say("Preparing Paper, one to two minutes, only this time ...")
        run = subprocess.run([java, "-Dpaperclip.patchonly=true", f"-DbundlerRepoDir={folder}", "-jar", str(folder / "paper.jar")], cwd=folder, capture_output=True, text=True, timeout=1200)
        if run.returncode or not (folder / "libraries").is_dir():
            raise Stop("Paper could not prepare itself: " + ((run.stdout + run.stderr).strip().splitlines() or ["no output"])[-1][:300], f"Delete {folder} and run the same command again; it needs the internet once.")
        (folder / "ready").touch()
    return folder, name


def free_memory() -> int | None:
    """MB that programs can still take, where the system tells."""
    try:
        return int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) // 1024
    except (OSError, TypeError):
        return None


def megabytes(text: str) -> int:
    found = re.fullmatch(r"(\d+)([MmGg])", text)
    if not found or not 512 <= int(found[1]) * (1024 if found[2] in "Gg" else 1) <= 65536:
        raise Stop(f"--memory {text} does not work.", "Use 1G, 1500M or 2G.")
    return int(found[1]) * (1024 if found[2] in "Gg" else 1)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def taken(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


class Files(http.server.SimpleHTTPRequestHandler):
    """Serves the one resource pack and nothing else."""
    pack: Path

    def do_GET(self):                                                   # noqa: N802
        if self.path.split("?")[0] != "/pack.zip":
            return self.send_error(404)
        body = self.pack.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def running(folder: Path) -> dict | None:
    try:
        now = json.loads((folder / "running.json").read_text(encoding="utf-8"))
        Rcon(now["rcon"], now["password"]).run("list")
        return now
    except (OSError, ValueError, KeyError, ConnectionError):
        return None


def stop(project: Project) -> int:
    now = running(project.root / "server")
    if not now:
        say("The test server of this project is not running.")
        return 0
    try:
        Rcon(now["rcon"], now["password"]).run("stop")
    except ConnectionError:
        pass                                                            # it closes the line while it stops
    for _ in range(120):
        if not taken(now["port"]):
            say("Stopped. The world is kept in server/.")
            return 0
        time.sleep(0.5)
    raise Stop("The server did not stop within a minute.", f"End the Java process {now.get('pid')} in the task manager.")


def aside(folder: Path) -> Path:
    """A new place for worlds that are kept."""
    kept = folder / "old-worlds"
    kept.mkdir(exist_ok=True)
    target = kept / str(1 + max([int(p.name) for p in kept.iterdir() if p.name.isdigit()], default=0))
    target.mkdir()
    return target


def moved(folder: Path, ran: str, version: str) -> str:
    """The project moved to another version since this test server ran. A newer server takes the worlds over for good, so they are copied first.
    An older one cannot open them: then the copy from before comes back, or a new world begins. Returns a sentence for the user."""
    worlds = lambda place: [p for p in sorted(place.iterdir()) if p.name in ("world", "world.txt", ".paper", "version_history.json") or p.is_dir() and p.name.startswith("world_")]
    forth, kept = mc_versions.order(version) > mc_versions.order(ran), aside(folder)
    for item in worlds(folder):
        if not forth:
            item.rename(kept / item.name)
        elif item.is_dir():
            shutil.copytree(item, kept / item.name)
        else:
            shutil.copyfile(item, kept / item.name)
    (kept / "minecraft.txt").write_text(ran)
    if forth:
        return f"The test world goes along to Minecraft {version}. As it was under {ran} it is kept in {folder.name}/old-worlds/{kept.name}."
    known = sorted((int(p.parent.name), p.parent) for p in (folder / "old-worlds").glob("*/minecraft.txt") if p.read_text() == version)
    if not known:
        return f"A server of Minecraft {version} cannot open a world of {ran}, so the test world is new. The one of {ran} is kept in {folder.name}/old-worlds/{kept.name}."
    back = known[-1][1]
    for item in worlds(back):
        item.rename(folder / item.name)
    shutil.rmtree(back)
    return f"The test world of Minecraft {version} is back. The one of {ran} is kept in {folder.name}/old-worlds/{kept.name}."


def install(project: Project, state: dict, folder: Path, fresh: bool, real: bool = False, visit: bool = False) -> tuple[bool, str | None]:
    """Copy the results into the server folder. Returns (world is new, note about a world that was put aside).
    real: a server people play on. Its world stays once somebody has joined, and so do plugin settings that were edited there.
    visit: the worlds are new ones in visit/, and those of the test server are not touched."""
    note, version, home = None, mckit_version.of(project), folder / "visit" if visit else folder
    if visit:
        shutil.rmtree(home, ignore_errors=True)
        home.mkdir()
    has_map = "map" in state["parts"]
    regions = project.root / project.results / "map" / world_folders.dimension(version, world=f"{project.ns}_spawn") / "region"
    want = digest(*(f.read_bytes() for f in files_in(regions))) if has_map else "flat"
    mark = home / "world.txt"
    world = home / "world"
    if not visit and not real and world.exists() and (ran := world_folders.server_version(folder)) and ran != version:
        note = moved(folder, ran, version)
    if has_map and mckit_land.wanted(project):                          # the land stays when the map changes
        want = f"land {want}"
        note, fresh = mckit_land.install_world(project, home, want, fresh, real) or note, False
    if real and world_folders.visitors(world) and (not mark.is_file() or mark.read_text() != want):
        note, want = "Players have been in this world, so it stays as it is, with the old map. For the new map rename the folder world and run this again.", mark.read_text() if mark.is_file() else want
    elif world.exists() and (fresh or not mark.is_file() or mark.read_text() != want):
        target = aside(folder)
        target.rmdir()
        world.rename(target)
        note = f"The map changed, so the test world is new. The old one is kept in {folder.name}/old-worlds/{target.name}." if not fresh else f"New world. The old one is kept in {folder.name}/old-worlds/{target.name}."
    new = not world.exists()
    if new and has_map:
        shutil.copytree(regions, home / world_folders.dimension(version) / "region")
    (world / "datapacks").mkdir(parents=True, exist_ok=True)
    mark.write_text(want)
    for old in (world / "datapacks").glob("*-data.zip"):
        old.unlink()
    shutil.copyfile(project.root / project.results / f"{project.ns}-data.zip", world / "datapacks" / f"{project.ns}-data.zip")
    shutil.copyfile(project.root / project.results / f"{project.ns}-resources.zip", folder / "pack.zip")
    plugins = folder / "plugins"
    plugins.mkdir(exist_ok=True)
    listing = folder / "our-plugins.json"
    ours = project.root / project.results / "plugins"
    names = [f.relative_to(ours).as_posix() for f in files_in(ours)]    # jars, and settings of plugins from extra/plugins
    before = json.loads(listing.read_text(encoding="utf-8")) if listing.is_file() else {}
    before, edited = before if isinstance(before, dict) else dict.fromkeys(before), set()
    for name, sum_ in before.items():
        if ".." in Path(name).parts or Path(name).is_absolute() or not (plugins / name).is_file():
            continue
        if real and not name.endswith(".jar") and sum_ != digest((plugins / name).read_bytes()):
            edited.add(name)
        else:
            (plugins / name).unlink()
    for name in names:
        (plugins / name).parent.mkdir(parents=True, exist_ok=True)
        if name not in edited:
            shutil.copyfile(ours / name, plugins / name)
    write_json(listing, {name: digest((ours / name).read_bytes()) for name in names})
    return new, note


def plugin_names(folder: Path) -> list[str]:
    """What the plugins of a folder call themselves in the log."""
    out = []
    for jar in sorted(folder.glob("*.jar")) if folder.is_dir() else []:
        found = None
        try:
            with zipfile.ZipFile(jar) as z:
                for file in ("paper-plugin.yml", "plugin.yml"):
                    if file in z.namelist() and not found:
                        found = re.search(r"^name:\s*[\"']?([A-Za-z0-9_.-]+)", z.read(file).decode("utf-8", "replace"), re.M)
        except (OSError, zipfile.BadZipFile):
            pass
        out.append(found[1] if found else jar.stem)
    return out


def contents(pack: Path) -> dict[str, int] | None:
    """Name -> checksum of every file in a zip; two zips made at different times can hold the same."""
    try:
        with zipfile.ZipFile(pack) as z:
            return {i.filename: i.CRC for i in z.infolist()}
    except (OSError, zipfile.BadZipFile):
        return None


def model_packs(project: Project, folder: Path) -> list[str]:
    """Plugins with models write a resource pack of their own when they start. Players get one pack, so it belongs into the project."""
    new = []
    for name in mckit_build.PLUGIN_PACKS:
        made, kept = folder / "plugins" / name, project.root / "extra" / "plugins" / name
        found = contents(made)
        if found and found != contents(kept):
            kept.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(made, kept)
            new.append(name.split("/")[0])
    return new


def pack_question(project: Project) -> str:
    """What the game asks before it loads the pack, in the first language of the project."""
    more = {"en": "menus, items and effects", "vi": "menu, vật phẩm và hiệu ứng", "de": "Menüs, Gegenstände und Effekte", "fr": "menus, objets et effets", "es": "menús, objetos y efectos"}
    return json.dumps({"text": f"{project.name}: {more.get(project.languages[0], more['en'])}"})


def properties(project: Project, state: dict, port: int, rcon: int, password: str, pack_port: int, offline: bool, guest: bool = False) -> str:
    void = '{"layers"\\:[{"block"\\:"minecraft\\:air","height"\\:1}],"biome"\\:"minecraft\\:plains"}'
    sha = state["facts"]["sha1"]
    values = {"server-ip": "127.0.0.1", "server-port": port, "online-mode": str(not offline).lower(), "enable-rcon": "true", "rcon.port": rcon, "rcon.password": password, "level-name": "world", "level-type": "minecraft\\:flat",
              "generate-structures": "false", "spawn-protection": 0, "view-distance": 10, "simulation-distance": 5, "gamemode": "creative", "difficulty": "easy", "allow-flight": "true", "max-players": 8, "sync-chunk-writes": "false",
              "enable-command-block": "true", "motd": f"{slug_text(project.name)} (test)", "resource-pack": f"http\\://127.0.0.1\\:{pack_port}/pack.zip", "resource-pack-sha1": sha, "resource-pack-id": uuid.UUID(sha[:32]), "require-resource-pack": "false", "resource-pack-prompt": pack_question(project), "pause-when-empty-seconds": -1}
    grass = void.replace('minecraft\\:air","height"\\:1}', 'minecraft\\:bedrock","height"\\:1},{"block"\\:"minecraft\\:dirt","height"\\:3},{"block"\\:"minecraft\\:grass_block","height"\\:1}')
    values["generator-settings"] = void if "map" in state["parts"] else grass
    if world_folders.by_dimension(mckit_version.of(project)):           # since 26.3 a new server lets nobody in who is not on its list
        values["white-list"] = "false"
    if mckit_land.wanted(project):
        values |= mckit_land.settings()
    if guest:
        values["gamemode"] = "adventure" if "map" in state["parts"] else "survival"
    return "".join(f"{k}={v}\n" for k, v in values.items())


def paper_settings(project: Project, folder: Path) -> None:
    """The End only for a project with a land, no waiting between two joins, and ten minutes instead of one before Paper gives up a server
    that hangs: here it is mostly the computer that is busy. Since 26.4 all of this stands in one file. Paper adds the rest."""
    end = str(mckit_land.wanted(project)).lower()
    if mc_versions.order(mckit_version.of(project)) < (26, 4):
        (folder / "bukkit.yml").write_text(f"settings:\n  allow-end: {end}\n  connection-throttle: -1\n")
        if not (folder / "spigot.yml").exists():
            (folder / "spigot.yml").write_text("settings:\n  timeout-time: 600\n")
    else:
        (folder / "config").mkdir(exist_ok=True)
        (folder / "config" / "paper-global.yml").write_text(f"misc:\n  enable-end: {end}\n  connection-throttle: -1\nwatchdog:\n  timeout-seconds: 600\n")


def slug_text(text: str) -> str:
    return "".join(c if 32 <= ord(c) < 127 and c not in "\\\n" else f"\\u{ord(c):04X}" for c in text if ord(c) < 0x10000)


# ---------------------------------------------------------------- the run
class Log:
    def __init__(self, path: Path):
        self.path, self.at = path, 0

    def new(self) -> list[str]:
        try:
            with self.path.open("rb") as f:
                f.seek(self.at)
                data = f.read()
        except OSError:
            return []
        end = data.rfind(b"\n") + 1
        self.at += end
        return re.sub(r"\x1b\[[0-9;]*m", "", data[:end].decode("utf-8", "replace")).splitlines()          # Paper colours its console


def troubles(lines: list[str]) -> list[str]:
    """Real errors and warnings, without what every offline test server prints."""
    out = []
    for line in lines:
        found = LINE.match(line)
        if found and found[2] != "INFO" and not NOISE.search(found[3]) and not DUMP.match(found[3]):
            out.append(f"{found[2]}: {found[3][:300]}")
    return list(dict.fromkeys(out))


def smoke(project: Project, state: dict, rcon: Rcon, pack_port: int, log_lines: list[str], visitor: list[tuple[bool, str]] = ()) -> list[tuple[bool, str]]:
    """What the console can prove, together with what the pretended player found."""
    import hashlib
    ns, out = project.ns, []
    enabled = rcon.run("datapack list enabled")
    out.append((f"{ns}-data.zip" in enabled, "the data pack is loaded"))
    with urllib.request.urlopen(f"http://127.0.0.1:{pack_port}/pack.zip", timeout=10) as r:
        out.append((hashlib.sha1(r.read()).hexdigest() == state["facts"]["sha1"], "the resource pack is served with the right SHA-1"))
    if "dialog" in state["parts"]:
        out.append(("unknown" not in rcon.run(f"scoreboard players get #nobody {ns}.menu").lower(), "the menu command is registered"))
    console = rcon
    if mckit_land.wanted(project):
        out += mckit_land.smoke(project, console)
        rcon = mckit_land.at_the_map(console, project)
    if "map" in state["parts"]:
        import map_builder
        import numpy as np
        info = state["parts"]["map"]["result"]
        m = map_builder.load_schem(project.root / project.results / "map" / f"{ns}-spawn.schem")
        ys, zs, xs = np.nonzero(m.a)
        rng = np.random.default_rng(5)
        good, tested, dy = 0, 60, mckit_build.world_height(m)
        wrong = []
        area = f"{m.x0} {m.z0} {m.x0 + m.w - 1} {m.z0 + m.d - 1}"
        rcon.run(f"forceload add {area}")
        spots = [(x, z) for x in (m.x0, 0, m.x0 + m.w - 1) for z in (m.z0, 0, m.z0 + m.d - 1)]
        for _ in range(60):                                             # chunks load in the background
            if all("passed" in rcon.run(f"execute if loaded {x} 60 {z}").lower() for x, z in spots):
                break
            time.sleep(0.5)
        for i in rng.integers(0, len(ys), tested):
            x, y, z = int(xs[i]) + m.x0, int(ys[i]) + dy, int(zs[i]) + m.z0
            block = m.palette[m.a[ys[i], zs[i], xs[i]]].partition("[")[0]
            answer = rcon.run(f"execute if block {x} {y} {z} minecraft:{block}")
            good += "passed" in answer.lower()
            if "passed" not in answer.lower():
                wrong.append(f"{block} at {x} {y} {z}")
        out.append((good >= tested - 1, f"{good} of {tested} blocks of the map are where they belong" + (f" (not: {', '.join(wrong[:3])})" if wrong else "")))
        if "figure" in info["summary"]:
            standing = False
            for _ in range(30):
                rcon.run(f"forceload add {area}")                      # map/setup lets the area sleep again when it is done
                standing = "passed" in rcon.run(f"execute if entity @e[tag={ns}_map]").lower()
                if standing:
                    break
                time.sleep(0.5)
            out.append((standing, "the figures of the map are standing"))
        x, y, z = info["spawn"]
        if info.get("roof", y) > y + 2:                                 # a stand-in on the roof has to end up on the arrival point
            rcon.run(f'summon marker {x}.5 {info["roof"]} {z}.5 {{Tags:["{ns}_probe"]}}')
            rcon.run(f"execute as @e[type=marker,tag={ns}_probe] at @s run function {ns}:map/arrive")
            down = "passed" in rcon.run(f"execute positioned {x}.5 {y} {z}.5 if entity @e[type=marker,tag={ns}_probe,distance=..1]").lower()
            rcon.run(f"kill @e[type=marker,tag={ns}_probe]")
            out.append((down and "unknown" not in rcon.run(f"scoreboard players get #nobody {ns}.arrived").lower(), "players arrive below the roof, at the arrival point"))
        rcon.run(f'summon marker {x}.5 -63 {z}.5 {{Tags:["{ns}_probe"]}}')   # adventure mode puts players there while the arrival point is not loaded
        rcon.run(f"execute as @e[type=marker,tag={ns}_probe] at @s run function {ns}:map/arrive")
        up = "passed" in rcon.run(f"execute positioned {x}.5 {y} {z}.5 if entity @e[type=marker,tag={ns}_probe,distance=..1]").lower()
        rcon.run(f"kill @e[type=marker,tag={ns}_probe]")
        rcon.run(f"forceload remove {area}")
        rcon.run(f"forceload add {x} {z}")                               # as map/setup leaves it
        out.append((up, "nobody falls out of the world on arrival"))
    for name in plugin_names(project.root / project.results / "plugins"):
        out.append((any(f"Enabling {name}" in line for line in log_lines), f"the plugin {name} is enabled"))
    out += visitor
    bad, still = troubles(log_lines), max((int(m[1] or 0) for line in log_lines if (m := STALL.search(line))), default=0)
    if still:
        out.append((True, f"this computer was busy: the server stood still for {still} seconds"))
    out.append((not bad, "no errors or warnings in the server log" if not bad else f"{len(bad)} problems in the server log: " + " | ".join(bad[:4])))
    return out


def died(code: int, console: Path, when: str) -> tuple[str, str]:
    """Why a server is gone, and what to do. Linux ends the biggest program when no memory is left."""
    if code in (-9, 137):
        return f"This computer ran out of memory, and the system ended the server {when}.", "Close other programs (a browser frees most), or try --memory 800M."
    return f"The server ended {when}.", f"Look at the end of {console}: the last errors there say why."


def run(project: Project, a) -> int:
    folder, version = project.root / "server", mckit_version.of(project)
    guest, visit = getattr(a, "guest", None) or "", bool(getattr(a, "fresh_copy", False))
    accepted = (folder / "eula.txt").is_file() and "eula=true" in (folder / "eula.txt").read_text()
    if not a.accept_eula and not accepted:
        raise Stop("A Minecraft server may only start when you accept the Minecraft EULA (https://aka.ms/MinecraftEULA).", f"If you accept it: {command('try --accept-eula' + (' --smoke' if a.smoke else ''))}")
    for name in (a.player, guest):
        if name and not re.fullmatch(r"\w{1,16}", name):
            raise Stop(f"{name!r} is not a Minecraft name.", "Use the name shown in the game, 3 to 16 letters, digits or _.")
    if guest and guest.lower() == (a.player or "").lower():
        raise Stop(f"{guest} cannot be both, the guest without rights and the player with them.", "Give two names, or leave --player out.")
    memory = megabytes(a.memory)
    java, have = mckit_version.java_tool("java", need := mckit_version.java(version))
    if have < need:
        raise Stop(f"The test server needs Java {need}{f'; this computer has Java {have}' if have else ''}.", f"Get it, no administrator rights needed: {command('prepare --java')}")
    folder = project.generated("server")
    if running(folder):
        raise Stop("The test server of this project is already running.", f"Join localhost, or stop it first: {command('try --stop')}")
    if taken(a.port):
        raise Stop(f"Port {a.port} is in use, probably by another Minecraft server.", f"Stop that one, or use another port: --port {a.port + 1}, then join localhost:{a.port + 1}.")
    free = free_memory()
    if free is not None and free < memory + 500:
        raise Stop(f"Only {free} MB of memory are free; the test server needs about {memory + 500}.", "Close other programs (a browser frees most), or try --memory 800M." if memory > 800 else "Close other programs and run the same command again.")
    jar, build_name = paper(a.paper, java, version)
    state = mckit_build.build(project, quiet=True)                      # after Paper, so that the plugin can be compiled
    new, note = install(project, state, folder, a.fresh, visit=visit)
    if note:
        say(note)
    (folder / "eula.txt").write_text("# Accepted by the user through mckit try --accept-eula\neula=true\n")
    rcon_port, password = free_port(), secrets.token_hex(16)
    Files.pack = folder / "pack.zip"
    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Files)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    # The pretended player of --smoke has no Minecraft account, and only this computer can connect.
    (folder / "server.properties").write_text(properties(project, state, a.port, rcon_port, password, web.server_port, a.offline or a.smoke, bool(guest) or a.smoke), encoding="latin-1", errors="replace")
    paper_settings(project, folder)
    world_folders.heal(folder / "world")                                    # the last test may have been ended while it made its worlds
    console = folder / "console.log"
    began, log, lines, checks, visitors = time.time(), Log(console), [], [], []
    say(f"Starting {build_name} ...")
    out = console.open("wb")
    extra = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    # The switch: Paper waits 30 seconds before it takes over an old world, so that nobody forgets the copy. install() made one.
    server = subprocess.Popen([java, "-Xms256M", f"-Xmx{memory}M", "-XX:+UseG1GC", f"-DbundlerRepoDir={jar}", "-Dfile.encoding=UTF-8", "-Dpaper.disableMigrationDelay=true", "-jar", str(jar / "paper.jar"), "--nogui",
                               *(["--universe", "visit"] if visit else [])], cwd=folder, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, **extra)
    ended = threading.Event()

    def leave(*_):
        ended.set()
    before = {s: signal.signal(s, leave) for s in (signal.SIGINT, signal.SIGTERM)} if threading.current_thread() is threading.main_thread() else {}
    rcon, clean, again = None, False, False
    try:
        spoke = began
        while not any("Done (" in line for line in lines):
            if more := log.new():
                lines, spoke = lines + more, time.time()
            if server.poll() is not None:
                if server.returncode in (-9, 137):                          # ended from outside; what the log says is not the reason
                    raise Stop(*died(server.returncode, console, "while it was starting"))
                bad = troubles(lines) or [line for line in lines if line.strip()][-3:]
                raise Stop("The server stopped while starting: " + " | ".join(bad[:4]), f"Usually a file of the data pack is wrong: run {command('check')}. The whole log: {console}")
            if ended.is_set():
                return 130
            if time.time() - spoke > 300 or time.time() - began > 1200:      # a slow computer may take long, as long as something happens
                raise Stop("The server did not finish starting: " + ("nothing happened for five minutes." if time.time() - spoke > 300 else "twenty minutes were not enough."), f"Look into {console}; often the computer is out of memory.")
            time.sleep(0.25)
        rcon = Rcon(rcon_port, password)
        write_json(folder / "running.json", {"pid": server.pid, "port": a.port, "rcon": rcon_port, "password": password, "version": version, "guest": guest, "worlds": "visit" if visit else "."})
        if os.name != "nt":
            (folder / "running.json").chmod(0o600)
        hour = state["parts"].get("map", {}).get("result", {}).get("time")
        rules = ("gamerule spawn_mobs false", "gamerule advance_weather false", "gamerule advance_time false", f"time set {5000 if hour is None else hour}")
        for line in () if mckit_land.wanted(project) else rules[:"map" in state["parts"]] if guest else rules:      # a guest finds the rules of the finished server
            rcon.run(line)
        if "map" in state["parts"]:                                       # not only in a new world: a first start that broke off leaves one without an arrival point
            rcon.run(f"scoreboard objectives add {project.ns}.world dummy")
            if new or "passed" not in rcon.run(f"execute if score #ready {project.ns}.world matches 1").lower():
                rcon.run(f"function {project.ns}:map/setup")
                rcon.run(f"scoreboard players set #ready {project.ns}.world 1")
        started = time.time() - began
        models = model_packs(project, folder) if not getattr(a, "restarted", False) else []
        if models:
            say(f"{', '.join(models)} made a resource pack for its models. It is now in extra/plugins and becomes part of the project: starting once more ...")
            again = True
        if a.player and not again:
            answer = rcon.run(f"op {a.player}")
            if "not exist" in answer or "unknown" in answer.lower():
                say(f"Note: the server does not know the player {a.player} yet; operator rights are given when that player joins.")
        if guest and not again:
            rcon.run(f"deop {guest}")                                    # he may have had rights in an earlier test
        if again:
            pass
        elif a.smoke:
            try:
                visitor = mckit_visit.evening(project, state, rcon, a.port, version, max(1, min(4, started / 30)))      # first: he has to find the server empty
                mckit_visit.forget(folder / "world", rcon)
                lines += log.new()
                checks = smoke(project, state, rcon, web.server_port, lines, visitor)
            except OSError:                                              # the line to the server broke in the middle of a question
                try:
                    server.wait(10)
                except subprocess.TimeoutExpired:
                    raise Stop("The server does not answer any more.", f"Look at the end of {console}, then run the same command again.") from None
                raise Stop(*died(server.returncode, console, "in the middle of the test")) from None
        else:
            where = "localhost" + (f":{a.port}" if a.port != 25565 else "")
            say(f"\nReady after {started:.0f} s. In Minecraft {version}: Multiplayer, Direct Connection, type  {where}  and accept the resource pack.")
            if guest:
                say(f"{guest} plays without operator rights and without the test kit" + (", in worlds nobody has been in; they are deleted at the end." if visit else "."))
            say(f"Stop it with: {command('try --stop')}   (or Ctrl+C here)" + ("" if not sys.stdin or not sys.stdin.isatty() else "\nServer commands can be typed here."))
            if sys.stdin and sys.stdin.isatty():
                threading.Thread(target=typed, args=(rcon_port, password, ended), daemon=True).start()
            while server.poll() is None and not ended.is_set():
                fresh = log.new()
                lines = (lines + fresh)[-4000:]
                for problem in troubles(fresh):
                    say(f"  {problem}")
                for line in fresh:
                    seen = re.search(r"\]: (\w{1,16}) joined the game", line)
                    if seen and seen[1] not in visitors:
                        visitors.append(seen[1])
                        say(f"  {seen[1]} joined")
                        if seen[1].lower() == a.player.lower() if a.player else len(visitors) == 1 and not guest:      # only this computer can connect, so the first one is the user
                            rcon.run(f"op {seen[1]}")
                            if "pack" in state["parts"]:
                                time.sleep(2)
                                rcon.run(f"execute as {seen[1]} at @s run function {project.ns}:start/kit")
                time.sleep(0.5)
    finally:
        if server.poll() is None:
            say("Stopping the server ...")
            try:
                (rcon or Rcon(rcon_port, password)).run("stop")
            except (OSError, ConnectionError):
                server.terminate()
            try:
                server.wait(60)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
        clean = server.returncode == 0
        out.close()
        web.shutdown()
        (folder / "running.json").unlink(missing_ok=True)
        if visit:
            shutil.rmtree(folder / "visit", ignore_errors=True)
        elif a.smoke:
            mckit_visit.forget(folder / "world")
        for s, old in before.items():
            signal.signal(s, old)
    if again:
        a.accept_eula, a.fresh, a.restarted = True, False, True         # said yes a minute ago; once is enough
        return run(project, a)
    lines += log.new()
    if a.smoke:
        checks.append((clean, "the server stopped cleanly"))
    ok = all(good for good, _ in checks)
    people = [name for name in visitors if name.lower() != guest.lower()]      # a guest is mostly a program; it does not count as somebody who has seen the server
    report = {"kind": "smoke" if a.smoke else "played" if people else "started", "server": build_name, "java": have, "start_seconds": round(started, 1), "players": len(people), "checks": [{"ok": g, "what": t} for g, t in checks], "problems": troubles(lines)[:20]}
    write_json(folder / "report.json", report)
    state = project.state()
    earlier = state.get("try", {}) if state.get("try", {}).get("joined") == state["joined"] else {}       # a visit does not erase the load test of the same build
    state["try"] = {**report, "joined": state["joined"], "checks": report["checks"] or earlier.get("checks", []), "players": max(report["players"], earlier.get("players", 0))}
    if a.smoke and ok or people:
        state.setdefault("done", {})["try"] = state["joined"]
    write_json(project.root / "build" / "state.json", state)
    if a.smoke:
        say(f"\n{'Passed' if ok else 'Failed'}: {build_name}, started in {started:.0f} s")
        for good, text in checks:
            say(f"  {'ok ' if good else 'BAD'} {text}")
        say(f"\nNext: {command('try') + '   (walk through it yourself)' if ok else 'correct the lines marked BAD; the whole log is server/console.log'}")
        return 0 if ok else 1
    say("Stopped. The world is kept in server/.")
    return 0


def typed(port: int, password: str, ended: threading.Event) -> None:
    """Lines from the keyboard go to the server console."""
    console = Rcon(port, password)
    for line in iter(functools.partial(sys.stdin.readline), ""):
        line = line.strip().removeprefix("/")
        if line == "stop":
            return ended.set()
        if line:
            try:
                say(console.run(line))
            except (OSError, ConnectionError):
                return


