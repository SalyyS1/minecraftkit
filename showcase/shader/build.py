#!/usr/bin/env python3
"""Builds both shader showcases: python3 build.py [output folder]

server-effects.zip           Server Effects: resource pack, demo data pack, a Paper example and README
four-seasons-shaders.zip     Season Shaders: resource pack, the same pack combined with Server Effects, demo data pack, README
All core shader files come from scripts/core_shader_kit.py. Standard library only.
"""
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))

import core_shader_kit as kit
import effects
import scene

SEASONS = ("spring", "summer", "autumn", "winter")
RESOURCE_FORMAT, DATA_FORMAT, DATA_VERSION = [75, 0], [94, 1], 4671      # Minecraft 1.21.11

# --- the signal: one table, also documented in include/signal.glsl ---
SIGNAL = {s: {"minecraft:visual/fog_start_distance": 0.0,
              "minecraft:visual/fog_end_distance": 1024.0 + 16 * (i + 1),
              "minecraft:visual/water_fog_start_distance": -8.0 - 0.25 * (i + 1)} for i, s in enumerate(SEASONS)}

# --- wind markers: plant models whose UVs sit a fraction of a texel inside the texture ---
SHORT = """short_grass:t fern:t bush:t dandelion poppy blue_orchid allium azure_bluet red_tulip orange_tulip
white_tulip pink_tulip oxeye_daisy cornflower lily_of_the_valley wither_rose torchflower closed_eyeblossom dead_bush
short_dry_grass tall_dry_grass oak_sapling spruce_sapling birch_sapling jungle_sapling acacia_sapling dark_oak_sapling
cherry_sapling pale_oak_sapling sweet_berry_bush_stage0 sweet_berry_bush_stage1 sweet_berry_bush_stage2
sweet_berry_bush_stage3""".split()
TALL = "tall_grass:t large_fern:t lilac rose_bush peony".split()
CROPS = {"wheat": 8, "carrots": 4, "potatoes": 4, "beetroots": 4}


def face(uv, texture, tinted, **extra):
    return {"uv": uv, "texture": texture, **({"tintindex": 0} if tinted else {}), **extra}


def cross_model(tinted, low, high):
    """Two crossed planes. low/high: height code of the bottom and top edge, in 1/8 texel."""
    uv = [0.25, high / 8, 15.75, 16 - low / 8]
    turn = {"origin": [8, 8, 8], "axis": "y", "angle": 45, "rescale": True}
    plane = lambda a, b, sides: {"from": a, "to": b, "rotation": turn, "shade": False,
                                 "faces": {s: face(uv, "#cross", tinted) for s in sides}}
    return {"ambientocclusion": False, "textures": {"particle": "#cross"},
            "elements": [plane([0.8, 0, 8], [15.2, 16, 8], ("north", "south")),
                         plane([8, 0, 0.8], [8, 16, 15.2], ("west", "east"))]}


def crop_model():
    uv = [0.25, 0.25, 15.75, 15.875]
    planes = []
    for at in (4, 12):
        planes.append({"from": [at, -1, 0], "to": [at, 15, 16], "shade": False,
                       "faces": {s: face(uv, "#crop", False) for s in ("west", "east")}})
        planes.append({"from": [0, -1, at], "to": [16, 15, at], "shade": False,
                       "faces": {s: face(uv, "#crop", False) for s in ("north", "south")}})
    return {"ambientocclusion": False, "textures": {"particle": "#crop"}, "elements": planes}


def leaves_model():
    uv = [0.375, 0.125, 15.625, 15.875]
    sides = ("down", "up", "north", "south", "west", "east")
    return {"parent": "minecraft:block/block", "textures": {"particle": "#all"},
            "elements": [{"from": [0, 0, 0], "to": [16, 16, 16],
                          "faces": {s: face(uv, "#all", True, cullface=s) for s in sides}}]}


