"""Names a person can work with: scripts/names_kit.py. Every kind is tested with a file that looks generated and with one a person would make."""
from __future__ import annotations

import contextlib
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

import clip_pack  # noqa: E402
import model_craft_check  # noqa: E402
import mythic_kit  # noqa: E402
import names_kit as nk  # noqa: E402
from model_kit import Clip, Kit, flat, item_model, tone  # noqa: E402

RED = tone("b8433a")


def script_figure() -> Kit:
    """A creature with the names a script gives, and two clips."""
    m = Kit("golem", density=1)
    m.bone("root", (0, 0, 0))
    m.bone("mover", (0, 0, 0), "root")
    m.bone("body", (0, 8, 0), "mover")
    m.bevel("body", "belly", (-4, 8, -3), (4, 20, 3), 1, flat(RED))
    m.cone("body", "hat", (0, 0), 26, 22, 1, flat(RED))
    for side, x in (("r", 1), ("l", -1)):
        m.bone(f"arm_{side}", (5 * x, 19, 0), "body")
        m.cube(f"arm_{side}", "upper", (min(4 * x, 6 * x), 13, -1), (max(4 * x, 6 * x), 20, 1), flat(RED))
        m.bone(f"fore_{side}", (5 * x, 13, 0), f"arm_{side}")
        m.cube(f"fore_{side}", "lower", (min(4 * x, 6 * x), 7, -1), (max(4 * x, 6 * x), 14, 1), flat(RED))
    last = "body"
    for n in range(3):
        last = m.bone(f"tail_{n}", (0, 9, 3 + 3 * n), last)
        m.cube(last, f"tail_{n}", (-1, 8, 3 + 3 * n), (1, 10, 7 + 3 * n), flat(RED))
    m.bone("fx_ring_0", (0, 1, 0), "root")
    m.cube("fx_ring_0", "ring", (-8, 1, -8), (8, 1, 8), flat(RED), glow=True)
    m.bone("h_head", (0, 20, 0), "body")
    m.cube("h_head", "eye", (-1, 21, -4), (1, 23, -3), flat(RED))
    for name, loop in (("idle", True), ("skill_reap", False), ("skill_slam", False)):
        c = Clip(m, name, 1, loop=loop)
        c.sway("arm_r", rot=(20, 0, 0))
        c.sway("fore_l", rot=(0, 15, 0), phase=.2)
        c.sway("tail_1", rot=(0, 9, 0))
        c.done()
    return m


def person_model() -> dict:
    """What a modeller leaves behind: default cubes, a few names, plain groups."""
    def group(name, n, *inside):
        return {"name": name, "uuid": f"g-{name}", "origin": [0, 0, 0], "children": [f"{name}-{k}" for k in range(n)] + list(inside)}
    tree = [group("body", 6, group("head", 4, group("left_ear", 1), group("right_ear", 1), group("jaw", 2)), group("left_arm", 3), group("right_arm", 3),
                  group("tail", 1, group("tail2", 1, group("tail3", 1))), group("bone", 2), group("bone2", 2)), group("hitbox", 1)]
    cubes = [{"name": "hitbox" if u.startswith("hitbox") else "nose" if u == "head-3" else "cube", "uuid": u, "type": "cube", "from": [0, 0, 0], "to": [1, 1, 1], "faces": {}} for u in uuids(tree)]
    clips = [{"name": n, "animators": {}} for n in ("idle", "walk", "attack", "attack2", "roar", "death")]
    return {"elements": cubes, "outliner": tree, "animations": clips, "textures": []}


def uuids(nodes):
    for node in nodes:
        if isinstance(node, str):
            yield node
        else:
            yield from uuids(node["children"])


def moves(model: dict) -> dict:
    """{clip: {id of the group: its key frames}}: what really moves, whatever it is called."""
    return {n: {k: a["keyframes"] for k, a in c["animators"].items()} for n, c in enumerate(model["animations"])}


def quiet(call, *args, **more):
    with contextlib.redirect_stdout(io.StringIO()) as said:
        result = call(*args, **more)
    return result, said.getvalue()


class Folder(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name).resolve()

    def put(self, name: str, text) -> Path:
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text if isinstance(text, str) else json.dumps(text), encoding="utf-8")
        return path

    def signs(self, target=None) -> set[str]:
        return {f.sign for f in nk.check(target or self.dir)["findings"]}


