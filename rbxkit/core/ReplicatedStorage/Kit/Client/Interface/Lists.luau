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

export type Grid = {
	items: { any },
	cell: Vector2, -- least width and height of a cell in units; cells grow in width to fill the row
	draw: (any, number) -> GuiObject,
	gap: number?,
	columns: number?, -- a fixed number instead of "as many as fit"
	empty: string?, -- said when there is nothing
	name: string?,
	props: Core.Props?,
}

function Lists.grid(o: Grid): ScrollingFrame
	local gap = o.gap or 8
	local items = o.items
	local bar = 6
	local scroll: ScrollingFrame = make("ScrollingFrame", {
		Name = o.name or "Grid", Size = UDim2.fromScale(1, 1), ScrollBarThickness = bar, ScrollBarImageColor3 = Core.color("soft"),
		ScrollingDirection = Enum.ScrollingDirection.Y, ElasticBehavior = Enum.ElasticBehavior.WhenScrollable,
		VerticalScrollBarInset = Enum.ScrollBarInset.ScrollBar, SelectionGroup = true,
	})
	for key, value in o.props or {} do
		(scroll :: any)[key] = value
	end
	-- measures how many pixels a unit has here, whatever scales lie above
	local probe = Core.box(100, 1, { Name = "Measure", Visible = false, Parent = scroll })
	local cells: { [number]: GuiObject } = {}
	local columns = 0

	local function clear()
		for index, cell in cells do
			cell:Destroy()
			cells[index] = nil
		end
	end

	local function place()
		local unit = probe.AbsoluteSize.X / 100
		if unit <= 0 then
			return
		end
		-- the outline of a card needs a little room at the sides
		local width, height = scroll.AbsoluteWindowSize.X / unit - 8, scroll.AbsoluteWindowSize.Y / unit
		local now = o.columns or math.max(1, math.floor((width + gap) / (o.cell.X + gap)))
		if now ~= columns then
			columns = now
			clear()
		end
		local step = o.cell.Y + gap
		local rows = math.ceil(#items / columns)
		scroll.CanvasSize = UDim2.fromOffset(0, math.max(0, rows * step - gap + 10))
		local top = scroll.CanvasPosition.Y / unit
		local first = math.max(0, math.floor((top - 4) / step) - 1) * columns + 1
		local last = math.min(#items, (math.floor((top + height) / step) + 2) * columns)
		for index, cell in cells do
			if index < first or index > last then
				cell:Destroy()
				cells[index] = nil
			end
		end
		for index = first, last do
			if not cells[index] then
				local column, row = (index - 1) % columns, (index - 1) // columns
				local cell = o.draw(items[index], index)
				cell.LayoutOrder = index
				cell.Size = UDim2.new(1 / columns, -gap * (columns - 1) / columns - 8 / columns, 0, o.cell.Y)
				local free = if columns > 1 and #items < columns then (columns - #items) / 2 else 0 -- few things stand in the middle
				local x, low = column + free, if free > 0 then math.max(0, (height - o.cell.Y) / 2 - 8) else 0
				cell.Position = UDim2.new(x / columns, 4 + x * (gap / columns) - x * 8 / columns, 0, 4 + low + row * step)
				cell.Parent = scroll
				cells[index] = cell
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
	return Core.settable(scroll, function(now: any)
		items = now
		clear()
		if nothing then
			nothing.Visible = #items == 0
		end
		place()
	end)
end

export type List = {
	items: { any },
	height: number, -- of one row
	draw: (any, number) -> GuiObject,
	gap: number?,
	empty: string?,
	name: string?,
	props: Core.Props?,
}

function Lists.list(o: List): ScrollingFrame
	return Lists.grid({ items = o.items, cell = Vector2.new(10, o.height), columns = 1, gap = o.gap or 6, draw = o.draw, empty = o.empty, name = o.name or "List", props = o.props })
end

-- A column of any things that scrolls when it is too long: settings, a text, a form. All of it exists, so keep it under 40.
function Lists.scroll(children: { any }, gap: number?, name: string?): ScrollingFrame
	return make("ScrollingFrame", {
		Name = name or "Scroll", Size = UDim2.fromScale(1, 1), AutomaticCanvasSize = Enum.AutomaticSize.Y, ScrollBarThickness = 6,
		ScrollBarImageColor3 = "soft", ScrollingDirection = Enum.ScrollingDirection.Y, VerticalScrollBarInset = Enum.ScrollBarInset.ScrollBar, SelectionGroup = true,
	}, { Core.list("down", gap or 8, "start"), Core.pad(4, 6, 8, 4), children })
end

return Lists
