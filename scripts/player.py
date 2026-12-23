#!/usr/bin/env python3
"""A stranger plays your server for some minutes: a test player with a mind of his own. Nobody tells him what to do.

  player.py evening --project FOLDER                          one evening of a character who has not been there yet; free, no account
  player.py evening --character child --minutes 5 --mind claude --yes      the same with a mind that has an opinion; uses the user's plan
  player.py crowd --characters newcomer,fighter,cheat         several one after the other
  player.py report                                            one page for the owner about all evenings of this version
  player.py list                                              characters, minds, evenings so far
  player.py exam                                              plants faults into a copy and counts which of them the players find

There is no field for a task, on purpose: who wants the shop tested uses ai_client.py play. An evening runs on a fresh copy of the test
world, which is thrown away; the player is a normal guest without rights. While he plays you may join and watch or talk to him: the address
is printed at the start. Everything he did lies in evenings/ of the project. Guide: references/player-with-a-mind.md
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_client  # noqa: E402
import mckit_try  # noqa: E402
import mckit_version  # noqa: E402
import player_exam  # noqa: E402
from mckit_project import KIT, Project, Stop, cache, digest, say, write_json  # noqa: E402
from player_body import WORDS, Body, recorded  # noqa: E402
from player_minecraft import MinecraftGame  # noqa: E402

CHARACTERS = KIT / "data" / "characters"
SERVER_MB, CLIENT_MB = 600, 950                                         # heap of the server, whole client
NEEDS_MB = {"wordless": 2200, "mind": 2500}                             # free memory without which an evening only becomes slow and unfair
TOGETHER_MB = 3500                                                      # with less, starting both at once would swap, and that is slower than one after the other
LEFT_OUT = {"server", "look", "history", "evenings", "node_modules", ".git", ".gradle", "__pycache__"}
SCRIPTS = Path(__file__).resolve().parent
ALONE = {"creationflags": 0x00000200 | 0x08000000} if os.name == "nt" else {"start_new_session": True}      # a process group of its own, and no console window
HIDDEN = {"creationflags": 0x08000000} if os.name == "nt" else {}


# ---------------------------------------------------------------- characters
def characters() -> dict[str, dict]:
    out = {}
    for path in sorted(CHARACTERS.glob("*.json")):
        out[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return dict(sorted(out.items(), key=lambda c: (c[0] == "control", c[0])))


def character(name: str, language: str) -> dict:
    """One character as he is played in one language: every text that exists in several becomes one."""
    known = characters()
    path = Path(name)
    if name in known:
        one = known[name]
    elif path.suffix == ".json" and path.is_file():                     # a character of the user's own
        one = {"id": path.stem, **json.loads(path.read_text(encoding="utf-8"))}
    else:
        raise Stop(f"There is no character {name!r}.", f"Choose from: {', '.join(known)}. Or give a .json file of your own, made like data/characters/control.json.")
    plain = {k: (v.get(language) or v.get("en") or next(iter(v.values()))) if isinstance(v, dict) and v and set(v) <= set(WORDS) else v for k, v in one.items()}
    return plain | {"speaks": language}


def language_for(project: Project, asked: str | None) -> str:
    if asked and asked not in WORDS:
        raise Stop(f"The players speak {', '.join(WORDS)}, not {asked}.", "--language en or --language vi")
    return asked or (project.languages[0] if project.languages[0] in WORDS else "en")


def next_character(project: Project) -> str:
    """Whoever has been there least often. The control is no visitor of his own."""
    been = [e.get("character", {}).get("id") for e in evenings(project)]
    names = [c for c in characters() if c != "control"]
    return min(names, key=lambda c: (been.count(c), names.index(c)))


# ---------------------------------------------------------------- what is left of an evening
def version(project: Project) -> str:
    """The state of the project an evening was played on: everything it is built from."""
    state = project.state()
    return str(state.get("joined") or digest(json.dumps(project.config, sort_keys=True)))[:12]


def evenings(project: Project) -> list[dict]:
    """All evenings of a project, oldest first, with their folder. Those of an exam are not among them, nor one that is being played right now."""
    from player_engine import completed
    out = []
    for file in sorted((project.root / "evenings").glob("*/evening.json")):
        try:
            told = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if told.get("open") and "player.py" in ai_client.command_line(int(told["open"])):
            continue
        out.append({**completed(told, file.parent), "folder": str(file.parent)})
    return out


def new_folder(project: Project, name: str, under: str = "") -> Path:
    base = project.root / "evenings"
    base.mkdir(exist_ok=True)
    if not (base / ".gitignore").exists():
        (base / ".gitignore").write_text("# Records of the test players. They can grow big and belong to this computer.\n*\n", encoding="utf-8")
    base = base / under if under else base
    stamp = datetime.datetime.now().strftime("%y%m%d-%H%M") + "-" if not under else ""
    for n in range(1, 100):
        folder = base / f"{stamp}{name}{'' if n == 1 else f'-{n}'}"
        if not folder.exists():
            folder.mkdir(parents=True)
            return folder
    raise Stop(f"There are already a hundred evenings called {name} from this minute.", "Wait a minute.")


# ---------------------------------------------------------------- the stage
def run_client(name: str, *words, seconds: float = 200) -> tuple[int, str]:
    """One command of ai_client.py: (code, what it said). In a process of its own, because the client starts while the server already talks here."""
    try:
        r = subprocess.run([sys.executable, "-B", str(SCRIPTS / "ai_client.py"), "--name", name, *map(str, words)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=seconds, env={"GALLIVM_PERF": "nopt", **os.environ, "PYTHONIOENCODING": "utf-8"}, **HIDDEN)      # GALLIVM_PERF: without a graphics card the first letters on the screen took 40 s and more
    except subprocess.TimeoutExpired:
        return 1, f"no answer within {seconds:.0f} s"
    return r.returncode, r.stdout.decode("utf-8", "replace").strip()


def free_memory() -> int | None:
    """MB that programs can still take; None where the system does not tell."""
    known = ai_client.free_memory()
    if known is None and os.name == "nt":
        import ctypes

        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), *((name, ctypes.c_ulonglong) for name in ("total", "free", "total_page", "free_page", "total_virtual", "free_virtual", "extended"))]
        now = Status(length=ctypes.sizeof(Status))
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(now)):
            known = now.free // 2**20
    return known


def end_tree(process: subprocess.Popen) -> None:
    """Ends a program and everything it started. Only for the server of a throw-away copy, whose world nobody needs."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **HIDDEN)
    else:
        with contextlib.suppress(OSError):
            os.killpg(process.pid, signal.SIGKILL)                      # it was started as the head of a group of its own


