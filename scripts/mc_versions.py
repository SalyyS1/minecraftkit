#!/usr/bin/env python3
"""The one place of the kit that knows Minecraft versions. Every number comes from data/versions.json.

    mc_versions.py which "sv 26.3"            which version somebody means: words, a line of a log or an error
    mc_versions.py which FOLDER | FILE.jar    what a server folder, a server jar, a log file or a pack was made for
    mc_versions.py which localhost:25565      asks a running server
    mc_versions.py needs 26.3                 Java, folders of the world, pack formats, Paper, proxy, phones, what breaks
    mc_versions.py since poplar_planks        from which version on a block, item, sound, particle, component exists
    mc_versions.py list

Add --json for programs. Fresh numbers: sync_minecraft_versions.py --releases. Guide: references/moving-between-versions.md

Python: read(text), of_folder(path), of_jar(path), of_pack(path), of_address(address) give {"version", "how", "sure", ...} or None;
release("26.3") is the entry of the data file; form("26.4.1") == "26.4" names the version whose packs look the same.
"""
from __future__ import annotations

import argparse
import functools
import gzip
import io
import json
import re
import struct
import sys
import zipfile
import zlib
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
NUMBER = r"(?:1\.\d{1,2}(?:\.\d{1,2})?|2[6-9]\.\d{1,2}(?:\.\d{1,2})?)"


@functools.lru_cache(maxsize=1)
def table() -> dict:
    return json.loads((KIT / "data" / "versions.json").read_text(encoding="utf-8"))


def order(version: str) -> tuple[int, ...]:
    """Sorts versions: 1.21.4 < 1.21.11 < 26.1 < 26.4.1."""
    return tuple(int(x) for x in re.findall(r"\d+", version))


def releases() -> list[str]:
    """Every release of the data file, oldest first."""
    return sorted(table()["releases"], key=order)


def release(version: str) -> dict:
    try:
        return table()["releases"][version]
    except KeyError:
        raise ValueError(f"{version} is not in data/versions.json. It knows {releases()[0]} to {releases()[-1]}.") from None


def choose(what: str = "new") -> str:
    """new: for a server that starts today. kept: the old version the kit still builds for. trial: newer, to be tried only."""
    return table()["choose"][what]


@functools.lru_cache(maxsize=1)
def forms() -> list[str]:
    """The versions in which the form of packs changed, from 1.21.11 on: 1.21.11, 26.1, 26.2, 26.3, 26.4."""
    out, last = [], None
    for version in releases():
        formats = (release(version)["resource"], release(version)["data"])
        if order(version) >= order(table()["choose"]["kept"]) and formats != last:
            out.append(version)
            last = formats
    return out


def form(version: str) -> str | None:
    """The first version with packs of the same form: 26.4.1 -> 26.4. None for what is older than 1.21.11."""
    found = [v for v in forms() if order(v) <= order(version)]
    return found[-1] if found and order(version) >= order(forms()[0]) else None


def last_of(form_: str) -> str:
    """The newest release with packs of this form: 26.4 -> 26.4.1."""
    return [v for v in releases() if form(v) == form_][-1]


def drawn(kind: str) -> dict:
    """The formats in the pack.mcmeta of everything the generators draw: they write the oldest form the kit serves, and
    pack_port.py translates the finished pack. kind is "data" or "resource"."""
    low = release(forms()[0])[kind]
    return {"min_format": list(low), "max_format": low[0]}


# ================================================================ names of blocks, items, sounds
DATA = KIT / "data"


@functools.lru_cache(maxsize=16)
def blocks(version: str | None = None) -> dict[str, list]:
    """{name: [states and their values, default state]} of a version; without one, that of a new server. Between two files the older one counts."""
    out = dict(json.loads((DATA / f"block-states-{forms()[0]}.json").read_text(encoding="utf-8"))["blocks"])
    there = sorted((f.stem.rsplit("-", 1)[1] for f in DATA.glob("block-states-*.json")), key=order)
    fits = [v for v in there[1:] if order(v) <= order(version or choose("new"))]
    return {**out, **json.loads((DATA / f"block-states-{fits[-1]}.json").read_text(encoding="utf-8"))["blocks"]} if fits else out


