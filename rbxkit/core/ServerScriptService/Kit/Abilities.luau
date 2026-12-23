--!strict
-- @part abilities | abilities decided by the server: wish, sign for everybody near, who is hit, price; a game writes only the deed | needs abilitycard, abilitywire, cast, damage, history, playerstates, shapes, signs, walls
--
--	Abilities.start({ cards = Cards.abilities, enemies = { Waves }, deeds = {
--		["slam"] = {
--			may = function(player) return Carry.holds(player) ~= nil, "You carry nothing" end,       -- asked at the press and at the moment
--			pay = function(player, event) return true end,                                            -- optional; false: nothing happens
--			go = function(player, event)                                                              -- event.hits: who stands inside, nearest first
--				for _, one in event.hits do Waves.pace(one.id, 0, event.card.does[1].seconds) end
--			end,
--		},
--	} })
--	Abilities.foe(one, "hind-kick")                  -- an enemy of Waves or Crowd (or a model) uses the same kind of card and shows the same sign
--	Abilities.stop(player, "hit")                     -- what is not out yet is lost
--	Abilities.renew(player, "hook-on")                -- "once per fall": he stands on the ground again
--
-- The answer of `may` is shown to him, so write a sentence. When nothing is said he hears one word: busy, wait, used, later, price, gone.
-- event: id, card, at, power (0 to 1, how long he held), tap, frame (his place and look on the server), hits. Also over(who, event) and
-- off(who, event) for abilities that last. `try = function(player)` brings a test player to where it works; only rbx play calls it.
-- A device sends which button and whether it is pressed, nothing else. Everybody within 90 studs sees the sign before the wait begins.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local AbilityCard = require("@game/ReplicatedStorage/Kit/AbilityCard")
local AbilityWire = require("@game/ReplicatedStorage/Kit/AbilityWire")
local Cast = require("@game/ReplicatedStorage/Kit/Cast")
local Shapes = require("@game/ReplicatedStorage/Kit/Shapes")
local Damage = require("./Damage")
local History = require("./History")
local PlayerStates = require("./PlayerStates")
local Signs = require("./Signs")
local Walls = require("./Walls")

export type Event = { id: string, card: any, at: number, power: number, tap: boolean, frame: CFrame, hits: { any }, why: string? }
export type Deed = {
	may: ((player: Player) -> (boolean, ...any))?, -- the second value is the sentence for him
	pay: ((player: Player, event: Event) -> boolean)?,
	go: ((who: any, event: Event) -> ())?,
	over: ((who: any, event: Event) -> ())?,
	off: ((who: any, event: Event) -> ())?,
	try: ((player: Player) -> ())?,
}
export type Settings = {
	cards: any, -- { [id] = card }, see AbilityCard
	deeds: { [string]: Deed },
	enemies: { any }?, -- Waves, Crowd
	allowed: ((player: Player) -> boolean)?, -- the right moment of the round
}
type Use = { id: string, asked: number, frame: CFrame?, row: AbilityWire.Row?, void: boolean, place: (() -> CFrame?)? }

local ROOM = 0.75 -- studs forgiven at the edge: what a player sees is always a little old
local SLACK = 0.06 -- seconds a hold may be too short, because no line is even

local Abilities = {}
local settings: Settings
local cast: Cast.Control
local uses: { [any]: Use } = {} -- who does something just now
local watchers: { (who: any, event: { [string]: any }) -> () } = {}
local started = false

local function now(): number
	return workspace:GetServerTimeNow()
end

local function isPlayer(who: any): boolean
	return typeof(who) == "Instance" and (who :: Instance):IsA("Player")
end

local function alive(player: Player): boolean
	local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
	return humanoid ~= nil and humanoid.Health > 0
end

-- Place and look of somebody as the server knows them; nil when he is gone.
local function frameOf(who: any, use: Use): CFrame?
	if use.place then
		return (use.place :: any)()
	elseif isPlayer(who) then
		return if alive(who) then History.at(who, now()) or (who.Character :: Model):GetPivot() else nil
	elseif typeof(who) == "Instance" then
		return if who.Parent then who:GetPivot() else nil
	elseif who.owner and who.owner.get(who.id) ~= who then
		return nil
	end
	return CFrame.new(who.place) * CFrame.Angles(0, who.look, 0)
end

local function note(who: any, event: { [string]: any })
	for _, call in watchers do
		task.spawn(call, who, event)
	end
end

