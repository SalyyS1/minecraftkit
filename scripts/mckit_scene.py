"""What happens at the places of a map, without a plugin: music, sounds of a place, and functions run there once or kept alive.

extra/scene/scene.json describes it, extra/scene/*.ogg are the user's own tracks. The functions and sounds.json beside it are
made again when the description, the tracks or the places of the map changed.
"""
from __future__ import annotations

import json
import math
import re
import struct
from pathlib import Path

from mckit_pages import source, way_in, write_functions
from mckit_project import Project, Stop, command, digest, read_json, slug, write_json

NAME = "scene"
# Seconds of the discs in 1.21.11 (data/minecraft/jukebox_song). Players have the files; the pack only names them.
DISCS = {"13": 178, "cat": 185, "blocks": 345, "chirp": 185, "far": 174, "mall": 197, "mellohi": 96, "stal": 150, "strad": 188, "ward": 251, "11": 71, "wait": 238, "pigstep": 149, "otherside": 195, "5": 178, "relic": 218,
         "creator": 176, "creator_music_box": 73, "precipice": 299, "tears": 175, "lava_chicken": 134}
CALM = {"undead": ["13"], "infernal": ["ward"], "desert": ["relic"], "winter": ["wait"], "tech": ["mellohi"], "cyberpunk": ["mellohi"], "royal": ["creator_music_box"]}
SILENT = ("music.game", "music.creative", "music.under_water")           # the game's own music would play over ours
TEXTS = {"scene.on": ("Music on", "Đã bật nhạc"), "scene.off": ("Music off", "Đã tắt nhạc")}
SOUND = re.compile(r"[a-z0-9_.-]+(:[a-z0-9_./-]+)?")
FUNCTION = re.compile(r"[a-z0-9_.-]+:[a-z0-9_./-]+( \{.*\})?")


def starter(project: Project, marks: dict) -> dict:
    import mckit_themes
    setting = mckit_themes.of_project(project.theme)["name"]
    sounds = [("inn", {"sound": "minecraft:block.campfire.crackle", "every": 3, "hear": 14}), ("landmark", {"sound": "minecraft:block.amethyst_block.chime", "every": 19, "hear": 24, "volume": 0.5, "pitch": 0.7}), ("shop", {"sound": "minecraft:block.bell.use", "every": 47, "hear": 16, "volume": 0.2, "pitch": 1.6})]
    return {"music": {"tracks": CALM.get(setting, ["cat", "far"]), "volume": 0.35, "pause": 20}, "sounds": [{"at": at, **more} for at, more in sounds if at in marks], "things": []}


def ogg_seconds(path: Path) -> float:
    """Length of an Ogg Vorbis file, the only format the game plays: samples in the last page, divided by the rate."""
    body = path.read_bytes()
    head = body.find(b"\x01vorbis", 0, 4096)
    if body[:4] != b"OggS" or head < 0:
        raise Stop(f"{path} is not an Ogg Vorbis file; the game cannot play it. Renaming an mp3 is not enough.", f'Convert it: ffmpeg -i "{path.name}" -vn -c:a libvorbis -q:a 4 "{path.stem}-new.ogg"')
    return struct.unpack_from("<q", body, body.rfind(b"OggS") + 6)[0] / struct.unpack_from("<I", body, head + 12)[0]


def bad(project: Project, where: str, problem: str, do: str = ""):
    raise Stop(f"{where} in {source(project, NAME)}: {problem}.", do or "Compare it with the section Music, sounds and things at places in references/project-workflow.md.")


def number(project, entry, key, default, where, low=0.0, high=10000.0):
    value = entry.get(key, default)
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not low <= value <= high:
        bad(project, where, f'"{key}" is a number from {low:g} to {high:g}')
    return value


