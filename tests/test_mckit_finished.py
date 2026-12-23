"""Where a finished piece comes from: the files of the same version first, the website second, and nothing with another SHA-1."""
import hashlib
import io
import json
import sys
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mckit_finished as finished  # noqa: E402


class Sources(unittest.TestCase):
    def fetch(self, answers: dict[str, bytes], sha1: str) -> tuple[bytes, list[str]]:
        asked = []

        def open_(request, timeout=0):
            asked.append(request.full_url)
            for start, body in answers.items():
                if request.full_url.startswith(start):
                    return io.BytesIO(body)
            raise urllib.error.URLError("404")
        with mock.patch("urllib.request.urlopen", open_):
            return finished.fetch("sky.zip", None, sha1), asked

    def test_the_released_file_wins_over_a_newer_website(self) -> None:
        version = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))["version"]
        old = b"of this version"
        body, asked = self.fetch({"https://raw.": old, "https://salyys1.": b"newer"}, hashlib.sha1(old).hexdigest())
        self.assertEqual((body, len(asked)), (old, 1))
        self.assertIn(f"/v{version}/site/downloads/sky.zip", asked[0])

    def test_a_kit_without_a_release_takes_the_website(self) -> None:
        body, asked = self.fetch({"https://salyys1.": b"site"}, hashlib.sha1(b"site").hexdigest())
        self.assertEqual((body, len(asked)), (b"site", 2))


class Licences(unittest.TestCase):
    def test_written_once(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            with zipfile.ZipFile(Path(folder) / "a.zip", "w") as z:
                z.writestr("x", "y")
            self.assertEqual(finished.add_licences(Path(folder)), ["a.zip"])
            first = (Path(folder) / "a.zip").read_bytes()
            self.assertEqual(finished.add_licences(Path(folder)), [])
            self.assertEqual((Path(folder) / "a.zip").read_bytes(), first)

    def test_every_download_of_the_repository_has_one(self) -> None:
        folder = ROOT / "site" / "downloads"
        for archive in folder.glob("*.zip") if folder.is_dir() else []:
            with self.subTest(archive.name), zipfile.ZipFile(archive) as z:
                self.assertTrue("LICENSE.txt" in z.namelist(), "run python3 scripts/mckit_finished.py")


if __name__ == "__main__":
    unittest.main()
