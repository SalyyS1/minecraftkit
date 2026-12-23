#!/usr/bin/env python3
"""Checks what the compiler cannot see: do the mixins and the access widener of one version fit this Minecraft?

  python3 targets.py 26.3 client.jar        the jar with readable names: Mojang's client.jar from 26.1 on, Loom's merged jar for 1.21.11

A mixin names the methods of the game as text. When a method is gone or takes other things, only the running game says so, with a crash.
Needs javap (part of every JDK, 25 or later for 26.x): on the PATH, or JAVA_HOME.
"""
from __future__ import annotations

import functools
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
JAVAP = str(Path(os.environ["JAVA_HOME"], "bin", "javap")) if os.environ.get("JAVA_HOME") else "javap"
CODE: dict[str, str] = {}                                        # class -> what javap says about it
PRIMITIVE = {"I": "int", "J": "long", "F": "float", "D": "double", "Z": "boolean", "B": "byte", "C": "char", "S": "short", "V": "void"}


def folders(version: str) -> list[Path]:
    """The folder of the version, for the 26 line the one they share, and what is the same for all."""
    return [HERE / f"mc-{version}", *([HERE / "mc-26"] if version.startswith("26.") else []), HERE]


def read(jar: str, names: set[str]) -> None:
    """One run of javap for all classes: every start of Java costs a second."""
    told = subprocess.run([JAVAP, "-p", "-s", "-c", "-cp", jar, *sorted(name.replace("/", ".") for name in names)], capture_output=True, text=True).stdout
    for part in re.split(r"^Compiled from .*\n", told, flags=re.M)[1:]:
        head = re.search(r"\b(?:class|interface|enum) ([\w.$]+)", part.split("{")[0])
        CODE[head[1].replace(".", "/")] = part


@functools.lru_cache(maxsize=None)
def members(name: str) -> tuple[tuple[str, str, str], ...]:
    """(name, descriptor, body) of every method and field of a class; constructors are called <init>."""
    found = []
    for block in re.split(r"\n\n|(?<=;)\n(?=  \S)", CODE.get(name, "")):
        head = re.search(r"^  (\S.*?);?\n    descriptor: (\S+)", block, re.M)
        if head:
            told = re.sub(r" throws .*", "", head[1])
            word = re.search(r"([\w$.]+)\(", told)
            called = word[1].rsplit(".", 1)[-1] if word else told.split()[-1]
            found.append(("<init>" if word and word[1] == name.replace("/", ".") else called, head[2], block))
    return tuple(found)


def simple(descriptor: str) -> list[str]:
    """The kinds of the parameters as they are written in a source file."""
    out = []
    for deep, one, name in re.findall(r"(\[*)(?:([IJFDZBCS])|L([^;]+);)", descriptor[1:descriptor.index(")")]):
        out.append((PRIMITIVE[one] if one else re.split(r"[/$]", name)[-1]) + "[]" * len(deep))
    return out


def target_of(text: str) -> str:
    """The class of the game a mixin changes."""
    said = re.search(r"@Mixin\(([\w.]+)\.class\)", text)[1].split(".")
    place = re.search(rf"^import ([\w.]+\.{said[0]});", text, re.M)[1]
    return "$".join([place.replace(".", "/"), *said[1:]])


def widened(file: Path) -> list[list[str]]:
    return [words for words in (line.split("#")[0].split() for line in file.read_text(encoding="utf-8").splitlines()[1:]) if len(words) >= 3]


def check_mixin(file: Path) -> list[str]:
    text, wrong = file.read_text(encoding="utf-8"), []
    target = target_of(text)
    known = members(target)
    if not known:
        return [f"{file.name}: the class {target} is gone"]
    for note, method, handler in re.findall(r"@(Inject|Redirect|ModifyVariable|ModifyArg|Overwrite)\(method = \"([^\"]+)\"(.*?\n    \w[^\n]*)\{", text, re.S):
        name, _, shape = method.partition("(")
        fitting = [m for m in known if m[0] == name and (not shape or m[1] == "(" + shape)]
        if not fitting:
            wrong.append(f"{file.name}: {target} has no {method}; there is {', '.join(sorted({m[0] + m[1] for m in known if name.lower()[:6] in m[0].lower()})) or 'nothing like it'}")
            continue
        goal = re.search(r"target = \"L([^;]+);([\w<>]+)(\([^\"]*)\"", handler)
        if goal and not any(f"{goal[1]}.{goal[2]}:{goal[3]}" in body or f"// Method {goal[2]}:{goal[3]}" in body for _, _, body in fitting):
            wrong.append(f"{file.name}: {method} does not call {goal[2]}{goal[3]}")
        taken = re.sub(r"<[^<>]*>", "", re.sub(r"@\w+(?:\([^)]*\))? ", "", handler[handler.rindex("("):handler.rindex(")")][1:]))
        kinds = [part.split()[-2].split(".")[-1] for part in taken.split(",") if part.strip()]
        kinds = [kind for kind in kinds if not kind.startswith("CallbackInfo")]
        if note == "Inject" and kinds and all(simple(m[1])[:len(kinds)] != kinds for m in fitting):
            wrong.append(f"{file.name}: {method} takes {simple(fitting[0][1])}, the mixin says {kinds}")
    for kind, name in re.findall(r"@Shadow\s+(?:@Final\s+)?(?:private |protected |public )?(?:static )?([\w.<>]+) (\w+);", text):
        if not any(m[0] == name and m[1].endswith(kind + ";") for m in known):
            wrong.append(f"{file.name}: {target} has no field {kind} {name}")
    return wrong


def check_widener(file: Path) -> list[str]:
    wrong = []
    for words in widened(file):
        if words[2] not in CODE:
            wrong.append(f"{file.name}: the class {words[2]} is gone")
        elif len(words) == 5 and not any(m[0] == words[3] and m[1] == words[4] for m in members(words[2])):
            near = [m[0] + " " + m[1] for m in members(words[2]) if m[0] == words[3]]
            wrong.append(f"{file.name}: {words[2]} has no {words[1]} {words[3]} {words[4]}" + (f"; there is {', '.join(near)}" if near else ""))
    return wrong


def main(args: list[str]) -> int:
    if len(args) != 2 or not Path(args[1]).is_file():
        print(__doc__)
        return 2
    mixins = [file for folder in folders(args[0]) for file in sorted(folder.glob("src/**/*Mixin.java"))]
    wideners = [file for folder in folders(args[0]) for file in folder.glob("src/**/*.accesswidener")]
    read(str(Path(args[1]).resolve()), {target_of(file.read_text(encoding="utf-8")) for file in mixins} | {words[2] for file in wideners for words in widened(file)})
    wrong = [line for file in mixins for line in check_mixin(file)] + [line for file in wideners for line in check_widener(file)]
    print("\n".join(wrong) if wrong else f"{len(mixins)} mixins and {len(wideners)} access widener fit Minecraft {args[0]}.")
    return 0 if mixins and not wrong else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
