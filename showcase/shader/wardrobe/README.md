# Wardrobe (Minecraft 1.21.11, no mod)

Players choose skin tone, eyes, hair, hat, top, trousers and shoes in a menu with a turning figure. Everybody with the pack sees the result
on the real player.

| Folder | Goes to |
|---|---|
| `resourcepack` | the players: `resource-pack` in `server.properties`, or `.minecraft/resourcepacks` for a test. Zip the **contents** of the folder |
| `datapack` | `<world>/datapacks/wardrobe`, then `/reload` |

## Use

| Command | What happens |
|---|---|
| `/trigger wardrobe.do set 9` | opens the menu. No operator rights needed |
| `/function wardrobe:open` | the same, for an NPC or a command block: `execute as <player> run function wardrobe:open` |
| `/function wardrobe:look/sailor`, then `wardrobe:wear` | puts a ready look on. Also `gardener`, `ranger`, `random` |
| `/function wardrobe:off` | takes the clothes off |
| `/trigger wardrobe.do set 5` twice | second page of the tops: robe, wide sleeves, ao dai, armour, winter coat. Every tab turns its page when it is pressed again |
| `/function wardrobe:npc/sailor` | a mannequin in the same clothes |
| `/function wardrobe:remove` | removes everything the pack made |

The row at the bottom of the menu: surprise me, swap both colours, three ready looks, wear over armour, take off, done.

## What happens to armour

- The clothes are items in the four armour slots. They protect nothing.
- A slot with real armour keeps its armour and its look. Clothes fill the empty slots only.
- With "wear over armour" the real armour stays in its slot with its protection, enchantments and wear, and only looks like the clothes.
  This works for vanilla armour, dyed leather and armour with a look of its own from a resource pack.
- The piece gets its own look back by itself when you turn the option off, take the armour off, drop it or die.
- Elytra, carved pumpkins and heads are not covered. The tip of the button in the menu says which slot that is.
- Before you delete the data pack run `/function wardrobe:remove` while everybody is online. Armour of players who are offline keeps the clothes.
- Trims stay visible over the clothes.
- Clothes vanish on death and come back a second later. Clothes that somebody moves into the inventory or drops are removed.
- To put real armour on: hold it and right-click, or take the clothes off first.

## Another theme

This download is the theme `everyday` with all clothes. With the MinecraftKit: `python scripts/wardrobe_kit.py example cultivation > wardrobe.json`
(or `vietnam`, `knight`, `winter`), change names, list, looks and frame, then `python scripts/wardrobe_kit.py build wardrobe.json RESOURCES DATAPACK`.

## Good to know

- Nothing is saved outside the world: the choices are scoreboard values of the player.
- Skin "Keep my own skin" shows the player's own skin and face under the clothes. The figure in the menu is grey then, because a server cannot draw a player's skin there.
- Without the resource pack players see their normal skin and an unchanged player; the menu shows empty boxes, so open it only for players who accepted the pack.
- `/trigger` writes a line into the chat. `/gamerule send_command_feedback false` turns that off; Paper keeps the rule per world.
