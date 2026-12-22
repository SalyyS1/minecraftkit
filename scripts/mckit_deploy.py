"""mckit deploy: put the project on the user's real server. Look first, show the plan, then act only with the code of that plan.

Works with Pterodactyl and Pelican panels through their client API (one key does everything), and with plain SFTP, where the
user stops and starts the server. Before anything changes, the old files are moved into a folder of their own on the server, and
`--rollback` puts them back. The key is read from a private file or the environment; it is never printed and never in the project.
"""
from __future__ import annotations

import io
import json
import os
import posixpath
import re
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from pathlib import Path

import mckit_build
import mckit_try
from hosting_bridge import normalize_panel_url, open_sftp_session, redact_secrets, safe_remote_path
from mckit_project import MINECRAFT, Project, Stop, command, digest, files_in, say, write_json

AGENT = "mc-project-deploy/1.0"
WAIT = 1.0                                                             # seconds between two looks at the server


# ---------------------------------------------------------------- the key
def private() -> Path:
    base = Path(os.environ["MCKIT_PRIVATE_DIR"]) if os.environ.get("MCKIT_PRIVATE_DIR") else Path(os.environ.get("APPDATA", Path.home())) / "minecraftkit" if os.name == "nt" else Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "minecraftkit"
    base.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        base.chmod(0o700)
    return base


def key_file(project: Project) -> Path:
    return private() / f"{project.ns}.key.txt"


def read_key(project: Project) -> str:
    found = os.environ.get("MCKIT_PANEL_TOKEN") or os.environ.get("MCKIT_SFTP_PASSWORD") or ""
    path = key_file(project)
    if not found and path.is_file():
        if os.name != "nt" and stat.S_IMODE(path.stat().st_mode) & 0o077:
            path.chmod(0o600)
        found = path.read_text(encoding="utf-8-sig")
    return found.strip()


def ask_key(project: Project) -> int:
    """Make the empty private file and open it in an editor. The user pastes the key there, not into the chat."""
    path = key_file(project)
    if not path.exists():
        path.touch(mode=0o600)
    opened = False
    try:
        if os.name == "nt":
            subprocess.Popen(["notepad", str(path)])
            opened = True
        elif sys.platform == "darwin":
            opened = subprocess.run(["open", "-t", str(path)]).returncode == 0
        elif os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
            opened = subprocess.run(["xdg-open", str(path)], capture_output=True).returncode == 0
    except OSError:
        opened = False
    say("Tell the user, in their language:\n"
        "  1. Open the website of your server host, click your account (top right), then API Credentials, then Create. Copy the key.\n"
        f"  2. {'A text window just opened: paste the key there and save.' if opened else f'Open this file, paste the key and save: {path}'}\n"
        "  3. Say \"done\" here. Do not paste the key into the chat.")
    return 0


