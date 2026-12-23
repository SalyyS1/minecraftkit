#!/usr/bin/env python3
"""What a newcomer finds on a server of server_setup.py: the place where he arrives and, on islands, the first tasks.

    server_arrival.py draw [--picture OUT.jpg]     for maintainers: draws the arrival island again into data/arrival-island.json (needs numpy)

Kinds without land of their own (SkyBlock, OneBlock) get an empty world with one small island in it. Nobody can break it, and whoever
falls off stands on it again. A spawn made with mckit.py takes its place later: `deploy` makes it the main world, and the next
`server_setup.py start` protects that one. On every other public server the surroundings of the arrival point are protected.
The rest is standard library only.
"""
from __future__ import annotations

import base64
import functools
import json
import re
from pathlib import Path

import mc_versions

DATA = Path(__file__).resolve().parents[1] / "data"
HERE = (0, 65, 0)                                                       # feet of a newcomer on the arrival island
CORNER = (-24, 38, -24)                                                 # where the drawing of it begins
FALLEN = 20                                                             # below this height somebody has fallen off
AROUND = 20                                                             # so many blocks around the arrival point nobody can break in a natural world
EMPTY = '{"layers":[{"block":"minecraft:air","height":1}],"biome":"minecraft:plains"}'       # the same nothing that deploy writes for a spawn of mckit.py
GAMES = {"bskyblock": ("bskyblock_", "bskyblock_world", "island"), "aoneblock": ("aoneblock_", "oneblock_world", "ob")}      # plugin: (start of the ids of its tasks, its world, the command of players)


@functools.lru_cache(maxsize=1)
def tasks() -> dict:
    return json.loads((DATA / "island-tasks.json").read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=1)
def words() -> dict:
    return json.loads((DATA / "server-words-vi.json").read_text(encoding="utf-8"))


def game_of(plugins) -> str:
    return next((g for g in GAMES if g in plugins), "")


def island_command(plugins) -> str:
    return GAMES[game_of(plugins)][2] if game_of(plugins) else ""


# ---------------------------------------------------------------- the arrival island
def pack(minecraft: str) -> dict[str, bytes]:
    """The data pack `spawn` for the empty world: the island, and the way back for those who fall."""
    low, high = mc_versions.release(minecraft)["data"], mc_versions.release(mc_versions.releases()[-1])["data"]
    x, y, z = HERE
    main = "execute in minecraft:overworld "
    lines = {
        "build": ["# The small island where newcomers arrive", f"{main}run place template spawn:island {' '.join(map(str, CORNER))}", f"{main}run setworldspawn {x} {y} {z} 0 0", "gamerule respawn_radius 0"],
        "catch": ["# Whoever falls off stands on the island again", f"{main}as @a[x=-30000000,y=-2000,z=-30000000,dx=60000000,dy={2000 + FALLEN},dz=60000000,gamemode=!spectator,gamemode=!creative] run function spawn:back"],
        "back": ["effect give @s slow_falling 1 0 true", f"{main}run tp @s {x}.5 {y} {z}.5 0 0"],
    }
    files = {"pack.mcmeta": json.dumps({"pack": {"description": "Arrival island", "min_format": low, "max_format": max(low, high)}}, indent=1) + "\n",
             "data/minecraft/tags/function/tick.json": json.dumps({"values": ["spawn:catch"]}) + "\n", **{f"data/spawn/function/{name}.mcfunction": "\n".join(text) + "\n" for name, text in lines.items()}}
    return {**{name: text.encode() for name, text in files.items()}, "data/spawn/structure/island.nbt": drawing()}


def drawing() -> bytes:
    """The island as a structure file of the game."""
    return base64.b64decode(json.loads((DATA / "arrival-island.json").read_text(encoding="utf-8"))["structure"])


