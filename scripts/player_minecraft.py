"""Minecraft for the body of a test player: turns the answers of the mod MCKit Eyes into the neutral form of player_body.Game.

Three lines to the mod: one for the hands, which may be busy walking for ten seconds, one for the reflexes, one for the eyes of the mind.
Older versions of the mod know neither `around` nor `stop`; then walks are cut into short pieces and nobody knows what stands behind a wall.
"""
from __future__ import annotations

import contextlib
import json
import math
import re
import socket
import threading
import time
from pathlib import Path

from ai_client import Link, Refused
from mckit_project import Stop
from player_body import Clock, Game, Gone

FIGURES = {"mannequin", "villager", "wandering_trader"}
MONSTERS = {"blaze", "bogged", "breeze", "cave_spider", "creeper", "drowned", "elder_guardian", "endermite", "evoker", "ghast", "giant", "guardian", "hoglin", "husk", "illusioner", "magma_cube", "phantom", "piglin_brute", "pillager",
            "ravager", "shulker", "silverfish", "skeleton", "slime", "spider", "stray", "vex", "vindicator", "warden", "witch", "wither", "wither_skeleton", "zoglin", "zombie", "zombie_villager", "ender_dragon", "parched"}
CALM = {"enderman", "piglin", "zombified_piglin", "iron_golem", "snow_golem", "copper_golem"}         # they fight only when somebody begins
VIETNAMESE = {"chicken": "con gà", "cow": "con bò", "pig": "con heo", "sheep": "con cừu", "horse": "con ngựa", "cat": "con mèo", "wolf": "con sói", "fox": "con cáo", "rabbit": "con thỏ", "bee": "con ong", "parrot": "con vẹt", "frog": "con ếch",
              "bat": "con dơi", "turtle": "con rùa", "goat": "con dê", "panda": "con gấu trúc", "camel": "con lạc đà", "salmon": "con cá", "cod": "con cá", "tropical_fish": "con cá", "pufferfish": "con cá nóc", "dolphin": "con cá heo", "squid": "con mực",
              "spider": "con nhện", "witch": "mụ phù thủy", "slime": "con slime", "armor_stand": "một cái giá đồ", "item_frame": "một khung tranh", "painting": "một bức tranh", "boat": "một chiếc thuyền", "minecart": "một chiếc xe goòng"}
# Blocks worth a line: what a hand can open, press or read. (English, Vietnamese)
HANDLES = {"chest": ("a chest", "một cái rương"), "barrel": ("a barrel", "một cái thùng"), "door": ("a door", "một cánh cửa"), "gate": ("a gate", "một cái cổng rào"), "button": ("a button on the wall", "một cái nút trên tường"),
           "lever": ("a lever", "một cái cần gạt"), "sign": ("a sign", "một tấm biển"), "crafting table": ("a crafting table", "một cái bàn chế tạo"), "anvil": ("an anvil", "một cái đe"), "lectern": ("a book on a stand", "một quyển sách trên giá"),
           "ender chest": ("a dark chest", "một cái rương đen"), "shulker box": ("a coloured box", "một cái hộp màu"), "bed": ("a bed", "một cái giường")}
ENDS = {"something invisible": "invisible", "hole": "drop", "too high": "wall"}
WINDOWS = {"dialog": "menu", "container": "chest", "inventory": "bag", "creative inventory": "bag", "book": "book", "death": "death", "question": "question", "pause menu": "pause", "sign": "sign", "dialog waiting for the server": "waiting"}
KEYS = {"menu": "g", "bag": "inventory", "jump": "space", "sneak": "shift", "drop": "drop", "swap": "swapOffhand", "players": "tab", "escape": "esc"}
WARNING = ("This is a custom screen", "Đây là một màn hình tu")         # the game puts this button on every dialog of a server; it is no part of the place
# How the mod names the end of a walk, and what the body makes of it. "halted": something happened, the next reading of the senses says what.
WHY = {"blocked": "blocked", "hole": "deep", "window": "window", "time": "far", "left the server": "gone", **dict.fromkeys(("stopped", "hurt", "fell", "title", "spoken to", "moved", "died"), "halted")}
SLOW = 75                                                               # seconds a question may take: a client that draws with the processor stands still while it compiles a shader
BOTTOM = -66                                                            # nobody stands lower than the lowest block of a world


