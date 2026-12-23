# Weapons in the hand and 3D crates

For guns, crossbows, halberds, daggers and lances that move in first person, and for crate openings as a scene. Minecraft Java 1.21.11,
data pack and resource pack only, Paper or the plain server. Two scripts do the work:

| Wish | Script | Finished example |
|---|---|---|
| "a flintlock with reload", "a halberd with a heavy blow" | `scripts/hands_kit.py` | `showcase/hands/weapons.json`, models `site/models/hands_*.bbmodel` |
| "a crate that bursts open", "prizes with chances" | `scripts/crate_kit.py` | `showcase/hands/crates.json`, model `site/models/hands_crate.bbmodel` |

A flat 2D sword with a new look needs none of this: use `pack_kit.py`, see [resource-and-data-packs.md](resource-and-data-packs.md).

## From one sentence to a pack

```
python3 scripts/hands_kit.py new weapons.json        five finished weapons; delete the ones nobody asked for
python3 scripts/hands_kit.py look weapons.json out   every scene as a picture strip, as the player sees it, without the game
python3 scripts/hands_kit.py pack weapons.json out   hands-resourcepack.zip and hands-datapack.zip
python3 scripts/crate_kit.py new crates.json
python3 scripts/crate_kit.py check crates.json --openings 1000
python3 scripts/crate_kit.py pack crates.json out
```

Weapons need **one restart** of the server: enchantments and damage types are read at the start only, `/reload` is not enough.
Crates work after `/reload`. Then `/function hands:give/all`, `/function crate:key/river`.

The smallest weapon is `{"id": "pistol", "kind": "gun"}`. Everything else has a default.

| kind | Buttons | Own settings (defaults) |
|---|---|---|
| `gun` | right: fire, left: reload | `magazine` 1, `damage` 13, `range` 48, `rate` 10 ticks between shots, `kick` 3 degrees, `shot` "ray", `spread` 0 degrees a shot may stray |
| `bow` | hold right: fire, left: reload | `magazine` 6, `damage` 6, `rate` 10, `speed` 2.8 blocks a tick, `shot` "arrow", `auto` true, `kick` 0.8, `spread` 0 |
| `melee` | left: blows in a row; hold right with `charge` | `damage` 7, `attack_speed` 1.6, `reach` [0, 3], `ready` 0.9, `charge` ticks of wind-up, `smash` {damage, radius, distance, cooldown}, `leap` push of the third blow |
| `lance` | left: thrust; ride and hold right | `damage` 4, `speed_damage` 1.1, `min_speed` 6, `dismount_speed` 9, `hold_seconds` 8 |

For all: `name` {"en", "vi"}, `color` of the name, `lore` (a text, {"en", "vi"} or a list of these, stands above the help lines), `model`, `scale`, `sounds` {scene: [[tick, sound, volume, pitch]]}, `feed` (an item that a reload uses up, for
example "iron_nugget"), `recolour` [["7f2d28", "2c5a8c"]] moves one colour of the model to another and keeps light and shade, `hud` false,
`give` {component: value} for anything else. Sneak and left click plays `inspect`; with blow weapons not before two seconds after the last blow, so nobody admires his dagger in a fight. `"marker": false` at the top switches the hit mark off.

A wish without a finished model ("a katana"): `{"id": "katana", "kind": "melee", "model": "hands_daggers.bbmodel"}` works at once with a borrowed
body. Say so to the user, and offer to draw the real one: see "Making a model". Without `model` the script lists what fits the kind.

## The components, checked in the 1.21.11 server

Names, ranges and defaults were read from the server classes and its item report.

