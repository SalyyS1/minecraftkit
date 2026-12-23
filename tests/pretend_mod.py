"""A pretended game for the tests of the test player: a small harbour town that answers like the mod MCKit Eyes, without Minecraft.

It speaks like version 1.1 of the mod (`around`, `words`, `watch`, `pointer`, `stop`) and, with modern=False, like version 1.0 without them.
Two ways to use it. `PretendMod(folder, town)` is a real socket on 127.0.0.1 with the protocol of the mod; the reflex thread and the hands
then run side by side as in the game. `rehearsal(...)` joins body and town directly with a clock that only moves when somebody waits:
a whole evening takes a fraction of a second and the same dice give the same evening.
Faults are planted by name; the names are those of player_exam.CATALOGUE.
"""
from __future__ import annotations

import heapq
import json
import math
import socketserver
import struct
import sys
import threading
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import player_body  # noqa: E402
import player_minecraft  # noqa: E402
from ai_client import Refused  # noqa: E402

TOKEN = "p" * 48
GROUND = 61
FAULTS = ("dead-button", "raw-text", "paid-nothing", "wrong-price", "missing-model", "invisible-wall", "no-way-out", "silent-figure", "out-of-reach", "other-language", "arrival-below")


class PretendClock(player_body.Clock):
    """Time that only passes when somebody waits or walks."""

    def __init__(self):
        self.time = 0.0

    def now(self) -> float:
        return self.time

    def sleep(self, seconds: float) -> None:
        self.time += max(0.0, seconds)


