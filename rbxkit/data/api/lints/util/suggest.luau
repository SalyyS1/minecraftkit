-- "Did you mean" suggestions: an exact case-insensitive match first, then the closest candidate by
-- optimal string alignment distance (Levenshtein plus adjacent transpositions, so `Destory` ->
-- `Destroy` costs 1) within a length-scaled threshold.
--
-- The second result says whether the match is certain: only a case-insensitive exact match is (`part` ->
-- `Part`). A fuzzy match is a hint for the message, never a fix, because a name that is unknown to the API
-- snapshot is often real, just newer or internal (`ProcessService` is not `PlacesService`).
--
-- A suggestion replaces a token in the source, so only names made of letters, digits and underscores
-- are offered: enum items like `Corroded Metal` exist in the data but would produce code that does
-- not parse.

local function distance(a: string, b: string, limit: number): number
	local la, lb = #a, #b
	if math.abs(la - lb) > limit then
		return limit + 1
	end
	local prevPrev: { number } = {}
	local prev = table.create(lb + 1, 0)
	for j = 0, lb do
		prev[j + 1] = j
	end
	for i = 1, la do
		local cur = table.create(lb + 1, 0)
		cur[1] = i
		local rowMin = i
		local ca = string.byte(a, i)
		for j = 1, lb do
			local cb = string.byte(b, j)
			local cost = if ca == cb then 0 else 1
			local value = math.min(prev[j + 1] + 1, cur[j] + 1, prev[j] + cost)
			if i > 1 and j > 1 and ca == string.byte(b, j - 1) and string.byte(a, i - 1) == cb then
				value = math.min(value, prevPrev[j - 1] + 1)
			end
			cur[j + 1] = value
			rowMin = math.min(rowMin, value)
		end
		if rowMin > limit then
			return limit + 1
		end
		prevPrev, prev = prev, cur
	end
	return prev[lb + 1]
end

local function suggest(name: string, candidates: { string }): (string?, boolean)
	local usable = {}
	for _, candidate in candidates do
		if candidate:match("^[%w_]+$") then
			table.insert(usable, candidate)
		end
	end
	candidates = usable
	local lower = name:lower()
	for _, candidate in candidates do
		if candidate:lower() == lower then
			return candidate, true
		end
	end

	local limit = math.max(1, math.floor(#name / 4))
	local best: string?, bestDistance = nil, limit + 1
	for _, candidate in candidates do
		local d = distance(lower, candidate:lower(), limit)
		if d < bestDistance or (d == bestDistance and best and candidate < best) then
			best, bestDistance = candidate, d
		end
	end
	return best, false
end

return suggest
