--!strict
-- The look of the coins on this device: they turn, a touched one jumps away at once with sound and sparks, and the ones this
-- player has are gone. The server counts. When it does not agree with a touch, the coin comes back after a moment.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")

local Clock = require("@game/ReplicatedStorage/Kit/Client/Clock")
local Config = require("@game/ReplicatedStorage/Shared/Config/Coins")
local Feel = require("@game/ReplicatedStorage/Kit/Client/Feel")
local Guide = require("@game/ReplicatedStorage/Kit/Client/Guide")
local MyData = require("@game/ReplicatedStorage/Kit/Client/MyData")

local Coins = {}

local TOUCH_RANGE = 5 -- studs from the middle of the body
local RETURN_AFTER = 2 -- seconds until a coin the server did not count shows itself again
local SPIN_RANGE = 90 -- studs; coins farther away stand still, they are a few pixels there

type Coin = { touch: BasePart, body: PVInstance, home: CFrame, parts: { BasePart }, lights: { Light }, hidden: boolean, since: number }
local coins: { [Instance]: Coin } = {}

local function show(coin: Coin, visible: boolean)
	if coin.hidden == not visible then
		return
	end
	coin.hidden = not visible
	for _, part in coin.parts do
		TweenService:Create(part, TweenInfo.new(if visible then 0.4 else 0.16), { LocalTransparencyModifier = if visible then 0 else 1 }):Play()
	end
	for _, light in coin.lights do
		light.Enabled = visible
	end
end

local function addCoin(touch: Instance)
	if not touch:IsA("BasePart") then
		return
	end
	local model = touch.Parent
	local body: PVInstance = if model and model:IsA("Model") and model.Name ~= "World" then model else touch
	local coin: Coin = { touch = touch, body = body, home = body:GetPivot(), parts = {}, lights = {}, hidden = false, since = 0 }
	for _, item in { body :: Instance, table.unpack(body:GetDescendants()) } do
		if item:IsA("BasePart") then
			table.insert(coin.parts, item)
		elseif item:IsA("Light") then
			table.insert(coin.lights, item)
		end
	end
	coins[touch] = coin
end

-- The arrow leads to the nearest coin, or to the landmark when none is left.
local target: Instance? = nil
local function point(coin: Coin?)
	local goal: Instance? = if coin then coin.touch elseif MyData.ready() then CollectionService:GetTagged("Goal")[1] else nil
	if goal ~= target then
		target = goal
		Guide.to(goal)
	end
end

local function step(_: number, now: number)
	local character = Players.LocalPlayer.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local place = if root then root.Position else workspace.CurrentCamera.CFrame.Position
	local found, ready = MyData.get("found") or {}, MyData.ready()
	local nearest: Coin?, least = nil, math.huge
	for _, coin in coins do
		local mine = found[coin.touch:GetAttribute("Id") or ""] == true
		if mine then
			show(coin, false)
			continue
		elseif coin.hidden then
			if now - coin.since > RETURN_AFTER then
				show(coin, true)
			end
			continue
		end
		local at = coin.home.Position
		local far = (at - place).Magnitude
		if far < SPIN_RANGE then
			local float = CFrame.new(0, math.sin(now * 2.2 + at.X) * 0.25, 0) * CFrame.Angles(0, now * 2.4 + at.Z, 0)
			coin.body:PivotTo(CFrame.new(at) * float * coin.home.Rotation)
		end
		if root and ready and far < TOUCH_RANGE then
			coin.since = now
			show(coin, false)
			Feel.moment("take", at, { number = Config.pays })
		elseif far < least then
			nearest, least = coin, far
		end
	end
	point(nearest)
end

function Coins.start()
	for _, touch in CollectionService:GetTagged("Coin") do
		addCoin(touch)
	end
	CollectionService:GetInstanceAddedSignal("Coin"):Connect(addCoin)
	CollectionService:GetInstanceRemovedSignal("Coin"):Connect(function(touch)
		coins[touch] = nil
	end)
	Clock.each(step, 10)
end

return Coins
