#!/usr/bin/env python3
"""One project, one theme, one command: resource pack, dialogs, effects, map and plugin of a Minecraft server.

    mckit.py new "Jungle Temple" --theme "jungle temple"     folder with a working starter in that theme
    mckit.py plan "op prison for 40 players"                 which kind of server that is, what is ready, what is missing, what to ask
    mckit.py plan                                            drawing of the map before a block is set, and what its rules say
    mckit.py add daily,skills,scene                          a gift a day, skills, music and sounds, all without a plugin
    mckit.py get christmas-furniture                         a finished piece of the website, into the project
    mckit.py build                                           builds what changed, joins everything into release/
    mckit.py look                                            look/preview.html and look/sheet.jpg: see all of it
    mckit.py check                                           what is wrong, most important first, with the fix
    mckit.py try --accept-eula                               local test server; join "localhost" in the game
    mckit.py ship                                            INSTALL.md and a zip to hand over
    mckit.py deploy                                          plan and do the installation on the user's server
    mckit.py undo                                            back to the version before the last change
    mckit.py version 26.3                                    the project for another Minecraft version; version 1.21.11 is the way back

Run status at any time: it says what changed and what to do next. Guide: references/project-workflow.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mckit_project import GAME_LANGUAGE, PARTS, PLATFORMS, SOURCES, Project, Stop, command, need_pictures, say, slug, write_json  # noqa: E402


# What `add` can write besides the parts: ready functions in extra/ that need no plugin, made again when their description changes.
READY = ("daily", "skills", "scene")
SWITCHED = ("minimap", "wardrobe")                                         # drawn by the build itself: "minimap": true in mckit.json
# Words that stand beside the name of a ready thing and are answered with it: "điểm danh nhận quà", "login rewards".
BESIDE = {"daily": {"qua", "nhan", "tang", "thuong", "phan", "ngay", "moi", "hang", "gift", "gifts", "reward", "rewards", "login", "bonus"}, "skills": {"cay", "bang", "diem", "nang", "cap", "tree", "points", "upgrade", "upgrades"},
          "scene": {"nen", "phat", "background", "ambient", "effects"}, "minimap": {"goc", "hud", "corner"}, "wardrobe": {"doi", "thay", "clothes"}}
SAME = {"music": "scene", "sounds": "scene", "sound": "scene", "furniture": "scene", "gift": "daily", "gifts": "daily", "skill": "skills"}


def built(project: Project, quiet: bool = False, everything: bool = False) -> dict:
    """Build, with the ready functions of extra/ brought up to date first. Places of the map are only known after the map was built."""
    import mckit_build
    import mckit_history
    import mckit_pages
    import mckit_scene
    note = (lambda text: None) if quiet else say
    before = max((number for number, _ in mckit_history.steps(project)), default=0)
    mckit_pages.refresh(project, note)
    state = mckit_build.build(project, everything, quiet=quiet)
    if mckit_scene.refresh(project, state, note):
        known = [number for number, _ in mckit_history.steps(project)]
        state = mckit_build.build(project, quiet=True)
        one_step(project, known, before)
    return state


def one_step(project: Project, known: list[int], before: int) -> None:
    """Two builds of one change are one step back for undo: the half-finished one in the middle goes."""
    import mckit_history
    now = mckit_history.steps(project)
    if len(known) < 2 or known[-1] == before or now[-1][0] == known[-1]:
        return                                                          # the first build changed nothing, or the second one did not
    folder, last = project.root / "history", now[-1]
    middle = next(state for number, state in now if number == known[-1])
    write_json(folder / f"{last[0]}.json", {**last[1], "changed": sorted({*middle["changed"], *last[1]["changed"]})})
    (folder / f"{known[-1]}.json").unlink()


def split(text: str) -> list[str]:
    return [x.strip().lower() for x in text.replace(" ", ",").split(",") if x.strip()]


def parts_of(text: str) -> list[str]:
    parts = split(text)
    wrong = [p for p in parts if p not in PARTS]
    if wrong or not parts:
        raise Stop(f"Unknown part {', '.join(wrong) or text!r}.", f"Choose from: {', '.join(PARTS)}. {command('add')} also knows {', '.join((*READY, *SWITCHED))}.")
    return parts


def meant(a, words: str) -> dict:
    """Which kind of server the wish means: the assistant's choice with --kind, else what the words say, else the name when it speaks of a server."""
    import server_kinds
    if a.kind:
        if a.kind not in server_kinds.table()["kinds"]:
            raise Stop(server_kinds.close(a.kind), f"Take one of: {', '.join(server_kinds.table()['kinds'])}.")
        return server_kinds.of(a.kind, words)
    found = server_kinds.read(words)
    named = server_kinds.read(a.name) if a.theme and not found["kind"] else found
    found = named if named["kind"] and named["speaks_of_a_server"] else found
    return found if found["how_sure"] != "guess" or found["speaks_of_a_server"] else {**found, "kind": None}      # "a lobby", "a farm": a place, no kind of server


