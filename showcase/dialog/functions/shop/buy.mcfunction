# {ware,price}: the pair comes from the button table on the server, never from the player.
$execute unless score @s seasons.petals matches $(price).. run return run function seasons:ui/open {page:"poor"}
$scoreboard players remove @s seasons.petals $(price)
$function seasons:shop/ware_$(ware)
playsound minecraft:entity.villager.yes player @s ~ ~ ~ 0.8 1.1
function seasons:ui/open {page:"receipt"}
