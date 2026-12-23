--!strict
-- @part effects | plays the effects of the list at a place: pooled, on one clock, lighter on weak phones and far away | needs clock, comfort, effectparts, effectswire, net
--
--	Effects.play("explosion", position, { radius = 12 })          -- radius = where it really hurts, everything scales with it
--	Effects.play("fire-ball", hand, { to = enemy })               -- flies there and bursts
--	Effects.play("buy", pad, { color = Color3.fromHex("#2FA6FF") })
--	local fire = Effects.play("burn", enemyModel)                 -- lasting effects ride along ...
--	fire:stop()                                                   -- ... until you stop them, or { time = 4 }
--
-- where: Vector3, CFrame (looks along its front), Attachment, part or model. Effects for the ground start at its foot,
-- effects for a point (hit, coin, shot, torch) at its middle. See all of them: rbx effects --page.
-- This module draws on one device only. Other players see it through EffectsRelay on the server.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local Clock = require("./Clock")
local Comfort = require("./Comfort")
local EffectParts = require("./EffectParts")
local EffectsWire = require("./EffectsWire")

export type Where = Vector3 | CFrame | Instance
export type Options = {
	radius: number?, -- reach in studs, the effect is scaled to it
	color: Color3?, -- one colour for the whole effect
	colors: { [string]: Color3 }?, -- or some of the roles pale, full, deep, dark
	to: (Vector3 | Instance)?, -- target of shots, lasers, blinks and guide lines
	look: Vector3?, -- direction, when where is only a position
	normal: Vector3?, -- how the ground (or the hit wall) stands
	time: number?, -- lasting effects: seconds until they stop; warnings: seconds until the strike
	follow: boolean?, -- ride along with where; lasting effects on a thing do it by themselves
	mine: boolean?, -- my own action: never thinned out by distance
	others: boolean?, -- an action of another player: the setting "Effects of others" may switch it off
	sound: boolean?, -- false = silent
	landed: (() -> ())?, -- runs when the flying thing arrives
}
export type Handle = { playing: boolean, stop: (self: Handle) -> (), aim: (self: Handle, to: Vector3 | Instance) -> () }

type Layer = { x: any, maker: any, host: Part, dots: boolean, endless: boolean, life: number }
type Rig = { effect: any, here: Part, there: Part?, rider: Part?, layers: { Layer }, look: string, calls: number, dots: number, rest: number, warm: boolean }
type Run = {
	rig: Rig, effect: any, began: number, light: boolean, lasting: boolean, handle: Handle, order: number,
	frame: CFrame, base: (() -> CFrame?)?, goalBase: (() -> Vector3?)?, goal: Vector3, turned: CFrame?, travel: number, arc: number,
	starts: { { number } }, fired: { number }, on: { boolean }, pace: number, time: number?, stopped: number?, over: number, landed: (() -> ())?,
	fade: number, follows: boolean, noise: any, body: Instance?, folder: Instance, floor: (Vector3) -> number, move: (BasePart, CFrame) -> (),
}

local Effects = {}

-- Full up to 60 studs, light up to 120, then nothing: at 60 studs a coin is a few pixels. Warnings are always complete.
local NEAR, FAR = 60, 120
-- Draw calls and particles of all effects together. Our own careful numbers; a real cheap phone has not confirmed them yet.
local MOST_CALLS, MOST_DOTS = 48, 500
local SHARE = { warn = 9, hit = 1, big = 1, small = 0.8, status = 0.8, move = 0.6, loop = 0.6 } :: { [string]: number }
local FADE = 0.25 -- seconds in which a stopped effect goes
local KEEP, REST = 4, 30 -- idle rigs per effect, and seconds until an idle one is thrown away

local list = EffectsWire.effects
local folder: Folder
local pool: { [string]: { Rig } } = {}
local runs: { Run } = {}
local calls, dots = 0, 0
local moved, frames = {} :: { BasePart }, {} :: { CFrame }
local swept = 0

local NOTHING: Handle = table.freeze({ playing = false, stop = function() end, aim = function() end }) :: any

----------------------------------------------------------------------------------------------- places

local function upright(at: Vector3, look: Vector3?, normal: Vector3?): CFrame
	local up = normal or Vector3.yAxis
	local ahead = look or -Vector3.zAxis
	local side = ahead:Cross(up)
	if side.Magnitude < 1e-3 then
		side = Vector3.xAxis:Cross(up).Magnitude < 1e-3 and Vector3.zAxis or Vector3.xAxis
	end
	return CFrame.fromMatrix(at, side.Unit, up.Unit)