def names(version: str, versions: dict | None = None, data: Path = DATA) -> dict[str, set[str]]:
    """{"block": {...}, "item": {...}, "sound_event": ...}: every name a version has, without minecraft:."""
    versions = versions or json.loads((data / "names-by-version.json").read_text(encoding="utf-8"))["versions"]
    base = forms()[0]
    out: dict[str, set[str]] = {"block": set(json.loads((data / f"block-states-{base}.json").read_text(encoding="utf-8"))["blocks"]),
                                "sound_event": set(json.loads((data / f"sound-names-{base}.json").read_text(encoding="utf-8"))["names"])}
    for v in sorted(versions, key=order):
        if order(v) <= order(version):
            for kind, fresh in versions[v]["new"].items():
                out.setdefault(kind, set()).update(fresh)
            for kind, gone in versions[v].get("gone", {}).items():
                out[kind] = out.get(kind, set()) - set(gone)
    return out


def since(name: str) -> list[dict]:
    """[{"kind", "since", "until"}] for a name: from which version on it exists, and with which one it went. Empty when no version has it."""
    versions = json.loads((DATA / "names-by-version.json").read_text(encoding="utf-8"))["versions"]
    name, out = name.strip().removeprefix("minecraft:"), []
    known = {v: names(v, versions) for v in sorted(versions, key=order)}
    for kind in sorted({k for n in known.values() for k in n}):
        has = [v for v, n in known.items() if name in n.get(kind, ())]
        if has:
            later = [v for v in known if order(v) > order(has[-1])]
            out.append({"kind": kind, "since": has[0], "until": later[0] if later else None})
    return out


def by_format(kind: str, major: int, minor: int = 0) -> str | None:
    """The first release that reads packs of this format; kind is "data" or "resource"."""
    return next((v for v in releases() if release(v)[kind] >= [major, minor]), None)


def by_number(field: str, value: int) -> list[str]:
    return [v for v in releases() if release(v)[field] == value]


def answer(version: str | None, how: str, sure: bool = True, **more) -> dict:
    return {"version": version, "how": how, "sure": sure, **more}


# ================================================================ words, logs, errors
LOG = (
    (r"(?:This server is running|You are running|Running) (\w+) version \S*?\(MC: ([\w.-]+)\)", "the log names it", 2),
    (r"This server is running (\w+) version (?:git-\w+-)?(" + NUMBER + r")", "the log names it", 2),
    (r"Starting minecraft server version (" + NUMBER + r")", "the log names it", 1),
    (r"Loading Minecraft (" + NUMBER + r") with Fabric Loader", "the log names it", 1),
    (r"--fml\.mcVersion,? ?(" + NUMBER + r")", "the start line of the mod loader names it", 1),
    (r"for MC (" + NUMBER + r")", "the log names it", 1),
    (r"Minecraft Version(?: ID)?: (" + NUMBER + r")", "the crash report names it", 1),
    (r"Loading libraries.*?/versions/(" + NUMBER + r")/", "the log names it", 1),
)
JOIN = (
    (r"Outdated client!? Please use (" + NUMBER + r")", "The server runs {v}; the player's game is older.", "server"),
    (r"Outdated server!? I'?m still on (" + NUMBER + r")", "The server runs {v}; the player's game is newer.", "server"),
    (r"Incompatible client!? Please use (" + NUMBER + r")", "The server runs {v}; the player's game is another version.", "server"),
    (r"(?:Outdated|Incompatible) (?:client|server).{0,60}?(" + NUMBER + r")", "The server runs {v}; the player's game is another version.", "server"),
)
NEWEST = re.compile(r"m[oơ]i nh[aấ]t|b[aả]n m[oớ]i|latest|newest|new version|up to date|(?!.*\b(?:plugins?|mods?|packs?|kit|java|addon)\b)(?:c[aậ]p nh[aậ]t|n[aâ]ng c[aấ]p|update|upgrade)", re.I | re.S)
GOAL = re.compile(r"(?:\bl[eê]n|\bsang|\bv[eề]|\bxu[oố]ng|\bto|->|\u2192)\s*(?:(?:b[aả]n|phi[eê]n b[aả]n|version|mc|minecraft|paper|sv|server)\s*)*$", re.I)      # "from 1.21.11 to 26.3"
ABOUT = re.compile(r"(?:minecraft|\bmc\b|\bmcver\b|paper|purpur|folia|spigot|fabric|forge|vanilla|velocity|server|\bsv\b|\bsever\b|m[aá]y ch[uủ]|\bb[aả]n\b|phi[eê]n b[aả]n|\bver\b|version|\bv(?=\d)|java edition|client|game|l[eê]n|xu[oố]ng|sang|up|to)\s*[:=]?\s*$", re.I)
# Things with version numbers of their own that people write into the same sentence.
OTHERS = re.compile(r"(?:luckperms|worldguard|worldedit|essentials\w*|vault\w*|chunky|via\w+|geyser|floodgate|plugin|mod|java|jdk|jre|python|node|build|mythic\w*|nexo|oraxen|itemsadder|loader|citizens|protocollib|packetevents|spark|cmi|"
                    r"modelengine|bettermodel|placeholderapi|papi|skript|mckit|kit|api)\s*(?:version|ver|b[aả]n|v)?\s*[:=]?\s*v?$", re.I)


