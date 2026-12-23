import io
import json
import os
import re
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
os.environ.setdefault("GALLIVM_PERF", "nopt")                        # small pictures: the software renderer need not optimise its programs, that takes longer than drawing

import core_shader_kit as kit
import shader_port as port
from core_shader_kit import CORE, FEATURES, KitError, Kit, check, compose
from shader_pack_auditor import audit_shader_source

ART = (12, 10, bytes((200, 120, 60, 255)) * 120)
FULL = {**{f: {} for f in FEATURES}, "hide_hud": {"pieces": ["hearts", "bossbar_white"]},
        "gauges": {"gauges": [{"id": "hp", "kind": "bar", "size": [60, 7]}, {"id": "dash", "kind": "dial", "slot": "bottom_right"}]},
        "images": {"images": [{"id": "logo", "art": ART, "slot": "top"}]}}
NEW = ("26.3", "26.4.1")
SETS = {}


def pack(mc="1.21.11"):
    """The full set for a version, made once. Do not change it."""
    if mc not in SETS:
        SETS[mc] = compose(FULL, mc=mc)
    return SETS[mc]


def shaders(files):
    return {p: d.decode() for p, d in files.items() if port.is_shader(p)}


class OneSourceTest(unittest.TestCase):
    def test_the_set_for_1_21_11_stays_as_it_is_also_inside_a_pack_for_all_versions(self):
        old = pack()[0]
        self.assertFalse(any(b"#include" in d or b"MCK_GAME" in d for p, d in old.items() if port.is_shader(p)))
        both = pack("all")[0]
        seen = port.view({**both, "pack.mcmeta": kit.pack_mcmeta(list(kit.VERSIONS))}, "1.21.11")
        self.assertEqual(shaders(seen), shaders(old))

    def test_every_version_sees_only_its_own_shaders(self):
        files = {**pack("all")[0], "pack.mcmeta": kit.pack_mcmeta(list(kit.VERSIONS))}
        for mc in NEW:
            self.assertEqual(shaders(port.view(files, mc)), shaders(pack(mc)[0]), mc)
        entries = json.loads(files["pack.mcmeta"])["overlays"]["entries"]
        shown = lambda fmt: {e["directory"] for e in entries if port._fits(e, fmt)}
        self.assertEqual(shown((84, 0)), set())                                      # 26.1: the kit has no shaders for it, so the game must find none
        self.assertEqual(shown((88, 0)), set())                                      # 26.2
        self.assertEqual(shown((97, 1)), {"mck_known", "mck_26_3"})
        self.assertEqual(shown((104, 0)), {"mck_known", "mck_26_4"})
        self.assertFalse(any(p.startswith(CORE) for p in files))                     # nothing lies where every version looks
        with tempfile.TemporaryDirectory() as tmp:
            kit.build(FULL, tmp, "all")
            self.assertEqual(check(tmp), [])
            self.assertEqual(check(tmp, mc="all"), [])

    def test_the_numbers_are_those_of_the_table_of_versions(self):
        import mc_versions
        for mc, formats in kit.VERSIONS.items():
            known = mc_versions.release(mc)
            self.assertEqual((list(known["resource"]), list(known["data"])), (formats["resource_pack"], formats["data_pack"]), mc)

    def test_the_converter_for_whole_packs_gives_the_same_shaders(self):
        import pack_port
        files = {**{p: d if isinstance(d, bytes) else d.encode() for p, d in pack()[0].items()}, "pack.mcmeta": kit.pack_mcmeta(["1.21.11"])}
        for mc in NEW:
            self.assertEqual(shaders(pack_port.port(files, "resource", mc)[0]), shaders(pack(mc)[0]), mc)
        every, _ = pack_port.bundle(files, "resource")
        for mc in NEW:
            self.assertEqual(shaders(pack_port.view(every, "resource", mc)), shaders(pack(mc)[0]), mc)
        self.assertEqual(shaders(pack_port.view(every, "resource", "26.2")), {})

    def test_nothing_of_the_old_language_is_left(self):
        for mc in NEW:
            for path, text in shaders(pack(mc)[0]).items():
                code = re.sub(r"//[^\n]*", "", text)
                self.assertNotRegex(code, r"#moj_import|\bgl_VertexID\b", path)
                self.assertEqual(text.startswith("#version 330\n"), "/include/" not in path, path)
                if "/include/" in path:
                    self.assertRegex(text, r"\A#ifndef (\w+)\n#define \1\n")          # the game has no protection against a file that comes twice
                self.assertEqual(port._DECLARE.findall(code), [], path)               # every input and output has a number

    def test_both_stages_of_a_program_mean_the_same_by_a_number(self):
        numbered = re.compile(r"layout\(location = (\d+)\) (flat )?(in|out) (\w+) (\w+);")
        for mc in NEW:
            files = pack(mc)[0]
            for name in ("text", "item", "entity", "sky", "gui"):
                vertex, fragment = (numbered.findall(port.flatten(files, f"{CORE}core/{name}.{end}", once=True)) for end in ("vsh", "fsh"))
                given = {n: (flat, kind, value) for n, flat, way, kind, value in vertex if way == "out"}
                asked = {n: (flat, kind, value) for n, flat, way, kind, value in fragment if way == "in"}
                self.assertEqual({n: given.get(n) for n in asked}, asked, (mc, name))
                self.assertEqual(len(given), len({n for n, _, way, _, _ in vertex if way == "out"}))

    def test_26_4_differs_from_26_3_in_one_number_only(self):
        old, new = (shaders(pack(mc)[0]) for mc in NEW)
        self.assertEqual({p: t.replace("#define MCK_GAME 2603\n", "#define MCK_GAME 2604\n") for p, t in old.items()}, new)

    def test_a_variant_holds_only_the_glyphs_it_can_meet(self):
        # A driver works with the square of the program: with everything in every variant the game stood still for two minutes at its start.
        for mc in NEW:
            text = pack(mc)[0][kit.INCLUDE + "text_features_fragment.glsl"].decode()
            kinds = set(re.findall(r"mck_fx\.z == (\d+)", text))
            self.assertEqual(kinds, {str(n) for n in kit.KINDS.values()}, mc)         # nothing is lost
            before = lambda kind: text[:text.index(f"mck_fx.z == {kit.KINDS[kind]})")].rsplit("\n", 2)[-2]
            self.assertEqual({before(k) for k in ("overlay", "doll", "map")}, {"#ifndef MCK_ONLY_WORLD"})
            self.assertEqual(before("world"), "#ifndef MCK_ONLY_SCREEN")
            self.assertEqual({before(k) for k in ("sky", "waypoint", "beam")}, {"#ifndef MCK_NO_LIGHT"})
            self.assertNotIn("#if", before("bar"))                                    # a health bar may also hang in the world
        self.assertNotIn(b"MCK_ONLY", b"".join(pack()[0][p] for p in shaders(pack()[0])))

    def test_a_pack_from_before_the_wardrobe_gets_what_the_new_program_asks_for(self):
        files = {p: d for p, d in compose({f: o for f, o in FULL.items() if f != "wardrobe"})[0].items() if "entity_hooks" not in p}
        new = port.port(files, "26.3")
        self.assertIn(b"void mck_entity_hook() { }", new[kit.INCLUDE + "entity_hooks_vertex.glsl"])
        self.assertNotIn("mck_entity_vertex", port.flatten({p: d for p, d in new.items() if port.is_shader(p)}, CORE + "core/entity.vsh"))
        with self.assertRaisesRegex(KitError, "does not have it"):
            port.port({p: d for p, d in files.items() if not p.endswith("text_features_vertex.glsl")}, "26.3")

    def test_a_moved_source_is_noticed(self):
        files = dict(pack()[0])
        name = kit.INCLUDE + "sky_display_vertex.glsl"
        files[name] = files[name].replace(b"0.99999", b"0.9998")
        with self.assertRaisesRegex(KitError, "sky_display_vertex.glsl has changed"):
            port.port(files, "26.3")

    def test_module_with_a_program_needs_files_for_the_new_version(self):
        sky = {"name": "mine", "files": {CORE + "core/position_tex.fsh": "#version 330\nout vec4 fragColor;\nvoid main() { fragColor = vec4(1.0); }\n"}}
        with self.assertRaisesRegex(KitError, "written for 1.21.11"):
            compose(["text_effects"], modules=[sky], mc="26.3")
        files, _ = compose(["text_effects"], modules=[{**sky, "mc": {"26.3": {}}}], mc="26.3")
        self.assertNotIn(CORE + "core/position_tex.fsh", files)


