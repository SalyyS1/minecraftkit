#!/usr/bin/env python3
"""The server lags: who is it? People use it through server_setup.py:

    server_setup.py lag FOLDER                 measures one minute while it lags, reads the report, names the cause and one change
    server_setup.py lag FOLDER --fix           writes that one change into the settings; restart, then measure again: it compares
    server_setup.py lag LINK                   reads a report that somebody made: https://spark.lucko.me/abc123

The measuring is done by spark, which is part of Paper. With the remote console switched on this tool starts it itself; otherwise the
owner types one line into the server window and this tool waits for the link in the log. A report is a page on the internet that
everybody with the link can open; it holds no passwords and no addresses of players.

One step of a server may take 50 milliseconds. Everything here is told in milliseconds of such a step.
"""
from __future__ import annotations

import json
import re
import shutil
import time
import urllib.request
from collections import Counter
from pathlib import Path

import mc_versions
import server_setup as setup
from server_setup import Stop, say

STEP = 50.0                                                             # milliseconds; more than that and the game slows down
LINK = re.compile(r"https://spark\.lucko\.me/(\w{6,20})")
IDLE = {"waitUntilNextTick", "managedBlock", "park", "parkNanos", "waitForTasks", "yieldNextTick"}
NOTE = "lag.json"                                                       # in the server folder: the measurements so far
OURS = {"spark", "minecraft", "paper", "java", "neoforge", "forge", "fabricloader", "fabric-api", ""}

# What the server itself is doing, by the names in its code: (cause, part of the class, method or "")
PLACES = (
    ("functions", "ServerFunctionManager", ""), ("hoppers", "HopperBlockEntity", ""), ("furnaces", "AbstractFurnaceBlockEntity", ""), ("spawning", "NaturalSpawner", ""), ("spawning", "BaseSpawner", ""),
    ("explosions", "Explosion", ""), ("redstone", "RedStoneWire", ""), ("redstone", "RedstoneWire", ""), ("redstone", "PistonBaseBlock", ""), ("redstone", "", "runBlockEvents"), ("water", "LiquidBlock", ""), ("water", "FlowingFluid", ""),
    ("new land", "ChunkGenerator", ""), ("new land", "ChunkStatusTasks", ""), ("new land", "NoiseChunk", ""), ("loading land", "ChunkTaskScheduler", ""), ("loading land", "ChunkHolderManager", ""),
    ("saving", "", "saveEverything"), ("saving", "", "saveAllChunks"), ("saving", "", "autoSave"), ("saving", "", "saveIncrementally"), ("commands", "Commands", "performCommand"), ("tracking", "", "sendChanges"), ("tracking", "EntityTracker", ""),
    ("creatures", "", "tickNonPassenger"), ("creatures", "", "guardEntityTick"), ("creatures", "", "tickPassenger"), ("machines", "", "tickBlockEntities"), ("plants and blocks", "", "tickBlock"), ("plants and blocks", "", "randomTick"),
    ("plants and blocks", "", "optimiseRandomTick"), ("players", "ServerGamePacketListenerImpl", ""), ("players", "ServerConnectionListener", ""), ("players", "ServerPlayer", "doTick"),
)
BASE = {"Entity", "LivingEntity", "Mob", "PathfinderMob", "AgeableMob", "Animal", "Monster", "TamableAnimal", "AbstractVillager", "AbstractSkeleton", "WaterAnimal", "FlyingMob", "Projectile", "AbstractArrow", "Attackable", "EntityTickList", "ActivationRange"}


# ---------------------------------------------------------------- the report
def fetch(link: str) -> dict:
    code = LINK.search(link)
    if not code:
        raise Stop(f"{link} is no report of spark.", "It looks like https://spark.lucko.me/abc123")
    request = urllib.request.Request(f"https://spark.lucko.me/{code[1]}?raw=1&full=true", headers=setup.AGENT)
    try:
        with urllib.request.urlopen(request, timeout=60) as r:
            return json.load(r)
    except (OSError, ValueError) as e:
        raise Stop(f"The report could not be read: {e}", "Reports live for some weeks. Make a new one: spark profiler start --timeout 60") from None