class PlainNames(unittest.TestCase):
    def test_signs_of_a_script(self) -> None:
        old = ["body", "arm_r", "arm_l", "fore_l", "leg_fl", "tail_0", "tail_1", "fx_ring", "body_45", "skull_000", "skull_001", "mover", "horn_r1", "horn_r2"]
        new = ["body", "right_arm", "left_arm", "left_forearm", "front_left_leg", "tail", "tail2", "ring", "body2", "skull", "skull2", "root", "right_horn", "right_horn2"]
        self.assertEqual(nk.plain_names(old), new)

    def test_names_of_people_and_of_plugins_stay(self) -> None:
        names = ["body", "head", "left_arm", "arm_left", "tail", "tail2", "bone", "bone2", "hitbox", "h_head", "hi_head", "p_seat", "tag_name", "b_shield", "prize", "other_1", "LeftArm", "Rồng", "l_leash", "seat"]
        self.assertEqual(nk.plain_names(names), names)
        self.assertEqual(nk.plain_names(names, everything=True), names)

    def test_a_beginning_that_a_script_reads_stays(self) -> None:
        self.assertEqual(nk.plain_names(["fp_hand_r", "gui_short", "web_spark_0", "web_spark_1", "tint_ring"]), ["fp_right_hand", "gui_short", "web_spark", "web_spark2", "tint_ring"])
        self.assertIsNone(nk.parse("fp_smoke2", {"fp_smoke", "fp_smoke2"}))                 # already the way people count

    def test_new_names_never_meet_an_old_one(self) -> None:
        names = ["ring", "fx_ring", "tail", "tail_0", "tail_1", "right_arm", "arm_r", "lamp_0", "lamp_0_glass", "lamp_1", "lamp_1_glass"]
        new = nk.plain_names(names)
        self.assertEqual(len(set(new)), len(names))
        self.assertEqual(new[:2], ["ring", "ring_effect"])
        self.assertEqual(new[-4:], ["lamp", "lamp_glass", "lamp2", "lamp2_glass"])          # what belongs together keeps the same number

    def test_one_project_writes_one_way_and_two_may_differ(self) -> None:
        self.assertEqual(nk.pick("frost"), nk.pick("frost"))
        self.assertEqual(nk.pick(), nk.USUAL)
        hands = [nk.pick(f"project {n}") for n in range(300)]
        self.assertGreater(len(set(hands)), 12)
        self.assertGreater(sum(h.side == "front" for h in hands), 150)                       # the common habit stays the common one
        hand = nk.Hand("back", "under", "left_front", "right")
        self.assertEqual([hand.name("arm", ("left",)), hand.name("leg", ("front", "left")), hand.name("tail", (), 2, True)], ["arm_left", "left_front_leg", "tail_2"])

    def test_words(self) -> None:
        self.assertIn("left_wing", nk.words("dragon")["bones"])
        self.assertEqual(nk.words("wyvern"), nk.words("dragon"))
        self.assertEqual(nk.words("xyzzy"), {})


