#!/usr/bin/env python3
"""A complete Paper 1.21.11 server from a few words: ready-made plugins chosen, downloaded, checked and configured.

    server_setup.py plan "sinh ton cho 20 nguoi, co PE"        what, why, size, cost; changes nothing
    server_setup.py make FOLDER "survival for 20" --name "My Server"
    server_setup.py start FOLDER --accept-eula                 first start: guide, floating text, proof, then it stops
    server_setup.py add NAME --folder FOLDER                   one more plugin with what it needs
    server_setup.py check FOLDER_OR_LOG                        what is wrong and what to do, in plain words
    server_setup.py join-help --folder FOLDER --address HOST   why can nobody join

Standard library only. Plugins, versions, addresses and checksums are in data/server-setup.json; every download is compared
with its checksum. Settings are written over the plugin's own default file where the jar contains one; a setting that this
version does not have stops the work instead of being invented.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import ipaddress
import json
import math
import os
import platform
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tarfile
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from plain_java import plain_java

TABLE = Path(__file__).resolve().parent.parent / "data" / "server-setup.json"
AGENT = {"User-Agent": "server-setup-tool/1.0"}
MARK = "server-setup.json"                                              # in the server folder: what this tool made there
PROTOCOL = 774                                                          # Minecraft 1.21.11
GROUPS = ("default", "vip", "mod", "admin")


class Stop(Exception):
    """Ends the work with sentences for people: what happened, what to do."""

    def __init__(self, what: str, todo: str = ""):
        super().__init__(what)
        self.what, self.todo = what, todo


def say(text: str = "") -> None:
    print(text, flush=True)


def table() -> dict:
    return json.loads(TABLE.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- the wish
def plain(text: str) -> str:
    """Lower case without accents, so that Vietnamese works with and without them."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c))


KIND_WORDS = (("skyblock", r"sky ?block|dao bay"), ("boxpvp", r"box ?pvp"), ("lobby", r"lobby|mini ?games?|bed ?wars?|\bsanh\b|\bhub\b"),
              ("rpg", r"\brpg\b|nhap vai|\bmmo|dungeon"), ("creative", r"creative|sang tao|xay dung|building server|\bplots?\b"),
              ("smp", r"\bsmp\b|friends?\b|ban be|may dua ban|nhom ban"), ("survival", r"surviv|sinh ton|economy"))


def read_wish(words: str) -> dict:
    """What the words say. Only what was really found is in the answer."""
    text, out = plain(words), {}
    for kind, pattern in KIND_WORDS:
        if re.search(pattern, text):
            out["kind"] = kind
            break
    count = re.search(r"(\d{1,4})\s*(?:-\s*(\d{1,4})\s*)?(?:nguoi|players?|people|slots?|members?|friends?|dua\b|ban\b)", text)
    if count:
        out["players"] = int(count[2] or count[1])
    memory = re.search(r"(\d{1,3})\s*(?:gb|g)\b", text)
    if memory:
        out["memory"] = int(memory[1])
    if re.search(r"bedrock|\bpe\b|mcpe|phones?\b|mobile|dien thoai|xbox", text):
        out["bedrock"] = True
    if re.search(r"offline|crack|tlauncher|khong ban quyen|chua mua game", text):
        out["offline"] = True
    accents = plain(words) != unicodedata.normalize("NFC", words.lower())
    if accents or re.search(r"sinh ton|\bnguoi\b|\bminh\b|may dua|dien thoai|\bcho e\b", text):
        out["language"] = "vi"
    return out


def key_of(name: str) -> str:
    return re.sub(r"[^a-z0-9+]", "", name.lower())


def find_plugin(data: dict, name: str) -> str:
    """The table id for what somebody typed: id, name or plugin name."""
    for ident, p in data["plugins"].items():
        if key_of(name) in {key_of(x) for x in (ident, p["name"], p["plugin"])}:
            return ident
    for p in data["paid"]:
        if key_of(name).rstrip("+") in (key_of(p["name"]).rstrip("+"), key_of(p["name"].replace("+", "plus"))):
            raise Stop(f"{p['name']} is a paid plugin ({p['price']}, {p['page']}). Copies for nothing are stolen and often carry a virus.", f"Free way: {p['instead']}. Or buy it there and put the file into plugins/ yourself.")
    raise Stop(f"{name!r} is not in the checked table.", "Known: " + ", ".join(sorted(data["plugins"])) + ". Anything else: take it from modrinth.com, hangar.papermc.io or the author's GitHub, only a version for " + data["minecraft"] + ", then run check.")


def with_needs(data: dict, ids: list[str]) -> list[str]:
    """The list with everything it depends on, each once, needed ones first."""
    out: list[str] = []

    def take(ident: str, above: tuple = ()) -> None:
        if ident in out or ident in above:
            return
        for need in data["plugins"][ident].get("needs", []):
            take(need, (*above, ident))
        out.append(ident)
    for ident in ids:
        take(ident)
    return out


def make_plan(data: dict, a) -> dict:
    """Everything that is decided before a file is written."""
    wish = read_wish(" ".join(a.words))
    kind = a.kind or wish.get("kind") or "survival"
    if kind not in data["kinds"]:
        raise Stop(f"There is no server kind {kind!r}.", "Use one of: " + ", ".join(data["kinds"]))
    k, notes = data["kinds"][kind], []
    players = a.players or wish.get("players") or (8 if kind == "smp" else 20)
    host = a.memory or wish.get("memory")
    want = math.ceil((k["heap_mb"] + k["mb_per_player"] * players) / 512) * 512
    heap = a.heap or (min(want, max(1024, host * 1024 - 1536)) if host else want)      # Java needs memory outside the heap, the system some more
    language = a.language or wish.get("language") or "en"
    vi = language == "vi"
    bedrock, offline = a.bedrock or wish.get("bedrock", False), a.offline or wish.get("offline", False)
    ids = with_needs(data, [*k["plugins"], *(["geyser", "floodgate"] if bedrock else []), *(["authme"] if offline else []), *(find_plugin(data, n) for n in a.add)])
    if host and heap < want:
        notes.append(f"{host} GB hơi ít cho {players} người: kiểu server này nên có khoảng {want / 1024:.1f} GB riêng cho Java. Vẫn chạy được, nhưng đông người sẽ lag." if vi else
                     f"{host} GB is tight for {players} players: this kind wants about {want / 1024:.1f} GB for Java alone. It starts, but expect lag before the server is full.")
    if offline:
        notes.append("OFFLINE MODE (không cần tài khoản): Minecraft không còn kiểm tra ai là ai. Ai cũng có thể vào bằng tên người khác, kể cả tên của bạn. Vì vậy mỗi tên phải có mật khẩu (đã kèm AuthMe) và không ai nên có quyền op. Luật của Minecraft yêu cầu tài khoản đã mua. Chỉ dùng khi người chơi thật sự không có." if vi else
                     "OFFLINE MODE: Minecraft no longer checks who somebody is. Anybody can join under any name, also under yours. So every name needs a password (AuthMe is included) and nobody should have operator rights. Minecraft's rules expect bought accounts. Use it only when your players really have none.")
    if bedrock:
        notes.append("Người chơi điện thoại (Bedrock): phải mở cổng 19132 cho cả TCP và UDP, ngoài cổng 25565 cho máy tính. Vật phẩm có mô hình 3D riêng chưa hiện trên Bedrock nếu không làm thêm." if vi else
                     "Bedrock players: port 19132 must be open for TCP and UDP, beside 25565 for Java. Own item models need extra work before Bedrock shows them.")
    notes.append(f"Cần Java {data['java']}: vài plugin hiện nay không chạy được trên Java 21." if vi else
                 f"Java {data['java']} is needed: several current plugins are built for it and do not load on Java 21.")
    notes.append(f"Paper {data['minecraft']} không còn được cập nhật từ 15/6/2026. Vẫn dùng tốt; sau này nên chuyển lên bản mới, thử trên bản sao của thế giới trước." if vi else
                 f"Paper {data['minecraft']} has had no more updates since 15 June 2026. It works; plan the move to a newer version later, on a copy of the world.")
    return {"kind": kind, "name": a.name or ("Server của mình" if language == "vi" else "My Server"), "players": players, "host_gb": host, "heap_mb": heap, "bedrock": bedrock, "offline": offline,
            "language": language, "owner": a.owner or "", "plugins": ids, "notes": notes, "open": [o[language] for o in k["open"]]}


def show_plan(data: dict, plan: dict) -> str:
    vi, lang = plan["language"] == "vi", plan["language"]
    head = ("Plugin", "Để làm gì", "Dung lượng", "Giá") if vi else ("Plugin", "What for", "Size", "Cost")
    free = "miễn phí" if vi else "free"
    rows = [head, None, ("Paper " + data["minecraft"], "chính server Minecraft" if vi else "the Minecraft server itself", f"{data['paper']['size'] / 1e6:.1f} MB", free)]
    rows += [(p["name"], p["why"][lang], f"{max(p['size'] / 1e6, 0.1):.1f} MB", free) for p in (data["plugins"][i] for i in plan["plugins"])]
    wide = [max(len(r[i]) for r in rows if r) for i in range(4)]
    rows[1] = tuple("-" * w for w in wide)
    total = sum(data["plugins"][i]["size"] for i in plan["plugins"]) + data["paper"]["size"]
    gb = plan["heap_mb"] / 1024
    lines = [f"{plan['name']}: {data['kinds'][plan['kind']]['title'][lang]}, {plan['players']} {'người' if vi else 'players'}", ""]
    lines += ["  ".join(c.ljust(w) for c, w in zip(r, wide)).rstrip() for r in rows]
    if vi:
        lines += ["", f"Tải về khoảng {total / 1e6:.0f} MB. Tiền plugin: 0 đồng. Java dùng {gb:.1f} GB RAM, nên máy hoặc gói thuê cần khoảng {math.ceil(gb + 1.5)} GB."]
    else:
        lines += ["", f"Download about {total / 1e6:.0f} MB. The plugins cost nothing. Java gets {gb:.1f} GB of memory, so the computer or hosting plan needs about {math.ceil(gb + 1.5)} GB."]
    lines += ["", "Cần biết:" if vi else "Good to know:"] + [f"- {n}" for n in plan["notes"]] + [f"- {'Còn phải làm' if vi else 'Still to do'}: {n}" for n in plan["open"]]
    return "\n".join(lines)


# ---------------------------------------------------------------- official sources
def ask(url: str):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=40) as r:
            return json.load(r)
    except (OSError, ValueError) as e:
        raise Stop(f"{urllib.parse.urlsplit(url).netloc} did not answer: {e}", "Check the internet connection and run the same command again.") from None


def newest(p: dict, minecraft: str) -> dict:
    """The newest release for this Minecraft version, asked at the official service."""
    where, _, name = p["source"].partition(":")
    if where == "modrinth":
        query = urllib.parse.urlencode({"game_versions": json.dumps([minecraft]), "loaders": '["paper","spigot","bukkit"]'})
        found = ask(f"https://api.modrinth.com/v2/project/{name}/version?{query}")
        found = [v for v in found if v["version_number"] == p["pin"]] if p.get("pin") else [v for v in found if v["version_type"] == "release"] or found
        if not found:
            raise Stop(f"{p['name']} has no version{' ' + p['pin'] if p.get('pin') else ''} for {minecraft} on Modrinth.")
        f = next((f for f in found[0]["files"] if f["primary"]), found[0]["files"][0])
        return {"version": found[0]["version_number"], "file": f["filename"].replace(" ", "-"), "size": f["size"], "url": f["url"], "hash": "sha512:" + f["hashes"]["sha512"]}
    if where == "github":
        release = ask(f"https://api.github.com/repos/{name}/releases/latest")
        f = next((x for x in release["assets"] if re.search(p["pick"], x["name"])), None)
        if not f or not f.get("digest"):
            raise Stop(f"The newest GitHub release of {p['name']} has no fitting file with a checksum.")
        return {"version": release["tag_name"].removeprefix("v"), "file": f["name"], "size": f["size"], "url": f["browser_download_url"], "hash": f["digest"]}
    if where == "geyser":
        b = ask(f"https://download.geysermc.org/v2/projects/{name}/versions/latest/builds/latest")
        f, url = b["downloads"]["spigot"], f"https://download.geysermc.org/v2/projects/{name}/versions/{b['version']}/builds/{b['build']}/downloads/spigot"
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
            size = int(r.headers.get("Content-Length") or 0)
        return {"version": f"{b['version']}-b{b['build']}", "file": f["name"], "size": size, "url": url, "hash": "sha256:" + f["sha256"]}
    if where == "mckit":                                                # the kit's own download, which lies in the repository
        body = (TABLE.parents[1] / "site" / "downloads" / name).read_bytes()
        return {"version": p["version"], "file": name, "size": len(body), "url": p["url"], "hash": "sha256:" + hashlib.sha256(body).hexdigest()}
    raise Stop(f"Unknown source {p['source']}")


def refresh() -> int:
    """For maintainers: newest versions into the table. Repeat the real server test afterwards."""
    data = table()
    build = ask(f"https://fill.papermc.io/v3/projects/paper/versions/{data['minecraft']}/builds/latest")
    f = build["downloads"]["server:default"]
    data["paper"] = {"build": build["id"], "file": f["name"], "size": f["size"], "url": f["url"], "hash": "sha256:" + f["checksums"]["sha256"]}
    for ident, p in data["plugins"].items():
        old = p.get("version")
        p.update(newest(p, data["minecraft"]))
        if old != p["version"]:
            say(f"{ident}: {old or 'new'} -> {p['version']}")
    data["checked"] = time.strftime("%Y-%m-%d", time.gmtime())
    TABLE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


def fetch(item: dict, target: Path, store: Path | None = None) -> None:
    """Download with checksum; a damaged or foreign file is never kept. `store` is a folder with files that were fetched earlier."""
    kind, _, want = item["hash"].partition(":")
    for ready in (target, store / item["file"] if store else target):
        if ready.is_file() and hashlib.new(kind, ready.read_bytes()).hexdigest() == want:
            if ready != target:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ready, target)
            return
    if not item["url"].startswith("https://"):
        raise Stop(f"Refused an address without https: {item['url']}")
    target.parent.mkdir(parents=True, exist_ok=True)
    part, seen = target.with_name(target.name + ".part"), hashlib.new(kind)
    try:
        with urllib.request.urlopen(urllib.request.Request(item["url"], headers=AGENT), timeout=60) as r, part.open("wb") as f:
            while block := r.read(1 << 20):
                seen.update(block)
                f.write(block)
    except OSError as e:
        part.unlink(missing_ok=True)
        raise Stop(f"{item['file']} could not be downloaded: {e}", "Check the internet connection and run the same command again; finished files are kept.") from None
    if seen.hexdigest() != want:
        part.unlink(missing_ok=True)
        raise Stop(f"{item['file']} does not match its checksum, so it was deleted.", "Run the same command again. If it happens twice, do not use the file.")
    part.replace(target)


def get_java(folder: Path, version: int) -> None:
    """Java from Adoptium into FOLDER/java, without administrator rights."""
    system = {"Linux": "linux", "Darwin": "mac", "Windows": "windows"}.get(platform.system())
    machine = {"x86_64": "x64", "amd64": "x64", "arm64": "aarch64", "aarch64": "aarch64"}.get(platform.machine().lower())
    found = ask(f"https://api.adoptium.net/v3/assets/latest/{version}/hotspot?architecture={machine}&image_type=jre&os={system}&vendor=eclipse") if system and machine else None
    if not found:
        raise Stop(f"There is no ready Java {version} for {platform.system()} on {platform.machine()}.", f"Install Java {version} for this computer yourself.")
    package = found[0]["binary"]["package"]
    archive, fresh = folder / Path(package["name"]).name, folder / "java-new"
    fetch({"file": archive.name, "url": package["link"], "hash": "sha256:" + package["checksum"]}, archive)
    shutil.rmtree(fresh, ignore_errors=True)
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as z:
            z.extractall(fresh)
    else:
        with tarfile.open(archive) as t:
            t.extractall(fresh, **({"filter": "tar"} if hasattr(tarfile, "tar_filter") else {}))
    archive.unlink()
    top = next(p for p in fresh.iterdir() if p.is_dir())
    top = top / "Contents" / "Home" if (top / "Contents" / "Home").is_dir() else top   # macOS packs it deeper
    shutil.rmtree(folder / "java", ignore_errors=True)
    shutil.move(str(top), str(folder / "java"))
    shutil.rmtree(fresh, ignore_errors=True)


