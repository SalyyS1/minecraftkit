--!nonstrict
-- How wide and how high words are, calculated from data/letters.json, the way Roblox does it: a line of TextSize 20 is 20 points
-- high, and its letters are scaled so that the height of the font comes to 21. Kerning is left out, so a long line can be
-- about one percent off.
--
--	local letters = Letters.open(kit)                  -- the folder of the kit
--	letters.width("Fish Stall", font, 22)              -- in points; letters.sharp = 2 for glass with two dots to the point
--	letters.lay("two words", font, 22, 60, true)       -- { w, h, lines = { { text, w } }, split = a word had to be broken }
local fs = require("@lune/fs")
local serde = require("@lune/serde")

local Letters = {}

local SIGNS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"

function Letters.open(kit: string)
	local data = serde.decode("json", fs.readFile(kit .. "/data/letters.json"))
	local value = {}
	for i = 1, 64 do
		value[string.byte(SIGNS, i)] = i - 1
	end
	local ready = {} -- face -> { [code] = width in ems }
	local self = { families = data.families, sharp = 1 }
	-- The height of a font is fitted to one dot more than the size asked for, so words are a little narrower on sharp glass.
	local function unitOf(face, size: number): number
		return (math.floor(size * self.sharp + 0.001) + 1) / self.sharp / face.line
	end

	local function open(name: string)
		if not ready[name] then
			local face = data.faces[name]
			local widths, sum = {}, 0
			for i, code in data.letters do
				local a, b = string.byte(face.w, i * 2 - 1, i * 2)
				local width = (value[a] * 64 + value[b]) / 1000
				if width > 0 or code == 32 then
					widths[code] = width
				end
			end
			for code = 97, 122 do
				sum += widths[code] or 0.5
			end
			ready[name] = { w = widths, line = face.line, rise = face.rise, cap = face.cap, usual = sum / 26 }
		end
		return ready[name]
	end

	-- The face that is drawn for a font: this weight, else Bold from 600 on, else Regular, else what there is.
	function self.face(font)
		local name = string.match(font.Family, "([^/]+)%.json$") or "SourceSansPro"
		local family = data.families[name] or data.families.SourceSansPro
		local weight = font.Weight.Value
		local best, score = nil, math.huge
		for _, one in family.faces do
			if one[3] and one[2] == "normal" then
				local far = math.abs(one[1] - weight)
				if far > 0 then
					far = math.abs(one[1] - (if weight >= 600 then 700 else 400)) + 1
				end
				if far < score then
					best, score = one[3], far
				end
			end
		end
		return open(best or "SourceSansPro-Regular")
	end

	local function widthOf(text: string, face): number
		local sum, space = 0, face.w[32] or 0.25
		for _, code in utf8.codes(text) do
			local w = face.w[code]
			sum += if w then w elseif code == 9 then space * 4 elseif code >= 0x2e80 then 1 elseif code == 0x200b or (code >= 0x300 and code < 0x370) then 0 else face.usual * 1.15
		end
		return sum
	end

	function self.width(text: string, font, size: number): number
		local face = self.face(font)
		return widthOf(text, face) * unitOf(face, size)
	end

	function self.lay(text: string, font, size: number, room: number, wraps: boolean, height: number?)
		local face = self.face(font)
		local unit = unitOf(face, size)
		local lines, widest, split = {}, 0, false
		local function put(words: string, w: number)
			table.insert(lines, { text = words, w = w })
			widest = math.max(widest, w)
		end
		for _, paragraph in string.split(text, "\n") do
			local whole = widthOf(paragraph, face) * unit
			if not wraps or whole <= room + 0.01 then
				put(paragraph, whole)
				continue
			end
			local line, w = "", 0
			local space = widthOf(" ", face) * unit
			for _, word in string.split(paragraph, " ") do
				local wide = widthOf(word, face) * unit
				if line ~= "" and w + space + wide <= room + 0.01 then
					line, w = line .. " " .. word, w + space + wide
					continue
				end
				if line ~= "" then
					put(line, w)
					line, w = "", 0
				end
				if wide <= room + 0.01 then
					line, w = word, wide
				else -- a word that is wider than the box is broken
					split = true
					for _, code in utf8.codes(word) do
						local letter = utf8.char(code)
						local own = widthOf(letter, face) * unit
						if line ~= "" and w + own > room then
							put(line, w)
							line, w = "", 0
						end
						line, w = line .. letter, w + own
					end
				end
			end
			put(line, w)
		end
		return { w = widest, h = #lines * size * (height or 1), lines = lines, split = split, line = size, rise = face.rise * unit, cap = face.cap * unit }
	end

	-- The largest whole size at which the words fit into a box and no word is broken (TextScaled).
	function self.fit(text: string, font, w: number, h: number, least: number, most: number): number
		local low, high = math.max(1, math.floor(least)), math.max(1, math.floor(most))
		local function fits(size)
			local laid = self.lay(text, font, size, w, true)
			return not laid.split and laid.h <= h + 0.01 and laid.w <= w + 0.01
		end
		while low < high do
			local middle = math.ceil((low + high) / 2)
			if fits(middle) then
				low = middle
			else
				high = middle - 1
			end
		end
		return low
	end

	return self
end

return Letters
