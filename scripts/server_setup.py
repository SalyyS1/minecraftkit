#!/usr/bin/env python3
"""A complete Paper server from a few words: ready-made plugins chosen, downloaded, checked and configured.

    server_setup.py plan "sinh ton cho 20 nguoi, co PE"        what, why, size, cost; changes nothing
    server_setup.py make FOLDER "survival for 20" --name "My Server"
    server_setup.py start FOLDER --accept-eula                 first start: guide, floating text, proof, then it stops
    server_setup.py add NAME --folder FOLDER                   one more plugin with what it needs
    server_setup.py upgrade FOLDER --to 26.3                   an old server to a newer Minecraft: look, trial on a copy, swap, way back
    server_setup.py visit FOLDER                               a light test newcomer visits a copy of the finished server
    server_setup.py lag FOLDER                                 it lags: measure, name the cause, change one thing, measure again
    server_setup.py tasks FOLDER                               an island server without tasks gets them
    server_setup.py guard FOLDER watch|act                     the anti-cheat: first only watching, later stopping
    server_setup.py check FOLDER_OR_LOG                        what is wrong and what to do, in plain words
    server_setup.py join-help --folder FOLDER --address HOST   why can nobody join

Standard library only. Plugins, versions, addresses and checksums are in data/server-setup.json; every download is compared
with its checksum. Settings are written over the plugin's own default file where the jar contains one; a setting that this
version does not have stops the work instead of being invented.
"""
from __future__ import annotations

import argparse
import concurrent.futures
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

import mc_versions
import server_arrival
import world_folders
import server_kinds
from plain_java import plain_java

sys.modules.setdefault("server_setup", sys.modules[__name__])            # started as a program: its other parts import this same module
TABLE = Path(__file__).resolve().parent.parent / "data" / "server-setup.json"
AGENT = {"User-Agent": "server-setup-tool/1.0"}
MARK = "server-setup.json"                                              # in the server folder: what this tool made there
OLD = "1.21.11"                                                         # what a folder is that was made before the tool knew several versions
GROUPS = ("default", "vip", "mod", "admin")


class Stop(Exception):
    """Ends the work with sentences for people: what happened, what to do."""

    def __init__(self, what: str, todo: str = ""):
        super().__init__(what)
        self.what, self.todo = what, todo


def say(text: str = "") -> None:
    print(text, flush=True)


def raw_table() -> dict:
    return json.loads(TABLE.read_text(encoding="utf-8"))


def table(minecraft: str | None = None) -> dict:
    """The table for one Minecraft version, without a version that of a new server: every plugin with its file for it.
    "absent" holds the plugins that have none, "state" is normal, choice or trial."""
    raw = raw_table()
    minecraft = minecraft or raw["minecraft"]
    if minecraft not in raw["versions"]:
        raise Stop(f"This tool makes no servers for Minecraft {minecraft}.", "Versions: " + ", ".join(raw["versions"]))
    plugins, absent = {}, {}
    for ident, p in raw["plugins"].items():
        file = next((f for f in p.get("files", []) if minecraft in f["for"]), None)
        if file:
            plugins[ident] = {**{k: v for k, v in p.items() if k != "files"}, **{k: v for k, v in file.items() if k not in ("for", "near")}}
            if minecraft in file.get("near", []):                       # the author names only the version just before this one
                plugins[ident]["near"] = True
        else:
            absent[ident] = p["name"]
    return {**{k: v for k, v in raw.items() if k not in ("versions", "plugins")}, "minecraft": minecraft, **raw["versions"][minecraft], "plugins": plugins, "absent": absent}


def minecraft_of(folder: Path) -> str:
    """The Minecraft of a server folder: its jar knows best, then what Paper wrote down, then our own note. "" when nothing tells."""
    found = mc_versions.of_jar(folder / "paper.jar") or mc_versions.of_folder(folder)
    if found and found.get("version"):
        return found["version"]
    try:
        return version_of_plan(json.loads((folder / MARK).read_text(encoding="utf-8"))["plan"])
    except (OSError, ValueError, KeyError):
        return ""


def table_of(folder: Path) -> dict:
    """The table for the version of this folder. A version without files of ours gets the nearest table and keeps its own name in the sentences."""
    raw, minecraft = raw_table(), minecraft_of(folder)
    if not minecraft or minecraft in raw["versions"]:
        return table(minecraft or OLD)
    near = [v for v in raw["versions"] if mc_versions.order(v) <= mc_versions.order(minecraft)]
    return {**table(max(near, key=mc_versions.order) if near else OLD), "minecraft": minecraft, "state": "foreign"}


def language_of(folder: Path) -> str:
    try:
        return json.loads((folder / MARK).read_text(encoding="utf-8"))["plan"]["language"]
    except (OSError, ValueError, KeyError):
        return "en"


def protocol_of(minecraft: str) -> int:
    return mc_versions.release(minecraft)["protocol"]