def tree(thread: dict):
    """(node, its children) of a thread. New reports keep all calls in one list with numbers, old ones put them into each other."""
    calls = thread.get("children", [])
    if any("childrenRefs" in c for c in calls) or "childrenRefs" in thread:
        kids = lambda n: [calls[i] for i in n.get("childrenRefs", [])]  # noqa: E731
        return [calls[i] for i in thread.get("childrenRefs", [])], kids
    return calls, lambda n: n.get("children", [])


def spent(node: dict) -> float:
    times = node.get("times")
    return float(sum(times)) if times else float(node.get("time", 0))


def owner(node: dict, report: dict) -> str:
    """The plugin whose code this call is, or ""."""
    cls, method = node.get("className", ""), node.get("methodName", "")
    name = (report.get("classSources") or {}).get(cls) or (report.get("methodSources") or {}).get(f"{cls};{method};{node.get('methodDesc', '')}") or (report.get("lineSources") or {}).get(f"{cls}:{node.get('lineNumber', '')}") or ""
    return "" if name.lower() in OURS else name


def place(node: dict) -> str:
    cls, method = node.get("className", ""), node.get("methodName", "")
    return next((cause for cause, part, name in PLACES if part in cls and (not name or name == method)), "")


def creature(node: dict) -> str:
    """Villager from net.minecraft.world.entity.npc.villager.Villager; "" for the classes that all creatures share."""
    cls = node.get("className", "")
    name = cls.rsplit(".", 1)[-1].split("$")[0]
    return name if cls.startswith("net.minecraft.world.entity.") and ".ai." not in cls and name not in BASE and not cls.split(".")[4].startswith(("ai", "player")) else ""


def causes(report: dict) -> tuple[dict[tuple[str, str], float], float]:
    """{(cause, name): milliseconds in the whole measuring time}, and the busy time of the server together."""
    threads = [t for t in report.get("threads", []) if re.search(r"^Server thread|Region Scheduler Thread|^Tick Region", t.get("name", ""))]
    if not threads:
        raise Stop("The report holds nothing of the server itself.", "Make it with: spark profiler start --timeout 60")
    out: Counter = Counter()
    busy = 0.0
    for thread in threads:
        many = int(m[1]) if (m := re.search(r"\(x(\d+)\)", thread["name"])) else 1                 # Folia: sixteen threads side by side
        roots, kids = tree(thread)
        todo = [(n, ("", "")) for n in roots]
        while todo:
            node, cause = todo.pop()
            if node.get("methodName") in IDLE:
                continue
            name = owner(node, report)
            if cause[0] != "plugin":                                    # what a plugin calls belongs to the plugin
                if name:
                    cause = ("plugin", name)
                elif (here := place(node)) and (not cause[0] or cause[0] in ("creatures", "machines") and here not in ("creatures", "machines", "tracking")):
                    cause = (here, "")
                if cause[0] == "creatures" and not cause[1] and (kind := creature(node)):
                    cause = ("creatures", kind)
            below = kids(node)
            own = (spent(node) - sum(spent(k) for k in below)) / many
            if own > 0:
                out[cause] += own
                busy += own
            todo += [(k, cause) for k in below]
    return dict(out), busy


def crowds(report: dict) -> list[dict]:
    """The places with the most creatures: world, block position, how many, of which kinds."""
    out = []
    world = (((report.get("metadata") or {}).get("platformStatistics") or {}).get("world") or {})
    for w in world.get("worlds", []):
        for region in w.get("regions", []):
            for c in region.get("chunks", []):
                kinds = Counter({k.removeprefix("minecraft:"): n for k, n in (c.get("entityCounts") or {}).items()})
                out.append({"world": w.get("name", ""), "x": c.get("x", 0) * 16 + 8, "z": c.get("z", 0) * 16 + 8, "count": c.get("totalEntities", sum(kinds.values())), "kinds": kinds})
    return sorted(out, key=lambda c: -c["count"])