class Models(Folder):
    def test_a_script_model_is_noticed_and_a_model_of_a_person_is_not(self) -> None:
        path = self.dir / "golem.bbmodel"
        quiet(script_figure().save, path, names="keep")
        self.assertLessEqual({"cubes", "side", "row", "word", "skill_"}, self.signs(path))
        self.assertEqual(self.signs(self.put("fox.bbmodel", person_model())), set())

    def test_save_writes_plain_names_and_the_same_movement(self) -> None:
        m, old, new = script_figure(), self.dir / "old.bbmodel", self.dir / "new.bbmodel"
        quiet(m.save, old, names="keep")
        quiet(m.save, new)
        a, b = (json.loads(p.read_text(encoding="utf-8")) for p in (old, new))
        groups = {g["uuid"]: g["name"] for g in nk.groups_of(b)}
        self.assertEqual(sorted(groups.values()), sorted(["root", "main", "body", "right_arm", "right_forearm", "left_arm", "left_forearm", "tail", "tail2", "tail3", "ring", "h_head", "body2"]))
        self.assertEqual({c["name"] for c in b["elements"]}, {"cube", "eye"})
        self.assertEqual(moves(a), moves(b))
        for clip in b["animations"]:
            for key, animator in clip["animators"].items():
                self.assertEqual(animator["name"], groups[key])
        self.assertEqual([c["name"] for c in b["animations"]], ["idle", "skill_reap", "skill_slam"])      # configs call them
        x, y = model_craft_check.measure(a), model_craft_check.measure(b)
        for key in ("cubes", "bones", "height", "clips", "joint_overlap", "rotated_share", "texel_density", "idle_swing"):
            self.assertEqual(x[key], y[key], key)
        self.assertEqual(set(m.bones) & {"arm_r", "mover"}, {"arm_r", "mover"})                       # the script goes on with its own names
        self.assertEqual(m.bones["arm_r"]["name"], "arm_r")

    def test_an_old_file_keeps_its_names_until_somebody_asks(self) -> None:
        m, path = script_figure(), self.dir / "golem.bbmodel"
        quiet(m.save, path, names="keep")
        _, said = quiet(m.save, path)
        self.assertIn("they stay", said)
        self.assertIn("arm_r", {g["name"] for g in nk.groups_of(json.loads(path.read_text()))})
        quiet(m.save, path, names="plain")
        quiet(m.save, path)
        self.assertIn("right_arm", {g["name"] for g in nk.groups_of(json.loads(path.read_text()))})

    def test_a_cube_somebody_has_to_find(self) -> None:
        m, path = script_figure(), self.dir / "golem.bbmodel"
        quiet(m.save, path, named=("lower",))
        self.assertEqual({c["name"] for c in json.loads(path.read_text())["elements"]}, {"cube", "eye", "lower"})
        self.assertNotIn("name", item_model(m)[0]["elements"][0])

    def test_five_figures_with_one_skeleton(self) -> None:
        for n in range(5):
            quiet(script_figure().save, self.dir / f"figure{n}.bbmodel")
        self.assertLessEqual({"same clips", "same skeleton"}, self.signs())


def tree_model(tree: dict, clips: dict) -> dict:
    """tree {name: number of cubes, or a tree}, clips {name: (seconds, [groups that move])}."""
    ids = iter(f"id{n}" for n in range(9999))
    elements, by_name = [], {}

    def cubes(n: int) -> list:
        out = [next(ids) for _ in range(n)]
        elements.extend({"name": "cube", "type": "cube", "uuid": i, "from": [0, 0, 0], "to": [1, 1, 1], "faces": {}} for i in out)
        return out

    def grow(part: dict) -> list:
        out = []
        for name, what in part.items():
            by_name[name] = next(ids)
            out.append({"name": name, "uuid": by_name[name], "children": grow(what) if isinstance(what, dict) else cubes(what)})
        return out
    outliner = grow(tree)
    return {"meta": {"format_version": "4.10"}, "elements": elements, "outliner": outliner, "textures": [],
            "animations": [{"name": n, "length": s, "animators": {by_name[b]: {"name": b, "keyframes": [{"time": 0}]} for b in moved}} for n, (s, moved) in clips.items()]}


class Trees(Folder):
    def of(self, tree: dict, clips: dict) -> set[str]:
        return {f.sign for f in nk.check_tree(tree_model(tree, clips))}

    def test_a_tree_that_only_a_script_builds(self) -> None:
        tree = {"root": {"creature": {"body": {"chest": 3, "h_head": 2}, "ring": 1, "crack": 1, "beam": 1, "flash": 2, **{f"drop{n}": 1 for n in range(1, 10)}}}}
        clips = {"walk": (1.2, ["body"]), **{n: (2.4, ["body"]) for n in ("slam", "slam_burning", "hurl", "hurl_burning", "nova", "nova_burning")}}
        self.assertEqual(self.of(tree, clips), {"no hitbox", "state twins", "effect row", "single cubes", "empty groups"})

    def test_a_tree_that_makes_sense(self) -> None:
        tree = {"hitbox": 1, "body": {"chest": 3, "head": {"jaw": 1, "fire": 2}, "left_arm": 2, "right_arm": 2}, "vfx": {"ring": 1, "crack": 4, "beam": 1, "flash": 2, "sparks": 5}}
        clips = {"idle": (2.4, ["body"]), "walk": (1.15, ["body"]), "walk_angry": (.9, ["body"]), "slam": (2.35, ["body"]), "beam_start": (.6, ["head"]), "beam_loop": (1, ["head"]), "beam_end": (.6, ["head"])}
        self.assertEqual(self.of(tree, clips), set())
        self.assertEqual(self.of({"chair": 9, "cushion": 2}, {"rock": (2.4, ["chair"])}), set())             # furniture needs no box

    def test_one_frame_for_every_creature(self) -> None:
        clips = {"walk": (1.1, ["body"])}
        for n, parts in enumerate(({"tail": 2, "head": 1}, {"left_wing": 2, "beak": 1}, {"shell": 5, "claw": 1})):
            self.put(f"beast{n}.bbmodel", tree_model({"hitbox": 1, "root": {"body": {"a": 1, "b": 1, **parts}}}, clips))
        self.assertIn("same frame", self.signs())


