--!strict
-- @part screens/quests | what to do next: a line, a bar, and at the side the reward to fetch | needs ui, choice, mydata
--
--   Quests.start{
--       key = "quests",                                           -- redraws when MyData.get("quests") changes
--       quests = function(saved) return { { id = "fish3", text = "Catch three perch", icon = "fish", now = 1, of = 3, reward = { icon = "coin", amount = 50, name = "coins" } } } end,
--       claim = function(id) Messages.claimQuest:send(id) end,
--   }
-- Answers: what is worth doing now, how far am I, and what do I get for it?
-- A quest that can be fetched puts a dot on the button "Quests" of the HUD. The server counts and pays.
-- where: a short line that says where to go ("At the old dock"); show = function() … end adds a button that leads there.

local Basic = require("../Interface/Basic")
local Choice = require("../Interface/Choice")
local Core = require("../Interface/Core")
local Hud = require("./Hud")
local Layout = require("../Interface/Layout")
local Sizes = require("../Interface/Sizes")
local States = require("../Interface/States")

local Quests = {}

export type Quest = {
	id: string, text: string, icon: string, now: number, of: number, reward: { icon: string, amount: number, name: string? }?, claimed: boolean?, from: string?, where: string?, show: (() -> ())?,
}
export type Plan = { title: string?, key: string?, quests: (any) -> { Quest }, claim: (string) -> ...any, press: string?, empty: any?, next: number? } -- empty: a sentence or { text, note, button }; next: server time of the next quests

local control: Choice.Control? = nil
local redraw = function() end

local function rank(q: Quest): number -- ready first, then the nearest to its end, what is done last
	return if q.claimed then 3 elseif q.now >= q.of then 1 else 2 - q.now / math.max(1, q.of) / 2
end

function Quests.start(plan: Plan)
	local saved: any = nil
	local size = Sizes.of("quests")

	local window: Choice.Control
	window = Choice.window({
		name = "Quests", title = plan.title or "To do", icon = "quest", key = plan.press,
		high = function(things, width)
			for _, thing in things do
				if not thing.claimed and Layout.linesOf(thing.name, width - 68, "text", 2) > 1 then
					return size.row + 17 -- a long sentence takes two lines
				end
			end
			return size.row
		end, side = if size.side > 0 then size.side else nil, saved = plan.key ~= nil, search = false,
		things = function()
			local rows = table.clone(plan.quests(saved)) :: { any }
			table.sort(rows, function(a, b)
				local one, two = rank(a), rank(b)
				return if one == two then a.id < b.id else one < two
			end)
			for i, quest in rows do
				rows[i] = table.clone(quest)
				rows[i].name = quest.text
			end
			return rows
		end,
		rows = function(thing, m)
			local quest, look = thing :: any, m.look
			local ready = quest.now >= quest.of and not quest.claimed
			local color = if quest.claimed then look.soft else look.text
			local sign = if quest.claimed then Basic.icon("check", 24, color, color) else Basic.icon(quest.icon, size.sign, look.a, look.b)
			sign.AnchorPoint, sign.Position, sign.Parent = Vector2.new(0.5, 0.5), UDim2.new(0, 30, 0.5, 0), m.frame
			local column = Core.box(nil, nil, { Name = "Info", Position = UDim2.fromOffset(56, 0), Size = UDim2.new(1, -56 - 12, 1, 0), Parent = m.frame }, { Core.list("down", 5, "start", "center") })
			local words = Basic.text(quest.text, { name = "Quest", size = "text", strong = true, wrap = true, lines = if quest.claimed then 1 else 2, color = color })
			words.Parent = column
			if not quest.claimed then
				local way = Core.box(nil, 14, { Name = "Way", Parent = column })
				local bar = Basic.bar({ value = quest.now / math.max(1, quest.of), height = 10, color = if look.dark then look.text else "main" })
				bar.AnchorPoint, bar.Position, bar.Size, bar.Parent = Vector2.new(0, 0.5), UDim2.fromScale(0, 0.5), UDim2.new(1, -112, 0, 10), way
				local count = Basic.text(if ready then "Done" else `{Core.short(quest.now)} of {Core.short(quest.of)}`, { name = "Progress", size = "small", strong = true, color = color, align = "right", raw = not ready })
				count.AutomaticSize, count.AnchorPoint, count.Position, count.Size, count.Parent = Enum.AutomaticSize.None, Vector2.new(1, 0.5), UDim2.fromScale(1, 0.5), UDim2.fromOffset(104, 16), way
			end
		end,
		detail = function(thing)
			local quest = thing :: any
			local reward = quest.reward
			local d: Layout.Detail = { name = if quest.claimed then "Done" else "You get", more = {} }
			if reward then
				d.line = `{Core.short(reward.amount)} {reward.name or ""}`
				d.thing = { id = "reward", name = "", icon = reward.icon, picture = reward.picture }
			else
				d.name, d.line, d.thing = quest.text, quest.where, { id = "quest", name = "", icon = quest.icon }
			end
			local ready, wish = quest.now >= quest.of, `quest {quest.id}`
			if quest.claimed then
				d.main = { text = "Fetched", icon = "check", enabled = false, why = "You have it already", name = "Claim" }
			elseif not ready then
				if quest.show then
					d.main = { text = "Show me", icon = "pin", press = quest.show, name = "Show" }
				else
					d.main = { text = `{Core.short(quest.of - quest.now)} to go`, enabled = false, why = quest.where or `{Core.short(quest.now)} of {Core.short(quest.of)}`, name = "Claim" }
				end
			elseif States.waits(wish) then
				d.main = { text = "One moment", enabled = false, why = "It is on its way", name = "Claim" }
			else
				d.main = { text = "Take it", sound = "reward", name = "Claim", press = function()
					States.wish(wish, function()
						return plan.claim(quest.id)
					end, redraw)
				end }
			end
			return d
		end,
		empty = function()
			local left = if plan.next then plan.next - workspace:GetServerTimeNow() else 0
			return if type(plan.empty) == "table" then plan.empty else { icon = "check", text = plan.empty or "Nothing to do right now", note = if left > 0 then `New ones in {Core.clock(left)}` else "Look in again tomorrow." }
		end,
	})
	control = window
	redraw = function()
		local ready = 0
		for _, quest in plan.quests(saved) do
			if quest.now >= quest.of and not quest.claimed then
				ready += 1
			end
		end
		Hud.dot("Quests", if ready > 0 then ready else false)
		window.draw()
	end
	if plan.key then
		Core.follow(plan.key, function(now)
			saved = now
			redraw()
		end)
	else
		redraw()
	end
end

function Quests.refresh()
	redraw()
end

return Quests
