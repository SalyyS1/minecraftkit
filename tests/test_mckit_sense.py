"""mckit check finds what a visitor would trip over: dead buttons, purchases without goods, raw words. And it is silent about a clean project."""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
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
import mckit_quests  # noqa: E402
import mckit_sense  # noqa: E402
import player_exam  # noqa: E402
from mckit_project import Project  # noqa: E402

DO = "execute if score #do t.ui_tmp matches {} run return run function {}"


def call(*args: str) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = mckit.main(list(args))
    return code, out.getvalue()


def pack(**functions: str) -> mckit_sense.Pack:
    return mckit_sense.Pack({f"data/t/function/{name.replace('__', '/')}.mcfunction": text.encode() for name, text in functions.items()})


class WhatAFunctionDoes(unittest.TestCase):
    def test_kinds(self) -> None:
        p = pack(nothing="# only a note\n\n", scores="scoreboard players set #x t.tmp 1\ndata modify storage t:x a set value 1\n", talk='tellraw @s "hi"\n', act="execute as @s if score @s t.a matches 1.. run give @s stone\n",
                 test="execute if entity @s[tag=x]\n", chain="execute if score @s t.a matches 1 run return run function t:act\n", round="function t:round\n", later="schedule function t:act 10t\n", gone="function t:not_there\n",
                 text='tellraw @s {"text":"Click to run away","click_event":{"action":"run_command","command":"trigger x"}}\n', skill="scoreboard players add @s t.skill_jump 1\n")
        kinds = lambda name: p.does(f"t:{name}")[0]
        for name in ("nothing", "scores", "test", "round", "gone"):
            self.assertEqual(kinds(name), set(), name)
        for name, found in (("talk", "talks"), ("text", "talks"), ("act", "acts"), ("chain", "acts"), ("later", "acts"), ("skill", "acts")):
            self.assertEqual(kinds(name), {found}, name)
        self.assertEqual(p.does("t:gone")[1], ["t:not_there"])

    def test_a_macro_is_read_with_its_values(self) -> None:
        p = pack(shop__buy="$execute unless score @s t.coins matches $(price).. run return run function t:shop/no\n$scoreboard players remove @s t.coins $(price)\nscoreboard players add @s t.bought 1\n$function t:give/$(item)\n",
                 shop__no='title @s actionbar "no"\n', give__sword="give @s iron_sword\n", give__empty="# planted\n")
        self.assertEqual(p.does('t:shop/buy {item:"sword",price:5}')[0], {"talks", "pays", "acts"})
        self.assertEqual(p.does('t:shop/buy {item:"empty",price:5}')[0], {"talks", "pays"})
        self.assertEqual(p.does('t:shop/buy {item:"shield",price:5}'), ({"talks", "pays"}, ["t:give/shield"]))
        self.assertIn("acts", p.does("t:shop/buy")[0])                                               # unknown values: no false alarm

    def test_raw_words(self) -> None:
        for text in ("Make a wish, null.", "Hello ${player.name}!", "Hi {player}", "Hi %player_name%", "&6Shop", "Buy &aapples", "<gold>Shop</gold>", "[object Object]", "Price: undefined"):
            self.assertTrue(mckit_sense.raw(text), text)
        for text in ("Nullarbor", "Annulled", "Talk to {npc} on {server} about {item:trinket}", "50% off, 20 % more", "Q&A: rock&roll", "R & D", "3 < 5 > 2", "Tìm 5 món", "I <3 you", "Null Island"):
            self.assertIsNone(mckit_sense.raw(text), text)
        self.assertIsNone(mckit_sense.raw("null Punkte", "de"))


class ACleanProjectAndABrokenOne(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.base = Path(temp.name)
        patch = mock.patch.dict(os.environ, {"MCKIT_CACHE": str(cls.base / "cache")})
        patch.start()
        cls.addClassCleanup(patch.stop)
        code, out = call("new", "Lantern Cove", "--theme", "lantern town market quests", "--languages", "en,vi", "--parts", "pack,dialog,quests", "--folder", str(cls.base / "clean"))
        assert code == 0, out
        cls.clean = Project.load(cls.base / "clean")

    def test_a_clean_project_has_none(self) -> None:
        self.assertEqual(mckit_sense.findings(self.clean), [])
        targets = mckit_sense.Pack(mckit_sense.mckit_version.finished(self.clean, "data")).buttons()
        self.assertTrue(any("shop/buy" in t for t in targets) and any("quest/claim_buy" in t for t in targets))      # it did look at something

    def test_planted_faults_are_found_each_with_its_file(self) -> None:
        broken = self.base / "broken"
        shutil.copytree(self.clean.root, broken)
        self.assertEqual(set(player_exam.plant_files(broken, ["raw-text", "paid-nothing", "wrong-price"])), {"raw-text", "paid-nothing", "wrong-price"})
        menu = json.loads((broken / "dialog/menu.json").read_text(encoding="utf-8"))
        for number, (name, run) in enumerate((("Tavern", "lantern_cove:exam/nothing"), ("Harbour", "lantern_cove:exam/not_there"))):
            menu["pages"]["home"]["buttons"][number] = {"label": name, "width": 80, "click": {"run": run}}
        (broken / "dialog/menu.json").write_text(json.dumps(menu, ensure_ascii=False), encoding="utf-8")
        player_exam._own_function(broken, "lantern_cove", "exam/nothing", "planted: it does nothing")
        code, out = call("check", "--json", "--project", str(broken))
        self.assertEqual(code, 1)
        said = "does nothing|gives nothing|Players read|does not stand on it"
        found = {(re.search(said, f["problem"])[0], f["level"], f["file"]) for f in json.loads(out[out.index("{"):])["findings"] if re.search(said, f["problem"])}
        own = "extra/datapack/data/lantern_cove/function"
        self.assertEqual(found, {("does nothing", "error", f"{own}/exam/nothing.mcfunction"), ("does nothing", "error", "dialog/menu.json"), ("gives nothing", "error", f"{own}/give/exam_nothing.mcfunction"),
                                 ("does not stand on it", "warning", "dialog/menu.json"), ("Players read", "warning", "dialog/menu.json")})
        self.assertIn("'Tavern' on the page home does nothing", out)
        self.assertIn("lantern_cove:exam/not_there does not exist", out)

    def test_every_way_stands_once_on_the_first_page(self) -> None:
        home = json.loads(self.clean.source("dialog").read_text(encoding="utf-8"))["pages"]["home"]
        labels = [json.dumps(b["label"]) for b in home["buttons"]]
        written = json.dumps([e for e in home["elements"] if e["type"] in ("text", "card")])
        self.assertEqual([x for x in labels if x in written], [])
        self.assertEqual([e["click"] for e in home["elements"] if e.get("click")], [b["click"] for b in home["buttons"]])      # the picture and its button do the same


class TheWay(unittest.TestCase):
    """The first quest says where to look."""

    def test_the_nearest_missing_thing_is_shown(self) -> None:
        lines = mckit_quests.lead("t", "find", [(0.5, 61.9, 40.5), (-10.5, 63.9, 0.5)])
        self.assertIn("scoreboard players set #x t.tmp -11", lines)                                   # the block of -10.5
        self.assertEqual(sum("anchored eyes facing" in x for x in lines), 2)
        self.assertEqual(lines[-1], "execute if score #near t.tmp matches 2 anchored eyes facing -10.5 63.9 0.5 run function t:quest/sparks")
        self.assertTrue(all(x.startswith(("#", "execute", "scoreboard")) for x in lines))


if __name__ == "__main__":
    unittest.main()
