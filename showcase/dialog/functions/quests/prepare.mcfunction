# Numbers for the quest log, read by the page seasons:ui/<language>/quests.
scoreboard players set #quest_seed seasons.tmp 0
execute if score @s seasons.quest matches 1 run scoreboard players operation #quest_seed seasons.tmp = @s seasons.found
execute if score @s seasons.quest matches 2 run scoreboard players set #quest_seed seasons.tmp 4
scoreboard players set #quest_isles seasons.tmp 0
execute if entity @s[tag=seasons.isle_spring] run scoreboard players add #quest_isles seasons.tmp 1
execute if entity @s[tag=seasons.isle_summer] run scoreboard players add #quest_isles seasons.tmp 1
execute if entity @s[tag=seasons.isle_autumn] run scoreboard players add #quest_isles seasons.tmp 1
execute if entity @s[tag=seasons.isle_winter] run scoreboard players add #quest_isles seasons.tmp 1
scoreboard players operation #quest_days seasons.tmp = @s seasons.gifts_all
scoreboard players operation #quest_stars seasons.tmp = @s seasons.learned
