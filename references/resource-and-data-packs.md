# Resource packs and data packs

For Minecraft Java 1.21.11. Everything marked *(seen)* was observed in a real 1.21.11 client or server;
quoted messages are the game's own log lines.

**Weapons with effects, 3D armour, animated items, drawn menus, a HUD:** do not start by hand. Describe them in one JSON
file and run `scripts/pack_kit.py`; see [Menus, HUD and effects](gui-hud-and-vfx.md). This file explains the formats below it.

## 1. Decide first

| You want | Do this | Not this |
|---|---|---|
| A new look for one item | `item_model` component, file in `assets/<ns>/items/` | model `overrides` or a CustomModelData number: ignored since 1.21.4 |
| A look that changes | item definition nodes: `select`, `condition`, `range_dispatch` | several items swapped by a function |
| Worn armour | `equippable.asset_id` and `assets/<ns>/equipment/<id>.json` | recolouring leather armour |
| Wings, a cape, fins | a `wings` layer in the same equipment file: real 3D that follows the back | an item display that chases the player |
| A 3D hat | `equippable` with `slot: "head"` and **no** `asset_id`; the item model is drawn on the head | an equipment texture |
| A drawn menu background | bitmap font glyph in the container name | replacing `generic_54.png`, which changes every chest |
| Buttons, text fields | a dialog, see [Dialogs](dialogs-and-client-actions.md) | a chest menu without a plugin: players can take the items |
| A HUD | glyphs in the action bar and boss bar name; for screen corners `core_shader_kit.py` | a scoreboard full of spaces |
| Slash and impact effects | item displays that show one picture per tick, `pack_kit.py` effects | an animated texture: it has one clock for the whole world and cannot start on a hit |
| Weapons that move in first person, a crate opening as a scene | [weapons in the hand and crates](weapons-in-hand-and-crates.md) | a mod |
| A decorative block | `item_display` + barrier + `interaction` | see the table in section 8 |
| A lock that takes a custom item | vault block with `config.key_item` | functions that poll the inventory |
| An action when a player does something | hidden advancement with `rewards.function` | a tick function that checks everyone |

## 2. pack.mcmeta

| | 1.21.11 | 26.2 | 26.3 |
|---|---|---|---|
| resource pack | 75.0 | 88.0 | 97.1 |
| data pack | 94.1 | 107.1 | 121.0 |

Always read `pack_version` in `version.json` inside the target `client.jar`; never derive it from a plugin version.

```json
{"pack": {"description": "My pack", "min_format": [75, 0], "max_format": 75}}
```

- A list is exact, `[major, minor]`. A plain number means minor 0 in `min_format` and *any* minor in `max_format`.
- Resource format 65+ and data format 82+ **require** both fields. `pack_format: 75` alone: *(seen)*
  "Pack declares support for version newer than 64, but is missing mandatory fields min_format and max_format".
- Only new games: do not add `supported_formats`. *(seen)* "Pack key supported_formats is deprecated starting from pack format 65."
- Range reaches below 65: `supported_formats` and `pack_format` are needed again. *(seen)* "require a supported_formats field".
- Ship resources and data as two packs. They have different format numbers and only one `pack.mcmeta` fits in a pack.

### Overlays

One zip, several versions. The base folder holds what is common; each overlay holds only files that differ.

```json
{"pack": {"description": "My pack", "min_format": [75, 0], "max_format": 88},
 "overlays": {"entries": [{"directory": "v88", "min_format": 88, "max_format": 88}]}}
```

`v88/assets/...` mirrors the normal tree. Directory names: `a-z 0-9 _ -`. *(seen)* in a test with four overlays:

- Overlays outside the range are skipped; when two match, the **later entry wins**.
- An overlay file **replaces** the base file completely. This includes `lang/*.json`: keys that exist only in the
  base file showed up as raw keys. Copy the full language file into the overlay.

Do not widen a range you have not started the game with.

## 3. Folders

```
resources.zip                          data.zip
  pack.mcmeta  pack.png                  pack.mcmeta
  assets/<ns>/                           data/<ns>/
    items/          which model, when      function/  loot_table/  recipe/  advancement/
    models/item/    shape                  enchantment/  painting_variant/  jukebox_song/
    textures/item/  pixels                 item_modifier/  predicate/  dialog/
    equipment/      worn layers            tags/item/  tags/block/  tags/function/
    font/  lang/  atlases/  sounds/
```

