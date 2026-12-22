# #ready = 1 when today's gift was not taken yet; a finished week starts over.
execute store result score #today seasons.tmp run time query day
scoreboard players set #ready seasons.tmp 1
execute if score @s seasons.gift_day = #today seasons.tmp run scoreboard players set #ready seasons.tmp 0
execute if score #ready seasons.tmp matches 1 if score @s seasons.gifts matches 7.. run scoreboard players set @s seasons.gifts 0
