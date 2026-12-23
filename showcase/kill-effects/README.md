# Kill Effects

When a player kills another player, a short scene plays on that spot: a shark bursts out of the ground, a gate to hell opens, a lotus closes around the fallen player, a cat the size of a house sits down on them. Plain Minecraft Java 1.21.11: one resource pack, one data pack, no mod, no plugin. The body in the scene wears the skin of the player who died.

## Install

1. Copy `kill-effects-datapack.zip` into `world/datapacks` and run `/reload`.
2. Give `kill-effects-resourcepack.zip` to the players: `resource-pack=` in `server.properties`, or the folder `resourcepacks` of each player. Without it they see missing-model cubes instead of the scene.

If you already have a server resource pack, merge the folders. The pack brings its own item shader (`assets/minecraft/shaders/core`) so that glowing parts are bright on all sides. If your pack has one too, build without it: `make.py --no-shader`.

## Use

| Command | Who | What |
|---|---|---|
| `/trigger kill_effect` | everybody | opens the menu |
| `/trigger kill_effect set 2` | everybody | picks effect 2; `0` = none, `99` = a random one each time |
| `/execute positioned X Y Z rotated YAW 0 run function kill_effect:play/shark` | operator | plays one without a kill and without a body |
| `/function kill_effect:mobs/on`, `mobs/off` | operator | effects for killed mobs too, off by default |
| `/function kill_effect:stop_all` | operator | takes everything away at once |
| `/scoreboard players set #most kill_effect.time 16` | operator | how many effects may play at the same time |

Numbers: 1 Ground Shark, 2 Gate of the Damned, 3 Lotus Farewell, 4 Black Hole, 5 Heaven's Blade, 6 Giant Cat. To hand an effect to a player yourself: `/scoreboard players set NAME kill_effect.pick 3`.

## What happens in special cases

| Death | Result |
|---|---|
| Sword, arrow, TNT, or a fall within five seconds after a hit | plays: the game itself decides who the killer is |
| Without a killer, or killed by yourself | nothing |
| In a jump | plays on the ground, up to four blocks below; higher up it plays in the air. Above a slab the scene floats half a block |
| In the void | plays above that place, at the height of the killer |
| In water | plays where the player was |
| Several deaths in the same tick | one scene each |
| `keep_inventory`, armour | the real body becomes invisible and tiny until the respawn, so no empty armour stands there |
| Mobs, if switched on | no body; the scene starts where the experience appears, so a mob without experience has none |

An effect removes itself at the end. After `/reload` or a restart whatever is left disappears within five seconds.

The body is a `mannequin`: nobody can push or hurt it, but it does stop arrows and blows while it stands there.

## Cost

Measured on Paper 1.21.11 with three players nearby. "Updates" are the entity changes of the whole scene.

| Effect | Displays | Updates | Server time, 10 at once |
|---|---:|---:|---:|
| Ground Shark | 20 | 571 | about 2.4 ms a tick |
| Gate of the Damned | 20 | 638 | 2.5 ms |
| Lotus Farewell | 20 | 636 | 1.9 ms |
| Black Hole | 18 | 483 | 2.2 ms |
| Heaven's Blade | 22 | 330 | 1.6 ms |

A tick has 50 ms, and the empty test world needed 0.1 ms. So one effect costs about 0.2 ms a tick while it plays, and nothing afterwards. A player nearby receives 35 to 60 KB per effect.

## Change it, or add your own

`python3 -B make.py` turns every `site/models/kill_effect_*.bbmodel` into the two packs. `effects.json` holds what is not in the model. All times are seconds after the kill:

```json
{"id": "shark", "number": 1, "name": {"en": "Ground Shark", "vi": "Cá Mập Đất"}, "light": 11,
 "sounds": [{"at": 2.5, "sound": "minecraft:entity.evoker_fangs.attack", "volume": 1.4, "pitch": 0.6, "y": 1}],
 "particles": [{"at": 2.3, "particle": "minecraft:splash", "count": 60, "spread": [0.7, 0.3, 0.7], "speed": 0, "y": 0.4}]}
```

- `number` is what players type. Never change it later: the choice of a player is stored as this number.
- `light` 0 to 15: block light the scene brings along, so it can be seen at night.
- `skip`: bones that stay out of the game, patterns allowed. Default: the victim. `web_*` is always left out.
- `victim`: only for models without a bone "victim": `{"bone": "chest", "pin": [0, 20, 0], "until": 3.6, "min_y": 0}`.

Rules for a model:

1. A clip `kill` that plays once. It has to end with nothing visible.
2. A bone `victim`, 32 units tall, feet at the origin, looking north. Only its place, its turn and its even size reach the game. Scale it to 0 when it is gone.
3. At most 20 bones with cubes that move. Bones that never move on their own cost nothing: they join the bone that carries them.
4. No uneven scale above a turned bone. Displays cannot shear.
5. Bones for the website only are called `web_...`. A folder with such a name leaves out everything in it.
6. A clip with another name works too: `"clip": "devour"` in `effects.json`. A bone `hitbox` never shows; it is there for servers that play the file with ModelEngine or BetterModel.

`python3 -B scripts/clip_pack.py check MODEL.bbmodel` prints the cost of every clip and warns about all of this. `clip_pack.py pack OUT MODEL.bbmodel` exports ordinary clips, for example a looping statue, without the kill part.

## How it works

- **Movement.** One `item_display` per moving bone, all riding on one invisible root that counts the ticks. Instead of a new pose every tick, the tool finds the longest straight stretches of each part (at most 0.35 units, 0.02 blocks, off the real path) and sends only their ends with `interpolation_duration`. The client draws everything between.
- **The death.** Two hidden advancements fire inside the same death: `entity_killed_player` marks the dead player, `player_killed_entity` runs as the killer directly after it. So killer, victim and place always belong together.
- **The skin.** A loot table with `fill_player_head`, run as the dead player, writes his complete profile into a head. The mannequin is summoned with that profile, so the server looks nothing up.
