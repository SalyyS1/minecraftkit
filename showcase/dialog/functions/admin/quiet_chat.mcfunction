# Hides "Triggered [...]" lines that /trigger prints in the player's chat. It hides feedback of other commands too.
# Paper keeps game rules per world: this covers your world and every world that has a player right now.
gamerule minecraft:send_command_feedback false
execute at @a run gamerule minecraft:send_command_feedback false