class Town:
    """The world, its people and its menus. All answers have the form of the mod."""
    SPAWN = (0.5, GROUND, 14.5)

    def __init__(self, clock=None, faults: tuple = (), modern: bool = True, empty: bool = False, slow: float = 0.0, monsters: bool = True):
        self.clock, self.faults, self.modern, self.empty, self.slow, self.monsters = clock or PretendClock(), set(faults), modern, empty, slow, monsters
        self.lock = threading.RLock()
        self.name, self.mode, self.permission = "Guest_1", "adventure", 0
        self.x, self.y, self.z, self.yaw, self.pitch = *self.SPAWN, 180.0, 5.0
        self.health, self.coins, self.bag, self.slot, self.fall = 20.0, 250, [], 1, 0.0
        self.page: str | None = None
        self.cursor = None
        self.said: list[dict] = []
        self.quests = {"find": 0, "buy": 0, "defeat": 0}
        self.paid_out: set = set()
        self.kills = 0
        self.offer = ""                                                 # a line of the chat with a link, also still drawn
        self.tracker = ""                                               # a line of the HUD, still drawn behind an open window
        self.halted = self.under = False
        self.requests: list[tuple] = []
        self.log: list[dict] = []                                       # numbered events, as `watch` tells them
        self.moments = self.clock.now()
        self.blocks: dict[tuple, str] = {}
        self.entities: dict[int, dict] = {}
        self.problems: list[dict] = []
        self.next = 100
        self.bitten = -9.0
        self.died_at = 0.0
        self.build()
        if "arrival-below" in self.faults:
            self.y = -70.0
        self.title("Pretend Town", "Welcome")
        self.chat(f"{self.name} joined the game")
        if not empty:
            self.chat("[ Open the menu ] Or type /trigger town.menu at any time.")

    # ------------------------------------------------------------ the place
    def fill(self, x0, z0, x1, z1, kind):
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                self.blocks[(x, z)] = kind

    def build(self):
        self.fill(-30, -22, 30, 20, ".")
        if self.empty:
            return
        for x0, z0, x1, z1 in ((-31, -23, 31, -23), (-31, 21, 31, 21), (-31, -23, -31, 21), (31, -23, 31, 21), (-22, -14, -14, -8), (12, -16, 20, -10), (-26, 12, -18, 18), (16, 12, 24, 18), (-4, -21, 4, -21), (-4, -21, -4, -14), (4, -21, 4, -14)):
            self.fill(x0, z0, x1, z1, "#")
        self.fill(-20, 1, 20, 7, "~")
        self.fill(-2, 1, 2, 7, ".")
        self.fill(26, 1, 29, 7, ".")
        self.blocks[(24, 9)] = "C"                                      # a chest somebody forgot
        self.chest = [{"name": "Dried Fish", "count": 3}, {"name": "Old Map"}]
        self.lan = self.add("mannequin", 5.5, -3.5, name="Lan")
        self.add("interaction", 5.5, -3.5)
        self.bao = self.add("mannequin", -8.5, -4.5, name="Bao")
        self.add("interaction", -8.5, -4.5)
        self.add("text_display", 16.5, -8.5, up=3, text="Shop")
        self.add("text_display", 0.5, -13.5, up=3, text="Old tower")
        self.add("text_display", 3.5, 11.5, up=2, text="Press G for the menu")
        self.add("item_display", 10.5, -8.5, up=1, shows={"item": "minecraft:paper", "name": "Paper", "model": "town:lantern"})
        self.treasures = [self.add("item_display", x, z, up=up, shows={"item": "minecraft:stick", "name": "River Lantern", "model": "town:trinket"}) for x, z, up in ((-27.5, -19.5, 1), (0.5, -18.5, 1), (27.5, -19.5, 1), (-28.5, 16.5, 1), (28.5, 5.5, 1))]
        if "out-of-reach" in self.faults:
            self.blocks[(8, 9)] = "#"
            self.entities[self.treasures[1]] |= {"x": 8.5, "z": 9.5, "y": GROUND + 7.0}
        if "missing-model" in self.faults:
            self.add("item_display", 1.5, 9.5, up=1, shows={"item": "minecraft:paper", "name": "Paper", "model": "town:gone", "model_missing": True})
        if "invisible-wall" in self.faults:
            self.fill(-13, -5, -13, 0, "i")
            self.fill(-13, -7, -13, -6, "i")
        if "no-way-out" in self.faults:
            self.fill(8, -7, 10, -5, "o")
            self.entities[next(i for i, e in self.entities.items() if e["type"] == "item_display" and e["shows"]["name"] == "Paper")] |= {"x": 9.5, "z": -5.5}

    def add(self, kind, x, z, up=0.0, **more) -> int:
        self.next += 1
        self.entities[self.next] = {"id": self.next, "type": kind, "x": x, "y": GROUND + up, "z": z, **more}
        return self.next

    def kind(self, x, z) -> str:
        return self.blocks.get((math.floor(x), math.floor(z)), " ")

    # ------------------------------------------------------------ messages
    def tell(self, kind, text):
        self.said.append({"kind": kind, "text": text, "seconds_ago": 0.0})
        self.event(kind, text=text)

    def event(self, what, **more):
        self.log.append({"n": len(self.log) + 1, "what": what, **more})

    def chat(self, text):
        self.tell("chat", text)

    def title(self, text, sub=""):
        self.tell("title", text)
        if sub:
            self.tell("subtitle", sub)

    # ------------------------------------------------------------ time
    def pass_time(self):
        now = self.clock.now()
        left, self.moments = min(5.0, now - self.moments), now
        while left > 0:
            dt, left = min(0.25, left), left - 0.25
            self.tick(dt)

    def tick(self, dt):
        if self.page == "death":
            return
        ground = self.floor()
        if self.y > ground + 0.05 or self.y < -60:
            self.fall += 22 * dt
            self.y = max(ground, self.y - self.fall * dt) if self.y >= ground else self.y - self.fall * dt
            if self.y < -100:
                self.die(f"{self.name} fell out of the world")
            return
        self.fall = 0.0
        for e in [e for e in self.entities.values() if e["type"] == "zombie"]:
            far = math.dist((e["x"], e["z"]), (self.x, self.z))
            if 1.6 < far < 14:
                step = min(far - 1.4, 2.3 * dt)
                nx, nz = e["x"] + (self.x - e["x"]) / far * step, e["z"] + (self.z - e["z"]) / far * step
                if self.kind(nx, nz) not in "#~i":
                    e["x"], e["z"] = nx, nz
            elif far <= 1.7 and self.clock.now() - self.bitten > 1.0:
                self.bitten = self.clock.now()
                self.health = max(0.0, self.health - 2.5)
                self.event("hurt", hearts=1.2, cause="mob_attack", by={"id": e["id"], "type": "zombie"})
                if self.health <= 0:
                    return self.die(f"{self.name} was slain by Zombie")
        if self.monsters and not self.empty and self.quests["defeat"] < 3 and math.dist((self.x, self.z), (24.5, -16.5)) < 11 and not any(e["type"] == "zombie" for e in self.entities.values()):
            for dx, dz in ((3, 0), (-3, 0), (0, -3))[: 3 - self.quests["defeat"]]:
                self.add("zombie", 24.5 + dx, -16.5 + dz)
        for i in list(self.treasures) if not self.empty else ():
            e = self.entities[i]
            if math.dist((e["x"], e["z"]), (self.x, self.z)) < 2.4 and abs(e["y"] - 1 - self.y) < 2.5 and self.quests["find"] < 5:
                self.treasures.remove(i)
                del self.entities[i]
                self.quests["find"] += 1
                self.chat(f"Lost treasures  {self.quests['find']}/5")
                if self.quests["find"] == 5:
                    self.chat("Quest finished! Click here for your reward.")
        if self.health < 20:
            self.health = min(20.0, self.health + 0.35 * dt)

    def floor(self) -> float:
        kind = self.kind(self.x, self.z)
        return GROUND - 3 if kind == "o" else GROUND - 1 if kind == "~" else -999.0 if kind == " " else GROUND

    def die(self, words):
        self.health, self.page, self.died_at = 0.0, "death", self.clock.now()
        self.chat(words)

    def open(self, page):
        self.page = page

    # ------------------------------------------------------------ the mod
    def answer(self, cmd: str, args: dict) -> dict:
        self.requests.append((cmd, args))
        if cmd not in ("walk_to",):
            with self.lock:
                self.pass_time()
                return self._answer(cmd, args)
        return self.walk(args)

    def _answer(self, cmd: str, args: dict) -> dict:
        do = getattr(self, f"do_{cmd}", None)
        if do is None or not self.modern and cmd in ("around", "stop", "watch", "words", "pointer"):
            raise LookupError(f'unknown command "{cmd}"')
        return do(args)

    def do_hello(self, args):
        return {"mod": "pretended", "in_world": True, "loading": False}

    def screen_name(self):
        return None if self.page is None else {"death": "death: You Died!", "bag": "inventory: Crafting", "chest": "container: Chest"}.get(self.page) or f"dialog: {self.view()['title']}"

    def do_state(self, args):
        out = {"in_world": True, "server": "localhost", "player": self.name, "gamemode": self.mode, "world": "minecraft:overworld", "x": round(self.x, 3), "y": round(self.y, 3), "z": round(self.z, 3), "yaw": (self.yaw + 180) % 360 - 180, "pitch": self.pitch,
               "on_ground": self.fall == 0 and self.y >= -60 and self.kind(self.x, self.z) != "~", "health": max(0.01, round(self.health, 1)) if self.health > 0 else 0.0, "max_health": 20.0, "food": 20, "level": 0, "slot": self.slot, "held": self.held(), "screen": self.screen_name(), "messages": [] if args.get("keep") else self.said}
        if not self.empty:
            out |= {"bossbars": [{"text": f"{self.coins}", "progress": 1.0, "color": "white", "style": "progress"}], "actionbar": f"Lost treasures  {self.quests['find']}/5"}
        if self.modern:
            out |= {"permission": self.permission, "in_water": self.kind(self.x, self.z) == "~", "under_water": self.under, **({"bag": [self.item(i) for i in self.bag]} if args.get("bag") else {})}
        if not args.get("keep"):
            self.said = []
        return out

    @staticmethod
    def item(i):
        return {"item": "minecraft:stick", "name": i["name"], "count": i.get("count", 1), "model": i.get("model", "town:" + i["name"].lower().replace(" ", "_")), **({"model_missing": True} if i.get("broken") else {})}

    def held(self):
        return self.item(self.bag[self.slot - 1]) if len(self.bag) >= self.slot else None

    def near(self, radius):
        found = [e for e in self.entities.values() if math.dist((e["x"], e["z"]), (self.x, self.z)) <= radius]
        return sorted(({**e, "distance": math.dist((e["x"], e["z"]), (self.x, self.z))} for e in found), key=lambda e: e["distance"])

    def do_entities(self, args):
        found = self.near(args.get("radius", 32))
        return {"count": len(found), "entities": found[: args.get("limit", 40)]}

    def free(self, angle, most=30):
        yaw = math.radians(self.yaw + angle)
        for d in range(1, most):
            kind = self.kind(self.x - math.sin(yaw) * d, self.z + math.cos(yaw) * d)
            if kind in "#C~i o" and not (kind == "o" and self.kind(self.x, self.z) == "o") or self.kind(self.x, self.z) == "o" and kind != "o":
                return d - 1, {"#": "wall", "C": "wall", "~": "water", "i": "something invisible", " ": "hole", "o": "hole"}.get(kind, "wall")
        return most, "far"

    def do_around(self, args):
        """Only what can be seen, with the place told from where he looks."""
        things = []
        for e in self.near(args.get("radius", 32)):
            steps = max(1, int(e["distance"]))
            if any(self.kind(self.x + (e["x"] - self.x) * i / steps, self.z + (e["z"] - self.z) * i / steps) == "#" for i in range(1, steps)):
                continue
            angle = (math.degrees(math.atan2(-(e["x"] - self.x), e["z"] - self.z)) - self.yaw + 180) % 360 - 180
            things.append({**e, "seen": 1.0, "in_view": abs(angle) <= 50, "angle": round(angle), "steps": steps, **({"name_shown": True} if e.get("name") else {}), **({"hostile": True} if e["type"] == "zombie" else {}), **({"invisible": True} if e["type"] == "interaction" else {})})
        sides = ("ahead", "ahead right", "right", "behind right", "behind", "behind left", "left", "ahead left")
        free = {side: self.free(i * 45) for i, side in enumerate(sides)}
        if not self.empty and (far := math.dist((24.5, 9.5), (self.x, self.z))) < 20:
            angle = (math.degrees(math.atan2(-(24.5 - self.x), 9.5 - self.z)) - self.yaw + 180) % 360 - 180
            things.append({"type": "block", "block": "chest", "kind": "chest", "x": 24, "y": GROUND, "z": 9, "distance": round(far, 1), "seen": 1.0, "in_view": abs(angle) <= 50, "angle": round(angle), "steps": round(far)})
        return {"x": self.x, "y": self.y, "z": self.z, "yaw": self.yaw, "things": things[: args.get("limit", 60)], "hidden": 0, "way": {k: v[0] for k, v in free.items()}, "way_ends": {k: v[1] for k, v in free.items() if v[1] != "far"}}

    def do_watch(self, args):
        fresh = [e for e in self.log if e["n"] > args.get("since", len(self.log))]
        return {"last": len(self.log), "events": len(fresh), "_news": fresh}

    def do_pointer(self, args):
        return {"x": 0, "y": 0, "bag": [self.item(i) for i in self.bag]}

    # -- windows
    def view(self) -> dict:
        """title, texts [(text, x, y, link)], buttons."""
        f, done = self.faults, lambda q: q in self.paid_out
        state = lambda q, n: "done" if done(q) else "CLAIM" if self.quests[q] >= n else "active"      # noqa: E731
        pages = {
            "home": ("Where to?", [("Where to?", 213, 60, 0), ("Press G to open this menu", 213, 180, 0)], ["Lan", "Quests", "Shop", "Places"]),
            "talk": ("Lan", [("Lan", 130, 60, 0), ("Choose a lantern and make a wish" + (", null." if "raw-text" in f else "."), 220, 72, 0), ("The river carries it for you.", 215, 83, 0)], ["Any work for me?", "Goodbye"]),
            "bao": ("Bao", [("Bao", 130, 60, 0), ("The fish are late this year. Look at the old tower!", 220, 72, 0)], ["Goodbye"]),
            "shop": ("Shop", [(f"{self.coins} coins", 80, 50, 0), (self.shop_answer, 330, 50, 0), ("Bamboo Spear", 100, 100, 1), ("60", 100, 126, 0), ("Lotus Fan", 210, 100, 1), ("90", 210, 126, 0), ("River Lantern", 320, 100, 1), ("25", 320, 126, 0)], ["Back"]),
            "places": ("Places", [("Places", 213, 40, 0)], ["Landmark", "Shop street", "Tavern", "Back"]),
            "quests": ("Quests", [("Lost treasures", 120, 60, 1), ("Find 5: River Lantern", 130, 70, 0), (state("find", 5), 300, 60, 0), ("First deal", 115, 90, 1), ("Buy one thing in the shop", 135, 100, 0), (state("buy", 1), 300, 90, 0), ("Trouble at the edge", 125, 120, 1),
                                  ("Besiege die drei Zombies am Rand der Stadt und komm dann zu mir zurück" if "other-language" in f else "Defeat 3 zombies", 125, 130, 0), (state("defeat", 3), 300, 120, 0)], ["Back"]),
            "bag": ("Crafting", [], []),
            "chest": ("Chest", [], []),
            "death": ("You Died!", [("Score: 0", 213, 100, 0)], ["Respawn", "Title Screen"]),
        }
        title, texts, buttons = pages[self.page]
        return {"title": title, "texts": texts, "buttons": buttons}

    shop_answer = "Click an item to buy it"

    def do_screen(self, args):
        if self.page is None:
            return {"open": False, "gui_width": 427, "gui_height": 240, "gui_scale": 2}
        v = self.view()
        grey = self.page == "death" and self.clock.now() - self.died_at < 1.0
        parts = [{"kind": "button", "text": b, "active": not grey, "x": 213, "y": 150 + 22 * i, "width": 130, "height": 20} for i, b in enumerate(v["buttons"])]
        if self.page not in ("bag", "death", "chest"):
            parts.append({"kind": "button", "text": "This is a custom screen. Click for more info", "active": True, "x": 400, "y": 10, "width": 20, "height": 20})
        out = {"open": True, "kind": {"death": "death", "bag": "inventory", "chest": "container"}.get(self.page, "dialog"), "title": v["title"], "gui_width": 427, "gui_height": 240, "gui_scale": 2, "parts": parts}
        if self.page in ("bag", "chest"):
            out |= {"slots": 9, "items": [{"slot": n, "x": 0, "y": 0, **self.item(i)} for n, i in enumerate(self.chest)] if self.page == "chest" else [], "own_items": [{"slot": 36 + n, "x": 0, "y": 0, **self.item(i)} for n, i in enumerate(self.bag)]}
        return out

    def do_texts(self, args):
        """Version 1.0 gave every line of a drawn page in one piece."""
        if self.page is None:
            return {"texts": []}
        v, rows = self.view(), {}
        for text, x, y, _ in v["texts"]:
            rows.setdefault(y, []).append((x, text))
        return {"texts": [{"text": "".join(t for _, t in sorted(row)), "x": 213, "y": y} for y, row in rows.items()] + [{"text": b, "x": 213, "y": 150 + 22 * i} for i, b in enumerate(v["buttons"])]}

    def do_words(self, args):
        """Words one by one. Everything one click belongs to is a card: a name, and what stands below or beside it."""
        if self.page is None:
            return {"screen": None, "words": []}
        v = self.view()
        words = [{"text": b, "x": 213, "y": 150 + 22 * i, "width": 6 * len(b), "height": 8, "part": "window"} for i, b in enumerate(v["buttons"])]
        cards: list[dict] = []
        for text, x, y, link in v["texts"]:
            one = {"text": text, "x": x, "y": y, "width": 6 * len(text), "height": 8, "part": "window"}
            if link:
                cards.append({"card": len(cards) + 1, "words": [text], "x": x, "y": y, "width": 80, "height": 30, "does": "run command"})
            mine = next((c for c in cards if abs(c["x"] - x) < (40 if self.page == "shop" else 230) and 0 <= y - c["y"] < 28), None)
            if mine:
                one |= {"card": mine["card"], "click": True}
                mine["words"] += [text] if text not in mine["words"] else []
            words.append(one)
        if self.offer:                                                  # words behind a window are left out, their cards are not
            cards.append({"card": len(cards) + 1, "words": [self.offer], "x": 90, "y": 200, "width": 160, "height": 8, "does": "run command"})
        return {"screen": self.screen_name(), "words": words, **({"cards": cards} if cards else {})}

    def do_click(self, args):
        words = args.get("text", "")
        if self.page == "chat":
            self.page = None
            if "menu" in words.lower():
                self.open("home")
                return {"clicked": words, "kind": "text"}
            if "reward" in words.lower():
                self.open("quests")
                return {"clicked": words, "kind": "text"}
            raise LookupError(f'nothing to click with the text "{words}".')
        if self.page is None:
            raise LookupError("no screen is open, so there is nothing to click.")
        v = self.view()
        cards = self.do_words({}).get("cards", [])
        if "at" in args:
            x, y = args["at"]
            words = next((c["words"][0] for c in cards if abs(c["x"] - x) <= c["width"] / 2 and abs(c["y"] - y) <= c["height"] / 2), v["buttons"][0])
        elif self.tracker and words.lower() in self.tracker.lower() and not any(words.lower() in b.lower() for b in v["buttons"]):
            return {"clicked": self.tracker, "kind": "text", "screen": self.screen_name()}      # the mod takes the first text with these words, and the HUD is drawn first
        thing = next((i for i in self.chest if words.lower() in i["name"].lower()), None) if self.page == "chest" else None
        if thing:                                                       # one click takes it into the bag
            self.chest.remove(thing)
            self.bag.append(thing)
            return {"clicked": thing["name"], "kind": "slot", "screen": self.screen_name()}
        button = next((b for b in v["buttons"] if b.lower() == words.lower()), None) or next((b for b in v["buttons"] if words.lower() in b.lower()), None)
        card = next((t for t, _, _, link in v["texts"] if link and words.lower() in t.lower()), None)
        if not button and not card:
            raise LookupError(f'nothing to click with the text "{words}". Open screen: dialog')
        if self.page == "death" and self.clock.now() - self.died_at < 1.0:
            raise LookupError('"Respawn" is there but switched off')
        self.pressed(button or card)
        return {"clicked": button or card, "kind": "control" if button else "text", "x": 0, "y": 0, "screen": self.screen_name()}

    def pressed(self, what):
        f, page = self.faults, self.page
        if what in ("Back",):
            self.open("home")
        elif what == "Goodbye":
            self.page = None
        elif what == "Respawn":
            self.health, self.page, self.fall = 20.0, None, 0.0
            self.x, self.y, self.z = self.SPAWN
            self.y = -70.0 if "arrival-below" in f else self.y
        elif what == "Title Screen":
            self.page = None
        elif page == "home":
            self.shop_answer = "Click an item to buy it"
            self.open({"Lan": "talk", "Quests": "quests", "Shop": "shop", "Places": "places"}[what])
        elif what == "Any work for me?":
            self.open("quests")
        elif page == "places":
            if what == "Tavern" and "dead-button" in f:
                return
            self.x, self.z = {"Landmark": (0.5, -12.5), "Shop street": (16.5, -8.5), "Tavern": (-22.5, 10.5)}[what]
            self.y, self.page = GROUND, "places" if "window-stays" in f else None
        elif page == "shop":
            price = {"Bamboo Spear": 85 if "wrong-price" in f else 60, "Lotus Fan": 90, "River Lantern": 25}[what]
            if self.coins < price:
                self.shop_answer = "Not enough coins"
                return
            self.coins -= price
            self.quests["buy"] = 1
            self.shop_answer = "Bought! It is in your bag"
            if not (what == "River Lantern" and "paid-nothing" in f):
                self.bag.append({"name": what})
        elif page == "quests":
            quest, need, coins = {"Lost treasures": ("find", 5, 60), "First deal": ("buy", 1, 30), "Trouble at the edge": ("defeat", 3, 90)}[what]
            if self.quests[quest] >= need and quest not in self.paid_out:
                self.paid_out.add(quest)
                self.coins += coins
            elif quest not in self.paid_out:
                self.chat("Not finished yet")

    def do_close(self, args):
        before = self.screen_name()
        if self.page != "death":
            self.page = None
        return {"closed": before}

    def do_key(self, args):
        key = args["key"]
        if key == "chat":
            self.page = "chat" if self.page is None else self.page
        elif key == "g" and self.page is None and not self.empty:
            self.open("home")
        elif key == "inventory":
            self.page = None if self.page == "bag" else "bag" if self.page is None else self.page
        elif key == "space":
            self.under = False
        elif key == "esc":
            self.page = None if self.page != "death" else self.page
        elif key == "drop" and self.held():
            self.bag.pop(self.slot - 1)
        return {"key": key, "screen": self.screen_name() if self.page != "chat" else "chat: Chat screen"}

    def do_select(self, args):
        self.slot = args["slot"]
        return {"slot": self.slot, "held": self.held()}

    def do_command(self, args):
        text = args["text"]
        if text == "/trigger town.menu" and not self.empty:
            self.open("home")
        elif text == "/help":
            self.chat("/trigger /msg /me /list")
        else:
            self.chat("Unknown or incomplete command, see below for error")
        return {"sent": text}

    def do_chat(self, args):
        self.chat(f"<{self.name}> {args['text']}")
        return {"sent": args["text"]}

    def do_type(self, args):
        raise LookupError("no screen is open to type into.")

    # -- the world
    def do_look_at(self, args):
        if "entity" in args:
            e = self.entities.get(int(args["entity"]))
            if not e:
                raise LookupError(f'no entity "{args["entity"]}" within 64 blocks')
            self.yaw = math.degrees(math.atan2(-(e["x"] - self.x), e["z"] - self.z))
        elif len(args["at"]) == 2:
            self.yaw, self.pitch = args["at"]
        else:
            self.yaw = math.degrees(math.atan2(-(args["at"][0] - self.x), args["at"][2] - self.z))
        return {"yaw": self.yaw, "pitch": self.pitch, "looking_at": self.target()}

    def target(self):
        yaw = math.radians(self.yaw)
        front = [e for e in self.near(4.2) if abs((math.degrees(math.atan2(-(e["x"] - self.x), e["z"] - self.z)) - self.yaw + 180) % 360 - 180) < 14 and e["type"] not in ("item_display", "text_display")]
        for i in range(1, 9):
            x, z = self.x - math.sin(yaw) * i / 2, self.z + math.cos(yaw) * i / 2
            if self.kind(x, z) in "#iC":
                if not front or front[0]["distance"] > i / 2:
                    return {"block": {"i": "minecraft:barrier", "C": "minecraft:chest"}.get(self.kind(x, z), "minecraft:bricks"), "x": math.floor(x), "y": GROUND, "z": math.floor(z), "side": "north"}
        return {"entity": front[0]} if front else None

    def do_use(self, args, attack=False):
        if self.page is not None:
            raise LookupError("a screen covers the world.")
        seen = self.target()
        e = (seen or {}).get("entity")
        if (seen or {}).get("block") == "minecraft:chest" and not attack:
            self.open("chest")
        if e and e["type"] in ("interaction", "mannequin") and not attack:
            who = min((self.lan, self.bao), key=lambda i: math.dist((self.entities[i]["x"], self.entities[i]["z"]), (e["x"], e["z"])))
            if not (who == self.bao and "silent-figure" in self.faults):
                self.open("talk" if who == self.lan else "bao")
        if e and e["type"] == "zombie" and attack:
            z = self.entities[e["id"]]
            z["hits"] = z.get("hits", 0) + 1
            far = max(0.1, e["distance"])
            z["x"], z["z"] = z["x"] + (z["x"] - self.x) / far * 1.5, z["z"] + (z["z"] - self.z) / far * 1.5
            if z["hits"] >= 4:
                del self.entities[e["id"]]
                self.kills += 1
                self.quests["defeat"] = min(3, self.quests["defeat"] + 1)
                if self.quests["defeat"] == 3:
                    self.chat("Quest finished! Click here for your reward.")
        return {"attacked" if attack else "used": seen or "the air", "screen": self.screen_name()}

    def do_attack(self, args):
        return self.do_use(args, True)

    def do_stop(self, args):
        self.halted = True
        return {"stopped": True}

    def do_shot(self, args):
        file = Path(args["file"])
        file.write_bytes(b"\xff\xd8\xff\xd9" if file.suffix != ".png" else png(8, 8))
        return {"file": str(file), "width": 854, "height": 480, "bytes": 4}

    def do_log(self, args):
        return {"problems": self.problems, "kinds": {}}

    # -- walking takes time, and the town goes on meanwhile
    def way(self, goal):
        """A* over the blocks the client knows; a wall nobody sees is a wall for the feet."""
        start, end = (math.floor(self.x), math.floor(self.z)), (math.floor(goal[0]), math.floor(goal[2]))
        inside = self.kind(self.x, self.z) == "o"
        line, came, cost = [(0, start)], {start: None}, {start: 0}
        while line:
            _, cell = heapq.heappop(line)
            if cell == end:
                path = []
                while cell:
                    path.append(cell)
                    cell = came[cell]
                return path[::-1][1:]
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                after = (cell[0] + dx, cell[1] + dz)
                kind = self.blocks.get(after, " ")
                if kind in ("#C " if self.sees else "#Ci ") or inside and kind != "o" or len(cost) > 6000:
                    continue
                price = cost[cell] + (4 if kind == "~" else 1)
                if price < cost.get(after, 1e9):
                    cost[after], came[after] = price, cell
                    heapq.heappush(line, (price + abs(after[0] - end[0]) + abs(after[1] - end[1]), after))
        return None

    def stopped(self, kind, words, by=None):
        """A walk that did not arrive, told as the mod does: in words, and since version 1.1 also for programs."""
        error = LookupError(f"did not arrive: {words}. The player is at {self.x:.1f} {self.y:.1f} {self.z:.1f}")
        if self.modern:
            error.why = {"stopped_by": kind, "by": by, "x": self.x, "y": self.y, "z": self.z}
        return error

    def walk(self, args):
        with self.lock:
            self.pass_time()
            if self.page is not None:
                raise LookupError("a screen is open, the player cannot walk. Open screen: dialog")
            goal, near, until = args["at"], args.get("near", 0.6), self.clock.now() + args.get("timeout", 30)
            self.halted, self.sees, careful, known = False, bool(args.get("sees")) and self.modern, bool(args.get("careful")) and self.modern, len(self.log)
            path = self.way(goal) if self.kind(*goal[::2]) not in "#iC " else None
        speed, stuck = (5.6 if args.get("sprint") else 4.3), 0.0
        while True:
            with self.lock:
                self.pass_time()
                if math.dist((self.x, self.z), (goal[0], goal[2])) <= near and abs(self.y - goal[1]) <= 1.3:
                    return {"x": self.x, "y": self.y, "z": self.z}
                startled = next((e for e in self.log[known:] if e["what"] in ("hurt", "title", "death")), None) if careful else None
                if startled:
                    raise self.stopped({"death": "died"}.get(startled["what"], startled["what"]), "something happened", startled)
                if self.page is not None:
                    raise self.stopped("window", "a screen opened")
                if self.halted:
                    raise self.stopped("stopped", "it was stopped")
                if self.clock.now() > until:
                    raise self.stopped("time", f"it took longer than {args.get('timeout', 30)} s")
                target = (path[0][0] + 0.5, path[0][1] + 0.5) if path else (goal[0], goal[2])
                far = math.dist(target, (self.x, self.z))
                if path and far < 0.4:
                    path.pop(0)
                    if not path and math.dist((self.x, self.z), (goal[0], goal[2])) > near + 1:
                        raise self.stopped("blocked", "the way is blocked")
                    continue
                step = min(far, speed * 0.1)
                self.yaw = math.degrees(math.atan2(-(target[0] - self.x), target[1] - self.z)) if far > 0.05 else self.yaw
                nx, nz = self.x + (target[0] - self.x) / max(far, 0.01) * step, self.z + (target[1] - self.z) / max(far, 0.01) * step
                kind = self.kind(nx, nz)
                if kind in "#iC" or self.kind(self.x, self.z) == "o" and kind != "o" and self.y < GROUND - 1.3:
                    stuck += 0.1
                    if stuck > 0.6:
                        raise self.stopped("blocked", "no way was found and the straight line is blocked", {"block": "barrier", "invisible": True, "x": math.floor(nx), "y": GROUND, "z": math.floor(nz)} if kind == "i" else {"block": "bricks"})
                elif kind == " " and path is None:
                    raise self.stopped("hole", "no way was found, and straight ahead is a deep drop")
                else:
                    self.x, self.z = nx, nz
                    if kind == "o":
                        self.y = min(self.y, GROUND - 0.1)
            self.clock.sleep(0.1)


