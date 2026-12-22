# Shaders And Rendering

How to change what Minecraft Java draws, from a vanilla resource pack to a render mod. The facts for 1.21.11 were read from the 1.21.11 client jar and checked in a running client. The facts for 26.2 and 26.3 were read from those client jars but not run.

**Most requests from server owners are not about scenery.** HUD, moving text, overlays, boss telegraphs, item effects and arena skies are in `core-shader-effects.md`, and `scripts/core_shader_kit.py` builds them without writing GLSL. This document covers the choice between systems, the game's shader interface, and scenery: terrain, water, wind, sky.

## 1. Which system

| The request | Use | Players need | Where |
|---|---|---|---|
| Animated text, HUD in the corners, bars, dials, logos | `core_shader_kit.py`: text_effects, hud_anchor, gauges, images | resource pack | `core-shader-effects.md` |
| Low health, frost, fade, wipe, hit direction | `core_shader_kit.py`: overlays | resource pack | same |
| Telegraph circles, shockwaves, portals, shields | `core_shader_kit.py`: world_fx on text displays | resource pack | same |
| Glowing, flowing, dissolving items and armour, rainbow outline | `core_shader_kit.py`: item_effects, glow_colors | resource pack | same |
| Boss arena mood: sky, fog, light | `core_shader_kit.py`: sky_display, sky_moods, arena_light | resource pack | same |
| Screen shake | `Player.sendHurtAnimation` | nothing | same |
| Only fog, sky or water colours | Data pack: biome or dimension attributes | nothing | section 4 |
| Falling petals, snow, fireflies | Biome attribute `visual/ambient_particles` | nothing | data pack |
| Moving or glowing objects | Display entities, item models, particles | nothing | often enough without a shader |
| Wind in plants, water, seasons, colour grading | Own terrain shader, joined to the kit as a module | resource pack | sections 2 to 9 |
| Blur, invert, tint of the whole picture | `post_effect/*.json`, only where the game starts one (creeper or spider view, outline, menu blur). The server cannot start one | resource pack | not worth it |
| Real shadows, reflections of the scene | Iris shader pack | Iris and Sodium | section 11 |
| New render types, framebuffers, custom geometry | Client mod: Fabric or NeoForge, or Veil | the mod | section 11 |

The game loads one version of each core shader file. If a pack needs scenery and server effects, build both in one call: `core_shader_kit.py build OUT --config effects.json --module my_scenery`. Never put two packs with the same core file into one stack.

Sodium replaces the terrain renderer. A pack that replaces `core/terrain` does not work with it, so say this before you build.

## 2. Rules that save the most time

1. Extract the shaders of the exact version and read them first: `unzip client.jar 'assets/minecraft/shaders/*' version.json -d work/`. File names and uniforms change in almost every release.
2. Do not write a text, item, entity, outline, sky or light table shader by hand: use the kit, and hook your sky into it. For the rest replace as few core files as possible. Put your code in `assets/<yourns>/shaders/include/*.glsl`.
3. Import the game's includes (`fog.glsl`, `globals.glsl`, ...). They load from the player's own game, so you do not have to ship them.
4. Do not ship unmodified vanilla files, and do not replace a shared include such as `fog.glsl` unless you want to change every shader in the game.
5. In a world without your signal, colours should stay as vanilla draws them.
6. One compile error in one core shader makes the client drop **every** selected resource pack (`Caught error loading resourcepacks, removing all selected resourcepacks`). The game then looks like plain vanilla. Read the log every time.

## 3. The 1.21.11 interface

Resource pack format 75.0, data pack format 94.1, `DataVersion` 4671. `pack.mcmeta` uses `min_format` and `max_format` as `[major, minor]`.

GLSL is `#version 330`. Imports are `#moj_import <namespace:file.glsl>` and resolve to `assets/<namespace>/shaders/include/file.glsl`. An include may import others; a file is only inserted once per shader. An include starts with its own `#version 330` line, as the vanilla ones do.

### Which file draws what

