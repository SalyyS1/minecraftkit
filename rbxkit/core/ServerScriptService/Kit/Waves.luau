--!strict
-- @part waves | enemies that come in waves along a way, as in a tower defence: only birth, pace and end are sent | needs crowdwire, hittest, path, state, states, values
--
--	Waves.start(WALKERS, {                                               -- Shared/Content/Walkers.luau, both sides read it
--		ways = { main = Path.new(points, 8) },                            -- or the marks: Path.marks(CollectionService:GetTagged("Way"))
--		waves = { { { kind = "walker", count = 6, every = 2.5 } }, { { kind = "runner", count = 8, every = 1, after = 4 } } },
--		life = 100, pause = 25, grow = 1.2,                               -- of the base; seconds to build; after the last wave
--		defeated = function(one, by) for _, player in Players:GetPlayers() do Wallet.earn(player, "gold", one.pays, "Gameplay") end end,
--		over = function(wave) end,                                         -- the base has fallen; Waves.begin() starts again
--	})
--	Waves.begin()     Waves.next()                                         -- first pause; whoever is ready need not wait
--	local one = Waves.choose(tower.CFrame.Position, 30, "first")          -- also "last", "near", "strong", "weak"
--	Waves.hurt(one.id, 12, player)     Waves.pace(one.id, 0.5, 2)          -- half as fast for 2 seconds; 0 stands, 1.6 hurries,
--	Waves.pace(one.id, -1, math.huge)  Waves.push(one.id, 6)               -- -1 turns round; 6 studs back at once
--	Waves.show(one.id, "loaf", true)   Waves.base(-1)                      -- a note for all devices (Bodies: on.show); life of the base
--
-- Places on the way: marks = { main = { shelf = 140 } }, passed = function(one, name) end is called once per enemy and mark.
-- Whoever turned round for good and comes back to the beginning is gone: left = function(one) end.
--	WALKERS = { walker = { life = 50, speed = 6, pays = 15, harm = 1, size = Vector3.new(2, 4, 2) }, … }
-- Everybody can read ReplicatedStorage.State.Waves: Phase (Pause, Wave, Over), Wave, EndsAt, Life, MostLife, Left. Bodies draws them.
local RunService = game:GetService("RunService")
local CrowdWire = require("@game/ReplicatedStorage/Kit/CrowdWire")
local Path = require("@game/ReplicatedStorage/Kit/Path")
local States = require("@game/ReplicatedStorage/Kit/States")
local Values = require("@game/ReplicatedStorage/Kit/Values")
local HitTest = require("./HitTest")
local State = require("./State")

export type Kind = { life: number, speed: number, pays: number?, harm: number?, size: Vector3 }
export type Group = { kind: string, count: number, every: number, after: number?, way: string? }
export type Settings = {
	ways: { [string]: Path.Path },
	waves: any, -- { { Group } }
	life: number?,
	pause: number?,
	grow: number?, -- life of the enemies after the last wave of the table, per wave; the last wave comes again and again
	defeated: ((one: One, by: Player?) -> ())?,
	reached: ((one: One) -> ())?,
	left: ((one: One) -> ())?, -- turned round for good and got away
	marks: { [string]: { [string]: number } }?, -- way -> name -> studs along it
	passed: ((one: One, name: string) -> ())?,
	cleared: ((wave: number) -> ())?,
	over: ((wave: number) -> ())?,
}
-- `at` is the moment (server time) at which it was `from` studs along its way. It walks with `speed` until `till`, then with
-- `after`. That is all a device needs to know, and it knows the next change before it comes.
export type One = {
	id: number, kind: string, way: string, from: number, at: number, speed: number, till: number, after: number,
	life: number, most: number, pays: number, place: Vector3, look: number, owner: any,
	shoved: number, passed: { [string]: boolean }, shown: { [string]: any }, data: { [string]: any }, -- data: for your own notes
}

local SHOVE = 0.25 -- seconds a push takes, so that one sees it
local TURNED = "turned"

local Waves = {}
Waves.list = "walkers"
local states = States.new()
local shoves: { [One]: number } = {} -- speed of a push that is under way
local kinds: { [string]: Kind } = {}
local settings: Settings
local board: Folder
local lines: any = nil
local list: { [number]: One } = {}
local lastId, wave, life = 0, 0, 0
local phase, endsAt = "Over", 0
local queue: { { at: number, kind: string, way: string, life: number } } = {}
local news: { any } = {} -- goes to all devices in one message per step

local function now(): number
	return workspace:GetServerTimeNow()
end

local function show()
	local left = #queue
	for _ in list do
		left += 1
	end
	board:SetAttribute("Phase", phase)
	board:SetAttribute("Wave", wave)
	board:SetAttribute("EndsAt", endsAt)
	board:SetAttribute("Life", life)
	board:SetAttribute("Left", left)
