--!strict
-- The rules of the shop as plain functions, tested in tests/shop.test.luau.
--	Goods.find("boots")                  the entry of the table, or nil
--	Goods.may(save, "boots")             the entry, or nil and a sentence for the player; money is not looked at here
--	Goods.powers(save)                   { walk, jump, light }: the best of everything he owns
local List = require("@game/ReplicatedStorage/Shared/Content/Goods")

export type Powers = { walk: number?, jump: number?, light: number? }

local Goods = {}

-- id comes from the device of a player and can be anything.
function Goods.find(id: any): List.Good?
	for _, good in List do
		if good.id == id then
			return good
		end
	end
	return nil
end

function Goods.may(save: any, id: any): (List.Good?, string?)
	local good = Goods.find(id)
	if not good then
		return nil, "That is not sold here."
	elseif save.things[good.id] then
		return nil, `You already have the {good.name}.`
	end
	return good, nil
end

function Goods.powers(save: any): Powers
	local best: Powers = {}
	for _, good in List do
		if save.things[good.id] then
			for _, power in { "walk", "jump", "light" } do
				local value = (good :: any)[power]
				if value then
					(best :: any)[power] = math.max((best :: any)[power] or 0, value)
				end
			end
		end
	end
	return best
end

return Goods