| File in `shaders/core/` | Draws | Vertex inputs | Samplers |
|---|---|---|---|
| `terrain` | all chunk blocks and fluids | `Position` (0-16 inside the section), `Color`, `UV0`, `UV2`, `Normal` | `Sampler0` block atlas, `Sampler2` lightmap |
| `block` | falling and piston-moved blocks | same format | same |
| `sky` | the sky disc, and the dark disc below the horizon | `Position` (disc at y = 16, camera at 0) | none |
| `stars` | all stars, one quad each | `Position` | none |
| `position_tex` | sun and moon, nothing else in 1.21.11 | `Position`, `UV0` | `Sampler0` |
| `position_color` | sunrise glow, and other coloured shapes | `Position`, `Color` | none |
| `rendertype_clouds` | clouds, built from `gl_VertexID` | none | `CloudFaces` buffer |
| `particle` | particles and weather | `Position`, `UV0`, `Color`, `UV2` | `Sampler0`, `Sampler2` |
| `rendertype_item_entity_translucent_cull` | every item with a texture in `textures/item`, solid ones too | same as `entity` | `Sampler0`, `Sampler2` |
| `rendertype_text`, `_intensity`, `_see_through` | all text in GUI and world; `_intensity` is for TrueType fonts | `Position`, `Color`, `UV0`, `UV2` | `Sampler0`, `Sampler2` |
| `rendertype_outline` | silhouette for the glowing outline, `Color` = team colour | `Position`, `UV0`, `Color` | `Sampler0` |
| `lightmap` (fragment only) | the 16 x 16 light table | none | `LightmapInfo` block |
| `gui`, `position_tex_color` | GUI boxes and GUI pictures; loaded before packs, keep them free of imports | `Position`, `Color`, (`UV0`) | (`Sampler0`) |
| `entity` | mobs, armour, most block entities, items from block textures | plus `UV1`, `Normal` | plus `Sampler1` overlay |

### Terrain layers

Solid, cutout, translucent and tripwire terrain all use `core/terrain`. Tell them apart by a define that exists in both the vertex and the fragment stage:

| Layer | `ALPHA_CUTOUT` | Contains |
|---|---|---|
| solid | not defined | stone, dirt, lava |
| cutout | 0.5 | plants, leaves, grass block sides |
| translucent | 0.01 | water, ice, stained glass, slime |
| tripwire | 0.1 | tripwire |

The preprocessor cannot compare floats. Use `#ifdef ALPHA_CUTOUT` around a normal `if (ALPHA_CUTOUT > 0.3)`.

### Uniform blocks

| Block | Fields | Where |
|---|---|---|
| `Globals` | `ivec3 CameraBlockPos`, `vec3 CameraOffset`, `vec2 ScreenSize`, `float GlintAlpha`, `float GameTime`, `int MenuBlurRadius`, `int UseRgss` | any shader |
| `Fog` | `vec4 FogColor`, `FogEnvironmentalStart/End`, `FogRenderDistanceStart/End`, `FogSkyEnd`, `FogCloudsEnd` | any shader |
| `Projection` | `mat4 ProjMat` | any shader |
| `Lighting` | `Light0_Direction`, `Light1_Direction` (fixed model light, not the sun) | any shader |
| `ChunkSection` | `mat4 ModelViewMat`, `float ChunkVisibility`, `ivec2 TextureSize`, `ivec3 ChunkPosition` | terrain only |
| `DynamicTransforms` | `mat4 ModelViewMat`, `vec4 ColorModulator`, `vec3 ModelOffset`, `mat4 TextureMat` | everything except terrain |

`Globals`, `Fog`, `Projection` and `Lighting` are built in: a shader may import them even if the vanilla version of that file does not. The sky shader can read `GameTime` this way. Any other block or sampler that the pipeline does not declare is reported as "unknown and unsupported uniform" and stays unbound.

- `GameTime` is **world age** modulo 24000 divided by 24000, not the time of day. `/time set` does not change it, `/tick freeze` stops it, `/tick rate` slows it.
- Vertex position relative to the camera: `Position + vec3(ChunkPosition - CameraBlockPos) + CameraOffset`.
- GUI or world? `ProjMat[3][3] == 1.0` is the orthographic GUI. Its size in GUI pixels is `ceil(2 / ProjMat[0][0])` by `ceil(-2 / ProjMat[1][1])`; there `Fog` holds huge numbers, so apply_fog changes nothing.
- `gl_VertexID % 4` is the corner of a quad: for text 0 top left, 1 bottom left, 2 bottom right, 3 top right.
- `ColorModulator` in `sky` is the current sky colour. It is black at night, which makes it a usable night test.

Not available to terrain: block id, biome, sun angle, time of day, weather, depth of the water, other pixels of the frame.

