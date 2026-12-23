#!/usr/bin/env python3
"""A real Minecraft 1.21.11 client that an AI assistant can look through and use. It answers in text and pictures.

  ai_client.py prepare --yes               get the game from Mojang, Fabric Loader and the MCKit Eyes mod; once
  ai_client.py start --server localhost    start it (without a window where there is no screen) and join
  ai_client.py state | screen | texts      what is going on, in words
  ai_client.py command /menu               then: click "Shop", wait_for screen Shop, shot shop.jpg --no-hud
  ai_client.py play test.txt               a list of steps with expectations, a report and a contact sheet
  ai_client.py stop
Every command has --help. The guide is references/ai-test-client.md.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mckit_project import KIT, Stop, cache, say  # noqa: E402
from plain_java import plain_java  # noqa: E402

GAME = "1.21.11"
GAME_JSON = ("https://piston-meta.mojang.com/v1/packages/4d5135cf09ae5cffc9af649d7a5ab24934ebca7b/1.21.11.json", "4d5135cf09ae5cffc9af649d7a5ab24934ebca7b")
JAVA_LIST = "https://launchermeta.mojang.com/v1/products/java-runtime/2ec0cc96c44e5a76b9c8b7c39df7210883d12871/all.json"
ASSETS = "https://resources.download.minecraft.net"
FABRIC = "https://maven.fabricmc.net"
# Fabric Loader 0.20.1 and what it needs: (path, bytes, SHA-256)
LOADER = (
    ("org/ow2/asm/asm/9.10.1/asm-9.10.1.jar", 126151, "ed825d10ab1399c8c0cb669e688cf0c8c82629b4c8399b58352b68e92ca10fcb"),
    ("org/ow2/asm/asm-analysis/9.10.1/asm-analysis-9.10.1.jar", 35140, "dede75a21306b65974ecd8f87114ff6970f09fb794157a4ca09ab25c888c2bfc"),
    ("org/ow2/asm/asm-commons/9.10.1/asm-commons-9.10.1.jar", 74840, "6d0abefb7cbf972ea16edb37ec14835372505063a45f976ab7ea889ed9497895"),
    ("org/ow2/asm/asm-tree/9.10.1/asm-tree-9.10.1.jar", 51958, "3dfb0d5b6a106cd40b5b250e39935fbf2f927f4477546a5369a3ac609cf0506b"),
    ("org/ow2/asm/asm-util/9.10.1/asm-util-9.10.1.jar", 95628, "1bb99d091fba2597dc6d51193e9bbcf0d8447e7ed96bd8f0198b18152f09655c"),
    ("net/fabricmc/sponge-mixin/0.17.5+mixin.0.8.7/sponge-mixin-0.17.5+mixin.0.8.7.jar", 1551593, "03f0065023bfc3045d71bfb99872451d9ad5a0800a5a0dac34ab8c7d5c134f5d"),
    ("net/fabricmc/intermediary/1.21.11/intermediary-1.21.11.jar", 797685, "886da9b21bf26b24a18960ec868612630821f161d7e8b23cd64bbaa51298cabc"),
    ("net/fabricmc/fabric-loader/0.20.1/fabric-loader-0.20.1.jar", 1988880, "d0c5a082e07410aaff9de7ab196aa6b4236002870f9ba3ad5c1260fcce5110ad"),
)
MOD_NAME = "mckit-eyes-1.0.0.jar"
MOD_URL = f"https://salyys1.github.io/minecraftkit/downloads/{MOD_NAME}"
MOD_SHA256 = "52be4672623dc0da4f763ae78fd598c85a994ea7be6edab3587a7c87919ac169"
PLAYER = "MCKitEyes"
MARK = "-Dmckit.eyes.name="                                  # in the command line of our client, so that only ours is ever stopped
# Lines the client must have; the user's own changes to all other options stay.
OPTIONS = {"pauseOnLostFocus": "false", "onboardAccessibility": "false", "skipMultiplayerWarning": "true", "joinedFirstServer": "true", "tutorialStep": "none",
           "narrator": "0", "enableVsync": "false", "soundCategory_master": "0.0", "chunkSectionFadeInTime": "0.0", "inactivityFpsLimit": '"minimized"'}
FIRST_OPTIONS = {"version": "4671", "maxFps": "260", "renderDistance": "8", "simulationDistance": "5", "guiScale": "3", "bobView": "false", "fovEffectScale": "0.0",
                 "menuBackgroundBlurriness": "2", "lang": "en_us", "musicToast": '"never"'}


# ---------------------------------------------------------------- places
def root() -> Path:
    return cache() / "ai-client"


def run_folder(name: str) -> Path:
    if not re.fullmatch(r"[a-z0-9_-]{1,30}", name):
        raise Stop(f"{name!r} is no name for a client.", "Use a-z, 0-9, - and _.")
    return root() / "run" / name


def system() -> str:
    return {"Windows": "windows", "Darwin": "osx"}.get(platform.system(), "linux")


def digest(path: Path, kind: str) -> str:
    h = hashlib.new(kind)
    with path.open("rb") as f:
        while part := f.read(1 << 20):
            h.update(part)
    return h.hexdigest()


def megabytes(size: float) -> str:
    return f"{size / 1e6:.0f} MB" if size >= 1e6 else f"{size / 1e3:.0f} KB"


# ---------------------------------------------------------------- downloads
class File:
    def __init__(self, path: Path, url: str, size: int, kind: str, check: str, group: str):
        self.path, self.url, self.size, self.kind, self.check, self.group = path, url, size, kind, check, group

    def good(self, path: Path | None = None) -> bool:
        path = path or self.path
        return path.is_file() and path.stat().st_size == self.size and digest(path, self.kind) == self.check


def fetch(url: str, tries: int = 3) -> bytes:
    for left in range(tries - 1, -1, -1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "MCKit-ai-client/1.0"}), timeout=60) as r:
                return r.read()
        except (OSError, urllib.error.URLError) as error:
            if not left:
                raise Stop(f"{url} could not be downloaded: {error}", "Check the internet connection and run the same command again; finished files are kept.") from None
            time.sleep(2)
    raise AssertionError


def store(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.part")
    draft.write_bytes(data)
    draft.replace(path)


def checked(url: str, sha1: str) -> bytes:
    data = fetch(url)
    if hashlib.sha1(data).hexdigest() != sha1:
        raise Stop(f"{url} is not the expected file.", "Run the command again; if it stays like this, the kit needs an update.")
    return data


def json_file(path: Path, url: str, sha1: str) -> dict:
    if not path.is_file() or digest(path, "sha1") != sha1:
        store(path, checked(url, sha1))
    return json.loads(path.read_text(encoding="utf-8"))


def allowed(rules: list | None) -> bool:
    """Mojang's rules: the last one that fits decides."""
    answer = not rules
    for rule in rules or []:
        wanted = rule.get("os", {}).get("name")
        if not rule.get("features") and wanted in (None, system()):
            answer = rule["action"] == "allow"
    return answer


def fitting(name: str) -> bool:
    """No native libraries of other processors. ARM keeps the common ones too: not every library has its own for ARM."""
    if "natives-" not in name:
        return True
    arm = platform.machine().lower() in ("arm64", "aarch64")
    return not name.endswith("-x86") and (arm or not name.endswith("-arm64"))


def game_files(meta: dict) -> tuple[list[File], list[Path]]:
    """(everything to download, class path)."""
    base, files, path = root(), [], []
    ours = {re.sub(r"/[^/]+/[^/]+$", "", p) for p, _, _ in LOADER}
    for library in meta["libraries"]:
        artifact = library["downloads"].get("artifact")
        if not artifact or not allowed(library.get("rules")) or not fitting(library["name"]) or re.sub(r"/[^/]+/[^/]+$", "", artifact["path"]) in ours:
            continue
        files.append(File(base / "libraries" / artifact["path"], artifact["url"], artifact["size"], "sha1", artifact["sha1"], "game libraries"))
        path.append(files[-1].path)
    for name, size, check in LOADER:
        files.append(File(base / "libraries" / name, f"{FABRIC}/{name}", size, "sha256", check, "Fabric Loader"))
        path.append(files[-1].path)
    client = meta["downloads"]["client"]
    files.append(File(base / "versions" / f"{GAME}.jar", client["url"], client["size"], "sha1", client["sha1"], "game"))
    return files, path + [files[-1].path]


