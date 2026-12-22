#!/usr/bin/env python3
"""One command from a plugin jar to a pass or fail verdict.

    python3 qa.py MyPlugin.jar --accept-eula

It checks the jar, starts a throw-away Paper server on 127.0.0.1, lets bots play a scenario, measures every tick,
reads the log, stops the server and writes report.html and report.json. The same scenario first runs once without
the plugin (the control run), so a slow computer is not blamed on the plugin.

Needs Python 3.10+, a Java 21 JDK and Node 22+ with `npm install --omit=optional` done in the bot folder.
Exit code: 0 pass, 1 fail, 2 the check could not run.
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
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import jar_checks  # noqa: E402
from qa_report import render  # noqa: E402

MC = "1.21.11"
PAPER_BUILD = 133
PAPER_SHA = "2b1e11c038d4ea44d7932c3bbd00c41b120f7e5b7824dd008fdc4dd18e5e8db1"
PAPER_URL = f"https://fill-data.papermc.io/v1/objects/{PAPER_SHA}/paper-{MC}-{PAPER_BUILD}.jar"
PROBE = "SeasonQaProbe"
# The probe looks every 20 ms once a tick is 120 ms old. One sample can be chance; three in one method are about 60 ms.
STALL_SAMPLES = 3
# Log lines every offline test server prints; they say nothing about the plugin.
NOISE = re.compile(r"offline mode|insecure|will make no attempt to authenticate|online-mode|exploit|You should do this|"
                   r"Plugin raw|legacy plugin|Can't keep up|terminally deprecated|sun\.misc\.Unsafe|WARNING: |moved too quickly|moved wrongly|"
                   r"not using.*proxy|Paper Watchdog", re.I)
LOG_LINE = re.compile(r"^\[(\d\d:\d\d:\d\d) (INFO|WARN|ERROR|FATAL)\]: ?(.*)")


class SetupError(Exception):
    """The check itself could not run."""


def sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else hashlib.sha256(f.read()).hexdigest()


def find_bot_runner() -> Path:
    for folder in (HERE / "bot", HERE.parents[1] / "bot"):
        if (folder / "scenario-runner.mjs").is_file():
            return folder / "scenario-runner.mjs"
    raise SetupError("scenario-runner.mjs not found; keep the bot folder next to qa.py")


def paper_jar(given: str | None, cache: Path) -> Path:
    if given:
        path = Path(given).resolve()
        if not path.is_file():
            raise SetupError(f"no Paper jar at {given}")
        return path
    path = cache / f"paper-{MC}-{PAPER_BUILD}.jar"
    if not path.is_file():
        print(f"Downloading Paper {MC} build {PAPER_BUILD} ...", file=sys.stderr)
        part = path.with_suffix(".part")
        try:
            request = urllib.request.Request(PAPER_URL, headers={"User-Agent": "season-qa/1.0"})
            with urllib.request.urlopen(request, timeout=120) as r, part.open("wb") as f:
                shutil.copyfileobj(r, f)
        except OSError as e:
            raise SetupError(f"could not download Paper ({e}); pass --paper path/to/paper.jar") from e
        part.rename(path)
    if sha256(path) != PAPER_SHA:
        path.unlink()
        raise SetupError("the Paper download is damaged (checksum differs); run again")
    return path


class Rcon:
    """Just enough of the RCON protocol for `qaprobe` and `stop`."""

    def __init__(self, port: int, password: str):
        self.sock = socket.create_connection(("127.0.0.1", port), 10)
        self.sock.settimeout(60)
        self._send(1, 3, password)
        if self._receive()[0] == -1:
            raise SetupError("RCON refused the password")

    def _send(self, ident: int, kind: int, body: str) -> None:
        data = struct.pack("<ii", ident, kind) + body.encode() + b"\0\0"
        self.sock.sendall(struct.pack("<i", len(data)) + data)

    def _read(self, size: int) -> bytes:
        data = b""
        while len(data) < size:
            part = self.sock.recv(size - len(data))
            if not part:
                raise ConnectionError("RCON closed")
            data += part
        return data

    def _receive(self) -> tuple[int, str]:
        data = self._read(struct.unpack("<i", self._read(4))[0])
        return struct.unpack("<i", data[:4])[0], data[8:-2].decode("utf-8", "replace")

    def run(self, command: str) -> str:
        self._send(2, 2, command)
        return self._receive()[1]


def free_ports(count: int) -> list[int]:
    held = [socket.socket() for _ in range(count)]
    for s in held:
        s.bind(("127.0.0.1", 0))
    ports = [s.getsockname()[1] for s in held]
    for s in held:
        s.close()
    return ports


def java_tool(name: str) -> str:
    home = os.environ.get("JAVA_HOME")
    path = str(Path(home, "bin", name)) if home and Path(home, "bin", name).is_file() else shutil.which(name)
    if not path:
        raise SetupError(f"{name} not found. Install a Java 21 JDK and set JAVA_HOME.")
    version = subprocess.run([path, "-version"], capture_output=True, text=True)
    found = re.search(r'(\d+)[.\d]*', version.stderr + version.stdout)
    if not found or int(found[1]) < 21:
        raise SetupError(f"{path} is Java {found[1] if found else '?'}; Paper {MC} needs 21 or newer.")
    return path


def ensure_probe(cache: Path, repo: Path) -> Path:
    """Compile the probe against the API that the server itself unpacked. No Maven, no Gradle."""
    sources = [HERE / "probe" / "QaProbe.java", HERE / "probe" / "plugin.yml"]
    key = hashlib.sha256(b"".join(p.read_bytes() for p in sources)).hexdigest()[:12]
    jar = cache / f"probe-{key}.jar"
    return jar if jar.is_file() else compile_plugin(sources[0].parent, jar, repo)


def compile_plugin(folder: Path, jar: Path, repo: Path) -> Path:
    libraries = [str(p) for p in (repo / "libraries").rglob("*.jar")]
    if not libraries:
        raise SetupError("the Paper libraries are not unpacked yet")
    with tempfile.TemporaryDirectory(prefix="season-qa-") as out:
        run = subprocess.run([java_tool("javac"), "-proc:none", "-nowarn", "--release", "21", "-encoding", "UTF-8", "-cp", os.pathsep.join(libraries),
                              "-d", out, *map(str, folder.glob("*.java"))], capture_output=True, text=True)
        if run.returncode:
            raise SetupError(f"javac failed for {folder.name}:\n{run.stderr[-2000:]}")
        shutil.copy(folder / "plugin.yml", out)
        shutil.make_archive(str(jar.with_suffix("")), "zip", out)
        jar.with_suffix(".zip").replace(jar)
    return jar


def unpack_paper(paper: Path, repo: Path) -> None:
    """Paperclip patches the vanilla jar and unpacks its libraries once; later servers reuse the folder."""
    if (repo / "versions").is_dir() and (repo / "libraries").is_dir() and (repo / "ready").is_file():
        return
    repo.mkdir(parents=True, exist_ok=True)
    run = subprocess.run([java_tool("java"), "-Dpaperclip.patchonly=true", f"-DbundlerRepoDir={repo}", "-jar", str(paper)], cwd=repo, capture_output=True, text=True, timeout=900)
    if run.returncode or not (repo / "libraries").is_dir():
        raise SetupError(f"Paper could not prepare itself:\n{(run.stdout + run.stderr)[-1500:]}")
    (repo / "ready").touch()


def run_server(work: Path, paper: Path, repo: Path, plugins: list[Path], scenario: Path, memory: str) -> dict:
    """Start, play, stop. Returns the raw observations of one run."""
    (work / "plugins").mkdir(parents=True)
    for p in plugins:
        shutil.copy(p, work / "plugins")
    port, rcon_port = free_ports(2)
    password = secrets.token_hex(16)
    (work / "eula.txt").write_text("eula=true\n")
    settings = {"server-ip": "127.0.0.1", "server-port": port, "online-mode": "false", "enable-rcon": "true", "rcon.port": rcon_port, "rcon.password": password,
                "level-type": "minecraft\\:flat", "generate-structures": "false", "spawn-protection": 0, "view-distance": 4, "simulation-distance": 4,
                "max-players": 60, "difficulty": "peaceful", "pause-when-empty-seconds": -1, "motd": "Season QA", "allow-nether": "false"}
    (work / "server.properties").write_text("".join(f"{k}={v}\n" for k, v in settings.items()))
    (work / "bukkit.yml").write_text("settings:\n  allow-end: false\n  connection-throttle: -1\n")
    console = work / "console.log"
    result: dict = {"probe": None, "bots": None, "start_s": None, "stop_s": None, "exit": None, "problem": None}
    began = time.time()
    with console.open("w") as out:
        server = subprocess.Popen([java_tool("java"), "-Xms512M", f"-Xmx{memory}", "-XX:+UseG1GC", f"-DbundlerRepoDir={repo}", "-Dbstats.relocatecheck=false",
                                   "-jar", str(paper), "--nogui"], cwd=work, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        while "Done (" not in console.read_text(errors="ignore"):
            if server.poll() is not None:
                result["problem"] = f"the server stopped during start-up with code {server.returncode}"
                return result
            if time.time() - began > 300:
                result["problem"] = "the server did not finish starting within 300 s"
                return result
            time.sleep(0.5)
        result["start_s"] = round(time.time() - began, 1)
        rcon = Rcon(rcon_port, password)
        time.sleep(5)  # let start-up work settle
        rcon.run("qaprobe mark ready")
        report = work / "bots.json"
        bots = subprocess.run(["node", "--no-deprecation", str(find_bot_runner()), str(scenario), "--port", str(port), "--report", str(report)],
                              env={**os.environ, "MC_RCON_PORT": str(rcon_port), "MC_RCON_PASSWORD": password}, capture_output=True, text=True, timeout=900)
        if bots.returncode == 2 or not report.is_file():
            raise SetupError(f"the bots could not start: {bots.stderr.strip()[-600:]}")
        result["bots"] = json.loads(report.read_text())
        rcon.run("qaprobe mark end")
        rcon.run("qaprobe dump")
        result["probe"] = json.loads((work / "plugins" / PROBE / "probe.json").read_text())
        stopping = time.time()
        rcon.run("stop")
        try:
            result["exit"] = server.wait(60)
            result["stop_s"] = round(time.time() - stopping, 1)
        except subprocess.TimeoutExpired:
            result["problem"] = "the server did not stop within 60 s"
    except (ConnectionError, OSError, subprocess.TimeoutExpired) as e:
        result["problem"] = f"the server or the bots stopped answering: {e}"
    finally:
        if server.poll() is None:
            os.killpg(server.pid, signal.SIGKILL)
            server.wait()
        result["log"] = console.read_text(errors="replace")
    return result


def group_errors(log: str, classes: set[str]) -> list[dict]:
    """WARN and ERROR entries with their stack traces, equal ones counted together."""
    groups: dict[str, dict] = {}
    current = None
    for line in log.splitlines():
        head = LOG_LINE.match(line)
        if head:
            current = None
            if head[2] != "INFO" and not NOISE.search(head[3]):
                current = {"level": head[2], "text": head[3], "trace": []}
                groups.setdefault(str(id(current)), current)
        elif current is not None:
            current["trace"].append(line.strip())
    merged: dict[tuple, dict] = {}
    for g in groups.values():
        cause = next((t for t in reversed(g["trace"]) if t.startswith("Caused by:")), next((t for t in g["trace"] if not t.startswith("at ")), ""))
        frame = next((m[0] for t in g["trace"] if (m := re.search(r"([\w.$]+)\.([\w<>$]+)\(([^)]*)\)", t)) and m[1].replace(".", "/") in classes), "")
        entry = merged.setdefault((g["level"], cause or g["text"], frame),
                                  {"level": g["level"], "text": g["text"], "cause": cause.replace("Caused by: ", ""), "frame": frame, "count": 0, "own": bool(frame)})
        entry["count"] += 1
    return sorted(merged.values(), key=lambda e: (not e["own"], e["level"] == "WARN", -e["count"]))


def timings(run: dict) -> dict:
    """Tick numbers between the marks `ready` and `end`."""
    marks = {m["label"]: m for m in run["probe"]["marks"]}
    low, high = marks["ready"]["ms"], marks["end"]["ms"]
    ticks = [t for t in run["probe"]["ticks"] if low <= t[0] <= high]
    work = sorted(t[1] / 1000 for t in ticks)
    gaps = [max(t[2] / 1000, t[1] / 1000) for t in ticks]
    seconds: dict[int, float] = {}
    for t, gap in zip(ticks, gaps):
        second = (t[0] - low) // 1000
        seconds[second] = max(seconds.get(second, 0), gap)
    slowest = 20.0
    for i in range(len(ticks)):
        window = ticks[max(0, i - 99):i + 1]
        if len(window) == 100 and window[-1][0] > window[0][0]:
            slowest = min(slowest, 99_000 / (window[-1][0] - window[0][0]))
    return {"ticks": len(ticks), "mspt_mean": round(sum(work) / len(work), 2), "mspt_p95": round(work[int(len(work) * 0.95)], 2), "worst_ms": round(max(gaps)),
            "slow_ticks": sum(g > 100 for g in gaps), "lowest_tps": round(slowest, 1), "per_second": [round(seconds.get(s, 0), 1) for s in range(max(seconds) + 1)],
            "heap_mb": marks["end"]["heap_mb"]}


def blame(stalls: list[dict], classes: set[str]) -> list[dict]:
    """Who held the main thread: the plugin method nearest to the top of each sampled stack."""
    found: dict[str, dict] = {}
    for s in stalls:
        frames = [f for f in s["trace"].splitlines() if f]
        own = next((f for f in frames if f.split("#")[0].replace(".", "/") in classes), None)
        if own:
            entry = found.setdefault(own, {"where": own.replace("#", "."), "doing": frames[0].split(":")[0].replace("#", "."), "samples": 0})
            entry["samples"] += s["samples"]
    return sorted(found.values(), key=lambda e: -e["samples"])


def short(text: str) -> str:
    """Drop package names: a.b.C.method -> C.method."""
    return re.sub(r"\b(?:[a-z_][\w]*\.)+(?=[A-Z])", "", text)


def convicted(samples: int, slow_ticks: int, control_slow_ticks: int | None) -> bool:
    """A stall is the plugin's fault when it was seen there several times and the server without it was not just as slow."""
    return samples >= STALL_SAMPLES and (control_slow_ticks is None or slow_ticks > control_slow_ticks)


