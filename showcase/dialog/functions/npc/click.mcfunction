# {who}: reward of the advancements click_<who>. A player without a language chooses one first.
$advancement revoke @s only seasons:click_$(who)
execute unless score @s seasons.lang matches 1..2 run return run dialog show @s seasons:en/welcome
$function seasons:npc/$(who)
