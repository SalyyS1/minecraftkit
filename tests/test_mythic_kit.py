"""Offline tests of scripts/mythic_kit.py: bosses, mobs, items, the config reader, the checker, the log reader."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import mythic_kit as kit  # noqa: E402

BOSSES = ("ancient", "beast", "modern", "tempest", "yule")
_cache = {}


def boss_files(name):
    if name not in _cache:
        data = json.loads((ROOT / f"showcase/bosses/data/boss_{name}.json").read_text(encoding="utf-8"))
        model = json.loads((ROOT / f"site/models/boss_{name}.bbmodel").read_text(encoding="utf-8"))
        _cache[name] = (data, model, kit.boss(data, model))
    return _cache[name]


def check_text(name, text):
    """Findings for one file at a path like plugins/MythicMobs/Mobs/x.yml."""
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / name
        file.parent.mkdir(parents=True)
        file.write_text(text, encoding="utf-8")
        return kit.Checker([folder]).found


def texts(found, level=None):
    return " | ".join(f"{f.text} {f.fix}" for f in found if level in (None, f.level))


class ReferenceTable(unittest.TestCase):
    def test_names_aliases_and_inherited_parameters(self):
        self.assertIs(kit.look_up("mechanics", "gcd"), kit.look_up("mechanics", "globalcooldown"))
        self.assertIsNone(kit.look_up("mechanics", "damge"))
        self.assertIn("amount", kit.allowed("mechanics", "particlering"))          # from the particle mechanic
        self.assertIn("cooldown", kit.allowed("mechanics", "damage"))              # every mechanic has it
        self.assertIn("maxrange", kit.allowed("targeters", "PlayersInRing"))
        self.assertIn("attack-damage", kit.reference()["mmoitems"]["stats"])

    def test_table_is_big_enough_and_has_links(self):
        ref = kit.reference()
        for kind, least in (("mechanics", 480), ("conditions", 290), ("targeters", 110), ("triggers", 130), ("goals", 45)):
            self.assertGreater(len(ref[kind]), least, kind)
        linked = sum("u" in e for e in ref["mechanics"].values())
        self.assertGreater(linked / len(ref["mechanics"]), 0.9)

    def test_find(self):
        self.assertIn("radius", "\n".join(kit.find("particlering")))
        self.assertIn("similar", "\n".join(kit.find("partclering")))


class Reader(unittest.TestCase):
    def test_reads_what_servers_use(self):
        tree = kit.read_yaml("# top\nA:\n  Type: ZOMBIE   # why\n  Title: 'it''s <red>on'\n  Skills:\n  - damage{a=5} @target ~onAttack\n  - skill{s=[\n    - delay 5\n    - ignite\n"
                             "    ]} @self\n  List: [a, 'b c']\n  Big: |\n    one\n    two\nB:\n- x: 1\n  y: 2\n- z\n")
        self.assertEqual(tree.value["A"].get("Type").text(), "ZOMBIE")
        self.assertEqual(tree.value["A"].get("title").text(), "it's <red>on")
        self.assertEqual(tree.value["A"].get("Skills").items()[1].text(), "skill{s=[ - delay 5 - ignite ]} @self")
        self.assertEqual(tree.value["A"].get("Skills").items()[0].line, 6)
        self.assertEqual(tree.value["A"].get("List").plain(), ["a", "b c"])
        self.assertEqual(tree.value["A"].get("Big").text(), "one\ntwo")
        self.assertEqual(tree.value["B"].plain(), [{"x": "1", "y": "2"}, "z"])

    def test_names_the_line_of_a_mistake(self):
        for text, line, word in (("A:\n\tType: X\n", 2, "tab"), ("A:\n  Type: X\n   Health: 2\n", 3, "indentation"), ("A:\n  T: 'x\nB: 1\n", 2, "never ends"),
                                 ("A:\n  Skills:\n  - message{m=a: b}\n", 3, "colon"), ("A:\n  Type:X\n", 2, "space after the colon"), ("A:\n  T: 1\n  T: 2\n", 3, "twice"),
                                 ("A:\n  T: @self\n", 2, "cannot start")):
            with self.assertRaises(kit.YamlTrouble) as seen:
                kit.read_yaml(text)
            self.assertEqual(seen.exception.line, line, text)
            self.assertIn(word, f"{seen.exception.text} {seen.exception.hint}")

    def test_what_is_written_can_be_read_back(self):
        tree = {"A": {"Title": "<#FF0000>it's: 50% #1", "Skills": ["damage{a=5;c=[ - x ]} @self ~onTimer:20 <50%", "sound{s=minecraft:a.b}"], "N": 1.5, "On": True, "Empty": [],
                      "Rows": [{"nexo_item": "x", "probability": 1.0}, {"b": "2"}], "Deep": {"2": {"k": "yes"}}}}
        back = kit.read_yaml("\n".join(kit.dump(tree)) + "\n").plain()
        self.assertEqual(back["A"]["Title"], tree["A"]["Title"])
        self.assertEqual(back["A"]["Skills"], tree["A"]["Skills"])
        self.assertEqual(back["A"]["Rows"], [{"nexo_item": "x", "probability": "1"}, {"b": "2"}])
        self.assertEqual(back["A"]["Deep"]["2"]["k"], "yes")

    def test_skill_line_parts(self):
        line = kit.Line('message{m="a;b {x}";cd=2} @PIR{r=5;conditions=[ - isplayer true ]} ~onTimer:20 ?!stance{s=x} <50% 0.5')
        self.assertEqual((line.name, line.args["cd"], line.targeter[0], line.trigger), ("message", "2", "PIR", ("onTimer", "20")))
        self.assertEqual(line.conditions[0][0], "stance")
        self.assertEqual(line.loose, ["<50%", "0.5"])
        self.assertEqual(kit.inline_lines("[ - a{b=[ - c - d ]} - e ]"), ["a{b=[ - c - d ]}", "e"])
        self.assertEqual(kit.Line("skill:Old @self").args, {"": "Old"})


class Bosses(unittest.TestCase):
    def test_all_five_pass_the_checker(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in BOSSES:
                kit.write(boss_files(name)[2], Path(folder) / name)
                found = kit.Checker([Path(folder) / name]).found
                self.assertEqual([str(f) for f in found], [], name)

    def test_every_hit_lands_on_its_tick(self):
        """Adds up the delays of a cast: warning one second before, hit exactly when the clip says so."""
        for name in BOSSES:
            data, _, files = boss_files(name)
            skills = kit.read_yaml(next(t for n, t in files.items() if "/Skills/" in n)).plain()
            prefix = kit.identifier(data["name"]["en"])

            def walk(metaskill, now, hits):
                for line in skills[metaskill]["Skills"]:
                    call = kit.Line(line)
                    if call.name == "delay":
                        now += int(call.loose[0])
                    elif call.name == "skill" and "_Hit" in call.args["s"]:
                        hits.append(now)
                    elif call.name == "skill":
                        walk(call.args["s"], now, hits)
                return hits

            for skill in data["skills"]:
                want = sorted(kit.ticks(h["at"]) for h in skill["hits"] if h["shape"] != "self")
                got = sorted(walk(f"{prefix}_{kit.identifier(skill['id'])}", 0, []))
                self.assertEqual(got, want, f"{name} {skill['id']}")

    def test_every_hit_has_the_damage_and_the_zone_of_the_boss_file(self):
        """Measured on a server: these numbers are what a player loses, and half a body outside the zone still counts."""
        edges = {"circle": lambda h: {"r": h["radius"] + 0.3}, "cone": lambda h: {"a": h["angle"], "r": h["radius"] + 0.3}, "target": lambda h: {"r": h["radius"] + 0.3},
                 "ring": lambda h: {"min": max(0, h["radius"] - h["width"] - 0.3), "max": h["radius"] + 0.3}, "lane": lambda h: {"r": h["width"] / 2 + 0.3}}
        for name in BOSSES:
            data, _, files = boss_files(name)
            skills = kit.read_yaml(next(t for n, t in files.items() if "/Skills/" in n)).plain()
            prefix = kit.identifier(data["name"]["en"])

            def walk(metaskill, now=0):
                for line in skills[metaskill]["Skills"]:
                    call = kit.Line(line)
                    if call.name == "delay":
                        now += int(call.loose[0])
                    elif call.name == "skill" and "_Hit" in call.args["s"]:
                        hurt = [float(c.args["a"]) for c in map(kit.Line, skills[call.args["s"]]["Skills"]) if c.name == "damage"]
                        zone = {k: float(v) for k, v in call.targeter[1].items() if k in ("a", "r", "min", "max")}
                        yield now, sum(hurt), sorted((k, round(v, 2)) for k, v in zone.items())
                    elif call.name == "skill":
                        yield from walk(call.args["s"], now)

            for skill in data["skills"]:
                want = [(kit.ticks(h["at"]), h.get("damage", 0), sorted((k, round(v, 2)) for k, v in edges[h["shape"]](h).items())) for h in skill["hits"] if h["shape"] != "self"]
                self.assertEqual(sorted(walk(f"{prefix}_{kit.identifier(skill['id'])}")), sorted(want), f"{name} {skill['id']}")

    def test_boss_is_turned_to_the_player_before_it_is_locked(self):
        """A walking boss faces its path, not the player. What is left of that when the lock starts turns the mark and the hit for the whole skill."""
        for name in BOSSES:
            data, _, files = boss_files(name)
            skills = kit.read_yaml(next(t for n, t in files.items() if "/Skills/" in n)).plain()
            for skill in data["skills"]:
                calls = [kit.Line(line) for line in skills[f"{kit.identifier(data['name']['en'])}_{kit.identifier(skill['id'])}"]["Skills"]]
                names = [c.name for c in calls]
                self.assertLess(names.index("look"), names.index("aura"), f"{name} {skill['id']}")
                self.assertEqual(calls[names.index("look")].args["force"], "true", f"{name} {skill['id']}")

    def test_blueprint_has_what_modelengine_needs(self):
        data, own, files = boss_files("beast")
        model = json.loads(json.dumps(own).replace('"hi_head"', '"h_head"'))        # as in models of other people
        model["outliner"] = [g for g in model["outliner"] if g["name"] != "hitbox"]
        made = json.loads(kit.boss(data, model)["plugins/MythicMobs/packs/MCKitBosses/models/boss_beast.bbmodel"])
        for one in (made, json.loads(files["plugins/MythicMobs/packs/MCKitBosses/models/boss_beast.bbmodel"])):
            boxes = [g for g in one["outliner"] if g["name"] == "hitbox"]
            self.assertEqual(len(boxes), 1)
            self.assertGreater(boxes[0]["origin"][1], 0)
        text = json.dumps(made)
        self.assertIn('"hi_head"', text)
        self.assertNotIn('"h_head"', text)
        self.assertEqual(next(a for a in made["animations"] if a["name"] == "death")["loop"], "hold")
        self.assertIn('"h_head"', json.dumps(model))                               # the source stays as it was

    def test_marks_clean_up_themselves(self):
        files = boss_files("modern")[2]
        marks = kit.read_yaml(files["plugins/MythicMobs/packs/MCKitBosses/Mobs/marks.yml"]).plain()
        for name, mob in marks.items():
            if name != "MCKitMark":
                self.assertTrue(any(line.startswith("remove{delay=") for line in mob["Skills"]), name)
        self.assertTrue(any("mckit_mark_cone_96" in n for n in files))

    def test_second_form_shows_and_hides_parts(self):
        for name in ("tempest", "ancient", "modern", "beast", "yule"):
            data, model, files = boss_files(name)
            base, prefix = "plugins/MythicMobs/packs/MCKitBosses", kit.identifier(data["name"]["en"])
            change = kit.read_yaml(files[f"{base}/Skills/boss_{name}.yml"]).plain()[f"{prefix}_SecondForm"]["Skills"]
            spawn = kit.read_yaml(files[f"{base}/Mobs/boss_{name}.yml"]).plain()[prefix]["Skills"]
            parts = lambda lines, visible: [kit.Line(l).args["pid"] for l in lines if l.startswith("partvisibility") and kit.Line(l).args["v"] == visible]
            self.assertEqual(parts(spawn, "false"), data["phase2_show"], name)
            self.assertEqual(parts(change, "true"), data["phase2_show"], name)
            self.assertEqual(parts(change, "false"), data["phase2_hide"], name)
            wait = next(i for i, l in enumerate(change) if l.startswith("delay"))    # what falls off is seen until the clip is over
            self.assertTrue(all(i > wait for i, l in enumerate(change) if "v=false" in l), name)
        broken = {**data, "phase2_show": ["no_such_bone"]}
        with self.assertRaisesRegex(kit.KitError, "no_such_bone"):
            kit.boss(broken, model)

    def test_light_gathers_on_the_body_before_the_blow(self):
        data, _, files = boss_files("tempest")
        lines = kit.read_yaml(files["plugins/MythicMobs/packs/MCKitBosses/Skills/boss_tempest.yml"]).plain()["Orzhakar_LightningBreath"]["Skills"]
        light = [i for i, l in enumerate(lines) if "@modelpart{mid=boss_tempest;pid=lightning_ball}" in l]
        self.assertGreater(len(light), 3)
        self.assertLess(light[-1], next(i for i, l in enumerate(lines) if "Hit" in l or "Zone" in l) + 20)

    def test_health_cap_and_messages(self):
        data, model, files = boss_files("ancient")
        text = files["plugins/MythicMobs/packs/MCKitBosses/Mobs/boss_ancient.yml"]
        self.assertIn("Health: 1024", text)
        self.assertIn("1200", text)
        broken = json.loads(json.dumps(data))
        broken["skills"][0]["clip"] = "slma"
        broken["skills"][1]["hits"][0] = {"at": 1, "shape": "cone", "damage": 1}
        with self.assertRaises(kit.KitError) as seen:
            kit.boss(broken, model)
        self.assertIn("did you mean 'slam", str(seen.exception))
        self.assertIn("a cone needs 'radius'", str(seen.exception))

    def test_second_form_has_its_own_word(self):
        """The boss file says "burning": walk_burning. Without the word walk_rage counts, then walk2. Skills serve both forms with one clip."""
        skills = boss_files("ancient")[2]["plugins/MythicMobs/packs/MCKitBosses/Skills/boss_ancient.yml"]
        for part in ("s=slam;", "t=idle;s=idle_burning;", "t=walk;s=walk_burning;", "s=shell_break;"):
            self.assertIn(part, skills)
        self.assertNotIn("stance{s=second} true\n    - state", skills)
        self.assertEqual([kit.second_clip("walk", clips) for clips in (["walk2", "walk_rage"], ["walk2"], ["walk"])], ["walk_rage", "walk2", None])

    def test_vietnamese_names(self):
        data, model, _ = boss_files("yule")
        files = kit.boss(data, model, lang="vi")
        self.assertIn("Vua Kẹp Hạt Dẻ", files["plugins/MythicMobs/packs/MCKitBosses/Mobs/boss_yule.yml"])


class Mobs(unittest.TestCase):
    def test_example(self):
        files = kit.mobs(kit.EXAMPLES["mobs"])
        with tempfile.TemporaryDirectory() as folder:
            kit.write(files, Path(folder))
            self.assertEqual([str(f) for f in kit.Checker([folder]).found], [])
        base = "plugins/MythicMobs/packs/Marsh"
        self.assertIn(f"{base}/Spawners/Marsh_BogBrute.yml", files)
        self.assertIn("MarshPearl 1 0.1", files[f"{base}/DropTables/marsh.yml"])

    def test_every_kind_of_skill(self):
        skills = [{"kind": k, **({"mob": "ZOMBIE"} if k == "call" else {})} for k in kit.SKILL_KINDS]
        files = kit.mobs({"mobs": [{"id": "all of it", "skills": [*skills, {"kind": "slam"}]}]})
        with tempfile.TemporaryDirectory() as folder:
            kit.write(files, Path(folder))
            self.assertEqual([str(f) for f in kit.Checker([folder]).found], [])
        self.assertIn("AllOfIt_Slam2", files["plugins/MythicMobs/packs/MCKitMobs/Skills/mckitmobs.yml"])

    def test_marks_without_modelengine(self):
        spec = {"mobs": [{"id": "a", "skills": [{"kind": "slam"}, {"kind": "breath"}, {"kind": "charge"}]}]}
        self.assertFalse(any("bbmodel" in name or "summon" in text for name, text in kit.mobs(spec).items()))
        self.assertTrue(any("mckit_mark_circle" in name for name in kit.mobs({**spec, "marks": "models"})))

    def test_typos_get_an_answer(self):
        for entry, word in (({"id": "a", "helth": 3}, "health"), ({"id": "a", "skills": [{"kind": "slma"}]}, "slam"), ({"id": "a", "skills": [{"kind": "slam", "damge": 3}]}, "damage")):
            with self.assertRaises(kit.KitError) as seen:
                kit.mobs({"mobs": [entry]})
            self.assertIn(f"did you mean '{word}'", str(seen.exception))


class Items(unittest.TestCase):
    spec = kit.EXAMPLES["items"]

    def pack(self, folder):
        for name in ("items/frostfang", "items/stool"):
            file = Path(folder) / f"assets/demo/{name}.json"
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("{}")
        file = Path(folder) / "assets/demo/textures/block/ice.png"
        file.parent.mkdir(parents=True)
        file.write_bytes(b"")
        return kit.Pack(folder)

    def test_three_plugins_from_one_description(self):
        with tempfile.TemporaryDirectory() as folder:
            pack = self.pack(folder)
            more = {**self.spec, "furniture": [{"id": "stool", "model": "stool", "seat": 0.5, "solid": True, "light": 9}], "blocks": [{"id": "ice_brick", "texture": "demo:block/ice"}]}
            for target, maker in kit.MAKERS.items():
                out = Path(folder) / target
                kit.write(maker(more, pack), out)
                self.assertEqual([str(f) for f in kit.Checker([out]).found], [], target)
            sword = kit.read_yaml((Path(folder) / "mmoitems/plugins/MMOItems/item/sword.yml").read_text()).plain()["FROSTFANG"]["base"]
            self.assertEqual(sword["model"], "demo:frostfang")
            self.assertEqual(sword["ability"]["ability-1"]["type"], "FROST_WAVE")
            self.assertEqual(len(sword["crafting"]["shaped"]["1"]["input"]), 3)
            stool = kit.read_yaml((Path(folder) / "nexo/plugins/Nexo/items/frost.yml").read_text()).plain()["stool"]
            self.assertEqual(stool["Components"]["item_model"], "demo:stool")      # the namespace was found in the pack
            chair = kit.read_yaml((Path(folder) / "crucible/plugins/MythicMobs/packs/Frost/Items/frost.yml").read_text()).plain()["stool"]
            self.assertNotEqual(chair["Furniture"]["Lights"][0].split()[0], chair["Furniture"]["Barriers"][0])

    def test_wrong_names(self):
        with tempfile.TemporaryDirectory() as folder:
            pack = self.pack(folder)
            for change, word in (({"model": "demo:frostfan"}, "demo:frostfang"), ({"stats": {"atack-damage": 1}}, "attack-damage"), ({"abilities": [{"use": "RIGHT_CLIK", "skill": "HEAL"}]}, "RIGHT_CLICK")):
                item = {"id": "X", "type": "SWORD", **change}
                with self.assertRaises(kit.KitError) as seen:
                    kit.mmoitems({"items": [item]}, pack)
                self.assertIn(f"did you mean '{word}'", str(seen.exception))

    def test_install_keeps_what_exists(self):
        with tempfile.TemporaryDirectory() as folder:
            out, plugins = Path(folder) / "out", Path(folder) / "plugins"
            (plugins / "MMOItems/item").mkdir(parents=True)
            old = "# mine\nCUTLASS:\n  base:\n    material: IRON_SWORD\nFROSTFANG:\n  base:\n    material: STICK\n"
            (plugins / "MMOItems/item/sword.yml").write_text(old)
            kit.write(kit.mmoitems({"items": [{"id": "FROSTFANG", "type": "SWORD"}, {"id": "NEW_ONE", "type": "SWORD", "material": "STICK"}]}, kit.Pack()), out)
            said = " ".join(kit.install(out, plugins))
            now = (plugins / "MMOItems/item/sword.yml").read_text()
            self.assertTrue(now.startswith(old))
            self.assertIn("NEW_ONE", now)
            self.assertEqual(now.count("FROSTFANG:"), 1)
            self.assertIn("left alone because they exist: FROSTFANG", said)
            self.assertEqual((plugins / "MMOItems/item/sword.yml.bak").read_text(), old)


class Check(unittest.TestCase):
    def mob(self, *lines, extra=""):
        return check_text("plugins/MythicMobs/Mobs/x.yml", "M:\n  Type: ZOMBIE\n" + extra + "  Skills:\n" + "".join(f"  - {line}\n" for line in lines))

    def test_typos(self):
        for line, word in (("damge{a=5} @target ~onAttack", "damage"), ("damage{a=5} @targett ~onAttack", "target"), ("damage{a=5} @target ~onAtack", "~onAttack"),
                           ("damage{a=5} @target ~onAttack ?stanse{s=x}", "stance"), ("damage{amuont=5} @target ~onAttack", "amount"),
                           ("potion{type=SLOWNES} @target ~onAttack", "SLOWNESS"), ("particles{p=snowflke} @self ~onSpawn", "snowflake"), ("summon{type=ZOMBI} @self ~onSpawn", "ZOMBIE"),
                           ("aura{components=[ - stunn{f=true} ]} @self ~onSpawn", "stun")):
            self.assertIn(f"did you mean {word}?", texts(self.mob(line)), line)

    def test_good_lines_are_silent(self):
        good = ("message{m=\"<caster.name>; hi\"} @PIR{r=10;limit=1;sort=NEAREST} ~onTimer:100 0.5", "effect:particles{p=flame;a=5} @self ~onSpawn", "skill{s=[ - delay 5 - ignite{ticks=20} @target ]} ~onAttack",
                "damage{a=<caster.level>} @LivingInCone{a=90;r=5} ~onAttack <50%", "randomskill{skills=[ - ignite @target ],[ - heal{a=1} @self ]} @target ~onTimer:40",
                "damage{a=1} @PIR{r=10;conditions=[  - hasaura{aura=Plagued} true ]} ~onTimer:20")
        self.assertEqual([str(f) for f in self.mob(*good)], [])

    def test_brackets_loads_and_missing_names(self):
        found = texts(self.mob("damage{a=5 @target ~onAttack", "skill{s=Nope} ~onAttack", "damage{a=1} @EIR{r=90} ~onTimer:2", "particles{p=flame;a=900} @self ~onSpawn"))
        for part in ("never closed", "no skill 'Nope'", "90 blocks far", "~onTimer:2 runs 10 times", "900 particles"):
            self.assertIn(part, found)

    def test_mob_keys(self):
        found = texts(self.mob("ignite @target ~onAttack", extra="  Health: 5000\n  Optoins:\n    x: 1\n  Options:\n    MovementSpeeed: 1\n  BossBar:\n    Color: ORANGE\n  AIGoalSelectors:\n  - clear\n  - meleatack\n"))
        for part in ("5000 health", "did you mean Options?", "did you mean MovementSpeed?", "BossBar Color 'ORANGE'", "did you mean meleeattack?"):
            self.assertIn(part, found)

    def test_loops(self):
        path = "plugins/MythicMobs/Skills/x.yml"
        loop = "A:\n  Skills:\n  - skill{s=B}\nB:\n  Skills:\n%s  - skill{s=A}\n%s"
        self.assertIn("endless loop", texts(check_text(path, loop % ("", "")), "error"))
        self.assertIn("for ever", texts(check_text(path, loop % ("  - delay 20\n", "")), "warning"))
        self.assertEqual(check_text(path, loop % ("", "  Cooldown: 3\n")), [])

    def test_models_and_clips(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / "MythicMobs/packs/P"
            (base / "Mobs").mkdir(parents=True)
            (base / "models").mkdir()
            (base / "models/rat.bbmodel").write_text(json.dumps({"animations": [{"name": "bite"}], "elements": [], "outliner": [{"name": "hitbox", "origin": [0, 0, 0], "children": []}]}))
            (base / "Mobs/m.yml").write_text("M:\n  Type: PIG\n  Skills:\n  - model{mid=ratt} @self ~onSpawn\n  - state{mid=rat;s=bitte} @self ~onAttack\n")
            found = texts(kit.Checker([folder]).found)
        for part in ("did you mean rat?", "did you mean bite?", "suffocates"):
            self.assertIn(part, found)

    def test_mmoitems(self):
        found = texts(check_text("plugins/MMOItems/item/sword.yml", "A:\n  material: STICK\nB:\n  base:\n    material: STICK\n    atack-damage: 3\n    ability:\n      a:\n        type: FIREBLT\n        mode: RIGHT_CLIK\n"))
        for part in ("no 'base:' section", "did you mean attack-damage?", "did you mean FIREBOLT?", "did you mean RIGHT_CLICK?"):
            self.assertIn(part, found)

    def test_what_mmoitems_refuses(self):
        self.assertIn("unident-item", texts(check_text("plugins/MMOItems/item-types.yml", "GLAIVE:\n  name: Glaive\n  parent: SPEAR\n")))
        self.assertIn("gui-layout", texts(check_text("plugins/MMOItems/crafting-stations/x.yml", "name: X\nrecipes: {}\n")))
        self.assertIn("unknown stat 'item-model'", texts(check_text("plugins/MMOItems/item/sword.yml", "A:\n  base:\n    material: STICK\n    item-model: a:b\n")))

    def test_own_configs_of_the_plugin_are_left_alone(self):
        self.assertEqual(check_text("plugins/MythicMobs/config/config-mobs.yml", "Mobs:\n  Type: nonsense\n"), [])


class Log(unittest.TestCase):
    log = """[20:19:26 INFO]: [MythicMobs] Loaded 3 skills.
