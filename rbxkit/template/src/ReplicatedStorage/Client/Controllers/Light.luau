--!strict
-- The landmark burns on every device while its attribute LitUntil lies in the future: a lamp on top, sparks, one great moment.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")

local Effects = require("@game/ReplicatedStorage/Kit/Client/Effects")
local Feel = require("@game/ReplicatedStorage/Kit/Client/Feel")

local Light = {}

local function top(landmark: Instance): Vector3
	if landmark:IsA("Model") then
		local frame, size = landmark:GetBoundingBox()
		return frame.Position + Vector3.new(0, size.Y / 2 - 3, 0)
	end
	return (landmark :: BasePart).Position
end

local function lightUp(landmark: Instance, seconds: number)
	local at = top(landmark)
	local holder = Instance.new("Part")
	holder.Name = "Fire"
	holder.Anchored, holder.CanCollide, holder.CanQuery, holder.CanTouch = true, false, false, false
	holder.Transparency = 1
	holder.Size = Vector3.one
	holder.CFrame = CFrame.new(at)
	local lamp = Instance.new("PointLight")
	lamp.Color = Color3.fromHex("FFC46A")
	lamp.Brightness = 6
	lamp.Range = 60
	lamp.Parent = holder
	holder.Parent = workspace
	if landmark:GetAttribute("LitBy") == Players.LocalPlayer.DisplayName then
		Feel.moment("win", at) -- my own great moment: camera, sound, sparks
	else
		Effects.play("win", at, { others = true })
	end
	task.delay(seconds, function()
		holder:Destroy()
	end)
end

local function watch(landmark: Instance)
	local shown = 0
	local function look()
		local till = landmark:GetAttribute("LitUntil")
		local left = if type(till) == "number" then till - workspace:GetServerTimeNow() else 0
		if left > 0.5 and till ~= shown then
			shown = till :: number
			lightUp(landmark, left)
		end
	end
	landmark:GetAttributeChangedSignal("LitUntil"):Connect(look)
	look()
end

function Light.start()
	for _, landmark in CollectionService:GetTagged("Landmark") do
		watch(landmark)
	end
	CollectionService:GetInstanceAddedSignal("Landmark"):Connect(watch)
end

return Light
