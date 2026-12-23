#!/usr/bin/env python3
"""The kit's core shaders for 26.3 and 26.4 out of the one source for 1.21.11, and the checks that the game itself makes, without the game.

  shader_port.py versions                              what is known, and whether the compiler was found
  shader_port.py check PACK --mc 26.3                  would this version accept the shaders of this resource pack? (folder or zip, also packs from elsewhere)
  shader_port.py check PACK --mc 26.4.1 --game CLIENT.jar    the same with the game's own files: every program of the game, with the pack on top
  shader_port.py show PACK core/entity.fsh --mc 26.3   one shader as the game compiles it, all includes written out

Since 26.3 the game compiles shaders with ShaderC, on every computer. What that changes, and what this file does about it:
  - #moj_import is #include; an included file has a guard and no #version
  - every input and output has a number; the vertex stage and the fragment stage meet by number, vertex inputs still by name
  - gl_VertexID is gl_VertexIndex; the fields of Globals and DynamicTransforms stand in another order
  - a program may only name uniform blocks and samplers that its variant has, used or not (data/core-shader-kit/pipelines.json)
  - the six text programs are one, items have a program of their own, sun and moon no longer know the fog
  - depth runs backwards: 0 is far away, 1 is at the eye (since 26.2)
  - "Improved Transparency" draws in three passes with other outputs
  - one vertex buffer holds draws of several kinds, so a quad may begin at any vertex number: gl_VertexIndex % 4 is no corner any more
The effects are translated from the files that 1.21.11 uses. Only the thin programs around them, which know the interface of the game, are
written a second time: data/core-shader-kit/26/core. core_shader_kit.py calls port() when a pack is built for these versions.
"""

from __future__ import annotations

import argparse
import ctypes as C
import ctypes.util
import json
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

import core_shader_kit as kit

DATA = kit.DATA / "26"
# number: what the shaders see as MCK_GAME. folder: overlay in a pack for several versions. formats: resource pack formats of that overlay.
GAMES = {"1.21.11": {"number": 12111, "folder": "mck_1_21_11", "formats": ([75, 0], 75)},
         "26.3": {"number": 2603, "folder": "mck_26_3", "formats": ([97, 0], 103)},
         "26.4.1": {"number": 2604, "folder": "mck_26_4", "formats": ([104, 0], 104)}}
OLD = "1.21.11"
# Programs that are other files now: new name -> the old ones it stands for. entity and lightmap keep their names and get another interface.
RENAMED = {"text": tuple(f"rendertype_text{a}{b}" for a in ("", "_intensity") for b in ("", "_see_through")), "item": ("rendertype_item_entity_translucent_cull",),
           "entity": ("entity",), "lightmap": ("lightmap",)}
OWN = {c.rpartition(".")[0].removeprefix("core/") for f in kit.FEATURES.values() for c in f["core"] if c.startswith("core/")}      # programs that this kit writes
GONE = {"position_tex": "sun and moon have no fog block any more, so they cannot see a mood"}
PASSES = ("text", "item", "entity")                                   # programs that "Improved Transparency" draws in several passes
# Numbers of the vertex inputs, as the game writes them in its own files. It finds an input by its name, so other numbers work too.
INPUTS = {"text": "Position Color UV0 UV2", "entity": "Position Color UV0 UV1 UV2 Normal", "item": "Position Color UV0 UV1 UV2 UV3 Normal"}