def wanted_asset(name: str, sounds: bool, languages: set[str]) -> bool:
    if name == "minecraft/sounds.json" or name.endswith(".ogg"):
        return sounds
    language = re.fullmatch(r"(?:minecraft|realms)/lang/(\w+)\.json", name)
    return not language or language[1] in languages


def asset_files(meta: dict, sounds: bool, languages: set[str]) -> tuple[list[File], dict]:
    index = meta["assetIndex"]
    everything = json_file(root() / "assets" / "indexes" / f"{index['id']}.json", index["url"], index["sha1"])["objects"]
    chosen = {name: one for name, one in everything.items() if wanted_asset(name, sounds, languages)}
    files = {one["hash"]: File(root() / "assets" / "objects" / one["hash"][:2] / one["hash"], f"{ASSETS}/{one['hash'][:2]}/{one['hash']}", one["size"], "sha1", one["hash"], "assets") for one in chosen.values()}
    return list(files.values()), {"objects": chosen}


def find_java() -> str | None:
    """Java 21: MCKIT_JAVA, JAVA_HOME, the PATH, the usual folders, then the one `prepare` downloaded."""
    exe = "java.exe" if os.name == "nt" else "java"
    places = [os.environ.get("MCKIT_JAVA"), str(Path(os.environ["JAVA_HOME"], "bin", exe)) if os.environ.get("JAVA_HOME") else None, shutil.which("java")]
    for folder, pattern in (("/usr/lib/jvm", f"*21*/bin/{exe}"), ("/Library/Java/JavaVirtualMachines", f"*21*/Contents/Home/bin/{exe}"), ("C:/Program Files/Eclipse Adoptium", f"*21*/bin/{exe}"), ("C:/Program Files/Java", f"*21*/bin/{exe}")):
        places += [str(p) for p in sorted(Path(folder).glob(pattern))]
    places += [str(p) for p in (root() / "java" / "bin" / exe, root() / "java" / "jre.bundle" / "Contents" / "Home" / "bin" / exe)]
    for path in dict.fromkeys(plain_java(p) for p in places if p and Path(p).is_file()):
        try:
            answer = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=60).stderr
        except (OSError, subprocess.TimeoutExpired):
            continue
        if re.search(r'version "21[.\"]', answer):
            return path
    return None


def java_files() -> tuple[list[File], list[Path], dict[Path, str]]:
    """Mojang's own Java 21 for this system: (files, files to mark as programs, links)."""
    arm = platform.machine().lower() in ("arm64", "aarch64")
    key = {"linux": "linux", "osx": "mac-os-arm64" if arm else "mac-os", "windows": "windows-arm64" if arm else "windows-x64"}[system()]
    entry = json.loads(fetch(JAVA_LIST))[key]["java-runtime-delta"]
    if not entry:
        raise Stop("Mojang offers no Java 21 for this computer.", "Install Java 21 (for example from adoptium.net) and run the command again.")
    manifest = entry[0]["manifest"]
    files, programs, links = [], [], {}
    for name, one in json.loads(checked(manifest["url"], manifest["sha1"]))["files"].items():
        place = root() / "java" / name
        if ".." in Path(name).parts or Path(name).is_absolute():
            raise Stop("The Java download names an unsafe path.", "Install Java 21 yourself.")
        if one["type"] == "file":
            raw = one["downloads"]["raw"]
            files.append(File(place, raw["url"], raw["size"], "sha1", raw["sha1"], "Java 21"))
            if one.get("executable"):
                programs.append(place)
        elif one["type"] == "link":
            links[place] = one["target"]
    return files, programs, links


def old_places(given: str | None) -> list[Path]:
    """Folders of other launchers on this computer: their files are checked and reused, never changed."""
    home = Path.home()
    usual = {"windows": Path(os.environ.get("APPDATA", home)) / ".minecraft", "osx": home / "Library/Application Support/minecraft"}.get(system(), home / ".minecraft")
    return [p for p in ([Path(given).expanduser()] if given else []) + [usual] if p.is_dir()]


def twin(file: File, places: list[Path]) -> Path | None:
    """The same file in another launcher's folder."""
    try:
        inside = file.path.relative_to(root()).as_posix()
    except ValueError:
        return None
    for place in places:
        names = [inside] + ([f"versions/{GAME}/{GAME}.jar", "client.jar"] if inside.startswith("versions/") else [])
        for name in names:
            if (place / name).is_file() and file.good(place / name):
                return place / name
    return None


def mod_jar() -> Path:
    """The mod of this kit; an installed skill has no site folder and downloads it, checked against the hash above."""
    own = os.environ.get("MCKIT_EYES_JAR")
    if own:
        return Path(own)
    for place in (KIT / "site" / "downloads" / MOD_NAME, root() / MOD_NAME):
        if place.is_file() and digest(place, "sha256") == MOD_SHA256:
            return place
    data = fetch(MOD_URL)
    if hashlib.sha256(data).hexdigest() != MOD_SHA256:
        raise Stop("The downloaded MCKit Eyes mod is not the one this kit expects.", "Update MCKit, or build client-mod/ yourself and set MCKIT_EYES_JAR to the jar.")
    store(root() / MOD_NAME, data)
    return root() / MOD_NAME


def prepare(a) -> int:
    if system() == "linux" and platform.machine().lower() not in ("x86_64", "amd64"):
        raise Stop("Mojang has no Linux client for this processor.", "Use a 64-bit Intel or AMD computer, Windows or a Mac. The protocol bot in bot/ also runs here.")
    base = root()
    meta = json_file(base / "versions" / f"{GAME}.json", *GAME_JSON)
    files, _ = game_files(meta)
    languages = {"en_us", *(a.lang or ["vi_vn"])}
    assets, index = asset_files(meta, a.sounds, languages)
    files += assets
    java, programs, links = find_java(), [], {}
    if not java:
        extra, programs, links = java_files()
        files += extra
    missing = [f for f in files if not f.good()]
    places = old_places(a.reuse)
    copies = {f.path: found for f in missing if (found := twin(f, places))}
    load = [f for f in missing if f.path not in copies]
    groups: dict[str, list[int]] = {}
    for f in load:
        groups.setdefault(f.group, []).append(f.size)
    say(f"Minecraft {GAME} for tests, in {base}")
    say(f"  ready: {len(files) - len(missing)} of {len(files)} files" + (f"; {len(copies)} files are taken from another launcher on this computer" if copies else ""))
    for group, sizes in groups.items():
        say(f"  to download: {group}, {len(sizes)} files, {megabytes(sum(sizes))}")
    say(f"  Java: {java or 'Java 21 from Mojang (in the list above)'}")
    if load and not a.yes:
        say(f"Altogether {megabytes(sum(f.size for f in load))} from the servers of Mojang and Fabric. Using the game means accepting the Minecraft EULA, https://aka.ms/MinecraftEULA")
        say("Nothing was downloaded yet. To do it: ai_client.py prepare --yes")
        return 1

    for f in missing:
        if f.path in copies:
            f.path.parent.mkdir(parents=True, exist_ok=True)
            f.path.unlink(missing_ok=True)
            try:
                os.link(copies[f.path], f.path)                         # the same file on the same disk needs its space once
            except OSError:
                shutil.copyfile(copies[f.path], f.path)

    def get(f: File) -> int:
        data = fetch(f.url)
        if len(data) != f.size or hashlib.new(f.kind, data).hexdigest() != f.check:
            raise Stop(f"{f.url} arrived damaged.", "Run the same command again.")
        store(f.path, data)
        return f.size

    done, total, told = 0, sum(f.size for f in load) or 1, time.time()
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for size in pool.map(get, load):
            done += size
            if time.time() - told > 5:
                told = time.time()
                say(f"  {done * 100 // total} %")
    for place in programs:
        place.chmod(0o755)
    for place, goal in links.items():
        place.parent.mkdir(parents=True, exist_ok=True)
        if not place.is_symlink() and not place.exists():
            place.symlink_to(goal)
    store(base / "assets" / "indexes" / "mckit.json", json.dumps(index).encode())
    mod = mod_jar()
    say(f"  mod: {mod.name}")
    if system() == "linux" and not has_display() and not shutil.which("Xvfb"):
        say("Missing: Xvfb, the invisible screen. Install it: apt install xvfb libgl1-mesa-dri libglx-mesa0   (Fedora: dnf install xorg-x11-server-Xvfb mesa-dri-drivers)")
        return 1
    say("Everything is there and checked. Next: ai_client.py start --server localhost")
    return 0


