# Core Shader Effects A Server Can Drive

How to give unmodded players of 1.21.11, 26.3 and 26.4 animated text, a placed HUD, screen overlays, boss telegraphs, living items and painted skies, all triggered by things an ordinary server sends. The tool is `scripts/core_shader_kit.py`; it writes every core shader file, so you never have to. For wind, water, light and other scenery see `shaders-and-rendering.md`.

Facts here were read from the 1.21.11 client and checked in a running vanilla client on Paper 1.21.11, unless a line says otherwise. What is different on newer versions stands in section 12.

## 1. Choose

| The server wants | Feature | It sends |
|---|---|---|
| Letters that wave, burn, shine, type | `text_effects` | a text colour (chat, title, bars, lore, dialog, sign, name tag, text display) |
| Coins top right, quest text top left | `hud_anchor` | a colour on an action bar, title or boss bar line |
| Logo, frame, panel, icon at a fixed place | `images` | a glyph in any line, also a dialog or container title |
| Health, mana, boss bar, cooldown dial | `gauges` | a glyph, the fill is in its colour |
| Low health, low oxygen, frost, fire, sandstorm, fade, wipe, hit direction | `overlays` | a glyph in a title, the title fade is the animation |
| Telegraph circle, shockwave, portal, dome, force field wall, target frame, slash | `world_fx` | a text display, `text_opacity` is the clock |
| The whole picture changes: drunk, dream, cold, low health, boss arena, cutscene bars | `screen_effects` (26.3 and later; painted overlays on 1.21.11) | `/posteffect`, or the functions of `screens` |
| Glowing, flowing, dissolving item or armour | `item_effects` | an item tint or dye, the pixels are marked in the texture |
| Minimap, world map, waypoints with a guiding path | `minimap`, `waypoints`, made by `hud_map.py` | see `minimap-waypoints-wardrobe.md` |
| Clothes, hair and skin tone on real players, with a menu | `wardrobe`, made by `wardrobe_kit.py` | see `minimap-waypoints-wardrobe.md` |
| Rainbow or ember outline | `glow_colors` | a team colour |
| Another sky for some players, right now | `sky_display` | a text display only they can see |
| A sky that belongs to a dimension or biome | `sky_moods` | two environment attributes; `dimension` writes the data pack |
| All of this without a plugin, driven by scores | command `hud`, section 5 | scoreboard values |
| Red arena light with a slow fade | `arena_light` | a boss bar flag (plugin) |
| No boxes behind the scoreboard, no hearts | `clean_sidebar`, `hide_hud` | nothing, always on |

**Not a shader job:**
- Screen shake: `player.sendHurtAnimation(yaw)` two or three times, 4 ticks apart. It is the vanilla hurt tilt and respects the player's Damage Tilt option. A shader cannot move the camera of all render types together, and nothing the server sends reaches all of them.
- Blur, drunken or dream picture on 1.21.11: post effects start only in situations the game chooses. From 26.3 on the server can start them: `screen_effects`, section 6.
- Particles, petals, snow: particles or the biome attribute `visual/ambient_particles`. True shadows, reflections, light sources: Iris packs only.

## 2. Build

```bash
K=<minecraftkit-root>/scripts/core_shader_kit.py
python3 $K list                                   # features, triggers, limits
python3 $K list --config > effects.json           # sample configuration, edit it
python3 $K build PACK --config effects.json       # writes into the resource pack folder PACK
python3 $K check PACK --compile                   # missing files, conflicts, GLSL errors
python3 $K commands PACK                          # a test command for everything in the pack
python3 $K render PACK freeze out.png --color '#C00000'   # look at an overlay or world effect offline
```

```json
{"features": {
   "text_effects": {}, "overlays": {}, "world_fx": {},
   "hud_anchor": {"slots": {"coins": [1, 0, -22, 6]}},
   "images": {"images": [{"id": "logo", "art": "logo.png", "slot": "top_left", "offset": [0, 0]}]},
   "gauges": {"gauges": [{"id": "hp", "kind": "bar", "slot": "bottom_left", "size": [92, 9], "color": "#D94B33"},
                         {"id": "dash", "kind": "dial", "slot": "bottom_right", "size": [24, 24]}]},
   "hide_hud": {"pieces": ["bossbar_white"]}},
 "palette": {"brand": "#12CB9F"}}
```

From Python: `build(features, out, palette=..., modules=[...])`, then `Kit(out)` gives components: `kit.text`, `kit.hud`, `kit.glyph`, `kit.gauge`, `kit.overlay`, `kit.world`. `snbt(component)` turns one into command text.

