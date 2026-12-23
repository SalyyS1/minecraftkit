--!strict
-- @part screens/trade | two players swap things: both sides in view with names, every change takes the yes away, a clock before it is final | needs ui, layout
--
--   Trade.start{ give = function(id) … end, take = function(id) … end, ready = function(is) … end, leave = function() … end }
--   Trade.show{ partner = "Mia", mine = { items }, theirs = { items }, have = { items I could add }, iReady = false, theyReady = true, ends = nil }
--   Trade.hide("Mia left the trade")
--
-- Answers: what do I give, what do I get, and did the other one change something?
-- The server owns the trade (service Trade). It sends the whole state after each change; this window only draws it and
-- sends wishes. What protects children here: both sides stay in view, everything has its name and its rarity in words, a change is said in
-- words, and the last three seconds count down.

local Workspace = game:GetService("Workspace")

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Layout = require("../Interface/Layout")
local Lists = require("../Interface/Lists")
local Skins = require("../Interface/Skin")
local Windows = require("../Interface/Windows")

local Trade = {}

export type Item = { id: string, name: string, icon: string?, picture: string?, model: any?, rarity: any?, count: number?, a: any?, b: any? }
export type State = { partner: string, mine: { Item }, theirs: { Item }, have: { Item }, iReady: boolean, theyReady: boolean, ends: number? }
export type Plan = { give: (string) -> (), take: (string) -> (), ready: (boolean) -> (), leave: () -> () }

local draw: ((State) -> ())? = nil
local last: State? = nil
local silent = false

-- One thing on the table: picture, name, how rare, how many. As high as its two lines, and never lower than a finger.
local function rowHeight(): number
	return math.max(Core.least(), Core.textSize("text") + Core.textSize("small") + 5)
end
local function row(item: Item, press: (() -> ())?): GuiObject
	local base = Core.make(if press then "TextButton" else "Frame", { Name = item.id, BackgroundTransparency = 1 })
	Layout.picture(base, item :: any, 2, 4, 38)
	local word = Layout.rarity(item.rarity)
	local many = if (item.count or 1) > 1 then `x{Core.short(item.count :: number)}` else nil
	-- the name gets the whole width: what somebody gets must be read to its end
	local column = Core.box(nil, nil, { Name = "Info", Position = UDim2.fromOffset(46, 0), Size = UDim2.new(1, -48, 1, 0), Parent = base }, { Core.list("down", 0, "start", "center") })
	local name = Basic.text(item.name, { name = "ItemName", size = "text", strong = true })
	name.AutomaticSize, name.TextTruncate, name.Size, name.Parent = Enum.AutomaticSize.None, Enum.TextTruncate.AtEnd, UDim2.new(1, 0, 0, Core.textSize("text")), column
	if word or many then
		local line = Core.box(nil, Core.textSize("small"), { Name = "Below", Parent = column }, { Core.list("across", 8) })
		if many then
			Basic.text(many, { name = "Amount", voice = "number", size = "small", strong = true, raw = true }).Parent = line
		end
		if word then
			Basic.text(word, { name = "Rarity", size = "small", color = "soft" }).Parent = line
		end
	end
	Layout.hair(base, rowHeight() - 1)
	if press then
		(base :: TextButton).Activated:Connect(press)
	end
	return base
end

