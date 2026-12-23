--!strict
-- The rules of the collecting game, played without Roblox:  rbx check runs it, or  lune run tests/round.test
local process = require("@lune/process")
local Round = require("@game/ReplicatedStorage/Shared/Rules/Round")

local bad = 0
local function check(name: string, right: boolean, seen: any?)
	if not right then
		bad += 1
		print(`BAD  {name}{if seen == nil then "" else `: {seen}`}`)
	end
end
local function save(best: number?): Round.Save
	return { found = {}, rounds = 0, best = best or 0 }
end
local IDS = { "1:1", "2:2", "3:3" }

local one = save()
check("a coin counts once", Round.take(one, "1:1") and not Round.take(one, "1:1"))
check("two are missing", Round.missing(one, IDS) == 2)
check("the goal comes too early", Round.finish(one, IDS, 10) == "early" and one.rounds == 0 and one.found["1:1"])

local function whole(from: Round.Save, seconds: number?): string
	for _, id in IDS do
		Round.take(from, id)
	end
	return Round.finish(from, IDS, seconds)
end
local two = save()
check("the first time", whole(two, 80) == "first" and two.best == 80 and two.rounds == 1 and next(two.found) == nil)
check("a slower one keeps the best", whole(two, 90) == "slower" and two.best == 80)
check("a faster one", whole(two, 60.5) == "best" and two.best == 60.5)
check("with a break there is no time", whole(two, nil) == "paused" and two.best == 60.5 and two.rounds == 4)
for _, wrong in { 0, -5, 0 / 0 } do
	check("a wrong time changes nothing", whole(two, wrong) == "paused" and two.best == 60.5, wrong)
end
check("a coin of an older map does not disturb", (function()
	local old = save()
	old.found["99:99"] = true
	return Round.missing(old, IDS) == 3 and whole(old, 50) == "first"
end)())
check("no coins, no goal", Round.finish(save(), {}, 10) == "early")
check("the clock", Round.clock(74.6) == "1:14" and Round.clock(5) == "0:05" and Round.clock(-3) == "0:00", Round.clock(74.6))
check("texts are filled", Round.fill("{name} has {coins} of {all}", { name = "Lan", coins = 3 }) == "Lan has 3 of {all}")

print(if bad == 0 then "round: fine" else `round: {bad} wrong`)
process.exit(if bad == 0 then 0 else 1)