# ---------------------------------------------------------------- the wish
def plain(text: str) -> str:
    """Lower case without accents, so that Vietnamese works with and without them."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c))


def vietnamese(words: str) -> bool:
    accents = plain(words) != unicodedata.normalize("NFC", words.lower())
    return accents or bool(re.search(r"sinh ton|\bnguoi\b|\bminh\b|may dua|dien thoai|\bcho e\b|\blam sv\b|\bmo sv\b|\bdua ban\b|\bchoi\b", plain(words)))


FRIENDS = re.compile(r"\b(?:friends?|buddies|classmates|cousins)\b|\b(?:ban be|anh em|chi em|may dua|dam dua|lop (?:em|minh))\b|\b(?:nhom|dam|dua) ban\b")
STRANGERS = re.compile(r"\b(?:public|strangers?|everybody|everyone|anybody|anyone|nguoi la|cong khai|moi nguoi|ai cung)\b")
ONE_ISLAND = re.compile(r"\bchung (?:(?:mot|1|cai|hon) )*(?:khoi|dao|block|oneblock)\b|\b(?:mot|1) (?:hon )?dao (?:cho ca|chung)\b|\bshar(?:e|ing) (?:one|an|the|a) (?:island|block)\b|\b(?:same|shared) (?:island|block)\b|\bone (?:island )?for (?:the (?:whole )?group|all of us|us all|everybody|everyone)\b|\bone (?:island|block) (?:together|for (?:the whole group|all of us|us all))\b")
OWN_ISLAND = re.compile(r"\b(?:khoi|dao|block) rieng\b|\bmoi (?:nguoi|dua|ban|thang) (?:co )?(?:mot|1) (?:hon )?(?:khoi|dao|block)\b|\b(?:his|her|their|an?|one) own (?:island|block)\b|\bown islands?\b|\b(?:an|one) (?:island|block) (?:each|per)\b|\beach (?:\w+ )?(?:has |gets |with )?(?:an|one|his|her|their) (?:own|island|block)\b")
NOT = re.compile(r"\b(?:khong|ko|k|dung|not|no|dont|don't|never)(?: \w+){0,2} $")


def tells(pattern: re.Pattern, words: str) -> bool:
    """These words stand there, and no "not" just before them."""
    text = plain(words)
    return any(not NOT.search(text[:m.start()]) for m in pattern.finditer(text))


def read_wish(words: str) -> dict:
    """What the words say. Only what was really found is in the answer. "wish" is the kind of server in the table of server_kinds,
    "kind" the one of ours it is built on; None when this tool cannot make a server for it."""
    found = server_kinds.read(words)
    if found["kind"] == "survival" and re.search(r"\bfriends?\b|\bban be\b|\bnhom ban\b|\banh em\b", plain(words)):
        found = {**server_kinds.of("friends", words), "options": found["options"]}      # "survival for me and my friends" is their own small world
    said, out = found["options"], {}
    if found["kind"]:
        out["wish"], out["kind"], out["found"] = found["kind"], server_kinds.table()["kinds"][found["kind"]].get("base"), found
    out.update({ours: said[theirs] for ours, theirs in (("players", "players"), ("memory", "memory"), ("bedrock", "phones"), ("offline", "cracked")) if theirs in said})
    version = mc_versions.read(words)
    if version and version["version"]:
        out["version"] = version
    if vietnamese(words):
        out["language"] = "vi"
    if tells(FRIENDS, words) and not tells(STRANGERS, words):
        out["door"] = "friends"
    one, own = tells(ONE_ISLAND, words), tells(OWN_ISLAND, words)
    if one != own:                                                      # both words together are the question, not an answer
        out["islands"] = "one" if one else "own"
    return out


def choose_version(raw: dict, given: str | None, meant: dict | None) -> tuple[str, str]:
    """(the version of the server, the version of its players when that is another one). Words such as "newest" mean the newest one that a server can be trusted to."""
    named = given or (meant or {}).get("version")
    if not named or named in raw["versions"]:
        return named or raw["minecraft"], ""
    if not re.fullmatch(mc_versions.NUMBER, named):
        raise Stop(f"{named} is no version of Minecraft.", "Versions: " + ", ".join(raw["versions"]))
    return raw["minecraft"], named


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


def version_of_plan(plan: dict) -> str:
    return plan.get("minecraft", OLD)


def make_plan(a) -> tuple[dict, dict]:
    """(the table for the chosen version, everything that is decided before a file is written)."""
    words = " ".join(a.words)
    wish = read_wish(words)
    minecraft, players_have = choose_version(raw_table(), a.minecraft, wish.get("version"))
    data, language = table(minecraft), a.language or wish.get("language") or "en"
    vi = language == "vi"
    if a.kind and a.kind not in data["kinds"] and a.kind in server_kinds.table()["kinds"]:
        wish.update(found=server_kinds.of(a.kind, words), wish=a.kind, kind=server_kinds.table()["kinds"][a.kind].get("base"))
    elif a.kind:
        wish.pop("wish", None)
        wish["kind"] = a.kind
    about = server_kinds.table()["kinds"].get(wish.get("wish"), {})
    if words.strip() and not a.kind and "wish" not in wish:
        raise Stop(server_kinds.sentence(server_kinds.read(words), language), "Ask that. Without an answer: --kind survival, the most usual server.")
    if about and not wish["kind"]:
        raise Stop(server_kinds.sentence(wish["found"], language), about.get("instead", {}).get(language) or f"This tool makes Paper servers with plugins, and this kind is something else. More: server_kinds.py --show {wish['wish']}")
    kind = wish.get("kind") or "survival"
    if kind not in data["kinds"]:
        raise Stop(f"There is no server kind {kind!r}.", "Use one of: " + ", ".join(data["kinds"]))
    k, notes, new = data["kinds"][kind], [], minecraft != OLD
    players = a.players or wish.get("players") or about.get("players") or (8 if kind == "smp" else 20)
    host = a.memory or wish.get("memory")
    want = math.ceil((k["heap_mb"] + k["mb_per_player"] * players) / 512) * 512
    heap = a.heap or (min(want, max(1024, host * 1024 - 1536)) if host else want)      # Java needs memory outside the heap, the system some more
    bedrock, offline = a.bedrock or wish.get("bedrock", False), a.offline or wish.get("offline", False)
    older = bool(players_have) and mc_versions.order(players_have) < mc_versions.order(minecraft)
    wanted = [i for i in (*k["plugins"], *(k.get("guard", []) if new else []), *about.get("add", []), *(["geyser", "floodgate"] if bedrock else []), *(["authme"] if offline else []), *(["viabackwards"] if older else []))
              if i not in about.get("without", []) and i not in {find_plugin(data, n) for n in a.without}]
    late = [data["absent"][i] for i in dict.fromkeys(wanted) if i in data["absent"]]      # no file for this version yet
    ids = with_needs(data, [*(i for i in dict.fromkeys(wanted) if i in data["plugins"]), *(find_plugin(data, n) for n in a.add)])
    if host and heap < want:
        notes.append(f"{host} GB hơi ít cho {players} người: kiểu server này nên có khoảng {want / 1024:.1f} GB riêng cho Java. Vẫn chạy được, nhưng đông người sẽ lag." if vi else
                     f"{host} GB is tight for {players} players: this kind wants about {want / 1024:.1f} GB for Java alone. It starts, but expect lag before the server is full.")
    if offline:
        notes.append("OFFLINE MODE (không cần tài khoản): Minecraft không còn kiểm tra ai là ai. Ai cũng có thể vào bằng tên người khác, kể cả tên của bạn. Vì vậy mỗi tên phải có mật khẩu (đã kèm AuthMe) và không ai nên có quyền op. Luật của Minecraft yêu cầu tài khoản đã mua. Chỉ dùng khi người chơi thật sự không có." if vi else
                     "OFFLINE MODE: Minecraft no longer checks who somebody is. Anybody can join under any name, also under yours. So every name needs a password (AuthMe is included) and nobody should have operator rights. Minecraft's rules expect bought accounts. Use it only when your players really have none.")
    if bedrock:
        notes.append("Người chơi điện thoại (Bedrock): phải mở cổng 19132 cho cả TCP và UDP, ngoài cổng 25565 cho máy tính. Vật phẩm có mô hình 3D riêng chưa hiện trên Bedrock nếu không làm thêm." if vi else
                     "Bedrock players: port 19132 must be open for TCP and UDP, beside 25565 for Java. Own item models need extra work before Bedrock shows them.")
    if not new:
        notes.append(f"Cần Java {data['java']}: vài plugin hiện nay không chạy được trên Java 21." if vi else
                     f"Java {data['java']} is needed: several current plugins are built for it and do not load on Java 21.")
        notes.append(f"Paper {minecraft} không còn được cập nhật từ 15/6/2026. Vẫn dùng tốt; sau này nên chuyển lên bản mới, thử trên bản sao của thế giới trước." if vi else
                     f"Paper {minecraft} has had no more updates since 15 June 2026. It works; plan the move to a newer version later, on a copy of the world.")
    else:
        notes.append(f"Cần Java {data['java']}: Minecraft 26 không chạy trên bản Java cũ hơn." if vi else f"Java {data['java']} is needed: Minecraft 26 does not run on an older one.")
        notes += players_note(data, ids, players_have, older, vi)
        if "grimac" in ids:
            notes.append("Chống gian lận (Grim) mấy ngày đầu chỉ ghi lại, chưa chặn ai. Vài ngày sau hãy nói với trợ lý: \"xem Grim ghi những ai\". Khi chỉ còn người gian lận thật thì nói: \"bật chặn hack đi\"." if vi else
                         "The anti-cheat (Grim) only reports for the first days and stops nobody. After some days tell your assistant: \"show me whom Grim noticed\". When only real cheaters stand there, say: \"let Grim stop cheaters now\".")
    if data["state"] == "trial":
        near = [p["name"] for i, p in data["plugins"].items() if i in ids and p.get("near")]
        notes.append((f"{minecraft} chỉ để thử: Paper vẫn gọi bản này là {data['paper']['channel']} (build {data['paper']['build']}). Đừng để thế giới quan trọng ở đây; server thật thì dùng {raw_table()['minecraft']}." + (f" Tác giả chưa xác nhận {minecraft}: {', '.join(near)}." if near else "")) if vi else
                     (f"{minecraft} is for trying only: Paper still calls it {data['paper']['channel']} (build {data['paper']['build']}). Keep no world here that you care about; for a real server take {raw_table()['minecraft']}." + (f" Not confirmed for {minecraft} by their authors: {', '.join(near)}." if near else "")))
    if late:
        notes.append(f"Chưa có bản cho {minecraft}, nên không cài: {', '.join(late)}." if vi else f"No file for {minecraft} yet, so left out: {', '.join(late)}.")
    more_said, questions = people(a, wish, kind, ids, players, new, vi)
    notes[:0] = arrival_note({"kind": kind, "plugins": ids, **({"minecraft": minecraft} if new else {}), **more_said}, vi)
    todo, more = [o[language] for o in k["open"] if o.get("unless") not in ids and (o["needs"] in ids if "needs" in o else not about or wish["wish"] == kind)], []
    if about:
        gaps = [server_kinds.label(f, language) for f in server_kinds.missing(wish["wish"], wish["found"]["features"])]
        todo += [("Chưa có sẵn cho kiểu server này: " if vi else "Not made yet for this kind of server: ") + "; ".join(gaps) + "."] if gaps else []
        extra = [data["plugins"][i] for i in about.get("helpers", []) if i in data["plugins"] and i not in ids]
        more += [("Có thể thêm, miễn phí: " if vi else "Free extras that suit it: ") + "; ".join(f"{p['name']} ({p['why'][language]})" for p in extra) + "."] if extra else []
    plan = {"kind": kind, "name": a.name or ("Server của mình" if vi else "My Server"), "players": players, "host_gb": host, "heap_mb": heap, "bedrock": bedrock, "offline": offline,
            "language": language, "owner": a.owner or "", "plugins": ids, "notes": notes, "open": todo, "more": more}
    if new:                                                             # a plan without a version is one for 1.21.11, as before
        plan["minecraft"] = minecraft
    plan.update(more_said)
    if questions:
        plan["ask"] = questions
    if about:
        plan["wish"] = wish["wish"]
    return data, plan


TEAM = 4                                                                # how many BentoBox lets live on one island when nobody says anything


def people(a, wish: dict, kind: str, ids: list[str], players: int, new: bool, vi: bool) -> tuple[dict, list[str]]:
    """(who may come in, who lives together, both only when it is known or this server tells it; what the user still has to answer)."""
    out, questions = {}, []
    door = getattr(a, "door", None) or (wish.get("door", "all") if new and kind != "smp" else None)
    if door:
        out["door"] = door
    islands = getattr(a, "islands", None) or wish.get("islands")
    if server_arrival.game_of(ids) and (new or islands):
        whole = max(TEAM, players + (door == "friends"))                # "for 15 friends": the one who asks is the sixteenth
        out.update(islands=islands or "own", team=whole if islands == "one" else TEAM)
        if not islands:
            questions.append(f"Mỗi người một đảo riêng, hay cả nhóm chung một đảo? Chưa trả lời thì mỗi người có đảo riêng, mỗi đảo mời thêm được {TEAM - 1} bạn. Muốn chung thì thêm: --islands one, khi đó một đảo đủ chỗ cho {whole} người." if vi else
                             f"An island for everybody, or one for the whole group? Without an answer everybody has his own and can invite {TEAM - 1} friends to it. For one together add: --islands one; then {whole} people fit on it.")
    return out, questions


def closed(plan: dict) -> bool:
    """Do only names on the list come in? A server for friends is closed until its owner opens it."""
    return plan.get("door", "friends" if plan["kind"] == "smp" else "all") == "friends"


def door_note(plan: dict, vi: bool) -> str:
    phones = "geyser" in plan["plugins"]
    if closed(plan):
        return ("Cửa đang khóa: chỉ ai có tên trong danh sách mới vào được, kể cả bạn. Thêm từng người, bắt đầu từ chính mình: gõ  whitelist add TÊN  trong cửa sổ server" + ("; bạn chơi điện thoại thì  fwhitelist add TÊN_XBOX" if phones else "") + ". Mở cho tất cả: whitelist off." if vi else
                "The door is closed: only names on the list come in, and that is true for you too. Add everybody, yourself first: type  whitelist add NAME  in the server window" + ("; for a friend on a phone  fwhitelist add XBOX_NAME" if phones else "") + ". Open it for everybody: whitelist off.")
    return ("Cửa đang mở (whitelist tắt): ai biết địa chỉ cũng vào được. Chỉ cho bạn bè: gõ  whitelist on  trong cửa sổ server, rồi  whitelist add TÊN  cho từng người" + (", bạn chơi điện thoại thì  fwhitelist add TÊN_XBOX" if phones else "") + "." if vi else
            "The door is open (whitelist off): whoever knows the address comes in. Only for friends: type  whitelist on  in the server window, then  whitelist add NAME  for each" + (", for a friend on a phone  fwhitelist add XBOX_NAME" if phones else "") + ".")


def island(plan: dict) -> bool:
    """Does this server get the small arrival island in an empty world? Kinds whose players live on islands of a plugin have no other land."""
    return plan["kind"] == "skyblock" and version_of_plan(plan) != OLD


def plots(plan: dict) -> bool:
    """Is the main world one of plots? Paper 26.4 has no place in its settings any more that says which plugin makes a world."""
    return plan["kind"] == "creative" and "plotme" in plan["plugins"] and mc_versions.order(version_of_plan(plan)) < (26, 4)


def arrival_note(plan: dict, vi: bool) -> list[str]:
    """Where a newcomer stands, what he has to do there, what others can do to that place, and who comes in at all."""
    if version_of_plan(plan) != OLD and plan["kind"] != "smp":
        return [*where_note(plan, vi), door_note(plan, vi)]
    return [door_note(plan, vi)] if plan["kind"] == "smp" and not closed(plan) else where_note(plan, vi)


def where_note(plan: dict, vi: bool) -> list[str]:
    kind, has, command = plan["kind"], plan["plugins"], server_arrival.island_command(plan["plugins"])
    if version_of_plan(plan) == OLD:                                    # there everything stays as it always was, so it is only said
        return [(f"Người chơi mới đến một vùng đất tự nhiên bình thường, chưa ai bảo vệ, rồi gõ /{command} để có đảo riêng. Spawn được bảo vệ sẵn chỉ có từ Minecraft 26." if vi else
                 f"New players arrive in ordinary natural land that nothing protects, and type /{command} for an island of their own. A protected spawn is made from Minecraft 26 on.")] if kind == "skyblock" else []
    if island(plan):
        own = (f"; gõ /{command} là có đảo riêng" if vi else f"; /{command} gives everybody an island of his own") if command else ""
        team = plan.get("team", TEAM)
        if command and plan.get("islands") == "one":
            own = (f"; người đầu tiên gõ /{command} để tạo đảo chung rồi mời từng người bằng /{command} team invite TÊN, đủ chỗ cho {team} người. Ngoài đảo đó không ai tạo thêm được đảo nào" if vi else
                   f"; the first one types /{command}, which makes the island of the group, and invites the others with /{command} team invite NAME. {team} people fit on it, and nobody can make a second one")
        elif command:
            own += f" và mời thêm được {team - 1} bạn: /{command} team invite TÊN" if vi else f", to which he can invite {team - 1} friends: /{command} team invite NAME"
        return [f"Người chơi mới đến một hòn đảo nhỏ giữa trời, không ai phá được, rơi xuống thì tự quay lại{own}. Muốn spawn riêng thì trợ lý làm bằng mckit.py và thay vào đúng chỗ này." if vi else
                f"New players arrive on a small island in the sky that nobody can break; who falls off is brought back{own}. For a spawn of your own the assistant makes one with mckit.py, and it takes this place."]
    if kind == "smp":
        return ["Cửa đang khóa: chỉ ai có tên trong danh sách mới vào được. Thêm bạn: gõ  whitelist add TÊN  trong cửa sổ server. Mở cho tất cả: whitelist off." if vi else
                "The door is closed: only names on the list come in. Add friends: type  whitelist add NAME  in the server window. Open it for everybody: whitelist off."]
    if plots(plan):
        return ["Người chơi đến giữa các lô đất. Gõ /plotme auto là có lô riêng, chỉ chủ lô và bạn của họ xây được trên đó." if vi else "Players arrive between the plots. /plotme auto gives everybody one of his own; only the owner and his friends can build on it."]
    flat = kind in ("lobby", "boxpvp", "creative")
    if "worldguard" not in has:
        return ["Người chơi đến một nơi bình thường mà ai cũng phá được; muốn bảo vệ thì thêm worldguard trước lần bật đầu tiên." if vi else "Players arrive at an ordinary place that everybody can break; to protect it add worldguard before the first start."]
    if flat and kind != "creative":
        return ["Người chơi đến một vùng đất phẳng trống, không ai phá hay xây được. Đây chỉ là chỗ tạm cho đến khi có map." if vi else "Players arrive on empty flat ground where nobody can break or build. It only holds the place until there is a map."]
    size = 2 * server_arrival.AROUND + 1
    return [f"Người chơi đến một {'vùng đất phẳng' if flat else 'vùng đất tự nhiên'}. Quanh chỗ đến {size} x {size} ô thì không ai phá, xây hay đánh nhau được; ra ngoài là tự do." if vi else
            f"Players arrive in {'flat land' if flat else 'natural land'}. Around the arrival point, {size} x {size} blocks, nobody can break, build or fight; outside everything is free."]


def players_note(data: dict, ids: list[str], players_have: str, older: bool, vi: bool) -> list[str]:
    """Which Minecraft the players choose in their launcher."""
    minecraft, last = data["minecraft"], mc_versions.releases()[-1]
    newer = f" đến {last}" if vi else f" to {last}"
    out = []
    if players_have:
        out.append(f"Không làm server {players_have}, vì bộ công cụ chỉ có plugin đã kiểm tra cho {', '.join(raw_table()['versions'])}. Server chạy {minecraft}" + ("; người dùng bản cũ hơn vẫn vào được nhờ ViaBackwards." if older else ".") if vi else
                   f"No server for {players_have}: the checked plugins are for {', '.join(raw_table()['versions'])}. This one runs {minecraft}" + ("; players with the older game get in through ViaBackwards." if older else "."))
    elif "viaversion" in ids and minecraft != last:
        out.append(f"Người chơi vào bằng Minecraft {minecraft}{newer}. Ai dùng bản cũ hơn thì thêm viabackwards." if vi else f"Players join with Minecraft {minecraft}{newer}. For older games add viabackwards.")
    return out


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
    kind = server_kinds.table()["kinds"].get(plan.get("wish")) or data["kinds"][plan["kind"]]
    lines = [f"{plan['name']}: {kind['title'][lang]}, {plan['players']} {'người' if vi else 'players'}", ""]
    lines += ["  ".join(c.ljust(w) for c, w in zip(r, wide)).rstrip() for r in rows]
    if vi:
        lines += ["", f"Tải về khoảng {total / 1e6:.0f} MB. Tiền plugin: 0 đồng. Java dùng {gb:.1f} GB RAM, nên máy hoặc gói thuê cần khoảng {math.ceil(gb + 1.5)} GB."]
    else:
        lines += ["", f"Download about {total / 1e6:.0f} MB. The plugins cost nothing. Java gets {gb:.1f} GB of memory, so the computer or hosting plan needs about {math.ceil(gb + 1.5)} GB."]
    if plan.get("ask"):
        lines += ["", "Cần hỏi:" if vi else "To ask:"] + [f"- {n}" for n in plan["ask"]]
    lines += ["", "Cần biết:" if vi else "Good to know:"] + [f"- {n}" for n in plan["notes"]] + [f"- {'Còn phải làm' if vi else 'Still to do'}: {n}" for n in plan["open"]] + [f"- {n}" for n in plan.get("more", [])]
    return "\n".join(lines)


# ---------------------------------------------------------------- official sources
def ask(url: str):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=40) as r:
            return json.load(r)
    except (OSError, ValueError) as e:
        raise Stop(f"{urllib.parse.urlsplit(url).netloc} did not answer: {e}", "Check the internet connection and run the same command again.") from None


def newest(p: dict, minecraft: str) -> dict | None:
    """The newest file for this Minecraft version, asked at the service where the author publishes. None: the author has none for it."""
    where, _, name = p["source"].partition(":")
    pin = p.get("pin", {}).get(minecraft)
    says = p.get("says")                                                # GitHub and GeyserMC do not tell versions of Minecraft; the page of the plugin does
    if says and minecraft not in says:
        return None
    if where == "modrinth":
        for asked in [minecraft, *before(minecraft)]:
            query = urllib.parse.urlencode({"game_versions": json.dumps([asked]), "loaders": '["paper","spigot","bukkit"]'})
            found = ask(f"https://api.modrinth.com/v2/project/{name}/version?{query}")
            found = [v for v in found if v["version_number"] == pin] if pin else found if minecraft in p.get("newest", []) else [v for v in found if v["version_type"] == "release"] or found
            if not found and pin:
                raise Stop(f"{p['name']} has no version {pin} for {minecraft} on Modrinth.")
            for v in found:                                             # some authors publish one version per server software
                f = next((f for f in v["files"] if re.search(p["pick"], f["filename"])), None) if p.get("pick") else next((f for f in v["files"] if f["primary"]), v["files"][0])
                if f:
                    return {"version": v["version_number"], "day": v["date_published"][:10], "file": f["filename"].replace(" ", "-"), "size": f["size"], "url": f["url"], "hash": "sha512:" + f["hashes"]["sha512"],
                            **({"beta": True} if v["version_type"] != "release" else {}), **({"near": [minecraft]} if asked != minecraft else {})}
        return None
    if where == "hangar":
        found = ask(f"https://hangar.papermc.io/api/v1/projects/{name}/versions?platform=PAPER&platformVersion={minecraft}&limit=1")["result"]
        if not found:
            return None
        f = found[0]["downloads"]["PAPER"]
        if not f.get("fileInfo"):
            raise Stop(f"Hangar only links to the file of {p['name']}, without a checksum.")
        return {"version": found[0]["name"], "day": found[0]["createdAt"][:10], "file": f["fileInfo"]["name"], "size": f["fileInfo"]["sizeBytes"], "url": f["downloadUrl"], "hash": "sha256:" + f["fileInfo"]["sha256Hash"],
                **({"beta": True} if found[0]["channel"]["name"] != "Release" else {})}
    if where == "github":
        release = ask(f"https://api.github.com/repos/{name}/releases/latest")
        f = next((x for x in release["assets"] if re.search(p["pick"], x["name"])), None)
        if not f or not f.get("digest"):
            raise Stop(f"The newest GitHub release of {p['name']} has no fitting file with a checksum.")
        return {"version": release["tag_name"].removeprefix("v"), "day": release["published_at"][:10], "file": f["name"], "size": f["size"], "url": f["browser_download_url"], "hash": f["digest"]}
    if where == "geyser":
        b = ask(f"https://download.geysermc.org/v2/projects/{name}/versions/latest/builds/latest")
        f, url = b["downloads"]["spigot"], f"https://download.geysermc.org/v2/projects/{name}/versions/{b['version']}/builds/{b['build']}/downloads/spigot"
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
            size = int(r.headers.get("Content-Length") or 0)
        return {"version": f"{b['version']}-b{b['build']}", "day": b["time"][:10], "file": f["name"], "size": size, "url": url, "hash": "sha256:" + f["sha256"]}
    if where == "mckit":                                                # the kit's own download, which lies in the repository
        body = (TABLE.parents[1] / "site" / "downloads" / name).read_bytes()
        return {"version": p["version"], "day": p["day"], "file": name, "size": len(body), "url": p["url"], "hash": "sha256:" + hashlib.sha256(body).hexdigest()}
    raise Stop(f"Unknown source {p['source']}")


def before(minecraft: str) -> list[str]:
    """26.4.1 comes from 26.4: an author who names only that one probably fits, but nobody has said so."""
    base = ".".join(minecraft.split(".")[:2])
    return [base] if minecraft.startswith("2") and base != minecraft else []


def files_of(p: dict, versions: list[str]) -> list[dict]:
    """One entry per file with the versions it is for: most plugins have one file for all of them."""
    files: list[dict] = []
    for minecraft in versions:
        f = newest(p, minecraft)
        if not f:
            continue
        near = f.pop("near", [])
        entry = next((x for x in files if x["hash"] == f["hash"]), None)
        if not entry:
            entry = {"for": [], **f}
            files.append(entry)
        entry["for"].append(minecraft)
        if near:
            entry["near"] = [*entry.get("near", []), *near]
        if minecraft in p.get("notes", {}):
            entry["note"] = p["notes"][minecraft]
    return files


def refresh(only: list[str] | None = None) -> int:
    """For maintainers: newest versions into the table. Repeat the real server test afterwards."""
    data, failed = raw_table(), 0
    if not only:
        for minecraft, v in data["versions"].items():
            build = ask(f"https://fill.papermc.io/v3/projects/paper/versions/{minecraft}/builds/latest")
            f, flags = build["downloads"]["server:default"], ask(f"https://fill.papermc.io/v3/projects/paper/versions/{minecraft}")["version"]["java"]["flags"]["recommended"]
            v["paper"] = {"build": build["id"], "channel": build["channel"].lower(), "day": build["time"][:10], "file": f["name"], "size": f["size"], "url": f["url"], "hash": "sha256:" + f["checksums"]["sha256"]}
            if set(flags) - LEFT_OUT != set(flags_for(minecraft)):
                say(f"paper {minecraft}: PaperMC now recommends other flags: {' '.join(sorted(set(flags) - LEFT_OUT ^ set(flags_for(minecraft))))}. Look at flags_for().")

    def look(ident: str) -> tuple[str, list[dict] | Stop]:
        try:
            return ident, files_of(data["plugins"][ident], list(data["versions"]))
        except Stop as e:
            return ident, e
    with concurrent.futures.ThreadPoolExecutor(8) as many:
        for ident, files in many.map(look, only or data["plugins"]):
            if isinstance(files, Stop):
                failed += 1
                say(f"{ident}: kept as it was. {files.what}")
                continue
            old, now = ({m: f["version"] for f in x for m in f["for"]} for x in (data["plugins"][ident].get("files", []), files))
            for minecraft in data["versions"]:
                if old.get(minecraft) != now.get(minecraft):
                    say(f"{ident} {minecraft}: {old.get(minecraft) or 'none'} -> {now.get(minecraft) or 'none'}")
            data["plugins"][ident]["files"] = files
    data["checked"] = time.strftime("%Y-%m-%d", time.gmtime())
    TABLE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 1 if failed else 0


def fetch(item: dict, target: Path, store: Path | None = None) -> None:
    """Download with checksum; a damaged or foreign file is never kept. `store` is a folder with files that were fetched earlier."""
    kind, _, want = item["hash"].partition(":")
    ours = TABLE.parents[1] / "site" / "downloads" / item["file"]       # our own plugins lie in the kit when it was copied as a whole
    for ready in (target, *([store / item["file"]] if store else []), ours):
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


class Braces:
    """A value in { } or [ ]. Programs that save settings, WorldGuard for one, break it over as many lines as they like, and then
    neither the spaces nor the colons at the start of a line mean what they mean elsewhere."""

    def __init__(self, line: int):
        self.line, self.open, self.quote, self.wrong = line, [], "", ""
        self.colons, self.fresh, self.named = [], True, False           # colons of the present entry of each level; a text begins here; a name in quotes has just ended

    def read(self, text: str) -> bool:
        """One more line. True when the last bracket is closed, or when the rest cannot be read."""
        i, text = 0, text + "\n"
        while i < len(text):
            c, after, named = text[i], text[i + 1:i + 2], self.named
            self.named = named and c.isspace()
            if self.quote:
                if c == "\\" and self.quote == '"' or c == after == self.quote == "'":
                    i += 1
                elif c == self.quote:
                    self.quote, self.named = "", True
            elif c in "'\"" and self.fresh:
                self.quote, self.fresh = c, False
            elif c == "#" and (not i or text[i - 1].isspace()):
                return False
            elif c in "[{":
                self.open.append(c)
                self.colons.append(0)
                self.fresh = True
            elif c in "]}":
                if self.open[-1] + c not in ("[]", "{}"):
                    self.wrong = f"the bracket {self.open[-1]} is closed with {c}"
                    return True
                self.open.pop()
                self.colons.pop()
                self.fresh = False
                if not self.open:
                    return True
            elif c == ",":
                self.colons[-1], self.fresh = 0, True
            elif c == ":" and (named or after.isspace() or after in ",[]{}"):
                self.colons[-1] += 1
                self.fresh = True
                if self.colons[-1] > 1:
                    self.wrong = "a second colon in the text; put the text into quotes, or a comma is missing"
                    return True
            elif not c.isspace():
                self.fresh = False
            i += 1
        return False


def yaml_problems(text: str) -> list[tuple[int, str]]:
    """(line, plain words) for the mistakes people make by hand. Silent when it is not sure."""
    out: list[tuple[int, str]] = []
    braces: Braces | None = None
    levels: list[tuple[int, dict]] = []                                 # open levels: (indent, {name: line})
    skip = open_quote = finished = None                                 # finished: indent of a "key: text"; nothing may be nested under it
    for number, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        here = depth_of(line)
        if braces:
            if braces.read(line):
                if braces.wrong:
                    return [*out, (number, braces.wrong)]
                braces = None
            continue
        if open_quote:                                                  # text in quotes may go on over several lines
            if re.search(rf"{open_quote[1]}\s*(#.*)?$", line):
                open_quote = None
            elif here <= open_quote[2] and re.match(r"^\s*[\w-]+:(\s|$)", line) or number - open_quote[0] > 12:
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
        elif dash or body[0] in "[{":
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
        elif value[0] in "[{":
            braces = Braces(number)
            if braces.read(value):
                if braces.wrong:
                    return [*out, (number, braces.wrong)]
                braces = None
        elif value[0] in "'\"":
            if not re.match(r"""^("(?:[^"\\]|\\.)*"|'(?:[^']|'')*')\s*(#.*)?$""", value):
                rest = value[1:].replace("''", "") if value[0] == "'" else re.sub(r"\\.", "", value[1:])
                if value[0] in rest:
                    return [*out, (number, f"there is text after the closing quote {value[0]}; put the whole text into one pair of quotes")]
                open_quote = (number, value[0], here)              # a line that is further in goes on with the text, also when it begins with "Blocks: "
        elif value[0] in "%@`":
            return [*out, (number, f"the text starts with {value[0]}; put it into quotes")]
        elif re.match(r"&[0-9a-fk-orA-FK-OR#]", value):
            out.append((number, "the text starts with a colour code; put it into quotes, otherwise it is lost"))
        elif value[0] not in "*&!":
            if m and re.search(r":([ \t]|$)", without_comment(value)):
                return [*out, (number, "a second colon in the text; put the text into quotes")]
            finished = level if m else None
    if braces:
        out.append((braces.line, f"the bracket {braces.open[0]} is opened but never closed"))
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
        "motd_island": ["&6Welcome to {name}, &f{PLAYER}&6!", "&7Type &e/{island} &7for an island of your own{tasks}.", "&7Everything else: &e/menu&7. Rules: &e/rules&7."], "motd_tasks": ", then &e/{island} challenges &7on it for the first tasks",
        "motd_shared": ["&6Welcome to {name}, &f{PLAYER}&6!", "&7We all live on one island. The first one makes it with &e/{island}&7, the others wait for the invitation and click Accept.", "&7Everything else: &e/menu&7. Rules: &e/rules&7."],
        "motd_hearts": "&7Defeat somebody and you win one of his hearts; lose and you lose one. &e/hearts &7shows yours.",
        "motd_plots": ["&6Welcome to {name}, &f{PLAYER}&6!", "&7Type &e/plotme auto &7for a plot of your own, &e/plotme home &7brings you back to it.", "&7Visit friends with &e/tpa NAME&7. Rules: &e/rules&7."],
        "rules": ["&6Rules of {name}", "&71. &fBe friendly. No insults, no spam.", "&72. &fNo cheats, no hacked clients.", "&73. &fDo not steal or destroy what others built.", "&74. &fThe team decides in a dispute. Ask with &e/helpop&f.", "&8Not an official Minecraft service. Not approved by or associated with Mojang or Microsoft."],
        "online": "Online", "hologram": ["&6&l{name}", "&fType &e/menu &for click the guide"], "hologram_plain": ["&6&l{name}", "&fHave fun!"], "hologram_island": ["&6&l{name}", "&fType &e/{island} &ffor an island of your own", "&fClick the guide for everything else"], "hologram_shared": ["&6&l{name}", "&fOne island for all of us: &e/{island}", "&fClick the guide for everything else"], "guide": "<gold>Guide</gold>", "menu": "&8{name}",
        "sections": {"Blocks": "Blocks", "Decoration": "Decoration", "Dyes": "Dyes", "Farming": "Farming", "Food": "Food", "Miscellaneous": "Other things", "Mobs": "Mob drops", "Ores": "Ores", "Redstone": "Redstone", "Workstations": "Workstations"},
        "buttons": {"spawn": ("&aSpawn", "Back to the start"), "home": ("&aHome", "To your home. Set it with /sethome"), "shop": ("&6Shop", "Buy and sell"), "kit": ("&eDaily gift", "Bread and torches, once a day"), "claim": ("&eProtect your land", "How to keep what you build"), "tpa": ("&bVisit a friend", "Type /tpa NAME"), "rules": ("&fRules", "Please read them once"),
                    "island": ("&aIsland", "Go to your island or start one"), "level": ("&eIsland level", "How far is your island?"), "tasks": ("&aIsland tasks", "Small tasks with rewards. Stand on your island"), "town": ("&aTowns", "Type /t new NAME to found a town, /t list to find one"), "bedwars": ("&cBedWars", "Join a round"), "skills": ("&dSkills", "Your levels"), "quests": ("&eQuests", "What you can do"), "team": ("&bInvite to your island", "Play on one island together")},
        "teamhelp": ["&6Together on one island", "&f1. On your island type &e/{island} team invite NAME&f. Your friend has to be online.", "&f2. Your friend clicks Accept, then Confirm. Closed the window? &e/{island} team accept &fopens it again.", "&fUp to {team} people fit on one island. Whoever joins gives up the island he had."],
        "claimhelp": ["&6Protect your land", "&f1. Take the golden shovel into your hand.", "&f2. Type &e/claim 5&f: five blocks to every side are yours. Or right-click two opposite corners.", "&f3. &e/trust NAME &flets a friend build there."],
    },
    "vi": {
        "prefix": {"default": "&7[Thành viên] &f", "vip": "&6[VIP] &f", "mod": "&b[Mod] &f", "admin": "&c[Quản trị] &f"},
        "welcome": "&eChào mừng &f{DISPLAYNAME} &emới vào server! Gõ &f/menu &eđể xem mọi thứ nhé.", "welcome_plain": "&eChào mừng &f{DISPLAYNAME} &emới vào server!",
        "motd": ["&6Chào &f{PLAYER}&6, chúc bạn chơi vui ở {name}!", "&7Gõ &e/menu &7để mở bảng chọn, &e/rules &7để xem luật."],
        "motd_plain": ["&6Chào &f{PLAYER}&6, chúc bạn chơi vui ở {name}!", "&7Đặt nhà bằng &e/sethome&7, sang chỗ bạn bè bằng &e/tpa TÊN&7."],
        "motd_island": ["&6Chào &f{PLAYER}&6, chúc bạn chơi vui ở {name}!", "&7Gõ &e/{island} &7để có đảo riêng{tasks}.", "&7Mọi thứ khác: &e/menu&7. Luật: &e/rules&7."], "motd_tasks": ", đứng trên đảo gõ &e/{island} challenges &7để xem những việc đầu tiên",
        "motd_shared": ["&6Chào &f{PLAYER}&6, chúc bạn chơi vui ở {name}!", "&7Cả nhóm ở chung một đảo. Người đầu tiên gõ &e/{island} &7để tạo đảo, những người khác chờ mời rồi bấm Chấp nhận.", "&7Mọi thứ khác: &e/menu&7. Luật: &e/rules&7."],
        "motd_hearts": "&7Hạ được ai thì cướp một tim của người đó, thua thì mất một tim. Xem số tim: &e/hearts&7.",
        "motd_plots": ["&6Chào &f{PLAYER}&6, chúc bạn chơi vui ở {name}!", "&7Gõ &e/plotme auto &7để nhận một lô đất riêng, &e/plotme home &7để về lô của mình.", "&7Sang chỗ bạn bè bằng &e/tpa TÊN&7. Luật: &e/rules&7."],
        "rules": ["&6Luật của {name}", "&71. &fNói chuyện tử tế, không chửi bới, không spam.", "&72. &fKhông hack, không dùng client gian lận.", "&73. &fKhông trộm đồ, không phá công trình của người khác.", "&74. &fCó tranh chấp thì để ban quản trị xử lý. Cần giúp thì gõ &e/helpop&f.", "&8Đây không phải dịch vụ chính thức của Minecraft, không được Mojang hay Microsoft phê duyệt hoặc liên kết."],
        "online": "Đang chơi", "hologram": ["&6&l{name}", "&fGõ &e/menu &fhoặc bấm vào người hướng dẫn"], "hologram_plain": ["&6&l{name}", "&fChúc bạn chơi vui!"], "hologram_island": ["&6&l{name}", "&fGõ &e/{island} &fđể có đảo riêng", "&fBấm vào người hướng dẫn để xem mọi thứ"], "hologram_shared": ["&6&l{name}", "&fCả nhóm chung một đảo: &e/{island}", "&fBấm vào người hướng dẫn để xem mọi thứ"], "guide": "<gold>Hướng dẫn</gold>", "menu": "&8{name}",
        "sections": {"Blocks": "Khối xây dựng", "Decoration": "Trang trí", "Dyes": "Thuốc nhuộm", "Farming": "Nông sản", "Food": "Đồ ăn", "Miscellaneous": "Đồ lặt vặt", "Mobs": "Đồ rơi từ quái", "Ores": "Khoáng sản", "Redstone": "Đá đỏ", "Workstations": "Bàn chế tạo"},
        "buttons": {"spawn": ("&aVề spawn", "Quay lại chỗ ban đầu"), "home": ("&aVề nhà", "Đặt nhà bằng /sethome"), "shop": ("&6Cửa hàng", "Mua và bán đồ"), "kit": ("&eQuà mỗi ngày", "Bánh mì và đuốc, mỗi ngày một lần"), "claim": ("&eGiữ đất", "Cách bảo vệ công trình của bạn"), "tpa": ("&bSang chỗ bạn bè", "Gõ /tpa TÊN"), "rules": ("&fLuật server", "Đọc qua một lần nhé"),
                    "island": ("&aĐảo của bạn", "Về đảo hoặc tạo đảo mới"), "level": ("&eCấp đảo", "Đảo của bạn đến đâu rồi?"), "tasks": ("&aNhiệm vụ đảo", "Việc nhỏ có thưởng, đứng trên đảo rồi mở"), "town": ("&aThị trấn", "Gõ /t new TÊN để lập, /t list để tìm thị trấn"), "bedwars": ("&cBedWars", "Vào một trận"), "skills": ("&dKỹ năng", "Cấp kỹ năng của bạn"), "quests": ("&eNhiệm vụ", "Những việc có thể làm"), "team": ("&bMời bạn vào đảo", "Chơi chung một đảo với bạn bè")},
        "teamhelp": ["&6Chơi chung một đảo", "&f1. Đứng trên đảo của mình, gõ &e/{island} team invite TÊN&f. Bạn đó phải đang online.", "&f2. Bạn đó bấm Chấp nhận, rồi Xác nhận. Lỡ đóng bảng thì gõ &e/{island} team accept &fđể mở lại.", "&fMỗi đảo đủ chỗ cho {team} người. Ai vào đảo chung thì bỏ đảo cũ của mình."],
        "claimhelp": ["&6Cách giữ đất", "&f1. Cầm xẻng vàng trên tay.", "&f2. Gõ &e/claim 5&f: mỗi phía 5 ô là của bạn. Hoặc bấm chuột phải vào hai góc đối diện.", "&f3. &e/trust TÊN &fđể bạn bè cùng xây."],
    },
}

