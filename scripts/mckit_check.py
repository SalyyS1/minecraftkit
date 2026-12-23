"""mckit check: every validator of the kit, one verdict, the most important finding first, each with its file and what to do.

check --deep also asks the strictest reader there is: the official server of the wanted version starts once with the finished data pack.
"""
from __future__ import annotations

import contextlib
import functools
import json
import sys
import zipfile
from pathlib import Path

import mckit_sense
from mckit_project import GAME_LANGUAGE, MINECRAFT, SOURCES, Project, Stop, command, say, write_json

ORDER = {"error": 0, "warning": 1, "note": 2}
LABEL = {"error": "BREAKS", "warning": "LOOK AT", "note": "NOTE"}


@functools.lru_cache(maxsize=64)
def inside(pack: Path, when: int) -> frozenset[str]:
    """Paths in a zip, also without the name of an overlay folder in front."""
    try:
        with zipfile.ZipFile(pack) as z:
            return frozenset(p for n in z.namelist() for p in (n, n.partition("/")[2]) if p.startswith(("assets/", "data/")))
    except (zipfile.BadZipFile, OSError):
        return frozenset()                                              # the build says so


def origin(project: Project, path: str) -> tuple[str, str]:
    """(part, file to change) for a path inside the finished packs."""
    path = path.split(":")[0].lstrip("/")
    for part in ("pack", "dialog", "shader", "map", "minimap", "wardrobe"):
        for half in ("resourcepack", "datapack"):
            if (project.root / "build" / part / half / path).is_file():
                return part, SOURCES.get(part, "mckit.json")
    folder = project.root / "extra"
    for item in sorted(folder.iterdir()) if folder.is_dir() else []:
        if item.is_dir() and (item / path).is_file():
            return "extra", f"extra/{item.name}/{path}"
    for item in sorted(folder.rglob("*.zip")) if folder.is_dir() else []:
        if path in inside(item, item.stat().st_mtime_ns):
            return "extra", item.relative_to(project.root).as_posix()
    return "project", "mckit.json" if "/start/" in path or path == "pack.mcmeta" else "extra/"


def translations(project: Project, value, where: str, out: list) -> None:
    if isinstance(value, dict):
        if value and set(value) <= set(GAME_LANGUAGE):
            missing = [x for x in project.languages if x not in value]
            if missing:
                out.append((where, missing))
            return
        for k, v in value.items():
            translations(project, v, f"{where}.{k}" if where else str(k), out)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            translations(project, v, f"{where}[{i}]", out)