class Rename(Folder):
    def setUp(self) -> None:
        super().setUp()
        self.model = self.dir / "models" / "golem.bbmodel"
        self.model.parent.mkdir()
        quiet(script_figure().save, self.model, names="keep")
        self.put("Skills/golem.yml", "Golem_Reap:\n  Skills:\n  - state{mid=golem;s=skill_reap;li=2} @self   # skill_reap\n  - damage{a=5;s=skill_reap2} @target\n")
        self.put("golem.json", {"id": "golem", "skills": [{"id": "skill_reap", "clip": "skill_reap"}, {"id": "slam", "clip": "skill_slam"}]})
        self.put("src/Golem.java", 'class Golem {\n  void start() { golem.playAnimation("skill_reap"); golem.getBone("arm_r"); }\n  String id = "skill_reap";\n}\n')
        self.put("other.yml", "clip: skill_reap\n")
        self.before = self.state()

    def state(self) -> dict:
        return {f.relative_to(self.dir).as_posix(): f.read_bytes() for f in sorted(self.dir.rglob("*")) if f.is_file()}

    def run_tool(self, *args) -> tuple[int, str]:
        return quiet(nk.main, [str(a) for a in args])

    def test_list_first_then_everywhere_then_back(self) -> None:
        code, said = self.run_tool("rename", self.model, "--auto", "--in", self.dir)
        self.assertEqual(code, 0)
        self.assertIn("arm_r -> right_arm", said)
        self.assertIn("Nothing is written yet", said)
        self.assertEqual(self.state(), self.before)
        self.assertEqual(self.run_tool("rename", self.model, "--auto", "--in", self.dir, "--yes")[0], 0)
        yml, java, data = (self.dir / "Skills/golem.yml").read_text(), (self.dir / "src/Golem.java").read_text(), json.loads((self.dir / "golem.json").read_text())
        self.assertIn("state{mid=golem;s=reap;li=2}", yml)
        self.assertIn("s=skill_reap2", yml)                                                  # another word, not ours
        self.assertIn('playAnimation("reap"); golem.getBone("right_arm")', java)
        self.assertIn('String id = "skill_reap"', java)                                      # nobody says that this is a clip
        self.assertEqual([s["clip"] for s in data["skills"]], ["reap", "slam"])
        self.assertEqual(data["skills"][0]["id"], "skill_reap")
        self.assertEqual((self.dir / "other.yml").read_text(), "clip: skill_reap\n")         # does not name this model
        self.assertEqual(moves(json.loads(self.before["models/golem.bbmodel"])), moves(json.loads(self.model.read_text())))
        self.assertNotIn("cubes", self.signs(self.model))
        self.assertEqual(self.run_tool("undo", self.model)[0], 0)
        self.assertEqual(self.state(), self.before)

    def test_the_list_names_what_it_leaves_alone(self) -> None:
        plan = nk.plan_for(self.model, None, self.dir)
        self.assertTrue(any("other.yml" in u for u in plan.unsure))
        self.assertTrue(any("Golem.java" in u for u in plan.unsure))

    def test_two_models_with_the_same_clip(self) -> None:
        quiet(script_figure().save, self.dir / "models" / "yeti.bbmodel", names="keep")
        self.put("Skills/golem.yml", "# golem and yeti\nBoth:\n  Skills:\n  - state{mid=golem;s=skill_reap} @self\n")
        plan = nk.plan_for(self.model, None, self.dir)
        self.assertNotIn(self.dir / "Skills/golem.yml", plan.texts)
        self.assertTrue(any("yeti" in u for u in plan.unsure))

    def test_own_names(self) -> None:
        names = self.put("names.json", {"bones": {"arm_r": "strong_arm"}, "animations": {"skill_reap": "harvest"}})
        self.assertEqual(self.run_tool("rename", self.model, "--map", names, "--in", self.dir, "--yes")[0], 0)
        self.assertIn("s=harvest;", (self.dir / "Skills/golem.yml").read_text())
        self.assertIn('getBone("strong_arm")', (self.dir / "src/Golem.java").read_text())

    def test_refusals(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()) as said:
            for text in ("h_head=head", "arm_r=arm_l", "nothing=something", "arm_r"):
                self.assertEqual(self.run_tool("rename", self.model, "--map", text, "--yes")[0], 2, text)
        self.assertIn("looks for this name", said.getvalue())
        self.assertEqual(self.state(), self.before)

    def test_undo_does_not_throw_later_work_away(self) -> None:
        self.run_tool("rename", self.model, "--auto", "--in", self.dir, "--yes")
        self.put("golem.json", "{}")
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(self.run_tool("undo", self.dir)[0], 2)
        self.assertIn("golem.json", said.getvalue())
        self.assertEqual((self.dir / "golem.json").read_text(), "{}")

    def test_blockbench_5_keeps_groups_apart(self) -> None:
        model = json.loads(self.model.read_text())
        model["groups"] = []

        def split(nodes):
            for node in nodes:
                if isinstance(node, dict):
                    model["groups"].append({k: v for k, v in node.items() if k != "children"})
                    for key in [k for k in node if k not in ("uuid", "children")]:
                        del node[key]
                    split(node["children"])
        split(model["outliner"])
        self.model.write_text(json.dumps(model), encoding="utf-8")
        self.run_tool("rename", self.model, "--auto", "--yes")
        now = json.loads(self.model.read_text())
        self.assertIn("right_arm", {g["name"] for g in now["groups"]})
        self.assertNotIn("name", now["outliner"][0])
        self.assertIn("right_arm", {a["name"] for a in now["animations"][0]["animators"].values()})


