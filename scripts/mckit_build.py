"""mckit build: every part with the same theme, then one resource pack, one data pack and everything else in release/."""
from __future__ import annotations

import functools
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import zipfile
from pathlib import Path

import mc_versions
import mckit_figures
import mckit_history
import mckit_land
import mckit_quests
import mckit_version
import world_folders
from mckit_project import GAME_LANGUAGE, KIT, MINECRAFT, SOURCES, Project, Stop, cache, command, digest, files_in, read_json, say, slug, tree_digest, write_json

RESOURCE_META = {"min_format": [75, 0], "max_format": 75}              # the parts are drawn in the form of 1.21.11, see for_version
DATA_META = {"min_format": [94, 1], "max_format": 94}
TOOLS = {"pack": ("pack_kit",), "dialog": ("dialog_kit",), "shader": ("core_shader_kit",), "map": ("map_",), "quests": ("mckit_quests",), "plugin": (), "minimap": ("hud_map",), "wardrobe": ("wardrobe_kit",)}
ADDITIONS = ("minimap", "wardrobe")                                       # not files of their own: "minimap": true in mckit.json is enough
PLUGIN_PACKS = ("BetterModel/build.zip", "ModelEngine/resource pack.zip")  # plugins write the pack of their models there


# ---------------------------------------------------------------- what changed
@functools.lru_cache(maxsize=None)
def tool_files(part: str) -> tuple[Path, ...]:
    """The scripts that draw this part and every script of the kit they import, so that no list has to be kept by hand."""
    folder = KIT / "scripts"
    todo = [f for f in sorted(folder.glob("*.py")) if TOOLS[part] and f.stem.startswith(TOOLS[part])]
    found = set()
    while todo:
        file = todo.pop()
        if file in found:
            continue
        found.add(file)
        for one, many in re.findall(r"^[ \t]*(?:from[ \t]+(\w+)[ \t]+import|import[ \t]+([\w ,]+))", file.read_text(encoding="utf-8"), re.M):
            todo += [folder / f"{name}.py" for name in ([one] if one else [w.split()[0] for w in many.split(",") if w.strip()]) if (folder / f"{name}.py").is_file()]
    return tuple(sorted(found))


def tool_digest(part: str) -> str:
    """A newer kit builds again even when the project did not change."""
    scripts = tool_files(part)
    data = files_in(KIT / "data" / "core-shader-kit") if part == "shader" else []
    return digest(Path(__file__).read_bytes(), *(f.read_bytes() for f in (*scripts, *data)))


def wanted(project: Project) -> list[str]:
    """The parts of the project and the additions that mckit.json switches on, in the order they are built."""
    return [*project.parts, *(p for p in ADDITIONS if project.config.get(p))]


def part_key(project: Project, part: str) -> str:
    if part in ADDITIONS:
        needs = [part_key(project, "map"), tree_digest(project.source("dialog").parent)] if part == "minimap" and "map" in project.parts else []
        return digest(tool_digest(part), json.dumps([project.ns, project.name, project.languages, project.theme, project.config[part], needs], sort_keys=True))
    folder = project.source(part).parent
    shared = [project.ns, project.languages, project.name, MINECRAFT]
    shared += [str(java_libraries(mckit_version.of(project))), project.config.get("plugin_jar")] if part == "plugin" else [json.dumps(project.theme, sort_keys=True)]
    if part in ("pack", "dialog"):                                        # the quest page and the HUD line are made of the quests
        shared.append([tree_digest(project.root / "quests") if "quests" in project.parts else "", project.config.get("npc"), Path(mckit_quests.__file__).read_text(encoding="utf-8")])
    if part in ("dialog", "quests"):
        shared.append(project.item_names())
    if part == "dialog":
        shared.append([p for p in ADDITIONS if project.config.get(p)])
        shared.append(tree_digest(project.root / "pack") if "pack" in project.parts else "")   # the shop page shows the item pictures
    if part == "map":
        shared.append([mckit_figures.people(project), Path(mckit_figures.__file__).read_text(encoding="utf-8"), project.config.get("time")])
    jar = project.root / str(project.config.get("plugin_jar", "")) if part == "plugin" and project.config.get("plugin_jar") else None
    return digest(tree_digest(folder), tool_digest(part), json.dumps(shared), jar.read_bytes() if jar and jar.is_file() else "")


def join_key(project: Project, keys: dict[str, str]) -> str:
    port = [f.read_bytes() for f in port_files()] if mckit_version.of(project) != MINECRAFT else []
    return digest(json.dumps(project.config, sort_keys=True), tree_digest(project.root / "extra"), json.dumps(keys, sort_keys=True), Path(__file__).read_bytes(), (KIT / "scripts" / "mckit_figures.py").read_bytes(), (KIT / "scripts" / "mckit_land.py").read_bytes(), *port)


@functools.lru_cache(maxsize=1)
def port_files() -> tuple[Path, ...]:
    """What decides how a pack is translated: a newer kit translates again."""
    return tuple(f for name in ("pack_port", "shader_port", "mc_versions") if (f := KIT / "scripts" / f"{name}.py").is_file()) + tuple(f for name in ("versions", "pack-changes") if (f := KIT / "data" / f"{name}.json").is_file())


def changes(project: Project) -> tuple[list[str], bool, dict[str, str]]:
    """(parts to build, whether release/ is out of date, keys of all parts)."""
    state = project.state()
    keys = {p: part_key(project, p) for p in wanted(project) if p in ADDITIONS or project.source(p).exists() or p == "plugin" and project.config.get("plugin_jar")}
    todo = [p for p in keys if state.get("parts", {}).get(p, {}).get("key") != keys[p] or not (project.root / "build" / p).is_dir()]
    dist = project.root / project.results
    stale = bool(todo) or state.get("joined") != join_key(project, keys) or any(not (dist / f).is_file() for f in state.get("dist", {}))
    return todo, stale, keys


# ---------------------------------------------------------------- the parts
def game_languages(value, main: str):
    """{"en": .., "vi": ..} as people write it -> {"en_us": .., "vi_vn": ..} as pack_kit wants it. en_us is always there, in the
    first language of the project: most players keep the game in English, and the dialogs start in the first language too."""
    if isinstance(value, dict):
        if value and set(value) <= set(GAME_LANGUAGE):
            out = {GAME_LANGUAGE[k]: v for k, v in value.items()}
            return {**out, "en_us": value.get(main) or value.get("en") or next(iter(value.values()))}
        return {k: game_languages(v, main) for k, v in value.items()}
    return [game_languages(v, main) for v in value] if isinstance(value, list) else value


def same_namespace(project: Project, spec: dict, path: Path) -> None:
    if spec.get("namespace", project.ns) != project.ns:
        raise Stop(f'{path} has the namespace {spec["namespace"]!r}, the project has {project.ns!r}.', "Delete that line; every part takes the namespace from mckit.json.")
    spec["namespace"] = project.ns


def build_pack(project: Project, out: Path) -> dict:
    import pack_kit
    path = project.source("pack")
    spec = game_languages(read_json(path, "The pack description"), project.languages[0])
    same_namespace(project, spec, path)
    spec["extend"] = project.extend(spec.get("extend"))
    quests = mckit_quests.load(project)
    if quests and spec.get("hud", {}).get("parts"):
        spec["hud"]["parts"].append(mckit_quests.hud_part(project, quests))
        anchor = spec.setdefault("shader_features", {}).setdefault("hud_anchor", {})
        if any(q.get("hint") for q in quests):
            anchor["slots"] = {**mckit_quests.SECOND_LINE, **anchor.get("slots", {})}
    try:
        kit = pack_kit.build(spec, out, path.parent)
    except (ValueError, OSError) as e:
        raise Stop(f"The pack could not be built: {e}", f"Correct {path}. All valid names: python {KIT / 'scripts' / 'pack_kit.py'} kinds") from None
    if kit._screen:
        kit.screen(scale=1, ground=(0, 0, 0, 0)).save(out / "hud-layer.png")
    for name in out.glob("*.zip"):
        name.unlink()                                                   # release/ has the only zips, so nobody installs a half
    return {"summary": f"{len(spec.get('weapons', {}))} weapons, {len(spec.get('armour', {}))} armour sets, {len(spec.get('menus', {}))} menus" + (", HUD" if spec.get("hud") else ""), "notes": [],
            "hud": bool(spec.get("hud")), "items": [n for n in kit.items if n != "blank"], "stacks": {n: kit.stack(n) for n in kit.items if "/" not in n and n != "blank"}, "wear": list(spec.get("armour", {})), "effects": list(kit.effects), "menus": list(spec.get("menus", {})), "weapons": list(spec.get("weapons", {})), "animated": list(spec.get("animated", {}))}


def build_dialog(project: Project, out: Path) -> dict:
    import dialog_kit
    path = project.source("dialog")
    spec = project.fill(read_json(path, "The dialog description"))
    same_namespace(project, spec, path)
    quests = mckit_quests.load(project)
    if quests:
        mckit_quests.pages(project, quests, spec)
    addition_buttons(project, spec)
    for page in spec.get("pages", {}).values():
        page.pop("npc", None)                                           # names the figure of the map that opens this page
    spec.setdefault("languages", project.languages)
    spec.setdefault("theme", "project")
    spec.setdefault("style", project.theme.get("style", "fantasy"))
    if spec.get("widgets") is True:
        spec["widgets"] = spec["theme"]                                 # True alone means the colours of the style, not of this project
    spec["extend"] = project.extend(spec.get("extend"))
    try:
        result = dialog_kit.build(spec, path.parent)
        result.write(out)
        dialog_kit.preview(result, out / "preview")
    except (KeyError, TypeError, ValueError, OSError) as e:
        problem = f"missing {e}" if isinstance(e, KeyError) else str(e)
        raise Stop(f"The dialogs could not be built: {problem}", f"Correct {path}. Fields and limits: references/dialog-skins.md") from None
    return {"summary": f"{len(spec['pages'])} pages in {len(spec['languages'])} language{'s' * (len(spec['languages']) > 1)}", "notes": list(result.notes), "pages": list(spec["pages"]), "languages": spec["languages"],
            "language_score": spec.get("language_score", f"{project.ns}.lang")}


def addition_name(project: Project, part: str) -> str:
    """Namespace of an addition; it is part of score names, so it has at most ten letters."""
    return project.ns[:6].strip("_") + {"minimap": "_map", "wardrobe": "_fit"}[part]


