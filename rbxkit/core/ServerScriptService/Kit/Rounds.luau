--!strict
-- @part rounds | round after round: wait, vote, prepare, play, pay, clean up; survives leaving, errors and a single player | needs arrivals, log, maps, playerdata, roundmachine, state, trove
--
--	Rounds.start({
--		lobby = 20, vote = 12, prepare = 5, play = 180, result = 8,      -- seconds
--		least = 1, late = 10, last = true,                               -- one is enough; join within 10 s; last one standing wins
--		begin = function(round)                                           -- runs in its own thread, ends with the round
--			round.trove:Connect(goal.Touched, function(hit) ... Rounds.finish("goal", { player }) end)
--		end,
--		over = function(round, why, winners)                              -- exactly once per round: pay here
--			for _, player in round.people do Wallet.earn(player, "coins", 5, "Gameplay", "round") end    -- players also holds bots
--		end,
--	})
--	Rounds.out(player)     Rounds.isIn(player)     Rounds.vote(player, "docks")
--
-- Everybody reads the state from attributes of ReplicatedStorage.State.Round: Phase, EndsAt (server time), Number, Map,
-- Choices and Votes ("docks,castle" and "3,1"), Alive, Why, Winners (names). A player has the attribute InRound.
-- A countdown on a device: EndsAt - workspace:GetServerTimeNow(). Nothing has to be sent every second.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Trove = require("@game/ReplicatedStorage/Kit/Libraries/Trove") :: any
local Arrivals = require("./Arrivals")
local Log = require("./Log")
local Maps = require("./Maps")
local PlayerData = require("./PlayerData")
local RoundMachine = require("./RoundMachine")
local State = require("./State")

export type Round = { number: number, map: Instance?, mapId: string, players: { any }, people: { Player }, trove: any, data: { [string]: any } }
export type Settings = RoundMachine.Rules & {
	begin: (round: Round) -> (),
	over: (round: Round, why: string, winners: { any }) -> (),
	fill: ((round: Round) -> { any })?, -- bots for a small round, see Bots
	lobbySpawn: (() -> CFrame)?, -- where players go afterwards; missing: the usual spawn
	respawn: boolean?, -- true: a defeated player is not out
}

local Rounds = {}
local settings: Settings
local machine: RoundMachine.Machine
local board: Folder
local round: Round? = nil
local thread: thread? = nil
local votes: { [Player]: string } = {}
local choices: { string } = {}

local function now(): number
	return workspace:GetServerTimeNow()
end

-- Really there: the save is open, no advert is running, the figure stands.
local function ready(): { any }
	local list = {}
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if PlayerData.get(player) and Arrivals.here(player) and humanoid and humanoid.Health > 0 then
			table.insert(list, player)
		end
	end
	return list
end

local function show()
	local alive, shown = 0, {}
	for _ in machine.alive do
		alive += 1
	end
	for _, winner: any in machine.winners do
		table.insert(shown, if typeof(winner) == "Instance" then winner.DisplayName else winner.name)
	end
	board:SetAttribute("Phase", machine.phase)
	board:SetAttribute("EndsAt", if machine.phase == "Waiting" then 0 else machine.endsAt)
	board:SetAttribute("Number", machine.number)
	board:SetAttribute("Alive", alive)
	board:SetAttribute("Why", if machine.phase == "Result" then machine.why else "")
	board:SetAttribute("Winners", if machine.phase == "Result" then table.concat(shown, ", ") else "")
	for _, player in Players:GetPlayers() do
		player:SetAttribute("InRound", machine.phase == "Playing" and machine.alive[player] ~= nil)
	end
end

local function countVotes(): { number }
	local counts = {}
	for index, id in choices do
		counts[index] = 0
		for _, vote in votes do
			counts[index] += if vote == id then 1 else 0
		end
	end
	return counts
end

-- Who leaves the field of the map is out.
local function guard()
	for member in table.clone(machine.alive) do
		local at = Arrivals.at(member)
		if at and not Maps.inside(at) then
			machine:out(member)
		end
	end
end

local function watch(member: any)
	local character, current = Arrivals.figure(member), round
	local humanoid = if character then character:FindFirstChildOfClass("Humanoid") else nil
	if humanoid and current and not settings.respawn then
		current.trove:Connect(humanoid.Died, function()
			machine:out(member)
		end)
	end
end

local work = {}

