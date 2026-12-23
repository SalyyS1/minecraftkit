"""The project workflow of scripts/mckit.py, from new to ship. Offline; no server is started here."""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
from project_case import Case, call, names  # noqa: E402,I001  first: it skips the file where numpy or Pillow is missing

import mckit_project  # noqa: E402
import mckit_version  # noqa: E402


class WholeWay(Case):
    """new, build, check, ship for two themes that have no ready example."""

    def walk(self, title: str, theme: str) -> tuple[Path, dict]:
        folder = self.fresh(title, "--theme", theme, "--languages", "en,vi")
        code, out, err = call("check", "--project", str(folder))
        self.assertEqual(code, 0, out + err)
        self.assertIn("Ready", out)
        code, out, err = call("ship", "--project", str(folder))
        self.assertEqual(code, 0, out + err)
        return folder, json.loads((folder / "build/state.json").read_text(encoding="utf-8"))

    def test_jungle_temple(self) -> None:
        folder, state = self.walk("Jungle Temple", "jungle temple")
        dist = folder / "release"
        resources = dist / "jungle_temple-resources.zip"
        sha1 = hashlib.sha1(resources.read_bytes()).hexdigest()
        self.assertEqual(state["facts"]["sha1"], sha1)
        self.assertEqual((dist / "jungle_temple-resources.sha1").read_text().strip(), sha1)
        self.assertIn(f"resource-pack-sha1={sha1}", (dist / "server.properties.txt").read_text(encoding="utf-8"))
        project = mckit_project.Project.find(str(folder))
        for version, text_shader, region in (("26.3", "text", "dimensions/minecraft/overworld/region"), ("1.21.11", "rendertype_text", "region")):      # a new project is for 26.3; the same one moves to 1.21.11 with one command
            if version != "26.3":
                code, out, err = call("version", version, "--project", str(folder))
                self.assertEqual(code, 0, out + err)
                project = mckit_project.Project.find(str(folder))
            self.assertEqual(project.config["minecraft"], version)
            inside = set(mckit_version.finished(project, "resource"))
            for wanted in ("pack.mcmeta", "pack.png", "assets/jungle_temple/items/canopy_spear.json", "assets/jungle_temple/font/dialog.json", f"assets/minecraft/shaders/core/{text_shader}.fsh", "assets/jungle_temple/lang/vi_vn.json"):
                self.assertIn(wanted, inside, version)
            self.assertTrue(list((dist / "map/jungle_temple_spawn" / region).glob("*.mca")), version)
        self.assertFalse([n for n in names(resources) if "/assets/" in n], "for 1.21.11 the pack has no folders for other versions")
        code, out, err = call("version", "26.3", "--project", str(folder))
        self.assertEqual(code, 0, out + err)
        self.assertEqual(hashlib.sha1(resources.read_bytes()).hexdigest(), sha1, "there and back gives the same pack")
        code, out, err = call("ship", "--project", str(folder))
        self.assertEqual(code, 0, out + err)
        functions = names(dist / "jungle_temple-data.zip")
        for wanted in ("start/menu", "start/first", "start/kit", "ui/open", "hud/show", "map/setup", "map/go/landmark", "shop/buy", "effect/overlay_freeze"):
            self.assertIn(f"data/jungle_temple/function/{wanted}.mcfunction", functions)
        self.assertTrue((dist / "map/jungle_temple_spawn/datapacks/jungle_temple-data.zip").is_file())
        self.assertIn("level-name=jungle_temple_spawn", (dist / "server.properties.txt").read_text(encoding="utf-8"))
        self.assertTrue((dist / "map/jungle_temple-spawn.schem").is_file())
        english, vietnamese = ((dist / n).read_text(encoding="utf-8") for n in ("INSTALL.md", "INSTALL.vi.md"))
        self.assertIn("This build was not started on a server yet", english)
        self.assertIn("Chưa kiểm thử", vietnamese)
        self.assertIn("SalyVn / Salyyy", english)
        self.assertIn("jungle_temple/INSTALL.md", names(dist / "jungle_temple-26.3.zip"))

    def test_a_project_only_in_vietnamese(self) -> None:
        root = self.fresh("Tiệm Trà", "--theme", "hội an phố cổ", "--languages", "vi", "--parts", "pack,dialog", "--style", "bough")
        self.assertTrue(list((root / "release").glob("*-resources.zip")))
        code, out, err = call("check", "--project", str(root))
        self.assertEqual(code, 0, out + err)

    def test_cyberpunk_market_with_a_plugin_that_waits(self) -> None:
        folder, state = self.walk("Neon Market", "cyberpunk market")
        self.assertEqual(call("add", "plugin", "--project", str(folder))[0], 0)
        code, out, _ = call("build", "--project", str(folder))
        self.assertEqual(code, 0)
        self.assertIn("not compiled yet", out)
        code, out, _ = call("check", "--project", str(folder))
        self.assertEqual(code, 0)
        self.assertIn("The plugin is not compiled", out)
        source = (folder / "map/spawn.py").read_text(encoding="utf-8")
        self.assertIn("def block(", source)
        self.assertGreater(source.count("d.market_stall"), 0)
        self.assertGreater(len(state["parts"]["map"]["result"]["marks"]), 8)


if __name__ == "__main__":
    unittest.main()
