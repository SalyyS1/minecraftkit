--!strict
-- What stories.luau (the kit) and own.luau (a game) have in common: a landscape behind the screens, one screen after the
-- other, longer texts. Mounted as ReplicatedStorage/ScreensShared. Never part of a game.

local Shared = {}

local function frame(parent: Instance, name: string, at: UDim2, size: UDim2, color: Color3, round: number?): Frame
	local new = Instance.new("Frame")
	new.Name, new.BorderSizePixel, new.Position, new.Size, new.BackgroundColor3 = name, 0, at, size, color
	if round then
		local corner = Instance.new("UICorner")
		corner.CornerRadius = UDim.new(round, 0)
		corner.Parent = new
	end
	new.Parent = parent
	return new
end

-- Sky, hills, a wood and a meadow in plain colours: a screen has to be read over the bright sky and over the dark wood.
-- night = true for styles that live in the dark.
function Shared.backdrop(night: boolean)
	local gui = Instance.new("ScreenGui")
	gui.Name, gui.DisplayOrder, gui.IgnoreGuiInset, gui.ZIndexBehavior = "Backdrop", -100, true, Enum.ZIndexBehavior.Sibling
	gui.ScreenInsets = Enum.ScreenInsets.None
	local function tone(day: string, dark: string): Color3
		return Color3.fromHex(if night then dark else day)
	end
	local sky = frame(gui, "Sky", UDim2.new(), UDim2.fromScale(1, 1), Color3.new(1, 1, 1))
	local fade = Instance.new("UIGradient")
	fade.Color, fade.Rotation = ColorSequence.new(tone("5FB4E8", "10182A"), tone("DDF1F4", "46506A")), 90
	fade.Parent = sky
	frame(gui, "Sun", UDim2.fromScale(0.74, 0.06), UDim2.new(0, 90, 0, 90), tone("FFF6D2", "D9DEE8"), 0.5)
	frame(gui, "Far", UDim2.fromScale(-0.15, 0.5), UDim2.fromScale(0.75, 0.8), tone("8DB9BE", "2C3850"), 0.5)
	frame(gui, "Far", UDim2.fromScale(0.45, 0.46), UDim2.fromScale(0.8, 0.9), tone("7DAEA6", "273349"), 0.5)
	for i = 0, 15 do
		local tall = 0.2 + ((i * 7) % 5) * 0.028
		frame(gui, "Tree", UDim2.fromScale(i / 15 - 0.05, 0.66 - tall), UDim2.fromScale(0.1, tall + 0.14), if i % 3 == 0 then tone("35634A", "15202C") else tone("3F7352", "182532"), 0.45)
	end
	frame(gui, "Meadow", UDim2.fromScale(0, 0.7), UDim2.fromScale(1, 0.3), tone("7FB358", "24302F"))
	frame(gui, "Path", UDim2.fromScale(0.36, 0.7), UDim2.fromScale(0.3, 0.8), tone("DCC48E", "4A463C"), 0.5)
	gui.Parent = game:GetService("Players").LocalPlayer:WaitForChild("PlayerGui")
end

-- As if every text were longer: what a player with German or Russian texts sees. Numbers and names stay as they are.
function Shared.stretch(by: number)
	for _, label in game:GetService("Players").LocalPlayer.PlayerGui:GetDescendants() do
		local one = label :: any
		if one:IsA("TextLabel") and one.AutoLocalize and one.Text:match("%a%a") then
			local words, more = one.Text, math.ceil(#one.Text * (by - 1))
			one.Text = words .. string.rep("n", math.min(more, 3)) .. (if more > 3 then " " .. string.sub("ein wenig mehr als vorher da stand und noch mehr", 1, more - 4) else "")
		end
	end
end

-- A story in the format of UI Labs, for r-interface and for the stage. Controls: '{"screen":"shop"}' or several, one after the
-- other: '{"screens":"hud,shop","each":2}' shows the second one from second 2 on. "long":1.4 stretches all texts.
function Shared.story(list: any, night: boolean?): any
	list.controls = { screen = "hud", screens = "", each = 2, long = 1 }
	list.story = function(props: any)
		local c = props.controls
		local names = if c.screens and c.screens ~= "" then string.split(c.screens, ",") else { c.screen or "hud" }
		local begun = os.clock()
		local function show(name: string)
			local ok, problem = pcall(list.show, name)
			if not ok then
				warn(`@fault {name}: {problem}`) -- the next screen comes all the same
			end
		end
		Shared.backdrop(night == true)
		show(names[1])
		task.spawn(function()
			for i = 1, #names do
				if i > 1 then
					task.wait((c.each or 2) * (i - 1) - (os.clock() - begun))
					show(names[i])
				end
				if (c.long or 1) > 1 then
					task.wait(0.2)
					Shared.stretch(c.long)
				end
			end
		end)
	end
	return list
end

return Shared
