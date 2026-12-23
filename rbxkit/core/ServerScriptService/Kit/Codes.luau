--!strict
-- @part codes | gift codes: each once per player, with an end, never visible on the devices of players | needs playerdata, season
-- The list belongs on the server (Data/Codes.luau). Everything in ReplicatedStorage can be read by cheaters.
--
--	Codes.start({ WELCOME = { coins = 100 }, SNOW26 = { coins = 250, ends = "2027-01-10" } }, function(data, gift)
--		data.coins += gift.coins                                      -- runs inside an update; `return false` refuses
--	end)
--	Messages.code:listen(function(player, text)                       -- code = { from = "client", rate = 0.5, args = { Net.text(24) } }
--		local ok, say = Codes.redeem(player, text)
--		Messages.notice:send(player, say)
--	end)
--
-- Codes.also(list) adds more at any time, for example from Live, so a code can be given out without a new version.
-- The template needs `codes = {}`. Upper and lower case and spaces do not matter.
local Season = require("@game/ReplicatedStorage/Kit/Season")
local PlayerData = require("./PlayerData")

type Data = PlayerData.Data
export type Gift = { ends: string?, [string]: any }

local Codes = {}
local list: { [string]: Gift } = {}
local extra: { [string]: Gift } = {}
local give: (data: Data, gift: Gift) -> ...any

local function clean(text: string): string
	return (string.upper((string.gsub(text, "%s", ""))))
end

local function cleaned(given: any): { [string]: Gift }
	local new = {}
	for name, gift in given :: { [string]: Gift } do
		if gift.ends then
			Season.time(gift.ends) -- a wrong date stops the start, not the first player who types the code
		end
		new[clean(name)] = gift
	end
	return new
end

-- For use inside an update: true and the gift, or false and a sentence.
function Codes.use(data: Data, text: string, now: number): (boolean, any)
	local name = clean(text)
	local gift = list[name] or extra[name]
	if not gift then
		return false, "This code does not exist."
	elseif gift.ends and now >= Season.time(gift.ends) then
		return false, "This code has ended."
	elseif data.codes[name] then
		return false, "You have used this code already."
	elseif give(data, gift) == false then
		return false, "You have no room for this gift."
	end
	data.codes[name] = now
	return true, gift
end

function Codes.redeem(player: Player, text: string): (boolean, string, Gift?)
	local gift: Gift? = nil
	local ok, say = PlayerData.update(player, function(data): (any, any)
		local fine, answer = Codes.use(data, text, os.time())
		if not fine then
			return false, answer
		end
		gift = answer
		return true, nil
	end)
	return ok, if ok then "Code accepted!" else say, gift
end

function Codes.also(given: any)
	extra = cleaned(given)
end

function Codes.start(given: any, how: (data: Data, gift: Gift) -> ...any)
	list, give = cleaned(given), how
	PlayerData.need("codes", {}, "Codes")
end

return Codes
