function seasons:daily/state
scoreboard players set #d1 seasons.tmp 0
execute if score @s seasons.gifts matches 1.. run scoreboard players set #d1 seasons.tmp 2
execute if score #ready seasons.tmp matches 1 if score @s seasons.gifts matches 0 run scoreboard players set #d1 seasons.tmp 1
scoreboard players set #d2 seasons.tmp 0
execute if score @s seasons.gifts matches 2.. run scoreboard players set #d2 seasons.tmp 2
execute if score #ready seasons.tmp matches 1 if score @s seasons.gifts matches 1 run scoreboard players set #d2 seasons.tmp 1
scoreboard players set #d3 seasons.tmp 0
execute if score @s seasons.gifts matches 3.. run scoreboard players set #d3 seasons.tmp 2
execute if score #ready seasons.tmp matches 1 if score @s seasons.gifts matches 2 run scoreboard players set #d3 seasons.tmp 1
scoreboard players set #d4 seasons.tmp 0
execute if score @s seasons.gifts matches 4.. run scoreboard players set #d4 seasons.tmp 2
execute if score #ready seasons.tmp matches 1 if score @s seasons.gifts matches 3 run scoreboard players set #d4 seasons.tmp 1
scoreboard players set #d5 seasons.tmp 0
execute if score @s seasons.gifts matches 5.. run scoreboard players set #d5 seasons.tmp 2
execute if score #ready seasons.tmp matches 1 if score @s seasons.gifts matches 4 run scoreboard players set #d5 seasons.tmp 1
scoreboard players set #d6 seasons.tmp 0
execute if score @s seasons.gifts matches 6.. run scoreboard players set #d6 seasons.tmp 2
execute if score #ready seasons.tmp matches 1 if score @s seasons.gifts matches 5 run scoreboard players set #d6 seasons.tmp 1
scoreboard players set #d7 seasons.tmp 0
execute if score @s seasons.gifts matches 7.. run scoreboard players set #d7 seasons.tmp 2
execute if score #ready seasons.tmp matches 1 if score @s seasons.gifts matches 6 run scoreboard players set #d7 seasons.tmp 1
