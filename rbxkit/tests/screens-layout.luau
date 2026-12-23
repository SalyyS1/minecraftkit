--!strict
-- A screen full of layout cases, for tests/screens-stage.test.mjs: the stage of rbx screens must put everything where
-- r-interface puts it, which was measured against Roblox. The places it gave stand in screens-layout.json.
-- After a change in here: node tests/screens-stage.test.mjs --record (needs r-interface).

local Cases = {}

local function make(class: string, props: { [string]: any }, children: { Instance }?): any
	local object = Instance.new(class :: any) :: any
	for key, value in props do
		if key ~= "Parent" then
			object[key] = value
		end
	end
	for _, child in children or {} do
		child.Parent = object
	end
	object.Parent = props.Parent
	return object
end

local FONTS = { "BuilderSans", "FredokaOne", "Merriweather", "Oswald" }
local function text(words: string, props: { [string]: any }): TextLabel
	local label = make("TextLabel", { Name = "Words", Text = words, TextSize = 18, FontFace = Font.new("rbxasset://fonts/families/BuilderSans.json"), BackgroundTransparency = 0.5, BorderSizePixel = 0 })
	for key, value in props do
		label[key] = value
	end
	return label
end
local function box(name: string, w: number, h: number, props: { [string]: any }?): Frame
	local frame = make("Frame", { Name = name, Size = UDim2.fromOffset(w, h), BorderSizePixel = 0 })
	for key, value in props or {} do
		frame[key] = value
	end
	return frame
end
local function list(across: boolean, gap: number, more: { [string]: any }?): UIListLayout
	local layout = make("UIListLayout", { SortOrder = Enum.SortOrder.LayoutOrder, FillDirection = if across then Enum.FillDirection.Horizontal else Enum.FillDirection.Vertical, Padding = UDim.new(0, gap) })
	for key, value in more or {} do
		layout[key] = value
	end
	return layout
end
local function pad(top: number, right: number, bottom: number, left: number): UIPadding
	return make("UIPadding", { PaddingTop = UDim.new(0, top), PaddingRight = UDim.new(0, right), PaddingBottom = UDim.new(0, bottom), PaddingLeft = UDim.new(0, left) })
end

