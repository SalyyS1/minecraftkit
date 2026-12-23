--!strict
-- @part loading | the first picture: the name of the game, what is being fetched, a bar that tells the truth | needs nothing
--
-- src/ReplicatedFirst/Loading.client.luau, the whole file:
--   local Storage = game:GetService("ReplicatedStorage")
--   local Loading = require(Storage:WaitForChild("Kit"):WaitForChild("Client"):WaitForChild("Loading")) :: any
--   local Style = require(Storage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Style")) :: any
--   Loading.run(Style, { title = "Little Island", line = "Fish, sell, sail further" })
-- What only the game knows is added in Main.client.luau:
--   Loading.add("Your save", function() MyData.readyAsync() end)
--
-- The bar moves only when something really arrived. After ten seconds a button lets the player start without the last
-- pictures. This file stands alone on purpose: it must work before the rest of the game is there. No waiting for show, no
-- offers, no window behind it.

local ContentProvider = game:GetService("ContentProvider")
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedFirst = game:GetService("ReplicatedFirst")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local Loading = {}

export type Job = { say: string, wait: ((number) -> ()) -> (), weight: number, soft: boolean? }
export type Plan = {
	title: string,
	line: string?,
	world: string?, -- "The island"
	assets: { any }?, -- pictures and sounds that must not be missing in the first minute
	patience: number?, -- seconds until the button, 10
}
export type Screen = { gui: ScreenGui, step: (string, number) -> (), skip: (() -> ()) -> (), done: () -> () }

local jobs: { Job } = {}
local running, finished = false, false

local function new(class: string, props: { [string]: any }, parent: Instance?): any
	local object = Instance.new(class :: any) :: any
	for key, value in props do
		object[key] = value
	end
	object.Parent = parent
	return object
end

-- The ground of each skin in a few strokes: checks, a seam, two lines, a lamp, a block, a measuring line.
local GROUND: { [string]: (Frame, (string) -> Color3) -> (Color3, Color3) } = {
	toy = function(ground, color)
		ground.BackgroundColor3 = color("second")
		for turn = 0, 1 do
			local stripe = new("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.new(1, 1, 1), BackgroundTransparency = 0.92, BorderSizePixel = 0 }, ground)
			local gradient = new("UIGradient", { Rotation = 90 * turn, TileMode = Enum.GradientTileMode.Repeat, Transparency = NumberSequence.new({
				NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.499, 0), NumberSequenceKeypoint.new(0.501, 1), NumberSequenceKeypoint.new(1, 1),
			}) }, stripe)
			local function see()
				gradient.Scale = 130 / math.max(1, if turn == 0 then ground.AbsoluteSize.X else ground.AbsoluteSize.Y)
			end
			ground:GetPropertyChangedSignal("AbsoluteSize"):Connect(see)
			see()
		end
		return color("light"), color("ink")
	end,
	wood = function(ground, color)
		ground.BackgroundColor3 = color("main")
		new("UIStroke", { Color = color("wood"), Thickness = 14, BorderStrokePosition = Enum.BorderStrokePosition.Inner }, ground)
		return color("light"), color("dark")
	end,
	beam = function(ground, color)
		ground.BackgroundColor3 = color("wood")
		for side = 0, 1 do -- the lower edge of one beam, the upper edge of the next
			new("Frame", { Position = UDim2.new(0, 0, side, if side == 0 then 26 else -32), Size = UDim2.new(1, 0, 0, 6), BackgroundColor3 = color("ink"), BackgroundTransparency = 0.3, BorderSizePixel = 0 }, ground)
			new("Frame", { Position = UDim2.new(0, 0, side, if side == 0 then 32 else -26), Size = UDim2.new(1, 0, 0, 2), BackgroundColor3 = color("light"), BackgroundTransparency = 0.8, BorderSizePixel = 0 }, ground)
		end
		return color("light"), color("ink")
	end,
	note = function(ground, color)
		ground.BackgroundColor3 = color("dark")
		local lamp = new("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = color("gold"), BorderSizePixel = 0 }, ground)
		new("UIGradient", { Type = Enum.GradientType.Elliptical, Offset = Vector2.new(0, -0.42), Scale = 1.1, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.72), NumberSequenceKeypoint.new(0.5, 0.93), NumberSequenceKeypoint.new(1, 1) }) }, lamp)
		return color("light"), color("ink")
	end,
	slant = function(ground, color)
		ground.BackgroundColor3 = color("ink")
		local block = new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.98, 0.5), Size = UDim2.fromScale(0.34, 2), Rotation = 24, BackgroundColor3 = color("main"), BorderSizePixel = 0 }, ground)
		new("Frame", { Position = UDim2.fromScale(-0.16, 0), Size = UDim2.fromScale(0.07, 1), BackgroundColor3 = color("main"), BorderSizePixel = 0 }, block)
		return color("light"), color("ink")
	end,
	panel = function(ground, color)
		ground.BackgroundColor3 = color("paper")
		new("Frame", { Size = UDim2.new(0, 16, 1, 0), BackgroundColor3 = color("main"), BorderSizePixel = 0 }, ground)
		new("Frame", { Position = UDim2.new(0, 60, 0.5, 74), Size = UDim2.new(1, -120, 0, 2), BackgroundColor3 = color("line"), BorderSizePixel = 0 }, ground)
		return color("text"), color("card")
	end,
}