def spot(project: Project, entry: dict, marks: dict, where: str) -> tuple[float, float, float]:
    """World coordinates: a place of the map, or [x, y, z] as F3 shows them; "move" shifts it."""
    at, move = entry.get("at"), entry.get("move", [0, 0, 0])
    triple = lambda v: isinstance(v, list) and len(v) == 3 and all(isinstance(q, (int, float)) for q in v)
    if not triple(move):
        bad(project, where, '"move" is [x, y, z] in blocks')
    if isinstance(at, str):
        if slug(at) not in marks:
            bad(project, where, f"the map has no place {at!r}", f"Places: {', '.join(marks) or 'none, this project has no map'}. Set one in map/spawn.py with m.marks[\"name\"] = (x, y, z), or write \"at\": [x, y, z] as F3 shows them.")
        x, y, z = marks[slug(at)]
        x, z = math.floor(x) + .5, math.floor(z) + .5
    elif triple(at):
        x, y, z = at
    else:
        bad(project, where, 'needs "at": the name of a place, or [x, y, z]')
    return x + move[0], y + move[1], z + move[2]


def tracks(project: Project, music: dict) -> list[tuple[str, str, int]]:
    """(event, file the sound names, seconds) of every track."""
    given, out = music.get("tracks"), []
    if not isinstance(given, list) or not 1 <= len(given) <= 12:
        bad(project, "music", '"tracks" is a list of 1 to 12 names: discs of the game or your own .ogg files')
    for i, track in enumerate(map(str, given), 1):
        if track.endswith(".ogg"):
            path = source(project, NAME).with_name(track)
            if not path.is_file() or "/" in track:
                bad(project, "music", f"there is no file {track} in extra/scene/")
            out.append((f"scene.music_{i}", f"{project.ns}:scene/{slug(path.stem)}", math.ceil(ogg_seconds(path))))
        elif track in DISCS:
            out.append((f"scene.music_{i}", f"minecraft:records/{track}", DISCS[track]))
        else:
            bad(project, "music", f"unknown track {track!r}", f"Discs of the game: {', '.join(DISCS)}. Own music: put name.ogg into extra/scene/ and write \"name.ogg\".")
    return out