def findings(project: Project, state: dict, vanilla: str | None = None) -> tuple[list[dict], list[str]]:
    """(findings, what was not checked)."""
    import core_shader_kit
    import dialog_validator
    import pack_check
    found, skipped = [], []

    def add(level, part, file, problem, fix):
        entry = {"level": level, "part": part, "file": file, "problem": problem, "fix": fix}
        if entry not in found:
            found.append(entry)
    dist, parts = project.root / project.results, state["parts"]
    resources, data = dist / f"{project.ns}-resources.zip", dist / f"{project.ns}-data.zip"
    unknown = 0
    for one, other in ((resources, data), (data, resources)):
        report = pack_check.check(one, other, vanilla)
        unknown += report.get("unverified_vanilla_references", 0)
        packs: dict[tuple, list] = {}                                   # a finished pack of somebody else: one line per kind of problem
        for f in report["findings"]:
            part, file = origin(project, f["path"])
            if part == "extra" and file.endswith(".zip"):
                packs.setdefault((file, f["level"], f["code"]), []).append(f)
                continue
            add("error" if f["level"] == "ERROR" else "warning", part, file, f"{f['path']}: {f['message']}", f"Change it in {file} and build again.")
        for (file, level, _), all_ in packs.items():
            more = f" (and {len(all_) - 1} more like this in that pack)" if len(all_) > 1 else ""
            add("error" if level == "ERROR" else "warning", "extra", file, f"{all_[0]['path']}: {all_[0]['message']}{more}",
                "This pack was made by a plugin, so only look at its models in the game." if "/plugins/" in file else f"Get a newer version of {file}, or unpack it in extra/ and correct the file.")
    if unknown and not vanilla:
        skipped.append(f"{unknown} names of vanilla files (give --vanilla client.jar)")
    if "dialog" in parts:
        with zipfile.ZipFile(data) as z:
            wardrobes = {n.split("/")[1] for n in z.namelist() if n.endswith("/function/page/skin.mcfunction")}      # its menu is made of pictures alone
        same: dict[tuple, list] = {}
        for f in dialog_validator.validate_path(data, pack=resources):
            same.setdefault((f["file"], f["level"], f["code"], f["message"]), []).append(f["where"])
        unreadable = False
        for (path, level, code, message), places in same.items():
            if code == "no-fallback" and path.split("/")[1:2] and path.split("/")[1] in wardrobes:
                unreadable = True
                continue
            part, file = origin(project, path)
            file = file if part != "project" else SOURCES["dialog"]
            more = f" and {len(places) - 1} more places" if len(places) > 1 else ""
            fix = f"Change that page in {file}." if part not in ("minimap", "wardrobe") else f'This page is made by the kit: change "{part}" in mckit.json or update the kit.'
            add(level, "dialog", file, f"{path.split('/')[-1]} {places[0]}{more}: {message}", fix)
        if unreadable:
            add("note", "wardrobe", "mckit.json", "The menu of the wardrobe needs the resource pack; players without it see boxes there.", "Nothing to change. Leave the wardrobe out when many players refuse packs.")
        for note in parts["dialog"]["result"]["notes"]:
            add("warning", "dialog", SOURCES["dialog"], note, "Shorten the text or make its place wider, then look at the picture.")
    final = project.root / "build" / "joined" / "resourcepack"
    if (final / core_shader_kit.MANIFEST).is_file():
        try:
            problems = core_shader_kit.check(final, compile=True)
        except Exception as e:                                          # noqa: BLE001  no EGL, no driver, no display
            problems = core_shader_kit.check(final)
            skipped.append(f"compiling the shaders (no usable OpenGL driver here: {type(e).__name__})")
        for p in problems:
            if "was not made by the kit" in p and (theirs := origin(project, p.split()[0]))[0] == "extra":      # the build made sure that no effect of the kit needs it
                add("warning", "extra", theirs[1], f"{p.split()[0]} is a shader of another pack; it changes the picture for every player.", "Look at it in the game together with the effects of the project.")
                continue
            add("error", "shader", SOURCES["shader"], p, "One broken shader switches off every pack for the player. Remove the feature from shader/effects.json or update the kit.")
    if "map" in parts:
        m = parts["map"]["result"]
        for p in m["problems"]:
            serious = any(w in p for w in ("water", "lava", "leak", "open to the void"))
            add("error" if serious else "warning", "map", SOURCES["map"], p, "Correct it at these coordinates in map/spawn.py. Leaks: d.seal_water(m) after the last water.")
        for rule in m.get("plan", []):
            add("warning", "map", SOURCES["map"], f"The plan of the map: {rule}", f"Change PLAN in map/spawn.py and look at it with {command('plan')}.")
        for name in m["unreachable"]:
            add("warning", "map", SOURCES["map"], f"Nobody can walk from the arrival point to {name!r}.", "Move what stands in the way, or give the place a road. Leave it when it is meant to be out of reach.")
        if m.get("outside", 0) > 200:
            add("warning", "map", SOURCES["map"], f"{m['outside']} blocks were placed outside the map and are lost.", "Make Map(width, height, depth) larger or move the building inwards.")
    with zipfile.ZipFile(data) as z:
        worlds = {"minecraft:overworld", "minecraft:the_nether", "minecraft:the_end"} | {f"{n.split('/')[1]}:{n.split('/dimension/', 1)[1].removesuffix('.json')}" for n in z.namelist() if n.startswith("data/") and n.split("/")[2] == "dimension"}
    for gate in state["facts"].get("gates", []):
        if gate.get("moved"):
            add("warning", "map", "mckit.json", f"The gate {gate['label']!r}: {gate['moved']}", 'Write a free place into "gates", or leave it when that place is right.')
        if gate["kind"] == "far" and gate["world"] not in worlds:
            add("warning", "map", "mckit.json", f"The gate {gate['label']!r} leads to the world {gate['world']}, which this project does not bring.", "It has to exist on the server under this name. Until then players stay where they are and are told so.")
        if gate["kind"] == "server":
            add("note", "map", "mckit.json", f"The gate {gate['label']!r} asks the player and then sends /server {gate['server']}.", f"This needs a proxy (Velocity or BungeeCord) that knows a server called {gate['server']}. On a single server nothing happens.")
    if any(q["kind"] == "buy" for q in parts.get("quests", {}).get("result", {}).get("quests", [])):
        shop = project.root / f"extra/datapack/data/{project.ns}/function/shop/buy.mcfunction"
        if not shop.is_file() or f"{project.ns}.bought" not in shop.read_text(encoding="utf-8"):
            add("error", "quests", str(shop.relative_to(project.root).as_posix()), "The buy quest can never be finished: the shop does not count what is bought.", f"Add this line after the coins are taken: scoreboard players add @s {project.ns}.bought 1")
    for level, part, file, problem, fix in mckit_sense.findings(project):
        add(level, part, file, problem, fix)
    for ask in state["facts"].get("asks", []):                          # what the translation for a newer version left open
        add("note" if ask["do"].startswith("Nothing to do") else "warning", "version", ask["file"], ask["problem"], ask["do"])
    if "plugin" in parts and parts["plugin"]["result"].get("waiting"):
        add("warning", "plugin", SOURCES["plugin"], "The plugin is not compiled, so there is no jar in the results.", parts["plugin"]["result"]["waiting"])
    for part in ("pack", "dialog", "quests"):
        if part in parts and len(project.languages) > 1:
            gaps: list = []
            translations(project, json.loads(project.source(part).read_text(encoding="utf-8-sig")), "", gaps)
            for where, missing in gaps:
                add("warning", part, SOURCES[part], f"{where} has no text for {', '.join(missing)}.", "Add the translation.")
    size = state["facts"]["size"]
    if size > 250 * 2**20:
        add("error", "project", f"{project.results}/", f"The resource pack has {size / 2**20:.0f} MB; the game refuses more than 250 MB.", "Remove large pictures or sounds.")
    elif size > 50 * 2**20:
        add("warning", "project", f"{project.results}/", f"The resource pack has {size / 2**20:.0f} MB; players on slow lines wait long.", "Make sounds shorter and pictures smaller.")
    return sorted(found, key=lambda f: (ORDER[f["level"]], f["part"], f["problem"])), skipped


