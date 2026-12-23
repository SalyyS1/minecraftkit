--!strict
-- @part screens/daily | a gift for each day in a row, seven days, the best on the last | needs ui, layout, mydata
--
--   Daily.start{
--       days = { { icon = "coin", amount = 50, name = "coins" }, { icon = "chest", text = "Tide chest" }, … seven of them },
--       state = function(saved) return { day = 3, taken = false, next = serverTime } end, key = "daily",
--       take = function() Messages.takeDaily:send() end,
--   }
-- Answers: what do I get today, and what waits if I come back tomorrow?
-- take() may return false and a reason. It never opens by itself. When a gift waits, the button "Gift" of the HUD gets a dot.
-- A missed day should cost little: let the server go back one day, not to the start.

local Workspace = game:GetService("Workspace")

local Core = require("../Interface/Core")
local Hud = require("./Hud")
local Layout = require("../Interface/Layout")
local States = require("../Interface/States")
local Windows = require("../Interface/Windows")

local Daily = {}

export type Gift = { name: string?, icon: string?, picture: string?, model: any?, amount: number?, text: string?, a: any?, b: any? }
export type State = { day: number, taken: boolean, next: number? }
export type Plan = { title: string?, days: { Gift }, state: (any) -> State, take: () -> ...any, key: string?, door: string? }

local redraw = function() end

function Daily.start(plan: Plan)
	local saved: any = nil
	local door = plan.door or "Gift"
	local left: Frame?, right: Frame? = nil, nil
	local show: ((Layout.Detail?) -> ())? = nil
	local cover: (States.Cover?) -> () = function() end
	local ends: number? = nil

	-- Four in the upper row, the rest below; the last day is as wide as what is left, because it is the best.
	local function places(ground: Frame, state: State)
		ground:ClearAllChildren()
		local unit = ground.AbsoluteSize.X / math.max(1, ground.AbsoluteSize.Y)
		local count, across = #plan.days, 4
		local rows = math.ceil(count / across)
		local width, height = Core.device.room.X, 250
		local frame = ground:FindFirstAncestor(door)
		if frame and frame:IsA("Frame") then
			height = frame.Size.Y.Offset - Core.HEAD - 12 - Core.IN
		end
		width = height * unit
		local gap = Core.GAP
		local wide, high = (width - gap * (across - 1)) / across, (height - gap * (rows - 1)) / rows
		local shelf = Layout.shelfRoom()
		local bay = math.min(high - 5 - 17 - 19 - 6 - shelf, wide)
		for row = 1, rows do
			Layout.shelf(ground, (row - 1) * (high + gap) + bay, width)
		end
		for i, gift in plan.days do
			local column, row = (i - 1) % across, (i - 1) // across
			local past, now = i < state.day or (i == state.day and state.taken), i == state.day and not state.taken
			local own = if i == count then width - column * (wide + gap) else wide
			local thing: any = {
				id = `Day{i}`, name = if gift.text then gift.text else Core.short(gift.amount or 1), icon = gift.icon, picture = gift.picture, model = gift.model, a = gift.a, b = gift.b, locked = past, raw = gift.text == nil,
				state = if past then { icon = "check", text = "Taken" } elseif now then { text = "Today" } else { text = `Day {i}` },
			}
			local base, under = Layout.card(thing, { bay = bay, wide = own, few = false, lines = 1, size = "small", shelf = shelf }, now, nil)
			for k, one in { base :: any, under :: any } do
				one.Position, one.Size, one.ZIndex, one.Parent = UDim2.fromOffset(column * (wide + gap), row * (high + gap)), UDim2.fromOffset(own, high), if k == 1 then 2 else 0, ground
			end
		end
	end

	local function draw()
		if plan.key and not States.saved(cover, function() redraw() end) then
			return
		end
		cover(nil)
		local state = plan.state(saved)
		Hud.dot(door, if state.taken then false else true)
		ends = state.next
		if not left or not show then
			return
		end
		places(left, state)
		local waits, at = States.waits("daily"), if state.taken then state.day % #plan.days + 1 else state.day
		local gift = plan.days[math.clamp(at, 1, #plan.days)]
		local left_ = if state.next then state.next - Workspace:GetServerTimeNow() else 0
		show({
			name = if state.taken then "Tomorrow" else `Day {state.day}`, line = gift.text or `{Core.short(gift.amount or 1)} {gift.name or ""}`, thing = { id = "gift", name = "", icon = gift.icon, picture = gift.picture, model = gift.model, a = gift.a, b = gift.b },
			main = {
				name = "Take it", text = if waits then "One moment" elseif not state.taken then "Take it" elseif left_ > 0 then `In {Core.clock(left_)}` else "Taken", enabled = not state.taken and not waits,
				why = if waits then "It is on its way" else "The next one comes tomorrow", sound = "reward",
				press = function()
					States.wish("daily", plan.take, function() redraw() end)
				end,
			},
		})
	end
	redraw = draw

	Windows.window({
		name = door, title = plan.title or "Gift of the day", icon = "gift", opened = function() redraw() end,
		body = function(host)
			local body = Core.box(nil, nil, { Name = "Days", Parent = host })
			left, right = Layout.split(body)
			show = Layout.detail(right :: Frame)
			cover = States.cover(host)
			redraw();
			(left :: Frame):GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
				if left and Windows.current() == door then
					places(left, plan.state(saved))
				end
			end)
			task.spawn(function() -- the time until the next one goes on in the button
				while (right :: Frame).Parent do
					task.wait(1)
					local button = (right :: Frame):FindFirstChild("Take it")
					local rest = if ends then ends - Workspace:GetServerTimeNow() else 0
					if button and Windows.current() == door and plan.state(saved).taken then
						Core.set(button, { text = if rest > 0 then `In {Core.clock(rest)}` else "Taken" })
					end
				end
			end)
		end,
	})
	if plan.key then
		Core.follow(plan.key, function(now)
			saved = now
			redraw()
		end)
	else
		draw()
	end
end

function Daily.refresh()
	redraw()
end

return Daily