HEAD = "#version 330\n#extension GL_ARB_separate_shader_objects : require\n#define MCK_GAME %d\n"
DEPTH = """// Depth runs backwards since 26.2: 0 is far away, 1 is at the eye. MCK_FAR is just in front of the sky, MCK_NEAR just behind the glass.
#ifdef RENDERPEARL_DEPTH_IS_ZERO_TO_ONE
#define MCK_FAR 0.00001
#else
#define MCK_FAR -0.99999
#endif
#define MCK_NEAR 0.999
"""
FINISH = """#include <minecraft:oit.glsl>
#ifndef OIT_ALPHA_ONLY
layout(location = 0) out vec4 fragColor;
#endif
void mck_finish(vec4 color) {
#ifdef OIT_ALPHA_ONLY
    executeAlphaOnlyPhase(gl_FragCoord.z, color.a);
#else
#ifdef OIT_ACCUMULATE
    color = sampleColorForAccumulation(color);
#endif
    fragColor = color;
#endif
}"""
CORNER = """    // A vertex buffer holds draws of several kinds since 26.x, so the number of a vertex says nothing about its corner. But the game moves the
    // edges of every letter inwards by a hundredth of a pixel of its 256 x 256 sheet: that tells left from right and top from bottom.
    vec2 edge = fract(UV0 * 256.0);
    mck_letter = all(lessThan(abs(abs(edge - 0.5) - 0.49), vec2(0.004)));
    mck_corner = !mck_letter ? gl_VertexID % 4 : edge.x < 0.5 ? (edge.y < 0.5 ? 0 : 1) : edge.y < 0.5 ? 3 : 2;
"""
FOG_IF_ANY = ("#moj_import <minecraft:fog.glsl>\n", "#ifndef MCK_SEE_THROUGH\n#moj_import <minecraft:fog.glsl>\n#endif\n")
# Places in the shared source that mean something else in the new game: file, old text, new text. Each must be found, or the source has moved on.
PATCHES = {
    "text_vertex.glsl": [FOG_IF_ANY, ("int mck_corner = 0; ", "bool mck_letter = true;      // false: a picture inside a text, such as the head of a player\nint mck_corner = 0; "),
                         ("    mck_corner = gl_VertexID % 4;\n", CORNER), ("    mck_uv_b = mck_corner == 2 ? vec3(UV0, 1.0) : vec3(0.0);\n", "    mck_uv_b = mck_corner == 2 ? vec3(UV0, 1.0) : vec3(0.0);\n    if (!mck_letter) { mck_uv_a = vec3(0.0, 0.0, 1.0); mck_uv_b = vec3(1.0); }\n")],
    "text_effects_vertex.glsl": [("    int letter = gl_VertexID / 4;\n", "    if (!mck_letter) return;                               // stands still, but keeps its colour\n    int letter = (gl_VertexID - mck_corner) / 4;           // the same for all four corners\n")],
    # Worn clothes: at the seam of two boxes only the corner told which box a vertex belongs to. Now every layer of the armour draws one box, see clothes().
    "entity_wardrobe_boxes.glsl": [("int mck_ward_cube(", "int mck_ward_box(int part, int layer) { return part == 0 ? layer - 1 : part == 1 ? layer + 1 : part == 2 && layer == 2 ? 2 : 4; }\nint mck_ward_cube(")],
    "entity_wardrobe_vertex.glsl": [("textureSize(Sampler0, 0) != ivec2(256, 240)", "textureSize(Sampler0, 0) != ivec2(480, 240)"), ("    int part = int(round(texelFetch(Sampler0, ivec2(1, 0), 0).r * 255.0));\n", "    ivec2 told = ivec2(round(texelFetch(Sampler0, ivec2(1, 0), 0).rg * 255.0));\n    int part = told.x;\n"),
                                    ("ivec4(code, part + 1)", "ivec4(code, part + 1 + 8 * told.y)"),
                                    ("    // Corners 0 and 3 of a quad are its right edge in the texture. A step to the inside tells the box when two boxes touch in the texture.\n", ""),
                                    ("int corner = gl_VertexID % 4, cube = mck_ward_cube(part, px.x + (corner == 0 || corner == 3 ? -1.0 : 1.0));", "int cube = told.y > 0 ? mck_ward_box(part, told.y) : mck_ward_cube(part, px.x - 0.5);")],
    "entity_wardrobe_fragment.glsl": [("int part = mck_ward.a - 1, cube = mck_ward_cube(part, px.x);", "int part = (mck_ward.a & 7) - 1, layer = mck_ward.a >> 3, cube = mck_ward_cube(part, px.x);\n    if (layer > 0 && cube != mck_ward_box(part, layer)) return vec4(0.0);")],
    "text_fragment.glsl": [FOG_IF_ANY],
    "base.glsl": [("const float MCK_TAU", DEPTH + "const float MCK_TAU")],
    "sky_display_vertex.glsl": [("vec4(at, 0.99999, 1.0);      // just in front of the far plane", "vec4(at, MCK_FAR, 1.0);"),
                                ("* vec4(at, 1.0, 1.0);", "* vec4(at, MCK_NEAR, 1.0);")],
    "waypoint_vertex.glsl": [("/ half_, -0.999, 1.0);", "/ half_, MCK_NEAR, 1.0);")],
    # The screen has no light table any more. The server may send the daylight as the colour of the map; white is day.
    "map_vertex.glsl": [("#ifndef MCK_SEE_THROUGH\n        mck_tint.rgb = mix(vec3(1.0), min(texelFetch(Sampler2, ivec2(0, 15), 0).rgb * 1.15 + 0.1, 1.0), world ? 0.35 : 0.75);   // daylight now\n#endif\n",
                         "        mck_tint.rgb = mix(vec3(1.0), min(Color.rgb * 1.15 + 0.1, 1.0), world ? 0.35 : 0.75);   // daylight, sent by the server\n")],
    # Terrain in 26.4 mixes the fog itself instead of calling apply_fog, so the colour is exchanged where everybody reads it.
    "fog.glsl": [("float linear_fog_value(", "vec4 mck_fog_now() {\n    int mood = int(mck_mood_code());\n    return mood > 0 ? vec4(mck_mood_fog(mood), FogColor.a) : FogColor;\n}\n#define FogColor mck_fog_now()\n\nfloat linear_fog_value("),
                 ("    int mood = int(mck_mood_code());\n    vec3 target = mood > 0 ? mck_mood_fog(mood) : fog.rgb;\n", "    vec3 target = fog.rgb;\n")],
}
# Which variant of the text program can meet which kind of glyph. A driver needs time with the square of what it finds in one program: with every feature
# in every variant Mesa took two minutes at each start of 26.3, with this table eight seconds. TrueType letters never carry a kit glyph.
ONLY_SCREEN = {kit.KINDS[k] for k in ("overlay", "map", "pin", "sheet", "coords", "doll")}
ONLY_WORLD = {kit.KINDS[k] for k in ("world", "sky", "waypoint", "beam")}
NEVER_BEHIND = {kit.KINDS[k] for k in ("sky", "waypoint", "beam")}      # find their own depth, so no display with them is ever sent as "seen through walls"
_KIND = re.compile(r"^    if \(mck_fx\.z == (\d+)\) return ([^;]+);\n", re.M)
_DECLARE = re.compile(r"^([ \t]*)((?:flat |noperspective |centroid )?)(in|out) (\w+) (\w+)\s*;(.*)$", re.M)
_NUMBERED = re.compile(r"^[ \t]*layout\s*\(\s*location\s*=\s*\d+\s*\)\s*(?:flat |noperspective |centroid )?(?:in|out)\s", re.M)
_ANY_IMPORT = re.compile(r"^[ \t]*#(?:moj_import|include)\s+<([a-z0-9_.-]+):([^>]+)>", re.M)
_SHADER = re.compile(r"assets/[^/]+/shaders/.+\.(?:vsh|fsh|glsl)")


class Unavailable(kit.KitError):
    """No ShaderC on this computer."""