class ForeignProgramTest(unittest.TestCase):
    def test_a_terrain_shader_of_a_module_is_left_out_and_named(self):
        # It would come out in the new language with the old interface: refused by the game, and with it every pack of the player.
        old, _ = compose(["text_effects", "sky_moods"], modules=[Path(__file__).resolve().parents[1] / "showcase/shader/module"])
        self.assertEqual(port.left_out(old), ["core/stars", "core/terrain"])
        self.assertEqual(port.left_out(pack()[0]), [])
        for mc in NEW:
            new = port.port(old, mc)
            self.assertFalse([p for p in new if "terrain" in p or "stars" in p])
            self.assertIn("assets/seasons/shaders/include/config.glsl", new)          # its hook in the sky of the kit stays
            try:
                self.assertEqual(port.check(new, mc), [])
            except port.Unavailable:
                pass


class RefuseTest(unittest.TestCase):
    """One wrong shader file makes the game remove every resource pack of the player, so this must be said before."""

    def test_old_shaders_are_refused_for_new_versions_with_a_reason(self):
        for mc in NEW:
            said = check(pack()[0], mc=mc)
            self.assertEqual(len(said), 1)
            for word in ("written for 1.21.11 or older", f"Do not send this pack to Minecraft {mc}", "ShaderC", "ALL resource packs", f"--mc {mc}"):
                self.assertIn(word, said[0])

    def test_packs_of_others_and_the_way_back(self):
        old = {CORE + "core/rendertype_text.fsh": b"#version 150\n#moj_import <minecraft:fog.glsl>\nin vec4 vertexColor;\nout vec4 fragColor;\nvoid main() { fragColor = vertexColor; }\n",
               CORE + "core/text.fsh": b"#version 150\nin vec4 vertexColor;\nout vec4 fragColor;\nvoid main() { fragColor = vertexColor; }\n"}
        self.assertIn("inputs without numbers", check(old, mc="26.3")[0])
        only_old_name = {CORE + "core/rendertype_text.fsh": old[CORE + "core/rendertype_text.fsh"]}
        self.assertIn("no program of this name", check(only_old_name, mc="26.3")[0])  # not loaded there, so nothing breaks, but the effect is gone
        self.assertEqual(check(only_old_name, mc="1.21.11"), [])
        self.assertIn("1.21.11 does not know the shader language", check(pack("26.3")[0], mc="1.21.11")[0])
        self.assertEqual(check({"assets/x/lang/en_us.json": b"{}"}, mc="26.4"), [])

    def test_command_line_says_it_with_an_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as said, redirect_stderr(io.StringIO()):
            old, new = Path(tmp) / "old.zip", Path(tmp) / "new.zip"
            for path, mc in ((old, "1.21.11"), (new, "all")):
                with zipfile.ZipFile(path, "w") as z:
                    for p, d in {**pack(mc)[0], "pack.mcmeta": kit.pack_mcmeta(kit.versions(mc))}.items():
                        z.writestr(p, d)
            self.assertEqual(kit.main(["check", str(old), "--mc", "26.3"]), 1)
            self.assertIn("ALL resource packs", said.getvalue())
            self.assertEqual(kit.main(["check", str(new), "--mc", "all"]), 0)
            self.assertEqual(kit.main(["check", str(old), "--mc", "1.8"]), 2)