def addition_buttons(project: Project, spec: dict) -> None:
    """A way to the map and the wardrobe from the first page, unless the description has one already."""
    words = {"minimap": ("map", {"en": "Map", "vi": "Bản đồ"}, "menu"), "wardrobe": ("helmet", {"en": "Clothes", "vi": "Tủ đồ"}, "open")}
    pages, written = spec.get("pages", {}), json.dumps(spec, ensure_ascii=False)
    new = []
    for part, (icon, label, function) in words.items():
        run = f"{addition_name(project, part)}:{function}"
        if project.config.get(part) and run not in written:
            new.append({"label": {x: label.get(x, label["en"]) for x in project.languages}, "icon": icon, "click": {"run": run}})
    if new and pages:
        page = next(iter(pages.values()))
        width = max((b.get("width", 150) for b in page.get("buttons", [])), default=110)
        buttons, columns = page.setdefault("buttons", []), max(1, int(page.get("columns", 2)))
        rows = -(-(len(buttons) + len(new)) // columns) - -(-len(buttons) // columns)
        buttons.extend({**b, "width": width} for b in new)
        if rows and isinstance(page.get("size"), list) and page["size"][1] < 230:                  # one more row needs a taller window
            page["size"] = [page["size"][0], min(230, page["size"][1] + 24 * rows)]
            page["top"] = max(4, min(page.get("top", 11), 236 - page["size"][1]))


def shader_palette(project: Project, own: dict) -> dict:
    """theme_glow and theme_accent as tints. A tint is told apart by its first hex digits only, so step aside when they are taken."""
    import core_shader_kit as s
    out = dict(own)
    for role in ("glow", "accent"):
        rgb = [int(project.colour(role)[i:i + 2], 16) for i in (1, 3, 5)]
        taken = {tuple(v >> 4 for v in s._rgb(c)) for c in [*s.PALETTE.values(), *out.values()]}
        for step in sorted(((a, b, c) for a in range(-2, 3) for b in range(-2, 3) for c in range(-2, 3)), key=lambda q: (sum(map(abs, q)), q)):
            near = [max(0, min(255, v + 16 * d)) for v, d in zip(rgb, step)]
            if tuple(v >> 4 for v in near) not in taken:
                out.setdefault(f"theme_{role}", "#%02X%02X%02X" % tuple(near))
                break
    return out


def build_shader(project: Project, out: Path) -> dict:
    import core_shader_kit as s
    path = project.source("shader")
    read_json(path, "The effects file")
    try:
        config = s._load_config(path)
        manifest = s.build(config["features"], out / "resourcepack", palette=shader_palette(project, config.get("palette") or {}), standalone=True)
    except (ValueError, OSError) as e:
        raise Stop(f"The effects could not be built: {e}", f"Correct {path}. All features: python {KIT / 'scripts' / 'core_shader_kit.py'} list") from None
    return {"summary": ", ".join(manifest["features"]), "notes": [], "features": list(manifest["features"]), "modules": [str(Path(m).resolve()) for m in config["modules"]]}


def run_map(project: Project):
    """The user's own spawn.py. It is code of this project and runs as such."""
    from map_builder import Map
    path = project.source("map")
    spec = importlib.util.spec_from_file_location("mckit_project_map", path)
    module = importlib.util.module_from_spec(spec)
    before, sys.path[:] = list(sys.path), [str(path.parent), *sys.path]
    try:
        spec.loader.exec_module(module)
        if not callable(getattr(module, "make", None)):
            raise Stop(f"{path} has no function make(theme).", "Put the building code into def make(theme): ... and return the Map. See references/project-workflow.md.")
        made = module.make({**project.theme, "npc": project.config.get("npc", "Guide"), **{k: v[3] for k, v in project.ramps().items()}})
    except Stop:
        raise
    except Exception as e:                                              # noqa: BLE001  any mistake in the script, shown with its line
        frames = [f for f in traceback.extract_tb(e.__traceback__) if Path(f.filename) == path]
        where = f"line {getattr(e, 'lineno', None) or frames[-1].lineno}" if frames or getattr(e, "lineno", None) else "while loading"
        raise Stop(f"The map script stopped: {path}, {where}: {type(e).__name__}: {e}", "Correct that line and build again. The other parts are finished and stay.") from None
    finally:
        sys.path[:] = before
    if not isinstance(made, Map):
        raise Stop(f"make(theme) in {path} returned {type(made).__name__} instead of the Map.", "End the function with: return m")
    if "spawn" not in made.marks:
        raise Stop(f"The map in {path} has no arrival point.", 'Add before the return: m.marks["spawn"] = (x, m.ground(x, z), z)')
    return made, module


def free_places(m, start, count: int = 12) -> list[tuple]:
    """Open places a player can walk to, far from each other and from everything with a name: for things to find and to fight."""
    import numpy as np
    ys, zs, xs = np.nonzero(m.reach(start))
    keep = (np.abs(ys - start[1]) <= 7) & ~m.rooms[ys, zs, xs]
    spots = np.stack([xs[keep] + m.x0, ys[keep], zs[keep] + m.z0], 1)
    if not len(spots):
        return []
    clear = np.array([all(not m.is_solid(x + u, y + h, z + v) for u in (-1, 0, 1) for v in (-1, 0, 1) for h in (0, 1, 2)) and all(m.is_solid(x + u, y - 1, z + v) for u in (-1, 0, 1) for v in (-1, 0, 1)) for x, y, z in spots.tolist()])
    spots = spots[clear]
    away = np.min([np.hypot(spots[:, 0] - v[0], spots[:, 2] - v[2]) for v in m.marks.values()], 0) if len(spots) else np.zeros(0)
    out = []
    while len(out) < count and len(spots) and away.max() > 5:
        best = int(away.argmax())
        out.append(tuple(int(v) for v in spots[best]))
        away = np.minimum(away, np.hypot(spots[:, 0] - spots[best][0], spots[:, 2] - spots[best][2]))
    return out


def world_height(m) -> int:
    """Map height 0 in world coordinates. The maps of the kit fit without a shift."""
    return 0 if m.h <= 320 else 320 - m.h


HOURS = {"day": 1000, "noon": 6000, "sunset": 12600, "night": 18000, "midnight": 18000, "sunrise": 23200}


def map_time(project: Project, module) -> int | None:
    """The hour that stands still on this map, or None for the usual day and night. A map with a dark SKY in its pictures is a night map."""
    value = project.config.get("time", getattr(module, "TIME", None))
    if value is None:
        sky = re.fullmatch(r"#?([0-9A-Fa-f]{2})([0-9A-Fa-f]{2})([0-9A-Fa-f]{2})", str(getattr(module, "SKY", "")))
        return HOURS["night"] if sky and sum(int(v, 16) * w for v, w in zip(sky.groups(), (.3, .59, .11))) < 48 else None
    if value == "cycle":
        return None
    if value in HOURS or isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 24000:
        return HOURS.get(value, value)
    raise Stop(f"The time {value!r} is unknown.", f'Use one of {", ".join(HOURS)}, cycle, or a number from 0 to 23999: TIME = "night" in map/spawn.py or "time": "night" in mckit.json.')


def after_setup(m, module) -> list[str]:
    """Functions that run at the arrival point after the figures stand: furniture, a boss, a figure from another pack."""
    names = [*getattr(module, "AFTER_SETUP", ()), *getattr(m, "after_setup", ())]
    wrong = [n for n in names if not re.fullmatch(r"[a-z0-9_.-]+:[a-z0-9_./-]+( \{.*\})?", str(n))]
    if wrong:
        raise Stop(f"AFTER_SETUP in map/spawn.py names {wrong[0]!r}, which is no function.", 'Write it like "my_server:furniture/place"; the function lies in extra/.')
    return names


def gate_places(m, start, yaw: float, dy: int) -> tuple[list[dict], dict[str, list]]:
    """(the gates of the map, where a player is set down for every mark), in world coordinates. A gate is a mark "portal/LABEL"; the
    lit glass one step behind it says which way it faces and how wide it is. A gate works in the half block before that glass, so
    that nobody is taken along who only walks past."""
    boxes, gates = {}, []
    for mark, (x, y, z) in m.marks.items():
        x, y, z = math.floor(x), round(y), math.floor(z)
        if not mark.startswith("portal/"):
            continue
        glass = next(((dx, dz) for dx, dz in ((0, -1), (0, 1), (-1, 0), (1, 0)) if m.name(x + dx, y, z + dz).endswith("_stained_glass")), None)
        if glass:
            dx, dz = glass
            side = lambda k, s: m.name(x + dx + s * k * abs(dz), y, z + dz + s * k * abs(dx)).endswith("_stained_glass")
            left, right = (next((k - 1 for k in range(1, 4) if not side(k, s)), 3) for s in (-1, 1))
            box = [x + .65 * dx - left * abs(dz), y, z + .65 * dz - left * abs(dx), (left + right) * abs(dz), 1, (left + right) * abs(dx)]
            guard, out = (x + dx, y, z + dz), (-dx, -dz)
        else:                                                               # a gate of their own building: the tile of the mark
            box, guard, out = [x, y, z, 0, 1, 0], (x, y - 1, z), None
        boxes[mark] = (box, out)
        name = slug(mark.split("/", 1)[1]) or f"gate_{len(gates) + 1}"
        gates.append({"id": name + "_gate" * (name in ("load", "watch", "leave")), "mark": slug(mark), "label": mark.split("/", 1)[1], "box": [round(v, 2) for v in (box[0], box[1] + dy, *box[2:])], "block": [guard[0], guard[1] + dy, guard[2], m.name(*guard)]})
    arrivals, seen = {}, None
    for mark, at in m.marks.items():
        out = boxes.get(mark, (None, None))[1]
        spot = (math.floor(at[0]), round(at[1]), math.floor(at[2]))
        if mark in boxes and out:
            spot = (spot[0] + 3 * out[0], spot[1], spot[2] + 3 * out[1])
        if not stands(m, spot, boxes) and seen is None:
            seen = m.reach(start)
        found = safe_place(m, spot, boxes, seen)
        if found:
            look = yaw if mark == "spawn" else math.degrees(math.atan2(-out[0], out[1])) if out else None
            arrivals[slug(mark)] = [found[0] + .5, found[1] + dy, found[2] + .5, look]
    return gates, arrivals


def stands(m, at, boxes: dict) -> bool:
    """Room for a player, firm ground that does not hurt, and no gate that would take him away again."""
    x, y, z = at
    burns = ("lava", "fire", "soul_fire", "campfire", "soul_campfire", "magma_block", "cactus", "sweet_berry_bush", "powder_snow")
    free = lambda h: not m.is_solid(x, y + h, z) and m.name(x, y + h, z) not in ("water", *burns)
    in_gate = any(b[0] - .8 < x + .5 < b[0] + b[3] + 1.8 and b[1] - 2 < y < b[1] + b[4] + 1 and b[2] - .8 < z + .5 < b[2] + b[5] + 1.8 for b, _ in boxes.values())
    return m.inside(x, y - 1, z) and free(0) and free(1) and m.is_solid(x, y - 1, z) and m.name(x, y - 1, z) not in burns and not in_gate


def safe_place(m, at, boxes: dict, seen=None) -> tuple[int, int, int] | None:
    """`at` itself when a player can stand there, or else the nearest such place, first of all one with a way to the arrival point."""
    x, y, z = at
    near = sorted(((x + i, y + h, z + k) for i in range(-6, 7) for k in range(-6, 7) for h in range(-4, 5)), key=lambda p: (math.dist(p, at), p))
    good = [p for p in near if stands(m, p, boxes)] if not stands(m, at, boxes) else [at]
    walk = [p for p in good if seen is not None and seen[p[1], p[2] - m.z0, p[0] - m.x0]]
    return next(iter(walk or good), None)


def draw_plan(project: Project, plan, out: Path) -> list[str] | None:
    """The drawing of the plan in spawn.py and what its rules say; None for a map without a plan (projects made earlier, own scripts)."""
    import map_plan
    if not isinstance(plan, map_plan.Plan):
        return None
    map_plan.draw(plan, title=f"{project.ns}: {plan.layout}").save(out)
    return map_plan.check(plan)


def build_map(project: Project, out: Path) -> dict:
    import numpy as np
    m, module = run_map(project)
    clickable = mckit_figures.dress(project, m)
    spawn = m.marks["spawn"]
    at = tuple(int(round(v)) for v in spawn)
    m.save_schem(out / "spawn.schem", anchor=at)
    dy = world_height(m)
    if m.h + dy < 0 or m.h > 384:
        raise Stop(f"The map is {m.h} blocks high; a world has room for 384.", "Lower the height in Map(width, height, depth).")
    m.save_regions(out / "region", 0, dy, 0, -64, 320)
    data = out / "datapack" / "data" / project.ns / "function" / "map"
    data.mkdir(parents=True)
    figures = data / "figures.mcfunction"
    m.save_entities(figures, at, f"{project.ns}_map", "People, animals and floating texts of the map. Run it at the arrival point; running it again replaces them")
    figures.write_bytes(figures.read_bytes().replace(b"\r\n", b"\n"))
    marks = {slug(k): (float(x), float(y) + dy, float(z)) for k, (x, y, z) in m.marks.items()}
    (data / "go").mkdir()
    place = lambda v: f"{math.floor(v[0]) + 0.5:g} {v[1]:g} {math.floor(v[2]) + 0.5:g}"
    for name, spot in marks.items():
        (data / "go" / f"{name}.mcfunction").write_text(f"execute in minecraft:overworld run tp @s {place(spot)}\n", encoding="utf-8", newline="\n")
    x, y, z = at[0], at[1] + dy, at[2]
    box, hour = f"{m.x0} {m.z0} {m.x0 + m.w - 1} {m.z0 + m.d - 1}", map_time(project, module)
    more = "".join(f"execute positioned {x} {y} {z} run function {name}\n" for name in after_setup(m, module))
    lines = [f"# Once, in the world made of the map files: arrival point, rules, figures.", f"setworldspawn {x} {y} {z} {float(getattr(module, 'SPAWN_YAW', 180)):g} 0", "gamerule respawn_radius 0", *(["gamerule advance_time false", f"time set {hour}"] if hour is not None else []), f"forceload add {box}", f"schedule function {project.ns}:map/setup_figures 5s"]
    (data / "setup.mcfunction").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (data / "setup_figures.mcfunction").write_text(f"# Waits until the ground is there, then places the figures and lets the area sleep again.\nexecute unless loaded {x} {y} {z} run return run schedule function {project.ns}:map/setup_figures 2s\nexecute positioned {x} {y} {z} run function {project.ns}:map/figures\n{more}forceload remove {box}\n# Only this one chunk stays awake: without it the game puts new and respawned players in adventure mode at the bottom of the world.\nforceload add {x} {z}\n", encoding="utf-8", newline="\n")
    # The game puts new and respawned players on the HIGHEST block of the column: on a dome or a cave roof. In adventure mode, while
    # the arrival point is not loaded (nobody near for eleven seconds), it puts them at the very bottom, below the map. For the first
    # ticks after a join or a death (statistic time_since_death) everybody above or below the arrival point is set down on it.
    yaw = float(getattr(module, "SPAWN_YAW", 180))
    column = (m.gx == at[0]) & (m.gz == at[2])
    roof = np.nonzero(m.a[:, column][:, 0])[0].max() + 1 + dy
    (data / "arrive.mcfunction").write_text(f"# Moves whoever runs it to the arrival point, from the roof above it or from the bottom of the world below it. Beds and other places are left alone.\nexecute if entity @s[x={x},y={y + 2},z={z},dx=0,dy=400,dz=0] run tp @s {x}.5 {y} {z}.5 {yaw:g} 0\nexecute if entity @s[x={x},y=-128,z={z},dx=0,dy={y + 126},dz=0] run tp @s {x}.5 {y} {z}.5 {yaw:g} 0\n", encoding="utf-8", newline="\n")
    (data / "arrive_watch.mcfunction").write_text(f"execute as @a[scores={{{project.ns}.arrived=1..5}}] at @s run function {project.ns}:map/arrive\n", encoding="utf-8", newline="\n")
    (data / "arrive_load.mcfunction").write_text(f"scoreboard objectives add {project.ns}.arrived minecraft.custom:minecraft.time_since_death\n", encoding="utf-8", newline="\n")
    tags = out / "datapack" / "data" / "minecraft" / "tags" / "function"
    for tag, name in (("load", "arrive_load"), ("tick", "arrive_watch")):
        write_json(tags / f"{tag}.json", {"values": [f"{project.ns}:map/{name}"]})
    reached, spots = m.walkable(at, m.marks), free_places(m, at)
    gates, arrivals = gate_places(m, at, yaw, dy)
    stats = m.stats()
    rules = draw_plan(project, getattr(module, "PLAN", None), out / "plan.png") or []
    return {"summary": f"{m.w} x {m.h} x {m.d}, {len(marks)} places" + (f", {len(m.entities)} figures" if m.entities else ""), "notes": [f"plan: {text}" for text in rules], "plan": rules, "time": hour, "dy": dy, "spawn": [x, y, z], "yaw": yaw, "roof": int(roof), "npcs": clickable, "touch": [[*spot, *front] for spot, front in signs_to_touch(m, dy)], "spots": [[x + .5, y + dy, z + .5] for x, y, z in spots], "marks": marks, "gates": gates, "arrivals": arrivals, "problems": m.problems(), "unreachable": [k for k, ok in reached.items() if not ok],
            "views": list(getattr(module, "VIEWS", ["25:22", "205:30", "!spawn", "top"])), "sky": getattr(module, "SKY", "#BED4E8"), "tint": getattr(module, "TINT", None) or {}, "outside": m.outside, "stats": {k: v for k, v in stats.items() if isinstance(v, (int, float, str))}}


# ---------------------------------------------------------------- plugin
def java_libraries(minecraft: str) -> Path | None:
    """The API jars that a prepared Paper of this version unpacked, newest first. Code for one version must not be compiled against another one."""
    found = [p for p in cache().glob(f"paper-{minecraft}-*/libraries") if (p.parent / "ready").is_file()]
    own = [p for p in cache().glob("paper-own-*/libraries") if (p.parent / "ready").is_file() and (told := mc_versions.of_jar(p.parent / "paper.jar")) and told["version"] == minecraft]
    return max([*found, *own], key=lambda p: ((p.parent / "ready").stat().st_mtime, p.parent.name), default=None)


def build_plugin(project: Project, out: Path) -> dict:
    given = project.config.get("plugin_jar")
    if given:
        jar = (project.root / given).resolve()
        if not jar.is_file():
            raise Stop(f'mckit.json names "plugin_jar": {given!r}, but that file does not exist.', "Build the plugin with Gradle first, or correct the path.")
        shutil.copyfile(jar, out / jar.name)
        return {"summary": f"{jar.name} (your own build)", "notes": [], "jar": jar.name}
    folder = project.source("plugin").parent
    sources = files_in(folder / "src" / "main" / "java")
    name = re.search(r"^name:\s*[\"']?([A-Za-z0-9_.-]+)", project.source("plugin").read_text(encoding="utf-8"), re.M)
    if not name or not sources:
        raise Stop(f"{folder} has no {'name in plugin.yml' if sources else 'Java files in src/main/java'}.", 'Add it, or point "plugin_jar" in mckit.json at a jar that Gradle built.')
    need = mckit_version.java(mckit_version.of(project))               # javac reads the classes of Paper only when it is as new as they are
    libraries, (javac, version) = java_libraries(mckit_version.of(project)), mckit_version.java_tool("javac", need)
    if not libraries:
        return {"summary": "not compiled yet", "waiting": f"The plugin needs Paper to compile against. It is fetched by: {command('try --accept-eula')}", "notes": []}
    if not javac or version < need:
        return {"summary": "not compiled yet", "waiting": f"The plugin needs a Java {need} JDK (javac {'is version ' + str(version) if javac else 'was not found'}). Get it with: {command('prepare --java')}", "notes": []}
    with tempfile.TemporaryDirectory(prefix="mckit-") as temp:
        run = subprocess.run([javac, "-proc:none", "-nowarn", "--release", "21", "-encoding", "UTF-8", "-cp", os.pathsep.join(str(p) for p in sorted(libraries.rglob("*.jar"))), "-d", temp, *map(str, sources)], capture_output=True, text=True)
        if run.returncode:
            first = next((line for line in run.stderr.splitlines() if ": error:" in line), run.stderr[-600:])
            raise Stop(f"The plugin does not compile: {first}", "Correct that line. A plugin that needs other libraries is built with Gradle; then set \"plugin_jar\" in mckit.json.")
        files = {f.relative_to(temp).as_posix(): f.read_bytes() for f in files_in(Path(temp))}
    for f in [folder / "plugin.yml", folder / "config.yml", *files_in(folder / "src" / "main" / "resources")]:
        if f.is_file():
            files[f.name if f.parent == folder else f.relative_to(folder / "src" / "main" / "resources").as_posix()] = f.read_bytes()
    write_zip(out / f"{name[1]}.jar", files)
    return {"summary": f"{name[1]}.jar", "notes": [], "jar": f"{name[1]}.jar"}


MAP_ICONS = (("shop", "shop"), ("market", "shop"), ("cho", "shop"), ("inn", "food"), ("tavern", "food"), ("portal", "portal"), ("cong", "portal"), ("crate", "crate"), ("arena", "skull"), ("boss", "skull"), ("ruin", "skull"),
             ("cave", "cave"), ("dock", "boat"), ("harbour", "boat"), ("landmark", "tower"), ("temple", "tower"), ("pagoda", "tower"), ("npc", "quest"), ("garden", "tree"), ("tree", "tree"))


def map_places(project: Project, marks: dict) -> list[dict]:
    """The places players know: what the menu teleports to, with the words of its buttons. Without such buttons the marks of the map."""
    from hud_map import ICONS
    path, named = project.source("dialog"), {}

    def look(node):
        if isinstance(node, dict):
            run = (node.get("click") or {}).get("run", "") if isinstance(node.get("click"), dict) else ""
            if ":map/go/" in run and node.get("label"):
                named.setdefault(run.split(":map/go/", 1)[1].split()[0], project.text(node["label"]))
        for value in node.values() if isinstance(node, dict) else node if isinstance(node, list) else ():
            look(value)
    if "dialog" in project.parts and path.is_file():
        look(project.fill(read_json(path, "The dialog description")).get("pages", {}))
    named = {k: v for k, v in named.items() if k in marks and k != "spawn"}
    if not named:                                                       # whole buildings only, not every room of them
        whole = [k for k in marks if k != "spawn" and not any(k.startswith(other + "_") for other in marks if other != k)]
        named = {k: k.replace("_", " ").capitalize() for k in whole[:8]}
    icon = lambda k: next((i for word, i in MAP_ICONS if word in k.split("_") and i in ICONS), "star")
    colours = ("gold", "red", "teal", "violet", "green", "blue", "pink", "paper")
    return [{"id": k, "name": v, "icon": icon(k), "color": colours[i % len(colours)], "at": [round(c, 1) for c in marks[k]]} for i, (k, v) in enumerate(named.items())]


def build_minimap(project: Project, out: Path, results: dict) -> dict:
    """Minimap, world map and guide marks of this very map. "minimap": true, or an object with fields of hud_map.py to change."""
    import hud_map
    if "map" not in results:
        raise Stop('mckit.json has "minimap", but this project has no map.', f"Add one with {command('add map')}, or take that line out.")
    info, own = results["map"], project.config["minimap"] if isinstance(project.config["minimap"], dict) else {}
    vi = project.languages[0] == "vi"
    place = {"id": "spawn", "map": str(project.root / "build" / "map" / "spawn.schem"), "origin": [0, info["dy"], 0], "title": project.name, "spawn": info["spawn"], "void": info["sky"], "tint": info["tint"]}
    if place["tint"] == {}:
        del place["tint"]
    spec = {"namespace": addition_name(project, "minimap"), "places": map_places(project, info["marks"]), **own, "maps": [{**place, **(own.get("maps") or [{}])[0]}]}
    if vi:
        spec["about"] = {"title": "Bản đồ", "world": "Bản đồ lớn", "zoom": "Phóng to", "spin": "Xoay theo mình", "hide": "Bật/tắt bản đồ nhỏ", "stop": "Dừng chỉ đường", **own.get("about", {})}
    try:
        hud_map.build(spec, out / "resourcepack", out / "datapack", daylight=mckit_version.of(project) != "1.21.11")      # newer games do not tell the drawing the hour
    except (ValueError, OSError, TypeError, KeyError) as e:
        raise Stop(f"The minimap could not be built: {e}", 'Correct "minimap" in mckit.json; true alone takes everything from the map. Fields: references/minimap-waypoints-wardrobe.md') from None
    return {"summary": f"{len(spec['places'])} places: " + ", ".join(p["name"] if "name" in p else p["id"] for p in spec["places"]), "notes": [], "namespace": spec["namespace"]}


WARDROBE_VI = {"title": "Tủ đồ", "clothes": "Trang phục", "random": "Ngẫu nhiên", "swap": "Đổi hai màu", "armour": "Mặc ngoài giáp: bật/tắt", "off": "Cởi hết", "done": "Xong", "turn": "Xoay người", "skin": "Da", "eyes": "Mắt", "hair": "Tóc", "hat": "Mũ", "top": "Áo", "bottom": "Quần",
               "shoes": "Giày", "own": "Giữ da của mình", "none": "Không", "bald": "Không tóc", "bare": "Để trần"}


def build_wardrobe(project: Project, out: Path, results: dict) -> dict:
    """Clothes for players. "wardrobe": true, or an object with fields of wardrobe_kit.py."""
    import wardrobe_kit
    own = project.config["wardrobe"] if isinstance(project.config["wardrobe"], dict) else {}
    spec = {"namespace": addition_name(project, "wardrobe"), **own, "words": {**(WARDROBE_VI if project.languages[0] == "vi" else {}), **own.get("words", {})}}
    try:
        wardrobe_kit.build(spec, out / "resourcepack", out / "datapack")
    except (ValueError, OSError, TypeError, KeyError) as e:
        raise Stop(f"The wardrobe could not be built: {e}", 'Correct "wardrobe" in mckit.json; true alone is enough. Fields: references/minimap-waypoints-wardrobe.md') from None
    return {"summary": f"/trigger {spec['namespace']}.do set 9 opens it", "notes": [], "namespace": spec["namespace"]}


def build_quests(project: Project, out: Path) -> dict:
    quests = mckit_quests.load(project)
    return {"summary": f"{len(quests)} quests: " + ", ".join(q["id"] for q in quests), "notes": [], "quests": quests}


BUILDERS = {"pack": build_pack, "dialog": build_dialog, "quests": build_quests, "shader": build_shader, "map": build_map, "plugin": build_plugin}
ADDED = {"minimap": build_minimap, "wardrobe": build_wardrobe}


# ---------------------------------------------------------------- joining
def write_zip(target: Path, files: dict[str, bytes]) -> str:
    """Same files, same bytes, on every system. Returns the SHA-1."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, (2025, 12, 9, 0, 0, 0))
            info.compress_type, info.create_system, info.external_attr = zipfile.ZIP_DEFLATED, 3, 0o644 << 16
            z.writestr(info, files[name])
    return hashlib.sha1(target.read_bytes()).hexdigest()


def tree(folder: Path) -> dict[str, bytes]:
    return {f.relative_to(folder).as_posix(): f.read_bytes() for f in files_in(folder)}


def join_data(parts: list[tuple[str, dict[str, bytes]]]) -> dict[str, bytes]:
    """One data pack. Tags are added up like the game does; two versions of any other file stop the build."""
    out, owner = {}, {}
    for who, files in parts:
        for path, body in files.items():
            if not path.startswith("data/"):                              # each part has its own pack.mcmeta, icon and notes
                continue
            if path in out and out[path] != body:
                if "/tags/" not in path:
                    raise Stop(f"{owner[path]} and {who} both contain {path}, with different content.", f"Rename one of them; files of your own are in extra/.")
                old, new = json.loads(out[path]), json.loads(body)
                old["values"] += [v for v in new["values"] if v not in old["values"]]
                body = (json.dumps(old, ensure_ascii=False, indent=1) + "\n").encode()
            out[path] = body
            owner.setdefault(path, who)
    return out


def without_overlays(files: dict[str, bytes], who: str, version: str = MINECRAFT) -> dict[str, bytes]:
    """A pack as one version sees it: the overlay folders whose range fits lie on top of the base, the last one uppermost."""
    if "pack.mcmeta" not in files:
        return files
    try:
        entries = (json.loads(files["pack.mcmeta"].decode("utf-8-sig")).get("overlays") or {}).get("entries", [])
    except (ValueError, AttributeError) as e:
        raise Stop(f"pack.mcmeta in {who} cannot be read: {e}", "Copy the pack again, or repair that file.") from None

    def edge(value, last: int) -> tuple[int, int]:
        return (value, last) if isinstance(value, int) else (int(value[0]), int(value[1]) if len(value) > 1 else last)
    out = dict(files)
    for entry in entries:
        name, old = str(entry.get("directory", "")), entry.get("formats")
        inside = {k[len(name) + 1:]: v for k, v in files.items() if name and k.startswith(name + "/")}
        for k in inside:
            out.pop(f"{name}/{k}", None)
        try:
            if "min_format" in entry:
                low, high = edge(entry["min_format"], 0), edge(entry.get("max_format", entry["min_format"]), 10**9)
            else:
                pair = [old, old] if isinstance(old, int) else [old["min_inclusive"], old["max_inclusive"]] if isinstance(old, dict) else old
                low, high = (pair[0], 0), (pair[1], 10**9)
        except (TypeError, KeyError, IndexError, ValueError):
            raise Stop(f"The overlay {name!r} in {who} does not say for which versions it is.", "Repair pack.mcmeta of that pack: min_format and max_format.") from None
        for side, kind in (("assets/", "resource"), ("data/", "data")):
            if low <= tuple(mc_versions.release(version)[kind]) <= high:
                out |= {k: v for k, v in inside.items() if k.startswith(side)}
    return out


def only_newer(files: dict[str, bytes]) -> bool:
    """A pack that says it is not for 1.21.11: it stays as it is, because the translation begins there."""
    try:
        low, _ = mc_versions.formats(json.loads(files["pack.mcmeta"].decode("utf-8-sig")))
    except (KeyError, ValueError):
        return False
    return low > mc_versions.release(MINECRAFT)["resource" if any(n.startswith("assets/") for n in files) else "data"]


def lay_over(files: dict[str, bytes], kind: str, newer: list[tuple[str, dict[str, bytes]]], version: str) -> dict[str, bytes]:
    """Packs in extra/ that only newer versions can read, on top of the finished pack: as overlays with the range they name themselves."""
    if not newer:
        return files
    side, meta, out = {"resource": "assets/", "data": "data/"}[kind], json.loads(files["pack.mcmeta"]), dict(files)
    for number, (who, pack) in enumerate(newer, 1):
        inside = {k: v for k, v in without_overlays(pack, who, version).items() if k.startswith(side)}
        if not inside:
            continue
        now, folder = without_overlays(out, "the finished pack", version), f"own_{number}"
        for path, body in inside.items():
            out[f"{folder}/{path}"] = body if now.get(path, body) == body else both(path, now[path], body, who)
        (low, _), (high, small) = mc_versions.formats(json.loads(pack["pack.mcmeta"].decode("utf-8-sig")))
        here = mc_versions.release(version)[kind]
        entry = {"directory": folder, "min_format": max([low, 0], here), "max_format": high if small > 1000 else [high, small]}
        meta.setdefault("overlays", {}).setdefault("entries", []).append(entry)
    out["pack.mcmeta"] = (json.dumps(meta, ensure_ascii=False, indent=1) + "\n").encode()
    return out


def both(path: str, old: bytes, new: bytes, who: str) -> bytes:
    """Two packs with the same file. Lists of the game are added up; of anything else there can be only one."""
    try:
        a, b = json.loads(old), json.loads(new)
        if "/tags/" in path:
            b["values"] = [*a["values"], *(v for v in b["values"] if v not in a["values"])]
        elif "/lang/" in path or path.endswith("/sounds.json"):
            b = {**a, **b}
        elif "/atlases/" in path:
            b["sources"] = [*a["sources"], *(v for v in b["sources"] if v not in a["sources"])]
        elif "/font/" in path:
            b["providers"] = [*b["providers"], *(v for v in a["providers"] if v not in b["providers"])]
        else:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise Stop(f"The project and {who} both contain {path}, with different content.", "Rename one of them, or leave that pack out of extra/.") from None
    return (json.dumps(b, ensure_ascii=False, indent=1) + "\n").encode()


def foreign_shaders(parts: list[tuple[str, dict[str, bytes]]]) -> dict[str, tuple[str, bytes]]:
    """Core shaders of other people's packs: {path: (pack, content)}. Packs made with this kit are composed again elsewhere."""
    import core_shader_kit as s
    out: dict[str, tuple[str, bytes]] = {}
    for who, files in parts:
        own = set(json.loads(files[s.MANIFEST])["files"]) if s.MANIFEST in files else set()
        for path, body in files.items():
            if path.startswith(s.CORE) and path not in own:
                if path in out and out[path][1] != body:
                    raise Stop(f"{out[path][0]} and {who} both change the shader {path.removeprefix(s.CORE)}; the game can load only one.", "Leave one of the two packs out of extra/.")
                out[path] = (who, body)
    return out


def extras(project: Project) -> list[tuple[str, dict[str, bytes]]]:
    """Files by hand and finished packs of other people in extra/: folders or zips with assets/, data/ or both."""
    out = []
    folder = project.root / "extra"
    items = [f for f in sorted(folder.iterdir()) if f.name != "plugins"] if folder.is_dir() else []
    for item in [*items, *(p for name in PLUGIN_PACKS if (p := folder / "plugins" / name).is_file())]:
        if item.suffix.lower() == ".jar":
            raise Stop(f"{item.relative_to(project.root).as_posix()} is a plugin; here it would be forgotten.", "Move it into extra/plugins/. Folders with settings of plugins belong there too.")
        if item.name.startswith(".") or item.is_file() and item.suffix.lower() not in (".zip",):
            continue
        if item.is_dir():
            if (item / "hud-map-source.json").is_file():                     # a minimap built by hand follows the map
                import hud_map
                hud_map.refresh(item)
            files = tree(item)
        else:
            try:
                with zipfile.ZipFile(item) as z:
                    files = {n: z.read(n) for n in z.namelist() if not n.endswith("/") and ".." not in Path(n).parts and not n.startswith(("/", "\\"))}
            except (zipfile.BadZipFile, OSError) as e:
                raise Stop(f"{item} cannot be read: {e}", "Copy the file again, or remove it from extra/.") from None
        who = item.relative_to(project.root).as_posix()
        if mckit_version.of(project) == MINECRAFT or not only_newer(files):
            files = without_overlays(files, who)
        if not any(n.startswith(("assets/", "data/")) for n in files):
            raise Stop(f"{item} contains neither assets/ nor data/ at its top.", "Use a folder or zip whose first level is assets/ or data/, like a normal pack.")
        out.append((who, files))
    return out


def extra_plugins(project: Project) -> dict[str, bytes]:
    """Finished plugins in extra/plugins: jars and the folders with their settings, as they belong into plugins/ of a server."""
    folder = project.root / "extra" / "plugins"
    return {k: v for k, v in tree(folder).items() if k not in PLUGIN_PACKS}


def uses_mana(project: Project) -> bool:
    """Does the HUD of this project show the score mana? New projects have that bar only when the wish names mana."""
    path = project.source("pack")
    return path.is_file() and f"{project.ns}.mana" in path.read_text(encoding="utf-8")


def signs_to_touch(m, dy: int) -> list[tuple]:
    """Signs of the map that do something when they are touched: ((x, y, z) in the world, (step to the front in x and z))."""
    fronts = {"east": (1, 0), "west": (-1, 0), "south": (0, 1), "north": (0, -1)}
    out = []
    for (x, y, z), data in sorted(m.data.items()):
        if "click_event" in json.dumps(data.get("front_text", {}), default=str) and (found := re.search(r"facing=(\w+)", m.get(x, y, z))):
            out.append(((x, y + dy, z), fronts[found[1]]))
    return out


def beside_arrival(info: dict) -> str:
    """The name of a figure that opens a page and stands within eight steps of the arrival, "" when there is none."""
    marks = info.get("marks") or {}
    near = [(math.dist(marks["spawn"], at), name) for name in info.get("npcs") or [] if "spawn" in marks and (at := marks.get(f"npc_{slug(name)}"))]
    return min(near)[1] if near and min(near)[0] <= 8 else ""


def welcome(project: Project, results: dict, final: Path, gates: list[dict]) -> tuple[dict[str, bytes], dict[str, str]]:
    """The small functions that connect the parts: first arrival, the menu command, a test kit, one function per effect.
    Returns (data pack files, language keys with their texts)."""
    import core_shader_kit as s
    ns, parts, conf = project.ns, results, project.config.get("welcome", {})
    text = lambda key, en: {"translate": f"{ns}.{key}", "fallback": en}
    words = {"start.menu": {"en": "[ Open the menu ]", "vi": "[ Mở menu ]"}, "start.hint": {"en": "Or type /trigger " + ns + ".menu at any time.", "vi": "Hoặc gõ /trigger " + ns + ".menu bất cứ lúc nào."}, "shop.poor": {"en": "Not enough coins", "vi": "Không đủ xu"}}
    f: dict[str, list[str]] = {}
    load, first = [], []
    kit = s.Kit(final) if (final / s.MANIFEST).is_file() else None
    if "pack" in parts:
        load += [f"scoreboard objectives add {ns}.coins dummy", f"scoreboard objectives add {ns}.bought dummy"]
        first.append(f"scoreboard players set @s {ns}.coins 250")
        if uses_mana(project):
            load.append(f"scoreboard objectives add {ns}.mana dummy")
            first.append(f"scoreboard players set @s {ns}.mana 100")
        made = parts["pack"]
        dressed = [f"function {ns}:wear/{n}" for n in made["wear"][:1]]
        if dressed and (final / "assets/mck/equipment/wardrobe_chest.json").is_file():      # worn armour would hide the clothes of the wardrobe
            wear = project.root / "build" / "pack" / "datapack" / "data" / ns / "function" / "wear" / f"{made['wear'][0]}.mcfunction"
            items = re.findall(r"^item replace entity @s armor\.\w+ with (.+)$", wear.read_text(encoding="utf-8"), re.M) if wear.is_file() else []
            dressed = [f"give @s {item}" for item in items]
        sold = {str(g.get("item")) for g in read_json(project.source("pack"), "The pack description").get("menus", {}).get("shop", {}).get("goods", []) if isinstance(g, dict)}
        hidden = {q["what"] for q in parts.get("quests", {}).get("quests", []) if q["kind"] == "find"} - sold      # in the bag it would look as if it was found
        f["start/kit"] = ["# One of everything, for testing.", *dressed, *(f"function {ns}:give/{n}" for n in made["weapons"] + made["animated"] if n not in hidden)]
        if made["hud"]:
            first.append(f"function {ns}:hud/show")
    if "dialog" in parts:
        page, many = parts["dialog"]["pages"][0], len(parts["dialog"]["languages"]) > 1
        load += [f"scoreboard objectives add {ns}.menu trigger", f"function {ns}:start/loop"]
        f["start/loop"] = [f"schedule function {ns}:start/loop 5t replace", f"scoreboard players enable @a {ns}.menu", f"execute as @a[scores={{{ns}.menu=1..}}] at @s run function {ns}:start/chosen"]
        f["start/chosen"] = [*([f"execute if score @s {ns}.menu matches 5 run scoreboard players set @s {ns}.menu 0", f"execute if score @s {ns}.menu matches 0 run return run function {ns}:ui/open {{page:\"quests\"}}"] if "quests" in parts else []), *(f"execute if score @s {ns}.menu matches {10 + i} run scoreboard players set @s {parts['dialog']['language_score']} {i}" for i in range(1, len(parts["dialog"]["languages"]) + 1) if many), f"scoreboard players set @s {ns}.menu 0", f"function {ns}:start/menu"]
        f["start/menu"] = [f'function {ns}:ui/open {{page:"{page}"}}']
    if "quests" in parts:
        f.update(mckit_quests.functions(project, parts["quests"]["quests"], parts.get("map"), parts.get("pack")))
        words.update(mckit_quests.words(project, parts["quests"]["quests"]))
        load.append(f"function {ns}:quest/load")
    gate_part, gate_words = gate_files(project, gates) if gates else ({}, {})
    if gates:
        load.append(f"function {ns}:gate/load")
        words.update(gate_words)
    if conf is not False:
        conf = conf or {}
        title = conf.get("title", project.name)
        title = {"text": title} if isinstance(title, str) else text("start.title", project.text(title))
        if isinstance(conf.get("title"), dict):
            words["start.title"] = conf["title"]
        effect, overlay = conf.get("effect", "none"), conf.get("overlay")
        if kit and "text_effects" in kit.m["features"] and isinstance(conf.get("title", project.name), str):
            if effect not in s.EFFECTS:
                raise Stop(f'welcome.effect {effect!r} in mckit.json is unknown.', f"Use one of: {', '.join(s.EFFECTS)}.")
            tint = "theme_glow" if "theme_glow" in kit.palette else "gold"
            title = kit.text(title["text"], effect, tint, where="title") if effect != "none" else {**title, "color": project.colour("glow")}
        else:
            title["color"] = project.colour("glow")
        if overlay and kit and "overlays" in kit.m["features"]:
            if overlay not in s.OVERLAYS:
                raise Stop(f'welcome.overlay {overlay!r} in mckit.json is unknown.', f"Use one of: {', '.join(s.OVERLAYS)}, or null.")
            glyph = kit.overlay(overlay, 0.45, color=project.colour("deep") if overlay in s.COLOR_OVERLAYS else None, plain="")
            title = {"text": "", "extra": [glyph, title]}
        sub = conf.get("subtitle", "")
        if isinstance(sub, dict):
            words["start.subtitle"], sub = sub, text("start.subtitle", project.text(sub))
        first += ["title @s times 20 60 30", f"title @s subtitle {s.snbt({**(sub if isinstance(sub, dict) else {'text': sub}), 'color': project.colour('page', 4)})}", f"title @s title {s.snbt(title)}"]
        if "dialog" in parts:
            button = {**text("start.menu", "[ Open the menu ]"), "color": project.colour("glow"), "bold": True, "click_event": {"action": "run_command", "command": f"trigger {ns}.menu"}}
            line = [button, " ", {**text("start.hint", words["start.hint"]["en"]), "color": "gray"}]
            names = {"en": "English", "vi": "Tiếng Việt", "de": "Deutsch", "fr": "Français", "es": "Español", "pt": "Português", "pl": "Polski", "ru": "Русский", "zh": "中文", "ja": "日本語", "ko": "한국어"}
            if guide := beside_arrival(parts.get("map", {})):                 # no key, no command and no line of the chat to press: a phone has a finger
                words["start.touch"] = {"en": f"On a phone: touch {guide} beside you, or the board.", "vi": f"Chơi bằng điện thoại: chạm vào {guide} ở ngay bên cạnh, hoặc chạm tấm bảng."} if parts["map"].get("touch") else {"en": f"On a phone: touch {guide} beside you.", "vi": f"Chơi bằng điện thoại: chạm vào {guide} ở ngay bên cạnh."}
                line += ["\n", {**text("start.touch", words["start.touch"]["en"]), "color": "gray"}]
            first.append("tellraw @s " + s.snbt(line))
            if len(parts["dialog"]["languages"]) > 1:
                first.append("tellraw @s " + s.snbt([x for i, code in enumerate(parts["dialog"]["languages"], 1) for x in ({"text": f"[ {names.get(code, code)} ]", "color": project.colour("page", 4), "click_event": {"action": "run_command", "command": f"trigger {ns}.menu set {10 + i}"}}, " ")]))
    if "minimap" in parts:
        first = [*(first if conf is not False else []), f"function {parts['minimap']['namespace']}:show"]
    if conf is not False or "minimap" in parts:
        f["start/first"] = ["# Runs once for every player, through the hidden advancement start/join.", *first]
    if kit:                                                             # /function NS:effect/<name>, with the second step where one is needed
        for what, line in kit.commands():
            kind, _, name = what.partition(" ")
            if kind in ("hud", "bar", "dial", "image", "minimap") or what.startswith("world map"):
                continue
            play, name = name.endswith(" play"), slug(name.removesuffix(" times").removesuffix(" play"))
            key = f"effect/{kind}_{name}"
            if play:
                f[key].append(f"schedule function {ns}:{key}_play 3t")
                f[key + "_play"] = ["execute as @e[type=text_display,tag=mck_fx] run " + line.replace("@n[type=text_display,tag=mck_fx]", "@s"), f"schedule function {ns}:effect/clear 4s"]
                f["effect/clear"] = ["kill @e[type=text_display,tag=mck_fx]"]
            elif kind == "waypoint":                                     # for a look only: it belongs to nobody and would stay for ever
                f[key] = [line.replace("mck_way", "mck_fx"), f"schedule function {ns}:effect/clear 10s"]
                f["effect/clear"] = ["kill @e[type=text_display,tag=mck_fx]"]
            else:
                f.setdefault(key, []).append(line)
    npcs = mckit_figures.click_files(project, parts.get("map", {}).get("npcs", []))
    if npcs:
        load.append(f"scoreboard objectives add {ns}.figure dummy")
        words.update(mckit_figures.COMPLAINTS)
    out = {f"data/{ns}/function/{k}.mcfunction": ("\n".join(v) + "\n").encode() for k, v in f.items()} | npcs | gate_part
    if load:
        out[f"data/{ns}/function/start/load.mcfunction"] = ("\n".join(load) + "\n").encode()
        out["data/minecraft/tags/function/load.json"] = (json.dumps({"values": [f"{ns}:start/load"]}) + "\n").encode()
    if "start/first" in f:
        out[f"data/{ns}/advancement/start/join.json"] = (json.dumps({"criteria": {"here": {"trigger": "minecraft:tick"}}, "rewards": {"function": f"{ns}:start/first"}}, indent=1) + "\n").encode()
    return out, {f"{ns}.{k}": v for k, v in words.items()}


# ---------------------------------------------------------------- the gates to other places
DIMENSIONS = {"overworld": "minecraft:overworld", "nether": "minecraft:the_nether", "end": "minecraft:the_end"}      # short names people write
WHERE = 'a place of the map, "100 64 -20", "the_nether 0 80 0" or "server:NAME"'
number = lambda v: f"{v:.3f}".rstrip("0") + "0" * float(v).is_integer()      # 100 without a point would mean the middle of the block
NUMBER = r"-?\d+(?:\.\d+)?"


def gate_targets(project: Project, info: dict | None) -> list[dict]:
    """What every gate of the map does: "gates": {"LABEL": "target"} in mckit.json. A gate without a target has the kind "open"."""
    wishes, found = project.config.get("gates") or {}, (info or {}).get("gates", [])
    if not isinstance(wishes, dict):
        raise Stop('"gates" in mckit.json must be an object in curly braces.', 'Write it like "gates": {"Survival": "landmark"}.')
    known = {name: g for g in found for name in (g["id"], g["mark"])}
    named = {}
    for label, target in wishes.items():
        gate = known.get(slug(str(label)))
        if not gate:
            raise Stop(f'"gates" in mckit.json names {label!r}, but the map has no such gate.', f"Its gates are: {', '.join(g['label'] for g in found)}." if found else "This project has no gates; take that line out, or place one with d.portal_gate in map/spawn.py.")
        if gate["id"] in named:
            raise Stop(f'"gates" in mckit.json names the gate {gate["label"]!r} twice.', "Keep one of the two lines.")
        named[gate["id"]] = target
    return mckit_land.land_gates(project, [{**{k: g[k] for k in ("id", "label", "box", "block")}, **gate_target(project, info, g, named.get(g["id"]), known)} for g in found])


def gate_target(project: Project, info: dict, gate: dict, target, known: dict) -> dict:
    if target in (None, "", []):
        return {"kind": "open", "target": ""}
    numbers = isinstance(target, list) and 3 <= len(target) <= 5 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in target)
    text = " ".join(map(str, target)) if numbers else target.strip() if isinstance(target, str) else ""
    wrong = lambda why, do=None: Stop(f'The gate {gate["label"]!r} leads to {target!r}: {why}.', do or f'Correct "gates" in mckit.json: {WHERE}.')
    if mckit_land.wanted(project) and mckit_land.is_land(text) and slug(text) not in info["marks"]:
        return mckit_land.target()
    server = re.fullmatch(r"server:\s*([A-Za-z0-9_.-]{1,64})", text)
    if server:
        return {"kind": "server", "target": f"the server {server[1]}", "server": server[1]}
    spot = re.fullmatch(rf"(?:([a-z0-9_.-]+(?::[a-z0-9_./-]+)?)[\s,]+)??({NUMBER})[\s,]+({NUMBER})[\s,]+({NUMBER})(?:[\s,]+({NUMBER}))?(?:[\s,]+({NUMBER}))?", text.lower())
    if spot:
        world = DIMENSIONS.get(spot[1], spot[1] if ":" in (spot[1] or "") else f"minecraft:{spot[1]}") if spot[1] else "minecraft:overworld"
        x, y, z = (float(v) + (.5 if i != 2 and "." not in v else 0) for i, v in enumerate(spot.group(2, 3, 4), 1))
        yaw, pitch = (float(v) if v else None for v in spot.group(5, 6))
        if max(abs(x), abs(z)) > 29_999_000 or not -2032 <= y <= 2031 or abs(yaw or 0) > 360 or abs(pitch or 0) > 90:
            raise wrong("these numbers are outside the world", "Write x y z, and if you like the direction to look in: from -180 to 180, then up and down from -90 to 90.")
        out = {"kind": "far", "target": f"{world.removeprefix('minecraft:') + ' ' if world != 'minecraft:overworld' else ''}{' '.join(spot.group(2, 3, 4))}", "world": world, "at": [x, y, z], "yaw": yaw, "pitch": pitch}
        return on_the_map(project, info, out, wrong) if world == "minecraft:overworld" else out
    name = slug(text)
    name = known[name]["mark"] if name in known and name not in info["marks"] else name
    if name not in info["marks"]:
        raise wrong("the map has no such place", f"Its places are: {', '.join(k for k in info['marks'])}. Or write {WHERE.split(', ', 1)[1]}.")
    if name == gate["mark"]:
        raise wrong("that is the gate itself")
    if name not in info["arrivals"]:
        raise wrong("nobody can stand there", "Give that place firm ground and two free blocks above it in map/spawn.py, or choose another one.")
    *at, yaw = info["arrivals"][name]
    return {"kind": "place", "target": name, "world": "minecraft:overworld", "at": at, "yaw": yaw, "pitch": 0 if yaw is not None else None}


