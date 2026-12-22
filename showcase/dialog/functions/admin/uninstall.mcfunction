# Removes scores, teams, storage and NPCs. Players who are offline keep their star bonuses until reset. Then delete the zip and restart.
execute as @a run function seasons:admin/reset_me
kill @e[tag=seasons.npc]
kill @e[tag=seasons.board]
team remove seasons.spring
team remove seasons.summer
team remove seasons.autumn
team remove seasons.winter
scoreboard objectives remove seasons.card
scoreboard objectives remove seasons.petals
scoreboard objectives remove seasons.points
scoreboard objectives remove seasons.learned
scoreboard objectives remove seasons.quest
scoreboard objectives remove seasons.found
scoreboard objectives remove seasons.path
scoreboard objectives remove seasons.gifts
scoreboard objectives remove seasons.gifts_all
scoreboard objectives remove seasons.gift_day
scoreboard objectives remove seasons.season
scoreboard objectives remove seasons.trail
scoreboard objectives remove seasons.speed
scoreboard objectives remove seasons.badge
scoreboard objectives remove seasons.died
scoreboard objectives remove seasons.tmp
scoreboard objectives remove seasons.ui
scoreboard objectives remove seasons.ui_tmp
scoreboard objectives remove seasons.ui_type
scoreboard objectives remove seasons.ui_page
scoreboard objectives remove seasons.lang
data remove storage seasons:ui pages
data remove storage seasons:ui states
data remove storage seasons:ui typed
datapack disable "file/four-seasons-dialogs.zip"
