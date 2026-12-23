--!strict
-- @part screens/quests | what to do next: a line, a bar, a reward to fetch | needs ui, mydata
--
--   Quests.start{
--       key = "quests",                                           -- redraws when MyData.get("quests") changes
--       quests = function(saved) return { { id = "fish3", text = "Catch three perch", icon = "fish", now = 1, of = 3, reward = { icon = "coin", amount = 50 } } } end,
--       claim = function(id) Messages.claimQuest:send(id) end,
--   }
-- Answers: what is worth doing now, how far am I, and what do I get for it?
-- A quest that can be fetched puts a dot on the button "Quests" of the HUD. The server counts and pays.

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Hud = require("./Hud")
local Lists = require("../Interface/Lists")
local Sizes = require("../Interface/Sizes")
local States = require("../Interface/States")
local Windows = require("../Interface/Windows")

local Quests = {}

export type Quest = { id: string, text: string, icon: string, now: number, of: number, reward: { icon: string, amount: number }?, claimed: boolean?, from: string? }
export type Plan = { title: string?, key: string?, quests: (any) -> { Quest }, claim: (string) -> ...any, press: string?, empty: any?, next: number? } -- empty: a sentence or { text, note, button }; next: server time of the next quests

local redraw = function() end

function Quests.start(plan: Plan)
	local saved: any = nil
	local list: ScrollingFrame? = nil
	local size = Sizes.of("quests")
	local cover: (States.Cover?) -> () = function() end
	local draw: () -> () = function() end

	local function sorted(): { Quest }
		local rows = table.clone(plan.quests(saved))
		local function rank(q: Quest): number
			return if q.claimed then 3 elseif q.now >= q.of then 1 else 2 - q.now / math.max(1, q.of) / 2
		end
		table.sort(rows, function(a, b)
			local one, two = rank(a), rank(b)
			return if one == two then a.id < b.id else one < two
		end)
		return rows
	end

	local function row(quest: Quest): GuiObject
		local ready = quest.now >= quest.of and not quest.claimed
		local icon = Basic.icon(quest.icon, size.sign)
		icon.AnchorPoint, icon.Position = Vector2.new(0, 0.5), UDim2.new(0, 12, 0.5, 0)
		local high = if (utf8.len(quest.text) or 0) > size.letters then 31 else 20 -- a long sentence takes two lines
		-- the count stands beside the sentence and not in the bar: letters on a half filled bar are hard to read
		local words = Core.box(nil, nil, { Name = "Info", Position = UDim2.fromOffset(58, 7), Size = UDim2.new(1, -210, 1, -14) }, {
			Core.list("down", if high > 20 then 2 else 5, "start", "center"),
			Core.box(nil, high, {}, {
				Basic.text(quest.text, { size = if high > 20 then "small" else "text", strong = true, height = high, color = if quest.claimed then "soft" else "text", props = { Size = UDim2.new(1, if quest.claimed then 0 else -92, 0, high) } }),
				if quest.claimed then nil else Basic.text(`{Core.short(quest.now)} / {Core.short(quest.of)}`, { name = "Progress", voice = "number", size = "small", color = "soft", align = "right", height = 20, raw = true, props = { AnchorPoint = Vector2.new(1, 0), Position = UDim2.fromScale(1, 0), Size = UDim2.fromOffset(88, 20) } }),
			}),
			if quest.claimed then nil else Basic.bar({ value = quest.now / math.max(1, quest.of), height = 13, color = if ready then "gold" else "good" }),
		})
		local last: GuiObject
		if quest.claimed then
			last = Basic.icon("check", 26, "good", "good")
		elseif ready then
			local wish = `quest {quest.id}`
			local waits = States.waits(wish)
			last = Basic.button({ enabled = not waits, why = "It is on its way", text = if waits then "One moment" elseif quest.reward then Core.short(quest.reward.amount) else "Take it", icon = if waits then nil elseif quest.reward then quest.reward.icon else "gift", kind = "good", width = 124, height = 44, sound = "reward", name = "Claim", press = function()
				States.wish(wish, function()
					return plan.claim(quest.id)
				end, draw)
			end })
		elseif quest.reward then
			last = Core.box(110, 30, { Name = "Reward" }, { Core.list("across", 6, "center", "end"), Basic.icon(quest.reward.icon, 22), Basic.text(Core.short(quest.reward.amount), { voice = "number", size = "text", color = "soft", raw = true }) })
		else
			last = Core.box(10, 10)
		end
		last.AnchorPoint, last.Position = Vector2.new(1, 0.5), UDim2.new(1, -11, 0.5, 0)
		return Basic.card({ name = quest.id, children = { icon, words, last } })
	end

	draw = function()
		if plan.key and not States.saved(cover, draw) then
			return
		end
		local ready, quests = 0, plan.quests(saved)
		for _, quest in quests do
			if quest.now >= quest.of and not quest.claimed then
				ready += 1
			end
		end
		Hud.dot("Quests", if ready > 0 then ready else false)
		if #quests == 0 then
			local left = if plan.next then plan.next - workspace:GetServerTimeNow() else 0
			cover(if type(plan.empty) == "table" then plan.empty else { icon = "check", text = plan.empty or "Nothing to do right now", note = if left > 0 then `New ones in {Core.clock(left)}` else "Look in again tomorrow." })
		else
			cover(nil)
		end
		if list then
			Core.set(list, sorted())
		end
	end
	redraw = draw

	Windows.window({
		name = "Quests", title = plan.title or "To do", icon = "quest", key = plan.press, width = size.width, height = size.height, grow = true, opened = draw,
		body = function(body)
			local new = Lists.list({ items = {}, height = size.row, draw = row, gap = 8, name = "List" })
			new.Parent = body
			list = new
			cover = States.cover(body)
		end,
	})
	if plan.key then
		Core.follow(plan.key, function(now)
			saved = now
			draw()
		end)
	else
		draw()
	end
end

function Quests.refresh()
	redraw()
end

return Quests
