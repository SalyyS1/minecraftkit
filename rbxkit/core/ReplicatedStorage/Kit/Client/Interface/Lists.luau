--!strict
-- @part interface-lists | lists and grids that stay quick with 500 entries, and a plain column that scrolls | needs interface-core
--
--   UI.grid{ items = goods, cell = Vector2.new(116, 132), draw = function(item, index) return UI.card{ … } end }
--   UI.list{ items = quests, height = 60, draw = function(item, index) return row end, empty = "No quests today" }
--   UI.set(grid, otherItems)     -- shows other entries; the place in the list stays when it can
--
-- Only what can be seen exists: about 20 cells, no matter how long the list is. So draw() runs again when an entry
-- comes back into view: keep nothing in a cell that must survive, keep it in the entry.

local Core = require("./Core")
local make = Core.make

local Lists = {}
local fillers: { [ScrollingFrame]: ({ any }) -> () } = setmetatable({}, { __mode = "k" }) :: any

export type Grid = {
	items: { any },
	cell: Vector2?, -- least width and height of a cell in units; cells grow in width to fill the row
	draw: (any, number, any) -> GuiObject,
	gap: number?,
	columns: number?, -- a fixed number instead of "as many as fit"
	plan: ((number, number, number) -> any)?, -- (how many things, width, height) -> { columns, height, ... } in place of cell; draw() gets it as its third value
	under: ((any, number, any) -> GuiObject?)?, -- lies behind a cell, for example the card of the chosen one
	row: ((any) -> (GuiObject?, number))?, -- lies behind a whole row, and how far down in it: the shelf on which things stand
	empty: string?, -- said when there is nothing
	name: string?,
	props: Core.Props?,
}