def new(a) -> int:
    import mckit_map_starter
    import mckit_starter
    import mckit_version
    minecraft, why, theme = mckit_version.choose(a.theme if a.theme is not None else a.name, a.minecraft, a.server)
    if a.theme is not None:
        a.theme = theme                                                 # "26.3" is no word for a setting
    ns = a.namespace or slug(a.name)[:32].strip("_")
    if not ns or ns in ("minecraft", "mck"):
        raise Stop(f"No namespace can be made from the name {a.name!r}.", "Give one: --namespace my_server")
    if a.namespace and slug(a.namespace) != a.namespace:
        raise Stop(f"The namespace {a.namespace!r} does not work.", f"Use a-z, 0-9 and _, for example --namespace {slug(a.namespace) or 'my_server'}")
    import mckit_themes
    wish = f"{a.name} {a.theme or ''}"
    languages = split(a.languages or ("vi" if mckit_themes._vietnamese(mckit_themes.words(wish)) else "en"))
    if not languages or any(x not in GAME_LANGUAGE for x in languages):
        raise Stop(f"Unknown language in {a.languages!r}.", f"Choose from: {', '.join(GAME_LANGUAGE)}. Example: --languages en,vi")
    folder = Path(a.folder or slug(a.name).replace("_", "-") or ns).resolve()
    if folder.is_dir() and any(folder.iterdir()) and not (folder / "mckit.json").exists() and not a.folder:
        raise Stop(f"The folder {folder} exists and is not empty.", f'Choose another place with --folder NAME, or add --folder "{folder.name}" to use it; existing files stay.')
    whole = a.theme if a.theme is not None else a.name
    import mckit_themes
    import server_kinds
    import mckit_wish
    words = mckit_wish.look_text(whole)                                   # "map nhỏ" says how large the map is, "bang dt" who plays: no look, no minimap and no ice
    parts = parts_of(a.parts)
    found, speaks = meant(a, whole), languages[0]
    quests = server_kinds.quests_wanted(whole)
    game = " ".join(w for k in found["kinds"] if k["id"] == found["kind"] for w in k["words"]) if found["sure"] else ""
    one = mckit_themes.one_thing(words) if a.theme and not a.chosen and not (game and found["speaks_of_a_server"]) else None
    if one and not all(w in game for w in one["words"]):                    # "phá giường" is BedWars, no bed
        rows = [f"{x['thing']} ({', '.join(x['words'])}): read {x['guide']}" + (f"; finished piece {x['piece']} ({x['shows']}); in a project: {x['in_project']}" if x["piece"] else "; no finished piece") for x in (one, *one["also"])]
        raise Stop(f"The wish {whole!r} is one thing and no server look. Nothing was written.", "\n".join([*rows, f"Pieces that join come with {command('get NAME')}. When they want a whole server look as well, run the same command with --as and words of {command('themes')}."]))
    kind = server_kinds.table()["kinds"].get(found["kind"], {})
    if kind.get("support") == "none" and not a.chosen:                      # a project would only pretend to be that
        raise Stop(f"{server_kinds.sentence(found)} Nothing was written.", f"{kind['instead']['en']}\nTell the user: {server_kinds.sentence(found, speaks)} {kind['instead'].get(speaks, '')}\nWhen they want only a spawn and menus for it, run the same command with --as and words of {command('themes')}.")
    if a.theme and not a.chosen and not a.kind and found["kind"] and found["how_sure"] == "guess" and found["not_understood"] and not mckit_themes.resolve(words)[2]:      # one weak word, the rest unknown: no ground to build on
        unsure = {**found, "kind": None}
        raise Stop(f"{server_kinds.sentence(unsure)} Nothing was written.",
                   f"Ask the user: {server_kinds.sentence(unsure, speaks)}\nThe nearest kind would be {found['kind']} ({kind['title']['en']}), but that is only a guess. When you know what they mean: --kind for the kind of server ({', '.join(server_kinds.table()['kinds'])}), --as for the look.\n{mckit_themes.menu()}")
    look, added = server_kinds.look_words(words, found)
    if a.theme and not a.chosen and found["kind"] and not mckit_themes.resolve(look)[2] and found["not_understood"]:
        raise Stop(f"The kind of server is clear ({kind['title']['en']}), but how it should look is not: {', '.join(found['not_understood'])}. Nothing was written yet.",
                   f"You know what these words mean. Run the same command with --as and words of the list, or with --as \"{server_kinds.look_for(found)}\", which suits the kind.\n{mckit_themes.menu()}")
    if a.theme and not a.chosen and not found["kind"] and not mckit_themes.resolve(words)[2]:
        if found["speaks_of_a_server"] or found["wants_ideas"]:
            raise Stop(f"{server_kinds.sentence(found)} Nothing was written.", f"Ask the user: {server_kinds.sentence(found, speaks)}\nWhen you know what they mean: --kind for the kind of server ({', '.join(server_kinds.table()['kinds'])}), --as for the look.\n{mckit_themes.menu()}")
        raise Stop(f"No setting of the kit goes by the words {words!r}. You know what they mean: choose what comes closest. Nothing was written yet.",
                   f"Run the same command with --as and words of this list, for example --as \"xianxia keep mountain\"; --as neutral for none of them. Build the rest of the wish yourself afterwards.\n{mckit_themes.menu()}")
    if a.chosen and (strange := mckit_themes.resolve(a.chosen)[1]["unused"]):
        raise Stop(f"--as does not know: {', '.join(strange)}.", f"Take words of this list:\n{mckit_themes.menu()}")
    pictured = lambda text: {k: v for k, v in mckit_themes.resolve(text)[1].items() if k in ("name", "land", "colours", "mood")}
    choice = a.chosen or (look if found["kind"] and pictured(look) != pictured(words) else None)      # "sv prison" is no castle, "donut smp" no village of sweets
    if ("quests" in mckit_themes.resolve(choice or words)[1]["land"]["extra"] or quests or not a.chosen and any(f["id"] == "quests" for f in found["features"])) and "dialog" in parts and "quests" not in parts:
        parts.append("quests")
    project, made, brief = mckit_starter.create(folder, a.name, ns, whole, parts, languages, a.platform, a.style, [c if c.startswith("#") or not all(x in "0123456789abcdefABCDEF" for x in c) else "#" + c for c in split(a.colors)] if a.colors else None, choice, minecraft, quests and quests[0])
    import mckit_land
    setting_only = not a.kind and not found["speaks_of_a_server"] and bool(mckit_themes.resolve(words)[2])      # --theme xianxia names a look, "sv tu tiên" a game
    if "map" in project.parts and (kind.get("land") and found["confidence"] >= 0.5 and not setting_only or mckit_land.named(a.name, a.theme or "", a.chosen or "")):
        project.config["land"] = True
    if found["kind"] and found["confidence"] >= 0.5:
        project.config["kind"] = found["kind"]
    project.save()
    project.notes()
    say(f"{a.name} is ready in {folder}")
    say(f"  version Minecraft {minecraft}, because {why}. Another one: {command('version 1.21.11' if minecraft != '1.21.11' else 'version 26.3')}" if why[:1].islower() else f"  version Minecraft {minecraft}. {why}")
    for line in server_kinds.brief(found, speaks):
        say(line)
    if tools := server_kinds.two_tools(found):
        say(f"  tools   {tools}")
        if server_kinds.whole_server(found):
            say(f"          the server: {server_kinds.make_command(found['kind'], whole)}")
    if any(name in slug(a.name).split("_") for row in server_kinds.table()["kinds"].values() for name in row.get("like", {}) if " " not in name):
        say(f"  careful {a.name!r} holds the name of a server or film that exists. Take another name before strangers see it.")
    if choice and not a.chosen:
        why = "it suits this kind of server, the wish names no look" if added and set(added) >= set(choice.split()) else f"\"{' '.join(added)}\" because of the kind of server" if added else "the other words name the kind of server"
        say(f"  look    {choice}: {why}. Another one: delete the folder and use --as")
    say(f"  theme   {project.theme['name']}: colours {', '.join(f'{k} {v}' for k, v in project.theme['colors'].items())}; frames {project.theme['style']}")
    has_map = "map" in project.parts
    here = lambda what: has_map or what.endswith("setting") or what.startswith(("you do not want", "the living sky"))      # the rest speaks of the map
    said = [f"{what} ({', '.join(w)})" for what, w in brief["heard"].items() if here(what) and not set(w) <= set(added) and not (found["kind"] and "as the kind of server" in what)]
    if quests and "quests" in project.parts:
        said = [x for x in said if not x.startswith("quests (")] + [f"{min(quests[0], 3)} quest{'s' * (quests[0] > 1)} ({quests[1]})"]
    if brief["preset"]["small"] and has_map:
        said.append(f"a small map, less than half the usual ground ({server_kinds.size_words(whole)})")
    if project.config.get("land"):
        say("  land    a survival land with monsters, Nether and End behind the gate Survival; \"land\" in mckit.json, references/survival-land.md")
    if has_map:
        say(f"  map     layout {mckit_map_starter.choose(brief['preset'], f'{project.ns}/{project.name}')}; others that suit: {command('plan --options')}")
    say(f"  heard   {'; '.join(said) or ('no word about the look' if added else 'no word that names a setting, so this is the neutral one')}")
    if a.chosen:
        say(f"  chosen by you with --as. Compare with the wish {words!r}: what is missing you build yourself, or tell the user.")
    asked = asked_for(f"{a.name} {words}") if "dialog" in project.parts and not a.no_build else {}
    done = set().union(*asked.values())
    beside = done.union(*(BESIDE[name] for name in asked))
    told = {w for what, ws in brief["heard"].items() if here(what) for w in ws}
    beside |= {slug(w) for row in found["features"] if found["kind"] for w in row["words"].split()} | {slug(w) for row in found["kinds"] for words_ in row["words"] for w in words_.split()}      # named above
    left = [x for x in (without(w, done if " (see " in w else beside) for w in brief["unused"]) if x] + ([] if has_map else [w for what, ws in brief["heard"].items() if not here(what) for w in ws if w not in told])
    left = [w for w in left if w in found["not_understood"] or not (found["kind"] and any(c.isdigit() for c in w))]      # "30 người", "lớp 8a2"
    left = [w for w in left if not all(server_kinds.CIRCUMSTANCE.fullmatch(slug(x)) for x in w.partition(" (")[0].split())]      # phones and memory belong to the server, see tools above
    if not found["kind"]:                                                 # nobody spoke of them yet: "có chỗ câu cá"
        left += [f"{row['words']} ({server_kinds.label(row['id'])}: {server_kinds.STATE[server_kinds.have(row['id'])]})" for row in found["features"] if row["id"] != "quests" and server_kinds.have(row["id"]) != "yes" and row["words"] not in told and row["words"] not in " ".join(left) and not set(slug(row["words"]).split("_")) <= beside]
    left += not_done(whole, found, quests, "quests" in project.parts, has_map)
    left = [w for w in left if not any(w != x and f" {w} " in f" {x} " for x in left)]      # "tiny" and "tiny castle"
    if not a.chosen and has_map:
        left += [f"{w} (chose the setting; no such creature is on the map, references/models-and-animation.md)" for w in mckit_wish.creatures(words) if w in told and w not in " ".join(left)]
        left += [f"{w} (the starter does nothing special for it)" for w in mckit_wish.only_mood(words, brief["preset"]["name"])]
    gaps = server_kinds.missing(found["kind"], found["features"])
    open_words = [w for w in found["not_understood"] if choice and not a.chosen and w not in left]      # the look was made without them
    if left or open_words:
        say(f"  not in it yet: {', '.join(dict.fromkeys([*left, *open_words]))}. Build these yourself or tell the user; if the setting itself is wrong, delete the folder and use --as.")
    elif gaps:
        say(f"  not in it yet: what this kind of server is missing, {len(gaps)} thing{'s' * (len(gaps) > 1)}, see above{'. The words about the look were used' if said else ''}")
    elif found["speaks_of_a_server"] and not found["kind"]:
        say("  not in it yet: the kind of server is not known, see above. The words about the look were used")
    elif not a.chosen:
        say("  not in it yet: nothing, every word was used")
    if words_for := [w for w in server_kinds.adds(found["kind"], found["features"]) if w not in asked and w not in project.parts and (w != "minimap" or has_map)] if found["kind"] else []:
        say(f"  suits it {command('add ' + ','.join(words_for))}")
    if kind.get("base"):
        say(f"  plugins {server_kinds.plan_command(found['kind'])}")
    say("  notes   AGENTS.md and CLAUDE.md, so that the next session finds this kit")
    for f in made[1:]:
        if f.name not in (".gitignore",):
            say(f"  yours   {f.relative_to(folder).as_posix()}")
    if a.no_build:
        say(f"\nNext: go into the folder and run  {command('build')}")
        return 0
    import mckit_build
    import mckit_pages
    say("\nFirst build:")
    state = built(project)
    if "map" not in project.parts:
        asked.pop("minimap", None)
    for name in asked:
        switch_on(project, name) if name in SWITCHED else mckit_pages.add(project, name) if name in mckit_pages.PAGES else add_scene(project)
    if asked:
        say(f"  added because the wish names it: {', '.join(asked)}")
        state = built(project, quiet=True)
    if gates := mckit_build.gate_line(state):
        say(f"\n{gates}")
    say(f"\nNext: cd {folder.name if folder.parent == Path.cwd() else folder}   then   {command('look')}")
    return 0


