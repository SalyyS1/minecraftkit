--!strict
-- @part screens/podium | the end of a round: three steps, the own place, what one got, when it goes on | needs ui, screens/board
--
--   Podium.show{ title = "Round over", ends = serverTime,
--       places = { { name = "Mia", userId = 1, value = 32 }, { name = "Jon", value = 27 }, { name = "Kai", value = 11 } },
--       me = { place = 5, value = 8, gained = { icon = "coin", amount = 40 } } }
-- Answers: who won, how did I do, what did I get, and when does it go on?
-- It closes by itself when the next round starts, and before that with the cross.

local Workspace = game:GetService("Workspace")

local Basic = require("../Interface/Basic")
local Board = require("./Board")
local Core = require("../Interface/Core")
local Sizes = require("../Interface/Sizes")
local States = require("../Interface/States")
local Windows = require("../Interface/Windows")

local make = Core.make

local Podium = {}

export type Place = { name: string, userId: number?, value: number }
export type Plan = {
	title: string?,
	places: { Place },
	unit: string?, -- "fish", said behind the numbers
	me: { place: number, value: number, gained: { icon: string, amount: number }? }?,
	ends: number?,
}

local COLOR = { "gold", "#B9C3CC", "#C98A56" }

function Podium.show(plan: Plan)
	local size = Sizes.of("podium")
	local HEIGHT = { size.first, size.second, size.third }
	Windows.window({
		name = "Podium", title = plan.title or "Round over", icon = "trophy", width = size.width, height = size.height,
		body = function(body)
			local foot = if plan.me then 52 else 0
			local low = if Core.device.units.Y < 350 then 0.74 else 1 -- a small phone has no room for high steps
			local stage = Core.box(nil, nil, { Name = "Steps", Size = UDim2.new(1, 0, 1, -foot), Parent = body })
			for spot, number in { 2, 1, 3 } do
				local place = plan.places[number]
				if place then
					local column = Core.box(nil, nil, { Name = `Place{number}`, Position = UDim2.new((spot - 1) / 3, 6, 0, 0), Size = UDim2.new(1 / 3, -12, 1, 0), Parent = stage })
					local step = make("Frame", { Name = "Step", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, math.floor(HEIGHT[number] * low)), BackgroundColor3 = COLOR[number], Parent = column }, {
						make("UICorner", { TopLeftRadius = UDim.new(0, Core.style.shape.small), TopRightRadius = UDim.new(0, Core.style.shape.small), BottomLeftRadius = UDim.new(), BottomRightRadius = UDim.new() }),
						Core.stroke("ink", 2.5, "Inner", 0.2), Core.list("down", 0, "center", "center"),
						Basic.text(tostring(number), { voice = "number", size = math.floor((if number == 1 then 44 else 32) * low), color = "ink", raw = true }),
						Basic.text(if plan.unit then `{Core.short(place.value)} {plan.unit}` else Core.short(place.value), { voice = "number", size = "text", color = "ink", raw = plan.unit == nil }),
					})
					local face = Board.face(place.userId, if number == 1 then 58 else 46)
					face.AnchorPoint, face.Position, face.Parent = Vector2.new(0.5, 1), UDim2.new(0.5, 0, 1, -HEIGHT[number] * low - 24), column
					local name = Basic.text(place.name, { name = "PlayerName", size = "text", strong = true, align = "center", height = 20, raw = true })
					name.AnchorPoint, name.Position, name.Parent = Vector2.new(0, 1), UDim2.new(0, 0, 1, -HEIGHT[number] * low - 3), column
					if number == 1 then
						local crown = Basic.icon("crown", 34)
						crown.AnchorPoint, crown.Position, crown.ZIndex, crown.Parent = Vector2.new(0.5, 1), UDim2.new(0.5, 0, 1, -HEIGHT[1] * low - 76), 4, column
					end
					task.delay(0.15 * (4 - number), Core.pop, step, 0.12)
				end
			end
			if #plan.places == 0 then
				States.cover(stage)({ icon = "flag", text = "Nobody made it this time", note = "The next round is a new chance." })
			end
			local me = plan.me
			if me then
				local card = Basic.card({ name = "You", height = 44 })
				card.AnchorPoint, card.Position, card.Parent = Vector2.new(0, 1), UDim2.fromScale(0, 1), body
				Core.box(nil, nil, { Parent = card }, {
					Core.list("across", 14, "center", "center"), Basic.text(if #plan.places == 0 then "For trying" else `You: place {me.place}`, { size = "lead", strong = true }), if #plan.places == 0 then nil else Basic.text(if plan.unit then `{Core.short(me.value)} {plan.unit}` else Core.short(me.value), { size = "lead", color = "soft", raw = plan.unit == nil }),
					if me.gained then Basic.icon(me.gained.icon, 24) else nil,
					if me.gained then Basic.text(`+{Core.short(me.gained.amount)}`, { voice = "number", size = "lead", raw = true }) else nil,
				})
			end
			if plan.ends then
				local timer = Basic.timer({ ends = plan.ends, size = "text", warn = 5 })
				timer.AnchorPoint, timer.Position, timer.Parent = Vector2.new(1, 0), UDim2.new(1, -42, 0, -34), body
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
