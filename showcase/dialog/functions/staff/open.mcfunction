# Operators: /function seasons:staff/open
tag @a remove seasons.editor
tag @s add seasons.editor
execute if score @s seasons.lang matches 2 run return run dialog show @s seasons:vi/staff/board
dialog show @s seasons:en/staff/board