end

local function birth(one: One): { any }
	return { "born", one.id, one.kind, one.way, one.from, one.at, one.speed, one.life / one.most, one.till, one.after, one.shown }
end

local where = CrowdWire.along :: (one: One, time: number) -> number

local function speedAt(one: One, time: number): number
	if one.shoved > time + 1e-9 then
		return shoves[one] or 0
	end
	return kinds[one.kind].speed * states:pace(one, time) * (if states:is(one, TURNED, time) then -1 else 1)
end

-- Counts anew from `time` on. The devices hear it when something else comes later, or when this is news.
local function steer(one: One, time: number, known: boolean?)
	one.from, one.at = where(one, time), time
	one.speed = speedAt(one, time)
	one.till = math.min(states:next(one, time), if one.shoved > time + 1e-9 then one.shoved else math.huge)
	one.after = if one.till < math.huge then speedAt(one, one.till) else one.speed
	if not known or one.till < math.huge then
		table.insert(news, { "speed", one.id, one.from, one.at, one.speed, one.till, one.after })
	end
end

local function gone(one: One, how: string)
	list[one.id], shoves[one] = nil, nil
	states:forget(one)
	table.insert(news, { "gone", one.id, how })
end

function Waves.add(kind: string, way: string, factor: number?): One
	local rules, path = kinds[kind], settings.ways[way]
	if not rules or not path then
		error(`Waves knows no kind "{kind}" or no way "{way}"`, 2)
	end
	lastId = lastId % 65535 + 1
	local full = math.ceil(rules.life * (factor or 1))
	local one: One = {
		id = lastId, kind = kind, way = way, from = 0, at = now(), speed = rules.speed, till = math.huge, after = rules.speed, life = full, most = full,
		pays = rules.pays or 0, place = path.points[1], look = 0, owner = Waves, shoved = 0, passed = {}, shown = {}, data = {},
	}
	list[one.id] = one
	table.insert(news, birth(one))
	return one
end

-- true when it hurt, and true when that was the end.
function Waves.hurt(id: number, amount: number, by: Player?): (boolean, boolean)
	local one = list[id]
	if not one or not (amount > 0 and amount < math.huge) then
		return false, false
	end
	one.life -= amount
	if one.life > 0 then
		table.insert(news, { "hurt", id, one.life / one.most })
		return true, false
	end
	gone(one, "defeated")
	if settings.defeated then
		task.spawn(settings.defeated, one, by)
	end
	return true, true
end

-- `factor` from -1 to 2: 0.5 is half as fast, 0 stands (or sits), 1.6 hurries, below 0 it walks back. The strongest counts and they
-- never add up: two slow ones of a half are a half. `seconds` may be math.huge. Turning round is apart from the pace, so a thief
-- on his way home can be stopped like everybody else.
function Waves.pace(id: number, factor: number, seconds: number)
	local one = list[id]
	if one and seconds > 0 and factor == factor then
		local time = now()
		if factor < 0 then
			states:put(one, TURNED, seconds, time)
		end
		if math.abs(factor) ~= 1 then
			states:put(one, "pace", seconds, time, math.min(math.abs(factor), 2))
		end
		steer(one, time)
	end
end

function Waves.slow(id: number, factor: number, seconds: number)
	Waves.pace(id, math.clamp(factor, 0, 1), seconds)
end

-- Back along the way, below 0 ahead. It takes a quarter of a second; a second push while it lasts begins anew.
function Waves.push(id: number, studs: number)
	local one = list[id]
	if one and studs ~= 0 and math.abs(studs) < 1000 then
		local time = now()
		one.shoved, shoves[one] = time + SHOVE, -studs / SHOVE
		steer(one, time)
	end
end

-- A note about one enemy for all devices, also for those who come later: "loaf", true. nil takes it away.
function Waves.show(id: number, key: string, value: any)
	local one = list[id]
	if one and one.shown[key] ~= value then
		one.shown[key] = value
		table.insert(news, { "show", id, key, value })
	end
end

function Waves.get(id: number): One?
	return list[id]
end

-- Changes the life of the base and gives what is left. At 0 the wave is lost.
function Waves.base(change: number): number
	life = math.clamp(life + change, 0, settings.life or 100)
	return life
end

function Waves.choose(place: Vector3, reach: number, how: string?): One?
	local best: One?, most = nil, -math.huge
	for _, one in list do
		local away = (one.place - place) * Vector3.new(1, 0, 1)
		if away.Magnitude <= reach then
			local path = settings.ways[one.way]
			local worth = if how == "last" then path.length - where(one, now())
				elseif how == "near" then -away.Magnitude
				elseif how == "strong" then one.life
				elseif how == "weak" then -one.life
				else where(one, now()) - path.length -- "first": the least way left
			if worth > most then
				best, most = one, worth
			end
		end
	end
	return best
