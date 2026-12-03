"""Locate and run the Aseprite command-line interface in batch (headless) mode.

Only Aseprite itself is supported for running scripts. LibreSprite is detected so the
error can explain why: its ``--script`` runs JavaScript, not Aseprite Lua, so the
generated scripts cannot run there. Its ``--sheet``/``--data`` export is documented as
Aseprite-compatible, but that path has not been exercised by this kit, so it is not
used automatically; export a sheet + JSON by hand and feed them to the pack exporter.

Discovery order: explicit ``binary`` argument, ``ASEPRITE_PATH`` environment variable,
``aseprite`` on PATH, then the default install locations (direct installer and Steam)
on Windows, macOS and Linux.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TIMEOUT_SECONDS = 120
MIN_SCRIPTING_VERSION = (1, 3, 0)  # 1.2.x has Lua too, but only 1.3.x has been exercised here
TESTED_VERSION = "1.3.18.5"

INSTALL_HINT = (
    "Aseprite was not found. Install it (https://www.aseprite.org/ or Steam; it is paid software, "
    "or compile it yourself from https://github.com/aseprite/aseprite under its EULA), then either put "
    "'aseprite' on PATH or set ASEPRITE_PATH to the executable (Windows: Aseprite.exe; macOS: "
    "Aseprite.app/Contents/MacOS/aseprite). Without Aseprite you can still: generate the Lua script "
    "(emit_script_only=true) and export a sheet PNG + --data JSON yourself, then run the pack exporter "
    "on those files."
)

LIBRESPRITE_HINT = (
    "Only LibreSprite was found. LibreSprite's --script runs JavaScript, not Aseprite Lua, so the "
    "generated drawing scripts cannot run there. You can export a vertical sheet + JSON from LibreSprite "
    "manually (libresprite -b in.ase --sheet out.png --sheet-type vertical --data out.json --format "
    "json-array) and pass sheet_png/sheet_json to the pack exporter; that combination is untested here."
)

_VERSION_RE = re.compile(r"Aseprite\s+(\d+)\.(\d+)(?:\.(\d+))?(?:\.(\d+))?")


class AsepriteNotFoundError(RuntimeError):
    """Raised when no usable Aseprite executable can be located."""


class AsepriteRunError(RuntimeError):
    """Raised when an Aseprite batch invocation fails or times out."""


@dataclass(frozen=True)
class AsepriteBinary:
    path: Path
    version: str
    version_tuple: tuple[int, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "path": str(self.path),
            "version": self.version,
            "tested_version": TESTED_VERSION,
            "tested": self.version == TESTED_VERSION,
        }


@dataclass(frozen=True)
class RunResult:
    args: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str


def _candidate_paths() -> list[Path]:
    home = Path.home()
    candidates: list[Path] = []
    if sys.platform.startswith("win"):
        for env_name in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(env_name)
            if not base:
                continue
            root = Path(base)
            candidates.append(root / "Aseprite" / "Aseprite.exe")
            candidates.append(root / "Steam" / "steamapps" / "common" / "Aseprite" / "Aseprite.exe")
            candidates.append(root / "Programs" / "Aseprite" / "Aseprite.exe")
    elif sys.platform == "darwin":
        candidates.append(Path("/Applications/Aseprite.app/Contents/MacOS/aseprite"))
        candidates.append(home / "Applications/Aseprite.app/Contents/MacOS/aseprite")
        candidates.append(
            home / "Library/Application Support/Steam/steamapps/common/Aseprite/Aseprite.app/Contents/MacOS/aseprite"
        )
    else:
        candidates.append(home / ".steam/steam/steamapps/common/Aseprite/aseprite")
        candidates.append(home / ".local/share/Steam/steamapps/common/Aseprite/aseprite")
        candidates.append(Path("/usr/bin/aseprite"))
        candidates.append(Path("/usr/local/bin/aseprite"))
    return candidates


def _parse_version(text: str) -> tuple[str, tuple[int, ...]] | None:
    match = _VERSION_RE.search(text)
    if match is None:
        return None
    parts = tuple(int(group) for group in match.groups() if group is not None)
    return ".".join(str(part) for part in parts), parts


def probe_binary(path: Path, *, timeout: int = 30) -> AsepriteBinary:
    """Run ``<path> --version`` and confirm it is a scripting-capable Aseprite."""
    if not path.is_file():
        raise AsepriteNotFoundError(f"Aseprite executable does not exist: {path}")
    try:
        completed = subprocess.run(
            [str(path), "--version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise AsepriteNotFoundError(f"Could not execute {path} --version: {error}") from error
    output = f"{completed.stdout}\n{completed.stderr}"
    if "libresprite" in output.lower():
        raise AsepriteNotFoundError(LIBRESPRITE_HINT)
    parsed = _parse_version(output)
    if parsed is None:
        raise AsepriteNotFoundError(f"{path} --version did not report an Aseprite version: {output.strip()[:200]!r}")
    version, version_tuple = parsed
    if version_tuple < MIN_SCRIPTING_VERSION:
        raise AsepriteNotFoundError(
            f"Aseprite {version} is older than the supported "
            f"{'.'.join(map(str, MIN_SCRIPTING_VERSION))} line (tested with {TESTED_VERSION})."
        )
    return AsepriteBinary(path=path, version=version, version_tuple=version_tuple)


def locate_aseprite(binary: str | os.PathLike[str] | None = None) -> AsepriteBinary:
    """Find a working Aseprite binary or raise :class:`AsepriteNotFoundError` with an install hint."""
    if binary:
        return probe_binary(Path(binary))
    env_path = os.environ.get("ASEPRITE_PATH", "").strip()
    if env_path:
        return probe_binary(Path(env_path))

    seen: set[str] = set()
    ordered: list[Path] = []
    on_path = shutil.which("aseprite")
    if on_path:
        ordered.append(Path(on_path))
    ordered.extend(_candidate_paths())
    for candidate in ordered:
        key = str(candidate).lower()
        if key in seen or not candidate.is_file():
            continue
        seen.add(key)
        try:
            return probe_binary(candidate)
        except AsepriteNotFoundError:
            continue

    if shutil.which("libresprite"):
        raise AsepriteNotFoundError(LIBRESPRITE_HINT)
    raise AsepriteNotFoundError(INSTALL_HINT)


def run_batch(
    binary: AsepriteBinary,
    arguments: list[str],
    *,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> RunResult:
    """Run ``aseprite -b <arguments>`` without a shell and fail loudly on a non-zero exit."""
    command = [str(binary.path), "-b", *arguments]
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise AsepriteRunError(f"Aseprite timed out after {timeout}s: {' '.join(command)}") from error
    except OSError as error:
        raise AsepriteRunError(f"Could not start Aseprite: {error}") from error
    result = RunResult(
        args=tuple(command),
        returncode=completed.returncode,
        stdout=completed.stdout or "",
        stderr=completed.stderr or "",
    )
    if completed.returncode != 0:
        detail = (result.stderr or result.stdout).strip()[:2000]
        raise AsepriteRunError(f"Aseprite exited with code {completed.returncode}: {detail}")
    return result