def read(text: str) -> dict | None:
    """Which version a text means: a wish, a line of a log, an error message. None when it names none."""
    plain = text.strip()
    for pattern, how, group in LOG:
        found = re.search(pattern, plain, re.I | re.S)
        if found:
            return answer(found[group], how, software=found[1].lower() if group == 2 else None)
    for pattern, how, _ in JOIN:
        found = re.search(pattern, plain, re.I)
        if found:
            return answer(found[1], how.format(v=found[1]))
    found = re.search(r"class file version (\d+)", plain)
    if found:
        need = int(found[1]) - 44
        have = re.search(r"up to (\d+)", plain)
        return answer(None, f"Something in this folder needs Java {need}" + (f"; Java {int(have[1]) - 44} was started." if have else "."), java=need)
    found = re.search(r"saved with newer version of minecraft!? (\d+) > (\d+)", plain, re.I)
    if found:
        world, here = closest(int(found[1])), closest(int(found[2]))
        return answer(world, f"The world was saved by {world}, but the server is {here}. Going back is not possible; start {world} again or take the copy from before.", server=here)
    for pattern, field, what in ((r"protocol(?:[ _]version)?\D{0,4}(\d{3})\b", "protocol", "protocol number"), (r"Data ?Version\D{0,4}(\d{4})\b", "data_version", "data version")):
        found = re.search(pattern, plain, re.I)
        if found and by_number(field, int(found[1])):
            same = by_number(field, int(found[1]))
            return answer(same[-1], f"The {what} {found[1]} belongs to {' and '.join(same)}.", sure=len(same) == 1)
    found = re.search(r"(?:pack|data|resource)[ _-]?(?:pack[ _-]?)?(?:format|version)\D{0,4}(\d{2,3})(?:\.(\d+))?", plain, re.I)
    if found:
        kind = "resource" if re.search(r"resource|texture", plain, re.I) else "data" if re.search(r"data", plain, re.I) else None
        for k in (kind,) if kind else ("data", "resource"):
            same = [v for v in releases() if release(v)[k][0] == int(found[1])]
            if same:
                return answer(same[-1], f"Format {found[1]} is the {k} pack format of {' and '.join(same)}.", sure=bool(kind) and len(same) == 1)
    named = []
    for m in re.finditer(r"(?<![\w.,-])v?(" + NUMBER.replace(r"\.", "[.,]") + r")(?:[.,]?x)?(?![\d]|[.,]\d)", plain, re.I):
        before = plain[:m.start()]
        if OTHERS.search(before):
            continue
        named.append((2 * bool(GOAL.search(before)) + bool(ABOUT.search(before)), m[1].replace(",", "."), m[0].lower().endswith("x")))
    named.sort(key=lambda n: -n[0])
    if len({n[1] for n in named}) > 1 and named[0][0] >= 2:             # a move: where to, and where from
        start = next(n[1] for n in named if n[1] != named[0][1])
        if named[0][1] in table()["releases"] and start in table()["releases"]:
            back = order(start) > order(named[0][1]) and release(start)["world"] != release(named[0][1])["world"]
            return {**answer(named[0][1], f"From {start} to {named[0][1]}." + (" Worlds cannot go back over 26.1: it needs the copy from before." if back else "")), "from": start}
    if len(named) == 1 and named[0][0] < 2 and named[0][1] in table()["releases"] and re.search(r"(?:\bl[eê]n|\bsang|\bto)\s+(?:the\s+)?(?:b[aả]n\s+|phi[eê]n b[aả]n\s+)?(?:m[oớ]i|newest|latest)", plain, re.I):
        return {**newest(), "from": named[0][1]}
    for _, number, family in named:
        if number in table()["releases"] and not family:
            return answer(number, f"The words name {number}.")
        kin = [v for v in releases() if v.startswith(number + ".")]
        if kin:                                                     # "1.21": the exact release is old, most people mean the family
            best = max(kin, key=lambda v: release(v)["paper"].get("share", 0))
            return answer(best, f"{number} can be several versions; most servers of that family run {best}.", sure=False, others=kin)
        if order(number) < order(releases()[0]) or number.startswith("1."):
            return answer(number, f"The words name {number}. It is older than what the kit builds for.")
        if order(number) > order(releases()[-1]):
            return answer(number, f"The words name {number}, which is newer than this copy of the kit. Update the kit first.", sure=False)
        return answer(None, f"There is no release {number}. The nearest ones: {', '.join(v for v in releases() if order(v)[0] == order(number)[0])}.", sure=False)
    if re.search(r"(?:\bb[aả]n|\bver(?:sion)?|\bmc|minecraft|paper|\bv)\s*26\b", plain, re.I):
        return answer(choose("new"), f"26 is the year. Of the versions of 2026 a server takes {choose('new')}.", sure=False, others=[v for v in releases() if v.startswith("26.")])
    if NEWEST.search(plain):
        return newest()
    return None


