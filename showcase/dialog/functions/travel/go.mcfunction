# {season:"spring"}: destinations live in storage seasons:places, see admin/set_place.
$execute unless data storage seasons:places $(season) run return run function seasons:ui/open {page:"travel/missing"}
$function seasons:travel/teleport with storage seasons:places $(season)
function seasons:ui/close
$execute unless entity @s[tag=seasons.isle_$(season)] run scoreboard players add @s seasons.points 1
$tag @s add seasons.isle_$(season)
execute at @s run playsound minecraft:block.amethyst_block.chime player @s ~ ~ ~ 1 1.2
execute at @s run particle minecraft:end_rod ~ ~1 ~ 0.4 0.8 0.4 0.02 30