def not_done(whole: str, found: dict, quests, with_quests: bool, has_map: bool) -> list[str]:
    """Sizes and numbers of the wish that the starter does not follow, each with what to do about it."""
    import server_kinds
    out, size = [], found["options"].get("map")
    if size == "large" or size and not has_map:
        out.append(f"{server_kinds.size_words(whole)} (" + ("the map has its usual size, about 170 blocks; larger: PLAN in map/spawn.py, references/map-building.md" if has_map else "this project has no map") + ")")
    if quests and not with_quests:
        out.append(f"{quests[1]} ({command('add quests')})")
    elif quests and quests[0] > 3:
        out.append(f"{quests[1]} (three are written; add the others in quests/quests.json, nine at most)")
    if "mana" in themes_words(whole):
        out.append("mana (the bar is there and shows the score mana, but no spell uses it yet)")
    return out + [f"{x} (" + ("the starter does not count" if number else 'the starter has one size for it; "small map" makes the whole map smaller') + ")" for x, number in server_kinds.not_counted(whole)]


def themes_words(text: str) -> set[str]:
    import mckit_themes
    return {w.text for w in mckit_themes.words(text)}


def asked_for(wish: str) -> dict[str, set[str]]:
    """Which of the ready things the user's own words ask for: name -> those words."""
    text = re.sub(r" (no|not|without|khong|khong co|khong can|dung) \w+( \w+)?", " ", f" {slug(wish).replace('_', ' ')} ")
    words = {"daily": ("daily", "diem danh", "check in", "checkin", "qua hang ngay"), "skills": ("skill", "skills", "ky nang"), "scene": ("music", "background music", "nhac", "nhac nen", "am thanh", "sounds"),
             "minimap": ("minimap", "mini map", "ban do nho", "waypoint", "waypoints"), "wardrobe": ("wardrobe", "custom skin", "trang phuc")}
    if "tủ đồ" in wish.lower() or slug(wish) == wish.lower().replace(" ", "_") and " tu do" in text:      # with accents "tự do" means free
        words["wardrobe"] += ("tu do",)
    found = {name: {x for w in known if f" {w} " in text for x in w.split()} for name, known in words.items()}
    return {name: said for name, said in found.items() if said}


