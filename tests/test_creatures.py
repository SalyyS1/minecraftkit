"""The finished creatures: model, boss file, plugin config and web page have to name the same bones and clips."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS, DATA = ROOT / "site/models", ROOT / "showcase/bosses/data"
BOSSES = sorted(p.stem for p in DATA.glob("boss_*.json"))
VILLAGERS = sorted(p.stem for p in MODELS.glob("npc_*.bbmodel"))


def load(name):
    model = json.loads((MODELS / f"{name}.bbmodel").read_text(encoding="utf-8"))
    groups, below = {}, {}

    def walk(nodes, up):
        for node in nodes:
            if isinstance(node, dict):
                groups[node["name"]], below[node["name"]] = node, up
                walk(node["children"], node["name"])
    walk(model["outliner"], None)
    return model, groups, below


class Creatures(unittest.TestCase):
    def test_hitbox_has_the_size_the_server_uses(self):
        for name in BOSSES:
            model, groups, _ = load(name)
            data = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
            box = next(c for c in model["elements"] if c["uuid"] == groups["hitbox"]["children"][0])
            wide, high = box["to"][0] - box["from"][0], box["to"][1] - box["from"][1]
            self.assertAlmostEqual(wide * data["scale"] / 16, data["hitbox"][0], delta=.06, msg=name)
            self.assertAlmostEqual(high * data["scale"] / 16, data["hitbox"][1], delta=.06, msg=name)
            self.assertTrue(0 < groups["hitbox"]["origin"][1] <= high, name)
        for name in VILLAGERS:
            self.assertIn("hitbox", load(name)[1], name)

    def test_boss_files_fit_their_models(self):
        for name in BOSSES:
            model, groups, below = load(name)
            clips = {a["name"]: a for a in model["animations"]}
            data = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
            for skill in data["skills"]:
                self.assertAlmostEqual(clips[skill["clip"]]["length"], skill["length"], msg=f"{name} {skill['id']}")
                self.assertLess(max(h["at"] for h in skill["hits"]), skill["length"], f"{name} {skill['id']}")
                if "charge" in skill:
                    self.assertIn(skill["charge"]["from"], groups, f"{name} {skill['id']}")
            hidden = {b for b, g in groups.items() if not g.get("visibility", True) and (below[b] is None or groups[below[b]].get("visibility", True))}
            self.assertEqual(hidden, set(data.get("phase2_show", ())), name)
            self.assertLessEqual(set(data.get("phase2_hide", ())), set(groups), name)
            if data["phase2_at"]:
                self.assertIn(data["phase2_clip"], clips, name)
                self.assertTrue({f"idle_{data['phase2_clips']}", "idle2"} & set(clips), name)

    def test_one_clip_serves_both_forms(self):
        """A second clip only where the motion differs, and then with a length of its own."""
        for name in BOSSES:
            lengths = {a["name"]: a["length"] for a in load(name)[0]["animations"]}
            twins = [c for c in lengths if any(re.fullmatch(re.escape(c) + r"(2|_[a-z]+)", other) and lengths[other] == lengths[c] for other in lengths if other != c)]
            self.assertEqual(twins, [], name)

    def test_no_empty_frame_around_everything(self):
        for name in (*BOSSES, *VILLAGERS):
            model, groups, _ = load(name)
            moved = {a["animators"][u]["name"] for a in model["animations"] for u in a["animators"]}
            body = [g for g in model["outliner"] if len(json.dumps(g)) > .5 * len(json.dumps(model["outliner"]))]
            self.assertTrue(all(g["name"] in moved for g in body), f"{name}: {[g['name'] for g in body]}")

    def test_plugin_and_pages_name_clips_that_exist(self):
        text = (ROOT / "showcase/bosses/plugin/src/main/resources/config.yml").read_text(encoding="utf-8")
        jobs = dict(re.findall(r"^ +(npc_\w+): \{(.+)\}$", text, re.M))
        self.assertEqual(sorted(jobs), VILLAGERS)
        for name, line in jobs.items():
            clips = {a["name"] for a in load(name)[0]["animations"]}
            self.assertLessEqual(set(re.findall(r": (\w+)", line)), clips, name)
        for page in ("bosses", "cast"):
            for item in json.loads((ROOT / f"showcase/{page}/showcase.json").read_text(encoding="utf-8"))["viewer"]["items"]:
                name = Path(item["file"]).stem
                model, groups, _ = load(name)
                clips = {a["name"] for a in model["animations"]}
                self.assertLessEqual({item["clip"], *item["clips"]}, clips, name)
                if "second" in item:
                    self.assertIn(item["second"]["loop"], clips, name)
                    self.assertEqual(item["second"]["hide"], json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))["phase2_hide"], name)


if __name__ == "__main__":
    unittest.main()