## 4. Sending a signal from the server

Best channel in 1.21.11: **environment attributes** in a dimension type or biome. Values reach the `Fog` block as full floats.

| Attribute | Arrives as | Changed on the way |
|---|---|---|
| `visual/fog_start_distance` | `FogEnvironmentalStart` | `- 160 * rain` |
| `visual/fog_end_distance` | `FogEnvironmentalEnd` | `- 256 * rain`, never below 96 |
| `visual/water_fog_start_distance` | `FogEnvironmentalStart` under water | nothing |
| `visual/water_fog_end_distance` | `End`, `FogSkyEnd` and `FogCloudsEnd` under water | shrinks until the player's eyes adjust |
| `visual/fog_color` | `FogColor` | time of day, sunrise, rain, sky blend, darkness: too noisy for a code |
| `visual/sky_fog_end_distance` | `FogSkyEnd` | capped by render distance |
| `visual/cloud_fog_end_distance` | `FogCloudsEnd` | capped by the cloud distance option |

Recipe: keep start `S = 0` and put the code in the end `E`. Then `5 * End - 8 * Start = 5E - 8S` for every rain strength, because `5 * 256 = 8 * 160`.

```glsl
// server: fog_end_distance = 1024 + 16 * code, fog_start_distance = 0
bool under_water() { return FogSkyEnd == FogEnvironmentalEnd && FogCloudsEnd == FogEnvironmentalEnd; }
float code() {
    float c = under_water()
        ? (-8.0 - FogEnvironmentalStart) * 4.0                     // water_fog_start_distance = -8 - code / 4
        : (5.0 * FogEnvironmentalEnd - 8.0 * FogEnvironmentalStart - 5120.0) / 80.0;
    return (c > 0.02 && c < 4.02) ? c : 0.0;                       // vanilla worlds give 0
}
float rain() { return clamp(-FogEnvironmentalStart / 160.0, 0.0, 1.0); }   // free extra, valid while S is 0
```

- The step of 16 blocks in a 1024 block haze is not visible to a player without the pack.
- Attributes are blended near biome borders, so the code passes through every value in between. Order the codes so neighbours in the world are neighbours in the list, and use weights such as `max(0, 1 - abs(code - i))` instead of `==`.
- A biome attribute overrides the same attribute of the dimension type. `plains` sets its own sky colour, so a sky colour in the dimension type has no effect there.
- The kit's `sky_moods` uses the ends 1152 + 16 n (n = 1 to 6). Keep your own codes outside 1160 to 1256.
- Boss-bar fog (`min(end, 96)`; the sky is then not drawn at all), lava, powder snow, blindness and darkness replace the values. Fall back to vanilla colours then.
- Attributes are fixed when the world loads. One long timeline can hold several states: move the time of day by whole days, see [living sky](living-sky.md). To switch at runtime, use `/fillbiome` (at most 32768 blocks per command by default) or move the player to another dimension. Per player: boss bar flags (`DARKEN_SCREEN` reaches the light table as a smooth 0 to 1, `CREATE_WORLD_FOG` the fog block), or a text display that only one player sees.

Other channels: the colour of text, dyed armour or a display entity (per object, exact RGB), a map or item texture with marker pixels (per item), world age sent by a packet (per player, but it breaks every `GameTime` animation).

## 5. Recognising a block in the terrain shader

| Method | Good for | Weak point |
|---|---|---|
| UV inset in your own block model | wind, any block whose model you control | assumes 16x textures |
| Marker alpha in the texture | glow, animated ore | you must repaint the texture, and mipmaps blur it |
| Vertex colour | everything with a green biome tint | other tints with the same hue |
| Position fraction | open fluid surface, y ends at 8/9 | other blocks with the same height |
| Texture alpha that vanilla already has | water is 180 in every pixel, ice 190 | packs that repaint water |

**UV inset.** Move the `uv` of a model face inwards by a fraction of a texel. It is invisible, needs no texture, and gives each corner its own number:

```json
"faces": { "north": { "uv": [0.25, 0.25, 15.75, 15.875], "texture": "#cross", "tintindex": 0 } }
```

```glsl
vec2 texel = UV0 * vec2(TextureSize);
vec2 code = round(abs(texel - round(texel)) * 8.0);   // u = 2: plant. v = 1: root edge, v = 2: top edge
```