def without(phrase: str, done: set[str]) -> str:
    """A phrase of the wish without the words that something was made for."""
    words, _, guide = phrase.partition(" (")
    left = [w for w in words.split() if slug(w) not in done]
    return "" if not left else phrase if len(left) == len(words.split()) else " ".join(left) + (f" ({guide}" if guide else "")


def add_scene(project: Project) -> bool:
    import mckit_scene
    return mckit_scene.add(project, built(project, quiet=True))


def add_ready(project: Project, name: str) -> None:
    import mckit_pages
    made = mckit_pages.add(project, name) if name in mckit_pages.PAGES else add_scene(project)
    file = f"extra/{name}/{name}.json"
    say(f"Added {name}. Yours: {file}" + (", and the page in dialog/menu.json" if name in mckit_pages.PAGES else "") + ". It works without a plugin." if made else f"{name} is already there: change {file} and build.")


def switch_on(project: Project, name: str) -> None:
    if project.config.get(name):
        return say(f"{name} is already there: \"{name}\" in mckit.json")
    if name == "minimap" and "map" not in project.parts:
        raise Stop("A minimap needs the map of this project.", f"Add the map first: {command('add map,minimap')}")
    project.config[name] = True
    project.save()
    say(f"Added {name}: \"{name}\": true in mckit.json. The build draws it and joins it with the pack. Own places or clothes: references/minimap-waypoints-wardrobe.md.")