class PackFolders(Folder):
    def pack(self) -> None:
        self.put("pack.mcmeta", {"pack": {"min_format": 75, "max_format": 75, "description": "x"}})
        for name in ("item/0511b6e936", "item/sword", "item/sword_e", "font/a1b2c3d4e5"):
            self.put(f"assets/demo/textures/{name}.png", "png")
        self.put("assets/demo/textures/item/sword.png.mcmeta", {"animation": {}})
        self.put("assets/demo/models/item/sword.json", {"parent": "minecraft:item/handheld", "textures": {"layer0": "demo:item/sword", "layer1": "demo:item/sword_e"}})
        self.put("assets/demo/models/item/shop.json", {"textures": {"0": "demo:item/0511b6e936"}, "elements": []})
        self.put("assets/demo/items/sword.json", {"model": {"type": "minecraft:model", "model": "demo:item/sword"}})
        self.put("assets/demo/font/title.json", {"providers": [{"type": "bitmap", "file": "demo:font/a1b2c3d4e5.png", "ascent": 8, "chars": ["a"]}]})
        self.put("assets/demo/sounds/hit_0.ogg", "ogg")
        self.put("assets/demo/sounds.json", {"boss.hit": {"sounds": ["demo:hit_0", {"name": "demo:hit_0", "volume": 1}]}})
        self.put("data/demo/function/go.mcfunction", "# starts\nfunction demo:gone\nschedule function demo:gone 5t\ngive @s stick[item_model=\"demo:sword\"]\n")
        self.put("data/demo/function/gone.mcfunction", "say hi\n")
        self.put("data/demo/advancement/use.json", {"rewards": {"function": "demo:gone"}})
        self.put("data/minecraft/tags/function/load.json", {"values": ["demo:go"]})

    def test_files_and_everything_that_points_to_them(self) -> None:
        self.pack()
        before = {f: f.read_bytes() for f in self.dir.rglob("*") if f.is_file()}
        names = {"textures": {"item/sword": "item/ice_sword"}, "functions": {"gone": "remove", "go": "start"}, "sounds": {"hit_0": "hit"}, "items": {"sword": "ice_sword"}}
        nk.write(nk.plan_for(self.dir, names))
        read = lambda name: (self.dir / name).read_text()
        self.assertTrue((self.dir / "assets/demo/textures/item/ice_sword.png.mcmeta").is_file())
        self.assertTrue((self.dir / "assets/demo/textures/item/ice_sword_e.png").is_file())
        self.assertEqual(json.loads(read("assets/demo/models/item/sword.json"))["textures"], {"layer0": "demo:item/ice_sword", "layer1": "demo:item/ice_sword_e"})
        self.assertIn('"demo:item/sword"', read("assets/demo/items/ice_sword.json"))          # the model has the same name and keeps it
        self.assertEqual(read("data/demo/function/start.mcfunction"), "# starts\nfunction demo:remove\nschedule function demo:remove 5t\ngive @s stick[item_model=\"demo:ice_sword\"]\n")
        self.assertIn("demo:remove", read("data/demo/advancement/use.json"))
        self.assertIn("demo:start", read("data/minecraft/tags/function/load.json"))
        self.assertNotIn("hit_0", read("assets/demo/sounds.json"))
        nk.undo(self.dir)
        self.assertEqual({f: f.read_bytes() for f in self.dir.rglob("*") if f.is_file()}, before)
        self.assertEqual([f.name for f in self.dir.parent.glob(f"{nk.MARK_FOLDER}-{self.dir.name}")], [])

    def test_two_files_can_swap(self) -> None:
        self.pack()
        nk.write(nk.plan_for(self.dir, {"functions": {"go": "gone", "gone": "go"}}))
        self.assertEqual((self.dir / "data/demo/function/go.mcfunction").read_text(), "say hi\n")
        self.assertIn("function demo:go\n", (self.dir / "data/demo/function/gone.mcfunction").read_text())
        nk.undo(self.dir)
        self.assertEqual((self.dir / "data/demo/function/gone.mcfunction").read_text(), "say hi\n")

    def test_hash_names(self) -> None:
        self.pack()
        self.assertIn("hash", self.signs())
        nk.write(nk.plan_for(self.dir))
        self.assertNotIn("hash", self.signs())
        self.assertIn("demo:item/shop", (self.dir / "assets/demo/models/item/shop.json").read_text())
        self.assertIn("demo:font/title.png", (self.dir / "assets/demo/font/title.json").read_text())

    def test_refusals(self) -> None:
        self.pack()
        for names in ({"textures": {"item/sword_e": "item/light"}}, {"any": {"item/sword": "item/x"}}, {"functions": {"go": "gone"}}, {"functions": {"go": "Big Name"}}, {"functions": {"no": "yes"}}):
            with self.assertRaises(nk.Stop, msg=str(names)):
                nk.write(nk.plan_for(self.dir, names))

    def test_data_packs(self) -> None:
        for n in range(12):
            self.put(f"a/data/b/function/film/p{n}.mcfunction", "# Runs every tick as and at the root of one effect here\nscoreboard players set #n b.t 1\nscoreboard players set #v b.s 1\n")
        self.put("a/data/b/function/load.mcfunction", "scoreboard objectives add b.t dummy\nscoreboard objectives add b.s dummy\n")
        self.assertEqual(self.signs(self.dir / "a"), {"frames", "one letter", "repeated comment"})
        self.put("c/data/shop/function/load.mcfunction", "# Runs on every start\nscoreboard objectives add shop.coins dummy\nscoreboard players set #max shop.coins 64\n")
        for name in ("tick", "init", "open", "buy", "reset", "player/join"):
            self.put(f"c/data/shop/function/{name}.mcfunction", "# Reset\nscoreboard players set #temp shop.coins 0\n")
        self.assertEqual(self.signs(self.dir / "c"), set())


