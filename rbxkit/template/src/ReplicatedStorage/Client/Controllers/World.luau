--!strict
-- What lives by itself on this device: things with the tag Spin turn (the light of the lighthouse, the sails of a mill, the
-- rings of a reactor), platforms and bounce pads work, steps can be heard, and the place has its sound and its music.
-- Whoever decorates the world needs no code: the tag Spin with the attributes PerMinute and Axis ("X", "Y" or "Z") is enough.
local CollectionService = game:GetService("CollectionService")

local Clock = require("@game/ReplicatedStorage/Kit/Client/Clock")
local Footsteps = require("@game/ReplicatedStorage/Kit/Client/Footsteps")
local Movers = require("@game/ReplicatedStorage/Kit/Movers")
local Sounds = require("@game/ReplicatedStorage/Kit/Client/Sounds")
local Style = require("@game/ReplicatedStorage/Shared/Config/Style") :: any

local World = {}

local FAR = 450 -- studs; what is farther away stands still, nobody sees it turn
local AXES: { [string]: Vector3 } = { X = Vector3.xAxis, Y = Vector3.yAxis, Z = Vector3.zAxis }

type Turning = { home: CFrame, axis: Vector3, speed: number }
local turning: { [PVInstance]: Turning } = {}

local function add(thing: Instance)
	if thing:IsA("PVInstance") and not turning[thing] then
		local perMinute = thing:GetAttribute("PerMinute")
		turning[thing] = {
			home = thing:GetPivot(),
			axis = AXES[tostring(thing:GetAttribute("Axis"))] or Vector3.yAxis,
			speed = (if type(perMinute) == "number" then perMinute else 6) * math.pi / 30,
		}
	end
end

local function step()
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	local eye, now = camera.CFrame.Position, workspace:GetServerTimeNow() % 3600 -- the same for all players
	for thing, one in turning do
		if (one.home.Position - eye).Magnitude < FAR then
			thing:PivotTo(one.home * CFrame.fromAxisAngle(one.axis, now * one.speed))
		end
	end
end

function World.start()
	for _, thing in CollectionService:GetTagged("Spin") do
		add(thing)
	end
	CollectionService:GetInstanceAddedSignal("Spin"):Connect(add)
	CollectionService:GetInstanceRemovedSignal("Spin"):Connect(function(thing)
		turning[thing :: PVInstance] = nil
	end)
	Clock.each(step, 10)
	Movers.start()
	Footsteps.start()
	Sounds.start()
	for kind, play in { place = Sounds.place, music = Sounds.music } :: { [string]: (string?) -> () } do
		local name = `{kind}-{Style.id}`
		if Sounds.has(name) then
			play(name)
		end
	end
end

return World
