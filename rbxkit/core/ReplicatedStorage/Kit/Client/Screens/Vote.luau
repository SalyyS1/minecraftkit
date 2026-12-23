--!strict
-- @part screens/vote | two to four maps to choose from, the votes counted before everybody's eyes, a clock | needs ui, layout
--
--   Vote.show{ title = "Next map", ends = serverTime, vote = function(id) Messages.vote:send(id) end,
--       maps = { { id = "harbour", name = "Old Harbour", icon = "boat", about = "Narrow piers" }, … } }
--   Vote.count{ harbour = 4, mill = 2 }        -- after each change, from the server or from an attribute
--   Vote.hide()                                 -- it also closes by itself two seconds after the clock: nobody may be locked in
-- Answers: what do we play next, and does my vote still count?
-- image: a photograph of the map ("rbxassetid://…"), much better than a sign.

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Layout = require("../Interface/Layout")
local Sizes = require("../Interface/Sizes")
local Windows = require("../Interface/Windows")

local make = Core.make

local Vote = {}

export type Map = { id: string, name: string, about: string?, icon: string?, image: string?, a: any?, b: any? }
export type Plan = { title: string?, maps: { Map }, ends: number, vote: (string) -> () }

local votes: { [string]: number } = {}
local mine: string? = nil
local shown: Plan? = nil
local paint: () -> () = function() end

function Vote.show(plan: Plan)
	table.clear(votes)
	mine, shown = nil, plan
	local count, size = math.min(4, #plan.maps), Sizes.of("vote")
	if count < 2 then
		return -- one map is no question
	end
	Windows.window({
		name = "Vote", title = plan.title or "Next map", icon = "map", width = if count > 3 then 817 elseif count < 3 then 492 else size.width, height = size.height, fixed = true,
		head = function(ground)
			return { Basic.timer({ ends = plan.ends, warn = 5, size = "lead", plain = true, icon = false, color = ground.text }) }
		end,
		body = function(body)
			local ground = Core.box(nil, nil, { Name = "Maps", Parent = body })
			local bars: { [string]: { bar: Frame, number: TextLabel } } = {}
			local function numbers()
				local most = 1
				for _, number in votes do
					most = math.max(most, number)
				end
				for id, part in bars do
					local number = votes[id] or 0
					Core.set(part.bar, number / most)
					if part.number.Text ~= tostring(number) then
						Core.set(part.number, number)
						Core.pop(part.number, 0.3)
					end
				end
			end
			local drawn: string? = "nothing yet"
			local function cards()
				local wide = ground.AbsoluteSize.X / math.max(0.01, ground.AbsoluteSize.Y)
				local high = (body.Parent :: Frame).Size.Y.Offset - Core.HEAD - 12 - Core.IN
				local all = high * wide
				if all <= 0 or drawn == `{mine}|{math.floor(all)}` then
					return
				end
				drawn = `{mine}|{math.floor(all)}`
				ground:ClearAllChildren()
				table.clear(bars)
				local one = (all - Core.GAP * (count - 1)) / count
				local two = false
				for i = 1, count do
					two = two or Layout.linesOf(plan.maps[i].name, one - 10, "text", 2) > 1
				end
				local shelf = Layout.shelfRoom()
				local texts = shelf + 8 + (if two then 42 else 21) + 19 + 30
				Layout.shelf(ground, high - texts, all)
				for i = 1, count do
					local map = plan.maps[i]
					local bay = high - texts
					local thing: any = { id = map.id, name = map.name, note = map.about or "", icon = map.icon or "map", a = map.a, b = map.b }
					local base, under, look = Layout.card(thing, { bay = bay, wide = one, few = true, lines = if two then 2 else 1, size = "text", shelf = shelf }, map.id == mine, function()
						mine = map.id
						plan.vote(map.id)
						cards()
						numbers()
					end)
					if map.image then
						local picture = base:FindFirstChild("Picture")
						if picture then
							picture:Destroy()
						end
						make("ImageLabel", { Name = "Picture", Position = UDim2.fromOffset(7, 7), Size = UDim2.new(1, -14, 0, bay - 9), Image = map.image, ScaleType = Enum.ScaleType.Crop, Parent = base }, { Core.corner(Core.style.shape.small) })
					end
					for k, frame in { base :: any, under :: any } do
						frame.Position, frame.Size, frame.ZIndex, frame.Parent = UDim2.fromOffset((i - 1) * (one + Core.GAP), 0), UDim2.fromOffset(one, high), if k == 1 then 2 else 0, ground
					end
					local bar = Basic.bar({ value = 0, height = 10, color = if look.dark then look.text else "main" })
					bar.AnchorPoint, bar.Position, bar.Size, bar.Parent = Vector2.new(0, 1), UDim2.new(0, 12, 1, -13), UDim2.new(1, -58, 0, 10), base
					local number = Basic.text("0", { name = "Votes", voice = "number", size = "lead", align = "right", raw = true, color = look.text })
					number.AutomaticSize, number.AnchorPoint, number.Position, number.Size, number.Parent = Enum.AutomaticSize.None, Vector2.new(1, 1), UDim2.new(1, -12, 1, -5), UDim2.fromOffset(30, 26), base
					bars[map.id] = { bar = bar, number = number }
				end
				numbers()
			end
			paint = numbers
			cards()
			ground:GetPropertyChangedSignal("AbsoluteSize"):Connect(cards)
		end,
	})
	Windows.open("Vote", "round")
	task.delay(math.max(0, plan.ends - workspace:GetServerTimeNow()) + 2, function()
		if shown == plan then
			Vote.hide()
		end
	end)
end

function Vote.count(now: { [string]: number })
	votes = table.clone(now)
	paint()
end

function Vote.hide()
	shown = nil
	Windows.close("Vote")
end

return Vote
