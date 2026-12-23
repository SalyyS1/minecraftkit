# Weapons, effects, armour, menus and HUD

For Minecraft Java 1.21.11. *(seen)* means observed in a real 1.21.11 client. File formats: [Resource packs and data packs](resource-and-data-packs.md).

## 1. Start with the tool

```
python scripts/pack_kit.py example > my-pack.json     # small description to start from
python scripts/pack_kit.py example --theme interface > ui.json          # every menu screen and the HUD in pixel frames
python scripts/pack_kit.py example --theme desert-pirate > pirate.json     # complete pack with shapes of its own, JSON only
python scripts/pack_kit.py kinds                      # every name you may use
python scripts/pack_kit.py build my-pack.json out
python scripts/pack_check.py out/NS-resources.zip --with out/NS-data.zip --vanilla client.jar
```

`out/` then holds both packs as folders and zips, and:

| File | For |
|---|---|
| `commands.txt` | ready commands, and the list of vanilla files the pack replaces for everybody |
| `strings.json` | the same for a plugin: menu titles, HUD glyphs per step, advances, effect timing |
| `preview.png`, `hud.png` | everything by name: weapons, items, armour **worn, front and back**, six frames per effect, buttons in all states, menus with title and items; and the HUD on a 427x240 screen. **Look at both before starting the game** |

Write `"style": "auto"` at the top level of every new description. Menus, buttons, tooltips and HUD then stand in a frame of real
material (section 7). Without it they keep the older thin frame, so that existing packs do not change by themselves.

In Python: `from pack_kit import Kit`, then `kit.effect(...)`, `kit.weapon(...)`, ..., `kit.write("out")`. The JSON keys are the
method names in plural, plus `extend` (names of your own, section 1b) and `shader_features`. Order matters: effects before the weapons that use them, items before the menus that contain them
(the JSON build sorts this itself). A wrong name stops the build with the list of valid ones.

Colours are ramps: a name (`ice`, `autumn`, `gold` ...) or any `"#RRGGBB"`, from which six hue-shifted steps are made. Themes for
menus: `spring summer autumn winter neutral desert pirate undead infernal arcane tech royal jungle`, or your own:
`{"base": "neutral", "frame": "#8A5CD0", "deep": "ink", "accent": "#E0457B", "page": "paper", "emblem": "gem"}`.
`frame` is the metal, `deep` the dark body, `page` the reading surface, `accent` the gems, ribbons and buttons. `deep_level` 0 or 1.

### 1a. Starting points

| Theme | Ramps | Weapons | Helmets, back | Effects and motifs | Icons |
|---|---|---|---|---|---|
| desert | sand brass teal linen | scimitar, trident, spellbook | turban + royal | slash `sand`, column `sand` | sun palm* eye |
| pirate | burgundy brass verdigris bone | scimitar, pistol, anchor, crossbow, axe | tricorne + cape with `skull` | shot `shard`, smash `drop`, burst `coin` | skull bones anchor wave |
| undead | bone obsidian moss | scythe, staff, dagger | skull, hood + tattered | claw `bone`, circle `skull` | skull moon flame |
| infernal | magma burgundy steel | greatsword `saw`, halberd | horned + bat | slash `ember`, smash `ember` | flame dragon |
| arcane | violet obsidian neon | spellbook, staff, wand | hood, wizard + tattered with `rune` | circle `spark`, spin `bolt` | rune eye gem |
| tech | steel ink neon | pistol, hammer, rapier | visor | shot `spark`, lance `bolt` | gear bolt |
| royal | royal gold linen | sword, halberd, shield | crown, winged + royal with `crown` | slash `feather`, burst `star` | crown shield |
| jungle | moss leaf wood | spear, bow, axe `double` | antlers + leaf | claw `leaf`, thrust `leaf` | leaf drop |

*added in the desert-pirate example; see 1b.

### 1b. Your own shapes, without Python

`extend` teaches the kit new names. Everything else in the description can use them like built-in ones.