def protect(world: str, at: tuple[int, int, int], whole: bool, fights: bool = False, falls: bool = True, language: str = "en") -> list[str]:
    """Commands for WorldGuard. Buttons, doors and figures work for everybody; only building stops, and fighting where it is not the game."""
    x, _, z = at
    flags = [("use", "allow"), ("interact", "allow"), ("creeper-explosion", "deny"), ("tnt", "deny"), ("enderman-grief", "deny"), *([] if fights else [("pvp", "deny")]), *([] if falls else [("fall-damage", "deny")])]
    if language == "vi":                                                # otherwise WorldGuard says it in English
        flags.append(("deny-message", "&eChỗ này không xây hay phá được." if whole else "&eQuanh spawn không xây hay phá được, ra xa hơn một chút nhé."))
    if whole:
        return [f"rg flag -w {world} __global__ {flag} {value}" for flag, value in [("passthrough", "deny"), ("mob-spawning", "deny"), *flags]]
    return [f"//world {world}", f"//pos1 {x - AROUND},-64,{z - AROUND}", f"//pos2 {x + AROUND},319,{z + AROUND}", f"rg define -w {world} spawn", *(f"rg flag -w {world} spawn {flag} {value}" for flag, value in flags)]


def is_protected(folder: Path, world: str) -> bool:
    """What WorldGuard wrote down for this world after the server stopped."""
    try:
        text = (folder / "plugins" / "WorldGuard" / "worlds" / world / "regions.yml").read_text(encoding="utf-8")
    except OSError:
        return False
    return "passthrough: deny" in text or bool(re.search(r"^ +spawn:\s*$", text, re.M))


# ---------------------------------------------------------------- the tasks of an island
def _item(name: str, amount: int = 1) -> str:
    return f"is:\n  ==: org.bukkit.inventory.ItemStack\n  v: 4671\n  type: {name}\n" + (f"  amount: {amount}\n" if amount > 1 else "")


def _items(things: dict) -> list[str]:
    return [_item(name, amount) for name, amount in things.items()]


def _needs(task: dict) -> tuple[str, dict]:
    """(kind of task, what it asks for) in the words of the addon."""
    if "have" in task:
        return "INVENTORY", {"class": "InventoryRequirements", "parameters": {"requiredItems": _items(task["have"]), "takeItems": task.get("take", False), "requiredPermissions": []}}
    if "near" in task or "animals" in task:
        return "ISLAND", {"class": "IslandRequirements", "parameters": {"requiredBlocks": task.get("near", {}), "removeBlocks": False, "requiredEntities": task.get("animals", {}), "removeEntities": False,
                                                                       "searchRadius": task["radius"], "requiredPermissions": []}}
    return "OTHER", {"class": "OtherRequirements", "parameters": {"requiredExperience": 0, "takeExperience": False, "requiredMoney": task.get("cash", 0), "takeMoney": False, "requiredIslandLevel": task.get("level", 0), "requiredPermissions": []}}


