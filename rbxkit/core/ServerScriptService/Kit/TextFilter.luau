--!strict
-- @part textfilter | words of one player that others can read: filtered by Roblox, one change a minute | needs log
-- Best without any free text: signs, pet names and notes got many games taken down in 2026. When it must be:
--
--	local shown, say = TextFilter.shareAsync(player, text)          -- nil and a sentence when it cannot be shown
--	if shown then sign.Text = shown end
--	local shown = TextFilter.againAsync(player.UserId, saved)       -- texts from a save are filtered again at every visit
--
-- Save the words as the player wrote them, show only what comes back from here. Two players writing to each other is a
-- chat: that must go through TextChatService, never through this.
-- Rule: https://create.roblox.com/docs/chat/guidelines (read 18 December 2026)
local Players = game:GetService("Players")
local TextService = game:GetService("TextService")
local Log = require("./Log")

local PAUSE = 60 -- seconds between two texts of one player

local TextFilter = {}
local last: { [Player]: number } = {}

-- What everybody may read of this text, or nil when the filter does not answer: then show nothing.
function TextFilter.againAsync(userId: number, text: string): string?
	local ok, shown = pcall(function()
		return TextService:FilterStringAsync(text, userId):GetNonChatStringForBroadcastAsync()
	end)
	if not ok then
		Log.warn("TextFilter", `no answer: {shown}`)
		return nil
	end
	return shown
end

function TextFilter.shareAsync(player: Player, text: string): (string?, string?)
	local wait = PAUSE - (os.clock() - (last[player] or -math.huge))
	if wait > 0 then
		return nil, `Please wait {math.ceil(wait)} seconds before you change this again.`
	elseif #text == 0 or not utf8.len(text) then
		return nil, "Please write something."
	end
	last[player] = os.clock() -- before the waiting, or two texts slip through at once
	local shown = TextFilter.againAsync(player.UserId, text)
	if not shown then
		last[player] = nil
		return nil, "This does not work right now. Please try again later."
	end
	return shown, nil
end

Players.PlayerRemoving:Connect(function(player)
	last[player] = nil
end)

return TextFilter
