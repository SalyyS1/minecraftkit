from __future__ import annotations

import contextlib
import gzip
import io
import json
import math
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import map_builder as mb  # noqa: E402
import structure_kit as sk  # noqa: E402
from map_builder import Map  # noqa: E402


def hut(name="hut", exit_to="", rows=4, w=7, lamp=False) -> sk.Piece:
    """A stone room with a door to the south; exit_to adds a joint in the north wall."""
    m = Map(w, rows + 7, 7, module=True)
    r = w // 2
    m.box(-r, rows, -3, r, rows + 4, 3, "stone_bricks")
    m.box(-r + 1, rows + 1, -2, r - 1, rows + 3, 2, "air")
    m.box(0, rows + 1, 3, 0, rows + 2, 3, "air")
    m.box(0, rows + 1, -3, 0, rows + 2, -3, "air") if exit_to else None
    sk.legs(m, rows, rows)
    sk.chest(m, 1, rows + 1, -2, "goods")
    if lamp:
        m.set(-1, rows + 3, 0, "lantern[hanging=true]")
    sk.joint(m, 0, rows, 3, "south", keep="stone_bricks", name="in", target="none")
    if exit_to:
        sk.joint(m, 0, rows, -3, "north", exit_to, keep="stone_bricks", name="out", target="in")
    m.marks["room"] = (0, rows + 1, 0)
    return sk.Piece(name, m, feet=rows + 1)


def kit_with(pools, **words) -> sk.Kit:
    kit = sk.Kit("test", lang=words.pop("lang", "en"))
    kit.loot("goods", ["bread 1-3 *5", "emerald"])
    kit.place("spot", {"en": "Spot", "vi": "Chỗ"}, pools, chests="goods", **words)
    return kit


def read(raw: bytes) -> dict:
    return mb.read_nbt(gzip.decompress(raw))


