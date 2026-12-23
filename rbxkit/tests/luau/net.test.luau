--!nonstrict
-- Messages: what fits arrives, everything else does not, and nobody can flood the server.
local Lab = require("./lab")
local Forge = require("./lab/forge")
local roblox = require("@lune/roblox")
local Vector3 = roblox.Vector3
local NET = "@game/ReplicatedStorage/Kit/Net"

Lab.suite("net", function(check)
	local world = Lab.world()
	local server = world:server()
	local Net = server.require(NET)
	local LIST = {
		buy = { from = "client", rate = 4, args = { Net.id(24), Net.whole(1, 99) } },
		all = {
			from = "client",
			rate = 100000,
			args = {
				Net.text(10), Net.number(-1, 1), Net.flag(), Net.oneOf("red", "blue", 3), Net.list(Net.whole(1, 5), 4),
				Net.bytes(16), Net.vector(500), Net.direction(), Net.object("BasePart"), Net.either(Net.flag(), Net.number(0, 1)), Net.optional(Net.id(4)),
			},
		},
		aim = { from = "client", rate = 20, burst = 30, unreliable = true, args = { Net.direction() } },
		price = { from = "client", rate = 2, answer = true, args = { Net.id(24) } },
		rare = { from = "client", rate = 0.2 },
		notice = { from = "server", args = { Net.text(80) } },
		picture = { from = "server", unreliable = true, args = { Net.bytes(4000) } },
	}
	local Messages = Net.define(LIST)
	local Workspace = server:service("Workspace")
	local function sample(class: string)
		local made = server.game:GetService("ReplicatedStorage"):FindFirstChild("sample" .. class)
		if not made then
			local Things = require("./lab/things")
			made = Things.new(server, if class == "Sound" then "Sound" else "Part")
			made.Name = "sample" .. class
			made.Parent = if class == "gone" then nil else server.game:GetService("ReplicatedStorage")
		end
		return made
	end
	local ann, bob = server:join(1, "Ann"), server:join(2, "Bob", { place = Vector3.new(100, 3, 0) })
	local got = {}
	Messages.buy:listen(function(player, item, amount)
		table.insert(got, `{player.Name}:{item}:{amount}`)
	end)
	local reached = 0
	Messages.all:listen(function()
		reached += 1
	end)
	Messages.price:listen(function(_, id)
		return if id == "apple" then 7 else error("no such thing")
	end)
	local aims, rare = 0, 0
	Messages.aim:listen(function() aims += 1 end)
	Messages.rare:listen(function() rare += 1 end)

	server:hear(ann, "buy", "sword", 1)
	world:run(0.1)
	check("a good message arrives", got[1] == "Ann:sword:1")

	-- every message of the list, forged from its own description
	local forged, passed = 0, 0
	for _, message in Net.describe() do
		if message.from == "client" and #message.args > 0 and not message.answer then
			local before = #got + reached + aims
			local wrong, good = Forge.wrong(message, sample)
			for _, values in wrong do
				server:hear(bob, message.name, table.unpack(values, 1, values.n))
				forged += 1
				world:run(0.3)
			end
			passed += #got + reached + aims - before
			world:run(2)
			before = #got + reached + aims
			server:hear(bob, message.name, table.unpack(good, 1, good.n))
			world:run(0.1)
			check(`the honest twin of {message.name} arrives`, #got + reached + aims == before + 1)
		end
	end
	check(`{forged} forged messages of 3 kinds, none arrives`, forged > 100 and passed == 0)
	check("dropped messages are counted", (Net.dropped().all["wrong values"] or 0) > 80)
	check("the owner reads who and why", string.find(server:loud("warn"), "all was dropped, wrong values: Bob: value 1 must be a text of up to 10 bytes", 1, true) ~= nil)

	world:run(3)
	local before = #got
	for _ = 1, 30 do
		server:hear(ann, "buy", "apple", 2)
	end
	world:run(0.05)
	check("a flood stops at the limit", #got == before + 4)
	server:hear(bob, "buy", "apple", 2)
	world:run(0.05)
	check("the limit counts for each player alone", #got == before + 5)
	world:run(0.5)
	server:hear(ann, "buy", "pear", 1)
	world:run(0.05)
	check("after a pause the player may send again", got[#got] == "Ann:pear:1")
	local start = #got
	for _ = 1, 100 do -- ten seconds, ten a second
		server:hear(ann, "buy", "apple", 1)
		world:run(0.1)
	end
	check("over ten seconds about 4 a second pass", #got - start >= 38 and #got - start <= 45)
	for _ = 1, 40 do
		server:hear(ann, "rare")
	end
	world:run(6)
	server:hear(ann, "rare")
	world:run(0.1)
	check("a limit below one per second still lets one through", rare == 2)

	-- questions
	local answer
	server.task.spawn(function() answer = server:hear(ann, "price", "apple") end)
	check("the server answers", answer == 7)
	local a, b = server:hear(bob, "price", "apple"), server:hear(bob, "price", "apple")
	check("too many questions get nothing", a == 7 and b == 7 and server:hear(bob, "price", "apple") == nil)
	check("the server can never ask a player", not pcall(Net.define, { bad = { from = "server", answer = true } }, "Other"))
	check("a player's message must say what it carries", not pcall(Net.define, { free = { from = "client", args = { Net.any() } } }, "Free"))
	check("a name twice is an error", not pcall(Net.define, { buy = { from = "client" } }, "Again"))
	local ok, problem = pcall(function() return Messages.bye end)
	check("a wrong name is told at once", not ok and string.find(tostring(problem), 'no message "bye"', 1, true) ~= nil)
	check("the server cannot send what players send", not pcall(function() Messages.buy:send(ann, "apple", 1) end))
	check("the server cannot listen to itself", not pcall(function() Messages.notice:listen(print) end))

	-- to players
	server.sent = {}
	Messages.notice:send(ann, "hello")
	Messages.notice:sendAll("all")
	Messages.notice:sendNear(Vector3.new(0, 3, 0), 20, "boom")
	check("send reaches one, sendAll everybody, sendNear only who is near", #server:got(ann, "notice") == 3 and #server:got(bob, "notice") == 1)
	server.sent = {}
	Messages.picture:sendAll(buffer.create(2000))
	check("an unreliable message that is too big is not sent and told", #server.sent == 0 and Net.dropped().picture["too big"] == 1)
	Messages.picture:sendAll(buffer.create(700))
	check("one that fits is sent", #server.sent == 2)

	-- the device of a player, with the same list
	local phone = server:device(ann)
	local PhoneNet = phone.require(NET)
	local OnPhone
	server.task.spawn(function() end)
	phone.task.spawn(function() OnPhone = PhoneNet.define(LIST) end)
	world:run(0.1)
	check("both sides know the same list", OnPhone ~= nil)
	local heard
	OnPhone.notice:listen(function(text) heard = text end)
	Messages.notice:send(ann, "to the phone")
	world:run(0.2)
	check("a message reaches the device", heard == "to the phone")
	world:run(2)
	start = #got
	OnPhone.buy:send("rope", 2)
	world:run(0.2)
	check("a message of the device reaches the server", got[#got] == "Ann:rope:2")
	OnPhone.buy:send("rope", 0)
	world:run(0.2)
	check("a wrong call on the device is told there", #got == start + 1 and string.find(server:loud("warn"), "buy was sent with wrong values: value 2 must be a whole number from 1 to 99", 1, true) ~= nil)
	local said
	phone.task.spawn(function() said = table.pack(OnPhone.price:askAsync("apple")) end)
	world:run(1)
	check("a question of the device is answered", said and said[1] == true and said[2] == 7)
	said = nil
	phone.task.spawn(function() said = table.pack(OnPhone.price:askAsync("stone")) end)
	world:run(35)
	check("a question the server fails on ends after 30 seconds", said and said[1] == false)

	-- leaving
	server:leave(bob)
	start = #got
	server:hear(bob, "buy", "apple", 1)
	world:run(0.1)
	check("a late message of somebody who left is ignored", #got == start)
	local words = {}
	for _, message in Net.describe() do table.insert(words, message.say) end
	check("the list can be read aloud", string.find(table.concat(words, "\n"), "buy: from a player, at most 4 a second: an id of 1 to 24 letters, digits, _ or -; a whole number from 1 to 99", 1, true) ~= nil)
end, {
	{ "fractions pass as whole numbers", "Checks", "real(value) and value % 1 == 0 and", "real(value) and" },
	{ "not a number passes", "Checks", 'value < math.huge and value > -math.huge', 'not (value >= math.huge or value <= -math.huge)' },
	{ "a number may lie outside", "Checks", "value % 1 == 0 and value >= low and value <= high", "value % 1 == 0 and value >= low" },
	{ "broken text passes", "Checks", "#value <= most and utf8.len(value) ~= nil", "#value <= most" },
	{ "lists may have gaps and names", "Checks", "key ~= count or count > most", "count > most" },
	{ "lists have no end", "Checks", "count > most or", "" },
	{ "a direction without length passes", "Checks", "real(length) and math.abs(length - 1) < 0.01", "true" },
	{ "an object that is gone passes", "Checks", "object:IsA(class) and object:IsDescendantOf(game)", "object:IsA(class)" },
	{ "too many values pass", "Net", "if count > #checks then", "if false then" },
	{ "the limit is for all players together", "Net", "local mine = budgets[player] or {}\n\tbudgets[player] = mine", "local mine = budgets[1 :: any] or {}\n\tbudgets[1 :: any] = mine" },
	{ "nobody counts the messages", "Net", "bucket.left -= 1", "" },
	{ "the limit never recovers", "Net", "bucket.left + (os.clock() - bucket.at) * rate", "bucket.left" },
	{ "who has left may still send", "Net", "player.Parent ~= Players", "false" },
	{ "sendNear reaches everybody", "Net", ".Magnitude <= radius", ".Magnitude >= 0" },
	{ "questions wait for ever", "Net", "task.delay(PATIENCE, finish, false)", "" },
})
