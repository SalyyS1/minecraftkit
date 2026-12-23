# Bosses: model, skills, fight

For creatures with phases and several attacks. Read [model-craft-playbook.md](model-craft-playbook.md) first; shapes, textures and the
library `scripts/model_kit.py` are explained there.

## Five finished bosses

Look here before you model: one of them may be the wish, or a good start for it. All five sit in one plugin, BossStage. They walk, warn, hit,
change form at half health, fall and leave loot.

| Id | Who | Suits |
|---|---|---|
| `boss_tempest` | Orzhakar, a storm dragon with broken chains and lightning; 900 HP | dragon, thunder, sky, sect, fantasy |
| `boss_ancient` | Khorundal, a stone colossus with a temple on one shoulder; 1200 HP | temple, jungle, ruins, golem |
| `boss_modern` | Red Light, a giant of road works, traffic light as head; 800 HP | city, robot, cyberpunk |
| `boss_beast` | Crescent Horn, a buffalo warlord with a bronze drum; 720 HP | beast, field, tribe, Vietnam |
| `boss_yule` | Krakemund, the nutcracker king with a candy scythe; 800 HP | Christmas, winter, toys |
| `boss_slime` | King Glup, a slime with crown and moustache; mini boss, three skills, no second form; 300 HP | starter dungeon, fun, fantasy |

The files are not in the installed kit. In a project `mckit.py get BossStage-1.1.0` fetches the plugin; by hand (Paper 1.21.11):

