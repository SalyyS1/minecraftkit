"""The project workflow of scripts/mckit.py: rebuild, undo, look, messages. Offline; no server is started here."""
from __future__ import annotations

import json
import shutil
import sys
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
from project_case import Case, call, names  # noqa: E402,I001  first: it skips the file where numpy or Pillow is missing

import mckit  # noqa: E402
import mckit_build  # noqa: E402
import mckit_history  # noqa: E402
import mckit_look  # noqa: E402
import mckit_project  # noqa: E402
import mckit_themes  # noqa: E402


class Rebuild(Case):
    def test_only_what_changed_is_built_and_undo_brings_it_back(self) -> None:
        folder = self.fresh("Little One", "--theme", "winter", "--parts", "pack,dialog,shader")
        first = (folder / "release/little_one-resources.zip").read_bytes()
        self.assertIn("Nothing changed", call("build", "--project", str(folder))[1])
        # deterministic: the same sources give the same bytes
        call("build", "--all", "--project", str(folder))
        self.assertEqual(first, (folder / "release/little_one-resources.zip").read_bytes())

        menu = folder / "dialog/menu.json"
        before = menu.read_text(encoding="utf-8")
        menu.write_text(before.replace("Come closer to the fire", "Sit down"), encoding="utf-8")
        note = folder / "note.txt"
        note.write_text("mine", encoding="utf-8")
        built = []
        with mock.patch.dict(mckit_build.BUILDERS, {k: (lambda p, o, k=k, f=f: built.append(k) or f(p, o)) for k, f in mckit_build.BUILDERS.items()}):
            code, out, _ = call("build", "--project", str(folder))
            self.assertEqual((code, built), (0, ["dialog"]))
            self.assertIn("pack    unchanged", out)
            config = json.loads((folder / "mckit.json").read_text(encoding="utf-8"))
            config["theme"]["colors"]["accent"] = "#12CB9F"
            (folder / "mckit.json").write_text(json.dumps(config), encoding="utf-8")
            built.clear()
            call("build", "--project", str(folder))
            self.assertEqual(built, ["pack", "dialog", "shader"], "one colour reaches every part")

        self.assertEqual(call("undo", "--project", str(folder))[0], 0)
        self.assertNotIn("#12CB9F", (folder / "mckit.json").read_text(encoding="utf-8"))
        self.assertIn("Sit down", menu.read_text(encoding="utf-8"))
        self.assertEqual(call("undo", "--project", str(folder))[0], 0)
        self.assertEqual(menu.read_text(encoding="utf-8"), before)
        self.assertEqual(first, (folder / "release/little_one-resources.zip").read_bytes())
        # Nothing is lost: the newest version is still in the list, and the note as well
        newest = max(n for n, s in mckit_history.steps(mckit_project.Project.load(folder)) if "note.txt" in s["files"])
        call("undo", "--to", str(newest), "--project", str(folder))
        self.assertEqual(note.read_text(encoding="utf-8"), "mine")
        code, _, err = call("undo", "--to", "999", "--project", str(folder))
        self.assertEqual(code, 2)
        self.assertIn("undo --list", err)

    def test_another_hour_builds_the_map_again(self) -> None:
        folder = self.fresh("Hours", "--theme", "winter", "--parts", "map", "--no-build")
        project = mckit_project.Project.load(folder)
        before = mckit_build.part_key(project, "map")
        project.config["time"] = "night"
        self.assertNotEqual(before, mckit_build.part_key(project, "map"))

    def test_a_project_made_with_dist_keeps_it(self) -> None:
        folder = self.fresh("Older", "--theme", "royal", "--parts", "shader")
        (folder / "release").rename(folder / "dist")
        (folder / "shader/effects.json").write_text('{"features": {"overlays": {}}}', encoding="utf-8")
        code, out, _ = call("ship", "--project", str(folder))
        self.assertEqual(code, 0)
        self.assertTrue((folder / "dist/INSTALL.md").is_file())
        self.assertFalse((folder / "release").exists())

    def test_own_files_and_foreign_packs_are_joined_and_conflicts_named(self) -> None:
        folder = self.fresh("Joined", "--theme", "royal", "--parts", "pack")
        with zipfile.ZipFile(folder / "extra/friend.zip", "w") as z:
            z.writestr("assets/friend/textures/item/a.png", b"x")
            z.writestr("assets/friend/lang/en_us.json", "{}")
        self.assertEqual(call("build", "--project", str(folder))[0], 0)
        self.assertIn("assets/friend/textures/item/a.png", names(folder / "release/joined-resources.zip"))
        own = folder / "extra/mine/data/joined/function/give/crown_sword.mcfunction"
        own.parent.mkdir(parents=True)
        own.write_text("say hi\n", encoding="utf-8")
        code, _, err = call("build", "--project", str(folder))
        self.assertEqual(code, 2)
        self.assertIn("extra/mine", err)
        self.assertIn("give/crown_sword", err)


