--!strict
-- @part layout | the order that all windows share: things at the left, the chosen one at the right, one main button at its foot | needs drawn, interface-basic, interface-core, interface-lists, skin
--
-- An own window takes UI.choice (Interface/Choice), which puts these parts together. Single parts, for a window of another kind:
--	local left, right = Layout.split(body)                                 -- list and detail with the parting line of the style between them
--	Layout.things({ items = things, chosen = "rod", choose = fn }).Parent = left
--	local show = Layout.detail(right)      show({ name = "Willow Rod", line = "Reaches the deep water", main = { text = "Buy", press = fn } })
--	Layout.table({ { "Reach", "22", "26", "b" } }, { nowPicture, thenPicture })       -- what, now, then, which one is better
--	Layout.ranks({ { name = "Mia", value = 640, mine = false } })         -- names with bars
--	Layout.setting("Music", UI.slider({ … }), "60")                       -- one row: the word left, what moves at the right margin
--
-- A thing: { id, name, icon | picture | model | creature | who, state = { icon, text }, note, new, locked, count, rarity }
-- Its state is a sign and a word, never a colour alone: price, tick and "Yours", lock and the way to it, "316 more".
-- Few things (up to four) are shown large, many in rows with a part of the next row in view, so that one sees that more follow.
local Basic = require("./Basic")
local Core = require("./Core")
local Drawn = require("./Drawn")
local Lists = require("./Lists")
local Skins = require("./Skin")
local Creatures = require("../../Creatures")

local make = Core.make

export type State = { icon: string?, text: string?, price: boolean?, raw: boolean?, rarity: boolean? } -- rarity: the text is the word of the rarity, so its colour may lie behind the picture
export type Thing = {
	id: string, name: string, icon: string?, picture: string?, model: any?, a: any?, b: any?,
	state: State?, note: string?, new: boolean?, locked: boolean?, count: number?, rarity: any?,
	raw: boolean?, -- the name is not translated: the name of a player
	[string]: any,
}
export type Main = {
	text: string, icon: string?, price: { icon: string?, text: string }?, kind: string?, press: (() -> ())?, enabled: boolean?, why: string?, name: string?, sound: string?, hold: boolean?,
}
export type Detail = {
	name: string, line: string?, raw: boolean?,
	rarity: any?, -- its word stands below the name, its colour beside the word
	thing: Thing?, -- shown large
	rows: { { any } }?, heads: { Thing }?, -- a table: { what, value } or { what, now, then, "a" | "b" } (the better one)
	inside: ((Frame) -> ())?, -- anything else for the middle
	who: Thing?, says: string?, -- somebody answers: a no with its reason
	main: Main?, more: { Main }?,
}

local Layout = {}

Layout.MAIN = 57 -- the height of the main button, the same in every window
Layout.words = { common = "Common", uncommon = "Uncommon", rare = "Rare", epic = "Epic", legend = "Legendary" } :: { [any]: string }
local ORDER = { "common", "uncommon", "rare", "epic", "legend" }

function Layout.rarity(value: any): string?
	return Layout.words[if type(value) == "number" then ORDER[value] else value]
end

-- About how many lines these words take: letters are a little more than half as wide as they are high.
local function linesOf(words: string, width: number, size: string, most: number, wide: number?): number
	local room, lines, line = width / (Core.sizes[size] * (wide or 0.56)), 1, 0
	for _, word in string.split(words, " ") do
		local long = utf8.len(word) or #word
		if line > 0 and line + 1 + long > room then
			lines += 1
			line = long
		else
			line += long + (if line > 0 then 1 else 0)
		end
	end
	return math.min(most, lines)
end
Layout.linesOf = linesOf

----------------------------------------------------------------------------------------------- left and right

-- The right part is as wide as its button and its longest line need, the left one takes the rest.
function Layout.split(body: GuiObject, side: number?): (Frame, Frame)
	local wide = math.min(817, Core.device.room.X - 30) - 2 * Core.IN
	local right = side or math.clamp(math.floor(wide * 0.29), 204, 224)
	local list = Core.box(nil, nil, { Name = "List", Size = UDim2.new(1, -right - 2 * Core.IN - 1, 1, 0), Parent = body })
	local detail = Core.box(right, nil, { Name = "Detail", AnchorPoint = Vector2.new(1, 0), Position = UDim2.fromScale(1, 0), Parent = body })
	local line = make("Frame", { Name = "Parting", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(1, -right - Core.IN, 0, -12), Size = UDim2.new(0, 3, 1, 12 + Core.IN), Parent = body })
	Skins.now().part(line)
	return list, detail
