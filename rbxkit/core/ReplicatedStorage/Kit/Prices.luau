--!strict
-- @part prices | how prices and levels grow, with the numbers of games that people really play | needs
--
--	Prices.of(100, Prices.THING, 4)          -- price of the 4th thing in a row that starts at 100: 2500
--	Prices.of(10, Prices.UPGRADE, 12)        -- price of level 12 of an upgrade: 55
--	Prices.sum(10, 1.2, 3, 5)                -- five more levels when three are owned
--	Prices.most(10, 1.2, 3, 400)             -- so many more levels for 400
--	Prices.level(1250, 100, 1.15)            -- level 8, 143 of 306 points on the way to the next
--
-- Middle values from price lists read on 23 December 2026: next thing x 2.7 to 3.4 (Card Factory 2.7, Miner's Haven 2.8,
-- Throw Treats 3.4), upgrades x 1.15 to 1.28 per level (Slime Factory), levels need x 1.1 to 1.2 points each. They are a
-- start: measure the waiting time with Balance and change them.
local Prices = {}

Prices.THING = 2.9 -- the next house, tool, pet
Prices.UPGRADE = 1.18 -- the next level of one upgrade
Prices.LEVEL = 1.15 -- points for the next level of the player

-- Numbers people like: 2,439 becomes 2,500, 10.9 becomes 11.
function Prices.pretty(value: number): number
	if value < 20 then
		return math.max(1, math.floor(value + 0.5))
	end
	local step = 10 ^ math.floor(math.log10(value) - 1)
	local lead = value / step -- 10 to 99
	local round = if lead < 20 then 1 elseif lead < 50 then 2.5 else 5
	return math.floor(lead / round + 0.5) * round * step
end

function Prices.of(first: number, growth: number, step: number): number
	return Prices.pretty(first * growth ^ (step - 1))
end

-- The sum of the shown prices, so buying five at once costs the same as five times one.
function Prices.sum(first: number, growth: number, owned: number, amount: number): number
	local all = 0
	for step = owned + 1, owned + amount do
		all += Prices.of(first, growth, step)
	end
	return all
end

function Prices.most(first: number, growth: number, owned: number, money: number): (number, number)
	local count, spent = 0, 0
	while count < 1000 do
		local price = Prices.of(first, growth, owned + count + 1)
		if spent + price > money then
			break
		end
		spent += price
		count += 1
	end
	return count, spent
end

-- Level, points inside this level, points the level needs. `first` points lead from level 1 to level 2.
function Prices.level(points: number, first: number, growth: number): (number, number, number)
	local level, rest, need = 1, points, Prices.pretty(first)
	while rest >= need and level < 1000 do
		rest -= need
		level += 1
		need = Prices.of(first, growth, level)
	end
	return level, rest, need
end

return Prices
