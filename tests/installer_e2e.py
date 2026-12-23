"""The installers of a real user against a package made from this tree: a first installation and an update over it.

    python scripts/package_kit.py && python tests/installer_e2e.py

Runs every way this computer has: Windows PowerShell started from PowerShell 7 (which hands down its own module folders),
PowerShell 7, and the installer in Node for computers without PowerShell. The files go into a folder for temporary files,
which on macOS lies behind a link of the system. Used by .github/workflows/installer.yml, not by the unit tests."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))["version"]
NAME = f"minecraftkit-{VERSION}.zip"


def release(folder: Path) -> None:
    """What GitHub would answer, with the two files beside it."""
    assets = []
    for name in (NAME, NAME + ".sha256"):
        shutil.copyfile(ROOT / "dist" / name, folder / name)
        assets.append({"name": name, "size": (folder / name).stat().st_size, "browser_download_url": f"https://github.com/SalyyS1/minecraftkit/releases/download/v{VERSION}/{name}"})
    (folder / "release.json").write_text(json.dumps({"tag_name": f"v{VERSION}", "draft": False, "prerelease": False, "assets": assets}))


def ways() -> list[tuple[str, list[str]]]:
    script, posix = str(ROOT / "npm" / "lib" / "install-from-github.ps1"), str(ROOT / "npm" / "lib" / "posix-installer.js")
    out = []
    pwsh, windows, node = shutil.which("pwsh"), shutil.which("powershell.exe"), shutil.which("node")
    if windows:
        call = [windows, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script]
        out.append(("Windows PowerShell", call))
        if pwsh:                                                         # the user types npx in PowerShell 7, and the program starts the older one
            out.append(("Windows PowerShell from PowerShell 7", [pwsh, "-NoLogo", "-NoProfile", "-File", str(ROOT / "tests" / "installer_from_pwsh.ps1"), windows, script]))
    if pwsh:
        out.append(("PowerShell 7", [pwsh, "-NoLogo", "-NoProfile", "-File", script]))
    if node and os.name != "nt":
        out.append(("Node", [node, posix]))
    return out


def main() -> int:
    bad = 0
    with tempfile.TemporaryDirectory(prefix="mck e2e ") as t:            # a blank in the path, as in many user names
        base = Path(t).resolve()
        source = base / "release"
        source.mkdir()
        release(source)
        for number, (title, call) in enumerate(ways()):
            home = base / f"home {number}"                               # short: Windows allows 260 letters for a whole path
            claude, codex, commands = home / ".claude" / "skills", home / ".agents" / "skills", home / ".claude" / "commands"
            options = ["-Target", "both", "-ClaudeSkillsRoot", str(claude), "-CodexSkillsRoot", str(codex), "-ClaudeCommandsRoot", str(commands), "-AllowTestSource", "-TestReleaseDirectory", str(source)]
            home.mkdir()
            drive, tail = os.path.splitdrive(home)
            away = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "HOMEDRIVE": drive, "HOMEPATH": tail}      # backups go to the home folder: never to the real one
            for turn in ("first installation", "update"):
                began = time.time()
                run = subprocess.run([*call, *options], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240, env=away)
                same = all((folder / "minecraftkit" / "SKILL.md").is_file() and (folder / "minecraftkit" / "SKILL.md").read_bytes() == (ROOT / "SKILL.md").read_bytes() and (folder / "mc-core" / "SKILL.md").is_file() for folder in (claude, codex))
                kept = len(list((home / ".minecraftkit" / "backups").glob("*"))) == (turn == "update")
                ok = run.returncode == 0 and same and kept and (commands / "mc.md").is_file()
                bad += not ok
                print(f"{'ok ' if ok else 'BAD'} {title}: {turn}, {time.time() - began:.0f} s", flush=True)
                if not ok:
                    print((run.stdout + run.stderr)[-1800:], flush=True)
                    break
    print("all ways work" if not bad else f"{bad} ways failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
