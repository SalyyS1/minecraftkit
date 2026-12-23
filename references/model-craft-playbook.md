# Model Craft Playbook

How to build a Blockbench model that looks hand-made. Read this before you author or restyle any model, then use [Models and animation](models-and-animation.md) for runtimes and exporters.

The numbers come from 6,394 different professional `.bbmodel` files, measured in December 2026 after duplicates were removed. Ranges are the middle half of models unless stated. No pack counts more than five times per kind in the size table. They describe what is usual, not what is good: break them when the design needs it. Lines marked **Judgement** come from looking at about 60 rendered models, not from counting. `data/model-craft-priors.json` holds the full percentiles for each kind.

## Order Of Work

Do not start with cubes. Finish and render each step before the next one.

1. **Idea.** Write one sentence: what it is, and the one feature a player remembers (a huge hat, curved horns, a cracked glowing core). Exaggerate that feature and keep the rest quiet.
2. **Blockout.** Build the big masses only, 5 to 12 cubes. Render it in one flat colour from the front, side and three-quarter view. If you cannot name the subject from the shape alone, change the proportions. Detail will not rescue it.
3. **Secondary shapes.** Add the parts that break the outline: brim, shoulder, tail, guard, trim. Add tapers and bevels.
4. **Bones and pivots.** Split where things bend. Test each joint at its largest angle.
5. **Texture.** Paint ramps, then material, then a few accents.
6. **Cutout planes.** Add fringes, feathers, cloth edges, flames.
7. **Animation.** Idle, then walk, then attack and death.
8. **Check.** Run the checker, render again, and look at the picture. Fix what you see before what the checker says.

## Size And Budget

| Kind | Cubes, middle (middle half) | Height in units (middle half) | Bones, middle |
|---|---:|---:|---:|
| Weapon, tool | 26 (12-62) | 23-44 | 2 |
| Furniture, crate | 17 (9-42) | 16-28 | 1 |
| Cosmetic | 15 (8-29) | 13-28 | 2 |
| Pet | 27 (17-45) | 15-26 | 11 |
| NPC | 32 (21-47) | 33-43 | 14 |
| Mount, animal | 45 (28-72) | 21-45 | 19 |
| Boss | 63 (33-110) | 34-75 | 20 |
| Dragon | 73 (44-125) | 29-63 | 23 |

More cubes do not make a better model. **Judgement:** many of the most readable models used 12 to 25 cubes: a chest with metal corners in 12, a small bird in 15, a sword in 16, a flamingo in 21. If you pass the upper number, ask which cubes could be paint.

## Shape

- **Give mass to a few cubes.** In rigged creatures the three largest cubes hold about 64% of the volume. Avoid many equal-sized boxes, which look like a pile of bricks.
- **Do not stack shrinking layers to fake a curve.** It makes a staircase. Use one large cube with bevel cubes at 22.5 or 45 degrees, and let paint do the rest.
- **Rotate with purpose.** About 31% of cubes in creatures and 60% in weapons are rotated. Keep the core mass straight and rotate edges, tapers, fins, straps and spikes.
- **Make round things from 8 sides.** Cross rotated boxes at 0, 22.5 and 45 degrees for wheels, lenses, rings and pots.
- **Overhang.** Let a brim, lid, collar or roof stick out 0.5 to 1 unit past the part below. The shadow line separates the parts.
- **Mirror the body, then break it once.** Most models are nearly symmetrical. Add one off-centre item: a pouch, a scar, a broken horn, a bent leg.
- **Head size sets the character.** In two-legged models with a head bone, the head takes about 25% of the height for a human look, 31% in a typical boss and 47% in a typical pet. Legs take about 37%, or 28% in pets.

### Rotation limits

| Oldest Minecraft version | What a cube may do |
|---|---|
| before 1.21.6 | one axis, only -45, -22.5, 0, 22.5 or 45 degrees |
| 1.21.6 to 1.21.10 | one axis, any angle from -45 to 45 |
| 1.21.11 and later (added in snapshot 25w46a) | several axes, any angle |