local CASES: { (cell: Frame) -> () } = {
	function(cell) -- anchors, scale and offset, an own scale
		box("Corner", 30, 20, { AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -4, 1, -6) }).Parent = cell
		box("Middle", 10, 10, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(0.4, 6, 0.5, -3) }).Parent = cell
		local pop = box("Pop", 40, 20, { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 2) })
		make("UIScale", { Scale = 1.25, Parent = pop })
		box("Inside", 10, 10, { Position = UDim2.fromOffset(5, 5) }).Parent = pop
		pop.Parent = cell
	end,
	function(cell) -- a row, centred, with one thing that is not there
		list(true, 5, { HorizontalAlignment = Enum.HorizontalAlignment.Center, VerticalAlignment = Enum.VerticalAlignment.Bottom }).Parent = cell
		pad(3, 4, 5, 6).Parent = cell
		box("C", 20, 14, { LayoutOrder = 3 }).Parent = cell
		box("A", 30, 24, { LayoutOrder = 1 }).Parent = cell
		box("Gone", 50, 14, { LayoutOrder = 2, Visible = false }).Parent = cell
		box("B", 12, 34, { LayoutOrder = 2 }).Parent = cell
	end,
	function(cell) -- as large as what is in it
		local row = box("Row", 0, 30, { AutomaticSize = Enum.AutomaticSize.X })
		list(true, 6, { VerticalAlignment = Enum.VerticalAlignment.Center }).Parent = row
		pad(0, 9, 0, 7).Parent = row
		box("Sign", 18, 18, { LayoutOrder = 1 }).Parent = row
		text("Fish Stall", { LayoutOrder = 2, AutomaticSize = Enum.AutomaticSize.XY }).Parent = row
		row.Parent = cell
		local column = box("Column", 0, 0, { Position = UDim2.fromOffset(0, 36), AutomaticSize = Enum.AutomaticSize.XY })
		list(false, 4).Parent = column
		box("One", 60, 10).Parent = column
		box("Two", 80, 12).Parent = column
		column.Parent = cell
	end,
	function(cell) -- a plain frame that grows around its children, with a least size
		local grown = box("Grown", 20, 10, { AutomaticSize = Enum.AutomaticSize.XY })
		make("UISizeConstraint", { MinSize = Vector2.new(70, 0), Parent = grown })
		pad(4, 4, 4, 4).Parent = grown
		box("Child", 30, 16, { Position = UDim2.fromOffset(12, 6) }).Parent = grown
		grown.Parent = cell
		local capped = box("Capped", 300, 300, { Position = UDim2.fromOffset(0, 50) })
		make("UISizeConstraint", { MaxSize = Vector2.new(90, 25), Parent = capped })
		capped.Parent = cell
	end,
	function(cell) -- a grid that breaks into rows
		make("UIGridLayout", { SortOrder = Enum.SortOrder.LayoutOrder, CellSize = UDim2.fromOffset(32, 24), CellPadding = UDim2.fromOffset(6, 5), HorizontalAlignment = Enum.HorizontalAlignment.Center, Parent = cell })
		for i = 1, 5 do
			box("Cell" .. i, 5, 5, { LayoutOrder = i }).Parent = cell
		end
	end,
	function(cell) -- a grid with two in a row
		make("UIGridLayout", { SortOrder = Enum.SortOrder.LayoutOrder, CellSize = UDim2.new(0.3, 0, 0, 20), CellPadding = UDim2.fromOffset(4, 4), FillDirectionMaxCells = 2, VerticalAlignment = Enum.VerticalAlignment.Bottom, Parent = cell })
		for i = 1, 3 do
			box("Cell" .. i, 5, 5, { LayoutOrder = i }).Parent = cell
		end
	end,
	function(cell) -- things that share the room
		list(true, 4, { HorizontalFlex = Enum.UIFlexAlignment.SpaceBetween }).Parent = cell
		for i = 1, 3 do
			box("Space" .. i, 20 + i * 4, 20, { LayoutOrder = i }).Parent = cell
		end
	end,
	function(cell) -- one thing takes what is left
		list(true, 4).Parent = cell
		box("Fixed", 26, 20, { LayoutOrder = 1 }).Parent = cell
		local rest = box("Rest", 10, 20, { LayoutOrder = 2 })
		make("UIFlexItem", { FlexMode = Enum.UIFlexMode.Fill, Parent = rest })
		rest.Parent = cell
	end,
	function(cell) -- words that wrap and make their box higher
		text("The perch are back! Will you bring me three before the storm?", { Size = UDim2.new(1, 0, 0, 0), TextWrapped = true, AutomaticSize = Enum.AutomaticSize.Y, TextSize = 15 }).Parent = cell
	end,
	function(cell) -- words that shrink; the largest size counts in pixels
		local label = text("Somebody's Boot", { Size = UDim2.fromOffset(74, 20), TextScaled = true })
		make("UITextSizeConstraint", { MaxTextSize = 16, MinTextSize = 8, Parent = label })
		label.Parent = cell
		local high = text("A blue coat with brass buttons", { Name = "High", Position = UDim2.fromOffset(0, 26), Size = UDim2.fromOffset(90, 44), TextScaled = true })
		high.Parent = cell
	end,
	function(cell) -- four fonts
		list(false, 2).Parent = cell
		for i, name in FONTS do
			text("Tide 1284", { Name = name, LayoutOrder = i, TextSize = 14 + i * 2, FontFace = Font.new(`rbxasset://fonts/families/{name}.json`, Enum.FontWeight.Bold), AutomaticSize = Enum.AutomaticSize.XY }).Parent = cell
		end
	end,
	function(cell) -- a list that scrolls, with a bar that takes room
		local scroll = make("ScrollingFrame", { Name = "Scroll", Size = UDim2.fromScale(1, 1), CanvasSize = UDim2.new(), AutomaticCanvasSize = Enum.AutomaticSize.Y, ScrollBarThickness = 7, BorderSizePixel = 0, VerticalScrollBarInset = Enum.ScrollBarInset.ScrollBar, ScrollingDirection = Enum.ScrollingDirection.Y }) :: ScrollingFrame
		list(false, 5).Parent = scroll
		pad(2, 3, 4, 5).Parent = scroll
		for i = 1, 5 do
			box("Line" .. i, 0, 30, { LayoutOrder = i, Size = UDim2.new(1, 0, 0, 30) }).Parent = scroll
		end
		scroll.Parent = cell
	end,
	function(cell) -- a list that has been scrolled
		local scroll = make("ScrollingFrame", { Name = "Moved", Size = UDim2.new(1, 0, 0, 60), CanvasSize = UDim2.fromOffset(0, 200), ScrollBarThickness = 6, BorderSizePixel = 0 }) :: ScrollingFrame
		box("Far", 40, 20, { Position = UDim2.fromOffset(10, 90) }).Parent = scroll
		box("Wide", 40, 20, { Size = UDim2.new(1, 0, 0, 10), Position = UDim2.fromOffset(0, 120) }).Parent = scroll
		scroll.Parent = cell
		scroll.CanvasPosition = Vector2.new(0, 70)
	end,
	function(cell) -- always twice as wide as high
		local picture = box("Picture", 100, 90, { Size = UDim2.fromScale(0.8, 0.9) })
		make("UIAspectRatioConstraint", { AspectRatio = 2, Parent = picture })
		picture.Parent = cell
	end,
	function(cell) -- lines that break
		list(true, 4, { Wraps = true }).Parent = cell
		for i = 1, 6 do
			box("Tag" .. i, 24 + (i * 13) % 20, 16, { LayoutOrder = i }).Parent = cell
		end
	end,
}

function Cases.names(): { string }
	return { "cases" }
end

Cases.controls = { screen = "cases", screens = "", each = 2, long = 1 }
Cases.story = function(_: any)
	local gui = make("ScreenGui", { Name = "Cases", ResetOnSpawn = false, ZIndexBehavior = Enum.ZIndexBehavior.Sibling })
	make("UIScale", { Scale = 1.2, Parent = gui })
	for i, fill in CASES do
		local cell = box("Case" .. i, 124, 84, { Position = UDim2.fromOffset(8 + ((i - 1) % 5) * 134, 6 + ((i - 1) // 5) * 92), BackgroundTransparency = 0.8 })
		fill(cell)
		cell.Parent = gui
	end
	gui.Parent = game:GetService("Players").LocalPlayer:WaitForChild("PlayerGui")
end

return Cases