def on_the_map(project: Project, info: dict, out: dict, wrong) -> dict:
    """Coordinates inside the map are looked up now: nobody shall arrive in a wall, in the air or in another gate."""
    import map_builder
    m, dy = map_builder.load_schem(project.root / "build" / "map" / "spawn.schem"), info["dy"]
    x, y, z = math.floor(out["at"][0]), math.floor(out["at"][1]) - dy, math.floor(out["at"][2])
    if not m.inside(x, y, z):
        return out
    boxes = {g["id"]: ([g["box"][0], g["box"][1] - dy, *g["box"][2:]], None) for g in info["gates"]}
    if stands(m, (x, y, z), boxes):
        return {**out, "kind": "place"}
    spot = safe_place(m, (x, y, z), boxes, m.reach([info["spawn"][0], info["spawn"][1] - dy, info["spawn"][2]]))
    if not spot:
        raise wrong("nobody can stand there, and there is no free place near it")
    at = [spot[0] + .5, spot[1] + dy, spot[2] + .5]
    return {**out, "kind": "place", "at": at, "moved": f"Nobody can stand at {out['target']}, so players arrive at {' '.join(number(v).removesuffix('.0') for v in at)}."}


def gate_line(state: dict) -> str | None:
    """One line about the gates nobody has given a target, for new, check and ship."""
    gates = state.get("facts", {}).get("gates", [])
    waiting = [g["label"] for g in gates if g["kind"] == "open"]
    if not waiting:
        return None
    marks = [k for k in state["parts"]["map"]["result"]["marks"] if not k.startswith("portal_")]
    place = "landmark" if "landmark" in marks else marks[0]
    return f'Gates without a target yet: {", ".join(waiting)}. Ask the user where they lead, then write "gates": {{"{waiting[0]}": "{place}"}} in mckit.json; a target is {WHERE}.'


