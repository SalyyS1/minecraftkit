--!strict
-- @part interface-sizes | every measure of the ready windows in one place; a style changes single numbers in its ui.json | needs interface-core
--
--	local size = Sizes.of("shop")            -- size.picture, size.cell ...
-- In styles/<id>/ui.json (or world/ui.json of a game):  "sizes": { "shop": { "picture": 96, "cell": 156 } }
--
-- All numbers are units of the kit (see interface-core). Windows hold no measures of their own that a style may want to change.
local Core = require("./Core")

export type Numbers = { [string]: any }

local BASE: { [string]: Numbers } = {
	-- bay: height of the coloured part of a card, behind the picture of the thing
	card = { bay = 58 },
	-- a window without content: loading, empty, failed
	cover = { sign = 54, text = 340, gap = 8 },
	shop = { width = 640, height = 344, cell = 146, high = 148, picture = 88, bay = 92, name = 94, letters = 21, about = 112, tabs = 106 },
	bag = { width = 640, height = 344, side = 174, cell = 92, high = 108, picture = 64, bay = 72, name = 79, gap = 7 },
	offers = { width = 600, height = 344, cell = 170, high = 244, picture = 64, bay = 72, name = 76, words = 99 },
	quests = { width = 560, height = 344, row = 60, sign = 34, letters = 44 },
	board = { width = 560, height = 344, row = 46 },
	daily = { width = 600, height = 262, picture = 46, last = 58 },
	codes = { width = 430, height = 236 },
	vote = { card = 200, height = 292, picture = 68 },
	podium = { width = 520, height = 332, first = 112, second = 84, third = 62 },
}

local Sizes = {}
local made: { [string]: Numbers } = {}
local of: any = nil

function Sizes.of(name: string): Numbers
	if of ~= Core.style then -- another style: everything anew
		of = Core.style
		table.clear(made)
		for group, numbers in Core.style.sizes or {} do
			for key in numbers do
				if not BASE[group] or BASE[group][key] == nil then
					warn(`[Style] sizes.{group}.{key} in ui.json changes nothing: there is no such measure`)
				end
			end
		end
	end
	local known = made[name]
	if not known then
		known = table.clone(BASE[name] or error(`There are no sizes "{name}"`, 2))
		for key, value in (Core.style.sizes or {})[name] or {} do
			known[key] = value
		end
		made[name] = known
	end
	return known
end

function Sizes.names(): { string }
	local names = {}
	for name in BASE do
		table.insert(names, name)
	end
	table.sort(names)
	return names
end

return Sizes
