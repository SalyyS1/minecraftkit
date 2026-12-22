# Operators: stand at the spot, look the right way, run /function seasons:admin/set_place {season:"summer"}
$data modify storage seasons:places $(season).dim set from entity @s Dimension
$data modify storage seasons:places $(season).x set from entity @s Pos[0]
$data modify storage seasons:places $(season).y set from entity @s Pos[1]
$data modify storage seasons:places $(season).z set from entity @s Pos[2]
$data modify storage seasons:places $(season).yaw set from entity @s Rotation[0]
$data modify storage seasons:places $(season).pitch set from entity @s Rotation[1]
$tellraw @s {"text":"Travel point saved: $(season)","color":"#A5D07F"}
