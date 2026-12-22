# Runs on every start and /reload. Menu scores (seasons.ui, seasons.lang ...) are made by seasons:ui/load.
scoreboard objectives add seasons.card trigger
scoreboard objectives add seasons.petals dummy "Petals"
scoreboard objectives add seasons.points dummy "Stars"
scoreboard objectives add seasons.learned dummy
scoreboard objectives add seasons.quest dummy
scoreboard objectives add seasons.found dummy
scoreboard objectives add seasons.path dummy
scoreboard objectives add seasons.gifts dummy
scoreboard objectives add seasons.gifts_all dummy
scoreboard objectives add seasons.gift_day dummy
scoreboard objectives add seasons.season dummy
scoreboard objectives add seasons.trail dummy
scoreboard objectives add seasons.speed dummy
scoreboard objectives add seasons.badge dummy
scoreboard objectives add seasons.died deathCount
scoreboard objectives add seasons.tmp dummy
scoreboard objectives setdisplay list seasons.badge
scoreboard objectives modify seasons.badge numberformat styled {"color":"#F2B134"}

team add seasons.spring
team modify seasons.spring color light_purple
team modify seasons.spring prefix {"text":"Spring ","color":"#F29BB2"}
team add seasons.summer
team modify seasons.summer color aqua
team modify seasons.summer prefix {"text":"Summer ","color":"#3CC9C1"}
team add seasons.autumn
team modify seasons.autumn color gold
team modify seasons.autumn prefix {"text":"Autumn ","color":"#F2B134"}
team add seasons.winter
team modify seasons.winter color blue
team modify seasons.winter prefix {"text":"Winter ","color":"#9CCBF0"}

scoreboard players set #10 seasons.tmp 10
scoreboard players set #1000 seasons.tmp 1000