- Data folders are singular (`function`, `loot_table`, `tags/item`). Plural names are ignored without a message.
- Names: the thing in one to three words, `chair`, `chair_2`, no hashes, no frame letters. `names_kit.py check PACK` says what stands out ([naming.md](naming.md)).
- Lower case only. *(seen)* "Invalid path in pack: ...Upper.png, ignoring".
- Zip the contents, not the folder: `pack.mcmeta` must be at the top.
- `/reload` rereads functions, loot, recipes, advancements, tags. Enchantments, painting variants, dimensions and
  other registries need a server restart.

## 4. Items

```json
assets/demo/items/coin.json
{"model": {"type": "minecraft:range_dispatch", "property": "minecraft:count", "normalize": false,
  "entries": [{"threshold": 8, "model": {"type": "minecraft:model", "model": "demo:item/coin_few"}}],
  "fallback": {"type": "minecraft:model", "model": "demo:item/coin"}}}
```

Give it with `give @s gold_nugget[item_model="demo:coin"]`.

| Node | Properties in 1.21.11 |
|---|---|
| `condition` | `broken` `bundle/has_selected_item` `carried` `component` `custom_model_data` `damaged` `extended_view` `fishing_rod/cast` `has_component` `keybind_down` `selected` `using_item` `view_entity` |
| `select` | `block_state` `charge_type` `component` `context_dimension` `context_entity_type` `custom_model_data` `display_context` `local_time` `main_hand` `trim_material` |
| `range_dispatch` | `bundle/fullness` `compass` `cooldown` `count` `crossbow/pull` `custom_model_data` `damage` `time` `use_cycle` `use_duration` |
| others | `model` `composite` `special` `empty` `bundle/selected_item` |

Top-level options: `hand_animation_on_swap`, `oversized_in_gui`, `swap_animation_scale`.

- `custom_model_data` has four typed lists: `floats` (range), `flags` (condition), `strings` (select), `colors` (tints).
  Pick the entry with `"index"`. Prefer strings: `"spring"` explains itself, `3` does not.
- "Hold to charge": give the item `consumable` with a long `consume_seconds`, then use `using_item` and
  `use_duration` with `"scale": 0.05`, which turns ticks into seconds. `"animation": "none"` keeps it in view.
- `context_dimension` plus `local_time` (`"pattern": "MM"`) makes seasonal looks without any function.
- Always add `fallback`; without it an unmatched value shows the missing model.
- Item frames keep only one item, so a `count` look is always the single one there *(seen)*.
- Base item: choose one without its own right-click. A model on a spear also gets the spear's two-handed pose *(seen)*.

### Model rules the client enforces *(all seen)*

| Mistake | Result |
|---|---|
| element corner outside -16..32 | whole model dropped: "Failed to load model" |
| element without faces | whole model dropped |
| face uses `#slot` that is not in `textures` | "Unable to bake item model" |
| item **and** block textures in one model | "Unable to bake item model": since 1.21.11 `item/` and `block/` are two atlases |
| block model with an `item/` texture | "Rejecting block model ... sprites from outside of supported atlas" |
| texture outside `item/` and `block/` | "Missing textures in model", unless `atlases/items.json` lists the folder |
| block texture 10x10 | "limits mip level from 4 to 1" for the *whole* atlas; keep sides at multiples of 16 |

Element rotation is free now: `{"origin": [8,8,8], "axis": "y", "angle": 130}` or `{"origin": [8,8,8], "x": 30, "y": 20, "z": 10}`.
`light_emission` (0-15) per element makes flames and gems glow.

### Hand poses for a weapon drawn upright (Y axis)

Vanilla tools are drawn on the diagonal. For an upright model subtract 45 degrees from vanilla's Z angle: third person
`[0, -90, 10]`, first person `[0, -90, -20]`. Third person `[0, -90, -20]` raises the tip, which looks better on long
weapons. A 48-unit weapon needs a scale near 0.6 in third person and 0.32 in first person. Lanterns and other hanging
things: third person `[80, 0, 0]`. The game limits translation to +/-80 and scale to 4. In the GUI use `[0, 0, -45]` with `"gui_light": "front"`; in frames
`[0, 180, -45]`, because `fixed` shows the back.