- **Version.** `--mc 1.21.11` is normal; `--mc 26.3`, `--mc 26.4`; `--mc all` makes one pack that fits every version and writes `pack.mcmeta` itself. Ask for the server's version first: a wrong pack costs the player all his packs (section 12).
- Take only the features you use. All of them together make one big program, and the game compiles it at every start.
- `build` adds to an existing pack folder, replaces only its own files, and refuses when foreign core shaders are present. For 1.21.11 it needs `pack.mcmeta` with `"min_format": [75, 0], "max_format": [75, 0]` (`--standalone` writes one).
- **Several packs, one set.** The game loads one version of each core file, so join everything last, into a folder of its own:
  `core_shader_kit.py build FINAL --features text_effects --merge DIALOGS/resourcepack --merge ITEMS/resourcepack --zip FINAL.zip`
  Parts are folders or zips, with or without shaders, in any order. Their shader features are composed again, all other files are copied; language, font, atlas and sound files are added up; two versions of any other file stop the build with both names. Never build shaders into the folder of another tool: that tool clears it on its next run. After any change run the same line again. Data packs are not joined, put each one into `datapacks/`.
- **Your own shaders** become a module: a folder with `module.json` and `assets/`, passed with `--module`. The kit refuses two versions of one file. A module can hook into the kit's shaders:
  - sky: `{"name": "x", "sky": "my_sky", "sky_import": "myns:sky.glsl"}`, function `vec3 my_sky(vec3 color, vec3 direction)`
  - screen overlay: `{"name": "x", "overlays": {"dust": {"import": "myns:dust.glsl", "function": "my_dust"}}}`, function `vec4 my_dust(vec2 pixel, vec2 screen, vec4 color)`: GUI pixel, GUI size, the colour as sent (alpha = title fade), result with alpha. `mck_noise`, `mck_fbm`, `mck_hash`, `mck_cycle(turns per 20 minutes)` are there. It gets a glyph like the others: `kit.overlay("dust", color="#C8A060")`.
- **Licence.** All GLSL is written for this kit; no Mojang file is read or shipped. The game's include files are imported by name and load from the player's own client. Only the interface (file names, inputs, uniform blocks) follows the game, as it must.

## 3. Trigger colours

A trigger keeps the first hex digit of each channel, the **tint**, and uses the second digits as a code. The shader restores the exact tint, so with the pack on the colour is right, and with the pack off it is wrong by at most 15 of 255.

| | red, 2nd digit | green, 2nd digit | blue, 2nd digit |
|---|---|---|---|
| Text effect in place | effect | parameter | `D` |
| HUD line | effect, `0` = none | slot | source |

Effects: `1` wave, `2` shake, `3` rainbow, `4` shine, `5` pulse, `6` glitch, `7` type, `8` bounce, `9` gradient, `A` outline, `B` fire, `C` frost, `D` neon, `E` swing.
Slots: `0` top_left, `1` top, `2` top_right, `3` left, `4` center, `5` right, `6` bottom_left, `7` bottom, `8` bottom_right (4 pixels from the edge), `9` corner (0 pixels), then your own. Minimap and wardrobe always use `D` to `F`.
Sources: `1` action bar, `2` title, `3` subtitle, `4` `6` `7` `8` boss bar 1 to 4, `9` action bar or any boss bar (`source="bar"`), for a bar whose place in the stack is unknown.

White `#FFFFFF` with wave is `#F1F0FD`. Gold `#FFAA00` at top_right from the action bar is `#F0A201`. `core_shader_kit.py trigger --tint gold --slot top_right` prints it.

- **Tints** are the 16 vanilla colours, `shadow`, nine theme colours (list: `trigger --help`) and what you add in `palette` (64 in total). First digits must be unique; the tool says which two clash. Other colours are never triggers, so gradients from MiniMessage are safe.
- The blue code is never 0, 5, A or F. The 16 vanilla colours and their automatic shadows therefore never trigger anything.
- **Shadow.** The game darkens the colour to a quarter for the shadow, which destroys the code. Send `shadow_color` yourself: the trigger of the tint `shadow` with the same code, or `0` for none. All helpers do.
- **Parameter.** For wave, shake, glitch, bounce, outline and swing it is the size of the text: 0 for normal, 2 for a subtitle, 4 for a title. For gradient it is the index of the second tint (first 16 only). For type it is the step 0 to 14 at which the letter appears.

