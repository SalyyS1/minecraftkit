# Copy player text as data. No macro touches it, so quotes and commands in it stay plain text.
data modify storage seasons:staff text set value {text:"",extra:[{text:"",bold:true},{text:"\n"},{text:"",color:"#FFF8EC"}]}
data modify storage seasons:staff text.extra[0].text set from storage seasons:staff in.headline
data modify storage seasons:staff text.extra[0].color set from storage seasons:staff in.color
data modify storage seasons:staff text.extra[2].text set from storage seasons:staff in.message
execute as @e[type=minecraft:text_display,tag=seasons.board,limit=1] run function seasons:staff/write
data remove storage seasons:staff in
execute as @a[tag=seasons.editor,scores={seasons.lang=2}] run dialog show @s seasons:vi/staff/done
execute as @a[tag=seasons.editor] unless score @s seasons.lang matches 2 run dialog show @s seasons:en/staff/done
tag @a remove seasons.editor
