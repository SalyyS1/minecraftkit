# Wild Places

Three places that generate by themselves in new chunks of your world, for plain Minecraft Java 1.21.11 and for Paper. One data pack: no mod, no plugin, no resource pack.

| Place | Where | What you find |
|---|---|---|
| **The Keepers' Shrine** | rivers | A stone turtle carries a bell pavilion. A stair goes down through its shell: a door with four levers, a log room with the clue, one or two more rooms, and behind the door the last keeper |
| **The Unlit Tower** | hills, meadows | A watchtower in four states: whole, split open, toppled with its head in the grass, grown through by an oak. A path leads to a well, a grave, a wood shed or a cart |
| **The Traders' Camp** | plains, savanna | A large striped umbrella (or two, or a dead tree with lanterns), four paths, wagons with three traders, tents, a kitchen, animals |

They tell one story and lead to each other: a chest at the top of the tower holds a map to the camp, a chest in the camp holds a map to the shrine.

## Install

1. Take `wild-datapack-en.zip` or `wild-datapack-vi.zip` (Vietnamese names, signs and books). Only one of them.
2. Put it into `world/datapacks` of your server and **restart**. `/reload` is not enough for new structures.
3. Walk into land that nobody has visited yet. Old chunks do not change.

## Use

| Command | Who | What |
|---|---|---|
| `/trigger wild_find` | everybody | how far the nearest three places are, and in which direction. Once in 30 seconds |
| `/locate structure wild:river_shrine` | operator | the same with coordinates; also `wild:watchtower`, `wild:traders_camp` |
| `/function wild:place/traders_camp` | operator | builds one where you stand, also in old land. For the shrine stand in a river, feet at the surface of the water |
| `/function wild:remove` | operator | run it before you take the pack out |

The first visit shows the name on the screen. The advancement page "Wild Places" keeps the list.

## The shrine

- The four levers stand under one, two, three and four candles. The log room beside the hall tells which ones to pull, in its book and with four lamps. There are three codes; a hall always comes with its own log room. The door opens by itself as soon as the levers are right and stays open; a wrong set does nothing.
- Lành, the last keeper: 90 health, attack value 14 (6 of his own, 8 from the trident in his hand). A test script beat him with an iron sword, iron armour and a shield in 49 seconds and died once, so try the fight yourself before you open it to players. The numbers stand in `shrine.py` at `kit.fight("keeper"`. When the bell tolls four times, leave the basin; on the rim you are safe. When he is beaten, every player in the fight receives a Sluice Seal. It opens the vault once for each player.
- The fight starts again after 30 minutes. It does not start in peaceful difficulty.

## Change it

The pieces are Python: `shrine.py`, `tower.py`, `camp.py`; the words of the story stand next to the blocks. `every=` is the average distance in blocks, `where=` the biomes.

```
python3 scripts/structure_kit.py check showcase/wild/places.py --seeds 16 --picture out.jpg
python3 scripts/structure_kit.py make showcase/wild/places.py OUT --lang vi
```

How to make your own places: `references/wild-structures.md` of the kit. The shortest way is `structure_kit.py one build.schem OUT --name "Old Mill" --where plains`.
