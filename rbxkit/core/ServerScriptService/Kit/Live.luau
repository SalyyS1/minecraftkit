--!strict
-- @part live | numbers and switches that the owner changes in Creator Hub while the game runs, without a new version | needs log
--
--	Live.start({ doubleCoins = false, codes = {}, dailyCoins = 50 })     -- every name with the value the game has without it
--	if Live.get("doubleCoins") then ... end                               -- never waits, never fails
--	Live.onChanged("doubleCoins", function(new) end)
--
-- The same names are made in Creator Hub > Configs (up to 1,000; a published change arrives within about a minute).
-- A value of the wrong kind is ignored and told: a text where a number belongs must not stop the game.
local ConfigService = game:GetService("ConfigService")
local Log = require("./Log")

local Live = {}
local defaults: { [string]: any } = {}
local values: { [string]: any } = {}
local calls: { { name: string, call: (new: any) -> () } } = {}

local function read(snapshot: ConfigSnapshot)
	for name, default in defaults do
		local ok, value = pcall(function()
			return snapshot:GetValue(name)
		end)
		if ok and value ~= nil and type(value) ~= type(default) then
			Log.warn("Live", `the config "{name}" is a {type(value)}, the game needs a {type(default)}`)
			value = nil
		end
		local new = if ok and value ~= nil then value else default
		if new ~= values[name] then
			values[name] = new
			for _, entry in calls do
				if entry.name == name then
					task.spawn(entry.call, new)
				end
			end
		end
	end
end

function Live.get(name: string): any
	if defaults[name] == nil then
		error(`Live knows no "{name}"; name it in Live.start with its usual value`, 2)
	end
	return values[name]
end

function Live.onChanged(name: string, call: (new: any) -> ())
	table.insert(calls, { name = name, call = call })
end

function Live.start(given: any)
	defaults, values = given, table.clone(given)
	task.spawn(function()
		local ok, snapshot = pcall(function()
			return ConfigService:GetConfigAsync()
		end)
		if not ok then
			-- normal without internet and in a place that was never published
			return Log.warn("Live", "no configs, the game uses its own values")
		end
		read(snapshot)
		snapshot.UpdateAvailable:Connect(function()
			snapshot:Refresh()
			read(snapshot)
		end)
	end)
end

return Live