class Looking(Case):
    def test_page_is_self_contained_and_the_picture_small_enough_to_read(self) -> None:
        folder = self.fresh("Seen", "--theme", "sakura", "--parts", "pack,dialog", "--languages", "en,vi")
        project = mckit_project.Project.load(folder)
        self.assertFalse(mckit_look.looked(project, project.state()))
        code, out, err = call("look", "--project", str(folder))
        self.assertEqual(code, 0, out + err)
        self.assertTrue(mckit_look.looked(project, project.state()))
        page = (folder / "look/preview.html").read_text(encoding="utf-8")
        self.assertNotRegex(page, r'(?:src|href)="(?!data:|#)')
        self.assertIn('data-plain="1"', page)
        self.assertLess((folder / "look/sheet.jpg").stat().st_size, 200_000)


class UndoOnePiece(Case):
    def test_old_colours_come_back_and_the_rest_stays(self) -> None:
        folder = self.fresh("Blue", "--theme", "winter", "--parts", "pack,shader")
        config, effects = folder / "mckit.json", folder / "shader/effects.json"
        first = json.loads(config.read_text(encoding="utf-8"))["theme"]["colors"]
        changed = json.loads(config.read_text(encoding="utf-8"))
        changed["theme"]["colors"]["deep"] = "#050510"
        config.write_text(json.dumps(changed), encoding="utf-8")
        call("build", "--project", str(folder))
        effects.write_text('{"features": {"overlays": {}}}', encoding="utf-8")      # added since
        call("build", "--project", str(folder))
        code, out, err = call("undo", "--only", "colors", "--project", str(folder))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(config.read_text(encoding="utf-8"))["theme"]["colors"], first)
        self.assertEqual(effects.read_text(encoding="utf-8"), '{"features": {"overlays": {}}}')
        self.assertEqual(call("undo", "--only", "shader", "--project", str(folder))[0], 0)
        self.assertIn("text_effects", effects.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(config.read_text(encoding="utf-8"))["theme"]["colors"], first)
        self.assertIn("colors, theme, pack", call("undo", "--only", "weather", "--project", str(folder))[2])