# ---------------------------------------------------------------- YAML without a library
KEY = re.compile(r"""^(\s*)("[^"]*"|'[^']*'|[^\s#'"\[\]{}&*!|>%@`,?:-][^#]*?|-[^\s#][^#]*?)\s*:(?:\s+(.*))?$""")


def quote(value) -> str:
    if value is None:
        return "''"
    if isinstance(value, bool):
        return str(value).lower()
    return str(value) if isinstance(value, (int, float)) else json.dumps(value, ensure_ascii=False)     # a JSON string is a valid YAML string


def to_yaml(value, indent: int = 0) -> list[str]:
    pad, out = " " * indent, []
    if isinstance(value, dict):
        for k, v in value.items():
            name = k if re.fullmatch(r"[A-Za-z_][\w.-]*", str(k)) else quote(str(k))
            if isinstance(v, (dict, list)) and v:
                out += [f"{pad}{name}:", *to_yaml(v, indent + 2)]
            else:
                out.append(f"{pad}{name}: {'{}' if v == {} else '[]' if v == [] else quote(v)}")
        return out
    for v in value:
        if isinstance(v, dict):
            inner = to_yaml(v, indent + 2)
            out += [f"{pad}- {inner[0].lstrip()}", *inner[1:]]
        else:
            out.append(f"{pad}- {quote(v)}")
    return out


def blank(line: str) -> bool:
    return not line.strip() or line.lstrip().startswith("#")


def depth_of(line: str) -> int:
    return len(line) - len(line.lstrip())


def set_yaml(text: str, path: str, value) -> str:
    """Change one setting in place and keep all comments. / separates the levels. A default that is only a comment counts as existing."""
    lines, names = text.replace("\r\n", "\n").split("\n"), path.split("/")
    start, end, at, deep = 0, len(lines), -1, -1
    for number, name in enumerate(names):
        found, level = None, None
        for i in range(start, end):                                     # first a real line on the first level below the parent
            m = None if blank(lines[i]) else KEY.match(lines[i])
            if m and level is None:
                level = len(m[1])
            if m and len(m[1]) == level and unquote(m[2]) == name:
                found = i
                break
        if found is None and number == len(names) - 1:
            found = next((i for i in range(start, end) if re.match(rf"\s*#\s?{re.escape(name)}:(\s|$)", lines[i])), None)
        if found is None:
            raise Stop(f"This version of the plugin has no setting {path!r}.", "It changed its settings. Look up the new name in its documentation and correct settings() in server_setup.py.")
        at, deep = found, level if level is not None else 0
        stop = at + 1
        for i in range(at + 1, end):                                    # its block ends at the next key on its level
            if not blank(lines[i]):
                if depth_of(lines[i]) < deep or depth_of(lines[i]) == deep and not lines[i].lstrip().startswith("- ") or lines[at].lstrip().startswith("#"):
                    break
                stop = i + 1
        start, end = at + 1, stop
    lines[at:end] = to_yaml({names[-1]: value}, deep)
    return "\n".join(lines)


def without_comment(value: str) -> str:
    if value[:1] in ("'", '"'):
        closed = re.match(r"""("(?:[^"\\]|\\.)*"|'(?:[^']|'')*'(?!'))""", value)
        return closed[1] if closed else value
    return re.split(r"\s#", " " + value, maxsplit=1)[0].strip()


def unquote(value: str) -> str:
    if len(value) > 1 and value[0] == value[-1] == '"':
        try:
            return json.loads(value)
        except ValueError:
            return value[1:-1]
    if len(value) > 1 and value[0] == value[-1] == "'":
        return value[1:-1].replace("''", "'")
    return value


def unfold(text: str) -> list[str]:
    """Plugins break long texts over several lines when they save their settings; here every text is on one line again."""
    out: list[str] = []
    for line in text.replace("\r\n", "\n").split("\n"):
        m = KEY.match(re.sub(r"^(\s*)- ", r"\1  ", out[-1])) if out and not blank(out[-1]) else None
        value = (m[3] or "").strip() if m else ""
        is_open = value[:1] in ("'", '"') and without_comment(value) == value and not re.match(r"""^("(?:[^"\\]|\\.)*"|'(?:[^']|'')*')$""", value)
        goes_on = value and value[0] not in "'\"|>[{" and line.strip() and depth_of(line) > depth_of(out[-1]) and not KEY.match(line) and not line.lstrip().startswith(("- ", "#"))
        if is_open or goes_on:
            out[-1] = out[-1].rstrip().removesuffix("\\") + (" " if not out[-1].rstrip().endswith("\\") else "") + line.strip().removeprefix("\\")
        else:
            out.append(line)
    return out


def read_yaml(text: str) -> dict:
    """Settings as {'a/b': 'text' or ['list', ...]}. Enough for plugin settings, not a full YAML reader."""
    out: dict = {}
    stack: list[tuple[int, str]] = []
    skip = None
    for line in unfold(text):
        here = depth_of(line)
        if skip is not None and (not line.strip() or here > skip):
            continue
        skip = None
        if blank(line):
            continue
        if line.lstrip().startswith("- "):
            while stack and stack[-1][0] > here:
                stack.pop()
            parent = "/".join(n for _, n in stack)
            item = without_comment(line.strip()[2:].strip())
            m = KEY.match(item)
            if not isinstance(out.get(parent), list):
                out[parent] = []
            out[parent].append(unquote(m[2]) if m and not m[3] else unquote(item))
            continue
        m = KEY.match(line)
        if not m:
            continue
        while stack and stack[-1][0] >= here:
            stack.pop()
        stack.append((here, unquote(m[2])))
        value = without_comment(m[3] or "")
        out["/".join(n for _, n in stack)] = [unquote(x.strip()) for x in value[1:-1].split(",") if x.strip()] if value[:1] == "[" and value[-1:] == "]" else unquote(value)
        if value[:1] in ("|", ">"):
            skip = here
    return out


def yaml_problems(text: str) -> list[tuple[int, str]]:
    """(line, plain words) for the mistakes people make by hand. Silent when it is not sure."""
    out: list[tuple[int, str]] = []
    levels: list[tuple[int, dict]] = []                                 # open levels: (indent, {name: line})
    skip = open_quote = finished = None                                 # finished: indent of a "key: text"; nothing may be nested under it
    for number, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        here = depth_of(line)
        if open_quote:                                                  # text in quotes may go on over several lines
            if re.search(rf"{open_quote[1]}\s*(#.*)?$", line):
                open_quote = None
            elif re.match(r"^\s*[\w-]+:(\s|$)", line) or number - open_quote[0] > 12:
                break
            continue
        if skip is not None and (not line.strip() or here > skip):
            continue
        skip = None
        if blank(line) or line.startswith(("---", "...")):
            continue
        if "\t" in line[:here]:
            return [*out, (number, "a tab at the start of the line; only spaces are allowed there")]
        body, level = line.strip(), here
        while body.startswith("- "):
            rest = body[2:].lstrip()
            level += len(body) - len(rest)
            body = rest
        dash, m = level > here, KEY.match(body)
        value = ""
        if m:
            value = (m[3] or "").strip()
            if finished is not None and level > finished and not dash:
                return [*out, (number, f"{m[2]} stands under a line that already has a value; check the spaces at the start of both lines")]
            if dash:
                levels = [x for x in levels if x[0] < level]
            while levels and levels[-1][0] > level:
                levels.pop()
                if not levels or levels[-1][0] < level:
                    return [*out, (number, f"{m[2]} does not line up with the lines above; check the spaces at the start")]
            if not levels or levels[-1][0] < level:
                levels.append((level, {}))
            seen, name = levels[-1][1], unquote(m[2])
            if name in seen:
                out.append((number, f"{name} is already in line {seen[name]}; only one of them counts"))
            seen[name] = number
        elif dash:
            value = body
        else:
            glued = re.match(r"^([A-Za-z_][\w-]*):[^\s:/\\]", body)
            if glued and levels and levels[-1][0] == here:
                return [*out, (number, f"a space is missing after {glued[1]}:")]
            continue
        finished = None
        if not value or value.startswith("#"):
            continue
        if value[0] in "|>":
            skip = here
        elif value[0] in "'\"":
            if not re.match(r"""^("(?:[^"\\]|\\.)*"|'(?:[^']|'')*')\s*(#.*)?$""", value):
                rest = value[1:].replace("''", "") if value[0] == "'" else re.sub(r"\\.", "", value[1:])
                if value[0] in rest:
                    return [*out, (number, f"there is text after the closing quote {value[0]}; put the whole text into one pair of quotes")]
                open_quote = (number, value[0])
        elif value[0] in "%@`":
            return [*out, (number, f"the text starts with {value[0]}; put it into quotes")]
        elif re.match(r"&[0-9a-fk-orA-FK-OR#]", value):
            out.append((number, "the text starts with a colour code; put it into quotes, otherwise it is lost"))
        elif value[0] not in "[{*&!":
            if m and re.search(r":([ \t]|$)", without_comment(value)):
                return [*out, (number, "a second colon in the text; put the text into quotes")]
            finished = level if m else None
    if open_quote:
        out.append((open_quote[0], f"the quote {open_quote[1]} is opened but never closed"))
    return out


# ---------------------------------------------------------------- texts players read
TEXTS = {
    "en": {
        "prefix": {"default": "&7[Member] &f", "vip": "&6[VIP] &f", "mod": "&b[Mod] &f", "admin": "&c[Admin] &f"},
        "welcome": "&eWelcome {DISPLAYNAME}&e! Type &f/menu &eto see everything.", "welcome_plain": "&eWelcome {DISPLAYNAME}&e! Say hello.",
        "motd": ["&6Welcome to {name}, &f{PLAYER}&6!", "&7Type &e/menu &7for everything, &e/rules &7for the rules."],
        "motd_plain": ["&6Welcome to {name}, &f{PLAYER}&6!", "&7Set your home with &e/sethome&7, visit friends with &e/tpa NAME&7."],
        "rules": ["&6Rules of {name}", "&71. &fBe friendly. No insults, no spam.", "&72. &fNo cheats, no hacked clients.", "&73. &fDo not steal or destroy what others built.", "&74. &fThe team decides in a dispute. Ask with &e/helpop&f.", "&8Not an official Minecraft service. Not approved by or associated with Mojang or Microsoft."],
        "online": "Online", "hologram": ["&6&l{name}", "&fType &e/menu &for click the guide"], "hologram_plain": ["&6&l{name}", "&fHave fun!"], "guide": "<gold>Guide</gold>", "menu": "&8{name}",
        "sections": {"Blocks": "Blocks", "Decoration": "Decoration", "Dyes": "Dyes", "Farming": "Farming", "Food": "Food", "Miscellaneous": "Other things", "Mobs": "Mob drops", "Ores": "Ores", "Redstone": "Redstone", "Workstations": "Workstations"},
        "buttons": {"spawn": ("&aSpawn", "Back to the start"), "home": ("&aHome", "To your home. Set it with /sethome"), "shop": ("&6Shop", "Buy and sell"), "kit": ("&eDaily gift", "Bread and torches, once a day"), "claim": ("&eProtect your land", "How to keep what you build"), "tpa": ("&bVisit a friend", "Type /tpa NAME"), "rules": ("&fRules", "Please read them once"),
                    "island": ("&aIsland", "Go to your island or start one"), "level": ("&eIsland level", "How far is your island?"), "bedwars": ("&cBedWars", "Join a round"), "skills": ("&dSkills", "Your levels"), "quests": ("&eQuests", "What you can do")},
        "claimhelp": ["&6Protect your land", "&f1. Take the golden shovel into your hand.", "&f2. Type &e/claim 5&f: five blocks to every side are yours. Or right-click two opposite corners.", "&f3. &e/trust NAME &flets a friend build there."],
    },
    "vi": {
        "prefix": {"default": "&7[Thành viên] &f", "vip": "&6[VIP] &f", "mod": "&b[Mod] &f", "admin": "&c[Quản trị] &f"},
        "welcome": "&eChào mừng &f{DISPLAYNAME} &emới vào server! Gõ &f/menu &eđể xem mọi thứ nhé.", "welcome_plain": "&eChào mừng &f{DISPLAYNAME} &emới vào server!",
        "motd": ["&6Chào &f{PLAYER}&6, chúc bạn chơi vui ở {name}!", "&7Gõ &e/menu &7để mở bảng chọn, &e/rules &7để xem luật."],
        "motd_plain": ["&6Chào &f{PLAYER}&6, chúc bạn chơi vui ở {name}!", "&7Đặt nhà bằng &e/sethome&7, sang chỗ bạn bè bằng &e/tpa TÊN&7."],
        "rules": ["&6Luật của {name}", "&71. &fNói chuyện tử tế, không chửi bới, không spam.", "&72. &fKhông hack, không dùng client gian lận.", "&73. &fKhông trộm đồ, không phá công trình của người khác.", "&74. &fCó tranh chấp thì để ban quản trị xử lý. Cần giúp thì gõ &e/helpop&f.", "&8Đây không phải dịch vụ chính thức của Minecraft, không được Mojang hay Microsoft phê duyệt hoặc liên kết."],
        "online": "Đang chơi", "hologram": ["&6&l{name}", "&fGõ &e/menu &fhoặc bấm vào người hướng dẫn"], "hologram_plain": ["&6&l{name}", "&fChúc bạn chơi vui!"], "guide": "<gold>Hướng dẫn</gold>", "menu": "&8{name}",
        "sections": {"Blocks": "Khối xây dựng", "Decoration": "Trang trí", "Dyes": "Thuốc nhuộm", "Farming": "Nông sản", "Food": "Đồ ăn", "Miscellaneous": "Đồ lặt vặt", "Mobs": "Đồ rơi từ quái", "Ores": "Khoáng sản", "Redstone": "Đá đỏ", "Workstations": "Bàn chế tạo"},
        "buttons": {"spawn": ("&aVề spawn", "Quay lại chỗ ban đầu"), "home": ("&aVề nhà", "Đặt nhà bằng /sethome"), "shop": ("&6Cửa hàng", "Mua và bán đồ"), "kit": ("&eQuà mỗi ngày", "Bánh mì và đuốc, mỗi ngày một lần"), "claim": ("&eGiữ đất", "Cách bảo vệ công trình của bạn"), "tpa": ("&bSang chỗ bạn bè", "Gõ /tpa TÊN"), "rules": ("&fLuật server", "Đọc qua một lần nhé"),
                    "island": ("&aĐảo của bạn", "Về đảo hoặc tạo đảo mới"), "level": ("&eCấp đảo", "Đảo của bạn đến đâu rồi?"), "bedwars": ("&cBedWars", "Vào một trận"), "skills": ("&dKỹ năng", "Cấp kỹ năng của bạn"), "quests": ("&eNhiệm vụ", "Những việc có thể làm")},
        "claimhelp": ["&6Cách giữ đất", "&f1. Cầm xẻng vàng trên tay.", "&f2. Gõ &e/claim 5&f: mỗi phía 5 ô là của bạn. Hoặc bấm chuột phải vào hai góc đối diện.", "&f3. &e/trust TÊN &fđể bạn bè cùng xây."],
    },
}

CLAIM_MESSAGES_VI = {
    "NoBuildPermission": "Bạn chưa được {0} cho phép xây ở đây.", "NoAccessPermission": "Bạn chưa được {0} cho phép dùng thứ này.", "NoContainersPermission": "Bạn chưa được {0} cho phép mở thứ này.",
    "BlockClaimed": "Khối này thuộc đất của {0}.", "BlockNotClaimed": "Chỗ này chưa có ai giữ.", "CreateClaimSuccess": "Đã giữ đất! Dùng /trust TÊN để bạn bè cùng xây.", "CreateClaimInsufficientBlocks": "Bạn chưa đủ ô đất, còn thiếu {0} ô. Chơi thêm sẽ có thêm.",
    "CreateClaimFailOverlapOtherPlayer": "Không giữ được, vì sẽ đè lên đất của {0}.", "CreateClaimFailOverlap": "Không giữ được, vì đè lên phần đất khác của bạn. Dùng /abandonclaim để bỏ, hoặc cầm xẻng bấm vào góc để chỉnh lại.", "NewClaimTooNarrow": "Đất nhỏ quá. Mỗi cạnh phải dài ít nhất {0} ô.",
    "ResizeStart": "Đang chỉnh đất. Cầm xẻng bấm vào vị trí mới của góc này.", "ClaimResizeSuccess": "Đã chỉnh đất. Bạn còn {0} ô.", "AbandonSuccess": "Đã bỏ đất. Bạn còn {0} ô.", "GrantPermissionConfirmation": "Đã cho {0} quyền {1} {2}.", "BuildPermission": "xây dựng", "ContainersPermission": "mở rương và dùng thú nuôi", "AccessPermission": "bấm nút, gạt cần", "LocationCurrentClaim": "trong khu đất này",
    "ClaimStart": "Đã chọn một góc! Bấm xẻng vào góc đối diện để giữ đất. Muốn hủy thì cất xẻng đi.", "RemainingBlocks": "Bạn còn giữ được thêm {0} ô.", "PvPImmunityStart": "Khi túi đồ còn trống, người khác chưa đánh được bạn.", "PvPImmunityEnd": "Từ giờ bạn có thể đánh nhau với người chơi khác.",
    "AutomaticClaimNotification": "Rương này và các khối xung quanh đã được bảo vệ.", "TooFarAway": "Xa quá.", "SurvivalBasicsVideo2": "Video hướng dẫn giữ đất (tiếng Anh): {0}", "StartBlockMath": "{0} ô do chơi + {1} ô thưởng = {2} ô.", "ClaimsListHeader": "Đất của bạn:", "ContinueBlockMath": " (-{0} ô)", "EndBlockMath": " = còn {0} ô", "TrappedInstructions": "Bị kẹt trong đất của người khác? Gõ /trapped.",
}