class PackTest(unittest.TestCase):
    def test_files_and_numbers_fit_the_game(self):
        files = kit_with([hut()], every=480, age="stone").files()
        place = files["data/test/worldgen/structure/spot.json"]
        self.assertEqual("minecraft:jigsaw", place["type"])
        self.assertEqual({"absolute": 0}, place["start_height"])                # the ground layer of the hut replaces the grass
        spread = files["data/test/worldgen/structure_set/spot.json"]["placement"]
        self.assertEqual((30, 12), (spread["spacing"], spread["separation"]))
        self.assertEqual({"min_format": [94, 0], "max_format": [94, 1]}, {k: v for k, v in files["pack.mcmeta"]["pack"].items() if k != "description"})
        self.assertIn("data/test/worldgen/processor_list/spot/hut.json", files)
        self.assertEqual(["test:load"], files["data/minecraft/tags/function/load.json"]["values"])

    def test_template_has_jigsaw_loot_and_marker(self):
        body = read(kit_with([hut()]).files()["data/test/structure/spot/hut.nbt"])
        self.assertEqual((7, 7), (body["size"][0], body["size"][2]))
        self.assertEqual(mb.DATA_VERSION, body["DataVersion"])
        data = [b["nbt"] for b in body["blocks"] if "nbt" in b]
        self.assertIn("test:chests/goods", [d.get("LootTable") for d in data])
        joint = next(d for d in data if d.get("name") == "test:in")
        self.assertEqual(("minecraft:empty", "test:in", "minecraft:stone_bricks", "aligned"), tuple(joint[k] for k in ("pool", "name", "final_state", "joint")))
        self.assertEqual(["test.place", "test.place.spot"], body["entities"][0]["nbt"]["Tags"])
        names = [body["palette"][b["state"]]["Name"] for b in body["blocks"]]
        self.assertIn("minecraft:air", names)                                  # rooms are cleared on purpose

    def test_foundation_becomes_legs_that_look_for_the_ground(self):
        # The game bends new ground to the lowest layer of a piece: a foundation inside of the piece would dig a pit.
        files = kit_with([hut()]).files()
        pair = files["data/test/worldgen/template_pool/spot/start.json"]["elements"][0]["element"]
        self.assertEqual(["test:spot/hut_legs", "test:spot/hut"], [e["location"] for e in pair["elements"]])
        self.assertEqual({"processor_type": "minecraft:gravity", "heightmap": "OCEAN_FLOOR", "offset": -1}, files["data/test/worldgen/processor_list/spot/hut_legs.json"]["processors"][0])
        legs, house = (read(files[f"data/test/structure/spot/{n}.nbt"]) for n in ("hut_legs", "hut"))
        self.assertEqual(house["size"], legs["size"])                          # both lie at the same place
        def joints(body):
            return sorted((b["pos"], b["nbt"]["name"]) for b in body["blocks"] if b.get("nbt", {}).get("id") == "minecraft:jigsaw")
        self.assertEqual(joints(house), joints(legs))                          # the game reads the joints of the first one only
        self.assertEqual({"minecraft:structure_void"}, {b["nbt"]["final_state"] for b in legs["blocks"] if "nbt" in b})
        self.assertNotIn("data/test/structure/spot/hut_legs.nbt", kit_with([hut()], terrain="none").files())

    def test_land_places_keep_off_water(self):
        def limit(**words):
            return kit_with([hut()], **words).files()["data/test/worldgen/structure/spot.json"].get("dimension_padding")
        self.assertEqual({"bottom": 128, "top": 0}, limit())                   # world bottom -64 + 128: the ground layer lies at 64 or higher
        self.assertIsNone(limit(where="beach"))
        self.assertIsNone(limit(land=False))

    def test_water_places_stand_at_sea_level(self):
        self.assertEqual({"absolute": 64 - 5}, kit_with([hut()], ground="water", where="river", terrain="none").files()["data/test/worldgen/structure/spot.json"]["start_height"])

    def test_start_pieces_share_one_depth(self):
        kit = kit_with([hut("low", rows=2), hut("deep", rows=6)], terrain="none")
        self.assertEqual({7}, {q.feet - q.box[1] for q in kit.places["spot"].pools["start"]})

    def test_languages(self):
        for lang, word in (("en", "Spot"), ("vi", "Chỗ")):
            self.assertEqual(word, kit_with([hut()], lang=lang).files()["data/test/advancement/spot.json"]["display"]["title"])

    def test_loot_words(self):
        kit = kit_with([hut()])
        kit.loot("rich", [{"item": "trident", "name": "Hook", "wear": [.5, .9], "enchant": {"loyalty": 2}}, {"map_to": "spot", "name": "A way"}], rolls=1)
        rich = kit.files()["data/test/loot_table/chests/rich.json"]["pools"][0]["entries"]
        self.assertEqual("test:map/spot", rich[1]["functions"][0]["destination"])      # a tag, written without the # sign
        self.assertEqual({"minecraft:loyalty": 2.0}, rich[0]["functions"][1]["enchantments"])


class WordsTest(unittest.TestCase):
    """Mistakes are answered in plain words that name the place."""

    def said(self, call, *parts):
        with self.assertRaises(sk.PlaceError) as caught:
            call()
        for p in parts:
            self.assertIn(p, str(caught.exception))

    def test_mistakes(self):
        self.said(lambda: kit_with([hut()], where="moon"), "spot", "moon", "plains")
        self.said(lambda: kit_with([hut()], every=20), "every=20")
        self.said(lambda: kit_with([hut()], size=3, colour="red"), "colour")
        self.said(lambda: kit_with([hut(exit_to="cellar")]), "cellar", "start")
        kit = kit_with([hut()])
        kit.loot("odd", ["emrald 1-2"])
        self.said(kit.files, "odd", "emerald?")
        kit = kit_with([hut()])
        kit.tables.clear()
        self.said(kit.files, "goods", "hut")
        self.said(lambda: sk.from_json({"places": {"a": {"pieces": [{"layers": [["#?"]], "key": {"#": "stone"}}]}}}), "layer 1", "'?'")
        m = Map(5, 5, 5, module=True)
        m.set(0, 1, 0, "lever")
        self.said(lambda: sk.lock(m, 0, 1, 1, [(0, 1, 0)], "0", (1, 1, 1, 1, 2, 1)), "stand open")

    def test_command_line_says_it_without_a_traceback(self):
        out = io.StringIO()
        with contextlib.redirect_stderr(out):
            self.assertEqual(2, sk.main(["check", "no_such.json"]) if Path("no_such.json").exists() else sk.main(["one", "no_such.schem", "x", "--name", "Mill"]))
        self.assertIn("does not exist", out.getvalue())