Always inset inwards; outwards samples the neighbouring sprite. Check that the value is close to a multiple of 1/8, because fluids and some models have odd UVs. Override single plant models (`block/short_grass.json` with your parent), not `block/cross.json`: amethyst, cobweb and mushrooms also use it.

## 6. Worked example: wind in one core file

`assets/seasons/models/block/tinted_plant.json` is a cross model with the UVs above, and `assets/minecraft/models/block/short_grass.json` is:

```json
{ "parent": "seasons:block/tinted_plant", "textures": { "cross": "minecraft:block/short_grass" } }
```

In `assets/minecraft/shaders/core/terrain.vsh`, before `gl_Position`:

```glsl
#ifdef ALPHA_CUTOUT
    if (ALPHA_CUTOUT > 0.3) {
        vec2 texel = UV0 * vec2(TextureSize);
        vec2 code = round(abs(texel - round(texel)) * 8.0);
        if (code == vec2(2.0, 2.0)) {                                   // top edge of a marked plant
            vec3 w = vec3(ChunkPosition & 1023) + Position;             // precise anywhere in the world
            float gust = 0.5 + 0.5 * sin(6.2831853 * (dot(w.xz, vec2(21.0, 12.0)) / 1024.0 - fract(220.0 * GameTime)));
            vec2 lean = vec2(0.86, 0.51) * (0.05 + 0.26 * gust * gust);
            pos += vec3(lean.x, -0.6 * dot(lean, lean), lean.y);        // a bent stem is also lower
        }
    }
#endif
```

Three rules make this stable:

- **Position:** `ChunkPosition & 1023` keeps float precision far from spawn. Use whole numbers of waves per 1024 blocks so there is no seam.
- **Time:** `fract(n * GameTime)` with whole `n` has no jump when `GameTime` wraps after 20 minutes. `n = 220` is one wave every 5.5 seconds.
- **Continuity:** the offset may depend on world position only. The two halves of tall grass, or two leaf blocks, then move their shared corners together.

## 7. More recipes

**Water waves.** In the translucent layer move vertices with `abs(fract(Position.y) - 0.8889) < 0.004`. Keep the total height under 0.05 and shift it slightly down, or waves cut through the bank. In the fragment shader use the same function for the slope, snap `xz` to 1/16 block to stay in the pixel style, and fade fine detail out by 80 blocks, or it flickers.

**Reflection.** The only sky a terrain shader knows is `FogColor`. Mix towards it by `pow(1 - facing, 3)`. Anything your sky shader computes from a direction (an aurora) can be evaluated again with the reflected direction.

**Season leaves.** Test `g > 1.07 * r && g > 1.07 * b` on the raw `Color`, then replace the tint and keep `g / 0.72` as the baked shade. Low-frequency noise on world position gives each tree its own colour. Do it in the vertex shader; it is cheaper and smoother.

**Colour grading.** Grade before fog, so distant terrain still ends in the real fog colour. Use one tint for shadows, one for highlights, and a saturation factor.

**Sky.** The disc covers everything above about 2 degrees. Below that you see the clear colour, which is `FogColor`. End your gradient in exactly `FogColor` at `dir.y = 0.03` or you get a hard line. `normalize(Position)` is the view direction. Return the vanilla result for `Position.y < 0`.

**Stars.** `gl_VertexID / 4` is a stable star number: use it for twinkle and hue.

**Night in terrain.** `FogColor` is almost black at night. `1 - smoothstep(0.08, 0.40, max(FogColor.g, FogColor.b))` works for light fog colours.

## 8. Pitfalls that really happened

| Symptom | Cause and fix |
|---|---|
| Season flickers or vanishes in rain | The code used fog end alone. Use the combination in section 4. |
| Season vanishes when the camera goes under water | Water sends its own fog distances. Add a code to `water_fog_start_distance`. |
| Noise pattern breaks along a line every 1024 blocks | The noise did not repeat at the same distance as the position. Mask its lattice: scale 8 needs `& 127`. |
| Aurora jumps every few minutes | It scrolled with `fract(GameTime)`. Move it with `sin` and `cos` of one full turn instead. |
| Black band between trees and the night sky | The blend to fog colour was as wide as by day. Narrow it at night. |
| Lantern light turns green in a night grade | The grade hit warm colours too. Limit it to pixels with more blue than red. |
| `/time set` in a function changes the wrong world | Paper sets the time per world. Write `execute in <dimension> run time set ...`. |
| Placed structure leaves old blocks behind | A structure file only changes the positions it lists. List `air` where something must go. |
| Server does not start after removing a data pack | `level.dat` still names the dimension types. On Paper the copies in `<world>_nether` and `<world>_the_end` count too. Test in a throwaway world and delete all its folders. |
| New dimension does not appear after `/reload` | Dimensions, dimension types and biomes load at server start only. |