# ---------------------------------------------------------------- processes
def has_display() -> bool:
    return system() != "linux" or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def command_line(pid: int) -> str:
    """The command line of a process, or an empty text when it is gone."""
    try:
        if system() == "linux":
            text = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
            state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
            return "" if state == "Z" else text
        if system() == "osx":
            return subprocess.run(["ps", "-ww", "-p", str(pid), "-o", "command="], capture_output=True, text=True, timeout=20).stdout
        return subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"], capture_output=True, text=True, timeout=60).stdout
    except (OSError, IndexError, subprocess.TimeoutExpired):
        return ""


def record(folder: Path) -> dict:
    """What `start` wrote about the running client; empty when it is gone."""
    try:
        now = json.loads((folder / "client.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return now if MARK in command_line(now.get("pid", 0)) else {}


def end(pid: int, mark: str, patience: float = 10) -> None:
    """Asks a process of ours to end, then insists. A process number that now belongs to somebody else is left alone."""
    for sign in (signal.SIGTERM, getattr(signal, "SIGKILL", signal.SIGTERM)):
        if mark not in command_line(pid):
            return
        try:
            os.kill(pid, sign)
        except OSError:
            return
        until = time.time() + patience
        while time.time() < until and mark in command_line(pid):
            time.sleep(0.2)


def reap(pid: int) -> None:
    try:
        os.waitpid(pid, os.WNOHANG)
    except (OSError, AttributeError):
        pass


def free_memory() -> int | None:
    try:
        return int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) // 1024
    except (OSError, TypeError):
        return None


def resident(pid: int) -> int | None:
    try:
        return int(re.search(r"VmRSS:\s+(\d+)", Path(f"/proc/{pid}/status").read_text())[1]) // 1024
    except (OSError, TypeError):
        return None


def write_options(folder: Path, changes: dict[str, str]) -> None:
    path = folder / "options.txt"
    lines = dict(line.split(":", 1) for line in path.read_text(encoding="utf-8").splitlines() if ":" in line) if path.is_file() else dict(FIRST_OPTIONS)
    lines.update(OPTIONS | changes)
    path.write_text("".join(f"{k}:{v}\n" for k, v in lines.items()), encoding="utf-8")


def invisible_screen(size: str) -> tuple[subprocess.Popen, str]:
    """Xvfb picks a free number itself and ends when the client leaves it, so it cannot be left over."""
    if not shutil.which("Xvfb"):
        raise Stop("There is no screen here and Xvfb, the invisible one, is not installed.", "apt install xvfb libgl1-mesa-dri libglx-mesa0   (Fedora: dnf install xorg-x11-server-Xvfb mesa-dri-drivers)")
    read, write = os.pipe()
    process = subprocess.Popen(["Xvfb", "-displayfd", str(write), "-screen", "0", f"{size}x24", "-nolisten", "tcp", "-terminate", "+extension", "GLX"],
                               pass_fds=(write,), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    os.close(write)
    with os.fdopen(read) as answer:
        number = answer.readline().strip()
    if not number:
        raise Stop("Xvfb did not start.", "Run `Xvfb :90` by hand to see its message.")
    return process, f":{number}"


def drawing_threads() -> int:
    """Processors that are free now. A picture waits for its slowest thread, so more threads than that make it slower."""
    cores = os.cpu_count() or 2
    try:
        cores -= int(os.getloadavg()[0])
    except (OSError, AttributeError):
        pass
    return max(2, min(8, cores))


def java_command(a, folder: Path, java: str, path: list[Path]) -> list[str]:
    width, height = a.size.split("x")
    heap = max(420, a.memory - 600)                                     # the rest is memory outside the heap: textures, buffers, code
    line = [java, f"-Xmx{heap}m", "-Xms200m", "-Xss768k", "-XX:+UseSerialGC", "-XX:MinHeapFreeRatio=10", "-XX:MaxHeapFreeRatio=25", "-XX:MaxDirectMemorySize=256m",
            "-XX:ReservedCodeCacheSize=128m", "-XX:-UsePerfData",
            MARK + a.name, f"-Dmckit.eyes.idle-exit={a.idle_exit}", f"-Dmckit.eyes.invisible={str(a.invisible).lower()}",
            f"-Dmckit.eyes.no-sounds={str(not a.sounds).lower()}", "-Djava.awt.headless=true", "-Dfile.encoding=UTF-8", "-Dstdout.encoding=UTF-8",
            f"-Djava.library.path={folder / 'natives'}", f"-Djna.tmpdir={folder / 'natives'}", f"-Dorg.lwjgl.system.SharedLibraryExtractPath={folder / 'natives'}", f"-Dio.netty.native.workdir={folder / 'natives'}",
            "-DFabricMcEmu= net.minecraft.client.main.Main ", "-Dfabric.skipMcProvider=false", "-Dminecraft.launcher.brand=mckit", "-Dminecraft.launcher.version=1"]
    if system() == "osx":
        line.append("-XstartOnFirstThread")
    return line + ["-cp", os.pathsep.join(map(str, path)), "net.fabricmc.loader.impl.launch.knot.KnotClient", "--username", a.player, "--version", GAME, "--gameDir", str(folder),
                   "--assetsDir", str(root() / "assets"), "--assetIndex", "mckit", "--accessToken", "0", "--userProperties", "{}", "--versionType", "MCKit", "--width", width, "--height", height]


def start(a) -> int:
    folder = run_folder(a.name)
    if a.idle_exit < 0 or not re.fullmatch(r"\d{2,5}x\d{2,5}", a.size) or not 900 <= a.memory <= 16000 or not re.fullmatch(r"\w{3,16}", a.player):
        raise Stop("One of the options has an impossible value.", "--size 1280x720, --memory 1200 (megabytes, at least 900), --player with 3 to 16 letters, --idle-exit 0 or more minutes.")
    now = record(folder)
    if now:
        say(f"The client {a.name!r} already runs (process {now['pid']}).")
        if a.pack:
            raise Stop("--pack works only when the client starts.", f"Copy the pack to {folder / 'resourcepacks'} and use: ai_client.py packs --use NAME.zip")
    else:
        launch(a, folder)
    if a.server:
        return perform(a, ["connect", a.server, "--packs", a.packs])
    return 0


def launch(a, folder: Path) -> None:
    began = time.time()
    meta_path, index = root() / "versions" / f"{GAME}.json", root() / "assets" / "indexes" / "mckit.json"
    if not meta_path.is_file() or not index.is_file():
        raise Stop("The game is not prepared yet.", "ai_client.py prepare")
    files, path = game_files(json.loads(meta_path.read_text(encoding="utf-8")))
    gone = [f for f in files if not f.path.is_file() or f.path.stat().st_size != f.size]
    java = find_java()
    if gone or not java:
        raise Stop(f"{len(gone)} game files are missing." if gone else "Java 21 is missing.", "ai_client.py prepare --yes")
    free = free_memory()
    if free is not None and free < a.memory - 300 and not a.force:
        raise Stop(f"Only {free} MB of memory are free, the client needs about {a.memory}.", "Close something, use --memory 1000, or --force to try anyway.")
    for name in ("mods", "resourcepacks", "natives", "logs"):
        (folder / name).mkdir(parents=True, exist_ok=True)
    jar = mod_jar()
    for old in (folder / "mods").glob("mckit-eyes-*.jar"):
        old.unlink()
    shutil.copyfile(jar, folder / "mods" / MOD_NAME)
    for extra in a.mod or []:
        shutil.copyfile(extra, folder / "mods" / Path(extra).name)
    changes = {"lang": a.language} if a.language else {}
    changes["resourcePacks"] = json.dumps(["vanilla", *(f"file/{copy_pack(Path(p), folder).name}" for p in a.pack or [])])
    write_options(folder, changes)
    control = folder / "mckit-eyes.json"
    control.unlink(missing_ok=True)
    env, screen = dict(os.environ), None
    env.setdefault("MALLOC_ARENA_MAX", "2")                             # many threads otherwise keep freed memory for themselves
    if system() == "linux" and (a.headless or not has_display()):
        screen, env["DISPLAY"] = invisible_screen(a.size)
        env.pop("WAYLAND_DISPLAY", None)
        env.update(LIBGL_ALWAYS_SOFTWARE="1", ALSOFT_DRIVERS="null")
        env.setdefault("LP_NUM_THREADS", str(drawing_threads()))
    a.invisible, a.sounds = bool(screen), "minecraft/sounds.json" in json.loads(index.read_text(encoding="utf-8"))["objects"]
    log = folder / "game.log"
    options = {"creationflags": 0x00000200 | 0x08000000} if os.name == "nt" else {"start_new_session": True}      # own group, no console window
    with log.open("wb") as out:
        process = subprocess.Popen(java_command(a, folder, java, path), cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, **options)
    (folder / "client.json").write_text(json.dumps({"pid": process.pid, "xvfb": screen.pid if screen else None, "display": env.get("DISPLAY"), "started": time.time()}), encoding="utf-8")
    if system() == "linux":
        try:
            Path(f"/proc/{process.pid}/oom_score_adj").write_text("600")        # short of memory, the system ends this client before a server
        except OSError:
            pass
    say(f"Starting Minecraft {GAME} ({'invisible, ' if screen else ''}{a.size}) ...")
    until = time.time() + a.timeout
    while time.time() < until:
        if process.poll() is not None:
            tail = [line for line in log.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip()][-12:]
            if screen:
                end(screen.pid, "Xvfb")
            raise Stop("The client ended while it started:\n  " + "\n  ".join(tail), f"The whole log is {log}")
        try:
            with Link(control) as link:
                hello = link.call("hello", {}, 30)
            if not hello.get("loading"):
                say(f"The client is ready after {time.time() - began:.0f} s: {hello['window']}, {hello['renderer']}, {resident(process.pid) or '?'} MB of memory.")
                return
        except Stop:
            pass
        time.sleep(0.5)
    halt(folder)
    raise Stop(f"The client was not ready after {a.timeout} s.", f"Read {log}; on a slow computer use --timeout 600.")


def copy_pack(pack: Path, folder: Path) -> Path:
    goal = folder / "resourcepacks" / pack.name
    if pack.is_dir():
        shutil.copytree(pack, goal, dirs_exist_ok=True)
    elif pack.is_file():
        shutil.copyfile(pack, goal)
    else:
        raise Stop(f"There is no resource pack at {pack}.", "Give a .zip or a folder with pack.mcmeta.")
    return goal


def halt(folder: Path) -> bool:
    now = record(folder)
    try:
        screen = json.loads((folder / "client.json").read_text(encoding="utf-8")).get("xvfb")
    except (OSError, ValueError):
        screen = None
    if now:
        try:
            with Link(folder / "mckit-eyes.json") as link:
                link.call("quit", {}, 10)
            until = time.time() + 15
            while time.time() < until and MARK in command_line(now["pid"]):
                reap(now["pid"])
                time.sleep(0.2)
        except Stop:
            pass
        end(now["pid"], MARK)
        reap(now["pid"])
    if screen:
        end(screen, "Xvfb", 3)
        reap(screen)
    for name in ("client.json", "mckit-eyes.json"):
        (folder / name).unlink(missing_ok=True)
    return bool(now)


def stop(a) -> int:
    folders = sorted((root() / "run").glob("*")) if a.all else [run_folder(a.name)]
    ended = [f.name for f in folders if halt(f)]
    say(f"Stopped: {', '.join(ended)}" if ended else "No client was running.")
    return 0


def status(a) -> int:
    found = False
    for folder in sorted((root() / "run").glob("*")):
        now = record(folder)
        if now:
            found = True
            try:
                with Link(folder / "mckit-eyes.json") as link:
                    hello = link.call("hello", {}, 30)
                say(f"{folder.name}: running, process {now['pid']}, {hello['window']}, {'on ' + str(hello.get('server')) if hello['in_world'] else 'not on a server'}, {resident(now['pid']) or '?'} MB")
            except Stop as error:
                say(f"{folder.name}: process {now['pid']} runs but does not answer ({error.problem})")
    if not found:
        say("No client runs." + ("" if (root() / "assets/indexes/mckit.json").is_file() else " The game is not prepared yet: ai_client.py prepare"))
    return 0 if found else 1


# ---------------------------------------------------------------- the mod
class Link:
    """One connection to the mod: JSON lines on 127.0.0.1 with the token from the control file."""

    def __init__(self, control: Path):
        try:
            card = json.loads(control.read_text(encoding="utf-8"))
            self.token = card["token"]
            self.sock = socket.create_connection(("127.0.0.1", int(card["port"])), 5)
        except (OSError, ValueError, KeyError):
            raise Stop("No client with the MCKit Eyes mod answers.", "ai_client.py start   (or, for your own launcher: --game-dir FOLDER)") from None
        self.lines = self.sock.makefile("r", encoding="utf-8", newline="\n")

    def call(self, cmd: str, args: dict, timeout: float = 60, news=None) -> dict:
        self.sock.settimeout(timeout)
        try:
            self.sock.sendall((json.dumps({"token": self.token, "cmd": cmd, "args": args}, ensure_ascii=False) + "\n").encode())
            while True:
                line = self.lines.readline()
                if not line:
                    raise Stop("The client closed the connection.", "ai_client.py status, and game.log in its folder")
                answer = json.loads(line)
                if "event" in answer:
                    if news:
                        news(answer["event"])
                    continue
                if not answer.get("ok"):
                    raise Refused(answer.get("error", "unknown error"))
                return answer["result"]
        except TimeoutError:
            raise Stop(f"The client did not answer {cmd!r} within {timeout:.0f} s.", "It may be loading, or the computer is very busy. ai_client.py status") from None
        except OSError as error:
            raise Stop(f"The connection to the client broke: {error}", "ai_client.py status") from None

    def close(self) -> None:
        self.lines.close()
        self.sock.close()

    def __enter__(self) -> Link:
        return self

    def __exit__(self, *_) -> None:
        self.close()


class Refused(Stop):
    """The client understood and says why it cannot do it."""

    def __init__(self, problem: str):
        super().__init__(problem, "")


# ---------------------------------------------------------------- one command, from the shell or from a line of a scenario
class Words(argparse.ArgumentParser):
    def error(self, message):
        raise Stop(f"{self.prog}: {message}", f"{self.prog} --help")


WAITS = ("screen", "text", "gone", "chat", "title", "actionbar", "item", "entity", "near", "ticks")
WAIT_FLAGS = ("no_screen", "world", "packs")


def grammar() -> dict[str, argparse.ArgumentParser]:
    made: dict[str, argparse.ArgumentParser] = {}

    def one(name: str, text: str, *options) -> argparse.ArgumentParser:
        p = made[name] = Words(prog=name, description=text)
        for names, settings in options:
            p.add_argument(*names.split(), **settings)
        return p

    def o(names: str, **settings):
        return names, settings
    number, yes = {"type": float}, {"action": "store_true"}
    target = o("target", nargs="*", help="x y z, or yaw pitch, or the name or type of an entity")
    one("state", "position, health, item in hand, sidebar, boss bars, titles, tab list, messages since the last call", o("--last", type=int, help="the last N messages instead of the new ones"))
    one("screen", "the open screen: items with slot, name, lore and model; buttons, fields and texts with their place", o("--all", **yes, help="also empty slots and hidden parts"))
    one("texts", "every text of the picture with its place, also from the HUD")
    one("entities", "entities near the player: holograms, NPCs, displays", o("match", nargs="?", help="part of the name or text, or a type"), o("--radius", **number), o("--limit", type=int))
    one("connect", "join a server", o("server"), o("--packs", choices=("accept", "decline", "ask"), default="accept"), o("--timeout", **number))
    one("disconnect", "leave the server")
    one("look_at", "turn to a point, an angle or an entity", target)
    one("walk_to", "walk there, around walls and up steps", target, o("--near", **number), o("--sprint", **yes), o("--timeout", **number))
    for name, text in (("use", "right mouse button in the world"), ("attack", "left mouse button in the world")):
        one(name, text + ", where the player looks or at a target", target, o("--seconds", **number, help="hold the button"))
    one("select", "choose a hotbar slot", o("slot", type=int, help="1 to 9"))
    places = (o("--slot", type=int), o("--at", nargs=2, **number, metavar=("X", "Y"), help="interface pixels, as `screen` shows them"))
    one("click", "click a button, an item or a link in the open screen", o("text", nargs="*"), *places, o("--right", **yes), o("--shift", **yes), o("--double", **yes), o("--nth", type=int))
    one("hover", "move the mouse there, for tooltips", o("text", nargs="*"), *places)
    one("scroll", "mouse wheel; negative is down", o("amount", nargs="?", default=-3, **number), o("--at", nargs=2, **number, metavar=("X", "Y")))
    one("type", "write into a text field", o("text", nargs="+"), o("--field", help="its label or number"), o("--clear", **yes), o("--enter", **yes))
    one("key", "press a key: e, esc, f5, tab, space, or a name like inventory, drop, swapOffhand", o("key"), o("--seconds", **number), o("--shift", **yes), o("--ctrl", **yes), o("--alt", **yes))
    one("close", "close the open screen")
    one("command", "run a command as the player", o("text", nargs="+"))
    one("chat", "write into the chat", o("text", nargs="+"))
    one("wait_for", f"wait until all of it is true: {', '.join(WAITS)} with a value; {', '.join(WAIT_FLAGS)} alone", o("what", nargs="+"), o("--timeout", **number))
    view = (o("--no-hud", **yes), o("--no-screen", **yes, help="without the open menu; always so with a free camera"), o("--size", help="for example 1920x1080"), o("--gui-scale", type=int), o("--person", choices=("first", "third", "front")), o("--fov", **number, help="1 to 170 degrees"), o("--settle", **number, help="longest wait for chunks, seconds"))
    one("shot", "a picture as .jpg or .png", o("file", nargs="?"), *view, o("--camera", help='"x y z yaw pitch": a free camera, the player stays'), o("--crop", help='"x y width height" of the picture'), o("--zoom", **number), o("--quality", **number))
    one("film", "a film with an exact step per picture: .mp4, .gif or .webp, and a contact sheet of it", o("file"), o("seconds", **number), o("--fps", type=int, default=20), *view, o("--camera", help="like shot"),
        o("--path", help='camera places "x y z yaw pitch; x y z yaw pitch"'), o("--do", action="append", metavar="COMMAND", help='starts with the film, for example --do "command /boss"'), o("--no-slow", **yes, help="never ask the server for slower ticks"), o("--no-sheet", **yes))
    one("perf", "frame time, entities, chunks", o("seconds", nargs="?", default=3, **number))
    one("log", "warnings and errors of the client since the last call", o("--all", **yes))
    one("packs", "loaded resource packs, or choose local ones", o("--use", nargs="*", metavar="NAME", help="files in the resourcepacks folder of the client; none = only the game"))
    one("reload_packs", "load all packs again (F3+T) and tell their errors")
    return made


GRAMMAR = grammar()


def to_request(words: list[str]) -> tuple[str, dict, argparse.Namespace]:
    """['click', 'Shop', '--right'] becomes ('click', {'text': 'Shop', 'button': 'right'}, everything that was parsed)."""
    name = words[0].replace("-", "_") if words else ""
    if name not in GRAMMAR:
        raise Stop(f"Unknown command {name!r}.", "Commands: " + ", ".join(GRAMMAR))
    if name in ("command", "chat"):                                     # everything after it belongs to the text, also --words
        a = argparse.Namespace(text=words[1:])
        if not a.text:
            raise Stop(f"{name}: nothing to send.", f"{name} TEXT")
    else:
        a = GRAMMAR[name].parse_args(words[1:])
    args = {k: v for k, v in vars(a).items() if v is not None and v is not False and v != []}
    if isinstance(args.get("text"), list):
        args["text"] = " ".join(args["text"])
    if "target" in args:
        words_or_numbers = args.pop("target")
        try:
            args["at"] = [float(w) for w in words_or_numbers]
        except ValueError:
            args["entity"] = " ".join(words_or_numbers)
    if args.pop("right", None):
        args["button"] = "right"
    if args.pop("no_hud", None):
        args["hud"] = False
    if args.pop("no_screen", None):
        args["screen"] = False
    if args.pop("no_slow", None):
        args["slow_server"] = False
    if name == "packs" and a.use is not None:
        args["use"] = a.use
    if name == "wait_for":
        args = conditions(args["what"]) | ({"timeout": a.timeout} if a.timeout is not None else {})
    return name, args, a


def conditions(words: list[str]) -> dict:
    """['screen', 'Shop', 'item', 'Sword'] becomes {'screen': 'Shop', 'item': 'Sword'}."""
    out, i = {}, 0
    while i < len(words):
        kind = words[i].replace("-", "_")
        if kind in WAIT_FLAGS:
            out[kind] = True
            i += 1
        elif kind in WAITS and i + 1 < len(words):
            out[kind] = int(words[i + 1]) if kind == "ticks" and words[i + 1].isdigit() else words[i + 1]
            i += 2
        else:
            raise Stop(f"wait_for does not know {words[i]!r}, or its value is missing.", f"With a value: {', '.join(WAITS)}. Alone: {', '.join(WAIT_FLAGS)}. Put values with spaces in quotes.")
    return out


def patience(name: str, args: dict) -> float:
    """How long the answer may take before something is wrong."""
    own = {"connect": 90, "walk_to": 30, "wait_for": 10}.get(name, 0)
    if name in ("packs", "reload_packs"):
        return 330
    return 150 + float(args.get("timeout", own)) + float(args.get("seconds", 0)) * (40 if name == "film" else 1)


def do(link: Link, words: list[str], place: Path, again=None) -> tuple[dict, str]:
    """Runs one command: (answer, the same in plain text). Relative picture names land in `place`."""
    name, args, a = to_request(words)
    if name == "shot":
        file = place / (a.file or free_name(place))
        args["file"] = str((file if file.suffix.lower() in (".jpg", ".jpeg", ".png") else file.with_name(file.name + ".jpg")).absolute())
    if name == "film":
        return film(link, args, a, place, again)
    result = link.call(name, args, patience(name, args))
    return result, plain(name, result)


def free_name(place: Path) -> str:
    return next(f"shot-{n:03}.jpg" for n in range(1, 100000) if not (place / f"shot-{n:03}.jpg").exists())


def film(link: Link, args: dict, a, place: Path, again=None) -> tuple[dict, str]:
    """The mod writes single pictures; ffmpeg makes the film. `--do` runs on a second connection when the recording starts."""
    out = (place / a.file).absolute()
    out = out if out.suffix.lower() in (".mp4", ".gif", ".webp") else out.with_name(out.name + ".mp4")
    frames = out.with_name(out.stem + "-frames")
    if frames.exists():
        for old in frames.glob("*.jpg"):
            old.unlink()
    frames.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    helpers: list[threading.Thread] = []

    def side():
        try:
            with again() as other:
                for line in a.do:
                    do(other, split(line), place)
        except Stop as error:
            errors.append(error.problem)

    def news(event: str):
        if event == "recording" and a.do and again:
            helpers.append(threading.Thread(target=side, daemon=True))
            helpers[0].start()
    request = {k: v for k, v in args.items() if k not in ("file", "do", "no_sheet")} | {"folder": str(frames)}
    result = link.call("film", request, patience("film", args), news)
    for helper in helpers:
        helper.join(120)
    pictures = sorted(frames.glob("*.jpg"))
    text = f"{len(pictures)} pictures, {result['width']}x{result['height']}, {result['fps']} per second"
    text += f"; the server ran at {result['server_ticks_per_second']:g} ticks per second for it" if result["server_ticks_per_second"] < 20 else ""
    if result.get("late_ms"):
        text += f"; NOTE: this computer fell {result['late_ms'] / 1000:.1f} s behind the server, so movements of the server look too fast. Fewer --fps, a smaller --size, or operator rights for /tick help"
    if not a.no_sheet and pictures:
        some = [pictures[round(i * (len(pictures) - 1) / 8)] for i in range(9)] if len(pictures) > 9 else pictures
        sheet = out.with_name(out.stem + "-sheet.jpg")
        link.call("sheet", {"file": str(sheet), "width": 420, "columns": 3, "pictures": [{"file": str(p), "label": f"{int(p.stem) / result['fps']:.2f} s"} for p in some]}, 120)
        result["sheet"] = str(sheet)
    if shutil.which("ffmpeg"):
        kind = out.suffix.lower()
        how = {".mp4": ["-vf", "crop=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p", "-movflags", "+faststart"],
               ".gif": ["-vf", "scale='min(640,iw)':-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse"], ".webp": ["-c:v", "libwebp", "-quality", "80", "-loop", "0"]}[kind]
        run = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(result["fps"]), "-i", str(frames / "%05d.jpg"), *how, str(out)], capture_output=True, text=True)
        if run.returncode:
            raise Stop("ffmpeg could not write the film: " + (run.stderr.strip().splitlines() or ["no message"])[-1], f"The single pictures are in {frames}")
        shutil.rmtree(frames)
        result["file"], text = str(out), f"{out}  {megabytes(out.stat().st_size)}, {text}"
    else:
        result["file"], text = str(frames), f"ffmpeg is not installed, so the pictures stay in {frames}: {text}"
    if "sheet" in result:
        text += f"\n  contact sheet: {result['sheet']}"
    for problem in errors:
        text += f"\n  --do failed: {problem}"
    result["do_errors"] = errors
    return result, text


