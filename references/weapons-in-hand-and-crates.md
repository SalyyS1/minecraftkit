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
| `gun` | right: fire, left: reload | `magazine` 1, `damage` 13, `range` 48, `rate` 10 ticks between shots, `kick` 3 degrees, `shot` "ray" |
| `bow` | hold right: fire, left: reload | `magazine` 6, `damage` 6, `rate` 10, `speed` 2.8 blocks a tick, `shot` "arrow", `auto` true |
| `melee` | left: blows in a row; hold right with `charge` | `damage` 7, `attack_speed` 1.6, `reach` [0, 3], `ready` 0.9, `charge` ticks of wind-up, `smash` {damage, radius, distance, cooldown}, `leap` push of the third blow |
| `lance` | left: thrust; ride and hold right | `damage` 4, `speed_damage` 1.1, `min_speed` 6, `dismount_speed` 9, `hold_seconds` 8 |

For all: `name` {"en", "vi"}, `model`, `scale`, `sounds` {scene: [[tick, sound, volume, pitch]]}, `feed` (an item that a reload uses up, for
example "iron_nugget"), `recolour` [["7f2d28", "2c5a8c"]] moves one colour of the model to another and keeps light and shade, `hud` false,
`give` {component: value} for anything else. Sneak and left click plays `inspect`. `"marker": false` at the top switches the hit mark off.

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
- The number is on the item, so a weapon that is put away in mid-reload would keep that pose. The kit resets it when another item comes into the hand.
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
| Bones `fp_*` | gloves, muzzle flash, smoke, cartridge: only for the holder |
| Bones `gui_*` | A short version for the slot. A lance of 90 units would be a hair there |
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
| `model` | Own `.bbmodel` with the clips `open` and `short` and the bones `prize`, `other_1` to `other_4`, `tint_*` |

What makes it fair:
1. Key away, draw, and a note (score `owed`) in one function. Nothing can come between.
2. The note is paid when the prize lands. If the show is gone (left, `/reload`, restart), it is paid as soon as the player is there. A dead player waits until he is alive, because items given to the dead are lost.
3. `pay` clears the note **before** it gives. It is the only function that gives.
4. The preview (sneak + right click, or left click on a station) prints the same numbers the draw uses.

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
| A beam of solid light hid the prize | Single streaks with air between them, and gone before the prize lands |
| For other players the couched lance pointed sideways | In third person the game turns what looks along +Y of the hand to the front. The kit keeps two views: upright at rest, `ahead` while the button is held |
| Prizes stayed coins, all light stayed white | The tags of the displays belong to `clip_pack.py`. Read them from the start function it writes, do not guess them |
| Weapon as crate prize filled the screen | Set `item_display:"gui"` for shown items; the kit does |

## Test in the game

1. Difficulty above peaceful (on Paper every world has its own: `execute in WORLD run difficulty easy`), a husk with `NoAI:1b` and 40 health 8 blocks ahead. Fire, reload, empty the magazine, let go too early, change the slot in mid-reload.
2. `/tick rate 5` shows every frame; the client follows. Good for films as well: record, then play four times faster.
3. Crate: open; open and sneak; open and `/reload`; open and leave, then come back. Count the items each time, `/scoreboard players get NAME crate.owed` must be 0 afterwards.
4. Second player beside you: does he see the blows, and no gloves?

Cost: a scene sends the held item once a tick to its holder and to everybody who sees him, by our count of its fields under 1 KB each (not measured on the wire). At rest nothing is sent. Reloads of 2 seconds are harmless; do not make an endless idle film this way.
