"""A Java that lies in a folder with accents, for example C:\\Users\\Nguyễn, cannot load its own files on Windows. It is copied once to a folder without them.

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