# The page of /help: (what must be there, what to type, what it does). A need that begins with ! is a kind that does not have it.
HELP = (
    ("deluxemenus", "/menu", ("a page with buttons for everything", "bảng chọn có mọi thứ")),
    ("island", "/{island}", ("your island; the first time it makes one", "về đảo của bạn, lần đầu là tạo đảo")),
    ("island shared", "/{island}", ("the island of all of us; the first one makes it", "về đảo chung, người đầu tiên gõ là tạo đảo")),
    ("island team", "/{island} team invite NAME, /{island} team accept", ("invite a friend to your island, say yes to an invitation", "mời bạn vào đảo của mình, nhận lời mời")),
    ("island challenges", "/{island} challenges", ("tasks with rewards, on your island", "nhiệm vụ có thưởng, đứng trên đảo rồi gõ")),
    ("island level", "/{island} level", ("how far your island is", "đảo của bạn được cấp mấy")),
    ("plotme", "/plotme auto, /plotme home", ("get a plot, go back to it", "nhận một lô đất, về lô của mình")),
    ("towny", "/t new NAME, /t list", ("found a town, look for one", "lập thị trấn, tìm thị trấn")),
    ("bedwars", "/bw autojoin", ("into a round of BedWars", "vào một trận BedWars")),
    ("essentials", "/spawn", ("back to the start", "về chỗ ban đầu")),
    ("!lobby", "/sethome, /home", ("set a home, go home", "đặt nhà, về nhà")),
    ("!lobby", "/tpa NAME, /tpaccept", ("visit a player, let him come", "xin sang chỗ một người, đồng ý cho sang")),
    ("griefprevention", "/claim 5, /trust NAME", ("protect your land, let a friend build", "giữ đất của mình, cho bạn cùng xây")),
    ("betterrtp", "/rtp", ("to a random place far away", "đến một nơi ngẫu nhiên thật xa")),
    ("economyshopgui", "/shop", ("buy and sell", "mua và bán")),
    ("!lobby", "/balance, /pay NAME 50", ("your money, give some to a player", "xem tiền, chuyển tiền cho người khác")),
    ("!lobby", "/kit daily", ("the gift of the day", "quà mỗi ngày")),
    ("auraskills", "/skills", ("your skills", "kỹ năng của bạn")),
    ("lifestealz", "/hearts", ("how many hearts you have", "bạn có mấy tim")),
    ("axtrade", "/trade NAME", ("trade safely", "đổi đồ an toàn")),
    ("gsit", "/sit", ("sit down", "ngồi xuống")),
    ("essentials", "/msg NAME TEXT, /r TEXT", ("write to one player, answer", "nhắn riêng, trả lời")),
    ("essentials", "/helpop TEXT", ("ask the team for help", "nhờ ban quản trị giúp")),
    ("essentials", "/rules", ("the rules", "luật của server")),
)