## 4. HUD

**Placed glyphs (images, gauges, overlays).** Four pixels at each corner of the glyph, alpha 5 of 255, hold slot, offset and size. The vertex shader reads them and puts the quad there. So it does not matter which line carries the glyph or what else is in the line, and it works at every GUI scale and window shape. Sizes are GUI pixels.

Extra marker pixels may follow (`stamp(..., ext=[(r, g, b), ...])`), when a glyph kind needs more numbers. `core_shader_gl.render_line` draws several glyphs of one line offline, also with a camera in the world. `core_shader_gl.render_armour` draws worn clothes on the boxes of the game with the real `core/entity`.

**HUD text** has no such marks, because every letter sits somewhere else. The shader only moves the whole line by a fixed distance, which has two consequences:
1. The `source` must be right, because the game draws each source at another height and scale. Titles arrive 4 times too big and are scaled back.
2. The line must have a total width of zero, because the game centres it. `kit.hud()` measures the text and adds invisible spaces. In a plugin do the same: `space(-width)` after left aligned text, before right aligned text. Give only the spaces the font `mck:hud` and leave the text in the default font. With a missing font every letter becomes a box, so text in `mck:hud` is unreadable without the pack.

```java
/** Font mck:hud: U+E901.. move left by 1, 2, 4 .. 512 pixels, U+E911.. move right. */
static String space(int px) {
    StringBuilder s = new StringBuilder();
    for (int i = 9; i >= 0; i--) if ((Math.abs(px) >> i & 1) == 1) s.append((char) ((px < 0 ? 0xE901 : 0xE911) + i));
    return s.toString();
}
/** advance: printed by `build` and stored in assets/mck/core-shader-kit.json. */
static Component glyph(String glyph, int rgb, int advance) {
    return Component.text(glyph + space(-advance)).font(Key.key("mck", "hud")).color(TextColor.color(rgb)).shadowColor(ShadowColor.shadowColor(0));
}
/** Colour of a gauge: red = fill, green = ghost (what was there a moment ago). */
static int gauge(double fill, double ghost) {
    int v = (int) Math.round(Math.clamp(fill, 0, 1) * 255), g = (int) Math.round(Math.clamp(ghost, 0, 1) * 255);
    return v << 16 | Math.max(v, g) << 8;
}
/** Width of ASCII text in the default font. */
static int width(String s) {
    return s.chars().map(c -> "!',.:;i|".indexOf(c) >= 0 ? 2 : "`l".indexOf(c) >= 0 ? 3 : " \"()*I[]t{}".indexOf(c) >= 0 ? 4 : "<>fk".indexOf(c) >= 0 ? 5 : "@~".indexOf(c) >= 0 ? 7 : 6).sum();
}
player.sendActionBar(Component.join(JoinConfiguration.noSeparators(), glyph("\uE960", gauge(0.6, 0.8), 93), glyph("\uE980", gauge(0.3, 0), 25)));
```

- Widths of the default font are in `data/core-shader-kit/default-font-widths.json` (measured, 2413 characters with Vietnamese and Cyrillic). `text_width()` reads them. Bold adds 1 per letter.
- **Which line?** The action bar vanishes 3 seconds after the last packet and other plugins use it. A boss bar stays, needs one packet per change, and leaves the action bar free: hide its bar with `hide_hud` `bossbar_white` and put the glyphs in its name. Boss bars keep the order in which they were shown; show the HUD bar first.
- Send an update only when a number changed. 20 updates per second is the ceiling.
- Own bar art: one PNG with the empty picture above and the full picture below, same size, at least 8 pixels wide.
- A glyph's colour multiplies the art. Alpha comes from the title or action bar fade.

## 5. Live HUD from a data pack alone

Functions cannot turn a number into a hex colour or add zero-width spaces. The tool prepares every state once and a macro picks one:

`core_shader_kit.py hud PACK DATAPACK --config hud.json` (`list --hud` prints this example)

```json
{"namespace": "station", "every": 5, "plain": "Health {health}   Oxygen {score:station.o2} %",
 "parts": [
  {"id": "health", "gauge": "health", "source": "health", "max": 20},
  {"id": "dash", "gauge": "dash", "source": "score:station.dash", "max": 60},
  {"id": "oxygen", "number": 3, "slot": "top_right", "source": "score:station.o2", "tint": "aqua", "before": "O2 ", "after": "%"},
  {"id": "air", "overlay": "vignette", "source": "score:station.o2", "max": 100, "from": 30, "to": 0, "tint": "#101828"},
  {"id": "warn", "alert": "LOW OXYGEN", "slot": "above_hotbar", "source": "score:station.o2", "max": 100, "below": 15, "tint": "red", "effect": "pulse"}]}
