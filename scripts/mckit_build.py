"""mckit build: every part with the same theme, then one resource pack, one data pack and everything else in release/."""
from __future__ import annotations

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

import mckit_figures
import mckit_history
import mckit_quests
from mckit_project import GAME_LANGUAGE, KIT, MINECRAFT, SOURCES, Project, Stop, cache, command, digest, java_tool, files_in, read_json, say, slug, tree_digest, write_json

RESOURCE_META = {"min_format": [75, 0], "max_format": 75}              # version.json of 1.21.11
DATA_META = {"min_format": [94, 1], "max_format": 94}
TOOLS = {"pack": ("pack_", "core_shader_kit"), "dialog": ("dialog_", "pack_art", "pack_items", "portrait_kit"), "shader": ("core_shader_kit", "effect_sheets"), "map": ("map_",), "quests": ("mckit_quests",), "plugin": ()}


# ---------------------------------------------------------------- what changed
def tool_digest(part: str) -> str:
    """A newer kit builds again even when the project did not change."""
    scripts = [f for f in sorted((KIT / "scripts").glob("*.py")) if f.name.startswith(TOOLS[part])] if TOOLS[part] else []
    data = files_in(KIT / "data" / "core-shader-kit") if part == "shader" else []
    return digest(Path(__file__).read_bytes(), *(f.read_bytes() for f in scripts + data))


def part_key(project: Project, part: str) -> str:
    folder = project.source(part).parent
    shared = [project.ns, project.languages, project.name, MINECRAFT]
    shared += [java_libraries() is not None, project.config.get("plugin_jar")] if part == "plugin" else [json.dumps(project.theme, sort_keys=True)]
    if part in ("pack", "dialog"):                                        # the quest page and the HUD line are made of the quests
        shared.append([tree_digest(project.root / "quests") if "quests" in project.parts else "", project.config.get("npc"), Path(mckit_quests.__file__).read_text(encoding="utf-8")])
    if part in ("dialog", "quests"):
        shared.append(project.item_names())
    if part == "map":
        shared.append([mckit_figures.people(project), Path(mckit_figures.__file__).read_text(encoding="utf-8")])
    jar = project.root / str(project.config.get("plugin_jar", "")) if part == "plugin" and project.config.get("plugin_jar") else None
    return digest(tree_digest(folder), tool_digest(part), json.dumps(shared), jar.read_bytes() if jar and jar.is_file() else "")


def join_key(project: Project, keys: dict[str, str]) -> str:
    return digest(json.dumps(project.config, sort_keys=True), tree_digest(project.root / "extra"), json.dumps(keys, sort_keys=True), Path(__file__).read_bytes())


def changes(project: Project) -> tuple[list[str], bool, dict[str, str]]:
    """(parts to build, whether release/ is out of date, keys of all parts)."""
    state = project.state()
    keys = {p: part_key(project, p) for p in project.parts if project.source(p).exists() or p == "plugin" and project.config.get("plugin_jar")}
    todo = [p for p in keys if state.get("parts", {}).get(p, {}).get("key") != keys[p] or not (project.root / "build" / p).is_dir()]
    dist = project.root / project.results
    stale = bool(todo) or state.get("joined") != join_key(project, keys) or any(not (dist / f).is_file() for f in state.get("dist", {}))
    return todo, stale, keys


