"""Finds a Java that is new enough and can run where it lies. Minecraft 1.21.11 needs Java 21, everything since 26.1 needs Java 25; a newer Java runs older servers too.

A Java in a folder with accents, for example C:\\Users\\Nguyễn, cannot load its own files on Windows. It is copied once to a folder without them.
Tried on Windows with Java 21 and 25: the short name of the path fails with both, a junction and a subst drive fail with 25.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def major(home: Path) -> str:
    """The version in the file `release` that every Java brings, "" without one."""
    try:
        found = re.search(r'^JAVA_VERSION="(\d+)', (home / "release").read_text(encoding="utf-8", errors="replace"), re.M)
    except OSError:
        return ""
    return found[1] if found else ""


def plain_java(path: str) -> str:
    """The same program where java.exe can run. start.bat uses the same folder."""
    if os.name != "nt" or path.isascii():
        return path
    home, name = Path(path).parent.parent, Path(path).name
    version, shelf = major(home), Path(os.environ.get("PROGRAMDATA", "C:/ProgramData")) / "mckit"
    if not version:
        return path
    target = shelf / f"java-{version}"
    if major(target) == version and (target / "bin" / name).is_file():
        return str(target / "bin" / name)
    try:                                                                # Windows can write some letters, such as those of French, in a path for Java
        if subprocess.run([str(home / "bin" / "java.exe"), "--list-modules"], capture_output=True).returncode == 0:
            return path
        shelf.mkdir(parents=True, exist_ok=True)
        fresh = Path(tempfile.mkdtemp(dir=shelf)) / "java"
        shutil.copytree(home, fresh)
        shutil.rmtree(target, ignore_errors=True)
        fresh.replace(target)
        fresh.parent.rmdir()
    except OSError:
        return path
    return str(target / "bin" / name)


def find(name: str, need: int = 21, own: Path | None = None) -> tuple[str | None, int]:
    """(path, version) of java or javac: the one of JAVA_HOME, the one on the PATH, then the kit's own in the folder `own`, last those of the system.
    The first that is new enough; without one the newest that is there, so that a message can name it."""
    exe = name + (".exe" if os.name == "nt" else "")
    home = os.environ.get("JAVA_HOME")
    places = [str(Path(home, "bin", exe))] if home else []
    places += [shutil.which(name) or ""] + [str(p) for p in sorted(own.glob(f"*/**/bin/{exe}"))[:1]] if own else [shutil.which(name) or ""]
    places += [str(p) for p in sorted(Path("/usr/lib/jvm").glob(f"*/bin/{exe}"))] if os.name != "nt" else []      # a second Java of the system is not on the PATH
    best: tuple[str | None, int] = (None, 0)
    for path in dict.fromkeys(p for p in places if p and Path(p).is_file()):
        path = plain_java(path)
        run = subprocess.run([path, "-version"], capture_output=True, text=True)
        found = re.search(r"(\d+)(?:\.(\d+))?", run.stderr + run.stdout)
        version = int(found[2] if found[1] == "1" and found[2] else found[1]) if run.returncode == 0 and found else 0
        if version >= need:
            return path, version
        best = max(best, (path, version), key=lambda v: v[1])
    return best
