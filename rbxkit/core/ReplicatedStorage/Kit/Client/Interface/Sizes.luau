--!strict
-- @part interface-sizes | every measure of the ready windows in one place; a style changes single numbers in its ui.json | needs interface-core
--
--	local size = Sizes.of("quests")          -- size.row ...
-- In styles/<id>/ui.json (or world/ui.json of a game):  "sizes": { "quests": { "row": 70 } }
--
-- All numbers are units of the kit (see interface-core). What all windows share (head, margins, height of the main button, how large things
-- are shown) is no number of a single window: it stands in Core and Layout.
local Core = require("./Core")

export type Numbers = { [string]: any }

local BASE: { [string]: Numbers } = {
	-- a window without content: loading, empty, failed
	cover = { sign = 60, text = 380, gap = 6 },
	-- the part at the right of a window with a list; 0 is as wide as the window needs
	shop = { side = 0 },
	bag = { side = 0 },
	offers = { side = 0 },
	quests = { side = 0, row = 57, sign = 34 },
	board = { width = 640, height = 328, row = 44 },
	codes = { width = 492 },
	settings = { width = 492 },
	vote = { width = 700, height = 316 },
	podium = { step = 40 },
	talk = { height = 236, face = 156, answers = 316 },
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