end

function Waves.all(): { [number]: One }
	return list
end

-- For Combat: players may shoot at them too.
function Waves.boxes(moment: number): { HitTest.Box }
	local boxes = {}
	for _, one in list do
		local place, way = settings.ways[one.way]:at(where(one, moment))
		local size = kinds[one.kind].size
		table.insert(boxes, { who = one, room = 0.5, size = size, frame = CFrame.new(place + Vector3.new(0, size.Y / 2, 0)) * CFrame.Angles(0, math.atan2(-way.X, -way.Z), 0) })
	end
	return boxes
end

local function rest()
	phase, endsAt = "Pause", now() + (settings.pause or 25)
end

-- The next wave comes now, not at the end of the pause.
function Waves.next()
	if phase ~= "Pause" then
		return
	end
	wave += 1
	phase, endsAt = "Wave", 0
	local groups = settings.waves[math.min(wave, #settings.waves)]
	local factor = (settings.grow or 1.2) ^ math.max(0, wave - #settings.waves)
	for _, group in groups do
		for index = 0, group.count - 1 do
			table.insert(queue, { at = now() + (group.after or 0) + index * group.every, kind = group.kind, way = group.way or next(settings.ways) :: string, life = factor })
		end
	end
	table.sort(queue, function(a: any, b: any)
		return a.at < b.at
	end)
end

function Waves.begin()
	for _, one in table.clone(list) do
		gone(one, "cleared")
	end
	table.clear(queue)
	wave, life = 0, settings.life or 100
	board:SetAttribute("MostLife", life)
	rest()
end

local function step()
	local time = now()
	if phase == "Pause" and time >= endsAt then
		Waves.next()
	end
	while queue[1] and queue[1].at <= time do
		local born = table.remove(queue, 1) :: any
		Waves.add(born.kind, born.way, born.life)
	end
	local reached, over, cleared = settings.reached, settings.over, settings.cleared
	for _, one in table.clone(list) do
		while time >= one.till do
			steer(one, one.till, true) -- at the true moment, not at this step: so nobody drifts away from what the devices draw
		end
		local path, along = settings.ways[one.way], where(one, time)
		local place, way = path:at(along)
		one.place, one.look = place, math.atan2(-way.X, -way.Z)
		for name, at in (settings.marks and settings.marks[one.way]) or {} do
			if along >= at and not one.passed[name] then
				one.passed[name] = true
				if settings.passed then
					task.spawn(settings.passed, one, name)
				end
			end
		end
		if along <= 0 and one.speed < 0 and states:till(one, TURNED, time) == math.huge then
			gone(one, "left")
			if settings.left then
				task.spawn(settings.left, one)
			end
		elseif along >= path.length then
			gone(one, "arrived")
			if reached then
				task.spawn(reached, one)
			end
			life = math.max(0, life - (kinds[one.kind].harm or 1))
		end
	end
	if phase == "Wave" and life <= 0 then
		phase, endsAt = "Over", 0
		table.clear(queue)
		if over then
			task.spawn(over, wave)
		end
	elseif phase == "Wave" and #queue == 0 and next(list) == nil then
		if cleared then
			task.spawn(cleared, wave)
		end
		rest()
	end
	if #news > 0 then
		lines.kitWaves:sendAll(news, false)
		news = {}
	end
	show()
end

function Waves.start(walkers: any, given: Settings)
	Values.expect(walkers, { life = 50, speed = 6, size = Vector3.one * 3 }, "Waves")
	kinds, settings = walkers, given
	for number, groups in given.waves :: { { Group } } do
		for _, group in groups do
			if not walkers[group.kind] or (group.way and not given.ways[group.way]) or not (group.every > 0) then
				error(`wave {number}: the kind "{group.kind}", its way or \`every\` is wrong`)
			end
		end
	end
	board, lines = State.of("Waves"), CrowdWire.lines()
	-- the ways go to the devices as text, because with streaming the marks may not be there
	for name, path in given.ways do
		local words = {}
		for _, point in path.points do
			table.insert(words, string.format("%.2f,%.2f,%.2f", point.X, point.Y, point.Z))
		end
		board:SetAttribute(`Way_{name}`, table.concat(words, ";"))
	end
	lines.kitWavesWanted:listen(function(player: Player)
		local all = {}
		for _, one in list do
			table.insert(all, birth(one))
		end
		lines.kitWaves:send(player, all, true)
	end)
	local last = 0
	RunService.Heartbeat:Connect(function()
		if os.clock() - last >= 0.095 then
			last = os.clock()
			step()
		end
	end)
	show()
end

return Waves