| Component | What it does | Fields (default) |
|---|---|---|
| `piercing_weapon` | Left click is a stab: hits **everything** on the line, never breaks blocks | `deals_knockback` true, `dismounts` false, `sound`, `hit_sound` |
| `attack_range` | Where a blow reaches. Each value 0 to 64 | `min_reach` 0, `max_reach` 3, `min_creative_reach` 0, `max_creative_reach` 5, `hitbox_margin` 0.3 (0 to 1), `mob_factor` 1 (0 to 2) |
| `minimum_attack_charge` | Clicks before this part of the pause do nothing at all | 0 to 1 |
| `swing_animation` | Arm movement on a left click | `type` whack / stab / none, `duration` 6 |
| `kinetic_weapon` | Hold right: damage from speed | `delay_ticks` 0, `contact_cooldown_ticks` 10, `damage_multiplier` 1, `forward_movement` 0, three conditions `damage_`, `knockback_`, `dismount_conditions` |
| - its conditions | must be met for that effect | `max_duration_ticks` (needed), `min_speed` 0, `min_relative_speed` 0, both in **blocks a second** along the view |
| `use_effects` | What happens to the legs while the right button is held | `can_sprint` false, `speed_multiplier` 0.2, `interact_vibrations` true |
| `damage_type` | Own death message and tags for this weapon | id of a damage type |

- Kinetic damage = base attack damage of the player + floor(relative speed x `damage_multiplier`). Sprinting is about 5.6 blocks a second, a horse 7 to 14.
  `min_relative_speed` 6 therefore means "only for riders".
- Damage of quick weapons is swallowed by the half second in which a hurt body cannot be hurt again. The kit gives them an own damage type in the tag `bypasses_cooldown`.
- `attack_range` counts from the eye. A `min_reach` of 1.2 makes a halberd weak against somebody who stands close.

## How the buttons reach the functions

| Button | Trick |
|---|---|
| Right | `consumable` with `consume_seconds` 100000, animation `none`, sound `minecraft:intentionally_empty`. The item is "eaten" for a day; the advancement trigger `using_item` runs a function every tick while the button is down. Letting go = that function did not run in the last tick |
| Left | `piercing_weapon` plus an own enchantment with the effect `post_piercing_attack` and `run_function`. It runs on every click, also when nothing was hit. Before 1.21.11 a data pack could not see this |
| Hit, kill | advancements `player_hurt_entity`, `player_killed_entity` with the weapon in the main hand |

