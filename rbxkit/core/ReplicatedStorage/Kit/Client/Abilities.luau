--!strict
-- @part client-abilities | shows abilities on the device: his own in the picture of the press, those of others before they land; takes back quietly what the server refuses | needs abilitycard, abilitywire, bodies, cast, controls, effects, feel, icons, marks, motion, shapes, sounds, ui
--
--	Abilities.start({ cards = Cards.abilities, on = {                    -- the same cards as on the server
--		["slam"] = {
--			when = function() return Players.LocalPlayer:GetAttribute("Carries") ~= nil end,      -- the button is there only then
--			fail = function(why) end,                                     -- optional: instead of the short message
--			go = function(row, mine) end,                                  -- optional: something of your own; also sign, over
--		},
--	} })
--	Abilities.start({})                                                   -- no abilities, only the blows of Combat of the others
--	Abilities.watch(function(row, mine) end)                              -- everything that is shown
--
-- Motion, mark on the ground, effect, sound, shake, button and texts come from the card (Kit/AbilityCard, block `show`). Names that begin
-- with "new:" are not there yet and are left out. Keys: `keys` of the card; whoever has no key gets the next free one.
local Players = game:GetService("Players")
local AbilityWire = require("../AbilityWire")
local Bodies = require("../Bodies")
local Cast = require("../Cast")
local Clock = require("./Clock")
local Controls = require("./Controls")
local Effects = require("./Effects")
local Feel = require("./Feel")
local Icons = require("./Icons")
local Marks = require("./Marks")
local Motion = require("./Motion")
local Sounds = require("./Sounds")
local UI = require("./UI")

type Row = AbilityWire.Row
export type On = {
	when: (() -> boolean)?, fail: ((why: string) -> ())?,
	sign: ((row: Row, mine: boolean) -> ())?, go: ((row: Row, mine: boolean) -> ())?, over: ((row: Row, mine: boolean) -> ())?,
}
export type Settings = { cards: any?, on: { [string]: On }? }

local SHAKE = 60 -- studs at which the shake of somebody else is gone
local KEYS = { { "F", "ButtonX" }, { "Q", "ButtonB" }, { "R", "ButtonY" }, { "G", "ButtonL2" } }

local Abilities = {}
local cards: any = {}
local on: { [string]: On } = {}
local cast: Cast.Control
local me: Player
local runs: { [any]: { () -> () } } = {} -- what has to end when an ability ends or is broken off
local watchers: { (row: Row, mine: boolean) -> () } = {}
local shown: { [string]: boolean } = {}
local since: { [string]: number } = {}
local told: { [string]: boolean } = {}

local function now(): number
	return workspace:GetServerTimeNow()
end

-- "new:" means that somebody still has to make it. A wrong name is said once and stops nothing.
local function usable(name: any, has: (string) -> boolean): string?
	if type(name) ~= "string" or name == "" or string.sub(name, 1, 4) == "new:" then
		return nil
	elseif not has(name) then
		if not told[name] then
			told[name] = true
			warn(`[Abilities] a card names "{name}", and the kit has nothing of this name`)
		end
		return nil
	end
	return name
end

local function modelOf(row: Row): Model?
	if typeof(row.who) == "Instance" then
		local one: Instance = row.who
		return if one:IsA("Player") then one.Character elseif one:IsA("Model") then one else nil
	end
	local body = if row.list then Bodies.find(row.list, row.who) else nil
	return body and body.model
end

local function keyOf(row: Row): any
	return if typeof(row.who) == "Instance" then row.who else `{row.list}{row.who}`
end

local function finish(key: any)
	local list = runs[key]
	runs[key] = nil
	for _, stop in list or {} do
		stop()
	end
end

local function later(key: any, stop: () -> ())
	local list = runs[key] or {}
	runs[key] = list
	table.insert(list, stop)
end

-- Once, or until the ability ends when the motion goes round.
local function move(row: Row, name: any)
	local motion, model = usable(name, Motion.has), modelOf(row)
	if not motion or not model or not (model:FindFirstChildOfClass("Humanoid") or model:GetAttribute("Creature")) then
		return
	end
	local ok, body = pcall(Motion.on, model)
	if not ok then
		return -- its parts have not arrived yet
	elseif Motion.loops(motion) then
		body:hold(motion, true)
		later(keyOf(row), function()
			body:hold(motion, false)
		end)
	else
		body:play(motion)
	end