end

-- The place of a thing in the world: a function that gives it anew each picture, nil when the thing is gone.
local function track(thing: Instance, point: boolean): (() -> CFrame?, Instance)
	local model = if thing:IsA("Model") then thing else thing:FindFirstAncestorOfClass("Model")
	local person = model and model:FindFirstChildOfClass("Humanoid")
	local body: Instance = if person then model :: Instance else thing
	if thing:IsA("Attachment") then
		return function()
			return if thing:IsDescendantOf(Workspace) then thing.WorldCFrame else nil
		end, body
	end
	local part: PVInstance = if thing:IsA("Model") and person and person.RootPart then person.RootPart else thing :: PVInstance
	local down = Vector3.zero
	if not point then
		if person and person.RootPart == part then
			local root = part :: BasePart
			down = Vector3.new(0, -(root.Size.Y / 2 + person.HipHeight + (if person.RigType == Enum.HumanoidRigType.R6 then 2 else 0)), 0)
		elseif part:IsA("BasePart") then
			local s, r = part.Size / 2, part.CFrame
			down = Vector3.new(0, -(math.abs(r.RightVector.Y) * s.X + math.abs(r.UpVector.Y) * s.Y + math.abs(r.LookVector.Y) * s.Z), 0)
		elseif part:IsA("Model") then
			local box, size = part:GetBoundingBox()
			down = box.Position - Vector3.new(0, size.Y / 2, 0) - part:GetPivot().Position
		end
	end
	return function()
		if not part:IsDescendantOf(Workspace) then
			return nil
		end
		local now = part:GetPivot()
		return if point then now else upright(now.Position + down, now.LookVector)
	end, body
end

local function distance(at: Vector3): number
	local camera = Workspace.CurrentCamera
	local character = Players.LocalPlayer and Players.LocalPlayer.Character
	local near = if camera then (camera.CFrame.Position - at).Magnitude else 0
	return if character then math.min(near, (character:GetPivot().Position - at).Magnitude) else near
end

----------------------------------------------------------------------------------------------- rigs

local function longest(x: any): number
	return if type(x.Lifetime) == "table" then x.Lifetime[2] else x.Lifetime or 0
end

local function build(name: string): Rig
	local effect = list[name]
	local here = EffectParts.anchor(name)
	local rig: Rig = { effect = effect, here = here, layers = {}, look = "", calls = 0, dots = 0, rest = 0, warm = false }
	for i, x in effect.layers do
		local host = here
		if x.Place == "to" then
			host = rig.there or EffectParts.anchor("There")
			rig.there = host
		elseif x.Rides and effect.speed then
			host = rig.rider or EffectParts.anchor("Rider")
			rig.rider = host
		end
		local dotted = x.class == "ParticleEmitter"
		rig.layers[i] = { x = x, maker = EffectParts.make(x, host, EffectsWire.pictures), host = host, dots = dotted, endless = dotted and x.Rate ~= nil and x.Duration == nil, life = longest(x) }
		rig.calls += EffectParts.calls[x.class] or 1
		if dotted then
			rig.dots += if x.Emit then x.Emit else x.Rate * math.min(x.Duration or longest(x), longest(x))
		elseif x.Count then
			rig.dots += x.Count
		end
	end
	for _, host in { rig.there :: any, rig.rider :: any } do
		if host then
			host.Parent = here
		end
	end
	here.Parent = folder
	return rig
end

local function take(name: string): Rig
	local idle = pool[name]
	return if idle and #idle > 0 then table.remove(idle) :: Rig else build(name)
end

local function look(rig: Rig, options: Options)
	local effect = rig.effect
	local scale = if options.radius then options.radius / effect.radius else 1
	local key = `{math.round(scale * 100)}`
	local roles: { [string]: Color3 }
	if options.color then
		roles = EffectsWire.palette(options.color)
		key ..= options.color:ToHex()
	else
		roles = EffectsWire.roles(effect)
	end
	if options.colors then
		roles = table.clone(roles)
		for role, one in options.colors do
			roles[role] = one
			key ..= role .. one:ToHex()
		end
	end
	if rig.look ~= key then
		rig.look = key
		for _, layer in rig.layers do
			layer.maker.set(scale, roles)
		end
	end
end

----------------------------------------------------------------------------------------------- one run

