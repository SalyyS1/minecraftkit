--!nonstrict
-- Trades: whatever store or server fails, every thing exists exactly once afterwards; and nobody agrees to what he did not see.
local Lab = require("./lab")
local KIT = "@game/ServerScriptService/Kit/"
local TEMPLATE = { coins = 0, items = {}, trade = false, pity = {} }
local KINDS = { apple = { name = "Apple", stack = 10 }, sword = { name = "Sword" }, crown = { name = "Crown", trade = false } }

local function fixed(id, items, coins)
	return { Data = { coins = coins or 0, items = items, trade = false, _version = 1 }, MetaData = { ProfileCreateTime = 1, SessionLoadCount = 3, MetaTags = {} }, GlobalUpdates = { 0, {} } }
end

local function start(world, how)
	local server = world:server(how)
	local PlayerData = server.require(KIT .. "PlayerData")
	server.data = PlayerData
	server.swap = server.require(KIT .. "Envelopes")
	server.bag = server.require(KIT .. "Inventory")
	server.bag.start(KINDS, { room = 5 })
	return server
end

-- One swap of a sword against a gem and ten coins. The first server gets faults at its first writes and dies in the end.
local function swap(plan, bFirst, planted)
	local world = Lab.world({ frame = 1 / 15, delay = 0.05 })
	world.cloud.Players = { User_1 = fixed(1, { ["i-sword"] = { kind = "sword", level = 7 }, apple = 4 }), User_2 = fixed(2, { ["i-gem"] = { kind = "gem" } }, 10) }
	local one = start(world)
	one.swap.start()
	one.data.start({ store = "Players", template = TEMPLATE })
	local a, b = one:join(1, "Ann"), one:join(2, "Bob")
	one:go(function() one.data.readyAsync(a) one.data.readyAsync(b) end)
	local count = 0
	world.fault = function(request)
		if request.server ~= one then
			return nil
		end
		count += 1
		return if plan.key and request.key == plan.key then "fails" else plan[count]
	end
	local answer
	one.task.spawn(function()
		answer = one.swap.swapAsync(a, b, { things = { ["i-sword"] = 1, apple = 3 }, money = {} }, { things = { ["i-gem"] = 1 }, money = { coins = 10 } })
	end)
	local stop = world.clock.now + 50
	while not answer and not one.dead and world.clock.now < stop do
		world.clock:step()
	end
	if not one.dead and count % 2 == 0 then
		one:leave(a) one:leave(b)
		world:run(1.5)
	end
	one:die()
	world.fault = nil
	for _, key in { "User_1", "User_2" } do world.cloud.Players[key].MetaData.LastUpdate = 0 end -- the lock ran out
	local two = start(world)
	two.swap.start()
	two.data.start({ store = "Players", template = TEMPLATE })
	for _, id in if bFirst then { 2, 1 } else { 1, 2 } do
		local player = two:join(id, "P" .. id)
		two:go(function() two.data.readyAsync(player) end)
		world:run(0.6)
		two:leave(player)
		world:run(0.4)
	end
	two:die()
	local A, B = world.cloud.Players.User_1.Data, world.cloud.Players.User_2.Data
	local function has(data, key) return if data.items[key] then 1 else 0 end
	local swords, gems = has(A, "i-sword") + has(B, "i-sword"), has(A, "i-gem") + has(B, "i-gem")
	local apples, coins = (A.items.apple or 0) + (B.items.apple or 0), A.coins + B.coins
	local state = if A.trade or B.trade then "stuck" elseif swords > 1 or gems > 1 or apples > 4 or coins > 10 then "doubled" elseif swords < 1 or gems < 1 or apples < 4 or coins < 10 then "lost" else "whole"
	local traded = has(B, "i-sword") == 1
	if state == "whole" and traded ~= (has(A, "i-gem") == 1) then state = "half" end
	if state == "whole" and traded and (A.coins ~= 10 or A.items.apple ~= 1 or B.items["i-sword"].level ~= 7) then state = "wrong" end
	return state, traded, answer
end

