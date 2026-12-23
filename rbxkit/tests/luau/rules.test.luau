--!nonstrict
-- The pure parts: numbers as text, prices, balance, seasons, growth, and two million rolls against the shown chances.
local Lab = require("./lab")

Lab.suite("rules", function(check, planted)
	local s = Lab.world():server()
	local function kit(name)
		-- the unchanged file runs at full speed, a changed one goes through the lab
		return if planted then s.require("@game/ReplicatedStorage/Kit/" .. name) else require(`../../core/ReplicatedStorage/Kit/{name}`)
	end
	local Format, Prices, Balance, Season, Growth, Chances, Values = kit("Format"), kit("Prices"), kit("Balance"), kit("Season"), kit("Growth"), kit("Chances"), kit("Values")

	-- numbers and times
	local shown = {}
	for _, pair in { { 0, "0" }, { 7.9, "7" }, { 999, "999" }, { 1000, "1K" }, { 1234, "1.23K" }, { 12345, "12.3K" }, { 999999, "999K" }, { 1e6, "1M" }, { 1234567, "1.23M" }, { 1.2e6, "1.2M" }, { 1e9, "1B" }, { 1e15, "1Qa" }, { 5.5e33, "5.5Dc" }, { 1e40, "1.00e+40" }, { -1500, "-1.5K" }, { 0 / 0, "?" } } do
		if Format.short(pair[1]) ~= pair[2] then table.insert(shown, `{pair[1]} gives {Format.short(pair[1])} instead of {pair[2]}`) end
	end
	for exponent = 0, 32 do -- never more than there is, and never far less
		for _, lead in { 1, 1.005, 2.5, 9.99, 9.999999 } do
			local value = lead * 10 ^ exponent
			local back = Format.parse(Format.short(value))
			if not back or back > value * (1 + 1e-9) or back < math.floor(value) * 0.99 - 1 then table.insert(shown, `{value} shows {Format.short(value)}`) end
		end
	end
	check(`short numbers {table.concat(shown, ", ")}`, #shown == 0)
	check("numbers with commas", Format.commas(1234567) == "1,234,567" and Format.commas(999) == "999" and Format.commas(-1000) == "-1,000" and Format.commas(0) == "0")
	check("clocks", Format.clock(125) == "2:05" and Format.clock(3725) == "1:02:05" and Format.clock(0) == "0:00" and Format.clock(0.2) == "0:01" and Format.clock(-5) == "0:00")
	check("spans", Format.span(97200) == "1d 3h" and Format.span(90) == "1m 30s" and Format.span(0) == "0s" and Format.span(3600) == "1h" and Format.span(86400 + 5) == "1d")
	check("places", Format.place(1) == "1st" and Format.place(22) == "22nd" and Format.place(13) == "13th" and Format.place(111) == "111th" and Format.place(103) == "103rd")
	check("words of the owner become numbers", Format.parse("1.5M") == 1500000 and Format.parse("2k") == 2000 and Format.parse("1,000") == 1000 and Format.parse("abc") == nil and Format.parse("5x") == nil and Format.parse("-3") == -3)

	-- prices
	local list, words, before = {}, {}, 0
	for step = 1, 9 do table.insert(list, Prices.of(100, Prices.THING, step)) end
	for index, price in list do
		if price <= before then table.insert(words, "falls") end
		if index > 1 and (price / before < 2.4 or price / before > 3.5) then table.insert(words, `x {price / before}`) end
		before = price
	end
	check(`a row of things grows evenly: {table.concat(list, ", ")} {table.concat(words, ", ")}`, #words == 0 and list[4] == 2500)
	local sum = 0
	for step = 4, 8 do sum += Prices.of(10, 1.2, step) end
	check("five levels at once cost as much as five times one", Prices.sum(10, 1.2, 3, 5) == sum)
	local count, spent = Prices.most(10, 1.2, 3, 400)
	check("buying the most never spends too much", spent <= 400 and spent + Prices.of(10, 1.2, 3 + count + 1) > 400 and count > 3)
	local level, rest, need = Prices.level(1250, 100, 1.15)
	check("points become levels", level == 8 and rest < need and Prices.level(0, 100, 1.15) == 1 and Prices.level(99, 100, 1.15) == 1 and Prices.level(100, 100, 1.15) == 2)

	-- balance
	local steps = {}
	for index = 1, 8 do table.insert(steps, { id = "thing" .. index, price = Prices.of(30, 2.9, index), times = 2.4 }) end
	local rows = Balance.walk({ money = 0, income = 1, steps = steps })
	check("the first thing comes after half a minute", rows[1].at == 30 and #rows == 8)
	check("waits are the price minus what is there, by income", math.abs(rows[2].waited - (Prices.of(30, 2.9, 2)) / 2.4) < 1e-9)
	rows = Balance.walk({ money = 0, income = 1, steps = steps, play = 60, away = { share = 0.5, longest = 100 } })
	check("a player with one minute a day needs days, and gets something while away", rows[2].day == 2 and rows[8].day > 3)
	check("a dead end is seen", #Balance.walk({ money = 5, income = 0, steps = steps }) == 0)
	local lines = Balance.complain(Balance.walk({ money = 0, income = 1, steps = { { id = "a", price = 20 }, { id = "b", price = 2000 }, { id = "c", price = 1 } } }))
	check("dull gaps become sentences", lines[1] == 'between "a" and "b" nothing happens for 33m 20s')
	check("the table can be read", string.find(Balance.table(rows), "thing8", 1, true) ~= nil)

	-- seasons
	check("dates", Season.time("1970-01-01") == 0 and Season.time("2026-12-24") == 1798070400 and Season.time("2026-12-24 18:30") == 1798070400 + 66600 and Season.time("2028-02-29") == 1835395200 and not pcall(Season.time, "24.12.2026"))
	local window = Season.window(1000000, 3600)
	check("a window holds the moment", window.begins <= 1000000 and window.ends > 1000000 and window.ends - window.begins == 3600)
	local ITEMS, seen, same = {}, {}, true
	for index = 1, 12 do ITEMS[index] = { id = "item" .. index, weight = if index <= 2 then 3 else 1 } end
	for number = 1, 4000 do
		local one, two = Season.pick(ITEMS, 3, number), Season.pick(ITEMS, 3, number)
		if one[1] == one[2] or one[2] == one[3] or one[1] == one[3] then same = false end
		for index = 1, 3 do
			if one[index] ~= two[index] then same = false end
			seen[one[index].id] = (seen[one[index].id] or 0) + 1
		end
	end
	local least, most = math.huge, 0
	for index = 3, 12 do least, most = math.min(least, seen["item" .. index] or 0), math.max(most, seen["item" .. index] or 0) end
	check(`every server shows the same three different offers, and none is forgotten ({least} to {most}, heavy {seen.item1})`, same and least > 600 and most < 1000 and seen.item1 > 1700)
	local EVENTS = { winter = { from = "2026-12-18", to = "2027-01-05 18:00" }, rush = { every = 7 * 86400, lasts = 7200, shift = 5 * 86400 } }
	local active = Season.active(EVENTS, Season.time("2026-12-24"))
	check("events run in their time", active.winter == 12 * 86400 + 18 * 3600 and active.rush == nil and Season.active(EVENTS, Season.time("2027-01-05 18:00")).winter == nil)
	local hours = 0
	for hour = 0, 7 * 24 - 1 do if Season.active(EVENTS, Season.time("2026-12-21") + hour * 3600).rush then hours += 1 end end
	check("a weekly event lasts as long as it says", hours == 2)

	-- growth
	local KINDS = { turnip = { stages = { 60, 60, 120 }, dry = 100 }, rock = { stages = { 10 } } }
	local plant = Growth.plant("turnip", 1000)
	check("it grows by the clock", Growth.look(plant, KINDS, 1000).stage == 1 and Growth.look(plant, KINDS, 1061).stage == 2 and Growth.look(plant, KINDS, 1061).left == 179)
	check("without water it waits", Growth.look(plant, KINDS, 5000).stage == 2 and Growth.look(plant, KINDS, 5000).thirsty and not Growth.look(plant, KINDS, 5000).ripe)
	Growth.water(plant, KINDS, 5000) Growth.water(plant, KINDS, 5090)
	check("water lets it go on", math.abs(Growth.look(plant, KINDS, 5090).left - (240 - 190)) < 1e-9 and Growth.look(plant, KINDS, 5150).ripe and not Growth.look(plant, KINDS, 5150).thirsty)
	Growth.water(plant, KINDS, 5091) Growth.water(plant, KINDS, 5091)
	check("water twice counts once", math.abs(Growth.look(plant, KINDS, 5091).left - 49) < 1e-9)
	check("a kind of another version waits", Growth.look({ kind = "moonflower", at = 0, grown = 0 }, KINDS, 1e9).ripe == false)
	local coins, seconds = Growth.away(1000, 1000 + 10 * 3600, 2, { share = 0.5, longest = 8 * 3600 })
	check("income while away has a share and an end", coins == 8 * 3600 and seconds == 8 * 3600)
	check("a clock that runs backwards and a first visit give nothing", Growth.away(5000, 1000, 2, { share = 1, longest = 100 }) == 0 and Growth.away(0, 1e9, 2, { share = 1, longest = 100 }) == 0)

	-- two million rolls against the numbers on the screen
	local TABLE = Chances.new({ { id = "common", weight = 63 }, { id = "rare", weight = 27 }, { id = "epic", weight = 8, rare = true }, { id = "legendary", weight = 1.99, rare = true }, { id = "secret", weight = 0.01, rare = true } })
	math.randomseed(3)
	for _, luck in { 1, 2 } do
		local now, got, rolls = Chances.now(TABLE, { luck = luck }), {}, if planted then 100_000 else 1_000_000
		for _ = 1, rolls do
			local id = Chances.pick(now, math.random()).id
			got[id] = (got[id] or 0) + 1
		end
		local chi, read = 0, 0
		for _, line in Chances.show(now) do
			local promised = tonumber(string.sub(line.text, 1, -2)) / 100 -- what the player reads, read back
			read += promised
			chi += ((got[line.id] or 0) - promised * rolls) ^ 2 / (promised * rolls)
		end
		check(string.format("%d rolls with luck x %d fit the shown chances (chi square %.1f, above 18.5 would be one accident in a thousand)", rolls, luck, chi), chi < 18.5 and math.abs(read - 1) < 0.00001)
	end
	local PITY = Chances.new({ { id = "a", weight = 98.01 }, { id = "b", weight = 1.99, rare = true } }, { sure = 50 })
	local tries, rare, longest, run = 0, 0, 0, 0
	for _ = 1, if planted then 50_000 else 400_000 do
		run += 1
		tries += 1
		if Chances.pick(Chances.now(PITY, { tries = run - 1 }), math.random()).rare then rare += 1 longest = math.max(longest, run) run = 0 end
	end
	check(string.format("certainty at try 50: really %.2f %%, written as %.2f %%, longest wait %d", rare / tries * 100, Chances.real(PITY) * 100, longest), math.abs(rare / tries - Chances.real(PITY)) < 0.0012 and longest == 50)

	-- values
	local old = Values.frozen({ a = { 1, 2 }, b = { c = 1 } }, nil)
	local new = Values.frozen({ a = { 1, 2 }, b = { c = 2 } }, old)
	check("a frozen picture shares what did not change", new.a == old.a and new.b ~= old.b and table.isfrozen(new.b) and Values.frozen({ a = { 1, 2 }, b = { c = 1 } }, old) == old)
	check("loose copies can be changed", (function() local copy = Values.loose({ x = old.a }) copy.x[1] = 5 return copy.x[1] == 5 and old.a[1] == 1 end)())
end, {
	{ "999,999 is shown as 1M", "Format", "part = math.floor(part * 10 ^ digits + 1e-9) / 10 ^ digits", "" },
	{ "chances are compared one after the other", "Chances", "left -= entry.weight\n\t\tif left < 0 then", "if left < entry.weight then" },
	{ "the shown chances forget the luck", "Chances", "table.insert(lines, { id = entry.id, chance = entry.weight / all, text = Chances.percent(entry.weight / all) })", "table.insert(lines, { id = entry.id, chance = entry.weight / all, text = Chances.percent(entry.weight / (if entry.rare then 2 else 1) / all) })" },
	{ "offers differ from server to server", "Season", "Season.dice(number, turn) * all", "math.random() * all" },
	{ "an offer comes twice", "Season", "table.remove(rest, index)", "rest[index]" },
	{ "a plant grows without water", "Growth", "math.min(now, (plant.wet or plant.at) + dry)", "now" },
	{ "income while away has no end", "Growth", "math.clamp(now - since, 0, rule.longest)", "(now - since)" },
	{ "the price of five is not five prices", "Prices", "all += Prices.of(first, growth, step)", "all += first * growth ^ step" },
})