# ---------------------------------------------------------------- the parts
def game_languages(value, main: str):
    """{"en": .., "vi": ..} as people write it -> {"en_us": .., "vi_vn": ..} as pack_kit wants it. en_us is always there."""
    if isinstance(value, dict):
        if value and set(value) <= set(GAME_LANGUAGE):
            out = {GAME_LANGUAGE[k]: v for k, v in value.items()}
            return {"en_us": value.get("en") or value.get(main) or next(iter(value.values())), **out}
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
        spec.setdefault("shader_features", {}).setdefault("hud_anchor", {})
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
    box = f"{m.x0} {m.z0} {m.x0 + m.w - 1} {m.z0 + m.d - 1}"
    lines = [f"# Once, in the world made of the map files: arrival point, rules, figures.", f"setworldspawn {x} {y} {z} {float(getattr(module, 'SPAWN_YAW', 180)):g} 0", "gamerule respawn_radius 0", f"forceload add {box}", f"schedule function {project.ns}:map/setup_figures 5s"]
    (data / "setup.mcfunction").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (data / "setup_figures.mcfunction").write_text(f"# Waits until the ground is there, then places the figures and lets the area sleep again.\nexecute unless loaded {x} {y} {z} run return run schedule function {project.ns}:map/setup_figures 2s\nexecute positioned {x} {y} {z} run function {project.ns}:map/figures\nforceload remove {box}\n", encoding="utf-8", newline="\n")
    # The game puts new and respawned players on the HIGHEST block of the column: on a dome or a cave roof. For the first ticks
    # after a join or a death (statistic time_since_death) everybody who stands above the arrival point is set down on it.
    yaw = float(getattr(module, "SPAWN_YAW", 180))
    column = (m.gx == at[0]) & (m.gz == at[2])
    roof = np.nonzero(m.a[:, column][:, 0])[0].max() + 1 + dy
    (data / "arrive.mcfunction").write_text(f"# Moves whoever runs it from the roof above the arrival point down to it. Beds and other places are left alone.\nexecute if entity @s[x={x},y={y + 2},z={z},dx=0,dy=400,dz=0] run tp @s {x}.5 {y} {z}.5 {yaw:g} 0\n", encoding="utf-8", newline="\n")
    (data / "arrive_watch.mcfunction").write_text(f"execute as @a[scores={{{project.ns}.arrived=1..5}}] at @s run function {project.ns}:map/arrive\n", encoding="utf-8", newline="\n")
    (data / "arrive_load.mcfunction").write_text(f"scoreboard objectives add {project.ns}.arrived minecraft.custom:minecraft.time_since_death\n", encoding="utf-8", newline="\n")
    tags = out / "datapack" / "data" / "minecraft" / "tags" / "function"
    for tag, name in (("load", "arrive_load"), ("tick", "arrive_watch")):
        write_json(tags / f"{tag}.json", {"values": [f"{project.ns}:map/{name}"]})
    reached, spots = m.walkable(at, m.marks), free_places(m, at)
    stats = m.stats()
    draw_plan(project, getattr(module, "PLAN", None), out / "plan.png")
    return {"summary": f"{m.w} x {m.h} x {m.d}, {len(marks)} places" + (f", {len(m.entities)} figures" if m.entities else ""), "notes": [], "spawn": [x, y, z], "yaw": yaw, "roof": int(roof), "npcs": clickable, "spots": [[x + .5, y + dy, z + .5] for x, y, z in spots], "marks": marks, "problems": m.problems(), "unreachable": [k for k, ok in reached.items() if not ok],
            "views": list(getattr(module, "VIEWS", ["25:22", "205:30", "!spawn", "top"])), "sky": getattr(module, "SKY", "#BED4E8"), "tint": getattr(module, "TINT", None) or {}, "outside": m.outside, "stats": {k: v for k, v in stats.items() if isinstance(v, (int, float, str))}}


# ---------------------------------------------------------------- plugin
def java_libraries() -> Path | None:
    """The API jars that a prepared Paper unpacked, newest first."""
    found = [p for p in cache().glob("paper-*/libraries") if (p.parent / "ready").is_file()]
    return max(found, key=lambda p: ((p.parent / "ready").stat().st_mtime, p.parent.name)) if found else None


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
    libraries, (javac, version) = java_libraries(), java_tool("javac")
    if not libraries:
        return {"summary": "not compiled yet", "waiting": f"The plugin needs Paper to compile against. It is fetched by: {command('try --accept-eula')}", "notes": []}
    if not javac or version < 21:
        return {"summary": "not compiled yet", "waiting": f"The plugin needs a Java 21 JDK (javac {'is version ' + str(version) if javac else 'was not found'}). Get it with: {command('prepare --java')}", "notes": []}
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


def build_quests(project: Project, out: Path) -> dict:
    quests = mckit_quests.load(project)
    return {"summary": f"{len(quests)} quests: " + ", ".join(q["id"] for q in quests), "notes": [], "quests": quests}


BUILDERS = {"pack": build_pack, "dialog": build_dialog, "quests": build_quests, "shader": build_shader, "map": build_map, "plugin": build_plugin}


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
            if path in ("pack.mcmeta", "pack.png"):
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