def functions(project: Project, spec: dict, marks: dict) -> tuple[dict[str, list[str]], dict[str, dict]]:
    """(functions, sound events)."""
    ns, f, events = project.ns, {}, {}
    loop, load = [f"schedule function {ns}:scene/loop 1s replace"], [f"scoreboard objectives add {ns}.scene dummy", f"schedule function {ns}:scene/loop 1s replace"]
    world = "execute in minecraft:overworld positioned "
    point = lambda v: " ".join(f"{q:.6g}" for q in v)
    music = spec.get("music")
    if music:
        volume, pause = number(project, music, "volume", 0.35, "music", 0.01, 1), number(project, music, "pause", 20, "music", 0, 3600)
        pieces = tracks(project, music)
        load += [f"scoreboard objectives add {ns}.song dummy", f"scoreboard objectives add {ns}.track_no dummy", f"scoreboard objectives add {ns}.left minecraft.custom:minecraft.leave_game"]
        loop += ["# Every player has a clock of his own, so the music begins some seconds after he joined, not in the middle.", f"execute as @a[tag=!{ns}.quiet] at @s run function {ns}:scene/song"]
        f["song"] = [f"execute if score @s {ns}.left matches 1.. run scoreboard players set @s {ns}.song 8", f"scoreboard players reset @s {ns}.left", f"execute unless score @s {ns}.song = @s {ns}.song run scoreboard players set @s {ns}.song 8",
                     f"scoreboard players remove @s {ns}.song 1", f"execute if score @s {ns}.song matches ..0 run function {ns}:scene/next_song"]
        f["next_song"] = [f"scoreboard players add @s {ns}.track_no 1", f"execute unless score @s {ns}.track_no matches 1..{len(pieces)} run scoreboard players set @s {ns}.track_no 1", "stopsound @s music"]
        for i, (event, file, seconds) in enumerate(pieces, 1):
            f["next_song"] += [f"execute if score @s {ns}.track_no matches {i} run playsound {ns}:{event} music @s ~ ~ ~ 1", f"execute if score @s {ns}.track_no matches {i} run scoreboard players set @s {ns}.song {seconds + int(pause)}"]
            # A sound stays where it began and fades within 16 blocks. The long distance makes it follow the player over the whole map.
            events[event] = {"sounds": [{"name": file, "stream": True, "volume": volume, "attenuation_distance": 2048}]}
        f["music"] = ["# The button in the menu: music off or on, for the player who runs it.", f"execute if entity @s[tag={ns}.quiet] run return run function {ns}:scene/music_on", f"tag @s add {ns}.quiet", "stopsound @s music", f"title @s actionbar {message_of(project, 'scene.off')}"]
        f["music_on"] = [f"tag @s remove {ns}.quiet", f"scoreboard players set @s {ns}.song 1", f"title @s actionbar {message_of(project, 'scene.on')}"]
    for i, s in enumerate(spec.get("sounds", []), 1):
        where = f"sound {i}"
        if not SOUND.fullmatch(str(s.get("sound", ""))):
            bad(project, where, '"sound" is the name of a sound such as minecraft:block.campfire.crackle')
        hear, every = number(project, s, "hear", 16, where, 1, 256), int(number(project, s, "every", 5, where, 1, 3600))
        volume, at = number(project, s, "volume", 1, where, 0.01, 1), point(spot(project, s, marks, where))
        # Above 1 the volume only widens the circle in which a sound is heard; below 1 it makes it quieter.
        loud = hear / 16 if hear > 16 and volume == 1 else volume
        loop += [f"scoreboard players add #sound_{i} {ns}.scene 1", f"execute if score #sound_{i} {ns}.scene matches {every}.. {world.removeprefix('execute ')}{at} run playsound {s['sound']} ambient @a[distance=..{hear:g}] ~ ~ ~ {loud:.4g} {number(project, s, 'pitch', 1, where, 0.5, 2):.4g}",
                 f"execute if score #sound_{i} {ns}.scene matches {every}.. run scoreboard players set #sound_{i} {ns}.scene 0"]
    report, again, T = [], [], lambda en, vi: vi if project.languages[0] == "vi" else en
    for i, t in enumerate(spec.get("things", []), 1):
        where = f"thing {i}"
        if not FUNCTION.fullmatch(str(t.get("run", ""))):
            bad(project, where, '"run" is a function such as xmas:set/fireplace')
        at, look = point(spot(project, t, marks, where)), number(project, t, "look", 0, where, -360, 360)
        key = digest(at, look, t["run"], t.get("keep", ""))[:8]
        here = f"in minecraft:overworld if loaded {at} positioned {at} rotated {look:g} 0"
        loop.append(f"# {t['run']} at {t['at'] if isinstance(t['at'], str) else at}")
        if t.get("keep"):
            if not re.fullmatch(r"[A-Za-z0-9_.+-]+", str(t["keep"])):
                bad(project, where, '"keep" is the tag of the entity that has to stay')
            loop.append(f"execute {here} if entity @a[distance=..48] unless entity @e[tag={t['keep']},distance=..4] run function {t['run']}")
            continue
        loop.append(f"execute unless score #done_{key} {ns}.scene matches 1 {here} if entity @a[distance=..96] run function {ns}:scene/thing_{key}")
        f[f"thing_{key}"] = [f"scoreboard players set #done_{key} {ns}.scene 1", f"execute store result score #before {ns}.scene if entity @e[distance=..6]", f"function {t['run']}", f"execute store result score #new_{key} {ns}.scene if entity @e[distance=..6]",
                             f"scoreboard players operation #new_{key} {ns}.scene -= #before {ns}.scene"]
        name = f"{t['run']} ({at})"
        report += [f"execute unless score #done_{key} {ns}.scene matches 1 run tellraw @s {json.dumps({'text': T("not placed yet, nobody was near: ", "chưa đặt, vì chưa có ai tới gần: ") + name, 'color': 'yellow'})}",
                   f"execute if score #done_{key} {ns}.scene matches 1 if score #new_{key} {ns}.scene matches ..0 run tellraw @s {json.dumps({'text': T("nothing appeared, the place may be blocked: ", "không thấy gì, có thể chỗ đó bị vướng: ") + name, 'color': 'red'})}",
                   f"execute if score #new_{key} {ns}.scene matches 1.. run tellraw @s {json.dumps({'text': T("there: ", "đã có: ") + name, 'color': 'green'})}"]
        again.append(f"scoreboard players reset #done_{key} {ns}.scene")
    if report:
        f["report"] = ["# Which of the things are there. Entities are counted; a function that only sets blocks is listed as nothing.", *report]
        f["again"] = ["# Places all things once more, for example after taking them away.", *again]
    f["load"], f["loop"] = load, ["# Once a second.", *loop]
    return f, events


