--!strict
-- @part abilitycard | what an ability is made of, its text with the true numbers, and whether its sign is long enough | needs shapes
-- The table "ability" of cards/abilities/slam.json; rbx make writes it into Shared/Config/Cards.luau. One table for server, device,
-- text and test. What is left out counts as 0 or as "nothing":
--
--	["slam"] = {
--		name = "Slam", button = "SLAM", keys = { "F", "ButtonX" }, against = "enemies",      -- players, both, nobody; missing: enemies
--		time = { tell = 0.35, active = 0.1, rest = 0.4, again = 0 },                          -- seconds, see Cast
--		shape = { kind = "ring", reach = 9 },                                                 -- see Shapes; missing: it meets nobody
--		does = { { what = "sit", seconds = 1.2 } }, cost = { { what = "leans", seconds = 2.5 } },
--		show = { motion = "slam", tell = { sound = "wood" }, land = { effect = "slam", shake = 0.4 }, fail = { sound = "deny" } },
--		-- the mark on the ground: always against players; else with tell = { effect = "danger-zone", colour = "#F2C14E" }; effect = "" is none
--		card = "Slam it down. Everyone near sits for {does.0.seconds} s. It leans for {cost.0.seconds} s.",
--	}
--
--	AbilityCard.text(card)                 -- the words of `card`, numbers filled in; lists count from 0, as in the JSON file
--	AbilityCard.sign(card)                 -- seconds the other one has to see it
--	AbilityCard.problems("slam", card)     -- list of sentences: what is missing or unfair
local Shapes = require("./Shapes")

export type Show = { effect: string?, sound: string?, moment: string?, shake: number?, colour: string?, [string]: any }
export type Card = {
	name: string,
	button: string?, -- without it nobody can press it: an ability of an enemy, or one the server starts
	keys: { string }?,
	order: number?, -- place of the touch button, 1 is nearest to the thumb
	big: boolean?,
	icon: string?, -- the shapes of the icon as one line, or the name of an icon of the kit
	kind: string?, -- "move": the device waits for the yes of the server, because falling on after a rescue feels like theft
	against: string?,
	blocked: boolean?, -- it can be answered by a block, so half a second of sign is enough
	time: { [string]: any },
	shape: Shapes.Shape?,
	does: { any }?,
	cost: { any }?,
	show: { motion: string?, hold: string?, tell: Show?, land: Show?, after: Show?, fail: Show?, [string]: any }?,
	card: string?,
	first: string?,
	[string]: any,
}

local AbilityCard = {}
AbilityCard.SEE, AbilityCard.PACE, AbilityCard.NET = 0.4, 16, 0.1 -- seconds to understand, studs a second out of it, seconds of the line

function AbilityCard.sign(card: any): number
	local hold = card.time.hold
	return (card.time.tell or 0) + (if hold and not hold.tap then hold.least or 0 else 0)
end

-- What the other one needs: see it, understand it, walk out of it.
function AbilityCard.fair(card: any): number
	if card.blocked or not card.shape then
		return AbilityCard.SEE + AbilityCard.NET
	end
	return AbilityCard.SEE + AbilityCard.NET + Shapes.way(card.shape) / AbilityCard.PACE
end

function AbilityCard.problems(id: string, card: any): { string }
	local list: { string } = {}
	local function say(text: string)
		table.insert(list, `the ability "{id}" {text}`)
	end
	if type(card.time) ~= "table" then
		return { `the ability "{id}" has no block \`time\`` }
	end
	for _, name in { "tell", "active", "rest", "again" } do
		local value = card.time[name]
		if value ~= nil and (type(value) ~= "number" or not (value >= 0 and value < math.huge)) then
			say(`has no good time.{name}: seconds, 0 or more`)
		end
	end
	if card.shape and (type(card.shape.reach) ~= "number" or not Shapes.known(card.shape)) then
		say("has a shape nobody knows: ring with reach, cone with reach and angle, line with reach and width, target with reach")
	elseif #list == 0 and card.shape and card.kind ~= "guard" and (card.against == "players" or card.against == "both") then
		local sign, needs = AbilityCard.sign(card), AbilityCard.fair(card)
		if sign < needs - 0.02 then
			say(string.format("hits players after a sign of %.2f s, but seeing it and getting out takes %.2f s: longer time.tell or a smaller shape", sign, needs))
		end
	end
	return list
end

local function shown(value: any): string
	if type(value) == "number" then
		return (string.gsub(string.format("%.2f", value), "%.?0+$", ""))
	end
	return tostring(value)
end

-- "{does.0.seconds}" becomes the number of the card. An unknown place stays as it is, so that one sees it.
function AbilityCard.text(card: any, words: string?): string
	return (string.gsub(words or card.card or "", "{([%w%.%-]+)}", function(path: string)
		local at: any = card
		for _, step in string.split(path, ".") do
			local number = tonumber(step)
			at = if type(at) ~= "table" then nil elseif number then at[number + 1] else at[step]
		end
		return if at == nil or type(at) == "table" then `\{{path}\}` else shown(at)
	end))
end

return AbilityCard
