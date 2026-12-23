--!strict
-- What is always on the screen in the collecting game: one line with the goal and how far it is, and the messages of the server.
local CollectionService = game:GetService("CollectionService")

local Messages = require("@game/ReplicatedStorage/Shared/Messages")
local MyData = require("@game/ReplicatedStorage/Kit/Client/MyData")
local Round = require("@game/ReplicatedStorage/Shared/Rules/Round")
local Texts = require("@game/ReplicatedStorage/Shared/Content/Texts")
local UI = require("@game/ReplicatedStorage/Kit/Client/UI")

local Hud = {}

local TOTAL = 10 -- shown until the world has said how many coins there are

-- Buttons on the left, at most four: { name = "Shop", icon = "shop", key = "B" } opens the window called "Shop".
local BUTTONS = {} :: { any }

local function total(): number
	local count = 0
	for _, coin in CollectionService:GetTagged("Coin") do
		if coin:GetAttribute("Id") then
			count += 1
		end
	end
	return math.max(count, TOTAL)
end

local function show()
	local found = 0
	for _ in MyData.get("found") or {} do
		found += 1
	end
	local all = total()
	if found >= all then
		UI.goal({ text = Texts.bring, icon = "star" })
	else
		UI.goal({ text = Texts.find, icon = "coin", now = found, of = all })
	end
end

function Hud.start()
	UI.hud({ money = { { key = "coins", icon = "coin" } }, buttons = BUTTONS, goal = { text = Texts.find, icon = "coin", now = 0, of = TOTAL } })
	MyData.watch("found", show)
	MyData.watch("best", function(best: number, before: number?)
		if best and best > 0 and before == nil then
			UI.toast(Round.fill(Texts.best, { time = Round.clock(best) }), "info")
		end
	end)
	Messages.notice:listen(function(text: string, kind: string)
		UI.toast(text, kind)
	end)
end

return Hud
