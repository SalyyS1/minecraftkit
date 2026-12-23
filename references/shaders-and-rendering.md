# Shaders And Rendering

How to change what Minecraft Java draws, from a vanilla resource pack to a render mod. Facts for 1.21.11, 26.3 and 26.4.1 were read from the client jars and checked in running clients (OpenGL, software rendering). Vulkan, the normal way of 26.4, was not run here; it compiles the same files. Facts for 26.2 are read only.

**First question: which Minecraft version do the players use?** A shader file fits one version. From 26.3 on the game refuses every file written for 1.21.11, and one refused file switches off all resource packs of the player. Chapter 10 has the differences; the kit's own effects are built for all versions at once with `--mc all`.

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
| Drunk, dream, cold, low health, boss arena, cutscene bars: the whole picture of one player | 26.3 and later: `core_shader_kit.py` screen_effects, switched with `/posteffect`. In 1.21.11 a server cannot start a post effect; the kit paints an overlay instead | resource pack | `core-shader-effects.md`, own ones: section 10 |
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

For 26.3 and later read chapter 10 as well.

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
- `gl_VertexID % 4` is the corner of a quad: for text 0 top left, 1 bottom left, 2 bottom right, 3 top right. Only up to 1.21.11. Since 26.x one vertex buffer holds draws of several kinds and a quad may begin at any number, so the corner is wrong as soon as something else is drawn before it. Text: the game moves the edges of a letter inwards by 0.01 of a pixel, so `fract(UV0 * 256.0)` is 0.01 at the left and upper edge and 0.99 at the right and lower one. Entities have no such sign: draw one box per armour layer.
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

`scripts/shader_port.py` knows these rules, translates the kit's effects and tests any pack without starting the game: `shader_port.py check PACK --mc 26.3`, with `--game CLIENT.jar` against the game's own files.

| | 1.21.11 | 26.3 | 26.4, 26.4.1 |
|---|---|---|---|
| Resource / data pack format | 75.0 / 94.1 | 97.1 / 121.0 | 104.0 / 129.0 |
| Compiler | the graphics driver, forgiving | ShaderC on every computer, the same answer everywhere | the same |
| Import | `#moj_import <minecraft:fog.glsl>` | `#include <minecraft:fog.glsl>` | the same |
| Included file | `#version 330`, inserted once by itself | no `#version`; needs its own `#ifndef` guard, a second copy is an error | the same |
| Inputs and outputs | by name | `layout(location = n)` on every one, after `#extension GL_ARB_separate_shader_objects : require`. The two stages meet **by number**; vertex inputs are still found by name | the same |
| Corner number | `gl_VertexID` | `gl_VertexIndex` | the same |
| Unknown block or sampler | a warning | the program is refused, **also when it is never used**: put it behind the define of its variant | the same |
| Depth | 1 = far (-1 to 1 in OpenGL) | reversed since 26.2: 1 at the eye, 0 at the sky | the same |
| `Globals` | `CameraBlockPos`, `CameraOffset`, `ScreenSize`, `GlintAlpha`, `GameTime`, ... | `CameraBlockPos`, `GlintAlpha`, `CameraOffset`, `GameTime`, `ScreenSize`, ... | the same |
| `DynamicTransforms` | view, colour, offset, texture matrix | view, texture matrix, colour, offset | the same |
| Text | six files `rendertype_text*` | one `text`; `IS_GUI`, `IS_SEE_THROUGH` have neither light table nor fog, `IS_GRAYSCALE` is for TrueType | one `text`; light and fog only with `AFFECTED_BY_FOG_AND_LIGHT` |
| Items | `rendertype_item_entity_translucent_cull`, blocks in `entity` | one `item` for all; `UV1` and the red of a hurt mob come in | the same |
| Enchantment glint | drawn on top by a program of its own | part of `item` and `entity` behind `GLINT`, with `GlintSampler`. Forget it and enchanted things lose their shine | the same |
| Sun and moon (`position_tex`) | may read `Fog` | has no `Fog`: a signal in the fog does not reach it | the same |
| Lower sky | clear colour | clear colour | `sky_occluder` covers it with fog; attribute `visual/has_sky_occluder` false removes it |
| Full-screen triangle | `screenquad` | `screenquad` | `screentriangle` |
| Terrain | `Normal` is there | no `Normal`; matrix and texture size in `terrainglobals.glsl`; chunk position is a vertex input with `MULTIDRAW_TERRAIN` | vertices come out of `TerrainVertexBuffer`, no vertex inputs; fog of the sky and clouds is mixed inside |
| "Improved Transparency" (video option) | extra targets | three passes with other outputs: `OIT_DEPTH_BOUNDS`, `OIT_TRANSMITTANCE`, `OIT_ACCUMULATE` | the same, other samplers and counts |