# ---------------------------------------------------------------- two ways to reach a server
class Panel:
    """Files, power and console of one server behind a Pterodactyl or Pelican panel."""
    power = True

    def __init__(self, url: str, key: str, server: str = ""):
        self.url, self.key = normalize_panel_url(url), key
        if self.url.startswith("http://") and urllib.parse.urlparse(self.url).hostname not in ("127.0.0.1", "localhost"):
            raise Stop("The panel address begins with http://, so the key would travel unprotected.", "Use the https:// address of the panel.")
        if not server:
            servers = [s["attributes"] for s in self.call("GET", "")["data"]]
            if len(servers) != 1:
                raise Stop(f"The key opens {len(servers)} servers: {', '.join(s['identifier'] + ' = ' + s['name'] for s in servers) or 'none'}.", "Ask which one, then add --server ID.")
            server = servers[0]["identifier"]
        self.id = server
        self.info = self.call("GET", f"/servers/{server}")["attributes"]
        self.name = self.info.get("name", server)

    def call(self, method: str, path: str, body=None, raw: bool = False, data: bytes | None = None):
        headers = {"Authorization": f"Bearer {self.key}", "Accept": "application/json", "User-Agent": AGENT}
        if body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        elif data is not None:
            headers["Content-Type"] = "text/plain"
        request = urllib.request.Request(f"{self.url}/api/client{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=60) as r:
                answer = r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 and raw:
                raise FileNotFoundError(path) from None
            text = redact_secrets(e.read().decode("utf-8", "replace")[:300], (self.key,))
            if e.code in (401, 403):
                raise Stop(f"The panel refused the key ({e.code}).", f"Make a new key (API Credentials) and put it in the private file: {command('deploy --key')}") from None
            raise Stop(f"The panel answered {e.code} to {method} {path.split('?')[0]}: {text}", "Nothing else was sent. Look at the panel, then try again.") from None
        except OSError as e:
            raise Stop(f"The panel did not answer: {redact_secrets(str(e), (self.key,))}", "Check the address of the panel and the internet connection.") from None
        return answer if raw else json.loads(answer) if answer.strip() else {}

    def _files(self, rest: str) -> str:
        return f"/servers/{self.id}/files/{rest}"

    def list(self, folder: str) -> dict[str, int]:
        data = self.call("GET", self._files("list?directory=" + urllib.parse.quote(safe_remote_path(folder), safe="")))["data"]
        return {f["attributes"]["name"]: f["attributes"]["size"] if f["attributes"]["is_file"] else -1 for f in data}

    def read(self, path: str) -> str:
        return self.call("GET", self._files("contents?file=" + urllib.parse.quote(safe_remote_path(path), safe="")), raw=True).decode("utf-8", "replace")

    def write(self, path: str, text: str) -> None:
        self.call("POST", self._files("write?file=" + urllib.parse.quote(safe_remote_path(path), safe="")), data=text.encode())

    def move(self, old: str, new: str) -> None:
        self.call("PUT", self._files("rename"), {"root": "/", "files": [{"from": old.lstrip("/"), "to": new.lstrip("/")}]})

    def folder(self, path: str) -> None:
        self.call("POST", self._files("create-folder"), {"root": posixpath.dirname(safe_remote_path(path)), "name": posixpath.basename(path)})

    def upload(self, folder: str, name: str, body: bytes) -> None:
        url = self.call("GET", self._files("upload"))["attributes"]["url"]
        mark = uuid.uuid4().hex
        form = f'--{mark}\r\nContent-Disposition: form-data; name="files"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode() + body + f"\r\n--{mark}--\r\n".encode()
        request = urllib.request.Request(f"{url}{'&' if '?' in url else '?'}directory={urllib.parse.quote(folder, safe='')}", data=form, headers={"Content-Type": f"multipart/form-data; boundary={mark}", "User-Agent": AGENT}, method="POST")
        try:
            urllib.request.urlopen(request, timeout=600).read()         # the address is signed by the panel; the key stays here
        except OSError as e:
            raise Stop(f"The upload of {name} failed: {type(e).__name__}", "Try again; what was changed so far is undone.") from None
        if self.list(folder).get(name) != len(body):
            raise Stop(f"{name} did not arrive complete.", "Try again; what was changed so far is undone.")

    def unpack(self, folder: str, name: str) -> None:
        self.call("POST", self._files("decompress"), {"root": folder, "file": name})
        self.call("POST", self._files("delete"), {"root": folder, "files": [name]})

    def state(self) -> str:
        return self.call("GET", f"/servers/{self.id}/resources")["attributes"]["current_state"]

    def signal(self, what: str) -> None:
        self.call("POST", f"/servers/{self.id}/power", {"signal": what})

    def console(self, line: str) -> None:
        self.call("POST", f"/servers/{self.id}/command", {"command": line})

    def backup(self) -> str | None:
        """A backup of the whole server by the panel, when the plan of the host allows one more."""
        allowed = (self.info.get("feature_limits") or {}).get("backups") or 0
        have = self.call("GET", f"/servers/{self.id}/backups").get("data", []) if allowed else []
        if len(have) >= allowed:
            return None
        made = self.call("POST", f"/servers/{self.id}/backups", {"name": "before MCKit"})["attributes"]["uuid"]
        for _ in range(900):
            now = self.call("GET", f"/servers/{self.id}/backups/{made}")["attributes"]
            if now.get("completed_at"):
                return made if now.get("is_successful") else None
            time.sleep(WAIT)
        return None

    def close(self) -> None:
        pass


class Sftp:
    """Files only. Starting and stopping stays with the user."""
    power, info = False, {}

    def __init__(self, target: str, password: str):
        found = re.fullmatch(r"([^@\s]+)@([^:\s/]+)(?::(\d+))?(/\S*)?", target)
        if not found:
            raise Stop(f"--sftp {target!r} does not work.", "Write it like the host shows it: name@address:2022")
        self.root, self.name = (found[4] or "/").rstrip("/") or "/", found[2]
        try:
            self.client, self.sftp = open_sftp_session(host=found[2], port=int(found[3] or 22), username=found[1], password=password)
        except RuntimeError:
            raise Stop("SFTP needs the free Python package paramiko.", f"Install it into the kit's environment: {sys.executable} -m pip install paramiko") from None
        except Exception as e:                                          # noqa: BLE001  paramiko has many ways to say no
            raise Stop(f"SFTP login failed: {redact_secrets(f'{type(e).__name__}: {e}', (password,))}", "Check name, address, port and password (Pterodactyl uses port 2022).") from None

    def _at(self, path: str) -> str:
        return safe_remote_path(posixpath.join(self.root, path.lstrip("/")), base_root=self.root)

    def list(self, folder):
        return {f.filename: -1 if stat.S_ISDIR(f.st_mode) else f.st_size for f in self.sftp.listdir_attr(self._at(folder))}

    def read(self, path):
        with self.sftp.open(self._at(path), "r") as f:
            return f.read().decode("utf-8", "replace")

    def write(self, path, text):
        with self.sftp.open(self._at(path), "w") as f:
            f.write(text.encode())

    def move(self, old, new):
        self.sftp.rename(self._at(old), self._at(new))

    def folder(self, path):
        self.sftp.mkdir(self._at(path))

    def upload(self, folder, name, body):
        self.sftp.putfo(io.BytesIO(body), self._at(posixpath.join(folder, name)))

    def unpack(self, folder, name):
        with self.sftp.open(self._at(posixpath.join(folder, name)), "rb") as f:
            z = zipfile.ZipFile(io.BytesIO(f.read()))
        made = set()
        for item in z.namelist():
            parts = item.split("/")
            for i in range(1, len(parts)):
                sub = posixpath.join(folder, *parts[:i])
                if sub not in made:
                    made.add(sub)
                    try:
                        self.folder(sub)
                    except OSError:
                        pass                                            # it is there already
            self.upload(posixpath.join(folder, *parts[:-1]), parts[-1], z.read(item))
        self.sftp.remove(self._at(posixpath.join(folder, name)))

    def backup(self):
        return None

    def close(self):
        self.sftp.close(), self.client.close()


# ---------------------------------------------------------------- plan
def lines_of(text: str) -> dict[str, str]:
    return {k.strip(): v for k, _, v in (line.partition("=") for line in text.splitlines()) if _ and not k.startswith("#")}


def change_lines(text: str, new: dict[str, str]) -> str:
    """Only the lines that have to change; order, comments and everything else stay."""
    out, left = [], dict(new)
    for line in text.splitlines():
        key = line.partition("=")[0].strip()
        out.append(f"{key}={left.pop(key)}" if key in left and not line.startswith("#") else line)
    return "\n".join(out + [f"{k}={v}" for k, v in left.items()]) + "\n"


def inspect(project: Project, state: dict, server, pack_url: str | None, new_map: bool, keep_world: bool) -> dict:
    """What is there, and what would be done. Changes nothing."""
    top = server.list("/")
    if "server.properties" not in top:
        raise Stop(f"{server.name} has no server.properties at its top, so this does not look like a Minecraft server that already ran.", "Let the user start the server once, or give the right --server.")
    text = server.read("/server.properties")
    now = lines_of(text)
    world = now.get("level-name", "world") or "world"
    version = None
    if "version_history.json" in top:
        found = re.search(r"MC: (\d+\.\d+(?:\.\d+)?)", server.read("/version_history.json"))
        version = found[1] if found else None
    if version and version != MINECRAFT:
        raise Stop(f"{server.name} runs Minecraft {version}; this project is made for {MINECRAFT}.", "Tell the user in one sentence. Updating a server needs a backup and a look at its plugins first: mc:ops.")
    ns, sha, own = project.ns, state["facts"]["sha1"], f"{project.ns}_spawn"
    has_map = "map" in state["parts"] and not keep_world
    lines, steps = {}, []
    if has_map:
        there = own in top
        target, fresh = own, not there or new_map
        steps.append(f"upload the spawn world as a new folder {own}" + (f" (the present one is moved aside)" if there and new_map else "") if fresh else f"keep the world {own} that is there already, and renew its data pack")
        if world != own:
            lines.update({"level-name": own, "level-type": "minecraft\\:flat", "generator-settings": '{"layers"\\:[{"block"\\:"minecraft\\:air","height"\\:1}],"biome"\\:"minecraft\\:plains"}', "generate-structures": "false", "gamemode": "adventure"})
            steps.append(f"make it the main world. The old world {world!r} stays on the server, untouched, but is not loaded any more")
            steps.append("let players walk, click and fight but not break or place blocks (gamemode=adventure), so that nobody digs up the spawn")
    else:
        target, fresh = world, False
        steps.append(f"put the data pack into the present world {world!r}")
    ours = project.root / project.results / "plugins"
    jars = [f.relative_to(ours).as_posix() for f in files_in(ours)]    # jars, and the settings that belong to them
    if jars:
        steps.append("put into plugins/: " + ", ".join(sorted({j if "/" not in j else j.split("/")[0] + "/ (settings)" for j in jars})))
    if pack_url:
        lines.update({"resource-pack": pack_url.replace(":", "\\:", 1), "resource-pack-sha1": sha})
        steps.append("set the resource pack link")
    lines = {k: v for k, v in lines.items() if now.get(k) != v}
    plan = {"server": server.name, "version": version or "unknown", "running": server.state() if server.power else "unknown", "world": world, "target": target, "fresh": fresh, "lines": lines, "steps": steps, "sha1": sha, "jars": jars, "pack_url": pack_url}
    plan["code"] = digest(json.dumps({k: v for k, v in plan.items() if k != "running"}, sort_keys=True), text)[:6]
    return plan


def show(plan: dict, server) -> None:
    say(f"Server: {plan['server']}, Minecraft {plan['version']}, {plan['running']}, world {plan['world']}\n\nThis would happen:")
    todo = ["stop the server (players are offline for about two to five minutes)" if server.power else "nothing while the server runs: the user stops it in the panel of the host first",
            "back up: the panel's own backup when the host allows one, and every changed file moved into a folder mckit-before-... on the server", *plan["steps"]]
    todo += [f"in server.properties change only: {', '.join(plan['lines'])}"] if plan["lines"] else []
    todo += ["start the server, read its log, check that the data pack is loaded; undo everything by itself when it is not"] if server.power else ["then the user starts the server"]
    for i, step in enumerate(todo, 1):
        say(f"  {i}. {step}")
    if not plan["pack_url"]:
        say("\nWithout --pack-url the game shows the plain look: Minecraft loads the resource pack from a web address, not from the server's files.\nPut the resources zip on a web space or into a GitHub release of the user, then run this again with --pack-url LINK.")
    say(f"\nNothing was changed. Show the user this plan in plain words. After a clear yes: {command('deploy --yes ' + plan['code'])}")


# ---------------------------------------------------------------- doing it
def wait_state(server, wanted: str, seconds: int) -> bool:
    for _ in range(int(seconds / WAIT)):
        if server.state() == wanted:
            return True
        time.sleep(WAIT)
    return False


def log_of(server) -> str:
    try:
        return server.read("/logs/latest.log")
    except (FileNotFoundError, OSError, Stop):
        return ""


def halt(server) -> None:
    if server.power and server.state() != "offline":
        server.signal("stop")
        if not wait_state(server, "offline", 120):
            raise Stop("The server did not stop within two minutes, so nothing was changed.", "Ask the user to look at the console of the panel. Never use kill on a world that is being saved.")


def flat(path: str) -> str:
    """A name for a file that was moved out of its folder: two plugins may both have a config.yml."""
    return path.strip("/").replace("/", "--") if path.count("/") > 2 else posixpath.basename(path)


def act(project: Project, state: dict, server, plan: dict) -> int:
    record = {"when": time.strftime("%Y-%m-%d %H:%M"), "aside": f"mckit-before-{time.strftime('%Y%m%d-%H%M%S')}", "moved": [], "added": [], "server": plan["server"]}
    note = private() / f"{project.ns}.last.json"
    results, ns, own = project.root / project.results, project.ns, plan["target"]
    say("Stopping the server ...") if server.power else None
    halt(server)
    say("Backup ...")
    record["backup"] = server.backup()
    taken, first = server.list("/"), record["aside"]
    for i in range(2, 99):                                              # two in the same second
        if record["aside"] in taken:
            record["aside"] = f"{first}-{i}"
    aside = "/" + record["aside"]
    server.folder(aside)
    server.write(f"{aside}/server.properties", server.read("/server.properties"))
    write_json(note, record)

    def put_aside(path: str) -> None:
        folder, name = posixpath.split(path)
        if name in server.list(folder):
            kept = f"{aside}/{flat(path)}"
            server.move(path, kept)
            record["moved"].append([path, kept])
            write_json(note, record)
    try:
        say("Uploading ...")
        if plan["fresh"]:
            put_aside(f"/{own}")
            body = io.BytesIO()
            with zipfile.ZipFile(body, "w", zipfile.ZIP_DEFLATED) as z:
                for f in files_in(results / "map" / f"{ns}_spawn"):
                    z.write(f, f"{own}/{f.relative_to(results / 'map' / f'{ns}_spawn').as_posix()}")
            record["added"].append(f"/{own}")
            server.upload("/", f"{own}.zip", body.getvalue())
            server.unpack("/", f"{own}.zip")
        else:
            folder = f"/{own}/datapacks"
            if "datapacks" not in server.list(f"/{own}"):
                server.folder(folder)
            put_aside(f"{folder}/{ns}-data.zip")
            record["added"].append(f"{folder}/{ns}-data.zip")
            server.upload(folder, f"{ns}-data.zip", (results / f"{ns}-data.zip").read_bytes())
        made: list[str] = []
        for name in plan["jars"]:
            inside, file = posixpath.split(f"/plugins/{name}")
            for i in range(3, inside.count("/") + 2):                   # /plugins/Name, /plugins/Name/more
                sub = "/".join(inside.split("/")[:i])
                if posixpath.basename(sub) not in server.list(posixpath.dirname(sub)):
                    server.folder(sub)
                    if not any(sub.startswith(m + "/") for m in made):  # a new folder is taken out again as a whole
                        made.append(sub)
                        record["added"].append(sub)
            if not any(inside == m or inside.startswith(m + "/") for m in made):
                put_aside(f"/plugins/{name}")
                record["added"].append(f"/plugins/{name}")
            server.upload(inside, file, (results / "plugins" / name).read_bytes())
        write_json(note, record)
        if plan["lines"]:
            server.write("/server.properties", change_lines(server.read("/server.properties"), plan["lines"]))
        if not server.power:
            say(f"\nUploaded. Now the user starts the server in the panel of the host" + ("; the first start places the arrival point and the figures by itself" if plan["fresh"] else "") + f".\nWhen something is wrong: stop it, then {command('deploy --rollback')}")
            return 0
        say("Starting ...")
        server.signal("start")
        ok = wait_state(server, "running", 300)
        for _ in range(int(120 / WAIT)):
            if "Done (" in log_of(server):
                break
            time.sleep(WAIT)
        else:
            ok = False
        if ok and plan["fresh"]:
            server.console(f"function {ns}:map/setup")
        if ok:
            server.console("datapack list enabled")
            ok = False
            for _ in range(int(20 / WAIT)):
                if f"{ns}-data.zip" in log_of(server):
                    ok = True
                    break
                time.sleep(WAIT)
        bad = [t for t in mckit_try.troubles(log_of(server).splitlines()) if ns in t]
        if not ok or bad:
            raise Stop("The server did not accept the project: " + (" | ".join(bad[:3]) or "it did not start, or the data pack is not in its list"), "")
    except (Stop, OSError, KeyError) as e:
        say(f"\nThat did not work: {getattr(e, 'problem', None) or type(e).__name__}\nPutting everything back ...")
        roll_back(project, server)
        raise Stop("The server is as it was before.", f"Find the cause with {command('try --smoke')}, then plan again: {command('deploy')}") from None
    say(f"\nDone: {plan['server']} runs with {project.name}. The old files are in {record['aside']} on the server" + (", and the panel has a full backup" if record["backup"] else "") + f".\nTell the user to join and look. Back to how it was: {command('deploy --rollback')}")
    return 0


def roll_back(project: Project, server) -> int:
    note = private() / f"{project.ns}.last.json"
    if not note.is_file():
        raise Stop("There is nothing to put back: this project was not deployed from this computer.", f"First: {command('deploy')}")
    record = json.loads(note.read_text(encoding="utf-8"))
    aside = "/" + record["aside"]
    halt(server)
    bin_ = f"{aside}/taken-out"
    server.folder(bin_)
    for path in record["added"]:                                        # nothing is deleted: a world somebody played in could be wanted later
        folder, name = posixpath.split(path)
        if name in server.list(folder):
            server.move(path, f"{bin_}/{flat(path)}")
    for old, kept in reversed(record["moved"]):
        server.move(kept, old)
    server.write("/server.properties", server.read(f"{aside}/server.properties"))
    if server.power:
        server.signal("start")
    note.rename(note.with_suffix(".undone.json"))
    say(f"Put back. What was taken out is in {bin_} on the server.")
    return 0


def check_link(url: str, sha1: str) -> None:
    import hashlib
    if not url.startswith("https://") and not url.startswith("http://127.0.0.1"):
        raise Stop("The resource pack link has to begin with https://.", "Use the direct download link.")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=120) as r:
            body = r.read(260 * 2**20)
    except OSError as e:
        raise Stop(f"The link does not work: {e}", "Open it in a browser: the zip has to download at once, without a page in between.") from None
    if hashlib.sha1(body).hexdigest() != sha1:
        raise Stop("The file behind the link is not the resource pack of this build.", "Upload the present resources zip again; after every build it is a new file.")