| File | SHA-256 |
|---|---|
| [BossStage-1.1.0.jar](https://salyys1.github.io/minecraftkit/downloads/BossStage-1.1.0.jar), all six bosses inside | `2353fd070ddd60fb84c70fe63c57c44283a2521987cb8e6ebb8e5ddc4af241b0` |
| `BetterModel-2.2.0-paper.jar` from [Modrinth](https://modrinth.com/plugin/bettermodel/versions), draws the models; the last version for Java 21 | `625b96e1e710c530656eba4973070b4433b349f4636c1fe92f4249d238ff83af` |
| [BossStage-source.zip](https://salyys1.github.io/minecraftkit/downloads/BossStage-source.zip), only to change the plugin | |

1. Both jars into `plugins/`, start once. In an MCKit project they belong into `extra/plugins/`.
2. BetterModel writes `plugins/BetterModel/build.zip`, the resource pack. Players need it, or they fight something invisible. In a project
   `mckit.py try` fetches it at the first start and joins it with the project's own pack (it lies in `extra/plugins/BetterModel/` then).
3. Flat ground, 20 blocks free: `/boss spawn boss_tempest`. Also `/boss skill ID SKILL`, `/boss npc MODEL`, `/boss list`, `/boss stop`; operators only.

Loot, language and damage: `plugins/BossStage/config.yml`. Names, health and hits: `plugins/BossStage/bosses/ID.json`. The models are in
`plugins/BossStage/models/`, ready for Blockbench: a new colour, another head or another name is much faster than a boss from nothing.
In the repository the scripts that wrote them are `site/src/boss_*.py`.

## A boss behind a menu button

Players may not use `/boss`, and a button acts as the player. So the button runs a function, and that one schedules the next: a scheduled function runs
as the server, which may. The same works for the command of every plugin. Three files in `extra/boss/data/NS/function/boss/`, the button is
`"click": {"run": "NS:boss/call"}`:

```mcfunction
# call.mcfunction, as the player. BossStage puts the tags bossstage and bossstage.ID on every boss.
execute if entity @e[type=iron_golem,tag=bossstage] run return run tellraw @s {text:"The dragon is already here!",color:"gold"}
tellraw @s {text:"Dark clouds gather...",color:"aqua"}
schedule function NS:boss/enter 2s

# enter.mcfunction, as the server
function NS:boss/spawn {id:"boss_tempest"}

# spawn.mcfunction. The line needs its $: functions load before plugins, and only a macro line is read when it runs.
$execute in minecraft:overworld positioned 0.5 64 40.5 rotated 180 0 run boss spawn $(id)
```

- Two quick clicks give one boss: `schedule` replaces a call that still waits.
- A place without players nearby is not loaded. Take the player there first (`function NS:map/go/arena` in `call`) or `forceload` the arena.
- The boss belongs to everybody. For a price, take the coins in `call`, after the check.

## Order of work

1. **One idea.** Something nobody forgets, and better if it carries the fight: a traffic light as head tells when it is safe to attack.
2. **Skills on paper.** Four to six, each with another answer from the player: step aside, get close, run out, jump, break something.
3. **Blockout in one flat colour** from front, three-quarter and side. Do not go on before the shadow alone is impressive.
4. Texture, glow layer, effect geometry in bones of their own (`ring`, `crack`).
5. Clips, then the sidecar file with hit times read from the clips.
6. Contact sheets of 10 to 14 frames per clip. Fix the weakest clip. Repeat.
7. The fight in the game. Speed, reach and hitboxes are only right when somebody was hit by them.

## The contract

A model that follows it plays in BossStage, in the viewer of the website and, with other names, in other engines.

| Part | Rule |
|---|---|
| File | One `.bbmodel`, free format, cubes up to 48 units, UV per face, embedded PNG up to 256x256, bones in lower_snake_case |
| Bones | The tree follows this body, not a pattern: see "The tree in the file". What leaps, spins or falls as a whole hangs on one bone, effects do not hang on it. `hi_head` follows the look |
| Hitbox | A top bone `hitbox` with one cube without a picture. Width and height in units = blocks x 16 / scale, the height of its pivot = the eyes. Parts that reach far out get their own, such as `b_head` on a long neck |
| Loops | `idle`, `walk` or `fly`, closed without a jump |
| Single clips | `spawn`, 4 to 6 skills named as one types them into a config (`slam`, `jump_slash`, `tail_spin`), one for the change, `hurt`, `death`. The sidecar file calls them by `clip`, the change by `phase2_clip`. A clip ends where its motion ends |
| Second form | One clip serves both forms. Fire, warpaint, antlers are bones that are hidden in Blockbench (closed eye); the boss file names them in `phase2_show`, and what is lost in `phase2_hide`. The plugin switches them. A second clip only where he moves in another way, mostly `idle_rage` and `walk_rage`; another word than `rage`: `"phase2_clips": "burning"` |
| Skill | Wind-up 0.6 to 1.4 s with a clear shape, hit, recovery of at least 0.5 s in which the boss is open |

`data/<id>.json` beside it: name, scale, hitbox, health, speed, colour of the bar, `phase2_at`, and per skill the clip, length, cooldown, range,
phase, an optional `charge` (light that gathers on a bone before the blow) and its `hits`. A hit has `at` (seconds in the clip), `shape` (`circle cone lane ring target self`), its size in blocks, `damage`, `push`,
`lift`, `effect`, `particle`, `sound`. Copy one of the five and change it. Reach in blocks = units x scale / 16: compare every hit with the picture.

## The tree in the file

Whoever buys, edits or debugs the model reads its outliner first. Three questions decide it:

- **What moves on its own here?** A golem that is held together by fire has fists beside its body, not at the end of its arms. A robot begins at the
  hips. A slime has no limbs, everything floats in the jelly. Bones that never move by themselves become cubes of the bone that carries them.
- **Who looks it up?** Hitbox, head, parts that are switched, a point where light gathers. These need a name of their own; the rest needs none.
- **When is it used?** Effects lie in one folder (`vfx`), or in a folder of the attack that owns them (`gifts`, `pillars`). A clip that uses nothing in a folder
  needs one key at the folder instead of one key at every ring and spark. With the twins gone too, the lines that only say "size 0" fell by 42 to 80 % in the six bosses.

In a generator, build with whatever helper bones the motion needs and write the tree at the end: `site/src/rig.py` does it for the bosses. It hangs finished
bones elsewhere, joins those that move together, keeps picture and motion, and stops when something would shift.

**Forms without twins.** `slam` and `slam_rage` with the same motion are one clip and a switch. Clips that play once carry the flag `override`: a bone they do not key,
and whose parents they do not key either, goes on with the loop below. So the stone plates circle on while he slams.

## Shape and texture

- Render the blockout in one flat colour from front, three-quarter and side before any texture. The first colossus was a fridge: raising the chest 14 units off the pelvis, pushing the hands 8 out and 10 forward and leaning the chest 9 degrees fixed it without one new cube.
- One unusual owner of the outline per boss: horns with two hard corners like a lightning bolt; one shoulder with a temple roof and a tree, the other raw rock; a candy cane taller than its king.
- Dragon neck: write the pitch of every bone in world degrees. 30, 72, 116, 112, 62, head -10 gives the S. Tail: 8 bones of 14 units, width 15 to 4.
- Wings: arm, forearm, three fingers of two bones. Every finger carries its own membrane plane 40 to 46 units deep, 0.4 units apart in depth. The fan opens and closes, no skinning needed. Sweep the arm back 20 degrees, or the wings hide the body from the side.
- Block out in one grey (`BLOCKOUT=1 python3 -B boss_modern.py`). First try was a tidy robot; it became a character when the torso leaned 26 degrees, one arm got 22 units wide against 7 for the other, and the head hung 37 units in front of its mast.

- 1 texel per unit and a big model (130 to 165 units, then `scale` 0.55 to 0.6) gives more detail than a small model.
- One 256x256 sheet per layer held 114 to 160 cubes because equal tiles, mirrored tiles and all sides of a stone block share a rectangle, and a one-colour face takes one texel.
- Scales: draw only the lower rim of a 6x4 scale. Drawing all edges looked like noise.
- Straight dark lines on a copper belly read as a wooden crate. Chevrons and a lighter middle read as breast plates.
- Glow as an overlay cube 0.35 to 0.7 larger than the part, in its own bone. Scale the bone to 0.88 and the light sinks under the skin: a pulse without a texture animation. Delay it along the body and lightning runs from tail to head.
- Bloom turns the brightest ramp step white. Large effects (rings, novas) should use the middle steps.
- Mirrored parts share texels: give the twin cube the same rectangle with U swapped (and swap the east and west rectangles). That halved limb texture space.
- Paint reads as metal through: a lit top edge, wear only at corners and edges (radius 2.5 to 5.5 texels), seams off the centre, dirt climbing from the foot, one hatch or band per large face. Evenly spread chips look like noise; a centred cross seam looks like a crate.
- Copper drawn as smooth stripes looked like wood. Thread rows (3 texels: lit, mid, dark) between steel plates read as a coil.
- A thin blade: two cutout planes 1 unit apart, each with the outline painted. A solid core inside showed as wires at the edges, so leave it out.
- Fur: solid boxes painted in locks 9 texels long, plus cutout fringes at every end (chin, wrists, shins, tail). Tops of boxes need the same strokes, or they look like flat lids.
- Faces on a screen are separate glow planes switched by scale. Ten faces cost ten planes, no animation.

## Motion

- Lock the feet with two-bone IK in the generator. Body bob, crouch and twist then cost nothing, and feet never slide.
- One bone carries leaps, spins and falls of the whole body (`dragon`, or simply the hips when nothing hangs beside them). Effects never hang on it. Otherwise a shock ring leaves the ground with the jumping boss, or tips over with the dead one.
- Heavy: wind-up 0.95 s, hold 0.25 s, strike 0.18 s with ease k^4, bounce of 3 to 5 units for 0.14 s, then stay down 0.5 s.
- Clockwork: ease with overshoot between holds, the key turns in jerks of 30 degrees. Never let a wooden jaw close slowly.
- Tails, manes, tree, beard: a spring per bone (1.5 to 2.6 Hz, damping 0.2 to 0.35), softer to the tip, driven by the turn and travel of the parent. For loops run the simulation three times and keep the last pass.
- Chains, bells and sacks hang on a world-down pendulum, not on the angle of the arm.
- After the springs, lift tail, wing and neck bones that dip under the ground, base to tip. That is what makes a dead dragon lie on the floor.
- Floating hands: write their path in world space and let the upper arm aim at them.
- A held weapon: give its direction in world space and let it slide through the hand so that the tip never enters the ground.
- Sample at 20 fps, then keep only the linear keys needed for an error of 0.8 degrees and 0.2 units. 19 to 21 clips take 2.5 to 3.9 MB.
- Model legs and arms hanging straight and longer than needed; solve the pose by two-bone IK and store it as bone rest rotation. The model then stands right in Blockbench without a clip.
- Stand phase of a walk moves the foot in a straight line at constant speed. Real speed of the clip = stride / (step time x stand share). 28 units, 1.6 s, 0.62 gives 28 units/s = 1.76 blocks/s. Give it to the plugin (`walk_speed`).
- When a foot pitches, lift the ankle by sin(pitch) x toe length, otherwise the toe sinks (up to 7 units here).
- Check the lowest corner of every bone in every clip by script. It found an arm 23 units under the floor that no still picture showed.
- Sort keys by time per channel, and hold a weight channel explicitly before it changes: a 0..1 blend with only its end keyed fades over the whole clip.
- Swing arcs: the bright head must lead and the tail follow, so left and right sweeps need two painted planes. Negative scale is no way out: BetterModel clamps scale at 0.
- Write linear keys on 0.05 s steps, thinned to 0.5 degrees. Leaving out `uuid` and `color` of keyframes saves about a third of the file; Blockbench adds them again.

## Effects inside the model

- A shock ring is two quarter tiles, mirrored, on four planes of 46 units. Scale up to 5.
- Vertical lightning planes vanish from the side. Turn the bone 90 degrees between two flashes.
- A growing cube never reads as a sphere. Three ring planes at right angles do.
- Three beats for a thrown object: parabola in 6 linear keys, squash on landing (1.35, 0.8), wobble, then burst.
- Walking speed: mob speed in blocks per second is about 20 x speed^2 / 0.454 (derived from the movement formula, not measured in game). Choose the attribute from the stride: 0.146 to 0.194 here.

## Second form

- Change the outline, not only the colour: a collar gone and wings lit, shell pieces in orbit round a burning core, a hat gone and antlers grown.
- Make the boss untouchable during the change, and give players two seconds to understand what changed.

## BetterModel on Paper 1.21.11

- Licence MIT. 2.2.0 (March 2026) is the last release for Java 21; 3.0.0 and later are compiled for Java 25 (class version 69), also for Minecraft 1.21.11.
- API on Maven Central: `io.github.toxicity188:bettermodel-api` and `bettermodel-bukkit-api`. Use both with `compileOnly` and `isTransitive = false`. Snapshots sit on GitHub Packages and need a token.
- The calls BossStage uses (`BetterModel.modelOrNull`, `ModelRenderer.create`, `Tracker.animate/stopAnimation/close`, `AnimationModifier.builder`, `EntityBodyRotator`, `BukkitAdapter`) have the same signatures in 2.2.0 and 3.8.0.
- Models go to `plugins/BetterModel/models/`. A plugin that copies files there in `onLoad()` needs no reload.
- `h_` turns only that bone, its child bones stay behind. `hi_` turns the bone with its children. A head with a jaw or horns as own bones needs `hi_`; BossStage renames `h_` when it copies a model.
- A cube glows when `light_emission` is 15 or its name contains `glow`. `render_mode: emissive` of the texture is only for viewers.
- When the first player sees a model, BetterModel starts clips named `idle`, `walk`, `idle_fly`, `walk_fly` and `spawn` by itself, on top of yours. A task queued with `tracker.task(...)` before that runs right after it: stop those names there and start your own clips again.
- The clip started last is on top. Do not switch from walk to idle while a skill plays, or the idle covers the skill.
- Removal callbacks of `animate` run on the tracker thread while it holds a lock: set a flag, do not call the tracker or wait for a lock there.
- Its own damage tint lasts half a second. `TrackerUpdateAction.tint(0xFF9C8C)` for 3 ticks reads as a hit and leaves the model visible.
- The hidden mob shows for a moment. Spawn it with `setVisibleByDefault(false)`, create the tracker, then make it visible. Spectators see hidden mobs as ghosts, so film with a creative camera (`attribute ... gravity base set 0`).
- Switching off `player-animation`, `player-armor` and `generate-legacy-model` in its config cut the pack from 3.3 MB to 0.2 MB.
- Client options: a pack that is listed in `incompatibleResourcePacks` although it fits is dropped at the start. Leave that list empty.
- A newer clip wins per bone. A bone without a key in it goes to its rest pose, unless the clip has `override: true` in the file and no bone above it has a key either:
  then the clip below goes on. Key hidden effects, or their folder, to scale 0 in every loop.
- A group or cube with a closed eye (`visibility: false`) starts hidden. `tracker.update(TrackerUpdateAction.togglePart(true), bone -> ...)` shows it, for players who come later too.
- A bone called `hitbox`, or one that starts with `b_`, becomes a box that players hit; the damage goes to the mob under it. In 2.2.0 on Paper 1.21.11 that box is an armour stand in disguise,
  and in three of four sessions a player who stood beside it lost the connection within ten spawns ("Network Protocol Error"): its data arrived before the disguise. BossStage therefore leaves these
  bones out and lets the hidden mob be the hitbox. Try it with a real client before you rely on such a bone.
- `cape_`, `glow_`, `tag_`, `li_`, `ri_` in front of a
  name have a meaning: a bone `cape_corners` loses its cubes to the cape of the player.
- `EntityTracker` follows the entity scale by default. Set `scaler(ModelScaler.value(x))` when you use the scale attribute for the hitbox.
- By default the body turns 10 ticks late. `bodyRotator().setValue(d -> d.setPlayerMode(true))` follows `setBodyYaw` at once, which aimed skills need.
- `sight-trace` hides a model that is behind blocks; `TrackerModifier.builder().sightTrace(false)` for large bosses.
- Text displays with one space and a background colour are good floor warnings: scale (8, 4, 1) after moving by (0.4, 0, 0) is exactly one block, and the background colour blends over `interpolation_duration`.
- Entities at `difficulty peaceful` deal no damage to players; an iron golem as hidden body is not removed there, a zombie is.

**A mini boss** sets `phase2_at` to 0, gives every skill phase 1 and has neither a change nor hidden parts; see `boss_slime.json`.
**Effects that flash between two clips.** For a moment the engine shows the rest pose, where every scale is 1. Park effect bones out of sight in the rest
pose (64 units under the ground, a mouth inside the body) and lift them with a position key in every clip that shows them.
