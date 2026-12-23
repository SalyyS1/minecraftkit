"""What is installed: the same rules in Python, JavaScript and PowerShell, and a small, complete result."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_kit  # noqa: E402

MAX_INSTALLED_BYTES = 40_000_000
MAX_INSTALLED_FILES = 560  # version 15 adds the test player, its characters and the tables for 26.x
REPOSITORY_ONLY = {"tests", "site", "showcase", "maintainers", "web", "npm", "bot", "rbxkit"}


def between(text: str, start: str, end: str) -> str:
    return text.split(start, 1)[1].split(end, 1)[0]


class InstallPayloadTests(unittest.TestCase):
    def test_all_installers_leave_out_the_same_names(self) -> None:
        script = (ROOT / "npm/lib/posix-installer.js").read_text(encoding="utf-8")
        names = re.findall(r'"([^"]+)"', between(script, "const EXCLUDED_NAMES = new Set([", "])"))
        self.assertEqual(set(names), validate_kit.EXCLUDED_DIRECTORY_NAMES)
        powershell = (ROOT / "scripts/install-global.ps1").read_text(encoding="utf-8")
        names = re.findall(r"'([^']+)'", between(powershell, "$ExcludedNames = @(", ")"))
        self.assertEqual(set(names), validate_kit.EXCLUDED_DIRECTORY_NAMES)

    def test_payload_is_small_and_holds_no_repository_files(self) -> None:
        files = [path.relative_to(ROOT) for path in validate_kit.release_payload_files(ROOT)]
        self.assertLess(sum((ROOT / path).stat().st_size for path in files), MAX_INSTALLED_BYTES)
        self.assertLess(len(files), MAX_INSTALLED_FILES)
        self.assertEqual([], [str(path) for path in files if REPOSITORY_ONLY & set(path.parts)])

    def test_installed_copy_validates_and_links_resolve(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            copy = Path(directory) / "minecraftkit"
            for path in validate_kit.release_payload_files(ROOT):
                target = copy / path.relative_to(ROOT)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
            result = subprocess.run([sys.executable, "-B", str(copy / "scripts/validate_kit.py"), str(copy)],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            broken = []
            for page in [copy / "SKILL.md", *(copy / "docs").rglob("*.md"), *(copy / "references").rglob("*.md")]:
                for link in re.findall(r"\]\(([^)\s#]+\.\w+)(?:#[^)]*)?\)", page.read_text(encoding="utf-8")):
                    if not re.match(r"[a-z]+:", link) and not (page.parent / link).exists():
                        broken.append(f"{page.relative_to(copy)}: {link}")
            self.assertEqual([], broken)


if __name__ == "__main__":
    unittest.main()
