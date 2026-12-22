data modify entity @s text set from storage seasons:staff text
data modify entity @s shadow set from storage seasons:staff in.shadow
execute store result entity @s transformation.scale[0] float 0.01 run data get storage seasons:staff in.scale 100
execute store result entity @s transformation.scale[1] float 0.01 run data get storage seasons:staff in.scale 100
execute store result entity @s transformation.scale[2] float 0.01 run data get storage seasons:staff in.scale 100
