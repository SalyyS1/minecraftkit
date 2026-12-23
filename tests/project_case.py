"""What the tests of the project workflow share: a fresh project in a folder of its own, one command as a function, a walk through a starter map.
The tests stand in several files, test_mckit_project*.py, so that run_parallel.py can run them side by side."""
from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import numpy  # noqa: F401
    import PIL  # noqa: F401
except ImportError as error:
    raise unittest.SkipTest(f"needs numpy and Pillow: {error}")

import mckit  # noqa: E402
import mckit_themes  # noqa: E402


def call(*args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = mckit.main(list(args))
    return code, out.getvalue(), err.getvalue()


def names(path: Path) -> set[str]:
    with zipfile.ZipFile(path) as z:
        return set(z.namelist())


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.base = Path(cls.temp.name)
        patch = mock.patch.dict(os.environ, {"MCKIT_CACHE": str(cls.base / "cache")})
        patch.start()
        cls.addClassCleanup(patch.stop)

    def fresh(self, name: str, *more: str) -> Path:
        folder = self.base / name
        code, out, err = call("new", name, "--folder", str(folder), *more)
        self.assertEqual(code, 0, out + err)
        return folder


class WalkTheMap(unittest.TestCase):
    """Builds the starter map of a wish and walks through it."""

    def walk_the_map(self, *wishes) -> None:
        import importlib.util
        import mckit_map_starter
        for text, name, block, height in wishes:
            with self.subTest(text=text), tempfile.TemporaryDirectory() as folder:
                _, preset, _ = mckit_themes.resolve(text)
                file = Path(folder) / "spawn.py"
                file.write_text(mckit_map_starter.source(preset, "ns", "Name"), encoding="utf-8")
                spec = importlib.util.spec_from_file_location("spawn_" + name, file)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                m = module.make({"npc": "Guide"})
                self.assertIn(name, m.marks)
                self.assertGreater(int((m.a == m.id(block)).sum()), 100)
                self.assertGreater(int(m.a.any((1, 2)).nonzero()[0].max()), height)
                self.assertEqual(m.problems(), [])
                self.assertEqual([k for k, ok in m.walkable(m.marks["spawn"], m.marks).items() if not ok], [])
