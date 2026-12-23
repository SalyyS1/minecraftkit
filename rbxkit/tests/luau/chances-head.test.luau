--!nonstrict
-- The example in the head of Chances.luau is what everybody copies. It is run here word for word, and what it says about the winner is true.
local fs, luau, process = require("@lune/fs"), require("@lune/luau"), require("@lune/process")
local FILE = "core/ReplicatedStorage/Kit/Chances.luau"
local Chances = require("../../core/ReplicatedStorage/Kit/Chances")

local text, example = fs.readFile(FILE), {}
for line in string.gmatch(string.split(text, "\nexport type")[1], "[^\n]+") do
	local code = string.match(line, "^%-%-\t(.*)$")
	if code then
		table.insert(example, code)
	end
end
local shown = {}
local name = string.match(table.concat(example, "\n"), "local (%w+) = Chances%.pick")
local run = luau.load(`{table.concat(example, "\n")}\nreturn {name}`, { debugName = "head", environment = {
	Chances = Chances, random = { NextNumber = function() return 0.7 end }, print = function(...) table.insert(shown, { ... }) end,
} })
local won = run()

local bad = 0
local function check(what: string, right: boolean, seen: any?)
	if not right then
		bad += 1
		print(`BAD  {what}: {seen}`)
	end
end
check("the example shows all chances", #shown == 3, #shown)
-- fields the head promises about the winner, for example won.id
local promised = 0
for field in string.gmatch(text, `{name}%.(%w+)`) do
	promised += 1
	check(`{name}.{field} can be asked for`, type(won) == "table" and (won[field] ~= nil or field == "rare"), typeof(won))
end
check(`the head says what {name} is: an entry, and not only an id`, if type(won) == "table" then promised > 0 else name == "id", `{name} is a {typeof(won)}`)
print(`chances-head: {2 + promised - bad} passed, {bad} failed`)
process.exit(if bad == 0 then 0 else 1)
