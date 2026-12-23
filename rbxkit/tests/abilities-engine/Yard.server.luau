-- The server of the test: a road with walkers, one tower with a strap, water at the edge, and the four deeds.
local function part(name, size, at, parent) local p = Instance.new("Part") p.Name, p.Size, p.CFrame, p.Anchored, p.Parent = name, size, CFrame.new(at), true, parent or workspace return p end
part("Ground", Vector3.new(120, 2, 120), Vector3.new(0, -1, 0))
local at = Instance.new("SpawnLocation") at.Size, at.CFrame, at.Anchored, at.Parent = Vector3.new(8, 0.4, 8), CFrame.new(0, 0.2, 30), true, workspace
local tower = Instance.new("Model") tower.Name = "Tower"
part("Foot", Vector3.new(4, 1, 4), Vector3.new(0, 0.5, 16), tower) part("Wall", Vector3.new(3.4, 7, 3.4), Vector3.new(0, 4.5, 16), tower) part("Roof", Vector3.new(4.4, 1, 4.4), Vector3.new(0, 8.5, 16), tower)
tower:SetAttribute("Kind", "nail") tower:AddTag("Carry") tower.Parent = workspace
local Kit = game.ServerScriptService.Kit
local Abilities, Carry, Combat, Damage, Waves = require(Kit.Abilities), require(Kit.Carry), require(Kit.Combat), require(Kit.Damage), require(Kit.Waves)
local Net, Path = require("@game/ReplicatedStorage/Kit/Net"), require("@game/ReplicatedStorage/Kit/Path")
local cards = require("@game/ReplicatedStorage/Cards")
local Messages = Net.define({ strike = { from = "client", rate = 6 } })
local WALKERS = { potling = { life = 30, speed = 5, size = Vector3.new(2, 3, 2) } }
Damage.start({ protect = 0 })
local road = Path.new({ Vector3.new(-50, 0, 0), Vector3.new(50, 0, 0) })
Waves.start(WALKERS, { ways = { road = road }, waves = { { { kind = "potling", count = 1, every = 1 } } }, pause = 1e6 })
Combat.start({ messages = Messages, weapons = { stick = { every = 0.6, damage = 5, box = Vector3.new(6, 6, 8), delay = 0.5 } } })
Carry.start({ things = { nail = { foot = 2, pace = 0.75 } }, rules = { ways = { road }, beside = 5, land = { x = 0, z = 0, wide = 116, deep = 116 } }, put = function(thing, _, how) workspace:SetAttribute("Put", `{how} {math.round(thing.good.X)} {math.round(thing.good.Z)}`) end })
Abilities.start({ cards = cards, enemies = { Waves }, deeds = {
	lift = { may = function(player) return Carry.nearest(player) ~= nil, "There is nothing to lift here." end, go = function(player) Carry.lift(player) end },
	put = { may = function(player) return Carry.room(player) end, go = function(player) Carry.put(player) end },
	slam = {
		may = function(player) if not Carry.holds(player) then return false, "You carry nothing." end return Carry.room(player) end,
		go = function(player, event)
			local ok, _, thing = Carry.put(player)
			if ok then Carry.busy(thing, event.card.cost[1].seconds) for _, one in event.hits do Waves.push(one.id, event.card.does[2].studs) Waves.pace(one.id, 0, event.card.does[1].seconds) end end
			workspace:SetAttribute("Slams", (workspace:GetAttribute("Slams") or 0) + 1) workspace:SetAttribute("Hits", #event.hits)
		end,
	},
	kick = {},
} })
workspace:GetAttributeChangedSignal("Ask"):Connect(function() end)
local Bell = Instance.new("RemoteEvent") Bell.Name, Bell.Parent = "Bell", game.ReplicatedStorage
Bell.OnServerEvent:Connect(function(player, what)
	if what == "guest" then local one = Waves.add("potling", "road") Waves.push(one.id, -46) task.delay(0.4, function() Waves.pace(one.id, 0, 60) end)
	elseif what == "kick" then for _, one in Waves.all() do Abilities.foe(one, "kick") return end
	elseif what == "stick" then Combat.hold(player, "stick")
	elseif what == "cheat" then tower = workspace:FindFirstChild("Tower") end
end)
workspace:SetAttribute("Ready", true)
