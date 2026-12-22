# Mira at your feet, looking at you: a mannequin to look at and an interaction entity to click.
summon minecraft:mannequin ~ ~ ~ {Tags:["seasons.npc","seasons.mira_body"],profile:{texture:"minecraft:entity/player/slim/efe",model:"slim"},immovable:true,Invulnerable:true,hide_description:true,CustomName:{text:"Mira",color:"#F29BB2",bold:true},CustomNameVisible:true,equipment:{mainhand:{id:"minecraft:pink_tulip",count:1}}}
summon minecraft:interaction ~ ~ ~ {Tags:["seasons.npc","seasons.npc_mira"],width:1.0f,height:2.1f,response:true}
execute as @e[type=minecraft:mannequin,tag=seasons.mira_body,distance=..1,limit=1] at @s run tp @s ~ ~ ~ facing entity @p