def is_shader(path: str) -> bool:
    return bool(_SHADER.fullmatch(path))


# ---------------------------------------------------------------- translate

def _reach(files: dict[str, str], path: str, seen=None) -> list[str]:
    """The file and everything it includes that is in the pack, in the order of the text."""
    seen = [] if seen is None else seen
    if path in seen or path not in files:
        return seen
    seen.append(path)
    for ns, name in _ANY_IMPORT.findall(files[path]):
        _reach(files, f"assets/{ns}/shaders/include/{name}", seen)
    return seen


def _by_variant(text: str) -> str:
    """The generated list of glyph kinds, each behind the switch of the variants that can draw it (see core/text.fsh)."""
    def swap(m):
        kind, call = int(m[1]), m[2]
        line = lambda c: f"    if (mck_fx.z == {kind}) return {c};\n"
        choice = re.fullmatch(r"mck_place\.x > 0 \? (\S+) : (\S+)", call)      # one number for a marker on the map and an arrow on the ground
        if choice:
            return f"#if defined(MCK_ONLY_SCREEN) || defined(MCK_NO_LIGHT)\n{line(choice[1])}#elif defined(MCK_ONLY_WORLD)\n{line(choice[2])}#else\n{line(call)}#endif\n"
        other = "#ifndef MCK_ONLY_WORLD" if kind in ONLY_SCREEN else "#ifndef MCK_NO_LIGHT" if kind in NEVER_BEHIND else "#ifndef MCK_ONLY_SCREEN" if kind in ONLY_WORLD else ""
        return f"{other}\n{line(call)}#endif\n" if other else line(call)
    head, start, rest = text.partition("vec4 mck_kind_color() {\n")
    body, end, tail = rest.partition("    return vec4(0.0);\n")
    if not end:
        raise kit.KitError("the list of glyph kinds has another form; shader_port._by_variant must follow it")
    return head + start + "#ifndef MCK_INTENSITY\n" + _KIND.sub(swap, body) + "#endif\n" + end + tail


def _numbers(files: dict[str, str]) -> dict[str, dict]:
    """{file: {(in or out, name): number}} for every declaration. Both stages of a program share the numbers of what one hands to the other."""
    table: dict[str, dict] = {}

    def give(path, key, number):
        if table.setdefault(path, {}).setdefault(key, number) != number:
            raise kit.KitError(f"{path}: {key[1]} would need two numbers, because two programs include this file with different neighbours")
    core = kit.CORE + "core/"
    for name in sorted({p[len(core):-4] for p in files if p.startswith(core)}):
        stage = {end: [(p, d, n) for p in _reach(files, f"{core}{name}.{end}") for _, _, d, _, n, _ in _DECLARE.findall(files[p])] for end in ("vsh", "fsh")}
        order = INPUTS.get(name, "").split()
        order += [n for _, d, n in dict.fromkeys(stage["vsh"]) if d == "in" and n not in order]
        between = list(dict.fromkeys([n for _, d, n in stage["vsh"] if d == "out"] + [n for _, d, n in stage["fsh"] if d == "in"]))
        results = list(dict.fromkeys(n for _, d, n in stage["fsh"] if d == "out"))
        if len(between) > 15:
            raise kit.KitError(f"core/{name} hands {len(between)} values from the vertex to the fragment stage; 15 is what every graphics card can do")
        for end, d, names in (("vsh", "in", order), ("vsh", "out", between), ("fsh", "in", between), ("fsh", "out", results)):
            for path, direction, n in stage[end]:
                if direction == d:
                    give(path, (d, n), names.index(n))
    return table


def _translate(path: str, text: str, numbers: dict, number: int) -> str:
    """One file in the new dialect."""
    core = "/shaders/include/" not in path
    text = re.sub(r"^#version[^\n]*\n", "", text, count=1)
    text = re.sub(r"^([ \t]*)#moj_import(\s+<)", r"\1#include\2", text, flags=re.M)
    text = text.replace("gl_VertexID", "gl_VertexIndex").replace("gl_InstanceID", "gl_InstanceIndex")
    if "texelFetch(Sampler2, UV2 / 16, 0)" in text:                     # on the screen the light table is one white pixel: ask as the game asks
        text = "#include <minecraft:sample_lightmap.glsl>\n" + text.replace("texelFetch(Sampler2, UV2 / 16, 0)", "sample_lightmap(Sampler2, UV2)")
    text = re.sub(r"(layout\(std140\) uniform DynamicTransforms \{\n)(\s*)[^}]*\}", r"\1\2mat4 ModelViewMat;\n\2mat4 TextureMat;\n\2vec4 ColorModulator;\n\2vec3 ModelOffset;\n}", text)
    text = _DECLARE.sub(lambda m: f"{m[1]}layout(location = {numbers[m[3], m[5]]}) {m[2]}{m[3]} {m[4]} {m[5]};{m[6]}" if (m[3], m[5]) in numbers else m[0], text)
    if core:
        return HEAD % number + text
    guard = "MCK_" + re.sub(r"\W", "_", path.split("/", 1)[1].replace("shaders/include/", "")).upper()
    return f"#ifndef {guard}\n#define {guard}\n{text.rstrip()}\n#endif\n"


def left_out(files: dict[str, bytes]) -> list[str]:
    """Programs of the game that somebody else replaced in this pack, such as core/terrain of a scenery module. Nobody can translate them blindly: the game has
    rebuilt them, and a half right one switches off every pack of the player. port() leaves them out; tell the owner what will be missing."""
    core = kit.CORE + "core/"
    return sorted({"core/" + p[len(core):-4] for p in files if p.startswith(core) and p.endswith((".vsh", ".fsh")) and p[len(core):-4] not in OWN})


