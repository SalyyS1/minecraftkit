# Place animals, stand-ins and titles on all four islands. Safe to run again.
execute in seasons:spring run forceload add -72 -72 71 71
execute in seasons:summer run forceload add -72 -72 71 71
execute in seasons:autumn run forceload add -72 -72 71 71
execute in seasons:winter run forceload add -72 -72 71 71
schedule function seasons:decor/place 5s