def measure(report: dict) -> dict:
    """Everything the sentences need, as numbers."""
    meta = report.get("metadata") or {}
    stats, system = meta.get("platformStatistics") or {}, meta.get("systemStatistics") or {}
    found, busy = causes(report)
    windows = list((report.get("timeWindowStatistics") or {}).values())
    ticks = meta.get("numberOfTicks") or sum(w.get("ticks", 0) for w in windows) or round(sum(w.get("duration", 0) / 1000 * w.get("tps", 0) for w in windows))      # some forks do not count their steps
    last = lambda d, *names: next((d[n] for n in names if isinstance(d, dict) and n in d), None)      # noqa: E731
    mspt = last(stats.get("mspt"), "last1m", "last5m") or {}
    if windows and not mspt.get("mean"):
        mspt = {"mean": sum(w.get("msptMedian", 0) for w in windows) / len(windows), "median": windows[-1].get("msptMedian"), "max": max(w.get("msptMax", 0) for w in windows)}
    cpu = system.get("cpu") or {}
    share = lambda d: (last(d, "last1m", "last15m") or 0.0) if isinstance(d, dict) else 0.0           # noqa: E731
    gc = [(k, v.get("avgTime", 0) / v["avgFrequency"]) for k, v in (stats.get("gc") or system.get("gc") or {}).items() if v.get("avgFrequency") and not re.search(r"Concurrent|Cycles", k)]      # those two work beside the server
    heap = (stats.get("memory") or {}).get("heap") or {}
    step = busy / ticks if ticks else mspt.get("mean", 0.0)
    counts = Counter({k.removeprefix("minecraft:"): n for k, n in ((stats.get("world") or {}).get("entityCounts") or {}).items()})
    rows = sorted(({"cause": c, "name": n, "ms": round(t / ticks, 1) if ticks else 0.0, "share": t / busy if busy else 0.0} for (c, n), t in found.items()), key=lambda r: -r["share"])
    return {"step": round(max(step, mspt.get("mean", 0.0) or 0.0), 1), "median": mspt.get("median"), "worst": mspt.get("max"), "tps": round(last(stats.get("tps"), "last1m", "last5m") or 0.0, 1), "players": stats.get("playerCount", 0),
            "causes": rows, "crowds": crowds(report)[:3], "creatures": counts.most_common(5), "computer": round(share(cpu.get("systemUsage")), 2), "java": round(share(cpu.get("processUsage")), 2), "cores": cpu.get("threads", 0),
            "pauses": max((p for _, p in gc), default=0.0), "memory": heap.get("used", 0) / heap["max"] if heap.get("max") else 0.0, "minecraft": (meta.get("platform") or {}).get("minecraftVersion", ""), "mods": bool(re.search(r"forge|fabric|quilt", (meta.get("platform") or {}).get("name", ""), re.I)), "day": time.strftime("%Y-%m-%d %H:%M")}