## 9. Test recipe

1. Compile offline: `core_shader_kit.py check PACK --compile` inlines the imports, adds the game's defines and asks the local OpenGL driver. A real client start is the actual test.
2. Start the client with the pack and read the log. Search for `Couldn't compile`, `Failed to load required shader programs`, `Couldn't load ... pack metadata`, `unknown and unsupported uniform`, and check that the pack is still listed in `Reloading ResourceManager`.
3. Edit, press F3+T, look again. No restart needed for shaders, models or textures.
4. Stop time and weather (`gamerule advance_time false`, `gamerule advance_weather false`), fix the camera with `/tp x y z yaw pitch` in spectator mode, and take the same picture with the pack off and on.
5. Look at each of these: every signal value, a world without the signal, a border between two biomes, rain, night, under water, 200 blocks away, and the video settings for texture filtering.
6. For a smooth clip on a slow machine: `tick freeze`, then repeat `tick step 1`, wait half a second, take a screenshot. Every picture is exactly one tick, so 20 pictures make one second of video. Live recording at 3 to 10 fps does not look smooth, even in slow motion.
7. Say what was not tested: GPU vendors, Sodium or Iris, other packs in the stack.

## 10. What changes in 26.x

| | 1.21.11 | 26.2 | 26.3 |
|---|---|---|---|
| Resource / data pack format | 75.0 / 94.1 | 88.0 / 107.1 | 97.1 / 121.0 |
| Import syntax | `#moj_import <minecraft:fog.glsl>` | same | `#include <minecraft:fog.glsl>`, includes have `#ifndef` guards |
| Terrain vertex inputs | with `Normal` | **no `Normal`** | no `Normal`; explicit `layout(location = n)` on inputs and outputs |
| Lightmap helper | inside `terrain.vsh` | `sample_lightmap.glsl` | same |
| Terrain matrices | `ChunkSection` | `ChunkSection` | `ModelViewMat` and `TextureSize` moved to `TerrainUniform` in `terrainglobals.glsl`; with `MULTIDRAW_TERRAIN` the chunk position is a vertex input |
| Translucent terrain | plain blending | plain blending | extra `OIT_*` variants of the fragment shader that must keep working |
| Clouds | `rendertype_clouds` | `rendertype_clouds` | `clouds` |
| Text | `rendertype_text*` | `text`, `text_background` | same |

The `Fog` block has the same fields in all three. To replace `Normal` in 26.x terrain, use `normalize(cross(dFdx(pos), dFdy(pos)))` in the fragment shader, or a UV marker. Port by starting again from the new vanilla file, not by patching the old one. A pack can hold one version per overlay folder (`overlays` in `pack.mcmeta`).

## 11. Iris packs and render mods

- Iris packs are a separate format (`shaders/` with `gbuffers_*`, `composite`, `shadow`). Core-shader knowledge about files and uniforms does not carry over. Install the Iris and Sodium builds that name your exact Minecraft version.
- Sodium's internals are not an API. Its licence also restricts reuse; link to it instead of copying.
- Fabric and NeoForge: follow the rendering documentation for the exact version. Client-only code belongs in the client source set.
- Veil adds framebuffers and post-processing for mod developers. Check that a build exists for the target version before you propose it. Canvas is no longer developed for current versions.

## 12. Safety

- No fast full-screen flashing. Give strong effects an off switch in one config include.
- Loops need a fixed bound. Guard `pow` against negative bases and divisions against zero.
- Do not imitate trusted UI, and do not copy shader code whose licence does not allow it.

## Sources

- Mojang client jars 1.21.11, 26.2 and 26.3 (found through `piston-meta.mojang.com`), including official mappings for 1.21.11
- [Fabric rendering concepts](https://docs.fabricmc.net/develop/rendering/basic-concepts)
- [Iris](https://github.com/IrisShaders/Iris), [Sodium](https://github.com/CaffeineMC/sodium), [Veil](https://github.com/FoundryMC/Veil)
