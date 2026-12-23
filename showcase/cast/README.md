# Five villagers and a Christmas room

Two sets of models written by Python with `scripts/model_kit.py`:

- **Five villagers** (`site/src/npc_*.py`): a bear who bakes, a cat who fishes in a washtub, a moon rabbit who paints star lanterns,
  a toad who drums for rain and a water buffalo who falls asleep on guard. Each has `idle` and three clips of his own, such as `knead` or `doze`.
- **Christmas furniture** (`site/src/xmas_set.py`): twelve pieces with one palette. `build.py` turns the same cubes and the same clips into
  a resource pack and a data pack for vanilla Minecraft 1.21.11.

Player-facing instructions: [FURNITURE-README.md](FURNITURE-README.md) and [NPC-README.md](NPC-README.md).

## Make everything again

    python3 -B ../../site/src/npc_baker.py          # and npc_angler, npc_lantern, npc_drummer, npc_guard
    python3 -B ../../site/src/xmas_set.py           # all twelve pieces, or name one: xmas_set.py tree
    python3 -B build.py --vanilla client.jar        # both packs, checked, and the two zips in site/downloads

Needs Python 3.10+, numpy and Pillow. `--vanilla` is optional and lets `pack_check.py` compare names with the game.

## How the furniture works

| Need | Solution |
|---|---|
| Place with the item | The item is an invisible item frame with a tag. An advancement on `item_used_on_block` calls a function that finds the frame, builds the piece there and removes the frame |
| Click and strike | `interaction` entities, two more advancements. Each piece has a number in the score `xmas.id`; all its entities share it |
| Bump into it | barrier blocks. Seats have none, or the player would sit inside a block |
| Fire, snow, fairy lights | a texture strip with `.mcmeta`: the client plays it and the server does nothing |
| Doors, train, jaw, bells | `build.py` samples the web clip every 2 to 15 ticks and writes `data merge` lines with `interpolation_duration` |
| Light | one light block per piece, only where the block is air |

The tick function selects only pieces that are moving at that moment.

## Add a piece

1. Write a builder in `xmas_set.py` with `@piece(...)`: name in two languages, solid blocks, click boxes, light, action.
2. Add its moving parts to `GAME` in `build.py`, a text to `LORE` and a recipe to `RECIPES`.
3. Run `build.py`, place it in a test world, click it, strike it twice.