def task_files(plugins, language: str) -> dict[str, str]:
    """The tasks as the addon Challenges keeps them. It has no command to load any, only a window for an operator inside the game; so a new
    server would answer that there are none."""
    game, vi = game_of(plugins), language == "vi"
    if "challenges" not in plugins or not game:
        return {}
    prefix, world, command = GAMES[game]
    base, out = "plugins/BentoBox/database/", {}

    def dump(value: dict) -> str:
        return json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    for number, step in enumerate(tasks()["steps"], 1):
        mine = [t for t in step["tasks"] if t.get("only", game) == game and ("level" not in t or "level" in plugins)]
        for order, task in enumerate(mine, 1):
            kind, needs = _needs(task)
            out[f"{base}Challenge/{prefix}{task['id']}.json"] = dump({
                "uniqueId": prefix + task["id"], "friendlyName": f"&a&l{task['name'][vi]}", "deployed": True, "description": [f"&7{line}".replace("{island}", command) for line in task["text"][vi]], "icon": _item(task["icon"]), "order": order,
                "challengeType": kind, "environment": [task["world"]] if "world" in task else [], "removeWhenCompleted": False, "level": prefix + step["id"], "requirements": needs,
                "rewardText": "", "rewardItems": _items(task["give"]), "rewardExperience": 10 * number, "rewardMoney": task.get("money", 0), "rewardCommands": [],
                "repeatable": False, "repeatRewardText": "", "maxTimes": 1, "repeatExperienceReward": 0, "repeatItemReward": [], "repeatMoneyReward": 0, "repeatRewardCommands": []})
        out[f"{base}ChallengeLevel/{prefix}{step['id']}.json"] = dump({
            "uniqueId": prefix + step["id"], "friendlyName": f"&6&l{step['name'][vi]}", "icon": _item(step["icon"]), "lockedIcon": None, "world": world, "order": number, "waiverAmount": step["waiver"], "unlockMessage": "",
            "rewardText": "", "rewardItems": _items(step["give"]), "rewardExperience": 100 * number, "rewardMoney": step["money"], "rewardCommands": [], "challenges": [prefix + t["id"] for t in mine]})
    return out


def addons(folder: Path) -> list[str]:
    """Which of the addons that matter here lie on a server, also on one that this tool did not make."""
    there = [f.name.lower() for f in (folder / "plugins" / "BentoBox" / "addons").glob("*.jar")]
    return [name for name in (*GAMES, "level", "challenges") if any(re.match(rf"{name}[-_ .\d]", x) for x in there)]


def without_tasks(folder: Path) -> bool:
    """The addon for tasks is there, and its list for this kind of island is empty."""
    found = addons(folder)
    return "challenges" in found and bool(game_of(found)) and not any((folder / "plugins" / "BentoBox" / "database" / "Challenge").glob(GAMES[game_of(found)][0] + "*.json"))


def island_words(plugins, language: str, together: bool) -> dict[str, str]:
    """Lines for BentoBox and its games, only those that differ: the plugin fills in the rest of a language file by itself."""
    import server_setup as setup
    tongue, out = "vi" if language == "vi" else "en-US", {}
    if "aoneblock" in plugins:                                          # the name of the phase is empty until the first block is broken, so it stands at the end and has no word before it
        block, done = ("Khối", "Tiến độ") if language == "vi" else ("Block", "Progress")
        out[f"plugins/BentoBox/locales/AOneBlock/{tongue}.yml"] = {"aoneblock": {"actionbar": {"status": f"<green>{block}: </green><aqua>[done] </aqua><light_purple>/ </light_purple><aqua>[total] </aqua><light_purple>| </light_purple><green>{done}: </green><aqua>[percent-done]</aqua> <yellow>[phase-name]</yellow>"}}}
    if together:
        command = island_command(plugins)
        out[f"plugins/BentoBox/locales/BentoBox/{tongue}.yml"] = {"commands": {"island": {"create": {"too-many-islands": f"<yellow>Cả nhóm chung một đảo, và đảo đó có rồi. Nhờ bạn đã tạo đảo gõ </yellow><white>/{command} team invite TÊN</white>" if language == "vi" else
                                                                                                         f"<yellow>We all share one island, and it is there already. Ask who made it to type </yellow><white>/{command} team invite NAME</white>"}}}}
    return {name: "\n".join(setup.to_yaml(value)) + "\n" for name, value in out.items()}


def phase_files() -> list[tuple[str, str, dict]]:
    """The phases of OneBlock with Vietnamese names, for settings(). The addon takes its own files only into an empty folder, so all of them are written."""
    out = []
    for file, (name, guardian) in words()["phases"].items():
        values = {}
        if name:
            section = file.split("_")[0]
            values = {f"{section}/name": (name, "")} | ({f"{section}/finale/name": (guardian, "")} if guardian else {}) | ({"0/holograms/0": ("&aChúc bạn may mắn!", "")} if file == "0_plains" else {})
        for part in (file, *([f"{file}_chests"] if name else [])):
            out.append((f"plugins/BentoBox/addons/AOneBlock/phases/{part}.yml", f"phases/{part}.yml", values if part == file else {}))
    return out