```json
"extend": {
  "ramps":    {"sunset": ["#3A1024", "#6E1F2B", "#B0402B", "#E2743A", "#F7B05E", "#FFE8AE"], "mint": "#66CCAA"},
  "themes":   {"dune": {"base": "pirate", "deep": "wood", "accent": "teal", "page": "sand"}},
  "big_icons": {"apple": {"parts": [["disc", [3, 5, 20, 21], "blood", 3, "o"], ["line", [11, 5, 13, 1], "wood", 3, "2"]]}},
  "icons":    {"palm": {"rows": ["..44.44..", ".4433443.", "44.333.33", "...32...."], "ramps": ["leaf"]}},
  "emblems":  {"blades": {"rows": ["5...4", ".5.4.", "..a..", ".4.3.", "b...b"], "ramps": ["silver", "gold"]}},
  "motifs":   {"grain": {"sizes": [["5..4.", "..5..", ".4..5"], ["5.4", ".5."], ["4"]]}},
  "weapons":  {"cleaver": {"pose": "edge_heavy", "emblem_at": [21, 0], "parts": [
                 {"rod": {"from": 1, "to": 26, "wrap": "metal"}},
                 {"poly": {"points": [[23, 0.6], [25, 4.2], [20, 8.8], [14, 9], [18, 3.4], [18, 0.6]]}}, {"ball": {"at": [1.4, 0], "size": 1.8, "ramp": "metal"}}]},
               "relic": {"png": "relic.png", "pose": "sword"}},
  "helmets":  {"cap": {"base": "shell", "parts": [{"box": [7, 13, 7, 2, 3, 2], "ramp": "gem", "glow": 9}, {"sprite": {"icon": "skull"}, "at": [3.5, 9, 2.4]}]}},
  "wings":    {"banner": {"rows": ["...24 px wide, as seen from behind..."], "ramps": ["main", "trim", "gem"], "emblem_row": 10}},
  "drawings": {"totem": {"frames": [["454", "343"], ["545", "434"]], "ramps": ["ramp", "cap"], "ticks": 4}}}
```

- **Typed drawings**: `rows` of equal length. `0`-`5` are the steps of the first ramp (0 darkest), `a`-`f` of the second, `A`-`F` of the third, `u`-`z` of the fourth, `.` is empty. In `ramps` you may write a role (`blade metal grip gem`, `main trim gem`, `ramp cap accent`), so the user of the shape picks the colour. Or
  `{"png": "file.png"}`, relative to the description. `"outline": true` adds the ink line.
- **Big icons** are 24x24 and made of shapes: `disc [x0,y0,x1,y1]`, `box [x,y,w,h]`, `poly`, `line`, `dots`, then ramp, level, flags (`o` round, `f` flat, `x` hole, a digit = line width). Light, rim and outline are added. `pack_icons.py sheet icons.png` shows the 70 that are there.
- **Weapon parts** use weapon coordinates: first number along the weapon (0 butt, 31 tip), second sideways (negative is the lit upper-left side in the picture). Parts: `blade` (`from to width curve single fuller`), `rod`, `guard`, `ball`, `poly`, `stamp`; `width` and `curve` take a number or `[[position, value], ...]`.
- **Poses**: `sword heavy pole dagger tool bow crossbow gun shield`; `edge edge_heavy edge_pole` are the same but turned, so that the sharp side drawn at the lower right points down and forward in the hand. Use them for one-sided blades and axes.
- **Helmet parts**: `box [x, y, z, w, h, d]` or `sprite` + `at`, with `ramp level glow turn both thick plane`. One unit is one skin pixel, the head fills 4 to 12 on each axis, the face looks to z = 0. `both` mirrors a part to the other side. `turn` is `[axis, degrees, pivot x, y, z]`. `base`: `none shell guard`.
- **From Python**, for shapes that need code: `pack_weapons.register(name, draw, pose, emblem_at)`, `pack_armour.register_helmet(name, build)`, `pack_vfx.register(name, draw, plane, size, loop)`, `pack_items.register(name, make, ticks)`, and `add_ramp add_theme add_icon` in `pack_art`. Built-in names cannot be replaced.
- Dark `#RRGGBB` ramps climb in small steps, so that a dark red does not end in pink. The shadows of orange and yellow go to brown, not to wine red. A very light colour becomes step 4 or 5, so that the steps stay apart. For other steps write all six yourself. Orange ("tông cam"): theme and ramp `pumpkin`, or any orange as `accent`.

