--!strict
-- @part roles | who becomes the hunter, the traitor, the captain: fair by waiting, secret where it must be | needs playerdata
--
--	Roles.start({ message = Messages.role })         -- role = { from = "server", args = { Net.id(24), Net.list(Net.object("Player"), 20) } }
--	local roles = Roles.deal(round.players, { { id = "hunter", per = 6 } }, "runner")
--	                                                  -- one hunter for every 6 players begun, at least one; the rest runs
--	Roles.of(player)                                  -- "hunter"; only the server may ask
--	Roles.tell(player, "traitor", otherTraitors)      -- to this player alone, with those he may know
--
-- Everybody who did not get a special role has a waiting number that grows; the highest is next, equal ones are mixed. The
-- number is saved, or leaving and joining again would be a trick. Never write a secret role into an attribute, a tag, a team
-- or the name of an object: every device reads those. The template needs `waited = 0`.
local Players = game:GetService("Players")
local PlayerData = require("./PlayerData")

export type Special = { id: string, count: number?, per: number? }

local Roles = {}
local roles: { [Player]: string } = {}
local message: any = nil
local random = Random.new()

-- Pure: chooses `count` members with the highest waiting numbers, equal ones by lot.
function Roles.choose(entries: { { who: any, waited: number } }, count: number, dice: () -> number): { any }
	local list = {}
	for _, entry in entries do
		table.insert(list, { who = entry.who, waited = entry.waited, lot = dice() })
	end
	table.sort(list, function(a: any, b: any)
		return if a.waited == b.waited then a.lot < b.lot else a.waited > b.waited
	end)
	local chosen = {}
	for index = 1, math.min(count, #list) do
		table.insert(chosen, list[index].who)
	end
	return chosen
end

-- Gives every player a role. With fewer players than special roles the first ones in the list are filled.
function Roles.deal(players: { Player }, specials: { Special }, rest: string): { [Player]: string }
	roles = {}
	local free = table.clone(players)
	for _, special in specials do
		local wanted = special.count or math.max(1, math.ceil(#players / (special.per or 6)))
		if #free - wanted < 1 and #players > 1 then
			wanted = math.max(0, #free - 1) -- somebody must be left to play against
		end
		local entries = {}
		for _, player in free do
			local data = PlayerData.get(player)
			table.insert(entries, { who = player, waited = if data then data.waited else 0 })
		end
		for _, player in Roles.choose(entries, wanted, function()
			return random:NextNumber()
		end) do
			roles[player] = special.id
			table.remove(free, table.find(free, player))
		end
	end
	for _, player in players do
		local special = roles[player] ~= nil
		roles[player] = roles[player] or rest
		PlayerData.update(player, function(data)
			data.waited = if special then 0 else data.waited + 1
		end)
	end
	return roles
end

function Roles.of(player: Player): string?
	return roles[player]
end

function Roles.all(id: string): { Player }
	local list = {}
	for player, role in roles do
		if role == id then
			table.insert(list, player)
		end
	end
	return list
end

function Roles.tell(player: Player, id: string, friends: { Player }?)
	message:send(player, id, friends or {})
end

function Roles.clear()
	roles = {}
end

function Roles.start(options: { message: any })
	message = options.message
	PlayerData.need("waited", 0, "Roles")
	Players.PlayerRemoving:Connect(function(player)
		roles[player] = nil
	end)
end

return Roles