def add(a) -> int:
    import mckit_starter
    import mckit_themes
    project = Project.find(a.project)
    menu = project.source("dialog")
    import server_kinds
    preset = mckit_starter.preset_of(project)
    quests = server_kinds.quests_wanted(project.theme.get("name", ""))
    project.config.setdefault("npc", preset["npc"][0])
    untouched = menu.is_file() and menu.read_text(encoding="utf-8") == mckit_starter.as_json(mckit_starter.dialog(project, preset, project.parts))
    goods = project.source("pack")
    first_pack = goods.is_file() and goods.read_text(encoding="utf-8") == mckit_starter.as_json(mckit_starter.pack(project, preset))
    wanted = [SAME.get(x, x) for x in split(a.part)]
    ready = [x for x in dict.fromkeys(wanted) if x in READY]
    switched = [x for x in dict.fromkeys(wanted) if x in SWITCHED]
    rest = [x for x in wanted if x not in (*READY, *SWITCHED)]
    for name in switched:
        switch_on(project, name)
    for part in parts_of(",".join(rest)) if rest or not (ready or switched) else []:
        if part in project.parts and project.source(part).exists():
            say(f"{part} is already there: {SOURCES[part]}")
            continue
        if part not in project.parts:
            project.parts = [p for p in PARTS if p in (*project.parts, part)]
            project.config["parts"] = project.parts
        if part == "quests" and first_pack and "map" in project.parts:       # the quest hides a thing of its own, no thing of the shop
            goods.write_text(mckit_starter.as_json(mckit_starter.pack(project, preset)), encoding="utf-8", newline="\n")
            say("  The items were still the starter, so they got the thing that the first quest hides.")
        made = mckit_starter.write_part(project, part, preset, project.parts, quests and quests[0])
        project.save()
        say(f"Added {part}: " + ", ".join(f.relative_to(project.root).as_posix() for f in made))
        if untouched and part in ("pack", "map", "quests"):
            menu.write_text(mckit_starter.as_json(mckit_starter.dialog(project, preset, project.parts)), encoding="utf-8", newline="\n")
            say("  The menu was still the starter, so it got a card for it.")
        elif part in ("pack", "map") and menu.exists():
            say(f"  dialog/menu.json has your own changes and stays. Buttons can use {project.ns + ':shop/buy' if part == 'pack' else project.ns + ':map/go/<place>'}.")
    for name in ready:
        add_ready(project, name)
    say(f"\nNext: {command('build')}")
    return 0


def themes(a) -> int:
    import mckit_themes
    say("Any words work; these are the settings behind them, and what each one recognises.\n")
    for name, p in mckit_themes.PRESETS.items():
        say(f"  {name:10} {' '.join(p['words'][:9])}")
    say("\nWords for the place work with every setting:")
    for title, table in (("landmark", mckit_themes.LANDMARK), ("ground", mckit_themes.GROUND), ("on the map", {**mckit_themes.EXTRA, **mckit_themes.THINGS}), ("layout", mckit_themes.LAYOUT)):
        say(f"  {title:10} " + "; ".join(f"{k}: {' '.join(v.split()[:4])}" for k, v in table.items()))
    say(f'Own colours: {command("new")} "Name" --theme "words" --colors "#accent,#deep,#frame,#glow"')
    return 0


def status(a) -> int:
    import mckit_build
    project = Project.find(a.project)
    todo, stale, keys = mckit_build.changes(project)
    state = project.state()
    say(f"{project.name}   {project.root}\n  theme {project.theme.get('name')}, Minecraft {project.config.get('minecraft', '1.21.11')}, {project.platform}, {', '.join(project.languages)}")
    missing = [p for p in project.parts if p not in keys]
    for part in project.parts:
        result = state.get("parts", {}).get(part, {}).get("result", {})
        what = f"file missing: {SOURCES[part]}" if part in missing else "changed since the last build" if part in todo and result else "not built yet" if part in todo else result.get("summary", "")
        say(f"  {part:7} {what}")
    for part in PARTS:
        if part not in project.parts:
            say(f"  {part:7} -")
    say("\nNext: " + next_step(project, missing, stale, state))
    return 0


def next_step(project: Project, missing: list[str], stale: bool, state: dict) -> str:
    """The one sensible thing to do now."""
    from mckit_look import looked
    done = state.get("done", {})
    joined = state.get("joined")
    if missing:
        return f"{command('add ' + missing[0])}   (its file is missing)"
    if stale:
        return f"{command('build')}   (something changed)"
    if not looked(project, state):
        return f"{command('look')}   (see it before you go on)"
    if done.get("check") != joined:
        return f"{command('check')}   (find mistakes before the game does)"
    if done.get("try") != joined:
        return f"{command('try --accept-eula')}   (walk through it; the flag accepts the Minecraft EULA for the user, so ask first)"
    if done.get("ship") != joined:
        return f"{command('ship')}   (make the package for your server)"
    return "everything is built, checked, tried and packed. Change a file and run build again."


