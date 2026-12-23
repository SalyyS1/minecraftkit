"""Finished packs of 1.21.11 in the form of newer versions, and one zip for all of them."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mc_versions as mv  # noqa: E402
import pack_port as pp  # noqa: E402

PLAYER = {"condition": "minecraft:entity_properties", "entity": "this", "predicate": {"type": "minecraft:player"}}
SNEAK = {"condition": "minecraft:entity_properties", "entity": "this", "predicate": {"type_specific": {"type": "minecraft:player", "input": {"sneak": True}}}}


def line(text, target="26.4", say=None):
    """One line of a function for another version."""
    rules = pp.Port("1.21.11", target)
    out = rules.function(text)
    if say is not None:
        say += [o["code"] for o in rules.open]
    return out


def file(path, value, target="26.3"):
    """One JSON file for another version."""
    return pp.Port("1.21.11", target).json_file(path, value)


def pack(files, low=(94, 1), high=94):
    head = {"pack": {"description": "x", "min_format": list(low), "max_format": high}}
    return {"pack.mcmeta": json.dumps(head).encode(), **{k: v if isinstance(v, bytes) else (v if isinstance(v, str) else json.dumps(v)).encode() for k, v in files.items()}}


def look(files):
    return pack(files, (75, 0), 75)


class Commands(unittest.TestCase):
    def test_lines_and_the_version_that_changed_them(self):
        for since, old, new in (
            ("26.1", "execute store result score #d x run time query day", "execute store result score #d x run time of minecraft:overworld query minecraft:day repetition"),
            ("26.1", "time query daytime", "time of minecraft:overworld query minecraft:day"),
            ("26.1", "execute as @a run time set 6000", "execute as @a run time of minecraft:overworld set 6000"),
            ("26.1", "setblock ~ ~ ~ white_banner", "setblock ~ ~ ~ white_banner[rotation=0]"),
            ("26.1", "fill 0 0 0 1 1 1 minecraft:oak_sign replace air", "fill 0 0 0 1 1 1 minecraft:oak_sign[rotation=0] replace air"),
            ("26.1", "execute if block ~ ~-1 ~ #minecraft:dirt run say a", "execute if block ~ ~-1 ~ #minecraft:substrate_overworld run say a"),
            ("26.1", "item replace entity @s villager.3 with stone", "item replace entity @s mob.inventory.3 with stone"),
            ("26.2", 'execute if predicate {condition:"entity_properties",entity:"this",predicate:{type:"minecraft:pig"}} run say a', None),
            ("26.3", 'summon falling_block ~ ~ ~ {BlockState:{Name:"minecraft:sand",Properties:{a:"b"}},Time:1}', 'summon falling_block ~ ~ ~ {BlockState:{id:"minecraft:sand",properties:{a:"b"}},Time:1}'),
            ("26.3", 'summon block_display ~ ~ ~ {Passengers:[{id:"block_display",block_state:{Name:"stone"}}]}', 'summon block_display ~ ~ ~ {Passengers:[{id:"block_display",block_state:{id:"stone"}}]}'),
            ("26.3", 'data modify entity @s block_state.Name set value "minecraft:stone"', 'data modify entity @s block_state.id set value "minecraft:stone"'),
            ("26.3", 'data modify entity @s block_state set value {Name:"minecraft:stone"}', 'data modify entity @s block_state set value {id:"minecraft:stone"}'),
            ("26.3", 'give @s stick[swing_animation={type:"none",duration:1}] 1', 'give @s stick[attack_animation={type:"none",duration:1},interact_animation={type:"none",duration:1}] 1'),
            ("26.3", "give @s stick[!swing_animation]", "give @s stick[!attack_animation,!interact_animation]"),
            ("26.3", 'item modify entity @s weapon.mainhand {function:"minecraft:set_count",count:1,add:1b}', 'item modify entity @s weapon.mainhand {type:"minecraft:set_count",count:1,add:1b}'),
            ("26.4", 'give @s stick[consumable={sound:"minecraft:intentionally_empty",consume_seconds:5f}]', "give @s stick[consumable={consume_seconds:5f}]"),
            ("26.4", "particle item_snowball ~ ~ ~", 'particle minecraft:item{item:"minecraft:snowball"} ~ ~ ~'),
            ("26.4", "execute unless entity @e[type=#minecraft:freeze_immune_entity_types] run say a", "execute unless entity @e[type=#minecraft:immune_to_freezing] run say a"),
        ):
            forms = mv.forms()
            before = forms[forms.index(since) - 1]
            self.assertEqual(line(old, before), old, before)
            made = line(old, since)
            self.assertNotEqual(made, old)
            if new:
                self.assertEqual(made, new)
            if "consumable" not in old:                                 # there a sound that is left out means two things: the usual one before 26.4, silence since
                self.assertEqual(line(made, since), made, "a translated line stays as it is")

    def test_what_nobody_asked_for_stays_letter_by_letter(self):
        for text in ('  execute as @a[tag=x,nbt={Health:0.0f}] run say "a  b"', "say time query day", 'tellraw @a {"text":"time query day"}', "execute store result score @s a run time query gametime", "# time query day",
                     "scoreboard players set #x a.b 1", "schedule function x:y 5t", 'title @a actionbar {"text":"x"} ', "setblock ~ ~ ~ oak_wall_sign[facing=north]", "function x:y {a:1,b:'c'}", "",
                     'give @s stick[custom_data={"a":{"key":"pier"}},lore=[{"text":"Name:"}]]'):
            self.assertEqual(line(text), text)

    def test_a_sign_with_a_command_keeps_it(self):
        made = line('setblock 1 2 3 oak_wall_sign[facing=north]{front_text:{messages:[{text:"a",click_event:{action:"run_command",command:"say hi"}},"","",""]}}', "26.3")
        self.assertIn("allow_op_features:1b", made)

    def test_values_shown_in_a_text(self):
        # Since 26.1 the game writes "Ruby" with the quotation marks. Seen as eight stray dots above the minimap and a label pushed to the side.
        files = {"pack.mcmeta": b'{"pack":{"description":"x","min_format":[94,1],"max_format":[94,1]}}', "data/a/function/set.mcfunction": b'data modify storage a:v name set value "Ruby"\nexecute store result storage a:v gold int 1 run time query gametime\n',
                 "data/a/function/show.mcfunction": b'$title $(who) actionbar {"text":"","extra":[{"nbt":"name","storage":"a:v"},{nbt:"gold",storage:"a:v"},{"nbt":"way[]","storage":"a:v","interpret":true}]}\n'
                                                    b'tellraw @a {"nbt":"Health","entity":"@s"}\nexecute if entity @e[nbt={Tags:["x"]}] run say nbt:"name"\n',
                 "data/a/dialog/x.json": b'{"title": {"nbt": "name", "storage": "a:v"}}'}
        out, rules = pp.port(files, "data", "26.3")
        shown = out["data/a/function/show.mcfunction"].decode()
        self.assertIn('{"nbt":"name","interpret":true,"storage":"a:v"},{nbt:"gold",plain:true,storage:"a:v"},{"nbt":"way[]","storage":"a:v","interpret":true}', shown)
        self.assertIn('{"nbt":"Health","plain":true,"entity":"@s"}\nexecute if entity @e[nbt={Tags:["x"]}] run say nbt:"name"\n', shown)
        self.assertEqual(json.loads(out["data/a/dialog/x.json"])["title"]["interpret"], True)
        self.assertEqual([o["code"] for o in rules.open], ["nbt_text"])                # only the health is unknown to the pack
        self.assertEqual(pp.port(out, "data", "26.4", "26.3")[0]["data/a/function/show.mcfunction"], out["data/a/function/show.mcfunction"])

    def test_macros(self):
        self.assertEqual(line('$summon item_display ~ ~ ~ {Tags:["$(a)"],item:{id:"stick",components:{"minecraft:swing_animation":{type:"none"}}}}'),
                         '$summon item_display ~ ~ ~ {Tags:["$(a)"],item:{id:"stick",components:{"minecraft:attack_animation":{type:"none"},"minecraft:interact_animation":{type:"none"}}}}')
        said = []
        text = "$summon block_display ~ ~ ~ {block_state:{Name:$(a) $(b)}}"
        self.assertEqual(line(text, say=said), text)
        self.assertEqual(said, ["macro"])

    def test_what_a_rule_cannot_know_is_said(self):
        said = []
        self.assertEqual(line("clear @s #minecraft:dirt", say=said), "clear @s #minecraft:dirt")
        line('data get entity @s SelectedItem.components."minecraft:swing_animation"', say=said)
        self.assertEqual(said, ["dirt", "animation"])

    def test_lines_that_go_on(self):
        text = "execute as @a \\\n    run time query daytime\nsay b\r\n"
        self.assertEqual(line(text), "execute as @a run time of minecraft:overworld query minecraft:day\nsay b\r\n")

    def test_the_notation_reads_what_it_writes(self):
        for text in ('{a:1b,"b c":[1,2.5f,"x"],c:[I;1,2],d:{},e:\'it"s\',f:$(m)}', '["a\\"b",{x:"\\u00e1"}]'):
            value, end = pp.read_snbt(text)
            self.assertEqual((pp.write_snbt(value), end), (text, len(text)))
        with self.assertRaises(pp.SnbtError):
            pp.read_snbt("{a:")


class Files(unittest.TestCase):
    def test_conditions(self):
        path = "data/x/predicate/a.json"
        self.assertEqual(file(path, SNEAK, "26.1"), SNEAK)
        self.assertEqual(file(path, SNEAK, "26.2")["predicate"], {"minecraft:type_specific/player": {"input": {"sneak": True}}})
        self.assertEqual(file(path, PLAYER), {"type": "minecraft:entity_properties", "entity": "this", "predicate": {"minecraft:entity_type": "minecraft:player"}})
        both = file(path, [PLAYER, {"condition": "minecraft:inverted", "term": {"condition": "random_chance", "chance": .5}}])
        self.assertEqual((both["type"], [t["type"] for t in both["terms"]], both["terms"][1]["term"]["type"]), ("minecraft:all_of", ["minecraft:entity_properties", "minecraft:inverted"], "minecraft:random_chance"))
        time = file(path, {"condition": "minecraft:time_check", "value": {"min": 0, "max": 10}, "period": 24000}, "26.1")
        self.assertEqual(time["clock"], "minecraft:overworld")

    def test_advancements(self):
        hook = {"criteria": {"a": {"trigger": "minecraft:player_killed_entity", "conditions": {"entity": [PLAYER]}}}, "rewards": {"function": "x:y"}}
        made = file("data/x/advancement/a.json", hook)
        self.assertEqual(made["criteria"]["a"]["conditions"]["entity"], {"type": "minecraft:entity_properties", "entity": "this", "predicate": {"minecraft:entity_type": "minecraft:player"}})
        self.assertEqual(made["rewards"], hook["rewards"])
        click = {"criteria": {"a": {"trigger": "minecraft:player_interacted_with_entity", "conditions": {"entity": {"type": "minecraft:interaction", "nbt": '{Tags:["t"]}'}}}}}
        self.assertEqual(file("data/x/advancement/a.json", click, "26.2")["criteria"]["a"]["conditions"]["entity"], {"minecraft:entity_type": "minecraft:interaction", "minecraft:nbt": '{Tags:["t"]}'})
        self.assertEqual(file("data/x/advancement/a.json", click)["criteria"]["a"]["conditions"]["entity"]["type"], "minecraft:entity_properties")
        recipe = {"criteria": {"a": {"trigger": "recipe_unlocked", "conditions": {"recipe": "x:y"}}}}
        self.assertEqual(file("data/x/advancement/a.json", recipe)["criteria"]["a"]["conditions"], {"recipes": "x:y"})
        first = file("data/x/advancement/a.json", {"display": {"icon": {"id": "stick"}, "title": "a", "description": "b"}, "criteria": {}})
        self.assertIn("background", first["display"])

    def test_loot(self):
        table = {"type": "minecraft:chest", "pools": [{"rolls": {"min": 2, "max": 4}, "entries": [{"type": "minecraft:item", "name": "minecraft:stick", "weight": 2, "functions": [
            {"function": "minecraft:set_count", "count": {"min": 1, "max": 3}, "conditions": [{"condition": "minecraft:random_chance", "chance": .5}]}]}, {"type": "minecraft:tag", "name": "minecraft:planks", "expand": True}], "conditions": []}]}
        self.assertEqual(file("data/x/loot_table/a.json", table, "26.2"), {**table, "pools": [{k: v for k, v in table["pools"][0].items() if k != "conditions"}]})
        pool = file("data/x/loot_table/a.json", table)["pools"][0]
        self.assertEqual(pool["rolls"], {"type": "minecraft:uniform", "min": 2, "max": 4})
        self.assertEqual(pool["entries"][0]["modifier"], [{"type": "minecraft:set_count", "count": {"type": "minecraft:uniform", "min": 1, "max": 3}, "condition": {"type": "minecraft:random_chance", "chance": .5}}])
        self.assertEqual(pool["entries"][1]["items"], "#minecraft:planks")

    def test_item_changes_and_a_score_with_a_factor(self):
        steps = [{"function": "minecraft:set_custom_model_data", "floats": {"values": [{"type": "minecraft:score", "target": "this", "score": "a.b", "scale": .16}], "mode": "replace_all"}}]
        made = file("data/x/item_modifier/a.json", steps)
        self.assertEqual(made["type"], "minecraft:sequence")
        self.assertEqual(made["functions"][0]["floats"]["values"], [{"type": "minecraft:mul", "inputs": [{"type": "minecraft:from_int", "input": {"type": "minecraft:score", "target": "this", "score": "a.b"}}, .16]}])

    def test_worlds(self):
        self.assertEqual({k: v for k, v in file("data/x/dimension_type/a.json", {"height": 16}, "26.1").items() if k != "height"}, {"has_ender_dragon_fight": False, "default_clock": "minecraft:overworld"})
        self.assertEqual(file("data/x/timeline/a.json", {"period_ticks": 24000, "tracks": {}}, "26.1")["clock"], "minecraft:overworld")
        day = file("data/minecraft/timeline/day.json", {"period_ticks": 24000, "tracks": {}}, "26.1")
        self.assertEqual(day["time_markers"]["minecraft:noon"], {"show_in_commands": True, "ticks": 6000})
        biome = file("data/x/worldgen/biome/a.json", {"spawners": {"monster": [{"type": "minecraft:zombie", "weight": 1, "minCount": 1, "maxCount": 4}], "ambient": []}, "spawn_costs": {}})
        self.assertNotIn("spawners", biome)
        self.assertEqual(biome["attributes"]["minecraft:gameplay/natural_mob_spawns"]["spawns_by_category"], {"monster": [{"type": "minecraft:zombie", "weight": 1, "count": {"type": "minecraft:uniform", "min_inclusive": 1, "max_inclusive": 4}}]})
        said = pp.Port("1.21.11", "26.3")
        said.json_file("data/x/worldgen/noise_settings/a.json", {})
        self.assertEqual([o["code"] for o in said.open], ["land"])

    def test_places_of_files_and_tags(self):
        rules = pp.Port("1.21.11", "26.3")
        self.assertEqual(pp.moved("data/x/worldgen/configured_feature/a/b.json", rules), "data/x/worldgen/feature/a/b.json")
        self.assertEqual(pp.moved("data/minecraft/tags/block/snow_layer_can_survive_on.json", rules), "data/minecraft/tags/block/support_override_snow_layer.json")
        self.assertEqual(rules.json_file("data/x/tags/block/a.json", {"values": ["#minecraft:dirt", {"id": "#minecraft:concrete_powder", "required": False}]}), {"values": ["#minecraft:substrate_overworld", {"id": "#minecraft:concrete_powders", "required": False}]})

    def test_a_file_that_is_no_json_is_named(self):
        out, rules = pp.port(pack({"data/x/loot_table/a.json": "{a"}), "data", "26.3")
        self.assertEqual((out["data/x/loot_table/a.json"], [o["code"] for o in rules.open]), (b"{a", ["json"]))


class Looks(unittest.TestCase):
    def made(self, files, target="26.3"):
        return pp.port(look(files), "resource", target)

    def test_pictures_of_the_game_with_a_new_name(self):
        out, _ = self.made({"assets/minecraft/textures/entity/cow/cold_cow.png": b"1", "assets/x/models/item/a.json": {"textures": {"0": "minecraft:entity/cow/cold_cow", "1": "x:item/a"}}}, "26.1")
        self.assertIn("assets/minecraft/textures/entity/cow/cow_cold.png", out)
        self.assertEqual(json.loads(out["assets/x/models/item/a.json"])["textures"], {"0": "minecraft:entity/cow/cow_cold", "1": "x:item/a"})

    def test_light_on_blocks_but_not_on_items(self):
        box = {"from": [0, 0, 0], "to": [16, 16, 16], "shade": False, "faces": {}}
        out, _ = self.made({"assets/x/blockstates/a.json": {"variants": {"": {"model": "x:block/a"}}}, "assets/x/models/block/a.json": {"elements": [box]}, "assets/x/models/item/a.json": {"elements": [box]}})
        self.assertEqual(json.loads(out["assets/x/models/block/a.json"])["elements"][0]["shade_direction_override"], "up")
        self.assertEqual(json.loads(out["assets/x/models/item/a.json"])["elements"][0], box)

    def test_built_in_shapes_and_colours(self):
        out, _ = self.made({"assets/x/items/a.json": {"model": {"type": "minecraft:special", "base": "x:item/a", "model": {"type": "minecraft:head", "kind": "player"}}},
                            "assets/x/items/b.json": {"model": {"type": "minecraft:model", "model": "x:item/b", "tints": [{"type": "minecraft:map_color", "default": 5}]}}})
        self.assertEqual(json.loads(out["assets/x/items/a.json"])["model"]["transformation"]["translation"], [.5, 0, .5])
        self.assertEqual(json.loads(out["assets/x/items/b.json"])["model"]["tints"], [{"type": "minecraft:constant", "value": 5}])

    def test_foreign_shaders_stay_at_home(self):
        out, rules = self.made({"assets/minecraft/shaders/core/entity.fsh": b"#version 330\n#moj_import <minecraft:fog.glsl>\n", "assets/x/lang/en_us.json": {"a": "b"}})
        self.assertNotIn("assets/minecraft/shaders/core/entity.fsh", out)
        self.assertEqual([o["code"] for o in rules.open], ["shader"])
        self.assertIn("assets/x/lang/en_us.json", out)

    def test_trims(self):
        atlas = {"sources": [{"type": "minecraft:paletted_permutations", "palette_key": "minecraft:trims/color_palettes/trim_palette", "textures": ["x:trims/entity/humanoid/a"], "permutations": {"gold": "x:trims/color_palettes/gold"}}]}
        out, _ = self.made({"assets/minecraft/atlases/armor_trims.json": atlas, "assets/x/textures/trims/entity/humanoid/a.png": b"1", "assets/x/textures/trims/color_palettes/gold.png": b"2"})
        self.assertNotIn("assets/minecraft/atlases/armor_trims.json", out)
        self.assertEqual(json.loads(out["assets/x/textures/trims/entity/humanoid/a.png.mcmeta"]), {"palette": {"base_palette": "minecraft:trim_base"}})
        self.assertEqual(out["assets/x/textures/palettes/trim/gold.png"], b"2")


class OneZip(unittest.TestCase):
    files = {"data/x/function/a.mcfunction": "time query day\n", "data/x/function/b.mcfunction": "say hi\n", "data/x/predicate/sneak.json": SNEAK, "data/x/function/c.mcfunction": 'give @s stick[consumable={sound:"intentionally_empty"}]\n'}

    def test_the_old_files_stay_and_folders_hold_what_differs(self):
        start = pack(self.files)
        out, _ = pp.bundle(start, "data")
        for path, body in start.items():
            if path != "pack.mcmeta":
                self.assertEqual(out[path], body)
        self.assertEqual(sorted(p for p in out if not p.startswith(("data/", "pack"))),
                         ["from-26.1/data/x/function/a.mcfunction", "from-26.2/data/x/predicate/sneak.json", "from-26.3/data/x/predicate/sneak.json", "from-26.4/data/x/function/c.mcfunction"])
        head = json.loads(out["pack.mcmeta"])
        self.assertEqual((head["pack"]["min_format"], head["pack"]["max_format"]), ([94, 1], 129))
        self.assertEqual([(e["directory"], e["min_format"], e["max_format"]) for e in head["overlays"]["entries"]],
                         [("from-26.1", [95, 0], pp.OPEN_END), ("from-26.2", [102, 0], pp.OPEN_END), ("from-26.3", [108, 0], pp.OPEN_END), ("from-26.4", [122, 0], pp.OPEN_END)])

    def test_every_version_sees_what_a_pack_of_its_own_would_hold(self):
        start = pack(self.files)
        out, _ = pp.bundle(start, "data")
        for version in ("1.21.11", "26.1", "26.1.2", "26.2", "26.3", "26.4", "26.4.1"):
            seen = {p: b for p, b in pp.view(out, "data", version).items() if p != "pack.mcmeta"}
            self.assertEqual(seen, {p: b for p, b in pp.port(start, "data", version)[0].items() if p != "pack.mcmeta"}, version)

    def test_a_file_that_only_old_versions_may_see(self):
        start = look({"assets/minecraft/shaders/core/entity.fsh": b"old", "assets/x/lang/en_us.json": {"a": "b"}})
        out, _ = pp.bundle(start, "resource")
        self.assertNotIn("assets/minecraft/shaders/core/entity.fsh", out)
        self.assertEqual(out["until-1.21.11/assets/minecraft/shaders/core/entity.fsh"], b"old")
        self.assertIn("assets/minecraft/shaders/core/entity.fsh", pp.view(out, "resource", "1.21.11"))
        self.assertNotIn("assets/minecraft/shaders/core/entity.fsh", pp.view(out, "resource", "26.1"))

    def test_nothing_changes_without_a_reason(self):
        start = pack({"data/x/function/b.mcfunction": "say hi\n"})
        self.assertEqual(pp.port(start, "data", "1.21.11")[0], start)
        out, rules = pp.bundle(start, "data")
        self.assertNotIn("overlays", json.loads(out["pack.mcmeta"]))
        self.assertEqual(({k: v for k, v in out.items() if k != "pack.mcmeta"}, rules.open), ({k: v for k, v in start.items() if k != "pack.mcmeta"}, []))

    def test_the_same_input_gives_the_same_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("a.zip", "b.zip"):
                pp.write(pp.bundle(pack(self.files), "data")[0], Path(folder) / name)
            self.assertEqual((Path(folder) / "a.zip").read_bytes(), (Path(folder) / "b.zip").read_bytes())

    def test_ways_that_do_not_exist(self):
        with self.assertRaisesRegex(pp.PortError, "older than 1.21.11"):
            pp.port(pack({}), "data", "1.21.4")
        with self.assertRaisesRegex(pp.PortError, "cannot be translated back"):
            pp.port(pack({}, (121, 0), 121), "data", "26.1")
        done, _ = pp.bundle(pack(self.files), "data")
        with self.assertRaisesRegex(pp.PortError, "already holds folders"):
            pp.bundle(done, "data")
        old = pp.bundle(pack({"data/x/function/b.mcfunction": "say hi\n"}, (61, 0), 61), "data")[1]
        self.assertEqual([o["code"] for o in old.open], ["older"])


class Readers(unittest.TestCase):
    """The other checkers of the kit see a pack with folders the way each version does."""

    def test_the_auditor_names_old_forms(self):
        import datapack_auditor
        with tempfile.TemporaryDirectory() as folder:
            for name, files in (("old", pack(OneZip.files)), ("all", pp.bundle(pack(OneZip.files), "data")[0])):
                for path, body in files.items():
                    file = Path(folder) / name / path
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_bytes(body)
            codes = lambda name, version: [f["code"] for f in datapack_auditor.audit_datapack_directory(Path(folder) / name, target_mc_version=version)["findings"]]      # noqa: E731
            self.assertEqual(codes("old", "1.21.11"), [])
            self.assertEqual(codes("old", "26.3"), ["DP-002", "DP-005"])
            self.assertEqual([codes("all", v) for v in ("1.21.11", "26.2", "26.3", "26.4.1")], [[], [], [], []])
            told = datapack_auditor.audit_datapack_directory(Path(folder) / "old", target_mc_version="26.3")["findings"][1]
            self.assertIn("refuses to start", told["message"])
            told = datapack_auditor.audit_datapack_directory(Path(folder) / "old", target_mc_version="26.2")["findings"][1]
            self.assertIn("no longer happens", told["message"])

    def test_formats_come_from_one_place(self):
        import datapack_auditor
        self.assertEqual([datapack_auditor.lowest_format(v) for v in ("1.21", "1.21.4", "1.21.11", "26.1.2", "26.3", "26.4.1", "27.3", "1.20.4")], [48, 61, 94, 101, 121, 129, 129, 48])

    def test_dialogs_are_checked_for_each_version(self):
        import dialog_validator
        page = {"type": "minecraft:notice", "title": "a"}
        good = pack({"data/x/dialog/a.json": page, "data/x/function/a.mcfunction": "time query day\ndialog show @s x:a\n"})
        broken = pp.bundle(good, "data")[0]
        broken["from-26.1/data/x/function/a.mcfunction"] = b"dialog show @s x:gone\n"
        with tempfile.TemporaryDirectory() as folder:
            pp.write(good, Path(folder) / "one.zip")
            pp.write(pp.bundle(good, "data")[0], Path(folder) / "all.zip")
            pp.write(broken, Path(folder) / "broken.zip")
            self.assertEqual(dialog_validator.validate_path(Path(folder) / "all.zip"), dialog_validator.validate_path(Path(folder) / "one.zip"))
            wrong = [f for f in dialog_validator.validate_path(Path(folder) / "broken.zip") if f["code"] == "missing-dialog"]
            self.assertEqual(len(wrong), 1)
            self.assertIn("Minecraft 26.1.2", wrong[0]["message"])


class Program(unittest.TestCase):
    def run_it(self, *words):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = pp.main([str(w) for w in words])
        return code, out.getvalue(), err.getvalue()

    def test_a_download_with_packs_inside_packs(self):
        with tempfile.TemporaryDirectory() as folder:
            inner = Path(folder) / "inner.zip"
            pp.write(pack(OneZip.files), inner)
            whole = Path(folder) / "download.zip"
            with zipfile.ZipFile(whole, "w") as z:
                z.writestr("thing/README.txt", "hello")
                z.writestr("thing/thing-datapack.zip", inner.read_bytes())
                for name, body in look({"assets/x/lang/en_us.json": {"a": "b"}}).items():
                    z.writestr(f"thing/resourcepack/{name}", body)
            before = whole.read_bytes()
            code, said, _ = self.run_it("all", whole)
            self.assertEqual(code, 0)
            self.assertIn("thing/thing-datapack.zip", said)
            self.assertEqual(whole.read_bytes(), before)
            with zipfile.ZipFile(Path(folder) / "download-all-versions.zip") as z:
                self.assertEqual(z.read("thing/README.txt"), b"hello")
                with zipfile.ZipFile(io.BytesIO(z.read("thing/thing-datapack.zip"))) as pack_:
                    self.assertIn("from-26.3/data/x/predicate/sneak.json", pack_.namelist())
                self.assertEqual(json.loads(z.read("thing/resourcepack/pack.mcmeta"))["pack"]["max_format"], 104)

    def test_look_writes_nothing_and_to_writes_one_version(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "p.zip"
            pp.write(pack(OneZip.files), source)
            code, said, _ = self.run_it("look", source)
            self.assertEqual((code, sorted(p.name for p in Path(folder).iterdir())), (0, ["p.zip"]))
            self.assertIn("places translated", said)
            self.assertEqual(self.run_it("to", "26.3", source)[0], 0)
            files = pp.read(Path(folder) / "p-26.3.zip")
            self.assertEqual(json.loads(files["pack.mcmeta"])["pack"]["max_format"], 121)
            self.assertIn(b"type_specific/player", files["data/x/predicate/sneak.json"])

    def test_mistakes_get_a_sentence_and_a_way_out(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "p.zip"
            for words, part in ((("all", Path(folder) / "no.zip"), "There is no pack"), (("to", "banana", source), "is no version")):
                pp.write(pack(OneZip.files), source)
                code, _, said = self.run_it(*words)
                self.assertEqual(code, 2)
                self.assertIn(part, said)
                self.assertIn("What to do", said)
            source.write_bytes(b"no zip")
            self.assertEqual(self.run_it("all", source)[0], 2)


if __name__ == "__main__":
    unittest.main()
