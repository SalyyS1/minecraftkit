--!strict
-- Everything server and players say to each other, in one list. A new message goes in here and nowhere else.
--	server   Messages.notice:send(player, "Hello", "good")            player   Messages.notice:listen(function(text, kind) end)
-- What a player owns needs no message: PlayerData sends it by itself, and Kit/Client/MyData has it.
local Net = require("@game/ReplicatedStorage/Kit/Net")

return Net.define({
	notice = { from = "server", args = { Net.text(120), Net.id(12) } }, -- a line on the screen: the text and its kind (good, info, bad)
})
