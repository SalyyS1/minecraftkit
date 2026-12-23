# Minimap, Waypoints And Wardrobe Without A Mod

How to give unmodded 1.21.11 players a real minimap, a full-screen world map, markers in the world with a guiding path, and a character creator. Tools: `scripts/hud_map.py` and `scripts/wardrobe_kit.py`. Both build on `scripts/core_shader_kit.py` (features `minimap`, `waypoints`, `wardrobe`); read `core-shader-effects.md` first for triggers, merging and players without the pack.

Checked in a running 1.21.11 client on Paper 1.21.11 with software rendering. Section 9 says what was not tested.

## 1. Choose

| The server wants | Use | Not |
|---|---|---|
| A map in the corner that scrolls smoothly | `hud_map.py`, section 3 | one picture per position (jumps, thousands of glyphs) |
| Direction to a few places, no pack | vanilla locator bar, section 6 | a shader |
| Icon at the target, through walls, with distance | `waypoints`, section 5 | a glowing entity: it must be loaded, 100 blocks at most in practice |
| Way on the ground | `waypoints`, routes from the map file | particles every tick for every player |
| Clothes, hair, skin tone on real players | `wardrobe_kit.py`, section 7 | changing the player's skin: needs a signed skin from Mojang's servers |
| A costume with a real 3D shape on the head | item model on the head, `resource-and-data-packs.md` | the wardrobe: it has flat boxes only |

## 2. What the client can see

The whole design rests on these facts of 1.21.11.

| Value | Text in the GUI | Text display in the world | Armour (`core/entity`) |
|---|---|---|---|
| Camera position | yes: `CameraBlockPos`, `CameraOffset` in `globals.glsl`, new every frame | yes | yes |
| Where the camera looks | **no** | yes: `ModelViewMat` holds the rotation | yes |
| Game time with partial ticks | `GameTime` x 24000 | yes | only if `globals.glsl` is imported |
| Daylight | `Sampler2`, pixel (0, 15): no lamp, full sky | the same | the same |
| Window and GUI size | `ScreenSize`, `ProjMat` | window only | no |
| Numbers from the server | colour 24 bits, **position of the line** 23 bits | colour, `text_opacity` 8 bits | `dyed_color` 24 bits |

- So the minimap needs no position from the server. It scrolls with every frame, at any distance from 0 0.
- The camera is not the player: in third person the map centre lies up to 4 blocks behind, and a spectator sees the place of the watched player.
- **The position of a line is a data channel.** Invisible spaces move all glyphs of a line by K pixels and back. The shader puts each glyph where it belongs and reads K. One number for the whole line, while every glyph keeps its own colour.
- A marker in the world is a text display whose vertices the shader moves to the target. The display itself only has to be near the player, so targets outside the loaded chunks work.

## 3. Minimap in five minutes

```bash
H=<minecraftkit-root>/scripts/hud_map.py
python3 $H picture spawn.schem map.png --tint grass=#A7CE72     # look at the map alone
python3 $H example > hud.json                                    # enter map, places, areas
python3 $H look hud.json look.png                                # minimap, world map, markers, drawn offline
python3 $H build hud.json RESOURCES DATAPACK
```

```json
{"namespace": "hudmap", "minimap": {"slot": "top_right", "offset": [-6, 6], "size": 82, "frame": "round", "look": "wood"},
 "maps": [{"id": "spawn", "map": "spawn.schem", "origin": [0, 0, 0], "dimension": "minecraft:overworld", "title": "Spawn", "spawn": [0, 53, 38], "void": "#7EAACE"}],
 "places": [{"id": "market", "map": "spawn", "name": "Market", "icon": "shop", "color": "gold", "at": [20, 53, 10]}],
 "areas": [{"map": "spawn", "name": "Old square", "box": [-18, -18, 18, 18]}]}
```