def put_aside(path: Path) -> Path:
    """A copy beside the file under a name that is still free. A copy made earlier is never written over; the same content is kept once."""
    body, number = path.read_bytes(), 1
    while True:
        copy = path.with_name(f"{path.stem}-before{'' if number == 1 else f'-{number}'}{path.suffix}")
        if not copy.exists():
            copy.write_bytes(body)
        if copy.read_bytes() == body:
            return copy
        number += 1


def plan_server(words: str, kind: str | None) -> int:
    """What a wish for a server means: understood, ready, missing, the questions. No project is needed and nothing is written."""
    import mckit_themes
    import mckit_wish
    import server_kinds
    language = "vi" if mckit_themes._vietnamese(mckit_themes.words(words)) else "en"
    if kind and kind not in server_kinds.table()["kinds"]:
        raise Stop(server_kinds.close(kind), f"Take one of: {', '.join(server_kinds.table()['kinds'])}.")
    found = server_kinds.of(kind, words) if kind else server_kinds.read(words)
    say("\n".join(server_kinds.report(found, language)))
    look = command("new " + json.dumps("NAME") + " --theme " + json.dumps(words, ensure_ascii=False))
    if found["kind"] and server_kinds.table()["kinds"][found["kind"]]["support"] != "none":
        if server_kinds.whole_server(found):
            say(f'\nTwo tools: {server_kinds.two_tools(found)}\nNext: tell the user the sentence behind "say", then the server:  {server_kinds.make_command(found["kind"], words)}\n      and its look:  {look}')
        else:
            say(f'\nNext: tell the user the sentence behind "say", then  {look}')
    elif not found["kind"] and not found["wants_ideas"]:
        if found["speaks_of_a_server"] or found["options"].get("phones"):
            say(f"\nNext: ask the question above. {server_kinds.two_tools(found)}".rstrip())
        elif mckit_themes.resolve(mckit_wish.look_text(words))[2]:
            say(f"\nNext: {look}")
    return 0


def run_plan(a) -> int:
    """Draws the plan of the map, compares layouts, or starts the map again with another one. With words: what a wish for a server means."""
    if a.words:
        return plan_server(" ".join(a.words), a.kind)
    import map_plan
    import mckit_build
    import mckit_map_starter
    import mckit_starter
    project = Project.find(a.project)
    if "map" not in project.parts:
        raise Stop("This project has no map.", f"Add one: {command('add map')}")
    out, path = project.generated("look"), project.source("map")
    preset = mckit_starter.preset_of(project)
    if a.use and a.use not in map_plan.LAYOUTS:
        raise Stop(f"There is no layout {a.use!r}.", f"Choose from: {', '.join(map_plan.LAYOUTS)}.")
    if a.options:
        from PIL import Image
        try:
            now = map_plan.of_file(path).layout
        except (ValueError, OSError):                                       # a map of their own, without a plan
            now = None
        usual = mckit_map_starter.offers(preset, now)
        plans = [mckit_map_starter.plan_of(preset, f"{project.ns}/{project.name}", x) for x in usual]
        drawings = [map_plan.draw(plan, 900, x) for plan, x in zip(plans, usual)]
        sheet = Image.new("RGB", (sum(d.width for d in drawings), max(d.height for d in drawings)), "#F6F7F9")
        x = 0
        for d in drawings:
            sheet.paste(d, (x, 0))
            x += d.width
        scale = min(1, 2000 / sheet.width)
        sheet.resize((round(sheet.width * scale), round(sheet.height * scale)), Image.LANCZOS).save(out / "plans.png")
        say("Layouts that suit this setting:")
        for x, plan in zip(usual, plans):
            wide, deep = plan.reach()
            say(f"  {x:10} {2 * wide} x {2 * deep}{', the map has it now' if x == now else ''}: {map_plan.LAYOUTS[x][1]}")
        other = next(x for x in usual if x != now)
        say(f"Picture: {out / 'plans.png'}\nNext: show it to the user, then  {command('plan --use ' + other)}   (or another of these; the old map/spawn.py is kept)")
        return 0
    if a.use:
        before = put_aside(path) if path.exists() else None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(mckit_map_starter.source(preset, project.ns, project.name, project.languages[0], a.use), encoding="utf-8", newline="\n")
        say(f"map/spawn.py starts again with the layout {a.use}." + (f" The old file is map/{before.name}." if before else ""))
    try:
        found = mckit_build.draw_plan(project, map_plan.of_file(path), out / "plan.png")
    except (ValueError, OSError) as error:
        raise Stop(str(error) + ".", f"Start the map again from a plan: {command('plan --use plaza')} (the old file is kept), or go on without one.") from None
    say(f"Plan: {out / 'plan.png'}")
    for text in found:
        say(f"  to fix  {text}")
    say(f"\nNext: {'change PLAN in map/spawn.py and run plan again' if found else 'show the plan to the user; when it is right: ' + command('build')}")
    return 1 if found else 0


def run_build(a) -> int:
    project = Project.find(a.project)
    built(project, everything=a.all)
    say(f"\nNext: {command('look')}")
    return 0