local MODES = { "fails", "stored, says failed", "dies before", "dies after" }
local function plans(planted)
	local list, last = { {}, { key = "User_1" }, { key = "User_2" } }, if planted then 5 else 7
	for i = 1, last do for _, mode in MODES do table.insert(list, { [i] = mode }) end end
	for i = 1, last do for k = i + 1, last do for _, first in { "fails", "stored, says failed" } do for _, second in MODES do table.insert(list, { [i] = first, [k] = second }) end end end end
	math.randomseed(9)
	for _ = 1, if planted then 0 else 40 do -- three faults anywhere, one of them deadly in half of the cases
		table.insert(list, { [math.random(1, 3)] = "fails", [math.random(4, 6)] = MODES[math.random(1, 2)], [math.random(7, 10)] = MODES[math.random(1, 4)] })
	end
	return list
end

Lab.suite("trade", function(check, planted)
	-- 1. faults
	local seen, swapped, count = {}, 0, 0
	for index, plan in if planted and planted[2] ~= "Envelopes" then { {} } else plans(planted) do
		count += 1
		local state, traded = swap(plan, index % 2 == 0)
		seen[state] = (seen[state] or 0) + 1
		if traded then swapped += 1 end
		if planted and state ~= "whole" then break end
	end
	local words = {}
	for state, number in seen do table.insert(words, `{state} {number}`) end
	check(`{count} trades with no fault, up to three, or a save that never works: {table.concat(words, ", ")}; {swapped} went through`, seen.whole == count and swapped > count * 0.5)
	local state, traded, answer = swap({}, false)
	check("without a fault the trade is done", state == "whole" and traded and answer == "done")

	-- 2. the store is silent for a while
	local world = Lab.world({ frame = 1 / 15, delay = 0.05 })
	world.cloud.Players = { User_1 = fixed(1, { ["i-sword"] = { kind = "sword" } }), User_2 = fixed(2, { apple = 2 }) }
	local s = start(world)
	s.swap.start()
	s.data.start({ store = "Players", template = TEMPLATE })
	local ann, bob = s:join(1, "Ann"), s:join(2, "Bob")
	s:go(function() s.data.readyAsync(ann) s.data.readyAsync(bob) end)
	world.fault = function(request) return if request.store == "Trades" then "fails" else nil end
	answer = s:go(function() return s.swap.swapAsync(ann, bob, { things = { ["i-sword"] = 1 }, money = {} }, { things = { apple = 2 }, money = {} }) end)
	check("without an answer nobody gets anything yet", answer == "later" and s.data.get(ann).items["i-sword"] == nil and s.data.get(ann).trade.id ~= nil)
	check("and nobody can start another trade", s:go(function() return s.swap.swapAsync(ann, bob, { things = {}, money = {} }, { things = {}, money = {} }) end) == "void")
	world.fault = nil
	world:run(45)
	check("later it is settled the same way for both", s.data.get(ann).trade == false and s.data.get(bob).trade == false and s.data.get(ann).items["i-sword"] ~= nil and s.data.get(bob).items.apple == 2)
	check("what is not there cannot be given", s:go(function() return s.swap.swapAsync(ann, bob, { things = { apple = 5 }, money = {} }, { things = {}, money = {} }) end) == "void" and s:go(function() return s.swap.swapAsync(ann, bob, { things = {}, money = { coins = -5 } }, { things = {}, money = {} }) end) == "void")
	-- the same id in both bags
	s.data.update(bob, function(data) data.items["i-sword"] = { kind = "sword", level = 1 } end)
	answer = s:go(function() return s.swap.swapAsync(ann, bob, { things = { ["i-sword"] = 1 }, money = {} }, { things = {}, money = {} }) end)
	local swords = 0
	for key, thing in s.data.get(bob).items do if type(thing) == "table" then swords += 1 end end
	check("two things with the same id both survive", answer == "done" and swords == 2)
	s.data.update(bob, function(data) for _, thing in data.items do if type(thing) == "table" then thing.level = 9 end end end)
	check("a traded thing can be changed afterwards", s.data.get(bob).items["i-sword"].level == 9)
	s:die()

	-- 3. the talk, with random steps
	local Offers = s.require("@game/ReplicatedStorage/Kit/Offers")
	math.randomseed(3)
	local cheated, closed = 0, 0
	for _ = 1, if planted then 300 else 3000 do
		local now, talk = 0, Offers.new(0)
		local sawAt = { 1, 1 } -- the version each player looked at when he pressed
		local agreedTo = { 0, 0 }
		for _ = 1, 30 do
			now += math.random() * 3
			local side = math.random(1, 2)
			local dice = math.random()
			if dice < 0.3 then
				Offers.change(talk, side, { things = { apple = math.random(1, 5) }, money = {} }, now)
			elseif dice < 0.85 then
				local version = if math.random() < 0.3 then talk.version - 1 else talk.version
				if Offers.accept(talk, side, version, now) then agreedTo[side] = version end
			elseif dice < 0.9 then
				Offers.think(talk, side)
			end
			if Offers.closed(talk, now) then
				closed += 1
				if agreedTo[1] ~= talk.version or agreedTo[2] ~= talk.version then cheated += 1 end
				break
			end
		end
	end
	check(`{closed} random talks closed, {cheated} on an offer somebody did not see`, closed > 20 and cheated == 0)

	-- 4. the whole way, with messages of two devices
	world = Lab.world({ frame = 1 / 15, delay = 0.05 })
	world.cloud.Players = { User_1 = fixed(1, { ["i-sword"] = { kind = "sword", level = 3 }, ["i-crown"] = { kind = "crown" } }, 50), User_2 = fixed(2, { apple = 25 }, 5), User_3 = fixed(3, { apple = 1 }) }
	s = start(world)
	local Net = s.require("@game/ReplicatedStorage/Kit/Net")
	local Messages = Net.define({
		tradeInvite = { from = "client", rate = 0.5, args = { Net.object("Player") } },
		tradeOffer = { from = "client", rate = 5, args = { Net.list(Net.id(40), 20), Net.list(Net.whole(1, 1_000_000), 20), Net.whole(0, 1e12) } },
		tradeAccept = { from = "client", rate = 3, args = { Net.whole(1, 1e9), Net.flag() } },
		tradeCancel = { from = "client", rate = 3 },
		tradeState = { from = "server", args = { Net.any() } },
	})
	s.require(KIT .. "Policy").start()
	s.require(KIT .. "Trade").start({ messages = Messages, money = "coins", most = 60 })
	s.data.start({ store = "Players", template = TEMPLATE })
	ann, bob = s:join(1, "Ann"), s:join(2, "Bob")
	local cem = s:join(3, "Cem", { policy = { IsPaidItemTradingAllowed = false } })
	world:run(1)
	local function last(player) local list = s:got(player, "tradeState") return list[#list] and list[#list][1] end
	s:hear(ann, "tradeInvite", cem)
	world:run(0.3)
	check("no trade with somebody who may not trade", last(ann).note == "Cem cannot trade right now." and last(cem) == nil)
	world:run(3)
	s:hear(ann, "tradeInvite", bob)
	world:run(0.3)
	check("an invitation arrives", last(bob).invitedBy == ann)
	s:hear(bob, "tradeInvite", ann)
	world:run(0.3)
	check("inviting back opens the window for both", last(ann).with == bob and last(bob).with == ann)
	s:hear(ann, "tradeOffer", { "i-sword", "i-crown" }, { 1, 1 }, 0)
	world:run(0.3)
	check("what may not be traded is refused", last(ann).note == "This cannot be traded.")
	s:hear(ann, "tradeOffer", { "i-gem" }, { 1 }, 0)
	world:run(0.3)
	check("what somebody does not own is refused", last(ann).note == "This is not in your bag.")
	s:hear(ann, "tradeOffer", { "i-sword" }, { 1 }, 20)
	s:hear(bob, "tradeOffer", { "apple" }, { 12 }, 0)
	world:run(0.3)
	check("both see both offers, with the values of the thing", last(bob).theirs.things[1].thing.level == 3 and last(bob).theirs.money == 20 and last(ann).theirs.things[1].amount == 12)
	local version = last(ann).version
	s:hear(ann, "tradeAccept", version, true)
	world:run(0.3)
	check("nobody can agree in the first seconds", last(ann).myYes == false)
	world:run(3)
	s:hear(ann, "tradeAccept", version, true)
	world:run(0.3)
	s:hear(bob, "tradeOffer", { "apple" }, { 1 }, 0) -- the swindle: less apples at the last moment
	s:hear(bob, "tradeAccept", version, true)
	world:run(8)
	check("a change clears both, and an old version does not count", last(ann).myYes == false and s.data.get(ann).items["i-sword"] ~= nil)
	version = last(ann).version
	s:hear(ann, "tradeAccept", version, true) s:hear(bob, "tradeAccept", version, true)
	world:run(2)
	check("then there is a countdown", last(ann).closesAt ~= nil and s.data.get(ann).items["i-sword"] ~= nil)
	s:hear(ann, "tradeAccept", version, false)
	world:run(8)
	check("a yes can be taken back, and the clock stops", last(bob).theirYes == false and last(bob).myYes == true and last(ann).closesAt == nil and s.data.get(ann).items["i-sword"] ~= nil)
	s:hear(ann, "tradeAccept", version, true)
	world:run(1)
	s:hear(bob, "tradeOffer", { "apple" }, { 12 }, 0)
	world:run(6)
	check("a change stops the countdown", s.data.get(ann).items["i-sword"] ~= nil)
	version = last(ann).version
	s:hear(ann, "tradeAccept", version, true) s:hear(bob, "tradeAccept", version, true)
	world:run(10)
	check("both agreed: swapped", s.data.get(bob).items["i-sword"].level == 3 and s.data.get(ann).items.apple == 12 and s.data.get(bob).items.apple == 13 and s.data.get(bob).coins == 25 and s.data.get(ann).coins == 30)
	check("the window closes and the save remembers it", last(ann).over == "Done!" and #s.data.get(ann)._trades == 1)
	world:run(12)
	s:hear(ann, "tradeInvite", bob) s:hear(bob, "tradeInvite", ann)
	world:run(0.5)
	s:hear(bob, "tradeOffer", { "i-sword" }, { 1 }, 0) s:hear(ann, "tradeOffer", { "apple" }, { 1 }, 0)
	s.data.update(ann, function(data) data.items.apple = 50 end) -- the bag of Ann is full: 5 places
	world:run(4)
	version = last(ann).version
	s:hear(ann, "tradeAccept", version, true) s:hear(bob, "tradeAccept", version, true)
	world:run(8)
	check("without room there is no trade", string.find(tostring(last(ann).over), "no room", 1, true) ~= nil and s.data.get(bob).items["i-sword"] ~= nil)
	world:run(12)
	s:hear(ann, "tradeInvite", bob) s:hear(bob, "tradeInvite", ann)
	world:run(0.5)
	s:leave(ann)
	world:run(0.5)
	check("when one leaves, the other is told", last(bob).over == "Ann left.")
	world:run(12)
	ann = s:join(1, "Ann")
	world:run(1)
	s:hear(ann, "tradeInvite", bob) s:hear(bob, "tradeInvite", ann)
	world:run(70)
	check("a sleeping table is closed", string.find(tostring(last(bob).over), "nothing happened", 1, true) ~= nil)
	check("no error on the way", s:loud("error") == "")
	s:die()
end, {
	{ "both saves are changed in memory and then stored", "Envelopes", 'local answer = decideAsync(id, if okA and okB then "done" else "void")', 'local answer: Answer? = "done"' },
	{ "the envelopes are not proven to be stored", "Envelopes", 'if okA and okB then "done" else "void"', '"done"' },
	{ "whoever opens an envelope decides for himself", "Envelopes", 'local answer = decideAsync(envelope.id, "void")', 'local answer: Answer? = "void"' },
	{ "the last answer counts, not the first", "Envelopes", "return old or want", "return want" },
	{ "an unclear answer is guessed", "Envelopes", "\treturn nil\nend\n\n-- What the offer means", "\treturn want\nend\n\n-- What the offer means" },
	{ "minus amounts are swapped", "Envelopes", "amount % 1 ~= 0 or amount < 0 or", "" },
	{ "one of two equal ids is lost", "Envelopes", "while data.items[place] ~= nil do", "while false do" },
	{ "agreeing does not name the version", "Offers", "if version ~= talk.version then", "if false then" },
	{ "a change leaves the agreement of the other", "Offers", "talk.agreed = { false, false }\n\ttalk.closesAt = nil", "" },
	{ "nobody asks the policy", "Trade", 'elseif settings.paid ~= false and not Policy.may(player, "trade") then', "elseif false then" },
	{ "nobody looks for room", "Trade", "elseif noRoom(player, talk.offers[side], talk.offers[3 - side]) then", "elseif false then" },
	{ "things that are bound to a player are traded", "Trade", "elseif not kind or kind.trade == false then", "elseif false then" },
})
