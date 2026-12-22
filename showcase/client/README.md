# SeasonLens

Every player sees their own season on the same island. One player walks through snow while the next one stands under
autumn leaves. The world itself never changes: no block is placed, and nothing has to be repaired afterwards.

For Paper 1.21.11 and Java 21. Players need no mod and no resource pack.

## Install

1. Copy `SeasonLens-1.0.0.jar` into the `plugins` folder.
2. Start the server.
3. In the game, type `/lens winter`.

| Command | What it does |
|---|---|
| `/lens spring`, `summer`, `autumn`, `winter` | a circle grows from you and changes the season behind it |
| `/lens off` | the same circle brings the real world back |
| `/lens status` | shows your season and the number of fake blocks |

Permission: `seasonlens.use`, on for everybody. From the console: `/execute as <player> run lens winter`.
`plugins/SeasonLens/config.yml` sets the radius, the floating title, the speed of the circle and the limits per tick.

## How it works

1. The main thread takes snapshots of the chunks around the player, two per tick.
2. A background thread reads each snapshot. `SeasonPainter` decides for every block what this season shows. It is plain Java, so tests need no server.
3. `Wipe` sorts the changes by distance. Each tick the circle grows and sends what it passed, at most 700 blocks.
4. `ShownBlocks` remembers what this client shows wrongly. `/lens off` undoes exactly that, using the real blocks of this moment.
5. The title and the turning icon are display entities that only this player receives. They are never saved.

A fake block always has the same collision as the real one, because the server checks movement against the real world. That is
why snow is one layer thin and ponds do not freeze. A unit test guards this rule.

## What ends a lens

| Event | Result |
|---|---|
| Teleport or walking away | dropped chunks are forgotten, new ones are painted when they arrive |
| Click on a fake block | the server sends the real block, the lens shows the fake one again a tick later |
| Other world, quit | everything is forgotten, the title is removed |
| Plugin stop | all real blocks are sent back at once |

## Build

```
./gradlew build
```

The plugin is written to `artifacts/`. Read `LensSession` first, then `SeasonPainter` and `Wipe`.

## Tested

- Paper 1.21.11 build 133 and the vanilla 1.21.11 client; all pictures and the clip come from that game.
- About 28,600 fake blocks on the island in winter. After a teleport 860 blocks away the count was 0, and after the way back the same number again.
- After /lens off the view matched the picture from before: 0.02 % of the pixels in the compared half differed, against 67 % in winter.
- Two players at the same time: one saw winter (28,570 fake blocks) while the other was in summer (18,953). A test for snow in the real world failed, as it should.
- Clicking a fake block, changing world and stopping the server left no hologram and no error.
- 15 unit tests.

## Limits

- Ponds do not freeze, because fake ice would change where a player can stand.
- Vanilla has no autumn leaves, so those crowns are made of wool and terracotta.
- Not made for Folia, and not checked with Bedrock players.