# ---------------------------------------------------------------- one cause, one change
# cause: (what it is, what helps, file, setting, new value); the last three only where one setting does it. X is the name, N a number, P a place.
SAYS = {
    "plugin": (("the plugin X", "plugin X"), ("Update X. If that does not help, look for the part of it that works at every step in its settings, or take it out for one evening and measure again.",
               "Cập nhật X. Chưa đỡ thì tìm trong cài đặt phần nào chạy liên tục, hoặc bỏ nó ra một buổi rồi đo lại.")),
    "functions": (("data pack functions that run at every step", "các function của data pack chạy ở mọi tick"), ("Look which data pack has a tick function (minecraft:tick) and let it run every second instead: schedule function NAME 1s.",
                  "Xem data pack nào có function chạy mỗi tick (minecraft:tick), cho nó chạy mỗi giây: schedule function TÊN 1s.")),
    "hoppers": (("hoppers", "phễu (hopper)"), ("Put a full chest or a composter on top of hoppers that only pass things on, and use water for long ways.", "Đặt rương hoặc thùng ủ phân lên trên phễu chỉ để chuyền đồ; đường dài thì dùng nước."),
                "config/paper-world-defaults.yml", "hopper/disable-move-event", True),
    "furnaces": (("furnaces", "lò nung"), ("Too many furnaces burn at the same time in one place. Spread them out.", "Quá nhiều lò nung chạy cùng lúc ở một chỗ. Hãy chia ra.")),
    "redstone": (("redstone", "mạch đá đỏ"), ("Find the clock that never stops: spark's page names the place under World. The faster redstone of Paper helps at once.", "Tìm mạch chạy không ngừng: trang của spark ghi vị trí ở mục World. Bật kiểu đá đỏ nhanh của Paper là đỡ ngay."),
                 "config/paper-world-defaults.yml", "misc/redstone-implementation", "ALTERNATE_CURRENT"),
    "water": (("flowing water and lava", "nước và dung nham đang chảy"), ("Something keeps opening and closing water. Let floods run dry or put blocks into them.", "Có chỗ đóng mở nước liên tục. Lấp lại hoặc để chảy cạn.")),
    "explosions": (("explosions", "các vụ nổ"), ("Let explosions share their work.", "Bật chế độ tính nổ gọn nhẹ."), "config/paper-world-defaults.yml", "environment/optimize-explosions", True),
    "new land": (("making new land", "tạo đất mới"), ("Make the land in advance at night, with Chunky and a border: chunky radius 3000, chunky start.", "Tạo sẵn đất vào ban đêm bằng Chunky và đặt giới hạn thế giới: chunky radius 3000, chunky start.")),
    "loading land": (("loading land from the disk", "tải đất từ ổ đĩa"), ("Let players see a little less far.", "Giảm tầm nhìn của người chơi một chút."), "server.properties", "view-distance", -2),
    "saving": (("saving the world", "lưu thế giới"), ("The disk is slow. Save fewer pieces at once.", "Ổ đĩa chậm. Lưu ít mảnh hơn mỗi lần."), "config/paper-world-defaults.yml", "chunks/max-auto-save-chunks-per-tick", 8),
    "spawning": (("looking for places where monsters appear", "tìm chỗ cho quái xuất hiện"), ("Fewer monsters per player.", "Giảm số quái cho mỗi người chơi."), "bukkit.yml", "spawn-limits/monsters", 45),
    "creatures": (("X", "X"), ("Fewer of them in one place: spread the farm, kill what is left over.", "Bớt số lượng ở một chỗ: chia trại ra, xử lý con thừa."), "server.properties", "simulation-distance", -1),
    "machines": (("chests, furnaces and other blocks with a life of their own", "rương, lò nung và các khối có việc riêng"), ("Fewer machines in one place; the World part of spark's page names it.", "Bớt máy móc ở một chỗ; mục World trên trang spark có ghi vị trí."), "server.properties", "simulation-distance", -1),
    "plants and blocks": (("plants, ice, fire and other changing blocks", "cây trồng, băng, lửa và các khối tự thay đổi"), ("Let the world live a little less far around each player.", "Giảm tầm hoạt động của thế giới quanh mỗi người chơi."), "server.properties", "simulation-distance", -1),
    "tracking": (("telling players where creatures move", "báo cho người chơi biết sinh vật di chuyển"), ("Fewer creatures where many players stand.", "Bớt sinh vật ở chỗ đông người."), "server.properties", "entity-broadcast-range-percentage", 80),
    "players": (("what players send", "dữ liệu người chơi gửi lên"), ("Many players do a lot at the same place. Nothing is broken; a faster computer or a second server helps.", "Nhiều người cùng hoạt động một chỗ. Không có gì hỏng; cần máy mạnh hơn hoặc thêm server.")),
    "commands": (("commands", "các lệnh"), ("Something types commands all the time: a command block or a plugin.", "Có thứ gõ lệnh liên tục: khối lệnh hoặc plugin.")),
    "": (("the server's own work, spread over many things", "việc chung của server, rải đều nhiều thứ"), ("Nothing stands out. Let the world live a little less far around each player.", "Không có gì nổi bật. Giảm tầm hoạt động của thế giới quanh mỗi người chơi."), "server.properties", "simulation-distance", -1),
}
CREATURES = {  # the usual farms, with what helps besides having fewer
    "Villager": (("Villagers think a lot. Those in a trading hall need no way to walk: one block of room each. Paper can let the ones far from players rest.", "Dân làng suy nghĩ rất nặng. Dân làng để buôn bán thì không cần chỗ đi lại: mỗi con một ô là đủ. Paper có thể cho dân làng ở xa nghỉ ngơi."), "spigot.yml", "world-settings/default/entity-activation-range/tick-inactive-villagers", False),
    "ItemEntity": (("Things lie on the ground. Collect them with hoppers or water, or let them melt together earlier.", "Đồ rơi đầy đất. Gom bằng phễu hoặc nước, hoặc cho chúng gộp lại sớm hơn."), "spigot.yml", "world-settings/default/merge-radius/item", 3.5),
}


