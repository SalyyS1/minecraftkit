--!strict
-- @part carrylook | how things with a strap look on the device: bent under it, down in a short bow, crooked and slowly upright again | needs clock, feel, motion
--
--	CarryLook.start()                          -- once, when the server uses Carry
--	CarryLook.shake(model)                     -- it shakes its head: not here
--
-- The server says only until when a thing leans (attribute LeansUntil). The leaning is the clock: nobody needs a bar or a number.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local Clock = require("./Clock")
local Feel = require("./Feel")
local Motion = require("./Motion")

local CarryLook = {}
local LEAN = math.rad(7)
local DOWN, BOW = 0.14, 2.5 -- seconds from the back to the ground, and how many studs higher it goes on the way

type Leaning = { home: CFrame, till: number, long: number }
type Falling = { from: CFrame, to: CFrame, at: number }
local leaning: { [Model]: Leaning } = {}
local falling: { [Model]: Falling } = {}
local carried: { [Model]: CFrame } = {} -- where it was seen last on a back

local function posture(player: Player)
	local character = player.Character
	if character then
		local ok, body = pcall(Motion.on, character)
		if ok then
			body:hold(if Motion.has("haul") then "haul" else "carry", player:GetAttribute("Carries") ~= nil)
		end
	end
end

local function watchPlayer(player: Player)
	player:GetAttributeChangedSignal("Carries"):Connect(function()
		posture(player)
	end)
	player.CharacterAppearanceLoaded:Connect(function()
		posture(player)
	end)
	posture(player)
end

local function look(model: Model)
	local till = model:GetAttribute("LeansUntil")
	local now = workspace:GetServerTimeNow()
	if type(till) == "number" and till > now + 0.05 then
		local old, way = leaning[model], falling[model]
		leaning[model] = { home = if way then way.to elseif old then old.home else model:GetPivot(), till = till, long = till - now }
	end
end

-- The server puts it down in one step. Here it goes from the back to the ground in a short bow.
local function down(model: Model)
	local from = carried[model]
	if model:GetAttribute("CarriedBy") then
		carried[model], falling[model], leaning[model] = model:GetPivot(), nil, nil
	elseif from then
		carried[model] = nil
		local to = model:GetPivot()
		if (to.Position - from.Position).Magnitude < 15 then -- farther: it was saved, it simply stands there
			falling[model] = { from = from, to = to, at = Clock.now }
		end
	end
end

local function watchModel(model: Instance)
	if model:IsA("Model") then
		model:GetAttributeChangedSignal("CarriedBy"):Connect(function()
			down(model)
		end)
		down(model)
		model:GetAttributeChangedSignal("LeansUntil"):Connect(function()
			look(model)
		end)
		look(model)
	end
end

local function step()
	local now = workspace:GetServerTimeNow()
	for model in carried do
		if model.Parent == nil then
			carried[model] = nil
		else
			carried[model] = model:GetPivot()
		end
	end
	for model, one in falling do
		local share = math.min(1, (Clock.now - one.at) / DOWN)
		if model.Parent == nil then
			falling[model] = nil
		else
			model:PivotTo(one.from:Lerp(one.to, share) + Vector3.new(0, math.sin(share * math.pi) * BOW, 0))
			if share >= 1 then
				falling[model] = nil
			end
		end
	end
	for model, one in leaning do
		if falling[model] then
			continue
		end
		local left = (one.till - now) / one.long
		if left <= 0 or model.Parent == nil or model:GetAttribute("CarriedBy") then
			leaning[model] = nil
			if model.Parent and not model:GetAttribute("CarriedBy") then
				model:PivotTo(one.home)
			end
		else
			-- stays crooked for most of the time, trembles, and comes up at the end
			local lean = LEAN * math.min(1, left * 3) + math.sin(now * 34) * 0.008 * left
			model:PivotTo(one.home * CFrame.Angles(0, 0, lean))
		end
	end
end

function CarryLook.shake(model: Model)
	Feel.wobble(model, 0.35, 0.6)
end

function CarryLook.start()
	for _, player in Players:GetPlayers() do
		watchPlayer(player)
	end
	Players.PlayerAdded:Connect(watchPlayer)
	for _, model in CollectionService:GetTagged("Carry") do
		watchModel(model)
	end
	CollectionService:GetInstanceAddedSignal("Carry"):Connect(watchModel)
	Clock.each(step, 12)
end

return CarryLook