def gate_files(project: Project, gates: list[dict]) -> tuple[dict[str, bytes], dict]:
    """One function per gate, and one look at all of them four times a second. Returns (data pack files, words)."""
    import core_shader_kit as s
    ns, words = project.ns, {
        "gate.open": {"en": "This gate is not open yet.", "vi": "Cổng này chưa mở."},
        "gate.owner": {"en": "For the owner: say where it should lead, and your assistant connects it.", "vi": "Chủ server: nói cổng này nên dẫn tới đâu, trợ lý sẽ nối giúp bạn."},
        "gate.blocked": {"en": "There is no safe place on the other side, so you stay here.", "vi": "Bên kia chưa có chỗ đứng an toàn nên bạn ở lại đây."},
        "gate.ask": {"en": "Go through to the other server?", "vi": "Bạn muốn sang máy chủ bên kia chứ?"},
        "gate.go": {"en": "Go", "vi": "Đi"}, "gate.stay": {"en": "Stay", "vi": "Ở lại"}}
    text = lambda key, **look: {"translate": f"{ns}.{key}", "fallback": words[key]["en"], **look}
    tag, box = f"{ns}.gate", lambda g: ",".join(f"{k}={v:.10g}" for k, v in zip(("x", "y", "z", "dx", "dy", "dz"), g["box"]))
    f = {"load": [f"scoreboard objectives add {tag} dummy", f"function {ns}:gate/watch"],
         "watch": ["# Four times a second. The block behind the gate has to be there, so nothing happens in a world without this map.", f"schedule function {ns}:gate/watch 5t replace",
                   *(f"execute in minecraft:overworld as @a[{box(g)},gamemode=!spectator,tag=!{tag}] if block {' '.join(map(str, g['block']))} at @s run function {ns}:gate/{g['id']}" for g in gates),
                   f"execute as @a[tag={tag}] run function {ns}:gate/leave"],
         "leave": ["# Whoever used a gate has to step out of every gate before one works again: nobody is sent straight back.", *(f"execute if entity @s[{box(g)}] run return 0" for g in gates), f"tag @s remove {tag}"]}
    for g in gates:
        tell = lambda key: "tellraw @s " + s.snbt([{"text": f"{g['label']}: ", "color": project.colour("glow"), "bold": True}, text(key, color="white", bold=False)])
        owner = lambda more: f"tellraw @s[gamemode=creative] {s.snbt(more)}"
        lines = [f"# The gate {g['label']!r}: {g['target'] or 'no target yet'}. Runs as the player who steps in.", f"tag @s add {tag}"]
        if g["kind"] == "open":
            lines += [tell("gate.open"), owner(text("gate.owner", color="gray"))]
        elif g["kind"] == "land":
            lines += mckit_land.gate_lines(project)
        elif g["kind"] == "server":                                         # only the proxy can move a player on, and it listens to what players themselves send
            button = lambda key, **more: {"label": text(key), "width": 120, **more}
            lines.append("dialog show @s " + s.snbt({"type": "minecraft:confirmation", "title": {"text": g["label"]}, "body": [{"type": "minecraft:plain_message", "contents": text("gate.ask")}], "yes": button("gate.go", action={"type": "minecraft:run_command", "command": f"server {g['server']}"}), "no": button("gate.stay")}))
        else:
            place, look = " ".join(map(number, g["at"])), "" if g["yaw"] is None else f" {g['yaw']:g} {g['pitch'] or 0:g}"
            if g["kind"] == "place":
                lines.append(f"execute in {g['world']} run tp @s {place}{look}")
            else:                                                           # spreadplayers loads the ground and refuses water, lava and fire; the exact place counts when it is free
                x, y, z = g["at"]
                lines += [f"scoreboard players set #arrived {tag} 0", f"execute in {g['world']} store success score #arrived {tag} run spreadplayers {number(x)} {number(z)} 0 1 under {math.floor(y) + 3} false @s",
                          f"execute in {g['world']} positioned {place} if block ~ ~ ~ #{ns}:gate_free if block ~ ~1 ~ #{ns}:gate_free unless block ~ ~-1 ~ #{ns}:gate_no_floor store success score #arrived {tag} run tp @s ~ ~ ~{look}",
                          *(f"execute unless score #arrived {tag} matches 1 in {g['world']} store success score #arrived {tag} run spreadplayers {number(x)} {number(z)} 0 {far} under {math.floor(y) + 3} false @s" for far in (12, 48)),      # lava or rock right there: further away
                          f"execute unless score #arrived {tag} matches 1 run {owner({'text': g['target'], 'color': 'gray'})}", f"execute unless score #arrived {tag} matches 1 run return run {tell('gate.blocked')}"]
            lines.append("execute at @s run playsound minecraft:entity.enderman.teleport player @s ~ ~ ~ 0.5 1.2")
        f[g["id"]] = lines
    out = {f"data/{ns}/function/gate/{k}.mcfunction": ("\n".join(v) + "\n").encode() for k, v in f.items()}
    if any(g["kind"] == "far" for g in gates):
        free = ["#minecraft:air", "#minecraft:small_flowers", "#minecraft:wool_carpets", "#minecraft:pressure_plates", "#minecraft:all_signs", *(f"minecraft:{n}" for n in ("light", "short_grass", "tall_grass", "fern", "large_fern", "snow", "torch"))]
        for name, values in (("gate_free", free), ("gate_no_floor", [*free, "#minecraft:fire", "#minecraft:campfires", *(f"minecraft:{n}" for n in ("water", "lava", "magma_block", "cactus", "powder_snow"))])):
            out[f"data/{ns}/tags/block/{name}.json"] = (json.dumps({"values": values}, indent=1) + "\n").encode()
    return out, words