# ---------------------------------------------------------------- answers in words
def item_text(item: dict | None) -> str:
    if not item:
        return "nothing"
    text = f"{item.get('name') or item['item']}" + (f" x{item['count']}" if item.get("count") else "")
    detail = [item["item"].removeprefix("minecraft:")]
    detail += [f"model {item['model']}"] if item.get("model") else []
    detail += [f"custom_model_data {item['custom_model_data']}"] if item.get("custom_model_data") else []
    detail += [f"damage {item['damage']}"] if item.get("damage") else []
    text += f"  [{', '.join(detail)}]" + ("  MODEL MISSING IN THE PACK" if item.get("model_missing") else "")
    lore = [line for line in item.get("lore", []) if line]
    return text + (f"  | {' / '.join(lore)}" if lore else "")


def where_text(one: dict) -> str:
    return f"{one['x']:g} {one['y']:g} {one['z']:g}"


def plain(name: str, r: dict) -> str:
    """The answer for people and assistants: one fact per line, empty things left out."""
    lines: list[str] = []
    if name == "state":
        lines.append((f"On {r.get('server')} as {r['player']} ({r['gamemode']}), world {r['world']}, at {where_text(r)}, yaw {r['yaw']:g} pitch {r['pitch']:g}" + ("" if r["on_ground"] else ", in the air")) if r["in_world"] else "Not on a server.")
        if r["in_world"]:
            lines.append(f"Health {r['health']:g}/{r['max_health']:g}, food {r['food']}, level {r['level']}, slot {r['slot']}: {item_text(r.get('held'))}" + (f"; other hand: {item_text(r['offhand'])}" if r.get("offhand") else ""))
            look = r.get("looking_at")
            if look:
                lines.append("Looking at " + (f"{look['block']} {where_text(look)}" if "block" in look else entity_text(look["entity"])))
        lines.append(f"Screen: {r['screen']}" if r.get("screen") else "No screen open.")
        for bar in r.get("bossbars", []):
            lines.append(f"Boss bar: {bar.get('text') or '(only icons)'} {bar['progress'] * 100:.0f} %, {bar['color']}")
        if r.get("title") or r.get("subtitle"):
            lines.append(f"Title: {r.get('title', '')} / {r.get('subtitle', '')}")
        if r.get("actionbar"):
            lines.append(f"Action bar: {r['actionbar']}")
        if r.get("scoreboard"):
            lines += [f"Sidebar: {r['scoreboard']['title']}", *(f"  {line}" for line in r["scoreboard"]["lines"])]
        tab = r.get("tab")
        if tab:
            lines.append(f"Tab list: {', '.join(tab['players'])}" + "".join(f"; {k}: {tab[k]}" for k in ("header", "footer") if tab.get(k)))
        lines += ["Messages:", *(f"  {m['kind']}: {m['text']}" for m in r["messages"])] if r["messages"] else ["No new messages."]
    elif name == "screen":
        if not r["open"]:
            lines.append("No screen is open." + (f" ({r['loading']})" if r.get("loading") else ""))
        else:
            lines.append(f"{r['kind']} \"{r['title']}\"" + (f" ({r['slots']} slots)" if "slots" in r else "") + f", interface {r['gui_width']}x{r['gui_height']} at scale {r['gui_scale']}" + (f", icons {r['title_icons']}" if r.get("title_icons") else ""))
            for part in r.get("parts", []):
                more = [f"= {part['value']}"] if part.get("value") is not None else []
                more += ["SWITCHED OFF"] if part.get("active") is False else []
                more += ["hidden"] if part.get("visible") is False else []
                more += ["focused"] if part.get("focused") else []
                more += [f"icons {part['icons']}"] if part.get("icons") else []
                lines.append(f"  {part['kind']}  \"{part['text']}\"  at {part['x']} {part['y']}  {part['width']}x{part['height']}  {'  '.join(more)}".rstrip())
            for title, key in (("", "items"), ("own inventory:", "own_items")):
                lines += [f"  {title}"] if title and r.get(key) else []
                lines += [f"  slot {i['slot']}  {item_text(i) if 'item' in i else 'empty'}" for i in r.get(key, [])]
            lines += [f"  on the mouse: {item_text(r['cursor'])}"] if r.get("cursor") else []
    elif name == "texts":
        lines = [f"{t['x']:>4} {t['y']:>4}  {t['text']}" for t in r["texts"]] or ["No text in the picture."]
    elif name == "entities":
        lines = [f"{r['count']} entities", *(f"  {entity_text(e)}" for e in r["entities"])]
    elif name == "connect":
        lines.append(f"Joined {r['server']} as {r.get('player')} in {r['seconds']:.1f} s." + (f" Screen: {r['screen']}" if r.get("screen") else ""))
        lines += [f"  resource pack {k[:8]}: {v}" for k, v in r["packs"].items()]
    elif name == "look_at":
        look = r.get("looking_at")
        lines.append(f"yaw {r['yaw']:g} pitch {r['pitch']:g}, looking at " + ("nothing in reach" if not look else f"{look['block']} {where_text(look)}" if "block" in look else entity_text(look["entity"])))
    elif name == "walk_to":
        lines.append(f"Arrived at {where_text(r)}")
    elif name in ("use", "attack"):
        did = r.get("used", r.get("attacked"))
        lines.append(f"{'Used' if name == 'use' else 'Attacked'} " + (did if isinstance(did, str) else f"{did['block']} {where_text(did)}" if "block" in did else entity_text(did["entity"])) + (f". Screen: {r['screen']}" if r.get("screen") else ""))
    elif name == "click":
        lines.append(f"Clicked {r['kind']} \"{r.get('clicked') or ''}\" at {r['x']:g} {r['y']:g}. " + (f"Screen: {r['screen']}" if r.get("screen") else "No screen open."))
    elif name == "shot":
        lines.append(f"{r['file']}  {r['width']}x{r['height']}, {megabytes(r['bytes'])}" + (f"; NOTE: {r['unfinished']}" if r.get("unfinished") else ""))
    elif name == "perf":
        lines.append(f"{r['fps']:.1f} fps, {r['frame_ms']:.1f} ms per picture, slowest 5 % from {r['slowest_5_percent_ms']:.1f} ms, worst {r['slowest_ms']:.1f} ms ({r['frames']} pictures, {r['window']}, {r['renderer']})")
        lines.append(", ".join(f"{k.replace('_', ' ')} {r[k]}" for k in ("entities", "chunks", "drawn_sections", "particles", "ping_ms", "heap_mb") if k in r))
        if "llvmpipe" in r["renderer"] or "softpipe" in r["renderer"]:
            lines.append("Drawn by the processor, not by a graphics card: compare only with other runs on this computer.")
    elif name in ("log", "reload_packs"):
        if name == "reload_packs":
            lines.append(f"Loaded in {r['seconds']:.1f} s: " + ", ".join(p["id"] for p in r["packs"]))
        lines += problems_text(r)
    elif name == "packs":
        if "seconds" in r:
            lines.append(f"Loaded in {r['seconds']:.1f} s")
        lines += [f"{p['id']}  {p.get('about', '')}".rstrip() for p in r["packs"]] + [f"server pack {k[:8]}: {v}" for k, v in r.get("server_packs", {}).items()]
        lines += problems_text(r) if "problems" in r else []
    elif name == "wait_for":
        lines.append(f"True after {r['seconds']:.1f} s." + (f" Screen: {r['screen']}" if r.get("screen") else ""))
    else:
        lines.append(", ".join(f"{k.replace('_', ' ')}: {item_text(v) if k == 'held' else v}" for k, v in r.items()) or "done")
    return "\n".join(lines)