def deploy(project: Project, a) -> int:
    if a.key:
        return ask_key(project)
    settings_file = private() / f"{project.ns}.json"
    settings = json.loads(settings_file.read_text(encoding="utf-8")) if settings_file.is_file() else {}
    for name in ("panel", "server", "sftp", "pack_url"):
        if getattr(a, name):
            settings[name] = getattr(a, name)
    if a.sftp:
        settings.pop("panel", None)
    if a.panel:
        settings.pop("sftp", None)
    if not settings.get("panel") and not settings.get("sftp"):
        raise Stop("It is not known yet where the server is.", f"Ask for the web address where the user manages the server, then: {command('deploy --panel https://panel.example.com')}. Without such a panel: {command('deploy --sftp name@address:22')}")
    key = read_key(project)
    if not key:
        raise Stop("The key of the server is missing.", f"Run {command('deploy --key')} and pass its three lines on to the user.")
    server = Panel(settings["panel"], key, settings.get("server", "")) if settings.get("panel") else Sftp(settings["sftp"], key)
    try:
        if isinstance(server, Panel):
            settings["server"] = server.id
        write_json(settings_file, settings)
        if a.rollback:
            return roll_back(project, server)
        state = mckit_build.build(project, quiet=True)
        if settings.get("pack_url"):
            check_link(settings["pack_url"], state["facts"]["sha1"])
        plan = inspect(project, state, server, settings.get("pack_url"), a.new_map, a.keep_world)
        if not a.yes:
            show(plan, server)
            return 0
        if a.yes != plan["code"]:
            raise Stop("That code does not belong to the present plan: the project or the server changed since.", f"Look at the plan again: {command('deploy')}")
        if not server.power and not a.stopped:
            raise Stop("Over SFTP the server cannot be stopped from here.", "Ask the user to stop it in the panel of the host, wait until it says offline, then add --stopped.")
        return act(project, state, server, plan)
    finally:
        server.close()
