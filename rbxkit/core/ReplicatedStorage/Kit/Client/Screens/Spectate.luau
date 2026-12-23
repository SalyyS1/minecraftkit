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

function Spectate.stop()
	for _, link in links do
		link:Disconnect()
	end
	table.clear(links)
	if bar then
		bar:Destroy()
		bar = nil
	end
	local camera, own = Workspace.CurrentCamera, body(Players.LocalPlayer)
	if camera and own then
		camera.CameraSubject = own
	end
end

function Spectate.start(plan: Plan)
	Spectate.stop()
	local seen: Player? = nil
	local middle, room = Core.dock()
	local width = math.min(318, room)
	local frame: Frame = Core.make("Frame", { Name = "Spectate", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0, middle, 1, -16), Size = UDim2.fromOffset(width, 56), Parent = Core.layer("Hud") })
	bar = frame
	local look = Skins.now().plate(frame)
	local name = Basic.text("", { name = "PlayerName", size = "lead", strong = true, color = look.text, outline = look.outline, align = "center", width = width - 130, height = 24, raw = true })
	name.Position, name.AnchorPoint, name.Parent = UDim2.new(0.5, 0, 0, 7), Vector2.new(0.5, 0), frame
	local note = Basic.text(plan.note or "You watch", { name = "Status", size = "tiny", color = look.text, align = "center", width = width - 130, height = 14 })
	note.Position, note.AnchorPoint, note.TextTransparency, note.Parent = UDim2.new(0.5, 0, 1, -8), Vector2.new(0.5, 1), 0.25, frame

	local function to(step: number)
		local list = plan.players()
		if #list == 0 then
			name.Text, seen = "Nobody is left", nil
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
		local button = Basic.iconButton({ icon = icon, kind = "main", size = 44, reach = true, name = icon, press = function()
			to(side)
		end })
		button.AnchorPoint, button.Position, button.Parent = Vector2.new(0.5, 0.5), UDim2.new(if side < 0 then 0 else 1, side * -33, 0.5, 0), frame
	end
	if plan.leave then
		local out = Basic.button({ text = "Back to the lobby", kind = "plain", width = 190, height = 44, press = function()
			Spectate.stop();
			(plan.leave :: any)()
		end })
		out.AnchorPoint, out.Position, out.Parent = Vector2.new(0.5, 1), UDim2.new(0.5, 0, 0, -8), frame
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