end

-- Place and look; for a body also how far its foot lies below.
local function placeOf(row: Row): (() -> CFrame?, number)
	if row.frame then
		local frame = row.frame
		return function()
			return frame
		end, 0
	end
	local model = modelOf(row)
	local human = model and model:FindFirstChildOfClass("Humanoid")
	local root = model and model.PrimaryPart
	return function()
		return if model and model.Parent then model:GetPivot() else nil
	end, if human and root then human.HipHeight + root.Size.Y / 2 else 0
end

local function answer(row: Row, what: any, mine: boolean, reach: number?)
	local where, low = placeOf(row)
	local at = where()
	if type(what) ~= "table" or not at then -- in a card a sentence for people may stand here
		return
	end
	local ground = at * CFrame.new(0, -low, 0)
	local effect, sound = usable(what.effect, Effects.has), usable(what.sound, Sounds.has)
	if mine and what.moment then
		Feel.moment(what.moment, ground.Position, { effect = effect, radius = if effect then reach else nil })
	elseif effect then
		Effects.play(effect, ground, { radius = reach, mine = mine, others = not mine, sound = if sound then false else nil })
	end
	if sound then
		Sounds.play(sound, at.Position)
	end
	if what.shake then
		local camera = workspace.CurrentCamera
		local far = if mine or not camera then 0 else (camera.CFrame.Position - at.Position).Magnitude
		Feel.shake(what.shake * math.clamp(1 - far / SHAKE, 0, 1))
	end
end

local function sign(row: Row, card: any, mine: boolean)
	local tell = (card.show and card.show.tell) or {}
	local left = card.time.tell - (now() - row.at)
	local where, low = placeOf(row)
	local shape = card.shape
	local effect = tell.effect or (if card.against == "players" or card.against == "both" then "danger-zone" else "")
	if shape and left > 0.05 and effect ~= "" and shape.kind ~= "target" then
		local colour = if tell.colour then Color3.fromHex(tell.colour) else nil
		local own = usable(effect, Effects.has)
		if shape.kind == "ring" and own then
			local at = where()
			local options: Effects.Options = { radius = shape.reach, time = left, color = colour, mine = mine, others = not mine, sound = if tell.sound then false else nil }
			local handle = Effects.play(own, row.frame or modelOf(row) or at or CFrame.identity, options)
			later(keyOf(row), function()
				handle:stop()
			end)
		else
			later(keyOf(row), Marks.show(shape, where, left, { colour = colour, low = low }).stop)
		end
	end
	local sound, at = usable(tell.sound, Sounds.has), where()
	if sound and at then
		Sounds.play(sound, at.Position)
	end
end

local function fail(row: Row, card: any, mine: boolean)
	answer(row, card.show and card.show.fail, mine, nil)
	local why = row.why or ""
	if mine then
		local own = on[row.id] and (on[row.id] :: On).fail
		if own then
			own(why)
		elseif string.find(why, " ", 1, true) then -- a sentence is for the player, a single word is for us
			pcall(UI.toast, why, "info")
		end
	end
end

local function show(row: Row, mine: boolean)
	for _, call in watchers do
		task.spawn(call, row, mine)
	end
	if row.what == "swing" then
		move(row, "swing")
		local model = modelOf(row)
		if model then
			Sounds.play("swing", model:GetPivot().Position)
		end
		return
	end
	local card, key = cards[row.id], keyOf(row)
	if not card then
		return
	end
	local looks = card.show or {}
	if row.what == "hold" then
		finish(key)
		move(row, looks.hold)
	elseif row.what == "sign" then
		finish(key)
		move(row, if row.tap and looks.tap then looks.tap else looks.motion)
		sign(row, card, mine)
	elseif row.what == "go" then
		answer(row, looks.land, mine, card.shape and card.shape.reach)
	elseif row.what == "over" then
		finish(key)
		answer(row, looks.after, mine, nil)
	elseif row.what == "off" or row.what == "no" then
		finish(key)
		fail(row, card, mine)
	end
	local own = on[row.id] and (on[row.id] :: any)[row.what]
	if own and row.what ~= "off" and row.what ~= "no" then
		task.spawn(own, row, mine)
	end