# Packs built before the wardrobe existed do not have these two, but the program for armour asks for them.
EMPTY_HOOKS = {"entity_hooks_vertex.glsl": "void mck_entity_hook() { }\n", "entity_hooks_fragment.glsl": "vec4 mck_entity_hook_color() { return vec4(0.0); }\n"}


CLOTHES = re.compile(rf"assets/{kit.NS}/textures/entity/equipment/(humanoid(?:_leggings)?)/wardrobe_(head|chest|legs|feet)\.png")


def clothes(files: dict[str, bytes]) -> dict[str, bytes]:
    """The worn clothes of wardrobe_kit.py with one layer of armour for every box (head and hat, body and sleeves, legs and waist), because the shader can
    no longer see from the number of a vertex to which of two boxes it belongs. The second pixel of a sheet says which layer it is."""
    out = {}
    for path, body in files.items():
        found = CLOTHES.fullmatch(path)
        if not found:
            continue
        width, height, pixels = kit.read_png(body)
        wide = 2 * height                                               # twice as wide as high, like every sheet of armour; the rest stays empty
        pixels = b"".join(bytes(pixels[y * width * 4:(y + 1) * width * 4]) + bytes((wide - width) * 4) for y in range(height))
        layers = []
        for layer in (1, 2) if found[2] != "feet" else (1,):
            own, name = bytearray(pixels), f"wardrobe_{found[2]}" + ("_2" if layer == 2 else "")
            own[5] = layer
            out[f"assets/{kit.NS}/textures/entity/equipment/{found[1]}/{name}.png"] = kit.write_png(wide, height, bytes(own))
            layers.append({"texture": f"{kit.NS}:{name}", "dyeable": {"color_when_undyed": 0}})
        out[f"assets/{kit.NS}/equipment/wardrobe_{found[2]}.json"] = (json.dumps({"layers": {found[1]: layers}}) + "\n").encode()
    return out


def port(files: dict[str, bytes], mc: str) -> dict[str, bytes]:
    """The shader files of a finished 1.21.11 set as mc wants them, {path: bytes}. Whatever is no shader is not returned, except the list of the kit
    (core-shader-kit.json, if it is among the files), which then names the new version, the screen effects that it asks for, and the clothes of a
    wardrobe with their layers. See left_out() and clothes()."""
    number, core = GAMES[mc]["number"], kit.CORE + "core/"
    foreign = {f"{kit.CORE}{name}{end}" for name in left_out(files) for end in (".vsh", ".fsh")}
    texts = {p: d.decode("utf-8") for p, d in files.items() if is_shader(p) and p not in foreign}
    manifest, later = json.loads(files[kit.MANIFEST]) if kit.MANIFEST in files else None, {}
    if manifest:
        later = {p: d if isinstance(d, bytes) else d.encode() for p, d in kit.screen_files(manifest, files).items()}
        texts.update({p: d.decode() for p, d in later.items() if is_shader(p) and d.startswith(b"#version 330\n") and "/include/" in p and p not in texts})
    for name in GONE:
        for end in (".vsh", ".fsh"):
            texts.pop(core + name + end, None)
    for new, old in RENAMED.items():
        for end in (".vsh", ".fsh"):
            if any([texts.pop(core + o + end, None) is not None for o in old]):
                texts[core + new + end] = (DATA / "core" / (new + end)).read_text(encoding="utf-8")
    if core + "entity.vsh" in texts:
        for name, text in EMPTY_HOOKS.items():
            texts.setdefault(kit.INCLUDE + name, "#version 330\n" + text)
    for path, text in texts.items():                                    # one name that is not there, and the game switches off every pack
        lost = [n for space, n in _ANY_IMPORT.findall(text) if space == kit.NS and kit.INCLUDE + n not in texts]
        if lost:
            raise kit.KitError(f"{path} needs {lost[0]}, and this pack does not have it. Build the pack again with core_shader_kit.py")
    for path, text in texts.items():
        name = path.rsplit("/", 1)[1]
        if name in PATCHES and (f"/{kit.NS}/" in path or path == kit.CORE + "include/fog.glsl"):
            for old, new in PATCHES[name]:
                if old not in text:
                    raise kit.KitError(f"{name} has changed; shader_port.PATCHES still looks for {old.strip().splitlines()[0]!r}")
                text = text.replace(old, new)
            texts[path] = text
    kinds = kit.INCLUDE + "text_features_fragment.glsl"
    if kinds in texts:
        texts[kinds] = _by_variant(texts[kinds])
    for path in {p for name in PASSES for p in _reach(texts, f"{core}{name}.fsh")}:
        if "out vec4 fragColor;" in texts[path]:                        # the last step differs from pass to pass
            texts[path] = re.sub(r"\bfragColor = ([^;]*);", r"mck_finish(\1);", texts[path]).replace("out vec4 fragColor;", "@FINISH@")
    numbers = _numbers(texts)
    out = {p: _translate(p, t, numbers.get(p, {}), number).replace("@FINISH@", FINISH).encode() for p, t in texts.items()}
    out.update({p: d for p, d in later.items() if p not in out})
    if kit.INCLUDE + "entity_wardrobe_vertex.glsl" in texts:
        out.update(clothes(files))
    if manifest:
        manifest.update(minecraft=mc, files=sorted({*(p for p in manifest["files"] if not is_shader(p)), *out}))
        out[kit.MANIFEST] = (json.dumps(manifest, indent=1) + "\n").encode()
    return out


# ---------------------------------------------------------------- a pack as one version sees it

