# Minimap, world map and waypoints (Minecraft 1.21.11, no mod)

For the four Four Seasons islands from the same website. For your own map, see "Your own map" below.

| Folder | Goes to |
|---|---|
| `resourcepack` | the players: `resource-pack` in `server.properties`, or `.minecraft/resourcepacks` for a test. Zip the **contents** of the folder |
| `datapack` | `<world>/datapacks/minimap` |

You also need the islands (`four-seasons-spawns.zip`), because places and pictures belong to them. Then `/reload`.

## Use

| As a player | What happens |
|---|---|
| `/function hudmap:show`, `hudmap:hide` | minimap on, off. Operator command; let your join function run `show` for everybody |
| `/trigger hudmap.do set 6` | menu with every place. No operator rights needed |
| `/trigger hudmap.do set 1` | full-screen world map on and off |
| `/trigger hudmap.do set 2`, `3`, `4`, `5` | zoom (1, 2, 3 pixels a block), map turns with the player, minimap on or off, stop guiding |
| `/function hudmap:way/to/pagoda` | marker, beam and arrows to a place. Names: files in `data/hudmap/function/way/to` |
| `/function hudmap:locator/on`, `off` | the same places in the vanilla locator bar |
| `/function hudmap:remove` | removes everything the pack made |

Moving markers: give an entity the tag `hudmap.quest`, a player the tag `hudmap.party`. Hostile mobs within 48 blocks are red dots.
`/trigger` writes a line into the chat. `/gamerule send_command_feedback false` turns that off; Paper keeps the rule per world.

## Good to know

- The client scrolls the map by itself, so walking is smooth. The turning comes from the server and is one tick behind.
- The map hangs on an invisible yellow boss bar, one per player, so nothing in the action bar covers it. The bar of a player who left is removed within seconds. The pack hides the strip of every yellow bar: use another colour for your own.
- F1 hides the minimap. The marker in the world stays, like every display entity.
- Without the resource pack players see a yellow bar with the name of the area and no markers; run `hudmap:hide` for them.
- After a change of your map run `python scripts/hud_map.py refresh RESOURCES`, or the minimap still shows the old one.
- Two resource packs that change text shaders cannot load together. Join them with `core_shader_kit.py build OUT --merge A --merge B`.

## Your own map

With the MinecraftKit: `python scripts/hud_map.py example > hud.json`, enter your `.schem` and your places, then
`python scripts/hud_map.py build hud.json RESOURCES DATAPACK`. `hud.json` in this download is the file of the four islands; enter your own path to each `.schem` there (they are in `four-seasons-spawns.zip`).