## 2. Choose the technique

| Wanted | Technique | Runs without shader |
|---|---|---|
| Item that moves in the slot and hand | animated texture (`.mcmeta`) | yes |
| Item that reacts: held button, cooldown, direction, hour, count | item definition node | yes |
| Slash, impact, magic circle | item display + number per tick | yes |
| Same, but fired very often (more than about 50 at once) | replaced vanilla particle, one command | yes |
| Worn wings, cape, fins | equipment layer `wings` | yes |
| Moving light on worn armour | animated trim sprite | yes |
| 3D helmet | item model on the head | yes |
| Menu with drawn background | glyph in the container title | yes |
| Bars around the hotbar, things at the top centre | action bar, boss bar name | yes |
| Things in screen corners | glyph with marker pixels | no: `core_shader_kit.py`, which pack_kit calls for `"corner"` |
| Buttons, text input | dialog: [Dialogs](dialogs-and-client-actions.md) | yes |
| Glow that flows, dissolving items | item effects of [core shaders](shaders-and-rendering.md) | no |

## 3. Weapons

```json
"weapons": {"frostfang": {"kind": "greatsword", "style": "crystal", "blade": "ice", "metal": "night", "grip": "night", "gem": "gold",
  "emblem": "flake", "glow": ["ice"], "effect": "frost_cut", "charge": "frost_charge", "title": "Frostfang", "tooltip": "winter"}}
```

- 22 kinds, 32x32, drawn on the diagonal like vanilla tools: `sword greatsword katana scimitar dagger rapier spear trident glaive halberd axe hammer anchor scythe staff wand fan spellbook shield pistol bow crossbow`. `style`: greatsword `broad saw crystal`; staff `prongs ring crook`; axe `single double`; dagger `straight wave`; bow `longbow recurve`; shield `kite round tower`. Every kind takes an `emblem`. `image` takes your own PNG or rows instead; `kind` or `pose` then picks the hand pose.
- A wrong or unused option is an error, never ignored.
- A 32x32 picture has two pixels per GUI pixel, crisp at GUI scale 2 and 4. At scale 3 the pixels are uneven but readable *(seen)*.
- `glow` lists ramps whose bright cells also shine in the dark. For a PNG: `["#28DCC8"]` (that colour and close ones) or `"bright"` (the lightest quarter).
- `effect` plays on every direct hit and after holding the use button for `charge_ticks` (default 20); `charge` is shown meanwhile. Hidden advancements do this (`player_hurt_entity`, `using_item`). A swing into the air cannot be detected by a data pack; a plugin can (`PlayerInteractEvent`, `LEFT_CLICK_AIR`). The effect is only a picture: add damage yourself in `fx/<name>`'s caller.
- `bow` and `crossbow` use the vanilla base items and get their drawing stages. Their effect plays on the entity the arrow hits. `shield` is a real shield with a raised pose. These three take no `charge`.
- The charge effect follows the player at its own place: `circle` and `column` on the ground, `gather` in front of the eyes.

**Hand pose.** Vanilla tools: third person rotation `[0,-90,55]` scale 0.85; first person `[0,-90,25]`, translation
`[1.13,3.2,1.13]`, scale 0.68. When you scale a weapon up it also grows to the right and leaves the screen in first person: move x and z
down together with the scale (the poses in `pack_weapons.py` do; `heavy` is `[-1.4,4.6,-0.8]` at 0.92). Left hand: same values with y and z of the rotation negated.

## 4. Items that move

```json
"animated": {"tide_flask": {"draw": "flask", "colours": {"ramp": "teal", "cap": "sand"}},
             "coin": {"image": "coin", "make": "spin"}, "relic": {"image": "my.png", "make": "shine", "ticks": 2}}
```

