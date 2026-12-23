"""A real survival land behind the spawn of a survival server, in plain data packs (Paper and the Mojang server).

The land is the natural overworld with its Nether and End, because portals, beds, phantoms and traders of the game belong to it.
The spawn map is a dimension of its own, NAMESPACE:spawn: empty around the map, no monsters, the hour of the theme. Since 1.21.9 the
world spawn may lie in any dimension, so first joins and deaths without a bed lead to the map by the rules of the game itself.

The project tools call: wanted, named, words, land_gates, gate_lines, land_files, write_world, install_world, settings, at_the_map, smoke.
On in mckit.json with "land": true or {"radius": 2000, "wait": 5, "fight": 10, "places": 16}. Guide: references/survival-land.md
"""
from __future__ import annotations

import gzip
import json
import re
import shutil
import struct
import zlib
from pathlib import Path

import mckit_version
import world_folders
from mckit_project import Project, Stop, digest, slug

LAND = "minecraft:overworld"
WORLDS = (LAND, "minecraft:the_nether", "minecraft:the_end")
SETTINGS = {"radius": (2000, 200, 1_000_000), "wait": (5, 1, 60), "fight": (10, 0, 120), "places": (16, 2, 60)}      # normal, smallest, largest
SURVIVAL = ("survival", "sinh_ton", "smp")
LOOPS = 4                                                               # looks per second
# Moods of the sky over a day of 24000 ticks. The spawn stands still at one hour, so the values of that hour go into its dimension type.
DAY = {"gameplay/sky_light_level": ((133, 1.0), (11867, 1.0), (13670, .26666668), (22330, .26666668)),
       "visual/sky_light_factor": ((730, 1.0), (11270, 1.0), (13140, .24), (22860, .24)),
       "visual/star_brightness": ((92, .037), (627, 0.0), (11373, 0.0), (11959, .044), (12399, .143), (12729, .258), (13228, .5), (22772, .5), (23032, .364), (23356, .225), (23758, .101)),
       "visual/sky_light_color": ((730, "#ffffff"), (11270, "#ffffff"), (13140, "#7a7aff"), (22860, "#7a7aff")),
       "visual/fog_color": ((133, "#c0d8ff"), (11867, "#c0d8ff"), (13670, "#0b0d16"), (22330, "#0b0d16")),
       "visual/sky_color": ((133, "#78a7ff"), (11867, "#78a7ff"), (13670, "#000000"), (22330, "#000000")),
       "visual/cloud_color": ((133, "#ccffffff"), (11867, "#ccffffff"), (13670, "#cc191926"), (22330, "#cc191926")),
       "visual/sunrise_sunset_color": ((71, "#5fefa333"), (730, "#00ffe533"), (11270, "#00ffe533"), (11690, "#29f5ba33"), (12243, "#b1e78733"), (12841, "#fed75c33"), (13252, "#c1cc4733"), (13775, "#36be3733"), (14192, "#00b33333"),
                                      (21807, "#00b23333"), (22225, "#36be3733"), (22748, "#c1cc4733"), (23159, "#fed75c33"), (23757, "#b1e78733"))}
CLIMATE = {"plains": (.8, .4), "forest": (.7, .8), "cherry_grove": (.5, .8), "meadow": (.5, .8), "snowy_plains": (0.0, .5), "desert": (2.0, 0.0), "savanna": (2.0, 0.0), "jungle": (.95, .9), "swamp": (.8, .9), "taiga": (.25, .8)}      # decides the green of the grass

FREE = ["#minecraft:air", "#minecraft:flowers", "#minecraft:saplings", "#minecraft:crops", "#minecraft:wool_carpets", "#minecraft:pressure_plates", "#minecraft:buttons", "#minecraft:all_signs", "#minecraft:banners", "#minecraft:rails",
        *(f"minecraft:{n}" for n in "light short_grass tall_grass short_dry_grass tall_dry_grass fern large_fern dead_bush bush firefly_bush leaf_litter snow vine glow_lichen torch wall_torch soul_torch soul_wall_torch redstone_torch redstone_wall_torch redstone_wire moss_carpet sugar_cane brown_mushroom red_mushroom lever".split())]
HURTS = ["#minecraft:fire", "#minecraft:campfires", *(f"minecraft:{n}" for n in "lava magma_block cactus powder_snow sweet_berry_bush pointed_dripstone wither_rose nether_portal end_portal".split())]
BLOCKS = {"free": FREE, "hurts": HURTS,
          "low": ["#minecraft:slabs", "#minecraft:stairs", "#minecraft:beds", *(f"minecraft:{n}" for n in "water farmland dirt_path soul_sand mud honey_block chest trapped_chest ender_chest enchanting_table stonecutter daylight_detector lily_pad".split())],
          "no_floor": [*FREE, *HURTS, "minecraft:water"],
          "ground": ["#minecraft:dirt", "#minecraft:sand", "#minecraft:terracotta", "#minecraft:base_stone_overworld", *(f"minecraft:{n}" for n in "grass_block podzol mycelium gravel snow_block sandstone red_sandstone calcite".split())]}


# ---------------------------------------------------------------- what the project wants
def wanted(project: Project) -> bool:
    return bool(options(project)) and "map" in project.parts


def options(project: Project) -> dict | None:
    own = project.config.get("land")
    if own in (None, False):
        return None
    if own is True:
        own = {}
    if not isinstance(own, dict) or set(own) - set(SETTINGS):
        raise Stop('"land" in mckit.json is not understood.', f'Write "land": true, or an object with some of: {", ".join(SETTINGS)}.')
    out = {}
    for name, (normal, low, high) in SETTINGS.items():
        value = own.get(name, normal)
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise Stop(f'"land": {name} is {value!r}.', f"Use a whole number from {low} to {high}; {normal} is the normal value.")
        out[name] = value
    return out