def message_of(project: Project, key: str) -> str:
    en, vi = TEXTS[key]
    if len(project.languages) == 1:
        return json.dumps({"text": vi if project.languages == ["vi"] else en})
    return json.dumps({"translate": f"{project.ns}.{key}", "fallback": vi if project.languages[0] == "vi" else en})


def places(state: dict) -> dict:
    return state.get("parts", {}).get("map", {}).get("result", {}).get("marks", {})


def refresh(project: Project, state: dict, note=lambda text: None) -> bool:
    """Make functions and sounds again when something they come from changed. True when files were written."""
    path = source(project, NAME)
    if not path.is_file():
        return False
    marks, own = places(state), sorted(path.parent.glob("*.ogg"))
    now = digest(path.read_bytes(), json.dumps([project.ns, project.languages, marks], sort_keys=True), Path(__file__).read_bytes(), *(f.name.encode() + f.read_bytes() for f in own))
    file = path.with_name("made.json")
    if file.is_file() and read_json(file, "The list").get("from") == now:
        return False
    spec = read_json(path, "The description")
    strange = set(spec) - {"music", "sounds", "things"}
    if strange:
        bad(project, ", ".join(sorted(strange)), 'the description knows "music", "sounds" and "things"')
    made, events = functions(project, spec, marks)
    write_functions(project, NAME, made, TEXTS)
    sounds, folder = path.parent / "assets" / project.ns / "sounds.json", path.parent / "assets" / project.ns / "sounds" / NAME
    for old in folder.glob("*.ogg") if folder.is_dir() else []:
        old.unlink()
    quiet = path.parent / "assets/minecraft/sounds.json"
    for old in (sounds, quiet):
        old.unlink(missing_ok=True)
    if events:
        write_json(sounds, events)
        write_json(quiet, {event: {"replace": True, "sounds": []} for event in SILENT})
        for track in spec["music"]["tracks"]:
            if str(track).endswith(".ogg"):
                folder.mkdir(parents=True, exist_ok=True)
                (folder / f"{slug(Path(track).stem)}.ogg").write_bytes(path.with_name(track).read_bytes())
    write_json(file, {"from": now})
    note(f"  scene   {len(spec['music']['tracks']) if spec.get('music') else 0} tracks, {len(spec.get('sounds', []))} sounds, {len(spec.get('things', []))} things at places")
    return True


def add(project: Project, state: dict) -> bool:
    path = source(project, NAME)
    if path.exists():
        return False
    write_json(path, starter(project, places(state)))
    refresh(project, state)
    menu = project.source("dialog")
    if "dialog" in project.parts and menu.is_file():
        spec = read_json(menu, "The dialog description")
        run = f"{project.ns}:scene/music"
        if spec.get("pages") and run not in json.dumps(spec):
            label = {x: "Nhạc" if x == "vi" else "Music" for x in project.languages}
            way_in(spec, "scene/music", label if len(label) > 1 else next(iter(label.values())), "bell")
            button = next(iter(spec["pages"].values()))["buttons"][-1]        # way_in opens pages; this one runs a function
            button["click"] = {"run": run}
            menu.write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return True
