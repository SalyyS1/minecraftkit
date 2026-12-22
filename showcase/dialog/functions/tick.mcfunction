# New players get a purse and default settings once.
execute as @a unless score @s seasons.petals = @s seasons.petals run function seasons:join

# The season card form arrives here. All other buttons go through seasons:ui/do.
execute as @a unless score @s seasons.card matches 0 at @s run function seasons:card/save
scoreboard players enable @a seasons.card

# Attribute modifiers are lost on death; @e finds the player again after the respawn.
execute as @e[type=minecraft:player,scores={seasons.died=1..}] run function seasons:respawn

# The staff form writes to storage (needs operator rights).
execute if data storage seasons:staff in run function seasons:staff/apply

execute at @a[scores={seasons.trail=1,seasons.season=1}] run particle minecraft:cherry_leaves ~ ~0.3 ~ 0.2 0.1 0.2 0 1
execute at @a[scores={seasons.trail=1,seasons.season=2}] run particle minecraft:dust{color:2074528,scale:1.0} ~ ~0.2 ~ 0.2 0.1 0.2 0 1
execute at @a[scores={seasons.trail=1,seasons.season=3}] run particle minecraft:dust{color:14247467,scale:1.0} ~ ~0.2 ~ 0.2 0.1 0.2 0 1
execute at @a[scores={seasons.trail=1,seasons.season=4}] run particle minecraft:snowflake ~ ~0.2 ~ 0.2 0.1 0.2 0 1
execute at @e[type=minecraft:interaction,tag=seasons.blossom] run particle minecraft:dust{color:15899570,scale:1.2} ~ ~0.4 ~ 0.25 0.25 0.25 0 1
