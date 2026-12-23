--!nonstrict
-- Numbers, colours, sizes and icons: what every screen of every style stands on.
local Ui = require("./ui-lib")
local Stage = require("../../scripts/lib/screens/stage")

local SIZES = { { "phone", { 667, 375 }, "Touch" }, { "notch", { 844, 390 }, "Touch", { 47, 0, 47, 21 } }, { "tablet", { 1024, 768 }, "Touch" }, { "monitor", { 1920, 1080 }, "KeyboardAndMouse" }, { "television", { 1920, 1080 }, "Gamepad" } }

Ui.suite("core", function(check, open, part)
	local one = open({ calm = true })
	local Core, UI = one.Core, one.UI

	-- numbers as players read them
	part("numbers", function()
		local wrong = {}
		for value, words in { [0] = "0", [950] = "950", [1250] = "1,250", [9999] = "9,999", [10000] = "10K", [12500] = "12.5K", [999999] = "999K", [1000000] = "1M", [3400000] = "3.4M", [2.5e9] = "2.5B", [-1250] = "-1,250" } do
			if Core.short(value) ~= words then
				table.insert(wrong, `{value} is written {Core.short(value)}`)
			end
		end
		for value, words in { [0] = "0:00", [5] = "0:05", [65] = "1:05", [3700] = "1:01:40", [200000] = "2d 7h", [-3] = "0:00" } do
			if Core.clock(value) ~= words then
				table.insert(wrong, `{value} s is written {Core.clock(value)}`)
			end
		end
		check(`big numbers and times are short and right {table.concat(wrong, ", ")}`, #wrong == 0)
		check("a number is never rounded up to the next letter", Core.short(1999999) == "1.99M")
	end)

	-- colours
	part("colours", function()
		local ok, problem = pcall(Core.color, "mian")
		check("a wrong colour name is answered with the names there are", not ok and string.find(problem, "main", 1, true) ~= nil)
		check("steps go to dark and light", Core.light(Core.color("main-30")) < Core.light(Core.color("main")) and Core.light(Core.color("main+30")) > Core.light(Core.color("main")))
		local old = table.clone(Ui.style("sunny"))
		old.colors = table.clone(old.colors)
		old.colors.portrait, old.colors.new, old.colors.edge = nil, nil, nil
		Core.style = old
		check("a style from before knows the newer colours all the same", (pcall(Core.color, "portrait")) and (pcall(Core.color, "edge-10")) and (pcall(Core.color, "new")))
		Core.style = Ui.style("sunny")
		check("black on white is 21", math.abs(Core.contrast(Core.color("#000000"), Core.color("#FFFFFF")) - 21) < 0.01)
		local hard = {}
		for _, id in Ui.styles do
			Core.style = Ui.style(id)
			for _, ground in { "paper", "card", "dark", "main", "second", "good", "bad", "gold" } do
				for _, color in { "main", "second", "good", "bad", "gold", "soft" } do
					if Core.contrast(Core.legible(color, ground), Core.color(ground)) < 4.4 then
						local best = math.max(Core.contrast(Core.color("ink"), Core.color(ground)), Core.contrast(Core.color("light"), Core.color(ground)))
						if best > 4.6 then
							table.insert(hard, `{id} {color} on {ground}`)
						end
					end
				end
			end
		end
		Core.style = Ui.style("sunny")
		check(`every colour can be made readable on every ground {table.concat(hard, ", ")}`, #hard == 0)
	end)

	-- a button is never smaller than a finger, on any glass
	part("sizes", function()
		local small, scales = {}, {}
		for _, size in SIZES do
			local there = open({ size = size[2], input = size[3], notch = size[4], calm = true })
			local scale = there.Core.device.scale
			table.insert(scales, scale)
			there.go(function()
				local ground = there.UI.box(600, 300, { Parent = there.UI.layer("Windows") }, { there.UI.row("down", 4, "start") })
				for i, made in { there.UI.button({ text = "Low", height = 20 }), there.UI.iconButton({ icon = "shop", size = 20 }), there.UI.switch({}), there.UI.slider({}), there.UI.search({ width = 100 }), there.UI.tabs({ list = { { name = "Tab", text = "Tab" } }, change = function() end }) } do
					made.Name, made.LayoutOrder, made.Parent = "Try" .. i, i, ground
				end
			end)
			for i = 1, 6 do
				local height = there.find("Try" .. i).AbsoluteSize.Y
				if size[3] == "Touch" and height < 43.9 then
					table.insert(small, `{size[1]} part {i}: {height}`)
				end
			end
		end
		check(`every part keeps 44 points under a finger {table.concat(small, ", ")}`, #small == 0)
		check("small glass is scaled down a little, large glass up", scales[1] > 0.9 and scales[1] < 1 and scales[3] > 1.25 and scales[4] > 1.55 and scales[4] < 1.75)
		check("the scale never makes a narrow window useless", Core.scaleFor({ X = 400, Y = 800 }) >= 0.7 or Core.scaleFor({ X = 400, Y = 800 }) < 0.6)
	end)

	-- words that shrink to fit still grow with the screen, and on a sign in the world they keep their size
	part("words", function()
		local tall = {}
		for i, size in { { 667, 375 }, { 1920, 1080 } } do
			local there = open({ size = size, calm = true })
			there.go(function()
				there.UI.text("Willow Rod", { name = "Fit", size = "text", width = 200, height = 24 }).Parent = there.UI.box(200, 40, { Parent = there.UI.layer("Windows") })
			end)
			tall[i] = there.find("Fit").TextBounds.Y / there.Core.device.scale / there.Core.device.glass -- windows grow a little more than the HUD
			if i == 2 then
				there.stage.resize(844, 390)
				check("and follow when the window changes", math.abs(there.find("Fit").TextBounds.Y - tall[1]) < 2.5)
			end
		end
		check(`fitted words are as large on a monitor as on a phone, measured in units ({tall[1]}, {tall[2]})`, math.abs(tall[1] - tall[2]) < 1.5)
	end)

	-- icons
	part("icons", function()
		local Icons = one.kit("Icons")
		local names = Icons.names()
		check(`there are at least 90 icons ({#names})`, #names >= 90)
		local out = {}
		one.go(function()
			local ground = UI.box(800, 330, { Name = "Sheet", Parent = UI.layer("Cover") })
			for i, name in names do
				for k, size in { 24, 60 } do
					local icon = UI.icon(name, size)
					icon.Name, icon.Position, icon.Parent = name .. size, one.stage.globals.UDim2.fromOffset(i * 4, k * 60), ground
				end
			end
		end)
		for _, name in names do
			for _, size in { 24, 60 } do
				local icon = one.find(name .. size)
				local at, whole = icon.AbsolutePosition, icon.AbsoluteSize
				local parts = 0
				for _, part in icon:GetDescendants() do
					if part:IsA("GuiObject") then
						parts += 1
						local middle = part.AbsolutePosition + part.AbsoluteSize / 2 - at
						if middle.X < -whole.X * 0.12 or middle.Y < -whole.Y * 0.12 or middle.X > whole.X * 1.12 or middle.Y > whole.Y * 1.12 then
							out[name] = true
						end
					end
				end
				if parts == 0 or parts > 40 then
					out[name] = true
				end
			end
		end
		local bad = {}
		for name in out do
			table.insert(bad, name)
		end
		check(`every icon stays in its square and is made of few parts {table.concat(bad, ", ")}`, #bad == 0)
		local fine, why = pcall(UI.icon, "shopp")
		check("a wrong icon name is answered with near ones", not fine and string.find(why, "shop,", 1, true) ~= nil or string.find(why, "shop.", 1, true) ~= nil)
	end)

	-- every screen of the kit comes to rest in the same place, with and without motion
	part("rest", function()
		local KIT = Ui.kit
		local roots = { ["ReplicatedStorage/Kit"] = KIT .. "/core/ReplicatedStorage/Kit", ["ReplicatedStorage/Shared/Config/Style"] = KIT .. "/tests/luau/ui-style.luau", ["ReplicatedStorage/ScreensShared"] = KIT .. "/scripts/lib/screens/shared.luau", ["ReplicatedStorage/ScreensStates"] = KIT .. "/scripts/lib/screens/states.luau" }
		local moved = {}
		for _, screen in { "shop", "daily", "ask", "podium" } do
			local rest = {}
			for i, calm in { true, false } do
				local stage = Stage.new({ kit = KIT, roots = roots, size = { 667, 375 }, calm = calm, patch = Ui.patch })
				stage.read(KIT .. "/scripts/lib/screens/stories.luau")
				stage.go(function()
					stage.load(KIT .. "/scripts/lib/screens/stories.luau").story({ controls = { screen = screen } })
				end)
				stage.wait(if calm then 0.4 else 3)
				local places = {}
				for _, node in stage.nodes() do
					if (node.gui == "Windows" or node.gui == "Dialogs") and not string.find(node.path, "Timer") then
						table.insert(places, { node.path, node.x, node.y, node.w, node.h })
					end
				end
				rest[i] = places
				for _, line in stage.output do
					if line.kind == "error" then
						table.insert(moved, line.text)
					end
				end
			end
			if #rest[1] ~= #rest[2] then
				table.insert(moved, `{screen}: {#rest[1]} and {#rest[2]} objects`)
			else
				for k, place in rest[1] do
					for n = 2, 5 do
						if math.abs(place[n] - rest[2][k][n]) > 1 then
							table.insert(moved, place[1])
							break
						end
					end
				end
			end
		end
		check(`motion ends where calm begins {table.concat(moved, ", ", 1, math.min(#moved, 4))}`, #moved == 0)
	end)
end, {
	{ "numbers are rounded up", "Core", "local cut = math.floor(part * 10 ^ digits) / 10 ^ digits", "local cut = math.floor(part * 10 ^ digits + 0.5) / 10 ^ digits", "numbers" },
	{ "buttons shrink with the screen", "Core", "math.max(44, math.ceil(44 / Core.device.scale)) else 44", "44 else 44", "sizes" },
	{ "legible gives up", "Core", "if Core.contrast(now, below) >= (least or 5) then", "if true then", "colours" },
	{ "an old style without a new colour stops the screen", "Core", "local other = ELSE[name or text]", "local other = nil :: string?", "colours" },
	{ "fitted words stay small on a monitor", "Core", "math.floor(size[2] * scale + 0.5)", "math.floor(size[2] + 0.5)", "words" },
	{ "a jump in size never ends", "Core", "Core.move(s, { Scale = 1 }, \"lively\")", "local _ = s", "rest" },
})