def view(files: dict[str, bytes], mc: str) -> dict[str, bytes]:
    """The files that this version finds in a pack: the overlay folders of its format laid over the rest."""
    try:
        overlays = json.loads(files.get("pack.mcmeta", b"{}")).get("overlays", {}).get("entries", [])
    except ValueError:
        overlays = []
    fmt = tuple(kit.VERSIONS[mc]["resource_pack"])
    folders = [e["directory"] for e in overlays if isinstance(e, dict) and e.get("directory") and _fits(e, fmt)]
    others = {str(e.get("directory")) for e in overlays if isinstance(e, dict)}
    out = {p: d for p, d in files.items() if p.split("/", 1)[0] not in others}
    for folder in folders:
        out.update({p[len(folder) + 1:]: d for p, d in files.items() if p.startswith(folder + "/")})
    return out


def _fits(entry: dict, fmt: tuple) -> bool:
    """Is this pack format within min_format and max_format (or the older `formats`) of an overlay?"""
    pair = lambda v, minor: (v, minor) if isinstance(v, int) else (int(v[0]), int(v[1]) if len(v) > 1 else minor)
    if "min_format" in entry and "max_format" in entry:
        return pair(entry["min_format"], 0) <= fmt <= pair(entry["max_format"], 1 << 30)
    old = entry.get("formats")
    if isinstance(old, dict):
        old = [old.get("min_inclusive", 0), old.get("max_inclusive", 0)]
    return bool(old) and (fmt[0] == old if isinstance(old, int) else old[0] <= fmt[0] <= old[-1])


def programs(mc: str) -> dict[str, dict]:
    """{name: {"vertex", "fragment", "inputs": {name: type}, "variants": [(defines, uniform blocks and samplers, inputs)]}} of a version."""
    out = {}
    for name, entry in json.loads((kit.DATA / "pipelines.json").read_text(encoding="utf-8"))[mc].items():
        inputs = dict(i.split(":") for i in entry["inputs"].split())
        rows = []
        for row in entry["variants"]:
            defines, has, lacks = (part.split() for part in row.split("|"))
            rows.append((tuple(d.replace("=", " ") for d in defines), {h.rstrip("*") for h in has}, {n: t for n, t in inputs.items() if n not in lacks}))
        vertex, _, fragment = name.partition("+")
        out[name] = {"vertex": vertex, "fragment": fragment or vertex, "inputs": inputs, "variants": rows}
    return out


def outdated(files: dict[str, bytes], mc: str) -> list[str]:
    """What this version would refuse in the core shaders of any pack because they were written for another one, in words for the owner."""
    seen, new, core = view(files, mc), mc != OLD, kit.CORE + "core/"
    known = {f"{core}{p[k]}{end}" for p in programs(mc).values() for k, end in (("vertex", ".vsh"), ("fragment", ".fsh"))} if new else None
    texts = {p: d.decode("utf-8", "replace") for p, d in seen.items() if is_shader(p)}
    loaded = [p for p in texts if p.startswith(core) and (known is None or p in known)] + [p for p in texts if p.startswith(kit.CORE + "include/")]
    wrong, idle = {}, sorted({p[len(core):-4] for p in texts if p.startswith(core) and known is not None and p not in known})
    for top in loaded:
        for path in _reach(texts, top):
            code = re.sub(r"//[^\n]*", "", texts[path])
            if new:
                signs = [w for w, hit in (("#moj_import", "#moj_import" in code), ("gl_VertexID", re.search(r"\bgl_VertexID\b", code)),
                                          ("inputs without numbers", _DECLARE.search(code) and not _NUMBERED.search(code))) if hit]
            else:
                signs = [w for w, hit in (("#include", re.search(r"^[ \t]*#include\s*<", code, re.M)), ("gl_VertexIndex", re.search(r"\bgl_VertexIndex\b", code))) if hit]
            if signs:
                wrong[path] = signs
    out = []
    if wrong:
        first, signs = next(iter(sorted(wrong.items(), key=lambda e: "/core/" not in e[0])))
        more = f" and {len(wrong) - 1} more shader file{'s' if len(wrong) > 2 else ''}" if len(wrong) > 1 else ""
        why = ("since 26.3 the game compiles shaders with another compiler (ShaderC), which refuses this older language" if new
               else "1.21.11 does not know the shader language of 26.3 and later")
        out.append(f"{first}{more}: written for {'1.21.11 or older' if new else '26.3 or later'} ({', '.join(signs)}). Do not send this pack to Minecraft {mc}: {why}. "
                   "One refused file makes the game switch off ALL resource packs of the player, so menus, letters, weapons and sounds go too. "
                   f"Build it again for this version (core_shader_kit.py build ... --mc {mc}, or --mc all for one pack that fits every version), or leave the shader files out")
    if idle and not wrong:
        out.append(f"core/{', core/'.join(idle)}: Minecraft {mc} has no program of this name. Nothing breaks, but the effect of these files is missing there")
    return out


# ---------------------------------------------------------------- one source text, as the compiler gets it

def flatten(files: dict[str, bytes], path: str, game: dict[str, bytes] | None = None, once=False) -> str:
    """A shader with all includes written out. files: the pack as the version sees it. game: the game's own files; without them the stand-ins of the kit are used.
    once: every file at its first place only, for reading and for tools that do not know #ifndef."""
    done = set()

    def read(at, above):
        text = (files.get(at) or (game or {}).get(at) or b"").decode("utf-8")

        def swap(m):
            inner = f"assets/{m[1]}/shaders/include/{m[2]}"
            stub = DATA / "stubs" / m[2]
            if inner in above:
                raise kit.KitError(f"{inner} includes itself")
            if once and inner in done:
                return ""
            done.add(inner)
            if inner in files or game and inner in game:
                body = re.sub(r"^#version[^\n]*\n", "", read(inner, (*above, inner)), flags=re.M)
            elif m[1] == "minecraft" and not game and stub.is_file():
                body = stub.read_text(encoding="utf-8")
            else:
                raise kit.KitError(f"{path} includes <{m[1]}:{m[2]}>, which is " + ("neither in the pack nor in the game" if game else "not in the pack; if it belongs to the game, check with --game CLIENT.jar"))
            seen = "MCK_SEEN_" + re.sub(r"\W", "_", f"{m[1]}_{m[2]}").upper()       # a guard around every place, because the first one may lie behind an #if that is off
            return f"#ifndef {seen}\n#define {seen}\n{body.rstrip()}\n#endif"
        return re.sub(r"^[ \t]*#include\s+<([a-z0-9_.-]+):([^>]+)>[ \t]*$", swap, text, flags=re.M)
    if path not in files and not (game and path in game):
        raise kit.KitError(f"{path} is not there")
    return read(path, (path,))


