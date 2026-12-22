#!/usr/bin/env python3
"""One command for daily work on the Four Seasons server. Python 3.10+, standard library only.

  ./seasons.py init                         create folders and password, download Paper, write the settings
  ./seasons.py start | stop | restart       through Docker Compose or systemd (MODE in seasons.conf)
  ./seasons.py status                       ping the server like a client does
  ./seasons.py console "say hello"          run a server command over RCON
  ./seasons.py backup                       save, archive, verify, rotate
  ./seasons.py list                         show the backups
  ./seasons.py restore latest|FILE --yes    verify, swap the data folder, start; undo when the server stays down
  ./seasons.py deploy X.jar [--sha256 H] [--dry-run]    replace a plugin; undo when the server or plugin fails
  ./seasons.py rollback                     undo the last deploy by hand

Exit code: 0 done, 1 refused or failed (the message says what state the server is in).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import tarfile
import time
import urllib.request
import zipfile
from contextlib import contextmanager
from pathlib import Path

DEFAULTS = {"MODE": "docker", "PORT": "25565", "RCON_PORT": "25575", "BIND": "0.0.0.0", "PUID": "1000", "PGID": "1000",
            "KEEP_RECENT": "6", "KEEP_DAILY": "7", "KEEP_WEEKLY": "4", "HEALTH_TIMEOUT": "240", "SERVICE": "four-seasons"}
# Rebuilt by the server itself, or worthless after a restore.
SKIP = {"cache", "libraries", "versions", "logs", "crash-reports", "session.lock"}
BACKUP_NAME = re.compile(r"^seasons-(\d{8}-\d{6})\.tar\.gz$")


class Refused(Exception):
    """Something the operator has to decide or fix."""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def plugin_info(jar: Path) -> tuple[str, str]:
    """(name, version) from the descriptor; refuses files that are no plugin."""
    try:
        with zipfile.ZipFile(jar) as z:
            if z.testzip():
                raise Refused(f"{jar.name} is damaged")
            source = next((n for n in ("paper-plugin.yml", "plugin.yml") if n in z.namelist()), None)
            text = z.read(source).decode("utf-8", "replace") if source else ""
    except (zipfile.BadZipFile, OSError) as e:
        raise Refused(f"{jar} is not a readable jar: {e}") from e
    found = {k: v.strip("'\" \t\r") for k, v in re.findall(r"^(name|version):(.*)$", text, re.M)}
    if not re.fullmatch(r"[\w .-]+", found.get("name", "")):
        raise Refused(f"{jar.name} has no plugin.yml or paper-plugin.yml with a name")
    return found["name"], found.get("version", "?")


def keep(names: list[str], recent: int, daily: int, weekly: int) -> set[str]:
    """Rotation: the newest `recent` files, the newest file of each of the last days and of each of the last weeks."""
    ordered = sorted((n for n in names if BACKUP_NAME.match(n)), reverse=True)
    kept, days, weeks = set(ordered[:recent]), [], []
    for name in ordered:
        date = dt.datetime.strptime(BACKUP_NAME.match(name)[1], "%Y%m%d-%H%M%S")
        for key, seen, limit in ((date.date(), days, daily), (date.isocalendar()[:2], weeks, weekly)):
            if key not in seen and len(seen) < limit:
                seen.append(key)
                kept.add(name)
    return kept


class Kit:
    def __init__(self, root: Path, say=lambda text: print(text, flush=True)):
        self.root, self.say = root, say
        self.data, self.backups, self.deploys = root / "data", root / "backups", root / "deploys"
        self.password_file = root / "secrets" / "rcon-password"
        self.conf = dict(DEFAULTS)
        conf = root / "seasons.conf"
        if conf.is_file():
            for number, line in enumerate(conf.read_text().splitlines(), 1):
                if line.strip() and not line.startswith("#"):
                    key, sep, value = line.partition("=")
                    if not sep or not re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
                        raise Refused(f"seasons.conf line {number} is not KEY=value: {line}")
                    self.conf[key] = value.strip()
        if self.conf["MODE"] not in ("docker", "systemd"):
            raise Refused(f"MODE must be docker or systemd, not {self.conf['MODE']}")

    # ---- talking to the server

    def rcon(self, command: str, timeout: float = 60) -> str:
        password = self.password_file.read_text().strip()
        with socket.create_connection(("127.0.0.1", int(self.conf["RCON_PORT"])), 5) as s:
            s.settimeout(timeout)

            def send(ident: int, kind: int, body: str) -> None:
                data = struct.pack("<ii", ident, kind) + body.encode() + b"\0\0"
                s.sendall(struct.pack("<i", len(data)) + data)

            def read(size: int) -> bytes:
                data = b""
                while len(data) < size:
                    part = s.recv(size - len(data))
                    if not part:
                        raise ConnectionError("the server closed RCON")
                    data += part
                return data

            def receive() -> tuple[int, str]:
                data = read(struct.unpack("<i", read(4))[0])
                return struct.unpack("<i", data[:4])[0], data[8:-2].decode("utf-8", "replace")

            send(1, 3, password)
            if receive()[0] == -1:
                raise Refused("RCON refused the password in secrets/rcon-password; restart the server after changing it")
            send(2, 2, command)
            return re.sub("§.", "", receive()[1])

    def ping(self) -> dict | None:
        """Server list ping. None when nobody answers."""
        try:
            with socket.create_connection(("127.0.0.1", int(self.conf["PORT"])), 3) as s:
                s.settimeout(5)
                s.sendall(b"\x13\x00\xff\xff\xff\xff\x0f\x09localhost" + struct.pack(">H", 25565) + b"\x01\x01\x00")
                data = b""
                while True:
                    part = s.recv(4096)
                    if not part:
                        return None
                    data += part
                    start = data.find(b"{")
                    if start >= 0:
                        try:
                            return json.loads(data[start:])
                        except (json.JSONDecodeError, UnicodeDecodeError):
                            continue
        except OSError:
            return None

    def wait_healthy(self) -> bool:
        end = time.monotonic() + int(self.conf["HEALTH_TIMEOUT"])
        while time.monotonic() < end:
            if self.ping():
                try:  # the port answers a little before RCON does
                    self.rcon("list")
                    return True
                except (OSError, ConnectionError):
                    pass
            time.sleep(1)
        return False

    def control(self, action: str) -> None:
        """start or stop; returns when the process is really gone after stop."""
        if self.conf["MODE"] == "docker":
            command = ["docker", "compose", "--env-file", str(self.root / "seasons.conf"), "-f", str(self.root / "compose.yaml")]
            command += ["up", "-d"] if action == "start" else ["stop"]
        else:
            command = ["systemctl", action, self.conf["SERVICE"]]
        run = subprocess.run(command, cwd=self.root, capture_output=True, text=True)
        if run.returncode:
            raise Refused(f"`{' '.join(command[:2])} {action}` failed: {(run.stderr or run.stdout).strip()[-600:]}")

    @contextmanager
    def lock(self):
        """Two operators, or cron and an operator, must not change the data at the same time."""
        path = self.root / ".seasons.lock"
        try:
            handle = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            owner = path.read_text().strip()
            if owner.isdigit() and Path("/proc", owner).exists():
                raise Refused(f"another seasons.py (process {owner}) is working; try again later") from None
            path.unlink(missing_ok=True)  # its owner is gone
            handle = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(handle, str(os.getpid()).encode())
        os.close(handle)
        try:
            yield
        finally:
            path.unlink(missing_ok=True)

    def own(self, path: Path) -> None:
        """Files created by root must belong to the server user."""
        if os.geteuid() == 0:
            for p in (path, *path.rglob("*")) if path.is_dir() else (path,):
                os.chown(p, int(self.conf["PUID"]), int(self.conf["PGID"]), follow_symlinks=False)

    # ---- commands

    def init(self) -> None:
        for folder in (self.data / "plugins", self.root / "cache", self.backups, self.deploys, self.password_file.parent):
            folder.mkdir(parents=True, exist_ok=True)
        self.backups.chmod(0o700)  # backups contain the RCON password and player data
        if not self.password_file.exists():
            self.password_file.touch(mode=0o600)
            self.password_file.write_text(secrets.token_hex(24) + "\n")
            self.say("created secrets/rcon-password")
        for source in sorted((self.root / "settings").rglob("*")):
            target = self.data / source.relative_to(self.root / "settings")
            if source.is_file() and not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(source, target)
                self.say(f"wrote data/{target.relative_to(self.data)}")
        self.fetch_paper()
        self.own(self.data)
        self.own(self.root / "cache")
        self.own(self.password_file)
        self.say("ready: set EULA=true in seasons.conf, then ./seasons.py start")

    def fetch_paper(self) -> None:
        """Download the pinned Paper build; a file with another checksum never replaces the current one."""
        url, expected, jar = self.conf.get("PAPER_URL"), self.conf.get("PAPER_SHA256", "").lower(), self.root / "paper.jar"
        if not url or (jar.is_file() and sha256(jar) == expected):
            return
        part = self.root / "paper.jar.part"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "season-server-kit/1.0"}), timeout=120) as r, part.open("wb") as f:
            shutil.copyfileobj(r, f)
        if sha256(part) != expected:
            part.unlink()
            raise Refused("the downloaded Paper jar does not match PAPER_SHA256; nothing was replaced")
        part.chmod(0o644)
        part.replace(jar)
        self.say(f"downloaded paper.jar ({expected[:16]})")

    def start(self) -> None:
        self.control("start")
        if not self.wait_healthy():
            raise Refused(f"not healthy after {self.conf['HEALTH_TIMEOUT']} s; read data/logs/latest.log or `docker compose logs`")
        self.status()

    def stop(self) -> None:
        self.control("stop")
        self.say("server is down, worlds saved")

    def restart(self) -> None:
        self.control("stop")
        self.start()

    def status(self) -> None:
        info = self.ping()
        if not info:
            raise Refused(f"no answer on port {self.conf['PORT']}")
        self.say(f"up: {info['version']['name']}, {info['players']['online']} of {info['players']['max']} players")

    def backup(self) -> Path:
        live = self.ping() is not None
        if not live and not any(self.data.glob("*/level.dat")):  # a new server writes level.dat at its first save
            raise Refused("data has no world (no */level.dat); nothing to back up")
        size = sum(p.stat().st_size for p in self.data.rglob("*") if p.is_file() and not SKIP & set(p.relative_to(self.data).parts))
        free = shutil.disk_usage(self.backups).free
        if free < size * 1.2:
            raise Refused(f"only {free >> 20} MB free for {size >> 20} MB of data; no backup written")
        target = self.backups / f"seasons-{dt.datetime.now(dt.timezone.utc):%Y%m%d-%H%M%S}.tar.gz"
        part = target.with_suffix(".part")
        try:
            if live:  # freeze the files: no writes between save-off and save-on
                self.rcon("save-off")
                reply = self.rcon("save-all flush", timeout=300)
                if "Saved the game" not in reply:
                    raise Refused(f"the server did not confirm the save: {reply!r}")
            with tarfile.open(part, "w:gz", compresslevel=1) as tar:  # region files are compressed already
                tar.add(self.data, arcname="data", filter=lambda i: None if SKIP & set(Path(i.name).parts) else i)
        except BaseException:
            part.unlink(missing_ok=True)
            raise
        finally:
            if live:
                self.rcon("save-on")
        try:
            worlds = self.verify(part)
        except Refused:
            part.unlink(missing_ok=True)
            raise
        part.chmod(0o600)
        Path(f"{target}.sha256").write_text(f"{sha256(part)}  {target.name}\n")
        part.rename(target)
        self.say(f"backup {target.name}: {target.stat().st_size / 1048576:.1f} MB, worlds {', '.join(worlds)}")
        self.rotate()
        return target

    def rotate(self) -> None:
        names = [p.name for p in self.backups.iterdir()]
        kept = keep(names, *(int(self.conf[k]) for k in ("KEEP_RECENT", "KEEP_DAILY", "KEEP_WEEKLY")))
        for name in sorted(n for n in names if BACKUP_NAME.match(n) and n not in kept):
            (self.backups / name).unlink()
            Path(f"{self.backups / name}.sha256").unlink(missing_ok=True)
            self.say(f"rotated out {name}")

    @staticmethod
    def verify(archive: Path) -> list[str]:
        """Read the whole archive; return its worlds. A cut or foreign file is refused."""
        worlds = []
        try:
            with tarfile.open(archive, "r:gz") as tar:
                for item in tar:
                    parts = Path(item.name).parts
                    if parts[0] != "data" or ".." in parts:
                        raise Refused(f"{archive.name} contains the unexpected path {item.name}")
                    if len(parts) == 3 and parts[2] == "level.dat":
                        worlds.append(parts[1])
        except (tarfile.TarError, EOFError, OSError) as e:
            raise Refused(f"{archive.name} is damaged: {e}") from e
        if not worlds:
            raise Refused(f"{archive.name} contains no world")
        return worlds

    def pick_backup(self, which: str) -> Path:
        if which == "latest":
            found = sorted(p for p in self.backups.iterdir() if BACKUP_NAME.match(p.name))
            if not found:
                raise Refused("there are no backups yet")
            return found[-1]
        for path in (Path(which), self.backups / which):
            if path.is_file():
                return path
        raise Refused(f"backup not found: {which}")

    def listing(self) -> None:
        for p in sorted(self.backups.iterdir()):
            if BACKUP_NAME.match(p.name):
                self.say(f"{p.name}  {p.stat().st_size / 1048576:8.1f} MB")

    def check_sum(self, archive: Path) -> None:
        note = Path(f"{archive}.sha256")
        if not note.is_file():
            raise Refused(f"{note.name} is missing, so the backup cannot be verified")
        if sha256(archive) != note.read_text().split()[0]:
            raise Refused(f"{archive.name} does not match its checksum; the current data was not touched")

    def restore(self, which: str, yes: bool) -> None:
        archive = self.pick_backup(which)
        self.check_sum(archive)
        worlds = self.verify(archive)
        if not yes:
            raise Refused(f"{archive.name} is good (worlds {', '.join(worlds)}). Restoring replaces ./data; add --yes to do it")
        stamp = f"{dt.datetime.now(dt.timezone.utc):%Y%m%d-%H%M%S}"
        fresh, old = self.root / f"data.new-{stamp}", self.root / f"data.before-restore-{stamp}"
        with tarfile.open(archive, "r:gz") as tar:  # unpack first: a full disk must not cost the running server
            tar.extractall(fresh, filter="tar")
        was_up = self.ping() is not None
        self.control("stop")
        self.data.rename(old)
        (fresh / "data").rename(self.data)
        fresh.rmdir()
        self.own(self.data)
        self.say(f"restored {archive.name}; the previous data is in {old.name}")
        if not was_up:
            return
        self.control("start")
        if self.wait_healthy():
            self.status()
            return
        self.control("stop")
        self.data.rename(fresh)
        old.rename(self.data)
        self.control("start")
        back = "is up again with the previous data" if self.wait_healthy() else "is NOT healthy with the previous data either"
        raise Refused(f"the restored server did not become healthy; it {back}. The failed restore is in {fresh.name}")

    def installed(self, name: str) -> list[Path]:
        found = []
        for jar in sorted((self.data / "plugins").glob("*.jar")):
            try:
                if plugin_info(jar)[0].lower() == name.lower():
                    found.append(jar)
            except Refused:
                continue
        return found

    def plugin_works(self, name: str) -> str:
        """Empty when the plugin runs, else the reason."""
        if not self.wait_healthy():
            return "the server did not become healthy"
        listed = re.findall(r"[\w.-]+", self.rcon("plugins"))
        if name not in listed:
            return f"{name} is not in the plugin list"
        log = self.data / "logs" / "latest.log"
        text = log.read_text(errors="replace") if log.is_file() else ""
        bad = re.search(rf"(Error occurred while enabling {re.escape(name)}\b.*|Could not load plugin '{re.escape(name)}.*|Disabling {re.escape(name)} v.*)", text)
        return bad[1] if bad else ""

    def deploy(self, jar: Path, expected: str | None, dry_run: bool) -> None:
        if not jar.is_file():
            raise Refused(f"not found: {jar}")
        name, version = plugin_info(jar)
        digest = sha256(jar)
        if expected and digest != expected.lower():
            raise Refused(f"checksum mismatch: the file is {digest}, expected {expected}")
        old = self.installed(name)
        target = self.data / "plugins" / f"{name.replace(' ', '_')}.jar"
        for p in old:
            self.say(f"replace  {p.name}  {plugin_info(p)[1]}  {sha256(p)[:16]}")
        self.say(f"install  {target.name}  {version}  {digest[:16]}" + ("" if expected else "  (no --sha256 given: the file was not compared with its source)"))
        if any(sha256(p) == digest for p in old):
            self.say("already installed; nothing to do")
            return
        if dry_run:
            self.say("dry run: nothing was changed")
            return
        record = self.deploys / f"{dt.datetime.now(dt.timezone.utc):%Y%m%d-%H%M%S}-{target.stem}"
        (record / "old").mkdir(parents=True)
        config = self.data / "plugins" / name
        if config.is_dir():
            shutil.copytree(config, record / "config", symlinks=True)
        staged = target.with_suffix(".jar.new")  # Paper only loads *.jar
        shutil.copy(jar, staged)
        self.own(staged)
        if sha256(staged) != digest:
            staged.unlink()
            raise Refused("the copy in plugins/ differs from the source; is the disk full? Nothing was changed")
        was_up = self.ping() is not None
        if was_up:
            self.rcon("say Restarting for an update. Back in a minute.")
            self.control("stop")
        (record / "deploy.json").write_text(json.dumps({"plugin": name, "installed": target.name, "had_config": config.is_dir()}) + "\n")
        for p in old:
            shutil.move(p, record / "old" / p.name)
        os.replace(staged, target)
        if not was_up:
            self.say("installed; the server was not running, so the plugin is untested")
            return
        self.control("start")
        problem = self.plugin_works(name)
        if problem:
            self.say(f"deploy failed: {problem}")
            self.rollback(record)
            raise Refused(f"{name} {version} was rolled back; the server runs as before")
        self.say(f"deployed {name} {version}; undo with ./seasons.py rollback")

    def rollback(self, record: Path | None = None) -> None:
        if record is None:
            found = sorted(p for p in self.deploys.iterdir() if (p / "deploy.json").is_file())
            if not found:
                raise Refused("there is no deploy to undo")
            record = found[-1]
        info = json.loads((record / "deploy.json").read_text())
        self.control("stop")
        plugins = self.data / "plugins"
        (plugins / info["installed"]).unlink(missing_ok=True)
        for p in (record / "old").iterdir():
            shutil.copy(p, plugins / p.name)
            self.own(plugins / p.name)
        if (record / "config").is_dir():
            shutil.rmtree(plugins / info["plugin"], ignore_errors=True)
            shutil.copytree(record / "config", plugins / info["plugin"], symlinks=True)
            self.own(plugins / info["plugin"])
        (record / "deploy.json").rename(record / "undone.json")
        self.control("start")
        if not self.wait_healthy():
            raise Refused("rolled back, but the server is not healthy; read data/logs/latest.log")
        self.say(f"rolled back {info['plugin']}; server is healthy")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    for name in ("init", "start", "stop", "restart", "status", "backup", "list", "rollback"):
        sub.add_parser(name)
    sub.add_parser("console").add_argument("line")
    p = sub.add_parser("restore")
    p.add_argument("which")
    p.add_argument("--yes", action="store_true")
    p = sub.add_parser("deploy")
    p.add_argument("jar", type=Path)
    p.add_argument("--sha256")
    p.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        kit = Kit(Path(__file__).resolve().parent)
        if args.command in ("status", "list", "console"):
            if args.command == "console":
                print(kit.rcon(args.line).rstrip())
            else:
                (kit.status if args.command == "status" else kit.listing)()
            return 0
        with kit.lock():
            if args.command == "restore":
                kit.restore(args.which, args.yes)
            elif args.command == "deploy":
                kit.deploy(args.jar, args.sha256, args.dry_run)
            else:
                getattr(kit, args.command)()
        return 0
    except Refused as e:
        print(f"stopped: {e}", file=sys.stderr)
    except (OSError, ConnectionError) as e:
        print(f"stopped: {e}. Check with ./seasons.py status", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
