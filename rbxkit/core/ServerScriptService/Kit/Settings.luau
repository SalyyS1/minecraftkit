--!strict
-- @part settings | options a player may change himself: a list of allowed names, everything else is refused | needs checks, playerdata
--
--	Settings.start({ music = { start = 0.5, check = Net.number(0, 1) }, shake = { start = true, check = Net.flag() } })
--	Messages.setting:listen(function(player, name, value) Settings.set(player, name, value) end)
--	    setting = { from = "client", rate = 4, args = { Net.id(24), Net.either(Net.flag(), Net.number(0, 1), Net.id(24)) } }
--	Settings.get(player, "music")      -- on the server; on the device: MyData.get("settings").music
--
-- This is the only message of a game that writes into a save, and it can reach nothing but these names. A list of what is
-- forbidden would have one hole for every typing mistake; in a list of what is allowed a typing mistake only closes a door.
-- The template needs `settings = {}`.
local Checks = require("@game/ReplicatedStorage/Kit/Checks")
local PlayerData = require("./PlayerData")

export type Option = { start: any, check: Checks.Check }

local Settings = {}
local options: { [string]: Option } = {}

function Settings.get(player: Player, name: string): any
	local option = options[name]
	if not option then
		error(`there is no setting "{name}"`, 2)
	end
	local data = PlayerData.get(player)
	local value = data and data.settings[name]
	return if value ~= nil and option.check.test(value) then value else option.start
end

function Settings.set(player: Player, name: string, value: any): boolean
	local option = options[name]
	if not option or not option.check.test(value) then
		return false
	end
	return (PlayerData.update(player, function(data)
		data.settings[name] = value
	end))
end

function Settings.start(given: { [string]: Option })
	for name, option in given do
		if not option.check.test(option.start) then
			error(`Settings: the start value of "{name}" does not pass its own check`)
		end
	end
	options = given
	PlayerData.need("settings", {}, "Settings")
	PlayerData.onLoaded(function(player)
		PlayerData.update(player, function(data) -- the device finds every option, also those that are new
			for name, option in given do
				if data.settings[name] == nil then
					data.settings[name] = option.start
				end
			end
		end)
	end)
end

return Settings