function work.vote()
	votes = {}
	choices = Maps.choices(3, #ready())
	board:SetAttribute("Choices", table.concat(choices, ","))
	board:SetAttribute("Votes", table.concat(countVotes(), ","))
end

function work.load()
	local best, most = nil :: string?, -1
	for index, count in countVotes() do
		if count > most then
			best, most = choices[index], count
		end
	end
	local id = best or Maps.choices(1, #ready())[1]
	choices, votes = {}, {}
	board:SetAttribute("Choices", "")
	board:SetAttribute("Votes", "")
	if not id then
		return machine:loaded(true) -- a game without maps plays in the world as it is
	end
	board:SetAttribute("Map", id)
	task.spawn(function()
		local ok, map = pcall(Maps.loadAsync, id)
		if not ok then
			Log.fail("Rounds", `the map "{id}" did not load: {map}`)
		end
		machine:loaded(ok and map ~= nil)
	end)
end

function work.begin()
	local members = {}
	for member in machine.members do
		table.insert(members, member)
	end
	local new: Round = {
		number = machine.number,
		map = workspace:FindFirstChild("Map"),
		mapId = tostring(board:GetAttribute("Map") or ""),
		players = members,
		people = table.clone(members),
		trove = Trove.new(),
		data = {},
	}
	round = new
	local fill = settings.fill
	if fill then
		local ok, bots = pcall(fill, new)
		for _, bot in if ok then bots else {} do
			machine:enter(bot)
			table.insert(new.players, bot)
		end
		if not ok then
			Log.fail("Rounds", `no bots: {bots}`)
		end
	end
	local spots = Maps.spawns()
	for index, player in new.players do
		if #spots > 0 then
			Arrivals.put(player, spots[(index - 1) % #spots + 1])
		end
		watch(player)
	end
	thread = task.spawn(function()
		local ok, problem = xpcall(settings.begin :: any, debug.traceback :: any, new)
		if not ok then
			Log.fail("Rounds", `begin broke: {problem}`)
			machine:finish("error")
		end
	end)
end

function work.late(player: Player)
	if round then
		table.insert(round.players, player)
		table.insert(round.people, player)
		local spots = Maps.spawns()
		if spots[1] then
			Arrivals.put(player, spots[1])
		end
		watch(player)
	end
end

function work.over()
	if thread then
		pcall(task.cancel, thread)
		thread = nil
	end
	if round then
		local ok, problem = pcall(settings.over, round, machine.why, machine.winners)
		if not ok then
			Log.fail("Rounds", `over broke: {problem}`)
		end
	end
end

function work.clean()
	local home = settings.lobbySpawn
	if round then
		for _, player in Players:GetPlayers() do
			local where = if home then home() else Arrivals.lobby(round.map)
			if where and table.find(round.people, player) then
				Arrivals.put(player, where)
			end
		end
		round.trove:Destroy() -- connections, objects and bots of this round
		round = nil
	end
	Maps.clear()
	board:SetAttribute("Map", "")
end

-- Ends the round now. `why` is a word for the result screen, for example "goal".
function Rounds.finish(why: string, winners: { any }?)
	machine:finish(why, winners)
end

function Rounds.out(player: any)
	machine:out(player)
end

function Rounds.isIn(player: any): boolean
	return machine ~= nil and machine.phase == "Playing" and machine.alive[player] ~= nil
end

function Rounds.phase(): RoundMachine.Phase
	return machine.phase
end

function Rounds.current(): Round?
	return round
end

function Rounds.vote(player: Player, id: string)
	if machine.phase == "Vote" and table.find(choices, id) then
		votes[player] = id
		board:SetAttribute("Votes", table.concat(countVotes(), ","))
	end
end

function Rounds.start(given: Settings)
	settings = given
	machine = RoundMachine.new(given)
	board = State.of("Round")
	Arrivals.start()
	Players.PlayerRemoving:Connect(function(player)
		votes[player] = nil
		machine:gone(player)
	end)
	local last = 0
	RunService.Heartbeat:Connect(function()
		if os.clock() - last < 0.1 then
			return
		end
		last = os.clock()
		if machine.phase == "Playing" and not settings.respawn then
			guard()
		end
		for _, effect in machine:step(now(), ready()) do
			local ok, problem = pcall(work[effect.kind] :: any, effect.member)
			if not ok then
				Log.fail("Rounds", `{effect.kind}: {problem}`) -- the machine goes on, no error may stop the server
			end
		end
		show()
	end)
	show()
end

return Rounds