def help_page(plan: dict) -> str:
    """EssentialsX shows this file instead of its own list, which is long, half in English, and names every plugin."""
    vi, has, command = plan["language"] == "vi", set(plan["plugins"]), server_arrival.island_command(plan["plugins"])
    has |= {f"island {x}" for x, addon in (("challenges", "challenges"), ("level", "level")) if addon in has and command} | ({"island shared" if plan.get("islands") == "one" else "island", "island team"} if command else set())
    lines = [f"&e{what.replace('{island}', command)}&f: {why[vi]}" for need, what, why in HELP if (need[1:] != plan["kind"] if need[0] == "!" else need in has)]
    if vi:
        lines = ["&6Các lệnh hay dùng", *(x.replace("NAME", "TÊN").replace("TEXT", "LỜI NHẮN") for x in lines)]      # the line above every page has no title in Vietnamese
    return "\n".join(lines) + "\n"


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
    for ident, (players, team, leaders) in MORE_RIGHTS.items():
        if ident in has:
            default += players
            mod += team
            admin += leaders
    return {"default": default, "vip": vip, "mod": mod, "admin": admin}


# plugin: (every player, the team, the leaders). What is not here works for everybody, or only from the window of the server.
MORE_RIGHTS = {
    "grimac": ([], ["grim.alerts", "grim.alerts.enable-on-join"], ["grim.performance", "grim.profile"]),
    "minertrack": ([], ["minertrack.notify", "minertrack.check"], ["minertrack.use", "minertrack.logs"]),
    "word-guard": ([], ["wordguard.notify"], ["wordguard.admin"]),
    "maintenance": ([], ["maintenance.bypass"], ["maintenance.admin"]),
    "gsit": ([], ["GSit.Kick.Sit", "GSit.Kick.Pose"], []),
    "axgraves": ([], [], ["axgraves.list.other", "axgraves.tp"]),
    "betterrtp": (["betterrtp.use", "betterrtp.world.world"], [], ["betterrtp.player", "betterrtp.info"]),
    "invsee": ([], ["invseeplusplus.invsee.view", "invseeplusplus.endersee.view", "invseeplusplus.tabcomplete"], ["invseeplusplus.invsee.edit", "invseeplusplus.endersee.edit"]),
    "imageframe": ([], [], ["imageframe." + n for n in ("create", "create.animated", "get", "delete", "refresh", "rename", "giveinvisibleframe", "admindelete")]),
    "multiverse": ([], [], ["multiverse.core." + n for n in ("list.worlds", "create", "import", "load", "info", "modify", "spawn.set", "confirm")] + ["multiverse.teleport.*"]),
    "skinsrestorer": (["skinsrestorer.player"], [], ["skinsrestorer.command.set.other"]),
    "bluemap": ([], [], ["bluemap.status", "bluemap.start", "bluemap.stop", "bluemap.maps"]),
    "ajleaderboards": ([], [], ["ajleaderboards.use"]),
    "quickshop": (["quickshop.player"], ["quickshop.other.open"], ["quickshop.moderator", "quickshop.create.admin", "quickshop.unlimited"]),
    "smartspawner": ([], [], ["smartspawner.command." + n for n in ("use", "give", "list", "near")]),
    "lifestealz": (["lifestealz." + n for n in ("help", "withdraw", "revive", "viewrecipes", "viewhearts")], [], ["lifestealz.admin." + n for n in ("setlife", "giveitem", "revive", "graceperiod")]),
    "evenmorefish": (["emf." + n for n in ("help", "shop", "sellall", "top", "next", "journal", "toggle", "gui", "use_rod")], [], ["emf.admin"]),
    "plotme": (["plotme.use"], [], ["plotme.admin"]),
    "catamines": ([], [], ["catamines." + n for n in ("create", "set", "unset", "reset", "list", "gui", "info", "flag", "teleport", "select")]),
}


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
        "respawn-at-home": (playing, "after death back home, without a home to the spawn"), "starting-balance": ((400, "enough to found a town at once, which costs 250") if "towny" in has and version_of_plan(plan) != OLD else (100 if playing else 0, "enough for the first purchase")),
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
                          + shop_sections(plan),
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
    out.update(more_settings(plan, vi, has))
    game = server_arrival.game_of(has)
    if game and plan.get("team"):
        together = {"world/max-islands": (1, "the whole group lives on one island, so nobody makes a second one by mistake")} if plan["islands"] == "one" else {}
        out[game] = [(f"plugins/BentoBox/addons/{game_folder(game)}/config.yml", "config.yml", {"island/max-team-size": (plan["team"], "how many friends fit on one island"), **together})]
        if game == "aoneblock" and vi and version_of_plan(plan) != OLD:
            out[game] += server_arrival.phase_files()
    return {k: v for k, v in out.items() if k in has}


def game_folder(game: str) -> str:
    return raw_table()["plugins"][game]["name"]


# The shop on 26.x: {section: its title or "" for off}. These would replace playing by buying: enchantments, potions, spawners, eggs, music.
SHOP_26 = {
    "building": ("Blocks", "Khối xây dựng"), "Building/wood": ("Wood", "Gỗ"), "Building/stone": ("Stone", "Đá"), "Building/natural": ("From nature", "Khối thiên nhiên"), "Building/decorative_blocks": ("Glass, concrete, lamps", "Kính, bê tông, đèn"),
    "combat": ("Tools and combat", "Công cụ và chiến đấu"), "Combat/tools": ("Tools", "Công cụ"), "Combat/weapons": ("Weapons", "Vũ khí"), "Combat/armor": ("Armour", "Giáp"), "Combat/redstone": ("Redstone", "Đá đỏ"),
    "decoration": ("Decoration and dyes", "Trang trí và thuốc nhuộm"), "Decoration/decorative": ("Decoration", "Trang trí"), "Decoration/dyes": ("Dyes", "Thuốc nhuộm"),
    "farming": ("Farming and food", "Nông sản và đồ ăn"), "Farming/crops": ("Farming", "Nông sản"), "Farming/food": ("Food", "Đồ ăn"),
    "mobs": ("Mob drops", "Đồ rơi từ quái"), "Mobs/mob_drops": ("Mob drops", "Đồ rơi từ quái"), "resources": ("Ores", "Khoáng sản"), "storage": ("Storage", "Đồ chứa"), "misc": ("Other things", "Đồ lặt vặt"),
    "magic": "", "Magic/enchanting": "", "Magic/potions": "", "Mobs/spawners": "", "Mobs/spawn_eggs": "", "music": "", "Z_EverythingElse": "",
}
SHOP_PAGES = {"building": {"oak_log": "Building/wood", "stone_bricks": "Building/stone", "moss_block": "Building/natural", "glass": "Building/decorative_blocks"},
              "combat": {"iron_pickaxe": "Combat/tools", "iron_sword": "Combat/weapons", "iron_chestplate": "Combat/armor", "redstone": "Combat/redstone"},
              "decoration": {"blue_candle": "Decoration/decorative", "rose_bush": "Decoration/dyes"}, "farming": {"wheat": "Farming/crops", "cooked_beef": "Farming/food"}, "mobs": {"gunpowder": "Mobs/mob_drops"}}


def shop_sections(plan: dict) -> list:
    """The files of the shop. The plugin unpacks its own only where the folder is missing: a folder with half of them or with the names of
    the other layout makes it invent the rest, and at the second start it refuses to run (seen with 7.4.0 on 26.3). So all are written."""
    vi, at, off = plan["language"] == "vi", "plugins/EconomyShopGUI/", {"enable": (False, "would replace playing by buying")}
    if version_of_plan(plan).startswith("1."):
        titles = TEXTS[plan["language"]]["sections"]
        return ([(f"{at}sections/{s}.yml", f"1-sections/{s}.yml", {"enable": (True, ""), "item/displayname": ("&a&l" + title, ""), "item/name": ("&a&l" + title, "")}) for s, title in titles.items()]
                + [(f"{at}sections/{s}.yml", f"1-sections/{s}.yml", dict(off)) for s in ("Enchanting", "Music", "Potions", "SpawnEggs", "Spawners", "Z_EverythingElse")])
    out = [(at + "LanguageFiles/lang-vi.yml", "LanguageFiles/lang-vi.yml", {f"+{k}": (v, "") for k, v in server_arrival.words()["shop"].items()})] if vi else []
    for s, title in SHOP_26.items():
        out.append((f"{at}sections/{s}.yml", f"2-sections/{s}.yml", {"enable": (True, ""), "title": ("&8" + title[vi], ""), "item/displayname": ("&a&l" + title[vi], "")} if title else dict(off)))
        page = {f"pages/page1/items/{item}/displayname": ("&a&l" + SHOP_26[to][vi], "") for item, to in SHOP_PAGES.get(s, {}).items()}
        out.append((f"{at}shops/{s}.yml", f"261-shops/{s}.yml", page | ({"pages/page1/items/spawner": (None, "")} if s == "mobs" else {})))
    return out