function Lists.grid(o: Grid): ScrollingFrame
	local gap = o.gap or Core.GAP
	local items = o.items
	local scroll: ScrollingFrame = make("ScrollingFrame", {
		Name = o.name or "Grid", Size = UDim2.fromScale(1, 1), ScrollBarThickness = 6, ScrollBarImageColor3 = Core.color("soft"),
		ScrollingDirection = Enum.ScrollingDirection.Y, ElasticBehavior = Enum.ElasticBehavior.WhenScrollable, SelectionGroup = true,
	})
	for key, value in o.props or {} do
		(scroll :: any)[key] = value
	end
	-- measures how many pixels a unit has here, whatever scales lie above
	local probe = Core.box(100, 1, { Name = "Measure", Visible = false, Parent = scroll })
	local cells: { [number]: { GuiObject } } = {}
	local rows: { [number]: GuiObject } = {}
	local known = ""

	local function clear()
		for index, list in cells do
			for _, one in list do
				one:Destroy()
			end
			cells[index] = nil
		end
		for number, one in rows do
			one:Destroy()
			rows[number] = nil
		end
	end

	local function place()
		local unit = probe.AbsoluteSize.X / 100
		if unit <= 0 then
			return
		end
		local width, height = scroll.AbsoluteWindowSize.X / unit, scroll.AbsoluteWindowSize.Y / unit
		if scroll.CanvasSize.Y.Offset > height + 0.5 then
			width = scroll.AbsoluteSize.X / unit
		end
		local function measure(room: number): (number, number, any)
			if o.plan then
				local m = o.plan(#items, room, height)
				return m.columns, m.height, m
			end
			local cell = o.cell :: Vector2
			return o.columns or math.max(1, math.floor((room + gap) / (cell.X + gap))), cell.Y, nil
		end
		local columns, high, plan = measure(width)
		local step = high + gap
		local count = math.ceil(#items / columns)
		local long = count * step - gap
		local scrolls = long > height + 1
		if scrolls then -- the bar gets a strip of its own at the right
			width -= 14
			columns, high, plan = measure(width)
			step = high + gap
			count = math.ceil(#items / columns)
			long = count * step - gap
		end
		local now = `{columns}|{math.floor(high)}|{math.floor(width)}|{scrolls}`
		if now ~= known then
			known = now
			clear()
		end
		scroll.CanvasSize = UDim2.fromOffset(0, if scrolls then long + 4 else 0)
		local top = scroll.CanvasPosition.Y / unit
		local wide = (width - gap * (columns - 1)) / columns
		local free = if columns > 1 and #items < columns then (columns - #items) / 2 else 0 -- few things stand in the middle
		local low = if scrolls or columns == 1 then 0 else math.max(0, math.floor((height - long) / 2))
		local first = math.max(0, math.floor((top - 4) / step) - 1) * columns + 1
		local last = math.min(#items, (math.floor((top + height) / step) + 2) * columns)
		for index, list in cells do
			if index < first or index > last then
				for _, one in list do
					one:Destroy()
				end
				cells[index] = nil
			end
		end
		for index = first, last do
			local column, number = (index - 1) % columns, (index - 1) // columns
			local y = low + number * step
			if o.row and not rows[number] then
				local one, down = o.row(plan)
				if one then
					one.Position, one.Size, one.ZIndex, one.Parent = UDim2.fromOffset(0, y + down), UDim2.fromOffset(width, one.Size.Y.Offset), 1, scroll
					rows[number] = one
				end
			end
			if not cells[index] then
				local list = { o.draw(items[index], index, plan) }
				if o.under then
					table.insert(list, (o.under(items[index], index, plan)) :: any)
				end
				for i, one in list do
					one.LayoutOrder, one.ZIndex = index, if i == 1 then 2 else 0
					one.Size = UDim2.fromOffset(wide, high)
					one.Position = UDim2.fromOffset((column + free) * (wide + gap), y)
					one.Parent = scroll
				end
				cells[index] = list
			end
		end
	end

	local nothing = if o.empty
		then make("TextLabel", {
			Name = "Empty", Text = o.empty, FontFace = Core.font("text"), TextSize = Core.textSize("text"), TextColor3 = "soft", TextWrapped = true,
			Size = UDim2.fromScale(1, 1), Visible = #items == 0, Parent = scroll,
		})
		else nil
	scroll:GetPropertyChangedSignal("CanvasPosition"):Connect(place)
	scroll:GetPropertyChangedSignal("AbsoluteWindowSize"):Connect(place)
	probe:GetPropertyChangedSignal("AbsoluteSize"):Connect(place)
	scroll.AncestryChanged:Connect(function()
		task.defer(place)
	end)
	local function set(now: any)
		items = now
		clear()
		if nothing then
			nothing.Visible = #items == 0
		end
		place()
	end
	fillers[scroll] = set
	return Core.settable(scroll, set)
end

-- For parts that are made of a grid and take more than its items with UI.set.
function Lists.fill(grid: ScrollingFrame, items: { any })
	fillers[grid](items)
end

export type List = {
	items: { any },
	height: number, -- of one row
	draw: (any, number, any) -> GuiObject,
	gap: number?,
	under: ((any, number, any) -> GuiObject?)?,
	plan: ((number, number, number) -> any)?,
	empty: string?,
	name: string?,
	props: Core.Props?,
}

function Lists.list(o: List): ScrollingFrame
	return Lists.grid({ items = o.items, cell = if o.plan then nil else Vector2.new(10, o.height), plan = o.plan, columns = 1, gap = o.gap or 6, draw = o.draw, under = o.under, empty = o.empty, name = o.name or "List", props = o.props })
end

-- A column of any things that scrolls when it is too long: settings, a text, a form. All of it exists, so keep it under 40.
function Lists.scroll(children: { any }, gap: number?, name: string?): ScrollingFrame
	return make("ScrollingFrame", {
		Name = name or "Scroll", Size = UDim2.fromScale(1, 1), AutomaticCanvasSize = Enum.AutomaticSize.Y, ScrollBarThickness = 6,
		ScrollBarImageColor3 = "soft", ScrollingDirection = Enum.ScrollingDirection.Y, VerticalScrollBarInset = Enum.ScrollBarInset.ScrollBar, SelectionGroup = true,
	}, { Core.list("down", gap or 8, "start"), Core.pad(1, 1, 6, 1), children })
end

return Lists