def language_files(project: Project, words: dict) -> dict[str, bytes]:
    """en_us holds the first language of the project: it is what the game takes for every language the pack does not have."""
    out, main = {}, project.languages[0]
    for code in dict.fromkeys([*project.languages[1:], "en", main]):
        want = main if code == "en" else code
        out[f"assets/{project.ns}/lang/{GAME_LANGUAGE[code]}.json"] = (json.dumps({k: v.get(want) or v.get(main) or v.get("en") or next(iter(v.values())) for k, v in sorted(words.items())}, ensure_ascii=False, indent=1) + "\n").encode()
    return out


def first_language(body: bytes, words: dict) -> bytes:
    """What players without the pack read: the first language of the project instead of the English words of the kit."""
    def swap(found):
        return found[0] if found[1] not in words else f'"translate":"{found[1]}","fallback":{json.dumps(words[found[1]], ensure_ascii=True)}'
    return re.sub(r'"translate":"([a-z0-9_.]+)","fallback":"(?:[^"\\]|\\.)*"', swap, body.decode("utf-8")).encode()


def first_start(project: Project) -> dict[str, bytes]:
    """A second small data pack that lies only in the world made of the map: it runs map/setup by itself, once, and keeps monsters
    from appearing in the spawn at night. The main data pack must not do that, because it can also be put into a world of their own."""
    ns = project.ns
    once = f"execute unless score #ready {ns}.world matches 1 run "
    lines = [f"scoreboard objectives add {ns}.world dummy", f"{once}gamerule spawn_mobs false", f"{once}function {ns}:map/setup", f"scoreboard players set #ready {ns}.world 1"]
    return {"pack.mcmeta": (json.dumps({"pack": {"description": f"{project.name}: first start", **DATA_META}}, ensure_ascii=False) + "\n").encode(),
            f"data/{ns}/function/map/first_start.mcfunction": ("\n".join(lines) + "\n").encode(),
            "data/minecraft/tags/function/load.json": (json.dumps({"values": [f"{ns}:map/first_start"]}) + "\n").encode()}