class Messages(Case):
    def stop(self, *args: str) -> str:
        code, _, err = call(*args)
        self.assertEqual(code, 2, err)
        self.assertIn("What to do:", err)
        return err

    def test_every_stop_says_what_to_do(self) -> None:
        empty = self.base / "empty"
        empty.mkdir()
        self.assertIn("No mckit.json", self.stop("status", "--project", str(empty)))
        self.assertIn("--namespace", self.stop("new", "???", "--folder", str(self.base / "q")))
        self.assertIn("Unknown language", self.stop("new", "A", "--languages", "xx", "--folder", str(self.base / "q")))
        self.assertIn("theme.colors.accent", self.stop("new", "A", "--colors", "nocolour", "--folder", str(self.base / "q")))
        self.assertFalse((self.base / "q").exists(), "a failed start leaves nothing behind")

        folder = self.fresh("Talk", "--theme", "pirate", "--parts", "dialog", "--no-build")
        self.assertIn("already a project", self.stop("new", "Talk", "--folder", str(folder)))
        self.assertIn("EULA", self.stop("try", "--project", str(folder)))
        good = (folder / "mckit.json").read_text(encoding="utf-8")
        for change, wanted in (({"minecraft": "1.20.4"}, "1.21.11"), ({"platform": "folia"}, "paper"), ({"parts": ["magic"]}, "Unknown part"), ({"namespace": "Not Good"}, "namespace")):
            (folder / "mckit.json").write_text(json.dumps({**json.loads(good), **change}), encoding="utf-8")
            self.assertIn(wanted, self.stop("status", "--project", str(folder)))
        (folder / "mckit.json").write_text(good[:-3], encoding="utf-8")
        self.assertIn("line", self.stop("status", "--project", str(folder)))
        (folder / "mckit.json").write_text(good, encoding="utf-8")

        call("build", "--project", str(folder))
        result = folder / "release"
        (result / ".made-by-mckit").unlink()
        (result / "mine.txt").write_text("keep me", encoding="utf-8")
        (folder / "dialog/menu.json").write_text((folder / "dialog/menu.json").read_text(encoding="utf-8") + "\n", encoding="utf-8")
        self.assertIn("was not made by mckit", self.stop("build", "--project", str(folder)))
        self.assertEqual((result / "mine.txt").read_text(encoding="utf-8"), "keep me")

    def test_a_mistake_in_the_map_script_names_its_line(self) -> None:
        folder = self.fresh("Lines", "--theme", "desert", "--parts", "map", "--no-build")
        (folder / "map/spawn.py").write_text("import numpy\n\ndef make(theme):\n    return 1 / 0\n", encoding="utf-8")
        self.assertIn("line 4: ZeroDivisionError", self.stop("build", "--project", str(folder)))
        (folder / "map/spawn.py").write_text("def make(theme):\n    return 5\n", encoding="utf-8")
        self.assertIn("instead of the Map", self.stop("build", "--project", str(folder)))

    def test_unknown_words_are_handed_to_the_assistant(self) -> None:
        folder = self.base / "school"
        code, _, err = call("new", "Khoảng Trời", "--folder", str(folder), "--theme", "sv bói bài", "--no-build")
        self.assertEqual(code, 2)
        for word in ("--as", "--kind", "xianxia", "bói bài"):
            self.assertIn(word, err)
        code, _, err = call("new", "Khoảng Trời", "--folder", str(folder), "--theme", "sv vá xe đạp", "--no-build")      # "xe" alone is no city
        self.assertEqual(code, 2)
        self.assertIn("only a guess", err)
        self.assertFalse(folder.exists(), "nothing was written")
        code, out, err = call("new", "School", "--folder", str(folder), "--theme", "sv trường học", "--parts", "map", "--no-build")      # a kind the kit knows: nothing to hand over
        self.assertEqual(code, 0, out + err)
        for word in ("School roleplay", "Chưa có sẵn: chuông, thời khóa biểu", "missing for this kind"):
            self.assertIn(word, out)
        self.assertEqual(json.loads((folder / "mckit.json").read_text(encoding="utf-8"))["kind"], "school")
        shutil.rmtree(folder)
        code, out, err = call("new", "School", "--folder", str(folder), "--theme", "sv trường học", "--as", "royal arena red", "--parts", "map", "--no-build")
        self.assertEqual(code, 0, out + err)
        theme = json.loads((self.base / "school" / "mckit.json").read_text(encoding="utf-8"))["theme"]
        self.assertEqual((theme["name"], theme["as"], theme["colors"]["accent"]), ("sv trường học", "royal arena red", "blood"))
        self.assertIn("Round arena", (self.base / "school" / "map" / "spawn.py").read_text(encoding="utf-8"))
        self.assertEqual(mckit_themes.of_project(theme)["land"]["landmark"], "arena")

    def test_status_names_one_next_step(self) -> None:
        folder = self.fresh("Steps", "--theme", "tech", "--parts", "shader", "--no-build")
        self.assertRegex(call("status", "--project", str(folder))[1], r"Next: .* build ")
        call("build", "--project", str(folder))
        self.assertRegex(call("status", "--project", str(folder))[1], r"Next: .* look ")


if __name__ == "__main__":
    unittest.main()
