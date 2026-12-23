--!strict
-- @part screens/settings | sound, camera shake, effects of others, one row each, kept with the player | needs ui, mydata
--
--   Settings.start{ save = function(id, value) Messages.setting:send(id, value) end }     -- the usual rows
--   Settings.start{ rows = { { id = "music", text = "Music", kind = "slider", value = 0.6 } } }
--   Settings.get("shake")      Settings.watch("music", function(value) … end)     -- runs at once and after each change
--
-- Answers: how do I make it quieter, calmer or clearer for me?
-- What a row means is done by the part that owns it: Sounds watches "music" and "effects", Feel watches "shake".
-- Saved values come from MyData.get("settings"), a table with the same names.

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Lists = require("../Interface/Lists")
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
export type Plan = { title: string?, rows: { Row }?, save: ((string, any) -> ())?, key: string? }

local USUAL: { Row } = {
	{ id = "music", text = "Music", icon = "music", kind = "slider", value = 0.6 },
	{ id = "effects", text = "Sounds", icon = "sound", kind = "slider", value = 0.8 },
	{ id = "shake", text = "Camera shake", icon = "camera", kind = "choice", value = 1, list = { { text = "Full", value = 1 }, { text = "Half", value = 0.5 }, { text = "Off", value = 0 } } },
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
	local function change(id: string, value: any)
		put(id, value)
		if p.save then
			p.save(id, value)
		end
	end
	Windows.window({
		name = "Settings", title = p.title or "Settings", icon = "gear", key = p.key, width = 500, height = 344,
		body = function(body)
			local list = {}
			for i, row in rows do
				local part
				if row.kind == "slider" then
					part = Basic.slider({ name = row.id, value = values[row.id], width = 190, change = function(value)
						change(row.id, value)
					end })
				elseif row.kind == "switch" then
					part = Basic.switch({ name = row.id, on = values[row.id], change = function(value)
						change(row.id, value)
					end })
				else
					local tabs, now, wide = {}, "1", math.max(60, Core.finger())
					for place, choice in row.list or {} do
						table.insert(tabs, { name = tostring(place), text = choice.text })
						if choice.value == values[row.id] then
							now = tostring(place)
						end
					end
					part = Basic.tabs({ name = row.id, list = tabs, chosen = now, width = wide, change = function(place)
						change(row.id, (row.list :: any)[tonumber(place) :: number].value)
					end })
					part.Size = UDim2.fromOffset(#tabs * (wide + 6) - 6, Core.least())
				end
				parts[row.id] = part
				part.AnchorPoint, part.Position = Vector2.new(1, 0.5), UDim2.new(1, -8, 0.5, 0)
				local words = Core.box(nil, nil, { Name = "Info", Position = UDim2.fromOffset(if row.icon then 44 else 12, 0), Size = UDim2.new(1, -250, 1, 0) }, {
					Core.list("down", 0, "start", "center"), Basic.text(row.text, { size = "lead", strong = true }),
					if row.about then Basic.text(row.about, { size = "tiny", color = "soft" }) else nil,
				})
				local icon = if row.icon then Basic.icon(row.icon, 26) else nil
				if icon then
					icon.AnchorPoint, icon.Position = Vector2.new(0, 0.5), UDim2.new(0, 11, 0.5, 0)
				end
				table.insert(list, Basic.card({ name = row.id, height = Core.least() + 8, order = i, children = { icon :: any, words, part } }))
			end
			Lists.scroll(list, 7, "Rows").Parent = body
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
		end
	end)
end

return Settings
