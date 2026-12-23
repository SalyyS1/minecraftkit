"""First-person weapons: settings, frames, item files and the functions of scripts/hands_kit.py."""
import copy
import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import hands_kit as hk  # noqa: E402


def functions(files, ns="hands"):
    pre = f"data/{ns}/function/"
    return {k[len(pre):-11]: v.splitlines() for k, v in files.items() if k.startswith(pre)}


class Pack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packs = hk.build(copy.deepcopy(hk.EXAMPLE), ROOT)
        cls.res, cls.data, cls.fn = cls.packs["resources"], cls.packs["data"], functions(cls.packs["data"])

    def test_every_named_thing_exists(self):
        for name, lines in self.fn.items():
            for line in lines:
                if line.startswith("#"): continue
                self.assertEqual(line.count("{"), line.count("}"), f"{name}: {line}")
                for f in re.findall(r"\bfunction hands:([a-z0-9_/]+)", line): self.assertIn(f, self.fn, f"{name} calls {f}")
                for m in re.findall(r"item modify entity @s \S+ hands:([a-z0-9_]+)", line): self.assertIn(f"data/hands/item_modifier/{m}.json", self.data)
                for p in re.findall(r"predicate hands:([a-z0-9_]+)", line): self.assertIn(f"data/hands/predicate/{p}.json", self.data)

    def test_models_fit_the_box_and_have_their_pictures(self):
        models = {k: v for k, v in self.res.items() if "/models/" in k}
        self.assertGreater(len(models), 300)
        for name, m in models.items():
            self.assertTrue(m["elements"] or "/f" in name, name)
            for e in m["elements"]:
                self.assertTrue(all(-16 <= x <= 32 for x in e["from"] + e["to"]), name)
                self.assertTrue(all(a <= b for a, b in zip(e["from"], e["to"])), name)
                for f in e["faces"].values(): self.assertIn(f["texture"][1:], m["textures"], name)
            for t in m["textures"].values(): self.assertIn(f"assets/hands/textures/{t.split(':')[1]}.png", self.res)
            for d in m["display"].values(): self.assertLessEqual(max(map(abs, d.get("scale", [1]))), 4, name)

    def test_item_files_point_at_models(self):
        def walk(v):
            if isinstance(v, dict):
                if v.get("type") == "minecraft:model": yield v["model"]
                for x in v.values(): yield from walk(x)
            elif isinstance(v, list):
                for x in v: yield from walk(x)
        for w in ("pistol", "crossbow", "lance", "halberd", "daggers"):
            item = self.res[f"assets/hands/items/{w}.json"]
            self.assertFalse(item["hand_animation_on_swap"])         # else every frame would dip the hand
            for m in walk(item): self.assertIn(f"assets/hands/models/{m.split(':')[1]}.json", self.res)

    def test_frames_of_a_scene_are_in_the_item_file(self):
        """The function shows frame first + tick; the item file must know that number."""
        item = json.dumps(self.res["assets/hands/items/pistol.json"])
        first = int(next(x for x in self.fn["pistol/go/fire"] if " hands.f " in x).split()[-1])
        self.assertIn(f'"threshold": {first}', item)
        self.assertIn(f'"threshold": {first + 1}', item)

    def test_other_players_do_not_see_the_gloves(self):
        w = next(x for x in self.packs["weapons"] if x["id"] == "pistol")
        rig = w["rig"]
        poses = rig.poses(rig.clips["idle"])
        self.assertLess(len(hk.frame(rig, poses, 0, skip=("fp_*",))), len(hk.frame(rig, poses, 0)))

    def test_a_weapon_in_the_bag_waits_in_the_first_picture_of_its_draw_scene(self):
        """The client shows a new slot at once, the scene follows a moment later: no resting pose may flash up in between."""
        self.assertEqual(self.data["data/hands/item_modifier/rest.json"][0]["floats"]["values"], [hk.AWAY])
        for w in hk.EXAMPLE["weapons"]:
            self.assertIn("custom_model_data={\"floats\":[-1", self.fn[f"give/{w['id']}"][-1])
            def dispatch(node):
                if isinstance(node, dict):
                    if node.get("property") == "minecraft:custom_model_data" and node.get("index") == 0: yield node
                    for v in node.values(): yield from dispatch(v)
                elif isinstance(node, list):
                    for v in node: yield from dispatch(v)
            held = self.res[f"assets/hands/items/{w['id']}.json"]["model"]["cases"][0]
            for d in dispatch(held):
                self.assertEqual(d["fallback"], d["entries"][1]["model"], w["id"])
                self.assertNotEqual(d["fallback"], d["entries"][0]["model"], w["id"])

    def test_slots_show_a_bright_side(self):
        """Without front light the game shades a slot model like a block, and the side the player sees is the dark one."""
        for w in hk.EXAMPLE["weapons"]:
            shown = json.loads(json.dumps(self.res[f"assets/hands/items/{w['id']}.json"]))["model"]["fallback"]["model"].split("/", 1)[1]
            self.assertEqual(self.res[f"assets/hands/models/item/{shown}.json"].get("gui_light"), "front", w["id"])

    def test_lance_stays_where_the_clip_puts_it(self):
        """The game turns a held lance; the display of the last frame must undo exactly that."""
        last = max((k for k in self.res if "/models/item/lance/u" in k), key=lambda k: int(k.rsplit("/u", 1)[1][:-5]))
        d = self.res[last]["display"]["firstperson_righthand"]
        rx, ry, rz = d["rotation"]
        turn = hk.matrix((rx, 0, 0)) @ hk.matrix((0, ry, 0)) @ hk.matrix((0, 0, rz))
        game, shift = hk.lowered(50, 2)
        self.assertLess(abs(game @ turn - hk.np.eye(3)).max(), .001)
        self.assertLess(abs(game @ (hk.np.array(d["translation"]) / 16) + shift - hk.HAND).max(), .001)

    def test_load_is_checked_before_a_shot_and_paid(self):
        t = self.fn["pistol/try"]
        self.assertLess(t.index("function hands:pistol/count"), next(k for k, x in enumerate(t) if "pistol/shoot" in x))
        self.assertIn("scoreboard players remove @s hands.a 1", self.fn["pistol/shoot"])

    def test_the_shooter_is_never_hit(self):
        self.assertIn("tag=!hands.me", "\n".join(self.fn["pistol/ray"]))
        self.assertEqual(self.fn["pistol/shoot"].count("tag @s remove hands.me"), 1)

    def test_same_input_same_bytes(self):
        s = {"weapons": [{"id": "pistol", "kind": "gun"}]}
        self.assertEqual(*(hk.zipped(p["resources"]) + hk.zipped(p["data"]) for p in (hk.build(copy.deepcopy(s), ROOT) for _ in range(2))))