def with_defines(source: str, defines) -> str:
    first, _, rest = source.partition("\n")
    return first + "\n" + "".join(f"#define {d}\n" for d in defines) + rest


# ---------------------------------------------------------------- ShaderC

def _own_libraries() -> list[Path]:
    """Folders in which a Minecraft client keeps its libraries."""
    from mckit_project import cache
    home = Path.home()
    return [Path(p) for p in (os.environ.get("MCK_LIBRARIES", ""), Path(os.environ.get("APPDATA", home / "AppData/Roaming")) / ".minecraft/libraries", home / ".minecraft/libraries",
                              home / "Library/Application Support/minecraft/libraries", cache() / "ai-client/libraries") if str(p)]


def find_compiler() -> str:
    """Path or name of the ShaderC library: MCK_SHADERC, the system's (Ubuntu: libshaderc1), or the one every client from 26.3 on brings along."""
    if os.environ.get("MCK_SHADERC"):
        return os.environ["MCK_SHADERC"]
    for name in ("shaderc_shared", "shaderc"):
        found = ctypes.util.find_library(name)
        if found:
            return found
    ending, inside = {"win32": ("natives-windows.jar", "shaderc.dll"), "darwin": ("natives-macos*.jar", "libshaderc.dylib")}.get(sys.platform, ("natives-linux.jar", "libshaderc.so"))
    for folder in _own_libraries():
        for jar in sorted((folder / "org/lwjgl/lwjgl-shaderc").glob(f"*/*{ending}"), reverse=True) if folder.is_dir() else []:
            with zipfile.ZipFile(jar) as z:
                for name in (n for n in z.namelist() if n.endswith("/" + inside)):
                    target = Path(tempfile.gettempdir()) / f"mckit-{jar.stem}-{inside}"
                    if not target.is_file() or target.stat().st_size != z.getinfo(name).file_size:
                        target.write_bytes(z.read(name))
                    return str(target)
    raise Unavailable("ShaderC is not on this computer, so nothing was compiled. Ubuntu and Debian: apt install libshaderc1. Elsewhere start a Minecraft client of 26.3 or later once, its library is used then")


class Compiler:
    """ShaderC with the options of the game: Vulkan 1.2 rules, bindings by itself, names kept."""

    def __init__(self):
        try:
            lib = C.CDLL(find_compiler())
        except OSError as e:
            raise Unavailable(f"ShaderC could not be loaded: {e}") from None
        pointer = C.c_void_p
        for name, result, args in (
                ("shaderc_compiler_initialize", pointer, []), ("shaderc_compile_options_initialize", pointer, []), ("shaderc_compile_options_release", None, [pointer]),
                ("shaderc_compile_options_set_target_env", None, [pointer, C.c_int, C.c_uint32]), ("shaderc_compile_options_set_auto_bind_uniforms", None, [pointer, C.c_bool]),
                ("shaderc_compile_options_set_generate_debug_info", None, [pointer]), ("shaderc_compile_options_set_optimization_level", None, [pointer, C.c_int]),
                ("shaderc_compile_into_spv", pointer, [pointer, C.c_char_p, C.c_size_t, C.c_int, C.c_char_p, C.c_char_p, pointer]),
                ("shaderc_result_get_compilation_status", C.c_int, [pointer]), ("shaderc_result_get_error_message", C.c_char_p, [pointer]),
                ("shaderc_result_get_length", C.c_size_t, [pointer]), ("shaderc_result_get_bytes", pointer, [pointer]), ("shaderc_result_release", None, [pointer])):
            f = getattr(lib, name)
            f.restype, f.argtypes = result, args
        self.lib, self.compiler, self.done = lib, lib.shaderc_compiler_initialize(), {}

    def __call__(self, source: str, stage: str, name="shader") -> "Module":
        """Compiled module, or KitError with the compiler's first messages."""
        key = (source, stage)
        if key not in self.done:
            lib, text = self.lib, source.encode()
            options = lib.shaderc_compile_options_initialize()
            lib.shaderc_compile_options_set_target_env(options, 0, 1 << 22 | 2 << 12)
            lib.shaderc_compile_options_set_auto_bind_uniforms(options, True)
            lib.shaderc_compile_options_set_generate_debug_info(options)
            lib.shaderc_compile_options_set_optimization_level(options, 0)
            result = lib.shaderc_compile_into_spv(self.compiler, text, len(text), 0 if stage == "vsh" else 1, name.encode(), b"main", options)
            if lib.shaderc_result_get_compilation_status(result) == 0:
                self.done[key] = Module(C.string_at(lib.shaderc_result_get_bytes(result), lib.shaderc_result_get_length(result)))
            else:
                self.done[key] = kit.KitError(_nearby(lib.shaderc_result_get_error_message(result).decode(errors="replace"), source))
            lib.shaderc_result_release(result)
            lib.shaderc_compile_options_release(options)
        if isinstance(self.done[key], kit.KitError):
            raise self.done[key]
        return self.done[key]


