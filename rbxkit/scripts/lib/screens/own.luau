--!strict
-- Shows the screens of a game with sample values in place of a server, for rbx screens. Never part of a game.
--
-- It starts every module in src/ReplicatedStorage/Client/Screens (Hud first), then shows the HUD and each window that was made
-- with UI.window. Nothing is sent: messages go nowhere, and the save of the player comes from Data/Template with some money in it.
-- What a game wants to show besides that stands in tests/screens.luau:
--   return {
--       data = { coins = 320, fish = { perch = 4 } },                                   -- values of the save
--       show = { full = function(UI) UI.toast("Your basket is full", "bad") end },      -- more screens, by name
--   }

local ReplicatedStorage = game:GetService("ReplicatedStorage")

-- Messages go nowhere here. This comes before everything else, because the modules below ask Net for their messages at once.
local Net = require("@game/ReplicatedStorage/Kit/Net") :: any
local LINE = {
	listen = function() end, send = function() end, sendAll = function() end, sendNear = function() end,
	askAsync = function() return false end,
}
Net.define = function(list: { [string]: any })
	local lines = {}
	for name in list do
		lines[name] = LINE
	end
	return lines
end

local MyData = require("@game/ReplicatedStorage/Kit/Client/MyData") :: any
local Shared = require("@game/ReplicatedStorage/ScreensShared")
local Style = require("@game/ReplicatedStorage/Shared/Config/Style") :: any
local UI = require("@game/ReplicatedStorage/Kit/Client/UI") :: any
local Windows = require("@game/ReplicatedStorage/Kit/Client/Interface/Windows") :: any

local Own = {}

--------------------------------------------------------------------------------------------------- the save of the player

local function look(path: string): any
	local at: any = game
	for _, word in string.split(path, "/") do
		at = if at == game then (game :: any):GetService(word) else at:FindFirstChild(word)
		if not at then
			return nil
		end
	end
	local ok, value = pcall(require, at)
	return if ok then value else nil
end

local sample = look("ReplicatedStorage/ScreensSample") or {}
local data: { [string]: any } = {}
do
	local money = { 1284, 37, 12 }
	local template = look("ServerScriptService/Data/Template") or {}
	local names = {}
	for name in template do
		table.insert(names, name)
	end
	table.sort(names)
	for _, name in names do
		local value = template[name]
		data[name] = if value == 0 and #money > 0 then table.remove(money, 1) else value
	end
	for name, value in sample.data or {} do
		data[name] = value
	end
end
MyData.ready = function() return true end
MyData.readyAsync = function() return true end
MyData.get = function(name: string) return data[name] end
MyData.watch = function(name: string, see: (any, any) -> ())
	task.spawn(see, data[name], nil)
	return function() end
end

--------------------------------------------------------------------------------------------------- the game

local started = false
local function start()
	if started then
		return
	end
	started = true
	UI.start(Style)
	local client = ReplicatedStorage:FindFirstChild("Client")
	local folder = client and client:FindFirstChild("Screens")
	local modules = if folder then folder:GetChildren() else {}
	table.sort(modules, function(a, b)
		if (a.Name == "Hud") ~= (b.Name == "Hud") then
			return a.Name == "Hud"
		end
		return a.Name < b.Name
	end)
	for _, module in modules do
		if module:IsA("ModuleScript") then
			local ok, problem = pcall(function()
				local screen = (require :: any)(module)
				if type(screen) == "table" and screen.start then
					screen.start()
				end
			end)
			if not ok then
				warn(`@fault Screens/{module.Name}.luau: {problem}`)
			end
		end
	end
end

function Own.names(): { string }
	start()
	local names = { "hud" }
	for _, name in UI.windows() do
		table.insert(names, name)
	end
	local own = {}
	for name in sample.show or {} do
		table.insert(own, name)
	end
	table.sort(own)
	for _, name in own do
		table.insert(names, name)
	end
	return names
end

function Own.show(name: string)
	start()
	while UI.current() do
		UI.close()
	end
	if name == "hud" then
		return
	elseif sample.show and sample.show[name] then
		Windows.asked() -- as if the player had pressed the button: UI.open in there opens
		sample.show[name](UI)
	else
		Windows.asked()
		UI.open(name)
	end
end

return Shared.story(Own, Style.id == "lantern" or Style.id == "neon")