class Stage:
    """A throw-away copy of the project on a local test server, and one real client. Whatever happens, both end and the copy goes."""

    def __init__(self, project: Project, nick: str, language: str, mind: str = "wordless", show: bool = False, force: bool = False, eula: bool = False, client: str = "player", tell=say):
        self.project, self.nick, self.language, self.mind, self.show, self.force, self.eula, self.tell = project, nick, language, mind, show, force, eula, tell
        self.name, self.game = client, mckit_version.of(project)
        self.base = cache() / "player"
        self.folder = self.base / f"stage-{os.getpid()}"
        self.lock = self.base / "evening.lock"
        self.server: subprocess.Popen | None = None
        self.guard: subprocess.Popen | None = None
        self.address, self.port, self.facts = "", 0, {}
        self.planted: dict[str, dict] = {}
        self.coming: Later | None = None                                # the client on its way up
        self.mine = self.has_client = False

    # -- before anything starts
    def allowed(self) -> None:
        accepted = self.project.root / "server" / "eula.txt"
        if not self.eula and not (accepted.is_file() and "eula=true" in accepted.read_text(encoding="utf-8", errors="replace")):
            raise Stop("A Minecraft server may only start when you accept the Minecraft EULA (https://aka.ms/MinecraftEULA).", "Ask the user once. If he accepts it, add --accept-eula.")
        games = getattr(ai_client, "GAMES", {ai_client.GAME: None})
        if self.game not in games:
            raise Stop(f"This project is for Minecraft {self.game}; the kit has a client that a player can use for {' and '.join(games)}.", f"Try it with a copy of the project: mckit.py version {list(games)[-1]}")
        index = ai_client.index_name(self.game) if hasattr(ai_client, "index_name") else "mckit"
        if not (ai_client.root() / "assets" / "indexes" / f"{index}.json").is_file():
            raise Stop(f"The game client{f' of Minecraft {self.game}' if len(games) > 1 else ''} is not prepared on this computer yet.", f"{sys.executable} {SCRIPTS / 'ai_client.py'} prepare{f' --game {self.game}' if self.game != ai_client.GAME else ''}   (it says how much it downloads and asks first)")
        free, needs = free_memory(), NEEDS_MB["wordless" if self.mind == "wordless" else "mind"]
        if free is not None and free < needs and not self.force:
            raise Stop(f"Only {free} MB of memory are free; server, client{'' if self.mind == 'wordless' else ' and mind'} together need about {needs}. With less the player stands still while the computer swaps, and complains about that.",
                       "Close other programs (a browser frees most). --force tries anyway.")

    def take(self) -> None:
        """One evening at a time on one computer."""
        self.base.mkdir(parents=True, exist_ok=True)
        for _ in range(2):
            try:
                with self.lock.open("x", encoding="utf-8") as f:
                    f.write(json.dumps({"pid": os.getpid(), "stage": str(self.folder), "client": self.name}))
                self.mine = True
                return
            except FileExistsError:
                try:
                    other = json.loads(self.lock.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    other = {}
                if "player.py" in ai_client.command_line(int(other.get("pid", 0) or 0)):
                    raise Stop("Another evening is running on this computer.", "Wait until it is over. One at a time: two would share memory and spoil each other.") from None
                if other.get("stage"):
                    sweep(Path(other["stage"]), other.get("client", self.name))      # left over from a run that was killed
                self.lock.unlink(missing_ok=True)
        raise Stop("The lock of the test players could not be taken.", f"Delete {self.lock}")

    # -- opening
    def __enter__(self) -> Stage:
        self.allowed()
        self.take()
        try:
            self.guard = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "guard", str(self.folder), self.name], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **ALONE)
        except OSError:
            self.guard = None
        return self

    def __exit__(self, *_) -> None:
        self.close()

    def open(self, faults: list[str] | None = None) -> None:
        """Copy, faults of an exam, server, client, guest. The world is new every time: a purchase left over from yesterday once led to two false complaints."""
        began = time.time()
        self.stop_server()
        shutil.rmtree(self.folder, ignore_errors=True)
        root = self.project.root
        shutil.copytree(root, self.folder, symlinks=True, ignore=lambda folder, names: [n for n in names if Path(folder) == root and n in LEFT_OUT or n == "__pycache__"])
        self.planted = player_exam.plant_files(self.folder, faults) if faults else {}
        together = not self.has_client and (free_memory() or 9999) >= TOGETHER_MB
        self.start_server(self.call_client if together else None)
        if not self.has_client:
            self.coming = self.coming or Later(self.start_client)
            self.coming.result()
            self.coming = None
        if faults:
            self.planted |= player_exam.plant_live(self.folder, self.console(), faults, self.facts)
        self.join()
        self.tell(f"The stage is open after {time.time() - began:.0f} s. Who wants to watch joins {self.address} in the game" + (" (the chat reaches the player like any other player's words)." if self.mind != "wordless" else "."))

    def call_client(self) -> None:
        self.coming = Later(self.start_client)

    def start_server(self, up=None) -> None:
        """`mckit try` for a guest: he never gets rights, and mode and rules are those of the finished server. The creative mode of a test server hides faults.
        up: called as soon as the server has the memory it asked for."""
        self.port, log, free = mckit_try.free_port(), self.folder / "try.log", free_memory()
        heap = max(512, min(SERVER_MB, free - 560)) if free and self.force else SERVER_MB      # `try` wants 500 MB more than the heap to be free
        words = [sys.executable, "-B", str(SCRIPTS / "mckit.py"), "try", "--project", str(self.folder), "--accept-eula", "--offline", "--guest", self.nick, "--port", str(self.port), "--memory", f"{heap}M"]
        with log.open("wb") as out:
            self.server = subprocess.Popen(words, cwd=self.folder, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}, **ALONE)
        until, told = time.time() + 1200, 0                             # the first evening on a computer may have to fetch Paper
        while time.time() < until:
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            for line in lines[told:]:
                if re.match(r"(Getting|Preparing) ", line):
                    self.tell("  " + line)
            told = len(lines)
            if up and any(line.startswith("Starting ") for line in lines):
                up()
                up = None
            if any("Ready after" in line for line in lines):
                break
            if self.server.poll() is not None:
                told = " | ".join(line.strip() for line in log.read_text(encoding="utf-8", errors="replace").splitlines()[-4:] if line.strip())
                raise Stop("The test server did not start: " + told[:500], "Run it once by hand: mckit.py try --accept-eula --offline")
            time.sleep(0.4)
        else:
            raise Stop("The test server was not ready after twenty minutes.", f"Look into {log}")
        self.address = "localhost" + (f":{self.port}" if self.port != 25565 else "")
        self.facts = json.loads((self.folder / "build" / "state.json").read_text(encoding="utf-8"))["parts"].get("map", {}).get("result", {})

    def start_client(self) -> None:
        run_client(self.name, "stop")                                   # one that was left over from another program run
        code, told = run_client(self.name, "start", *(["--headless"] if ai_client.system() == "linux" and not self.show else []), *(["--game", self.game] if hasattr(ai_client, "GAMES") else []), "--memory", CLIENT_MB, "--player", self.nick,
                                "--size", "854x480", "--language", {"vi": "vi_vn"}.get(self.language, "en_us"), "--idle-exit", 6, "--timeout", 400, *(["--force"] if self.force else []), seconds=460)
        if code:
            raise Stop("The game client did not start: " + told[-500:], f"Try it by hand: {SCRIPTS / 'ai_client.py'} start --headless")
        self.has_client = True

    def console(self):
        """One line to the console of the copy, and its answer without colours."""
        now = json.loads((self.folder / "server" / "running.json").read_text(encoding="utf-8"))
        rcon = mckit_try.Rcon(now["rcon"], now["password"])
        return lambda line: re.sub("§.", "", rcon.run(line)).strip()

    def join(self) -> None:
        told = ""
        for wait in (0, 4, 8):
            time.sleep(wait)
            code, told = run_client(self.name, "connect", f"localhost:{self.port}", "--timeout", 120)
            if code:                                                    # a busy client answers too late although its player is in the world already
                code, _ = run_client(self.name, "wait_for", "world", "--timeout", 60)
            if not code:
                break
        else:
            raise Stop("The player could not join the test server: " + told[-400:], "Often the computer was too busy: close other programs and try again. Otherwise client.log says why.")
        rights = self.folder / "server" / "ops.json"
        if rights.is_file() and self.nick.casefold() in rights.read_text(encoding="utf-8").casefold():
            raise Stop(f"{self.nick} has operator rights on the copy; a guest must not.", "Take the name out of ops.json of the project's own server files.")
        run_client(self.name, "wait_for", "world", "packs", "--timeout", 40)

    # -- closing
    def keep_logs(self, out: Path) -> list[str]:
        """What server and client wrote about trouble; the copy with both logs is thrown away."""
        bad: list[str] = []
        for source, name in ((self.folder / "server" / "console.log", "server.log"), (ai_client.run_folder(self.name) / "game.log", "client.log")):
            with contextlib.suppress(OSError):
                shutil.copyfile(source, out / name)
                if name == "server.log":
                    bad = self.of_the_server(re.sub(r"\x1b\[[0-9;]*m", "", source.read_text(encoding="utf-8", errors="replace")).splitlines())
        return bad

    @staticmethod
    def of_the_server(lines: list[str]) -> list[str]:
        """Trouble of the project. A server that waited for the processor of this computer is none."""
        return [line for line in mckit_try.troubles(lines) if not re.search(r"has not responded for|Can't keep up|thread dump", line)]

    def stop_server(self) -> None:
        """Asks the server over its console, as Windows cannot ask a program to end; then `try` ends by itself. What does not listen is ended hard."""
        if self.server and self.server.poll() is None:
            if not sweep_server(self.folder) and os.name != "nt":
                self.server.terminate()                                 # it had not finished starting
            try:
                self.server.wait(5 if os.name == "nt" and not (self.folder / "server" / "running.json").exists() else 60)
            except subprocess.TimeoutExpired:
                end_tree(self.server)
                self.server.wait(20)
        self.server = None

    def stop_client(self) -> None:
        run_client(self.name, "stop")
        if self.coming:                                                 # it was still starting and may have come up just now
            self.coming.join(20)
            run_client(self.name, "stop")
            self.coming = None

    def close(self) -> None:
        for step in (self.stop_client, self.stop_server, lambda: shutil.rmtree(self.folder, ignore_errors=True)):
            try:
                step()
            except Exception as error:                                  # noqa: BLE001  the other things still have to be closed
                self.tell(f"  while closing: {error}")
        self.has_client = False
        if self.guard:
            with contextlib.suppress(OSError, ValueError):
                self.guard.stdin.write(b"done\n")
                self.guard.stdin.close()
            try:
                self.guard.wait(10)
            except subprocess.TimeoutExpired:                           # on a crowded computer it may still be starting itself; everything is closed, so nobody needs it
                self.guard.kill()
                self.guard.wait(10)
        if self.mine:
            self.lock.unlink(missing_ok=True)
            self.mine = False