- `map` is a `.schem` or, from Python, a `map_builder.Map`. `origin` is the world position of the map's 0 0 0, which is the **middle** of the schematic in x and z and its lowest layer in y. `spawn` is where routes start.
- One dimension per map. The picture is as old as the pack. `hud_map.py check RESOURCES` says whether a `.schem` or `hud.json` changed since then (exit code 1), `hud_map.py refresh RESOURCES` builds again only if so: run it after every change of the map.
- The map travels in a **hidden yellow boss bar of its own per player**, so no HUD, chat hint or other plugin in the action bar covers it. The pack makes the strip of yellow bars invisible: use another colour for your own bars. The bar of a player who leaves or hides the map is removed within seconds and made again when he returns. `"channel": "actionbar"` is the old way; there every other sender wins for a moment, and two loops flicker.
- Build this and the wardrobe into the same two folders if you like, in any order and again and again: each tool replaces only its own part, function tags are added up.
- `tint` takes `grass`, `leaf`, `water` as in `map_render.py`; use the biome's colours. `void` is the colour around an island.
- `always: true` keeps a place at the edge of the minimap when it is out of range. The tracked place always does that.
- `areas`: the first box that contains the player wins, so put small ones first.
- Icons: house shop quest crate portal tower food boat tree cave skull friend flag bed star. Colours and frame looks: ink wood gold paper red green blue violet teal pink stone snow.
- Names on the map use the kit's own pixel font: Latin letters with all Vietnamese accents, digits, ordinary signs. Other letters become the nearest ones and the build says so (`Straße` as `Strasse`, `Łódź` as `Lódz`, `Рынок` as `Rynok`). Stars and emoji are left out. Chinese, Japanese and Korean stop the build: add `"label": "Market"` to the place or map. Menus, messages and the area name are ordinary text and always show the real name.

**In an MCKit project** keep the configuration in `minimap/hud.json` with `"map": "../build/map/spawn.schem"`, build both parts into `extra/minimap` (`hud_map.py build minimap/hud.json extra/minimap extra/minimap`), then build the project. After a change of `map/spawn.py`: build the project, `hud_map.py refresh extra/minimap`, build again.

| Function or trigger | Effect |
|---|---|
| `NS:show`, `NS:hide` | minimap for this player. Call `show` when somebody joins |
| `/trigger NS.do set 6` | menu, no operator rights |
| `set 1` / `2` / `3` / `4` / `5` | world map / zoom 1 to 3 / map turns with the player / on and off / stop guiding |
| `NS:way/to/ID`, `NS:way/stop` | guide to a place. It survives teleports, death and a new login |
| `NS:locator/on`, `off` | the same places in the vanilla locator bar |
| tag `NS.quest` on an entity, `NS.party` on a player | moving marker |

**Cost.** A player who turns costs one function run and one packet per tick; a player who looks straight ahead two per second. The view is read from a marker entity, because `data get entity @s` on a player copies the whole player. For more than about 50 players use a plugin.

## 4. The line, for a plugin

`python3 hud_map.py strings RESOURCES` prints every character, its advance and the Java helpers. From Python `Kit(pack).minimap(yaw, "spawn", zoom=2, rotate=True, pins=[("mob", x, z)], track="market")` returns the finished component.

```text
K = yaw (10 bits, 1024 = one turn) | turn per tick + 64 (7 bits, 2/1024 turn) << 10 | game time % 8 << 17 | zoom - 1, 3 = world map << 20 | map turns << 22
line = plus(K) + [sheet, tiles, route, places, frame, letters, moving markers, player arrow, coordinates] + minus(K)
plus: U+F800 + i moves 2^i pixels right      minus: U+F820 + i the same way back      font mck:hud
```

- Order in the text is order on the screen. Send all tiles always; the shader drops those out of sight.
- `turn` and the time let the client continue the movement between two packets. Send one more line with `turn` 0 when the player stops, or the arrow drifts.
- A moving marker is `dot_NAME` with the colour `(x & 4095) << 12 | (z & 4095)`: right for targets up to 2048 blocks away.
- Only the action bar and boss bars work as carrier. Titles are scaled by 4, which destroys K.
- On a server with several maps the moving glyphs exist once per map (`dot_mob_summer`), because the world map needs the middle of its map.
- **Boss bar** (default of the data pack): the component is the name of a yellow bar that `hide_hud` hides, one bar per player. The game draws bars only in the upper third of the window, so keep it among the first three or four.
- Text at a slot in such a line: `kit.hud(text, "map_text", "bar")`. The source `bar` fits the action bar and every boss bar, whatever hangs above it.

