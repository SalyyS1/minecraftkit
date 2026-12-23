--!strict
-- Reads Luau files without running them and names every one that cannot be read:   SYNTAX file:line: message
-- The list of files comes on the standard input, one per line, so that long lists fit on Windows too.
--	lune run compile < list.txt
local fs, luau, process, stdio = require("@lune/fs"), require("@lune/luau"), require("@lune/process"), require("@lune/stdio")

local bad = 0
for _, path in string.split(stdio.readToEnd(), "\n") do
	path = string.gsub(path, "\r$", "")
	if path ~= "" and fs.isFile(path) then
		local ok, problem = pcall(luau.compile, fs.readFile(path), { optimizationLevel = 0, debugLevel = 1 } :: any)
		if not ok then
			local text = tostring(problem)
			local line, message = string.match(text, "(%d+): ([^\n]+)")
			bad += 1
			stdio.write(`SYNTAX {path}:{line or 1}: {message or text}\n`)
		end
	end
end
process.exit(if bad == 0 then 0 else 1)