class AuditorTest(unittest.TestCase):
    """The tool for one file from anywhere."""

    def codes(self, source, name, version):
        return {f["code"] for f in audit_shader_source(source=source, filename=name, target_mc_version=version)["findings"]}

    def test_a_file_is_judged_by_the_version_it_goes_to(self):
        old = "#version 330\n#moj_import <minecraft:fog.glsl>\nin vec4 vertexColor;\nout vec4 fragColor;\nvoid main() { fragColor = vertexColor * float(gl_VertexID); }\n"
        self.assertEqual(self.codes(old, "rendertype_text.fsh", "26.3"), {"SHD-006", "SHD-007", "SHD-008", "SHD-010"})
        self.assertEqual(self.codes(old, "rendertype_text.fsh", "1.21.11"), set())
        self.assertIn("SHD-009", self.codes("#version 330\nfloat f() { return 1.0; }\n", "mine.glsl", "26.4.1"))
        for mc in NEW:
            for path, text in shaders(pack(mc)[0]).items():
                self.assertFalse(self.codes(text, path, mc) & {"SHD-001", "SHD-006", "SHD-007", "SHD-008", "SHD-009"}, path)
        self.assertIn("SHD-006", self.codes(pack("26.3")[0][CORE + "core/text.fsh"].decode(), "text.fsh", "1.21.11"))
        self.assertEqual(self.codes(pack()[0][CORE + "core/entity.fsh"].decode(), "entity.fsh", "1.21.11") & {"SHD-006"}, set())


