"""3D crates: chances, the one-time note of the prize, and the scene of scripts/crate_kit.py."""
import copy
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import crate_kit as ck  # noqa: E402


def functions(files, ns="crate"):
    pre = f"data/{ns}/function/"
    return {k[len(pre):-11]: v.splitlines() for k, v in files.items() if k.startswith(pre)}


def crate(prizes, **more):
    return {"crates": [{"id": "a", "prizes": prizes, **more}]}


class Chances(unittest.TestCase):
    def test_ranges_cover_everything_once(self):
        for prizes in ([{"item": "stone", "chance": 33.333}, {"item": "dirt", "chance": 66.667}], [{"item": "stone", "weight": w} for w in (1, 1, 1)], [{"item": "stone", "weight": 7}, {"item": "dirt", "weight": .5}]):
            got = ck.settle(crate(prizes), ROOT)[2][0]["prizes"]
            self.assertEqual((got[0]["low"], got[-1]["high"]), (1, ck.FULL))
            for a, b in zip(got, got[1:]): self.assertEqual(a["high"] + 1, b["low"])

    def wrong(self, prizes, words, **more):
        with self.assertRaises(ck.Bad) as e: ck.settle(crate(prizes, **more), ROOT)
        self.assertIn(words, str(e.exception))

    def test_mistakes_are_told_in_words(self):
        self.wrong([{"item": "stone", "chance": 50}, {"item": "dirt", "chance": 47.5}], "add up to 97.5 %, missing: 2.5 %")
        self.wrong([{"item": "stone", "chance": 50}, {"item": "dirt", "weight": 3}], "not a mix")
        self.wrong([{"item": "stone", "chance": 0}, {"item": "dirt", "chance": 100}], "above 0")
        self.wrong([{"item": "stone", "chance": 99.9999}, {"item": "dirt", "chance": .0001}], "three digits")
        self.wrong([{"item": "stone", "weight": 1}], "2 to 100 prizes")
        self.wrong([{"command": "say hi", "weight": 1}, {"item": "dirt", "weight": 1}], "only a command")
        self.wrong([{"item": "stone", "weight": 1, "rarity": "mythic"}, {"item": "dirt", "weight": 1}], "rarity 'mythic'")
        self.wrong([{"item": "stone", "weight": 1}, {"item": "dirt", "weight": 1}], "not found", model="none.bbmodel")

    def test_table_counts_all_openings(self):
        lines = ck.table(ck.EXAMPLE, ROOT, openings=500)
        self.assertEqual(sum(int(re.search(r", (\d+) of 500", x)[1]) for x in lines[1:]), 500)


class Pack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packs = ck.build(copy.deepcopy(ck.EXAMPLE), ROOT)
        cls.res, cls.fn = cls.packs["resources"], functions(cls.packs["data"])

    def test_every_called_function_exists(self):
        for name, lines in self.fn.items():
            for line in lines:
                if line.startswith("#"): continue
                self.assertEqual(line.count("{"), line.count("}"), f"{name}: {line}")
                for f in re.findall(r"\bfunction crate:([a-z0-9_/]+)", line): self.assertIn(f, self.fn, f"{name} calls {f}")

    def test_prizes_and_colours_find_their_displays(self):
        """The tags that dress a show must be tags that clip_pack really gives to its displays."""
        start = "\n".join(self.fn["film/show1/open/start"])
        used = {t for n in ("dress", "tint", "others/river") for x in self.fn[n] for t in re.findall(r"@s\[tag=([a-z0-9_.]+)\]", x)}
        self.assertEqual(len([t for t in used if "tint_" in t]), 4)
        self.assertEqual(len(used), 9)
        for t in used: self.assertIn(f'"{t}"', start)

    def test_key_first_then_prize_in_one_function(self):
        lines = self.fn["open/river"]
        key = next(k for k, x in enumerate(lines) if "run clear @s" in x)
        none = next(k for k, x in enumerate(lines) if "#paid crate.t matches 0" in x)
        first = next(k for k, x in enumerate(lines) if "@s crate.owed" in x and "set" in x)
        self.assertTrue(key < none < first)
        self.assertIn("crate.owed matches 1.. run return", lines[1])

    def test_note_is_removed_before_the_prize_is_given(self):
        lines = self.fn["pay"]
        away = lines.index("scoreboard players set @s crate.owed 0")
        self.assertTrue(all(k > away for k, x in enumerate(lines) if "function crate:pay/" in x))
        self.assertIn("Health:0.0f", lines[1])
        givers = [n for n, l in self.fn.items() if any(re.search(r"\bgive @s", x) for x in l) and not n.startswith("key/")]
        self.assertTrue(all(n.startswith("pay/") for n in givers))
        self.assertEqual({n for n, l in self.fn.items() if any("function crate:pay/" in x for x in l)}, {"pay"})

    def test_rarity_colour_reaches_the_glowing_parts(self):
        tinted = [k for k in self.res if "/models/" in k and "/tint_" in k]
        self.assertTrue(tinted)
        for k in tinted:
            self.assertTrue(all("tintindex" in f for e in self.res[k]["elements"] for f in e["faces"].values()))
            self.assertIn("tints", self.res[k.replace("models/item", "items")]["model"])

    def test_prize_lands_before_the_scene_ends(self):
        for key, tick in self.packs["land"].items():
            end = int(re.search(r"matches (\d+)\.\. run return", "\n".join(self.fn[f"film/{key}/run"]))[1])
            self.assertTrue(10 < tick < end - 20, key)

    def test_preview_shows_the_real_chances(self):
        text = "\n".join(self.fn["preview/river"])
        for c in ("40 %", "17 %", "1 %"): self.assertIn(c, text)

    def test_dialog_lists_every_prize(self):
        self.assertEqual("\n".join(self.fn["preview/river"]).count('"minecraft:item"'), len(ck.EXAMPLE["crates"][0]["prizes"]))

    def test_same_input_same_bytes(self):
        again = ck.build(copy.deepcopy(ck.EXAMPLE), ROOT)
        self.assertEqual(ck.zipped(self.packs["data"]), ck.zipped(again["data"]))
        json.dumps({k: v for k, v in self.res.items() if not isinstance(v, bytes)})


if __name__ == "__main__":
    unittest.main()