- Which defines, blocks, samplers and inputs each of the 34 and 35 programs has stands in `data/core-shader-kit/pipelines.json`, read out of the two clients.
- Rewrite a program from the vanilla file of the new version and bring only your function over. Patching the old file leaves the interface wrong in places that compile.
- **A program that compiles can still draw nothing**: a wrong number between the stages and the old direction of depth gave a silent log and an empty world.
- With `OIT_ALPHA_ONLY` a program must call `executeAlphaOnlyPhase(gl_FragCoord.z, alpha)` instead of writing a colour, with `OIT_ACCUMULATE` pass its colour through `sampleColorForAccumulation`. Without these branches everybody who has the option on loses all packs.
- To replace `Normal` in terrain, use `normalize(cross(dFdx(pos), dFdy(pos)))` in the fragment shader, or a UV marker (section 5).
- One pack for several versions: overlay folders in `pack.mcmeta` (`"overlays": {"entries": [{"directory": "from_26_3", "min_format": [97, 0], "max_format": 103}]}`). Put **no** shader where every version looks, or versions you did not think of read it.

### Screen effects of your own (26.3 and later)

`/posteffect add PLAYER ns:name`, `remove`, `clear`; Paper: `Player#postEffects()`. The file is `assets/ns/post_effect/name.json`, its shaders lie in `assets/ns/shaders/post/`. It runs on the finished picture of the world, before the HUD. `minecraft:end_of_frame` is always on while the pack is loaded: one look for a whole server, no command.

- From outside a chain may use only `minecraft:main`, as picture and with `"use_depth_buffer": true` as distance: `0.05 / depth` blocks.
- Own targets keep their content between frames with `"persistent": true`; that is how the kit's `clock` step knows when an effect began. Without it an effect jumps in and out, because the command has no fade.
- Uniform values stand in the JSON; the server cannot send numbers. Two strengths are two files.
- Do not name the game's `screenquad` or `screentriangle`: each version has another one. Bring your own three lines (`data/core-shader-kit/26/post/screen.vsh`).
- Mojang warns that the command may be redesigned.

## 11. Iris packs and render mods

- Iris packs are a separate format (`shaders/` with `gbuffers_*`, `composite`, `shadow`). Core-shader knowledge about files and uniforms does not carry over. Install the Iris and Sodium builds that name your exact Minecraft version.
- Sodium's internals are not an API. Its licence also restricts reuse; link to it instead of copying.
- Fabric and NeoForge: follow the rendering documentation for the exact version. Client-only code belongs in the client source set.
- Veil adds framebuffers and post-processing for mod developers. Check that a build exists for the target version before you propose it. Canvas is no longer developed for current versions.

**The kit's own effects beside these mods**

| Feature | Sodium 0.8.15 | Iris 1.10.8 with Sodium 0.8.14, no shader pack | Iris with a shader pack |
|---|---|---|---|
| text, HUD, images, gauges, overlays | works | works | not tested; the shader pack may replace these shaders |
| world effects, `sky_display` | works | works | not tested, expect them to break |
| items, armour, glow | works | works | not tested, expect them to break |
| `sky_moods` | works; Sodium logs "modifies shader include files" | the same | not tested, expect it to break |
| `arena_light`, fog of a boss bar | not tested | not tested | not tested |
| A module that replaces `core/terrain` | terrain part ignored, rest works; Sodium logs "replaces terrain shaders" | the same | not tested |

Tested in the 1.21.11 client with Fabric Loader 0.20.1 and software rendering, the steps of the self-test compared with the plain client; `slash` was too short for the screenshots and is not confirmed with the mods. Hardware graphics cards were not tested.

## 12. Safety

- No fast full-screen flashing. Give strong effects an off switch in one config include.
- Loops need a fixed bound. Guard `pow` against negative bases and divisions against zero.
- Do not imitate trusted UI, and do not copy shader code whose licence does not allow it.

## Sources

- Mojang client jars 1.21.11, 26.2, 26.3 and 26.4.1 (found through `piston-meta.mojang.com`), including official mappings for 1.21.11
- [Fabric rendering concepts](https://docs.fabricmc.net/develop/rendering/basic-concepts)
- [Iris](https://github.com/IrisShaders/Iris), [Sodium](https://github.com/CaffeineMC/sodium), [Veil](https://github.com/FoundryMC/Veil)
