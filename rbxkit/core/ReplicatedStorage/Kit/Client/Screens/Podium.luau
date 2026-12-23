--!strict
-- @part screens/podium | the end of a round: the best three or three titles, the own result as one large number, what one got, the way on | needs ui, layout, screens/board
--
--   Podium.show{ title = "Round over", ends = serverTime, unit = "fish",
--       places = { { name = "Mia", userId = 1, value = 32 }, { name = "Jon", value = 27 }, { name = "Kai", value = 11 } },
--       me = { place = 5, value = 8, best = 12, gained = { icon = "coin", amount = 40 } },
--       again = { text = "Again", press = function() … end } }
-- Answers: who won, how did I do, what did I get, and when does it go on?
-- titles = { { title = "Most carried", name = "Mia", userId = 1, text = "640 steps" }, … } takes the place of the three steps: a small honour
-- for three people, nobody is last. Without `again` the main button closes the window. It closes by itself when the next round starts.

local Workspace = game:GetService("Workspace")

local Basic = require("../Interface/Basic")
local Board = require("./Board")
local Core = require("../Interface/Core")
local Layout = require("../Interface/Layout")
local States = require("../Interface/States")
local Windows = require("../Interface/Windows")

local make = Core.make

local Podium = {}

export type Place = { name: string, userId: number?, value: number }
export type Title = { title: string, name: string, userId: number?, text: string? }
export type Plan = {
	title: string?,
	places: { Place },
	titles: { Title }?,
	unit: string?, -- "fish", said behind the numbers
	me: { place: number?, value: number, best: number?, gained: { icon: string, amount: number }?, line: string? }?, -- line: one sentence below the number
	ends: number?,
	again: { text: string, press: () -> () }?,
	home: { text: string, press: () -> () }?,
}

local HIGH = { 1, 0.72, 0.5 }

-- Three steps, the best in the middle. The number on the step says the place, no colour has to.
local function steps(stage: Frame, plan: Plan)
	for spot, number in { 2, 1, 3 } do
		local place = plan.places[number]
		if place then
			local column = Core.box(nil, nil, { Name = `Place{number}`, Position = UDim2.new((spot - 1) / 3, 4, 0, 0), Size = UDim2.new(1 / 3, -8, 1, 0), Parent = stage })
			local step = make("Frame", { Name = "Step", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, HIGH[number] * 0.44, 0), BackgroundColor3 = if number == 1 then "main" else "off", Parent = column }, {
				Core.stroke(if number == 1 then "ink" else "edge", 2, "Inner"),
				Basic.text(tostring(number), { name = "Number", voice = "number", size = "lead", color = if number == 1 then Core.on("main") else "text", align = "center", raw = true, props = { AutomaticSize = Enum.AutomaticSize.None, Size = UDim2.fromScale(1, 1) } }),
			})
			local size = if number == 1 then 52 else 40
			local top = Core.box(nil, size + 24, { Name = "Player", AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 0, 1 - HIGH[number] * 0.44, -3), Parent = column }, { Core.list("down", 1, "center", "end") })
			local face = Board.face(place.userId, size)
			face.LayoutOrder, face.Parent = 1, top
			local name = Basic.text(place.name, { name = "PlayerName", size = "small", strong = true, align = "center", raw = true })
			name.AutomaticSize, name.TextTruncate, name.LayoutOrder, name.Size, name.Parent = Enum.AutomaticSize.None, Enum.TextTruncate.AtEnd, 2, UDim2.new(1, 0, 0, 18), top
			task.delay(0.15 * (4 - number), Core.pop, step, 0.06)
		end
	end
end

