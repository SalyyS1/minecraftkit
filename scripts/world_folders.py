"""Where a Minecraft server keeps its worlds. Every script of the kit that touches a world on the disk asks here.

                          up to 1.21.11, Paper and Purpur            since 26.1, every server
    overworld             WORLD/region                               WORLD/dimensions/minecraft/overworld/region
    Nether, End           WORLD_nether/DIM-1, WORLD_the_end/DIM1     WORLD/dimensions/minecraft/the_nether, the_end
    own dimension a:b     WORLD_a_b/dimensions/a/b                   WORLD/dimensions/a/b
    players               WORLD/playerdata, stats, advancements      WORLD/players/data, stats, advancements
    version it ran last   version_history.json                       .paper/version_history.json

The server of Mojang kept the other dimensions inside WORLD in the old days too: WORLD/DIM-1, WORLD/DIM1, WORLD/dimensions/a/b.
A server of 26.1 or later moves an old world by itself at its first start. There is no way back but a copy of the whole folder.
Seen with Paper 1.21.11 (build 133), 26.3 (277) and 26.4.1 (83). The names are written with /, for folders here and on a host.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import mc_versions

OVERWORLD, NETHER, END = "minecraft:overworld", "minecraft:the_nether", "minecraft:the_end"
OLD_INSIDE = {OVERWORLD: "", NETHER: "/DIM-1", END: "/DIM1"}
OLD_BESIDE = {OVERWORLD: "", NETHER: "_nether/DIM-1", END: "_the_end/DIM1"}
HISTORY = (".paper/version_history.json", "version_history.json")        # the newer place first: an updated server may have both


def by_dimension(version: str) -> bool:
    """Does this version sort its worlds by dimension?"""
    known = mc_versions.table()["releases"].get(version)
    return known["world"] == "dimensions" if known else mc_versions.order(version) >= (26, 1)


def dimension(version: str, name: str = OVERWORLD, world: str = "world", mojang: bool = False) -> str:
    """The folder that holds region/, entities/ and poi/ of one dimension, seen from the server folder."""
    space, _, short = name.partition(":")
    if by_dimension(version):
        return f"{world}/dimensions/{space}/{short}"
    if name in OLD_BESIDE:
        return world + (OLD_INSIDE if mojang else OLD_BESIDE)[name]
    return f"{world}/dimensions/{space}/{short}" if mojang else f"{world}_{space}_{short.replace('/', '_')}/dimensions/{space}/{short}"


def players(version: str, world: str = "world") -> str:
    """The folder with one .dat file for each player."""
    return f"{world}/players/data" if by_dimension(version) else f"{world}/playerdata"


def ran_last(history: str) -> str | None:
    """The version in the text of a version_history.json. After an update it also names the one before, as oldVersion."""
    found = re.search(r'"currentVersion"\s*:\s*"[^"]*MC: ([\w.-]+)\)', history)
    return found[1] if found else None


# ---------------------------------------------------------------- what lies on this disk
def every(world: Path) -> dict[str, Path]:
    """All dimensions of a world that is there, whichever version made it: name -> folder. The folders that Paper put beside it count too."""
    found: dict[str, Path] = {}
    for name in (OVERWORLD, NETHER, END):
        for folder in (world / "dimensions" / name.replace(":", "/"), world.parent / (world.name + OLD_BESIDE[name]), world.parent / (world.name + OLD_INSIDE[name])):
            if (folder / "region").is_dir():
                found.setdefault(name, folder)
    for side in [world, *sorted(world.parent.glob(f"{world.name}_*"))]:
        for region in sorted(side.glob("dimensions/*/**/region")):
            where = region.parent.relative_to(side / "dimensions").parts
            if side == world or side.name == "_".join((world.name, *where)):      # world_backup is another world
                found.setdefault(f"{where[0]}:{'/'.join(where[1:])}", region.parent)
    return found


def visitors(world: Path) -> list[Path]:
    """The files of everybody who was ever in this world."""
    return sorted(f for folder in ("players/data", "playerdata") for f in (world / folder).glob("*.dat"))


GEN_FILE = "data/minecraft/world_gen_settings.dat"


def heal(world: Path) -> list[str]:
    """A server that was ended while it made its world (no memory, a closed window) stops at the next start since 26.1: level.dat was not
    written yet, but the folder of the Nether is there, and Paper wants to read its settings. An empty one is taken away, so that it is made
    anew; one with land gets the settings of the overworld. A world with a level.dat repairs itself. -> names of these dimensions."""
    done, good = [], world / "dimensions" / "minecraft" / "overworld" / GEN_FILE
    if (world / "level.dat").exists() or not (world / "dimensions").is_dir():
        return done
    for space in sorted(p for p in (world / "dimensions").iterdir() if p.is_dir()):
        for place in sorted(p for p in space.iterdir() if p.is_dir()):
            if f"{space.name}:{place.name}" == OVERWORLD or (place / GEN_FILE).exists():
                continue
            if not any(place.glob("**/*.mca")):
                shutil.rmtree(place)
            elif good.is_file():
                (place / GEN_FILE).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(good, place / GEN_FILE)
            else:
                continue
            done.append(f"{space.name}:{place.name}")
    return done


def server_version(folder: Path) -> str | None:
    """The version of a server folder: what it ran last, or what its log, its world or its jar say."""
    for name in HISTORY:
        try:
            if version := ran_last((folder / name).read_text(encoding="utf-8")):
                return version
        except OSError:
            continue
    told = mc_versions.of_folder(folder)
    return told["version"] if told else None