## 5. Waypoints

| Glyph | Shows | Target from |
|---|---|---|
| `way_ID` | icon on a plate, name, distance | the pack |
| `beam_ID` | light beam, 180 blocks, hidden by hills | the pack; colour = colour of the beam |
| `route_ID` | arrows on the ground, moving towards the goal | the pack; the colour is the number of the arrow, `#000000`, `#000001` .. |
| `way_quest`, `way_danger`, `way_friend` | the same marker for a moving target, without a name | colour as in section 4, `text_opacity` = height / 2 + 48 |

```mcfunction
# a display at the eyes of the player, moved there every tick; `core_shader_kit.py commands PACK` prints the whole text
summon text_display ~ ~1.6 ~ {Tags:["way"],text:{...},background:0,brightness:{sky:15,block:15},line_width:4000,transformation:{...,scale:[0.1f,0.1f,0.1f]}}
```

- The marker has the same size at every distance: 2 window pixels per art pixel at 720p, 3 at 1080p. It does not follow the GUI scale, because text in the world cannot see it.
- Outside the view it waits at the edge with an arrow. Behind the player it stands at the lower edge, on the side to turn to. It fades between 8 and 3 blocks.
- **Who sees it.** The data pack cannot hide entities from other players. The shader shows a marker only if its display is within 3.4 blocks of the camera. Two players who stand together can see each other's marker, and at elytra speed it flickers. A plugin removes both problems: `setVisibleByDefault(false)` and `player.showEntity(...)`.
- **Third person** (F5): the display may also lie straight ahead of the camera, up to 4.8 blocks away. Free cameras do not show it.
- Do not let the display ride the player. On Paper a plugin's `teleport` can fail for a player with passengers.
- Routes are found in the map file: on foot, one block up, two down, no jumps, not through walls. The build stops if a place with an explicit `route` cannot be reached; other places simply get no arrows. `"route": false` turns them off, `"route": [x, y, z]` sets another start.
- A route starts at `spawn`. A player far away from it sees marker and beam, and arrows only near the route.
- **F1** hides minimap and world map. It does not hide marker, beam and arrows, because they are entities.

## 6. Vanilla locator bar

Since 1.21.6 any living entity with the attribute `waypoint_transmit_range` above 0 is a dot in the bar. It needs no pack; the pack only adds the drawings.

```mcfunction
summon armor_stand 20 53 10 {Tags:["shop"],Marker:1b,Invisible:1b,NoGravity:1b,attributes:[{id:"minecraft:waypoint_transmit_range",base:300}]}
waypoint modify @e[type=armor_stand,tag=shop,limit=1] style set mck:shop
waypoint modify @e[type=armor_stand,tag=shop,limit=1] color hex F6C64C
```

| | Locator bar | This kit's waypoint |
|---|---|---|
| Without the pack | works, square dots | nothing |
| Icon in the world, distance, name | no | yes |
| Per player | by range only, or by plugin | yes |
| Always visible | no: hidden for 5 seconds after experience changes and in some menus, replaces the experience bar | yes |
| Angle | 60 degrees to each side | everywhere |

- Style file: `assets/NS/waypoint_style/ID.json` with `sprites`, `near_distance` (default 128), `far_distance` (332). Sprites lie in `textures/gui/sprites/hud/locator_bar_dot/`. The first is used nearby, the last far away. White pixels take the colour.
- The chunk of the armour stand must be loaded; `locator/on` uses `forceload`, `locator/off` gives back only what it loaded. Chunk 0 0 of the overworld always stays loaded: the marker that reads the view stands there.

## 7. Wardrobe

```bash
W=<minecraftkit-root>/scripts/wardrobe_kit.py
python3 $W example cultivation > wardrobe.json  # themes: everyday cultivation vietnam knight winter
python3 $W menu wardrobe.json menu.png          # board, buttons and first look, before anything is built
python3 $W build wardrobe.json RESOURCES DATAPACK                                           # /trigger wardrobe.do set 9
python3 $W figures out.png --theme cultivation  # the ready looks, drawn by the shader
python3 $W code --hair bob --top hoodie --top-color violet       # numbers and /item commands
```

**Choose the theme of the server first.** It decides the list, the three ready looks (the first is what a new player wears) and the frame. Everything can be changed:

| Theme | Looks | Clothes for it |
|---|---|---|
| `everyday` | gardener, sailor, ranger | all cuts, new ones on the second page |
| `cultivation` | disciple, fairy, wanderer | robe with wide sleeves, wide sleeve blouse, long skirt, top knot, hair crown, bamboo hat |
| `vietnam` | aodai, scholar, farmer | ao dai with panels over trousers, turban, bamboo hat |
| `knight` | knight, ranger, guard | plate and lamellar armour, helmet, leg armour, iron shoes |
| `winter` | trapper, snowmaiden, ranger | quilted coat, fur hat, hood, padded trousers, fur boots |

```json
{"theme": "cultivation", "frame": {"board": "violet", "trim": "gold", "curtain": "pink", "carpet": "violet"},
 "cuts": {"top": ["robe", "ruqun", "coat", "none"]},
 "looks": {"monk": {"top_color": "orange", "bottom_color": "orange", "hair": "bald"}, "fairy": {"top_accent": "sky", "bottom_color": "sky"}},
 "words": {"title": "Tủ đồ", "robe": "Áo choàng", "random": "Ngẫu nhiên"}}
```

- `cuts`: 1 to 16 names per kind in your order; `code --help` lists them. More than 8 get a second page: press the tab again.
- `looks`: up to three names of ready looks, or your own; what a look leaves out comes from the ready look of that name, else from the first look of the theme. `frame`: wood jade lacquer stone frost violet, or four colours as above.
- `words` translates every tooltip; `example` prints the keys.
- Two themes in one pack do not work: a cut has one number for all players. Numbers never change, so a new theme keeps what players wear.

**What was possible, and what was chosen**

| Way | Result |
|---|---|
| Equipment layers with `dyeable` | true for everybody, but one colour per armour slot: four colours for a whole character |
| Shader that recolours marked pixels | any number of colours, but it must know them: the player's own skin carries no data |
| **Both together** (this kit) | four invisible-looking items in the armour slots; `dyed_color` is not a colour but six choices of 4 bits; the shader picks cut and colours from one sheet |
| Mannequin with `profile:{texture:"ns:entity/..."}` | a skin from the pack works for NPCs only, not for players. `NS:npc/gardener` uses it |

- The game draws armour one pixel away from the body. The shader moves every face inwards and cuts what stands over, so the clothes lie on the body and over the second skin layer.
- Sleeves, long skirts and the bamboo hat grow wider downwards: the shader moves the lower edge of a face outwards. A brim wider than 1.5 pixels gets cut corners, because the faces themselves cannot grow.
- A long skirt is drawn by the shoes' item, whose box is wider, and covers the shoes. A player with real boots sees the narrow version.
- The choices: skin 15 tones or the own skin, 8 eyes, 11 hair styles, 14 hats, tops and trousers, 11 shoes, 16 colours each, second colour for clothes.
- `Kit(pack).figure(wardrobe_kit.look(hair="bob"), "turn")` is the figure for any dialog, title or container title; views `front`, `back`, `turn`. It reads the same numbers as the clothes.
- Works in the inventory screen and on mannequins.

| Bits, high to low | head | chest | legs | feet |
|---|---|---|---|---|
| 1 to 4 | skin | skin | skin | second colour of the trousers |
| 5 to 8 | hair | top | trousers | shoes |
| 9 to 16 | hair colour, eyes | colour, second | colour, second | colour, second |
| 17 to 24 | hat, its colour | 0 | 0 | trousers, their colour |

**Armour**

- Clothes occupy armour slots and protect nothing. A slot with real armour keeps it, and the clothes there are not shown.
- "Wear over armour" writes the clothes into the look (`equippable.asset_id`, `dyed_color`) of the worn piece: vanilla armour, dyed leather, and every item with an `equippable` component of its own, such as the armour of a kit project. Protection, enchantments, wear, name and the data of other plugins stay.
- The old look waits in the piece itself, in `custom_data.wardrobe_over`. It comes back, and the mark goes, when:

