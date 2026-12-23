# Minigames: arenas, rounds, six games

Use this for a game that is played in rounds: BedWars, SkyWars, spleef, hide and seek, murder, build battle, parkour, duels. For servers with one long world see [Which server](which-server.md).
The measures come from real maps and are marked with their source. The plans at the end are plans: nobody of us has built and played these six yet.

## What there is today

| Game | Runs today | Missing |
|---|---|---|
| BedWars | Screaming BedWars (LGPL-3.0), installed by `server_setup.py plan "..." --kind bedwars` | the arena and its positions: draw it after the measures below, enter the places with the plugin's commands |
| one game that is the whole server | the example "Petal Rush" in the source repository, a finished round game on [Minestom](minestom.md) | everything vanilla: read that guide first |
| parkour, murder, build battle, The Bridge | free plugins, not tried by us: `mckit.py plan "WISH"` names them with licence and page. Those of Plugily had their last release on GitHub in June 2024 | proof that they run on the version you need |
| all others | the place, the menu, sounds, kill effects | the round itself: see "The round machine" |

Say this before you build. A beautiful arena without rounds is a map.

## Choose the game by the evening

The usual new server has a handful of people online. A game for twelve is empty with four. (Rule of thumb, no measurement.)

| Really there | Works | Does not |
|---|---|---|
| 1 to 3 | parkour against the own best time, boat race, manhunt with two | roles, teams, votes |
| 4 to 6 | spleef, hide and seek, The Bridge 2 against 2, BedWars with two teams | islands for twelve |
| 8 to 12 | BedWars 4 teams of 2, murder, SkyWars, build battle | eight teams |
| 16 and more | survival games, capture the flag, two games side by side | |

Open **one** good game. The second one follows when the first has players at the same time.

## Measures of arenas

Blocks, measured flat. "median (one tenth to nine tenths)". Starting values, no laws.