- `draw`: `flask orb flame_jar firefly_jar globe hourglass heart tome gem feather crate compass sundial` ...; `make`: `shine pulse spin bob` on any picture; or `frames`: a list of pictures. Equal neighbours become one frame with a longer time.
- All copies of an animated texture run on one clock. It cannot start when something happens. For that use a look.
- `interpolate` blends colours, not outlines: use it only when all frames have the same shape.
- **Looks** choose the model: `{"by": "use", "idle": "a", "steps": [[0, "b"], [0.6, "c"]]}` (seconds), `count`, `damage`, `cooldown` (part that is left, 1 to 0), `text` / `number` / `flag` (`custom_model_data` strings, floats, flags), `selected`, `view` (gui, hand, head), `daytime`, `compass`, `month`, `world`, and `{"layers": [...]}`. Every branch may be another look.
- `daytime` frame 0 is noon, `compass` frame 0 points up. `compass` target: `spawn lodestone recovery`.
- `use` needs an item that can be used. `consumable` with `consume_seconds: 3600, animation: "none"` makes any item holdable.
- **Cooldown sweep** (`cooldown_items`): the game starts `use_cooldown` only when the item is really used up, so the item is consumed in one tick and an advancement hands a fresh one back. Enchantments or damage on it are lost. A plugin does it better: `player.setCooldown(stack, ticks)`.

## 5. Effects

```json
"effects": {"frost_cut": {"kind": "slash", "ramp": "ice", "accent": "snow", "motif": "flake", "roll": 20, "scale": 1.2, "sound": "minecraft:entity.player.attack.sweep"}}
```

| kind | Lies | Good for |
|---|---|---|
| `slash`, `spin` | flat around the body, far edge 22 degrees down (`tilt`), leaning by `roll` | swords, scythes |
| `thrust`, `lance` | low in front of the player, sloping down 12 degrees; `lance` is thicker with three points | rapiers, spears / tridents, halberds |
| `cross`, `claw` | upright in front of the player | daggers / beasts |
| `burst`, `shot` | facing the camera | arrow hits / guns, with smoke in the accent colour |
| `smash`, `circle` | on the floor | hammers, casting; `circle` loops for `seconds` |
| `column` | upright, turns to the camera | spouts, beams |
| `gather` | faces the camera, loops | charging |

`/function NS:fx/<name>` plays it where the caller stands and looks. Own frames: `images: [...]` plus `plane` (`flat floor camera upright facing`).

How it works, for a plugin or for changes:

1. Item definition `fx/<name>`: `range_dispatch` on `custom_model_data` floats, one model per frame, all on one texture sheet.
2. Spawn an `item_display` with that `item_model`, `brightness:{sky:15,block:15}` and the rotation of the player.
3. Every tick add 1 to the float; remove the entity after `frames * ticks`. The data pack does it with one scheduled function that stops when no effect is left.

```java
// Paper; values from strings.json -> effects
ItemDisplay d = world.spawn(at, ItemDisplay.class, e -> { e.setItemStack(frame(0)); e.setBrightness(new Display.Brightness(15, 15)); e.setPersistent(false); });
new BukkitRunnable() { int i = 0; public void run() { if (++i >= FRAMES) { d.remove(); cancel(); } else d.setItemStack(frame(i)); } }.runTaskTimer(plugin, 1, TICKS);
// frame(i): any item with setItemModel(new NamespacedKey("demo", "fx/frost_cut")) and CustomModelDataComponent floats [i]
```

- **Light on item faces** *(seen)*: items are shaded by the axis a face points to, even at brightness 15 and with `shade: false`. Faces that point up are full bright; upright ones look washed out. The tool therefore builds upright pictures from an "up" face that leans 40 degrees in the model (still counted as "up") and turns the rest in the display. Do the same for your own glowing planes.
- A flat sheet at hand height is seen almost from its edge in first person. That is why cuts are tilted and stabs start 0.6 blocks below the eye.
- Motifs: `petal leaf flake drop spark ember star coin sand skull bone smoke bolt feather shard none`. Motif and colour decide what a shape reads as: a green cut with red round drops looks like a flower, the same cut in `bone` with `shard` looks like a wound.
- Alpha works in item models, but keep it in a few steps; soft gradients look like blur next to pixel art. Alpha 245 to 253 is reserved by the shader kit for item effects.
- `particles` in the description replaces the frames of a vanilla particle: `{"sonic_boom": {"name": "nova", "kind": "burst"}}`. One `/particle` command, no entity, but that particle changes for everyone, everywhere, and always faces the camera.

## 6. Armour

