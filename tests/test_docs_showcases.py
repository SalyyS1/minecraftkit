"""Checks for the "Real output" showcases on web/docs.html (data/docs-showcases.json)."""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_docs_showcases  # noqa: E402
import docs_showcase_support as support  # noqa: E402


class DocsShowcaseDataTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = json.loads((ROOT / support.DATA_RELATIVE).read_text(encoding="utf-8"))

    def test_page_and_data_are_in_sync_and_valid(self) -> None:
        self.assertEqual([], build_docs_showcases.check(ROOT))

    def test_every_showcase_has_a_source_command_and_generation_metadata(self) -> None:
        ids = [entry["id"] for entry in self.data["showcases"]]
        self.assertEqual(sorted(build_docs_showcases.SHOWCASE_IDS), sorted(ids))
        for entry in self.data["showcases"]:
            with self.subTest(showcase=entry["id"]):
                self.assertIn(entry["kind"], {"real", "simulation"})
                self.assertRegex(entry["generated"], r"^\d{4}-\d{2}-\d{2}$")
                self.assertRegex(entry["kit_version"], r"^\d+\.\d+\.\d+$")
                self.assertTrue(entry["reproduce"].startswith("python scripts/build_docs_showcases.py run --only "))
                self.assertTrue(entry["steps"])
                for step in entry["steps"]:
                    self.assertTrue(step["call"].strip())
                    self.assertTrue(step["output"].strip())
                for image in entry.get("images", []):
                    self.assertTrue(image["src"].endswith(".webp"))
                    self.assertTrue((ROOT / "web" / image["src"]).is_file())

    def test_no_output_contains_local_paths(self) -> None:
        self.assertEqual([], support.find_local_paths(json.dumps(self.data, ensure_ascii=False)))
        page = (ROOT / support.PAGE_RELATIVE).read_text(encoding="utf-8")
        blocks = "".join(match.group(0) for match in support.MARKER_PATTERN.finditer(page))
        self.assertTrue(blocks)
        self.assertEqual([], support.find_local_paths(blocks))

    def test_the_bot_showcase_is_labelled_as_simulation(self) -> None:
        bot = next(entry for entry in self.data["showcases"] if entry["id"] == "bot-qa")
        self.assertEqual("simulation", bot["kind"])
        self.assertIn("Simulation", bot["note"]["en"])


class DocsShowcaseValidationTests(unittest.TestCase):
    def _record(self) -> dict:
        data = json.loads((ROOT / support.DATA_RELATIVE).read_text(encoding="utf-8"))
        return copy.deepcopy(data["showcases"][0])

    def test_validation_rejects_a_leaked_path(self) -> None:
        record = self._record()
        record["steps"][0]["output"] += "\nC:\\Users\\someone\\AppData\\Local\\Temp\\x"
        self.assertTrue(any("local paths" in problem for problem in support.validate_showcase(record)))

    def test_validation_rejects_missing_metadata(self) -> None:
        record = self._record()
        del record["reproduce"]
        record["generated"] = ""
        problems = support.validate_showcase(record)
        self.assertTrue(any("missing reproduce" in problem for problem in problems))
        self.assertTrue(any("missing generated" in problem for problem in problems))

    def test_redactor_replaces_machine_paths(self) -> None:
        redact = support.Redactor()
        temp = Path("D:/tmp/mckit-showcase-abc")
        redact.add(temp, "<tmp>")
        text = json.dumps({"a": str(temp / "pack" / "x.png"), "b": (temp / "y").as_posix()})
        self.assertNotIn("mckit-showcase-abc", redact(text))
        self.assertIn("<tmp>/pack/x.png", redact(text))

    def test_render_is_deterministic_and_escapes_html(self) -> None:
        record = self._record()
        record["steps"][0]["output"] = "<script>alert(1)</script>"
        html = support.render_showcase(record)
        self.assertIn("&lt;script&gt;", html)
        self.assertEqual(html, support.render_showcase(record))


if __name__ == "__main__":
    unittest.main()
