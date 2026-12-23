--!strict
-- @part sounds | plays sounds, music and the sound of a place: groups, variants, distance, ducking, mute | needs clock, comfort, sums
--
--	Sounds.play("coin", position)                   -- in the world, softer far away; without a place in both ears
--	local fire = Sounds.play("fire", torchPart)     -- loops go on until fire:stop() ; many torches cost no more than three
--	Sounds.music("music-day")                       -- fades over from the piece before; Sounds.music(nil) fades out
--	Sounds.place("place-island")                    -- the sound of the place, with quiet phases so that it never annoys
--	Sounds.mute("music", true)   Sounds.volume("effects", 0.5)        -- groups: music, ambience, effects, interface, voice
--	Sounds.start({ coin = { 1234, 1235 } })         -- asset numbers of the owner; they win over the free sounds of the store
--
-- Where a sound comes from: own upload, else a free sound of the Creator Store, else a file that ships with Roblox, else silence
-- (Sounds.silent() names those). It uses the audio objects (AudioPlayer, Wire, AudioEmitter), not the old Sound. Client only.
local ContentProvider = game:GetService("ContentProvider")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")
local Workspace = game:GetService("Workspace")
local Clock = require("./Clock")
local Comfort = require("./Comfort")
local List = require("./Lists/Sounds")
local Sums = require("./Sums")

export type Where = Vector3 | CFrame | Instance
export type Options = { volume: number?, speed: number?, fade: number? }
export type Handle = { playing: boolean, stop: (self: Handle, fade: number?) -> (), speed: (self: Handle, speed: number) -> (), volume: (self: Handle, volume: number) -> () }

type Source = { asset: string, speed: number, volume: number, region: { number }? }
type Voice = { asset: string, player: AudioPlayer, wire: Wire, emitter: AudioEmitter?, spot: Attachment?, busy: boolean, ends: number, rest: number }
type Run = {
	name: string, sound: any, where: Where?, voice: Voice?, source: Source?, handle: Handle, volume: number, speed: number,
	shown: number, goal: number, pace: number, last: boolean, due: number, breath: boolean,
}

local Sounds = {}

local NEAR, FAR = 10, 90 -- studs: full volume up to here, gone from there on
local MOST = 28 -- voices at the same time; the mixer of a phone gets into trouble far above that
local SAME = 3 -- loops of one kind that are heard at once: the nearest ones
local TWICE = 0.045 -- the same sound twice within this time is one sound (an effect and a script both asked for it)
local LATE = 0.35 -- a short sound that is still loading after this time stays away; a late click is worse than none
local PITCH, LOUD = { effects = 0.06, interface = 0.015 } :: { [string]: number }, 0.12

local own: { [string]: { string } } = {}
local broken: { [string]: boolean } = {}
local faders: { [string]: AudioFader } = {}
local levels: { [string]: number } = { music = 1, ambience = 1, effects = 1, interface = 1, voice = 1 }
local muted: { [string]: boolean } = {}
local side: AudioCompressor
local box: Folder
local idle: { [string]: { Voice } } = {}
local voices = 0
local runs: { Run } = {}
local before: { [string]: { at: number, pick: number, chain: number, last: number } } = {}
local ready = false
local song: Run?, scene: Run? = nil, nil
local chance = Random.new()
Sounds.heard = {} :: { string } -- the last 60 names, for tests and for looking after a play test

local NOTHING: Handle = table.freeze({ playing = false, stop = function() end, speed = function() end, volume = function() end }) :: any

----------------------------------------------------------------------------------------------- where it comes from

local function sources(name: string): { Source }
	local sound = List.sounds[name]
	local list: { Source } = {}
	for _, asset in own[name] or {} do
		if not broken[asset] then
			table.insert(list, { asset = asset, speed = 1, volume = 1 })
		end
	end
	if #list == 0 then
		for _, number in sound.store or {} do
			local asset = `rbxassetid://{string.format("%d", number)}`
			if not broken[asset] then
				table.insert(list, { asset = asset, speed = 1, volume = 1, region = sound.region })
			end
		end
	end
	if #list == 0 and sound.builtin then
		local b = sound.builtin
		table.insert(list, { asset = `rbxasset://sounds/{b.file}`, speed = b.speed or 1, volume = b.volume or 1, region = b.region })
	end
	return list
end