def newer_place(file: str, name: str, minecraft: str) -> tuple[str, str]:
    """From 26.4 on Paper keeps what stood in bukkit.yml and spigot.yml in its own files."""
    import paper_config_auditor
    return paper_config_auditor.moved(file, name, minecraft)


def judge(m: dict) -> dict:
    """The one thing to say. "kind" is quiet, computer, memory or the cause."""
    top = m["causes"][0] if m["causes"] else {"cause": "", "name": "", "ms": 0.0, "share": 0.0}
    if m["step"] < 0.7 * STEP and m["tps"] >= 19:
        return {"kind": "quiet", "top": top}
    if m["pauses"] > 0.08 or m["memory"] > 0.95 and m["pauses"] > 0.04:
        return {"kind": "memory", "top": top}
    if m["computer"] > 0.9 and m["java"] < 0.5 * m["computer"]:
        return {"kind": "computer", "top": top}
    named = [c for c in m["causes"] if c["cause"]]
    top = named[0] if named and named[0]["share"] >= 0.15 else {"cause": "", "name": "", "ms": top["ms"], "share": top["share"]}
    return {"kind": top["cause"], "top": top}


def cure(m: dict, verdict: dict) -> tuple | None:
    """(file, setting, value) of the one setting that helps, or None when people have to do something."""
    row = CREATURES.get(verdict["top"]["name"]) if verdict["kind"] == "creatures" else None
    if row:
        return newer_place(*row[1:3], m["minecraft"]) + (row[3],)
    row = SAYS.get(verdict["kind"], ())
    return newer_place(*row[2:4], m["minecraft"]) + (row[4],) if len(row) > 2 else None


