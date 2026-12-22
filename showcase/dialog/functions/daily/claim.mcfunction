function seasons:daily/state
execute unless score #ready seasons.tmp matches 1 run return run function seasons:ui/open {page:"daily"}
scoreboard players operation @s seasons.gift_day = #today seasons.tmp
scoreboard players add @s seasons.gifts 1
scoreboard players add @s seasons.gifts_all 1
execute if score @s seasons.gifts matches 1 run scoreboard players add @s seasons.petals 5
execute if score @s seasons.gifts matches 2 run scoreboard players add @s seasons.petals 5
execute if score @s seasons.gifts matches 3 run scoreboard players add @s seasons.petals 10
execute if score @s seasons.gifts matches 4 run scoreboard players add @s seasons.petals 10
execute if score @s seasons.gifts matches 5 run scoreboard players add @s seasons.petals 15
execute if score @s seasons.gifts matches 6 run scoreboard players add @s seasons.petals 15
execute if score @s seasons.gifts matches 7 run scoreboard players add @s seasons.petals 30
execute if score @s seasons.gifts matches 7 run scoreboard players add @s seasons.points 1
playsound minecraft:entity.player.levelup player @s ~ ~ ~ 0.5 1.6
function seasons:ui/open {page:"daily"}
