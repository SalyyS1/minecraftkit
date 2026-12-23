"""Every command of the two guides about players runs as it is printed: a beginner stood in his project, copied the lines and got "can't open file".

bash takes each line exactly as the guide shows it and says which words the program gets; the program then reads them with its own rules and stops where the work would begin."""
from __future__ import annotations

import contextlib
import importlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import ai_client  # noqa: E402
import mc_versions  # noqa: E402
from mckit_project import Project, Stop  # noqa: E402

GUIDES = ("player-with-a-mind.md", "ai-test-client.md")
WORK = {"player": ("run_evening", "run_report", "run_crowd", "run_exam", "run_list"), "ai_client": ("prepare", "start", "stop", "status", "play"), "mckit": ("run_try",), "player_engine": ()}


def parts(guide: str) -> tuple[list[str], str]:
    """(the blocks between ``` lines, everything else)"""
    blocks, rest, inside = [], [], False
    for line in (ROOT / "references" / guide).read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("```"):
            inside = not inside
            if inside:
                blocks.append("")
        elif inside:
            blocks[-1] += line.strip() + "\n"
        else:
            rest.append(line)
    return blocks, "\n".join(rest)


def commands(guide: str) -> list[str]:
    """All lines of a guide that start a program, from the blocks and from the middle of a sentence."""
    blocks, rest = parts(guide)
    return [line for block in blocks for line in block.splitlines() if line.startswith("python3 ")] + [c for c in re.findall(r"`([^`\n]+)`", rest) if c.startswith("python3 ")]


@unittest.skipUnless(shutil.which("bash"), "the guides print lines for bash")
class Commands(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(prefix="mckit-guides-")
        self.addCleanup(holder.cleanup)
        self.project = Path(holder.name) / "my town"                    # with a space, as people name their folders
        (self.project / "evenings/report/scenarios").mkdir(parents=True)
        (self.project / "evenings/report/scenarios/1-tavern.txt").write_text("name: 1-tavern\nshot after\n")
        example = next(block for block in parts(GUIDES[1])[0] if block.startswith("name: Shop look"))
        (self.project / "shop.txt").write_text(example)                 # the guide's own example is the file its command plays
        (self.project / "mckit.json").write_text(json.dumps({"name": "My Town", "namespace": "my_town", "minecraft": "26.3", "platform": "paper", "languages": ["en"], "theme": {"name": "harbour", "base": "royal"}, "parts": ["dialog"]}))
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.project)

    def words(self, lines: list[str]) -> list[list[str]]:
        script = "python3() { printf '%s\\0' \"$@\"; printf '\\n\\0'; }\n" + "\n".join(lines) + "\n"
        r = subprocess.run(["bash", "-c", script], cwd=self.project, env={**os.environ, "KIT": str(ROOT)}, capture_output=True, timeout=30)
        self.assertEqual((r.returncode, r.stderr), (0, b""))
        return [group.strip("\0").split("\0") for group in r.stdout.decode().split("\n\0") if group]

    def begin(self, script: str, words: list[str]) -> list:
        """Runs a program up to its work and returns what it would do; a wrong word ends in an error of the program."""
        module, done, heard = importlib.import_module(script), [], io.StringIO()

        def reached(a, *_):
            if getattr(a, "project", None) is not None or script in ("player", "mckit"):
                self.assertEqual(Project.find(getattr(a, "project", None)).root, self.project.resolve())
            if getattr(a, "scenario", None):
                ai_client.read_scenario(None, Path(a.scenario).read_text(encoding="utf-8"))
            done.append(a)
            return 0
        with contextlib.ExitStack() as patches:
            for name in WORK[script]:
                patches.enter_context(mock.patch.object(module, name, reached))
            if script == "ai_client":
                patches.enter_context(mock.patch.object(module, "perform", lambda a, words: done.append(module.to_request(words)) or 0))
            if script == "player_engine":
                patches.enter_context(mock.patch.object(module, "agreed", return_value=True))
                patches.enter_context(mock.patch.object(module, "leak_check", lambda *a: done.append(a) or {"answer": "nothing", "project": [], "program": []}))
            patches.enter_context(contextlib.redirect_stdout(heard))
            patches.enter_context(contextlib.redirect_stderr(heard))
            code = module.main(words)
        self.assertEqual(code, 0, heard.getvalue())
        return done

    def test_every_command_runs_as_it_is_printed(self):
        for guide in GUIDES:
            lines = commands(guide)
            self.assertGreater(len(lines), 8, guide)
            for line, words in zip(lines, self.words(lines), strict=True):
                with self.subTest(guide=guide, line=line):
                    script = Path(words[0])
                    self.assertTrue(script.is_file(), f"python3: can't open file {script}")
                    self.assertNotIn("*", "".join(words))
                    try:
                        self.assertEqual(len(self.begin(script.stem, words[1:])), 1)
                    except (Stop, SystemExit) as error:
                        self.fail(f"{line}: {getattr(error, 'problem', error)}")

    def test_the_client_of_the_guide_is_the_one_new_projects_need(self):
        """`prepare` alone gets 1.21.11, new projects are 26.3: a beginner downloaded the wrong game."""
        for guide in GUIDES:
            lines = [c for c in commands(guide) if " prepare" in c]
            self.assertTrue(lines)
            for line in lines:
                self.assertIn("--game " + mc_versions.choose("new"), line, guide)
        self.assertIn(mc_versions.choose("new"), ai_client.GAMES)

    def test_without_a_project_the_message_says_where_to_go(self):
        r = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/player.py"), "evening"], cwd=self.project.parent, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 2)
        self.assertIn("Go into your project folder", r.stderr)


if __name__ == "__main__":
    unittest.main()