A push of the player himself is only possible through the enchantment effect `apply_impulse` (as the spear's Lunge does); functions cannot move a player.

## Frames

A scene is a clip of a `.bbmodel`. Every tick becomes one item model, `range_dispatch` on `custom_model_data` float 0 picks it, and one item
modifier with a score writes the number. Reload, draw and inspect are driven by the server at 20 frames a second; the wind-up of a heavy blow
uses `using_item` + `use_duration`, which the client counts alone, so it starts without any delay.

- `"hand_animation_on_swap": false` in the item file. Without it the hand dips at every single frame.
- The number is on the item, so a weapon that is put away in mid-reload would keep that pose. The kit sets it to -1 when another item comes into the hand. Below 0 the item shows the first picture of `draw`.
- The load is float 1 of the same component: it is dropped, traded and stored together with the item. The durability bar shows it too.
- Faces that look away from the eye are left out of first-person models. That saves about half of all faces.
- Other players see no gloves (`fp_*` bones are left out), but blows and shots move for them as well.

## Making a model

Copy `site/src/hands_pistol.py` or `hands_halberd.py`; colours, gloves and arms are in `site/src/hands_craft.py`.

| Rule | Why |
|---|---|
| Weapon points north, right fist on the origin, +X right | The game puts the origin of an item 0.56 right, 0.52 below and 0.72 before the eye. With the scale .62 the eye is at (-14.5, 13.4, 18.6) units |
| First-person display has only a scale | Then the pose in the clip is the pose on the screen, and `look` shows the truth |
| 1 texel = 1 unit in the whole set, cube sizes in whole units | One pixel size. At .62 a texel is as large as one of a vanilla sword |
| Groups | plain words, `barrel`, `left_hand`; cubes stay `cube` ([naming.md](naming.md)). Only the names in the next lines are read by the script |
| Bones `fp_*` | gloves, muzzle flash, smoke, cartridge: only for the holder |
| Bones `gui_*` | An own version for the slot: at most 45 units long, shaft at least 4 units, head or lock oversized, one clear brass or red area. Look at it at 16x16 pixels on a dark ground, beside the other weapons. A lance of 90 units is a hair there |
| `arms(c)` after the fists have moved | Turns both forearms to fixed elbows below the picture. Hand-set forearms pointed at the sky as soon as the weapon was raised |
| Clips `idle draw inspect` + `fire reload` / `strike1 strike2 .. charge smash` / `strike1 use` (lance) | the names the kit looks for. `idle` is one still frame; the game's own hand sway makes it live |

Rhythm that reads well at 20 frames a second:
- **The damage comes with the click, so there is no wind-up.** Frame 0 of a blow is already high up, frames 1 and 2 are the cut, everything after is the way back. Wind-up belongs to the held button.
- Recoil: 2 ticks up, 3 ticks back, 2 ticks a little too low, then rest. The view jumps by `rotate @s ~ ~-3` and sinks back over four ticks.
- The muzzle flash stands for two frames, never more. Smoke may stay six.
- One loud moment per reload (ram, slap, click), each with its sound on the same tick.

## Crates

```json
{"crates": [{"id": "river", "name": {"en": "River Crate", "vi": "Rương Bến Sông"}, "open": "here", "prizes": [
  {"item": "minecraft:diamond", "count": 4, "rarity": "rare", "chance": 9},
  {"command": "function hands:give/pistol", "show": "minecraft:stick", "components": {"item_model": "hands:pistol"}, "name": "Pistol", "rarity": "epic", "chance": 4}]}]}
```

| Setting | Meaning |
|---|---|
| `chance` | Percent, at most three digits after the point. All must add up to exactly 100, otherwise the script says what is missing |
| `weight` | Instead of chances, any numbers. Never mix the two |
| `open` | "here": the key opens the crate in front of the player, anywhere. "station": only at a place set with `/function crate:place/ID` |
| `rarities` | `{"mythic": {"name": "Mythic", "color": "#E0523C", "announce": true}}`; `announce` tells everybody. common, rare, epic, legendary exist |
| `command` | Runs as and at the winner. Give also `show` and `name` |
| `model` | Own `.bbmodel` with the clips `open` and `short` and the bones `prize`, `other_1` to `other_4`, `tint_*`, in any folder |
| `clips` | `{"open": "unlock"}` if the clips of your model have other names. Weapons take the same setting: `{"fire": "shoot"}` |

What makes it fair:
1. Key away, draw, and a note (score `owed`) in one function. Nothing can come between.
2. The note is paid 40 ticks after the prize has landed (`HOLD` in the script), so the player sees it before it is in his hand. In the same tick the kit takes the picture and the name off the crate. If the show is gone (left, `/reload`, restart), it is paid as soon as the player is there. A dead player waits until he is alive, because items given to the dead are lost.
3. `pay` clears the note **before** it gives. It is the only function that gives.
4. The name and the rarity float above the prize; the winner gets no second line in the action bar or the chat. The others read the announcement.
5. The preview (sneak + right click, or left click on a station) prints the same numbers the draw uses.

Everybody near sees the scene; a data pack cannot show displays to one player only. "Only for me" = open it in a room of his own.

## Pitfalls

| What happened | Reason and answer |
|---|---|
| All letters of the ammunition row were empty boxes | One bitmap glyph with `ascent` larger than `height`. The client then drops the **whole** font file, also the good entries. Pad the picture |
| The lance pointed to the upper left while the button was held | `kinetic_weapon` brings the game's spear pose: 65 degrees back and a quarter turn, made for flat spear pictures. `lowered()` in the kit has the formula; the display of every `use` frame undoes it |
| A tired lance wandered off at once | The client reads three phases from the durations of `dismount_`, `knockback_` and `damage_conditions`. Keep them in this order: hold - 60, hold - 20, hold (ticks) |
| The halberd dived out of the picture after a blow | With a roll near 90 degrees, pitch moves the weapon sideways and yaw moves it down. Look at the strip, do not trust the names of the axes |
| Only a brass butt was visible | The rear end of a long shaft comes towards the eye when the tip goes down. Keep it under 15 units behind the right fist |
| A sleeve ended in the air | Forearms need 45 units: they must leave the picture in every pose |
| The left arm hid the whole weapon | Handles belong beside or below the weapon, never on top. For a reload pass another elbow: `arms(c, left=(-62, -16, -2))` |
| Lid and lock of the crate looked sheared | A display cannot shear: no uneven scale on a bone while its child is turned. Finish the squash one tick before the lid opens |
| The beam looked like yellow planks | It was two units wide, opaque, one flat colour, and stood for two seconds in a flat yellow lid. Now: streaks one unit wide, pale at the foot (`shine`, not tinted), broken into single pixels at the top, over after 0.6 seconds, and the chest has real walls and a dark floor. Displays cannot fade: let the foot vanish first, then the beam, then the last pixels |
| The rays around the prize looked like loose sticks | Same fault, and two more. Solid pixels: item textures may be half transparent, so paint light with alpha 40 to 220. Mustard instead of gold: the game darkens upright faces to about three quarters, glowing ones too. Model such a plane lying back by 50 degrees (`rot=("x", 50)`) and set the bone upright again with -50: the game takes it for an upper side |
| White crosses lay over the name of the prize | `firework` particles are large. `end_rod`, few and slow, out of the open chest, stay small |
| The won halberd covered its own prize scene | Paid in the tick of the landing, it jumped into the empty hand and played its draw scene. Pay later, and let the prize leap towards the player and vanish in that very tick; if it stays, the weapon and its name are on the screen twice |
| White sheets across the screen at a shot | It was the arrow, half a block from the eye and lying sideways. `execute summon` tells all clients about the entity **before** the function sets its motion. Put `Motion`, `Rotation` and `Owner` into the summon itself (a macro line), two blocks ahead. `Rotation` of an arrow is minus yaw, minus pitch of the shooter |
| Bolts flew through somebody who stood close | An arrow that starts inside a body misses it. The kit starts it before the first body or block |
| The weapon popped up, vanished, and only then was drawn | The client shows a new slot at once, the server's first frame arrives a tick or more later. What waits in the bag must already be the first picture of `draw`, not the resting pose |
| The flying lock hid the burst | At the loudest moment nothing may cross the middle of the picture. Lids, locks and splinters fly to the sides |
| Slot pictures were darker in the game than in the drawing | A 3D model in a slot is shaded like a block. `"gui_light": "front"` in the slot model lights the side one sees; the kit writes it |
| Item names were aqua whatever the rarity said | The game lifts the rarity of everything enchanted. Give `item_name` its own `color` |
| Rows of the chances dialog were ragged | A dialog centres each line. The kit ends each line with more spaces than fit: the game cuts at the border, all lines are equally wide. Numbers are lined up with spaces of 4 and bold spaces of 5 pixels |
| For other players the couched lance pointed sideways | In third person the game turns what looks along +Y of the hand to the front. The kit keeps two views: upright at rest, `ahead` while the button is held |
| Prizes stayed coins, all light stayed white | The tags of the displays belong to `clip_pack.py`. Read them from the start function it writes, do not guess them |
| Weapon as crate prize filled the screen | Set `item_display:"gui"` for shown items; the kit does |

## Test in the game

1. Difficulty above peaceful (on Paper every world has its own: `execute in WORLD run difficulty easy`), a husk with `NoAI:1b` and 40 health 8 blocks ahead. Fire, reload, empty the magazine, let go too early, change the slot in mid-reload.
2. `/tick rate 5` shows every frame; the client follows. Good for films as well: record, then play four times faster.
3. Crate: open; open and sneak; open and `/reload`; open and leave, then come back. Count the items each time, `/scoreboard players get NAME crate.owed` must be 0 afterwards.
4. For pictures and films: a data pack with only `"filter": {"block": [{"namespace": "minecraft", "path": "advancement/.*"}]}` in its `pack.mcmeta` keeps
   advancement and recipe messages away; `gamerule show_advancement_messages false` alone leaves the pop-ups. Wait 20 seconds after joining for the chat lines, three after mounting for the dismount line.
   Start the recorder first and act when its file grows, or the draw scene is missing. Move old targets below the ground before `/kill`: no white puffs.
5. Second player beside you: does he see the blows, and no gloves?

Cost: a scene sends the held item once a tick to its holder and to everybody who sees him, by our count of its fields under 1 KB each (not measured on the wire). At rest nothing is sent. Reloads of 2 seconds are harmless; do not make an endless idle film this way.
