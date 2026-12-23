--!nonstrict
-- Windows, questions, messages and parts as a player meets them: with a finger, a mouse, a controller, on a phone.
local Ui = require("./ui-lib")

Ui.suite("windows", function(check, open)
	-- manners: nothing opens by itself in the first minutes
	local one = open({ size = { 667, 375 }, calm = true })
	local UI, stage = one.UI, one.stage
	local closed = 0
	for _, name in { "Shop", "Bag" } do
		UI.window({ name = name, title = name, body = function(body)
			UI.button({ text = "In " .. name }).Parent = body
		end, closed = function() closed += 1 end })
	end
	one.go(function()
		UI.hud({ money = { { key = "coins", icon = "coin", add = function() UI.toast("plus") end } }, buttons = { { name = "Shop", icon = "shop" }, { name = "Bag", icon = "bag" } }, goal = { text = "Go on", icon = "fish" } })
	end)
	check("a window that opens by itself stays closed", one.go(UI.open, "Shop") == false and UI.current() == nil)
	check("its button gets a dot instead, and the output says why", one.find("Badge") ~= nil and one.warned("stayed closed"))
	check("a finger on the button of the HUD opens it", one.press("Shop") and UI.current() == "Shop" and one.reads("Shop"))
	check("then the dot is gone", (function() one.go(UI.close) return one.find("Badge") == nil end)())
	check("a vote of a round may open", one.go(UI.open, "Bag", "round") and UI.current() == "Bag")
	one.go(UI.close)
	stage.wait(300)
	check("after five minutes code may open a window", one.go(UI.open, "Shop"))

	-- one window at a time
	local shop = one.find("In Shop")
	one.go(UI.open, "Bag")
	check("the second window hides the first", stage.seen(one.find("In Bag")) and not stage.seen(shop))
	check("on a phone the HUD makes room", one.find("Coins") == nil)
	check("while a window is open the touch buttons rest", stage.gui:GetAttribute("WindowOpen") == true)
	check("the cross closes the upper one, the lower one is there again", one.press("Close") and UI.current() == "Shop" and stage.seen(shop))
	local veil = one.find("Overlay")
	check("a tap beside the window closes it", (function()
		local fine = stage.at(8, 200) == veil
		stage.tap(8, 200)
		return fine and UI.current() == nil
	end)())
	check("closed tells the game each time", closed == 4)
	check("the HUD is back", one.find("Coins") ~= nil and stage.gui:GetAttribute("WindowOpen") == nil)
	one.go(UI.open, "Shop")
	stage.key("ButtonB")
	check("B on a controller goes back", UI.current() == nil)
	UI.window({ name = "Fixed", title = "Vote", fixed = true, body = function() end })
	one.go(UI.open, "Fixed", "round")
	stage.key("ButtonB")
	check("a window with a clock cannot be left", UI.current() == "Fixed" and one.find("Close") == nil)
	one.go(UI.close, "Fixed")
	local ok, problem = pcall(UI.open, "Shpo")
	check("a wrong name is answered with the names there are", not ok and string.find(problem, "Bag, Fixed, Shop", 1, true) ~= nil)
	check("a tap on the plate of the money opens what stands behind it", one.press("Coins") and one.reads("plus"))

	-- questions
	local answers = {}
	one.go(UI.ask, { title = "Sell it?", text = "40 coins", yes = "Sell", no = "Keep", done = function(is) table.insert(answers, is) end })
	check("the yes is a verb, and it answers once", one.reads("Sell") and one.press("Yes") and #answers == 1 and answers[1] == true and not one.reads("Sell it?"))
	one.go(UI.ask, { title = "Sell it?", text = "40 coins", done = function(is) table.insert(answers, is) end })
	one.go(UI.ask, { title = "Other", text = "Really?", done = function(is) table.insert(answers, is) end })
	check("a question that is pushed away is a no", #answers == 2 and answers[2] == false)
	one.press("No")
	check("no is no", answers[3] == false)
	local gone = 0
	one.go(UI.ask, { title = "Delete", text = "For ever", yes = "Delete", danger = true, done = function(is) gone += if is then 1 else 0 end })
	one.press("Delete", 0.2)
	check("what cannot be taken back needs more than a tap", gone == 0 and one.reads("Delete"))
	one.press("Delete", 1)
	check("holding it does it", gone == 1)
	local waited = nil
	stage.clock:spawn(function() waited = UI.askAsync({ title = "Wait", text = "?" }) end)
	stage.wait(0.1)
	one.press("Yes")
	check("askAsync gives the answer back", waited == true)

	-- short messages
	for i = 1, 4 do
		one.go(UI.toast, `Message {i}`)
	end
	check("a phone shows two messages, the newest", one.reads("Message 4") and one.reads("Message 3") and not one.reads("Message 2"))
	one.go(UI.toast, "Message 4")
	check("the same message is not shown twice", one.reads("Message 3"))
	stage.wait(4)
	check("messages go by themselves", not one.reads("Message 4") and not one.reads("Message 3"))
	one.go(UI.banner, { title = "Storm", text = "Go home", seconds = 1 })
	check("a banner is seen", one.reads("Storm"))
	stage.wait(1.2)
	check("and goes", not one.reads("Storm"))
	local over = 0
	one.go(UI.countdown, stage.globals.workspace:GetServerTimeNow() + 2.05, "Go!", function() over += 1 end)
	stage.wait(0.2)
	check("the countdown follows the time of the server", one.reads("2"))
	stage.wait(2)
	check("at zero it says go, once", one.reads("Go!") and over == 1)

	-- parts
	local pressed, why = 0, nil
	local ground = UI.box(400, 250, { Name = "Ground", Position = stage.globals.UDim2.fromOffset(250, 20), Parent = UI.layer("Windows") }, { UI.row("down", 4, "start") })
	local buy = UI.button({ text = "Buy", icon = "coin", name = "Buy", press = function() pressed += 1 end })
	buy.Parent = ground
	one.press("Buy")
	one.go(UI.set, buy, { text = "Sold out", enabled = false, why = "You own it" })
	stage.wait(0.3)
	one.press("Buy")
	check("a button that is off does nothing and says why", pressed == 1 and one.reads("Sold out") and one.reads("You own it"))
	one.go(UI.set, buy, { enabled = true })
	stage.wait(0.3)
	one.press("Buy")
	check("and it can come back", pressed == 2)
	local counter = UI.counter({ icon = "coin", value = 1200, name = "Count" })
	counter.Parent = ground
	one.go(UI.set, counter, 12500)
	check("a counter ends on the right number, written short", one.reads("12.5K"))
	local value = nil
	local slider = UI.slider({ name = "Loud", value = 0.5, change = function(now) value = now end })
	slider.Parent = ground
	stage.layout()
	local track = slider:FindFirstChild("Track")
	stage.press(slider)
	check("a tap on the line of a slider sets it", value == nil or math.abs(value - 0.5) < 0.11)
	one.go(UI.set, slider, 1.7)
	stage.layout()
	check("a slider never leaves its line", math.abs(track:FindFirstChild("Knob").AbsolutePosition.X + track:FindFirstChild("Knob").AbsoluteSize.X / 2 - track.AbsolutePosition.X - track.AbsoluteSize.X) < 1)
	local on = nil
	local switch = UI.switch({ name = "Lamp", on = false, change = function(is) on = is end })
	switch.Parent = ground
	one.press("Lamp")
	check("a switch tells where it stands now", on == true)
	local typed = nil
	local field = UI.search({ name = "Seek", limit = 5, change = function(text) typed = text end })
	field.Parent = ground
	field.Input.Text = "perch and eel"
	stage.wait(0.1)
	check("a field keeps to its length", field.Input.Text == "perch" and typed == "perch")
	local rang = 0
	local timer = UI.timer({ seconds = 3, name = "Clock", done = function() rang += 1 end })
	timer.Parent = ground
	stage.wait(0.5)
	check("a timer counts down", one.reads("0:03"))
	stage.wait(4)
	check("and rings once", rang == 1)

	-- the controller
	local pad = open({ size = { 1920, 1080 }, input = "Gamepad", calm = true })
	pad.UI.window({ name = "Shop", title = "Shop", body = function(body)
		pad.UI.button({ text = "First", name = "First" }).Parent = body
	end })
	pad.go(pad.UI.open, "Shop", "round")
	local chosen = pad.stage.service("GuiService").SelectedObject
	check("with a controller the content is chosen first, not the cross", chosen ~= nil and chosen.Name == "First")
	pad.go(pad.UI.close)
	check("after closing nothing is chosen, so that the stick moves the player again", pad.stage.service("GuiService").SelectedObject == nil)

	-- 500 things
	local far = open({ size = { 1920, 1080 }, input = "KeyboardAndMouse", calm = true })
	local drawn, items = 0, {}
	for i = 1, 500 do
		items[i] = { name = `Thing {i}` }
	end
	local grid = far.UI.grid({ items = items, cell = far.stage.globals.Vector2.new(116, 132), draw = function(item)
		drawn += 1
		return far.UI.card({ name = item.name })
	end, empty = "Nothing" })
	grid.Parent = far.UI.box(600, 330, { Parent = far.UI.layer("Windows") })
	far.stage.wait(0.1)
	local count = 0
	local function cells()
		count = 0
		for _, child in grid:GetChildren() do
			count += if child.Name:match("^Thing") then 1 else 0
		end
		return count
	end
	check("of 500 things only those that can be seen exist", cells() > 5 and count < 40 and drawn < 60)
	grid.CanvasPosition = far.stage.globals.Vector2.new(0, 1e6)
	far.stage.wait(0.1)
	check("at the end stands the last one", grid:FindFirstChild("Thing 500") ~= nil and grid:FindFirstChild("Thing 1") == nil and cells() < 40)
	far.go(far.UI.set, grid, {})
	check("an empty list says so", cells() == 0 and far.reads("Nothing"))

	-- a turned phone, a small window
	local turned = open({ size = { 844, 390 }, calm = true, notch = { 47, 0, 47, 21 } })
	turned.UI.window({ name = "Big", title = "Big", width = 900, height = 500, body = function() end })
	turned.go(turned.UI.open, "Big", "round")
	local function fits()
		local frame = turned.find("Big", "Frame")
		local at, size, view = frame.AbsolutePosition, frame.AbsoluteSize, turned.stage.globals.workspace.CurrentCamera.ViewportSize
		return at.X >= 46 and at.X + size.X <= view.X - 46 and at.Y >= -1 and at.Y + size.Y <= view.Y - 58 - 20
	end
	check("a window stays beside the notch", fits())
	turned.stage.resize(700, 330)
	check("and fits again when the screen changes", fits())
end, {
	{ "a window opens by itself at once", "Windows", "if not by and os.clock() - asked > 1.5", "if false and os.clock() - asked > 1.5" },
	{ "the window below stays visible", "Windows", "(windows[before].frame :: Frame).Visible = false", "local _ = windows[before]" },
	{ "one plays on under an open window", "Windows", "Core.busy(\"window\", true)", "local _ = true" },
	{ "a fixed window can be left", "Windows", "if entry and not entry.plan.fixed then\n\t\tWindows.close()", "if entry then\n\t\tWindows.close()" },
	{ "a pushed question never answers", "Windows", "pending(false)", "local _ = false" },
	{ "one tap deletes", "Windows", "yes = if o.danger", "yes = if false" },
	{ "messages pile up", "Windows", "if #shown >= (if Core.device.small then 2 else 3) then", "if false then" },
	{ "a button that is off still works", "Basic", "if not on then", "if false then" },
	{ "the timer rings every time", "Basic", "if left <= 0 and not over then", "if left <= 0 then" },
	{ "a hidden cell is never thrown away", "Lists", "if index < first or index > last then", "if false then" },
	{ "the list draws everything", "Lists", "local last = math.min(#items,", "local last = math.max(#items," },
	{ "the window ignores the notch", "Core", "local safe = if notes and notes.AbsoluteSize.X > 0 then notes.AbsoluteSize else", "local safe =" },
	{ "a finger finds the ground of the window, not the veil", "Windows", "Name = \"Overlay\", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, 400, 1, 400), BackgroundColor3 = \"veil\",\n\t\tBackgroundTransparency = 1, Visible = false", "Name = \"Overlay\", Size = UDim2.new(), BackgroundColor3 = \"veil\",\n\t\tBackgroundTransparency = 1, Visible = false" },
})