local function wire(from: Instance, to: Instance, pin: string?): Wire
	local one = Instance.new("Wire")
	one.SourceInstance, one.TargetInstance = from, to
	if pin then
		one.TargetName = pin
	end
	one.Parent = from
	return one
end

local function level(group: string): number
	return if muted[group] then 0 else levels[group] or 1
end

----------------------------------------------------------------------------------------------- voices

local function build(asset: string, world: boolean): Voice
	local player = Instance.new("AudioPlayer")
	player.Name, player.Asset = "Voice", asset
	local voice: Voice = { asset = asset, player = player, wire = nil :: any, busy = false, ends = 0, rest = 0 }
	if world then
		local spot, emitter = Instance.new("Attachment"), Instance.new("AudioEmitter")
		spot.Name = "SoundAttachment"
		emitter.Parent = spot
		voice.spot, voice.emitter = spot, emitter
		voice.wire = wire(player, emitter)
	end
	-- Fires when the file is there, and also when loading failed.
	player:GetPropertyChangedSignal("IsReady"):Connect(function()
		if not player.IsReady and ContentProvider:GetAssetFetchStatus(asset) == Enum.AssetFetchStatus.Failure then
			if not broken[asset] then
				broken[asset] = true
				warn(`The sound {asset} cannot be loaded in this game. The next source is used instead.`)
			end
		end
	end)
	player.Parent = box
	return voice
end

local function alive(voice: Voice): boolean
	return voice.player.Parent ~= nil and (voice.spot == nil or voice.spot.Parent == nil or voice.spot:IsDescendantOf(Workspace))
end

local function take(asset: string, world: boolean): Voice?
	local key = asset .. (if world then "@" else "")
	local list = idle[key]
	while list and #list > 0 do
		local voice = table.remove(list) :: Voice
		if alive(voice) then
			voices += 1
			return voice
		end
		voice.player:Destroy()
	end
	if voices >= MOST then
		return nil
	end
	voices += 1
	return build(asset, world)
end

local function give(voice: Voice)
	voices -= 1
	voice.busy = false
	voice.rest = Clock.real
	voice.player:Stop()
	if voice.spot and not voice.spot:IsDescendantOf(Workspace) then
		voice.player:Destroy() -- it was destroyed together with the thing it hung on
		return
	end
	local key = voice.asset .. (if voice.emitter then "@" else "")
	idle[key] = idle[key] or {}
	table.insert(idle[key], voice)
end

----------------------------------------------------------------------------------------------- places

local function spotOf(where: Where): Vector3?
	if typeof(where) == "Vector3" then
		return where
	elseif typeof(where) == "CFrame" then
		return where.Position
	elseif not (where :: Instance):IsDescendantOf(Workspace) then
		return nil
	elseif (where :: Instance):IsA("Attachment") then
		return (where :: Attachment).WorldPosition
	elseif (where :: Instance):IsA("PVInstance") then
		return (where :: PVInstance):GetPivot().Position
	end
	return nil
end

local function distance(at: Vector3): number
	local character = Players.LocalPlayer and Players.LocalPlayer.Character
	local camera = Workspace.CurrentCamera
	local near = if camera then (camera.CFrame.Position - at).Magnitude else 0
	return if character then math.min(near, (character:GetPivot().Position - at).Magnitude) else near
end

local function hang(voice: Voice, where: Where, sound: any)
	local spot, emitter = voice.spot :: Attachment, voice.emitter :: AudioEmitter
	local carrier: Instance? = nil
	if typeof(where) == "Instance" then
		if where:IsA("Attachment") or where:IsA("BasePart") then
			carrier = where
		elseif where:IsA("Model") then
			carrier = where.PrimaryPart or where:FindFirstChildWhichIsA("BasePart", true)
		end
	end
	emitter.DistanceAttenuationMode = Enum.DistanceAttenuationMode.InverseTapered
	emitter.DistanceAttenuationBounds = NumberRange.new(sound.near or NEAR, sound.far or FAR)
	if carrier and carrier:IsA("BasePart") then
		spot.CFrame = CFrame.identity
		spot.Parent = carrier
	else
		spot.Parent = Workspace.Terrain
		spot.WorldPosition = spotOf(where) or Vector3.zero
	end
end

----------------------------------------------------------------------------------------------- one sound that runs