def run_look(a) -> int:
    import mckit_look
    project = Project.find(a.project)
    return mckit_look.look(project, built(project, quiet=True), a.open, split(a.only) if a.only else None)


def run_check(a) -> int:
    import mckit_check
    project = Project.find(a.project)
    return mckit_check.check(project, built(project, quiet=True), a.json, a.vanilla, a.deep, a.accept_eula)


def run_version(a) -> int:
    import mckit_version
    project = Project.find(a.project)
    if not a.to:
        return mckit_version.tell(project)
    if mckit_version.move(project, a.to):
        built(Project.load(project.root))
        mckit_version.after(Project.load(project.root))
    return 0


def run_try(a) -> int:
    import mckit_try
    project = Project.find(a.project)
    if a.stop:
        return mckit_try.stop(project)
    built(project, quiet=True)
    return mckit_try.run(project, a)


def run_undo(a) -> int:
    import mckit_history
    project = Project.find(a.project)
    result = mckit_history.undo_only(project, a.only) if a.only else mckit_history.undo(project, a.to, a.list)
    if not a.list:
        built(Project.load(project.root))
    return result


def run_prepare(a) -> int:
    import mckit_prepare
    return mckit_prepare.prepare(a.java, a.report, a.json)


def run_deploy(a) -> int:
    import mckit_deploy
    project = Project.find(a.project)
    if not (a.rollback or a.key):
        built(project, quiet=True)
    return mckit_deploy.deploy(project, a)


def run_get(a) -> int:
    import mckit_finished
    return mckit_finished.get(Project.find(a.project), a.name, a.folder)


