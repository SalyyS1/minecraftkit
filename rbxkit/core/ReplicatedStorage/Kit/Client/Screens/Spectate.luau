--!strict
-- @part screens/spectate | watch the others after your own round is over: arrows, a name, a way back | needs ui
--
--   Spectate.start{ players = function() return { player, … } end, leave = function() … end }      -- who is still in the round
--   Spectate.stop()
-- Answers: how is it going without me, and how do I get back?
-- The camera only gets another subject, so walking players are followed as the own one is. A player who drops out is skipped.

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Skins = require("../Interface/Skin")

local Spectate = {}

export type Plan = { players: () -> { Player }, leave: (() -> ())?, note: string? }

local bar: Frame? = nil
local links: { RBXScriptConnection } = {}

local function body(player: Player?): Humanoid?
	local character = player and player.Character
	return character and character:FindFirstChildOfClass("Humanoid") or nil
end

-- The own next step means nothing while one watches the others.
local function goal(is: boolean)
	local line = Core.layer("Bar"):FindFirstChild("Goal")
	if line and line:IsA("GuiObject") then
		line.Visible = is
	end
end

function Spectate.stop()
	for _, link in links do
		link:Disconnect()
	end
	table.clear(links)
	if bar then
		bar:Destroy()
		bar = nil
		goal(true)
	end
	local camera, own = Workspace.CurrentCamera, body(Players.LocalPlayer)
	if camera and own then
		camera.CameraSubject = own
	end
end

function Spectate.start(plan: Plan)
	Spectate.stop()
	local seen: Player? = nil
	local reach = math.max(44, Core.finger())
	local width = math.clamp(Core.device.units.X - 2 * reach - 416, 150, 260) -- money and friends stand at both sides
	local whole = width + 2 * (reach + Core.GAP)
	local frame: Frame = Core.box(whole, nil, { Name = "Spectate", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, if Core.device.small then 4 else 12), Size = UDim2.new(0, whole, 1, if Core.device.small then -4 else -12), Parent = Core.layer("Hud") })
	bar = frame
	goal(false)
	local plate = Core.make("Frame", { Name = "Watched", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.fromScale(0.5, 0), Size = UDim2.fromOffset(width, 50), Parent = frame })
	local look = Skins.now().plate(plate)
	local note = Basic.text(plan.note or "You watch", { name = "Status", size = "small", color = look.text, outline = look.outline, align = "center" })
	note.AutomaticSize, note.Position, note.Size, note.ZIndex, note.Parent = Enum.AutomaticSize.None, UDim2.fromOffset(8, 4), UDim2.new(1, -16, 0, 17), 3, plate
	local name = Basic.text("", { name = "PlayerName", size = "lead", strong = true, color = look.text, outline = look.outline, align = "center", raw = true })
	name.AutomaticSize, name.TextTruncate, name.Position, name.Size, name.ZIndex, name.Parent = Enum.AutomaticSize.None, Enum.TextTruncate.AtEnd, UDim2.fromOffset(8, 22), UDim2.new(1, -16, 0, 25), 3, plate

	local function to(step: number)
		local list = plan.players()
		for _, side in { "left", "right" } do -- with one player there is nothing to turn to
			local arrow = frame:FindFirstChild(side)
			if arrow and arrow:IsA("GuiObject") then
				arrow.Visible = #list > 1
			end
		end
		if #list == 0 then
			name.Text, note.Text, seen = "Nobody is left", "The round is over", nil
			return
		end
		local at = (table.find(list, seen :: any) or 0) + step
		seen = list[(at - 1) % #list + 1]
		name.Text = (seen :: Player).DisplayName
		local camera, human = Workspace.CurrentCamera, body(seen)
		if camera and human then
			camera.CameraSubject = human
		end
	end
	for side, icon in { [-1] = "left", [1] = "right" } do
		local button = Basic.iconButton({ icon = icon, kind = "plain", size = 47, reach = true, name = icon, press = function()
			to(side)
		end })
		button.AnchorPoint, button.Position, button.Parent = Vector2.new(0.5, 0.5), UDim2.new(if side < 0 then 0 else 1, side * -reach / 2, 0, 25), frame
	end
	if plan.leave then
			local middle, room = Core.dock()
		local out = Basic.button({ text = "Back to the lobby", name = "Back to the lobby", kind = "plain", width = math.min(212, room), height = 50, press = function()
			Spectate.stop();
			(plan.leave :: any)()
		end })
		out.AnchorPoint, out.Position, out.Parent = Vector2.new(0.5, 1), UDim2.new(0.5, middle - Core.device.units.X / 2, 1, -12), frame
	end
	table.insert(links, UserInputService.InputBegan:Connect(function(input, taken)
		if not taken then
			if input.KeyCode == Enum.KeyCode.Q or input.KeyCode == Enum.KeyCode.ButtonL1 then
				to(-1)
			elseif input.KeyCode == Enum.KeyCode.E or input.KeyCode == Enum.KeyCode.ButtonR1 then
				to(1)
			end
		end
	end))
	table.insert(links, RunService.Heartbeat:Connect(function()
		if seen and (not (seen :: Player).Parent or not table.find(plan.players(), seen :: any)) then
			to(0)
		end
	end))
	to(1)
end

return Spectate