end

local function step()
	for _, one in cast:step(me, now()) do
		local card = cards[one.id]
		if one.name == "ready" then
			local rest = one.at - now()
			if rest > 0.05 then
				Controls.cooldown(one.id, rest)
			end
		elseif not (one.name == "go" and card.kind == "move") then -- a rescue waits for the yes of the server
			show({ what = one.name, who = me, id = one.id, at = one.at, power = one.power, tap = one.tap, why = one.why }, true)
		end
	end
	local phase, id = cast:phase(me)
	for name, from in since do
		local hold = cards[name].time.hold
		local held = phase == "hold" and id == name
		Controls.fill(name, if held and hold.least > 0 then (now() - from) / hold.least else 0)
		if not held then
			since[name] = nil
		end
	end
end

local function press(id: string)
	local character = me.Character
	if not character or not character:FindFirstChildOfClass("Humanoid") then
		return
	end
	local time = now()
	local ok, why = cast:press(me, id, time)
	if ok or why == "early" then
		AbilityWire.lines().kitAbility:send(id, true)
		if ok and cards[id].time.hold then
			since[id] = time
			show({ what = "hold", who = me, id = id, at = time }, true)
		end
		step()
	elseif why ~= "busy" then
		show({ what = "no", who = me, id = id, at = time, why = why }, true)
	end
end

local function letGo(id: string)
	local time = cards[id].time
	if time.hold or time["until"] == "let go" then -- the others end by themselves
		cast:letGo(me, id, now())
		AbilityWire.lines().kitAbility:send(id, false)
		step()
	end
end

local function hear(row: Row)
	if row.who ~= me then
		show(row, false)
	elseif row.what == "renew" then
		cast:renew(me, row.id)
	elseif row.what == "off" or row.what == "no" then
		local _, id = cast:phase(me)
		if id == row.id then
			cast:stop(me, row.why or "", now())
			cast:step(me, now()) -- what it says about itself is not shown twice
		end
		show(row, true)
	elseif row.what == "go" and cards[row.id] and cards[row.id].kind == "move" then
		show(row, true)
	end
end

local function look()
	for id, one in on do
		if one.when and cards[id] and (cards[id].button or "") ~= "" then
			local wanted = one.when() == true
			if shown[id] ~= wanted then
				shown[id] = wanted
				Controls.show(id, wanted)
			end
		end
	end
end

function Abilities.watch(call: (row: Row, mine: boolean) -> ())
	table.insert(watchers, call)
end

-- For tests: presses it as if the player did it.
function Abilities.press(id: string, seconds: number?)
	Controls.press(id, seconds)
end

function Abilities.start(given: Settings)
	me = Players.LocalPlayer
	cards, on = {}, given.on or {}
	local times: { [string]: Cast.Time }, list: { string } = {}, {}
	for id: string, card in given.cards or {} do
		cards[id] = table.clone(card)
		cards[id].time = Cast.whole(card.time)
		times[id] = cards[id].time
		if (card.button or "") ~= "" then
			table.insert(list, id)
		end
	end
	cast = Cast.new(times)
	table.sort(list, function(a: string, b: string)
		local first: number, second: number = cards[a].order or 9, cards[b].order or 9
		return first < second or (first == second and (a :: string) < (b :: string))
	end)
	for index, id in list do
		local card, icon = cards[id], nil :: string?
		if card.icon and Icons.has(card.icon) then
			icon = card.icon
		elseif card.icon and string.find(card.icon, " ", 1, true) then
			icon = `ability-{id}`
			Icons.add(icon :: string, card.icon)
		end
		local when = on[id] and (on[id] :: On).when
		Controls.bind(id, card.keys or KEYS[(index - 1) % #KEYS + 1], { icon = icon, text = card.button, order = card.order, big = card.big, hidden = when ~= nil }, function()
			press(id)
		end, function()
			letGo(id)
		end)
		if when then
			shown[id] = false
		end
	end
	AbilityWire.lines().kitSign:listen(hear)
	AbilityWire.lines().kitSignsWanted:send()
	local looked = 0
	Clock.each(function(_dt, time)
		if #list > 0 then
			step()
			if time - looked > 0.1 then
				looked = time
				look()
			end
		end
	end, 5)
end

return Abilities