def entity_text(e: dict) -> str:
    text = f"{e['type']} #{e['id']}" + (f" \"{e['name']}\"" if e.get("name") else "") + f" at {where_text(e)}"
    text += f", {e['distance']:.1f} blocks away" if "distance" in e else ""
    text += f", says \"{e['text']}\"" if e.get("text") else ""
    shows = e.get("shows")
    return text + (f", shows {item_text(shows) if isinstance(shows, dict) else shows}" if shows else "") + (f", holds {item_text(e['held'])}" if e.get("held") else "")


def problems_text(r: dict) -> list[str]:
    lost = [f"THE GAME COULD NOT LOAD THE PACKS and goes on without: {', '.join(r['thrown_out'])}"] if r.get("thrown_out") else []
    if not r["problems"]:
        return lost or ["No problems."]
    lines = [*lost, f"{len(r['problems'])} problems: " + ", ".join(f"{n} {kind}" for kind, n in r["kinds"].items())]
    for p in r["problems"]:
        lines.append(f"  {p['kind']} {p['level']}" + (f" x{p['count']}" if p["count"] > 1 else "") + ": " + p["message"].replace("\n", "\n    "))
    return lines


# ---------------------------------------------------------------- scenarios
def split(line: str) -> list[str]:
    try:
        return shlex.split(line, comments=False)
    except ValueError as error:
        raise Stop(f"The line {line!r} cannot be read: {error}", "Put texts with spaces or ' in double quotes.") from None