class Settings(unittest.TestCase):
    def wrong(self, change, words):
        s = copy.deepcopy(hk.EXAMPLE)
        s["weapons"] = [{**s["weapons"][0], **change}]
        with self.assertRaises(hk.Bad) as e: hk.build(s, ROOT)
        self.assertIn(words, str(e.exception))

    def test_mistakes_are_told_in_words(self):
        self.wrong({"kind": "sword"}, "kind must be one of")
        self.wrong({"damge": 3}, "unknown setting 'damge'")
        self.wrong({"magazine": 40}, "magazine must be 1 to 12")
        self.wrong({"model": "nothing.bbmodel"}, "there is no model nothing.bbmodel")
        self.wrong({"model": "hands_lance.bbmodel"}, "no clip named fire")
        self.wrong({"range": 500}, "range must be")
        self.wrong({"spread": 50}, "spread is how far")
        self.wrong({"lore": 7}, "lore is a text")
        self.wrong({"color": "gold"}, "color is the colour of the name")

    def test_a_weapon_without_a_model_gets_the_way_on(self):
        with self.assertRaises(hk.Bad) as e: hk.build({"weapons": [{"id": "katana", "kind": "melee"}]}, ROOT)
        for words in ('"model": "hands_daggers.bbmodel"', "hands_halberd.bbmodel", "copy site/src/hands_daggers.py"): self.assertIn(words, str(e.exception))
        self.assertNotIn("hands_lance.bbmodel", str(e.exception))
        self.assertTrue(hk.build({"weapons": [{"id": "katana", "kind": "melee", "model": "hands_daggers.bbmodel"}]}, ROOT)["report"])

    def test_a_model_may_have_its_own_words_for_its_clips(self):
        with tempfile.TemporaryDirectory() as folder:
            m = json.loads((ROOT / "site/models/hands_pistol.bbmodel").read_text(encoding="utf-8"))
            for clip in m["animations"]: clip["name"] = {"fire": "shoot"}.get(clip["name"], clip["name"])
            (Path(folder) / "gun.bbmodel").write_text(json.dumps(m), encoding="utf-8")
            one = {"id": "pistol", "kind": "gun", "model": "gun.bbmodel"}
            with self.assertRaises(hk.Bad) as e: hk.settle(one, Path(folder))
            self.assertIn('"clips": {"fire"', str(e.exception))
            self.assertIn("fire", hk.settle({**one, "clips": {"fire": "shoot"}}, Path(folder))["rig"].clips)
            with self.assertRaises(hk.Bad): hk.settle({**one, "clips": {"fire": "bang"}}, Path(folder))

    def test_every_setting_changes_the_pack(self):
        """A setting that is taken without a word and does nothing is worse than an error."""
        packed = lambda **more: (lambda p: hk.zipped(p["resources"]) + hk.zipped(p["data"]))(hk.build({"weapons": [{"id": "crossbow", "kind": "bow", **more}]}, ROOT))
        plain = packed()
        for k, v in {"spread": 2, "lore": "From the old pier", "color": "#4FA3E0", "damage": 9, "speed": 2, "kick": 2, "rate": 20, "magazine": 3, "auto": False, "hud": False, "scale": 1.2, "in_hand": 60, "reload_at": 9, "feed": "arrow", "shot": "ray"}.items():
            self.assertNotEqual(plain, packed(**{k: v}), k)

    def test_a_bolt_is_born_with_its_flight(self):
        """Clients hear about a new entity at once; direction and flight that follow later show it lying across the screen."""
        fn = functions(hk.build({"weapons": [{"id": "crossbow", "kind": "bow", "spread": 1.5}]}, ROOT)["data"])
        fly = next(x for x in fn["crossbow/fly"] if x.startswith("$summon"))
        for part in ("Motion:$(motion)", "Rotation:$(turn)", "Owner:$(owner)"): self.assertIn(part, fly)
        self.assertNotIn("summon minecraft:arrow", "\n".join(fn["crossbow/out"]))
        self.assertIn("function hands:crossbow/stray", "\n".join(fn["crossbow/shoot"]))
        self.assertIn("random value -150..150", "\n".join(fn["crossbow/stray"]))

    def test_ammunition_from_the_bag(self):
        s = {"weapons": [{"id": "pistol", "kind": "gun", "feed": "iron_nugget"}]}
        fn = functions(hk.build(s, ROOT)["data"])
        self.assertTrue(any("clear @s iron_nugget 1" in x for x in fn["pistol/feed"]))
        self.assertIn("items entity @s container.* iron_nugget", fn["pistol/reload"][0])

    def test_recolour_keeps_the_brass(self):
        a = hk.settle({"id": "pistol", "kind": "gun"}, ROOT)["rig"].textures[0]["png"]
        b = hk.settle({"id": "pistol", "kind": "gun", "recolour": [["7f2d28", "2c5a8c"]]}, ROOT)["rig"].textures[0]["png"]
        pix = lambda p: {tuple(c) for c in hk.np.array(hk.Image.open(io.BytesIO(p)).convert("RGBA")).reshape(-1, 4)}
        self.assertIn((191, 138, 55, 255), pix(a) & pix(b))
        self.assertNotIn((127, 45, 40, 255), pix(b))

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "w.json"
            f.write_text(json.dumps({"weapons": [{"id": "daggers", "kind": "melee", "damage": 4, "attack_speed": 3.4}]}))
            out = io.StringIO()
            sys.stdout, old = out, sys.stdout
            try: hk.main(["pack", str(f), d])
            finally: sys.stdout = old
            with zipfile.ZipFile(Path(d) / "hands-datapack.zip") as z: self.assertIn("data/hands/function/give/daggers.mcfunction", z.namelist())
            with self.assertRaises(SystemExit): hk.main(["pack", str(Path(d) / "missing.json"), d])


if __name__ == "__main__":
    unittest.main()