def _nearby(message: str, source: str) -> str:
    """The first three messages with the line of the source they mean, because after writing out the includes the numbers mean nothing."""
    out, lines = [], source.split("\n")
    for row in [r for r in message.strip().split("\n") if "error" in r][:3] or message.strip().split("\n")[:1]:
        at = re.search(r":(\d+): error: (.*)", row)
        out.append(f"{at[2]}, at: {lines[int(at[1]) - 1].strip()}" if at and 0 < int(at[1]) <= len(lines) else row)
    return "; ".join(out)


class Module:
    """What the game reads out of a compiled shader: inputs and outputs with number and type, and every uniform block and sampler it names."""

    def __init__(self, raw: bytes):
        words = memoryview(raw).cast("I")
        names, types, places, flat, builtin, variables, at = {}, {}, {}, set(), set(), [], 5
        while at < len(words):
            size, op = words[at] >> 16, words[at] & 0xFFFF
            a = words[at + 1:at + size]
            if op == 5:                                                  # OpName
                names[a[0]] = bytes(a[1:]).split(b"\0", 1)[0].decode()
            elif op == 71:                                               # OpDecorate: 30 location, 14 flat, 11 built in
                if a[1] == 30:
                    places[a[0]] = a[2]
                elif a[1] == 14:
                    flat.add(a[0])
                elif a[1] == 11:
                    builtin.add(a[0])
            elif op == 72 and a[2] == 11:                                # OpMemberDecorate built in: gl_PerVertex
                builtin.add(a[0])
            elif op in (19, 20):
                types[a[0]] = ("void" if op == 19 else "bool", 1)
            elif op == 21:
                types[a[0]] = ("int" if a[2] else "uint", 1)
            elif op == 22:
                types[a[0]] = ("float", 1)
            elif op == 23:
                types[a[0]] = (types[a[1]][0], a[2])
            elif op == 28:                                               # array: as its element
                types[a[0]] = types.get(a[1], ("array", 0))
            elif op in (25, 27, 30):                                     # image, sampled image, struct
                types[a[0]] = ("image" if op != 30 else "block", a[0])
            elif op == 32:
                types[a[0]] = ("pointer", a[2])
            elif op == 59:
                variables.append((a[1], a[2], types[a[0]][1]))
            at += size
        self.inputs, self.outputs, self.uniforms = {}, {}, set()
        for ident, storage, kind in variables:
            if ident in builtin or kind in builtin:
                continue
            if storage in (1, 3):
                base, n = types[kind]
                (self.inputs if storage == 1 else self.outputs)[names.get(ident, "?")] = (places.get(ident, -1), base, n, ident in flat)
            elif storage in (0, 2):
                self.uniforms.add(names.get(kind) if storage == 2 else names.get(ident))


_compiler: Compiler | None = None


def compiler() -> Compiler:
    global _compiler
    _compiler = _compiler or Compiler()
    return _compiler


_SHAPE = {"float": ("float", 1), "int": ("int", 1), "uint": ("uint", 1), **{f"{p}vec{n}": (b, n) for p, b in (("", "float"), ("i", "int"), ("u", "uint")) for n in (2, 3, 4)}}


def judge(vertex: Module, fragment: Module, has: set[str], sent: dict[str, str], own=("vertex stage", "fragment stage")) -> list[str]:
    """The rules by which the game joins two compiled stages to a program. An empty list means it would accept them."""
    out, numbers = [], {}
    for name, (place, base, n, _) in vertex.inputs.items():
        if place in numbers:
            out.append(f"{own[0]}: the inputs {numbers[place]} and {name} have the same number {place}")
        numbers[place] = name
        if name not in sent:
            out.append(f"{own[0]}: this program is sent no {name}; it gets {', '.join(sent) or 'nothing'}")
        elif _SHAPE[sent[name]][0] != base or _SHAPE[sent[name]][1] < n:
            out.append(f"{own[0]}: the input {name} is sent as {sent[name]}, the shader reads {base} x {n}")
    given = {place: (name, base, n, flat) for name, (place, base, n, flat) in vertex.outputs.items()}
    for name, (place, base, n, flat) in fragment.inputs.items():
        if place not in given:
            out.append(f"{own[1]}: reads {name} at number {place}, the vertex stage writes nothing there")
        elif given[place][1:] != (base, n, flat):
            out.append(f"{own[1]}: reads {name} at number {place} as {'flat ' if flat else ''}{base} x {n}, the vertex stage sends {given[place][0]}, {'flat ' if given[place][3] else ''}{given[place][1]} x {given[place][2]}")
    for stage, module in zip(own, (vertex, fragment)):
        for name in sorted(module.uniforms - has):
            out.append(f"{stage}: names {name}, which this variant does not have (used or not, the game refuses it); put it behind #ifdef. There are {', '.join(sorted(has))}")
    return out