def read_scenario(path: Path | None, text: str) -> dict:
    """JSON {name, server, packs, steps: [...]}, or a text file: `name:`, `server:`, `packs:` lines, then one step per line, # for notes."""
    if text.lstrip().startswith("{"):
        try:
            made = json.loads(text)
        except ValueError as error:
            raise Stop(f"The scenario is no valid JSON: {error}", "See references/ai-test-client.md") from None
    else:
        made = {"steps": []}
        for line in (raw.strip() for raw in text.splitlines()):
            head = re.fullmatch(r"(name|server|packs|size|player):\s*(.+)", line)
            if head and not made["steps"]:
                made[head[1]] = head[2]
            elif line and not line.startswith("#"):
                made["steps"].append(line)
    if not isinstance(made.get("steps"), list) or not made["steps"]:
        raise Stop("The scenario has no steps.", "See references/ai-test-client.md")
    made.setdefault("name", path.stem if path else "scenario")
    for step in made["steps"]:                                          # typing mistakes are found before the client does anything
        check_step(step)
    return made


def step_words(step) -> list[str]:
    if isinstance(step, str):
        return split(step)
    if isinstance(step, list) and all(isinstance(w, (str, int, float)) for w in step):
        return [str(w) for w in step]
    raise Stop(f"A step must be a line of text or a list of words, not {json.dumps(step)[:120]}", 'For example "click Shop" or ["click", "Shop"]')