```

- `/function station:hud/show` and `hide`, run as the player. Your functions or plugin only set scores: `scoreboard players set @s station.dash 60`, then count down for a cooldown.
- Sources: `score:OBJECTIVE`, `health`, `food`, `air`, `xp`. Parts: `gauge`, `number` (fixed places, blanks in front), `glyph`, `text`, `overlay` (strength grows from `from` to `to`), `alert` (`above` or `below`). `channel`: `actionbar` or `bossbar0` to `bossbar3`; hide the yellow bar with `hide_hud` `bossbar_yellow`.
- `plain` is the line for players without the pack.
- Every player with the HUD costs one function run per `every` ticks. Up to a few dozen players it does not matter; for hundreds use a plugin and send only changes.
- The functions come from `pack_kit.py`. A HUD made of pictures instead of shader gauges is described in `gui-hud-and-vfx.md`; both can share a line there.

## 6. Overlays

`title <player> times IN STAY OUT`, then a title with the glyph. The client animates the fade every frame, so one command gives a smooth effect.
`core_shader_kit.py overlay void --strength 0.7 --tint '#C8A060' --plain "Sandstorm"` prints the component.

| Glyph | Colour |
|---|---|
| `fade`, `iris`, `wipe` (gust of petals), `wipe_out`, `wipe_hex`, `wipe_blocks`, `wipe_scan`, `wipe_ink` | `#RRGGBB` is the colour; the title fade is the clock both ways |
| `low_health` (brambles), `freeze` (frost ferns), `freeze_break`, `poison` (creeper), `burn` (flames), `speed`, `void`, `cinematic`, `vignette` | `#SS0000`, strength 00 to FF, own colour. With `tint` the last four digits hold it as 5, 6 and 5 bits |
| `hurt` | `#SSPP00`: PP = angle of the attacker, 00 front, 40 right, 80 behind, C0 left |

- Recipes: low oxygen `vignette` tint `#101828`; radiation `vignette` `#7AC943`, with leaves `poison`; sandstorm or smoke `vignette` `#C8A060`, `#606060`; low mana with a heartbeat `low_health` `#35D6E8`; transitions `wipe_hex` or `wipe_scan` (science fiction), `wipe_blocks` (building), `wipe_ink` (horror, pirates), `wipe` (fantasy, spring).
- Two effects end in another way than they begin: `freeze` grows, `freeze_break` lets the feathers fall; `wipe` closes, `wipe_out` moves on. `kit.sequence("freeze")` returns both titles with their ticks. One title alone still works and plays backwards.
- Teleport behind a wipe: in the tick of the second title of `kit.sequence("wipe")`, or with one title `times 20 10 20` after 22 ticks.
- Permanent states belong in the boss bar or action bar line, not in a title, because every new title replaces the old one.
- `cinematic`: strength FF makes each bar a quarter of the screen.
- Overlays cover the hotbar and lie under chat and open menus. F1 hides them. Keep strengths below about 80 % while the player must act.
- Nothing flashes fast. The low health pulse runs at 0.9 per second. Offer a setting that turns overlays off.

### Screen effects (26.3 and later)

`/posteffect` changes the finished picture of one player, below the HUD. No title is used, so words can stand over it.

```bash
python3 $K build PACK --features screen_effects,overlays --mc all      # overlays: the way 1.21.11 shows the same mood
python3 $K screens PACK DATAPACK                                       # /function screen:NAME/on, NAME/off, screen:off, run as the player
```

| Name | From 26.3 on | 1.21.11 |
|---|---|---|
| `low_health` | colours fade except red, the picture jumps with a heartbeat, brambles at the edge | overlay `low_health` |
| `cold` | frost feathers bend what is behind them, blue light, breath in the air | overlay `freeze` |
| `arena` | everything beyond 13 to 43 blocks sinks into the colour of the boss, hard light near, embers | tinted `vignette` |
| `dream` | far things melt into milk, lamps bloom, everything breathes | pale `vignette` |
| `drunk` | the picture leans and swims, a second one drifts away from it | the nausea effect |
| `cutscene` | bars slide in, the picture between them moves together | overlay `cinematic` |

