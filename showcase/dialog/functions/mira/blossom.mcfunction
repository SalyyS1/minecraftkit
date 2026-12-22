# {id:1..3}: each blossom counts once per player and only while the quest is active.
execute unless score @s seasons.quest matches 1 run return fail
$execute if entity @s[tag=seasons.found_$(id)] run return fail
$tag @s add seasons.found_$(id)
scoreboard players add @s seasons.found 1
execute if score @s seasons.lang matches 2 run title @s actionbar [{"text":"Đã tìm thấy ","color":"#F29BB2"},{"score":{"name":"@s","objective":"seasons.found"}}," / 3 bông hoa"]
execute unless score @s seasons.lang matches 2 run title @s actionbar [{"text":"Blossoms found: ","color":"#F29BB2"},{"score":{"name":"@s","objective":"seasons.found"}}," / 3"]
$execute at @e[type=minecraft:interaction,tag=seasons.blossom_$(id),distance=..8,limit=1] run particle minecraft:cherry_leaves ~ ~0.6 ~ 0.4 0.3 0.4 0 25
playsound minecraft:entity.experience_orb.pickup player @s ~ ~ ~ 0.7 1.3