def check(files: dict[str, bytes], mc: str, game: dict[str, bytes] | None = None, only=None) -> list[str]:
    """Compile every program of the pack in every variant of this version and join the stages as the game does. game: the files of a client; then
    all programs of the game are tried with the pack on top, because a replaced include reaches far. only: names of programs."""
    seen, run, problems = view(files, mc), compiler(), []
    core = kit.CORE + "core/"
    mine = {p[len(core):-4] for p in seen if p.startswith(core)}
    for name, p in programs(mc).items():
        stages = {"vsh": f"{core}{p['vertex']}.vsh", "fsh": f"{core}{p['fragment']}.fsh"}
        if only is not None and name not in only or not game and not {p["vertex"], p["fragment"]} & mine:
            continue
        try:
            source = {}
            for end, path in stages.items():
                if path in seen or game:
                    source[end] = flatten(seen, path, game)
                elif end == "vsh" and p["vertex"].startswith("screen"):
                    source[end] = "#version 330\n#extension GL_ARB_separate_shader_objects : require\nlayout(location = 0) out vec2 texCoord;\nvoid main() { texCoord = vec2((gl_VertexIndex << 1) & 2, gl_VertexIndex & 2); gl_Position = vec4(texCoord * 2.0 - 1.0, 0.0, 1.0); }\n"
                else:
                    raise kit.KitError(f"only one of its two stages is in the pack, {path.rsplit('/', 1)[1]} is missing. The numbers of the game's own file are not known here, so bring both")
        except kit.KitError as e:
            problems.append(f"{mc}, core/{name}: {e}")
            continue
        for defines, has, sent in p["variants"]:
            for zero in (("RENDERPEARL_DEPTH_IS_ZERO_TO_ONE",), ()) if any("RENDERPEARL" in s for s in source.values()) and not defines else (("RENDERPEARL_DEPTH_IS_ZERO_TO_ONE",),):
                try:
                    pair = [run(with_defines(source[end], (*zero, *defines)), end, f"{name}.{end}") for end in ("vsh", "fsh")]
                    found = judge(*pair, has, sent, (f"{p['vertex']}.vsh", f"{p['fragment']}.fsh"))
                except kit.KitError as e:
                    found = [str(e)]
                problems += [f"{mc}, core/{name} ({' '.join(defines) or 'plain'}): {m}" for m in found]
    return list(dict.fromkeys(problems)) + check_screens(files, mc, game)


def check_screens(files: dict[str, bytes], mc: str, game: dict[str, bytes] | None = None) -> list[str]:
    """The same for screen effects (assets/*/post_effect/*.json): every pass compiles and names only what its JSON gives it."""
    seen, problems = view(files, mc), []
    for path in sorted(p for p in seen if re.fullmatch(r"assets/[^/]+/post_effect/.+\.json", p)):
        try:
            chain = json.loads(seen[path])
            targets = {_full(t) for t in chain.get("targets", {})}
            for i, step in enumerate(chain["passes"]):
                where, stages = f"{mc}, {path} step {i + 1}", {}
                for end, key in (("vsh", "vertex_shader"), ("fsh", "fragment_shader")):
                    ns, _, name = _full(step[key]).partition(":")
                    stages[end] = flatten(seen, f"assets/{ns}/shaders/{name}.{end}", game)
                for t in [step["output"], *(q["target"] for q in step.get("inputs", []) if "target" in q)]:
                    if _full(t) not in targets | {"minecraft:main"}:
                        problems.append(f"{where}: {t} is not among its targets; from outside only minecraft:main may be used")
                for q in step.get("inputs", []):
                    if "location" in q:
                        ns, _, name = _full(q["location"]).partition(":")
                        if f"assets/{ns}/textures/effect/{name}.png" not in seen and ns != "minecraft":
                            problems.append(f"{where}: the picture assets/{ns}/textures/effect/{name}.png is missing")
                has = {"Globals", "SamplerInfo", *step.get("uniforms", {}), *(q["sampler_name"] + "Sampler" for q in step.get("inputs", []))}
                pair = [compiler()(with_defines(stages[end], ("RENDERPEARL_DEPTH_IS_ZERO_TO_ONE",)), end, path) for end in ("vsh", "fsh")]
                problems += [f"{where}: {m}" for m in judge(*pair, has, {}, (_full(step["vertex_shader"]), _full(step["fragment_shader"])))]
        except kit.KitError as e:
            problems.append(f"{mc}, {path}: {e}")
        except (KeyError, TypeError, ValueError) as e:
            problems.append(f"{mc}, {path}: not a screen effect ({type(e).__name__}: {e})")
    return problems


def _full(name: str) -> str:
    return name if ":" in name else "minecraft:" + name


def read_game(jar) -> dict[str, bytes]:
    """The shader files of a client jar on this computer. Only read, never copied anywhere."""
    with zipfile.ZipFile(jar) as z:
        return {n: z.read(n) for n in z.namelist() if n.startswith("assets/minecraft/") and (is_shader(n) or n.startswith("assets/minecraft/post_effect/"))}


# ---------------------------------------------------------------- command line

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("versions", help="what is known")
    for name, text in (("check", "would this version accept the shaders of a pack?"), ("show", "one shader with all includes written out")):
        p = sub.add_parser(name, help=text)
        p.add_argument("pack")
        if name == "show":
            p.add_argument("shader", help="for example core/entity.fsh")
        p.add_argument("--mc", default="26.3", help=", ".join(GAMES))
        p.add_argument("--game", metavar="CLIENT.jar", help="the client of that version on your computer")
    a = parser.parse_args(argv)
    try:
        if a.cmd == "versions":
            for mc, g in GAMES.items():
                print(f"{mc:8} resource pack {'.'.join(map(str, kit.VERSIONS[mc]['resource_pack']))}, overlay folder {g['folder']}" + ("" if mc == OLD else f", {len(programs(mc))} programs"))
            try:
                print("ShaderC:", find_compiler())
            except Unavailable as e:
                print(e)
            return 0
        mc = kit.versions(a.mc)[0]
        files, game = kit._pack_files(a.pack), read_game(a.game) if a.game else None
        if a.cmd == "show":
            print(flatten(view(files, mc), kit.CORE + a.shader, game, once=True))
            return 0
        problems = outdated(files, mc)
        if not problems and mc != OLD:
            problems = check(files, mc, game)
        print("\n".join(problems) if problems else f"{a.pack}: Minecraft {mc} would accept its shaders" + ("" if game else ". Checked against the kit's stand-ins; --game CLIENT.jar is the full test"))
        return 1 if problems else 0
    except (kit.KitError, OSError, zipfile.BadZipFile) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
