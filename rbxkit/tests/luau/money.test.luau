--!nonstrict
-- Money: wallets, chances, policy, purchases with Robux, passes, gifts and refunds, while stores fail and servers die.
local Lab = require("./lab")
local KIT = "@game/ServerScriptService/Kit/"
local TEMPLATE = { coins = 0, pity = {}, items = {}, luck = 1 }

local function shop(world, options)
	local server = world:server(options)
	local PlayerData, Policy, Purchases = server.require(KIT .. "PlayerData"), server.require(KIT .. "Policy"), server.require(KIT .. "Purchases")
	local Wallet, Loot, Passes = server.require(KIT .. "Wallet"), server.require(KIT .. "Loot"), server.require(KIT .. "Passes")
	local Chances = server.require("@game/ReplicatedStorage/Kit/Chances")
	server.after, server.rolls = {}, {}
	server.Chances = Chances
	server.EGG = Chances.new({ { id = "cat", weight = 60 }, { id = "fox", weight = 39 }, { id = "dragon", weight = 1, rare = true, once = true }, { id = "ghost", weight = 1, rare = true } }, { sure = 10 })
	Wallet.start({ coins = 1000 })
	Policy.start()
	Loot.start({
		egg = {
			chances = server.EGG, price = { coins = 100 }, paid = true,
			give = function(data, id)
				if #data.items >= 12 then return false end
				table.insert(data.items, id)
			end,
			owns = function(data, id) return table.find(data.items, id) ~= nil end,
		},
	}, { luck = function(data) return data.luck end, roll = function() return table.remove(server.rolls, 1) or 0 end })
	local settings = {
		products = {
			coins100 = { id = 11 }, broken = { id = 12 }, slow = { id = 13 }, egg = { id = 14, chance = true },
			coinsGift = { id = 15, gift = "coins100" }, later = { id = 0 },
		},
		give = {
			coins100 = function(data) Wallet.add(data, "coins", 100) end,
			broken = function(data) data.coins += 100 error("the pet of the pack is missing") end,
			slow = function(data) data.coins += 100 server.task.wait(0.3) end,
			egg = function(data) return Loot.draw(data, "egg") end,
			later = function(data) data.coins += 1 end,
		},
		takeBack = { coins100 = function(data) data.coins = math.max(0, data.coins - 100) end },
		allow = function(_, name, data) if name == "coins100" and data.coins >= 900 then return false, "Your wallet is full." end return true end,
		after = function(player, buy, result) table.insert(server.after, `{player.Name}:{buy.product}:{tostring(result)}:{buy.from}`) end,
	}
	Purchases.start(settings)
	Passes.start({ vip = { id = 21 }, none = { id = 0 } }, { "none" })
	PlayerData.start({ store = "Players", template = TEMPLATE })
	server.data, server.shop, server.wallet, server.loot, server.passes, server.policy = PlayerData, Purchases, Wallet, Loot, Passes, Policy
	function server.visit(id, name, how)
		local player = server:join(id, name, how)
		server:go(function() PlayerData.readyAsync(player) end)
		return player
	end
	function server.coins(player) return (PlayerData.get(player) or {}).coins end
	return server
end

local function answers(world, id)
	local list = {}
	for _, answer in world.answers do
		if answer.id == id then table.insert(list, if answer.yes then "yes" else "no") end
	end
	return table.concat(list, " ")
end