class CompilerTest(unittest.TestCase):
    """Every program in every variant through the compiler of the game. Skipped where no ShaderC is installed."""

    @classmethod
    def setUpClass(cls):
        try:
            port.compiler()
        except port.Unavailable as e:
            raise unittest.SkipTest(f"26.3 and 26.4 shaders were NOT compiled: {e}")

    def test_the_full_set_is_accepted_in_every_variant(self):
        for mc in NEW:
            self.assertEqual(port.check(pack(mc)[0], mc), [], mc)

    def test_every_feature_alone_is_accepted(self):
        for name in FEATURES:
            if name in ("hide_hud", "screen_effects"):                                # no program of the game; the second one is compiled above
                continue
            for mc in NEW[:1] if name in kit.TEXT_FEATURES and name != "text_effects" else NEW:      # the interface of the text program in 26.4 is tried with one of them
                self.assertEqual(port.check(compose({name: FULL[name]}, mc=mc)[0], mc), [], (name, mc))

    def test_what_a_variant_does_not_have_is_named(self):
        # The case that switched off all packs in a real 26.4.1 client: sun and moon have no fog block any more.
        head = "#version 330\n#extension GL_ARB_separate_shader_objects : require\n"
        files = {CORE + "core/position_tex.vsh": (head + "#include <minecraft:dynamictransforms.glsl>\n#include <minecraft:projection.glsl>\nlayout(location = 0) in vec3 Position;\nlayout(location = 1) in vec2 UV0;\n"
                                                  "layout(location = 0) out vec2 texCoord0;\nvoid main() { gl_Position = ProjMat * ModelViewMat * vec4(Position, 1.0); texCoord0 = UV0; }\n").encode(),
                 CORE + "core/position_tex.fsh": (head + "#include <minecraft:fog.glsl>\nuniform sampler2D Sampler0;\nlayout(location = 0) in vec2 texCoord0;\nlayout(location = 0) out vec4 fragColor;\n"
                                                  "void main() { fragColor = texture(Sampler0, texCoord0) * FogColor; }\n").encode()}
        for mc in NEW:
            self.assertTrue(any("names Fog, which this variant does not have" in m for m in port.check(files, mc)), mc)
            files_ok = {**files, CORE + "core/position_tex.fsh": files[CORE + "core/position_tex.fsh"].replace(b"#include <minecraft:fog.glsl>\n", b"").replace(b" * FogColor", b"")}
            self.assertEqual(port.check(files_ok, mc), [])

    def test_inputs_and_stages_are_compared_as_the_game_does(self):
        files = dict(pack("26.3")[0])
        vertex, fragment = CORE + "core/item.vsh", CORE + "core/item.fsh"
        wrong = {**files, vertex: files[vertex].replace(b"in ivec2 UV2;", b"in ivec2 UV9;").replace(b"UV2)", b"UV9)")}
        self.assertTrue(any("is sent no UV9" in m for m in port.check(wrong, "26.3", only={"item"})))
        wrong = {**files, fragment: files[fragment].replace(b"in vec4 mck_flash;", b"in vec3 mck_flash;").replace(b"mck_flash.a", b"1.0").replace(b"mck_flash.rgb", b"mck_flash")}
        self.assertTrue(any("mck_flash" in m and "the vertex stage sends" in m for m in port.check(wrong, "26.3", only={"item"})))
        wrong = {**files, fragment: files[fragment].replace(b"void main() {", b"void main() { nothing(); ")}
        self.assertTrue(any("nothing" in m and "at:" in m for m in port.check(wrong, "26.3", only={"item"})))

    def test_screen_effects_are_compiled_and_their_files_looked_up(self):
        files = pack("26.4.1")[0]
        self.assertEqual(port.check_screens(files, "26.4.1"), [])
        self.assertEqual({p.rsplit("/", 1)[1][:-5] for p in files if "/post_effect/" in p}, {n + end for n in kit.SCREENS for end in ("", "_out")})
        cold = f"assets/{kit.NS}/post_effect/cold.json"
        self.assertIn("is not among its targets", port.check_screens({**files, cold: files[cold].replace(b'"mck:picture": {}', b'"mck:other": {}')}, "26.4.1")[0])
        self.assertIn("is missing", port.check_screens({p: d for p, d in files.items() if not p.endswith("effect/cold.png")}, "26.4.1")[0])


