# The form sends one number: S T PPP BBBB = season (1-4), trail (0-1), speed (100-150), badge (0-4 digits).
scoreboard players operation #card seasons.tmp = @s seasons.card
scoreboard players set @s seasons.card 0

# How many badge digits came along? Split them off.
scoreboard players set #badge seasons.tmp -1
execute unless score #card seasons.tmp matches 10100..411509999 run return run function seasons:ui/open {page:"card/invalid"}
scoreboard players set #divisor seasons.tmp 1
execute if score #card seasons.tmp matches 100000..999999 run scoreboard players set #divisor seasons.tmp 10
execute if score #card seasons.tmp matches 1000000..9999999 run scoreboard players set #divisor seasons.tmp 100
execute if score #card seasons.tmp matches 10000000..99999999 run scoreboard players set #divisor seasons.tmp 1000
execute if score #card seasons.tmp matches 100000000.. run scoreboard players set #divisor seasons.tmp 10000
execute unless score #divisor seasons.tmp matches 1 run scoreboard players operation #badge seasons.tmp = #card seasons.tmp
execute unless score #divisor seasons.tmp matches 1 run scoreboard players operation #badge seasons.tmp %= #divisor seasons.tmp
scoreboard players operation #card seasons.tmp /= #divisor seasons.tmp

scoreboard players operation #speed seasons.tmp = #card seasons.tmp
scoreboard players operation #speed seasons.tmp %= #1000 seasons.tmp
scoreboard players operation #card seasons.tmp /= #1000 seasons.tmp
scoreboard players operation #trail seasons.tmp = #card seasons.tmp
scoreboard players operation #trail seasons.tmp %= #10 seasons.tmp
scoreboard players operation #card seasons.tmp /= #10 seasons.tmp

# Check every field again: the form is a suggestion, not a guard.
execute unless score #card seasons.tmp matches 1..4 run return run function seasons:ui/open {page:"card/invalid"}
execute unless score #trail seasons.tmp matches 0..1 run return run function seasons:ui/open {page:"card/invalid"}
execute unless score #speed seasons.tmp matches 100..150 run return run function seasons:ui/open {page:"card/invalid"}

scoreboard players operation @s seasons.season = #card seasons.tmp
scoreboard players operation @s seasons.trail = #trail seasons.tmp
scoreboard players operation @s seasons.speed = #speed seasons.tmp
scoreboard players reset @s seasons.badge
execute if score #badge seasons.tmp matches 0.. run scoreboard players operation @s seasons.badge = #badge seasons.tmp
function seasons:card/apply
playsound minecraft:block.note_block.pling player @s ~ ~ ~ 0.7 1.6
function seasons:ui/open {page:"card/saved"}