def newest() -> dict:
    """What "the newest version" should mean for a server."""
    new, last = choose("new"), releases()[-1]
    if new == last:
        return answer(new, f"{new} is the newest release.")
    state = release(last)["paper"]["state"]
    return answer(new, f"The newest release is {last}, but its Paper is still {state if state != 'none' else 'missing'}. A server that people play on takes {new}.", newest=last)


def closest(data_version: int) -> str:
    """The release that writes worlds with this number, or the one just before a snapshot."""
    known = [v for v in releases() if release(v)["data_version"] <= data_version]
    return known[-1] if known else f"older than {releases()[0]}"


# ================================================================ files
def of_jar(path: Path) -> dict | None:
    """Server jars carry a file version.json, also those of Paper and Purpur."""
    try:
        with zipfile.ZipFile(path) as jar:
            names = set(jar.namelist())
            if "version.json" in names:
                inside = json.loads(jar.read("version.json"))
                if isinstance(inside, dict) and inside.get("id"):
                    return answer(inside["id"], f"{path.name} says so", data_version=inside.get("world_version"))
            if "install.properties" in names:                           # the starter of Fabric
                found = re.search(r"game-version=(\S+)", jar.read("install.properties").decode("utf-8", "replace"))
                if found:
                    return answer(found[1], f"{path.name} says so", software="fabric")
    except (OSError, zipfile.BadZipFile, ValueError, KeyError):
        pass
    found = re.search(r"(?:paper|purpur|folia|spigot|craftbukkit|minecraft_server|server|fabric-server-mc|forge|neoforge)[-._]?(" + NUMBER + r")(?=[-._]|\.jar)", path.name, re.I)
    return answer(found[1], f"the name of the file {path.name}", sure=False) if found else None


def of_level(path: Path) -> dict | None:
    """level.dat of a world: who saved it last."""
    try:
        raw = path.read_bytes()
        data = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    except (OSError, EOFError, zlib.error, gzip.BadGzipFile):
        return None
    number = re.search(rb"\x03\x00\x0bDataVersion(....)", data, re.S)
    name = re.search(rb"\x08\x00\x04Name\x00.([0-9][\w. -]*)", data[data.find(b"Version"):] if b"Version" in data else b"", re.S)
    if number:
        value = struct.unpack(">i", number[1])[0]
        same = by_number("data_version", value)
        return answer(same[0] if same else name[1].decode() if name else closest(value), f"the world was saved by it (data version {value})", sure=bool(same or name), data_version=value)
    return answer(name[1].decode(), "the world was saved by it") if name else None