class DrawnTest(unittest.TestCase):
    """The same look must come out of all three sets. Skipped without EGL and an OpenGL driver."""

    @classmethod
    def setUpClass(cls):
        import core_shader_gl
        cls.gl = core_shader_gl
        try:
            core_shader_gl.context()
        except core_shader_gl.GLUnavailable as e:
            raise unittest.SkipTest(f"the looks of the versions were NOT compared: {e}")

    def same(self, sets, draw, name, share=0.0):
        """sets: the same features for 1.21.11 and for a newer version."""
        first = draw(sets[0])
        self.assertGreater(len(set(first[i:i + 4] for i in range(0, len(first), 4))), 1, f"{name} is an empty picture")
        for other in sets[1:]:
            far = sum(abs(a - b) > 2 for a, b in zip(first, draw(other)))
            self.assertLessEqual(far, len(first) * share, name)

    def sets(self, *features):
        """Small programs: the driver takes seconds for the one that holds everything. 26.4 has the same effects as 26.3, see OneSourceTest."""
        return [compose({f: FULL[f] for f in features}, mc=mc)[0] for mc in ("1.21.11", "26.3")]

    def test_pictures_and_overlays_on_the_screen(self):
        for features, glyphs in ((("gauges", "images"), ("hp", "dash", "logo")), (("overlays",), ("freeze", "low_health", "poison", "wipe_hex"))):
            sets = self.sets(*features)
            for gid in glyphs:
                self.same(sets, lambda f: self.gl.render_line(f, [(gid, (0xC0, 0x40, 0x20), 200)], size=(320, 180), gui_scale=2), gid)

    def test_a_glyph_may_begin_at_any_vertex(self):
        # The game puts its draws one after the other into one buffer, whatever they are. In the first version every text on the screen vanished as
        # soon as a coloured rectangle before it moved the start by one vertex.
        gl, letter = self.gl, (8, 8, (bytes((255, 255, 255, 255)) * 5 + bytes(12)) * 8)
        for features, glyph, color, more in ((("gauges",), "dash", (200, 90, 40), {}), (("overlays",), "freeze", (255, 255, 255), {}), (("world_fx",), "circle", (217, 102, 43), {"face_on": (6, 6, 6)}),
                                             (("text_effects",), letter, (200, 30, 40), {}), (("text_effects",), letter, kit._rgb(kit.trigger("gold", "bounce")), {})):
            files = self.sets(*features)[1]
            draw = lambda first: gl.render_line(files, [(glyph, color, 220)], size=(160, 90), gui_scale=2, first=first, **more)      # noqa: B023
            for first in (1, 2, 3):
                self.assertEqual(draw(first), draw(0), (features, first))

    def test_worn_clothes_have_a_layer_for_every_box(self):
        import wardrobe_kit as ward
        with tempfile.TemporaryDirectory() as tmp:
            ward.build(ward.example("knight"), tmp)
            old = kit._pack_files(Path(tmp))
        new = {**old, **port.port(old, "26.3")}
        self.assertEqual(len(json.loads(new["assets/mck/equipment/wardrobe_chest.json"])["layers"]["humanoid"]), 2)
        codes = [ward.code(p, ward.look(top="robe", hat="bamboo", bottom="longskirt")) for p in ward.PARTS]
        draw = lambda files, first: self.gl.render_armour(files, codes, yaw=40, size=(110, 160), first=first)
        self.same([old], lambda f: draw(f, 0), "clothes")
        for first in (0, 1, 2):
            self.assertEqual(draw(new, first), draw(old, 0), first)

    def test_effects_and_skies_in_the_world(self):
        sets = self.sets("world_fx")
        for gid in ("circle", "portal", "shield"):
            self.same(sets, lambda f: self.gl.render_line(f, [(gid, (0xC0, 0x40, 0x20), 200)], size=(80, 80), face_on=(6, 6, 6)), gid)
        self.same(self.sets("sky_display"), lambda f: self.gl.render_line(f, [("sky_aurora", (255, 255, 255), 230)], camera=(0, 64, 0, 20, -20), size=(128, 72)), "sky_aurora", 0.005)      # stars at the edge of a pixel

    def test_letters_items_and_skies(self):
        gl, letter = self.gl, (8, 8, (bytes((255, 255, 255, 255)) * 5 + bytes(12)) * 8)
        sets = self.sets("text_effects")
        for effect in ("wave", "rainbow", "outline", "fire", "neon"):
            color = kit._rgb(kit.trigger("gold", effect))
            self.same(sets, lambda f: gl.render_line(f, [(letter, color, 255)], size=(120, 40), gui_scale=2), effect)
            self.same(sets, lambda f: gl.render_line(f, [(letter, color, 255)], size=(80, 80), face_on=(3, 1, 3)), effect + " in the world")
        sets = [pack(mc)[0] for mc in ("1.21.11", *NEW)]
        for effect in kit.ITEM_ALPHA:
            art = kit.stamp_item((16, 16, bytes((90, 140, 200, 255)) * 256), effect)
            self.same(sets, lambda f: gl.render_item(f, art, (120, 200, 250), size=(64, 64)), effect)
        for mood, number in kit.MOODS.items():
            self.same(sets, lambda f: gl.render_sky(f, 1152 + 16 * number, size=(160, 90)), mood)

    def test_screen_effects_come_in_and_leave(self):
        files, shot = pack("26.3")[0], (96, 54, b"".join(bytes((40 + x * 2, 90 + y, 150 - x, 255)) for y in range(54) for x in range(96)))
        for name in kit.SCREENS:
            full, begun = self.gl.render_screen(files, name, shot), self.gl.render_screen(files, name, shot, since=0.0)
            changed = lambda px: sum(abs(a - b) > 6 for a, b in zip(px, shot[2])) / len(px)
            self.assertGreater(changed(full), 0.08, name)
            self.assertLess(changed(begun), 0.02, f"{name} does not begin with the plain picture")
            self.assertLess(changed(self.gl.render_screen(files, name + "_out", shot, since=99.0)), 0.02, f"{name} does not end with the plain picture")