def words_of(m: dict, vi: bool) -> list[str]:
    """The answer in sentences: how bad, who, what to do."""
    v, i = judge(m), 1 if vi else 0
    top, out = v["top"], []
    bad = m["step"] >= STEP
    out.append((f"Mỗi tick mất {m['step']:g} ms, tối đa được 50 ms: " + ("server đang lag" if bad else "sát mức giới hạn" if m["step"] > 0.7 * STEP else "server chạy tốt") + f" (TPS {m['tps']:g} trên 20)." if vi else
                f"One step takes {m['step']:g} ms, 50 are allowed: " + ("the server lags" if bad else "close to the limit" if m["step"] > 0.7 * STEP else "the server is fine") + f" (TPS {m['tps']:g} of 20)."))
    if m["median"] and m["median"] < 0.7 * m["step"] and (m["worst"] or 0) > 500:
        out.append(f"Lag theo từng cơn: phần lớn các tick chỉ mất {m['median']:.0f} ms, nhưng tick tệ nhất mất {m['worst'] / 1000:.1f} giây. Gõ  spark tickmonitor  để biết lúc nào, rồi đo lại đúng lúc đó." if vi else
                   f"It comes in jerks: most steps take {m['median']:.0f} ms, the worst took {m['worst'] / 1000:.1f} seconds. Type  spark tickmonitor  to see when, and measure at that moment.")
    if v["kind"] == "quiet":
        out.append("Trong phút đo này server không lag. Nếu người chơi vẫn thấy giật thì do mạng của họ, hoặc chỉ giật từng lúc: gõ  spark tickmonitor  rồi đo lại đúng lúc đó." if vi else
                   "It did not lag in the minute that was measured. If players still see it, it is their connection, or it comes in jerks: type  spark tickmonitor  and measure again at that moment.")
        return out
    if v["kind"] == "memory":
        out.append(f"Bộ nhớ của Java gần đầy: {m['pauses']:.0%} thời gian dùng để dọn bộ nhớ." if vi else f"Java's memory is nearly full: {m['pauses']:.0%} of the time goes into cleaning it up.")
        out.append("Tăng cả -Xms và -Xmx trong file khởi động (chừa ít nhất 1,5 GB cho hệ thống); nếu một plugin giữ quá nhiều thì xem  spark heapsummary." if vi else "Raise both -Xms and -Xmx in the start file (leave at least 1.5 GB for the system); if a plugin keeps too much,  spark heapsummary  shows it.")
        return out
    if v["kind"] == "computer":
        out.append(f"Không phải tại server: máy đang bận {m['computer']:.0%}, riêng Java chỉ {m['java']:.0%}. Có chương trình khác hoặc khách thuê khác đang chiếm máy." if vi else f"It is not the server: the computer is {m['computer']:.0%} busy, Java only {m['java']:.0%} of it. Other programs, or other customers on a rented machine, take the rest.")
        out.append("Tắt chương trình khác. Máy thuê thì gửi số này cho nhà cung cấp, hoặc đổi gói." if vi else "Close the other programs. On a rented machine send these numbers to the provider, or change the plan.")
        return out
    if not m["causes"] or m["causes"][0]["cause"] == "" and m["causes"][0]["share"] > 0.95:
        out.append("Báo cáo này không cho thấy server đang làm gì. Đo lại bằng  spark profiler start --timeout 60" + " --engine java" if vi else "This report does not show what the server was doing. Measure again with  spark profiler start --timeout 60 --engine java")
        return out
    says = SAYS[v["kind"]]
    count = {k: n for k, n in m["creatures"]}
    who = says[0][i]
    if v["kind"] == "creatures":
        kind = re.sub(r"(?<!^)(?=[A-Z])", "_", top["name"]).lower().replace("item_entity", "item") if top["name"] else (m["creatures"][0][0] if m["creatures"] else "")
        crowd = next((c for c in m["crowds"] if not kind or kind in c["kinds"]), None)
        number = count.get(kind) or (sum(n for _, n in m["creatures"]) if not kind else 0)
        many = kind.replace("_", " ") + ("" if vi or not kind or number == 1 or kind.endswith(("s", "sheep", "squid", "cod", "salmon")) else "s")
        who = (f"{number} " if number else "") + (many or ("sinh vật" if vi else "creatures"))
        if crowd and crowd["count"] >= 25:
            here = crowd["kinds"][kind] if kind else crowd["count"]
            who += f", {here} con đứng sát nhau ở x {crowd['x']}, z {crowd['z']} ({crowd['world']})" if vi else f", {here} of them close together at x {crowd['x']}, z {crowd['z']} ({crowd['world']})"
    who = who.replace("X", top["name"])
    if m["mods"] and v["kind"] == "plugin":
        who = who.replace("plugin", "mod")
    out.append(f"Nguyên nhân chính: {who}. Phần này mất {top['ms']:g} ms mỗi tick, tức {top['share']:.0%} công việc." if vi else f"The main cause: {who}. It takes {top['ms']:g} ms of every step, {top['share']:.0%} of the work.")
    special = CREATURES.get(top["name"]) if v["kind"] == "creatures" else None
    out.append((special[0] if special else says[1])[i].replace("X", top["name"]))
    others = [c for c in m["causes"] if c is not top and c["cause"] and c["share"] >= 0.1 and (c["cause"], c["name"]) != (top["cause"], top["name"])][:2]
    if others:
        out.append(("Tiếp theo: " if vi else "Next in line: ") + "; ".join(f"{(SAYS[c['cause']][0][i] if c['cause'] != 'creatures' else c['name'] or ('sinh vật' if vi else 'creatures')).replace('X', c['name'])} {c['ms']:g} ms" for c in others) + ".")
    return out