def pack_icon(project: Project) -> bytes:
    """128 x 128 for the pack list: the theme's panel with its emblem."""
    import io
    import pack_art as art
    from PIL import Image
    import pack_kit
    pack_kit.extend(project.kit_theme())
    image = art.panel(32, 32, "project", "deep").image()
    emblem = art.icon(project.kit_theme()["themes"]["project"]["emblem"]).image()
    emblem = emblem.crop(emblem.getbbox())
    emblem = emblem.resize((emblem.width * 2, emblem.height * 2), Image.NEAREST) if max(emblem.size) <= 9 else emblem
    image.alpha_composite(emblem, ((32 - emblem.width) // 2, (32 - emblem.height) // 2))
    body = io.BytesIO()
    image.resize((128, 128), Image.NEAREST).save(body, "PNG")
    return body.getvalue()


def join(project: Project, results: dict) -> dict:
    """Merge everything into release/ and return the facts that status, check and ship need."""
    import core_shader_kit as s
    build = project.root / "build"
    ns = project.ns
    gates = gate_targets(project, results.get("map"))
    staged, version = build / "joined", mckit_version.of(project)
    shutil.rmtree(staged, ignore_errors=True)
    more = extras(project)
    newer = [(who, files) for who, files in more if version != MINECRAFT and only_newer(files)]
    more = [pack for pack in more if pack not in newer]
    foreign = foreign_shaders(more)
    # Two passes: the language keys go into the resource pack, the texts with shader colours need the finished pack.
    base = staged / "base"
    about = project.name
    meta = lambda numbers: (json.dumps({"pack": {"description": about, **numbers}}, ensure_ascii=False, indent=1) + "\n").encode()

    def folder(name, files):
        for path, body in files.items():
            target = staged / name / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        return staged / name
    final = staged / "resourcepack"
    sources = {str(build / p / "resourcepack"): f"the {p} part" for p in results if (build / p / "resourcepack").is_dir()}
    for i, (who, files) in enumerate(more):
        assets = {k: v for k, v in files.items() if k.startswith("assets/") and k not in foreign}
        if assets:
            sources[str(folder(f"extra-{i}", {**assets, "pack.mcmeta": meta(RESOURCE_META)}))] = who
    modules = [Path(m) for m in results.get("shader", {}).get("modules", [])]

    def merge(files):
        shutil.rmtree(base, ignore_errors=True)
        shutil.rmtree(final, ignore_errors=True)
        first = folder("base", {"pack.mcmeta": meta(RESOURCE_META), "pack.png": pack_icon(project), **files})
        try:
            merged = s.merge([first, *sources])
            s.build(out=final, modules=modules, **merged)
            for path, (who, body) in foreign.items():
                if (final / path).is_file():
                    raise s.KitError(f"{who} brings its own version of the shader {path.removeprefix(s.CORE)}, which the effects of this project need too")
                folder("resourcepack", {path: body})
        except (s.KitError, OSError, ValueError) as e:
            problem = str(e)
            for path, who in {**sources, str(first): "the project"}.items():
                problem = problem.replace(path, who)
            shader = "own version of the shader" in problem
            raise Stop(f"The resource packs do not fit together: {problem}", "Leave that pack out of extra/, or take the effects out: the part shader, minimap and wardrobe. The game loads only one version of a shader." if shader else "Rename the file, the item or the id in one of the two parts. Files of your own are in extra/.") from None
    merge({})
    start, words = welcome(project, results, final, gates)
    land = mckit_land.wanted(project)
    if land:
        words.update(mckit_land.words(project))
    merge(language_files(project, words) | mckit_figures.files(project))
    words = {k: project.text(v) for k, v in words.items()}
    english, main = (final / "assets" / ns / "lang" / f"{GAME_LANGUAGE[x]}.json" for x in ("en", project.languages[0]))
    if english != main and english.is_file() and main.is_file():        # also for the words that the kits bring themselves
        write_json(english, {**json.loads(english.read_text(encoding="utf-8")), **json.loads(main.read_text(encoding="utf-8"))})
    resources = tree(final)
    data = [(f"the {p} part", tree(build / p / "datapack")) for p in results if (build / p / "datapack").is_dir()]
    data += [("the welcome functions", start)] + [(who, {k: v for k, v in files.items() if k.startswith("data/")}) for who, files in more]
    data = {"pack.mcmeta": meta(DATA_META), "pack.png": resources["pack.png"], **join_data(data)}
    if f"data/{ns}/function/ui/close.mcfunction" in data:               # who jumps to a place wants to see it, not the menu in front of it
        data = {k: f"function {ns}:ui/close\n".encode() + v if k.startswith(f"data/{ns}/function/map/go/") else v for k, v in data.items()}
    data = mckit_land.land_files(project, results, data, gates)
    data = {k: first_language(v, words) if k.startswith(f"data/{ns}/function/") else v for k, v in data.items()}
    folder("datapack", data)

    dist = project.generated(project.results, clear=True)
    asks: list[dict] = []
    finished = lambda files, kind: lay_over(mckit_version.translated(files, kind, version, asks), kind, newer, version)
    sha1 = write_zip(dist / f"{ns}-resources.zip", finished(resources, "resource"))
    write_zip(dist / f"{ns}-data.zip", finished(data, "data"))
    (dist / f"{ns}-resources.sha1").write_text(sha1 + "\n", encoding="ascii", newline="\n")
    facts = {"sha1": sha1, "size": (dist / f"{ns}-resources.zip").stat().st_size, "resource_files": len(resources), "data_files": len(data), "gates": gates, **({"minecraft": version, "asks": asks} if version != MINECRAFT else {})}
    if "map" in results:
        world = dist / "map" / f"{ns}_spawn"                            # a world folder that only has to be copied
        if land:
            mckit_land.write_world(project, world)
        else:
            shutil.copytree(build / "map" / "region", dist / "map" / world_folders.dimension(version, world=world.name) / "region")
        (world / "datapacks").mkdir()
        shutil.copyfile(dist / f"{ns}-data.zip", world / "datapacks" / f"{ns}-data.zip")
        if not land:                                                    # the land sets itself up
            write_zip(world / "datapacks" / f"{ns}-first-start.zip", mckit_version.translated(first_start(project), "data", version))
        shutil.copyfile(build / "map" / "spawn.schem", dist / "map" / f"{ns}-spawn.schem")
    plugins = extra_plugins(project)
    if results.get("plugin", {}).get("jar"):
        plugins[results["plugin"]["jar"]] = (build / "plugin" / results["plugin"]["jar"]).read_bytes()
    for path, body in plugins.items():
        (dist / "plugins" / path).parent.mkdir(parents=True, exist_ok=True)
        (dist / "plugins" / path).write_bytes(body)
    strings = {"resource_pack_sha1": sha1, "namespace": ns}
    if (build / "pack" / "strings.json").is_file():
        strings["pack"] = json.loads((build / "pack" / "strings.json").read_text(encoding="utf-8"))
    paper = tree(build / "dialog" / "paper") if "dialog" in results else {}
    if paper:
        strings["dialogs"] = {k.removesuffix(".json"): json.loads(v) for k, v in paper.items() if k.endswith(".json")}
    write_json(dist / "plugin-strings.json", strings)
    (dist / "COMMANDS.md").write_text(commands_text(project, results, data, gates), encoding="utf-8", newline="\n")
    return facts


def commands_text(project: Project, results: dict, data: dict, gates: list[dict] = ()) -> str:
    ns = project.ns
    functions = sorted(k.split("/function/", 1)[1].removesuffix(".mcfunction") for k in data if k.startswith(f"data/{ns}/function/"))
    has = lambda name: name in functions
    rows = []
    if has("start/menu"):
        rows += [(f"/trigger {ns}.menu", "every player: opens the menu"), (f"/execute as PLAYER run function {ns}:start/menu", "opens it for somebody else")]
    if has("start/first"):
        rows.append((f"/advancement revoke PLAYER only {ns}:start/join", "plays the welcome again"))
    if has("start/kit"):
        rows.append((f"/function {ns}:start/kit", "one of everything, to try it"))
    for name in results.get("pack", {}).get("items", []):
        if not name.startswith("button/"):
            rows.append((f"/function {ns}:give/{name}", "gives this item"))
    rows += [(f"/function {ns}:wear/{n}", "puts the whole set on") for n in results.get("pack", {}).get("wear", [])]
    rows += [(f"/function {ns}:fx/{n}", "plays the effect in front of you") for n in results.get("pack", {}).get("effects", [])]
    rows += [(f"/function {ns}:menu/{n}", "places a container with this picture at your feet; clicks need a plugin") for n in results.get("pack", {}).get("menus", []) if has(f"menu/{n}")]
    if has("hud/show"):
        rows += [(f"/function {ns}:hud/show", "HUD on, for the player who runs it"), (f"/function {ns}:hud/hide", "HUD off"), *([(f"/scoreboard players set PLAYER {ns}.mana 60", "changes the mana bar")] if uses_mana(project) else []), (f"/scoreboard players add PLAYER {ns}.coins 100", "gives coins")]
    if "minimap" in results:
        m = results["minimap"]["namespace"]
        rows += [(f"/trigger {m}.do set 6", "every player: map, zoom, places to be guided to"), (f"/function {m}:show", "minimap on, for the player who runs it"), (f"/function {m}:hide", "minimap off")]
    if "wardrobe" in results:
        rows.append((f"/trigger {results['wardrobe']['namespace']}.do set 9", "every player: opens the wardrobe"))
    for q in results.get("quests", {}).get("quests", []):
        rows.append((f"/scoreboard players set PLAYER {ns}.n_{q['id']} {q['count']}", f"finishes the quest {project.text(q['title'])}"))
    if has("quest/reset"):
        rows.append((f"/execute as PLAYER run function {ns}:quest/reset", "all quests from the start"))
    if has("map/setup"):
        rows += [(f"/function {ns}:map/setup", "arrival point, time of day and figures; a new world runs it by itself"), *((f"/function {ns}:{n}", "teleports you there") for n in functions if n.startswith("map/go/"))]
    if mckit_land.wanted(project) and "map" in results:
        rows += mckit_land.command_rows(project)
    rows += [(f"/execute as PLAYER run function {ns}:gate/{g['id']}", f"what the gate {g['label']} does: " + (f"leads to {g['target']}" if g["target"] else "says that it is not open yet")) for g in gates]
    rows += [(f"/function {ns}:{n}", "puts this figure where you stand, looking where you look; the same with /remove takes it away") for n in functions if n.startswith("npc/") and n.endswith("/place")]
    rows += [(f"/execute as PLAYER run function {ns}:{n}", what) for n, what in (("daily/next_day", "allows the next daily gift now"), ("daily/reset", "daily gifts from the first day"), ("skills/reset", "takes all skills away"),
                                                                                ("scene/music", "music off or on"), ("scene/report", "names the things that did not appear at their place"), ("scene/again", "places all things once more")) if has(n)]
    rows += [(f"/function {ns}:{n}", "screen, sky, text or world effect") for n in functions if n.startswith("effect/") and not n.endswith(("_play", "/clear"))]
    return f"# Commands of {project.name}\n\nThey need operator rights, except /trigger. PLAYER is a player name.\n\n| Command | What it does |\n|---|---|\n" + "".join(f"| `{a}` | {b} |\n" for a, b in rows)


# ---------------------------------------------------------------- the command
def build(project: Project, everything: bool = False, quiet: bool = False) -> dict:
    """Build what changed. Returns the state, which is also in build/state.json."""
    for part in project.parts:
        if not project.source(part).exists() and not (part == "plugin" and project.config.get("plugin_jar")):
            raise Stop(f"mckit.json lists the part {part}, but {SOURCES[part]} is missing.", f"Make a starter with: {command('add ' + part)}   or take {part} out of \"parts\".")
    folder = project.generated("build")
    todo, stale, keys = changes(project)
    if everything:
        todo, stale = list(keys), True
    state = project.state()
    parts = {p: v for p, v in state.get("parts", {}).items() if p in keys}
    note = (lambda text: None) if quiet else say
    if not stale:
        note("Nothing changed since the last build.")
        return state
    for old in folder.iterdir():
        if old.is_dir() and old.name not in (*keys, "joined"):
            shutil.rmtree(old)
    for part in todo:
        out = folder / part
        parts.pop(part, None)
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir()
        began = time.time()
        result = ADDED[part](project, out, {p: v["result"] for p, v in parts.items()}) if part in ADDED else BUILDERS[part](project, out)
        parts[part] = {"key": keys[part], "result": result}
        write_json(folder / "state.json", {**state, "parts": parts, "joined": None})
        note(f"  {part:7} {result['summary']}   {time.time() - began:.1f} s")
        if result.get("waiting"):
            note(f"          {result['waiting']}")
        for rule in result.get("plan", []):
            note(f"          to fix: {rule}")
    for part in keys:
        if part not in todo:
            note(f"  {part:7} unchanged")
    facts = join(project, {p: parts[p]["result"] for p in wanted(project) if p in parts})
    dist = {f.relative_to(project.root / project.results).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in files_in(project.root / project.results) if f.name != ".made-by-mckit"}
    state = {"parts": {p: parts[p] for p in wanted(project) if p in parts}, "joined": join_key(project, keys), "facts": facts, "dist": dist}
    write_json(folder / "state.json", state)
    mckit_history.keep(project, "build")
    note(f"\nOne resource pack: {project.results}/{project.ns}-resources.zip, {facts['size'] / 1024:.0f} KB, SHA-1 {facts['sha1']}")
    note(f"One data pack:     {project.results}/{project.ns}-data.zip")
    return state
