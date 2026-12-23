--!strict
-- @part teams | even teams, also when somebody joins or leaves in the middle | needs
--
--	Teams.start({ { id = "Red", color = "Bright red" }, { id = "Blue", color = "Bright blue" } })
--	Teams.mix(players)                 -- new, even teams; who was together last time is mixed
--	Teams.add(player)                  -- into the smaller team
--	Teams.of(player)                   -- "Red"
--	Teams.friends(a, b)                -- same team: no damage
--
-- They are real Teams of Roblox: names in the player list get their colour, spawns with the same TeamColor work by
-- themselves. Colours need a second sign (a shape, a name): one boy in twelve cannot tell red from green.
-- Hidden sides do not belong here, see Roles: every device can read a team.
local Players = game:GetService("Players")
local TeamService = game:GetService("Teams")

export type Side = { id: string, color: string }

local Teams = {}
local sides: { Team } = {}
local random = Random.new()

-- Pure: the numbers of members after `count` players were spread. 7 on 2 sides: 4 and 3.
function Teams.sizes(count: number, many: number): { number }
	local sizes = {}
	for index = 1, many do
		sizes[index] = count // many + (if index <= count % many then 1 else 0)
	end
	return sizes
end

local function members(team: Team): number
	local count = 0
	for _, player in Players:GetPlayers() do
		count += if player.Team == team then 1 else 0
	end
	return count
end

function Teams.add(player: Player): string
	local best, least = sides[1], math.huge
	for _, team in sides do
		local count = members(team) - (if player.Team == team then 1 else 0)
		if count < least then
			best, least = team, count
		end
	end
	player.Neutral = false
	player.Team = best
	return best.Name
end

function Teams.mix(players: { Player })
	local order = table.clone(players)
	random:Shuffle(order)
	local at = 0
	for index, size in Teams.sizes(#order, #sides) do
		for _ = 1, size do
			at += 1
			order[at].Neutral = false
			order[at].Team = sides[index]
		end
	end
end

function Teams.of(player: Player): string?
	return if player.Team then player.Team.Name else nil
end

function Teams.friends(a: Player, b: Player): boolean
	return a.Team ~= nil and a.Team == b.Team
end

function Teams.clear()
	for _, player in Players:GetPlayers() do
		player.Team = nil
		player.Neutral = true
	end
end

function Teams.start(given: any)
	for _, side in given :: { Side } do
		local team = Instance.new("Team")
		team.Name = side.id
		team.TeamColor = (BrickColor :: any).new(side.color)
		team.AutoAssignable = false
		team.Parent = TeamService
		table.insert(sides, team)
	end
end

return Teams
