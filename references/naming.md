# Names a person can work with

Whoever opens a model, a pack or a config must find his way and work on by hand. This guide says how people name things in Minecraft files, with
numbers, and what `scripts/names_kit.py` does for it.

Good names are craft. Never imitate typing mistakes, dead code or a forgotten `test2`, and never claim that somebody else, or nobody's tool, made a file.

## The tool

| Command | What it does |
|---|---|
| `names_kit.py check PATH` | Reads a model, a pack (folder or zip), configs, plugin source, map places or a whole project and says what reads like the output of a tool, with a better name. Hints, never errors |
| `names_kit.py rename MODEL.bbmodel --auto` | Shows new names for what stands out. `--yes` writes them. Configs, functions and code that call a renamed clip or bone are changed too; calls it is not sure about are listed |
| `names_kit.py rename PATH --map old=new,old2=new2` | Your own names, or a file: `{"bones": {...}, "animations": {...}}` for models, `{"textures": {...}, "models": {...}, "items": {...}, "sounds": {...}, "functions": {...}}` for a pack folder |
| `names_kit.py undo PATH` | Takes the last renaming back. It refuses if a file was edited since; `--force` does it anyway |
| `names_kit.py words dragon` | Plain names for bones, clips and files of a typical thing |
| `names_kit.py style PROJECT` | How this project writes sides and copies. One project keeps one way, two projects may differ |

`rename` looks for uses in the project, or in the folder of the file; `--in FOLDER` chooses another one. Copies of the old files lie in
`.names-undo`. Always run the list without `--yes` first and read the lines "not changed, look yourself".

## Ten rules

1. Say what it is with the word a player would use: `sword`, `handle`, `spawn`. One to three words.
2. Name only what somebody must find: groups that move, files, ids, skills. Leave cubes at `cube`.
3. Write sides out: `left_arm`, `front_left_leg`.
4. Copies of a group: `tail`, `tail2`, `tail3`. Copies of a file: `chair`, `chair_2`. Start at 1 or leave the first one bare, never at 0.
5. Clips say what one sees: `idle`, `walk`, `bite`, `tail_swipe`. `attack2` is a second attack.
6. One name for one thing: file `crescent_horn`, mob `CrescentHorn`, shown "Crescent Horn".
7. No angles, sizes, coordinates, grid places, frame letters or hashes in names.
8. A helper says what it does: `golem_slam_damage`, not `golem_slam_part2`.
9. Follow the style of the plugin or game the file belongs to, one style per file.
10. Comments are a heading or a hint at a number that may be changed, three to seven words. A whole sentence only for a trap.

## The tree

A plain name on a tree that no modeller would build helps nobody. Let the tree follow from what this one thing moves.

1. A group for what a clip moves or a plugin looks up. Everything else is a cube in the group that carries it.
2. A creature has a `hitbox`: one cube as large as the body, in a group at the top, its pivot at eye height. A large boss has more, `b_head` on the head.
   Points that a skill looks up are empty groups: `fire_point` in the head, `tag_name`, `p_seat`.
3. Effect pieces hang where they are used, or together in one group `vfx`. An effect that several mobs share is a model of its own.
4. Sparks, drops and splinters: three or four groups with a few cubes each, not twelve groups with one.
5. An outer group only if the whole body is lifted or thrown. Two empty groups around everything are one too many.
6. A second clip only where the motion differs. The same slam with fire on it is the same clip: switch the fire, not the clip.
7. A clip ends where its motion ends, on the grid of 20 or 24 frames a second: 0.45, 1.35, 2.75. A long move comes in parts: `beam_start`, `beam_loop`, `beam_end`.
8. Two creatures need not begin alike. One moves its `body`, one floats, one is only a `head`.

