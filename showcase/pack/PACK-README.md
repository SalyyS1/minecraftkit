# Four Seasons Pack

A resource pack and a datapack for Minecraft Java 1.21.11. No mods and no plugins.

## Install

1. Unzip this file. It holds two zips; leave those two zipped.
2. Copy `four-seasons-data.zip` into your world's `datapacks` folder.
   Single player: *Edit world > Open world folder > datapacks*. Server: `<world>/datapacks`.
3. Restart the world or the server. `/reload` is not enough the first time, because enchantments and
   paintings are only read when a world starts.
4. Players: copy `four-seasons-resources.zip` into `.minecraft/resourcepacks` and switch it on in
   *Options > Resource Packs*. Server owners can host the file and set `resource-pack=` and
   `resource-pack-sha1=` in `server.properties` instead.

## Try it

| Command | What it does |
|---|---|
| `/function seasons:kit` | the classic items, all four armour sets, and the season bar |
| `/function seasons:kit/arsenal` | sixteen flat weapons. Hold *use* for a second to charge and cast, or hit a mob |
| `/function seasons:kit/curios` | animated items: flasks, jars, compass, sky dial, crate, two bells with a cooldown |
| `/function seasons:demo/effects` | a figure in front of you performs every weapon effect; `/function seasons:demo/stop` ends it |
| `/function seasons:fx/petal_arc` | plays one effect where you stand; press Tab after `fx/` for all of them |
| `/function seasons:demo/status` | the RPG HUD with example values; `/function seasons:status/hide` removes it |
| `/function seasons:menu/shop` | places a chest with a drawn menu; also `skills`, `quests`, `forge`, `bank`, `crate`, `pass` |
| `/function seasons:gallery/build` | a hall with the whole collection: replaces 27 x 8 x 17 blocks, so use open ground |
| `/function seasons:gallery/clear` | removes the hall; run it from the same block |
| `/function seasons:kit/wear {season:"winter"}` | puts one armour set on (`spring`, `summer`, `autumn`, `winter`) |
| `/function seasons:room/build` | builds the show room around you: replaces 27 x 9 x 19 blocks, so use open ground |
| `/function seasons:room/clear` | removes the room; run it from the same block |
| `/function seasons:menu/place` | puts the drawn menu here as a barrel |
| `/function seasons:hud/show`, `/function seasons:hud/hide` | the season bar and the petal counter |

- **Season Lantern:** hold the use button for two and a half seconds to turn the season.
- **Planters:** place them on the ground; hit one to pick it up again.
- **Keys:** each opens its vault in the show room, once per player.
- **Recipes** are in the recipe book. Press `L` for the season tab of the advancements.

## HUD values are yours

The RPG HUD reads scores. Set them from your own functions or plugin: `seasons.mana` (0-100), `seasons.quest` (0-4),
`seasons.petals`, and `seasons.mira`, `seasons.koa`, `seasons.rowan` (0-20) for the companions. Health, food and
direction are read from the player. Parts in the screen corners need the core shaders in this pack; if another pack
of yours also changes `rendertype_text`, merge the two with `core_shader_kit.py` from MinecraftKit.

## Vanilla files this pack replaces for every player

White boss bar (season bar frame), yellow boss bar (invisible carrier of the HUD), the text shaders. It adds entries to the armour trim atlas.

## Remove it

Run `/function seasons:room/clear`, `/function seasons:gallery/clear`, `/function seasons:hud/hide` and `/function seasons:status/hide`, pick up your planters, then delete
the datapack. Items keep working as plain vanilla items.

All art was made for this pack. Use, change and share it for non-commercial purposes with credit: "MinecraftKit by SalyVn / Salyyy, https://github.com/SalyyS1/minecraftkit" (CC BY-NC 4.0; code: PolyForm Noncommercial 1.0.0). It contains no Mojang files.
Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft.