def of_folder(folder: Path) -> dict | None:
    """A server folder: the version it runs, its software, how its world lies on the disk, and what does not fit together."""
    found, software = None, None
    for history in (folder / ".paper" / "version_history.json", folder / "version_history.json"):      # since 26.1 in .paper; a server that was updated still has the old one
        try:
            now = str(json.loads(history.read_text(encoding="utf-8")).get("currentVersion", ""))
        except (OSError, ValueError, AttributeError):
            continue
        m = re.search(r"\(MC: ([\w.-]+)\)", now) or re.search(r"(" + NUMBER + r")", now)
        if m:
            found, software = answer(m[1], f"{history.relative_to(folder).as_posix()} says so"), "paper"
            break
    if not found:
        for log in (folder / "logs" / "latest.log", folder / "console.log"):
            if log.is_file():
                with log.open("rb") as f:
                    head = f.read(200_000).decode("utf-8", "replace")
                hit = next((answer(m[g], f"{log.relative_to(folder).as_posix()}: {how}", software=m[1].lower() if g == 2 else None) for p, how, g in LOG if (m := re.search(p, head))), None)
                if hit:
                    found, software = hit, hit.get("software")
                    break
    loaders = {"neoforge": "libraries/net/neoforged/neoforge", "forge": "libraries/net/minecraftforge/forge", "fabric": ".fabric"}
    for name, place in loaders.items():
        if (folder / place).is_dir():
            software = name
            inner = sorted(p.name for p in (folder / place).iterdir())
            if not found and name == "forge" and inner:
                found = answer(inner[-1].split("-")[0], f"the folder {place}")
            elif not found and name == "neoforge" and inner:
                n = inner[-1].split(".")
                found = answer((f"1.{n[0]}" if int(n[0]) < 26 else n[0]) + "." + ".".join(x for x in n[1:2 if int(n[0]) < 26 else 3] if x != "0"), f"the folder {place}")
                found["version"] = found["version"].rstrip(".")
    if not found:
        jars = sorted(folder.glob("*.jar"), key=lambda p: (not re.search(r"server|paper|purpur|folia|spigot|fabric", p.name, re.I), p.name))
        found = next((hit for jar in jars if (hit := of_jar(jar))), None)
    if not found and (folder / "versions").is_dir():
        inner = sorted((p.name for p in (folder / "versions").iterdir() if re.fullmatch(NUMBER, p.name)), key=order)
        if inner:
            found = answer(inner[-1], "the folder versions/", sure=len(inner) == 1)
    level = "world"
    properties = folder / "server.properties"
    if properties.is_file():
        m = re.search(r"^level-name=(.*)$", properties.read_text(encoding="utf-8", errors="replace"), re.M)
        level = (m[1].strip() or level) if m else level
    world = folder / level if (folder / level / "level.dat").is_file() else folder if (folder / "level.dat").is_file() else None
    saved = of_level(world / "level.dat") if world else None
    if not found and not saved:
        return None
    out = dict(found or {**saved, "sure": saved["sure"]})
    out["software"] = out.get("software") or software or ("paper" if (folder / "config" / "paper-global.yml").is_file() else None)
    if world:
        new = (world / "dimensions" / "minecraft" / "overworld").is_dir()
        out["world"] = {"folder": world.relative_to(folder).as_posix(), "layout": "dimensions" if new else "folders", "saved_by": saved["version"] if saved else None}
        if saved and found and saved.get("data_version") and out["version"] in table()["releases"]:
            here = release(out["version"])["data_version"]
            if saved["data_version"] > here:
                out["warning"] = f"The world was last saved by {saved['version']}, the server is {out['version']}. It cannot open that world; never go back, start {saved['version']} again or take the copy from before."
            elif not new and release(out["version"])["world"] == "dimensions":
                out["warning"] = f"The world still lies in the old folders. The first start with {out['version']} rebuilds it and there is no way back: make a copy first."
    return out


def of_pack(path: Path) -> dict | None:
    """What a data pack or resource pack says it was made for."""
    try:
        if path.is_dir():
            meta, names = json.loads((path / "pack.mcmeta").read_text(encoding="utf-8-sig")), [p.name for p in path.iterdir()]
        else:
            with zipfile.ZipFile(path) as z:
                meta, names = json.loads(z.read("pack.mcmeta").decode("utf-8-sig")), [n.split("/")[0] for n in z.namelist()]
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return None
    kind = "data" if "data" in names else "resource"
    low, high = formats(meta)
    fits = [v for v in releases() if low <= release(v)[kind] <= high]
    if not fits:
        near = by_format(kind, *low)
        return answer(near, f"pack.mcmeta asks for {kind} pack format {low[0]}, which belongs to no release here", sure=False, kind=kind, fits=[])
    return answer(fits[0] if len(fits) == 1 else fits[-1], f"pack.mcmeta: {kind} pack for {fits[0]}" + (f" to {fits[-1]}" if len(fits) > 1 else ""), kind=kind, fits=fits)