local function rowOf(who: any, what: string, id: string, at: number): AbilityWire.Row
	local list = if typeof(who) ~= "Instance" and who.owner then who.owner.list else nil
	return { what = what, who = if typeof(who) == "Instance" then who else who.id, list = list, id = id, at = at }
end

local function refuse(player: Player, id: string, why: string)
	local row = rowOf(player, "no", id, now())
	row.why = why
	Signs.to(player, row)
	note(player, { name = "no", id = id, at = row.at, why = why })
end

local function may(player: Player, id: string): (boolean, string)
	if not alive(player) or PlayerStates.is(player, "sits") or (settings.allowed and not settings.allowed(player)) then
		return false, "later"
	end
	local ask = settings.deeds[id].may
	if ask then
		local ok, why = ask(player)
		return ok == true, if type(why) == "string" then why else "later"
	end
	return true, ""
end

-- Everybody who stands inside the shape now, by the places the server knows, the nearest first.
local function inside(who: any, card: any, frame: CFrame): { any }
	if not card.shape or card.against == "nobody" then
		return {}
	end
	local list: { { who: any, place: Vector3 } } = {}
	local moment = now()
	if card.against ~= "players" then
		for _, source in settings.enemies or {} do
			for _, box in source.boxes(moment) do
				if box.who ~= who then
					table.insert(list, { who = box.who, place = box.frame.Position - Vector3.new(0, box.size.Y / 2, 0) })
				end
			end
		end
	end
	if card.against == "players" or card.against == "both" then
		local by = if isPlayer(who) then who else nil
		for _, player in Players:GetPlayers() do
			local place = if player ~= who and alive(player) then History.at(player, moment) else nil
			if place and Damage.may(player, by) and (card.shape.through or not Walls.between(frame.Position, place.Position)) then
				table.insert(list, { who = player, place = place.Position })
			end
		end
	end
	local found = {}
	for _, one in Shapes.choose(card.shape, frame, list, function(one)
		return one.place
	end, ROOM) do
		table.insert(found, one.who)
	end
	return found
end

local function act(who: any, use: Use, one: Cast.Event)
	local card, deed: Deed = settings.cards[one.id], settings.deeds[one.id] or {}
	if one.name == "ready" then
		note(who, { name = "ready", id = one.id, at = one.at })
		return
	elseif one.name == "sign" then
		-- pressed early or held for a while: what was true at the press may be over
		use.id, use.void = one.id, false
		if isPlayer(who) and use.asked ~= one.at then
			local ok, why = may(who, one.id)
			if not ok then
				use.void = true
				cast:stop(who, why, now())
				refuse(who, one.id, why)
				return
			end
		end
	elseif use.void then
		return
	end
	local frame = frameOf(who, use)
	if one.name == "sign" and not isPlayer(who) and not (card.shape and card.shape.rides) then
		use.frame = frame -- the mark of an enemy lies on the ground, and the blow lands where it lies
	end
	frame = use.frame or frame
	local event: Event = { id = one.id, card = card, at = one.at, power = one.power, tap = one.tap, frame = frame or CFrame.identity, hits = {}, why = one.why }
	local row = rowOf(who, one.name, one.id, one.at)
	row.power, row.tap, row.why, row.frame = one.power, one.tap, one.why, use.frame
	if one.name == "go" then
		local ok, why = frame ~= nil, "gone"
		if ok and isPlayer(who) then
			ok, why = may(who, one.id)
			if ok and deed.pay then
				ok, why = (deed.pay :: any)(who, event) == true, "price"
			end
		end
		if not ok then
			use.void, use.row = true, nil
			cast:stop(who, why, now())
			row.what, row.why = "off", why
		else
			event.hits = inside(who, card, frame :: CFrame)
			row.count = #event.hits
			if deed.go then
				task.spawn(deed.go :: any, who, event)
			end
		end
	elseif one.name == "over" and deed.over then
		task.spawn(deed.over :: any, who, event)
	elseif one.name == "off" and deed.off then
		task.spawn(deed.off :: any, who, event)
	end
	use.row = if row.what == "sign" or row.what == "go" then row else nil
	local own = isPlayer(who) and row.what == "sign" -- he drew it himself in the picture of the press
	if frame then
		Signs.near(frame.Position, row, if own then who else nil)
	elseif isPlayer(who) then
		Signs.to(who, row)
	end
	note(who, { name = row.what, id = one.id, at = one.at, hits = event.hits, why = row.why, tap = one.tap })
end

local function run(who: any)
	local use = uses[who]
	if use then
		for _, one in cast:step(who, now()) do
			act(who, use, one)
		end
	end
