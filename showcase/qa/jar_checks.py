"""Static checks for a Bukkit or Paper plugin jar: descriptor, Java level, bundled server classes, risky calls.

Standard library only. The jar is read, never executed.
"""

from __future__ import annotations

import re
import struct
import zipfile
from pathlib import Path

JAVA_FOR = {"1.21.11": 21}
SERVER_CLASSES = ("org/bukkit/", "io/papermc/paper/", "net/minecraft/", "org/spigotmc/")
MAIN_THREAD = {"onEnable", "onDisable", "onLoad", "onCommand", "onTabComplete"}
BLOCKING = {
    ("java/lang/Thread", "sleep"): "Thread.sleep",
    ("java/util/concurrent/CompletableFuture", "join"): "CompletableFuture.join",
    ("java/util/concurrent/CompletableFuture", "get"): "CompletableFuture.get",
    ("java/util/concurrent/Future", "get"): "Future.get",
    ("java/sql/DriverManager", "getConnection"): "DriverManager.getConnection",
    ("java/net/http/HttpClient", "send"): "HttpClient.send",
    ("java/net/URL", "openStream"): "URL.openStream",
}

# Operand bytes of every JVM opcode; -1 marks tableswitch, lookupswitch and wide.
_LEN = [0] * 256
for _op in (16, 18, *range(21, 26), *range(54, 59), 169, 188):
    _LEN[_op] = 1
for _op in (17, 19, 20, 132, *range(153, 169), *range(178, 185), 187, 189, 192, 193, 198, 199):
    _LEN[_op] = 2
for _op in (185, 186, 200, 201):
    _LEN[_op] = 4
_LEN[197] = 3
for _op in (170, 171, 196):
    _LEN[_op] = -1


def calls_in(code: bytes):
    """Yield the constant-pool index of every invoke instruction."""
    i = 0
    while i < len(code):
        op = code[i]
        if 182 <= op <= 185:
            yield struct.unpack_from(">H", code, i + 1)[0]
        if op == 196:
            i += 6 if code[i + 1] == 132 else 4
        elif op in (170, 171):
            j = (i + 4) & ~3
            if op == 170:
                low, high = struct.unpack_from(">ii", code, j + 4)
                i = j + 12 + 4 * (high - low + 1)
            else:
                i = j + 8 + 8 * struct.unpack_from(">i", code, j + 4)[0]
        else:
            i += 1 + _LEN[op]


def annotation_types(body: bytes, pool: list) -> set[str]:
    """Names of the annotations in one RuntimeVisibleAnnotations attribute."""
    def skip_value(at: int) -> int:
        tag = chr(body[at])
        if tag == "e":
            return at + 5
        if tag == "@":
            return skip_annotation(at + 1)
        if tag == "[":
            count, at = struct.unpack_from(">H", body, at + 1)[0], at + 3
            for _ in range(count):
                at = skip_value(at)
            return at
        return at + 3

    def skip_annotation(at: int) -> int:
        pairs, at = struct.unpack_from(">H", body, at + 2)[0], at + 4
        for _ in range(pairs):
            at = skip_value(at + 2)
        return at

    found, at = set(), 2
    for _ in range(struct.unpack_from(">H", body, 0)[0]):
        found.add(pool[struct.unpack_from(">H", body, at)[0]])
        at = skip_annotation(at)
    return found