-- Only the picture. run() drives it; a teleport between two places can use it directly.
function Loading.show(style: any, plan: Plan): Screen
	local function color(name: string): Color3
		return Color3.fromHex(style.colors[name] or style.colors.ink)
	end
	local gui = new("ScreenGui", { Name = "Loading", IgnoreGuiInset = true, ScreenInsets = Enum.ScreenInsets.None, DisplayOrder = 100, ResetOnSpawn = false, ZIndexBehavior = Enum.ZIndexBehavior.Sibling })
	-- the same scale as every other screen: small on a phone, larger on a monitor
	local camera = Workspace.CurrentCamera
	local view = if camera then camera.ViewportSize else Vector2.new(844, 390)
	local scale = math.clamp(math.min(0.56 + view.Y / 1000, view.X / 700), 0.7, 3)
	new("UIScale", { Scale = scale }, gui)
	local ground: Frame = new("Frame", { Name = "Background", Size = UDim2.fromScale(1, 1), BorderSizePixel = 0, Active = true }, gui)
	local front, back = (GROUND[style.shape.skin] or GROUND.toy)(ground, color)
	local plain = style.shape.skin == "panel" -- dark words on a light ground need no line around them
	local function words(voice: string, text: string, size: number, y: number, height: number): TextLabel
		local font = style.fonts[voice]
		local label: TextLabel = new("TextLabel", {
			AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0.5, y), Size = UDim2.new(0.86, 0, 0, height), BackgroundTransparency = 1, BorderSizePixel = 0, Text = if font.upper then text:upper() else text,
			TextScaled = true, TextColor3 = front, FontFace = Font.new(`rbxasset://fonts/families/{font.family}.json`, (Enum.FontWeight :: any)[font.strong or font.weight or "Regular"]),
		}, ground)
		new("UITextSizeConstraint", { MaxTextSize = math.floor(size * scale * (font.grow or 1)) }, label) -- counted in pixels, not in units
		return label
	end
	local title = words("title", plan.title, 60, -46, 96)
	title.Name = "Title"
	if not plain and style.icons.line then
		new("UIStroke", { Color = back, Thickness = 5 }, title)
	end
	-- small words on a coloured ground get a thin line around them, too
	local function edge(label: TextLabel)
		if not plain then
			new("UIStroke", { Color = back, Thickness = 1.6, Transparency = 0.15 }, label)
		end
		return label
	end
	if plan.line then
		edge(words("text", plan.line, 19, 24, 30)).Name = "Subtitle"
	end
	local track: Frame = new("Frame", { Name = "ProgressBar", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0.5, 76), Size = UDim2.new(0.44, 0, 0, 14), BackgroundColor3 = if plain then color("line") elseif style.shape.skin == "toy" or style.shape.skin == "wood" then back else ground.BackgroundColor3:Lerp(front, 0.2), BorderSizePixel = 0 }, ground)
	local fill: Frame = new("Frame", { Name = "Fill", Size = UDim2.fromScale(0, 1), BackgroundColor3 = color(if style.shape.skin == "wood" or style.shape.skin == "beam" then "gold" else "main"), BorderSizePixel = 0 }, track)
	if style.shape.small > 3 then
		new("UICorner", { CornerRadius = UDim.new(0.5, 0) }, track)
		new("UICorner", { CornerRadius = UDim.new(0.5, 0) }, fill)
	end
	local now = edge(words("text", "", 15.5, 106, 26))
	now.Name = "Status"
	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	local shown = 0
	return {
		gui = gui,
		step = function(say: string, share: number)
			shown = math.max(shown, math.clamp(share, 0, 1)) -- a bar never goes back
			now.Text = say
			TweenService:Create(fill, TweenInfo.new(if GuiService.ReducedMotionEnabled then 0 else 0.25, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Size = UDim2.fromScale(shown, 1) }):Play()
		end,
		skip = function(press: () -> ())
			local button: TextButton = new("TextButton", {
				Name = "Skip", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0.5, 122), Size = UDim2.fromOffset(170, 46), BackgroundColor3 = color("good"), BorderSizePixel = 0,
				Text = "Start now", TextSize = 20, TextColor3 = color(if style.shape.skin == "note" or style.shape.skin == "slant" then "ink" else "light"), FontFace = title.FontFace,
			}, ground)
			if style.shape.small > 3 then
				new("UICorner", { CornerRadius = UDim.new(0, style.shape.small) }, button)
			end
			button.Activated:Connect(function()
				press()
			end)
			if GuiService.SelectedObject == nil then
				GuiService.SelectedObject = button
			end
		end,
		done = function()
			local calm = GuiService.ReducedMotionEnabled
			for _, part in ground:GetDescendants() do
				if part:IsA("GuiObject") and not calm then
					TweenService:Create(part, TweenInfo.new(0.25), if part:IsA("TextLabel") then { TextTransparency = 1, BackgroundTransparency = 1 } else { BackgroundTransparency = 1 }):Play()
				elseif part:IsA("UIStroke") and not calm then
					TweenService:Create(part, TweenInfo.new(0.2), { Transparency = 1 }):Play()
				end
			end
			local out = TweenService:Create(ground, TweenInfo.new(if calm then 0 else 0.35), { BackgroundTransparency = 1 })
			out.Completed:Once(function()
				gui:Destroy()
			end)
			out:Play()
		end,
	}