def formats(meta: dict) -> tuple[list[int], list[int]]:
    """Lowest and highest format of a pack.mcmeta, old and new notation."""
    pack = meta.get("pack", {}) if isinstance(meta, dict) else {}

    def pair(value, minor):
        if isinstance(value, list) and value:
            return [int(value[0]), int(value[1]) if len(value) > 1 else minor]
        return [int(value), minor] if isinstance(value, (int, float)) and not isinstance(value, bool) else None
    low, high = pair(pack.get("min_format"), 0), pair(pack.get("max_format"), 10**6)
    if low is None or high is None:
        old = pack.get("supported_formats", pack.get("pack_format", 0))
        if isinstance(old, dict):
            low, high = [int(old.get("min_inclusive", 0)), 0], [int(old.get("max_inclusive", 0)), 10**6]
        elif isinstance(old, list) and len(old) == 2:
            low, high = [int(old[0]), 0], [int(old[1]), 10**6]
        else:
            low, high = [int(old or 0), 0], [int(old or 0), 10**6]
    return low, high


# ================================================================ a running server
def of_address(address: str, timeout: float = 4) -> dict | None:
    """Asks a server the way the server list of the game does."""
    import bot_engine
    host, _, port = address.rpartition(":") if re.fullmatch(r"[^:]+:\d+", address) else (address, "", "25565")
    reply = bot_engine.ping_minecraft_server(host, int(port), timeout_seconds=timeout)
    version = reply.get("version") if isinstance(reply.get("version"), dict) else {"name": reply.get("version_name") or reply.get("version"), "protocol": reply.get("protocol")}
    name, protocol = str(version.get("name") or ""), version.get("protocol")
    if not name and protocol is None:
        return None
    if re.search(r"velocity|bungee|waterfall|gate\b", name, re.I):
        return answer(None, f"{address} is a proxy ({name}). The game servers behind it may run other versions; look into their folders.", sure=False, software="proxy")
    same = by_number("protocol", protocol) if isinstance(protocol, int) else []
    named = re.search(NUMBER, name)
    if named and (not same or named[0] in same):
        return answer(named[0], f"{address} answers {name!r}", protocol=protocol)
    if same:
        return answer(same[-1], f"{address} speaks protocol {protocol}, that is {' and '.join(same)}", sure=len(same) == 1, protocol=protocol)
    return answer(named[0] if named else None, f"{address} answers {name!r} with protocol {protocol}", sure=False, protocol=protocol)


def which(what: str) -> dict | None:
    """A folder, a file, an address or words."""
    path = Path(what).expanduser()
    try:
        there = len(what) < 1000 and path.exists()
    except OSError:
        there = False
    if there and path.is_dir():
        return of_pack(path) if (path / "pack.mcmeta").is_file() else of_folder(path)
    if there:
        if path.suffix.lower() in (".log", ".txt"):
            return read(path.read_text(encoding="utf-8", errors="replace")[:2_000_000])
        if path.name == "level.dat":
            return of_level(path)
        return of_pack(path) or of_jar(path)
    if re.fullmatch(r"localhost|[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}|(\d{1,3}\.){3}\d{1,3}|\S+:\d{2,5}", what.strip(), re.I):
        return of_address(what.strip())
    return read(what)