```json
"armour": {"frost": {"style": "scale", "main": "ice", "trim": "gold", "gem": "coral", "helmet": "horned", "wings": "crystal", "glow": "snow", "tooltip": "winter"}}
```

- `helmet`: `horned winged antlers finned kabuto crown star wreath wizard tricorne turban hood visor skull cowboy conical`, real 3D on the head. Leave it out for a flat one.
- `wings`: `petal fin leaf crystal feather` hang open; `cape tattered royal bat` are drawn as seen from behind. `emblem` puts any icon in the middle of the first three capes.
- **Why capes are special** *(seen)*: the two halves hang from the shoulders, turned by 15 degrees, and cross at the spine. A picture painted straight onto the texture shows only in part and a centred emblem falls into two pieces. The tool projects the straight drawing onto the turned halves (texture 256x128). At rest there is room for 11 px at the top and 20 px at the bottom. Both halves share one texture, so a cape is always left-right symmetric; an emblem that is not gets its left half mirrored.
- `glow`: a light line that runs from the shoulders to the feet; needs the generated data pack and a server restart (trim registries).
- `names`, `extra`: per piece, for example `{"boots": {"enchantments": {"minecraft:feather_falling": 3}}}`.
- The techniques, and what vanilla cannot do for arms and legs: section 6 of the format guide.

## 7. Menus

**Choose the frame first.** `style` is the material, `theme` the colours. `pack_frames.py all out.png` shows all of them, `pack_frames.py sheet out.png --family ruin --theme undead` every part of one.

| Family | Looks like | Settings |
|---|---|---|
| `timber` | beams, iron corner plates, ivy, sign on chains | autumn viking neutral |
| `bough` | living branch, leaves, blossoms | spring fairytale |
| `scroll` | torn paper between two rolls, wax seal | pirate |
| `ruin` | broken blocks, moss, candles; sandstone when the page is `sand` | desert jungle horror |
| `iron` | riveted plates, spikes, horns, glowing seam | infernal |
| `brass` | pipes, flanges, gears, a gauge | western |
| `lacquer` | posts under a curved tile roof, lanterns | sakura vietnam xianxia |
| `candy` | candy cane, icing, sweets | candy holiday |
| `frost` | ice crystals, icicles, snow | winter |
| `bone` | a spine, skulls on the corners | undead |
| `hull` | bolted plates, light strips | tech cyberpunk |
| `gilt` | gold moulding, curtains | royal heaven |
| `tome` | leather cover, gold corners, bookmark | arcane |
| `reef` | rope, coral, shells | summer undersea |

`"auto"` takes the family from the theme name, else from its emblem. The old names `fantasy tech stone parchment neon minimal` lead to the family that keeps their idea.

**Ready screens.** One line gives a complete layout; every option has a default, `pack_kit.py kinds` lists them.

```json
"style": "auto",
"menus": {"shop":  {"screen": "shop", "theme": "winter", "title": {"en_us": "Shop", "vi_vn": "Cửa Hàng"},
                    "goods": [{"item": "frostfang", "price": 60, "rarity": "epic"}, {"item": "minecraft:bread", "price": 5}]},
          "tree":  {"screen": "skills", "points": 3, "nodes": [{"at": [4, 4], "icon": "star", "name": "Awakening", "state": "done"}, {"at": [2, 4], "icon": "sword", "name": "Blade", "from": 0}]},
          "daily": {"screen": "daily", "day": 3}}
```

| `screen` | Main options |
|---|---|
| `shop` | `goods` (6), `categories` `[icon, name]` (3), `chosen`, `purse`, `note` |
| `profile` | `stats` `[icon, name, share, value]` (5), `rank`, `level`, `shortcuts` (4). The head of the player who runs `menu/<name>` stands on the figure |
| `skills` | `nodes` two cells apart, `state` done open locked, `from` = index of the parent; `points` |
| `crate` | `reel` of 7 `[item, rarity]`, the 4th wins; `prizes` (7), `keys` |
| `quests` | `tabs`, `tab`, `quests` (5), `quest` = the one opened. A tab or page is a menu of its own: make one per tab |
| `daily` | `rewards` (7), `day` 1 to 7 |
| `settings` | `options` `[icon, name, on]` (5). The switch is the item `toggle/switch` with `custom_model_data` strings `on` or `off` |