- Options per effect in the JSON: `"screen_effects": {"effects": {"arena": {"tint": "#3E6AD8", "strength": 0.8, "seconds": 2}}}`. The server cannot send numbers, so a second colour is a second pack option, not a command.
- **Take it away again.** The effect stays through death and teleport until `NAME/off`. Run `screen:off` on death and in the lobby. The functions let it fade; a bare `/posteffect remove` cuts.
- Two at a time at most. Give players a switch, above all for `drunk`. Mojang warns that the command may still change.

### Avoiding the generated look

Smooth gradients, a halo around everything, one shape copied in an even grid and four hues of one design tell a player that nobody drew this. The defaults of this kit are pixel art; keep your own art on the same rules.

1. **Draw, do not generate.** The shape comes from a sheet. The shader only moves, reveals and colours it. Noise may roughen an edge.
2. **One pixel size.** One GUI pixel on the screen, 1/16 block in the world. No blur, no half-transparent border. 4 to 6 steps of one colour, shadows towards violet, lights towards warm white.
3. **Big, medium, small, and empty space.** Two or three corners, not four equal ones. The middle and the hotbar stay free.
4. **Material and reason.** Frost grows as feathers and breaks. A telegraph is burnt into the ground and shows the sign of its boss. A portal has the size of its gate and a place behind it. Glow is a few pixels with a cause.
5. **Timing.** Short wind-up, fast middle, settle, in 8 to 12 drawings a second.
6. **One family.** HUD parts share wood or metal, corner and light. Suits differ in outline, not only in colour.

Not: cracks over the whole screen, a flat red disc, a purple spiral in a perfect circle, four suits in four neon hues. But: three frost feathers of different size; a brushed rim with a hammer in the middle; a torn edge in the gate's shape with hills and a low sun behind it; linen with a wreath, brass with a visor.

**Your own sheets.** Every drawn effect accepts one: overlays `freeze`, `low_health`, `burn`, `poison`, `void`, `wipe`; world effects `circle`, `cone`, `lane`, `shockwave`, `runes`, `portal`, `slash`.

```json
{"features": {
  "overlays": {"sheets": {"freeze": {"sheet": "cobweb.png", "pieces": {"big": {"box": [0, 0, 140, 120], "slot": "top_left"}, "small": {"box": [142, 0, 60, 50], "slot": "bottom_right", "delay": 0.3}}}}},
  "world_fx": {"sheets": {"circle": {"sheet": "my-mark.png", "tint": "#E8613A"}}}}}
```

- PNG up to 256 x 252, no half-transparent pixels. Grey pixels (0, 51, 102, 153, 204, 255: dark to light) take the colour that the server sends; up to 16 other colours stay as drawn.
- Start from `data/core-shader-kit/sheets/NAME.png` and `NAME.json` (`frost`, `health`, `flames`, `vines`, `ink`, `petals`, `mark`, `runes`, `portal`, `slash`). Same layout: give only `sheet`. Other layout: give all `pieces`; a wrong or missing piece is named in the error.
- Corner sheets have 1 to 16 pieces of any name with `slot`, `offset`, `delay` (0 to 1). They grow from the edge of their box along the drawing. `times`, a second PNG, sets the moment by hand: red = when, green = which of 8 groups falls together.
- `mark`: `rim` is one long brush stroke, wrapped around any radius; `ground` a 64 x 64 tile; `sign` the motif, revealed first in the middle. Also legible without colour: rim, sign and fill differ in brightness.
- `python3 <minecraftkit-root>/scripts/effect_sheets.py look mark out.png` shows a sheet as it is coloured (this script needs NumPy and Pillow, the kit itself does not), `core_shader_kit.py render` shows the running effect. Judge it at game size, not enlarged.

## 7. World effects

```mcfunction
summon text_display ~ ~0.03 ~ {Tags:["fx"],text:{"text":"\ue901\ue940","font":"mck:hud","color":"#FF5A3C","shadow_color":0},background:0,text_opacity:-128b,brightness:{sky:15,block:15},line_width:4000,transformation:{translation:[0f,0f,0f],left_rotation:[-0.7071068f,0f,0f,0.7071068f],right_rotation:[0f,0f,0f,1f],scale:[10f,10f,10f]}}
# two or three ticks later
data merge entity @n[type=text_display,tag=fx] {start_interpolation:0,interpolation_duration:40,text_opacity:-1}
```

