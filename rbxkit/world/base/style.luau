--!strict
-- @part world/style | reads the looks of a style file: "Plaster F6EAD2 F1E0C2 v=.02" | needs nothing
--
-- First word: the material. Then one or more colours. Then, only when needed:
--   v = how much the shade may differ from copy to copy (0.05)     t = transparency     r = reflectance

local Style = {}

function Style.read(raw: any): any
	local style = table.clone(raw)
	style.looks = {}
	for name, text in raw.looks do
		local look: any = { colors = {} }
		for word in string.gmatch(text, "%S+") do
			local key, value = string.match(word, "^(%a)=([%d%.]+)$")
			if key == "v" then
				look.vary = tonumber(value)
			elseif key == "t" then
				look.transparency = tonumber(value)
			elseif key == "r" then
				look.reflectance = tonumber(value)
			elseif not look.material then
				look.material = word
			elseif #word == 6 and tonumber(word, 16) then
				table.insert(look.colors, word)
			else
				error(`The look "{name}" of the style "{raw.id}" has the word "{word}", which is no colour (six letters like F6EAD2).`, 0)
			end
		end
		if #look.colors == 0 then
			error(`The look "{name}" of the style "{raw.id}" has no colour.`, 0)
		end
		style.looks[name] = look
	end
	return style
end

return Style