# Grim checks every movement. With these values it writes down what it sees and stops nobody; guard FOLDER act takes them away again.
GRIM_WATCH = {"Simulation/immediate-setback-threshold": -1, "Simulation/max-advantage": -1, "Phase/setbackvl": -1, "AirLiquidPlace/cancelvl": -1, "FabricatedPlace/cancelvl": -1, "FarPlace/cancelvl": -1, "PositionPlace/cancelvl": -1,
              "RotationPlace/cancelvl": -1, "NoSlow/setbackvl": -1, "Knockback/immediate-setback-threshold": -1, "Knockback/max-advantage": -1, "Explosion/setbackvl": -1, "TimerA/setbackvl": -1, "VehicleTimer/setbackvl": -1, "Reach/block-impossible-hits": False}
# /rtp: its titles are English in every language, and its Vietnamese has slips ("f5 giây").
RTP_TITLES_VI = {"Titles/NoDelay/Title": "&6Đang dịch chuyển...", "Titles/NoDelay/Subtitle": "&8chờ một chút", "Titles/Teleport/Title": "&6Đến nơi rồi!", "Titles/Delay/Subtitle": "&fĐi sau %time% giây, đừng di chuyển", "Titles/Cancelled/Title": "&eBạn đã di chuyển...",
                 "Titles/Cancelled/Subtitle": "&cnên chuyến đi bị hủy", "Titles/Loading/Subtitle": "&7Đang tải vùng đất mới...", "Titles/Failed/Subtitle": "&cChưa tìm được chỗ an toàn, thử lại nhé", "MessageDisplay/Delay/ActionBar/Times": []}
RTP_CHAT_VI = {"Delay": "&aĐi sau &f%time% &agiây. Đừng di chuyển!", "Moved": "&cBạn đã di chuyển, &7nên chuyến đi bị hủy.", "Cooldown": "&7Chờ thêm &c%time% &7nữa rồi hãy đi tiếp.", "Locked": "&7Bạn đã dùng hết lượt đi ngẫu nhiên.", "Already": "&7Bạn đang chuẩn bị đi rồi, chờ một chút nhé.",
               "Failed/Price": "&7Bạn cần ít nhất &c$%price% &7để đi.", "Failed/Hunger": "&7Bạn đói quá, ăn chút gì rồi hãy đi.", "NoPermission/World": "&7Ở thế giới này không dùng được lệnh này.", "NoPermission/Basic": "&7Bạn chưa được dùng lệnh này."}
GRAVE_VI = {"hologram": ["&#FF0000☠ &#FF0000&l%player% &#FF0000☠", "&#00CC00⌛ &#00FF00%despawn-time% &#00CC00⌛", "&#00AAFF%item% &fmón &8| &#00AAFF%xp% &fXP"], "gui-name": "&0Mộ của %player%", "interact/not-your-grave": "&#FFAAFFBạn chỉ mở được mộ của mình!",
            "grave-list/header": "&#FF00FF&l=== MỘ CỦA BẠN ===", "grave-list/no-graves": "&#FFAAFFBạn không có ngôi mộ nào."}


def more_settings(plan: dict, vi: bool, has: set[str]) -> dict:
    """The same for what players and owners add to a server: comfort, protection, economy, numbers."""
    quiet = (False, "no messages in the chat")
    closed = "&eServer đang tạm đóng để sửa. Quay lại sau nhé!" if vi else "&eClosed for some work. Come back in a while!"
    return {
        "grimac": [("plugins/GrimAC/config.yml", "config/en.yml", {"check-for-updates": quiet, **{name: (value, "the first days it only reports, nobody is stopped by mistake") for name, value in GRIM_WATCH.items()}})],
        "minertrack": [("plugins/MinerTrack/config.yml", "config.yml", {"check_update": quiet, "kick_strike_lightning": (False, "no show for a suspicion"),
                        "xray/commands": ({str(n): f"minertrack notify &f%player% &7{'đào nhiều mạch quặng bất thường' if vi else 'found many hidden veins'} &8(&c{n}&8)" for n in (2, 5, 10)}, "it only tells the team, no machine throws anybody out")})],
        "sonar": [("plugins/Sonar/config.yml", None, {"general/check-for-updates": quiet, "general/log-player-addresses": (False, "addresses of players are nobody's business"), "general/max-online-per-ip": (8, "brothers, sisters and internet cafes share one address"),
                   "verification/timing": ("DURING_ATTACK", "new players are only examined while an attack runs")})],
        "word-guard": [("plugins/WordGuard/config.yml", "config.yml", {"action": ("hide", "the others see stars, the talk goes on"), "mild-words": (False, "weak words only for servers with small children"),
                        **({"texts/blocked": ("&eTin nhắn chưa được gửi. Nói lại cho lịch sự nhé.", ""), "texts/team": ("&6{player} &evừa nói tục {count} lần trong ít phút.", "")} if vi else {})})],
        "maintenance": [("plugins/Maintenance/config.yml", "config.yml", {"language": ("vi" if vi else "en", "language"), "update-checks": quiet, "ping-message/messages/default": ([re.sub("&e", "<yellow>", closed)], "what the server list says while the door is closed"),
                         "player-count-message/messages/default": ("<red>" + ("Đang sửa" if vi else "Closed"), ""), "player-list-hover-message/messages/default": ("<yellow>" + ("Server đang tạm đóng" if vi else "Closed for some work"), "")})],
        "gsit": [("plugins/GSit/config.yml", "config.yml", {"Options/check-for-update": quiet})],
        "axgraves": [("plugins/AxGraves/config.yml", "config.yml", {"despawn-time-seconds": (1800, "half an hour to find the way back"), "interact-only-own": (True, "nobody empties the grave of somebody else"), "update-notifier/enabled": quiet}),
                     ("plugins/AxGraves/messages.yml", "messages.yml", {"death-message/enabled": (True, "tells where the grave is"), "death-message/message": ("&#FFAAAA" + ("Mộ của bạn ở" if vi else "Your grave is at") + " &f%world% %x%, %y%, %z%", ""), **({k: (v, "") for k, v in GRAVE_VI.items()} if vi else {})})],
        "axtrade": [("plugins/AxTrade/config.yml", "config.yml", {"update-notifier/enabled": quiet})],
        "betterrtp": [("plugins/BetterRTP/config.yml", "config.yml", {"Language-File": ("vi.yml" if vi else "en.yml", "language"), "Settings/DisableUpdater": (True, "no messages in the chat"), "Default/MaxRadius": (4000, "far enough for free land"), "Default/MinRadius": (500, "not into the gardens around the spawn"),
                       **{f"Settings/Respect/{name}": (True, "never into the land of others") for name, ident in (("GriefPrevention", "griefprevention"), ("WorldGuard", "worldguard"), ("Towny", "towny")) if ident in has}})] + ([("plugins/BetterRTP/effects.yml", "effects.yml", {k: (v, "") for k, v in RTP_TITLES_VI.items()}), ("plugins/BetterRTP/lang/vi.yml", "lang/vi.yml", {f"Messages/{k}": (v, "") for k, v in RTP_CHAT_VI.items()})] if vi else []),
        "imageframe": [("plugins/ImageFrame/config.yml", "config.yml", {"Updater": quiet, "UploadService/Enabled": (False, "it would open one more port to the internet; links to pictures work without it")})],
        "ajleaderboards": [("plugins/ajLeaderboards/config.yml", "config.yml", {"enable-updater": quiet})],
        "quickshop": [("plugins/QuickShop-Hikari/config.yml", "config.yml", {"game-language": ("vi-VN" if vi else "default", "language of the shop"), "updater": quiet, "auto-report-errors": (False, "nothing is sent to others without asking"),
                       "use-crowdin-ota": (False, "no download of all languages at every start"), "enabled-languages": (["en-US", "vi-VN"], "")})],
        "smartspawner": [("plugins/SmartSpawner/config.yml", "config.yml", {"language": ("vi_VN" if vi else "en_US", "language")})],
        "lifestealz": [("plugins/LifeStealZ/config.yml", "config.yml", {"checkForUpdates": quiet, "lang": ("vi-VN" if vi else "en-US", "language"), "looseHeartsToNature": (False, "a fall or a creeper costs no heart, only a fight does")})],
        "evenmorefish": [("plugins/EvenMoreFish/config.yml", "config.yml", {"locale": ("vi" if vi else "en", "language")})],
        "towny": [("plugins/Towny/settings/config.yml", None, {"language/language": ("vi-VN.yml", "language")})] if vi else [],
        "plotme": [("plugins/PlotMe/config.yml", "config.yml", {"update-check": quiet})],
        "pvpmanager": [("plugins/PvPManager/config.yml", "config.yml", {"Update Check/Enabled": quiet})],
    }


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
    if closed(plan):
        out["white-list"] = (True, "friends only: add names with /whitelist add NAME")
        out["enforce-whitelist"] = (True, "also for those who are already inside")
    elif version_of_plan(plan) != OLD:
        out["white-list"] = (False, "everybody may join; without this line Minecraft 26.3 lets nobody in")
    if island(plan):
        out["level-type"] = ("minecraft:flat", "an empty world around the small arrival island; the islands of the players have worlds of their own")
        out["generator-settings"] = (server_arrival.EMPTY, "")
        out["generate-structures"] = (False, "no villages in the empty world")
    if kind in ("lobby", "creative", "boxpvp"):
        out["level-type"] = ("minecraft:flat", "flat ground until your own map is in")
        out["generate-structures"] = (False, "no villages in the flat world")
    return out


def paper_settings(plan: dict) -> dict[str, tuple]:
    out = {"environment/optimize-explosions": (True, "TNT costs less"), "misc/redstone-implementation": ("ALTERNATE_CURRENT", "same redstone, less work for the server"), "collisions/max-entity-collisions": (4, "crowded farms cost less")}
    if plan["kind"] in ("survival", "smp", "rpg"):
        out.update({"anticheat/anti-xray/enabled": (True, "hides ores from x-ray packs"), "anticheat/anti-xray/engine-mode": (1, "the cheap variant")})
        if version_of_plan(plan) != OLD and ((plan["host_gb"] or 0) >= 12 or plan["heap_mb"] >= 6144):
            out["anticheat/anti-xray/engine-mode"] = (2, "this computer is strong enough to mix false ores under the real ones")
    return out