- Scale = diameter in blocks. The entity position is the centre. The rotation above lays it flat, no rotation stands it up; the front faces the display's yaw. A flat cone or slash points away from the yaw direction, so for "in front of the player" turn the display by 180 degrees (`rotate @s ~180 0`).
- `text_opacity` is a **signed byte** and the client interpolates the signed number. The clock therefore runs from `-128` (start) to `-1` (end). From 26 to -1 it would count down through zero, show nothing, and jump to the end. **Start and end in the same tick show no animation.**
- `kit.world(name, color, radius, flat, ticks=)` returns both commands. In Paper: `setTextOpacity`, `setInterpolationDelay(0)`, `setInterpolationDuration(ticks)`; spawn with `setPersistent(false)` and remove it when done.
- Kinds: `circle`, `cone`, `lane`, `target` (four brackets that open to the square's corners) announce something; `shockwave`, `slash` happen; `portal` (`size=(3, 4)`, the opening of its gate in blocks), `shield` (round), `wall` (rectangle, `size=(4, 3)`), `runes` (circle of letters), `tech` (ring without symbols), `aura` stay.
- A door or barrier: `kit.world("wall", "#35D6E8", size=(4, 3), flat=False)`, a second display turned by 180 degrees for the back, and a real barrier block, because an effect stops nobody. Playing the clock back to -128 closes it.
- `circle`, `cone` (90 degrees), `lane` fill up: apply the damage in the tick the clock ends. `shockwave` 10 to 16 ticks, `slash` 5 to 8, `portal` opens in 30 to 40 and then stays.
- Combine: telegraph, then at its end a shockwave, block particles, a sound and the hurt tilt.
- Limits: flat, one side only, 0.03 above the ground against flicker, no bending over steps. Behind water it can disappear. `see_through:1b` draws it through walls (no fog then).

## 8. Items and armour

`stamp_item("blade.png", "energy", out="...", where=..., animated=True)` marks pixels by their alpha value. 253 glow, 252 shimmer, 251 energy, 250 hologram, 249 rainbow, 248 dissolve, 247 pulse, 246 flame, 245 stars.

- Put the living pixels in their own layer and tint only that layer:
```json
{"model": {"type": "minecraft:model", "model": "my:item/blade",
  "tints": [{"type": "minecraft:constant", "value": -1}, {"type": "minecraft:custom_model_data", "index": 0, "default": 3528424}]}}
```
with `"layer0": "my:item/blade", "layer1": "my:item/blade_glow"`. The server changes the colour with `custom_model_data={colors:[...]}`.
- `hologram` takes the tint as its light colour; without a tint it is cyan. It keeps the light and dark of the art, so give the picture contrast.
- **Dissolve** reads the tint as data: red = progress 0 to 255, green and blue colour the burning edge. Mark the whole picture and send about 24 steps.
- **Inventory icons stand still unless the texture is animated.** The game draws an icon once and caches it. `animated=True` writes two equal frames and the `.mcmeta`.
- In 1.21.11 every item whose texture is in `textures/item` is drawn by one shader (`rendertype_item_entity_translucent_cull`), also in the hand, on the ground and in an item display. Items made from block textures use `entity`.
- **Armour:** an equipment asset with two layers, a plain plate and a `dyeable` layer that contains only the stamped pixels; `dyed_color` is the colour of the effect. Mob textures are excluded, because vanilla banners and horse markings use the same alpha values.
- Fire, enchant glint and the red hurt flash still work on top.
- A weapon trail cannot follow a swing: no signal tells the shader that the player swings. Spawn a `slash` display on the swing event.

## 9. Sky, fog, light

| | per player | at runtime | what changes |
|---|---|---|---|
| `sky_display` | yes, if you hide the display from others | yes, smooth | sky only |
| `sky_moods` with attributes | no, per dimension or biome | with `/fillbiome` | sky, sun, moon, fog colour |
| boss bar `CREATE_WORLD_FOG` + `sky_moods` | yes | yes, at once | fog colour and distance (10 to 96 blocks). **The game draws no sky then**, so add `sky_display` |
| boss bar `DARKEN_SCREEN` + `arena_light` | yes | yes, 1 s in, 4 s out | light of everything |

- **A dimension with a painted sky in one command:** `core_shader_kit.py dimension DATAPACK orbit:nebula --mood void --floor minecraft:light_gray_concrete` writes dimension, dimension type, biome and `/function orbit:nebula/enter`. Fog, sky colour, light and stars are ordinary attributes in the same colours, so it also looks right without the pack. It has no day cycle; add `"timelines"` for one. `--mc all` writes one data pack for every version; from 26.1 on lamps, darkness and night vision then have the colour of the mood too. Restart the server; a world that has loaded a new dimension needs its data pack from then on.
- Moods: blood_moon 1, void 2, storm 3, ember 4, aurora 5, golden_hour 6. Attributes: `visual/fog_start_distance` 0, `visual/fog_end_distance` 1152 + 16 x number. `mood_attributes("storm")` returns them. Set `visual/fog_color`, `visual/sky_light_color` and `visual/sky_light_factor` too, for players without the pack and for the light on blocks.
- The `/bossbar` command cannot set the flags. Paper: `BossBar.bossBar(...).addFlags(BossBar.Flag.DARKEN_SCREEN, BossBar.Flag.CREATE_WORLD_FOG)`.
- Full boss mood for one player: both flags on a hidden white bar, plus a `sky_blood_moon` display with `setVisibleByDefault(false)`, `player.showEntity(...)`, `setViewRange(50)`, moved to the player once per second.

## 10. Glowing outlines

Team colour `black` gives a moving rainbow, `dark_blue` electric blue, `dark_gray` ember. The entity needs the glowing effect or `Glowing:1b`. A display can use `glow_color_override` 0, 170 or 5592405. Team colours also colour name tags: put the readable name colour in the prefix or use a team only for the glow.

## 11. Players without the pack

Send **one** component with two looks. Only the pack knows the key `mck.skin`, so the client itself picks the right one:

```json
{"translate": "mck.skin", "fallback": "%2$s", "with": [{"text": "\ue960...", "font": "mck:hud"}, {"text": "Oxygen 84 %"}]}
```

| What | Python | A player without the pack sees |
|---|---|---|
| HUD line | `kit.either([kit.gauge("hp", 0.6), kit.hud("120", "top_right")], "HP 12   120 coins")` | your sentence, in the usual place |
| Live HUD | `"plain"` in the `hud` file | your sentence with live scores |
| Overlay | `kit.overlay("void", 0.7, tint="#C8A060", plain="Sandstorm")`, `plain=True` for a default | a short title; give wipes `""` and they see nothing |
| World effect | `kit.world(...)` does it by itself | the same area as a frame of ordinary characters; `plain=` for your own text |
| Painted sky | `kit.world("sky_void", ...)` | nothing |
| Item | choose by `custom_model_data` in the vanilla item's definition (`assets/minecraft/items/heart_of_the_sea.json`), not with the component `item_model` | the vanilla item; `item_model` would show purple and black |
| Text effect | nothing to do | the same words in nearly the same colour |

- In Java: `Component.translatable("mck.skin", "%2$s", skin, plain)`. Put the whole line into one `either`, not every glyph.
- The fallback works in titles, bars, chat, items, dialogs and text displays. It needs no packet and no plugin.
- Without the pack a boss bar that you hide with `hide_hud` is visible. Let its progress show something true.
- Important warnings also need a sound or a chat line; never let a player lose because a picture was missing.

## 12. Cost, conflicts, other clients

- **Cost.** Text, item and outline features cost next to nothing. An overlay draws every pixel of the screen once; `wipe` and `burn` test the most pieces. Show one at a time.
- **Conflicts.** Any other pack or plugin that ships `core/rendertype_text*`, `core/entity`, `core/sky` or the item shader. Find them with `check PACK --against OTHER`. A server pack wins over the player's own packs. Other mods (Sodium, Iris): table in `shaders-and-rendering.md`, section 11.

### Minecraft versions and phones

One source, three sets. `scripts/shader_port.py` translates the effects from 1.21.11; only the thin programs around them are written again. State of 23 December 2026: drawn offline, the sets of 1.21.11, 26.3 and 26.4 give the same picture. In the real client of 26.3 (software graphics) text effects, HUD corners, bars, overlays, wardrobe, minimap, world map, items and worn clothes were looked at beside 1.21.11; in the one of 26.4.1 also skies, moods, world effects, waypoints and the six screen effects. Not tried: graphics cards of the three makers, Vulkan, "Improved Transparency", phones.

| Look | 1.21.11 | 26.3 | 26.4, 26.4.1 | Phones (Geyser) |
|---|---|---|---|---|
| 14 text effects, screen and world | yes | same | same | plain words, nearly the same colour |
| HUD lines, pictures, bars, dials | yes | same | same | no: send phones the plain line (section 11) |
| 18 overlays | yes | same | same | no |
| 6 screen effects | overlay instead | **better**: the picture itself | the same as 26.3 | no |
| 12 world effects, 6 painted skies on a display | yes | same | same | no |
| 9 item and armour effects, enchanted or not | yes | same; items made from blocks can glow too | the same as 26.3 | the texture without movement, if the pack is converted |
| Clothes on the body, figure in the menu | yes | same | same | no |
| Minimap, world map | yes | same picture; night comes from the server (`--mc`, or `daylight=True`), in steps instead of smoothly | the same as 26.3 | no |
| Waypoint, beam, guiding arrows | yes | same | same | no |
| 3 glowing outlines | yes | same | same | the ordinary colour of the team |
| 6 skies of a dimension (`sky_moods`) | yes | sky, stars and fog the same; **sun and moon cannot see the mood**, so `dimension` turns them below the world. A biome alone keeps them in the picture | the same; the game lays fog over the lower sky unless `has_sky_occluder` is false, `dimension` sets it | fog and sky colour only |
| `arena_light` | yes | same | same | no |
| Clean sidebar, hidden HUD parts | yes | same | same | no |

- 26.1 and 26.2 get no shaders: a pack made with `--mc all` shows the plain texts there and nothing breaks. The same holds for a version that is newer than the kit. Through ViaVersion each player's own client counts: only `--mc all` serves everybody.
- **Never send a pack of 1.21.11 to 26.3 or later.** The game compiles shaders with another compiler there and refuses the old language, and one refused file switches off **all** resource packs of the player: menus, letters, weapons, sounds. `check PACK --mc 26.3` says so before it happens, also for packs from elsewhere.
- A module (`--module`) with files under `core/` needs its own files for each version: `"mc": {"26.3": "for-26.3"}` in `module.json` names the folder. Includes are translated.

## 13. Pitfalls that really happened

| Symptom | Cause and fix |
|---|---|
| All packs gone, vanilla look | One shader failed to compile. Read the client log, run `check --compile` |
| Letters move, shadow stays | No `shadow_color` |
| HUD line stands beside its slot | Total width is not zero, or the wrong source |
| Final pack lost its shaders or its dialogs | One tool cleared the folder of the other. Separate folders, `--merge` last. Only `hud_map.py` and `wardrobe_kit.py` may share a folder with other parts |
| Glyph shows as a box or as a normal picture in the text | Font is not `mck:hud`, or an image optimiser removed the marker pixels |
| RCON closes the connection | One RCON command holds 1446 bytes. Put long components in a function |
| Dissolve turns the item black | The tint colours the whole texture. The effect must use light without tint; the kit does |
| Painted sky missing with the boss bar flag | The game skips the sky. Use `sky_display` |
| Game rule has no effect in the arena | On Paper each world has its own rules and difficulty: `execute in <dimension> run gamerule ...` |
| Two effects start in the wrong order | `/schedule function` replaces an earlier schedule of the same function; use `append` |
| World effect does nothing, then jumps to its end | The clock started at a positive `text_opacity`. Start at -128 |
| World effect does not animate | Start and end sent in one tick, or `tick freeze` is on |
| On 26.x all words on the screen vanish while a HUD, the sidebar or a menu is open | A shader that takes `gl_VertexID % 4` for the corner of a letter. Packs built by the kit before 23 December 2026 had it: build them again |
| On 26.x a minimap or HUD slips to the side, with small boxes beside it | Text from a storage comes with quotation marks. `pack_port.py` adds `"interpret": true` |
| After the change to 26.3 menus, letters and weapons are gone too | Shaders of 1.21.11 in the pack. `check PACK --mc 26.3` says it before; build with `--mc all` |

## 14. Test

1. `check PACK --compile` (EGL on Linux, Mesa is enough; Apple's own compiler on a Mac), then `render` every overlay you use. `check` also reports GLSL that Mesa forgives and other drivers may not: undefined edges and zero vectors, unwritten or mismatched varyings, reserved words, derivatives in branches, exact colour compares.
2. Real client: log without `Couldn't compile`, pack still in the `Reloading ResourceManager` line.
3. `commands PACK` in a function, one after the other. GUI scale 2, 3 and 4 and one window that is not 16:9 for the HUD.
4. Pack off: is the server still usable? Another texture pack on top?
5. For 26.3 and later: `check PACK --mc 26.3 --compile` uses ShaderC, the compiler of the game (`apt install libshaderc1`, or the library of an installed client). `scripts/shader_port.py check PACK --mc 26.4.1 --game CLIENT.jar` tries every program of the game with the pack on top, also for packs from elsewhere.
6. Say what you did not test: GPU vendors, Iris shader packs, other mods.
