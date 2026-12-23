--!strict
-- @part screens/settings | sound, camera shake, effects of others, one row each, a way back to the usual values, kept with the player | needs ui, layout, mydata
--
--   Settings.start{ save = function(id, value) Messages.setting:send(id, value) end }     -- the usual rows
--   Settings.start{ rows = { { id = "music", text = "Music", kind = "slider", value = 0.6 } } }
--   Settings.start{ leave = { text = "Leave the round", press = fn } }        -- one more button in the head
--   Settings.get("shake")      Settings.watch("music", function(value) … end)     -- runs at once and after each change
--
-- Answers: how do I make it quieter, calmer or clearer for me?
-- What a row means is done by the part that owns it: Sounds watches "music" and "effects", Feel watches "shake".
-- Saved values come from MyData.get("settings"), a table with the same names.

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Layout = require("../Interface/Layout")
local Lists = require("../Interface/Lists")
local Sizes = require("../Interface/Sizes")
local Windows = require("../Interface/Windows")

local Settings = {}

export type Row = {
	id: string,
	text: string,
	icon: string?,
	kind: string, -- "slider", "switch", "choice"
	value: any,
	list: { { text: string, value: any } }?, -- for "choice"
	about: string?,
}
export type Plan = { title: string?, rows: { Row }?, save: ((string, any) -> ())?, key: string?, leave: { text: string, press: () -> () }? }

local USUAL: { Row } = {
	{ id = "music", text = "Music", icon = "music", kind = "slider", value = 0.6 },
	{ id = "effects", text = "Sounds", icon = "sound", kind = "slider", value = 0.8 },
	{ id = "shake", text = "Screen shake", icon = "camera", kind = "choice", value = 1, list = { { text = "Full", value = 1 }, { text = "Half", value = 0.5 }, { text = "Off", value = 0 } } },
	{ id = "others", text = "Effects of others", icon = "people", kind = "switch", value = true, about = "Off helps an old phone" },
	{ id = "numbers", text = "Hit numbers", icon = "target", kind = "switch", value = true },
}

local values: { [string]: any } = {}
local seers: { [string]: { (any) -> () } } = {}

function Settings.get(id: string): any
	return values[id]
end

function Settings.watch(id: string, see: (any) -> ())
	seers[id] = seers[id] or {}
	table.insert(seers[id], see)
	if values[id] ~= nil then
		see(values[id])
	end
end

local function put(id: string, value: any)
	values[id] = value
	local comfort = Core.neighbour("Comfort") -- sounds, effects and the camera ask there
	if comfort then
		comfort.set(id, value)
	end
	for _, see in seers[id] or {} do
		task.spawn(see, value)
	end
end

function Settings.start(plan: Plan?)
	local p: Plan = plan or {}
	local rows = p.rows or USUAL
	local parts: { [string]: Instance } = {}
	for _, row in rows do
		put(row.id, row.value)
	end
	local shown: { [string]: TextLabel } = {}
	local back: Instance? = nil
	local function percent(value: number): string
		return tostring(math.floor(value * 100 + 0.5))
	end
	-- "Reset" is only worth pressing when something is not as usual
	local function see()
		local other = false
		for _, row in rows do
			other = other or values[row.id] ~= row.value
			if shown[row.id] then
				shown[row.id].Text = if row.kind == "slider" then percent(values[row.id]) elseif values[row.id] then "on" else "off"
			end
		end
		if back then
			(back :: TextButton).Visible = other
		end
	end
	local function change(id: string, value: any)
		put(id, value)
		see()
		if p.save then
			p.save(id, value)
		end
	end
	local function show(row: Row, value: any)
		local part = parts[row.id]
		if part and row.kind == "choice" then
			for place, choice in row.list or {} do
				if choice.value == value then
					Core.set(part, tostring(place))
				end
			end
		elseif part then
			Core.set(part, value)
		end
	end
	local high = Core.HEAD + 12 + Core.IN + #rows * (Core.least() + 1) + 9
	Windows.window({
		name = "Settings", title = p.title or "Settings", icon = "gear", key = p.key, width = Sizes.of("settings").width, height = high,
		head = function()
			local reset = Basic.button({ text = "Reset", name = "Reset", kind = "plain", width = 92, slim = true, size = "text", press = function()
				for _, row in rows do
					if values[row.id] ~= row.value then
						change(row.id, row.value)
						show(row, row.value)
					end
				end
			end })
			back = reset
			local leave = p.leave
			local out = if leave then Basic.button({ text = leave.text, name = "Leave", kind = "plain", width = 160, slim = true, size = "text", press = leave.press }) else nil
			return { reset, out :: any }
		end,
		body = function(body)
			local list = {}
			for i, row in rows do
				local part, value = nil, nil
				if row.kind == "slider" then
					value = percent(values[row.id])
					part = Basic.slider({ name = row.id, value = values[row.id], usual = row.value, width = 206, change = function(now)
						change(row.id, now)
					end })
				elseif row.kind == "switch" then
					value = if values[row.id] then "on" else "off"
					part = Basic.switch({ name = row.id, on = values[row.id], change = function(now)
						change(row.id, now)
					end })
				else
					local tabs, now, wide = {}, "1", math.max(66, Core.finger())
					for place, choice in row.list or {} do
						table.insert(tabs, { name = tostring(place), text = choice.text })
						if choice.value == values[row.id] then
							now = tostring(place)
						end
					end
					part = Basic.tabs({ name = row.id, list = tabs, chosen = now, width = wide, change = function(place)
						change(row.id, (row.list :: any)[tonumber(place) :: number].value)
					end })
					part.Size = UDim2.fromOffset(#tabs * (wide + Core.GAP) - Core.GAP, Core.least())
				end
				parts[row.id] = part
				local line, label = Layout.setting(row.text, part, value, row.about)
				shown[row.id] = label :: any
				line.LayoutOrder = i
				table.insert(list, line)
			end

			Lists.scroll(list, 0, "Rows").Parent = body
			see()
		end,
	})
	Core.follow("settings", function(saved)
		if type(saved) ~= "table" then
			return -- a new player: the usual values hold
		end
		for _, row in rows do
			local value = saved[row.id]
			if value ~= nil and value ~= values[row.id] then
				put(row.id, value)
				show(row, value)
			end
		end
		see()
	end)
end

return Settings