def deep(project: Project, versions: str = "", accept: bool = False) -> tuple[list[dict], dict[str, dict]]:
    """(findings, {version: {"starts", "seconds", "complaints"}}). `versions` as in official_server --mc; empty: the version of the project."""
    import official_server
    mine = project.config.get("minecraft", MINECRAFT)
    wanted = official_server.wanted(versions or mine)
    said_yes = project.root / "server" / "eula.txt"                     # mckit try --accept-eula: the same text, the same user
    official_server.agreed(accept or said_yes.is_file() and "eula=true" in said_yes.read_text(encoding="utf-8", errors="replace"))
    pack, found, answers = project.root / project.results / f"{project.ns}-data.zip", [], {}
    for version in wanted:
        say(f"Starting the official server {version} with the finished data pack, 10 to 60 seconds ...")
        result = official_server.check([pack], version)
        answers[version] = {"starts": result["starts"], "seconds": result["seconds"], "complaints": len(result["findings"])}
        same: dict[tuple, list] = {}                                    # a hundred files with the same fault are one thing to do
        for f in result["findings"]:
            part, file = origin(project, f["file"]) if f["file"] else ("project", "mckit.json")
            same.setdefault((part, file, f["sentence"], f["do"]), []).append(f)
        for (part, file, sentence, do), those in same.items():
            first = those[0]
            where = first["file"] + (f" line {first['line']}" if first["line"] else "") if first["file"] else "the server"
            more = f" and {len(those) - 1} more like it" if len(those) > 1 else ""
            fix = do
            if "pack_port.py all" in do and part == "extra":
                fix = do.replace("PACK", file)
            elif "pack_port.py all" in do:
                fix = f"The project is made for {mine}. Move it: {command(f'version {version}')}" if mine != version else f"Write it in the new form in {file}; chapter 5 of references/moving-between-versions.md shows both."
            found.append({"level": "error" if first["file"] or not result["starts"] else "warning", "part": part, "file": file,
                          "problem": f"Minecraft {version} {'does not start with this' if not result['starts'] else 'does not take this'}: {where}{more}: {sentence}",
                          "fix": fix})
    return found, answers