end

-- One more thing to wait for. wait(report) returns when it is there; report(0 to 1) moves the bar in between.
function Loading.add(say: string, wait_: ((number) -> ()) -> (), weight: number?)
	if finished then
		return
	end
	table.insert(jobs, { say = say, wait = wait_, weight = weight or 2 })
end

-- Shows the screen, waits for everything, takes it away. Returns when the player can play.
function Loading.run(style: any, plan: Plan)
	assert(not running, "Loading.run: only once")
	running = true
	table.insert(jobs, 1, { say = plan.world or "The world", weight = 5, wait = function()
		if not game:IsLoaded() then
			game.Loaded:Wait()
		end
	end })
	local assets = plan.assets or {}
	if #assets > 0 then
		table.insert(jobs, 2, { say = "Pictures and sounds", weight = 3, soft = true, wait = function(report)
			local count = 0
			ContentProvider:PreloadAsync(assets, function()
				count += 1
				report(math.min(1, count / #assets))
			end)
		end })
	end
	local screen = Loading.show(style, plan)
	ReplicatedFirst:RemoveDefaultLoadingScreen()

	local share: { [Job]: number } = {}
	local started: { [Job]: boolean } = {}
	local skipped = false
	local begin = os.clock()
	while true do
		local all, have, say, left, hard = 0, 0, "", 0, 0
		for _, job in jobs do
			if not started[job] then -- everything is fetched at the same time
				started[job] = true
				share[job] = 0
				task.spawn(function()
					job.wait(function(now)
						share[job] = math.max(share[job], math.min(now, 0.99))
					end)
					share[job] = 1
				end)
			end
			all += job.weight
			have += job.weight * share[job]
			if share[job] < 1 and not (skipped and job.soft) then
				left += 1
				hard += if job.soft then 0 else 1
				say = if say == "" then job.say else say
			end
		end
		screen.step(if left == 0 then "Ready" else say, have / all)
		if left == 0 then
			break
		end
		if hard == 0 and os.clock() - begin > (plan.patience or 10) then -- only pictures are missing: the player may decide
			begin = math.huge
			screen.skip(function()
				skipped = true
			end)
		end
		task.wait(0.1)
	end
	finished = true
	screen.done()
end

return Loading