class Later(threading.Thread):
    """A piece of work beside the main one; its error comes back with result()."""

    def __init__(self, work):
        super().__init__(daemon=True)
        self.work, self.error = work, None
        self.start()

    def run(self) -> None:
        try:
            self.work()
        except Exception as error:                                      # noqa: BLE001  handed on
            self.error = error

    def result(self) -> None:
        self.join()
        if self.error:
            raise self.error


def sweep_server(folder: Path) -> bool:
    """Stops the server of a stage over its console. False when none answers there."""
    now = mckit_try.running(folder / "server")
    if not now:
        return False
    with contextlib.suppress(OSError, ConnectionError):
        mckit_try.Rcon(now["rcon"], now["password"]).run("stop")
    for _ in range(80):
        if not mckit_try.taken(now["port"]):
            break
        time.sleep(0.5)
    return True


def sweep(folder: Path, client: str) -> None:
    """Ends what an evening left behind that was killed. Only a folder that is a stage is ever deleted."""
    sweep_server(folder)
    run_client(client, "stop")
    if folder.name.startswith("stage-") and folder.parent == cache() / "player":
        shutil.rmtree(folder, ignore_errors=True)


def guard(folder: str, client: str) -> int:
    """Waits beside an evening. When that program dies without a goodbye, its end of the pipe closes, and somebody has to turn off the lights."""
    if sys.stdin.readline().strip() == "done":
        return 0
    sweep(Path(folder), client)
    (cache() / "player" / "evening.lock").unlink(missing_ok=True)
    return 0


