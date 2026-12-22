# Bosses that fight

Animated boss models, and **BossStage**, a Paper plugin that makes them walk, warn, hit, change phase and fall. The models are drawn by [BetterModel](https://github.com/toxicity188/BetterModel), an open source model engine (MIT). Players need no mod, only the resource pack that BetterModel builds.

| Folder | What is in it |
|---|---|
| `data/` | one JSON file per boss: names, health, skills, and the second and shape of every hit |
| `plugin/` | the source of BossStage (Java 21, Gradle) |
| `../../site/models/` | the `.bbmodel` files: open them in Blockbench 4.10 or newer |
| `../../site/src/` | the Python scripts that write the models, their textures and their clips |

## Install

You need Paper 1.21.11.

1. Download **BetterModel** from [Modrinth](https://modrinth.com/plugin/bettermodel) and put it into `plugins/`. Use 2.2.0 when your server runs on Java 21. Versions from 3.0.0 on need Java 25.
2. Put `BossStage-1.0.1.jar` into `plugins/` and start the server. The bosses are inside the jar. BossStage copies them to `plugins/BossStage/` and hands the models to BetterModel before it loads.
3. BetterModel writes the resource pack to `plugins/BetterModel/build.zip`. Host it, put its link into `resource-pack=` in `server.properties`, and restart. For a quick look, copy the zip into your own `resourcepacks` folder and switch it on.
   If you only use mobs, set `player-animation`, `player-armor` and `generate-legacy-model` to `false` in `plugins/BetterModel/config.yml` first. The pack then shrinks from about 3.3 MB to 0.2 MB.
4. Stand on flat ground with about 20 blocks of space and type `/boss spawn boss_modern`.

## Commands

All need the permission `bossstage.admin` (operators have it). They work from the console with `execute positioned X Y Z run boss ...`.

| Command | What it does |
|---|---|
| `/boss list` | all bosses that were read, and what is on stage |
| `/boss spawn <id>` | the entrance, then the fight |
| `/boss skill <id> <skill>` | plays one skill on the boss nearby. Without one, a copy appears, shows the skill, hurts nobody and leaves |
| `/boss npc <model>` | a character that works and greets players who come near |
| `/boss npc <model> <clip>` | plays a clip on the characters of that model |
| `/boss stop` | removes every boss and character |
| `/boss reload` | reads config, bosses and models again |

## How a fight works

- The body is an iron golem that players never see. It gives path finding, a hitbox and normal damage. Its own health is not used: BossStage counts the health of the boss, so nothing can skip the death clip.
- Every hit is announced on the floor for one second. The warning is made of text displays with a coloured background, so it needs no resource pack. The colour runs from orange to red until the hit lands.
- The boss stops and turns to its target before a skill, and keeps that direction until the clip ends. If you leave the marked area, you are safe.
- At half health the second phase starts. The boss cannot be hurt during the change, moves on to new skills, and plays the second version of its clips (`idle2`, `walk2`, `skill_x2`) when the model has them.
- The walk clip runs at the speed the boss really has, so its feet do not slide.
- Without a target for `reset-after` seconds the boss walks home and heals. Once it is healed it starts again in its first form.
- Loot is in `config.yml`. `min: 0` may give nothing. A row with a wrong item name is left out and named in the log; the rest still drops.
- Data packs find a boss by its tags: `@e[type=iron_golem,tag=bossstage]` is any boss, `tag=bossstage.boss_tempest` this one.

## Your own boss

1. Export or save a `.bbmodel` into `plugins/BossStage/models/`. Clips it needs: `idle`, `walk` or `fly`, `spawn`, `hurt`, `death`, `phase2`, and one clip per skill. The front faces north. Keep effect parts in bones that are scaled to 0 in every clip that does not use them.
2. Copy one of the JSON files in `plugins/BossStage/bosses/` and change it.
3. `/boss reload`, then give players the new `build.zip`.

Fields of a hit: `at` (seconds in the clip), `shape`, `damage`, `push` (negative pulls), `lift`, `effect` (`none`, `slow`, `burn`, `freeze`, `blind`, `heal`), `particle`, `sound`.

| `shape` | Uses | Where |
|---|---|---|
| `circle` | `radius` | around the boss |
| `ring` | `radius`, `width` | a band; the middle is safe |
| `cone` | `radius`, `angle` | in front of the boss |
| `lane` | `length`, `width` | straight ahead |
| `target` | `radius` | where the target stood when the warning appeared |
| `self` | | only the boss, for example a heal |

Particles that need extra data (such as `dust` or `block`) do not work here. At the start BossStage checks every particle and sound against the running server, names unknown ones in the log and uses a spare one.

A model with a clip `laugh` uses it now and then after it has hit somebody.

Two optional fields: `walk_speed` is the speed in blocks per second for which the walk clip was made. `phase` is 1 for skills from the start and 2 for skills of the second phase.

## Build it yourself

In the repository go to `showcase/bosses/plugin` first. In the source zip you are already there, and the boss files are in `content/`.

```
./gradlew jar test
```

The jar appears in `artifacts/`. Gradle fetches the BetterModel API from Maven Central only to compile; it is not put into the jar.

## Tested

On Paper 1.21.11 build 133 with a real 1.21.11 client (version 1.0.0; the fights are the same in 1.0.1):

- BetterModel 2.2.0 on Java 21: all five bosses (`boss_modern`, `boss_beast`, `boss_tempest`, `boss_ancient`, `boss_yule`), every skill of each.
- One whole fight of each of the five against a player in survival: entrance, damage taken and dealt, second phase, death, loot. No error in the log, and no display or mob left behind, also after `/boss stop` in the middle of a skill.
- The walking speed of all five was measured. It fits their walk clips.
- Two characters (`npc_guard`, `npc_baker`) at work, and the guard greeting a player who steps closer.
- BetterModel 3.8.0 on Java 25: entrance, one skill and the second phase of `boss_modern`.

Version 1.0.1 on the same Paper with BetterModel 2.2.0, commands only and no player: loot with wrong rows and rows of 0, healing from the second form back to full health, the tags, and the call from a scheduled function.

Unit tests cover the shapes, the reader of the boss files, the check of ids and the choice of skills.

## Limits

- Bosses expect fairly flat ground. The warning is drawn at the height of the boss's feet and does not follow slopes.
- Bosses are gone after a restart, on purpose. Nothing is saved.
- Spectators see the hidden golem as a ghost, as they do with every invisible mob.
- Skins of players and other plugins that use BetterModel keep working, but models with the same file name are replaced by ours.
- Not made for Folia.
