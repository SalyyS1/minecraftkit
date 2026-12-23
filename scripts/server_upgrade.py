#!/usr/bin/env python3
"""A whole server folder to a newer Minecraft, the careful way. People use it through server_setup.py:

    server_setup.py upgrade FOLDER --to 26.3                  only looks: plugins, packs, world, disk; what fits and what is missing
    server_setup.py upgrade FOLDER --to 26.3 --accept-eula    tries it on a copy, on another port, with a test player inside; says what worked
    server_setup.py upgrade FOLDER --to 26.3 --swap           after a yes of the owner: the real server; the old folder stays beside it
    server_setup.py upgrade FOLDER --back                     the old folder takes its place again

The server that people play on is not touched before --swap, and then its old folder is only renamed. Going back means going back
to that moment: a world that a newer Minecraft has saved cannot be opened by an older one.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import socket
import struct
import time
import urllib.request
from pathlib import Path

import mc_versions
import server_setup as setup
from server_setup import Stop, say

REPORT = "upgrade.json"                                                 # in the copy: what the trial found
AGAIN = {"logs", "cache", "libraries", "versions", "crash-reports", "debug", "first-start.log", "java-new"}      # at the top of the folder: the server writes these again
ALWAYS = {".paper-remapped", "session.lock"}
PLAYER = "MCKitTest"
# Programs that would answer twice while the real server is still running: file, what stands there, what the copy gets.
QUIET = (("plugins/DiscordSRV/config.yml", r"(?m)^BotToken:.*$", 'BotToken: "BOTTOKEN"'), ("plugins/Geyser-Spigot/config.yml", r"\bport: 19132\b", "port: 19142"), ("plugins/Geyser-Spigot/config.yml", r"(?m)^( +address: *)[\"']?0\.0\.0\.0[\"']?", r"\g<1>127.0.0.1"), ("plugins/BlueMap/webserver.conf", r"(?m)^port: *\d+", "port: 18100"),
         ("plugins/Plan/config.yml", r"(?m)^( +)Port: 8804\b", r"\1Port: 18804"), ("plugins/voicechat/voicechat-server.properties", r"(?m)^port=.*$", "port=-1"), ("plugins/Votifier/config.yml", r"(?m)^port: *\d+", "port: 18192"),
         ("config/paper-global.yml", r"(?m)^(  velocity:\n(?: {4}.*\n)*? {4}enabled: )true", r"\1false"), ("spigot.yml", r"(?m)^(  bungeecord: )true", r"\1false"))


def words(vi: bool, english: str, vietnamese: str) -> str:
    return vietnamese if vi else english


def jars_of(folder: Path) -> list[Path]:
    return [*sorted((folder / "plugins").glob("*.jar")), *sorted((folder / "plugins" / "BentoBox" / "addons").glob("*.jar"))]


def left_out(top: bool, name: str) -> bool:
    return name in ALWAYS or top and (name in AGAIN or name.endswith((".tar.gz", ".zip", ".hprof")))


def size_of(folder: Path) -> int:
    """Bytes that a copy needs."""
    total = 0
    for place, folders, files in os.walk(folder):
        top = Path(place) == folder
        folders[:] = [d for d in folders if not left_out(top, d)]
        for name in files:
            if not left_out(top, name):
                try:
                    total += os.path.getsize(os.path.join(place, name))
                except OSError:
                    pass
    return total


def chunks(folder: Path) -> int:
    """How many pieces of land all worlds of a server hold together: the entries in the heads of the region files."""
    total = 0
    for file in folder.glob("*/**/region/*.mca"):
        with file.open("rb") as f:
            head = f.read(4096)
        total += sum(x != 0 for x in struct.unpack(f">{len(head) // 4}I", head[:len(head) // 4 * 4]))
    return total


def players(folder: Path) -> int:
    return len({f.name for sub in ("*/playerdata/*.dat", "*/players/data/*.dat") for f in folder.glob(sub)})


def packs_of(folder: Path) -> list[Path]:
    place = folder / setup.read_properties(folder).get("level-name", "world") / "datapacks"
    return sorted(p for p in place.iterdir() if p.suffix == ".zip" or p.name not in ("bukkit", "paper") and (p / "pack.mcmeta").is_file()) if place.is_dir() else []


def running(folder: Path) -> bool:
    """Does a server have this world open? It locks a file; and it answers at its port."""
    level = folder / setup.read_properties(folder).get("level-name", "world")
    try:
        import fcntl
        with (level / "session.lock").open("r+b") as f:
            fcntl.lockf(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.lockf(f, fcntl.LOCK_UN)
            return False
    except ImportError:                                                 # Windows: a locked file cannot be written
        try:
            with (level / "session.lock").open("r+b") as f:
                f.read(1)
            return False
        except PermissionError:
            return True
        except OSError:
            return False
    except (BlockingIOError, PermissionError):
        return True
    except OSError:
        return False


def shared_databases(folder: Path) -> list[str]:
    """Plugins that keep their data in a database outside the folder: a copy would write into the data of the real server."""
    signs = (("LuckPerms", "plugins/LuckPerms/config.yml", r"(?mi)^storage-method: *['\"]?(mysql|mariadb|postgresql|mongodb)"), ("CoreProtect", "plugins/CoreProtect/config.yml", r"(?mi)^use-mysql: *true"),
             ("AuthMe", "plugins/AuthMe/config.yml", r"(?mi)^\s+backend: *['\"]?(mysql|mariadb|postgresql)"), ("QuickShop-Hikari", "plugins/QuickShop-Hikari/config.yml", r"(?mi)^  mysql: *true"),
             ("Plan", "plugins/Plan/config.yml", r"(?mi)^\s+Type: *['\"]?mysql"), ("SkinsRestorer", "plugins/SkinsRestorer/config.yml", r"(?mis)^database:.{0,400}?enabled: *true"), ("Towny", "plugins/Towny/settings/database.yml", r"(?mi)database_(load|save): *['\"]?mysql"))
    return [name for name, file, sign in signs if (folder / file).is_file() and re.search(sign, (folder / file).read_text(encoding="utf-8", errors="replace"))]


# ---------------------------------------------------------------- looking
def ask_modrinth(files: list[Path], to: str) -> dict[str, dict]:
    """{sha512: file for that Minecraft} for plugins that are not in our table; empty without an answer."""
    hashes = {hashlib.sha512(f.read_bytes()).hexdigest(): f for f in files}
    if not hashes:
        return {}
    body = json.dumps({"hashes": list(hashes), "algorithm": "sha512", "loaders": ["paper", "spigot", "bukkit"], "game_versions": [to]}).encode()
    request = urllib.request.Request("https://api.modrinth.com/v2/version_files/update", data=body, headers={**setup.AGENT, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=20) as r:
            found = json.load(r)
    except (OSError, ValueError):
        return {}
    out = {}
    for old, version in found.items():
        f = next((f for f in version["files"] if f["primary"]), version["files"][0])
        out[old] = {"version": version["version_number"], "file": Path(f["filename"]).name.replace(" ", "-"), "size": f["size"], "url": f["url"], "hash": "sha512:" + f["hashes"]["sha512"]}
    return out


def plugins_for(folder: Path, to: str) -> list[dict]:
    """One line per plugin file: what is there, what this Minecraft needs, where that comes from."""
    raw, data, out, unknown = setup.raw_table(), setup.table(to), [], []
    for jar in jars_of(folder):
        info, digest = setup.describe(jar), {k: hashlib.new(k, jar.read_bytes()).hexdigest() for k in ("sha256", "sha512")}
        line = {"file": jar.relative_to(folder).as_posix(), "name": info["name"] or jar.stem, "have": info["version"], "state": "old", "get": None}
        ident = next((i for i, p in raw["plugins"].items() if p["plugin"] == info["name"]), None)
        out.append(line)
        if ident in data["plugins"]:
            p = data["plugins"][ident]
            same = any(p["hash"] == f"{k}:{v}" for k, v in digest.items())
            line.update(id=ident, state="fits" if same else "new", get=None if same else {k: p[k] for k in ("version", "file", "size", "url", "hash")}, near=p.get("near", False))
        elif ident:
            line.update(id=ident, state="none", have_for=[v for f in raw["plugins"][ident]["files"] for v in f["for"]])
        elif not info["wrong"]:
            unknown.append((line, jar, digest["sha512"]))
    found = ask_modrinth([jar for _, jar, _ in unknown], to)
    for line, _, digest in unknown:
        if digest in found:
            same = found[digest]["hash"] == f"sha512:{digest}"
            line.update(state="fits" if same else "new", get=None if same else found[digest], asked=True)
    return out


def look(folder: Path, to: str) -> dict:
    raw, now = setup.raw_table(), setup.minecraft_of(folder)
    if not now:
        raise Stop(f"{folder} does not say which Minecraft it runs.", "Name the folder of a server that has run at least once.")
    if to not in raw["versions"]:
        raise Stop(f"This tool brings servers to {', '.join(raw['versions'])}, not to {to}.")
    if mc_versions.order(to) <= mc_versions.order(now):
        raise Stop(f"The server runs {now} already; {to} is not newer.", "Going back to an older Minecraft is not possible with the same world. A copy from before the last upgrade: upgrade FOLDER --back")
    found = mc_versions.of_folder(folder) or {}
    data, packs = setup.table(to), []
    for pack in packs_of(folder):
        made = mc_versions.of_pack(pack) or {}
        packs.append({"file": pack.relative_to(folder).as_posix(), "made_for": made.get("version"), "fits": to in made.get("fits", [])})
    props, java = setup.read_properties(folder), setup.java_for(folder, data["java"])
    return {"from": now, "to": to, "software": found.get("software") or "paper", "state": data["state"], "folder": str(folder), "plugins": plugins_for(folder, to), "packs": packs, "resource_pack": props.get("resource-pack", ""),
            "java": data["java"], "java_here": setup.java_version(java), "size": size_of(folder), "free": shutil.disk_usage(folder).free, "chunks": chunks(folder), "players": players(folder),
            "databases": shared_databases(folder), "running": running(folder), "rebuilt": mc_versions.order(now) < (26, 1) <= mc_versions.order(to), "ours": (folder / setup.MARK).is_file()}


def show(found: dict, vi: bool) -> str:
    """The whole look in plain words."""
    to, rows = found["to"], []
    says = {"fits": words(vi, "stays, it is for both", "giữ nguyên, chạy được cả hai bản"), "none": words(vi, f"no file for {to} yet; the trial shows whether the old one runs", f"chưa có bản cho {to}; lần chạy thử sẽ cho biết bản cũ còn chạy không"),
            "old": words(vi, "not found at Modrinth; look at its own page, the trial shows whether it runs", "không thấy trên Modrinth; xem trang của tác giả, lần chạy thử sẽ cho biết có chạy không")}
    for p in found["plugins"]:
        rows.append((p["name"], p["have"], p["get"]["version"] if p["get"] else "", says.get(p["state"], words(vi, "new file", "thay bản mới") + (words(vi, " (from Modrinth)", " (từ Modrinth)") if p.get("asked") else "") + (words(vi, f", its author has not confirmed {to}", f", tác giả chưa xác nhận {to}") if p.get("near") else ""))))
    head = (words(vi, "Plugin", "Plugin"), words(vi, "now", "đang có"), f"{to}", words(vi, "what happens", "sẽ làm gì"))
    wide = [max(len(str(r[i])) for r in [head, *rows]) for i in range(4)]
    out = [words(vi, f"From Minecraft {found['from']} to {to}. Nothing was changed yet.", f"Từ Minecraft {found['from']} lên {to}. Chưa có gì bị thay đổi."), ""]
    if rows:
        out += ["  ".join(str(c).ljust(w) for c, w in zip(r, wide)).rstrip() for r in (head, tuple("-" * w for w in wide), *rows)] + [""]
    good = lambda text: out.append("- " + text)                         # noqa: E731
    for p in found["packs"]:
        good(words(vi, f"Data pack {Path(p['file']).name}: ", f"Data pack {Path(p['file']).name}: ") + (words(vi, "fits", "dùng được luôn") if p["fits"] else words(vi, f"made for {p['made_for'] or 'an unknown version'}, it is translated for {to} in the copy", f"làm cho bản {p['made_for'] or 'không rõ'}, sẽ được chuyển sang {to} trong bản sao")))
    if found["resource_pack"]:
        good(words(vi, f"The players get a resource pack from {found['resource_pack'].split('/')[2] if '//' in found['resource_pack'] else 'a link'}. It has to be made for {to} too: for a pack of this kit  mckit.py version {to}, for others  pack_port.py look PACK --mc {to}. An old one with shaders switches off every pack of the player.",
                   f"Người chơi đang nhận resource pack từ {found['resource_pack'].split('/')[2] if '//' in found['resource_pack'] else 'một đường link'}. Gói này cũng phải làm lại cho {to}: gói của bộ công cụ này thì  mckit.py version {to}, gói khác thì  pack_port.py look PACK --mc {to}. Gói cũ có shader sẽ làm máy người chơi tắt hết các gói."))
    if found["rebuilt"]:
        good(words(vi, "The world is moved into new folders at the first start. Afterwards it can never go back to the old version; that is why the old folder stays untouched.", "Lần chạy đầu, thế giới sẽ được xếp sang thư mục kiểu mới và không bao giờ quay về bản cũ được nữa; vì vậy thư mục cũ được giữ nguyên."))
    if found["software"] not in ("paper", "spigot", "craftbukkit"):
        good(words(vi, f"This server runs {found['software'].capitalize()}. Paper takes its place; settings that only {found['software'].capitalize()} has stop working.", f"Server này đang dùng {found['software'].capitalize()}. Bản mới sẽ là Paper; những cài đặt chỉ {found['software'].capitalize()} mới có sẽ không còn tác dụng."))
    if found["state"] == "trial":
        good(words(vi, f"Paper for {to} is only for trying. Do not swap a server that people play on.", f"Paper cho {to} mới chỉ để thử. Đừng chuyển server đang có người chơi sang bản này."))
    if found["databases"]:
        good(words(vi, f"{', '.join(found['databases'])}: the data lies in a database outside the folder. Save that database first (dump), because the copy would write into it.", f"{', '.join(found['databases'])}: dữ liệu nằm trong cơ sở dữ liệu bên ngoài thư mục. Hãy sao lưu (dump) trước, vì bản sao sẽ ghi vào đó."))
    if found["java_here"] < found["java"]:
        good(words(vi, f"Java {found['java']} is needed, found {found['java_here'] or 'none'}. The copy gets its own.", f"Cần Java {found['java']}, máy đang có {found['java_here'] or 'chưa có'}. Bản sao sẽ được tải Java riêng."))
    need = found["size"] + (700 << 20)
    good(words(vi, f"{found['chunks']} pieces of land, {found['players']} players with saved things, {found['size'] / 1e9:.1f} GB to copy, {found['free'] / 1e9:.1f} GB free: " + ("enough." if found["free"] > 2 * need else "enough for the trial, not for the swap." if found["free"] > need else "NOT ENOUGH, make room first."),
               f"{found['chunks']} mảnh đất, {found['players']} người chơi có đồ đã lưu, cần chép {found['size'] / 1e9:.1f} GB, máy còn trống {found['free'] / 1e9:.1f} GB: " + ("đủ." if found["free"] > 2 * need else "đủ để chạy thử, chưa đủ để chuyển thật." if found["free"] > need else "KHÔNG ĐỦ, hãy dọn bớt trước.")))
    return "\n".join(out)


# ---------------------------------------------------------------- changing a copy
def copy_server(folder: Path, target: Path) -> None:
    def leave(place: str, names: list[str]) -> set[str]:
        return {n for n in names if left_out(Path(place) == folder, n)}
    try:
        shutil.copytree(folder, target, ignore=leave, symlinks=True)
    except shutil.Error as e:                                           # files that vanished or were locked while the server went on
        gone = [x for x in e.args[0] if "session.lock" not in x[0]]
        if any(not re.search(r"\.(tmp|temp|lock|db-(journal|wal|shm))$", x[0]) for x in gone):
            raise Stop(f"{len(gone)} files could not be copied, the first is {gone[0][0]}: {gone[0][2]}", "Stop the server for the time of the copy, then run the same command again.") from None


def jar_name(folder: Path) -> str:
    """The name of the server file in the start script of the owner, so that the script still works afterwards."""
    for script in ("start.sh", "start.bat", "run.sh", "run.bat", "start.command"):
        file = folder / script
        if file.is_file() and (m := re.search(r"-jar\s+[\"']?([\w.+-]+\.jar)", file.read_text(encoding="utf-8", errors="replace"))):
            return m[1]
    return "paper.jar"


def translate_packs(folder: Path, found: dict) -> list[dict]:
    """The data packs of the world in the form of the new version. The copy only."""
    import pack_port
    out = []
    for p in found["packs"]:
        path = folder / p["file"]
        if p["fits"] or not path.exists():
            out.append({**p, "done": "fits", "says": []})
            continue
        try:
            files, rules = pack_port.port(pack_port.read(path), "data", found["to"])
        except (ValueError, KeyError, OSError) as e:                    # PortError is a ValueError
            out.append({**p, "done": "no", "says": [str(getattr(e, "problem", e))[:200]]})
            continue
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
        if p["file"].endswith(".zip"):
            pack_port.write(files, path)
        else:
            for name, body in files.items():
                (path / name).parent.mkdir(parents=True, exist_ok=True)
                (path / name).write_bytes(body)
        out.append({**p, "done": "yes", "says": [f"{o['problem']} {o['do']}" for o in rules.open[:3]]})
    return out


def change(folder: Path, found: dict, store: Path | None) -> dict:
    """Server file, plugins, packs and start files of the new version into this folder. Returns what was done."""
    data, jar = setup.table(found["to"]), jar_name(folder)
    setup.fetch(data["paper"], folder / jar, store)
    for p in found["plugins"]:
        if p["get"]:
            old = folder / p["file"]
            setup.fetch(p["get"], old.with_name(p["get"]["file"]), store)
            if old.name != p["get"]["file"]:
                old.unlink(missing_ok=True)
    packs = translate_packs(folder, found)
    file = folder / "server.properties"
    if file.is_file() and "white-list" not in setup.read_properties(folder):
        with file.open("a", encoding="latin-1") as f:                   # since 26.3 a missing line means: nobody may join
            f.write("white-list=false\n")
    if (folder / "java").is_dir() and setup.java_version(setup.java_for(folder)) < found["java"]:
        shutil.rmtree(folder / "java")
    if setup.java_version(setup.java_for(folder, found["java"])) < found["java"]:
        say(f"Getting Java {found['java']} ...")
        setup.get_java(folder, found["java"])
    if (folder / setup.MARK).is_file():
        mark = json.loads((folder / setup.MARK).read_text(encoding="utf-8"))
        mark["plan"].update(minecraft=found["to"], heap_mb=setup.heap_of(folder) or mark["plan"]["heap_mb"])
        for name, text in setup.start_scripts(mark["plan"], found["java"]).items():
            (folder / name).write_bytes(text.encode("utf-8"))
            if not name.endswith(".bat"):
                (folder / name).chmod(0o755)
        setup.write(folder / setup.MARK, json.dumps(mark, ensure_ascii=False, indent=1) + "\n")
    return {"jar": jar, "packs": packs}


def hush(folder: Path) -> None:
    """The copy may not speak for the real server: no Discord, no second port, no proxy. And the test player has no account."""
    for file, old, new in QUIET:
        path = folder / file
        if path.is_file():
            path.write_text(re.sub(old, new, path.read_text(encoding="utf-8", errors="surrogateescape")), encoding="utf-8", errors="surrogateescape")
    change_properties(folder, {"online-mode": "false", "white-list": "false", "enforce-whitelist": "false", "enforce-secure-profile": "false", "enable-rcon": "false", "enable-query": "false", "management-server-enabled": "false", "require-resource-pack": "false", "server-ip": ""})


def change_properties(folder: Path, values: dict[str, str]) -> None:
    file = folder / "server.properties"
    lines = file.read_text(encoding="latin-1").splitlines() if file.is_file() else []
    lines = [x for x in lines if x.split("=", 1)[0].strip() not in values] + [f"{k}={v}" for k, v in values.items()]
    file.write_text("\n".join(lines) + "\n", encoding="latin-1")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ---------------------------------------------------------------- the trial
def run(folder: Path, jar: str, found: dict, a, player: bool) -> dict:
    """One start of this folder on this computer only. What came up, what complained, whether somebody can join."""
    java, port, began = setup.java_for(folder, found["java"]), free_port(), time.time()
    server = setup.Server(folder, java, found["heap"], port, [f"-DbundlerRepoDir={a.libraries}"] if a.libraries else [], jar)
    out: dict = {"seconds": 0, "started": False, "joined": None, "why": "", "packs": []}
    try:
        out["started"] = bool(server.wait(r"Done \([\d.]+s\)!", a.seconds))
        out["seconds"] = round(time.time() - began)
        if out["started"]:
            time.sleep(2)
            server.type("datapack list enabled")
            listed = server.wait(r"data pack\(?s?\)? enabled: (.*)", 10)
            out["packs"] = re.findall(r"\[([^\]]+?) \((?:world|server)\)\]", listed[1]) if listed else []
            if player:
                out.update(visit(port, found["to"]))
            server.type("save-all flush")
            server.wait(r"Saved the game", 120)
    finally:
        out["clean"] = server.stop()
    log, reports = setup.split_reports(server.lines)
    entries = [x for x in (setup.split_log(line) for line in log) if x]
    end = next((i for i, (_, t) in enumerate(entries) if t.startswith(("Stopping server", "Stopping the server"))), len(entries))
    out["missing"] = setup.not_enabled([p["name"] for p in found["plugins"]], [t for _, t in entries[:end]])
    findings = [f for f in setup.read_log("\n".join(server.lines), setup.table(found["to"])) if f.level != "NOTE" and "BIND TO PORT" not in f.kind]
    out["findings"] = [vars(f) for f in findings]
    out["last"] = (entries[:end] or [("", "nothing")])[-1][1][:200]
    out["stood_still"] = len(reports)
    return out


def visit(port: int, version: str) -> dict:
    """A player without a window goes in, stands for some seconds and is asked how he is."""
    import test_player
    if not (Path(test_player.__file__).resolve().parent.parent / "data" / f"packets-{version}.json").is_file():
        return {"joined": None, "why": f"no test player for {version}"}
    try:
        with test_player.join(PLAYER, f"127.0.0.1:{port}", version=version, seconds=60) as player:
            time.sleep(6)
            place = [round(x) for x in player.place] if player.place else []
            if player.over:
                return {"joined": False, "why": str(player.over)[:200]}
            return {"joined": True, "place": place, "health": player.health, "why": ""}
    except (ValueError, OSError) as e:
        return {"joined": False, "why": str(e)[:200]}


def judge(before: dict, folder: Path, result: dict, done: dict, vi: bool) -> list[tuple[bool, str]]:
    """The answers to the questions of the owner: does it run, can people join, is everything still there?"""
    to, land, people = before["to"], chunks(folder), players(folder)
    out = [(result["started"], words(vi, f"It starts with {to}, in {result['seconds']} seconds." if result["started"] else f"It does not start with {to}. The last line was: {result['last']}", f"Chạy được với {to}, khởi động mất {result['seconds']} giây." if result["started"] else f"Không khởi động được với {to}. Dòng cuối cùng: {result['last']}"))]
    if not result["started"]:
        return out
    if result["joined"] is not None:
        out.append((result["joined"], words(vi, f"A test player joined and stands at {' '.join(map(str, result.get('place', [])))}." if result["joined"] else f"The test player could not join: {result['why']}", f"Người chơi thử đã vào được, đang đứng ở {' '.join(map(str, result.get('place', [])))}." if result["joined"] else f"Người chơi thử không vào được: {result['why']}")))
    out.append((land >= before["chunks"], words(vi, f"The world is complete: {land} pieces of land, before {before['chunks']}." if land >= before["chunks"] else f"LAND IS MISSING: {land} pieces, before {before['chunks']}.", f"Thế giới còn nguyên: {land} mảnh đất, trước đó {before['chunks']}." if land >= before["chunks"] else f"BỊ MẤT ĐẤT: còn {land} mảnh, trước đó {before['chunks']}.")))
    if before["players"]:
        kept = people >= before["players"]
        out.append((kept, words(vi, f"The things of {before['players']} players are there." if kept else f"Saved players: {people}, before {before['players']}.", f"Đồ của {before['players']} người chơi vẫn còn." if kept else f"Người chơi đã lưu: {people}, trước đó {before['players']}.")))
    count = len(before["plugins"])
    if count:
        lost = result["missing"]
        out.append((not lost, words(vi, f"{count - len(lost)} of {count} plugins work" + (f"; these do not: {', '.join(lost)}." if lost else "."), f"{count - len(lost)}/{count} plugin hoạt động" + (f"; không chạy: {', '.join(lost)}." if lost else "."))))
    for p in done["packs"]:
        name = Path(p["file"]).name
        on = any(name == x.removeprefix("file/") for x in result["packs"])
        out.append((on and p["done"] != "no", words(vi, f"Data pack {name}: " + ("translated and loaded" if on and p["done"] == "yes" else "loaded" if on else "NOT loaded") + (f". {' '.join(p['says'])}" if p["says"] else "."), f"Data pack {name}: " + ("đã chuyển và chạy được" if on and p["done"] == "yes" else "chạy được" if on else "KHÔNG chạy") + (f". {' '.join(p['says'])}" if p["says"] else "."))))
    return out


def tell(checks: list[tuple[bool, str]], findings: list[dict], vi: bool) -> bool:
    for ok, text in checks:
        say(f"  {'ok ' if ok else 'BAD'} {text}")
    for f in findings[:8]:
        say(f"      {f['title']}: {f['what'][:300]}" + (f"\n        {'Cách sửa' if vi else 'Do'}: {f['todo']}" if f["todo"] else ""))
    return all(ok for ok, _ in checks)


def places(folder: Path, to: str) -> tuple[Path, Path]:
    return folder.with_name(f"{folder.name}-trial-{to}"), folder.with_name(f"{folder.name}-before-{to}")


def room(found: dict, times: int) -> None:
    need = times * (found["size"] + (700 << 20))
    if found["free"] < need:
        raise Stop(f"Not enough room: {need / 1e9:.1f} GB are needed for the copy, {found['free'] / 1e9:.1f} GB are free.", "Delete old backups and logs, or do it on a bigger disk.")


def memory(folder: Path, a) -> int:
    """Asked before anything is copied or renamed."""
    return setup.room_for(a.heap or setup.heap_of(folder) or 2048, bool(a.heap))


def trial(folder: Path, found: dict, a, vi: bool) -> int:
    copy, _ = places(folder, found["to"])
    if found["databases"] and not a.database_saved:
        raise Stop(show(found, vi).splitlines()[0] + f" {', '.join(found['databases'])} keeps data in a database that the copy would share.", "Save that database first, then run the same command with --database-saved")
    room(found, 1)
    found["heap"] = memory(folder, a)
    if copy.exists():
        if not (copy / REPORT).is_file():
            raise Stop(f"{copy} is there already and was not made by this tool.", "Move it away first.")
        shutil.rmtree(copy)
    say(words(vi, f"Copying the server to {copy.name} ...", f"Đang chép server sang {copy.name} ..."))
    copy_server(folder, copy)
    setup.write(copy / REPORT, json.dumps({"ok": False, "to": found["to"]}) + "\n")
    done = change(copy, found, a.store_path)
    hush(copy)
    setup.write(copy / "eula.txt", "# Accepted by the user: https://aka.ms/MinecraftEULA\neula=true\n")
    say(words(vi, "Starting the copy; the first start of an old world takes some minutes ...", "Đang chạy thử bản sao; thế giới cũ lần đầu sẽ mất vài phút ..."))
    result = run(copy, done["jar"], found, a, True)
    checks = judge(found, copy, result, done, vi)
    ok = tell(checks, result["findings"], vi)
    setup.write(copy / REPORT, json.dumps({"ok": ok, "to": found["to"], "day": time.strftime("%Y-%m-%d"), "files": [p["file"] for p in found["plugins"]], "checks": [{"ok": o, "what": t} for o, t in checks], "result": result, "packs": done["packs"]}, ensure_ascii=False, indent=1) + "\n")
    say()
    if result["started"]:
        say(words(vi, f"The real server was not touched. Ask the owner; after a yes stop the server and run: upgrade {folder} --to {found['to']} --swap" + ("" if ok else "\nThe lines with BAD come first: take that plugin out, find another one, or wait for its author."),
                  f"Server thật chưa bị đụng tới. Hãy hỏi chủ server; đồng ý thì tắt server rồi chạy: upgrade {folder} --to {found['to']} --swap" + ("" if ok else "\nTrước đó hãy xử lý các dòng BAD: bỏ plugin đó ra, tìm plugin khác, hoặc chờ tác giả.")))
    else:
        say(words(vi, "The real server was not touched. Repair the reason above and try again.", "Server thật chưa bị đụng tới. Hãy sửa lỗi ở trên rồi thử lại."))
    return 0 if ok else 1


def swap(folder: Path, found: dict, a, vi: bool) -> int:
    copy, before = places(folder, found["to"])
    try:
        report = json.loads((copy / REPORT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Stop("There was no trial yet.", f"First: upgrade {folder} --to {found['to']} --accept-eula") from None
    if not report["ok"] and not a.anyway:
        raise Stop("The trial had problems: " + " ".join(c["what"] for c in report.get("checks", []) if not c["ok"])[:600], "Repair them and try again. When the owner accepts exactly these, add --anyway")
    if report.get("files") != [p["file"] for p in found["plugins"]]:
        raise Stop("The plugins have changed since the trial.", "Run the trial again, so that nothing unknown gets into the real server.")
    if found["running"]:
        raise Stop("The server is still running.", "Tell the players, type stop in its window, then run the same command again.")
    if before.exists():
        raise Stop(f"{before.name} exists already, from an earlier upgrade.", "Move it to another place first; it is the way back of that time.")
    found["heap"] = memory(folder, a)
    shutil.rmtree(copy)                                                 # its job is done, and the room is needed now
    found["free"] = shutil.disk_usage(folder.parent).free
    room(found, 1)
    try:
        folder.rename(before)
    except OSError as e:
        raise Stop(f"The folder cannot be renamed: {e}", "Close the window of the server and every program that shows this folder.") from None
    say(words(vi, f"The old server is now {before.name}. Making the new one ...", f"Server cũ giờ nằm ở {before.name}. Đang làm bản mới ..."))
    try:
        copy_server(before, folder)
        done = change(folder, found, a.store_path)
        saved = {k: v for k, v in setup.read_properties(folder).items() if k in ("server-ip", "server-port")}
        result = run(folder, done["jar"], found, a, False)              # as it is: real accounts, real whitelist, so without the test player
        change_properties(folder, saved)
        checks = judge(found, folder, result, done, vi)
    except BaseException:
        undo(folder, before)
        say(words(vi, "Something went wrong; the old server is back in its place.", "Có lỗi xảy ra; server cũ đã trở về chỗ cũ."))
        raise
    ok = tell(checks, result["findings"], vi)
    if not result["started"] or not checks[1 if result["joined"] is None else 2][0]:
        undo(folder, before)
        say(words(vi, "\nSo the old server is back in its place. Nothing is lost.", "\nVì vậy server cũ đã trở về chỗ cũ. Không mất gì cả."))
        return 1
    setup.write(folder / REPORT, json.dumps({"to": found["to"], "from": found["from"], "day": time.strftime("%Y-%m-%d"), "before": before.name}, ensure_ascii=False) + "\n")
    say(words(vi, f"\nDone: {folder.name} runs {found['to']} now. Start it as always. The old server lies in {before.name}; keep it for some weeks.\nBack, if something is wrong:  upgrade {folder} --back   (what was built since then is not in the old one)",
              f"\nXong: {folder.name} giờ chạy {found['to']}. Bật như mọi khi. Server cũ nằm ở {before.name}; hãy giữ vài tuần.\nMuốn quay lại:  upgrade {folder} --back   (những gì xây sau hôm nay sẽ không có trong bản cũ)") + ("" if found["ours"] else words(vi, f"\nThe start file is your own: it has to use Java {found['java']}.", f"\nFile khởi động là của bạn: phải dùng Java {found['java']}.")))
    return 0 if ok else 1


def undo(folder: Path, before: Path) -> None:
    if folder.exists():
        shutil.rmtree(folder)
    before.rename(folder)


def back(folder: Path, vi: bool) -> int:
    try:
        note = json.loads((folder / REPORT).read_text(encoding="utf-8"))
        before = folder.with_name(note["before"])
    except (OSError, ValueError, KeyError):
        raise Stop(f"{folder} was not upgraded by this tool.", "A copy made by hand: stop the server, rename this folder, give the copy its name.") from None
    if not before.is_dir():
        raise Stop(f"{before.name} is not there any more.", "Without the old folder there is no way back: the world belongs to the new version now.")
    if running(folder):
        raise Stop("The server is still running.", "Type stop in its window, then run the same command again.")
    aside = folder.with_name(f"{folder.name}-with-{note['to']}")
    if aside.exists():
        raise Stop(f"{aside.name} exists already.", "Move it to another place first.")
    folder.rename(aside)
    before.rename(folder)
    say(words(vi, f"{folder.name} is the server with {note['from']} again, as it was on {note['day']}. The newer one lies in {aside.name}: what was built since then is only there.", f"{folder.name} lại là server {note['from']} như ngày {note['day']}. Bản mới nằm ở {aside.name}: những gì xây sau đó chỉ có trong ấy."))
    return 0


def main(folder: Path, a) -> int:
    mark = json.loads((folder / setup.MARK).read_text(encoding="utf-8")) if (folder / setup.MARK).is_file() else {}
    vi = (a.language or mark.get("plan", {}).get("language")) == "vi"
    if a.back:
        return back(folder, vi)
    if not (folder / "server.properties").is_file():
        raise Stop(f"{folder} is no server folder: it has no server.properties.", "Name the folder that holds the world and the plugins.")
    named = mc_versions.read(a.to)
    to = a.to if a.to in setup.raw_table()["versions"] else (named or {}).get("version") or a.to
    found = look(folder, to)
    a.store_path = Path(a.store).expanduser().resolve() if a.store else None
    if a.json:
        say(json.dumps(found, ensure_ascii=False, indent=1))
        return 0
    if a.swap:
        return swap(folder, found, a, vi)
    say(show(found, vi) + "\n")
    if not a.accept_eula:
        say(words(vi, f"Next, the trial on a copy: upgrade {folder} --to {to} --accept-eula   (the owner has accepted Minecraft's rules already, or a server could not run here)", f"Tiếp theo, chạy thử trên bản sao: upgrade {folder} --to {to} --accept-eula   (chủ server đã đồng ý luật của Minecraft từ trước)"))
        return 0
    return trial(folder, found, a, vi)