local function put(run: Run, t: number)
	local rig = run.rig
	rig.here.CFrame = run.frame
	if rig.there then
		rig.there.CFrame = if run.turned then run.turned + run.goal else run.frame.Rotation + run.goal
	end
	if rig.rider then
		local k = math.clamp(t / math.max(run.travel, 1e-3), 0, 1)
		rig.rider.CFrame = run.frame.Rotation + run.frame.Position:Lerp(run.goal, k) + Vector3.new(0, run.arc * 4 * k * (1 - k), 0)
	end
	for _, layer in rig.layers do
		if layer.maker.place then
			layer.maker.place.CFrame = layer.host.CFrame * layer.maker.offset
		end
	end
end

-- When everything of a run is gone, counted from its begin. A lasting one knows it only after it was stopped.
local function ending(run: Run): number
	local last = 0
	for i, layer in run.rig.layers do
		local x, starts = layer.x, run.starts[i]
		if run.stopped and x.At ~= "end" then
			last = math.max(last, run.stopped + (if layer.dots then layer.life else FADE))
		elseif #starts > 0 then
			local span = if x.Rides and run.effect.speed and x.Lifetime == nil then run.travel else (x.Duration or 0) * run.pace + layer.life * (if layer.dots then 1 else run.pace)
			last = math.max(last, starts[#starts] + span)
		end
	end
	return last + 0.05
end

local function halt(run: Run, t: number)
	if run.stopped then
		return
	end
	run.stopped = t
	if run.noise then
		run.noise:stop(FADE) -- loops (fire, portal, engine) end with their effect
	end
	for i, layer in run.rig.layers do
		if layer.x.At == "end" then
			run.starts[i] = { t + (layer.x.Late or 0) }
		end
	end
	run.over = ending(run)
end

local function release(run: Run)
	local rig = run.rig
	for i, layer in rig.layers do
		if run.on[i] or layer.endless then
			layer.maker.hide()
		end
	end
	calls -= rig.calls
	dots -= rig.dots
	run.handle.playing = false
	rig.rest = Clock.real
	local idle = pool[rig.effect.id] or {}
	pool[rig.effect.id] = idle
	if #idle < KEEP then
		table.insert(idle, rig)
	else
		rig.here:Destroy()
	end
end

-- One layer at the time t of its run. The words mean the same as in the preview (scripts/lib/fx).
local function advance(run: Run, i: number, layer: Layer, t: number)
	local x, maker, starts = layer.x, layer.maker, run.starts[i]
	local ends = x.At == "end"
	local halted = run.stopped ~= nil and not ends
	local arrived = x.Rides and run.effect.speed and t >= run.travel
	if layer.dots then
		local due = run.fired[i]
		if layer.endless then
			local wanted = #starts > 0 and t >= starts[1] and not halted and not arrived
			if wanted ~= run.on[i] then
				run.on[i] = wanted
				if wanted then
					maker.show(run)
				else
					maker.hide()
				end
			end
		elseif halted then
			return
		elseif x.Emit then
			while due < #starts and t >= starts[due + 1] do
				due += 1
				maker.show(run)
			end
			run.fired[i] = due
		elseif #starts > 0 and t >= starts[1] and t < starts[1] + x.Duration * run.pace + 0.2 then
			if due == 0 then
				run.fired[i] = 1
				maker.show(run)
			end
			maker.step(run, 0, (t - starts[1]) / run.pace)
		end
		return
	end
	local age = -1
	for k = #starts, 1, -1 do
		if t >= starts[k] then
			age = t - starts[k]
			break
		end
	end
	local span = if x.Lifetime then layer.life * run.pace else nil
	local f = -1
	if age >= 0 and not arrived then
		if not span then
			f = if x.Arrive then math.min(age / x.Arrive, 1) else 0
		elseif x.Repeat then
			f = (age / span) % 1
		elseif age < span then
			f = age / span
		end
	end
	run.fade = if halted then 1 - (t - (run.stopped :: number)) / FADE else 1
	local wanted = f >= 0 and run.fade > 0
	if wanted and (not run.on[i] or (x.class == "Bolt" and age < 0.02)) then
		run.on[i] = true
		maker.show(run)
	elseif not wanted and run.on[i] then
		run.on[i] = false
		maker.hide()
	end
	if wanted and maker.step then
		(maker.step :: any)(run, f, age)
	end
end

local function step(run: Run, now: number): boolean
	if not run.rig.warm then
		run.rig.warm = true -- an emitter that entered the world in this picture gives nothing yet
		run.began = now
		return false
	end
	local t = now - run.began
	if run.time and t >= run.time and run.lasting then
		halt(run, run.time)
	end
	local changed = run.rig.rider ~= nil and t <= run.travel + 0.1
	if run.base then
		local frame = run.base()
		if not frame then
			run.base = nil
			if run.lasting then
				halt(run, t)
			end
		elseif frame ~= run.frame then
			run.frame, changed = frame, true
		end
	end
	if run.goalBase and (run.lasting or t < run.travel) then
		local goal = run.goalBase()
		if not goal then
			run.goalBase = nil
		elseif goal ~= run.goal then
			run.goal, changed = goal, true
		end
	end
	run.follows = changed
	if changed then
		put(run, t)
	end
	for i, layer in run.rig.layers do
		if not (run.light and layer.x.extra) then
			advance(run, i, layer, t)
		end
	end
	if run.landed and t >= run.travel then
		task.spawn(run.landed)
		run.landed = nil
	end
	return t > run.over
end

local function everyPicture(_dt: number, now: number)
	for i = #runs, 1, -1 do
		local run = runs[i]
		local ok, over = pcall(step, run, now)
		if not ok then
			warn(`Effect "{run.effect.id}" stopped: {over}`) -- one broken effect must not take the others with it
		end
		if over then
			table.remove(runs, i)
			release(run)
		end
	end
	if #moved > 0 then
		Workspace:BulkMoveTo(moved, frames, Enum.BulkMoveMode.FireCFrameChanged)
		table.clear(moved)
		table.clear(frames)
	end
	if Clock.real - swept > 5 then
		swept = Clock.real
		for _, idle in pool do
			for i = #idle, 1, -1 do
				if Clock.real - idle[i].rest > REST then
					idle[i].here:Destroy()
					table.remove(idle, i)
				end
			end
		end
	end
end

local function move(part: BasePart, frame: CFrame)
	table.insert(moved, part)
	table.insert(frames, frame)
end

local function sound(name: string?, at: any): any
	local module = script.Parent and script.Parent:FindFirstChild("Sounds")
	return if name and module and module:IsA("ModuleScript") then ((require :: any)(module) :: any).play(name, at) else nil
end

----------------------------------------------------------------------------------------------- for the game

local ready = false
local function prepareOnce()
	if ready then
		return
	elseif not RunService:IsClient() then
		error("Effects draws on the device of a player. On the server use EffectsRelay.play(name, where, options).", 3)
	end
	ready = true
	folder = Instance.new("Folder")
	folder.Name = "Effects"
	folder.Parent = Workspace
	Clock.each(everyPicture, 20)
	Clock.onStop(function(standing)
		for _, run in runs do
			for _, layer in run.rig.layers do
				if layer.dots then
					layer.maker.emitter.TimeScale = if standing then 0 else 1
				end
			end
		end
	end)
end

function Effects.play(name: string, where: Where, options: Options?): Handle
	prepareOnce()
	local o: Options = options or {}
	local effect = list[name]
	if not effect then
		error(`There is no effect "{name}". The names stand in Kit/Client/Lists/Effects; look at them with: rbx effects`, 2)
	end
	local point = effect.where == "point"
	local base: (() -> CFrame?)?, body: Instance? = nil, nil
	local frame: CFrame
	if typeof(where) == "Vector3" then
		frame = upright(where, o.look, o.normal)
	elseif typeof(where) == "CFrame" then
		frame = where
	else
		local see, thing = track(where :: Instance, point)
		base, body = see, thing
		local now = see()
		if not now then
			return NOTHING
		end
		frame = now
	end
	local goal, goalBase = frame.Position + frame.LookVector * 12, nil :: (() -> Vector3?)?
	if typeof(o.to) == "Vector3" then
		goal = o.to :: Vector3
	elseif o.to then
		local see = track(o.to :: Instance, true)
		goalBase = function()
			local at = see()
			return if at then at.Position else nil
		end
		goal = (goalBase :: any)() or goal
	end
	if o.to and not o.look then
		local way = (goal - frame.Position) * Vector3.new(1, 0, 1)
		if way.Magnitude > 0.05 then
			frame = upright(frame.Position, way)
		end
	end

	-- who sees how much of it
	local far = distance(frame.Position)
	local kind = effect.kind
	local scale = if o.radius then o.radius / effect.radius else 1
	local reach = (o.radius or effect.radius) * 3
	local light = Comfort.light
	if kind ~= "warn" then
		if o.others and not Comfort.get("others") then
			return NOTHING
		elseif not o.mine and far > FAR + reach then
			return NOTHING
		elseif not o.mine and far > NEAR + reach then
			light = true
		end
		-- What the player does himself, and the weather, comes before the torches of the world.
		local room = (if o.mine then 1.2 else SHARE[kind] or 1) * (if Comfort.light then 0.5 else 1)
		if calls >= MOST_CALLS * room or dots >= MOST_DOTS * room then
			return NOTHING
		end
	else
		light = false
	end
	local noise = if o.sound ~= false then sound(effect.sound, if base then where else frame.Position) else nil

	local rig = take(name)
	look(rig, o)
	calls += rig.calls
	dots += rig.dots
	local lasting = effect.holds ~= nil
	local way = (goal - frame.Position).Magnitude
	local travel = if effect.speed then way / effect.speed else effect.travel or 0
	local pace = if o.time and effect.strike then o.time / effect.strike else 1
	local starts, fired, on = {}, {}, {}
	for i, layer in rig.layers do
		local at, late = layer.x.At, layer.x.Late or 0
		fired[i], on[i] = 0, false
		if at == "end" then
			starts[i] = {}
		elseif type(at) == "table" then
			local times = {}
			for k, one in at do
				times[k] = (one + late) * pace
			end
			starts[i] = times
		else
			starts[i] = { ((if at == "hit" then travel else at or 0) + late) * pace }
		end
	end
	local follow = o.follow
	if follow == nil then
		follow = kind ~= "hit" and kind ~= "warn"
	end
	local handle: Handle = { playing = true } :: any
	local run: Run = {
		rig = rig, effect = effect, began = Clock.now, light = light, lasting = lasting, handle = handle, order = #runs + 1,
		frame = frame, base = if follow and not (o.to and not lasting) then base else nil, goalBase = goalBase, goal = goal,
		turned = if o.to and o.normal then upright(Vector3.zero, frame.LookVector, o.normal) else nil,
		travel = travel, arc = if effect.speed then (effect.arc or 0) * way / (effect.speed * effect.travel) * math.min(scale, 1) else 0,
		starts = starts, fired = fired, on = on, pace = pace, time = if lasting then o.time else nil, stopped = nil, over = math.huge, landed = o.landed,
		fade = 1, follows = false, noise = noise, body = body, folder = folder, move = move,
		floor = function(at)
			local character = Players.LocalPlayer and Players.LocalPlayer.Character
			return EffectParts.floor(at, { folder :: Instance, body or folder, character or folder })
		end,
	}
	if not lasting then
		run.over = ending(run)
	end
	function handle.stop(_self)
		halt(run, math.max(0, Clock.now - run.began))
	end
	function handle.aim(_self, to)
		if typeof(to) == "Vector3" then
			run.goalBase = function()
				return to
			end
		else
			local see = track(to :: Instance, true)
			run.goalBase = function()
				local at = see()
				return if at then at.Position else nil
			end
		end
	end
	if effect.lands and o.sound ~= false then
		local before = run.landed
		run.landed = function()
			sound(effect.lands, run.goal)
			if before then
				before()
			end
		end
	end
	put(run, 0)
	table.insert(runs, run)
	if rig.warm then
		step(run, Clock.now)
	end
	return handle
end

-- Makes rigs before they are needed, for instance while the world loads: the first explosion then comes without a pause.
function Effects.prepare(names: { string })
	prepareOnce()
	for _, name in names do
		if list[name] and not pool[name] then
			local rig = build(name)
			look(rig, {})
			rig.rest = Clock.real + 60
			pool[name] = { rig }
		end
	end
end

function Effects.stopAll()
	for _, run in runs do
		run.handle:stop()
	end
end

-- For tests and for measuring: how many effects run and what they cost at most.
function Effects.count(): { running: number, calls: number, particles: number, idle: number }
	local idle = 0
	for _, rigs in pool do
		idle += #rigs
	end
	return { running = #runs, calls = calls, particles = dots, idle = idle }
end

function Effects.has(name: string): boolean
	return list[name] ~= nil
end

-- Listens to the messages of the server. own = effects of the game itself, written like those of the list; the server gives
-- EffectsRelay.start the same table, so that both count the names in the same order.
function Effects.start(own: { [string]: any }?)
	prepareOnce()
	EffectsWire.add(own)
	local lines = EffectsWire.lines()
	local function hear(message: buffer, thing: Instance?)
		local got = EffectsWire.read(message)
		if got then
			local options: any = got.options
			options.others = true
			if thing and thing:IsA("PVInstance") then
				Effects.play(got.name, thing, options)
			else
				Effects.play(got.name, got.at, options)
			end
		end
	end
	lines.kitEffect:listen(hear)
	lines.kitWarning:listen(hear)
end

return Effects