# ---------------------------------------------------------------- rights
def rights(plan: dict) -> dict[str, list]:
    """Rights per group; (node, False) forbids. Every group also has those of the one before it. Nobody gets a star for everything."""
    has, playing = set(plan["plugins"]), plan["kind"] != "lobby"
    default = ["essentials." + n for n in ("help", "helpop", "list", "motd", "rules", "msg", "ignore", "spawn", "ping", "afk", "afk.auto", "mail", "mail.send", "suicide", "playtime")]
    if playing:
        default += ["essentials." + n for n in ("home", "sethome", "delhome", "renamehome", "tpa", "tpahere", "tpaccept", "tpdeny", "tpacancel", "balance", "balancetop", "pay", "kit", "kits.starter", "warp", "warp.list", "back.ondeath", "back")]
        default[default.index("essentials.kits.starter")] = "essentials.kits.daily"          # the starter kit comes by itself; a right for it would give it twice
    default += [("bukkit.command.plugins", False), ("bukkit.command.version", False)]
    vip = ["essentials." + n for n in ("chat.color", "hat", "nick", *(("sethome.multiple", "sethome.multiple.vip") if playing else ()))]
    mod = ["essentials." + n for n in ("kick", "kick.notify", "mute", "mute.notify", "tempban", "ban.notify", "tp", "tphere", "invsee", "vanish", "socialspy", "seen", "whois", "helpop.receive", "chat.ignoreexempt")]
    admin = ["essentials." + n for n in ("ban", "unban", "gamemode", "gamemode.creative", "gamemode.survival", "gamemode.spectator", "gamemode.adventure", "fly", "god", "heal", "feed", "give", "item", "eco", "broadcast", "setspawn", "setwarp", "delwarp", "time", "time.set", "weather", "speed", "invsee.modify", "enderchest", "enderchest.others", "clearinventory", "clearinventory.others", "kit.others", "createkit")] + ["minecraft.command.whitelist"]
    if "coreprotect" in has:
        default.append(("coreprotect.co", False))
        mod += ["coreprotect.co", "coreprotect.inspect", "coreprotect.lookup", "coreprotect.help"]
        admin += ["coreprotect.rollback", "coreprotect.restore", "coreprotect.teleport"]
    if "griefprevention" in has:
        default.append("griefprevention.premovementchat")               # otherwise a newcomer who says hello is told to walk first
        mod += ["griefprevention.ignoreclaims", "griefprevention.claimslistother"]
        admin += ["griefprevention.adminclaims", "griefprevention.deleteclaims", "griefprevention.adjustclaimblocks", "griefprevention.transferclaim"]
    if "deluxemenus" in has:
        admin.append("deluxemenus.admin")
    if "decentholograms" in has:
        admin.append("dh.admin")
    if "fancynpcs" in has:
        admin.append("fancynpcs.command.npc.*")
    if "economyshopgui" in has:
        admin += ["EconomyShopGUI.eshop.*", "EconomyShopGUI.reload"]
    if "worldedit" in has:
        admin += ["worldedit." + n for n in ("wand", "selection.*", "region.*", "history.*", "clipboard.*", "schematic.*", "navigation.*")]
    if "worldguard" in has:
        admin += ["worldguard.region.*"]
    return {"default": default, "vip": vip, "mod": mod, "admin": admin}


def group_file(name: str, nodes: list, prefix: str, weight: int, parent: str | None) -> str:
    """One LuckPerms group as its own YAML storage writes it."""
    value: dict = {"name": name, "permissions": [f"weight.{weight}", *(n if isinstance(n, str) else {n[0]: {"value": n[1]}} for n in nodes)]}
    if parent:
        value["parents"] = [parent]
    value["prefixes"] = [{prefix: {"priority": weight}}]
    return "\n".join(to_yaml(value)) + "\n"


# ---------------------------------------------------------------- settings
def nest(flat: dict) -> dict:
    out: dict = {}
    for path, value in flat.items():
        here = out
        *way, last = path.split("/")
        for step in way:
            here = here.setdefault(step, {})
        here[last] = value
    return out


def settings(plan: dict) -> dict[str, list[tuple[str, str | None, dict]]]:
    """plugin -> [(file, default inside the jar or None, {setting: (value, reason)})]. None: the plugin fills in the rest at its first start."""
    t, vi, has = TEXTS[plan["language"]], plan["language"] == "vi", set(plan["plugins"])
    menu, playing, lobby = "deluxemenus" in has, plan["kind"] != "lobby", plan["kind"] == "lobby"
    ess = {
        "ops-name-color": ("none", "operators look like everybody, the rank shows who they are"),
        "teleport-delay": (3, "no escape from a fight with /home"), "teleport-cooldown": (5, "no jumping back and forth"),
        "sethome-multiple/default": (3, "homes of a member"), "sethome-multiple/vip": (5, "homes of a VIP: comfort, no advantage in a fight"),
        "respawn-at-home": (playing, "after death back home, without a home to the spawn"), "starting-balance": (100 if playing else 0, "enough for the first purchase"),
        "chat/format": ("{PREFIX}{NICKNAME}&7: &f{MESSAGE}", "the rank in front of the name"),
        "newbies/announce-format": (t["welcome" if menu else "welcome_plain"], "greeting for new players"), "newbies/spawnpoint": ("newbies" if lobby else "none", "new players arrive at the normal spawn"), "newbies/kit": ("starter" if playing else "", "tools at the first visit"),
        "update-check": (False, "the operator updates on purpose, not by a chat message"),
    }
    if lobby:                                                            # also because Paper puts players in adventure mode below the ground when the spawn is not loaded yet
        ess["spawn-on-join"] = (True, "everybody arrives in the middle of the lobby")
    if vi:
        ess["locale"] = ("vi", "messages in Vietnamese")
    out: dict = {
        "luckperms": [("plugins/LuckPerms/config.yml", "config.yml", {"storage-method": ("yaml", "groups are readable files, so that they can be checked and copied"), "log-notify": (False, "no chat spam for staff")})],
        "essentials": [("plugins/Essentials/config.yml", "config.yml", ess)],
        "tab": [("plugins/TAB/config.yml", "config/config.yml", {
            "header-footer/designs": ({"default": {"header": ["", f"&6&l{plan['name']}", f"&7{t['online']}: &f%online%", ""], "footer": ["", "&7Ping: &f%ping% ms", ""]}}, "own title instead of the example"),
            "scoreboard-teams/sorting-types": (["GROUPS:admin,mod,vip,default", "PLACEHOLDER_A_TO_Z:%player%"], "team first in the list"),
            **({"scoreboard-teams/enabled": (False, "minigames set the name colours themselves")} if lobby else {}), "proxy-support/enabled": (False, "one server, no proxy")})],
        "economyshopgui": [("plugins/EconomyShopGUI/config.yml", "config.yml", {"language-file": ("lang-vi.yml" if vi else "lang-en.yml", "language of the shop"), "locale": ("vi-VN" if vi else "en-US", "how numbers are written"), "update-checking": (False, "no messages in the chat"), "debug": (False, "short log")})]
                          + [(f"plugins/EconomyShopGUI/sections/{s}.yml", f"1-sections/{s}.yml", {"enable": (True, ""), "item/displayname": ("&a&l" + title, ""), "item/name": ("&a&l" + title, "")}) for s, title in t["sections"].items()]
                          + [(f"plugins/EconomyShopGUI/sections/{s}.yml", f"1-sections/{s}.yml", {"enable": (False, "would replace playing by buying")}) for s in ("Enchanting", "Music", "Potions", "SpawnEggs", "Spawners", "Z_EverythingElse")],
        "griefprevention": [("plugins/GriefPreventionData/config.yml", None, {"GriefPrevention/Claims/InitialBlocks": (200, "land for a house from the start"), "GriefPrevention/Claims/DeliverManuals": (False, "the menu explains it"), "GriefPrevention/Spam/BanOffenders": (False, "a talkative child is not banned by a machine")})]
                           + ([("plugins/GriefPreventionData/messages.yml", None, {f"Messages/{k}/Text": (v, "") for k, v in CLAIM_MESSAGES_VI.items()})] if vi else []),
        "coreprotect": [("plugins/CoreProtect/config.yml", None, {"check-updates": (False, "no messages in the chat"), **({"language": ("vi", "messages in Vietnamese")} if vi else {})})],
        "viaversion": [("plugins/ViaVersion/config.yml", "assets/viaversion/config.yml", {"check-for-updates": (False, "no messages in the chat")})],
        "placeholderapi": [("plugins/PlaceholderAPI/config.yml", "config.yml", {"check_updates": (False, "no messages in the chat")})],
        "fancynpcs": [("plugins/FancyNpcs/config.yml", None, {"mute_version_notification": (True, "no messages in the chat")})],
        "decentholograms": [("plugins/DecentHolograms/config.yml", "config.yml", {"update-checker": (False, "no messages in the chat")})],
        "geyser": [("plugins/Geyser-Spigot/config.yml", None, {"java/auth-type": ("floodgate", "Bedrock players join with their Xbox account"), "motd/primary-motd": (plan["name"], "name in the Bedrock server list"), "gameplay/server-name": (plan["name"], "name in the Bedrock menu"), "notify-on-new-bedrock-update": (False, "no messages in the chat"), "config-version": (0, "")})],
        "authme": [("plugins/AuthMe/config.yml", None, {"settings/messagesLanguage": ("vn" if vi else "en", "language"), "settings/perPlayerLocale": (False, "one language for all"), "settings/serverName": (plan["name"], "name in messages"), "settings/useWelcomeMessage": (False, "the server has its own greeting"), "settings/restrictions/loginTimeout": (60, "time to type the password on a phone"), "settings/restrictions/registerTimeout": (90, "time to think of a password"),
                    "settings/restrictions/ProtectInventoryBeforeLogIn": (False, "needs a further plugin; nothing can be moved before the login anyway"), "settings/security/minPasswordLength": (6, "longer than the default 5"), "settings/security/passwordHash": ("BCRYPT", "slow to guess when the file is stolen"), "Protection/geoIpDatabase/enabled": (False, "needs an account elsewhere")})],
        "bentobox": [("plugins/BentoBox/config.yml", "config.yml", {"general/default-language": ("vi" if vi else "en-US", "language of the island menus")})],
        "auraskills": [("plugins/AuraSkills/config.yml", "config.yml", {"default_language": ("vi" if vi else "en", "language")})],
        "bedwars": [("plugins/BedWars/config.yml", None, {"locale": ("vi" if vi else "en", "language")})],
    }
    return {k: v for k, v in out.items() if k in has}


def server_properties(plan: dict) -> dict[str, tuple]:
    """Only what differs from the default, or matters; the server adds the rest."""
    kind, lobby = plan["kind"], plan["kind"] == "lobby"
    small = plan["heap_mb"] < 4096
    out = {
        "motd": (f"\u00a76{plan['name']}", "text in the server list"), "max-players": (plan["players"], "as planned"), "server-port": (25565, "the normal port, players need not type it"),
        "online-mode": (not plan["offline"], "Minecraft checks the account of everybody" if not plan["offline"] else "OFF on request: AuthMe asks for a password instead"),
        "view-distance": (6 if small else 8, "how far blocks are sent; the strongest setting against lag"), "simulation-distance": (4 if small else 5, "how far animals, plants and machines work"),
        "difficulty": ("easy" if lobby or kind == "creative" else "normal", "fits the kind"), "gamemode": ("adventure" if lobby else "creative" if kind == "creative" else "survival", "fits the kind"),
        "spawn-protection": (0, "claims and regions protect better, and this one would block buttons at the spawn"),
        "enforce-secure-profile": (not (plan["bedrock"] or plan["offline"]), "signed chat; must be off for Bedrock or offline players, who cannot sign"),
    }
    if lobby:
        out["force-gamemode"] = (True, "back to the lobby mode at every visit")
    if kind == "smp":
        out["white-list"] = (True, "friends only: add names with /whitelist add NAME")
        out["enforce-whitelist"] = (True, "also for those who are already inside")
    if kind in ("lobby", "creative", "boxpvp"):
        out["level-type"] = ("minecraft:flat", "flat ground until your own map is in")
        out["generate-structures"] = (False, "no villages in the flat world")
    return out


def paper_settings(plan: dict) -> dict[str, tuple]:
    out = {"environment/optimize-explosions": (True, "TNT costs less"), "misc/redstone-implementation": ("ALTERNATE_CURRENT", "same redstone, less work for the server"), "collisions/max-entity-collisions": (4, "crowded farms cost less")}
    if plan["kind"] in ("survival", "smp", "rpg"):
        out.update({"anticheat/anti-xray/enabled": (True, "hides ores from x-ray packs"), "anticheat/anti-xray/engine-mode": (1, "the cheap variant")})
    return out