def menu_file(plan: dict) -> str:
    """The /menu window. Buttons only for what is installed."""
    t, has = TEXTS[plan["language"]], set(plan["plugins"])
    wanted: list[tuple] = [("spawn", "COMPASS", "spawn")]
    if island_command := server_arrival.island_command(has):
        wanted += [("island", "GRASS_BLOCK", island_command)] + [(b, m, f"{island_command} {c}") for b, m, c in (("level", "EXPERIENCE_BOTTLE", "level"), ("tasks", "WRITABLE_BOOK", "challenges")) if {"tasks": "challenges"}.get(b, b) in has]
        if version_of_plan(plan) != OLD:
            wanted.append(("team", "PLAYER_HEAD", None))
    if "bedwars" in has:
        wanted += [("bedwars", "RED_BED", "bw autojoin")]
    if plan["kind"] != "lobby":
        wanted += [("home", "OAK_DOOR", "home"), ("tpa", "ENDER_PEARL", None)]
    wanted += [(b, m, c) for b, m, c, need in (("shop", "EMERALD", "shop", "economyshopgui"), ("claim", "GOLDEN_SHOVEL", None, "griefprevention"), ("town", "BELL", None, "towny"), ("skills", "DIAMOND_SWORD", "skills", "auraskills"), ("quests", "WRITABLE_BOOK", "quests list", "quests")) if need in has]
    if plan["kind"] != "lobby":
        wanted.append(("kit", "CHEST", "kit daily"))
    wanted.append(("rules", "BOOK", "rules"))
    slots = [10 + i for i in range(7)] + [19 + i for i in range(7)] if len(wanted) > 7 else [10 + i + (7 - len(wanted)) // 2 for i in range(len(wanted))]
    items: dict = {}
    for (button, material, command), slot in zip(wanted, slots):
        title, text = t["buttons"][button]
        # two ticks later: otherwise the window that a command opens is closed together with this one
        does = ["[close]"] + ([f"[player] {command}<delay=2>"] if command else [f"[message] {x}" for x in (t["claimhelp"] if button == "claim" else [x.replace("{island}", island_command).replace("{team}", str(plan.get("team", TEAM))) for x in t["teamhelp"]] if button == "team" else ["&e" + text])])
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
    new, command = version_of_plan(plan) != OLD, server_arrival.island_command(has)
    if new and "luckperms" in has and plan["language"] == "vi":         # en is what LuckPerms shows to everybody whose own language it does not have
        out["plugins/LuckPerms/translations/custom/en.properties"] = "".join(f"{k}={v}\n" for k, v in server_arrival.words()["luckperms"].items())
    if new and command:
        out.update(server_arrival.island_words(has, plan["language"], plan.get("islands") == "one"))
    if "essentials" in has:
        greeting = t["motd_shared" if command and new and plan.get("islands") == "one" else "motd_island" if command and new else "motd_plots" if plots(plan) else "motd" if menu else "motd_plain"]
        out["plugins/Essentials/motd.txt"] = text([*greeting, *([t["motd_hearts"]] if "lifestealz" in has and new else [])]).replace("{tasks}", t["motd_tasks"] if "challenges" in has else "").replace("{island}", command)
        if new:
            out["plugins/Essentials/help.txt"] = help_page(plan)
        if new and plan["language"] == "vi":
            out["plugins/Essentials/messages/messages_vi.properties"] = server_arrival.essentials_words()
        out["plugins/Essentials/rules.txt"] = text(t["rules"])
        items = ["stone_sword 1", "stone_pickaxe 1", "stone_axe 1", "bread 16", "torch 16"] + (["golden_shovel 1"] if "griefprevention" in has else [])
        out["plugins/Essentials/kits.yml"] = "# delay is in seconds; -1 means once per player\n" + "\n".join(to_yaml({"kits": {"starter": {"delay": -1, "items": items}, "daily": {"delay": 86400, "items": ["bread 8", "torch 8"]}}})) + "\n"
    if "tab" in has:
        out["plugins/TAB/groups.yml"] = "# The rank comes from LuckPerms, so nothing has to be written twice.\n" + "\n".join(to_yaml({"_DEFAULT_": {"tabprefix": "%luckperms-prefix%", "tagprefix": "%luckperms-prefix%", "customtabname": "%player%", "tabsuffix": "%luckperms-suffix%", "tagsuffix": "%luckperms-suffix%"}})) + "\n"
    if menu:
        out["plugins/DeluxeMenus/gui_menus/menu.yml"] = menu_file(plan)
        out["plugins/DeluxeMenus/config.yml"] = "\n".join(to_yaml({"check_updates": False, "debug": "LOW", "gui_menus": {"menu": {"file": "menu.yml"}}})) + "\n"
    if plots(plan):
        out["bukkit.yml"] = "# PlotMe makes the main world\n" + "\n".join(to_yaml({"worlds": {"world": {"generator": "PlotMe"}}})) + "\n"
    if "challenges" in has:
        out.update(server_arrival.task_files(has, plan["language"]))
        if plan["language"] == "vi":
            out["plugins/BentoBox/locales/Challenges/vi.yml"] = "\n".join(to_yaml(server_arrival.words()["challenges"])) + "\n"
    return out


WHY_VI = {
    "everybody may join; without this line Minecraft 26.3 lets nobody in": "ai cũng vào được; thiếu dòng này thì Minecraft 26.3 không cho ai vào", "this computer is strong enough to mix false ores under the real ones": "máy đủ mạnh để trộn quặng giả lẫn vào quặng thật",
    "stops flying and other impossible movement": "chặn bay và những cách di chuyển không thể có",
    "the first days it only reports, nobody is stopped by mistake": "mấy ngày đầu chỉ báo lại, không chặn nhầm ai", "no show for a suspicion": "mới nghi ngờ thì không làm rùm beng", "it only tells the team, no machine throws anybody out": "chỉ báo cho ban quản trị, máy không tự đuổi ai",
    "addresses of players are nobody's business": "địa chỉ mạng của người chơi là chuyện riêng của họ", "brothers, sisters and internet cafes share one address": "anh em một nhà hoặc quán net dùng chung một địa chỉ", "new players are only examined while an attack runs": "chỉ kiểm tra người mới khi server đang bị tấn công",
    "the others see stars, the talk goes on": "người khác chỉ thấy dấu sao, vẫn trò chuyện bình thường", "weak words only for servers with small children": "từ nhẹ chỉ lọc ở server có trẻ nhỏ", "what the server list says while the door is closed": "chữ trong danh sách server khi đang tạm đóng",
    "half an hour to find the way back": "có nửa tiếng để tìm đường quay lại", "nobody empties the grave of somebody else": "không ai lấy đồ trong mộ người khác", "tells where the grave is": "báo vị trí ngôi mộ", "far enough for free land": "đủ xa để còn đất trống", "not into the gardens around the spawn": "không rơi vào vườn nhà ai gần spawn",
    "never into the land of others": "không bao giờ vào đất của người khác", "it would open one more port to the internet; links to pictures work without it": "nếu bật thì phải mở thêm một cổng ra internet; dán link ảnh vẫn dùng được", "no download of all languages at every start": "không phải tải mọi ngôn ngữ mỗi lần bật", "nothing is sent to others without asking": "không gửi gì ra ngoài khi chưa hỏi",
    "a fall or a creeper costs no heart, only a fight does": "ngã hay bị creeper nổ thì không mất tim, chỉ thua khi đánh nhau mới mất",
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
    "after death back home, without a home to the spawn": "chết thì về nhà, chưa có nhà thì về spawn", "enough for the first purchase": "đủ mua món đầu tiên", "enough to found a town at once, which costs 250": "đủ để lập thị trấn ngay, giá 250", "the rank in front of the name": "cấp bậc đứng trước tên", "greeting for new players": "lời chào người mới", "new players arrive at the normal spawn": "người mới xuất hiện ở spawn thường",
    "the server has its own greeting": "server đã có lời chào riêng",
    "everybody arrives in the middle of the lobby": "ai vào cũng xuất hiện ở giữa sảnh",
    "tools at the first visit": "đồ nghề cho lần đầu vào", "the operator updates on purpose, not by a chat message": "tự cập nhật khi muốn, không cần tin nhắn nhắc", "messages in Vietnamese": "thông báo bằng tiếng Việt", "team first in the list": "ban quản trị đứng đầu danh sách",
    "minigames set the name colours themselves": "minigame tự đặt màu tên", "one server, no proxy": "chỉ một server, không có proxy", "language of the shop": "ngôn ngữ của cửa hàng", "how numbers are written": "cách viết số", "no messages in the chat": "không hiện thông báo trong chat", "short log": "nhật ký gọn",
    "would replace playing by buying": "bán thứ này thì người ta mua chứ không chơi nữa", "land for a house from the start": "đủ đất làm nhà ngay từ đầu", "the menu explains it": "menu đã hướng dẫn rồi", "a talkative child is not banned by a machine": "trẻ em nói nhiều không bị máy tự cấm",
    "Bedrock players join with their Xbox account": "người chơi Bedrock vào bằng tài khoản Xbox", "name in the Bedrock server list": "tên trong danh sách server Bedrock", "name in the Bedrock menu": "tên trong menu Bedrock", "language": "ngôn ngữ", "one language for all": "một ngôn ngữ cho mọi người", "name in messages": "tên trong thông báo",
    "time to type the password on a phone": "đủ thời gian gõ mật khẩu trên điện thoại", "time to think of a password": "đủ thời gian nghĩ mật khẩu", "needs a further plugin; nothing can be moved before the login anyway": "cần thêm plugin khác; chưa đăng nhập thì cũng không di chuyển đồ được", "longer than the default 5": "dài hơn mặc định là 5",
    "an empty world around the small arrival island; the islands of the players have worlds of their own": "thế giới trống quanh đảo đón khách; đảo của người chơi nằm ở những thế giới riêng", "no villages in the empty world": "không có làng trong thế giới trống",
    "how many friends fit on one island": "mỗi đảo đủ chỗ cho bao nhiêu người", "the whole group lives on one island, so nobody makes a second one by mistake": "cả nhóm chung một đảo, không ai lỡ tay tạo thêm đảo khác",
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


def with_line(text: str, name: str, value) -> str:
    try:
        return set_yaml(text, name, value)
    except Stop:
        return text.rstrip("\n") + "\n" + "\n".join(to_yaml({name: value})) + "\n"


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
                    if name[0] == "+":                                  # a line that this file does not have yet, though the plugin reads it
                        text = with_line(text, name[1:], value)
                        continue
                    text = set_yaml(text, name, value) if value is not None else re.sub(r".*@gone@.*\n?", "", set_yaml(text, name, "@gone@"))
            else:
                text = "\n".join(to_yaml(nest({k: v for k, (v, _) in values.items() if k != "config-version"}))) + "\n"
            write(path, text)
            kept[target] = {k.removeprefix("+"): [v, why] for k, (v, why) in values.items() if k != "config-version" and v is not None and not isinstance(v, dict)}
    return kept


def escape(text: str) -> str:
    """server.properties is read as Latin-1 with \\u codes."""
    return "".join(c if 32 <= ord(c) < 127 and c != "\\" else "\\u%04X" % u for c in text for u in ([ord(c)] if ord(c) < 0x10000 else struct.unpack(">HH", c.encode("utf-16-be"))))


FLAGS_OLD = ["-XX:+UseG1GC", "-XX:+UnlockExperimentalVMOptions", "-XX:MaxGCPauseMillis=200", "-XX:+DisableExplicitGC", "-XX:+AlwaysPreTouch", "-XX:G1NewSizePercent=30", "-XX:G1MaxNewSizePercent=40", "-XX:G1HeapRegionSize=8M", "-XX:G1ReservePercent=20",
             "-XX:G1HeapWastePercent=5", "-XX:G1MixedGCCountTarget=4", "-XX:InitiatingHeapOccupancyPercent=15", "-XX:G1MixedGCLiveThresholdPercent=90", "-XX:G1RSetUpdatingPauseTimePercent=5", "-XX:SurvivorRatio=32", "-XX:+PerfDisableSharedMem", "-XX:MaxTenuringThreshold=1"]
FLAGS = ["-XX:+UseG1GC", "-XX:+UseCompactObjectHeaders", *(f for f in FLAGS_OLD[1:] if "MaxGCPauseMillis" not in f and "HeapWastePercent" not in f)]      # what PaperMC recommends for 26.x, read 23 December 2026
LEFT_OUT = {"-XX:+ParallelRefProcEnabled"}                               # recommended for 1.21.11 only, and on by itself since Java 17


def flags_for(minecraft: str) -> list[str]:
    return FLAGS_OLD if minecraft.startswith("1.") else FLAGS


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
    line = f"-Xms{plan['heap_mb']}M -Xmx{plan['heap_mb']}M {' '.join(flags_for(version_of_plan(plan)))} -Dfile.encoding=UTF-8 -jar paper.jar --nogui"

    def fill(text: str) -> str:
        return text.replace("@LINE@", line).replace("@JAVA@", str(java)).replace("@PAGE@", f"https://adoptium.net/temurin/releases/?version={java}")
    return {"start.sh": fill(START_SH), "start.command": START_COMMAND, "start.bat": fill(START_BAT).replace("\n", "\r\n")}


def guide(data: dict, plan: dict, kept: dict) -> str:
    """The page for the owner, in their language."""
    vi = plan["language"] == "vi"
    ranks = "".join(f"| {TEXTS[plan['language']]['prefix'][g].strip()[2:].replace('&f', '').strip()} | `{g}` | {x} |\n" for g, x in zip(GROUPS, (
        ("chơi bình thường", "thêm 2 nhà, đổi tên hiển thị, chat màu; không có lợi thế khi đánh nhau", "đuổi, cấm chat, cấm tạm, xem ai phá đồ", "cấm hẳn, đổi chế độ, cho đồ, hoàn tác phá hoại; không tự cấp quyền được") if vi else
        ("normal playing", "2 more homes, nickname, coloured chat; no advantage in a fight", "kick, mute, temporary ban, see who broke what", "ban, game modes, give items, undo griefing; cannot hand out ranks"))))
    rows = [(name, v, why) for name, (v, why) in server_properties(plan).items() if why] + [(f"Paper {name}", v, why) for name, (v, why) in paper_settings(plan).items()]
    rows += [(f"{f.removeprefix('plugins/')} {name}", v, why) for f, vs in kept.items() for name, (v, why) in vs.items() if why]
    changed = "".join(f"| {name} | `{v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}` | {WHY_VI[why] if vi else why} |\n" for name, v, why in rows)
    plugins = "".join(f"- **{p['name']}** {p['version']}: {p['why'][plan['language']]}. {p['page']}\n" for p in (data["plugins"][i] for i in plan["plugins"]))
    todo = "".join(f"- {n}\n" for n in [*plan["open"], *plan["notes"], *plan.get("more", [])])
    how = ""
    if plan["bedrock"]:
        how = ("**Vào bằng điện thoại, máy tính bảng:** Minecraft bản điện thoại (Bedrock), bấm Chơi, thẻ Máy chủ, kéo xuống cuối, Thêm máy chủ. Địa chỉ: địa chỉ của server; cổng: `19132`. Cùng Wi-Fi thì gõ địa chỉ của máy chạy server, dạng `192.168...`, không gõ `localhost`. Đăng nhập tài khoản Microsoft miễn phí là đủ, không cần mua thêm bản Java. "
                  "Tên của họ có dấu chấm ở đầu. Máy Xbox, PlayStation và Switch không có nút Thêm máy chủ.\n" if vi else
                  "**Join with a phone or tablet:** Minecraft for phones (Bedrock), Play, the tab Servers, scroll to the end, Add Server. Address: the address of the server; port: `19132`. In the same Wi-Fi type the address of the computer that runs the server, like `192.168...`, not `localhost`. A free Microsoft account is enough, nobody has to buy the Java edition. "
                  "Their names begin with a dot. Xbox, PlayStation and Switch have no button to add a server.\n")
    command = server_arrival.island_command(plan["plugins"])
    if command:
        invite = (f" Đứng trên đảo, mời bạn đang online: `/{command} team invite TÊN`; bạn đó bấm Chấp nhận rồi Xác nhận (lỡ đóng bảng thì gõ `/{command} team accept`). Mỗi đảo đủ chỗ cho {plan['team']} người (`max-team-size` trong `plugins/BentoBox/addons/{game_folder(server_arrival.game_of(plan['plugins']))}/config.yml`)." if vi else
                  f" On your island invite a friend who is online: `/{command} team invite NAME`; the friend clicks Accept, then Confirm (closed the window? `/{command} team accept` opens it again). {plan['team']} people fit on one island (`max-team-size` in `plugins/BentoBox/addons/{game_folder(server_arrival.game_of(plan['plugins']))}/config.yml`).") if plan.get("team") else ""
        mine = ("để tạo đảo chung cho cả nhóm; chỉ một người gõ, những người khác chờ mời" if vi else "for the island of the whole group; one person types it, the others wait for the invitation") if plan.get("islands") == "one" else "để có đảo riêng" if vi else "for an island of your own"
        first = (f"**Việc đầu tiên trong game:** gõ `/{command}` {mine}" + (f", đứng trên đảo gõ `/{command} challenges` để xem nhiệm vụ" if "challenges" in plan["plugins"] else "") + "." + invite + " Mọi thứ khác nằm trong `/menu`.\n" if vi else
                      f"**First thing in the game:** type `/{command}` {mine}" + (f", then on the island `/{command} challenges` for the tasks" if "challenges" in plan["plugins"] else "") + "." + invite + " Everything else is in `/menu`.\n")
        how += first
    if vi:
        return f"""# {plan['name']}

**Bật server:** Windows bấm đúp `start.bat`, Linux `./start.sh`, macOS bấm đúp `start.command`. **Tắt:** gõ `stop` trong cửa sổ đó, đừng bấm dấu X.
**Vào chơi:** Minecraft {data['minecraft']}, Multiplayer, Direct Connection, gõ `localhost` (cùng máy) hoặc địa chỉ của server.
{how}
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
{how}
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
    if (folder / "world" / "level.dat").exists() or (folder / "world" / "dimensions").exists():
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
    if island(plan):
        for name, body in server_arrival.pack(data["minecraft"]).items():
            file = folder / "world" / "datapacks" / "spawn" / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(body)
    write(folder / "server.properties", "".join(f"{k}={escape(str(v).lower() if isinstance(v, bool) else str(v))}\n" for k, (v, _) in server_properties(plan).items()))
    paper = {k: v for k, (v, _) in paper_settings(plan).items()}
    form = 33 if mc_versions.order(data["minecraft"]) >= (26, 4) else 31    # the number Paper gives to the shape of this file
    write(folder / "config" / "paper-world-defaults.yml", "\n".join(to_yaml({"_version": form, **nest(paper)})) + "\n")
    kept["config/paper-world-defaults.yml"] = {k: [v, why] for k, (v, why) in paper_settings(plan).items()}
    for name, text in start_scripts(plan, data["java"]).items():
        (folder / name).write_bytes(text.encode("utf-8"))
        if not name.endswith(".bat"):
            (folder / name).chmod(0o755)
    write(folder / ("HUONG-DAN.md" if plan["language"] == "vi" else "GUIDE.md"), guide(data, plan, {k: v for k, v in kept.items() if not k.startswith("config/")}))
    mark = {"made_with": "server_setup.py", "plan": plan, "kept": kept, "first_start": False}
    write(folder / MARK, json.dumps(mark, ensure_ascii=False, indent=1) + "\n")
    return mark


OWN_FOLDERS = {"luckperms": "LuckPerms", "essentials": "Essentials", "tab": "TAB", "deluxemenus": "DeluxeMenus", "challenges": "BentoBox"}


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


# ---------------------------------------------------------------- the anti-cheat: first watch, then act
ALERT = re.compile(r"(?P<who>[\w.*]{2,32}) failed (?P<check>[\w ]+?) \(x?(?P<count>[\d.]+)\)", re.I)


def guard(folder: Path, mode: str | None, vi: bool) -> int:
    """Without a mode: whom Grim noticed in the logs. watch: it only writes. act: it stops impossible movement; nobody is thrown out or banned by it."""
    file = folder / "plugins" / "GrimAC" / "config.yml"
    jar = next((p["file"] for p in installed(folder) if p["name"] == "GrimAC"), None)
    if not jar:
        raise Stop("Grim is not on this server.", f"add grimac --folder {folder}")
    if not mode:
        seen: dict[str, dict[str, int]] = {}
        logs = [*sorted((folder / "logs").glob("*.log.gz"))[-14:], folder / "logs" / "latest.log"]
        for log in (x for x in logs if x.is_file()):
            text = gzip.decompress(log.read_bytes()).decode("utf-8", "replace") if log.suffix == ".gz" else log.read_text(encoding="utf-8", errors="replace")
            for m in ALERT.finditer(COLOUR.sub("", text)):
                checks = seen.setdefault(m["who"], {})
                checks[m["check"]] = checks.get(m["check"], 0) + 1
        if not seen:
            say("Grim chưa ghi ai trong nhật ký." if vi else "Grim has nobody in the logs so far.")
            return 0
        for who, checks in sorted(seen.items(), key=lambda x: -sum(x[1].values()))[:15]:
            say(f"  {who}: {sum(checks.values())}  ({', '.join(f'{k} {n}x' for k, n in sorted(checks.items(), key=lambda c: -c[1])[:4])})")
        wide = len({c for checks in seen.values() for c in checks}) and [c for c in {c for x in seen.values() for c in x} if sum(c in x for x in seen.values()) > max(2, len(seen) // 2)]
        if wide:
            say((f"Hơn nửa số người bị ghi vì {', '.join(wide)}: đó là do lag hoặc một plugin, không phải gian lận." if vi else f"More than half of them were noted for {', '.join(wide)}: that is lag or a plugin of yours, not cheating."))
        say("Người bị ghi nhiều lần trong nhiều buổi mới đáng nghi. Xem họ chơi ở chế độ khán giả rồi hãy quyết định." if vi else "Only somebody who is noted again and again on several evenings is a suspect. Watch that player as a spectator before you decide.")
        return 0
    standard = read_yaml(from_jar(jar, "config/en.yml"))
    text = file.read_text(encoding="utf-8") if file.is_file() else from_jar(jar, "config/en.yml")
    values = GRIM_WATCH if mode == "watch" else {name: read_value(standard[name]) for name in GRIM_WATCH}
    for name, value in values.items():
        text = set_yaml(text, name, value)
    write(file, text)
    if (folder / MARK).is_file():
        mark = json.loads((folder / MARK).read_text(encoding="utf-8"))
        why = "the first days it only reports, nobody is stopped by mistake" if mode == "watch" else "stops flying and other impossible movement"
        mark["kept"].setdefault("plugins/GrimAC/config.yml", {}).update({name: [value, why] for name, value in values.items()})
        write(folder / MARK, json.dumps(mark, ensure_ascii=False, indent=1) + "\n")
    if mode == "watch":
        say("Grim chỉ ghi lại, không chặn ai. Gõ  grim reload  trong cửa sổ server." if vi else "Grim only writes down what it sees and stops nobody. Type  grim reload  in the server window.")
    else:
        say("Grim giờ kéo người bay hoặc chạy quá nhanh về chỗ cũ. Nó không đuổi và không cấm ai; việc đó để ban quản trị quyết định. Gõ  grim reload  trong cửa sổ server. Ai bị kéo oan khi dùng ghế, lướt hay cutscene thì quay lại: guard FOLDER watch" if vi else
            "Grim now pulls players back who fly or run too fast. It throws nobody out and bans nobody; that stays with the team. Type  grim reload  in the server window. If seats, dashes or cutscenes of yours trip it: guard FOLDER watch")
    return 0


def read_value(text):
    """A setting as read_yaml gives it, as number or yes and no again."""
    if text in ("true", "false"):
        return text == "true"
    try:
        return float(text) if "." in text else int(text)
    except (TypeError, ValueError):
        return text


# ---------------------------------------------------------------- first start
COLOUR = re.compile(r"\x1b\[[0-9;]*m|§.")
HARMLESS = re.compile(r"No key layers|OFFLINE/INSECURE|no attempt to authenticate|While this makes|To change this, set|ADMINISTRATIVE OR ROOT|OPENING YOURSELF|MORE INFORMATION, SEE|^\*+$|latest build|release\(s\) behind|update as soon|papermc\.io|terminal features|sun\.misc|org\.joml|"
                      r"MineSkinClient without API|NMS hook for your server version|Missing userdata folder|locale file conversion|Can't keep up|Timed out waiting for world statistics|GeyserSpigotInjector|not a supported Floodgate language|Level add-on not found so level challenges|\[DecentHolograms\] Cannot retrieve World from value world!", re.I)
LINE = re.compile(r"^\[(?:[\d:]+) (INFO|WARN|ERROR|FATAL)\]: ?(.*)|^\[(?:[\d:]+)\] \[[^\]]*/(INFO|WARN|ERROR|FATAL)\]: ?(.*)")


OWN_ERROR = re.compile(r"\[[\w -]+\](?: \[|:? )(?:ERROR|SEVERE|FATAL)\b")       # a plugin that prints its own errors, in red, as a normal line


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

    def __init__(self, folder: Path, java: str, heap: int, port: int, extra: list[str], jar: str = "paper.jar"):
        self.folder, self.lines, self.at = folder, [], 0
        self.island_stands = None                                       # True or False after first_commands built one
        self.address = {k: v for k, v in read_properties(folder).items() if k in ("server-ip", "server-port")}
        self.log = (folder / "first-start.log").open("wb")
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        self.process = subprocess.Popen([java, f"-Xms{min(heap, 512)}M", f"-Xmx{heap}M", *(f for f in flags_for(minecraft_of(folder) or OLD) if "PreTouch" not in f), "-Dfile.encoding=UTF-8", *extra, "-jar", jar, "--nogui", "--host", "127.0.0.1", "--port", str(port)],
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
                self.process.wait(180)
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
    """What needs a running world: the arrival island, ground height at the spawn, guide, floating text, protection."""
    t, has, new = TEXTS[plan["language"]], set(plan["plugins"]), version_of_plan(plan) != OLD
    if island(plan):
        x, _, z = server_arrival.HERE
        server.type(f"forceload add {x - 32} {z - 32} {x + 31} {z + 31}")
        time.sleep(3)
        server.type("function spawn:build")
        time.sleep(2)
        server.type(f"execute in minecraft:overworld if block {x} {server_arrival.HERE[1] - 1} {z} minecraft:air")
        server.island_stands = bool(server.wait(r"Test failed", 10))    # the ground is no air
        server.type(f"forceload remove {x - 32} {z - 32} {x + 31} {z + 31}")
    else:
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
        command = server_arrival.island_command(has)
        lines = [s.replace("{name}", plan["name"]).replace("{island}", command) for s in t["hologram_shared" if command and new and plan.get("islands") == "one" else "hologram_island" if command and new else "hologram" if "deluxemenus" in has else "hologram_plain"]]
        sx, sz = spots["text"]
        write(folder / "plugins/DecentHolograms/holograms/welcome.yml", "\n".join(to_yaml({"location": f"world:{sx + 0.5}:{ground['text'] + 2.8}:{sz + 0.5}", "enabled": True, "pages": [{"lines": [{"content": s, "height": 0.3} for s in lines]}]})) + "\n")
        server.type("dh reload")
    if "fancynpcs" in has and "deluxemenus" in has:
        sx, sz = spots["guide"]
        for line in (f"npc create guide --type VILLAGER --location {sx + 0.5} {ground['guide']} {sz + 0.5} --world world", f"npc displayname guide {t['guide']}", "npc turn_to_player guide true", "npc action guide any_click add player_command menu"):
            server.type(line)
            time.sleep(0.5)
    if "worldguard" in has and new and not plots(plan):                  # PlotMe guards its roads itself, and a region would close the first plots
        protect(server, plan, "world", (x, round(ground["spawn"]), z))
    elif "worldguard" in has and plan["kind"] in ("lobby", "boxpvp"):
        server.type("rg flag -w world __global__ passthrough deny")
        if plan["kind"] == "lobby":
            for flag in ("pvp", "mob-spawning"):
                server.type(f"rg flag -w world __global__ {flag} deny")
    if closed(plan) and plan["owner"]:
        server.type(f"whitelist add {plan['owner']}")
    if plan["owner"] and not plan["offline"]:
        server.type(f"op {plan['owner']}")
    server.type(f"forceload remove {x} {z} {x + 3} {z + 4}")
    time.sleep(3)
    server.type("save-all")


def protect(server: Server, plan: dict, world: str, at: tuple[int, int, int]) -> None:
    """Closes the whole world where it is only a place to arrive, else the surroundings of the arrival point."""
    whole = world != "world" or island(plan) or plan["kind"] in ("lobby", "boxpvp")
    for line in server_arrival.protect(world, at, whole, fights=plan["kind"] == "boxpvp", falls=not island(plan), language=plan["language"]):
        server.type(line)
        time.sleep(0.3)


def not_enabled(names: list[str], log: list[str]) -> list[str]:
    """Those of these plugins that never said they were enabled. Parts of BentoBox call themselves BentoBox-Name in the file and Name in the log."""
    text = "\n".join(log)
    enabled, died = set(re.findall(r"Enabling ([\w+-]+) v?\(?[\d]", text)), set(re.findall(r"Error occurred while enabling ([\w+-]+)", text))
    return [n for n in names if n in died or not {n, n.removeprefix("BentoBox-")} & enabled and not any(re.search(rf"\[{re.escape(n)}\]", t) and "nabl" in t for t in log)]


def several(number: int, what: str) -> str:
    return f"{number} {what}{'' if number == 1 else 's'}"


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
    heap = room_for(a.heap or plan["heap_mb"], bool(a.heap))
    if healed := world_folders.heal(folder / read_properties(folder).get("level-name", "world")):
        say(f"The last start was ended while the world was being made; repaired: {', '.join(healed)}.")
    say("First start, one to three minutes ...")
    began, checks, world = time.time(), [], read_properties(folder).get("level-name", "world")
    server = Server(folder, java, heap, a.port, [f"-DbundlerRepoDir={a.libraries}"] if a.libraries else [])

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
                mark["first_start"], mark["protected"] = True, ["world"] if "worldguard" in plan["plugins"] and not plots(plan) else []
            elif world not in mark.get("protected", [world]) and "worldguard" in plan["plugins"] and not plots(plan):      # a spawn of mckit.py is the main world now, or WorldGuard came later
                protect(server, plan, world, spawn_of(folder) if world == "world" else (0, 0, 0))
                mark["protected"].append(world)
                time.sleep(2)
            else:
                time.sleep(3)
    finally:
        clean = server.stop()
        signal.signal(signal.SIGTERM, old or signal.SIG_DFL)
    if world in mark.get("protected", []) and island(plan) and read_properties(folder).get("gamemode") == "adventure":
        # deploy closes a spawn with this mode; people would take it to their own islands, where they have to dig
        change_property(folder, "gamemode", "survival")
        say(f"The spawn {world} is protected now, so players keep the survival mode they need on their islands (gamemode=survival).")
    lines, reports = split_reports(server.lines)
    log = [x for x in (split_log(line) for line in lines) if x]
    end = next((i for i, (_, t) in enumerate(log) if t.startswith(("Stopping server", "Stopping the server"))), len(log))
    if not ready:
        if server.process.returncode in (-9, 137) and time.time() - began < a.seconds:
            raise Stop("The system ended Java, because the computer had no memory left.", "Close other programs" + (f", or start with less: --heap {max(900, heap // 2)}" if heap > 900 else ". Less than this no server can do with."))
        raise Stop("The server did not finish starting.", "\n".join(f"{w.title}: {w.what} {w.todo}" for w in read_log("\n".join(server.lines))) or f"Look at the end of {folder / 'first-start.log'}. The last line was: {(log[:end] or [('', 'nothing')])[-1][1][:160]}. On a slow computer run the same command again: downloads are kept.")
    asleep = not_enabled([data["plugins"][i]["plugin"] for i in plan["plugins"]], [t for _, t in log])
    missing = [data["plugins"][i]["name"] for i in plan["plugins"] if data["plugins"][i]["plugin"] in asleep]
    checks.append((not missing, f"{len(plan['plugins']) - len(missing)} of {len(plan['plugins'])} plugins are enabled" + (f"; missing: {', '.join(missing)}" if missing else "")))
    log = [("ERROR" if level == "INFO" and OWN_ERROR.match(t) else level, t) for level, t in log]
    log = [x for i, x in enumerate(log) if i < end or not re.search(r"TickThread|Error executing task on Server", x[1])]      # Paper itself, when it stops while a village is being made
    bad = list(dict.fromkeys(f"{level}: {t[:220]}" for level, t in log if level != "INFO" and t.strip() and not t.startswith(("\tat ", "at ")) and not HARMLESS.search(t)))
    checks.append((not any(b.startswith(("ERROR", "FATAL")) for b in bad), f"{several(sum(b.startswith(('ERROR', 'FATAL')) for b in bad), 'error')}, {several(sum(b.startswith('WARN') for b in bad), 'warning')} to read"))
    if reports:
        died, names = any("stopped responding" in r[0] or "single server tick" in r[0] for r in reports), plugins_in([f for r in reports for f in frames(server_thread(r))])
        checks.append((not died, "this computer was too busy: the server stood still for a while. " + ("Close other programs and run the same command again" if died else "It went on by itself") + (f"; if that happens again, look at {', '.join(names)}, which stood in the report" if names else "")))
    if getattr(server, "island_stands", None) is not None:
        checks.append((server.island_stands, "the arrival island " + ("stands" if server.island_stands else "was not built: look for spawn:build in first-start.log")))
    for world in mark.get("protected", []) if "worldguard" in plan["plugins"] else []:
        safe = server_arrival.is_protected(folder, world)
        checks.append((safe, f"the arrival place in {world} is {'' if safe else 'not '}protected"))
    if "challenges" in plan["plugins"] and server_arrival.game_of(plan["plugins"]):
        empty = server_arrival.without_tasks(folder)
        checks.append((not empty, "the island tasks are " + ("missing: server_setup.py tasks FOLDER" if empty else "there")))
    lost = not_kept(folder, mark["kept"])
    count = sum(len(v) for v in mark["kept"].values())
    checks.append((not lost, f"{count - len(lost)} of {count} settings were kept by the plugins"))
    checks.append((clean, "the server stopped cleanly" if clean else "the server did not stop by itself; run the same command again"))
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
    ("Unsupported API version", r"Unsupported API version", "The plugin was made for a newer Minecraft than this server runs.", "Take the version of the plugin for the Minecraft of this server."),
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
    ("The world was made only half", r"Unable to read or access the world gen settings file for dimension (\S+?)\.? ", "The server was ended while it made its world, and now a dimension lacks one file. Nothing is lost.", "Start it once more: the start that failed has written what was missing. If the line comes again, the dimension it names needs the file data/minecraft/world_gen_settings.dat; copy it from world/dimensions/minecraft/overworld."),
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


def read_log(text: str, data: dict | None = None) -> list[Finding]:
    """What is wrong according to a log. `check`, the first start and the MCP tool mc_diagnose_server_log all use this one reader."""
    import mythic_kit
    named = mc_versions.read(text[:200_000]) if data is None else None  # a log says itself which Minecraft it is from
    data = data or table(named["version"] if named and named["version"] in raw_table()["versions"] else None)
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


def fill_tasks(folder: Path, language: str) -> int:
    """For an island server whose task list is empty: this tool did not fill it before 23 December 2026."""
    found = server_arrival.addons(folder)
    if "challenges" not in found or not server_arrival.game_of(found):
        raise Stop("This server has no island tasks: the addon Challenges is not on it.", f"add challenges --folder {folder}")
    if not server_arrival.without_tasks(folder):
        raise Stop("This server has tasks already; nothing was changed.", "Change them in the game, as operator: /bsbadmin challenges")
    files = own_files({"kind": "skyblock", "name": "", "language": language, "plugins": found, "minecraft": minecraft_of(folder) or OLD})
    written = [name for name, text in files.items() if not (folder / name).exists() and not write(folder / name, text)]
    say(f"{sum('/Challenge/' in name for name in written)} tasks in {sum('/ChallengeLevel/' in name for name in written)} steps are there after the next start: /{server_arrival.island_command(found)} challenges. The server must be off while this is written.")
    return 0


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
    if server_arrival.without_tasks(folder):
        out.append(Finding("RISK", "The list of island tasks is empty", "The addon Challenges is there, but nobody gave it tasks: players read that there are none.", "Stop the server, then: server_setup.py tasks FOLDER"))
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
    left = [f for f in ("bukkit.yml", "spigot.yml") if (folder / f).is_file()]
    if left and mc_versions.order(minecraft_of(folder) or OLD) >= (26, 4):
        out.append(Finding("NOTE", f"{' and '.join(left)}: not read any more", "Since 26.4 these settings stand in config/paper-global.yml and config/paper-world-defaults.yml.", "Change them there. Where each one went: MOVED in scripts/spigot_bukkit_auditor.py."))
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


def change_property(folder: Path, name: str, value: str) -> None:
    file = folder / "server.properties"
    file.write_text("".join(f"{name}={value}\n" if x.split("=", 1)[0].strip() == name else x for x in file.read_text(encoding="latin-1").splitlines(keepends=True)), encoding="latin-1")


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


def free_memory() -> int:
    """MB that programs can still get, 0 when this system does not say it. A container may have less than its computer."""
    try:
        if os.name == "nt":
            import ctypes
            state = (ctypes.c_ulonglong * 8)(64)                        # MEMORYSTATUSEX: its length and the load share the first number, free memory is the third
            return state[2] >> 20 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state)) else 0
        if platform.system() == "Darwin":
            said = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=10).stdout
            pages = sum(int(n) for n in re.findall(r"Pages (?:free|inactive|speculative|purgeable):\s+(\d+)", said))
            return pages * int(re.search(r"page size of (\d+)", said)[1]) >> 20
        free = int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) >> 10
        limit, used = (Path("/sys/fs/cgroup", name) for name in ("memory.max", "memory.current"))
        if limit.is_file() and used.is_file() and limit.read_text().strip().isdigit():
            free = min(free, int(limit.read_text()) - int(used.read_text()) >> 20)
        return max(free, 0)
    except (OSError, TypeError, ValueError, AttributeError, subprocess.SubprocessError):
        return 0


BESIDE = 500                                                            # MB that Java takes besides its heap, with twenty plugins


def room_for(heap: int, asked: bool) -> int:
    """The heap for this start, before Java begins: with too little memory the whole computer stands still, or the system ends the server
    in the middle of making its world. Without a wish of the user it gets what is there."""
    free = free_memory()
    if not free or heap + BESIDE <= free:
        return heap
    fits = (free - BESIDE) // 100 * 100
    if asked or fits < 1200:
        raise Stop(f"Only {free} MB of memory are free, and this start wants {heap} MB for Java and about {BESIDE} MB beside it. Nothing was started.",
                   "Close other programs, the game and the browser first" + (f", or start with less: --heap {fits}" if fits >= 900 else "") + ". A server that is already running counts too.")
    say(f"Only {free} MB of memory are free, so this start gets {fits} MB instead of {heap}. That is enough for the setup. Close other programs before people play.")
    return fits


def check(target: Path, java: int | None = None) -> list[Finding]:
    if target.is_file():
        text = gzip.decompress(target.read_bytes()).decode("utf-8", "replace") if target.suffix == ".gz" else target.read_text(encoding="utf-8", errors="replace")
        return read_log(text)
    if not target.is_dir():
        raise Stop(f"There is nothing at {target}.", "Name the server folder or a log file.")
    data, names = table_of(target), {n for p in installed(target) for n in p["names"]}
    mark = json.loads((target / MARK).read_text(encoding="utf-8")) if (target / MARK).is_file() else None
    out = [*check_plugins(target, data, java_version(java_for(target, data["java"])) if java is None else java), *check_rights(target, mark), *check_settings(target, names)]
    log = target / "logs" / "latest.log"
    if log.is_file():
        out += read_log(log.read_text(encoding="utf-8", errors="replace"), data)
    return sorted(out, key=lambda f: ("BREAKS", "RISK", "NOTE").index(f.level))


def show(findings: list[Finding]) -> int:
    for f in findings:
        say(f"{f.level}: {f.title}\n    {f.what}" + (f"\n    Do: {f.todo}" if f.todo else ""))
    bad = sum(f.level == "BREAKS" for f in findings)
    say(f"\n{bad} that break{'s' if bad == 1 else ''} something, {several(sum(f.level == 'RISK' for f in findings), 'risk')}, {several(sum(f.level == 'NOTE' for f in findings), 'note')}." if findings else "Nothing wrong found.")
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
    hello = number(0) + number(protocol_of(mc_versions.choose("new"))) + number(len(name)) + name + struct.pack(">H", port) + number(1)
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


def runs_version(answer: dict) -> str:
    """The Minecraft of a server that answered. Its name may hold several, or none behind a proxy; then the protocol number decides."""
    said, same = re.findall(mc_versions.NUMBER, str(answer["version"].get("name", ""))), mc_versions.by_number("protocol", answer["version"].get("protocol", 0))
    return said[0] if len(said) == 1 else same[-1] if same else ""


def address_kind(text: str) -> str:
    ip = ipaddress.ip_address(text)
    if ip in ipaddress.ip_network("100.64.0.0/10"):
        return "carrier"
    return "home" if ip.is_private or ip.is_loopback or ip.is_link_local else "public"


def join_help(a) -> int:
    """Tests from the inside to the outside; the first BAD line is usually the reason."""
    rows: list[tuple[str, str, str]] = []
    folder = Path(a.folder).expanduser().resolve() if a.folder else None
    minecraft = (minecraft_of(folder) or OLD) if folder else ""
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
    if here:
        runs = runs_version(here)
        if folder and runs and runs != minecraft:
            rows.append(("BAD", f"The server at port {port} runs {runs}, but this folder is for {minecraft}.", "Another server answers there. Stop it, or give this one another port."))
        minecraft = runs or minecraft
    if minecraft in mc_versions.table()["releases"]:                    # nothing is said about a version that nobody here has seen
        last = mc_versions.releases()[-1]
        if minecraft == last:
            rows.append(("ok", f"Players need Minecraft {minecraft}, the newest one." + (" Older ones get in too." if "ViaBackwards" in names else ""), ""))
        elif "ViaVersion" in names:
            rows.append(("ok", f"Players need Minecraft {minecraft} or newer (ViaVersion is installed)." + ("" if "ViaBackwards" in names else " Older ones do not work."), ""))
        else:
            rows.append(("ask", f"Players need exactly Minecraft {minecraft}. The newest version in the launcher is {last}.", "They make an installation with this version, or you add viaversion."))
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
        p.add_argument("--kind", help="survival, smp, skyblock, lobby, rpg, boxpvp, creative, or a kind of server_kinds.py --list")
        p.add_argument("--minecraft", metavar="VERSION", help="1.21.11, 26.3 or 26.4.1; without it the version in the words, else the normal one")
        p.add_argument("--players", type=int)
        p.add_argument("--memory", type=int, help="GB of the computer or hosting plan")
        p.add_argument("--heap", type=int, help="MB for Java, instead of the calculated value")
        p.add_argument("--bedrock", action="store_true", help="phone and console players")
        p.add_argument("--offline", action="store_true", help="players without a bought account; read the warning")
        p.add_argument("--door", choices=("friends", "all"), help="friends: only names on the whitelist come in; without it the words decide")
        p.add_argument("--islands", choices=("own", "one"), help="SkyBlock and OneBlock: an island for everybody, or one for the whole group")
        p.add_argument("--language", choices=("en", "vi"))
        p.add_argument("--name", help="name of the server")
        p.add_argument("--owner", help="Minecraft name of the owner; becomes operator at the first start")
        p.add_argument("--add", action="append", default=[], metavar="PLUGIN")
        p.add_argument("--without", action="append", default=[], metavar="PLUGIN", help="leave this one out")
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
    p = sub.add_parser("upgrade", help="to a newer Minecraft: look, try it on a copy, swap after a yes, way back")
    p.add_argument("folder")
    p.add_argument("--to", default="26.3", metavar="VERSION")
    p.add_argument("--accept-eula", action="store_true", help="try it: a copy on another port with a test player; the real server is not touched")
    p.add_argument("--swap", action="store_true", help="after a good trial and a yes of the owner")
    p.add_argument("--back", action="store_true", help="the old server takes its place again")
    p.add_argument("--anyway", action="store_true", help="swap although the trial had problems, when the owner accepts exactly these")
    p.add_argument("--database-saved", action="store_true", help="a database outside the folder has its own backup")
    p.add_argument("--language", choices=("en", "vi"))
    p.add_argument("--heap", type=int, help="MB for the trial")
    p.add_argument("--seconds", type=int, default=900, help="give up after this time")
    p.add_argument("--store", help="folder with files that were downloaded earlier")
    p.add_argument("--libraries", help="folder with libraries that Paper unpacked earlier")
    p.add_argument("--json", action="store_true", help="the look as data")
    p = sub.add_parser("visit", help="a test newcomer visits a copy of the finished server: arrival, menu, island, shop; the server itself is not touched")
    p.add_argument("folder")
    p.add_argument("--do", action="append", dest="steps", metavar="STEP", help='instead of the usual tour, may be repeated: "/menu", "click Shop", "say hello", "break 3", "close", "wait 5", "console LINE"')
    p.add_argument("--heap", type=int, help="MB for the copy")
    p.add_argument("--seconds", type=int, default=600, help="give up after this time")
    p = sub.add_parser("lag", help="measures while it lags, names the plugin, farm or setting, changes one thing, compares")
    p.add_argument("where", help="folder of the server, or the link of a spark report")
    p.add_argument("--seconds", type=int, default=60, help="how long to measure")
    p.add_argument("--wait", type=int, default=600, help="how long to wait for the line in the server window")
    p.add_argument("--report", help="link of a report that was made for this folder")
    p.add_argument("--fix", action="store_true", help="write the one setting that helps; a copy of the file stays beside it")
    p.add_argument("--language", choices=("en", "vi"))
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("guard", help="the anti-cheat Grim: whom it noticed; watch or act")
    p.add_argument("folder")
    p.add_argument("mode", nargs="?", choices=("watch", "act"))
    p.add_argument("--language", choices=("en", "vi"))
    p = sub.add_parser("tasks", help="an island server without tasks gets them")
    p.add_argument("folder")
    p.add_argument("--language", choices=("en", "vi"))
    p = sub.add_parser("java", help="put Java into the server folder")
    p.add_argument("folder")
    p = sub.add_parser("refresh", help="for maintainers: newest versions into the table")
    p.add_argument("only", nargs="*", metavar="PLUGIN", help="ids of the table; without them everything")
    if sys.stdout is sys.__stdout__:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")      # a pipe on Windows has no Vietnamese letters otherwise
    a = top.parse_args(argv)
    try:
        if a.do == "refresh":
            return refresh(a.only)
        if a.do == "plan":
            data, plan = make_plan(a)
            say(json.dumps(plan, ensure_ascii=False, indent=1) if a.json else show_plan(data, plan))
            return 0
        if a.do == "join-help":
            return join_help(a)
        if a.do == "check":
            found = check(Path(a.target).expanduser().resolve())
            if a.json:
                say(json.dumps([vars(f) for f in found], ensure_ascii=False, indent=1))
                return 1 if any(f.level == "BREAKS" for f in found) else 0
            return show(found)
        if a.do == "lag":
            import server_lag
            return server_lag.main(a)
        folder = Path(a.folder).expanduser().resolve()
        if a.do == "upgrade":
            import server_upgrade
            return server_upgrade.main(folder, a)
        if a.do == "visit":
            import server_visit
            return server_visit.main(folder, a)
        store = Path(a.store).expanduser().resolve() if getattr(a, "store", None) else None
        if a.do == "guard":
            return guard(folder, a.mode, (a.language or language_of(folder)) == "vi")
        if a.do == "tasks":
            return fill_tasks(folder, a.language or language_of(folder))
        if a.do == "java":
            get_java(folder, table_of(folder)["java"])
            say(f"Java {java_version(java_for(folder))} is in {folder / 'java'}.")
            return 0
        if a.do == "add":
            return add(table_of(folder), folder, a.name, store, a.language)
        if a.do == "start":
            return start(table_of(folder), folder, a)
        data, plan = make_plan(a)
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
