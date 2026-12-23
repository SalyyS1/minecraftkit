# SeasonBlades and SeasonQuests

Two plugins for Paper 1.21.11 and Java 21. They need no other plugin and no resource pack.

- **SeasonBlades**: four season classes. Each has one weapon and three skills that you cast with click combos.
- **SeasonQuests**: NPCs with quests in native dialogs, daily quests, a sidebar, and the arena event *The Withering*.

Each works alone. Together, quests also give SeasonBlades experience.

## Install

1. Copy one or both jars into the `plugins` folder of a Paper 1.21.11 server.
2. Restart the server. Do not use `/reload` or a plugin manager.
3. In the game, run `/blades class` and pick a season.
4. For quests, stand where an NPC should be and run `/quests npc mira` (also `koa`, `rowan`, `isolde`).
   Mark the two quest places with `/quests place pier` and `/quests place observatory`.
5. For the arena, stand in the middle of a flat area with 18 free blocks in every direction and run
   `/withering arena`, then `/withering start`.

## Fight

Hold the weapon. **R** is a right click, **L** is a left click. The action bar shows mana, combos and cooldowns.

| Season | RLR (level 1) | RRL (level 2) | RLL (level 4) |
|---|---|---|---|
| Spring | Petal Dash: dash through enemies | Bloom Circle: a garden that heals | Thorn Whip: drags a line of enemies to you |
| Summer | Tidal Wave: carries enemies away | Sun Flare: a marked spot burns | Whirlpool: pulls enemies together |
| Autumn | Leaf Cyclone: axes spin around you | Harvest Cleave: a wide heavy cut | Molten Slam: leap and shockwave |
| Winter | Frost Lance: pierces and slows | Ice Wall: enemies cannot pass | Blizzard: icicles on an area |

Red ground means: leave before the inner ring reaches the edge.

## Commands and permissions

| Command | Permission | Default |
|---|---|---|
| `/blades class [season]`, `/blades tree`, `/blades stats`, `/blades cast <skill>` | `seasonblades.use` | everyone |
| `/blades spawn <mob> [count]`, `/blades xp <players> <amount>`, `/blades reload` | `seasonblades.admin` | operators |
| `/quests`, `/quests track` | `seasonquests.use` | everyone |
| `/quests npc <npc> [remove]`, `/quests place <place>`, `/quests petals <players> <amount>`, `/quests reload` | `seasonquests.admin` | operators |
| `/withering arena`, `/withering start`, `/withering stop` | `seasonquests.admin` | operators |

## Change it

Every number is in `plugins/SeasonBlades/*.yml` and `plugins/SeasonQuests/*.yml`, with comments. After an edit, use the
reload command. If a file has mistakes, all of them are listed and the old settings stay active.

Texts are in `lang/en.yml` and `lang/vi.yml`. Each player sees the language of their own client. Text that everyone
sees at once (mob names, NPC names) is English unless you set `language: vi`.

The weapons use vanilla models, so no resource pack is needed. If your server sends the Four Seasons resource pack, set
`resource-pack-models: true` in `plugins/SeasonBlades/config.yml` and run `/blades reload`. Players get the new look the
next time they use `/blades class`. The pack is `four-seasons-pack.zip` from the same site.

## Build

```
./gradlew build
```

The jars are in `artifacts/`. Gradle needs Java 17 or newer and downloads a JDK 21 if there is none.
`./gradlew runServer` starts a test server with both plugins.

## How the code is organised

| Module | Content |
|---|---|
| `common` | config reader, messages, SQLite, schedulers, display-entity effects, telegraphs, mobs with health bars |
| `seasonblades-api` | the service and the event that other plugins may use |
| `seasonblades` | combat, skills, levels, skill tree |
| `seasonquests` | quest rules, NPCs, dialogs, sidebar, arena event |

Good places to start reading: `DamageFormula`, `DisplaySpawner`, `GroundWarnings`, `SpringSkills`, `QuestLog`, `EventRun`.

Rules without any Bukkit type (`DamageFormula`, `ComboReader`, `LevelCurve`, `SkillTree`, `QuestLog`, `EventRun`,
`BossPattern`) have plain unit tests. So do storage and the shipped config and language files.

### Use the API

```java
SeasonBladesApi blades = getServer().getServicesManager().load(SeasonBladesApi.class);
if (blades != null) {
    blades.addExperience(player, 50, Key.key("myplugin", "fishing"));
}
```

Ask for the service each time you need it. `/blades reload` registers a new one.

## Limits

- Paper and its forks only, because of `paper-plugin.yml`, dialogs and Brigadier commands.
- Timers use Paper's entity and region schedulers, but nothing was tested on Folia, so the descriptors do not claim it.
  The sidebar cannot work there: the Folia README lists the whole scoreboard API as broken.
- The sidebar replaces the scoreboard of other plugins while a quest is tracked. Players can turn it off.
- Data is in SQLite files, so each server has its own progress.
- One arena at a time.
