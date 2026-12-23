--!strict
-- @part screens/trade | two players swap things: both sides in view, every change takes the yes away, a clock before it is final | needs ui
--
--   Trade.start{ give = function(id) … end, take = function(id) … end, ready = function(is) … end, leave = function() … end }
--   Trade.show{ partner = "Mia", mine = { items }, theirs = { items }, have = { items I could add }, iReady = false, theyReady = true, ends = nil }
--   Trade.hide("Mia left the trade")
--
-- Answers: what do I give, what do I get, and did the other one change something?
-- The server owns the trade (service Trade). It sends the whole state after each change; this window only draws it and
-- sends wishes. What protects children here: both sides stay in view, a change is marked, and the last three seconds count down.

local Workspace = game:GetService("Workspace")

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Lists = require("../Interface/Lists")
local Windows = require("../Interface/Windows")

local Trade = {}

export type Item = { id: string, name: string, icon: string, rarity: any?, count: number?, a: any?, b: any? }
export type State = { partner: string, mine: { Item }, theirs: { Item }, have: { Item }, iReady: boolean, theyReady: boolean, ends: number? }
export type Plan = { give: (string) -> (), take: (string) -> (), ready: (boolean) -> (), leave: () -> () }

local draw: ((State) -> ())? = nil
local last: State? = nil
local silent = false

function Trade.start(plan: Plan)
	Windows.window({
		name = "Trade", title = "Trade", icon = "swap", width = 640, height = 344,
		closed = function()
			if not silent then
				plan.leave()
			end
			silent = false
		end,
		body = function(body)
			local cell = if Core.device.small and Core.device.input == "touch" then Core.finger() else 52
			local function side(x: number, name: string): (Frame, TextLabel, Frame, Frame)
				local box = Core.box(nil, nil, { Name = name, Position = UDim2.new(x, if x > 0 then 5 else 0, 0, 0), Size = UDim2.new(0.33, -7, 1, 0), Parent = body })
				local title = Basic.text("", { name = "Title", size = "text", strong = true, align = "center", height = 22, raw = x > 0 })
				title.Parent = box
				local card = Basic.card({ name = "Offer" })
				card.Position, card.Size = UDim2.fromOffset(0, 26), UDim2.new(1, 0, 1, -76)
				card.Parent = box
				local grid = Core.box(nil, nil, { Name = "Items", Parent = card }, { Core.pad(8), Core.make("UIGridLayout", { CellSize = UDim2.fromOffset(cell, cell), CellPadding = UDim2.fromOffset(6, 6) }) })
				local foot = Core.box(nil, Core.least(), { Name = "Footer", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Parent = box }, { Core.list("across", 6, "center", "center") })
				return grid, title, foot, card :: any
			end
			local mine, myTitle, myFoot, myCard = side(0.34, "YourOffer")
			local theirs, theirTitle, theirFoot, theirCard = side(0.67, "TheirOffer")
			Core.set(myTitle, "You give")

			local function thing(item: Item, press: (() -> ())?): GuiObject
				local slot = Core.make(if press then "TextButton" else "Frame", { Name = item.id, Size = UDim2.fromOffset(cell, cell), BackgroundColor3 = "paper" }, { Core.corner(Core.style.shape.small), Core.stroke(Core.rarity(item.rarity), 2.5, "Inner") })
				local icon = Basic.icon(item.icon, 34, item.a, item.b)
				icon.AnchorPoint, icon.Position, icon.Parent = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5), slot
				if (item.count or 1) > 1 then
					local count = Basic.text(`x{item.count}`, { voice = "number", size = "tiny", color = "light", outline = "ink", raw = true })
					count.AnchorPoint, count.Position, count.Parent = Vector2.new(1, 1), UDim2.new(1, -3, 1, -1), slot
				end
				if press then
					(slot :: TextButton).Activated:Connect(function()
						press()
					end)
				end
				Basic.tip(slot, item.name)
				return slot
			end
			Basic.text("Your things", { size = "text", strong = true, align = "center", height = 22, props = { Size = UDim2.new(0.33, -7, 0, 22) } }).Parent = body
			local have = Lists.grid({
				items = {}, cell = Vector2.new(cell, cell), gap = 6, name = "Inventory", empty = "Nothing to trade.",
				props = { Position = UDim2.fromOffset(0, 26), Size = UDim2.new(0.33, -7, 1, -26) },
				draw = function(item: Item)
					return thing(item, function()
						Core.sound("press")
						plan.give(item.id)
					end)
				end,
			})
			have.Parent = body
			local yes = Basic.button({ text = "Ready", icon = "check", kind = "good", width = 150, height = 44, press = function()
				if last then
					plan.ready(not last.iReady)
				end
			end })
			yes.Parent = myFoot
			local sign = Basic.text("", { name = "Status", size = "text", strong = true, align = "center" })
			sign.Parent = theirFoot
			local clock: GuiObject? = nil

			local function fill(grid: Frame, items: { Item }, press: ((string) -> ())?)
				for _, old in grid:GetChildren() do
					if old:IsA("GuiObject") then
						old:Destroy()
					end
				end
				for i, item in items do
					local slot = thing(item, if press then function()
						(press :: any)(item.id)
					end else nil)
					slot.LayoutOrder = i
					slot.Parent = grid
				end
			end
			local function mark(card: GuiObject, color: any)
				local old = card:FindFirstChild("Selected")
				if old then
					old:Destroy()
				end
				if color then
					local stroke = Core.stroke(color, 3.5, "Inner")
					stroke.Name = "Selected"
					stroke.Parent = card
				end
			end
			draw = function(state: State)
				local changed = last and #last.theirs ~= #state.theirs and last.iReady
				Core.set(theirTitle, `{state.partner} gives`)
				Core.set(have, state.have)
				fill(mine, state.mine, plan.take)
				fill(theirs, state.theirs)
				mark(myCard :: any, if state.iReady then "good" else nil)
				mark(theirCard :: any, if state.theyReady then "good" elseif changed then "bad" else nil)
				Core.set(yes, { text = if state.iReady then "Wait" else "Ready", kind = if state.iReady then "plain" else "good", icon = if state.iReady then "pause" else "check" })
				Core.set(sign, if state.theyReady then "Ready" elseif changed then "Changed it" else "Still choosing")
				sign.TextColor3 = Core.legible(if state.theyReady then "good" elseif changed then "bad" else "soft", "paper", 6)
				if clock then
					clock:Destroy()
					clock = nil
				end
				if state.ends then
					local new = Basic.timer({ ends = state.ends, warn = 5, size = "head", name = "Countdown" })
					new.AnchorPoint, new.Position, new.ZIndex, new.Parent = Vector2.new(0.5, 0.5), UDim2.new(0.67, 0, 0.5, 0), 9, body
					clock = new
				end
				last = state
			end
			if last then
				(draw :: any)(last)
			end
		end,
	})
end

function Trade.show(state: State)
	if Windows.current() ~= "Trade" then
		last = state
		Windows.open("Trade", "talk")
	end
	if draw then
		draw(state)
	end
end

-- The server ended it: done, or the other one left. Closing it this way does not send "leave".
function Trade.hide(words: string?, good: boolean?)
	silent = true
	last = nil
	Windows.close("Trade")
	silent = false
	if words then
		Windows.toast(words, if good then "good" else "info")
	end
end

-- True during the last seconds, when nothing may be touched any more.
function Trade.final(): boolean
	local ends = last and last.ends
	return ends ~= nil and ends - Workspace:GetServerTimeNow() < 1
end

return Trade