Measured on the maps of [NetherGames](https://github.com/NetherGamesMC/assets), CC BY 4.0, state of 19 December 2026:

| Game | Maps | Spawn to centre | Nearest other spawn | Other places |
|---|---|---|---|---|
| BedWars, 4 teams | 36 | 75 (68 to 98) | 105 (91 to 139) | 4 diamond generators, 55 from a spawn and 62 from the centre; 2 emerald generators 14 from the centre |
| BedWars, 8 teams | 59 | 83 (67 to 95) | 54 (42 to 66) | 4 diamond generators, 42 from the nearest spawn; 4 emerald generators 16 from the centre |
| BedWars, 2 teams | 10 | 57 (40 to 70) | 113 (80 to 140) | 2 diamond, 4 emerald generators |
| The Bridge | 31 | 28 (24 to 38) | 56 (48 to 76) | cage 15 above the goal and 8 away from it |
| SkyWars, 12 players | 44 | 53 (40 to 71) | 25 (20 to 33) | all spawns at one height |
| SkyWars, 2 players | 12 | 39 (26 to 58) | 78 (52 to 116) | |
| Survival games, 24 players | 4 | 20 (17 to 23) | 5 (4 to 5) | a perfect ring |
| Duels | 35 | 23 (15 to 37) | 46 (31 to 74) | |
| Flags, 2 teams | 12 | 86 (71 to 96) | 172 (142 to 192) | flag 18 from the spawn |
| Murder mystery | 17 | | | 18 to 38 spawn points on 47 to 190 blocks, 3 to 26 blocks of height |

In BedWars the shop stands 5 blocks from the spawn, the upgrade seller 5 to 6, the generator of the team 4 to 5. Generators lie at the height of the spawns, rarely more than 5 off.

Measured on the community maps of [Overcast](https://github.com/OvercastCommunity/CommunityMaps) and their authors, CC BY-SA 4.0:

| Kind | Players per team | Distance of the two spawns | Blocks per player of a team |
|---|---|---|---|
| Capture the wool | 18 (8 to 32) | 181 (96 to 288) | 10 (7 to 16) |
| Destroy the core | 20 (8 to 30) | 170 (102 to 275) | 11 (7 to 15) |
| Capture the flag | 12 (6 to 20) | 132 (66 to 184) | 10 (5 to 21) |
| King of the hill | 15 | 82 (55 to 150) | 8 |
| Team deathmatch | 16 | 126 (72 to 167) | 7 (5 to 9) |

The wool lies about 56 blocks from those who guard it and 200 from those who want it.

What to take from the numbers:

- **Size follows the team.** Two teams of eight: about 80 to 90 blocks between the spawns, not 180.
- **Every side is the same.** Build one side as its own `Map` in `map/spawn.py` and `stamp()` it with `turn` 0, 1, 2, 3. Never build a second side by hand.
- **Every spawn has the same height and the same distance to the centre.** Check it with numbers, not by eye.
- What is worth fighting for lies between two teams, the best of it in the middle.
- Empty air under islands and one way around the outside make a fight; a flat field makes a queue.
- A map of last year in a winter or summer dress is worth more to players than a new one: they know it.

## The clock and the prices of BedWars

Read in the open plugins of [NetherGames](https://github.com/NetherGamesMC/plugins), 23 December 2026. Numbers only; the code is theirs.

| Time | What happens |
|---|---|
| waiting | 30 seconds, 15 when the room is full; words at 20 and 10, big numbers and a sound from 5 |
| 6, 18 min | diamond generators level 2, level 3 |
| 12, 24 min | emerald generators level 2, level 3 |
| 25, 30 min | warning, then all beds are gone |
| 40 min | sudden death |

| Resource | Every | At most lying around |
|---|---|---|
| iron at the base | 1.3 s, later 0.7 s | 48 |
| gold at the base | 5.2 s, later 4.5, 2.4, 1.2 s | 15 |
| diamond | 31 s, later 23, 12 s | 4, 6, 8 |
| emerald | 66 s, later 50, 30 s | 4, 6, 8 |

Prices: 16 wool 4 iron, 16 planks 4 gold, 12 end stone 24 iron, stone sword 10 iron, iron sword 7 gold, diamond sword 4 emerald, bow 12 gold, iron armour 12 gold, golden apple 3 gold, TNT 4 gold, fireball 40 iron, ender pearl 4 emerald. A dead player waits 5 seconds.

Other rounds there: SkyWars 15 minutes, cages open after 10 seconds, chests refill once at 5:00. Duels 5 minutes. The Bridge 15. Flags 25. Small arcade games 5.

## The round machine

Every round game is the same machine with another rule in the middle. Build it once.

| State | What happens | Goes on when |
|---|---|---|
| `waiting` | players stand in the waiting room, cannot be hurt, read "3 of 8" and the rule in one sentence | enough players |
| `countdown` | 30 s; 15 s when full; 3 s when half of them press "start now"; sound for the last 5 | zero. Too few again: back to `waiting` |
| `intro` | everybody at his place, frozen; name of the game, one sentence, 3 to 5 s | time |
| `running` | the clock and the rule of the game | one side left, time over, or nobody left |
| `end` | winner, places, coins, the same for everybody to see; 8 s without damage | time |
| `reset` | everybody out, entities away, blocks back | the arena equals its file |

What breaks these machines, and the rule against it:

1. One number holds the state, and one function changes it. Two places that "also end the round" end it twice and pay twice.
2. Every player has one mark: waiting, playing, watching or none. Whoever leaves the server loses it at once.
3. Bag, game mode, health and effects are saved before the round and given back after it. After a crash too: at every join look whether a bag is still waiting.
4. Count the living once a second, not only at a death. People also leave, fall out, or change the world.
5. Never reset while somebody stands in the arena.
6. After a restart every arena begins in `reset`, whatever it was doing.
7. Both last players can die in the same tick. A draw is a result.
8. Late guests watch. They do not get a place in a running round.

Without a plugin: scores hold the state and the clock, tags the marks, one function per state runs from `tick`, everything else once a second. With a plugin: [Plugin build](plugin-build-and-shipping.md). Many short rounds side by side: [Minestom](minestom.md).

How an arena becomes new again:

| Way | Good for | Limit |
|---|---|---|
| place structure files again: `/place template` | data packs, arenas in pieces | a structure block saves at most 48 blocks in each direction, so cut the arena; place one piece per tick; remove entities first |
| `/clone` from a hidden copy | floors, small arenas | 32768 blocks per command unless the game rule is raised |
| undo only what was changed | large maps where little breaks | needs a plugin; water, fire and explosions count as changes too |
| a fresh world for every round | several rounds at once | needs a plugin or Minestom |

Keep the numbers of a game in one file beside its functions: players, clock, places, prices, points, floor. The user will want other numbers after the first evening. A floor can be drawn as letters:

```json
{"game": "spleef", "players": {"min": 2, "start_at": 4, "max": 24}, "clock": {"wait": 30, "full": 15, "vote": 3, "round": 180},
 "floor": {"tile": 3, "levels": 4, "gap": 5, "rows": ["  xxxx  ", " xxxxxx ", "xxx  xxx", "xxx  xxx", " xxxxxx ", "  xxxx  "]},
 "points": {"places": [500, 400, 325, 275], "kill": 50}}
```

## Six games as plans

Each fits one evening of work once the machine stands. Begin with the first: it needs no second player.

| Game | Players | Round | The rule in one sentence | First version |
|---|---|---|---|---|
| Parkour race | from 1 | until the best time stands | reach the end, a fall costs only the way back to the last checkpoint | one course with 5 checkpoints |
| Spleef | 2 to 24 | 3 min | dig the floor away under the others, stay on top | 3 floors, one arena |
| Hide as a block | 4 to 16 | 4 min | hiders look like a block when they stand still | one small village |
| Murder | 5 to 16 | 5 min | one kills in secret, one may shoot, the others find out | a house with 20 spawn points |
| Build battle | 3 to 16 | 5 min and the voting | build the theme, then judge the others | 8 plots |
| Sky islands | 2 to 12 | 15 min | loot your island, build a bridge, stay last | 4 islands and a middle |

**Parkour race.** Start plate, checkpoints as boxes the player has to pass in order, end plate. A score counts ticks from the start plate on; 20 are one second. Below a height the player goes back to his checkpoint, looking the way the course goes on. Show time, own best and the best of all. Gaps of 1 or 2 blocks for beginners, 3 for practised players; 4 on one level is the usual limit of a running jump. Do every jump yourself or with a [bot](autonomous-bot-qa.md) before others do. Easy, middle and hard are three courses, not one.

**Spleef.** The floor is the only thing that may break. Floors 5 blocks apart, so that a fall is a chance and no end. After two minutes the upper floors crumble by themselves: a round must end. Whoever touches the ground under the last floor watches.

**Hide as a block.** The hider picks a block from ten that stand on the map. A block display rides on the invisible player. After 3 seconds of standing still it snaps to the grid, which is the whole trick. Seekers wait blind for 30 seconds, one for every five or six players. A found hider becomes a seeker. Every 30 seconds each hider makes a sound: without it nobody is found.

**Murder.** One killer, one detective, by lot, and whoever had no role for the longest time has the best chance. Hide the names over the heads with a team rule. Gold appears at the spawn points; ten pieces are one arrow. When the detective falls, his bow lies there for the next one. Whoever shoots an innocent person loses his own weapon.

**Build battle.** Three themes to vote on, five minutes, plots of one size with a floor of their own and no way to a neighbour. Then everybody visits every plot for 15 seconds and gives 1 to 5; the own plot cannot be voted for. Show the marks only at the end. Clear a plot by cloning an empty one over it.

**Sky islands.** Measures are in the table above. Cages open together after 10 seconds. Three classes of chests: own island, next island, middle. Refill once at 5:00. From then on a border closes, so that nobody hides for ten minutes.

## Points of an evening with several games

Read in the guide of an open event server (KMC Tournament, no licence, so numbers and ideas only): places 500, 400, 325, 275, 225, falling to 10; a kill 50; teams 1000, 600, 300, 100. Later rounds count up to five times, **but only the points for places**, never those for kills. One secret round counts double. When the leader is far ahead, the last team gets 1.25 times its points.

## Test it before strangers come

| Test | Why |
|---|---|
| start, leave, crash and rejoin in every state, with bots | most faults sit in `countdown` and `end` |
| fifty rounds in a row | memory, entities left behind, a clock that drifts |
| compare the arena block by block with its file after the reset | one forgotten block is a cheat in the next round |
| last two die together; everybody leaves at once | a round that never ends blocks the arena |
| the server stops in the middle of a round | bags come back, the arena is clean |
| a person who does not know the game plays it without help | the sentence in `intro` is good or it is not |

Give yourself a fast mode in which all waiting takes one second. The round itself keeps its time.

## The lobby around it

Ideas that kept people of a large network busy between rounds: figures with changing sayings, a small parkour with a best time, a maze, a shooting range, hidden presents, a guest book, the same lobby in a dress for Christmas and Tet. Places and ways: [Map types](map-types.md). Boards with best times and figures that open the games: [Dialog skins](dialog-skins.md).