local function loudness(run: Run): number
	local source = run.source :: Source
	local mine = run.volume * run.sound.volume * source.volume * run.shown
	return if run.voice and run.voice.emitter then mine * level(run.sound.group) else mine -- flat sounds pass the fader of their group
end

local function begin(run: Run, voice: Voice, source: Source)
	run.voice, run.source = voice, source
	voice.busy = true
	local player, sound = voice.player, run.sound
	player.Looping = sound.loop == true
	player.PlaybackRegion = if source.region then NumberRange.new(source.region[1], source.region[2]) else NumberRange.new(0, 60000)
	player.PlaybackSpeed = source.speed * run.speed
	player.Volume = math.clamp(loudness(run), 0, 10)
	if voice.emitter then
		hang(voice, run.where :: Where, sound)
	elseif not voice.wire or voice.wire.TargetInstance ~= faders[sound.group] then
		voice.wire = wire(player, faders[sound.group])
	end
	if sound.duck and not player:FindFirstChild("Duck") then
		wire(player, side, "Sidechain").Name = "Duck"
	end
	player.TimePosition = if source.region then source.region[1] else 0
	player:Play()
end

local function choose(name: string, list: { Source }): Source
	local memory = before[name]
	local pick = chance:NextInteger(1, #list)
	if #list > 1 and pick == memory.pick then
		pick = pick % #list + 1 -- never the same recording twice in a row
	end
	memory.pick = pick
	return list[pick]
end

local function halt(run: Run, fade: number?)
	run.last = true
	run.goal = 0
	run.pace = 1 / math.max(fade or 0.25, 0.01)
end

local function add(name: string, where: Where?, options: Options?): Run
	local o: Options = options or {}
	local handle: Handle = { playing = true } :: any
	local run: Run = {
		voice = nil :: Voice?, source = nil :: Source?, name = name, sound = List.sounds[name], where = where, handle = handle, volume = o.volume or 1, speed = o.speed or 1,
		shown = if o.fade then 0 else 1, goal = 1, pace = 1 / math.max(o.fade or 0.01, 0.01), last = false, due = Clock.real, breath = false,
	}
	function handle.stop(_self, fade)
		halt(run, fade)
	end
	function handle.speed(_self, speed)
		run.speed = speed
		if run.voice and run.source then
			run.voice.player.PlaybackSpeed = run.source.speed * speed
		end
	end
	function handle.volume(_self, volume)
		run.volume = volume
	end
	table.insert(runs, run)
	return run
end

local function drop(run: Run, i: number)
	table.remove(runs, i)
	run.handle.playing = false
	if run.voice then
		give(run.voice)
		run.voice = nil
	end
end

-- Many loops of one kind (torches, lava): only the nearest three get a voice, looked at twice a second.
local function sortLoops()
	local kinds: { [string]: { { run: Run, far: number } } } = {}
	for _, run in runs do
		if run.sound.loop and run.where then
			local at = spotOf(run.where)
			if not at then
				halt(run, 0.1) -- the thing is gone
			else
				kinds[run.name] = kinds[run.name] or {}
				table.insert(kinds[run.name], { run = run, far = distance(at) })
			end
		end
	end
	for name, list in kinds do
		table.sort(list, function(a: any, b: any)
			return a.far < b.far
		end)
		local reach = (List.sounds[name].far or FAR) * 1.1
		for i, one in list do
			local run = one.run
			if (i > SAME or one.far > reach) and not run.last then
				if run.voice then
					give(run.voice)
					run.voice = nil
				end
			elseif not run.voice then
				local choices = sources(name)
				local voice = if #choices > 0 then take(choices[1].asset, true) else nil
				if voice then
					run.shown = 0
					run.pace = 4
					begin(run, voice, choices[1])
				end
			end
		end
	end
end

local looked = 0
local function everyPicture(_dt: number, _now: number)
	local real = Clock.real
	if real - looked > 0.5 then
		looked = real
		sortLoops()
		for key, list in idle do
			for i = #list, 1, -1 do
				if real - list[i].rest > 40 then
					list[i].player:Destroy()
					if list[i].spot then
						(list[i].spot :: Attachment):Destroy()
					end
					table.remove(list, i)
				end
			end
			if #list == 0 then
				idle[key] = nil
			end
		end
	end
	for i = #runs, 1, -1 do
		local run = runs[i]
		local dt = math.min(real - run.due, 0.25)
		run.due = real
		if run.shown ~= run.goal then
			local way = run.goal - run.shown
			run.shown += math.clamp(way, -run.pace * dt, run.pace * dt)
		end
		local voice = run.voice
		if voice then
			local loud = loudness(run)
			if run.breath then -- the sound of a place comes and goes slowly
				loud *= 0.6 + 0.4 * Sums.wander(real / 24, 3)
			end
			if math.abs(voice.player.Volume - loud) > 0.002 then
				voice.player.Volume = math.clamp(loud, 0, 10)
			end
		end
		if run.last and run.shown <= 0 then
			drop(run, i)
		elseif not run.sound.loop then
			local player = voice and voice.player
			if not player or real > (voice :: Voice).ends then
				drop(run, i)
			elseif not player.IsReady and real > (voice :: Voice).ends - 20 + LATE then
				drop(run, i) -- still loading: too late for this time, the next one will be there
			elseif player.IsReady and not player.IsPlaying and real > (voice :: Voice).ends - 20 + 0.1 then
				drop(run, i)
			end
		end
	end
end

----------------------------------------------------------------------------------------------- the desk

-- Flat sounds: player, fader of the group, (compressor for music and place), master, ears. Sounds in the world go through an
-- emitter and the listener; Roblox makes the listener when SoundService.DefaultListenerLocation is Character or Camera.
local function prepareOnce()
	if ready then
		return
	elseif not RunService:IsClient() then
		error("Sounds plays on the device of a player. The server sends an effect or a message instead.", 3)
	end
	ready = true
	box = Instance.new("Folder")
	box.Name = "Mixer"
	box.Parent = SoundService
	local out, master = Instance.new("AudioDeviceOutput"), Instance.new("AudioFader")
	out.Name, master.Name = "Ears", "Master"
	out.Parent, master.Parent = box, box
	wire(master, out)
	side = Instance.new("AudioCompressor")
	side.Name = "Duck"
	side.Threshold, side.Attack, side.Release, side.Ratio = -30, 0.05, 0.4, 6
	side.Parent = box
	wire(side, master)
	for _, group in List.groups do
		local fader = Instance.new("AudioFader")
		fader.Name = group.id
		fader.Parent = box
		faders[group.id] = fader
		wire(fader, if group.ducks then side else master)
	end
	wire(faders.voice, side, "Sidechain")
	Comfort.watch("music", function(value)
		Sounds.volume("music", value / 0.6)
	end)
	Comfort.watch("effects", function(value)
		for _, group in { "effects", "interface", "ambience" } do
			Sounds.volume(group, value / 0.8)
		end
	end)
	Clock.each(everyPicture, 40)
	task.delay(2, function() -- no listener in this place: make one, otherwise nothing in the world is heard
		local camera, character = Workspace.CurrentCamera, Players.LocalPlayer and Players.LocalPlayer.Character
		if camera and not camera:FindFirstChildWhichIsA("AudioListener", true) and not (character and character:FindFirstChildWhichIsA("AudioListener", true)) then
			local listener = Instance.new("AudioListener")
			listener.Name = "Listener"
			listener.Parent = camera
			wire(listener, master)
		end
	end)
end

----------------------------------------------------------------------------------------------- for the game

function Sounds.play(name: string, where: Where?, options: Options?): Handle
	prepareOnce()
	local sound = List.sounds[name]
	if not sound then
		error(`There is no sound "{name}". The names stand in Kit/Client/Lists/Sounds; look at them with: rbx sounds`, 2)
	end
	local real = Clock.real
	local memory = before[name] or { at = -10, pick = 0, chain = 0, last = -10 }
	before[name] = memory
	if not sound.loop and real - memory.at < TWICE then
		return NOTHING
	end
	local at = if where and not sound.flat then spotOf(where) else nil
	if at and not sound.loop and distance(at) > (sound.far or FAR) * 1.1 then
		return NOTHING
	end
	memory.at = real
	table.insert(Sounds.heard, name)
	if #Sounds.heard > 60 then
		table.remove(Sounds.heard, 1)
	end
	if sound.loop then
		local run = add(name, if at then where else nil, options)
		if not at then
			local choices = sources(name)
			local voice = if #choices > 0 then take(choices[1].asset, false) else nil
			if voice then
				begin(run, voice, choices[1])
			end
		else
			looked = 0
		end
		return run.handle
	end
	local choices = sources(name)
	if #choices == 0 then
		return NOTHING
	end
	local source = choose(name, choices)
	local voice = take(source.asset, at ~= nil)
	if not voice then
		return NOTHING
	end
	local run = add(name, if at then where else nil, options)
	local shift = PITCH[sound.group] or 0
	run.speed *= 1 + chance:NextNumber(-shift, shift)
	run.volume *= 1 + chance:NextNumber(-LOUD, LOUD)
	if sound.chain then -- each coin in a row a little higher, a second of rest sets it back
		memory.chain = if real - memory.last < 1 then math.min(memory.chain + 1, 14) else 0
		memory.last = real
		run.speed = (options and options.speed or 1) * (1 + 0.05 * memory.chain)
	end
	voice.ends = real + 20
	begin(run, voice, source)
	return run.handle
end

local function change(old: Run?, name: string?, fade: number, breath: boolean): Run?
	if old then
		if name == old.name and not old.last then
			return old
		end
		halt(old, fade)
	end
	if not name then
		return nil
	end
	local sound = List.sounds[name]
	if not sound then
		error(`There is no sound "{name}". The names stand in Kit/Client/Lists/Sounds; look at them with: rbx sounds`, 3)
	end
	Sounds.play(name, nil, { fade = fade })
	local run = runs[#runs]
	run.breath = breath
	return run
end

-- One piece at a time. nil = silence.
function Sounds.music(name: string?, fade: number?)
	prepareOnce()
	song = change(song, name, fade or 1.5, false)
end

function Sounds.place(name: string?, fade: number?)
	prepareOnce()
	scene = change(scene, name, fade or 4, true)
end

local function apply(group: string)
	local fader = faders[group]
	if fader then
		fader.Volume = math.clamp(level(group), 0, 3)
	end
end

function Sounds.volume(group: string, volume: number)
	if levels[group] == nil then
		error(`There is no group "{group}": music, ambience, effects, interface, voice`, 2)
	end
	levels[group] = volume
	apply(group)
end

function Sounds.mute(group: string, on: boolean)
	if levels[group] == nil then
		error(`There is no group "{group}": music, ambience, effects, interface, voice`, 2)
	end
	muted[group] = on or nil
	apply(group)
end

-- Loads sounds before they are needed, for instance while the world loads: the first shot is then not silent.
function Sounds.prepare(names: { string })
	prepareOnce()
	for _, name in names do
		if List.sounds[name] then
			for _, source in sources(name) do
				local flat = List.sounds[name].flat or List.sounds[name].group == "interface"
				local key = source.asset .. (if flat then "" else "@")
				if not idle[key] then
					local voice = build(source.asset, not flat)
					voice.rest = Clock.real + 60
					idle[key] = { voice }
				end
			end
		end
	end
end

-- numbers = { coin = { 123, 124 }, ["music-day"] = 125 }: asset numbers of the owner. Sounds of the game itself get a table:
-- { roar = { ids = { 126 }, group = "effects", volume = 0.7, far = 200 } }
function Sounds.start(numbers: { [string]: any }?)
	prepareOnce()
	for name, value in numbers or {} do
		local ids = if type(value) == "table" then (value.ids or value) else { value }
		if type(value) == "table" and value.ids then
			List.sounds[name] = { group = value.group or "effects", volume = value.volume or 0.6, loop = value.loop, flat = value.flat, near = value.near, far = value.far, duck = value.duck, chain = value.chain }
		end
		if not List.sounds[name] then
			warn(`Shared/Config/Sounds names "{name}", but there is no such sound. A new one needs a table: \{ ids = \{ number \}, group = "effects" \}`)
			continue
		end
		own[name] = {}
		for _, id in ids do
			table.insert(own[name], if type(id) == "number" then `rbxassetid://{string.format("%d", id)}` else id)
		end
	end
end

-- Names of all sounds that nobody hears yet.
function Sounds.silent(): { string }
	local names = {}
	for name in List.sounds do
		if #sources(name) == 0 then
			table.insert(names, name)
		end
	end
	table.sort(names)
	return names
end

-- For tests and for measuring.
function Sounds.count(): { voices: number, running: number, music: string?, place: string? }
	return { voices = voices, running = #runs, music = if song and not song.last then song.name else nil, place = if scene and not scene.last then scene.name else nil }
end

function Sounds.has(name: string): boolean
	return List.sounds[name] ~= nil
end

return Sounds
