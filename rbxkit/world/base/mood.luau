--!strict
-- @part world/mood | turns a light mood into the file gen/light.json that `rbx make` puts into the place | needs nothing
--
-- data/moods.json names colours as 0 to 255 and the hour as ClockTime. A place file keeps only TimeOfDay (a written
-- ClockTime is lost) and colours as 0 to 1, so both are changed here. The result has the form of a Rojo project node:
--   { "mood": "golden", "Lighting": { "$className": "Lighting", "$properties": {...}, "Atmosphere": {...}, ... } }

local Mood = {}

-- name in moods.json -> class in Roblox
local CHILDREN: { [string]: string } = {
	Atmosphere = "Atmosphere", Sky = "Sky", Bloom = "BloomEffect", Color = "ColorCorrectionEffect", SunRays = "SunRaysEffect",
	Depth = "DepthOfFieldEffect", Grading = "ColorGradingEffect",
}
local SKY = "rbxasset://textures/sky/sky512_" -- the sky every Roblox has; pictures of others may not load

function Mood.merge(mood: any, change: any?): any
	local out = {}
	for key, value in mood do
		out[key] = if type(value) == "table" then table.clone(value) else value
	end
	for key, value in change or {} do
		if type(value) == "table" and type(out[key]) == "table" then
			for name, single in value do
				out[key][name] = single
			end
		else
			out[key] = value
		end
	end
	return out
end

local function properties(values: any): any
	local out = {}
	for name, value in values do
		if type(value) == "table" and #value == 3 and name ~= "SkyboxOrientation" then
			out[name] = { value[1] / 255, value[2] / 255, value[3] / 255 }
		elseif name == "ClockTime" then
			local minutes = math.floor((value % 24) * 60 + 0.5) % 1440
			out.TimeOfDay = string.format("%02d:%02d:00", minutes // 60, minutes % 60)
		else
			out[name] = value
		end
	end
	return out
end

function Mood.node(mood: any, id: string): any
	local light = properties(mood.Lighting or {})
	light.GlobalShadows = true
	local node: any = { ["$className"] = "Lighting", ["$properties"] = light }
	for name, class in CHILDREN do
		local values = mood[name]
		if values then
			local own = properties(values)
			if class ~= "Atmosphere" and class ~= "Sky" and own.Enabled == nil then
				own.Enabled = true
			end
			if class == "Sky" and not own.SkyboxUp then
				for _, side in { "Bk", "Dn", "Ft", "Lf", "Rt", "Up" } do
					own["Skybox" .. side] = `{SKY}{string.lower(side)}.tex`
				end
			end
			node[name] = { ["$className"] = class, ["$properties"] = own }
		end
	end
	return { mood = id, Lighting = node }
end

return Mood
