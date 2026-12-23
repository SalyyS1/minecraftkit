--!strict
-- @part screens/daily | a gift for each day in a row, seven days, the best on the last | needs ui, mydata
--
--   Daily.start{
--       days = { { icon = "coin", amount = 50 }, { icon = "coin", amount = 80 }, … seven of them },
--       state = function(saved) return { day = 3, taken = false, next = serverTime } end, key = "daily",
--       take = function() Messages.takeDaily:send() end,
--   }
-- Answers: what do I get today, and what waits if I come back tomorrow?
-- take() may return false and a reason. It never opens by itself. When a gift waits, the button "Gift" of the HUD gets a dot.
-- A missed day should cost little: let the server go back one day, not to the start.

local Workspace = game:GetService("Workspace")

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Sizes = require("../Interface/Sizes")
local States = require("../Interface/States")
local Hud = require("./Hud")
local Windows = require("../Interface/Windows")

local Daily = {}

export type Gift = { icon: string, amount: number?, text: string?, a: any?, b: any? }
export type State = { day: number, taken: boolean, next: number? }
export type Plan = { title: string?, days: { Gift }, state: (any) -> State, take: () -> ...any, key: string?, door: string? }

local redraw = function() end

function Daily.start(plan: Plan)
	local saved: any = nil
	local ground: Frame? = nil
	local size = Sizes.of("daily")
	local cover: (States.Cover?) -> () = function() end

	local function draw()
		if plan.key and not States.saved(cover, function() redraw() end) then
			return
		end
		cover(nil)
		local state = plan.state(saved)
		Hud.dot(plan.door or "Gift", if state.taken then false else true)
		if not ground then
			return
		end
		ground:ClearAllChildren()
		local count = #plan.days
		for i, gift in plan.days do
			local past, now = i < state.day or (i == state.day and state.taken), i == state.day and not state.taken
			local last = i == count
			local picture = Basic.icon(gift.icon, if last then size.last else size.picture, gift.a, gift.b)
			picture.AnchorPoint, picture.Position = Vector2.new(0.5, 0.5), UDim2.new(0.5, 0, 0.5, -6)
			local day = Basic.text(if now then "Today" else `Day {i}`, { name = "Day", size = "small", strong = true, color = if now then "text" else "soft", align = "center", height = 18 })
			day.Position = UDim2.fromOffset(0, 6)
			local amount = Basic.text(gift.text or Core.short(gift.amount or 1), { name = "Amount", voice = if gift.text then "text" else "number", strong = true, size = if gift.text then "text" elseif last then "head" else "lead", align = "center", height = if gift.text then 34 else 24 })
			amount.AnchorPoint, amount.Position, amount.Size = Vector2.new(0, 1), UDim2.new(0, 6, 1, if gift.text then -4 else -8), UDim2.new(1, -12, 0, if gift.text then 34 else 24)
			local card = Basic.card({ name = `Day{i}`, children = { picture, day, amount } })
			card.Size = UDim2.new(1 / 7, if last then -2 else -7, 1, 0)
			card.Position = UDim2.new((i - 1) / 7, 2, 0, 0)
			if past then
				for _, part in { picture, day, amount } do
					part:Destroy()
				end
				local done = Basic.icon("check", 34, "good", "good")
				done.AnchorPoint, done.Position, done.Parent = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5), card
				Basic.text(`Day {i}`, { size = "small", color = "soft", align = "center", height = 18, props = { Position = UDim2.fromOffset(0, 6) } }).Parent = card
			elseif now then
				Core.stroke("gold", 4, "Inner").Parent = card
			end
			card.Parent = ground
		end
	end
	redraw = draw

	Windows.window({
		name = plan.door or "Gift", title = plan.title or "Gift of the day", icon = "gift", width = size.width, height = size.height, opened = function() redraw() end,
		body = function(host)
			local body = Core.box(nil, nil, { Parent = host })
			cover = States.cover(host)
			ground = Core.box(nil, nil, { Name = "Days", Size = UDim2.new(1, 0, 1, -58), Parent = body })
			local foot = Core.box(nil, 50, { Name = "Footer", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Parent = body }, { Core.list("across", 10, "center", "center") })
			local button = Basic.button({ text = "Take it", icon = "gift", kind = "good", width = 170, sound = "reward", why = "The next one comes tomorrow", press = function()
				States.wish("daily", plan.take, function() redraw() end)
			end })
			button.Parent = foot
			local wait = Core.box(200, 40, { Name = "NextGift", Visible = false, Parent = foot }, { Core.list("across", 6), Basic.text("Next gift in", { size = "text", color = "soft" }) })
			local clock: GuiObject? = nil
			local ends: number? = nil
			local before = draw
			redraw = function()
				before()
				if plan.key and not States.saved(function() end, function() end) then
					return
				end
				local now, waits = plan.state(saved), States.waits("daily")
				Core.set(button, { enabled = not now.taken and not waits, text = if now.taken then "Taken" elseif waits then "One moment" else "Take it", why = if waits then "It is on its way" else "The next one comes tomorrow" })
				if now.next ~= ends then
					ends = now.next
					if clock then
						clock:Destroy()
					end
					clock = if ends then Basic.timer({ ends = ends, plain = true, size = "text", color = "soft", icon = false, warn = 0 }) else nil
					if clock then
						clock.LayoutOrder = 9
						clock.Parent = wait
					end
				end
				wait.Visible = now.taken and now.next ~= nil and now.next > Workspace:GetServerTimeNow()
			end
			redraw()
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