def resource_pack():
    out = {"pack.mcmeta": {"pack": {"description": "Season Shaders - wind, water and season light (1.21.11)",
                                    "min_format": RESOURCE_FORMAT, "max_format": RESOURCE_FORMAT}}}
    own, block = "assets/seasons/models/block/", "assets/minecraft/models/block/"
    for tinted in (False, True):
        t = "tinted_" if tinted else ""
        out[own + t + "plant.json"] = cross_model(tinted, 1, 2)          # root to one block up
        out[own + t + "plant_upper.json"] = cross_model(tinted, 2, 3)    # one to two blocks up
    out[own + "crop.json"] = crop_model()
    out[block + "leaves.json"] = leaves_model()                          # parent of every tinted leaf block

    def plant(name, parent, slot="cross"):
        out[f"{block}{name}.json"] = {"parent": f"seasons:block/{parent}", "textures": {slot: f"minecraft:block/{name}"}}
    for entry in SHORT:
        name, _, t = entry.partition(":")
        plant(name, "tinted_plant" if t else "plant")
    for entry in TALL:
        name, _, t = entry.partition(":")
        plant(name + "_bottom", "tinted_plant" if t else "plant")
        plant(name + "_top", "tinted_plant_upper" if t else "plant_upper")
    for crop, stages in CROPS.items():
        for i in range(stages):
            plant(f"{crop}_stage{i}", "crop", "crop")
    return out


def season_pack(with_effects=False):
    """Season Shaders as a module of the kit, alone or in one set with every server effect."""
    out = resource_pack()
    if with_effects:
        out.update(effects.resource_pack(modules=[HERE / "module"]))
        out["pack.mcmeta"]["pack"]["description"] = "Season Shaders + Server Effects (1.21.11)"
    else:
        out.update(kit.compose([], modules=[HERE / "module"])[0])
    return out


# --- demo data pack ---
LOOK = {  # fog, sky, water, temperature, falling particle, chance, trees and plants from vanilla worldgen
    "spring": ("#f3dfe8", "#8fb4ff", 0.6, {"type": "minecraft:cherry_leaves"}, 0.0006,
               ["trees_cherry", "flower_cherry", "patch_grass_plain"]),
    "summer": ("#c4ecec", "#5fb2ff", 0.9, {"type": "minecraft:firefly"}, 0.0001,
               ["trees_plains", "flower_plains", "patch_grass_plain", "patch_sunflower"]),
    "autumn": ("#f1d9b4", "#86a9dc", 0.5, {"type": "minecraft:tinted_leaves", "color": [0.93, 0.47, 0.13, 1.0]}, 0.0005,
               ["trees_birch_and_oak_leaf_litter", "patch_grass_forest"]),
    "winter": ("#cfe0f2", "#7fb0ee", -0.5, {"type": "minecraft:snowflake"}, 0.0007,
               ["trees_taiga", "patch_large_fern"]),
}
VISIT = {"spring": (2000, "0 66 25 180 -2"), "summer": (5000, "0 66 25 180 -2"),
         "autumn": (10200, "0 66 25 180 -2"), "winter": (17500, "0 66 25 180 -8")}