def check(project: Project, state: dict, as_json: bool = False, vanilla: str | None = None, ask: str | None = None, accept: bool = False) -> int:
    """`ask`: None, or the versions whose official server shall read the finished data pack too, "" for the one of the project."""
    if vanilla and not Path(vanilla).exists():
        raise Stop(f"There is no file {vanilla}.", "Give the path of your client.jar; it is in .minecraft/versions/1.21.11/.")
    found, skipped = findings(project, state, vanilla)
    answers: dict[str, dict] = {}
    if ask is not None:
        with contextlib.redirect_stdout(sys.stderr) if as_json else contextlib.nullcontext():
            more, answers = deep(project, ask, accept)
        found = sorted([*found, *more], key=lambda f: (ORDER[f["level"]], f["part"], f["problem"]))
    count = {k: sum(f["level"] == k for f in found) for k in ORDER}
    state = project.state()
    state.setdefault("done", {})["check"] = state["joined"]
    state["check"] = {**count, "skipped": skipped, **({"official_server": answers} if answers else {})}
    write_json(project.root / "build" / "state.json", state)
    import mckit_build
    gates = mckit_build.gate_line(state)
    if as_json:
        waiting = [g["label"] for g in state["facts"].get("gates", []) if g["kind"] == "open"]
        say(json.dumps({"counts": count, "findings": found, "not_checked": skipped, "gates_without_target": waiting, **({"official_server": answers} if answers else {})}, ensure_ascii=False, indent=2))
        return 1 if count["error"] else 0
    if count["error"]:
        say(f"Not ready: {count['error']} thing{'s' * (count['error'] > 1)} would break in the game" + (f", {count['warning']} more to look at." if count["warning"] else "."))
    else:
        say("Ready: nothing would break." + (f" {count['warning']} thing{'s' * (count['warning'] > 1)} to look at." if count["warning"] else ""))
    for version, told in answers.items():
        say(f"The official server {version} " + ("does not start with the data pack." if not told["starts"] else f"took the data pack without a complaint ({told['seconds']:.0f} s)." if not told["complaints"] else f"starts, but complains about {told['complaints']} thing{'s' * (told['complaints'] > 1)}."))
    shown = [f for f in found if f["level"] != "note"][:12]
    for i, f in enumerate(shown, 1):
        say(f"\n{i}. {LABEL[f['level']]}  {f['part']}  ({f['file']})\n   {f['problem']}\n   -> {f['fix']}")
    rest = len(found) - len(shown)
    if rest:
        say(f"\n{rest} smaller ones: {command('check --json')}")
    if gates:
        say(f"\n{gates}")
    if skipped:
        say("\nNot checked: " + "; ".join(skipped) + ".")
    say(f"\nNext: {'correct number 1, then ' + command('check') if count['error'] else command('try --smoke --accept-eula') + '   (starts a real server and tests loading)'}")
    return 1 if count["error"] else 0