In a script: `m.hitbox(14, 30, eyes=26)`, `m.point("fire_point", (0, 24, -9), "head")`, `m.folder("vfx")`, `c.done(trim=True)`, and before `m.save`
`m.join_still()`, `m.regroup({"ring": "vfx"})`, `m.unwrap("root")`. None of them changes what one sees: they stop if it would.

## Numbers behind the rules

Counted in packs, configs and open repositories that people made. Every maker counts the same.

| Thing | People |
|---|---|
| Cubes in `.bbmodel` packs | 92 to 100 % keep the name `cube`; 1 to 5 % of the names differ from each other |
| Cubes in item models of packs | 92 % of the packs leave more than 80 % without a name |
| Sides in configs | `left_arm` 54 %, `leftarm` 23 %, `arm_left` 15 %, `l_arm` 4 %, `arm_l` 4 % |
| Texture names | `snake_case` 76 %, one word 20 %; one or two words in 64 %; 12 letters |
| Rows of numbers in files | start at 1: 65 % of the packs, first one bare: 22 %, start at 0: 13 % |
| Pictures and models named by a hash | 0 of 346 packs; only pack protection adds single files of that kind |
| Clips, by number of makers (of 112) | `idle` 30, `attack` 25, `walk` 22, `attack2` 12, `spawn` 11, `death` 8, `run` 6, then `roar`, `smash`, `bite`, `stomp` |
| Last word of a skill | `damage` 39 makers, `hit` 35, `attack` 33, `tick` 32, `spawn` 30, `death` 28 |
| Style of skill names | one maker keeps one style in 92 % of his skills |
| Functions of data packs | one word 46 %, `snake_case` 41 %; `load`, `tick`, `main`, `init`, `loop`, `check`, `reset` |
| Score holders | words such as `#temp`, `#count`; 1 % is a single letter. No objective ends in a single letter |
| Methods in plugins | one word 15 %; a verb first: `get`, `on`, `is`, `set`, `has`, `add` |
| Classes in plugins | one word 7 %; `QuestManager`, `BossListener`, `ArenaCommand` |

How often the hints about the tree speak about models that people made (3,852 models, 505 archives, every archive counts the same):

| Hint | False alarms | What people do |
|---|---|---|
| a walking creature without `hitbox` | 2.4 % | 96 % of the 1,215 walking models have one, 65 % of the animated crates, 58 % of the effects |
| three or more clips with a twin of the same length | 0.8 % | of 888 pairs such as `walk`, `walk_combat` 63 % differ in length |
| four kinds of effect pieces loose beside the body | 0.2 % | |
| eight or more groups of a row with one cube each | 3.7 % | |
| two or more empty groups around everything | 1.5 % | one empty group: 6 % of the creatures |
| the same empty outer group in most models of a project | 4 % of the archives with three or more models | first group: `body`, `root`, `hitbox`, `main`, the name of the creature |

No hint, because people do it too: the same skeleton for a family of humanoids (30 % of the archives with four models), all lengths on tenths of a second
(18 % of the creatures with six clips), always the same side first (36 % of 98 models with four pairs).

Weak samples, only a direction: fonts, quests, warps, regions, schematics.

## Before and after

