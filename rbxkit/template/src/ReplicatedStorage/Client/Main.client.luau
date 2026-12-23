--!strict
-- The one script on the player's device. It starts controllers and screens in this order. When one of them fails, the others
-- go on: a missing sound is no reason to stand in front of a dead screen. The fault stands in the output, rbx play finds it.
if not game:IsLoaded() then
	game.Loaded:Wait() -- loading files by path does not wait for them, so the whole place has to be here first
end

local Loading = require("@game/ReplicatedStorage/Kit/Client/Loading")
local MyData = require("@game/ReplicatedStorage/Kit/Client/MyData")
local Style = require("@game/ReplicatedStorage/Shared/Config/Style")
local UI = require("@game/ReplicatedStorage/Kit/Client/UI")

-- The order. A new one: its file into Controllers or Screens, its name in here.
local ORDER = { "Screens/Hud", "Controllers/World", "Controllers/Coins", "Controllers/Light" }

Loading.add("Your save", function()
	MyData.readyAsync(45)
end)
UI.start(Style :: any)

local folder = script.Parent :: any
for _, path in ORDER do
	local at = string.split(path, "/")
	local ok, problem = pcall(function()
		local part = (require :: any)(folder[at[1]][at[2]])
		part.start()
	end)
	if not ok then
		warn(`[Main] {path} did not start: {problem}`)
	end
end

if not MyData.readyAsync(45) then
	UI.toast("Your save is still opening. If this stays, please join again.", "bad")
end
