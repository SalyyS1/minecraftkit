# Quest steps only count next to Mira: anybody can type /trigger.
execute if entity @e[type=minecraft:interaction,tag=seasons.npc_mira,distance=..8] run return 1
return fail