| Before | After | Why |
|---|---|---|
| cubes `belly_edge0`, `belly_edge1`, `belly_core` | `cube` in the group `belly` | nobody looks for a splinter |
| `arm_r`, `fore_l`, `shin_r` | `right_arm`, `left_forearm`, `right_shin` | words instead of a code |
| `tail_1`, `tail_2`, `tail_3` | `tail`, `tail2`, `tail3` | the habit in Blockbench |
| `body`, `body_45` | `body`, `body2` | the angle says nothing about the part |
| `skull_000`, `skull_001`, `skull_010` | `skull`, `skull2`, `skull3` | pieces of one thing |
| `fx_ring_0`, `fx_smoke_3` | `ring`, `smoke4` | the thing itself |
| `skill_reap`, `skill_slam` | `reap`, `slam` | the clip list shows what happens |
| `idle work greet special` for every figure | smith: `idle hammer wipe_brow`; angler: `idle cast pull_fish` | each one does his own work |
| `Golem_Slam_Hit1`, `Golem_Slam_Zone1` | `Golem_Slam_Damage`, `Golem_Slam_Area` | what the helper does |
| `Mark_cone_6_5_150_30` | `Golem_Warning_Cone`, size in a comment | the use |
| `dialog/0511b6e936.png` | `dialog/shop.png`, `dialog/shop_2.png` | the page that shows it |
| `film/cat/p46`, `film/cat/t17` | `film/cat/frames/46_parts`, `film/cat/frames/17` | the folder says what it holds |
| `boss.s`, `#n` | `boss.session`, `#count` | readable in the command line |
| `Miners' lodge/bunks`, `statue at -14 15` | `miners_lodge_bunks`, `statue` | a player has to type it |
| `quillon`, `plinth`, `armour` | `guard`, `base`, `armor` | everyday words, written as the game does |

## What the scripts of the kit write

- `model_kit.py`: use any names in your script. `save` writes plain ones into the file and prints them. `save(path, named=("blade",))` keeps the
  name of a cube. Name the clips yourself; they are never changed, because configs call them.
- `clip_pack.py`, `hands_kit.py`, `crate_kit.py`, `cutscene_kit.py`, `mythic_kit.py`: inner functions, score boards, helper skills and warning
  marks get readable names. What you call from outside (`play/`, `give/`, `key/`, `stop`, `uninstall`) and saved values (`pick`, `owed`) keep theirs.
- **Old projects keep their names.** If the target file or pack is there already with the old names, the scripts leave them and say so.
  `names="plain"` in `save`, `--names plain` on the command line, writes the new ones; replace both packs on the server together. `--names keep` always writes the old ones.
- A project with `mckit.json` always gets the same way of writing sides and copies.
- Files under `film/` and `frames/` are made from the model. Say so in the README of a download: change the model and export again, not these files.

## Names that have a job

Leave these alone, somebody reads them. `rename` refuses to change the groups and the ending `_e` in this table.

| Name | Who reads it |
|---|---|
| `hitbox`, `shadow`, `h_`, `hi_`, `b_`, `p_`, `seat`, `mount`, `tag_` | ModelEngine, BetterModel or the model engine in use: check its documentation |
| `victim`, `web_*`, clip `kill` | `clip_pack.py`, kill effects. Other clip: `"clip": "devour"` in `effects.json` |
| `prize`, `other_1` to `other_4`, `tint_*`, clips `open`, `short` | `crate_kit.py`. Other clips: `"clips": {"open": "unlock"}` in the crate |
| `fp_*`, `gui_*`, clips `idle draw fire reload inspect strike1 charge smash use` | `hands_kit.py`. Other clips: `"clips": {"fire": "shoot"}` in the weapon |
| clips `spawn`, `phase2`, `hurt`, `death` | `mythic_kit.py`, BossStage |
| `idle_rage`, `walk_rage`, or the word in `phase2_clips` of the boss file | BossStage from 1.1 on and `mythic_kit.py`: the second form. Both also take `idle2`, `walk2` |
| `camera`, `camera_target` | the web viewer |
| `*_e.png` | glow layers; `rename` moves them together with their picture |
| everything in `minecraft:` | the game |

Published names are known to servers that installed the pack: item ids, objectives, tags, placed blocks. A new name there means a new major version
and a line in the changelog.

## Pitfalls

- A model and a texture often share one name (`demo:item/sword`). In a map file say which: `{"textures": {"item/sword": "item/iron_sword"}}`.
- Two models in one project may both have a clip `slam`. A config that names both models is not changed, only listed.
- Generated packs (`film/...`) are not searched for the clip names inside them: export them again after renaming a clip.
- The figure does not move after a renaming? The config still calls the old clip, in a place outside the folder that was searched. Look for the old name there, or `undo`.
