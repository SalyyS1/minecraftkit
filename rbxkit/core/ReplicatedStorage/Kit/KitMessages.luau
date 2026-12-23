--!strict
-- @part kitmessages | the messages the kit itself sends, apart from those of the game; nobody needs to require this file | needs net
local Net = require("./Net")

return Net.define({
	kitSave = { from = "server", args = { Net.any(), Net.flag() } }, -- changed fields, and whether it is the whole save
	kitSaveWanted = { from = "client", rate = 1, burst = 3 }, -- "I am listening now, send me my save"
	kitAnswer = { from = "server", args = { Net.text(4000) } }, -- what a command of the owner says, for his eyes only
}, "KitMessages")