end

----------------------------------------------------------------------------------------------- things

-- The thing itself: its uploaded picture, its model, or its sign. In a list it takes about two thirds of its card.
function Layout.picture(parent: Instance, thing: Thing, x: number, y: number, side: number, look: any?): any
	local l = look or {}
	if thing.who then
		local Portrait = Core.neighbour("Portrait")
		local face = Portrait and Portrait.make(thing.who, { mood = thing.mood, size = side, ground = Core.color("portrait") })
		if face then
			face.Position, face.Parent = UDim2.fromOffset(x, y), parent
			return face
		end
	end
	if thing.creature then -- a creature of the kit, whole, as it stands in the world
		local window = Drawn.model(parent, Creatures.make(thing.creature), x, y, side, { dark = thing.locked == true })
		window.Name = "Picture"
		return window
	end
	if thing.picture or thing.model then
		return Drawn.thing(parent, thing :: any, x, y, side, { dark = if thing.locked then "soft" else nil })
	end
	local small = math.floor(side * 0.84)
	local icon = Basic.picture(thing.icon or "question", small, thing.a or l.a, thing.b or l.b, thing.locked == true)
	icon.Name, icon.Position, icon.Parent = "Picture", UDim2.fromOffset(x + math.floor((side - small) / 2), y + math.floor((side - small) / 2)), parent
	return icon
end

-- The board under one row of things, for a window that puts them there itself. y: the lower edge of the pictures.
function Layout.shelf(parent: GuiObject, y: number, width: number)
	local shelf = Skins.now().shelf
	if shelf then
		local board = Core.box(width, 12, { Name = "Row", ZIndex = 1, Position = UDim2.fromOffset(0, y), Parent = parent })
		shelf(board)
	end
end
function Layout.shelfRoom(): number
	return if Skins.now().shelf then Skins.now().SHELF or 0 else 0
end

-- Rows of one height: all of them when they fit, else as many whole ones as fit and a part of the next, so that one sees that more follow.
-- peek: how much of it. A thing is cut through its picture (0.42), a row of words below its words (0.6), a board shows whole rows (0).
function Layout.rows(count: number, least: number, height: number, gap: number, most: number?, peek: number?): number
	local part = peek or 0.42
	if count * (least + gap) - gap <= height then
		return math.min(most or least, (height + gap) / math.max(1, count) - gap)
	end
	local seen = math.max(1, math.floor((height + gap) / (least + gap) - part)) + part
	return math.max(least, (height + gap) / seen - gap)
end