def compare(old: dict, new: dict, vi: bool) -> str:
    was, now = old["step"], new["step"]
    change = old.get("changed")
    after = (f" Lần trước đã đổi: {change}." if vi else f" Changed since then: {change}.") if change else ""
    if now < 0.85 * was:
        return (f"Lần đo trước ({old['day']}) là {was:g} ms, giờ còn {now:g} ms: đã nhẹ hơn {1 - now / was:.0%}." if vi else f"The last time ({old['day']}) it was {was:g} ms, now {now:g} ms: {1 - now / was:.0%} less.") + after
    return (f"Lần đo trước ({old['day']}) là {was:g} ms, giờ {now:g} ms: chưa đỡ." if vi else f"The last time ({old['day']}) it was {was:g} ms, now {now:g} ms: no better.") + after + ((" Nên trả cài đặt đó về như cũ rồi thử cách khác." if vi else " Better set that back and try something else.") if change else "")


# ---------------------------------------------------------------- measuring
def console(folder: Path):
    """A function that types into the server over its remote console, or None when that is switched off."""
    props = setup.read_properties(folder)
    if props.get("enable-rcon") != "true" or not props.get("rcon.password"):
        return None
    import rcon_client

    def enter(line: str) -> str:
        done = rcon_client.execute_rcon_command(host="127.0.0.1", port=int(props.get("rcon.port") or 25575), password=props["rcon.password"], command=line, dry_run=False)
        if not done.get("ok"):
            raise Stop(f"The remote console refused: {done.get('error', 'no answer')}", "Compare rcon.password in server.properties; the server has to be restarted after a change.")
        return done.get("response", "")
    return enter


def wait_for_link(log: Path, start: int, seconds: float) -> str | None:
    """The next spark link in the log after this place in the file."""
    until = time.time() + seconds
    while time.time() < until:
        if log.is_file():
            if log.stat().st_size < start:
                start = 0                                               # the server was restarted, the log is new
            with log.open("rb") as f:
                f.seek(start)
                found = LINK.search(f.read().decode("utf-8", "replace"))
            if found:
                return found[0]
        time.sleep(1)
    return None


def profile(folder: Path, a, vi: bool) -> str:
    log = folder / "logs" / "latest.log"
    start = log.stat().st_size if log.is_file() else 0
    line, enter = f"spark profiler start --timeout {a.seconds}", console(folder)
    if enter:
        try:
            enter(line)
        except OSError as e:
            raise Stop(f"No server answers at the remote console: {e}", "Is the server running? Measure while it lags, with players on it.") from None
        say(f"Đang đo {a.seconds} giây ..." if vi else f"Measuring for {a.seconds} seconds ...")
    else:
        say(f"Gõ dòng này vào cửa sổ server, đúng lúc đang lag và có người chơi:\n  {line}\nCông cụ này chờ kết quả hiện trong nhật ký ..." if vi else
            f"Type this line into the server window, while it lags and people are playing:\n  {line}\nThis tool waits for the result in the log ...")
    found = wait_for_link(log, start, a.seconds + a.wait)
    if not found:
        raise Stop("No report came.", "Was the line typed into the window of this server? Or give the link yourself: lag https://spark.lucko.me/...")
    return found