def check_step(step) -> None:
    words = step_words(step)
    if words[0] == "expect":
        expectation(words[1:])
    elif words[0] == "pause":
        if len(words) != 2 or not re.fullmatch(r"\d+(\.\d+)?", words[1]):
            raise Stop("pause needs seconds.", "pause 1.5")
    elif words[0] == "console":
        if len(words) < 2:
            raise Stop("console needs a command.", 'console give @a stone')
    else:
        to_request(words)


def expectation(words: list[str]) -> dict:
    """What an `expect` line asks for: {'no': bool, 'kind': ..., ...}."""
    words = list(words)
    seconds = 3.0
    if "--timeout" in words[:-1]:
        at = words.index("--timeout")
        seconds = float(words[at + 1])
        del words[at:at + 2]
    no = bool(words) and words[0] == "no"
    words = words[1:] if no else words
    if not words:
        raise Stop("expect what?", 'expect text "Shop", expect no text "Error", expect no problems, expect value health >= 10')
    if words[0] == "problems":
        return {"no": no, "kind": "problems", "of": words[1] if len(words) > 1 else None}
    if words[0] == "value":
        if len(words) < 4 or words[2] not in OPERATORS:
            raise Stop("expect value needs a name, a comparison and a value.", f"expect value held.name contains Sword. Comparisons: {', '.join(OPERATORS)}")
        return {"no": no, "kind": "value", "path": words[1], "how": words[2], "value": " ".join(words[3:])}
    asked = conditions(words)
    if no and set(asked) - {"text", "screen"} or no and len(asked) != 1:
        raise Stop("`expect no` works with one of: text, screen, problems, value.", 'expect no text "Error"')
    return {"no": no, "kind": "wait", "asked": asked, "seconds": seconds}


OPERATORS = {
    "=": lambda a, b: str(a).casefold() == b.casefold() or number_or_none(a) is not None and number_or_none(a) == number_or_none(b),
    "contains": lambda a, b: b.casefold() in (json.dumps(a, ensure_ascii=False) if isinstance(a, (dict, list)) else str(a)).casefold(),
    ">=": lambda a, b: None not in (number_or_none(a), number_or_none(b)) and number_or_none(a) >= number_or_none(b),
    "<=": lambda a, b: None not in (number_or_none(a), number_or_none(b)) and number_or_none(a) <= number_or_none(b),
}