class AssemblyTest(unittest.TestCase):
    def test_rooms_join_without_overlap_on_every_ground(self):
        pools = {"start": [hut("entry", "rooms")], "rooms": [hut("room", "rooms"), hut("last")]}
        place = kit_with(pools, size=3, needs=("rooms",)).places["spot"]
        for seed, ground in enumerate(("flat", "slope", "hill")):
            with self.subTest(ground):
                site = sk.raise_site(place, seed, ground)
                self.assertGreater(len(site.puts), 1)
                boxes = [p.box for p in site.puts]
                self.assertFalse([1 for i, a in enumerate(boxes) for b in boxes[:i] if sk._meet(a, b)])
                self.assertFalse([p for p in site.report() if p.startswith(("overlap", "missing", "floating"))])

    def test_seen_mistakes(self):
        m = hut().m
        m.set(0, m.h - 1, 0, "stone")                                          # touches nothing
        m.set(1, 6, -2, "stone")                                               # on the lid of the chest
        m.box(0, 5, 3, 0, 6, 3, "stone")                                       # door walled up
        text = "\n".join(sk.raise_site(kit_with([sk.Piece("bad", m, feet=5)]).places["spot"]).report())
        for word in ("floating", "stuck", "closed"):
            self.assertIn(word, text)

    def test_short_foundation_is_noticed(self):
        m = Map(21, 6, 21, module=True)
        m.box(-9, 0, -9, 9, 0, 9, "stone")
        text = " ".join(sk.raise_site(kit_with([sk.Piece("plate", m, feet=1)]).places["spot"], 2, "hill").report())
        self.assertIn("hanging", text)

    def test_path_pieces_follow_the_ground(self):
        def strip():
            m = Map(3, 2, 9, module=True)
            m.box(-1, 0, -4, 1, 0, 4, "gravel")
            sk.joint(m, 0, 0, 4, "south", keep="gravel", name="in", target="none")
            return sk.Piece("strip", m, feet=1, follow=True)
        site = sk.raise_site(kit_with({"start": [hut("entry", "paths")], "paths": [strip()]}).places["spot"], 1, "slope")
        path = [p.piece.name for p in site.puts].index("strip")
        for z in range(site.m.z0, site.m.z0 + site.m.d):
            for x in range(site.m.x0, site.m.x0 + site.m.w):
                top = int(site.top[z - site.m.z0, x - site.m.x0])
                if site.owner[top - 1, z - site.m.z0, x - site.m.x0] == path:
                    self.assertEqual("gravel", site.m.name(x, top - 1, z))

    def test_loose_blocks_leave_a_sound_build(self):
        m = Map(9, 12, 9, module=True)
        m.box(-3, 0, -3, 3, 8, 3, "stone_bricks", hollow=True)
        self.assertGreaterEqual(sk.loosen(m, 1), 4)
        piece = sk.Piece("wall", m, feet=1)
        kit = kit_with([piece])
        self.assertIn("infested_cobblestone", json.dumps(kit.files()["data/test/worldgen/processor_list/spot/wall.json"]))
        self.assertFalse([p for p in sk.raise_site(kit.places["spot"]).report() if "floating" in p])

    def test_door_lock_checks_levers_and_opens_row_by_row(self):
        m = hut().m
        m.set(-1, 6, -2, "lever[face=wall,facing=south]")
        m.set(0, 6, -2, "lever[face=wall,facing=south]")
        sk.lock(m, 0, 5, 0, [(-1, 6, -2), (0, 6, -2)], "10", (0, 5, 3, 0, 6, 3))
        files = kit_with([sk.Piece("door", m, feet=5)]).files()
        lines = next("\n".join(v) for k, v in files.items() if re.search(r"/lock/(?!look|open|row)", k))
        self.assertIn("if block ^-1 ^1 ^-2 minecraft:lever[powered=true] if block ^0 ^1 ^-2 minecraft:lever[powered=false]", lines)
        self.assertEqual(2, lines.count(" run fill "))

    def test_door_lock_finds_its_levers_in_all_four_turns(self):
        """Turns the template like the game does and follows the ^ ^ ^ numbers of the lock from its marker."""
        m = hut().m
        m.set(-1, 6, -2, "lever[face=wall,facing=south]")
        m.set(1, 6, -1, "lever[face=wall,facing=west]")
        sk.lock(m, 0, 5, 0, [(-1, 6, -2), (1, 6, -1)], "01", (0, 5, 3, 1, 6, 3), "bricks")
        files = kit_with([sk.Piece("door", m, feet=5)]).files()
        body = read(files["data/test/structure/spot/door.nbt"])
        lines = next("\n".join(v) for k, v in files.items() if re.search(r"/lock/(?!look|open|row)", k))
        number = r"\^(-?[\d.]+)"
        levers = [tuple(map(float, v)) for v in re.findall(rf"if block {number} {number} {number} minecraft:lever", lines)]
        corners = [tuple(map(float, v)) for v in re.findall(rf"run fill {number} {number} {number} {number} {number} {number} air", lines)]
        marker = next(e for e in body["entities"] if "test.lock" in e["nbt"]["Tags"])
        for turn in range(4):
            with self.subTest(turn=turn):
                def spin(x, z, times=turn):                                    # around the middle of the block at 0 0
                    x, z = sk._spin(x - .5, z - .5, times)
                    return x + .5, z + .5
                there = {}
                for b in body["blocks"]:
                    x, z = spin(b["pos"][0] + .5, b["pos"][2] + .5)
                    there[(math.floor(x), b["pos"][1], math.floor(z))] = body["palette"][b["state"]]["Name"]
                (x, z), y, yaw = spin(marker["pos"][0], marker["pos"][2]), marker["pos"][1], math.radians(marker["nbt"]["Rotation"][0] + 90 * turn)
                def at(left, up, ahead):
                    return math.floor(x + left * math.cos(yaw) - ahead * math.sin(yaw)), math.floor(y + up), math.floor(z + left * math.sin(yaw) + ahead * math.cos(yaw))
                self.assertEqual(["minecraft:lever"] * 2, [there[at(*v)] for v in levers])
                self.assertEqual(["minecraft:bricks"] * 4, [there[at(*v[i:i + 3])] for v in corners for i in (0, 3)])