For a head item, scale 1.6 makes one model unit one skin pixel, and the head fills 4..12 on every axis.

## 5. Pixel art that holds up

1. Write 5-6 step ramps by hand. Shadows move towards purple or blue, lights towards yellow. Only use ramp steps.
2. Silhouette first: view the item at 16 px in one colour. If two items look the same, change the outline.
3. Light from the top left, one direction for the whole pack. Outline each cell with the darkest step of its own ramp.
4. Keep patterns quiet. On 64x32 armour, large plates with a few accents read well; a pattern on each pixel is noise.
5. Icons on same-coloured slots vanish. Make slots one step darker than the item.
6. A sprite can become a 3D model: give every cell a thickness, merge equal neighbours into cuboids, skip hidden
   sides, and map each side to the edge pixels of the same sprite (`Model.extrude` in `scripts/pack_art.py`).
7. Look at everything enlarged *and* in the game. Flat previews hide wrong poses, glint and slot contrast.
   The enchantment glint tints pale items purple: `enchantment_glint_override=false`.

## 6. Worn armour

```json
assets/demo/equipment/frost.json
{"layers": {"humanoid": [{"texture": "demo:frost"}], "humanoid_leggings": [{"texture": "demo:frost"}]}}
```

Textures: `textures/entity/equipment/humanoid/frost.png` (helmet, chestplate, boots) and
`.../humanoid_leggings/frost.png`, both 64x32. Boxes unfold like a skin: head at 0,0; body at 16,16; arm at 40,16;
leg at 0,16. The left limbs mirror the right ones. Item: `equippable={slot:"chest",asset_id:"demo:frost"}`
plus `item_model` for the icon. Larger sheets with the same 2:1 shape also work.

- **Wings layer** *(seen)*: `"wings": [{"texture": "demo:frost"}]` reads `textures/entity/equipment/wings/frost.png` (64x32).
  Each side is one 10x20x2 box at 22,0: outer face at 36,2, inner face at 24,2. Transparent pixels are holes, so any outline
  works. It needs no `glider` component and swings with the body.
- **Moving light on worn armour** *(seen)*: equipment textures cannot be animated, but trims are sprites of the `armor_trims`
  atlas, and atlas sprites can. Add `{"type": "minecraft:single", "resource": "demo:trims/entity/humanoid/frost_glow_demo"}` to
  `assets/minecraft/atlases/armor_trims.json` (several packs merge), give that texture an `.mcmeta` with `width` 64 and `height` 32,
  and register `trim_pattern/frost_glow` (`asset_id: "demo:frost_glow"`) and a `trim_material` with `asset_name: "demo"`.
  The sprite name is `<pattern>_<asset_name>`. Trim registries load at server start only.
- **A trimmed chestplate with a wings layer draws the trim on the wings too** *(seen)*: without a sprite under
  `trims/entity/wings/` the whole wing is magenta. This also hits vanilla trims that a player adds.
- `equippable` **without** `asset_id` in slot `head` draws the item model on the head: any 3D shape, follows the head exactly.
- Vanilla cannot attach 3D shapes to arms, legs or chest. Honest options: the wings layer; a model in the off hand, which
  follows the left arm and costs that slot; an item display riding the player, which does not follow the limbs, needs a rotation
  update each tick and is visible to its wearer.

## 7. Fonts and tooltips

```json
assets/demo/font/gui.json
{"providers": [
  {"type": "space", "advances": {"\ue001": -28, "\ue002": -189}},
  {"type": "bitmap", "file": "demo:font/menu.png", "height": 200, "ascent": 29, "chars": ["\ue010"]}]}
```

- `file` needs `.png`. A glyph is at most 256x256. `ascent` may not exceed `height`; it may be negative. All `chars` rows are
  equally long; fill gaps with `\u0000`. A character listed twice is logged as "Codepoint ... declared multiple times".
- A bitmap glyph moves the cursor by its drawn width + 1. "Drawn" means the last column with any alpha above 0, so a picture
  with an empty right edge is narrower than its cell. One pixel with alpha 1 in the last column keeps frames equally wide.
- Text is drawn in the component's colour: use white for pictures. `"shadow_color": 0` stops a second dark copy.
- `ascent` is part of the font file. The same letters 20 px higher need a second provider, and taller cells, because of the
  `ascent <= height` rule.