def data_pack():
    out = {"pack.mcmeta": {"pack": {"description": "Season Shaders demo - four season gardens (1.21.11)",
                                    "min_format": DATA_FORMAT, "max_format": DATA_FORMAT}}}
    fn = "data/seasons/function/shader/"
    for s in SEASONS:
        fog, sky, temperature, particle, chance, plants = LOOK[s]
        out[f"data/seasons/dimension_type/shader_{s}.json"] = {
            "ambient_light": 0.0, "coordinate_scale": 1.0, "has_ceiling": False, "has_skylight": True,
            "height": 256, "logical_height": 256, "min_y": 0, "infiniburn": "#minecraft:infiniburn_overworld",
            "monster_spawn_block_light_limit": 0, "monster_spawn_light_level": 0, "timelines": "#minecraft:in_overworld",
            "attributes": {**SIGNAL[s], "minecraft:visual/cloud_color": "#40ffffff" if s == "winter" else "#ccffffff", "minecraft:visual/cloud_height": 192.33}}
        out[f"data/seasons/worldgen/biome/shader_{s}.json"] = {
            "has_precipitation": True, "temperature": temperature, "downfall": 0.5,
            "effects": {"water_color": "#3f76e4", "grass_color": "#91bd59", "foliage_color": "#77ab2f"},
            "attributes": {"minecraft:visual/fog_color": fog, "minecraft:visual/sky_color": sky,
                           "minecraft:visual/ambient_particles": [{"particle": particle, "probability": chance}]},
            "carvers": [], "spawners": {}, "spawn_costs": {},
            "features": [[]] * 9 + [["minecraft:" + p for p in plants], ["minecraft:freeze_top_layer"]]}
        out[f"data/seasons/dimension/demo_{s}.json"] = {
            "type": f"seasons:shader_{s}",
            "generator": {"type": "minecraft:flat", "settings": {
                "biome": f"seasons:shader_{s}", "features": True, "lakes": False, "structure_overrides": [],
                "layers": [{"block": "minecraft:bedrock", "height": 1}, {"block": "minecraft:stone", "height": 59},
                           {"block": "minecraft:dirt", "height": 3}, {"block": "minecraft:grass_block", "height": 1}]}}}
        time, spot = VISIT[s]
        dim = f"execute in seasons:demo_{s} run "
        out[fn + f"{s}.mcfunction"] = "\n".join([
            f"# Sends you to the {s} garden and builds it on the first visit.",
            dim + "forceload add -48 -48 47 47",
            dim + f"time set {time}",
            dim + f"tp @s {spot}",
            f"execute unless data storage seasons:shader built.{s} run schedule function seasons:shader/build_{s} 3s",
            f"execute unless data storage seasons:shader built.{s} run tellraw @s {{text:\"Planting the {s} garden, about 5 seconds...\",color:\"gray\"}}", ""])
        clear = [dim + f"fill -48 {y} {z} 47 {y + 7} {z + 31} air strict" for y in range(64, 104, 8) for z in (-48, -16, 16)]
        out[fn + f"build_{s}.mcfunction"] = "\n".join([
            "# Runs again in a second while the area is still loading.",
            dim + "execute unless loaded -48 64 -48 run return run schedule function seasons:shader/build_%s 1s" % s,
            dim + "execute unless loaded 47 64 47 run return run schedule function seasons:shader/build_%s 1s" % s,
            *clear, dim + f"place template seasons:shader/{s} -48 54 -48",
            f"data modify storage seasons:shader built.{s} set value 1b",
            dim + "kill @e[type=item,distance=0..]",
            dim + "forceload remove -48 -48 47 47", ""])
    out[fn + "rebuild.mcfunction"] = "# Forget the gardens, so the next visit plants them again.\ndata remove storage seasons:shader built\n"
    for s, blocks in scene.gardens():
        tmp = HERE / f".{s}.nbt"
        scene.write_structure(tmp, blocks, (scene.SIZE, scene.HEIGHT, scene.SIZE), DATA_VERSION)
        out[f"data/seasons/structure/shader/{s}.nbt"] = tmp.read_bytes()
        tmp.unlink()
    return out


def write_zip(path, files):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(files):
            data = files[name]
            if isinstance(data, (dict, list)):
                data = json.dumps(data, indent=2)
            z.writestr(zipfile.ZipInfo(name, (2025, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
    print(f"{path.name}: {len(files)} files, {path.stat().st_size / 1024:.0f} KB")


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "dist")
    out.mkdir(parents=True, exist_ok=True)
    write_zip(out / "season-shaders.zip", season_pack())
    write_zip(out / "season-shaders-with-effects.zip", season_pack(with_effects=True))
    write_zip(out / "season-shaders-demo.zip", data_pack())
    write_zip(out / "server-effects-pack.zip", effects.resource_pack())
    write_zip(out / "server-effects-demo.zip", effects.data_pack())
    for bundle, names, readme in (("four-seasons-shaders.zip", ("season-shaders.zip", "season-shaders-with-effects.zip", "season-shaders-demo.zip"), "SEASONS.md"),
                                  ("server-effects.zip", ("server-effects-pack.zip", "server-effects-demo.zip"), "README.md")):
        files = {n: (out / n).read_bytes() for n in names}
        files["README.md"] = (HERE / readme).read_bytes()
        if readme == "README.md":
            files["ServerEffects.java"] = (HERE / "ServerEffects.java").read_bytes()
            files["SELFTEST.md"] = (HERE / "SELFTEST.md").read_bytes()
        write_zip(out / bundle, files)


if __name__ == "__main__":
    main()