def fold(text: str) -> str:
    return " ".join(str(text).casefold().split())


class MinecraftGame(Game):
    name = "Minecraft"

    def __init__(self, control: Path, address: str = "", phone: bool = False, clock: Clock | None = None):
        self.control, self.address, self.phone = Path(control), address, phone
        self.clock = clock or Clock()
        self.lines: dict[str, Link] = {}
        self.locks = {name: threading.RLock() for name in ("hands", "senses", "eyes")}
        self.missing: set[str] = set()                                  # commands this version of the mod does not know
        self.done: list[list[str]] = []                                 # what was done, as `ai_client.py play` would write it
        self.last: dict = {}
        self.cards: dict[str, list] = {}                                # what can be clicked in a drawn page, by its name -> its middle
        self.chat: list[tuple[float, str]] = []                         # lines of the last minute, some can be clicked
        self.sink = 0.0
        self.around: dict = {}
        self.event = -1                                                 # the last line of `watch` that was read
        self.bag: list | None = None
        self.bag_now, self.bag_read = True, -99.0
        self.wall: dict | None = None                                   # what nobody can see and the feet ran into on the last walk
        self.can_halt = self._knows("stop")
        self.began = time.time()

    # ------------------------------------------------------------ the wire
    def _call(self, cmd: str, args: dict | None = None, line: str = "hands", timeout: float = 60, news=None) -> dict:
        with self.locks[line]:
            for last in (False, True):
                try:
                    if line not in self.lines:
                        self.lines[line] = Link(self.control)
                    return self.lines[line].call(cmd, args or {}, timeout, news)
                except Refused as error:
                    if "unknown command" in error.problem:
                        self.missing.add(cmd)
                    raise
                except Stop as error:                                   # the line broke: once more with a new one
                    old = self.lines.pop(line, None)
                    if old:
                        old.close()
                    if last and "No client" in error.problem:
                        raise Gone(error.problem, error.do) from None
                    if last:
                        raise
                    self.clock.sleep(1)
        raise AssertionError

    @staticmethod
    def _eyes() -> str:
        """A picture takes a second; the reflexes must not wait for it."""
        return "senses" if threading.current_thread().name == "reflexes" else "eyes"

    def _knows(self, cmd: str) -> bool:
        if cmd in self.missing:
            return False
        try:
            self._call(cmd, {}, "senses")
        except Refused:
            pass
        return cmd not in self.missing

    def close_lines(self) -> None:
        for link in self.lines.values():
            link.close()
        self.lines = {}

    # ------------------------------------------------------------ senses
    def senses(self) -> dict:
        now = self.clock.now()
        look = "pointer" not in self.missing and (self.bag_now or now - self.bag_read > 3)      # into the bag, without opening it: now and then, and at once when somebody pays
        s = self._call("state", {"bag": True} if look else {}, "senses", SLOW)
        if look and "bag" in s:
            self.bag, self.bag_now, self.bag_read = [self._item(i) for i in s["bag"] or []], False, now
        now = self.clock.now()
        if not s.get("in_world"):
            return {"there": False, "why": s.get("screen") or ""}
        kind, _, title = (s.get("screen") or "").partition(": ")
        window = None if not kind or kind == "chat" else title
        out = {"there": True, "at": (s["world"], s["x"], s["y"], s["z"]), "facing": s["yaw"], "pitch": s["pitch"], "ground": s.get("on_ground", True), "below": s["y"] < BOTTOM, "hearts": s.get("health", 20) / 2, "of": s.get("max_health", 20) / 2,
               "hand": self._item(s.get("held")), "window": window, "kind": WINDOWS.get(kind, "other") if window is not None else "", "dead": kind == "death" or s.get("health", 20) <= 0, "me": s.get("player", ""), "mode": s.get("gamemode", ""),
               "power": s["permission"] >= 2 if isinstance(s.get("permission"), int) else None}
        out["water"], out["under"] = s.get("in_water", self._sinking(s, now)), s.get("under_water")
        events = self._events()
        speakers = {e["text"]: e["from"] for e in events if e["what"] == "chat" and e.get("from")}
        out["by"] = next((e["by"] for e in events if e["what"] == "hurt" and e.get("by")), None)
        out["heard"] = [{"kind": "sound", "text": e["text"], "who": "", "near": e.get("steps", 99) <= 5} for e in events if e["what"] == "sound" and e.get("text")][-4:]
        for m in s.get("messages", []):
            text, who = m["text"], ""
            if m["kind"] == "chat":
                said = re.match(r"<(\w{1,16})> (.+)", text)
                who, text = (said[1], said[2]) if said else (speakers.get(text, ""), text)
                self.chat = [c for c in self.chat if now - c[0] < 90][-30:] + [(now, text)]
            out["heard"].append({"kind": "line" if m["kind"] == "actionbar" else m["kind"], "text": text, "who": who})
        out["hud"] = [b["text"] for b in s.get("bossbars") or [] if b.get("text")]
        if s.get("scoreboard"):
            out["hud"] += [s["scoreboard"]["title"], *s["scoreboard"]["lines"]]
        out["hud"] += [s["actionbar"]] if s.get("actionbar") else []
        out["bag"] = self.bag
        self.last = out
        return out

    def _events(self) -> list[dict]:
        """What happened since the last question: who hit, who spoke, what could be heard. Older mods have no such list."""
        if "watch" in self.missing:
            return []
        found: list[dict] = []
        try:
            r = self._call("watch", {"seconds": 0, **({"since": self.event} if self.event >= 0 else {})}, "senses", SLOW, lambda e: found.append(e) if isinstance(e, dict) else None)
            self.event = int(r.get("last", self.event))
        except Refused:
            pass
        return found

    def _sinking(self, s: dict, now: float) -> bool:
        """The mod does not say "in the water". Whoever neither stands nor falls quickly for more than a second is swimming (or on a ladder)."""
        before = self.last
        fast = bool(before.get("at")) and abs(s["y"] - before["at"][2]) > 0.9
        if s.get("on_ground", True) or fast or s.get("gamemode") in ("creative", "spectator"):
            self.sink = now
        return now - self.sink > 1.3

    @staticmethod
    def _item(item: dict | None) -> dict | None:
        if not item:
            return None
        return {"name": item.get("name") or item["item"].split(":")[-1].replace("_", " "), "count": item.get("count") or 1, "lore": [x for x in item.get("lore") or [] if x], "broken": bool(item.get("model_missing")), "type": item.get("model") or item["item"]}

    def things(self) -> list[dict]:
        if not self.last.get("at"):
            return []
        (_, x, y, z), yaw, found = self.last["at"], self.last["facing"], None
        if "around" not in self.missing:
            try:
                self.around = self._call("around", {"radius": 32, "limit": 80}, self._eyes(), SLOW)
                x, y, z, yaw, found = (self.around.get(k, v) for k, v in (("x", x), ("y", y), ("z", z), ("yaw", yaw), ("things", None)))
            except Refused:
                self.around = {}
        if found is None:
            found = self._call("entities", {"radius": 28, "limit": 60}, self._eyes(), SLOW)["entities"]
        out, touch = [], []
        for e in found:
            kind, words = e["type"], " ".join((e.get("text") or (e.get("name") if e.get("name_shown") is not False else "") or "").split())
            shows, block = e.get("shows") if isinstance(e.get("shows"), dict) else {}, kind == "block"
            dx, dz = e["x"] + 0.5 * block - x, e["z"] + 0.5 * block - z
            t = {"id": f"{e['x']} {e['y']} {e['z']}" if block else e["id"], "at": (e["x"] + 0.5 * block, e["y"], e["z"] + 0.5 * block), "angle": (math.degrees(math.atan2(-dx, dz)) - yaw + 180) % 360 - 180, "far": math.hypot(dx, dz), "up": e["y"] - y,
                 "seen": e["seen"] > 0 if "seen" in e else None, "view": e.get("in_view"), "words": words, "enemy": False, "loud": False, "broken": bool(shows.get("model_missing")), "type": e.get("block", kind)}
            if kind == "interaction":
                touch.append(t)                                         # nobody can see it; it makes the thing at the same place react
                continue
            if block:
                handle = HANDLES.get(e.get("kind", ""))
                if not words and not handle or e.get("kind") == "sign" and not words:
                    continue
                if e.get("open") and e.get("kind") in ("door", "gate"):
                    handle = ("an open " + handle[0].removeprefix("a "), handle[1] + " đang mở")
                t |= {"what": "words" if words else "touch", "block": True, "open": e.get("open"), **({"looks": dict(zip(("en", "vi"), handle))} if handle and not words else {})}
            elif kind == "text_display":
                t["what"] = "words"
            elif kind == "item_display":
                t |= {"what": "thing", "words": "", "inner": shows.get("name", ""), "type": shows.get("model") or shows.get("item") or kind}       # nobody sees the name of a floating thing
            elif kind == "item":
                t |= {"what": "item", "words": "", "inner": shows.get("name", ""), "type": shows.get("item") or kind}
            elif kind == "player":
                t["what"] = "player"
            elif kind in FIGURES:
                t["what"] = "figure"
            elif kind in MONSTERS or kind in CALM or e.get("hostile"):
                t |= {"what": "monster", "enemy": kind not in CALM, "loud": True}
            elif kind in ("block_display", "marker", "area_effect_cloud", "experience_orb", "lightning_bolt") or "projectile" in kind or kind in ("arrow", "firework_rocket", "falling_block", "tnt"):
                t["what"] = "block" if kind == "block_display" else ""
            else:
                t["what"] = "animal" if kind not in ("armor_stand", "item_frame", "glow_item_frame", "painting", "leash_knot") and "boat" not in kind and "minecart" not in kind and "raft" not in kind else "thing"
            plain = kind.replace("_", " ")
            if t["what"] in ("monster", "animal") or t["what"] == "thing" and kind != "item_display":
                t["looks"] = {"en": ("an " if plain[0] in "aeiou" else "a ") + plain, "vi": VIETNAMESE.get(kind) or ("một con " if t["what"] != "thing" else "một cái ") + plain}
            if t["what"]:
                out.append(t)
        for t in touch:
            for o in out:
                if math.dist((o["at"][0], o["at"][2]), (t["at"][0], t["at"][2])) < 1.6 and -2.6 < o["at"][1] - t["at"][1] < 3.2:
                    o["touch"] = t["id"]
        return sorted((o for o in out if o["what"] != "block" or o.get("touch")), key=lambda t: t["far"])

    def ways(self) -> list[dict] | None:
        way, ends = self.around.get("way"), self.around.get("way_ends") or {}
        if not way:
            return None
        return [{"angle": i * 45, "free": free, "end": ENDS.get(ends.get(name, ""), ends.get(name, "far"))} for i, (name, free) in enumerate(way.items())]

    # ------------------------------------------------------------ windows
    def window(self) -> dict | None:
        r = self._call("screen", {}, self._eyes(), SLOW)
        if not r.get("open") or r.get("kind") == "chat":
            return None
        kind, parts = WINDOWS.get(r.get("kind", ""), "other"), r.get("parts") or []
        out = {"title": r.get("title") or "", "kind": kind, "reads": [], "buttons": [], "fields": [], "things": [], "bag": [], "texts": []}
        told = []
        for p in parts:
            text = " ".join((p.get("text") or "").split())
            if p["kind"] in ("text", "item picture"):
                told += [text] if text else []
            elif p["kind"] in ("text field", "text area"):
                out["fields"].append({"words": text, "value": p.get("value") or ""})
            elif p["kind"] != "list" and text and not text.startswith(WARNING):
                out["buttons"].append({"words": text, **({"grey": True} if p.get("active") is False else {}), **({"value": p["value"]} if p.get("value") is not None else {})})
        hud = {fold(line) for line in self.last.get("hud", [])}
        controls = {fold(b["words"]) for b in out["buttons"]} | {fold(f["words"]) for f in out["fields"]}
        labels = controls | hud
        drawn, cards = self._written()
        self.cards = {}
        # The mod leaves out words that are drawn behind the window, but not their cards. A link in the chat back there cannot be clicked: a player pressed it, got nothing and complained.
        front = {d.get("card") for d in drawn}
        for c in [c for c in cards if not c.get("words") or c.get("card", 0) in front or "card" not in c]:     # a card of a drawn page: everything one click belongs to, its name first
            words = [" ".join(w.split()) for w in c.get("words") or (c.get("tooltip") or "").split("\n") if w.strip()]
            name = next((w for w in words if re.search(r"[^\W\d_]{2}", w)), "")
            if name and fold(name) not in controls:
                out["buttons"].append({"words": name, **({"more": [w for w in words if w != name]} if len(words) > 1 else {})})
                if "x" in c and "y" in c:
                    self.cards.setdefault(fold(name), [c["x"], c["y"]])
        out["texts"] = [d["text"] for d in drawn] or told
        out["reads"] = paragraphs([d for d in drawn if not d.get("card") and fold(d["text"]) not in labels]) if drawn else told
        for key, items in (("things", r.get("items")), ("bag", r.get("own_items"))):
            for i in items or []:
                one = self._item(i)
                out[key].append({"words": one["name"], "count": one["count"], "lore": one["lore"], "broken": one["broken"], "type": one["type"]})
        out["shape"] = json.dumps([out["title"], [(p.get("kind"), p.get("text"), p.get("value"), p.get("active")) for p in parts], sorted(t for t in out["texts"] if fold(t) not in hud), [(i["words"], i["count"]) for i in out["things"] + out["bag"]]], ensure_ascii=False)
        return out

    def _written(self) -> tuple[list[dict], list[dict]]:
        """(words of the picture with their place, cards that react to a click). The first version of the mod knew only whole lines."""
        for cmd in ("words", "texts"):
            if cmd not in self.missing:
                try:
                    r = self._call(cmd, {}, self._eyes(), SLOW)
                except Refused:
                    continue
                return [{**d, **({"left": d["x"] - d["width"] / 2} if "width" in d else {})} for d in r[cmd]], r.get("cards") or []
        return [], []

    # ------------------------------------------------------------ feet and eyes
    def ahead(self, angle: float, steps: float) -> tuple[float, float, float]:
        _, x, y, z = self.last["at"]
        yaw = math.radians(self.last["facing"] + angle)
        return (x - math.sin(yaw) * steps, y, z + math.cos(yaw) * steps)

    def go(self, point: tuple, near: float, seconds: float, run: bool) -> str:
        x, y, z = (round(float(v), 2) + 0.003 for v in point)           # a whole number would mean the middle of that block
        self.done.append(["walk_to", f"{x:.1f}", f"{y:.1f}", f"{z:.1f}"])
        self.wall, told = None, {}
        for again in (False, True):
            try:                                                        # sees: he does not know of walls nobody can see. careful: the feet stop in the same moment when something startles him
                self._call("walk_to", {"at": [x, y, z], "near": near, "timeout": max(1, round(seconds)), "sprint": run, "sees": True, "careful": True}, timeout=seconds + 60)
                return ""
            except Refused as error:
                why, told = error.problem, getattr(error, "why", None) or {}
                if "a screen is open" in why and "chat" in why and not again:
                    self.close()
                    continue
                break
        by = told.get("by") if isinstance(told.get("by"), dict) else {}
        if by.get("invisible"):
            self.wall = {"type": str(by.get("block", "")).split(":")[-1], "seen": False, "at": (by.get("x", x), by.get("y", y), by.get("z", z))}
        if told.get("stopped_by") in WHY and told["stopped_by"] not in ("blocked", "hole"):
            return WHY[told["stopped_by"]]
        s = self.senses_place()
        if s and math.hypot(s[0] - x, s[2] - z) <= near + 0.8 and abs(s[1] - y) < 6:
            return ""                                                   # the ground there is higher or lower than thought: arrived all the same
        if told.get("stopped_by") in WHY:
            return WHY[told["stopped_by"]]
        return "window" if "a screen" in why else "deep" if "deep drop" in why else "far" if "longer than" in why else "halted" if "stop" in why else "gone" if "connection ended" in why or "not on a server" in why else "blocked"

    def senses_place(self) -> tuple | None:
        s = self._call("state", {"keep": True})
        return (s["x"], s["y"], s["z"]) if s.get("in_world") else None

    def halt(self) -> None:
        if self.can_halt:
            try:
                self._call("stop", {}, "senses", 10)
            except Stop:
                pass

    def face(self, point: tuple | None = None, angle: float | None = None, pitch: float | None = None) -> None:
        if point:
            at = [round(point[0], 2) + 0.003, round(point[1] + 1.2, 2) + 0.003, round(point[2], 2) + 0.003]
        else:
            at = [self.last["facing"] + (angle or 0), 5.0 if pitch is None else pitch]
        self.done.append(["look_at", *(f"{v:.1f}" for v in at)])
        self._call("look_at", {"at": at})

    def blocker(self, angle: float) -> dict | None:
        """What stands in the way, looked at from close by: {type, seen}. seen is False for a block that has no picture."""
        if self.wall:
            return self.wall
        for pitch in (0.0, 38.0):
            hit = self._call("look_at", {"at": [self.last["facing"] + angle, pitch]}).get("looking_at") or {}
            if hit.get("block"):
                name = hit["block"].split(":")[-1]
                if name in ("barrier", "light", "structure_void"):
                    return {"type": name, "seen": False, "at": (hit["x"], hit["y"], hit["z"])}
        return None

    # ------------------------------------------------------------ hands
    def touch(self, thing: dict | None, hit: bool = False) -> dict:
        """Right or left mouse button. on: what reacted, None when nothing was in reach."""
        if thing:
            try:
                self._call("look_at", {"at": [thing["at"][0] + 0.003, thing["at"][1] + 0.45, thing["at"][2] + 0.003]} if thing.get("block") else {"entity": str(thing.get("touch") or thing["id"])})
            except Refused:
                return {"on": None}
            self.done.append(["attack" if hit else "use", thing.get("words") or f"{thing['at'][0]:.1f} {thing['at'][1]:.1f} {thing['at'][2]:.1f}"])
        else:
            self.done.append(["attack" if hit else "use"])
        try:
            r = self._call("attack" if hit else "use", {})
        except Refused as error:
            return {"on": None, "why": error.problem}
        did = r.get("attacked" if hit else "used")
        if not isinstance(did, dict):
            return {"on": thing.get("words") or "?" if thing and thing["what"] == "thing" and thing["far"] < 4 else None}
        if "entity" in did:
            return {"on": did["entity"].get("name") or did["entity"].get("type", "").replace("_", " ")}
        block = did.get("block", "").split(":")[-1].replace("_", " ")
        if thing and thing["what"] not in ("thing", "words", "item", "block", "touch"):
            return {"on": None, "way": block}                           # something stands between him and the figure
        return {"on": thing.get("words") or block if thing else block, "block": block}

    def press(self, words: str) -> dict:
        spot = self.cards.get(fold(words))                              # the hand goes to the card: the same words may stand on the HUD behind the window, and a click there does nothing
        self.done.append(["click", "--at", *(f"{v:g}" for v in spot)] if spot else ["click", words])
        try:
            r = self._call("click", {"at": spot} if spot else {"text": words})
            return {"on": words if len(r.get("clicked") or "") > 2 * len(words) else r.get("clicked") or words}
        except Refused as error:
            self.done.pop()
            return {"grey": True} if "switched off" in error.problem else {"on": None}

    def link(self, words: str) -> bool:
        """A line of the chat that can be clicked: opens the chat, clicks, and closes it when nothing else opened."""
        if not words or not any(fold(words) in fold(text) for _, text in self.chat):
            return False
        try:
            self._call("key", {"key": "chat"})
            self.clock.sleep(0.2)
            self._call("click", {"text": words})
            self.done += [["key", "chat"], ["click", words]]
            return True
        except Refused:
            return False
        finally:
            self.clock.sleep(0.25)
            if self._call("screen").get("kind") == "chat":
                self._call("close")

    def write(self, words: str, field: str | None) -> bool:
        try:
            self._call("type", {"text": words, "clear": True, **({"field": field} if field else {})})
            self.done.append(["type", words, *(["--field", field] if field else [])])
            return True
        except Refused:
            return False

    def say(self, words: str) -> None:
        self.done.append(["command" if words.startswith("/") else "chat", words])
        self._call("command" if words.startswith("/") else "chat", {"text": words})

    def key(self, name: str) -> None:
        self.done.append(["key", KEYS.get(name, name)])
        self._call("key", {"key": KEYS.get(name, name)})

    def select(self, number: int) -> dict | None:
        self.done.append(["select", str(number)])
        return self._item(self._call("select", {"slot": number}).get("held"))

    def close(self) -> str | None:
        self.done.append(["close"])
        return self._call("close").get("closed")

    def swim(self, seconds: float) -> None:
        self._call("key", {"key": "space", "seconds": seconds})

    def revive(self) -> bool:
        """The first button of the death screen, whatever its language. False while it is still grey."""
        r = self._call("screen")
        first = next((p for p in r.get("parts") or [] if p["kind"] == "button"), None) if r.get("kind") == "death" else None
        if not first or first.get("active") is False:
            return False
        try:
            self._call("click", {"at": [first["x"], first["y"]]})
            return True
        except Refused:
            return False

    def reachable(self) -> bool:
        """Does anything listen where the server was?"""
        host, _, port = self.address.rpartition(":") if ":" in self.address else (self.address, "", "25565")
        if not host:
            return True
        for wait in (0, 1, 2):                                          # a server that is busy with a save may refuse once
            time.sleep(wait)
            with contextlib.suppress(OSError), socket.create_connection((host, int(port)), timeout=3):
                return True
        return False

    def rejoin(self) -> bool:
        """Leaves and comes back, as somebody does who hopes to gain something by it."""
        if not self.address:
            return False
        self._call("disconnect", timeout=30)
        self.clock.sleep(1)
        self._call("connect", {"server": self.address, "packs": "accept", "timeout": 60}, timeout=120)
        return True

    # ------------------------------------------------------------ for the record and the detectors
    def picture(self, file: Path) -> None:
        self._call("shot", {"file": str(file), "settle": 1.5, "quality": 0.72, **({"zoom": 0.75} if self.phone else {})}, self._eyes(), 120)

    def crashed(self) -> str:
        """What the game wrote about its own crash; "" when it was only closed, as by a computer that is short of memory."""
        for file in [*self.control.parent.glob("crash-reports/*.txt"), *self.control.parent.glob("*/crash-reports/*.txt")]:
            if file.stat().st_mtime > self.began:
                lines = file.read_text(encoding="utf-8", errors="replace").splitlines()
                at = next((i for i, line in enumerate(lines) if line.startswith("Description:")), None)
                if at is not None:
                    return " / ".join(line.strip() for line in lines[at:at + 4] if line.strip())[13:213]
        return ""

    def troubles(self) -> list[dict]:
        """What the client complained about in its log; no player sees this."""
        try:
            found = self._call("log", {"all": True}, self._eyes(), SLOW).get("problems", [])
        except Stop:
            return []
        return [{"kind": p["kind"], "words": p["message"].splitlines()[0][:200], "files": p.get("files", [])} for p in found]


def paragraphs(drawn: list[dict]) -> list[str]:
    """Drawn lines put together again as they are read. Lines of one paragraph begin at the same place, or the first one ends in the middle of a sentence."""
    out: list[dict] = []
    for d in sorted(drawn, key=lambda d: (round(d["y"] / 5), d.get("left", d["x"]))):
        text = " ".join(d["text"].split())
        if not text:
            continue
        before = next((o for o in reversed(out) if 0 < d["y"] - o["y"] <= 13 and (abs(o["left"] - d["left"]) <= 3 if "left" in d and o["left"] is not None else abs(o["x"] - d["x"]) < 80)), None)
        if before and len(before["last"]) > 14 and not re.search(r"[.!?:»]$", before["last"]) and ("left" in d or text[:1].islower() or before["last"].endswith(",")):
            before["text"] += " " + text
            before |= {"y": d["y"], "last": text}
            continue
        same = next((o for o in reversed(out) if abs(o["y"] - d["y"]) <= 3 and "left" not in d), None)
        if same and same["text"] == text:
            continue
        out.append({"text": text, "last": text, "x": d["x"], "y": d["y"], "left": d.get("left")})
    return [o["text"] for o in out]