def named(*wishes: str) -> bool:
    """Does the wish of the user name a survival server?"""
    import mckit_themes
    return any("survival" in mckit_themes.resolve(w)[1].get("kinds", []) for w in wishes if w)


def dimension(project: Project) -> str:
    return f"{project.ns}:spawn"


def settings(server_file: bool = True) -> dict[str, str]:
    """The lines of server.properties that make the main world a natural one."""
    return {"level-type": "minecraft\\:normal" if server_file else "minecraft:normal", "generator-settings": "{}", "generate-structures": "true", "gamemode": "adventure", "difficulty": "normal"}


def properties_text(project: Project) -> list[str]:
    """Part 2 of server.properties.txt."""
    return ["# Part 2: only when the land becomes a new world", f"level-name={project.ns}_spawn", *(f"{k}={v}" for k, v in settings().items() if k != "gamemode"), "spawn-protection=0",
            "# adventure: for the spawn map. The data pack switches to survival in the land by itself", "gamemode=adventure"]


def ways(project: Project, T, begin: list[str], pack: list[str], join: str) -> list[str]:
    """The installation, step by step, for INSTALL. T(English, Vietnamese) chooses the language."""
    ns, number = project.ns, lambda items: [f"{i}. {s}" for i, s in enumerate(items, 1)]
    if project.platform == "vanilla" or world_folders.by_dimension(mckit_version.of(project)):      # everything in one world folder
        copy = T(f"Copy the folder `map/{ns}_spawn` into the server folder, next to `server.properties`.", f"Chép thư mục `map/{ns}_spawn` vào thư mục máy chủ, cạnh tệp `server.properties`.")
        own = T(f"Copy the folder `map/{ns}_spawn/dimensions` into your main world (usually `world`).", f"Chép thư mục `map/{ns}_spawn/dimensions` vào thế giới chính (thường là `world`).")
    else:
        copy = T(f"Copy both folders of `map/` into the server folder, next to `server.properties`: `{ns}_spawn` is the survival land, `{ns}_spawn_{ns}_spawn` is the spawn map. Keep these names.", f"Chép cả hai thư mục trong `map/` vào thư mục máy chủ, cạnh tệp `server.properties`: `{ns}_spawn` là vùng sinh tồn, `{ns}_spawn_{ns}_spawn` là bản đồ spawn. Giữ nguyên tên.")
        own = T(f"Copy the folder `map/{ns}_spawn_{ns}_spawn` into the server folder and rename it to the name of your main world, then `_{ns}_spawn`: for the world `world` it is `world_{ns}_spawn`.", f"Chép thư mục `map/{ns}_spawn_{ns}_spawn` vào thư mục máy chủ rồi đổi tên thành tên thế giới chính, nối thêm `_{ns}_spawn`: với thế giới `world` thì là `world_{ns}_spawn`.")
    start = T("Start the server. The arrival point and the figures set themselves up.", "Bật máy chủ. Điểm xuất hiện và các nhân vật tự được đặt.")
    return ["## " + T("Install with a new survival land (easiest)", "Cài với vùng sinh tồn mới (dễ nhất)"), "", T("Your old world stays in its folder and is only no longer loaded.", "Thế giới cũ vẫn nằm nguyên trong thư mục của nó, chỉ là không được nạp nữa."), "",
            *number([*begin, copy, T("In `server.properties` change the lines of part 2 of `server.properties.txt`.", "Trong `server.properties`, sửa các dòng theo phần 2 của `server.properties.txt`."), *pack, start, join]), "",
            "## " + T("Or: the world you have becomes the land", "Hoặc: thế giới đang có trở thành vùng sinh tồn"), "",
            *number([*begin, T(f"Copy `{ns}-data.zip` into the folder `datapacks` of your main world (usually `world/datapacks`).", f"Chép `{ns}-data.zip` vào thư mục `datapacks` của thế giới chính (thường là `world/datapacks`)."), own,
                     T("In `server.properties` write `gamemode=adventure`. New players and players without a bed arrive at the spawn map from now on; those who have played before stay where they are.", "Trong `server.properties`, sửa thành `gamemode=adventure`. Từ giờ người chơi mới và người chết mà chưa có giường sẽ xuất hiện ở bản đồ spawn; ai đã chơi trước đó vẫn ở nguyên chỗ cũ."), *pack, start, join])]


def good_to_know(project: Project, T) -> list[str]:
    o, ns = options(project), project.ns
    return [T(f"The spawn and the survival land are two places. At the spawn nobody can break the map and no monsters appear. The gate leads into the land, where everybody digs, builds and fights as usual, with Nether and End. Back: /trigger {ns}.spawn, after {o['wait']} seconds of standing still, not during a fight.",
              f"Spawn và vùng sinh tồn là hai nơi riêng. Ở spawn không ai phá được bản đồ và không có quái. Cổng dẫn vào vùng sinh tồn, nơi mọi người đào, xây, đánh quái như thường, có cả Nether và End. Muốn về: gõ /trigger {ns}.spawn rồi đứng yên {o['wait']} giây, không dùng được khi đang đánh nhau."),
            T("You build at the spawn with  /gamemode creative . In the land nothing is protected: for claims add a plugin such as GriefPrevention.", "Bạn xây ở spawn bằng  /gamemode creative . Trong vùng sinh tồn không có bảo vệ đất: muốn có thì cài thêm plugin như GriefPrevention.")]