Lab.suite("money", function(check, planted)
	local world = Lab.world({ frame = 1 / 30 })
	local a = shop(world)
	local ann = a.visit(1, "Ann", { buys = true })

	-- wallet
	check("earning gives what fits", a.wallet.earn(ann, "coins", 30, "Gameplay") == 30 and a.coins(ann) == 30)
	local ok, say = a.wallet.spend(ann, "coins", 50, "Shop", "boots")
	check("nobody pays what he does not have", not ok and say == "You need 20 more coins." and a.coins(ann) == 30)
	check("spending takes the money", a.wallet.spend(ann, "coins", 30, "Shop", "boots") and a.coins(ann) == 0)
	local wrong = 0
	for _, amount in { -1000, 1.9, 0 / 0, math.huge } do
		if a.wallet.earn(ann, "coins", amount, "Gameplay") == 0 and a.wallet.spend(ann, "coins", amount, "Shop") == false then wrong += 1 end
	end
	check("minus, broken and endless amounts do nothing", wrong == 4 and a.coins(ann) == 0)
	check("a wallet has a limit", a.wallet.earn(ann, "coins", 5000, "Gameplay") == 1000 and a.coins(ann) == 1000)
	for _ = 1, 50 do a.wallet.spend(ann, "coins", 1, "Shop", "arrow") end
	world:run(62)
	local economy = {}
	for _, line in world.statistics do if line.name == "economy" then table.insert(economy, `{line.values[1].Name} {line.values[2]} {line.values[3]} {line.values[6]}`) end end
	table.sort(economy)
	check(`many small amounts become few reports ({#economy})`, #economy <= 5 and table.find(economy, "Sink coins 50 arrow") ~= nil)
	a.data.update(ann, function(data) data.coins = 0 end)

	-- chances
	local C = a.Chances
	local LUCK = C.new({ { id = "common", weight = 63 }, { id = "rare", weight = 27 }, { id = "epic", weight = 8, rare = true }, { id = "legendary", weight = 1.99, rare = true }, { id = "secret", weight = 0.01, rare = true } }, { sure = 50 })
	local function chance(all, id) for _, line in C.show(all) do if line.id == id then return line.chance, line.text end end return nil end
	local lucky = C.now(LUCK, { luck = 2 })
	local total = 0
	for _, line in C.show(lucky) do total += line.chance end
	check("shown chances add up to 100 %, with luck too", math.abs(total - 1) < 1e-12 and math.abs(chance(lucky, "secret") - 0.02 / 110) < 1e-12)
	check("the text follows the rule of Roblox", select(2, chance(C.now(LUCK, {}), "secret")) == "0.01%" and C.percent(1 / 3) == "33.3333%" and C.percent(1 / 30000) == "0.0033333%" and C.percent(1) == "100%" and C.percent(1 / 16777216) == "0.0000059605%")
	check("at the promised try only rare things are left", (function()
		for _, line in C.show(C.now(LUCK, { tries = 49 })) do if line.id == "common" or line.id == "rare" then return false end end
		return #C.show(C.now(LUCK, { tries = 48 })) == 5
	end)())
	check("what comes only once is gone afterwards", chance(C.now(a.EGG, { owned = { dragon = true } }), "dragon") == nil and math.abs(chance(C.now(a.EGG, { owned = { dragon = true } }), "cat") - 0.6) < 1e-12)
	check("the real chance counts the certain tries", math.abs(C.real(C.new({ { id = "a", weight = 98.01 }, { id = "b", weight = 1.99, rare = true } }, { sure = 50 })) - 0.0314) < 0.0001)
	check("weights of nothing, minus or not a number stop the start", not pcall(C.new, { { id = "a", weight = 0 } }) and not pcall(C.new, { { id = "a", weight = -1 } }) and not pcall(C.new, { { id = "a", weight = 0 / 0 } }) and not pcall(C.new, { { id = "a", weight = 1 }, { id = "a", weight = 1 } }) and not pcall(C.new, {}))
	check("the edges of the roll work", C.pick(LUCK, 0).id == "common" and C.pick(LUCK, 0.9999999999).id == "secret")

	-- policy
	local bob = a.visit(2, "Bob", { policy = { ArePaidRandomItemsRestricted = true, IsPaidItemTradingAllowed = false }, buys = true })
	local cem = a.visit(3, "Cem", { policy = "fails", buys = true })
	a.wallet.earn(ann, "coins", 1000, "Gameplay") a.wallet.earn(bob, "coins", 1000, "Gameplay") a.wallet.earn(cem, "coins", 1000, "Gameplay")
	check("allowed is allowed", a.policy.may(ann, "paidChance") and a.policy.may(ann, "trade"))
	check("forbidden is forbidden", not a.policy.may(bob, "paidChance") and not a.policy.may(bob, "trade"))
	check("unknown counts as forbidden", not a.policy.may(cem, "paidChance") and not a.policy.may(cem, "trade"))

	-- loot
	a.rolls = { 0.1, 0.999, 0.5 }
	local fine, id = a.loot.open(ann, "egg")
	check("an egg costs its price and gives one thing", fine and id == "cat" and a.coins(ann) == 900 and a.data.get(ann).items[1] == "cat" and a.data.get(ann).pity.egg == 1)
	fine, id = a.loot.open(ann, "egg")
	check("a rare thing ends the counting", fine and id == "ghost" and a.data.get(ann).pity.egg == nil)
	check("no egg where paid chance is forbidden or unknown", not a.loot.open(bob, "egg") and not a.loot.open(cem, "egg") and a.coins(bob) == 1000)
	for _ = 1, 9 do table.insert(a.rolls, 0) end
	a.rolls[1] = 0
	a.data.update(ann, function(data) data.items = {} data.pity = {} data.coins = 1000 end)
	local got = {}
	for _ = 1, 10 do table.insert(a.rolls, 0) table.insert(got, (select(2, a.loot.open(ann, "egg")))) end
	check("after nine empty tries the tenth is certain", table.concat(got, " ") == "cat cat cat cat cat cat cat cat cat dragon")
	a.data.update(ann, function(data) data.coins = 1000 for index = 1, 12 do data.items[index] = data.items[index] or "stone" end end)
	fine, say = a.loot.open(ann, "egg")
	check("a full bag costs nothing", not fine and say == "Your bag is full." and a.coins(ann) == 1000 and #a.data.get(ann).items == 12)
	a.data.update(ann, function(data) data.luck = 3 data.items = {} data.pity = { egg = 7 } end)
	local shown = a.loot.show(ann, "egg")
	check("the player sees his own numbers before he pays", shown.lines[1].text == "57.1429%" and shown.lines[4].text == "2.8571%" and shown.promise == "Certain after 3 more tries without a rare one." and string.find(shown.note, "rounded", 1, true) ~= nil)
	a.data.update(ann, function(data) data.luck = 1 data.coins = 0 end)

	-- purchases
	fine = a.shop.ask(ann, "coins100")
	world:run(3)
	check("a purchase gives the goods and is confirmed", fine and a.coins(ann) == 100 and answers(world, "receipt-1") == "yes" and world:saved(1).coins == 100)
	check("afterwards the game may show it", a.after[1] == "Ann:coins100:nil:nil")
	a:hand({ PurchaseId = "receipt-1", PlayerId = 1, ProductId = 11, CurrencySpent = 25 })
	a:hand({ PurchaseId = "receipt-1", PlayerId = 1, ProductId = 11, CurrencySpent = 25 })
	world:run(2)
	check("the same receipt gives nothing twice, also at the same time", a.coins(ann) == 100 and answers(world, "receipt-1") == "yes yes yes" and #a.after == 1)
	a:hand({ PurchaseId = "double", PlayerId = 1, ProductId = 11, CurrencySpent = 25 })
	a:hand({ PurchaseId = "double", PlayerId = 1, ProductId = 11, CurrencySpent = 25 })
	world:run(2)
	check("two deliveries of a new receipt at once count once", a.coins(ann) == 200)
	a:pay(ann, 12, "half") a:pay(ann, 13, "slow") a:pay(ann, 99, "unknown")
	world:run(3)
	check("goods that break or wait give nothing and are not confirmed", a.coins(ann) == 200 and answers(world, "half") == "no" and answers(world, "slow") == "no")
	check("a receipt for an unknown product is not confirmed and is told", answers(world, "unknown") == "no" and string.find(a:loud("error"), "unknown product 99", 1, true) ~= nil)
	world.receipts = {}
	check("prices and rules are asked before the money", a.shop.ask(bob, "egg") == false and a.shop.ask(cem, "egg") == false and a.shop.ask(ann, "later") == false and a.shop.ask(ann, "nothing") == false and #a.prompts == 1)
	a.data.update(ann, function(data) data.coins = 950 end)
	check("a full wallet is told before the money", select(2, a.shop.ask(ann, "coins100")) == "Your wallet is full.")
	a.data.update(ann, function(data) data.coins = 0 end)
	world.fault = function() return "fails" end
	a:pay(ann, 11, "outage")
	world:run(40)
	check("while the store fails nothing is confirmed", answers(world, "outage") == "no")
	check("and nothing is sold", a.data.healthy() == false and a.shop.ask(ann, "coins100") == false)
	world.fault = nil
	a:die()

	local b = shop(world)
	ann = b.visit(1, "Ann", { buys = true })
	world:run(5)
	check("after a crash the receipt comes again and is given once", b.coins(ann) == 300 and world:saved(1).coins == 300 and answers(world, "outage") == "no yes")

	-- gifts
	local dan = b.visit(4, "Dan")
	fine = b:go(function() return b.shop.giftAsync(ann, "coinsGift", 4) end)
	world:run(6)
	check("a gift reaches a player on this server", fine and b.coins(dan) == 100 and b.coins(ann) == 300 and table.find(b.after, "Dan:coins100:nil:Ann") ~= nil)
	b:go(function() b.shop.giftAsync(ann, "coinsGift", 5) end)
	world:run(6)
	local eve = b.visit(5, "Eve")
	world:run(2)
	check("a gift waits for somebody who is not here", b.coins(eve) == 100)
	check("nobody gives to himself", b:go(function() return b.shop.giftAsync(ann, "coinsGift", 1) end) == false)
	check("the outbox is empty afterwards", #b.data.get(ann)._outbox == 0)
	-- the server dies between the answer "yes" and the letter
	b:go(function() b.shop.giftAsync(ann, "coinsGift", 6) end)
	local stop = world.clock.now + 20
	repeat
		world.clock:step()
		local letters = world:saved(1)._outbox
		local last = letters[#letters]
	until last and last.to == 6 or world.clock.now > stop
	b:die()
	check("the letter was not written yet", world:saved(6) == nil and world.cloud.Players.User_6 == nil)
	local c = shop(world)
	ann = c.visit(1, "Ann", { buys = true })
	world:run(5)
	local fay = c.visit(6, "Fay")
	world:run(5)
	check("a gift survives the death of the server", c.coins(fay) == 100)
	-- the same letter twice
	check("a letter that comes twice counts once", (function()
		local letter
		for _, note in c.data.get(fay)._receipts do letter = note.id end
		c.data.update(fay, function(data) data.coins = 100 end)
		c:leave(fay)
		world:run(3)
		table.insert(world.cloud.Players.User_6.GlobalUpdates[2], { 99, { kind = "gift", letter = { id = letter, product = "coins100", to = 6, from = "Ann" } } })
		world.cloud.Players.User_6.GlobalUpdates[1] = 99
		fay = c.visit(6, "Fay")
		world:run(2)
		return c.coins(fay) == 100
	end)())

	-- refunds
	local note = c.shop.list(ann)[#c.shop.list(ann)]
	local coinNote
	for _, one in c.shop.list(ann) do if one.product == "coins100" then coinNote = one end end
	check("the save remembers what was bought", note ~= nil and coinNote ~= nil and coinNote.robux == 25)
	local rich = c.coins(ann)
	c:leave(ann)
	world:run(2)
	c.task.spawn(function() c.shop.refundAsync(1, coinNote.id) c.shop.refundAsync(1, coinNote.id) end)
	world:run(3)
	ann = c.visit(1, "Ann", { buys = true })
	world:run(2)
	check("a refund takes the goods back once, also from somebody offline", c.coins(ann) == rich - 100)

	-- passes
	local heard = {}
	c.passes.onChanged("vip", function(player, owns) table.insert(heard, `{player.Name} {owns}`) end)
	check("without a pass nobody owns it", not c.passes.owns(ann, "vip"))
	c.passes.ask(ann, "vip")
	world:run(2)
	check("a bought pass works at once", c.passes.owns(ann, "vip") and heard[1] == "Ann true")
	world.passes["1/21"] = nil -- the trial is over, or the purchase was refunded
	world:run(62)
	check("a pass that ends is noticed within a minute", not c.passes.owns(ann, "vip") and heard[2] == "Ann false")
	local gus = c.visit(7, "Gus", { passes = { 21 } })
	world:run(1)
	check("who comes with a pass has it", c.passes.owns(gus, "vip") and not string.find(tostring(world:saved(7) and world:saved(7).passes), "vip", 1, true))
	world.shopDown = true
	world:run(62)
	check("when nobody answers, the last answer stays", c.passes.owns(gus, "vip"))
	world.shopDown = nil
	c:close()

	-- Studio: goods without a window
	local studio = shop(world, { studio = true })
	local tester = studio.visit(1, "Ann")
	studio.shop.ask(tester, "later")
	world:run(1)
	check("in Studio a product without an id is handed out for a test", studio.coins(tester) == 1 and #studio.prompts == 0 and studio.after[1] == "Ann:later:nil:nil")
	studio:die()

	-- stories: receipts, failing stores and dying servers in random order
	math.randomseed(5)
	local bad, unanswered = 0, 0
	for _ = 1, if planted then 15 else 60 do
		local w = Lab.world({ frame = 1 / 15, delay = 0.05 })
		w.fault = function(request)
			if request.what ~= "update" or w.calm then return nil end
			local dice = math.random()
			return if dice < 0.12 then "fails" elseif dice < 0.2 then "stored, says failed" elseif dice < 0.24 then "dies before" elseif dice < 0.28 then "dies after" else nil
		end
		local paid = 0
		for _ = 1, 6 do
			local server = shop(w)
			local player = server:join(1, "Ann", { buys = true })
			for _ = 1, 3 do
				w:run(1 + math.random() * 4)
				if not server.dead and paid < 5 and math.random() < 0.6 then
					paid += 1
					server:pay(player, 11, `s{paid}`)
				end
			end
			if math.random() < 0.5 then server:leave(player) w:run(1) end
			server:die()
			if w.cloud.Players and w.cloud.Players.User_1 then w.cloud.Players.User_1.MetaData.LastUpdate = 0 end -- the lock is old by now
		end
		w.calm = true
		local last = shop(w)
		local player = last:join(1, "Ann")
		w:run(8)
		if last.coins(player) ~= paid * 100 then bad += 1 end
		if #w.receipts > 0 then unanswered += 1 end
		last:die()
	end
	check(`stories with failing stores and dying servers: {bad} wrong wallets, {unanswered} without an answer`, bad == 0 and unanswered == 0)
end, {
	{ "the receipt number is never read", "Purchases", "if find(data, buy.id) then\n\t\t\treturn true\n\t\tend", "" },
	{ "yes before the save", "Purchases", "return find(saved, buy.id) ~= nil", "return true" },
	{ "a failed save counts as a save", "PlayerData", "\treturn test(profile.LastSavedData)", "\treturn true" },
	{ "the memory is believed", "PlayerData", "while not test(profile.LastSavedData)", "while not test(profile.Data)" },
	{ "selling goes on while saving fails", "Purchases", "elseif not PlayerData.healthy() then", "elseif false then" },
	{ "an unknown policy allows chance for money", "Policy", "\t\treturn false\n\telseif offer", "\t\treturn true\n\telseif offer" },
	{ "nobody asks the policy before an egg", "Loot", 'elseif set.paid and not Policy.may(player, "paidChance") then', "elseif false then" },
	{ "nobody asks the policy before the window", "Purchases", 'elseif product.chance and not Policy.may(player, "paidChance") then', "elseif false then" },
	{ "luck changes the roll, not the shown chances", "Chances", "weight = entry.weight * (if entry.rare then math.max(1, state.luck or 1) else 1)", "weight = entry.weight" },
	{ "the promise comes one try too late", "Chances", "(state.tries or 0) + 1 >= all.sure", "(state.tries or 0) >= all.sure" },
	{ "a gift is given for every letter", "Purchases", 'if find(data, letter.id) then\n\t\t\treturn true -- the letter was sent twice\n\t\telseif', "if" },
	{ "a refund is taken again and again", "Purchases", "if note and not note.back then", "if note then" },
	{ "a pass counts for ever", "Passes", "if mine and has ~= (mine[name] == true) then", "if mine and has and not mine[name] then" },
	{ "minus amounts are paid out", "Wallet", "amount % 1 == 0 and amount >= 0", "true" },
	{ "a wallet has no limit", "Wallet", "math.min(most[field], before + amount)", "before + amount" },
	{ "a full bag loses the price", "Loot", "elseif set.give(data, entry.id) == false then", "elseif set.give(data, entry.id) == nil then" },
	{ "unknown products are confirmed", "Purchases", "\tif not name then\n", "\tif not name then return Enum.ReceiptDecision.Processed\n" },
})