def growing(marks: list[dict], kind: str, name: str) -> list[int] | None:
    """The counts after each cycle when every cycle adds more with the same number of players, else None."""
    cycles = [m for m in marks if m["label"].startswith("cycle")]
    counts = [m[kind].get(name, 0) for m in cycles]
    same_players = len({m["players"] for m in cycles}) == 1
    return counts if len(counts) >= 3 and same_players and all(b > a for a, b in zip(counts, counts[1:])) else None


def judge(audit: dict, run: dict, control: dict | None) -> dict:
    """Turn observations into checks. Any failed check fails the plugin."""
    check, name, classes = jar_checks.check, audit["name"], set(audit["classes"])
    checks = [{**c, "group": "Jar"} for c in audit["checks"]]
    errors = group_errors(run["log"], classes)
    numbers = None

    def add(group: str, *values: str) -> None:
        checks.append({**check(*values), "group": group})

    if run["problem"]:
        add("Server", "server", "Server run", "fail", run["problem"], "Read the errors below and console.log.")
    if run["probe"]:
        enabled = run["probe"]["plugins"].get(name)
        add("Server", "enabled", "Plugin is enabled", "pass" if enabled else "fail", f"server ready after {run['start_s']} s" if enabled else "Paper did not load or enable it", "" if enabled else "The first error below says why.")
        bots = run["bots"]
        failed = [s for s in bots["steps"] if not s["ok"]]
        lost = [b for b in bots["bots"] if b["errors"]]
        add("Bots", "scenario", bots["name"], "pass" if bots["ok"] else "fail",
            f"{len(bots['steps'])} steps with {len(bots['bots'])} bots" if bots["ok"] else "; ".join([f"{s['name']}: {s['detail']}" for s in failed][:2] + [f"{b['name']}: {b['errors'][0]}" for b in lost][:2]),
            "" if bots["ok"] else "Fix the first failed step; later ones often follow from it.")
        numbers = {"plugin": timings(run), "control": timings(control) if control else None}
        culprits = blame(run["probe"]["stalls"], classes)
        base = numbers["control"]
        t = numbers["plugin"]
        note = f"worst tick {t['worst_ms']} ms, {t['slow_ticks']} ticks over 100 ms" + (f"; without the plugin {base['worst_ms']} ms and {base['slow_ticks']}" if base else "")
        if culprits:
            c = culprits[0]
            sure = convicted(c["samples"], t["slow_ticks"], base and base["slow_ticks"])
            add("Timing", "stall", "Main thread is never blocked", "fail" if sure else "warn",
                f"{short(c['where'])} held the main thread in {short(c['doing'])}, seen {c['samples']} time{'s' if c['samples'] > 1 else ''}; {note}",
                "Move this work off the main thread." if sure else "Not enough to blame the plugin on a busy machine. Run it again and see if the same method comes back.")
        elif base and t["worst_ms"] > 2 * base["worst_ms"] + 100:
            add("Timing", "stall", "Main thread is never blocked", "warn", f"{note}; no plugin method was caught in the act", "Profile with spark.")
        else:
            add("Timing", "stall", "Main thread is never blocked", "pass", note)
        for kind, fix in (("listeners", "Register once in onEnable, or call HandlerList.unregisterAll(listener) on quit."), ("tasks", "Cancel the player's tasks in PlayerQuitEvent.")):
            counts = growing(run["probe"]["marks"], kind, name)
            last = run["probe"]["marks"][-1][kind].get(name, 0)
            add("Leaks", kind, f"{kind.capitalize()} stay constant", "fail" if counts else "pass", f"{' → '.join(map(str, counts))} after each rejoin with the same players" if counts else f"{last} registered at the end", fix if counts else "")
        if run["exit"] is not None:
            add("Server", "stop", "Clean stop", "pass" if run["exit"] == 0 else "fail", f"stopped in {run['stop_s']} s with code {run['exit']}")
    own = [e for e in errors if e["own"] or name.lower() in e["text"].lower()]
    other = [e for e in errors if e not in own]
    if control:
        known = {e["cause"] or e["text"] for e in group_errors(control["log"], classes)}
        other = [e for e in other if (e["cause"] or e["text"]) not in known]
    bad = [e for e in own if e["level"] != "WARN"]
    add("Log", "errors", "No errors from the plugin", "fail" if bad else "warn" if own else "pass",
        "; ".join(f"{e['count']}x {short(e['cause'] or e['text'])}" + (f" at {short(e['frame'])}" if e["frame"] else "") for e in (bad or own)[:3]) if own else "none", "Open the first line of the trace that belongs to the plugin." if own else "")
    if other:
        add("Log", "other", "Other new log warnings", "warn", "; ".join(f"{e['count']}x {e['text'][:140]}" for e in other[:3]))
    failed = [c for c in checks if c["status"] == "fail"]
    return {"verdict": "fail" if failed else "pass", "checks": checks, "timings": numbers, "errors": own + other}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], epilog="See README.md for the scenario format.")
    parser.add_argument("jar", type=Path, help="plugin jar, or a folder with plugin.yml and .java files (compiled for you)")
    parser.add_argument("--accept-eula", action="store_true", help="you accept https://aka.ms/MinecraftEULA for the test server")
    parser.add_argument("--scenario", type=Path, default=HERE / "scenario-smoke.json")
    parser.add_argument("--with", dest="extra", type=Path, action="append", default=[], metavar="JAR", help="a plugin this one depends on; repeat for more")
    parser.add_argument("--out", type=Path, default=Path("qa-report"), help="folder for report.html, report.json and console.log")
    parser.add_argument("--paper", help="Paper jar to use instead of the pinned download")
    parser.add_argument("--memory", default="1G")
    parser.add_argument("--no-control", action="store_true", help="skip the run without the plugin (faster, less certain)")
    parser.add_argument("--cache", type=Path, default=Path.home() / ".cache" / "season-qa")
    args = parser.parse_args()
    if not args.accept_eula:
        raise SetupError("A Paper server needs the Minecraft EULA. Read https://aka.ms/MinecraftEULA and add --accept-eula.")
    for p in (args.jar, args.scenario, *args.extra):
        if not p.exists():
            raise SetupError(f"not found: {p}")
    if not shutil.which("node"):
        raise SetupError("node not found. Install Node 22 or newer.")
    args.cache.mkdir(parents=True, exist_ok=True)
    cache, began = args.cache.resolve(), time.time()

    def say(text: str) -> None:
        print(f"{time.time() - began:6.1f} s  {text}", file=sys.stderr, flush=True)

    paper = paper_jar(args.paper, cache)
    paper_sha = sha256(paper)
    repo = cache / f"paper-{paper_sha[:12]}"
    say("prepare Paper (first time only)")
    unpack_paper(paper, repo)
    probe = ensure_probe(cache, repo)
    with tempfile.TemporaryDirectory(prefix="season-qa-") as temp:
        jar = args.jar.resolve()
        if jar.is_dir():
            say(f"compile {jar.name}")
            jar = compile_plugin(jar, Path(temp) / f"{jar.name}.jar", repo)
        say("read the jar")
        try:
            audit = jar_checks.audit(jar, MC)
        except ValueError as e:
            raise SetupError(str(e)) from e
        control = None
        if not args.no_control:
            scenario = HERE / "scenario-smoke.json"
            saved = cache / f"control-{hashlib.sha256((paper_sha + sha256(scenario) + probe.name + args.memory + ''.join(sha256(p) for p in args.extra)).encode()).hexdigest()[:12]}.json"
            if saved.is_file() and time.time() - saved.stat().st_mtime < 1800:  # an older one says nothing about how busy the machine is now
                control = json.loads(saved.read_text())
                say("reuse the control run of the last 30 minutes")
            else:
                say("control run without the plugin")
                control = run_server(Path(temp) / "control", paper, repo, [probe, *args.extra], scenario, args.memory)
                if control["problem"] or not control["probe"]:
                    raise SetupError(f"the control run without the plugin already failed: {control['problem']}\n{control['log'][-1200:]}")
                saved.write_text(json.dumps(control))
        say(f"run with {audit['name']} {audit['version']}")
        run = run_server(Path(temp) / "server", paper, repo, [probe, jar, *args.extra], args.scenario.resolve(), args.memory)
        result = {"format": 1, "plugin": audit["name"], "version": audit["version"], "file": jar.name, "sha256": sha256(jar), "minecraft": MC, "paper_sha256": paper_sha,
                  "date": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "memory": args.memory, **judge(audit, run, control),
                  "marks": run["probe"]["marks"] if run["probe"] else [], "bots": run["bots"], "seconds": round(time.time() - began)}
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "report.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
        (args.out / "report.html").write_text(render(result))
        (args.out / "console.log").write_text(run["log"])
    for c in result["checks"]:
        print(f"{c['status'].upper():4}  {c['title']}: {c['detail']}")
    print(f"\n{result['verdict'].upper()}  {result['plugin']} {result['version']}  ->  {args.out / 'report.html'}")
    return 0 if result["verdict"] == "pass" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SetupError as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(2)
    except KeyboardInterrupt:
        sys.exit(130)