def command_rows(project: Project) -> list[tuple[str, str]]:
    ns = project.ns
    return [(f"/trigger {ns}.spawn", "every player: from the survival land back to the spawn"), (f"/execute as PLAYER run function {ns}:land/enter", "like the gate to the survival land; only at the spawn"),
            (f"/scoreboard players reset PLAYER {ns}.land_world", "forgets where this player left: the gate gives a new random place")]


def words(project: Project) -> dict[str, dict[str, str]]:
    """Language keys with their texts, for the pack."""
    o, ns = options(project), project.ns
    return {f"{ns}.land.{k}": {"en": en, "vi": vi} for k, (en, vi) in {
        "first": ("This is the survival land: dig, build and fight as you like. The place was chosen at random for you.", "Đây là vùng sinh tồn: bạn cứ thoải mái đào, xây và chiến đấu. Chỗ này được chọn ngẫu nhiên cho riêng bạn."),
        "again": ("Welcome back to where you left.", "Chào mừng trở lại nơi bạn đã rời đi."),
        "button": ("[ Back to the spawn ]", "[ Về spawn ]"),
        "how": (f"Or type /trigger {ns}.spawn. Stand still for {o['wait']} seconds; " + (f"after a fight you wait {o['fight']} seconds first. " if o["fight"] else "a hit stops it. ") + "The gate brings you back to the same place.",
                f"Hoặc gõ /trigger {ns}.spawn rồi đứng yên {o['wait']} giây; " + (f"vừa đánh nhau thì phải chờ {o['fight']} giây trước đã. " if o["fight"] else "bị đánh trúng là phải làm lại. ") + "Lần sau, cổng sẽ đưa bạn về đúng chỗ này."),
        "bed": ("Sleep in a bed soon: without one you come back at the spawn after a death.", "Hãy sớm ngủ trên giường: chưa có giường thì khi chết bạn sẽ hồi sinh ở spawn."),
        "search": ("Looking for a safe place for you ...", "Đang tìm chỗ an toàn cho bạn ..."),
        "none": ("No safe place was found just now. Try the gate again in a minute.", "Lúc này chưa tìm được chỗ an toàn. Một phút nữa bạn thử lại nhé."),
        "blocked": ("The place where you left is no longer safe, so you start at a new one.", "Chỗ bạn rời đi không còn an toàn, nên bạn sẽ bắt đầu ở một nơi mới."),
        "wait": (f"Back to the spawn in {o['wait']} seconds. Stand still.", f"Về spawn sau {o['wait']} giây. Hãy đứng yên."),
        "moved": ("You moved, so you stay here.", "Bạn đã di chuyển nên vẫn ở lại đây."),
        "fight": (f"Not during a fight: wait until nothing has hit you, and you have hit nothing, for {o['fight']} seconds.", f"Đang đánh nhau thì chưa về được: hãy chờ {o['fight']} giây không đánh và không bị đánh."),
        "hit": ("The fight goes on, so you stay here.", "Vẫn đang đánh nhau nên bạn chưa về được."),
        "ground": ("Stand on firm ground first.", "Bạn hãy đứng trên mặt đất đã."),
        "no_bed": ("Beds here are only for the eye. Sleep in the survival land.", "Giường ở đây chỉ để ngắm. Hãy ngủ trong vùng sinh tồn."),
        "no_map": ("The spawn map is missing on this server: copy its folder into the world as INSTALL says, then restart.", "Máy chủ chưa có bản đồ spawn: chép thư mục bản đồ vào thế giới theo hướng dẫn cài đặt rồi khởi động lại."),
    }.items()}


# ---------------------------------------------------------------- the gates of the map
def land_gates(project: Project, gates: list[dict]) -> list[dict]:
    """Gives the gate "Survival" of the map its target, unless the user chose another one."""
    if not wanted(project) or any(g["kind"] == "land" for g in gates):
        return gates
    free = [g for g in gates if g["kind"] == "open"]
    chosen = next((g for g in free if any(w in slug(g["label"]) for w in SURVIVAL)), None)
    return [{**g, **target()} if g is chosen else g for g in gates]


def target() -> dict:
    return {"kind": "land", "target": "the survival land"}


def is_land(text: str) -> bool:
    """ "gates": {"Any label": "land"} """
    return slug(text) in ("land", "the_survival_land", *SURVIVAL)


def gate_lines(project: Project) -> list[str]:
    return [f"function {project.ns}:land/enter"]


# ---------------------------------------------------------------- the dimension of the map
def at_hour(line, hour: int):
    """The value between two marks of the day; it goes on over midnight."""
    after = next((i for i, (t, _) in enumerate(line) if t > hour), 0)
    (t0, a), (t1, b) = line[after - 1], line[after]
    part = (hour - t0) % 24000 / ((t1 - t0) % 24000 or 24000)
    if isinstance(a, str):
        pairs = [(int(a[i:i + 2], 16), int(b[i:i + 2], 16)) for i in range(1, len(a), 2)]
        return "#" + "".join(f"{round(x + (y - x) * part):02x}" for x, y in pairs)
    return round(a + (b - a) * part, 4)


def sun_turn(hour: int) -> float:
    """Degrees the sun has gone since noon. The game bends this line a little: a cubic curve through .362 .241 .638 .759."""
    want, low, high = (hour - 6000) % 24000 / 24000, 0.0, 1.0
    curve = lambda t, a, b: 3 * (1 - t) ** 2 * t * a + 3 * (1 - t) * t * t * b + t ** 3
    for _ in range(40):
        half = (low + high) / 2
        low, high = (half, high) if curve(half, .362, .638) < want else (low, half)
    return round(360 * curve(low, .241, .759), 3)


