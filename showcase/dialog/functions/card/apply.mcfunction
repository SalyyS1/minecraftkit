execute if score @s seasons.season matches 1 run team join seasons.spring @s
execute if score @s seasons.season matches 2 run team join seasons.summer @s
execute if score @s seasons.season matches 3 run team join seasons.autumn @s
execute if score @s seasons.season matches 4 run team join seasons.winter @s
scoreboard players operation #bonus seasons.tmp = @s seasons.speed
scoreboard players remove #bonus seasons.tmp 100
execute store result storage seasons:tmp speed.bonus double 0.01 run scoreboard players get #bonus seasons.tmp
attribute @s minecraft:movement_speed modifier remove seasons:card
execute if score #bonus seasons.tmp matches 1.. run function seasons:card/speed with storage seasons:tmp speed
