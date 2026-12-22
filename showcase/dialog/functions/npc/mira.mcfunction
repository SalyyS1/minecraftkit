# Pick the node from the player's state.
execute if score @s seasons.quest matches 0 run return run function seasons:ui/open {page:"mira/greet"}
execute if score @s seasons.quest matches 1 if score @s seasons.found matches 3 run return run function seasons:ui/open {page:"mira/plant"}
execute if score @s seasons.quest matches 1 run return run function seasons:ui/open {page:"mira/progress"}
execute if score @s seasons.path matches 1 run return run function seasons:ui/open {page:"mira/after_pond"}
function seasons:ui/open {page:"mira/after_hill"}