def dimension_files(project: Project, hour: int | None, biome: str = "plains") -> dict[str, bytes]:
    ns, name, v = project.ns, dimension(project), "minecraft:visual/"
    look = {v + "fog_color": "#c0d8ff", v + "sky_color": "#78a7ff", v + "cloud_color": "#ccffffff", v + "cloud_height": 192.33}
    if hour is not None:
        turn = sun_turn(hour)
        look |= {f"minecraft:{k}": at_hour(line, hour) for k, line in DAY.items()} | {v + "sun_angle": turn, v + "star_angle": turn, v + "moon_angle": round((turn + 180) % 360, 3)}
    never = {"can_set_spawn": "never", "can_sleep": "never", "error_message": {"translate": f"{ns}.land.no_bed", "fallback": project.text(words(project)[f"{ns}.land.no_bed"])}}
    look |= {"minecraft:gameplay/bed_rule": never, "minecraft:gameplay/respawn_anchor_works": True, "minecraft:gameplay/nether_portal_spawns_piglin": False}
    kind = {"ambient_light": 0.0, "coordinate_scale": 1.0, "has_ceiling": False, "has_skylight": True, "has_fixed_time": hour is not None, "height": 384, "logical_height": 384, "min_y": -64, "infiniburn": "#minecraft:infiniburn_overworld",
            "monster_spawn_block_light_limit": 0, "monster_spawn_light_level": 0, "attributes": look, **({} if hour is not None else {"timelines": "#minecraft:in_overworld"})}
    warm, wet = CLIMATE.get(biome, CLIMATE["plains"])
    # No creature is in this list, so none appears by itself. A game rule would do the same on Paper, but switch off the whole land on the Mojang server.
    air = {"has_precipitation": False, "temperature": warm, "downfall": wet, "effects": {"water_color": "#3f76e4"}, "attributes": {}, "carvers": [], "spawners": {}, "spawn_costs": {}, "features": []}
    world = {"type": name, "generator": {"type": "minecraft:flat", "settings": {"biome": name, "layers": [{"block": "minecraft:air", "height": 1}], "structure_overrides": []}}}
    return {f"data/{ns}/{folder}/spawn.json": as_json(value) for folder, value in (("dimension", world), ("dimension_type", kind), ("worldgen/biome", air))}


def as_json(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=1) + "\n").encode()


# ---------------------------------------------------------------- the data pack
def land_files(project: Project, results: dict, data: dict[str, bytes], gates: list[dict] = ()) -> dict[str, bytes]:
    """The whole data pack of the project, with everything that belongs to the map moved into its dimension, and the land added."""
    if not wanted(project):
        return data
    info, ns = results["map"], project.ns
    leave = {f"data/{ns}/function/gate/{g['id']}.mcfunction" for g in gates if g["kind"] == "far"}      # coordinates outside the map mean the land
    out = {k: move(project, info, k, v) if k.endswith(".mcfunction") and k not in leave else v for k, v in data.items()}
    out |= dimension_files(project, info.get("time"), map_biome(project))
    out |= {f"data/{ns}/tags/block/land_{k}.json": as_json({"values": v}) for k, v in BLOCKS.items()}
    out |= {f"data/{ns}/function/land/{k}.mcfunction": ("\n".join(["# land", *v]) + "\n").encode() for k, v in functions(project, info).items()}
    for tag, name in (("load", "load"), ("tick", "tick")):
        path = f"data/minecraft/tags/function/{tag}.json"
        values = json.loads(out[path])["values"] if path in out else []
        out[path] = as_json({"values": [*values, f"{ns}:land/{name}"]})
    return out


def move(project: Project, info: dict, path: str, body: bytes) -> bytes:
    """One function of the map, for its dimension. A function whose first line is  # land  means the land and stays as it is."""
    ns, there, text = project.ns, dimension(project), body.decode("utf-8")
    if text.startswith("# land"):
        return body
    text, name = text.replace(LAND, there), path.removeprefix(f"data/{ns}/function/")
    lines = text.splitlines()
    if name in ("map/setup.mcfunction", "map/setup_figures.mcfunction"):      # these two run from the clock. The day belongs to the land, so nothing stops it
        lines = [x if x.startswith("#") or not x else f"execute in {there} run {x}" for x in lines if not re.match(r"gamerule advance_time|time set", x)]
    elif name == "map/arrive_watch.mcfunction":                         # only at the map: a bed in the land may stand at the same numbers. Paper puts players at the very bottom here
        x, _, z = info["spawn"]
        lines = [f"execute in {there} positioned {x}.5 {info['spawn'][1]} {z}.5 as @a[scores={{{ns}.arrived=1..5}},distance=1..] run function {ns}:land/home"]
    elif name == "gate/watch.mcfunction":
        lines = [re.sub(r"^execute as @a\[", f"execute in {there} as @a[", x) for x in lines]
    elif name.startswith("map/go/"):                                    # a button of the menu is no way out of a fight
        lines.insert(lines[0].endswith(":ui/close"), f"execute at @s unless dimension {there} if entity @s[gamemode=!creative,gamemode=!spectator] run return run function {ns}:land/back")
    return ("\n".join(lines) + "\n").encode()


def map_number(project: Project) -> int:
    """Another number for every version of the map: then its figures are placed again."""
    folder = project.root / "build" / "map"
    return int(digest(*(f.read_bytes() for f in (folder / "spawn.schem", folder / "datapack" / "data" / project.ns / "function" / "map" / "figures.mcfunction") if f.is_file()))[:7], 16) + 1