function Trade.start(plan: Plan)
	Windows.window({
		name = "Trade", title = "Trade", icon = "swap", grow = true,
		closed = function()
			if not silent then
				plan.leave()
			end
			silent = false
		end,
		body = function(body)
			local wide = math.min(817, Core.device.room.X - 30) - 2 * Core.IN
			local side = math.floor(wide * 0.6)
			local left, right = Layout.split(body, side)
			local foot = Layout.MAIN + Core.GAP
			local function title(parent: Instance, words: string, raw: boolean?): TextLabel
				local label = Basic.text(words, { name = "Title", size = "text", strong = true, raw = raw })
				label.AutomaticSize, label.TextTruncate, label.Position, label.Size, label.Parent = Enum.AutomaticSize.None, Enum.TextTruncate.AtEnd, UDim2.fromOffset(0, -5), UDim2.new(1, 0, 0, 22), parent
				return label
			end
			title(left, "Your things")
			local have = Layout.things({ items = {}, name = "Inventory", empty = "You have nothing to trade.", props = { Position = UDim2.fromOffset(0, 21), Size = UDim2.new(1, 0, 1, -21) }, choose = function(thing)
				plan.give(thing.id)
			end })
			have.Parent = left
			local tray = math.floor((side - 34) / 2)
			local function table_(name: string, x: number, words: string, nothing: string, press: ((string) -> ())?): (TextLabel, ScrollingFrame)
				local frame = Core.box(tray, nil, { Name = name, Position = UDim2.fromOffset(x, 0), Size = UDim2.new(0, tray, 1, -foot), Parent = right })
				local label = title(frame, words, press == nil)
				local ground = Core.make("Frame", { Name = "Tray", ClipsDescendants = true, Position = UDim2.fromOffset(0, 21), Size = UDim2.new(1, 0, 1, -21), Parent = frame })
				Skins.now().field(ground)
				local new = Lists.list({ items = {}, height = rowHeight(), gap = 0, name = "Items", empty = nothing, props = { Position = UDim2.fromOffset(8, 5), Size = UDim2.new(1, -16, 1, -10) }, draw = function(item: Item)
					return row(item, if press then function() (press :: any)(item.id) end else nil)
				end })
				new.Parent = ground
				return label, new
			end
			local _, mine = table_("YourOffer", 0, "You give", "Tap a thing at the left to give it.", plan.take)
			local theirTitle, theirs = table_("TheirOffer", side - tray, "", "Nothing yet.", nil)
			local arrow = Basic.icon("swap", 24, "soft", "soft")
			arrow.AnchorPoint, arrow.Position, arrow.Parent = Vector2.new(0.5, 0.5), UDim2.new(0.5, 0, 0.5, -foot / 2 + 10), right

			-- below: what the other one does, and the own yes at the place of every main button
			local press = 224
			local sign = Core.box(nil, Layout.MAIN, { Name = "Partner", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, -press - Core.GAP, 0, Layout.MAIN), Parent = right }, { Core.list("across", 7) })
			local yes = Basic.button({ text = "Ready", kind = "good", name = "Ready", width = math.min(press, side * 0.5), height = Layout.MAIN, press = function()
				if last then
					plan.ready(not last.iReady)
				end
			end })
			yes.AnchorPoint, yes.Position, yes.Parent = Vector2.new(1, 1), UDim2.fromScale(1, 1), right
			local quiet: GuiObject? = nil

			draw = function(state: State)
				local changed = last and #last.theirs ~= #state.theirs and last.iReady
				Core.set(theirTitle, `{state.partner} gives`)
				local list = {}
				for _, item in state.have do
					local thing = table.clone(item) :: any
					local word = Layout.rarity(item.rarity)
					thing.state = if word then { text = word, rarity = true } else nil
					table.insert(list, thing)
				end
				Core.set(have, { items = list })
				Core.set(mine, state.mine)
				Core.set(theirs, state.theirs)
				sign:ClearAllChildren()
				Core.list("across", 7).Parent = sign
				if state.ends then
					Basic.text("Swaps in", { size = "text" }).Parent = sign
					Basic.timer({ ends = state.ends, warn = 5, size = "lead", name = "Countdown", plain = true, icon = false }).Parent = sign
				else
					if state.theyReady then
						Basic.icon("check", 18, "text", "text").Parent = sign
					elseif changed then
						Basic.icon("alert", 20, "bad", "paper").Parent = sign
					end
					local words = Basic.text(if state.theyReady then `{state.partner} is ready` elseif changed then "They changed it. Look again!" else `{state.partner} is choosing`, { name = "Status", size = "text", strong = changed == true, wrap = true, lines = 2 })
					words.Size, words.Parent = UDim2.new(1, -30, 0, 0), sign
				end
				-- green only when something lies on the table and the own yes is still missing
				local nothing = #state.mine == 0 and #state.theirs == 0
				if quiet then
					quiet:Destroy()
					quiet = nil
				end
				yes.Visible = not state.iReady
				if state.iReady then
					local stop = Basic.button({ text = if state.ends then "Stop" else "Take it back", kind = "plain", name = "NotReady", width = math.min(press, side * 0.5), height = Layout.MAIN, press = function()
						plan.ready(false)
					end })
					stop.AnchorPoint, stop.Position, stop.Parent = Vector2.new(1, 1), UDim2.fromScale(1, 1), right
					quiet = stop
				else
					Core.set(yes, { text = if nothing then "Nothing yet" else "Ready", enabled = not nothing, why = "Put something on the table first" })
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