def extras(project: Project) -> list[tuple[str, dict[str, bytes]]]:
    """Files by hand and finished packs of other people in extra/: folders or zips with assets/, data/ or both."""
    out = []
    folder = project.root / "extra"
    for item in sorted(folder.iterdir()) if folder.is_dir() else []:
        if item.name.startswith(".") or item.is_file() and item.suffix.lower() not in (".zip",):
            continue
        if item.is_dir():
            files = tree(item)
        else:
            try:
                with zipfile.ZipFile(item) as z:
                    files = {n: z.read(n) for n in z.namelist() if not n.endswith("/") and ".." not in Path(n).parts and not n.startswith(("/", "\\"))}
            except (zipfile.BadZipFile, OSError) as e:
                raise Stop(f"{item} cannot be read: {e}", "Copy the file again, or remove it from extra/.") from None
        if not any(n.startswith(("assets/", "data/")) for n in files):
            raise Stop(f"{item} contains neither assets/ nor data/ at its top.", "Use a folder or zip whose first level is assets/ or data/, like a normal pack.")
        out.append((f"extra/{item.name}", files))
    return out


def welcome(project: Project, results: dict, final: Path) -> tuple[dict[str, bytes], dict[str, str]]:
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
        load += [f"scoreboard objectives add {ns}.coins dummy", f"scoreboard objectives add {ns}.bought dummy", f"scoreboard objectives add {ns}.mana dummy"]
        first += [f"scoreboard players set @s {ns}.coins 250", f"scoreboard players set @s {ns}.mana 100"]
        made = parts["pack"]
        f["start/kit"] = ["# One of everything, for testing.", *(f"function {ns}:wear/{n}" for n in made["wear"][:1]), *(f"function {ns}:give/{n}" for n in made["weapons"] + made["animated"])]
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
            first.append("tellraw @s " + s.snbt(line))
            if len(parts["dialog"]["languages"]) > 1:
                first.append("tellraw @s " + s.snbt([x for i, code in enumerate(parts["dialog"]["languages"], 1) for x in ({"text": f"[ {names.get(code, code)} ]", "color": project.colour("page", 4), "click_event": {"action": "run_command", "command": f"trigger {ns}.menu set {10 + i}"}}, " ")]))
        f["start/first"] = ["# Runs once for every player, through the hidden advancement start/join.", *first]
    if kit:                                                             # /function NS:effect/<name>, with the second step where one is needed
        for what, line in kit.commands():
            kind, _, name = what.partition(" ")
            if kind in ("hud", "bar", "dial", "image"):
                continue
            play, name = name.endswith(" play"), slug(name.removesuffix(" times").removesuffix(" play"))
            key = f"effect/{kind}_{name}"
            if play:
                f[key].append(f"schedule function {ns}:{key}_play 3t")
                f[key + "_play"] = ["execute as @e[type=text_display,tag=mck_fx] run " + line.replace("@n[type=text_display,tag=mck_fx]", "@s"), f"schedule function {ns}:effect/clear 4s"]
                f["effect/clear"] = ["kill @e[type=text_display,tag=mck_fx]"]
            else:
                f.setdefault(key, []).append(line)
    npcs = mckit_figures.click_files(project, parts.get("map", {}).get("npcs", []))
    out = {f"data/{ns}/function/{k}.mcfunction": ("\n".join(v) + "\n").encode() for k, v in f.items()} | npcs
    if load:
        out[f"data/{ns}/function/start/load.mcfunction"] = ("\n".join(load) + "\n").encode()
        out["data/minecraft/tags/function/load.json"] = (json.dumps({"values": [f"{ns}:start/load"]}) + "\n").encode()
    if "start/first" in f:
        out[f"data/{ns}/advancement/start/join.json"] = (json.dumps({"criteria": {"here": {"trigger": "minecraft:tick"}}, "rewards": {"function": f"{ns}:start/first"}}, indent=1) + "\n").encode()
    return out, {f"{ns}.{k}": v for k, v in words.items()}