- `strings.json` -> `menus.<name>.cells` says what each slot is (`ghost/shop_group1`, `button/shop_buy`); a plugin switches on that. `ghost/...` is an invisible item with a name.
- Words of the kit exist in English and Vietnamese. A menu with one language takes `"words": "vi_vn"` to get the Vietnamese ones.
- Long numbers are shortened to fit their card (`12.5K`). Under the mouse the game draws brackets over the edge of a slot: a label stays readable when its top is 2 to 9 px below the upper edge of its row (`17 + 18r`). Skill nodes go into columns 1 to 7; in column 0 or 8 the medallion lies on the frame.
- Your own layout, with the same widgets the screens use:

```json
"bank": {"rows": 6, "title": {"en_us": "Bank", "vi_vn": "Ngân Hàng"}, "theme": "winter", "slots": "none",
  "widgets": [{"card": [6, 16, 80, 40], "face": "accent", "mark": "epic"}, {"icon": "chest", "size": 24, "x": 12, "y": 24}, {"label": {"en_us": "Vault", "vi_vn": "Kho"}, "x": 40, "y": 30},
              {"slots": [5, 0, 4, 2], "state": "rare"}, {"bar": [8, 62, 78, 9], "fill": 0.4, "ramp": "gold"}],
  "items": {"5": "frostfang", "45": "button/buy"}}
```

- Only with a family: `card tabs title node figure paragraph stamp rays`, `icon` with `size: 24`, rarity names as slot `state` (`common uncommon rare epic legendary mythic`), and text per language.

- `slots` are `[column, row, columns, rows]` with state `normal accent chosen locked`. `icon label bar panel line link button picture` (drawn in the order you write them) take pixels from the top left of the vanilla screen: slot `(c, r)` begins at `7+18c, 17+18r` and is 18 px big.
- `link` joins two cells with a line (`on: true` is gold): draw links first, then the slots on top. That is a skill tree.
- Vanilla containers have 3 rows (barrel) or 6 (double chest); `/function NS:menu/<name>` places them. 1, 2, 4, 5 rows need a plugin: `Bukkit.createInventory(holder, size, title)` with the title from `strings.json` (`GsonComponentSerializer`).
- **Vanilla does not lock slots.** Without a plugin players take the items. In a plugin cancel `InventoryClickEvent` *and* `InventoryDragEvent`.
- `picture`: PNG, rows, `{"draw": "flask"}`, or a ready map: `{"map": [162, 108], "ground": "sand", "water": "teal", "seed": 21, "dunes": true, "marks": [{"icon": "skull", "x": 82, "y": 56}], "route": [[27, 81], [45, 45]]}`.
- Buttons are items: `"buttons": {"buy": {"text": "Buy", "icon": "coin", "width": 3}}`. Put `button/buy` into the leftmost slot, item `blank` into the others, and switch the state by `custom_model_data` strings: `normal hover pressed disabled`. The game has no hover event for slots; `hover` is for "selected".
- In the older flat frame, text drawn into the picture cannot be translated. Words on button items never can: they use the first language.

**The arithmetic**, if you do it by hand. The title starts at (8, 6), its baseline is at y 13. For a picture that begins `px, py` outside the screen:
shift `-(8+px)`, glyph with `ascent = 13 + py`, shift `8 + px - (width + 1)`. Net movement zero, so the title stays in place. The screen is `176 x (114 + 18 * rows)`. The word
"Inventory" is drawn 3 px below the last row in dark grey: leave paper there.

**Without the pack** the title must still be readable. A glyph string shows boxes. The tool uses a trick that works for any text:
`{"translate": "menu.demo.shop", "fallback": "Shop", "with": [glyphs...]}` and a language file in the pack that contains only `"%1$s"`. With the pack the glyphs appear, without
it the fallback. A second language uses `"%2$s"`.

Items are different *(seen)*: an unknown `item_model` is a magenta cube and an unknown `tooltip_style` a magenta box behind readable text. Names and
titles stay, looks do not. So make everything readable without the pack first. `require-resource-pack=true` locks out everybody who refuses, and since the font hole of
November 2026 (see `pack_check.py`) more players do; a plugin can add both components only for players who accepted.