# ---------------------------------------------------------------- one evening
def set_the_stage(stage: Stage, out: Path, faults: list[str] | None = None) -> None:
    """Opens the stage. When that fails, the logs of server and client stay in the folder of the evening; without them nobody could say why."""
    try:
        stage.open(faults)
    except BaseException as error:
        stage.keep_logs(out)
        if not any(out.iterdir()):
            out.rmdir()
        elif isinstance(error, Stop):
            error.do = f"{error.do} Logs: {out}"
        raise


def how_it_ended(log: str) -> dict:
    """Why a server is not there any more, from its own log: {"kind": "crash" (its own fault), "stopped" (somebody asked it to) or "killed" (it had no time for a goodbye), "line"}."""
    crash = re.search(r".*(?:crash report|unexpected exception|OutOfMemoryError|fatal error has been detected|Server thread terminated).*", log, re.I)
    if crash:
        return {"kind": "crash", "line": re.sub(r"^(?:\[[^\]]*\]:?\s*)+", "", crash[0]).strip()[:200]}
    return {"kind": "stopped", "line": ""} if re.search(r"Stopping (?:the )?server", log) else {"kind": "killed", "line": ""}


SERVER_END = {"killed": "The test server stopped without a goodbye: the computer ended it, mostly for lack of memory. That is no fault of the project. Close other programs and let him play again.",
              "crash": "The test server crashed: {line}", "stopped": "Somebody stopped the test server."}