# ================================================================ what a version needs
def needs(version: str) -> dict:
    """Everything somebody has to know before a server goes to this version, as sentences."""
    r, t = release(version), table()
    paper, says = r["paper"], []
    says.append(f"Java {r['java']} or newer, on the server and in the start file.")
    says.append({"none": "There is no Paper for it.", "alpha": f"Paper is alpha (build {paper.get('build')}): only for trying, never for a world people care about.", "beta": f"Paper is beta (build {paper.get('build')}): try it on a copy.",
                 "stable": f"Paper is stable since {paper.get('since')}, last build {paper.get('build')} of {paper.get('built')}" + (f"; its makers stopped supporting it on {paper['ended']}." if paper.get("ended") else "; supported.")}[paper["state"]])
    if r["folia"]["state"] == "none":
        says.append("There is no Folia for it.")
    says.append(f"Worlds lie in {t['worlds'][r['world']]['overworld']} inside the world folder, players in {t['worlds'][r['world']]['players']}." + (" A world from before 26.1 is rebuilt at the first start and cannot go back." if r["world"] == "dimensions" else ""))
    says.append(f"Data packs have format {'.'.join(map(str, r['data']))}, resource packs {'.'.join(map(str, r['resource']))}. Protocol {r['protocol']}.")
    if r["velocity"]:
        says.append(f"Behind a proxy: Velocity {r['velocity']} or newer; take {t['velocity']['version']}, it needs Java {t['velocity']['java']}.")
    speaks = t["geyser"]["speaks"]
    says.append(f"Phones: Geyser speaks {speaks}." + ("" if version == speaks else " This server also needs ViaVersion." if order(version) < order(speaks) else " This server also needs ViaVersion and ViaBackwards."))
    kept = choose("kept")
    broken = [f"{v}: {release(v)['breaks']}" for v in releases() if order(kept) < order(v) <= order(version) and release(v)["breaks"]]
    return {"version": version, **{k: r[k] for k in ("released", "java", "protocol", "data_version", "resource", "data", "world", "paper", "folia", "velocity")}, "needs": says, "breaks_since": kept if broken else None, "breaks": broken}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("which", help="which version is meant")
    p.add_argument("what", nargs="+", help="words, a folder, a file or an address")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("needs", help="what a version needs")
    p.add_argument("version")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("since", help="from which version on a name exists")
    p.add_argument("name", help="block, item, sound, particle, entity, effect, component")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("list", help="all versions with their numbers")
    p.add_argument("--json", action="store_true")
    a = parser.parse_args(argv)
    if a.command == "which":
        try:
            found = which(" ".join(a.what))
        except (OSError, ValueError) as error:
            print(f"No answer: {error}", file=sys.stderr)
            return 1
        if a.json:
            print(json.dumps(found, ensure_ascii=False, indent=1))
        elif not found:
            print(f"No version is named there. For a new server take {choose('new')}; for an old one give its folder.")
        else:
            print(f"{found['version'] or '?'}{'' if found['sure'] else '  (a guess)'}   {found['how']}")
            for key in ("software", "warning"):
                if found.get(key):
                    print(f"  {found[key]}")
            if found.get("world"):
                print(f"  world {found['world']['folder']}: {'new' if found['world']['layout'] == 'dimensions' else 'old'} folders, saved by {found['world']['saved_by']}")
        return 0 if found else 1
    if a.command == "since":
        found = since(a.name)
        if a.json:
            print(json.dumps(found, indent=1))
        elif found:
            for f in found:
                print(f"{a.name}: {f['kind'].replace('_', ' ')}, since {f['since']}" + (" or earlier" if f["since"] == forms()[0] else "") + (f", gone in {f['until']}" if f["until"] else ""))
        else:
            import difflib
            near = difflib.get_close_matches(a.name.removeprefix("minecraft:"), sorted(set().union(*names(releases()[-1]).values())), 3, .7)
            print(f"No version up to {releases()[-1]} has {a.name}." + (f" Near: {', '.join(near)}." if near else ""))
        return 0 if found else 1
    if a.command == "needs":
        meant = read(a.version)
        if not meant or not meant["version"] or meant["version"] not in table()["releases"]:
            print(f"{a.version} is not a version this kit knows: {', '.join(releases())}", file=sys.stderr)
            return 1
        out = needs(meant["version"])
        if a.json:
            print(json.dumps(out, ensure_ascii=False, indent=1))
        else:
            print(f"Minecraft {out['version']}, released {out['released']}")
            print("\n".join(f"  {line}" for line in out["needs"]))
            if out["breaks"]:
                print(f"What breaks on the way from {out['breaks_since']}:")
                print("\n".join(f"  {line}" for line in out["breaks"]))
        return 0
    if a.json:
        print(json.dumps(table()["releases"], ensure_ascii=False, indent=1))
        return 0
    print(f"{'version':9} {'released':11} {'protocol':>8} {'world':>6} {'resource':>9} {'data':>6} {'java':>5}  paper")
    for v in releases():
        r = release(v)
        print(f"{v:9} {r['released']:11} {r['protocol']:8} {r['data_version']:6} {'.'.join(map(str, r['resource'])):>9} {'.'.join(map(str, r['data'])):>6} {r['java']:5}  {r['paper']['state']}{', support ended' if r['paper'].get('ended') else ''}, {r['paper'].get('share', 0)} % of all Paper servers")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