def essentials_words() -> str:
    """Lines for EssentialsX in its own form: letters beyond ASCII as codes, a colon after a backslash."""
    def coded(text: str) -> str:
        return "".join(c if ord(c) < 128 else f"\\u{ord(c):04X}" for c in text)
    return "".join(f"{name}={coded(text)}\n" for name, text in words()["essentials"].items())


# ---------------------------------------------------------------- drawing the island, for maintainers
def draw():
    """The island as a Map: a paved place, a cherry tree, a pond, an arch that looks into the sky."""
    import numpy as np

    import map_details as d
    from map_builder import Map, mix, rand, value_noise
    g = 26                                                              # height of the grass
    m = Map(48, 56, 48, seed=11)
    r = np.hypot(m.gx / 15.5, (m.gz - 3) / 14.5) * (1 + .16 * value_noise(m.gx / 7, m.gz / 7, seed=3) + .05 * value_noise(m.gx / 2.5, m.gz / 2.5, seed=4))
    hill = np.clip(np.hypot(m.gx + 6, m.gz - 10) / 6.5, 0, 1)
    rise = np.where(r < 1, np.rint(2.4 * (1 - hill) ** 1.2), 0)
    rock = mix(("stone", 5), ("andesite", 2), ("mossy_cobblestone", 1), ("tuff", 1), size=3)
    for b, a in zip(*np.nonzero(r < 1)):
        x, z, top = a + m.x0, b + m.z0, int(g + rise[b, a])
        low = 13 * (1 - r[b, a]) ** .6 * (1 + .5 * value_noise(a / 3.2, b / 3.2, seed=8) + .25 * value_noise(a / 9, b / 9, seed=9)) + 2.4 * (r[b, a] < .98) + 1
        for y in range(int(g - low), top + 1):
            m.set(x, y, z, "grass_block" if y == top else "dirt" if y > top - 3 else rock)
    middle, stones = np.hypot(m.gx, m.gz), mix(("stone_bricks", 4), ("cracked_stone_bricks", 1), ("mossy_stone_bricks", 1), ("polished_andesite", 2), size=1.5)
    for b, a in zip(*np.nonzero(middle < 4.6)):
        m.set(a + m.x0, g, b + m.z0, "polished_andesite" if middle[b, a] < 1.2 else stones if middle[b, a] < 3.6 else "smooth_stone")
    m.path([(0, 4), (2, 8), (5, 11), (6, 14)], 2.6, mix(("dirt_path", 3), ("coarse_dirt", 1), ("gravel", 1), size=1.5), carve=0)
    d.grand_tree(m, -7, m.ground(-7, 11), 11, "cherry", .85, turn=.6, lanterns=5, seed=2)
    for x in (3, 9):                                                    # the arch
        for y in range(m.ground(x, 14), g + 6):
            m.set(x, y, 14, "stripped_dark_oak_log[axis=y]")
        for z in (13, 15):
            m.set(x, g + 1, z, "cobblestone_wall")
    for x in range(1, 12):
        if 2 <= x <= 10:
            m.set(x, g + 6, 14, "dark_oak_log[axis=x]")
        m.set(x, g + 7, 14, "dark_oak_slab[type=bottom]")
    for x, look in ((0, "west"), (12, "east")):
        m.set(x, g + 7, 14, f"dark_oak_stairs[facing={look},half=top]")
    for x in range(4, 9):
        m.set(x, g + 4, 14, "dark_oak_fence")
    for x in (4, 8):
        m.set(x, g + 3, 14, "lantern[hanging=true]")
    d.pond(m, 8, 1, 3.4, 3.0, depth=2, seed=5)
    for x, z, look in ((-4, -4, "east"), (4, -5, "west"), (-5, 5, "east"), (9, 9, "west")):
        d.lamp_post(m, x, z, look, post="dark_oak_fence")
    d.bench(m, -6, 1, "east", "dark_oak", 3, back=True)
    d.bench(m, 1, -6, "south", "dark_oak", 3, back=True)
    d.crates(m, -7, -4, "east")
    d.flower_bed(m, -9, 4, 2.4, 1.8, flowers=("pink_tulip", "allium", "oxeye_daisy"), seed=3)
    m.scatter([("short_grass", 5), ("fern", 1), ("pink_petals[flower_amount=3]", 3), ("oxeye_daisy", 1), ("azure_bluet", 1), ("bush", 1)], .34,
              where=(r < .93) & (middle > 5) & (np.abs(m.gx - 2 - np.clip((m.gz - 4) * .42, -2, 5)) > 2.6), cluster=4, seed=6)
    for x, z in ((-12, -3), (12, 7), (-3, -9), (11, -5), (-13, 8)):
        d.shrub(m, x, z, "flowering_azalea_leaves" if x < 0 else "azalea_leaves", 1.5, seed=x)
    for x in range(-18, 19):                                            # vines over the edge
        for z in range(-16, 22):
            if m.name(x, g, z) == "grass_block" and rand(x, z, seed=5) < .35:
                for dx, dz, look in ((1, 0, "west"), (-1, 0, "east"), (0, 1, "north"), (0, -1, "south")):
                    for down in range(1 + int(rand(x, z, seed=6) * 4) if m.get(x + dx, g, z + dz) == "air" else 0):
                        if not m.is_solid(x, g - down, z):
                            break
                        m.set(x + dx, g - down, z + dz, f"vine[{look}=true]")
    d.islet(m, -17, g - 5, -9, 3.0, seed=2)
    d.islet(m, 18, g + 2, -8, 2.4, seed=3)
    d.islet(m, 19, g - 7, 14, 3.4, seed=4)
    d.any_tree(m, 19, g - 6, 14, "cherry", .45, seed=4)
    return m.finish()