def read_class(data: bytes) -> dict:
    """Return name, Java class version and the methods with their annotations and calls."""
    if data[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("not a class file")
    major, count = struct.unpack_from(">HH", data, 6)
    pool: list = [None] * count
    at, i = 10, 1
    while i < count:
        tag = data[at]
        if tag == 1:
            size = struct.unpack_from(">H", data, at + 1)[0]
            pool[i] = data[at + 3:at + 3 + size].decode("utf-8", "replace")
            at += 3 + size
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            pool[i] = struct.unpack_from(">HH", data, at + 1)
            at += 5
        elif tag in (5, 6):
            at += 9
            i += 1
        elif tag in (7, 8, 16, 19, 20):
            pool[i] = struct.unpack_from(">H", data, at + 1)[0]
            at += 3
        elif tag == 15:
            at += 4
        else:
            raise ValueError(f"unknown constant tag {tag}")
        i += 1

    def u2() -> int:
        nonlocal at
        at += 2
        return struct.unpack_from(">H", data, at - 2)[0]

    def attributes():
        nonlocal at
        for _ in range(u2()):
            name, size = pool[u2()], struct.unpack_from(">I", data, at)[0]
            yield name, data[at + 4:at + 4 + size]
            at += 4 + size

    u2()
    name = pool[pool[u2()]]
    u2()
    for _ in range(u2()):
        u2()
    methods = []
    for kind in ("field", "method"):
        for _ in range(u2()):
            u2()
            method = {"name": pool[u2()], "desc": pool[u2()], "handler": False, "calls": []}
            for attr, body in attributes():
                if attr == "Code":
                    size = struct.unpack_from(">I", body, 4)[0]
                    for ref in calls_in(body[8:8 + size]):
                        owner, name_type = pool[ref]
                        method["calls"].append((pool[pool[owner]], pool[pool[name_type][0]]))
                elif attr == "RuntimeVisibleAnnotations":
                    method["handler"] = "Lorg/bukkit/event/EventHandler;" in annotation_types(body, pool)
            if kind == "method":
                methods.append(method)
    return {"name": name, "major": major, "methods": methods}


def descriptor(text: str) -> dict:
    """Top-level `key: value` pairs of plugin.yml; enough for name, version, main and api-version."""
    found = re.findall(r"^([\w-]+):[ \t]*(.*?)[ \t]*(?:\s#.*)?$", text, re.M)
    return {key: value.strip("'\"") for key, value in found}


def check(kind: str, title: str, status: str, detail: str, fix: str = "") -> dict:
    return {"id": kind, "title": title, "status": status, "detail": detail, "fix": fix}


def audit(jar: Path, mc_version: str = "1.21.11") -> dict:
    """Return {"name", "version", "classes", "checks"}; raises ValueError when the file is no plugin."""
    try:
        with zipfile.ZipFile(jar) as z:
            names = z.namelist()
            source = next((n for n in ("paper-plugin.yml", "plugin.yml") if n in names), None)
            if not source:
                raise ValueError(f"{jar.name} has no plugin.yml or paper-plugin.yml, so it is not a server plugin")
            meta = descriptor(z.read(source).decode("utf-8", "replace"))
            classes, unread = [], []
            for n in names:
                if n.endswith(".class") and not n.startswith("META-INF/") and not n.endswith("module-info.class"):
                    try:
                        classes.append(read_class(z.read(n)))
                    except (ValueError, struct.error, IndexError, TypeError):
                        unread.append(n)
    except zipfile.BadZipFile as e:
        raise ValueError(f"{jar.name} is not a readable jar: {e}") from e

    out = []
    missing = [k for k in ("name", "version", "main") if not meta.get(k)]
    main = meta.get("main", "").replace(".", "/")
    known = {c["name"] for c in classes}
    if missing:
        out.append(check("descriptor", "Descriptor", "fail", f"{source} has no {', '.join(missing)}", "Add the missing keys."))
    elif main not in known:
        out.append(check("descriptor", "Descriptor", "fail", f"main class {meta['main']} is not in the jar", "Fix main: or the build that drops the class."))
    elif not meta.get("api-version"):
        out.append(check("descriptor", "Descriptor", "warn", f"{source} has no api-version, so Paper runs the plugin in legacy mode", f"Add api-version: '{'.'.join(mc_version.split('.')[:2])}'."))
    else:
        out.append(check("descriptor", "Descriptor", "pass", f"{source}: {meta['name']} {meta['version']}, api-version {meta['api-version']}"))

    java = max((c["major"] for c in classes), default=0) - 44
    limit = JAVA_FOR.get(mc_version, 21)
    out.append(check("java", "Java level", "fail" if java > limit else "pass", f"compiled for Java {java}, the server runs Java {limit}",
                     f"Compile with --release {limit}." if java > limit else ""))
    bundled = sorted({n.rsplit("/", 1)[0] for n in known if n.startswith(SERVER_CLASSES)})
    out.append(check("bundled", "Bundled server classes", "fail" if bundled else "pass", f"found {', '.join(bundled[:3])}" if bundled else "none",
                     "Declare the Paper API as compileOnly." if bundled else ""))

    blocking, leaks, exits, internals = [], [], [], set()
    for c in classes:
        for m in c["methods"]:
            on_main = m["handler"] or m["name"] in MAIN_THREAD
            place = f"{c['name'].rsplit('/', 1)[-1]}.{m['name']}"
            for owner, called in m["calls"]:
                if on_main and (owner, called) in BLOCKING:
                    blocking.append(f"{BLOCKING[owner, called]} in {place}")
                if m["handler"] and called in ("registerEvents", "registerEvent"):
                    leaks.append(place)
                if (owner, called) in (("java/lang/System", "exit"), ("java/lang/Runtime", "halt")):
                    exits.append(place)
                if owner.startswith(("net/minecraft/", "org/bukkit/craftbukkit/")):
                    internals.add(c["name"].rsplit("/", 1)[-1])
    out.append(check("blocking", "Blocking calls on the main thread", "fail" if blocking else "pass", "; ".join(blocking) or "none in event handlers, commands or onEnable",
                     "Run it with runTaskAsynchronously and return to the main thread for the result." if blocking else ""))
    out.append(check("register", "Listeners registered inside a handler", "warn" if leaks else "pass", "; ".join(leaks) or "none",
                     "Register once in onEnable, or unregister with HandlerList.unregisterAll(listener)." if leaks else ""))
    if exits:
        out.append(check("exit", "Stops the whole server", "fail", "; ".join(exits), "Disable only the plugin, never the JVM."))
    if internals:
        out.append(check("internals", "Uses server internals", "warn", f"{len(internals)} classes, for example {sorted(internals)[0]}", f"Test again on every Minecraft update; this run only covers {mc_version}."))
    if unread:
        out.append(check("unread", "Unreadable classes", "warn", f"{len(unread)}, for example {unread[0]}"))
    return {"name": meta.get("name", jar.stem), "version": meta.get("version", "?"), "classes": sorted(known), "checks": out}