end

local function hear(player: Player, id: string, down: boolean)
	local card = settings.cards[id]
	if not card or (card.button or "") == "" or not settings.deeds[id] then
		return
	end
	local time = now()
	if not down then
		if uses[player] then
			cast:letGo(player, id, time)
			run(player)
		end
		return
	end
	run(player)
	if cast:phase(player) == "ready" then
		local ok, why = may(player, id)
		if not ok then
			refuse(player, id, why)
			return
		end
	end
	local ok, why = cast:press(player, id, time)
	if not ok and why ~= "early" then
		refuse(player, id, why or "wait")
		return
	end
	uses[player] = uses[player] or { id = id, asked = 0, void = false }
	if ok then
		local use = uses[player]
		use.asked, use.void, use.id = time, false, id
		if card.time.hold then
			local frame = frameOf(player, use)
			if frame then
				Signs.near(frame.Position, rowOf(player, "hold", id, time), player)
			end
		end
		run(player)
	end
end

-- True when it began. `place` gives place and look, for enemies that are neither in Waves nor in Crowd nor a model.
function Abilities.foe(who: any, id: string, place: (() -> CFrame?)?): boolean
	local card = settings.cards[id]
	if not card then
		error(`there is no ability "{id}"`, 2)
	end
	run(who)
	if not cast:press(who, id, now()) then
		return false
	end
	uses[who] = { id = id, asked = 0, void = false, place = place }
	run(who)
	return true
end

-- True when something was stopped. What is out already stays out, except what one holds.
function Abilities.stop(who: any, why: string): boolean
	local use = uses[who]
	if not use then
		return false
	end
	run(who)
	local stopped = cast:stop(who, why, now())
	run(who)
	return stopped
end

function Abilities.renew(player: Player, id: string)
	cast:renew(player, id)
	Signs.to(player, rowOf(player, "renew", id, now()))
end

-- "ready", "hold", "tell", "active" or "rest", and which one.
function Abilities.phase(who: any): (string, string?)
	return cast:phase(who)
end

-- Hears everything that happens: name (sign, go, over, off, ready, no), id, at, hits, why. For counters, goals of the day, and rbx play.
function Abilities.watch(call: (who: any, event: { [string]: any }) -> ())
	table.insert(watchers, call)
end

-- For rbx play: the cards a player can press, and the settings behind them.
function Abilities.list(): { { id: string, card: any, deed: Deed } }
	local list = {}
	for id, card in if started then settings.cards else {} do
		if (card.button or "") ~= "" and settings.deeds[id] then
			table.insert(list, { id = id, card = card, deed = settings.deeds[id] })
		end
	end
	table.sort(list, function(a: any, b: any)
		return a.id < b.id
	end)
	return list
end

function Abilities.may(player: Player, id: string): (boolean, string)
	return may(player, id)
end

function Abilities.start(given: Settings)
	if started then
		error("Abilities.start is called once, with all cards", 2)
	end
	local cards, times = {}, {}
	for id, card in given.cards do
		for _, problem in AbilityCard.problems(id, card) do
			warn(`[Abilities] {problem}`)
		end
		cards[id] = table.clone(card)
		cards[id].time = Cast.whole(card.time)
		times[id] = cards[id].time
	end
	for id in given.deeds do
		if not given.cards[id] then
			error(`there is a deed for "{id}", but no card with this name`, 2)
		end
	end
	settings, started = table.clone(given), true
	settings.cards = cards
	cast = Cast.new(times, SLACK)
	History.start()
	Signs.start()
	AbilityWire.lines().kitAbility:listen(hear)
	Signs.lasting(function()
		local list = {}
		for who, use in uses do
			local row = use.row
			local frame = if row then use.frame or frameOf(who, use) else nil
			if row and frame then
				table.insert(list, { row = row, place = frame.Position })
			end
		end
		return list
	end)
	RunService.Heartbeat:Connect(function()
		for who, use in table.clone(uses) do
			if not frameOf(who, use) then
				Abilities.stop(who, "gone") -- fell, left or was defeated in the middle of it
			end
			run(who)
			if cast:phase(who) == "ready" and now() > use.asked + 0.3 then
				uses[who] = nil
				if not isPlayer(who) and typeof(who) ~= "Instance" and who.owner and who.owner.get(who.id) ~= who then
					cast:forget(who)
				end
			end
		end
	end)
	Players.PlayerRemoving:Connect(function(player)
		uses[player] = nil
		cast:forget(player)
	end)
end

return Abilities
