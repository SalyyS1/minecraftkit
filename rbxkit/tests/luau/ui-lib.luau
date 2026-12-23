--!nonstrict
-- What the tests of the screens share: a phone or a monitor with the interface of the kit on it, and planted mistakes.
--
--	Ui.suite("windows", function(check, open, part)
--		local one = open({ size = { 667, 375 } })            -- one.UI, one.stage, one.data (values of the player), one.find("Close")
--		check("what should be true", one.UI.current() == nil)
--		part("shop", function() … end)                      -- a planted mistake that names a part runs only this one
--	end, { { "what the mistake is", "File", "old code", "new code", "shop" } })
--
-- lune run tests/luau/ui-windows.test.luau [quick] [list]      quick leaves out the planted mistakes, list prints every check
local fs = require("@lune/fs")
local process = require("@lune/process")
local serde = require("@lune/serde")
local Stage = require("../../scripts/lib/screens/stage")

local Ui = {}
Ui.kit = string.match((string.gsub(debug.info(1, "s"), "\\", "/")), "^(.*)/tests/luau/") or "."
Ui.styles = { "sunny", "island", "hearth", "lantern", "neon", "orbit" }

local styles = {}
function Ui.style(id: string)
	styles[id] = styles[id] or serde.decode("json", fs.readFile(`{Ui.kit}/styles/{id}/ui.json`))
	return styles[id]
end
for _, id in Ui.styles do
	Ui.style(id) -- read before a stage runs: reading is a pause that only Lune ends
end

local KIT = "@game/ReplicatedStorage/Kit/Client/"

-- options: style, size, input, notch, calm, data, bare (UI is not started), and everything Stage.new takes
function Ui.open(options, patch)
	local o = options or {}
	local stage = Stage.new({ kit = Ui.kit, size = o.size, input = o.input, notch = o.notch, calm = o.calm, patch = patch, sharp = o.sharp })
	stage.clock.frame = 1 / 30 -- half as many pictures a second: the tests are twice as fast
	local one = { stage = stage, data = o.data or { coins = 100 }, watchers = {}, heard = {} }
	function one.kit(name: string)
		return stage.require(KIT .. name)
	end
	one.Core = one.kit("Interface/Core")
	one.Core.lend("MyData", {
		ready = function() return true end,
		get = function(key) return one.data[key] end,
		watch = function(key, see)
			one.watchers[key] = one.watchers[key] or {}
			one.watchers[key][see] = true
			see(one.data[key], nil)
			return function()
				one.watchers[key][see] = nil
			end
		end,
	})
	one.Core.lend("Sounds", { play = function(name) table.insert(one.heard, name) end })
	one.Core.lend("Comfort", o.comfort or false)
	-- the server changed a value of this player
	function one.change(key: string, value)
		local old = one.data[key]
		one.data[key] = value
		for see in table.clone(one.watchers[key] or {}) do
			stage.go(function()
				see(value, old)
			end)
		end
	end
	one.UI = one.kit("UI")
	if not o.bare then
		stage.go(function()
			one.UI.start(Ui.style(o.style or "sunny"))
		end)
	end
	-- the first thing of this name that can be seen
	function one.find(name: string, class: string?)
		stage.layout()
		for _, object in stage.gui:GetDescendants() do
			if object.Name == name and (not class or object:IsA(class)) and stage.seen(object) then
				return object
			end
		end
		return nil
	end
	-- true when these words can be read somewhere
	function one.reads(words: string): boolean
		stage.layout()
		for _, object in stage.gui:GetDescendants() do
			if (object:IsA("TextLabel") or object:IsA("TextButton")) and object.Text == words and stage.seen(object) then
				return true
			end
		end
		return false
	end
	function one.press(name: string, seconds: number?)
		local object = one.find(name, "GuiButton")
		if not object then
			return false, "there is no button " .. name
		end
		return stage.press(object, seconds)
	end
	function one.go(call, ...)
		return stage.go(call, ...)
	end
	function one.errors(): string
		local list = {}
		for _, line in stage.output do
			if line.kind == "error" then
				table.insert(list, line.text)
			end
		end
		return table.concat(list, "\n")
	end
	function one.warned(words: string): boolean
		for _, line in stage.output do
			if line.kind == "warn" and string.find(line.text, words, 1, true) then
				return true
			end
		end
		return false
	end
	return one
end

function Ui.suite(title: string, body, plants)
	local quick, list = table.find(process.args, "quick") ~= nil, table.find(process.args, "list") ~= nil
	local function run(patch, only)
		Ui.patch = patch -- for stages that a test makes by itself
		local passed, failed, opened = 0, {}, {}
		local ok, problem = xpcall(body, function(text)
			return tostring(text) .. (if patch then "" else "\n" .. debug.traceback())
		end, function(what, good)
			if good then
				passed += 1
				if list and not patch then
					print(`  ok     {what}`)
				end
			else
				table.insert(failed, what)
				if patch then
					error("found", 0)
				end
			end
		end, function(options)
			local one = Ui.open(options, patch)
			table.insert(opened, one)
			return one
		end, function(name, call)
			if not only or only == name then
				call()
			end
		end)
		if not ok and not (patch and #failed > 0) then
			table.insert(failed, `the test broke: {problem}`)
		end
		for _, one in opened do -- an error in a thread nobody looked at is a fault, too
			local errors = one.errors()
			if errors ~= "" and not one.expected then
				table.insert(failed, `an error nobody expected: {errors}`)
			end
		end
		return passed, failed
	end
	local begun = os.clock()
	local passed, failed = run(nil)
	for _, what in failed do
		print(`  FAILED {what}`)
	end
	local found, missed = 0, 0
	if #failed == 0 and not quick then
		for _, plant in plants or {} do
			local _, seen = run({ [plant[2]] = { plant[3], plant[4] } }, plant[5])
			if #seen > 0 and not string.find(seen[1], "does not fit any more", 1, true) then
				found += 1
			else
				missed += 1
				print(`  MISSED {plant[1]}{if #seen > 0 then ": " .. seen[1] else ""}`)
			end
		end
	end
	print(`ui-{title}: {passed} checks good, {#failed} failed{if quick or not plants then "" else `, {found} of {found + missed} planted mistakes found`} ({string.format("%.1f", os.clock() - begun)} s)`)
	if #failed > 0 or missed > 0 then
		process.exit(1)
	end
end

return Ui