class OtherFiles(Folder):
    def test_mythic_configs(self) -> None:
        body = "\n  Skills:\n  - damage{a=5}\n"
        self.put("a.yml", "".join(f"{k}:{body}" for k in ("Boss_Reap", "Boss_Reap_Hit1", "Boss_Reap_Hit2", "Boss_Zone1", "Mark_cone_6_5_150_30", "Mark_circle_7_20")))
        self.assertEqual(self.signs(), {"numbered helpers", "measures"})
        self.put("a.yml", "# Slam\n" + "".join(f"{k}:{body}" for k in ("Golem_Slam", "Golem_Slam_Damage", "Golem_Slam_Effect", "Golem_Attack2", "Golem_Spawn", "Golem_Death", "Golem_Roar", "Golem_Throw", "Golem_Throw_Hit")))
        self.assertEqual(self.signs(), set())
        self.put("a.yml", "".join(f"{k}:{body}" for k in ("golem_slam", "GolemRoar", "Golem_Throw", "golemJump", "golem_spin", "GolemRun", "Golem_Dash", "golemHit")))
        self.assertEqual(self.signs(), {"mixed"})

    def test_plugins(self) -> None:
        story = "package a;\nclass %s {\n" + "".join(f"  public int {n}() {{ int {v} = 1; return {v}; }}\n" for n, v in zip(("ground", "plain", "answer", "turned", "strip", "facing"), ("at", "near", "here", "ahead", "fresh", "spot"))) + "}\n"
        for name in ("Look", "Walk", "Strips", "Facing", "Blossom", "Fox", "Login", "Petal"):
            self.put(f"a/src/{name}.java", story % name)
        self.assertEqual(self.signs(self.dir / "a"), {"methods", "variables", "classes"})
        usual = "package b;\nclass %s {\n" + "".join(f"  public int {n}() {{ int {v} = 1; return {v}; }}\n" for n, v in zip(("getLevel", "isActive", "loadConfig", "reload", "sendMessage", "run"), ("level", "count", "amount", "index", "total", "slot"))) + "}\n"
        for name in ("QuestManager", "BossListener", "ArenaCommand", "ConfigLoader", "Quest", "PlayerData", "SpawnTask", "ShopMenu"):
            self.put(f"b/src/{name}.java", usual % name)
        self.assertEqual(self.signs(self.dir / "b"), set())

    def test_places(self) -> None:
        self.put("a/spawn.json", {"marks": {"spawn": [0, 0, 0], "Miners' lodge/bunks": [1, 1, 1], "statue at -14 15": [2, 2, 2], "crate/Daily": [3, 3, 3]}})
        (found,) = nk.check(self.dir / "a")["findings"]
        self.assertEqual(found.sign, "places")
        self.assertIn("miners_lodge_bunks", nk.check(self.dir / "a")["findings"][0].better)
        self.put("b/regions.yml", "regions:\n  spawn:\n    type: cuboid\n  castle:\n    type: cuboid\n  house_01:\n    type: cuboid\n")
        self.assertEqual(self.signs(self.dir / "b"), set())

    def test_a_zip_and_the_output(self) -> None:
        path = self.dir / "pack.zip"
        with zipfile.ZipFile(path, "w") as z:
            for name in ("0511b6e936", "a1b2c3d4e5"):
                z.writestr(f"assets/demo/textures/font/{name}.png", b"x")
        code, said = quiet(nk.main, ["check", str(path)])
        self.assertEqual(code, 0)                                                            # a hint is no error
        self.assertIn("1 hint.", said)
        self.assertEqual(json.loads(quiet(nk.main, ["check", str(path), "--json"])[1])["findings"][0]["sign"], "hash")