class DirectLink:
    """The wire without a socket: for rehearsals in one thread."""

    def __init__(self, town: Town):
        self.town = town

    def call(self, cmd, args, timeout=60, news=None):
        self.town.clock.sleep(0.03)
        try:
            r = json.loads(json.dumps(self.town.answer(cmd, args)))
            for event in r.pop("_news", []):
                news and news(event)
            return r
        except LookupError as error:
            refused = Refused(error.args[0])
            refused.why = getattr(error, "why", None) or {}
            raise refused from None

    def close(self):
        pass


class DirectGame(player_minecraft.MinecraftGame):
    def __init__(self, town: Town, phone: bool = False):
        self.town = town
        super().__init__(Path("unused"), "localhost", phone, town.clock)

    def _call(self, cmd, args=None, line="hands", timeout=60, news=None):
        self.lines.setdefault(line, DirectLink(self.town))
        return super()._call(cmd, args, line, timeout, news)


class PretendMod:
    """The same town behind a real socket with the control file of the mod."""

    def __init__(self, folder: Path, town: Town):
        self.town, self.folder = town, Path(folder)

        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                for raw in self.rfile:
                    request = json.loads(raw)
                    if request.get("token") != TOKEN:
                        return self.send({"ok": False, "error": "wrong token"})
                    try:
                        result = town.answer(request["cmd"], request["args"])
                        for event in result.pop("_news", []):
                            self.send({"event": event})
                        self.send({"ok": True, "result": result})
                    except LookupError as error:
                        self.send({"ok": False, "error": error.args[0], "why": getattr(error, "why", None)})

            def send(self, value):
                self.wfile.write((json.dumps(value) + "\n").encode())

        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler, bind_and_activate=True)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.control = self.folder / "mckit-eyes.json"
        self.control.write_text(json.dumps({"port": self.server.server_address[1], "token": TOKEN, "pid": 1, "version": "pretended"}))

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def rehearsal(character: dict, out: Path, faults: tuple = (), minutes: float = 6, modern: bool = True, language: str = "en", **town):
    """(body, town) without threads and sockets, on a pretended clock."""
    place = Town(PretendClock(), faults, modern, **town)
    body = player_body.Body(DirectGame(place, character.get("device") == "phone"), character, out, minutes, language, place.clock)
    body._beat()
    return body, place


def png(width: int, height: int, colour=(120, 150, 90)) -> bytes:
    rows = b"".join(b"\0" + bytes(colour) * width for _ in range(height))
    part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))      # noqa: E731
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b"")