[20:19:26 WARN]: [MythicMobs] \u2717 Configuration Error in Mechanic CustomMechanic:NULL
[20:19:26 WARN]: [MythicMobs] --| Mob: M | File: /srv/plugins/MythicMobs/Mobs/bad.yml
[20:19:26 WARN]: [MythicMobs] --| Error Message: Failed to load custom mechanic DAMGE
[20:19:26 WARN]: [MythicMobs] --| Mechanic Line: damge{a=5}
[20:17:21 ERROR]: [MythicMobs] An error occurred while loading MythicConfig file /srv/plugins/MythicMobs/Mobs/tab.yml:
[20:17:21 WARN]: org.bukkit.configuration.InvalidConfigurationException: while scanning for the next token
[20:17:21 WARN]: found character '\\t(TAB)' that cannot start any token. (Do not use \\t(TAB) for indentation)
[20:17:21 WARN]:  in 'reader', line 2, column 1:
[20:17:21 WARN]: [MythicMobs] Could not load MythicMob BadType! Invalid type specified.
[20:17:21 WARN]: [SomeOther] nothing to do with us
"""

    def test_a_plugin_that_does_not_start(self):
        text = ("[22:14:13 ERROR]: [ModernPluginLoadingStrategy] Could not load plugin 'MythicEnchants-5.14.2.9.jar' in folder 'plugins/.paper-remapped'\n"
                "org.bukkit.plugin.InvalidPluginException: java.lang.UnsupportedClassVersionError: x has been compiled by a more recent version of the Java Runtime (class file version 69.0)\n")
        self.assertIn("needs Java 25", kit.read_log(text)[0]["problem"])

    def test_plain_words(self):
        out = kit.read_log(self.log)
        self.assertEqual(len(out), 3)
        self.assertIn("did you mean damage?", out[0]["problem"])
        self.assertEqual(out[0]["file"], "plugins/MythicMobs/Mobs/bad.yml")
        self.assertIn("tab", out[1]["problem"])
        self.assertEqual(out[1]["place"], "line 2")
        self.assertIn("BadType", out[2]["problem"])


class CommandLine(unittest.TestCase):
    def run_kit(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = kit.main([str(a) for a in args])
        return code, out.getvalue() + err.getvalue()

    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            spec = Path(folder) / "mobs.json"
            code, text = self.run_kit("example", "mobs")
            spec.write_text(text, encoding="utf-8")
            code, text = self.run_kit("mobs", spec, "--out", Path(folder) / "out", "--lang", "vi")
            self.assertEqual(code, 0, text)
            self.assertIn("Gã Đầm Lầy", (Path(folder) / "out/plugins/MythicMobs/packs/Marsh/Mobs/marsh.yml").read_text(encoding="utf-8"))
            self.assertEqual(self.run_kit("check", Path(folder) / "out")[0], 0)
            self.assertEqual(self.run_kit("check", Path(folder) / "nothing")[0], 2)


if __name__ == "__main__":
    unittest.main()