-- What a list of so many things measures: { columns, height, bay (how high the picture's room is), few, lines, note }
local function planFor(many: { [string]: boolean }, two: (number, string) -> boolean, long: (number) -> boolean): (number, number, number) -> any
	local shelf = Layout.shelfRoom() -- how much room the board takes between picture and name
	return function(count: number, width: number, height: number): any
		local gap, note = Core.GAP, many.note
		local few = count <= 4 and height > 170 and (width - gap * (math.clamp(count, 3, 4) - 1)) / math.clamp(count, 3, 4) > 84
		if few then
			local columns = math.clamp(count, 3, 4)
			local wide = (width - gap * (columns - 1)) / columns
			local lines = if two(wide - 8, "text") then 2 else 1
			local notes = if note and long(wide - 6) then 2 else 1
			local texts = shelf + 8 + lines * 21 + 26 + (if note then 2 + 16 * notes else 0) + 7
			local bay = math.clamp(math.floor(height - texts), 50, math.floor(wide + 6))
			return { columns = columns, height = bay + texts, bay = bay, wide = wide, few = true, lines = lines, notes = notes, size = "text", shelf = shelf }
		end
		local columns = math.max(2, math.floor((width + gap) / (94 + gap)))
		if count <= 8 then -- two full rows rather than one full and one begun
			columns = math.min(columns, if count <= 6 then 3 else 4)
		end
		local wide = (width - gap * (columns - 1)) / columns
		local lines = if two(wide - 6, "small") then 2 else 1
		local inline = note and wide >= 118 and not long(wide * 0.52) -- where there is room the note stands beside the price, and the picture gets its line
		local notes = if note and not inline and long(wide - 6) then 2 else 1
		local texts = shelf + 5 + lines * 17 + 19 + (if note and not inline then 16 * notes else 0) + 6
		local least, rows = texts + 50, math.ceil(count / columns)
		local high = math.floor(math.min(Layout.rows(rows, least, height, gap, 999), texts + wide + 4))
		return { columns = columns, height = high, bay = high - texts, wide = wide, few = false, inline = inline, lines = lines, notes = notes, size = "small", shelf = shelf }
	end
end

-- A sign and words, centred together.
local function pair(state: State, size: string, color: any, high: number, order: number?): Frame
	local row = Core.box(nil, high, { Name = "State", LayoutOrder = order or 0 }, { Core.list("across", 5, "center", "center") })
	local px = if size == "small" then 14 elseif state.price then 21 else 17
	if state.icon then
		local plain = state.icon == "check" or state.icon == "lock"
		local sign = Basic.icon(state.icon, px, if plain then color else nil, if plain then color else nil)
		sign.Parent = row
	end
	if state.text then
		local label = Basic.text(state.text, { name = "Words", voice = if state.price then "number" else "text", size = if size == "small" then "small" elseif state.price then "lead" else "text", strong = true, color = color, raw = state.raw or state.price })
		label.AutomaticSize, label.Size, label.Parent = Enum.AutomaticSize.X, UDim2.fromOffset(0, high), row
	end
	return row
end

-- One thing on its place: picture, name, one line of state, a note. m says how large (see planFor). Gives back the button, the ground behind it and the colours of the skin.
function Layout.card(thing: Thing, m: any, is: boolean, choose: ((Thing) -> ())?): (GuiButton, Frame, any)
	local under = Core.box(nil, nil, { Name = "Ground" })
	local state = thing.state
	local look = Skins.now().place(under, { chosen = is, locked = thing.locked, bay = m.bay, color = if thing.rarity and state and state.rarity then Core.rarity(thing.rarity) else nil }) or {}
	local base = make("TextButton", { Name = thing.id, BackgroundTransparency = 1 })
	if is then
		base:SetAttribute("Chosen", true)
	end
	local side = math.floor(math.min(m.bay - 6, m.wide - 14))
	Layout.picture(base, thing, math.floor((m.wide - side) / 2), m.bay - side, side, look)
	if (thing.count or 1) > 1 then
		local number = Basic.text(`x{Core.short(thing.count :: number)}`, { name = "Amount", voice = "number", size = "small", color = "light", raw = true })
		local plate = Core.box(0, 18, { Name = "Count", AnchorPoint = Vector2.new(1, 1), Position = UDim2.fromOffset(math.floor(m.wide / 2 + side / 2) + 4, m.bay - 5), AutomaticSize = Enum.AutomaticSize.X, ZIndex = 4, BackgroundTransparency = 0, BackgroundColor3 = "ink", Parent = base }, { Core.corner(math.min(4, Core.style.shape.small)), Core.pad(0, 4), Core.list("across", 0, "center", "center") })
		number.Parent = plate
	end
	local line = if m.few then 21 else 17
	local y = m.bay + (m.shelf or 0) + (if m.few then 8 else 5)
	local name = Basic.text(thing.name, { name = "ItemName", size = m.size, strong = true, align = "center", color = look.text, raw = thing.raw })
	name.AutomaticSize, name.TextWrapped, name.TextTruncate, name.TextYAlignment = Enum.AutomaticSize.None, m.lines > 1, Enum.TextTruncate.AtEnd, Enum.TextYAlignment.Center
	name.Position, name.Size, name.Parent = UDim2.fromOffset(3, y), UDim2.new(1, -6, 0, line * m.lines + 1), base
	y += line * m.lines
	if state then
		local row = pair(state, m.size, if thing.locked then look.soft else look.text, if m.few then 26 else 19)
		if m.inline and thing.note then
			local note = Basic.text(thing.note, { name = "Note", size = "small", color = look.soft })
			note.LayoutOrder, note.Parent = 9, row
		end
		row.Position, row.Parent = UDim2.fromOffset(0, y), base
		y += if m.few then 26 else 19
	end
	if thing.note and not m.inline then
		local note = Basic.text(thing.note, { name = "Note", size = "small", align = "center", color = look.soft })
		note.AutomaticSize, note.TextTruncate, note.Position, note.Size, note.Parent = Enum.AutomaticSize.None, Enum.TextTruncate.AtEnd, UDim2.fromOffset(2, if state then y - 1 else y + 1), UDim2.new(1, -4, 0, 1 + 16 * (m.notes or 1)), base
		note.TextWrapped, note.TextYAlignment = (m.notes or 1) > 1, Enum.TextYAlignment.Top
	end
	if thing.new then
		local tag = Layout.new()
		tag.Position, tag.ZIndex, tag.Parent = UDim2.fromOffset(4, 4), 5, base
	end
	Basic.pressable(base, { down = function() end, over = function() end }, { press = function()
		if choose then
			choose(thing)
		end
	end })
	return base, under, look
end

export type Things = {
	items: { Thing }, chosen: string?, choose: ((Thing) -> ())?, empty: string?, name: string?, props: any?,
}

-- The list of things. UI.set(list, { items = …, chosen = "rod" }) shows it anew.
function Layout.things(o: Things): ScrollingFrame
	local items, chosen = o.items, o.chosen
	local has: { [string]: boolean } = {}
	local beneath: { [string]: GuiObject } = {}
	local function count()
		has.note = false
		for _, thing in items do
			has.note = has.note or thing.note ~= nil
		end
	end
	count()
	local function two(width: number, size: string): boolean
		for _, thing in items do
			if linesOf(thing.name, width, size, 2) > 1 then
				return true
			end
		end
		return false
	end
	local function long(width: number): boolean
		for _, thing in items do
			if thing.note and linesOf(thing.note, width, "small", 2, 0.52) > 1 then
				return true
			end
		end
		return false
	end
	local grid: ScrollingFrame
	grid = Lists.grid({
		items = items, name = o.name or "Things", empty = o.empty, props = o.props,
		plan = function(many, width, height)
			return planFor(has, two, long)(many, width, height)
		end,
		draw = function(thing: Thing, _: number, m: any)
			local base, under = Layout.card(thing, m, thing.id == chosen, o.choose)
			beneath[thing.id] = under
			return base
		end,
		under = function(thing: Thing)
			return beneath[thing.id]
		end,
		row = if Skins.now().shelf then function(m: any): (GuiObject?, number)
			local board = Core.box(nil, 12, { Name = "Row" })
			Skins.now().shelf(board)
			return board, m.bay
		end else nil,
	})
	local fill = grid
	return Core.settable(grid, function(now: any)
		items, chosen = now.items or items, now.chosen
		count()
		Lists.fill(fill, items)
	end)
end

-- The word "New" on its tag.
function Layout.new(words: string?): Frame
	local tag = Core.box(nil, 20, { Name = "New", Size = UDim2.fromOffset(0, 20), AutomaticSize = Enum.AutomaticSize.X, BackgroundTransparency = 0 })
	local color = Skins.now().tag(tag)
	Core.pad(0, 7).Parent = tag
	local label = Basic.text(words or "New", { size = "small", strong = true, color = color, align = "center" })
	label.AutomaticSize, label.Size, label.Parent = Enum.AutomaticSize.X, UDim2.fromOffset(0, 20), tag
	return tag
end

----------------------------------------------------------------------------------------------- the chosen thing

local function hair(parent: Instance, y: number)
	make("Frame", { Name = "Line", Position = UDim2.fromOffset(0, y), Size = UDim2.new(1, 0, 0, 1.5), BackgroundColor3 = "line", Parent = parent })
end
Layout.hair = hair

-- rows: { what, value } or { what, a, b, "a" | "b" | nil }. The better value lies on a plate, so one sees it without colour.
-- high: the room there is; a table that would not fit gets lower rows, then loses its pictures.
function Layout.table(rows: { { any } }, heads: { Thing }?, high: number?): Frame
	local ROW, HEAD, CELL = 30, if heads then 42 else 0, 66
	if high and HEAD + ROW * #rows > high then
		if (high - HEAD) / #rows < 24 then
			heads, HEAD = nil, 0
		end
		ROW = math.clamp((high - HEAD) / #rows, 22, 30)
	end
	local frame = Core.box(nil, HEAD + #rows * ROW, { Name = "Table" })
	for i, thing in heads or {} do
		local at = make("Frame", { Name = "Head", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, if i == 1 then -CELL - Core.GAP else 0, 0, 0), Size = UDim2.fromOffset(CELL, HEAD), Parent = frame })
		Layout.picture(at, thing, (CELL - 40) / 2, 0, 40)
	end
	for i, row in rows do
		local line = Core.box(nil, ROW, { Name = `Row{i}`, Position = UDim2.fromOffset(0, HEAD + (i - 1) * ROW), Parent = frame })
		hair(line, 0)
		local pairs_ = row[3] ~= nil
		local what = Basic.text(tostring(row[1]), { name = "What", size = "text" })
		what.AutomaticSize, what.TextTruncate, what.Size, what.Parent = Enum.AutomaticSize.None, Enum.TextTruncate.AtEnd, UDim2.new(1, if pairs_ then -2 * CELL - 2 * Core.GAP else -CELL - 34, 1, 0), line
		for k = 2, if pairs_ then 3 else 2 do
			local best = pairs_ and row[4] == (if k == 2 then "a" else "b")
			local cell = Core.box(nil, 24, { Name = if k == 2 then "Now" else "Then", AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, if pairs_ and k == 2 then -CELL - Core.GAP else 0, 0.5, 1), Size = UDim2.fromOffset(if pairs_ then CELL else CELL + 30, 24), Parent = line })
			local color = if best then Skins.now().best(cell) else Core.color("text")
			local value = Basic.text(tostring(row[k]), { name = "Value", voice = "number", size = "text", color = color, align = if pairs_ then "center" else "right", raw = true })
			value.AutomaticSize, value.Size, value.Parent = Enum.AutomaticSize.None, UDim2.fromScale(1, 1), cell
		end
	end
	return frame
end

local function button(plan: Main, high: number): GuiObject
	if plan.hold and plan.enabled ~= false then
		local one = Basic.hold({ text = plan.text, icon = plan.icon, kind = plan.kind or "bad", width = 0, height = high, done = plan.press or function() end })
		one.Name = plan.name or "Main"
		return one
	end
	return Basic.button({
		name = plan.name or "Main", text = plan.text, icon = plan.icon, price = plan.price, kind = plan.kind or "good", width = 0, height = high, size = if high >= Layout.MAIN then "lead" else "text",
		enabled = plan.enabled, why = plan.why, press = plan.press, sound = plan.sound,
	})
end

-- The right part of a window. The function it gives back shows one detail; nil: nothing is chosen.
function Layout.detail(parent: GuiObject): (Detail?) -> ()
	local side = parent.Size.X.Offset
	return function(d: Detail?)
		parent:ClearAllChildren()
		if not d then
			return
		end
		local foot = 0
		if d.main then
			local main = button(d.main, Layout.MAIN)
			main.AnchorPoint, main.Position, main.Parent = Vector2.new(0, 1), UDim2.fromScale(0, 1), parent
			main:SetAttribute("Main", true)
			foot = Layout.MAIN + Core.GAP
		end
		for _, plan in d.more or {} do
			local high = Core.least()
			local one = button({ text = plan.text, icon = plan.icon, price = plan.price, kind = plan.kind or "plain", press = plan.press, enabled = plan.enabled, why = plan.why, name = plan.name or plan.text }, high)
			one.AnchorPoint, one.Position, one.Parent = Vector2.new(0, 1), UDim2.new(0, 0, 1, -foot), parent
			foot += high + Core.GAP
		end
		local column = Core.box(nil, nil, { Name = "Info", Size = UDim2.new(1, 0, 1, -foot), Position = UDim2.fromOffset(0, -2), Parent = parent }, { Core.list("down", 2, "start") })
		Basic.text(d.name, { name = "Name", size = "lead", strong = true, wrap = true, lines = 2, raw = d.raw }).Parent = column
		local word = d.rarity and Layout.rarity(d.rarity)
		if word then
			Core.box(nil, 19, { Name = "Rarity", Parent = column }, {
				Core.list("across", 6), make("Frame", { Name = "Colour", Size = UDim2.fromOffset(11, 11), BackgroundColor3 = Core.rarity(d.rarity) }, { Core.corner(if Core.style.shape.small <= 3 then 1 else 0.5), Core.stroke("ink", 1.5, "Inner", 0.4) }),
				Basic.text(word, { size = "small", strong = true, color = "soft" }),
			})
		end
		if d.line then
			Basic.text(d.line, { name = "Line", size = "text", wrap = true, lines = 3 }).Parent = column
		end
		local fill = Core.box(nil, 0, { Name = "Middle", Parent = column }, { make("UIFlexItem", { FlexMode = Enum.UIFlexMode.Fill }) })
		if d.says then
			local speaks = Core.box(nil, nil, { Name = "Answer", Position = UDim2.fromOffset(0, 8), Parent = fill })
			hair(speaks, 0)
			local face = Core.box(66, 66, { Name = "Face", Position = UDim2.fromOffset(2, 13), BackgroundColor3 = "portrait", BackgroundTransparency = 0, Parent = speaks })
			Skins.now().face(face)
			Layout.picture(face, d.who or { id = "no", name = "", icon = "alert" }, 0, 0, 66)
			local x = 80
			if d.who and d.who.name ~= "" then
				Basic.text(d.who.name, { name = "Who", size = "text", strong = true, props = { Position = UDim2.fromOffset(x, 8) } }).Parent = speaks
			end
			Basic.text(d.says, { name = "Says", size = "text", wrap = true, lines = 4, props = { Position = UDim2.fromOffset(x, if d.who and d.who.name ~= "" then 9 + Core.textSize("text") else 12), Size = UDim2.new(1, -x, 0, 0) } }).Parent = speaks
		elseif d.rows then
			local rows, heads, room = d.rows, d.heads, 0
			local function see()
				local now = math.floor(fill.AbsoluteSize.Y / math.max(0.01, parent.AbsoluteSize.X / side)) - 6
				if now > 20 and math.abs(now - room) > 2 then
					room = now
					fill:ClearAllChildren()
					make("UIFlexItem", { FlexMode = Enum.UIFlexMode.Fill, Parent = fill })
					local list = Layout.table(rows, heads, now)
					list.Position, list.Parent = UDim2.fromOffset(0, 6), fill
				end
			end
			fill:GetPropertyChangedSignal("AbsoluteSize"):Connect(see)
			task.defer(see)
		elseif d.inside then
			d.inside(fill)
		elseif d.thing then
			local thing = d.thing
			local shown = 0
			local function see()
				local unit = parent.AbsoluteSize.X / side
				if unit <= 0 then
					return
				end
				local wide, high = fill.AbsoluteSize.X / unit, fill.AbsoluteSize.Y / unit
				local px = math.floor(math.min(wide, high - 4, 170))
				if px < 90 and not (thing.who or thing.creature or thing.picture or thing.model) then
					px = math.floor(px / 0.84) -- where room is short a sign uses all of it, without the margin it has in a card
				end
				if px > 24 and math.abs(px - shown) > 2 then
					shown = px
					fill:ClearAllChildren()
					make("UIFlexItem", { FlexMode = Enum.UIFlexMode.Fill, Parent = fill })
					Layout.picture(fill, thing, math.floor((wide - px) / 2), math.floor((high - px) / 2), px)
				end
			end
			fill:GetPropertyChangedSignal("AbsoluteSize"):Connect(see)
			task.defer(see)
		end
	end
end

----------------------------------------------------------------------------------------------- rows

export type Rank = { name: string, value: number, text: string?, mine: boolean?, place: number?, userId: number?, hint: string? }

-- Names with bars, the own row on a card of its own. most: the value of a full bar. high: one row.
function Layout.rank(row: Rank, most: number, o: { high: number, face: ((number?, number) -> Frame)?, icon: string?, bar: boolean? }): GuiObject
	local frame = Core.box(nil, o.high, { Name = `Row{row.place or ""}` })
	local look: any = { text = Core.color("text"), soft = Core.color("soft") }
	if row.mine then
		look = Skins.now().place(Core.box(nil, nil, { Name = "Mine", ZIndex = 0, Parent = frame }), { chosen = true })
	end
	local x = 10
	local color, soft = look.text, look.soft
	if row.place then
		local number = Basic.text(tostring(row.place), { name = "Place", voice = "number", size = "lead", color = color, align = "center", raw = true })
		number.AutomaticSize, number.Position, number.Size, number.Parent = Enum.AutomaticSize.None, UDim2.fromOffset(x - 4, 0), UDim2.new(0, 34, 1, 0), frame
		x += 38
	end
	if o.face then
		local face = o.face(row.userId, 32)
		face.AnchorPoint, face.Position, face.Parent = Vector2.new(0, 0.5), UDim2.new(0, x, 0.5, 0), frame
		x += 42
	end
	local bar = o.bar ~= false
	local tail = if bar or row.hint then 96 else 54 -- room for the number at the end
	local value = Core.box(nil, nil, { Name = "Score", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -10, 0, 0), Size = UDim2.new(0, tail, 1, 0), Parent = frame }, {
		Core.list("across", 6, "center", "end"), Basic.text(row.text or Core.short(row.value), { name = "Value", voice = "number", size = "lead", color = color, raw = true }), if o.icon then Basic.icon(o.icon, 20) else nil,
	})
	value.LayoutOrder = 9
	local name = Basic.text(row.name, { name = "PlayerName", size = "text", strong = true, color = color, raw = not row.mine })
	name.AutomaticSize, name.TextTruncate, name.Position, name.Parent = Enum.AutomaticSize.None, Enum.TextTruncate.AtEnd, UDim2.fromOffset(x, 0), frame
	if row.hint then
		name.Size = UDim2.new(0, 74, 1, 0)
		local hint = Basic.text(row.hint, { name = "Hint", size = "small", color = soft })
		hint.AutomaticSize, hint.TextTruncate, hint.Position, hint.Size, hint.Parent = Enum.AutomaticSize.None, Enum.TextTruncate.AtEnd, UDim2.fromOffset(x + 80, 0), UDim2.new(1, -x - 80 - tail - 16, 1, 0), frame
	else
		name.Size = UDim2.new(if bar then 0.42 else 1, if bar then -x + 24 else -x - tail - 14, 1, 0)
	end
	if bar and not row.hint then
		local way = Basic.bar({ value = row.value / math.max(1, most), height = 10, color = if look.dark then look.text else "main" })
		way.AnchorPoint, way.Position, way.Size, way.Parent = Vector2.new(0, 0.5), UDim2.new(0.42, 34, 0.5, 0), UDim2.new(0.58, -34 - tail - 20, 0, 10), frame
	end
	return frame
end

-- One row of settings: the word, what stands there now, and at the right margin what moves.
function Layout.setting(words: string, part: GuiObject, value: string?, about: string?): (Frame, TextLabel?)
	local high = Core.least() + 1
	local row = Core.box(nil, high, { Name = part.Name .. "Row" })
	part.AnchorPoint, part.Position, part.Parent = Vector2.new(1, 0.5), UDim2.new(1, 0, 0.5, 0), row
	Core.box(nil, nil, { Name = "Info", Size = UDim2.new(1, -part.Size.X.Offset - 60, 1, 0), Parent = row }, {
		Core.list("down", -1, "start", "center"), Basic.text(words, { name = "What", size = "text", strong = true }), if about then Basic.text(about, { name = "About", size = "small", color = "soft" }) else nil,
	})
	make("Frame", { Name = "Line", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, 1.5), BackgroundColor3 = "line", Parent = row })
	if not value then
		return row, nil
	end
	local now = Basic.text(value, { name = "Value", voice = "number", size = "text", align = "right" })
	now.AutomaticSize, now.AnchorPoint, now.Position, now.Size, now.Parent = Enum.AutomaticSize.None, Vector2.new(1, 0), UDim2.new(1, -part.Size.X.Offset - 8, 0, 0), UDim2.new(0, 44, 1, 0), row
	return row, now
end

return Layout