def apply(folder: Path, change: tuple, vi: bool) -> str:
    """Writes one setting. A copy of the file with the ending .before-lag is the way back."""
    file, name, value = change
    path = folder / file
    if not path.is_file():
        raise Stop(f"{file} is not there.", "The server has to run once with this version.")
    text = path.read_text(encoding="latin-1" if file == "server.properties" else "utf-8")
    if file == "server.properties":
        old = setup.read_properties(folder).get(name, "10")
        new = str(max(3, int(old) + value)) if isinstance(value, int) and value < 0 else str(value)
        after = re.sub(rf"(?m)^{re.escape(name)}=.*$", f"{name}={new}", text) if re.search(rf"(?m)^{re.escape(name)}=", text) else text.rstrip("\n") + f"\n{name}={new}\n"
    else:
        old = setup.read_yaml(text).get(name, "")
        new = value
        after = setup.set_yaml(text, name, value)
    if str(old).lower() == str(new).lower():
        return ""
    shutil.copyfile(path, path.with_name(path.name + ".before-lag"))
    path.write_text(after, encoding="latin-1" if file == "server.properties" else "utf-8", newline="\n")
    return f"{file}: {name.replace('/', '.')} {old} -> {str(new).lower() if isinstance(new, bool) else new}"


def is_right(folder: Path, change: tuple) -> bool:
    """Is that value in the settings already? A number that shall go down is at its end at 3."""
    file, name, value = change
    path = folder / file
    if not path.is_file():
        return False
    old = setup.read_properties(folder).get(name, "10") if file == "server.properties" else setup.read_yaml(path.read_text(encoding="utf-8")).get(name, "")
    return int(old) <= 3 if file == "server.properties" and isinstance(value, int) and value < 0 else str(old).lower() == str(value).lower()


def main(a) -> int:
    folder = Path(a.where).expanduser()
    given = folder.is_file() and folder.suffix == ".json"
    folder = folder.resolve() if folder.is_dir() else None
    vi = (a.language or (setup.language_of(folder) if folder else "en")) == "vi"
    if folder and not (folder / "server.properties").is_file():
        raise Stop(f"{folder} is no server folder.", "Name the folder of the server, or the link of a report.")
    link = a.report or ("" if folder or given else a.where)
    if folder and not link:
        link = profile(folder, a, vi)
    report = json.loads(Path(a.where).expanduser().read_text(encoding="utf-8")) if given else fetch(link)
    m = measure(report)
    if a.json:
        say(json.dumps({**m, "verdict": judge(m), "setting": cure(m, judge(m)), "link": link}, ensure_ascii=False, indent=1))
        return 0
    for line in words_of(m, vi):
        say(line)
    note = folder / NOTE if folder else None
    history = json.loads(note.read_text(encoding="utf-8")) if note and note.is_file() else []
    if history:
        say(compare(history[-1], m, vi))
    change = cure(m, judge(m)) if judge(m)["kind"] not in ("quiet", "memory", "computer") else None
    changed, right = "", bool(change and folder) and is_right(folder, change)
    if right:
        say("Cài đặt giúp được việc này đã đúng sẵn; phần còn lại phải làm trong game." if vi else "The setting that helps is right already; the rest has to be done in the game.")
    elif change and folder and a.fix:
        changed = apply(folder, change, vi)
        say(f"Đã đổi một cài đặt: {changed}. Tắt rồi bật lại server, sau đó đo lại." if vi else f"One setting was changed: {changed}. Stop the server, start it, then measure again.")
    elif change:
        value = change[2] if not (isinstance(change[2], int) and not isinstance(change[2], bool) and change[2] < 0) else ("giảm 1 đến 2" if vi else "one or two less")
        say(f"Cài đặt liên quan: {change[0]}, {change[1].replace('/', '.')}: {str(value).lower() if isinstance(value, bool) else value}" + ("" if not folder else ". Thêm --fix để công cụ tự đổi.") if vi else
            f"The setting for it: {change[0]}, {change[1].replace('/', '.')}: {str(value).lower() if isinstance(value, bool) else value}" + ("" if not folder else ". With --fix this tool writes it."))
    if link:
        say(("Báo cáo đầy đủ: " if vi else "The whole report: ") + link)
    if note:
        setup.write(note, json.dumps([*history[-9:], {"day": m["day"], "step": m["step"], "tps": m["tps"], "cause": judge(m)["top"], "changed": changed, "link": link}], ensure_ascii=False, indent=1) + "\n")
    return 0