## 8. HUD

**Replace the vanilla parts.** These sprites exist once in the game, so they change for everybody who has the pack. The kit writes them only when you ask:

```json
"interface": {"theme": "undead", "hud": "orbs", "second": {"source": "score:demo.mana", "ramp": "ice"}},
"bosses": {"king": {"title": {"en_us": "The Hollow King", "vi_vn": "Vua Rỗng"}, "icon": "skull", "color": "purple"}}
```

| `hud` | What the player sees | How |
|---|---|---|
| `hearts` | the vanilla rows in new shapes; `life` heart gem drop blossom vial cell, `food` drumstick bread berry fish cell, `armour` shield plate scale cell | sprites only, no functions |
| `orbs` | two glass globes beside the hotbar, armour and breath as cells | vanilla rows become invisible, `hud/show` draws |
| `cells` | slanted energy cells on two plates | the same |

- `parts` limits the change: any of `hud hotbar xp boss_bars toasts tooltip cursor`. `second` replaces food in the right globe or plate; the real food bar is then invisible.
- `orbs` and `cells` hide the hearts of the game, so **every player gets the HUD by itself**, also after a new join, a restart or `/reload`. `hud/hide` switches it off for one player until `hud/show`. The globes need a GUI at least 350 px wide. The life bar is full at the player's own maximum, so more than ten hearts work; golden hearts are a gold strip (cells) or ring (globe) on top.
- `"letters": true` also gives the game the pixel letters of the kit, so "Inventory", item counts and tooltips match the menus. Not together with the ESC window of `dialog_kit.py`: that one is placed by the widths of the vanilla letters.
- The level number stands in the middle, 27 to 36 px above the edge, in vanilla green: keep 11 px free on both sides of the middle there. Crosshair and locator bar are untouched.
- `function NS:boss/<name>/show` and `/hide`. The setting is a glyph in the bar's name, the fill is the vanilla bar behind it: `bossbar set NS:boss_king value 60`. It is 28 px high, so keep the line below it free. Yellow is reserved for the HUD.
- `{"id": "quest", "tracker": 116, "title": "First harvest", "icon": "scroll", "corner": "right", "source": "score:demo.quest", "steps": [{"text": "Bring 12 sheaves.", "share": 0.5, "count": "6/12"}]}` is a note on the screen; the score picks the step. Its words are a picture, so they have one language.

**Parts of your own**

```json
"hud": {"theme": "winter", "parts": [
  {"id": "health", "gauge": [80, 8], "icon": "heart", "ramp": "blood", "x": -91, "bottom": 52, "source": "health"},
  {"id": "mana", "gauge": [80, 8], "icon": "drop", "ramp": "ice", "mirror": true, "x": 2, "bottom": 52, "source": "score:mana", "max": 100},
  {"id": "compass", "compass": 120, "x": -60, "top": 4, "source": "yaw"},
  {"id": "gold", "number": 4, "corner": "bottom_right", "offset": [-6, -5], "source": "score:gold"}]}
```

- `x` counts from the middle of the screen. `bottom`: pixels from the lower edge to the *top* of the picture. `top`: from the upper edge.
- `corner` + `offset`: `top_left top top_right left center right bottom_left bottom bottom_right`; the same corner of the picture sits there at every window size. This adds core shader files. If you use a second pack with text shaders, merge both as the last step: `core_shader_kit.py build OUT --merge A --merge B`.
- Kinds: `orb`, `cells`, `tracker`, `gauge`, `number` (fixed number of digits), `compass`, `frame`, `picture` (a list = one picture per step; `wrap` for a turning arrow), `label`.
- **Text made elsewhere**, for example gauges of `core_shader_kit.py`: `{"id": "hp", "channel": "bossbar0", "states": [component, ...], "source": "health"}` shows one ready component per step; `digits` + `style before after` a number from your own strings; `component` one that never changes. Each must have a total width of 0.
- `"plain": {"actionbar": {"text": "Mana"}}` beside `parts` is what players without the pack read on that line instead of boxes. It may contain `{"score": ...}`.
- Sources: `health absorption food armor air xp level yaw score:<objective>`. `/function NS:hud/show` and `hud/hide`, per player; who has it keeps it after a new join.
- A compass takes `"letters": "BĐNT"` (north, east, south, west) for another language than English.
- In a plugin send the strings of `strings.json`: `before + glyphs[step] + after` for each part, joined. Each part has net width 0, so parts never push each other.

