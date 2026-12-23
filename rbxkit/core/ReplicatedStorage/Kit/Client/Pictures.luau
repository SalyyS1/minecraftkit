--!strict
-- @part pictures | the numbers of the drawn pictures for screens, by name; a screen asks here and draws the piece itself when there is none | needs icons
--
--	Pictures.use({ ["Shop/Fish"] = "rbxassetid://123" })      -- before UI.start; a screen from Figma asks for its pictures by such names
--	Pictures.get("Shop/Fish")                                 -- the address, or nil: not uploaded yet
--	Pictures.icons("sunny")                                   -- the coloured icons of a style, when their sheet is uploaded; UI.start does it
--
-- Nothing has to be uploaded: every ready window is complete without. Names and sizes of all pictures stand in data/pictures.json.
local Icons = require("./Icons")
local LIST = require("./Lists/Pictures")

local Pictures = {}
local known: { [string]: string } = table.clone(LIST.pictures)

function Pictures.use(new: { [string]: string })
	for name, address in new do
		known[name] = address
	end
end

function Pictures.get(name: string?): string?
	if not name then
		return nil
	end
	return if string.find(name, "://", 1, true) then name else known[name]
end

-- Signs that stay drawn: a coloured picture vanishes on a coloured button.
local PLAIN = { check = true, cross = true, plus = true, up = true, next = true }

function Pictures.icons(style: string): boolean
	local sheet, places = known[`icons/{style}`], LIST.icons[style]
	if not sheet or not places then
		return false
	end
	local new = {}
	for name, place in places do
		if not PLAIN[name] then
			new[name] = { image = sheet, at = Vector2.new(place[1], place[2]), size = Vector2.new(place[3], place[3]) }
		end
	end
	Icons.use(new)
	return true
end

return Pictures