class OwnPacks(Folder):
    """Packs of this kit: readable inner names, and nothing else is different."""

    def text(self, body) -> str:
        return body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)

    def functions(self, data) -> tuple[set, set]:
        have = {k.split("/function/")[1][:-11] for k in data if "/function/" in k and k.endswith(".mcfunction")}
        called = {m[1] for body in data.values() for m in re.findall(nk.FUNCTION + r"clips:([a-z0-9_/]+)", self.text(body))}
        return have, called

    def test_a_clip_pack_says_the_same_in_other_words(self) -> None:
        path = self.dir / "golem.bbmodel"
        quiet(script_figure().save, path)
        packs = clip_pack.build(clip_pack.clip_films([path]), "clips")
        data, resources = nk.plain_pack("clip", "clips", packs.data, packs.resources)
        have, called = self.functions(data)
        self.assertEqual(called - have, set())
        self.assertEqual({k for k in have if re.search(r"/[a-z]\d+$", k)}, set())
        self.assertLessEqual({"load", "tick", "stop", "stop_all", "play/golem/idle"}, have)
        self.assertEqual(resources.keys(), packs.resources.keys())
        whole = "\n".join(map(self.text, data.values()))
        self.assertNotRegex(whole, r"clips\.t\b")
        self.assertIn("scoreboard objectives add clips.time dummy", whole)
        table = nk.table_for("clip", "clips", [k.split("/function/")[1][:-11] for k in packs.data if "/function/" in k and k.endswith(".mcfunction")])
        back = {kind: {b: a for a, b in pairs.items()} for kind, pairs in table.items()}
        for name, body in packs.data.items():                                                # written back word for word it is the old pack
            inner = name.split("/function/")[1][:-11] if name.endswith(".mcfunction") else None
            new = data[name.replace(f"/{inner}.", f"/{table['functions'].get(inner, inner)}.") if inner else name]
            old = nk._swap(self.text(new), "clips", back, "/tags/function/" in name).replace(nk.NOTE + "\n", "")
            self.assertEqual(old, self.text(body), name)

    def test_the_command_line_keeps_the_names_of_an_old_pack(self) -> None:
        path, out = self.dir / "golem.bbmodel", self.dir / "out"
        quiet(script_figure().save, path)
        run = lambda *more: quiet(clip_pack.main, ["pack", str(out), str(path), "--clips", "idle", *more])[1]
        names = lambda: zipfile.ZipFile(out / "clips-datapack.zip").namelist()
        run("--names", "keep")
        self.assertIn("data/clips/function/adopt.mcfunction", names())
        self.assertIn("old inner names", run())
        self.assertIn("data/clips/function/adopt.mcfunction", names())
        run("--names", "plain")
        self.assertIn("data/clips/function/setup.mcfunction", names())
        self.assertNotIn("old inner names", run())
        self.assertIn("data/clips/function/setup.mcfunction", names())

    def test_a_boss_for_mythicmobs(self) -> None:
        hit = {"shape": "cone", "radius": 6.5, "angle": 150, "damage": 5}
        boss = {"id": "golem", "name": "Stone Golem", "health": 100, "speed": .2, "hitbox": [2, 3], "skills": [
            {"id": "reap", "clip": "reap", "length": 3, "cooldown": 5, "range": [0, 6], "hits": [{**hit, "at": 1.5}, {**hit, "at": 2.8, "damage": 9}]},
            {"id": "charge", "clip": "charge", "length": 3, "cooldown": 5, "range": [0, 6], "hits": [{"shape": "lane", "length": 8, "width": 3, "at": 2, "damage": 7}]}]}
        clips = [{"name": n, "length": 3} for n in ("idle", "walk", "idle_rage", "walk2", "reap", "reap_rage", "charge", "phase2")]
        files = mythic_kit.boss(boss, {"elements": [], "outliner": [], "animations": clips})
        new = nk.plain_mythic(files, "StoneGolem")
        skills = next(v for k, v in new.items() if k.endswith("Skills/golem.yml"))
        marks = next(v for k, v in new.items() if k.endswith("Mobs/warnings.yml"))
        self.assertIn("\nStoneGolem_Reap_Damage:\n", skills)
        self.assertIn("\nStoneGolem_Reap_Damage2:\n", skills)
        self.assertIn("\nStoneGolem_Charge_Area:\n", skills)
        self.assertNotRegex(skills + marks, r"_Hit\d|_Zone\d|MCKitMark|mckit_mark")
        self.assertIn("# 6.5 blocks, 150 degrees", marks)
        self.assertIn("# 8 by 3 blocks", marks)
        called = set(re.findall(r"summon\{type=(\w+)", skills)) | set(re.findall(r"Template: (\w+)", marks))
        self.assertEqual(called - set(re.findall(r"(?m)^(\w+):", marks)), set())
        models = {k.rsplit("/", 1)[1][:-8]: json.loads(v)["name"] for k, v in new.items() if "/warnings/" in k}
        self.assertEqual(set(re.findall(r"model\{mid=(\w+)", marks)), set(models))
        self.assertEqual(list(models), list(models.values()))
        self.assertIn("s=reap_rage;", skills)                                                # the second form may end in _rage
        self.assertIn("t=idle;s=idle_rage;", skills)
        self.assertIn("t=walk;s=walk2;", skills)

    def test_attack2_may_be_an_attack_of_its_own(self) -> None:
        self.assertEqual(mythic_kit.second_clip("attack", {"attack", "attack2"}, {"attack", "attack2"}), None)
        self.assertEqual(mythic_kit.second_clip("attack", {"attack", "attack2"}, {"attack"}), "attack2")

    def test_pictures_of_a_page(self) -> None:
        assets = {"assets/d/textures/font/dialog/0511b6e936.png": b"", "assets/d/textures/font/dialog/a1b2c3d4e5.png": b"", "assets/d/textures/item/dialog/ffee001122.png": b"", "assets/d/models/item/dialog/ffee001122.json": "{}",
                  "assets/d/font/dialog.json": json.dumps({"providers": [{"file": "d:font/dialog/0511b6e936.png", "chars": ["A"]}, {"file": "d:font/dialog/a1b2c3d4e5.png", "chars": ["B"]}]})}
        self.assertEqual(nk.plain_pictures(assets, {"shop": "AAB d:ffee001122", "home": "xB"}), {"0511b6e936": "shop", "ffee001122": "shop_2", "a1b2c3d4e5": "shared"})


if __name__ == "__main__":
    unittest.main()