def number_or_none(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def dig(tree, path: str):
    """'scoreboard.lines.0' in the answer of `state`."""
    for key in path.split("."):
        tree = tree[int(key)] if isinstance(tree, list) and key.isdigit() and int(key) < len(tree) else tree.get(key) if isinstance(tree, dict) else None
    return tree


def judge(link: Link, words: list[str], mark: int) -> tuple[bool, str]:
    e = expectation(words)
    if e["kind"] == "problems":
        found = [p for p in link.call("log", {"since": mark})["problems"] if e["of"] in (None, p["kind"])]
        text = "no problems in the client log" if not found else "; ".join(f"{p['kind']}: {p['message'].splitlines()[0][:160]}" for p in found[:4]) + (f"; and {len(found) - 4} more" if len(found) > 4 else "")
        return bool(found) != e["no"], text
    if e["kind"] == "value":
        value = dig(link.call("state", {"keep": True}), e["path"])
        return OPERATORS[e["how"]](value, e["value"]) != e["no"], f"{e['path']} is {value}"
    if e["no"]:
        kind, value = next(iter(e["asked"].items()))
        if kind == "text":
            try:
                link.call("wait_for", {"gone": value, "timeout": e["seconds"]}, 150)
                return True, "not there"
            except Refused as error:
                return False, error.problem
        title = (link.call("screen", {}).get("title") or "")
        return str(value).casefold() not in title.casefold(), f"open screen: {title or 'none'}"
    try:
        r = link.call("wait_for", e["asked"] | {"timeout": e["seconds"]}, 150 + e["seconds"])
        return True, f"true after {r['seconds']:.1f} s"
    except Refused as error:
        return False, error.problem


class Console:
    """The console of a local test server: the one of `mckit.py try` (--project), or MCKIT_EYES_RCON=port:password."""

    def __init__(self, project: str | None):
        given = os.environ.get("MCKIT_EYES_RCON", "")
        if project:
            try:
                now = json.loads((Path(project) / "server" / "running.json").read_text(encoding="utf-8"))
                self.port, self.password = int(now["rcon"]), now["password"]
            except (OSError, ValueError, KeyError):
                raise Stop(f"No test server of the project {project} runs.", "mckit.py try --accept-eula --offline") from None
        elif re.fullmatch(r"\d+:.+", given):
            self.port, self.password = int(given.split(":", 1)[0]), given.split(":", 1)[1]
        else:
            raise Stop("A `console` step needs the console of the test server.", "play FILE --project FOLDER for a server of `mckit.py try`, or set MCKIT_EYES_RCON=port:password")

    def run(self, line: str) -> str:
        from mckit_try import Rcon                                      # needs the parts of `try`; only loaded when a scenario uses it
        try:
            rcon = Rcon(self.port, self.password)
            try:
                return re.sub("§.", "", rcon.run(line.removeprefix("/"))).strip()
            finally:
                rcon.sock.close()
        except OSError as error:
            raise Stop(f"The server console does not answer: {error}", "Is the test server still running?") from None


def play(a) -> int:
    path = None if a.scenario == "-" else Path(a.scenario)
    try:
        scenario = read_scenario(path, sys.stdin.read() if path is None else path.read_text(encoding="utf-8"))
    except OSError as error:
        raise Stop(f"The scenario {a.scenario} cannot be read: {error.strerror}", "Give a .txt or .json file, or - for standard input.") from None
    slug = re.sub(r"[^\w-]+", "-", scenario["name"]).strip("-").lower() or "scenario"
    out = Path(a.out or Path("eyes-report") / slug).absolute()
    out.mkdir(parents=True, exist_ok=True)
    server, folder = a.server or scenario.get("server"), None if a.game_dir else run_folder(a.name)
    ours = False
    if folder and not record(folder):
        launch(argparse.Namespace(**vars(START.parse_args([])) | {"name": a.name, "size": scenario.get("size", "1280x720"), "player": scenario.get("player", PLAYER), "headless": a.headless}), folder)
        ours = not a.keep
    began, rows, pictures, failed, stopped, link = time.time(), [], [], 0, False, None
    try:
        link = open_link(a)
        if server:
            result, text = do(link, ["connect", server, "--packs", scenario.get("packs", "accept")], out)
            rows.append((True, f"join {server}", text, result["seconds"]))
            say("ok    " + text.splitlines()[0])
        mark = link.call("mark", {})["number"]
        for number, step in enumerate(scenario["steps"], 1):
            words, step_start = step_words(step), time.time()
            shown = step if isinstance(step, str) else shlex.join(words)
            soft = words[0] == "expect"
            try:
                if soft:
                    good, text = judge(link, words[1:], mark)
                elif words[0] == "pause":
                    time.sleep(float(words[1]))
                    good, text = True, ""
                elif words[0] == "console":
                    good, text = True, Console(a.project).run(" ".join(words[1:]))
                else:
                    result, text = do(link, words, out, lambda: open_link(a))
                    good = not result.get("do_errors")
                    if words[0] == "shot":
                        pictures.append((result["file"], f"{number}. {Path(result['file']).stem}"))
                    elif words[0] == "film" and result.get("sheet"):
                        pictures.append((result["sheet"], f"{number}. {Path(result['file']).stem} (film)"))
            except Stop as error:
                good, text = False, f"{error.problem} {error.do}".strip()
            rows.append((good, shown, text, time.time() - step_start))
            say(f"{'ok   ' if good else 'FAIL '} {shown}" + (f"\n        {text}" if text and (not good or a.verbose) else ""))
            if not good:
                failed += 1
                try:
                    result, _ = do(link, ["shot", f"failed-step-{number}.jpg"], out)
                    pictures.append((result["file"], f"{number}. FAILED: {shown[:50]}"))
                except Stop:
                    pass
                if not soft and not a.keep_going:                       # a later click would only hit the wrong screen
                    stopped = True
                    break
        sheet = None
        if pictures:
            sheet = out / "sheet.jpg"
            link.call("sheet", {"file": str(sheet), "width": 480, "pictures": [{"file": f, "label": label} for f, label in pictures]}, 120)
        write_report(out, scenario, server, rows, failed, stopped, time.time() - began, sheet)
        say(f"{'FAILED' if failed else 'PASSED'}: {len(rows) - failed} of {len(rows)} steps" + (f", stopped before the last {len(scenario['steps']) + bool(server) - len(rows)}" if stopped else "") + f", {time.time() - began:.0f} s")
        say(f"  report: {out / 'report.txt'}" + (f"\n  pictures: {sheet}" if sheet else ""))
        return 1 if failed else 0
    finally:
        if link:
            link.close()
        if ours:
            halt(folder)


def write_report(out: Path, scenario: dict, server: str | None, rows: list, failed: int, stopped: bool, seconds: float, sheet: Path | None) -> None:
    lines = [f"{scenario['name']}: {'FAILED' if failed else 'PASSED'}, {len(rows) - failed} of {len(rows)} steps, {seconds:.0f} s, Minecraft {GAME}" + (f", {server}" if server else "")]
    lines += ["The steps after the failed one were not run."] if stopped else []
    for good, shown, text, took in rows:
        lines += ["", f"[{'ok' if good else 'FAILED'}] {shown}   ({took:.1f} s)", *("    " + line for line in text.splitlines())]
    (out / "report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "report.json").write_text(json.dumps({"name": scenario["name"], "passed": not failed, "server": server, "seconds": round(seconds, 1), "sheet": sheet and sheet.name,
                                                 "steps": [{"ok": g, "step": s, "answer": t, "seconds": round(took, 2)} for g, s, t, took in rows]}, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- shell
def open_link(a) -> Link:
    return Link((Path(a.game_dir).expanduser() if a.game_dir else run_folder(a.name)) / "mckit-eyes.json")


def perform(a, words: list[str]) -> int:
    with open_link(a) as link:
        result, text = do(link, words, Path.cwd(), lambda: open_link(a))
    say(json.dumps(result, ensure_ascii=False, indent=1) if a.json else text)
    return 1 if result.get("do_errors") else 0


def start_options(p: argparse.ArgumentParser) -> argparse.ArgumentParser:
    p.add_argument("--server", help="join this server: host or host:port")
    p.add_argument("--packs", choices=("accept", "decline", "ask"), default="accept", help="the server's resource pack, default %(default)s")
    p.add_argument("--size", default="1280x720")
    p.add_argument("--memory", type=int, default=1200, metavar="MB", help="for the whole program, default %(default)s")
    p.add_argument("--player", default=PLAYER, help="name on servers without login, default %(default)s")
    p.add_argument("--headless", action="store_true", help="Linux: an invisible screen even when there is a real one")
    p.add_argument("--pack", action="append", metavar="FILE", help="a resource pack to load at the start")
    p.add_argument("--mod", action="append", metavar="JAR", help="one more Fabric mod")
    p.add_argument("--language", metavar="vi_vn")
    p.add_argument("--idle-exit", type=int, default=30, metavar="MINUTES", help="ends by itself after so long without a command, default %(default)s, 0 = never")
    p.add_argument("--timeout", type=int, default=300, help="longest start in seconds, default %(default)s")
    p.add_argument("--force", action="store_true", help="start although the memory looks too small")
    return p


START = start_options(Words(prog="start", add_help=False))


def main(argv: list[str] | None = None) -> int:
    parser = Words(prog="ai_client.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", default="default", help="for several clients at the same time")
    parser.add_argument("--game-dir", metavar="FOLDER", help="use a client from your own launcher that has the MCKit Eyes mod")
    parser.add_argument("--json", action="store_true", help="the whole answer as JSON")
    commands = parser.add_subparsers(dest="job", required=True, metavar="COMMAND")
    p = commands.add_parser("prepare", help="get the game files once; without --yes it only says what and how much")
    p.add_argument("--yes", action="store_true", help="download")
    p.add_argument("--sounds", action="store_true", help="also music and sounds, about 340 MB more")
    p.add_argument("--lang", action="append", metavar="vi_vn", help="more languages, default vi_vn")
    p.add_argument("--reuse", metavar="FOLDER", help="a .minecraft folder whose files may be copied")
    start_options(commands.add_parser("start", help="start the client, and join a server"))
    p = commands.add_parser("stop", help="end the client")
    p.add_argument("--all", action="store_true")
    commands.add_parser("status", help="which clients run")
    p = commands.add_parser("play", help="run a scenario file and write a report")
    p.add_argument("scenario", help=".txt or .json, - for standard input")
    p.add_argument("--server")
    p.add_argument("--out", metavar="FOLDER", help="default: eyes-report/NAME")
    p.add_argument("--project", metavar="FOLDER", help="project whose `mckit.py try` server runs, for `console` steps")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--keep", action="store_true", help="leave a client running that this command started")
    p.add_argument("--keep-going", action="store_true", help="go on after a step that could not be done")
    p.add_argument("--verbose", action="store_true")
    for name, words in GRAMMAR.items():
        commands.add_parser(name, help=words.description, add_help=False)
    try:
        argv = list(sys.argv[1:] if argv is None else argv)
        if "--json" in argv[1:] and not {"command", "chat"} & set(argv):  # also behind the command, where people write it
            argv = ["--json", *(w for w in argv if w != "--json")]
        a, rest = parser.parse_known_args(argv)
        if a.job in GRAMMAR:
            at = next(i for i, w in enumerate(argv) if w == a.job)      # everything after the command belongs to it
            a = parser.parse_args([*argv[:at], a.job])
            if argv[at + 1:] in (["--help"], ["-h"]):
                GRAMMAR[a.job].print_help()
                return 0
            return perform(a, argv[at:])
        if rest:
            raise Stop(f"Unknown words: {' '.join(rest)}", f"ai_client.py {a.job} --help")
        return {"prepare": prepare, "start": start, "stop": stop, "status": status, "play": play}[a.job](a)
    except Stop as error:
        print(f"{error.problem}" + (f"\n  -> {error.do}" if error.do else ""), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
