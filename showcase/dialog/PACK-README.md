# Four Seasons Dialogs

Conversations, a travel map, a shop, a quest log, daily gifts, a star chart and a settings form, all made with Minecraft's own dialog
screens. A datapack for **Minecraft Java 1.21.11**. No plugin, no mod. English and Vietnamese.

Add `four-seasons-dialogs-resources.zip` for the painted look. Players without that resource pack see the same pages in the plain vanilla look.

## Install

1. Stop the server (or close the world).
2. Copy `four-seasons-dialogs.zip` to `world/datapacks/`. Do not unzip it.
3. Offer `four-seasons-dialogs-resources.zip` as the server resource pack (its README explains how), or put it into your own
   `resourcepacks` folder.
4. Start the server. `/reload` is not enough: the game reads dialogs only when a world starts.
5. Join, press Esc and click **Four Seasons**, or press G (Quick Actions).

## Try the demo garden

In an empty or flat test world, stand where the garden should be and run as an operator:

    /function seasons:demo/build

Four small islands appear around you. This replaces blocks, so do not run it in a world you care about.
Right-click Mira to start the quest. `/function seasons:demo/clear`, run on the spring island, removes everything again.

## Use it on your own map

Run these as an operator, standing at the right spot:

| Command | What it does |
|---|---|
| `/function seasons:admin/set_place {season:"spring"}` | Travel point for spring, facing where you look. Also `summer`, `autumn`, `winter`. |
| `/function seasons:admin/spawn_mira` | Places Mira at your feet. |
| `/function seasons:ui/open {page:"hub"}` | Opens any page for the player who runs it, for example from a command block with `execute as`. |
| `/function seasons:staff/open` | Notice board form (writes to the board of the demo garden). |
| `/function seasons:admin/quiet_chat` | Hides the "Triggered ..." line in chat after each click. It hides the feedback of other commands too. On Paper the rule counts per world: run it once in each. |
| `/function seasons:admin/reset_me` | Your purse, quest, gifts, stars and card start over. |
| `/function seasons:admin/uninstall` | Removes scores, teams, Mira and the board. Then delete the zip and restart. |

The other three people are `minecraft:interaction` entities with the tag `seasons.npc_koa`, `seasons.npc_rowan` or `seasons.npc_isolde`. The quest needs
three with the tags `seasons.blossom` and `seasons.blossom_1` to `seasons.blossom_3`. `demo/people.mcfunction` shows the commands.

## Good to know

- Daily gifts count Minecraft days, not real days: a datapack has no real clock.
- Stars and the season card change player attributes and teams. If another plugin manages teams, its prefix and this one replace each other.
- Players can only use `/trigger seasons.ui` and `/trigger seasons.card`. Prices, quest steps, gifts and stars are checked again on the server.
- Travel buttons say "No path yet" until a travel point is set.