def menu_file(plan: dict) -> str:
    """The /menu window. Buttons only for what is installed."""
    t, has = TEXTS[plan["language"]], set(plan["plugins"])
    wanted: list[tuple] = [("spawn", "COMPASS", "spawn")]
    if plan["kind"] == "skyblock":
        wanted += [("island", "GRASS_BLOCK", "island"), ("level", "EXPERIENCE_BOTTLE", "island level")]
    if plan["kind"] == "lobby":
        wanted += [("bedwars", "RED_BED", "bw autojoin")]
    else:
        wanted += [("home", "OAK_DOOR", "home"), ("tpa", "ENDER_PEARL", None)]
    wanted += [(b, m, c) for b, m, c, need in (("shop", "EMERALD", "shop", "economyshopgui"), ("claim", "GOLDEN_SHOVEL", None, "griefprevention"), ("skills", "DIAMOND_SWORD", "skills", "auraskills"), ("quests", "WRITABLE_BOOK", "quests list", "quests")) if need in has]
    if plan["kind"] != "lobby":
        wanted.append(("kit", "CHEST", "kit daily"))
    wanted.append(("rules", "BOOK", "rules"))
    slots = [10 + i for i in range(7)] + [19 + i for i in range(7)] if len(wanted) > 7 else [10 + i + (7 - len(wanted)) // 2 for i in range(len(wanted))]
    items: dict = {}
    for (button, material, command), slot in zip(wanted, slots):
        title, text = t["buttons"][button]
        # two ticks later: otherwise the window that a command opens is closed together with this one
        does = ["[close]"] + ([f"[player] {command}<delay=2>"] if command else [f"[message] {x}" for x in (t["claimhelp"] if button == "claim" else ["&e" + text])])
        items[button] = {"material": material, "slot": slot, "display_name": title, "lore": ["&7" + text], "click_commands": does}
    return "\n".join(to_yaml({"menu_title": t["menu"].replace("{name}", plan["name"]), "open_command": ["menu"], "register_command": True, "size": 36 if len(wanted) > 7 else 27, "items": items})) + "\n"


def own_files(plan: dict) -> dict[str, str]:
    """Files that are entirely ours."""
    t, has, out = TEXTS[plan["language"]], set(plan["plugins"]), {}
    menu = "deluxemenus" in has

    def text(lines: list[str]) -> str:
        return "\n".join(lines).replace("{name}", plan["name"]) + "\n"
    if "luckperms" in has:
        nodes = rights(plan)
        for i, name in enumerate(GROUPS):
            out[f"plugins/LuckPerms/yaml-storage/groups/{name}.yml"] = group_file(name, nodes[name], t["prefix"][name], (i + 1) * 10, GROUPS[i - 1] if i else None)
    if "essentials" in has:
        out["plugins/Essentials/motd.txt"] = text(t["motd" if menu else "motd_plain"])
        out["plugins/Essentials/rules.txt"] = text(t["rules"])
        items = ["stone_sword 1", "stone_pickaxe 1", "stone_axe 1", "bread 16", "torch 16"] + (["golden_shovel 1"] if "griefprevention" in has else [])
        out["plugins/Essentials/kits.yml"] = "# delay is in seconds; -1 means once per player\n" + "\n".join(to_yaml({"kits": {"starter": {"delay": -1, "items": items}, "daily": {"delay": 86400, "items": ["bread 8", "torch 8"]}}})) + "\n"
    if "tab" in has:
        out["plugins/TAB/groups.yml"] = "# The rank comes from LuckPerms, so nothing has to be written twice.\n" + "\n".join(to_yaml({"_DEFAULT_": {"tabprefix": "%luckperms-prefix%", "tagprefix": "%luckperms-prefix%", "customtabname": "%player%", "tabsuffix": "%luckperms-suffix%", "tagsuffix": "%luckperms-suffix%"}})) + "\n"
    if menu:
        out["plugins/DeluxeMenus/gui_menus/menu.yml"] = menu_file(plan)
        out["plugins/DeluxeMenus/config.yml"] = "\n".join(to_yaml({"check_updates": False, "debug": "LOW", "gui_menus": {"menu": {"file": "menu.yml"}}})) + "\n"
    return out


WHY_VI = {
    "own title instead of the example": "tiêu đề riêng thay cho mẫu ví dụ",
    "text in the server list": "chữ hiện trong danh sách server", "as planned": "theo kế hoạch", "the normal port, players need not type it": "cổng mặc định, người chơi không phải gõ",
    "Minecraft checks the account of everybody": "Minecraft kiểm tra tài khoản của từng người", "OFF on request: AuthMe asks for a password instead": "TẮT theo yêu cầu: AuthMe hỏi mật khẩu thay thế",
    "how far blocks are sent; the strongest setting against lag": "tầm nhìn; giảm số này là cách chống lag mạnh nhất", "how far animals, plants and machines work": "tầm hoạt động của thú, cây trồng và máy móc", "fits the kind": "hợp với kiểu server",
    "back to the lobby mode at every visit": "mỗi lần vào đều về chế độ sảnh", "claims and regions protect better, and this one would block buttons at the spawn": "giữ đất và vùng bảo vệ tốt hơn; cái này còn chặn cả nút bấm ở spawn",
    "signed chat; must be off for Bedrock or offline players, who cannot sign": "chat có chữ ký; phải tắt cho người chơi Bedrock hoặc offline vì họ không ký được", "friends only: add names with /whitelist add NAME": "chỉ bạn bè vào được: thêm tên bằng /whitelist add TÊN",
    "also for those who are already inside": "áp dụng cả với người đang ở trong", "flat ground until your own map is in": "đất phẳng cho đến khi có map riêng", "no villages in the flat world": "không có làng trong thế giới phẳng",
    "TNT costs less": "TNT đỡ nặng máy", "same redstone, less work for the server": "đá đỏ vẫn chạy như cũ, server nhẹ hơn", "crowded farms cost less": "trại nuôi đông thú đỡ nặng máy", "hides ores from x-ray packs": "giấu quặng khỏi người dùng x-ray", "the cheap variant": "kiểu nhẹ nhất",
    "groups are readable files, so that they can be checked and copied": "các nhóm là tệp đọc được, dễ kiểm tra và sao chép", "no chat spam for staff": "không làm phiền ban quản trị trong chat", "operators look like everybody, the rank shows who they are": "op hiện như mọi người, cấp bậc cho biết họ là ai",
    "no escape from a fight with /home": "không chạy trốn bằng /home khi đang đánh nhau", "no jumping back and forth": "không dịch chuyển qua lại liên tục", "homes of a member": "số nhà của thành viên", "homes of a VIP: comfort, no advantage in a fight": "số nhà của VIP: tiện hơn, không mạnh hơn khi đánh nhau",
    "after death back home, without a home to the spawn": "chết thì về nhà, chưa có nhà thì về spawn", "enough for the first purchase": "đủ mua món đầu tiên", "the rank in front of the name": "cấp bậc đứng trước tên", "greeting for new players": "lời chào người mới", "new players arrive at the normal spawn": "người mới xuất hiện ở spawn thường",
    "the server has its own greeting": "server đã có lời chào riêng",
    "everybody arrives in the middle of the lobby": "ai vào cũng xuất hiện ở giữa sảnh",
    "tools at the first visit": "đồ nghề cho lần đầu vào", "the operator updates on purpose, not by a chat message": "tự cập nhật khi muốn, không cần tin nhắn nhắc", "messages in Vietnamese": "thông báo bằng tiếng Việt", "team first in the list": "ban quản trị đứng đầu danh sách",
    "minigames set the name colours themselves": "minigame tự đặt màu tên", "one server, no proxy": "chỉ một server, không có proxy", "language of the shop": "ngôn ngữ của cửa hàng", "how numbers are written": "cách viết số", "no messages in the chat": "không hiện thông báo trong chat", "short log": "nhật ký gọn",
    "would replace playing by buying": "bán thứ này thì người ta mua chứ không chơi nữa", "land for a house from the start": "đủ đất làm nhà ngay từ đầu", "the menu explains it": "menu đã hướng dẫn rồi", "a talkative child is not banned by a machine": "trẻ em nói nhiều không bị máy tự cấm",
    "Bedrock players join with their Xbox account": "người chơi Bedrock vào bằng tài khoản Xbox", "name in the Bedrock server list": "tên trong danh sách server Bedrock", "name in the Bedrock menu": "tên trong menu Bedrock", "language": "ngôn ngữ", "one language for all": "một ngôn ngữ cho mọi người", "name in messages": "tên trong thông báo",
    "time to type the password on a phone": "đủ thời gian gõ mật khẩu trên điện thoại", "time to think of a password": "đủ thời gian nghĩ mật khẩu", "needs a further plugin; nothing can be moved before the login anyway": "cần thêm plugin khác; chưa đăng nhập thì cũng không di chuyển đồ được", "longer than the default 5": "dài hơn mặc định là 5",
    "slow to guess when the file is stolen": "khó dò ra nếu tệp bị lấy cắp", "needs an account elsewhere": "cần đăng ký tài khoản ở nơi khác", "language of the island menus": "ngôn ngữ của menu đảo",
}


# ---------------------------------------------------------------- make
def from_jar(jar: Path, name: str) -> str:
    """A default file of a plugin. LuckPerms keeps its own in a jar inside the jar."""
    with zipfile.ZipFile(jar) as z:
        if name in z.namelist():
            return z.read(name).decode("utf-8")
        for inner in (n for n in z.namelist() if n.endswith(".jarinjar")):
            with zipfile.ZipFile(io.BytesIO(z.read(inner))) as deep:
                if name in deep.namelist():
                    return deep.read(name).decode("utf-8")
    raise Stop(f"{jar.name} has no file {name}.", "The plugin changed. Correct settings() in server_setup.py.")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def jar_path(folder: Path, p: dict) -> Path:
    return folder / p.get("folder", "plugins") / p["file"]


def configure(folder: Path, data: dict, plan: dict, only: list[str] | None = None) -> dict:
    """Writes the settings. Returns {file: {setting: [value, reason]}}, so that the first start can prove that they were kept."""
    kept: dict = {}
    for ident, files in settings(plan).items():
        if only is not None and ident not in only:
            continue
        for target, source, values in files:
            path = folder / target
            if only is not None and path.exists():
                continue
            if source:
                text = from_jar(jar_path(folder, data["plugins"][ident]), source)
                for name, (value, _) in values.items():
                    text = set_yaml(text, name, value)
            else:
                text = "\n".join(to_yaml(nest({k: v for k, (v, _) in values.items() if k != "config-version"}))) + "\n"
            write(path, text)
            kept[target] = {k: [v, why] for k, (v, why) in values.items() if k != "config-version" and not isinstance(v, dict)}
    return kept


def escape(text: str) -> str:
    """server.properties is read as Latin-1 with \\u codes."""
    return "".join(c if 32 <= ord(c) < 127 and c != "\\" else "\\u%04X" % u for c in text for u in ([ord(c)] if ord(c) < 0x10000 else struct.unpack(">HH", c.encode("utf-16-be"))))


FLAGS = ["-XX:+UseG1GC", "-XX:+UnlockExperimentalVMOptions", "-XX:MaxGCPauseMillis=200", "-XX:+DisableExplicitGC", "-XX:+AlwaysPreTouch", "-XX:G1NewSizePercent=30", "-XX:G1MaxNewSizePercent=40", "-XX:G1HeapRegionSize=8M", "-XX:G1ReservePercent=20",
         "-XX:G1HeapWastePercent=5", "-XX:G1MixedGCCountTarget=4", "-XX:InitiatingHeapOccupancyPercent=15", "-XX:G1MixedGCLiveThresholdPercent=90", "-XX:G1RSetUpdatingPauseTimePercent=5", "-XX:SurvivorRatio=32", "-XX:+PerfDisableSharedMem", "-XX:MaxTenuringThreshold=1"]


START_SH = """#!/bin/sh
# Starts the server. Type  stop  in this window to end it; never just close the window, the world may be damaged.
# Memory: change both numbers of -Xms and -Xmx. Leave at least 1.5 GB for the system.
cd "$(dirname "$0")" || exit 1
JAVA=
FOUND=
for j in ./java/bin/java "${JAVA_HOME:-/none}/bin/java" "$(command -v java)"; do
  if [ -z "$JAVA" ] && [ -x "$j" ]; then
    v=$("$j" -version 2>&1 | sed -n 's/.*version "\\([0-9]*\\).*/\\1/p' | head -n 1)
    if [ "${v:-0}" -ge @JAVA@ ]; then JAVA=$j; elif [ -n "$v" ]; then FOUND="$FOUND $v"; fi
  fi
done
if [ -z "$JAVA" ]; then
  echo "This server needs Java @JAVA@ (found:${FOUND:- none}). Get it here, install it and start again:  @PAGE@"
  echo "May chu can Java @JAVA@. Tai va cai o dia chi tren, roi chay lai."
  exit 1
fi
exec "$JAVA" @LINE@
"""

START_COMMAND = """#!/bin/sh
# For macOS: double-click. The window stays open at the end, so that an error can be read.
sh "$(dirname "$0")/start.sh"
[ -t 0 ] && { printf 'The server has ended. Press Enter. / May chu da tat, bam Enter. '; read -r _; }
exit 0
"""

# Letters: chcp 65001 comes first, because Windows reads the paths that `where` answers in the code page of the window.
# ^" around the question to Java: cmd takes the outer pair away, and what is left is a quoted path that may hold ( and spaces.
# :plain: java.exe finds its own files only in a path that the language setting of Windows can write. Its short name, a junction or subst do not help Java 25 (tried on Windows), a copy does.
# Java 25 tells its version from such a folder and fails later, so it has to do a little work (--list-modules) before it counts.
START_BAT = """@echo off
rem Starts the server. Type  stop  in this window to end it; never just close the window, the world may be damaged.
rem Memory: change both numbers of -Xms and -Xmx. Leave at least 1.5 GB for Windows.
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "JAVA="
set "FOUND="
set "MUTE="
call :test "%CD%\\java\\bin\\java.exe"
if exist java\\bin\\java.exe if not defined JAVA if not defined FOUND set "MUTE=yes"
if defined JAVA_HOME call :test "%JAVA_HOME%\\bin\\java.exe"
for /f "delims=" %%J in ('where java 2^>nul') do call :test "%%J"
if defined JAVA goto run
if not defined FOUND set "FOUND= none"
echo This server needs Java @JAVA@ (found:%FOUND%). Get it here, install it and start again:  @PAGE@
echo May chu can Java @JAVA@. Tai va cai o dia chi tren, roi chay lai.
if not defined MUTE goto wait
echo The Java in this folder does not answer. Move the whole folder to a path without accents, for example C:\\server
echo Java trong thu muc nay khong chay. Hay chuyen ca thu muc sang duong dan khong dau, vi du C:\\server
:wait
pause
exit /b 1

:run
"%JAVA%" @LINE@
echo.
echo The server has ended. / May chu da tat.
pause
exit /b 0

:test
if defined JAVA exit /b 0
if not exist "%~1" exit /b 0
set "TOLD="
call :ask "%~1"
if defined TOLD exit /b 0
rem Java cannot run from a folder with accents. It is copied once to a folder without them.
rem Only a whole Java is copied, never the folder of a stray java.exe such as C:\\Windows.
if exist "%~dp1..\\lib\\modules" for %%H in ("%~dp1..") do call :plain "%%~fH"
exit /b 0

:plain
if exist "%ProgramData%\\mckit\\java-@JAVA@\\bin\\java.exe" call :ask "%ProgramData%\\mckit\\java-@JAVA@\\bin\\java.exe"
if defined JAVA exit /b 0
echo Java gets a place without accents, only this time ... / Dang chuan bi Java, chi mot lan nay ...
robocopy "%~1" "%ProgramData%\\mckit\\java-@JAVA@" /MIR /NFL /NDL /NJH /NJS /NP >nul
call :ask "%ProgramData%\\mckit\\java-@JAVA@\\bin\\java.exe"
exit /b 0

:ask
for /f "tokens=2,3" %%A in ('^""%~1" -version 2^>^&1^"') do if "%%A"=="version" for /f "delims=." %%M in ("%%~B") do call :found %%M "%~1"
exit /b 0

:found
if %1 LSS @JAVA@ goto old
"%~2" --list-modules >nul 2>nul
if errorlevel 1 exit /b 0
set "TOLD=yes"
set "JAVA=%~2"
exit /b 0

:old
set "TOLD=yes"
if not defined SEEN%1 set "FOUND=%FOUND% %1"
set "SEEN%1=yes"
exit /b 0
"""


def start_scripts(plan: dict, java: int) -> dict[str, str]:
    """All plain ASCII: a window shows them before it knows about other letters. They look for Java in the same order as java_for()."""
    line = f"-Xms{plan['heap_mb']}M -Xmx{plan['heap_mb']}M {' '.join(FLAGS)} -Dfile.encoding=UTF-8 -jar paper.jar --nogui"

    def fill(text: str) -> str:
        return text.replace("@LINE@", line).replace("@JAVA@", str(java)).replace("@PAGE@", f"https://adoptium.net/temurin/releases/?version={java}")
    return {"start.sh": fill(START_SH), "start.command": START_COMMAND, "start.bat": fill(START_BAT).replace("\n", "\r\n")}


def guide(data: dict, plan: dict, kept: dict) -> str:
    """The page for the owner, in their language."""
    vi = plan["language"] == "vi"
    ranks = "".join(f"| {TEXTS[plan['language']]['prefix'][g].strip()[2:].replace('&f', '').strip()} | `{g}` | {x} |\n" for g, x in zip(GROUPS, (
        ("chơi bình thường", "thêm 2 nhà, đổi tên hiển thị, chat màu; không có lợi thế khi đánh nhau", "đuổi, cấm chat, cấm tạm, xem ai phá đồ", "cấm hẳn, đổi chế độ, cho đồ, hoàn tác phá hoại; không tự cấp quyền được") if vi else
        ("normal playing", "2 more homes, nickname, coloured chat; no advantage in a fight", "kick, mute, temporary ban, see who broke what", "ban, game modes, give items, undo griefing; cannot hand out ranks"))))
    rows = [(name, v, why) for name, (v, why) in server_properties(plan).items()] + [(f"Paper {name}", v, why) for name, (v, why) in paper_settings(plan).items()]
    rows += [(f"{f.removeprefix('plugins/')} {name}", v, why) for f, vs in kept.items() for name, (v, why) in vs.items() if why]
    changed = "".join(f"| {name} | `{v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}` | {WHY_VI[why] if vi else why} |\n" for name, v, why in rows)
    plugins = "".join(f"- **{p['name']}** {p['version']}: {p['why'][plan['language']]}. {p['page']}\n" for p in (data["plugins"][i] for i in plan["plugins"]))
    todo = "".join(f"- {n}\n" for n in [*plan["open"], *plan["notes"]])
    if vi:
        return f"""# {plan['name']}

**Bật server:** Windows bấm đúp `start.bat`, Linux `./start.sh`, macOS bấm đúp `start.command`. **Tắt:** gõ `stop` trong cửa sổ đó, đừng bấm dấu X.
**Vào chơi:** Minecraft {data['minecraft']}, Multiplayer, Direct Connection, gõ `localhost` (cùng máy) hoặc địa chỉ của server.

## Cấp bậc

| Tên hiện ra | Nhóm | Được làm gì |
|---|---|---|
{ranks}
Cho ai đó cấp bậc: sau khi người đó vào server một lần, gõ trong cửa sổ server `lp user TÊN parent set vip`. Bỏ cấp: `... parent set default`.
Chỉ chủ server dùng cửa sổ server. Đừng dùng `op` cho người khác: op làm được mọi thứ, kể cả xóa sạch thế giới.

## Plugin

{plugins}
## Cài đặt đã đổi, kèm lý do

| Cài đặt | Giá trị | Lý do |
|---|---|---|
{changed}
## Cần nhớ

{todo}"""
    return f"""# {plan['name']}

**Start:** Windows double-click `start.bat`, Linux `./start.sh`, macOS double-click `start.command`. **Stop:** type `stop` in that window, do not close it with the X.
**Join:** Minecraft {data['minecraft']}, Multiplayer, Direct Connection, type `localhost` (same computer) or the address of the server.

## Ranks

| Shown as | Group | May do |
|---|---|---|
{ranks}
Give somebody a rank: after the player has joined once, type `lp user NAME parent set vip` in the server window. Back: `... parent set default`.
Only the owner uses the server window. Do not use `op` for others: an operator can do everything, also destroy the world.

## Plugins

{plugins}
## Changed settings and why

| Setting | Value | Reason |
|---|---|---|
{changed}
## Remember

{todo}"""


def make(data: dict, plan: dict, folder: Path, store: Path | None, java: bool) -> dict:
    if folder.exists() and any(folder.iterdir()) and not (folder / MARK).is_file():
        raise Stop(f"{folder} is not empty.", "Choose a new folder. For a server that exists already use: add NAME --folder FOLDER, or check FOLDER")
    if (folder / "world").exists():
        raise Stop(f"{folder} already has a world; making it again would reset its settings.", "Use add for one more plugin, or a new folder.")
    folder.mkdir(parents=True, exist_ok=True)
    say(f"Getting Paper and {len(plan['plugins'])} plugins ...")
    fetch(data["paper"], folder / "paper.jar", store)
    for ident in plan["plugins"]:
        fetch(data["plugins"][ident], jar_path(folder, data["plugins"][ident]), store)
    if java:
        say(f"Getting Java {data['java']} ...")
        get_java(folder, data["java"])
    kept = configure(folder, data, plan)
    for name, text in own_files(plan).items():
        write(folder / name, text)
    write(folder / "server.properties", "".join(f"{k}={escape(str(v).lower() if isinstance(v, bool) else str(v))}\n" for k, (v, _) in server_properties(plan).items()))
    paper = {k: v for k, (v, _) in paper_settings(plan).items()}
    write(folder / "config" / "paper-world-defaults.yml", "\n".join(to_yaml({"_version": 31, **nest(paper)})) + "\n")
    kept["config/paper-world-defaults.yml"] = {k: [v, why] for k, (v, why) in paper_settings(plan).items()}
    for name, text in start_scripts(plan, data["java"]).items():
        (folder / name).write_bytes(text.encode("utf-8"))
        if not name.endswith(".bat"):
            (folder / name).chmod(0o755)
    write(folder / ("HUONG-DAN.md" if plan["language"] == "vi" else "GUIDE.md"), guide(data, plan, {k: v for k, v in kept.items() if not k.startswith("config/")}))
    mark = {"made_with": "server_setup.py", "plan": plan, "kept": kept, "first_start": False}
    write(folder / MARK, json.dumps(mark, ensure_ascii=False, indent=1) + "\n")
    return mark


OWN_FOLDERS = {"luckperms": "LuckPerms", "essentials": "Essentials", "tab": "TAB", "deluxemenus": "DeluxeMenus"}


def add(data: dict, folder: Path, name: str, store: Path | None, language: str | None = None) -> int:
    if not (folder / "plugins").is_dir():
        raise Stop(f"{folder} has no folder plugins.", "Name the server folder: add NAME --folder FOLDER")
    ident = find_plugin(data, name)
    there = {p["name"]: p for p in installed(folder) if p["name"]}
    if data["plugins"][ident]["plugin"] in there:
        raise Stop(f"{data['plugins'][ident]['name']} is already installed ({there[data['plugins'][ident]['plugin']]['version']}).")
    for job, names in data["same_job"].items():
        other = [n for n in names if n in there]
        if data["plugins"][ident]["plugin"] in names and other:
            raise Stop(f"{other[0]} already does this job ({job}). Two of them get in each other's way.", f"Keep {other[0]}, or take it out first and decide what happens with its saved data.")
    mark = json.loads((folder / MARK).read_text(encoding="utf-8")) if (folder / MARK).is_file() else None
    new = [i for i in with_needs(data, [ident]) if data["plugins"][i]["plugin"] not in there]
    for i in new:
        fetch(data["plugins"][i], jar_path(folder, data["plugins"][i]), store)
    plan = mark["plan"] if mark else {"kind": "survival", "name": folder.name, "players": 20, "heap_mb": 4096, "bedrock": False, "offline": False, "language": language or "en", "owner": "", "plugins": [], "notes": [], "open": []}
    plan["plugins"] = [*plan["plugins"], *(i for i in new if i not in plan["plugins"])]
    kept = configure(folder, data, plan, new)                           # only files that do not exist yet
    for file, text in own_files(plan).items():
        if any(file.startswith(f"plugins/{OWN_FOLDERS[i]}/") for i in new if i in OWN_FOLDERS) and not (folder / file).exists():
            write(folder / file, text)
    if mark:
        mark["kept"].update(kept)
        write(folder / MARK, json.dumps(mark, ensure_ascii=False, indent=1) + "\n")
    for i in new:
        say(f"Added {data['plugins'][i]['name']} {data['plugins'][i]['version']}: {data['plugins'][i]['why'][plan['language']]}" + (f"\n    {data['plugins'][i]['note']}" if data["plugins"][i].get("note") else ""))
    if "authme" in new or "geyser" in new:
        say("Now run check: server.properties must fit to this plugin.")
    say("Restart the server; never use /reload. New rights for the ranks are not set by add.")
    return 0


# ---------------------------------------------------------------- first start
COLOUR = re.compile(r"\x1b\[[0-9;]*m|§.")
HARMLESS = re.compile(r"No key layers|OFFLINE/INSECURE|no attempt to authenticate|While this makes|To change this, set|ADMINISTRATIVE OR ROOT|OPENING YOURSELF|MORE INFORMATION, SEE|^\*+$|latest build|release\(s\) behind|update as soon|papermc\.io|terminal features|sun\.misc|org\.joml|"
                      r"MineSkinClient without API|NMS hook for your server version|Missing userdata folder|locale file conversion|Can't keep up|Timed out waiting for world statistics|GeyserSpigotInjector|not a supported Floodgate language", re.I)
LINE = re.compile(r"^\[(?:[\d:]+) (INFO|WARN|ERROR|FATAL)\]: ?(.*)|^\[(?:[\d:]+)\] \[[^\]]*/(INFO|WARN|ERROR|FATAL)\]: ?(.*)")


def split_log(line: str) -> tuple[str, str] | None:
    m = LINE.match(COLOUR.sub("", line))
    return ((m[1] or m[3]), (m[2] if m[1] else m[4])) if m else None


def java_for(folder: Path, wanted: int = 0) -> str:
    """The Java of the server folder, of JAVA_HOME or of the PATH: the first that is new enough, else the first there is."""
    exe, home = "java.exe" if os.name == "nt" else "java", os.environ.get("JAVA_HOME")
    places = [str(folder / "java" / "bin" / exe), str(Path(home) / "bin" / exe) if home else "", shutil.which("java") or ""]
    there = [plain_java(p) for p in places if p and Path(p).is_file()]
    return next((p for p in there if java_version(p) >= wanted), there[0]) if there else ""


def java_version(java: str) -> int:
    if not java:
        return 0
    found = re.search(r'version "(\d+)', subprocess.run([java, "-version"], capture_output=True, text=True).stderr)
    return int(found[1]) if found else 0


def spawn_of(folder: Path) -> tuple[int, int, int]:
    """Where players arrive, from the saved world. 1.21.11 keeps it as three whole numbers named pos."""
    raw = gzip.decompress((folder / "world" / "level.dat").read_bytes())
    at = raw.find(b"\x0b\x00\x03pos\x00\x00\x00\x03")
    return struct.unpack(">iii", raw[at + 10:at + 22]) if at >= 0 else (0, 64, 0)


class Server:
    """A running server with its console. It listens only on this computer and is always stopped, also after an error."""

    def __init__(self, folder: Path, java: str, heap: int, port: int, extra: list[str]):
        self.folder, self.lines, self.at = folder, [], 0
        self.address = {k: v for k, v in read_properties(folder).items() if k in ("server-ip", "server-port")}
        self.log = (folder / "first-start.log").open("wb")
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        self.process = subprocess.Popen([java, f"-Xms{min(heap, 512)}M", f"-Xmx{heap}M", *(f for f in FLAGS if "PreTouch" not in f), "-Dfile.encoding=UTF-8", *extra, "-jar", "paper.jar", "--nogui", "--host", "127.0.0.1", "--port", str(port)],
                                        cwd=folder, stdin=subprocess.PIPE, stdout=self.log, stderr=subprocess.STDOUT, **group)

    def read(self) -> list[str]:
        data = (self.folder / "first-start.log").read_bytes()[self.at:]
        data = data[:data.rfind(b"\n") + 1]
        self.at += len(data)
        new = data.decode("utf-8", "replace").splitlines()
        self.lines += new
        return new

    def type(self, line: str) -> None:
        self.process.stdin.write(line.encode("utf-8") + b"\n")
        self.process.stdin.flush()

    def wait(self, pattern: str, seconds: float) -> re.Match | None:
        """The first new line that fits."""
        until = time.time() + seconds
        while time.time() < until:
            for line in self.read():
                if found := re.search(pattern, COLOUR.sub("", line)):
                    return found
            if self.process.poll() is not None:
                return None
            time.sleep(0.25)
        return None

    def stop(self) -> bool:
        """Ends the server whatever happens: a second Ctrl+C or end signal must not leave it running alone."""
        before = {s: signal.signal(s, signal.SIG_IGN) for s in (signal.SIGINT, signal.SIGTERM)} if threading.current_thread() is threading.main_thread() else {}
        if self.process.poll() is None:
            try:
                self.type("stop")
                self.process.wait(60)
            except (OSError, subprocess.TimeoutExpired):
                self.process.terminate()
                try:
                    self.process.wait(20)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
        self.read()
        self.log.close()
        self.restore_address()
        for s, handler in before.items():
            signal.signal(s, handler)
        return self.process.returncode == 0


    def restore_address(self) -> None:
        """Paper writes --host and --port into server.properties. They were only for this start; left there, nobody else could join."""
        file, out = self.folder / "server.properties", []
        if not file.is_file():
            return
        for line in file.read_text(encoding="latin-1").splitlines():
            name = line.split("=", 1)[0]
            out.append(f"{name}={self.address.get(name, '')}" if name in ("server-ip", "server-port") else line)
        file.write_text("\n".join(out) + "\n", encoding="latin-1")


def first_commands(server: Server, folder: Path, plan: dict) -> None:
    """What needs a running world: ground height at the spawn, guide, floating text, protection."""
    t, has = TEXTS[plan["language"]], set(plan["plugins"])
    server.type("save-all flush")
    server.wait(r"Saved the game", 30)
    x, _, z = spawn_of(folder)
    spots = {"spawn": (x, z), "text": (x, z + 3), "guide": (x + 2, z + 3)}
    server.type(f"forceload add {x} {z} {x + 3} {z + 4}")
    time.sleep(2)
    ground = {}
    for name, (sx, sz) in spots.items():
        server.type(f'execute positioned {sx} 0 {sz} positioned over motion_blocking_no_leaves run summon marker ~ ~ ~ {{Tags:["setup_{name}"]}}')
        server.type(f"data get entity @e[type=marker,tag=setup_{name},limit=1] Pos[1]")
        found = server.wait(r"entity data: (-?[\d.]+)d", 10)
        ground[name] = float(found[1]) if found else 64.0
        server.type(f"kill @e[type=marker,tag=setup_{name}]")
    if "level-type" in server_properties(plan):                         # in a flat world the spawn lies inside the ground, and lobby players are put exactly there
        server.type(f"setworldspawn {x} {math.ceil(ground['spawn'])} {z}")
    if "decentholograms" in has:
        lines = [s.replace("{name}", plan["name"]) for s in t["hologram" if "deluxemenus" in has else "hologram_plain"]]
        sx, sz = spots["text"]
        write(folder / "plugins/DecentHolograms/holograms/welcome.yml", "\n".join(to_yaml({"location": f"world:{sx + 0.5}:{ground['text'] + 2.8}:{sz + 0.5}", "enabled": True, "pages": [{"lines": [{"content": s, "height": 0.3} for s in lines]}]})) + "\n")
        server.type("dh reload")
    if "fancynpcs" in has and "deluxemenus" in has:
        sx, sz = spots["guide"]
        for line in (f"npc create guide --type VILLAGER --location {sx + 0.5} {ground['guide']} {sz + 0.5} --world world", f"npc displayname guide {t['guide']}", "npc turn_to_player guide true", "npc action guide any_click add player_command menu"):
            server.type(line)
            time.sleep(0.5)
    if "worldguard" in has and plan["kind"] in ("lobby", "boxpvp"):
        server.type("rg flag -w world __global__ passthrough deny")
        if plan["kind"] == "lobby":
            for flag in ("pvp", "mob-spawning"):
                server.type(f"rg flag -w world __global__ {flag} deny")
    if plan["kind"] == "smp" and plan["owner"]:
        server.type(f"whitelist add {plan['owner']}")
    if plan["owner"] and not plan["offline"]:
        server.type(f"op {plan['owner']}")
    server.type(f"forceload remove {x} {z} {x + 3} {z + 4}")
    time.sleep(3)
    server.type("save-all")


def same(a, b) -> bool:
    if isinstance(a, list):
        return isinstance(b, list) and [str(x) for x in a] == [str(x) for x in b]
    if isinstance(a, bool):
        return str(b).lower() == str(a).lower()
    if isinstance(a, (int, float)):
        try:
            return float(b) == float(a)
        except (TypeError, ValueError):
            return False
    return str(b) == str(a)


def not_kept(folder: Path, kept: dict) -> list[str]:
    """Settings that are different after the start: the plugin did not know them or refused the value."""
    out = []
    for file, values in kept.items():
        now = read_yaml((folder / file).read_text(encoding="utf-8")) if (folder / file).is_file() else {}
        out += [f"{file} {name}: wanted {v!r}, is {now.get(name)!r}" for name, (v, _) in values.items() if not same(v, now.get(name, ""))]
    return out


def start(data: dict, folder: Path, a) -> int:
    if not (folder / MARK).is_file():
        raise Stop(f"{folder} was not made by this tool.", "Start it with its own start script, then run check.")
    mark = json.loads((folder / MARK).read_text(encoding="utf-8"))
    plan, eula = mark["plan"], folder / "eula.txt"
    if a.accept_eula:
        write(eula, "# Accepted by the user: https://aka.ms/MinecraftEULA\neula=true\n")
    if not eula.is_file() or "eula=true" not in eula.read_text():
        raise Stop("A Minecraft server may only start when its owner accepts the Minecraft EULA (https://aka.ms/MinecraftEULA).", "Ask the user. After a yes: start FOLDER --accept-eula")
    java = java_for(folder, data["java"])
    version = java_version(java)
    if version < data["java"]:
        raise Stop(f"Java {data['java']} is needed, found {version or 'none'}.", "Get it into the server folder, no administrator rights needed: server_setup.py java FOLDER")
    with socket.socket() as s:
        s.settimeout(1)
        if s.connect_ex(("127.0.0.1", a.port)) == 0:
            raise Stop(f"Port {a.port} is in use, probably by another Minecraft server.", "Stop that one, or use --port 25566")
    say("First start, one to three minutes ...")
    began, checks = time.time(), []
    server = Server(folder, java, a.heap or plan["heap_mb"], a.port, [f"-DbundlerRepoDir={a.libraries}"] if a.libraries else [])

    def leave(*_):
        raise KeyboardInterrupt
    old = signal.signal(signal.SIGTERM, leave)                          # so that the server is stopped below, not orphaned
    try:
        ready = server.wait(r"Done \([\d.]+s\)!", a.seconds)
        if ready:
            say(f"Started after {time.time() - began:.0f} s.")
            time.sleep(3)
            if not mark["first_start"]:
                first_commands(server, folder, plan)
                mark["first_start"] = True
            else:
                time.sleep(3)
    finally:
        clean = server.stop()
        signal.signal(signal.SIGTERM, old or signal.SIG_DFL)
    lines, reports = split_reports(server.lines)
    log = [x for x in (split_log(line) for line in lines) if x]
    end = next((i for i, (_, t) in enumerate(log) if t.startswith(("Stopping server", "Stopping the server"))), len(log))
    if not ready:
        if server.process.returncode in (-9, 137) and time.time() - began < a.seconds:
            raise Stop("The system ended Java, because the computer had no memory left.", "Close other programs, or start with less: --heap 900")
        raise Stop("The server did not finish starting.", "\n".join(f"{w.title}: {w.what} {w.todo}" for w in read_log("\n".join(server.lines))) or f"Look at the end of {folder / 'first-start.log'}. The last line was: {(log[:end] or [('', 'nothing')])[-1][1][:160]}. On a slow computer run the same command again: downloads are kept.")
    enabled = set(re.findall(r"Enabling ([\w-]+) v?\(?[\d]", "\n".join(t for _, t in log)))
    missing = [data["plugins"][i]["name"] for i in plan["plugins"] if data["plugins"][i]["plugin"] not in enabled and not any(re.search(rf"\[{re.escape(data['plugins'][i]['plugin'])}\]", t) and "nabl" in t for _, t in log)]
    checks.append((not missing, f"{len(plan['plugins']) - len(missing)} of {len(plan['plugins'])} plugins are enabled" + (f"; missing: {', '.join(missing)}" if missing else "")))
    log = [x for i, x in enumerate(log) if i < end or not re.search(r"TickThread|Error executing task on Server", x[1])]      # Paper itself, when it stops while a village is being made
    bad = list(dict.fromkeys(f"{level}: {t[:220]}" for level, t in log if level != "INFO" and t.strip() and not t.startswith(("\tat ", "at ")) and not HARMLESS.search(t)))
    checks.append((not any(b.startswith(("ERROR", "FATAL")) for b in bad), f"{sum(b.startswith(('ERROR', 'FATAL')) for b in bad)} errors, {sum(b.startswith('WARN') for b in bad)} warnings to read"))
    if reports:
        died, names = any("stopped responding" in r[0] or "single server tick" in r[0] for r in reports), plugins_in([f for r in reports for f in frames(server_thread(r))])
        checks.append((not died, "this computer was too busy: the server stood still for a while. " + ("Close other programs and run the same command again" if died else "It went on by itself") + (f"; if that happens again, look at {', '.join(names)}, which stood in the report" if names else "")))
    lost = not_kept(folder, mark["kept"])
    count = sum(len(v) for v in mark["kept"].values())
    checks.append((not lost, f"{count - len(lost)} of {count} settings were kept by the plugins"))
    checks.append((clean, "the server stopped cleanly"))
    mark["last_start"] = {"seconds": round(time.time() - began), "checks": [{"ok": ok, "what": what} for ok, what in checks]}
    write(folder / MARK, json.dumps(mark, ensure_ascii=False, indent=1) + "\n")
    for ok, what in checks:
        say(f"  {'ok ' if ok else 'BAD'} {what}")
    for line in [*bad[:12], *lost[:12]]:
        say(f"      {line}")
    return 0 if all(ok for ok, _ in checks) else 1


# ---------------------------------------------------------------- check
class Finding:
    def __init__(self, level: str, title: str, what: str, todo: str, kind: str = "", suspects: list[str] | None = None):
        self.level, self.title, self.what, self.todo = level, title, what, todo
        self.kind, self.suspects = kind, suspects or []                 # the row of the table; lines of plugin code from the report of this finding


STALL = re.compile(r"The server has stopped responding!|The server has not responded for \d+ seconds|A single server tick took")
# What the watchdog writes around and into its report. Every line of it stands in the log as an ERROR of its own.
REPORT = re.compile(r"\s+(?!at |\.\.\. )|-{10,}|--- DO NOT REPORT|Current Thread:|Entire Thread Dump|Server thread dump|If you (see|are unsure)|Be sure to include|Paper version:|During the run of the server")


def split_reports(lines: list[str]) -> tuple[list[str], list[list[str]]]:
    """The log without the reports of the watchdog, and those reports. Other lines may stand between the lines of a report."""
    rest: list[str] = []
    reports: list[list[str]] = []
    for line in lines:
        found = split_log(line)
        level, body = found or ("ERROR", line)
        if level != "INFO" and STALL.search(body):
            while rest and re.fullmatch(r"-{10,}|--- DO NOT REPORT.*", (split_log(rest[-1]) or ("", rest[-1]))[1]):
                rest.pop()
            reports.append([body])
        elif reports and level in ("ERROR", "FATAL") and REPORT.match(body):
            reports[-1].append(body)
        else:
            rest.append(line)
    return rest, reports


def server_thread(report: list[str]) -> list[str]:
    """Only what the server itself was doing. The other threads of a report are waiting, and plugins stand there without any fault."""
    start = next((i for i, x in enumerate(report) if x.startswith("Server thread dump")), 0)
    end = next((i for i, x in enumerate(report) if x.startswith("Entire Thread Dump")), len(report))
    return report[start:end]


FRAME = re.compile(r"^\s*(?:at )?(?:(?P<jar>[^\s/()]+\.jar)/{1,2}|[\w.@-]*/{1,2})?(?P<cls>[\w$]+(?:\.[\w$]+)+)\.(?P<call>[\w$<>]+)\((?P<src>[^)]*)\)(?:\s+~?\[(?P<from>[^\]:]+\.jar))?")
SERVER_CODE = ("java.", "javax.", "jdk.", "sun.", "com.sun.", "kotlin.", "net.minecraft.", "org.bukkit.", "org.spigotmc.", "io.papermc.", "com.destroystokyo.", "org.purpurmc.",
               "ca.spottedleaf.", "com.mojang.", "io.netty.", "co.aikar.", "org.apache.logging.", "org.apache.maven.", "org.yaml.", "org.joml.", "it.unimi.", "com.google.", "net.kyori.")


def frames(lines: list[str]) -> list[tuple[str, str]]:
    """(plugin or "", place in its code) for the lines of a stack trace that are not the server's own code."""
    out = []
    for line in lines:
        m = FRAME.match(line)
        if m and (m["jar"] or not m["cls"].startswith(SERVER_CODE)):
            jar = m["jar"] or m["from"] or ""
            if not re.match(r"(paper|purpur|folia|spigot|server)[-.\d]", jar, re.I):
                out.append((re.sub(r"[-_ ]v?\d.*$", "", jar.removesuffix(".jar")), f"{m['cls']}.{m['call']}({m['src']})"))
    return list(dict.fromkeys(out))


def plugins_in(found: list[tuple[str, str]]) -> list[str]:
    return list(dict.fromkeys(name or place.rsplit(".", 2)[0] for name, place in found))


# (what the log says, meaning, what to do); X is the name from the log. The same table stands in references/server-from-zero.md.
ERRORS = (
    ("UnsupportedClassVersionError", r"UnsupportedClassVersionError|compiled by a more recent version of the Java", "The plugin needs a newer Java (class file 65 = Java 21, 69 = Java 25).", "Install that Java and start with it."),
    ("Unknown/missing dependency plugins: [X]", r"Unknown/missing dependency plugins: \[([^\]]+)\]|UnknownDependencyException(?!: Unknown/)(?:: ([\w-]+))?", "A plugin needs X, and X is not there or did not load.", "Install X. If it is there, look for its own error further up."),
    ("Ambiguous plugin name", r"Ambiguous plugin name", "The same plugin is in the folder twice.", "Delete the older file."),
    ("Unsupported API version", r"Unsupported API version", "The plugin was made for a newer Minecraft.", "Take the version of the plugin for 1.21.11."),
    ("Jar does not contain plugin.yml", r"does not contain plugin\.yml", "The file is no server plugin: a mod, a source archive or a broken download.", "Download the plugin again from its own page."),
    ("Error occurred while enabling X", r"Error occurred while enabling ([^\s(]+)", "X gave up while starting. The reason stands in the lines with Caused by.", "Read Caused by. Often a wrong version of X or a broken settings file in plugins/X."),
    ("Could not pass event E to X", r"Could not pass event (?P<event>\S+) to ([^\s(]+)", "X makes an error every time this event happens, so what X should do then does not happen.", "Compare the settings of X with a fresh copy, update X, or send its author the lines."),
    ("Error in a command or task of X", r"Unhandled exception executing command .* in plugin ([^\s(]+)|Task #\d+ for (\S+) .*generated an exception", "X makes an error while it works.", "Update X, or send its author the lines."),
    ("Failed to load function X", r"Failed to load function (\S+)", "The game skips the whole function X, because one of its lines is wrong. Commands of plugins do not exist yet when functions load.", "Correct the line named below the error. Write a plugin command as a macro line ($...)."),
    ("Thread failed main thread check", r"Thread failed main thread check|Asynchronous [\w ]+!", "A plugin touches the world from the wrong thread. On Folia that means: it was not made for Folia.", "Update the plugin named in the lines below the error; on Folia take one that says it supports Folia."),
    ("NoSuchMethodError, NoClassDefFoundError", r"NoSuchMethodError|NoClassDefFoundError|NoSuchFieldError|ClassNotFoundException|LinkageError|loader constraint violation", "Plugin and server, or two plugins, do not fit together.", "Update the plugin named in the lines below the error."),
    ("ScannerException, ParserException, InvalidConfigurationException", r"ScannerException|ParserException|InvalidConfigurationException", "A settings file has a typing mistake. The log names line and column.", "Correct that line: spaces instead of tabs, text in quotes."),
    ("You need to agree to the EULA", r"You need to agree to the EULA", "The owner has not accepted Minecraft's rules yet.", "Read aka.ms/MinecraftEULA, then eula=true in eula.txt."),
    ("FAILED TO BIND TO PORT", r"FAILED TO BIND TO PORT|Address already in use|Cannot assign requested address", "The port is taken, usually by the same server still running. Or server-ip holds an address this computer does not have.", "End the other server; leave server-ip empty."),
    ("already locked (session.lock)", r"already locked \(possibly by other", "Another server has this world open.", "End the other Java process. Do not delete the file while it runs."),
    ("OutOfMemoryError", r"OutOfMemoryError", "Java's memory is full: too many players, chunks or a plugin that keeps too much.", "Look at a spark heap report; then more -Xmx or fewer plugins."),
    ("Could not reserve enough space, insufficient memory", r"Could not reserve enough space|insufficient memory for the Java", "The start script asks for more memory than the computer has free.", "Smaller -Xms and -Xmx, or close other programs."),
    ("Unable to access jarfile, Invalid or corrupt jarfile", r"Unable to access jarfile|Invalid or corrupt jarfile", "paper.jar is missing, has another name or is damaged.", "Download it again and keep the name."),
    ("Can't keep up!", r"Can't keep up!", "The server needed more than 50 ms per step. Now and then is normal, above all after the start; many times means lag.", "Nothing for a single line. When it keeps coming: make a spark profile while it lags; lower view-distance."),
    ("The server has stopped responding (watchdog)", STALL.pattern, "The server stood still and its watchdog wrote down what it was doing. Without a plugin in that report this computer was too busy.", "Close other programs and try again. A plugin in the part Server thread dump is the suspect."),
    ("The database does not answer", r"HikariPool\S* - Connection is not available|Communications link failure|Access denied for user", "A plugin cannot reach its database, or name and password are wrong. While it waits the whole server may stand still.", "Is the database running? Compare address, name and password in the settings of the plugin."),
    ("Failed to verify username, invalid session", r"Failed to verify username|tried to join with an invalid session", "The player's login at Minecraft is not valid: launcher too long open, or no bought account.", "Restart game and launcher. Do not switch online-mode off for this."),
    ("not whitelisted", r"not white-?listed on this server|not_whitelisted", "The whitelist is on and the name is not on it. Since Minecraft 26.3 every new server starts with it on.", "/whitelist add NAME, or white-list=false in server.properties and a restart."),
    ("Failed to load registries, datapacks can't load", r"Failed to load registries|Failed to load datapacks, can't proceed", "The server refuses to start because of a data pack in the world. After an update to 26.x that is nearly always a pack made for an older Minecraft.", "Stop, move the packs out of world/datapacks one by one and start again until it runs; get the pack for the new version. Nothing of the world is lost."),
    ("Overworld settings missing", r"Overworld settings missing", "The world was not taken over completely, usually after an update from 1.21 to 26.x that broke off, or a copied world without all of its folders.", "Restore the copy made before the update and let the new version take it over once more, without stopping it."),
    ("IP forwarding / Unable to verify player details", r"wish to use IP forwarding|Unable to verify player details", "Proxy (Velocity, BungeeCord) and server disagree about forwarding.", "Same forwarding mode and secret on both sides; players join through the proxy only."),
    ("chunk saved with newer version", r"saved with newer version of minecraft", "The world was opened in a newer Minecraft before. There is no way back.", "Restore the backup, or run that newer version."),
    ("No space left on device", r"No space left on device", "The disk is full. The world is no longer saved.", "Stop the server, free space (old logs and backups), start again."),
    ("moved too quickly!", r"moved too quickly!|moved wrongly!", "Usually a slow connection or a teleport, seldom a cheater.", "Nothing, unless it is always the same player."),
)


ANY_ERROR = re.compile("|".join(f"(?:{re.sub(r'[(][?]P<[a-z]+>', '(', pattern)})" for _, pattern, _, _ in ERRORS))
ONCE = ("Can't keep up!", "moved too quickly!")                         # no fault as long as it is rare
OFTEN = 5
TRACE = re.compile(r"\s+at |\s*\.\.\. \d+ |Caused by:|\s+Suppressed:")
THROWN = re.compile(r"(?:Caused by: )?(?:[\w$]+\.)+[\w$]*(?:Exception|Error|Throwable)\b")
CHAT = re.compile(r"(\[Not Secure\] )?<[^>]+> |\S+ issued server command")


def clean_log(text: str) -> list[str]:
    """Without colours, and without the line numbers that a search program puts in front."""
    return [re.sub(r"^\d+[-:](?=[\[\sA-Za-z])", "", line) for line in COLOUR.sub("", text).splitlines()]


def log_entries(lines: list[str]) -> list[tuple[str, list[str]]]:
    """[(level, [message, lines below it ...])]: a stack trace belongs to the message above it."""
    out: list[tuple[str, list[str]]] = []
    for line in lines:
        found = split_log(line)
        if found:
            out.append((found[0], [found[1]]))
            continue
        level, below = out[-1] if out else ("", [])
        fresh = THROWN.match(line) and not line.startswith("Caused by") and any(TRACE.match(x) for x in below)       # the next error, printed without a message
        if below and not fresh and (TRACE.match(line) or level in ("WARN", "ERROR", "FATAL")):
            below.append(line)
        else:
            out.append(("", [line]))
    return out


def install_hint(name: str, data: dict) -> str:
    known = next(((i, p) for i, p in data["plugins"].items() if p["plugin"].lower() == name.lower()), None)
    paid = next((p for p in data["paid"] if key_of(p["name"]) == key_of(name)), None)
    if known:
        return f"Install {known[1]['name']}" + ("" if known[1]["name"] == name else f", which reports itself as {name}") + f": add {known[0]} --folder FOLDER."
    return f"{name} is a paid plugin ({paid['price']}, {paid['page']})." if paid else f"Install {name} from its own page, for {data['minecraft']}."


def why_of(lines: list[str]) -> str:
    """The error itself: the last Caused by, else the first line that names an error."""
    thrown = [x.strip() for x in lines if THROWN.match(x)]
    return next((x for x in reversed(thrown) if x.startswith("Caused by")), thrown[0] if thrown else "").removeprefix("Caused by: ")


def read_log(text: str) -> list[Finding]:
    """What is wrong according to a log. `check`, the first start and the MCP tool mc_diagnose_server_log all use this one reader."""
    import mythic_kit
    data = table()
    lines, reports = split_reports(clean_log(text))
    entries = [("ERROR", server_thread(r) if len(r) > 1 else r, r[0]) for r in reports] + [(level, e, "") for level, e in log_entries(lines)]
    rows: dict[tuple, list] = {}                                        # (number in the table, X, event): [(line, entry), ...]
    unknown: dict[str, list[str]] = {}
    for level, entry, stall in entries:
        if level == "INFO" and CHAT.match(entry[0]):
            continue                                                    # somebody only talks about an error
        mythic, known = re.match(rf"\[({'|'.join(mythic_kit.FAMILY)})\]|Nexo \|", entry[0]), False
        for line in [stall] if stall else entry:
            if TRACE.match(line) and not line.startswith("Caused by") or not ANY_ERROR.search(line):
                continue
            for i, (_, pattern, _, _) in enumerate(ERRORS):
                m = re.search(pattern, line)
                if not m or mythic and "MythicConfig file" in entry[0]:
                    continue                                            # the Mythic reader names file and line
                known, event = True, m.groupdict().get("event", "")
                names = next((g for g in m.groups() if g and g != event), "")
                for name in names.split(", ") if "dependency" in pattern else [names]:
                    hits = rows.setdefault((i, name, event), [])
                    if not hits or hits[-1][1] is not entry:
                        hits.append((line, entry))
        if not known and not mythic and level in ("ERROR", "FATAL") and re.search(r"[A-Za-z]{3}", entry[0]) and not HARMLESS.search(entry[0]):
            unknown.setdefault(re.sub(r"\d+", "0", entry[0]), entry)
    out = []
    for (i, name, event), hits in sorted(rows.items(), key=lambda r: r[0][0]):
        title, _, meaning, todo = ERRORS[i]
        line, entry = hits[0]
        found = frames([x for _, e in hits for x in e])
        level = ("RISK" if len(hits) >= OFTEN and title.startswith("Can't") else "NOTE") if title in ONCE else "RISK" if "has not responded" in line else "BREAKS"
        kind, why = title, why_of(entry)
        if "dependency" in title and name:
            todo = todo.replace("Install X.", install_hint(name, data))
        if "watchdog" in title and found:
            meaning, todo = f"The server stood still while {', '.join(plugins_in(found)[:3])} was working.", "That plugin is the suspect: update it or take it out. If other programs kept this computer busy, try again first."
        elif "watchdog" in title:
            meaning, todo = "The server stood still and its watchdog wrote down what it was doing. No plugin stands in that report: this computer was too busy.", "Close other programs and try again. When it happens every time, the computer is too slow or has too little memory."
        if title == "UnsupportedClassVersionError" and (built := re.search(r"class file version (\d+)", line)):
            meaning = f"The plugin needs Java {int(built[1]) - 44} or newer."
            todo = f"Install that Java and start with it; Java {data['java']} for one server folder: server_setup.py java FOLDER."
        if event and re.search(r"Configuration|config", why):
            todo = f"Something is missing in the settings of X ({why.split(': ', 1)[-1][:160]}). " + todo
        fill = lambda s: re.sub(r"\bE\b", event, re.sub(r"\bX\b", lambda _: name or "another plugin", s))      # noqa: E731, B023
        what = f"{fill(meaning)} First: {line.strip()[:200]}"
        what += f" In: {entry[0].strip()[:160]}" if line is not entry[0] and "watchdog" not in title else ""
        what += f" Reason: {why[:200]}" if why and why not in line else ""
        what += f" Place: {found[0][1]}" + (f" of {found[0][0]}" if found[0][0] else "") if found else ""
        out.append(Finding(level, f"{fill(title)}, {len(hits)}x", what, fill(todo), kind, [place for _, place in found][:5]))
    for entry in mythic_kit.read_log("\n".join(lines)):
        problem = entry["problem"]
        if re.search(r"does not start: |:$", problem):
            continue                                                    # stands above, with the plugin that is missing or the Java version; or only a headline
        harmless, sure = re.search(r"nothing is broken|normal on the first start", problem), entry["file"] or problem not in entry["line"]
        where = ", ".join(x for x in (entry["file"], entry["place"]) if x)
        level = "NOTE" if harmless or not sure and not re.search(r"error|exception", problem, re.I) else "BREAKS" if sure and "Warning" not in entry["line"] else "RISK"
        out.append(Finding(level, f"{entry['plugin']}: {problem}", (f"In {where}. " if where else "") + f"First: {entry['line'][:200]}", "" if harmless else "Correct that place, then restart." if sure else "Read the lines around it in the log.", "Mythic"))
    for entry in list(unknown.values())[:OFTEN]:
        found, why = frames(entry), why_of(entry[1:])
        out.append(Finding("RISK", f"Error: {entry[0].strip()[:140]}", (f"Reason: {why[:200]} " if why else "") + (f"Place: {found[0][1]}" if found else ""), f"Look at {', '.join(plugins_in(found)[:2])} first." if found else "Not in the table of this tool. Read the lines around it in the log.", "Unknown error", [place for _, place in found][:5]))
    if len(unknown) > OFTEN:
        out.append(Finding("RISK", f"{len(unknown) - OFTEN} more different errors", "Repair the first ones; the rest is often a consequence.", "", "Unknown error"))
    return out


def describe(path: Path) -> dict:
    """What a jar says about itself."""
    out = {"file": path, "name": "", "version": "", "needs": [], "api": "", "java": 0, "wrong": "", "names": []}
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            info = next((n for n in ("paper-plugin.yml", "plugin.yml") if n in names), None)
            if not info:
                mod = next((k for k, f in (("Fabric", "fabric.mod.json"), ("NeoForge", "META-INF/neoforge.mods.toml"), ("Forge", "META-INF/mods.toml")) if f in names), None)
                out["wrong"] = f"is a {mod} mod, not a plugin" if mod else "is no server plugin (it has no plugin.yml)"
                return out
            y = read_yaml(z.read(info).decode("utf-8", "replace"))
            old = read_yaml(z.read("plugin.yml").decode("utf-8", "replace")) if "plugin.yml" in names else {}
            text = lambda k: v if isinstance(v := y.get(k, ""), str) else ""                          # noqa: E731
            depend = y.get("depend", [])
            needs = depend if isinstance(depend, list) else [depend] if depend else []
            servers = {k.split("/")[2] for k in y if k.startswith("dependencies/server/")}
            needs += [s for s in servers if y.get(f"dependencies/server/{s}/required", "true") != "false"]
            provides = y.get("provides") or old.get("provides") or []
            out.update(name=text("name"), version=text("version"), api=text("api-version"), needs=needs, names=[text("name"), *(provides if isinstance(provides, list) else [provides])])
            for main in {text("main"), text("loader"), text("bootstrapper")}:
                cls = main.replace(".", "/") + ".class"
                if main and cls in names:
                    with z.open(cls) as f:
                        out["java"] = max(out["java"], struct.unpack(">H", f.read(8)[6:8])[0] - 44)
    except (OSError, zipfile.BadZipFile, struct.error):
        out["wrong"] = "is damaged or not a jar at all (often a web page saved under this name)"
    return out


def installed(folder: Path) -> list[dict]:
    return [describe(p) for p in sorted((folder / "plugins").glob("*.jar"))]


def newer(version: str, than: str) -> bool:
    numbers = [[int(n) for n in re.findall(r"\d+", v)[:3]] for v in (version, than)]
    return bool(numbers[0]) and numbers[0] > numbers[1]


BROAD = re.compile(r"^('?\*'?|(essentials|minecraft|minecraft\.command|bukkit|bukkit\.command|luckperms|worldedit|worldguard|coreprotect|griefprevention\.admin|authme\.admin|paper|spigot)\.\*)$", re.I)
SHARP = re.compile(r"^(essentials\.(gamemode|give|item|eco|sudo|god|fly|ban|unlimited|spawnmob)(\..*)?|minecraft\.command\.(op|deop|gamemode|give|stop|ban|execute|setblock|fill|data|kill)|luckperms\.(?!command\.info)[\w.]+|bukkit\.command\.(reload|op\..*)|coreprotect\.(rollback|restore|purge)|griefprevention\.(deleteclaims|ignoreclaims|adminclaims))$", re.I)


def luckperms_groups(folder: Path) -> dict | None:
    """{group: {"nodes": [...], "prefix": bool, "parents": [...]}} from the YAML storage, or from the newest `lp export`. None when neither can be read."""
    base, out = folder / "plugins" / "LuckPerms", {}
    files = sorted((base / "yaml-storage" / "groups").glob("*.yml"))
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        y = read_yaml(text)
        denied = set(re.findall(r"^\s*- [\"']?([^\s\"':]+)[\"']?:\s*\n\s+value: false", text, re.M))
        lists = {k: [str(x) for x in y.get(k, [])] if isinstance(y.get(k, []), list) else [] for k in ("permissions", "parents", "prefixes")}
        out[f.stem] = {"nodes": [n for n in lists["permissions"] if n not in denied], "prefix": bool(lists["prefixes"]), "parents": lists["parents"]}
    if files:
        return out
    for f in sorted(base.glob("*.json.gz"), key=lambda p: p.stat().st_mtime, reverse=True)[:1]:
        for name, group in json.loads(gzip.decompress(f.read_bytes())).get("groups", {}).items():
            nodes = [n for n in group.get("nodes", []) if n.get("value", True)]
            out[name] = {"nodes": [n["key"] for n in nodes if n.get("type") == "permission"], "prefix": any(n.get("type") == "prefix" for n in nodes), "parents": [n["key"].removeprefix("group.") for n in nodes if n.get("type") == "inheritance"]}
        return out
    return None


STAFF = re.compile(r"admin|owner|quan ?tri|chu ?sv|manager|dev", re.I)


def check_plugins(folder: Path, data: dict, java: int) -> list[Finding]:
    out, plugins = [], installed(folder)
    good = [p for p in plugins if not p["wrong"]]
    names = {n for p in good for n in p["names"]}
    for p in plugins:
        if p["wrong"]:
            out.append(Finding("BREAKS", p["file"].name, f"This file {p['wrong']}.", "Delete it and download the plugin again from its own page; for Paper, not for Fabric or Forge."))
            continue
        for need in p["needs"]:
            if need not in names:
                known = next((x for x in data["plugins"].values() if x["plugin"] == need), None)
                out.append(Finding("BREAKS", f"{p['name']} needs {need}", f"{need} is not in plugins/, so {p['name']} does not start.", f"add {need} --folder FOLDER" if known else f"Install {need}; the page of {p['name']} links to it."))
        if newer(p["api"], data["minecraft"]):
            out.append(Finding("BREAKS", f"{p['name']} is for a newer Minecraft", f"It wants {p['api']}, the server is {data['minecraft']}.", f"Take the version of {p['name']} for {data['minecraft']}."))
        if java and p["java"] > java:
            out.append(Finding("BREAKS", f"{p['name']} needs Java {p['java']}", f"The server starts with Java {java}.", f"server_setup.py java FOLDER puts Java {data['java']} into the server folder."))
    seen: dict = {}
    for p in good:
        if p["name"] in seen:
            out.append(Finding("BREAKS", f"{p['name']} is there twice", f"{seen[p['name']]} and {p['file'].name}.", "Delete the older one, keep its folder with the settings."))
        seen[p["name"]] = p["file"].name
    for job, group in data["same_job"].items():
        both = [n for n in group if n in seen]
        if len(both) > 1:
            out.append(Finding("RISK", f"Two plugins for one job: {' and '.join(both)}", f"Both do: {job}. Commands and saved data get mixed up.", "Keep one. Look first which one holds the data of the players."))
    if "Geyser-Spigot" in names and "ViaVersion" not in names:
        out.append(Finding("BREAKS", "Geyser without ViaVersion", f"Geyser speaks the newest Minecraft; a {data['minecraft']} server needs ViaVersion as translator.", "add viaversion --folder FOLDER"))
    if "Geyser-Spigot" in names and "floodgate" not in names:
        out.append(Finding("RISK", "Geyser without Floodgate", "Phone players would need a bought Java account.", "add floodgate --folder FOLDER"))
    groups = luckperms_groups(folder) if "LuckPerms" in names else None
    chat = {"EssentialsChat", "CMI", "zEssentials", "LPC", "VentureChat"} & names
    if groups and any(g["prefix"] for g in groups.values()) and not chat:
        out.append(Finding("RISK", "Ranks have a prefix, but nothing shows it in chat", "LuckPerms only stores the prefix. A chat plugin must print it.", "add essentials-chat --folder FOLDER"))
    if {"EssentialsChat", "EconomyShopGUI"} & names and "Vault" not in names:
        out.append(Finding("BREAKS", "Vault is missing", "Without it the chat does not learn the rank and the shop does not learn the money.", "add vault --folder FOLDER"))
    return out


def check_rights(folder: Path, mark: dict | None) -> list[Finding]:
    out = []
    groups = luckperms_groups(folder)
    for name, g in (groups or {}).items():
        staff = bool(STAFF.search(name))
        broad = [n for n in g["nodes"] if BROAD.match(n)]
        sharp = [n for n in g["nodes"] if SHARP.match(n)]
        if broad and (not staff or "*" in broad):
            out.append(Finding("RISK" if staff else "BREAKS", f"Group {name} has {', '.join(broad)}", "That is every command of the server or plugin, also those that destroy it." if "*" in broad else "That is every command of this plugin, also the dangerous ones.", f"lp group {name} permission unset \"{broad[0]}\" and give only the single rights they need."))
        if name == "default" and sharp:
            out.append(Finding("BREAKS", f"Every player may use {', '.join(sharp[:4])}", "The group default is everybody who joins.", f"lp group default permission unset {sharp[0]}"))
        if not staff and any(STAFF.search(p) for p in g["parents"]):
            out.append(Finding("BREAKS", f"Group {name} inherits from {', '.join(g['parents'])}", "Inheritance runs the wrong way: this group gets all rights of the team.", f"lp group {name} parent remove {g['parents'][0]}"))
    if groups is None and (folder / "plugins" / "LuckPerms").is_dir():
        out.append(Finding("NOTE", "The rights cannot be read", "LuckPerms keeps them in its own database.", "In the server window: lp export rights. Then run check again."))
    try:
        ops = json.loads((folder / "ops.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ops = []
    owner = (mark or {}).get("plan", {}).get("owner", "").lower()
    for op in ops:
        user = folder / "plugins" / "LuckPerms" / "yaml-storage" / "users" / f"{op.get('uuid')}.yml"
        parents = read_yaml(user.read_text(encoding="utf-8")).get("parents", []) if user.is_file() else []
        if op.get("name", "").lower() != owner and not any(STAFF.search(str(p)) for p in parents):
            out.append(Finding("RISK", f"{op.get('name')} is operator", "An operator can do everything: give items, change rights, stop the server. The ranks do not matter for operators.", f"deop {op.get('name')}, then a rank: lp user {op.get('name')} parent set mod. Keep op for the owner only."))
    return out


def check_settings(folder: Path, names: set[str]) -> list[Finding]:
    out = []
    files = [*folder.glob("*.yml"), *(folder / "config").glob("*.yml"), *(p for p in (folder / "plugins").rglob("*.yml") if p.stat().st_size < 400_000)]
    for f in sorted(files):
        inside = set(f.relative_to(folder).parts[:-1])
        if {"cache", "libs", "translations", "backups"} & inside or {"locales", "languages", "LanguageFiles", "messages"} & inside and not re.search(r"(^|[-_])(vi|vn|en)([-_.]|$)", f.stem, re.I):
            continue                                                    # translations nobody here uses; some plugins ship broken ones
        for number, what in yaml_problems(f.read_text(encoding="utf-8", errors="replace"))[:3]:
            out.append(Finding("BREAKS", f"{f.relative_to(folder).as_posix()}, line {number}", f"{what[0].upper()}{what[1:]}.", "Correct this line. Until then the plugin uses its default settings or does not start."))
    props = read_properties(folder)
    if not props:
        return [*out, Finding("NOTE", "No server.properties", "This is not a server folder, or it never started.", "")]
    behind_proxy = bool(re.search(r"velocity:\s*\n(?:\s+.*\n)*?\s+enabled: true", (folder / "config/paper-global.yml").read_text(encoding="utf-8"))) if (folder / "config/paper-global.yml").is_file() else False
    offline = props.get("online-mode") == "false"
    if offline and not behind_proxy and not {"AuthMe", "nLogin", "OpeNLogin", "LoginSecurity"} & names:
        out.append(Finding("BREAKS", "Offline mode without a login plugin", "Anybody can join under any name, also as admin, and take over the server.", "online-mode=true in server.properties. Only when your players have no bought accounts: add authme."))
    if ("floodgate" in names or offline) and props.get("enforce-secure-profile", "true") == "true":
        out.append(Finding("RISK", "enforce-secure-profile is on", "Bedrock and offline players cannot sign their chat, so they cannot write or join.", "enforce-secure-profile=false in server.properties"))
    if props.get("server-ip"):
        out.append(Finding("RISK", f"server-ip is {props['server-ip']}", "The server listens only on this address; with a wrong one it does not start, with 127.0.0.1 nobody else can join.", "Leave server-ip empty."))
    if props.get("enable-rcon") == "true" and len(props.get("rcon.password", "")) < 12:
        out.append(Finding("RISK", "Remote console with a short password", "Whoever guesses it controls the server.", "enable-rcon=false, or a long random password and a firewall."))
    if int(props.get("view-distance") or 10) > 12:
        out.append(Finding("NOTE", f"view-distance is {props['view-distance']}", "Work grows with the square of this number.", "8 is enough for most servers."))
    if "Geyser-Spigot" in names and (folder / "plugins/Geyser-Spigot/config.yml").is_file():
        geyser = read_yaml((folder / "plugins/Geyser-Spigot/config.yml").read_text(encoding="utf-8"))
        if "floodgate" in names and geyser.get("java/auth-type", geyser.get("remote/auth-type", "")) != "floodgate":
            out.append(Finding("BREAKS", "Geyser does not use Floodgate", "Phone players are asked for a Java account.", "auth-type: floodgate in plugins/Geyser-Spigot/config.yml"))
    heap = heap_of(folder)
    total = memory_of_machine()
    if heap and total and heap + 1024 > total:
        out.append(Finding("RISK", f"Java may take {heap} MB, the computer has {total} MB", "Java also needs about 1 GB outside this number. The system will end the server when memory runs out.", "Smaller -Xms and -Xmx in the start script."))
    return out


def read_properties(folder: Path) -> dict:
    try:
        text = (folder / "server.properties").read_text(encoding="latin-1")
    except OSError:
        return {}
    return {k.strip(): v.strip() for k, _, v in (x.partition("=") for x in text.splitlines() if "=" in x and not x.startswith("#"))}


def heap_of(folder: Path) -> int:
    for name in ("start.bat", "run.bat", "start.sh", "run.sh") if os.name == "nt" else ("start.sh", "start.bat", "run.sh", "run.bat"):   # first the one that is used here
        if (folder / name).is_file() and (m := re.search(r"-Xmx(\d+)([MmGg])", (folder / name).read_text(encoding="utf-8", errors="replace"))):
            return int(m[1]) * (1024 if m[2] in "Gg" else 1)
    return 0


def memory_of_machine() -> int:
    try:
        return int(re.search(r"MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) // 1024
    except (OSError, TypeError):
        return 0


def check(data: dict, target: Path, java: int | None = None) -> list[Finding]:
    if target.is_file():
        text = gzip.decompress(target.read_bytes()).decode("utf-8", "replace") if target.suffix == ".gz" else target.read_text(encoding="utf-8", errors="replace")
        return read_log(text)
    if not target.is_dir():
        raise Stop(f"There is nothing at {target}.", "Name the server folder or a log file.")
    names = {n for p in installed(target) for n in p["names"]}
    mark = json.loads((target / MARK).read_text(encoding="utf-8")) if (target / MARK).is_file() else None
    out = [*check_plugins(target, data, java_version(java_for(target, data["java"])) if java is None else java), *check_rights(target, mark), *check_settings(target, names)]
    log = target / "logs" / "latest.log"
    if log.is_file():
        out += read_log(log.read_text(encoding="utf-8", errors="replace"))
    return sorted(out, key=lambda f: ("BREAKS", "RISK", "NOTE").index(f.level))


def show(findings: list[Finding]) -> int:
    for f in findings:
        say(f"{f.level}: {f.title}\n    {f.what}" + (f"\n    Do: {f.todo}" if f.todo else ""))
    bad = sum(f.level == "BREAKS" for f in findings)
    say(f"\n{bad} that break something, {sum(f.level == 'RISK' for f in findings)} risks, {sum(f.level == 'NOTE' for f in findings)} notes." if findings else "Nothing wrong found.")
    return 1 if bad else 0


# ---------------------------------------------------------------- nobody can join
def number(value: int) -> bytes:
    out = b""
    value &= 0xFFFFFFFF
    while True:
        value, low = value >> 7, value & 0x7F
        out += bytes([low | (0x80 if value else 0)])
        if not value:
            return out


def ping(host: str, port: int, seconds: float = 5) -> dict:
    """What the game sees in its server list."""
    name = host.encode("idna") if not host.isascii() else host.encode()
    hello = number(0) + number(PROTOCOL) + number(len(name)) + name + struct.pack(">H", port) + number(1)
    with socket.create_connection((host, port), seconds) as s:
        s.settimeout(seconds)
        s.sendall(number(len(hello)) + hello + b"\x01\x00")
        stream = s.makefile("rb")

        def read() -> int:
            value = shift = 0
            while True:
                byte = stream.read(1)
                if not byte or shift > 28:
                    raise OSError("the answer is not Minecraft")
                value |= (byte[0] & 0x7F) << shift
                shift += 7
                if byte[0] < 128:
                    return value
        read()
        read()
        size = read()
        if size > 1 << 20:
            raise OSError("the answer is not Minecraft")
        try:
            return json.loads(stream.read(size))
        except ValueError:
            raise OSError("the answer is not Minecraft") from None


def address_kind(text: str) -> str:
    ip = ipaddress.ip_address(text)
    if ip in ipaddress.ip_network("100.64.0.0/10"):
        return "carrier"
    return "home" if ip.is_private or ip.is_loopback or ip.is_link_local else "public"


def join_help(data: dict, a) -> int:
    """Tests from the inside to the outside; the first BAD line is usually the reason."""
    rows: list[tuple[str, str, str]] = []
    folder = Path(a.folder).expanduser().resolve() if a.folder else None
    props = read_properties(folder) if folder else {}
    port = a.port or int(props.get("server-port") or 25565)
    names = {n for p in installed(folder) for n in p["names"]} if folder and (folder / "plugins").is_dir() else set()
    here = None
    try:
        here = ping("127.0.0.1", port)
        rows.append(("ok", f"The server runs on this computer: {here['version']['name']}, {here['players']['online']} of {here['players']['max']} players.", ""))
    except OSError as e:
        rows.append(("BAD" if folder else "ask", f"No server answers on this computer at port {port} ({e}).", "Start it and wait for the line Done. If it runs, look at server-port." if folder else "If the server is on another machine, run this there too."))
    if props.get("server-ip") and props["server-ip"] != "0.0.0.0":
        rows.append(("BAD", f"server-ip is set to {props['server-ip']}.", "Leave it empty in server.properties and restart."))
    if props.get("white-list") == "true":
        try:
            listed = [x["name"] for x in json.loads((folder / "whitelist.json").read_text(encoding="utf-8"))]
        except (OSError, ValueError):
            listed = []
        rows.append(("ask", f"The whitelist is on: only {', '.join(listed) or 'nobody'} may join.", "whitelist add NAME in the server window."))
    version = (here or {}).get("version", {}).get("name", data["minecraft"])
    if not here and not folder:
        pass                                                            # the server is elsewhere: nothing to say about its version from here
    elif here and here["version"].get("protocol") != PROTOCOL:
        rows.append(("ask", f"The server says version {version}, not {data['minecraft']}.", "Players choose exactly this version in their launcher."))
    elif "ViaVersion" in names:
        rows.append(("ok", f"Players need Minecraft {data['minecraft']} or newer (ViaVersion is installed)." + ("" if "ViaBackwards" in names else " Older ones do not work."), ""))
    else:
        rows.append(("ask", f"Players need exactly Minecraft {data['minecraft']}. The newest version in the launcher is another one.", "They make an installation with this version, or you add viaversion."))
    if "Geyser-Spigot" in names:
        with socket.socket() as s:
            s.settimeout(2)
            open_here = s.connect_ex(("127.0.0.1", 19132)) == 0
        rows.append(("ok" if open_here else "BAD", f"Bedrock port 19132 {'answers' if open_here else 'does not answer'} on this computer (TCP).", "" if open_here else "Look for Geyser in the log. Forward 19132 for TCP and UDP."))
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))                                 # sends nothing; only shows which address this computer would use
            own = s.getsockname()[0]
        kind = address_kind(own)
        rows.append(("ok", f"Address of this computer: {own}. " + {"home": "Behind a router. Friends in the same house use this address; everybody else needs port forwarding or a tunnel.", "public": "Directly on the internet, no router to set up.", "carrier": "Inside the network of the provider; port forwarding does not work."}[kind], ""))
        if kind == "home" and (here or folder):
            rows.append(("ask", f"Does the router forward TCP {port} to {own}?" + (" And TCP and UDP 19132?" if "Geyser-Spigot" in names else ""), "Router page, port forwarding (NAT, virtual server). Give this computer a fixed address first."))
    except OSError:
        rows.append(("BAD", "This computer has no network connection.", ""))
    if a.router_ip:
        kind = address_kind(a.router_ip)
        rows.append(("ok", "The router has a public address.", "") if kind == "public" else ("BAD", f"The router's internet address {a.router_ip} is not public: " + ("the provider shares one address among many customers (carrier NAT)." if kind == "carrier" else "a second router stands in front of it, or the provider uses carrier NAT."), "Ask the provider for a public IPv4 address, or use a tunnel, or rent a server. Port forwarding alone cannot work."))
    elif here or folder:
        rows.append(("ask", "Which internet address (WAN IP) does the router page show?", "Run again with --router-ip ADDRESS. If it starts with 100.64 to 100.127, 10., 172.16 to 172.31 or 192.168., forwarding cannot work."))
    if a.address:
        host, _, given = a.address.rpartition(":") if a.address.count(":") == 1 else (a.address, "", "")
        outside = int(given) if given.isdigit() else 25565
        try:
            ip = socket.getaddrinfo(host, outside, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
            if address_kind(ip) != "public":
                rows.append(("BAD", f"{host} is {ip}, an address that works only inside one house.", "Give friends the public address."))
            try:
                far = ping(host, outside)
                rows.append(("ok", f"{a.address} answers from here: {far['version']['name']}, {far['players']['online']} of {far['players']['max']}.", ""))
            except OSError as e:
                rows.append(("BAD", f"{a.address} ({ip}) does not answer from here: {e}.", "Refused: the port is not forwarded or the server is off. Timed out: firewall, provider or carrier NAT. From inside the same house many routers cannot reach their own address, so also let a friend try, or a phone without Wi-Fi."))
        except OSError:
            rows.append(("BAD", f"The name {host} does not exist.", "Check the spelling; a new domain needs an A record and up to a day."))
    if here or folder:
        rows.append(firewall(port))
    for level, what, todo in rows:
        say(f"{level.upper().ljust(3)} {what}" + (f"\n      Do: {todo}" if todo else ""))
    bad = [r for r in rows if r[0] == "BAD"]
    say(f"\nMost likely reason: {bad[0][1]}" if bad else "\nNothing wrong on this side. Go through the ASK lines with the user, then let one friend send the exact words of the error.")
    return 1 if bad else 0


def firewall(port: int) -> tuple[str, str, str]:
    """Only looks. Rules are changed by the user or after a yes."""
    if platform.system() == "Linux" and shutil.which("ufw"):
        run = subprocess.run(["ufw", "status"], capture_output=True, text=True)
        if "Status: active" in run.stdout:
            return ("ok", f"The firewall ufw lets port {port} through.", "") if re.search(rf"^{port}(/tcp)?\s+ALLOW", run.stdout, re.M) else ("BAD", f"The firewall ufw has no rule for port {port}.", f"sudo ufw allow {port}/tcp")
        if "Status: inactive" in run.stdout:
            return ("ok", "The firewall ufw is off. A rented server may have another one on the provider's web page.", "")
    if platform.system() == "Windows":
        return ("ask", "Did Windows ask whether Java may use the network?", "Windows Security, Firewall, Allow an app: tick Java for private and public networks.")
    return ("ask", f"Is a firewall on? On a rented server also look at the provider's web page. TCP {port} must be open.", "")


# ---------------------------------------------------------------- command line
def main(argv: list[str] | None = None) -> int:
    top = argparse.ArgumentParser(prog="server_setup.py", description="Ready-made plugins for a Paper server: chosen, downloaded, checked, configured.")
    sub = top.add_subparsers(dest="do", required=True)

    def wish(p) -> None:
        p.add_argument("words", nargs="*", help="the wish in plain words, English or Vietnamese")
        p.add_argument("--kind", help="survival, smp, skyblock, lobby, rpg, boxpvp, creative")
        p.add_argument("--players", type=int)
        p.add_argument("--memory", type=int, help="GB of the computer or hosting plan")
        p.add_argument("--heap", type=int, help="MB for Java, instead of the calculated value")
        p.add_argument("--bedrock", action="store_true", help="phone and console players")
        p.add_argument("--offline", action="store_true", help="players without a bought account; read the warning")
        p.add_argument("--language", choices=("en", "vi"))
        p.add_argument("--name", help="name of the server")
        p.add_argument("--owner", help="Minecraft name of the owner; becomes operator at the first start")
        p.add_argument("--add", action="append", default=[], metavar="PLUGIN")
    p = sub.add_parser("plan", help="what would be installed; changes nothing")
    wish(p)
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("make", help="write the server folder")
    p.add_argument("folder")
    wish(p)
    p.add_argument("--store", help="folder with plugin files that were downloaded earlier")
    p.add_argument("--java", action="store_true", help="also put Java into the folder")
    p = sub.add_parser("start", help="first start on this computer only: finishes the setup, proves it, stops")
    p.add_argument("folder")
    p.add_argument("--accept-eula", action="store_true", help="only after a yes of the user")
    p.add_argument("--port", type=int, default=25565)
    p.add_argument("--heap", type=int, help="MB for this start")
    p.add_argument("--seconds", type=int, default=600, help="give up after this time")
    p.add_argument("--libraries", help="folder with libraries that Paper unpacked earlier")
    p = sub.add_parser("add", help="one more plugin")
    p.add_argument("name")
    p.add_argument("--folder", default=".")
    p.add_argument("--language", choices=("en", "vi"), help="for a server this tool did not make")
    p.add_argument("--store")
    p = sub.add_parser("check", help="explain what is wrong with a server folder or a log")
    p.add_argument("target")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("join-help", help="why can nobody join")
    p.add_argument("--folder")
    p.add_argument("--address", help="what the friends type")
    p.add_argument("--port", type=int)
    p.add_argument("--router-ip", help="internet address that the router page shows")
    p = sub.add_parser("java", help="put Java into the server folder")
    p.add_argument("folder")
    sub.add_parser("refresh", help="for maintainers: newest versions into the table")
    if sys.stdout is sys.__stdout__:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")      # a pipe on Windows has no Vietnamese letters otherwise
    a = top.parse_args(argv)
    try:
        data = table()
        if a.do == "refresh":
            return refresh()
        if a.do == "plan":
            plan = make_plan(data, a)
            say(json.dumps(plan, ensure_ascii=False, indent=1) if a.json else show_plan(data, plan))
            return 0
        if a.do == "join-help":
            return join_help(data, a)
        if a.do == "check":
            found = check(data, Path(a.target).expanduser().resolve())
            if a.json:
                say(json.dumps([vars(f) for f in found], ensure_ascii=False, indent=1))
                return 1 if any(f.level == "BREAKS" for f in found) else 0
            return show(found)
        folder = Path(a.folder).expanduser().resolve()
        store = Path(a.store).expanduser().resolve() if getattr(a, "store", None) else None
        if a.do == "java":
            get_java(folder, data["java"])
            say(f"Java {java_version(java_for(folder))} is in {folder / 'java'}.")
            return 0
        if a.do == "add":
            return add(data, folder, a.name, store, a.language)
        if a.do == "start":
            return start(data, folder, a)
        plan = make_plan(data, a)
        make(data, plan, folder, store, a.java)
        say(show_plan(data, plan))
        say(f"\nThe server is in {folder}. Next: start {folder} --accept-eula, after the user accepted the Minecraft EULA.")
        return 0
    except Stop as e:
        say(e.what + (f"\nWhat to do: {e.todo}" if e.todo else ""))
        return 2
    except KeyboardInterrupt:
        say("Stopped.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
