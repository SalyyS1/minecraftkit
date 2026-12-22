"""Write the datapack that turns the four islands into dimensions, each with its own light and biome."""

import json
from pathlib import Path

PACK = Path(__file__).resolve().parent / "pack"
# sun: 0 = noon, 90 = sunset (degrees); factor = brightness of sky light
LOOK = {
    "spring": dict(sky="#8FC6FF", fog="#F6D9E4", light="#FFF4F2", factor=1.0, level=1.0, sun=318, stars=0.0, grass="#A7CE72", leaf="#8FC46A", water="#5DB7EF", deep="#5DB7EF", dry="#A0785A", glow="#00000000", cloud="#ccffeef4",
                   sound="minecraft:music.overworld.cherry_grove", particle=None, rain=False, temp=0.5),
    "summer": dict(sky="#3FA9F5", fog="#CDEBF5", light="#FFFFFF", factor=1.0, level=1.0, sun=20, stars=0.0, grass="#6FC04B", leaf="#4FA83A", water="#2FC9C6", deep="#1E9FA8", dry="#B08D57", glow="#00000000", cloud="#e6ffffff",
                   sound="minecraft:music.overworld.lush_caves", particle=None, rain=False, temp=0.9),
    "autumn": dict(sky="#7FA3D6", fog="#F2B98A", light="#FFD9B0", factor=0.86, level=1.0, sun=78, stars=0.0, grass="#B9973F", leaf="#D9662B", water="#3F7FA8", deep="#2C5B7A", dry="#B5561F", glow="#96FF8A3C", cloud="#d9ffd2a8",
                   sound="minecraft:music.overworld.forest", particle=None, rain=False, temp=0.6),
    "winter": dict(sky="#0B1633", fog="#1B2A50", light="#9DB4FF", factor=0.34, level=0.27, sun=180, stars=0.62, grass="#8AB7A4", leaf="#6E9A86", water="#3D57D6", deep="#26365E", dry="#8A8F96", glow="#00000000", cloud="#40507ab0",
                   sound="minecraft:music.overworld.snowy_slopes", particle="minecraft:snowflake", rain=True, temp=-0.5),
}
# Read by the Season Shaders pack (showcase/shader) to tell the seasons apart; without that pack they change nothing visible.
SIGNAL = {"spring": (1040.0, -8.25), "summer": (1056.0, -8.5), "autumn": (1072.0, -8.75), "winter": (1088.0, -9.0)}
SPAWN = {"spring": (0.5, 53, 38.5), "summer": (0.5, 53, 38.5), "autumn": (0.5, 53, 38.5), "winter": (0.5, 53, 38.5)}


def write(path, data):
    path = PACK / path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main(heights):
    write("pack.mcmeta", {"pack": {"description": "Four Seasons spawns for Minecraft 1.21.11", "min_format": [94, 0], "max_format": [94, 1]}})
    for s, c in LOOK.items():
        write(f"data/seasons/dimension_type/{s}.json", {
            "ambient_light": 0.1 if s == "winter" else 0.0, "has_fixed_time": True, "has_ceiling": False, "has_skylight": True, "coordinate_scale": 1.0, "min_y": 0, "height": 256, "logical_height": 256,
            "infiniburn": "#minecraft:infiniburn_overworld", "monster_spawn_block_light_limit": 0, "monster_spawn_light_level": 0,
            "attributes": {"minecraft:visual/fog_start_distance": 0.0, "minecraft:visual/fog_end_distance": SIGNAL[s][0], "minecraft:visual/water_fog_start_distance": SIGNAL[s][1], "minecraft:visual/sky_color": c["sky"], "minecraft:visual/fog_color": c["fog"], "minecraft:visual/sky_light_color": c["light"], "minecraft:visual/sky_light_factor": c["factor"], "minecraft:gameplay/sky_light_level": c["level"],
                           "minecraft:visual/sun_angle": c["sun"], "minecraft:visual/moon_angle": (c["sun"] + 180) % 360 + (28 if s == "winter" else 0), "minecraft:visual/star_brightness": c["stars"], "minecraft:visual/sunrise_sunset_color": c["glow"],
                           "minecraft:visual/cloud_color": c["cloud"], "minecraft:visual/cloud_height": 150.0, "minecraft:gameplay/bed_rule": {"can_set_spawn": "always", "can_sleep": "never"},
                           "minecraft:audio/background_music": {"default": {"min_delay": 6000, "max_delay": 12000, "sound": c["sound"]}}}})
        attributes = {"minecraft:visual/water_fog_color": c["deep"]}
        if c["particle"]:
            attributes["minecraft:visual/ambient_particles"] = [{"particle": {"type": c["particle"]}, "probability": 0.006}]
        write(f"data/seasons/worldgen/biome/{s}.json", {"temperature": c["temp"], "downfall": 0.4, "has_precipitation": c["rain"], "attributes": attributes, "carvers": [], "features": [], "spawners": {}, "spawn_costs": {},
                                                          "effects": {"grass_color": c["grass"], "foliage_color": c["leaf"], "dry_foliage_color": c["dry"], "water_color": c["water"]}})
        write(f"data/seasons/dimension/{s}.json", {"type": f"seasons:{s}", "generator": {"type": "minecraft:flat", "settings": {"biome": f"seasons:{s}", "features": False, "lakes": False, "structure_overrides": [], "layers": [{"block": "minecraft:air", "height": 1}]}}})
        x, y, z = SPAWN[s]
        write(f"data/seasons/function/{s}.mcfunction", f"# Go to the {s} spawn\nexecute in seasons:{s} run tp @s {x} {heights[s]} {z} 180 0\n")
    # Animals and stand-in figures are entities: neither region files nor schematics carry them, so a function places them.
    write("data/seasons/function/decorate.mcfunction", "# Place animals, stand-ins and titles on all four islands. Safe to run again.\n" + "".join(f"execute in seasons:{s} run forceload add -72 -72 71 71\n" for s in LOOK) + "schedule function seasons:decor/place 5s\n")
    write("data/seasons/function/decor/place.mcfunction", "".join(f"execute in seasons:{s} positioned 0 {heights[s]} 38 run function seasons:decor/{s}\nexecute in seasons:{s} run forceload remove -72 -72 71 71\n" for s in LOOK))
    write("data/seasons/function/undecorate.mcfunction", "# Remove them again (in loaded chunks)\n" + "".join(f"kill @e[tag=decor_{s}]\n" for s in LOOK))


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "out"
    main({s: json.loads((out / f"{s}.json").read_text())["spawn"][1] for s in LOOK})
