--!strict
-- @part balance | a player made of numbers who buys the next thing as soon as he can: shows waits and dull gaps before people do | needs format
--
--	local rows = Balance.walk({
--		money = 0, income = 1,                                       -- at the start, per second of play
--		steps = { { id = "boots", price = 30, adds = 1 }, { id = "cart", price = 100, times = 1.5 } },
--		play = 1200,                                                 -- seconds a day; missing: plays without a break
--		away = { share = 0.5, longest = 8 * 3600 },                  -- what comes in while he is away
--	})
--	print(Balance.table(rows))                                       -- thing, when, how long he waited, which day
--	for _, line in Balance.complain(rows) do print(line) end         -- "between boots and cart nothing happens for 4m"
--
-- Aims of games that hold their players: the first thing within a minute, something new every 2 to 3 minutes in the first
-- half hour, later 3 to 10 minutes of income for the next thing.
local Format = require("./Format")

export type Step = { id: string, price: number, adds: number?, times: number? }
export type Plan = {
	money: number,
	income: number,
	steps: any, -- a list of Step
	play: number?,
	away: { share: number, longest: number }?,
}
export type Row = { id: string, price: number, at: number, waited: number, day: number, income: number }

local Balance = {}

function Balance.walk(plan: Plan): { Row }
	local rows: { Row } = {}
	local money, income, played, day = plan.money, plan.income, 0, 1
	local left = plan.play or math.huge -- seconds of play left today
	for _, step in plan.steps :: { Step } do
		local waited = 0
		while money < step.price do
			if income <= 0 then
				return rows -- he can never go on: a dead end
			end
			local need = (step.price - money) / income
			if need <= left then
				money += need * income
				played += need
				waited += need
				left -= need
				break
			end
			money += left * income
			played += left
			waited += left
			local away = plan.away
			if away then
				money += math.min(86400 - (plan.play or 0), away.longest) * away.share * income
			end
			day += 1
			left = plan.play or math.huge
			if day > 3650 then
				return rows
			end
		end
		money = math.max(0, money - step.price)
		income = (income + (step.adds or 0)) * (step.times or 1)
		table.insert(rows, { id = step.id, price = step.price, at = played, waited = waited, day = day, income = income })
	end
	return rows
end

-- What a good designer would frown at, as sentences.
function Balance.complain(rows: { Row }, limits: { first: number?, early: number?, late: number? }?): { string }
	local lines = {}
	local first, early, late = 60, 180, 900
	if limits then
		first, early, late = limits.first or first, limits.early or early, limits.late or late
	end
	for index, row in rows do
		local longest = if index == 1 then first elseif row.at < 1800 then early else late
		if row.waited > longest then
			local from = if index == 1 then "the start" else `"{rows[index - 1].id}"`
			table.insert(lines, `between {from} and "{row.id}" nothing happens for {Format.span(row.waited)}`)
		elseif index > 3 and row.waited < 2 then
			table.insert(lines, `"{row.id}" is bought without waiting: too cheap to be felt`)
		end
	end
	return lines
end

function Balance.table(rows: { Row }): string
	local lines = { string.format("%-16s %10s %10s %10s %5s %12s", "thing", "price", "played", "waited", "day", "income/s") }
	for _, row in rows do
		table.insert(lines, string.format("%-16s %10s %10s %10s %5d %12s", row.id, Format.short(row.price), Format.span(row.at), Format.span(row.waited), row.day, Format.short(row.income)))
	end
	return table.concat(lines, "\n")
end

return Balance
