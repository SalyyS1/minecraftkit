# Christmas furniture for vanilla Minecraft 1.21.11

Twelve pieces: tree, fireplace with stockings, sleigh, stack of presents, rocking chair, candy cane lamp, snow globe, toy train,
wreath, feast table, nutcracker, advent cupboard. A resource pack and a data pack. No mod, no plugin.

## Install

1. Put `christmas-furniture-data.zip` into `world/datapacks` and run `/reload` or restart.
2. Give players `christmas-furniture-resources.zip`: in the `resourcepacks` folder, or through `resource-pack` in `server.properties`.
3. `/function xmas:give/all` as an operator gives one of each. `/function xmas:give/tree` gives one piece. Survival players can craft them;
   the recipe book shows a recipe as soon as they have one of its ingredients.

## Use

- **Place:** right-click the ground with the item. The front turns to you. The wreath goes on a wall.
- **Right-click a piece:** lights, fire and candles on or off; sit on the chair or in the sleigh; start the train; shake the globe; ring the bells;
  peek into the present; open door 24; let the nutcracker bite.
- **Stand up:** sneak.
- **Pick up:** strike it twice within a second and a half.
- The train leaves the middle free: place it first, then put the tree inside the ring.

## For map makers

    execute positioned 0.5 64 0.5 rotated 0 0 run function xmas:set/fireplace    places a piece that looks south
    function xmas:admin/lock                                                     nobody can take the nearest piece away
    function xmas:admin/unlock
    function xmas:admin/remove_nearest

## Good to know

- Pistons and explosions ignore the pieces, because they are entities.
- Protection plugins see an item frame being placed and entities being clicked. Test yours before you open the server.
- Without the resource pack the pieces and items show as purple and black cubes. Make the pack required on your server.
- The seat of the rocking chair stays still while the chair rocks.

`models/` holds the Blockbench files, `source/` the Python code. Every piece has one clip. A model engine starts `idle` by itself (tree, fireplace,
sleigh, lamp, globe, table, wreath); call the others when somebody uses the piece: `rock` (chair), `drive` (train), `peek` (presents),
`bite` (nutcracker), `open` (advent cupboard). The files bring what ModelEngine and
BetterModel look for: a `hitbox`, more boxes (`b_left`, `b_front`) on wide pieces, and `p_seat` on the chair and the sleigh.
Inside the MinecraftKit repository the scripts run as they are.