class WildPlacesTest(unittest.TestCase):
    """What a player needs in showcase/wild: levers he can see and reach, a clue that is true, traders he can talk to."""

    @classmethod
    def setUpClass(cls):
        cls.kit = sk.load(ROOT / "showcase/wild/places.py")

    def test_levers_are_in_sight_on_the_way_in_and_free_to_stand_at(self):
        for hall in self.kit.places["river_shrine"].pools["hall"]:
            (lock,), m = hall.m.locks.values(), hall.m
            for dx, dy, dz in lock["levers"]:
                x, y, z = dx, hall.feet + dy, -4 + dz                          # the marker of the lock stands at 0, feet, -4
                self.assertEqual("lever", m.name(x, y, z), hall.name)
                for step in (1, 2):
                    self.assertEqual(["air", "air"], [m.name(x, hall.feet + h, z + step) if m.name(x, hall.feet + h, z + step) != "moss_carpet" else "air" for h in (0, 1)], hall.name)
                for back in range(5, -1, -1):                                  # on the way from the entrance to the middle
                    for t in range(1, 60):
                        p = [round(a + (b - a) * t / 60) for a, b in zip((0, hall.feet + 1.12, back), (x, y, z + .3))]
                        self.assertFalse(mb.is_full(m.name(*p)), f"{hall.name}: {m.name(*p)} at {p} hides the lever at {x} {y} {z}")

    def test_the_book_beside_the_hall_names_the_right_levers(self):
        pools = self.kit.places["river_shrine"].pools
        for hall in pools["hall"]:
            (lock,) = hall.m.locks.values()
            (log,) = pools["log_" + hall.name[-1]]
            self.assertIn(f"log_{hall.name[-1]}", [d["@pool"] for d in hall.m.data.values() if "@pool" in d])
            page = next(json.dumps(d, ensure_ascii=False, default=str) for d in log.m.data.values() if "Book" in d)
            pull, leave = re.search(r"pull ([^.]*?)leave ([^.]*)\.", page).groups()
            for i, right in enumerate(lock["right"], 1):
                self.assertIn(str(i), pull if right == "1" else leave, log.name)

    def test_traders_stay_within_reach_of_the_customer(self):
        for piece in self.kit.places["traders_camp"].pools["maps"] + self.kit.places["traders_camp"].pools["plots"]:
            for x, y, z, _yaw, kind, _tags in piece.m.entities:
                if kind == "wandering_trader":
                    around = [piece.m.name(x + a, y, z + b) for a, b in ((-1, 0), (1, 0), (0, 1))]
                    self.assertEqual(["spruce_fence_gate"] * 3, around, piece.name)