def functions(project: Project, info: dict) -> dict[str, list[str]]:
    import core_shader_kit as s
    ns, there, o, text = project.ns, dimension(project), options(project), words(project)
    T, store = f"{ns}.land", f"{ns}:land"
    F = lambda name: f"function {ns}:land/{name}"
    block = lambda name: f"#{ns}:land_{name}"
    score = lambda name: f"{ns}.land_{name}"
    say = lambda key, **look: {"translate": f"{ns}.land.{key}", "fallback": text[f"{ns}.land.{key}"]["en"], **look}
    tell = lambda key, colour="white": "tellraw @s " + s.snbt(say(key, color=colour))
    bar = lambda key: "title @s actionbar " + s.snbt(say(key, color="gray"))
    x, y, z = info["spawn"]
    arrival = f"{x}.5 {y} {z}.5 {float(info.get('yaw', 180)):g} 0"
    bottom, number = max(info.get("dy", -64), -64) - 12, map_number(project)
    ready = f"if score #map {T} matches {number}"
    glow = project.colour("glow")
    sound = "execute at @s run playsound minecraft:entity.enderman.teleport player @s ~ ~ ~ 0.5 1.2"
    soft = "effect give @s minecraft:slow_falling 2 0 true"              # whoever was falling must not pay for it here
    near = sorted(((i, h, k) for i in range(-2, 3) for k in range(-2, 3) for h in range(-2, 4) if (i, h, k) != (0, 0, 0)), key=lambda p: (p[0] ** 2 + p[1] ** 2 + p[2] ** 2, p))
    stand = f"if block ~ ~ ~ {block('free')} if block ~ ~1 ~ {block('free')} unless block ~ ~-1 ~ {block('no_floor')}"
    f = {
        "load": [*(f"scoreboard objectives add {T}{end} dummy" for end in ("", *(f"_{k}" for k in "x y z world from_x from_y from_z count going fight".split()))),
                 f"scoreboard objectives add {score('hit')} minecraft.custom:minecraft.damage_taken", f"scoreboard objectives add {score('dealt')} minecraft.custom:minecraft.damage_dealt", f"scoreboard objectives add {ns}.spawn trigger",
                 f"scoreboard players set #10 {T} 10", f"execute unless data storage {store} places run data modify storage {store} places set value []",
                 f"schedule {F('loop')} {20 // LOOPS}t replace", f"schedule {F('scout')} 40t replace", f"execute unless score #map {T} matches {number} run {F('begin')}"],
        "begin": ["# A new map: is it really there? Then it becomes the arrival point and gets its figures.", f"execute in {there} run forceload add {x} {z}", f"schedule {F('begin_look')} 10t replace"],
        "begin_look": [f"execute in {there} positioned {x} {y} {z} unless loaded ~ ~ ~ run return run schedule {F('begin_look')} 10t replace", f"execute in {there} run forceload remove {x} {z}",
                       f"execute in {there} positioned {x} {y} {z} if block ~ ~-1 ~ #minecraft:air run return run tellraw @a[gamemode=creative] {s.snbt(say('no_map', color='red'))}",
                       f"scoreboard players set #map {T} {number}", f"function {ns}:map/setup"],
        "tick": ["# Modes go by dimension. The team in creative or spectator stays as it is.", f"execute {ready} run {F('modes')}"],
        "modes": [f"execute as @a[tag=!{ns}.land_known] run {F('newcomer')}", f"execute in {there} as @a[gamemode=survival,distance=0..] run gamemode adventure @s", *(f"execute in {w} as @a[gamemode=adventure,distance=0..] run gamemode survival @s" for w in WORLDS),
                  f"execute in {there} as @a[x=-30000000,dx=60000000,z=-30000000,dz=60000000,y=-4000,dy={4000 + bottom},gamemode=!creative,gamemode=!spectator] run {F('home')}",
                  # A death and the exit of the End put players anywhere in the column of the arrival point: on a roof, or on Paper at the very bottom
                  f"execute in {there} as @a[tag=!{ns}.land_here,x={x},dx=0,z={z},dz=0,y=-4000,dy=8000,gamemode=!creative,gamemode=!spectator] run {F('home')}",
                  f"execute in {there} as @a[tag=!{ns}.land_here,distance=0..] run tag @s add {ns}.land_here", *(f"execute in {w} as @a[tag={ns}.land_here,distance=0..] run tag @s remove {ns}.land_here" for w in WORLDS)],
        "newcomer": ["# Paper sends new players into the main world whatever the world spawn says. Whoever was on this server before stays where he is.", f"tag @s add {ns}.land_known",
                     f"execute if predicate {{condition:\"minecraft:entity_properties\",entity:\"this\",predicate:{{type_specific:{{type:\"minecraft:player\",stats:[{{type:\"minecraft:custom\",stat:\"minecraft:leave_game\",value:{{max:0}}}}]}}}}}} run {F('home')}"],
        "home": ["# To the arrival point of the map.", soft, f"execute in {there} run tp @s {arrival}"],
        "loop": [f"schedule {F('loop')} {20 // LOOPS}t replace", f"execute as @a[scores={{{score('hit')}=1..}}] run {F('fought')}", f"execute as @a[scores={{{score('dealt')}=1..}}] run {F('fought')}",
                 f"scoreboard players enable @a {ns}.spawn", f"execute as @a[scores={{{ns}.spawn=1..}}] at @s run {F('back')}", f"execute as @a[scores={{{score('count')}=1..}}] at @s run {F('count')}",
                 f"execute as @a[scores={{{score('going')}=1..}}] at @s run {F('going')}", F("release")],

        # ---- the way in
        "enter": ["# Whoever steps into the gate: to the place where he left, or the first time to a place nobody had before.", f"scoreboard players set @s {score('going')} 1", f"execute at @s run {F('going')}"],
        "going": [f"execute unless dimension {there} run return run scoreboard players set @s {score('going')} 0", f"scoreboard players add @s {score('going')} 1",
                  f"execute if score @s {score('going')} matches {60 * LOOPS}.. run {tell('none')}", f"execute if score @s {score('going')} matches {60 * LOOPS}.. run return run scoreboard players set @s {score('going')} 0",
                  f"execute unless score @s {score('world')} matches 0..2 run {F('draw')}", f"execute unless score @s {score('world')} matches 0..2 run return run {bar('search')}", F("aim"), f"{F('look')} with storage {store} go"],
        "draw": ["# Takes one of the places that were found beforehand.", f"execute unless data storage {store} places[0] run return 0", *(f"execute store result score @s {score(a)} run data get storage {store} places[0].{a} {n}" for a, n in (("x", 10), ("y", 100), ("z", 10))),
                 f"scoreboard players add @s {score('x')} 5", f"scoreboard players add @s {score('z')} 5", f"scoreboard players set @s {score('world')} 0", f"tag @s add {ns}.land_new", f"data remove storage {store} places[0]", f"schedule {F('scout')} 10t replace"],
        "aim": [f"data modify storage {store} go set value {{world:\"{LAND}\"}}", *(f"execute if score @s {score('world')} matches {i} run data modify storage {store} go.world set value \"{w}\"" for i, w in enumerate(WORLDS) if i),
                *(f"execute store result storage {store} go.{a} double 0.1 run scoreboard players get @s {score(a)}" for a in "xz"),
                f"scoreboard players operation #y {T} = @s {score('y')}", f"scoreboard players add #y {T} 2", f"execute store result storage {store} go.y double 0.01 run scoreboard players get #y {T}",
                *(line for a in "xz" for line in (f"scoreboard players operation #y {T} = @s {score(a)}", f"scoreboard players operation #y {T} /= #10 {T}", f"execute store result storage {store} go.b{a} int 1 run scoreboard players get #y {T}"))],
        "look": ["# The ground is loaded first and looked at then (it exists already, so this is quick), so that nobody lands in a wall that was built meanwhile.", f"$execute in $(world) positioned $(x) $(y) $(z) if loaded ~ ~ ~ run return run {F('check')}",
                 f"$execute in $(world) store success score #new {T} run forceload add $(bx) $(bz)", f"execute if score #new {T} matches 1 run data modify storage {store} held append from storage {store} go", bar("search")],
        "check": [f"scoreboard players set #found {T} 0", f"execute {stand} run {F('here')}",
                  f"execute if score #found {T} matches 0 if block ~ ~ ~ {block('low')} if block ~ ~1 ~ {block('free')} unless block ~ ~-1 ~ {block('hurts')} run {F('here')}",
                  *(f"execute if score #found {T} matches 0 align xyz positioned ~{i + .5:g} ~{h or ''} ~{k + .5:g} {stand} run {F('here')}" for i, h, k in near),
                  f"execute if score #found {T} matches 0 if dimension {LAND} positioned over motion_blocking_no_leaves unless block ~ ~-1 ~ {block('hurts')} if block ~ ~ ~ {block('free')} if block ~ ~1 ~ {block('free')} run {F('here')}",
                  f"execute if score #found {T} matches 1 run return 1", f"execute unless entity @s[tag={ns}.land_new] run {tell('blocked', 'yellow')}", f"scoreboard players reset @s {score('world')}"],
        "here": [f"scoreboard players set #found {T} 1", f"scoreboard players set @s {score('going')} 0", "ride @s dismount", soft, "effect give @s minecraft:resistance 5 4 true", "tp @s ~ ~ ~", "gamemode survival @s[gamemode=adventure]", sound,
                 f"execute unless entity @s[tag={ns}.land_new] run return run {tell('again', glow)}", f"tag @s remove {ns}.land_new", tell("first", glow), tell("bed"),
                 "tellraw @s " + s.snbt([say("button", color=glow, bold=True, click_event={"action": "run_command", "command": f"trigger {ns}.spawn"}), " ", say("how", color="gray")])],
        "release": ["# Ground that was held for an arrival may sleep again, as soon as nobody is on the way.", f"execute unless data storage {store} held[0] run return 0", f"execute if entity @a[scores={{{score('going')}=1..}}] run return 0",
                    f"{F('release_one')} with storage {store} held[0]", f"data remove storage {store} held[0]", F("release")],
        "release_one": ["$execute in $(world) run forceload remove $(bx) $(bz)"],

        # ---- the way back
        "back": ["# /trigger: a short wait, not out of a fight, not from the air.", f"scoreboard players set @s {ns}.spawn 0", f"execute if dimension {there} run return run {F('home')}", f"execute if entity @s[gamemode=!survival,gamemode=!adventure] run return run {F('leave')}",
                 f"execute if score @s {score('count')} matches 1.. run return 0",
                 f"execute store result score #now {T} run time query gametime", f"scoreboard players operation #now {T} -= @s {score('fight')}",
                 f"execute if score @s {score('fight')} matches 1.. if score #now {T} matches 0..{o['fight'] * 20 - 1} run return run {tell('fight', 'yellow')}" if o["fight"] else "# a fight before does not count",
                 f"execute unless predicate {{condition:\"minecraft:entity_properties\",entity:\"this\",predicate:{{flags:{{is_on_ground:true}}}}}} run return run {tell('ground', 'yellow')}",
                 *(f"execute store result score @s {score('from_' + a)} run data get entity @s Pos[{i}] 10" for i, a in enumerate("xyz")), f"scoreboard players set @s {score('count')} {o['wait'] * LOOPS + 1}", tell("wait")],
        "count": [f"scoreboard players remove @s {score('count')} 1",
                  *(line for i, a in enumerate("xyz") for line in (f"execute store result score #now {T} run data get entity @s Pos[{i}] 10", f"scoreboard players operation #now {T} -= @s {score('from_' + a)}",
                                                                 f"execute unless score #now {T} matches -8..8 run return run {F('moved')}")),
                  *(f"execute if score @s {score('count')} matches {i * LOOPS} run title @s actionbar {{\"text\":\"{i}\",\"color\":\"{glow}\"}}" for i in range(1, o["wait"] + 1)),
                  f"execute if score @s {score('count')} matches ..0 run {F('leave')}"],
        "moved": [f"scoreboard players set @s {score('count')} 0", tell("moved", "yellow")],
        "fought": [f"scoreboard players set @s {score('hit')} 0", f"scoreboard players set @s {score('dealt')} 0", f"execute store result score @s {score('fight')} run time query gametime",
                   f"execute if score @s {score('count')} matches 1.. run {tell('hit', 'yellow')}", f"scoreboard players set @s {score('count')} 0"],
        "leave": ["# Remembers the place, then goes to the map.", f"scoreboard players set @s {score('count')} 0", *(f"execute if dimension {w} run {F('keep')}" for w in WORLDS), *(f"execute if dimension {w} run scoreboard players set @s {score('world')} {i}" for i, w in enumerate(WORLDS)),
                  "ride @s dismount", F("home"), f"gamemode adventure @s[gamemode=survival]", sound],
        "keep": [f"execute store result score @s {score(a)} run data get entity @s Pos[{i}] {n}" for i, (a, n) in enumerate((("x", 10), ("y", 100), ("z", 10)))],

        # ---- the search for places. forceload makes new ground while the whole server waits, half a second and more for each place.
        # So they are found while nobody is on the server; with players on it only when few are left.
        "scout": [f"execute store result score #have {T} run data get storage {store} places", f"execute unless score #scout {T} matches 1.. if score #have {T} matches {o['places']}.. run return run schedule {F('scout')} 100t replace",
                  f"execute unless score #scout {T} matches 1.. if entity @a if score #have {T} matches {max(1, o['places'] // 4)}.. run return run schedule {F('scout')} 100t replace",
                  f"schedule {F('scout')} 10t replace", f"execute unless score #scout {T} matches 1.. run return run {F('scout_new')}", f"scoreboard players add #scout {T} 1", f"{F('scout_look')} with storage {store} scout"],
        "scout_new": ["# A chunk somewhere in the land, inside the world border.", f"execute in {LAND} store result score #r {T} run worldborder get", f"scoreboard players set #32 {T} 32", f"scoreboard players operation #r {T} /= #32 {T}", f"scoreboard players remove #r {T} 2",
                      f"execute unless score #r {T} matches 4..{o['radius'] // 16} run scoreboard players set #r {T} {o['radius'] // 16}", f"data modify storage {store} scout set value {{}}", f"execute store result storage {store} scout.r int 1 run scoreboard players get #r {T}",
                      f"{F('scout_dice')} with storage {store} scout", f"{F('scout_load')} with storage {store} scout", f"scoreboard players set #scout {T} 1"],
        "scout_dice": [f"$execute store result storage {store} scout.{a} int 16 run random value -$(r)..$(r)" for a in "xz"],
        "scout_load": [f"$execute in {LAND} store success score #own {T} run forceload add $(x) $(z)"],
        "scout_look": [f"$execute if score #scout {T} matches ..240 in {LAND} positioned $(x) 0 $(z) unless loaded ~ ~ ~ run return 0", f"scoreboard players set #hit {T} 0",
                       *(f"$execute if score #hit {T} matches 0 in {LAND} positioned $(x) 0 $(z) positioned ~{i} ~ ~{k} positioned over motion_blocking_no_leaves if block ~ ~-1 ~ {block('ground')} if block ~ ~ ~ {block('free')} if block ~ ~1 ~ {block('free')} summon minecraft:marker run {F('scout_found')}" for i, k in ((8, 8), (3, 3), (12, 12), (3, 12), (12, 3))),
                       f"$execute if score #own {T} matches 1 in {LAND} run forceload remove $(x) $(z)", f"scoreboard players set #scout {T} 0"],
        "scout_found": [f"scoreboard players set #hit {T} 1", f"data modify storage {store} found set value {{}}", *(f"execute store result storage {store} found.{a} int 1 run data get entity @s Pos[{i}]" for i, a in enumerate("xyz")), f"data modify storage {store} places append from storage {store} found", "kill @s"],
    }
    return f