| The piece | Its own look is back |
|---|---|
| option off, clothes off, `NS:remove` | at once |
| taken off with the mouse or a key, dropped, dropped by death | in the next tick, so before it can go into a chest |
| moved by a plugin into a chest, a grave or to another player | within a second after a player holds it or it lies on the ground. In the chest it still wears the clothes |
| of a player who is offline during `NS:remove` | not at all: run `remove` with everybody online, or keep the data pack |

- Not covered: elytra and everything else with `glider` (the wings would vanish), carved pumpkins and heads. They stay as they are, and the tip of the button in the menu names the slot.
- While covered, an exact test of `custom_data` on the piece fails; test with `~`. A plugin can leave the items alone and change only what others see, with `player.sendEquipmentChange(...)` to every viewer, again after each equipment change.
- Trims stay visible, the enchantment glint does not appear on the clothes.
- An invisible player's clothes stay visible, like armour.

**Own clothes.** Every cut is a function in `wardrobe_kit.py` that paints box faces with characters: `0` to `4` first colour from dark to light, `a` to `e` second colour, `*` skin, capital letters fixed colours. Add the name at the end of `CUTS`, how far it stands off the body to `FLARE` (a floor-length skirt to `LONG`), run `figures`, look at it.

## 8. Players without the pack

| Feature | They see |
|---|---|
| Minimap | the name of the area over a yellow boss bar (`"channel": "actionbar"`: only the name). Call `hide` for players who refused the pack |
| Waypoints | nothing; the locator bar still works |
| Clothes | nothing on the player; the item icon is a trial key |
| Wardrobe menu | boxes. Open it only after the pack was accepted (`PlayerResourcePackStatusEvent`) |

## 9. Limits and pitfalls

| Symptom | Cause and fix |
|---|---|
| Two packs, half of the glyphs wrong | Each pack is built alone. Build both tools into one folder, or join finished packs: `core_shader_kit.py build FINAL --merge A --merge B`. Map glyphs use U+EBFF to U+F6FF, wardrobe U+F700 to U+F7FF, so they fit together |
| Markers stretched while the map turns | A glyph of the map line was drawn at another scale than its picture. K is measured from the left edge, the width must be known |
| Some buttons of a dialog lie under a picture in its title | The GUI sorts by the **text** position of the glyph, not by where the shader puts it. Make the glyph as tall as the button area (`height`) and shift it over the buttons |
| Buttons and the picture behind them part at another GUI scale | A dialog hangs its buttons from the title, first row 63 pixels below the upper edge. Give the picture a slot at the upper edge, not in the middle |
| Minimap flickers, visible for a moment every few seconds | `"channel": "actionbar"` and another action bar loop. Take the channel out, build again |
| New tower in the world, old one on the map | The picture is older than the map: `hud_map.py refresh RESOURCES`, then build the project |
| Mobs missing on the map in one world | On Paper difficulty and game rules belong to each world |
| Chat fills with "Triggered" | `gamerule send_command_feedback false` in each world |
| Own item gives a recipe message | The base item is an ingredient. Use one without recipes, such as `trial_key` |
| Sharp lines crawl while the map turns | Sample with a soft edge of one window pixel, not `nearest` |

- Any other pack that ships `core/rendertype_text*` or `core/entity` conflicts.
- Wide sleeves, long skirts and brims on worn armour were checked with the real shader on the boxes of the game, outside the game. The boss bars of the data pack and wearing over armour (mouse, keys, chest, hopper, death, new login) were checked on Paper with headless players.
- Not tested: graphics card drivers, Sodium and Iris with these three features, more than one real player at a time, Bedrock (will not work).

## 10. Sources

Facts about vanilla: [Java Edition 1.21.6](https://minecraft.wiki/w/Java_Edition_1.21.6) and [Locator Bar](https://minecraft.wiki/w/Locator_Bar) (waypoints, dialogs), [Equipment](https://minecraft.wiki/w/Equipment), [Mannequin](https://minecraft.wiki/w/Mannequin), [Java Edition 1.21.11](https://minecraft.wiki/w/Java_Edition_1.21.11). Shader inputs were read from the 1.21.11 client's own files. [JNNGL/vanilla-shaders](https://github.com/JNNGL/vanilla-shaders) (MIT) lists earlier experiments with a minimap (1.20.4, Fabulous graphics only) and player models in the GUI; no code or art was taken from it.