-- Three titles with the faces of those who earned them.
local function honours(stage: Frame, list: { Title })
	local count = math.min(3, #list)
	for i = 1, count do
		local one = list[i]
		local column = Core.box(nil, nil, { Name = `Title{i}`, Position = UDim2.new((i - 1) / count, 4, 0, 0), Size = UDim2.new(1 / count, -8, 1, 0), Parent = stage }, { Core.list("down", 3, "center", "center") })
		local face = Board.face(one.userId, 60)
		face.Parent = column
		Basic.text(one.title, { name = "Title", size = "text", strong = true, align = "center", wrap = true, lines = 2 }).Parent = column
		local name = Basic.text(one.name, { name = "PlayerName", size = "text", align = "center", raw = true })
		name.AutomaticSize, name.TextTruncate, name.Size, name.Parent = Enum.AutomaticSize.None, Enum.TextTruncate.AtEnd, UDim2.new(1, 0, 0, 21), column
		if one.text then
			Basic.text(one.text, { name = "Note", size = "small", color = "soft", align = "center" }).Parent = column
		end
	end
end

function Podium.show(plan: Plan)
	local me = plan.me
	Windows.window({
		name = "Podium", title = plan.title or "Round over", icon = "trophy",
		head = if plan.ends then function(ground)
			return { Basic.timer({ ends = plan.ends, size = "lead", warn = 5, plain = true, icon = false, color = ground.text }) }
		end else nil,
		body = function(body)
			local left, right = Layout.split(body)
			local low = Core.textSize("text")
			local foot = if me then 46 + low else 0
			local stage = Core.box(nil, nil, { Name = "Stage", Size = UDim2.new(1, 0, 1, -foot - (if me then 8 else 0)), Parent = left })
			if plan.titles and #plan.titles > 0 then
				honours(stage, plan.titles)
			elseif #plan.places > 0 then
				steps(stage, plan)
			else
				States.cover(stage)({ icon = "flag", text = "Nobody made it this time", note = "The next round is a new chance." })
			end
			if me then
				-- the one large number of the window, its sentence beside it, below what it brought
				Layout.hair(left, 0)
				local line = left:FindFirstChild("Line") :: Frame
				line.Position = UDim2.new(0, 0, 1, -foot)
				local row = Core.box(nil, 44, { Name = "Mine", AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 0, 1, -low), Parent = left }, { Core.list("across", 10, "center") })
				if #plan.places > 0 or me.value > 0 then
					Basic.text(Core.short(me.value), { name = "Count", voice = "number", size = "big", raw = true }).Parent = row
				end
				Basic.text(if #plan.places == 0 and me.value == 0 then "For trying" elseif plan.unit and me.place and #plan.places > 0 then `{plan.unit}, place {me.place}` elseif plan.unit then plan.unit elseif me.place and #plan.places > 0 then `Place {me.place}` else "For trying", { name = "Of", size = "lead", strong = true }).Parent = row
				local best = me.best and me.value > me.best
				if best then
					Layout.new("Your best").Parent = row
				end
				local note = Basic.text(me.line or (if best then `Before that it was {Core.short(me.best :: number)}.` elseif me.best then `Your best is {Core.short(me.best)}.` elseif #plan.places == 0 then "Everybody gets something." else "Well played."), { name = "Sentence", size = "text" })
				note.AnchorPoint, note.Position, note.Parent = Vector2.new(0, 1), UDim2.fromScale(0, 1), left
				if me.gained then
					local gain = Core.box(nil, 30, { Name = "Gained", AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, 0, 1, -25), Size = UDim2.fromOffset(140, 30), Parent = left }, {
						Core.list("across", 6, "center", "end"), Basic.icon(me.gained.icon, 26), Basic.text(`+{Core.short(me.gained.amount)}`, { voice = "number", size = "lead", raw = true }),
					})
					gain.ZIndex = 3
				end
			end
			-- at the right everybody with his bar, the own row on its card
			local rows, most = {}, 1
			for i = 1, math.min(3, #plan.places) do
				local place = plan.places[i]
				most = math.max(most, place.value)
				table.insert(rows, { name = place.name, value = place.value, place = i, mine = me ~= nil and me.place == i })
			end
			if me and me.place and me.place > 3 then
				table.insert(rows, { name = "You", value = me.value, place = me.place, mine = true })
			end
			local column = Core.box(nil, nil, { Name = "Ranks", Position = UDim2.fromOffset(-8, -2), Size = UDim2.new(1, 16, 1, 0), Parent = right }, { Core.list("down", 2, "start") })
			for i, row in rows do
				local one = Layout.rank(row :: any, most, { high = 38, bar = false })
				one.LayoutOrder, one.Parent = i, column
			end
			local go = plan.again or { text = "Go on", press = function() Windows.close("Podium") end }
			local home = plan.home
			local wide = if home then 0.36 else 0
			local main = Basic.button({ text = go.text, kind = "good", name = "Again", width = 0, height = Layout.MAIN, press = go.press })
			main.AnchorPoint, main.Position, main.Size, main.Parent = Vector2.new(1, 1), UDim2.fromScale(1, 1), UDim2.new(1 - wide, if home then -Core.GAP else 0, 0, Layout.MAIN), right
			if home then
				local back = Basic.button({ text = home.text, kind = "plain", name = "Home", width = 0, height = Layout.MAIN, size = "text", press = home.press })
				back.AnchorPoint, back.Position, back.Size, back.Parent = Vector2.new(0, 1), UDim2.fromScale(0, 1), UDim2.new(wide, 0, 0, Layout.MAIN), right
			end
		end,
	})
	Core.sound("reward")
	Windows.open("Podium", "round")
	if plan.ends then
		task.delay(math.max(0, plan.ends - Workspace:GetServerTimeNow()), function()
			if Windows.current() == "Podium" then
				Windows.close()
			end
		end)
	end
end

return Podium