Source for the last row: [25w46a changelog](https://www.minecraft.net/article/minecraft-snapshot-25w46a). The 1.21.6 row comes from a third-party mod page, so test it. Your model plugin may be stricter than the game.

Professional models keep cubes on the 22.5 grid (99% of the rotated cubes sampled) and put odd angles on **bones**. So pose a limb by rotating its bone, not its cubes. This works on every version.

## Cutout Planes

A plane is a cube with one dimension of 0 and a texture with fully transparent pixels. Three out of four professional models have them, and about one cube in five is a plane. Models built only from solid boxes look machine-made next to them.

- Use planes for fur tufts, feathers, hair ends, torn cloth, leaves, grass, chains, flames, membranes, whiskers and eyelashes.
- Draw an uneven edge: change the length of each spike by 1 to 3 pixels.
- Cross two planes, or tilt the second one by 22.5 degrees, so the part does not vanish from the side.
- Push the base of the plane 0.5 to 1 unit into the solid part.
- Keep pixels fully opaque or fully transparent. Half-transparent pixels are rare outside effects.
- Never put two planes at the same depth. Offset them by at least 0.02 units.

## Texture

- **One pixel size.** Use 1 texel per unit, so a 6 x 8 face gets 6 x 8 pixels. In the typical model 98% of faces match. Mixed pixel sizes are the quickest way to look amateur. For a high-detail style, choose another density and use it everywhere.
- **Canvas.** 64 x 64 or 128 x 128 suits most models. Large bosses use 256 x 256.
- **Few colours.** About 9 colours cover 90% of a texture (5 to 17). Use 3 to 5 steps per material and 2 to 4 materials.
- **Clusters, not noise.** About 60% of neighbouring pixels are the same colour. Never add random noise to each pixel. Paint groups of 2 to 6 pixels that follow the form: strands, planks, scales, scratches.
- **Shift hue in the ramp.** Highlights move towards yellow by the shortest route, and shadows move away from it. Typical shift from the dark third to the light third:

| Base colour | Highlight moves | Degrees |
|---|---|---:|
| Red, rose | towards orange | 9-12 |
| Orange, brown | towards yellow | 5 |
| Green, teal | towards yellow-green | 5-7 |
| Light blue | towards cyan | 6 |
| Blue, violet | almost none | 0-2 |

- **Do not bake strong light into faces.** The game already shades faces by direction. Typical painted differences are small: undersides about 5% darker than sides, the top third of a face about 2% lighter than the bottom third. Up to 15% is common in stylised work.
- **Edge highlights are a weapon and trim style.** The typical face border is no lighter than its centre. On metal, a border 15% lighter is common. Do not outline every cube.
- **Accent.** Keep the strongest colour for the feature from step 1: eyes, gem, core. **Judgement:** if everything glows, nothing does.
- **Eyes.** Use a dark shape with one light pixel, at the same height on both sides. Leave quiet pixels around them.

## Bones And Pivots

- Split a bone only where something moves. A creature has 12 to 25 bones, with 1 to 3 cubes in each. The tree follows from what this creature moves, not from the last one you built.
- A creature needs a `hitbox`: `m.hitbox(width, height, eyes=...)`. Points for skills and seats are empty bones: `m.point("fire_point", ...)`. More on the tree: [naming.md](naming.md).
- Put the pivot where the real joint is: shoulder, hip, jaw hinge, base of the tail. It should touch both the part and its parent.
- Let each moving part enter its parent by 0.5 to 1 unit, or about a quarter of its thickness. Then bend the joint to its limit and look for gaps.
- Add small cubes at elbows and knees when a limb bends more than 45 degrees.
- Keep feet at Y = 0 and point the model at north (negative Z), unless the runtime says otherwise.
- Name groups in plain words: `body`, `head`, `left_arm`, `right_leg`, `tail`, `tail2`. Leave cubes at `cube`, as 92 to 100 % of them are in packs people make; name one only if somebody must find it. More: [naming.md](naming.md). Some runtimes give meaning to prefixes and names, such as `h_` for a head that follows the player, `hitbox`, `mount` and `shadow`. Check the runtime documentation before using them.
- Draw effects as bones in the same model, together in one folder (`m.folder("vfx")`): a clip that uses none of them hides the folder with one key, scale 0. Idle too. A burst is three or four bones with several cubes each.

## Animation

| Clip | Length in seconds | Typical swing per bone | Notes |
|---|---|---|---|
| Idle | 2.1 (1.5-4) | 8 degrees (5-18) | about two thirds of the bones move, body rises about 1% of model size |
| Walk | 1.25 (1-2) | 27 degrees (17-43) | body rises about 4% of model size |
| Run | 0.8 (0.6-1.25) | 37 degrees (24-49) | body rises about 6% |
| Attack | 1.9 (1.25-2.75) | 50 degrees (36-69) | largest bone moves about 130 degrees |
| Hurt | 0.75 (0.4-1.6) | 27 degrees (15-47) | fastest motion in the first 10% |
| Death | 2.3 (1.5-3.5) | 53 degrees (39-69) | half of all motion is done by 25% of the clip |
| Spawn | 1.7 (1-3.2) | 50 degrees (31-76) | often uses scale |

- Use smooth (`catmullrom`) keys for about two thirds of the motion. Use linear keys for hits, stops and mechanical parts.
- 4 to 8 keys per bone are enough for most clips.
- The last key of a loop must equal the first on every track, or the loop pops. Two exceptions: a symmetrical ring may turn by one step of its symmetry (90 degrees for a four-point halo), and a spark or bubble may restart if it is hidden or tiny at that moment.
- **Smooth keys overshoot next to a hold or a cut.** A smooth key bends towards its neighbours, so a part dips before it leaves a hold, and a camera drifts after a `step` cut. Make the keys around holds and cuts linear.
- **Idle.** Start from breathing: the chest rises, the head answers slightly later, the arms drift. Offset parts so they do not all peak together.
- **Walk.** Opposite legs move in opposite phase. Arms oppose legs. The body is lowest when the feet are furthest apart, so it bobs twice per cycle.
- **Attack.** Use four beats: wind-up, strike, hold, recover. The fastest moment is usually 35% into the clip, about 0.55 seconds. Make the strike last 2 to 4 ticks and hold the end pose for 2 to 4 ticks. Tell the gameplay code the time of the hit.
- **Tails, hair, capes.** The tip normally swings a little further than the base, about 1.15 times for tails and 1.5 times for capes. A delay of 5 to 20% of the cycle for each segment gives a soft whip. This is a style choice: only about half of professional tails do it.
- **Death.** Collapse early, then settle: a bounce, a limb that drops late.
- **Minimum set.** Creatures need idle, walk and death. Add attack for anything hostile. Hurt is optional. The rest follows from this creature; there is no list to fill.
- **The end.** A clip ends where its motion ends, to the frame: `done(trim=True)` cuts what stands still. A second clip for a second form only where the motion differs.

## Recipes

**Weapon.** Decide the outline first: blade, guard, grip, pommel, each with a clear width change. Taper the blade in 2 or 3 steps and finish with a rotated tip. Put the theme in the outline of the blade itself, not only in decoration around the guard: a curve, a notch, a growth along one edge. One-sided shapes are often stronger than mirrored ones. Give the guard a clear shape too. Branches, horns and coral get thinner towards the tip; blocks at the ends look like clubs. Wrap the grip with paint. Set and check every display transform in the item model: both hands in third and first person, GUI, ground, head and fixed.

**Pet.** Large head, short legs, eyes low and wide apart. One soft feature: ears, tail or tuft. Use 64 x 64 and planes for fur.

**Boss.** Wide shoulders and a narrow waist, or one arm larger than the other. Put detail on the head, shoulders and hands, and leave the thighs and back quieter. Use one glowing colour, in two or three places.

**Subject from history or nature.** Look at photographs of the real thing before you design, not only at descriptions, and list what makes its outline different from the generic version. Afterwards compare the render with the photograph side by side, from far away and close up.

**Dragon, mount.** Draw the side view first: the spine is a curve, not a straight line. Use 3 to 5 neck and tail bones. For a coiling serpent, let the heading swing as a sine of the distance along the body: a swing near 100 degrees gives tight loops. Put the pose into the bone rest rotations and let clips add small motion, so the feet and head stay steady. Wings need at least two joints, with the membrane drawn on planes.

**Furniture.** Follow vanilla block sizes. Add thickness changes, legs that taper or lean, and one lived-in detail. Texture should carry the wood grain and nails.

**Chunky class cast (player classes, city NPCs, queue models).** A proven recipe for a set that reads at small size:

- Proportions: legs 6 units, torso 12 x 12 x 6, arms 5 x 12 x 5, head 8 x 7 x 8. About 28 to 35 units tall, 55 to 80 cubes, 7 to 15 bones, one 128 x 128 texture at 1 texel per unit.
- One oversized item owns the outline: a hood, a horned helmet, a beard, a shield. It is made of thick boxes, not planes.
- Everything that flares is a box turned 22.5 degrees around Z: pauldrons, skirt panels, cuffs, hat brims. Beards and hair are 5 to 10 small boxes at different turns.
- Clothing edges sit on a shell 0.2 units larger than the body, with cutouts. Add the same shell turned inside out (swap `from` and `to`), so the inner side shows through the gaps.
- Paint flat patches 2 to 3 texels wide with 1-texel borders in the accent metal. Emblems are 5 to 9 texels. Repeat one motif, such as nested squares, on every armour piece.
- Rest pose has attitude: hands on the weapon, a turned head, uneven feet. A straight T-stance looks unfinished.
- Clips for a selection screen: `idle` (2 s loop), `spawn` (1.2 to 1.8 s, ends in the idle pose), and `preview`, which is `spawn` followed by two idles.
- For a whole cast, write one shared base script (skeleton, colour ramps, borders, emblem) and finish one character before you start the others.

**Character with an activity.** See the next section.

**Living NPC.** City and tavern scenes from professional packs use idles of 5 to 30 seconds with 150 to 700 keys: the character works, checks something, looks around, then repeats. Add a short `see_player` or `interact` clip that starts from the idle pose.

**Character with props.** Solve the arm from the real position of the prop, and check hand contact from two angles. Sample the whole clip for the head and hair passing through the props; single stills hide it.

**Film in one model.** Move a `camera` and a `camera_target` bone, and cut with `step` keys on both at once. Fake light with glow parts, painted pools of light and warm duplicates that are swapped in by scale.

**Effects.** Mostly planes. Use 3 to 5 colours, bright at the core and darker at the ragged edge. Grow by scale, turn, then thin out. Do not fade evenly.

## Characters With An Activity

A villager that only breathes is furniture. Give each one a small story that repeats: a goal, a difficulty, a result, and a way back to the start. The five villagers in `site/src/npc_*.py` are worked examples.

**Choose the character by its outline.** An animal with one large feature reads faster than a human in different clothes: horns, long ears, a cone hat, a very wide mouth. Then pick a job that uses that feature or argues with it. A guard with huge horns who cannot stay awake, a cat whose fish is larger than the tub.

**Write the clip as a list of times first**, before any key:

```text
0.0 rest   0.5 cast   1.35 float lands   1.5-3.2 wait, nearly asleep   3.5 bite (surprise, 0.15 s)
3.9 hook   4.2-6.5 fight: three pulls, each to the other side   7.1 the line gives, falls back   8.6 sad   10.0 rest
```

- One slow part and one very fast part. The wait makes the bite funny.
- Repeat a beat two or three times and make each one larger: three nods, three pulls, a bubble that grows.
- After the climax give one second in which the character only reacts.

**Order of work inside a clip** (`Clip` in `scripts/model_kit.py` follows it):

| Step | What | Why this order |
|---|---|---|
| 1 | body, chest, head | everything else hangs on them |
| 2 | feet: `reach` to points on the floor | the hips may drop and lean, the feet do not slide |
| 3 | hands: `reach` to points on the props | a hand that is keyed by angles drifts off its prop as soon as the back moves |
| 4 | props: child bone of the hand if always held, `carry` or `place` if they leave it | a thrown prop is baked from the real hand position at that moment |
| 5 | `dangle` for hats, ears, aprons, tails | lag needs the finished motion of the parent |

**Rules that came from looking at the pictures**

- Lead with the eyes. The head turns 0.1 to 0.2 seconds before the hand moves, and follows a thrown thing all the way.
- Hits need two ticks of contact. With one tick the stick never seems to touch the drum.
- Asleep means head to the side, not down: seen from the front, a hanging head hides the face behind the hat.
- Keep the work low and the face free. A table at 12 units suits a bear of 34 units; at 15 the hat covered the face in every push.
- Check the sign once per project: in the writer's plain space a positive X rotation looks up and leans back. Write a helper such as `bend` where positive means forward.
- Straight legs cannot give way. Drop the hips by 0.7 units in every clip, then the knees have room.
- A large prop in a small container: shrink it by scale while it is inside, or it comes out below the floor.
- A blink takes 0.1 seconds. Blink on large head turns, twice after a surprise. Half-closed lids at rest already tell "tired".
- Brows and a mouth plate cost three cubes and carry most of the expression.
- Loops with IK may end in the same pose with other angles. `Clip.done` writes a `step` key on the last tick for that case.

Look at 8 to 16 frames of every clip in one sheet: `python scripts/model_kit.py sheet model.bbmodel out.jpg work --frames 16 --view=-30:12`. Then sample each contact moment alone.

## Writing A .bbmodel From A Script

Use `scripts/model_kit.py` for new work. It adds to `scripts/bbmodel_writer.py`:

| Need | In the kit |
|---|---|
| Round and tapered shapes | `bevel` (box with cut edges), `drum`, `ring` (8 or 16 blocks), `skirt` (four leaning planes that meet), `cone` (eight-sided) |
| Colours | `tone("b8433a")` makes a hue-shifted ramp; `ramp(...)` takes your own steps |
| Paint | `cloth`, `wood`, `metal`, `bricks`, `rock`, `fur`, `soft`, `fringe`, `flame`, `stripes`, `edged`, `disc`, and `art([...rows])` for hand-drawn pixels |
| Motion | `rot`, `pos`, `scale` with ease names, `sway`, `spin`, `show`, `blink`, `reach`, `carry`, `place`, `dangle` |
| Vanilla item model | `item_model`, `flipbook`, `sheet_png` |

Keys without an ease follow a curve that never overshoots, so holds stay still. Motion is sampled at 20 per second and thinned to linear keys: every key sits on a server tick.

`scripts/bbmodel_writer.py` alone handles face UVs, atlas packing, glow textures and keyframe signs. Its docstring shows a full example, and `site/src/` in the repository holds complete models built with it. To see the result as a player would, with shadows and glow:

```text
python <skill-root>/scripts/model_shots.py model.bbmodel sheet.png idle:0:35:14 attack:0.4:90:10
```

This needs a clone of the repository and Playwright with Chromium. Without them use `mc_studio_render_blockbench_gifs`
(`mckit.py tool run`): turntable, clips and a contact sheet with Python alone. Sample an attack or effect every 0.05 to 0.1 seconds in one sheet to judge the motion.

If you write the file yourself instead:

- **Keyframe signs changed in format 5.0.** With `meta.format_version` below 5.0, rotation X and Y and position X are stored inverted. From 5.0 they are not ([format notes](https://www.blockbench.net/wiki/docs/bbmodel)). Choose one version, write one helper that applies the signs, and render a test pose such as "head looks down, right arm forward" before you animate. Bone and cube rest rotations are not inverted.
- **Which way a face reads.** Looking at the face from outside, the left edge of its UV rectangle lies on this side of the cube:

| Face | Left edge | Top edge |
|---|---|---|
| north (front) | larger X | larger Y |
| south | smaller X | larger Y |
| east | larger Z | larger Y |
| west | smaller Z | larger Y |
| up | smaller X | smaller Z |
| down | smaller X | larger Z |

- **Atlas.** Give each painted face its own rectangle, `size x density` pixels, packed in rows by height with 1 pixel between them. Share a rectangle only for mirrored or repeated parts. Swap the two U values to mirror.
- **Test pattern first.** Paint an arrow and a letter on each face, render once, and only then paint the real texture.
- **Boxes.** The cubes of `hitbox` and `b_` bones carry no texture, so no renderer shows them. ModelEngine and BetterModel read their size all the same.
- **Hidden parts.** Scale 0 works only while a clip plays. For eyelids and similar parts, rest them inside the solid part and move them out in the clip.
- **Display transforms.** The `free` format has no display mode. Set hand and GUI transforms in the exported item model or in a Java Block/Item project.
- **Floor and flicker.** The checker does not test these. Look at the lowest point of each clip, and run `mc_studio_audit_3d_geometry` for faces at the same depth.

## Check

```text
python <skill-root>/scripts/model_craft_check.py model.bbmodel --kind pet --target 1.21.4
```

Kinds: `weapon`, `furniture`, `cosmetic`, `pet`, `mount`, `boss`, `npc`, `dragon`, `vfx`. `FIX` items break in game or read as defects. `LOOK` items are unusual for the kind; keep them if you can say why. Do not flatten a bold design to clear them: zero `LOOK` items also describes an average model. Set `--target` to the oldest version you support.

A clean report does not mean the model is good. Then render front, side, back and three-quarter views plus the middle frame of each clip, and answer these:

1. Can you name it from its shape alone at 64 pixels?
2. What do you see first? Is it the feature you chose?
3. Do any parts float, vanish from the side, or flicker?
4. Is any area noisy, or completely empty?
5. In the attack, can you tell what is coming before it lands?

Fix the weakest answer and render again. Plan for two or three rounds.

## Studio Presets

The `mc_studio_*` tools give a fast start, but some output misses the points above: no cutout planes, per-pixel noise, mixed pixel sizes, cubes off the 22.5 grid. Run the check on generated models too, and treat a high judge score as one opinion, not as proof.

## Provenance

These are measurements only. Do not copy geometry, textures or animation from models you study. Design from the subject, not from another artist's file.