- Use private-use characters (U+E000-F8FF) and your own font id. Two packs can then use the same character.
- Positions in menus, boss bars and the action bar: [Menus, HUD and effects](gui-hud-and-vfx.md).
- **Tooltips**: `tooltip_style="demo:frost"` reads `textures/gui/sprites/tooltip/frost_background.png` and
  `frost_frame.png`, each with an `.mcmeta`: `{"gui": {"scaling": {"type": "nine_slice", "width": 48, "height": 48, "border": 16, "stretch_inner": true}}}`.
  The sprite reaches 12 px beyond the text. Keep the body dark: item names keep their own colour.
- Advancement `background` is a texture id without `textures/` and `.png`: `demo:gui/advancements/backgrounds/x`.

## 8. Decorative blocks

| Technique | Use when | Cost |
|---|---|---|
| `item_display` + barrier + `interaction` | vanilla, tens of pieces, any shape | two entities each; pistons and explosions ignore them |
| Unused note block / mushroom / tripwire states | hundreds of pieces, with a plugin | real block, but a plugin must stop state updates |
| Item in an invisible item frame | flat signs, wall decoration | one per block face, players can pop it off |

Placing without a tick function: give an `item_frame` item with `entity_data={id:"minecraft:item_frame",Tags:["new"]}`.
A hidden advancement on `item_used_on_block` runs a function that finds the tagged frame, builds the piece there and
kills the frame. Picking up: `player_hurt_entity` on the `interaction`, then `if data entity @s attack`.
Both functions first `advancement revoke @s only <id>`, or they work once.

## 9. Data pack notes

- One table, many outputs: generate loot tables, recipe results, vault keys and icons from the same component map. A
  vault compares the whole stack, so a key with one different component does not fit.
- Match your own items by a tag you put there: `*[custom_data~{demo:{id:"coin"}}]` in commands,
  `"predicates": {"minecraft:custom_data": "{demo:{id:\"coin\"}}"}` in JSON. Base items are shared with vanilla.
- Only 14 components can be compared partly with `~` or under `predicates`, among them `custom_data`, `damage`, `enchantments`,
  `potion_contents`, `container`. For any other one `~` just asks "does it exist?" *(seen: `custom_model_data~{strings:["spring"]}`
  matched every season)*. Compare exactly with `=` in commands or `"components"` in JSON. A value for another component
  under `predicates` fails the whole file *(seen with `entity_data`)*.
- Recipe **ingredients** only know item ids or tags, not components. Do not make a recipe that needs a custom item; use a
  vault or an advancement.
- JSON is valid SNBT: `json.dumps` output can go straight into commands, item components and block data.
- Text: `{"translate": "item.demo.coin", "fallback": "Coin"}` stays readable without the resource pack.
- `summon item_frame` or `painting` from a function logs "Block-attached entity at invalid position" *(seen)* unless
  both `block_pos:[I;x,y,z]` and `Pos:[x,y,z]` are in the data. Relative positions need a marker and a macro:
  `execute positioned ~2 ~3 ~ summon marker run function demo:hang` stores `Pos` of `@s` with `execute store result storage demo:t p.x int 1 run data get entity @s Pos[0]`
  (same for y and z), then calls a function with storage whose line is `$summon item_frame $(x) $(y) $(z) {Pos:[$(x)d,$(y)d,$(z)d],block_pos:[I;$(x),$(y),$(z)],Facing:3b}`.
- Plants, petals and carpets pop off as items when the block below does not support them; place the soil first.
- Enchantments are plain JSON. List them in `#minecraft:non_treasure` to reach tables, villagers and loot.

### Music and sounds

In a project `mckit add scene` does all of this from a short description ([project workflow](project-workflow.md)). By hand:

```json
assets/demo/sounds.json
{"market": {"sounds": [{"name": "demo:market", "stream": true, "volume": 0.35, "attenuation_distance": 2048}]},
 "crackle": {"subtitle": "Fire crackles", "sounds": ["demo:crackle_1", "demo:crackle_2"]}}
```

- Files: `assets/demo/sounds/market.ogg`. Ogg Vorbis only: an mp3 with a new name stays silent.
  `ffmpeg -i in.mp3 -vn -c:a libvorbis -q:a 4 market.ogg`. Sounds of a place in mono: a stereo file has no direction.
