"""3D crates: chances, the one-time note of the prize, and the scene of scripts/crate_kit.py."""
import copy
import io
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from PIL import Image  # noqa: E402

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

    def test_a_model_may_have_its_own_words_for_its_clips(self):
        prizes = [{"item": "stone", "weight": 1}, {"item": "dirt", "weight": 1}]
        films_of = lambda clips: ck.films(ck.settle(crate(prizes, clips=clips), ROOT)[2])
        films, _ = films_of({"open": "short", "short": "open"})
        usual, _ = ck.films(ck.settle(crate(prizes), ROOT)[2])
        length = lambda f: f.rig.clips[f.clip]["length"]
        self.assertEqual([length(f) for f in films], [length(f) for f in usual][::-1])
        with self.assertRaises(ck.Bad): films_of({"open": "unlock"})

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
        self.assertEqual(len([t for t in used if "tint_" in t]), 5)
        self.assertEqual(len(used), 10)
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
            lines = self.fn[f"film/{key}/run"]
            at = lambda name: int(re.search(r"matches (\d+) ", next(x for x in lines if x.endswith(f"function crate:{name}")))[1])
            self.assertEqual((at("land"), at("reward")), (tick, tick + ck.HOLD))
            self.assertLess(tick + ck.HOLD, end)

    def test_prize_leaves_the_crate_when_it_is_paid(self):
        """Else the weapon in the hand covers the same weapon over the crate, and the name stands on the screen twice."""
        lines = self.fn["reward"]
        pay = next(k for k, x in enumerate(lines) if "function crate:pay" in x)
        name, picture = (next(k for k, x in enumerate(lines) if w in x) for w in ("tag=crate.name] run kill @s", "prize] run item replace entity @s contents with minecraft:air"))
        self.assertTrue(name < pay and picture < pay)
        for n in range(1, 7): self.assertIn('"crate.name"', self.fn[f"name/{n}"][0])
        rig = ck.Rig(ROOT / "site/models/hands_crate.bbmodel")          # the clip lets it leap away in the same moment
        for clip in ("open", "short"):
            size = [ck.np.linalg.norm(p[0], axis=0).mean() for p in rig.poses(rig.clips[clip])[rig.find("prize")]]
            gone = self.packs["land"][f"show1/{clip}"] + ck.HOLD
            self.assertGreater(size[gone - 8], .9, clip)
            self.assertLess(size[gone], .05, clip)

    def test_light_can_be_seen_through(self):
        """Solid pixels of one colour looked like loose pieces of wood."""
        rig = ck.Rig(ROOT / "site/models/hands_crate.bbmodel")
        sheets = {k: ck.np.array(Image.open(io.BytesIO(t["png"])).convert("RGBA")) for k, t in enumerate(rig.textures)}
        for bone in ("shine", "tint_beam", "tint_sparks", "tint_ring", "tint_star"):
            for cube in rig.bones[rig.find(bone)].cubes:
                for face in cube["faces"].values():
                    if face.get("texture") is None: continue
                    x0, y0, x1, y1 = (int(round(v)) for v in face["uv"])
                    alpha = sheets[face["texture"]][min(y0, y1):max(y0, y1), min(x0, x1):max(x0, x1), 3]
                    self.assertLess(alpha.max(), 255, bone)

    def test_a_prize_is_named_once(self):
        """The name floats over the prize: no action bar beside it, and no chat line for the winner himself."""
        rare = next(l for n, l in self.fn.items() if n.startswith("pay/") and any("tellraw @a" in x for x in l))
        self.assertIn("unless entity @e[type=minecraft:item_display,tag=crate.root", next(x for x in rare if "actionbar" in x))
        self.assertTrue(all("tag=!crate.me" in x for x in rare if "tellraw @a" in x))
        self.assertNotIn("crate:pay", "\n".join(self.fn["land"]))
        self.assertIn('"color":"#F2B134"', "\n".join(self.fn["name/6"]).split("rarity.legendary")[1])

    def test_light_of_the_burst_is_short(self):
        rig = ck.Rig(ROOT / "site/models/hands_crate.bbmodel")
        for clip in ("open", "short"):
            poses = rig.poses(rig.clips[clip])
            for bone in ("shine", "tint_beam", "tint_sparks"):
                seen = [t for t, p in enumerate(poses[rig.find(bone)]) if ck.np.linalg.norm(p[0], axis=0).mean() > .05]
                self.assertTrue(0 < seen[-1] - seen[0] <= 12, bone)

    def test_preview_shows_the_real_chances(self):
        text = "\n".join(self.fn["preview/river"])
        for c in ("40 %", "17 %", "1 %"): self.assertIn(c, text)

    def test_numbers_of_the_preview_stand_under_each_other(self):
        """Text in front of every name must be equally wide: digits 6, point 2, space 4, bold space 5 pixels."""
        prizes = [{"item": "stone", "chance": 87.5}, {"item": "dirt", "chance": 12.25}, {"item": "bread", "chance": .245}, {"item": "stick", "chance": .005}]
        line = functions(ck.build(crate(prizes), ROOT)["data"])["preview/a"][0]
        rows = re.findall(r'"extra":\[\{"text":"( *)"\},\{"text":"( *)","bold":true\},\{"text":"([\d.]+) %","color":"white"\},\{"text":"( *)"\},\{"text":"( *)","bold":true\}', line)
        self.assertEqual([r[2] for r in rows], ["87.5", "12.25", "0.245", "0.005"])
        size = lambda n: sum(2 if c == "." else 6 for c in n)
        self.assertEqual(len({4 * len(a) + 5 * len(b) + size(n.split(".")[0]) for a, b, n, *_ in rows}), 1)
        self.assertEqual(len({4 * len(a + c) + 5 * len(b + d) + size(n) for a, b, n, c, d in rows}), 1)

    def test_dialog_lists_every_prize(self):
        self.assertEqual("\n".join(self.fn["preview/river"]).count('"minecraft:item"'), len(ck.EXAMPLE["crates"][0]["prizes"]))

    def test_same_input_same_bytes(self):
        again = ck.build(copy.deepcopy(ck.EXAMPLE), ROOT)
        self.assertEqual(ck.zipped(self.packs["data"]), ck.zipped(again["data"]))
        json.dumps({k: v for k, v in self.res.items() if not isinstance(v, bytes)})


if __name__ == "__main__":
    unittest.main()
