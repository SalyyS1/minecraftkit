--!strict
-- @part screens/vote | three maps to choose from, the votes counted before everybody's eyes, a clock | needs ui
--
--   Vote.show{ title = "Next map", ends = serverTime, vote = function(id) Messages.vote:send(id) end,
--       maps = { { id = "harbour", name = "Old Harbour", icon = "boat", about = "Narrow piers" }, … } }
--   Vote.count{ harbour = 4, mill = 2 }        -- after each change, from the server or from an attribute
--   Vote.hide()                                 -- it also closes by itself two seconds after the clock: nobody may be locked in
-- Answers: what do we play next, and does my vote still count?

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Sizes = require("../Interface/Sizes")
local Windows = require("../Interface/Windows")

local make = Core.make

local Vote = {}

export type Map = { id: string, name: string, about: string?, icon: string?, image: string?, a: any?, b: any? }
export type Plan = { title: string?, maps: { Map }, ends: number, vote: (string) -> () }

local parts: { [string]: { bar: Frame, number: TextLabel, card: GuiObject } } = {}
local mine: string? = nil
local shown: Plan? = nil

local function mark()
	for id, part in parts do
		local old = part.card:FindFirstChild("Selected")
		if old then
			old:Destroy()
		end
		if id == mine then
			local stroke = Core.stroke("gold", 4, "Inner")
			stroke.Name, stroke.Parent = "Selected", part.card
		end
	end
end

function Vote.show(plan: Plan)
	table.clear(parts)
	mine, shown = nil, plan
	local count, size = math.min(4, #plan.maps), Sizes.of("vote")
	if count < 2 then
		return -- one map is no question
	end
	Windows.window({
		name = "Vote", title = plan.title or "Next map", icon = "map", width = size.card * count + 24, height = size.height, fixed = true,
		body = function(body)
			local timer = Basic.timer({ ends = plan.ends, warn = 5, size = "lead" })
			timer.AnchorPoint, timer.Position, timer.Parent = Vector2.new(1, 0), UDim2.new(1, 0, 0, -36), body
			for i = 1, count do
				local map = plan.maps[i]
				local bay = Core.box(nil, 112, { Name = "Preview" })
				if map.image then
					make("ImageLabel", { Name = "Image", Size = UDim2.fromScale(1, 1), Image = map.image, ScaleType = Enum.ScaleType.Crop, Parent = bay }, { Core.corner(Core.style.shape.small) })
				else
					local ground = make("Frame", { Position = UDim2.fromOffset(7, 7), Size = UDim2.new(1, -14, 1, -12), BackgroundColor3 = "dark", Parent = bay }, { Core.corner(Core.style.shape.small) })
					local icon = Basic.icon(map.icon or "map", size.picture, map.a or "light", map.b or "gold")
					icon.AnchorPoint, icon.Position, icon.Parent = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5), ground
				end
				local name = Basic.text(map.name, { name = "MapName", size = "lead", strong = true, align = "center", height = 22 })
				name.Position, name.Size = UDim2.fromOffset(6, 116), UDim2.new(1, -12, 0, 22)
				local about = Basic.text(map.about or "", { name = "Description", size = "small", color = "soft", align = "center", height = 18 })
				about.Position, about.Size = UDim2.fromOffset(6, 138), UDim2.new(1, -12, 0, 18)
				local bar = Basic.bar({ value = 0, height = 14, color = "main" })
				bar.AnchorPoint, bar.Position, bar.Size = Vector2.new(0, 1), UDim2.new(0, 14, 1, -14), UDim2.new(1, -62, 0, 14)
				local number = Basic.text("0", { name = "Votes", voice = "number", size = "lead", align = "right", raw = true, width = 30, height = 24 })
				number.AnchorPoint, number.Position = Vector2.new(1, 1), UDim2.new(1, -12, 1, -9)
				local card: GuiObject = Basic.card({ name = map.id, children = { bay, name, about, bar, number }, press = function()
					mine = map.id
					mark()
					plan.vote(map.id)
				end })
				card.Position, card.Size = UDim2.new((i - 1) / count, if i > 1 then 5 else 0, 0, 0), UDim2.new(1 / count, -8, 1, 0)
				card.Parent = body
				parts[map.id] = { bar = bar, number = number, card = card }
			end
		end,
	})
	Windows.open("Vote", "round")
	task.delay(math.max(0, plan.ends - workspace:GetServerTimeNow()) + 2, function()
		if shown == plan then
			Vote.hide()
		end
	end)
end

function Vote.count(votes: { [string]: number })
	local most = 1
	for _, number in votes do
		most = math.max(most, number)
	end
	for id, part in parts do
		local number = votes[id] or 0
		Core.set(part.bar, number / most)
		if part.number.Text ~= tostring(number) then
			Core.set(part.number, number)
			Core.pop(part.number, 0.3)
		end
	end
end

function Vote.hide()
	shown = nil
	Windows.close("Vote")
end

return Vote