def language_files(project: Project, words: dict) -> dict[str, bytes]:
    out = {}
    for code in dict.fromkeys(["en", *project.languages]):
        out[f"assets/{project.ns}/lang/{GAME_LANGUAGE[code]}.json"] = (json.dumps({k: v.get(code) or v.get("en") or next(iter(v.values())) for k, v in sorted(words.items())}, ensure_ascii=False, indent=1) + "\n").encode()
    return out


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
    staged = build / "joined"
    shutil.rmtree(staged, ignore_errors=True)
    more = extras(project)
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
        assets = {k: v for k, v in files.items() if k.startswith("assets/")}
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
        except (s.KitError, OSError, ValueError) as e:
            problem = str(e)
            for path, who in {**sources, str(first): "the project"}.items():
                problem = problem.replace(path, who)
            raise Stop(f"The resource packs do not fit together: {problem}", "Rename the file, the item or the id in one of the two parts. Files of your own are in extra/.") from None
    merge({})
    start, words = welcome(project, results, final)
    merge(language_files(project, words) | mckit_figures.files(project))
    resources = tree(final)
    data = [(f"the {p} part", tree(build / p / "datapack")) for p in results if (build / p / "datapack").is_dir()]
    data += [("the welcome functions", start)] + [(who, {k: v for k, v in files.items() if k.startswith("data/")}) for who, files in more]
    data = {"pack.mcmeta": meta(DATA_META), "pack.png": resources["pack.png"], **join_data(data)}
    folder("datapack", data)

    dist = project.generated(project.results, clear=True)
    made: dict[str, bytes] = {}
    sha1 = write_zip(dist / f"{ns}-resources.zip", resources)
    write_zip(dist / f"{ns}-data.zip", data)
    (dist / f"{ns}-resources.sha1").write_text(sha1 + "\n", encoding="ascii", newline="\n")
    facts = {"sha1": sha1, "size": (dist / f"{ns}-resources.zip").stat().st_size, "resource_files": len(resources), "data_files": len(data)}
    if "map" in results:
        world = dist / "map" / f"{ns}_spawn"                            # a world folder that only has to be copied
        shutil.copytree(build / "map" / "region", world / "region")
        (world / "datapacks").mkdir()
        shutil.copyfile(dist / f"{ns}-data.zip", world / "datapacks" / f"{ns}-data.zip")
        shutil.copyfile(build / "map" / "spawn.schem", dist / "map" / f"{ns}-spawn.schem")
    if results.get("plugin", {}).get("jar"):
        (dist / "plugins").mkdir()
        shutil.copyfile(build / "plugin" / results["plugin"]["jar"], dist / "plugins" / results["plugin"]["jar"])
    strings = {"resource_pack_sha1": sha1, "namespace": ns}
    if (build / "pack" / "strings.json").is_file():
        strings["pack"] = json.loads((build / "pack" / "strings.json").read_text(encoding="utf-8"))
    paper = tree(build / "dialog" / "paper") if "dialog" in results else {}
    if paper:
        strings["dialogs"] = {k.removesuffix(".json"): json.loads(v) for k, v in paper.items() if k.endswith(".json")}
    write_json(dist / "plugin-strings.json", strings)
    (dist / "COMMANDS.md").write_text(commands_text(project, results, data), encoding="utf-8", newline="\n")
    return facts


def commands_text(project: Project, results: dict, data: dict) -> str:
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
    rows += [(f"/function {ns}:menu/{n}", "places a container with this menu at your feet") for n in results.get("pack", {}).get("menus", []) if has(f"menu/{n}")]
    if has("hud/show"):
        rows += [(f"/function {ns}:hud/show", "HUD on, for the player who runs it"), (f"/function {ns}:hud/hide", "HUD off"), (f"/scoreboard players set PLAYER {ns}.mana 60", "changes the mana bar"), (f"/scoreboard players add PLAYER {ns}.coins 100", "gives coins")]
    for q in results.get("quests", {}).get("quests", []):
        rows.append((f"/scoreboard players set PLAYER {ns}.n_{q['id']} {q['count']}", f"finishes the quest {project.text(q['title'])}"))
    if has("quest/reset"):
        rows.append((f"/execute as PLAYER run function {ns}:quest/reset", "all quests from the start"))
    if has("map/setup"):
        rows += [(f"/function {ns}:map/setup", "once after installing the world: arrival point and figures"), *((f"/function {ns}:{n}", "teleports you there") for n in functions if n.startswith("map/go/"))]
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
        result = BUILDERS[part](project, out)
        parts[part] = {"key": keys[part], "result": result}
        write_json(folder / "state.json", {**state, "parts": parts, "joined": None})
        note(f"  {part:7} {result['summary']}   {time.time() - began:.1f} s")
        if result.get("waiting"):
            note(f"          {result['waiting']}")
    for part in keys:
        if part not in todo:
            note(f"  {part:7} unchanged")
    facts = join(project, {p: parts[p]["result"] for p in project.parts if p in parts})
    dist = {f.relative_to(project.root / project.results).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in files_in(project.root / project.results) if f.name != ".made-by-mckit"}
    state = {"parts": {p: parts[p] for p in project.parts if p in parts}, "joined": join_key(project, keys), "facts": facts, "dist": dist}
    write_json(folder / "state.json", state)
    mckit_history.keep(project, "build")
    note(f"\nOne resource pack: {project.results}/{project.ns}-resources.zip, {facts['size'] / 1024:.0f} KB, SHA-1 {facts['sha1']}")
    note(f"One data pack:     {project.results}/{project.ns}-data.zip")
    return state