| Line | Text line begins at | `ascent` for a picture whose top is at |
|---|---|---|
| boss bar number n (0 first) | y = 3 + 19n | `y` from the top: `10 + 19n - y` |
| action bar | 72 px above the lower edge | `b` px above the lower edge: `b - 65` |

Both lines are centred: a string of net width 0 starts exactly in the middle. A single extra pixel moves everything by half a pixel, so count the `+1` of every glyph.

Rules that keep a HUD usable:

- The action bar fades after 3 seconds, so the HUD writes it four times a second. **Every other action bar message is lost at once**: say "not enough coins" in the menu itself (a `state` in a dialog), in the chat or as a title. Or run `function NS:hud/pause` as the player right before the message: the HUD then leaves the line alone for two seconds.
- A boss bar has one name for everybody who sees it. Personal text needs one bar per player; the tool names them `hud_<id>_<line>`.
- The bar itself is hidden by an empty sprite. The tool uses yellow, so yellow bars of other plugins become invisible too.
- `score:mana` reads the objective `mana`. The tool creates it (`dummy`) and starts every player at 0; changing it is up to your functions or plugin.
- Vanilla hearts and food stay. To hide them for all players with the pack: `"shader_features": {"hide_hud": {"pieces": ["hearts", "food"]}}`; then your bars may sit at `bottom` 41.
- Show the HUD only to players whose client accepted the pack (`PlayerResourcePackStatusEvent`), or give `plain`; otherwise the others see boxes.
- Leave 40 px above the hotbar free of anything that matters: item names appear there.

## 9. Pixel art rules the tool follows

Light from the top left. One ink outline. Six steps per colour, dark steps towards violet, light steps towards yellow. Panels, buttons and slots use the same frame, so
a pack looks like one hand made it. If you add your own pictures, take the frame from `pack_art.panel()` and the colours from `pack_art.ramp()`, and check them in `preview.png` next to the rest.
One GUI pixel per texture pixel: scale nothing. Icons on a slot of the same colour vanish; use another slot state.

## 10. Pitfalls that really happened

| Symptom | Cause |
|---|---|
| Wings are magenta although the file exists | the chestplate has a trim, and there is no `trims/entity/wings/` sprite |
| Effect looks grey and flat | upright faces are shaded; see section 5 |
| Slash is a thin line in first person | no tilt |
| A magic circle fills the screen while charging | it was moved in front of the eyes; floor effects belong to the feet |
| Emblem on a cape is split | painted onto the texture halves instead of projected |
| Highlights of a dark red armour are skin pink | a ramp that jumps too far in brightness |
| Big weapon leaves the screen | scaled, but x and z not moved |
| "Ascent higher than height" and the whole font is gone | raised text in a font with low cells |
| A double chest splits into two single ones | `setblock` without `strict`; the right half (facing south) is the *west* block and holds slots 0 to 26 |
| Item disappears after using it | a one-tick `consumable`; give it back or use a long one |
| A command over RCON closes the connection | RCON takes 1446 bytes; put long commands into functions |
| `item modify` on the head of a profile menu fails | it was run by the console; the function needs a player as executor |
| HUD parts move when a number changes | digits of different width or a missing leading place |

## 11. Test recipe

1. `pack_check.py` both ways, zero findings. Look at `preview.png` and `hud.png`.
2. Search both logs for your namespace after the start: no line.
3. `/function NS:give/all`. Hold every weapon in first person, then F5 twice. Hold use, hit a mob.
4. `/tick rate 4`, then every `fx/` function from your own eyes and from a second camera; `/tick rate 20` afterwards.
5. Wear each set on a `mannequin`; look at the back and the sides, and watch the light line pass once.
6. Open each menu at GUI scale 2, 3 and 4, and the HUD also in a window that is not 16:9.
7. Remove the pack and open a menu again: its title must be words.