def live(stage: Stage, who: dict, mind: str, minutes: float, out: Path, a) -> dict:
    """The player is on the open stage; from here on only his character and the clock decide."""
    from player_engine import completed
    about, page = {"language": stage.language, "date": datetime.datetime.now().isoformat(timespec="minutes"), "mind": mind, "version": version(stage.project), "character": {k: who[k] for k in ("id", "name", "kind", "age", "device") if k in who}}, out / "evening.json"
    write_json(page, about | {"open": os.getpid()})                     # stands there from the beginning: a computer that is switched off leaves an evening one can still read
    game = MinecraftGame(ai_client.run_folder(stage.name) / "mckit-eyes.json", f"localhost:{stage.port}", who.get("device") == "phone")
    body = Body(game, who, out, minutes, stage.language)
    body.detect.promised |= {what for part, what in (("dialog", "menu"), ("quests", "quest"), ("pack", "shop")) if "dialog" in stage.project.parts and part in stage.project.parts}
    result: dict = {}
    try:
        body.start()
        if mind == "wordless":
            import player_wordless
            result = player_wordless.Wordless(body, a.seed).play()
        else:
            import player_engine
            before = next((e["folder"] for e in reversed(evenings(stage.project)) if e.get("character", {}).get("id") == who["id"] and e.get("mind") != "wordless" and Path(e["folder"]) != out), None) if a.again else None
            result = player_engine.evening(body, who, out, engine=mind, model=a.model, minutes=minutes, steps=a.steps, budget=a.budget, project=stage.project, again=before)
    except BaseException as error:
        if not isinstance(error, Exception) or game.reachable():
            body._end("broken off")
            raise
        body._outside_for_good("server gone")                           # whatever stumbled did so because the server was gone; the page says it in one sentence
    finally:
        body.close()
        game.close_lines()
        bad = stage.keep_logs(out)
        finds = sorted(body.detect.finds.values(), key=lambda f: (not f["sure"], f["n"]))
        if not result:                                                  # cut off: what the mind could still write down, if it could
            with contextlib.suppress(OSError, ValueError):
                result = json.loads(page.read_text(encoding="utf-8"))
        told = {**about, "date": datetime.datetime.now().isoformat(timespec="minutes"), "minutes": round((body.clock.now() - body.lost_before) / 60, 1), **result, "mind": mind, "version": about["version"], "deaths": body.deaths, "slow": round(body.slow), "lost": round(body.lost), **({"broke": body.broke} if body.broke is not None else {}),
                "character": about["character"], "finds": [{k: f.get(k) for k in ("what", "words", "sure", "times", "n", "picture")} for f in finds], "server_trouble": bad[:20]}
        told.pop("open", None)
        told = completed(told, out)
        if body.over == "server gone":
            log = out / "server.log"
            told |= {"why": "server gone", "server_end": how_it_ended(log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "")}
        page.write_text(json.dumps(told, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return told


CUT_SHORT = {"thrown out": "The server sent him away in the middle. server.log in the record says why; that has to be repaired first.", "not let back in": "He left, came back and was not let in. Try it by hand: join, leave, join again.",
             "server gone": "The evening was cut short, so that nothing more was found means nothing."}


def show(told: dict, out: Path) -> None:
    from player_witness import overloaded
    name = f"{told['character'].get('name', '')} ({told['character'].get('kind', '')})"
    say(f"\n{name}: {told['minutes']:g} minutes, {told.get('steps', 0)} acts, ended: {told.get('why', '')}")
    if told.get("tale"):
        say("  " + told["tale"].replace("\n", "\n  "))
    if told.get("last_words"):
        say(f"  He was cut off before he could tell. The last thing he said: {told['last_words']}")
    if told.get("usd"):
        say(f"  cost at list price: {'about ' if told.get('usd_about') else ''}{told['usd']:.2f} dollars" + (", taken from the user's plan" if told.get("plan") else ""))
    for f in told["finds"]:
        say(f"  {'FOUND' if f['sure'] else 'look '}  {f['words']}" + (f"   [{f['picture']}]" if f.get("picture") else ""))
    for line in told["server_trouble"][:5]:
        say(f"  server log  {line[:200]}")
    if told.get("server_end"):
        say("  " + SERVER_END[told["server_end"]["kind"]].format(line=told["server_end"].get("line", "")))
    elif told.get("broke") is not None:
        say("  The computer closed his game in the middle, mostly for lack of memory. That is no fault of the project: close other programs and let him play again.")
    if overloaded(told):
        say(f"  The computer was too busy for {round(told.get('slow', 0) + told.get('lost', 0))} seconds of it. What this evening says about speed and difficulty does not count; close other programs and let him play again.")
    if told.get("why") in CUT_SHORT:
        say(f"  {CUT_SHORT[told['why']]}")
    elif not told["finds"]:
        say("  Nothing found. That does not mean that nothing is wrong: one evening meets only a part.")
    say(f"  record: {out}")


def settle(a) -> None:
    """Can this mind play here? Said before a server starts. And the user's yes, once, to use his plan or key."""
    if a.mind == "wordless":
        return
    import player_engine
    try:
        one = player_engine.mind(a.mind, a.model)
    except Stop as error:
        raise Stop(error.problem, f"{error.do.rstrip('.')}. Or wordless: free, no account, always ready.") from None
    problem = one.ready()
    if problem:
        raise Stop(f"{one.name} cannot play here: {problem}.", "player.py list shows which minds can. The wordless one always plays: --mind wordless")
    if a.yes:
        player_engine.agree(a.mind)
    player_engine.prepare(a.mind, a.model, Project.find(a.project))     # the plan and what the mind knows, before a server starts for nothing


def run_evening(a) -> int:
    project = Project.find(a.project)
    language = language_for(project, a.language)
    who = character(a.character or next_character(project), language)
    minutes = limits(a.minutes or who.get("minutes", 6))
    settle(a)
    say(f"{who['name']}, {who['kind']}, joins {project.name} for {minutes:g} minutes ({a.mind}).")
    with Stage(project, who["nick"], language, a.mind, a.show, a.force, a.accept_eula) as stage:
        out = new_folder(project, who["id"])
        set_the_stage(stage, out)
        told = live(stage, who, a.mind, minutes, out, a)
    show(told, out)
    say("  page for the owner: player.py report")
    return 0


def run_crowd(a) -> int:
    project = Project.find(a.project)
    language = language_for(project, a.language)
    names = [x.strip() for x in a.characters.split(",") if x.strip()] if a.characters else [c for c in characters() if c != "control"]
    people = [character(n, language) for n in names]
    settle(a)
    guest, done = f"{'Khach' if language == 'vi' else 'Guest'}_{random.randrange(10, 99)}", []
    with Stage(project, guest, language, a.mind, a.show, a.force, a.accept_eula) as stage:
        for who in people:                                              # the client stays, the world is new for each: every evening is a first visit
            out = new_folder(project, who["id"])
            say(f"\n{who['name']}, {who['kind']}:")
            try:
                set_the_stage(stage, out)
                told = live(stage, who, a.mind, limits(a.minutes or who.get("minutes", 6)), out, a)
            except Stop as error:                                       # one evening that fails does not cost the others
                say(f"  {error.problem}\n  -> {error.do}")
                if stage.server is None or stage.server.poll() is not None or not stage.has_client:
                    break
                continue
            done.append(told)
            show(told, out)
    say(f"\n{len(done)} of {len(people)} evenings are done. One page about all of them: player.py report")
    return 0 if len(done) == len(people) else 1


def limits(minutes: float) -> float:
    if not 0.5 <= minutes <= 60:
        raise Stop(f"An evening of {minutes:g} minutes is not possible.", "Half a minute to an hour; 5 to 8 are usual.")
    return float(minutes)


# ---------------------------------------------------------------- report, list
def page_before(to: Path, chosen: list[dict]) -> Path | None:
    """report.json of the page before, when it was about other evenings: so the new page can name what nobody met again after the repair."""
    now, kept = to / "report.json", to / "report-before.json"
    with contextlib.suppress(OSError, ValueError, KeyError):
        old = {Path(e["folder"]).name for e in json.loads(now.read_text(encoding="utf-8"))["evenings"]}
        if not old & {Path(e["folder"]).name for e in chosen}:
            shutil.copyfile(now, kept)
    return kept if kept.is_file() else None


def run_report(a) -> int:
    import player_report
    import player_witness
    project = Project.find(a.project)
    language, now = language_for(project, a.language), version(project)
    some = evenings(project)
    played = [e for e in some if any(m.get("kind") == "step" for m in recorded(Path(e["folder"])))]
    if len(played) < len(some):
        say(f"{len(some) - len(played)} of {len(some)} evenings ended before the first act and are left out.")
    some = played
    chosen = [e for e in some if e.get("version") == now] if not a.all else some
    if not chosen and some:
        chosen = [e for e in some if e.get("version") == some[-1].get("version")]
        say("Nobody has played the present version yet; this is about the last one that was played.")
    if not chosen:
        raise Stop("Nobody has played here yet.", "player.py evening")
    for e in chosen:
        folder = Path(e["folder"])
        if player_witness.open_case(folder, language, not a.no_model):
            player_witness.witness(folder, engine=None if a.no_model else "claude", language=language)
    to = project.root / "evenings" / "report"
    page = player_report.report([Path(e["folder"]) for e in chosen], to, language, project, None if a.no_model else "claude", before=page_before(to, chosen))
    say((to / "report.txt").read_text(encoding="utf-8"))
    say(f"page: {page}\nfor the assistant: {to / 'report.json'}, scenarios in {to / 'scenarios'}")
    return 0


def run_list(a) -> int:
    say("Characters (--character):")
    language = a.language or "en"
    for name, c in characters().items():
        one = character(name, language if language in WORDS else "en")
        say(f"  {name:10} {one['name']}, {c['age']}, {one['kind']}; {'phone' if c['device'] == 'phone' else 'computer'}, usually {c['minutes']} minutes")
    say("\nMinds (--mind):\n  wordless     no language model, free, always ready: tries everything, has no opinion")
    try:
        import player_engine
        for e in player_engine.engines():
            say(f"  {e['id']:12} {e['name']}: " + ("ready" if e["ready"] else f"not here: {e['why']}") + ("" if e.get("tried") else " (nobody has tried it with an account yet)"))
    except ImportError:
        pass
    try:
        project = Project.find(a.project)
    except Stop:
        return 0
    some, now = evenings(project), version(project)
    say(f"\nEvenings of {project.name}:" + ("" if some else " none yet"))
    for e in some:
        sure = sum(1 for f in e.get("finds", []) if f.get("sure"))
        say(f"  {Path(e['folder']).name:28} {e.get('mind', ''):9} {e.get('minutes', 0):>4} min  {sure} found" + ("   this version" if e.get("version") == now else ""))
    return 0


# ---------------------------------------------------------------- the exam
def run_exam(a) -> int:
    if a.catalogue:
        for name, (en, vi, *_) in player_exam.CATALOGUE.items():
            say(f"  {name:16} {en} | {vi}")
        return 0
    project = Project.find(a.project)
    file = project.root / "evenings" / "exams.jsonl"
    if a.history:
        lines = player_exam.history(file)
        say(player_exam.table(lines) if lines else "No exam yet: player.py exam")
        return 0
    if a.apart:
        return run_apart(project)
    language, faults = language_for(project, a.language), player_exam.choose(a.faults)
    people = [character(x.strip(), language) for x in a.characters.split(",") if x.strip()]
    settle(a)
    kit = json.loads((KIT / "manifest.json").read_text(encoding="utf-8")).get("version", "") if (KIT / "manifest.json").is_file() else ""
    under, results = "exam-" + datetime.datetime.now().strftime("%y%m%d-%H%M"), []
    rounds = [r for r, wanted in (("planted", not a.clean), ("clean", a.clean or not a.no_clean)) if wanted]
    with Stage(project, f"Guest_{random.randrange(10, 99)}", language, a.mind, a.show, a.force, a.accept_eula) as stage:
        for kind in rounds:
            for who in people:
                out = new_folder(project, f"{kind}-{who['id']}", under)
                set_the_stage(stage, out, faults if kind == "planted" else None)
                if kind == "planted":
                    say(f"\n{who['name']} ({who['id']}) meets {len(stage.planted)} planted faults" + (f"; no room in this project for: {', '.join(sorted(set(faults) - set(stage.planted)))}" if set(faults) - set(stage.planted) else ""))
                else:
                    say(f"\n{who['name']} ({who['id']}) plays the clean copy")
                told = live(stage, who, a.mind, limits(a.minutes or who.get("minutes", 6)), out, a)
                line = {"mind": a.mind, "model": told.get("model") or "", "kit": kit, "round": kind, "character": who["id"], "seed": told.get("seed"), "minutes": told["minutes"], "steps": told.get("steps", 0), "version": told["version"], "where": stage.planted, "folder": out.relative_to(project.root).as_posix(), **player_exam.score(out, stage.planted, told)}
                player_exam.remember(file, line)
                write_json(out / "exam.json", line)
                results.append(line)
                for name in line["planted"]:
                    say(f"  {'found ' if name in line['found'] else 'told  ' if name in line['told'] else 'MISSED'} {name}: {player_exam.CATALOGUE[name][0]}")
                for other in line["other"]:
                    say(f"  {'false alarm, or a real fault of the project' if kind == 'clean' else 'not planted'}: {other['words']}   [{out / 'pictures' / other['picture'] if other.get('picture') else out}]")
    hard = [x for x in results if x["planted"]]
    if hard:
        met = {f for x in hard for f in (*x["found"], *x["told"])}
        say(f"\nTogether: {len(met)} of {len({f for x in hard for f in x['planted']})} planted faults in {len(hard)} evenings.")
    say(f"\nAll exams of this project so far:\n{player_exam.table(player_exam.history(file))}")
    return 0


def run_apart(project: Project) -> int:
    """Do the characters really play differently? From the records of all evenings and exams of this project."""
    some: dict[tuple, dict[str, list]] = {}
    for file in sorted((project.root / "evenings").rglob("evening.json")):
        told = json.loads(file.read_text(encoding="utf-8"))
        if told.get("steps", 0) >= 10 and (file.parent / "timeline.jsonl").is_file():
            some.setdefault((told.get("mind", ""), told.get("model") or ""), {}).setdefault(told["character"]["id"], []).append(player_exam.habits(file.parent))
    known, said = characters(), False
    for (mind, model), people in some.items():
        if len(people) < 2 or all(len(e) < 2 for e in people.values()):
            continue
        said, r, control = True, player_exam.apart(people), people.get("control", [])
        say(f"{f'{mind} {model}'.strip()}: two evenings of one character differ by {r['within_mean']:.2f}, two characters by {r['between_mean']:.2f}.")
        for name, own in people.items():
            if name == "control":
                continue
            count = "" if not control else ", his own way shows in the record" if player_exam.separates(known.get(name, {}), own, control) else ", plays like the control: his findings are not those of another kind of player"
            say(f"  {name:10} {len(own)} evenings{count}")
    if not said:
        say("Not enough evenings yet: at least two characters, one of them twice, with one mind. The control belongs to them: player.py crowd --characters control,explorer,talker")
    return 0


# ---------------------------------------------------------------- shell
def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="player.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    jobs = p.add_subparsers(dest="job", required=True, metavar="COMMAND")

    def one(name: str, run, text: str, plays: bool = False) -> argparse.ArgumentParser:
        c = jobs.add_parser(name, help=text, description=text)
        c.set_defaults(run=run)
        c.add_argument("--project", metavar="FOLDER", help="default: the project of this folder")
        c.add_argument("--language", metavar="en|vi", help="language of the player and of what he is told; default: the first of the project")
        if plays:
            c.add_argument("--mind", metavar="NAME", default="wordless", help="wordless (default, free, no opinion), claude, codex, gemini: the user's plan; key: his API key; local: a model on this computer. All: player.py list")
            c.add_argument("--minutes", type=float, help="default: as long as this character usually plays")
            c.add_argument("--model", help="for example sonnet; default: the middle one of that mind")
            c.add_argument("--steps", type=int, default=60, help="most acts of a mind with words, default %(default)s")
            c.add_argument("--budget", type=float, default=1.5, metavar="DOLLARS", help="most a mind with words may cost at list price, default %(default)s")
            c.add_argument("--seed", type=int, help="dice of the wordless mind; default: others every time")
            c.add_argument("--yes", action="store_true", help="the user has agreed that players may use his plan or key; asked once")
            c.add_argument("--accept-eula", action="store_true", help="the user accepts the Minecraft EULA, https://aka.ms/MinecraftEULA; not needed when `mckit try` was accepted here")
            c.add_argument("--show", action="store_true", help="Linux with a screen: show the window of the player")
            c.add_argument("--force", action="store_true", help="start although too little memory is free")
            c.set_defaults(again=False)
        return c
    c = one("evening", run_evening, "one player lives on a fresh copy of the test world for some minutes", True)
    c.add_argument("--character", metavar="NAME", help="see player.py list; default: whoever has been here least often. Or a .json file of your own")
    c.add_argument("--again", action="store_true", help="the same character comes back the next day and remembers (minds with words)")
    c = one("crowd", run_crowd, "several characters one after the other, each on a fresh copy", True)
    c.add_argument("--characters", metavar="A,B,C", help="default: all eight")
    c = one("report", run_report, "one page for the owner about the evenings of this version")
    c.add_argument("--all", action="store_true", help="also evenings of older versions of the project")
    c.add_argument("--no-model", action="store_true", help="without the witness and the editor, who use the user's plan")
    one("list", run_list, "characters, minds and the evenings so far")
    c = one("exam", run_exam, "measure the players: planted faults found and missed, false alarms on a clean copy", True)
    c.add_argument("--characters", metavar="A,B,C", default="control,achiever,explorer", help="default: %(default)s")
    c.add_argument("--faults", metavar="A,B,C", help="default: all of the catalogue")
    c.add_argument("--clean", action="store_true", help="only the clean copy")
    c.add_argument("--no-clean", action="store_true", help="only the copy with the faults")
    c.add_argument("--history", action="store_true", help="what all exams of this project have shown")
    c.add_argument("--catalogue", action="store_true", help="which faults can be planted")
    c.add_argument("--apart", action="store_true", help="do the characters really play differently? from the records of all evenings")
    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["guard"] and len(argv) == 3:
        return guard(argv[1], argv[2])
    a = parser().parse_args(argv)

    def leave(*_):
        raise KeyboardInterrupt
    if threading.current_thread() is threading.main_thread() and hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, leave)
    try:
        return a.run(a)
    except Stop as error:
        print(f"{error.problem}" + (f"\n  -> {error.do}" if error.do else ""), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Stopped." + (" Server and client are closed." if a.job in ("evening", "crowd", "exam") else ""), file=sys.stderr)
        return 130


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