class DataPackTest(unittest.TestCase):
    def test_own_dimension_for_all_versions_in_one_data_pack(self):
        old, files = kit.dimension("orbit:nebula", "ember"), kit.dimension("orbit:nebula", "ember", mc="all")
        self.assertEqual({p: d for p, d in files.items() if not p.startswith("mck_") and p != "pack.mcmeta"}, {p: d for p, d in old.items() if p != "pack.mcmeta"})
        kind = json.loads(files["mck_26_3/data/orbit/dimension_type/nebula.json"])
        self.assertEqual(kind["default_clock"], "minecraft:overworld")
        self.assertEqual(kind["attributes"]["minecraft:visual/block_light_tint"], kit.MOOD_LIGHT["ember"][0])
        self.assertNotIn("minecraft:visual/has_sky_occluder", kind["attributes"])     # 26.4 only: 26.3 refuses a name it does not know, and then the server does not start
        self.assertIs(json.loads(files["mck_26_4/data/orbit/dimension_type/nebula.json"])["attributes"]["minecraft:visual/has_sky_occluder"], False)

    def test_screen_functions_take_the_way_of_their_version(self):
        files = kit.screens(Kit(pack("all")[1]))
        old, new = files["data/screen/function/cold/on.mcfunction"], files["mck_26_3/data/screen/function/cold/on.mcfunction"]
        self.assertIn("title @s title", old)
        self.assertIn("posteffect add @s mck:cold", new)
        self.assertNotIn("posteffect", old)
        self.assertNotIn("title", new)
        self.assertIn("posteffect remove @a[tag=screen.cold_out] mck:cold_out", files["mck_26_3/data/screen/function/cold/gone.mcfunction"])
        with self.assertRaisesRegex(KitError, "no screen effect"):
            Kit(pack("26.3")[1]).screen("moon")

    def test_a_pack_for_one_version_does_not_promise_the_other(self):
        with self.assertRaisesRegex(KitError, "not built for Minecraft 26.4.1"):
            Kit(pack("26.3")[1]).screen("cold", mc="26.4.1")
        with self.assertRaisesRegex(KitError, "no shaders for 26.2"):
            compose(["overlays"], mc="26.2")


if __name__ == "__main__":
    unittest.main()
