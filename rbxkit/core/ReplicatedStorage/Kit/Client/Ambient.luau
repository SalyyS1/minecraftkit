--!strict
-- @part ambient | what always goes on in a place: fires, smoke and portals from tags, weather around the camera, music and the sound of the place | needs clock, effects, sounds
--
--	Ambient.start({ place = "place-island", music = "music-island" })       -- once, in the client; also weather = "rain"
--	Ambient.weather("snow")                     -- rain, snow, motes; follows the camera, stays outside of houses; nil = clear
--
-- In the world, without code: the tag Effect and the attribute Effect = "torch" (chimney, portal, lava, fireflies, mist ...) on any
-- part or model. EffectRadius = 2.6 makes it bigger, EffectColor = a Color3 colours it. Whoever decorates places a camp fire so.
-- At most the ten nearest burn, so a village with fifty torches costs no more than a street.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local Workspace = game:GetService("Workspace")
local Clock = require("./Clock")
local Effects = require("./Effects")
local Sounds = require("./Sounds")

local Ambient = {}

local MOST, NEAR, FAR = 10, 80, 100 -- effects at once; studs at which one begins and ends
local OUTSIDE = { rain = true, snow = true } :: { [string]: boolean } -- these stop under a roof

type Mark = { thing: Instance, handle: any }
local marks: { [Instance]: Mark } = {}
local sky: { name: string, part: Part, handle: any, noise: any, inside: boolean }? = nil
local running = false

local function spot(thing: Instance): Vector3?
	if not thing:IsDescendantOf(Workspace) then
		return nil
	elseif thing:IsA("Attachment") then
		return thing.WorldPosition
	elseif thing:IsA("PVInstance") then
		return thing:GetPivot().Position
	end
	return nil
end

local function lookAtMarks(eye: Vector3)
	local list: { { mark: Mark, far: number } } = {}
	for _, mark in marks do
		local at = spot(mark.thing)
		if at then
			table.insert(list, { mark = mark, far = (at - eye).Magnitude })
		elseif mark.handle then
			mark.handle:stop()
			mark.handle = nil
		end
	end
	table.sort(list, function(a: any, b: any)
		return a.far < b.far
	end)
	for i, one in list do
		local mark = one.mark
		if mark.handle and (one.far > FAR or i > MOST + 3) then
			mark.handle:stop()
			mark.handle = nil
		elseif not (mark.handle and mark.handle.playing) and one.far < NEAR and i <= MOST then
			local thing = mark.thing
			local name = thing:GetAttribute("Effect")
			if type(name) == "string" and Effects.has(name) then
				mark.handle = Effects.play(name, thing, { radius = thing:GetAttribute("EffectRadius") :: any, color = thing:GetAttribute("EffectColor") :: any, follow = true })
			else
				warn(`{thing:GetFullName()} has the tag Effect, but its attribute Effect = {tostring(name)} is no effect. Names: rbx effects`)
				marks[thing] = nil
			end
		end
	end
end

local rays = RaycastParams.new()
rays.FilterType = Enum.RaycastFilterType.Exclude

local function roof(eye: Vector3): boolean
	local character = Players.LocalPlayer.Character
	rays.FilterDescendantsInstances = if character then { character } else {}
	local hit = Workspace:Raycast(eye, Vector3.new(0, 70, 0), rays)
	return hit ~= nil and (hit.Instance :: BasePart).Transparency < 0.9
end

local looked = 0
local function everyPicture()
	local camera = Workspace.CurrentCamera
	if not camera then
		return
	end
	local eye = camera.CFrame.Position
	local now = sky
	if now then
		local character = Players.LocalPlayer.Character
		local ground = if character then character:GetPivot().Position.Y - 3 else eye.Y - 6
		local ahead = camera.CFrame.LookVector * Vector3.new(1, 0, 1)
		now.part.CFrame = CFrame.new(Vector3.new(eye.X, ground, eye.Z) + ahead * 6)
	end
	if Clock.real - looked < 0.4 then
		return
	end
	looked = Clock.real
	lookAtMarks(eye)
	if now and not now.inside and not now.handle.playing then
		now.handle = Effects.play(now.name, now.part, { sound = false, mine = true }) -- there was no room for it before
	end
	if now and OUTSIDE[now.name] then
		local inside = roof(eye)
		if inside ~= now.inside then
			now.inside = inside
			if inside then
				now.handle:stop()
			else
				now.handle = Effects.play(now.name, now.part, { sound = false, mine = true })
			end
			if now.noise then
				now.noise:volume(if inside then 0.3 else 1) -- the rain is still to be heard on the roof
			end
		end
	end
end

local function run()
	if not running then
		running = true
		Clock.each(everyPicture, 18)
	end
end

function Ambient.weather(name: string?)
	run()
	local old = sky
	if old then
		if old.name == name then
			return
		end
		old.handle:stop()
		if old.noise then
			old.noise:stop(1.5)
		end
		local part = old.part
		task.delay(8, function()
			part:Destroy()
		end)
		sky = nil
	end
	if not name then
		return
	elseif not Effects.has(name) then
		error(`There is no weather "{name}": rain, snow, motes, fireflies, mist or an own effect that goes on`, 2)
	end
	local part = Instance.new("Part")
	part.Name, part.Size, part.Transparency = "Weather", Vector3.one * 0.1, 1
	part.Anchored, part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = true, false, false, false, false
	part.CFrame = (Workspace.CurrentCamera :: Camera).CFrame
	part.Parent = Workspace
	sky = {
		name = name, part = part, handle = Effects.play(name, part, { sound = false, mine = true }), inside = false,
		noise = if name == "rain" then Sounds.play("rain", nil, { fade = 1.5 }) elseif name == "snow" then Sounds.play("wind", nil, { fade = 2, volume = 0.5 }) else nil,
	}
end

function Ambient.start(o: { place: string?, music: string?, weather: string? }?)
	local options = o or {} :: any
	run()
	local function add(thing: Instance)
		marks[thing] = marks[thing] or { thing = thing, handle = nil }
	end
	CollectionService:GetInstanceAddedSignal("Effect"):Connect(add)
	CollectionService:GetInstanceRemovedSignal("Effect"):Connect(function(thing)
		local mark = marks[thing]
		marks[thing] = nil
		if mark and mark.handle then
			mark.handle:stop()
		end
	end)
	for _, thing in CollectionService:GetTagged("Effect") do
		add(thing)
	end
	if options.place then
		Sounds.place(options.place)
	end
	if options.music then
		Sounds.music(options.music)
	end
	if options.weather then
		Ambient.weather(options.weather)
	end
end

-- For tests and for measuring.
function Ambient.count(): { marks: number, burning: number, weather: string? }
	local all, on = 0, 0
	for _, mark in marks do
		all += 1
		if mark.handle and mark.handle.playing then
			on += 1
		end
	end
	return { marks = all, burning = on, weather = if sky then sky.name else nil }
end

return Ambient
