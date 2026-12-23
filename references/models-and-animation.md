# Models And Animation

Use this reference with `mc:model`. To design, shape, texture, rig or animate a model, read the [Model craft playbook](model-craft-playbook.md) first; this page covers runtimes, exporters and studio tools. Choose the runtime first; a Blockbench project or model JSON does not determine how Minecraft renders or animates it.

## Finished Models To Download

Compare the wish with this list before you model. The files are not in the installed kit: `mckit.py get kill-effects` fetches one into a project,
and every zip has a README with the installation. Address by hand: `https://salyys1.github.io/minecraftkit/downloads/` + name.

| Wish | File | Needs |
|---|---|---|
| kill effects: ground shark, gate of the damned, lotus, black hole, sword from the sky | `kill-effects.zip` | vanilla, two packs |
| Christmas furniture: tree, fireplace, sleigh, table, chair, train and more | `christmas-furniture.zip` | vanilla, two packs |
| animated villagers: bear baker, cat angler, moon rabbit with lanterns, toad drummer, buffalo guard | `five-npcs.zip` | BetterModel |
| bosses with skills: storm dragon, stone colossus, road-works giant, buffalo warlord, nutcracker king | see [boss-craft.md](boss-craft.md) | BetterModel, BossStage |

Paths such as `showcase/...` and `site/...` in the guides mean the [repository](https://github.com/SalyyS1/minecraftkit), not the installed kit.

## Runtime Matrix

| Runtime | Client mod | Delivery | Main use |
|---|---:|---|---|
| vanilla item/block model | no | resource pack | static/custom item and block appearance |
| display-entity animation | no | data pack/functions plus optional resource pack | server-driven transforms and vanilla-client models |
| Animated Java | no runtime mod | generated data/resource packs | Blockbench-authored display animation |
| GeckoLib 5 | yes | loader mod + model/animation resources | client-rendered entity/item/block skeletal animation |
| AzureLib | yes | loader mod + resources | separate GeckoLib-4-derived animator ecosystem |
| playerAnimator | yes | client library | player pose layers |
| EMF/ETF | yes | client mods + compatible packs | OptiFine-style entity model/texture features |
| ModelEngine | no client mod, pack required | commercial server plugin + per-viewer projection | modeled server entities/bones/animations |
| BetterModel | no client mod, pack required | open source Paper plugin, reads `.bbmodel` directly and writes the pack | animated NPCs, pets and bosses without a paid engine |

Do not describe GeckoLib/AzureLib as server-only resource packs. Do not describe display animation as client skeletal rendering.

## Blockbench Contract

Blockbench is an authoring and plugin host. Pin:

- Blockbench version and native bbmodel/project format;
- model format/codec and exporter/plugin version/checksum;
- Java/Bedrock/OptiFine/generic coordinate convention;
- target game, loader/runtime and resource/data-pack formats;
- texture sources/licenses and generated asset manifest.

Relevant extension surfaces include plugin lifecycle, `Codec`, `ModelFormat`, project, cube/mesh/group, animation/keyframe and Molang concepts. Blockbench plugins are executable JavaScript; never auto-install/execute registry entries during research. Inspect source, permissions, checksum, supported Blockbench range and license first.

## Authoring Worksheet

```text
edition/game/loader:
runtime and exact version:
Blockbench + exporter version:
coordinate axes, units and origin:
pivots and bone hierarchy:
texture atlas/resolution/UV rules:
animations, loops, controllers, transitions and keyframes:
events: sound, particle, function/custom callback:
runtime identifier map:
hitbox/collision authority:
LOD/culling/update budget:
fallback visual:
```

Normalize and validate model, bone, locator, variant and animation IDs. Keep stable gameplay IDs separate from authored/render identifiers.

## Animated Java

Animated Java exports Blockbench work into Minecraft data/resource-pack behavior using display entities. Pin the exporter and required Blockbench version. Function/script keyframes execute within server/data-pack permission context and need review.

Budget display count, summon/removal, transform update rate and per-viewer visibility. Test reload, interrupted animation and cleanup. Custom textures/models still require a pack even if some vanilla assets do not.

## GeckoLib 5

GeckoLib 5 provides loader-specific client animation/rendering for entities, items and blocks. Pin GeckoLib major, Minecraft, loader and Java; GeckoLib 4 examples are not interchangeable.

Design per-instance animatable identity, cache lifecycle, controller concurrency/priorities, network synchronization and keyframe side effects. Sound/particle/custom callbacks must run on the correct side and be deduplicated against prediction/replay.

## AzureLib And Player/Entity Features

AzureLib is a separate GeckoLib-4-derived system with its own animator/controllers; use only on its exact supported line. playerAnimator, EMF and ETF inject into sensitive client render paths and may conflict with cosmetics, armor, first-person, shaders and renderer replacements. Test the whole client mod stack.

## ModelEngine Integration

For the authorized ModelEngine R4.1.0 artifact, use the verified API catalog rather than implementation bodies. Prefer the public facade/provider, modeled entity/active model, animation handler, bone/behavior/render and viewer APIs. Bind through an owned adapter so plugin readiness, reload and absence do not leak across gameplay code.

ModelEngine bones/viewer entities are projections. Rebuild them from stable server state after reload; clean forced viewers; profile packet volume, bones, culling and LOD. Match the paid artifact with its generated resource pack.

## BetterModel In Short

Checked with BetterModel 2.2.0 on Paper 1.21.11, Java 21. Versions from 3.0.0 on need Java 25.

- Models go to `plugins/BetterModel/models`. At start the plugin writes `plugins/BetterModel/build.zip`, the resource pack for the players.
- `/bettermodel test <model> <clip> <player> <x y z>` plays one clip once and removes the model. It also works from the console, which makes it the quickest check of a new file.
- Files in format 4.10 with linear and `step` keys, bones scaled to 0, glow textures and cutout planes play as in the web viewer.
- Every bone is one display entity per viewer. Five characters with 37 to 52 bones side by side are fine; a crowd needs simpler models.
- The bone prefix `h_` lets the head follow the look direction.

## Furniture In Vanilla

A resource pack and a data pack are enough for furniture that players place, click, sit on and pick up. Worked example: `showcase/cast/build.py` in the repository (twelve pieces, 1.21.11), also in `source/` of `christmas-furniture.zip`.

**Which entity does what**

| Job | Use | Note |
|---|---|---|
| Look | `item_display`, one per part that moves or switches | no more parts than needed: each one is an entity |
| Click, strike | `interaction`, width and height in blocks | make it 0.02 wider than the barrier inside, or the click hits the block |
| Collision | barrier block | none where a player sits |
| Light | `light` block, only if the block is air | `light_emission` in the model glows but lights nothing around it |
| Memory of the blocks | `marker` with a tag at every barrier and light | lets the remove function clean up without coordinates |
| Belonging together | the same number in one score on all entities of a piece | two pieces side by side stay apart |

**Coordinates.** `model_kit.item_model(kit, bones, center=...)` writes a part, shrinks it into the -16..32 box and returns the factor.

- The middle of the model box (8, 8, 8) sits exactly on the display entity. Put `center.y / 16` into `translation` and the factor into `scale`.
- An item display draws its model turned by 180 degrees. So the north face of the model looks where the entity looks, and every `translation` and rotation must be turned as well: x and z change sign.
- Export all parts of a piece with the same centre and factor. Then a `composite` item definition of the same parts is the inventory icon.
- Model right, up, back equals `^-x ^y ^-z` when the function runs `rotated` to where the piece looks.

**Movement**

| Movement | Way | Server cost |
|---|---|---|
| Fire, falling snow, fairy lights | `flipbook`: texture strip with `.mcmeta` | none |
| Door, lid, jaw, bell | sample the clip every 2 to 5 ticks, `data merge entity @s {start_interpolation:0,interpolation_duration:N,transformation:{...}}` | only while it moves |
| Train on a ring | one display centred on the ring, a turn of 45 degrees every 15 ticks | one line per step |

- The client interpolates rotations along the shortest way: a step must stay below 180 degrees.
- Interpolating the *position* on a circle cuts the corners. Turn the part around the centre of the circle.
- An animated texture has one clock for the whole world. It cannot start on a click; swap the item model instead.
- Select moving pieces by a tag in the tick function, not all pieces.

**Placing.** Item: `item_frame` with `entity_data={id:"minecraft:item_frame",Tags:[...],Invisible:1b}` and your `item_model`. An advancement on `item_used_on_block` with `match_tool` and `custom_data` runs a function as the player: read `Rotation[0]`, find the tagged frame, test the blocks with `#minecraft:replaceable`, summon, kill the frame. If there is no room, give the item back with the same loot table.

**Clicks.** Advancements `player_interacted_with_entity` and `player_hurt_entity` with `"nbt": "{Tags:[...]}"`. In the function: `advancement revoke` first, then `execute as @e[type=interaction,...] if data entity @s interaction`, and remove that data. Ask for two strikes to pick up; one strike happens by accident.

**Whole clips.** `scripts/clip_pack.py` plays any clip of a `.bbmodel` with item displays, no plugin: one per moving bone, a command only where the movement bends. Keep it to about 20 moving parts. To show a clip inside a directed scene use `scripts/cutscene_kit.py`, an actor with `model`.

- `clip_pack.py check MODEL.bbmodel` first: cost of every clip and what would look wrong. Then `clip_pack.py pack OUT MODEL.bbmodel --clips idle,wave`, and `/execute positioned X Y Z rotated YAW 0 run function clips:play/MODEL/CLIP`.
- Give clips and groups plain names first ([naming.md](naming.md)): they become ids. Ids are the names in a-z and 0-9; the report prints them. Names in Chinese or Japanese become `clip`, `clip_2`: choose with `--clips "走る=run,待機=idle"`.
- A display can turn and stretch a part but not shear it. `up to 2.0 units off` in the report is the worst corner of that part, 16 units are a block; below 1 unit nothing is said. Cure: scale all three axes alike above a turned bone.
- Molang of time (`math.sin(query.anim_time * 90) * 30`) works. Values that only a running game knows (`variable.x`, `query.ground_speed`), chance and bezier curves are named in the report: bake those clips in Blockbench. Meshes stay out; rebuild them from cubes.
- `clip_pack.py kill` makes kill effects, with a mannequin that wears the skin of the player who died (contract: README of `kill-effects.zip`).

**A kill effect with a victim.** `test_player.py` is a second player in plain Python; `NAME` is you, in the game. Test server with `online-mode=false`:

```sh
python <skill-root>/scripts/test_player.py stay Victim --server localhost --respawn 6     # stays, comes back 6 s after each death
```

1. In the game as operator: `/difficulty peaceful`, or a monster takes the kill. `/scoreboard players set NAME kill_effect.pick 1` chooses the effect.
2. Stand 5 blocks beside a flat place and `/tp Victim X Y Z YAW 0` there, feet on a block.
3. `/damage Victim 100 minecraft:player_attack by NAME` counts as your kill. `/kill Victim` has no killer, so no effect plays. "Target is invulnerable" means that the victim is dead or came back a moment ago.
4. Watch, press F2. After the line `respawned` the victim stands at the spawn: go on with step 2. Choose the seconds longer than the clip, then nobody appears in the picture.
5. Ctrl+C in the terminal: the victim leaves.

Two facts from there: a scale modifier on a player survives the respawn, remove it by hand; glowing item faces are still darker on the sides unless a shader stops it.

**Sitting.** `ride <player> mount <display>`; sneaking stands up. Test a free seat with a function that runs `execute on passengers run return 1`.

## Budgets

Define caps for texture bytes/dimensions, cubes/meshes, bones, keyframes, animation duration, concurrent controllers, display elements, particles/sounds and per-viewer update bandwidth. Use culling, visibility range, LOD/update tiers and shared immutable frames.

## Security And Provenance

- Do not copy commercial models, default vendor packs or marketplace assets.
- Treat bbmodel/JSON/textures/plugins/exporters as untrusted input.
- Reject path traversal, oversized/recursive structures, non-finite transforms and invalid identifiers.
- Pin every tool/runtime dependency and retain asset author/license/checksum.
- Do not let model/function keyframes execute arbitrary commands without an allowlist and server authorization.

## Validation

Test static format validation, exporter reproducibility, exact runtime load, resource reload, animation transitions/interruptions, culling, transforms/pivots, hitbox separation, join/respawn/world change, unload/disable cleanup and fallback. For client mods, include renderer/shader/cosmetic compatibility.

## Tools In The Kit

For a new, good-looking model follow `model-craft-playbook.md` and write it with `scripts/bbmodel_writer.py`. The tools below help around that work. They run through the MCP server or `python scripts/mckit.py tool run NAME --json '{...}'`; look up arguments with `tool find`.

| Need | Tool | Know before you use it |
|---|---|---|
| Overlapping cubes, flickering faces, sizes Minecraft rejects | `mc_studio_audit_3d_geometry` | names the cube pairs; run it on every model |
| Turntable, animation or growth-stage preview | `mc_studio_render_blockbench_gifs` | also returns a contact sheet: look at it |
| Compare two versions of a model | `mc_studio_judge_model` | fixed rules, not proof of beauty; use it for "better or worse", never as the goal |
| Repair somebody's `.bbmodel`: floating cubes, pivots, texture scale | `mc_studio_remake_model` | works on a copy; start with `mode="diagnose"` |
| Voxel figure from front, side and top drawings | `mc_studio_voxel_sculpt_3d` | good for totems, masks and idols; the drawings decide the quality |
| Placeholder or starting point | `mc_studio_generate_3d_asset`, `mc_studio_prompt_to_3d` | ready-made presets (`action="list"`); the prompt tool only matches words to a preset. Tell the user when a result is a preset |
| GeckoLib files, Blockbench plugin | `mc_studio_export_bb_plugin` | test the export in the real loader |

A high score with a dull silhouette is still a dull model. Judge by the pictures, next to professional work.

## Primary References

- [Blockbench formats](https://www.blockbench.net/wiki/blockbench/formats/)
- [Blockbench plugin development](https://www.blockbench.net/wiki/docs/plugin/)
- [Animated Java](https://github.com/Animated-Java/animated-java)
- [GeckoLib](https://github.com/bernie-g/geckolib)
- [AzureLib](https://github.com/AzureDoom/AzureLib)