# ---------------------------------------------------------------- the files of the world
BIOME = re.compile(rb"\x09\x00\x07palette\x08\x00\x00\x00\x01\x00.([a-z0-9_.-]+:[a-z0-9_./-]+)", re.S)      # a list of names is the biome of a section; the one of blocks holds objects


def chunks_of(region: bytes):
    """(place in the table, unpacked chunk) of a region file as map_builder writes it."""
    for i in range(1024):
        at = int.from_bytes(region[i * 4:i * 4 + 3], "big") * 4096
        if at:
            size, kind = struct.unpack_from(">IB", region, at)
            if kind == 2:
                yield i, zlib.decompress(region[at + 5:at + 4 + size])


def dressed(region: bytes, biome: str) -> bytes:
    """The same region with another biome in every section."""
    name = biome.encode()
    entry = b"\x09\x00\x07palette\x08\x00\x00\x00\x01" + struct.pack(">H", len(name)) + name
    table, body, at = bytearray(4096), bytearray(), 2
    for i, chunk in chunks_of(region):
        blob = zlib.compress(BIOME.sub(lambda _: entry, chunk), 6)
        raw = struct.pack(">IB", len(blob) + 1, 2) + blob
        sectors = -(-len(raw) // 4096)
        table[i * 4:i * 4 + 4] = struct.pack(">I", at << 8 | sectors)
        body += raw.ljust(sectors * 4096, b"\0")
        at += sectors
    return bytes(table) + bytes(4096) + bytes(body)


def map_biome(project: Project) -> str:
    """The biome the map was made with; it decides the green of its grass."""
    for file in sorted((project.root / "build" / "map" / "region").glob("*.mca")):
        for _, chunk in chunks_of(file.read_bytes()):
            if found := BIOME.search(chunk):
                return found[1].decode().removeprefix("minecraft:")
    return "plains"


def map_folder(project: Project, world: Path, mojang: bool = False) -> Path:
    """Where the dimension of the map lies on disk. The Mojang server keeps it inside the main world, and since 26.1 Paper does too. Before,
    Paper gave every dimension a world folder of its own beside it, WORLD_NAMESPACE_spawn, and did not look into the main world for it."""
    return world.parent / world_folders.dimension(mckit_version.of(project), dimension(project), world.name, mojang)


GEN_FILE = "data/minecraft/world_gen_settings.dat"


def gen_settings(version: str) -> bytes:
    """Since 26.1 Paper refuses to start when the folder of a dimension is there without this file. It reads the seed from it; how the
    dimension looks stands in the data pack, so the one world the file has to name is only a plain one."""
    import mc_versions
    from map_builder import Byte, Long, nbt
    known = mc_versions.release(version) or mc_versions.release(mc_versions.choose("new"))
    plain = {"type": "minecraft:overworld", "generator": {"type": "minecraft:noise", "settings": "minecraft:overworld", "biome_source": {"type": "minecraft:multi_noise", "preset": "minecraft:overworld"}}}
    return gzip.compress(nbt({"DataVersion": known["data_version"], "data": {"seed": Long(0), "generate_structures": Byte(0), "bonus_chest": Byte(0), "dimensions": {"minecraft:overworld": plain}}}), mtime=0)


def write_world(project: Project, world: Path) -> None:
    """The map as a dimension of the world folder `world`, for the package."""
    target = map_folder(project, world, project.platform == "vanilla") / "region"
    world.mkdir(parents=True, exist_ok=True)
    target.mkdir(parents=True, exist_ok=True)
    for file in sorted((project.root / "build" / "map" / "region").glob("*.mca")):
        (target / file.name).write_bytes(dressed(file.read_bytes(), dimension(project)))
    if world_folders.by_dimension(mckit_version.of(project)):
        (target.parent / GEN_FILE).parent.mkdir(parents=True, exist_ok=True)
        (target.parent / GEN_FILE).write_bytes(gen_settings(mckit_version.of(project)))


def install_world(project: Project, folder: Path, want: str, fresh: bool, real: bool) -> str | None:
    """The map in a server folder made by mckit, whose main world is called world; those always run Paper. A new map takes the place of the old one;
    the land with everything that was built there stays. Returns a note for the user."""
    world, mark, note = folder / "world", folder / "world.txt", None
    before = mark.read_text() if mark.is_file() else ""
    spot, beside = map_folder(project, world), folder / f"world_{project.ns}_spawn"      # beside: only servers up to 1.21.11 have it

    def aside() -> Path:
        kept = folder / "old-worlds"
        kept.mkdir(exist_ok=True)
        target = kept / str(1 + max([int(p.name) for p in kept.iterdir() if p.name.isdigit()], default=0))
        target.mkdir()
        return target
    if world.exists() and (fresh or not before.startswith("land ")):
        if real and world_folders.visitors(world):
            raise Stop("Players have been in this server's old world, which has no survival land.", f"Ask the user. To begin with the land: rename the folder {world} and run this again. Nothing was changed.")
        target = aside()
        for old in (world, beside, folder / "world_nether", folder / "world_the_end"):
            if old.exists():
                old.rename(target / old.name)
        note = f"New worlds. The old ones are kept in {folder.name}/old-worlds/{target.name}."
    elif before != want and spot.exists():
        target = aside()
        spot.rename(target / "spawn")
        note = f"The spawn map changed and is new; the survival land stays as it is. The old map is kept in {folder.name}/old-worlds/{target.name}."
    if not spot.exists():
        shutil.copytree(map_folder(project, project.root / project.results / "map" / f"{project.ns}_spawn", project.platform == "vanilla"), spot)
    world.mkdir(exist_ok=True)
    mark.write_text(want)
    return note


# ---------------------------------------------------------------- the test server
class at_the_map:                                                       # noqa: N801  reads like a word where it is used
    """A console whose coordinates mean the map."""

    def __init__(self, rcon, project: Project):
        self.rcon, self.before = rcon, f"execute in {dimension(project)} run "

    def run(self, line: str) -> str:
        return self.rcon.run(self.before + line)


def smoke(project: Project, rcon, seconds: int = 60) -> list[tuple[bool, str]]:
    """What can be proven without a player."""
    import time
    ns, passed = project.ns, lambda line: "passed" in rcon.run(line).lower()
    out = [(passed(f"execute in {dimension(project)} if dimension {dimension(project)}"), "the spawn map has a dimension of its own")]
    natural = have = False
    for _ in range(seconds):
        have = passed(f"execute if data storage {ns}:land places[0]")
        if have:
            break
        time.sleep(1)
    if have:
        found = re.findall(r"([xyz]): (-?\d+)", rcon.run(f"data get storage {ns}:land places[0]"))
        natural = {k for k, _ in found} == {"x", "y", "z"}
    out.append((natural, "the survival land has safe places ready for newcomers"))
    out.append((passed(f"execute if score #map {ns}.land matches 1.."), "the map is the arrival point"))
    return out