class ToolTest(unittest.TestCase):
    def test_one_schem_becomes_a_pack(self):
        with tempfile.TemporaryDirectory() as folder:
            m = Map(7, 6, 7)
            m.box(-2, 0, -2, 2, 4, 2, "oak_planks", hollow=True)
            m.box(0, 1, 2, 0, 2, 2, "air")
            m.set(1, 1, -1, "chest[facing=south]")
            m.save_schem(f"{folder}/mill.schem")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(0, sk.main(["one", f"{folder}/mill.schem", folder, "--name", "Old Mill", "--where", "forest", "--age", "stone"]))
            self.assertIn("old_mill: fine", out.getvalue())
            body = read((Path(folder) / "myplaces/data/myplaces/structure/old_mill/start_1.nbt").read_bytes())
            self.assertTrue((Path(folder) / "myplaces/data/myplaces/structure/old_mill/start_1_legs.nbt").is_file())
            self.assertIn("minecraft:air", [p["Name"] for p in body["palette"]])   # the inside is cleared

    def test_example_is_sound(self):
        kit = sk.from_json(sk.EXAMPLE)
        bad, _count = sk.check(kit, seeds=2)
        self.assertEqual({"lonely_farm": [], "wayside_shrine": []}, bad)

    def test_world_can_be_read_back(self):
        with tempfile.TemporaryDirectory() as folder:
            m = Map(20, 16, 20, seed=1)
            m.box(-5, 2, -5, 5, 2, 5, "stone")
            m.set(3, 3, 3, "chest[facing=west]", data={"LootTable": "a:b"})
            m.save_regions(folder, 100, 64, -30, min_y=-64, max_y=320)
            back = sk.cut(folder, 95, 66, -35, 105, 68, -25)
            self.assertEqual("stone", back.get(0, 0, 0))
            self.assertEqual("chest[facing=west,type=single,waterlogged=false]", back.get(3, 1, 3))
            self.assertEqual("a:b", back.data[(3, 1, 3)]["LootTable"])


if __name__ == "__main__":
    unittest.main()
