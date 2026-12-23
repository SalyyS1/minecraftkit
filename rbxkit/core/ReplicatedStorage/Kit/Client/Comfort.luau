--!strict
-- @part comfort | what this player and this device can take: calm motion, weak phone, volumes, camera shake | needs clock
-- One place that Effects, Sounds, Feel and CameraMoves ask. The settings window (Screens/Settings) writes here by itself.
--
--	Comfort.get("shake")               -- 1, 0.5 or 0
--	Comfort.set("music", 0.4)          -- music, effects, shake, others, numbers, rumble, quality ("auto", "full", "light")
--	Comfort.watch("music", function(value) ... end)       -- now and after each change
--	Comfort.light                      -- true: weak device, effects play their light version
--	Comfort.calm                       -- true: the player asked his system for less motion
--
-- It saves nothing: that is the work of the game (message to the server, PlayerData).
local GuiService = game:GetService("GuiService")
local Clock = require("./Clock")

local Comfort = { light = false, calm = GuiService.ReducedMotionEnabled, frame = 1 / 60 }
local values: { [string]: any } = { music = 0.6, effects = 0.8, shake = 1, others = true, numbers = true, rumble = true, quality = "auto" }
local seers: { [string]: { (any) -> () } } = {}

-- Since August 2026 Roblox does not thin out particles on weak phones any more (devforum 4834736), so the kit does it:
-- pictures slower than 22 ms for one second on average = light, back to full after five seconds below 18 ms.
local SLOW, FAST, PATIENCE = 0.022, 0.018, 5
local sum, count, good = 0, 0, 0

function Comfort.get(name: string): any
	return values[name]
end

function Comfort.watch(name: string, see: (value: any) -> ())
	local list = seers[name] or {}
	seers[name] = list
	table.insert(list, see)
	see(values[name])
end

function Comfort.set(name: string, value: any)
	if values[name] == value then
		return
	end
	values[name] = value
	if name == "quality" and value ~= "auto" then
		Comfort.light = value == "light"
	end
	for _, see in seers[name] or {} do
		task.spawn(see, value)
	end
end

-- For saving and loading in one go.
function Comfort.all(): { [string]: any }
	return table.clone(values)
end

-- How much of a shake or a camera move is left: 0 for calm motion.
function Comfort.motion(): number
	return if Comfort.calm then 0 else values.shake
end

-- Called by Clock with the real length of each picture.
function Comfort.measure(dt: number)
	sum += dt
	count += 1
	if sum < 1 then
		return
	end
	local frame = sum / count
	sum, count = 0, 0
	Comfort.frame = frame
	if values.quality ~= "auto" then
		return
	end
	if frame > SLOW then
		Comfort.light, good = true, 0
	elseif Comfort.light and frame < FAST then
		good += 1
		if good >= PATIENCE then
			Comfort.light, good = false, 0
		end
	else
		good = 0
	end
end

local last = 0
Clock.each(function()
	local now = Clock.real
	Comfort.measure(now - last)
	last = now
end, 0)

GuiService:GetPropertyChangedSignal("ReducedMotionEnabled"):Connect(function()
	Comfort.calm = GuiService.ReducedMotionEnabled
end)

-- The settings window keeps its own values; what it knows is copied here at once and after each change.
task.defer(function()
	local screens = script.Parent and script.Parent:FindFirstChild("Screens")
	local module = screens and screens:FindFirstChild("Settings")
	if module and module:IsA("ModuleScript") then
		local ok, settings = (pcall :: any)(require, module)
		if ok and type(settings) == "table" and settings.watch then
			for name in values do
				(settings :: any).watch(name, function(value: any)
					Comfort.set(name, value)
				end)
			end
		end
	end
end)

return Comfort