def template(m) -> bytes:
    """A Map as a structure file of the game, without its air."""
    import gzip

    import numpy as np

    import map_builder as mb
    used = [int(v) for v in np.unique(m.a) if v and m.palette[v] != "air"]
    number = {v: i for i, v in enumerate(used)}
    blocks = [{"pos": [mb.Int(int(x)), mb.Int(int(y)), mb.Int(int(z))], "state": mb.Int(number[int(m.a[y, z, x])])} for y, z, x in zip(*np.nonzero(np.isin(m.a, used)))]
    height, depth, width = m.a.shape
    return gzip.compress(mb.nbt({"size": [mb.Int(width), mb.Int(height), mb.Int(depth)], "palette": [mb._state_nbt(m.palette[v]) for v in used], "blocks": blocks, "entities": [], "DataVersion": mb.Int(mb.DATA_VERSION)}), 9, mtime=0)


def main(argv: list[str] | None = None) -> int:
    import argparse
    top = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    top.add_argument("do", choices=("draw",))
    top.add_argument("--picture", type=Path)
    a = top.parse_args(argv)
    island = draw()
    body, out = template(island), DATA / "arrival-island.json"
    out.write_text(json.dumps({"note": "The small island where newcomers of an island server arrive, a structure file of the game in base64. Drawn by: python scripts/server_arrival.py draw", "structure": base64.b64encode(body).decode()}, indent=1) + "\n", encoding="utf-8")
    if a.picture:
        import map_render
        map_render.Renderer(island, {"grass": "#A7CE72"}).sheet(a.picture, ["stand:0.5:27:0.5:0:0", "200:28", "stand:0.5:27:-7:12:5", "140:24"], (640, 420))
    print(f"{out}: {len(body)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
