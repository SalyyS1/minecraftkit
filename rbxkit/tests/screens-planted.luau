--!strict
-- Screens with one fault each, for tests/screens-measure.test.mjs: every fault must be found, and the good screen must be left
-- in peace. Written with plain Roblox objects, as somebody without the kit would write them.

local Planted = {}

local gui: ScreenGui
local function make(class: string, props: { [string]: any }, parent: Instance?): any
	local object = Instance.new(class :: any) :: any
	for key, value in props do
		object[key] = value
	end
	object.Parent = parent or gui
	return object
end
local INK, PAPER = Color3.fromRGB(24, 30, 40), Color3.fromRGB(245, 240, 225)
local FONT = Font.new("rbxasset://fonts/families/BuilderSans.json", Enum.FontWeight.Bold)
local function plate(x: number, y: number, w: number, h: number, more: { [string]: any }?): Frame
	local frame = make("Frame", { Name = "Plate", Position = UDim2.fromOffset(x, y), Size = UDim2.fromOffset(w, h), BackgroundColor3 = PAPER, BorderSizePixel = 0 })
	for key, value in more or {} do
		(frame :: any)[key] = value
	end
	return frame
end
local function words(text: string, parent: Instance?, more: { [string]: any }?): TextLabel
	local label = make("TextLabel", { Name = "Words", Text = text, Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, BorderSizePixel = 0, TextSize = 18, TextColor3 = INK, FontFace = FONT }, parent)
	for key, value in more or {} do
		(label :: any)[key] = value
	end
	return label
end
local function button(name: string, x: number, y: number, w: number, h: number, more: { [string]: any }?): TextButton
	local new = make("TextButton", { Name = name, Text = name, Position = UDim2.fromOffset(x, y), Size = UDim2.fromOffset(w, h), BackgroundColor3 = PAPER, BorderSizePixel = 0, TextSize = 18, TextColor3 = INK, FontFace = FONT })
	for key, value in more or {} do
		(new :: any)[key] = value
	end
	return new
end

local FAULTS: { [string]: () -> () } = {
	good = function()
		words("Three fish", plate(250, 20, 160, 50))
		button("Sell", 250, 80, 120, 48)
		button("Keep", 380, 80, 120, 48)
		make("UIStroke", { Color = INK, Thickness = 2 }, words("Over the world", nil, { Position = UDim2.fromOffset(420, 20), Size = UDim2.fromOffset(160, 40), TextColor3 = PAPER }))
	end,
	["cut-off"] = function() words("Your basket is full", plate(560, 80, 150, 40)) end,
	["cut-off frame"] = function() words("Reaches the deep water of the lake", plate(250, 80, 120, 40, { ClipsDescendants = true })) end,
	["too-long"] = function() words("Reaches the deep water of the lake", plate(250, 80, 120, 40)) end,
	["too-long high"] = function() words("Reaches the deep water of the lake and comes back", plate(250, 80, 120, 40), { TextWrapped = true }) end,
	["small-button"] = function() button("Go", 300, 80, 60, 30) end,
	["overlap"] = function()
		button("Sell", 250, 80, 120, 48)
		button("Keep", 340, 96, 120, 48)
	end,
	["overlap words"] = function()
		local ground = plate(250, 80, 200, 60)
		words("Three fish", ground)
		words("Two boats", ground, { Position = UDim2.fromOffset(6, 5) })
	end,
	["covered"] = function()
		button("Sell", 250, 80, 120, 48)
		make("TextButton", { Name = "Cover", Text = "", BackgroundTransparency = 1, Position = UDim2.fromOffset(200, 60), Size = UDim2.fromOffset(300, 120), ZIndex = 5 })
	end,
	["covered words"] = function()
		words("Marta pays forty coins for it", plate(250, 80, 260, 40))
		plate(330, 70, 60, 60, { ZIndex = 3, BackgroundColor3 = INK })
	end,
	["thumbs"] = function() button("Jump", 40, 230, 80, 60) end,
	["thumbs right"] = function() button("Dash", 580, 240, 70, 50) end,
	["top-bar"] = function()
		gui.ScreenInsets = Enum.ScreenInsets.None
		words("Coins 120", plate(20, 14, 130, 40))
	end,
	["contrast"] = function() words("Hard to read", plate(250, 80, 160, 40), { TextColor3 = Color3.fromRGB(190, 180, 160) }) end,
	["contrast world"] = function() words("Welcome", nil, { Position = UDim2.fromOffset(250, 20), Size = UDim2.fromOffset(160, 40), TextColor3 = PAPER }) end,
	["small-words"] = function() words("Tiny words at the end", plate(250, 80, 160, 40), { TextSize = 8 }) end,
	["default-look"] = function() make("Frame", { Name = "Frame", Position = UDim2.fromOffset(250, 60), Size = UDim2.fromOffset(100, 60) }) end,
	["default-look words"] = function() words("Button", plate(250, 80, 160, 40)) end,
	["default-look violet"] = function()
		local ground = plate(250, 80, 160, 60, { BackgroundColor3 = Color3.new(1, 1, 1) })
		make("UIGradient", { Color = ColorSequence.new(Color3.fromRGB(88, 101, 242), Color3.fromRGB(170, 80, 240)) }, ground)
	end,
	["emoji"] = function() words("Gift 🎁", plate(250, 80, 160, 40)) end,
	["crowded"] = function()
		for i = 0, 7 do
			words("Row", plate(235 + (i % 4) * 100, 10 + i // 4 * 90, 60, 40))
		end
	end,
}

function Planted.names(): { string }
	local names = {}
	for name in FAULTS do
		table.insert(names, name)
	end
	table.sort(names)
	return names
end

Planted.story = function(props: any)
	gui = make("ScreenGui", { Name = "Hud", ZIndexBehavior = Enum.ZIndexBehavior.Sibling }, game:GetService("Players").LocalPlayer:WaitForChild("PlayerGui"))
	FAULTS[props.controls.screen]()
end

return Planted