def run_ship(a) -> int:
    import mckit_ship
    project = Project.find(a.project)
    return mckit_ship.ship(project, built(project, quiet=True), a.force, a.server, a.pack_url, a.paper)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="mckit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True, metavar="COMMAND")

    def one(name, run, text, project=True):
        c = sub.add_parser(name, help=text, description=text)
        c.set_defaults(run=run)
        if project:
            c.add_argument("--project", metavar="FOLDER", help="project folder; default: this folder or the first one above it with mckit.json")
        return c
    c = one("new", new, "make a project folder with a working starter", False)
    c.add_argument("name", help='name of the server or project, for example "Jungle Temple"')
    c.add_argument("--theme", metavar="WORDS", help='any words: "jungle temple", "cyberpunk market", "winter castle"; default: the name')
    c.add_argument("--parts", default="pack,dialog,shader,map", help="any of pack,dialog,quests,shader,map,plugin (default: %(default)s; the word quests in the theme adds quests)")
    c.add_argument("--languages", help="for example en,vi; the first is the default. Without it: the language of the wish")
    c.add_argument("--platform", default="paper", choices=PLATFORMS)
    c.add_argument("--as", dest="chosen", metavar="WORDS", help='your choice when the kit does not know the words of the wish: words of "themes", for example "xianxia keep mountain lanterns red"')
    c.add_argument("--kind", metavar="KIND", help="your choice when the kit does not know which kind of server is meant: an id of server_kinds.py --list, for example towny")
    c.add_argument("--colors", metavar="LIST", help='own colours "accent,deep,frame,glow,page", as many as you like: "#E0357F,#1E1A24"')
    c.add_argument("--style", choices=("timber", "bough", "scroll", "ruin", "iron", "brass", "lacquered", "candy", "frost", "bone", "hull", "gilt", "tome", "reef", "fantasy", "tech", "stone", "parchment", "neon", "minimal", "lacquer"), help="shape of windows and buttons; default: fits the theme")
    c.add_argument("--minecraft", metavar="VERSION", help="26.3 or 1.21.11, as a trial 26.4.1; default: what the wish or --server says, otherwise the version most servers run")
    c.add_argument("--server", metavar="WHERE", help="folder or address of the server it is for: the project takes its version")
    c.add_argument("--namespace", help="id used in commands, a-z 0-9 _; default: made from the name")
    c.add_argument("--folder", help="where to put it; default: the name")
    c.add_argument("--no-build", action="store_true", help="only write the files")
    c = one("add", add, "add a part (pack, dialog, quests, shader, map, plugin) or something ready that needs no plugin: daily, skills, scene")
    c.add_argument("part", help="daily: a gift a day; skills: levels the player buys; scene (also: music, sounds, furniture): what happens at places of the map")
    c = one("get", run_get, "take a finished piece of MCKit's website into the project: furniture, kill effects, skies, characters")
    c.add_argument("name", help="for example christmas-furniture; the list is in references/project-workflow.md")
    c.add_argument("--from", dest="folder", metavar="FOLDER", help="take the file from this folder instead of downloading it")
    one("themes", themes, "list the settings that new knows", False)
    one("status", status, "what exists, what changed, what to do next")
    c = one("plan", run_plan, "draw the plan of the map before building it: places, ways, levels, sight line, rules. With words: what a wish for a server means, what is ready and what is missing")
    c.add_argument("words", nargs="*", metavar="WISH", help='a wish for a server, for example "sv towny 30 người": says what was understood, writes nothing')
    c.add_argument("--kind", help="with words: your choice of the kind of server")
    c.add_argument("--options", action="store_true", help="draw every layout that suits the setting, to choose from")
    c.add_argument("--use", metavar="LAYOUT", help="start map/spawn.py again with this layout; every old file is kept beside it")
    c = one("build", run_build, "build what changed and join everything in release/")
    c.add_argument("--all", action="store_true", help="build every part again")
    c = one("look", run_look, "draw everything into look/preview.html and look/sheet.jpg")
    c.add_argument("--only", metavar="PARTS", help="for example pack,map; the rest keeps its last picture")
    c.add_argument("--open", action="store_true", help="open the page in the browser")
    c = one("check", run_check, "run every validator; exit code 1 when something would break")
    c.add_argument("--json", action="store_true")
    c.add_argument("--vanilla", metavar="CLIENT_JAR", help="your client.jar, to check names of vanilla files too")
    c.add_argument("--deep", nargs="?", const="", metavar="VERSIONS", help="also start the official server once with the finished data pack, for example --deep 26.3")
    c.add_argument("--accept-eula", action="store_true", help="you agree to the Minecraft EULA; needed for --deep")
    c = one("version", run_version, "which Minecraft version the project is for; with a version: move it there, or back")
    c.add_argument("to", nargs="?", metavar="VERSION", help="for example 26.3 or 1.21.11")
    c = one("try", run_try, "local Paper server with the project installed; join localhost")
    c.add_argument("--accept-eula", action="store_true", help="you accept the Minecraft EULA, https://aka.ms/MinecraftEULA")
    c.add_argument("--player", metavar="NAME", help="who gets operator rights and the test kit; default: the first one to join")
    c.add_argument("--guest", metavar="NAME", help="this player never gets operator rights and no test kit, and finds the server as finished ones are")
    c.add_argument("--fresh-copy", action="store_true", help="worlds nobody has been in, only for this start; the test world is not touched")
    c.add_argument("--smoke", action="store_true", help="start, let a pretended player try everything once, stop, report; about a minute, nobody has to join")
    c.add_argument("--offline", action="store_true", help="accept players without a Minecraft login; still only from this computer")
    c.add_argument("--port", type=int, default=25565)
    c.add_argument("--memory", default="1G", metavar="SIZE", help="memory for the server, default %(default)s")
    c.add_argument("--paper", metavar="JAR", help="use this Paper jar instead of downloading one")
    c.add_argument("--fresh", action="store_true", help="start with a new world; the old one is kept in server/old-worlds")
    c.add_argument("--stop", action="store_true", help="stop the test server of this project")
    c = one("deploy", run_deploy, "put the project on the user's server: shows a plan first, acts only with the code of the plan")
    c.add_argument("--panel", metavar="URL", help="web address of a Pterodactyl or Pelican panel")
    c.add_argument("--server", metavar="ID", help="which server of the panel, when the key opens several")
    c.add_argument("--sftp", metavar="NAME@HOST:PORT", help="files only, for a server without such a panel")
    c.add_argument("--folder", metavar="PATH", help="a server folder on this computer; the server must be stopped")
    c.add_argument("--key", action="store_true", help="make the private file for the key and say what the user has to do")
    c.add_argument("--pack-url", metavar="LINK", help="direct download link of the resource pack")
    c.add_argument("--keep-world", action="store_true", help="only the data pack, into the present world; no map")
    c.add_argument("--new-map", action="store_true", help="replace a spawn world that was uploaded earlier; the old one is moved aside")
    c.add_argument("--yes", metavar="CODE", help="do it; the code is printed with the plan")
    c.add_argument("--stopped", action="store_true", help="with --sftp: the user has stopped the server")
    c.add_argument("--rollback", action="store_true", help="put the server back to how it was before the last deploy")
    c = one("undo", run_undo, "go back to the version before the last change")
    c.add_argument("--list", action="store_true", help="show the versions that were kept")
    c.add_argument("--to", type=int, metavar="NUMBER", help="go to this version")
    c.add_argument("--only", metavar="WHAT", help="bring back one thing and keep the rest: colors, theme, pack, dialog, quests, shader, map, plugin or extra")
    c = one("prepare", run_prepare, "get numpy, Pillow and Java 25 for the kit, without administrator rights", False)
    c.add_argument("--java", action="store_true", help="also Java 25, for the test server and plugins")
    c.add_argument("--report", action="store_true", help="only say what is missing")
    c.add_argument("--json", action="store_true")
    sub.add_parser("tool", help='search and run any other tool of the kit: tool find "words", tool run NAME --json ..., tool change NAME --json ... for what changes a server or files', add_help=False)
    c = one("ship", run_ship, "INSTALL.md, server.properties lines and one zip in release/")
    c.add_argument("--force", action="store_true", help="pack it although check found errors; INSTALL.md says so")
    c.add_argument("--server", action="store_true", help="also a finished server folder beside the project: Paper, world, plugins, settings, start files")
    c.add_argument("--pack-url", metavar="LINK", help="with --server: direct download link of the resource pack, for players on other computers")
    c.add_argument("--paper", metavar="JAR", help="with --server: use this Paper jar instead of downloading one")
    return p


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    try:
        if argv[:1] == ["tool"]:
            try:
                import tool_gateway                                    # loads every tool of the kit, so only here
            except ModuleNotFoundError as e:
                if e.name != "tool_gateway":
                    raise
                raise Stop("This copy of the kit has no tool search yet.", "Update it: npx minecraftkit@latest update") from None
            return tool_gateway.main(argv[1:])
        a = parser().parse_args(argv)
        if a.command != "prepare":
            need_pictures()
        return a.run(a)
    except Stop as e:
        print(f"\nStopped: {e.problem}\nWhat to do: {e.do}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nStopped by you.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