- `"stream": true` for everything longer than a few seconds, otherwise the whole track lies in memory.
- `name` may point to a sound file of the game (`minecraft:records/cat`): the pack names it, the player has it. Never copy the file.
- `playsound demo:market music @s` starts at the player and **stays there**: he walks out of it after 16 blocks.
  `attenuation_distance` solves it. A volume above 1 in the command only widens the circle, below 1 it is quieter.
- The category decides which slider of the player counts: `music`, `ambient` for places, `block`, `voice`. Never play music as `master`.
- Nothing loops by itself. Give every player a clock: a score that counts down once a second, plays the track at 0 and starts again at
  the length of the track. Who leaves loses the sound but keeps the score: reset it with the statistic `minecraft.custom:minecraft.leave_game`.
- Always offer an off button: `tag @s add demo.quiet` and `stopsound @s music`.
- The game plays its own music on top. Silence it in `assets/minecraft/sounds.json`:
  `{"music.game": {"replace": true, "sounds": []}, "music.creative": {"replace": true, "sounds": []}}`.
- Places: once a second or slower `execute positioned X Y Z run playsound minecraft:block.campfire.crackle ambient @a[distance=..14] ~ ~ ~`.
  Good ones of the game: `block.campfire.crackle`, `block.bell.use`, `block.amethyst_block.chime`, `block.smoker.smoke`, `block.water.ambient`.
- Only music the user may use. Songs from the internet are somebody's work, on a small server too.

## 10. Delivery

1. Build the zip with fixed timestamps, so the same input gives the same SHA-1.
2. Host it over HTTPS; set `resource-pack`, `resource-pack-sha1`, and `resource-pack-id` in `server.properties`, or send it
   from a plugin. A new file needs a new hash; use a new URL too, because proxies cache.
3. Handle declined and failed states. A client saying "loaded" is not proof; never use it as a permission check.
4. ViaVersion translates packets, not pack files. Bedrock through Geyser needs its own pack.
5. Never ship vanilla textures, sounds or somebody else's assets, and treat packs you receive as untrusted zips.

When merging packs, look for the same path in both. Language files and `sounds.json` merge across *packs*; models, item
definitions and textures do not, and the higher pack wins silently.

## 11. Test recipe

```
python scripts/pack_check.py resources.zip --with data.zip --vanilla client.jar
python scripts/pack_check.py data.zip --with resources.zip --vanilla client.jar
```

`pack_check.py` finds missing models, textures and parents, wrong folders, upper case, format mistakes, atlas mixing,
font and nine-slice errors, unused files, and names the data pack uses that the resource pack lacks. Then in the game:

1. Start with a new world and only your packs. Search `latest.log` of client **and** server for your namespace, `ERROR`
   and `WARN`. Zero lines is the goal; magenta-black models always have a line there.
2. Hold every item in first person and third person (F5), hang it in a frame, drop it, put it in the off hand.
3. Wear each set; look at the seams at the back and under the arms.
4. Open the menu at GUI scale 2, 3 and 4. Hover a long name to see the tooltip stretch.
5. Craft every recipe: a crafter block, filled by command and powered, does it without clicking.
6. Take every loot table once, open each vault with the right key and with the wrong key.
7. Join without the resource pack: names must still be readable.

## 12. Other tools in this kit

`pack_kit.py`: weapons, effects, armour, animated items, menus, HUD from one description. `pack_art.py`, `pack_weapons.py`,
`pack_armour.py`, `pack_items.py`, `pack_vfx.py`: the drawings behind it, each with a `sheet` command to look at them.
`mc_aseprite_draw_sprite`, `mc_aseprite_export_pack_asset`: draw in Aseprite and export
([guide](../docs/aseprite-resource-pack-pipeline.md)). `mc_studio_generate_2d_or_ui_pack` with `{"preset": "list"}`:
generated sprites and UI packs to start from. `mc_studio_compile_multiversion_pack`: one zip for several versions.
`mc_pack_deploy_custom_content`: item configs for Nexo, CraftEngine and ItemsAdder; run `plan` before `apply`
([guide](../docs/custom-content-deploy.md)). Shapes and animation: [Models](models-and-animation.md).
