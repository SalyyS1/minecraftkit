#!/usr/bin/env python3
"""The strictest checker there is: the official server of a version reads a finished data pack and says what it does not understand.

    official_server.py check PACK [PACK ...] [--mc 26.3,26.4.1] --accept-eula
    official_server.py check PACK --mc all             the version the kit was made for, the one most servers run, and the newest

It downloads the server of that version from Mojang (55 to 65 MB, once), starts it on this computer only, with an empty world and the packs,
reads its log, stops it, and turns every complaint into one sentence with a repair. A start takes 10 to 30 seconds and about 1.3 GB of memory.
Mojang's server may only run when somebody accepted the Minecraft EULA (https://aka.ms/MinecraftEULA): ask the user once, then add
--accept-eula; the yes is remembered on this computer. `mckit.py check --deep` does the same for a project.

It cannot see: resource packs, and whether something still WORKS. A pack can load without a word and do nothing.

Python:  with Official("26.3", [pack]) as server: server.start(); server.run("function my:thing"); server.problems()
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mc_versions  # noqa: E402
import plain_java  # noqa: E402
from mckit_project import Stop, cache, command, say  # noqa: E402

EULA = "https://aka.ms/MinecraftEULA"
VOID = '{"layers"\\:[{"block"\\:"minecraft\\:air","height"\\:1}],"biome"\\:"minecraft\\:plains"}'
# What an offline test server always says, and what is no fault of a pack.
USUAL = re.compile(r"OFFLINE|INSECURE|no attempt to authenticate|While this makes|To change this|online-mode|Can't keep up|moved too quickly|moved wrongly|Ambiguity between|Failed to load datapacks, can't proceed|No key layers|\[cds\]|\[aot\]|^WARNING")
LINE = re.compile(r"^\[\d\d:\d\d:\d\d\] \[([^\]]*)/(INFO|WARN|ERROR|FATAL)\]: ?(.*)")


# ---------------------------------------------------------------- the yes, the server file, Java
def agreed(accept: bool = False) -> None:
    """Remembers the yes of the user. Without one nothing starts."""
    mark = cache() / "minecraft-eula.txt"
    if accept and not mark.is_file():
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text(f"# The user accepted the Minecraft EULA ({EULA}) with --accept-eula\neula=true\n", encoding="utf-8")
    if not mark.is_file():
        raise Stop(f"The official server may only start when you accept the Minecraft EULA ({EULA}).", "Ask the user once. After a yes run the same command with --accept-eula; it is remembered on this computer.")


def fetch(version: str) -> Path:
    """The folder with the unpacked server of a version; downloaded and checked once."""
    folder = cache() / f"official-{version}"
    if (folder / "ready").is_file():
        return folder
    file = mc_versions.release(version)["server"]
    folder.mkdir(parents=True, exist_ok=True)
    jar, part = folder / "server.jar", folder / "server.jar.part"
    if not jar.is_file():
        say(f"Getting the official server {version} from Mojang ({file['size'] // 2**20} MB, once) ...")
        seen = hashlib.sha1()                                           # Mojang publishes no other checksum
        try:
            with urllib.request.urlopen(urllib.request.Request(file["url"], headers={"User-Agent": "mc-project-setup/1.0"}), timeout=60) as r, part.open("wb") as f:
                while block := r.read(1 << 20):
                    seen.update(block)
                    f.write(block)
        except OSError as e:
            part.unlink(missing_ok=True)
            raise Stop(f"The official server {version} could not be downloaded: {e}", "Check the internet connection and run the same command again.") from None
        if seen.hexdigest() != file["sha1"]:
            part.unlink(missing_ok=True)
            raise Stop("The download is damaged (its checksum is wrong), so it was deleted.", "Run the same command again.")
        part.replace(jar)
    run = subprocess.run([java(version), "-DbundlerMainClass=", "-DbundlerRepoDir=.", "-jar", jar.name], cwd=folder, capture_output=True, text=True, timeout=300)      # unpacks its libraries and ends
    if run.returncode or not (folder / "libraries").is_dir():
        raise Stop("The official server could not unpack itself: " + ((run.stdout + run.stderr).strip().splitlines() or ["no output"])[-1][:300], f"Delete {folder} and run the same command again.")
    (folder / "ready").touch()
    return folder


def java(version: str) -> str:
    need = mc_versions.release(version)["java"]
    path, have = plain_java.find("java", need, cache() / "java")
    if not path or have < need:
        raise Stop(f"Minecraft {version} needs Java {need}" + (f"; this computer has Java {have}." if have else "."), f"Get it, no administrator rights needed: {command('prepare --java')}")
    return path


def free_memory() -> int | None:
    """MB that programs can still take, where the system tells."""
    try:
        return int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) // 1024
    except (OSError, TypeError):
        return None


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ---------------------------------------------------------------- one run
class Official:
    """The official server of one version with some packs, on 127.0.0.1, in a folder of its own that goes away afterwards."""

    def __init__(self, version: str, packs=(), *, memory: int = 1000, properties: dict | None = None, keep: Path | None = None):
        self.version, self.memory, self.keep = version, memory, keep
        self.home = fetch(version)
        runs = self.home / "runs"
        runs.mkdir(exist_ok=True)
        self.folder = Path(tempfile.mkdtemp(dir=runs))
        self.log, self.process, self.console = self.folder / "console.log", None, None
        self.port, self.rcon, self.password = free_port(), free_port(), secrets.token_hex(16)
        shelf = self.folder / "world" / "datapacks"
        shelf.mkdir(parents=True)
        for pack in packs:
            (shutil.copytree if Path(pack).is_dir() else shutil.copyfile)(pack, shelf / Path(pack).name)
        (self.folder / "eula.txt").write_text("eula=true\n")
        values = {"server-ip": "127.0.0.1", "server-port": self.port, "online-mode": "false", "white-list": "false", "level-type": "minecraft\\:flat", "generator-settings": VOID, "generate-structures": "false", "view-distance": 4,
                  "simulation-distance": 4, "max-tick-time": -1, "sync-chunk-writes": "false", "spawn-protection": 0, "allow-flight": "true", "enable-command-block": "true", "function-permission-level": 4,
                  "pause-when-empty-seconds": -1, "enable-rcon": "true", "rcon.port": self.rcon, "rcon.password": self.password, **(properties or {})}
        (self.folder / "server.properties").write_text("".join(f"{k}={v}\n" for k, v in values.items()))

    def start(self, limit: float = 240) -> bool:
        """True when the world is there; False when the server ended itself, which it does when a pack is broken."""
        free = free_memory()
        if free is not None and free < self.memory + 250:
            raise Stop(f"Only {free} MB of memory are free; the official server needs about {self.memory + 250}.", "Close other programs (a browser frees most) and run the same command again.")
        here = lambda path: os.path.relpath(path, self.folder)          # noqa: E731  Java on Windows cannot read an own path with letters like those of Nguyễn
        jars = [here(p) for p in sorted((self.home / "libraries").rglob("*.jar"))] + [here(self.home / "versions" / self.version / f"server-{self.version}.jar")]
        shared = ["-XX:+AutoCreateSharedArchive", f"-XX:SharedArchiveFile={here(self.home / 'classes.jsa')}", "-Xlog:cds=off", "-Xlog:aot=off", "-Xshare:auto"]      # the second start is three seconds shorter
        extra = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        self.out = self.log.open("wb")
        self.process = subprocess.Popen([java(self.version), "-Xms200M", f"-Xmx{self.memory}M", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-Dfile.encoding=UTF-8", *shared, "-cp", os.pathsep.join(jars), "net.minecraft.server.Main", "--nogui"],
                                        cwd=self.folder, stdin=subprocess.DEVNULL, stdout=self.out, stderr=subprocess.STDOUT, **extra)
        began = time.monotonic()
        while time.monotonic() - began < limit:
            if self.process.poll() is not None:
                self.seconds = time.monotonic() - began
                return False
            if "RCON running" in self.text():
                from mckit_try import Rcon
                self.console, self.seconds = Rcon(self.rcon, self.password), time.monotonic() - began
                return True
            time.sleep(.2)
        raise Stop(f"The official server did not finish starting within {limit:.0f} seconds.", "Often the computer is out of memory; close other programs and try again.")

    def run(self, line: str) -> str:
        """One console command and its answer."""
        return self.console.run(line)

    def text(self) -> str:
        try:
            return self.log.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def problems(self) -> list[dict]:
        return problems(self.text())

    def close(self) -> None:
        if self.process and self.process.poll() is None:
            try:
                self.console.run("stop") if self.console else self.process.terminate()
            except (OSError, ConnectionError):
                pass
            try:
                self.process.wait(60 if self.console else 10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        if self.process:
            self.out.close()
        if self.keep and self.log.is_file():
            self.keep.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.log, self.keep)
        shutil.rmtree(self.folder, ignore_errors=True)

    def __enter__(self) -> Official:
        self.before = {}
        try:
            for s in (signal.SIGINT, signal.SIGTERM):                   # a stopped command must not leave a server behind
                self.before[s] = signal.signal(s, self._leave)
        except ValueError:
            pass                                                        # not the main thread
        return self

    def _leave(self, number, _) -> None:
        self.close()
        raise SystemExit(128 + number)

    def __exit__(self, *_) -> None:
        self.close()
        for s, old in self.before.items():
            signal.signal(s, old)


# ---------------------------------------------------------------- reading the log
def problems(log: str) -> list[dict]:
    """[{"file", "line", "says"}] out of the console of an official server. file is the path in the pack, "" when the log names none."""
    out, registry, element, lines, unbound = [], "", None, log.splitlines(), []

    def add(file, says, line=None):
        entry = {"file": file, "line": line, "says": re.sub(r"\s+", " ", says).strip()[:2000]}
        if says.strip() and entry not in out:
            out.append(entry)

    def flush():
        nonlocal element
        if element and element[1] and "/root/" not in element[0]:       # "root" only repeats which files of a registry are missing
            add(element[0], element[1])
        element = None
    for n, text in enumerate(lines):
        if m := re.match(r"> Errors in registry ([\w.-]+):([\w./-]+):", text):
            flush()
            registry = m[2]
        elif m := re.match(r">> Errors in element ([\w.-]+):([\w./-]+):", text):
            flush()
            element = [f"data/{m[1]}/{registry}/{m[2]}.json", ""]
        elif element and (m := re.match(r"(?:Caused by: )?[\w.$]*(?:Exception|Error): (.*)", text)):
            if not re.match(r"Failed to parse \S+ from pack", m[1]) or not element[1]:
                element[1] = m[1]
        elif m := LINE.match(text):
            flush()
            says = m[3]
            if m[2] == "INFO" or USUAL.search(says) or not says.strip():
                continue
            if f := re.match(r"Couldn't parse data file '[^']*' from '([\w.-]+):([^']+)': (.*)", says):
                add(f"data/{f[1]}/{f[2]}", re.sub(r"^DataResult\.Error\['", "", f[3]))
            elif f := re.match(r"Failed to load function ([\w.-]+):(\S+)", says):
                after = lines[n + 1:n + 60]
                after = after[:next((k for k, t in enumerate(after) if LINE.match(t)), len(after))]
                line = next((c for t in after if (c := re.search(r"Whilst parsing command on line (\d+): (.*)", t))), None)
                add(f"data/{f[1]}/function/{f[2]}.mcfunction", line[2] if line else next((c[1] for t in after if (c := re.search(r"Exception: (.*)", t))), "the file cannot be read"), int(line[1]) if line else None)
            elif f := re.match(r"Couldn't load tag ([\w.-]+):(\S+) as it is missing following references: (.*)", says):
                add(f"data/{f[1]}/tags/.../{f[2]}.json", f"names things that do not exist: {f[3]}")
            elif "Registry loading errors" in says:
                continue
            elif not says.startswith(("Failed to load datapacks", "Encountered an unexpected exception")):
                add("", says)
        if m := re.search(r"Unbound values in registry ResourceKey\[minecraft:root / minecraft:([\w/]+)\]: \[(.*)\]", text):
            unbound.append((m[1], m[2].split(", ")))
    flush()
    for registry, names in unbound:                                     # only those whose file was not named already
        rest = [x for x in names if not any(p["file"] == f"data/{x.replace(':', f'/{registry}/', 1)}.json" for p in out)]
        if rest:
            add("", f"other files name these, but they do not exist or could not be read: {registry} {', '.join(rest)}")
    return out


# (what the server says, one sentence, repair). {1} is the first group. The first that fits counts.
FORMS = "The file has the form of an older version."
MEANING = (
    (r"No key has_ender_dragon_fight", "Since 26.1 every own dimension has to say whether a dragon fight lives in it.", 'Add "has_ender_dragon_fight": false, and "default_clock": "minecraft:overworld" so that the command time works there.'),
    (r"No key clock\b", "Since 26.1 a timeline, and a check of the time, names the clock it follows.", 'Add "clock": "minecraft:overworld".'),
    (r"No key palette_id", "Since 26.3 a trim material names its colours with palette_id, not with asset_name.", 'Write "palette_id": "my_pack:trim/NAME" and put the picture into textures/palettes/trim of the resource pack.'),
    (r"entity_sub_predicate_type\]: minecraft:(?:type|type_specific)\b", "Since 26.2 a condition on an entity uses full names: type is minecraft:entity_type, type_specific became minecraft:type_specific/player and so on.", ""),
    (r"Not a JSON object: \[\{|Not a list.*missed input: .*condition", "A list of conditions stands where this version wants one condition.", 'Write {"type": "minecraft:all_of", "terms": [ ... ]} around it.'),
    (r"loot_condition_type\]: ([\w:./-]+)", "This version knows no condition called {1}. When that is the name of an entity, the short form for entities is meant, which ended with 26.3.", 'Write {"type": "minecraft:entity_properties", "entity": "this", "predicate": { ... }}.'),
    (r"loot_function_type\]: ([\w:./-]+)", "This version knows no item change called {1}.", ""),
    (r"No key (recipes|blocks|loot_tables)\b", "Since 26.3 this field of an advancement is called {1}.", "Rename it."),
    (r"No key type in MapLike\[\{[^\]]*(?:condition|function)", "Since 26.3 the fields condition and function are both called type.", "Rename them; conditions becomes condition, functions becomes modifier."),
    (r"No key (id|properties) in MapLike\[\{[^\]]*Name", "Since 26.3 a block is written with id and properties, no longer with Name and Properties.", "Rename both fields."),
    (r"No key ([\w:/.]+) in MapLike", "The field {1} is missing.", "Add it; the file of the same kind in the game shows how."),
    (r"Can't find element 'minecraft:daytime'", "Since 26.1 the command time asks a clock.", "Write: time of minecraft:overworld query minecraft:day"),
    (r"recipe_serializer\]: ([\w:./-]+)", "This version knows no recipe called {1}.", "Delete the file when the game brings the recipe itself, or write it in the new form."),
    (r"Unknown registry key in ResourceKey\[minecraft:root / minecraft:([\w/]+)\]: ([\w:./-]+)", "This version knows no {1} called {2}.", "Look for a spelling mistake, or for its new name."),
    (r"names things that do not exist: (.*)", "This list names something that does not exist: {1}.", "Correct the name, or repair the file it names first; it may be broken itself."),
    (r"other files name these, but they do not exist or could not be read: (.*)", "Other files name these, but they are missing or broken: {1}.", "Repair those files first; this message then goes away."),
    (r"Can't find element '([^']+)' (?:of type|in registry) '(?:minecraft:)?([^']+)'", "The command names a {2} that does not exist: {1}.", "Correct the name, or repair the file it names first."),
    (r"Unknown or incomplete command", "This version does not know this command, or the line ends too early.", "Look at the place behind the arrow."),
    (r"Incorrect argument for command", "The command goes on differently in this version.", "Look at the place behind the arrow."),
    (r"Unknown (?:item|block type|block tag|particle|entity|sound|enchantment|effect|function tag)[^']*'?([\w:#./-]*)", "The command names something this version does not have: {1}.", "Correct the name."),
    (r"(?:Malformed|Expected|Unterminated|Invalid|Unclosed)[^.]*", "The file is written wrongly: {0}.", "Correct that place; often a comma, a quote or a bracket is missing."),
    (r"Failed to parse structure: (.*?)(?: at position|$)", "The data in curly braces is not understood: {1}.", ""),
)


def explain(problem: dict, old_form: bool = False, pack: str = "PACK") -> dict:
    """One sentence and one repair for a complaint. old_form: the translation of the kit would change this very file."""
    says = problem["says"]
    for pattern, sentence, repair in MEANING:
        found = re.search(pattern, says, re.I)
        if found:
            fill = lambda text: re.sub(r"\{(\d)\}", lambda m: (found[int(m[1])] or "?")[:200], text)      # noqa: E731, B023
            sentence, repair = fill(sentence), fill(repair)
            break
    else:
        sentence, repair = f"The server says: {says[:220]}", "Compare the file with one of the same kind in the game."
    if old_form:
        repair = f"Let the kit translate the whole pack: pack_port.py all {pack}"
    place = re.search(r"at position \d+: (.*?<--\[HERE\])", says)
    return {**problem, "sentence": sentence + (f" Here: {place[1]}" if place else ""), "do": repair or f"{FORMS} Let the kit translate the whole pack: pack_port.py all {pack}"}


# ---------------------------------------------------------------- the check
def wanted(text: str | None) -> list[str]:
    """--mc 26.3,26.4.1 or all; without it the version most servers run."""
    if not text:
        return [mc_versions.choose("new")]
    if text.strip().lower() == "all":
        return list(dict.fromkeys(mc_versions.choose(k) for k in ("kept", "new", "trial")))
    out = []
    for word in text.split(","):
        found = mc_versions.read(word.strip())
        if not found or not found["version"] or found["version"] not in mc_versions.table()["releases"]:
            raise Stop(f"{word.strip()!r} is not a Minecraft version this kit knows.", f"Use one of: {', '.join(mc_versions.releases())}, or all.")
        out.append(found["version"])
    return list(dict.fromkeys(out))


def translated(pack: Path, version: str) -> set[str]:
    """Files of a pack that the kit would write differently for this version: they have an old form."""
    import pack_port
    try:
        files = pack_port.read(pack)
        meta = json.loads(files["pack.mcmeta"].decode("utf-8-sig"))
        if meta.get("overlays") or mc_versions.form(version) is None:
            return set()
        new, _ = pack_port.port(files, "data", version)
    except (pack_port.PortError, KeyError, ValueError, OSError, zipfile.BadZipFile):
        return set()
    return {path for path, body in files.items() if new.get(path) != body and path != "pack.mcmeta"}


def check(packs: list[Path], version: str, *, keep: Path | None = None, memory: int = 1000) -> dict:
    """{"version", "starts", "seconds", "loaded", "findings"}: what the official server of this version says about these data packs."""
    with Official(version, packs, keep=keep, memory=memory) as server:
        up = server.start()
        listed = server.run("datapack list enabled") if up else ""
        found = server.problems()
    if not up and not found:
        found = [{"file": "", "line": None, "says": next((t for t in reversed(server_lines(keep)) if t.strip()), "the server ended without a word")}]
    old = {path for pack in packs for path in translated(Path(pack), version)} if found else set()
    loaded = [Path(p).name for p in packs if f"file/{Path(p).name}" in listed]
    findings = [explain(f, f["file"] in old, Path(packs[0]).name if packs else "PACK") for f in found]
    for pack in packs:
        if up and Path(pack).name not in loaded:
            findings.append({"file": Path(pack).name, "line": None, "says": "not loaded", "sentence": "The server did not take this pack at all.", "do": "pack.mcmeta has to lie at the top of the zip, not in a folder inside it."})
    return {"version": version, "starts": up, "seconds": round(server.seconds, 1), "loaded": loaded, "findings": findings}


def server_lines(log: Path | None) -> list[str]:
    return log.read_text(encoding="utf-8", errors="replace").splitlines() if log and log.is_file() else []


def tell(result: dict, most: int = 8) -> None:
    v, found = result["version"], result["findings"]
    if not result["starts"]:
        say(f"\n{v}: the server does NOT START with this pack. {len(found)} reason{'s' * (len(found) != 1)}:")
    elif found:
        say(f"\n{v}: the server starts after {result['seconds']:.0f} s, but {len(found)} thing{'s' * (len(found) != 1)} will not work:")
    else:
        say(f"\n{v}: loaded without a complaint after {result['seconds']:.0f} s.")
    groups: dict[tuple, list] = {}
    for f in found:
        groups.setdefault((f["sentence"], f["do"]), []).append(f)
    for n, ((sentence, do), those) in enumerate(list(groups.items())[:most], 1):
        first = those[0]
        where = (first["file"] or "in the log") + (f", line {first['line']}" if first["line"] else "") + (f" and {len(those) - 1} more" if len(those) > 1 else "")
        say(f"  {n}. {sentence}\n     {where}\n     -> {do}")
    if len(groups) > most:
        say(f"  {len(groups) - most} more kinds: --json shows all")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("check", help="start the official server with these data packs")
    p.add_argument("packs", nargs="+", type=Path, metavar="PACK", help="data pack: zip or folder")
    p.add_argument("--mc", metavar="VERSIONS", help="26.3, or several with commas, or all; default: the version most servers run")
    p.add_argument("--accept-eula", action="store_true", help=f"the user accepts the Minecraft EULA, {EULA}")
    p.add_argument("--log", type=Path, metavar="FILE", help="keep the console of the server here (with several versions their names are added)")
    p.add_argument("--memory", type=int, default=1000, metavar="MB")
    p.add_argument("--json", action="store_true")
    a = parser.parse_args(argv)
    try:
        for pack in a.packs:
            if not pack.exists():
                raise Stop(f"There is no pack at {pack}.", "Correct the path.")
        versions = wanted(a.mc)
        agreed(a.accept_eula)
        results = []
        for v in versions:
            if not a.json:
                say(f"Starting the official server {v} with {', '.join(p.name for p in a.packs)} ...")
            keep = a.log.with_name(f"{a.log.stem}-{v}{a.log.suffix}") if a.log and len(versions) > 1 else a.log
            results.append(check(a.packs, v, keep=keep, memory=a.memory))
            if not a.json:
                tell(results[-1])
        if a.json:
            say(json.dumps(results, ensure_ascii=False, indent=1))
        return int(any(r["findings"] or not r["starts"] for r in results))
    except Stop as e:
        print(f"\nStopped: {e.problem}\nWhat to do: {e.do}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
