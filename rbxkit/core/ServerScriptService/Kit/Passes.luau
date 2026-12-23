--!strict
-- @part passes | who owns which game pass right now, never saved, because trials end and purchases are refunded | needs log
--
--	Passes.start({ vip = { id = 444 }, doubleCoins = { id = 0 } })         -- ids from Creator Hub; 0 = not made yet
--	if Passes.owns(player, "vip") then ... end                             -- ask every time it matters
--	Passes.onChanged("vip", function(player, owns) end)                    -- at joining, after buying, when it ends
--	local ok, say = Passes.ask(player, "vip")                              -- opens the window of Roblox
--
-- Give what a pass brings while the player is here (speed, a door, a colour). Do not write it into his save: a free trial
-- looks exactly like a purchase and is over tomorrow. Coins and things to keep are products, see Purchases.
-- In Studio `Passes.start(list, { "vip" })` lets every tester own the named passes.
local MarketplaceService = game:GetService("MarketplaceService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Log = require("./Log")

local Passes = {}
local list: { [string]: { id: number } } = {}
local testers: { string } = {}
local owned: { [Player]: { [string]: boolean } } = {}
local calls: { { name: string, call: (player: Player, owns: boolean) -> () } } = {}

local function set(player: Player, name: string, has: boolean)
	local mine = owned[player]
	if mine and has ~= (mine[name] == true) then
		mine[name] = has
		for _, entry in calls do
			if entry.name == name then
				task.spawn(entry.call, player, has)
			end
		end
	end
end

-- All passes together: the engine makes one request out of them and keeps the answers for a while itself.
local function look(player: Player)
	for name, pass in list do
		if RunService:IsStudio() and table.find(testers, name) then
			set(player, name, true)
		elseif pass.id ~= 0 then
			task.spawn(function()
				local ok, has = pcall(function()
					return MarketplaceService:UserOwnsGamePassAsync(player.UserId, pass.id)
				end)
				if ok then
					set(player, name, has)
				else
					Log.warn("Passes", `could not ask for "{name}": {has}`) -- the last answer stays
				end
			end)
		end
	end
end

function Passes.owns(player: Player, name: string): boolean
	if not list[name] then
		error(`there is no pass "{name}"`, 2)
	end
	return owned[player] ~= nil and owned[player][name] == true
end

function Passes.ask(player: Player, name: string): (boolean, string?)
	local pass = list[name]
	if not pass or pass.id == 0 then
		return false, "This is not for sale yet."
	elseif Passes.owns(player, name) then
		return false, "You have this already."
	end
	MarketplaceService:PromptGamePassPurchase(player, pass.id)
	return true, nil
end

function Passes.onChanged(name: string, call: (player: Player, owns: boolean) -> ())
	table.insert(calls, { name = name, call = call })
	for player, mine in owned do
		if mine[name] then
			task.spawn(call, player, true)
		end
	end
end

function Passes.start(passes: any, ownedInStudio: { string }?)
	list, testers = passes, ownedInStudio or {}
	local function join(player: Player)
		owned[player] = {}
		look(player)
	end
	Players.PlayerAdded:Connect(join)
	Players.PlayerRemoving:Connect(function(player)
		owned[player] = nil
	end)
	for _, player in Players:GetPlayers() do
		join(player)
	end
	MarketplaceService.PromptGamePassPurchaseFinished:Connect(function(player: any, _, bought)
		if bought then
			look(player) -- the window says "yes" for a trial as well, so the platform is asked
		end
	end)
	task.spawn(function()
		while true do
			task.wait(60) -- nobody tells us when a trial ends
			for player in table.clone(owned) do
				look(player)
			end
		end
	end)
end

return Passes
